# daemon.sh — the pad daemons shipped in daemons/ (salto, rado): installation, removal and the checks shared by their
# install.sh / uninstall.sh, by `install.sh status`, by doctor and by the Butiko entries script. To be sourced.
#
#   . "$REPO/wspolne/daemon.sh"
#   daemon_install salto [--take-over]     files, user service, consent; refuses when somebody else installed the daemon
#   daemon_uninstall salto                 removes only what daemon_install put there, restores what was there before
#   daemon_source salto                    konzoleto | other | none      (read-only)
#   daemon_foreign salto                   one line per sign of an installation konzoleto does not own; status 0 = found
#   daemon_butiko_entry salto              status 0 = this repo's Butiko entry may go on the Deck's list
#   daemon_for_id saltilo-deck             the daemon behind a Butiko entry id (salto), nothing for other ids
#
# What an installation is: ~/.local/bin/<name>.py, ~/.config/systemd/user/<name>.service (enabled and started) and, when
# the clone has an overlay (private/<name>.toml), a copy of it in ~/.local/share/konzoleto/overlay/. The files go through
# wspolne/kopia.sh (KOMPONENT=<name>): whatever they overwrite is backed up and comes back on removal.
#
# Privileges: none are taken. Nothing here runs sudo, changes groups or writes udev rules. On SteamOS the logged-in user
# can read the pad's hidraw device already; when it cannot, the installer only says what to do (_dmn_pad_check).
#
# Steam: salto talks to the Steam interface through CEF remote debugging. That is the existing consent "debug" of
# wspolne/zgoda.sh: asked for in a terminal, taken from KONZOLETO_STEAM_ZGODA or the saved file otherwise. Without it
# the flag file is not created and the daemon never contacts CEF (it reads the consent file itself). rado does not touch
# Steam at all.
#
# Another installation: the same daemons used to be installed from the author's other repository (same file and unit
# names, unit names before 2026-11-28: saltilo-deck, rado-deck). The same program must not run twice, and two
# installers must not both claim the files, so:
#   - "ours" = the file is on our list (~/.local/state/steamdeck/<name>/pliki) and still has the content we wrote
#     (installed.sha256); anything else in those places is another installation;
#   - daemon_install then changes nothing and says so (exit code 3; 0 with KONZOLETO_DAEMON_SOFT=1, used by
#     `install.sh deck`). daemon_uninstall never touches an installation that is not ours;
#   - --take-over (KONZOLETO_DAEMON_TAKEOVER=1) is the explicit way to move to this repo: the other installation is
#     stopped, its files are backed up by kopia.sh, its own record of files is set aside, and removal brings all of it back.
#
# Variables for tests: KONZOLETO_HIDRAW_SYS, KONZOLETO_HIDRAW_DEV (where the pad check looks), KONZOLETO_PRIVATE_DIR,
# KONZOLETO_STEAM_DIR, XDG_STATE_HOME, XDG_DATA_HOME.

DAEMON_REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
. "$DAEMON_REPO/wspolne/zaleznosci.sh"   # msg / warn / die, zal_sprawdz; loads jezyk.sh
. "$DAEMON_REPO/wspolne/zgoda.sh"        # consent "debug" and the CEF flag

DAEMON_NAMES="salto rado"

# --- texts (Polish in DMN_T_*, English in DMN_E_*; the language is chosen by jezyk.sh) -------------------------------
DMN_T_UNKNOWN='Nieznany demon: %s (są: %s)'
DMN_T_BAD_OPTION='Nieznana opcja: %s (dozwolona: --take-over)'
DMN_T_F_FILE='  - %s (plik, którego konzoleto nie instalował)'
DMN_T_F_CHANGED='  - %s (zmieniony, odkąd zainstalował go konzoleto)'
DMN_T_F_STATE='  - %s (stan instalacji z innego źródła)'
DMN_T_OTHER_1='%s jest już zainstalowany z innego źródła (nie przez konzoleto):'
DMN_T_OTHER_2='Nic nie zostało zmienione: ten sam demon nie może działać dwa razy, a konzoleto nie przejmuje cudzej instalacji sam.
Zostaw ją (działa dalej jak dotąd) albo przejdź na wersję z tego repo jawnym poleceniem:
  bash %s/install.sh %s --take-over
