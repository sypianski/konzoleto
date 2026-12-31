# companions.sh — the programs that come with konzoleto: Butiko (app store) and Diktilo (dictation). To `source`:
#
#   . "$REPO/wspolne/companions.sh"
#   companion_butiko 0|1                `install.sh deck`: Butiko is a regular part, installed without a question (0 = left out)
#   companion_offer diktilo             `install.sh deck`: asks when there is a terminal; neither step stops the installation
#   companion_command NAME [--uninstall]   `install.sh diktilo|butiko`: the same as a separate command, with a status
#   companion_state NAME                absent | ours | other (read-only)
#
# Each is a separate program with its own licence; nothing of theirs is in this repo. Which file is downloaded, and its
# checksum, is in wspolne/COMPANIONS_PINNED. Diktilo: the default answer is no; without a terminal nothing is downloaded unless
# KONZOLETO_DIKTILO=1 (=0 answers no without asking). KONZOLETO_BUTIKO=0 leaves Butiko out, like --no-butiko. An installation that
# is already there is never touched. "ours" = installed from here (Diktilo: and unchanged since); the notes are in
# ~/.local/state/steamdeck/<name>/: companion, for Butiko also its installer (used to remove it) and the reason of the last failure.

_CMP_REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
. "$_CMP_REPO/wspolne/jezyk.sh"

CMP_T_ABOUT_DIKTILO='Diktilo %s, część rodziny vaporilo: dłuższe polecenia dla agentów mówisz, zamiast pisać je na klawiaturze ekranowej.
Stuknij View, mów, stuknij View jeszcze raz (osobny program, licencja GPL-3.0).
Co robi, zanim się zgodzisz:
  • po stuknięciu View nagrywa mikrofon, aż do drugiego stuknięcia
  • cały czas czyta przyciski pada, żeby zauważyć to stuknięcie
  • wpisuje rozpoznany tekst tak, jakby był pisany na klawiaturze
  • działa w tle od początku sesji (usługa użytkownika)
  • rozpoznaje mowę na tym urządzeniu (jednorazowo pobiera model, 574 MB, z Hugging Face) albo wysyła nagrania na serwer, którego adres sam podasz; o wybór zapyta'
CMP_T_ABOUT_BUTIKO='Butiko: sklep z aplikacjami na Decka (osobny program, darmowy do użytku niekomercyjnego). Aktualizuje konzoleto jednym przyciskiem. Trafia do ~/Applications.'
CMP_T_FROM='Pobieram: %s'
CMP_T_Q='Zainstalować %s? [y/N] '
CMP_T_NO='%s pominięte. Później: bash %s/install.sh %s'
CMP_T_NOT_YET='%s nie ma jeszcze publicznego wydania, więc nie ma czego pobrać.'
CMP_T_NO_PROGRAM='brak programu %s (potrzebny do pobrania)'
CMP_T_NO_FILE='nie udało się pobrać %s; nic nie zainstalowano'
CMP_T_BAD_SUM='suma SHA256 pobranego pliku się nie zgadza (oczekiwana %s, jest %s); plik skasowany, nic nie uruchomiono'
CMP_T_BAD_PACKAGE='w paczce nie ma instalatora; nic nie zainstalowano'
CMP_T_ALREADY='%s jest już zainstalowane; nic nie zmieniam.'
CMP_T_FAILED='instalacja %s się nie udała (kod %s). Ponów: bash %s/install.sh %s'
CMP_T_SETUP='Diktilo jest wgrane, ale nieskonfigurowane, więc jeszcze nie działa. Dokończ: ~/.local/bin/diktilo setup && systemctl --user enable --now diktilo.service'
CMP_T_SERVICE='Diktilo jest wgrane, ale jego usługa się zatrzymała, więc dyktowanie nie działa. Powód: journalctl --user -u diktilo -n 20, potem: systemctl --user restart diktilo.service'
CMP_T_OTHER='Diktilo z innego źródła jest już na tym urządzeniu; zostaje bez zmian.'
CMP_T_REMOVE_OTHER='%s nie zostało zainstalowane przez konzoleto albo zmieniło się od tamtej pory; zostaje.'
CMP_T_REMOVE_BUTIKO='Butiko odinstalujesz jego własnym instalatorem (opcja --uninstall): %s'
CMP_T_BUTIKO_STAYS='Butiko zostaje, bo może obsługiwać inne aplikacje. Usuniesz je: bash %s/install.sh butiko --uninstall'
CMP_T_BUTIKO_KEPT='Butiko jest już zainstalowane; zostaje bez zmian.'
CMP_T_INSTALLER='instalator %s przerwał pracę (kod %s)'
CMP_T_UNKNOWN='nieznana opcja: %s (dozwolone: --uninstall)'
CMP_E_ABOUT_DIKTILO='Diktilo %s, part of the vaporilo family: say the longer prompts for the agents instead of typing them on the on-screen keyboard.
Tap View, speak, tap View again (a separate program, GPL-3.0 licence).
What it does, before you agree:
  • after a tap of View it records the microphone until the second tap
  • it reads the pad buttons all the time, to notice that tap
  • it types the recognised text as if it came from a keyboard
  • it runs in the background from the start of the session (a user service)
  • it recognises speech on this device (downloads a model once, 574 MB, from Hugging Face) or sends the recordings to a server whose address you give; it will ask which'
