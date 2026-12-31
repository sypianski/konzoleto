#!/usr/bin/env bash
# Konsole Deck — pełnoekranowa Konsole bez pasków, Fantasque Nerd Font 16pt, tło nieprzezroczyste.
# Uruchom na Decku jako user deck:  bash install.sh   (bez sudo)
#
# Zasady (TASK-27, TASK-28):
#  - najpierw sprawdzenie narzędzi i wersji Konsole, PRZED jakąkolwiek zmianą (brak kwriteconfig6 = jasny komunikat i wyjście);
#  - uruchomiony z Konsole instalator NIE zabija jej (zabiłby własny terminal i resztę kroków): zapisany układ okna
#    (konsolestaterc) czyści wtedy odłączony pomocnik, gdy ostatnie okno Konsole się zamknie (odloz_stan_okna);
#    spoza Konsole (ssh, Butiko) zamyka okna jak dawniej;
#  - po błędzie w połowie: komunikat, co zostało zrobione, i że `bash uninstall.sh` przywraca stan;
#  - skrót non-Steam „konzoleto” w Steamie powstaje tylko za zgodą (pytanie y/N w terminalu; bez terminala: KONZOLETO_SKROT=1
#    albo plik ~/.config/konzoleto/skrot-konsole), a zapis shortcuts.vdf robi restart Steama, który i tak robi usługa
#    konzoleto-uklad w bezpiecznej chwili (steam-input/uklad.sh, skrot_konsole.py) — instalator Steama nie rusza.
#  - zmiany w kliencie Steama (TASK-16) tylko za jawną zgodą, każda osobno (wspolne/zgoda.sh): zdalne debugowanie CEF
#    (flaga .cef-enable-remote-debugging + demon frapo), łatki plików klienta (apply_neptune.py) i samoczynny restart Steama
#    (usługa konzoleto-uklad). Pytanie y/N z opisem w terminalu; bez terminala KONZOLETO_STEAM_ZGODA=debug,latki,restart
#    albo zapisany plik ~/.config/konzoleto/zgoda-steam. Bez zgody nic z tych trzech; na końcu komunikat, czego brakuje.
#    Instalacja sprzed TASK-16 (są kopie *.konsole-bak, a pliku zgody nie ma) dostaje zgodę migracyjnie (zgoda_migruj).
#  - czcionka FantasqueSansM Nerd Font Mono (TASK-21): gdy jej brak, pobranie przypiętej paczki Nerd Fonts (SIL OFL, konsole-deck/
#    CZCIONKA_PRZYPIETA) tylko za zgodą (y/N albo KONZOLETO_CZCIONKA=1), suma SHA256 przed rozpakowaniem; bez zgody samo ostrzeżenie.
set -euo pipefail
. "$(dirname "$0")/../wspolne/migrate.sh"; migrate_run "$(dirname "$0")/.."   # an installation under the former name
cd "$(dirname "$(readlink -f "$0")")"
. ../wspolne/zaleznosci.sh   # msg/warn/die + zal_sprawdz
. ../wspolne/zgoda.sh        # zgoda_uzyskaj / zgoda_tak / zgoda_debug_wlacz|wylacz / zgoda_braki
. ../wspolne/czcionka.sh     # czc_zapewnij: czcionka FantasqueSansM Nerd Font Mono (TASK-21)
. ../wspolne/theme.sh        # theme_*: dark or light colour scheme of the "Deck" profile
. ../wspolne/uninstall_entry.sh   # uninstall_entry_install: "Uninstall konzoleto" in the application menu

