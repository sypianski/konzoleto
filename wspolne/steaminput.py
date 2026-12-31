"""Klocki układów Steam Input (pary klucz–wartość dla vdf.dumps), wspólne dla nakładek Decka.

Używają ich vivaldi-deck (vivaldi_deck.py) i konsole-deck (steam-input/gen_deck.py); kod komponentu
dodaje ten katalog do sys.path (../wspolne), tak jak vdf.py.
"""


def key(*keys, label=None):
    """Kombinacja klawiszy = kilka bindingów w jednym aktywatorze."""
    b = [f'key_press {k}' for k in keys]
    if label:
        b[0] += f', {label}'
    return b


def activator(bindings, settings=None):
    body = [['bindings', [['binding', b] for b in bindings]]]
    if settings:
        body.append(['settings', [[k, str(v)] for k, v in settings.items()]])
    return body


def inp(full=None, long=None, full_settings=None):
    acts = []
    if full:
        acts.append(['Full_Press', activator(full, full_settings)])
    if long:
        acts.append(['Long_Press', activator(long)])
    return ['activators', acts]


def hold(bindings, ms=300):
    """Tylko przytrzymanie (>ms): szybkie L4+R4 przełącza aplikacje (salto) i nie wysyła nic."""
    return ['activators', [['Long_Press', activator(bindings, {'long_press_time': ms})]]]


def press_release(press, release, delay_ms=0):
    """Osobny klawisz przy wciśnięciu (Start_Press: jeden, bez autopowtarzania) i przy puszczeniu (Release) —
    terminal (i strona w przeglądarce, gdy Steam puszcza klawisz od razu) nie widzi trzymania, więc stan odtwarza
    się z tych dwóch. delay_ms opóźnia samo wciśnięcie (delay_start). Koła na gałkach w konsole-deck i vivaldi-deck."""
    return ['activators', [['Start_Press', activator(press, {'delay_start': delay_ms} if delay_ms else None)],
                           ['Release', activator(release)]]]


# Akordy dwóch przycisków naraz, które czyta demon spoza Steam Input (diktilo-deck: dyktowanie = View + ≡,
# fidbek głosowy = L4 + R4 na Decku, L2 + R2 + View + ≡ na zwykłych padach, 8BitDo C + Z). Demon widzi przyciski z hidraw, więc aplikacja dostaje je także: akord w układzie ma
# tylko wytłumić zwykłe akcje obu przycisków (Chord tłumi Full_Press i Long_Press bindingu, NIE Release).
# Numery z listy ModeShift_Chord_* w steamui/sp.js na Decku (sprawdzone 2026-11-07): L3 9, ≡ (Start) 14, View (Select) 15, R3 20.
# Działanie samych akordów (zwłaszcza na controller_action SHOW_KEYBOARD) jest do sprawdzenia na żywo.
CHORD_L3, CHORD_MENU, CHORD_VIEW, CHORD_R3 = 9, 14, 15, 20
NIC = key('INSERT', label='nic')  # wiązanie-atrapa (jak w układach przycisków twarzy): akord nie ma własnej akcji
TAP_MS = 300


def on_release(spec, ms=TAP_MS):
    """Akcja na samym Full_Press (leci przy wciśnięciu) → Full_Press + atrapa Long_Press: akcja idzie przy puszczeniu,
    więc akord z drugim przyciskiem zdąży ją wytłumić, zanim wyjdzie (patrz CHORD_*)."""
    acts = list(spec[1])
    if not any(name == 'Long_Press' for name, _ in acts):
        acts.append(['Long_Press', activator(NIC, {'long_press_time': ms})])
    return ['activators', acts]


def with_chord(spec, partner, bindings=None):
    """Dopisuje do przycisku akord z przyciskiem partner (numer CHORD_*), który wycisza jego zwykłe akcje.
    Akcje przycisku muszą być na puszczeniu (Full_Press z Long_Press, nie sam Full_Press): użyj on_release.
    bindings: co akord wysyła (domyślnie atrapa NIC, bo akord czyta demon; dla Y + L1 klawisz podpowiedzi)."""
    return ['activators', [*spec[1], ['Chord', activator(bindings or NIC, {'chord_button': partner})]]]


