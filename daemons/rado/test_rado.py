#!/usr/bin/env python3
"""Testy czystej logiki rado (bez Decka): python3 test_rado.py"""
import os
import struct
import tempfile

import rado as r


def report(y, r2=0):
    b = bytearray(64)
    b[0:3] = r.DECK_REPORT
    struct.pack_into("<h", b, r.AXIS_Y, y)
    struct.pack_into("<h", b, r.TRIGGER_R, r2)
    return bytes(b)


def feed(stick, ys):
    return [stick.update(y) for y in ys]


# spoczynek Decka nie jest stały (pomiary: -1330 jednego dnia, +1250 z wahaniami do +2890 innego): bez ruchu zero, nigdy ząbek
for rest in (-1330, 1250, 0, 2890, -3000):
    st = r.Stick()
    assert not any(feed(st, [rest, rest + 300, rest - 300, rest + 1650] * 500)), rest
assert not any(feed(r.Stick(), [821, 1072, 1214, 1250, 1429, 2822, 2894] * 300))      # dokładnie rozkład z pomiaru

# pojedyncze zakłócenie (1–2 raporty ponad progiem) nie uruchamia przewijania
st = r.Stick()
assert not any(feed(st, [0] * 10 + [30000, -32767] + [0] * 10 + [30000, 30000] + [0] * 10))

# wychylenie w dół i w górę uruchamia dopiero po ENGAGE_REPORTS raportach, symetrycznie względem środka
for sign in (1, -1):
    st = r.Stick()
    out = feed(st, [0] * 5 + [sign * 12000] * 6)
    assert out[5:5 + r.ENGAGE_REPORTS - 1] == [0.0] * (r.ENGAGE_REPORTS - 1) and out[-1] * sign > 0
assert abs(feed(r.Stick(), [20000] * 5)[-1] + feed(r.Stick(), [-20000] * 5)[-1]) < 1e-9
assert feed(r.Stick(), [32767] * 5)[-1] == 1.0 and feed(r.Stick(), [-32768] * 5)[-1] == -1.0

