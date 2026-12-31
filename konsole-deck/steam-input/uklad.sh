#!/usr/bin/env bash
# uklad.sh — układ pada „Konsole” (Steam Input) stosowany NA DECKU z klonu repo, bez VPS. Steam czyta układy tylko
# przy starcie i nadpisuje je przy wyjściu, więc wgranie = restart Steama (apply-on-deck.sh), a ten w trybie gry zamyka
# uruchomione aplikacje (także Butiko i Konsole). Dlatego aktualizacja niczego nie restartuje od razu: przygotowuje pliki
# i zostawia zadanie usłudze konzoleto-uklad, która czeka na bezpieczną chwilę.
#
#   uklad.sh stan              aktualny | czeka | brak (pierwsza instalacja albo zmiana jeszcze nieprzygotowana)
#   uklad.sh po-aktualizacji   (przepis Butiko, install.sh) układ w repo inny niż zastosowany → przygotuj i odłóż
#   uklad.sh czekaj            (usługa konzoleto-uklad) czeka na bezpieczną chwilę i stosuje przygotowany układ
#   uklad.sh teraz             zastosuj od razu, bez czekania (RESTART STEAMA; w trybie pulpitu przełącza do trybu gry)
#   uklad.sh skrot-stan        skrót „konzoleto” w Steamie: brak-steama | brak | rename-pending | bez-ukladu |
#                              foreign-layout | legacy-name | gotowy (tylko czyta; opis stanów: skrot_konsole.py)
#   uklad.sh skrot-zamiar      (install.sh, za zgodą usera) zapisz zamiar utworzenia skrótu „konzoleto”; powstanie przy
#                              następnym restarcie Steama razem z przypisaniem układu (po-aktualizacji uzbraja usługę)
#   uklad.sh shortcut-take-over  skrót „Konsole” dodany ręcznie (nie przez konzoleto) ma dostać nazwę „konzoleto” przy
#                              następnym restarcie Steama; nasz własny skrót o starej nazwie zmienia ją bez tego polecenia.
#                              Its own pad layout is replaced then too (copy: ~/.local/state/konzoleto/layout-backup/)
#   uklad.sh zapisz            przygotowane pliki zostały właśnie wgrane innym sposobem (install-layout.sh z VPS woła to
#                              po apply-on-deck.sh) — zapisz je jako zastosowane, żeby usługa nie restartowała Steama drugi raz
#
# Bezpieczna chwila = tryb gry (gamescope), Steam działa od ≥ 60 s i nic nie jest uruchomione: GAMESCOPE_FOCUSABLE_APPS
# zawiera tylko interfejs Steama (769, jak w salto) i nie ma procesu `reaper SteamLaunch AppId=…`. Dwa takie
# odczyty z rzędu. W trybie pulpitu usługa czeka (apply-on-deck.sh przełączyłby sesję do trybu gry).
# Skrót non-Steam „konzoleto” (TASK-28; do 0.3.3 nazywał się „Konsole”): Steam trzyma shortcuts.vdf w pamięci i nadpisuje go przy wyjściu, więc zapis ma sens
# tylko przy zamkniętym Steamie — czyli w tym samym restarcie, który stosuje układ (apply-on-deck.sh woła skrot_konsole.py
# rename i dodaj). Instalator niczego tu nie zapisuje sam: znacznik $STAN_U/skrot-konsole (zamiar) wymusza stosowanie układu, nawet
# gdy sam układ się nie zmienił, i znika dopiero, gdy skrót istnieje z przypisanym układem (skrot_konsole.py stan = gotowy).
# The marker $STAN_U/shortcut-take-over (shortcut-take-over) makes that restart rename a hand-made "Konsole" shortcut too.
# Plik ~/.config/konzoleto/uklad-recznie wyłącza samoczynne stosowanie: wtedy tylko `uklad.sh teraz`.
# Zgody (TASK-16, wspolne/zgoda.sh): samoczynny restart Steama tylko przy zgodzie „restart” (bez niej zadanie czeka, a stan
# i doctor mówią, że trzeba `uklad.sh teraz`); łatki klienta (apply_neptune.py) tylko przy zgodzie „latki” — wtedy łatki
# cofnięte przez aktualizację Steama (apply_neptune.py stan) też są zadaniem (znacznik $STAN_U/latki), ale tylko raz na
# build Steama ($STAN_U/latki-odcisk), żeby nieudana łatka na nowym buildzie nie restartowała Steama w kółko.
#
# „Układ” to zbiór plików, które apply-on-deck.sh czyta: controller_*_konsole.vdf (bez proba/), apply_neptune.py,
# apply-on-deck.sh, skrot_herdr.py i wspolne/vdf.py. Zmiana czegokolwiek innego w repo nie restartuje Steama.
# Stan: ~/.local/state/steamdeck/konsole-deck-uklad/{zastosowany,czeka} (skrót zbioru plików i znacznik zadania).
# Pliki przygotowane: ~/.config/konsole-deck/steam-input/ — ten sam katalog, do którego wgrywa install-layout.sh z VPS.
set -euo pipefail

