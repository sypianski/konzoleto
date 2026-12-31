# zgoda.sh — zgoda użytkownika na zmiany w kliencie Steama (TASK-16, decyzja usera z 29 XI 2026). Do `source`.
#   . "$REPO/wspolne/zgoda.sh"; zgoda_tak debug && …
#
# Trzy osobne zgody (klucze):
#   debug    zdalne debugowanie CEF Steama: flaga ~/.local/share/Steam/.cef-enable-remote-debugging, Steam od następnego
#            startu nasłuchuje na 127.0.0.1:8080; potrzebne demonowi frapo (stuknięcie ≡ = klawiatura ekranowa) i demonowi
#            salto (daemons/salto: po przełączeniu aplikacji mówi interfejsowi Steama, która jest na wierzchu; sam czyta
#            ten plik zgody i bez „debug=tak” nie łączy się z CEF)
#   latki    łatki plików klienta Steama (apply_neptune.py: klawisz „Wklej”, ≡ chowa klawiaturę, D-pad = strzałki,
#            klawiatura u góry); kopie *.konsole-bak obok łatanych plików
#   restart  automatyczny restart Steama przez usługę konzoleto-uklad, gdy w trybie gry nic nie jest otwarte
#
# Stan: plik ~/.config/konzoleto/zgoda-steam (linie `klucz=tak|nie`; brak linii = brak decyzji = NIE).
# Zgoda zdobywana:
#   - w terminalu: pytanie y/N z opisem zmian (zgoda_pytaj; tylko gdy brak decyzji),
#   - bez terminala (Butiko): zmienna KONZOLETO_STEAM_ZGODA=debug,latki,restart (wszystko | nie) albo zapisany plik,
#   - `bash install.sh steam-zgoda [klucz=tak|nie …]`: pokazuje stan, pozwala nadać i cofnąć (zgoda_polecenie).
# Domyślnie (brak zgody) żadna z trzech rzeczy nie jest robiona.
# Migration (zgoda_migruj): an existing konzoleto installation that already patched the Steam client (*.konsole-bak) and has
# no consent file (older than TASK-16) is taken as consent to all three, so that an update turns nothing off. The debugging
# flag alone is no evidence: Decky Loader and others create the same file. Backups left by an earlier, uninstalled
# konzoleto are none either (ZGODA_ASK, written by zgoda_new_install when the installer finds no installation).
#
# Zmienne dla testów: KONZOLETO_STEAM_DIR (katalog Steama), XDG_CONFIG_HOME, XDG_STATE_HOME.
# Funkcje czytające (zgoda_stan, zgoda_tak, zgoda_pokaz) niczego nie zapisują — używa ich też doctor (tylko odczyt).

. "$(dirname "${BASH_SOURCE[0]}")/jezyk.sh"

