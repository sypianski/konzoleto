# theme.sh — colour theme of Konsole: dark (Tokyo Night, the default), light (Tokyo Night Day) or auto (light during the day,
# dark at night: konsole-deck/sunilo/). To `source`.
#   konsole-deck/install.sh:                  theme_from_env; theme_install_schemes "$PWD"; theme_install_profile "$PWD"
#   install.sh theme [light|dark|auto [--hours H:M-H:M | --location LAT,LON]] [--force]:  theme_command "$HERE" FORCE [ARGUMENTS]
#   install.sh deck:                          theme_ask "$HERE"  (one question, in a terminal, when nothing was chosen yet)
#
# The choice lives in ~/.config/konzoleto/theme (one line: dark | light | auto). No file = dark = what the installer did before
# themes existed. KONZOLETO_THEME=light|dark|auto given to the installer is saved to that file: updates run without a terminal
# and without the user's environment, so the choice has to survive them.
# The theme only decides which ColorScheme the profile "Deck" names; all scheme files are always installed.
#
# The light theme is refused when another Konsole profile already uses the light scheme. That is the mark of a day/night
# switcher, which swaps whole profiles by itself and expects "Deck" to stay the dark one; changing "Deck" under it would
# leave both of its states light. --force (in the installer: KONZOLETO_THEME_FORCE=1) overrides the refusal.
#
# auto: "Deck" stays dark, a second profile "DeckLight" is generated from it, and sunilo (a user timer) swaps the two. What
# day means is one line in ~/.config/konzoleto/sunilo (hours=… or location=…; no file = 07:00-19:00). Its files have their
# own state (KOMPONENT=sunilo) and go away with the choice of another theme. A sunilo installed from another source is
# left alone unless --force is given.
#
# Needs warn (zaleznosci.sh) and, for the install functions, wstaw/_nasz (kopia.sh with KOMPONENT=konsole-deck).

. "$(dirname "${BASH_SOURCE[0]}")/jezyk.sh"

# --- teksty (PL w THM_T_*, EN w THM_E_*; wybór języka: jezyk.sh) --------------------------------------------------------
THM_T_STATE='Motyw Konsole: %s   (dark = ciemny, Tokyo Night | light = jasny, Tokyo Night Day | auto = jasny w dzień, ciemny w nocy)'
THM_T_USAGE='Zmiana:  bash install.sh theme light|dark|auto [--hours 07:00-19:00 | --location SZEROKOŚĆ,DŁUGOŚĆ] [--force]'
THM_T_BAD_VALUE='Nieznany motyw: %s (do wyboru: light, dark, auto).'
THM_T_BAD_SETTING='Nieznane ustawienie pory dnia: %s (przykłady: --hours 07:00-19:00, --location 52.23,21.01).'
THM_T_FOREIGN='Przełącznik dzień/noc sunilo jest już zainstalowany z innego źródła, więc go nie ruszam. Zastąpienie go wersją z konzoleto (kopia wróci po wybraniu innego motywu): bash install.sh theme auto --force'
THM_T_AUTO='Motyw Konsole: auto, jasny w dzień i ciemny w nocy (%s). Otwarte okna zmieniają się same.'
THM_T_ASK='Motyw terminala: 1 = ciemny (Enter), 2 = jasny, 3 = jasny w dzień, ciemny w nocy: '
THM_T_ASK_DAY='Kiedy jest dzień? Godziny (np. 07:00-19:00) albo miejsce (np. 52.23,21.01; wtedy od wschodu do zachodu słońca). Enter = 07:00-19:00: '
THM_T_SWITCHER='Jasnego schematu używa już inny profil Konsole (%s). Tak wygląda przełącznik dzień/noc, który sam zmienia profile i zakłada, że profil „Deck” zostaje ciemny, więc motywu nie zmieniam. Jeśli mimo to chcesz jasny profil „Deck”: bash install.sh theme light --force (w instalatorze: KONZOLETO_THEME_FORCE=1).'
THM_T_APPLIED='Motyw Konsole: %s. Zamknij wszystkie okna Konsole i otwórz ją ponownie, żeby zobaczyć zmianę.'
THM_T_SAVED='Motyw Konsole: %s (zapisany). Profil „Deck” nie jest jeszcze zainstalowany; motyw zadziała po instalacji:  bash %s/install.sh deck'

