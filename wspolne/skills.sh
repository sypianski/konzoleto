# skills.sh — the optional skills for Claude Code from skills/ (delegate, decide, orchestrate, queue). To `source`:
#
#   . "$REPO/wspolne/skills.sh"
#   skills_offer                 a step of herdr/install.sh: asks once (default no), later refreshes what it installed; status 0
#   skills_command [--uninstall] `install.sh skills`: installs (asks only about a clash of names), or removes
#   skills_remove                removes the files installed from here and unchanged since
#   skill_state NAME             absent | ours | other (read-only). other = the user's own skill, or ours changed by the user
#
# They go to ~/.claude/skills (CLAUDE_CONFIG_DIR counts). A skill of the same name that is already there is never touched: in a
# terminal the user chooses what the menu item starts: their own skill, ours installed next to it as konzoleto-NAME, or nothing
# (the default, also without a terminal). Running `install.sh skills` again asks again.
# Notes in ~/.local/state/steamdeck/skills/: installed.sha256 (checksum and path of every file), own (SKILL.md of the user's own
# skills chosen for the menu), declined (the answer was no). herdr/lib/konzoleto_sciezki.py (skill_rows) reads the first two.
# KONZOLETO_SKILLS=1 agrees and =0 declines without asking; without a terminal and without the variable nothing happens.

_SKL_REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
. "$_SKL_REPO/wspolne/jezyk.sh"

SKL_T_ABOUT='Skille dla Claude Code (po angielsku), do uruchamiania z menu i koła komend:
  • delegate: przekazuje zadanie nowej sesji w osobnej karcie, bez pisania
  • decide: przeprowadza przez decyzje, po jednej naraz
  • orchestrate: prowadzi listę zadań Backlog.md (potrzebuje programu backlog)
  • queue: odkłada polecenie wymagające Ciebie (np. hasła) do kolejki, którą zatwierdzasz przyciskiem
Trafiają do %s i dostają pozycje w domyślnym menu.
Masz już własny skill o takiej nazwie? Zostaje bez zmian, a Ty wybierasz, który ma uruchamiać menu.'
SKL_T_Q='Zainstalować te skille? [y/N] '
SKL_T_NO='Skille pominięte. Później: bash %s/install.sh skills'
SKL_T_DONE='  skill %s: zainstalowany'
SKL_T_KEPT='  skill %s: zmieniony przez Ciebie, zostaje bez zmian'
SKL_T_OWN='  skill %s: masz już własny o tej nazwie, zostaje bez zmian'
SKL_T_WHICH='
Masz już własny skill %s. Co ma uruchamiać pozycja w menu?
  1 = Twój skill: /%s
  2 = skill z konzoleto, zainstalowany obok jako /konzoleto-%s (tylko z menu albo po wpisaniu tej nazwy)
  3 = nic, bez pozycji w menu
Wybór [%s]: '
SKL_T_MENU_OWN='  menu: /%s uruchamia Twój skill'
SKL_T_MENU_NONE='  menu: bez pozycji %s. Zmiana wyboru: bash %s/install.sh skills'
SKL_T_REMOVED='  skill %s: usunięty'
SKL_T_NONE='Brak skilli zainstalowanych przez konzoleto.'
SKL_T_UNKNOWN='konzoleto: nieznana opcja: %s (dozwolone: --uninstall)'
SKL_E_ABOUT='Skills for Claude Code (in English), started from the menu and the command wheel:
  • delegate: hands a task to a new session in its own tab, without typing
  • decide: walks you through decisions, one at a time
  • orchestrate: works through a Backlog.md task list (needs the backlog program)
  • queue: leaves a command that needs you (e.g. a password) in a queue that you approve with a button
They go to %s and get items in the default menu.
Do you already have a skill of your own with such a name? It stays as it is, and you choose which one the menu starts.'
SKL_E_Q='Install these skills? [y/N] '
SKL_E_NO='Skills skipped. Later: bash %s/install.sh skills'
SKL_E_DONE='  skill %s: installed'
SKL_E_KEPT='  skill %s: changed by you, it stays as it is'
SKL_E_OWN='  skill %s: you already have your own with this name, it stays as it is'
SKL_E_WHICH='
You already have a skill of your own called %s. What should the menu item start?
  1 = your skill: /%s
  2 = the one from konzoleto, installed next to it as /konzoleto-%s (only from the menu or by typing that name)
  3 = nothing, no item in the menu
Choice [%s]: '
SKL_E_MENU_OWN='  menu: /%s starts your skill'
SKL_E_MENU_NONE='  menu: no item for %s. To choose again: bash %s/install.sh skills'
SKL_E_REMOVED='  skill %s: removed'
SKL_E_NONE='No skills installed by konzoleto.'
SKL_E_UNKNOWN='konzoleto: unknown option: %s (allowed: --uninstall)'
jezyk_wybierz SKL

