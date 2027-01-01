#!/usr/bin/env bash
# nakladka.sh — przepis Butiko dla komponentów Decka z repo konzoleto (`install = "@butiko/nakladka.sh"`). Butiko
# uruchamia go NA DECKU w katalogu klonu (~/src/konzoleto) po `git merge --ff-only`, z BUTIKO_APP_ID = id wpisu
# (= katalog komponentu: konsole-deck, menuo-deck). Kroki:
#   1. wpisy konzoleto w ~/.config/butiko/apps.d/ (butiko/wpisy.sh) — opisy i `paths` jadą z repo, nie z wydania Butiko;
#   2. <id>/install.sh — pliki z kopią zapasową (wspolne/kopia.sh, stan w ~/.local/state/steamdeck/<id>/);
#   3. (konsole-deck) układ pada: tylko gdy się zmienił; restart Steama odkłada usługa konzoleto-uklad
#      (konsole-deck/steam-input/uklad.sh), bo restart teraz zamknąłby Butiko w trybie gry.
# The pad daemons (id saltilo-deck → daemons/salto, rado-deck → daemons/rado; the plain names salto and rado work too) go
# through the same steps 1 and 2. Their installer changes nothing and fails when the daemon is already installed from
# another source (wspolne/daemon.sh), and step 1 does not write their entry over one that points at another repo. Only the
# redirect from the repo they used to live in may ask for the take-over (KONZOLETO_DAEMON_TAKEOVER=1 together with
# KONZOLETO_Z_STEAMDECK): then the entry is written too, and the marker Butiko saves after the recipe (a commit of the
# other repo) is moved to this repo's commit, as for konsole-deck.
# KONZOLETO_Z_STEAMDECK=<commit klonu steamdeck> — wywołanie przez przekierowanie z repo steamdeck (Butiko ≤ 0.7.0 ma
# wpis konsole-deck/menuo-deck wskazujący tamto repo; patrz steamdeck/konsole-deck/install.sh). Wtedy przepis
# przenosi też znaczniki Butiko (<id>.commit) na commity konzoleto, żeby po przełączeniu wpisy były „aktualne”,
# a nie „do zainstalowania”.
set -euo pipefail
HERE=${BUTIKO_APP_DIR:-$PWD}
ID=${BUTIKO_APP_ID:?brak BUTIKO_APP_ID — przepis uruchamia Butiko}
ZNACZNIKI="$HOME/.local/state/butiko"

# zależności Decka (tmux, xdotool, kwriteconfig6…): wymagane braki przerywają PRZED jakąkolwiek zmianą, z listą „jak doinstalować”
. "$HERE/wspolne/zaleznosci.sh"   # ładuje też jezyk.sh
NAK_T_PRZERWA='Przerywam przed zmianami: doinstaluj brakujące programy i uruchom aktualizację ponownie.'
NAK_T_KROK1='== 1/%s Lista w sklepie =='
NAK_T_KROK2='== 2/%s Ustawienia =='
NAK_T_KROK3='== 3/%s Układ przycisków pada =='
NAK_T_PRZENOSZE='Przenoszę też %s do konzoleto'
NAK_T_KONIEC='konzoleto i Menuo aktualizują się od teraz z repo konzoleto.'
NAK_T_KONIEC_DEMON='%s aktualizuje się od teraz z repo konzoleto.'
NAK_E_PRZERWA='Stopping before any changes: install the missing programs and run the update again.'
NAK_E_KROK1='== 1/%s Store listing =='
NAK_E_KROK2='== 2/%s Settings =='
NAK_E_KROK3='== 3/%s Pad button layout =='
NAK_E_PRZENOSZE='Moving %s to konzoleto too'
NAK_E_KONIEC='konzoleto and Menuo now update from the konzoleto repo.'
NAK_E_KONIEC_DEMON='%s now updates from the konzoleto repo.'
NAK_T_FIRST='Została jedna rzecz: układ pada, skrót w Steamie i czcionka czekają na Twoje odpowiedzi. Naciśnij „Uruchom” przy konzoleto, a pytania otworzą się same.'
NAK_T_OPENED='Została jedna rzecz: odpowiedz na pytania w oknie Konsole, które właśnie się otwiera (układ pada, skrót w Steamie, czcionka).'
NAK_E_FIRST='One thing is left: the gamepad layout, the Steam shortcut and the font wait for your answers. Press "Open" at konzoleto and the questions open by themselves.'
NAK_E_OPENED='One thing is left: answer the questions in the Konsole window that is opening now (the gamepad layout, the Steam shortcut, the font).'
jezyk_wybierz NAK

