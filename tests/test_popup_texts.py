"""Interface texts of the herdr popups in both languages, and footers that fit a narrow popup.

    python3 -B -m unittest discover -s tests -p 'test_popup_texts.py' -v

Covers what a user of the default menu sees with KONZOLETO_LANG=en: the confirmation titles, the picker behind "Copy a
command" / "Link on the Deck" / "Open on the Deck" / tools, the backlog tasks popup, the project picker, and the bash
scripts that feed them. Popups run in a pseudo-terminal of a set size without the HERDR_* variables, with a temporary
HOME, and are closed with Esc: nothing is sent anywhere.
"""
import ast
import fcntl
import importlib
import importlib.machinery
import importlib.util
import os
import pty
import re
import select
import struct
import sys
import tempfile
import termios
import time
import unittest

import test_konzoleto as tk   # the module, not its classes: importing classes would run their tests here a second time

HERDR = tk.HERDR
BIN = os.path.join(HERDR, "bin")
POLISH = re.compile("[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ„]")     # „ opens a Polish quotation; ” also closes an English one
KEYS = ("koło",)                                 # names from the menu list that English messages quote as they are
BASH_POPUPS = {"herdr-kopiilo": "KOP", "herdr-ligilo": "LIG", "herdr-apertilo": "APE", "herdr-narzedzia": "NAR",
               "herdr-wyslij": "WYS"}


def screen(argv, lang, cols, rows, timeout=10):
    """Text the popup writes before it is closed with Esc (escape sequences removed)."""
    tmp = tempfile.mkdtemp()
    pid, fd = pty.fork()
    if pid == 0:
        fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        env = {k: v for k, v in os.environ.items() if not k.startswith(("HERDR_", "KONZOLETO_", "LC_", "LANG"))}
        env.update(HOME=tmp, XDG_STATE_HOME=os.path.join(tmp, "state"), XDG_DATA_HOME=os.path.join(tmp, "data"),
                   XDG_CONFIG_HOME=os.path.join(tmp, "config"), KONZOLETO_LANG=lang, TERM="xterm-256color")
        os.execve(sys.executable, [sys.executable, "-B"] + argv, env)
    data, sent, deadline = b"", False, time.time() + timeout
    try:
        while time.time() < deadline:
            if select.select([fd], [], [], 0.05)[0]:
                try:
                    chunk = os.read(fd, 1 << 16)
                except OSError:
                    break
                if not chunk:
                    break
                data += chunk
            elif data and not sent:
                time.sleep(0.3)
                os.write(fd, b"\x1b")
                sent = True
        done, _ = os.waitpid(pid, os.WNOHANG)
        if not done:
            os.kill(pid, 15)
            os.waitpid(pid, 0)
    finally:
        os.close(fd)
    text = data.decode("utf-8", "replace")
    text = re.sub(r"\x1b\[\d*;?\d*H", "\n", text)                      # a cursor jump starts a new piece of text
    return re.sub(r"\x1b\][^\x07]*\x07|\x1b\[[0-9;?]*[A-Za-z]", "", text)


