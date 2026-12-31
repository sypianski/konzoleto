"""The uninstaller from the application menu (wspolne/uninstaller.sh, wspolne/uninstall_entry.sh) on a pretend Deck.

    python3 -B -m unittest discover -s tests -p 'test_uninstaller.py' -v

A temporary HOME with a pretend Steam and a clone of this tree in ~/src/konzoleto; windows (kdialog), Steam and Konsole
are stand-ins. Covered: consent and refusal, Steam closed / running / hanging / in Game Mode, a clone with changes or
unpushed commits, an installation that broke half-way, other people's files, the Butiko entries. Nothing here can show
how the menu item and the windows look on a real Deck.
"""
import os
import shutil
import subprocess
import tempfile
import unittest

import test_konzoleto as tk   # the module, not its classes: importing classes would run their tests here a second time

GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false"]
LEFT_OUT = {".git", "__pycache__", "private", "site", "backlog", "decyzje", "handoff", "release", "tests", "konsole-mac", "art",
            ".pytest_cache"}


class Uninstaller(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = os.path.realpath(self._tmp.name)
        self.d = tk.Deck(self.tmp)
        self.d.atrapa("pgrep", 'case "$*" in *SteamLaunch*) exit 1 ;; *gamescope*) [ -f "$ATRAPY/game-mode" ] ;; *konsole*) exit 1 ;; '
                               '*steam*) [ -f "$ATRAPY/steam-runs" ] && echo 4242 ;; *) exit 1 ;; esac')
        self.d.atrapa("steam", 'echo "steam $*" >> "$ATRAPY_LOG"; [ -f "$ATRAPY/steam-hangs" ] || rm -f "$ATRAPY/steam-runs"')
        # kdialog: a radiolist takes the next line of $ATRAPY/answers (none left = the window was closed)
        self.d.atrapa("kdialog", r'''printf 'kdialog %s\n' "$*" >> "$ATRAPY_LOG"
case "$*" in *--radiolist*) a=$(head -n 1 "$ATRAPY/answers" 2>/dev/null); sed -i 1d "$ATRAPY/answers" 2>/dev/null
  [ -n "$a" ] || exit 1; echo "$a" ;; esac''')
        self.d.domyslne.update(KONZOLETO_INTERAKTYWNIE="1", XDG_CURRENT_DESKTOP="KDE", KONZOLETO_STEAM_CZEKAJ="1",
                               KONZOLETO_PRIVATE_DIR=tk.NO_OVERLAY, SHELL="/usr/bin/fish", TMPDIR=self.tmp)
        self.shortcuts = tk._fake_steam(self.d.home)
        self.repo = os.path.join(self.d.home, "src", "konzoleto")
        shutil.copytree(tk.ROOT, self.repo, symlinks=True, ignore=lambda _d, names: [n for n in names if n in LEFT_OUT])
        self.git("init", "-q", "-b", "master")
        self.git("remote", "add", "origin", "https://github.com/sypianski/konzoleto.git")
        self.commit()
        self.git("update-ref", "refs/remotes/origin/master", "HEAD")
        self.entry = self.path(".local", "share", "applications", "konzoleto-uninstall.desktop")
        self.profile = self.path(".local", "share", "konsole", "Deck.profile")
        self.own = self.path(".config", "konzoleto", "menu.tsv")

    def tearDown(self):
        self._tmp.cleanup()

    def path(self, *parts):
        return os.path.join(self.d.home, *parts)

    def git(self, *args):
        subprocess.run([*GIT, "-C", self.repo, *args], check=True, capture_output=True)

    def commit(self):
        self.git("add", "-A", "-f")                                     # whatever the global excludes say
        self.git("commit", "-q", "-m", "x")

    def flag(self, name):
        open(os.path.join(self.d.atrapy, name), "w").close()

    def write(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def read(self, path):
        with open(path) as f:
            return f.read()

    def install(self, **extra):
        r = subprocess.run(["bash", os.path.join(self.repo, "konsole-deck", "install.sh")], capture_output=True, text=True,
                           env=self.d.env(KONZOLETO_BEZ_UKLADU="1", **extra), timeout=60, stdin=subprocess.DEVNULL)
        self.d.run(["bash", os.path.join(self.repo, "menuo-deck", "install.sh")])
        return r

    def uninstall(self, answers, *args, **extra):
        r = subprocess.run(["bash", os.path.join(self.repo, "wspolne", "uninstaller.sh"), *args], env=self.d.env(**extra),
                           input=answers, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.stderr, "")
        return r

    def snapshot(self):
        return sorted(os.path.join(p, f) for p, _d, files in os.walk(self.d.home) for f in files)

    # --- the menu item ----------------------------------------------------------------------------------------------

    def test_menu_item(self):
        self.assertEqual(self.install().returncode, 0)
        text = self.read(self.entry)
        self.assertIn("Name=Uninstall konzoleto\nName[pl]=Odinstaluj konzoleto\n", text)
        self.assertIn(f'Exec=bash "{self.repo}/wspolne/uninstaller.sh" --menu\n', text)
        self.assertTrue(os.access(os.path.join(self.repo, "wspolne", "uninstaller.sh"), os.X_OK), "TryExec needs the x bit")
        self.install()                                                     # an update keeps one item and makes no backup
        self.assertFalse(os.path.exists(self.path(".local", "state", "steamdeck", "uninstaller", "kopia")))

    # --- consent and refusal ----------------------------------------------------------------------------------------

    def test_refusal_changes_nothing(self):
        self.install()
        self.flag("steam-runs")
        before = self.snapshot()
        for answers in ("", "\n", "n\n", "what\n"):
            with self.subTest(answers=answers):
                r = self.uninstall(answers)
                self.assertEqual(r.returncode, 0)
                self.assertIn("Zniknie:", r.stdout)
                self.assertIn("Zostanie:", r.stdout)
                self.assertIn("Nic nie zmieniono.", r.stdout)
                self.assertEqual(self.snapshot(), before)
        self.assertNotIn("shutdown", self.d.wywolania())

    def test_without_a_terminal_nothing_is_asked_or_changed(self):
        self.install()
        before = self.snapshot()
        r = subprocess.run(["bash", os.path.join(self.repo, "wspolne", "uninstaller.sh")], capture_output=True, text=True,
                           env=self.d.env(KONZOLETO_INTERAKTYWNIE=""), input="y\ny\ny\n", timeout=30)
        self.assertEqual(r.returncode, 2)
        self.assertIn("install.sh deck --uninstall", r.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_not_installed(self):
        r = self.uninstall("y\ny\ny\n")
        self.assertIn("nie jest zainstalowane", r.stdout)
        self.assertTrue(os.path.isdir(self.repo))

    def test_butiko_is_asked_about_and_stays_by_default(self):
        self.install()
        state = self.path(".local", "state", "steamdeck", "butiko")
        app = self.path("Applications", "Butiko.AppImage")
        for answers, left in (("y\n\n\n", True), ("y\ny\n\n", False)):
            with self.subTest(answers=answers):
                self.install()
                self.write(app, "x")
                self.write(os.path.join(state, "companion"), "sum\n")
                self.write(os.path.join(state, "companion-installer.sh"), 'rm "$HOME/Applications/Butiko.AppImage"; echo "Butiko removed"\n')
                r = self.uninstall(answers)
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertIn("Usunąć też sklep Butiko?", r.stdout)
                self.assertEqual(os.path.exists(app), left)
                self.assertEqual("Butiko removed" in r.stdout, not left)

    def test_everything_in_one_run(self):
        self.install()
        self.write(self.own, "mine\n")
        self.d.run(["python3", "-B", os.path.join(self.repo, "konsole-deck", "steam-input", "skrot_konsole.py"), "dodaj"])
        self.flag("steam-runs")
        r = self.uninstall("y\ny\ny\ny\n")                                  # uninstall, Steam, own lists, folder
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("steam -shutdown", self.d.wywolania())
        for gone in (self.profile, self.entry, self.repo, os.path.dirname(self.own)):
            self.assertFalse(os.path.exists(gone), gone)
        with open(self.shortcuts, "rb") as f:
            left = f.read()
        self.assertNotIn(b"konzoleto", left)
        self.assertIn(b"Cudza gra", left)
        self.assertEqual(os.listdir(self.path(".local", "state", "steamdeck")), [])

    def test_the_folder_and_own_lists_stay_by_default(self):
        self.install()
        self.write(self.own, "mine\n")
        r = self.uninstall("y\n")
        self.assertIn("menu.tsv", r.stdout)
        self.assertIn("jest odinstalowane", r.stdout)
        self.assertEqual(self.read(self.own), "mine\n")
        self.assertTrue(os.path.isdir(self.repo))
        self.assertFalse(os.path.exists(self.entry))

    def test_english(self):
        self.install()
        r = self.uninstall("y\n", KONZOLETO_LANG="en")
        self.assertIn("Will be removed:", r.stdout)
        self.assertIn("konzoleto is uninstalled.", r.stdout)

    # --- Steam ------------------------------------------------------------------------------------------------------

    def test_steam_left_running_then_finished(self):
        theirs = self.path(".local", "share", "applications", "org.kde.konsole.desktop")
        self.write(theirs, "theirs\n")
        self.install()
        self.flag("steam-runs")
        r = self.uninstall("y\nn\ny\ny\n")
        self.assertNotIn("shutdown", self.d.wywolania())
        self.assertNotIn("Usunąć też pobrany folder", r.stdout, "the folder is needed to finish, so it is not offered")
        self.assertIn("oprócz plików Steama", r.stdout)
        self.assertFalse(os.path.exists(self.profile))
        self.assertTrue(os.path.exists(self.entry), "the way to finish stays in the menu")
        self.assertEqual(self.read(theirs), "theirs\n")
        os.remove(os.path.join(self.d.atrapy, "steam-runs"))
        r = self.uninstall("y\n")
        self.assertIn("reszta konzoleto jest już usunięta", r.stdout)
        self.assertIn("jest odinstalowane.", r.stdout)
        self.assertFalse(os.path.exists(self.entry))
        self.assertEqual(self.read(theirs), "theirs\n", "the second run must not delete what the first one restored")
        self.assertIn("nie jest zainstalowane", self.uninstall("y\n").stdout)

    def test_steam_that_does_not_close_is_not_killed(self):
        self.install()
        self.flag("steam-runs")
        self.flag("steam-hangs")
        r = self.uninstall("y\ny\ny\n")
        self.assertIn("nie zamknął się w ciągu 1 s", r.stdout)
        self.assertIn("jest potrzebny do dokończenia", r.stdout)
        self.assertTrue(os.path.isdir(self.repo))
        self.assertTrue(os.path.exists(self.entry))
        self.assertNotIn("pkill", self.d.wywolania())

    def test_steam_is_not_closed_in_game_mode(self):
        self.install()
        self.flag("steam-runs")
        for extra in ({"XDG_CURRENT_DESKTOP": "gamescope"}, {"XDG_CURRENT_DESKTOP": ""}, {}):
            if not extra:
                self.flag("game-mode")
            with self.subTest(extra=extra):
                self.install()
                r = self.uninstall("y\ny\ny\n", **extra)
                self.assertNotIn("Zamknąć teraz Steama", r.stdout)
                self.assertNotIn("shutdown", self.d.wywolania())
                self.assertTrue(os.path.isdir(self.repo))

    # --- the clone --------------------------------------------------------------------------------------------------

    def folder_stays(self, reason):
        self.install()
        r = self.uninstall("y\ny\ny\ny\n")
        self.assertNotIn("Usunąć też pobrany folder", r.stdout)
        self.assertIn(reason, r.stdout)
        self.assertTrue(os.path.isdir(os.path.join(self.repo, "wspolne")))

    def test_clone_with_a_changed_file(self):
        self.write(os.path.join(self.repo, "VERSION"), "mine\n")
        self.folder_stays("Twoje zmiany")

    def test_clone_with_a_new_file(self):
        self.write(os.path.join(self.repo, "notes.txt"), "mine\n")
        self.folder_stays("Twoje zmiany")

    def test_clone_with_an_ignored_file(self):
        self.write(os.path.join(self.repo, "menu.bak"), "mine\n")
        self.folder_stays("Twoje zmiany")

    def test_clone_with_a_stash(self):
        self.write(os.path.join(self.repo, "VERSION"), "mine\n")
        self.git("stash")
        self.folder_stays("Twoje zmiany")

    def test_clone_with_an_unpushed_commit_on_another_branch(self):
        self.git("checkout", "-q", "-b", "mine")
        self.write(os.path.join(self.repo, "notes.txt"), "mine\n")
        self.commit()
        self.git("checkout", "-q", "master")
        self.folder_stays("commity, których nie ma na serwerze")

    def test_clone_of_something_else(self):
        self.git("remote", "set-url", "origin", "https://example.org/other.git")
        self.folder_stays("nie jest to klon repo konzoleto")

    def test_clone_behind_a_symlink(self):
        real = os.path.join(self.tmp, "elsewhere")
        os.rename(self.repo, real)
        os.symlink(real, self.repo)
        self.folder_stays("nie jest to folder założony przez instalator")

    def test_python_caches_do_not_keep_the_clone(self):
        self.write(os.path.join(self.repo, "wspolne", "__pycache__", "vdf.pyc"), "x")
        self.install()
        self.uninstall("y\ny\n")
        self.assertFalse(os.path.exists(self.repo))

    # --- broken installation, failure -------------------------------------------------------------------------------

    def test_installation_that_broke_half_way(self):
        self.d.atrapa("kwriteconfig6", 'case "$*" in *TabBarVisibility*AlwaysHide*) exit 1 ;; esac')
        self.assertNotEqual(self.install().returncode, 0)
        self.assertTrue(os.path.exists(self.profile))
        self.assertFalse(os.path.exists(self.entry))
        r = self.uninstall("y\n")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertFalse(os.path.exists(self.profile))

    def test_a_failure_keeps_the_folder(self):
        self.write(os.path.join(self.repo, "menuo-deck", "uninstall.sh"), "exit 7\n")
        self.commit()
        self.git("update-ref", "refs/remotes/origin/master", "HEAD")
        self.install()
        r = self.uninstall("y\ny\n")
        self.assertEqual(r.returncode, 7)
        self.assertIn("przerwane błędem (kod 7)", r.stdout)
        self.assertTrue(os.path.isdir(self.repo))
        self.assertTrue(os.path.exists(self.entry))

    # --- windows ----------------------------------------------------------------------------------------------------

    def test_windows(self):
        self.install()
        self.flag("steam-runs")
        before = self.snapshot()
        self.uninstall("", "--menu", DISPLAY=":0")                         # the window closed = no
        self.assertEqual(self.snapshot(), before)
        self.assertRegex(self.d.wywolania(), r"no Nie, niczego nie zmieniaj on yes Tak, odinstaluj off")
        self.write(os.path.join(self.d.atrapy, "answers"), "yes\nyes\nyes\n")
        r = self.uninstall("", "--menu", DISPLAY=":0")
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        self.assertIn("steam -shutdown", self.d.wywolania())
        self.assertIn("--msgbox konzoleto jest odinstalowane.", self.d.wywolania())
        self.assertFalse(os.path.exists(self.repo))
        self.assertEqual([n for n in os.listdir(self.tmp) if n.startswith("konzoleto-uninstall")], [], "the log is gone")

    def test_without_kdialog_konsole_opens(self):
        self.install()
        self.d.atrapa("konsole", 'echo "konsole $*" >> "$ATRAPY_LOG"')
        self.uninstall("", "--menu", DISPLAY="", WAYLAND_DISPLAY="")
        self.assertIn(f"konsole -e bash {self.repo}/wspolne/uninstaller.sh --pause", self.d.wywolania())
        self.assertTrue(os.path.exists(self.profile))

    # --- Butiko -----------------------------------------------------------------------------------------------------

    def test_butiko_no_longer_shows_it_as_installed(self):
        self.install()
        entries, marks = self.path(".config", "butiko", "apps.d"), self.path(".local", "state", "butiko")
        os.makedirs(entries)
        self.d.run(["bash", os.path.join(self.repo, "butiko", "wpisy.sh"), "--znaczniki"])
        self.assertTrue(os.path.exists(os.path.join(marks, "konsole-deck.commit")))
        other = 'path = "~/src/steamdeck"\n'
        self.write(os.path.join(entries, "rado-deck.toml"), other)          # managed from another repo
        self.write(os.path.join(marks, "rado-deck.commit"), "a" * 40 + "\n")
        self.write(os.path.join(marks, "radieto.commit"), "b" * 40 + "\n")
        self.uninstall("y\n")
        self.assertEqual(os.listdir(entries), ["rado-deck.toml"])
        self.assertEqual(self.read(os.path.join(entries, "rado-deck.toml")), other)
        self.assertEqual(sorted(os.listdir(marks)), ["radieto.commit", "rado-deck.commit"])


if __name__ == "__main__":
    unittest.main()
