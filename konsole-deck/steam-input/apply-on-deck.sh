#!/usr/bin/env bash
# apply-on-deck.sh — URUCHAMIANY NA DECKU (z VPS: install-layout.sh).
# Wyłącza Steama, wgrywa układ „Konsole" (apply_neptune.py: wbudowany Deck i pady zewnętrzne) i przypisuje go skrótowi
# non-Steam „konzoleto" (do 0.3.3: „Konsole"; nasz skrót o starej nazwie dostaje tu nową). Steam czyta te pliki tylko przy starcie i nadpisuje je z
# pamięci, dlatego zapis przy wyłączonym Steamie. Łatki plików klienta (apply_neptune.py) tylko za
# zgodą „latki” (wspolne/zgoda.sh); sam restart Steama tu jest zawsze — o tym, czy wolno go zrobić samoczynnie, decyduje uklad.sh.
# Uruchamiać przez `systemd-run --user` (restart sesji zabija procesy obok).
set -u
SRC="$(cd "$(dirname "$0")" && pwd)"
LOG=${KONZOLETO_APPLY_LOG:-/tmp/konsole-apply.log}
exec >>"$LOG" 2>&1
echo "== $(date -Is) start"
STEAM=${KONZOLETO_STEAM_DIR:-$HOME/.local/share/Steam}
CZEKAJ=${KONZOLETO_STEAM_CZEKAJ:-90}   # s na wyjście Steama po -shutdown (zwykle 5–15 s)
INCOMPLETE=0   # a step below failed: the exit status is 3 (uklad.sh reports it and does not repeat the restart by itself)
POWROT=${KONZOLETO_STEAM_POWROT:-40}   # s na samoczynny powrót Steama w trybie gry

czekaj_na_wyjscie() {   # $1 = PID, $2 = dziesiąte części sekundy; kod 0, gdy proces zniknął
    local i
    for i in $(seq 1 "$2"); do kill -0 "$1" 2>/dev/null || return 0; sleep 0.1; done
    ! kill -0 "$1" 2>/dev/null
}

# Gaming Mode zwykle sam podnosi Steama; jeśli po $POWROT s go nie ma — powrót do sesji
# (without gamescope this is some desktop, not only Plasma: Steam is started again there if it was running, and the session,
# with whatever is open in it, stays)
DESKTOP=0
if ! pgrep -x 'gamescope(-wl)?' >/dev/null 2>&1; then DESKTOP=1; fi
przywroc_steama() {
    local i
    if [ "$DESKTOP" = 1 ]; then
        [ -n "$PID" ] || return 0
        pgrep -x steam >/dev/null && return 0
        echo "tryb pulpitu: uruchamiam Steama ponownie, bez zmiany trybu"
        systemd-run --user --quiet --collect steam -silent >/dev/null 2>&1 || setsid -f steam -silent </dev/null >/dev/null 2>&1
        return 0
    fi
    for i in $(seq 1 "$POWROT"); do pgrep -x steam >/dev/null && return 0; sleep 1; done
    echo "Steam nie wrócił sam — przywracam sesję Gaming Mode"; steamos-session-select gamescope
}

# Game Mode starts Steam again a fraction of a second after it exits (gamescope-session.target upholds steam-launcher.service),
# and apply_neptune.py refuses to write next to a running Steam. A runtime drop-in makes that start wait until the files are
# written. systemd itself ends the wait after $HOLD s, so a script that dies here cannot leave the Deck without Steam.
UNIT=${KONZOLETO_STEAM_UNIT:-steam-launcher.service}
HOLD=${KONZOLETO_STEAM_HOLD:-40}
RUN=${XDG_RUNTIME_DIR:-}
HOLD_FILE="$RUN/konzoleto-steam-hold"
DROP_IN="$RUN/systemd/user/$UNIT.d/konzoleto-hold.conf"
hold_steam() {
    [ "$DESKTOP" = 0 ] && [ -n "$RUN" ] && systemctl --user cat "$UNIT" >/dev/null 2>&1 || return 0
    trap release_steam EXIT
    mkdir -p "${DROP_IN%/*}" && touch "$HOLD_FILE" && printf '%s\n' '[Service]' \
        "ExecStartPre=-/bin/bash -c 'for ((i = 0; i < $((HOLD * 10)); i++)); do [ -e \"%t/konzoleto-steam-hold\" ] || exit 0; sleep 0.1; done'" \
        > "$DROP_IN" && systemctl --user daemon-reload && return 0
    echo "Steam cannot be held back: it may come back before the files are written"
}
release_steam() {
    [ -n "$RUN" ] || return 0
    rm -f "$HOLD_FILE"
    [ -f "$DROP_IN" ] || return 0
    rm -f "$DROP_IN"; rmdir "${DROP_IN%/*}" 2>/dev/null
    systemctl --user daemon-reload
}

