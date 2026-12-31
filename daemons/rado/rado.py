#!/usr/bin/env python3
"""rado — mouse wheel from the Steam Deck's left stick, at a pace proportional to the tilt (in Konsole, with R2 held).

Steam Input in "Analog Emulation" mode does not scale the wheel with the tilt: a measurement gave the same pace, about
44 notches/s, for a light and a full tilt. So the tilt is read here from hidraw (int16 at byte 50 of the state report,
up = positive) and the wheel is sent with xdotool to the X display of the apps (:1).

Pace: a tilt beyond the dead zone gives one notch at once, then RATE_MIN…RATE_MAX notches/s (a power curve, so the low
end is precise). Holding the stick scrolls continuously.
The daemon acts only in the apps listed in APPS: by default Konsole with R2 held (without R2 the left stick is the
command wheel of the pad layout). Everywhere else (games) the stick belongs to Steam Input.
R2 is read from the analog trigger (int16 at byte 46), with hysteresis. The Konsole pad layout must not map ↑/↓ of the
left stick to the wheel in its R2 layer at the same time, or it would scroll twice.
A tap of R2 in Konsole (released after a short time, the stick not moved) sends TAP_KEY (Ctrl+Alt+L = jump to the agent
in herdr, the binding of herdr-focus-top-agent in herdr/config-pad.toml of the konzoleto repo). Steam Input cannot do
it: R2 is a layer there (mode_shift on Full_Press) and a key from the same activator would auto-repeat. Here we know
the layer was not used, and the key goes once.

Settings: optional TOML files, see load_config() and apply_config() below; the defaults are in the constants.
"""
import fcntl
import glob
import os
import select
import struct
import subprocess
import sys
import time

try:
    import tomllib             # Python 3.11+ (SteamOS has it); without it the settings files are ignored
except ImportError:            # pragma: no cover
    tomllib = None

APP_DISPLAY = ":1"             # X aplikacji w gamescope (:0 to Steam)
DECK_HID = "28DE:00001205"
DECK_REPORT = b"\x01\x00\x09"
AXIS_Y = 50                    # bajt raportu: int16 LE, pion lewej gałki (w górę = +)
TRIGGER_R = 46                 # bajt raportu: int16 LE, analogowy R2 (0 = puszczony, ok. 32767 = do oporu)
R2_ON, R2_OFF = 8000, 4000     # próg R2 z histerezą; Steam włącza warstwę (mode_shift) przy lekkim wciśnięciu, więc niski
DEAD = 5000                    # próg wejścia: wychylenie od środka, poniżej którego gałka stoi (pomiar spoczynku: wahania ±1700)
DEAD_OFF = 3000                # histereza: raz uruchomiona gałka wyłącza się dopiero poniżej tego (bez migotania na progu)
FULL = 28000                   # wychylenie od środka uznawane za pełne (pomiar: mocno w górę 24000…32700 surowo)
ENGAGE_REPORTS = 3             # tyle kolejnych raportów (ok. 12 ms) ponad progiem, zanim ruszymy: pojedyncze zakłócenia nie liczą się
TRACK = 0.0008                 # wolne śledzenie spoczynku (stała czasowa ok. 5 s); spoczynek Decka nie jest stały: -1330 jednego
CENTER_LIMIT = 3500            # dnia, +1250 innego, więc środek sam podąża za nim, ale tylko w tych granicach
RATE_MIN, RATE_MAX = 3.0, 35.0  # ząbków/s przy brzegu strefy martwej i przy pełnym wychyleniu
# Klasa okna (małymi literami, początek) → (czy wymaga R2, RATE_MAX).
# Only Konsole by default: the daemon may act in an app only when that app's pad layout leaves ↑/↓ of the left stick
# free in the R2 layer. More apps: the setting `apps` (e.g. a browser, where one notch scrolls further than three lines
# in a terminal, so its peak pace should be lower).
APPS = {"konsole": (True, RATE_MAX)}
GAMMA = 1.5                    # >1: więcej precyzji przy lekkim wychyleniu
MAX_BURST = 4                  # ząbków w jednym wywołaniu xdotool (obrona przed zaległością po zacięciu)
FOCUS_EVERY = 0.5              # s; jak często sprawdzamy, co jest na wierzchu
FOREIGN_EVERY = 2.0            # s; to samo, gdy na wierzchu była aplikacja spoza naszych (gra)
SILENT = 0.2                   # s without a report of the Deck after which a tilted stick and a held R2 no longer count
REST = 0.025                   # s of sleep between reads while nothing is held or a game is on top; the Deck sends 250 reports/s
                               # and hidraw keeps 64 of them (0.25 s), so nothing is lost and the processor may sleep