SKILL_NAMES="delegate decide orchestrate queue"
SKILL_ALIASES="konzoleto-delegate konzoleto-decide konzoleto-orchestrate konzoleto-queue"
_SKL_CLAUDE=${CLAUDE_CONFIG_DIR:-$HOME/.claude}
_SKL_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/skills
_SKL_LIST=$_SKL_STATE/installed.sha256
_SKL_OWN=$_SKL_STATE/own

_skl_terminal() { [ "${KONZOLETO_INTERAKTYWNIE:-}" = 1 ] || { [ -t 0 ] && [ -t 1 ]; }; }

# NAME below is the directory in ~/.claude/skills: decide, or konzoleto-decide next to the user's own decide.
# _skl_render NAME FILE — a file of the repo as it is installed under NAME. The copy under the longer name answers only to that
# name (disable-model-invocation), so it never takes over what the user's own skill is asked to do.
_skl_render() {
  local base=${1#konzoleto-} src
  src=$_SKL_REPO/skills/$base/$2
  if [ "$1" = "$base" ] || [ "$2" != SKILL.md ]; then cat -- "$src"; return; fi
  sed -e "s#^name: $base\$#name: $1\ndisable-model-invocation: true#" -e "s#skills/$base/#skills/$1/#g" -e "s#\([\"\`]\)/$base\b#\1/$1#g" "$src"
}

# _skl_current NAME — is the installed copy the same as the repo's
_skl_current() {
  local f n=0
  for f in "$_SKL_REPO/skills/${1#konzoleto-}"/*; do
    _skl_render "$1" "${f##*/}" | cmp -s - "$_SKL_CLAUDE/skills/$1/${f##*/}" || return 1; n=$((n + 1))
  done
  [ "$(find "$_SKL_CLAUDE/skills/$1" -type f | wc -l)" = "$n" ]
}

# the user's own skill in the menu: is it, take it off, put it in
_skl_own_has()  { grep -qxF -- "$_SKL_CLAUDE/skills/$1/SKILL.md" "$_SKL_OWN" 2>/dev/null; }
_skl_own_drop() {
  local rest; [ -f "$_SKL_OWN" ] || return 0
  rest=$(grep -vxF -- "$_SKL_CLAUDE/skills/$1/SKILL.md" "$_SKL_OWN" || true)
  if [ -n "$rest" ]; then printf '%s\n' "$rest" > "$_SKL_OWN"; else rm -f -- "$_SKL_OWN"; fi
}
_skl_own_add()  { _skl_own_drop "$1"; mkdir -p "$_SKL_STATE"; printf '%s\n' "$_SKL_CLAUDE/skills/$1/SKILL.md" >> "$_SKL_OWN"; }

# the lines of the list that belong to one skill
_skl_noted() { local dir=$_SKL_CLAUDE/skills/$1/ sum path; [ -f "$_SKL_LIST" ] || return 0
  while read -r sum path; do case $path in "$dir"*) printf '%s  %s\n' "$sum" "$path" ;; esac; done < "$_SKL_LIST"; }

skill_state() {
  local dir=$_SKL_CLAUDE/skills/$1 noted
  if [ ! -e "$dir" ] && [ ! -L "$dir" ]; then echo absent; return; fi
  noted=$(_skl_noted "$1")
  # exactly our files, all unchanged; a link or an added file makes it the user's
  if [ -n "$noted" ] && [ ! -L "$dir" ] && sha256sum --status -c - <<<"$noted" 2>/dev/null \
     && [ "$(find "$dir" -mindepth 1 ! -type d | wc -l)" = "$(wc -l <<<"$noted")" ]; then echo ours
  else echo other; fi
}

# _skl_forget NAME — take the skill off the list
_skl_forget() {
  local dir=$_SKL_CLAUDE/skills/$1/ sum path rest=""
  [ -f "$_SKL_LIST" ] || return 0
  while read -r sum path; do case $path in "$dir"*) ;; *) rest+="$sum  $path"$'\n' ;; esac; done < "$_SKL_LIST"
  if [ -n "$rest" ]; then printf '%s' "$rest" > "$_SKL_LIST"; else rm -f -- "$_SKL_LIST"; fi
}

# _skl_delete NAME — only for a skill in the state "ours"
_skl_delete() {
  local sum path
  while read -r sum path; do rm -f -- "$path"; done <<<"$(_skl_noted "$1")"
  rmdir -- "$_SKL_CLAUDE/skills/$1" 2>/dev/null || true
  _skl_forget "$1"
}

