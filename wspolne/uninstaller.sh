#!/usr/bin/env bash
# uninstaller.sh — "Uninstall konzoleto" from the application menu of Desktop Mode: says what goes and what stays, asks,
# and removes everything in one run. The removal itself is `install.sh deck --uninstall`; here are only the questions and
# the two things that command never does by itself: closing Steam and deleting the clone.
#
#   bash wspolne/uninstaller.sh           questions in the terminal
#   bash wspolne/uninstaller.sh --menu    questions in windows (kdialog), answered with a click or a tap: the item in the
#                                         menu runs this. Without kdialog it opens Konsole and asks there
#
# Every question defaults to "no", and closing a window means "no". All of them come before the first change, because
# with Steam closed the Deck has neither its on-screen keyboard nor the usual pad controls.
# Without a terminal and without windows nothing is asked and nothing changes; scripts use `install.sh deck --uninstall`.
#
# Steam is closed only after an explicit yes, only in Desktop Mode (in Game Mode it is the session itself), and it is never
# killed. When it keeps running, its files stay, and so do the clone and the menu item, which are needed to finish.
# KONZOLETO_STEAM_CZEKAJ — how many seconds to wait for Steam to exit (default 90).
set -euo pipefail

REPO=$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)
. "$REPO/wspolne/jezyk.sh"
. "$REPO/wspolne/zgoda.sh"             # ZGODA_STEAM
. "$REPO/wspolne/czcionka.sh"          # czc_nasza_jest, CZC_FONT
. "$REPO/wspolne/tryb.sh"              # tryb_stan
. "$REPO/wspolne/daemon.sh"            # daemon_source
. "$REPO/wspolne/companions.sh"        # companion_state
. "$REPO/wspolne/uninstall_entry.sh"   # uninstall_pending, UNINSTALL_ENTRY
. "$REPO/wspolne/migrate.sh"           # migrate_forget_*: what the change of the technical name left behind