CRASH_PAUSE = 2.0              # s before the loop starts again after an unexpected error (doubled up to 30)
DEBUG = bool(os.environ.get("RADO_DEBUG"))   # log every release of R2 (to tune TAP_MAX)
RETRY = 2.0                    # s; ponowne szukanie pada
TAP_MAX = 0.25                 # s; R2 puszczony szybciej niż tyle (i bez gałki) to stuknięcie = skok do agenta
TAP_KEY = "ctrl+alt+l"         # herdr: herdr-focus-top-agent (herdr/config-pad.toml w repo konzoleto); "" = bez skoku
TAP_APP = "konsole"            # skok tylko w Konsole; inne aplikacje i gry mają R2 po swojemu
# zewnętrzne pady (8BitDo, DualSense…) przez evdev: stuknięcie R2 = BTN_TR2; „użyte" = gałka lub D-pad w trakcie
EV_KEY, EV_ABS = 1, 3
BTN_TR2, ABS_X, ABS_Y, ABS_HAT0X, ABS_HAT0Y = 313, 0, 1, 16, 17
DPAD_KEYS = range(544, 548)    # BTN_DPAD_UP…RIGHT (część padów zamiast hata)
EXT_SKIP = ("steam", "valve", "deck")  # wbudowany kontroler Decka obsługuje hidraw, nie evdev
EXT_SCAN = 5.0                 # s; jak często szukamy nowo podłączonych padów
EVENT = struct.Struct("llHHi")


def log(*a):
    print(*a, flush=True)


def config_paths(name="rado"):
    """Settings files, lowest priority first: the overlay copy written by the installer (from the private/ directory of
    a private clone), then the user's own ~/.config/konzoleto/<name>.toml. $RADO_CONFIG names one file instead."""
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


# setting → module constant, for the plain numbers that are read at every use (tuning on a live Deck)
TUNING = {"dead": "DEAD", "dead_off": "DEAD_OFF", "full": "FULL", "rate_min": "RATE_MIN", "gamma": "GAMMA", "tap_max": "TAP_MAX"}


def apply_config(cfg):
    """Overrides the module defaults with the settings; a key of the wrong type or an unknown key is reported and skipped,
    never fatal. Keys:
      apps      table: window class (lower case, matched from its start) → { r2 = true|false, rate_max = notches/s }.
                The whole list of apps the daemon acts in; r2 = the wheel needs R2 held.   { konsole = { r2 = true, rate_max = 35 } }
      tap_key   key sent on a tap of R2 (xdotool name); "" = no tap action                  "ctrl+alt+l"
      tap_app   window class (start) in which the tap works                                "konsole"
      dead, dead_off, full, rate_min, gamma, tap_max   tuning numbers, see the constants above
    """
    global APPS, TAP_KEY, TAP_APP, DEAD, FULL
    defaults = DEAD, FULL
    for key, value in cfg.items():
        if key == "apps" and isinstance(value, dict) and all(
                isinstance(name, str) and isinstance(rule, dict) and isinstance(rule.get("r2", True), bool)
                and _number(rule.get("rate_max", RATE_MAX)) and rule.get("rate_max", RATE_MAX) > 0
                for name, rule in value.items()):
            APPS = {name.lower(): (rule.get("r2", True), float(rule.get("rate_max", RATE_MAX))) for name, rule in value.items()}
        elif key == "tap_key" and isinstance(value, str):
            TAP_KEY = value
        elif key == "tap_app" and isinstance(value, str) and value:
            TAP_APP = value.lower()
        elif key in TUNING and _number(value) and value > 0:
            globals()[TUNING[key]] = value
        else:
            log(f"settings: key {key!r} skipped (unknown key or wrong value: {value!r})")
    if FULL <= DEAD:                                    # the tilt is divided by their difference
        log(f"settings: dead {DEAD} and full {FULL} skipped (full must be greater than dead)")
        DEAD, FULL = defaults