THM_E_STATE='Konsole theme: %s   (dark = Tokyo Night | light = Tokyo Night Day | auto = light during the day, dark at night)'
THM_E_USAGE='To change it:  bash install.sh theme light|dark|auto [--hours 07:00-19:00 | --location LATITUDE,LONGITUDE] [--force]'
THM_E_BAD_VALUE='Unknown theme: %s (choose light, dark or auto).'
THM_E_BAD_SETTING='Unknown time of day: %s (examples: --hours 07:00-19:00, --location 52.23,21.01).'
THM_E_FOREIGN='The day/night switcher sunilo is already installed from another source, so it is left alone. To replace it with the one from konzoleto (the copy comes back when you choose another theme): bash install.sh theme auto --force'
THM_E_AUTO='Konsole theme: auto, light during the day and dark at night (%s). Open windows change by themselves.'
THM_E_ASK='Terminal theme: 1 = dark (Enter), 2 = light, 3 = light during the day, dark at night: '
THM_E_ASK_DAY='When is it day? Hours (e.g. 07:00-19:00) or a place (e.g. 52.23,21.01; then from sunrise to sunset). Enter = 07:00-19:00: '
THM_E_SWITCHER='Another Konsole profile already uses the light scheme (%s). That is what a day/night switcher looks like: it swaps profiles by itself and expects the "Deck" profile to stay dark, so the theme is left as it is. If you want a light "Deck" profile anyway: bash install.sh theme light --force (in the installer: KONZOLETO_THEME_FORCE=1).'
THM_E_APPLIED='Konsole theme: %s. Close all Konsole windows and reopen it to see the change.'
THM_E_SAVED='Konsole theme: %s (saved). The "Deck" profile is not installed yet; the theme will apply after installing:  bash %s/install.sh deck'
jezyk_wybierz THM

THEME_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/konzoleto/theme"
THEME_KONSOLE_DIR="$HOME/.local/share/konsole"
THEME_DAY_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/konzoleto/sunilo"
THEME_SUNILO_STATE="${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/sunilo"
THEME_REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)

# theme_normalize VALUE — prints dark|light|auto; status 1 for anything else (jasny/ciemny are accepted as well)
theme_normalize() {
  case ${1,,} in
    light|jasny) echo light ;;
    dark|ciemny) echo dark ;;
    auto) echo auto ;;
    *) return 1 ;;
  esac
}

# theme_current — the saved theme; no file or an unreadable value = dark
theme_current() {
  local v=""
  if [ -r "$THEME_FILE" ]; then read -r v < "$THEME_FILE" || true; fi
  theme_normalize "${v//[[:space:]]/}" || echo dark
}

theme_scheme() { if [ "$1" = light ]; then echo TokyoNightDay; else echo TokyoNight; fi; }

# _theme_sunilo_owns PATH — was PATH installed by theme_sunilo_install
_theme_sunilo_owns() { grep -qxF "$(realpath -ms "$1")" "$THEME_SUNILO_STATE/pliki" 2>/dev/null; }

# theme_sunilo_foreign — status 0: a sunilo that konzoleto did not install
theme_sunilo_foreign() {
  local f
  for f in "$HOME/.local/bin/sunilo.py" "$HOME/.config/systemd/user/sunilo.timer"; do
    if [ -e "$f" ] && ! _theme_sunilo_owns "$f"; then return 0; fi
  done
  return 1
}

# theme_day_setting — the saved meaning of "day"
theme_day_setting() { head -1 "$THEME_DAY_FILE" 2>/dev/null || echo hours=07:00-19:00; }

# theme_day_save LINE — hours=… or location=…; status 2 and nothing changed when it is not valid
theme_day_save() {
  if ! python3 -B "$THEME_REPO/konsole-deck/sunilo/sunilo.py" --check "$1"; then
    printf "$THM_T_BAD_SETTING\n" "${1#*=}" >&2; return 2
  fi
  mkdir -p "$(dirname "$THEME_DAY_FILE")"
  printf '%s\n' "$1" > "$THEME_DAY_FILE"
}

