# zaleznosci.sh — komunikaty instalatorów i sprawdzenie zależności (TASK-29). Do `source`.
#   . "$HERE/wspolne/zaleznosci.sh"
#   zal_sprawdz deck || exit 1      # wymagane braki → lista „brakuje: … — potrzebne do: … — jak doinstalować: …”, kod 1
#   zal_status host                 # jedna krótka linia (install.sh status)
# Profile: deck (pełny Deck), konsole-deck (tylko to, czego potrzebuje konsole-deck/install.sh), host (maszyna z herdr),
# salto and rado (the pad daemons in daemons/, installed by wspolne/daemon.sh).
# Wymagane braki przerywają instalację PRZED zmianami; zalecane tylko ostrzegają (skutek i sposób naprawy w treści).
# Nic tu niczego nie instaluje: „jak doinstalować” to wyłącznie wskazówka tekstowa.
# KONZOLETO_BEZ_ZALEZNOSCI=1 pomija sprawdzenie (np. własny system pakietów, testy).
#
# Wszystkie teksty dla użytkownika są w jednym miejscu — zmienne ZAL_T_* (polski) i ZAL_E_* (angielski) niżej oraz
# msg/warn/die. Język wybiera wspolne/jezyk.sh (KONZOLETO_LANG, LANG…); reszta repo woła tylko msg/warn/die.

. "$(dirname "${BASH_SOURCE[0]}")/jezyk.sh"

# --- teksty -------------------------------------------------------------------------------------------------------
ZAL_T_BRAK='brakuje: %s — potrzebne do: %s — jak doinstalować: %s'
ZAL_T_NAGL_WYMAGANE='Brakuje programów wymaganych do instalacji (nic nie zostało zmienione):'
ZAL_T_NAGL_ZALECANE='Zalecane, ale nie wymagane (instalacja idzie dalej, wymienione rzeczy nie będą działać):'
ZAL_T_STEAMOS_JAK='SteamOS: sudo steamos-readonly disable && sudo pacman -S --needed %s && sudo steamos-readonly enable (gdy pacman zgłasza klucze: najpierw sudo pacman-key --init && sudo pacman-key --populate archlinux; duża aktualizacja SteamOS może takie pakiety usunąć)'
ZAL_T_INNY_JAK='zainstaluj pakiet „%s” menedżerem pakietów systemu'
ZAL_T_STATUS_OK='zależności (%s): wszystkie na miejscu'
ZAL_T_STATUS_BRAK='zależności (%s): brakuje wymaganych: %s; zalecanych: %s'
ZAL_T_NIC='brak'
ZAL_T_FISH_CEL='menuo-deck: tmux startuje z basha albo fisha. Z inną powłoką logowania tmux (a z nim herdr) nie wystartuje sam przy otwarciu Konsole, a schowek OSC 52 (zaznaczenie w herdr trafia do schowka Decka) nie zadziała; reszta (Konsole, układ pada) działa'
ZAL_T_FISH_NIE_DOMYSLNY_CEL='menuo-deck: fish jest zainstalowany, ale domyślną powłoką jest „%s”. Konsole startuje wtedy tę powłokę, więc tmux (a z nim herdr) nie wystartuje sam, a schowek OSC 52 nie zadziała'
ZAL_T_FISH_NIE_DOMYSLNY_JAK='chsh -s %s (potem otwórz Konsole od nowa)'
ZAL_T_MIKROFON_CEL='dyktowanie (Diktilo; poza zakresem tego instalatora, tylko ostrzeżenie): nie wykryto mikrofonu (arecord -l / pactl list sources short)'
ZAL_T_MIKROFON_JAK='podłącz albo włącz mikrofon (Deck ma wbudowany; w trybie pulpitu sprawdź Ustawienia systemowe › Dźwięk)'

ZAL_T_FISH_I_CHSH=' i chsh -s /usr/bin/fish'
ZAL_T_FISH_NAZWA='fish jako domyślna powłoka'
ZAL_T_MIKROFON_NAZWA='mikrofon'
ZAL_T_PY311_CEL='scalanie configu herdr: instalator czyta i sprawdza TOML modułem tomllib (Python 3.11 albo nowszy)'
ZAL_T_YAML_CEL='herdr-zadania (popup „Zadania z backlogu”): czytanie zadań; bez PyYAML ten jeden popup nie działa'
ZAL_T_PREF_UWAGA='UWAGA'
ZAL_T_PREF_BLAD='BŁĄD'

