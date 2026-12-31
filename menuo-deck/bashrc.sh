# bashrc.sh — the marked block in ~/.bashrc that starts tmux in Konsole (menuo-deck.bash). To `source`: bashrc_add, bashrc_remove.
# The file is rewritten in place (cat >), so a ~/.bashrc that is a link into somebody's dotfiles stays a link.
_BRC=$HOME/.bashrc
_BRC_BEGIN='# >>> konzoleto: Konsole starts in tmux (menuo-deck); remove with: install.sh deck --uninstall'
_BRC_END='# <<< konzoleto'

bashrc_remove() {
  local tmp
  grep -qxF "$_BRC_BEGIN" "$_BRC" 2>/dev/null && grep -qxF "$_BRC_END" "$_BRC" || return 0
  tmp=$(mktemp) || return 1
  if awk -v b="$_BRC_BEGIN" -v e="$_BRC_END" '$0 == b { skip = 1; next } skip && $0 == e { skip = 0; next } !skip' "$_BRC" > "$tmp"; then
    if [ -s "$tmp" ] || [ -L "$_BRC" ]; then cat "$tmp" > "$_BRC"; else rm -f "$_BRC"; fi
  fi
  rm -f "$tmp"
}

# only when the login shell is bash; fish has its own conf.d file, other shells are left alone
bashrc_add() {
  local shell=${SHELL:-}
  [ -n "$shell" ] || shell=$(getent passwd "$(id -un)" 2>/dev/null | cut -d: -f7) || true
  [ "${shell##*/}" = bash ] || return 0
  if grep -qxF "$_BRC_BEGIN" "$_BRC" 2>/dev/null; then return 0; fi
  # a last line without its newline must not swallow the marker
  if [ -s "$_BRC" ] && [ -n "$(tail -c 1 "$_BRC")" ]; then echo >> "$_BRC"; fi
  printf '%s\n' "$_BRC_BEGIN" '[ ! -r "$HOME/.config/menuo-deck/menuo-deck.bash" ] || . "$HOME/.config/menuo-deck/menuo-deck.bash"' "$_BRC_END" >> "$_BRC"
}