# --- teksty (PL w UNI_T_*, EN w UNI_E_*; wybór języka: jezyk.sh) --------------------------------------------------------
UNI_T_TITLE='Odinstalowanie konzoleto'
UNI_T_NOTHING='konzoleto nie jest zainstalowane na tym urządzeniu. Nic nie zmieniono.'
UNI_T_NO_TERMINAL='Bez terminala nie mogę zapytać, więc niczego nie zmieniam. Odinstalowanie bez pytań: bash %s/install.sh deck --uninstall'
UNI_T_GOES='Zniknie:'
UNI_T_STAYS='Zostanie:'
UNI_T_G_KONSOLE='wygląd Konsole z konzoleto (pełny ekran, kolory, ukryte paski); wrócą Twoje wcześniejsze pliki'
UNI_T_G_TMUX='tmux ze schowkiem'
UNI_T_G_DAEMONS='demony pada: %s'
UNI_T_G_HERDR='herdr pobrany przez konzoleto'
UNI_T_G_FONT='czcionka %s'
UNI_T_G_DIKTILO='Diktilo zainstalowane przez konzoleto (jego ustawienia, historia i model mowy zostaną)'
UNI_T_G_STEAM='w Steamie: układ pada, skrót „konzoleto” z grafikami i zmiany w plikach Steama'
UNI_T_G_STEAM_ONLY='układ pada, skrót „konzoleto” i zmiany w plikach Steama (reszta konzoleto jest już usunięta)'
UNI_T_S_KONSOLE='sama Konsole (jest częścią systemu)'
UNI_T_S_OWN='Twoje ustawienia i listy w ~/.config/konzoleto (zapytam osobno)'
UNI_T_S_CLONE='folder %s (zapytam osobno)'
UNI_T_S_CLONE_KEPT='folder %s (%s)'
UNI_T_S_DAEMON='demon %s zainstalowany z innego źródła'
UNI_T_S_DIKTILO='Diktilo zainstalowane z innego źródła'
UNI_T_S_BUTIKO='Butiko: może obsługiwać inne aplikacje (zapytam osobno)'
UNI_T_S_BUTIKO_OTHER='Butiko zainstalowane z innego źródła'
UNI_T_Q_BUTIKO='Usunąć też sklep Butiko? Aplikacje, które z niego zainstalowano, zostaną, ale bez aktualizacji przyciskiem.'
UNI_T_Q_BUTIKO_YES='Tak, usuń Butiko'
UNI_T_Q_BUTIKO_NO='Nie, zostaw Butiko'
UNI_T_BUTIKO_LEFT='Butiko nie dało się usunąć (kod %s).'
UNI_T_S_SSH='wpis konzoleto-host w ~/.ssh/config'
UNI_T_Q_MAIN='Odinstalować konzoleto?'
UNI_T_Q_MAIN_YES='Tak, odinstaluj'
UNI_T_Q_MAIN_NO='Nie, niczego nie zmieniaj'
UNI_T_Q_STEAM='Steam działa. Jego pliki (układ pada, skrót i łatki) można wyczyścić tylko wtedy, gdy jest zamknięty. Zamknąć teraz Steama? Zamknie to także uruchomione z niego gry, a niezapisany postęp przepadnie.'
UNI_T_Q_STEAM_YES='Tak, zamknij Steama'
UNI_T_Q_STEAM_NO='Nie, zostaw Steama i jego pliki na później'
UNI_T_Q_OWN='Usunąć też Twoje ustawienia i listy? Folder %s zawiera: %s. Tego nie da się cofnąć.'
UNI_T_Q_OWN_YES='Tak, usuń je'
UNI_T_Q_OWN_NO='Nie, zostaw je'
UNI_T_Q_CLONE='Usunąć też pobrany folder konzoleto (%s)? Nie ma w nim Twoich zmian.'
UNI_T_Q_CLONE_YES='Tak, usuń folder'
UNI_T_Q_CLONE_NO='Nie, zostaw folder'
UNI_T_CANCELLED='Nic nie zmieniono.'
UNI_T_CLOSING='Zamykam Steama (do %s s)…'
UNI_T_WORKING='Odinstalowuję konzoleto…'
UNI_T_DONE='konzoleto jest odinstalowane. Zamknij wszystkie okna Konsole, żeby wróciła do zwykłego wyglądu.'
UNI_T_STEAM_LEFT='konzoleto jest odinstalowane oprócz plików Steama: układu pada, skrótu i łatek.'
UNI_T_STEAM_HUNG='Steam nie zamknął się w ciągu %s s.'
UNI_T_FINISH_MENU='Dokończenie: zamknij Steama w trybie pulpitu (Steam → Wyjdź) i jeszcze raz wybierz „Odinstaluj konzoleto” w menu aplikacji.'
UNI_T_FINISH_COMMAND='Dokończenie: zamknij Steama w trybie pulpitu (Steam → Wyjdź) i uruchom: bash %s/wspolne/uninstaller.sh'
UNI_T_FAILED='Odinstalowanie przerwane błędem (kod %s). Możesz uruchomić je jeszcze raz.'
UNI_T_LOG='Zapis przebiegu: %s'
UNI_T_START_STEAM='Steam jest zamknięty; uruchomisz go ikoną na pulpicie.'
UNI_T_OWN_GONE='Twoje ustawienia i listy usunięte.'
UNI_T_CLONE_GONE='Folder %s usunięty.'
UNI_T_CLONE_KEPT='Folder %s został: %s.'
UNI_T_C_PLACE='nie jest to folder założony przez instalator'
UNI_T_C_NOT_CLONE='nie jest to klon repo konzoleto'
UNI_T_C_CHANGES='są w nim Twoje zmiany albo pliki'
UNI_T_C_COMMITS='są w nim commity, których nie ma na serwerze'
UNI_T_C_NEEDED='jest potrzebny do dokończenia'
UNI_T_C_ERROR='nie udało się go usunąć'
UNI_T_ENTER='Enter zamyka okno. '
UNI_T_YN=' [y/N] '
UNI_E_TITLE='Uninstall konzoleto'
UNI_E_NOTHING='konzoleto is not installed on this device. Nothing has been changed.'
UNI_E_NO_TERMINAL='Without a terminal I cannot ask, so I am changing nothing. To uninstall without questions: bash %s/install.sh deck --uninstall'
UNI_E_GOES='Will be removed:'
UNI_E_STAYS='Will stay:'
UNI_E_G_KONSOLE='the konzoleto look of Konsole (full screen, colours, hidden bars); your earlier files come back'
UNI_E_G_TMUX='tmux with the clipboard'
UNI_E_G_DAEMONS='pad daemons: %s'
UNI_E_G_HERDR='the herdr that konzoleto downloaded'
UNI_E_G_FONT='the font %s'
UNI_E_G_DIKTILO='Diktilo installed by konzoleto (its settings, history and speech model stay)'
UNI_E_G_STEAM='in Steam: the pad layout, the "konzoleto" shortcut with its artwork and the changes to Steam files'
UNI_E_G_STEAM_ONLY='the pad layout, the "konzoleto" shortcut and the changes to Steam files (the rest of konzoleto is already gone)'
UNI_E_S_KONSOLE='Konsole itself (it is part of the system)'
UNI_E_S_OWN='your settings and lists in ~/.config/konzoleto (I will ask separately)'
UNI_E_S_CLONE='the folder %s (I will ask separately)'
UNI_E_S_CLONE_KEPT='the folder %s (%s)'
UNI_E_S_DAEMON='the %s daemon installed from another source'
UNI_E_S_DIKTILO='Diktilo installed from another source'
UNI_E_S_BUTIKO='Butiko: it may look after other apps (I will ask separately)'
UNI_E_S_BUTIKO_OTHER='Butiko installed from another source'
UNI_E_Q_BUTIKO='Remove the Butiko store too? The apps installed from it stay, but without updates with a button.'
UNI_E_Q_BUTIKO_YES='Yes, remove Butiko'
UNI_E_Q_BUTIKO_NO='No, keep Butiko'
UNI_E_BUTIKO_LEFT='Butiko could not be removed (code %s).'
UNI_E_S_SSH='the konzoleto-host entry in ~/.ssh/config'
UNI_E_Q_MAIN='Uninstall konzoleto?'
UNI_E_Q_MAIN_YES='Yes, uninstall'
UNI_E_Q_MAIN_NO='No, change nothing'
UNI_E_Q_STEAM='Steam is running. Its files (the pad layout, the shortcut and the patches) can only be cleaned up while it is closed. Close Steam now? This also closes the games started from it, and unsaved progress is lost.'
UNI_E_Q_STEAM_YES='Yes, close Steam'
UNI_E_Q_STEAM_NO='No, leave Steam and its files for later'
UNI_E_Q_OWN='Delete your settings and lists too? The folder %s contains: %s. This cannot be undone.'
UNI_E_Q_OWN_YES='Yes, delete them'
UNI_E_Q_OWN_NO='No, keep them'
UNI_E_Q_CLONE='Delete the downloaded konzoleto folder too (%s)? It has no changes of yours.'
UNI_E_Q_CLONE_YES='Yes, delete the folder'
UNI_E_Q_CLONE_NO='No, keep the folder'
UNI_E_CANCELLED='Nothing has been changed.'
UNI_E_CLOSING='Closing Steam (up to %s s)…'
UNI_E_WORKING='Uninstalling konzoleto…'
UNI_E_DONE='konzoleto is uninstalled. Close all Konsole windows to get its usual look back.'
UNI_E_STEAM_LEFT='konzoleto is uninstalled except for its files in Steam: the pad layout, the shortcut and the patches.'
UNI_E_STEAM_HUNG='Steam did not close within %s s.'
UNI_E_FINISH_MENU='To finish: close Steam in Desktop Mode (Steam → Exit) and choose "Uninstall konzoleto" in the application menu again.'
UNI_E_FINISH_COMMAND='To finish: close Steam in Desktop Mode (Steam → Exit) and run: bash %s/wspolne/uninstaller.sh'
UNI_E_FAILED='Uninstalling stopped with an error (code %s). You can run it again.'
UNI_E_LOG='Log: %s'
UNI_E_START_STEAM='Steam is closed; start it with its icon on the desktop.'
UNI_E_OWN_GONE='Your settings and lists have been deleted.'
UNI_E_CLONE_GONE='The folder %s has been deleted.'
UNI_E_CLONE_KEPT='The folder %s stayed: %s.'
UNI_E_C_PLACE='it is not the folder the installer creates'
UNI_E_C_NOT_CLONE='it is not a clone of the konzoleto repo'
UNI_E_C_CHANGES='it has changes or files of yours'
UNI_E_C_COMMITS='it has commits that are not on the server'
UNI_E_C_NEEDED='it is needed to finish'
UNI_E_C_ERROR='it could not be deleted'
UNI_E_ENTER='Press Enter to close. '
UNI_E_YN=' [y/N] '
jezyk_wybierz UNI

