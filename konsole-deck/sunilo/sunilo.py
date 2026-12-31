#!/usr/bin/env python3
"""sunilo — the day/night theme of Konsole: light during the day, dark at night (`install.sh theme auto`).

Day = the profile DeckLight (Tokyo Night Day), night = Deck (Tokyo Night). Open sessions get the profile over D-Bus
(org.kde.konsole.Session.setProfile), new windows take DefaultProfile from konsolerc. sunilo.timer runs this every 10
minutes; only what differs from the expected state is changed, because setProfile resets the settings of a session (for
example an enlarged font). Only our two profiles are swapped for one another: a session or a DefaultProfile with any other
profile is the user's choice and stays.

What day means is one line in ~/.config/konzoleto/sunilo (no file = hours=07:00-19:00):
    hours=07:00-19:00         fixed hours, local time
    location=52.23,21.01      sunrise to sunset at this latitude and longitude; calculated here, nothing is sent anywhere

herdr (theme.auto_switch) follows the background of the terminal, but Konsole does not announce a change of profile. So
sunilo writes the announcement (mode 2031: ESC[?997;1n dark, ESC[?997;2n light) to the sessions and tmux panes that run
ssh, herdr or kimi. tmux answers background queries (OSC 11) with what it saw when it started, so its window-style is set
to the background of the current scheme.

    sunilo.py            apply what differs
    sunilo.py --force    set our profile again even where it is right
    sunilo.py --show     print the setting and the current mode
    sunilo.py --check LINE   status 0 when LINE is a valid setting
"""
import datetime as dt
import math
import os
import re
import subprocess
import sys

ZENITH = 90.833                             # upper edge of the sun with refraction
PROFILES = {"day": "DeckLight", "night": "Deck"}
SCHEMES = {"day": "TokyoNightDay", "night": "TokyoNight"}
DEFAULT_SETTING = "hours=07:00-19:00"
ANNOUNCEMENT = {"day": "\x1b[?997;2n", "night": "\x1b[?997;1n"}
CLIENTS = {"ssh", "mosh-client", "herdr", "kimi", "kimi-code"}


def parse(line):
    """("hours", start, end) in minutes or ("location", lat, lon); ValueError for anything else."""
    line = line.strip()
    m = re.fullmatch(r"hours=(\d{1,2}):(\d\d)-(\d{1,2}):(\d\d)", line)
    if m:
        h1, m1, h2, m2 = map(int, m.groups())
        if h1 < 24 and h2 < 24 and m1 < 60 and m2 < 60 and (h1, m1) != (h2, m2):
            return "hours", h1 * 60 + m1, h2 * 60 + m2
    m = re.fullmatch(r"location=(-?\d{1,2}(?:\.\d+)?),(-?\d{1,3}(?:\.\d+)?)", line)
    if m:
        lat, lon = map(float, m.groups())
        if abs(lat) < 90 and abs(lon) <= 180:
            return "location", lat, lon
    raise ValueError("not a sunilo setting: %r" % line)


def read_setting():
    path = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "konzoleto", "sunilo")
    try:
        with open(path, encoding="utf-8") as f:
            line = f.readline().strip()
        parse(line)
        return line
    except FileNotFoundError:
        return DEFAULT_SETTING
    except (OSError, ValueError) as e:
        print("sunilo: %s; using %s" % (e, DEFAULT_SETTING), file=sys.stderr)
        return DEFAULT_SETTING


def sun_utc(day, rising, lat, lon):
    """Sunrise (rising=True) or sunset in UTC, by the algorithm of the Almanac for Computers. The time of day is right, the
    date may be off by one far from Greenwich (see is_day). None: the sun does not cross the horizon on that day."""
    rad, deg = math.radians, math.degrees
    lng_hour = lon / 15
    t = day.timetuple().tm_yday + ((6 if rising else 18) - lng_hour) / 24
    m = 0.9856 * t - 3.289                                          # mean anomaly
    lon_sun = (m + 1.916 * math.sin(rad(m)) + 0.020 * math.sin(rad(2 * m)) + 282.634) % 360
    ra = deg(math.atan(0.91764 * math.tan(rad(lon_sun)))) % 360     # right ascension, in the quadrant of the longitude
    ra = (ra + (math.floor(lon_sun / 90) - math.floor(ra / 90)) * 90) / 15
    cos_h = cos_hour_angle(lon_sun, lat)
    if abs(cos_h) > 1:
        return None
    h = (360 - deg(math.acos(cos_h)) if rising else deg(math.acos(cos_h))) / 15
    ut = (h + ra - 0.06571 * t - 6.622 - lng_hour) % 24
    return dt.datetime.combine(day, dt.time(), dt.timezone.utc) + dt.timedelta(hours=ut)


def cos_hour_angle(lon_sun, lat):
    rad = math.radians
    sin_dec = 0.39782 * math.sin(rad(lon_sun))
    cos_dec = math.cos(math.asin(sin_dec))
    return (math.cos(rad(ZENITH)) - sin_dec * math.sin(rad(lat))) / (cos_dec * math.cos(rad(lat)))