# Ściągawka skrótów bieżącego ekranu = PRZYTRZYMANE View, menu apki = PRZYTRZYMANE ≡, we wszystkich apkach
# (decyzje/PC-016 z 2026-11-28, wcześniej ściągawka na ≡ wg PC-006; wspolne/konstytucja-ui.md §2, §2a, §6). Na zwykłych
# padach to samo: Select przytrzymany = ściągawka, Start przytrzymany = menu (te same wejścia button_menu / button_escape).
# Ściągawka wysyła F1 (apka pokazuje nakładkę; drugie przytrzymanie albo B zamyka), menu wysyła klawisz menu tej apki
# (cudzy interfejs bez menu pod klawiszem: martwy klawisz, jak F1). Stuknięcie przycisku zachowuje swoją akcję
# (Full_Press idzie na puszczeniu, bo Steam czeka na koniec przytrzymania); na Decku View nie ma stuknięcia (PC-019),
# a stuknięcie ≡ robi demon frapo (§2f). Akord View + ≡ (dyktowanie, diktilo-deck) wygrywa: Chord tłumi Full_Press i
# Long_Press przycisku wciśniętego jako drugi, więc oba klocki od razu dopisują akord z drugim przyciskiem. View lub ≡
# trzymane dłużej niż próg przed dociśnięciem drugiego otworzy swoje przytrzymanie (demon i tak liczy akord tylko w 200 ms).
# NIEPRZETESTOWANE NA ŻYWO (steamdeck TASK-30, kryterium #2).
SCIAGAWKA = key('F1', label='Ściągawka skrótów')
SCIAGAWKA_MS = 400
MENU_MS = 400


def with_hold(spec, bindings, ms, co='przytrzymanie'):
    """Dopisuje do przycisku przytrzymanie dłuższe niż ms = bindings (Long_Press).
    Przycisk nie może mieć już własnego Long_Press: konflikt trzeba rozstrzygnąć jawnie, nie nadpisywać po cichu.
    Zwykłą akcję przycisku zostaw na Full_Press (poleci przy puszczeniu); with_chord dopisz po tym klocku."""
    acts = list(spec[1])
    if any(name == 'Long_Press' for name, _ in acts):
        raise ValueError(f'przycisk ma już Long_Press: konflikt z {co}, rozstrzygnij go jawnie')
    acts.append(['Long_Press', activator(bindings, {'long_press_time': ms})])
    return ['activators', acts]


def with_sciagawka(spec, ms=SCIAGAWKA_MS, bindings=None):
    """Przytrzymanie dłuższe niż ms = klawisz ściągawki (domyślnie F1), bez akordu. Do przycisku View użyj
    view_sciagawka (z akordem ≡); ten klocek zostaje dla układów w trakcie migracji (Konsole: konzoleto TASK-3)."""
    return with_hold(spec, bindings or SCIAGAWKA, ms, 'przytrzymaniem ściągawki (PC-016)')


EMPTY = ['activators', []]


def view_sciagawka(spec=EMPTY, ms=SCIAGAWKA_MS, bindings=None):
    """Przycisk View (button_menu): przytrzymanie > ms = ściągawka (F1) i akord z ≡ (dyktowanie) wyciszający oba.
    spec = stuknięcie View; na Decku puste (PC-019), na zwykłym padzie Select może mieć własne stuknięcie."""
    return with_chord(with_sciagawka(spec, ms, bindings), CHORD_MENU)


def menu_hold(bindings, spec=EMPTY, ms=MENU_MS):
    """Przycisk ≡ (button_escape): przytrzymanie > ms = menu apki (bindings: klawisz menu tej apki) i akord z View
    (dyktowanie) wyciszający oba. spec = stuknięcie ≡ (do migracji na frapo: klawiatura ekranowa w układzie, §2f)."""
    return with_chord(with_hold(spec, bindings, ms, 'przytrzymaniem menu (PC-016)'), CHORD_VIEW)


def group(gid, mode, inputs, settings=None):
    g = [['id', str(gid)], ['mode', mode], ['name', ''], ['description', ''],
         ['inputs', [[name, [spec]] for name, spec in inputs.items()]]]
    if settings:
        g.append(['settings', [[k, str(v)] for k, v in settings.items()]])
    return g


# --- zwykłe pady (nie Deck) ---------------------------------------------------
# Steam trzyma osobny szablon i configset dla każdego TYPU kontrolera; pady,
# których nie zna (np. 8BitDo Ultimate 2C przez Bluetooth), są "generic".
PAD_TYPES = ('generic', 'xbox360', 'xboxone', 'ps3', 'ps4', 'ps5', 'switch_pro')
DECK_NAME = '"Steam Deck Controller"'


def pad_type(name):
    """Typ kontrolera Steama wg nazwy z preferences_<serial>.vdf."""
    for needle, typ in (('DualSense', 'ps5'), ('DualShock', 'ps4'), ('Wireless Controller', 'ps4'),
                        ('Switch Pro', 'switch_pro'), ('Xbox 360', 'xbox360'), ('Xbox', 'xboxone')):
        if needle in name:
            return typ
    return 'generic'


def pad_configsets(cfg):
    """{typ: [configsety]}: plik typu + pliki per urządzenie (Steam zna pady po serialu z preferences_*)."""
    import re
    out = {t: [cfg / f'configset_controller_{t}.vdf'] for t in PAD_TYPES}
    for pref in sorted(cfg.glob('preferences_*.vdf')):
        text = pref.read_text(errors='ignore')
        if DECK_NAME in text:
            continue
        m = re.search(r'"name"\s+"([^"]*)"', text)
        out[pad_type(m.group(1) if m else '')].append(cfg / f'configset_{pref.name[len("preferences_"):]}')
    return out
