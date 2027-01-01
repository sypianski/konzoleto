#!/usr/bin/env bash
# konzoleto — instalator. Jedno wejście dla obu stron układu:
#
#   bash install.sh deck [--force] [--uninstall]   na Steam Decku (jako user deck, bez sudo): Konsole pełnoekranowa,
#                                                  układ pada, tmux ze schowkiem (konsole-deck, menuo-deck) + wpisy w Butiko
#                                                  (with questions, from the menu of Desktop Mode: wspolne/uninstaller.sh)
#   bash install.sh host [--dry-run] [--uninstall] na maszynie z herdr (u autora VPS): menu, koła i skróty pada (herdr/)
#   bash install.sh status                         co jest zainstalowane
#   bash install.sh doctor [--raport]              diagnostyka (tylko odczyt); --raport = zanonimizowany blok do zgłoszenia błędu
#   bash install.sh steam-zgoda [klucz=tak|nie]    zgoda na zmiany w kliencie Steama (debug, latki, restart): stan i zmiana
#   bash install.sh tryb [lokalnie|ssh|brak|--usun] skąd Konsole bierze herdr: stan i wybór (wspolne/tryb.sh, TASK-13)
#   bash install.sh herdr-lokalnie [--uninstall]   herdr na tym urządzeniu: przypięta wersja (herdr/HERDR_PRZYPIETY), za zgodą,
#                                                  z weryfikacją SHA256, potem `host`
#   bash install.sh polacz [--usun]                kreator ssh do własnej maszyny z herdr (alias konzoleto-host w ~/.ssh/config)
#   bash install.sh czcionka [--uninstall]         czcionka FantasqueSansM Nerd Font Mono (SIL OFL) pobrana za zgodą, z sumą SHA256
#   bash install.sh theme [light|dark|auto] [--force]   motyw Konsole: ciemny Tokyo Night (domyślny), jasny Tokyo Night Day albo
#                                                  auto = jasny w dzień, ciemny w nocy (--hours 07:00-19:00 | --location LAT,LON)
#   bash install.sh salto|rado [--take-over] [--uninstall]   the pad daemons from daemons/ (wspolne/daemon.sh): salto = app switcher
#                                                  on L4/R4, rado = mouse wheel from the left stick + tap of R2. `deck` installs
#                                                  both unless --no-daemons is given; an installation from another source is never
#                                                  replaced without --take-over
#   bash install.sh skills [--uninstall]           optional skills for Claude Code from skills/ (delegate, decide, orchestrate, queue), on the
#                                                  machine where the agents run; `host` asks about them once (wspolne/skills.sh)
#   bash install.sh customize                      the prompt with which your own agent fits the menu to you (wspolne/customize.sh)
#   bash install.sh art [--take-over] [--uninstall] Steam library artwork of the "konzoleto" shortcut (covers, hero, logo, icon
#                                                  from art/; konsole-deck/steam-input/shortcut_art.py). `deck` installs it too;
#                                                  images from another source are never replaced without --take-over
#
# Butiko (sklep na Decku) aktualizuje konzoleto przyciskiem „Aktualizuj”; instaluje je `deck` (bez: --no-butiko).
# Układ Steam Input wgrywa się tylko, gdy się zmienił, a restart Steama, którego wymaga, odkłada usługa konzoleto-uklad
# do chwili, gdy w trybie gry nic nie jest uruchomione (konsole-deck/steam-input/uklad.sh).
set -euo pipefail

HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
cel=${1:-}; [ $# -gt 0 ] && shift
uninstall=0 force=0 daemons=1 butiko=1
rest=()
for a in "$@"; do
  case $a in
    --uninstall)  uninstall=1; rest+=("$a") ;;
    --force)      force=1 ;;
    --no-daemons) daemons=0 ;;
    --no-butiko)  butiko=0 ;;
    *)            rest+=("$a") ;;
  esac
done

. "$HERE/wspolne/zaleznosci.sh"   # msg/warn/die + zal_sprawdz (wymagane braki przerywają PRZED zmianami); ładuje też jezyk.sh

