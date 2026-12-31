#!/usr/bin/env python3
"""Steam library artwork of the non-Steam "konzoleto" shortcut: portrait and wide cover, hero, logo and icon.

  shortcut_art.py install [--take-over]   copy the images from art/ to userdata/<account>/config/grid/ under Steam's names
  shortcut_art.py remove                  delete the images this script installed and nobody changed since
  shortcut_art.py status                  one line per image and account (read-only)

Source (art/ in the repo) → name in config/grid/ (appid = the unsigned id of the shortcut):
  grid_p.png → <appid>p.png (600×900)    grid.png → <appid>.png (920×430)    hero.png → <appid>_hero.png (1920×620)
  logo.png → <appid>_logo.png            icon.png → <appid>_icon.png (the `icon` field written by skrot_konsole.py dodaj)
A source image that is missing is skipped; the others are still installed.

The appid is read from the "konzoleto" shortcut of each account (found by name, like apply_neptune.py does), or from
a shortcut that still has the old name "Konsole" (until 0.3.3): renaming keeps the appid, so the images stay where they
are. When there is no shortcut yet but the installer has saved the intent to create it (uklad.sh skrot-zamiar), the id
it is going to get is used: it is a checksum of the program and the name, known in advance. So the images can be installed from the
repo clone at any time and nothing has to run during the Steam restart. An account with neither is skipped.

These are plain image files in the user's Steam data. Steam reads them when it starts and does not write them back, so
copying needs neither a closed Steam nor a restart: the images show up after the next ordinary restart. No client file
is touched, hence no consent key (wspolne/zgoda.sh).

Images from another source are never replaced: a file in config/grid/ is written only when it does not exist or when it
is exactly what this script put there (its SHA256 is in the state file). Anything else stays, is reported in one line,
and `--take-over` is the explicit way to replace it: the other file is kept next to it as <name>.konzoleto-bak and
`remove` puts it back. `remove` deletes only the files recorded in the state that still have the recorded content.
`install` also clears away our own unchanged images that are named after a number the account's shortcut no longer has.
State: ~/.local/state/steamdeck/konsole-deck-art/installed.sha256 (lines "<sha256>  <path>").
"""
import hashlib
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import skrot_konsole as sk  # noqa: E402  (accounts, the name and the program of the shortcut; puts vdf on the path)

REPO = HERE.parent.parent
ART = Path(os.environ.get("KONZOLETO_ART_DIR") or REPO / "art")
STATE_HOME = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "steamdeck"
STATE = STATE_HOME / "konsole-deck-art" / "installed.sha256"
INTENT = STATE_HOME / "konsole-deck-uklad" / "skrot-konsole"       # written by uklad.sh skrot-zamiar
IMAGES = (("grid_p.png", "p"), ("grid.png", ""), ("hero.png", "_hero"), ("logo.png", "_logo"), ("icon.png", "_icon"))
BACKUP = ".konzoleto-bak"
FORMER_BACKUP = ".konsoleto-bak"       # backups made until 0.8.x

