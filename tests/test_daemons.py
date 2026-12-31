#!/usr/bin/env python3
"""The pad daemons shipped in daemons/ (salto, rado): their own logic tests, the installer (wspolne/daemon.sh) on a fake
Deck, and the rule that an installation from another source is never touched without an explicit command.

    python3 -B -m unittest discover -s tests -p 'test_daemons.py' -v

The fake Deck is the one from test_konzoleto.py: a temporary HOME and stubs of systemctl and friends that log their calls.
Nothing here starts a service, opens a device or talks to Steam."""
import importlib.util
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest
import unittest.mock

import test_konzoleto as tk   # the module, not its classes: importing the classes would run their tests here again

ROOT = tk.ROOT
DAEMONS = os.path.join(ROOT, "daemons")
NAMES = ("salto", "rado")
STORE_ID = {"salto": "saltilo-deck", "rado": "rado-deck"}   # the ids the Butiko store has always used
# The contract with the Butiko store's own manifest: its entries for the two daemons carry exactly these values, and the
# recipe named here must know both ids. A change on one side only would silently break "Install"/"Update" on a Deck.
STORE_CONTRACT = {
    "saltilo-deck": {"id": "saltilo-deck", "paths": ["daemons/salto", "wspolne", "butiko"], "install": "@butiko/nakladka.sh",
                     "path": "~/src/konzoleto"},
    "rado-deck": {"id": "rado-deck", "paths": ["daemons/rado", "wspolne", "butiko"], "install": "@butiko/nakladka.sh",
                  "path": "~/src/konzoleto"},
}
HANDOFF = os.path.join(ROOT, "handoff")