# --- texts (English; same keys, see jezyk.sh) ---------------------------------------------------------------------
ZAL_E_BRAK='missing: %s — needed for: %s — how to install: %s'
ZAL_E_NAGL_WYMAGANE='Programs required for installation are missing (nothing has been changed):'
ZAL_E_NAGL_ZALECANE='Recommended but not required (installation continues, the listed things will not work):'
ZAL_E_STEAMOS_JAK='SteamOS: sudo steamos-readonly disable && sudo pacman -S --needed %s && sudo steamos-readonly enable (if pacman complains about keys: first sudo pacman-key --init && sudo pacman-key --populate archlinux; a major SteamOS update may remove such packages)'
ZAL_E_INNY_JAK='install the package "%s" with your system package manager'
ZAL_E_STATUS_OK='dependencies (%s): all present'
ZAL_E_STATUS_BRAK='dependencies (%s): missing required: %s; recommended: %s'
ZAL_E_NIC='none'
ZAL_E_FISH_CEL='menuo-deck: tmux starts from bash or fish. With another login shell tmux (and herdr in it) will not start by itself when Konsole opens, and the OSC 52 clipboard (selection in herdr landing in the Deck clipboard) will not work; the rest (Konsole, pad layout) works'
ZAL_E_FISH_NIE_DOMYSLNY_CEL='menuo-deck: fish is installed, but the default shell is "%s". Konsole then starts that shell, so tmux (and herdr in it) will not start by itself, and the OSC 52 clipboard will not work'
ZAL_E_FISH_NIE_DOMYSLNY_JAK='chsh -s %s (then reopen Konsole)'
ZAL_E_MIKROFON_CEL='dictation (Diktilo; outside the scope of this installer, warning only): no microphone detected (arecord -l / pactl list sources short)'
ZAL_E_MIKROFON_JAK='plug in or enable a microphone (the Deck has a built-in one; in desktop mode check System Settings › Audio)'
ZAL_E_FISH_I_CHSH=' and chsh -s /usr/bin/fish'
ZAL_E_FISH_NAZWA='fish as the default shell'
ZAL_E_MIKROFON_NAZWA='microphone'
ZAL_E_PY311_CEL='merging the herdr config: the installer reads and checks TOML with the tomllib module (Python 3.11 or newer)'
ZAL_E_YAML_CEL='herdr-zadania (the "Backlog tasks" popup): reading the tasks; without PyYAML this one popup does not work'
ZAL_E_PREF_UWAGA='WARNING'
ZAL_E_PREF_BLAD='ERROR'

jezyk_wybierz ZAL

msg()  { printf '%s\n' "$*"; }
warn() { printf '%s: %s\n' "$ZAL_T_PREF_UWAGA" "$*" >&2; }
die()  { printf '%s: %s\n' "$ZAL_T_PREF_BLAD" "$*" >&2; exit 1; }

# --- dane: poziom|polecenie|do czego potrzebne|jak (pkg:PAKIET albo txt:TEKST) -----------------------------------
_zal_spec() {
  case $1 in
    konsole-deck) cat <<'EOF'
W|kwriteconfig6|konsole-deck: zapis ustawień Konsole i KWin (Plasma 6 / SteamOS 3.6+)|konsole-deck: writing Konsole and KWin settings (Plasma 6 / SteamOS 3.6+)|pkg:kconfig
W|kreadconfig6|konsole-deck: odczyt reguł KWin (Plasma 6 / SteamOS 3.6+)|konsole-deck: reading KWin rules (Plasma 6 / SteamOS 3.6+)|pkg:kconfig
W|systemctl|konsole-deck: usługi użytkownika konzoleto-uklad i frapo|konsole-deck: user services konzoleto-uklad and frapo|pkg:systemd
W|python3|konsole-deck: układ pada (apply_neptune.py) i demon frapo|konsole-deck: pad layout (apply_neptune.py) and the frapo daemon|pkg:python
R|fc-list|konsole-deck: sprawdzenie czcionki Fantasque Nerd Font (bez niej Konsole użyje zastępczej)|konsole-deck: checking for the Fantasque Nerd Font (without it Konsole falls back to another font)|pkg:fontconfig
R|update-desktop-database|konsole-deck: odświeżenie skrótu Konsole w menu aplikacji|konsole-deck: refreshing the Konsole launcher in the application menu|pkg:desktop-file-utils
EOF
    ;;
    deck) cat <<'EOF'
