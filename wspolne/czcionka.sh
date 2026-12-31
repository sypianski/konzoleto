# czcionka.sh — czcionka „FantasqueSansM Nerd Font Mono” dla Konsole Deck (TASK-21). Do `source` z konsole-deck/install.sh
# (krok „czcionka”), z install.sh (cel `czcionka`), z konsole-deck/uninstall.sh i z doctor.sh (tylko funkcje czytające).
#
# Czcionka jest na licencji SIL OFL 1.1 (Fantasque Sans Mono spatchowana przez Nerd Fonts), która zezwala na pobieranie
# i redystrybucję, ale repo jej NIE zawiera: instalator pobiera przypiętą paczkę z wydań Nerd Fonts (konsole-deck/CZCIONKA_PRZYPIETA:
# wersja, URL, SHA256) tylko za zgodą, sprawdza sumę PRZED rozpakowaniem, rozpakowuje wyłącznie wymienione pliki Mono i dokumenty
# (OFL.txt, README.md z tabelą licencji zestawów ikon) do ~/.local/share/fonts/konzoleto/ i robi `fc-cache -f`.
# Pliki idą przez wspolne/kopia.sh (KOMPONENT=czcionka): uninstall usuwa tylko to, co wgrał instalator. Cudzego pliku
# o tej samej nazwie nie nadpisujemy (pomijamy go i mówimy o tym).
#
# Zgoda: KONZOLETO_CZCIONKA=1 (pobierz bez pytania) | 0 (odmowa); inaczej pytanie [y/N] w terminalu
# (KONZOLETO_INTERAKTYWNIE=1 czyta odpowiedź ze stdin także bez terminala); bez terminala i bez zmiennej = brak zgody.
# Zmienna dla testów: KONZOLETO_CZCIONKA_PRZYPIETA (plik wersji zamiast konsole-deck/CZCIONKA_PRZYPIETA).
#
# Funkcje: czc_stan (wgrana | systemowa | brak | nd), czc_zapewnij (za zgodą), czc_odinstaluj.

CZC_REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
. "$CZC_REPO/wspolne/jezyk.sh"

# nazwa rodziny w profilu Konsole (konsole-deck/Deck.profile; test pilnuje zgodności)
CZC_FONT="FantasqueSansM Nerd Font Mono"

