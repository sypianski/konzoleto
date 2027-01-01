"""herdr-queue: what may be added, what has to be shown before anything runs, and what runs in the end.

    python3 -B -m unittest discover -s tests -p 'test_queue.py' -v

The popup runs in a pseudo-terminal in a temporary HOME. The picker is a stub that chooses prepared rows, herdr is a stub that
writes down what it was asked; the command it was told to type is then run by the test, as the shell of the new window would.
"""
import fcntl
import json
import os
import pty
import re
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest

import test_konzoleto as tk

SCRIPT = os.path.join(tk.HERDR, "bin", "herdr-queue")
FAKE_HERDR = """#!%s -I
import json, os, sys
a = sys.argv[1:]
home = os.environ["HOME"]
with open(home + "/calls", "a") as f:
    f.write(json.dumps(a) + "\\n")
if a[:2] == ["pane", "current"]:
    print('{"result": {"pane": {"workspace_id": "w1"}}}')
elif a[:2] == ["tab", "create"]:
    if os.path.exists(home + "/no-window"):
        sys.exit(1)
    print('{"result": {"root_pane": {"pane_id": "w1:p9"}}}')
""" % sys.executable


class Base(unittest.TestCase):
    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home)
        self.work = os.path.join(self.home, "work")
        os.mkdir(self.work)
        self.write("herdr", FAKE_HERDR, 0o755)
        self.write("pick", '#!/bin/sh\ncat "$1" >"$HOME/list"\nprintf "%s\\n" $PICK\n', 0o755)
        self.queue = os.path.join(self.home, ".local", "share", "konzoleto", "queue")
        self.env = {"HOME": self.home, "PATH": "/usr/bin:/bin", "KONZOLETO_LANG": "en", "TERM": "xterm-256color",
                    "HERDR_BIN_PATH": self.path("herdr"), "HERDR_WYBIERAK": self.path("pick"), "HERDR_ACTIVE_PANE_ID": "w1:p1",
                    "KONZOLETO_PRIVATE_DIR": tk.NO_OVERLAY, "PICK": "0"}

    def path(self, *parts):
        return os.path.join(self.home, *parts)

    def write(self, name, text, mode=0o644):
        os.makedirs(os.path.dirname(self.path(name)), exist_ok=True)
        with open(self.path(name), "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(self.path(name), mode)

    def call(self, *args, text=None, **kw):
        data = text.encode() if isinstance(text, str) else text
        return subprocess.run([sys.executable, "-B", SCRIPT, *args], input=data, stdin=None if data is not None else subprocess.DEVNULL,
                              capture_output=True, env=self.env, cwd=self.work, start_new_session=True, timeout=30, **kw)

    def add(self, title, text):
        r = self.call("add", title, "-", text=text)
        self.assertEqual(r.returncode, 0, r.stderr)
        time.sleep(1.05)                                          # the order of entries follows the second they were added in
        return re.search(rb"\d{8}-\d{6}-[0-9a-f]{6}", r.stdout)[0].decode()

    def files(self, name):
        directory = os.path.join(self.queue, name)
        return sorted(os.listdir(directory)) if os.path.isdir(directory) else []

    def calls(self, *start):
        if not os.path.exists(self.path("calls")):
            return []
        with open(self.path("calls")) as f:
            return [c for c in map(json.loads, f) if c[:len(start)] == list(start)]

    def popup(self, *keys, rows=24, cols=80, **env):
        """Text of the popup; the keys go in one after another, each after the screen has settled."""
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(self.work)
            os.execve(sys.executable, [sys.executable, "-B", SCRIPT], {**self.env, **env})
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        data, keys, end, start = b"", list(keys), time.time() + 20, time.time()
        self.code = None
        while time.time() < end:
            if select.select([fd], [], [], 0.3)[0]:
                try:
                    data += os.read(fd, 65536)
                except OSError:
                    break
            elif keys and (not isinstance(keys[0], float) or time.time() - start > keys[0]):
                key = keys.pop(0)
                if not isinstance(key, float):
                    os.write(fd, key.encode())
        else:
            os.kill(pid, 9)
        self.code = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
        os.close(fd)
        return data.decode("utf-8", "replace")

    def approve(self, pick="0", **kw):
        self.popup(1.5, "\r", PICK=pick, **kw)
        return self.calls("pane", "send-text")[-1][3]

    def window(self, command):
        return subprocess.run(command, shell=True, env=self.env, cwd=self.work, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                              timeout=30).stdout


class Add(Base):
    def test_added_privately_and_not_run(self):
        entry = self.add("Make a  file", "touch made\n")
        self.assertEqual(os.listdir(self.work), [])
        path = os.path.join(self.queue, "pending", entry + ".json")
        self.assertEqual((os.stat(path).st_mode & 0o777, os.stat(os.path.dirname(path)).st_mode & 0o777), (0o600, 0o700))
        with open(path) as f:
            data = json.load(f)
        self.assertEqual((data["title"], data["text"], data["cwd"]), ("Make a file", "touch made", self.work))
        self.assertIn("Make a file", self.calls("notification", "show")[0])
        self.assertIn(b"Make a file", self.call("list").stdout)
        self.assertIn(b"touch made", self.call("show", entry).stdout)
        self.assertEqual(self.call("rm", entry).returncode, 0)
        self.assertEqual((self.files("pending"), self.files("done")), ([], [entry + ".json"]))

    def test_from_a_file_and_twice_is_once(self):
        self.write("work/s.sh", "echo one\necho two\n")
        self.assertEqual(self.call("add", "Two lines", "s.sh").returncode, 0)
        self.assertIn(b"already waiting", self.call("add", "Two lines", "-", text="echo one\necho two").stdout)
        self.assertEqual(len(self.files("pending")), 1)

    def test_refused(self):
        cases = {"no title": (" ", "ls"), "title too long": ("x" * 201, "ls"), "escape in the title": ("a\x1b[2J", "ls"),
                 "empty": ("t", " \n"), "escape": ("t", "echo \x1b[8m; rm x"), "carriage return": ("t", "rm x\recho hi"),
                 "bidi": ("t", "echo \u202e x"), "isolate": ("t", "echo \u2066 x"), "zero width": ("t", "l\u200bs"),
                 "no-break space": ("t", "ls\u00a0-l"), "line separator": ("t", "ls\u2028rm x"), "too large": ("t", "x" * 70000),
                 "variation selector": ("t", "echo \u2600\ufe0f"), "hangul filler": ("t", "ls\u3164-l"), "joiner": ("t", "l\u034fs"),
                 "braille blank": ("t", "ls\u2800-l"), "tag selector": ("t", "ls\U000e0101"),
                 "not utf-8": ("t", b"echo \xff"), "null": ("t", b"echo \x00")}
        for name, (title, text) in cases.items():
            with self.subTest(name):
                r = self.call("add", title, "-", text=text)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertRegex(r.stderr.decode(), r"^herdr-queue: .")
                self.assertNotIn(b"\x1b", r.stderr)
        self.assertEqual(self.files("pending"), [])
        self.assertEqual(self.call("add", "Ładny tytuł", "-", text="echo 'zażółć 🧪'\n\techo tab").returncode, 0)


class Popup(Base):
    def test_what_was_approved_runs_in_its_directory_and_leaves_the_queue(self):
        entry = self.add("Make a file", "echo \"$PWD\" >made")
        command = self.approve()
        self.assertFalse(os.path.exists(self.path("work/made")), "the popup itself runs nothing")
        self.assertIn(["tab", "create", "--workspace", "w1", "--cwd", self.work, "--focus"], self.calls("tab"))
        os.rename(self.work, self.path("elsewhere")), os.mkdir(self.work)
        self.assertIn("✓ done", self.window(command))
        with open(self.path("work/made")) as f:
            self.assertEqual(f.read().strip(), self.work)
        self.assertEqual((self.files("pending"), self.files("tickets"), self.files("done")), ([], [], [entry + ".json"]))
        self.assertIn("no approval", self.window(command))        # the ticket works once

    def test_enter_does_nothing_before_the_end_was_shown(self):
        self.add("Long", "\n".join("echo line%d" % i for i in range(40)))
        out = self.popup(1.5, "\r", 3.0, "\r", "\x1b", rows=20)
        self.assertEqual(self.calls("tab"), [])
        self.assertIn("A next", out)
        self.assertNotIn("A RUN", out[:out.index("line30")])
        self.popup(1.5, "\x1b[F", "\x1b", rows=20)                    # End does not count as reading
        self.assertEqual(self.calls("tab"), [])
        self.popup(1.5, "\r", 3.0, "\r", 4.5, "\r", 6.0, "\r", rows=20)
        self.assertEqual(len(self.calls("tab")), 1)

    def test_a_held_enter_approves_nothing(self):
        self.add("Two pages", "\n".join("echo line%d" % i for i in range(20)))
        self.popup(1.5, *["\r"] * 12, "\x1b", rows=20)              # one every 0.3 s, as a held key
        self.assertEqual(self.calls("tab"), [])

    def test_a_long_line_is_shown_whole(self):
        self.add("Long line", "echo " + "a" * 200 + "; touch hidden-at-the-end")
        out = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", self.popup(1.0, "\x1b", cols=60))
        self.assertIn("hidden-at-the-end", re.sub(r"[ │]", "", out))

    def test_no_row_reaches_past_the_edge_and_marks_are_shown(self):
        self.add("Wide", "echo " + "\U0001f1f5" * 60 + "\u6f22" * 40 + "e\u0301; touch hidden-at-the-end")
        out = self.popup(1.0, "\x1b", cols=60)
        self.assertIn("\x1b[?7l", out)
        rows = re.findall(r"│ ([^\x1b]*)", out)
        self.assertLessEqual(max(sum(1 if c.isascii() else 2 for c in row) for row in rows), 60 - 5)
        self.assertIn("e\\u{301};touchhidden-at-the-end", "".join(rows).replace(" ", ""))

    def test_a_doubled_enter_from_the_picker_approves_nothing(self):
        self.add("Short", "touch made")
        pid, fd = pty.fork()
        if pid == 0:
            time.sleep(0.3)                                       # until the size of the terminal is set
            os.execve(sys.executable, [sys.executable, "-B", SCRIPT], self.env)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        data, end = b"", time.time() + 15
        while b"\xe2\x94\x82 touch" not in data and time.time() < end:    # until the review is on the screen
            if select.select([fd], [], [], 0.3)[0]:
                data += os.read(fd, 65536)
        self.assertIn(b"\xe2\x94\x82 touch", data)
        os.write(fd, b"\r")
        time.sleep(0.4)
        self.assertEqual(self.calls("tab"), [])
        os.write(fd, b"\x1b")
        os.waitpid(pid, 0)
        os.close(fd)

    def test_escape_and_no_choice(self):
        self.add("Short", "touch made")
        self.popup(1.5, "\x1b")
        self.popup(PICK="")
        self.assertEqual((self.calls("tab"), len(self.files("pending")), self.files("tickets")), ([], 1, []))

    def test_x_twice_removes(self):
        self.add("Short", "touch made")
        self.popup(1.0, "\x7f", "\x1b", "\x1b")                       # any other key keeps it
        self.assertEqual(len(self.files("pending")), 1)
        self.popup(1.0, "\x7f", "\x7f")
        self.assertEqual((self.files("pending"), len(self.files("done")), self.calls("tab")), ([], 1, []))

    def test_several_in_order_stop_at_the_first_error(self):
        first, second, third = self.add("One", "echo 1 >>log"), self.add("Two", "echo 2 >>log; exit 3"), self.add("Three", "echo 3 >>log")
        out = self.window(self.approve("0 1 2"))
        with open(self.path("work/log")) as f:
            self.assertEqual(f.read(), "1\n2\n")
        self.assertIn("code 3", out)
        self.assertIn("Not run, they stay in the queue: 1", out)
        self.assertEqual(self.files("pending"), [second + ".json", third + ".json"])
        self.assertEqual(self.files("done"), [first + ".json"])

    def test_changed_after_the_approval_is_refused(self):
        entry = self.add("Short", "touch made")
        command = self.approve()
        path = os.path.join(self.queue, "pending", entry + ".json")
        with open(path) as f:
            data = json.load(f)
        with open(path, "w") as f:
            json.dump({**data, "text": "touch other"}, f)
        self.assertIn("not run", self.window(command))
        self.assertEqual(os.listdir(self.work), [])

    def test_run_without_or_with_an_old_approval(self):
        self.add("Short", "touch made")
        for ticket in ("0" * 32, "../pending/x", ""):
            self.assertEqual(self.call("run", ticket).returncode, 1)
        command = self.approve()
        path = os.path.join(self.queue, "tickets", self.files("tickets")[0])
        with open(path) as f:
            data = json.load(f)
        with open(path, "w") as f:
            json.dump({**data, "approved": data["approved"] - 3600}, f)
        self.assertIn("expired", self.window(command))
        self.assertEqual(os.listdir(self.work), [])

    def test_a_file_put_there_with_hidden_characters_is_left_out(self):
        entry = self.add("Short", "touch made")
        path = os.path.join(self.queue, "pending", entry + ".json")
        with open(path) as f:
            data = json.load(f)
        with open(path, "w") as f:
            json.dump({**data, "text": "ls \u202e"}, f)
        self.assertIn("Damaged entries left out: 1", self.popup("\r"))
        self.assertFalse(os.path.exists(self.path("list")))

    def test_empty_queue_and_no_window(self):
        self.assertIn("No command is waiting", self.popup("\r"))
        self.assertIn("Żadne polecenie nie czeka", self.popup("\r", KONZOLETO_LANG="pl"))
        self.add("Short", "sudo touch made")
        self.write("no-window", "")
        self.assertIn("Nothing was run", self.popup(1.5, "\r"))
        self.assertEqual((self.files("tickets"), len(self.files("pending"))), ([], 1))
        with open(self.path("list")) as f:
            self.assertIn("Short · now · sudo", f.read())

    def test_the_new_window_uses_the_same_data_directory(self):
        self.env["XDG_DATA_HOME"] = self.path("my data")
        self.add("Short", "touch made")
        command = self.approve()
        del self.env["XDG_DATA_HOME"]                             # a shell that does not have the variable
        self.assertIn("✓ done", self.window(command))
        self.assertEqual(os.listdir(self.work), ["made"])

    def test_environment_of_the_window_from_the_hook(self):
        self.write(".config/konzoleto/hooks/window-env", "#!/bin/sh\necho NO_MENU=1\necho garbage\n", 0o755)
        self.add("Short", "true")
        self.approve()
        self.assertIn(["--env", "NO_MENU=1", "--focus"], [c[-3:] for c in self.calls("tab")])


if __name__ == "__main__":
    unittest.main()
