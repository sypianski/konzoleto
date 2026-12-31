#!/usr/bin/env python3
"""URUCHAMIANY NA DECKU przy ZAMKNIĘTYM Steamie (wywołuje go apply-on-deck.sh): dokłada skrót non-Steam „Herdr".

Herdr Desktop (herdr-app, instalator releases.herdr.dev/app/install.sh) dodaje tylko wpis .desktop, który działa w trybie
pulpitu; w bibliotece trybu gry potrzebny jest skrót w shortcuts.vdf. Wpis jest idempotentny: istniejący „Herdr" zostaje
(appid liczony z Exe+AppName jak w Steam ROM Managerze, więc okładki pasują do niego od razu).
Steam zapisuje shortcuts.vdf przy wyjściu — stąd wymóg zamkniętego Steama. Kopia: shortcuts.vdf.herdr-bak.
Wymaga vdf.py obok (kopiowany z ../../wspolne przez install-layout.sh).
"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent.parent / "wspolne"))
import vdf  # noqa: E402

NAME = "Herdr"
EXE = f'"{Path.home()}/.local/bin/herdr-app"'
STARTDIR = f'"{Path.home()}/.local/bin/"'


def entry(idx, signed, icon, name=NAME, exe=EXE, startdir=STARTDIR, opcje=""):
    """Wpis shortcuts.vdf; domyślnie „Herdr”, skrot_konsole.py woła go z własnymi name/exe/startdir/opcje."""
    return [0x00, str(idx), [
        [0x02, "appid", signed],
        [0x01, "AppName", name],
        [0x01, "Exe", exe],
        [0x01, "StartDir", startdir],
        [0x01, "icon", icon],
        [0x01, "ShortcutPath", ""],
        [0x01, "LaunchOptions", opcje],
        [0x02, "IsHidden", 0],
        [0x02, "AllowDesktopConfig", 1],
        [0x02, "AllowOverlay", 1],
        [0x02, "OpenVR", 0],
        [0x02, "Devkit", 0],
        [0x01, "DevkitGameID", ""],
        [0x02, "DevkitOverrideAppID", 0],
        [0x02, "LastPlayTime", 0],
        [0x01, "FlatpakAppID", ""],
        [0x00, "tags", []],
    ]]


def main():
    if subprocess.run(["pgrep", "-x", "steam"], capture_output=True).returncode == 0:
        sys.exit("✗ Steam działa — zapisze shortcuts.vdf po swojemu przy wyjściu. Zamknij go (steam -shutdown).")
    pliki = sorted(Path(os.environ.get("KONZOLETO_STEAM_DIR") or Path.home() / ".local/share/Steam").glob("userdata/[1-9]*/config/shortcuts.vdf"))
    if not pliki:
        sys.exit("✗ brak shortcuts.vdf")
    top, signed = vdf.shortcut_appid(EXE, NAME)
    for path in pliki:
        raw = path.read_bytes()
        root = vdf.bloads(raw)
        if vdf.bdumps(root) != raw:
            sys.exit(f"✗ {path}: parser nie odtwarza pliku 1:1 — przerywam, nic nie zmieniam.")
        items = next(v for t, k, v in root if k == "shortcuts")
        if any(next((v for t, k, v in e[2] if k.lower() == "appname"), None) == NAME for e in items):
            print(f"{path}: skrót {NAME} już jest")
            continue
        icon = path.parent / "grid" / f"{top}_icon.png"
        items.append(entry(len(items), signed, str(icon)))
        bak = path.with_name(path.name + ".herdr-bak")
        if not bak.exists():
            bak.write_bytes(raw)
        vdf.write_file(path, vdf.bdumps(root))
        print(f"{path}: dodano skrót {NAME} (appid {top}, ikona {icon.name})")


if __name__ == "__main__":
    main()