def text_tables(path):
    """{key: (polish, english)} from every konzoleto_sciezki.Teksty({...}) call of a Python script."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    found = {}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "Teksty" and node.args
                and isinstance(node.args[0], ast.Dict)):
            continue
        for key, value in zip(node.args[0].keys, node.args[0].values):
            if isinstance(value, ast.Tuple) and len(value.elts) == 2 and all(isinstance(e, ast.Constant) for e in value.elts):
                found[key.value] = (value.elts[0].value, value.elts[1].value)
    return found


class Confirmation(unittest.TestCase):
    POPUP = os.path.join(BIN, "herdr-potwierdz")

    def test_named_prompts_follow_the_language(self):
        for name, polish, english in (("close_window", "Zamknąć okno?", "Close the window?"),
                                      ("close_pane", "Zamknąć pane?", "Close the pane?")):
            with self.subTest(prompt=name):
                self.assertIn(polish, screen([self.POPUP, "--prompt", name], "pl", 34, 7))
                en = screen([self.POPUP, "--prompt", name], "en", 34, 7)
                self.assertIn(english, en)
                self.assertIn("Yes, close", en)
                self.assertIsNone(POLISH.search(en), en)

    def test_a_title_given_as_text_is_shown_as_is(self):
        self.assertIn("Really?", screen([self.POPUP, "Really?"], "pl", 34, 7))
        self.assertIn("Are you sure?", screen([self.POPUP, "--prompt", "no-such-prompt"], "en", 34, 7))

    def test_callers_ask_by_name(self):
        with open(os.path.join(BIN, "herdr-zamknij-okno"), encoding="utf-8") as f:
            self.assertIn("herdr-potwierdz\" --prompt close_window", f.read())
        with open(os.path.join(HERDR, "config-pad.toml"), encoding="utf-8") as f:
            pad = f.read()
        self.assertIn("herdr-potwierdz --prompt close_pane", pad)
        self.assertNotRegex(pad, r"herdr-potwierdz '")


class Picker(unittest.TestCase):
    POPUP = os.path.join(BIN, "herdr-wybierak")

    def items(self):
        f = tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False, encoding="utf-8")
        f.write("#=\tGroup A\t2\n" + "".join("g\titem %d\tv%d\n" % (i, i) for i in range(1, 5)))
        f.close()
        self.addCleanup(os.unlink, f.name)
        return f.name

    def test_hints_in_both_languages(self):
        pl, en = (screen([self.POPUP, self.items()], lang, 70, 12) for lang in ("pl", "en"))
        for text in ("wybierz", "+2 starszych", "↑↓ wybór · X zaznacz po kolei · / szukaj · A otwórz · Esc"):
            self.assertIn(text, pl)
        for text in ("choose", "+2 older", "↑↓ choose · X mark in order · / search · A open · Esc"):
            self.assertIn(text, en)
        self.assertIsNone(POLISH.search(en), en)

    def test_callers_pass_translated_title_and_verb(self):
        for script, prefix in BASH_POPUPS.items():
            if script == "herdr-wyslij":
                continue
            with self.subTest(script=script):
                with open(os.path.join(BIN, script), encoding="utf-8") as f:
                    code = f.read()
                self.assertRegex(code, r'"\$%s_T_TITLE" "\$%s_T_VERB"\)' % (prefix, prefix))


class BashTexts(unittest.TestCase):
    def test_every_text_has_both_versions(self):
        for script, prefix in BASH_POPUPS.items():
            with self.subTest(script=script):
                path = os.path.join(BIN, script)
                with open(path, encoding="utf-8") as f:
                    code = f.read()
                self.assertIn("wspolne/jezyk.sh", code)
                self.assertIn("jezyk_wybierz %s\n" % prefix, code)
                texts = tk.JezykKomunikatow._teksty(path)
                self.assertTrue(texts)
                for (pref, name), versions in texts.items():
                    self.assertEqual(sorted(versions), ["E", "T"], "%s_%s" % (pref, name))
                    self.assertEqual(versions["T"].count("%s"), versions["E"].count("%s"), name)
                    self.assertNotEqual(versions["T"], versions["E"], name)
                    self.assertIsNone(POLISH.search(versions["E"]), name)

    def test_english_run_of_the_text_block(self):
        """The block of each script, run alone: English with KONZOLETO_LANG=en, Polish with pl."""
        import subprocess
        for script, prefix in BASH_POPUPS.items():
            with open(os.path.join(BIN, script), encoding="utf-8") as f:
                code = f.read()
            block = re.search(r"^%s_T_.*?^jezyk_wybierz %s$" % (prefix, prefix), code, re.S | re.M).group(0)
            first = re.match(r"(%s_T_\w+)=" % prefix, block).group(1)
            prog = '. "%s"\n%s\nprintf "%%s" "$%s"' % (os.path.join(tk.ROOT, "wspolne", "jezyk.sh"), block, first)
            out = {}
            for lang in ("pl", "en"):
                env = {"PATH": os.environ["PATH"], "HOME": tempfile.gettempdir(), "KONZOLETO_LANG": lang}
                out[lang] = subprocess.run(["bash", "-c", prog], env=env, capture_output=True, text=True).stdout
            with self.subTest(script=script):
                self.assertTrue(out["pl"] and out["en"])
                self.assertNotEqual(out["pl"], out["en"])
                self.assertIsNone(POLISH.search(out["en"]), out["en"])


class PythonTexts(unittest.TestCase):
    SCRIPTS = ("herdr-tabmenu", "herdr-menu-siatka", "herdr-potwierdz", "herdr-sciagawka", "herdr-kolo", "herdr-wybierak",
               "herdr-zadania", "herdr-projekty")

    def test_tables_are_complete(self):
        for script in self.SCRIPTS:
            tables = text_tables(os.path.join(BIN, script))
            self.assertTrue(tables, script)
            for key, (polish, english) in tables.items():
                with self.subTest(script=script, key=key):
                    self.assertTrue(polish and english)
                    self.assertEqual(polish.count("%"), english.count("%"))
                    for menu_key in KEYS:
                        english = english.replace('"%s"' % menu_key, "")
                    self.assertIsNone(POLISH.search(english), english)

    def test_column_and_set_names(self):
        sys.path.insert(0, os.path.join(HERDR, "lib"))
        K = importlib.import_module("konzoleto_sciezki")
        for name, english in (("koło", "wheel"), ("ostatnie", "recent"), ("bez grupy", "no group")):
            self.assertEqual(K.kategoria(name, "en"), english)
            self.assertEqual(K.kategoria(name, "pl"), name)


class TasksPopup(unittest.TestCase):
    POPUP = os.path.join(BIN, "herdr-zadania")

    def setUp(self):
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("herdr-zadania needs PyYAML")
        self.root = tempfile.mkdtemp()
        tasks = os.path.join(self.root, "backlog", "tasks")
        os.makedirs(tasks)
        with open(os.path.join(tasks, "task-1 - First.md"), "w", encoding="utf-8") as f:
            f.write("---\nid: TASK-1\ntitle: First thing\nstatus: To Do\n---\n")

    def test_bar_panel_and_hints_in_both_languages(self):
        pl, en = (screen([self.POPUP, self.root], lang, 100, 20) for lang in ("pl", "en"))
        for text in ("zadania · ", "ważność", "najnowsze", "bez priorytetu", "Wyślij do agenta", "L1 R1 sortowanie"):
            self.assertIn(text, pl)
        for text in ("tasks · ", "priority", "newest", "no priority", "Send to the agent", "L1 R1 sorting", "m send"):
            self.assertIn(text, en)
        self.assertIsNone(POLISH.search(en), en)

    def test_sort_modes_stay_keys(self):
        """--lista takes the Polish mode names in both languages (the pad bindings and scripts pass them)."""
        import subprocess
        for lang in ("pl", "en"):
            env = {"PATH": os.environ["PATH"], "HOME": tempfile.gettempdir(), "KONZOLETO_LANG": lang}
            r = subprocess.run([sys.executable, "-B", self.POPUP, "--lista", "numer", self.root], env=env,
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("TASK-1", r.stdout)


class Footers(unittest.TestCase):
    """A popup next to the sidebar is narrow (103 columns of the Deck minus the sidebar, then 80–96 %): the footer has
    to stay readable there."""

    def tabmenu(self):
        loader = importlib.machinery.SourceFileLoader("tabmenu_footers", os.path.join(BIN, "herdr-tabmenu"))
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader("tabmenu_footers", loader))
        loader.exec_module(module)
        return module

    def test_hint_keeps_the_position_when_cut(self):
        T = self.tabmenu()
        hint = "←→ column 1/2 · L1 R1 category · m more · / search · Enter · Esc    3/15 ▼"
        self.assertEqual(T.fit_hint(hint, "3/15 ▼", 100), hint)
        cut = T.fit_hint(hint, "3/15 ▼", 40)
        self.assertLessEqual(T.dw(cut), 40)
        self.assertTrue(cut.endswith("  3/15 ▼"), cut)
        self.assertIn("…", cut)
        self.assertEqual(T.fit_hint("no status here", "", 6), T.clip("no status here", 6))

    def test_menu_footer_shows_the_position_at_every_width(self):
        for lang, menu in (("pl", "menu.tsv"), ("en", "menu.en.tsv")):
            for cols in (61, 73, 98):
                with self.subTest(lang=lang, cols=cols):
                    out = screen([os.path.join(BIN, "herdr-menu-siatka"), os.path.join(HERDR, menu)], lang, cols, 27)
                    last = [line for line in out.split("\n") if line.strip()][-1]
                    self.assertRegex(last, r"\b1/\d+\s*[▲▼]*\s*$")
                    self.assertNotIn("…", last)

    def test_cheat_sheet_footer_wraps_instead_of_cutting(self):
        for lang, texts in (("pl", ("L4 + R4 uwaga głosowa", "B albo A zamyka")), ("en", ("L4 + R4 voice note", "B or A closes"))):
            for cols in (44, 61, 77, 100):
                with self.subTest(lang=lang, cols=cols):
                    out = screen([os.path.join(BIN, "herdr-sciagawka")], lang, cols, 26)
                    for text in texts:
                        self.assertIn(text, out)

    def test_cheat_sheet_frame_height_matches_the_footer(self):
        sys.path.insert(0, os.path.join(HERDR, "lib"))
        loader = importlib.machinery.SourceFileLoader("sciagawka_footers", os.path.join(BIN, "herdr-sciagawka"))
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader("sciagawka_footers", loader))
        loader.exec_module(module)
        colours = module.kolory("ciemny")
        for width in (30, 44, 61, 77, 100, 140):
            for question in (False, True):
                with self.subTest(width=width, question=question):
                    lines = module.stopka(question, 0, 0, width, colours)
                    self.assertEqual(len(lines), module.linie_stopki(width))
                    for line in lines:
                        self.assertLessEqual(module.dw(module.ANSI.sub("", line)), width)


class SendInBackground(unittest.TestCase):
    """herdr-wyslij hands its items to a transient systemd unit without letting systemd expand $VAR in them."""

    def test_items_reach_systemd_run_unexpanded(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            record = os.path.join(tmp, "args")
            fake = os.path.join(tmp, "systemd-run")
            with open(fake, "w", encoding="utf-8") as f:
                f.write('#!/usr/bin/env bash\nprintf "%s\\n" "$@" > "$RECORD"\n')
            os.chmod(fake, 0o755)
            env = dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"], HOME=tmp, RECORD=record)
            item = "https://example.org/?q=$HOME&r=${RECORD}"
            done = subprocess.run(["bash", os.path.join(BIN, "herdr-wyslij"), "link", item],
                                  env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(done.returncode, 0, done.stderr)
            with open(record, encoding="utf-8") as f:
                args = f.read().splitlines()
        self.assertIn("--expand-environment=no", args)
        self.assertLess(args.index("--expand-environment=no"), args.index("--tlo"))
        self.assertEqual(args[-2:], ["link", item])


if __name__ == "__main__":
    unittest.main()