# theme_sunilo_install PROFILE — PROFILE is the dark Deck.profile; the light twin is generated from it
theme_sunilo_install() (
  KOMPONENT=sunilo; . "$THEME_REPO/wspolne/kopia.sh"
  src=$THEME_REPO/konsole-deck/sunilo; tmp=$(mktemp)
  sed 's/^ColorScheme=.*/ColorScheme=TokyoNightDay/; s/^Name=Deck$/Name=DeckLight/' "$1" > "$tmp"
  wstaw 644 "$tmp" "$THEME_KONSOLE_DIR/DeckLight.profile"
  rm -f "$tmp"
  wstaw 755 "$src/sunilo.py" "$HOME/.local/bin/sunilo.py"
  wstaw 644 "$src/sunilo.service" "$HOME/.config/systemd/user/sunilo.service"
  wstaw 644 "$src/sunilo.timer" "$HOME/.config/systemd/user/sunilo.timer"
)

# theme_sunilo_start — after the installer wrote konsolerc: turns the timer on and applies the current mode at once
theme_sunilo_start() {
  _theme_sunilo_owns "$HOME/.local/bin/sunilo.py" || return 0
  systemctl --user daemon-reload 2>/dev/null || true
  systemctl --user enable --now sunilo.timer 2>/dev/null || true
  systemctl --user start sunilo.service 2>/dev/null || true
}

# theme_sunilo_remove — back to one profile; does nothing when konzoleto did not install sunilo
theme_sunilo_remove() {
  [ -f "$THEME_SUNILO_STATE/pliki" ] || return 0
  systemctl --user disable --now sunilo.timer 2>/dev/null || true
  ( KOMPONENT=sunilo; . "$THEME_REPO/wspolne/kopia.sh"; zdejmij_wszystko )
  systemctl --user daemon-reload 2>/dev/null || true
  tmux set -gu window-style 2>/dev/null || true
  if command -v kwriteconfig6 >/dev/null 2>&1; then
    kwriteconfig6 --file konsolerc --group "Desktop Entry" --key DefaultProfile Deck.profile || true
  fi
}

# theme_switcher_profiles — names of the Konsole profiles other than Deck.profile that use the light scheme
theme_switcher_profiles() {
  local f
  for f in "$THEME_KONSOLE_DIR"/*.profile; do
    [ -f "$f" ] && [ "${f##*/}" != Deck.profile ] || continue
    ! _theme_sunilo_owns "$f" || continue
    if grep -qx "ColorScheme=$(theme_scheme light)" "$f"; then echo "${f##*/}"; fi
  done
}

# theme_choose THEME [FORCE] — saves the choice; status 1 = refused (a day/night switcher is installed), nothing changed
theme_choose() {
  local theme=$1 force=${2:-0} others
  if [ "$theme" = light ] && [ "$force" != 1 ] && [ "$(theme_current)" != light ]; then
    others=$(theme_switcher_profiles | paste -sd' ' -)
    if [ -n "$others" ]; then warn "$(printf "$THM_T_SWITCHER" "$others")"; return 1; fi
  fi
  if [ "$theme" = auto ] && [ "$force" != 1 ] && theme_sunilo_foreign; then warn "$THM_T_FOREIGN"; return 1; fi
  mkdir -p "$(dirname "$THEME_FILE")"
  printf '%s\n' "$theme" > "$THEME_FILE"
}

# theme_from_env — in the installer: KONZOLETO_THEME, when given, becomes the saved choice. Never stops the installation.
theme_from_env() {
  [ -n "${KONZOLETO_THEME:-}" ] || return 0
  local theme
  if ! theme=$(theme_normalize "$KONZOLETO_THEME"); then warn "$(printf "$THM_T_BAD_VALUE" "$KONZOLETO_THEME")"; return 0; fi
  theme_choose "$theme" "${KONZOLETO_THEME_FORCE:-0}" || true
}