Przejęcie zatrzymuje tamtą usługę, robi kopie jej plików (wracają przy „bash install.sh %s --uninstall”) i instaluje
wersję z tego repo. Jeśli tamtą instalację aktualizuje sklep albo inne repo, najpierw wyłącz tam jej aktualizacje,
inaczej nadpisze tę.'
DMN_T_TAKING_OVER='Przejmuję instalację %s z innego źródła (kopie jej plików zostają w %s).'
DMN_T_SELFTEST='Testy logiki %s nie przechodzą na tym Pythonie (%s) — nic nie zostało zmienione.'
DMN_T_PAD_NO_ACCESS='ten użytkownik nie może czytać pada (%s). Demon się zainstaluje, ale nie zobaczy przycisków, dopóki nie dostanie dostępu. SteamOS daje go zalogowanemu użytkownikowi sam (reguły udev Steama); na innym systemie zainstaluj pakiet reguł udev Steama (steam-devices) albo dodaj się do grupy, do której należy urządzenie (ls -l %s; zwykle: sudo usermod -aG input "$USER"), i zaloguj się od nowa. Instalator sam nie używa sudo i nie zmienia uprawnień.'
DMN_T_PAD_NONE='(Nie widzę wbudowanego kontrolera Steam Decka: demon będzie na niego czekał.)'
DMN_T_RUNNING='%s działa — log: journalctl --user -u %s -f'
DMN_T_NOT_STARTED='pliki %s są na miejscu, ale usługi nie udało się włączyć (brak sesji systemd użytkownika, np. przez ssh?). Włącz ją w terminalu na Decku: systemctl --user enable --now %s.service'
DMN_T_CRASHED='pliki %s są na miejscu, ale usługa zaraz po starcie przestała działać. Co się stało: journalctl --user -u %s -n 30'
DMN_T_OLDER_COPY='  wcześniejsza kopia zostaje w: %s'
DMN_T_NO_CONSENT='salto przełącza aplikacje, ale bez zgody „debug” nie mówi interfejsowi Steama, która jest na wierzchu: po przełączeniu L4/R4 klawiatura ekranowa (≡, Steam + X) może trafić do poprzedniej aplikacji. Zgodę dasz albo cofniesz: bash %s/install.sh steam-zgoda'
DMN_T_SETTINGS='  ustawienia z nakładki: %s'
DMN_T_UN_FOREIGN='%s nie został zainstalowany przez konzoleto — nie ruszam go (odinstaluj go tam, skąd pochodzi).'
DMN_T_UN_NONE='%s nie jest zainstalowany.'
DMN_T_UN_MIXED='%s: po instalacji z konzoleto jego pliki zmieniło inne źródło — nie ruszam ich. Gdy ma wrócić wersja z tego repo: bash %s/install.sh %s --take-over'
DMN_T_UN_RESTORED='%s z tego repo usunięty; przywrócona i uruchomiona poprzednia instalacja (z kopii).'
DMN_T_UN_DONE='%s usunięty. %s'
DMN_T_UN_FLAG='Zdalne debugowanie Steama: flaga usunięta (%s) — nic z konzoleto już jej nie używa.'
DMN_T_WITHOUT_SALTO='L4/R4 nie przełączają już aplikacji.'
DMN_T_WITHOUT_RADO='R2 + lewa gałka nie przewija już w Konsole, a stuknięcie R2 nie skacze do agenta.'
DMN_T_ST_OURS='%s: zainstalowany z tego repo'
DMN_T_ST_OTHER='%s: zainstalowany z innego źródła (nie przez konzoleto; przejście: bash install.sh %s --take-over)'
DMN_T_ST_NONE='%s: nie jest zainstalowany (bash install.sh %s)'
DMN_T_FAILED='Instalacja %s przerwana (kod %s). Stan sprzed instalacji przywraca: bash %s/install.sh %s --uninstall'
DMN_E_UNKNOWN='Unknown daemon: %s (there are: %s)'
DMN_E_BAD_OPTION='Unknown option: %s (allowed: --take-over)'
DMN_E_F_FILE='  - %s (a file konzoleto did not install)'
DMN_E_F_CHANGED='  - %s (changed since konzoleto installed it)'
DMN_E_F_STATE='  - %s (installation state from another source)'
DMN_E_OTHER_1='%s is already installed from another source (not by konzoleto):'
DMN_E_OTHER_2='Nothing has been changed: the same daemon must not run twice, and konzoleto does not take over an installation it does not own by itself.
Leave it (it keeps working as before) or move to the version from this repo with an explicit command:
  bash %s/install.sh %s --take-over
