"""What somebody without the author's setup meets: bash as the login shell, herdr on the Deck itself, no herdr-plus, Desktop Mode."""
import importlib.machinery
import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest

import test_konzoleto as tk

ROOT = tk.ROOT
BIN = os.path.join(ROOT, "herdr", "bin")


def load(name):
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_") + "_fu", os.path.join(BIN, name))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.home = os.path.join(self.tmp, "home")
        self.fakes = os.path.join(self.tmp, "bin")
        self.log = os.path.join(self.tmp, "log")
        os.makedirs(os.path.join(self.home, ".config", "konzoleto"))
        os.makedirs(self.fakes)
        open(self.log, "w").close()

    def tearDown(self):
        self._tmp.cleanup()

    def fake(self, name, code=None):
        path = os.path.join(self.fakes, name)
        with open(path, "w") as f:
            f.write("#!/usr/bin/env bash\n" + (code or f'echo "{name} $*" >> "{self.log}"') + "\n")
        os.chmod(path, 0o755)

    def mode(self, value):
        with open(os.path.join(self.home, ".config", "konzoleto", "tryb"), "w") as f:
            f.write(value + "\n")

    def env(self, **extra):
        e = {"PATH": self.fakes + ":/usr/bin:/bin", "HOME": self.home, "LANG": "C.UTF-8", "KONZOLETO_LANG": "en",
             "KONZOLETO_PRIVATE_DIR": tk.NO_OVERLAY, "KONZOLETO_BUTIKO": "0"}
        e.update(extra)
        return e

    def run_(self, args, **extra):
        return subprocess.run(args, env=self.env(**extra), capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)

    def calls(self):
        with open(self.log) as f:
            return f.read()


class BashLogin(Base):
    LIB = os.path.join(ROOT, "menuo-deck", "bashrc.sh")

    def bashrc(self):
        with open(os.path.join(self.home, ".bashrc")) as f:
            return f.read()

    def lib(self, code, shell="/bin/bash"):
        r = self.run_(["bash", "-euo", "pipefail", "-c", f'. "{self.LIB}"; {code}'], SHELL=shell)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_block_added_once_and_taken_away(self):
        own = "alias ll='ls -l'\nexport X=1"          # no newline at the end
        with open(os.path.join(self.home, ".bashrc"), "w") as f:
            f.write(own)
        self.lib("bashrc_add; bashrc_add")
        self.assertEqual(self.bashrc().count("# >>> konzoleto"), 1)
        self.assertTrue(self.bashrc().startswith(own + "\n# >>> konzoleto"))
        self.lib("bashrc_remove; bashrc_remove")
        self.assertEqual(self.bashrc(), own + "\n")

    def test_no_file_before_no_file_after(self):
        self.lib("bashrc_add")
        self.lib("bashrc_remove")
        self.assertFalse(os.path.exists(os.path.join(self.home, ".bashrc")))

    def test_other_shell_left_alone(self):
        self.lib("bashrc_add", shell="/usr/bin/fish")
        self.assertFalse(os.path.exists(os.path.join(self.home, ".bashrc")))

    def test_block_without_its_end_is_not_cut(self):
        text = "# >>> konzoleto: Konsole starts in tmux (menuo-deck); remove with: install.sh deck --uninstall\nmine\n"
        with open(os.path.join(self.home, ".bashrc"), "w") as f:
            f.write(text)
        self.lib("bashrc_remove")
        self.assertEqual(self.bashrc(), text)

    def test_linked_bashrc_stays_a_link(self):
        real = os.path.join(self.tmp, "dotfiles-bashrc")
        with open(real, "w") as f:
            f.write("a\n")
        os.symlink(real, os.path.join(self.home, ".bashrc"))
        self.lib("bashrc_add; bashrc_remove")
        self.assertTrue(os.path.islink(os.path.join(self.home, ".bashrc")))
        self.assertEqual(self.bashrc(), "a\n")

    def start(self, **extra):
        conf = os.path.join(self.home, ".config", "menuo-deck")
        os.makedirs(conf, exist_ok=True)
        shutil.copy(os.path.join(ROOT, "menuo-deck", "menuo-deck.bash"), conf)
        open(os.path.join(conf, "start.sh"), "w").close()
        self.fake("tmux")
        self.lib("bashrc_add")
        open(self.log, "w").close()
        self.run_(["bash", "--rcfile", os.path.join(self.home, ".bashrc"), "-i", "-c", "true"], **extra)
        return self.calls().strip()

    def test_konsole_starts_tmux_like_with_fish(self):
        conf = os.path.join(self.home, ".config", "menuo-deck")
        plain = f"tmux -f {conf}/tmux.conf new-session -A -s lokalnie"
        self.assertEqual(self.start(KONSOLE_VERSION="250403"), plain)
        self.mode("lokalnie")
        self.assertEqual(self.start(KONSOLE_VERSION="250403"), f"{plain} bash {conf}/start.sh")
        self.assertEqual(self.start(), "")                                             # not in Konsole
        for name in ("TMUX", "SSH_CONNECTION", "MENUO_NO_TMUX"):
            self.assertEqual(self.start(KONSOLE_VERSION="250403", **{name: "1"}), "", name)