# --- teksty dla użytkownika (PL w INS_T_*, EN w INS_E_*; wybór języka: wspolne/jezyk.sh) ------------------------------
INS_T_POMOC='konzoleto — instalator. Jedno wejście dla obu stron układu:

  bash install.sh deck [--force] [--uninstall]   na Steam Decku (jako user deck, bez sudo): Konsole pełnoekranowa,
                                                 układ pada, tmux ze schowkiem (konsole-deck, menuo-deck) + wpisy w Butiko
  bash install.sh host [--dry-run] [--uninstall] na maszynie z herdr (u autora VPS): menu, koła i skróty pada (herdr/)
  bash install.sh status                         co jest zainstalowane
  bash install.sh doctor [--raport]              diagnostyka (tylko odczyt); --raport = zanonimizowany blok do zgłoszenia błędu
  bash install.sh steam-zgoda [klucz=tak|nie]    zgoda na zmiany w kliencie Steama: debug (zdalne debugowanie CEF),
                                                 latki (łatki plików klienta), restart (samoczynny restart Steama)
  bash install.sh tryb [lokalnie|ssh|brak]       skąd Konsole bierze herdr: stan i wybór (--usun = zachowanie domyślne)
  bash install.sh herdr-lokalnie [--uninstall]   herdr na tym urządzeniu: przypięta wersja pobrana za zgodą, suma SHA256
                                                 sprawdzana przed instalacją, potem skrypty herdr-* (jak `host`)
  bash install.sh polacz [--usun]                kreator ssh do własnej maszyny z herdr (klucz, alias konzoleto-host)
  bash install.sh czcionka [--uninstall]         czcionka FantasqueSansM Nerd Font Mono (licencja SIL OFL): pobrana za zgodą,
                                                 suma SHA256 sprawdzana przed rozpakowaniem, wgrana do ~/.local/share/fonts
  bash install.sh theme [light|dark|auto] [--force]   motyw Konsole: dark = ciemny Tokyo Night (domyślny), light = jasny Tokyo Night Day,
                                                 auto = jasny w dzień, ciemny w nocy (--hours 07:00-19:00 albo --location 52.23,21.01);
                                                 bez argumentu pokazuje stan
  bash install.sh salto [--uninstall]            demon salto: L4 = poprzednia, R4 = następna aplikacja w trybie gry
  bash install.sh rado [--uninstall]             demon rado: R2 + lewa gałka = kółko myszy w Konsole, stuknięcie R2 = skok do agenta
                                                 (oba instaluje też `deck`; `deck --no-daemons` je pomija i wtedy nie działają. Demon zainstalowany
                                                 z innego źródła zostaje nietknięty, chyba że dodasz --take-over)
  bash install.sh art [--take-over] [--uninstall] grafiki skrótu „konzoleto” w bibliotece Steama (okładki, baner, logo, ikona);
                                                 wgrywa je też `deck`, bez restartu Steama. Grafiki z innego źródła zostają,
                                                 chyba że dodasz --take-over
  bash install.sh diktilo [--uninstall]          Diktilo (dyktowanie, osobny program na licencji GPL-3.0): przypięta wersja pobrana
                                                 za zgodą, z sumą SHA256; `deck` pyta o to w terminalu
  bash install.sh butiko [--uninstall]           Butiko (sklep z aplikacjami i aktualizacjami), z sumą SHA256; instaluje je też `deck`
                                                 (`deck --no-butiko` je pomija, a konzoleto aktualizuje wtedy ponowna komenda instalacji;
                                                 istniejące zostaje bez zmian)
  bash install.sh skills [--uninstall]           skille dla Claude Code (delegate, decide, orchestrate, queue; po angielsku) tam, gdzie działają
                                                 agenci; `host` pyta o nie raz. Własne skille o tych nazwach zostają bez zmian
  bash install.sh customize                      prompt dla Twojego agenta: dopasowuje menu do agentów, skilli i języka, których
                                                 używasz (pokazuje go i pyta, czy uruchomić agenta)

