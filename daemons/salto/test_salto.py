#!/usr/bin/env python3
"""Testy czystej logiki salto (bez Decka): python3 test_salto.py"""
import os
import struct
import tempfile

import salto as s

assert s.baselayer_order([413091, 3310728745, 769], 3817179777) == [3817179777, 413091, 3310728745, 769]
assert s.baselayer_order([1, 2, 3], 2) == [2, 1, 3]
assert s.baselayer_order([], 5) == [5]

assert s.next_app([], 5) is None
assert s.next_app([5], 5) is None                             # jedna aplikacja: nie ma dokąd
assert s.next_app([5], s.STEAM_UI) == 5                       # z menu Steama wracamy do aplikacji
assert s.next_app([5, 6, 7], 5) == 6
assert s.next_app([5, 6, 7], 7) == 5                          # cykl zawija się
assert s.next_app([5, 6], 99) == 5                            # fokus poza listą

assert s.prev_app([], 5) is None
assert s.prev_app([5], 5) is None
assert s.prev_app([5], s.STEAM_UI) == 5
assert s.prev_app([5, 6, 7], 6) == 5
assert s.prev_app([5, 6, 7], 5) == 7                          # cykl zawija się wstecz
assert s.prev_app([5, 6], 99) == 6                            # fokus poza listą: ostatnia

assert s.remember([5, 6], [6, 7, 5]) == [5, 6, 7]             # nowa na końcu, kolejność starych bez zmian
assert s.remember([5, 6, 7], [7, 5]) == [5, 6, 7]             # zamknięta zostaje na swoim miejscu
assert s.cycle([5, 6, 7], [7, 5]) == [5, 7]                   # ale w cyklu jej nie ma
assert s.cycle([5, 6, 7], [7, 6, 5]) == [5, 6, 7]                   # po powrocie zamknięta wraca na swoje miejsce


def report(l4, r4):
    r = bytearray(64)
    r[0:3] = s.DECK_REPORT
    r[13] = (l4 << 1) | (r4 << 2)                              # bajt 13 raportu
    return bytes(r)


st = s.paddle_state(report(0, 1), {}, 10.0)
assert s.paddle_actions(st, 10.05) == []                      # muśnięcie krótsze niż SHORT_HOLD
assert s.paddle_actions(st, 10.0 + s.SHORT_HOLD + 0.001) == ["next"]  # R4 = następna
assert s.paddle_actions(st, 11.0) == []                       # trzymana dalej: bez powtórki
st = s.paddle_state(report(0, 0), st, 11.1)
assert st == {}                                               # puszczona: stan czysty
st = s.paddle_state(report(1, 0), st, 20.0)
assert s.paddle_actions(st, 20.0 + s.SHORT_HOLD + 0.001) == ["prev"]  # L4 = poprzednia
st = s.paddle_state(report(0, 0), st, 21.0)
st = s.paddle_state(report(1, 0) + report(1, 1), {}, 30.0)    # obie naraz: nic
assert s.paddle_actions(st, 31.0) == []
st = s.paddle_state(report(0, 1), st, 31.1)                   # L4 puszczona, R4 dalej trzymana: nie przełącza po fakcie
assert s.paddle_actions(st, 32.0) == []


def ev(code, value, etype=1):
    return struct.pack("llHHi", 0, 0, etype, code, value)


C, Z = 0x132, 0x135                                           # BTN_C, BTN_Z
assert s.EXT_BUTTONS == {C: "L4", Z: "R4"}
st = s.pad_state(ev(C, 1), {}, 10.0)
assert s.paddle_actions(st, 10.05) == []                      # muśnięcie krótsze niż SHORT_HOLD
assert s.paddle_actions(st, 10.0 + s.SHORT_HOLD + 0.001) == ["prev"]   # samo C = poprzednia
assert s.paddle_actions(st, 11.0) == []                       # trzymane dalej: bez powtórki
st = s.pad_state(ev(C, 2) + ev(C, 0), st, 11.1)               # autopowtórzenie nie liczy się, puszczenie czyści stan
assert st == {}
st = s.pad_state(ev(Z, 1), st, 20.0)
assert s.paddle_actions(st, 20.0 + s.SHORT_HOLD + 0.001) == ["next"]   # samo Z = następna
st = s.pad_state(ev(Z, 0), st, 21.0)
st = s.pad_state(ev(C, 1) + ev(Z, 1), {}, 30.0)               # C+Z naraz: skrót fidbeku, nic nie przełącza
assert s.paddle_actions(st, 31.0) == []
st = s.pad_state(ev(C, 0), st, 31.1)                          # C puszczone, Z dalej trzymane: nie przełącza po fakcie
assert s.paddle_actions(st, 32.0) == []
st = s.pad_state(ev(C, 1), {}, 40.0)
st = s.pad_state(ev(Z, 1), st, 40.05)                         # Z dochodzi przed końcem SHORT_HOLD: chord, nic nie przełącza
assert s.paddle_actions(st, 41.0) == []
# the combination can be switched off: X + Y + L1 together are then just X, Y and L1
assert s.L4_MACRO == (307, 308, 310)                          # on by default (8BitDo)
s.apply_config({"ext_l4_macro": []})
st = s.pad_state(ev(307, 1) + ev(308, 1) + ev(310, 1), {}, 55.0)
assert st == {} and s.paddle_actions(st, 56.0) == []
# 8BitDo w Bluetooth: „L4” = X + Y + L1 naraz (sprawdzone na Decku 2026-12-06), a nie BTN_C — domyślnie włączone
s.apply_config({"ext_l4_macro": [307, 308, 310]})
Y_, X_, L1_ = s.L4_MACRO
assert s.L4_MACRO == (307, 308, 310)
st = s.pad_state(ev(Y_, 1) + ev(X_, 1) + ev(L1_, 1), {}, 60.0)
assert "L4" in st and not st["L4"][1]
assert s.paddle_actions(st, 60.0 + s.SHORT_HOLD + 0.001) == ["prev"]    # L4 z trzech przycisków = poprzednia
assert s.paddle_actions(st, 61.0) == []
st = s.pad_state(ev(X_, 0), st, 61.1)                                   # puszczenie jednego puszcza L4
assert "L4" not in st
st = s.pad_state(ev(Y_, 0) + ev(L1_, 0), st, 61.2)
assert s.paddle_actions(st, 62.0) == []
for single in (Y_, X_, L1_):                                            # pojedynczy X, Y albo L1 to nie L4
    st = s.pad_state(ev(single, 1), {}, 70.0)
    assert "L4" not in st and s.paddle_actions(st, 71.0) == []
