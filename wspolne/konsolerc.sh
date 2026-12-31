# konsolerc.sh — the keys konzoleto sets in the user's konsolerc: their previous values are kept and come back. To `source`
# after kopia.sh with KOMPONENT=konsole-deck (it uses $STAN).
#
#   konsolerc_save       (konsole-deck/install.sh, before it writes) notes every value that is not one of ours, on updates
#                        too: the user may have changed a setting since, and the installer is about to replace it again
#   konsolerc_saved      prints the notes; uninstall.sh reads them before zdejmij_wszystko deletes $STAN
#   konsolerc_restore NOTES   puts them back; a key without a note is deleted. A key whose value is not ours now is left alone:
#                        the user changed it after the installation (or the installation never got that far)
#
# File: $STAN/konsolerc-before, lines GROUP <tab> KEY <tab> VALUE.

_krc_keys() {      # GROUP:KEY:our values
  cat <<'KEYS'
Desktop Entry:DefaultProfile:Deck.profile|DeckLight.profile
KonsoleWindow:ShowMenuBarByDefault:false
KonsoleWindow:RememberWindowSize:false
TabBar:TabBarVisibility:AlwaysHideTabBar
MainWindow:MenuBar:Disabled
MainWindow:StatusBar:Disabled
KEYS
}
_krc_read() { kreadconfig6 --file konsolerc --group "$1" --key "$2" 2>/dev/null </dev/null || true; }
_krc_ours() { [ -n "$1" ] && case "|$2|" in *"|$1|"*) return 0 ;; esac; return 1; }

konsolerc_save() {
  local group key ours value file=$STAN/konsolerc-before
  mkdir -p "$STAN"
  while IFS=: read -r group key ours; do
    value=$(_krc_read "$group" "$key")
    if [ -z "$value" ] || _krc_ours "$value" "$ours"; then continue; fi
    { [ ! -f "$file" ] || grep -vF "$group"$'\t'"$key"$'\t' "$file" || true; printf '%s\t%s\t%s\n' "$group" "$key" "$value"; } > "$file.new"
    mv -f "$file.new" "$file"
  done < <(_krc_keys)
}

konsolerc_saved() { cat "$STAN/konsolerc-before" 2>/dev/null || true; }

konsolerc_restore() {
  local group key ours before
  while IFS=: read -r group key ours; do
    _krc_ours "$(_krc_read "$group" "$key")" "$ours" || continue
    before=$(grep -F "$group"$'\t'"$key"$'\t' <<<"$1" | head -1 | cut -f3-) || before=""
    if [ -n "$before" ]; then kwriteconfig6 --file konsolerc --group "$group" --key "$key" "$before" </dev/null || true
    else kwriteconfig6 --file konsolerc --group "$group" --key "$key" --delete </dev/null || true; fi
  done < <(_krc_keys)
}