PID=$(pgrep -x steam | head -1)
if [ -n "$PID" ]; then
    hold_steam
    echo "wyłączam Steama ($PID)"
    setsid steam -shutdown </dev/null >/dev/null 2>&1 &
    # Steam potrafi zamknąć interfejs („Shutdown” w dzienniku) i wisieć dalej (25 XI 2026: ponad minutę, czarny ekran,
    # Deck restartowany przyciskiem). Przerwanie w tym miejscu zostawiało Decka bez Steama, więc dokańczamy zamykanie:
    # TERM, potem KILL. Układ to znosi: Steam nadpisuje configsety przy wyjściu, a zabity niczego już nie zapisze.
    if ! czekaj_na_wyjscie "$PID" $((CZEKAJ * 10)); then
        echo "Steam ($PID) wisi po ${CZEKAJ} s od -shutdown — kończę go (TERM, potem KILL)"
        kill -TERM "$PID" 2>/dev/null
        czekaj_na_wyjscie "$PID" 100 || { kill -KILL "$PID" 2>/dev/null; czekaj_na_wyjscie "$PID" 50; }
    fi
    if kill -0 "$PID" 2>/dev/null; then
        echo "Steam ($PID) się nie wyłączył nawet po KILL — przerywam bez zmian"; release_steam; przywroc_steama; exit 1
    fi
    export KONZOLETO_STEAM_CLOSED=1   # apply_neptune.py: a Steam that has only just come back has not read the files yet
fi

# Skrót non-Steam „Herdr" (herdr-app): przed układami, bo apply_neptune.py przypisuje układ tylko istniejącym skrótom.
# Brak herdr-app albo błąd nie przerywa reszty.
if [ -x "$HOME/.local/bin/herdr-app" ] && [ -f "$SRC/skrot_herdr.py" ]; then
    python3 "$SRC/skrot_herdr.py" || echo "skrot_herdr.py nie powiódł się"
fi

# Skrót non-Steam „konzoleto" (TASK-28): też przed układami, bo apply_neptune.py przypisuje układ istniejącym skrótom.
# Błąd nie przerywa reszty; znacznik zamiaru zostaje, aż skrót będzie gotowy.
STAN_U="${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/konsole-deck-uklad"
if [ -f "$SRC/skrot_konsole.py" ]; then
    # The shortcut was called "Konsole" until 0.3.3: ours gets the new name here, always (same appid, so the artwork and
    # Steam's own per-app settings stay). A hand-made "Konsole" shortcut is renamed only when the user asked for it
    # (uklad.sh shortcut-take-over leaves the marker); the marker goes away once the rename went through.
    TAKE_OVER=""
    # apply_neptune.py reads the variable: only then may it replace a layout that is not ours
    [ -f "$STAN_U/shortcut-take-over" ] && { TAKE_OVER=--take-over; export KONZOLETO_TAKE_OVER=1; }
    if python3 -B "$SRC/skrot_konsole.py" rename $TAKE_OVER; then rm -f "$STAN_U/shortcut-take-over"; else echo "skrot_konsole.py rename nie powiódł się"; fi
    # a new shortcut only when the user agreed to it (the intent marker from install.sh)
    if [ -f "$STAN_U/skrot-konsole" ]; then
        python3 -B "$SRC/skrot_konsole.py" dodaj || { echo "skrot_konsole.py nie powiódł się"; INCOMPLETE=1; }
    fi
fi

