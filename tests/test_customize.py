"""`install.sh customize`: the prompt that fits konzoleto to its user, and the facts of the repo the prompt relies on.

    python3 -B -m unittest discover -s tests -p 'test_customize.py' -v
"""
import os
import re
import tempfile
import unittest

import test_konzoleto as tk

PROMPT = os.path.join(tk.ROOT, "wspolne", "customize-prompt.md")
AGENTS = ("claude", "codex", "agy")


def read(*parts):
    with open(os.path.join(tk.ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class Command(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.d = tk.Deck(os.path.realpath(self._tmp.name))
        self.d.domyslne.update(KONZOLETO_PRIVATE_DIR=tk.NO_OVERLAY, KONZOLETO_LANG="en")
        self.d.domyslne["PATH"] = self.d.atrapy + ":/usr/bin:/bin"       # no real agent of this machine
        self.config = os.path.join(self.d.home, ".config", "konzoleto")
        self.menu = os.path.join(self.d.home, ".local", "bin", "herdr-menu")
        os.makedirs(self.config)
        os.makedirs(os.path.dirname(self.menu))
        open(self.menu, "w").close()
        for name in AGENTS:
            self.d.atrapa(name, 'printf "%s|" "${0##*/}" "$PWD" "$#" "$1" "${2:-}" > "$HOME/started"')

    def customize(self, answer="", terminal=True, args="", **extra):
        if terminal:
            extra["KONZOLETO_INTERAKTYWNIE"] = "1"
        code = f'bash "{tk.ROOT}/install.sh" customize {args} <<< {answer!r}'
        return self.d.run(["bash", "--norc", "-c", code], check=False, **extra)

    def started(self):
        path = os.path.join(self.d.home, "started")
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_without_a_terminal_only_the_prompt(self):
        r = self.customize("1", terminal=False)
        self.assertEqual((r.returncode, r.stdout), (0, read("wspolne", "customize-prompt.md")))
        self.assertIsNone(self.started())

    def test_default_answer_starts_nothing(self):
        for answer in ("", "y", "0", "4", "11"):
            r = self.customize(answer)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("Enter = no", r.stdout)
            self.assertIn(PROMPT, r.stdout)
            self.assertIsNone(self.started(), answer)

    def test_starts_the_chosen_agent_in_the_overlay(self):
        text = read("wspolne", "customize-prompt.md").rstrip("\n")
        for number, name in enumerate(AGENTS, 1):
            self.assertEqual(self.customize(str(number)).returncode, 0)
            wanted = ["2", "--prompt-interactive", text] if name == "agy" else ["1", text, ""]
            self.assertEqual(self.started().split("|")[:3], [name, self.config, wanted[0]])
            self.assertTrue(self.started().endswith("|".join(wanted) + "|"))

    def test_no_offer_where_the_menu_is_not(self):
        with open(os.path.join(self.config, "tryb"), "w") as f:
            f.write("ssh\n")
        self.assertIn("machine that runs herdr (there too", self.customize("1").stdout)
        os.remove(os.path.join(self.config, "tryb"))
        os.remove(self.menu)
        self.assertIn("machine that runs herdr (there too", self.customize("1").stdout)
        self.assertIsNone(self.started())

    def test_unknown_option(self):
        self.assertEqual(self.customize(args="--start").returncode, 2)

    def test_hint_until_there_is_an_own_menu(self):
        hint = ["bash", "--norc", "-euc", f'. "{tk.ROOT}/wspolne/customize.sh"; customize_hint']
        screen = ["bash", "--norc", "-euc", f'. "{tk.ROOT}/wspolne/summary.sh"; summary_deck "{tk.ROOT}"']
        self.assertNotIn("install.sh customize", self.d.run(screen).stdout)       # herdr not chosen yet: no menu to fit
        with open(os.path.join(self.config, "tryb"), "w") as f:
            f.write("lokalnie\n")
        for command in (hint, screen):
            self.assertIn("install.sh customize", self.d.run(command).stdout)
        open(os.path.join(self.config, "menu.tsv"), "w").close()
        for command in (hint, screen):
            self.assertNotIn("install.sh customize", self.d.run(command).stdout)


class PromptFacts(unittest.TestCase):
    """What the prompt tells the agent has to stay true."""

    def test_files_and_names_exist(self):
        text = read("wspolne", "customize-prompt.md")
        for path in set(re.findall(r"`((?:herdr/|README)[\w./-]+)`", text)):
            self.assertTrue(os.path.isfile(os.path.join(tk.ROOT, path)), path)
        self.assertIn("## Your own changes and updates\n", read("README.en.md"))
        menu = read("herdr", "menu.en.tsv")
        for key in ("prompty", "komendy", "praca", "sesja"):
            self.assertIn(f"`{key}`", text)
            self.assertIn(f"\nkoło\t{key}\t", menu)
        for skill in os.listdir(os.path.join(tk.ROOT, "skills")):
            self.assertIn(f"`{skill}`", text)
        self.assertIn("steamdeck/skills/installed.sha256", text)
        self.assertIn('"szeroki"', read("herdr", "bin", "herdr-menu-siatka"))
        self.assertIn("HERDR_MENU_UKLAD", read("herdr", "bin", "herdr-menu-siatka"))


if __name__ == "__main__":
    unittest.main()
