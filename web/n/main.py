"""
main.py - PyScript Web REPL Controller for bapysh.py

Acts as a standalone web REPL frontend for bapysh.py:
- Redirects stdout/stderr to the webpage terminal
- Automatically loads command files from ./bin/ into PyScript's virtual filesystem
- Handles user input, output display, and command history
- Delegates execution directly to bapysh.sh_exe(cmd)
"""

import asyncio
import io
import json
import os
import sys
import traceback
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

from pyodide.http import pyfetch
from pyscript import document, when, window

# Import the user's bapysh library (mounted via PyScript's config.files)
import bapysh


# ---------------------------------------------------------------------------
# Terminal Output & Stream Redirection
# ---------------------------------------------------------------------------

output_el = document.getElementById("terminal-output")
input_el = document.getElementById("cmd-input")
run_btn = document.getElementById("run-btn")
upload_btn = document.getElementById("upload-btn")
zip_input_el = document.getElementById("zip-upload-input")
quick_cmds_el = document.getElementById("quick-cmds")
status_badge = document.getElementById("status-badge")
status_dot = document.getElementById("status-dot")
status_text = document.getElementById("status-text")


def append_line(text, color_class="text-slate-200"):
    """Append a single styled line to the terminal output and scroll to bottom."""
    line = document.createElement("div")
    line.className = f"{color_class} whitespace-pre-wrap break-words"
    line.textContent = text
    output_el.appendChild(line)
    output_el.scrollTop = output_el.scrollHeight


class TerminalRedirector:
    """
    File-like stream object that redirects Python's sys.stdout / sys.stderr
    into the webpage's terminal output element.
    """

    def __init__(self, color_class="text-slate-200"):
        self.color_class = color_class
        self._buffer = ""

    def write(self, text):
        if not text:
            return
        self._buffer += text
        # Flush complete lines so print() output displays cleanly
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            append_line(line, self.color_class)

    def flush(self):
        if self._buffer:
            append_line(self._buffer, self.color_class)
            self._buffer = ""


# Redirect standard output and error streams to our web terminal
sys.stdout = TerminalRedirector("text-slate-200")
sys.stderr = TerminalRedirector("text-rose-400")


# ---------------------------------------------------------------------------
# Dynamic ./bin/ Loader for PyScript Virtual Filesystem
# ---------------------------------------------------------------------------

class _DirListingParser(HTMLParser):
    """Parse <a href="..."> entries from a static server's ./bin/ directory listing."""

    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            for key, val in attrs:
                if key.lower() == "href" and val:
                    self.links.append(val)


def _extract_bin_filenames(links):
    """Filter raw href links down to valid command filenames in ./bin/."""
    names = set()
    for raw in links:
        href = unquote(raw.strip())
        # Ignore query strings, anchors, parent links, external URLs, and subdirectories
        if not href or href.startswith(("?", "#", "/", "..")) or href.endswith("/"):
            continue
        if "://" in href or ":" in href:
            continue
        # Strip optional leading ./ or bin/ prefix
        if href.startswith("./"):
            href = href[2:]
        if href.startswith("bin/"):
            href = href[4:]
        # Skip nested paths, hidden files, and web metadata files
        if "/" in href or href.startswith(".") or href in ("index.html", "manifest.json"):
            continue
        names.add(href)
    return sorted(names)


def _get_target_bin_dirs():
    """
    Determine which virtual filesystem directories should receive ./bin/ files.
    Reads bapysh's PATH safely so upgrading bapysh.py won't break this loader.
    """
    targets = [Path("./bin").resolve()]

    sh_obj = getattr(bapysh, "sh", None)
    if sh_obj is not None:
        # Ensure home and cwd exist if bapysh defines them
        for attr in ("home", "cwd"):
            dir_val = getattr(sh_obj, attr, None)
            if isinstance(dir_val, str) and dir_val:
                os.makedirs(dir_val, exist_ok=True)

        # Target the first PATH entry if bapysh defines sh.vars["PATH"]
        sh_vars = getattr(sh_obj, "vars", None)
        if isinstance(sh_vars, dict):
            path_list = sh_vars.get("PATH")
            if isinstance(path_list, list) and path_list:
                targets.append(Path(path_list[0]))
            elif isinstance(path_list, list):
                path_list.append(str(targets[0]))

    unique_targets = []
    for target in targets:
        target.mkdir(parents=True, exist_ok=True)
        if target not in unique_targets:
            unique_targets.append(target)
    return unique_targets