STATE_ROOT=${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck
OWN=${XDG_CONFIG_HOME:-$HOME/.config}/konzoleto
STEAM_WAIT=${KONZOLETO_STEAM_CZEKAJ:-90}
UI=terminal PAUSE=0

# --- questions and messages: windows or terminal ------------------------------------------------------------------------
tilde() { case $1 in "$HOME"/*) printf '~/%s' "${1#"$HOME"/}" ;; *) printf '%s' "$1" ;; esac; }

# ask TEXT YES-LABEL NO-LABEL — status 0 only for an explicit yes
ask() {
  local answer=""
  if [ "$UI" = windows ]; then
    # a list with "no" already chosen: neither Enter nor closing the window can mean yes
    answer=$(kdialog --title "$UNI_T_TITLE" --radiolist "$1" no "$3" on yes "$2" off 2>/dev/null) || return 1
    [ "$answer" = yes ]
  else
    printf '\n%s%s' "$1" "$UNI_T_YN"
    IFS= read -r answer || answer=""
    case ${answer,,} in y|yes|t|tak) return 0 ;; esac
    return 1
  fi
}

tell() {
  if [ "$UI" = windows ]; then kdialog --title "$UNI_T_TITLE" --msgbox "$1" >/dev/null 2>&1 || true
  else printf '\n%s\n' "$1"; fi
}

progress() {
  if [ "$UI" = windows ]; then kdialog --title "$UNI_T_TITLE" --passivepopup "$1" 8 >/dev/null 2>&1 &
  else printf '%s\n' "$1"; fi
}

finish() {
  if [ "$PAUSE" = 1 ]; then printf '\n%s' "$UNI_T_ENTER"; read -r _ || true; fi
  exit "$1"
}

# --- what is there ------------------------------------------------------------------------------------------------------
installed() {
  local c
  for c in konsole-deck menuo-deck salto rado herdr-lokalnie; do [ ! -f "$STATE_ROOT/$c/pliki" ] || return 0; done
  [ -f "$HOME/.local/share/konsole/Deck.profile" ] || uninstall_pending
}

steam_running() { pgrep -x steam >/dev/null 2>&1; }
desktop_mode() {
  case ${XDG_CURRENT_DESKTOP:-} in *KDE*) ;; *) return 1 ;; esac
  ! pgrep -x 'gamescope(-wl)?' >/dev/null 2>&1
}

# names of the user's own files in ~/.config/konzoleto, without those the removal takes away anyway
own_files() {
  local f names=""
  for f in "$OWN"/* "$OWN"/.[!.]*; do
    [ -e "$f" ] || [ -L "$f" ] || continue
    case ${f##*/} in zgoda-steam|theme|sunilo) continue ;; tryb) [ "$(tryb_stan)" != lokalnie ] || continue ;; esac
    names="${names:+$names, }${f##*/}"
  done
  printf '%s' "$names"
}