SRC="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
DOCEL="$HOME/.config/konsole-deck/steam-input"
STAN_U="${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/konsole-deck-uklad"
RECZNIE="$HOME/.config/konzoleto/uklad-recznie"
SKROT_ZAMIAR="${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/konsole-deck-uklad/skrot-konsole"
USLUGA=konzoleto-uklad.service
KROK=${KONZOLETO_UKLAD_KROK:-15}          # s między odczytami stanu Steama
PRZERWA=${KONZOLETO_UKLAD_PRZERWA:-300}   # s po nieudanym apply-on-deck.sh
STOSUJ=${KONZOLETO_UKLAD_STOSUJ:-}        # testy: polecenie zamiast $DOCEL/apply-on-deck.sh
STALE=(apply_neptune.py apply-on-deck.sh skrot_herdr.py skrot_konsole.py vdf.py)

# --- teksty dla użytkownika (PL w UKL_T_*, EN w UKL_E_*; wybór języka: jezyk.sh) -------------------------------------------
# Kopia tego pliku w $DOCEL (woła ją usługa i `uklad.sh teraz`) działa bez klonu, więc jezyk.sh leży obok niej (kopiuje go
# po_aktualizacji / teraz); w klonie bierzemy go z ../../wspolne. Bez niego komunikaty zostają po polsku.
for _j in "$SRC/jezyk.sh" "$SRC/../../wspolne/jezyk.sh"; do [ -f "$_j" ] && { . "$_j"; break; }; done
type jezyk_wybierz >/dev/null 2>&1 || { KONZOLETO_JEZYK=pl; jezyk_wybierz() { :; }; }
for _z in "$SRC/zgoda.sh" "$SRC/../../wspolne/zgoda.sh"; do [ -f "$_z" ] && { . "$_z"; break; }; done
type zgoda_tak >/dev/null 2>&1 || zgoda_tak() { return 1; }   # bez zgoda.sh: brak zgody (bezpiecznie)
AN="$SRC/apply_neptune.py"
UKL_T_W_REPO='uklad.sh %s: uruchom z klonu repo konzoleto'
UKL_T_USLUGA_BLAD='!! nie udało się uruchomić usługi %s — układ zastosuje: bash %s/uklad.sh teraz'
UKL_T_BRAK_PLIKOW_REPO='!! w repo brakuje plików układu — pomijam'
UKL_T_WGRANY_WCZESNIEJ='Układ pada wgrany wcześniej (z VPS) — zgodny z repo.'
UKL_T_BEZ_ZMIAN='Układ pada bez zmian — Steam nie będzie restartowany.'
UKL_T_PRZYGOTOWANY_RECZNIE_1='Nowy układ pada przygotowany. Samoczynne stosowanie wyłączone (%s):'
UKL_T_PRZYGOTOWANY_RECZNIE_2='zastosujesz go poleceniem: bash %s/uklad.sh teraz (restartuje Steama).'
UKL_T_PRZYGOTOWANY_1='Nowy układ pada przygotowany. Steam uruchomi się ponownie sam, gdy w trybie gry nic nie będzie otwarte'
UKL_T_PRZYGOTOWANY_2='(po wyjściu z Butiko i Konsole, ok. pół minuty). Dopiero wtedy przyciski działają po nowemu.'
UKL_T_SKROT_RESTART='Skrót „konzoleto” w Steamie będzie gotowy po tym samym restarcie Steama (nowy albo dotychczasowy pod dawną nazwą).'
UKL_T_TAKE_OVER='Skrót o dawnej nazwie dodany ręcznie dostanie nazwę „konzoleto” przy najbliższym restarcie Steama; numer skrótu, grafiki i ustawienia zostają. Jego własny układ pada zastąpi układ konzoleto (kopia wróci przy odinstalowaniu).'
UKL_T_BRAK_PRZYGOTOWANYCH='brak przygotowanych plików w %s'
UKL_T_STOSUJE='%s stosuję układ pada (restart Steama; log: /tmp/konsole-apply.log)'
UKL_T_ZASTOSOWANY='%s układ pada zastosowany'
UKL_T_NIEPOWODZENIE='%s apply-on-deck.sh nie powiódł się — spróbuję później'
UKL_T_INCOMPLETE='%s układ pada wgrany tylko częściowo (szczegóły: /tmp/konsole-apply.log); ponów: bash %s/uklad.sh teraz'
UKL_T_RECZNIE='samoczynne stosowanie wyłączone (%s)'
UKL_T_CZEKA='%s nowy układ pada czeka na chwilę, gdy w trybie gry nic nie będzie uruchomione'
UKL_T_TERAZ='Stosuję układ pada — Steam zaraz się zrestartuje (zamknie otwarte aplikacje w trybie gry i gry uruchomione ze Steama; w trybie pulpitu reszta okien zostaje).'
UKL_T_ZAPISANY='układ pada zapisany jako zastosowany'
UKL_T_PRZYGOTOWANY_BEZ_ZGODY='Nowy układ pada przygotowany; czeka na restart Steama, którego bez zgody na automatyczny restart nie zrobię sam (zgoda: bash install.sh steam-zgoda):'
UKL_T_BEZ_ZGODY_RESTART='%s nowy układ pada czeka na restart Steama — bez zgody na automatyczny restart nie robię go sam; zastosuj: bash %s/uklad.sh teraz'
UKL_T_LATKI_COFNIETE='Łatki klienta Steama są cofnięte (aktualizacja Steama?) albo jeszcze nienałożone — nałożę je razem z układem pada.'
UKL_T_ZAPOWIEDZ='konzoleto: za chwilę restart Steama (nowy układ pada); ekran zgaśnie na kilkanaście sekund.'
UKL_T_POWIADOMIENIE_CZEKA='konzoleto: nowy układ pada czeka na restart Steama — zastosuj: bash ~/.config/konsole-deck/steam-input/uklad.sh teraz'
UKL_E_W_REPO='uklad.sh %s: run it from the konzoleto repo clone'
UKL_E_USLUGA_BLAD='!! could not start the service %s — apply the layout with: bash %s/uklad.sh teraz'
UKL_E_BRAK_PLIKOW_REPO='!! the layout files are missing in the repo — skipping'
UKL_E_WGRANY_WCZESNIEJ='The pad layout was installed earlier (from the VPS) — it matches the repo.'
UKL_E_BEZ_ZMIAN='Pad layout unchanged — Steam will not be restarted.'
UKL_E_PRZYGOTOWANY_RECZNIE_1='New pad layout prepared. Automatic applying is disabled (%s):'
UKL_E_PRZYGOTOWANY_RECZNIE_2='apply it with: bash %s/uklad.sh teraz (restarts Steam).'
UKL_E_PRZYGOTOWANY_1='New pad layout prepared. Steam will restart by itself when nothing is open in Game Mode'
UKL_E_PRZYGOTOWANY_2='(after you leave Butiko and Konsole, about half a minute). Only then do the buttons work the new way.'
UKL_E_SKROT_RESTART='The "konzoleto" shortcut in Steam will be ready after the same Steam restart (a new one, or the present one under its new name).'
UKL_E_TAKE_OVER='The hand-made shortcut with the old name gets the name "konzoleto" at the next Steam restart; its number, artwork and settings stay. Its own pad layout is replaced by the one of konzoleto (uninstalling brings the copy back).'
UKL_E_BRAK_PRZYGOTOWANYCH='no prepared files in %s'
UKL_E_STOSUJE='%s applying the pad layout (Steam restart; log: /tmp/konsole-apply.log)'
UKL_E_ZASTOSOWANY='%s pad layout applied'
UKL_E_NIEPOWODZENIE='%s apply-on-deck.sh failed — will try again later'
UKL_E_INCOMPLETE='%s the pad layout was applied only in part (details: /tmp/konsole-apply.log); to try again: bash %s/uklad.sh teraz'
UKL_E_RECZNIE='automatic applying is disabled (%s)'
UKL_E_CZEKA='%s a new pad layout is waiting for a moment when nothing is running in Game Mode'
UKL_E_TERAZ='Applying the pad layout — Steam will restart in a moment (it closes the open apps in Game Mode and games started from Steam; in Desktop Mode your other windows stay).'
UKL_E_ZAPISANY='pad layout saved as applied'
UKL_E_PRZYGOTOWANY_BEZ_ZGODY='New pad layout prepared; it waits for a Steam restart, which I will not do by myself without consent to the automatic restart (consent: bash install.sh steam-zgoda):'
UKL_E_BEZ_ZGODY_RESTART='%s a new pad layout waits for a Steam restart — without consent to the automatic restart I do not do it myself; apply it with: bash %s/uklad.sh teraz'
UKL_E_LATKI_COFNIETE='The Steam client patches were reverted (a Steam update?) or not applied yet — I will apply them together with the pad layout.'
UKL_E_ZAPOWIEDZ='konzoleto: Steam restarts in a moment (new pad layout); the screen goes dark for a dozen seconds or so.'
UKL_E_POWIADOMIENIE_CZEKA='konzoleto: a new pad layout waits for a Steam restart — apply it with: bash ~/.config/konsole-deck/steam-input/uklad.sh teraz'
jezyk_wybierz UKL

