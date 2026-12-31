#!/usr/bin/env bash
# wpisy.sh — podpina wpisy konzoleto w Butiko: kopiuje butiko/apps.d/*.toml do ~/.config/butiko/apps.d/ (tylko gdy się
# różnią). Wpis o tym samym `id` zastępuje wpis z manifestu Butiko, a apps.d przeżywa samoaktualizację Butiko, więc
# zmiana opisu, `paths` czy przepisu w repo dociera na Decka razem z aktualizacją, bez nowego wydania Butiko.
# Woła go przepis (butiko/nakladka.sh) i `install.sh deck`. Bez Butiko na Decku nic nie robi.
# The entries of the pad daemons (saltilo-deck.toml, rado-deck.toml) are copied only when daemon_butiko_entry
# (wspolne/daemon.sh) allows: never over an entry that points at another repo, never when the daemon was installed from
# another source. KONZOLETO_BUTIKO_DAEMONS forces (1, or the daemon names) or forbids (0) it. With --znaczniki a daemon is
# marked as installed only when konzoleto installed it and its entry is on the list.
#   bash butiko/wpisy.sh [--znaczniki | --remove]
# --remove (install.sh deck --uninstall): takes away the entries of this repo and Butiko's markers of what was installed
# from it. An entry that Butiko also has in its own manifest is then shown as not installed; without one it
# disappears from the list. A daemon that is still installed keeps both. Entries that point at another repo and markers of commits from another repo stay.
# --znaczniki: dodatkowo zapisuje ~/.local/state/butiko/<id>.commit = HEAD klonu, czyli „zainstalowane na tym commicie”
# (dla instalacji spoza Butiko: `install.sh deck`). Tylko gdy klon leży tam, gdzie wpisy go szukają (~/src/konzoleto).
set -euo pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
. "$HERE/wspolne/daemon.sh"   # daemon_for_id, daemon_butiko_entry, daemon_ours; loads jezyk.sh
WPI_T_BRAK_BUTIKO='(Butiko nie jest zainstalowane — wpisy pominięte)'
WPI_T_WPIS='Wpis %s w Butiko zaktualizowany'
WPI_T_KLON='(klon nie w ~/src/konzoleto — znaczniki Butiko pominięte)'
WPI_T_ZNACZNIKI='Butiko: konzoleto oznaczone jako zainstalowane (%s)'
WPI_T_REMOVED='Butiko: konzoleto oznaczone jako niezainstalowane'
WPI_T_DEMON_POMINIETY='(%s jest na tym Decku zarządzany z innego źródła — wpis konzoleto w Butiko pominięty)'
WPI_E_BRAK_BUTIKO='(Butiko is not installed — entries skipped)'
WPI_E_WPIS='Butiko entry %s updated'
WPI_E_KLON='(clone is not in ~/src/konzoleto — Butiko markers skipped)'
WPI_E_ZNACZNIKI='Butiko: konzoleto marked as installed (%s)'
WPI_E_REMOVED='Butiko: konzoleto marked as not installed'
WPI_E_DEMON_POMINIETY='(%s on this Deck is managed from another source — the konzoleto entry in Butiko skipped)'
jezyk_wybierz WPI
CFG="$HOME/.config/butiko"

if [ "${1:-}" = --remove ]; then
  removed=0
  for f in "$HERE"/butiko/apps.d/*.toml; do
    id=${f##*/}; id=${id%.toml}
    daemon=$(daemon_for_id "$id")
    if [ -n "$daemon" ] && daemon_ours "$daemon"; then continue; fi      # still installed (deck --uninstall --no-daemons)
    t=$CFG/apps.d/$id.toml; mark=$HOME/.local/state/butiko/$id
    ours=0
    if [ -f "$t" ]; then
      grep -qE '^path[[:space:]]*=[[:space:]]*"~/src/kon[sz]oleto"' "$t" || continue     # managed from another repo
      ours=1; rm -f "$t"; removed=1
    fi
    [ -f "$mark.commit" ] || continue
    commit=$(head -n 1 "$mark.commit")
    if [ "$ours" = 1 ] || { [[ $commit =~ ^[0-9a-f]+$ ]] && git -C "$HERE" cat-file -e "$commit^{commit}" 2>/dev/null; }; then
      rm -f "$mark.commit" "$mark.failed" "$mark.skip"; removed=1
    fi
  done
  [ "$removed" = 0 ] || echo "$WPI_T_REMOVED"
  exit 0
fi
[ -d "$CFG" ] || { echo "$WPI_T_BRAK_BUTIKO"; exit 0; }

mkdir -p "$CFG/apps.d"
for f in "$HERE"/butiko/apps.d/*.toml; do
  t="$CFG/apps.d/${f##*/}"
  id=${f##*/}; daemon=$(daemon_for_id "${id%.toml}")
  if [ -n "$daemon" ] && ! daemon_butiko_entry "$daemon"; then printf "$WPI_T_DEMON_POMINIETY\n" "$daemon"; continue; fi
  cmp -s "$f" "$t" && continue
  install -m644 "$f" "$t"
  printf "$WPI_T_WPIS\n" "${f##*/}"
done

if [ "${1:-}" = --znaczniki ]; then
  [ "$(readlink -f "$HOME/src/konzoleto")" = "$HERE" ] || { echo "$WPI_T_KLON"; exit 0; }
  head=$(git -C "$HERE" rev-parse HEAD)
  mkdir -p "$HOME/.local/state/butiko"
  for f in "$HERE"/butiko/apps.d/*.toml; do
    id=$(sed -n 's/^id = "\(.*\)"$/\1/p' "$f" | head -1)
    [ -n "$id" ] || continue
    # a daemon counts as installed only when its entry is on the list and konzoleto installed it
    daemon=$(daemon_for_id "$id")
    if [ -n "$daemon" ] && { ! cmp -s "$f" "$CFG/apps.d/${f##*/}" || ! daemon_ours "$daemon"; }; then continue; fi
    echo "$head" > "$HOME/.local/state/butiko/$id.commit"
  done
  printf "$WPI_T_ZNACZNIKI\n" "${head:0:7}"
fi
