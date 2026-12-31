"""Nothing that belongs to the user is lost or decided for them: consent to the Steam changes, uninstalling without an
installation, the global options in ~/.ssh/config.

    python3 -B -m unittest discover -s tests -p 'test_user_files.py' -v
"""
import configparser
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import test_konzoleto as tk

# a working kwriteconfig6 / kreadconfig6 for the files in ~/.config
KCONFIG = r'''exec python3 -I - "$(basename "$0")" "$HOME/.config" "$@" <<'PY'
import configparser, os, sys
tool, base, *args = sys.argv[1:]
opt, rest, i = {}, [], 0
while i < len(args):
    if args[i] in ("--file", "--group", "--key"):
        opt[args[i]] = args[i + 1]; i += 2
    else:
        rest.append(args[i]); i += 1
path = os.path.join(base, opt["--file"])
c = configparser.RawConfigParser(delimiters=("=",)); c.optionxform = str
c.read(path)
g, k = opt["--group"], opt.get("--key")
if tool == "kreadconfig6":
    print(c.get(g, k, fallback=""))
    sys.exit()
if "--delete-group" in rest: c.remove_section(g)
elif "--delete" in rest:
    if c.has_section(g): c.remove_option(g, k)
else:
    if not c.has_section(g): c.add_section(g)
    c.set(g, k, rest[0])
os.makedirs(os.path.dirname(path), exist_ok=True)
with open(path, "w") as f: c.write(f)
PY'''

KONSOLERC = ("[Desktop Entry]\nDefaultProfile = Mine.profile\n\n[KonsoleWindow]\nShowMenuBarByDefault = true\n\n"
             "[TabBar]\nTabBarVisibility = AlwaysShowTabBar\n\n")
KWINRULES = "[General]\nrules = 1,mine\ncount = 2\n\n"


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = os.path.realpath(self._tmp.name)
        self.d = tk.Deck(self.tmp)
        self.d.atrapa("pgrep", 'case "$*" in *steam*) [ -f "$ATRAPY/steam-runs" ] && echo 4242 ;; *) exit 1 ;; esac')
        for name in ("kwriteconfig6", "kreadconfig6"):
            self.d.atrapa(name, KCONFIG)
        tk._fake_steam(self.d.home)
        self.steam = self.p(".local", "share", "Steam")
        self.flag = os.path.join(self.steam, ".cef-enable-remote-debugging")
        self.consent = self.p(".config", "konzoleto", "zgoda-steam")

    def tearDown(self):
        self._tmp.cleanup()

    def p(self, *parts):
        return os.path.join(self.d.home, *parts)

    def write(self, path, text=""):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        return path

    def read(self, path):
        with open(path) as f:
            return f.read()

    def run_script(self, *parts, check=True, **env):
        r = subprocess.run(["bash", os.path.join(tk.ROOT, *parts)], capture_output=True, text=True, timeout=90,
                           env=self.d.env(KONZOLETO_BEZ_UKLADU="1", SHELL="/usr/bin/fish", **env), stdin=subprocess.DEVNULL)
        if check:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r


class ConsentIsNeverGuessed(Base):
    def assert_no_consent(self):
        self.assertFalse(os.path.exists(self.consent))
        self.assertNotIn("enable frapo.service", self.d.wywolania())

    def test_the_flag_of_another_program_is_not_consent(self):
        self.write(self.flag)
        r = self.run_script("konsole-deck", "install.sh")
        self.assertNotIn("przyjmuję zgodę", r.stdout)
        self.assert_no_consent()
        self.run_script("konsole-deck", "install.sh")          # nor on the second run
        self.assert_no_consent()
        self.run_script("konsole-deck", "uninstall.sh")
        self.assertTrue(os.path.exists(self.flag))
        self.run_script("konsole-deck", "install.sh")          # nor after uninstalling and installing again
        self.assert_no_consent()

    def test_backups_left_by_an_uninstalled_konzoleto_are_not_consent(self):
        self.write(os.path.join(self.steam, "controller_base", "basicui_neptune.vdf.konsole-bak"), "x")
        self.run_script("konsole-deck", "install.sh")
        self.assert_no_consent()
        self.run_script("konsole-deck", "install.sh")
        self.assert_no_consent()