repo_git() { env -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE git --no-optional-locks -C "$REPO" "$@" 2>/dev/null; }

# clone_problem — why the clone must not be deleted; nothing when it may be. Whatever cannot be checked is a reason too.
clone_problem() {
  local out
  if [ -L "$HOME/src/konzoleto" ] || [ "$REPO" != "$(readlink -f "$HOME/src/konzoleto" 2>/dev/null)" ]; then
    printf '%s' "$UNI_T_C_PLACE"; return 0
  fi
  if [ ! -d "$REPO/.git" ] || [ -L "$REPO/.git" ] || [ "$(repo_git rev-parse --show-toplevel)" != "$REPO" ]; then
    printf '%s' "$UNI_T_C_NOT_CLONE"; return 0
  fi
  case $(repo_git config --get remote.origin.url) in
    https://github.com/sypianski/konzoleto*|git@github.com:sypianski/konzoleto*) ;;
    https://github.com/sypianski/konsoleto*|git@github.com:sypianski/konsoleto*) ;;      # the former name
    *) printf '%s' "$UNI_T_C_NOT_CLONE"; return 0 ;;
  esac
  # files git ignores count as the user's as well, except the caches Python makes
  if ! out=$(repo_git status --porcelain --untracked-files=all --ignored) \
     || [ -n "$(grep -vE '^!! (.*/)?(__pycache__/.*|[^/]*\.pyc)$' <<<"$out" || true)" ]; then
    printf '%s' "$UNI_T_C_CHANGES"; return 0
  fi
  if repo_git rev-parse --verify --quiet refs/stash >/dev/null \
     || ! out=$(repo_git worktree list --porcelain) || [ "$(grep -c '^worktree ' <<<"$out")" != 1 ]; then
    printf '%s' "$UNI_T_C_CHANGES"; return 0
  fi
  if ! out=$(repo_git rev-list -n 1 HEAD --branches --not --remotes) || [ -n "$out" ]; then
    printf '%s' "$UNI_T_C_COMMITS"
  fi
}