CMP_E_ABOUT_BUTIKO='Butiko: an app store for the Deck (a separate program, free for non-commercial use). It updates konzoleto with one button. It goes to ~/Applications.'
CMP_E_FROM='Downloading: %s'
CMP_E_Q='Install %s? [y/N] '
CMP_E_NO='%s skipped. Later: bash %s/install.sh %s'
CMP_E_NOT_YET='%s has no public release yet, so there is nothing to download.'
CMP_E_NO_PROGRAM='the program %s is missing (needed for the download)'
CMP_E_NO_FILE='could not download %s; nothing installed'
CMP_E_BAD_SUM='the SHA256 checksum of the downloaded file does not match (expected %s, got %s); file deleted, nothing was run'
CMP_E_BAD_PACKAGE='the package has no installer in it; nothing installed'
CMP_E_ALREADY='%s is already installed; changing nothing.'
CMP_E_FAILED='installing %s failed (code %s). Try again: bash %s/install.sh %s'
CMP_E_SETUP='Diktilo is in place but not set up, so it does not work yet. To finish: ~/.local/bin/diktilo setup && systemctl --user enable --now diktilo.service'
CMP_E_SERVICE='Diktilo is in place, but its service stopped, so dictation does not work. The reason: journalctl --user -u diktilo -n 20, then: systemctl --user restart diktilo.service'
CMP_E_OTHER='Diktilo from another source is already on this device; left as it is.'
CMP_E_REMOVE_OTHER='%s was not installed by konzoleto or has changed since then; it stays.'
CMP_E_REMOVE_BUTIKO='Uninstall Butiko with its own installer (option --uninstall): %s'
CMP_E_BUTIKO_STAYS='Butiko stays, because it may look after other apps. To remove it: bash %s/install.sh butiko --uninstall'
CMP_E_BUTIKO_KEPT='Butiko is already installed; left as it is.'
CMP_E_INSTALLER='the installer of %s stopped (code %s)'
CMP_E_UNKNOWN='unknown option: %s (allowed: --uninstall)'
jezyk_wybierz CMP

_cmp_label() { case $1 in diktilo) printf Diktilo ;; *) printf Butiko ;; esac; }
_cmp_pin()   { sed -n "s/^${1^^}_$2=//p" "${KONZOLETO_COMPANIONS_PINNED:-$_CMP_REPO/wspolne/COMPANIONS_PINNED}" 2>/dev/null | head -1 | tr -d '[:space:]'; }
_cmp_url()   { local u; u=$(_cmp_pin "$1" URL); printf '%s' "${u//\{VERSION\}/$(_cmp_pin "$1" VERSION)}"; }
_cmp_note()  { printf '%s' "${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/$1/companion"; }
_cmp_say()   { printf 'konzoleto: %s\n' "$*" >&2; }
_cmp_drop()  { rm -f -- "$(_cmp_note "$1")" "$(_cmp_note "$1")-installer.sh" "$(_cmp_note "$1")-error"; rmdir -- "$(dirname "$(_cmp_note "$1")")" 2>/dev/null || true; }
# why the last attempt failed, for the closing screen; empty when it did not
companion_error() { head -n 1 "$(_cmp_note "$1")-error" 2>/dev/null || true; }
_DIK_LIB=$HOME/.local/lib/diktilo