class UninstallTouchesOnlyOurs(Base):
    """The user has files of their own under the names konzoleto uses, their own Konsole settings and Steam entries."""

    def setUp(self):
        super().setUp()
        self.own = {self.write(self.p(*parts), "mine\n"): "mine\n" for parts in (
            (".local", "share", "kxmlgui5", "konsole", "konsoleui.rc"), (".local", "share", "kxmlgui5", "konsole", "sessionui.rc"),
            (".local", "share", "applications", "org.kde.konsole.desktop"), (".local", "share", "konsole", "TokyoNight.colorscheme"),
            (".config", "fish", "functions", "lok.fish"), (".config", "fish", "functions", "menuo.fish"))}
        self.own[self.write(self.p(".config", "konsolerc"), KONSOLERC)] = KONSOLERC
        self.own[self.write(self.p(".config", "kwinrulesrc"), KWINRULES)] = KWINRULES
        layout = '"controller_config"\n{\n\t"konsole"\n\t{\n\t\t"autosave"\t\t"1"\n\t}\n\t"769"\n\t{\n\t\t"autosave"\t\t"1"\n\t}\n}\n'
        cfg = os.path.join(self.steam, "steamapps", "common", "Steam Controller Configs", "1001", "config")
        self.own[self.write(os.path.join(cfg, "configset_controller_neptune.vdf"), layout)] = layout
        self.own[self.write(os.path.join(cfg, "konsole", "controller_neptune.vdf"), "mine\n")] = "mine\n"

    def assert_untouched(self, *skip):
        for path, text in self.own.items():
            if not path.endswith(skip or ("\0",)):
                self.assertTrue(os.path.exists(path), path)
                self.assertEqual(self.read(path), text, path)

    def uninstall(self):
        self.run_script("konsole-deck", "uninstall.sh")
        self.run_script("menuo-deck", "uninstall.sh")

    def test_without_an_installation(self):
        self.uninstall()
        self.assert_untouched()

    def test_an_installation_interrupted_at_the_start(self):
        self.d.atrapa("kwriteconfig6", "exit 1")
        self.assertNotEqual(self.run_script("konsole-deck", "install.sh", check=False).returncode, 0)
        self.assertTrue(os.path.exists(self.p(".local", "share", "konsole", "Deck.profile")))
        self.d.atrapa("kwriteconfig6", KCONFIG)
        self.uninstall()
        self.assertFalse(os.path.exists(self.p(".local", "share", "konsole", "Deck.profile")))
        self.assert_untouched()

    def test_uninstalling_twice(self):
        self.run_script("konsole-deck", "install.sh")
        self.run_script("menuo-deck", "install.sh")
        self.assertIn("Deck.profile", self.read(self.p(".config", "konsolerc")))
        self.uninstall()
        self.assertNotIn("Deck.profile", self.read(self.p(".config", "konsolerc")))
        self.assertIn("rules = 1,mine", self.read(self.p(".config", "kwinrulesrc")))
        self.write(self.p(".config", "konsolerc"), KONSOLERC)   # the user sets Konsole up their own way again
        self.write(self.p(".config", "kwinrulesrc"), KWINRULES)
        self.uninstall()
        self.assert_untouched()

    def test_settings_changed_after_the_installation_stay(self):
        self.run_script("konsole-deck", "install.sh")
        self.write(self.p(".config", "konsolerc"), KONSOLERC)
        self.run_script("konsole-deck", "uninstall.sh")
        self.assertEqual(self.read(self.p(".config", "konsolerc")), KONSOLERC)

    def konsolerc(self):
        c = configparser.RawConfigParser(delimiters=("=",))
        c.optionxform = str
        c.read(self.p(".config", "konsolerc"))
        return {(g, k): v for g in c.sections() for k, v in c.items(g)}

    def test_the_previous_konsole_settings_come_back(self):
        before = self.konsolerc()
        self.assertEqual(before["Desktop Entry", "DefaultProfile"], "Mine.profile")
        self.run_script("konsole-deck", "install.sh")
        self.assertEqual(self.konsolerc()["TabBar", "TabBarVisibility"], "AlwaysHideTabBar")
        self.run_script("konsole-deck", "install.sh")                    # an update does not take our values for the user's
        self.run_script("konsole-deck", "uninstall.sh")
        self.assertEqual({k: v for k, v in self.konsolerc().items() if k in before}, before)
        self.assertNotIn(("KonsoleWindow", "RememberWindowSize"), self.konsolerc())

    def test_a_setting_changed_before_an_update_comes_back_too(self):
        self.run_script("konsole-deck", "install.sh")
        path = self.p(".config", "konsolerc")
        self.write(path, self.read(path).replace("AlwaysHideTabBar", "ShowTabBarWhenNeeded"))
        self.run_script("konsole-deck", "install.sh")
        self.run_script("konsole-deck", "uninstall.sh")
        self.assertEqual(self.konsolerc()["TabBar", "TabBarVisibility"], "ShowTabBarWhenNeeded")
        self.assertEqual(self.konsolerc()["Desktop Entry", "DefaultProfile"], "Mine.profile")

    def test_the_layout_does_not_take_the_entry_of_the_steam_interface(self):
        subprocess.run([sys.executable, "-B", os.path.join(tk.STEAM_INPUT, "apply_neptune.py")], env=self.d.env(), check=True,
                       capture_output=True)
        path = next(p for p in self.own if p.endswith("configset_controller_neptune.vdf"))
        self.assertIn('"769"', self.read(path))
        self.assertIn('"konzoleto"', self.read(path))


