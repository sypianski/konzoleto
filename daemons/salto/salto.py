#!/usr/bin/env python3
"""salto — app switcher for the Steam Deck's Game Mode (like Alt+Tab): R4 = next app, L4 = previous app.

Gamescope publishes on its own X display (:0) the list of apps and the focused one (GAMESCOPE_FOCUSABLE_APPS,
GAMESCOPE_FOCUSED_APP). Focus is moved with the same root property Steam itself uses:
GAMESCOPECTRL_BASELAYER_APPID (the first appid on the list is the app on top). `steam://rungameid` is no use here:
for an app that is already running Steam shows "the game is already running".

Buttons are read from the hidraw device of the built-in controller: Steam holds it, but any process of the user may read
the raw reports. An external pad without back paddles is read through evdev (Steam does not grab it; access comes from
the ACL on /dev/input/event*): by default a pad whose name contains "8BitDo", where the small buttons under the index
fingers act as the paddles (BTN_C = L4, BTN_Z = R4). See EXT_PAD, EXT_BUTTONS and L4_MACRO.

A paddle acts after a very short hold (SHORT_HOLD), so brushing it does not switch apps. L4 together with R4 does
nothing here: the chord is left free for another program. The pad layout of Konsole has no action on L4/R4. The order of
the apps is remembered in a file (ORDER_FILE), also after an app is closed and after the daemon restarts.
In desktop mode there is no gamescope and the daemon does nothing.

It also looks after the invisible pointer: gamescope (on a window change, on a Steam restart) puts it in the corner
(0,0), and the mouse wheel goes to whatever is under the pointer. In herdr that is the sidebar, so scrolling "stopped
working". A pointer at (0,0), the pointer after an app change and, while Konsole is on top, a pointer over the herdr
sidebar are moved over the main pane (SIDEBAR, PARK).

The gamescope property alone is not enough: the Steam interface keeps its own list of running apps (SteamUIStore) and
draws the on-screen keyboard in the overlay of the app it considers the main one. After a silent switch the keyboard
landed in an invisible app. So after every focus change the daemon calls SteamUIStore.SetRunningApp (what Steam does
itself) through CEF remote debugging (127.0.0.1:8080, enabled by the file
~/.local/share/Steam/.cef-enable-remote-debugging). That part runs ONLY with the user's consent "debug"
(~/.config/konzoleto/zgoda-steam, see wspolne/zgoda.sh in the konzoleto repo): without it the daemon never talks to
CEF and switching works without the keyboard fix.

Settings: optional TOML files, see load_config() and apply_config() below; the defaults are in the constants.
"""
import base64
import glob
import http.client

import json
import os
import select
import socket
import struct
import subprocess
import sys
import time
import urllib.request

try:
    import tomllib             # Python 3.11+ (SteamOS has it); without it the settings files are ignored
except ImportError:            # pragma: no cover
    tomllib = None

DISPLAY = os.environ.get("SALTO_DISPLAY") or os.environ.get("SALTILO_DISPLAY", ":0")   # SALTILO_*: the name before 2026-11-28
BASELAYER = "GAMESCOPECTRL_BASELAYER_APPID"
STEAM_UI = 769                 # „aplikacja" Steam (menu, biblioteka) — nie jest celem przełączania
DEBOUNCE = 0.3                 # s; chroni przed podwójnym przełączeniem przy drżeniu kciuków
SHORT_HOLD = 0.12              # s; tyle trzeba przytrzymać L4/R4, żeby przełączyć (muśnięcie nie liczy się)
ORDER_FILE = os.path.expanduser("~/.local/state/salto/order.json")  # zapamiętana kolejność appid-ów
TICK = 2.0                     # s; co tyle kolejność aplikacji i pozycja kursora
SETTLE = 10.0                  # s after a change of app in which the pointer is checked at every TICK, whatever the app is
PARK_EVERY = 10.0              # s between checks of the pointer later on (in Konsole with herdr still at every TICK)
CEF_EVERY = 30.0               # s between checks of our additions in the Steam interface while the app stays the same
REST = 0.015                   # s of sleep between reads while no button waits for SHORT_HOLD (it may lengthen that hold);
                               # the Deck sends 250 reports/s and hidraw keeps 64 of them (0.25 s), so nothing is lost and
                               # the processor may sleep
