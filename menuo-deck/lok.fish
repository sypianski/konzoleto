function lok --description "Lokalny tmux (menuo-deck): schowek OSC 52, bez herdr"
    tmux -f ~/.config/menuo-deck/tmux.conf new-session -A -s lokalnie $argv
end
