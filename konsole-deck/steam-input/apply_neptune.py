#!/usr/bin/env python3
"""URUCHAMIANY NA DECKU przy ZAMKNIĘTYM Steamie (wywołuje go apply-on-deck.sh).

Wgrywa szablon „Konsole Deck" dla wbudowanego kontrolera (controller_neptune) i przypisuje go
skrótowi non-Steam „konzoleto": wpisy {"konzoleto": template, "<appid>": template} w configsetach
neptune — tak samo jak vivaldi-deck robi to dla Vivaldi. The shortcut was called "Konsole" until 0.3.3: a shortcut
that still has that name (one the user added by hand; ours is renamed by skrot_konsole.py migruj) keeps the layout
under the key "konsole", and when no such shortcut is left that key and its layout files are removed. Steam czyta te pliki tylko przy
starcie i nadpisuje je z pamięci, stąd wymóg zamkniętego Steama. Kopie: *.konsole-neptune-bak.
A shortcut konzoleto did not create that already has a layout of its own is left alone; `uklad.sh shortcut-take-over`
(KONZOLETO_TAKE_OVER=1 here) replaces that layout, and a copy in LAYOUT_BACKUP comes back when konzoleto is uninstalled.
Wymaga vdf.py obok (kopiowany z ../../wspolne przez install-layout.sh).

Poza układem Konsole łata pliki klienta Steama dla klawiatury ekranowej (osk_toggle, osk_dpad, osk_qmark, osk_top):
≡ ma ją też chować, D-pad daje strzałki, jest klawisz „Wklej”, a w grze pojawia się u góry ekranu. Te łatki robi TYLKO
za zgodą „latki” (wspolne/zgoda.sh, plik ~/.config/konzoleto/zgoda-steam albo KONZOLETO_STEAM_ZGODA; TASK-16).

Polecenia poza wgrywaniem (TASK-16):
  apply_neptune.py stan     łatki klienta: nałożone | cofnięte | nigdy | nie dotyczy (tylko czyta)
  apply_neptune.py odcisk   odcisk buildu łatanych plików (nazwy, rozmiary, czasy) — uklad.sh nie powtarza nieudanej próby
  apply_neptune.py zgoda K  kod 0, gdy jest zgoda K (debug | latki | restart)
  apply_neptune.py usun     (odinstalowanie, przy ZAMKNIĘTYM Steamie) przywraca pliki klienta z kopii *.konsole-bak,
                            zdejmuje układ Konsole z szablonów i configsetów, kasuje nasze kopie
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent.parent / "wspolne"))   # w klonie repo vdf.py leży w ../../wspolne
import vdf  # noqa: E402

TPL = "controller_neptune_konsole.vdf"
PAD_TYPES = ("generic", "xbox360", "xboxone", "ps3", "ps4", "ps5", "switch_pro")  # patrz gen_generic.py
SHORTCUT = "konzoleto"
# former names, newest first: "konsoleto" until 0.7.x, "Konsole" until 0.3.3; served only while such a shortcut exists
LEGACY_SHORTCUTS = ("konsoleto", "Konsole")
# Skróty z tym samym układem pada (akordy ctrl+alt+litera trafiają do herdr-app tak samo jak do herdr w Konsole;
# Herdr dostaje wpis dopiero po dodaniu takiego skrótu do Steama)
SHORTCUTS = (SHORTCUT, *LEGACY_SHORTCUTS, "Herdr")
BAK = ".konsole-neptune-bak"

# Klawiatura ekranowa: gdy jest otwarta, Steam podmienia układ aplikacji na zestaw „Keyboard" z
# controller_base/basicui_neptune.vdf (appid 769), więc ≡ (button_escape) nie dochodzi do układu Konsole.
# W tym zestawie ≡ = START = przesunięcie klawiatury góra/dół (nie chowa); chowa B ("Keyboard B, Back").
OSK_OLD_TPL = "controller_neptune_osk_toggle.vdf"  # nieudana droga przez szablon + configset "769" — sprzątamy
OSK_OLD_APPID = "769"
OSK_START = b"game_action Keyboard START, Submit Text"
OSK_BACK = b"game_action Keyboard B, Back".ljust(len(OSK_START))  # ten sam rozmiar pliku (patrz osk_toggle)
OSK_LOCATION_KEY = "keyboard_initial_location_overlay"  # Ustawienia -> Klawiatura -> Pozycja początkowa (panel)
OSK_LOCATION = "center-top"

steam = Path(os.environ.get("KONZOLETO_STEAM_DIR") or Path.home() / ".local/share/Steam")
templates = steam / "controller_base/templates"
configs = steam / "steamapps/common/Steam Controller Configs"


STEAM_RUNS = "Steam działa — przy wyjściu nadpisze te pliki z pamięci"


JUST_STARTED = 5   # s; Steam reads the layouts and shortcuts only after its own update check and the login


def steam_runs():
    """Whether a running Steam would lose what we write. After apply-on-deck.sh closed Steam (KONZOLETO_STEAM_CLOSED) one that
    Game Mode has only just started does not count: it has not read these files yet."""
    r = subprocess.run(["pgrep", "-x", "steam"], capture_output=True, text=True)
    if r.returncode != 0:
        return False
    if os.environ.get("KONZOLETO_STEAM_CLOSED") != "1":
        return True
    ages = subprocess.run(["ps", "-o", "etimes=", "-p", ",".join(r.stdout.split())], capture_output=True, text=True).stdout.split()
    return not ages or any(int(a) >= JUST_STARTED for a in ages)


def zgoda(klucz):
    """Zgoda użytkownika (wspolne/zgoda.sh): KONZOLETO_STEAM_ZGODA wygrywa z plikiem; brak decyzji = brak zgody."""
    env = {x.strip() for x in os.environ.get("KONZOLETO_STEAM_ZGODA", "").split(",")}
    if klucz in env or env & {"wszystko", "all"}:
        return True
    if env & {"nie", "none", "nic"}:
        return False
    plik = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "konzoleto/zgoda-steam"
    wynik = False
    try:
        for linia in plik.read_text().splitlines():
            if linia.startswith(klucz + "="):
                wynik = linia.strip() == klucz + "=tak"
    except OSError:
        pass
    return wynik


def shortcut_appid(userdir, shortcut=SHORTCUT):
    """Appid (bez znaku) skrótu non-Steam o nazwie `shortcut` (domyślnie SHORTCUT) albo None."""
    sc = userdir / "config/shortcuts.vdf"
    if not sc.exists():
        return None
    fields = shortcut_fields(userdir, shortcut)
    return fields["appid"] & 0xFFFFFFFF if fields and "appid" in fields else None


def shortcut_fields(userdir, shortcut):
    """The fields of the shortcut named `shortcut`: the one konzoleto created when there are several; None when there is none."""
    import skrot_konsole   # here, not at the top: that module imports this one
    sc = userdir / "config/shortcuts.vdf"
    raw = sc.read_bytes() if sc.exists() else b""
    if not raw:
        return None
    found = None
    for _typ, _idx, entry in vdf.bloads(raw)[0][2]:
        fields = {k: v for _t, k, v in entry}
        if (fields.get("AppName") or fields.get("appname")) == shortcut:
            if skrot_konsole.nasz(entry):
                return dict(fields, ours=True)
            found = found or fields
    return found


def deck_configsets(cfg):
    """configset typu neptune + per-serial pliki kontrolera Decka (inne pady zostają)."""
    files = [cfg / "configset_controller_neptune.vdf"]
    for pref in sorted(cfg.glob("preferences_*.vdf")):
        if '"Steam Deck Controller"' in pref.read_text(errors="ignore"):
            files.append(cfg / f"configset_{pref.name[len('preferences_'):]}")
    return files


def pad_type(name):
    """Typ kontrolera Steama wg nazwy z preferences_* (Deck obsługuje deck_configsets)."""
    for needle, typ in (("DualSense", "ps5"), ("DualShock", "ps4"), ("Wireless Controller", "ps4"),
                        ("Switch Pro", "switch_pro"), ("Xbox 360", "xbox360"), ("Xbox", "xboxone")):
        if needle in name:
            return typ
    return "generic"


def pad_configsets(cfg):
    """{typ: [pliki configset]}: zestaw typu + plik per urządzenie (Steam zna je po serialu z preferences_*)."""
    out = {t: [cfg / f"configset_controller_{t}.vdf"] for t in PAD_TYPES}
    for pref in sorted(cfg.glob("preferences_*.vdf")):
        text = pref.read_text(errors="ignore")
        if '"Steam Deck Controller"' in text:
            continue
        m = re.search(r'"name"\s+"([^"]*)"', text)
        out[pad_type(m.group(1) if m else "")].append(cfg / f"configset_{pref.name[len('preferences_'):]}")
    return out


def configset_files(cfg):
    """Every configset this script writes for an account: the Deck's own controller and the external pads."""
    if not cfg.is_dir():
        return []
    return list(dict.fromkeys(deck_configsets(cfg) + [f for fs in pad_configsets(cfg).values() for f in fs]))


