"""The day/night theme: konsole-deck/sunilo/sunilo.py and `install.sh theme auto`.

    python3 -B -m unittest discover -s tests -p 'test_sunilo.py' -v
"""
import datetime as dt
import importlib.util
import os
import subprocess
import unittest

import test_konzoleto as tk   # the module, not its classes: importing classes would run their tests here a second time

ROOT = tk.ROOT
SOURCE = os.path.join(tk.KONSOLE_DECK, "sunilo")
spec = importlib.util.spec_from_file_location("sunilo", os.path.join(SOURCE, "sunilo.py"))
sunilo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sunilo)


def read(*path):
    with open(os.path.join(*path), encoding="utf-8") as f:
        return f.read()


def utc(*args):
    return dt.datetime(*args, tzinfo=dt.timezone.utc)


class Mode(unittest.TestCase):
    def test_settings(self):
        self.assertEqual(sunilo.parse("hours=7:00-19:30"), ("hours", 420, 1170))
        self.assertEqual(sunilo.parse("location=-33.87,151.21"), ("location", -33.87, 151.21))
        for bad in ("", "hours=07:00", "hours=24:00-07:00", "hours=07:00-07:00", "location=95,10", "location=52", "city=X",
                    "location=52.2,21.0;rm"):
            self.assertRaises(ValueError, sunilo.parse, bad)

    def test_hours_also_across_midnight(self):
        local = dt.timezone(dt.timedelta(hours=2))
        at = lambda h, m=0: dt.datetime(2026, 6, 1, h, m, tzinfo=local)
        for hour, minute, expected in ((6, 59, "night"), (7, 0, "day"), (18, 59, "day"), (19, 0, "night")):
            self.assertEqual(sunilo.mode("hours=07:00-19:00", at(hour, minute)), expected)
        self.assertEqual(sunilo.mode("hours=20:00-04:00", at(23)), "day")
        self.assertEqual(sunilo.mode("hours=20:00-04:00", at(12)), "night")

    def test_sun_in_warsaw(self):
        # 21 June 2026: sunrise about 02:14 UTC, sunset about 19:01 UTC
        rise = sunilo.sun_utc(dt.date(2026, 6, 21), True, 52.23, 21.01)
        sunset = sunilo.sun_utc(dt.date(2026, 6, 21), False, 52.23, 21.01)
        self.assertLess(abs(rise - utc(2026, 6, 21, 2, 14)), dt.timedelta(minutes=5))
        self.assertLess(abs(sunset - utc(2026, 6, 21, 19, 1)), dt.timedelta(minutes=5))

    def test_noon_and_midnight_around_the_world(self):
        for name, lat, lon, noon_utc in (("Sydney", -33.87, 151.21, 2), ("San Francisco", 37.77, -122.42, 20),
                                         ("Auckland", -36.85, 174.76, 0), ("Honolulu", 21.31, -157.86, 22)):
            for month in range(1, 13):
                noon = utc(2026, month, 10, noon_utc)
                setting = "location=%s,%s" % (lat, lon)
                self.assertEqual(sunilo.mode(setting, noon), "day", (name, month))
                self.assertEqual(sunilo.mode(setting, noon + dt.timedelta(hours=12)), "night", (name, month))

    def test_polar_day_and_night(self):
        self.assertEqual(sunilo.mode("location=69.65,18.96", utc(2026, 6, 21, 23)), "day")
        self.assertEqual(sunilo.mode("location=69.65,18.96", utc(2026, 12, 21, 11)), "night")