# An own step of the overlay (private/steam-closed.sh, copied here by uklad.sh): some files can be written only while Steam is
# closed, and this saves a second restart. Its failure does not stop the layout.
if [ -f "$SRC/steam-closed.sh" ]; then bash "$SRC/steam-closed.sh" || echo "steam-closed.sh failed"; fi

# On a Deck where nobody has changed a layout yet Steam has not made the per-account directories: make them, or the layout is lost
for account in "$STEAM/userdata"/[1-9]*; do
    [ -d "$account" ] && mkdir -p "$STEAM/steamapps/common/Steam Controller Configs/${account##*/}/config"
done
# Wbudowany kontroler Decka (neptune): szablon „Konsole Deck" + wpisy w configsetach (Steam zamknięty)
if [ -f "$SRC/apply_neptune.py" ] && [ -f "$SRC/controller_neptune_konsole.vdf" ]; then
    python3 "$SRC/apply_neptune.py" && echo "układ Konsole Deck (neptune) wgrany" || { echo "apply_neptune.py nie powiódł się"; INCOMPLETE=1; }
fi

# Weryfikacja skrótu „konzoleto" po przypisaniu układu: znacznik znika dopiero, gdy skrót istnieje i ma układ pada
# (foreign-layout = nothing more will happen without the user's command; legacy-name = a hand-made "Konsole" shortcut with the layout: ready as well, it just keeps its name)
if [ -f "$STAN_U/skrot-konsole" ] && [ -f "$SRC/skrot_konsole.py" ]; then
    SKROT_STAN=$(python3 -B "$SRC/skrot_konsole.py" stan 2>&1 | tail -1)
    echo "skrót konzoleto: $SKROT_STAN"
    case $SKROT_STAN in
        gotowy|legacy-name|foreign-layout) rm -f "$STAN_U/skrot-konsole" ;;
        *) echo "skrót konzoleto nie jest gotowy — zamiar zostaje do następnego wgrania układu" ;;
    esac
fi

# Poprawka kodu klawiatury (sp.js, od 19 XI 2026 chunk~*.js) ma ten sam rozmiar i mtime, więc CEF dalej użyłby starego skompilowanego kodu (klawiatura ekranowa).
# Tylko przy zgodzie „latki” (TASK-16): bez niej apply_neptune.py nie łata plików klienta, więc nie ma czego odświeżać.
if [ -f "$SRC/apply_neptune.py" ] && python3 -B "$SRC/apply_neptune.py" zgoda latki; then
    find "$STEAM/config/htmlcache/Default/Code Cache/js" -maxdepth 1 -type f -delete && echo "Code Cache CEF wyczyszczony"
fi

release_steam   # the files of Steam are written

# Pasek menu Konsole: zapisany stan (Enabled) wygrywa z --fullscreen i pokazuje File/Edit/… z fokusem po F10. Konsole zapisuje go
# przy wyjściu, więc czekamy aż zniknie (restart Steama ją ubija) i dopiero wtedy wpisujemy Disabled (jak install.sh w ../).
for i in $(seq 1 100); do pgrep -x konsole >/dev/null || break; sleep 0.1; done
kwriteconfig6 --file konsolerc --group MainWindow --key MenuBar Disabled
kwriteconfig6 --file "$HOME/.local/state/konsolestaterc" --group MainWindow --key MenuBar Disabled
# skróty Konsole, które otwierały menu (Ctrl+Shift+F10 = Activate Menu, Shift+F10 = hamburger, Ctrl+Shift+M = pasek); panele
# Quick Commands / SSH Manager (Ctrl+Shift+F1/F2) są z wtyczek bez nazwy akcji, więc ich skrótów nie da się wyłączyć — omijamy je w układzie
for a in activate-menu hamburger_menu options_show_menubar; do
    kwriteconfig6 --file konsolerc --group Shortcuts --key "$a" none
done
# zapisany układ okna (State) przywracał otwarty panel Quick Commands / SSH Manager: kasujemy go, jak install.sh
kwriteconfig6 --file "$HOME/.local/state/konsolestaterc" --group MainWindow --key State --delete
echo "pasek menu Konsole: Disabled, skróty menu wyłączone, zapisany układ okna skasowany"

przywroc_steama
echo "== $(date -Is) koniec"
[ "$INCOMPLETE" = 0 ] || exit 3
