#!/usr/bin/env python3
"""The non-Steam shortcut "konzoleto" in Steam (TASK-28): adding, renaming, checking, removing. It sits next to
skrot_herdr.py, which builds the entry.

  skrot_konsole.py stan     brak-steama | brak | foreign-layout | rename-pending | bez-ukladu | legacy-name | gotowy
                            (read-only; the worst result of all accounts)
  skrot_konsole.py rename [--take-over]
                            (apply-on-deck.sh, with Steam CLOSED) the shortcut used to be called "konsoleto" (until 0.7.x) or "Konsole" (until 0.3.3):
                            OUR shortcut of such a name gets the name "konzoleto". Only the name changes: the appid, the
                            program, the options and the icon stay, so the artwork in config/grid/ and everything Steam
                            keeps per appid stay valid. A "Konsole" shortcut somebody added by hand is left alone, unless
                            --take-over says to rename it too.
  skrot_konsole.py dodaj    (apply-on-deck.sh, with Steam CLOSED) adds the shortcut "konzoleto" where there is none
  skrot_konsole.py usun     (uninstalling, with Steam CLOSED) removes OUR shortcut: AppName "konzoleto" (or still
                            "Konsole") with our Exe and options (--profile Deck); a shortcut somebody else made stays,
                            and so does the backup shortcuts.vdf.konzoleto-bak

Steam keeps shortcuts.vdf in memory and writes it back on exit, so every command that writes refuses while Steam runs.
The installer (konsole-deck/install.sh) calls none of them: it only saves the intent, and apply-on-deck.sh does the
writing in the same Steam restart in which apply_neptune.py assigns the pad layout to the shortcut.

States: "gotowy" = a shortcut named "konzoleto" with the layout; "bez-ukladu" = a shortcut without the layout;
"rename-pending" = our shortcut still has the old name (the next restart renames it); "legacy-name" = only a hand-made
"Konsole" shortcut exists and has the layout (it works; it is not ours to rename); "foreign-layout" = the only shortcut is a
hand-made one with a pad layout of its own, which stays untouched until `uklad.sh shortcut-take-over`; "brak" = no shortcut at all.
The layout check uses the logic of apply_neptune.py (configset key = the name in lower case, the layout file).

Writing is idempotent, keeps other shortcuts byte for byte (the parser has to reproduce the file 1:1, otherwise we stop
without changing anything) and makes the backup shortcuts.vdf.konzoleto-bak once.
Needs vdf.py (next to it or in ../../wspolne) and skrot_herdr.py next to it.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent.parent / "wspolne"))
import vdf  # noqa: E402
import skrot_herdr  # noqa: E402
import apply_neptune as an  # noqa: E402  (stałe i funkcje rozpoznawania skrótu; main() pod strażnikiem)

NAME = an.SHORTCUT                 # "konzoleto"
LEGACY_NAMES = an.LEGACY_SHORTCUTS   # ("konsoleto", "Konsole"): former names, newest first
EXE = '"/usr/bin/konsole"'
STARTDIR = '"/usr/bin/"'
OPCJE = "--fullscreen --hide-menubar --hide-tabbar --profile Deck"   # jak Exec w org.kde.konsole.desktop
BAK = ".konzoleto-bak"
FORMER_BAK = ".konsoleto-bak"      # the backup made until 0.8.x counts too: it is the older one
STATES = ("brak", "foreign-layout", "rename-pending", "bez-ukladu", "legacy-name", "gotowy")   # from the worst to the best
STEAM_RUNS = "✗ Steam działa — zapisze shortcuts.vdf po swojemu przy wyjściu. "


def konta():
    return sorted(an.steam.glob("userdata/[1-9]*"))


def entry_name(entry):
    fields = {k: v for _t, k, v in entry}
    return fields.get("AppName") or fields.get("appname")


def read_entries(acc):
    """The shortcut entries of an account (lists of fields), for reading only; [] when it has no shortcuts.vdf."""
    path = acc / "config" / "shortcuts.vdf"
    if not path.exists():
        return []
    root = vdf.bloads(path.read_bytes())
    return [e[2] for e in next((v for _t, k, v in root if k == "shortcuts"), None) or []]


def load(path):
    """(raw, root, items) of a shortcuts.vdf that is about to be written. Stops the program when the parser cannot
    reproduce the file byte for byte; items is None when the file has no "shortcuts" section."""
    raw = path.read_bytes() if path.exists() else b""
    root = vdf.bloads(raw) if raw else [[0x00, "shortcuts", []]]
    if raw and vdf.bdumps(root) != raw:
        sys.exit(f"✗ {path}: parser nie odtwarza pliku 1:1 — przerywam, nic nie zmieniam.")
    return raw, root, next((v for _t, k, v in root if k == "shortcuts"), None)


def save(path, raw, root):
    """Writes shortcuts.vdf; the file from before our first change is kept once as shortcuts.vdf.konzoleto-bak."""
    if raw:
        bak = path.with_name(path.name + BAK)
        if not bak.exists() and not path.with_name(path.name + FORMER_BAK).exists():
            bak.write_bytes(raw)
    path.parent.mkdir(parents=True, exist_ok=True)
    vdf.write_file(path, vdf.bdumps(root))


def uklad_przypisany(acc, name=NAME):
    """Układ Konsole Deck jest przypisany skrótowi `name`: plik układu leży w config/<klucz>/ i configset neptune ma ten klucz."""
    key = name.lower()
    cfg = an.configs / acc.name / "config"
    if not (cfg / key / "controller_neptune.vdf").exists():
        return False
    f = cfg / "configset_controller_neptune.vdf"
    if not f.exists():
        return False
    cc = vdf.get(vdf.loads(f.read_text()), "controller_config") or []
    return any(k == key for k, _ in cc)


def own_layout(acc, entries, name):
    """A shortcut `name` konzoleto did not create, with a pad layout that is not from konzoleto either."""
    named = [e for e in entries if entry_name(e) == name]
    if not named or any(nasz(e) for e in named):
        return False
    appid = next((v for _t, k, v in named[0] if k == "appid"), 0) & 0xFFFFFFFF
    return an.foreign_layout(an.configs / acc.name / "config", name.lower(), appid)


def account_state(acc):
    entries = read_entries(acc)
    if any(entry_name(e) == NAME for e in entries):
        if own_layout(acc, entries, NAME):
            return "foreign-layout"
        return "gotowy" if uklad_przypisany(acc) else "bez-ukladu"
    legacy = [e for e in entries if entry_name(e) in LEGACY_NAMES]
    if any(nasz(e) for e in legacy):
        return "rename-pending"
    if legacy:
        if all(own_layout(acc, entries, entry_name(e)) for e in legacy):
            return "foreign-layout"
        return "legacy-name" if any(uklad_przypisany(acc, entry_name(e)) for e in legacy) else "bez-ukladu"
    return "brak"


def stan():
    kk = konta()
    if not kk:
        return "brak-steama"
    states = []
    for acc in kk:
        try:
            states.append(account_state(acc))
        except Exception as e:  # noqa: BLE001  (parsers of files that belong to Steam)
            print(f"! konto {acc.name}: {type(e).__name__}: {e}", file=sys.stderr)
    return min(states, key=STATES.index, default="brak")


def nasz(entry):
    """Wpis skrótu dodany przez dodaj(): nasza nazwa (obecna albo dawna), program i opcje (ręcznie dodana Konsole ma inne opcje)."""
    f = {k: v for _t, k, v in entry}
    return entry_name(entry) in (NAME, *LEGACY_NAMES) and f.get("Exe") == EXE and f.get("LaunchOptions") == OPCJE


def steam_closed_or_exit(hint):
    if an.steam_runs():
        sys.exit(STEAM_RUNS + hint)


def for_each_account(step, *args):
    """One account whose files cannot be read must not stop the others; the exit status still says that something failed."""
    failed = []
    for acc in konta():
        try:
            step(acc, *args)
        except (Exception, SystemExit) as e:  # noqa: BLE001  (SystemExit: load() and the "no section" refusals)
            failed.append(f"konto {acc.name}: {e}" if isinstance(e, SystemExit) else f"konto {acc.name}: {type(e).__name__}: {e}")
    if failed:
        sys.exit("\n".join(failed))


def rename(take_over=False):
    """A former name → "konzoleto" in place: our shortcut always, a hand-made one only with take_over. When the account
    already has a "konzoleto" shortcut, our old one is a leftover and is removed together with its configset entries."""
    steam_closed_or_exit("Nazwę skrótu zmienia restart Steama (uklad.sh).")
    for_each_account(rename_account, take_over)


def rename_account(acc, take_over):
    path = acc / "config" / "shortcuts.vdf"
    if not path.exists():
        return
    raw, root, items = load(path)
    if items is None:
        return
    present = any(entry_name(e[2]) == NAME for e in items)
    done, leftovers = [], []
    for item in list(items):
        entry = item[2]
        old = entry_name(entry)
        if old not in LEGACY_NAMES:
            continue
        ours = nasz(entry)
        appid = next((v for _t, k, v in entry if k == "appid"), 0) & 0xFFFFFFFF
        if not (ours or take_over):
            print(f"{path}: skrót {old} dodany poza konzoleto — zostaje pod swoją nazwą "
                  f"(zmiana nazwy na {NAME}: uklad.sh shortcut-take-over)")
        elif not present:
            for field in entry:
                if field[1].lower() == "appname":
                    field[2] = NAME
            present = True
            done.append(f"skrót {old} ma teraz nazwę {NAME} (appid {appid} bez zmian)")
        elif ours:
            items[:] = [i for i in items if i is not item]   # numery pozostałych wpisów bez zmian
            leftovers.append(appid)
            done.append(f"usunięto dawny skrót {old} (appid {appid}): skrót {NAME} już jest")
        else:
            print(f"{path}: skrót {NAME} już jest — skrót {old} dodany poza konzoleto zostaje")
    if done:
        save(path, raw, root)
        for line in done:
            print(f"{path}: {line}")
    cfg = an.configs / acc.name / "config"
    for appid in leftovers:
        for f in an.configset_files(cfg):
            an.usun_wpisy(f, [str(appid)])


def dodaj():
    steam_closed_or_exit("Skrót dodaje restart Steama (uklad.sh).")
    kk = konta()
    if not kk:
        sys.exit("✗ brak kont w ~/.local/share/Steam/userdata — uruchom Steama i zaloguj się")
    for_each_account(add_to_account)


def add_to_account(acc):
    top, signed = vdf.shortcut_appid(EXE, NAME)
    path = acc / "config" / "shortcuts.vdf"
    raw, root, items = load(path)
    if items is None:
        sys.exit(f"✗ {path}: brak sekcji shortcuts — przerywam, nic nie zmieniam.")
    names = [entry_name(e[2]) for e in items]
    if NAME in names:
        print(f"{path}: skrót {NAME} już jest")
        return
    # one with a layout of its own does not serve konzoleto, so ours goes next to it
    old = next((n for n in LEGACY_NAMES if n in names and not own_layout(acc, [e[2] for e in items], n)), None)
    if old:   # ours would have been renamed by rename(); this one is somebody else's
        print(f"{path}: skrót {old} (dawna nazwa) już jest — drugiego nie dodaję")
        return
    idx = 1 + max([int(k) for _, k, _ in items if k.isdigit()], default=-1)
    icon = acc / "config" / "grid" / f"{top}_icon.png"
    items.append(skrot_herdr.entry(idx, signed, str(icon), NAME, EXE, STARTDIR, OPCJE))
    save(path, raw, root)
    print(f"{path}: dodano skrót {NAME} (appid {top})")


def usun():
    steam_closed_or_exit("Zamknij Steama i uruchom odinstalowanie ponownie.")
    for_each_account(remove_from_account)


def remove_from_account(acc):
    path = acc / "config" / "shortcuts.vdf"
    if not path.exists():
        return
    raw, root, items = load(path)
    if items is None:
        return
    zostaja = [e for e in items if not nasz(e[2])]
    if len(zostaja) == len(items):
        return
    items[:] = zostaja   # numery cudzych wpisów bez zmian (bajt w bajt)
    save(path, raw, root)
    print(f"{path}: usunięto skrót {NAME}")


if __name__ == "__main__":
    cmd, options = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if cmd == "stan" and not options:
        print(stan())
    elif cmd == "rename" and all(o == "--take-over" for o in options):
        rename("--take-over" in options)
    elif cmd == "dodaj" and not options:
        dodaj()
    elif cmd == "usun" and not options:
        usun()
    else:
        sys.exit(__doc__)