class LocalHerdr(Base):
    """`tryb lokalnie`: keys, clipboard and links stay on this device; otherwise ssh to the Deck as before."""

    def setUp(self):
        super().setUp()
        for name in ("ssh", "xdg-open"):
            self.fake(name)
        self.fake("herdr", "exit 0")
        self.fake("xdotool", f'echo "xdotool $DISPLAY $*" >> "{self.log}"')
        self.fake("tmux", f'[ "$1" = show-buffer ] && echo text || echo "tmux $*" >> "{self.log}"')

    def test_paste(self):
        paste = os.path.join(BIN, "herdr-wklej")
        self.mode("lokalnie")
        self.run_([paste], HERDR_BIN_PATH="herdr", KONZOLETO_DISPLAY=":987")            # no such display: the tmux buffer
        self.assertIn("tmux paste-buffer -p -t lokalnie", self.calls())
        self.assertNotIn("ssh", self.calls())
        self.mode("ssh")
        self.run_([paste], HERDR_BIN_PATH="herdr")
        self.assertIn("ssh -o ConnectTimeout=5 -o BatchMode=yes deck env DISPLAY=:1 bash -s", self.calls())

    def test_link_and_file(self):
        send = os.path.join(BIN, "herdr-wyslij")
        self.mode("lokalnie")
        self.run_([send, "--tlo", "link", "https://example.org/a"], HERDR_BIN_PATH="herdr")
        self.run_([send, "--tlo", "plik", "/x/a.pdf"], HERDR_BIN_PATH="herdr")
        self.assertEqual(self.calls(), "xdg-open https://example.org/a\nxdg-open /x/a.pdf\n")
        self.mode("ssh")
        open(self.log, "w").close()
        self.run_([send, "--tlo", "link", "https://example.org/a"], HERDR_BIN_PATH="herdr")
        self.assertIn("deck env DISPLAY=:1 xargs -0 xdg-open", self.calls())

    def test_own_hook_opens_the_link(self):
        self.fake("ligilo")
        hooks = os.path.join(self.home, ".config", "konzoleto", "hooks")
        os.makedirs(hooks)
        os.symlink(os.path.join(self.fakes, "ligilo"), os.path.join(hooks, "open-link"))
        self.mode("lokalnie")
        self.run_([os.path.join(BIN, "herdr-wyslij"), "--tlo", "link", "https://example.org/a"], HERDR_BIN_PATH="herdr")
        self.assertEqual(self.calls(), "ligilo https://example.org/a\n")


class NeutralActions(Base):
    def test_project_opens_without_herdr_plus(self):
        module = load("herdr-projekty")
        self.fake("herdr")
        module.HERDR = os.path.join(self.fakes, "herdr")
        module.plugin_bin = lambda: None
        self.assertEqual(module.open_project("demo", {}, self.home), 0)
        self.assertEqual(self.calls(), f"herdr workspace create --cwd {self.home} --label demo --focus\n")

    def test_task_prompt_is_plain_unless_the_overlay_has_one(self):
        code = ("import sys, importlib.machinery as m, importlib.util as u; l = m.SourceFileLoader('t', sys.argv[1]); "
                "t = u.module_from_spec(u.spec_from_loader('t', l)); l.exec_module(t); print(t.task_prompt(['TASK-1', 'TASK-2']))")
        run = lambda: self.run_(["python3", "-B", "-c", code, os.path.join(BIN, "herdr-zadania")]).stdout.strip()
        self.assertEqual(run(), "Work on these tasks from this project's backlog: TASK-1 TASK-2")
        with open(os.path.join(self.home, ".config", "konzoleto", "tasks-prompt.txt"), "w") as f:
            f.write("/mine {tasks}\n")
        self.assertEqual(run(), "/mine TASK-1 TASK-2")

    def test_wizard_ticks_nothing_that_leaves_the_machine(self):
        code = ("import sys, importlib.machinery as m, importlib.util as u; l = m.SourceFileLoader('t', sys.argv[1]); "
                "t = u.module_from_spec(u.spec_from_loader('t', l)); l.exec_module(t); print(sorted(t.EXTRAS))")
        out = self.run_(["python3", "-B", "-c", code, os.path.join(BIN, "herdr-nowy-projekt")])
        self.assertIn(out.stdout.strip(), ("['claude', 'git']", "['backlog', 'claude', 'git']"), out.stderr)      # backlog: when installed

    def test_button_list_matches_the_cheat_sheet(self):
        with open(os.path.join(ROOT, "konsole-deck", "BUTTONS.en.md"), encoding="utf-8") as f:
            shown = [l for l in f.read().splitlines() if l.startswith("| ") and l != "| Button | Action |"]
        rows = []
        with open(os.path.join(ROOT, "herdr", "sciagawka.en.tsv"), encoding="utf-8") as f:
            for line in f:
                c = line.rstrip("\n").split("\t")
                if len(c) > 2 and not line.startswith(("#", "@")):
                    rows.append("| %s | %s |" % tuple(x.replace("|", "\\|") for x in (c[3] if len(c) > 3 and c[3] else c[1], c[2])))
        self.assertEqual(shown, rows)


