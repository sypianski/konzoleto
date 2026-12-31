# kopia.sh — instalacja plików z kopią zapasową tego, co nadpisują (kontrakt komponentu, TASK-4). Do `source`.
#   install.sh:    KOMPONENT=rado-deck; . "$HERE/../wspolne/kopia.sh"; wstaw 755 rado.py ~/.local/bin/rado.py
#   uninstall.sh:  KOMPONENT=rado-deck; . "$HERE/../wspolne/kopia.sh"; zdejmij_wszystko
# Stan w ~/.local/state/steamdeck/$KOMPONENT/: `pliki` (co wstawiliśmy) i `kopia/<ścieżka>` (co tam leżało przed nami).
# KOPIA_PRZEJMIJ=1 — migracja instalacji sprzed kopia.sh: istniejące pliki uznajemy za nasze (bez kopii).

. "$(dirname "${BASH_SOURCE[0]}")/jezyk.sh"

# --- teksty (PL w KOP_T_*, EN w KOP_E_*; wybór języka: jezyk.sh) -------------------------------------------------------
KOP_T_KOPIA='  kopia: %s'
KOP_T_PRZYWROCONO='  przywrócono: %s'
KOP_E_KOPIA='  backup: %s'
KOP_E_PRZYWROCONO='  restored: %s'
jezyk_wybierz KOP

STAN="${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/${KOMPONENT:?ustaw KOMPONENT przed kopia.sh}"

_nasz() { grep -qxF "$1" "$STAN/pliki" 2>/dev/null; }

# wstaw TRYB ŹRÓDŁO CEL — jak install -Dm; cudzy plik w miejscu CEL najpierw trafia do kopii
wstaw() {
  local tryb=$1 src=$2 dst
  dst=$(realpath -ms "$3")
  mkdir -p "$STAN"
  if { [ -e "$dst" ] || [ -L "$dst" ]; } && ! _nasz "$dst" && [ "${KOPIA_PRZEJMIJ:-}" != 1 ] \
     && [ ! -e "$STAN/kopia$dst" ] && ! cmp -s "$src" "$dst"; then
    mkdir -p "$(dirname "$STAN/kopia$dst")"
    cp -a "$dst" "$STAN/kopia$dst"
    printf "$KOP_T_KOPIA\n" "$dst"
  fi
  _nasz "$dst" || echo "$dst" >> "$STAN/pliki"       # recorded first: an interrupted run must not leave a file nobody owns
  install -Dm"$tryb" "$src" "$dst"
}

# zdejmij_wszystko — removes the installed files (last one first) and brings the backups back. Without the state there is no
# telling whose the files are (a second uninstall, an installation that never happened), so nothing is touched.
zdejmij_wszystko() {
  local dst
  [ -f "$STAN/pliki" ] || return 0
  while IFS= read -r dst; do
    rm -f "$dst"
    if [ -e "$STAN/kopia$dst" ] || [ -L "$STAN/kopia$dst" ]; then
      mkdir -p "$(dirname "$dst")"
      cp -a "$STAN/kopia$dst" "$dst"
      printf "$KOP_T_PRZYWROCONO\n" "$dst"
    fi
  done < <(tac "$STAN/pliki")
  rm -rf "$STAN"
}