# pliki układu w katalogu $1: controller_*_konsole.vdf + STALE; vdf.py w repo leży w ../../wspolne
pliki() {
  local d=$1 n
  for n in "$d"/controller_*_konsole.vdf; do [ -f "$n" ] && echo "$n"; done
  for n in "${STALE[@]}"; do
    if [ "$n" = vdf.py ] && [ ! -f "$d/$n" ] && [ -f "$d/../../wspolne/vdf.py" ]; then echo "$d/../../wspolne/vdf.py"
    else echo "$d/$n"; fi
  done
}

# skrót zbioru: sha256 z listy „sha nazwa” posortowanej po nazwie; pusto, gdy czegoś brakuje
skrot() {
  local f lista=""
  while IFS= read -r f; do
    [ -f "$f" ] || return 0
    lista+="$(sha256sum < "$f" | cut -d' ' -f1)  ${f##*/}"$'\n'
  done < <(pliki "$1")
  [ -n "$lista" ] || return 0
  printf '%s' "$lista" | LC_ALL=C sort -k2 | sha256sum | cut -d' ' -f1
}

zastosowany() { cat "$STAN_U/zastosowany" 2>/dev/null || true; }
# znacznik dla frapo: demon robi stuknięcia View i ≡ dopiero, gdy zastosowany układ Decka ich nie ma (inaczej każde
# stuknięcie szłoby dwa razy: z układu i z demona). Układ bez SHOW_KEYBOARD = bez stuknięć.
znacznik_frapo() {
  local n="$DOCEL/controller_neptune_konsole.vdf"
  if [ -f "$n" ] && ! grep -q SHOW_KEYBOARD "$n"; then touch "$STAN_U/frapo-aktywny"; else rm -f "$STAN_U/frapo-aktywny"; fi
}
zapisz() { mkdir -p "$STAN_U"; echo "$1" > "$STAN_U/zastosowany"; znacznik_frapo; }

