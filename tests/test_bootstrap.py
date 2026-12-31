"""The one-command installation: bootstrap.sh without arguments and the closing summary of `install.sh deck`.

    python3 -B -m unittest discover -s tests -p 'test_bootstrap.py' -v

bootstrap.sh runs with a fake git (no network, no real clone) that leaves a stub install.sh behind; the stub reports its
arguments and whether its standard input is a terminal. The terminal is a pseudo-terminal made by the test, passed in
KONZOLETO_TTY, so nothing here ever opens the real /dev/tty. The summary runs the real installers in the temporary HOME
of test_konzoleto.py (fake Deck commands).
"""
import os
import pty
import select
import subprocess
import tempfile
import time
import unittest

import test_konzoleto as tk   # the module, not its classes: importing classes would run their tests here a second time

ROOT = tk.ROOT
BOOTSTRAP = os.path.join(ROOT, "bootstrap.sh")

FAKE_GIT = """#!/usr/bin/env bash
echo "git $*" >> "$GIT_LOG"
if [ "$1" = clone ]; then
  dir="${@: -1}"
  mkdir -p "$dir/.git"
  printf '%s\\n' 'if [ -t 0 ]; then read -r answer; echo "stdin=terminal answer=$answer"; else echo "stdin=other"; fi' \\
                'echo "args=$*"' > "$dir/install.sh"
fi
"""