# --- teksty dla użytkownika (PL w KD_T_*, EN w KD_E_*; wybór języka: wspolne/jezyk.sh) -------------------------------
KD_T_ZAMYKAM="Zamykam otwarte okna Konsole (zapisałyby stary układ pasków)…"
KD_T_Z_KONSOLE="Uruchomiono z Konsole — nie zamykam jej. Zapisany układ pasków wyczyszczę sam, gdy zamkniesz ostatnie okno Konsole."
KD_T_KXMLGUI_INNA="Konsole %s ≠ %s, pod którą są kopie kxmlgui/*.rc — pomijam krok „paski narzędzi” (paski mogą zostać widoczne; reszta ustawień działa)."
KD_T_KXMLGUI_NIEZNANA="Nie umiem odczytać wersji Konsole (konsole --version) — pomijam krok „paski narzędzi” (paski mogą zostać widoczne; reszta ustawień działa)."
KD_T_BLAD="Instalacja Konsole Deck przerwana w kroku „%s” (kod %s)."
KD_T_BLAD_ZROBIONE="Zrobione przed błędem:"
KD_T_BLAD_NIC="(nic — przerwano na pierwszym kroku)"
KD_T_BLAD_COFNIJ="Stan sprzed instalacji przywraca:  bash %s/uninstall.sh   (usuwa wstawione pliki, przywraca kopie zapasowe cudzych plików, kasuje ustawienia Konsole i KWin z tej instalacji). Po usunięciu przyczyny możesz uruchomić instalator ponownie."
KD_T_SKROT_PYTANIE="Dodać skrót „konzoleto” do biblioteki Steama (tryb gry) i przypisać do niego układ pada? Obejmuje to też skrót sklepu Butiko, jeśli się teraz instaluje. Skrót powstanie przy najbliższym restarcie Steama, który i tak zrobi usługa konzoleto-uklad. [y/N] "
KD_T_SKROT_GOTOWY="Skrót „konzoleto” jest w Steamie z przypisanym układem pada: w trybie gry otwórz go z biblioteki (Non-Steam), w trybie pulpitu — Konsole z menu aplikacji (Ctrl+Alt+T)."
KD_T_SKROT_ZAMIAR="Skrót „konzoleto” w Steamie powstanie przy najbliższym restarcie Steama (usługa konzoleto-uklad zrobi go w trybie gry, gdy nic nie jest otwarte; w pulpicie czeka). Dopiero wtedy będzie w bibliotece Steama w trybie gry z układem pada; do tego czasu otwieraj Konsole z menu aplikacji."
KD_T_SKROT_POMINIETY="Skrót „konzoleto” w Steamie nie został dodany — bez niego tryb gry nie ma czego uruchomić i pad nie dostaje układu. Dodasz go później: touch ~/.config/konzoleto/skrot-konsole && bash %s/install.sh deck (albo KONZOLETO_SKROT=1 bash %s/install.sh deck; w terminalu instalator zapyta sam)."
KD_T_SKROT_BRAK_STEAMA="Nie widzę konta Steama (brak ~/.local/share/Steam/userdata/<id>): uruchom Steama i zaloguj się, potem zainstaluj ponownie — wtedy zapytam o skrót „konzoleto”."
KD_T_SKROT_RENAME="Skrót o dawnej nazwie („konsoleto” albo „Konsole”) w Steamie zmieni nazwę na „konzoleto” przy najbliższym restarcie Steama (usługa konzoleto-uklad zrobi go w trybie gry, gdy nic nie jest otwarte; w pulpicie czeka). Zmienia się tylko nazwa: numer skrótu, układ pada, grafiki i ustawienia zostają. Do restartu skrót działa pod starą nazwą."
KD_T_SKROT_LEGACY="W Steamie jest skrót o dawnej nazwie („konsoleto” albo „Konsole”) dodany poza konzoleto: zostaje pod swoją nazwą, z przypisanym układem pada. Nazwę „konzoleto” nada mu przy najbliższym restarcie Steama: bash %s/konsole-deck/steam-input/uklad.sh shortcut-take-over (albo zmień ją sam we Właściwościach skrótu w Steamie i uruchom instalator ponownie)."
KD_T_SKROT_FOREIGN="W Steamie jest już skrót Konsole z Twoim własnym układem pada: konzoleto go nie rusza. Żeby dostał układ i nazwę konzoleto (Twój układ wróci przy odinstalowaniu): bash %s/konsole-deck/steam-input/uklad.sh shortcut-take-over"
KD_T_KONIEC_Z_KONSOLE="OK. Zamknij WSZYSTKIE okna Konsole (to, w którym jesteś, też) i otwórz ją ponownie z menu (albo Ctrl+Alt+T) — to okno ma jeszcze stare paski."
KD_T_KONIEC="OK. Zamknij wszystkie okna Konsole i otwórz ją ponownie z menu (albo Ctrl+Alt+T)."
KD_T_K_PROFIL="profil i schematy kolorów"
KD_T_K_KONSOLERC="ustawienia Konsole (konsolerc)"
KD_T_K_STATE="zapisany układ okna Konsole (konsolestaterc)"
KD_T_K_KXMLGUI="paski narzędzi (kxmlgui)"
KD_T_K_DESKTOP="skrót Konsole w menu aplikacji"
KD_T_K_KWIN="reguła KWin (pełny ekran)"
KD_T_K_USLUGA="usługa układu pada (konzoleto-uklad)"
KD_T_K_SKROT="skrót „konzoleto” w Steamie"
KD_T_K_FRAPO="demon frapo"
KD_T_K_ZGODA="zgoda na zmiany w Steamie"
KD_T_K_CZCIONKA="czcionka FantasqueSansM Nerd Font Mono"
KD_T_CZCIONKA_ZOSTALO="Czcionki nie ma, więc Konsole użyje zastępczej (patrz UWAGA wyżej). Doinstalujesz ją później: bash %s/install.sh czcionka"