# zadanie poza zmianą plików układu: zamiar skrótu „konzoleto” albo łatki do nałożenia ponownie
zadanie_extra() { [ -f "$SKROT_ZAMIAR" ] || [ -f "$STAN_U/latki" ]; }

# 0 = zgoda „latki”, łatki cofnięte albo nienałożone, a ten build Steama nie był jeszcze próbowany
latki_do_nalozenia() {
  zgoda_tak latki || return 1
  [ -f "$AN" ] && command -v python3 >/dev/null 2>&1 || return 1
  case $(PYTHONIOENCODING=utf-8 python3 -B "$AN" stan 2>/dev/null) in cofnięte|nigdy) ;; *) return 1 ;; esac
  [ "$(python3 -B "$AN" odcisk 2>/dev/null)" != "$(cat "$STAN_U/latki-odcisk" 2>/dev/null)" ]
}
oznacz_latki() {
  latki_do_nalozenia || return 0
  mkdir -p "$STAN_U"; touch "$STAN_U/latki"
  echo "$UKL_T_LATKI_COFNIETE"
}

# komunikat w dzienniku i, jeśli się da, powiadomienie na ekranie
powiadom() {
  echo "$1"
  if command -v notify-send >/dev/null 2>&1; then notify-send -a konzoleto konzoleto "$1" >/dev/null 2>&1 || true; fi
}