class Stick:
    """Surowa oś Y → wychylenie -1…1 (dodatnie = w górę): ruchomy środek, próg z histerezą, krótki debounce."""

    def __init__(self):
        self.center, self.active, self.hits = 0.0, False, 0

    def release(self):
        """As if the stick had been let go; the learned rest position stays."""
        self.active, self.hits = False, 0

    def update(self, y):
        d = y - self.center
        a = abs(d)
        if self.active:
            self.active = a >= DEAD_OFF
        else:
            self.hits = self.hits + 1 if a > DEAD else 0
            self.active = self.hits >= ENGAGE_REPORTS
        if not self.active:
            if a < DEAD * 0.7:                          # gałka stoi: środek powoli podąża za spoczynkiem
                self.center = max(-CENTER_LIMIT, min(CENTER_LIMIT, self.center + (y - self.center) * TRACK))
            return 0.0
        mag = min((a - DEAD) / (FULL - DEAD), 1.0)
        return (1 if d > 0 else -1) * max(mag, 0.001)   # między DEAD_OFF a DEAD: najwolniejsze tempo, nie zatrzymanie


def rate(v, rate_max=RATE_MAX):
    """Ząbków na sekundę dla wychylenia |v| z (0, 1]."""
    return RATE_MIN + (rate_max - RATE_MIN) * min(abs(v), 1.0) ** GAMMA


def stick_ys(data):
    """Wartości osi Y ze wszystkich raportów stanu w paczce (64 B każdy), w kolejności nadejścia."""
    return [y for y, _ in stick_states(data)]


def stick_states(data):
    """(oś Y lewej gałki, analogowy R2) ze wszystkich raportów stanu w paczce (64 B każdy), w kolejności nadejścia."""
    return [(struct.unpack_from("<h", data, off + AXIS_Y)[0], struct.unpack_from("<h", data, off + TRIGGER_R)[0])
            for off in range(0, len(data) - 63, 64) if data[off:off + 3] == DECK_REPORT]


def r2_held(held, value):
    """R2 przytrzymany z histerezą: włącza się powyżej R2_ON, wyłącza poniżej R2_OFF."""
    return value > (R2_OFF if held else R2_ON)


class Tap:
    """Stuknięcie R2: update(now, held, stick) zwraca True w chwili puszczenia, jeśli R2 trwał krócej niż TAP_MAX
    i w tym czasie lewa gałka stała (z gałką R2 to warstwa przewijania, nie stuknięcie)."""

    def __init__(self):
        self.since, self.used = None, False

    def update(self, now, held, stick):
        if held and self.since is None:
            self.since, self.used = now, False
        if held:
            self.used = self.used or bool(stick)
            return False
        tap = self.since is not None and not self.used and now - self.since < TAP_MAX
        if DEBUG and self.since is not None:
            log(f"R2 puszczony po {now - self.since:.2f} s, gałka {'tak' if self.used else 'nie'} -> {'stuknięcie' if tap else 'nic'}")
        self.since = None
        return tap


def caps_bit(caps, bit):
    """Bit z pola capabilities w sysfs (słowa 64-bitowe szesnastkowo, od najstarszego)."""
    words = caps.split()
    i = bit // 64
    return i < len(words) and bool(int(words[-1 - i], 16) >> (bit % 64) & 1)


def ext_pad_paths():
    """Ścieżki evdev padów z BTN_TR2 i osią X (poza wbudowanym kontrolerem Decka)."""
    out = []
    for d in glob.glob("/sys/class/input/event*"):
        try:
            name = open(d + "/device/name").read().lower()
            if any(w in name for w in EXT_SKIP):
                continue
            key = open(d + "/device/capabilities/key").read()
            ab = open(d + "/device/capabilities/abs").read()
        except OSError:
            continue
        if caps_bit(key, BTN_TR2) and caps_bit(ab, ABS_X):
            out.append("/dev/input/" + os.path.basename(d))
    return out


