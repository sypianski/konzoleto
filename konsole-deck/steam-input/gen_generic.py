#!/usr/bin/env python3
"""Układ Steam Input „Konsole" dla wszystkich zwykłych padów: Steam trzyma osobną konfigurację dla każdego
TYPU kontrolera, więc to samo mapowanie generujemy dla każdego z nich. Pady nieznane Steamowi (np. 8BitDo
Ultimate 2C przez Bluetooth/HIDAPI) trafiają do controller_generic.

To samo mapowanie co dla wbudowanego Decka (gen_deck.py), bez tego, czego pady nie mają:
trackpadów (panele herdr z lewego trackpada), L4/L5/R4/R5 i przycisku capture. Funkcje tylnych przycisków
lądują na przytrzymaniu (>0,3 s) Select/Start (L4/R4 na Decku są wolne, więc L3/R3 nie mają przytrzymania); fokus pane ←/→ jest na prawej gałce (jak na Decku), pane ↑/↓ z lewego
trackpada zostają tylko na Decku. L2 jest wolne; dyktowanie (Select + Start naraz) czyta demon Diktilo, a akord w układzie wycisza zwykłe akcje przycisku wciśniętego jako drugi (na Decku stuknięcia Select/Start robi osobny demon frapo; na padach stuknięcie Start zostaje w układzie, a stuknięcie Select robi demon Diktilo — od 0.2.18 bez Esc w układzie); R2 przytrzymany zmienia D-pad w okna/projekty herdr.

Wynik: controller_<typ>_konsole.vdf obok tego pliku (szablony dla apply_neptune.py).
"""
import os

import gen_deck
from gen_deck import vdf

HERE = os.path.dirname(os.path.abspath(__file__))
TYPES = ("generic", "xbox360", "xboxone", "ps3", "ps4", "ps5", "switch_pro")
NO_PAD_SOURCES = {"right_trackpad", "left_trackpad"}
KEEP_SWITCH = ("left_bumper", "right_bumper", "button_menu", "button_escape")


# funkcje tylnych przycisków Decka (L5 Shift+Tab, R5 zoom pane) jako przytrzymanie >0,3 s
# przycisków, które pad ma; stuknięcie zostaje takie, jak na Decku. Wartość: bindings albo (bindings, ustawienia).
HOLD = {
    ("switch", "button_menu"): gen_deck.key("LEFT_SHIFT", "TAB", label="Tryb Claude Code"),    # Select
    ("switch", "button_escape"): gen_deck.key(gen_deck.CTRL, gen_deck.ALT, "Z", label="Zoom pane"),  # Start
}


def with_hold(src, name, inp):
    """Ustawia Long_Press wejścia (Full_Press zostaje, odpala się przy puszczeniu); Long_Press z układu Decka
    jest zastępowany, nie dublowany."""
    hold = HOLD.get((src, name))
    if not hold:
        return inp
    bindings, settings = hold if isinstance(hold, tuple) else (hold, {"long_press_time": 300})
    acts = [a for a in inp[1] if a[0] != "Long_Press"]
    return ["activators", acts + [["Long_Press", gen_deck.activator(bindings, settings)]]]


def defs():
    for src, mode, inputs, settings in gen_deck.defs():
        if src in NO_PAD_SOURCES:
            continue
        if src == "switch":
            # Deck ma View i ≡ bez stuknięcia (robi je frapo z hidraw); zewnętrzne pady dostają stuknięcie w układzie
            inputs = {k: v for k, v in inputs.items() if k not in ("button_menu", "button_escape")}
            inputs["button_menu"], inputs["button_escape"] = gen_deck.PAD_VIEW, gen_deck.PAD_MENU
            # Select bez stuknięcia (jak View na Decku, 0.2.15): stuknięcie dyktuje demon Diktilo (przyciski.json,
            # tryb stukniecie), więc układ nie wysyła Esc; zostaje tylko przytrzymanie z HOLD (Shift+Tab). Esc jest na B.
            inputs["button_menu"] = ["activators", []]
            inputs = {k: v for k, v in inputs.items() if k in KEEP_SWITCH}
        inputs = {k: with_hold(src, k, v) for k, v in inputs.items()}
        yield src, mode, inputs, settings


def build(ctype):
    groups, sources = gen_deck.assemble(defs())
    return [["controller_mappings", [
        ["version", "3"], ["revision", "1"],
        ["title", "Konsole Pad"],
        ["description", "Pilot do herdr w Konsole dla zwykłych padów: R2+D-pad okna i projekty, L1/R1 grupy w menu, "
                        "D-pad strzałki, lewa gałka przewijanie i słowa, prawa rozmiar czcionki (konsole-deck/steam-input/gen_generic.py)"],
        ["controller_type", f"controller_{ctype}"],
        ["actions", [["Default", [["title", "Konsole"], ["legacy_set", "1"]]]]],
        ["action_layers", []],
        *groups,
        ["preset", [["id", "0"], ["name", "Default"], ["group_source_bindings", sources]]],
        ["settings", [["left_trackpad_mode", "0"], ["right_trackpad_mode", "0"]]],
    ]]]


if __name__ == "__main__":
    for t in TYPES:
        out = os.path.join(HERE, f"controller_{t}_konsole.vdf")
        with open(out, "w", encoding="utf-8") as f:
            f.write(vdf.dumps(build(t)))
        print(out)
