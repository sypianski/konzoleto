"""Testy formularza herdr-nowy-projekt: logika (slug, kontrola) i pełny przebieg w pty z atrapami herdr, gh, backlog, herdr-gen.

Pełny przebieg wymaga modułu pyte (emulator terminala); bez niego testy pty są pomijane. Wszystko dzieje się w tymczasowym
HOME, więc prawdziwe projekty, hook ikon i lista auto-commitu nie są ruszane.
"""
import importlib.machinery
import importlib.util
import os
import pty
import select
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

try:
    import pyte
except ImportError:  # pragma: no cover
    if os.environ.get("KONZOLETO_TESTS_STRICT") == "1":       # before a release: a skipped wizard must not look like a tested one
        raise
    pyte = None

os.environ["KONZOLETO_LANG"] = "pl"      # asercje po polsku; popupy herdr wybierają język jak instalatory (TASK-22)

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SCRIPT = os.path.join(ROOT, "herdr", "bin", "herdr-nowy-projekt")
KEYS = {"up": "\x1b[A", "down": "\x1b[B", "right": "\x1b[C", "left": "\x1b[D", "tab": "\t", "btab": "\x1b[Z", "enter": "\r", "esc": "\x1b",
        "bs": "\x7f", "more": "\x12"}


def outside_env(home):
    """What the wizard takes from outside this repo, as files in the temporary HOME."""
    return {"HERDR_PROJECT_CATEGORIES": os.path.join(home, CATEGORIES),
            "HERDR_ICON_MAP": os.path.join(home, "dots/hooks/herdr-pane-label.sh"),
            "HERDR_AUTOCOMMIT_LIST": os.path.join(home, "setup/git/auto-commit-allow.txt")}


def load_module(home, **env):
    old = dict(os.environ)
    os.environ.update(outside_env(home), HOME=home, **env)     # read when the module loads
    try:
        loader = importlib.machinery.SourceFileLoader("np_test", SCRIPT)
        spec = importlib.util.spec_from_loader("np_test", loader)
        mod = importlib.util.module_from_spec(spec)
        sys.dont_write_bytecode = True
        loader.exec_module(mod)
        return mod
    finally:
        os.environ.clear()
        os.environ.update(old)


MAIN = "projects"                        # the first category of the fixture
CATEGORIES = "project-categories.tsv"    # fixture in the temporary HOME: the wizard must not depend on the repo's (or the author's) list


def make_home():
    home = tempfile.mkdtemp(prefix="np-home-")
    with open(os.path.join(home, CATEGORIES), "w") as f:
        f.write("# test fixture\nprojects\ntools\nwww\nsetup\ndots\texisting\n")
    for k in ("projects", "tools", "www", "setup", "dots/hooks", ".local/bin", "setup/git",
              ".config/herdr/plugins/config/cloudmanic.herdr-plus/projects"):
        os.makedirs(os.path.join(home, k), exist_ok=True)
    os.makedirs(os.path.join(home, "projects/zebra"))
    os.makedirs(os.path.join(home, "tools/istniejace"))
    proj = os.path.join(home, ".config/herdr/plugins/config/cloudmanic.herdr-plus/projects")
    with open(os.path.join(proj, "zebra.toml"), "w") as f:
        f.write('name = "zebra"\nworking_dir = "~/%s/zebra"\ngroup = "%s"\n\n[[tabs]]\nname = "terminal"\n' % (MAIN, MAIN))
    with open(os.path.join(home, "dots/hooks/herdr-pane-label.sh"), "w") as f:
        f.write('case "$PWD" in\n        "$HOME"/projects/zebra*)                                       printf \'⚖️\' ;;\n'
                '        # KREATOR-ANCHOR-OTHER: tu wstawia kreator\n        # KREATOR-ANCHOR-SETUP: tu też\nesac\n')
    with open(os.path.join(home, "setup/git/auto-commit-allow.txt"), "w") as f:
        f.write(home + "/tools/stato\n")
    bindir = os.path.join(home, ".local/bin")
    stubs = {
        "herdr-gen": '#!/bin/sh\necho "$*" >> "$HOME/gen.log"\nif [ "$1" = nazwy ]; then\n  case "$2" in *Inne*) printf "kolumno\\nduo\\ntrio\\nkvar\\nkvin\\n";; *) printf "spezo\\nkosto\\nbudjeto\\nkontabilo\\nmonuyo\\n";; esac\nelse\n'
                  '  case "$2" in *Inne*) printf "🐝\\n🐞\\n🐜\\n🦋\\n🐛\\n";; *) printf "💸\\n🧾\\n📒\\n💰\\n🏦\\n";; esac\nfi\n',
        "herdr": '#!/bin/sh\necho "herdr $*" >> "$HOME/stub.log"\n',
        "gh": '#!/bin/sh\ncase "$1 $2" in\n"auth status") echo "github.com"; echo "  ✓ Logged in to github.com account testuser (x)"; echo "  - Active account: true";;\n'
              '"auth token") echo tok;;\n*) echo "gh $* GH_TOKEN=$GH_TOKEN" >> "$HOME/stub.log";;\nesac\n',
        "backlog": '#!/bin/sh\necho "backlog $*" >> "$HOME/stub.log"\nmkdir -p backlog\n',
    }
    for n, body in stubs.items():
        p = os.path.join(bindir, n)
        with open(p, "w") as f:
            f.write(body)
        os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
    return home