TEXTS = {   # (Polish, English)
    "usage": ("użycie: shortcut_art.py install [--take-over] | remove | status",
              "usage: shortcut_art.py install [--take-over] | remove | status"),
    "no_accounts": ("Grafiki skrótu „konzoleto”: brak kont Steama w %s — pominięte.",
                    'Artwork of the "konzoleto" shortcut: no Steam accounts in %s — skipped.'),
    "no_sources": ("Grafiki skrótu „konzoleto”: brak plików w %s — pominięte.",
                   'Artwork of the "konzoleto" shortcut: no images in %s — skipped.'),
    "no_shortcut": ("Grafiki skrótu „konzoleto” (konto %s): skrótu nie ma i nie jest zaplanowany — pominięte.",
                    'Artwork of the "konzoleto" shortcut (account %s): there is no shortcut and none is planned — skipped.'),
    "unreadable": ("Grafiki skrótu „konzoleto” (konto %s): nie umiem odczytać shortcuts.vdf (%s) — pominięte.",
                   'Artwork of the "konzoleto" shortcut (account %s): cannot read shortcuts.vdf (%s) — skipped.'),
    "installed": ("Grafiki skrótu „konzoleto” (konto %s): wgrano %d, bez zmian %d. Steam pokaże je po najbliższym zwykłym restarcie (sam go nie restartuję).",
                  'Artwork of the "konzoleto" shortcut (account %s): %d installed, %d unchanged. Steam shows them after its next ordinary restart (I do not restart it).'),
    "unchanged": ("Grafiki skrótu „konzoleto” (konto %s): bez zmian (%d).",
                  'Artwork of the "konzoleto" shortcut (account %s): unchanged (%d).'),
    "foreign": ("Grafiki skrótu „konzoleto” (konto %s): %s pochodzą z innego źródła — zostają. Przejęcie: bash %s/install.sh art --take-over",
                'Artwork of the "konzoleto" shortcut (account %s): %s come from another source — left alone. To take over: bash %s/install.sh art --take-over'),
    "removed": ("Grafiki skrótu „konzoleto”: usunięto %d, przywrócono z kopii %d.",
                'Artwork of the "konzoleto" shortcut: %d removed, %d restored from the backup.'),
    "changed": ("Grafiki skrótu „konzoleto”: %s zmieniło inne źródło po wgraniu — zostają.",
                'Artwork of the "konzoleto" shortcut: %s were changed by another source after the installation — left alone.'),
    "nothing": ("Grafiki skrótu „konzoleto”: nic do usunięcia (nie wgrywał ich konzoleto).",
                'Artwork of the "konzoleto" shortcut: nothing to remove (konzoleto did not install any).'),
    "st_ours": ("nasza", "ours"), "st_same": ("taka sama, nie nasza", "identical, not ours"),
    "st_foreign": ("z innego źródła", "from another source"), "st_missing": ("brak", "missing"),
    "st_no_source": ("brak pliku w art/", "no source image in art/"),
}


def language():
    """pl | en by the rules of wspolne/jezyk.sh: KONZOLETO_LANG, ~/.config/konzoleto/lang, LC_ALL, LC_MESSAGES, LANG."""
    value = os.environ.get("KONZOLETO_LANG", "")
    if not value:
        try:
            config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
            value = (config / "konzoleto" / "lang").read_text().split("\n", 1)[0].strip()
        except OSError:
            value = ""
    value = value or os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    value = value.lower()
    return "pl" if value == "pl" or value[:3] in ("pl_", "pl.", "pl@", "pl-") else "en"


LANG = language()


def text(key):
    return TEXTS[key][LANG == "en"]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_state():
    """{path: sha256} of the files this script installed."""
    try:
        lines = STATE.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    return {path: sha for sha, _, path in (line.partition("  ") for line in lines) if path}


def save_state(sums):
    if not sums:
        STATE.unlink(missing_ok=True)
        try:
            STATE.parent.rmdir()
        except OSError:
            pass
        return
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_name(STATE.name + ".tmp")
    tmp.write_text("".join("%s  %s\n" % (sha, path) for path, sha in sorted(sums.items())), encoding="utf-8")
    os.replace(tmp, STATE)


def shortcut_appid(account):
    """Unsigned appid the images are named after: the existing shortcut (under its present or its old name), else the
    planned one, else None."""
    appid = sk.an.shortcut_appid(account)
    for old in sk.LEGACY_NAMES:
        if appid is None:
            appid = sk.an.shortcut_appid(account, old)
    if appid is None and INTENT.exists():
        appid = sk.vdf.shortcut_appid(sk.EXE, sk.NAME)[0]
    return appid


def targets(account, appid):
    """(source, destination) of every image; the source may be missing."""
    grid = account / "config" / "grid"
    return [(ART / name, grid / ("%d%s.png" % (appid, suffix))) for name, suffix in IMAGES]


def accounts_with_appid():
    """[(account, appid or None)]; an account whose shortcuts.vdf cannot be read is reported and left out."""
    found = []
    for account in sk.konta():
        try:
            found.append((account, shortcut_appid(account)))
        except Exception as error:  # noqa: BLE001  (a file we do not understand must not stop the installer)
            print(text("unreadable") % (account.name, type(error).__name__))
    return found