# histereza: uruchomiona gałka nie wyłącza się na progu, tylko poniżej DEAD_OFF; w tej strefie tempo najwolniejsze
st = r.Stick()
feed(st, [12000] * 5)
mid = st.update((r.DEAD + r.DEAD_OFF) // 2)
assert 0 < mid < 0.001 + 1e-9 and st.active
assert st.update(r.DEAD_OFF - 100) == 0.0 and not st.active

# środek podąża za spoczynkiem, ale w granicach CENTER_LIMIT; trzymana gałka go nie przesuwa
st = r.Stick()
feed(st, [2000] * 20000)
assert 1800 < st.center <= 2000
st = r.Stick()
feed(st, [4000] * 20000)                                          # w strefie, ale poza śledzeniem (0,7 · DEAD = 3500)
assert st.center < 100
st = r.Stick()
feed(st, [30000] * 20000)
assert st.center == 0 and st.active

# po przesunięciu środka symetria zostaje: ten sam skok od spoczynku w górę i w dół daje to samo wychylenie
st = r.Stick()
feed(st, [1250] * 20000)
up, dn = r.Stick(), r.Stick()
up.center = dn.center = st.center
assert abs(feed(up, [st.center + 9000] * 5)[-1] + feed(dn, [st.center - 9000] * 5)[-1]) < 1e-9

# tempo rośnie z wychyleniem: lekko ≈ RATE_MIN, pełne = RATE_MAX
assert abs(r.rate(0.001) - r.RATE_MIN) < 0.1 and r.rate(1) == r.RATE_MAX
assert r.rate(0.25) < r.rate(0.5) < r.rate(1.0)
assert r.rate(0.25) < (r.RATE_MIN + r.RATE_MAX) / 2             # krzywa wklęsła: na dole precyzja

# wszystkie raporty z paczki w kolejności; obce i krótkie dane pomijamy
assert r.stick_ys(report(100) + report(5000)) == [100, 5000]
assert r.stick_ys(b"\x00" * 64 + report(-7)) == [-7]
assert r.stick_ys(b"\x00" * 64) == [] and r.stick_ys(b"") == []

# R2: stany (oś, spust) z paczki; przytrzymanie z histerezą (włącza powyżej R2_ON, trzyma do R2_OFF, bez migotania na progu)
assert r.stick_states(report(100, 30000) + report(-5, 0)) == [(100, 30000), (-5, 0)]
assert not r.r2_held(False, 0) and not r.r2_held(False, r.R2_ON) and r.r2_held(False, r.R2_ON + 1)
assert r.r2_held(True, r.R2_OFF + 1) and not r.r2_held(True, r.R2_OFF)
assert not r.r2_held(False, (r.R2_ON + r.R2_OFF) // 2) and r.r2_held(True, (r.R2_ON + r.R2_OFF) // 2)

# harmonogram: ząbek od razu, potem w tempie; puszczenie gałki zeruje stan
s = r.Scroller()
assert s.step(0.0, 0.0) == (0, 0)
assert s.step(1.0, 0.5) == (1, 1)                                 # nowe wychylenie: ząbek natychmiast
assert s.step(1.001, 0.5) == (1, 0)                               # za wcześnie na kolejny
gap = 1 / r.rate(0.5)
assert s.step(1.0 + gap + 0.0001, 0.5) == (1, 1)                  # po odstępie: kolejny
assert s.step(1.1, 0.0) == (0, 0)                                 # puszczone
assert s.step(1.2, 0.5) == (1, 1)                                 # znowu ząbek od razu
assert s.step(1.2001, -0.5) == (-1, 1)                            # zmiana kierunku: od razu w drugą stronę
s = r.Scroller()
s.step(0.0, 1.0)
d, n = s.step(10.0, 1.0)                                          # zacięcie 10 s: bez lawiny ząbków
assert d == 1 and n == r.MAX_BURST
assert s.step(10.0001, 1.0) == (1, 0)
# szybciej przy mocniejszym wychyleniu: w tym samym czasie więcej ząbków
def count(v, secs=2.0, dt=0.004):
    s, total, t = r.Scroller(), 0, 0.0
    while t < secs:
        total += s.step(t, v)[1]
        t += dt
    return total
assert count(0.1) < count(0.5) < count(1.0)
assert abs(count(1.0) - 2.0 * r.RATE_MAX) <= 3
# niższy szczyt aplikacji (Vivaldi) obniża tempo pełnego wychylenia
s, total, t = r.Scroller(), 0, 0.0
s.rate_max = 25.0
while t < 2.0:
    total += s.step(t, 1.0)[1]
    t += 0.004
assert abs(total - 50) <= 3

# by default only Konsole (with R2); every other app is left to Steam Input
assert r.APPS == {"konsole": (True, r.RATE_MAX)}
assert r.app_rule("konsole\n") == (True, r.RATE_MAX)
assert r.app_rule("Vivaldi-flatpak") is None and r.app_rule("steamwebhelper") is None and r.app_rule("") is None
# aplikacje z ustawień: Konsole tylko z R2, Vivaldi (flatpak: Vivaldi-flatpak, zwykłe: Vivaldi-stable) też z R2, reszta nie nasza
r.apply_config({"apps": {"konsole": {"r2": True, "rate_max": 35}, "Vivaldi": {"r2": True, "rate_max": 25.0}}})
assert r.app_rule("konsole\n") == (True, r.RATE_MAX)
assert r.app_rule("Vivaldi-flatpak") == (True, 25.0) and r.app_rule("vivaldi-stable")[0] is True
assert r.app_rule("steamwebhelper") is None and r.app_rule("") is None
r.apply_config({"apps": {"konsole": {}}})                          # r2 and rate_max have defaults
assert r.APPS == {"konsole": (True, r.RATE_MAX)}
# stuknięcie R2: krótkie i bez gałki = skok; długie, z gałką albo bez wciśnięcia = nic; każde wciśnięcie liczy się od nowa
tp = r.Tap()
assert [tp.update(t, h, 0.0) for t, h in [(0, False), (1, True), (1.1, True), (1.2, False)]] == [False, False, False, True]
assert not any(tp.update(t, h, 0.0) for t, h in [(2, True), (2.4, True), (2.5, False)])          # za długo: to była warstwa
assert not any(tp.update(t, h, v) for t, h, v in [(3, True, 0.0), (3.05, True, 0.4), (3.1, True, 0.0), (3.15, False, 0.0)])  # gałka
assert not any(tp.update(t, False, 0.0) for t in (4, 4.1))
assert [tp.update(t, h, 0.0) for t, h in [(5, True), (5.1, False)]] == [False, True]               # i znów od nowa
# zewnętrzny pad (evdev): BTN_TR2 stuknięty = skok; z gałką albo D-padem w trakcie, albo za długo = nic
def ev(t, c, v):
    return r.EVENT.pack(0, 0, t, c, v)

def ext_run(steps):
    pad = r.ExtPad(None, {r.ABS_X: (128, 128), r.ABS_Y: (128, 128)})
    return [pad.feed(b"".join(ev(*e) for e in evs), now) for now, evs in steps]

K, A = r.EV_KEY, r.EV_ABS
assert ext_run([(1.0, [(K, r.BTN_TR2, 1)]), (1.1, [(K, r.BTN_TR2, 0)])]) == [False, True]
assert ext_run([(1.0, [(K, r.BTN_TR2, 1)]), (1.4, [(K, r.BTN_TR2, 0)])]) == [False, False]              # za długo
assert ext_run([(1.0, [(K, r.BTN_TR2, 1)]), (1.05, [(A, r.ABS_HAT0X, 1)]), (1.1, [(A, r.ABS_HAT0X, 0)]),
                (1.15, [(K, r.BTN_TR2, 0)])]) == [False, False, False, False]                              # D-pad
assert ext_run([(1.0, [(K, r.BTN_TR2, 1)]), (1.05, [(A, r.ABS_Y, 250)]), (1.1, [(A, r.ABS_Y, 128)]),
                (1.15, [(K, r.BTN_TR2, 0)])])[-1] is False                                                  # gałka
assert ext_run([(1.0, [(A, r.ABS_X, 140), (A, r.ABS_Y, 120)]), (1.1, [(K, r.BTN_TR2, 1)]),
                (1.2, [(K, r.BTN_TR2, 0)])])[-1] is True                                                    # drżenie gałki w spoczynku
assert r.caps_bit("ffff000000000000 0 0 0 0", 313) is True and r.caps_bit("0 0 0 0 0 0 2", 1) is True       # 8BitDo: bity 304…319
assert r.caps_bit("2 0 0 0 0 0 0", 313) is False
assert r.caps_bit("2 0 0 0 0 0 0", 65 + 64 * 3) is False

# --- settings (TOML files) ------------------------------------------------------------------------------------------
before = (dict(r.APPS), r.TAP_KEY, r.TAP_APP, r.DEAD, r.GAMMA)
r.apply_config({"apps": {"konsole": {"r2": "yes"}}, "tap_key": 5, "tap_app": "", "dead": -1, "gamma": "x", "nonsense": 1})
assert (r.APPS, r.TAP_KEY, r.TAP_APP, r.DEAD, r.GAMMA) == before   # wrong values and unknown keys change nothing
r.apply_config({"dead": 6000, "dead_off": 3500, "rate_min": 2, "gamma": 2.0, "tap_max": 0.3, "tap_key": "ctrl+alt+j", "tap_app": "Konsole"})
assert (r.DEAD, r.DEAD_OFF, r.RATE_MIN, r.GAMMA, r.TAP_MAX, r.TAP_KEY, r.TAP_APP) == (6000, 3500, 2, 2.0, 0.3, "ctrl+alt+j", "konsole")
assert not any(feed(r.Stick(), [5500] * 10)) and feed(r.Stick(), [12000] * 5)[-1] > 0    # the new dead zone is in use
assert abs(r.rate(0.001) - 2) < 0.1
sent = []
r.xdotool = lambda *a: sent.append(a) or "konsole\n"
r.send_tap()
assert sent[-1] == ("key", "ctrl+alt+j")

# a game on top: many taps of R2 = one question about the window per FOREIGN_EVERY and no key; Konsole: a key for each tap
def taps(window, n=20):
    sent.clear()
    r.xdotool = lambda *a: sent.append(a) or window
    clock = [100.0]
    real, r.time.monotonic = r.time.monotonic, lambda: clock[0]
    try:
        focus = r.Focus()
        for _ in range(n):
            focus.tap(clock[0])
            clock[0] += 0.1
        return sum(a[0] == "getwindowfocus" for a in sent), sum(a[0] == "key" for a in sent)
    finally:
        r.time.monotonic = real
assert taps("steam_app_1\n") == (1, 0)
assert taps("konsole\n") == (20, 20)
# the stick alone asks about nothing while every app needs R2
assert not r.wheel_possible(0.5, False) and r.wheel_possible(0.5, True) and not r.wheel_possible(0.0, True)
r.apply_config({"apps": {"konsole": {}, "reader": {"r2": False}}})
assert r.wheel_possible(0.5, False)
r.apply_config({"apps": {"konsole": {}}})
r.xdotool = lambda *a: sent.append(a) or "konsole\n"
r.apply_config({"tap_key": ""})
sent.clear()
r.send_tap()
assert sent == []                                                  # tap_key = "": the tap does nothing, xdotool is not called
r.apply_config({"dead": 5000, "dead_off": 3000, "rate_min": 3.0, "gamma": 1.5, "tap_max": 0.25, "tap_key": "ctrl+alt+l"})

with tempfile.TemporaryDirectory() as tmp:
    overlay, own, broken = (os.path.join(tmp, n) for n in ("overlay.toml", "own.toml", "broken.toml"))
    with open(overlay, "w") as f:
        f.write('tap_key = "ctrl+alt+l"\n[apps]\nkonsole = { r2 = true, rate_max = 35.0 }\nvivaldi = { r2 = true, rate_max = 25.0 }\n')
    with open(own, "w") as f:
        f.write('tap_key = ""\n')
    with open(broken, "w") as f:
        f.write('tap_key = = 1\n')
    assert r.load_config([os.path.join(tmp, "missing.toml")]) == {}
    cfg = r.load_config([overlay, own])
    assert cfg["tap_key"] == "" and set(cfg["apps"]) == {"konsole", "vivaldi"}   # later file wins per key
    assert r.load_config([overlay, broken])["tap_key"] == "ctrl+alt+l"          # a broken file is skipped
    os.environ["RADO_CONFIG"] = own
    assert r.config_paths() == [own]
    del os.environ["RADO_CONFIG"]
    assert [os.path.basename(x) for x in r.config_paths()] == ["rado.toml", "rado.toml"]
    assert "overlay" in r.config_paths()[0] and "overlay" not in r.config_paths()[1]

print("ok")