# component directory and dependency profile of the entry; a pad daemon needs only its own programs
DAEMON=""
case $ID in
  salto|saltilo-deck) DAEMON=salto ;;
  rado|rado-deck)     DAEMON=rado ;;
esac
if [ -n "$DAEMON" ]; then KATALOG=daemons/$DAEMON PROFIL=$DAEMON n=2
elif [ "$ID" = konsole-deck ]; then KATALOG=$ID PROFIL=deck n=3
else KATALOG=$ID PROFIL=deck n=2; fi
zal_sprawdz "$PROFIL" || { echo "$NAK_T_PRZERWA"; exit 1; }

# an installation from before the change of the technical name; the clone may move too, so its real path is taken again
. "$HERE/wspolne/migrate.sh"
migrate_run "$HERE"
HERE=$(cd "$HERE" && pwd -P)

# moving a daemon here from the repo it used to live in (asked for by that repo's redirect): its entry is written too
if [ -n "$DAEMON" ] && [ -n "${KONZOLETO_Z_STEAMDECK:-}" ] && [ "${KONZOLETO_DAEMON_TAKEOVER:-}" = 1 ]; then
  export KONZOLETO_BUTIKO_DAEMONS="${KONZOLETO_BUTIKO_DAEMONS:-} $DAEMON"
fi

printf "$NAK_T_KROK1\n" "$n"
bash "$HERE/butiko/wpisy.sh"

printf "$NAK_T_KROK2\n" "$n"
KONZOLETO_BEZ_UKLADU=1 bash "$HERE/$KATALOG/install.sh"

if [ "$ID" = konsole-deck ]; then
  printf "$NAK_T_KROK3\n" "$n"
  bash "$HERE/konsole-deck/steam-input/uklad.sh" po-aktualizacji
fi

# Butiko saves, right after the recipe, the commit of the clone it ran from (the other repo); a detached helper waits for
# that write and replaces it with this repo's commit (≤ 2 min; a write younger than the start of the recipe: an old marker
# with the same content does not count)
przenies_znacznik() {
  setsid bash -c 'for _ in $(seq 240); do
      if [ "$(cat "$1" 2>/dev/null)" = "$2" ] && [ "$(stat -c %Y "$1")" -ge "$4" ]; then echo "$3" > "$1"; exit 0; fi
      sleep 0.5; done' _ "$1" "$KONZOLETO_Z_STEAMDECK" "$2" "$(date +%s)" </dev/null >/dev/null 2>&1 &
}

if [ -n "${KONZOLETO_Z_STEAMDECK:-}" ] && [ -n "$DAEMON" ]; then
  mkdir -p "$ZNACZNIKI"
  przenies_znacznik "$ZNACZNIKI/$ID.commit" "$(git -C "$HERE" rev-parse HEAD)"
  printf "$NAK_T_KONIEC_DEMON\n" "$DAEMON"
elif [ -n "${KONZOLETO_Z_STEAMDECK:-}" ]; then
  head=$(git -C "$HERE" rev-parse HEAD)
  mkdir -p "$ZNACZNIKI"
  for inny in konsole-deck menuo-deck; do
    m="$ZNACZNIKI/$inny.commit"
    if [ "$inny" = "$ID" ]; then
      # Butiko zapisze zaraz po przepisie commit klonu steamdeck; w tle czekamy na ten zapis i podmieniamy go
      przenies_znacznik "$m" "$head"
    elif [ -s "$m" ] && ! git -C "$HERE" cat-file -e "$(cat "$m")^{commit}" 2>/dev/null; then
      # drugi komponent był zainstalowany ze starego repo — przenosimy go razem z tym, żeby nie czekał na osobne kliknięcie
      printf "$NAK_T_PRZENOSZE\n" "$inny"
      KONZOLETO_BEZ_UKLADU=1 bash "$HERE/$inny/install.sh"
      [ "$inny" = konsole-deck ] && bash "$HERE/konsole-deck/steam-input/uklad.sh" po-aktualizacji
      echo "$head" > "$m"
    fi
  done
  echo "$NAK_T_KONIEC"
fi

# Butiko has no terminal, so the installer could not ask for the consents. In Desktop Mode the questions open now in a window
# of their own (once); otherwise "Open" in Butiko opens them (wspolne/first_run.sh). Nothing is assumed here.
if [ "$ID" = konsole-deck ]; then
  first=0; bash "$HERE/wspolne/first_run.sh" auto || first=$?
  case $first in
    0) printf '\n%s\n' "$NAK_T_OPENED" ;;
    1) printf '\n%s\n' "$NAK_T_FIRST" ;;
  esac
fi