Taking over stops that service, backs up its files (they come back with "bash install.sh %s --uninstall") and installs
the version from this repo. If a store or another repo updates that installation, switch its updates off there first,
or it will overwrite this one.'
DMN_E_TAKING_OVER='Taking over the %s installation from another source (backups of its files stay in %s).'
DMN_E_SELFTEST='The logic tests of %s fail on this Python (%s) — nothing has been changed.'
DMN_E_PAD_NO_ACCESS='this user cannot read the pad (%s). The daemon will be installed, but it will not see the buttons until it gets access. SteamOS grants it to the logged-in user by itself (the udev rules shipped with Steam); on another system install the package with those rules (steam-devices) or add yourself to the group that owns the device (ls -l %s; usually: sudo usermod -aG input "$USER") and log in again. The installer itself does not use sudo and does not change permissions.'
DMN_E_PAD_NONE='(No built-in Steam Deck controller found: the daemon will wait for it.)'
DMN_E_RUNNING='%s is running — log: journalctl --user -u %s -f'
DMN_E_NOT_STARTED='the files of %s are in place, but the service could not be enabled (no systemd user session, e.g. over ssh?). Enable it in a terminal on the Deck: systemctl --user enable --now %s.service'
DMN_E_CRASHED='the files of %s are in place, but the service stopped right after it started. To see why: journalctl --user -u %s -n 30'
DMN_E_OLDER_COPY='  the earlier backup stays in: %s'
DMN_E_NO_CONSENT='salto switches apps, but without the consent "debug" it does not tell the Steam interface which one is on top: after switching with L4/R4 the on-screen keyboard (≡, Steam + X) may land in the previous app. To give or withdraw the consent: bash %s/install.sh steam-zgoda'
DMN_E_SETTINGS='  settings from the overlay: %s'
DMN_E_UN_FOREIGN='%s was not installed by konzoleto — leaving it alone (uninstall it where it came from).'
DMN_E_UN_NONE='%s is not installed.'
DMN_E_UN_MIXED='%s: another source changed its files after konzoleto installed it — leaving them alone. To bring back the version from this repo: bash %s/install.sh %s --take-over'
DMN_E_UN_RESTORED='%s from this repo removed; the previous installation restored (from the backup) and started.'
DMN_E_UN_DONE='%s removed. %s'
DMN_E_UN_FLAG='Steam remote debugging: flag removed (%s) — nothing from konzoleto uses it any more.'
DMN_E_WITHOUT_SALTO='L4/R4 no longer switch apps.'
DMN_E_WITHOUT_RADO='R2 + left stick no longer scrolls in Konsole, and a tap of R2 no longer jumps to the agent.'
DMN_E_ST_OURS='%s: installed from this repo'
DMN_E_ST_OTHER='%s: installed from another source (not by konzoleto; to move: bash install.sh %s --take-over)'
DMN_E_ST_NONE='%s: not installed (bash install.sh %s)'
DMN_E_FAILED='Installation of %s aborted (exit code %s). To restore the state from before it: bash %s/install.sh %s --uninstall'
jezyk_wybierz DMN

# --- names and places ----------------------------------------------------------------------------------------------
daemon_known() { case " $DAEMON_NAMES " in *" $1 "*) return 0 ;; esac; return 1; }

# The name the daemon had before 2026-11-28: its unit and state key in the other repository, and to this day the id of
# its entry in the Butiko list (the update state on a Deck is kept under it, so the store never renamed it).
daemon_legacy_id() { case $1 in salto) echo saltilo-deck ;; rado) echo rado-deck ;; esac; }

# daemon_for_id ID — the daemon a Butiko entry id stands for (the store's id or the plain name); empty for any other id
daemon_for_id() { case $1 in salto|saltilo-deck) echo salto ;; rado|rado-deck) echo rado ;; esac; }

_dmn_state_root() { printf '%s' "${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck"; }
_dmn_state()      { printf '%s' "$(_dmn_state_root)/$1"; }
_dmn_bin()        { printf '%s' "$HOME/.local/bin/$1.py"; }
_dmn_unit()       { printf '%s' "$HOME/.config/systemd/user/$1.service"; }
_dmn_overlay()    { printf '%s' "${XDG_DATA_HOME:-$HOME/.local/share}/konzoleto/overlay/$1.toml"; }

