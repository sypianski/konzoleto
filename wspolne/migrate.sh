# migrate.sh — the one-time move from the former technical name (konsoleto, until 0.8.x) to konzoleto. To `source`:
#
#   . "$REPO/wspolne/migrate.sh"; migrate_run "$REPO"     before anything reads or writes our files
#
# Every way of installing calls it first (install.sh, the Butiko recipe, herdr/install.sh, the component installers), so
# an update needs no manual step. Without traces of the old name it does nothing and prints nothing; it can run any
# number of times. `status`, `doctor` and --dry-run never call it.
#
# What moves:
#   ~/.config/konsoleto, ~/.local/share/konsoleto, ~/.local/state/konsoleto, ~/.local/share/fonts/konsoleto
#       → the same place under the new name. When both exist, files missing under the new name are moved over and the
#       newer directory wins on the rest (the other version stays in the backup).
#   ~/src/konsoleto (the clone), only when this very clone is the one running and ~/src/konzoleto does not exist
#   the lists of installed files in ~/.local/state/steamdeck/*/ (wspolne/kopia.sh): the same paths, new name
#   the service konsoleto-uklad and the menu item: replaced by the ones under the new name at once (_mig_units_new): the
#       installer that runs may be one of another component, which knows nothing about them
#   the marked blocks in the herdr config and in ~/.ssh/config (wspolne/migrate_blocks.py; copy: *.bak-konzoleto)
#
# In the place of each moved directory (except the fonts) stays a symbolic link with the old name: components that have
# not been updated yet (each is a separate item in Butiko), an older version restored from Butiko and Butiko itself still
# look there. migrate_remove_links takes the links away on uninstalling.
# Backup of the settings and of the lists from before the move: ~/.local/state/konzoleto/before-rename/ (made once).
# Environment variables: wspolne/jezyk.sh accepts KONSOLETO_* for KONZOLETO_*.

. "$(dirname "${BASH_SOURCE[0]}")/jezyk.sh"

_MIG_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
MIG_T_START='Nazwa techniczna zmienia się z „konsoleto” na „konzoleto”; przenoszę ustawienia (kopia: %s)'
MIG_T_MOVED='  %s → %s'
MIG_T_BLOCK='  blok konzoleto w %s ma nową nazwę (kopia: %s.bak-konzoleto)'
MIG_T_BLOCK_ERROR='  UWAGA: nie udało się zmienić bloku w %s; plik został bez zmian'
MIG_T_SKIPPED='  UWAGA: nie udało się przenieść %s; zostaje na miejscu'
MIG_E_START='The technical name changes from "konsoleto" to "konzoleto"; moving the settings (backup: %s)'
MIG_E_MOVED='  %s → %s'
MIG_E_BLOCK='  the konzoleto block in %s has its new name (backup: %s.bak-konzoleto)'
MIG_E_BLOCK_ERROR='  WARNING: could not change the block in %s; the file is unchanged'
MIG_E_SKIPPED='  WARNING: could not move %s; it stays where it is'
jezyk_wybierz MIG