class ThemeAuto(unittest.TestCase):
    setUp = tk.InstalatorKonsoleDeck.setUp
    tearDown = tk.InstalatorKonsoleDeck.tearDown
    inst = tk.InstalatorKonsoleDeck.inst

    def path(self, *name):
        return os.path.join(self.d.home, *name)

    def theme(self, *args, **extra):
        return subprocess.run(["bash", os.path.join(ROOT, "install.sh"), "theme", *args], env=self.d.env(**extra),
                              capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)

    def files(self):
        return [self.path(".local", "bin", "sunilo.py"), self.path(".config", "systemd", "user", "sunilo.service"),
                self.path(".config", "systemd", "user", "sunilo.timer"),
                self.path(".local", "share", "konsole", "DeckLight.profile")]

    def foreign(self):
        os.makedirs(self.path(".local", "bin"), exist_ok=True)
        with open(self.files()[0], "w") as f:
            f.write("# another sunilo\n")

    def test_auto_installs_and_another_theme_removes(self):
        self.assertEqual(self.inst().returncode, 0)
        for f in self.files():
            self.assertFalse(os.path.exists(f), "sunilo without being chosen")
        r = self.theme("auto", "--location", "52.23,21.01")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("location=52.23,21.01", r.stdout)
        for f in self.files():
            self.assertTrue(os.path.exists(f), f)
        dark, light = (read(self.path(".local", "share", "konsole", n)) for n in ("Deck.profile", "DeckLight.profile"))
        self.assertEqual(dark, read(tk.KONSOLE_DECK, "Deck.profile"))
        self.assertIn("ColorScheme=TokyoNightDay\n", light)
        self.assertIn("Name=DeckLight\n", light)
        self.assertIn("enable --now sunilo.timer", self.d.wywolania())
        self.assertIn("auto, location=52.23,21.01", self.theme().stdout)
        self.assertEqual(self.inst().returncode, 0)                    # an update keeps it
        self.assertTrue(os.path.exists(self.files()[0]))
        r = self.theme("light")                                        # our own DeckLight is no reason to refuse
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for f in self.files():
            self.assertFalse(os.path.exists(f), f)
        self.assertIn("disable --now sunilo.timer", self.d.wywolania())

    def test_bad_values_change_nothing(self):
        for args in (("auto", "--hours", "7-19"), ("auto", "--city", "X"), ("light", "--hours", "07:00-19:00")):
            r = self.theme(*args)
            self.assertEqual(r.returncode, 2, args)
            self.assertFalse(os.path.exists(self.path(".config", "konzoleto", "theme")), args)

    def test_sunilo_from_another_source_is_left_alone(self):
        self.foreign()
        self.assertEqual(self.inst().returncode, 0)
        r = self.theme("auto")
        self.assertEqual(r.returncode, 1)
        self.assertIn("--force", r.stderr)
        self.assertEqual(read(self.files()[0]), "# another sunilo\n")
        self.assertFalse(os.path.exists(self.path(".config", "konzoleto", "theme")))
        self.assertEqual(self.theme("auto", "--force").returncode, 0)
        self.assertIn("day/night theme", read(self.files()[0]))
        self.assertEqual(self.theme("dark").returncode, 0)
        self.assertEqual(read(self.files()[0]), "# another sunilo\n", "the other tool did not come back")

    def test_uninstall_removes_everything(self):
        self.assertEqual(self.inst(KONZOLETO_THEME="auto").returncode, 0)
        self.assertTrue(os.path.exists(self.files()[0]))
        r = subprocess.run(["bash", os.path.join(tk.KONSOLE_DECK, "uninstall.sh")], env=self.d.env(), capture_output=True,
                           text=True, timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for f in self.files() + [self.path(".config", "konzoleto", "theme"), self.path(".config", "konzoleto", "sunilo")]:
            self.assertFalse(os.path.exists(f), f)


class Questions(unittest.TestCase):
    """The two questions `install.sh deck` asks in a terminal; the functions run alone, with the answers on stdin."""
    setUp = tk.InstalatorKonsoleDeck.setUp
    tearDown = tk.InstalatorKonsoleDeck.tearDown

    def ask(self, code, answers, **extra):
        env = self.d.env(REPO=ROOT, **{"KONZOLETO_INTERAKTYWNIE": "1", **extra})
        r = subprocess.run(["bash", "-euo", "pipefail", "-c", code], env=env, input=answers, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout + r.stderr

    THEME = '. "$REPO/wspolne/zaleznosci.sh"; . "$REPO/wspolne/theme.sh"; theme_ask'
    # the real installation of herdr is tested in test_konzoleto.py; here only which way is taken
    HERDR = ('. "$REPO/wspolne/tryb.sh"; tryb_polecenie() { echo "CHOSEN $1 consent=${KONZOLETO_HERDR:-}"; return ${FAIL:-0}; }; '
             'tryb_install "$REPO"; echo CONTINUES')

    def config(self, name):
        path = os.path.join(self.d.home, ".config", "konzoleto", name)
        return read(path).strip() if os.path.exists(path) else None

    def test_theme(self):
        self.ask(self.THEME, "3\n52.23, 21.01\n")
        self.assertEqual((self.config("theme"), self.config("sunilo")), ("auto", "location=52.23,21.01"))
        self.assertEqual(self.ask(self.THEME, "2\n"), "", "a saved choice must not be asked about again")

    def test_theme_enter_means_dark(self):
        self.ask(self.THEME, "\n")
        self.assertEqual(self.config("theme"), "dark")

    def test_no_terminal_no_question(self):
        self.assertEqual(self.ask(self.THEME, "3\n", KONZOLETO_INTERAKTYWNIE=""), "")
        self.assertIsNone(self.config("theme"))
        self.assertEqual(self.ask(self.HERDR, "1\n", KONZOLETO_INTERAKTYWNIE=""), "CONTINUES\n")

    def test_herdr(self):
        self.assertIn("CHOSEN lokalnie consent=1", self.ask(self.HERDR, "\n"))
        self.assertIn("CHOSEN ssh", self.ask(self.HERDR, "2\n"))
        self.assertNotIn("CHOSEN", self.ask(self.HERDR, "3\n"))
        self.assertIn("CHOSEN lokalnie", self.ask(self.HERDR, "", KONZOLETO_INTERAKTYWNIE="", KONZOLETO_HERDR="1"))
        self.assertNotIn("CHOSEN", self.ask(self.HERDR, "1\n", KONZOLETO_HERDR="0"))

    def test_herdr_failure_does_not_stop_the_installation(self):
        out = self.ask(self.HERDR, "1\n", FAIL="1")
        self.assertIn("install.sh tryb", out)
        self.assertIn("CONTINUES", out)

    def test_a_saved_mode_is_kept(self):
        os.makedirs(os.path.join(self.d.home, ".config", "konzoleto"))
        with open(os.path.join(self.d.home, ".config", "konzoleto", "tryb"), "w") as f:
            f.write("ssh\n")
        self.assertEqual(self.ask(self.HERDR, "1\n"), "CONTINUES\n")


if __name__ == "__main__":
    unittest.main()