class ExtPad:
    """Zewnętrzny pad (evdev): feed(data, now) zwraca True, gdy R2 został stuknięty bez użycia gałki ani D-pada."""

    def __init__(self, fd, centers=None):
        self.fd, self.tap, self.held = fd, Tap(), False
        self.centers = centers or {}            # oś → (środek, połowa zakresu) dla ABS_X/ABS_Y
        self.defl, self.dpad = {}, {}

    def feed(self, data, now):
        fired = False
        for off in range(0, len(data) - EVENT.size + 1, EVENT.size):
            _, _, t, c, v = EVENT.unpack_from(data, off)
            if t == EV_KEY and c == BTN_TR2:
                self.held = bool(v)
            elif t == EV_KEY and c in DPAD_KEYS:
                self.dpad[c] = bool(v)
            elif t == EV_ABS and c in (ABS_HAT0X, ABS_HAT0Y):
                self.dpad[c] = v != 0
            elif t == EV_ABS and c in (ABS_X, ABS_Y):
                mid, half = self.centers.get(c, (0, 32768))
                self.defl[c] = abs(v - mid) > 0.5 * half
            else:
                continue
            fired = self.tap.update(now, self.held, any(self.defl.values()) or any(self.dpad.values())) or fired
        return fired


def open_ext(path):
    """ExtPad dla ścieżki evdev (zakresy osi gałki z EVIOCGABS) albo None, gdy nie da się otworzyć."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    except OSError:
        return None
    centers = {}
    for axis in (ABS_X, ABS_Y):
        try:
            buf = fcntl.ioctl(fd, 0x80184540 + axis, bytes(24))          # EVIOCGABS: value, min, max, fuzz, flat, res
            _, lo, hi = struct.unpack("3i", buf[:12])
            centers[axis] = ((lo + hi) / 2, (hi - lo) / 2)
        except OSError:
            pass
    return ExtPad(fd, centers)


class Scroller:
    """Harmonogram ząbków: step(now, v) zwraca (kierunek, ile) — kierunek +1 = w górę, -1 = w dół."""

    def __init__(self):
        self.dir, self.due = 0, 0.0
        self.rate_max = RATE_MAX

    def step(self, now, v):
        d = (v > 0) - (v < 0)
        if not d:
            self.dir = 0
            return 0, 0
        if d != self.dir:                               # nowe wychylenie albo zmiana kierunku: ząbek od razu
            self.dir, self.due = d, now + 1 / rate(v, self.rate_max)
            return d, 1
        n = 0
        while now >= self.due and n < MAX_BURST:
            n += 1
            self.due += 1 / rate(v, self.rate_max)
        if now >= self.due:                             # zacięcie: nie nadrabiamy zaległości
            self.due = now + 1 / rate(v, self.rate_max)
        return d, n


def xdotool(*args):
    return subprocess.run(["xdotool", *args], capture_output=True, text=True, timeout=3,
                          env={**os.environ, "DISPLAY": APP_DISPLAY}).stdout


def app_rule(cls):
    """(czy wymaga R2, RATE_MAX) dla klasy okna albo None, gdy aplikacja nie jest nasza (Vivaldi z flatpaka: Vivaldi-flatpak)."""
    cls = cls.strip().lower()
    return next((rule for name, rule in APPS.items() if cls.startswith(name)), None)


def window_class():
    """Class of the focused window, in lower case."""
    return xdotool("getwindowfocus", "getwindowclassname").strip().lower()


def open_deck():
    for path in glob.glob("/sys/class/hidraw/hidraw*"):
        try:
            with open(path + "/device/uevent") as f:
                if DECK_HID not in f.read():
                    continue
            # trzy interfejsy USB; stan nadaje ostatni (…:1.2)
            if not os.path.realpath(path + "/device").rsplit("/", 2)[1].endswith(":1.2"):
                continue
            return os.open("/dev/" + os.path.basename(path), os.O_RDONLY | os.O_NONBLOCK)
        except (OSError, IndexError):
            continue
    return None


def send_tap():
    """Skok do agenta: Ctrl+Alt+L, ale tylko gdy na wierzchu jest Konsole. Returns the class of the window on top."""
    if not TAP_KEY:
        return ""
    cls = ""
    try:
        cls = window_class()
        if cls.startswith(TAP_APP):
            log(f"skok: okno {cls!r}")
            xdotool("key", TAP_KEY)
    except (OSError, subprocess.SubprocessError) as e:
        log("xdotool:", e)
    return cls


class Focus:
    """Which app is on top, asked only when an input needs the answer. "Not one of ours" is remembered longer, so a game in
    which R2 and the stick are in use all the time costs one xdotool per FOREIGN_EVERY, and no lines in the log."""

    def __init__(self):
        self.cls, self.at = None, float("-inf")

    def ours(self):
        return bool(self.cls) and (app_rule(self.cls) is not None or bool(TAP_KEY) and self.cls.startswith(TAP_APP))

    def foreign(self, now):
        """The last answer is still fresh and it is not an app of ours."""
        return self.cls is not None and not self.ours() and now - self.at < FOREIGN_EVERY

    def rule(self, now):
        """app_rule of the app on top."""
        if now - self.at >= (FOCUS_EVERY if self.ours() else FOREIGN_EVERY):
            try:
                self.cls = window_class()
            except (OSError, subprocess.SubprocessError):
                self.cls = ""
            self.at = time.monotonic()
        return app_rule(self.cls or "")

    def tap(self, now):
        """A tap of R2: the key goes out after a fresh look at the window, except in an app known not to be ours."""
        if not self.foreign(now):
            self.cls, self.at = send_tap(), time.monotonic()


def wheel_possible(v, r2):
    """May this tilt scroll in any app of ours? (By default only with R2: walking in a game asks about nothing.)"""
    return bool(v) and (r2 or any(not needs_r2 for needs_r2, _ in APPS.values()))


def serve():
    """The daemon's loop; an error in it closes the pads and goes to run_forever()."""
    fd, stick, v, sc = None, Stick(), 0.0, Scroller()
    r2, tap, focus = False, Tap(), Focus()
    heard = 0.0                                             # when the last report of the Deck came
    ext, ext_at = {}, float("-inf")                         # ścieżka evdev → ExtPad
    try:
        while True:
            now = time.monotonic()
            if now - ext_at >= EXT_SCAN:                    # pady podłączane w trakcie pracy
                ext_at = now
                for path in ext_pad_paths():
                    if path not in ext and (pad := open_ext(path)):
                        ext[path] = pad
                        log("pad zewnętrzny:", path)
            if fd is None:
                fd = open_deck()
                if fd is None:
                    time.sleep(RETRY)
                    continue
                log("pad: kontroler Decka")
                heard = time.monotonic()
            # the stick just past the dead zone (hits) needs the next reports as they come, too
            if not (v or r2 or stick.hits) or focus.foreign(now):
                time.sleep(REST)
            timeout = 0.02 if sc.dir else SILENT if v or r2 else RETRY   # w ruchu budzimy się też bez raportu, bo ząbki idą z zegara
            ready = select.select([fd] + [p.fd for p in ext.values()], [], [], timeout)[0]
            for path, pad in list(ext.items()):
                if pad.fd not in ready:
                    continue
                try:
                    data = os.read(pad.fd, EVENT.size * 64)
                except BlockingIOError:
                    continue
                except OSError:
                    log("pad zewnętrzny odłączony:", path)
                    os.close(pad.fd)
                    del ext[path]
                    continue
                if pad.feed(data, time.monotonic()):
                    focus.tap(time.monotonic())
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
                    fd, stick, v, sc, r2, tap = None, Stick(), 0.0, Scroller(), False, Tap()
                    continue
                for y, trigger in stick_states(b"".join(chunks)):
                    heard = time.monotonic()
                    v = stick.update(y)
                    r2 = r2_held(r2, trigger)
                    if tap.update(time.monotonic(), r2, v):
                        focus.tap(time.monotonic())
            now = time.monotonic()
            if (v or r2) and now - heard > SILENT:          # the pad went quiet without an error: nothing is held any more
                v, r2, tap = 0.0, False, Tap()
                stick.release()
            top = focus.rule(now) if wheel_possible(v, r2) else None
            if top:
                sc.rate_max = top[1]
            d, n = sc.step(now, v if top and (r2 or not top[0]) else 0.0)
            if n:
                try:
                    xdotool("click", "--repeat", str(n), "--delay", "0", "4" if d > 0 else "5")
                except (OSError, subprocess.SubprocessError) as e:
                    log("xdotool:", e)
                    time.sleep(RETRY)
    finally:
        for f in [fd] + [p.fd for p in ext.values()]:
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