# --- texts (English; same keys) ------------------------------------------------------------------------------------------
KD_E_ZAMYKAM="Closing open Konsole windows (they would save the old toolbar layout)…"
KD_E_Z_KONSOLE="Started from Konsole — not closing it. I will clear the saved toolbar layout myself once you close the last Konsole window."
KD_E_KXMLGUI_INNA="Konsole %s ≠ %s, which the kxmlgui/*.rc copies are made for — skipping the \"toolbars\" step (toolbars may stay visible; the other settings work)."
KD_E_KXMLGUI_NIEZNANA="Cannot read the Konsole version (konsole --version) — skipping the \"toolbars\" step (toolbars may stay visible; the other settings work)."
KD_E_BLAD="Konsole Deck installation aborted at step \"%s\" (exit code %s)."
KD_E_BLAD_ZROBIONE="Done before the error:"
KD_E_BLAD_NIC="(nothing — aborted at the first step)"
KD_E_BLAD_COFNIJ="To restore the state from before the installation:  bash %s/uninstall.sh   (removes the installed files, restores backups of other people's files, deletes the Konsole and KWin settings from this installation). After fixing the cause you can run the installer again."
KD_E_SKROT_PYTANIE="Add a \"konzoleto\" shortcut to the Steam library (Game Mode) and assign the pad layout to it? This also covers a shortcut of the Butiko store, if it is being installed now. The shortcut will be created at the next Steam restart, which the konzoleto-uklad service does anyway. [y/N] "
KD_E_SKROT_GOTOWY="The \"konzoleto\" shortcut is in Steam with the pad layout assigned: in Game Mode open it from the library (Non-Steam), in desktop mode use Konsole from the application menu (Ctrl+Alt+T)."
KD_E_SKROT_ZAMIAR="The \"konzoleto\" shortcut in Steam will be created at the next Steam restart (the konzoleto-uklad service does it in Game Mode when nothing is open; in desktop mode it waits). Only then will it appear in the Steam library in Game Mode with the pad layout; until then open Konsole from the application menu."
KD_E_SKROT_POMINIETY="The \"konzoleto\" shortcut was not added to Steam — without it Game Mode has nothing to launch and the pad gets no layout. You can add it later: touch ~/.config/konzoleto/skrot-konsole && bash %s/install.sh deck (or KONZOLETO_SKROT=1 bash %s/install.sh deck; in a terminal the installer asks by itself)."
KD_E_SKROT_BRAK_STEAMA="No Steam account found (no ~/.local/share/Steam/userdata/<id>): start Steam and log in, then install again — I will then ask about the \"konzoleto\" shortcut."
KD_E_SKROT_RENAME="The shortcut with the old name (\"konsoleto\" or \"Konsole\") in Steam will be renamed to \"konzoleto\" at the next Steam restart (the konzoleto-uklad service does it in Game Mode when nothing is open; in desktop mode it waits). Only the name changes: the number of the shortcut, the pad layout, the artwork and the settings stay. Until the restart the shortcut works under its old name."
KD_E_SKROT_LEGACY="Steam has a shortcut with the old name (\"konsoleto\" or \"Konsole\") that was not added by konzoleto: it keeps its name and has the pad layout assigned. To give it the name \"konzoleto\" at the next Steam restart: bash %s/konsole-deck/steam-input/uklad.sh shortcut-take-over (or rename it yourself in the shortcut's Properties in Steam and run the installer again)."
KD_E_SKROT_FOREIGN="Steam already has a Konsole shortcut with a pad layout of your own: konzoleto leaves it alone. To give it the konzoleto layout and name (uninstalling brings your layout back): bash %s/konsole-deck/steam-input/uklad.sh shortcut-take-over"
KD_E_KONIEC_Z_KONSOLE="OK. Close ALL Konsole windows (the one you are in too) and reopen it from the menu (or Ctrl+Alt+T) — this window still has the old toolbars."
KD_E_KONIEC="OK. Close all Konsole windows and reopen it from the menu (or Ctrl+Alt+T)."
KD_E_K_PROFIL="profile and color schemes"
KD_E_K_KONSOLERC="Konsole settings (konsolerc)"
KD_E_K_STATE="saved Konsole window layout (konsolestaterc)"
KD_E_K_KXMLGUI="toolbars (kxmlgui)"
KD_E_K_DESKTOP="Konsole launcher in the application menu"
KD_E_K_KWIN="KWin rule (fullscreen)"
KD_E_K_USLUGA="pad layout service (konzoleto-uklad)"
KD_E_K_SKROT="\"konzoleto\" shortcut in Steam"
KD_E_K_FRAPO="frapo daemon"
KD_E_K_ZGODA="consent to Steam changes"
KD_E_K_CZCIONKA="font FantasqueSansM Nerd Font Mono"
KD_E_CZCIONKA_ZOSTALO="The font is missing, so Konsole will use a fallback (see the WARNING above). You can add it later: bash %s/install.sh czcionka"
jezyk_wybierz KD

