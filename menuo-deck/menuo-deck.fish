# menuo-deck (conf.d): lokalna Konsole startuje w tmux (set-clipboard on: OSC 52 z herdr trafia do schowka Decka).
# Wyłączenie jednorazowe: MENUO_NO_TMUX=1 (np. `env MENUO_NO_TMUX=1 fish`).
# Bez exec: po odłączeniu się od tmux (prefix d) albo gdy tmux padnie, zostajesz w zwykłej powłoce, a nie z zamkniętą kartą.
# Tryb (TASK-13, `bash install.sh tryb`): gdy jest plik ~/.config/konzoleto/tryb, nowa sesja tmux zaczyna się od start.sh
# (lokalnie = herdr na Decku, ssh = herdr na własnym hoście, brak = komunikat). Bez pliku — dokładnie jak dawniej.
if status is-interactive; and set -q KONSOLE_VERSION; and not set -q TMUX; and not set -q SSH_CONNECTION; and not set -q MENUO_NO_TMUX
    set -l _menuo_cfg ~/.config
    set -q XDG_CONFIG_HOME; and set _menuo_cfg $XDG_CONFIG_HOME
    if test -s $_menuo_cfg/konzoleto/tryb; and test -r ~/.config/menuo-deck/start.sh
        tmux -f ~/.config/menuo-deck/tmux.conf new-session -A -s lokalnie "bash $HOME/.config/menuo-deck/start.sh"
    else
        tmux -f ~/.config/menuo-deck/tmux.conf new-session -A -s lokalnie
    end
end