def load(name):
    """The daemon's module under a name of its own (both tests and other loaders may have their copy)."""
    spec = importlib.util.spec_from_file_location(f"{name}_under_test", os.path.join(DAEMONS, name, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DaemonLogic(unittest.TestCase):
    """The assert scripts that travel with the daemons (the installer runs them on the Deck's Python before any change)."""

    def test_own_tests_pass(self):
        for name in NAMES:
            with self.subTest(daemon=name):
                r = subprocess.run([sys.executable, "-B", os.path.join(DAEMONS, name, f"test_{name}.py")],
                                   capture_output=True, text=True, timeout=120)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(r.stdout.strip().splitlines()[-1], "ok")

    def test_public_defaults_are_neutral(self):
        salto, rado = load("salto"), load("rado")
        self.assertEqual(salto.L4_MACRO, (307, 308, 310), "the L4 of the 8BitDo Ultimate 2C works out of the box")
        self.assertEqual(list(rado.APPS), ["konsole"], "apps outside this repo belong in the settings")
        self.assertEqual(rado.TAP_KEY, "ctrl+alt+l")
        with open(os.path.join(ROOT, "herdr", "config-pad.toml"), encoding="utf-8") as f:
            self.assertIn("ctrl+alt+l", f.read(), "rado's tap key must be a binding of the pad config")

    @tk.needs_private
    def test_authors_overlay_keeps_his_behaviour(self):
        salto, rado = load("salto"), load("rado")
        with open(os.path.join(tk.PRIVATE, "salto.toml"), "rb") as f:
            salto.apply_config(tomllib.load(f))
        with open(os.path.join(tk.PRIVATE, "rado.toml"), "rb") as f:
            rado.apply_config(tomllib.load(f))
        self.assertEqual(salto.L4_MACRO, (307, 308, 310))
        self.assertEqual(rado.APPS, {"konsole": (True, 35.0), "vivaldi": (True, 25.0)})

    def test_units_and_wrappers(self):
        for name in NAMES:
            with open(os.path.join(DAEMONS, name, name + ".service"), encoding="utf-8") as f:
                unit = f.read()
            self.assertIn(f"ExecStart=/usr/bin/python3 -I %h/.local/bin/{name}.py", unit)
            self.assertIn("WantedBy=default.target", unit)
            for script in ("install.sh", "uninstall.sh"):
                path = os.path.join(DAEMONS, name, script)
                self.assertTrue(os.access(path, os.X_OK), path)
                r = subprocess.run(["bash", "-n", path], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run(["bash", "-n", os.path.join(ROOT, "wspolne", "daemon.sh")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_nothing_asks_for_privileges(self):
        """No sudo, no group change, no udev rule: the installer may only tell the user what to do (inside its texts)."""
        for rel in ("wspolne/daemon.sh", "daemons/salto/install.sh", "daemons/rado/install.sh",
                    "daemons/salto/uninstall.sh", "daemons/rado/uninstall.sh"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
                code = [l for l in f if not l.lstrip().startswith("#") and not l.startswith(("DMN_T_", "DMN_E_"))]
            for line in code:
                for word in ("sudo", "usermod", "udevadm", "/etc/udev", "pkexec"):
                    self.assertNotIn(word, line, f"{rel}: {line.strip()}")


class ButikoEntries(unittest.TestCase):
    def test_entries_match_the_stores_contract(self):
        self.assertEqual(sorted(STORE_CONTRACT), sorted(STORE_ID.values()))
        for ident, contract in STORE_CONTRACT.items():
            with open(os.path.join(ROOT, "butiko", "apps.d", ident + ".toml"), "rb") as f:
                (a,) = tomllib.load(f)["app"]
            self.assertEqual({k: a.get(k) for k in contract}, contract, ident)
            self.assertEqual((a["source"], a["branch"], a["kind"]), ("git", "master", "nakladki"))
            # what the contract names exists: the daemon's directory with its installer, and the recipe
            self.assertTrue(os.path.isfile(os.path.join(ROOT, contract["paths"][0], "install.sh")))
            self.assertTrue(os.path.isfile(os.path.join(ROOT, contract["install"].lstrip("@"))))
            for part in contract["paths"]:
                self.assertTrue(os.path.isdir(os.path.join(ROOT, part)), part)

    def test_recipe_and_library_know_the_stores_ids(self):
        """The recipe is run with BUTIKO_APP_ID = the entry's id: both ids must lead to the daemon's directory."""
        for name, ident in STORE_ID.items():
            r = subprocess.run(["bash", "-c", f'. "{ROOT}/wspolne/daemon.sh"; daemon_for_id {ident}; daemon_legacy_id {name}'],
                               capture_output=True, text=True, env={"PATH": os.environ["PATH"], "HOME": tempfile.gettempdir(),
                                                                    "KONZOLETO_LANG": "en"})
            self.assertEqual(r.stdout.split(), [name, ident], r.stderr)
        with open(os.path.join(ROOT, "butiko", "nakladka.sh"), encoding="utf-8") as f:
            recipe = f.read()
        self.assertIn("salto|saltilo-deck) DAEMON=salto", recipe)
        self.assertIn("rado|rado-deck)     DAEMON=rado", recipe)
        self.assertIn("KATALOG=daemons/$DAEMON", recipe)


class FakeDeck(unittest.TestCase):
    """A temporary HOME with stubs; no overlay, no pad, no Steam unless a test makes them."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.d = tk.Deck(self.tmp)
        self.home = self.d.home
        self.d.domyslne.update(KONZOLETO_PRIVATE_DIR=tk.NO_OVERLAY, KONZOLETO_HIDRAW_SYS=os.path.join(self.tmp, "sys"),
                               KONZOLETO_HIDRAW_DEV=os.path.join(self.tmp, "dev"))
        self.steam = os.path.join(self.home, ".local", "share", "Steam")
        self.flag = os.path.join(self.steam, ".cef-enable-remote-debugging")
        self.consent = os.path.join(self.home, ".config", "konzoleto", "zgoda-steam")

    def tearDown(self):
        self._tmp.cleanup()

    def p(self, *parts):
        return os.path.join(self.home, *parts)

    def bin(self, name):
        return self.p(".local", "bin", name + ".py")

    def unit(self, name):
        return self.p(".config", "systemd", "user", name + ".service")

    def state(self, name):
        return self.p(".local", "state", "steamdeck", name)

    def write(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def read(self, path):
        with open(path, encoding="utf-8") as f:
            return f.read()

    def install(self, name, *args, **env):
        return self.d.run(["bash", os.path.join(DAEMONS, name, "install.sh"), *args], check=False, timeout=120, **env)

    def uninstall(self, name, **env):
        return self.d.run(["bash", os.path.join(DAEMONS, name, "uninstall.sh")], check=False, timeout=60, **env)

    def root(self, *args, **env):
        return self.d.run(["bash", os.path.join(ROOT, "install.sh"), *args], check=False, timeout=180, **env)

    def snapshot(self):
        """{path: content} of every file in the fake HOME."""
        files = {}
        for base, _dirs, names in os.walk(self.home):
            for n in names:
                path = os.path.join(base, n)
                with open(path, "rb") as f:
                    files[path] = f.read()
        return files

    def other_installation(self, name, with_state=True, legacy_unit=False):
        """The daemon as the author's other repository installs it: same file and unit names, its own record of files
        under the old component name (rado only: salto never had one there)."""
        self.write(self.bin(name), "# installed from another repository\n")
        self.write(self.unit(name), "[Unit]\nDescription=installed from another repository\n")
        if with_state:
            self.write(os.path.join(self.state(STORE_ID[name]), "pliki"), self.bin(name) + "\n" + self.unit(name) + "\n")
        if legacy_unit:
            self.write(self.unit(STORE_ID[name]), "[Unit]\nDescription=the unit under the old name\n")


class Install(FakeDeck):
    def test_install_and_uninstall(self):
        os.makedirs(self.steam)
        r = self.install("salto", KONZOLETO_STEAM_ZGODA="debug")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.read(self.bin("salto")), self.read(os.path.join(DAEMONS, "salto", "salto.py")))
        self.assertTrue(os.access(self.bin("salto"), os.X_OK))
        self.assertEqual(self.read(self.unit("salto")), self.read(os.path.join(DAEMONS, "salto", "salto.service")))
        self.assertEqual(self.read(os.path.join(self.state("salto"), "pliki")).split(), [self.bin("salto"), self.unit("salto")])
        calls = self.d.wywolania()
        for call in ("systemctl --user daemon-reload", "systemctl --user enable salto.service", "systemctl --user restart salto.service"):
            self.assertIn(call, calls)
        self.assertIn("salto działa", r.stdout)
        self.assertIn("debug=tak", self.read(self.consent))
        self.assertTrue(os.path.exists(self.flag), "with the consent the installer creates the remote debugging flag")
        self.assertIn("salto: zainstalowany z tego repo", self.root("status").stdout)

        u = self.uninstall("salto")
        self.assertEqual(u.returncode, 0, u.stdout + u.stderr)
        self.assertIn("salto usunięty. L4/R4 nie przełączają już aplikacji.", u.stdout)
        self.assertIn("systemctl --user disable --now salto.service", self.d.wywolania())
        for path in (self.bin("salto"), self.unit("salto"), self.state("salto"), self.flag):
            self.assertFalse(os.path.exists(path), path)
        self.assertIn("salto: nie jest zainstalowany", self.root("status").stdout)
        self.assertIn("salto nie jest zainstalowany.", self.uninstall("salto").stdout)

    def test_without_consent_no_flag_and_the_daemon_stays_away_from_steam(self):
        """No terminal and no saved consent (how Butiko runs the recipe): salto is installed, Steam is not touched."""
        os.makedirs(self.steam)
        r = self.install("salto")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.isfile(self.bin("salto")))
        self.assertFalse(os.path.exists(self.flag))
        self.assertFalse(os.path.exists(self.consent), "no answer was given, so none is recorded")
        self.assertIn("bez zgody „debug” nie mówi interfejsowi Steama", r.stdout)
        # the installed program itself refuses to contact CEF without the consent, and obeys a later change at once
        code = ("import importlib.util as u, sys; s = u.spec_from_file_location('m', sys.argv[1]); m = u.module_from_spec(s);"
                "s.loader.exec_module(m); print(m.cef_allowed())")
        ask = lambda: self.d.run([sys.executable, "-B", "-c", code, self.bin("salto")]).stdout.strip()
        self.assertEqual(ask(), "False")
        self.write(self.consent, "debug=tak\n")
        self.assertEqual(ask(), "True")
        self.write(self.consent, "debug=tak\ndebug=nie\n")
        self.assertEqual(ask(), "False")

    def test_refused_consent_is_kept_and_english_texts(self):
        os.makedirs(self.steam)
        r = self.install("salto", KONZOLETO_STEAM_ZGODA="nie", KONZOLETO_LANG="en")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.flag))
        self.assertIn("debug=nie", self.read(self.consent))
        self.assertIn("salto is running", r.stdout)
        self.assertIn('without the consent "debug" it does not tell the Steam interface', r.stdout)
        for polish in ("działa", "zgody", "Nie widzę"):
            self.assertNotIn(polish, r.stdout + r.stderr)
        self.assertIn("salto removed. L4/R4 no longer switch apps.", self.uninstall("salto", KONZOLETO_LANG="en").stdout)

    def test_flag_of_somebody_else_and_flag_still_used_by_frapo_stay(self):
        os.makedirs(self.steam)
        self.write(self.flag, "")                                   # created by another program before us
        self.install("salto", KONZOLETO_STEAM_ZGODA="debug")
        self.uninstall("salto")
        self.assertTrue(os.path.exists(self.flag), "a flag konzoleto did not create is not konzoleto's to remove")
        os.remove(self.flag)
        self.install("salto", KONZOLETO_STEAM_ZGODA="debug")        # now ours…
        self.assertTrue(os.path.exists(self.flag))
        self.write(self.unit("frapo"), "[Unit]\n")                  # …but frapo uses it too
        self.uninstall("salto")
        self.assertTrue(os.path.exists(self.flag))

    def test_rado_needs_no_consent_and_never_touches_steam(self):
        os.makedirs(self.steam)
        r = self.install("rado")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.isfile(self.bin("rado")))
        self.assertFalse(os.path.exists(self.flag))
        self.assertFalse(os.path.exists(self.consent))
        self.assertIn("systemctl --user enable rado.service", self.d.wywolania())
        u = self.uninstall("rado")
        self.assertIn("R2 + lewa gałka nie przewija już w Konsole", u.stdout)
        self.assertFalse(os.path.exists(self.bin("rado")))

    def test_second_run_updates_in_place(self):
        self.install("rado")
        before = self.snapshot()
        r = self.install("rado")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(os.path.exists(os.path.join(self.state("rado"), "kopia")), "our own file is not a backup")

    def test_service_that_cannot_start_is_a_warning(self):
        self.d.atrapa("systemctl", 'echo "systemctl $*" >> "$ATRAPY_LOG"; exit 1')
        r = self.install("rado")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("usługi nie udało się włączyć", r.stderr)
        self.assertIn("systemctl --user enable --now rado.service", r.stderr)
        self.assertTrue(os.path.isfile(self.bin("rado")))

    def test_pad_access_is_checked_but_never_changed(self):
        sys_dir, dev_dir = self.d.domyslne["KONZOLETO_HIDRAW_SYS"], self.d.domyslne["KONZOLETO_HIDRAW_DEV"]
        self.assertIn("Nie widzę wbudowanego kontrolera Steam Decka", self.install("rado").stdout)
        self.write(os.path.join(sys_dir, "hidraw3", "device", "uevent"), "HID_ID=0003:000028DE:00001205\n")
        r = self.install("rado")
        self.assertEqual(r.returncode, 0)
        self.assertIn("nie może czytać pada", r.stderr)
        self.assertIn("Instalator sam nie używa sudo", r.stderr)
        self.write(os.path.join(dev_dir, "hidraw3"), "")
        r = self.install("rado")
        self.assertNotIn("nie może czytać pada", r.stderr)
        self.assertNotIn("Nie widzę", r.stdout)

    def test_overlay_settings_reach_the_daemon_and_the_users_file_wins(self):
        overlay = os.path.join(self.tmp, "overlay")
        self.write(os.path.join(overlay, "rado.toml"), 'tap_key = "ctrl+alt+k"\ntap_app = "kitty"\n')
        r = self.install("rado", KONZOLETO_PRIVATE_DIR=overlay)
        copy = self.p(".local", "share", "konzoleto", "overlay", "rado.toml")
        self.assertIn(copy, r.stdout)
        self.assertTrue(os.path.isfile(copy))
        code = ("import importlib.util as u, sys; s = u.spec_from_file_location('m', sys.argv[1]); m = u.module_from_spec(s);"
                "s.loader.exec_module(m); m.apply_config(m.load_config(m.config_paths())); print(m.TAP_KEY, m.TAP_APP)")
        ask = lambda: self.d.run([sys.executable, "-B", "-c", code, self.bin("rado")]).stdout.strip()
        self.assertEqual(ask(), "ctrl+alt+k kitty")
        self.write(self.p(".config", "konzoleto", "rado.toml"), 'tap_key = "F9"\n')
        self.assertEqual(ask(), "F9 kitty")
        # the overlay lost the file: the next run takes the copy away; the user's own file is never touched
        self.install("rado")
        self.assertFalse(os.path.exists(copy))
        self.assertEqual(ask(), "F9 konsole")
        self.uninstall("rado")
        self.assertTrue(os.path.isfile(self.p(".config", "konzoleto", "rado.toml")))

    def test_broken_logic_stops_before_any_change(self):
        """The daemon's own tests run on the target's Python first; a failure leaves the machine as it was."""
        clone = os.path.join(self.tmp, "clone")
        for part in ("daemons", "wspolne"):
            shutil.copytree(os.path.join(ROOT, part), os.path.join(clone, part), ignore=shutil.ignore_patterns("__pycache__"))
        with open(os.path.join(clone, "daemons", "rado", "test_rado.py"), "a", encoding="utf-8") as f:
            f.write("\nraise SystemExit('broken on purpose')\n")
        before = self.snapshot()
        r = self.d.run(["bash", os.path.join(clone, "daemons", "rado", "install.sh")], check=False, timeout=60)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("nic nie zostało zmienione", r.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_unknown_option(self):
        r = self.install("rado", "--force")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Nieznana opcja: --force", r.stderr)
        self.assertFalse(os.path.exists(self.bin("rado")))


class OtherInstallation(FakeDeck):
    """The author's Deck: the same daemons installed from his other repository. konzoleto must leave them alone."""

    def test_install_changes_nothing_and_says_why(self):
        for name, with_state in (("rado", True), ("salto", False)):
            with self.subTest(daemon=name):
                self.other_installation(name, with_state=with_state)
                before, calls = self.snapshot(), self.d.wywolania()
                r = self.install(name, KONZOLETO_STEAM_ZGODA="debug")
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertIn(f"{name} jest już zainstalowany z innego źródła", r.stdout)
                self.assertIn(self.bin(name), r.stdout)
                self.assertIn(f"install.sh {name} --take-over", r.stdout)
                self.assertEqual(self.snapshot(), before, "not a single file may change")
                self.assertEqual(self.d.wywolania(), calls, "the running service is not touched")
                self.assertFalse(os.path.exists(self.state(name)))

    def test_unit_under_the_old_name_alone_is_enough(self):
        self.write(self.unit("saltilo-deck"), "[Unit]\n")
        r = self.install("salto")
        self.assertEqual(r.returncode, 3)
        self.assertIn("saltilo-deck.service", r.stdout)
        self.assertFalse(os.path.exists(self.bin("salto")))

    def test_uninstall_and_status_leave_it_alone(self):
        self.other_installation("rado")
        before = self.snapshot()
        u = self.uninstall("rado")
        self.assertEqual(u.returncode, 0)
        self.assertIn("rado nie został zainstalowany przez konzoleto — nie ruszam go", u.stdout)
        self.assertIn("rado: zainstalowany z innego źródła", self.root("status").stdout)
        self.assertEqual(self.root("rado", "--uninstall").returncode, 0)
        self.assertEqual(self.snapshot(), before)
        self.assertNotIn("disable", self.d.wywolania())

    def test_root_installer_passes_the_refusal_on(self):
        self.other_installation("rado")
        r = self.root("rado")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertEqual(self.read(self.bin("rado")), "# installed from another repository\n")

    def test_soft_mode_reports_and_goes_on(self):
        """`install.sh deck` installs the daemons as optional steps: another installation is reported, not an error."""
        self.other_installation("rado")
        before = self.snapshot()
        r = self.install("rado", KONZOLETO_DAEMON_SOFT="1")
        self.assertEqual(r.returncode, 0)
        self.assertIn("z innego źródła", r.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_take_over_is_explicit_and_uninstall_brings_everything_back(self):
        self.other_installation("rado", legacy_unit=True)
        before = self.snapshot()
        r = self.install("rado", "--take-over")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Przejmuję instalację rado z innego źródła", r.stdout)
        self.assertEqual(self.read(self.bin("rado")), self.read(os.path.join(DAEMONS, "rado", "rado.py")))
        self.assertFalse(os.path.exists(self.unit("rado-deck")), "the unit under the old name would start a second copy")
        self.assertFalse(os.path.exists(self.state("rado-deck")), "two installers must not both claim the files")
        self.assertIn("systemctl --user disable --now rado-deck.service", self.d.wywolania())
        self.assertIn("rado: zainstalowany z tego repo", self.root("status").stdout)
        self.assertEqual(self.install("rado").returncode, 0, "from now on a plain run updates it")

        u = self.uninstall("rado")
        self.assertEqual(u.returncode, 0, u.stdout + u.stderr)
        self.assertIn("przywrócona i uruchomiona poprzednia instalacja", u.stdout)
        self.assertEqual(self.snapshot(), before, "the other installation is back, byte for byte")
        self.assertIn("systemctl --user restart rado.service", self.d.wywolania().split("disable --now rado.service")[-1])

    def test_take_over_by_variable_and_by_root_installer(self):
        self.other_installation("salto", with_state=False)
        self.assertEqual(self.install("salto", KONZOLETO_DAEMON_TAKEOVER="1").returncode, 0)
        self.assertIn("zainstalowany z tego repo", self.root("status").stdout)
        self.other_installation("rado")
        self.assertEqual(self.root("rado", "--take-over").returncode, 0)
        self.assertEqual(self.read(self.bin("rado")), self.read(os.path.join(DAEMONS, "rado", "rado.py")))

    def test_somebody_elses_debugging_flag_is_no_consent(self):
        """The flag may come from another program (Decky Loader creates it too), so taking a salto over records nothing;
        the flag itself stays (removal does not delete it)."""
        self.other_installation("salto", with_state=False)
        self.write(self.flag, "")
        r = self.install("salto", "--take-over")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.consent) and "debug=tak" in self.read(self.consent))
        self.uninstall("salto")
        self.assertTrue(os.path.exists(self.flag))
        self.assertEqual(self.read(self.bin("salto")), "# installed from another repository\n")

    def test_a_recorded_refusal_is_not_overridden_by_the_take_over(self):
        self.other_installation("salto", with_state=False)
        self.write(self.flag, "")
        self.write(self.consent, "debug=nie\n")
        r = self.install("salto", "--take-over")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("debug=tak", self.read(self.consent))

    def test_files_overwritten_after_our_install_are_somebody_elses_again(self):
        """The other source updated its daemon over ours: from then on it is theirs; neither run nor removal touches it."""
        self.assertEqual(self.install("rado").returncode, 0)
        self.write(self.bin("rado"), "# the other repository installed its version again\n")
        self.assertIn("z innego źródła", self.root("status").stdout)
        r = self.install("rado")
        self.assertEqual(r.returncode, 3)
        self.assertIn("zmieniony, odkąd zainstalował go konzoleto", r.stdout)
        u = self.uninstall("rado")
        self.assertIn("nie ruszam ich", u.stdout)
        self.assertEqual(self.read(self.bin("rado")), "# the other repository installed its version again\n")
        # explicit take-over: their version goes to the backup and comes back on removal
        self.assertEqual(self.install("rado", "--take-over").returncode, 0)
        self.uninstall("rado")
        self.assertEqual(self.read(self.bin("rado")), "# the other repository installed its version again\n")


class SafeInstallAndRemoval(FakeDeck):
    """What the audit of 31 December 2026 found: a crash right after the start, an interrupted update, the services and backups
    of a take-over, Butiko's markers."""

    def test_a_service_that_dies_right_after_the_start_is_not_called_running(self):
        self.d.atrapa("systemctl", 'echo "systemctl $*" >> "$ATRAPY_LOG"; case "$*" in *is-active*) exit 3 ;; esac')
        r = self.install("rado")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("rado działa", r.stdout)
        self.assertIn("journalctl --user -u rado -n 30", r.stderr)

    def test_an_interrupted_update_stays_ours(self):
        self.install("rado")
        sums = os.path.join(self.state("rado"), "installed.sha256")
        self.write(sums, "".join("0" * 64 + "\t" + p + "\n" for p in (self.bin("rado"), self.unit("rado"))))   # of the former version
        self.assertIn("zainstalowany z tego repo", self.root("status").stdout)
        self.assertEqual(self.install("rado").returncode, 0)
        self.assertNotIn("0" * 64, self.read(sums))

    def test_only_the_services_that_were_on_come_back(self):
        """An installation from before the units were renamed runs as rado-deck.service; that one has to start again."""
        self.d.atrapa("systemctl", 'echo "systemctl $*" >> "$ATRAPY_LOG"; case "$*" in *is-enabled*rado-deck*) exit 0 ;; *is-enabled*) exit 1 ;; esac')
        self.other_installation("rado", legacy_unit=True)
        os.remove(self.unit("rado"))
        self.assertEqual(self.install("rado", "--take-over").returncode, 0)
        u = self.uninstall("rado")
        self.assertIn("przywrócona i uruchomiona poprzednia instalacja", u.stdout)
        after = self.d.wywolania().split("disable --now rado.service")[-1]
        self.assertIn("enable rado-deck.service", after)
        self.assertIn("restart rado-deck.service", after)
        self.assertNotIn("enable rado.service", after)

    def test_a_second_take_over_loses_no_backup(self):
        self.other_installation("rado")
        self.install("rado", "--take-over")
        self.write(self.bin("rado"), "# the second version from the other repository\n")
        r = self.install("rado", "--take-over")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        copies = self.p(".local", "state", "konzoleto", "daemon-copies")
        (found,) = [os.path.join(b, n) for b, _d, names in os.walk(copies) for n in names]
        self.assertEqual(self.read(found), "# installed from another repository\n")
        self.assertIn(found, r.stdout)
        self.uninstall("rado")
        self.assertEqual(self.read(self.bin("rado")), "# the second version from the other repository\n")


class RootInstaller(FakeDeck):
    def test_targets_help_and_removal(self):
        r = self.root("salto", KONZOLETO_STEAM_ZGODA="nie")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.isfile(self.bin("salto")))
        self.assertEqual(self.root("salto", "--uninstall").returncode, 0)
        self.assertFalse(os.path.exists(self.bin("salto")))
        for lang, phrase in (("pl", "demon salto: L4 = poprzednia, R4 = następna"), ("en", "the salto daemon: L4 = previous, R4 = next")):
            self.assertIn(phrase, self.root("help", KONZOLETO_LANG=lang).stdout)
        self.assertIn("--no-daemons", self.root("help").stdout)

    def deck(self, *args, **env):
        """`install.sh deck` on the fake Deck → (result, its closing summary screen split into done / not done / next)."""
        env.setdefault("KONZOLETO_STEAM_ZGODA", "nie")
        r = self.root("deck", "--force", *args, KONZOLETO_BEZ_UKLADU="1", **env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        english = env.get("KONZOLETO_LANG") == "en"
        screen = r.stdout[r.stdout.index("── konzoleto "):]
        done, rest = screen.split("Not done:" if english else "Nie zrobione:")
        missing, following = rest.split("What next:" if english else "Co dalej:")
        return r, done, missing, following

    def test_deck_target_installs_daemons_as_optional_steps(self):
        """Another installation of one daemon is reported and left alone; the other daemon and the rest go on. The closing
        screen says which is which, with the command for each."""
        with open(os.path.join(ROOT, "install.sh"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn('KONZOLETO_DAEMON_SOFT=1 bash "$HERE/daemons/$d/install.sh" || warn', text)
        self.assertIn("--no-daemons) daemons=0", text)
        self.other_installation("rado")
        r, done, missing, following = self.deck()
        self.assertTrue(os.path.isfile(self.bin("salto")), "salto was free to install")
        self.assertEqual(self.read(self.bin("rado")), "# installed from another repository\n")
        self.assertIn("rado jest już zainstalowany z innego źródła", r.stdout)
        self.assertIn("demony pada: salto (L4/R4 = przełączanie aplikacji; bez zgody „debug” nie łączy się ze Steamem)", done)
        self.assertNotIn("rado", done)
        self.assertIn("demon rado jest zainstalowany z innego źródła: zostawiony bez zmian", missing)
        self.assertIn(f"bash {ROOT}/install.sh rado --take-over", following)
        self.assertIn(f"bash {ROOT}/install.sh steam-zgoda", following)
        self.assertNotIn(f"bash {ROOT}/install.sh salto", following)
        u = self.root("deck", "--force", "--uninstall")
        self.assertEqual(u.returncode, 0, u.stdout + u.stderr)
        self.assertFalse(os.path.exists(self.bin("salto")))
        self.assertEqual(self.read(self.bin("rado")), "# installed from another repository\n")

    def test_deck_summary_with_both_daemons_and_the_consent(self):
        os.makedirs(self.steam)
        _r, done, missing, following = self.deck(KONZOLETO_STEAM_ZGODA="debug", KONZOLETO_LANG="en")
        self.assertIn("pad daemons: salto (L4/R4 = switching apps), rado (R2 + left stick = scrolling, a tap of R2 = jump to the agent)", done)
        self.assertNotIn("daemon", missing)
        self.assertNotIn("install.sh salto", following)
        self.assertNotIn("install.sh rado", following)
        self.assertTrue(os.path.exists(self.flag))

    def test_deck_target_without_daemons(self):
        r, done, missing, following = self.deck("--no-daemons")
        for name in NAMES:
            self.assertFalse(os.path.exists(self.bin(name)))
            self.assertIn(f"bash {ROOT}/install.sh {name} ", following)
        self.assertNotIn("demony pada", done)
        self.assertIn("demon salto pominięty (--no-daemons): L4/R4 nie przełączają aplikacji", missing)
        self.assertIn("demon rado pominięty (--no-daemons): R2 + lewa gałka nie przewija w Konsole", missing)
        self.assertLessEqual(len((done + missing + following).splitlines()), 26, "the summary has to fit on one screen")

    def test_deck_summary_names_a_daemon_that_failed_to_install(self):
        """The daemon step is soft: a failure (here: its state directory cannot be made) leaves a line and a command."""
        self.write(self.state("rado"), "a file where the installer keeps its record of files\n")
        r, done, missing, following = self.deck()
        self.assertIn("demon rado nie został zainstalowany (reszta instalacji idzie dalej)", r.stderr)
        self.assertIn("demony pada: salto", done)
        self.assertNotIn("rado", done)
        self.assertIn("demon rado nie jest zainstalowany: R2 + lewa gałka nie przewija w Konsole", missing)
        self.assertIn(f"bash {ROOT}/install.sh rado ", following)
        self.assertFalse(os.path.exists(self.bin("rado")))


class ButikoOnTheDeck(FakeDeck):
    """butiko/wpisy.sh and butiko/nakladka.sh for the daemon entries. The entries carry the store's ids, so on a Deck where
    the daemon is managed from another source they must not be written: the file would repoint the store's entry."""

    def setUp(self):
        super().setUp()
        self.apps_d = self.p(".config", "butiko", "apps.d")
        os.makedirs(self.p(".config", "butiko"))
        self.marks = self.p(".local", "state", "butiko")

    def entries(self, *args, **env):
        return self.d.run(["bash", os.path.join(ROOT, "butiko", "wpisy.sh"), *args], check=False, **env)

    def recipe(self, ident, **env):
        return self.d.run(["bash", os.path.join(ROOT, "butiko", "nakladka.sh")], check=False, timeout=180,
                          BUTIKO_APP_ID=ident, BUTIKO_APP_DIR=ROOT, **env)

    def entry(self, name):
        return os.path.join(self.apps_d, STORE_ID[name] + ".toml")

    def test_fresh_deck_gets_the_entries(self):
        r = self.entries()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for name in NAMES:
            self.assertEqual(self.read(self.entry(name)), self.read(os.path.join(ROOT, "butiko", "apps.d", STORE_ID[name] + ".toml")))
        self.assertEqual(self.entries().stdout, "", "second run: nothing to do")

    def test_other_installation_keeps_its_place_in_the_store(self):
        self.other_installation("rado")
        r = self.entries()
        self.assertIn("rado jest na tym Decku zarządzany z innego źródła", r.stdout)
        self.assertFalse(os.path.exists(self.entry("rado")))
        self.assertTrue(os.path.isfile(self.entry("salto")))
        self.assertTrue(os.path.isfile(os.path.join(self.apps_d, "konsole-deck.toml")))
        self.assertIn("managed from another source", self.entries(KONZOLETO_LANG="en").stdout)

    def test_entry_pointing_at_another_repo_is_never_overwritten(self):
        theirs = '[[app]]\nid = "saltilo-deck"\nsource = "git"\npath = "~/src/steamdeck"\n'
        self.write(self.entry("salto"), theirs)
        self.entries()
        self.assertEqual(self.read(self.entry("salto")), theirs)

    def test_update_marker_of_another_repo_blocks_the_entry(self):
        """Butiko remembers the commit it installed an entry from; a commit this clone does not have = another repo."""
        self.write(os.path.join(self.marks, "rado-deck.commit"), "b" * 40 + "\n")
        self.entries()
        self.assertFalse(os.path.exists(self.entry("rado")))
        self.assertEqual(self.read(os.path.join(self.marks, "rado-deck.commit")).strip(), "b" * 40)

    def test_switch_forces_and_forbids(self):
        self.other_installation("rado")
        self.entries(KONZOLETO_BUTIKO_DAEMONS="0")
        self.assertFalse(os.path.exists(self.entry("salto")))
        self.assertFalse(os.path.exists(self.entry("rado")))
        self.entries(KONZOLETO_BUTIKO_DAEMONS="rado")
        self.assertTrue(os.path.isfile(self.entry("rado")))
        self.assertTrue(os.path.isfile(self.entry("salto")), "salto had nothing against it")

    @tk.needs_git_clone
    def test_markers_only_for_daemons_konzoleto_installed(self):
        os.makedirs(self.p("src"))
        os.symlink(ROOT, self.p("src", "konzoleto"))
        script = self.p("src", "konzoleto", "butiko", "wpisy.sh")
        self.install("salto")
        self.other_installation("rado")
        self.d.run(["bash", script, "--znaczniki"])
        head = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        self.assertEqual(self.read(os.path.join(self.marks, "saltilo-deck.commit")).strip(), head)
        self.assertEqual(self.read(os.path.join(self.marks, "konsole-deck.commit")).strip(), head)
        self.assertFalse(os.path.exists(os.path.join(self.marks, "rado-deck.commit")))

    @tk.needs_git_clone
    def test_removal_takes_the_marker_and_only_of_what_is_gone(self):
        head = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        self.entries()
        for name in NAMES:
            self.install(name)
            self.write(os.path.join(self.marks, STORE_ID[name] + ".commit"), head + "\n")
        self.uninstall("rado")
        self.assertFalse(os.path.exists(os.path.join(self.marks, "rado-deck.commit")))
        self.assertTrue(os.path.isfile(self.entry("rado")), "the entry stays: the store offers the installation again")
        self.entries("--remove")                    # deck --uninstall --no-daemons: salto still works and gets its updates
        self.assertTrue(os.path.isfile(self.entry("salto")))
        self.assertTrue(os.path.isfile(os.path.join(self.marks, "saltilo-deck.commit")))
        self.assertFalse(os.path.exists(self.entry("rado")))

    def test_removal_leaves_the_marker_of_another_repo(self):
        self.install("rado")
        marker = os.path.join(self.marks, "rado-deck.commit")
        self.write(marker, "b" * 40 + "\n")
        self.uninstall("rado")
        self.assertTrue(os.path.isfile(marker))

    def test_recipe_installs_under_the_stores_ids(self):
        for name in NAMES:
            r = self.recipe(STORE_ID[name])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("== 2/2", r.stdout)
            self.assertTrue(os.path.isfile(self.bin(name)))
            self.assertTrue(os.path.isfile(self.entry(name)))
        self.assertFalse(os.path.exists(self.flag), "Butiko has no terminal: no consent, no flag")
        self.assertFalse(os.path.exists(self.p(".config", "konsole-deck")), "a daemon entry installs the daemon only")
        self.assertEqual(self.recipe("salto").returncode, 0, "the plain name works too")

    def test_recipe_fails_loudly_next_to_another_installation(self):
        self.other_installation("rado")
        self.write(os.path.join(self.marks, "rado-deck.commit"), "b" * 40 + "\n")
        before = self.snapshot()
        r = self.recipe("rado-deck")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("rado jest już zainstalowany z innego źródła", r.stdout)
        after = self.snapshot()
        self.assertFalse(os.path.exists(self.entry("rado")))
        for path in (self.bin("rado"), self.unit("rado"), os.path.join(self.marks, "rado-deck.commit")):
            self.assertEqual(after[path], before[path])

    def test_redirect_without_take_over_is_not_enough(self):
        self.other_installation("rado")
        r = self.recipe("rado-deck", KONZOLETO_Z_STEAMDECK="a" * 40)
        self.assertEqual(r.returncode, 3)
        self.assertEqual(self.read(self.bin("rado")), "# installed from another repository\n")
        self.assertFalse(os.path.exists(self.entry("rado")))

    @tk.needs_git_clone
    def test_redirect_with_take_over_moves_daemon_entry_and_marker(self):
        """The author's switch: his other repo's installer hands over (commit of that clone + the explicit take-over)."""
        old = "a" * 40
        self.other_installation("rado")
        self.write(self.entry("rado"), '[[app]]\nid = "rado-deck"\npath = "~/src/steamdeck"\n')
        marker = os.path.join(self.marks, "rado-deck.commit")
        self.write(marker, "b" * 40 + "\n")
        r = self.recipe("rado-deck", KONZOLETO_Z_STEAMDECK=old, KONZOLETO_DAEMON_TAKEOVER="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("rado aktualizuje się od teraz z repo konzoleto.", r.stdout)
        self.assertEqual(self.read(self.bin("rado")), self.read(os.path.join(DAEMONS, "rado", "rado.py")))
        self.assertIn('path = "~/src/konzoleto"', self.read(self.entry("rado")))
        head = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        self.write(marker, old + "\n")                       # Butiko saves the other clone's commit right after the recipe
        for _ in range(80):
            if self.read(marker).strip() == head:
                break
            time.sleep(0.1)
        else:
            self.fail("the marker was not moved to this repo's commit")


@unittest.skipUnless(os.path.isdir(HANDOFF), "no handoff/ in this tree (public release)")
class Handoff(unittest.TestCase):
    """handoff/ holds the ready redirect for the author's other repository; it is never exported."""

    def test_scripts_parse(self):
        found = 0
        for base, _dirs, names in os.walk(HANDOFF):
            for n in names:
                if n.endswith(".sh"):
                    found += 1
                    r = subprocess.run(["bash", "-n", os.path.join(base, n)], capture_output=True, text=True)
                    self.assertEqual(r.returncode, 0, f"{n}: {r.stderr}")
        self.assertGreaterEqual(found, 3)

    def test_excluded_from_the_public_export(self):
        with open(os.path.join(ROOT, "release", "public-exclude.txt"), encoding="utf-8") as f:
            self.assertIn("handoff", [l.strip().rstrip("/") for l in f])


class NeverFatal(unittest.TestCase):
    """A strange settings file, state file or program on port 8080 must not send the daemons into a restart loop."""

    def test_rado_full_below_dead(self):
        rado = load("rado")
        rado.log = lambda *a: None
        rado.apply_config({"full": 5000})
        self.assertGreater(rado.FULL, rado.DEAD)
        rado.apply_config({"dead": 6000, "full": 9000})
        self.assertEqual((rado.DEAD, rado.FULL), (6000, 9000))

    def test_an_unexpected_error_does_not_end_the_daemon(self):
        class Enough(BaseException):
            pass
        for name in NAMES:
            daemon, starts, pauses = load(name), [], []
            daemon.log = lambda *a: None

            def serve():
                starts.append(1)
                if len(starts) == 4:
                    raise Enough
                raise ValueError("strange")
            daemon.serve = serve
            real, daemon.time.sleep = daemon.time.sleep, pauses.append
            try:
                self.assertRaises(Enough, daemon.run_forever)
            finally:
                daemon.time.sleep = real
            self.assertEqual(pauses, [2.0, 4.0, 8.0], name)

    def serve_reports(self, daemon, reports, until, **patches):
        """serve() with a socket in place of the pad: reports are sent every 4 ms from a thread, then silence."""
        import socket
        import threading
        ours, theirs = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        ours.setblocking(False)

        class Stop(BaseException):
            pass
        fds = [os.dup(ours.fileno())]
        daemon.open_deck = lambda: fds.pop() if fds else None
        daemon.log = lambda *a: None
        for k, v in patches.items():
            setattr(daemon, k, v)

        def send():
            for r in reports:
                theirs.send(r)
                time.sleep(0.004)
        t = threading.Thread(target=send)
        t.start()
        end, real = time.monotonic() + until, daemon.select.select

        def select(r, w, x, timeout=None):
            if time.monotonic() > end:
                raise Stop
            return real(r, w, x, min(timeout, 0.05))
        with unittest.mock.patch.object(daemon.select, "select", select):
            self.assertRaises(Stop, daemon.serve)
        t.join()
        ours.close()
        theirs.close()

    def test_rado_stops_when_the_pad_goes_quiet(self):
        rado, clicks = load("rado"), []

        def report(y, r2):
            b = bytearray(64)
            b[0:3] = rado.DECK_REPORT
            struct.pack_into("<h", b, rado.AXIS_Y, y)
            struct.pack_into("<h", b, rado.TRIGGER_R, r2)
            return bytes(b)

        def xdotool(*a):
            if a[0] == "click":
                clicks.append(time.monotonic())
            return "konsole\n"
        start = time.monotonic()
        self.serve_reports(rado, [report(0, 0)] * 5 + [report(32000, 32000)] * 100, 1.6, xdotool=xdotool, ext_pad_paths=lambda: [])
        self.assertGreater(len(clicks), 5)
        self.assertLess(max(clicks) - start, 1.2, "the scrolling must end with the reports")

    def test_salto_sees_a_paddle_although_it_sleeps_between_reads(self):
        salto, switched = load("salto"), []
        on, off = bytearray(64), bytearray(64)
        for b in (on, off):
            b[0:3] = salto.DECK_REPORT
        byte, bit = salto.R4
        on[byte] |= 1 << bit
        self.serve_reports(salto, [bytes(off)] * 20 + [bytes(on)] * 60 + [bytes(off)] * 20, 0.9, switch=switched.append,
                           snapshot=lambda: ([5, 6], 5), load_order=lambda: [5, 6], save_order=lambda m: None,
                           open_pads=lambda p: {}, park_pointer=lambda switched=False: False, steam_ui=lambda *a, **k: None)
        self.assertEqual(switched, [6])

    def test_salto_order_file(self):
        salto = load("salto")
        with tempfile.TemporaryDirectory() as tmp:
            salto.ORDER_FILE = os.path.join(tmp, "order.json")
            for text in ("null", "5", "{", "\"x\""):
                with open(salto.ORDER_FILE, "w") as f:
                    f.write(text)
                self.assertEqual(salto.load_order(), [])

    def test_salto_something_else_on_the_debugging_port(self):
        import socket
        import threading
        salto = load("salto")
        for answer in (b"hello\r\n", b"HTTP/1.0 200 OK\r\n\r\n[1]", b"HTTP/1.0 200 OK\r\n\r\nnull"):
            with socket.create_server(("127.0.0.1", 0)) as server:
                def serve():
                    c, _ = server.accept()
                    with c:
                        c.recv(4096)
                        c.sendall(answer)
                t = threading.Thread(target=serve)
                t.start()
                salto.CEF = "127.0.0.1:%d" % server.getsockname()[1]
                self.assertIsNone(salto.cef_eval("1"), answer)
                t.join()


if __name__ == "__main__":
    unittest.main()