SRC_INSTALL=$PWD
REPO=$(cd .. && pwd)
USER=${USER:-$(id -un)}

# --- 0. sprawdzenia przed jakąkolwiek zmianą ----------------------------------------------------------------------
zal_sprawdz konsole-deck || exit 1

. ../wspolne/konsole_version.sh   # konsole_version_known: is this Konsole one of those the kxmlgui/*.rc copies are made for
wersja_konsole() {
  local v
  v=$(QT_QPA_PLATFORM=offscreen timeout 10 konsole --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+(\.[0-9]+)?' | head -1) || true
  [ -n "$v" ] || v=$(pacman -Q konsole 2>/dev/null | grep -oE '[0-9]+\.[0-9]+(\.[0-9]+)?' | head -1) || true
  printf '%s' "$v"
}
KXMLGUI_OK=1
biezaca=$(wersja_konsole)
if [ -z "$biezaca" ]; then
  warn "$KD_T_KXMLGUI_NIEZNANA"; KXMLGUI_OK=0
elif ! konsole_version_known "$biezaca" kxmlgui/KONSOLE_WERSJA; then
  warn "$(printf "$KD_T_KXMLGUI_INNA" "$biezaca" "$(konsole_versions kxmlgui/KONSOLE_WERSJA)")"; KXMLGUI_OK=0
fi

# czy to polecenie działa w terminalu Konsole (env: Konsole ustawia KONSOLE_VERSION/KONSOLE_DBUS_SERVICE; albo przodek
# w drzewie procesów nazywa się konsole). Env przeżywa też tmux odpalony z Konsole (menuo-deck), drzewo procesów nie.
z_konsole() {
  [ -n "${KONSOLE_VERSION:-}${KONSOLE_DBUS_SERVICE:-}" ] && return 0
  local p=$$ n=0 nazwa
  while [ "$p" -gt 1 ] && [ $n -lt 40 ]; do
    nazwa=$(cat "/proc/$p/comm" 2>/dev/null) || break
    [ "$nazwa" = konsole ] && return 0
    p=$(sed -e 's/^.*) //' "/proc/$p/stat" 2>/dev/null | cut -d' ' -f2) || break
    [ -n "$p" ] || break
    n=$((n + 1))
  done
  return 1
}
Z_KONSOLE=0; z_konsole && Z_KONSOLE=1

# Pliki lądują przez wstaw: cudze konsoleui.rc / .desktop dostają kopię, uninstall.sh je przywraca
KOMPONENT=konsole-deck; . ../wspolne/kopia.sh
. ../wspolne/konsolerc.sh            # konsolerc_save: the previous values come back on uninstalling

# --- obsługa błędu w połowie: co zrobione i jak cofnąć ---------------------------------------------------------------
zgoda_new_install
KROK="" ZROBIONE=() KONIEC=0
krok() { [ -z "$KROK" ] || ZROBIONE+=("$KROK"); KROK=$1; }
przy_wyjsciu() {
  local kod=$?
  [ "$KONIEC" = 1 ] || [ "$kod" -eq 0 ] && return 0
  printf "%s: $KD_T_BLAD\n" "$ZAL_T_PREF_BLAD" "${KROK:-start}" "$kod" >&2
  echo "$KD_T_BLAD_ZROBIONE" >&2
  if [ ${#ZROBIONE[@]} -eq 0 ]; then echo "  $KD_T_BLAD_NIC" >&2; else printf '  - %s\n' "${ZROBIONE[@]}" >&2; fi
  printf "$KD_T_BLAD_COFNIJ\n" "$SRC_INSTALL" >&2
}
trap przy_wyjsciu EXIT

# Zapisany układ okna czyści pomocnik po zamknięciu ostatniego okna Konsole (nie zabijamy własnego terminala).
# setsid + tło: przeżywa zamknięcie okna, z którego go uruchomiono; czeka najwyżej 6 h (KONZOLETO_KROK_CZEKANIA = s między odczytami).
odloz_stan_okna() {
  setsid bash -c '
    for _ in $(seq "$2"); do pgrep -xu "$1" konsole >/dev/null || break; sleep "$3"; done
    pgrep -xu "$1" konsole >/dev/null && exit 0
    f="$HOME/.local/state/konsolestaterc"
    kwriteconfig6 --file "$f" --group MainWindow --key State --delete
    kwriteconfig6 --file "$f" --group MainWindow --key MenuBar Disabled
  ' _ "${USER:-$(id -un)}" 10800 "${KONZOLETO_KROK_CZEKANIA:-2}" </dev/null >/dev/null 2>&1 &
}

# --- 1. Profil + schematy kolorów (Tokyo Night domyślnie, Catppuccin Mocha do wyboru) --------------------------------
#    Theme (wspolne/theme.sh): the profile names the dark scheme unless the light theme was chosen (`install.sh theme light`
#    or KONZOLETO_THEME=light; `auto` adds the day/night switcher sunilo); without a choice the profile is installed exactly as it is in the repo.
krok "$KD_T_K_PROFIL"
theme_from_env
theme_install_schemes "$PWD"
theme_install_profile "$PWD"

# --- 1a. Czcionka (TASK-21): jest w systemie albo wgrana wcześniej → nic; inaczej pobranie przypiętej paczki Nerd Fonts (SIL OFL)
#    za zgodą (y/N w terminalu albo KONZOLETO_CZCIONKA=1), z sumą SHA256 sprawdzaną przed rozpakowaniem (wspolne/czcionka.sh).
#    Brak czcionki nie przerywa instalacji: Konsole użyje zastępczej, a instalator mówi o tym i podaje komendę na później.
krok "$KD_T_K_CZCIONKA"
CZCIONKA_OK=1
czc_zapewnij || CZCIONKA_OK=0

# --- 2. konsolerc — dopisywane kluczami, reszta configu zostaje -------------------------------------------------------
krok "$KD_T_K_KONSOLERC"
konsolerc_save
kw() { kwriteconfig6 --file konsolerc "$@"; }
kw --group "Desktop Entry" --key DefaultProfile Deck.profile
kw --group KonsoleWindow  --key ShowMenuBarByDefault false
kw --group KonsoleWindow  --key RememberWindowSize false
kw --group TabBar         --key TabBarVisibility AlwaysHideTabBar
kw --group MainWindow     --key MenuBar Disabled
kw --group MainWindow     --key StatusBar Disabled

# KF6 trzyma układ okna (binarny State z widocznymi paskami + menu) w ~/.local/state/konsolestaterc;
# on wygrywa z konsolerc i z .rc, więc kasujemy go przy zamkniętej Konsole (inaczej zapisze go ponownie przy wyjściu)
krok "$KD_T_K_STATE"
if pgrep -xu "$USER" konsole >/dev/null; then
  if [ "$Z_KONSOLE" = 1 ]; then
    echo "$KD_T_Z_KONSOLE"
    odloz_stan_okna
  else
    echo "$KD_T_ZAMYKAM"
    pkill -xu "$USER" konsole; sleep 2
  fi
fi
if [ "$Z_KONSOLE" != 1 ] || ! pgrep -xu "$USER" konsole >/dev/null; then
  ks() { kwriteconfig6 --file ~/.local/state/konsolestaterc --group MainWindow "$@"; }
  ks --key State --delete
  ks --key MenuBar Disabled
fi

# --- 3. Paski narzędzi: lokalne kopie UI z hidden="true" i podbitą wersją (wygrywają z wbudowanymi) -------------------
if [ "$KXMLGUI_OK" = 1 ]; then
  krok "$KD_T_K_KXMLGUI"
  wstaw 644 kxmlgui/konsoleui.rc ~/.local/share/kxmlgui5/konsole/konsoleui.rc
  wstaw 644 kxmlgui/sessionui.rc ~/.local/share/kxmlgui5/konsole/sessionui.rc
fi

# --- 4. Skrót w menu → start od razu na pełnym ekranie ----------------------------------------------------------------
krok "$KD_T_K_DESKTOP"
wstaw 644 org.kde.konsole.desktop ~/.local/share/applications/org.kde.konsole.desktop
uninstall_entry_install "$REPO"
update-desktop-database ~/.local/share/applications 2>/dev/null || true
kbuildsycoca6 >/dev/null 2>&1 || true

# --- 5. Reguła KWin: każde okno Konsole na pełnym ekranie — także przywrócone z sesji / odpalone jako gołe `konsole` ----
#    (fullscreenrule=3 → „zastosuj na starcie”, więc F11 nadal przełącza; wmclassmatch=2 → podciąg, łapie X11 i Wayland)
krok "$KD_T_K_KWIN"
kr() { kwriteconfig6 --file kwinrulesrc "$@"; }
kr --group konsole-deck --key Description "Konsole Deck: pełny ekran"
kr --group konsole-deck --key wmclass konsole
kr --group konsole-deck --key wmclassmatch 2
kr --group konsole-deck --key wmclasscomplete false
kr --group konsole-deck --key fullscreen true
kr --group konsole-deck --key fullscreenrule 3
rules=$(kreadconfig6 --file kwinrulesrc --group General --key rules)
if [[ ",$rules," != *",konsole-deck,"* ]]; then
  rules="${rules:+$rules,}konsole-deck"
  kr --group General --key rules "$rules"
  kr --group General --key count "$(tr ',' '\n' <<<"$rules" | grep -c .)"
fi
export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=/run/user/$(id -u)/bus}"
dbus-send --session --type=signal /KWin org.kde.KWin.reloadConfig 2>/dev/null || true

# --- 6. Układ pada (Steam Input) z tego klonu: tylko gdy się zmienił, a restart Steama odkłada usługa konzoleto-uklad ---
#    do chwili, gdy w trybie gry nic nie jest uruchomione (opis: steam-input/uklad.sh). KONZOLETO_BEZ_UKLADU=1 pomija krok
#    (przepis Butiko robi go jako osobny krok).
krok "$KD_T_K_USLUGA"
wstaw 644 steam-input/konzoleto-uklad.service ~/.config/systemd/user/konzoleto-uklad.service

# --- 6a. Zgoda na zmiany w kliencie Steama (debugowanie CEF, łatki, samoczynny restart) — wspolne/zgoda.sh ------------------
krok "$KD_T_K_ZGODA"
zgoda_uzyskaj "$REPO"

# --- 6b. Skrót non-Steam „konzoleto” w Steamie (za zgodą; do 0.3.3 nazywał się „Konsole”) -----------------------------------------------------------------
#    Skrót tworzy skrot_konsole.py przy restarcie Steama (apply-on-deck.sh), w tym samym oknie co przypisanie układu;
#    tu zapisujemy tylko zamiar (znacznik w ~/.local/state/steamdeck/konsole-deck-uklad/skrot-konsole).
krok "$KD_T_K_SKROT"
zgoda_skrot() {
  case ${KONZOLETO_SKROT:-} in 1) return 0 ;; 0) return 1 ;; esac
  [ -e "$HOME/.config/konzoleto/skrot-konsole" ] && return 0
  if [ -t 0 ] && [ -t 1 ]; then
    local o=""
    read -r -p "$KD_T_SKROT_PYTANIE" o || o=""
    case ${o,,} in y|yes|t|tak) return 0 ;; esac
  fi
  return 1
}
SKROT_KOM=$(printf "$KD_T_SKROT_POMINIETY" "$REPO" "$REPO")
shortcut_state=$(bash steam-input/uklad.sh skrot-stan)
[ "$shortcut_state" != foreign-layout ] || printf "$KD_T_SKROT_FOREIGN\n" "$REPO"   # and the question about a shortcut of ours
case $shortcut_state in
  gotowy)      SKROT_KOM=$KD_T_SKROT_GOTOWY ;;
  brak-steama) SKROT_KOM=$KD_T_SKROT_BRAK_STEAMA ;;
  bez-ukladu)  bash steam-input/uklad.sh skrot-zamiar; SKROT_KOM=$KD_T_SKROT_ZAMIAR ;;   # skrót jest, brakuje tylko układu: bez pytania
  # our shortcut still has the old name: the restart renames it (no question: the user agreed to the shortcut itself)
  rename-pending) bash steam-input/uklad.sh skrot-zamiar; SKROT_KOM=$KD_T_SKROT_RENAME ;;
  # a hand-made "Konsole" shortcut with the layout: it works and is not ours to rename
  legacy-name) SKROT_KOM=$(printf "$KD_T_SKROT_LEGACY" "$REPO") ;;
  *)           if zgoda_skrot; then
                 bash steam-input/uklad.sh skrot-zamiar; SKROT_KOM=$KD_T_SKROT_ZAMIAR
                 # for the Butiko step of `install.sh deck`, which takes the file away
                 [ -z "${KONZOLETO_SHORTCUT_CONSENT:-}" ] || echo yes > "$KONZOLETO_SHORTCUT_CONSENT"
               fi ;;