# is there a file to offer (a 64-digit checksum)
companion_available() { [[ $(_cmp_pin "$1" SHA256) =~ ^[0-9a-f]{64}$ ]] && [[ $(_cmp_url "$1") == https://* ]]; }

companion_state() {
  if [ "$1" = diktilo ]; then
    # its installer writes MANIFEST with the checksums of its files; the note keeps the checksum of that list, so an
    # update made by Butiko or by hand (a new list) means that somebody else looks after it now
    if [ -f "$_DIK_LIB/MANIFEST" ] && [ "$(cat "$(_cmp_note diktilo)" 2>/dev/null)" = "$(sha256sum < "$_DIK_LIB/MANIFEST" | cut -d' ' -f1)" ]; then echo ours
    elif [ -f "$_DIK_LIB/MANIFEST" ] || [ -e "$HOME/.local/bin/diktilo" ] || [ -L "$HOME/.local/bin/diktilo" ] || [ -e "$HOME/.config/systemd/user/diktilo.service" ]; then echo other
    else echo absent; fi
  # an attempt of ours that stopped half-way is no installation: the next run repeats it
  elif [ "$(cat "$(_cmp_note butiko)" 2>/dev/null)" = started ]; then echo absent
  elif [ -e "$HOME/.config/butiko/apps.toml" ] || [ -e "$HOME/Applications/Butiko.AppImage" ]; then
    if [ -f "$(_cmp_note butiko)" ]; then echo ours; else echo other; fi
  else echo absent; fi
}

_cmp_terminal() { [ "${KONZOLETO_INTERAKTYWNIE:-}" = 1 ] || { [ -t 0 ] && [ -t 1 ]; }; }

_cmp_consent() {
  local var=KONZOLETO_${1^^} answer=""
  case ${!var:-} in 1) return 0 ;; 0) return 1 ;; esac
  _cmp_terminal || return 1
  printf "$CMP_T_Q" "$(_cmp_label "$1")"
  IFS= read -r answer || answer=""
  case ${answer,,} in y|yes|t|tak) return 0 ;; esac
  return 1
}

# _cmp_install NAME — status of the program's own installer; 1 when it never got to run
_cmp_install() (
  name=$1 url=$(_cmp_url "$1") sum=$(_cmp_pin "$1" SHA256) rc=0 note=$(_cmp_note "$1")
  _cmp_say() { printf 'konzoleto: %s\n' "$*" >&2; mkdir -p "$(dirname "$note")"; printf '%s\n' "$*" > "$note-error"; }
  for p in curl sha256sum tar; do command -v "$p" >/dev/null 2>&1 || { _cmp_say "$(printf "$CMP_T_NO_PROGRAM" "$p")"; exit 1; }; done
  tmp=$(mktemp -d "${TMPDIR:-/tmp}/konzoleto-$name.XXXXXX") || exit 1
  trap 'rm -rf -- "$tmp"' EXIT
  printf "$CMP_T_FROM\n" "$url"
  curl -fsSL --proto '=https' --tlsv1.2 --retry 2 --connect-timeout 20 -o "$tmp/download" "$url" \
    || { _cmp_say "$(printf "$CMP_T_NO_FILE" "$url")"; exit 1; }
  got=$(sha256sum < "$tmp/download" | cut -d' ' -f1)
  [ "$got" = "$sum" ] || { _cmp_say "$(printf "$CMP_T_BAD_SUM" "$sum" "$got")"; exit 1; }
  args=()
  if [ "$name" = butiko ]; then
    mkdir -p "$(dirname "$note")"
    cp -f "$tmp/download" "$note-installer.sh"; echo started > "$note"
    BUTIKO_STEAM=${2:-no} bash "$tmp/download" 2> "$tmp/err" || rc=$?
    cat "$tmp/err" >&2
    if [ "$rc" = 0 ]; then echo "$sum" > "$note"; rm -f "$note-error"
    else
      why=$(tail -n 1 "$tmp/err"); [ -n "$why" ] || why=$(printf "$CMP_T_INSTALLER" "$(_cmp_label "$name")" "$rc")
      printf '%s\n' "$why" > "$note-error"
    fi
    exit "$rc"
  fi
  mkdir "$tmp/x" && tar -xzf "$tmp/download" -C "$tmp/x" --strip-components=1 --no-same-owner 2>/dev/null && [ -f "$tmp/x/install.sh" ] \
    || { _cmp_say "$CMP_T_BAD_PACKAGE"; exit 1; }
  # with a terminal its installer asks where speech is recognised; without one: on this device
  _cmp_terminal || args=(--yes --engine local)
  args+=(--ui-language "$KONZOLETO_JEZYK")
  bash "$tmp/x/install.sh" "${args[@]}" || rc=$?
  if [ -f "$_DIK_LIB/MANIFEST" ] && [ "$rc" != 3 ]; then
    mkdir -p "$(dirname "$note")" && sha256sum < "$_DIK_LIB/MANIFEST" | cut -d' ' -f1 > "$note"
    # everything is in place, but it does not run: 4 = not set up, 1 = the service stopped right after its start
    case $rc in 0) rm -f "$note-error" ;; 4) printf '%s\n' "$CMP_T_SETUP" > "$note-error" ;; *) printf '%s\n' "$CMP_T_SERVICE" > "$note-error" ;; esac
  fi
  exit "$rc"
)

