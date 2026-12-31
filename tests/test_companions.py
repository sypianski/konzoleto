"""Diktilo and Butiko offered by the installer (wspolne/companions.sh): consent, checksum, what is left alone, uninstalling.

    python3 -B -m unittest discover -s tests -p 'test_companions.py' -v

The package is a stand-in with the same layout and exit codes as the real one; curl copies it instead of downloading.
"""
import hashlib
import io
import os
import re
import tarfile
import tempfile
import unittest

import test_konzoleto as tk

PINNED = os.path.join(tk.ROOT, "wspolne", "COMPANIONS_PINNED")
INSTALL = r"""#!/usr/bin/env bash
echo "installer $*" >> "$ATRAPY_LOG"
code=${FAKE_CODE:-0}; [ "$code" != 3 ] || exit 3
lib=$HOME/.local/lib/diktilo; mkdir -p "$lib" "$HOME/.local/bin"
echo program > "$HOME/.local/bin/diktilo"; cp "$(dirname "$0")/uninstall.sh" "$lib/"
sha256sum "$HOME/.local/bin/diktilo" > "$lib/MANIFEST"
exit "$code"
"""
UNINSTALL = """#!/usr/bin/env bash
echo uninstaller >> "$ATRAPY_LOG"; rm -rf "$HOME/.local/lib/diktilo" "$HOME/.local/bin/diktilo"
"""


class Pinned(unittest.TestCase):
    def test_exact_versions_and_checksums(self):
        with open(PINNED, encoding="utf-8") as f:
            pin = dict(line.strip().split("=", 1) for line in f if re.match(r"[A-Z]+_[A-Z0-9]+=", line))
        self.assertRegex(pin["DIKTILO_SHA256"], r"^[0-9a-f]{64}$")
        self.assertRegex(pin["BUTIKO_SHA256"], r"^([0-9a-f]{64}|DO_UZUPELNIENIA)$")
        for name in ("DIKTILO", "BUTIKO"):
            self.assertTrue(pin[name + "_URL"].startswith({"DIKTILO": "https://github.com/sypianski/diktilo/", "BUTIKO": "https://github.com/sypianski/butiko-versioni/"}[name]))
            self.assertIn("{VERSION}", pin[name + "_URL"])
            self.assertNotIn("latest", pin[name + "_URL"])