# --- teksty (PL w CZC_T_*, EN w CZC_E_*; wybór języka: jezyk.sh) -------------------------------------------------------
CZC_T_PREF_BLAD='BŁĄD'
CZC_T_PREF_UWAGA='UWAGA'
CZC_T_TYTUL='Czcionka %s: Nerd Fonts %s, paczka %s'
CZC_T_SKAD='  skąd:  %s'
CZC_T_DOKAD='  dokąd: %s (tylko pliki .ttf wariantu Mono i dokumenty licencji; „install.sh czcionka --uninstall” usuwa wyłącznie je)'
CZC_T_SUMA='  suma SHA256 (sprawdzana PRZED rozpakowaniem): %s'
CZC_T_LICENCJA='  licencja: SIL Open Font License 1.1 (Fantasque Sans Mono, J. Belluz, z łatkami Nerd Fonts) — zezwala na pobieranie i redystrybucję. konzoleto czcionki nie zawiera, tylko ją pobiera, a plik licencji kładzie obok.'
CZC_T_BRAK_PLIKU='brak pliku wersji czcionki %s'
CZC_T_ZLY_PLIK='plik %s nie ma WERSJA, URL, PLIKI albo ma niedozwoloną nazwę pliku'
CZC_T_BRAK_SUMY='brak zweryfikowanej sumy SHA256 w %s (wpis SHA256 pusty albo DO_UZUPELNIENIA) — nic nie pobieram'
CZC_T_PYTANIE='Pobrać i wgrać czcionkę %s (ok. 2,6 MB)? [y/N] '
CZC_T_ODMOWA='Bez zgody nic nie pobieram.'
CZC_T_BEZ_CZCIONKI='Bez czcionki %s Konsole użyje zastępczej: układ i szerokości znaków mogą wyglądać inaczej, a ikony Nerd Font — jak puste kwadraty. Doinstalujesz ją w każdej chwili:  bash %s/install.sh czcionka   (zgoda bez pytania: KONZOLETO_CZCIONKA=1).'
CZC_T_POBIERAM='Pobieram %s …'
CZC_T_BRAK_PROGRAMU='brakuje programu %s (potrzebny do pobrania czcionki)'
CZC_T_BLAD_POBRANIA='pobieranie się nie udało (%s) — nic nie wgrano'
CZC_T_ZLA_SUMA='suma SHA256 pobranego pliku się nie zgadza (oczekiwana %s, jest %s) — plik usunięty, nic nie rozpakowano ani nie wgrano'
CZC_T_SUMA_OK='Suma SHA256 się zgadza.'
CZC_T_BLAD_ROZPAKOWANIA='nie udało się rozpakować paczki albo brakuje w niej pliku %s — nic nie wgrano'
CZC_T_CUDZY='  pomijam %s: w tym miejscu leży plik, którego nie wgrał konzoleto (nie nadpisuję go).'
CZC_T_WGRANO='Wgrano czcionkę %s w %s.'
CZC_T_RESTART='Uruchom Konsole od nowa (zamknij wszystkie jej okna), żeby użyła czcionki.'
CZC_T_NIE_WIDAC='fontconfig nadal nie widzi czcionki %s (jeśli pliki w %s są cudze albo uszkodzone, usuń je i powtórz; jeśli to tylko pamięć podręczna: fc-cache -f).'
CZC_T_JUZ_WGRANA='Czcionka %s jest już wgrana przez konzoleto — nic do zrobienia.'
CZC_T_JUZ_SYSTEMOWA='Czcionka %s już jest w systemie (nie z konzoleto) — nic do zrobienia.'
CZC_T_BRAK_FCLIST='Brak fc-list (fontconfig) — nie wiem, czy czcionka %s jest zainstalowana, więc nic z nią nie robię.'
CZC_T_ODINSTALOWANA='Czcionka usunięta: skasowałem tylko pliki, które wgrał instalator (cudzych w tym katalogu nie ruszam).'
CZC_T_NIE_BYLO='Konzoleto nie wgrało żadnej czcionki — nie mam czego usuwać.'
CZC_T_NIEZNANA_OPCJA='nieznana opcja: %s (dozwolone: --uninstall)'

CZC_E_PREF_BLAD='ERROR'
CZC_E_PREF_UWAGA='WARNING'
CZC_E_TYTUL='Font %s: Nerd Fonts %s, package %s'
CZC_E_SKAD='  from:  %s'
CZC_E_DOKAD='  to:    %s (only the .ttf files of the Mono variant and the licence documents; "install.sh czcionka --uninstall" removes only these)'
CZC_E_SUMA='  SHA256 checksum (verified BEFORE unpacking): %s'
CZC_E_LICENCJA='  licence: SIL Open Font License 1.1 (Fantasque Sans Mono by J. Belluz, patched by Nerd Fonts) — it allows downloading and redistribution. konzoleto does not contain the font, it only downloads it and puts the licence file next to it.'
CZC_E_BRAK_PLIKU='font version file %s is missing'
CZC_E_ZLY_PLIK='file %s has no WERSJA, URL or PLIKI, or contains a disallowed file name'
CZC_E_BRAK_SUMY='no verified SHA256 checksum in %s (the SHA256 entry is empty or DO_UZUPELNIENIA) — downloading nothing'
CZC_E_PYTANIE='Download and install the font %s (about 2.6 MB)? [y/N] '
CZC_E_ODMOWA='No consent, so I download nothing.'
CZC_E_BEZ_CZCIONKI='Without the font %s Konsole will use a fallback: the layout and character widths may look different, and Nerd Font icons as empty boxes. You can add it at any time:  bash %s/install.sh czcionka   (consent without asking: KONZOLETO_CZCIONKA=1).'
CZC_E_POBIERAM='Downloading %s …'
CZC_E_BRAK_PROGRAMU='the program %s is missing (needed to download the font)'
CZC_E_BLAD_POBRANIA='download failed (%s) — nothing installed'
CZC_E_ZLA_SUMA='the SHA256 checksum of the downloaded file does not match (expected %s, got %s) — file deleted, nothing unpacked or installed'
CZC_E_SUMA_OK='SHA256 checksum matches.'
CZC_E_BLAD_ROZPAKOWANIA='could not unpack the package, or it lacks the file %s — nothing installed'
CZC_E_CUDZY='  skipping %s: a file that konzoleto did not install is in that place (not overwriting it).'
CZC_E_WGRANO='Installed the font %s in %s.'
CZC_E_RESTART='Restart Konsole (close all its windows) so that it uses the font.'
CZC_E_NIE_WIDAC='fontconfig still does not see the font %s (if the files in %s are not ours or are damaged, delete them and repeat; if it is only the cache: fc-cache -f).'
CZC_E_JUZ_WGRANA='The font %s is already installed by konzoleto — nothing to do.'
CZC_E_JUZ_SYSTEMOWA='The font %s is already in the system (not from konzoleto) — nothing to do.'
CZC_E_BRAK_FCLIST='fc-list (fontconfig) is missing — I cannot tell whether the font %s is installed, so I leave it alone.'
CZC_E_ODINSTALOWANA='Font removed: I deleted only the files the installer put there (other files in that directory are untouched).'
CZC_E_NIE_BYLO='konzoleto has not installed any font — nothing to remove.'
CZC_E_NIEZNANA_OPCJA='unknown option: %s (allowed: --uninstall)'
jezyk_wybierz CZC

