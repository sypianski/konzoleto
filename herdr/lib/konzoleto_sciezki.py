"""Gdzie leżą dane konzoleto/herdr — dla skryptów herdr-* pisanych w Pythonie (odpowiednik sciezki.sh).

Skrypty są linkowane do ~/.local/bin, a Python ustawia sys.path[0] na katalog PRAWDZIWEGO pliku, więc
`herdr/lib` dodajemy względem niego:

    sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "lib"))
    import konzoleto_sciezki

Lookup order for a data file (first hit wins; the same as in sciezki.sh, a test compares them):
  1. environment variable (e.g. $HERDR_MENU_LIST)  explicit path
  2. ~/.config/konzoleto/<file>                    the user's own file; updates never touch it
  3. <repo>/private/<file>                         overlay kept in a private clone, never part of the public release
                                                   (another directory: $KONZOLETO_PRIVATE_DIR)
  4. <repo>/herdr/<file>                           neutral default shipped with the repo; menu.tsv and skroty.tsv have
                                                   an English twin (menu.en.tsv, skroty.en.tsv) used when jezyk() is "en"
"""
import os
import re

REPO_HERDR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def config_dir(base):
    """~/.config/konzoleto; until the first install after an update with git alone (wspolne/migrate.sh) the settings are
    still under the former name, konsoleto."""
    new, former = os.path.join(base, "konzoleto"), os.path.join(base, "konsoleto")
    return former if not os.path.isdir(new) and os.path.isdir(former) else new


CONFIG = config_dir(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"))
PRIVATE = os.environ.get("KONZOLETO_PRIVATE_DIR") or os.path.join(os.path.dirname(REPO_HERDR), "private")
LOCALIZED = ("menu.tsv", "skroty.tsv")      # defaults with an English twin: <name>.en.tsv next to <name>.tsv


def default_file(name):
    """Neutral default from herdr/ in the repo; for LOCALIZED names the English twin when the language is English."""
    if name in LOCALIZED and jezyk() == "en":
        en = os.path.join(REPO_HERDR, name[:-len(".tsv")] + ".en.tsv")
        if os.path.isfile(en):
            return en
    return os.path.join(REPO_HERDR, name)


def plik(nazwa, zmienna=None):
    """Path of a data file: environment variable, ~/.config/konzoleto/<name>, <repo>/private/<name>, then the default."""
    if zmienna and os.environ.get(zmienna):
        return os.environ[zmienna]
    for katalog in (CONFIG, PRIVATE):
        wlasny = os.path.join(katalog, nazwa)
        if os.path.isfile(wlasny):
            return wlasny
    return default_file(nazwa)


def outside_file(name, variable=None):
    """Path of a file that belongs to something outside this repo (e.g. the author's icon map), or "" when none is set up.
    The environment variable gives the path itself; <name> (e.g. icon-map.path) in ~/.config/konzoleto or <repo>/private is
    a text file with the path in its first line. No default: without that file the features that need it stay hidden."""
    if variable and variable in os.environ:
        return os.environ[variable]
    for directory in (CONFIG, PRIVATE):
        try:
            with open(os.path.join(directory, name), encoding="utf-8") as f:
                path = os.path.expanduser(f.readline().strip())
        except OSError:
            continue
        return path if os.path.isfile(path) else ""
    return ""


def hook(event):
    """Path of an own program for the event, or "" (konzoleto_hook of sciezki.sh, where the events are listed)."""
    for directory in (CONFIG, PRIVATE):
        path = os.path.join(directory, "hooks", event)
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return ""


def menu_list():
    return plik("menu.tsv", "HERDR_MENU_LIST")


def skill_rows():
    """Rows of skills-menu.tsv for the menu: [[tab, group, label, action], …]. The notes of the installer (wspolne/skills.sh)
    decide, not the name alone: the user's own skill called e.g. "decide" may do something else. A skill of ours installed next
    to it is started as /konzoleto-decide; the user's own one gets the row only when they chose that."""
    notes = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"), "steamdeck", "skills")

    def names(file, cut):
        """Skills (directory names) whose SKILL.md is in this note and still exists."""
        try:
            with open(os.path.join(notes, file), encoding="utf-8") as f:
                paths = [line.rstrip("\n")[cut:] for line in f]
        except OSError:
            return set()
        return {os.path.basename(os.path.dirname(p)) for p in paths if p.endswith("/SKILL.md") and os.path.isfile(p)}

    ours, own, out = names("installed.sha256", 66), names("own", 0), []      # 66 = the checksum and two spaces
    if not ours and not own:
        return []
    with open(os.path.join(REPO_HERDR, "skills-menu.tsv"), encoding="utf-8") as f:
        rows = [line.rstrip("\n").split("\t") for line in f if line.strip() and not line.startswith("#")]
    for skill, *row in rows:
        if "konzoleto-" + skill in ours:
            out.append(row[:2] + [field.replace("/" + skill, "/konzoleto-" + skill) for field in row[2:]])
        elif skill in ours or skill in own:
            out.append(row)
    return out


def menu_lines(path):
    """Lines of a menu list. The default lists of the repo also get the rows of the installed skills (skills-menu.tsv): a
    wheel row replaces the first empty field of its set, a menu row goes to the end. Any other list comes back unchanged."""
    lines = read_lines(path)
    if os.path.realpath(path) not in [os.path.join(REPO_HERDR, n) for n in ("menu.tsv", "menu.en.tsv")]:
        return lines
    for tab, group, label, action in skill_rows():
        row = "\t".join((tab, group, label, action))
        if tab != "koło":
            lines.append(row)
        elif "\t".join((tab, group, "-")) in lines:
            lines[lines.index("\t".join((tab, group, "-")))] = row
    return lines


def ikony_dla(lista):
    """menu-ikony.tsv next to the given list; when missing there (e.g. an own list without icons), by the usual order."""
    obok = os.path.join(os.path.dirname(os.path.abspath(lista)), "menu-ikony.tsv")
    return obok if os.path.isfile(obok) else plik("menu-ikony.tsv")


def usage_tsv():
    """Dziennik użycia menu (opis kolumn: sciezki.sh, konzoleto_dziennik)."""
    return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "herdr-menu", "usage.tsv")