CRASH_PAUSE = 2.0              # s before the loop starts again after an unexpected error (doubled up to 30)
APP_DISPLAY = ":1"             # X aplikacji w gamescope (:0 to Steam)
PARK = (0.75, 0.5)             # gdzie odłożyć kursor (ułamek szerokości, wysokości): prawo od paska herdr
SIDEBAR = 0.32                 # ułamek szerokości zajęty przez pasek herdr w Konsole (37 z 126 kolumn ≈ 0,30 + margines)
CEF = os.environ.get("SALTO_CEF") or os.environ.get("SALTILO_CEF", "127.0.0.1:8080")  # zdalne debugowanie interfejsu Steama

DECK_HID = "28DE:00001205"
DECK_REPORT = b"\x01\x00\x09"
L4, R4 = (13, 1), (13, 2)      # (bajt, bit) w raporcie stanu; układ jak w diktilo-deck

EXT_PAD = "8BitDo"             # zewnętrzny pad szukamy po nazwie urządzenia evdev (Ultimate 2C nie ma tylnych L4/R4)
EXT_BUTTONS = {0x132: "L4", 0x135: "R4"}   # BTN_C = „L4" (poprzednia), BTN_Z = „R4" (następna): małe przyciski pod palcami wskazującymi
# Buttons that, pressed together within L4_MACRO_WINDOW, count as "L4" on the external pad: for a pad whose back button
# is programmed to send a combination instead of its own code. On by default for the 8BitDo Ultimate 2C, whose L4 over
# Bluetooth is (307, 308, 310) = BTN_NORTH, BTN_WEST, BTN_TL; off for any other ext_pad. Setting: ext_l4_macro.
L4_MACRO = (307, 308, 310)
L4_MACRO_WINDOW = 0.05          # s; tyle czasu mogą dzielić przyciski „L4”
EV_KEY = 1
EV_SIZE = struct.calcsize("llHHi")   # struct input_event: timeval (2×long), type, code, value

# Consent to use Steam's CEF remote debugging: the line `debug=tak` in this file (written by the konzoleto installer,
# `bash install.sh steam-zgoda`). Read on every use, so withdrawing the consent works without restarting the daemon.
CONSENT_FILE = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "konzoleto", "zgoda-steam")
MODE_FILE = os.path.join(os.path.dirname(CONSENT_FILE), "tryb")    # where herdr runs: lokalnie | ssh | brak (wspolne/tryb.sh)


def log(*a):
    print(*a, flush=True)


def config_paths(name="salto"):
    """Settings files, lowest priority first: the overlay copy written by the installer (from the private/ directory of
    a private clone), then the user's own ~/.config/konzoleto/<name>.toml. $SALTO_CONFIG names one file instead."""
    one = os.environ.get(name.upper() + "_CONFIG")
    if one:
        return [one]
    data = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    cfg = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return [os.path.join(data, "konzoleto", "overlay", name + ".toml"), os.path.join(cfg, "konzoleto", name + ".toml")]


