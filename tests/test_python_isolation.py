"""Python started by the shell scripts must not load modules from the working directory.

    python3 -B -m unittest discover -s tests -p 'test_python_isolation.py' -v

`python3 -` (a program on standard input) and `python3 -c` put the working directory first on the module path, and the
PYTHON* variables of the environment apply too. An installer started with one command runs wherever the user happens
to be, and the popups run in the directory of a project: a file named json.py or re.py lying there would be executed.
`-I` (isolated mode) takes the working directory, the PYTHON* variables and the user's site directory away.
A script given as a file (`python3 path/to/script.py`) is not affected: there the directory of the script is first on
the path, not the working directory, and the scripts need it to import their neighbours (so they must not get `-I`).

Two checks: every such call in the repo has `-I` (static), and an installation on the pretend Deck, started in a
directory full of planted modules, runs none of them and makes no unisolated call (dynamic).
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest

import test_konzoleto as tk   # the module, not its classes: importing classes would run their tests here a second time

# Not scanned: the tests themselves (they run snippets on purpose) and the author's overlay. The tooling of the web
# page (site/tools) is scanned like the rest. A directory that is missing in this tree is simply not there.
SKIPPED_DIRS = {".git", "tests", "private", "__pycache__"}
# Calls that are known and still to be fixed, with the reason. Keep it empty if you can.
PENDING = {
    "herdr/iterm2-klawisze.sh": "the file had somebody's uncommitted work when the rule came in; fix it with that change",
}
# python, optional flags, then either `-c`, a lone `-`, a here-document or nothing at all (a program piped in)
CALL = re.compile(r"""(?<![\w./-])(?:/usr/bin/|/usr/bin/env\s+)?python3?(?![\w.-])(?P<flags>(?:\s+-[A-Za-z]+)*)
                      (?P<how>\s+-c\b|\s+-(?=\s|$)|\s*<<|\s*(?=$|[;&)])|\s+(?=\|))""", re.X)
PLANTED = ("json", "re", "ast", "shutil", "subprocess", "struct", "hashlib", "argparse", "glob", "tempfile", "pathlib",
           "ctypes", "plistlib", "datetime", "configparser", "textwrap")


def inline_calls(text):
    """(line number, the call, isolated?) for every Python started with a program that is not a file."""
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        code = line.split("#", 1)[0] if line.lstrip().startswith("#") else line
        for m in CALL.finditer(code):
            flags = "".join(m.group("flags").split()).replace("-", "")
            how = m.group("how").strip()
            if how == "" and not re.search(r"\|\s+$", code[:m.start()]):
                continue      # "python3" at the end of a command that is not fed by a pipe: a word in a message or a test
            found.append((number, m.group(0).strip(), "I" in flags))
    return found


def shell_files():
    for folder, dirs, files in os.walk(tk.ROOT):
        dirs[:] = [d for d in dirs if d not in SKIPPED_DIRS]
        for name in files:
            path = os.path.join(folder, name)
            if name.endswith((".py", ".md", ".vdf", ".png", ".tsv", ".toml", ".rc", ".txt", ".html", ".pyc")):
                continue
            try:
                with open(path, encoding="utf-8") as f:
                    text = f.read()
            except (UnicodeDecodeError, OSError):
                continue
            if name.endswith((".sh", ".fish")) or text.startswith(("#!/usr/bin/env bash", "#!/bin/bash", "#!/bin/sh",
                                                                    "#!/usr/bin/env fish", "#!/usr/bin/env sh")):
                yield os.path.relpath(path, tk.ROOT), text


class PythonIsolation(unittest.TestCase):
    def test_the_pattern_recognizes_the_calls(self):
        for line, isolated in (('python3 - "$a" <<\'PY\'', False), ("python3 -I - \"$a\" <<'PY'", True),
                               ("x=$(python3 - <<'PY'", False), ("/usr/bin/python3 -B -c 'import ast' f.py", False),
                               ("/usr/bin/python3 -I -B -c 'import ast' f.py", True), ("python3 -IB -c pass", True),
                               ("herdr list | python3", False), ("MAX=1 python3 <<'PY'", False)):
            with self.subTest(line=line):
                self.assertEqual([c[2] for c in inline_calls(line)], [isolated])
        for line in ('python3 -B "$HERE/x.py" stan', "python3 steam-input/shortcut_art.py install", "# python3 - <<'PY'",
                     "command -v python3 >/dev/null 2>&1 || return 1", 'exec python3 "$dir/herdr-nowy-projekt" "$@"',
                     "for t in ssh ssh-keygen python3; do", "W|python3|układ pada (apply_neptune.py)|pad layout|pkg:python", "py=/usr/bin/python3; [ -x \"$py\" ] || py=python3"):
            with self.subTest(line=line):
                self.assertEqual(inline_calls(line), [])

    def test_every_inline_python_in_the_scripts_is_isolated(self):
        seen, bad = 0, []
        for path, text in shell_files():
            calls = inline_calls(text)
            seen += len(calls)
            if path in PENDING:
                continue
            bad += [f"{path}:{number}: {call}" for number, call, isolated in calls if not isolated]
        self.assertEqual(bad, [], "a Python program given on standard input or with -c needs `python3 -I` "
                                  "(otherwise it imports modules from the working directory)")
        self.assertGreater(seen, 3, "the scan found none of the calls it is meant to check")

    def test_pending_exceptions_are_still_needed(self):
        for path in PENDING:
            full = os.path.join(tk.ROOT, path)
            if not os.path.exists(full):
                continue      # not part of this tree (the public release leaves the file out)
            with open(full, encoding="utf-8") as f:
                calls = inline_calls(f.read())
            self.assertTrue(any(not isolated for _n, _c, isolated in calls),
                            f"{path} is fixed: take it off the PENDING list")


class PlantedModules(unittest.TestCase):
    """The installation on the pretend Deck, started in a directory where every common module name is planted."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = tk.Deck(self._tmp.name)
        self.d.atrapa("pgrep", "exit 1")                                   # Steam is not running
        self.d.atrapa("steamos-session-select", 'echo "steamos-session-select $*" >> "$ATRAPY_LOG"')
        self.d.domyslne["PYTHONDONTWRITEBYTECODE"] = "1"
        self.marker = os.path.join(self._tmp.name, "planted-ran")
        self.calls = os.path.join(self._tmp.name, "python-calls")
        self.cwd = os.path.join(self._tmp.name, "somewhere")
        os.makedirs(self.cwd)
        for name in PLANTED:
            with open(os.path.join(self.cwd, name + ".py"), "w") as f:
                f.write(f"with open({self.marker!r}, 'a') as f:\n    f.write(__name__ + '\\n')\n")
        # python3 in PATH notes every call that takes its program from standard input or -c without -I, then runs it
        self.d.atrapa("python3", r'''
flags=""; inline=0
[ $# -eq 0 ] && inline=1
for a in "$@"; do
  case $a in
    -|-c|-[A-Za-z]*c) inline=1; flags+=$a; break ;;
    -*) flags+=$a ;;
    *)  break ;;
  esac
done
if [ "$inline" = 1 ]; then case ${flags%c} in *I*) ;; *) printf '%s\n' "$*" >> "$PYTHON_CALLS" ;; esac; fi
exec "$REAL_PYTHON" "$@"''')
        self.d.domyslne.update(PYTHON_CALLS=self.calls, REAL_PYTHON=sys.executable)
        tk._fake_steam(self.d.home)
        os.makedirs(self.d.stan)
        open(os.path.join(self.d.stan, "skrot-konsole"), "w").close()      # the shortcut was agreed to: the whole path runs

    def tearDown(self):
        self._tmp.cleanup()

    def run_here(self, args, **extra):
        r = subprocess.run(args, env=self.d.env(**extra), cwd=self.cwd, capture_output=True, text=True, timeout=180,
                           stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def read(self, path):
        if not os.path.exists(path):
            return ""
        with open(path) as f:
            return f.read()

    def test_the_planted_modules_would_run_without_isolation(self):
        """The control: the trap works, so an empty marker below means something."""
        r = subprocess.run([sys.executable, "-B", "-c", "import json"], cwd=self.cwd, env=self.d.env(), capture_output=True)
        self.assertEqual(self.read(self.marker), "json\n", r.stderr.decode())
        os.remove(self.marker)
        subprocess.run([sys.executable, "-I", "-B", "-c", "import json, re, ast"], cwd=self.cwd, env=self.d.env(), check=True)
        subprocess.run([sys.executable, "-I", "-B", "-"], input=b"import json, shutil\n", cwd=self.cwd, check=True,
                       env=self.d.env(PYTHONPATH=self.cwd))
        self.assertEqual(self.read(self.marker), "")

    def test_installation_runs_no_planted_module(self):
        apply_log = os.path.join(self._tmp.name, "apply.log")
        self.run_here(["bash", os.path.join(tk.KONSOLE_DECK, "install.sh")], SHELL="/usr/bin/fish", KONZOLETO_BEZ_UKLADU="1",
                      KONZOLETO_SKROT="1")
        self.run_here(["bash", os.path.join(tk.STEAM_INPUT, "apply-on-deck.sh")], KONZOLETO_APPLY_LOG=apply_log,
                      KONZOLETO_STEAM_POWROT="1")
        self.assertIn("dodano skrót konzoleto", self.read(apply_log), "the Steam restart did its work")
        self.assertEqual(self.read(self.marker), "", "a module planted in the working directory was executed")
        self.assertEqual(self.read(self.calls), "", "Python was given a program on standard input or -c without -I")
        self.run_here(["bash", os.path.join(tk.KONSOLE_DECK, "uninstall.sh")])
        self.assertEqual(self.read(self.marker), "")
        self.assertEqual(self.read(self.calls), "")


if __name__ == "__main__":
    unittest.main()