W|tmux|menuo-deck: lokalna Konsole w tmux i schowek OSC 52|menuo-deck: local Konsole in tmux and the OSC 52 clipboard|pkg:tmux
W|xprop|układ pada: wykrycie trybu gry i bezczynności Steama (restart Steama tylko w bezpiecznej chwili)|pad layout: detecting Game Mode and Steam being idle (Steam is restarted only at a safe moment)|pkg:xorg-xprop
W|xdotool|frapo i skróty pada: wysyłanie klawiszy do Konsole|frapo and pad shortcuts: sending keys to Konsole|pkg:xdotool
W|kwriteconfig6|konsole-deck: zapis ustawień Konsole i KWin (Plasma 6 / SteamOS 3.6+)|konsole-deck: writing Konsole and KWin settings (Plasma 6 / SteamOS 3.6+)|pkg:kconfig
W|kreadconfig6|konsole-deck: odczyt reguł KWin (Plasma 6 / SteamOS 3.6+)|konsole-deck: reading KWin rules (Plasma 6 / SteamOS 3.6+)|pkg:kconfig
W|python3|układ pada (apply_neptune.py) i demon frapo|pad layout (apply_neptune.py) and the frapo daemon|pkg:python
W|systemctl|usługi użytkownika konzoleto-uklad i frapo|user services konzoleto-uklad and frapo|pkg:systemd
R|fc-list|konsole-deck: sprawdzenie czcionki Fantasque Nerd Font (bez niej Konsole użyje zastępczej)|konsole-deck: checking for the Fantasque Nerd Font (without it Konsole falls back to another font)|pkg:fontconfig
R|update-desktop-database|konsole-deck: odświeżenie skrótu Konsole w menu aplikacji|konsole-deck: refreshing the Konsole launcher in the application menu|pkg:desktop-file-utils
EOF
    ;;
    salto) cat <<'EOF'
W|python3|salto: demon przełączania aplikacji (L4/R4)|salto: the app switcher daemon (L4/R4)|pkg:python
W|systemctl|salto: usługa użytkownika|salto: user service|pkg:systemd
W|xprop|salto: lista aplikacji i fokus w trybie gry (gamescope)|salto: the app list and focus in Game Mode (gamescope)|pkg:xorg-xprop
R|xdotool|salto: odkładanie niewidocznego kursora nad główny panel (bez tego przewijanie może trafiać w pasek boczny herdr)|salto: moving the invisible pointer over the main pane (without it scrolling may hit the herdr sidebar)|pkg:xdotool
EOF
    ;;
    rado) cat <<'EOF'
W|python3|rado: demon kółka myszy z lewej gałki|rado: the daemon of the mouse wheel from the left stick|pkg:python
W|systemctl|rado: usługa użytkownika|rado: user service|pkg:systemd
W|xdotool|rado: wysyłanie kółka myszy i klawisza skoku do aplikacji|rado: sending the mouse wheel and the jump key to the app|pkg:xdotool
EOF
    ;;
    host) cat <<'EOF'
