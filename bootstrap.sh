#!/usr/bin/env bash
# bootstrap.sh — pobiera konzoleto i uruchamia instalator. Do wywołania jedną komendą:
#
#   curl -fsSL https://raw.githubusercontent.com/sypianski/konzoleto/master/bootstrap.sh | bash
#   curl -fsSL https://raw.githubusercontent.com/sypianski/konzoleto/master/bootstrap.sh | bash -s -- host
#
# Bez argumentów (pierwsza komenda) na Steam Decku (SteamOS) wybiera cel `deck` i oddaje instalatorowi terminal, żeby mógł
# zadać swoje pytania (zgody na zmiany w Steamie, czcionka, skrót „Konsole”): pod `curl … | bash` na wejściu jest sam
# skrypt, więc bez tego instalator o nic by nie zapytał. Poza Deckiem bez argumentu tylko podpowiada, co wybrać.
# Z argumentami zachowanie jest jak dawniej: trafiają do install.sh (deck | host | status, --uninstall, --dry-run…),
# a wejście zostaje nietknięte (bez pytań pod `| bash`; do skryptów i automatów).
# KONZOLETO_REPO — inny adres repo (fork, SSH); KONZOLETO_DIR — gdzie sklonować (domyślnie ~/src/konzoleto).
# KONZOLETO_TTY — terminal do pytań (domyślnie /dev/tty; pusta wartość = nie pytaj); KONZOLETO_OS_RELEASE — plik
# zamiast /etc/os-release (testy).
# Najpierw przeczytaj skrypt, zanim puścisz go przez `| bash`.
set -euo pipefail

REPO=${KONZOLETO_REPO:-https://github.com/sypianski/konzoleto.git}
DIR=${KONZOLETO_DIR:-$HOME/src/konzoleto}
# a clone from before the change of name: update that one, the installer moves it
if [ -z "${KONZOLETO_DIR:-}" ] && [ ! -e "$DIR" ] && [ -d "$HOME/src/konsoleto/.git" ]; then DIR=$HOME/src/konsoleto; fi

# Teksty wbudowane (skrypt działa przez `curl | bash`, przed sklonowaniem repo, więc nie może źródłować wspolne/jezyk.sh).
# Język jak w jezyk.sh: KONZOLETO_LANG, potem LC_ALL / LC_MESSAGES / LANG; „pl…” → polski, reszta → angielski.
_v=${KONZOLETO_LANG:-}; [ -n "$_v" ] || _v=${LC_ALL:-}; [ -n "$_v" ] || _v=${LC_MESSAGES:-}; [ -n "$_v" ] || _v=${LANG:-}
case ${_v,,} in
  pl|pl_*|pl.*|pl@*|pl-*)
    T_WYBIERZ="To nie jest Steam Deck (SteamOS), więc nie zgaduję, co zainstalować. Dopisz cel na końcu komendy:
  … | bash -s -- host     maszyna, na której działa herdr: menu, koła i skróty pada
  … | bash -s -- deck     Steam Deck: Konsole na pełnym ekranie i układ pada (poza SteamOS dodaj --force)
  … | bash -s -- status   co jest zainstalowane"
    T_DECK="Steam Deck (SteamOS): instaluję stronę Decka (install.sh deck)."
    T_BRAK_GITA="Brak gita — zainstaluj go i uruchom ponownie."
    T_AKTUALIZUJE="Aktualizuję"
    T_KLONUJE="Klonuję %s do %s" ;;
  *)
    T_WYBIERZ="This is not a Steam Deck (SteamOS), so I will not guess what to install. Add the target at the end of the command:
  … | bash -s -- host     the machine running herdr: menus, wheels and pad shortcuts
  … | bash -s -- deck     Steam Deck: full-screen Konsole and the pad layout (outside SteamOS add --force)
  … | bash -s -- status   what is installed"
    T_DECK="Steam Deck (SteamOS): installing the Deck side (install.sh deck)."
    T_BRAK_GITA="git is missing — install it and run again."
    T_AKTUALIZUJE="Updating"
    T_KLONUJE="Cloning %s into %s" ;;
esac

# No argument: on SteamOS the target is `deck` and the installer may ask its questions; elsewhere only a hint.
ASK=0
if [ $# -eq 0 ]; then
  if grep -qi '^ID=steamos' "${KONZOLETO_OS_RELEASE:-/etc/os-release}" 2>/dev/null; then
    set -- deck
    ASK=1
    echo "$T_DECK"
  else
    echo "$T_WYBIERZ" >&2
    exit 2
  fi
fi
command -v git >/dev/null || { echo "$T_BRAK_GITA" >&2; exit 1; }

if [ -d "$DIR/.git" ]; then
  echo "$T_AKTUALIZUJE $DIR"
  if git -C "$DIR" symbolic-ref -q HEAD >/dev/null; then git -C "$DIR" pull --ff-only
  else   # Butiko leaves the clone on a release tag, without a branch; checkout refuses to overwrite local changes
    git -C "$DIR" fetch origin master && git -C "$DIR" checkout -q -B master FETCH_HEAD
  fi
else
  printf "$T_KLONUJE\n" "$REPO" "$DIR"
  mkdir -p "$(dirname "$DIR")"
  git clone --depth 1 "$REPO" "$DIR"
fi

# Under `curl … | bash` the standard input is this script, not the keyboard. When the screen is a terminal and the
# terminal device can be opened, the installer gets it as its input and asks as it would when started by hand.
# Without a terminal (no screen, KONZOLETO_TTY empty) nothing changes: no questions, and the closing summary of the
# installer lists what was left out and the command for each.
TTY=${KONZOLETO_TTY-/dev/tty}
if [ "$ASK" = 1 ] && [ ! -t 0 ] && [ -t 1 ] && [ -n "$TTY" ] && { : < "$TTY"; } 2>/dev/null; then
  exec bash "$DIR/install.sh" "$@" < "$TTY"
fi
exec bash "$DIR/install.sh" "$@"