class Logika(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = make_home()
        cls.m = load_module(cls.home)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.home, ignore_errors=True)

    def test_slug_ascii(self):
        s = self.m.slugify
        self.assertEqual(s("Mój Nowy Projekt")[0], "moj-nowy-projekt")
        self.assertEqual(s("Zażółć gęślą jaźń")[0], "zazolc-gesla-jazn")
        self.assertEqual(s("  a__b  c ")[0], "a-b-c")
        self.assertEqual(s("日本"), ("", []))
        self.assertEqual(s("spezo"), ("spezo", []))
        self.assertEqual(s("Mój")[1], [("ó", "o")])
        self.assertEqual(s("a" * 39 + "-bcd")[0], "a" * 39)                # cut at 40 without a hanging hyphen

    def test_kontrola_nazwy(self):
        m = self.m
        st = m.Stan()
        self.assertIn("brak nazwy", m.sprawdz(st)["blokada"])
        st.nazwa = "zebra"
        sp = m.sprawdz(st)
        self.assertIn("katalog istnieje", sp["blokada"])
        self.assertIn("plik projektu istnieje", sp["blokada"])
        st.nazwa = "Świeży"
        sp = m.sprawdz(st)
        self.assertEqual(sp["blokada"], [])
        self.assertEqual(sp["nazwa"][0], "warn")

    def test_podprojekt_i_grupa(self):
        m = self.m
        st = m.Stan()
        st.nazwa = "dossier"
        st.kat = {"typ": "sub", "grupa": "projects", "rodzic_dir": os.path.join(self.home, "projects/zebra"), "rodzic_nazwa": "zebra", "etykieta": "zebra"}
        self.assertEqual(st.wyswietlana(), "zebra / dossier")
        self.assertEqual(st.plik_projektu(), "zebra-dossier.toml")
        self.assertEqual(st.grupa(), "projects")
        self.assertEqual(st.ikonka(), "")

    def test_the_file_of_a_subproject_stays_in_the_projects_directory(self):
        st = self.m.Stan()
        st.nazwa = "x"
        st.kat = {"typ": "sub", "grupa": "projects", "rodzic_dir": self.home, "rodzic_nazwa": "../../Zła/nazwa", "etykieta": "z"}
        self.assertEqual(st.plik_projektu(), "zlanazwa-x.toml")

    def test_names_from_files_and_from_the_generator_are_cleaned(self):
        home = make_home()
        self.addCleanup(shutil.rmtree, home, True)
        path = os.path.join(home, ".config/herdr/plugins/config/cloudmanic.herdr-plus/projects/bad.toml")
        with open(path, "w") as f:
            f.write('name = "a\\u001b]0;xb"\nworking_dir = "~/tools"\ngroup = "g\\u202eh"\n')
        with open(os.path.join(home, ".local/bin/herdr-gen"), "w") as f:
            f.write("#!/bin/sh\nprintf 'Here are your icons:\\n🐝\\n\\033[31m🐞\\n'\n")
        m = load_module(home)
        self.assertIn(("a]0;xb", "gh"), [(p["name"], p["group"]) for p in m.load_projects()])
        gen = m.Gen("emoji", "x")
        gen.t.join(10)
        self.assertEqual(gen.wynik, ["🐝"])

    def test_an_existing_directory_gets_no_backlog_without_the_program(self):
        home = make_home()
        self.addCleanup(shutil.rmtree, home, True)
        os.remove(os.path.join(home, ".local/bin/backlog"))
        m = load_module(home, PATH="/nonexistent")
        ui = m.UI(m.Stan(istniejacy=True))
        ui.ekran, ui.q = "kat", "istniejace"
        ui.klawisz("enter")
        self.assertEqual(ui.st.kat["dir"], os.path.join(home, "tools/istniejace"))
        self.assertNotIn("backlog", ui.st.dodatki)

    def test_no_polish_on_the_english_screens(self):
        os.environ["KONZOLETO_LANG"] = "en"
        self.addCleanup(os.environ.__setitem__, "KONZOLETO_LANG", "pl")
        m = load_module(self.home)
        for existing in (False, True):
            ui = m.UI(m.Stan(istniejacy=existing))
            ui.st.nazwa, ui.st.konta, ui.st.opis = "Mój", ["me", "you"], "opis"
            ui.st.ikony = ["⚖️"]
            ui.kol = [["one", "two"]]
            ui.gen_nazw = object()
            for name in ("form", "kat", "props", "dodatki", "card", "opis"):
                ui.ekran = name
                text = m.ANSI.sub("", ui.rysuj(100, 40)).replace("Mój", "").replace("ó → o", "").replace("opis", "")
                self.assertNotRegex(text, "[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ„]|wolna|konto|prywatne|szukaj|karta", (existing, name))

    def test_without_the_programs_and_files_from_outside_the_fields_are_gone(self):
        home = make_home()
        self.addCleanup(shutil.rmtree, home, True)
        for name in ("herdr-gen", "backlog"):
            os.remove(os.path.join(home, ".local/bin", name))
        m = load_module(home, HERDR_ICON_MAP="", HERDR_AUTOCOMMIT_LIST="", PATH="/nonexistent")
        self.assertEqual(m.EXTRAS, {"git", "claude"})
        st = m.Stan()
        self.assertEqual([k for k, _, _ in st.dostepne_dodatki()], ["git", "claude"])
        self.assertEqual(m.UI(st).widoczne(), ["nazwa", "kat", "dodatki", "dalej"])

    def test_the_icon_map_gets_no_shell_code(self):
        m, st = self.m, self.m.Stan()
        before = Path(m.HOOK).read_text()
        for name, icon in (("ok", "'; touch x; '"), ("ok", "a"), ('a"$(id)', "🐝")):
            st.nazwa, st.ikony = "x", [icon]
            st.kat = dict(st.kat, typ="dir", dir=os.path.join(self.home, "projects", name))
            with self.assertRaises(RuntimeError):
                m.dopisz_ikone(st)
        self.assertEqual(Path(m.HOOK).read_text(), before)

    def test_fuzzy(self):
        f = self.m.fuzzy
        self.assertIsNotNone(f("zeb", "zebra projects"))
        self.assertIsNotNone(f("zbr", "zebra"))
        self.assertIsNone(f("zzzz", "zebra"))