W|jq|herdr-menu, herdr-narzedzia, herdr-nowe-okno, herdr-wklej, herdr-rozmowa i inne popupy: czytanie stanu herdr (JSON)|herdr-menu, herdr-narzedzia, herdr-nowe-okno, herdr-wklej, herdr-rozmowa and other popups: reading herdr state (JSON)|pkg:jq
W|tmux|herdr-wklej: awaryjny bufor wklejania|herdr-wklej: fallback paste buffer|pkg:tmux
W|python3|scalanie configu herdr przez install.sh host i skrypty pomocnicze w Pythonie (herdr/lib, herdr-sciagawka)|merging the herdr config in install.sh host and the Python helper scripts (herdr/lib, herdr-sciagawka)|pkg:python
R|herdr|cały herdr/: bez herdr nic nie otworzy popupów (config herdr jest i tak zapisywany)|all of herdr/: without herdr nothing opens the popups (the herdr config is written anyway)|txt:zainstaluj herdr (patrz README, „Maszyna z herdr”)|txt:install herdr (see the README, "Machine with herdr")
R|backlog|herdr-zadania (popup „Zadania z backlogu”) i herdr-nowy-projekt: bez Backlog.md tych dwóch popupów nie będzie|herdr-zadania (the "Backlog tasks" popup) and herdr-nowy-projekt: without Backlog.md these two popups will not exist|txt:npm i -g backlog.md
R|claude|herdr-rozmowa, herdr-skok-odpowiedz, herdr-nomizilo, herdr-kopiilo i herdr-nowy-projekt: popupy czytające rozmowy Claude Code|herdr-rozmowa, herdr-skok-odpowiedz, herdr-nomizilo, herdr-kopiilo and herdr-nowy-projekt: popups that read Claude Code conversations|txt:zainstaluj Claude Code (claude.com/claude-code)|txt:install Claude Code (claude.com/claude-code)
R|systemd-run|herdr-menu i herdr-wyslij: wklejanie z menu, klawisze wysyłane po jego zamknięciu, otwieranie linków i plików|herdr-menu and herdr-wyslij: pasting from the menu, keys sent after it closes, opening links and files|pkg:systemd
R|xdotool|herdr-menu i herdr-wklej: wklejanie z menu i klawisze Konsole, gdy herdr działa na tym samym urządzeniu co Konsole|herdr-menu and herdr-wklej: pasting from the menu and Konsole keys when herdr runs on the same device as Konsole|pkg:xdotool
R|gh|herdr-nowy-projekt: zakładanie repozytorium na GitHubie|herdr-nowy-projekt: creating a GitHub repository|pkg:github-cli
EOF
    ;;
  esac
}

_zal_czy_steamos() { grep -qi '^ID=steamos' "${KONZOLETO_OS_RELEASE:-/etc/os-release}" 2>/dev/null; }   # KONZOLETO_OS_RELEASE: testy

_zal_jak() {   # pkg:X / txt:Y → tekst wskazówki
  case $1 in
    txt:*) printf '%s' "${1#txt:}" ;;
    pkg:*) if _zal_czy_steamos; then printf "$ZAL_T_STEAMOS_JAK" "${1#pkg:}"; else printf "$ZAL_T_INNY_JAK" "${1#pkg:}"; fi ;;
  esac
}

_zal_mikrofon_jest() {
  if command -v arecord >/dev/null 2>&1 && arecord -l 2>/dev/null | grep -q '^card'; then return 0; fi
  if command -v pactl >/dev/null 2>&1 && pactl list sources short 2>/dev/null | grep -qv '\.monitor'; then return 0; fi
  return 1
}

_zal_powloka() {
  local p=${SHELL:-}
  [ -n "$p" ] || p=$(getent passwd "$(id -un 2>/dev/null)" 2>/dev/null | cut -d: -f7) || true
  printf '%s' "${p:-}"
}

# herdr_path — the herdr that konzoleto would start, empty when there is none. SteamOS has no ~/.local/bin in PATH, and
# menuo-deck/start.sh and the herdr-* scripts look for it there by themselves, so looking only in PATH is a false alarm.
herdr_path() {
  command -v herdr 2>/dev/null && return 0
  local f=${KONZOLETO_BIN:-$HOME/.local/bin}/herdr
  [ ! -x "$f" ] || printf '%s\n' "$f"
}

