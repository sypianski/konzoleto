#!/usr/bin/env bash
# Cofnięcie menuo-deck:  bash uninstall.sh [--wszystko]   (bez sudo)
# Domyślnie zostają listy menu i statystyki (~/.local/share/menuo-deck/*.tsv); --wszystko usuwa też je.
# Otwarta sesja tmux „lokalnie” działa do zamknięcia; nowe okna Konsole startują już bez tmux.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
D="$HOME/.local/share/menuo-deck"
KOMPONENT=menuo-deck; . "$HERE/../wspolne/kopia.sh"   # ładuje też jezyk.sh
MU_T_WSZYSTKO='menuo-deck usunięty razem z listami.'
MU_T_REMOVED='menuo-deck usunięty.'
MU_T_ZOSTALY='menuo-deck usunięty. Listy zostały w %s (bash uninstall.sh --wszystko usuwa też je).'
MU_E_WSZYSTKO='menuo-deck removed together with the lists.'
MU_E_REMOVED='menuo-deck removed.'
MU_E_ZOSTALY='menuo-deck removed. The lists stayed in %s (bash uninstall.sh --wszystko removes them too).'
jezyk_wybierz MU
. "$HERE/bashrc.sh"; bashrc_remove
zdejmij_wszystko
if grep -qs 'menuo-deck' ~/.config/fish/functions/menuo.fish; then rm -f ~/.config/fish/functions/menuo.fish; fi   # not a user's own function
rm -f "$D/tabmenu.py" "$D/popup.sh"   # po wersji z menu (przed TASK-15)
rm -rf "$D/__pycache__"
rmdir ~/.config/menuo-deck 2>/dev/null || true
if [ "${1:-}" = --wszystko ]; then
  rm -rf "$D"
  echo "$MU_T_WSZYSTKO"
elif [ -d "$D" ]; then
  printf "$MU_T_ZOSTALY\n" "$D"
else
  echo "$MU_T_REMOVED"
fi
