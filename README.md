# bapysh (Bourne Again Pysh)

`bapysh` is a lightweight, custom command-line shell and interpreter written in Python. It executes Python-based scripts as shell commands, supports variable expansion, command substitution, relative path resolution, and includes a built-in math evaluator.

## Features

* **Python Script Execution:** Runs Python scripts located in your `PATH` (or via absolute paths) in a sandboxed execution context with captured `stdout` and custom `exit()` handling.
* **Shared Shell State:** Exposes the internal `sh` state class to executed scripts via `sys.modules['_sh']`, allowing scripts to read or modify environment variables, `cwd`, and `home`.
* **Variables & Substitution:**
  * Assign variables using `name= value`.
  * Reference variables using `$name`.
  * Inline command substitution using `$(command)`.
* **Path Expansion:** Automatically resolves `./`, `../`, and `~/` against the shell's tracked `cwd` and `home` directories.
* **Built-in Calculator:** Evaluates mathematical expressions directly in the prompt.
* **Quoting & Escaping:** Supports single quotes (`'...'`), double quotes (`"..."`), and backslash (`\`) escaping.

## Getting Started

### Prerequisites

* Python 3.x

### Configuration

Before running, you may want to update the default `home` and `cwd` paths at the top of `sh6.py` to match your system:

```python
class sh:
    vars = {"PATH": [str(Path.home() / "bin").replace("\\", "/").replace("C:", "")]}
    home = "/Users/lando/"
    cwd = "/Users/lando/"
```

### Running the Shell

`sh6.py` defines an `enter()` function to start the interactive `bapysh` loop. You can launch it directly from Python:

```bash
python -c "import sh6; sh6.enter()"
```

Or add the following to the bottom of `sh6.py` to run it directly with `python sh6.py`:

```python
if __name__ == "__main__":
    enter()
```

Type `exit`, `quit`, `exit()`, or `quit()` to leave the shell.

## Usage & Syntax

### Running Commands

Commands are resolved from directories listed in `sh.vars["PATH"]` (defaults to `~/bin`) or via an absolute path starting with `/`:

```bash
>> my_script arg1 "arg 2"
>> /path/to/script ./local_file.txt
```

### Variables

Notice that variable assignment requires a space after the `=` sign:

```bash
>> greeting= $(echo "Hello World")
>> echo $greeting
```

### Math Evaluation

Expressions starting with a digit or enclosed in parentheses are evaluated as math expressions:

```bash
>> 2+2
4
>> (10+5)*2
30
```

## Writing Commands for `bapysh`

Commands in `bapysh` are standard Python scripts placed in your `PATH` (e.g., `~/bin/mycmd`). When `bapysh` runs a script:

* `sys.argv` is populated with the parsed command arguments.
* `print()` output is captured and returned as the command's standard output.
* `exit(code)` stops execution and reports non-zero exit codes or return values.
* You can import `_sh` to access `cwd`, `home`, and `vars`:

```python
# Example: ~/bin/pwd
import _sh
print(_sh.cwd)
```