# Wypełnia ZAL_W (wymagane) i ZAL_R (zalecane): wpisy „nazwa|cel|jak”.
_zal_zbierz() {
  ZAL_W=() ZAL_R=()
  local poziom cmd cel cel_en jak jak_en
  while IFS='|' read -r poziom cmd cel cel_en jak jak_en; do
    [ -n "$cmd" ] || continue
    if [ "$KONZOLETO_JEZYK" = en ]; then cel=$cel_en; jak=${jak_en:-$jak}; fi
    command -v "$cmd" >/dev/null 2>&1 && continue
    if [ "$cmd" = herdr ]; then
      [ -z "${ZAL_HERDR_COMES:-}" ] || continue       # this very command is about to download it
      [ -z "$(herdr_path)" ] || continue
    fi
    if [ "$poziom" = W ]; then ZAL_W+=("$cmd|$cel|$(_zal_jak "$jak")"); else ZAL_R+=("$cmd|$cel|$(_zal_jak "$jak")"); fi
  done < <(_zal_spec "$1")
  if [ "$1" = host ] && command -v python3 >/dev/null 2>&1; then
    python3 -I -c 'import tomllib' 2>/dev/null || ZAL_W+=("python3 ≥ 3.11|$ZAL_T_PY311_CEL|$(_zal_jak pkg:python)")
    python3 -I -c 'import yaml' 2>/dev/null || ZAL_R+=("PyYAML|$ZAL_T_YAML_CEL|$(_zal_jak pkg:python-yaml)")
  fi
  if [ "$1" = deck ]; then
    local sh; sh=$(_zal_powloka)
    if [ "$(basename "${sh:-?}")" = bash ]; then :      # bash (the default on SteamOS) starts tmux from ~/.bashrc
    elif ! command -v fish >/dev/null 2>&1; then
      ZAL_R+=("fish|$ZAL_T_FISH_CEL|$(_zal_jak pkg:fish)$ZAL_T_FISH_I_CHSH")
    elif [ "$(basename "${sh:-?}")" != fish ]; then
      ZAL_R+=("$ZAL_T_FISH_NAZWA|$(printf "$ZAL_T_FISH_NIE_DOMYSLNY_CEL" "${sh:-?}")|$(printf "$ZAL_T_FISH_NIE_DOMYSLNY_JAK" "$(command -v fish)")")
    fi
    _zal_mikrofon_jest || ZAL_R+=("$ZAL_T_MIKROFON_NAZWA|$ZAL_T_MIKROFON_CEL|$ZAL_T_MIKROFON_JAK")
  fi
}

_zal_wypisz() {   # $1 nagłówek, reszta: wpisy
  local n=$1 w nazwa cel jak; shift
  printf '%s\n' "$n" >&2
  for w in "$@"; do
    IFS='|' read -r nazwa cel jak <<<"$w"
    printf "  $ZAL_T_BRAK\n" "$nazwa" "$cel" "$jak" >&2
  done
}

# zal_sprawdz PROFIL — cisza, gdy wszystko jest; kod 1, gdy brakuje czegoś wymaganego
zal_sprawdz() {
  [ "${KONZOLETO_BEZ_ZALEZNOSCI:-}" = 1 ] && return 0
  _zal_zbierz "$1"
  [ ${#ZAL_R[@]} -eq 0 ] || _zal_wypisz "$ZAL_T_NAGL_ZALECANE" "${ZAL_R[@]}"
  if [ ${#ZAL_W[@]} -gt 0 ]; then _zal_wypisz "$ZAL_T_NAGL_WYMAGANE" "${ZAL_W[@]}"; return 1; fi
  return 0
}

# zal_status PROFIL — jedna linia na stdout
zal_status() {
  _zal_zbierz "$1"
  if [ ${#ZAL_W[@]} -eq 0 ] && [ ${#ZAL_R[@]} -eq 0 ]; then printf "$ZAL_T_STATUS_OK\n" "$1"; return 0; fi
  local w r
  w=$(for x in ${ZAL_W[@]+"${ZAL_W[@]}"}; do printf '%s, ' "${x%%|*}"; done); w=${w%, }
  r=$(for x in ${ZAL_R[@]+"${ZAL_R[@]}"}; do printf '%s, ' "${x%%|*}"; done); r=${r%, }
  printf "$ZAL_T_STATUS_BRAK\n" "$1" "${w:-$ZAL_T_NIC}" "${r:-$ZAL_T_NIC}"
}
