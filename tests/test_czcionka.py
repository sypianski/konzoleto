"""Czcionka FantasqueSansM Nerd Font Mono w instalatorze (TASK-21) i zdania „co przestaje działać bez demona” w doctor (TASK-20).

    python3 -B -m unittest discover -s tests -p 'test_czcionka.py' -v

Atrapy: curl (kopiuje paczkę testową zamiast pobierać), fc-list (widzi czcionkę dopiero, gdy pliki leżą w ~/.local/share/fonts/
konzoleto), fc-cache (zapisuje wywołanie). sha256sum, tar i xz są prawdziwe. HOME to katalog tymczasowy; sieć nie jest używana."""
import hashlib
import io
import os
import shutil
import subprocess
import tarfile
import tempfile
import unittest

import test_konzoleto as tk   # moduł, nie klasy: import klas wpuściłby ich testy do tego pliku drugi raz

ROOT = tk.ROOT
PRZYPIETA = os.path.join(ROOT, "konsole-deck", "CZCIONKA_PRZYPIETA")
FONT = "FantasqueSansM Nerd Font Mono"
PLIKI = ["FantasqueSansMNerdFontMono-Regular.ttf", "FantasqueSansMNerdFontMono-Bold.ttf",
         "FantasqueSansMNerdFontMono-Italic.ttf", "FantasqueSansMNerdFontMono-BoldItalic.ttf"]
DOKUMENTY = ["OFL.txt", "README.md"]
ZBEDNE = ["FantasqueSansMNerdFont-Regular.ttf", "FantasqueSansMNerdFontPropo-Regular.ttf"]   # są w prawdziwej paczce, nie wgrywamy


