# summary.sh — the closing screen of `install.sh deck`: what was done, what was left out (and why), which command is next.
# To `source`:   . "$HERE/wspolne/summary.sh"; summary_deck "$HERE" [0 = --no-daemons] [0 = --no-butiko]
#
# The installers above it print their own messages as they go; with several questions in between they scroll away. This
# is the one screen that stays: it reads the state the installers left (the same read-only helpers as `install.sh status`
# and doctor) and changes nothing. It is printed with and without a terminal, so an installation started without one
# (no questions asked, nothing consented to) still ends with the list of what to run next.

SUM_REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
. "$SUM_REPO/wspolne/jezyk.sh"
. "$SUM_REPO/wspolne/zgoda.sh"      # zgoda_stan, ZGODA_KLUCZE, ZGO_T_BRAK_*
. "$SUM_REPO/wspolne/czcionka.sh"   # czc_stan, CZC_FONT
. "$SUM_REPO/wspolne/tryb.sh"       # tryb_stan
. "$SUM_REPO/wspolne/theme.sh"      # theme_current
. "$SUM_REPO/wspolne/companions.sh" # companion_state, companion_available
. "$SUM_REPO/wspolne/konsole_version.sh"
. "$SUM_REPO/wspolne/customize.sh"  # CUS_CONFIG
. "$SUM_REPO/wspolne/daemon.sh"     # DAEMON_NAMES, daemon_source (read-only: whose installation a pad daemon is)

# --- teksty (PL w SUM_T_*, EN w SUM_E_*; wybór języka: jezyk.sh) --------------------------------------------------------
SUM_T_TITLE='konzoleto %s: instalacja na Decku zakończona'
SUM_T_DONE='Zrobione:'
SUM_T_NOT_DONE='Nie zrobione:'
SUM_T_NOTHING='nic, wszystko gotowe'
SUM_T_NEXT='Co dalej:'
SUM_T_KONSOLE='Konsole na pełnym ekranie i bez pasków: profil „Deck”, motyw %s'
SUM_T_RC='skróty Konsole, które kolidują z padem, wyłączone; paski narzędzi ukryte'
SUM_T_TMUX='tmux ze schowkiem (menuo-deck)'
SUM_T_FONT='czcionka %s'
SUM_T_LAYOUT='układ pada wgrany do Steama'
SUM_T_LAYOUT_WAITS='układ pada przygotowany; zacznie działać po restarcie Steama'
SUM_T_STEAM_SHORTCUT='skrót „konzoleto” w bibliotece Steama, z układem pada'
SUM_T_STEAM_SHORTCUT_SOON='skrót „konzoleto” w Steamie: będzie gotowy po najbliższym restarcie Steama'
SUM_T_CONSENT='zgoda na zmiany w Steamie: %s'
SUM_T_MODE='herdr: tryb „%s”'
SUM_T_DAEMONS='demony pada: %s'
SUM_T_D_SALTO='salto (L4/R4 = przełączanie aplikacji)'
SUM_T_D_SALTO_NO_CEF='salto (L4/R4 = przełączanie aplikacji; bez zgody „debug” nie łączy się ze Steamem)'
SUM_T_D_RADO='rado (R2 + lewa gałka = przewijanie, stuknięcie R2 = skok do agenta)'
SUM_T_DIKTILO='Diktilo (dyktowanie): stuknięcie View'
SUM_T_BUTIKO='Butiko: sklep, który aktualizuje konzoleto przyciskiem „Aktualizuj” (w menu aplikacji trybu pulpitu; w Steamie, jeśli była zgoda na skrót)'
SUM_T_NO_BUTIKO='Butiko nie jest zainstalowane%s: konzoleto aktualizujesz, uruchamiając ponownie tę samą komendę instalacji'
SUM_T_BUTIKO_SKIPPED=' (--no-butiko)'
SUM_T_N_BUTIKO='bash %s/install.sh butiko        # Butiko, sklep z aktualizacjami'
SUM_T_NO_DIKTILO='Diktilo (dyktowanie pod View) nie jest zainstalowane'
SUM_T_N_DIKTILO='bash %s/install.sh diktilo       # dyktowanie (osobny program, zapyta o zgodę)'
SUM_T_NO_CONSENT='bez zgody „%s”: %s'
SUM_T_NO_RC='skróty Konsole, które kolidują z padem, zostały, a paski narzędzi mogą być widoczne: Konsole jest w innej wersji niż %s, dla której są przygotowane pliki'
SUM_T_NO_FONT='czcionki %s nie ma (bez zgody na pobranie): Konsole używa zastępczej'
SUM_T_NO_LAYOUT='układ pada nie jest wgrany do Steama'
SUM_T_NO_STEAM_SHORTCUT='skrótu „konzoleto” w Steamie nie ma (bez zgody): w trybie gry nie ma czego uruchomić'
SUM_T_NO_STEAM='nie widać konta Steama, więc skrót „konzoleto” i układ pada czekają: zaloguj się w Steamie i zainstaluj ponownie'
SUM_T_NO_DAEMON_OTHER='demon %s jest zainstalowany z innego źródła: zostawiony bez zmian'
SUM_T_NO_DAEMON_SKIPPED='demon %s pominięty (--no-daemons): %s'
SUM_T_NO_DAEMON='demon %s nie jest zainstalowany: %s'
SUM_T_W_SALTO='L4/R4 nie przełączają aplikacji'
SUM_T_W_RADO='R2 + lewa gałka nie przewija w Konsole, stuknięcie R2 nie skacze do agenta'
SUM_T_NO_MODE='nie wybrano, skąd Konsole bierze herdr (menu i koła pada działają dopiero z herdr)'
SUM_T_N_MODE='bash %s/install.sh tryb          # skąd herdr: na tym urządzeniu albo przez ssh'
SUM_T_N_CONSENT='bash %s/install.sh steam-zgoda   # zgody na zmiany w Steamie'
SUM_T_N_FONT='bash %s/install.sh czcionka      # pobranie czcionki'
SUM_T_N_STEAM_SHORTCUT='KONZOLETO_SKROT=1 bash %s/install.sh deck   # skrót „konzoleto” w Steamie'
SUM_T_N_DAEMON='bash %s/install.sh %s            # demon %s'
SUM_T_N_DAEMON_TAKEOVER='bash %s/install.sh %s --take-over   # tylko jeśli chcesz zastąpić tamtą instalację %s wersją z konzoleto'
SUM_T_N_REOPEN='zamknij wszystkie okna Konsole i otwórz ją ponownie'
SUM_T_N_CUSTOMIZE='bash %s/install.sh customize     # prompt, którym Twój agent dopasuje menu do Ciebie (przy ssh: na tamtej maszynie)'
SUM_T_N_MORE='bash %s/install.sh doctor        # gdy coś nie działa;  --help: pozostałe polecenia (motyw, status)'