def is_day(now, lat, lon):
    today = now.astimezone(dt.timezone.utc).date()
    for offset in (-1, 0, 1):
        day = today + dt.timedelta(days=offset)
        rise, sunset = sun_utc(day, True, lat, lon), sun_utc(day, False, lat, lon)
        if rise is None or sunset is None:              # polar day or night: is it the summer half of the year here?
            return (4 <= today.month <= 9) == (lat > 0)
        if sunset < rise:
            sunset += dt.timedelta(days=1)
        if rise <= now < sunset:
            return True
    return False


def mode(setting, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    kind, a, b = parse(setting)
    if kind == "location":
        return "day" if is_day(now, a, b) else "night"
    local = now if now.tzinfo and now.utcoffset() else now.astimezone()
    minute = local.hour * 60 + local.minute
    return "day" if (a <= minute < b if a < b else minute >= a or minute < b) else "night"


def run(*args):
    env = dict(os.environ)                  # over ssh there is no address of the session bus
    env.setdefault("DBUS_SESSION_BUS_ADDRESS", "unix:path=/run/user/%d/bus" % os.getuid())
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=10, env=env).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def qdbus(*args):
    return run("qdbus6", *args)


def default_profile():
    out = run("kreadconfig6", "--file", "konsolerc", "--group", "Desktop Entry", "--key", "DefaultProfile").strip()
    return out[:-len(".profile")] if out.endswith(".profile") else out


def scheme_background(when):
    """Background of the scheme as #rrggbb (section [Background] of the .colorscheme file), None when unreadable."""
    path = os.path.expanduser("~/.local/share/konsole/%s.colorscheme" % SCHEMES[when])
    try:
        section = None
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("["):
                    section = line
                elif section == "[Background]" and line.startswith("Color="):
                    return "#%02x%02x%02x" % tuple(int(x) for x in line[len("Color="):].split(","))
    except (OSError, ValueError, TypeError):
        pass
    return None


def set_tmux_background(when):
    """True when the window-style of a running tmux had to be changed."""
    background = scheme_background(when)
    current = run("tmux", "show", "-gv", "window-style").strip()
    if not background or not current or current == "bg=" + background:
        return False
    run("tmux", "set", "-g", "window-style", "bg=" + background)
    return True


def announce(svc, path, when):
    """Only to a session with a client in the foreground, never to a shell prompt."""
    pid = qdbus(svc, path, "org.kde.konsole.Session.foregroundProcessId").strip()
    if not pid.isdigit() or pid == qdbus(svc, path, "org.kde.konsole.Session.processId").strip():
        return False
    try:
        with open("/proc/%s/comm" % pid) as f:
            name = f.read().strip()
    except OSError:
        return False
    if name not in CLIENTS:
        return False
    qdbus(svc, path, "org.kde.konsole.Session.sendText", ANNOUNCEMENT[when])
    return True


def announce_tmux(when):
    """Konsole runs tmux (menuo-deck) and herdr sits in its pane, so the bytes go straight to those panes too."""
    codes = ["%02x" % b for b in ANNOUNCEMENT[when].encode()]
    sent = 0
    for line in run("tmux", "list-panes", "-a", "-F", "#{pane_id} #{pane_current_command}").splitlines():
        pane, _, command = line.partition(" ")
        if command in CLIENTS:
            run("tmux", "send-keys", "-t", pane, "-H", *codes)
            sent += 1
    return sent


def apply(when, force=False):
    """Swaps our day and night profile where it is the wrong one; returns the number of sessions switched."""
    profile = PROFILES[when]
    ours = set(PROFILES.values())
    default = default_profile()
    if default in ours and (force or default != profile):
        run("kwriteconfig6", "--file", "konsolerc", "--group", "Desktop Entry", "--key", "DefaultProfile", profile + ".profile")
    switched = 0
    for svc in qdbus().split():
        if not svc.startswith("org.kde.konsole-"):
            continue
        for path in qdbus(svc).split():
            if not path.startswith("/Sessions/"):
                continue
            current = qdbus(svc, path, "org.kde.konsole.Session.profile").strip()
            if current not in ours or (current == profile and not force):
                continue
            qdbus(svc, path, "org.kde.konsole.Session.setProfile", profile)
            announce(svc, path, when)
            switched += 1
    if switched:
        announce_tmux(when)
    return switched


def main(argv):
    if argv[:1] == ["--check"]:
        try:
            parse(argv[1] if len(argv) > 1 else "")
            return 0
        except ValueError:
            return 1
    setting = read_setting()
    when = mode(setting)
    if "--show" in argv:
        print("%s → %s" % (setting, when))
        return 0
    background = set_tmux_background(when)      # before the announcement: the client then asks for the background again
    switched = apply(when, "--force" in argv)
    if switched or background:
        print("sunilo: %s, profile %s, sessions switched: %d" % (when, PROFILES[when], switched))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