def load_config(paths):
    """Keys of all the files that exist, later files winning key by key. A file that cannot be read is skipped."""
    merged = {}
    for path in paths:
        if not os.path.isfile(path):
            continue
        if tomllib is None:
            log(f"settings {path} ignored: this Python has no tomllib (needs 3.11+)")
            continue
        try:
            with open(path, "rb") as f:
                merged.update(tomllib.load(f))
        except (OSError, ValueError) as e:
            log(f"settings {path} ignored: {e}")
    return merged


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def apply_config(cfg):
    """Overrides the module defaults with the settings; a key of the wrong type or an unknown key is reported and skipped,
    never fatal. Keys:
      osk_top       list of app names (as Steam shows them) that get the on-screen keyboard at the top    ["konzoleto", "konsoleto", "Konsole"]
      sidebar       fraction of the width taken by the herdr sidebar in Konsole; 0 = do not watch it      0.32
      park          [x, y] fractions of the screen where the pointer is put                                [0.75, 0.5]
      ext_pad       substring of the evdev name of the external pad; "" = no external pad                 "8BitDo"
      ext_l4_macro  evdev button codes that together mean "L4" on the external pad; [] = off              [307, 308, 310] (8BitDo)
    """
    global OSK_TOP, SIDEBAR, PARK, EXT_PAD, L4_MACRO
    for key, value in cfg.items():
        if key == "osk_top" and isinstance(value, list) and all(isinstance(x, str) for x in value):
            OSK_TOP = list(value)
        elif key == "sidebar" and _number(value) and 0 <= value < 1:
            SIDEBAR = float(value)
        elif key == "park" and isinstance(value, list) and len(value) == 2 and all(_number(x) and 0 <= x <= 1 for x in value):
            PARK = (float(value[0]), float(value[1]))
        elif key == "ext_pad" and isinstance(value, str):
            EXT_PAD = value
        elif key == "ext_l4_macro" and isinstance(value, list) and len(value) != 1 and all(
                isinstance(x, int) and not isinstance(x, bool) for x in value):
            L4_MACRO = tuple(value)
        else:
            log(f"settings: key {key!r} skipped (unknown key or wrong value: {value!r})")
    if "ext_l4_macro" not in cfg and "8BitDo" not in EXT_PAD:
        L4_MACRO = ()    # the default combination is a quirk of one pad, not of whatever pad is named instead


def cef_allowed():
    """True when the user consented to Steam's CEF remote debugging ("debug=tak" in CONSENT_FILE; the last line wins)."""
    value = ""
    try:
        with open(CONSENT_FILE) as f:
            for line in f:
                if line.startswith("debug="):
                    value = "".join(line.split("=", 1)[1].split())
    except (OSError, ValueError):
        return False
    return value == "tak"


def next_app(apps, focused):
    """Następna aplikacja w zapamiętanej kolejności albo None, gdy nie ma dokąd przełączać."""
    if not apps:
        return None
    if focused in apps:
        return apps[(apps.index(focused) + 1) % len(apps)] if len(apps) > 1 else None
    return apps[0]             # fokus na Steamie (menu): wróć do pierwszej aplikacji


def prev_app(apps, focused):
    """Poprzednia aplikacja w zapamiętanej kolejności albo None, gdy nie ma dokąd przełączać."""
    if not apps:
        return None
    if focused in apps:
        return apps[(apps.index(focused) - 1) % len(apps)] if len(apps) > 1 else None
    return apps[-1]            # fokus na Steamie (menu): wróć do ostatniej aplikacji


def remember(memory, live):
    """Zapamiętana kolejność: znane aplikacje zostają na swoich miejscach także po zamknięciu, nowe lądują na końcu."""
    return memory + [a for a in live if a not in memory]


def cycle(memory, live):
    """Kolejność do przełączania: zapamiętana, ale tylko uruchomione aplikacje."""
    return [a for a in memory if a in live]


def load_order():
    try:
        with open(ORDER_FILE) as f:
            return [a for a in json.load(f) if isinstance(a, int)]
    except (OSError, ValueError, TypeError):
        return []


def save_order(memory):
    try:
        os.makedirs(os.path.dirname(ORDER_FILE), exist_ok=True)
        with open(ORDER_FILE, "w") as f:
            json.dump(memory, f)
    except OSError as e:
        log(f"nie zapisano kolejności: {e}")


def root_props(*names):
    """{nazwa: wartości CARDINAL} właściwości root okna gamescope (jeden xprop na wszystkie); bez gamescope pusto."""
    try:
        out = subprocess.run(["xprop", "-root", *names], capture_output=True, text=True, timeout=3,
                             env={**os.environ, "DISPLAY": DISPLAY}).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    found = {}
    for line in out.splitlines():
        name, eq, values = line.partition("=")
        if eq:
            found[name.split("(")[0].strip()] = [int(v) for v in values.replace(",", " ").split() if v.isdigit()]
    return found


