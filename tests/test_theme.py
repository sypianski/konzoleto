"""Colour theme of the Konsole profile "Deck" (wspolne/theme.sh): dark by default, light on request.

    python3 -B -m unittest discover -s tests -p 'test_theme.py' -v

The installer and `install.sh theme` run in a temporary HOME with the fake Deck commands of test_konzoleto.py.
"""
import os
import re
import subprocess
import unittest

import test_konzoleto as tk   # the module, not its classes: importing classes would run their tests here a second time

ROOT = tk.ROOT
KONSOLE_DECK = tk.KONSOLE_DECK
SCHEMES = os.path.join(KONSOLE_DECK, "colorschemes")


def read(*path):
    with open(os.path.join(*path), encoding="utf-8") as f:
        return f.read()


class Theme(unittest.TestCase):
    setUp = tk.InstalatorKonsoleDeck.setUp
    tearDown = tk.InstalatorKonsoleDeck.tearDown
    inst = tk.InstalatorKonsoleDeck.inst

    def data(self, *name):
        return os.path.join(self.d.home, ".local", "share", "konsole", *name)

    def saved(self):
        path = os.path.join(self.d.home, ".config", "konzoleto", "theme")
        return read(path).strip() if os.path.exists(path) else None

    def scheme(self):
        return re.search(r"^ColorScheme=(.*)$", read(self.data("Deck.profile")), re.M).group(1)

    def theme(self, *args, **extra):
        return subprocess.run(["bash", os.path.join(ROOT, "install.sh"), "theme", *args], env=self.d.env(**extra),
                              capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)

    def switcher(self):
        """What a day/night switcher leaves behind: its own light profile and the light scheme, byte for byte the same."""
        os.makedirs(self.data(), exist_ok=True)
        with open(self.data("Day.profile"), "w", encoding="utf-8") as f:
            f.write("[Appearance]\nColorScheme=TokyoNightDay\n\n[General]\nName=Day\n")
        with open(self.data("TokyoNightDay.colorscheme"), "w", encoding="utf-8") as f:
            f.write(read(SCHEMES, "TokyoNightDay.colorscheme"))

    def test_default_installation_is_unchanged(self):
        r = self.inst()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(read(self.data("Deck.profile")), read(KONSOLE_DECK, "Deck.profile"))
        self.assertEqual(self.scheme(), "TokyoNight")
        self.assertIsNone(self.saved(), "the installer wrote a theme nobody chose")
        for name in os.listdir(SCHEMES):
            if name.endswith(".colorscheme"):
                self.assertEqual(read(self.data(name)), read(SCHEMES, name))
        self.assertIn("TokyoNightDay.colorscheme", os.listdir(self.data()))

    def test_scheme_files_are_complete(self):
        keys = None
        for name in ("TokyoNight", "TokyoNightDay", "CatppuccinMocha"):
            text = read(SCHEMES, name + ".colorscheme")
            sections = set(re.findall(r"^\[(\w+)\]$", text, re.M))
            for section in ["Background", "Foreground"] + ["Color%d" % i for i in range(8)]:
                for suffix in ("", "Intense"):
                    self.assertIn(section + suffix, sections, name)
            self.assertIn("Opacity=1\n", text, name)          # the profile is opaque on purpose
            keys = keys or sections
            self.assertEqual(sections, keys, name)
        self.assertIn("Description=Tokyo Night Day\n", read(SCHEMES, "TokyoNightDay.colorscheme"))
        notice = read(SCHEMES, "NOTICE.md")
        for name in os.listdir(SCHEMES):
            if name.endswith(".colorscheme"):
                self.assertIn("`%s`" % name, notice, "no origin and licence for " + name)
        self.assertIn("Apache License", read(SCHEMES, "LICENSE.Apache-2.0"))

    def test_light_from_the_environment_is_saved_and_survives_an_update(self):
        r = self.inst(KONZOLETO_THEME="light")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.scheme(), "TokyoNightDay")
        self.assertEqual(self.saved(), "light")
        expected = read(KONSOLE_DECK, "Deck.profile").replace("ColorScheme=TokyoNight\n", "ColorScheme=TokyoNightDay\n")
        self.assertEqual(read(self.data("Deck.profile")), expected, "only the scheme line may differ")
        r = self.inst()                                      # an update: no terminal, no variable
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.scheme(), "TokyoNightDay")
        r = self.inst(KONZOLETO_THEME="bogus")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Nieznany motyw: bogus", r.stderr)
        self.assertEqual(self.scheme(), "TokyoNightDay", "a bad value changed the saved theme")

    def test_theme_command(self):
        r = self.theme()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Motyw Konsole: dark", r.stdout)
        r = self.theme("light")                               # before installing: only saved
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.saved(), "light")
        self.assertIn("nie jest jeszcze zainstalowany", r.stdout)
        self.assertFalse(os.path.exists(self.data("Deck.profile")), "the theme command installed the profile by itself")
        self.assertEqual(self.inst().returncode, 0)
        self.assertEqual(self.scheme(), "TokyoNightDay")
        r = self.theme("dark")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.scheme(), "TokyoNight")
        self.assertEqual(read(self.data("Deck.profile")), read(KONSOLE_DECK, "Deck.profile"))
        self.assertIn("otwórz ją ponownie", r.stdout)
        r = self.theme("jasny", KONZOLETO_LANG="en")          # the Polish word works as well
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.scheme(), "TokyoNightDay")
        self.assertIn("Konsole theme: light. Close all Konsole windows", r.stdout)
        self.assertIn("Konsole theme: light", self.theme(KONZOLETO_LANG="en").stdout)
        r = self.theme("pink")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Nieznany motyw: pink", r.stderr)
        self.assertEqual(self.saved(), "light")

    def test_light_is_refused_next_to_a_day_night_switcher(self):
        self.switcher()
        self.assertEqual(self.inst().returncode, 0)
        r = self.theme("light")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Day.profile", r.stderr)
        self.assertIn("--force", r.stderr)
        self.assertIsNone(self.saved())
        self.assertEqual(self.scheme(), "TokyoNight")
        r = self.inst(KONZOLETO_THEME="light")                # the installer warns and goes on with the dark profile
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Day.profile", r.stderr)
        self.assertEqual(self.scheme(), "TokyoNight")
        self.assertEqual(read(self.data("Day.profile")).count("ColorScheme=TokyoNightDay"), 1, "the other profile was touched")
        r = self.theme("light", "--force")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.scheme(), "TokyoNightDay")
        self.assertEqual(self.theme("light").returncode, 0, "repeating an accepted choice must not be refused")

    def test_uninstall_leaves_the_scheme_of_another_tool(self):
        self.switcher()
        self.assertEqual(self.inst(KONZOLETO_THEME="light", KONZOLETO_THEME_FORCE="1").returncode, 0)
        self.assertEqual(self.scheme(), "TokyoNightDay")
        r = subprocess.run(["bash", os.path.join(KONSOLE_DECK, "uninstall.sh")], env=self.d.env(), capture_output=True,
                           text=True, timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.data("Deck.profile")))
        self.assertFalse(os.path.exists(self.data("TokyoNight.colorscheme")))
        self.assertTrue(os.path.exists(self.data("TokyoNightDay.colorscheme")), "the scheme of the other tool was removed")
        self.assertTrue(os.path.exists(self.data("Day.profile")))
        self.assertIsNone(self.saved(), "uninstalling left the saved theme behind")


if __name__ == "__main__":
    unittest.main()