Butiko (sklep na Decku) aktualizuje konzoleto przyciskiem „Aktualizuj”; instaluje je `deck` (bez: --no-butiko).
Układ Steam Input wgrywa się tylko, gdy się zmienił, a restart Steama, którego wymaga, odkłada usługa konzoleto-uklad
do chwili, gdy w trybie gry nic nie jest uruchomione (konsole-deck/steam-input/uklad.sh).'
INS_T_NIE_STEAMOS_1="To nie wygląda na SteamOS (Steam Deck). Cel 'deck' zmienia ustawienia Konsole i KWin;"
INS_T_NIE_STEAMOS_2='uruchom go na Decku albo dodaj --force.'
INS_T_ST_HOST='host:  %s z %s skryptów herdr-* podlinkowanych do %s'
INS_T_ST_DECK_JEST='deck:  profil Konsole „Deck” zainstalowany'
INS_T_ST_DECK_BRAK='deck:  profil Konsole „Deck” nie jest zainstalowany (to normalne poza Deckiem)'
INS_T_ST_PAD='pad:   układ Steam Input: %s (aktualny | czeka na restart Steama | brak)'
INS_T_NIEZNANY_CEL='Nieznany cel: %s'
INS_T_ST_ZGODA='steam: zgoda na zmiany: %s (tak | nie | brak = brak decyzji, czyli nie)'
INS_T_ST_LATKI='       łatki klienta Steama: %s (nałożone | cofnięte | nigdy | nie dotyczy)'
INS_T_INTRO='Instaluję razem: Konsole na pełnym ekranie z układem pada, tmux ze schowkiem%s%s. Zapytam o motyw, herdr, zgody na zmiany w Steamie i o Diktilo (dyktowanie).'
INS_T_INTRO_DAEMONS=', demony pada salto i rado'
INS_T_INTRO_BUTIKO=', Butiko (sklep, który potem aktualizuje konzoleto)'
INS_T_DEMON_BLAD='demon %s nie został zainstalowany (reszta instalacji idzie dalej). Ponów sam: bash %s/install.sh %s'
INS_E_POMOC='konzoleto — installer. One entry point for both sides of the setup:

  bash install.sh deck [--force] [--uninstall]   on a Steam Deck (as user deck, no sudo): fullscreen Konsole, pad layout,
                                                 tmux with clipboard (konsole-deck, menuo-deck) + Butiko entries
  bash install.sh host [--dry-run] [--uninstall] on the machine running herdr (the author uses a VPS): menu, wheels and pad shortcuts (herdr/)
  bash install.sh status                         what is installed
  bash install.sh doctor [--raport]              diagnostics (read-only); --raport = anonymised block for a bug report
  bash install.sh steam-zgoda [key=tak|nie]      consent to Steam client changes: debug (CEF remote debugging),
                                                 latki (client file patches), restart (automatic Steam restart)
  bash install.sh tryb [lokalnie|ssh|brak]       where Konsole gets herdr from: state and choice (--usun = default behaviour)
  bash install.sh herdr-lokalnie [--uninstall]   herdr on this device: pinned version downloaded with consent, SHA256 checked
                                                 before installing, then the herdr-* scripts (like `host`)
  bash install.sh polacz [--usun]                ssh wizard for your own machine running herdr (key, alias konzoleto-host)
  bash install.sh czcionka [--uninstall]         the font FantasqueSansM Nerd Font Mono (SIL OFL licence): downloaded with consent,
                                                 SHA256 checked before unpacking, installed into ~/.local/share/fonts
  bash install.sh theme [light|dark|auto] [--force]   Konsole theme: dark = Tokyo Night (default), light = Tokyo Night Day,
                                                 auto = light during the day, dark at night (--hours 07:00-19:00 or --location 52.23,21.01);
                                                 without an argument shows the state
  bash install.sh salto [--uninstall]            the salto daemon: L4 = previous, R4 = next app in Game Mode
  bash install.sh rado [--uninstall]             the rado daemon: R2 + left stick = mouse wheel in Konsole, tap of R2 = jump to the agent
                                                 (`deck` installs both too; `deck --no-daemons` skips them and then they do not work. A daemon installed
                                                 from another source is left untouched unless you add --take-over)
  bash install.sh art [--take-over] [--uninstall] Steam library artwork of the "konzoleto" shortcut (covers, hero, logo, icon);
                                                 `deck` installs it too, without restarting Steam. Images from another source
                                                 stay unless you add --take-over
  bash install.sh diktilo [--uninstall]          Diktilo (dictation, a separate program under GPL-3.0): a pinned version downloaded
                                                 with consent, SHA256 checked; `deck` asks about it in a terminal
  bash install.sh butiko [--uninstall]           Butiko (app store with updates), SHA256 checked; `deck` installs it too
                                                 (`deck --no-butiko` skips it, and then running the install command again updates
                                                 konzoleto; an existing one is left as it is)
  bash install.sh skills [--uninstall]           skills for Claude Code (delegate, decide, orchestrate, queue) on the machine where the agents
                                                 run; `host` asks about them once. Your own skills with these names stay as they are
  bash install.sh customize                      a prompt for your agent: it fits the menu to the agents, skills and language you
                                                 use (shows it and asks whether to start an agent)