class Companions(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = os.path.realpath(self._tmp.name)
        self.d = tk.Deck(self.tmp)
        self.package = os.path.join(self.tmp, "package")
        with tarfile.open(self.package, "w:gz") as t:
            for name, text in (("install.sh", INSTALL), ("uninstall.sh", UNINSTALL)):
                info = tarfile.TarInfo("diktilo-deck-9/" + name)
                info.size, info.mode = len(text.encode()), 0o755
                t.addfile(info, io.BytesIO(text.encode()))
        self.d.atrapa("curl", 'echo "curl $*" >> "$ATRAPY_LOG"; while [ $# -gt 0 ]; do [ "$1" != -o ] || out=$2; shift; done; cp "$FAKE_FILE" "$out"')
        self.pin = os.path.join(self.tmp, "pin")
        self.write_pin(self.package)
        self.d.domyslne.update(KONZOLETO_COMPANIONS_PINNED=self.pin, FAKE_FILE=self.package, TMPDIR=self.tmp,
                               KONZOLETO_PRIVATE_DIR=tk.NO_OVERLAY)

    def tearDown(self):
        self._tmp.cleanup()

    def write_pin(self, path, name="DIKTILO", suma=None):
        with open(path, "rb") as f:
            suma = suma or hashlib.sha256(f.read()).hexdigest()
        with open(self.pin, "w") as f:
            f.write(f"{name}_VERSION=9\n{name}_URL=https://example.invalid/v{{VERSION}}/x\n{name}_SHA256={suma}\n")

    def sh(self, code, answer="", check=True, **extra):
        script = f'. "{tk.ROOT}/wspolne/companions.sh"; {code}'
        return self.d.run(["bash", "--norc", "-euc", f"{{ {script}; }} <<< {answer!r}"], check=check, **extra)

    def installed(self):
        return os.path.exists(os.path.join(self.d.home, ".local", "bin", "diktilo"))

    def leftovers(self):
        return [n for n in os.listdir(self.tmp) if n.startswith("konzoleto-")]

    def test_no_terminal_no_question_and_no_download(self):
        self.assertEqual(self.sh("companion_offer diktilo").stdout, "")
        self.assertNotIn("curl", self.d.wywolania())

    def test_default_answer_is_no_and_the_text_says_what_it_does(self):
        out = self.sh("companion_offer diktilo", KONZOLETO_INTERAKTYWNIE="1").stdout
        for word in ("mikrofon", "przyciski pada", "w tle", "574 MB", "Hugging Face", "serwer", "GPL-3.0", "[y/N]"):
            self.assertIn(word, out)
        self.assertNotIn("curl", self.d.wywolania())
        out = self.sh("companion_offer diktilo", KONZOLETO_INTERAKTYWNIE="1", KONZOLETO_LANG="en").stdout
        for word in ("microphone", "pad buttons", "background", "574 MB", "Hugging Face", "server", "GPL-3.0"):
            self.assertIn(word, out)

    def test_yes_installs_and_uninstall_takes_only_ours(self):
        self.sh("companion_offer diktilo", "y", KONZOLETO_INTERAKTYWNIE="1")
        self.assertTrue(self.installed())
        calls = self.d.wywolania()
        self.assertIn("https://example.invalid/v9/x", calls)
        self.assertIn("installer --ui-language pl\n", calls)                 # its own questions stay with a terminal
        self.assertEqual(self.sh("companion_state diktilo").stdout, "ours\n")
        self.assertEqual(self.leftovers(), [])
        self.assertEqual(self.sh("companion_offer diktilo", "y", KONZOLETO_INTERAKTYWNIE="1").stdout, "")   # not asked again
        self.sh("companion_remove diktilo quiet")
        self.assertFalse(self.installed())
        self.assertEqual(self.sh("companion_state diktilo").stdout, "absent\n")

    def test_consent_by_variable_without_a_terminal(self):
        self.sh("companion_offer diktilo", KONZOLETO_DIKTILO="1")
        self.assertIn("installer --yes --engine local --ui-language pl\n", self.d.wywolania())
        self.sh("companion_remove diktilo")
        self.assertIn("pominięte", self.sh("companion_offer diktilo", "y", KONZOLETO_DIKTILO="0", KONZOLETO_INTERAKTYWNIE="1").stdout)
        self.assertFalse(self.installed())

    def test_updated_by_somebody_else_is_not_ours_any_more(self):
        self.sh("companion_offer diktilo", KONZOLETO_DIKTILO="1")
        with open(os.path.join(self.d.home, ".local", "lib", "diktilo", "MANIFEST"), "a") as f:
            f.write("newer\n")
        self.assertEqual(self.sh("companion_state diktilo").stdout, "other\n")
        self.assertIn("zostaje", self.sh("companion_command diktilo --uninstall").stdout)
        self.assertTrue(self.installed())

    def test_wrong_checksum_runs_nothing(self):
        self.write_pin(self.package, suma="0" * 64)
        r = self.sh("companion_command diktilo", check=False, KONZOLETO_DIKTILO="1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("SHA256", r.stderr)
        self.assertNotIn("installer", self.d.wywolania())
        self.assertEqual(self.leftovers(), [])

    def test_exit_codes_of_its_installer(self):
        r = self.sh("companion_command diktilo", check=False, KONZOLETO_DIKTILO="1", FAKE_CODE="3")
        self.assertEqual((r.returncode, self.installed()), (3, False))
        r = self.sh("companion_command diktilo", check=False, KONZOLETO_DIKTILO="1", FAKE_CODE="4")
        self.assertEqual(r.returncode, 4)
        self.assertIn("diktilo setup", r.stderr)
        self.assertEqual(self.sh("companion_state diktilo").stdout, "ours\n")
        self.sh("companion_remove diktilo")
        self.sh("companion_offer diktilo; echo goes on", KONZOLETO_DIKTILO="1", FAKE_CODE="1")   # never stops install.sh deck

    def test_in_place_but_its_service_stopped(self):
        """Code 1 of its installer with the files in place: konzoleto goes on, and the closing screen says it does not run."""
        self.d.atrapa("systemctl", 'case "$*" in *is-active*diktilo*) exit ${FAKE_ACTIVE:-3} ;; esac')
        r = self.sh("companion_offer diktilo; echo goes on", KONZOLETO_DIKTILO="1", FAKE_CODE="1")
        self.assertIn("goes on", r.stdout)
        self.assertIn("systemctl --user restart diktilo.service", r.stderr)
        self.assertNotIn("Ponów", r.stderr)
        self.assertEqual(self.sh("companion_state diktilo").stdout, "ours\n")
        screen = f'. "{tk.ROOT}/wspolne/summary.sh"; summary_deck "{tk.ROOT}"'
        self.assertRegex(self.sh(screen).stdout.split("Nie zrobione:")[1], "Diktilo jest wgrane, ale jego usługa się zatrzymała")
        self.assertIn("✓ Diktilo", self.sh(screen, FAKE_ACTIVE="0").stdout)      # repaired since then

    # --- Butiko: a regular part of `install.sh deck` ---------------------------------------------------------------------

    BUTIKO = """[ "${1:-}" != --uninstall ] || { rm -f "$HOME/Applications/Butiko.AppImage" "$HOME/.config/butiko/apps.toml"; echo gone; exit 0; }
echo "butiko steam=$BUTIKO_STEAM" >> "$ATRAPY_LOG"; mkdir -p "$HOME/Applications" "$HOME/.config/butiko"
echo x > "$HOME/Applications/Butiko.AppImage"; [ -z "${FAKE_FAIL:-}" ] || { echo "no list of apps" >&2; exit 1; }
echo list > "$HOME/.config/butiko/apps.toml"
"""

    def butiko(self, **extra):
        self.script = os.path.join(self.tmp, "butiko.sh")
        with open(self.script, "w") as f:
            f.write(self.BUTIKO)
        self.write_pin(self.script, "BUTIKO")
        self.d.domyslne.update(FAKE_FILE=self.script, KONZOLETO_BUTIKO="", **extra)

    def deck(self, *args, **extra):
        if not os.path.exists(os.path.join(self.d.home, ".local", "share", "Steam")):
            tk._fake_steam(self.d.home)
        self.d.atrapa("pgrep", "exit 1")
        return self.d.run(["bash", os.path.join(tk.ROOT, "install.sh"), "deck", "--force", "--no-daemons", *args], timeout=120, **extra).stdout

    def app(self):
        return os.path.exists(os.path.join(self.d.home, "Applications", "Butiko.AppImage"))

    def entry(self):
        return os.path.exists(os.path.join(self.d.home, ".config", "butiko", "apps.d", "konsole-deck.toml"))

    def test_butiko_without_a_checksum_is_not_downloaded(self):
        self.butiko()
        self.write_pin(self.script, "BUTIKO", "DO_UZUPELNIENIA")
        self.assertEqual(self.sh("companion_butiko 1").stdout, "")
        self.assertEqual(self.sh("companion_command butiko", check=False).returncode, 1)
        self.assertNotIn("curl", self.d.wywolania())

    def test_deck_installs_butiko_without_a_question_and_keeps_it(self):
        self.butiko()
        out = self.deck()
        self.assertIn("Instaluję razem:", out.split("Pobieram")[0])
        self.assertIn("Butiko (sklep, który potem", out.split("Pobieram")[0])
        self.assertIn("✓ Butiko", out)
        self.assertIn("butiko steam=no\n", self.d.wywolania())
        self.assertTrue(self.entry(), "konzoleto is on its list")
        self.assertEqual(self.sh("companion_state butiko").stdout, "ours\n")
        downloads = self.d.wywolania().count("curl ")
        self.assertIn("już zainstalowane", self.deck())
        self.assertEqual(self.d.wywolania().count("curl "), downloads)
        out = self.deck("--uninstall")
        self.assertIn("Butiko zostaje", out)
        self.assertTrue(self.app())
        self.assertFalse(self.entry(), "nothing dead on the list")
        self.sh("companion_command butiko --uninstall")
        self.assertFalse(self.app())
        self.assertEqual(self.sh("companion_state butiko").stdout, "absent\n")

    def test_consent_to_the_shortcut_covers_butiko(self):
        self.butiko()
        self.deck(KONZOLETO_SKROT="1")
        self.assertIn("butiko steam=yes\n", self.d.wywolania())
        self.assertEqual(self.leftovers(), [])

    def test_left_out_with_the_switch(self):
        self.butiko()
        for args, extra in ((["--no-butiko"], {}), ([], {"KONZOLETO_BUTIKO": "0"})):
            out = self.deck(*args, **extra)
            self.assertIn("nie jest zainstalowane (--no-butiko)", out)
            self.assertNotIn("sklep, który potem", out)
            self.assertFalse(self.app())

    def test_existing_butiko_is_left_alone(self):
        self.butiko()
        os.makedirs(os.path.join(self.d.home, ".config", "butiko"))
        with open(os.path.join(self.d.home, ".config", "butiko", "apps.toml"), "w") as f:
            f.write("mine\n")
        self.deck()
        self.assertNotIn("curl", self.d.wywolania())
        self.assertTrue(self.entry())
        self.assertIn("jego własnym instalatorem", self.sh("companion_command butiko --uninstall").stdout)

    def test_failures_do_not_stop_the_installation_and_are_explained(self):
        self.butiko()
        self.write_pin(self.script, "BUTIKO", "0" * 64)
        out = self.deck()
        self.assertRegex(out, r"Butiko nie jest zainstalowane \(suma SHA256.*tę samą komendę")
        self.assertIn("install.sh butiko ", out.split("Co dalej:")[1])
        self.assertFalse(self.app())
        self.butiko()
        self.assertRegex(self.deck(FAKE_FAIL="1"), r"nie jest zainstalowane \(no list of apps\)")
        self.assertIn("✓ Butiko", self.deck(), "a half-made installation is repeated")
        self.d.atrapa("curl", "exit 22")
        self.sh("companion_remove butiko")
        self.assertRegex(self.deck(), r"nie jest zainstalowane \(nie udało się pobrać")

    def test_butiko_as_a_separate_command(self):
        self.butiko()
        command = ["bash", os.path.join(tk.ROOT, "install.sh"), "butiko"]
        self.d.run(command)
        self.assertTrue(self.app())
        self.assertFalse(self.entry(), "konzoleto itself is not installed here")
        self.d.run([*command, "--uninstall"])
        state = os.path.join(self.d.home, ".local", "state", "steamdeck", "konsole-deck")
        os.makedirs(state)
        with open(os.path.join(state, "pliki"), "w") as f:
            f.write("x\n")
        self.d.run(command)
        self.assertTrue(self.entry())

    def test_whole_installation_and_uninstallation(self):
        tk._fake_steam(self.d.home)
        self.d.atrapa("pgrep", "exit 1")
        install = ["bash", os.path.join(tk.ROOT, "install.sh"), "deck", "--force", "--no-daemons"]
        out = self.d.run(install, timeout=120, KONZOLETO_DIKTILO="1").stdout
        self.assertIn("część rodziny vaporilo", out)
        self.assertIn("✓ Diktilo", out)
        self.d.run([*install, "--uninstall"], timeout=120)
        self.assertFalse(self.installed())
        self.assertIn("uninstaller", self.d.wywolania())


if __name__ == "__main__":
    unittest.main()
