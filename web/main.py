"""
main.py - PyScript Web REPL Controller for bapysh.py

Acts as a standalone web REPL frontend for bapysh.py:
- Redirects stdout/stderr to the webpage terminal
- Automatically loads command files from ./bin/ into PyScript's virtual filesystem
- Handles user input, output display, and command history
- Delegates execution directly to bapysh.sh_exe(cmd)
"""

import asyncio
import json
import os
import sys
import traceback
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

from pyodide.http import pyfetch
from pyscript import document, when

# Import the user's bapysh library (mounted via PyScript's config.files)
import bapysh


# ---------------------------------------------------------------------------
# Terminal Output & Stream Redirection
# ---------------------------------------------------------------------------

output_el = document.getElementById("terminal-output")
input_el = document.getElementById("cmd-input")
run_btn = document.getElementById("run-btn")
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


async def load_bin_directory():
    """
    Discover and fetch all command files from ./bin/ on the web server and
    write them into PyScript's virtual filesystem so bapysh can execute them.

    Supports:
    1. Optional ./bin/manifest.json containing a JSON list of filenames
    2. Automatic HTML directory listing (e.g. `python -m http.server`)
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
    """Populate the top quick-command bar with the commands loaded from ./bin/."""
    if not quick_cmds_el:
        return

    quick_cmds_el.innerHTML = ""
    label = document.createElement("span")
    label.className = "text-xs text-slate-400 shrink-0 font-medium"
    label.textContent = "./bin/:"
    quick_cmds_el.appendChild(label)

    if not commands:
        empty_note = document.createElement("span")
        empty_note.className = "text-xs text-slate-500 italic"
        empty_note.textContent = "No commands found in ./bin/"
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
    """Run a command when one of the dynamically loaded ./bin/ buttons is clicked."""
    btn = event.target.closest(".quick-cmd")
    if btn:
        cmd = btn.getAttribute("data-cmd")
        if cmd:
            execute_command(cmd)
            input_el.focus()


# ---------------------------------------------------------------------------
# Startup Initialization
# ---------------------------------------------------------------------------

async def initialize_repl():
    """Load ./bin/ commands into the virtual filesystem and enable the UI."""
    try:
        loaded_cmds = await load_bin_directory()
        render_quick_commands(loaded_cmds)

        clear_terminal()
        append_line("bapysh Web REPL ready!", "text-sky-400 font-semibold")
        if loaded_cmds:
            append_line(
                f"Loaded {len(loaded_cmds)} command(s) from ./bin/: {', '.join(loaded_cmds)}\n",
                "text-slate-400",
            )
        else:
            append_line(
                "No commands loaded from ./bin/ (ensure ./bin/ exists and is served by your local server).\n",
                "text-amber-300",
            )

        # Update status badge to Ready
        status_badge.className = (
            "inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium "
            "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
        )
        status_dot.className = "w-2 h-2 rounded-full bg-emerald-400"
        status_text.textContent = "Ready"

        # Enable command input and Run button
        input_el.disabled = False
        input_el.placeholder = "Enter a bapysh command..."
        run_btn.disabled = False
        input_el.focus()
    except Exception:
        append_line("Failed to initialize bapysh REPL:", "text-rose-400 font-semibold")
        append_line(traceback.format_exc(), "text-rose-300")


asyncio.ensure_future(initialize_repl())