USAGE_TAIL = 4 * 1024 * 1024        # the log only grows; this much of its end is years of use


def usage_rows(path=None):
    """[(epoch seconds, fields)] of the usage log, the last USAGE_TAIL bytes of it; lines without a time or too short are left out."""
    from datetime import datetime
    rows = []
    try:
        with open(path or usage_tsv(), "rb") as f:
            size = f.seek(0, os.SEEK_END)
            f.seek(max(0, size - USAGE_TAIL))
            if size > USAGE_TAIL:
                f.readline()                                 # most likely cut in the middle
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return rows
    for line in text.split("\n"):
        fields = line.split("\t")
        if len(fields) < 7:
            continue
        try:
            rows.append((datetime.fromisoformat(fields[0]).timestamp(), fields))
        except (ValueError, OverflowError, OSError):
            continue
    return rows


# What must never reach the terminal from a file, a pane or a model: characters that drive it or reorder the text.
UNSAFE = re.compile("[\x00-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069]")


def clean(text):
    return UNSAFE.sub("", text)


def read_lines(path):
    """Lines of a text file edited by hand: a BOM, CRLF and bytes that are not UTF-8 are no reason to close the popup."""
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        return f.read().split("\n")


def popup(main, *args):
    """Runs the main() of a popup. An unexpected error leaves one sentence on the screen for a moment and the details in
    errors.log next to the usage log; without that the window just vanishes and nobody knows why."""
    import sys
    try:
        code = main(*args)
    except Exception as e:                                                            # noqa: BLE001
        import time
        import traceback
        log = os.path.join(os.path.dirname(usage_tsv()), "errors.log")
        try:
            os.makedirs(os.path.dirname(log), exist_ok=True)
            with open(log, "w", encoding="utf-8") as f:
                f.write("%s %s\n%s" % (time.strftime("%Y-%m-%dT%H:%M:%S"), " ".join(sys.argv), traceback.format_exc()))
        except OSError:
            pass
        text = ("Błąd w %s: %s (szczegóły: %s)" if jezyk() == "pl" else "Error in %s: %s (details: %s)") % (
            os.path.basename(sys.argv[0]), clean(str(e) or type(e).__name__), log)
        say(text)
        code = 1
    sys.exit(code)