def config_section(root, f):
    """The list of entries of a configset; an empty file gets one, anything else unexpected stops the work on this file."""
    if not root:
        root.append(["controller_config", []])
    cc = vdf.get(root, "controller_config")
    if cc is None:
        raise ValueError(f"{f.name}: no controller_config section")
    return cc


# --- a layout that is not ours ---------------------------------------------------------------------------------------------
STATE_HOME = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
LAYOUT_BACKUP = STATE_HOME / "konzoleto/layout-backup"   # <account>/<key>/{entries.json,controller_*.vdf}
OUR_TEMPLATES = {TPL, OSK_OLD_TPL} | {f"controller_{t}_konsole.vdf" for t in PAD_TYPES}
OUR_LAYOUT = re.compile(rb'konsole-deck/steam-input/|"title"\s+"Konsole (?:Deck|Pad|PR)')


def layout_files(cfg, key):
    return sorted((cfg / key).glob("controller_*.vdf"))


def layout_entries(cfg, names):
    """{configset file name: [entries of `names`]} for one account."""
    out = {}
    for f in configset_files(cfg):
        if f.is_file():
            root = vdf.loads(f.read_text())
            found = [e for e in (vdf.get(root, "controller_config") or []) if e[0] in names]
            if found:
                out[f.name] = found
    return out


def entry_template(entry):
    return vdf.get(entry[1], "template") if isinstance(entry[1], list) else None


