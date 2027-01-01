"""Testy regresji konzoleto — bez zależności, bez Decka i bez herdr.

    python3 -m unittest discover -s tests -v

1. Układy Steam Input: generatory dają bajt w bajt te same pliki .vdf, które leżą w repo (wykrywa rozjazd generatora
   i wgranego szablonu, a także zepsute względne ścieżki ../../wspolne po przeniesieniu katalogów).
2. Ścieżki danych herdr: HERDR_MENU_LIST → ~/.config/konzoleto → <repo>/private → domyślne w herdr/ (bash i Python muszą się zgadzać).
3. Składnia skryptów (bash -n, py_compile), żeby literówka nie wyszła dopiero na Decku albo w popupie herdr.
4. Układ pada na Decku (uklad.sh): stosowany tylko po zmianie, restart Steama tylko w bezpiecznej chwili, bez proba/.
5. Butiko: wpisy apps.d z repo, znaczniki <id>.commit, przepis z przekierowania ze steamdeck (HOME w katalogu tymczasowym,
   systemctl/xprop/pgrep/kwriteconfig6 podmienione atrapami — nic nie dotyka prawdziwego Steama ani sesji).
6. Ściągawka pada (herdr/sciagawka.tsv, popup herdr-sciagawka): pokrywa każde wiązanie gen_deck.py tymi samymi klawiszami,
   mieści się na Decku i zamyka drugim F1 (przytrzymanie ≡), ale nie autopowtarzaniem.
7. Klawisz „Wklej” klawiatury ekranowej (osk_qmark w apply_neptune.py): łatka pasuje do obu znanych buildów Steama
   (sp.js do 5 XI 2026 i chunk~*.js od 19 XI 2026), zachowuje rozmiar, jest idempotentna i trafia w plik z kodem klawiatury.
"""
import os
import py_compile
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest

# popupy herdr wybierają język jak instalatory (KONZOLETO_LANG → ~/.config/konzoleto/lang → LANG): testy mają polskie asercje,
# więc nie zależą od LANG maszyny (testy języka ustawiają własne środowisko)
os.environ["KONZOLETO_LANG"] = "pl"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEAM_INPUT = os.path.join(ROOT, "konsole-deck", "steam-input")
HERDR = os.path.join(ROOT, "herdr")

# The author's overlay (<repo>/private) exists only in the private clone, never in the public release. The whole suite runs on
# the neutral defaults from herdr/ (NO_OVERLAY switches the overlay level off for every child process that inherits the
# environment; tests that build their own environment pass it themselves), so the result is the same in both trees. Checks of
# the overlay's own content are separate tests, skipped when the overlay is absent.
PRIVATE = os.path.join(ROOT, "private")
HAS_PRIVATE = os.path.isdir(PRIVATE)
NO_OVERLAY = os.path.join(ROOT, "tests", "no-such-overlay")
os.environ["KONZOLETO_PRIVATE_DIR"] = NO_OVERLAY
needs_private = unittest.skipUnless(HAS_PRIVATE, "no private/ overlay in this tree (public release)")
# Butiko installs from a git clone and marks the commit it applied; an unpacked tree without history has nothing to mark
needs_git_clone = unittest.skipUnless(os.path.exists(os.path.join(ROOT, ".git")), "not a git clone")


def _data_file(name, overlay=None):
    """Path of a data file as the lookup would pick it without ~/.config: the overlay's file when it has one, else the default."""
    if overlay and os.path.isfile(os.path.join(overlay, name)):
        return os.path.join(overlay, name)
    return os.path.join(HERDR, name)


def _wheel_sets(menu):
    """Names of the wheel sets (tab „koło”) in a menu list."""
    with open(menu, encoding="utf-8") as f:
        return {p[1] for p in (ln.split("\t") for ln in f) if p[0] == "koło" and len(p) > 2}


# (menu list, shortcuts table) pairs shipped as neutral defaults: Polish and English
DEFAULT_LISTS = [(os.path.join(HERDR, "menu.tsv"), os.path.join(HERDR, "skroty.tsv")),
                 (os.path.join(HERDR, "menu.en.tsv"), os.path.join(HERDR, "skroty.en.tsv"))]


def _skrypty(katalog):
    return [os.path.join(katalog, n) for n in sorted(os.listdir(katalog)) if os.path.isfile(os.path.join(katalog, n))]


class UkladyPada(unittest.TestCase):
    def test_generatory_odtwarzaja_vdf_z_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            # kopia z zachowaniem względnych ścieżek: konsole-deck/steam-input i wspolne obok siebie
            shutil.copytree(STEAM_INPUT, os.path.join(tmp, "konsole-deck", "steam-input"),
                            ignore=shutil.ignore_patterns("__pycache__", "proba"))
            shutil.copytree(os.path.join(ROOT, "wspolne"), os.path.join(tmp, "wspolne"),
                            ignore=shutil.ignore_patterns("__pycache__"))
            si = os.path.join(tmp, "konsole-deck", "steam-input")
            for gen in ("gen.py", "gen_deck.py", "gen_generic.py"):    # kolejność ma znaczenie: gen_generic nadpisuje ps5
                r = subprocess.run([sys.executable, gen], cwd=si, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, f"{gen}: {r.stderr[-400:]}")
            vdfy = sorted(n for n in os.listdir(si) if n.startswith("controller_") and n.endswith("_konsole.vdf"))
            self.assertGreaterEqual(len(vdfy), 8)
            for n in vdfy:
                with open(os.path.join(si, n), "rb") as a, open(os.path.join(STEAM_INPUT, n), "rb") as b:
                    self.assertEqual(a.read(), b.read(), f"{n} w repo różni się od wyniku generatora")