# _cmp_run NAME [yes|no|ask] — question (Diktilo), installation, one line about the result. Status 0: installed or declined.
# The second argument is for Butiko: its shortcut in the Steam Library.
_cmp_run() {
  local label rc=0
  label=$(_cmp_label "$1")
  printf '\n'
  if [ "$1" = diktilo ]; then printf "$CMP_T_ABOUT_DIKTILO\n" "$(_cmp_pin diktilo VERSION)"; else printf '%s\n' "$CMP_T_ABOUT_BUTIKO"; fi
  if [ "$1" = diktilo ] && ! _cmp_consent "$1"; then printf "$CMP_T_NO\n" "$label" "$_CMP_REPO" "$1"; return 0; fi
  _cmp_install "$@" || rc=$?
  case $1:$rc in
    *:0) ;;
    diktilo:3) _cmp_say "$CMP_T_OTHER" ;;
    diktilo:4) _cmp_say "$CMP_T_SETUP" ;;
    diktilo:*) if [ "$(companion_state diktilo)" = ours ]; then _cmp_say "$CMP_T_SERVICE"
               else _cmp_say "$(printf "$CMP_T_FAILED" "$label" "$rc" "$_CMP_REPO" "$1")"; fi ;;
    *) _cmp_say "$(printf "$CMP_T_FAILED" "$label" "$rc" "$_CMP_REPO" "$1")" ;;
  esac
  return "$rc"
}

# companion_offer NAME — a step of `install.sh deck`: silent when there is nothing to offer or to ask; always status 0
companion_offer() {
  local var=KONZOLETO_${1^^}
  companion_available "$1" && [ "$(companion_state "$1")" = absent ] || return 0
  [ -n "${!var:-}" ] || _cmp_terminal || return 0
  _cmp_run "$1" || true
}

# companion_butiko WANTED [yes|no] — the Butiko step of `install.sh deck`: no question, always status 0. An existing Butiko stays as
# it is. The second argument: did the user agree to shortcuts in Steam.
companion_butiko() {
  [ "$1" = 1 ] && [ "${KONZOLETO_BUTIKO:-}" != 0 ] || return 0
  if [ "$(companion_state butiko)" != absent ]; then echo "$CMP_T_BUTIKO_KEPT"; return 0; fi
  companion_available butiko || return 0
  _cmp_run butiko "${2:-no}" || true
}

# companion_remove NAME [quiet] — what was installed from here (settings and history stay). Butiko is removed only when asked for
# by name: `install.sh butiko --uninstall` or the question of the uninstaller.
companion_remove() {
  if [ "$1" = diktilo ] && [ "$(companion_state diktilo)" = ours ] && [ -f "$_DIK_LIB/uninstall.sh" ]; then
    bash "$_DIK_LIB/uninstall.sh" || return $?
    _cmp_drop diktilo
  elif [ "$1" = butiko ] && [ "$(companion_state butiko)" = ours ] && [ -f "$(_cmp_note butiko)-installer.sh" ]; then
    bash "$(_cmp_note butiko)-installer.sh" --uninstall || return $?
    _cmp_drop butiko
  elif [ "${2:-}" = quiet ] || [ "$(companion_state "$1")" = absent ]; then return 0
  elif [ "$1" = butiko ]; then printf "$CMP_T_REMOVE_BUTIKO\n" "$(_cmp_url butiko)"
  else printf "$CMP_T_REMOVE_OTHER\n" "$(_cmp_label "$1")"; fi
}

companion_command() {
  case ${2:-} in
    --uninstall) companion_remove "$1"; return ;;
    "") ;;
    *) printf "konzoleto: $CMP_T_UNKNOWN\n" "$2" >&2; return 2 ;;
  esac
  if [ "$(companion_state "$1")" != absent ]; then printf "$CMP_T_ALREADY\n" "$(_cmp_label "$1")"; return 0; fi
  if ! companion_available "$1"; then printf "$CMP_T_NOT_YET\n" "$(_cmp_label "$1")"; return 1; fi
  local steam=no; ! _cmp_terminal || steam=ask
  _cmp_run "$1" "$steam"
}
