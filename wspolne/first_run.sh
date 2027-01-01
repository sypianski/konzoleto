#!/usr/bin/env bash
# first_run.sh — the questions of the first installation, for someone who installed konzoleto from Butiko. Butiko has no
# terminal, so its recipe cannot ask for the consents; this opens a Konsole window in which `install.sh deck` asks them.
# It only starts the questions: every consent is still answered by the user, and its default is still "no".
#
#   bash wspolne/first_run.sh auto   (butiko/nakladka.sh) in Desktop Mode opens the window, once per installation. Status:
#                                    0 = opened, 1 = questions are waiting but no window was opened, 2 = nothing to ask
#   bash wspolne/first_run.sh open   (`launch` of the Butiko entry, both modes) opens the window while questions are waiting.
#                                    Status 0 = that was this launch; anything else = start the terminal as usual
#   bash wspolne/first_run.sh run    what runs inside the window
#
# Nothing opens in a loop: `auto` leaves its marker before it opens the window, and after that only the user's own "Open"
# in Butiko leads here, until the questions are answered or the user says "not now" (then never again).
# State, in ~/.local/state/steamdeck/first-run/ (konsole-deck/uninstall.sh deletes it): opened, unfinished (the installer
# was started and has not finished; a finished `install.sh deck` removes it), declined, lock (held while the questions are open).
set -euo pipefail

REPO=$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)
. "$REPO/wspolne/jezyk.sh"
. "$REPO/wspolne/zgoda.sh"     # zgoda_stan, ZGODA_KLUCZE

FST_T_INTRO='konzoleto: dokończenie instalacji

Zostało kilka pytań: wygląd, czcionka, układ pada, skrót w Steamie, herdr i dyktowanie.
Każda zmiana w Steamie i każda zgoda na pobranie czcionki to osobne pytanie; sam Enter znaczy tam „nie”.
Klawiatura ekranowa: przycisk STEAM + X.'
FST_T_START='Enter = zaczynamy, n = nie teraz i nie pytaj więcej: '
FST_T_DECLINED='Dobrze, nie będę pytać. Gdy zmienisz zdanie: bash %s/install.sh deck'
FST_T_FAILED='Instalacja przerwana (kod %s). Dokończysz ją przyciskiem „Uruchom” przy konzoleto w Butiko.'
FST_T_BUSY='Te pytania są już otwarte w innym oknie.'
FST_T_CLOSE='Enter zamyka okno. '
FST_E_INTRO='konzoleto: finishing the installation

A few questions are left: the look, the font, the pad layout, the Steam shortcut, herdr and dictation.
Every change in Steam and the font download is a separate question, and there Enter alone means "no".
On-screen keyboard: the STEAM button + X.'
FST_E_START='Enter = start, n = not now and do not ask again: '
FST_E_DECLINED='All right, I will not ask again. If you change your mind: bash %s/install.sh deck'
FST_E_FAILED='The installation was interrupted (code %s). To finish it, press "Open" at konzoleto in Butiko.'
FST_E_BUSY='These questions are already open in another window.'
FST_E_CLOSE='Press Enter to close. '
jezyk_wybierz FST

STATE=${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/first-run

# waiting — status 0 while there is something to ask: a consent without an answer, or an installer that did not finish
waiting() {
  local key
  [ ! -e "$STATE/declined" ] || return 1
  [ ! -e "$STATE/unfinished" ] || return 0
  for key in $ZGODA_KLUCZE; do [ "$(zgoda_stan "$key")" != brak ] || return 0; done
  return 1
}

can_open() { [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v konsole >/dev/null 2>&1; }

# in Game Mode a window opened behind Butiko's back would cover it
desktop_mode() {
  case ${XDG_CURRENT_DESKTOP:-} in *KDE*) ;; *) return 1 ;; esac
  ! pgrep -x 'gamescope(-wl)?' >/dev/null 2>&1
}

# status 0 while another window holds the questions
questions_open() { [ -e "$STATE/lock" ] && ! flock -n "$STATE/lock" true; }

window() { konsole --fullscreen -e bash "$REPO/wspolne/first_run.sh" run; }

auto() {
  waiting || return 2
  if [ -e "$STATE/opened" ] || ! can_open || ! desktop_mode; then return 1; fi
  mkdir -p "$STATE"; touch "$STATE/opened"
  # detached and with no output of ours: Butiko waits until the recipe's output is closed
  setsid konsole --fullscreen -e bash "$REPO/wspolne/first_run.sh" run </dev/null >/dev/null 2>&1 &
}

open() {
  waiting && can_open || return 1
  ! questions_open || return 0
  window || return 1
  [ ! -e "$STATE/declined" ]          # "not now": the user wanted the terminal, so the launch goes on to it
}

run() {
  local answer="" code=0
  mkdir -p "$STATE"
  exec 9>"$STATE/lock"
  if ! flock -n 9; then echo "$FST_T_BUSY"; read -r -p "$FST_T_CLOSE" _ || true; return 0; fi
  printf '%s\n\n' "$FST_T_INTRO"
  read -r -p "$FST_T_START" answer || return 0         # the window was closed: not an answer
  case ${answer,,} in
    n|no|nie)
      touch "$STATE/declined"
      printf "$FST_T_DECLINED\n" "$REPO"
      read -r -p "$FST_T_CLOSE" _ || true
      return 0 ;;
  esac
  touch "$STATE/unfinished"
  trap : INT                                           # Ctrl+C stops the installer, and the message below still appears
  # without our lock: the installer leaves helpers behind that outlive this window
  bash "$REPO/install.sh" deck 9>&- || code=$?
  [ "$code" = 0 ] || printf "\n$FST_T_FAILED\n" "$code"
  echo; read -r -p "$FST_T_CLOSE" _ || true
}

main() {
  case ${1:-} in
    auto|open|run) "$1" ;;
    *) sed -n '2,15p' "$REPO/wspolne/first_run.sh" | sed 's/^# \{0,1\}//'; exit 2 ;;
  esac
}

# the installer may move or update the clone; by now all of this file is in memory
main "$@"; exit