def ensure_root_bin_in_path(prioritize=False):
    """
    Ensure /bin exists in the VFS and is registered in bapysh.sh.vars["PATH"].
    If prioritize=True, /bin is placed at the front of PATH so uploaded commands
    take precedence.
    """
    Path("/bin").mkdir(parents=True, exist_ok=True)

    sh_obj = getattr(bapysh, "sh", None)
    if sh_obj is None:
        return
    sh_vars = getattr(sh_obj, "vars", None)
    if not isinstance(sh_vars, dict):
        return

    path_list = sh_vars.get("PATH")
    if not isinstance(path_list, list):
        sh_vars["PATH"] = ["/bin"]
        return

    # Normalize check for /bin or /bin/
    existing = [p for p in path_list if p.rstrip("/") == "/bin"]
    if prioritize:
        for p in existing:
            path_list.remove(p)
        path_list.insert(0, "/bin")
    elif not existing:
        path_list.append("/bin")


def list_all_path_commands():
    """Collect sorted, unique command names available across all PATH directories."""
    commands = set()
    search_dirs = [Path("/bin")]

    sh_obj = getattr(bapysh, "sh", None)
    sh_vars = getattr(sh_obj, "vars", None) if sh_obj is not None else None
    if isinstance(sh_vars, dict) and isinstance(sh_vars.get("PATH"), list):
        for entry in sh_vars["PATH"]:
            if isinstance(entry, str) and entry:
                search_dirs.append(Path(entry))

    for bin_dir in search_dirs:
        if not bin_dir.is_dir():
            continue
        try:
            for item in bin_dir.iterdir():
                if item.is_file() and not item.name.startswith("."):
                    commands.add(item.name)
        except Exception:
            continue

    return sorted(commands)


async def _discover_github_pages_bin_files():
    """
    Fallback for GitHub Pages, which does not serve HTML directory listings.
    Queries the public GitHub Contents API to list files inside ./bin/.
    """
    host = str(window.location.hostname or "").lower()
    if not host.endswith(".github.io"):
        return []

    owner = host[: -len(".github.io")]
    raw_path = str(window.location.pathname or "/")
    if raw_path.endswith(".html"):
        raw_path = raw_path.rsplit("/", 1)[0] + "/"
    segments = [seg for seg in raw_path.split("/") if seg]

    # Try project site (<owner>.github.io/<repo>/...) first, then user/org site
    candidates = []
    if segments:
        repo = segments[0]
        sub = "/".join(segments[1:] + ["bin"])
        candidates.append((repo, sub))
    user_repo = f"{owner}.github.io"
    user_sub = "/".join(segments + ["bin"])
    if (user_repo, user_sub) not in candidates:
        candidates.append((user_repo, user_sub))

    for repo, bin_path in candidates:
        api_url = f"https://api.github.com/repos/{owner}/{repo}/contents/{bin_path}"
        try:
            resp = await pyfetch(api_url)
            if not resp.ok:
                continue
            data = json.loads(await resp.string())
            if isinstance(data, list):
                names = [
                    item["name"]
                    for item in data
                    if isinstance(item, dict)
                    and item.get("type") == "file"
                    and isinstance(item.get("name"), str)
                    and not item["name"].startswith(".")
                    and item["name"] not in ("index.html", "manifest.json")
                ]
                if names:
                    return sorted(names)
        except Exception:
            continue

    return []