# --- ścieżki i odczyt (tylko odczyt; używa też doctor) ---------------------------------------------------------------------
_czc_przypieta() { printf '%s' "${KONZOLETO_CZCIONKA_PRZYPIETA:-$CZC_REPO/konsole-deck/CZCIONKA_PRZYPIETA}"; }
czc_katalog()    { printf '%s' "$HOME/.local/share/fonts/konzoleto"; }
_czc_stan_plik() { printf '%s' "${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/czcionka/pliki"; }
_czc_klucz()     { sed -n "s/^$1=//p" "$2" 2>/dev/null | head -1 | tr -d '[:space:]'; }
_czc_blad()      { printf '%s: %s\n' "$CZC_T_PREF_BLAD" "$*" >&2; }
_czc_uwaga()     { printf '%s: %s\n' "$CZC_T_PREF_UWAGA" "$*" >&2; }

# czy konzoleto wgrało jakiś plik czcionki (wpis w stanie kopia.sh)
czc_nasza_jest() { grep -qE '/fonts/konzoleto/[^/]+\.ttf$' "$(_czc_stan_plik)" 2>/dev/null; }

# czc_stan → wgrana (jest i wgrało ją konzoleto) | systemowa (jest, skądinąd) | brak | nd (nie ma fc-list)
czc_stan() {
  local lista
  command -v fc-list >/dev/null 2>&1 || { printf nd; return 0; }
  lista=$(fc-list : family 2>/dev/null | tr ',' '\n') || lista=""
  if grep -qxF "$CZC_FONT" <<<"$lista"; then
    if czc_nasza_jest; then printf wgrana; else printf systemowa; fi
  else
    printf brak
  fi
}

# --- zgoda ---------------------------------------------------------------------------------------------------------------
_czc_zgoda() {
  case ${KONZOLETO_CZCIONKA:-} in 1) return 0 ;; 0) return 1 ;; esac
  if [ "${KONZOLETO_INTERAKTYWNIE:-}" = 1 ] || { [ -t 0 ] && [ -t 1 ]; }; then
    local o=""
    printf "$CZC_T_PYTANIE" "$CZC_FONT"
    IFS= read -r o || o=""
    case ${o,,} in y|yes|t|tak) return 0 ;; esac
  fi
  return 1
}