def foreign_layout(cfg, key, appid=None):
    """Does the shortcut (configset key, appid) have a layout, and none of it from konzoleto? main() gives every shortcut it
    serves our templates for the external pads, so one such entry means that the layout is ours, whatever Steam or the user
    has done to the file since."""
    entries = layout_entries(cfg, [key] + ([str(appid)] if appid else []))
    files = layout_files(cfg, key)
    if any(entry_template(e) in OUR_TEMPLATES for found in entries.values() for e in found):
        return False
    return bool(entries or files) and not any(OUR_LAYOUT.search(f.read_bytes()) for f in files)


def backup_layout(cfg, key, appid=None):
    """Keeps a layout that is about to be replaced (the first copy wins: it is the user's)."""
    d = LAYOUT_BACKUP / cfg.parent.name / key
    if (d / "entries.json").exists():
        return
    d.mkdir(parents=True, exist_ok=True)
    for f in layout_files(cfg, key):
        shutil.copy2(f, d / f.name)
    (d / "entries.json").write_text(json.dumps({"appid": appid, "entries": layout_entries(cfg, [key] + ([str(appid)] if appid else []))}))
    print(f"  kopia własnego układu skrótu „{key}”: {d}")


def restore_layouts(cfg):
    """Puts the backed-up layouts of an account back, under the name the shortcut has now."""
    account = cfg.parent.name
    for d in sorted((LAYOUT_BACKUP / account).glob("*")) if (LAYOUT_BACKUP / account).is_dir() else []:
        saved, key = json.loads((d / "entries.json").read_text()), d.name
        now = next((s.lower() for s in SHORTCUTS if saved["appid"]
                    and shortcut_appid(steam / "userdata" / account, s) == saved["appid"]), key)
        (cfg / now).mkdir(exist_ok=True)
        for f in d.glob("controller_*.vdf"):
            shutil.copy2(f, cfg / now / f.name)
        for name, found in saved["entries"].items():
            f = cfg / name
            root = vdf.loads(f.read_text()) if f.is_file() else []
            cc = config_section(root, f)
            found = [[now if k == key else k, v] for k, v in found]
            cc[:] = [e for e in cc if e[0] not in [k for k, _ in found]] + found
            vdf.write_file(f, vdf.dumps(root).encode())
        shutil.rmtree(d)
        print(f"  przywrócony własny układ skrótu „{now}”")


def patch(f, entries, tpl=TPL, autosave=()):
    """Zastępuje wpisy `entries`: szablonem `tpl` (None = tylko usuwa) albo, dla kluczy z `autosave`,
    wpisem autosave (układ leży wtedy w config/<klucz>/controller_<typ>.vdf, jak w Ludilo i Spektilo)."""
    if f.exists():
        bak = f.with_name(f.name + BAK)
        if not bak.exists():
            shutil.copy2(f, bak)
        root = vdf.loads(f.read_text())
    else:
        root = [["controller_config", []]]
    cc = config_section(root, f)
    cc[:] = [e for e in cc if e[0] not in entries]
    cc += [[k, [["autosave", "1"]]] for k in autosave]
    if tpl:
        cc += [[k, [["template", tpl]]] for k in entries if k not in autosave]
    vdf.write_file(f, vdf.dumps(root).encode())
    print(f"  configset: {f.name}")


OSK_LONG = b'\t\t\t\t\t"Long_Press"{"bindings"{"binding" "game_action Keyboard B"}}\r\n'


def osk_add_release(data):
    """Dokłada ≡ w zestawie Keyboard (grupa 20) Long_Press = B, żeby Full_Press (B) odpalał się przy PUSZCZENIU.
    Bez tego wciśnięcie ≡, które chowa klawiaturę, wraca do układu Konsole jako „świeże” i przy puszczeniu
    otwiera ją znowu (klawiatura znika na chwilę). Rozmiar pliku zostaje ten sam: dodane bajty kompensujemy
    usunięciem dopełnienia etykiety i wiodących tabulatorów w odległych liniach (CRLF)."""
    g = data.index(b'"id"\t\t"20"')
    i = data.index(b'"button_escape"', g)
    j = data.index(b'"binding"\t\t"game_action Keyboard B, Back', i)
    line_end = data.index(b"\r\n", j)
    m = re.compile(rb"\r\n\t+\}\r\n\t+\}\r\n").match(data, line_end)
    if not m:
        raise ValueError("nieoczekiwany układ bloku button_escape")
    label = re.compile(rb'"game_action Keyboard B, Back +"').match(data, data.index(b'"game_action Keyboard B, Back', j))
    out = data[:m.end()] + OSK_LONG + data[m.end():]
    out = out[:label.start()] + b'"game_action Keyboard B, Back"' + out[label.end():]
    need = len(out) - len(data)
    lo = out.index(b'"id"\t\t"20"')
    lines, pos, removed, res = out.split(b"\r\n"), 0, 0, []
    for ln in lines:
        start = pos
        pos += len(ln) + 2
        if removed < need and 200 < start < lo - 2000 and ln.startswith(b"\t\t\t\t\t"):
            ln, removed = ln[1:], removed + 1
        res.append(ln)
    out = b"\r\n".join(res)
    if removed != need or len(out) != len(data):
        raise ValueError(f"nie udało się zachować rozmiaru pliku ({removed}/{need})")
    return out


OSK_SETS = ("basicui_neptune.vdf",   # wbudowany kontroler Decka (Controller 15 w controller.txt)
            "basicui_gamepad.vdf")   # pady zewnętrzne: 8BitDo, DualSense… (Controller 0); tam przycisk, który otwiera
                                     # klawiaturę (button_escape = View/Select/Create), w zestawie Keyboard to też START


