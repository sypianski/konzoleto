"""New herdr windows for the herdr-* scripts in Python: open one and type a command into its fresh shell."""
import json
import os
import re
import subprocess
import time

import konzoleto_sciezki

LIB = os.path.dirname(os.path.realpath(__file__))
HERDR = os.environ.get("HERDR_BIN_PATH") or os.path.expanduser("~/.local/bin/herdr")


def herdr(*args):
    """The "result" of a herdr command, {} after any error."""
    try:
        r = subprocess.run([HERDR, *args], capture_output=True, text=True, timeout=5)
        return json.loads(r.stdout).get("result") or {} if r.returncode == 0 and r.stdout.strip() else {}
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return {}


def project_directory(workspace, cwd):
    """Directory for a new window: konzoleto_katalog_karty of sciezki.sh, the same rule as for "New window"."""
    try:
        r = subprocess.run(["bash", "-c", '. "$1/sciezki.sh"; konzoleto_katalog_karty "$2" "$3"', "_", LIB, workspace, cwd],
                           env={**os.environ, "HERDR": HERDR}, capture_output=True, text=True, timeout=5)
        return r.stdout.strip() or cwd
    except (OSError, subprocess.SubprocessError):
        return cwd


def window_env():
    """["--env", "NAME=value", …] from the hook window-env. A shell that opens something of its own at the start (a menu, tmux)
    can be told by a variable that a command is about to be typed; otherwise the two would share the keyboard."""
    program = konzoleto_sciezki.hook("window-env")
    if not program:
        return []
    try:
        out = subprocess.run([program], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5).stdout
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    return [part for line in out.split("\n") if re.match(r"[A-Za-z_][A-Za-z0-9_]*=", line) for part in ("--env", line)]


def type_command(pane, command):
    # The output of send-text and send-keys is empty, so their result is not checked
    herdr("pane", "send-text", pane, command)
    time.sleep(0.15)
    herdr("pane", "send-keys", pane, "Enter")


def run_in_new_window(command, workspace, cwd):
    """Types the command into the shell of a new, focused window. False: herdr opened no window."""
    where = ["--workspace", workspace] if workspace else []
    answer = herdr("tab", "create", *where, "--cwd", cwd, *window_env(), "--focus")
    pane = (answer.get("root_pane") or {}).get("pane_id")
    if not pane:
        return False
    type_command(pane, command)
    return True