class SciezkiDanych(unittest.TestCase):
    """Lookup order of the data files: variable → ~/.config/konzoleto → <repo>/private → default in herdr/ (by language for
    menu.tsv and skroty.tsv). Bash (lib/sciezki.sh) and Python (lib/konzoleto_sciezki.py) must give the same path."""
    NAMES = ("menu.tsv", "skroty.tsv", "kimi-mapa.tsv", "menu-ikony.tsv", "profile-urzadzen.tsv", "project-categories.tsv", "agents.tsv",
             "sciagawka.tsv", "urzadzenia.tsv")

    def _env(self, home, env_extra=None):
        env = {"PATH": os.environ["PATH"], "HOME": home, "KONZOLETO_LANG": "pl", "KONZOLETO_PRIVATE_DIR": NO_OVERLAY}
        env.update(env_extra or {})
        return {k: v for k, v in env.items() if v is not None}

    def _bash(self, home, env_extra=None, wywolanie="konzoleto_menu_list"):
        out = subprocess.run(["bash", "-c", f". {HERDR}/lib/sciezki.sh; {wywolanie}"],
                             env=self._env(home, env_extra), capture_output=True, text=True, check=True)
        return out.stdout.strip()

    def _py(self, home, env_extra=None, wywolanie="k.menu_list()"):
        code = f"import sys; sys.path.insert(0, {HERDR + '/lib'!r}); import konzoleto_sciezki as k; print({wywolanie})"
        out = subprocess.run([sys.executable, "-B", "-c", code], env=self._env(home, env_extra), capture_output=True, text=True,
                             check=True)
        return out.stdout.strip()

    def _oba(self, home, nazwa, env_extra=None, zmienna=None):
        """Path of `nazwa` from bash and from Python (asserted equal)."""
        b = self._bash(home, env_extra, f"konzoleto_plik {nazwa} {zmienna or ''}")
        p = self._py(home, env_extra, f"k.plik({nazwa!r}, {zmienna!r})")
        self.assertEqual(b, p, f"bash and Python disagree for {nazwa} ({env_extra})")
        return b

    def test_domyslnie_lista_z_repo(self):
        with tempfile.TemporaryDirectory() as home:
            oczekiwane = os.path.join(HERDR, "menu.tsv")
            self.assertEqual(self._bash(home), oczekiwane)
            self.assertEqual(self._py(home), oczekiwane)

    def test_wlasna_lista_wygrywa_z_repo(self):
        with tempfile.TemporaryDirectory() as home:
            wlasna = os.path.join(home, ".config", "konzoleto", "menu.tsv")
            os.makedirs(os.path.dirname(wlasna))
            open(wlasna, "w").close()
            self.assertEqual(self._bash(home), wlasna)
            self.assertEqual(self._py(home), wlasna)

    def test_zmienna_wygrywa_ze_wszystkim(self):
        with tempfile.TemporaryDirectory() as home:
            wlasna = os.path.join(home, ".config", "konzoleto", "menu.tsv")
            os.makedirs(os.path.dirname(wlasna))
            open(wlasna, "w").close()
            wymuszona = os.path.join(home, "inna.tsv")
            self.assertEqual(self._bash(home, {"HERDR_MENU_LIST": wymuszona}), wymuszona)
            self.assertEqual(self._py(home, {"HERDR_MENU_LIST": wymuszona}), wymuszona)

    def test_four_levels_in_order(self):
        """Each level, when present, wins over all the lower ones; removing it uncovers the next one."""
        with tempfile.TemporaryDirectory() as tmp:
            home, overlay = os.path.join(tmp, "home"), os.path.join(tmp, "overlay")
            cfg = os.path.join(home, ".config", "konzoleto")
            os.makedirs(cfg)
            os.makedirs(overlay)
            forced = os.path.join(tmp, "forced.tsv")
            for nazwa, zmienna in (("menu.tsv", "HERDR_MENU_LIST"), ("skroty.tsv", "HERDR_SKROTY_TSV"),
                                   ("kimi-mapa.tsv", "HERDR_KIMI_MAPA"), ("profile-urzadzen.tsv", "HERDR_PROFILE_TSV")):
                with self.subTest(nazwa):
                    env = {"KONZOLETO_PRIVATE_DIR": overlay}
                    self.assertEqual(self._oba(home, nazwa, env, zmienna), os.path.join(HERDR, nazwa))            # 4. default
                    open(os.path.join(overlay, nazwa), "w").close()
                    self.assertEqual(self._oba(home, nazwa, env, zmienna), os.path.join(overlay, nazwa))          # 3. private
                    open(os.path.join(cfg, nazwa), "w").close()
                    self.assertEqual(self._oba(home, nazwa, env, zmienna), os.path.join(cfg, nazwa))              # 2. ~/.config
                    self.assertEqual(self._oba(home, nazwa, {**env, zmienna: forced}, zmienna), forced)           # 1. variable
                    os.remove(os.path.join(cfg, nazwa))
                    self.assertEqual(self._oba(home, nazwa, env, zmienna), os.path.join(overlay, nazwa))
                    os.remove(os.path.join(overlay, nazwa))
                    self.assertEqual(self._oba(home, nazwa, env, zmienna), os.path.join(HERDR, nazwa))

    def test_bash_and_python_agree_for_every_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, overlay = os.path.join(tmp, "home"), os.path.join(tmp, "overlay")
            cfg = os.path.join(home, ".config", "konzoleto")
            os.makedirs(cfg)
            os.makedirs(overlay)
            for i, nazwa in enumerate(self.NAMES):          # a different level for each file
                if i % 3 == 1:
                    open(os.path.join(overlay, nazwa), "w").close()
                if i % 3 == 2:
                    open(os.path.join(cfg, nazwa), "w").close()
            for lang in ("pl", "en"):
                for nazwa in self.NAMES:
                    self._oba(home, nazwa, {"KONZOLETO_PRIVATE_DIR": overlay, "KONZOLETO_LANG": lang})

    def test_default_by_language(self):
        """Without an own list the default follows the language: KONZOLETO_LANG, ~/.config/konzoleto/lang, LANG."""
        with tempfile.TemporaryDirectory() as home:
            for nazwa in ("menu.tsv", "skroty.tsv"):
                en = os.path.join(HERDR, nazwa[:-4] + ".en.tsv")
                self.assertTrue(os.path.isfile(en), en)
                self.assertEqual(self._oba(home, nazwa, {"KONZOLETO_LANG": "en"}), en)
                self.assertEqual(self._oba(home, nazwa, {"KONZOLETO_LANG": "pl"}), os.path.join(HERDR, nazwa))
                self.assertEqual(self._oba(home, nazwa, {"KONZOLETO_LANG": None, "LANG": "pl_PL.UTF-8"}), os.path.join(HERDR, nazwa))
                self.assertEqual(self._oba(home, nazwa, {"KONZOLETO_LANG": None, "LANG": "de_DE.UTF-8"}), en)
            for nazwa in ("kimi-mapa.tsv", "menu-ikony.tsv", "sciagawka.tsv"):      # not localized (sciagawka.en.tsv only
                self.assertEqual(self._oba(home, nazwa, {"KONZOLETO_LANG": "en"}), os.path.join(HERDR, nazwa))   # overlays descriptions)
            os.makedirs(os.path.join(home, ".config", "konzoleto"))
            with open(os.path.join(home, ".config", "konzoleto", "lang"), "w") as f:
                f.write("en\n")
            self.assertEqual(self._oba(home, "menu.tsv", {"KONZOLETO_LANG": None, "LANG": "pl_PL.UTF-8"}),
                             os.path.join(HERDR, "menu.en.tsv"))

    def test_own_list_is_never_swapped_for_a_translation(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, overlay = os.path.join(tmp, "home"), os.path.join(tmp, "overlay")
            os.makedirs(overlay)
            open(os.path.join(overlay, "menu.tsv"), "w").close()
            self.assertEqual(self._oba(home, "menu.tsv", {"KONZOLETO_PRIVATE_DIR": overlay, "KONZOLETO_LANG": "en"}),
                             os.path.join(overlay, "menu.tsv"))

    def test_default_overlay_directory_is_private_in_the_repo(self):
        """Without KONZOLETO_PRIVATE_DIR the overlay is <repo>/private: used when the clone has it, harmless when it does not."""
        with tempfile.TemporaryDirectory() as home:
            oczekiwane = _data_file("menu.tsv", PRIVATE if HAS_PRIVATE else None)
            self.assertEqual(self._oba(home, "menu.tsv", {"KONZOLETO_PRIVATE_DIR": None}, "HERDR_MENU_LIST"), oczekiwane)

    def test_icons_next_to_the_list_then_by_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, overlay = os.path.join(tmp, "home"), os.path.join(tmp, "overlay")
            os.makedirs(overlay)
            lista = os.path.join(tmp, "moja", "menu.tsv")
            os.makedirs(os.path.dirname(lista))
            open(lista, "w").close()
            env = {"KONZOLETO_PRIVATE_DIR": overlay}

            def ikony():
                return self._py(home, env, f"k.ikony_dla({lista!r})")

            self.assertEqual(ikony(), os.path.join(HERDR, "menu-ikony.tsv"))
            open(os.path.join(overlay, "menu-ikony.tsv"), "w").close()
            self.assertEqual(ikony(), os.path.join(overlay, "menu-ikony.tsv"))
            open(os.path.join(tmp, "moja", "menu-ikony.tsv"), "w").close()
            self.assertEqual(ikony(), os.path.join(tmp, "moja", "menu-ikony.tsv"))


class KimiMapa(unittest.TestCase):
    """Komendy pada w panelu z Kimi Code: herdr/kimi-mapa.tsv + konzoleto_kimi_tlumacz (lib/sciezki.sh, woła herdr-menu)."""

    def _tlumacz(self, akcja, env_extra=None):
        """(kod wyjścia, stdout) funkcji tłumaczącej, z HOME w katalogu tymczasowym (bez własnej tabeli usera) i bez nakładki"""
        with tempfile.TemporaryDirectory() as home:
            env = {"PATH": os.environ["PATH"], "HOME": home, "KONZOLETO_PRIVATE_DIR": NO_OVERLAY}
            env.update(env_extra or {})
            r = subprocess.run(["bash", "-c", f'. "{HERDR}/lib/sciezki.sh"; konzoleto_kimi_tlumacz "$1"', "x", akcja],
                               env=env, capture_output=True, text=True)
            return r.returncode, r.stdout.strip()

    def test_przepisuje_komendy_na_odpowiedniki(self):
        self.assertEqual(self._tlumacz("/rewind"), (0, "/undo"))
        self.assertEqual(self._tlumacz("/resume"), (0, "/sessions"))
        self.assertEqual(self._tlumacz("/model…"), (0, "/model…"))   # … zostaje: bez Entera

    def test_bez_odpowiednika_to_kod_1(self):
        self.assertEqual(self._tlumacz("/effort…"), (1, ""))                     # wiersz „-” w tabeli
        self.assertEqual(self._tlumacz("/impeccable:polish…"), (1, ""))          # polecenie wtyczki Claude Code
        self.assertEqual(self._tlumacz("/code-review:code-review"), (1, ""))

    def test_reszta_idzie_bez_zmian(self):
        for akcja in ("/clear…", "/exit", "/compact", "/usage", "/help", "/model opus"):
            self.assertEqual(self._tlumacz(akcja), (0, akcja))

    def test_wlasna_tabela_wygrywa(self):
        with tempfile.TemporaryDirectory() as home:
            wlasna = os.path.join(home, "mapa.tsv")
            with open(wlasna, "w", encoding="utf-8") as fh:
                fh.write("/rewind\t/fork\n")
            self.assertEqual(self._tlumacz("/rewind", {"HERDR_KIMI_MAPA": wlasna}), (0, "/fork"))

    def test_overlay_table_wins_over_default(self):
        with tempfile.TemporaryDirectory() as overlay:
            with open(os.path.join(overlay, "kimi-mapa.tsv"), "w", encoding="utf-8") as fh:
                fh.write("/rewind\t/fork\n/moje\t-\n")
            self.assertEqual(self._tlumacz("/rewind", {"KONZOLETO_PRIVATE_DIR": overlay}), (0, "/fork"))
            self.assertEqual(self._tlumacz("/moje", {"KONZOLETO_PRIVATE_DIR": overlay}), (1, ""))
            self.assertEqual(self._tlumacz("/resume", {"KONZOLETO_PRIVATE_DIR": overlay}), (0, "/resume"))   # tables do not merge

    def _klucze_mapy_w_menu(self, mapa, listy):
        """Mapa nie może przepisywać komend, których nie ma już w menu (rozjazd po zmianie menu.tsv)."""
        menu = ""
        for lista in listy:
            with open(lista, encoding="utf-8") as fh:
                menu += fh.read()
        with open(mapa, encoding="utf-8") as fh:
            for wiersz in fh:
                if wiersz.startswith("#") or not wiersz.strip():
                    continue
                klucz, _, cel = wiersz.rstrip("\n").partition("\t")
                self.assertTrue(cel, f"brak celu dla {klucz}")
                self.assertIn(klucz, menu, f"{klucz} jest w {mapa}, ale nie w menu")

    def test_klucze_mapy_istnieja_w_menu(self):
        for menu, skroty in DEFAULT_LISTS:
            self._klucze_mapy_w_menu(os.path.join(HERDR, "kimi-mapa.tsv"), [menu, skroty])

    @needs_private
    def test_private_map_keys_exist_in_private_menu(self):
        self._klucze_mapy_w_menu(_data_file("kimi-mapa.tsv", PRIVATE),
                                 [_data_file("menu.tsv", PRIVATE), _data_file("skroty.tsv", PRIVATE)])


class Skladnia(unittest.TestCase):
    def test_skrypty_herdr(self):
        for f in _skrypty(os.path.join(HERDR, "bin")):
            with open(f, "rb") as fh:
                shebang = fh.readline().decode("utf-8", "replace")
            if "python" in shebang:
                with tempfile.TemporaryDirectory() as tmp:
                    py_compile.compile(f, cfile=os.path.join(tmp, "x.pyc"), doraise=True)
            elif "bash" in shebang or shebang.startswith("#!/bin/sh"):
                r = subprocess.run(["bash", "-n", f], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, f"{f}: {r.stderr}")
            # fish (herdr-add-project, herdr-new-project): bez fisha na CI nie sprawdzamy

    def test_instalatory(self):
        for f in ("install.sh", "bootstrap.sh", "herdr/install.sh", "butiko/nakladka.sh", "butiko/wpisy.sh",
                  "konsole-deck/steam-input/uklad.sh", "konsole-deck/steam-input/apply-on-deck.sh",
                  "konsole-deck/install.sh", "konsole-deck/uninstall.sh", "menuo-deck/install.sh", "menuo-deck/uninstall.sh",
                  "wspolne/zaleznosci.sh", "wspolne/zgoda.sh", "wspolne/doctor.sh", "wspolne/kopia.sh", "wspolne/tryb.sh",
                  "wspolne/czcionka.sh", "wspolne/theme.sh", "wspolne/summary.sh", "menuo-deck/start.sh", "wspolne/daemon.sh",
                  "daemons/salto/install.sh", "daemons/salto/uninstall.sh", "daemons/rado/install.sh", "daemons/rado/uninstall.sh",
                  "wspolne/uninstaller.sh", "wspolne/uninstall_entry.sh", "wspolne/first_run.sh"):
            r = subprocess.run(["bash", "-n", os.path.join(ROOT, f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{f}: {r.stderr}")


# --- atrapy poleceń Decka: każda dopisuje swoje wywołanie do $ATRAPY_LOG, zachowanie sterują pliki w $ATRAPY ---
ATRAPY = {
    "systemctl": 'echo "systemctl $*" >> "$ATRAPY_LOG"',
    # tryb gry: plik stan-xprop zawiera wyjście; brak pliku = tryb pulpitu (właściwości gamescope nie ma)
    "xprop": 'if [ -f "$ATRAPY/stan-xprop" ]; then cat "$ATRAPY/stan-xprop"; else echo "GAMESCOPE_FOCUSABLE_APPS:  not found."; fi',
    "pgrep": 'case "$*" in *SteamLaunch*) [ -f "$ATRAPY/gra" ] ;; *steam*) echo 4242 ;; *) exit 1 ;; esac',
    "ps": 'echo "  ${STEAM_ETIMES:-600}"',
    "kwriteconfig6": ":", "kreadconfig6": "echo", "dbus-send": ":", "update-desktop-database": ":",
    "kbuildsycoca6": ":", "fc-list": 'echo "FantasqueSansM Nerd Font Mono"', "pkill": ":",
    # zależności instalatora (wspolne/zaleznosci.sh) i wersja Konsole (konsole-deck/kxmlgui/KONSOLE_WERSJA)
    "tmux": ":", "xdotool": ":", "fish": ":", "arecord": 'echo "card 0: Deck [Steam Deck]"', "konsole": 'echo "konsole 25.04.3"',
}


class Deck:
    """Tymczasowy HOME udający Decka: atrapy w PATH, log wywołań, klon repo (kopia albo dowiązanie)."""

    def __init__(self, tmp):
        self.home = os.path.join(tmp, "home")
        self.atrapy = os.path.join(tmp, "atrapy")
        self.log = os.path.join(tmp, "log")
        os.makedirs(self.home)
        os.makedirs(self.atrapy)
        open(self.log, "w").close()
        for n, kod in ATRAPY.items():
            f = os.path.join(self.atrapy, n)
            with open(f, "w") as fh:
                fh.write("#!/usr/bin/env bash\n" + kod + "\n")
            os.chmod(f, 0o755)
        self.docel = os.path.join(self.home, ".config", "konsole-deck", "steam-input")
        self.stan = os.path.join(self.home, ".local", "state", "steamdeck", "konsole-deck-uklad")
        self.domyslne = {}   # zmienne dla każdego wywołania (np. KONZOLETO_STEAM_ZGODA w testach układu)

    def atrapa(self, nazwa, kod):
        """Podmienia (albo usuwa, gdy kod=None) atrapę polecenia w PATH tego Decka."""
        f = os.path.join(self.atrapy, nazwa)
        if kod is None:
            os.remove(f)
            return
        with open(f, "w") as fh:
            fh.write("#!/usr/bin/env bash\n" + kod + "\n")
        os.chmod(f, 0o755)

    def env(self, **extra):
        e = {"PATH": self.atrapy + ":" + os.environ["PATH"], "HOME": self.home, "ATRAPY": self.atrapy,
             "ATRAPY_LOG": self.log, "LANG": "C.UTF-8", "KONZOLETO_LANG": "pl", "USER": "deck", "XDG_RUNTIME_DIR": self.home,
             "KONZOLETO_DAEMON_SETTLE": "0", "KONZOLETO_BUTIKO": "0"}   # no download from a test
        e.update(self.domyslne)
        e.update(extra)
        return e

    def run(self, args, check=True, timeout=30, **extra):
        r = subprocess.run(args, env=self.env(**extra), capture_output=True, text=True, timeout=timeout)
        if check and r.returncode != 0:
            raise AssertionError(f"{args}: kod {r.returncode}\n{r.stdout}\n{r.stderr}")
        return r

    def wywolania(self):
        with open(self.log) as f:
            return f.read()


def _kopia_repo(cel):
    """Kopia części repo potrzebnej układowi (konsole-deck/steam-input + wspolne), żeby móc ją zmieniać w teście."""
    shutil.copytree(STEAM_INPUT, os.path.join(cel, "konsole-deck", "steam-input"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(os.path.join(ROOT, "wspolne"), os.path.join(cel, "wspolne"), ignore=shutil.ignore_patterns("__pycache__"))
    return os.path.join(cel, "konsole-deck", "steam-input", "uklad.sh")


class UkladNaDecku(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.d = Deck(self.tmp)
        self.uklad = _kopia_repo(os.path.join(self.tmp, "repo"))
        self.d.domyslne["KONZOLETO_STEAM_ZGODA"] = "restart"   # samoczynny restart za zgodą (TASK-16; bez zgody: ZgodaSteam)
        self.zastosowane = os.path.join(self.tmp, "zastosowane")
        # zamiast apply-on-deck.sh (który restartuje Steama): zapisuje, że został wywołany
        self.stosuj = f"bash -c 'echo raz >> {self.zastosowane}'"

    def tearDown(self):
        self._tmp.cleanup()

    def uk(self, *args, **extra):
        extra.setdefault("KONZOLETO_UKLAD_STOSUJ", self.stosuj)
        extra.setdefault("KONZOLETO_UKLAD_KROK", "0.05")
        return self.d.run(["bash", self.uklad, *args], **extra)

    def ile_zastosowan(self):
        if not os.path.exists(self.zastosowane):
            return 0
        with open(self.zastosowane) as f:
            return len(f.read().split())

    def bezczynny_tryb_gry(self):
        with open(os.path.join(self.d.atrapy, "stan-xprop"), "w") as f:
            f.write("GAMESCOPE_FOCUSABLE_APPS(CARDINAL) = 769\n")

    def test_pierwsza_instalacja_przygotowuje_i_odklada(self):
        self.assertEqual(self.uk("stan").stdout.strip(), "brak")
        out = self.uk("po-aktualizacji").stdout
        self.assertIn("przygotowany", out)
        self.assertTrue(os.path.exists(os.path.join(self.d.stan, "czeka")))
        self.assertEqual(self.ile_zastosowan(), 0, "po-aktualizacji nie może sam restartować Steama")
        self.assertIn("systemctl --user restart --no-block konzoleto-uklad.service", self.d.wywolania())
        self.assertEqual(self.uk("stan").stdout.strip(), "czeka")
        for n in ("uklad.sh", "apply-on-deck.sh", "apply_neptune.py", "vdf.py", "skrot_herdr.py", "skrot_konsole.py"):
            self.assertTrue(os.path.isfile(os.path.join(self.d.docel, n)), n)

    def test_bez_proby(self):
        self.uk("po-aktualizacji")
        vdfy = sorted(n for n in os.listdir(self.d.docel) if n.endswith(".vdf"))
        self.assertEqual(vdfy, sorted(n for n in os.listdir(STEAM_INPUT) if n.startswith("controller_") and n.endswith(".vdf")))
        for n in vdfy:   # treść = układ właściwy, nie żaden z proba/
            with open(os.path.join(self.d.docel, n), "rb") as a, open(os.path.join(STEAM_INPUT, n), "rb") as b:
                self.assertEqual(a.read(), b.read(), n)
        self.assertFalse(os.path.exists(os.path.join(self.d.docel, "proba")))

    def test_czeka_w_trybie_pulpitu_i_przy_otwartej_aplikacji(self):
        self.uk("po-aktualizacji")
        usluga = os.path.join(self.d.docel, "uklad.sh")
        for przypadek in ("pulpit", "aplikacja", "gra", "swiezy_steam"):
            if przypadek == "pulpit":
                stan = {}
            elif przypadek == "aplikacja":
                stan = {"stan-xprop": "GAMESCOPE_FOCUSABLE_APPS(CARDINAL) = 769, 3405691582\n"}
            elif przypadek == "gra":
                stan = {"stan-xprop": "GAMESCOPE_FOCUSABLE_APPS(CARDINAL) = 769\n", "gra": ""}
            else:
                stan = {"stan-xprop": "GAMESCOPE_FOCUSABLE_APPS(CARDINAL) = 769\n"}
            for n in ("stan-xprop", "gra"):
                p = os.path.join(self.d.atrapy, n)
                if os.path.exists(p):
                    os.remove(p)
            for n, tresc in stan.items():
                with open(os.path.join(self.d.atrapy, n), "w") as f:
                    f.write(tresc)
            extra = {"STEAM_ETIMES": "20"} if przypadek == "swiezy_steam" else {}
            with self.assertRaises(subprocess.TimeoutExpired, msg=przypadek):
                subprocess.run(["bash", usluga, "czekaj"], env=self.d.env(KONZOLETO_UKLAD_STOSUJ=self.stosuj,
                               KONZOLETO_UKLAD_KROK="0.05", **extra), capture_output=True, timeout=1.5)
            self.assertEqual(self.ile_zastosowan(), 0, przypadek)

    def test_bezpieczna_chwila_stosuje_raz(self):
        self.uk("po-aktualizacji")
        self.bezczynny_tryb_gry()
        usluga = os.path.join(self.d.docel, "uklad.sh")
        self.d.run(["bash", usluga, "czekaj"], KONZOLETO_UKLAD_STOSUJ=self.stosuj, KONZOLETO_UKLAD_KROK="0.05")
        self.assertEqual(self.ile_zastosowan(), 1)
        self.assertFalse(os.path.exists(os.path.join(self.d.stan, "czeka")))
        self.assertEqual(self.uk("stan").stdout.strip(), "aktualny")
        # kolejna aktualizacja bez zmiany układu: nic nie czeka, usługa nic nie robi
        self.assertIn("bez zmian", self.uk("po-aktualizacji").stdout)
        self.d.run(["bash", usluga, "czekaj"], KONZOLETO_UKLAD_STOSUJ=self.stosuj, KONZOLETO_UKLAD_KROK="0.05")
        self.assertEqual(self.ile_zastosowan(), 1)

    def test_zmiana_ukladu_wraca_do_czekania(self):
        self.uk("po-aktualizacji")
        self.bezczynny_tryb_gry()
        self.d.run(["bash", os.path.join(self.d.docel, "uklad.sh"), "czekaj"], KONZOLETO_UKLAD_STOSUJ=self.stosuj,
                   KONZOLETO_UKLAD_KROK="0.05")
        # zmiana poza układem (proba/, README) nie zmienia skrótu
        os.makedirs(os.path.join(os.path.dirname(self.uklad), "proba"), exist_ok=True)     # the public tree ships without proba/
        with open(os.path.join(os.path.dirname(self.uklad), "proba", "README.md"), "a") as f:
            f.write("zmiana\n")
        self.assertEqual(self.uk("stan").stdout.strip(), "aktualny")
        # zmiana układu właściwego — tak
        with open(os.path.join(os.path.dirname(self.uklad), "controller_neptune_konsole.vdf"), "a") as f:
            f.write("\n")
        self.assertEqual(self.uk("stan").stdout.strip(), "brak")
        self.assertIn("przygotowany", self.uk("po-aktualizacji").stdout)
        self.assertEqual(self.uk("stan").stdout.strip(), "czeka")

    def test_uklad_wgrany_wczesniej_z_vps_nie_restartuje(self):
        # install-layout.sh z VPS zostawił w ~/.config/konsole-deck/steam-input/ te same pliki co repo, stanu brak
        os.makedirs(self.d.docel)
        si = os.path.dirname(self.uklad)
        for n in os.listdir(si):
            if n.startswith("controller_") or n in ("apply_neptune.py", "apply-on-deck.sh", "skrot_herdr.py", "skrot_konsole.py"):
                shutil.copy(os.path.join(si, n), self.d.docel)
        shutil.copy(os.path.join(self.tmp, "repo", "wspolne", "vdf.py"), self.d.docel)
        out = self.uk("po-aktualizacji").stdout
        self.assertIn("wgrany wcześniej", out)
        self.assertEqual(self.uk("stan").stdout.strip(), "aktualny")
        self.assertFalse(os.path.exists(os.path.join(self.d.stan, "czeka")))
        self.assertNotIn("restart", self.d.wywolania())

    def test_wgrany_z_vps_w_trakcie_czekania(self):
        # układ czeka, a install-layout.sh z VPS wgrywa go i woła `uklad.sh zapisz` — usługa nie restartuje drugi raz
        self.uk("po-aktualizacji")
        usluga = os.path.join(self.d.docel, "uklad.sh")
        self.d.run(["bash", usluga, "zapisz"])
        self.assertEqual(self.uk("stan").stdout.strip(), "aktualny")
        self.bezczynny_tryb_gry()
        self.d.run(["bash", usluga, "czekaj"], KONZOLETO_UKLAD_STOSUJ=self.stosuj, KONZOLETO_UKLAD_KROK="0.05")
        self.assertEqual(self.ile_zastosowan(), 0)

    def test_recznie_i_teraz(self):
        reczny = os.path.join(self.d.home, ".config", "konzoleto", "uklad-recznie")
        os.makedirs(os.path.dirname(reczny))
        open(reczny, "w").close()
        self.assertIn("wyłączone", self.uk("po-aktualizacji").stdout)
        self.bezczynny_tryb_gry()
        usluga = os.path.join(self.d.docel, "uklad.sh")
        self.d.run(["bash", usluga, "czekaj"], KONZOLETO_UKLAD_STOSUJ=self.stosuj, KONZOLETO_UKLAD_KROK="0.05")
        self.assertEqual(self.ile_zastosowan(), 0, "uklad-recznie: usługa nie stosuje sama")
        # `teraz` z otwartą aplikacją: zgoda użytkownika, więc bez czekania na bezczynność
        with open(os.path.join(self.d.atrapy, "stan-xprop"), "w") as f:
            f.write("GAMESCOPE_FOCUSABLE_APPS(CARDINAL) = 769, 12345\n")
        self.uk("teraz")
        self.d.run(["bash", usluga, "czekaj"], KONZOLETO_UKLAD_STOSUJ=self.stosuj, KONZOLETO_UKLAD_KROK="0.05")
        self.assertEqual(self.ile_zastosowan(), 1)
        self.assertEqual(self.uk("stan").stdout.strip(), "aktualny")
        # `teraz` przy układzie już zastosowanym (klient Steama cofnął łatki) — stosuje jeszcze raz
        self.uk("teraz")
        self.d.run(["bash", usluga, "czekaj"], KONZOLETO_UKLAD_STOSUJ=self.stosuj, KONZOLETO_UKLAD_KROK="0.05")
        self.assertEqual(self.ile_zastosowan(), 2)


class WylaczanieSteama(unittest.TestCase):
    """apply-on-deck.sh: zawieszony po -shutdown Steam (25 XI 2026) nie może zostawić Decka bez Steama."""
    GAMESCOPE = True   # Game Mode; tests/test_steam_files.py runs the same without it

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = Deck(self._tmp.name)
        self.pid_plik = os.path.join(self.d.atrapy, "steam.pid")
        atrapy = {   # pgrep -x steam = żywy proces „Steama” z pliku; steam -shutdown kończy go tylko, gdy ma się zamknąć
            "pgrep": 'case "$*" in *"-x steam"*) p=$(cat "$ATRAPY/steam.pid" 2>/dev/null); [ -n "$p" ] && kill -0 "$p" 2>/dev/null && echo "$p" ;; *gamescope*) ' + ("exit 0" if self.GAMESCOPE else "exit 1") + ' ;; *) exit 1 ;; esac',
            "steam": 'echo "steam $*" >> "$ATRAPY_LOG"; [ -f "$ATRAPY/zamyka" ] && kill "$(cat "$ATRAPY/steam.pid")"; exit 0',
            "steamos-session-select": 'echo "steamos-session-select $*" >> "$ATRAPY_LOG"',
        }
        for n, kod in atrapy.items():
            with open(os.path.join(self.d.atrapy, n), "w") as fh:
                fh.write("#!/usr/bin/env bash\n" + kod + "\n")
            os.chmod(os.path.join(self.d.atrapy, n), 0o755)
        self.applog = os.path.join(self._tmp.name, "apply.log")
        os.makedirs(os.path.join(self.d.home, ".local", "share", "Steam", "userdata", "123", "config"))   # an account, no layouts yet

    def tearDown(self):
        try:
            os.kill(int(open(self.pid_plik).read()), signal.SIGKILL)
        except (OSError, ValueError):
            pass
        self._tmp.cleanup()

    def steam(self, ignoruje_term):
        # osobny proces poza drzewem testu (bash z & kończy się od razu), żeby po KILL nie został zombie dla kill -0
        kod = "import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)" if ignoruje_term \
            else "import time; time.sleep(60)"
        subprocess.run(["bash", "-c", f"python3 -c '{kod}' >/dev/null 2>&1 & echo $! > {self.pid_plik}"], check=True)

    def zastosuj(self):
        r = self.d.run(["bash", os.path.join(STEAM_INPUT, "apply-on-deck.sh")], check=False, timeout=60,
                       KONZOLETO_APPLY_LOG=self.applog, KONZOLETO_STEAM_CZEKAJ="1", KONZOLETO_STEAM_POWROT="1")
        with open(self.applog) as f:
            return r.returncode, f.read()

    def test_steam_zamyka_sie_sam(self):
        self.steam(ignoruje_term=False)
        open(os.path.join(self.d.atrapy, "zamyka"), "w").close()
        kod, log = self.zastosuj()
        self.assertEqual(kod, 0, log)
        self.assertIn("steam -shutdown", self.d.wywolania())
        self.assertNotIn("wisi", log)
        self.assertIn("== ", log.splitlines()[-1])

    def test_zawieszony_steam_jest_dokanczany(self):
        self.steam(ignoruje_term=True)   # -shutdown nic nie daje, TERM ignoruje: dopiero KILL
        kod, log = self.zastosuj()
        self.assertIn("wisi po 1 s", log)
        self.assertNotIn("przerywam", log)
        self.assertEqual(kod, 0, log)
        self.assertIn("koniec", log.splitlines()[-1])
        # Steam nie wrócił (atrapa), więc skrypt przywraca sesję trybu gry zamiast zostawić czarny ekran
        self.assertIn("steamos-session-select gamescope", self.d.wywolania())


def _butiko_manifest():
    """Path of the Butiko manifest (apps.toml in a clone of the butiko repo) to compare butiko/apps.d with: the variable
    KONZOLETO_BUTIKO_MANIFEST, else private/butiko-manifest.path of the author's overlay (one path per line, the first that
    exists: entries wait in pending/ until the public repository is there); none = test skipped."""
    sciezka = os.environ.get("KONZOLETO_BUTIKO_MANIFEST", "")
    if not sciezka:
        try:
            with open(os.path.join(PRIVATE, "butiko-manifest.path"), encoding="utf-8") as f:
                paths = [os.path.expanduser(line.strip()) for line in f if line.strip()]
                sciezka = next((p for p in paths if os.path.isfile(p)), "")
        except OSError:
            return ""
    return os.path.expanduser(sciezka)


BUTIKO_MANIFEST = _butiko_manifest()


PUBLIC_REPO = "https://github.com/sypianski/konzoleto.git"


class Butiko(unittest.TestCase):
    def test_wpisy_zgodne_ze_schematem(self):
        for n in ("konsole-deck", "menuo-deck"):
            with open(os.path.join(ROOT, "butiko", "apps.d", n + ".toml"), "rb") as f:
                (a,) = tomllib.load(f)["app"]
            self.assertEqual(a["id"], n)
            self.assertEqual(a["install"], "@butiko/nakladka.sh")
            self.assertEqual(a["path"], "~/src/konzoleto")
            self.assertTrue(os.path.isdir(os.path.join(ROOT, n)))
            self.assertIn(n, a["paths"])
            self.assertNotIn("herdr", a["paths"], "herdr/ to strona VPS — jego zmiany nie mają dawać „Aktualizuj” na Decku")
            # pathspec z wykluczeniem musi przejść przez gita tak, jak woła go Butiko (`log … -- paths`);
            # a tree without history (an unpacked release) has nothing to ask
            if os.path.exists(os.path.join(ROOT, ".git")):
                r = subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%h", "HEAD", "--", *a["paths"]],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
            for p in (a.get("cover"), a.get("icon")):
                if p:
                    self.assertTrue(os.path.isfile(os.path.join(ROOT, p)), p)

    @unittest.skipUnless(BUTIKO_MANIFEST and os.path.isfile(BUTIKO_MANIFEST), "no Butiko manifest (KONZOLETO_BUTIKO_MANIFEST)")
    def test_manifest_butiko_ma_te_same_wpisy(self):
        with open(BUTIKO_MANIFEST, "rb") as f:
            manifest = {a["id"]: a for a in tomllib.load(f)["app"]}
        for n in ("konsole-deck", "menuo-deck"):
            with open(os.path.join(ROOT, "butiko", "apps.d", n + ".toml"), "rb") as f:
                (a,) = tomllib.load(f)["app"]
            listed = dict(manifest.get(n) or {})
            # the list of Butiko is public: address and channel as in the public export (here: the author's channel)
            if listed.get("repo") == PUBLIC_REPO:
                self.assertEqual(listed.pop("channel", None), "tags", n)
                listed["repo"] = a["repo"]
                a = {k: v for k, v in a.items() if k != "channel"}
            self.assertEqual(listed, a, f"{n}: wpis w apps.toml Butiko różni się od butiko/apps.d/{n}.toml")

    @needs_git_clone
    def test_proba_nie_daje_aktualizacji(self):
        with open(os.path.join(ROOT, "butiko", "apps.d", "konsole-deck.toml"), "rb") as f:
            (a,) = tomllib.load(f)["app"]
        # plik w proba/ nie pasuje do pathspec wpisu, plik układu właściwego tak
        def pasuje(sciezka):
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--", *a["paths"]], capture_output=True, text=True, check=True)
            return sciezka in r.stdout.split("\n")
        self.assertTrue(pasuje("konsole-deck/steam-input/controller_neptune_konsole.vdf"))
        self.assertFalse(pasuje("konsole-deck/steam-input/proba/gen_proba.py"))

    @needs_git_clone
    def test_wpisy_i_znaczniki(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Deck(tmp)
            self.assertIn("pominięte", d.run(["bash", os.path.join(ROOT, "butiko", "wpisy.sh")]).stdout)
            os.makedirs(os.path.join(d.home, ".config", "butiko"))
            out = d.run(["bash", os.path.join(ROOT, "butiko", "wpisy.sh")]).stdout
            self.assertIn("konsole-deck.toml", out)
            self.assertEqual(d.run(["bash", os.path.join(ROOT, "butiko", "wpisy.sh")]).stdout, "", "drugi raz bez zmian")
            # znaczniki tylko dla klonu w ~/src/konzoleto
            self.assertIn("pominięte", d.run(["bash", os.path.join(ROOT, "butiko", "wpisy.sh"), "--znaczniki"]).stdout)
            os.makedirs(os.path.join(d.home, "src"))
            os.symlink(ROOT, os.path.join(d.home, "src", "konzoleto"))
            d.run(["bash", os.path.join(d.home, "src", "konzoleto", "butiko", "wpisy.sh"), "--znaczniki"])
            head = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
            for n in ("konsole-deck", "menuo-deck"):
                with open(os.path.join(d.home, ".local", "state", "butiko", n + ".commit")) as f:
                    self.assertEqual(f.read().strip(), head)

    @needs_git_clone
    def test_przepis_z_przekierowania_steamdeck(self):
        """Butiko ≤ 0.7.0: wpis konsole-deck z repo steamdeck → przekierowanie → ten przepis. Po nim oba wpisy wskazują
        commit konzoleto: menuo-deck od razu, konsole-deck po tym, jak Butiko zapisze swój znacznik (commit steamdeck)."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Deck(tmp)
            os.makedirs(os.path.join(d.home, ".config", "butiko"))
            zn = os.path.join(d.home, ".local", "state", "butiko")
            os.makedirs(zn)
            stary = "a" * 40
            for n in ("konsole-deck", "menuo-deck"):
                with open(os.path.join(zn, n + ".commit"), "w") as f:
                    f.write("b" * 40 + "\n")   # instalacja ze starego repo (commit, którego konzoleto nie zna)
            out = d.run(["bash", os.path.join(ROOT, "butiko", "nakladka.sh")], BUTIKO_APP_ID="konsole-deck",
                        BUTIKO_APP_DIR=ROOT, KONZOLETO_Z_STEAMDECK=stary, timeout=60).stdout
            for krok in ("== 1/3", "== 2/3", "== 3/3", "Przenoszę też menuo-deck"):
                self.assertIn(krok, out)
            # no consent has been answered: the log ends with what to do; after an answer (also "no") it does not
            self.assertIn("„Uruchom”", out.strip().split("\n")[-1])
            answered = os.path.join(d.home, ".config", "konzoleto", "zgoda-steam")
            os.makedirs(os.path.dirname(answered), exist_ok=True)
            with open(answered, "w") as f:
                f.write("debug=nie\nlatki=nie\nrestart=nie\n")
            again = d.run(["bash", os.path.join(ROOT, "butiko", "nakladka.sh")], BUTIKO_APP_ID="konsole-deck",
                          BUTIKO_APP_DIR=ROOT, timeout=60).stdout
            self.assertNotIn("Została jedna rzecz", again)
            head = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
            with open(os.path.join(zn, "menuo-deck.commit")) as f:
                self.assertEqual(f.read().strip(), head)
            self.assertTrue(os.path.isfile(os.path.join(d.home, ".config", "butiko", "apps.d", "konsole-deck.toml")))
            self.assertTrue(os.path.isfile(os.path.join(d.home, ".config", "menuo-deck", "tmux.conf")))
            self.assertTrue(os.path.isfile(os.path.join(d.home, ".config", "systemd", "user", "konzoleto-uklad.service")))
            self.assertTrue(os.path.isfile(os.path.join(d.home, ".config", "systemd", "user", "frapo.service")))
            self.assertTrue(os.access(os.path.join(d.home, ".local", "bin", "frapo.py"), os.X_OK))
            # Butiko po przepisie zapisuje commit klonu steamdeck — przepis w tle podmienia go na commit konzoleto
            with open(os.path.join(zn, "konsole-deck.commit"), "w") as f:
                f.write(stary + "\n")
            for _ in range(60):
                with open(os.path.join(zn, "konsole-deck.commit")) as f:
                    if f.read().strip() == head:
                        break
                time.sleep(0.1)
            else:
                self.fail("znacznik konsole-deck nie został przeniesiony na commit konzoleto")


SCIAGAWKA_TSV = os.path.join(HERDR, "sciagawka.tsv")
SCIAGAWKA = os.path.join(HERDR, "bin", "herdr-sciagawka")
MODY = {"LEFT_CONTROL": "Ctrl", "LEFT_ALT": "Alt", "LEFT_SHIFT": "Shift"}


def _wiazania_ukladu_decka():
    """[(id, klawisze)] z gen_deck.defs(): id = ŹRÓDŁO.WEJŚCIE.AKTYWATOR[.AKORD] (spacja w źródle → „~”), klawisze jak w
    sciagawka.tsv (Ctrl+Alt+D, mode_shift:dpad, SHOW_KEYBOARD…). Atrapy (Insert) pomija: nic nie robią."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("gen_deck_sciagawka", os.path.join(STEAM_INPUT, "gen_deck.py"))
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)

    def klawisze(bindings):
        out = []
        for b in bindings:
            slowa = b.split(",")[0].split()
            if slowa[0] == "key_press":
                out.append(MODY.get(slowa[1], slowa[1]))
            elif slowa[0] == "mode_shift":
                out.append("mode_shift:" + slowa[1])
            elif slowa[0] == "controller_action":
                out.append(slowa[1])
            else:
                out.append(":".join(slowa))
        return "+".join(out)

    pary = []
    for zrodlo, _tryb, wejscia, _ust in gen.defs(daemon_wheel=True):
        for nazwa, (_, aktywatory) in wejscia.items():
            for rodzaj, cialo in aktywatory:
                c = dict(cialo)
                ust = dict(c.get("settings", []))
                k = klawisze([b for _, b in c["bindings"]])
                if k == "INSERT":
                    continue
                ident = "%s.%s.%s" % (zrodlo.replace(" ", "~"), nazwa, rodzaj)
                pary.append((ident + (".%s" % ust["chord_button"] if rodzaj == "Chord" else ""), k))
    return pary


def _sciagawka_lib():
    sys.path.insert(0, os.path.join(HERDR, "lib"))
    import sciagawka
    return sciagawka


class Sciagawka(unittest.TestCase):
    """Ściągawka pada (herdr/sciagawka.tsv, herdr-sciagawka, herdr/lib/sciagawka.py; PC-006, PC-008, PC-009 w repo steamdeck):
    tabela nadąża za układem Decka, każda zakładka mieści się na pełnym ekranie Decka bez przewijania, nauka liczy tylko użycia
    z Decka, a popup zamyka się drugim przytrzymaniem ≡ (F1), ale nie autopowtarzaniem."""

    def wiersze(self):
        out = []
        with open(SCIAGAWKA_TSV, encoding="utf-8") as f:
            for line in f:
                if line.strip() and not line.startswith("#"):
                    p = line.rstrip("\n").split("\t")
                    self.assertEqual(len(p), 5, "wiersz bez 5 kolumn: %r" % line)
                    out.append(p)
        return out

    def test_tabela_zgodna_z_ukladem_decka(self):
        import fnmatch
        pary = _wiazania_ukladu_decka()
        pokryte = set()
        for sekcja, przycisk, _opis, wiazania, _licznik in self.wiersze():
            for tok in wiazania.split():
                if tok == "-" or tok.startswith(("demon:", "koło:")):
                    continue
                if "=" in tok:
                    ident, k = tok.split("=", 1)
                    trafione = [p for p in pary if p == (ident, k)]
                    inne = sorted({kk for i, kk in pary if i == ident})
                    self.assertTrue(trafione, "%s / %s: w układzie nie ma %s (są tam: %s)" % (sekcja, przycisk, tok, inne or "nic"))
                else:
                    trafione = [p for p in pary if fnmatch.fnmatchcase(p[0], tok)]
                    self.assertTrue(trafione, "%s / %s: wzorzec %s nic nie łapie w układzie" % (sekcja, przycisk, tok))
                pokryte.update(trafione)
        brak = [p for p in pary if p not in pokryte]
        self.assertEqual(brak, [], "wiązania układu Decka (gen_deck.py) bez wiersza w herdr/sciagawka.tsv")

    def test_kola_demony_i_liczniki_istnieja(self):
        for menu, _ in DEFAULT_LISTS:
            self._kola_demony_i_liczniki(menu)

    @needs_private
    def test_private_menu_has_the_wheels_of_the_pad_layout(self):
        self._kola_demony_i_liczniki(_data_file("menu.tsv", PRIVATE))

    def _kola_demony_i_liczniki(self, menu):
        zestawy = _wheel_sets(menu)
        skrypty = ""
        for f in _skrypty(os.path.join(HERDR, "bin")):
            with open(f, encoding="utf-8", errors="replace") as fh:
                skrypty += fh.read()
        import re
        with open(os.path.join(HERDR, "bin", "herdr-menu"), encoding="utf-8") as fh:
            akcje_menu = set(re.findall(r"\bf\d+ (\w+)", fh.read()))
        self.assertIn("split_right", akcje_menu)
        przyciski = [w[1] for w in self.wiersze()]
        self.assertEqual(len(przyciski), len(set(przyciski)), "przycisk (klucz licznika nauki) powtarza się w tabeli")
        for _s, przycisk, _o, wiazania, licznik in self.wiersze():
            for tok in wiazania.split():
                if tok.startswith("koło:"):
                    self.assertIn(tok[5:], zestawy, "%s: brak zestawu koła w %s" % (przycisk, menu))
                if tok.startswith("demon:"):
                    self.assertIn(tok[6:], ("rado", "salto", "diktilo-deck", "frapo"), przycisk)
            for tok in licznik.split():
                if tok.startswith("zdarzenie/"):
                    nazwa = tok.split("/", 1)[1]
                    pisze = ("zdarzenie %s " % nazwa in skrypty or '_dziennik("%s")' % nazwa in skrypty
                             or 'dziennik("zdarzenie", "%s"' % nazwa in skrypty
                             or nazwa in akcje_menu)        # herdr-menu akcja NAZWA (f2 f3 f4 f12) pisze „zdarzenie NAZWA”
                    self.assertTrue(pisze, "%s: licznik %s — żaden skrypt herdr/bin nie pisze tego zdarzenia" % (przycisk, tok))
                elif tok not in ("-", "@menu-b"):
                    self.assertIn(tok.split("/", 1)[0], ("koło", "prompty", "narzędzia", "projekty"), przycisk)

    def ekrany(self, w=103, h=30):
        r = subprocess.run([sys.executable, "-B", SCIAGAWKA, "--tekst", str(w), str(h), SCIAGAWKA_TSV],
                           capture_output=True, text=True, env={**os.environ, "XDG_DATA_HOME": tempfile.mkdtemp()})
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.removesuffix("\n").split("\n\f\n")

    def test_kazda_zakladka_miesci_sie_na_decku(self):
        # Deck: klient 105 × 32; popup to karta 80 % × 88 % (wybór usera w selektorze ux2) ≈ 82 × 26 w ramce, na pełnym
        # ekranie ≈ 103 × 30. §2b pkt 1 i 7: bez przewijania i ucięć; wiersz = przycisk (pierwszy z kilku), potem akcja.
        for w, h in ((82, 26), (103, 30)):
            ekrany = self.ekrany(w, h)
            caly = "\n".join(ekrany)
            for e in ekrany:
                linie = e.split("\n")
                self.assertEqual(len(linie), h, e)
                self.assertTrue(all(len(x) <= w for x in linie), e)
                self.assertIn("≡ przytrzymane ściągawka", e)
                self.assertIn("L4 + R4 uwaga głosowa", e)
                self.assertIn("A  Enter", e)                      # pasek podstaw na każdej zakładce
                self.assertIn("ŚCIĄGAWKA PADA · ", e)
                self.assertNotIn("…", e, "ucięty tekst (%d × %d):\n%s" % (w, h, e))
                self.assertNotRegex(e, r"PADA · .* \d/\d", "na Decku żadna grupa nie powinna mieć stron:\n" + e)
            for sekcja, przycisk, opis, _w, _l in self.wiersze():
                if sekcja not in ("-", "podstawy"):
                    pierwszy = przycisk.split("  ·  ")[0]
                    self.assertTrue(any(ln.lstrip().startswith(pierwszy) and ln.rstrip().endswith(opis)
                                        for ln in caly.split("\n")), "brak wiersza „%s … %s”" % (pierwszy, opis))
        # mniejsze okno: za długa zakładka dzieli się na strony, nic nie ginie
        male = self.ekrany(60, 12)
        self.assertGreater(len(male), len(self.ekrany(103, 30)))
        for sekcja, przycisk, opis, _w, _l in self.wiersze():
            if sekcja not in ("-", "podstawy"):
                self.assertTrue(any(przycisk.split("  ·  ")[0] in e for e in male), przycisk)

    def test_nauka_liczy_tylko_deck_od_resetu(self):
        S = _sciagawka_lib()
        w = [S.Wiersz(["menu", "B trzymane", "menu herdr", "", "@menu-b"]),
             S.Wiersz(["menu", "prawa gałka", "koło promptów", "", "koło/prompty*"]),
             S.Wiersz(["okna", "A + →", "nowe okno", "", "zdarzenie/nowe-okno"]),
             S.Wiersz(["okna", "R2 + ← →", "okno", "", "-"])]
        z = [(100, "komendy", "komendy", "deck"), (200, "komendy", "komendy", "mac"),        # Mac się nie liczy
             (300, "prompty", "stuknięcie Y", "deck"),                                       # to nie menu pod B
             (400, "koło", "prompty+X", "deck:pion"), (401, "koło", "prompty", "deck"),       # 1 s później: jedno użycie
             (500, "zdarzenie", "nowe-okno", ""), (10, "koło", "prompty", "deck")]            # bez urządzenia / przed resetem
        u = S.policz(w, z, od=50, kategorie={"komendy", "prompty"})
        self.assertEqual(u, {"B trzymane": 1, "prawa gałka": 1})
        u = S.policz(w, [(i * 10, "zdarzenie", "nowe-okno", "deck") for i in range(150)])
        self.assertEqual(u, {"A + →": S.MAKS})
        self.assertEqual([S.stopien(n) for n in (0, 1, 4, 5, 70)], [0, 1, 4, 5, 5])

    def test_opanowane_na_osobnej_zakladce_kolumny_i_strony(self):
        S = _sciagawka_lib()
        w = ([S.Wiersz(["g", "K%d" % i, "akcja %d" % i, "", "x/y"]) for i in range(6)]
             + [S.Wiersz(["h", "H0  ·  R5", "inna", "", "x/y"]), S.Wiersz(["podstawy", "A", "Enter", "", "-"])])
        u = {"K1": 5, "K4": 9, "K2": 4, "H0  ·  R5": 7}
        zak = S.zakladki(w, u, 20)
        self.assertEqual([z["nazwa"] for z in zak], ["g", "opanowane (3)"])      # grupa „h” cała opanowana znika
        self.assertEqual([r[1][1] for r in zak[0]["pozycje"]], ["K0", "K2", "K3", "K5"])
        self.assertEqual(zak[1]["pozycje"], [("g", "g"), ("w", ("akcja 1", "K1", 5, True)), ("w", ("akcja 4", "K4", 9, True)),
                                             ("", None), ("g", "h"), ("w", ("inna", "H0  ·  R5", 7, True))])
        self.assertEqual(S.nauka(w, u), (3, 1))
        self.assertEqual(S.pierwszy_przycisk("H0  ·  R5"), "H0")
        # za długa grupa: najpierw dwie kolumny, potem strony; strona nie zaczyna się pustym wierszem
        dwie = S.zakladki(w, {}, 4, dwie_kolumny=True)
        self.assertEqual([(z["nazwa"], z["kolumny"], z["stron"]) for z in dwie], [("g", 2, 1), ("h", 1, 1)])
        jedna = S.zakladki(w, {}, 4)
        self.assertEqual([(z["nazwa"], z["strona"], z["stron"]) for z in jedna], [("g", 1, 2), ("g", 2, 2), ("h", 1, 1)])
        self.assertEqual(sum(len(z["pozycje"]) for z in jedna if z["nazwa"] == "g"), 6)
        for z in S.zakladki(w, u, 2):
            self.assertNotEqual(z["pozycje"][0][0], "")

    def test_zakladka_pasujaca_do_panelu(self):
        S = _sciagawka_lib()
        nazwy = {"pisanie", "okna i projekty", "widok"}
        self.assertEqual(S.zakladka_dla_panelu({"agent": "claude", "scroll": {"offset_from_bottom": 0}}, nazwy),
                         ("pisanie", "Claude Code w panelu"))
        self.assertEqual(S.zakladka_dla_panelu({"agent": "claude", "scroll": {"offset_from_bottom": 12}}, nazwy),
                         ("widok", "panel przewinięty"))
        self.assertEqual(S.zakladka_dla_panelu({"cwd": "/"}, nazwy), ("okna i projekty", "powłoka w panelu"))
        self.assertEqual(S.zakladka_dla_panelu(None, nazwy), (None, ""))
        self.assertEqual(S.zakladka_dla_panelu({"agent": "claude"}, {"okna i projekty"}), (None, ""))
        sekcje = {w[0] for w in self.wiersze()}
        self.assertLessEqual(set(S.PANEL.values()), sekcje, "S.PANEL wskazuje zakładkę, której nie ma w sciagawka.tsv")

    def test_reset_nauki(self):
        S = _sciagawka_lib()
        with tempfile.TemporaryDirectory() as tmp:
            stan = S.plik_stanu(os.path.join(tmp, "usage.tsv"))
            self.assertEqual(S.od_kiedy(stan), 0.0)
            t = S.wyzeruj(stan, teraz=1_800_000_000)
            self.assertEqual(S.od_kiedy(stan), t)
            with open(stan, "w") as f:
                f.write("zepsute")
            self.assertEqual(S.od_kiedy(stan), 0.0)        # zły plik = nauka od początku dziennika, bez błędu

    def _popup(self, kroki):
        """Uruchamia popup w pseudoterminalu, wysyła (zwłoka, bajty) po kolei; True = zamknął się sam."""
        import pty
        pid, fd = pty.fork()
        if pid == 0:
            os.execve(sys.executable, [sys.executable, "-B", SCIAGAWKA, SCIAGAWKA_TSV],
                      {**{k: v for k, v in os.environ.items() if not k.startswith("HERDR_")},   # bez panelu herdr
                       "HERDR_SCIAGAWKA_MOTYW": "ciemny", "XDG_DATA_HOME": tempfile.mkdtemp()})

        def czytaj(t):
            koniec = time.time() + t
            while time.time() < koniec:
                if select.select([fd], [], [], 0.05)[0]:
                    try:
                        os.read(fd, 1 << 16)
                    except OSError:
                        return
        import select
        try:
            for zwloka, dane in kroki:
                czytaj(zwloka)
                os.write(fd, dane)
            czytaj(0.5)
            gotowe, _ = os.waitpid(pid, os.WNOHANG)
            if not gotowe:
                os.kill(pid, 15)
                os.waitpid(pid, 0)
            return bool(gotowe)
        finally:
            os.close(fd)

    def test_przelacznik_f1(self):
        f1 = b"\x1bOP"
        self.assertTrue(self._popup([(0.8, b"\x1b")]), "B (Esc) nie zamyka")
        self.assertTrue(self._popup([(0.8, f1)]), "drugie przytrzymanie ≡ (F1) nie zamyka")
        self.assertTrue(self._popup([(0.8, b"\x1b[11~")]), "F1 jako ESC[11~ nie zamyka")
        self.assertFalse(self._popup([(0.15, f1)]), "F1 zaraz po otwarciu (to samo przytrzymanie) zamknął popup")
        self.assertFalse(self._popup([(0.3, f1)] + [(0.1, f1)] * 5), "autopowtarzanie F1 zamknęło popup")
        self.assertFalse(self._popup([(0.8, b"\x1b[B"), (0.1, b"\x1b[<65;5;5M")]), "strzałka albo kółko zamknęły popup")


def _apply_neptune():
    import importlib.util
    sys.path.insert(0, os.path.join(ROOT, "wspolne"))
    spec = importlib.util.spec_from_file_location("apply_neptune_wklej", os.path.join(STEAM_INPUT, "apply_neptune.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Wycinki prawdziwych buildów (nazwy zmiennych jak w plikach Steama)
_QMARK = (b"Re.Arrows?[F,j]:void 0,Re.Arrows?[A,M]:void 0,Re.Paste?E:void 0,"
          b"[Re.DoneInsteadOfHide?x:y,Re.AllowMove?z:void 0]")
_PASTE_SPJS = (b"SendClientPasteCommand(){const t=(0,ze.Dg)()?Ke.LeftGui:Ke.LeftControl;"
               b"SteamClient.Input.ControllerKeyboardSetKeyState(t,!0),SteamClient.Input.ControllerKeyboardSetKeyState(Ke.V,!0),"
               b"SteamClient.Input.ControllerKeyboardSetKeyState(Ke.V,!1),SteamClient.Input.ControllerKeyboardSetKeyState(t,!1)}"
               b"HandleVirtualKeyDown(e,t){}")
_PASTE_CHUNK = (b"SendClientPasteCommand(){let e=oe()?102:103;"
                b"SteamClient.Input.ControllerKeyboardSetKeyState(e,!0),SteamClient.Input.ControllerKeyboardSetKeyState(25,!0),"
                b"SteamClient.Input.ControllerKeyboardSetKeyState(25,!1),SteamClient.Input.ControllerKeyboardSetKeyState(e,!1)}"
                b"HandleVirtualKeyDown(e,t){}")


class KlawiszWklej(unittest.TestCase):
    def setUp(self):
        self.an = _apply_neptune()

    def _sprawdz(self, wklej):
        src = b"a(" + _QMARK + b");b(" + _QMARK + b");class X{" + wklej + b"}"
        out = self.an.patch_sp(src)
        self.assertIsNotNone(out, "łatka nie pasuje do buildu")
        self.assertEqual(len(out), len(src))
        self.assertIn(b"(101,!0)", out)
        self.assertIn(b"(101,!1)", out)
        self.assertNotIn(b"Arrows?", out)
        self.assertIsNone(self.an.patch_sp(out), "łatka nie jest idempotentna")
        if shutil.which("node"):
            with tempfile.NamedTemporaryFile("wb", suffix=".js", delete=False) as f:
                f.write(out.replace(b"a(", b"(", 2).replace(b"b(", b"(", 1))
            try:
                r = subprocess.run(["node", "--check", f.name], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
            finally:
                os.unlink(f.name)
        return out

    def test_build_spjs(self):
        out = self._sprawdz(_PASTE_SPJS)
        self.assertIn(b"const t=(0,ze.Dg)()?Ke.LeftGui:Ke.LeftControl,_k=", out)  # „K” jest w „Ke”

    def test_build_chunk_19_xi(self):
        out = self._sprawdz(_PASTE_CHUNK)
        self.assertIn(b"let e=oe()?102:103,K=(R,Q)=>", out)
        self.assertIn(b"K(25,!0)", out)

    def test_plik_klawiatury_i_stare_kopie(self):
        with tempfile.TemporaryDirectory() as tmp:
            ui = os.path.join(tmp, "steamui")
            os.makedirs(ui)
            src = b"a(" + _QMARK + b");b(" + _QMARK + b");class X{" + _PASTE_CHUNK + b"}"
            for nazwa, tresc in (("chunk~aaa.js", b"inny kod"), ("chunk~bbb.js", src), ("sp.js.konsole-bak", b"stary build")):
                with open(os.path.join(ui, nazwa), "wb") as f:
                    f.write(tresc)
            self.an.steam = __import__("pathlib").Path(tmp)
            self.assertEqual(self.an.keyboard_js().name, "chunk~bbb.js")
            self.an.osk_qmark()
            with open(os.path.join(ui, "chunk~bbb.js"), "rb") as f:
                self.assertIn(b"(101,!0)", f.read())
            with open(os.path.join(ui, "chunk~bbb.js.konsole-bak"), "rb") as f:
                self.assertEqual(f.read(), src)
            self.assertFalse(os.path.exists(os.path.join(ui, "sp.js.konsole-bak")), "kopia po starym buildzie została")
            self.an.osk_qmark()  # drugi raz: bez zmian
            with open(os.path.join(ui, "chunk~bbb.js.konsole-bak"), "rb") as f:
                self.assertEqual(f.read(), src)


class PromptyMenu(unittest.TestCase):
    """Te same prompty stoją w kole, w menu i w skroty.tsv: ten sam tekst pod tą samą etykietą nie może się rozjechać."""

    def _ten_sam_prompt_ma_ten_sam_tekst(self, menu, skroty):
        akcje = {}
        with open(menu, encoding="utf-8") as f:
            for ln in f:
                p = ln.rstrip("\n").split("\t")
                if ln.startswith("#") or len(p) < 3 or p[0] not in ("menu", "koło") or not p[1].startswith("prompty"):
                    continue
                etykieta = p[2].split(" ", 1)[1] if p[0] == "koło" and "/" in p[2].split(" ", 1)[0] and " " in p[2] else p[2]
                akcja = p[3] if len(p) > 3 else etykieta
                akcje.setdefault(etykieta, set()).add(akcja)
        for etykieta, zbior in akcje.items():
            self.assertEqual(len(zbior), 1, "prompt „%s” ma w %s różne teksty: %s" % (etykieta, menu, sorted(zbior)))
        numery = []
        with open(skroty, encoding="utf-8") as f:
            for ln in f:
                p = ln.rstrip("\n").split("\t")
                if ln.startswith("#") or len(p) != 3:
                    continue
                numery.append(p[0])
                if p[1] in akcje:
                    self.assertEqual({p[2]}, akcje[p[1]], "skrót %s („%s”) w %s różni się od %s" % (p[0], p[1], skroty, menu))
        return numery

    def test_ten_sam_prompt_ma_ten_sam_tekst(self):
        for menu, skroty in DEFAULT_LISTS:
            numery = self._ten_sam_prompt_ma_ten_sam_tekst(menu, skroty)
            self.assertEqual(numery, ["1", "2", "3"], "%s: przykładowe skróty mają numery 1, 2, 3" % skroty)

    @needs_private
    def test_private_prompts_agree(self):
        self._ten_sam_prompt_ma_ten_sam_tekst(_data_file("menu.tsv", PRIVATE), _data_file("skroty.tsv", PRIVATE))


class ConfigHerdr(unittest.TestCase):
    """Padowa część configu herdr (herdr/config-pad.toml) i jej scalanie z configiem użytkownika (herdr/lib/konfig_herdr.py)."""

    FRAG = os.path.join(HERDR, "config-pad.toml")

    def lib(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("konfig_herdr", os.path.join(HERDR, "lib", "konfig_herdr.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_fragment_wola_skrypty_z_repo_i_istniejace_kola(self):
        import re
        import tomllib
        with open(self.FRAG, "rb") as f:
            data = tomllib.load(f)
        bins = set(os.listdir(os.path.join(HERDR, "bin")))
        listy = [m for m, _ in DEFAULT_LISTS] + ([_data_file("menu.tsv", PRIVATE)] if HAS_PRIVATE else [])
        klucze = [c["key"] for c in data["keys"]["command"]]
        self.assertEqual(len(klucze), len(set(klucze)), "klawisz dwa razy w config-pad.toml")
        for c in data["keys"]["command"]:
            cmd = c.get("command", "")
            for nazwa in re.findall(r"local/bin/([A-Za-z0-9_-]+)", cmd):
                self.assertIn(nazwa, bins, "%s: skrypt %s spoza herdr/bin (u innych go nie będzie)" % (c["key"], nazwa))
            m = re.search(r"herdr-menu koło [nesw] (\S+)", cmd)
            for lista in listy if m else ():
                self.assertIn(m[1].strip('"'), _wheel_sets(lista), "%s: brak zestawu koła %s w %s" % (c["key"], m[1], lista))
        for akcja, v in data["keys"].items():
            if akcja != "command":
                self.assertTrue(all(k.startswith("ctrl+alt+") for k in v), "%s: w [keys] fragmentu tylko akordy pada" % akcja)

    def test_scal_usun_na_cudzym_configu(self):
        import tomllib
        kh = self.lib()
        with open(self.FRAG, encoding="utf-8") as f:
            frag = f.read()
        fdata = tomllib.loads(frag)
        jeden = fdata["keys"]["command"][0]
        user = "\n".join([
            "[theme]", 'name = "x"', "", "[keys]", 'prefix = "backtick"', 'zoom = "prefix+z"  # mój zoom',
            'next_tab = ["prefix+period", "alt+period"]', "",
            "# mój skrót", "[[keys.command]]", 'key = "prefix+q"', 'type = "shell"', 'command = "true"', "",
            "# stara kopia bloku z konzoleto", "[[keys.command]]", 'key = "%s"' % jeden["key"], 'type = "shell"', 'command = "stare"', "",
            "[ui]", "confirm_close = true", ""])
        raz, usuniete = kh.scal(user, frag)
        self.assertEqual([key for key, _ in usuniete], [jeden["key"]])
        d = tomllib.loads(raz)
        klucze = [c["key"] for c in d["keys"]["command"]]
        self.assertEqual(len(klucze), len(set(klucze)), "dubel po scaleniu")
        self.assertIn("prefix+q", klucze)
        self.assertEqual(len(klucze), len(fdata["keys"]["command"]) + 1)
        self.assertEqual(d["keys"]["zoom"], ["prefix+z", "ctrl+alt+z"])
        self.assertIn("# mój zoom", raz)
        self.assertEqual(d["keys"]["next_tab"][:2], ["prefix+period", "alt+period"])
        self.assertIn("ctrl+alt+r", d["keys"]["next_tab"])
        self.assertIn("focus_pane_up", d["keys"])                     # akcja, której użytkownik nie miał: dopisana
        self.assertEqual(d["ui"], {"confirm_close": True})
        self.assertEqual(kh.scal(raz, frag)[0], raz, "drugie scalenie zmienia config")
        po = tomllib.loads(kh.usun(raz, frag))
        self.assertEqual([c["key"] for c in po["keys"]["command"]], ["prefix+q"])
        self.assertEqual(po["keys"]["zoom"], "prefix+z")
        self.assertNotIn("focus_pane_up", po["keys"])
        self.assertEqual(po["theme"], {"name": "x"})

    def test_damaged_markers_and_odd_files_are_left_alone(self):
        """A lost end marker or a second pair must not cost the user the rest of the config."""
        kh = self.lib()
        with open(self.FRAG, encoding="utf-8") as f:
            good = kh.scal('[theme]\nname = "x"\n', f.read())[0]
        tail = '\n[ui]\nconfirm_close = true\n'
        cases = {"no end": good.replace(kh.MARK_END + "\n", "") + tail, "no start": good.replace(kh.MARK_BEGIN + "\n", "") + tail,
                 "twice": good + tail + kh.MARK_BEGIN + "\n" + kh.MARK_END + "\n",
                 "overlay without end": good + "\n" + kh.OVERLAY_BEGIN + tail, "not TOML": "[theme\n"}
        with tempfile.TemporaryDirectory() as d:
            cfg = os.path.join(d, "config.toml")
            for name, text in cases.items():
                for command in ("scal", "usun"):
                    with self.subTest(name, command=command):
                        with open(cfg, "w", encoding="utf-8") as f:
                            f.write(text)
                        r = subprocess.run([sys.executable, "-B", os.path.join(HERDR, "lib", "konfig_herdr.py"), command, cfg],
                                           capture_output=True, text=True, env=dict(os.environ, KONZOLETO_LANG="en"))
                        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                        self.assertIn("left as it is", r.stderr)
                        self.assertNotIn("Traceback", r.stderr)
                        with open(cfg, encoding="utf-8") as f:
                            self.assertEqual(f.read(), text)
                        self.assertEqual(os.listdir(d), ["config.toml"])

    def _run(self, command, cfg, *args):
        return subprocess.run([sys.executable, "-B", os.path.join(HERDR, "lib", "konfig_herdr.py"), command, cfg, *args],
                              capture_output=True, text=True, env=dict(os.environ, KONZOLETO_LANG="en"))

    def test_first_backup_stays_and_replaced_bindings_come_back(self):
        """Two merges and an uninstall: the config from before konzoleto is still there, and so is the user's own F9."""
        import tomllib
        mine = '# my own F9\n[[keys.command]]  # mine\nkey = "f9"\ntype = "shell"\ncommand = "my-tool"\n'
        old_copy = '[[keys.command]]\nkey = "f7"\ntype = "shell"\ncommand = "$HOME/.local/bin/herdr-nowe-okno"\n'
        original = '[theme]\nname = "x"\n\n%s\n%s' % (mine, old_copy)
        with tempfile.TemporaryDirectory() as d:
            cfg = os.path.join(d, "config.toml")

            def read(suffix=""):
                with open(cfg + suffix, encoding="utf-8") as f:
                    return f.read()

            with open(cfg, "w", encoding="utf-8") as f:
                f.write(original)
            os.chmod(cfg, 0o600)
            self.assertEqual(self._run("scal", cfg).returncode, 0)
            with open(cfg, "a", encoding="utf-8") as f:
                f.write("\n[ui]\nconfirm_close = true\n")
            overlay = os.path.join(d, "own.toml")
            with open(overlay, "w", encoding="utf-8") as f:
                f.write('[[keys.command]]\nkey = "alt+f9"\ntype = "shell"\ncommand = "true"\n')
            self.assertEqual(self._run("scal", cfg, "--overlay", overlay).returncode, 0)
            self.assertEqual(read(".bak-konzoleto-orig"), original)
            self.assertIn("konzoleto", read(".bak-konzoleto"))               # the last state, as before
            self.assertEqual(read(".konzoleto-replaced"), mine)               # not the old copy of our own block
            self.assertEqual(os.stat(cfg).st_mode & 0o777, 0o600)
            r = self._run("usun", cfg)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("your binding of f9 is back", r.stdout)
            data = tomllib.loads(read())
            self.assertEqual([(c["key"], c["command"]) for c in data["keys"]["command"]], [("f9", "my-tool")])
            self.assertEqual(data["ui"], {"confirm_close": True})
            self.assertIn("# my own F9", read())
            self.assertFalse(os.path.exists(cfg + ".konzoleto-replaced"))
            self.assertEqual(sorted(os.listdir(d)), ["config.toml", "config.toml.bak-konzoleto", "config.toml.bak-konzoleto-orig", "own.toml"])

    def test_unusual_but_valid_toml_is_merged_and_restored(self):
        """Indented headers, comments after them, spaces inside, arrays over many lines, brackets inside values."""
        import tomllib
        kh = self.lib()
        with open(self.FRAG, encoding="utf-8") as f:
            frag = f.read()
        user = "\n".join([
            "[ui.sidebar.spaces]", "rows = [", '  ["state_icon"],', '["workspace"]', "]", 'note = """', "[keys]", '"""', "",
            "  [ keys ]   # shortcuts", 'zoom = [', '  "prefix+z",  # mine', "]", "next_tab = [", '  "alt+n"', "]", "",
            "  [[ keys.command ]] # mine", '  key = "f9"', '  type = "shell"', '  command = "old"', ""])
        tomllib.loads(user)
        merged, removed = kh.scal(user, frag)
        self.assertEqual([key for key, _ in removed], ["f9"])
        data = tomllib.loads(merged)
        self.assertEqual(data["keys"]["zoom"], ["prefix+z", "ctrl+alt+z"])
        self.assertEqual(data["keys"]["next_tab"], ["alt+n", "ctrl+alt+r"])
        self.assertIn("# mine", merged)
        self.assertEqual(data["ui"], tomllib.loads(user)["ui"])
        self.assertEqual(kh.scal(merged, frag)[0], merged)
        self.assertEqual(kh.restore(kh.usun(merged, frag), removed[0][1])[0].split(), user.split())

    def test_unreadable_files_end_in_one_sentence(self):
        with tempfile.TemporaryDirectory() as d:
            cfg, overlay = os.path.join(d, "config.toml"), os.path.join(d, "own.toml")
            with open(cfg, "wb") as f:
                f.write(b'name = "\xff"\n')
            r = self._run("scal", cfg)
            self.assertEqual(r.returncode, 3)
            self.assertIn("cannot be read", r.stderr)
            self.assertNotIn("Traceback", r.stderr)
            os.unlink(cfg)
            for bad in ('keys = {command = [{key = "f1"}]}\n', "keys = 1\n", '[keys]\ncommand = "x"\n'):
                with open(overlay, "w", encoding="utf-8") as f:
                    f.write(bad)
                r = self._run("scal", cfg, "--overlay", overlay, "--dry-run")
                self.assertEqual(r.returncode, 0, bad + r.stderr)             # the repo's part goes in without it
                self.assertIn("overlay skipped", r.stderr)
                self.assertNotIn("Traceback", r.stderr)

    def test_update_header_with_a_comment(self):
        import importlib.util
        import tomllib
        spec = importlib.util.spec_from_file_location("aktualizacje_herdr", os.path.join(HERDR, "lib", "aktualizacje_herdr.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        text = '[theme]\nname = "x"\n\n  [update]  # updates\nchannel = "stable"\n'
        new, code = mod.wylacz(text)
        self.assertEqual(code, 0)
        self.assertEqual(tomllib.loads(new)["update"], {"channel": "stable", "version_check": False})
        self.assertEqual(mod.przywroc(new)[0], text)

    def test_pusty_config_i_inny_katalog_skryptow(self):
        import tomllib
        kh = self.lib()
        with open(self.FRAG, encoding="utf-8") as f:
            frag = f.read()
        tekst, _ = kh.scal("", frag, "/opt/k/bin")
        d = tomllib.loads(tekst)
        self.assertTrue(d["keys"]["command"])
        self.assertNotIn("$HOME/.local/bin/", tekst.split(kh.MARK_BEGIN, 1)[1])
        self.assertIn("/opt/k/bin/herdr-menu", tekst)


class OverlayAddons(unittest.TestCase):
    """Own additions in an overlay (<repo>/private and ~/.config/konzoleto): scripts from bin/ are linked next to the repo's
    ones and key bindings from config-pad.toml are merged into their own block; uninstalling takes both away. Everything runs
    in a temporary HOME with a stub `herdr`, so neither the real ~/.local/bin nor a running herdr server is touched."""

    FRAG = os.path.join(HERDR, "config-pad.toml")
    USER_CONFIG = '[theme]\nname = "x"\n\n[keys]\nprefix = "backtick"\n\n# mine\n[[keys.command]]\nkey = "prefix+q"\ntype = "shell"\ncommand = "true"\n'

    @staticmethod
    def _binding(key, command, comment="mine"):
        return '# %s\n[[keys.command]]\nkey = "%s"\ntype = "shell"\ncommand = "%s"\n' % (comment, key, command)

    def setUp(self):
        import importlib.util
        import tomllib
        spec = importlib.util.spec_from_file_location("konfig_herdr", os.path.join(HERDR, "lib", "konfig_herdr.py"))
        self.kh = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.kh)
        with open(self.FRAG, encoding="utf-8") as f:
            self.frag = f.read()
        self.repo_keys = [c["key"] for c in tomllib.loads(self.frag)["keys"]["command"]]
        self.taken = self.repo_keys[0]                        # a key the repo binds: an overlay may rebind it
        self.assertNotIn("alt+f9", self.repo_keys)

    def _commands(self, text):
        import tomllib
        commands = tomllib.loads(text)["keys"]["command"]
        keys = [c["key"] for c in commands]
        self.assertEqual(len(keys), len(set(keys)), "a key bound twice after merging")
        return {c["key"]: c["command"] for c in commands}

    def test_bindings_go_to_their_own_block_and_win(self):
        kh = self.kh
        lower = ("private/config-pad.toml", self._binding("alt+f9", "lower") + "\n" + self._binding(self.taken, "$HOME/.local/bin/mine"))
        upper = ("~/.config/konzoleto/config-pad.toml", self._binding("alt+f9", "upper"))
        merged, _ = kh.scal(self.USER_CONFIG, self.frag, None, [lower, upper])
        commands = self._commands(merged)
        self.assertEqual(commands["alt+f9"], "upper")                              # the later overlay wins
        self.assertEqual(commands[self.taken], "$HOME/.local/bin/mine")            # an overlay wins over the repo
        self.assertEqual(commands["prefix+q"], "true")                             # the user's own binding stays
        self.assertEqual(set(commands), set(self.repo_keys) | {"alt+f9", "prefix+q"})
        lines = merged.split("\n")
        begin = next(i for i, ln in enumerate(lines) if ln.startswith(kh.OVERLAY_PREFIX))
        self.assertGreater(begin, lines.index(kh.MARK_END))                        # after the repo's block
        own = "\n".join(lines[begin:lines.index(kh.OVERLAY_END)])
        self.assertIn('key = "alt+f9"', own)
        self.assertIn("# overlay: private/config-pad.toml", own)                   # says where each binding comes from
        repo_block = merged.split(kh.MARK_BEGIN, 1)[1].split(kh.MARK_END + "\n", 1)[0]
        self.assertNotIn('key = "%s"' % self.taken, repo_block)
        self.assertEqual(kh.scal(merged, self.frag, None, [lower, upper])[0], merged, "the second merge changes the config")
        # another target directory rewrites the overlay's commands too
        self.assertIn("/opt/k/bin/mine", kh.scal(self.USER_CONFIG, self.frag, "/opt/k/bin", [lower, upper])[0])

    def test_dropping_the_overlay_restores_the_repo_binding(self):
        kh = self.kh
        plain, _ = kh.scal(self.USER_CONFIG, self.frag)
        merged, _ = kh.scal(self.USER_CONFIG, self.frag, None, [("o", self._binding(self.taken, "mine"))])
        self.assertNotEqual(merged, plain)
        self.assertEqual(kh.scal(merged, self.frag)[0], plain)                     # the overlay file is gone: back to the repo's state
        self.assertEqual(kh.usun(merged, self.frag), kh.usun(plain, self.frag))    # uninstall removes both blocks
        self.assertNotIn("konzoleto", kh.usun(merged, self.frag))
        self.assertEqual(self._commands(kh.usun(merged, self.frag)), {"prefix+q": "true"})

    def test_overlay_without_bindings_changes_nothing(self):
        kh = self.kh
        plain, _ = kh.scal(self.USER_CONFIG, self.frag)
        self.assertEqual(kh.scal(self.USER_CONFIG, self.frag, None, [("o", "# nothing yet\n")])[0], plain)
        self.assertNotIn(kh.OVERLAY_PREFIX, plain)

    def test_overlay_may_hold_only_key_commands(self):
        kh = self.kh
        for bad in ('[ui]\nconfirm_close = true\n', '[keys]\nzoom = "alt+z"\n', '[[keys.command]]\ntype = "shell"\n', "[[keys.command\n"):
            with self.assertRaises(ValueError, msg=bad):
                kh.overlay_commands([("bad", bad)])

    # --- installer -----------------------------------------------------------------------------------------------------------
    def _installer(self, tmp, *args, **extra):
        stubs = os.path.join(tmp, "stubs")
        if not os.path.isdir(stubs):
            os.makedirs(stubs)
            with open(os.path.join(stubs, "herdr"), "w") as f:        # never the real herdr: no reload of a live server
                f.write('#!/bin/sh\necho "herdr $*" >> "%s"\nexit 1\n' % os.path.join(tmp, "herdr.log"))
            os.chmod(os.path.join(stubs, "herdr"), 0o755)
        env = {"PATH": stubs + ":/usr/local/bin:/usr/bin:/bin", "HOME": os.path.join(tmp, "home"), "LANG": "C.UTF-8",
               "KONZOLETO_LANG": "en", "KONZOLETO_BEZ_ZALEZNOSCI": "1", "KONZOLETO_PRIVATE_DIR": os.path.join(tmp, "overlay")}
        env.update(extra)
        return subprocess.run(["bash", os.path.join(HERDR, "install.sh"), *args], env=env, capture_output=True, text=True, timeout=60)

    @staticmethod
    def _script(path, body="#!/bin/sh\necho addon\n"):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(body)
        os.chmod(path, 0o755)

    def test_installer_links_overlay_scripts_and_merges_bindings(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, overlay = os.path.join(tmp, "home"), os.path.join(tmp, "overlay")
            cfg, bindir = os.path.join(home, ".config", "konzoleto"), os.path.join(home, ".local", "bin")
            herdr_cfg = os.path.join(home, ".config", "herdr", "config.toml")
            self._script(os.path.join(overlay, "bin", "herdr-my-addon"))
            self._script(os.path.join(overlay, "bin", "herdr-only-private"),
                         '#!/usr/bin/env bash\n. "$(dirname "$(readlink -f "$0")")/../lib/sciezki.sh"\nkonzoleto_plik kimi-mapa.tsv\n')
            self._script(os.path.join(overlay, "bin", "herdr-menu"))             # replaces a script of the repo
            self._script(os.path.join(cfg, "bin", "herdr-my-addon"))             # ~/.config wins over private
            with open(os.path.join(overlay, "config-pad.toml"), "w") as f:
                f.write(self._binding("alt+f9", "$HOME/.local/bin/herdr-only-private"))
            with open(os.path.join(cfg, "config-pad.toml"), "w") as f:
                f.write(self._binding("alt+f10", "$HOME/.local/bin/herdr-my-addon"))
            os.makedirs(os.path.dirname(herdr_cfg))
            with open(herdr_cfg, "w") as f:
                f.write(self.USER_CONFIG)

            dry = self._installer(tmp, "--dry-run")
            self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
            self.assertFalse(os.path.exists(bindir))
            self.assertFalse(os.path.lexists(os.path.join(overlay, "lib")))
            with open(herdr_cfg) as f:
                self.assertEqual(f.read(), self.USER_CONFIG)

            r = self._installer(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            link = lambda n: os.path.realpath(os.path.join(bindir, n))
            self.assertEqual(link("herdr-my-addon"), os.path.join(cfg, "bin", "herdr-my-addon"))
            self.assertEqual(link("herdr-only-private"), os.path.join(overlay, "bin", "herdr-only-private"))
            self.assertEqual(link("herdr-menu"), os.path.join(overlay, "bin", "herdr-menu"))
            self.assertEqual(link("herdr-kolo"), os.path.join(HERDR, "bin", "herdr-kolo"))
            self.assertIn("replaces the script from the repo", r.stdout)
            for n in os.listdir(os.path.join(HERDR, "bin")):
                if os.path.isfile(os.path.join(HERDR, "bin", n)):
                    self.assertTrue(os.path.islink(os.path.join(bindir, n)), n)
            # the overlay script finds the libraries like a script of the repo, and they resolve data from the same overlay
            self.assertEqual(os.path.realpath(os.path.join(overlay, "lib")), os.path.join(HERDR, "lib"))
            out = subprocess.run([os.path.join(bindir, "herdr-only-private")], capture_output=True, text=True,
                                 env={"PATH": os.environ["PATH"], "HOME": home, "KONZOLETO_PRIVATE_DIR": overlay})
            self.assertEqual(out.stdout.strip(), os.path.join(HERDR, "kimi-mapa.tsv"), out.stderr)
            with open(herdr_cfg) as f:
                commands = self._commands(f.read())
            self.assertEqual(commands["alt+f9"], "$HOME/.local/bin/herdr-only-private")
            self.assertEqual(commands["alt+f10"], "$HOME/.local/bin/herdr-my-addon")
            self.assertEqual(commands["prefix+q"], "true")
            again = self._installer(tmp)
            self.assertIn("new 0, relinked 0", again.stdout)
            self.assertIn("config unchanged", again.stdout)                            # the config: nothing to merge the second time

            # a script deleted from the overlay: its link goes away, the repo's script comes back under that name
            os.remove(os.path.join(overlay, "bin", "herdr-menu"))
            os.remove(os.path.join(overlay, "bin", "herdr-only-private"))
            r = self._installer(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(link("herdr-menu"), os.path.join(HERDR, "bin", "herdr-menu"))
            self.assertFalse(os.path.lexists(os.path.join(bindir, "herdr-only-private")))

            foreign = os.path.join(bindir, "not-ours")
            os.symlink("/nonexistent/elsewhere", foreign)                       # a dangling link of somebody else stays
            u = self._installer(tmp, "--uninstall")
            self.assertEqual(u.returncode, 0, u.stdout + u.stderr)
            self.assertEqual(os.listdir(bindir), ["not-ours"])
            with open(herdr_cfg) as f:
                left = f.read()
            self.assertNotIn("konzoleto", left)
            self.assertEqual(self._commands(left), {"prefix+q": "true"})
            self.assertFalse(os.path.lexists(os.path.join(cfg, "lib")))
            self.assertFalse(os.path.lexists(os.path.join(overlay, "lib")))
            self.assertTrue(os.path.isfile(os.path.join(cfg, "bin", "herdr-my-addon")))      # the overlay itself is never deleted
            self.assertTrue(os.path.isfile(os.path.join(cfg, "config-pad.toml")))
            with open(os.path.join(tmp, "herdr.log")) as f:                    # the stub answered „no server”: no reload asked
                self.assertNotIn("reload-config", f.read())

    def test_bad_overlay_is_skipped_and_the_rest_installed(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, overlay = os.path.join(tmp, "home"), os.path.join(tmp, "overlay")
            os.makedirs(overlay)
            with open(os.path.join(overlay, "config-pad.toml"), "w") as f:
                f.write("[ui]\nconfirm_close = true\n")
            r = self._installer(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("overlay skipped", r.stderr)
            with open(os.path.join(home, ".config", "herdr", "config.toml")) as f:
                tekst = f.read()
            self.assertEqual(set(self._commands(tekst)), set(self.repo_keys))
            self.assertNotIn(self.kh.OVERLAY_PREFIX, tekst)

    def test_without_an_overlay_nothing_changes(self):
        """A clone without any overlay (the public release): the same links and the same config as before overlays existed."""
        with tempfile.TemporaryDirectory() as tmp:
            home = os.path.join(tmp, "home")
            r = self._installer(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("overlay", r.stdout + r.stderr)
            bindir = os.path.join(home, ".local", "bin")
            expected = sorted(n for n in os.listdir(os.path.join(HERDR, "bin")) if os.path.isfile(os.path.join(HERDR, "bin", n)))
            self.assertEqual(sorted(os.listdir(bindir)), expected)
            with open(os.path.join(home, ".config", "herdr", "config.toml")) as f:
                self.assertEqual(f.read(), self.kh.scal("", self.frag)[0])
            self.assertFalse(os.path.exists(os.path.join(home, ".config", "konzoleto")))


# --- instalator Decka (TASK-27, TASK-28, TASK-29): atrapy kwriteconfig6/pgrep/pkill/konsole, HOME w katalogu tymczasowym ---
KONSOLE_DECK = os.path.join(ROOT, "konsole-deck")


class InstalatorKonsoleDeck(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.d = Deck(self.tmp)
        # kwriteconfig6 zapisuje wywołania; pgrep/pkill udają Konsole (plik konsole-dziala = działa) i też zapisują
        self.d.atrapa("kwriteconfig6", 'echo "kwriteconfig6 $*" >> "$ATRAPY_LOG"; case "$*" in *${PSUJ:-@@@}*) exit 1;; esac')
        self.d.atrapa("pgrep", 'case "$*" in *SteamLaunch*) [ -f "$ATRAPY/gra" ] ;; *konsole*) [ -f "$ATRAPY/konsole-dziala" ] ;; '
                               '*steam*) echo 4242 ;; *) exit 1 ;; esac')
        self.d.atrapa("pkill", 'echo "pkill $*" >> "$ATRAPY_LOG"; rm -f "$ATRAPY/konsole-dziala"')
        self.konsole = os.path.join(self.d.atrapy, "konsole-dziala")

    def tearDown(self):
        if os.path.exists(self.konsole):
            os.remove(self.konsole)   # pomocnik odłożonego czyszczenia kończy się, gdy Konsole „znika”
        time.sleep(0.2)
        self._tmp.cleanup()

    def inst(self, **extra):
        extra.setdefault("SHELL", "/usr/bin/fish")
        extra.setdefault("KONZOLETO_BEZ_UKLADU", "1")
        extra.setdefault("KONZOLETO_KROK_CZEKANIA", "0.05")
        return subprocess.run(["bash", os.path.join(KONSOLE_DECK, "install.sh")], env=self.d.env(**extra),
                              capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)

    def zainstalowane(self, *sciezka):
        return os.path.exists(os.path.join(self.d.home, *sciezka))

    def test_brak_kwriteconfig6_konczy_przed_zmianami(self):
        if shutil.which("kwriteconfig6") and not os.path.exists(os.path.join(self.d.atrapy, "kwriteconfig6")):
            self.skipTest("prawdziwy kwriteconfig6 w PATH")
        self.d.atrapa("kwriteconfig6", None)
        if shutil.which("kwriteconfig6", path=os.environ.get("PATH", "")):
            self.skipTest("prawdziwy kwriteconfig6 w PATH")
        r = self.inst()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("brakuje: kwriteconfig6", r.stderr)
        self.assertIn("jak doinstalować", r.stderr)
        self.assertFalse(self.zainstalowane(".local", "share", "konsole", "Deck.profile"), "zmiana przed sprawdzeniem narzędzi")
        self.assertFalse(self.zainstalowane(".local", "state", "steamdeck"))
        self.assertEqual(self.d.wywolania().count("kwriteconfig6"), 0)

    def test_uruchomione_z_konsole_nie_zabija_jej(self):
        open(self.konsole, "w").close()
        r = self.inst(KONSOLE_VERSION="25.04.3")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        log = self.d.wywolania()
        self.assertNotIn("pkill", log)
        self.assertIn("nie zamykam jej", r.stdout)
        self.assertIn("Zamknij WSZYSTKIE okna Konsole", r.stdout)
        # kroki po zabijaniu (dawniej ginęły razem z terminalem) się wykonały
        self.assertTrue(self.zainstalowane(".local", "share", "kxmlgui5", "konsole", "konsoleui.rc"))
        self.assertTrue(self.zainstalowane(".local", "bin", "frapo.py"))
        # zapisany układ okna nie jest kasowany, dopóki Konsole działa…
        time.sleep(0.5)
        self.assertNotIn("konsolestaterc", self.d.wywolania())
        # …a po jej zamknięciu czyści go odłączony pomocnik
        os.remove(self.konsole)
        for _ in range(100):
            if "konsolestaterc" in self.d.wywolania():
                break
            time.sleep(0.05)
        self.assertRegex(self.d.wywolania(), r"konsolestaterc --group MainWindow --key State --delete")

    def test_spoza_konsole_zamyka_okna_jak_dawniej(self):
        open(self.konsole, "w").close()
        r = self.inst()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        log = self.d.wywolania()
        self.assertIn("pkill -xu deck konsole", log)
        self.assertIn("konsolestaterc --group MainWindow --key State --delete", log)
        self.assertNotIn("nie zamykam jej", r.stdout)

    def test_inna_wersja_konsole_pomija_kxmlgui(self):
        self.d.atrapa("konsole", 'echo "konsole 24.12.1"')
        r = self.inst()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("pomijam krok „paski narzędzi”", r.stderr)
        self.assertFalse(self.zainstalowane(".local", "share", "kxmlgui5", "konsole", "konsoleui.rc"))
        self.assertTrue(self.zainstalowane(".local", "share", "konsole", "Deck.profile"), "reszta ustawień ma się zainstalować")
        # every listed version installs the bars (the patch number does not count)
        for version in ("25.04.9", "26.04.3", "26.04.0"):
            with self.subTest(version=version):
                rc = os.path.join(self.d.home, ".local/share/kxmlgui5/konsole/konsoleui.rc")
                if os.path.exists(rc):
                    os.remove(rc)
                self.d.atrapa("konsole", 'echo "konsole %s"' % version)
                r = self.inst()
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertNotIn("pomijam krok", r.stderr)
                self.assertTrue(os.path.exists(rc))

    def test_blad_w_polowie_mowi_co_zrobione_i_uninstall_przywraca(self):
        r = self.inst(PSUJ="TabBarVisibility")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("przerwana w kroku „ustawienia Konsole (konsolerc)”", r.stderr)
        self.assertIn("profil i schematy kolorów", r.stderr)
        self.assertIn("uninstall.sh", r.stderr)
        self.assertTrue(self.zainstalowane(".local", "share", "konsole", "Deck.profile"))
        u = self.d.run(["bash", os.path.join(KONSOLE_DECK, "uninstall.sh")])
        self.assertIn("Przywrócono", u.stdout)
        self.assertFalse(self.zainstalowane(".local", "share", "konsole", "Deck.profile"))
        self.assertFalse(self.zainstalowane(".local", "state", "steamdeck", "konsole-deck"))


def _fake_steam(home, shortcuts=True):
    """Udawany Steam z jednym kontem 1001 i dwoma cudzymi skrótami; zwraca ścieżkę shortcuts.vdf."""
    sys.path.insert(0, os.path.join(ROOT, "wspolne"))
    sys.path.insert(0, STEAM_INPUT)
    import vdf
    import skrot_herdr
    cfg = os.path.join(home, ".local", "share", "Steam", "userdata", "1001", "config")
    os.makedirs(cfg)
    os.makedirs(os.path.join(home, ".local", "share", "Steam", "steamapps", "common", "Steam Controller Configs", "1001", "config"))
    path = os.path.join(cfg, "shortcuts.vdf")
    if shortcuts:
        items = [skrot_herdr.entry(0, -1234, "", "Cudza gra", '"/opt/gra"', '"/opt/"', "--x"),
                 skrot_herdr.entry(7, -4321, "/ikona.png", "Inna aplikacja", '"/usr/bin/inna"', '"/usr/bin/"')]
        with open(path, "wb") as f:
            f.write(vdf.bdumps([[0x00, "shortcuts", items]]))
    return path


class SkrotKonsole(unittest.TestCase):
    """TASK-28: skrót non-Steam „konzoleto” — za zgodą, idempotentny, cudze skróty bez zmian, układ przypisany.
    (Zmiana nazwy dawnego skrótu „Konsole”: tests/test_shortcut_rename.py.)"""
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = Deck(self._tmp.name)
        self.d.atrapa("pgrep", 'case "$*" in *SteamLaunch*) exit 1 ;; *konsole*) exit 1 ;; *steam*) [ -f "$ATRAPY/steam-dziala" ] && echo 4242 ;; *) exit 1 ;; esac')
        self.vdf = _fake_steam(self.d.home)
        self.skrot = os.path.join(STEAM_INPUT, "skrot_konsole.py")
        self.zamiar = os.path.join(self.d.stan, "skrot-konsole")

    def tearDown(self):
        self._tmp.cleanup()

    def py(self, *args, check=True):
        return self.d.run([sys.executable, "-B", self.skrot, *args], check=check)

    def inst(self, **extra):
        extra.setdefault("SHELL", "/usr/bin/fish")
        extra.setdefault("KONZOLETO_BEZ_UKLADU", "1")
        return subprocess.run(["bash", os.path.join(KONSOLE_DECK, "install.sh")], env=self.d.env(**extra),
                              capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)

    def bajty(self):
        with open(self.vdf, "rb") as f:
            return f.read()

    def przypisz_uklad(self):
        cfg = os.path.join(self.d.home, ".local", "share", "Steam", "steamapps", "common", "Steam Controller Configs", "1001", "config")
        os.makedirs(os.path.join(cfg, "konzoleto"))
        with open(os.path.join(cfg, "konzoleto", "controller_neptune.vdf"), "w") as f:
            f.write('"controller_mappings"\n{\n}\n')
        with open(os.path.join(cfg, "configset_controller_neptune.vdf"), "w") as f:
            f.write('"controller_config"\n{\n\t"konzoleto"\n\t{\n\t\t"autosave"\t\t"1"\n\t}\n}\n')

    def test_bez_zgody_nic_nie_zmienia(self):
        przed = self.bajty()
        r = self.inst()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.zamiar))
        self.assertEqual(self.bajty(), przed)
        self.assertIn("nie został dodany", r.stdout)
        self.assertIn("KONZOLETO_SKROT=1", r.stdout)   # jak dodać później
        r = self.inst(KONZOLETO_SKROT="0")
        self.assertFalse(os.path.exists(self.zamiar))

    def test_zgoda_zapisuje_zamiar_a_steama_nie_rusza(self):
        przed = self.bajty()
        for _ in range(2):   # drugi przebieg nie dubluje
            r = self.inst(KONZOLETO_SKROT="1")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(os.path.exists(self.zamiar))
            self.assertIn("powstanie przy najbliższym restarcie Steama", r.stdout)
        self.assertEqual(self.bajty(), przed, "instalator nie zapisuje shortcuts.vdf (robi to restart Steama)")
        self.assertNotIn("steam -shutdown", self.d.wywolania())

    def test_zgoda_z_pliku(self):
        os.makedirs(os.path.join(self.d.home, ".config", "konzoleto"))
        open(os.path.join(self.d.home, ".config", "konzoleto", "skrot-konsole"), "w").close()
        self.assertEqual(self.inst().returncode, 0)
        self.assertTrue(os.path.exists(self.zamiar))

    def test_dodaj_jest_idempotentne_i_zachowuje_cudze_bajt_w_bajt(self):
        przed = self.bajty()
        self.assertEqual(self.py("stan").stdout.strip(), "brak")
        self.py("dodaj")
        po = self.bajty()
        self.assertTrue(po.startswith(przed[:-2]), "cudze skróty muszą zostać bajt w bajt")
        self.assertEqual(po.count(b"\x01AppName\x00konzoleto\x00"), 1)
        self.assertEqual(po.count(b"\x01AppName\x00Cudza gra\x00"), 1)
        with open(self.vdf + ".konzoleto-bak", "rb") as f:
            self.assertEqual(f.read(), przed)
        self.assertIn("już jest", self.py("dodaj").stdout)
        self.assertEqual(self.bajty(), po, "drugi przebieg niczego nie zmienia")
        # nowy skrót dostaje wolny numer (cudze mają 0 i 7)
        self.assertIn(b"\x008\x00", po)

    def test_dodaj_odmawia_gdy_steam_dziala(self):
        open(os.path.join(self.d.atrapy, "steam-dziala"), "w").close()
        przed = self.bajty()
        r = self.py("dodaj", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.bajty(), przed)

    def test_dodaj_tworzy_plik_gdy_konto_nie_ma_skrotow(self):
        os.remove(self.vdf)
        self.py("dodaj")
        self.assertEqual(self.py("stan").stdout.strip(), "bez-ukladu")

    def test_stan_weryfikuje_przypisanie_ukladu(self):
        self.assertEqual(self.py("stan").stdout.strip(), "brak")
        self.py("dodaj")
        self.assertEqual(self.py("stan").stdout.strip(), "bez-ukladu")
        self.przypisz_uklad()
        self.assertEqual(self.py("stan").stdout.strip(), "gotowy")
        self.assertIn("jest w Steamie z przypisanym układem", self.inst(KONZOLETO_SKROT="1").stdout)
        self.assertFalse(os.path.exists(self.zamiar), "gotowy skrót nie potrzebuje zamiaru")

    def test_brak_steama(self):
        shutil.rmtree(os.path.join(self.d.home, ".local", "share", "Steam"))
        self.assertEqual(self.py("stan").stdout.strip(), "brak-steama")
        r = self.inst(KONZOLETO_SKROT="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.zamiar))
        self.assertIn("brak ~/.local/share/Steam/userdata", r.stdout)

    def test_zamiar_wymusza_zastosowanie_ukladu_ktory_sie_nie_zmienil(self):
        """Układ aktualny + zamiar skrótu → uklad.sh uzbraja usługę i stosuje go w bezpiecznej chwili; znacznik zostaje do skrótu."""
        repo = os.path.join(self.d.home, "repo")
        uklad = _kopia_repo(repo)
        self.d.domyslne["KONZOLETO_STEAM_ZGODA"] = "restart"
        zast = os.path.join(self.d.home, "zastosowane")
        stosuj = f"bash -c 'echo raz >> {zast}'"
        open(os.path.join(self.d.atrapy, "steam-dziala"), "w").close()   # bezczynny() wymaga procesu steam (≥ 60 s)
        def uk(*a):
            return self.d.run(["bash", uklad, *a], KONZOLETO_UKLAD_STOSUJ=stosuj, KONZOLETO_UKLAD_KROK="0.05").stdout.strip()
        uk("po-aktualizacji")
        with open(os.path.join(self.d.atrapy, "stan-xprop"), "w") as f:
            f.write("GAMESCOPE_FOCUSABLE_APPS(CARDINAL) = 769\n")
        self.d.run(["bash", os.path.join(self.d.docel, "uklad.sh"), "czekaj"], KONZOLETO_UKLAD_STOSUJ=stosuj, KONZOLETO_UKLAD_KROK="0.05")
        self.assertEqual(uk("stan"), "aktualny")
        self.assertIn("bez zmian", uk("po-aktualizacji"))
        uk("skrot-zamiar")
        self.assertEqual(uk("stan"), "brak", "zamiar bez uzbrojonej usługi to nie „aktualny”")
        self.assertIn("będzie gotowy po tym samym restarcie", uk("po-aktualizacji"))
        self.assertEqual(uk("stan"), "czeka")
        self.d.run(["bash", os.path.join(self.d.docel, "uklad.sh"), "czekaj"], KONZOLETO_UKLAD_STOSUJ=stosuj, KONZOLETO_UKLAD_KROK="0.05")
        with open(zast) as f:
            self.assertEqual(len(f.read().split()), 2, "układ stosowany drugi raz, bo czekał skrót")
        # apply-on-deck.sh zdejmuje znacznik dopiero, gdy skrót jest gotowy (tu sztuczne stosuj tego nie robi)
        self.assertTrue(os.path.exists(self.zamiar))


# --- zależności (TASK-29): PATH tylko z atrap i kilku narzędzi systemowych, żeby „brak” był naprawdę brakiem ---
class Zaleznosci(unittest.TestCase):
    NARZEDZIA = ("grep", "cut", "basename", "id", "getent", "cat", "dirname", "readlink", "sed", "tr", "head", "env", "mkdir", "ln", "rm", "cmp", "mv", "wc", "find")

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.bin = os.path.join(self.tmp, "bin")
        self.sys = os.path.join(self.tmp, "sys")
        os.makedirs(self.bin)
        os.makedirs(self.sys)
        for n in self.NARZEDZIA:
            p = shutil.which(n)
            if p:
                os.symlink(p, os.path.join(self.sys, n))
        self.bash = shutil.which("bash")
        for n in ("tmux", "xprop", "xdotool", "kwriteconfig6", "kreadconfig6", "python3", "systemctl", "fc-list",
                  "update-desktop-database", "fish", "jq", "herdr", "backlog", "claude", "gh", "systemd-run"):
            self.atrapa(n)
        self.atrapa("arecord", 'echo "card 0: Deck"')

    def tearDown(self):
        self._tmp.cleanup()

    def atrapa(self, n, kod=":"):
        f = os.path.join(self.bin, n)
        with open(f, "w") as fh:
            fh.write("#!/bin/sh\n" + kod + "\n")
        os.chmod(f, 0o755)

    def bez(self, *nazwy):
        for n in nazwy:
            os.remove(os.path.join(self.bin, n))

    def env(self, **extra):
        e = {"PATH": self.bin + ":" + self.sys, "HOME": self.tmp, "SHELL": "/usr/bin/fish", "LANG": "C.UTF-8",
             "KONZOLETO_LANG": "pl"}
        e.update(extra)
        return e

    def lib(self, kod, **extra):
        return subprocess.run([self.bash, "-c", f'. "{ROOT}/wspolne/zaleznosci.sh"; {kod}'], env=self.env(**extra),
                              capture_output=True, text=True, timeout=30)

    def test_wszystko_na_miejscu_cisza(self):
        for profil in ("deck", "konsole-deck", "host", "salto", "rado"):
            r = self.lib(f"zal_sprawdz {profil}; echo kod=$?")
            self.assertEqual((r.stdout.strip(), r.stderr), ("kod=0", ""), profil)
        self.assertIn("wszystkie na miejscu", self.lib("zal_status deck").stdout)

    def test_pad_daemons_need_only_their_own_programs(self):
        self.bez("tmux", "kwriteconfig6", "fish", "xdotool")
        r = self.lib("zal_sprawdz salto; echo kod=$?")              # xdotool is only recommended for salto
        self.assertIn("kod=0", r.stdout)
        self.assertIn("xdotool", r.stdout + r.stderr)
        r = self.lib("zal_sprawdz rado; echo kod=$?")               # …and required for rado
        self.assertIn("kod=1", r.stdout)
        self.assertIn("brakuje: xdotool — potrzebne do: rado:", r.stderr)
        self.bez("xprop")
        self.assertIn("kod=1", self.lib("zal_sprawdz salto; echo kod=$?").stdout)

    def test_brak_wymaganych_przerywa_z_lista(self):
        self.bez("xdotool", "tmux")
        r = self.lib("zal_sprawdz deck; echo kod=$?")
        self.assertIn("kod=1", r.stdout)
        self.assertIn("brakuje: xdotool — potrzebne do:", r.stderr)
        self.assertIn("brakuje: tmux — potrzebne do:", r.stderr)
        self.assertIn("jak doinstalować:", r.stderr)
        self.assertIn("nic nie zostało zmienione", r.stderr)
        st = self.lib("zal_status deck").stdout
        self.assertIn("brakuje wymaganych: tmux, xdotool", st)   # kolejność jak w tabeli: tmux, xprop, xdotool

    def test_steamos_podpowiada_pacmana_a_nic_nie_uruchamia(self):
        self.bez("tmux")
        osr = os.path.join(self.tmp, "os-release")
        with open(osr, "w") as f:
            f.write("ID=steamos\n")
        r = self.lib("zal_sprawdz deck", KONZOLETO_OS_RELEASE=osr)
        self.assertIn("sudo steamos-readonly disable && sudo pacman -S --needed tmux", r.stderr)   # tylko tekst: atrapa pacmana nie istnieje, nic się nie wykonało

    def test_zalecane_tylko_ostrzegaja(self):
        self.bez("fish")
        r = self.lib("zal_sprawdz deck; echo kod=$?")
        self.assertIn("kod=0", r.stdout)
        self.assertIn("brakuje: fish", r.stderr)
        self.assertIn("schowek OSC 52", r.stderr)
        self.assertNotIn("nic nie zostało zmienione", r.stderr)
        # fish is there, the login shell is another one
        self.atrapa("fish")
        r = self.lib("zal_sprawdz deck; echo kod=$?", SHELL="/bin/bash")
        self.assertIn("kod=0", r.stdout)
        self.assertNotIn("domyślną powłoką", r.stderr)   # bash starts tmux from ~/.bashrc
        r = self.lib("zal_sprawdz deck; echo kod=$?", SHELL="/bin/zsh")
        self.assertIn("domyślną powłoką jest „/bin/zsh”", r.stderr)
        # brak mikrofonu
        self.bez("arecord")
        r = self.lib("zal_sprawdz deck; echo kod=$?")
        self.assertIn("kod=0", r.stdout)
        self.assertIn("brakuje: mikrofon", r.stderr)

    def test_host(self):
        self.bez("jq", "backlog", "gh")
        r = self.lib("zal_sprawdz host; echo kod=$?")
        self.assertIn("kod=1", r.stdout)
        self.assertIn("brakuje: jq — potrzebne do:", r.stderr)
        self.assertIn("herdr-zadania", r.stderr)   # które popupy przestaną działać bez backlog
        self.assertIn("brakuje: gh — potrzebne do: herdr-nowy-projekt", r.stderr)

    def test_herdr_outside_path(self):
        # SteamOS has no ~/.local/bin in PATH; konzoleto starts herdr from there anyway
        self.bez("herdr")
        self.assertIn("brakuje: herdr", self.lib("zal_sprawdz host").stderr)
        self.assertNotIn("brakuje: herdr", self.lib("ZAL_HERDR_COMES=1 zal_sprawdz host").stderr)
        bindir = os.path.join(self.tmp, "local-bin")
        os.makedirs(bindir)
        herdr = os.path.join(bindir, "herdr")
        with open(herdr, "w") as f:
            f.write("#!/bin/sh\n")
        os.chmod(herdr, 0o755)
        r = self.lib("zal_sprawdz host; herdr_path", KONZOLETO_BIN=bindir)
        self.assertNotIn("brakuje: herdr", r.stderr)
        self.assertEqual(r.stdout.strip(), herdr)

    def test_herdr_install_przerywa_przed_zmianami(self):
        self.bez("jq")
        bindir = os.path.join(self.tmp, "binlink")
        r = subprocess.run([self.bash, os.path.join(HERDR, "install.sh")], env=self.env(KONZOLETO_BIN=bindir),
                           capture_output=True, text=True, timeout=30)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("brakuje: jq", r.stderr)
        self.assertFalse(os.path.exists(bindir), "nic nie może powstać przed sprawdzeniem zależności")
        # odinstalowanie nie jest blokowane brakiem zależności
        r = subprocess.run([self.bash, os.path.join(HERDR, "install.sh"), "--uninstall"],
                           env=self.env(KONZOLETO_BIN=bindir, KONZOLETO_BEZ_CONFIGU="1"), capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_install_deck_przerywa_przed_zmianami(self):
        self.bez("xdotool")
        r = subprocess.run([self.bash, os.path.join(ROOT, "install.sh"), "deck", "--force"], env=self.env(),
                           capture_output=True, text=True, timeout=30)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("brakuje: xdotool", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, ".local")), "nic nie może powstać przed sprawdzeniem")

    def test_nakladka_butiko_przerywa_przed_zmianami(self):
        self.bez("tmux")
        r = subprocess.run([self.bash, os.path.join(ROOT, "butiko", "nakladka.sh")],
                           env=self.env(BUTIKO_APP_ID="menuo-deck", BUTIKO_APP_DIR=ROOT),
                           capture_output=True, text=True, timeout=30)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("brakuje: tmux", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, ".config")), "wpisy Butiko nie mogą powstać przed sprawdzeniem")

    def test_status_pokazuje_zaleznosci(self):
        self.bez("xdotool")
        r = subprocess.run([self.bash, os.path.join(ROOT, "install.sh"), "status"], env=self.env(),
                           capture_output=True, text=True, timeout=30)
        self.assertIn("zależności (deck): brakuje wymaganych: xdotool", r.stdout)
        self.assertIn("zależności (host)", r.stdout)

    def test_bez_zaleznosci_na_zyczenie(self):
        self.bez("xdotool")
        r = self.lib("zal_sprawdz deck; echo kod=$?", KONZOLETO_BEZ_ZALEZNOSCI="1")
        self.assertEqual((r.stdout.strip(), r.stderr), ("kod=0", ""))


class Urzadzenia(unittest.TestCase):
    """herdr-urzadzenie: adresy urządzeń z tabeli poza repo (urzadzenia.tsv), nie z kodu; nieznane urządzenie = profil ogólny."""

    CONFIG = "sidebar_width = 10\n[ui.sidebar.spaces]\nrows = []\nrow_gap = 1\n"
    PROFILE = ("mac\t21\t[[\"workspace\"]]\t1\treset\n"
               "deck\t27\t[[\"state_icon\"]]\t0\ttlo\n")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        t = self.tmp.name
        self.home = os.path.join(t, "home"); os.makedirs(self.home)
        self.cfg = os.path.join(t, "config.toml")
        self.stan = os.path.join(t, "stan")
        self.profile = os.path.join(t, "profile.tsv")
        self.adresy = os.path.join(t, "urzadzenia.tsv")
        fake = os.path.join(t, "bin"); os.makedirs(fake)
        with open(os.path.join(fake, "herdr"), "w") as f:  # atrapa: nic nie dotyka prawdziwego serwera herdr
            f.write("#!/bin/sh\nexit 0\n")
        os.chmod(os.path.join(fake, "herdr"), 0o755)
        self.fake = fake
        for sciezka, tresc in ((self.cfg, self.CONFIG), (self.profile, self.PROFILE),
                               (self.adresy, "# komentarz\n192.0.2.20\tdeck\n192.0.2.10\tmac\n")):
            with open(sciezka, "w") as f:
                f.write(tresc)

    def _uruchom(self, *args, tabela_adresow=True, **env_extra):
        env = {"PATH": self.fake + ":" + os.environ["PATH"], "HOME": self.home, "HERDR_CFG": self.cfg,
               "HERDR_URZADZENIE_STAN": self.stan, "HERDR_PROFILE_TSV": self.profile}
        if tabela_adresow:
            env["HERDR_URZADZENIA_TSV"] = self.adresy
        env.update(env_extra)
        return subprocess.run(["bash", os.path.join(HERDR, "bin", "herdr-urzadzenie"), *args], env=env,
                              capture_output=True, text=True)

    def _stan(self):
        with open(self.stan) as f:
            return f.read()

    def _cfg(self):
        with open(self.cfg) as f:
            return f.read()

    def test_adres_z_tabeli_daje_nazwe_i_profil(self):
        r = self._uruchom(SSH_CONNECTION="192.0.2.20 50000 192.0.2.1 22")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self._stan(), "deck")
        self.assertIn("sidebar_width = 27", self._cfg())

    def test_inny_adres_z_tabeli(self):
        self._uruchom(SSH_CONNECTION="192.0.2.10 50000 192.0.2.1 22")
        self.assertEqual(self._stan(), "mac")
        self.assertIn("sidebar_width = 21", self._cfg())

    def test_zmienna_wygrywa_z_adresem(self):
        self._uruchom(SSH_CONNECTION="192.0.2.20 1 2 3", LC_URZADZENIE="mac")
        self.assertEqual(self._stan(), "mac")

    def test_nieznany_adres_to_profil_ogolny_bez_zmian_configu(self):
        r = self._uruchom(SSH_CONNECTION="203.0.113.7 50000 192.0.2.1 22")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self._stan(), "ogolne")
        self.assertEqual(self._cfg(), self.CONFIG)

    def test_wiersz_ogolne_w_profilach_jest_stosowany(self):
        with open(self.profile, "a") as f:
            f.write("ogolne\t33\t[[\"workspace\"]]\t1\t\n")
        self._uruchom(SSH_CONNECTION="203.0.113.7 1 2 3")
        self.assertIn("sidebar_width = 33", self._cfg())

    def test_bez_tabeli_adresow_dziala_zmienna_a_adres_to_ogolne(self):
        r = self._uruchom(tabela_adresow=False, SSH_CONNECTION="192.0.2.20 1 2 3", LC_URZADZENIE="deck")
        self.assertEqual((r.returncode, self._stan()), (0, "deck"))
        r = self._uruchom(tabela_adresow=False, SSH_CONNECTION="192.0.2.20 1 2 3")
        self.assertEqual((r.returncode, self._stan()), (0, "ogolne"))

    def test_repo_nie_niesie_adresow_tailnetu(self):
        wzorzec = __import__("re").compile(r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d+\.\d+\b|tail[0-9a-f]+\.ts\.net")
        pliki = [os.path.join(HERDR, n) for n in os.listdir(HERDR) if os.path.isfile(os.path.join(HERDR, n))]
        pliki += _skrypty(os.path.join(HERDR, "bin")) + _skrypty(os.path.join(HERDR, "lib"))
        for f in pliki:
            if f.endswith(".pyc"):
                continue
            with open(f, encoding="utf-8", errors="replace") as fh:
                self.assertIsNone(wzorzec.search(fh.read()), f"{f}: adres tailnetu w repo")

    def test_przyklad_ma_adresy_dokumentacyjne(self):
        with open(os.path.join(HERDR, "urzadzenia.przyklad.tsv"), encoding="utf-8") as f:
            wiersze = [l.rstrip("\n").split("\t") for l in f if l.strip() and not l.startswith("#")]
        self.assertTrue(wiersze)
        for w in wiersze:
            self.assertEqual(len(w), 2, w)
            self.assertTrue(w[0].startswith("192.0.2."), w)


# words that must not appear in the neutral defaults: the author's skills, tools, hosts and directories
_AUTHOR_ONLY = ("dirigez", "decidez", "delegez", "/ux", "sypian", "tail", "100.", "projekti", "tiket", "porhomo",
                "retumilo", "sforna", "cc-migruj", "himalaya", "convo", "dumpado", "utensili", "aparati")
_DEFAULT_DATA = ("menu.tsv", "menu.en.tsv", "skroty.tsv", "skroty.en.tsv", "menu-ikony.tsv", "kimi-mapa.tsv",
                 "project-categories.tsv", "agents.tsv")


def _menu_rows(path):
    with open(path, encoding="utf-8") as f:
        return [l.rstrip("\n").split("\t") for l in f if l.strip() and not l.startswith("#")]


class DefaultMenu(unittest.TestCase):
    """herdr/menu.tsv: the neutral default list (no prompts or skills of the author), complete for herdr-menu and the wheels:
    a fresh user without any overlay gets a working menu, wheels, shortcuts and icons."""
    MENU = os.path.join(HERDR, "menu.tsv")

    def _wiersze(self):
        return _menu_rows(self.MENU)

    def test_format_wierszy(self):
        wiersze = self._wiersze()
        self.assertGreaterEqual(len([w for w in wiersze if w[0] == "menu"]), 5)
        for w in wiersze:
            self.assertIn(len(w), (3, 4), w)
            self.assertIn(w[0], ("menu", "koło"), w)
            self.assertTrue(w[1] and w[2], w)
        with open(self.MENU, encoding="utf-8") as f:
            self.assertIn("#! ukryte koło\n", f.read(), "the wheel tab must stay out of the menu under B")

    def test_wheel_sets_fit_the_grid(self):
        zestawy = {}
        for w in self._wiersze():
            if w[0] == "koło":
                zestawy.setdefault(w[1], []).append(w)
        self.assertEqual({n.partition("+")[0] for n in zestawy}, {"prompty", "komendy", "praca", "sesja"})   # opened by the layout
        self.assertEqual({n for n in zestawy if "+" in n}, {"prompty+X", "prompty+Y", "komendy+X", "komendy+Y"})
        for nazwa in ("prompty+X", "prompty+Y"):
            self.assertEqual(len([w for w in zestawy[nazwa] if w[2] != "-"]), 8, nazwa)
        for nazwa, pola in zestawy.items():
            self.assertLessEqual(len(pola), 8, nazwa)
            for w in pola:
                if w[2] != "-":
                    self.assertRegex(w[2], r"^\S/\S+ \S", "%s: label is not „glyph/emoji caption”: %r" % (nazwa, w[2]))
        for nazwa in ("praca", "sesja"):       # opened by a stick with a chord: only ↑ → ↓ ← are reachable without the D-pad
            self.assertTrue(all(w[2] != "-" for w in zestawy[nazwa][0::2]), nazwa)

    def test_akcje_herdr_istnieja_w_herdr_menu(self):
        with open(os.path.join(HERDR, "bin", "herdr-menu"), encoding="utf-8") as f:
            kod = f.read()
        for w in self._wiersze():
            if len(w) == 4 and w[3].startswith("herdr:"):
                nazwa = w[3][len("herdr:"):]
                self.assertRegex(kod, r"(?m)^\s+(?:[a-z_|]*\|)?%s(?:\|[a-z_|]*)?\)" % nazwa, f"brak akcji {nazwa} w herdr-menu")

    def test_bez_rzeczy_autora(self):
        for nazwa in _DEFAULT_DATA:
            with open(os.path.join(HERDR, nazwa), encoding="utf-8") as f:
                tresc = f.read().lower()
            for zakazane in _AUTHOR_ONLY:
                self.assertNotIn(zakazane, tresc, nazwa)

    def test_siatka_wczytuje_liste(self):
        r = subprocess.run([sys.executable, os.path.join(HERDR, "bin", "herdr-menu-siatka"), self.MENU, "--tsv"],
                           capture_output=True, text=True, env={"PATH": os.environ["PATH"], "HOME": tempfile.gettempdir()})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("herdr:new_project", r.stdout)
        self.assertNotIn("koło", r.stdout)

    def test_every_item_has_an_icon_and_no_icon_is_stale(self):
        with open(os.path.join(HERDR, "menu-ikony.tsv"), encoding="utf-8") as f:
            ikony = {l.split("\t")[0] for l in f if l.strip() and not l.startswith("#")}
        uzyte = set()
        for menu, _ in DEFAULT_LISTS:
            for w in _menu_rows(menu):
                if w[0] != "menu" or w[2] == "-":
                    continue
                akcja = (w[3] if len(w) == 4 else w[2]).removeprefix("herdr:")
                self.assertIn(akcja, ikony, "%s: no icon for „%s”" % (os.path.basename(menu), w[2]))
                uzyte.add(akcja)
        uzyte |= {p + w[4][1:] for w in _menu_rows(os.path.join(HERDR, "skills-menu.tsv")) if w[1] == "menu"
                  for p in ("/", "/konzoleto-")}                         # optional skills
        self.assertEqual(ikony - uzyte, set(), "icons without a menu item")

    def test_first_prompt_and_shortcuts_resolve_without_an_overlay(self):
        """herdr-menu pierwszy (Y tap) and herdr-menu skrot N read the defaults in the user's language."""
        for lang, pierwszy, skrot in (("pl", "kontynuuj", "podsumuj"), ("en", "continue", "summarize")):
            with tempfile.TemporaryDirectory() as home:
                env = {"PATH": os.environ["PATH"], "HOME": home, "KONZOLETO_LANG": lang, "KONZOLETO_PRIVATE_DIR": NO_OVERLAY}
                kod = ('. "$1/lib/sciezki.sh"\n'
                       "awk -F'\\t' '$1 == \"menu\" && $2 == \"prompty\" && $3 != \"-\" && !/^#/ { print $NF; exit }' \"$(konzoleto_menu_list)\"\n"
                       "awk -F'\\t' '!/^#/ && $1 == 3 { print $2; exit }' \"$(konzoleto_skroty_tsv)\"\n")
                r = subprocess.run(["bash", "-c", kod, "_", HERDR], env=env, capture_output=True, text=True, check=True)
                self.assertEqual(r.stdout.split("\n")[:2], [pierwszy, skrot])

    @needs_private
    def test_private_overlay_is_what_the_author_gets(self):
        """In the author's clone the overlay level answers for every file it holds (nothing falls through to the defaults)."""
        with tempfile.TemporaryDirectory() as home:
            env = {"PATH": os.environ["PATH"], "HOME": home}
            for funkcja, nazwa in (("konzoleto_menu_list", "menu.tsv"), ("konzoleto_skroty_tsv", "skroty.tsv"),
                                   ("konzoleto_kimi_mapa", "kimi-mapa.tsv")):
                r = subprocess.run(["bash", "-c", f'. "{HERDR}/lib/sciezki.sh"; {funkcja}'], env=env, capture_output=True, text=True)
                self.assertEqual(r.stdout.strip(), os.path.join(PRIVATE, nazwa))
        for w in _menu_rows(os.path.join(PRIVATE, "menu.tsv")):
            self.assertIn(len(w), (3, 4), w)


class Doctor(unittest.TestCase):
    """install.sh doctor (TASK-17): kontrole z wynikami OK/UWAGA/BŁĄD/nie dotyczy, kod wyjścia i anonimowy raport.
    Udawany Deck: tymczasowy HOME, atrapy systemctl/fc-list/arecord/id/konsole/herdr/hostname w PATH, pliki Steama i hidraw w tmp."""

    UZYTKOWNIK = "tester_xyz"
    HOST = "tajny-host-42"
    IP = "192.0.2.77"
    MAC = "aa:bb:cc:dd:ee:ff"
    NARZEDZIA = ("bash", "grep", "sed", "cut", "tr", "head", "cat", "dirname", "readlink", "basename", "mkdir", "date", "sort",
                 "wc", "find", "awk", "paste", "timeout", "uname", "git", "sha256sum", "getent", "env", "rm", "cmp", "ls", "tail")

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = os.path.realpath(self._tmp.name)
        self.home = os.path.join(self.tmp, "dom")
        self.bin = os.path.join(self.tmp, "bin")
        self.sys = os.path.join(self.tmp, "sys")
        self.sd = os.path.join(self.tmp, "systemd")     # stany usług: <nazwa>.enabled / <nazwa>.active
        self.steam = os.path.join(self.tmp, "Steam")
        self.hid = os.path.join(self.tmp, "dev")
        self.binlink = os.path.join(self.tmp, "binlink")
        for d in (self.home, self.bin, self.sys, self.sd, self.hid, self.binlink,
                  os.path.join(self.steam, "package"), os.path.join(self.steam, "steamui")):
            os.makedirs(d)
        for n in self.NARZEDZIA:
            p = shutil.which(n)
            if p:
                os.symlink(p, os.path.join(self.sys, n))
        # system SteamOS, profil Konsole (znacznik Decka), flaga zdalnego debugowania, manifest klienta, załatany plik klawiatury
        self.os_release = os.path.join(self.tmp, "os-release")
        self.zapisz(self.os_release, 'ID=steamos\nVERSION_ID=3.7.8\nVARIANT_ID=steamdeck\nBUILD_ID=20251110.1\nPRETTY_NAME="SteamOS"\n')
        self.zapisz(os.path.join(self.home, ".local/share/konsole/Deck.profile"), "[General]\n")
        self.zapisz(os.path.join(self.steam, ".cef-enable-remote-debugging"), "")
        self.zapisz(os.path.join(self.steam, "package/steam_client_publicbeta_ubuntu12.manifest"), '"version"\t\t"1764000000"\n')
        self.js = os.path.join(self.steam, "steamui/chunk~abc.js")
        self.zapisz(self.js, "x;SendClientPasteCommand(){K(101,!0)}")
        self.zapisz(os.path.join(self.hid, "hidraw0"), "")
        self.zapisz(os.path.join(self.home, ".config/konzoleto/urzadzenia.tsv"), f"# komentarz\n{self.IP}\tmac\n{self.IP}\tdeck\n")
        for u in ("konzoleto-uklad", "frapo", "salto", "rado"):
            self.usluga(u, "enabled", "active")
        # skrypty herdr-* podlinkowane do osobnego katalogu
        for f in os.listdir(os.path.join(HERDR, "bin")):
            os.symlink(os.path.join(HERDR, "bin", f), os.path.join(self.binlink, f))
        with open(os.path.join(ROOT, "konsole-deck/kxmlgui/KONSOLE_WERSJA")) as f:
            wersja = f.read().split()[0]
        for n in ("tmux", "xprop", "xdotool", "kwriteconfig6", "kreadconfig6", "python3", "fc-list", "update-desktop-database",
                  "fish", "jq", "backlog", "claude", "gh", "systemd-run"):
            self.atrapa(n)
        self.atrapa("fc-list", 'echo "FantasqueSansM Nerd Font Mono"')
        self.atrapa("arecord", 'echo "card 0: Deck"')
        self.atrapa("konsole", f'echo "konsole {wersja}"')
        self.atrapa("herdr", 'case "$1" in --version) echo "herdr 9.9.9";; esac')
        self.atrapa("id", f'case "$1" in -nG) echo "{self.UZYTKOWNIK} input wheel";; -un) echo {self.UZYTKOWNIK};; -u) echo 1000;; esac')
        self.atrapa("hostname", f"echo {self.HOST}")
        os.remove(os.path.join(self.bin, "python3"))
        os.symlink(sys.executable, os.path.join(self.bin, "python3"))   # stan łatek liczy apply_neptune.py
        self.zgoda_plik = os.path.join(self.home, ".config/konzoleto/zgoda-steam")
        self.zapisz(self.zgoda_plik, "debug=tak\nlatki=tak\nrestart=tak\n")
        self.atrapa("systemctl", f"""[ "$1" = --user ] && shift
D="{self.sd}"
case "$1" in
  show-environment) exit 0 ;;
  is-enabled) n=${{2%.service}}; [ -f "$D/$n.enabled" ] && cat "$D/$n.enabled" || exit 1 ;;
  is-active)  n=${{2%.service}}; if [ -f "$D/$n.active" ]; then cat "$D/$n.active"; else echo inactive; exit 3; fi ;;
esac""")
        # układ pada „aktualny”: skrót plików układu zapisany jako zastosowany
        sk = subprocess.run(["bash", os.path.join(STEAM_INPUT, "uklad.sh"), "skrot"], capture_output=True, text=True, env=self.env()).stdout.strip()
        self.zapisz(os.path.join(self.home, ".local/state/steamdeck/konsole-deck-uklad/zastosowany"), sk + "\n")

    def tearDown(self):
        self._tmp.cleanup()

    @staticmethod
    def zapisz(sciezka, tresc):
        os.makedirs(os.path.dirname(sciezka), exist_ok=True)
        with open(sciezka, "w") as f:
            f.write(tresc)

    def atrapa(self, n, kod=":"):
        self.zapisz(os.path.join(self.bin, n), "#!/bin/sh\n" + kod + "\n")
        os.chmod(os.path.join(self.bin, n), 0o755)

    def usluga(self, n, enabled="enabled", active="active"):
        for rozszerzenie, wartosc in (("enabled", enabled), ("active", active)):
            f = os.path.join(self.sd, f"{n}.{rozszerzenie}")
            if wartosc is None:
                if os.path.exists(f):
                    os.remove(f)
            else:
                self.zapisz(f, wartosc + "\n")

    def env(self, **extra):
        e = {"PATH": self.bin + ":" + self.sys, "HOME": self.home, "USER": self.UZYTKOWNIK, "SHELL": "/usr/bin/fish",
             "LANG": "C.UTF-8", "KONZOLETO_LANG": "pl", "KONZOLETO_OS_RELEASE": self.os_release, "KONZOLETO_STEAM_DIR": self.steam,
             "KONZOLETO_HIDRAW_GLOB": os.path.join(self.hid, "hidraw*"), "KONZOLETO_BIN": self.binlink}
        e.update(extra)
        return e

    def doctor(self, *args, **extra):
        return subprocess.run(["bash", os.path.join(ROOT, "install.sh"), "doctor", *args], env=self.env(**extra),
                              capture_output=True, text=True, timeout=60)

    def test_wszystko_ok_kod_0(self):
        r = self.doctor()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # 1 × nie dotyczy: „tryb (skąd herdr): nie wybrano” (TASK-13; bez pliku trybu zachowanie domyślne)
        self.assertIn("Podsumowanie: 19 OK, 0 UWAGA, 0 BŁĄD, 1 nie dotyczy.", r.stdout)
        self.assertIn("[OK] zgoda na zmiany w Steamie: debugowanie CEF: tak, łatki: tak, restart: tak", r.stdout)
        self.assertIn("[OK] łatki Steama: nałożone", r.stdout)
        self.assertNotIn("[BŁĄD]", r.stdout)
        self.assertIn("[OK] usługa frapo:", r.stdout)
        with open(os.path.join(ROOT, "VERSION")) as f:
            self.assertIn("[OK] wersja konzoleto: " + f.read().strip(), r.stdout)
        self.assertIn("SteamOS 3.7.8 (wariant steamdeck, build 20251110.1)", r.stdout)

    def test_brak_uslugi_frapo_to_blad_i_kod_1(self):
        self.usluga("frapo", None, None)
        r = self.doctor()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("[BŁĄD] usługa frapo: nie jest zainstalowana", r.stdout)
        self.assertIn("co zrobić: uruchom bash install.sh deck", r.stdout)

    def test_nieaktywny_frapo_to_uwaga_kod_0(self):
        self.usluga("frapo", "enabled", "inactive")
        r = self.doctor()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("[UWAGA] usługa frapo:", r.stdout)
        self.assertIn("systemctl --user restart frapo.service", r.stdout)

    def test_uklad_bez_zadania_jest_ok_a_wylaczony_uwaga(self):
        self.usluga("konzoleto-uklad", "enabled", "inactive")
        self.assertIn("[OK] usługa konzoleto-uklad:", self.doctor().stdout)
        self.usluga("konzoleto-uklad", "disabled", "inactive")
        self.assertIn("[UWAGA] usługa konzoleto-uklad:", self.doctor().stdout)

    def test_demon_pada_bez_uslugi_to_uwaga_a_spoza_repo_nie_dotyczy(self):
        self.usluga("salto", None, None)
        self.usluga("yuntilo", None, None)
        r = self.doctor(KONZOLETO_DEMONY_ZEW="yuntilo")
        self.assertEqual(r.returncode, 0)
        self.assertIn("[UWAGA] usługa salto:", r.stdout)            # from this repo (daemons/), installed separately
        self.assertIn("[nie dotyczy] usługa yuntilo:", r.stdout)    # a daemon from outside this repo

    def test_demon_pada_ma_zrodlo_instalacji(self):
        """Whose installation a pad daemon is: this repo's (its state lists the file) or another source's."""
        self.zapisz(os.path.join(self.home, ".local/bin/salto.py"), "x\n")
        self.zapisz(os.path.join(self.home, ".local/bin/rado.py"), "x\n")
        self.zapisz(os.path.join(self.home, ".local/state/steamdeck/salto/pliki"), os.path.join(self.home, ".local/bin/salto.py") + "\n")
        r = self.doctor()
        self.assertRegex(r.stdout, r"usługa salto: działa \(enabled\) — .* \[źródło: to repo\]")
        self.assertRegex(r.stdout, r"usługa rado: działa \(enabled\) — .* \[źródło: inna instalacja, nie konzoleto\]")
        self.zapisz(self.zgoda_plik, "debug=nie\nlatki=tak\nrestart=tak\n")
        self.assertIn("bez zgody „debug” nie mówi Steamowi, która aplikacja jest na wierzchu", self.doctor().stdout)
        en = self.doctor(KONZOLETO_LANG="en").stdout
        self.assertIn("[source: this repo]", en)
        self.assertIn("[source: another installation, not konzoleto]", en)

    def test_brak_wymaganej_zaleznosci_to_blad(self):
        os.remove(os.path.join(self.bin, "xdotool"))
        r = self.doctor()
        self.assertEqual(r.returncode, 1)
        self.assertIn("[BŁĄD] zależności (deck): brakuje wymaganych: xdotool", r.stdout)

    def test_zalecane_to_tylko_uwaga(self):
        os.remove(os.path.join(self.bin, "gh"))
        r = self.doctor()
        self.assertEqual(r.returncode, 0)
        self.assertIn("[UWAGA] zależności (host): brakuje zalecanych: gh", r.stdout)

    def test_cofnieta_latka_steama_to_uwaga(self):
        self.zapisz(self.js, "x;SendClientPasteCommand(){c(25,!0)}")   # czysty build bez sygnatury łatki
        self.zapisz(self.js + ".konsole-bak", "x;SendClientPasteCommand(){c(25,!0)}")   # kopia = łatka kiedyś była
        r = self.doctor()
        self.assertEqual(r.returncode, 0)
        self.assertIn("[UWAGA] łatki Steama: cofnięte", r.stdout)
        self.assertIn("uruchom aktualizację konzoleto", r.stdout)
        self.assertIn("uklad.sh teraz", r.stdout)
        self.zapisz(self.zgoda_plik, "debug=tak\nlatki=nie\nrestart=tak\n")
        self.assertIn("bez zgody na łatki nie nałożę ich ponownie", self.doctor().stdout)

    def test_latki_bez_zgody_i_nigdy_nakladane_to_nie_dotyczy(self):
        self.zapisz(self.js, "x;SendClientPasteCommand(){c(25,!0)}")
        self.zapisz(self.zgoda_plik, "debug=tak\nlatki=nie\nrestart=tak\n")
        self.assertIn("[nie dotyczy] łatki Steama: nie nałożone (bez zgody", self.doctor().stdout)
        self.zapisz(self.zgoda_plik, "debug=tak\nlatki=tak\nrestart=tak\n")
        self.assertIn("[UWAGA] łatki Steama: jeszcze nie nałożone", self.doctor().stdout)

    def test_zgoda_brak_decyzji_frapo_i_flaga(self):
        os.remove(self.zgoda_plik)
        os.remove(os.path.join(self.steam, ".cef-enable-remote-debugging"))
        self.usluga("frapo", "disabled", "inactive")
        r = self.doctor()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("[UWAGA] zgoda na zmiany w Steamie: debugowanie CEF: brak decyzji (= nie)", r.stdout)
        self.assertIn("co zrobić: zdecyduj: bash install.sh steam-zgoda", r.stdout)
        self.assertIn("[nie dotyczy] usługa frapo: wyłączona — bez zgody", r.stdout)
        self.assertIn("[OK] Steam: klient 1764000000, zdalne debugowanie CEF wyłączone (bez zgody", r.stdout)
        # instalacja sprzed zgód (kopie łatek są, pliku zgody nie ma): doctor tylko mówi o migracji, niczego nie zapisuje
        self.zapisz(os.path.join(self.steam, ".cef-enable-remote-debugging"), "")
        self.assertNotIn("instalacja sprzed zgód", self.doctor().stdout)
        self.zapisz(os.path.join(self.steam, "controller_base", "basicui_neptune.vdf.konsole-bak"), "x")
        self.assertIn("instalacja sprzed zgód", self.doctor().stdout)
        self.assertFalse(os.path.exists(self.zgoda_plik))

    def test_uklad_czeka_bez_zgody_na_restart(self):
        self.zapisz(os.path.join(self.home, ".local/state/steamdeck/konsole-deck-uklad/zastosowany"), "inny\n")
        self.zapisz(os.path.join(self.home, ".local/state/steamdeck/konsole-deck-uklad/czeka"), "x\n")
        docel = os.path.join(self.home, ".config/konsole-deck/steam-input")
        shutil.copytree(STEAM_INPUT, docel, ignore=shutil.ignore_patterns("__pycache__", "proba"), dirs_exist_ok=True)
        shutil.copy(os.path.join(ROOT, "wspolne", "vdf.py"), docel)
        self.zapisz(self.zgoda_plik, "debug=tak\nlatki=tak\nrestart=nie\n")
        r = self.doctor()
        self.assertIn("[UWAGA] układ pada (Steam Input): nowy układ czeka na restart Steama", r.stdout)
        self.assertIn("bez zgody na samoczynny restart Steama", r.stdout)

    def test_brak_flagi_debugowania_to_uwaga(self):
        os.remove(os.path.join(self.steam, ".cef-enable-remote-debugging"))
        self.assertIn("[UWAGA] Steam:", self.doctor().stdout)

    def test_inna_wersja_konsole_to_uwaga(self):
        self.atrapa("konsole", 'echo "konsole 99.01.0"')
        r = self.doctor()
        self.assertIn("[UWAGA] Konsole: 99.01.0, a kopie pasków kxmlgui są pod", r.stdout)

    def test_hidraw_bez_dostepu_i_bez_grupy_to_uwaga(self):
        if os.geteuid() == 0:
            self.skipTest("root czyta wszystko")
        os.chmod(os.path.join(self.hid, "hidraw0"), 0)
        self.atrapa("id", 'case "$1" in -nG) echo "wheel";; -un) echo tester_xyz;; -u) echo 1000;; esac')
        r = self.doctor()
        self.assertIn("[UWAGA] grupa input i hidraw: odczyt hidraw: 0 z 1 urządzeń; grupa input: nie", r.stdout)
        self.assertIn("usermod -aG input", r.stdout)

    def test_brak_mikrofonu_i_czcionki_na_decku_to_uwagi(self):
        self.atrapa("arecord", "exit 0")
        self.atrapa("fc-list", "echo Dejavu")
        r = self.doctor()
        self.assertEqual(r.returncode, 0)
        self.assertIn("[UWAGA] mikrofon:", r.stdout)
        self.assertIn("[UWAGA] czcionka: brak czcionki FantasqueSansM Nerd Font Mono", r.stdout)

    def test_poza_deckiem_nie_dotyczy_zamiast_bledow(self):
        os.remove(os.path.join(self.home, ".local/share/konsole/Deck.profile"))
        self.zapisz(self.os_release, 'ID=ubuntu\nPRETTY_NAME="Ubuntu 24.04"\n')
        for n in ("systemctl", "fc-list", "arecord", "konsole", "herdr", "jq", "tmux", "xdotool", "xprop"):
            os.remove(os.path.join(self.bin, n))
        for f in os.listdir(self.binlink):
            os.remove(os.path.join(self.binlink, f))
        shutil.rmtree(self.steam)
        r = self.doctor(KONZOLETO_HIDRAW_GLOB=os.path.join(self.hid, "brak*"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("[BŁĄD]", r.stdout)
        self.assertNotIn("[UWAGA]", r.stdout)
        self.assertIn("[nie dotyczy] system: Ubuntu 24.04 (to nie SteamOS)", r.stdout)
        self.assertIn("[nie dotyczy] usługi systemd użytkownika: to nie Deck", r.stdout)
        self.assertIn("[nie dotyczy] herdr:", r.stdout)
        self.assertEqual(r.stderr, "")

    def test_raport_jest_anonimowy_i_zapisany(self):
        # wycieki „po drodze”: ścieżka domowa w katalogu skryptów herdr (KONZOLETO_BIN w HOME), adres i nazwa hosta w wartościach
        bin_w_domu = os.path.join(self.home, ".local", "bin")
        os.makedirs(bin_w_domu)
        for f in os.listdir(self.binlink):
            os.symlink(os.path.join(HERDR, "bin", f), os.path.join(bin_w_domu, f))
        self.zapisz(self.os_release, f'ID=steamos\nVERSION_ID=3.7.8\nVARIANT_ID=steamdeck\nBUILD_ID={self.HOST}-{self.IP}\n')
        r = self.doctor("--raport", KONZOLETO_BIN=bin_w_domu)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        zapisany = os.path.join(self.home, ".local/state/konzoleto/doctor-raport.md")
        self.assertTrue(os.path.isfile(zapisany))
        with open(zapisany) as f:
            self.assertEqual(f.read(), r.stdout)
        for tajne in (self.UZYTKOWNIK, self.HOST, self.IP, self.home, self.tmp, self.MAC):
            self.assertNotIn(tajne, r.stdout + r.stderr, tajne)
        self.assertTrue(r.stdout.startswith("Przejrzyj przed wysłaniem"), r.stdout[:80])
        self.assertIn("```", r.stdout)
        self.assertIn("podlinkowanych do ~/.local/bin", r.stdout)      # ścieżka domowa → ~
        self.assertIn("tabela urzadzenia.tsv: deck, mac (adresy ukryte)", r.stdout)   # nazwy urządzeń tak, adresów nie
        self.assertIn("[OK] usługa frapo:", r.stdout)

    def test_raport_nie_wpuszcza_ustawien_ani_konfigow(self):
        self.zapisz(os.path.join(self.home, ".config/konzoleto/app.env"), "APP_HOSTS=sekret.example:1234\nTOKEN=abcdef\n")
        r = self.doctor("--raport")
        self.assertNotIn("sekret.example", r.stdout)
        self.assertNotIn("abcdef", r.stdout)

    def test_anonimizacja_wprost(self):
        wejscie = (f"ssh {self.UZYTKOWNIK}@{self.IP} {self.home}/x host={self.HOST} mac {self.MAC} fe80:0:0:1:2:3:4:5 "
                   f"token=abc123 api_key: zzz konsole-deck deck {self.UZYTKOWNIK}{self.UZYTKOWNIK}")
        r = subprocess.run(["bash", "-c", f'. "{ROOT}/wspolne/doctor.sh"; _doc_anon'], input=wejscie, env=self.env(),
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        for tajne in (self.IP, self.home, self.HOST, self.MAC, "abc123", "zzz", "fe80"):
            self.assertNotIn(tajne, r.stdout, tajne)
        self.assertIn("<user>@<ukryte> ~/x host=<host> mac <ukryte>", r.stdout)
        self.assertIn("konsole-deck deck", r.stdout)                  # zwykłe słowa bez zmian
        # krótka nazwa użytkownika („bob”) jest maskowana tylko jako całe słowo
        r = subprocess.run(["bash", "-c", f'. "{ROOT}/wspolne/doctor.sh"; _doc_anon'], input="bob bobsled bob-x bob",
                           env=self.env(USER="bob"), capture_output=True, text=True, timeout=30)
        self.assertEqual(r.stdout.strip(), "<user> bobsled bob-x <user>")

    SSH_HOST = "moj-serwer.example.org"
    SSH_USER = "jan"

    def tryb_ssh(self, stderr):
        """Tryb ssh z blokiem konzoleto w ~/.ssh/config i atrapą ssh, która zawsze zawodzi z podanym stderr."""
        self.zapisz(os.path.join(self.home, ".config/konzoleto/tryb"), "ssh\n")
        self.zapisz(os.path.join(self.home, ".ssh/config"),
                    "Host inny\n    HostName inny.example.net\n\n"
                    "# >>> konzoleto: połączenie z hostem herdr\nHost konzoleto-host\n"
                    f"    HostName {self.SSH_HOST}\n    User {self.SSH_USER}\n    IdentitiesOnly yes\n# <<< konzoleto\n")
        self.atrapa("ssh", f"echo '{stderr}' >&2; exit 255")

    def test_raport_nie_wpuszcza_danych_z_bledu_ssh(self):
        przypadki = [
            ("ssh: connect to host moj-serwer.example.org port 22: Connection refused", "jest nieosiągalny"),
            ("jan@moj-serwer.example.org: Permission denied (publickey).", "odmówił logowania kluczem"),
            ("ssh: Could not resolve hostname moj-serwer: Name or service not known", "jest nieosiągalny"),
            ("ssh: dziwny błąd u jan@moj-serwer.example.org 203.0.113.9", "szczegóły: uruchom `ssh konzoleto-host true` ręcznie"),
        ]
        for stderr, kategoria in przypadki:
            with self.subTest(stderr=stderr):
                self.tryb_ssh(stderr)
                r = self.doctor("--raport")
                out = r.stdout + r.stderr
                self.assertIn("[BŁĄD] host herdr:", r.stdout)
                self.assertIn(kategoria, r.stdout)
                for tajne in ("moj-serwer", "example.org", "example.net", "jan", "203.0.113", "inny.example"):
                    self.assertNotIn(tajne, out, tajne)
                self.assertIsNone(re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b", out), out)   # żaden adres IP
                # wersje i nazwy plików w raporcie bez zmian
                self.assertIn("SteamOS 3.7.8 (wariant steamdeck, build 20251110.1)", r.stdout)
                self.assertIn("urzadzenia.tsv", r.stdout)

    def test_raport_wersje_i_system_bez_zmian(self):
        self.zapisz(self.os_release, 'ID=ubuntu\nVERSION_ID="24.04"\nPRETTY_NAME="Ubuntu 24.04"\n')
        self.tryb_ssh("ssh: connect to host moj-serwer.example.org port 22: Connection refused")
        r = self.doctor("--raport")
        self.assertIn("Ubuntu 24.04", r.stdout)
        wejscie = "ssh host: konsole 25.04.3, herdr 0.2.19, Ubuntu 24.04 install.sh doctor-raport.md"
        a = subprocess.run(["bash", "-c", f'. "{ROOT}/wspolne/doctor.sh"; _doc_anon'], input=wejscie, env=self.env(),
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(a.stdout.strip(), wejscie)

    def test_anon_maskuje_blok_ssh_adres_uzytkownika_i_domeny(self):
        self.tryb_ssh("x")
        wejscie = ("ssh: connect to host moj-serwer.example.org port 22\n"
                   "jan@moj-serwer: Permission denied\n"
                   "Could not resolve hostname moj-serwer\n"
                   "mail bob.kowalski@poczta.example.com i host obcy.example.pl z nazwy\n"
                   "wersja 25.04.3 w wierszu ssh 0.2.19")
        a = subprocess.run(["bash", "-c", f'. "{ROOT}/wspolne/doctor.sh"; _doc_anon'], input=wejscie, env=self.env(),
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(a.returncode, 0, a.stderr)
        for tajne in ("moj-serwer", "example.org", "jan", "kowalski", "poczta", "obcy.example"):
            self.assertNotIn(tajne, a.stdout, tajne)
        self.assertIn("<user>@<host>: Permission denied", a.stdout)
        self.assertIn("host <host> z nazwy", a.stdout)
        self.assertIn("wersja 25.04.3 w wierszu ssh 0.2.19", a.stdout)

    def test_tryb_zwykly_pokazuje_szczegol_bledu_ssh(self):
        self.tryb_ssh("ssh: dziwny błąd u moj-serwer")
        r = self.doctor()
        self.assertIn("połączenie z konzoleto-host się nie udało: ssh: dziwny błąd u moj-serwer", r.stdout)
        self.tryb_ssh("ssh: connect to host moj-serwer.example.org port 22: Connection refused")
        self.assertIn("host konzoleto-host jest nieosiągalny", self.doctor().stdout)

    def test_nieznana_opcja_kod_2(self):
        r = self.doctor("--nie-ma")
        self.assertEqual(r.returncode, 2)
        self.assertIn("nieznana opcja", r.stderr)

    def test_doctor_nic_nie_zmienia(self):
        przed = sorted(os.path.relpath(os.path.join(d, n), self.home) for d, _, fs in os.walk(self.home) for n in fs)
        self.doctor()
        po = sorted(os.path.relpath(os.path.join(d, n), self.home) for d, _, fs in os.walk(self.home) for n in fs)
        self.assertEqual(przed, po)


class JezykKomunikatow(unittest.TestCase):
    """Komunikaty instalatorów po polsku i angielsku (wspolne/jezyk.sh): wybór języka, fallback i komplet tłumaczeń."""

    # środowisko jak w Zaleznosci: atrapy poleceń + okrojony PATH (KONZOLETO_LANG=pl domyślnie, testy je nadpisują)
    NARZEDZIA = Zaleznosci.NARZEDZIA
    setUp = Zaleznosci.setUp
    tearDown = Zaleznosci.tearDown
    atrapa = Zaleznosci.atrapa
    bez = Zaleznosci.bez
    env = Zaleznosci.env
    lib = Zaleznosci.lib

    PLIKI = ("install.sh", "bootstrap.sh", "herdr/install.sh", "butiko/nakladka.sh", "butiko/wpisy.sh",
             "konsole-deck/install.sh", "konsole-deck/uninstall.sh", "konsole-deck/steam-input/uklad.sh",
             "menuo-deck/install.sh", "menuo-deck/uninstall.sh", "wspolne/kopia.sh", "wspolne/zaleznosci.sh",
             "wspolne/doctor.sh", "wspolne/zgoda.sh", "wspolne/tryb.sh", "wspolne/czcionka.sh", "wspolne/theme.sh",
             "wspolne/summary.sh", "menuo-deck/start.sh", "wspolne/daemon.sh", "wspolne/uninstaller.sh",
             "wspolne/first_run.sh")

    def jezyk(self, **extra):
        r = self.lib('echo "$KONZOLETO_JEZYK"', **extra)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_wybor_jezyka_ze_zmiennych(self):
        przypadki = [
            ({"KONZOLETO_LANG": "en"}, "en"),
            ({"KONZOLETO_LANG": "pl"}, "pl"),
            ({"KONZOLETO_LANG": "pl_PL.UTF-8", "LANG": "en_US.UTF-8"}, "pl"),
            ({"KONZOLETO_LANG": "en", "LANG": "pl_PL.UTF-8"}, "en"),          # KONZOLETO_LANG wygrywa z LANG
            ({"KONZOLETO_LANG": "", "LANG": "pl_PL.UTF-8"}, "pl"),
            ({"KONZOLETO_LANG": "", "LANG": "C"}, "en"),
            ({"KONZOLETO_LANG": "", "LANG": "C.UTF-8"}, "en"),
            ({"KONZOLETO_LANG": "", "LANG": ""}, "en"),                         # nic nie ustawione → angielski
            ({"KONZOLETO_LANG": "", "LANG": "en_US.UTF-8", "LC_ALL": "pl_PL.UTF-8"}, "pl"),   # LC_ALL przed LANG
            ({"KONZOLETO_LANG": "", "LANG": "pl_PL.UTF-8", "LC_ALL": "de_DE.UTF-8"}, "en"),
            ({"KONZOLETO_LANG": "", "LANG": "pl_PL.UTF-8", "LC_MESSAGES": "en_GB.UTF-8"}, "en"),
            ({"KONZOLETO_LANG": "", "LANG": "eo.UTF-8"}, "en"),
        ]
        for extra, oczekiwany in przypadki:
            with self.subTest(extra=extra):
                self.assertEqual(self.jezyk(**extra), oczekiwany)

    def test_wybor_jezyka_z_pliku_konfiguracji(self):
        os.makedirs(os.path.join(self.tmp, ".config", "konzoleto"))
        with open(os.path.join(self.tmp, ".config", "konzoleto", "lang"), "w") as f:
            f.write("pl\n")
        self.assertEqual(self.jezyk(KONZOLETO_LANG="", LANG="C"), "pl")          # plik przed LANG
        self.assertEqual(self.jezyk(KONZOLETO_LANG="en", LANG="C"), "en")        # zmienna przed plikiem

    def test_brak_tlumaczenia_zostaje_po_polsku(self):
        kod = "X_T_A=pl_a; X_T_B=pl_b; X_E_A=en_a; jezyk_wybierz X; echo \"$X_T_A $X_T_B\""
        self.assertEqual(self.lib(kod, KONZOLETO_LANG="en").stdout.strip(), "en_a pl_b")   # B bez angielskiego → polski
        self.assertEqual(self.lib(kod, KONZOLETO_LANG="pl").stdout.strip(), "pl_a pl_b")

    def test_zaleznosci_w_obu_jezykach(self):
        self.bez("tmux", "kwriteconfig6")
        en = self.lib("zal_sprawdz deck", KONZOLETO_LANG="en")
        self.assertEqual(en.returncode, 1)
        for tekst in ("Programs required for installation are missing (nothing has been changed):", "missing: tmux",
                      "needed for: menuo-deck: local Konsole in tmux and the OSC 52 clipboard", "how to install: ",
                      "install the package \"tmux\""):
            self.assertIn(tekst, en.stderr)
        for polski in ("brakuje", "potrzebne do", "Brakuje programów"):
            self.assertNotIn(polski, en.stderr)
        pl = self.lib("zal_sprawdz deck", KONZOLETO_LANG="pl")
        self.assertIn("brakuje: tmux — potrzebne do: menuo-deck: lokalna Konsole w tmux i schowek OSC 52", pl.stderr)
        self.assertNotIn("missing:", pl.stderr)

    def test_status_zaleznosci_i_prefiksy(self):
        self.bez("tmux")
        self.assertIn("dependencies (deck): missing required: tmux", self.lib("zal_status deck", KONZOLETO_LANG="en").stdout)
        self.assertIn("zależności (deck): brakuje wymaganych: tmux", self.lib("zal_status deck", KONZOLETO_LANG="pl").stdout)
        self.assertEqual(self.lib("warn x", KONZOLETO_LANG="en").stderr.strip(), "WARNING: x")
        self.assertEqual(self.lib("warn x", KONZOLETO_LANG="pl").stderr.strip(), "UWAGA: x")
        self.assertEqual(self.lib("die x", KONZOLETO_LANG="en").stderr.strip(), "ERROR: x")
        self.assertEqual(self.lib("die x", KONZOLETO_LANG="pl").stderr.strip(), "BŁĄD: x")

    def test_install_pomoc_i_nieznany_cel(self):
        def run(lang, *args):
            return subprocess.run([self.bash, os.path.join(ROOT, "install.sh"), *args], env=self.env(KONZOLETO_LANG=lang),
                                  capture_output=True, text=True, timeout=30)
        en, pl = run("en", "help"), run("pl", "help")
        self.assertIn("installer. One entry point", en.stdout)
        self.assertIn("instalator. Jedno wejście", pl.stdout)
        self.assertIn("bash install.sh doctor [--raport]", en.stdout)     # komendy bez zmian w obu językach
        self.assertIn("bash install.sh doctor [--raport]", pl.stdout)
        self.assertIn("Unknown target: xyz", run("en", "xyz").stderr)
        self.assertIn("Nieznany cel: xyz", run("pl", "xyz").stderr)
        h_en = subprocess.run([self.bash, os.path.join(HERDR, "install.sh"), "--zly"], env=self.env(KONZOLETO_LANG="en"),
                              capture_output=True, text=True, timeout=30)
        self.assertIn("Unknown option: --zly (use --dry-run, --uninstall)", h_en.stderr)

    def test_doctor_w_obu_jezykach(self):
        def run(lang):
            return subprocess.run([self.bash, os.path.join(ROOT, "install.sh"), "doctor"], env=self.env(KONZOLETO_LANG=lang),
                                  capture_output=True, text=True, timeout=60)
        en, pl = run("en"), run("pl")
        self.assertRegex(en.stdout, r"Summary: \d+ OK, \d+ WARNING, \d+ ERROR, \d+ n/a\.")
        self.assertRegex(pl.stdout, r"Podsumowanie: \d+ OK, \d+ UWAGA, \d+ BŁĄD, \d+ nie dotyczy\.")
        self.assertIn("konzoleto version", en.stdout)
        self.assertIn("wersja konzoleto", pl.stdout)

    @staticmethod
    def _teksty(plik):
        """{(prefiks, nazwa): (wartość_pl, wartość_en)} z blokow PREF_T_NAZWA=… / PREF_E_NAZWA=… (cudzysłów albo apostrof)."""
        import re
        with open(plik, encoding="utf-8") as f:
            tekst = f.read()
        wartosci = {}
        for m in re.finditer(r"^([A-Z][A-Z0-9]*)_([TE])_([A-Z0-9_]+)=", tekst, re.M):
            i = m.end()
            q = tekst[i]
            assert q in "\"'", (plik, m.group(0))
            j = i + 1
            while tekst[j] != q:
                j += 2 if (q == '"' and tekst[j] == "\\") else 1
            wartosci.setdefault((m.group(1), m.group(3)), {})[m.group(2)] = tekst[i + 1:j]
        return wartosci

    def test_kazdy_klucz_ma_obie_wersje(self):
        import re
        razem = 0
        for rel in self.PLIKI:
            tekst = self._teksty(os.path.join(ROOT, rel))
            for (pref, nazwa), w in tekst.items():
                razem += 1
                with self.subTest(plik=rel, klucz=f"{pref}_{nazwa}"):
                    self.assertEqual(sorted(w), ["E", "T"], "brak polskiej albo angielskiej wersji")
                    licz = lambda v: len(re.findall(r"%[sd]", v.replace("%%", "")))
                    self.assertEqual(licz(w["T"]), licz(w["E"]), "różna liczba znaczników %s")
                    self.assertTrue(w["T"].strip() and w["E"].strip(), "pusty tekst")
        self.assertGreater(razem, 150)     # test nie jest pusty

    def test_wpisy_zaleznosci_maja_opis_po_angielsku(self):
        with open(os.path.join(ROOT, "wspolne", "zaleznosci.sh"), encoding="utf-8") as f:
            wpisy = [l.rstrip("\n").split("|") for l in f if l[:2] in ("W|", "R|")]
        self.assertGreater(len(wpisy), 15)
        for w in wpisy:
            self.assertGreaterEqual(len(w), 5, w)                       # poziom|polecenie|cel PL|cel EN|jak[|jak EN]
            self.assertTrue(w[2].strip() and w[3].strip(), w)
            self.assertNotEqual(w[2], w[3], w)
            if w[4].startswith("txt:") and any(c in w[4] for c in "ąćęłńóśźż"):
                self.assertEqual(len(w), 6, w)                          # polski tekst „jak” ma wersję angielską (komenda nie musi)


class InstalatorKomunikatyEn(unittest.TestCase):
    """konsole-deck/install.sh i uninstall.sh po angielsku (to samo środowisko co InstalatorKonsoleDeck, bez jego testów)."""
    setUp = InstalatorKonsoleDeck.setUp
    tearDown = InstalatorKonsoleDeck.tearDown
    inst = InstalatorKonsoleDeck.inst

    def test_instalacja_i_cofniecie_po_angielsku(self):
        r = self.inst(KONZOLETO_LANG="en")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("OK. Close all Konsole windows and reopen it", r.stdout)
        self.assertIn("No Steam account found", r.stdout)
        for polski in ("Zamknij", "Skrót", "UWAGA"):
            self.assertNotIn(polski, r.stdout + r.stderr)
        u = self.d.run(["bash", os.path.join(KONSOLE_DECK, "uninstall.sh")], KONZOLETO_LANG="en")
        self.assertIn("Default Konsole restored.", u.stdout)

    def test_blad_w_polowie_po_angielsku(self):
        r = self.inst(KONZOLETO_LANG="en", PSUJ="TabBarVisibility")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ERROR: Konsole Deck installation aborted at step \"Konsole settings (konsolerc)\"", r.stderr)
        self.assertIn("Done before the error:", r.stderr)
        self.assertIn("profile and color schemes", r.stderr)
        self.assertIn("To restore the state from before the installation:", r.stderr)


class SzablonyZgloszen(unittest.TestCase):
    """TASK-24: szablony zgłoszeń GitHub (.github/ISSUE_TEMPLATE) i sekcja README o zgłaszaniu błędów."""
    DIR = os.path.join(ROOT, ".github", "ISSUE_TEMPLATE")

    def _yaml(self, n):
        with open(os.path.join(self.DIR, n), encoding="utf-8") as f:
            tekst = f.read()
        try:
            import yaml
        except ImportError:
            self.skipTest("brak PyYAML — sprawdzamy tylko strukturę tekstowo")
        return yaml.safe_load(tekst), tekst

    def test_pliki_istnieja(self):
        for n in ("blad.yml", "propozycja.yml", "config.yml"):
            self.assertTrue(os.path.isfile(os.path.join(self.DIR, n)), n)

    def test_config_wylacza_puste_zgloszenia_i_linkuje_readme(self):
        with open(os.path.join(self.DIR, "config.yml"), encoding="utf-8") as f:
            tekst = f.read()
        self.assertRegex(tekst, r"(?m)^blank_issues_enabled:\s*false\s*$")
        self.assertIn("contact_links:", tekst)
        self.assertIn("#zg%C5%82aszanie-b%C5%82%C4%99d%C3%B3w--reporting-problems", tekst)
        d, _ = self._yaml("config.yml")
        self.assertIs(d["blank_issues_enabled"], False)
        self.assertTrue(d["contact_links"][0]["url"].startswith("https://"))

    def test_formularze_maja_wymagane_pola(self):
        for n in ("blad.yml", "propozycja.yml"):
            d, _ = self._yaml(n)
            for k in ("name", "description", "body"):
                self.assertIn(k, d, f"{n}: {k}")
            ids = [e["id"] for e in d["body"] if "id" in e]
            self.assertEqual(len(ids), len(set(ids)), f"{n}: powtórzone id")
            for e in d["body"]:
                self.assertIn("type", e)
                if e["type"] != "markdown":
                    self.assertIn("label", e["attributes"], f"{n}: {e.get('id')}")
        d, tekst = self._yaml("blad.yml")
        ids = [e.get("id") for e in d["body"]]
        for pole in ("co-robiles", "oczekiwanie", "co-sie-stalo", "urzadzenie", "raport-doctor"):
            self.assertIn(pole, ids)
        self.assertIn("bash install.sh doctor --raport", tekst)
        for e in d["body"]:       # etykiety dwujęzyczne: „PL / EN”
            if e["type"] != "markdown":
                self.assertIn(" / ", e["attributes"]["label"], e.get("id"))

    def test_readme_ma_sekcje_o_zglaszaniu_bledow(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        self.assertIn("## Zgłaszanie błędów / Reporting problems", readme)
        self.assertIn("bash install.sh doctor --raport", readme)
        self.assertIn("Przycisku zgłoszeń w samej aplikacji", readme)   # nie obiecujemy przycisku, którego nie ma
        self.assertIn("github.com/sypianski/konzoleto/issues", readme)


if __name__ == "__main__":
    unittest.main()


# --- TASK-16: zmiany w kliencie Steama tylko za zgodą, wykrywanie cofnięcia łatek, pełne odinstalowanie ---
_JS_CZYSTY = b"a(" + _QMARK + b");b(" + _QMARK + b");class X{" + _PASTE_CHUNK + b"}"


class ZgodaSteam(unittest.TestCase):
    """Udawany Deck z udawanym Steamem (konto 1001, Steam wyłączony; plik atrap steam-dziala = działa)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.d = Deck(self.tmp)
        self.d.atrapa("pgrep", 'case "$*" in *SteamLaunch*) exit 1 ;; *konsole*) exit 1 ;; '
                               '*steam*) [ -f "$ATRAPY/steam-dziala" ] && echo 4242 ;; *) exit 1 ;; esac')
        self.d.atrapa("notify-send", 'echo "notify-send $*" >> "$ATRAPY_LOG"')
        self.vdf = _fake_steam(self.d.home)
        self.steam = os.path.join(self.d.home, ".local", "share", "Steam")
        self.flaga = os.path.join(self.steam, ".cef-enable-remote-debugging")
        self.zgoda = os.path.join(self.d.home, ".config", "konzoleto", "zgoda-steam")
        self.nasza = os.path.join(self.d.home, ".local", "state", "steamdeck", "konsole-deck", "cef-flaga")
        self.js = os.path.join(self.steam, "steamui", "chunk~abc.js")
        self.cfg = os.path.join(self.steam, "steamapps", "common", "Steam Controller Configs", "1001", "config")

    def tearDown(self):
        self._tmp.cleanup()

    def inst(self, **extra):
        extra.setdefault("SHELL", "/usr/bin/fish")
        extra.setdefault("KONZOLETO_BEZ_UKLADU", "1")
        return subprocess.run(["bash", os.path.join(KONSOLE_DECK, "install.sh")], env=self.d.env(**extra),
                              capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)

    def uninst(self):
        return self.d.run(["bash", os.path.join(KONSOLE_DECK, "uninstall.sh")])

    def an(self, *args, **extra):
        return self.d.run([sys.executable, "-B", os.path.join(STEAM_INPUT, "apply_neptune.py"), *args], **extra)

    def zapisz(self, sciezka, tresc):
        os.makedirs(os.path.dirname(sciezka), exist_ok=True)
        with open(sciezka, "wb") as f:
            f.write(tresc)

    def czytaj(self, sciezka, tryb="rb"):
        with open(sciezka, tryb) as f:
            return f.read()

    def test_bez_zgody_instalator_nie_rusza_steama(self):
        r = self.inst()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.flaga), "flaga debugowania bez zgody")
        log = self.d.wywolania()
        self.assertNotIn("enable frapo.service", log)
        self.assertIn("disable --now frapo.service", log)
        self.assertTrue(os.path.exists(os.path.join(self.d.home, ".local", "bin", "frapo.py")), "pliki demona są zawsze")
        self.assertIn("Bez zgody na zmiany w Steamie nie działa:", r.stdout)
        self.assertIn("install.sh steam-zgoda", r.stdout)
        self.assertFalse(os.path.exists(self.zgoda), "bez terminala i zmiennej nie ma decyzji (brak, nie „nie”)")
        r = self.inst(KONZOLETO_STEAM_ZGODA="nie")
        self.assertIn("debug=nie", self.czytaj(self.zgoda, "r"))
        self.assertFalse(os.path.exists(self.flaga))

    def test_zgoda_ze_zmiennej_i_cofniecie(self):
        r = self.inst(KONZOLETO_STEAM_ZGODA="debug,latki,restart")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(self.flaga))
        self.assertTrue(os.path.exists(self.nasza), "flaga założona przez konzoleto ma znacznik")
        self.assertIn("systemctl --user enable frapo.service", self.d.wywolania())
        self.assertNotIn("Bez zgody", r.stdout)
        zapis = self.czytaj(self.zgoda, "r")
        for k in ("debug", "latki", "restart"):
            self.assertIn(f"{k}=tak", zapis)
        # zapisana zgoda działa bez zmiennej (Butiko, usługa)
        self.assertNotIn("Bez zgody", self.inst().stdout)
        # cofnięcie: steam-zgoda debug=nie usuwa NASZĄ flagę i wyłącza frapo
        open(self.d.log, "w").close()
        r = self.d.run(["bash", os.path.join(ROOT, "install.sh"), "steam-zgoda", "debug=nie"])
        self.assertIn("flaga usunięta", r.stdout)
        self.assertFalse(os.path.exists(self.flaga))
        self.assertIn("disable --now frapo.service", self.d.wywolania())
        self.assertIn("debug=nie", self.czytaj(self.zgoda, "r"))
        st = self.d.run(["bash", os.path.join(ROOT, "install.sh"), "status"]).stdout
        self.assertIn("zgoda na zmiany: debug=nie latki=tak restart=tak", st)
        self.assertIn("łatki klienta Steama: nie dotyczy", st)
        self.assertNotEqual(self.d.run(["bash", os.path.join(ROOT, "install.sh"), "steam-zgoda", "zly=tak"], check=False).returncode, 0)

    def test_migracja_istniejacej_instalacji(self):
        # an installation older than TASK-16: its files, the flag and the patches are there, the consent file is not
        self.inst()
        os.remove(os.path.join(os.path.dirname(self.nasza), "consent-required"))
        self.assertFalse(os.path.exists(self.zgoda))
        open(self.flaga, "w").close()
        self.zapisz(os.path.join(self.steam, "controller_base", "basicui_neptune.vdf.konsole-bak"), b"x")
        r = self.inst()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("przyjmuję zgodę na wszystkie trzy", r.stdout)
        self.assertIn("debug=tak\nlatki=tak\nrestart=tak", self.czytaj(self.zgoda, "r").split("\n", 1)[1])
        self.assertIn("systemctl --user enable frapo.service", self.d.wywolania())
        self.assertFalse(os.path.exists(self.nasza), "flaga sprzed migracji nie jest „nasza” (może być z salto)")
        # drugi przebieg: już bez komunikatu migracji
        self.assertNotIn("przyjmuję zgodę", self.inst().stdout)
        # the flag alone (Decky Loader creates it too) is no evidence
        os.remove(self.zgoda)
        os.remove(os.path.join(self.steam, "controller_base", "basicui_neptune.vdf.konsole-bak"))
        self.assertNotIn("przyjmuję zgodę", self.inst().stdout)

    def test_stan_latek_wykrywa_cofniecie(self):
        self.assertEqual(self.an("stan").stdout.strip(), "nie dotyczy")
        self.zapisz(self.js, _JS_CZYSTY)
        self.assertEqual(self.an("stan").stdout.strip(), "nigdy")
        r = self.an()   # bez zgody „latki”: układ tak, łatki nie
        self.assertIn("łatki klienta Steama pominięte", r.stdout)
        self.assertEqual(self.czytaj(self.js), _JS_CZYSTY)
        self.an(KONZOLETO_STEAM_ZGODA="latki")
        self.assertIn(b"(101,!0)", self.czytaj(self.js))
        self.assertEqual(self.an("stan").stdout.strip(), "nałożone")
        odcisk = self.an("odcisk").stdout.strip()
        # aktualizacja klienta Steama: plik wraca do oryginału (jak kopia), nowy czas → nowy odcisk
        self.zapisz(self.js, _JS_CZYSTY)
        self.assertEqual(self.czytaj(self.js + ".konsole-bak"), _JS_CZYSTY)
        self.assertEqual(self.an("stan").stdout.strip(), "cofnięte")
        os.utime(self.js, (1, 1))
        self.assertNotEqual(self.an("odcisk").stdout.strip(), odcisk)
        self.assertEqual(self.d.run([sys.executable, "-B", os.path.join(STEAM_INPUT, "apply_neptune.py"), "zgoda", "latki"],
                                    check=False).returncode, 1)

    def _uklad(self):
        uklad = _kopia_repo(os.path.join(self.tmp, "repo"))
        zast = os.path.join(self.tmp, "zastosowane")
        open(os.path.join(self.d.atrapy, "steam-dziala"), "w").close()   # bezczynny() wymaga procesu steam
        with open(os.path.join(self.d.atrapy, "stan-xprop"), "w") as f:
            f.write("GAMESCOPE_FOCUSABLE_APPS(CARDINAL) = 769\n")

        def uk(*a, sciezka=uklad, **extra):
            extra.setdefault("KONZOLETO_UKLAD_STOSUJ", f"bash -c 'echo raz >> {zast}'")
            extra.setdefault("KONZOLETO_UKLAD_KROK", "0.05")
            return self.d.run(["bash", sciezka, *a], timeout=20, **extra).stdout

        def ile():
            return len(self.czytaj(zast, "r").split()) if os.path.exists(zast) else 0
        return uk, ile

    def test_bez_zgody_na_restart_uklad_czeka(self):
        uk, ile = self._uklad()
        out = uk("po-aktualizacji")
        self.assertIn("bez zgody na automatyczny restart nie zrobię sam", out)
        usluga = os.path.join(self.d.docel, "uklad.sh")
        out = uk("czekaj", sciezka=usluga)   # kończy się od razu, nie restartuje
        self.assertEqual(ile(), 0)
        self.assertIn("uklad.sh teraz", out)
        self.assertIn("notify-send", self.d.wywolania())
        self.assertEqual(uk("stan").strip(), "czeka")
        # ze zgodą: zapowiedź (powiadomienie) i restart w bezpiecznej chwili
        uk("czekaj", sciezka=usluga, KONZOLETO_STEAM_ZGODA="restart")
        self.assertEqual(ile(), 1)
        self.assertIn("za chwilę restart Steama", self.d.wywolania())
        self.assertEqual(uk("stan").strip(), "aktualny")

    def test_cofniete_latki_nakladane_ponownie_raz_na_build(self):
        uk, ile = self._uklad()
        self.zapisz(self.js + ".konsole-bak", _JS_CZYSTY)
        self.zapisz(self.js, _JS_CZYSTY)   # cofnięte przez aktualizację Steama
        z = {"KONZOLETO_STEAM_ZGODA": "latki,restart"}
        usluga = os.path.join(self.d.docel, "uklad.sh")
        uk("po-aktualizacji", **z)
        uk("czekaj", sciezka=usluga, **z)
        self.assertEqual(ile(), 1)
        # atrapa stosowania nie łata, więc łatki dalej „cofnięte”, ale ten build już próbowano: bez kolejnego restartu
        self.assertIn("bez zmian", uk("po-aktualizacji", **z))
        uk("czekaj", sciezka=usluga, **z)
        self.assertEqual(ile(), 1)
        # bez zgody „latki” cofnięcie nie jest zadaniem
        os.utime(self.js, (5, 5))
        self.assertIn("bez zmian", uk("po-aktualizacji", KONZOLETO_STEAM_ZGODA="restart"))
        # nowy build Steama + zgoda: zadanie wraca (usługa przy logowaniu też je zauważa)
        out = uk("czekaj", sciezka=usluga, **z)
        self.assertIn("Łatki klienta Steama są cofnięte", out)
        self.assertEqual(ile(), 2)

    def test_partial_apply_restarts_steam_once_per_build(self):
        uklad = _kopia_repo(os.path.join(self.tmp, "repo"))
        self.zapisz(self.js, _JS_CZYSTY)
        applied = os.path.join(self.tmp, "applied")
        open(os.path.join(self.d.atrapy, "steam-dziala"), "w").close()
        with open(os.path.join(self.d.atrapy, "stan-xprop"), "w") as f:
            f.write("GAMESCOPE_FOCUSABLE_APPS(CARDINAL) = 769\n")
        env = dict(KONZOLETO_STEAM_ZGODA="latki,restart", KONZOLETO_UKLAD_KROK="0", KONZOLETO_UKLAD_PRZERWA="0",
                   KONZOLETO_UKLAD_STOSUJ=f"echo x >> {applied}; exit 3")
        self.d.run(["bash", uklad, "po-aktualizacji"], **env)
        service = os.path.join(self.d.docel, "uklad.sh")
        for _ in range(4):
            self.d.run(["bash", service, "czekaj"], **env)
        self.assertEqual(self.czytaj(applied, "r").count("x"), 1)
        os.utime(self.js, (5, 5))                       # a new build of the Steam client
        for _ in range(3):
            self.d.run(["bash", service, "czekaj"], **env)
        self.assertEqual(self.czytaj(applied, "r").count("x"), 2)

    def test_pelne_odinstalowanie(self):
        r = self.inst(KONZOLETO_STEAM_ZGODA="debug,latki,restart")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        przed = self.czytaj(self.vdf)
        self.d.run([sys.executable, "-B", os.path.join(STEAM_INPUT, "skrot_konsole.py"), "dodaj"])
        self.assertIn(b"\x01AppName\x00konzoleto\x00", self.czytaj(self.vdf))
        self.zapisz(self.js, _JS_CZYSTY)
        self.zapisz(os.path.join(self.cfg, "configset_controller_neptune.vdf"),
                    b'"controller_config"\n{\n\t"cudza gra"\n\t{\n\t\t"template"\t\t"x.vdf"\n\t}\n}\n')
        self.an(KONZOLETO_STEAM_ZGODA="latki")   # to, co robi apply-on-deck.sh przy restarcie Steama
        tpl = os.path.join(self.steam, "controller_base", "templates", "controller_neptune_konsole.vdf")
        self.assertTrue(os.path.exists(tpl))
        self.assertIn(b"(101,!0)", self.czytaj(self.js))
        self.assertIn('"konzoleto"', self.czytaj(os.path.join(self.cfg, "configset_controller_neptune.vdf"), "r"))
        uslugi = [os.path.join(self.d.home, ".config", "systemd", "user", n) for n in ("frapo.service", "konzoleto-uklad.service")]
        self.assertTrue(all(os.path.exists(u) for u in uslugi))
        # Steam działa: flaga i usługi znikają, pliki Steama zostają do dokończenia (Steama nie zamykamy)
        open(os.path.join(self.d.atrapy, "steam-dziala"), "w").close()
        u = self.uninst()
        self.assertIn("Steam działa", u.stdout)
        self.assertIn("uninstall.sh", u.stdout)
        self.assertNotIn("shutdown", self.d.wywolania())
        self.assertFalse(os.path.exists(self.flaga))
        self.assertIn(b"(101,!0)", self.czytaj(self.js))
        self.assertTrue(all(not os.path.exists(u) for u in uslugi))
        self.assertIn("disable --now frapo.service", self.d.wywolania())
        self.assertIn("disable --now konzoleto-uklad.service", self.d.wywolania())
        # ponownie przy zamkniętym Steamie: łatki z kopii, układ i skrót usunięte, cudze wpisy zostają
        os.remove(os.path.join(self.d.atrapy, "steam-dziala"))
        u = self.uninst()
        self.assertIn("Pliki Steama: łatki cofnięte", u.stdout)
        self.assertEqual(self.czytaj(self.js), _JS_CZYSTY)
        self.assertEqual([n for n in os.listdir(os.path.dirname(self.js)) if n.endswith("konsole-bak")], [])
        self.assertFalse(os.path.exists(tpl))
        cs = self.czytaj(os.path.join(self.cfg, "configset_controller_neptune.vdf"), "r")
        self.assertIn('"cudza gra"', cs)
        self.assertNotIn('"konzoleto"', cs)
        self.assertNotIn('"konsole"', cs)
        self.assertFalse(os.path.exists(os.path.join(self.cfg, "konzoleto")))
        self.assertFalse(os.path.exists(os.path.join(self.cfg, "konsole")))
        self.assertEqual([n for n in os.listdir(self.cfg) if "konsole" in n and "bak" in n], [])
        self.assertEqual(self.czytaj(self.vdf), przed, "skrót „konzoleto” usunięty, cudze skróty bajt w bajt")
        self.assertTrue(os.path.exists(self.vdf + ".konzoleto-bak"), "kopia shortcuts.vdf zostaje")
        for sciezka in (self.zgoda, self.d.docel, self.d.stan, os.path.dirname(self.nasza),
                        os.path.join(self.d.home, ".local", "bin", "frapo.py")):
            self.assertFalse(os.path.exists(sciezka), sciezka)

    def test_odinstalowanie_zostawia_cudza_flage(self):
        open(self.flaga, "w").close()
        self.inst(KONZOLETO_STEAM_ZGODA="debug")
        self.uninst()
        self.assertTrue(os.path.exists(self.flaga), "flagi nie założył konzoleto (np. salto)")


# --- TASK-13/14: tryb pracy (lokalnie | ssh | brak), herdr-lokalnie z przypiętą wersją, kreator ssh `polacz` -------------
_ATRAPY_TRYB = {
    # ssh: wynik sterowany SSH_WYNIK (ok | odmowa | nieosiagalny | brak_herdr | klucz_hosta | kod255)
    "ssh": r'''echo "ssh $*" >> "$ATRAPY_LOG"
case "${SSH_WYNIK:-ok}" in
  ok) exit 0 ;;
  odmowa) echo "alice@host.example.org: Permission denied (publickey)." >&2; exit 255 ;;
  nieosiagalny) echo "ssh: Could not resolve hostname host.example.org: Name or service not known" >&2; exit 255 ;;
  klucz_hosta) echo "Host key verification failed." >&2; exit 255 ;;
  kod255) exit 255 ;;
  brak_herdr) case "$*" in *"command -v herdr"*) exit 1 ;; esac; exit 0 ;;
esac''',
    "ssh-keygen": r'''echo "ssh-keygen $*" >> "$ATRAPY_LOG"
f=""; while [ $# -gt 0 ]; do [ "$1" = -f ] && f=$2; shift; done
[ -n "$f" ] || exit 1
[ -e "$f" ] && { echo "$f already exists" >&2; exit 1; }
echo "PRYWATNY-TESTOWY" > "$f"; echo "ssh-ed25519 AAAATESTOWY konzoleto" > "$f.pub"''',
    "ssh-copy-id": 'echo "ssh-copy-id $*" >> "$ATRAPY_LOG"',
    # curl: kopiuje $CURL_PLIK do pliku z -o; CURL_BLAD=1 = błąd sieci
    "curl": r'''echo "curl $*" >> "$ATRAPY_LOG"
[ "${CURL_BLAD:-0}" = 1 ] && exit 22
o=""; while [ $# -gt 0 ]; do [ "$1" = -o ] && o=$2; shift; done
cp "$CURL_PLIK" "$o"''',
    "tmux": 'echo "tmux $*" >> "$ATRAPY_LOG"',
}
_HERDR_ATRAPA = '#!/bin/sh\necho "herdr $*" >> "${ATRAPY_LOG:-/dev/null}"\ncase "$1" in --version) echo "herdr 0.9.5" ;; *) exit 1 ;; esac\n'


class TrybPracy(unittest.TestCase):
    """install.sh tryb / herdr-lokalnie / polacz, start.sh i conf.d menuo-deck — wszystko na tymczasowym HOME z atrapami
    ssh, ssh-keygen, ssh-copy-id i curl (nic nie łączy się z siecią ani nie dotyka ~/.ssh autora)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = self._tmp.name
        self.bin = os.path.join(self.home, "atrapy")
        os.makedirs(self.bin)
        self.log = os.path.join(self.home, "atrapy.log")
        open(self.log, "w").close()
        for n, kod in _ATRAPY_TRYB.items():
            self.atrapa(n, kod)
        # „binarka” herdr do pobrania: skrypt, suma liczona tu, w teście
        self.payload = os.path.join(self.home, "herdr-linux-x86_64")
        with open(self.payload, "w") as f:
            f.write(_HERDR_ATRAPA)
        import hashlib
        with open(self.payload, "rb") as f:
            self.sha = hashlib.sha256(f.read()).hexdigest()
        self.przypiety = os.path.join(self.home, "HERDR_PRZYPIETY")
        self.przypnij(self.sha)
        self.cfg = os.path.join(self.home, ".config", "konzoleto")
        self.lbin = os.path.join(self.home, ".local", "bin")

    def tearDown(self):
        self._tmp.cleanup()

    def atrapa(self, n, kod):
        p = os.path.join(self.bin, n)
        with open(p, "w") as f:
            f.write("#!/bin/sh\n" + kod + "\n")
        os.chmod(p, 0o755)

    def przypnij(self, sha):
        with open(self.przypiety, "w") as f:
            f.write("# testowy\nWERSJA=0.9.5\nURL=https://example.invalid/v{WERSJA}/herdr-linux-{ARCH}\n"
                    f"SHA256_x86_64={sha}\n")

    def env(self, **extra):
        e = {"PATH": self.bin + ":/usr/local/bin:/usr/bin:/bin", "HOME": self.home, "LANG": "C.UTF-8", "KONZOLETO_LANG": "pl",
             "ATRAPY_LOG": self.log, "CURL_PLIK": self.payload, "KONZOLETO_HERDR_PRZYPIETY": self.przypiety,
             "KONZOLETO_ARCH": "x86_64", "USER": "tester", "SHELL": "/bin/true", "TMPDIR": self.home,
             "KONZOLETO_PRIVATE_DIR": NO_OVERLAY, "KONZOLETO_BUTIKO": "0"}
        e.update(extra)
        return e

    def inst(self, *args, wejscie=None, **extra):
        return subprocess.run(["bash", os.path.join(ROOT, "install.sh"), *args], env=self.env(**extra), input=wejscie,
                              capture_output=True, text=True, timeout=60)

    def wywolania(self, prefiks):
        with open(self.log) as f:
            return [l for l in f.read().splitlines() if l.startswith(prefiks + " ")]

    def czytaj(self, *sciezka, tryb="r"):
        with open(os.path.join(self.home, *sciezka), tryb) as f:
            return f.read()

    # --- tryb bez pliku = zachowanie dzisiejsze -------------------------------------------------------------------
    def _fish_conf_d(self, **extra):
        """Wykonuje conf.d/menuo-deck.fish (z `status is-interactive` → true) z atrapą tmux; zwraca wywołania tmux."""
        if not shutil.which("fish"):
            self.skipTest("brak fisha")
        with open(os.path.join(ROOT, "menuo-deck", "menuo-deck.fish"), encoding="utf-8") as f:
            kod = f.read().replace("status is-interactive", "true")
        plik = os.path.join(self.home, "conf.fish")
        with open(plik, "w", encoding="utf-8") as f:
            f.write(kod)
        r = subprocess.run(["fish", "--no-config", "-c", f"source {plik}"], env=self.env(KONSOLE_VERSION="250403", **extra),
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return self.wywolania("tmux")

    def test_bez_pliku_trybu_konsole_jak_dawniej(self):
        with open(os.path.join(ROOT, "menuo-deck", "menuo-deck.fish"), encoding="utf-8") as f:
            kod = f.read()
        # dawna linia startu zostaje bez zmian w gałęzi „bez trybu”
        self.assertIn("\n        tmux -f ~/.config/menuo-deck/tmux.conf new-session -A -s lokalnie\n", kod)
        conf = os.path.join(self.home, ".config", "menuo-deck")
        self.assertEqual(self._fish_conf_d(),
                         [f"tmux -f {conf}/tmux.conf new-session -A -s lokalnie"])
        # start.sh zainstalowany, ale bez pliku trybu nadal po staremu
        os.makedirs(conf, exist_ok=True)
        open(os.path.join(conf, "start.sh"), "w").close()
        open(self.log, "w").close()
        self.assertEqual(self._fish_conf_d(), [f"tmux -f {conf}/tmux.conf new-session -A -s lokalnie"])

    def test_z_plikiem_trybu_konsole_startuje_start_sh(self):
        conf = os.path.join(self.home, ".config", "menuo-deck")
        os.makedirs(conf)
        open(os.path.join(conf, "start.sh"), "w").close()
        os.makedirs(self.cfg)
        with open(os.path.join(self.cfg, "tryb"), "w") as f:
            f.write("ssh\n")
        self.assertEqual(self._fish_conf_d(),
                         [f"tmux -f {conf}/tmux.conf new-session -A -s lokalnie bash {conf}/start.sh"])
        open(self.log, "w").close()
        self.assertEqual(self._fish_conf_d(TMUX="/tmp/x"), [])          # już w tmux: nic
        self.assertEqual(self._fish_conf_d(SSH_CONNECTION="1 2 3 4"), [])   # sesja ssh: nic

    # --- install.sh tryb -------------------------------------------------------------------------------------------
    def test_tryb_zapis_i_odczyt(self):
        r = self.inst("tryb")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("tryb:  nie wybrano (zachowanie domyślne)", r.stdout)
        self.assertIn("bash install.sh tryb lokalnie | ssh | brak", r.stdout)   # bez terminala: tylko podpowiedź
        self.assertFalse(os.path.exists(os.path.join(self.cfg, "tryb")))
        r = self.inst("tryb", "brak")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.czytaj(".config", "konzoleto", "tryb"), "brak\n")
        self.assertIn("tryb:  brak", self.inst("tryb").stdout)
        self.assertIn("tryb:  brak", self.inst("status").stdout)
        self.assertEqual(self.inst("tryb", "xyz").returncode, 2)
        self.assertIn("Nieznany tryb: xyz", self.inst("tryb", "xyz").stderr)
        self.inst("tryb", "--usun")
        self.assertFalse(os.path.exists(os.path.join(self.cfg, "tryb")))
        # menu interaktywne: 3 = brak, Enter = bez zmian
        self.inst("tryb", wejscie="3\n", KONZOLETO_INTERAKTYWNIE="1")
        self.assertEqual(self.czytaj(".config", "konzoleto", "tryb"), "brak\n")
        self.assertIn("Bez zmian.", self.inst("tryb", wejscie="\n", KONZOLETO_INTERAKTYWNIE="1").stdout)
        en = self.inst("tryb", KONZOLETO_LANG="en")
        self.assertIn("mode:  brak", en.stdout)

    def test_pomoc_wymienia_nowe_cele(self):
        for lang in ("pl", "en"):
            out = self.inst("help", KONZOLETO_LANG=lang).stdout
            for cel in ("bash install.sh tryb", "bash install.sh herdr-lokalnie", "bash install.sh polacz"):
                self.assertIn(cel, out)

    # --- herdr-lokalnie ---------------------------------------------------------------------------------------------
    def test_herdr_lokalnie_bez_zgody_nic_nie_pobiera(self):
        r = self.inst("herdr-lokalnie")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Bez zgody nic nie pobieram", r.stdout)
        self.assertEqual(self.wywolania("curl"), [])
        self.assertFalse(os.path.exists(os.path.join(self.lbin, "herdr")))
        # odpowiedź „n” w pytaniu też jest odmową
        r = self.inst("herdr-lokalnie", wejscie="n\n", KONZOLETO_INTERAKTYWNIE="1")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.wywolania("curl"), [])

    def test_herdr_lokalnie_zla_suma_odmawia(self):
        self.przypnij("0" * 64)
        r = self.inst("herdr-lokalnie", KONZOLETO_HERDR="1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("suma SHA256 pobranego pliku się nie zgadza", r.stderr)
        self.assertEqual(len(self.wywolania("curl")), 1)
        self.assertIn("--proto =https", self.wywolania("curl")[0])
        self.assertFalse(os.path.exists(os.path.join(self.lbin, "herdr")))
        self.assertEqual(self.wywolania("herdr"), [])                      # pobrany plik nie został uruchomiony
        self.assertEqual([p for p in os.listdir(self.home) if p.startswith("konzoleto-herdr.")], [])   # tymczasowy usunięty

    def test_herdr_lokalnie_bez_sumy_odmawia_przed_pobraniem(self):
        for sha in ("DO_UZUPELNIENIA", ""):
            with self.subTest(sha=sha):
                self.przypnij(sha)
                r = self.inst("herdr-lokalnie", KONZOLETO_HERDR="1")
                self.assertEqual(r.returncode, 1)
                self.assertIn("brak zweryfikowanej sumy SHA256 dla architektury x86_64", r.stderr)
                self.assertEqual(self.wywolania("curl"), [])
        r = self.inst("herdr-lokalnie", KONZOLETO_HERDR="1", KONZOLETO_ARCH="aarch64")
        self.assertIn("dla architektury aarch64", r.stderr)

    def test_przypiety_plik_z_repo_jest_kompletny(self):
        with open(os.path.join(HERDR, "HERDR_PRZYPIETY"), encoding="utf-8") as f:
            w = dict(l.split("=", 1) for l in f.read().splitlines() if l and not l.startswith("#"))
        self.assertRegex(w["WERSJA"], r"^\d+\.\d+\.\d+$")
        self.assertTrue(w["URL"].startswith("https://github.com/herdrdev/herdr/releases/download/v{WERSJA}/"), w["URL"])
        self.assertRegex(w["SHA256_x86_64"], r"^[0-9a-f]{64}$")            # Deck: suma musi być wpisana

    def test_herdr_lokalnie_instaluje_z_kopia_i_odinstalowuje(self):
        os.makedirs(self.lbin)
        stary = os.path.join(self.lbin, "herdr")
        with open(stary, "w") as f:
            f.write("#!/bin/sh\necho stary\n")
        os.makedirs(self.cfg)
        hcfg = os.path.join(self.home, ".config", "herdr", "config.toml")
        os.makedirs(os.path.dirname(hcfg))
        with open(hcfg, "w") as f:
            f.write("onboarding = false\n\n[ui]\nsound = false\n")
        r = self.inst("tryb", "lokalnie", KONZOLETO_HERDR="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.czytaj(".local", "bin", "herdr"), _HERDR_ATRAPA)
        self.assertTrue(os.access(stary, os.X_OK))
        self.assertEqual(self.czytaj(".config", "konzoleto", "tryb"), "lokalnie\n")
        cfg = self.czytaj(".config", "herdr", "config.toml")
        self.assertEqual(tomllib.loads(cfg)["update"]["version_check"], False)
        self.assertEqual(tomllib.loads(cfg)["onboarding"], False)            # klucz najwyższego poziomu nie wpadł do [update]
        self.assertIn("# >>> konzoleto", cfg)                                 # padowa część configu (install.sh host)
        self.assertTrue(os.path.islink(os.path.join(self.lbin, "herdr-menu")))
        # the menu is not copied: the scripts read the default from the repo, and the installer says where an own list goes
        self.assertFalse(os.path.exists(os.path.join(self.cfg, "menu.tsv")))
        self.assertIn("domyślna lista z repo (%s)" % os.path.join(HERDR, "menu.tsv"), r.stdout)
        self.assertIn(os.path.join(self.cfg, "menu.tsv"), r.stdout)
        for t in ("Suma SHA256 się zgadza.", "Apache-2.0", "konzoleto go nie instaluje", "claude"):
            self.assertIn(t, r.stdout)
        self.assertIn("kopia: " + stary, r.stdout)
        # drugi przebieg: suma się zgadza → bez pobierania
        r2 = self.inst("herdr-lokalnie")
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertIn("już jest", r2.stdout)
        self.assertEqual(len(self.wywolania("curl")), 1)
        # odinstalowanie: poprzedni plik wraca, config bez version_check od konzoleto
        u = self.inst("herdr-lokalnie", "--uninstall")
        self.assertEqual(u.returncode, 0, u.stderr)
        self.assertEqual(self.czytaj(".local", "bin", "herdr"), "#!/bin/sh\necho stary\n")
        self.assertNotIn("version_check", self.czytaj(".config", "herdr", "config.toml"))
        self.assertFalse(os.path.exists(os.path.join(self.cfg, "tryb")))

    def test_herdr_lokalnie_nie_nadpisuje_wlasnego_menu(self):
        os.makedirs(self.cfg)
        with open(os.path.join(self.cfg, "menu.tsv"), "w") as f:
            f.write("moje\n")
        r = self.inst("herdr-lokalnie", KONZOLETO_HERDR="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.czytaj(".config", "konzoleto", "menu.tsv"), "moje\n")
        self.assertIn("zostaje Twoja lista", r.stdout)
        u = self.inst("herdr-lokalnie", "--uninstall")
        self.assertEqual(u.returncode, 0, u.stderr)
        self.assertEqual(self.czytaj(".config", "konzoleto", "menu.tsv"), "moje\n")     # the user's list survives uninstalling

    def test_herdr_lokalnie_points_at_the_english_default(self):
        r = self.inst("herdr-lokalnie", KONZOLETO_HERDR="1", KONZOLETO_LANG="en")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("the default list from the repo (%s)" % os.path.join(HERDR, "menu.en.tsv"), r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.cfg, "menu.tsv")))

    def test_aktualizacje_herdr_szanuje_ustawienie_uzytkownika(self):
        lib = os.path.join(HERDR, "lib", "aktualizacje_herdr.py")
        p = os.path.join(self.home, "c.toml")
        for tekst, kod, oczek in (('[update]\nversion_check = true\n', 10, True),
                                  ('[update]\nchannel = "stable"\n', 0, False)):
            with self.subTest(tekst=tekst):
                with open(p, "w") as f:
                    f.write(tekst)
                r = subprocess.run([sys.executable, "-B", lib, "wylacz", p], capture_output=True, text=True)
                self.assertEqual(r.returncode, kod, r.stderr)
                with open(p) as f:
                    self.assertIs(tomllib.loads(f.read())["update"]["version_check"], oczek)
                subprocess.run([sys.executable, "-B", lib, "przywroc", p], check=True)
                with open(p) as f:
                    self.assertEqual(f.read(), tekst)

    # --- polacz ------------------------------------------------------------------------------------------------------
    def polacz(self, odpowiedzi, **extra):
        return self.inst("polacz", wejscie="".join(o + "\n" for o in odpowiedzi), KONZOLETO_INTERAKTYWNIE="1", **extra)

    NOWY_KLUCZ = ["host.example.org", "alice", "", "y", "y", "y", ""]   # adres, user, urządzenie, utwórz, bez hasła, zapisz, copy-id

    def test_polacz_tworzy_blok_klucz_i_tryb(self):
        r = self.polacz(self.NOWY_KLUCZ)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        cfg = self.czytaj(".ssh", "config")
        for t in ("Host konzoleto-host\n", "HostName host.example.org\n", "User alice\n",
                  "IdentityFile ~/.ssh/konzoleto_ed25519\n", "SetEnv LC_URZADZENIE=deck\n", "ServerAliveInterval"):
            self.assertIn(t, cfg)
        self.assertEqual(os.stat(os.path.join(self.home, ".ssh", "config")).st_mode & 0o777, 0o600)
        self.assertEqual(self.czytaj(".config", "konzoleto", "tryb"), "ssh\n")
        self.assertEqual(self.czytaj(".config", "konzoleto", "host"), "konzoleto-host\n")
        self.assertEqual(len(self.wywolania("ssh-keygen")), 1)
        self.assertIn("-N  -C konzoleto -f " + os.path.join(self.home, ".ssh", "konzoleto_ed25519"), self.wywolania("ssh-keygen")[0])
        self.assertEqual(self.wywolania("ssh-copy-id"), [])                  # bez zgody nie uruchamia
        self.assertIn("ssh-copy-id -i ~/.ssh/konzoleto_ed25519.pub alice@host.example.org", r.stdout)
        self.assertIn("ssh-ed25519 AAAATESTOWY konzoleto", r.stdout)
        self.assertIn("ssh -o BatchMode=yes -o ConnectTimeout=8 konzoleto-host true", self.wywolania("ssh"))
        self.assertIn("host konzoleto-host odpowiada, herdr jest na hoście", r.stdout)
        self.assertIn("Tailscale", r.stdout)
        for sekret in ("PRYWATNY-TESTOWY",):
            self.assertNotIn(sekret, r.stdout)

    def test_polacz_idempotentny_i_zachowuje_reszte_pliku(self):
        ssh = os.path.join(self.home, ".ssh")
        os.makedirs(ssh)
        oryg = b"# moje\nHost stary\n    HostName 192.0.2.1\n\nHost *\n    User ktos"   # bez końcowego \n
        with open(os.path.join(ssh, "config"), "wb") as f:
            f.write(oryg)
        self.assertEqual(self.polacz(self.NOWY_KLUCZ).returncode, 0)
        self.assertEqual(self.czytaj(".ssh", "config.bak-konzoleto", tryb="rb"), oryg)
        # drugi przebieg (klucz już jest: bez pytań o klucz), inny adres → blok podmieniony, nie zdublowany
        r = self.polacz(["inny.example.org", "alice", "", "y", ""])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        cfg = self.czytaj(".ssh", "config", tryb="rb")
        self.assertEqual(cfg.count(b"# >>> konzoleto"), 1)
        self.assertEqual(cfg.count(b"Host konzoleto-host"), 1)
        self.assertIn(b"HostName inny.example.org", cfg)
        self.assertTrue(cfg.startswith(b"# >>> konzoleto"))                  # przed `Host *`, żeby wygrał alias
        self.assertTrue(cfg.endswith(oryg))
        self.assertEqual(len(self.wywolania("ssh-keygen")), 1)
        # trzeci przebieg z tymi samymi danymi: bez zmian
        self.assertIn("już jest taki sam", self.polacz(["inny.example.org", "alice", "", "y", ""]).stdout)
        # --usun: plik bajt w bajt jak przed kreatorem
        u = self.inst("polacz", "--usun")
        self.assertEqual(u.returncode, 0, u.stderr)
        self.assertEqual(self.czytaj(".ssh", "config", tryb="rb"), oryg)
        self.assertFalse(os.path.exists(os.path.join(self.cfg, "tryb")))

    def test_polacz_nie_nadpisuje_istniejacego_klucza(self):
        ssh = os.path.join(self.home, ".ssh")
        os.makedirs(ssh)
        for n, t in (("id_ed25519", "SEKRET\n"), ("id_ed25519.pub", "ssh-ed25519 AAAAID moje\n")):
            with open(os.path.join(ssh, n), "w") as f:
                f.write(t)
        r = self.polacz(["host.example.org", "alice", "steamdeck2", "", "y", ""])   # Enter = użyj istniejącego id_ed25519
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("IdentityFile ~/.ssh/id_ed25519\n", self.czytaj(".ssh", "config"))
        self.assertIn("SetEnv LC_URZADZENIE=steamdeck2\n", self.czytaj(".ssh", "config"))
        self.assertEqual(self.wywolania("ssh-keygen"), [])
        # „n” = nowy dedykowany klucz; id_ed25519 nietknięty
        r = self.polacz(["host.example.org", "alice", "", "n", "y", "y", "y", ""])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.czytaj(".ssh", "id_ed25519"), "SEKRET\n")
        self.assertIn("IdentityFile ~/.ssh/konzoleto_ed25519\n", self.czytaj(".ssh", "config"))
        self.assertEqual(len(self.wywolania("ssh-keygen")), 1)

    def test_polacz_ssh_copy_id_tylko_za_zgoda(self):
        r = self.polacz(self.NOWY_KLUCZ[:-1] + ["y"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.wywolania("ssh-copy-id"),
                         ["ssh-copy-id -i " + os.path.join(self.home, ".ssh", "konzoleto_ed25519.pub") + " alice@host.example.org"])

    def test_polacz_przerwany_nic_nie_zapisuje(self):
        r = self.polacz(["host.example.org", "alice", "", "y", "y", "n"])   # odmowa zapisu bloku
        self.assertEqual(r.returncode, 1)
        self.assertIn("Przerwano", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.home, ".ssh", "config")))
        self.assertFalse(os.path.exists(os.path.join(self.cfg, "tryb")))
        self.assertEqual(self.polacz([""]).returncode, 1)                        # pusty adres = przerwij
        self.assertEqual(self.polacz(["zły adres; rm -rf /"]).returncode, 1)     # niedozwolone znaki
        r = self.inst("polacz")                                                   # bez terminala
        self.assertEqual(r.returncode, 2)
        self.assertIn("potrzebuje terminala", r.stderr)

    def test_komunikaty_testu_polaczenia(self):
        przypadki = {"ok": "odpowiada, herdr jest na hoście", "odmowa": "odmówił logowania kluczem",
                     "nieosiagalny": "jest nieosiągalny", "klucz_hosta": "nieznany (albo zmieniony) klucz hosta",
                     "brak_herdr": "nie ma na nim herdr", "kod255": "się nie udało"}
        for wynik, tekst in przypadki.items():
            with self.subTest(wynik=wynik):
                r = subprocess.run(["bash", "-c", f'. "{ROOT}/wspolne/tryb.sh"; tryb_sprawdz_hosta konzoleto-host --herdr; '
                                    'echo "stan=$TRY_STAN"; tryb_opis_hosta konzoleto-host --herdr'],
                                   env=self.env(SSH_WYNIK=wynik), capture_output=True, text=True, timeout=30)
                self.assertIn(f"stan={'blad' if wynik == 'kod255' else wynik}", r.stdout)
                self.assertIn(tekst, r.stdout)
        r = subprocess.run(["bash", "-c", f'. "{ROOT}/wspolne/tryb.sh"; tryb_sprawdz_hosta konzoleto-host --herdr; '
                            'tryb_opis_hosta konzoleto-host --herdr'], env=self.env(SSH_WYNIK="brak_herdr", KONZOLETO_LANG="en"),
                           capture_output=True, text=True, timeout=30)
        self.assertIn("herdr is not there", r.stdout)
        self.assertIn("bash install.sh herdr-lokalnie", r.stdout)

    # --- doctor ------------------------------------------------------------------------------------------------------
    def doctor(self, **extra):
        return self.inst("doctor", **extra).stdout

    def test_doctor_pokazuje_tryb(self):
        self.assertIn("[nie dotyczy] tryb (skąd herdr): nie wybrano (zachowanie domyślne)", self.doctor())
        self.assertEqual(self.wywolania("ssh"), [])                              # bez trybu ssh doctor nie łączy się nigdzie
        os.makedirs(self.cfg)
        with open(os.path.join(self.cfg, "tryb"), "w") as f:
            f.write("ssh\n")
        out = self.doctor(SSH_WYNIK="nieosiagalny")
        self.assertIn("[OK] tryb (skąd herdr): ssh — herdr na hoście konzoleto-host", out)
        self.assertIn("[BŁĄD] host herdr: host konzoleto-host jest nieosiągalny", out)
        self.assertIn("ConnectTimeout=5", self.wywolania("ssh")[0])
        self.assertIn("[OK] host herdr: host konzoleto-host odpowiada, herdr jest na hoście", self.doctor())
        with open(os.path.join(self.cfg, "tryb"), "w") as f:
            f.write("lokalnie\n")
        os.makedirs(self.lbin)
        shutil.copy(self.payload, os.path.join(self.lbin, "herdr"))
        os.chmod(os.path.join(self.lbin, "herdr"), 0o755)
        out = self.doctor()
        self.assertIn("[OK] herdr lokalnie: 0.9.5 (zgodna z przypiętą 0.9.5)", out)
        self.assertIn("agent AI", out)
        with open(os.path.join(self.cfg, "tryb"), "w") as f:
            f.write("brak\n")
        self.assertIn("[UWAGA] tryb (skąd herdr): brak", self.doctor())
        self.assertIn("mode (where herdr comes from)", self.doctor(KONZOLETO_LANG="en"))

    # --- start.sh (pierwsze polecenie sesji tmux) -------------------------------------------------------------------
    def start(self, tryb, **extra):
        d = os.path.join(self.home, ".config", "menuo-deck")
        os.makedirs(d, exist_ok=True)
        shutil.copy(os.path.join(ROOT, "menuo-deck", "start.sh"), d)
        shutil.copy(os.path.join(ROOT, "wspolne", "jezyk.sh"), d)
        os.makedirs(self.cfg, exist_ok=True)
        with open(os.path.join(self.cfg, "tryb"), "w") as f:
            f.write(tryb + "\n")
        return subprocess.run(["bash", os.path.join(d, "start.sh")], env=self.env(**extra), capture_output=True, text=True,
                              timeout=30)

    def test_start_sh_wedlug_trybu(self):
        r = self.start("brak")
        self.assertIn("akordy pada nie są obsługiwane bez herdr; uruchom `bash install.sh tryb`", r.stdout)
        self.assertIn("pad chords are not handled without herdr", self.start("brak", KONZOLETO_LANG="en").stdout)
        self.start("ssh")
        self.assertTrue(self.wywolania("ssh")[0].startswith("ssh -t konzoleto-host sh -lc"), self.wywolania("ssh"))
        self.assertIn("połączenie z konzoleto-host się nie udało", self.start("ssh", SSH_WYNIK="kod255").stdout)
        r = self.start("lokalnie")
        self.assertIn("nie ma herdr", r.stdout)
        os.makedirs(self.lbin)
        shutil.copy(self.payload, os.path.join(self.lbin, "herdr"))
        os.chmod(os.path.join(self.lbin, "herdr"), 0o755)
        open(self.log, "w").close()
        self.start("lokalnie")
        self.assertEqual(self.wywolania("herdr"), ["herdr "])

    def test_menuo_deck_instaluje_start_sh(self):
        r = subprocess.run(["bash", os.path.join(ROOT, "menuo-deck", "install.sh")], env=self.env(), capture_output=True,
                           text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        for n in ("start.sh", "jezyk.sh"):
            self.assertTrue(os.path.isfile(os.path.join(self.home, ".config", "menuo-deck", n)), n)
        subprocess.run(["bash", os.path.join(ROOT, "menuo-deck", "uninstall.sh")], env=self.env(), capture_output=True, timeout=30)
        self.assertFalse(os.path.exists(os.path.join(self.home, ".config", "menuo-deck", "start.sh")))


# ---- TASK-22: popupy herdr po angielsku (ściągawka, przykładowe menu, teksty skryptów herdr/bin) ----
_DIAKRYTYKI = re.compile("[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]")
_TEZ_PO_ANGIELSKU = {"Enter", "Esc", "Backspace", "Zoom", "?", "!"}      # te same w obu językach


class SciagawkaAngielska(unittest.TestCase):
    """herdr/sciagawka.en.tsv: komplet tłumaczeń bez dotykania wiązań i liczników; popup wybiera język jak wspolne/jezyk.sh."""
    EN = os.path.join(HERDR, "sciagawka.en.tsv")

    def _tabele(self):
        S = _sciagawka_lib()
        return S, S.wczytaj(SCIAGAWKA_TSV), S.tlumaczenia(self.EN)

    def test_kazdy_wiersz_ma_tlumaczenie_i_nic_ponadto(self):
        S, wiersze, (tl, sek) = self._tabele()
        self.assertEqual({(w.sekcja, w.przycisk) for w in wiersze}, set(tl), "tłumaczenia ≠ wiersze sciagawka.tsv (klucz = sekcja + przycisk)")
        for (sekcja, przycisk), (opis, przycisk_en) in tl.items():
            self.assertTrue(opis.strip(), (sekcja, przycisk))
            self.assertIsNone(_DIAKRYTYKI.search(opis + przycisk_en), "polski znak w angielskim tekście: %s / %s" % (sekcja, przycisk))
        widoczne = {w.sekcja for w in wiersze} - {"-", S.PODSTAWY}
        self.assertEqual(widoczne, set(sek), "każda zakładka ma angielską nazwę (@sekcja) i nic ponadto")
        self.assertTrue(all(v.strip() and not _DIAKRYTYKI.search(v) for v in sek.values()))
        for w in wiersze:           # przycisk z polskim słowem musi mieć angielski zapis
            if _DIAKRYTYKI.search(w.przycisk) or re.search(r"trzymane|stuknięcie|lewa|prawa|lewy|prawy", w.przycisk):
                self.assertTrue(tl[(w.sekcja, w.przycisk)][1], "przycisk „%s” bez angielskiego zapisu" % w.przycisk)

    def test_tlumaczenie_nie_zmienia_wiazan_ani_licznikow(self):
        S, wiersze, (tl, _sek) = self._tabele()
        en = S.przetlumacz(wiersze, tl)
        self.assertEqual(len(en), len(wiersze))
        for a, b in zip(wiersze, en):
            self.assertEqual((a.sekcja, a.wiazania, a.licznik), (b.sekcja, b.wiazania, b.licznik))
            if a.opis not in _TEZ_PO_ANGIELSKU:
                self.assertNotEqual(a.opis, b.opis, "nieprzetłumaczony opis: %s" % a.opis)
        zdarz = [(1000 + 10 * i, m, g, "deck") for i in range(8) for m, g in
                 (("menu", "menu"), ("koło", "prompty"), ("zdarzenie", "nowe-okno"), ("zdarzenie", "zadania"), ("koło", "komendy"))]
        kat = {"menu"}
        pl = S.policz(wiersze, zdarz, kategorie=kat)
        ang = S.policz(en, zdarz, kategorie=kat)
        self.assertTrue(pl)
        self.assertEqual([pl.get(a.przycisk, 0) for a in wiersze], [ang.get(b.przycisk, 0) for b in en])   # klucz licznika ≠ opis
        self.assertEqual(S.nauka(wiersze, pl), S.nauka(en, ang))

    def test_brak_tlumaczenia_to_polski_opis(self):
        S = _sciagawka_lib()
        w = [S.Wiersz(["pisanie", "Y", "pierwszy prompt", "x", "-"]), S.Wiersz(["pisanie", "Z", "bez tłumaczenia", "x", "-"])]
        tl = {("pisanie", "Y"): ("first prompt", "")}
        en = S.przetlumacz(w, tl)
        self.assertEqual([x.opis for x in en], ["first prompt", "bez tłumaczenia"])
        self.assertEqual(S.tlumaczenia("/nie/ma/takiego.tsv"), ({}, {}))
        self.assertEqual(S.nazwa_zakladki("opanowane (3)", {}, "en"), "mastered (3)")
        self.assertEqual(S.nazwa_zakladki("widok", {"widok": "view"}, "en"), "view")
        self.assertEqual(S.nazwa_zakladki("nieznana", {}, "en"), "nieznana")
        self.assertEqual(S.nazwa_zakladki("widok", {"widok": "view"}, "pl"), "widok")
        self.assertEqual(S.powod("Claude Code w panelu", "en"), "Claude Code in the pane")
        self.assertEqual(S.powod("panel przewinięty", "en"), "pane scrolled back")
        self.assertEqual(S.powod("powłoka w panelu", "pl"), "powłoka w panelu")

    def ekrany(self, lang, w=103, h=30, **env):
        e = {**os.environ, "KONZOLETO_LANG": lang, "XDG_DATA_HOME": tempfile.mkdtemp(), **env}
        r = subprocess.run([sys.executable, "-B", SCIAGAWKA, "--tekst", str(w), str(h), SCIAGAWKA_TSV],
                           capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.removesuffix("\n").split("\n\f\n")

    def test_popup_po_angielsku_i_po_polsku(self):
        S, wiersze, (tl, sek) = self._tabele()
        for w, h in ((82, 26), (103, 30)):
            pl, en = self.ekrany("pl", w, h), self.ekrany("en", w, h)
            self.assertEqual(len(pl), len(en))
            caly = "\n".join(en)
            for e in en:
                linie = e.split("\n")
                self.assertEqual(len(linie), h, e)
                self.assertTrue(all(len(x) <= w for x in linie), e)
                self.assertIn("PAD CHEAT SHEET · ", e)
                self.assertIn("≡ held cheat sheet", e)
                self.assertNotIn("…", e, "ucięty tekst (%d × %d):\n%s" % (w, h, e))
                self.assertNotIn("ŚCIĄGAWKA", e)
                self.assertIn(" of 4  R1", e)
            for ez in pl:
                self.assertIn("ŚCIĄGAWKA PADA · ", ez)
            for sekcja, przycisk, opis, _w, _l in wiersze:
                if sekcja in ("-", "podstawy"):
                    continue
                opis_en, przycisk_en = tl[(sekcja, przycisk)]
                pierwszy = (przycisk_en or przycisk).split("  ·  ")[0]
                self.assertTrue(any(ln.lstrip().startswith(pierwszy) and ln.rstrip().endswith(opis_en) for ln in caly.split("\n")),
                                "brak wiersza „%s … %s”" % (pierwszy, opis_en))
            for nazwa in sek.values():
                self.assertIn("PAD CHEAT SHEET · " + nazwa.upper(), caly)

    def test_angielski_bez_tlumaczen_wraca_do_polskich_opisow(self):
        en = "\n".join(self.ekrany("en", HERDR_SCIAGAWKA_EN_TSV="/nie/ma/takiego.tsv"))
        self.assertIn("PAD CHEAT SHEET · PISANIE", en)           # interfejs po angielsku, treść z brakującego pliku po polsku
        self.assertIn("kasuj linię", en)

    def test_wybor_jezyka_jak_w_bashu(self):
        lib = os.path.join(HERDR, "lib")
        sys.path.insert(0, lib)
        import konzoleto_sciezki as K
        with tempfile.TemporaryDirectory() as home:
            os.makedirs(os.path.join(home, ".config", "konzoleto"))
            plik = os.path.join(home, ".config", "konzoleto", "lang")
            przypadki = [
                ({"KONZOLETO_LANG": "en"}, None), ({"KONZOLETO_LANG": "pl"}, None), ({"KONZOLETO_LANG": "pl_PL.UTF-8", "LANG": "en_US.UTF-8"}, None),
                ({"KONZOLETO_LANG": "en", "LANG": "pl_PL.UTF-8"}, None), ({"KONZOLETO_LANG": "", "LANG": "pl_PL.UTF-8"}, None),
                ({"LANG": "C"}, None), ({"LANG": "C.UTF-8"}, None), ({"LANG": "eo.UTF-8"}, None), ({}, None), ({"LANG": "pl"}, None),
                ({"LC_ALL": "pl_PL.UTF-8", "LANG": "en_US.UTF-8"}, None), ({"LC_ALL": "C", "LANG": "pl_PL.UTF-8"}, None),
                ({"LC_MESSAGES": "pl-PL", "LANG": "en_US"}, None), ({"LANG": "PL_PL"}, None), ({"LANG": "plx"}, None), ({"LANG": "pl@euro"}, None),
                ({"LANG": "en_US.UTF-8"}, "pl\n"), ({"LANG": "pl_PL.UTF-8"}, " en \n"), ({"KONZOLETO_LANG": "en"}, "pl\n"),
                ({"LANG": "pl_PL.UTF-8"}, "\n"), ({"LANG": "en"}, "pl_PL.UTF-8"), ({"LC_ALL": "pl"}, "en"),
            ]
            for env, lang_plik in przypadki:
                if lang_plik is None:
                    if os.path.exists(plik):
                        os.remove(plik)
                else:
                    with open(plik, "w") as f:
                        f.write(lang_plik)
                e = {**env, "HOME": home}
                r = subprocess.run(["bash", "-c", '. "$1"; echo "$KONZOLETO_JEZYK"', "_", os.path.join(ROOT, "wspolne", "jezyk.sh")],
                                   env={**e, "PATH": os.environ["PATH"]}, capture_output=True, text=True)
                self.assertEqual(K.jezyk(e), r.stdout.strip(), "rozjazd bash/Python dla %r (plik lang %r)" % (env, lang_plik))


class DefaultMenuEnglish(unittest.TestCase):
    """herdr/menu.en.tsv and skroty.en.tsv: twins of the Polish defaults with English labels and prompts; the keys (tab, group,
    herdr action, command) are the same."""
    PL = os.path.join(HERDR, "menu.tsv")
    EN = os.path.join(HERDR, "menu.en.tsv")

    def test_te_same_klucze_inne_etykiety(self):
        pl, en = _menu_rows(self.PL), _menu_rows(self.EN)
        self.assertEqual(len(pl), len(en))
        for a, b in zip(pl, en):
            self.assertEqual(a[:2], b[:2], "zakładka i grupa to klucze (herdr-menu szuka grupy „prompty”)")
            akcja_pl, akcja_en = a[-1], b[-1]                       # without a 4th field the label is the action
            komenda = akcja_pl.startswith(("/", "herdr:", "klawisze:"))
            if komenda:
                self.assertEqual(akcja_pl, akcja_en, "commands and herdr actions are keys, not text")
            podpis_pl, podpis_en = a[2].partition(" ")[2] or a[2], b[2].partition(" ")[2] or b[2]
            if a[2] != "-" and not akcja_pl.startswith("/") and podpis_pl not in _TEZ_PO_ANGIELSKU and "→" not in a[2]:
                self.assertNotEqual(a[2], b[2], "nieprzetłumaczona etykieta: %s" % a[2])
            self.assertIsNone(_DIAKRYTYKI.search(podpis_en if a[0] == "koło" else b[2]), b)
            if a[0] == "koło":
                self.assertEqual(a[2].split(" ")[0], b[2].split(" ")[0], "the same glyph and emoji in both languages")
        prompty = [b for b in en if b[1].startswith(("prompty", "praca")) and b[2] != "-"]
        self.assertTrue(prompty and all(b[-1].isascii() for b in prompty))     # prompt (idzie do agenta) po angielsku

    def test_shortcuts_twin(self):
        pl, en = _menu_rows(os.path.join(HERDR, "skroty.tsv")), _menu_rows(os.path.join(HERDR, "skroty.en.tsv"))
        self.assertEqual([w[0] for w in pl], [w[0] for w in en])
        for a, b in zip(pl, en):
            self.assertEqual((len(a), len(b)), (3, 3))
            self.assertNotEqual(a[2], b[2])
            self.assertTrue(b[2].isascii(), b)

    def test_format_i_bez_rzeczy_autora(self):
        for w in _menu_rows(self.EN):
            self.assertIn(len(w), (3, 4), w)
            self.assertIn(w[0], ("menu", "koło"))

    def test_siatka_wczytuje_liste_po_angielsku(self):
        env = {"PATH": os.environ["PATH"], "HOME": tempfile.gettempdir(), "KONZOLETO_LANG": "en", "HERDR_MENU_UKLAD": "waski",
               "XDG_DATA_HOME": tempfile.mkdtemp()}
        r = subprocess.run([sys.executable, os.path.join(HERDR, "bin", "herdr-menu-siatka"), self.EN, "--tsv"],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("herdr:new_project", r.stdout)
        self.assertIn("New project", r.stdout)
        self.assertIn("MOST USED", r.stdout)                      # nagłówki kafli po angielsku, klucze grup bez zmian
        self.assertIn("\tprompty", r.stdout)

    def test_installer_does_not_copy_a_menu(self):
        """One source of truth: the default lives in herdr/ and is resolved by language at run time (lib/sciezki.sh), so the
        installer must not leave a copy in ~/.config/konzoleto that would never see an update."""
        with open(os.path.join(ROOT, "wspolne", "tryb.sh"), encoding="utf-8") as f:
            tryb = f.read()
        self.assertNotRegex(tryb, r"\bcp\b[^\n]*menu")
        self.assertNotIn("przyklad", tryb)
        self.assertFalse(os.path.exists(os.path.join(HERDR, "menu.przyklad.tsv")))


class TekstyPopupowHerdr(unittest.TestCase):
    """Teksty interfejsu skryptów herdr/bin po polsku i angielsku (TASK-22): herdr-menu (bash, HM_T_/HM_E_), herdr-tabmenu,
    herdr-menu-siatka, herdr-potwierdz (Python, konzoleto_sciezki.Teksty)."""

    def test_herdr_menu_pary_pl_en(self):
        with open(os.path.join(HERDR, "bin", "herdr-menu"), encoding="utf-8") as f:
            kod = f.read()
        t = dict(re.findall(r"^HM_T_(\w+)='(.*)'$", kod, re.M))
        e = dict(re.findall(r"^HM_E_(\w+)='(.*)'$", kod, re.M))
        self.assertTrue(t)
        self.assertEqual(set(t), set(e))
        for k in t:
            self.assertEqual(t[k].count("%s"), e[k].count("%s"), k)
            self.assertNotEqual(t[k], e[k], k)
            self.assertIsNone(_DIAKRYTYKI.search(e[k]), k)
        self.assertIn("jezyk_wybierz HM", kod)

    def test_teksty_python_pary_i_nazwy_kategorii(self):
        lib = os.path.join(HERDR, "lib")
        sys.path.insert(0, lib)
        import konzoleto_sciezki as K
        tab = {"a": ("po polsku", "in English"), "b": ("tylko polski", None), "c": ("x %d", "y %d")}
        self.assertEqual(dict(K.Teksty(tab, "pl")), {"a": "po polsku", "b": "tylko polski", "c": "x %d"})
        self.assertEqual(dict(K.Teksty(tab, "en")), {"a": "in English", "b": "tylko polski", "c": "y %d"})
        self.assertEqual(K.kategoria("prompty", "en"), "prompts")
        self.assertEqual(K.kategoria("prompty", "pl"), "prompty")
        self.assertEqual(K.kategoria("moja własna", "en"), "moja własna")      # własne kategorie użytkownika nie są tłumaczone
        for skrypt in ("herdr-tabmenu", "herdr-menu-siatka", "herdr-potwierdz", "herdr-sciagawka", "herdr-kolo"):
            with open(os.path.join(HERDR, "bin", skrypt), encoding="utf-8") as f:
                kod = f.read()
            for blok in re.findall(r"Teksty\(\{(.*?)\n?\}, ?\w*\)", kod, re.S):
                for k, pl, en in re.findall(r'"(\w+)": \(\s*"((?:[^"\\]|\\.)*)",\s*"((?:[^"\\]|\\.)*)"\)', blok):
                    self.assertEqual(pl.count("%"), en.count("%"), "%s: %s — różna liczba znaczników" % (skrypt, k))
                    self.assertIsNone(_DIAKRYTYKI.search(en), "%s: %s — polski znak w angielskim tekście" % (skrypt, k))

    def _siatka(self, lang, lista):
        env = {"PATH": os.environ["PATH"], "HOME": tempfile.gettempdir(), "KONZOLETO_LANG": lang, "HERDR_MENU_UKLAD": "waski",
               "XDG_DATA_HOME": tempfile.mkdtemp()}
        r = subprocess.run([sys.executable, os.path.join(HERDR, "bin", "herdr-menu-siatka"), lista, "--tsv"],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_siatka_naglowki_kafli(self):
        lista = os.path.join(HERDR, "menu.tsv")
        pl, en = self._siatka("pl", lista), self._siatka("en", lista)
        self.assertIn("NAJCZĘSTSZE", pl)
        self.assertIn("PROMPTY", pl)
        self.assertIn("MOST USED", en)
        self.assertIn("PROMPTS", en)
        self.assertNotIn("NAJCZĘSTSZE", en)
        self.assertIn("herdr:new_project", en)             # akcje to klucze: bez zmian