def osk_toggle(name="basicui_neptune.vdf"):
    """W zestawie Keyboard (controller_base/<name>) przycisk otwierający klawiaturę (≡ / View) ma ją też chować
    (B = Wstecz) zamiast ją przesuwać albo zatwierdzać tekst (START), i to przy PUSZCZENIU (osk_add_release).
    Steam czyta ten plik jako „Last Resort Path" dla appid 769 i NIE honoruje tu szablonu z configsetu
    (sprawdzone w logu), więc zmieniamy sam plik Valve.
    Przy każdym starcie Steam weryfikuje pliki klienta po ROZMIARZE (bootstrap_log: „is N bytes, expected M")
    i przywraca zmienione, dlatego edycja ma identyczną długość i zachowany czas modyfikacji.
    Kopia *.konsole-bak; aktualizacja klienta Steama przywróci oryginał — wtedy install-layout.sh wgrywa zmianę ponownie."""
    base = steam / "controller_base" / name
    if not base.exists():
        print(f"  {name}: brak pliku — pomijam")
        return
    data = base.read_bytes()
    if b'"Long_Press"{"bindings"' in data and not data.count(OSK_START):
        print(f"  {base.name}: ≡ już chowa klawiaturę przy puszczeniu")
        return
    if data.count(OSK_START) + data.count(OSK_BACK) != 1:
        print(f"  ! {base.name}: nie znalazłem jednoznacznie wiązania ≡ — pomijam przełącznik klawiatury")
        return
    bak = base.with_name(base.name + ".konsole-bak")
    if data.count(OSK_START) or not bak.exists():   # czysty build (Steam go właśnie przywrócił) → świeża kopia
        shutil.copy2(base, bak)
    out = osk_add_release(data.replace(OSK_START, OSK_BACK))
    assert len(out) == len(data)
    vdf.write_file(base, out, keep_times=True)
    print(f"  {base.name}: ≡ w zestawie Keyboard = B przy puszczeniu (chowa klawiaturę); kopia {bak.name}")


OSK_DPAD_GROUP = b'"id"\t\t"56"'  # D-pad w presecie Keyboard
OSK_DPAD_KEYS = {  # wiązanie Valve -> strzałka, jak D-pad w układzie Konsole (gen_deck.py)
    b"LEFTSTICK_UP": b"UP_ARROW", b"LEFTSTICK_DOWN": b"DOWN_ARROW",
    b"LEFTSTICK_LEFT": b"LEFT_ARROW", b"LEFTSTICK_RIGHT": b"RIGHT_ARROW",
}


def osk_dpad():
    """Przy otwartej klawiaturze D-pad ma działać jak w Konsole (strzałki), a nie przesuwać zaznaczenie klawisza
    (to zostaje na lewej gałce i trackpadach, grupy 27-29). Zmieniamy tylko grupę 56 (D-pad) w zestawie Keyboard.
    Rozmiar pliku bez zmian (patrz osk_toggle): krótszą akcję dopełniamy spacjami za etykietą."""
    base = steam / "controller_base/basicui_neptune.vdf"
    if not base.exists() or OSK_DPAD_GROUP not in base.read_bytes():
        print(f"  {base.name}: brak pliku albo grupy D-pada — pomijam D-pad klawiatury")
        return
    data = base.read_bytes()
    g = data.index(OSK_DPAD_GROUP)
    end = data.index(b'"group"', g)
    block, done = data[g:end], 0
    for old, key in OSK_DPAD_KEYS.items():
        m = re.search(rb'"game_action Keyboard ' + old + rb', (#Action_\w+)"', block)
        if not m:
            done += b"key_press " + key in block
            continue
        want = (b'"key_press ' + key + b", " + m.group(1)).ljust(m.end() - m.start() - 1) + b'"'
        block = block[:m.start()] + want + block[m.end():]
        done += 1
    if done != len(OSK_DPAD_KEYS):
        print(f"  ! {base.name}: nie znalazłem wszystkich wiązań D-pada w zestawie Keyboard — pomijam")
        return
    out = data[:g] + block + data[end:]
    if out == data:
        print(f"  {base.name}: D-pad w zestawie Keyboard to już strzałki")
        return
    assert len(out) == len(data)
    bak = base.with_name(base.name + ".konsole-bak")
    # our patches keep the time of the file, so an unpatched file with another time is a newer build than the copy
    if not bak.exists() or (OSK_SYGNATURA not in data and bak.stat().st_mtime_ns != base.stat().st_mtime_ns):
        shutil.copy2(base, bak)
    vdf.write_file(base, out, keep_times=True)
    print(f"  {base.name}: D-pad w zestawie Keyboard = strzałki jak w Konsole")