class ApplyInDesktopMode(tk.WylaczanieSteama):
    """The same script from Desktop Mode: Steam comes back there, the session is not switched to Game Mode."""

    def setUp(self):
        super().setUp()
        self.d.atrapa("pgrep", 'case "$*" in *plasmashell*) exit 0 ;; *"-x steam"*) p=$(cat "$ATRAPY/steam.pid" 2>/dev/null); '
                               '[ -n "$p" ] && kill -0 "$p" 2>/dev/null && echo "$p" ;; *) exit 1 ;; esac')
        self.d.atrapa("systemd-run", 'echo "systemd-run $*" >> "$ATRAPY_LOG"')

    def test_steam_zamyka_sie_sam(self):
        self.steam(ignoruje_term=False)
        open(os.path.join(self.d.atrapy, "zamyka"), "w").close()
        code, log = self.zastosuj()
        self.assertEqual(code, 0, log)
        self.assertNotIn("steamos-session-select", self.d.wywolania())
        self.assertIn("steam -silent", self.d.wywolania())

    def test_zawieszony_steam_jest_dokanczany(self):
        self.steam(ignoruje_term=True)
        code, log = self.zastosuj()
        self.assertEqual(code, 0, log)
        self.assertNotIn("steamos-session-select", self.d.wywolania())


class BootstrapAfterButiko(Base):
    def test_clone_left_on_a_tag_is_updated(self):
        source, clone = os.path.join(self.tmp, "source"), os.path.join(self.home, "src", "konzoleto")
        git = lambda *a, cwd=source: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *a], cwd=cwd,
                                                    check=True, capture_output=True, text=True).stdout.strip()
        os.makedirs(source)
        git("init", "-q", "-b", "master")
        with open(os.path.join(source, "install.sh"), "w") as f:
            f.write("echo old\n")
        git("add", "install.sh"); git("commit", "-qm", "1"); git("tag", "v1")
        git("clone", "-q", source, clone, cwd=self.tmp)
        git("checkout", "-q", "v1", cwd=clone)
        with open(os.path.join(source, "install.sh"), "w") as f:
            f.write("echo new version\n")
        git("commit", "-qam", "2")
        r = self.run_(["bash", os.path.join(ROOT, "bootstrap.sh"), "status"], KONZOLETO_REPO=source, KONZOLETO_DIR=clone)
        self.assertIn("new version", r.stdout, r.stderr)
        self.assertEqual(git("symbolic-ref", "--short", "HEAD", cwd=clone), "master")


class IncompleteLayout(unittest.TestCase):
    def test_failed_step_is_not_reported_as_applied_and_not_repeated(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = tk.Deck(tmp)
            state = os.path.join(d.home, ".local", "state", "steamdeck", "konsole-deck-uklad")
            layout = os.path.join(tk.STEAM_INPUT, "uklad.sh")
            d.run(["bash", layout, "teraz"])
            copy = os.path.join(d.docel, "uklad.sh")
            out = d.run(["bash", copy, "czekaj"], KONZOLETO_UKLAD_STOSUJ="exit 3", check=False).stdout
            self.assertIn("częściowo", out)
            self.assertFalse(os.path.exists(os.path.join(state, "czeka")), "a second automatic Steam restart would follow")
            self.assertEqual(d.run(["bash", layout, "stan"]).stdout.strip(), "brak")
            d.run(["bash", layout, "teraz"])
            d.run(["bash", copy, "czekaj"], KONZOLETO_UKLAD_STOSUJ="true")
            self.assertEqual(d.run(["bash", layout, "stan"]).stdout.strip(), "aktualny")



if __name__ == "__main__":
    unittest.main()