_mig_config() { printf '%s' "${XDG_CONFIG_HOME:-$HOME/.config}"; }
_mig_data()   { printf '%s' "${XDG_DATA_HOME:-$HOME/.local/share}"; }
_mig_state()  { printf '%s' "${XDG_STATE_HOME:-$HOME/.local/state}"; }
_mig_tilde()  { case $1 in "$HOME"/*) printf '~/%s' "${1#"$HOME"/}" ;; *) printf '%s' "$1" ;; esac; }
_mig_real_dir() { [ -d "$1" ] && [ ! -L "$1" ]; }

# the directories that keep a link under the old name
_mig_linked() { printf '%s\n' "$(_mig_config)/konsoleto" "$(_mig_data)/konsoleto" "$(_mig_state)/konsoleto"; }
_mig_fonts()  { printf '%s' "$HOME/.local/share/fonts/konsoleto"; }
_mig_units()  { printf '%s\n' "$HOME/.config/systemd/user/konsoleto-uklad.service" "$HOME/.local/share/applications/konsoleto-uninstall.desktop"; }
# _mig_units_new REPO ENABLED ACTIVE MENU — what the removed unit and menu item did goes on under the new name (1 = there was one)
_mig_units_new() {
  local repo=$1 unit=$HOME/.config/systemd/user/konzoleto-uklad.service pending=$(_mig_state)/steamdeck/uninstall-pending had=0
  if [ -f "$(_mig_state)/steamdeck/konsole-deck/pliki" ] && [ "$2" != none ]; then
    ( KOMPONENT=konsole-deck; . "$repo/wspolne/kopia.sh"; wstaw 644 "$repo/konsole-deck/steam-input/konzoleto-uklad.service" "$unit" )
    _mig_systemctl daemon-reload || true
    [ "$2" != 1 ] || _mig_systemctl enable konzoleto-uklad.service || true
    [ "$3" != 1 ] || _mig_systemctl start --no-block konzoleto-uklad.service || true
  fi
  if [ "$4" = 1 ]; then
    [ ! -f "$pending" ] || had=1
    ( . "$repo/wspolne/uninstall_entry.sh"; uninstall_entry_install "$(cd "$repo" && pwd -P)" )
    [ "$had" = 0 ] || touch "$pending"        # Steam's files are still to be cleaned up
  fi
}
_mig_systemctl() { XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}" systemctl --user "$@" >/dev/null 2>&1; }
_mig_new()    { printf '%s/konzoleto%s' "${1%/*}" "${1##*/konsoleto}"; }     # …/konsoleto[suffix] → …/konzoleto[suffix]

_mig_lists_old() { grep -lE '/konsoleto(/|-uklad\.service$|-uninstall\.desktop$)' "$(_mig_state)"/steamdeck/*/pliki "$(_mig_state)"/steamdeck/*/installed.sha256 2>/dev/null; }
_mig_ssh_old()   { grep -qs '^# >>> konsoleto' "$HOME/.ssh/config"; }
_mig_herdr_cfg() { printf '%s' "${HERDR_CONFIG:-$HOME/.config/herdr/config.toml}"; }

# a directory the user keeps elsewhere (the old name is their own link): the new name gets a link to the same place
_mig_own_link() { [ -L "$1" ] && [ -d "$1" ] && [ "$(readlink "$1")" != konzoleto ] && [ ! -e "$(_mig_new "$1")" ] && [ ! -L "$(_mig_new "$1")" ]; }

migrate_needed() {
  local d
  while IFS= read -r d; do if _mig_real_dir "$d" || _mig_own_link "$d"; then return 0; fi; done < <(_mig_linked; _mig_fonts)
  while IFS= read -r d; do if [ -e "$d" ] || [ -L "$d" ]; then return 0; fi; done < <(_mig_units)
  if _mig_real_dir "$HOME/src/konsoleto" && [ "$(readlink -f "$HOME/src/konsoleto")" = "$(readlink -f "$1")" ] \
     && [ ! -e "$HOME/src/konzoleto" ] && [ ! -L "$HOME/src/konzoleto" ]; then return 0; fi
  [ -n "$(_mig_lists_old)" ] || _mig_ssh_old || grep -qs '^# >>> konsoleto' "$(_mig_herdr_cfg)"
}