# Dolny rząd klawiatury ekranowej (funkcje O i B w module 40222): strzałki, „Wklej". Wszystkie trzy opcjonalne
# wyrażenia zastępujemy stałymi: strzałki i „Wklej" są zawsze, bo poza VR Steam i tak ustawia Paste/Arrows:true.
# Steam przemianowuje zmienne przy każdym buildzie sp.js (Re.Arrows?[F,j]… E → Ke.Arrows?[F,j]… T, 2026-11-05),
# więc wzorce to regexy po nazwach, nie stałe bajty. Wyrażenie jest krótsze, dopełniamy spacjami do tej samej długości.
ID = rb"[\w$]+"
QMARK_RE = re.compile(
    rb"(?P<p>" + ID + rb")\.Arrows\?\[(?P<a>" + ID + rb"),(?P<b>" + ID + rb")\]:void 0,"
    rb"(?P=p)\.Arrows\?\[(?P<c>" + ID + rb"),(?P<d>" + ID + rb")\]:void 0,"
    rb"(?P=p)\.Paste\?(?P<e>" + ID + rb"):void 0,"
    rb"\[(?P=p)\.DoneInsteadOfHide\?(?P<f>" + ID + rb"):(?P<g>" + ID + rb"),(?P=p)\.AllowMove\?(?P<h>" + ID + rb"):void 0\]")


# Klawisz „Wklej" (e) wstawiony bezwarunkowo, bez własnego klawisza „?": przez kilka wersji w tym miejscu stał „?"
# (type 5, 16 px), ale user wolał „Wklej". Para [?, Wklej] odpada: Steam rysuje etykietę z Shiftem małym drukiem
# nad klawiszem, więc jedno z dwóch zawsze wisiałoby nad drugim.
def qmark_new(m):
    g = {k.encode(): v for k, v in m.groupdict().items()}
    new = (b"[%(a)s,%(b)s],[%(c)s,%(d)s],%(e)s,[%(p)s.DoneInsteadOfHide?%(f)s:%(g)s,%(p)s.AllowMove?%(h)s:void 0]" % g)
    assert len(new) <= len(m.group(0)), (new, m.group(0))
    return new.ljust(len(m.group(0)))


# Klawisz „Wklej" (VKPaste) wysyłał Ctrl+V, a Konsole wkleja dopiero na Ctrl+Shift+V (goły Ctrl+V idzie do fisha/herdr
# jako ^V). Ctrl+Shift+V działa też w Vivaldi („wklej jako zwykły tekst"). Kody klawiszy Steama zmierzone na żywo
# (SteamClient.Input.ControllerKeyboardSetKeyState + XQueryKeymap na :1, 2026-11-03): 101 = Shift_L, 103 = Ctrl_L,
# 102 = Super_L, 100 = Alt_L, 25 = V.
# Kształt zmienia się z buildem: do 2026-11-05 `const c=(0,m.f)()?X.a:X.b;…(Y.v,!0)…`, od aktualizacji z 19 XI 2026
# (steamui pocięte na chunk~*.js, sp.js zniknął) `let e=oe()?102:103;…(25,!0)…`. VAL = zmienna, pole albo liczba.
VAL = rb"(?:" + ID + rb"(?:\." + ID + rb")?|\d+)"
PASTE_RE = re.compile(
    rb"(?P<decl>const|let) (?P<c>" + ID + rb")=(?P<cond>\(0," + ID + rb"\." + ID + rb"\)\(\)|" + ID + rb"\(\))"
    rb"\?(?P<k1>" + VAL + rb"):(?P<k2>" + VAL + rb");"
    rb"SteamClient\.Input\.ControllerKeyboardSetKeyState\((?P=c),!0\),"
    rb"SteamClient\.Input\.ControllerKeyboardSetKeyState\((?P<v>" + VAL + rb"),!0\),"
    rb"SteamClient\.Input\.ControllerKeyboardSetKeyState\((?P=v),!1\),"
    rb"SteamClient\.Input\.ControllerKeyboardSetKeyState\((?P=c),!1\)\}HandleVirtualKeyDown")


def paste_new(m):
    g = {k.encode(): v for k, v in m.groupdict().items()}
    used = b" ".join(g.values())
    k = next(n for n in (b"K", b"_k", b"__k") if n not in used)   # pomocnik nie może zasłonić zmiennych z oryginału
    r, q = (b"R", b"Q") if k == b"K" else (b"_r", b"_q")
    g.update({b"k": k, b"r": r, b"q": q})
    new = (b"%(decl)s %(c)s=%(cond)s?%(k1)s:%(k2)s,%(k)s=(%(r)s,%(q)s)=>SteamClient.Input.ControllerKeyboardSetKeyState(%(r)s,%(q)s);"
           b"%(k)s(%(c)s,!0),%(k)s(101,!0),%(k)s(%(v)s,!0),%(k)s(%(v)s,!1),%(k)s(101,!1),%(k)s(%(c)s,!1)}HandleVirtualKeyDown" % g)
    assert len(new) <= len(m.group(0)), (len(new), len(m.group(0)))
    return new.ljust(len(m.group(0)))


def patch_sp(src):
    """Zwraca src z obiema poprawkami (ta sama długość) albo None, gdy nie znajdzie wzorców (inny build, już po poprawce)."""
    if len(QMARK_RE.findall(src)) != 2 or len(PASTE_RE.findall(src)) != 1:
        return None
    out = PASTE_RE.sub(paste_new, QMARK_RE.sub(qmark_new, src))
    assert len(out) == len(src)
    return out


def keyboard_js():
    """Plik steamui z kodem klawiatury ekranowej: sp.js (do buildu z 19 XI 2026) albo chunk~*.js, w którym jest
    SendClientPasteCommand (nazwa chunku zmienia się z buildem). None = nie znaleziono."""
    ui = steam / "steamui"
    cands = [ui / "sp.js"] + sorted(ui.glob("chunk~*.js"))
    for f in cands:
        if f.is_file() and b"SendClientPasteCommand(){" in f.read_bytes():
            return f
    return None


