# uninstall_entry.sh — the "Uninstall konzoleto" item in the application menu of Desktop Mode, and the marker of an
# unfinished removal. To `source`; the uninstaller itself is wspolne/uninstaller.sh.
#
#   uninstall_entry_install REPO    (konsole-deck/install.sh) puts the item in the menu, pointing at that clone
#   uninstall_entry_remove          (konsole-deck/uninstall.sh) takes it away, once nothing is left to finish
#   uninstall_pending               status 0 = everything but Steam's files has been removed already
#
# The item has a component of its own in wspolne/kopia.sh ("uninstaller"), because it outlives the other files: when
# Steam was running, its files are still to be cleaned up, and the item is the way to finish that.

_UNE_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
UNINSTALL_ENTRY="$HOME/.local/share/applications/konzoleto-uninstall.desktop"
UNINSTALL_PENDING="${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/uninstall-pending"

uninstall_pending() { [ -f "$UNINSTALL_PENDING" ]; }

# A path as a quoted argument of the Exec key: the quoting rules of the Desktop Entry Specification (", `, $ and \ get a
# backslash, and the backslashes are doubled once more because Exec is a string value; % is doubled).
_une_quote() { printf '%s' "$1" | sed -e 's/\\/\\\\\\\\/g' -e 's/["`$]/\\\\&/g' -e 's/%/%%/g'; }

uninstall_entry_install() {
  local script=$1/wspolne/uninstaller.sh tmp
  rm -f "$UNINSTALL_PENDING"          # installed again: there is nothing left over to finish
  tmp=$(mktemp) || return 1
  # TryExec hides the item when the clone has been deleted by hand
  cat > "$tmp" <<ENTRY
[Desktop Entry]
Type=Application
Name=Uninstall konzoleto
Name[pl]=Odinstaluj konzoleto
Comment=Shows what will be removed and asks first
Comment[pl]=Pokazuje, co zniknie, i najpierw pyta
Exec=bash "$(_une_quote "$script")" --menu
TryExec=${script//\\/\\\\}
Icon=edit-delete
Terminal=false
Categories=System;
ENTRY
  ( KOMPONENT=uninstaller; . "$_UNE_DIR/kopia.sh"; wstaw 644 "$tmp" "$UNINSTALL_ENTRY" ) || { rm -f "$tmp"; return 1; }
  rm -f "$tmp"
}

uninstall_entry_remove() {
  rm -f "$UNINSTALL_PENDING"
  ( KOMPONENT=uninstaller; . "$_UNE_DIR/kopia.sh"; zdejmij_wszystko )
}