# _mig_move OLD NEW — status 0 when nothing is left under OLD
_mig_move() {
  local old=$1 new=$2 f rel
  mkdir -p "$(dirname "$new")" || return 1
  if [ ! -e "$new" ] && [ ! -L "$new" ]; then mv "$old" "$new"; return; fi
  [ -d "$new" ] || return 1
  while IFS= read -r -d '' f; do
    rel=${f#"$old"/}
    [ -e "$new/$rel" ] || [ -L "$new/$rel" ] || { mkdir -p "$(dirname "$new/$rel")" && mv "$f" "$new/$rel"; } || return 1
  done < <(find "$old" \( -type f -o -type l \) -print0)
  rm -rf -- "$old"                       # what is left are older versions of files the new directory has; the backup has them
}

_mig_backup() {
  local to=$1 d f
  [ ! -e "$to" ] || return 0
  mkdir -p "$to.tmp/steamdeck" && chmod 700 "$to.tmp" || return 1
  while IFS= read -r d; do
    _mig_real_dir "$d" || continue
    case $d in "$(_mig_config)"/*) cp -a "$d" "$to.tmp/config" ;; "$(_mig_data)"/*) cp -a "$d" "$to.tmp/data" ;; *) cp -a "$d" "$to.tmp/state" ;; esac || return 1
  done < <(_mig_linked)
  while IFS= read -r f; do
    d=$to.tmp/steamdeck/$(basename "$(dirname "$f")"); mkdir -p "$d" && cp -a "$f" "$d/" || return 1
  done < <(_mig_lists_old)
  mv "$to.tmp" "$to"
}

# the lists of installed files: new paths, without the unit and the menu item (their new versions are installed anew)
_mig_lists() {
  local f esc_c esc_d d
  while IFS= read -r f; do
    sed -E -e '/\/konsoleto-(uklad\.service|uninstall\.desktop)$/d' \
           -e 's#/(\.config|\.local/share|\.local/share/fonts|\.local/state)/konsoleto/#/\1/konzoleto/#' "$f" > "$f.new" \
      && awk '!seen[$0]++' "$f.new" > "$f.new2" && cat "$f.new2" > "$f"
    rm -f "$f.new" "$f.new2"
    # with their own XDG directories the paths have other parents
    for d in "$(_mig_config)" "$(_mig_data)"; do
      esc_c=$(printf '%s' "$d" | sed 's/[][\\.*^$#]/\\&/g'); esc_d=$(printf '%s' "$d" | sed 's/[\\&#]/\\&/g')
      sed "s#$esc_c/konsoleto/#$esc_d/konzoleto/#" "$f" > "$f.new" && cat "$f.new" > "$f"; rm -f "$f.new"
    done
  done < <(_mig_lists_old)
  # what our files had replaced, kept by kopia.sh under the full path of the file
  while IFS= read -r -d '' d; do _mig_move "$d" "$(_mig_new "$d")" || true; done \
    < <(find "$(_mig_state)"/steamdeck/*/kopia -depth -type d -name konsoleto -print0 2>/dev/null)
}

_mig_block() {      # KIND CONFIG
  local rc=0
  grep -qs '^# >>> konsoleto' "$2" || return 0
  python3 -B "$_MIG_DIR/migrate_blocks.py" "$1" "$2" || rc=$?
  case $rc in
    0) printf "$MIG_T_BLOCK\n" "$(_mig_tilde "$2")" "$(_mig_tilde "$2")" ;;
    3) ;;
    *) printf "$MIG_T_BLOCK_ERROR\n" "$(_mig_tilde "$2")" >&2; return 1 ;;
  esac
}

# _mig_ssh_scope — a block written before 0.9.2 does not end the scope of its Host (wspolne/blok_ssh.py); quiet, never fatal
_mig_ssh_scope() {
  grep -qs '^# >>> konzoleto' "$HOME/.ssh/config" || return 0
  python3 -B "$(dirname "${BASH_SOURCE[0]}")/blok_ssh.py" scope "$HOME/.ssh/config" >/dev/null || true
}