# theme_ask — one question during `install.sh deck`: only in a terminal, only when nothing was chosen, and not next to a
# day/night switcher from another source
theme_ask() {
  local answer="" day=""
  [ -z "${KONZOLETO_THEME:-}" ] && [ ! -e "$THEME_FILE" ] || return 0
  [ "${KONZOLETO_INTERAKTYWNIE:-}" = 1 ] || { [ -t 0 ] && [ -t 1 ]; } || return 0
  ! theme_sunilo_foreign && [ -z "$(theme_switcher_profiles)" ] || return 0
  printf '%s' "$THM_T_ASK"; IFS= read -r answer || answer=""
  case ${answer%$'\r'} in
    2) theme_choose light ;;
    3) printf '%s' "$THM_T_ASK_DAY"; IFS= read -r day || day=""
       day=${day%$'\r'}; day=${day// /}
       case $day in "") ;; *:*) theme_day_save "hours=$day" || true ;; *) theme_day_save "location=$day" || true ;; esac
       theme_choose auto ;;
    *) theme_choose dark ;;
  esac
}

# theme_install_schemes DIR — installs DIR/colorschemes/*.colorscheme. A scheme that is already there with the same content
# and was not put there by this installer belongs to another tool shipping the same file: it stays that tool's, so that
# uninstalling one of the two does not take the scheme away from the other.
theme_install_schemes() {
  local c dst
  for c in "$1"/colorschemes/*.colorscheme; do
    dst=$(realpath -ms "$THEME_KONSOLE_DIR/${c##*/}")
    if [ -e "$dst" ] && ! _nasz "$dst" && [ "${KOPIA_PRZEJMIJ:-}" != 1 ] && cmp -s "$c" "$dst"; then continue; fi
    wstaw 644 "$c" "$dst"
  done
}

# theme_install_profile DIR — installs DIR/Deck.profile naming the scheme of the saved theme (dark and auto = the file as it
# is); auto adds the light twin and sunilo, any other theme takes them away
theme_install_profile() {
  local src=$1/Deck.profile theme tmp
  theme=$(theme_current)
  if [ "$theme" = auto ]; then theme_sunilo_install "$src"; else theme_sunilo_remove; fi
  if [ "$theme" != light ]; then wstaw 644 "$src" "$THEME_KONSOLE_DIR/Deck.profile"; return; fi
  tmp=$(mktemp)
  sed "s/^ColorScheme=.*/ColorScheme=$(theme_scheme "$theme")/" "$src" > "$tmp"
  wstaw 644 "$tmp" "$THEME_KONSOLE_DIR/Deck.profile"
  rm -f "$tmp"
}

# theme_command REPO FORCE [light|dark|auto [--hours X | --location Y]] — `install.sh theme`: without an argument shows the state, with one saves the
# choice and, when the "Deck" profile is installed, rewrites it. Status 2 = bad argument, 1 = refused.
theme_command() {
  local repo=$1 force=$2 arg=${3:-} theme day=""
  if [ -z "$arg" ]; then
    theme=$(theme_current)
    [ "$theme" != auto ] || theme="auto, $(theme_day_setting)"
    printf "$THM_T_STATE\n" "$theme"
    printf '%s\n' "$THM_T_USAGE"
    return 0
  fi
  if ! theme=$(theme_normalize "$arg"); then
    printf "$THM_T_BAD_VALUE\n" "$arg" >&2
    printf '%s\n' "$THM_T_USAGE" >&2
    return 2
  fi
  shift 3
  while [ $# -gt 0 ]; do
    case $theme:$1 in
      auto:--hours)    day=hours=${2:-} ;;
      auto:--location) day=location=${2:-} ;;
      *) printf '%s\n' "$THM_T_USAGE" >&2; return 2 ;;
    esac
    shift; [ $# -eq 0 ] || shift
  done
  if [ "$theme" = auto ] && [ "$force" != 1 ] && theme_sunilo_foreign; then warn "$THM_T_FOREIGN"; return 1; fi
  [ -z "$day" ] || theme_day_save "$day" || return 2
  theme_choose "$theme" "$force" || return 1
  if _nasz "$(realpath -ms "$THEME_KONSOLE_DIR/Deck.profile")"; then
    theme_install_schemes "$repo/konsole-deck"
    theme_install_profile "$repo/konsole-deck"
    theme_sunilo_start
    if [ "$theme" = auto ]; then printf "$THM_T_AUTO\n" "$(theme_day_setting)"; else printf "$THM_T_APPLIED\n" "$theme"; fi
  else
    printf "$THM_T_SAVED\n" "$theme" "$repo"
  fi
}