@unittest.skipUnless(shutil.which("ssh"), "no ssh")
class SshGlobalOptions(Base):
    USER = "Include extra\nUser globaluser\nIdentityFile ~/.ssh/global_key\n\nHost other\n    HostName other.example.org\n"
    OLD = ("# >>> konzoleto: x\nHost konzoleto-host\n    HostName host.example.org\n    User deckuser\n    ServerAliveInterval 30\n"
           "# <<< konzoleto\n")

    def setUp(self):
        super().setUp()
        self.config = self.p(".ssh", "config")
        self.extra = self.write(self.p(".ssh", "extra"), "Port 2222\n")
        self.user = self.USER.replace("Include extra", "Include " + self.extra)

    def effective(self, host):
        out = subprocess.run(["ssh", "-G", "-F", self.config, host], check=True, capture_output=True, text=True).stdout
        return dict(line.split(" ", 1) for line in out.splitlines() if " " in line)

    def assert_scopes(self):
        for host in ("other", "third.example.org"):
            got = self.effective(host)
            self.assertEqual((got["user"], got["port"]), ("globaluser", "2222"), host)
            self.assertIn("global_key", got["identityfile"])
        ours = self.effective("konzoleto-host")
        self.assertEqual((ours["user"], ours["hostname"]), ("deckuser", "host.example.org"))

    def block(self, *args):
        return subprocess.run([sys.executable, "-B", os.path.join(tk.ROOT, "wspolne", "blok_ssh.py"), *args]).returncode

    def migrate(self):
        self.d.run(["bash", "--norc", "-euc", '. "$1/wspolne/migrate.sh"; migrate_run "$1"', "_", tk.ROOT])

    def test_an_existing_block_is_corrected_once(self):
        self.write(self.config, self.OLD + "\n" + self.user)
        self.assertNotEqual(self.effective("other")["user"], "globaluser", "the fault this test is about")
        self.migrate()
        self.assert_scopes()
        text = self.read(self.config)
        self.assertTrue(text.endswith("# <<< konzoleto\n\n" + self.user))
        self.migrate()
        self.assertEqual(self.read(self.config), text)
        self.assertEqual(self.block("usun", self.config), 0)
        self.assertEqual(self.read(self.config), self.user)

    def test_a_block_under_the_former_name(self):
        self.write(self.config, self.OLD.replace("konzoleto", "konsoleto") + "\n" + self.user)
        self.migrate()
        self.assert_scopes()

    def test_the_wizard_writes_the_closing_line(self):
        self.assertIn("\nMatch all\n# <<< konzoleto", self.read(os.path.join(tk.ROOT, "wspolne", "tryb.sh")))

    def test_a_config_without_our_block_is_left_alone(self):
        self.write(self.config, self.user)
        self.migrate()
        self.assertEqual(self.read(self.config), self.user)


if __name__ == "__main__":
    unittest.main()
