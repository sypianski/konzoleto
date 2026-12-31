# sciezki.sh — where the konzoleto/herdr data files live (to be sourced by the herdr-* scripts written in bash).
# The scripts are symlinked into ~/.local/bin, so the repo location comes from readlink -f, not from $0.
#
# Lookup order for a data file (first hit wins; the Python twin is konzoleto_sciezki.py, a test compares them):
#   1. environment variable, e.g. $HERDR_MENU_LIST   explicit path (tests, one-off override)
#   2. ~/.config/konzoleto/<file>                    your own file; updates never touch it
#   3. <repo>/private/<file>                         overlay kept in a private clone, never part of the public release
#                                                    (another directory: $KONZOLETO_PRIVATE_DIR)
#   4. <repo>/herdr/<file>                           neutral default shipped with the repo; menu.tsv and skroty.tsv have an
#                                                    English twin (menu.en.tsv, skroty.en.tsv) used when the language is English
# Files: menu.tsv, menu-ikony.tsv, skroty.tsv, kimi-mapa.tsv, agents.tsv, profile-urzadzen.tsv and urzadzenia.tsv (ssh source address → device
# name; the repo ships only urzadzenia.przyklad.tsv, keep real addresses in ~/.config/konzoleto/urzadzenia.tsv).
# menu-ikony.tsv is taken from next to the menu list and, when missing there, by the same order.

