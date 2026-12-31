#!/usr/bin/env bash
# Cofa install.sh (profil Deck, nadpisania UI, skrót; cudze pliki sprzed instalacji wracają z kopii).
# konsolerc: przywraca domyślny profil i paski.
# Pełne odinstalowanie (TASK-16): wyłącza i usuwa usługi frapo i konzoleto-uklad, usuwa flagę zdalnego debugowania (tylko
# jeśli założył ją konzoleto: znacznik cef-flaga w ~/.local/state/steamdeck/konsole-deck/), a przy ZAMKNIĘTYM Steamie
# przywraca pliki klienta z kopii *.konsole-bak (i usuwa kopie), zdejmuje układ pada ze Steam Input (apply_neptune.py usun)
# i nasz skrót „konzoleto” (skrot_konsole.py usun; kopia shortcuts.vdf.konzoleto-bak zostaje), a grafiki skrótu wgrane przez
# konzoleto usuwa od razu (shortcut_art.py remove; cudze i zmienione zostają). Steama NIE zamyka i NIE
# restartuje: gdy działa, mówi, że część w plikach Steama zostaje do dokończenia — ponowne uruchomienie tego skryptu przy
# zamkniętym Steamie ją kończy (ta część nie potrzebuje stanu instalacji).
# Such a repeated run touches only Steam's files (marker: wspolne/uninstall_entry.sh). Without the state of an installation
# (already uninstalled, never installed) the user's files, their Konsole and KWin settings and Steam are left alone. Until Steam's files are
# finished the "Uninstall konzoleto" item stays in the application menu.
set -euo pipefail
. "$(dirname "$0")/../wspolne/migrate.sh"; migrate_run "$(dirname "$0")/.."   # an installation under the former name
cd "$(dirname "$(readlink -f "$0")")"
KOMPONENT=konsole-deck; . ../wspolne/kopia.sh   # ładuje też jezyk.sh
. ../wspolne/zgoda.sh                          # zgoda_debug_wylacz, ZGODA_PLIK, ZGODA_STEAM
. ../wspolne/czcionka.sh                       # czc_odinstaluj: usuwa tylko czcionkę wgraną przez konzoleto (TASK-21)
. ../wspolne/theme.sh                          # THEME_FILE: the saved theme; theme_sunilo_remove
. ../wspolne/uninstall_entry.sh                # uninstall_entry_remove, UNINSTALL_PENDING
KU_T_BRAK_KDE="UWAGA: brak kwriteconfig6/kreadconfig6 — przywracam tylko pliki; ustawień Konsole i KWin nie ruszam."
KU_T_KONIEC="Przywrócono domyślną Konsole."
KU_T_STEAM_POSPRZATANY="Pliki Steama: łatki cofnięte z kopii, układ pada i skrót „konzoleto” usunięte (zmiany widać od następnego startu Steama)."
KU_T_STEAM_DZIALA="Steam działa, więc jego plików (łatki, układ pada, skrót „konzoleto”) nie ruszam — zapisałby je po swojemu przy wyjściu. Do dokończenia: zamknij Steama (tryb pulpitu → Steam → Wyjdź) i uruchom ponownie:  bash %s/uninstall.sh"
KU_T_STEAM_BLAD="Nie udało się posprzątać plików Steama (%s) — uruchom ponownie przy zamkniętym Steamie:  bash %s/uninstall.sh"
KU_E_BRAK_KDE="WARNING: kwriteconfig6/kreadconfig6 not found — restoring files only; not touching the Konsole and KWin settings."
KU_E_KONIEC="Default Konsole restored."
KU_E_STEAM_POSPRZATANY="Steam files: patches restored from the backups, the pad layout and the \"konzoleto\" shortcut removed (visible from the next Steam start)."
KU_E_STEAM_DZIALA="Steam is running, so I am not touching its files (patches, pad layout, \"konzoleto\" shortcut) — it would overwrite them on exit. To finish: close Steam (Desktop Mode → Steam → Exit) and run again:  bash %s/uninstall.sh"
KU_E_STEAM_BLAD="Could not clean up the Steam files (%s) — run again with Steam closed:  bash %s/uninstall.sh"
jezyk_wybierz KU
# Działa też po instalacji przerwanej w połowie (TASK-27): brak kwriteconfig6/kreadconfig6 pomija ustawienia, a pojedynczy
# klucz, którego nie ma, niczego nie przerywa.
INSTALLED=0; if [ -f "$STAN/pliki" ]; then INSTALLED=1; fi
STEAM=$INSTALLED; if uninstall_pending; then STEAM=1; fi
if [ "$INSTALLED" = 0 ]; then KDE=0
elif ! command -v kwriteconfig6 >/dev/null 2>&1 || ! command -v kreadconfig6 >/dev/null 2>&1; then
  KDE=0; echo "$KU_T_BRAK_KDE"