ZGODA_PLIK=${XDG_CONFIG_HOME:-$HOME/.config}/konzoleto/zgoda-steam
ZGODA_KLUCZE="debug latki restart"
ZGODA_STEAM=${KONZOLETO_STEAM_DIR:-$HOME/.local/share/Steam}
ZGODA_FLAGA=$ZGODA_STEAM/.cef-enable-remote-debugging
# znacznik „flagę założył konzoleto” (uninstall i cofnięcie zgody usuwają flagę tylko wtedy; frapo i salto używają tej samej flagi)
ZGODA_FLAGA_NASZA=${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/konsole-deck/cef-flaga

# marker: this installation started from scratch, so nothing found in Steam counts as consent
ZGODA_ASK=${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/konsole-deck/consent-required

# --- teksty (PL w ZGO_T_*, EN w ZGO_E_*; wybór języka: jezyk.sh) -----------------------------------------------------------
ZGO_T_N_DEBUG='zdalne debugowanie CEF Steama'
ZGO_T_N_LATKI='łatki klienta Steama'
ZGO_T_N_RESTART='automatyczny restart Steama'
ZGO_T_OPIS_DEBUG='  Co się zmieni: plik ~/.local/share/Steam/.cef-enable-remote-debugging; od następnego startu Steam nasłuchuje
  na 127.0.0.1:8080 (tylko lokalnie). Po co: demon frapo otwiera klawiaturę ekranową stuknięciem ≡ w Konsole, a demon
  salto (jeśli jest zainstalowany) po przełączeniu aplikacji L4/R4 mówi interfejsowi Steama, która jest na wierzchu, i
  pilnuje, żeby klawiatura ekranowa trafiała do niej (dodatki w pamięci interfejsu, znikają z jego przeładowaniem).
  Ryzyko: każdy program uruchomiony na Decku może przez ten port sterować interfejsem Steama.
  Cofnięcie: bash install.sh steam-zgoda (odpowiedz „n”) albo odinstalowanie — usuwa flagę (jeśli założył ją konzoleto)
  i wyłącza frapo; salto przestaje łączyć się ze Steamem od razu.'
ZGO_T_OPIS_LATKI='  Co się zmieni: pliki klienta Steama w ~/.local/share/Steam — controller_base/basicui_neptune.vdf i basicui_gamepad.vdf
  (≡ chowa klawiaturę ekranową, D-pad = strzałki), steamui/sp.js albo chunk~*.js (klawisz „Wklej” = Ctrl+Shift+V) i
  ustawienie pozycji klawiatury (u góry) w localconfig.vdf. Kopie oryginałów: *.konsole-bak obok plików.
  Aktualizacja klienta Steama cofa łatki co kilka tygodni; konzoleto to wykrywa i nakłada je ponownie przy wgraniu układu.
  Cofnięcie: odinstalowanie przywraca pliki z kopii (przy zamkniętym Steamie).'
ZGO_T_OPIS_RESTART='  Co się zmieni: usługa konzoleto-uklad sama restartuje Steama, gdy jest nowy układ pada albo łatki do nałożenia, a w
  trybie gry nic nie jest otwarte (ok. pół minuty bezczynności); przed restartem powiadomienie. Restart zamyka Steama na
  kilkanaście sekund (czarny ekran). Bez zgody układ czeka, a wgrywasz go sam: bash ~/.config/konsole-deck/steam-input/uklad.sh teraz.
  Cofnięcie: bash install.sh steam-zgoda (odpowiedz „n”).'
ZGO_T_PYTANIE='Zgoda na: %s? [y/N] '
ZGO_T_NAGLOWEK='Zmiany w kliencie Steama (opcjonalne, każda za osobną zgodą; stan w %s):'
ZGO_T_LINIA='  %-32s %s'
ZGO_T_W_TAK='tak'
ZGO_T_W_NIE='nie'
ZGO_T_W_BRAK='brak decyzji (= nie)'
ZGO_T_MIGRACJA='Zgoda na zmiany w Steamie: na tym Decku konzoleto już wcześniej je zrobił (są kopie *.konsole-bak), więc przyjmuję zgodę na wszystkie trzy (zapisana w %s). Zmienisz ją: bash %s/install.sh steam-zgoda'
ZGO_T_BEZ_ZGODY='Bez zgody na zmiany w Steamie nie działa:'
ZGO_T_BRAK_DEBUG='  - stuknięcie ≡ w Konsole nie otwiera klawiatury ekranowej (frapo wyłączony; klawiatura: Steam + X); salto po przełączeniu aplikacji nie mówi Steamowi, która jest na wierzchu'
ZGO_T_BRAK_LATKI='  - klawiatura ekranowa bez klawisza „Wklej”, ≡ jej nie chowa, D-pad przesuwa zaznaczenie zamiast strzałek'
ZGO_T_BRAK_RESTART='  - nowy układ pada czeka, aż wgrasz go sam: bash ~/.config/konsole-deck/steam-input/uklad.sh teraz (restartuje Steama)'
ZGO_T_JAK_DAC='Zgodę dasz albo cofniesz: bash %s/install.sh steam-zgoda (bez terminala: KONZOLETO_STEAM_ZGODA=debug,latki,restart).'
ZGO_T_ZMIEN='  Zmienić? t = tak, n = nie, Enter = bez zmian: '
ZGO_T_ZAPISANO='Zapisano: %s = %s'
ZGO_T_NIEZNANY='Nieznany wpis: %s (klucze: debug, latki, restart; wartości: tak, nie)'
ZGO_T_BEZ_TERMINALA='Bez terminala zmieniasz zgodę argumentami, np.: bash %s/install.sh steam-zgoda debug=tak latki=nie restart=nie'
ZGO_T_FLAGA_ZALOZONA='Zdalne debugowanie Steama włączone (flaga %s) — działa od następnego startu Steama.'
ZGO_T_FLAGA_USUNIETA='Zdalne debugowanie Steama: flaga usunięta (%s) — port zamknie się przy następnym starcie Steama.'
ZGO_T_FLAGA_CUDZA='Flaga zdalnego debugowania (%s) nie pochodzi od konzoleto (założył ją inny program) — zostawiam ją.'
ZGO_T_LATKI_NIE='Łatki już nałożone zostają do aktualizacji klienta Steama albo odinstalowania (przywraca kopie); nowe nie będą nakładane.'
ZGO_E_N_DEBUG='Steam CEF remote debugging'
ZGO_E_N_LATKI='Steam client patches'
ZGO_E_N_RESTART='automatic Steam restart'
ZGO_E_OPIS_DEBUG='  What changes: the file ~/.local/share/Steam/.cef-enable-remote-debugging; from its next start Steam listens on
  127.0.0.1:8080 (local only). Why: the frapo daemon opens the on-screen keyboard with a tap of ≡ in Konsole, and the
  salto daemon (if installed) tells the Steam interface which app is on top after switching with L4/R4 and makes sure
  the on-screen keyboard lands in it (additions kept in the memory of the interface, gone when it reloads).
  Risk: any program running on the Deck can control the Steam interface through this port.
  To undo: bash install.sh steam-zgoda (answer "n") or uninstall — removes the flag (if konzoleto created it) and
  disables frapo; salto stops talking to Steam at once.'
ZGO_E_OPIS_LATKI='  What changes: Steam client files in ~/.local/share/Steam — controller_base/basicui_neptune.vdf and basicui_gamepad.vdf
  (≡ hides the on-screen keyboard, D-pad = arrows), steamui/sp.js or chunk~*.js (a "Paste" key = Ctrl+Shift+V) and the
  keyboard position setting (top) in localconfig.vdf. Backups of the originals: *.konsole-bak next to the files.
  A Steam client update reverts the patches every few weeks; konzoleto detects it and reapplies them with the layout.
  To undo: uninstalling restores the files from the backups (with Steam closed).'
ZGO_E_OPIS_RESTART='  What changes: the konzoleto-uklad service restarts Steam by itself when there is a new pad layout or patches to apply
  and nothing is open in Game Mode (about half a minute of idleness); a notification comes first. The restart closes
  Steam for a dozen seconds or so (black screen). Without consent the layout waits until you apply it yourself:
  bash ~/.config/konsole-deck/steam-input/uklad.sh teraz.
  To undo: bash install.sh steam-zgoda (answer "n").'
ZGO_E_PYTANIE='Allow: %s? [y/N] '
ZGO_E_NAGLOWEK='Changes to the Steam client (optional, each needs its own consent; state in %s):'
ZGO_E_LINIA='  %-32s %s'
ZGO_E_W_TAK='yes'
ZGO_E_W_NIE='no'
ZGO_E_W_BRAK='not decided (= no)'
ZGO_E_MIGRACJA='Consent to Steam changes: konzoleto already made them on this Deck before (there are *.konsole-bak backups), so I take it as consent to all three (saved in %s). To change it: bash %s/install.sh steam-zgoda'
ZGO_E_BEZ_ZGODY='Without consent to Steam changes, this does not work:'
ZGO_E_BRAK_DEBUG='  - a tap of ≡ in Konsole does not open the on-screen keyboard (frapo disabled; keyboard: Steam + X); salto does not tell Steam which app is on top after a switch'
ZGO_E_BRAK_LATKI='  - the on-screen keyboard has no "Paste" key, ≡ does not hide it, the D-pad moves the selection instead of arrows'
ZGO_E_BRAK_RESTART='  - a new pad layout waits until you apply it yourself: bash ~/.config/konsole-deck/steam-input/uklad.sh teraz (restarts Steam)'
ZGO_E_JAK_DAC='To give or withdraw consent: bash %s/install.sh steam-zgoda (without a terminal: KONZOLETO_STEAM_ZGODA=debug,latki,restart).'
ZGO_E_ZMIEN='  Change? t/y = yes, n = no, Enter = keep: '
ZGO_E_ZAPISANO='Saved: %s = %s'
ZGO_E_NIEZNANY='Unknown entry: %s (keys: debug, latki, restart; values: tak, nie)'
ZGO_E_BEZ_TERMINALA='Without a terminal, change the consent with arguments, e.g.: bash %s/install.sh steam-zgoda debug=tak latki=nie restart=nie'
ZGO_E_FLAGA_ZALOZONA='Steam remote debugging enabled (flag %s) — takes effect at the next Steam start.'
ZGO_E_FLAGA_USUNIETA='Steam remote debugging: flag removed (%s) — the port closes at the next Steam start.'
ZGO_E_FLAGA_CUDZA='The remote debugging flag (%s) was not created by konzoleto (another program made it) — leaving it.'
ZGO_E_LATKI_NIE='Patches already applied stay until a Steam client update or uninstall (restores the backups); no new ones will be applied.'
jezyk_wybierz ZGO

_zgoda_nazwa() { case $1 in debug) printf '%s' "$ZGO_T_N_DEBUG" ;; latki) printf '%s' "$ZGO_T_N_LATKI" ;; restart) printf '%s' "$ZGO_T_N_RESTART" ;; esac; }
_zgoda_opis()  { case $1 in debug) printf '%s' "$ZGO_T_OPIS_DEBUG" ;; latki) printf '%s' "$ZGO_T_OPIS_LATKI" ;; restart) printf '%s' "$ZGO_T_OPIS_RESTART" ;; esac; }
_zgoda_slowo() { case $1 in tak) printf '%s' "$ZGO_T_W_TAK" ;; nie) printf '%s' "$ZGO_T_W_NIE" ;; *) printf '%s' "$ZGO_T_W_BRAK" ;; esac; }