Butiko (the store on the Deck) updates konzoleto with an "Update" button; `deck` installs it (without it: --no-butiko).
The Steam Input layout is applied only when it has changed, and the Steam restart it needs is deferred by the
konzoleto-uklad service until nothing is running in Game Mode (konsole-deck/steam-input/uklad.sh).
Message language: KONZOLETO_LANG=pl|en (default: from LANG; English unless it starts with pl).'
INS_E_NIE_STEAMOS_1="This does not look like SteamOS (Steam Deck). The 'deck' target changes Konsole and KWin settings;"
INS_E_NIE_STEAMOS_2='run it on a Deck or add --force.'
INS_E_ST_HOST='host:  %s of %s herdr-* scripts linked into %s'
INS_E_ST_DECK_JEST='deck:  Konsole profile "Deck" installed'
INS_E_ST_DECK_BRAK='deck:  Konsole profile "Deck" is not installed (normal outside a Deck)'
INS_E_ST_PAD='pad:   Steam Input layout: %s (up to date | waiting for a Steam restart | missing)'
INS_E_NIEZNANY_CEL='Unknown target: %s'
INS_E_ST_ZGODA='steam: consent to changes: %s (tak = yes | nie = no | brak = not decided, i.e. no)'
INS_E_ST_LATKI='       Steam client patches: %s (nałożone = applied | cofnięte = reverted | nigdy = never | nie dotyczy = n/a)'
INS_E_INTRO='Installing together: full-screen Konsole with the pad layout, tmux with the clipboard%s%s. I will ask about the theme, herdr, consents to changes in Steam and Diktilo (dictation).'
INS_E_INTRO_DAEMONS=', the pad daemons salto and rado'
INS_E_INTRO_BUTIKO=', Butiko (the store that later updates konzoleto)'
INS_E_DEMON_BLAD='the %s daemon was not installed (the rest of the installation continues). Retry it alone: bash %s/install.sh %s'
jezyk_wybierz INS

pomoc() { printf '%s\n' "$INS_T_POMOC"; }

czy_steamos() { _zal_czy_steamos; }   # wspolne/zaleznosci.sh (KONZOLETO_OS_RELEASE in tests)

# an installation made under the former technical name moves first; the clone may move with it
move_former() { . "$HERE/wspolne/migrate.sh"; migrate_run "$HERE"; HERE=$(cd "$HERE" && pwd -P); }
case $cel in salto|rado|art|tryb|herdr-lokalnie|polacz|czcionka|theme|motyw|steam-zgoda|diktilo|butiko|skills|customize) move_former ;; esac

