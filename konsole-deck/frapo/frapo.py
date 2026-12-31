#!/usr/bin/env python3
"""frapo — stuknięcie ≡ bez przecieku w akordzie View + ≡: ≡ = klawiatura. View czyta tylko po to, żeby rozpoznać akord.

Stuknięcie View (dyktowanie, PC-020) wykonuje od diktilo TASK-93 sam demon Diktilo (czyta View z hidraw, ta sama logika
stuknięcia); do tego czasu robił to w Konsole frapo przez kolejkę ctl. Akcja DICTATE zostaje w kodzie, ale żadna
aplikacja w APPS jej nie używa — wpisanie jej z powrotem przy dyktującym Diktilo przełączałoby dwa razy.

Dlaczego osobny demon: Steam Input tłumi akord tylko u przycisku wciśniętego JAKO DRUGI. Pierwszy zdąży uruchomić swoje
stuknięcie przy puszczeniu, więc samo View + ≡ potrafiło wysłać Esc albo otworzyć klawiaturę ekranową (decyzja PC-014 w repo steamdeck).
Układ aplikacji nie ma więc bindingu na stuknięcie View ani ≡ (PC-019; zostaje tylko przytrzymanie: ≡ = F1, ściągawka; Esc to B), a stuknięcie
wykonuje ten demon, który widzi oba przyciski z hidraw (jak diktilo, salto i rado):

- przycisk wciśnięty, gdy drugi jest już trzymany (albo odwrotnie, w dowolnej kolejności), nie jest stuknięciem: obaj
  zostają „zużyci” aż do puszczenia, więc stuknięcie niczego nie wysyła (akord View + ≡ zostaje wolny);
- stuknięcie = puszczenie bez partnera i krócej niż LONG_S (dłużej to przytrzymanie: ściągawka z układu, F1);
- akcja idzie od razu przy puszczeniu (bez opóźnienia, bo wiadomo już, czy partner dołączył).

Akcje per aplikacja (klasa okna z fokusem; aplikacje spoza tabeli APPS mają stuknięcia w swoim układzie Steam Input i demon
ich nie rusza): ≡ = klawiatura ekranowa Steama przełączana tą samą funkcją interfejsu, którą woła
sygnał SHOW_KEYBOARD z kontrolera (SteamUIStore.OnModalKeyboardMessage z bChordInvoked) przez zdalne debugowanie CEF
(127.0.0.1:8080, flaga ~/.local/share/Steam/.cef-enable-remote-debugging, tak jak w salto). Gdy klawiatura już
jest (trasa /keyboard), demon nic nie robi: wtedy układ klawiatury Steama sam obsługuje View i ≡ (≡ ją chowa).
Demon rusza dopiero, gdy uklad.sh (konzoleto) zapisze znacznik frapo-aktywny, czyli gdy zastosowany układ Decka nie ma już
stuknięcia ≡ (inaczej szłoby dwa razy). W trybie desktopowym (brak gamescope) demon nic nie robi. Zewnętrzne pady (evdev) nie są obsługiwane: ich układ Konsole
zachowuje stuknięcia w Steam Input (konzoleto, gen_generic.py).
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

DISPLAY = os.environ.get("FRAPO_DISPLAY", ":0")          # X Steama w gamescope
APP_DISPLAY = os.environ.get("FRAPO_APP_DISPLAY", ":1")  # X aplikacji w gamescope
CEF = os.environ.get("FRAPO_CEF", "127.0.0.1:8080")      # zdalne debugowanie interfejsu Steama
STEAM_UI = 769                                           # „aplikacja” Steam (menu): demon nic nie robi

DECK_HID = "28DE:00001205"
DECK_REPORT = b"\x01\x00\x09"
BUTTONS = {"view": (9, 4), "menu": (9, 6)}               # (bajt, bit) w raporcie stanu; jak w diktilo-deck (View = Select, ≡ = Start)
LONG_S = 0.4                                             # dłuższe przytrzymanie to nie stuknięcie (≡: F1 z układu = ściągawka)

KEYBOARD, DICTATE = "klawiatura", "dyktowanie"
APPS = {                                                  # klasa okna (małe litery) -> {przycisk: akcja}
    # herdr działa w oknie Konsole; Esc to B. View: stuknięcie = dyktowanie, ale wykonuje je Diktilo (diktilo TASK-93),
    # przytrzymanie = ściągawka (układ); akord View + ≡ nie jest stuknięciem, więc zostaje wolny na przyszłe użycie
    "konsole": {"menu": KEYBOARD},
}

# znacznik od uklad.sh (konzoleto): jest, gdy zastosowany układ Decka nie ma już stuknięć View i ≡. Bez niego demon nic nie
# robi, żeby w okresie, gdy układ jeszcze czeka na restart Steama, stuknięcie nie szło dwa razy (układ + demon).
ACTIVE_FILE = os.path.expanduser(os.environ.get("FRAPO_ACTIVE", "~/.local/state/steamdeck/konsole-deck-uklad/frapo-aktywny"))

# kolejka poleceń Diktilo (stato.rs: „toggle” zaczyna albo kończy dyktowanie do okna z fokusem)
DIKTILO_CTL = os.path.expanduser(os.environ.get("FRAPO_CTL", "~/.local/state/diktilo/ctl"))

# Consent to Steam's CEF remote debugging: the line `debug=tak` (written by `bash install.sh steam-zgoda`). Read on every
# use, as in salto, so a withdrawn consent works even where the service could not be stopped.
CONSENT_FILE = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "konzoleto", "zgoda-steam")

KEYBOARD_OPEN_JS = "SteamUIStore.m_WindowStore.SteamUIWindows.some(w => w.BRouteMatch('/keyboard'))"
KEYBOARD_TOGGLE_JS = ("(() => { SteamUIStore.OnModalKeyboardMessage({nAppID: SteamUIStore.MainRunningAppID || 0, "
                      "bChordInvoked: true}); return 'ok'; })()")


def log(*a):
    print(*a, flush=True)


class Taps:
    """Czysta logika stuknięć: `update(down, now)` po każdym raporcie. Stan: {przycisk: [od kiedy, zużyty, kontekst]}."""

    def __init__(self):
        self.state = {}

    def update(self, down, now):
        """down = zbiór wciśniętych przycisków (nazwy z BUTTONS). Zwraca (wciśnięte, stuknięcia): wciśnięte to nazwy,
        które właśnie się zaczęły (wołający może dopisać kontekst przez `set_ctx`), stuknięcia to [(nazwa, kontekst)]."""
        pressed, taps = [], []
        for n in BUTTONS:
            if n in down and n not in self.state:
                if self.state:                                   # drugi przycisk przy już trzymanym: akord (w dowolnej kolejności)
                    for s in self.state.values():
                        s[1] = True
                    self.state[n] = [now, True, None]
                else:
                    self.state[n] = [now, False, None]
                pressed.append(n)
        for n in list(self.state):
            if n not in down:
                t0, used, ctx = self.state.pop(n)
                if not used and now - t0 < LONG_S:
                    taps.append((n, ctx))
        return pressed, taps

    def set_ctx(self, name, ctx, took=0.0):
        """`took` = seconds spent on finding the context: no report was read meanwhile, so they do not count as holding."""
        if name in self.state:
            self.state[name][2] = ctx
            self.state[name][0] += took


def decide(name, ctx):
    """Akcja dla stuknięcia `name` w kontekście (klasa okna albo None, czy klawiatura Steama jest otwarta) lub None."""
    cls, keyboard_open = ctx if ctx else (None, False)
    table = APPS.get(cls or "")
    if not table:
        return None
    action = table.get(name)
    if action == KEYBOARD and keyboard_open:
        return None                      # klawiaturę otwartą obsługuje zestaw klawiatury Steama (≡ ją chowa)
    return action


# --- gamescope / X ----------------------------------------------------------------------------------------------

def root_prop(name):
    """Wartości CARDINAL właściwości root okna gamescope albo None, gdy gamescope nie ma."""
    try:
        out = subprocess.run(["xprop", "-root", name], capture_output=True, text=True, timeout=3,
                             env={**os.environ, "DISPLAY": DISPLAY}).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    if "=" not in out:
        return None
    return [int(v) for v in out.split("=", 1)[1].replace(",", " ").split() if v.isdigit()]


def focused_class():
    """Klasa okna aplikacji z fokusem (małe litery) albo None (menu Steama, desktop, błąd)."""
    app = root_prop("GAMESCOPE_FOCUSED_APP")
    if not app or app[0] == STEAM_UI:
        return None
    try:
        out = subprocess.run(["xdotool", "getwindowfocus", "getwindowclassname"], capture_output=True, text=True,
                             timeout=3, env={**os.environ, "DISPLAY": APP_DISPLAY}).stdout.strip().lower()
    except (OSError, subprocess.SubprocessError):
        return None
    return out or None


# --- CEF (bez zewnętrznych bibliotek: /usr/bin/python3 na SteamOS nie ma modułu websockets) -----------------------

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


def cef_eval(expr):
    """Wynik wyrażenia JS w SharedJSContext Steama albo None (brak zgody „debug”, brak CEF, błąd)."""
    if not cef_allowed():
        return None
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


def toggle_dictation():
    """Zlecenie Diktilo: zacznij albo skończ dyktowanie (kolejka ctl, bez czekania: brak demona = brak czytelnika)."""
    try:
        fd = os.open(DIKTILO_CTL, os.O_WRONLY | os.O_NONBLOCK)
    except OSError as e:
        log(f"dyktowanie: kolejka {DIKTILO_CTL} niedostępna ({e.strerror}) — Diktilo nie działa?")
        return
    try:
        os.write(fd, b"toggle\n")
    except OSError as e:
        log(f"dyktowanie: zapis do kolejki nie powiódł się ({e.strerror})")
    finally:
        os.close(fd)


def keyboard_open():
    return cef_eval(KEYBOARD_OPEN_JS) is True


def toggle_keyboard():
    if cef_eval(KEYBOARD_TOGGLE_JS) != "ok":
        log("klawiatura: Steam UI niedostępny przez CEF (zgoda „debug”, flaga .cef-enable-remote-debugging, restart Steama?)")


# --- hidraw ---------------------------------------------------------------------------------------------------------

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


def buttons_down(report):
    """Zbiór wciśniętych przycisków (View, ≡) z jednego 64-bajtowego raportu stanu; None, gdy to nie raport stanu."""
    if report[:3] != DECK_REPORT:
        return None
    return {n for n, (b, bit) in BUTTONS.items() if report[b] >> bit & 1}


def context():
    """Kontekst zdejmowany przy wciśnięciu (przed tym, jak Steam zdąży zmienić stan): klasa okna, klawiatura otwarta?
    Bez znacznika układu (ACTIVE_FILE) klasa to None, więc stuknięcie nic nie robi."""
    if not os.path.exists(ACTIVE_FILE):
        return None, False
    cls = focused_class()
    if cls not in APPS:
        return cls, False
    return cls, keyboard_open()


def run(name, ctx):
    action = decide(name, ctx)
    if action is None:
        return
    log(f"stuknięcie {name} w {ctx[0]}: {action}")
    if action == KEYBOARD:
        toggle_keyboard()
    elif action == DICTATE:
        toggle_dictation()


def serve():
    fd, taps = None, Taps()
    while True:
        if fd is None:
            fd = open_deck()
            if fd is None:
                time.sleep(5)
                continue
            log("pad: kontroler Decka")
        select.select([fd], [], [], 5)
        chunks = []
        try:
            for _ in range(2048):                       # ok. 250 raportów/s, hidraw oddaje jeden na read()
                chunks.append(os.read(fd, 64))
        except BlockingIOError:
            pass
        except OSError:
            log("pad odłączony: kontroler Decka")
            os.close(fd)
            fd, taps = None, Taps()
            continue
        now = time.monotonic()
        for report in chunks:
            down = buttons_down(report)
            if down is None:
                continue
            pressed, done = taps.update(down, now)
            for n in pressed:
                # the context is only for a button that may still turn out to be a tap and has an action in some app
                if not taps.state[n][1] and any(n in table for table in APPS.values()):
                    taps.set_ctx(n, context(), time.monotonic() - now)
            for name, ctx in done:
                run(name, ctx)


if __name__ == "__main__":
    try:
        serve()
    except KeyboardInterrupt:
        sys.exit(0)