# zgoda z KONZOLETO_STEAM_ZGODA: tak | nie | (pusto, gdy zmienna nic o kluczu nie mówi)
_zgoda_env() {
  local v=",${KONZOLETO_STEAM_ZGODA:-},"
  v=${v// /}
  case $v in
    *",$1,"*|*,wszystko,*|*,all,*) echo tak ;;
    *,nie,*|*,none,*|*,nic,*)       echo nie ;;
  esac
}

# wartość KLUCZA z pliku (ostatnia linia wygrywa); sam bash, bez zewnętrznych poleceń (doctor ma okrojony PATH)
_zgoda_z_pliku() {
  local l v=""
  [ -r "$ZGODA_PLIK" ] || return 0
  while IFS= read -r l || [ -n "$l" ]; do case $l in "$1="*) v=${l#*=} ;; esac; done < "$ZGODA_PLIK"
  printf '%s' "${v//[[:space:]]/}"
}

# zgoda_stan KLUCZ → tak | nie | brak (zmienna wygrywa z plikiem)
zgoda_stan() {
  local v
  v=$(_zgoda_env "$1")
  [ -n "$v" ] || v=$(_zgoda_z_pliku "$1")
  case $v in tak|nie) echo "$v" ;; *) echo brak ;; esac
}
zgoda_tak() { [ "$(zgoda_stan "$1")" = tak ]; }

