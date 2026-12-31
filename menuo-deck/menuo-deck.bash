# menuo-deck (bash): the same as menuo-deck.fish for people whose login shell is bash, the default on SteamOS. A marked block in
# ~/.bashrc sources this file (menuo-deck/install.sh; taken away by uninstall.sh). A new Konsole tab starts in tmux, and tmux in
# what `install.sh tryb` chose (start.sh). Switched off once with MENUO_NO_TMUX=1. No exec: after leaving tmux the shell stays.
if [[ $- == *i* && -n ${KONSOLE_VERSION:-} && -z ${TMUX:-} && -z ${SSH_CONNECTION:-} && -z ${MENUO_NO_TMUX:-} ]] && command -v tmux >/dev/null 2>&1; then
  if [ -s "${XDG_CONFIG_HOME:-$HOME/.config}/konzoleto/tryb" ] && [ -r "$HOME/.config/menuo-deck/start.sh" ]; then
    tmux -f "$HOME/.config/menuo-deck/tmux.conf" new-session -A -s lokalnie "bash $HOME/.config/menuo-deck/start.sh"
  else
    tmux -f "$HOME/.config/menuo-deck/tmux.conf" new-session -A -s lokalnie
  fi
fi