st = s.pad_state(ev(Y_, 1), {}, 80.0)                                   # trzy przyciski rozciągnięte w czasie: też nie
st = s.pad_state(ev(X_, 1), st, 80.2)
st = s.pad_state(ev(L1_, 1), st, 80.4)
assert "L4" not in st
st = s.pad_state(ev(Y_, 1) + ev(X_, 1) + ev(L1_, 1) + ev(Z, 1), {}, 90.0)   # L4 + R4 naraz: skrót fidbeku, nic nie przełącza
assert s.paddle_actions(st, 91.0) == []
assert s.pad_state(ev(0x130, 1) + ev(C, 1, etype=3), {}, 50.0) == {}   # A i oś o kodzie C: bez znaczenia
assert s.pad_state(b"", {"L4": [1.0, False]}, 51.0) == {"L4": [1.0, False]}
assert s.park_target(0, 0, 1280, 800) == (960, 400)          # róg -> prawo od paska herdr
assert s.park_target(5, 0, 1280, 800) is None                 # kursor ustawiony gładzikiem zostaje
assert s.park_target(0, 0, 0, 0) is None                      # brak geometrii
assert s.park_target(112, 55, 1280, 800, switched=True) == (960, 400)  # po zmianie aplikacji zawsze
assert s.park_target(286, 468, 1280, 800, konsole=True) == (960, 400)   # Konsole: kursor nad paskiem herdr
assert s.park_target(286, 468, 1280, 800) is None                 # inna aplikacja (Vivaldi): lewa część to treść strony
assert s.park_target(700, 468, 1280, 800, konsole=True) is None   # Konsole, kursor nad panelem: zostaje


class FakeSock:
    def __init__(self, data):
        self.data = data

    def recv(self, n):
        chunk, self.data = self.data[:n], self.data[n:]
        return chunk


payload = b'{"id": 1}'
frame = s.ws_frame(payload)
assert frame[0] == 0x81 and frame[1] == 0x80 | len(payload)    # tekst, zamaskowana
mask = frame[2:6]
assert bytes(b ^ mask[i % 4] for i, b in enumerate(frame[6:])) == payload
assert s.ws_frame(b"x" * 300)[1:4] == b"\xfe\x01\x2c"           # długość 16-bitowa
big = b"y" * 70000
msg, rest = s.ws_read(FakeSock(b"\x81\x7f" + (70000).to_bytes(8, "big") + big + b"Z"), b"")
assert msg == big and rest == b"Z"
msg, rest = s.ws_read(FakeSock(b""), b"\x81\x02ok")                # ramka już w buforze po handshake
assert msg == b"ok" and rest == b""