# the one screen before the first question
overview() {
  local goes=() stays=() d ours="" problem
  if uninstall_pending && [ ! -f "$STATE_ROOT/konsole-deck/pliki" ]; then
    goes+=("$UNI_T_G_STEAM_ONLY")
  else
    goes+=("$UNI_T_G_KONSOLE")
    [ ! -f "$STATE_ROOT/menuo-deck/pliki" ] || goes+=("$UNI_T_G_TMUX")
    for d in $DAEMON_NAMES; do [ "$(daemon_source "$d")" != konzoleto ] || ours="${ours:+$ours, }$d"; done
    [ -z "$ours" ] || goes+=("$(printf "$UNI_T_G_DAEMONS" "$ours")")
    if [ "$(tryb_stan)" = lokalnie ] || tryb_herdr_ours; then goes+=("$UNI_T_G_HERDR"); fi
    [ "$(companion_state diktilo)" != ours ] || goes+=("$UNI_T_G_DIKTILO")
    ! czc_nasza_jest || goes+=("$(printf "$UNI_T_G_FONT" "$CZC_FONT")")
    [ ! -d "$ZGODA_STEAM" ] || goes+=("$UNI_T_G_STEAM")
  fi
  stays+=("$UNI_T_S_KONSOLE")
  for d in $DAEMON_NAMES; do [ "$(daemon_source "$d")" != other ] || stays+=("$(printf "$UNI_T_S_DAEMON" "$d")"); done
  [ "$(companion_state diktilo)" != other ] || stays+=("$UNI_T_S_DIKTILO")
  case $(companion_state butiko) in ours) stays+=("$UNI_T_S_BUTIKO") ;; other) stays+=("$UNI_T_S_BUTIKO_OTHER") ;; esac
  [ -z "$(own_files)" ] || stays+=("$UNI_T_S_OWN")
  ! grep -q '^# >>> konzoleto' "$HOME/.ssh/config" 2>/dev/null || stays+=("$UNI_T_S_SSH")
  problem=$(clone_problem)
  if [ -n "$problem" ]; then stays+=("$(printf "$UNI_T_S_CLONE_KEPT" "$(tilde "$REPO")" "$problem")")
  else stays+=("$(printf "$UNI_T_S_CLONE" "$(tilde "$REPO")")"); fi
  printf '%s\n' "$UNI_T_GOES"
  printf '  • %s\n' "${goes[@]}"
  printf '\n%s\n' "$UNI_T_STAYS"
  printf '  • %s\n' "${stays[@]}"
}

# --- changes ------------------------------------------------------------------------------------------------------------
close_steam() {
  local i
  setsid steam -shutdown </dev/null >/dev/null 2>&1 &
  for ((i = 0; i < STEAM_WAIT * 5; i++)); do steam_running || return 0; sleep 0.2; done
  ! steam_running
}

