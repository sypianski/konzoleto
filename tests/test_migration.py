"""The move from the former technical name, konsoleto → konzoleto (wspolne/migrate.sh, migrate_blocks.py) on a pretend Deck.

    python3 -B -m unittest discover -s tests -p 'test_migration.py' -v

A real installation of this tree is made in a temporary HOME and turned back into what 0.8.x left there (directories, lists
of files, unit, markers); then an update runs the way Butiko runs it. Nothing here touches a real Deck.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

import test_konzoleto as tk
from test_uninstaller import GIT, LEFT_OUT

MIGRATE = os.path.join(tk.ROOT, "wspolne", "migrate.sh")
BLOCKS = os.path.join(tk.ROOT, "wspolne", "migrate_blocks.py")
SSH_OLD = """# mine
Host *
    ForwardAgent no
"""
SSH_BLOCK = """# >>> konsoleto: connection (do not edit)
Host konsoleto-host
    HostName 192.0.2.7
    IdentityFile ~/.ssh/konsoleto_ed25519
# <<< konsoleto
"""


def former(text):
    return text.replace("konzoleto", "konsoleto")


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = os.path.realpath(self._tmp.name)
        self.d = tk.Deck(self.tmp)
        self.d.atrapa("pgrep", "exit 1")
        self.d.domyslne.update(KONZOLETO_PRIVATE_DIR=tk.NO_OVERLAY, TMPDIR=self.tmp, SHELL="/usr/bin/fish")

    def tearDown(self):
        self._tmp.cleanup()

    def p(self, *parts):
        return os.path.join(self.d.home, *parts)

    def write(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def read(self, path):
        with open(path, encoding="utf-8") as f:
            return f.read()

    def migrate(self, repo=tk.ROOT, **extra):
        return self.d.run(["bash", "--norc", "-euo", "pipefail", "-c", '. "$1"; migrate_run "$2"', "_", MIGRATE, repo], **extra)


class Settings(Base):
    def test_directories_move_once_with_a_backup_and_a_link(self):
        cfg = self.p(".config", "konsoleto")
        self.write(cfg + "/zgoda-steam", "debug=tak\nrestart=nie\n")
        self.write(cfg + "/menu.tsv", "mine\n")
        self.write(self.p(".local", "share", "konsoleto", "overlay", "rado.toml"), "x = 1\n")
        out = self.migrate().stdout
        new = self.p(".config", "konzoleto")
        self.assertIn("~/.config/konsoleto → ~/.config/konzoleto", out)
        self.assertEqual(self.read(new + "/zgoda-steam"), "debug=tak\nrestart=nie\n")
        self.assertEqual(os.readlink(cfg), "konzoleto")                       # not updated components still find them
        self.assertEqual(self.read(cfg + "/menu.tsv"), "mine\n")
        self.assertTrue(os.path.isfile(self.p(".local", "share", "konzoleto", "overlay", "rado.toml")))
        backup = self.p(".local", "state", "konzoleto", "before-rename")
        self.assertEqual(self.read(backup + "/config/menu.tsv"), "mine\n")
        self.assertEqual(os.stat(backup).st_mode & 0o777, 0o700)
        self.write(new + "/menu.tsv", "newer\n")
        self.assertEqual(self.migrate().stdout, "")                            # the second run has nothing to do
        self.assertEqual(self.read(new + "/menu.tsv"), "newer\n")
        self.assertEqual(self.read(backup + "/config/menu.tsv"), "mine\n")

    def test_nothing_to_move_changes_nothing(self):
        self.write(self.p(".config", "konzoleto", "lang"), "pl\n")
        r = self.migrate()
        self.assertEqual((r.stdout, r.stderr), ("", ""))
        self.assertFalse(os.path.exists(self.p(".local", "state")))

    def test_both_directories_the_new_one_wins_and_nothing_is_lost(self):
        self.write(self.p(".config", "konsoleto", "lang"), "en\n")
        self.write(self.p(".config", "konsoleto", "bin", "tool"), "t\n")
        self.write(self.p(".config", "konzoleto", "lang"), "pl\n")
        self.migrate()
        self.assertEqual(self.read(self.p(".config", "konzoleto", "lang")), "pl\n")
        self.assertEqual(self.read(self.p(".config", "konzoleto", "bin", "tool")), "t\n")
        self.assertEqual(self.read(self.p(".local", "state", "konzoleto", "before-rename", "config", "lang")), "en\n")
        self.assertTrue(os.path.islink(self.p(".config", "konsoleto")))

    def test_own_link_leads_to_the_same_place(self):
        self.write(self.p("dotfiles", "k", "zgoda-steam"), "debug=nie\n")
        os.makedirs(self.p(".config"), exist_ok=True)
        os.symlink(self.p("dotfiles", "k"), self.p(".config", "konsoleto"))
        self.migrate()
        self.assertEqual(self.read(self.p(".config", "konzoleto", "zgoda-steam")), "debug=nie\n")
        self.assertEqual(self.migrate().stdout, "")

    def test_settings_that_cannot_be_moved_stop_the_installation(self):
        self.write(self.p(".config", "konsoleto", "zgoda-steam"), "debug=nie\n")
        self.write(self.p(".config", "konzoleto"), "a file in the way\n")
        r = subprocess.run(["bash", "--norc", "-euc", '. "$1"; migrate_run "$2"; echo went on', "_", MIGRATE, tk.ROOT],
                           env=self.d.env(), capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("went on", r.stdout)
        self.assertEqual(self.read(self.p(".config", "konsoleto", "zgoda-steam")), "debug=nie\n")

    def test_a_refusal_under_the_former_name_is_never_turned_into_consent(self):
        self.write(self.p(".config", "konsoleto", "zgoda-steam"), "debug=nie\nlatki=nie\nrestart=nie\n")
        script = '. "$1/wspolne/zgoda.sh"; _zgoda_slady() { return 0; }; zgoda_migruj "$1"; for k in $ZGODA_KLUCZE; do zgoda_stan $k; done'
        out = self.d.run(["bash", "--norc", "-euc", script, "_", tk.ROOT]).stdout
        self.assertEqual(out.split(), ["nie"] * 3)

    def test_former_variables_count_when_the_new_one_is_not_set(self):
        script = '. "$1"; printf "%s %s" "$KONZOLETO_JEZYK" "${KONZOLETO_THEME:-}"'
        jezyk = os.path.join(tk.ROOT, "wspolne", "jezyk.sh")
        env = {**os.environ, "HOME": self.d.home, "LANG": "C", "KONSOLETO_THEME": "light"}
        env.pop("KONZOLETO_LANG", None)
        run = lambda **e: subprocess.run(["bash", "-euc", script, "_", jezyk], env={**env, **e}, capture_output=True, text=True, check=True).stdout
        self.assertEqual(run(KONSOLETO_LANG="pl"), "pl light")
        self.assertEqual(run(KONSOLETO_LANG="pl", KONZOLETO_LANG="en"), "en light")

    def test_popups_read_the_former_directory_until_the_next_install(self):
        self.write(self.p(".config", "konsoleto", "menu.tsv"), "mine\n")
        env = {k: v for k, v in self.d.env().items() if k != "KONZOLETO_LANG"}
        lib = os.path.join(tk.ROOT, "herdr", "lib")
        sh = subprocess.run(["bash", "-c", '. "$1/sciezki.sh"; konzoleto_menu_list', "_", lib], env=env, capture_output=True, text=True).stdout.strip()
        py = subprocess.run(["python3", "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import konzoleto_sciezki as k; print(k.menu_list())", lib],
                            env=env, capture_output=True, text=True).stdout.strip()
        self.assertEqual((sh, py), (self.p(".config", "konsoleto", "menu.tsv"),) * 2)


class Blocks(Base):
    def blocks(self, kind, path):
        return subprocess.run(["python3", "-B", BLOCKS, kind, path], capture_output=True, text=True).returncode

    def test_ssh_block_keeps_the_former_alias(self):
        cfg = self.p(".ssh", "config")
        self.write(cfg, SSH_BLOCK + "\n" + SSH_OLD)
        os.chmod(cfg, 0o600)
        self.write(self.p(".config", "konsoleto", "host"), "konsoleto-host\n")
        self.migrate()
        text = self.read(cfg)
        self.assertIn("# >>> konzoleto: connection", text)
        self.assertIn("\nHost konzoleto-host konsoleto-host\n", text)
        self.assertIn("IdentityFile ~/.ssh/konsoleto_ed25519", text)           # the key is the user's: it stays where it is
        self.assertTrue(text.endswith("# <<< konzoleto\n\n" + SSH_OLD))
        self.assertEqual(os.stat(cfg).st_mode & 0o777, 0o600)
        self.assertEqual(self.read(cfg + ".bak-konzoleto"), SSH_BLOCK + "\n" + SSH_OLD)
        self.assertEqual(self.read(self.p(".config", "konzoleto", "host")), "konzoleto-host\n")
        self.assertEqual(self.blocks("ssh", cfg), 3)

    def test_no_second_block_next_to_the_new_one(self):
        cfg = self.p(".ssh", "config")
        new = SSH_BLOCK.replace("konsoleto", "konzoleto").replace("192.0.2.7", "192.0.2.9")
        self.write(cfg, new + "\n" + SSH_BLOCK + "\n" + SSH_OLD)
        self.assertEqual(self.blocks("ssh", cfg), 0)
        self.assertEqual(self.read(cfg), new + "\n" + SSH_OLD)

    def test_a_block_without_its_end_is_left_alone(self):
        cfg = self.p(".ssh", "config")
        self.write(cfg, SSH_BLOCK.replace("# <<< konsoleto\n", "") + SSH_OLD)
        before = self.read(cfg)
        r = self.migrate()
        self.assertIn(".ssh/config", r.stderr)
        self.assertEqual(self.read(cfg), before)
        self.assertFalse(os.path.exists(cfg + ".bak-konzoleto"))

    def test_herdr_blocks_are_not_doubled_and_the_symlink_stays(self):
        real, link = self.p("dotfiles", "config.toml"), self.p(".config", "herdr", "config.toml")
        self.write(real, '[keys]\nnew_tab = "ctrl+t"\n')
        os.makedirs(os.path.dirname(link))
        os.symlink(real, link)
        self.write(self.p(".config", "konzoleto", "config-pad.toml"), '[[keys.command]]\nkey = "ctrl+alt+9"\ncommand = "true"\n')
        host = ["bash", os.path.join(tk.ROOT, "herdr", "install.sh")]
        self.d.atrapa("herdr", "exit 1")
        self.d.run(host)
        clean = self.read(real)
        self.assertEqual(clean.count("# >>> konzoleto"), 2)
        self.write(real, re.sub(r"(?m)^# (>>>|<<<) konzoleto", r"# \1 konsoleto", clean))
        self.d.run(host)
        self.assertEqual(self.read(real), clean)
        self.assertTrue(os.path.islink(link))


class Installation(Base):
    """A whole installation from 0.8.x, updated by the Butiko recipe from the clone in ~/src/konsoleto."""

    def setUp(self):
        super().setUp()
        tk._fake_steam(self.d.home)
        self.old, self.new = self.p("src", "konsoleto"), self.p("src", "konzoleto")
        shutil.copytree(tk.ROOT, self.new, symlinks=True, ignore=lambda _d, names: [n for n in names if n in LEFT_OUT])
        for args in (["init", "-q", "-b", "master"], ["add", "-A", "-f"], ["commit", "-q", "-m", "x"]):
            subprocess.run([*GIT, "-C", self.new, *args], check=True, capture_output=True)
        os.makedirs(self.p(".config", "butiko"))
        self.d.domyslne["KONZOLETO_STEAM_ZGODA"] = "debug,restart"
        self.d.run(["bash", os.path.join(self.new, "install.sh"), "deck", "--force"], timeout=120)
        del self.d.domyslne["KONZOLETO_STEAM_ZGODA"]
        self.make_former()

    def make_former(self):
        state = self.p(".local", "state", "steamdeck")
        units = self.p(".config", "systemd", "user")
        os.rename(self.new, self.old)
        os.rename(self.p(".config", "konzoleto"), self.p(".config", "konsoleto"))
        os.rename(os.path.join(units, "konzoleto-uklad.service"), os.path.join(units, "konsoleto-uklad.service"))
        apps = self.p(".local", "share", "applications")
        os.rename(apps + "/konzoleto-uninstall.desktop", apps + "/konsoleto-uninstall.desktop")
        for root, _dirs, files in os.walk(state):
            for name in files:
                if name in ("pliki", "installed.sha256"):
                    self.write(os.path.join(root, name), former(self.read(os.path.join(root, name))))
        for f in os.listdir(self.p(".config", "butiko", "apps.d")):
            path = self.p(".config", "butiko", "apps.d", f)
            self.write(path, former(self.read(path)))
        self.d.domyslne["PWD"] = self.old

    def update(self, app="konsole-deck"):
        """Butiko: the recipe in the directory of the clone it knows."""
        return self.d.run(["bash", "-c", 'cd "$1" && bash butiko/nakladka.sh', "_", self.old], BUTIKO_APP_ID=app, BUTIKO_APP_DIR=self.old, timeout=120)

    def leftovers(self):
        """Files (not links) that still have the former name in their path, without the backup."""
        return sorted(os.path.relpath(os.path.join(r, n), self.d.home) for r, dirs, files in os.walk(self.d.home) for n in files
                      if "konsoleto" in os.path.relpath(os.path.join(r, n), self.d.home) and "before-rename" not in r and not r.startswith(self.new))

    def test_update_from_butiko(self):
        out = self.update().stdout
        self.assertIn("~/src/konsoleto → ~/src/konzoleto", out)
        self.assertEqual(os.readlink(self.old), "konzoleto")
        self.assertTrue(os.path.isdir(self.new + "/.git"))
        self.assertEqual(self.leftovers(), [])
        self.assertIn("debug=tak", self.read(self.p(".config", "konzoleto", "zgoda-steam")))
        calls = self.d.wywolania()
        self.assertIn("disable --now konsoleto-uklad.service", calls)
        units = self.p(".config", "systemd", "user")
        self.assertTrue(os.path.isfile(units + "/konzoleto-uklad.service"))
        listed = self.read(self.p(".local", "state", "steamdeck", "konsole-deck", "pliki")).splitlines()
        self.assertEqual(listed.count(units + "/konzoleto-uklad.service"), 1)
        self.assertEqual(len(listed), len(set(listed)))
        for app in ("konsole-deck", "menuo-deck", "rado-deck", "saltilo-deck"):
            self.assertIn('path = "~/src/konzoleto"', self.read(self.p(".config", "butiko", "apps.d", app + ".toml")), app)
        self.assertIn(self.new + "/wspolne/uninstaller.sh", self.read(self.p(".local", "share", "applications", "konzoleto-uninstall.desktop")))

    def test_the_other_items_update_after_it_and_a_second_update_is_quiet(self):
        self.update()
        for app in ("saltilo-deck", "rado-deck", "menuo-deck", "konsole-deck"):
            out = self.update(app).stdout
            self.assertNotIn("before-rename", out)
        self.assertEqual(self.leftovers(), [])

    def test_a_daemon_updated_first(self):
        out = self.update("saltilo-deck").stdout
        self.assertIn("~/.config/konsoleto → ~/.config/konzoleto", out)
        self.assertNotIn("konsoleto", self.read(self.p(".local", "state", "steamdeck", "salto", "pliki")))

    def test_another_item_updated_first_keeps_the_layout_service_and_the_menu_item(self):
        """The recipe of menuo-deck knows nothing about them; without the move they would be gone until konsole-deck updates."""
        self.update("menuo-deck")
        units = self.p(".config", "systemd", "user")
        self.assertTrue(os.path.isfile(units + "/konzoleto-uklad.service"))
        self.assertFalse(os.path.exists(units + "/konsoleto-uklad.service"))
        after = self.d.wywolania().split("disable --now konsoleto-uklad.service")[-1]
        self.assertIn("enable konzoleto-uklad.service", after)
        self.assertIn("start --no-block konzoleto-uklad.service", after)
        self.assertIn(units + "/konzoleto-uklad.service", self.read(self.p(".local", "state", "steamdeck", "konsole-deck", "pliki")).splitlines())
        self.assertIn(self.new + "/wspolne/uninstaller.sh", self.read(self.p(".local", "share", "applications", "konzoleto-uninstall.desktop")))

    def test_a_service_that_was_off_stays_off(self):
        self.d.atrapa("systemctl", 'echo "systemctl $*" >> "$ATRAPY_LOG"; case "$*" in *is-enabled*|*is-active*) exit 1 ;; esac')
        self.update("menuo-deck")
        self.assertTrue(os.path.isfile(self.p(".config", "systemd", "user", "konzoleto-uklad.service")))
        after = self.d.wywolania().split("disable --now konsoleto-uklad.service")[-1]
        self.assertNotIn("enable konzoleto-uklad.service", after)
        self.assertNotIn("start --no-block konzoleto-uklad.service", after)

    def test_uninstalling_the_former_installation(self):
        self.d.run(["bash", os.path.join(self.old, "install.sh"), "deck", "--force", "--uninstall"], timeout=120)
        self.assertEqual(self.leftovers(), [])
        for path in ((".config", "konsoleto"), (".local", "share", "konsoleto"), (".local", "state", "konsoleto")):
            self.assertFalse(os.path.lexists(self.p(*path)), path)
        self.assertFalse(os.path.exists(self.p(".local", "share", "konsole", "Deck.profile")))
        self.assertFalse(os.path.exists(self.p(".local", "bin", "salto.py")))


if __name__ == "__main__":
    unittest.main()