# --- settings (TOML files) ------------------------------------------------------------------------------------------
s.apply_config({"ext_l4_macro": []})
assert s.L4_MACRO == ()                                         # and off again
assert (s.OSK_TOP, s.SIDEBAR, s.PARK, s.EXT_PAD) == (["konzoleto", "konsoleto", "Konsole"], 0.32, (0.75, 0.5), "8BitDo")   # neutral defaults
s.apply_config({"osk_top": ["Konsole", "Browser"], "sidebar": 0, "park": [0.5, 0.25], "ext_pad": ""})
assert (s.OSK_TOP, s.SIDEBAR, s.PARK, s.EXT_PAD) == (["Konsole", "Browser"], 0.0, (0.5, 0.25), "")
assert s.park_target(286, 468, 1280, 800, konsole=True) is None   # sidebar = 0: the pointer over the left part stays
assert s.park_target(0, 0, 1280, 800) == (640, 200)               # the corner still goes to `park`
assert s.open_pads({}) == {}                                      # ext_pad = "": no evdev device is opened
before = (list(s.OSK_TOP), s.SIDEBAR, s.PARK, s.EXT_PAD, s.L4_MACRO)
s.apply_config({"osk_top": "Konsole", "sidebar": 2, "park": [1], "ext_pad": 5, "ext_l4_macro": [307], "nonsense": 1})
assert (s.OSK_TOP, s.SIDEBAR, s.PARK, s.EXT_PAD, s.L4_MACRO) == before   # wrong values and unknown keys change nothing
s.apply_config({"osk_top": ["konzoleto", "konsoleto", "Konsole"], "sidebar": 0.32, "park": [0.75, 0.5], "ext_pad": "8BitDo"})
s.apply_config({"ext_l4_macro": [307, 308, 310]})
s.apply_config({"ext_pad": "DualSense"})
assert s.L4_MACRO == ()                                         # another pad does not inherit the 8BitDo combination
s.apply_config({"ext_pad": "8BitDo", "ext_l4_macro": [307, 308, 310]})

with tempfile.TemporaryDirectory() as tmp:
    overlay, own, broken = (os.path.join(tmp, n) for n in ("overlay.toml", "own.toml", "broken.toml"))
    with open(overlay, "w") as f:
        f.write('sidebar = 0.4\next_l4_macro = [307, 308, 310]\n')
    with open(own, "w") as f:
        f.write('sidebar = 0.2\n')
    with open(broken, "w") as f:
        f.write('sidebar = = 1\n')
    assert s.load_config([os.path.join(tmp, "missing.toml")]) == {}
    assert s.load_config([overlay, own]) == {"sidebar": 0.2, "ext_l4_macro": [307, 308, 310]}   # later file wins per key
    assert s.load_config([overlay, broken]) == {"sidebar": 0.4, "ext_l4_macro": [307, 308, 310]}  # a broken file is skipped
    os.environ["SALTO_CONFIG"] = own
    assert s.config_paths() == [own]
    del os.environ["SALTO_CONFIG"]
    assert [os.path.basename(x) for x in s.config_paths()] == ["salto.toml", "salto.toml"]
    assert "overlay" in s.config_paths()[0] and "overlay" not in s.config_paths()[1]

    # --- consent: without "debug=tak" the Steam interface (CEF) is never contacted -----------------------------------
    calls = []
    s.cef_eval = lambda expr: calls.append(expr) or {"main": 5, "miss": []}
    s.CONSENT_FILE = os.path.join(tmp, "zgoda-steam")
    assert not s.cef_allowed()                                    # no file = no decision = no
    s.steam_ui(5, switched=True)
    assert calls == []
    for text, allowed in (("debug=nie\n", False), ("latki=tak\n", False), ("# x\ndebug=tak\n", True),
                          ("debug=tak\ndebug=nie\n", False), ("debug=nie\ndebug= tak \n", True)):
        with open(s.CONSENT_FILE, "w") as f:
            f.write(text)
        assert s.cef_allowed() is allowed, text
    s.steam_ui(5, switched=True)
    assert len(calls) == 1 and "SetRunningApp(5)" in calls[0]

# one xprop for two properties; no gamescope = nothing
class Out:
    def __init__(self, text):
        self.stdout = text
real_run = s.subprocess.run
s.subprocess.run = lambda *a, **k: Out("GAMESCOPE_FOCUSABLE_APPS(CARDINAL) = 769, 12\nGAMESCOPE_FOCUSED_APP(CARDINAL) = 12\n")
assert s.root_props("A", "B") == {"GAMESCOPE_FOCUSABLE_APPS": [769, 12], "GAMESCOPE_FOCUSED_APP": [12]}
s.subprocess.run = lambda *a, **k: Out("GAMESCOPE_FOCUSABLE_APPS:  not found.\nGAMESCOPE_FOCUSED_APP:  not found.\n")
assert s.root_props("A", "B") == {} and s.snapshot()[0] is None
s.subprocess.run = real_run

# the pointer and Steam's interface: at once after a change of app, seldom while a game stays on top, Konsole is watched
def chores(konsole, seconds):
    parked, told = [], []
    s.park_pointer = lambda switched=False: parked.append(switched) or konsole
    s.steam_ui = lambda app, switched=False: told.append(app)
    c, t = s.Chores(), 1000.0
    c.run(t, [5, 6], 6)
    parked.clear(), told.clear()
    while t < 1000.0 + seconds:
        t += s.TICK
        c.run(t, [5, 6], 5)
    assert parked[0] is True and not any(parked[1:]) and told[0] == 5
    return len(parked), len(told)
parked, told = chores(False, 600)
assert parked <= 70 and told <= 21, (parked, told)
assert chores(True, 600)[0] == 300

print("ok")