w_repo() { [ -f "$SRC/../../wspolne/vdf.py" ] || { printf "$UKL_T_W_REPO\n" "$1" >&2; exit 2; }; }

stan() {
  w_repo stan
  local r; r=$(skrot "$SRC")
  if [ -n "$r" ] && [ "$r" = "$(zastosowany)" ] && ! zadanie_extra; then
    if [ -f "$STAN_U/incomplete" ]; then echo brak; else echo aktualny; fi
  elif [ -f "$STAN_U/czeka" ] && [ "$(skrot "$DOCEL")" = "$r" ]; then echo czeka
  else echo brak; fi
}

przygotuj() {
  mkdir -p "$DOCEL"
  rm -f "$DOCEL"/controller_*_konsole.vdf
  local f
  while IFS= read -r f; do cp -f "$f" "$DOCEL/${f##*/}"; done < <(pliki "$SRC")
  chmod +x "$DOCEL/apply-on-deck.sh"
  # an own step of the overlay, run while Steam is closed (none in the public repo)
  if [ -f "$SRC/../../private/steam-closed.sh" ]; then cp -f "$SRC/../../private/steam-closed.sh" "$DOCEL/steam-closed.sh"; else rm -f "$DOCEL/steam-closed.sh"; fi
}

uzbroj() {
  export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
  export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=$XDG_RUNTIME_DIR/bus}"
  if command -v systemctl >/dev/null && systemctl --user daemon-reload 2>/dev/null \
     && systemctl --user enable --quiet "$USLUGA" 2>/dev/null && systemctl --user restart --no-block "$USLUGA" 2>/dev/null; then
    return 0
  fi
  printf "$UKL_T_USLUGA_BLAD\n" "$USLUGA" "$DOCEL"
  return 0
}

