#!/usr/bin/env bash
# delegate.sh: opens a new agent session in a new herdr tab or pane, with the task taken from a file.
#
#   delegate.sh --file TASK.md [--label NAME] [--cwd DIR] [--model NAME] [--kind claude|codex] [--skill NAME]
#              [--layout auto|tab|right|down] [--about SENTENCE] [--focus] [--env KEY=VALUE]...
#
# Prints one line of JSON: {ok, tab, pane, agent, file, layout}. Errors go to stderr.
# Exit code: 0 started, 2 not in herdr or wrong arguments, 3 the agent did not start.
# DELEGATE_TIMEOUT_MS: how long herdr waits for the agent (default 15000). An agent that starts working at once is never
# "ready for input", so running into this limit is normal; the script then looks whether the agent is there.
set -euo pipefail

fail() { echo "delegate: $1" >&2; exit "${2:-2}"; }

file="" label="" cwd=$PWD model="" kind=claude skill="" layout=auto about="" focus=--no-focus extra=()
while [ $# -gt 0 ]; do
  case $1 in
    --focus) focus=--focus; shift; continue ;;
    --env) [[ ${2:-} =~ ^[A-Za-z_][A-Za-z0-9_]*= ]] || fail "--env needs KEY=VALUE"; extra+=(--env "$2"); shift 2; continue ;;
    -h|--help) sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    --file|--label|--cwd|--model|--kind|--skill|--layout|--about) [ $# -ge 2 ] || fail "$1 needs a value" ;;
    *) fail "unknown argument: $1" ;;
  esac
  printf -v "${1#--}" '%s' "$2"; shift 2
done

case $kind in claude|codex) ;; *) fail "unknown agent: $kind (claude|codex)" ;; esac
case $layout in auto|tab|right|down) ;; *) fail "unknown layout: $layout (auto|tab|right|down)" ;; esac
case $model in -*|*[!A-Za-z0-9._:/@\[\]-]*) fail "not a model name: $model" ;; esac
case $skill in -*|*[!A-Za-z0-9:_-]*) fail "not a skill name: $skill" ;; esac
# The sentence opens the prompt argument, so a leading dash would make the agent program read it as an option.
case $about in -*) fail "--about must not start with a dash: $about" ;; esac
[ -z "$skill" ] || [ "$kind" = claude ] || fail "--skill works only with --kind claude"
[ "${HERDR_ENV:-}" = 1 ] && [ -n "${HERDR_PANE_ID:-}" ] || fail "this session does not run in herdr"
[ -f "$file" ] || fail "no such task file: $file"
[ -d "$cwd" ] || fail "no such directory: $cwd"
for program in herdr python3; do command -v "$program" >/dev/null 2>&1 || fail "$program is missing"; done
cwd=$(cd "$cwd" && pwd)

