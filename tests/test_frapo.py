"""Testy czystej logiki frapo (stuknięcia View i ≡ bez przecieku w akordzie), bez Decka."""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("frapo", ROOT / "konsole-deck" / "frapo" / "frapo.py")
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)


def report(*names):
    r = bytearray(64)
    r[0:3] = f.DECK_REPORT
    for n in names:
        b, bit = f.BUTTONS[n]
        r[b] |= 1 << bit
    return bytes(r)


class Stuknięcia(unittest.TestCase):
    def test_raport_innego_typu_jest_pomijany(self):
        self.assertIsNone(f.buttons_down(b"\x00" * 64))

    def test_odczyt_przyciskow_z_raportu(self):
        self.assertEqual(f.buttons_down(report("view", "menu")), {"view", "menu"})
        self.assertEqual(f.buttons_down(report("menu")), {"menu"})
        self.assertEqual(f.buttons_down(report()), set())

    def test_samotne_stuknięcie_menu_daje_akcję(self):
        t = f.Taps()
        pressed, taps = t.update({"menu"}, 10.0)
        self.assertEqual((pressed, taps), (["menu"], []))
        t.set_ctx("menu", ("konsole", False))
        self.assertEqual(t.update(set(), 10.1)[1], [("menu", ("konsole", False))])

    def test_akord_nic_nie_wysyła_w_zadnej_kolejności(self):
        for first, second in (("view", "menu"), ("menu", "view")):
            t = f.Taps()
            t.update({first}, 10.0)
            t.set_ctx(first, ("konsole", False))
            t.update({first, second}, 10.05)
            self.assertEqual(t.update({second}, 10.2)[1], [], first)   # puszczenie pierwszego
            self.assertEqual(t.update(set(), 10.25)[1], [], first)     # puszczenie drugiego

    def test_po_akordzie_kolejne_stuknięcie_znowu_działa(self):
        t = f.Taps()
        t.update({"view", "menu"}, 10.0)
        t.update(set(), 10.2)
        t.update({"view"}, 11.0)
        t.set_ctx("view", ("konsole", False))
        self.assertEqual(t.update(set(), 11.1)[1], [("view", ("konsole", False))])

    def test_przytrzymanie_dłuższe_niż_LONG_S_to_nie_stuknięcie(self):
        t = f.Taps()
        t.update({"menu"}, 10.0)
        self.assertEqual(t.update(set(), 10.0 + f.LONG_S + 0.01)[1], [])

    def test_ctx_nieznanego_przycisku_jest_ignorowany(self):
        f.Taps().set_ctx("menu", ("konsole", False))     # bez wyjątku


class Decyzja(unittest.TestCase):
    def test_konsole(self):
        self.assertIsNone(f.decide("view", ("konsole", False)))   # stuknięcie View dyktuje sam Diktilo (diktilo TASK-93)
        self.assertEqual(f.decide("menu", ("konsole", False)), f.KEYBOARD)

    def test_klawiatura_już_otwarta_wyłącza_tylko_klawiaturę(self):
        self.assertIsNone(f.decide("menu", ("konsole", True)))
        self.assertIsNone(f.decide("view", ("konsole", True)))

    def test_inne_aplikacje_i_brak_kontekstu(self):
        self.assertIsNone(f.decide("menu", ("vivaldi", False)))
        self.assertIsNone(f.decide("menu", (None, False)))
        self.assertIsNone(f.decide("menu", None))


class Dyktowanie(unittest.TestCase):
    """Zlecenie dla Diktilo idzie przez kolejkę ctl (FIFO) linią „toggle”."""

    def test_toggle_trafia_do_kolejki(self):
        import os
        import tempfile
        d = tempfile.mkdtemp()
        ctl = os.path.join(d, "ctl")
        os.mkfifo(ctl)
        czytelnik = os.open(ctl, os.O_RDONLY | os.O_NONBLOCK)
        stara, f.DIKTILO_CTL = f.DIKTILO_CTL, ctl
        try:
            f.toggle_dictation()
            self.assertEqual(os.read(czytelnik, 64), b"toggle\n")
        finally:
            f.DIKTILO_CTL = stara
            os.close(czytelnik)

    def test_brak_czytelnika_nie_blokuje_i_nie_rzuca(self):
        import os
        import tempfile
        d = tempfile.mkdtemp()
        ctl = os.path.join(d, "ctl")
        os.mkfifo(ctl)
        stara, f.DIKTILO_CTL = f.DIKTILO_CTL, ctl
        try:
            f.toggle_dictation()          # ENXIO: nikt nie czyta
            f.DIKTILO_CTL = os.path.join(d, "brak")
            f.toggle_dictation()          # brak pliku
        finally:
            f.DIKTILO_CTL = stara


class Znacznik(unittest.TestCase):
    """uklad.sh zapisuje znacznik frapo-aktywny tylko wtedy, gdy zastosowany układ Decka nie ma stuknięć View i ≡."""

    def test_znacznik_zalezy_od_ukladu(self):
        import os
        import shutil
        import subprocess
        import tempfile
        steam = ROOT / "konsole-deck" / "steam-input"
        home = pathlib.Path(tempfile.mkdtemp())
        docel = home / ".config" / "konsole-deck" / "steam-input"
        docel.mkdir(parents=True)
        for n in list(steam.glob("controller_*_konsole.vdf")) + [steam / x for x in
                ("apply_neptune.py", "apply-on-deck.sh", "skrot_herdr.py", "skrot_konsole.py")] + [ROOT / "wspolne" / "vdf.py"]:
            shutil.copy(n, docel / n.name)
        env = {**os.environ, "HOME": str(home), "XDG_STATE_HOME": str(home / "state")}
        znacznik = home / "state" / "steamdeck" / "konsole-deck-uklad" / "frapo-aktywny"

        def zapisz():
            r = subprocess.run(["bash", str(steam / "uklad.sh"), "zapisz"], env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

        zapisz()
        self.assertTrue(znacznik.exists(), "układ z repo nie ma stuknięć: demon ma działać")
        neptune = docel / "controller_neptune_konsole.vdf"
        neptune.write_text(neptune.read_text(encoding="utf-8") + '\n"binding" "controller_action SHOW_KEYBOARD"\n', encoding="utf-8")
        zapisz()
        self.assertFalse(znacznik.exists(), "stary układ ze stuknięciem: demon nie może dublować")
        shutil.rmtree(home)


if __name__ == "__main__":
    unittest.main()