@unittest.skipIf(pyte is None, "brak pyte")
class Przebieg(unittest.TestCase):
    def setUp(self):
        self.home = make_home()
        self.screen = pyte.Screen(100, 30)
        self.stream = pyte.Stream(self.screen)

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def start(self, *args, size=(30, 100)):
        self.screen = pyte.Screen(size[1], size[0])
        self.stream = pyte.Stream(self.screen)
        pid, fd = pty.fork()
        if pid == 0:
            env = dict(os.environ, HOME=self.home, PATH=os.path.join(self.home, ".local/bin") + ":/usr/bin:/bin", TERM="xterm",
                       GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="t@t",
                       **dict(outside_env(self.home), **getattr(self, "env", {})))
            os.execvpe(sys.executable, [sys.executable, SCRIPT, *args], env)
        import fcntl, struct, termios
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", size[0], size[1], 0, 0))
        self.pid, self.fd = pid, fd
        self.pump(1.0)

    def pump(self, t=0.5):
        end = time.time() + t
        while time.time() < end:
            if select.select([self.fd], [], [], 0.05)[0]:
                try:
                    data = os.read(self.fd, 65536)
                except OSError:
                    return
                if not data:
                    return
                self.stream.feed(data.decode("utf-8", "ignore"))

    def send(self, *keys, wait=0.35):
        for k in keys:
            os.write(self.fd, KEYS.get(k, k).encode())
            self.pump(0.12)
        self.pump(wait)

    def text(self):
        return "\n".join(l.rstrip() for l in self.screen.display)

    def finished(self):
        try:
            pid, _ = os.waitpid(self.pid, os.WNOHANG)
        except ChildProcessError:
            return True
        return pid != 0

    def p(self, *parts):
        return os.path.join(self.home, *parts)

    def test_nowy_projekt_cala_sciezka(self):
        self.start()
        self.send(*"Mój wydatki")
        t = self.text()
        self.assertIn("moj-wydatki", t)
        self.assertIn("ASCII", t)
        self.send("tab", wait=1.5)
        t = self.text()
        self.assertIn("Propozycje nazw", t)
        self.assertIn("spezo", t)
        self.send("more", wait=1.5)                     # kolejna kolumna dochodzi, stara zostaje
        t = self.text()
        self.assertIn("spezo", t)
        self.assertIn("kolumno", t)
        self.send("left", "enter")                      # pierwsza kolumna, pierwszy wiersz; fokus przeskakuje pole propozycji na Kategorię
        self.assertIn("spezo", self.text())
        self.send("enter")
        self.assertIn("podprojekt w", self.text())
        self.send(*"tool")
        self.send("enter")
        self.assertIn("tools", self.text())
        self.send("down", wait=1.5)                     # → Ikonka, generuje
        t = self.text()
        self.assertIn("💸", t)
        self.send("right")                              # druga ikonka
        self.send("r", wait=1.5)         # kolejny rząd pod spodem
        t = self.text()
        self.assertIn("🐝", t)
        self.assertIn("💸", t)
        self.send("enter", "enter")                     # → Dodatki → lista
        self.assertIn("Co jeszcze założyć", self.text())
        self.send("esc")                                # dodatki gotowe
        self.send("down", "enter")                      # Dalej → karta
        t = self.text()
        self.assertIn("Utworzyć projekt?", t)
        self.assertIn("testuser/spezo", t)
        self.send("enter", wait=3.0)
        d = self.p("tools", "spezo")
        self.assertTrue(os.path.isdir(os.path.join(d, ".git")))
        self.assertTrue(os.path.isdir(os.path.join(d, "backlog")))
        self.assertTrue(os.path.isfile(os.path.join(d, "CLAUDE.md")))
        with open(self.p(".config/herdr/plugins/config/cloudmanic.herdr-plus/projects/spezo.toml")) as f:
            toml = f.read()
        self.assertIn('group = "tools"', toml)
        self.assertNotIn("backlog.md", toml)              # no tab for the backlog, only the directory
        with open(self.p("dots/hooks/herdr-pane-label.sh")) as f:
            hook = f.read()
        self.assertIn('"$HOME"/tools/spezo*)', hook)
        self.assertLess(hook.index("KREATOR-ANCHOR-OTHER"), hook.index("tools/spezo"))
        with open(self.p("setup/git/auto-commit-allow.txt")) as f:
            self.assertIn(d, f.read().split("\n"))
        with open(self.p("stub.log")) as f:
            log = f.read()
        self.assertIn("gh repo create testuser/spezo --private", log)
        self.assertIn("GH_TOKEN=tok", log)
        self.assertIn("herdr workspace create --cwd %s --label spezo --focus" % d, log)
        self.assertTrue(self.finished() or self.pump(0.5) is None)

    def test_wysokie_okno_tresc_wysrodkowana_w_ograniczonym_prostokacie(self):
        self.start(size=(77, 78))                     # popup 64% na ekranie 9:16 to ok. 78×77 komórek
        self.send(*"wydatki")
        linie = self.text().split("\n")
        niepuste = [i for i, l in enumerate(linie) if l.strip()]
        self.assertGreaterEqual(niepuste[0], (77 - 40) // 2)           # treść zaczyna się po górnym marginesie
        self.assertLessEqual(niepuste[-1], (77 - 40) // 2 + 40)        # i kończy w obrębie 40 wierszy
        self.assertIn("propozycje", linie[niepuste[-1]])               # podpowiedź na dole prostokąta
        self.send("down", "down", "enter")
        self.assertIn("│", self.text())                                # w prostokącie 78×40 podgląd mieści się obok listy
        self.send("esc")

    def test_waskie_okno_podglad_pod_lista(self):
        self.start(size=(50, 60))
        self.send(*"wydatki")
        self.send("down", "down", "enter")
        t = self.text()
        self.assertIn("── podgląd ──", t)
        self.assertNotIn("│", t)
        self.send("esc")

    def test_poziome_okno_podglad_obok_listy(self):
        self.start(size=(30, 110))
        self.send(*"wydatki")
        self.send("down", "down", "enter")
        self.assertIn("│", self.text())
        self.send("esc")

    def test_zajeta_nazwa_blokuje_karte(self):
        self.start()
        self.send(*"zebra")
        self.assertIn("katalog już istnieje", self.text())
        self.send("down", "down", "down", wait=1.5)            # prop, kat, ikona (generuje)
        self.send("down", "down", "down", "enter")             # przyciski ikonki, dodatki, dalej, karta
        t = self.text()
        self.assertIn("Nie można zapisać", t)
        self.send("enter")
        self.assertFalse(self.finished())
        self.assertFalse(os.path.exists(self.p("stub.log")))

    def do_ikony(self, nazwa="wydatki"):
        """Wpisuje nazwę i staje na polu Ikonka (po załadowaniu pierwszych ikonek)."""
        self.send(*nazwa)
        self.send("down", "down", "down", wait=1.5)             # prop, kat, ikona
        self.assertIn("💸", self.text())

    def test_ikonka_opisz_samym_padem(self):
        """Bez żadnej litery-skrótu: ↓ na przyciski, → na „opisz”, Enter, wpis opisu, Enter."""
        self.start()
        self.do_ikony()
        self.send("down")                                       # pod ikonkami: przyciski
        t = self.text()
        self.assertIn("[ ✎ opisz ]", t)
        self.assertIn("Enter uruchom", t)
        self.send("right", "enter")
        self.assertIn("Opisz ikonkę", self.text())
        self.send(*"pszczoła")
        self.send("enter", wait=1.5)
        with open(self.p("gen.log")) as f:
            log = f.read()
        self.assertIn("Ikonka ma przedstawiać lub pasować do: pszczoła", log)
        t = self.text()
        self.assertIn("opis: pszczoła", t)
        self.assertIn("💸", t)                                  # lista zastąpiona nową (atrapa oddaje ten sam zestaw bez „Inne niż”)
        self.send("left", "enter", wait=1.5)                    # „więcej” pamięta opis i dokłada rząd
        with open(self.p("gen.log")) as f:
            ostatnia = f.read().strip().split("\n")[-1]
        self.assertIn("pszczoła", ostatnia)
        self.assertIn("Inne niż", ostatnia)
        self.assertIn("🐝", self.text())

    def test_ikonka_bez_ikonki_przyciskiem(self):
        self.start()
        self.do_ikony()
        self.send("down", "right", "right", "enter")            # ∅ bez ikonki
        self.assertIn("bez ikonki ✓", self.text())

    def test_dodatki_enter_przelacza_a_gotowe_zamyka(self):
        self.start()
        self.send(*"wydatki")
        self.send("down", "down", "down", wait=1.5)
        self.send("down", "down", "enter")                      # przyciski ikonki → dodatki → ekran dodatków
        self.assertIn("Co jeszcze założyć", self.text())
        self.send("enter")                                      # Enter na pierwszej pozycji (git init) odznacza ją
        t = self.text()
        self.assertIn("Co jeszcze założyć", t)
        self.assertIn("[ ] git init", t)
        self.send("down", "down", "down", "down", "down", "enter")   # [ Gotowe ]
        self.assertNotIn("Co jeszcze założyć", self.text())

    def test_karta_kursor_pada(self):
        self.start()
        self.send(*"wydatki")
        self.send("down", "down", "down", wait=1.5)
        self.send("down", "down", "down", "enter")              # przyciski ikonki → dodatki → dalej → karta
        self.assertIn("Utworzyć projekt?", self.text())
        self.send("up", "enter")                                # kursor na Dodatkach, Enter = edycja
        self.assertIn("Co jeszcze założyć", self.text())

    def test_propozycje_przycisk_wiecej(self):
        self.start()
        self.send(*"wydatki")
        self.send("down", wait=0.5)                             # pole „zaproponuj nazwy”
        self.send("enter", wait=1.5)
        self.assertIn("spezo", self.text())
        self.send("down", "down", "down", "down", "down", "enter", wait=1.5)    # 5 wierszy w dół = przycisk, Enter
        t = self.text()
        self.assertIn("kolumno", t)
        self.assertIn("spezo", t)

    def test_akordy_pada_l1_r1(self):
        self.start()
        self.send(*"wydatki")
        self.send("\x1b\x0f")                                  # R1 = ctrl+alt+o → pole dalej (propozycje)
        self.assertIn("Enter = propozycje nazw z opisu", self.text())      # kursor na polu propozycji
        self.send("\x1b\x06")                                  # L1 = ctrl+alt+f → pole wstecz
        self.assertIn("█", self.text())

    def test_esc_dwa_razy_przy_danych(self):
        self.start()
        self.send(*"abc")
        self.send("esc", wait=0.3)
        self.assertIn("Esc jeszcze raz", self.text())
        self.send("esc", wait=0.6)
        self.assertTrue(self.finished())
        self.assertFalse(os.path.exists(self.p("projects", "abc")))

    def test_podprojekt_dziedziczy_grupe_i_ikone(self):
        self.start()
        self.send(*"dossier")
        self.send("down", "down", "enter")
        self.send(*"zeb")
        self.send("enter")
        t = self.text()
        self.assertIn("podprojekt w zebra", t)
        self.assertNotIn("Ikonka", t)                           # podprojekt dziedziczy ikonkę, pola nie ma
        self.send("down", "down", "enter")                      # → Dodatki → Dalej → karta
        t = self.text()
        self.assertIn("dziedziczona po", t)
        self.send("enter", wait=2.0)
        with open(self.p(".config/herdr/plugins/config/cloudmanic.herdr-plus/projects/zebra-dossier.toml")) as f:
            toml = f.read()
        self.assertIn('name = "zebra / dossier"', toml)
        self.assertIn('group = "projects"', toml)
        with open(self.p("dots/hooks/herdr-pane-label.sh")) as f:
            self.assertNotIn("dossier", f.read())

    def test_istniejacy_katalog(self):
        self.start("--istniejacy")
        t = self.text()
        self.assertIn("Katalog do dodania", t)
        self.send(*"istniej")
        self.send("enter")
        t = self.text()
        self.assertIn("istniejace", t)
        self.send("down", "down", wait=1.5)                    # nazwa → prop → ikona (generuje)
        self.send("down", "down", "down", "enter", wait=0.5)   # przyciski ikonki → dodatki → dalej → karta
        t = self.text()
        self.assertIn("Utworzyć projekt?", t)
        self.send("enter", wait=2.5)
        with open(self.p(".config/herdr/plugins/config/cloudmanic.herdr-plus/projects/istniejace.toml")) as f:
            toml = f.read()
        self.assertIn('group = "tools"', toml)
        self.assertIn(self.p("tools", "istniejace"), toml)


if __name__ == "__main__":
    unittest.main()
