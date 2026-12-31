#!/usr/bin/env bash
# install.sh — na Decku, jako deck, bez sudo: menuo-deck (lokalna Konsole w tmux; po TASK-15 tylko schowek OSC 52).
#   bash install.sh
# Lokalna Konsole startuje w tmux sama (fish conf.d/menuo-deck.fish; `lok` robi to ręcznie). Menu pada (popupy A/B/Y)
# zdjęte — jest w herdr. Nowa karta/Konsole wczytuje zmiany sama; działająca sesja tmux „lokalnie” trzyma stare
# wiązania do zamknięcia (kill-server albo zamknięcie ostatniej karty).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
. "$HERE/../wspolne/migrate.sh"; migrate_run "$HERE/.."; HERE=$(cd "$HERE" && pwd -P)   # an installation under the former name
D="$HOME/.local/share/menuo-deck"
KOMPONENT=menuo-deck; . "$HERE/../wspolne/kopia.sh"   # ładuje też jezyk.sh
MI_T_GOTOWE='menuo-deck zainstalowany (tmux + schowek).'
MI_T_LISTY='Listy dawnego menu zostały w %s (nieużywane; można usunąć).'
MI_E_GOTOWE='menuo-deck installed (tmux + clipboard).'
MI_E_LISTY='The lists of the former menu stayed in %s (unused; you can delete them).'
jezyk_wybierz MI
# sprzątanie po wersji z menu (przed TASK-15): pliki i listy już niepotrzebne
if grep -qs 'menuo-deck' ~/.config/fish/functions/menuo.fish; then rm -f ~/.config/fish/functions/menuo.fish; fi   # not a user's own function
rm -f "$D/tabmenu.py" "$D/popup.sh"
rm -rf "$D/__pycache__"
wstaw 644 "$HERE/tmux.conf" "$HOME/.config/menuo-deck/tmux.conf"
wstaw 644 "$HERE/lok.fish" "$HOME/.config/fish/functions/lok.fish"
wstaw 644 "$HERE/menuo-deck.fish" "$HOME/.config/fish/conf.d/menuo-deck.fish"
wstaw 644 "$HERE/menuo-deck.bash" "$HOME/.config/menuo-deck/menuo-deck.bash"
. "$HERE/bashrc.sh"; bashrc_add      # bash is the login shell on a stock SteamOS
# tryb (TASK-13): pierwsze polecenie sesji tmux, gdy wybrano tryb; bez ~/.config/konzoleto/tryb conf.d go nie woła
wstaw 755 "$HERE/start.sh" "$HOME/.config/menuo-deck/start.sh"
wstaw 644 "$HERE/../wspolne/jezyk.sh" "$HOME/.config/menuo-deck/jezyk.sh"
echo "$MI_T_GOTOWE"
. "$HERE/../wspolne/tryb.sh"; tryb_refresh      # herdr on this Deck: the scripts and key bindings of this version
if [ -d "$D" ]; then printf "$MI_T_LISTY\n" "$D"; fi