def _paczka(sciezka):
    """tar.xz jak prawdziwa paczka Nerd Fonts: wszystkie warianty + OFL.txt + README.md (zawartość to atrapa)."""
    with tarfile.open(sciezka, "w:xz") as t:
        for n in PLIKI + ZBEDNE + DOKUMENTY:
            dane = f"atrapa {n}\n".encode()
            i = tarfile.TarInfo(n)
            i.size = len(dane)
            t.addfile(i, io.BytesIO(dane))
    with open(sciezka, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _pin_zapisz(plik, suma, pliki=None):
    """Plik wersji w formacie konsole-deck/CZCIONKA_PRZYPIETA, ale z adresem, którego nikt nie otworzy (curl to atrapa)."""
    with open(plik, "w") as f:
        f.write(f"WERSJA=9.9.9\nURL=https://example.invalid/nf/v{{WERSJA}}/Paczka.tar.xz\nSHA256={suma}\n"
                f"PLIKI={','.join(pliki or PLIKI)}\nDOKUMENTY={','.join(DOKUMENTY)}\n")


class PlikPrzypiety(unittest.TestCase):
    def dane(self):
        d = {}
        with open(PRZYPIETA, encoding="utf-8") as f:
            for l in f:
                if "=" in l and not l.startswith("#"):
                    k, v = l.rstrip("\n").split("=", 1)
                    d[k] = v
        return d

    def test_wpisy_kompletne_i_suma_wyglada_na_sume(self):
        d = self.dane()
        for k in ("WERSJA", "URL", "SHA256", "PLIKI", "DOKUMENTY"):
            self.assertTrue(d.get(k), k)
        self.assertRegex(d["SHA256"], r"^[0-9a-f]{64}$")
        self.assertTrue(d["URL"].startswith("https://github.com/ryanoasis/nerd-fonts/releases/download/"), d["URL"])
        self.assertIn("{WERSJA}", d["URL"])
        self.assertEqual(d["PLIKI"].split(","), PLIKI)
        self.assertIn("OFL.txt", d["DOKUMENTY"].split(","))   # licencja idzie obok czcionek

    def test_profil_konsole_uzywa_tej_samej_rodziny(self):
        with open(os.path.join(ROOT, "konsole-deck", "Deck.profile"), encoding="utf-8") as f:
            font = [l for l in f if l.startswith("Font=")][0]
        self.assertTrue(font.startswith(f"Font={FONT},"), font)
        r = subprocess.run(["bash", "-c", f'. "{ROOT}/wspolne/czcionka.sh"; printf %s "$CZC_FONT"'], capture_output=True, text=True)
        self.assertEqual(r.stdout, FONT)

    def test_repo_nie_zawiera_czcionek(self):
        for kat, _, pliki in os.walk(ROOT):
            if ".git" in kat.split(os.sep):
                continue
            for n in pliki:
                self.assertFalse(n.lower().endswith((".ttf", ".otf", ".tar.xz")), os.path.join(kat, n))


class CzcionkaInstalator(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.d = tk.Deck(self.tmp)
        self.kat = os.path.join(self.d.home, ".local", "share", "fonts", "konzoleto")
        self.stan = os.path.join(self.d.home, ".local", "state", "steamdeck", "czcionka")
        self.suma = _paczka(os.path.join(self.d.atrapy, "paczka.tar.xz"))
        self.pin = os.path.join(self.tmp, "CZCIONKA_PRZYPIETA")
        self.pin_zapisz(self.suma)
        self.d.atrapa("fc-list", f'if ls "$HOME/.local/share/fonts/konzoleto/"*Regular.ttf >/dev/null 2>&1; then echo "{FONT}"; '
                                 'else echo "DejaVu Sans"; fi')
        self.d.atrapa("fc-cache", 'echo "fc-cache $*" >> "$ATRAPY_LOG"')
        self.d.atrapa("curl", 'echo "curl $*" >> "$ATRAPY_LOG"\n[ -f "$ATRAPY/curl-blad" ] && exit 22\n'
                              'while [ $# -gt 0 ]; do [ "$1" = -o ] && out=$2; shift; done\ncp "$ATRAPY/paczka.tar.xz" "$out"')

    def tearDown(self):
        self._tmp.cleanup()

    def pin_zapisz(self, suma, plik=None):
        _pin_zapisz(self.pin, suma, plik)

    def czc(self, *args, wejscie=None, **extra):
        extra.setdefault("KONZOLETO_CZCIONKA_PRZYPIETA", self.pin)
        return subprocess.run(["bash", os.path.join(ROOT, "install.sh"), "czcionka", *args], env=self.d.env(**extra),
                              capture_output=True, text=True, timeout=60, input=wejscie, stdin=None if wejscie is not None else subprocess.DEVNULL)

    def jest(self, n):
        return os.path.exists(os.path.join(self.kat, n))

    def curl_razy(self):
        return self.d.wywolania().count("curl ")

    def test_bez_zgody_nic_nie_pobiera_i_podaje_komende(self):
        r = self.czc()
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.curl_razy(), 0)
        self.assertFalse(os.path.exists(self.kat))
        self.assertIn("Bez zgody nic nie pobieram", r.stdout)
        self.assertIn("bash " + ROOT + "/install.sh czcionka", r.stderr)     # komenda do ręcznego uruchomienia
        self.assertIn("UWAGA", r.stderr)
        self.assertIn("SIL Open Font License 1.1", r.stdout)                  # licencja pokazana przed pytaniem
        self.assertIn(self.suma, r.stdout)

    def test_jawna_odmowa_zmienna(self):
        r = self.czc(KONZOLETO_CZCIONKA="0", KONZOLETO_INTERAKTYWNIE="1", wejscie="y\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.curl_razy(), 0)

    def test_pytanie_w_terminalu_tak_i_nie(self):
        r = self.czc(KONZOLETO_INTERAKTYWNIE="1", wejscie="n\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.curl_razy(), 0)
        r = self.czc(KONZOLETO_INTERAKTYWNIE="1", wejscie="y\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.jest(PLIKI[0]))

    def test_zla_suma_odmawia_przed_rozpakowaniem(self):
        self.pin_zapisz("0" * 64)
        r = self.czc(KONZOLETO_CZCIONKA="1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("suma SHA256 pobranego pliku się nie zgadza", r.stderr)
        self.assertIn("0" * 64, r.stderr)
        self.assertEqual(self.curl_razy(), 1)
        self.assertFalse(os.path.exists(self.kat), "nic nie może być wgrane ani rozpakowane po złej sumie")
        self.assertFalse(os.path.exists(self.stan))
        self.assertNotIn("Suma SHA256 się zgadza", r.stdout)

    def test_brak_sumy_w_pliku_nie_pobiera(self):
        for suma in ("DO_UZUPELNIENIA", ""):
            self.pin_zapisz(suma)
            r = self.czc(KONZOLETO_CZCIONKA="1")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("brak zweryfikowanej sumy SHA256", r.stderr)
        self.assertEqual(self.curl_razy(), 0)

    def test_nazwa_pliku_ze_sciezka_jest_odrzucona(self):
        self.pin_zapisz(self.suma, plik=["../zly.ttf"])
        r = self.czc(KONZOLETO_CZCIONKA="1")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.curl_razy(), 0)
        self.assertFalse(os.path.exists(os.path.join(self.d.home, ".local", "share", "fonts", "zly.ttf")))

    def test_blad_pobrania_nic_nie_wgrywa(self):
        open(os.path.join(self.d.atrapy, "curl-blad"), "w").close()
        r = self.czc(KONZOLETO_CZCIONKA="1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("pobieranie się nie udało", r.stderr)
        self.assertFalse(os.path.exists(self.kat))

    def test_sukces_wgrywa_tylko_wybrane_pliki_i_licencje(self):
        r = self.czc(KONZOLETO_CZCIONKA="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for n in PLIKI + DOKUMENTY:
            self.assertTrue(self.jest(n), n)
        for n in ZBEDNE:
            self.assertFalse(self.jest(n), f"{n}: poza wybranymi plikami Mono")
        self.assertEqual(sorted(os.listdir(self.kat)), sorted(PLIKI + DOKUMENTY))
        self.assertIn("Suma SHA256 się zgadza", r.stdout)
        self.assertIn("Wgrano czcionkę", r.stdout)
        wyw = self.d.wywolania()
        self.assertIn("--proto =https", wyw)                       # tylko https
        self.assertIn("https://example.invalid/nf/v9.9.9/Paczka.tar.xz", wyw)   # {WERSJA} podstawiona
        self.assertIn("fc-cache -f", wyw)
        with open(os.path.join(self.stan, "pliki")) as f:           # stan z kopia.sh: uninstall wie, co wgraliśmy
            wgrane = f.read().split()
        self.assertEqual(sorted(os.path.basename(p) for p in wgrane), sorted(PLIKI + DOKUMENTY))
        # drugie uruchomienie: czcionka jest, nie pobiera ponownie
        r = self.czc(KONZOLETO_CZCIONKA="1")
        self.assertEqual(r.returncode, 0)
        self.assertIn("już wgrana przez konzoleto", r.stdout)
        self.assertEqual(self.curl_razy(), 1)

    def test_czcionka_systemowa_to_nic_do_roboty(self):
        self.d.atrapa("fc-list", f'echo "{FONT}"')
        r = self.czc(KONZOLETO_CZCIONKA="1")
        self.assertEqual(r.returncode, 0)
        self.assertIn("już jest w systemie", r.stdout)
        self.assertEqual(self.curl_razy(), 0)
        self.assertFalse(os.path.exists(self.kat))

    def test_nie_nadpisuje_cudzych_plikow_i_uninstall_zostawia_je(self):
        os.makedirs(self.kat)
        cudzy = os.path.join(self.kat, PLIKI[1])
        with open(cudzy, "w") as f:
            f.write("cudzy plik\n")
        r = self.czc(KONZOLETO_CZCIONKA="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("pomijam", r.stdout)
        with open(cudzy) as f:
            self.assertEqual(f.read(), "cudzy plik\n")
        self.assertTrue(self.jest(PLIKI[0]))
        self.assertFalse(os.path.exists(os.path.join(self.stan, "kopia")), "cudzy plik nie jest ani kopiowany, ani nadpisywany")
        u = self.czc("--uninstall")
        self.assertEqual(u.returncode, 0, u.stdout + u.stderr)
        self.assertEqual(os.listdir(self.kat), [PLIKI[1]], "uninstall usuwa tylko to, co wgrał instalator")
        with open(cudzy) as f:
            self.assertEqual(f.read(), "cudzy plik\n")
        self.assertFalse(os.path.exists(self.stan))

    def test_uninstall_usuwa_pliki_i_pusty_katalog_a_obce_zostawia(self):
        self.czc(KONZOLETO_CZCIONKA="1")
        self.assertTrue(self.jest("OFL.txt"))
        u = self.czc("--uninstall")
        self.assertEqual(u.returncode, 0)
        self.assertIn("Czcionka usunięta", u.stdout)
        self.assertFalse(os.path.exists(self.kat), "pusty katalog znika")
        self.assertFalse(os.path.exists(self.stan))
        # drugi raz: nie ma czego usuwać
        self.assertIn("nie mam czego usuwać", self.czc("--uninstall").stdout)
        # obcy plik w katalogu przeżywa
        self.czc(KONZOLETO_CZCIONKA="1")
        with open(os.path.join(self.kat, "obcy.ttf"), "w") as f:
            f.write("x")
        self.czc("--uninstall")
        self.assertEqual(os.listdir(self.kat), ["obcy.ttf"])

    def test_komunikaty_po_angielsku(self):
        r = self.czc(KONZOLETO_LANG="en")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("No consent, so I download nothing.", r.stdout)
        self.assertIn("SIL Open Font License 1.1", r.stdout)
        self.assertIn("WARNING", r.stderr)
        self.assertNotIn("Bez zgody", r.stdout + r.stderr)
        r = self.czc(KONZOLETO_LANG="en", KONZOLETO_CZCIONKA="1")
        self.assertIn("Installed the font", r.stdout)
        self.assertIn("already installed by konzoleto", self.czc(KONZOLETO_LANG="en").stdout)
        self.assertIn("Font removed", self.czc("--uninstall", KONZOLETO_LANG="en").stdout)

    def test_nieznana_opcja(self):
        r = self.czc("--zly")
        self.assertEqual(r.returncode, 2)
        self.assertIn("nieznana opcja: --zly", r.stderr)

    def test_install_czcionka_w_pomocy_obu_jezykow(self):
        for lang, opis in (("pl", "licencja SIL OFL"), ("en", "SIL OFL licence")):
            r = subprocess.run(["bash", os.path.join(ROOT, "install.sh"), "help"], env=self.d.env(KONZOLETO_LANG=lang),
                               capture_output=True, text=True)
            self.assertIn("bash install.sh czcionka [--uninstall]", r.stdout)
            self.assertIn(opis, r.stdout)


class CzcionkaWInstalatorzeDecka(unittest.TestCase):
    """konsole-deck/install.sh: krok „czcionka” nie przerywa instalacji, a uninstall.sh zdejmuje wgraną czcionkę."""
    setUp = tk.InstalatorKonsoleDeck.setUp
    tearDown = tk.InstalatorKonsoleDeck.tearDown
    inst = tk.InstalatorKonsoleDeck.inst
    zainstalowane = tk.InstalatorKonsoleDeck.zainstalowane

    def przygotuj(self):
        pin = os.path.join(self.tmp, "CZCIONKA_PRZYPIETA")
        _pin_zapisz(pin, _paczka(os.path.join(self.d.atrapy, "paczka.tar.xz")))
        self.d.atrapa("fc-list", f'if ls "$HOME/.local/share/fonts/konzoleto/"*Regular.ttf >/dev/null 2>&1; then echo "{FONT}"; '
                                 'else echo "DejaVu Sans"; fi')
        self.d.atrapa("fc-cache", ":")
        self.d.atrapa("curl", 'echo "curl $*" >> "$ATRAPY_LOG"\nwhile [ $# -gt 0 ]; do [ "$1" = -o ] && out=$2; shift; done\n'
                              'cp "$ATRAPY/paczka.tar.xz" "$out"')
        return pin

    def test_bez_zgody_instalacja_trwa_z_ostrzezeniem(self):
        pin = self.przygotuj()
        r = self.inst(KONZOLETO_CZCIONKA_PRZYPIETA=pin)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.d.wywolania().count("curl "), 0)
        self.assertIn("Bez czcionki " + FONT, r.stderr)
        self.assertIn("Czcionki nie ma", r.stdout)
        self.assertIn("install.sh czcionka", r.stdout)
        self.assertTrue(self.zainstalowane(".local", "share", "konsole", "Deck.profile"), "reszta instalacji działa")

    def test_za_zgoda_instalator_wgrywa_a_uninstall_zdejmuje(self):
        pin = self.przygotuj()
        r = self.inst(KONZOLETO_CZCIONKA_PRZYPIETA=pin, KONZOLETO_CZCIONKA="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.zainstalowane(".local", "share", "fonts", "konzoleto", PLIKI[0]))
        self.assertTrue(self.zainstalowane(".local", "share", "fonts", "konzoleto", "OFL.txt"))
        self.assertNotIn("Czcionki nie ma", r.stdout)
        u = subprocess.run(["bash", os.path.join(ROOT, "konsole-deck", "uninstall.sh")], env=self.d.env(), capture_output=True,
                           text=True, timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(u.returncode, 0, u.stdout + u.stderr)
        self.assertFalse(self.zainstalowane(".local", "share", "fonts", "konzoleto"))

    def test_czcionka_w_systemie_nie_pyta_i_nie_pobiera(self):
        pin = self.przygotuj()
        self.d.atrapa("fc-list", f'echo "{FONT}"')
        r = self.inst(KONZOLETO_CZCIONKA_PRZYPIETA=pin)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.d.wywolania().count("curl "), 0)
        self.assertNotIn("Czcionki nie ma", r.stdout)


class DoctorCzcionkaIDemony(unittest.TestCase):
    """doctor: czcionka „wgrana przez konzoleto” / „systemowa” / „brak” i zdania „co przestaje działać bez demona”."""
    UZYTKOWNIK, HOST, IP, MAC, NARZEDZIA = tk.Doctor.UZYTKOWNIK, tk.Doctor.HOST, tk.Doctor.IP, tk.Doctor.MAC, tk.Doctor.NARZEDZIA
    setUp = tk.Doctor.setUp
    tearDown = tk.Doctor.tearDown
    zapisz = staticmethod(tk.Doctor.__dict__["zapisz"])
    atrapa = tk.Doctor.atrapa
    usluga = tk.Doctor.usluga
    env = tk.Doctor.env
    doctor = tk.Doctor.doctor

    def test_czcionka_systemowa(self):
        r = self.doctor()
        self.assertIn(f"[OK] czcionka: {FONT} jest zainstalowana (systemowa albo użytkownika, nie z konzoleto)", r.stdout)

    def test_czcionka_wgrana_przez_konzoleto(self):
        self.zapisz(os.path.join(self.home, ".local/state/steamdeck/czcionka/pliki"),
                    os.path.join(self.home, ".local/share/fonts/konzoleto", PLIKI[0]) + "\n")
        r = self.doctor()
        self.assertIn(f"[OK] czcionka: {FONT} jest zainstalowana (wgrana przez konzoleto)", r.stdout)
        self.assertIn(f"[OK] font: {FONT} is installed (installed by konzoleto)", self.doctor(KONZOLETO_LANG="en").stdout)

    def test_brak_czcionki_podaje_komende_i_licencje(self):
        self.atrapa("fc-list", "echo Dejavu")
        r = self.doctor()
        self.assertIn(f"[UWAGA] czcionka: brak czcionki {FONT}", r.stdout)
        self.assertIn(f"bash {ROOT}/install.sh czcionka", r.stdout)
        self.assertIn("SIL OFL", r.stdout)
        en = self.doctor(KONZOLETO_LANG="en").stdout
        self.assertIn(f"[WARNING] font: font {FONT} is missing", en)
        self.assertIn("SHA256 checked before unpacking", en)

    def test_linie_demonow_mowia_co_przestaje_dzialac(self):
        r = self.doctor()
        self.assertIn("usługa salto: działa (enabled) — bez niego L4/R4 nie przełączą aplikacji", r.stdout)
        self.assertIn("usługa rado: działa (enabled) — bez niego R2 + lewa gałka ↑/↓ nie przewija", r.stdout)
        self.assertIn("usługa frapo: działa (enabled) — bez niego stuknięcie ≡ nie otworzy klawiatury ekranowej", r.stdout)
        en = self.doctor(KONZOLETO_LANG="en").stdout
        self.assertIn("without it L4/R4 will not switch apps", en)
        self.assertNotIn("bez niego", en)

    def test_brak_demona_pada_mowi_co_nie_dziala_i_jak_go_zainstalowac(self):
        # salto and rado come from this repo (daemons/) but are installed separately: a missing one is a warning, not an error
        self.usluga("salto", None, None)
        r = self.doctor()
        self.assertIn("[UWAGA] usługa salto: nie zainstalowana — bez niego L4/R4 nie przełączą aplikacji", r.stdout)
        self.assertIn("bash install.sh salto (albo pozycja „Salto” w Butiko)", r.stdout)
        self.assertEqual(r.returncode, 0)
        en = self.doctor(KONZOLETO_LANG="en").stdout
        self.assertIn("service salto: not installed — without it L4/R4 will not switch apps", en)
        self.assertIn('bash install.sh salto (or the "Salto" entry in Butiko)', en)

    def test_inny_demon_z_listy_dostaje_zdanie_ogolne(self):
        self.usluga("yuntilo", None, None)
        r = self.doctor(KONZOLETO_DEMONY_ZEW="yuntilo")
        self.assertIn("[nie dotyczy] usługa yuntilo: nie zainstalowana (demon spoza tego repo) — bez niego odpowiednie przyciski pada nie działają",
                      r.stdout)


if __name__ == "__main__":
    unittest.main()
