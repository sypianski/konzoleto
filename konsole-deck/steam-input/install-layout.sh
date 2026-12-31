#!/usr/bin/env bash
# install-layout.sh — z VPS: wgrywa układy Steam Input „Konsole" (DualSense i wbudowany Deck)
# na Decka i odpala apply-on-deck.sh (restart Steama!). Log: /tmp/konsole-apply.log
# Droga zapasowa: zwykle układ stosuje sam Deck po aktualizacji z Butiko (uklad.sh, usługa konzoleto-uklad).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DECK=${DECK:-deck}
python3 "$HERE/gen_deck.py" >/dev/null
python3 "$HERE/gen_generic.py" >/dev/null
ssh $DECK 'mkdir -p ~/.config/konsole-deck/steam-input'
scp -q "$HERE"/controller_*_konsole.vdf "$HERE/apply_neptune.py" "$HERE/skrot_herdr.py" "$HERE/skrot_konsole.py" "$HERE/../../wspolne/vdf.py" "$HERE/../../wspolne/jezyk.sh" "$HERE/../../wspolne/zgoda.sh" "$HERE/apply-on-deck.sh" "$HERE/uklad.sh" $DECK:.config/konsole-deck/steam-input/
hook="$HERE/../../private/steam-closed.sh"; [ ! -f "$hook" ] || scp -q "$hook" $DECK:.config/konsole-deck/steam-input/
# po wgraniu uklad.sh zapisz: Deck wie, że ten układ już działa (usługa konzoleto-uklad z Butiko nie zrestartuje Steama drugi raz)
ssh $DECK "chmod +x ~/.config/konsole-deck/steam-input/apply-on-deck.sh && systemd-run --user --unit=konsole-apply-\$(date +%s) bash -c '~/.config/konsole-deck/steam-input/apply-on-deck.sh && bash ~/.config/konsole-deck/steam-input/uklad.sh zapisz >>/tmp/konsole-apply.log 2>&1'"
echo "apply-on-deck.sh uruchomiony na Decku (Steam się zrestartuje; log: /tmp/konsole-apply.log)"