# --- pobranie i wgranie ----------------------------------------------------------------------------------------------------
# czc_wgraj — kod 0 = pliki wgrane (albo już były), 1 = nic nie zrobiono (komunikat już poszedł na stderr)
czc_wgraj() {
  local plik wersja url sha pliki dok tmpd got f p
  plik=$(_czc_przypieta)
  [ -f "$plik" ] || { _czc_blad "$(printf "$CZC_T_BRAK_PLIKU" "$plik")"; return 1; }
  wersja=$(_czc_klucz WERSJA "$plik"); url=$(_czc_klucz URL "$plik"); sha=$(_czc_klucz SHA256 "$plik")
  pliki=$(_czc_klucz PLIKI "$plik"); dok=$(_czc_klucz DOKUMENTY "$plik")
  [ -n "$wersja" ] && [ -n "$url" ] && [ -n "$pliki" ] || { _czc_blad "$(printf "$CZC_T_ZLY_PLIK" "$plik")"; return 1; }
  # nazwy plików z pliku wersji to dane: bez ścieżek i bez wyjścia poza katalog
  for f in ${pliki//,/ } ${dok//,/ }; do
    case $f in ""|*/*|.*|*[!A-Za-z0-9._-]*) _czc_blad "$(printf "$CZC_T_ZLY_PLIK" "$plik")"; return 1 ;; esac
  done
  case $url in https://*) ;; *) _czc_blad "$(printf "$CZC_T_ZLY_PLIK" "$plik")"; return 1 ;; esac
  url=${url//\{WERSJA\}/$wersja}
  case $sha in
    ""|DO_UZUPELNIENIA|*[!0-9a-f]*) _czc_blad "$(printf "$CZC_T_BRAK_SUMY" "$plik")"; return 1 ;;
  esac
  [ "${#sha}" = 64 ] || { _czc_blad "$(printf "$CZC_T_BRAK_SUMY" "$plik")"; return 1; }
  for p in curl sha256sum tar xz; do
    command -v "$p" >/dev/null 2>&1 || { _czc_blad "$(printf "$CZC_T_BRAK_PROGRAMU" "$p")"; return 1; }
  done

  tmpd=$(mktemp -d "${TMPDIR:-/tmp}/konzoleto-czcionka.XXXXXX") || return 1
  printf "$CZC_T_POBIERAM\n" "$url"
  # tylko https; z pobranego pliku niczego nie uruchamiamy ani nie rozpakowujemy przed sprawdzeniem sumy
  if ! curl -fsSL --proto '=https' --tlsv1.2 --retry 2 --connect-timeout 20 -o "$tmpd/paczka.tar.xz" "$url"; then
    rm -rf "$tmpd"; _czc_blad "$(printf "$CZC_T_BLAD_POBRANIA" "$url")"; return 1
  fi
  got=$(sha256sum "$tmpd/paczka.tar.xz" | cut -d' ' -f1)
  if [ "$got" != "$sha" ]; then
    rm -rf "$tmpd"; _czc_blad "$(printf "$CZC_T_ZLA_SUMA" "$sha" "$got")"; return 1
  fi
  echo "$CZC_T_SUMA_OK"

  # rozpakowanie tylko wskazanych plików, do osobnego katalogu; dowiązania i nie-pliki odrzucamy
  mkdir "$tmpd/x" || { rm -rf "$tmpd"; return 1; }
  # shellcheck disable=SC2086
  if ! tar -xJf "$tmpd/paczka.tar.xz" -C "$tmpd/x" --no-same-owner --no-same-permissions -- ${pliki//,/ } ${dok//,/ } 2>/dev/null; then
    rm -rf "$tmpd"; _czc_blad "$(printf "$CZC_T_BLAD_ROZPAKOWANIA" "${pliki//,/ }")"; return 1
  fi
  for f in ${pliki//,/ } ${dok//,/ }; do
    if [ ! -f "$tmpd/x/$f" ] || [ -L "$tmpd/x/$f" ]; then
      rm -rf "$tmpd"; _czc_blad "$(printf "$CZC_T_BLAD_ROZPAKOWANIA" "$f")"; return 1
    fi
  done

  # wgranie: cudzych plików nie nadpisujemy (wstaw zrobiłby kopię i nadpisał — tu wolimy pominąć)
  (
    KOMPONENT=czcionka; . "$CZC_REPO/wspolne/kopia.sh"
    kat=$(czc_katalog)
    mkdir -p "$kat"
    for f in ${pliki//,/ } ${dok//,/ }; do
      dst=$(realpath -ms "$kat/$f")
      if { [ -e "$dst" ] || [ -L "$dst" ]; } && ! _nasz "$dst"; then
        printf "$CZC_T_CUDZY\n" "$dst"
        continue
      fi
      wstaw 644 "$tmpd/x/$f" "$dst"
    done
  ) || { rm -rf "$tmpd"; return 1; }
  rm -rf "$tmpd"
  command -v fc-cache >/dev/null 2>&1 && fc-cache -f "$(czc_katalog)" >/dev/null 2>&1 || true
  printf "$CZC_T_WGRANO\n" "$CZC_FONT" "$(czc_katalog)"
  return 0
}

# czc_zapewnij — sprawdza czcionkę; gdy jej brak, pyta o zgodę i wgrywa. Kod 0 = czcionka jest (była albo wgrana),
# 1 = nie ma jej (brak zgody, sieci, złej sumy…): komunikat z komendą do ręcznego uruchomienia już poszedł.
czc_zapewnij() {
  local stan plik wersja url
  stan=$(czc_stan)
  case $stan in
    wgrana)    printf "$CZC_T_JUZ_WGRANA\n" "$CZC_FONT"; return 0 ;;
    systemowa) printf "$CZC_T_JUZ_SYSTEMOWA\n" "$CZC_FONT"; return 0 ;;
    nd)        printf "$CZC_T_BRAK_FCLIST\n" "$CZC_FONT"; return 0 ;;
  esac
  plik=$(_czc_przypieta)
  wersja=$(_czc_klucz WERSJA "$plik"); url=$(_czc_klucz URL "$plik"); url=${url//\{WERSJA\}/$wersja}
  if [ -n "$wersja" ] && [ -n "$url" ]; then
    printf "$CZC_T_TYTUL\n" "$CZC_FONT" "$wersja" "${url##*/}"
    printf "$CZC_T_SKAD\n" "$url"
    printf "$CZC_T_DOKAD\n" "$(czc_katalog)"
    printf "$CZC_T_SUMA\n" "$(_czc_klucz SHA256 "$plik")"
    echo "$CZC_T_LICENCJA"
  fi
  if ! _czc_zgoda; then
    echo "$CZC_T_ODMOWA"
    _czc_uwaga "$(printf "$CZC_T_BEZ_CZCIONKI" "$CZC_FONT" "$CZC_REPO")"
    return 1
  fi
  if ! czc_wgraj; then
    _czc_uwaga "$(printf "$CZC_T_BEZ_CZCIONKI" "$CZC_FONT" "$CZC_REPO")"
    return 1
  fi
  if [ "$(czc_stan)" = brak ]; then
    _czc_uwaga "$(printf "$CZC_T_NIE_WIDAC" "$CZC_FONT" "$(czc_katalog)")"
    return 1
  fi
  echo "$CZC_T_RESTART"
  return 0
}

# czc_odinstaluj — usuwa tylko pliki wgrane przez czc_wgraj (stan z kopia.sh), potem pusty katalog i cache fontconfig
czc_odinstaluj() {
  if [ ! -f "$(_czc_stan_plik)" ]; then echo "$CZC_T_NIE_BYLO"; return 0; fi
  ( KOMPONENT=czcionka; . "$CZC_REPO/wspolne/kopia.sh"; zdejmij_wszystko )
  rmdir "$(czc_katalog)" 2>/dev/null || true
  command -v fc-cache >/dev/null 2>&1 && fc-cache -f >/dev/null 2>&1 || true
  echo "$CZC_T_ODINSTALOWANA"
}

# czc_polecenie [--uninstall] — cel `bash install.sh czcionka`
czc_polecenie() {
  case ${1:-} in
    "")          czc_zapewnij ;;
    --uninstall) czc_odinstaluj ;;
    *)           printf "%s: $CZC_T_NIEZNANA_OPCJA\n" "$CZC_T_PREF_BLAD" "$1" >&2; return 2 ;;
  esac
}