_dmn_systemctl() { XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}" systemctl --user "$@" 2>/dev/null; }

_dmn_sum() { sha256sum < "$1" | cut -d' ' -f1; }

# the spelling kopia.sh records a path in (no symlinks resolved); the path as given where realpath is not available
_dmn_norm() { realpath -ms "$1" 2>/dev/null || printf '%s\n' "$1"; }

# --- whose installation is it (read-only) -----------------------------------------------------------------------------
# _dmn_listed NAME FILE — FILE is on the list of files konzoleto installed for NAME
_dmn_listed() { grep -qxF "$(_dmn_norm "$2")" "$(_dmn_state "$1")/pliki" 2>/dev/null; }

# _dmn_unchanged NAME FILE — FILE still has the content konzoleto wrote there (no record of it = nothing to compare). The
# content this repo has now counts too: an update may have been interrupted between the file and its record.
_dmn_unchanged() {
  local sums want="" h p
  cmp -s "$2" "$DAEMON_REPO/daemons/$1/${2##*/}" && return 0
  sums=$(_dmn_state "$1")/installed.sha256
  [ -f "$sums" ] || return 0
  while IFS=$'\t' read -r h p; do [ "$p" = "$(_dmn_norm "$2")" ] && want=$h; done < "$sums"
  [ -n "$want" ] || return 0
  [ "$want" = "$(_dmn_sum "$2")" ]
}

# daemon_ours NAME — konzoleto installed this daemon
daemon_ours() { _dmn_listed "$1" "$(_dmn_bin "$1")"; }

# daemon_foreign NAME — one line per sign of an installation that konzoleto does not own; status 0 when there is one
daemon_foreign() {
  local n=$1 f legacy found=1
  legacy=$(daemon_legacy_id "$n")
  for f in "$(_dmn_bin "$n")" "$(_dmn_unit "$n")"; do
    [ -e "$f" ] || [ -L "$f" ] || continue
    if ! _dmn_listed "$n" "$f"; then printf "$DMN_T_F_FILE\n" "$f"; found=0
    elif ! _dmn_unchanged "$n" "$f"; then printf "$DMN_T_F_CHANGED\n" "$f"; found=0; fi
  done
  f=$HOME/.config/systemd/user/$legacy.service
  if [ -e "$f" ] || [ -L "$f" ]; then printf "$DMN_T_F_FILE\n" "$f"; found=0; fi
  f=$(_dmn_state_root)/$legacy
  if [ -f "$f/pliki" ]; then printf "$DMN_T_F_STATE\n" "$f"; found=0; fi
  return "$found"
}

# daemon_source NAME → konzoleto | other | none
daemon_source() {
  if daemon_foreign "$1" >/dev/null; then echo other
  elif daemon_ours "$1"; then echo konzoleto
  else echo none; fi
}

# daemon_status_line NAME — one line for `install.sh status`
daemon_status_line() {
  case $(daemon_source "$1") in
    konzoleto) printf "$DMN_T_ST_OURS\n" "$1" ;;
    other)     printf "$DMN_T_ST_OTHER\n" "$1" "$1" ;;
    *)         printf "$DMN_T_ST_NONE\n" "$1" "$1" ;;
  esac
}

# daemon_butiko_entry NAME — may this repo's Butiko entry for NAME (butiko/apps.d/<store id>.toml) be written to the
# Deck's list (~/.config/butiko/apps.d/)? Status 0 = yes. The entry has the same id as the store's own entry, and a file
# there replaces the store's entry as a whole, so writing it blindly would silently repoint somebody's installed "Salto"
# at this repo. It is written only when nothing says the daemon is managed from elsewhere:
#   KONZOLETO_BUTIKO_DAEMONS   1 | all = always, 0 | none = never, or the daemon names to force (e.g. "salto")
#   an entry file is already there: yes when it is this repo's (path = "~/src/konzoleto"), no when it points anywhere else
#   Butiko's marker <id>.commit is there: yes when that commit is in this clone (installed from here), no otherwise
#   an installation of the daemon that konzoleto does not own (daemon_foreign): no
daemon_butiko_entry() {
  local n=$1 cfg=$HOME/.config/butiko marks=$HOME/.local/state/butiko id commit
  id=$(daemon_legacy_id "$n")
  case " ${KONZOLETO_BUTIKO_DAEMONS:-} " in
    *" 0 "*|*" none "*)          return 1 ;;
    *" 1 "*|*" all "*|*" $n "*)  return 0 ;;
  esac
  if [ -f "$cfg/apps.d/$id.toml" ]; then
    grep -qE '^path[[:space:]]*=[[:space:]]*"~/src/kon[sz]oleto"' "$cfg/apps.d/$id.toml" || return 1
    return 0
  fi
  if [ -s "$marks/$id.commit" ]; then
    commit=$(head -n 1 "$marks/$id.commit")
    case $commit in ''|*[!0-9a-f]*) return 1 ;; esac
    git -C "$DAEMON_REPO" cat-file -e "$commit^{commit}" 2>/dev/null || return 1
  fi
  daemon_foreign "$n" >/dev/null && return 1
  return 0
}

