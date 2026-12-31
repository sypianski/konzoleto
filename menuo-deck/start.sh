#!/usr/bin/env bash
# start.sh — pierwsze polecenie sesji tmux „lokalnie” w Konsole, GDY wybrano tryb (TASK-13; ~/.config/konzoleto/tryb).
# Bez pliku trybu fish conf.d/menuo-deck.fish w ogóle tego skryptu nie woła (zachowanie sprzed TASK-13).
# Instalowany do ~/.config/menuo-deck/start.sh (obok jezyk.sh) przez menuo-deck/install.sh.
#
#   lokalnie  uruchamia herdr z ~/.local/bin (albo z PATH)
#   ssh       ssh -t <alias z ~/.config/konzoleto/host, domyślnie konzoleto-host> i herdr po drugiej stronie; to ten sam
#             mechanizm, którego używa autor (herdr działa na hoście, Deck wysyła klawisze przez ssh, LC_URZADZENIE z SetEnv).
#             `herdr --remote` wymagałby herdr także na Decku, więc go nie używamy.
#   brak      jedno zdanie: akordy pada bez herdr nie są obsługiwane
# Po wyjściu z herdr / ssh (albo gdy się nie uda) zostajesz w zwykłej powłoce w tej samej karcie, nigdy z zamkniętą kartą.
set -u
D=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
if [ -r "$D/jezyk.sh" ]; then . "$D/jezyk.sh"; else jezyk_wybierz() { :; }; fi

MS_T_BRAK='konzoleto: akordy pada nie są obsługiwane bez herdr; uruchom `bash install.sh tryb` (w katalogu konzoleto, zwykle ~/src/konzoleto).'
MS_T_BRAK_HERDR='konzoleto: tryb „lokalnie”, ale nie ma herdr w %s ani w PATH; uruchom `bash install.sh herdr-lokalnie` (zwykle w ~/src/konzoleto).'
MS_T_SSH_BLAD='konzoleto: połączenie z %s się nie udało (kod %s). Diagnoza: `bash install.sh doctor`; ponów ręcznie: ssh -t %s'
MS_T_HOST_BEZ_HERDR='konzoleto: na hoście nie ma herdr — zostajesz w jego powłoce.'
MS_E_BRAK='konzoleto: pad chords are not handled without herdr; run `bash install.sh tryb` (in the konzoleto directory, usually ~/src/konzoleto).'
MS_E_BRAK_HERDR='konzoleto: mode "lokalnie", but there is no herdr in %s or in PATH; run `bash install.sh herdr-lokalnie` (usually in ~/src/konzoleto).'
MS_E_SSH_BLAD='konzoleto: connecting to %s failed (code %s). Diagnose: `bash install.sh doctor`; retry by hand: ssh -t %s'
MS_E_HOST_BEZ_HERDR='konzoleto: there is no herdr on the host — you stay in its shell.'
jezyk_wybierz MS

cfg=${XDG_CONFIG_HOME:-$HOME/.config}/konzoleto
bin=${KONZOLETO_BIN:-$HOME/.local/bin}
tryb=""; [ -r "$cfg/tryb" ] && { read -r tryb < "$cfg/tryb" || true; }
tryb=${tryb//[[:space:]]/}

case $tryb in
  lokalnie)
    if [ -x "$bin/herdr" ]; then "$bin/herdr"
    elif command -v herdr >/dev/null 2>&1; then herdr
    else printf "$MS_T_BRAK_HERDR\n" "$bin"; fi
    ;;
  ssh)
    host=""; [ -r "$cfg/host" ] && { read -r host < "$cfg/host" || true; }
    host=${host//[[:space:]]/}; host=${host:-konzoleto-host}
    # zdalna powłoka logowania bywa fishem: całe polecenie dla sh w apostrofach (sh -l czyta ~/.profile, czyli zwykle ~/.local/bin)
    zdalnie="sh -lc 'if command -v herdr >/dev/null 2>&1; then exec herdr; elif [ -x \"\$HOME/.local/bin/herdr\" ]; then exec \"\$HOME/.local/bin/herdr\"; else echo \"$MS_T_HOST_BEZ_HERDR\" >&2; exec \"\${SHELL:-sh}\" -l; fi'"
    ssh -t "$host" "$zdalnie"
    kod=$?
    # 255 = błąd samego ssh (sieć, klucz); inne kody to wyjście z herdr/powłoki na hoście
    [ "$kod" = 255 ] && printf "$MS_T_SSH_BLAD\n" "$host" "$kod" "$host"
    ;;
  brak)
    printf '%s\n' "$MS_T_BRAK"
    ;;
esac
exec "${SHELL:-bash}"
