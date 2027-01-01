"""Files of the Steam client: whole or not at all, never while Steam runs, one broken account does not stop the others; and the
permission to restart Steam, which can be withdrawn while the service waits.

    python3 -B -m unittest discover -s tests -p 'test_steam_files.py' -v
"""
import importlib.util
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import test_konzoleto as tk

for p in (os.path.join(tk.ROOT, "wspolne"), tk.STEAM_INPUT):
    if p not in sys.path:
        sys.path.insert(0, p)
import apply_neptune  # noqa: E402
import gen_generic  # noqa: E402
import steaminput  # noqa: E402
import vdf  # noqa: E402


def module(name, *path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(tk.ROOT, *path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class WholeFiles(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.f = self.dir / "a.vdf"
        self.f.write_bytes(b"old")

    def tearDown(self):
        self._tmp.cleanup()

    def test_replaces_and_keeps_mode_and_times(self):
        os.chmod(self.f, 0o640)
        os.utime(self.f, ns=(5_000_000_001, 7_000_000_003))
        vdf.write_file(self.f, b"new", keep_times=True)
        st = self.f.stat()
        self.assertEqual((self.f.read_bytes(), st.st_mode & 0o777, st.st_mtime_ns), (b"new", 0o640, 7_000_000_003))
        self.assertEqual(os.listdir(self.dir), ["a.vdf"])

    def test_an_interrupted_write_leaves_the_old_file(self):
        with mock.patch.object(vdf.os, "replace", side_effect=OSError("power")), self.assertRaises(OSError):
            vdf.write_file(self.f, b"new")
        self.assertEqual(self.f.read_bytes(), b"old")
        self.assertEqual(os.listdir(self.dir), ["a.vdf"])

    def test_a_link_stays_a_link(self):
        link = self.dir / "link.vdf"
        link.symlink_to("a.vdf")
        vdf.write_file(link, b"new")
        self.assertTrue(link.is_symlink())
        self.assertEqual(self.f.read_bytes(), b"new")

    def test_no_script_writes_a_steam_file_in_place(self):
        for name in ("apply_neptune.py", "skrot_konsole.py", "skrot_herdr.py"):
            text = Path(tk.STEAM_INPUT, name).read_text(encoding="utf-8")
            for line in text.splitlines():
                if ".write_bytes(" in line or ".write_text(" in line:
                    self.assertTrue("bak.write_bytes(raw)" in line or "entries.json" in line, f"{name}: {line.strip()}")

    def test_a_name_that_is_not_utf8_survives(self):
        raw = b"\x00shortcuts\x00\x000\x00\x01AppName\x00Caf\xe9\x00\x08\x08\x08"
        self.assertEqual(vdf.bdumps(vdf.bloads(raw)), raw)


class PadTypes(unittest.TestCase):
    def test_the_three_lists_agree(self):
        self.assertEqual(sorted(apply_neptune.PAD_TYPES), sorted(gen_generic.TYPES))
        self.assertEqual(sorted(apply_neptune.PAD_TYPES), sorted(steaminput.PAD_TYPES))


def keyboard_set(build=b"1"):
    """A pretend basicui_neptune.vdf: what the patches look for, and enough tabs before it to make up for the size."""
    dpad = b"".join(b'\t\t\t"binding"\t\t"game_action Keyboard ' + k + b', #Action_' + n + b'"\r\n' for k, n in (
        (b"LEFTSTICK_UP", b"Up"), (b"LEFTSTICK_DOWN", b"Down"), (b"LEFTSTICK_LEFT", b"Left"), (b"LEFTSTICK_RIGHT", b"Right")))
    return (b'"build"\t"' + build + b'"\r\n' + b"\t\t\t\t\t\"filler\"\t\t\"x\"\r\n" * 400 + b'"id"\t\t"20"\r\n\t"button_escape"\r\n'
            b'\t\t\t\t\t"Full_Press"\r\n\t\t\t\t\t{\r\n\t\t\t\t\t\t"bindings"\r\n\t\t\t\t\t\t{\r\n'
            b'\t\t\t\t\t\t\t"binding"\t\t"' + apply_neptune.OSK_START + b'"\r\n\t\t\t\t\t\t}\r\n\t\t\t\t\t}\r\n'
            b'"group"\r\n"id"\t\t"56"\r\n' + dpad + b'"group"\r\n')


class Keyboard(unittest.TestCase):
    """The patches of the on-screen keyboard on pretend files of the client."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.steam = Path(self._tmp.name)
        self.base = self.steam / "controller_base/basicui_neptune.vdf"
        self.bak = self.base.with_name(self.base.name + ".konsole-bak")
        self.base.parent.mkdir()
        self.build(b"1", 1_000)
        for p in (mock.patch.object(apply_neptune, "steam", self.steam), mock.patch("builtins.print")):
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        self._tmp.cleanup()

    def build(self, number, seconds):
        self.base.write_bytes(keyboard_set(number))
        os.utime(self.base, (seconds, seconds))

    def test_toggle_and_dpad_keep_size_and_time_and_can_be_undone(self):
        clean = self.base.read_bytes()
        apply_neptune.osk_toggle()
        apply_neptune.osk_dpad()
        out = self.base.read_bytes()
        self.assertEqual((len(out), self.base.stat().st_mtime), (len(clean), 1_000))
        self.assertIn(b"game_action Keyboard B, Back", out)
        self.assertNotIn(apply_neptune.OSK_START, out)
        for key in (b"UP", b"DOWN", b"LEFT", b"RIGHT"):
            self.assertIn(b"key_press " + key + b"_ARROW", out)
        apply_neptune.osk_toggle()
        apply_neptune.osk_dpad()
        self.assertEqual(self.base.read_bytes(), out, "the second run changes nothing")
        self.assertEqual(self.bak.read_bytes(), clean)
        apply_neptune.cofnij_latki()
        self.assertEqual(self.base.read_bytes(), clean)
        self.assertFalse(self.bak.exists())

    def test_the_dpad_alone_makes_a_fresh_copy_of_a_new_build(self):
        self.bak.write_bytes(keyboard_set(b"0"))
        os.utime(self.bak, (500, 500))
        clean = self.base.read_bytes()
        apply_neptune.osk_dpad()
        self.assertNotEqual(self.base.read_bytes(), clean)
        self.assertEqual(self.bak.read_bytes(), clean, "the copy of the former build must not stay")
        apply_neptune.cofnij_latki()
        self.assertEqual(self.base.read_bytes(), clean)

    def test_a_patched_file_never_becomes_the_copy(self):
        clean = self.base.read_bytes()
        apply_neptune.osk_toggle()
        os.utime(self.base, (2_000, 2_000))
        apply_neptune.osk_dpad()
        self.assertEqual(self.bak.read_bytes(), clean)

    def test_position_of_the_keyboard(self):
        f = self.steam / "userdata/1/config/localconfig.vdf"
        f.parent.mkdir(parents=True)
        f.write_text('"x"\n{\n\t"keyboard_initial_location_overlay"\t\t"\\"bottom\\""\n}\n')
        apply_neptune.osk_top(self.steam / "userdata/1")
        self.assertIn('"keyboard_initial_location_overlay"\t\t"\\"center-top\\""', f.read_text())


class Accounts(unittest.TestCase):
    setUp = tk.SkrotKonsole.setUp
    tearDown = tk.SkrotKonsole.tearDown
    py = tk.SkrotKonsole.py

    def steam_runs(self):
        open(os.path.join(self.d.atrapy, "steam-dziala"), "w").close()

    def test_an_unreadable_account_does_not_stop_the_others(self):
        steam = os.path.join(self.d.home, ".local", "share", "Steam")
        broken = os.path.join(steam, "userdata", "1000", "config", "shortcuts.vdf")   # read before 1001
        os.makedirs(os.path.dirname(broken))
        with open(broken, "wb") as f:
            f.write(b"\x00shortcuts\x00\x07broken")
        r = self.py("dodaj", check=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn("konto 1000", r.stderr)
        with open(self.vdf, "rb") as f:
            self.assertIn(b"konzoleto", f.read())
        self.assertEqual(self.py("stan").stdout.strip(), "bez-ukladu")
        self.assertEqual(self.py("usun", check=False).returncode, 1)
        with open(self.vdf, "rb") as f:
            self.assertNotIn(b"konzoleto", f.read())
        with open(broken, "rb") as f:
            self.assertEqual(f.read(), b"\x00shortcuts\x00\x07broken")

    def test_the_layout_is_not_written_while_steam_runs(self):
        self.steam_runs()
        before = {p: p.stat().st_mtime_ns for p in Path(self.d.home).rglob("*")}
        r = self.d.run([sys.executable, "-B", os.path.join(tk.STEAM_INPUT, "apply_neptune.py")], check=False,
                       KONZOLETO_STEAM_ZGODA="latki")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Steam działa", r.stderr)
        self.assertEqual({p: p.stat().st_mtime_ns for p in Path(self.d.home).rglob("*")}, before)

    def test_steam_that_comes_back_in_the_middle_is_noticed(self):
        self.d.atrapa("pgrep", 'n=$(cat "$ATRAPY/n" 2>/dev/null || echo 0); echo $((n+1)) > "$ATRAPY/n"; [ "$n" -ge 1 ] && echo 4242')
        r = self.d.run([sys.executable, "-B", os.path.join(tk.STEAM_INPUT, "apply_neptune.py")], check=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn("konto 1001", r.stderr)


class PermissionWhileWaiting(unittest.TestCase):
    setUp = tk.UkladNaDecku.setUp
    tearDown = tk.UkladNaDecku.tearDown
    uk = tk.UkladNaDecku.uk
    ile_zastosowan = tk.UkladNaDecku.ile_zastosowan
    bezczynny_tryb_gry = tk.UkladNaDecku.bezczynny_tryb_gry

    def test_withdrawn_consent_and_the_manual_switch_count_at_the_end_of_the_wait(self):
        self.d.domyslne.pop("KONZOLETO_STEAM_ZGODA")
        config = Path(self.d.home, ".config", "konzoleto")
        config.mkdir(parents=True)
        consent, manual = config / "zgoda-steam", config / "uklad-recznie"

        def withdraw():
            consent.write_text("restart=nie\n")

        for change in (withdraw, manual.touch):
            consent.write_text("restart=tak\n")
            Path(self.d.atrapy, "stan-xprop").unlink(missing_ok=True)       # Desktop Mode: the service has to wait
            self.uk("po-aktualizacji")
            p = subprocess.Popen(["bash", os.path.join(self.d.docel, "uklad.sh"), "czekaj"], stdout=subprocess.PIPE, text=True,
                                 env=self.d.env(KONZOLETO_UKLAD_STOSUJ=self.stosuj, KONZOLETO_UKLAD_KROK="0.05"))
            try:
                time.sleep(0.5)
                self.assertIsNone(p.poll())
                change()
                self.bezczynny_tryb_gry()
                p.communicate(timeout=15)
            finally:
                p.kill()
            self.assertEqual(self.ile_zastosowan(), 0, change)
            self.assertEqual(self.uk("stan").stdout.strip(), "czeka")


class SteamComesBackAtOnce(tk.WylaczanieSteama):
    """Game Mode starts Steam again a fraction of a second after it exits; the layout has to be written all the same."""
    test_zawieszony_steam_jest_dokanczany = None

    def setUp(self):
        super().setUp()
        self.runtime = os.path.join(self._tmp.name, "run")
        self.drop_in = os.path.join(self.runtime, "systemd", "user", "steam-launcher.service.d", "konzoleto-hold.conf")
        self.d.domyslne.update(XDG_RUNTIME_DIR=self.runtime)
        os.makedirs(self.runtime)
        account = Path(self.d.home, ".local/share/Steam/steamapps/common/Steam Controller Configs/123/config")
        account.mkdir(parents=True)
        self.layout = account / "konzoleto" / "controller_neptune.vdf"
        shortcuts = Path(self.d.home, ".local/share/Steam/userdata/123/config/shortcuts.vdf")
        subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import vdf; "
                        "open(sys.argv[2], 'wb').write(vdf.bdumps([[0, 'shortcuts', []]]))",
                        os.path.join(tk.ROOT, "wspolne"), str(shortcuts)], check=True)
        open(os.path.join(self.d.atrapy, "zamyka"), "w").close()
        self.steam(ignoruje_term=False)

    def test_the_start_of_steam_is_held_back_until_the_files_are_written(self):
        self.d.atrapa("systemctl", f'echo "systemctl $* hold=$([ -e "{self.runtime}/konzoleto-steam-hold" ] && echo yes || echo no) '
                                   f'layout=$([ -e "{self.layout}" ] && echo yes || echo no)" >> "$ATRAPY_LOG"; '
                                   f'cp "{self.drop_in}" "$ATRAPY/drop-in" 2>/dev/null; exit 0')
        kod, log = self.zastosuj()
        self.assertEqual(kod, 0, log)
        reloads = [line for line in self.d.wywolania().splitlines() if "daemon-reload" in line]
        self.assertEqual(len(reloads), 2, reloads)
        self.assertIn("hold=yes layout=no", reloads[0])
        self.assertIn("hold=no layout=yes", reloads[1])
        self.assertIn("ExecStartPre=-/bin/bash -c", Path(self.d.atrapy, "drop-in").read_text())
        self.assertEqual([p for p in Path(self.runtime).rglob("*") if p.is_file()], [])

    def back_after(self, age):
        """Without steam-launcher.service: Steam is back at once and is `age` seconds old."""
        self.d.atrapa("systemctl", "exit 1")
        self.d.atrapa("ps", f"echo {age}")
        self.d.atrapa("steam", 'old=$(cat "$ATRAPY/steam.pid"); ' 'python3 -c "import time; time.sleep(60)" >/dev/null 2>&1 & '
                               'echo $! > "$ATRAPY/steam.pid"; kill "$old"')
        return self.zastosuj()

    def test_a_steam_that_has_only_just_started_does_not_stop_the_layout(self):
        kod, log = self.back_after(1)
        self.assertEqual(kod, 0, log)
        self.assertTrue(self.layout.exists())

    def test_a_steam_that_has_read_its_files_does(self):
        kod, log = self.back_after(30)
        self.assertEqual(kod, 3, log)
        self.assertFalse(self.layout.exists())


class DesktopMode(tk.WylaczanieSteama):
    """Without gamescope the session is somebody's desktop, whatever its name, and must not be replaced by Game Mode."""
    GAMESCOPE = False
    test_steam_zamyka_sie_sam = None

    def test_zawieszony_steam_jest_dokanczany(self):
        self.d.atrapa("systemd-run", 'echo "systemd-run $*" >> "$ATRAPY_LOG"')
        self.steam(ignoruje_term=True)
        kod, log = self.zastosuj()
        self.assertEqual(kod, 0, log)
        self.assertNotIn("steamos-session-select", self.d.wywolania())
        self.assertIn("steam -silent", self.d.wywolania())

    def test_steam_that_was_not_running_stays_off(self):
        self.d.atrapa("systemd-run", 'echo "systemd-run $*" >> "$ATRAPY_LOG"')
        kod, log = self.zastosuj()
        self.assertEqual(kod, 0, log)
        self.assertNotIn("steam -silent", self.d.wywolania())
        self.assertNotIn("steamos-session-select", self.d.wywolania())


class DayNightProfile(unittest.TestCase):
    def test_only_our_profiles_are_swapped(self):
        sunilo = module("sunilo_steam_files", "konsole-deck", "sunilo", "sunilo.py")
        day, night = sunilo.PROFILES["day"], sunilo.PROFILES["night"]
        sessions = {"/Sessions/1": night, "/Sessions/2": "Mine", "/Sessions/3": day}
        written = []

        def qdbus(*a):
            if not a:
                return "org.kde.konsole-1\norg.other\n"
            if len(a) == 1:
                return "/Sessions\n" + "\n".join(sessions)
            if a[2].endswith("setProfile"):
                sessions[a[1]] = a[3]
            return sessions[a[1]]

        for default, expected in ((night, [day + ".profile"]), ("Mine", []), ("", []), (day, [])):
            written.clear()
            sessions["/Sessions/1"] = night
            with mock.patch.multiple(sunilo, qdbus=qdbus, default_profile=lambda: default, announce=mock.Mock(),
                                     announce_tmux=mock.Mock(), run=lambda *a: written.append(a[-1])):
                self.assertEqual(sunilo.apply("day"), 1)
            self.assertEqual(sessions, {"/Sessions/1": day, "/Sessions/2": "Mine", "/Sessions/3": day})
            self.assertEqual(written, expected)


class Frapo(unittest.TestCase):
    def setUp(self):
        self.f = module("frapo_steam_files", "konsole-deck", "frapo", "frapo.py")
        self._tmp = tempfile.TemporaryDirectory()
        self.f.CONSENT_FILE = os.path.join(self._tmp.name, "zgoda-steam")

    def tearDown(self):
        self._tmp.cleanup()

    def test_no_consent_no_connection(self):
        with mock.patch.object(self.f.urllib.request, "urlopen", side_effect=OSError) as connect:
            for text in (None, "debug=nie\n", "debug=tak\ndebug=nie\n"):
                if text:
                    Path(self.f.CONSENT_FILE).write_text(text)
                self.assertIsNone(self.f.cef_eval("1"))
            connect.assert_not_called()
            Path(self.f.CONSENT_FILE).write_text("debug=tak\n")
            self.assertIsNone(self.f.cef_eval("1"))
            connect.assert_called_once()

    def test_time_spent_on_the_context_is_not_holding(self):
        t = self.f.Taps()
        t.update({"menu"}, 10.0)
        t.set_ctx("menu", ("konsole", False), took=0.9)
        self.assertEqual(t.update(set(), 10.0 + 0.9 + 0.1)[1], [("menu", ("konsole", False))])


if __name__ == "__main__":
    unittest.main()
