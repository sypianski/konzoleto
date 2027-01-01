#!/usr/bin/env python3
"""Układ Steam Input „Konsole Deck" dla wbudowanego kontrolera Decka (controller_neptune).

Deck jako pilot do herdr w Konsole (herdr działa na VPS, Konsole łączy się przez ssh).
Herdr dostaje skróty BEZ prefiksu, w rodzinie ctrl+alt+<litera> (patrz konfig herdr:
herdr/config-pad.toml (w repo), sekcja „Skróty bezpośrednie dla pada"). Litery są dobrane tak, by NIE były:
skrótami gamescope (Super+f n u y i o s g — wcześniejsze n/f zmieniały filtr i pełny ekran),
ctrl+h/i/j/m (Backspace/Tab/Enter w terminalu bez protokołu Kitty) ani Ctrl+Q/S (flow control Konsole).

Menu herdr jest na przytrzymaniu B (>0,3 s), bo ma je każdy pad (łopatek zwykłe pady nie mają); stuknięcie B = Esc (anuluj, wyjście z menu), przytrzymanie L3 = menu kontekstowe „narzędzia”, stuknięcie L3 = Ctrl+End (na sam dół rozmowy)
(napisy: link i książka na Decku, kopiuj komendę, wklej; tylko to, co jest dostępne), skok do agenta, który czeka, jest w menu B (akcje); stuknięcie Y = pierwszy prompt listy od razu. X kasuje znak (stuknięcie), kolejne słowa kasuje R2 + X; X trzymane = tryb „zamknij” dla D-padu. Dwa koła szybkich akcji (herdr-kolo) na gałkach:
prawa = prompty (Ctrl+F1…F8), lewa = komendy (Ctrl+Shift+F3…F6, F7, F8, F11, F12); menu „narzędzia” = przytrzymanie L3 (Ctrl+Shift+F9; nie F10: Qt wchodzi wtedy do paska menu Konsole).
Dyktowanie to View + ≡ (jedno naciśnięcie zaczyna, drugie kończy; od 2026-11-27 także w Konsole, do tego dnia był tu L2) — czyta je demon Diktilo
z hidraw, poza Steam Input, więc układ ma tylko wyciszyć zwykłe akcje obu przycisków (akord, with_chord), żeby nie poleciały Esc ani klawiatura ekranowa. L2 jest wolne. R2 przytrzymany = warstwa
przełączania: D-pad ←/→ = karta (okno) ←/→, ↑/↓ = projekt ←/→ (poprzedni/następny); z tym samym R2 lewa gałka przestaje być kołem
i wraca do przewijania (↑/↓ kółko, rado), skoku o słowo (←/→) i Ctrl+End (L3). „Wróć" (F8) i „Wklej" (Ctrl+Shift+V) są
chwilowo bez przycisku (były na L2, które od 2026-11-27 jest wolne i czeka na przypisanie; F8/herdr-wroc i skrót Konsole działają dalej).
L1/R1 = ctrl+alt+f/o (nie u: to skrót ZModem w Konsole): zmiana grupy w menu (herdr-tabmenu), poza menu bez efektu (okna i projekty są na R2 + D-pad). Łopatki jak w vivaldi-deck: L5 = zamknij okno (F6, potwierdzenie strzałkami), R5 = nowe okno (F7); górne L4/R4 nie mają akcji
w Steam Input (przełącznik aplikacji salto: L4 poprzednia, R4 następna). Stuknięcie R3 = popup zadań z backlogu (F10 → herdr-zadania), L1 + R3 = Shift+Tab (tryb Claude Code). Zoom pane nie ma przycisku (menu herdr).
L1 trzymany + przyciski twarzy (Chord): A spacja, B „?”, X kasuj linię (Ctrl+U), Y „!”; R1 trzymany + D-pad ↑ = wklej (Ctrl+Shift+V), ←/→ = skok o słowo (Ctrl+←/→), + X = kasuj słowo (Alt+Backspace); L1 trzymany + prawa gałka ↑/↓ = rozmiar czcionki Konsole, ←/→ = szerokość sidebara herdr (herdr-sidebar-krok), L1 + R3 = Shift+Tab.
Esc jest na B (View nie ma stuknięcia: PC-019), przytrzymane ≡ = F1 (ściągawka skrótów, PC-006: popup herdr-sciagawka, treść ../../herdr/sciagawka.tsv sprawdzana testem względem tego pliku; Ctrl+L przeszło do menu B › panele). Gdy zabrakło liter ctrl+alt, skrót herdr idzie na klawisz funkcyjny (F5 = otwórz projekt, F6 = zamknij okno, F7 = nowe okno, F8 = wróć, F9 = pierwszy prompt, F10 = zadania z backlogu).

Wynik: controller_neptune_konsole.vdf obok tego pliku (szablon dla apply_neptune.py).
Szablon tworzymy z klocków ../../wspolne/steaminput.py (key/inp/group) i wspolne/vdf.py — tych samych co vivaldi-deck.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "wspolne"))

import vdf  # noqa: E402
from steaminput import (CHORD_L3, CHORD_MENU, CHORD_R3, CHORD_VIEW, activator, group, inp, key,  # noqa: E402
                        press_release, with_chord, with_sciagawka)

# Zewnętrzne pady (gen_generic.py) nie mają demona frapo (czyta tylko hidraw Decka), więc View i ≡ zostają tam ze
# stuknięciem w Steam Input: Chord tłumi akcje przycisku wciśniętego jako drugi, a stuknięcie idzie przy puszczeniu
# (on_release_chord). Nieszczelność pierwszego przycisku akordu (frapo ją domyka na Decku) zostaje tam do zbadania.
# Uwaga: gen_deck ma własne on_release(bindings) niżej (aktywator Release); do akordu potrzebna jest wersja ze steaminput
# (Full_Press + atrapa Long_Press), bo Chord tłumi Full_Press i Long_Press, a NIE Release.
from steaminput import on_release as on_release_chord  # noqa: E402

PAD_VIEW = with_chord(on_release_chord(inp(key("ESCAPE", label="Esc"))), CHORD_MENU)                                 # View/Select: Esc
PAD_MENU = with_chord(with_sciagawka(inp(["controller_action SHOW_KEYBOARD, ⌨️"])), CHORD_VIEW)                     # ≡/Start: klawiatura, przytrzymanie F1

CTRL, ALT = "LEFT_CONTROL", "LEFT_ALT"
# Skos prawej gałki = dwa kierunki naraz; oba klawisze wpadały do herdr jedną porcją i drugi ginął (herdr otwiera popup
# pierwszym, a resztę porcji traci), więc koło zawsze trafiało w pole boczne. Wschód/zachód idą 40 ms później niż północ/południe.
KOLO_SKOS_MS = 40
WHEEL_REPEAT = {"hold_repeats": 1, "repeat_rate": 50, "interruptable": 0}  # jak lewa gałka w vivaldi-deck
# Tryb „Analog Emulation” nie skaluje kółka z wychyleniem (pomiar wheel-test.py: to samo tempo lekko i mocno), więc na
# wbudowanym Decku lewą gałkę ↑/↓ obsługuje rado (hidraw → xdotool, tempo wprost z wychylenia); zewnętrzne pady
# (gen_generic.py) zostają przy kółku ze Steam Input.


def herdr(letter, label):
    """Skrót bezpośredni herdr: ctrl+alt+<litera>."""
    return inp(key(CTRL, ALT, letter, label=label))


def tap_hold(tap, long):
    """Stuknięcie = tap (przy puszczeniu), przytrzymanie (>0,3 s) = long."""
    return ["activators", [["Full_Press", activator(tap)], ["Long_Press", activator(long, {"long_press_time": 300})]]]


def agent_menu():
    """B: stuknięcie = Esc (anuluj / wyjdź z menu, wszędzie; od PC-019 jedyny Esc na padzie Decka), przytrzymanie (>0,3 s) = menu herdr
    (ctrl+alt+d → herdr-menu). Menu „narzędzia” jest na przytrzymaniu L3 (stuknięcie L3 = Ctrl+End), skok do agenta w menu B (akcje)."""
    return ["activators", [
        ["Full_Press", activator(key("ESCAPE", label="Anuluj"))],
        ["Long_Press", activator(key(CTRL, ALT, "D", label="Menu herdr"), {"long_press_time": 300})],
    ]]


# Numery przycisków akordu w Steam Input (lista ModeShift_Chord_* w steamui/sp.js na Decku): A 10, B 11, X 12, Y 13.
# A trzymane = „otwórz” i X trzymane = „zamknij” dla D-padu; CHORD_Y zostaje dla próbnych szablonów (proba/).
CHORD_A, CHORD_X, CHORD_Y = 10, 12, 13


ZOOM_REPEAT = {"hold_repeats": 1, "repeat_rate": 250, "interruptable": 0}  # zmiana czcionki Konsole: co 250 ms


def on_release(bindings):
    """Akcja przy PUSZCZENIU (aktywator „release”): A i Y są też trzymane jako początek akordu z D-padem,
    więc ich własny klawisz nie może lecieć przy wciśnięciu."""
    return ["activators", [["Release", activator(bindings)]]]


# L1 trzymany to modyfikator przycisków twarzy (Chord, chord_button 1 = LeftBumper w liście ModeShift_Chord_* w sp.js):
# L1+A spacja, L1+B „?”, L1+X kasuj linię (Ctrl+U), L1+Y „!”. Ustalone próbami 4 XI 2026 (proba/gen_l1chord.py):
# Chord tłumi Full_Press i Long_Press bindingu, ale NIE Release, więc akcje A i Y (dotąd na Release) idą na
# Full_Press + atrapę Long_Press (2 s, F20, nic go nie wiąże) — samo Long_Press na tym samym przycisku odkłada Full_Press
# do puszczenia, tak jak przy B i X. Klawisz samego L1 jest jednorazowy (Start_Press), inaczej trzymany powtarza ctrl+alt+f
# i zostawia wciśnięte ctrl+alt pod znakami chordu.
CHORD_L1 = 1
L1_LAYER = {
    "button_a": key("SPACE", label="L1+A spacja"),
    "button_b": key("LEFT_SHIFT", "FORWARD_SLASH", label="L1+B ?"),
    "button_x": key(CTRL, "U", label="L1+X kasuj linię"),
    "button_y": key("LEFT_SHIFT", "1", label="L1+Y !"),
}


# R1 trzymany to drugi modyfikator (Chord, chord_button 2 = RightBumper): R1+↑ (D-pad) = Wklej (Ctrl+Shift+V, jak klawisz „Wklej”
# klawiatury ekranowej i herdr:paste; goły Ctrl+V Konsole nie wkleja), patrz dpad_north w defs(); od 2026-11-25 nie R1+X
# (decyzja usera), a X zostaje przy L1+X = kasuj linię oraz R1+X i R2+X = kasuj słowo. Mechanizm jak przy L1: klawisz samego R1 jest jednorazowy (Start_Press), inaczej trzymany
# powtarzałby ctrl+alt+o i Ctrl+Shift+V dochodziłby z doklejonym Ctrl+Alt.
# R1+←/→ (D-pad) = Ctrl+←/→, skok o słowo (od 2026-11-25), patrz dpad_west/dpad_east w defs().
CHORD_R1 = 2
R1_LAYER = {
    # R1+X = kasuj JEDNO słowo (Alt+Backspace; od 2026-11-25, decyzja usera: ten sam modyfikator co skok o słowo R1+←/→;
    # drugi, wygodniejszy akord obok R2+X). Jedno słowo na wciśnięcie X, bez powtarzania przy trzymaniu.
    "button_x": key(ALT, "BACKSPACE", label="R1+X kasuj słowo"),
    # Start an AI agent: herdr binds ctrl+alt+y to herdr-start-agent (herdr/config-pad.toml). The label in Steam still says
    # "rezerwa": changing it changes the layout and restarts Steam, so leave it for the next real change of the layout.
    "button_y": key(CTRL, ALT, "Y", label="R1+Y rezerwa"),
}


# Stuknięcie A/Y trwa krócej niż A_TAP_MS; dłuższe trzymanie to początek akordu z D-padem (A + ← = otwórz projekt) i Entera
# nie wysyła. Wcześniej atrapa miała 2 s i F20 (Steam go odrzuca), więc akord krótszy niż 2 s kończył się Enterem przy
# puszczeniu A: wybierak projektów wybierał pierwszy projekt i zamykał się od razu. Atrapa to Insert, jak w vivaldi-deck.
A_TAP_MS = 300


# R2 trzymany to trzeci modyfikator X (Chord, chord_button 6 = RightTrigger): R2+X = Alt+Backspace, kasuje JEDNO słowo na
# każde wciśnięcie X (bez hold_repeats). Stary akord ZOSTAJE (decyzja usera 2026-11-25) obok nowego R1+X (R1_LAYER).
# Numer 6 (R2) potwierdzony przez używanie. R2 nie podmienia przycisków twarzy (jego mode_shift dotyczy tylko D-padu i lewej
# gałki), więc nic się tu nie gryzie.
CHORD_R2 = 6
R2_LAYER = {
    "button_x": key(ALT, "BACKSPACE", label="R2+X kasuj słowo"),
}


def with_bumper_chords(spec, l1=None, r1=None):
    """Aktywatory przycisku (lista „activators”) + Chord z trzymanym L1 / R1 (rezerwy: klawisz wiązany w herdr z „true”)."""
    acts = list(spec[1])
    if l1:
        acts.append(["Chord", activator(l1, {"chord_button": CHORD_L1})])
    if r1:
        acts.append(["Chord", activator(r1, {"chord_button": CHORD_R1})])
    return ["activators", acts]


def release_to_full_press(acts):
    """Release → Full_Press + atrapa Long_Press (patrz L1_LAYER); pozostałe aktywatory bez zmian."""
    out = []
    for kind, body in acts:
        if kind == "Release":
            out += [["Full_Press", body], ["Long_Press", activator(key("INSERT", label="nic"), {"long_press_time": A_TAP_MS})]]
        else:
            out.append([kind, body])
    return out


def with_l1_layer(buttons):
    """Każdy przycisk twarzy dostaje Chord z trzymanym L1 (L1_LAYER), a te z R1_LAYER i R2_LAYER także z trzymanym R1 / R2."""
    def chords(name):
        acts = [["Chord", activator(L1_LAYER[name], {"chord_button": CHORD_L1})]]
        if name in R1_LAYER:
            acts.append(["Chord", activator(R1_LAYER[name], {"chord_button": CHORD_R1})])
        if name in R2_LAYER:
            acts.append(["Chord", activator(R2_LAYER[name], {"chord_button": CHORD_R2})])
        return acts
    return {name: ["activators", release_to_full_press(spec[1]) + chords(name)] for name, spec in buttons.items()}


def kolo_stick(mods, side, press, release):
    """Gałka jako koło szybkich akcji (herdr-kolo): wychylenie ↑ → ↓ ← = klawisze `press` (z modyfikatorami `mods`), puszczenie
    tego kierunku = klawisze `release`. Prawa gałka: Ctrl+F1…F4 / F5…F8 (koło „prompty”). Lewa: Ctrl+Shift+F3…F6 / F7, F8, F11, F12
    (koło „komendy”): Konsole zajmuje Ctrl+Shift+F1 (panel Quick Commands), F2 (SSH Manager) i F10 (aktywuj menu), więc te omijamy.
    Popup rozpoznaje gałkę po modyfikatorze, otwiera go skrót z config.toml."""
    names = [("dpad_north", "↑", 0), ("dpad_east", "→", KOLO_SKOS_MS), ("dpad_south", "↓", 0), ("dpad_west", "←", KOLO_SKOS_MS)]
    return {
        name: press_release(key(*mods, press[i], label=f"Koło {side} {arrow}"), key(*mods, release[i]), delay)
        for i, (name, arrow, delay) in enumerate(names)
    }


STICK_CHORD_KEYS = ((CHORD_Y, "praca", ("F1", "F2", "F3", "F4")), (CHORD_X, "sesja", ("F5", "F6", "F7", "F8")))


def with_stick_chords(inputs):
    """Koła „praca” (Y trzymane + lewa gałka) i „sesja” (X trzymane + lewa gałka): każdy kierunek ↑ → ↓ ← dostaje Chord z
    Alt+Shift+F1…F4 (Y) albo F5…F8 (X), a popup (herdr-menu koło KIERUNEK ZESTAW) otwiera skrót z config.toml. Chord tłumi
    Start_Press koła „komendy” na tym kierunku (potwierdzone na żywo 2026-11-25: lewa gałka z A/B/X/Y daje sam znak akordu, koło
    się nie otwiera; puszczenie gałki wysyła jak zwykle Ctrl+Shift+F7/F8/F11/F12, w herdr „true”). Skosy: po otwarciu koła
    D-pad przesuwa zaznaczenie (↗ = ↑ potem →), bo gałka z akordem daje tylko cztery kierunki."""
    out = dict(inputs)
    for i, name in enumerate(("dpad_north", "dpad_east", "dpad_south", "dpad_west")):
        acts = list(inputs[name][1])
        for chord, zestaw, keys in STICK_CHORD_KEYS:
            settings = {"chord_button": chord}
            if name in ("dpad_east", "dpad_west"):                 # jak w kole bez akordu (kolo_stick): skos zaczyna się od N/S, E/W 40 ms później
                settings["delay_start"] = KOLO_SKOS_MS
            acts.append(["Chord", activator(key(ALT, "LEFT_SHIFT", keys[i], label=f"Koło {zestaw} {'↑→↓←'[i]}"), settings)])
        out[name] = ["activators", acts]
    return out


def chorded(arrow, open_=None, close=None, r1=None):
    """Kierunek D-padu: sam = strzałka, z trzymanym A = „otwórz” (open_), z trzymanym X = „zamknij” (close),
    z trzymanym R1 = r1 (CHORD_R1; klawisz samego R1 jest jednorazowy, więc nie gryzie się z akordem)."""
    acts = [["Full_Press", activator(key(arrow))]]
    if open_:
        acts.append(["Chord", activator(open_, {"chord_button": CHORD_A})])
    if close:
        acts.append(["Chord", activator(close, {"chord_button": CHORD_X})])
    if r1:
        acts.append(["Chord", activator(r1, {"chord_button": CHORD_R1})])
    return ["activators", acts]


def enter_commands():
    """A: stuknięcie = Enter (przy puszczeniu); trzymane = tryb „otwórz” dla D-padu (chorded)."""
    return on_release(key("RETURN", label="Enter"))


def modeshift(source):
    """Znacznik w bindingu mode_shift: id grupy podmiany źródła, ustalane w assemble() (zależy od kolejności grup)."""
    return f"@MODESHIFT:{source}@"


def face_buttons():
    buttons = {
        "button_a": enter_commands(),
        "button_b": agent_menu(),
        # X: stuknięcie = Backspace (przy puszczeniu), trzymane = tryb „zamknij” dla D-padu; kasowanie słowa to R1+X (R1_LAYER) albo R2+X (R2_LAYER), linii L1+X
        "button_x": on_release(key("BACKSPACE", label="Backspace")),
        # Y: stuknięcie = pierwszy prompt BEZ Entera (F9 → herdr-menu pierwszy), przytrzymanie wolne
        "button_y": on_release(key("F9", label="Pierwszy prompt")),
    }
    return with_l1_layer(buttons)


def defs(daemon_wheel=False):
    """daemon_wheel: kółko z lewej gałki wysyła rado (wbudowany Deck), nie Steam Input."""
    wheel = {} if daemon_wheel else {
        "dpad_north": inp(["mouse_wheel SCROLL_UP"], full_settings=WHEEL_REPEAT),
        "dpad_south": inp(["mouse_wheel SCROLL_DOWN"], full_settings=WHEEL_REPEAT),
    }
    return [
        ("button_diamond", "four_buttons", face_buttons(), None),
        # D-pad = obiekt akcji: → okno, ↓ panel, ← projekt, ↑ nowy projekt; A trzymane otwiera, X trzymane zamyka
        # (F-klawisze → herdr/config-pad.toml (w repo); zamykanie z potwierdzeniem, domyślnie „Nie”)
        ("dpad", "dpad", {
            "dpad_north": chorded("UP_ARROW", open_=key("F12", label="Nowy projekt"),
                                  r1=key(CTRL, "LEFT_SHIFT", "V", label="R1+↑ wklej")),  # wklej (Ctrl+Shift+V) jak klawisz „Wklej” klawiatury ekranowej
            "dpad_south": chorded("DOWN_ARROW", open_=key("F2", label="Nowy panel"), close=key("F3", label="Zamknij panel"),
                                  r1=key(CTRL, ALT, "A", label="R1+↓ narzędzia")),  # menu „narzędzia” jak L3 (ctrl+alt+a w config.toml herdr)
            "dpad_west": chorded("LEFT_ARROW", open_=key("F5", label="Otwórz projekt"), close=key("F4", label="Zamknij projekt"),
                                 r1=key(CTRL, "LEFT_ARROW", label="R1+← słowo w lewo")),
            "dpad_east": chorded("RIGHT_ARROW", open_=key("F7", label="Nowe okno"), close=key("F6", label="Zamknij okno"),
                                 r1=key(CTRL, "RIGHT_ARROW", label="R1+→ słowo w prawo")),
        }, {"requires_click": 0}),
        # R2 przytrzymany: D-pad przełącza okna (←/→) i projekty (↑/↓) herdr zamiast wysyłać strzałki
        ("dpad modeshift", "dpad", {
            "dpad_north": inp(key(CTRL, ALT, "V", label="Poprzedni projekt")), "dpad_south": inp(key(CTRL, ALT, "W", label="Następny projekt")),
            "dpad_west": inp(key(CTRL, ALT, "E", label="Karta ←")), "dpad_east": inp(key(CTRL, ALT, "R", label="Karta →")),
        }, {"requires_click": 0}),
        # lewa gałka = drugie koło szybkich akcji (komendy), ten sam mechanizm co prawa niżej, klawisze Ctrl+Shift+F3…F6 / F7, F8, F11, F12
        # (herdr-menu koło <kierunek> komendy).
        ("joystick", "dpad", {
            **with_stick_chords(kolo_stick((CTRL, "LEFT_SHIFT"), "lewe", ("F3", "F4", "F5", "F6"), ("F7", "F8", "F11", "F12"))),
            # L3: stuknięcie = „Na sam dół” (Ctrl+End, zjazd na koniec rozmowy), przytrzymanie (>0,3 s) = menu kontekstowe „narzędzia”
            # (Ctrl+Shift+F9 → herdr-menu narzędzia: napisy, tylko dostępne: link i książka na Decku, kopiuj komendę, wklej).
            # Nie F10: Qt wchodzi wtedy do paska menu Konsole.
            # L1 + L3 (ctrl+alt+n): rezerwa, w herdr „true”; R1 + L3 (ctrl+alt+u): herdr-queue (etykieta jak przy R1+Y); chord tłumi stuknięcie i przytrzymanie L3.
            # L3 + R3 naraz = fidbek głosowy (czyta go demon z hidraw, poza Steam Input): akord wycisza stuknięcie i przytrzymanie L3.
            "click": with_chord(with_bumper_chords(
                tap_hold(key(CTRL, "END", label="Na sam dół"), key(CTRL, "LEFT_SHIFT", "F9", label="Narzędzia")),
                l1=key(CTRL, ALT, "N", label="L1+L3 rezerwa"), r1=key(CTRL, ALT, "U", label="R1+L3 rezerwa")), CHORD_R3),
        }, {"requires_click": 0, "layout": 1}),
        # R2 przytrzymany: lewa gałka bez koła, za to z dawnymi funkcjami: ↑/↓ kółko myszy (Deck: rado czyta R2 i gałkę
        # z hidraw, więc ↑/↓ są tu puste; pady: Steam Input), ←/→ skok o słowo, L3 Ctrl+End
        ("joystick modeshift", "dpad", {
            "dpad_west": inp(key(CTRL, "LEFT_ARROW", label="Słowo ←")),
            "dpad_east": inp(key(CTRL, "RIGHT_ARROW", label="Słowo →")),
            **wheel,
            "click": inp(key(CTRL, "END", label="Na sam dół")),
        }, {"requires_click": 0}),
        # prawa gałka = koło promptów (herdr-kolo, siatka 3×3): wychylenie otwiera je z zaznaczonym kierunkiem, A wysyła, B zamyka.
        # Kierunek: Ctrl+F1…F4 (↑ → ↓ ←) przy wychyleniu, Ctrl+F5…F8 przy puszczeniu — herdr-kolo składa z nich skosy
        # (layout 1 = „Radial With Overlap”: skos trzyma dwa kierunki naraz). Koło Steama (radial_menu) jest nad Konsole
        # niewidoczne: nakładka Steama nie ma się pod co podpiąć (Konsole bez OpenGL).
        # R3: stuknięcie = popup zadań z backlogu (F10 → herdr-zadania: zaznacz niezaczęte taski, wyślij jako /dirigez TASK-N),
        # przytrzymanie (>0,3 s) = skok do ostatniej odpowiedzi. Shift+Tab (tryb Claude Code) przeszedł na L1 + R3 (warstwa niżej).
        # Koło otwiera samo wychylenie gałki; wybór zatwierdza A (dawne ponowne R3 odpadło).
        # Panele ←/→ są na lewym trackpadzie, czcionka Konsole w menu B (akcje › rzadkie).
        ("right_joystick", "dpad", {
            **kolo_stick((CTRL,), "prawe", ("F1", "F2", "F3", "F4"), ("F5", "F6", "F7", "F8")),
            # L3 + R3 naraz = fidbek głosowy: akord wycisza popup zadań i skok do odpowiedzi
            "click": with_chord(tap_hold(key("F10", label="Zadania z backlogu"), key(CTRL, ALT, "J", label="Skok do ostatniej odpowiedzi")),
                                CHORD_L3),
        }, {"requires_click": 0, "layout": 1}),
        # L1 trzymany: prawa gałka ↑/↓ zmienia rozmiar czcionki Konsole (Ctrl+= / Ctrl+-, jak dawniej na gołej gałce), bez koła promptów;
        # L1 + R3 = Shift+Tab (tryb Claude Code: zwykły → auto-akceptacja → plan).
        # Warstwa (mode_shift) zamiast Chord na kierunkach koła: aktywator Start_Press z press_release mógłby przy Chord nadal
        # otworzyć koło (Chord tłumi Full_Press/Long_Press, o Start_Press nie wiadomo).
        ("right_joystick modeshift", "dpad", {
            "dpad_north": inp(key(CTRL, "EQUALS", label="Większa czcionka"), full_settings=ZOOM_REPEAT),
            "dpad_south": inp(key(CTRL, "DASH", label="Mniejsza czcionka"), full_settings=ZOOM_REPEAT),
            # ←/→ = szerokość sidebara herdr (config.toml: ctrl+shift+f1/f2 → herdr-sidebar-krok -3/+3), powtarzane co 250 ms
            "dpad_west": inp(key(CTRL, "LEFT_SHIFT", "F1", label="Sidebar węższy"), full_settings=ZOOM_REPEAT),
            "dpad_east": inp(key(CTRL, "LEFT_SHIFT", "F2", label="Sidebar szerszy"), full_settings=ZOOM_REPEAT),
            "click": inp(key("LEFT_SHIFT", "TAB", label="L1+R3 tryb Claude Code")),
        }, {"requires_click": 0}),
        ("right_trackpad", "absolute_mouse", {"click": inp(["mouse_button LEFT"])}, None),
        ("left_trackpad", "dpad", {  # lewy trackpad (z kliknięciem): pane w herdr (p k b x)
            "dpad_north": herdr("P", "Pane ↑"), "dpad_south": herdr("K", "Pane ↓"),
            "dpad_west": herdr("B", "Pane ←"), "dpad_east": herdr("X", "Pane →"),
        }, {"requires_click": 1}),
        # L2 jest wolne (od 2026-11-27; dyktowanie przeszło na View + ≡): bez wiązania w Steam Input
        # R2 = warstwa przełączania okien i projektów na D-padzie
        # R2: przytrzymany = TYLKO dwie warstwy naraz (D-pad: okna/projekty, lewa gałka: przewijanie). Warstwy muszą być na Full_Press
        # (trzymany): mode_shift na Start_Press jest jednorazowy i gaśnie od razu. Dwa aktywatory Full_Press w jednym wejściu (jak dwa
        # Chord na kierunkach D-padu): drugi, lewa gałka, NIEZWERYFIKOWANY na żywo. R2 nie ma żadnej własnej akcji: pełne dociśnięcie
        # wysyłające trzymany Ctrl+Alt+L powtarzało skok do agenta bez końca (autopowtarzanie klawisza), a stuknięcie wymagałoby
        # odroczenia Full_Press do puszczenia. Skok do agenta jest w menu B (akcje).
        ("right_trigger", "trigger", {"edge": ["activators", [
            ["Full_Press", activator(["mode_shift dpad " + modeshift("dpad")])],
            ["Full_Press", activator(["mode_shift joystick " + modeshift("joystick")])],
        ]]}, None),
        ("switch", "switches", {
            # L1/R1: tylko zmiana grupy w menu herdr-tabmenu; herdr nie wiąże f/o (g otwiera szybkie akcje herdr-plus, n i u zjadają Konsole/herdr), więc poza menu nic nie robią
            # L1 jest też modyfikatorem przycisków twarzy (L1_LAYER), więc jego klawisz leci raz przy wciśnięciu (Start_Press)
            # i warstwą prawej gałki (Full_Press = mode_shift; wzór Start_Press + Full_Press z TASK-12 działa, jeden aktywator z kilkoma bindingami nie)
            "left_bumper": ["activators", [
                ["Start_Press", activator(key(CTRL, ALT, "F", label="Grupa ←"))],
                ["Full_Press", activator(["mode_shift right_joystick " + modeshift("right_joystick")])],
            ]],
            # R1 jest też modyfikatorem X (R1_LAYER): jak L1, jego klawisz leci raz przy wciśnięciu (Start_Press)
            "right_bumper": ["activators", [["Start_Press", activator(key(CTRL, ALT, "O", label="Grupa →"))]]],
            # View i ≡ NIE mają tu stuknięcia (View nie ma go wcale od PC-019). Steam Input tłumi akord View + ≡ (dyktowanie, Diktilo) tylko u przycisku
            # wciśniętego jako drugi; pierwszy uruchamiał swoje stuknięcie przy puszczeniu (Esc, klawiatura ekranowa).
            # Stuknięcie ≡ wykonuje frapo (konsole-deck/frapo/): czyta oba przyciski z hidraw, więc wie, czy był akord.
            # ≡ stuknięty = klawiatura ekranowa; przy akordzie nic. View nie ma stuknięcia (PC-019): Esc jest na B. Zostaje przytrzymanie ≡ > 0,4 s
            # = F1, ściągawka skrótów ekranu (decyzje PC-006; popup herdr-sciagawka, treść herdr/sciagawka.tsv, test
            # porównuje ją z tym plikiem). Akord View + ≡ nie otwiera ściągawki: Chord na ≡ tłumi Long_Press, gdy ≡ jest
            # drugi; gdy ≡ jest pierwszy, ściągawka zdąży wyjść dopiero po 0,4 s, a dyktowanie startuje wcześniej.
            "button_escape": with_chord(with_sciagawka(['activators', []]), CHORD_VIEW),   # ≡
            # L4/R4 bez akcji w Steam Input: to przełącznik aplikacji w salto (L4 poprzednia, R4 następna, po krótkim
            # przytrzymaniu, czytane z hidraw). Shift+Tab przeszedł na L1 + R3, „otwórz projekt” zostaje na A + ←.
            # L5/R5 act on release after a tap shorter than A_TAP_MS; a longer hold is a placeholder (Insert), so F6/F7
            # are not sent while a paddle is held down. The shape dates from the time salto closed the app on L5 + R5
            # held together; salto has not done that since 2026-11-21 (apps are closed from the Steam menu), and the
            # tap-only behaviour of the paddles stayed.
            "button_back_left": ["activators", [["Full_Press", activator(key("F6", label="Zamknij okno"))],
                                                ["Long_Press", activator(key("INSERT", label="nic"), {"long_press_time": A_TAP_MS})]]],  # L5 (jak w vivaldi-deck)
            "button_back_right": ["activators", [["Full_Press", activator(key("F7", label="Nowe okno"))],
                                                 ["Long_Press", activator(key("INSERT", label="nic"), {"long_press_time": A_TAP_MS})]]],  # R5
            "button_capture": inp(["controller_action system_key_1"]),
        }, None),
    ]


def resolve(node, old, new):
    if isinstance(node, list):
        return [resolve(n, old, new) for n in node]
    return node.replace(old, new) if isinstance(node, str) else node


def assemble(definitions):
    """Grupy i group_source_bindings; źródło „X modeshift” to grupa podmiany (mode_shift), jej id trafia do bindingu."""
    groups, sources, shifts = [], [], {}
    for gid, (src, mode, inputs, settings) in enumerate(definitions):
        groups.append(["group", group(gid, mode, inputs, settings)])
        name, _, extra = src.partition(" ")
        sources.append([str(gid), f"{name} active" + (" modeshift" if extra == "modeshift" else "")])
        if extra == "modeshift":
            shifts[name] = gid
    for name, gid in shifts.items():
        groups = resolve(groups, modeshift(name), str(gid))
    return groups, sources


def build():
    groups, sources = assemble(defs(daemon_wheel=True))
    return [["controller_mappings", [
        ["version", "3"], ["revision", "1"],
        ["title", "Konsole Deck"],
        ["description", "Pilot do herdr w Konsole: R2+D-pad okna i projekty, R2+lewa gałka przewijanie i słowa (przewijanie robi rado), "
                        "L1/R1 grupy w menu, D-pad strzałki, gałki = koła prompty (prawa) i komendy (lewa), View + ≡ dyktowanie (demon Diktilo; konsole-deck/steam-input/gen_deck.py)"],
        ["controller_type", "controller_neptune"],
        ["actions", [["Default", [["title", "Konsole"], ["legacy_set", "1"]]]]],
        ["action_layers", []],
        *groups,
        ["preset", [["id", "0"], ["name", "Default"], ["group_source_bindings", sources]]],
        ["settings", [["left_trackpad_mode", "0"], ["right_trackpad_mode", "0"]]],
    ]]]


if __name__ == "__main__":
    out = os.path.join(HERE, "controller_neptune_konsole.vdf")
    with open(out, "w", encoding="utf-8") as f:
        f.write(vdf.dumps(build()))
    print(out)