# --- installation ------------------------------------------------------------------------------------------------------
# The built-in controller's hidraw device must be readable. Read-only: nothing is opened, nothing is changed.
_dmn_pad_check() {
  local sys=${KONZOLETO_HIDRAW_SYS:-/sys/class/hidraw} dev=${KONZOLETO_HIDRAW_DEV:-/dev} p node found=0
  for p in "$sys"/hidraw*; do
    [ -r "$p/device/uevent" ] || continue
    grep -q '28DE:00001205' "$p/device/uevent" 2>/dev/null || continue
    found=1
    node=$dev/${p##*/}
    if [ ! -r "$node" ]; then warn "$(printf "$DMN_T_PAD_NO_ACCESS" "$node" "$node")"; return 0; fi
  done
  [ "$found" = 1 ] || msg "$DMN_T_PAD_NONE"
}

# What kopia.sh needs before a foreign installation is replaced: it is stopped, and everything that says "these files are
# mine" on its side is put where removal can bring it back from.
_dmn_take_over() {
  local n=$1 legacy f old older
  legacy=$(daemon_legacy_id "$n")
  # which of its services started by themselves: removal switches exactly these on again
  if [ ! -e "$STAN/units-before" ]; then
    mkdir -p "$STAN"
    for f in "$n" "$legacy"; do
      if [ -e "$HOME/.config/systemd/user/$f.service" ] && _dmn_systemctl is-enabled "$f.service" >/dev/null; then echo "$f"; fi
    done > "$STAN/units-before"
  fi
  _dmn_systemctl disable --now "$legacy.service" || true
  _dmn_systemctl stop "$n.service" || true
  mkdir -p "$STAN"
  # a file of ours that somebody changed since: no longer ours, so `wstaw` backs it up like any other file
  for f in "$(_dmn_bin "$n")" "$(_dmn_unit "$n")"; do
    if [ -e "$f" ] && _dmn_listed "$n" "$f" && ! _dmn_unchanged "$n" "$f"; then
      grep -vxF "$(_dmn_norm "$f")" "$STAN/pliki" > "$STAN/pliki.new" || true
      mv -f "$STAN/pliki.new" "$STAN/pliki"
      # a second take-over: what is there now comes back on removal; the backup of the first one is kept outside $STAN
      old=$STAN/kopia$(_dmn_norm "$f")
      if [ -e "$old" ] || [ -L "$old" ]; then
        older=${XDG_STATE_HOME:-$HOME/.local/state}/konzoleto/daemon-copies/$(date +%Y%m%d-%H%M%S)
        mkdir -p "$older"
        mv "$old" "$older/${f##*/}"
        printf "$DMN_T_OLDER_COPY\n" "$older/${f##*/}"
      fi
    fi
  done
  # the unit under the old name: backed up and taken out of systemd's sight (removal puts it back)
  old=$(_dmn_norm "$HOME/.config/systemd/user/$legacy.service")
  if [ -e "$old" ] || [ -L "$old" ]; then
    if [ ! -e "$STAN/kopia$old" ]; then mkdir -p "$(dirname "$STAN/kopia$old")"; cp -a "$old" "$STAN/kopia$old"; fi
    rm -f "$old"
    _nasz "$old" || echo "$old" >> "$STAN/pliki"
  fi
  # the other installer's own list of files: set aside, so that only one installer claims them
  old=$(_dmn_state_root)/$legacy
  if [ -f "$old/pliki" ]; then
    mkdir -p "$STAN/foreign-state"
    rm -rf "$STAN/foreign-state/$legacy"
    mv "$old" "$STAN/foreign-state/$legacy"
  fi
}

_dmn_record_sums() {
  local n=$1 f
  for f in "$(_dmn_bin "$n")" "$(_dmn_unit "$n")"; do
    [ -f "$f" ] || continue
    printf '%s\t%s\n' "$(_dmn_sum "$f")" "$(_dmn_norm "$f")"
  done > "$STAN/installed.sha256"
}

# A failure half-way through the files: say how to get back (removal restores the backups).
_dmn_on_exit() {
  local code=$?
  [ "$code" -eq 0 ] || [ -z "${_DMN_INSTALLING:-}" ] \
    || printf "%s: $DMN_T_FAILED\n" "$ZAL_T_PREF_BLAD" "$_DMN_INSTALLING" "$code" "$DAEMON_REPO" "$_DMN_INSTALLING" >&2
}

# daemon_install NAME [--take-over]
daemon_install() {
  local n=${1:-} a takeover=0 soft=0 src py signs="" priv over
  [ $# -gt 0 ] && shift
  daemon_known "$n" || die "$(printf "$DMN_T_UNKNOWN" "$n" "$DAEMON_NAMES")"
  [ "${KONZOLETO_DAEMON_TAKEOVER:-}" = 1 ] && takeover=1
  [ "${KONZOLETO_DAEMON_SOFT:-}" = 1 ] && soft=1
  for a in "$@"; do
    case $a in --take-over) takeover=1 ;; *) die "$(printf "$DMN_T_BAD_OPTION" "$a")" ;; esac
  done
  src=$DAEMON_REPO/daemons/$n

  # 1. checks, before any change: programs, another installation, the daemon's own logic on this Python
  zal_sprawdz "$n" || return 1
  if signs=$(daemon_foreign "$n"); then
    if [ "$takeover" != 1 ]; then
      printf "$DMN_T_OTHER_1\n" "$n"
      printf '%s\n' "$signs"
      printf "$DMN_T_OTHER_2\n" "$DAEMON_REPO" "$n" "$n"
      [ "$soft" = 1 ] && return 0
      return 3
    fi
  else
    signs=""
  fi
  py=/usr/bin/python3; [ -x "$py" ] || py=python3
  "$py" -B "$src/test_$n.py" >/dev/null || die "$(printf "$DMN_T_SELFTEST" "$n" "$py")"
  _dmn_pad_check

  # 2. consent to the Steam interface (salto only). A flag that is already there is no consent: other programs create it too
  if [ "$n" = salto ]; then
    zgoda_pytaj debug
  fi

  # 3. files
  KOMPONENT=$n; . "$DAEMON_REPO/wspolne/kopia.sh"
  _DMN_INSTALLING=$n
  trap _dmn_on_exit EXIT
  if [ -n "$signs" ]; then
    printf "$DMN_T_TAKING_OVER\n" "$n" "$STAN/kopia"
    _dmn_take_over "$n"
  fi
  wstaw 755 "$src/$n.py" "$(_dmn_bin "$n")"
  wstaw 644 "$src/$n.service" "$(_dmn_unit "$n")"
  _dmn_record_sums "$n"          # at once: files without a matching record would count as somebody else's
  priv=${KONZOLETO_PRIVATE_DIR:-$DAEMON_REPO/private}/$n.toml
  over=$(_dmn_overlay "$n")
  if [ -f "$priv" ]; then
    wstaw 644 "$priv" "$over"
    printf "$DMN_T_SETTINGS\n" "$over"
  elif _nasz "$(_dmn_norm "$over")"; then          # the overlay no longer has settings for this daemon
    rm -f "$over"
    grep -vxF "$(_dmn_norm "$over")" "$STAN/pliki" > "$STAN/pliki.new" || true
    mv -f "$STAN/pliki.new" "$STAN/pliki"
  fi

  # 4. the flag of Steam's remote debugging, only with the consent
  if [ "$n" = salto ] && zgoda_tak debug; then zgoda_flaga_zaloz; fi

  # 5. the service
  if _dmn_systemctl daemon-reload && _dmn_systemctl enable "$n.service" && _dmn_systemctl restart "$n.service"; then
    sleep "${KONZOLETO_DAEMON_SETTLE:-1.5}"          # `restart` succeeds as soon as the program starts, even one that ends at once
    if _dmn_systemctl is-active --quiet "$n.service"; then printf "$DMN_T_RUNNING\n" "$n" "$n"
    else warn "$(printf "$DMN_T_CRASHED" "$n" "$n")"; fi
  else
    warn "$(printf "$DMN_T_NOT_STARTED" "$n" "$n")"
  fi
  if [ "$n" = salto ] && ! zgoda_tak debug; then printf "$DMN_T_NO_CONSENT\n" "$DAEMON_REPO"; fi
  _DMN_INSTALLING=""
  trap - EXIT
}

