# customize.sh — the prompt with which the user's own agent fits konzoleto to them (wspolne/customize-prompt.md). To `source`:
#
#   . "$REPO/wspolne/customize.sh"
#   customize_command   `install.sh customize`: prints the prompt; in a terminal also says how to use it and offers to start an
#                       installed agent with it (default: no). Without a terminal only the prompt comes out, ready for a pipe
#   customize_hint      one line for the end of an installation; nothing once the user has a menu of their own
#
# Nothing here changes a file of the user: the agent does, after it has shown its plan. It is started in ~/.config/konzoleto,
# the directory it is going to write in.

CUS_REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
. "$CUS_REPO/wspolne/jezyk.sh"

CUS_T_HOW='Powyższy prompt wklej swojemu agentowi albo napisz mu:
  Read %s and do what it says.
Agent najpierw obejrzy ustawienia, zada kilka pytań w Twoim języku i pokaże plan. Zmienia dopiero po Twojej zgodzie.'
CUS_T_ELSEWHERE='UWAGA: menu nie ma na tym urządzeniu. Użyj promptu na maszynie, na której działa herdr (tam też: bash install.sh customize).'
CUS_T_START='Uruchomić teraz agenta z tym promptem?'
CUS_T_CHOICE='  %s = %s'
CUS_T_Q='Numer (Enter = nie): '
CUS_T_HINT='Dostosuj konzoleto do siebie (agenci, skille, język menu): bash %s/install.sh customize'
CUS_T_UNKNOWN='konzoleto: nieznana opcja: %s (customize nie ma opcji)'
CUS_E_HOW='Paste the prompt above into your agent, or tell it:
  Read %s and do what it says.
The agent first looks at your setup, asks a few questions in your language and shows a plan. It changes things only after your yes.'
CUS_E_ELSEWHERE='NOTE: the menu is not on this device. Use the prompt on the machine that runs herdr (there too: bash install.sh customize).'
CUS_E_START='Start an agent with this prompt now?'
CUS_E_CHOICE='  %s = %s'
CUS_E_Q='Number (Enter = no): '
CUS_E_HINT='Fit konzoleto to you (agents, skills, menu language): bash %s/install.sh customize'
CUS_E_UNKNOWN='konzoleto: unknown option: %s (customize has no options)'
jezyk_wybierz CUS

CUS_PROMPT=$CUS_REPO/wspolne/customize-prompt.md
CUS_CONFIG=${XDG_CONFIG_HOME:-$HOME/.config}/konzoleto

_cus_terminal() { [ "${KONZOLETO_INTERAKTYWNIE:-}" = 1 ] || { [ -t 0 ] && [ -t 1 ]; }; }

# is the menu on this machine: not when Konsole goes to herdr over ssh, nor without the herdr-* scripts
_cus_here() {
  [ "$(head -n 1 "$CUS_CONFIG/tryb" 2>/dev/null | tr -d '[:space:]')" != ssh ] && [ -e "${KONZOLETO_BIN:-$HOME/.local/bin}/herdr-menu" ]
}

customize_hint() { [ -e "$CUS_CONFIG/menu.tsv" ] || printf "$CUS_T_HINT\n" "$CUS_REPO"; }

customize_command() {
  local agent agents=() i=0 answer="" text
  [ $# -eq 0 ] || { printf "$CUS_T_UNKNOWN\n" "$1" >&2; return 2; }
  text=$(cat -- "$CUS_PROMPT") || return 1
  printf '%s\n' "$text"
  _cus_terminal || return 0
  printf "\n$CUS_T_HOW\n" "$CUS_PROMPT"
  _cus_here || { echo "$CUS_T_ELSEWHERE"; return 0; }
  for agent in claude codex agy; do                   # those that take a first prompt and stay in the conversation
    if command -v "$agent" >/dev/null 2>&1; then agents+=("$agent"); fi
  done
  [ ${#agents[@]} -gt 0 ] || return 0
  printf '\n%s\n' "$CUS_T_START"
  for agent in "${agents[@]}"; do i=$((i + 1)); printf "$CUS_T_CHOICE\n" "$i" "$agent"; done
  printf '%s' "$CUS_T_Q"
  IFS= read -r answer || answer=""
  echo
  [[ $answer =~ ^[1-9]$ ]] && [ "$answer" -le ${#agents[@]} ] || return 0
  agent=${agents[answer - 1]}
  mkdir -p "$CUS_CONFIG" && cd "$CUS_CONFIG" || return 1
  if [ "$agent" = agy ]; then "$agent" --prompt-interactive "$text"; else "$agent" "$text"; fi
}