po_aktualizacji() {
  w_repo po-aktualizacji
  mkdir -p "$DOCEL"
  cp -f "$SRC/uklad.sh" "$DOCEL/uklad.sh"; chmod +x "$DOCEL/uklad.sh"   # usługa woła tę kopię
  [ ! -f "$SRC/../../wspolne/jezyk.sh" ] || cp -f "$SRC/../../wspolne/jezyk.sh" "$DOCEL/jezyk.sh"   # komunikaty kopii (PL/EN)
  [ ! -f "$SRC/../../wspolne/zgoda.sh" ] || cp -f "$SRC/../../wspolne/zgoda.sh" "$DOCEL/zgoda.sh"   # zgody (usługa nie widzi repo)
  local r a d
  r=$(skrot "$SRC"); a=$(zastosowany); d=$(skrot "$DOCEL")
  [ -n "$r" ] || { echo "$UKL_T_BRAK_PLIKOW_REPO"; return 0; }
  oznacz_latki
  # instalacja sprzed Butiko albo wgranie z VPS (install-layout.sh): przygotowane pliki = repo, a zadania nie ma → już działa
  if [ "$r" != "$a" ] && [ "$d" = "$r" ] && [ ! -f "$STAN_U/czeka" ] && ! zadanie_extra; then
    zapisz "$r"; a=$r
    echo "$UKL_T_WGRANY_WCZESNIEJ"
  fi
  if [ "$r" = "$a" ] && ! zadanie_extra; then
    rm -f "$STAN_U/czeka"
    echo "$UKL_T_BEZ_ZMIAN"
    return 0
  fi
  przygotuj
  mkdir -p "$STAN_U"; date -Is > "$STAN_U/czeka"
  if [ -f "$RECZNIE" ]; then
    printf "$UKL_T_PRZYGOTOWANY_RECZNIE_1\n" "$RECZNIE"
    printf "$UKL_T_PRZYGOTOWANY_RECZNIE_2\n" "$DOCEL"
  elif ! zgoda_tak restart; then
    echo "$UKL_T_PRZYGOTOWANY_BEZ_ZGODY"
    printf "$UKL_T_PRZYGOTOWANY_RECZNIE_2\n" "$DOCEL"
  else
    echo "$UKL_T_PRZYGOTOWANY_1"
    echo "$UKL_T_PRZYGOTOWANY_2"
  fi
  [ ! -f "$SKROT_ZAMIAR" ] || echo "$UKL_T_SKROT_RESTART"
  uzbroj
}