def snapshot():
    """(aplikacje do przełączania, aplikacja z fokusem) albo (None, None) poza trybem gry."""
    props = root_props("GAMESCOPE_FOCUSABLE_APPS", "GAMESCOPE_FOCUSED_APP")
    apps, focused = props.get("GAMESCOPE_FOCUSABLE_APPS"), props.get("GAMESCOPE_FOCUSED_APP")
    if apps is None:
        return None, None
    return [a for a in apps if a != STEAM_UI], focused[0] if focused else None


def baselayer_order(current, target):
    """Lista dla GAMESCOPECTRL_BASELAYER_APPID: cel na początku, reszta bez zmian (Steam trzyma tam też swój stos)."""
    return [target] + [a for a in current if a != target]


def switch(appid):
    """Wysuwa uruchomioną aplikację na wierzch — tak jak robi to Steam, bez uruchamiania czegokolwiek."""
    value = ", ".join(str(a) for a in baselayer_order(root_props(BASELAYER).get(BASELAYER) or [], appid))
    try:
        subprocess.run(["xprop", "-root", "-f", BASELAYER, "32c", "-set", BASELAYER, value],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3,
                       env={**os.environ, "DISPLAY": DISPLAY})
    except (OSError, subprocess.SubprocessError) as e:
        log(f"xprop: {e}")
        return
    steam_ui(appid, switched=True)


def ws_frame(payload):
    """Ramka tekstowa WebSocket od klienta (zamaskowana, jak każe RFC 6455)."""
    n = len(payload)
    head = b"\x81" + (bytes([0x80 | n]) if n < 126 else b"\xfe" + struct.pack(">H", n) if n < 65536
                      else b"\xff" + struct.pack(">Q", n))
    mask = os.urandom(4)
    return head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload))


def ws_read(sock, buf):
    """Jedna ramka od serwera (niezamaskowana): (payload, reszta bufora)."""
    def need(n):
        nonlocal buf
        while len(buf) < n:
            chunk = sock.recv(65536)
            if not chunk:
                raise OSError("CEF zamknął połączenie")
            buf += chunk
    need(2)
    n, off = buf[1] & 0x7F, 2
    if n == 126:
        need(4)
        n, off = struct.unpack(">H", buf[2:4])[0], 4
    elif n == 127:
        need(10)
        n, off = struct.unpack(">Q", buf[2:10])[0], 10
    need(off + n)
    return buf[off:off + n], buf[off + n:]