class Bootstrap(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        with open(os.path.join(self.bin, "git"), "w") as f:
            f.write(FAKE_GIT)
        os.chmod(os.path.join(self.bin, "git"), 0o755)
        self.steamos = os.path.join(self.tmp, "os-release-steamos")
        with open(self.steamos, "w") as f:
            f.write('NAME="SteamOS"\nID=steamos\nID_LIKE=arch\n')
        self.other = os.path.join(self.tmp, "os-release-other")
        with open(self.other, "w") as f:
            f.write('NAME="Ubuntu"\nID=ubuntu\n')
        self.dir = os.path.join(self.tmp, "src", "konzoleto")

    def tearDown(self):
        self._tmp.cleanup()

    def env(self, os_release, **extra):
        e = {"PATH": self.bin + ":" + os.environ["PATH"], "HOME": self.tmp, "GIT_LOG": os.path.join(self.tmp, "git.log"),
             "KONZOLETO_DIR": self.dir, "KONZOLETO_OS_RELEASE": os_release, "KONZOLETO_LANG": "pl", "KONZOLETO_TTY": ""}
        e.update(extra)
        return e

    def piped(self, os_release, *args, **extra):
        """`curl … | bash -s -- ARGS` without any terminal: the script on standard input, the output captured."""
        with open(BOOTSTRAP, encoding="utf-8") as f:
            return subprocess.run(["bash", "-s", "--", *args], input=f.read(), env=self.env(os_release, **extra),
                                  capture_output=True, text=True, timeout=30)

    def in_terminal(self, os_release, *args, answer="y\n", **extra):
        """The same pipe, but with a terminal as the screen (a pseudo-terminal); returns (exit code, what the screen showed)."""
        master, slave = pty.openpty()
        try:
            extra.setdefault("KONZOLETO_TTY", os.ttyname(slave))
            with open(BOOTSTRAP, "rb") as script:
                p = subprocess.Popen(["bash", "-s", "--", *args], stdin=script, stdout=slave, stderr=slave,
                                     env=self.env(os_release, **extra), start_new_session=True)
            screen, sent, deadline = b"", False, time.time() + 30
            while time.time() < deadline:
                if select.select([master], [], [], 0.05)[0]:
                    try:
                        screen += os.read(master, 1 << 16)
                    except OSError:
                        break
                if not sent and b"git clone" in self.git_log().encode() and os.path.exists(os.path.join(self.dir, "install.sh")):
                    os.write(master, answer.encode())      # typed on the keyboard once the installer is about to start
                    sent = True
                if p.poll() is not None and not select.select([master], [], [], 0.1)[0]:
                    break
            if p.poll() is None:
                p.kill()
                self.fail("bootstrap.sh did not finish:\n" + screen.decode("utf-8", "replace"))
            return p.returncode, screen.decode("utf-8", "replace").replace("\r\n", "\n")
        finally:
            os.close(master)
            os.close(slave)

    def git_log(self):
        path = os.path.join(self.tmp, "git.log")
        if not os.path.exists(path):
            return ""
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_no_argument_on_a_deck_installs_the_deck_side(self):
        r = self.piped(self.steamos)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("instaluję stronę Decka", r.stdout)
        self.assertIn("args=deck\n", r.stdout)
        self.assertIn("stdin=other", r.stdout, "without a terminal the installer must not be given one")
        self.assertIn("git clone --depth 1", self.git_log())

    def test_no_argument_elsewhere_only_explains(self):
        for lang, phrase in (("pl", "To nie jest Steam Deck"), ("en", "This is not a Steam Deck")):
            r = self.piped(self.other, KONZOLETO_LANG=lang)
            self.assertEqual(r.returncode, 2)
            self.assertIn(phrase, r.stderr)
            for target in ("bash -s -- host", "bash -s -- deck", "bash -s -- status"):
                self.assertIn(target, r.stderr)
        self.assertEqual(self.git_log(), "", "nothing may be downloaded before the target is known")
        self.assertFalse(os.path.exists(self.dir))

    def test_arguments_work_as_before(self):
        r = self.piped(self.other, "host", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("args=host --dry-run\n", r.stdout)
        r = self.piped(self.steamos, "status")              # an existing clone is updated, the argument decides
        self.assertIn("args=status\n", r.stdout)
        self.assertIn("pull --ff-only", self.git_log())
        self.assertNotIn("instaluję stronę Decka", r.stdout)

    def test_no_argument_in_a_terminal_lets_the_installer_ask(self):
        code, screen = self.in_terminal(self.steamos)
        self.assertEqual(code, 0, screen)
        self.assertIn("stdin=terminal answer=y", screen)
        self.assertIn("args=deck", screen)

    def test_terminal_is_not_handed_over_in_the_other_cases(self):
        code, screen = self.in_terminal(self.steamos, "deck")           # explicit argument: as before, no questions
        self.assertEqual(code, 0, screen)
        self.assertIn("stdin=other", screen)
        code, screen = self.in_terminal(self.steamos, KONZOLETO_TTY="")  # switched off
        self.assertEqual(code, 0, screen)
        self.assertIn("stdin=other", screen)
        code, screen = self.in_terminal(self.steamos, KONZOLETO_TTY=os.path.join(self.tmp, "no-such-terminal"))
        self.assertEqual(code, 0, screen)
        self.assertIn("stdin=other", screen)
        self.assertIn("args=deck", screen)


class UpdateByTheSameCommand(unittest.TestCase):
    """Without Butiko the install command run again is the update: real git, a local "public" repository with one commit and
    one tag per release, and a stub install.sh that prints the version it belongs to."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.remote, self.dir = os.path.join(self.tmp, "remote"), os.path.join(self.tmp, "src", "konzoleto")
        self.steamos = os.path.join(self.tmp, "os-release")
        with open(self.steamos, "w") as f:
            f.write("ID=steamos\n")
        self.env = {"PATH": os.environ["PATH"], "HOME": self.tmp, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull,
                    "KONZOLETO_REPO": "file://" + self.remote, "KONZOLETO_OS_RELEASE": self.steamos, "KONZOLETO_TTY": "", "LANG": "C"}
        self.git("init", "-q", "-b", "master", self.remote)
        self.release("0.9.2")

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args], env=self.env, check=True,
                              capture_output=True, text=True).stdout.strip()

    def release(self, version):
        with open(os.path.join(self.remote, "install.sh"), "w") as f:
            f.write("echo installed %s\n" % version)
        self.git("-C", self.remote, "add", "install.sh")
        self.git("-C", self.remote, "commit", "-q", "-m", version)
        self.git("-C", self.remote, "tag", "-a", "v" + version, "-m", version)

    def command(self):
        with open(BOOTSTRAP, encoding="utf-8") as f:
            r = subprocess.run(["bash"], input=f.read(), env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_again_after_a_release(self):
        self.assertIn("installed 0.9.2", self.command())
        self.assertEqual(self.git("-C", self.dir, "rev-parse", "--is-shallow-repository"), "true")
        self.assertIn("installed 0.9.2", self.command())                       # nothing new: a repair
        self.release("0.9.3")
        self.release("0.9.4")
        self.assertIn("installed 0.9.4", self.command())

    def test_a_clone_that_butiko_left_on_a_tag(self):
        self.command()
        self.release("0.9.3")
        self.git("-C", self.dir, "fetch", "-q", "--depth", "1", "origin", "refs/tags/v0.9.3:refs/tags/v0.9.3")
        self.git("-C", self.dir, "checkout", "-q", "--detach", "v0.9.3")
        self.assertIn("installed 0.9.3", self.command())
        self.release("0.9.4")
        self.git("-C", self.dir, "checkout", "-q", "--detach", "v0.9.3")
        self.assertIn("installed 0.9.4", self.command())
        self.assertEqual(self.git("-C", self.dir, "symbolic-ref", "--short", "HEAD"), "master")


class DeckSummary(unittest.TestCase):
    """`install.sh deck` ends with one screen: done, not done, next commands."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.d = tk.Deck(self.tmp)
        self.steamos = os.path.join(self.tmp, "os-release")
        with open(self.steamos, "w") as f:
            f.write("ID=steamos\n")

    def tearDown(self):
        time.sleep(0.2)
        self._tmp.cleanup()

    def install(self, **extra):
        extra.setdefault("SHELL", "/usr/bin/fish")
        extra.setdefault("KONZOLETO_KROK_CZEKANIA", "0.05")
        r = subprocess.run(["bash", os.path.join(ROOT, "install.sh"), "deck"],
                           env=self.d.env(KONZOLETO_OS_RELEASE=self.steamos, **extra),
                           capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        marker = "── konzoleto "
        self.assertEqual(r.stdout.count(marker), 1)
        return r.stdout[r.stdout.index(marker):]

    def test_without_a_terminal_everything_left_out_is_listed(self):
        screen = self.install()
        self.assertLessEqual(len(screen.splitlines()), 24, "the summary has to fit on one screen")
        done, rest = screen.split("Nie zrobione:")
        missing, following = rest.split("Co dalej:")
        self.assertIn("profil „Deck”, motyw dark", done)
        self.assertIn("skróty Konsole, które kolidują z padem, wyłączone", done)
        self.assertIn("tmux ze schowkiem", done)
        self.assertIn("czcionka FantasqueSansM Nerd Font Mono", done)
        for key in ("debug", "latki", "restart"):
            self.assertIn("bez zgody „%s”" % key, missing)
        self.assertIn("nie wybrano, skąd Konsole bierze herdr", missing)
        self.assertIn("1. bash %s/install.sh tryb" % ROOT, following)
        self.assertIn("bash %s/install.sh steam-zgoda" % ROOT, following)
        self.assertIn("bash %s/install.sh doctor" % ROOT, following)

    def test_consents_mode_and_theme_move_to_done(self):
        os.makedirs(os.path.join(self.d.home, ".config", "konzoleto"))
        with open(os.path.join(self.d.home, ".config", "konzoleto", "tryb"), "w") as f:
            f.write("brak\n")
        screen = self.install(KONZOLETO_STEAM_ZGODA="debug,latki,restart", KONZOLETO_THEME="light", KONZOLETO_LANG="en")
        done, rest = screen.split("Not done:")
        missing, following = rest.split("What next:")
        self.assertIn('profile "Deck", theme light', done)
        self.assertIn("consent to Steam changes: debug, latki, restart", done)
        self.assertIn('herdr: mode "brak"', done)
        self.assertNotIn("consent", missing)
        self.assertNotIn("herdr", missing)
        self.assertNotIn("install.sh tryb", following)
        self.assertNotIn("steam-zgoda", following)
        self.assertIn("1. ", following)

    def test_missing_font_and_other_konsole_version(self):
        self.d.atrapa("fc-list", ":")                          # no font in the system, no consent to download
        self.d.atrapa("konsole", 'echo "konsole 24.12.0"')     # not the version the rc files are made for
        screen = self.install()
        missing = screen.split("Nie zrobione:")[1].split("Co dalej:")[0]
        self.assertIn("czcionki FantasqueSansM Nerd Font Mono nie ma", missing)
        self.assertIn("skróty Konsole, które kolidują z padem, zostały", missing)
        self.assertIn("26.04, 25.12, 25.08, 25.04", missing)
        self.assertIn("bash %s/install.sh czcionka" % ROOT, screen)


if __name__ == "__main__":
    unittest.main()