# _skl_which NAME — the user has a skill of this name: ask what the menu starts; Enter keeps the present choice
_skl_which() {
  local name=$1 ours=konzoleto-$1 now=3 answer=""
  if [ -n "$(_skl_noted "$ours")" ]; then now=2; elif _skl_own_has "$name"; then now=1; fi
  if _skl_terminal; then
    printf "$SKL_T_WHICH" "$name" "$name" "$name" "$now"
    IFS= read -r answer || answer=""
    echo
  else printf "$SKL_T_OWN\n" "$name"; fi
  case $answer in 1|2|3) ;; *) answer=$now ;; esac
  [ "$answer" = 1 ] || _skl_own_drop "$name"
  [ "$answer" = 2 ] || _skl_remove_one "$ours"
  case $answer in
    1) _skl_own_add "$name"; printf "$SKL_T_MENU_OWN\n" "$name" ;;
    2) _skl_install "$ours" ;;
    3) printf "$SKL_T_MENU_NONE\n" "$name" "$_SKL_REPO" ;;
  esac
}

_skl_install() {
  local name=$1 dir=$_SKL_CLAUDE/skills/$1 f
  case $(skill_state "$name") in
    other)
      if [ -n "$(_skl_noted "$name")" ] || [ "$name" != "${name#konzoleto-}" ]; then printf "$SKL_T_KEPT\n" "$name"
      else _skl_which "$name"; fi
      return 0 ;;
    ours) _skl_delete "$name" ;;                  # an update: a file dropped from the repo must not stay behind
  esac
  mkdir -p "$dir" "$_SKL_STATE"
  _skl_forget "$name"; _skl_own_drop "$name"
  for f in "$_SKL_REPO/skills/${name#konzoleto-}"/*; do
    f=${f##*/}
    _skl_render "$name" "$f" > "$dir/$f"
    printf '%s  %s\n' "$(sha256sum < "$dir/$f" | cut -d' ' -f1)" "$dir/$f" >> "$_SKL_LIST"
  done
  printf "$SKL_T_DONE\n" "$name"
}

_skl_install_all() { local s; for s in $SKILL_NAMES; do _skl_install "$s"; done; rm -f -- "$_SKL_STATE/declined"; }

skills_offer() {
  local s answer="" missing=0
  if { [ -f "$_SKL_LIST" ] || [ -f "$_SKL_OWN" ]; } && [ "${KONZOLETO_SKILLS:-}" != 0 ]; then
    for s in $SKILL_NAMES $SKILL_ALIASES; do                     # agreed before: refresh those that differ from the repo, in silence otherwise
      [ "$(skill_state "$s")" = ours ] || continue
      _skl_current "$s" || _skl_install "$s"
    done
    return 0
  fi
  case ${KONZOLETO_SKILLS:-} in 1) _skl_install_all; return 0 ;; 0) return 0 ;; esac
  [ ! -f "$_SKL_STATE/declined" ] || return 0
  [ -d "$_SKL_CLAUDE" ] || command -v claude >/dev/null 2>&1 || return 0          # no Claude Code here
  for s in $SKILL_NAMES; do [ "$(skill_state "$s")" != absent ] || missing=1; done
  [ "$missing" = 1 ] || return 0
  _skl_terminal || return 0
  printf "\n$SKL_T_ABOUT\n" "$_SKL_CLAUDE/skills"
  for s in $SKILL_NAMES; do [ "$(skill_state "$s")" != other ] || printf "$SKL_T_OWN\n" "$s"; done     # said before the answer
  printf '%s' "$SKL_T_Q"
  IFS= read -r answer || answer=""
  case ${answer,,} in
    y|yes|t|tak) _skl_install_all ;;
    *) mkdir -p "$_SKL_STATE"; : > "$_SKL_STATE/declined"; printf "$SKL_T_NO\n" "$_SKL_REPO" ;;
  esac
}

# _skl_remove_one NAME — what we installed under NAME, if it is unchanged; a changed one stays and is the user's from now on
_skl_remove_one() {
  [ -n "$(_skl_noted "$1")" ] || return 0
  case $(skill_state "$1") in
    ours)  _skl_delete "$1"; printf "$SKL_T_REMOVED\n" "$1" ;;
    other) _skl_forget "$1"; printf "$SKL_T_KEPT\n" "$1" ;;
    *)     _skl_forget "$1" ;;
  esac
}

skills_remove() {
  local s
  for s in $SKILL_NAMES $SKILL_ALIASES; do _skl_remove_one "$s"; done
  rm -f -- "$_SKL_STATE/declined" "$_SKL_OWN"; rmdir -- "$_SKL_STATE" 2>/dev/null || true
}

skills_command() {
  case ${1:-} in
    --uninstall) if [ -f "$_SKL_LIST" ] || [ -f "$_SKL_OWN" ]; then skills_remove; else echo "$SKL_T_NONE"; fi ;;
    "") _skl_install_all ;;
    *) printf "$SKL_T_UNKNOWN\n" "$1" >&2; return 2 ;;
  esac
}