# 0 = tryb gry, Steam działa ≥ 60 s i żadna aplikacja nie jest uruchomiona
bezczynny() {
  local out a pid t
  out=$(DISPLAY=:0 xprop -root GAMESCOPE_FOCUSABLE_APPS 2>/dev/null) || return 1
  [[ $out == *=* ]] || return 1
  for a in ${out#*=}; do
    a=${a//,/}
    [[ $a =~ ^[0-9]+$ ]] && [ "$a" != 769 ] && [ "$a" != 0 ] && return 1
  done
  pgrep -f 'SteamLaunch AppId=' >/dev/null && return 1
  pid=$(pgrep -xo steam) || return 1
  t=$(ps -o etimes= -p "$pid" 2>/dev/null | tr -d ' ')
  [ "${t:-0}" -ge 60 ]
}

stosuj() {
  local s; s=$(skrot "$DOCEL")
  [ -n "$s" ] || { printf "$UKL_T_BRAK_PRZYGOTOWANYCH\n" "$DOCEL"; return 1; }
  printf "$UKL_T_STOSUJE\n" "$(date -Is)"
  local rc=0
  if [ -n "$STOSUJ" ]; then bash -c "$STOSUJ" || rc=$?; else "$DOCEL/apply-on-deck.sh" || rc=$?; fi
  if [ "$rc" = 0 ] || [ "$rc" = 3 ]; then
    # 3 = a step failed after Steam was closed: counted as tried, so that the service does not restart Steam over and
    # over, but `stan` does not call it applied until the next successful run
    zapisz "$s"; rm -f "$STAN_U/czeka" "$STAN_U/latki" "$STAN_U/incomplete"
    # build Steama, na którym próbowano łatek: następna próba dopiero po kolejnej aktualizacji klienta (after a failure too)
    if zgoda_tak latki && [ -f "$AN" ]; then python3 -B "$AN" odcisk > "$STAN_U/latki-odcisk" 2>/dev/null || rm -f "$STAN_U/latki-odcisk"; fi
    if [ "$rc" = 3 ]; then touch "$STAN_U/incomplete"; powiadom "$(printf "$UKL_T_INCOMPLETE" "$(date -Is)" "$DOCEL")"; return 0; fi
    printf "$UKL_T_ZASTOSOWANY\n" "$(date -Is)"
  else
    printf "$UKL_T_NIEPOWODZENIE\n" "$(date -Is)"
    return 1
  fi
}

# status 0 = the service may restart Steam by itself: not switched off (uklad-recznie) and with the consent „restart”;
# otherwise it says why not, and the task stays (stan „czeka”, doctor) for `uklad.sh teraz`
wolno_restartowac() {
  if [ -f "$RECZNIE" ]; then printf "$UKL_T_RECZNIE\n" "$RECZNIE"; return 1; fi
  if ! zgoda_tak restart; then
    printf "$UKL_T_BEZ_ZGODY_RESTART\n" "$(date -Is)" "$DOCEL"
    powiadom "$UKL_T_POWIADOMIENIE_CZEKA"
    return 1
  fi
}

czekaj() {
  # `teraz` wygrywa ze wszystkim, także gdy ten układ już był zastosowany (aktualizacja klienta Steama cofa łatki)
  if [ -f "$STAN_U/teraz" ]; then rm -f "$STAN_U/teraz"; stosuj; exit; fi
  # łatki cofnięte przez aktualizację klienta Steama (usługa startuje przy logowaniu): zadanie tylko przy zgodzie „latki”
  if [ ! -f "$STAN_U/czeka" ] && latki_do_nalozenia; then oznacz_latki; date -Is > "$STAN_U/czeka"; fi
  [ -f "$STAN_U/czeka" ] || exit 0
  if [ "$(skrot "$DOCEL")" = "$(zastosowany)" ] && ! zadanie_extra; then rm -f "$STAN_U/czeka"; exit 0; fi
  wolno_restartowac || exit 0
  local n=0
  printf "$UKL_T_CZEKA\n" "$(date -Is)"
  while :; do
    # układ wgrany w międzyczasie innym sposobem (uklad.sh zapisz po install-layout.sh z VPS)
    if [ ! -f "$STAN_U/czeka" ] || { [ "$(skrot "$DOCEL")" = "$(zastosowany)" ] && ! zadanie_extra; }; then rm -f "$STAN_U/czeka"; exit 0; fi
    if bezczynny; then n=$((n + 1)); else n=0; fi
    if [ "$n" -ge 2 ]; then
      # the wait may have taken hours: the user can have withdrawn the permission since
      wolno_restartowac || exit 0
      powiadom "$UKL_T_ZAPOWIEDZ"
      n=0
      if bezczynny; then                       # nothing was started in the last moment
        stosuj && exit 0
        sleep "$PRZERWA"
      fi
    fi
    sleep "$KROK"
  done
}

teraz() {
  if [ -f "$SRC/../../wspolne/vdf.py" ]; then   # z klonu: najpierw przygotuj to, co jest w repo
    przygotuj
    cp -f "$SRC/uklad.sh" "$DOCEL/uklad.sh"; chmod +x "$DOCEL/uklad.sh"
    cp -f "$SRC/../../wspolne/jezyk.sh" "$DOCEL/jezyk.sh"
    cp -f "$SRC/../../wspolne/zgoda.sh" "$DOCEL/zgoda.sh"
  fi
  [ -n "$(skrot "$DOCEL")" ] || { printf "$UKL_T_BRAK_PRZYGOTOWANYCH\n" "$DOCEL" >&2; exit 1; }
  mkdir -p "$STAN_U"; date -Is > "$STAN_U/czeka"; touch "$STAN_U/teraz"
  echo "$UKL_T_TERAZ"
  uzbroj
}

case ${1:-} in
  stan) stan ;;
  po-aktualizacji) po_aktualizacji ;;
  czekaj) czekaj ;;
  teraz) teraz ;;
  zapisz) s=$(skrot "$DOCEL"); [ -n "$s" ] && { zapisz "$s"; rm -f "$STAN_U/czeka"; echo "$UKL_T_ZAPISANY"; } ;;
  skrot) skrot "${2:-$SRC}" ;;
  skrot-stan) python3 -B "$SRC/skrot_konsole.py" stan ;;
  skrot-zamiar) mkdir -p "$STAN_U"; date -Is > "$SKROT_ZAMIAR" ;;
  shortcut-take-over)
    w_repo shortcut-take-over
    mkdir -p "$STAN_U"; date -Is > "$STAN_U/shortcut-take-over"; date -Is > "$SKROT_ZAMIAR"   # the intent forces the restart
    echo "$UKL_T_TAKE_OVER"
    po_aktualizacji ;;
  *) sed -n '2,36p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac
