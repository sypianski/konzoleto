"""Popups and helpers of herdr/ in the cases that used to close the window without a word, lose data or trust hostile text:
empty and damaged lists, an unexpected error, hooks of the overlay, the usage log, closing a pane, the sidebar width.

    python3 -B -m unittest discover -s tests -p 'test_herdr_popups.py' -v

Nothing here talks to a real herdr: the API is a fake socket, programs are fakes in a temporary directory.
"""
import json
import os
import pty
import select
import socket
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest

import test_first_user as fu
from test_herdr_elsewhere import script

BIN = fu.BIN
LIB = os.path.join(fu.ROOT, "herdr", "lib")
sys.path.insert(0, LIB)
import konzoleto_sciezki  # noqa: E402


class Base(fu.Base):
    def write(self, name, text, mode="w", executable=False):
        path = os.path.join(self.home, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
            f.write(text)
        if executable:
            os.chmod(path, 0o755)
        return path

    def hook(self, name, body):
        return self.write(".config/konzoleto/hooks/" + name, "#!/bin/sh\n" + body + "\n", executable=True)

    def usage(self, *rows):
        return self.write(".local/share/herdr-menu/usage.tsv", "".join("\t".join(r) + "\n" for r in rows))

    def on_terminal(self, argv, **extra):
        """(exit code, everything written) of a program in a pseudo-terminal; it must end by itself."""
        pid, fd = pty.fork()
        if pid == 0:
            os.execvpe(argv[0], argv, self.env(TERM="xterm", **extra))
        data, end = b"", time.time() + 15
        while time.time() < end:
            if select.select([fd], [], [], 0.1)[0]:
                try:
                    chunk = os.read(fd, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                data += chunk
        else:
            os.kill(pid, 9)
        _, status = os.waitpid(pid, 0)
        os.close(fd)
        return os.waitstatus_to_exitcode(status), data.decode("utf-8", "replace")


class SaysWhy(Base):
    """A popup that has nothing to show, or breaks, leaves a sentence on the screen."""

    def popup(self, name, *args):
        return self.on_terminal([sys.executable, "-B", os.path.join(BIN, name), *args])

    def test_lists_without_a_single_choice(self):
        headers = self.write("headers.tsv", "a\t\x03HEAD\t-\na\t-\n")
        hidden = self.write("hidden.tsv", "#! zakładki\n#! ukryte menu\nmenu\tx\tone\tone\n")
        for path in (headers, hidden, self.write("empty.tsv", "")):
            code, text = self.popup("herdr-tabmenu", path)
            self.assertEqual(code, 1, text)
            self.assertIn("Empty list: " + path, text)
            self.assertNotIn("Traceback", text)

    def test_wheel_without_its_set(self):
        code, text = self.popup("herdr-kolo", self.write("menu.tsv", "menu\tx\tone\tone\n"), "", "prompty")
        self.assertEqual(code, 1)
        self.assertIn('No rows of the "koło" tab (set "prompty")', text)

    def test_empty_cheat_sheet(self):
        code, text = self.popup("herdr-sciagawka", self.write("empty.tsv", "# nothing\n"))
        self.assertEqual(code, 1)
        self.assertIn("Empty cheat sheet", text)

    def test_unexpected_error(self):
        code = "import sys; sys.path.insert(0, %r); sys.argv = ['herdr-x']; import konzoleto_sciezki as k; k.popup(lambda: 1 // 0)" % LIB
        rc, text = self.on_terminal([sys.executable, "-B", "-c", code])
        self.assertEqual(rc, 1)
        self.assertIn("Error in herdr-x: ", text)
        self.assertNotIn("Traceback", text)
        with open(os.path.join(self.home, ".local/share/herdr-menu/errors.log")) as f:
            self.assertIn("ZeroDivisionError", f.read())

    def test_opener_missing(self):
        self.mode("ssh")
        rc, text = self.on_terminal([os.path.join(BIN, "herdr-apertilo"), self.home])
        self.assertEqual(rc, 1)
        self.assertIn("open-file hook", text)


class DamagedFiles(Base):
    def test_a_list_with_bom_crlf_and_bad_bytes(self):
        path = self.write("menu.tsv", b"\xef\xbb\xbf#! skok\r\nx\tone\tfirst\r\nx\t\xff two\x1b[2J\tsecond\r\n", "wb")
        menu = script("herdr-tabmenu")
        self.assertEqual(menu.directives(path), {"skok": []})
        self.assertEqual(menu.load(path), (["x"], [[("one", "first"), ("\ufffd two[2J", "second")]]))

    def test_tabs_drop_control_characters(self):
        path = self.write("menu.tsv", "menu\tx\ta\x1b]0;b\u202e\tact\nmenu\ty\t-\nempty\tx\t-\n")
        self.assertEqual(script("herdr-tabmenu").load_tabs(path), [("menu", ["x"], [[("a]0;b", "act")]])])

    def test_wheel_labels_drop_control_characters(self):
        sets, _ = script("herdr-kolo").load(self.write("menu.tsv", "koło\tp\tA/🐝 a\x1b[2Jb\tact\n"))
        self.assertEqual(sets, [("p", [("A", "🐝", "a[2Jb", "act")])])

    def test_backlog_files(self):
        self.write("backlog/config.yml", "- not a mapping\n")
        self.write("backlog/tasks/a.md", b"\xef\xbb\xbf---\nid: TASK-1\ntitle: \"z\xff\"\nstatus: To Do\n---\n", "wb")
        module = script("herdr-zadania")
        if module.yaml is None:
            self.skipTest("no PyYAML here")
        self.assertEqual([t["id"] for t in module.load_tasks(self.home)], ["TASK-1"])

    def test_mark_all_keeps_what_the_filter_hides(self):
        toggle = script("herdr-zadania").toggle_all
        self.assertEqual(toggle(["T-9"], ["T-1", "T-2"]), ["T-9", "T-1", "T-2"])
        self.assertEqual(toggle(["T-1", "T-9", "T-2"], ["T-1", "T-2"]), ["T-9"])
        self.assertEqual(toggle(["T-1"], ["T-1", "T-2"]), ["T-1", "T-2"])


class UsageLog(Base):
    def test_only_the_end_of_a_long_log_is_read(self):
        path = self.usage(*[("2026-12-01T10:00:%02d" % i, "m", "g", "0", "1", "l", "a%d" % i) for i in range(60)])
        before = konzoleto_sciezki.USAGE_TAIL
        self.addCleanup(setattr, konzoleto_sciezki, "USAGE_TAIL", before)
        konzoleto_sciezki.USAGE_TAIL = 100
        self.assertEqual([f[6] for _, f in konzoleto_sciezki.usage_rows(path)], ["a58", "a59"])

    def test_damaged_lines_are_left_out(self):
        path = self.write("u.tsv", b"short\nno time\tm\tg\t0\t1\tl\ta\n2026-12-01T10:00:00\tm\tg\t0\t1\t\xff\ta\n", "wb")
        rows = konzoleto_sciezki.usage_rows(path)
        self.assertEqual([f[6] for _, f in rows], ["a"])
        self.assertEqual(rows[0][0], time.mktime(time.strptime("2026-12-01T10:00:00", "%Y-%m-%dT%H:%M:%S")))

    def test_no_file(self):
        self.assertEqual(konzoleto_sciezki.usage_rows("/nonexistent/x"), [])


class MenuActions(Base):
    """herdr-menu with a fake herdr: the actions of the overlay, shortcuts, and what cannot be started."""

    def setUp(self):
        super().setUp()
        reply = json.dumps({"result": {"pane": {"workspace_id": "w1", "tab_id": "t1", "cwd": "/tmp"}}})
        self.fake("herdr", 'echo "herdr $*" >> "%s"; case "$1 $2" in "pane current") echo \'%s\' ;; esac' % (self.log, reply))
        self.fake("sleep", ":")

    def menu(self, *args, **extra):
        return self.run_([os.path.join(BIN, "herdr-menu"), *args], HERDR_BIN_PATH=os.path.join(self.fakes, "herdr"),
                         HERDR_ACTIVE_PANE_ID="p1", **extra)

    def test_unknown_action(self):
        r = self.menu("akcja", "nothing")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Unknown menu action: herdr:nothing", r.stdout)

    def test_own_action(self):
        self.hook("menu-action", '[ "$1" = mine ] || exit 127; echo "$1 $PANE $WS $TAB $CWD" >> "%s"; exit 3' % self.log)
        r = self.menu("akcja", "mine")
        self.assertEqual((r.returncode, r.stdout), (3, ""))
        self.assertIn("mine p1 w1 t1 /tmp\n", self.calls())
        self.assertIn("Unknown menu action", self.menu("akcja", "other").stdout)

    def test_shortcut_without_a_label_and_with_crlf(self):
        self.write(".config/konzoleto/skroty.tsv", "1\t\t/first\r\n2\ttwo\t  /second\r\n")
        self.menu("skrot", "1")
        self.menu("skrot", "2")
        self.assertIn("herdr pane send-text p1 /first\n", self.calls())
        self.assertIn("herdr pane send-text p1   /second\n", self.calls())

    def test_what_cannot_be_scheduled_is_said(self):
        self.fake("systemd-run", "exit 1")
        self.assertEqual(self.menu("akcja", "paste").returncode, 1)
        self.assertRegex(self.calls(), r"notification show It did not work --body Could not start: .*herdr-wklej")


class Links(Base):
    LOG = ".local/share/herdr-menu/otwieranie.log"

    def send(self, *args):
        self.mode("lokalnie")
        self.run_([os.path.join(BIN, "herdr-wyslij"), "--tlo", *args], HERDR_BIN_PATH="true")
        with open(os.path.join(self.home, self.LOG), encoding="utf-8") as f:
            return f.read()

    def test_the_log_keeps_no_address_parameters(self):
        self.fake("xdg-open", 'echo "cannot open $1" >&2; exit 1')
        log = self.send("link", "https://user:pass@example.org/a?token=secret#part")
        self.assertIn("https://example.org/a", log)
        for word in ("secret", "pass", "token", "part"):
            self.assertNotIn(word, log)

    def test_the_log_is_trimmed(self):
        self.fake("xdg-open")
        self.write(self.LOG, "old line of the log\n" * 20000)
        self.assertLess(len(self.send("link", "https://example.org/a").splitlines()), 510)

    def files(self, text):
        self.hook("open-file", ":")
        talk = self.write(".local/bin/herdr-rozmowa", "#!/bin/sh\ncat <<'END'\n%s\nEND\n" % text, executable=True)
        self.assertTrue(talk)
        r = self.run_([os.path.join(BIN, "herdr-apertilo"), self.home, "p1"], HERDR_LISTA="1")
        return [l.split("\t")[2] for l in r.stdout.splitlines()]

    def test_files_named_in_a_conversation(self):
        doc = self.write("a b/x.pdf", "")
        plain = self.write("plain.pdf", "")
        started = time.time()
        found = self.files("see plain.pdf, and " + "/a" * 200000 + "\n")
        self.assertLess(time.time() - started, 8)
        self.assertEqual(found[0], plain)
        self.assertIn(doc, found)

    def test_a_file_name_with_control_characters_is_not_listed(self):
        self.write("bad\x1b[2J.pdf", "")
        self.assertEqual(self.files("bad\x1b[2J.pdf"), [])


class ClosePane(Base):
    def server(self, replies):
        """A fake herdr API: METHOD → result, or an Exception's text as an error; returns (path, list of calls)."""
        path, calls = os.path.join(self.tmp, "herdr.sock"), []
        srv = socket.socket(socket.AF_UNIX)
        srv.bind(path)
        srv.listen()
        self.addCleanup(srv.close)

        def serve():
            while True:
                try:
                    conn, _ = srv.accept()
                except OSError:
                    return
                with conn:
                    req = json.loads(conn.makefile().readline())
                    calls.append((req["method"], req["params"]))
                    reply = replies[req["method"]]
                    body = {"error": {"message": str(reply)}} if isinstance(reply, Exception) else {"result": reply}
                    conn.sendall(json.dumps(body).encode() + b"\n")
        threading.Thread(target=serve, daemon=True).start()
        return path, calls

    def close(self, replies):
        path, calls = self.server(replies)
        r = self.run_([sys.executable, "-B", os.path.join(BIN, "herdr-close-pane"), "b"], HERDR_SOCKET_PATH=path)
        self.assertNotIn("Traceback", r.stderr)
        return r, calls

    @staticmethod
    def layout(ratio):
        pane = lambda name: {"type": "pane", "pane_id": name}
        return {"layout": {"root": {"type": "split", "direction": "right", "ratio": ratio, "first": pane("a"), "second": {
            "type": "split", "direction": "right", "ratio": 0.5, "first": pane("b"), "second": pane("c")}}}}

    def test_even_layout_is_evened_out_in_the_tab_of_the_pane(self):
        r, calls = self.close({"layout.export": self.layout(0.3333), "pane.close": {}, "layout.set_split_ratio": {}})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(calls[:3], [("layout.export", {"pane_id": "b"}), ("pane.close", {"pane_id": "b"}), ("layout.export", {"pane_id": "a"})])
        self.assertTrue(calls[3:] and all(m == "layout.set_split_ratio" and p["pane_id"] == "a" for m, p in calls[3:]))

    def test_uneven_layout_stays(self):
        _, calls = self.close({"layout.export": self.layout(0.7), "pane.close": {}})
        self.assertEqual([m for m, _ in calls], ["layout.export", "pane.close"])

    def test_pane_closes_also_without_the_layout(self):
        r, calls = self.close({"layout.export": Exception("unknown method"), "pane.close": {}})
        self.assertEqual((r.returncode, calls[-1][0]), (0, "pane.close"))

    def test_refusal_is_said(self):
        r, _ = self.close({"layout.export": self.layout(0.7), "pane.close": Exception("no such pane")})
        self.assertEqual(r.returncode, 1)
        self.assertIn("Could not close the pane: no such pane", r.stderr)


class SidebarWidth(Base):
    def step(self, text, step="+3"):
        path = self.write("herdr.toml", textwrap.dedent(text))
        self.fake("herdr")
        r = self.run_([os.path.join(BIN, "herdr-sidebar-krok"), step], HERDR_CFG=path, HERDR_BIN_PATH=os.path.join(self.fakes, "herdr"))
        with open(path, encoding="utf-8") as f:
            return r, f.read()

    def learned(self):
        return os.path.exists(os.path.join(self.home, ".local/share/herdr-menu/usage.tsv"))

    def test_missing_lines_are_added(self):
        self.hook("sidebar-changed", 'echo hook >> "%s"' % self.log)
        r, text = self.step("[ui] # mine\nsidebar_width = 20\n[keys]\nprefix = \"ctrl+b\"\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        for name in ("sidebar_width", "sidebar_min_width", "sidebar_max_width"):
            self.assertIn(name + " = 23\n", text)
        self.assertEqual(self.calls(), "herdr server reload-config\nhook\n")
        self.assertTrue(self.learned())

    def test_no_section_at_all(self):
        _, text = self.step("[keys]\nprefix = \"ctrl+b\"\n", "-3")
        self.assertIn("[ui]\nsidebar_width = 23\n", text)

    def test_at_the_limit_nothing_is_learned(self):
        r, _ = self.step("[ui]\nsidebar_width = 70\nsidebar_min_width = 70\nsidebar_max_width = 70\n")
        self.assertEqual((r.returncode, self.calls(), self.learned()), (0, "", False))

    def test_broken_config_stays(self):
        r, text = self.step("[ui\nsidebar_width = 20\n")
        self.assertEqual((r.returncode, text, self.learned()), (1, "[ui\nsidebar_width = 20\n", False))
        self.assertNotIn("Traceback", r.stderr)


class NameTabs(Base):
    def test_polish_letters_stay_and_the_reply_is_cleaned(self):
        self.fake("herdr", '''case "$1 $2" in
"tab list") echo '{"result":{"tabs":[{"tab_id":"t1","label":"old"}]}}' ;;
"pane list") echo '{"result":{"panes":[]}}' ;;
"workspace list") echo '{"result":{"workspaces":[{"workspace_id":"w1","label":"demo"}]}}' ;;
*) echo "herdr $*" >> "%s" ;; esac''' % self.log)
        self.fake("claude", """echo '{"t1": "zażółć;gęślą-jaźń"}'""")
        run = lambda: self.run_([os.path.join(BIN, "herdr-nomizilo"), "w1"], HERDR_BIN_PATH="herdr")
        r = run()
        self.assertEqual(self.calls(), "herdr tab rename t1 zażółćgęślą-ja\n")
        self.assertEqual(r.stdout, "old              → zażółćgęślą-ja\nChanged: 1\n")
        self.fake("claude", r"printf 'no\033[2J json'")
        self.assertEqual(run().stdout, "The model did not return valid JSON.\nReply: no[2J json\n")


if __name__ == "__main__":
    unittest.main()