SUM_E_TITLE='konzoleto %s: installation on the Deck finished'
SUM_E_DONE='Done:'
SUM_E_NOT_DONE='Not done:'
SUM_E_NOTHING='nothing, everything is in place'
SUM_E_NEXT='What next:'
SUM_E_KONSOLE='Konsole full screen and without bars: profile "Deck", theme %s'
SUM_E_RC='Konsole shortcuts that collide with the pad switched off; toolbars hidden'
SUM_E_TMUX='tmux with clipboard (menuo-deck)'
SUM_E_FONT='font %s'
SUM_E_LAYOUT='pad layout applied in Steam'
SUM_E_LAYOUT_WAITS='pad layout prepared; it starts working after a Steam restart'
SUM_E_STEAM_SHORTCUT='"konzoleto" shortcut in the Steam library, with the pad layout'
SUM_E_STEAM_SHORTCUT_SOON='"konzoleto" shortcut in Steam: it will be ready after the next Steam restart'
SUM_E_CONSENT='consent to Steam changes: %s'
SUM_E_MODE='herdr: mode "%s"'
SUM_E_DAEMONS='pad daemons: %s'
SUM_E_D_SALTO='salto (L4/R4 = switching apps)'
SUM_E_D_SALTO_NO_CEF='salto (L4/R4 = switching apps; without the consent "debug" it does not contact Steam)'
SUM_E_D_RADO='rado (R2 + left stick = scrolling, a tap of R2 = jump to the agent)'
SUM_E_DIKTILO='Diktilo (dictation): a tap of View'
SUM_E_BUTIKO='Butiko: the store that updates konzoleto with an "Update" button (in the application menu of Desktop Mode; in Steam, if you agreed to shortcuts)'
SUM_E_NO_BUTIKO='Butiko is not installed%s: update konzoleto by running the same install command again'
SUM_E_BUTIKO_SKIPPED=' (--no-butiko)'
SUM_E_N_BUTIKO='bash %s/install.sh butiko        # Butiko, the store with updates'
SUM_E_NO_DIKTILO='Diktilo (dictation under View) is not installed'
SUM_E_N_DIKTILO='bash %s/install.sh diktilo       # dictation (a separate program, asks for consent)'
SUM_E_NO_CONSENT='without the consent "%s": %s'
SUM_E_NO_RC='Konsole shortcuts that collide with the pad are still there and toolbars may be visible: Konsole is not version %s, which the prepared files are for'
SUM_E_NO_FONT='the font %s is missing (no consent to download it): Konsole uses a fallback'
SUM_E_NO_LAYOUT='the pad layout is not applied in Steam'
SUM_E_NO_STEAM_SHORTCUT='no "konzoleto" shortcut in Steam (no consent): Game Mode has nothing to launch'
SUM_E_NO_STEAM='no Steam account found, so the "konzoleto" shortcut and the pad layout are waiting: log in to Steam and install again'
SUM_E_NO_DAEMON_OTHER='the %s daemon is installed from another source: left as it is'
SUM_E_NO_DAEMON_SKIPPED='the %s daemon was skipped (--no-daemons): %s'
SUM_E_NO_DAEMON='the %s daemon is not installed: %s'
SUM_E_W_SALTO='L4/R4 do not switch apps'
SUM_E_W_RADO='R2 + left stick does not scroll in Konsole, a tap of R2 does not jump to the agent'
SUM_E_NO_MODE='not chosen yet where Konsole gets herdr from (the pad menus and wheels need herdr)'
SUM_E_N_MODE='bash %s/install.sh tryb          # where herdr runs: on this device or over ssh'
SUM_E_N_CONSENT='bash %s/install.sh steam-zgoda   # consents to Steam changes'
SUM_E_N_FONT='bash %s/install.sh czcionka      # download the font'
SUM_E_N_STEAM_SHORTCUT='KONZOLETO_SKROT=1 bash %s/install.sh deck   # "konzoleto" shortcut in Steam'
SUM_E_N_DAEMON='bash %s/install.sh %s            # the %s daemon'
SUM_E_N_DAEMON_TAKEOVER='bash %s/install.sh %s --take-over   # only if you want to replace that installation of %s with the one from konzoleto'
SUM_E_N_REOPEN='close all Konsole windows and open it again'
SUM_E_N_CUSTOMIZE='bash %s/install.sh customize     # a prompt with which your agent fits the menu to you (over ssh: on that machine)'
SUM_E_N_MORE='bash %s/install.sh doctor        # when something does not work;  --help: other commands (theme, status)'
jezyk_wybierz SUM