# label -> agent name for herdr: [a-z][a-z0-9_-]{0,31}, unique
[ -n "$label" ] || { label=${file##*/}; label=${label%.md}; }
slug=$(printf '%s' "$label" | { iconv -f utf-8 -t ascii//TRANSLIT 2>/dev/null || true; } | tr 'A-Z' 'a-z' \
       | sed 's/[^a-z0-9_-]/-/g; s/--*/-/g; s/^[^a-z]*//' | cut -c1-20)
slug=${slug%-}; [ -n "$slug" ] || slug=task
name=$slug
! herdr agent get "$name" >/dev/null 2>&1 || name=$slug-$(date +%H%M%S)

# a copy that outlives the temporary directory of this session, outside any repository, readable only by the user
store=$HOME/.cache/delegate
(umask 077; mkdir -p "$store")
copy=$store/$(date +%Y%m%d-%H%M%S)-$slug-$$.md
(umask 077; cat -- "$file" > "$copy")

field() { python3 -I -c 'import json, sys
value = json.load(sys.stdin)
for key in sys.argv[1].split("."): value = value[key]
print(value)' "$1"; }

if [ "$layout" = auto ]; then
  width=$(herdr pane layout --pane "$HERDR_PANE_ID" 2>/dev/null | python3 -I -c 'import json, sys
panes = json.load(sys.stdin)["result"]["layout"]["panes"]
print(next((p for p in panes if p["pane_id"] == sys.argv[1]), panes[0])["rect"]["width"])' "$HERDR_PANE_ID" 2>/dev/null) || width=0
  if [ "${width:-0}" -ge 160 ]; then layout=right; else layout=tab; fi
fi

# the new session uses the same Claude Code profile as this one
[ -z "${CLAUDE_CONFIG_DIR:-}" ] || extra+=(--env "CLAUDE_CONFIG_DIR=$CLAUDE_CONFIG_DIR")
if [ "$layout" = tab ]; then
  workspace=(); [ -z "${HERDR_WORKSPACE_ID:-}" ] || workspace=(--workspace "$HERDR_WORKSPACE_ID")
  answer=$(herdr tab create "${workspace[@]+"${workspace[@]}"}" --cwd "$cwd" --label "$label" "${extra[@]+"${extra[@]}"}" "$focus") \
    || fail "herdr did not open a tab" 3
  pane=$(field result.root_pane.pane_id <<<"$answer"); tab=$(field result.tab.tab_id <<<"$answer")
else
  answer=$(herdr pane split --pane "$HERDR_PANE_ID" --direction "$layout" --cwd "$cwd" "${extra[@]+"${extra[@]}"}" "$focus") \
    || fail "herdr did not split the pane" 3
  pane=$(field result.pane.pane_id <<<"$answer"); tab=${HERDR_TAB_ID:-}
fi

prompt="Read the file $copy and carry out the task in it on your own, to the end."
[ -z "$skill" ] || prompt="Read the file $copy: it is a task for the skill $skill. Right after reading it call the Skill tool \
(skill: $skill), take the scope from the file as if it were the argument of the skill, and work on your own to the end."
about=${about//[$'\r\n\t']/ }
[ -z "$about" ] || prompt="$about (For the agent: $prompt)"

arguments=(); [ -z "$model" ] || arguments=(--model "$model")
arguments+=("$prompt")
state=failed message=""
for attempt in $(seq 1 20); do
  if message=$(herdr agent start "$name" --kind "$kind" --pane "$pane" --timeout "${DELEGATE_TIMEOUT_MS:-15000}" \
               -- "${arguments[@]}" 2>&1); then state=started; break; fi
  case $message in
    *agent_pane_busy*)                           # the shell is still starting; an empty Enter makes it draw its prompt again
      [ $((attempt % 3)) != 0 ] || herdr pane send-keys "$pane" Enter >/dev/null 2>&1 || true
      sleep 1 ;;
    *agent_name_taken*) name=$slug-$(date +%H%M%S)-$attempt ;;
    *timeout*) state=unknown; break ;;
    *) break ;;
  esac
done
if [ "$state" = unknown ]; then
  for attempt in $(seq 1 15); do
    if herdr agent get "$pane" >/dev/null 2>&1; then state=started; break; fi
    sleep 1
  done
fi

if [ "$state" != started ]; then
  echo "delegate: the agent did not start in $pane: $message" >&2
  # an agent that waits for the user's consent (a directory it does not trust yet) keeps its pane; an empty one is closed
  if [[ $message != *"blocked during startup"* ]] && ! herdr agent get "$pane" >/dev/null 2>&1; then
    if [ "$layout" = tab ]; then herdr tab close "$tab" >/dev/null 2>&1 || true
    else herdr pane close "$pane" >/dev/null 2>&1 || true; fi
  fi
  exit 3
fi

python3 -I -c 'import json, sys
print(json.dumps(dict(ok=True, **dict(zip(("tab", "pane", "agent", "file", "layout"), sys.argv[1:])))))' \
  "$tab" "$pane" "$name" "$copy" "$layout"