def copy(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_name(destination.name + ".konzoleto-tmp")
    tmp.write_bytes(source.read_bytes())
    os.chmod(tmp, 0o644)
    os.replace(tmp, destination)       # also replaces a symbolic link left by another tool, not the file it points to


def backup_of(path):
    """Where the image that ours replaced is kept; a backup made under the former name stays where it is."""
    former = path.with_name(path.name + FORMER_BACKUP)
    return former if former.exists() else path.with_name(path.name + BACKUP)


def prune(account, appid, sums):
    """Removes our own unchanged images of this account that are named after another appid than the shortcut has now
    (the shortcut they were installed for is gone). Changed files stay; either way they leave the state."""
    grid = account / "config" / "grid"
    current = {str(destination) for _source, destination in targets(account, appid)}
    for key in [k for k in sums if Path(k).parent == grid and k not in current]:
        path = Path(key)
        if path.exists() and digest(path) == sums[key]:
            backup = backup_of(path)
            if backup.exists():
                os.replace(backup, path)
            else:
                path.unlink()
        del sums[key]


def install(take_over):
    if not sk.konta():
        print(text("no_accounts") % (sk.an.steam / "userdata"))
        return 0
    if not any((ART / name).is_file() for name, _ in IMAGES):
        print(text("no_sources") % ART)
        return 0
    sums = load_state()
    for account, appid in accounts_with_appid():
        if appid is None:
            print(text("no_shortcut") % account.name)
            continue
        written, same, foreign = 0, 0, []
        prune(account, appid, sums)
        for source, destination in targets(account, appid):
            if not source.is_file():
                continue
            wanted, key = digest(source), str(destination)
            if destination.exists():
                current = digest(destination)
                ours = sums.get(key) == current
                if current == wanted:
                    if take_over:
                        sums[key] = wanted         # explicitly claimed: from now on removed on uninstall
                    same += 1
                    continue
                if not ours:
                    if not take_over:
                        foreign.append(destination.name)
                        continue
                    backup = backup_of(destination)
                    if not backup.exists():
                        backup.write_bytes(destination.read_bytes())
            copy(source, destination)
            sums[key] = wanted
            written += 1
        save_state(sums)                           # after every account: an error further on loses nothing
        if written:
            print(text("installed") % (account.name, written, same))
        elif same:
            print(text("unchanged") % (account.name, same))
        if foreign:
            print(text("foreign") % (account.name, ", ".join(foreign), REPO))
    return 0


def remove():
    sums = load_state()
    if not sums:
        print(text("nothing"))
        return 0
    removed, restored, changed = 0, 0, []
    for key, recorded in sorted(sums.items()):
        path = Path(key)
        if not path.exists():
            continue
        if digest(path) != recorded:
            changed.append(path.name)
            continue
        backup = backup_of(path)
        if backup.exists():
            os.replace(backup, path)               # the image that was there before --take-over
            restored += 1
        else:
            path.unlink()
        removed += 1
    save_state({})
    print(text("removed") % (removed, restored))
    if changed:
        print(text("changed") % ", ".join(changed))
    return 0


def status():
    if not sk.konta():
        print(text("no_accounts") % (sk.an.steam / "userdata"))
        return 0
    sums = load_state()
    for account, appid in accounts_with_appid():
        if appid is None:
            print(text("no_shortcut") % account.name)
            continue
        for source, destination in targets(account, appid):
            if not destination.exists():
                state = "st_missing" if source.is_file() else "st_no_source"
            elif sums.get(str(destination)) == digest(destination):
                state = "st_ours"
            elif source.is_file() and digest(source) == digest(destination):
                state = "st_same"
            else:
                state = "st_foreign"
            print("%s  %s: %s" % (account.name, destination.name, text(state)))
    return 0


def main(argv):
    command, options = (argv[0] if argv else ""), argv[1:]
    if command == "install" and all(o == "--take-over" for o in options):
        return install("--take-over" in options)
    if command == "remove" and not options:
        return remove()
    if command == "status" and not options:
        return status()
    print(text("usage"), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
