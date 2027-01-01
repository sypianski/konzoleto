"""The questions after a first installation from Butiko (wspolne/first_run.sh) on a pretend Deck.

    python3 -B -m unittest discover -s tests -p 'test_first_run.py' -v

Konsole is a stand-in: it writes down what it was asked to run and, when $ATRAPY/answers exists, runs it with those answers.
Nothing here can show how the window and the on-screen keyboard behave on a real Deck.
"""
import fcntl
import os
import subprocess
import tempfile
import time
import tomllib
import unittest

import test_konzoleto as tk   # the module, not its classes: importing classes would run their tests here a second time

SCRIPT = os.path.join(tk.ROOT, "wspolne", "first_run.sh")
RECIPE = os.path.join(tk.ROOT, "butiko", "nakladka.sh")


class FirstRun(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.d = tk.Deck(self._tmp.name)
        self.d.atrapa("konsole", r'''case "$*" in *--version*) echo "konsole 25.04.3"; exit ;; esac
echo "konsole $*" >> "$ATRAPY_LOG"
[ "$1 $2" = "--fullscreen -e" ] && [ -f "$ATRAPY/answers" ] && { shift 2; "$@" < "$ATRAPY/answers"; }
exit 0''')
        self.d.domyslne.update(XDG_CURRENT_DESKTOP="KDE", DISPLAY=":0", KONZOLETO_PRIVATE_DIR=tk.NO_OVERLAY, KONZOLETO_LANG="en")
        self.state = os.path.join(self.d.home, ".local", "state", "steamdeck", "first-run")

    def script(self, *args, answers="", **extra):
        return subprocess.run(["bash", SCRIPT, *args], env=self.d.env(**extra), input=answers, capture_output=True, text=True,
                              timeout=120)

    def write(self, path, text=""):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def has(self, name):
        return os.path.exists(os.path.join(self.state, name))

    def answer_consents(self):
        self.write(os.path.join(self.d.home, ".config", "konzoleto", "zgoda-steam"), "debug=nie\nlatki=nie\nrestart=nie\n")

    def windows(self, expected):
        """Number of question windows opened so far; an `auto` window is detached, so it may take a moment."""
        for _ in range(50):
            n = self.d.wywolania().count("first_run.sh run")
            if n >= expected:
                break
            time.sleep(0.05)
        time.sleep(0.2)
        return self.d.wywolania().count("first_run.sh run")

    def recipe(self, **extra):
        return self.d.run(["bash", RECIPE], BUTIKO_APP_ID="konsole-deck", BUTIKO_APP_DIR=tk.ROOT, timeout=120, **extra).stdout

    def test_recipe_opens_the_questions_once_in_desktop_mode(self):
        self.assertIn("window that is opening now", self.recipe())
        self.assertEqual(self.windows(1), 1)
        self.assertIn('Press "Open" at konzoleto', self.recipe())       # an update while they are still waiting
        self.assertEqual(self.windows(1), 1)

    def test_recipe_in_game_mode_opens_nothing(self):
        for extra in ({"XDG_CURRENT_DESKTOP": "gamescope"}, {"XDG_CURRENT_DESKTOP": ""}, {"DISPLAY": "", "WAYLAND_DISPLAY": ""}):
            with self.subTest(extra=extra):
                self.assertIn('Press "Open" at konzoleto', self.recipe(**extra))
                self.assertEqual(self.windows(0), 0)
                self.assertFalse(self.has("opened"), "the one automatic window must not be used up")

    def test_nothing_to_ask(self):
        self.answer_consents()
        out = self.recipe()
        self.assertNotIn("One thing is left", out)
        self.assertEqual(self.windows(0), 0)
        self.assertEqual(self.script("auto").returncode, 2)
        self.assertNotEqual(self.script("open").returncode, 0)

    def test_open_leads_to_the_questions_in_both_modes(self):
        for desktop in ("KDE", "gamescope"):
            self.assertEqual(self.script("open", XDG_CURRENT_DESKTOP=desktop).returncode, 0)
        self.assertEqual(self.windows(2), 2)

    def test_not_now_goes_on_to_the_terminal_and_is_remembered(self):
        self.write(os.path.join(self.d.atrapy, "answers"), "n\n\n")
        self.assertNotEqual(self.script("open").returncode, 0, "the launch goes on to the ordinary terminal")
        self.assertTrue(self.has("declined"))
        self.assertFalse(self.has("unfinished"))
        self.script("open")
        self.assertEqual(self.windows(1), 1)
        self.assertEqual(self.script("auto").returncode, 2)

    def test_a_closed_window_is_not_an_answer(self):
        self.write(os.path.join(self.d.atrapy, "answers"), "")
        self.assertEqual(self.script("open").returncode, 0)
        self.assertEqual([n for n in ("declined", "unfinished") if self.has(n)], [])
        self.assertFalse(os.path.exists(os.path.join(self.d.home, ".config", "konzoleto", "zgoda-steam")))

    def test_a_failed_installer_is_offered_again(self):
        """No SteamOS here, so `install.sh deck` refuses before any change."""
        release = os.path.join(self._tmp.name, "os-release")
        self.write(release, "ID=debian\n")
        r = self.script("run", answers="\n\n", KONZOLETO_OS_RELEASE=release)
        self.assertIn("interrupted (code 1)", r.stdout)
        self.assertTrue(self.has("unfinished"))
        self.answer_consents()
        self.assertEqual(self.script("open").returncode, 0, "unfinished counts even when the consents have answers")

    def test_a_finished_installer_ends_the_questions(self):
        release = os.path.join(self._tmp.name, "os-release")
        self.write(release, "ID=steamos\n")
        # without a terminal the installer asks nothing; the consents come from the variable a script would use
        r = self.script("run", answers="\n\n", KONZOLETO_OS_RELEASE=release, KONZOLETO_STEAM_ZGODA="nie", KONZOLETO_BEZ_UKLADU="1")
        self.assertNotIn("interrupted", r.stdout, r.stdout[-3000:] + r.stderr[-3000:])
        self.assertFalse(self.has("unfinished"))
        self.assertNotEqual(self.script("open").returncode, 0)

    def test_one_window_at_a_time(self):
        self.write(os.path.join(self.state, "lock"))
        with open(os.path.join(self.state, "lock")) as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            self.assertEqual(self.script("open").returncode, 0)
            self.assertEqual(self.windows(0), 0)
            self.assertIn("already open", self.script("run", answers="\n").stdout)

    def test_launch_of_the_entry(self):
        with open(os.path.join(tk.ROOT, "butiko", "apps.d", "konsole-deck.toml"), "rb") as f:
            (entry,) = tomllib.load(f)["app"]
        os.makedirs(os.path.join(self.d.home, "src"))
        self.write(os.path.join(self.d.home, ".config", "butiko", "recipes", "uruchom.sh"), 'echo "terminal" >> "$ATRAPY_LOG"\n')

        def launch():
            subprocess.run(["sh", "-c", entry["launch"]], env=self.d.env(), stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
            return self.d.wywolania().count("first_run.sh run"), self.d.wywolania().count("terminal\n")
        self.assertEqual(launch(), (0, 1), "an older clone without first_run.sh")
        os.symlink(tk.ROOT, os.path.join(self.d.home, "src", "konzoleto"))
        self.assertEqual(launch(), (1, 1))
        self.answer_consents()
        self.assertEqual(launch(), (1, 2))

    def test_uninstalling_forgets_the_state(self):
        self.recipe()
        self.assertTrue(self.has("opened"))
        self.d.run(["bash", os.path.join(tk.ROOT, "konsole-deck", "uninstall.sh")], timeout=60)
        self.assertFalse(os.path.exists(self.state))


if __name__ == "__main__":
    unittest.main()