# migrate_run REPO — see the header. A part that fails is reported and left as it was, and the installation goes on, except
# when there is no backup or the settings could not be moved: status 1, so that the installer stops instead of going on
# as if the user had no settings (and no recorded refusals: consents).
migrate_run() {
  local repo=$1 d new backup host rc=0 enabled=none active=0 menu=0
  migrate_needed "$repo" || { _mig_ssh_scope; return 0; }
  backup=$(_mig_state)/konzoleto/before-rename
  printf "$MIG_T_START\n" "$(_mig_tilde "$backup")"
  _mig_backup "$backup" || { printf "$MIG_T_SKIPPED\n" "$(_mig_tilde "$(_mig_config)/konsoleto")" >&2; return 1; }

  # the old unit first: its copy of the scripts must not restart Steam in the middle of the move
  d=$HOME/.config/systemd/user/konsoleto-uklad.service
  if [ -e "$d" ] || [ -L "$d" ]; then
    enabled=0
    if _mig_systemctl is-enabled konsoleto-uklad.service; then enabled=1; fi
    if _mig_systemctl is-active konsoleto-uklad.service; then active=1; fi
    _mig_systemctl disable --now konsoleto-uklad.service || true
  fi
  if [ -e "$HOME/.local/share/applications/konsoleto-uninstall.desktop" ]; then menu=1; fi
  while IFS= read -r d; do rm -f "$d"; done < <(_mig_units)
  _mig_lists

  while IFS= read -r d; do
    new=$(_mig_new "$d")
    if _mig_own_link "$d"; then
      if ln -s "$(readlink -f "$d")" "$new"; then printf "$MIG_T_MOVED\n" "$(_mig_tilde "$d")" "$(_mig_tilde "$new")"
      else printf "$MIG_T_SKIPPED\n" "$(_mig_tilde "$d")" >&2; [ "$d" != "$(_mig_config)/konsoleto" ] || rc=1; fi
      continue
    fi
    _mig_real_dir "$d" || continue
    if _mig_move "$d" "$new"; then
      printf "$MIG_T_MOVED\n" "$(_mig_tilde "$d")" "$(_mig_tilde "$new")"
      [ "$d" = "$(_mig_fonts)" ] || ln -s konzoleto "$d" || true
    else
      printf "$MIG_T_SKIPPED\n" "$(_mig_tilde "$d")" >&2
      [ "$d" != "$(_mig_config)/konsoleto" ] || rc=1
    fi
  done < <(_mig_linked; _mig_fonts)
  [ "$rc" = 0 ] || return "$rc"
  if command -v fc-cache >/dev/null 2>&1 && [ -d "$(_mig_new "$(_mig_fonts)")" ]; then fc-cache -f >/dev/null 2>&1 || true; fi

  _mig_block herdr "$(_mig_herdr_cfg)" || true
  if _mig_block ssh "$HOME/.ssh/config"; then
    host=$(_mig_config)/konzoleto/host
    if [ -f "$host" ] && [ "$(tr -d '[:space:]' < "$host")" = konsoleto-host ] && grep -qsE '^Host konzoleto-host' "$HOME/.ssh/config"; then
      echo konzoleto-host > "$host"
    fi
  fi
  _mig_ssh_scope

  # the clone last: this script runs from it, and an open file or the current directory survive a rename
  d=$HOME/src/konsoleto; new=$HOME/src/konzoleto
  if _mig_real_dir "$d" && [ "$(readlink -f "$d")" = "$(readlink -f "$repo")" ] && [ ! -e "$new" ] && [ ! -L "$new" ]; then
    if mv "$d" "$new" && ln -s konzoleto "$d"; then repo=$new; printf "$MIG_T_MOVED\n" "$(_mig_tilde "$d")" "$(_mig_tilde "$new")"
    else printf "$MIG_T_SKIPPED\n" "$(_mig_tilde "$d")" >&2; fi
  fi
  _mig_units_new "$repo" "$enabled" "$active" "$menu" || true
}

# migrate_remove_links — on uninstalling: the links left under the old name (only links, and only ours)
migrate_remove_links() {
  local d
  while IFS= read -r d; do
    if [ -L "$d" ] && [ "$(readlink "$d")" = konzoleto ]; then rm -f "$d"; fi
  done < <(_mig_linked)
}

# for the uninstaller, after the user agreed to delete their settings / the clone
migrate_forget_backup() { rm -rf -- "$(_mig_state)/konzoleto/before-rename"; }
migrate_forget_clone() { if [ -L "$HOME/src/konsoleto" ] && [ ! -e "$HOME/src/konsoleto" ]; then rm -f "$HOME/src/konsoleto"; fi; }