main() {
  local close=0 closed=0 hung=0 drop_own=0 drop_clone=0 drop_butiko=0 own problem="" log="" code=0 report left=0
  case ${1:-} in
    "") ;;
    --menu)
      if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v kdialog >/dev/null 2>&1; then UI=windows
      else exec konsole -e bash "$REPO/wspolne/uninstaller.sh" --pause; fi ;;
    --pause) PAUSE=1 ;;                          # in a Konsole window of its own: do not close before it is read
    *) sed -n '2,20p' "$REPO/wspolne/uninstaller.sh" | sed 's/^# \{0,1\}//'; exit 2 ;;
  esac
  cd "$HOME"                                     # the clone may be deleted at the end
  if [ "$UI" = terminal ] && [ "${KONZOLETO_INTERAKTYWNIE:-}" != 1 ] && ! { [ -t 0 ] && [ -t 1 ]; }; then
    printf "$UNI_T_NO_TERMINAL\n" "$REPO" >&2
    exit 2
  fi
  if ! installed; then tell "$UNI_T_NOTHING"; finish 0; fi

  # 1. questions
  if ! ask "$(overview)"$'\n\n'"$UNI_T_Q_MAIN" "$UNI_T_Q_MAIN_YES" "$UNI_T_Q_MAIN_NO"; then
    tell "$UNI_T_CANCELLED"; finish 0
  fi
  if [ -d "$ZGODA_STEAM" ] && steam_running; then
    if desktop_mode && command -v steam >/dev/null 2>&1 \
       && ask "$UNI_T_Q_STEAM" "$UNI_T_Q_STEAM_YES" "$UNI_T_Q_STEAM_NO"; then close=1; else left=1; fi
  fi
  own=$(own_files)
  if [ -n "$own" ] && ask "$(printf "$UNI_T_Q_OWN" "$(tilde "$OWN")" "$own")" "$UNI_T_Q_OWN_YES" "$UNI_T_Q_OWN_NO"; then drop_own=1; fi
  if [ "$(companion_state butiko)" = ours ] && ask "$UNI_T_Q_BUTIKO" "$UNI_T_Q_BUTIKO_YES" "$UNI_T_Q_BUTIKO_NO"; then drop_butiko=1; fi
  # with Steam's files left for later the clone is still needed, so there is nothing to ask
  if [ "$left" = 0 ] && [ -z "$(clone_problem)" ] \
     && ask "$(printf "$UNI_T_Q_CLONE" "$(tilde "$REPO")")" "$UNI_T_Q_CLONE_YES" "$UNI_T_Q_CLONE_NO"; then drop_clone=1; fi

  # 2. the removal
  if [ "$close" = 1 ]; then
    progress "$(printf "$UNI_T_CLOSING" "$STEAM_WAIT")"
    if close_steam; then closed=1; else hung=1; fi
  fi
  progress "$UNI_T_WORKING"
  export KONZOLETO_UNINSTALLER=1               # Butiko was asked about here
  if [ "$UI" = windows ]; then
    log=$(mktemp "${TMPDIR:-/tmp}/konzoleto-uninstall.XXXXXX")
    bash "$REPO/install.sh" deck --force --uninstall </dev/null >"$log" 2>&1 || code=$?
  else
    bash "$REPO/install.sh" deck --force --uninstall </dev/null || code=$?
  fi

  # 3. what the user agreed to on top of it, only when nothing is left to finish; then one closing message
  if [ "$code" != 0 ]; then
    report=$(printf "$UNI_T_FAILED" "$code")
    [ -z "$log" ] || report+=$'\n'$(printf "$UNI_T_LOG" "$log")
  elif uninstall_pending; then
    report=$UNI_T_STEAM_LEFT
    [ "$hung" = 0 ] || report+=" "$(printf "$UNI_T_STEAM_HUNG" "$STEAM_WAIT")
    if [ -f "$UNINSTALL_ENTRY" ]; then report+=$'\n'$UNI_T_FINISH_MENU
    else report+=$'\n'$(printf "$UNI_T_FINISH_COMMAND" "$REPO"); fi
  else
    report=$UNI_T_DONE
  fi
  if [ "$code" = 0 ] && [ "$drop_own" = 1 ]; then rm -rf -- "$OWN"; migrate_forget_backup; report+=$'\n'$UNI_T_OWN_GONE; fi
  if [ "$code" = 0 ] && [ "$drop_butiko" = 1 ]; then      # its own installer says what stays, e.g. a shortcut in Steam
    if own=$(companion_remove butiko 2>&1 </dev/null); then report+=$'\n'$own
    else report+=$'\n'$(printf "$UNI_T_BUTIKO_LEFT" "$?"); fi
  fi
  if [ "$drop_clone" = 1 ]; then
    if [ "$code" != 0 ] || uninstall_pending; then problem=$UNI_T_C_NEEDED
    else problem=$(clone_problem); fi            # checked again: the questions may have been open for a while
    if [ -z "$problem" ] && ! rm -rf -- "$REPO"; then problem=$UNI_T_C_ERROR; fi
    [ -n "$problem" ] || migrate_forget_clone
    if [ -z "$problem" ]; then report+=$'\n'$(printf "$UNI_T_CLONE_GONE" "$(tilde "$REPO")")
    else report+=$'\n'$(printf "$UNI_T_CLONE_KEPT" "$(tilde "$REPO")" "$problem"); fi
  fi
  [ "$closed" = 0 ] || report+=$'\n'$UNI_T_START_STEAM
  if [ -n "$log" ] && [ "$code" = 0 ]; then rm -f "$log"; fi
  tell "$report"
  finish "$code"
}

# bash reads a script as it goes; by now all of it is in memory, so main may delete the file it came from
main "$@"; exit