esac
# --- 6c. Steam library artwork of the "konzoleto" shortcut (covers, hero, logo, icon from art/) ----------------------------
#    Plain image files in userdata/<account>/config/grid/: Steam does not have to be closed or restarted and no client
#    file is touched, so there is no consent key. Only for an existing or planned shortcut; images from another source
#    are left alone (steam-input/shortcut_art.py; taking over: bash install.sh art --take-over). A failure is not fatal.
KONZOLETO_LANG=$KONZOLETO_JEZYK python3 -B steam-input/shortcut_art.py install || true

# 7. frapo: stuknięcie ≡ (klawiatura) bez przecieku w akordzie dyktowania. Demon czeka na znacznik od
#    uklad.sh (frapo-aktywny), czyli na zastosowanie układu bez tych stuknięć, więc nic się nie dubluje po drodze.
#    Klawiaturę otwiera przez zdalne debugowanie CEF Steama (127.0.0.1:8080; flaga jak w salto, od następnego startu Steama),
#    a bez CEF nie ma nic do zrobienia (jedyna używana akcja to klawiatura). Dlatego pliki demona są zawsze (uninstall i
#    doctor je znają), ale flaga i usługa tylko za zgodą „debug”; bez niej usługa wyłączona, a flaga — jeśli założył ją
#    konzoleto — usunięta (cudza, np. z salto, zostaje).
krok "$KD_T_K_FRAPO"
/usr/bin/python3 -I -B -c 'import ast,sys; ast.parse(open(sys.argv[1]).read())' frapo/frapo.py   # składnia, zanim demon ruszy
wstaw 755 frapo/frapo.py ~/.local/bin/frapo.py
wstaw 644 frapo/frapo.service ~/.config/systemd/user/frapo.service
systemctl --user daemon-reload 2>/dev/null || true
if zgoda_tak debug; then zgoda_debug_wlacz; else zgoda_debug_wylacz; fi
[ "${KONZOLETO_BEZ_UKLADU:-}" = 1 ] || bash steam-input/uklad.sh po-aktualizacji

theme_sunilo_start   # theme auto: step 2 made "Deck" the default profile, sunilo picks the one for this time of day

KONIEC=1
if [ "$Z_KONSOLE" = 1 ]; then echo "$KD_T_KONIEC_Z_KONSOLE"; else echo "$KD_T_KONIEC"; fi
echo "$SKROT_KOM"
[ "$CZCIONKA_OK" = 1 ] || printf "$KD_T_CZCIONKA_ZOSTALO\n" "$REPO"
zgoda_braki "$REPO"