# zgoda_zapisz KLUCZ tak|nie
zgoda_zapisz() {
  local inne=""
  mkdir -p "$(dirname "$ZGODA_PLIK")"
  [ -f "$ZGODA_PLIK" ] && inne=$(grep -v "^$1=" "$ZGODA_PLIK" | grep -v '^#' || true)
  {
    echo "# konzoleto: zgoda na zmiany w kliencie Steama (tak | nie). Zmiana: bash install.sh steam-zgoda"
    [ -z "$inne" ] || printf '%s\n' "$inne"
    echo "$1=$2"
  } > "$ZGODA_PLIK.tmp" && mv -f "$ZGODA_PLIK.tmp" "$ZGODA_PLIK"
}

# zgoda_new_install — called by the installer before it puts its first file in place
zgoda_new_install() {
  [ ! -f "${ZGODA_ASK%/*}/pliki" ] || return 0
  mkdir -p "${ZGODA_ASK%/*}"; touch "$ZGODA_ASK"
}

# Traces of an earlier installation that only konzoleto leaves: copies of the patched client files
_zgoda_slady() {
  [ ! -e "$ZGODA_ASK" ] || return 1
  local f
  for f in "$ZGODA_STEAM"/controller_base/*.konsole-bak "$ZGODA_STEAM"/steamui/*.konsole-bak; do [ -e "$f" ] && return 0; done
  return 1
}

# zgoda_migruj REPO — instalacja sprzed TASK-16 (brak pliku zgody, są ślady): zgoda na wszystko, z komunikatem
zgoda_migruj() {
  [ -f "$ZGODA_PLIK" ] && return 0
  # decisions recorded under the former name (wspolne/migrate.sh has not moved them) are decisions: never grant over them
  local former=${XDG_CONFIG_HOME:-$HOME/.config}/konsoleto/zgoda-steam
  if [ -e "$former" ] || [ -L "$former" ]; then
    { mkdir -p "$(dirname "$ZGODA_PLIK")" && cp "$former" "$ZGODA_PLIK"; } || true
    return 0
  fi
  _zgoda_slady || return 0
  local k
  for k in $ZGODA_KLUCZE; do zgoda_zapisz "$k" tak; done
  printf "$ZGO_T_MIGRACJA\n" "$ZGODA_PLIK" "$1"
}

# zgoda_pytaj KLUCZ — w terminalu pyta, gdy brak decyzji; zmienna KONZOLETO_STEAM_ZGODA zapisuje się do pliku
zgoda_pytaj() {
  local k=$1 v o=""
  v=$(_zgoda_env "$k")
  if [ -n "$v" ]; then
    [ "$(_zgoda_z_pliku "$k")" = "$v" ] || zgoda_zapisz "$k" "$v"
    return 0
  fi
  [ "$(zgoda_stan "$k")" = brak ] || return 0
  [ -t 0 ] && [ -t 1 ] || return 0
  echo
  printf '%s\n' "$(_zgoda_opis "$k")"
  read -r -p "$(printf "$ZGO_T_PYTANIE" "$(_zgoda_nazwa "$k")")" o || o=""
  case ${o,,} in y|yes|t|tak) zgoda_zapisz "$k" tak ;; *) zgoda_zapisz "$k" nie ;; esac
}

# zgoda_uzyskaj REPO — instalator: migracja, potem każda zgoda (zmienna, pytanie w terminalu albo nic)
zgoda_uzyskaj() {
  local k
  zgoda_migruj "$1"
  for k in $ZGODA_KLUCZE; do zgoda_pytaj "$k"; done
}

zgoda_pokaz() {
  local k
  printf "$ZGO_T_NAGLOWEK\n" "$ZGODA_PLIK"
  for k in $ZGODA_KLUCZE; do printf "$ZGO_T_LINIA\n" "$(_zgoda_nazwa "$k"):" "$(_zgoda_slowo "$(zgoda_stan "$k")")"; done
}

# zgoda_krotko → „debug=tak latki=brak restart=nie” (status)
zgoda_krotko() {
  local k o=""
  for k in $ZGODA_KLUCZE; do o+="$k=$(zgoda_stan "$k") "; done
  printf '%s' "${o% }"
}

# zgoda_braki REPO — komunikat końcowy instalatora: co nie działa przez brak zgody i jak ją dać (cisza, gdy wszystko tak)
zgoda_braki() {
  local k b=()
  for k in $ZGODA_KLUCZE; do
    zgoda_tak "$k" && continue
    case $k in debug) b+=("$ZGO_T_BRAK_DEBUG") ;; latki) b+=("$ZGO_T_BRAK_LATKI") ;; restart) b+=("$ZGO_T_BRAK_RESTART") ;; esac
  done
  [ ${#b[@]} -gt 0 ] || return 0
  echo "$ZGO_T_BEZ_ZGODY"
  printf '%s\n' "${b[@]}"
  printf "$ZGO_T_JAK_DAC\n" "$1"
}

# --- skutki zgody na debugowanie (instalator, steam-zgoda, uninstall) --------------------------------------------------------
_zgoda_systemctl() {
  export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
  systemctl --user "$@" 2>/dev/null || true
}

# zgoda_flaga_zaloz — sama flaga (tylko gdy jest Steam; znacznik „nasza”, gdy to my ją zakładamy). Woła ją też instalator
# demona salto (wspolne/daemon.sh), zawsze po sprawdzeniu zgody „debug”.
zgoda_flaga_zaloz() {
  if [ -d "$ZGODA_STEAM" ] && [ ! -e "$ZGODA_FLAGA" ]; then
    touch "$ZGODA_FLAGA"
    mkdir -p "$(dirname "$ZGODA_FLAGA_NASZA")"; touch "$ZGODA_FLAGA_NASZA"
    printf "$ZGO_T_FLAGA_ZALOZONA\n" "$ZGODA_FLAGA"
  fi
}

# flaga + frapo włączony, jeśli jest zainstalowany
zgoda_debug_wlacz() {
  zgoda_flaga_zaloz
  if [ -f "$HOME/.config/systemd/user/frapo.service" ]; then
    _zgoda_systemctl daemon-reload
    _zgoda_systemctl enable frapo.service
    _zgoda_systemctl restart frapo.service
  fi
}

# frapo wyłączony; flaga usunięta tylko wtedy, gdy założył ją konzoleto
zgoda_debug_wylacz() {
  _zgoda_systemctl disable --now frapo.service
  if [ -f "$ZGODA_FLAGA_NASZA" ]; then
    rm -f "$ZGODA_FLAGA" "$ZGODA_FLAGA_NASZA"
    printf "$ZGO_T_FLAGA_USUNIETA\n" "$ZGODA_FLAGA"
  elif [ -e "$ZGODA_FLAGA" ] && [ "${1:-}" = gadaj ]; then
    printf "$ZGO_T_FLAGA_CUDZA\n" "$ZGODA_FLAGA"
  fi
}

# zgoda_polecenie REPO [klucz=tak|nie …] — `bash install.sh steam-zgoda`: stan, zmiana, skutki od razu tam, gdzie się da
zgoda_polecenie() {
  local repo=$1 a k v o zmiany=() przed
  shift
  for a in "$@"; do
    k=${a%%=*} v=${a#*=}
    case " $ZGODA_KLUCZE " in *" $k "*) ;; *) printf "$ZGO_T_NIEZNANY\n" "$a" >&2; return 2 ;; esac
    case $v in tak|yes|t|y) v=tak ;; nie|no|n) v=nie ;; *) printf "$ZGO_T_NIEZNANY\n" "$a" >&2; return 2 ;; esac
    zmiany+=("$k=$v")
  done
  zgoda_pokaz
  if [ ${#zmiany[@]} -eq 0 ]; then
    if [ -t 0 ] && [ -t 1 ]; then
      for k in $ZGODA_KLUCZE; do
        echo
        printf '%s — %s\n' "$(_zgoda_nazwa "$k")" "$(_zgoda_slowo "$(zgoda_stan "$k")")"
        printf '%s\n' "$(_zgoda_opis "$k")"
        o=""; read -r -p "$ZGO_T_ZMIEN" o || o=""
        case ${o,,} in y|yes|t|tak) zmiany+=("$k=tak") ;; n|no|nie) zmiany+=("$k=nie") ;; esac
      done
    else
      printf "$ZGO_T_BEZ_TERMINALA\n" "$repo"
      return 0
    fi
  fi
  for a in "${zmiany[@]}"; do
    k=${a%%=*} v=${a#*=}
    przed=$(zgoda_stan "$k")
    zgoda_zapisz "$k" "$v"
    printf "$ZGO_T_ZAPISANO\n" "$(_zgoda_nazwa "$k")" "$(_zgoda_slowo "$v")"
    case $k:$v in
      debug:tak) zgoda_debug_wlacz ;;
      debug:nie) zgoda_debug_wylacz gadaj ;;
      latki:nie) [ "$przed" != tak ] || echo "$ZGO_T_LATKI_NIE" ;;
    esac
  done
  # łatki do nałożenia albo układ czekający na restart: uklad.sh sam zdecyduje (z nową zgodą) i uzbroi usługę
  if [ -d "$ZGODA_STEAM" ] && [ -f "$repo/konsole-deck/steam-input/uklad.sh" ] && [ ${#zmiany[@]} -gt 0 ]; then
    bash "$repo/konsole-deck/steam-input/uklad.sh" po-aktualizacji || true
  fi
}
