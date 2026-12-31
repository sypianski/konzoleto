"""Title of the wheel popup (herdr/bin/herdr-kolo) in both interface languages.

    python3 -B -m unittest discover -s tests -p 'test_wheel_title.py' -v

The set name in the menu list ("prompty", "komendy", "praca", "sesja") is a key: the pad bindings open a wheel by it, the
usage log and the accent colours use it. Only what is drawn above the grid follows the language. The popup runs in a
pseudo-terminal without the HERDR_* variables, with a temporary HOME, and is closed with Esc: nothing is sent anywhere.
"""
import os
import pty
import re
import select
import sys
import tempfile
import time
import tomllib
import unittest

import test_konzoleto as tk   # the module, not its classes: importing classes would run their tests here a second time

HERDR = tk.HERDR
WHEEL = os.path.join(HERDR, "bin", "herdr-kolo")
SETS = {"prompty": "prompts", "komendy": "commands", "praca": "work", "sesja": "session"}


def wheel_sets(path):
    with open(path, encoding="utf-8") as f:
        rows = [line.split("\t") for line in f if line.startswith("koło\t")]
    return {r[1].partition("+")[0] for r in rows}


class WheelTitle(unittest.TestCase):
    def screen(self, lang, menu, only, direction=""):
        """What the popup draws before it is closed with Esc (ANSI sequences removed)."""
        tmp = tempfile.mkdtemp()
        pid, fd = pty.fork()
        if pid == 0:
            env = {k: v for k, v in os.environ.items() if not k.startswith(("HERDR_", "KONZOLETO_", "LC_", "LANG"))}
            env.update(HOME=tmp, XDG_STATE_HOME=os.path.join(tmp, "state"), XDG_DATA_HOME=os.path.join(tmp, "data"),
                       XDG_CONFIG_HOME=os.path.join(tmp, "config"), KONZOLETO_LANG=lang, TERM="xterm-256color")
            os.execve(sys.executable, [sys.executable, "-B", WHEEL, menu, direction, only], env)
        data, sent, deadline = b"", False, time.time() + 10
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
        return re.sub(r"\x1b\][^\x07]*\x07|\x1b\[[0-9;?]*[A-Za-z]", "", data.decode("utf-8", "replace"))

    def test_default_sets_have_an_english_name(self):
        import importlib
        sys.path.insert(0, os.path.join(HERDR, "lib"))
        K = importlib.import_module("konzoleto_sciezki")
        for menu in ("menu.tsv", "menu.en.tsv"):
            sets = wheel_sets(os.path.join(HERDR, menu))
            self.assertEqual(sets, set(SETS), menu + ": the wheel sets are keys and stay the same in both lists")
        for name, english in SETS.items():
            self.assertEqual(K.kategoria(name, "en"), english)
            self.assertEqual(K.kategoria(name, "pl"), name)

    def test_bindings_open_the_sets_by_their_key(self):
        with open(os.path.join(HERDR, "config-pad.toml"), "rb") as f:
            commands = [c.get("command", "") for c in tomllib.load(f)["keys"]["command"]]
        opened = {m.group(1) for c in commands for m in [re.search(r"herdr-menu koło \S+ (\S+)$", c)] if m}
        self.assertEqual(opened, set(SETS))

    def test_title_follows_the_language(self):
        english = self.screen("en", os.path.join(HERDR, "menu.en.tsv"), "prompty")
        self.assertIn("── prompts ──", english)
        self.assertNotIn("prompty", english)
        self.assertIn("A send · B close", english)
        polish = self.screen("pl", os.path.join(HERDR, "menu.tsv"), "prompty")
        self.assertIn("── prompty ──", polish)
        self.assertIn("A wyślij · B zamknij", polish)
        self.assertNotIn("prompts", polish)

    def test_every_set_and_the_switcher(self):
        for name, english in SETS.items():
            self.assertIn("── %s ──" % english, self.screen("en", os.path.join(HERDR, "menu.en.tsv"), name), name)
        self.assertIn("◂ prompts ▸", self.screen("en", os.path.join(HERDR, "menu.en.tsv"), ""))   # all sets: L1/R1 switch

    def test_own_set_names_are_left_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            menu = os.path.join(tmp, "menu.tsv")
            with open(menu, "w", encoding="utf-8") as f:
                f.write("koło\tmoje\tA pierwsze\techo 1\nkoło\tmoje\tB drugie\techo 2\nkoło\tmoje+X\tC trzecie\techo 3\n")
            english = self.screen("en", menu, "moje")
            self.assertIn("── moje ──", english)
            self.assertIn("A send · X/Y variant", english)      # the set has variants: the hint names X/Y
            self.assertIn("B close", english)
            self.assertIn("A wyślij · X/Y wariant", self.screen("pl", menu, "moje"))

    @tk.needs_private
    def test_author_menu_in_polish_is_unchanged(self):
        menu = os.path.join(tk.ROOT, "private", "menu.tsv")
        for name in sorted(wheel_sets(menu)):
            self.assertIn("── %s ──" % name, self.screen("pl", menu, name), name)


if __name__ == "__main__":
    unittest.main()