async def load_bin_directory():
    """
    Discover and fetch all command files from ./bin/ on the web server and
    write them into PyScript's virtual filesystem so bapysh can execute them.

    Supports:
    1. Optional ./bin/manifest.json containing a JSON list of filenames
    2. Automatic HTML directory listing (e.g. `python -m http.server`)
    3. Automatic GitHub Contents API discovery on `*.github.io`
    """
    target_dirs = _get_target_bin_dirs()
    filenames = []

    # Strategy 1: Try an explicit ./bin/manifest.json if present
    try:
        manifest_resp = await pyfetch("./bin/manifest.json")
        if manifest_resp.ok:
            parsed = json.loads(await manifest_resp.string())
            if isinstance(parsed, list):
                filenames = [str(item) for item in parsed if isinstance(item, str)]
    except Exception:
        pass

    # Strategy 2: Parse the ./bin/ directory listing HTML
    if not filenames:
        try:
            dir_resp = await pyfetch("./bin/")
            if dir_resp.ok:
                html_text = await dir_resp.string()
                parser = _DirListingParser()
                parser.feed(html_text)
                filenames = _extract_bin_filenames(parser.links)
        except Exception:
            pass

    # Strategy 3: GitHub Pages fallback via the public GitHub Contents API
    if not filenames:
        filenames = await _discover_github_pages_bin_files()

    # Fetch each discovered file and write it into the virtual bin directories
    loaded = []
    for name in filenames:
        try:
            file_resp = await pyfetch(f"./bin/{name}")
            if not file_resp.ok:
                continue
            content = await file_resp.bytes()
            for bin_dir in target_dirs:
                (bin_dir / name).write_bytes(content)
            loaded.append(name)
        except Exception as exc:
            append_line(f"Warning: failed to load ./bin/{name}: {exc}", "text-amber-300")

    return loaded


def render_quick_commands(commands):
    """Populate the top quick-command bar with the commands available in PATH."""
    if not quick_cmds_el:
        return

    quick_cmds_el.innerHTML = ""
    label = document.createElement("span")
    label.className = "text-xs text-slate-400 shrink-0 font-medium"
    label.textContent = "PATH bins:"
    quick_cmds_el.appendChild(label)

    if not commands:
        empty_note = document.createElement("span")
        empty_note.className = "text-xs text-slate-500 italic"
        empty_note.textContent = "No commands found in PATH"
        quick_cmds_el.appendChild(empty_note)
        return

    for cmd in commands:
        btn = document.createElement("button")
        btn.type = "button"
        btn.className = (
            "quick-cmd shrink-0 px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 "
            "text-emerald-300 text-xs font-mono-code border border-slate-700 transition cursor-pointer"
        )
        btn.setAttribute("data-cmd", cmd)
        btn.textContent = cmd
        quick_cmds_el.appendChild(btn)


# ---------------------------------------------------------------------------
# REPL Execution & History Management
# ---------------------------------------------------------------------------

command_history = []
history_index = 0


def clear_terminal():
    """Clear all lines from the terminal output element."""
    output_el.innerHTML = ""


def execute_command(raw_cmd):
    """Execute a single command line through bapysh.sh_exe()."""
    global history_index

    cmd = raw_cmd.strip()
    append_line(f">> {cmd}", "text-emerald-400 font-semibold")

    if not cmd:
        return

    # Save to command history
    command_history.append(cmd)
    history_index = len(command_history)

    # Handle web-specific REPL meta-commands
    if cmd == "clear":
        clear_terminal()
        return

    if cmd in ("exit", "quit", "exit()", "quit()"):
        append_line("Web REPL session is still active. Refresh the tab to reset.", "text-amber-300")
        return

    # Run through bapysh.sh_exe() and mirror bapysh.enter()'s output behavior
    try:
        result = bapysh.sh_exe(cmd)
        if isinstance(result, (int, float)):
            print(result)
        elif result is not None:
            result_str = str(result)
            if len(set(result_str) - set(" \n\r\t")) > 0:
                print(result_str.strip())
    except Exception as exc:
        append_line(f"Error: {exc}", "text-rose-400")
    finally:
        sys.stdout.flush()
        sys.stderr.flush()


def submit_input():
    """Read the input box, clear it, and execute its command."""
    cmd = input_el.value
    input_el.value = ""
    execute_command(cmd)
    input_el.focus()


# ---------------------------------------------------------------------------
# DOM Event Listeners
# ---------------------------------------------------------------------------

@when("keydown", "#cmd-input")
def on_input_keydown(event):
    """Handle Enter to submit and Up/Down arrows for command history."""
    global history_index

    if event.key == "Enter":
        event.preventDefault()
        submit_input()
    elif event.key == "ArrowUp":
        event.preventDefault()
        if command_history and history_index > 0:
            history_index -= 1
            input_el.value = command_history[history_index]
    elif event.key == "ArrowDown":
        event.preventDefault()
        if history_index < len(command_history) - 1:
            history_index += 1
            input_el.value = command_history[history_index]
        else:
            history_index = len(command_history)
            input_el.value = ""


@when("click", "#run-btn")
def on_run_click(event):
    """Handle clicking the Run button."""
    submit_input()