def osk_qmark():
    """Dolny rząd klawiatury ekranowej (obok „Schowaj"): strzałki i „Wklej" zawsze, bez osobnego „?".
    Układy są w steamui (sp.js, od 19 XI 2026 chunk~*.js: keyboard_js); dolny rząd budują dwie funkcje (jedno miejsce
    dla wszystkich układów).
    Poza VR Steam zawsze ustawia Paste/Arrows:true, więc te warunki zastępujemy stałymi (w VR strzałki i „Wklej"
    są teraz zawsze). Rozmiar pliku (sprawdzany przez Steama) się nie zmienia: nowe wyrażenie
    jest krótsze, dopełniamy spacjami. Wzorce są regexami (Steam przemianowuje zmienne co build); poprawka jest
    idempotentna, a kopia *.konsole-bak to zawsze ostatni nietknięty build. Kopie po plikach, których już nie ma
    (poprzednie buildy), są usuwane.
    Po zmianie trzeba wyczyścić Code Cache CEF (patrz README), inaczej okno klawiatury używa starego kodu."""
    ui = steam / "steamui"
    for old in ui.glob("*.js.konsole-bak"):
        if not old.with_name(old.name[:-len(".konsole-bak")]).exists():
            old.unlink()
            print(f"  usunięta kopia po starym buildzie: {old.name}")
    base = keyboard_js()
    if base is None:
        print("  ! steamui: nie znalazłem kodu klawiatury ekranowej (SendClientPasteCommand) — pomijam klawisz „Wklej”")
        return
    bak = base.with_name(base.name + ".konsole-bak")
    data = base.read_bytes()
    out = patch_sp(data)
    if out is None:
        # Nie nietknięty build: poprawka już jest (to samo co z kopii), albo Steam wgrał nowy build, którego nie znamy.
        if bak.exists() and (patched := patch_sp(bak.read_bytes())) is not None and patched == data:
            print(f"  {base.name}: klawisz „Wklej” (Ctrl+Shift+V) już jest")
        else:
            print(f"  ! {base.name}: nie znalazłem dolnych rzędów klawiatury i SendClientPasteCommand (nowy build Steama?) — pomijam klawisz „Wklej”")
        return
    # Bieżący plik to nietknięty build. Kopia z poprzedniego buildu (Steam zaktualizował plik po naszej poprawce)
    # byłaby nieaktualna i cofnięcie jej przywróciłoby stary kod, więc odświeżamy ją zawsze.
    shutil.copy2(base, bak)
    vdf.write_file(base, out, keep_times=True)
    print(f"  {base.name}: klawisz „Wklej” (Ctrl+Shift+V) w dolnym rzędzie klawiatury ekranowej (zamiast „?”); kopia {bak.name}")


def osk_top(userdir):
    """Pozycja początkowa klawiatury w grze (overlay) = u góry; ustawienie Steama w localconfig.vdf."""
    f = userdir / "config/localconfig.vdf"
    if not f.exists():
        return
    text = f.read_bytes().decode("utf-8")  # bez konwersji końców linii
    new, n = re.subn(r'("%s"\s+)"[^\n]*"' % OSK_LOCATION_KEY, lambda m: '%s"\\"%s\\""' % (m.group(1), OSK_LOCATION), text)
    if n != 1:
        print(f"  ! localconfig.vdf: brak jednoznacznego klucza {OSK_LOCATION_KEY} (n={n}) — ustaw ręcznie: Ustawienia -> Klawiatura")
        return
    bak = f.with_name(f.name + BAK)
    if not bak.exists():
        shutil.copy2(f, bak)
    vdf.write_file(f, new.encode("utf-8"))
    print(f"  {OSK_LOCATION_KEY} = {OSK_LOCATION} ({f})")