def say(text, seconds=2.5):
    """A sentence for the person in front of the popup, long enough to read. The caller may have redirected stdout and
    stderr, so it goes to the terminal; without a terminal (tests, a pipe) to stderr and without the pause."""
    import sys
    import time
    try:
        with open("/dev/tty", "w", encoding="utf-8") as tty:
            tty.write(text + "\n")
    except OSError:
        print(text, file=sys.stderr)
        return
    time.sleep(seconds)


def urzadzenie():
    """Stan herdr-urzadzenie (deck, deck:pion, mac): 8. kolumna dziennika. Without a saved state nobody has set up the detection
    (herdr-urzadzenie) and the entry counts as the Deck's: nothing else would let the cheat sheet learn."""
    try:
        with open(os.environ.get("HERDR_URZADZENIE_STAN") or os.path.expanduser("~/.cache/herdr-urzadzenie.ostatnie"),
                  encoding="utf-8") as f:
            state = f.read().strip()
    except OSError:
        state = ""
    return state or "deck"


def dziennik(menu, grupa, etykieta, akcja, kolumna=0, wiersz=1):
    """Wpis do dziennika użycia z urządzeniem; błąd zapisu nie przerywa akcji."""
    import time
    try:
        os.makedirs(os.path.dirname(usage_tsv()), exist_ok=True)
        with open(usage_tsv(), "a", encoding="utf-8") as f:
            f.write("\t".join([time.strftime("%Y-%m-%dT%H:%M:%S"), menu, grupa, str(kolumna), str(wiersz), etykieta, akcja,
                               urzadzenie()]) + "\n")
    except OSError:
        pass


def jezyk(env=None):
    """„pl” albo „en”: język popupów (TASK-22). Ta sama kolejność co wspolne/jezyk.sh (pilnuje tego test w tests/):
    KONZOLETO_LANG → pierwsza linia ~/.config/konzoleto/lang (bez białych znaków) → pierwsza niepusta z LC_ALL, LC_MESSAGES, LANG.
    Prefiks „pl” (pl, pl_PL.UTF-8, pl-PL…) → polski, wszystko inne (także pusty, C, POSIX) → angielski."""
    env = os.environ if env is None else env
    v = env.get("KONZOLETO_LANG", "")
    if not v:
        cfg = env.get("XDG_CONFIG_HOME") or os.path.join(env.get("HOME") or "/nonexistent", ".config")
        try:
            with open(os.path.join(config_dir(cfg), "lang"), encoding="utf-8") as f:
                v = "".join((f.readline() or "").split())
        except OSError:
            v = ""
    for nazwa in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if v:
            break
        v = env.get(nazwa, "")
    return "pl" if re.match(r"pl($|[_.@-])", v.lower()) else "en"


# Nazwy kategorii/kolumn menu po angielsku — TYLKO do wyświetlania: kluczem w menu.tsv, dzienniku i kodzie zostaje polska nazwa
# (herdr-menu szuka grupy „prompty”, liczniki ściągawki i frecency czytają nazwy z dziennika). Nazwa spoza tabeli (własna kategoria
# użytkownika) wraca bez zmian; własnego menu użytkownika nie tłumaczymy.
KATEGORIE_EN = {"najczęstsze": "most used", "często": "frequent", "szybkie": "quick", "prompty": "prompts", "komendy": "commands",
                "skille": "skills", "okna i projekty": "windows & projects", "panele": "panes", "nawigacja": "navigation",
                "deck": "deck", "herdr": "herdr", "narzędzia": "tools", "szukaj": "search",
                "praca": "work", "sesja": "session", "koło": "wheel",     # wheel sets of the default menu (herdr-kolo)
                "ostatnie": "recent", "bez grupy": "no group"}            # columns of the project picker (herdr-projekty)


def kategoria(nazwa, lang=None):
    """Nazwa kategorii menu na ekranie w danym języku (domyślnie z jezyk())."""
    return KATEGORIE_EN.get(nazwa, nazwa) if (lang or jezyk()) == "en" else nazwa


class Teksty(dict):
    """Teksty interfejsu skryptu w dwóch językach w jednym miejscu: Teksty({"klucz": ("po polsku", "in English")}, jezyk)["klucz"].
    Brak angielskiego odpowiednika (None albo pusty) = polski, nigdy pusty tekst."""

    def __init__(self, tabela, lang=None):
        lang = lang or jezyk()
        super().__init__((k, (v[1] if lang == "en" and len(v) > 1 and v[1] else v[0])) for k, v in tabela.items())
        self.lang = lang
