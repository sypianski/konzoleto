#!/usr/bin/env bash
# install-layout-when-up.sh — z VPS: czeka, aż Deck wstanie (ssh + Steam gotowy), po czym wgrywa
# układy Konsole przez install-layout.sh (restartuje Steama). Limit czekania: MAX_WAIT s (domyślnie 1800).
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
DECK=${DECK:-deck}
MAX_WAIT=${MAX_WAIT:-1800}
start=$(date +%s)

up() { ssh -o ConnectTimeout=5 -o BatchMode=yes "$DECK" 'pgrep -x steam >/dev/null' </dev/null >/dev/null 2>&1; }

echo "czekam na Decka ($DECK) i uruchomionego Steama…"
until up; do
    if (( $(date +%s) - start > MAX_WAIT )); then echo "Deck nie wstał w ${MAX_WAIT} s — przerywam, nic nie wgrano"; exit 1; fi
    sleep 5
done
echo "Deck gotowy po $(( $(date +%s) - start )) s; chwila na dokończenie startu Steama…"
sleep 25
up || { echo "Steam zniknął — przerywam"; exit 1; }
exec "$HERE/install-layout.sh"