@when("click", "#clear-btn")
def on_clear_click(event):
    """Handle clicking the Clear button."""
    clear_terminal()
    input_el.focus()


@when("click", "#quick-cmds")
def on_quick_cmd_click(event):
    """Run a command when one of the dynamically loaded command buttons is clicked."""
    btn = event.target.closest(".quick-cmd")
    if btn:
        cmd = btn.getAttribute("data-cmd")
        if cmd:
            execute_command(cmd)
            input_el.focus()


async def _process_zip_upload(uploaded_file):
    """
    Extract an uploaded .zip archive directly into the VFS root (/)
    so that archive(/bin) lands in /bin, and ensure /bin is in PATH.
    """
    filename = uploaded_file.name
    append_line(f"Extracting '{filename}' into / ...", "text-slate-400")

    try:
        array_buf = await uploaded_file.arrayBuffer()
        raw_bytes = bytes(array_buf.to_py())

        extracted_files = 0
        extracted_dirs = 0

        with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
            for info in zf.infolist():
                # Normalize archive paths and guard against path traversal
                parts = [
                    p for p in info.filename.replace("\\", "/").split("/")
                    if p and p != "."
                ]
                if not parts or ".." in parts:
                    continue

                dest = Path("/").joinpath(*parts)
                if info.is_dir():
                    dest.mkdir(parents=True, exist_ok=True)
                    extracted_dirs += 1
                else:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(zf.read(info.filename))
                    extracted_files += 1

        # Ensure /bin exists and is prioritized in bapysh's PATH
        ensure_root_bin_in_path(prioritize=True)
        all_cmds = list_all_path_commands()
        render_quick_commands(all_cmds)

        append_line(
            f"Mounted '{filename}' into / ({extracted_files} file(s), {extracted_dirs} dir(s)). /bin is in PATH.",
            "text-sky-400 font-semibold",
        )
        if all_cmds:
            append_line(
                f"Available commands: {', '.join(all_cmds)}",
                "text-slate-400",
            )
    except zipfile.BadZipFile:
        append_line(f"Error: '{filename}' is not a valid .zip archive.", "text-rose-400")
    except Exception as exc:
        append_line(f"Error extracting '{filename}': {exc}", "text-rose-400")
    finally:
        # Reset input so the same file can be re-uploaded after edits
        if zip_input_el:
            zip_input_el.value = ""
        input_el.focus()


@when("change", "#zip-upload-input")
def on_zip_upload(event):
    """Schedule async .zip extraction when a file is chosen."""
    files = event.target.files
    if not files or files.length == 0:
        return
    asyncio.ensure_future(_process_zip_upload(files.item(0)))


# ---------------------------------------------------------------------------
# Startup Initialization
# ---------------------------------------------------------------------------

async def initialize_repl():
    """Load ./bin/ commands into the virtual filesystem and enable the UI."""
    try:
        loaded_cmds = await load_bin_directory()
        ensure_root_bin_in_path(prioritize=False)
        all_cmds = list_all_path_commands()
        render_quick_commands(all_cmds)

        clear_terminal()
        append_line("bapysh Web REPL ready!", "text-sky-400 font-semibold")
        if loaded_cmds:
            append_line(
                f"Loaded {len(loaded_cmds)} command(s) from ./bin/: {', '.join(loaded_cmds)}\n",
                "text-slate-400",
            )
        else:
            append_line(
                "No commands loaded from ./bin/ (on static hosts like GitHub Pages, add a ./bin/manifest.json or upload a .zip).\n",
                "text-amber-300",
            )

        # Update status badge to Ready
        status_badge.className = (
            "inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium "
            "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
        )
        status_dot.className = "w-2 h-2 rounded-full bg-emerald-400"
        status_text.textContent = "Ready"

        # Enable command input, Run button, and Upload FS control
        input_el.disabled = False
        input_el.placeholder = "Enter a bapysh command..."
        run_btn.disabled = False
        if zip_input_el:
            zip_input_el.disabled = False
        if upload_btn:
            upload_btn.classList.remove("opacity-40", "pointer-events-none")
        input_el.focus()
    except Exception:
        append_line("Failed to initialize bapysh REPL:", "text-rose-400 font-semibold")
        append_line(traceback.format_exc(), "text-rose-300")


asyncio.ensure_future(initialize_repl())