def main():
    if steam_runs():
        sys.exit(f"✗ {STEAM_RUNS}; nic nie zmieniam (układ wgrywa uklad.sh przy zamkniętym Steamie).")
    src = HERE / TPL
    if not src.exists():
        sys.exit(f"brak {src}")
    templates.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, templates / TPL)
    print(f"szablon: {templates / TPL}")
    pad_tpls = {t: f"controller_{t}_konsole.vdf" for t in PAD_TYPES if (HERE / f"controller_{t}_konsole.vdf").exists()}
    for tpl in pad_tpls.values():
        shutil.copy2(HERE / tpl, templates / tpl)
    print(f"szablony padów: {', '.join(pad_tpls)}")
    latki = zgoda("latki")
    failed = []

    def attempt(what, step, *args):
        """One file Steam changed must not take the layout away from the rest: report it and go on (exit status 1 at the end)."""
        try:
            step(*args)
        except Exception as e:  # noqa: BLE001  (parsers of files that belong to Steam)
            failed.append(what)
            print(f"  ! {what}: {type(e).__name__}: {e}")

    if latki:
        for name in OSK_SETS:
            attempt(name, osk_toggle, name)
        attempt("D-pad", osk_dpad)
        attempt("steamui", osk_qmark)
    else:
        print("łatki klienta Steama pominięte: brak zgody „latki” (bash install.sh steam-zgoda)")
    osk_old = (templates / OSK_OLD_TPL).exists()   # our former entry for 769; without that template the entry is the user's own
    (templates / OSK_OLD_TPL).unlink(missing_ok=True)
    accounts = [d for d in configs.iterdir() if d.name.isdigit() and d.name != "0"]
    if not accounts:
        sys.exit(f"brak kont w {configs}")
    take_over = os.environ.get("KONZOLETO_TAKE_OVER") == "1"

    def serve(acc, shortcut):
        userdir = steam / "userdata" / acc.name
        appid = shortcut_appid(userdir, shortcut)
        if foreign_layout(acc / "config", shortcut.lower(), appid) and not (shortcut_fields(userdir, shortcut) or {}).get("ours"):
            if not take_over:
                print(f"konto {acc.name}: skrót {shortcut} ma własny układ, nie od konzoleto — zostaje bez zmian")
                return
            backup_layout(acc / "config", shortcut.lower(), appid or (shortcut in LEGACY_SHORTCUTS and shortcut_appid(userdir)) or None)
        if shortcut != SHORTCUT and not appid:
            if shortcut in LEGACY_SHORTCUTS:
                drop_layout_key(acc / "config", shortcut.lower())   # the layout left under the old name
            else:
                print(f"konto {acc.name}: brak skrótu {shortcut} — pomijam (dodaje go skrot_herdr.py)")
            return
        entries = [shortcut.lower()] + ([str(appid)] if appid else [])
        print(f"konto {acc.name}: skrót {shortcut} appid={appid}")
        # wbudowany Deck: jak Ludilo/Spektilo (działają na Decku) — plik układu w config/<klucz>/ + autosave
        # w configsecie typu; w plikach per-serial tylko usuwamy stare wpisy (template wygrywałby z autosave)
        key = shortcut.lower()
        (acc / "config" / key).mkdir(exist_ok=True)
        shutil.copy2(src, acc / "config" / key / "controller_neptune.vdf")
        if shortcut == SHORTCUT and "ps5" in pad_tpls:
            shutil.copy2(HERE / pad_tpls["ps5"], acc / "config" / key / "controller_ps5.vdf")
        for f in deck_configsets(acc / "config"):
            if f.name == "configset_controller_neptune.vdf":
                patch(f, entries, tpl=None, autosave=[key])
            else:
                patch(f, entries, tpl=None)
            if osk_old:
                patch(f, [OSK_OLD_APPID], tpl=None)
        for typ, files in pad_configsets(acc / "config").items():
            if typ in pad_tpls:
                for f in files:
                    patch(f, entries, pad_tpls[typ])

    for acc in accounts:
        if steam_runs():             # Game Mode starts Steam again by itself: what is written from now on would be lost
            failed.append(f"konto {acc.name} i dalsze: {STEAM_RUNS}")
            break
        for shortcut in SHORTCUTS:
            attempt(f"konto {acc.name}, {shortcut}", serve, acc, shortcut)
        if latki:
            attempt(f"konto {acc.name}, localconfig.vdf", osk_top, steam / "userdata" / acc.name)
    if failed:
        sys.exit("✗ nie udało się: " + "; ".join(failed))


# --- stan łatek i odinstalowanie (TASK-16) ----------------------------------------------------------------------------
OSK_SYGNATURA = OSK_LONG.strip()   # wstawia osk_add_release; czysty build Valve go nie ma
JS_SYGNATURA = b"(101,!0)"         # wciśnięty Shift_L z paste_new; czysty build go nie ma


def pliki_latek():
    """[(plik, nałożona, wymagana)] dla istniejących plików klienta, które łata main(). Wymagane: basicui_neptune.vdf
    i plik klawiatury (steamui); pozostałe (basicui_gamepad.vdf) liczą się tylko, gdy mają naszą kopię."""
    out = []
    for name in OSK_SETS:
        f = steam / "controller_base" / name
        if f.is_file():
            bak = f.with_name(f.name + ".konsole-bak")
            out.append((f, OSK_SYGNATURA in f.read_bytes(), name == "basicui_neptune.vdf" or bak.exists()))
    js = keyboard_js()
    if js is not None:
        out.append((js, JS_SYGNATURA in js.read_bytes(), True))
    return out


def kopie_latek():
    return sorted((steam / "controller_base").glob("*.konsole-bak")) + sorted((steam / "steamui").glob("*.js.konsole-bak"))


def stan_latek():
    """nałożone | cofnięte (były nałożone, a plik klienta nie ma znacznika: aktualizacja Steama) | nigdy | nie dotyczy."""
    pliki = [p for p in pliki_latek() if p[2]]
    if not pliki:
        return "nie dotyczy"
    if all(n for _, n, _ in pliki):
        return "nałożone"
    if any(n for _, n, _ in pliki) or kopie_latek():
        return "cofnięte"
    return "nigdy"


def odcisk():
    """Odcisk buildu łatanych plików. Łatki zachowują rozmiar i czas pliku, więc odcisk zmienia się tylko z buildem Steama."""
    h = hashlib.sha256()
    for f, _, _ in pliki_latek():
        st = f.stat()
        h.update(f"{f.name}:{st.st_size}:{st.st_mtime_ns}\n".encode())
    return h.hexdigest()