# --- removal -------------------------------------------------------------------------------------------------------------
# _dmn_drop_marker NAME — Butiko's "installed at this commit" for a daemon installed from this repo (its entry points here, or
# the commit is in this clone); without it the store would go on offering updates of something that is gone
_dmn_drop_marker() {
  local id mark commit
  id=$(daemon_legacy_id "$1"); mark=$HOME/.local/state/butiko/$id
  [ -f "$mark.commit" ] || return 0
  if ! grep -qsE '^path[[:space:]]*=[[:space:]]*"~/src/kon[sz]oleto"' "$HOME/.config/butiko/apps.d/$id.toml"; then
    commit=$(head -n 1 "$mark.commit")
    [[ $commit =~ ^[0-9a-f]+$ ]] && git -C "$DAEMON_REPO" cat-file -e "$commit^{commit}" 2>/dev/null || return 0
  fi
  rm -f "$mark.commit" "$mark.failed" "$mark.skip"
}

# daemon_uninstall NAME — only an installation made by daemon_install; what it replaced comes back from the backup
daemon_uninstall() {
  local n=${1:-} d target without units restored=0
  daemon_known "$n" || die "$(printf "$DMN_T_UNKNOWN" "$n" "$DAEMON_NAMES")"
  if ! daemon_ours "$n"; then
    if daemon_foreign "$n" >/dev/null; then printf "$DMN_T_UN_FOREIGN\n" "$n"; else printf "$DMN_T_UN_NONE\n" "$n"; fi
    return 0
  fi
  if daemon_foreign "$n" >/dev/null; then               # ours once, overwritten by another source since: theirs now
    printf "$DMN_T_UN_MIXED\n" "$n" "$DAEMON_REPO" "$n"
    return 0
  fi
  KOMPONENT=$n; . "$DAEMON_REPO/wspolne/kopia.sh"
  _dmn_systemctl disable --now "$n.service" || true
  # the flag of Steam's remote debugging goes when konzoleto created it and frapo (the other user of it) is not installed
  if [ "$n" = salto ] && [ -f "$ZGODA_FLAGA_NASZA" ] && [ ! -f "$HOME/.config/systemd/user/frapo.service" ]; then
    rm -f "$ZGODA_FLAGA" "$ZGODA_FLAGA_NASZA"
    printf "$DMN_T_UN_FLAG\n" "$ZGODA_FLAGA"
  fi
  # the other installer's list of files goes back to its place, next to the files restored below
  for d in "$STAN"/foreign-state/*; do
    [ -d "$d" ] || continue
    target=$(_dmn_state_root)/${d##*/}
    [ -e "$target" ] || mv "$d" "$target"
  done
  units=$n                                              # a take-over from before `units-before` was kept
  [ -f "$STAN/units-before" ] && units=$(cat "$STAN/units-before")
  zdejmij_wszystko
  _dmn_drop_marker "$n"
  _dmn_systemctl daemon-reload || true
  for d in "$n" "$(daemon_legacy_id "$n")"; do          # the previous installation came back from the backup
    [ -f "$HOME/.config/systemd/user/$d.service" ] || continue
    restored=1
    grep -qxF "$d" <<<"$units" || continue
    _dmn_systemctl enable "$d.service" || true
    _dmn_systemctl restart "$d.service" || true
  done
  if [ "$restored" = 1 ]; then
    printf "$DMN_T_UN_RESTORED\n" "$n"
  else
    if [ "$n" = salto ]; then                           # the remembered order of apps is the daemon's own data
      rm -f "$HOME/.local/state/salto/order.json"; rmdir "$HOME/.local/state/salto" 2>/dev/null || true
      without=$DMN_T_WITHOUT_SALTO
    else
      without=$DMN_T_WITHOUT_RADO
    fi
    printf "$DMN_T_UN_DONE\n" "$n" "$without"
  fi
}