# _sum_installed COMPONENT PATH — was PATH put there by the installer of COMPONENT (state file of wspolne/kopia.sh)
_sum_installed() {
  grep -qxF "$(realpath -ms "$2")" "${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/$1/pliki" 2>/dev/null
}

# summary_deck REPO [DAEMONS] [BUTIKO] — prints the screen; always status 0 (a summary must not turn a finished installation into
# an error). DAEMONS = 0 when this run left the pad daemons out (--no-daemons); they are reported from what is on the
# machine either way.
summary_deck() {
  local repo=$1 with_daemons=${2:-1} with_butiko=${3:-1} did=() missing=() next=() k granted="" line state steam_input d daemons=""
  steam_input=$repo/konsole-deck/steam-input

  if _sum_installed konsole-deck "$HOME/.local/share/konsole/Deck.profile"; then
    did+=("$(printf "$SUM_T_KONSOLE" "$(theme_current)")")
  fi
  if _sum_installed konsole-deck "$HOME/.local/share/kxmlgui5/konsole/sessionui.rc"; then
    did+=("$SUM_T_RC")
  else
    missing+=("$(printf "$SUM_T_NO_RC" "$(konsole_versions "$repo/konsole-deck/kxmlgui/KONSOLE_WERSJA")")")
  fi
  if _sum_installed menuo-deck "$HOME/.config/menuo-deck/tmux.conf"; then did+=("$SUM_T_TMUX"); fi

  case $(czc_stan 2>/dev/null || true) in
    brak) missing+=("$(printf "$SUM_T_NO_FONT" "$CZC_FONT")"); next+=("$(printf "$SUM_T_N_FONT" "$repo")") ;;
    *)    did+=("$(printf "$SUM_T_FONT" "$CZC_FONT")") ;;
  esac

  case $(bash "$steam_input/uklad.sh" stan 2>/dev/null || true) in
    aktualny) did+=("$SUM_T_LAYOUT") ;;
    czeka)    did+=("$SUM_T_LAYOUT_WAITS") ;;
    *)        missing+=("$SUM_T_NO_LAYOUT") ;;
  esac

  state=$(bash "$steam_input/uklad.sh" skrot-stan 2>/dev/null || true)
  if [ "$state" = gotowy ] || [ "$state" = legacy-name ]; then   # legacy-name: a hand-made "Konsole" shortcut with the layout
    did+=("$SUM_T_STEAM_SHORTCUT")
  elif [ "$state" = brak-steama ]; then
    missing+=("$SUM_T_NO_STEAM")
  elif [ -e "${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/konsole-deck-uklad/skrot-konsole" ]; then
    did+=("$SUM_T_STEAM_SHORTCUT_SOON")
  else
    missing+=("$SUM_T_NO_STEAM_SHORTCUT"); next+=("$(printf "$SUM_T_N_STEAM_SHORTCUT" "$repo")")
  fi

  # the pad daemons: installed by konzoleto (one line), or left out with the reason and the command for each
  for d in $DAEMON_NAMES; do
    case $(daemon_source "$d") in
      konzoleto)
        if [ "$d" = rado ]; then line=$SUM_T_D_RADO
        elif zgoda_tak debug; then line=$SUM_T_D_SALTO
        else line=$SUM_T_D_SALTO_NO_CEF; fi
        daemons="${daemons:+$daemons, }$line" ;;
      other)
        missing+=("$(printf "$SUM_T_NO_DAEMON_OTHER" "$d")")
        next+=("$(printf "$SUM_T_N_DAEMON_TAKEOVER" "$repo" "$d" "$d")") ;;
      *)
        if [ "$d" = rado ]; then line=$SUM_T_W_RADO; else line=$SUM_T_W_SALTO; fi
        if [ "$with_daemons" = 0 ]; then missing+=("$(printf "$SUM_T_NO_DAEMON_SKIPPED" "$d" "$line")")
        else missing+=("$(printf "$SUM_T_NO_DAEMON" "$d" "$line")"); fi
        next+=("$(printf "$SUM_T_N_DAEMON" "$repo" "$d" "$d")") ;;
    esac
  done
  [ -z "$daemons" ] || did+=("$(printf "$SUM_T_DAEMONS" "$daemons")")

  line=$(companion_error diktilo)
  if [ "$(companion_state diktilo)" = ours ] && [ -n "$line" ] && ! systemctl --user is-active --quiet diktilo.service 2>/dev/null; then missing+=("$line")
  elif [ "$(companion_state diktilo)" != absent ]; then did+=("$SUM_T_DIKTILO")
  elif companion_available diktilo; then missing+=("$SUM_T_NO_DIKTILO"); next+=("$(printf "$SUM_T_N_DIKTILO" "$repo")"); fi

  if [ "$(companion_state butiko)" != absent ]; then did+=("$SUM_T_BUTIKO")
  elif companion_available butiko; then
    if [ "$with_butiko" = 0 ]; then line=$SUM_T_BUTIKO_SKIPPED; else line=$(companion_error butiko); line=${line:+ ($line)}; fi
    missing+=("$(printf "$SUM_T_NO_BUTIKO" "$line")"); next+=("$(printf "$SUM_T_N_BUTIKO" "$repo")")
  fi

  for k in $ZGODA_KLUCZE; do
    if [ "$(zgoda_stan "$k")" = tak ]; then
      granted="${granted:+$granted, }$k"
    else
      case $k in debug) line=$ZGO_T_BRAK_DEBUG ;; latki) line=$ZGO_T_BRAK_LATKI ;; *) line=$ZGO_T_BRAK_RESTART ;; esac
      line=${line#"${line%%[![:space:]-]*}"}   # the texts of zgoda.sh come as list items ("  - …")
      missing+=("$(printf "$SUM_T_NO_CONSENT" "$k" "$line")")
    fi
  done
  [ -z "$granted" ] || did+=("$(printf "$SUM_T_CONSENT" "$granted")")
  [ "$granted" = "${ZGODA_KLUCZE// /, }" ] || next+=("$(printf "$SUM_T_N_CONSENT" "$repo")")

  state=$(tryb_stan)
  if [ -n "$state" ]; then
    did+=("$(printf "$SUM_T_MODE" "$state")")
  else
    missing+=("$SUM_T_NO_MODE"); next=("$(printf "$SUM_T_N_MODE" "$repo")" "${next[@]+"${next[@]}"}")
  fi
  next+=("$SUM_T_N_REOPEN")
  case $state in lokalnie|ssh) [ -e "$CUS_CONFIG/menu.tsv" ] || next+=("$(printf "$SUM_T_N_CUSTOMIZE" "$repo")") ;; esac
  next+=("$(printf "$SUM_T_N_MORE" "$repo")")

  echo
  printf -- "── $SUM_T_TITLE ──\n" "$(cat "$repo/VERSION" 2>/dev/null || echo '?')"
  echo "$SUM_T_DONE"
  [ ${#did[@]} -eq 0 ] || printf '  ✓ %s\n' "${did[@]}"
  if [ ${#missing[@]} -eq 0 ]; then
    echo "$SUM_T_NOT_DONE $SUM_T_NOTHING"
  else
    echo "$SUM_T_NOT_DONE"
    printf '  - %s\n' "${missing[@]}"
  fi
  echo "$SUM_T_NEXT"
  k=0
  for line in "${next[@]}"; do k=$((k + 1)); printf '  %d. %s\n' "$k" "$line"; done
  return 0
}