def cofnij_latki():
    """Przywraca pliki klienta z kopii *.konsole-bak i kasuje kopie. Kopia wraca tylko na NASZ załatany plik tego samego
    buildu (ten sam rozmiar, znacznik łatki); plik, który Steam już podmienił, zostaje (kopia byłaby ze starego buildu)."""
    for bak in kopie_latek():
        f = bak.with_name(bak.name[: -len(".konsole-bak")])
        if f.is_file():
            data = f.read_bytes()
            # our patches keep the size and the time of the file, so the same time means the same build
            nasz = (OSK_SYGNATURA if f.suffix == ".vdf" else JS_SYGNATURA) in data or f.stat().st_mtime_ns == bak.stat().st_mtime_ns
            if nasz and len(data) == bak.stat().st_size and data != bak.read_bytes():
                vdf.write_file(f, bak.read_bytes(), keep_times=True)
                print(f"  przywrócono z kopii: {f.name}")
        bak.unlink()
        print(f"  usunięta kopia: {bak.name}")


def usun_wpisy(f, entries):
    """Usuwa wpisy `entries` z configsetu (bez tworzenia pliku i bez kopii); True, gdy coś zmienił."""
    if not f.is_file():
        return False
    root = vdf.loads(f.read_text())
    cc = vdf.get(root, "controller_config")
    if cc is None:
        return False
    przed = len(cc)
    cc[:] = [e for e in cc if e[0] not in entries]
    if len(cc) == przed:
        return False
    vdf.write_file(f, vdf.dumps(root).encode())
    print(f"  configset bez układu Konsole: {f.name}")
    return True


def remove_layout_files(cfg, key):
    """Deletes the layout files Steam reads for the configset key `key` (config/<key>/controller_*.vdf)."""
    d = cfg / key
    for n in ("controller_neptune.vdf", "controller_ps5.vdf"):
        (d / n).unlink(missing_ok=True)
    if d.is_dir() and not any(d.iterdir()):
        d.rmdir()


def drop_layout_key(cfg, key):
    """Takes the layout away from the configset key `key`: its entries in the configsets of the Deck and of the pads
    and its layout files. For the name the shortcut no longer has; entries of other keys stay."""
    changed = False
    for f in configset_files(cfg):
        changed = usun_wpisy(f, [key]) or changed
    if changed or (cfg / key).is_dir():
        print(f"konto {cfg.parent.name}: skrótu „{key}” już nie ma — układ zdjęty spod starej nazwy")
    remove_layout_files(cfg, key)


def usun_uklad():
    """Zdejmuje układ Konsole ze Steam Input: szablony, wpisy w configsetach (cudze zostają), pliki układu w config/<klucz>/,
    nasze kopie configsetów; pozycję klawiatury w localconfig.vdf przywraca z kopii.
    main() installs the templates first, so without any of them our layout was never applied and the entries under the same
    names are the user's own. They are removed last: an interrupted run can be repeated."""
    ours = [templates / t for t in [TPL, OSK_OLD_TPL] + [f"controller_{t}_konsole.vdf" for t in PAD_TYPES]
            if (templates / t).exists()]
    if not ours:
        return
    for acc in sorted(configs.glob("[1-9]*")) if configs.is_dir() else []:
        cfg = acc / "config"
        entries, keys = [OSK_OLD_APPID] if templates / OSK_OLD_TPL in ours else [], []
        for shortcut in SHORTCUTS:
            appid = shortcut_appid(steam / "userdata" / acc.name, shortcut)
            if foreign_layout(cfg, shortcut.lower(), appid):
                continue                                      # never taken over: not ours to remove
            keys.append(shortcut.lower())
            entries += [shortcut.lower()] + ([str(appid)] if appid else [])
        for f in configset_files(cfg):
            usun_wpisy(f, entries)
        for key in keys:
            remove_layout_files(cfg, key)
        restore_layouts(cfg)
        for bak in list(cfg.glob("*" + BAK)) + list(cfg.glob("*.vdf.konsole-bak")) if cfg.is_dir() else []:
            bak.unlink()
            print(f"  usunięta kopia: {bak.name}")
        lc = steam / "userdata" / acc.name / "config/localconfig.vdf"
        lc_bak = lc.with_name(lc.name + BAK)
        if lc.is_file() and lc_bak.is_file():
            stary = re.search(r'"%s"\s+("[^\n]*")' % OSK_LOCATION_KEY, lc_bak.read_bytes().decode("utf-8"))
            text = lc.read_bytes().decode("utf-8")
            if stary:
                text = re.sub(r'("%s"\s+)"[^\n]*"' % OSK_LOCATION_KEY, lambda m: m.group(1) + stary.group(1), text, count=1)
                vdf.write_file(lc, text.encode("utf-8"))
                print(f"  {OSK_LOCATION_KEY} przywrócone z kopii ({lc.name})")
            lc_bak.unlink()
    for tpl in ours:
        tpl.unlink()
        print(f"  usunięty szablon: {tpl.name}")


def usun():
    if steam_runs():
        sys.exit("✗ Steam działa — przy wyjściu nadpisze configsety z pamięci. Zamknij Steama i uruchom odinstalowanie ponownie.")
    if not steam.is_dir():
        print("brak Steama — nic do zrobienia")
        return
    cofnij_latki()
    usun_uklad()


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "stan":
        print(stan_latek())
    elif cmd == "odcisk":
        print(odcisk())
    elif cmd == "zgoda":
        sys.exit(0 if zgoda(sys.argv[2] if len(sys.argv) > 2 else "") else 1)
    elif cmd == "usun":
        usun()
    elif cmd == "":
        main()
    else:
        sys.exit(__doc__)