KONZOLETO_HERDR=$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)
KONZOLETO_CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/konzoleto"
# a clone updated with git alone: the settings are still under the former name until the next install (wspolne/migrate.sh)
if [ ! -d "$KONZOLETO_CONFIG" ] && [ -d "${KONZOLETO_CONFIG%/*}/konsoleto" ]; then KONZOLETO_CONFIG=${KONZOLETO_CONFIG%/*}/konsoleto; fi
KONZOLETO_PRIVATE="${KONZOLETO_PRIVATE_DIR:-${KONZOLETO_HERDR%/*}/private}"

# konzoleto_lang — pl | en by the rules of wspolne/jezyk.sh (in a subshell, so the caller's variables stay untouched)
konzoleto_lang() { ( . "${KONZOLETO_HERDR%/*}/wspolne/jezyk.sh" 2>/dev/null; printf '%s\n' "${KONZOLETO_JEZYK:-en}" ); }

# konzoleto_plik <name> [OVERRIDE_VARIABLE] — path of a data file by the order above
konzoleto_plik() {
  local nazwa=$1 nadpis=${2:-} katalog
  if [ -n "$nadpis" ] && [ -n "${!nadpis:-}" ]; then printf '%s\n' "${!nadpis}"; return; fi
  for katalog in "$KONZOLETO_CONFIG" "$KONZOLETO_PRIVATE"; do
    if [ -f "$katalog/$nazwa" ]; then printf '%s\n' "$katalog/$nazwa"; return; fi
  done
  case $nazwa in
    menu.tsv|skroty.tsv)   # localized defaults: the English twin sits next to the Polish file
      if [ -f "$KONZOLETO_HERDR/${nazwa%.tsv}.en.tsv" ] && [ "$(konzoleto_lang)" = en ]; then
        printf '%s\n' "$KONZOLETO_HERDR/${nazwa%.tsv}.en.tsv"; return
      fi ;;
  esac
  printf '%s\n' "$KONZOLETO_HERDR/$nazwa"
}

# konzoleto_hook EVENT — path of an own program for the event (<overlay>/hooks/EVENT, executable), code 1 = there is none.
# Events: menu-action (an unknown `herdr:NAME` from the menu list), open-link and open-file (herdr-wyslij: the program that
# opens one address or one PDF/EPUB), link-target (prints "mac|macbook SSH-ALIAS" when links should open there), sidebar-changed,
# window-env (prints NAME=value lines: the environment of a window in which konzoleto types a command; herdr_window.py).
konzoleto_hook() {
  local directory
  for directory in "$KONZOLETO_CONFIG" "$KONZOLETO_PRIVATE"; do
    if [ -f "$directory/hooks/$1" ] && [ -x "$directory/hooks/$1" ]; then printf '%s\n' "$directory/hooks/$1"; return 0; fi
  done
  return 1
}

# the herdr config: HERDR_CFG (tests), HERDR_CONFIG (install.sh), HERDR_CONFIG_PATH (herdr itself)
konzoleto_herdr_config() { printf '%s\n' "${HERDR_CFG:-${HERDR_CONFIG:-${HERDR_CONFIG_PATH:-$HOME/.config/herdr/config.toml}}}"; }

konzoleto_menu_list()   { konzoleto_plik menu.tsv HERDR_MENU_LIST; }
konzoleto_profile_tsv() { konzoleto_plik profile-urzadzen.tsv HERDR_PROFILE_TSV; }
# urzadzenia.tsv nie ma w repo (adresy są prywatne): gdy nie ma go też w ~/.config/konzoleto, ścieżka wskazuje plik, którego nie ma
konzoleto_urzadzenia_tsv() { konzoleto_plik urzadzenia.tsv HERDR_URZADZENIA_TSV; }
konzoleto_skroty_tsv()  { konzoleto_plik skroty.tsv HERDR_SKROTY_TSV; }
konzoleto_kimi_mapa()   { konzoleto_plik kimi-mapa.tsv HERDR_KIMI_MAPA; }

# konzoleto_kimi_tlumacz AKCJA — komenda Claude Code → odpowiednik w Kimi Code (kimi-mapa.tsv). Na stdout akcja do wysłania;
# kod 1 = Kimi nie ma odpowiednika (wiersz „-” albo polecenie wtyczki z dwukropkiem), stdout pusty. Nieznane akcje wracają bez zmian.
konzoleto_kimi_tlumacz() {
  local akcja=$1 wynik
  if wynik=$(awk -F'\t' -v k="$akcja" '!/^#/ && $1 == k { print $2; found = 1; exit } END { exit !found }' "$(konzoleto_kimi_mapa)"); then
    [ "$wynik" = "-" ] && return 1
    printf '%s\n' "$wynik"; return 0
  fi
  [[ "${akcja%% *}" == *:* ]] && return 1
  printf '%s\n' "$akcja"
}

# Dziennik użycia menu (~/.local/share/herdr-menu/usage.tsv; czytają go herdr-menu-siatka, herdr-tabmenu, herdr-menu-stats,
# a ściągawka pada herdr-sciagawka liczy z niego naukę skrótów). Kolumny: czas, menu, grupa, kolumna, wiersz, etykieta, akcja,
# urządzenie. Urządzenie (8. kolumna, od 24 XI 2026) = stan herdr-urzadzenie w chwili wpisu (deck, deck:pion, mac): ściągawka
# pada liczy tylko wpisy z Decka, żeby skróty używane z klawiatury Maca nie „uczyły” ściągawki pada.
# Without a saved state nobody has set up the detection (herdr-urzadzenie, README): the entry counts as the Deck's, otherwise
# the cheat sheet would never learn there (the twin: urzadzenie() in konzoleto_sciezki.py).
konzoleto_urzadzenie() {
  local state; state=$(cat "${HERDR_URZADZENIE_STAN:-$HOME/.cache/herdr-urzadzenie.ostatnie}" 2>/dev/null || true)
  printf '%s\n' "${state:-deck}"
}
konzoleto_usage_tsv()  { printf '%s\n' "${XDG_DATA_HOME:-$HOME/.local/share}/herdr-menu/usage.tsv"; }
# konzoleto_dziennik MENU GRUPA ETYKIETA AKCJA — jeden wpis (kolumna i wiersz = 0 1, jak przy akcjach spoza siatki)
konzoleto_dziennik() {
  local plik; plik=$(konzoleto_usage_tsv)
  mkdir -p "$(dirname "$plik")" 2>/dev/null && printf '%s\t%s\t%s\t0\t1\t%s\t%s\t%s\n' "$(date +%Y-%m-%dT%H:%M:%S)" "$1" "$2" "$3" "$4" \
    "$(konzoleto_urzadzenie)" >>"$plik" 2>/dev/null || true   # błąd zapisu nie przerywa skrótu (skrypty z set -e)
}

# konzoleto_katalog_karty <workspace_id> <cwd> — katalog dla nowej karty (okna) w workspace.
# herdr z `new_cwd = "follow"` bierze katalog panelu źródłowego, a sesja Claude Code w panelu potrafi wyjść
# poza projekt (cd do innego repo), więc każde nowe okno otwierało się tam.
# Reguła: cwd w obrębie projektu workspace'u (korzeń z pliku herdr-plus o nazwie = etykiecie workspace'u) zostaje
# (podkatalogi działają jak dotąd); cwd poza projektem → korzeń projektu; brak projektu → cwd bez zmian.
konzoleto_katalog_karty() {
  local ws=$1 cwd=$2 etykieta plik korzen
  local projdir="$HOME/.config/herdr/plugins/config/cloudmanic.herdr-plus/projects"
  etykieta=$("${HERDR:-herdr}" workspace get "$ws" 2>/dev/null | jq -r '.result.workspace.label // empty' 2>/dev/null)
  if [ -n "$etykieta" ]; then
    plik=$(grep -lxF "name = \"$etykieta\"" "$projdir"/*.toml 2>/dev/null | head -1)
    [ -n "$plik" ] && korzen=$(sed -n 's/^working_dir = "\(.*\)"$/\1/p' "$plik" | head -1)
    korzen=${korzen/#\~/$HOME}
  fi
  if [ -n "${korzen:-}" ] && [ -d "$korzen" ]; then
    # Ten sam katalog bywa widoczny przez dowiązanie symboliczne: porównuj ścieżki rozwiązane.
    local c k; c=$(readlink -f "$cwd" 2>/dev/null || printf '%s' "$cwd"); k=$(readlink -f "$korzen")
    case "$c/" in "$k"/*) printf '%s\n' "$cwd" ;; *) printf '%s\n' "$korzen" ;; esac
    return
  fi
  printf '%s\n' "$cwd"
}

# konzoleto_local — herdr runs on the same device as the terminal window (`install.sh tryb lokalnie`): keys and links go to this
# device instead of over ssh to the Deck
konzoleto_local() {
  local mode=""
  { [ -r "$KONZOLETO_CONFIG/tryb" ] && read -r mode < "$KONZOLETO_CONFIG/tryb"; } || true
  [ "${mode//[[:space:]]/}" = lokalnie ]
}