def cef_eval(expr):
    """Wynik wyrażenia JS w SharedJSContext Steama albo None (brak CEF, błąd). Bez zewnętrznych bibliotek:
    na SteamOS /usr/bin/python3 nie ma modułu websockets."""
    host, port = CEF.rsplit(":", 1)
    try:
        with urllib.request.urlopen(f"http://{CEF}/json/list", timeout=2) as r:
            url = next(t["webSocketDebuggerUrl"] for t in json.load(r) if t.get("title") == "SharedJSContext")
        path = "/" + url.split("/", 3)[3]
        with socket.create_connection((host, int(port)), timeout=3) as sock:
            key = base64.b64encode(os.urandom(16)).decode()
            sock.sendall(f"GET {path} HTTP/1.1\r\nHost: {CEF}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                         f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
            buf = b""
            while b"\r\n\r\n" not in buf:
                chunk = sock.recv(4096)
                if not chunk:
                    return None
                buf += chunk
            head, buf = buf.split(b"\r\n\r\n", 1)
            if b" 101 " not in head.split(b"\r\n", 1)[0]:
                return None
            sock.sendall(ws_frame(json.dumps({"id": 1, "method": "Runtime.evaluate",
                                              "params": {"expression": expr, "returnByValue": True}}).encode()))
            while True:
                msg, buf = ws_read(sock, buf)
                reply = json.loads(msg)
                if reply.get("id") == 1:
                    return reply.get("result", {}).get("result", {}).get("value")
    except (OSError, StopIteration, ValueError, KeyError, IndexError, TypeError, AttributeError,
            http.client.HTTPException):                         # the last three: something else than Steam answers on that port
        return None


# Doinstalowywane w interfejsie Steama (znika przy każdym jego przeładowaniu, więc sprawdzamy co CEF_EVERY):
# - pozycja klawiatury ekranowej per aplikacja: Steam ustawia ją raz, przy montowaniu klawiatury
#   (InitKeyboardLocation ← „Pozycja początkowa"), więc ustawiamy ją sami przy każdym pokazaniu;
# - ≡ z nAppID innym niż aplikacja na wierzchu: Steam Input potrafi przypisać ≡ w Vivaldi do Konsole (bez
#   względu na to, czy przełączono L4+R4, czy menu Steama; przyczyny nie znamy), a interfejs pomija takie
#   żądanie. Powtarzamy je wtedy z appid aplikacji na wierzchu — chyba że klawiatura już jest (trasa
#   /keyboard), bo wtedy ≡ ją chowa. Po takim ≡ Steam ok. 0,1 s później dosyła drugie (już nie do naszego
#   nasłuchu), które chowa świeżo pokazaną klawiaturę — dlatego przez HOLD ms od pokazania ignorujemy chowanie.
STEAM_UI_JS = """(() => {
  const S = SteamUIStore, TOP = %s, HOLD = 400;
  for (const w of S.m_WindowStore.SteamUIWindows) {
    const v = w.VirtualKeyboardManager;
    if (!v || v.__salto3) continue;
    const proto = Object.getPrototypeOf(v);
    delete v.InitKeyboardLocation;
    v.SetVirtualKeyboardVisible = function (...a) {
      const i = this.k_rgKeyboardLocations.indexOf(TOP.includes(S.MainRunningApp?.display_name) ? "center-top" : "center-bottom");
      if (i >= 0) this.RotateKeyboardLocation(false, null, i);
      this.__saltoShown = Date.now();
      return proto.SetVirtualKeyboardVisible.apply(this, a);
    };
    v.SetVirtualKeyboardHidden = function (...a) {
      if (Date.now() - (this.__saltoShown || 0) < HOLD) return;
      return proto.SetVirtualKeyboardHidden.apply(this, a);
    };
    v.__salto3 = 1;
  }
  if (!window.__saltoKb) {
    window.__saltoKb = [];
    SteamClient.Input.RegisterForUserKeyboardMessages(m => {
      const main = S.MainRunningAppID;
      if (!m.bChordInvoked || !m.nAppID || !main || m.nAppID == main) return;
      const open = S.m_WindowStore.SteamUIWindows.some(w => w.BRouteMatch("/keyboard"));
      window.__saltoKb.push([m.nAppID, main, !open]);
      if (!open) S.OnModalKeyboardMessage({...m, nAppID: main});
    });
  }
  if (%d) S.SetRunningApp(%d);
  return {main: S.MainRunningAppID, miss: window.__saltoKb.splice(0)};
})()"""
OSK_TOP = ["konzoleto", "konsoleto", "Konsole"]   # (the last two: former names of the shortcut) klawiatura ekranowa u góry (herdr ma prompt na dole); reszta — na dole


def steam_ui(appid, switched):
    """Pilnuje dodatków w interfejsie Steama; po zmianie aplikacji mówi mu, która jest na wierzchu
    (tam rysuje klawiaturę ekranową). Only with the user's consent (cef_allowed): without it CEF is never contacted."""
    if not cef_allowed():
        return
    res = cef_eval(STEAM_UI_JS % (json.dumps(OSK_TOP), switched, int(appid)))
    if not isinstance(res, dict):
        if switched:
            log(f"Steam UI niedostępny (CEF) przy przełączeniu na {appid} — ≡ może nie pokazać klawiatury")
        return
    if switched and res.get("main") != appid:
        log(f"Steam UI nie zsynchronizowany z {appid} (główna: {res.get('main')})")
    for got, main, fixed in res.get("miss") or []:
        log(f"≡ z nAppID {got}, a na wierzchu {main}" + (" — klawiatura pokazana dla aplikacji na wierzchu" if fixed else ""))


def park_target(x, y, w, h, switched=False, konsole=False):
    """Dokąd przenieść kursor albo None: ruszamy kursor odstawiony do rogu (0,0), każdy po zmianie
    aplikacji (Konsole i Vivaldi dzielą X :1, więc kursor zostaje tam, gdzie zostawiła go prawa gałka
    Vivaldi — np. nad paskiem herdr) i, gdy na wierzchu jest Konsole, każdy nad paskiem bocznym herdr
    (dotyk ekranu zostawia tam kursor, a kółko z lewej gałki przewija wtedy pasek, nie panel).
    Poza tym nie walczymy z prawym gładzikiem."""
    if not (w and h):
        return None
    if switched or (x, y) == (0, 0) or (konsole and x < w * SIDEBAR):
        return int(w * PARK[0]), int(h * PARK[1])
    return None


def xdotool(*args):
    return subprocess.run(["xdotool", *args], capture_output=True, text=True, timeout=3,
                          env={**os.environ, "DISPLAY": APP_DISPLAY}).stdout


def herdr_unused():
    """True when the user told the installer that there is no herdr (`install.sh tryb brak`): then there is no sidebar."""
    try:
        with open(MODE_FILE) as f:
            return f.readline().strip() == "brak"
    except (OSError, ValueError):
        return False


def park_pointer(switched=False):
    """Moves the pointer when park_target says so. True when Konsole is on top and its sidebar needs further watching."""
    konsole = False
    try:
        pos = dict(kv.split("=", 1) for kv in xdotool("getmouselocation", "--shell").split())
        w, h = map(int, xdotool("getdisplaygeometry").split())
        konsole = xdotool("getwindowfocus", "getwindowclassname").strip().lower() == "konsole"
        konsole = konsole and SIDEBAR > 0 and not herdr_unused()
        target = park_target(int(pos["X"]), int(pos["Y"]), w, h, switched, konsole)
        if target:
            xdotool("mousemove", *map(str, target))
            log(f"kursor z ({pos['X']},{pos['Y']}) ->", target, "(zmiana aplikacji)" if switched else "")
    except (OSError, subprocess.SubprocessError, KeyError, ValueError):
        pass
    return konsole


def open_deck():
    for path in glob.glob("/sys/class/hidraw/hidraw*"):
        try:
            with open(path + "/device/uevent") as f:
                if DECK_HID not in f.read():
                    continue
            # trzy interfejsy USB; stan przycisków nadaje ostatni (…:1.2)
            if not os.path.realpath(path + "/device").rsplit("/", 2)[1].endswith(":1.2"):
                continue
            return os.open("/dev/" + os.path.basename(path), os.O_RDONLY | os.O_NONBLOCK)
        except (OSError, IndexError):
            continue
    return None


def paddle_state(data, state, now):
    """Aktualizuje stan L4/R4 po paczce raportów. `state` = {"L4": [od kiedy wciśnięta, czy już obsłużona], ...};
    wciśnięcie przy drugiej łopatce już trzymanej uznajemy za chord i nie robimy nic (L4+R4 to skrót fidbeku diktilo)."""
    for off in range(0, len(data) - 63, 64):
        if data[off:off + 3] != DECK_REPORT:
            continue
        raw = data[off + 8:off + 14]
        down = {n: bool(raw[b - 8] >> bit & 1) for n, (b, bit) in (("L4", L4), ("R4", R4))}
        for n, pressed in down.items():
            if not pressed:
                state.pop(n, None)
            elif n not in state:
                state[n] = [now, False]
        if "L4" in state and "R4" in state:             # obie naraz: nic nie przełącza, dopóki jedna nie zostanie puszczona
            state["L4"][1] = state["R4"][1] = True
    return state


def paddle_actions(state, now):
    """Które łopatki przytrzymano dość długo (SHORT_HOLD) i jeszcze nie przełączyły: lista "prev"/"next"."""
    acts = []
    for n, v in state.items():
        if not v[1] and now - v[0] >= SHORT_HOLD:
            v[1] = True
            acts.append("prev" if n == "L4" else "next")
    return acts


def open_pads(known):
    """Zewnętrzne pady (evdev) jeszcze nieotwarte, czyli spoza `known`: {ścieżka: fd}."""
    found = {}
    if not EXT_PAD:                                                 # "" would match every input device
        return found
    for name_path in glob.glob("/sys/class/input/event*/device/name"):
        try:
            with open(name_path) as f:
                if EXT_PAD not in f.read():
                    continue
            dev = "/dev/input/" + name_path.split("/")[4]
            if dev not in known:
                found[dev] = os.open(dev, os.O_RDONLY | os.O_NONBLOCK)
        except OSError:
            continue
    return found


def macro_l4(state, code, value, now):
    """8BitDo Ultimate 2C w trybie Bluetooth wysyła z „L4” jedno naciśnięcie jako trzy przyciski naraz (L4_MACRO: X, Y, L1),
    a nie BTN_C. Trzy przyciski wciśnięte w ciągu L4_MACRO_WINDOW to L4 (wpis „L4” w `state`); puszczenie któregokolwiek
    z nich puszcza L4. Pojedyncze X, Y albo L1 nie liczą się. Znacznik trzymamy w `state["_L4"]` ze stanem „obsłużone”,
    więc `paddle_actions` go pomija."""
    tri = state.setdefault("_L4", [now, True, {}])
    if value:
        tri[2][code] = now
        times = tri[2]
        if len(times) == len(L4_MACRO) and max(times.values()) - min(times.values()) <= L4_MACRO_WINDOW and "L4" not in state:
            state["L4"] = [min(times.values()), False]
    else:
        tri[2].pop(code, None)
        state.pop("L4", None)                                    # puszczenie któregokolwiek z trzech puszcza L4


def pad_state(data, state, now):
    """Jak `paddle_state`, ale dla zdarzeń evdev zewnętrznego pada: BTN_C liczy się jak L4, BTN_Z jak R4 (EXT_BUTTONS).
    Oba naraz to skrót fidbeku z diktilo (C+Z), więc żaden z nich nie przełącza aplikacji."""
    for off in range(0, len(data) - EV_SIZE + 1, EV_SIZE):
        _, _, etype, code, value = struct.unpack("llHHi", data[off:off + EV_SIZE])
        if etype == EV_KEY and code in L4_MACRO and value != 2:
            macro_l4(state, code, value, now)
        if etype != EV_KEY or code not in EXT_BUTTONS or value == 2:    # 2 = autopowtórzenie
            continue
        name = EXT_BUTTONS[code]
        if not value:
            state.pop(name, None)
        elif name not in state:
            state[name] = [now, False]
        if "L4" in state and "R4" in state:
            state["L4"][1] = state["R4"][1] = True
    return state


class Chores:
    """What salto does by the clock rather than on a button. A game must not pay for it: the pointer and the Steam interface
    are touched when the app on top changes, and afterwards only as often as they need."""

    def __init__(self):
        self.seen, self.changed, self.synced, self.parked, self.konsole = None, *[float("-inf")] * 3, False

    def run(self, now, apps, focused):
        switched = focused != self.seen
        if switched:
            self.changed, self.konsole = now, False
        if apps and focused in apps:
            # after a change the window of the app may come up late; later only Konsole needs close watching (the herdr sidebar)
            if self.konsole or now - self.changed < SETTLE or now - self.parked >= PARK_EVERY:
                self.parked = now
                self.konsole = park_pointer(switched=switched and self.seen is not None)
            if switched or now - self.synced >= CEF_EVERY:   # sync też po starcie demona i zmianach spoza łopatek
                self.synced = now
                steam_ui(focused, switched=switched)
        self.seen = focused


def serve():
    """The daemon's loop; an error in it closes the pads and goes to run_forever()."""
    fd, paddles, memory, last, tick = None, {}, load_order(), float("-inf"), 0.0
    chores = Chores()
    pads = {}                                                       # ścieżka evdev -> [fd, stan C/Z jak w `paddles`]
    try:
        while True:
            if time.monotonic() >= tick:
                # zegar, nie brak danych z pada: Deck nadaje raporty bez przerwy, select prawie nigdy nie czeka
                tick = time.monotonic() + TICK
                apps, focused = snapshot()
                remembered = remember(memory, apps or [])
                if remembered != memory:
                    memory = remembered
                    save_order(memory)
                chores.run(time.monotonic(), apps, focused)
                for path, pfd in open_pads(pads).items():               # pad wraca po ponownym połączeniu bluetooth
                    pads[path] = [pfd, {}]
                    log(f"pad: {path} ({EXT_PAD})")
            if fd is None:
                fd = open_deck()
                if fd is None and not pads:
                    time.sleep(TICK)
                    continue
                if fd is not None:
                    log("pad: kontroler Decka")
            pending = [paddles] + [p[1] for p in pads.values()]
            waiting = any(not v[1] for st in pending for v in st.values())
            if not waiting:
                time.sleep(REST)
            wait = SHORT_HOLD / 4 if waiting else TICK              # trzymany przycisk: sprawdzaj próg
            ready = select.select(([fd] if fd is not None else []) + [p[0] for p in pads.values()], [], [], wait)[0]
            actions = []
            if fd in ready:
                chunks = []
                try:
                    for _ in range(2048):                   # ok. 250 raportów/s, hidraw oddaje jeden na read()
                        chunks.append(os.read(fd, 64))
                except BlockingIOError:
                    pass
                except OSError:
                    log("pad odłączony: kontroler Decka")
                    os.close(fd)
                    fd, paddles = None, {}
                    chunks = []
                paddles = paddle_state(b"".join(chunks), paddles, time.monotonic())
            actions += paddle_actions(paddles, time.monotonic())
            for path, pad in list(pads.items()):
                data = b""
                if pad[0] in ready:
                    try:
                        data = os.read(pad[0], EV_SIZE * 64)
                    except BlockingIOError:
                        pass
                    except OSError:
                        log(f"pad odłączony: {path}")
                        os.close(pad[0])
                        del pads[path]
                        continue
                pad[1] = pad_state(data, pad[1], time.monotonic())
                actions += paddle_actions(pad[1], time.monotonic())     # próg SHORT_HOLD mija też bez nowych zdarzeń
            if not actions or time.monotonic() - last < DEBOUNCE:
                continue
            apps, focused = snapshot()
            if apps is None:
                continue                                    # tryb desktopowy
            memory = remember(memory, apps)
            order = cycle(memory, apps)
            move = prev_app if actions[0] == "prev" else next_app
            target = move(order, focused)
            log(f"przełącz ({actions[0]}): {focused} -> {target} (aplikacje: {order})")
            if target is not None:
                last = time.monotonic()
                switch(target)
    finally:
        for f in [fd] + [p[0] for p in pads.values()]:
            if f is not None:
                os.close(f)


def run_forever():
    """An unexpected error costs a pause of a few seconds, not the 30 s systemd waits before it starts the daemon again."""
    pause = CRASH_PAUSE
    while True:
        started = time.monotonic()
        try:
            serve()
        except Exception as e:  # noqa: BLE001
            if time.monotonic() - started > 60:
                pause = CRASH_PAUSE
            log(f"error: {type(e).__name__}: {e}; starting again in {pause:.0f} s")
            time.sleep(pause)
            pause = min(pause * 2, 30.0)


if __name__ == "__main__":
    try:
        apply_config(load_config(config_paths()))
        run_forever()
    except KeyboardInterrupt:
        sys.exit(0)