case $cel in
  deck)
    if ! czy_steamos && [ "$force" != 1 ]; then
      echo "$INS_T_NIE_STEAMOS_1" >&2
      echo "$INS_T_NIE_STEAMOS_2" >&2
      exit 1
    fi
    if [ "$uninstall" = 1 ]; then
      move_former
      # the pad daemons: only the ones konzoleto installed (an installation from another source is left alone)
      if [ "$daemons" = 1 ]; then for d in rado salto; do bash "$HERE/daemons/$d/uninstall.sh"; done; fi
      . "$HERE/wspolne/tryb.sh"
      if [ "$(tryb_stan)" = lokalnie ] || tryb_herdr_ours; then tryb_herdr_lokalnie --uninstall; fi   # the herdr that konzoleto downloaded
      . "$HERE/wspolne/companions.sh"; companion_remove diktilo quiet || true       # only the Diktilo installed from here
      bash "$HERE/menuo-deck/uninstall.sh"
      bash "$HERE/butiko/wpisy.sh" --remove       # otherwise Butiko would go on showing it as installed
      bash "$HERE/konsole-deck/uninstall.sh"
      [ "$(companion_state butiko)" != ours ] || [ "${KONZOLETO_UNINSTALLER:-}" = 1 ] || printf "$CMP_T_BUTIKO_STAYS\n" "$HERE"
      migrate_remove_links
    else
      zal_sprawdz deck || exit 1
      move_former
      [ "${KONZOLETO_BUTIKO:-}" != 0 ] || butiko=0
      with_daemons=$INS_T_INTRO_DAEMONS with_butiko=$INS_T_INTRO_BUTIKO
      [ "$daemons" = 1 ] || with_daemons=""; [ "$butiko" = 1 ] || with_butiko=""
      printf "$INS_T_INTRO\n" "$with_daemons" "$with_butiko"
      . "$HERE/wspolne/theme.sh"; theme_ask       # dark, light or day/night; saved, the next step applies it
      consent=$(mktemp)                          # "yes" here = the user agreed to shortcuts in Steam in this run
      KONZOLETO_SHORTCUT_CONSENT=$consent bash "$HERE/konsole-deck/install.sh" || { code=$?; rm -f "$consent"; exit "$code"; }
      shortcuts=$(cat "$consent"); rm -f "$consent"
      bash "$HERE/menuo-deck/install.sh"
      . "$HERE/wspolne/tryb.sh"; tryb_install "$HERE"   # herdr: on this Deck (Enter), over ssh, or later
      # the pad daemons the layout counts on (skipped with --no-daemons). "Soft": a daemon already installed from another
      # source is reported and left untouched, and a failure here does not undo the steps above.
      if [ "$daemons" = 1 ]; then
        for d in salto rado; do
          KONZOLETO_DAEMON_SOFT=1 bash "$HERE/daemons/$d/install.sh" || warn "$(printf "$INS_T_DEMON_BLAD" "$d" "$HERE" "$d")"
        done
      fi
      . "$HERE/wspolne/companions.sh"; companion_offer diktilo; companion_butiko "$butiko" "${shortcuts:-no}"
      bash "$HERE/butiko/wpisy.sh" --znaczniki
      rm -f "${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/first-run/unfinished"   # nothing left for wspolne/first_run.sh
      . "$HERE/wspolne/summary.sh"; summary_deck "$HERE" "$daemons" "$butiko"   # one closing screen: done, not done, next command (read-only)
    fi
    ;;
  host)
    exec bash "$HERE/herdr/install.sh" "${rest[@]+"${rest[@]}"}"
    ;;
  salto|rado)
    if [ "$uninstall" = 1 ]; then
      bash "$HERE/daemons/$cel/uninstall.sh"
    else
      bash "$HERE/daemons/$cel/install.sh" "${rest[@]+"${rest[@]}"}" || exit $?
    fi
    ;;
  skills)
    . "$HERE/wspolne/skills.sh"
    skills_command "${rest[@]+"${rest[@]}"}" || exit $?
    ;;
  customize)
    . "$HERE/wspolne/customize.sh"
    customize_command "${rest[@]+"${rest[@]}"}" || exit $?
    ;;
  diktilo|butiko)
    . "$HERE/wspolne/companions.sh"
    companion_command "$cel" "${rest[@]+"${rest[@]}"}" || exit $?
    # a Butiko added after konzoleto: put konzoleto on its list, as `deck` does
    if [ "$cel" = butiko ] && [ "$uninstall" = 0 ] && [ -s "${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/konsole-deck/pliki" ]; then
      bash "$HERE/butiko/wpisy.sh" --znaczniki
    fi
    ;;
  art)
    # Steam library artwork of the "konzoleto" shortcut; needs neither a closed Steam nor a restart
    art_args=(); for a in "${rest[@]+"${rest[@]}"}"; do [ "$a" = --uninstall ] || art_args+=("$a"); done
    if [ "$uninstall" = 1 ]; then art_cmd=remove; else art_cmd=install; fi
    KONZOLETO_LANG=$KONZOLETO_JEZYK python3 -B "$HERE/konsole-deck/steam-input/shortcut_art.py" "$art_cmd" \
      "${art_args[@]+"${art_args[@]}"}" || exit $?
    ;;
  status)
    echo "konzoleto $(cat "$HERE/VERSION" 2>/dev/null || echo '?')  ($HERE)"
    n=0; for f in "$HERE"/herdr/bin/*; do
      [ -f "$f" ] || continue
      l=${KONZOLETO_BIN:-$HOME/.local/bin}/${f##*/}
      [ -L "$l" ] && [ "$(readlink -f "$l")" = "$f" ] && n=$((n + 1))
    done
    printf "$INS_T_ST_HOST\n" "$n" "$(find "$HERE/herdr/bin" -maxdepth 1 -type f | wc -l)" "${KONZOLETO_BIN:-$HOME/.local/bin}"
    if [ -f "$HOME/.local/share/konsole/Deck.profile" ]; then echo "$INS_T_ST_DECK_JEST"; else echo "$INS_T_ST_DECK_BRAK"; fi
    echo "deps:  $(zal_status deck)"
    echo "       $(zal_status host)"
    printf "$INS_T_ST_PAD\n" "$(bash "$HERE/konsole-deck/steam-input/uklad.sh" stan)"
    . "$HERE/wspolne/zgoda.sh"
    printf "$INS_T_ST_ZGODA\n" "$(zgoda_krotko)"
    latki=$(PYTHONIOENCODING=utf-8 python3 -B "$HERE/konsole-deck/steam-input/apply_neptune.py" stan 2>/dev/null) || latki=""
    printf "$INS_T_ST_LATKI\n" "${latki:-nie dotyczy}"
    . "$HERE/wspolne/daemon.sh"
    for d in $DAEMON_NAMES; do daemon_status_line "$d"; done
    . "$HERE/wspolne/tryb.sh"; tryb_pokaz
    ;;
  tryb)
    . "$HERE/wspolne/tryb.sh"
    tryb_polecenie "${rest[@]+"${rest[@]}"}" || exit $?
    ;;
  herdr-lokalnie)
    . "$HERE/wspolne/tryb.sh"
    if [ "$uninstall" = 1 ]; then tryb_herdr_lokalnie --uninstall; else ZAL_HERDR_COMES=1 zal_sprawdz host || exit 1; tryb_herdr_lokalnie || exit 1; fi
    ;;
  polacz)
    . "$HERE/wspolne/tryb.sh"
    tryb_polacz "${rest[@]+"${rest[@]}"}" || exit $?
    ;;
  czcionka)
    . "$HERE/wspolne/czcionka.sh"
    if [ "$uninstall" = 1 ]; then czc_polecenie --uninstall; else czc_polecenie "${rest[@]+"${rest[@]}"}" || exit $?; fi
    ;;
  theme|motyw)
    KOMPONENT=konsole-deck; . "$HERE/wspolne/kopia.sh"
    . "$HERE/wspolne/theme.sh"
    theme_command "$HERE" "$force" "${rest[@]+"${rest[@]}"}" || exit $?
    ;;
  steam-zgoda)
    . "$HERE/wspolne/zgoda.sh"
    zgoda_polecenie "$HERE" "${rest[@]+"${rest[@]}"}" || exit $?
    ;;
  doctor)
    . "$HERE/wspolne/doctor.sh"
    doctor_uruchom "${rest[@]+"${rest[@]}"}" || exit $?
    ;;
  -h|--help|help|"")
    pomoc; [ -n "$cel" ] || exit 2
    ;;
  *)
    printf "$INS_T_NIEZNANY_CEL\n" "$cel" >&2; pomoc >&2; exit 2
    ;;
esac