else KDE=1; fi
# usługa czekająca na wgranie układu pada i demon frapo (pliki usług usuwa zdejmij_wszystko niżej)
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
systemctl --user disable --now konzoleto-uklad.service 2>/dev/null || true
# frapo wyłączony; flaga zdalnego debugowania usunięta, jeśli założył ją konzoleto (znacznik w $STAN — przed zdejmij_wszystko)
zgoda_debug_wylacz
# pliki Steama (łatki, układ pada, skrót „konzoleto”): tylko przy zamkniętym Steamie, bez zamykania go
SI="$PWD/steam-input"
STEAM_LEFT=0
# artwork of the "konzoleto" shortcut: only the images installed by konzoleto and unchanged since; plain files in the user's
# Steam data, so this does not wait for Steam to be closed (shortcut_art.py keeps its own state)
KONZOLETO_LANG=$KONZOLETO_JEZYK python3 -B "$SI/shortcut_art.py" remove || true
if [ "$STEAM" = 1 ] && [ -d "$ZGODA_STEAM" ]; then
  if pgrep -x steam >/dev/null 2>&1; then
    STEAM_LEFT=1
    printf "$KU_T_STEAM_DZIALA\n" "$PWD"
  elif blad=$( { python3 -B "$SI/apply_neptune.py" usun && python3 -B "$SI/skrot_konsole.py" usun; } 2>&1 ); then
    [ -z "$blad" ] || printf '%s\n' "$blad"
    echo "$KU_T_STEAM_POSPRZATANY"
  else
    STEAM_LEFT=1
    printf "$KU_T_STEAM_BLAD\n" "$(printf '%s' "$blad" | tail -1)" "$PWD"
  fi
fi
# stan układu pada (zastosowany, czeka, zamiar skrótu, znacznik frapo, odcisk łatek), przygotowane pliki układu i zgoda
rm -rf "${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/konsole-deck-uklad" "$HOME/.config/konsole-deck/steam-input"
rmdir "$HOME/.config/konsole-deck" 2>/dev/null || true
rm -f "$ZGODA_PLIK"
theme_sunilo_remove
rm -f "$THEME_FILE" "$THEME_DAY_FILE"
czc_odinstaluj   # czcionka wgrana przez instalator (pliki z naszego stanu; cudzych w katalogu nie ruszamy)
zdejmij_wszystko
if [ "$KDE" = 1 ]; then
# only the values the installer writes: a different one was set by the user (or the installation never got that far)
while IFS=: read -r group key ours; do
  value=$(kreadconfig6 --file konsolerc --group "$group" --key "$key" 2>/dev/null || true)
  case "|$ours|" in *"|$value|"*) [ -z "$value" ] || kwriteconfig6 --file konsolerc --group "$group" --key "$key" --delete || true ;; esac
done <<'KEYS'
Desktop Entry:DefaultProfile:Deck.profile|DeckLight.profile
KonsoleWindow:ShowMenuBarByDefault:false
KonsoleWindow:RememberWindowSize:false
TabBar:TabBarVisibility:AlwaysHideTabBar
MainWindow:MenuBar:Disabled
MainWindow:StatusBar:Disabled
KEYS
# reguła KWin (pozostałe reguły, np. systemowa „1” dla klawiatury Steama, zostają)
kwriteconfig6 --file kwinrulesrc --group konsole-deck --delete-group 2>/dev/null || true
rules=$(kreadconfig6 --file kwinrulesrc --group General --key rules || true)
if [[ ",$rules," == *",konsole-deck,"* ]]; then
  rules=$(tr ',' '\n' <<<"$rules" | grep -vx konsole-deck | paste -sd, || true)
  kwriteconfig6 --file kwinrulesrc --group General --key rules "$rules" || true
  kwriteconfig6 --file kwinrulesrc --group General --key count "$(tr ',' '\n' <<<"$rules" | grep -c . || true)" || true
fi
fi
if [ "$STEAM_LEFT" = 1 ]; then
  mkdir -p "$(dirname "$UNINSTALL_PENDING")"; touch "$UNINSTALL_PENDING"
else
  uninstall_entry_remove
fi
dbus-send --session --type=signal /KWin org.kde.KWin.reloadConfig 2>/dev/null || true
update-desktop-database ~/.local/share/applications 2>/dev/null || true
systemctl --user daemon-reload 2>/dev/null || true
echo "$KU_T_KONIEC"
