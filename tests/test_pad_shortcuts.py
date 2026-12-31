"""Key chords of the pad layouts against herdr and Konsole.

    python3 -B -m unittest discover -s tests -p 'test_pad_shortcuts.py' -v

1. Mapping: every key chord sent by a generated layout (konsole-deck/steam-input/controller_*_konsole.vdf) is bound in
   herdr/config-pad.toml, or is listed below as handled elsewhere (the program in the pane, an open popup, Konsole itself).
2. Wheels: a stick direction opens the wheel with the same direction selected.
3. Konsole: no chord is taken by a default Konsole shortcut (konsole-deck/kxmlgui/default-shortcuts.tsv, read from the
   sources of the version in KONSOLE_WERSJA). A collision is removed in the installed kxmlgui/*.rc (<ActionProperties>
   with an empty shortcut); the only exceptions are the shortcuts Konsole is meant to handle and the plugin shortcuts no
   configuration can switch off, which the README has to name.
4. Full screen: the launcher, the Steam shortcut and the installer start Konsole full screen and without bars.
"""
import glob
import os
import re
import sys
import tomllib
import unittest
import xml.dom.minidom

import test_konzoleto as tk   # the module, not its classes: importing classes would run their tests here a second time

ROOT = tk.ROOT
STEAM_INPUT = tk.STEAM_INPUT
KXMLGUI = os.path.join(ROOT, "konsole-deck", "kxmlgui")
CONFIG_PAD = os.path.join(ROOT, "herdr", "config-pad.toml")
KONSOLE_README = os.path.join(ROOT, "konsole-deck", "README.md")

MODIFIERS = {"LEFT_CONTROL": "ctrl", "LEFT_ALT": "alt", "LEFT_SHIFT": "shift"}

# Chords herdr does not bind, and who handles them instead. Every entry has to be sent by some layout (no stale entries)
# and must not be bound in config-pad.toml at the same time.
PANE = "the program in the pane (shell, agent)"
HANDLED_ELSEWHERE = {
    "return": PANE, "escape": PANE, "backspace": PANE, "space": PANE,
    "up_arrow": PANE, "down_arrow": PANE, "left_arrow": PANE, "right_arrow": PANE,
    "shift+tab": PANE, "shift+1": PANE, "shift+forward_slash": PANE,           # Claude Code modes, "!" and "?"
    "ctrl+u": PANE, "alt+backspace": PANE,                                     # delete the line, delete a word
    "ctrl+end": PANE, "ctrl+left_arrow": PANE, "ctrl+right_arrow": PANE,       # bottom of the conversation, word jumps
    "insert": "placeholder activator of a chord, does nothing on purpose",
    # L1/R1 switch tabs inside an open popup; herdr must not bind them, or the popup would never see the keys
    "ctrl+alt+f": "open herdr popups (menu, wheels, pickers)",
    "ctrl+alt+o": "open herdr popups (menu, wheels, pickers)",
    "ctrl+shift+v": "Konsole: paste",
    "ctrl+equals": "Konsole: larger font",
    "ctrl+dash": "Konsole: smaller font",
}

# Chords that are meant to trigger a Konsole action: chord → the action that has to keep its default shortcut
KONSOLE_WANTED = {"ctrl+shift+v": "edit_paste", "ctrl+equals": "enlarge-font", "ctrl+dash": "shrink-font"}

# Steam Input key names → the key names Qt uses in shortcuts (only where they differ after lowercasing)
STEAM_TO_QT = {"dash": "-", "equals": "=", "forward_slash": "/", "left_arrow": "left", "right_arrow": "right",
               "up_arrow": "up", "down_arrow": "down", "return": "return", "escape": "esc", "insert": "ins"}

RC_OF_CLIENT = {"konsole": "konsoleui.rc", "session": "sessionui.rc"}


def pad_chords():
    """{chord: {layout, …}} for every key chord in the generated layouts; a chord is "ctrl+alt+d", keys in Steam's names."""
    sys.path.insert(0, os.path.join(ROOT, "wspolne"))
    import vdf
    found = {}

    def walk(pairs, layout):
        for key, value in pairs:
            if not isinstance(value, list):
                continue
            if key != "bindings":
                walk(value, layout)
                continue
            keys = [b.split(",")[0].split() for k, b in value if k == "binding"]
            pressed = [words[1] for words in keys if words[0] == "key_press"]
            if pressed:
                chord = "+".join(MODIFIERS.get(name, name.lower()) for name in pressed)
                found.setdefault(chord, set()).add(layout)

    files = sorted(glob.glob(os.path.join(STEAM_INPUT, "controller_*_konsole.vdf")))
    for path in files:
        with open(path, encoding="utf-8") as f:
            walk(vdf.loads(f.read()), os.path.basename(path))
    return found, files


def herdr_bindings():
    """{key: command or built-in action name} from herdr/config-pad.toml."""
    with open(CONFIG_PAD, "rb") as f:
        keys = tomllib.load(f)["keys"]
    bound = {}
    for name, value in keys.items():
        if name == "command":
            for block in value:
                bound[block["key"]] = block.get("command", "")
        else:
            for key in value:
                bound[key] = name
    return bound


def normalize(shortcut):
    """A shortcut in Qt's or Steam's spelling → (frozenset of modifiers, key), comparable across both."""
    text = shortcut.strip().lower()
    if text.endswith("++"):                       # the key is "+" itself (Ctrl++)
        head, key = text[:-2], "+"
    else:
        head, _, key = text.rpartition("+")
    mods = frozenset(p for p in head.split("+") if p)
    return mods, STEAM_TO_QT.get(key, key)


def konsole_defaults():
    """[(client, action, [normalized shortcut, …])] and the Konsole version from konsole-deck/kxmlgui/default-shortcuts.tsv."""
    rows, version = [], ""
    with open(os.path.join(KXMLGUI, "default-shortcuts.tsv"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("#"):
                m = re.search(r"Konsole (\d+\.\d+\.\d+)", line)
                version = version or (m.group(1) if m else "")
                continue
            p = line.rstrip("\n").split("\t")
            if len(p) < 3:
                continue
            rows.append((p[0], p[1], [normalize(s) for s in p[2].split("; ")]))
    return rows, version


def switched_off(rc):
    """Names of the actions whose shortcut the installed rc file empties, and the parsed document."""
    doc = xml.dom.minidom.parse(os.path.join(KXMLGUI, rc))
    names = set()
    for props in doc.getElementsByTagName("ActionProperties"):
        if props.parentNode is not doc.documentElement:
            raise AssertionError("%s: <ActionProperties> has to be a direct child of <gui>" % rc)
        for action in props.getElementsByTagName("Action"):
            if action.hasAttribute("shortcut") and action.getAttribute("shortcut") == "":
                names.add(action.getAttribute("name"))
    return names, doc


class PadShortcuts(unittest.TestCase):
    def setUp(self):
        self.chords, self.files = pad_chords()
        self.bound = herdr_bindings()

    def test_layouts_found(self):
        self.assertEqual(len(self.files), 8, "expected the Deck layout and seven generic ones")
        self.assertGreater(len(self.chords), 60)

    def test_every_chord_is_bound_or_handled_elsewhere(self):
        for chord, layouts in sorted(self.chords.items()):
            with self.subTest(chord=chord):
                self.assertTrue(chord in self.bound or chord in HANDLED_ELSEWHERE,
                                "%s (sent by %s) has no binding in herdr/config-pad.toml and is not listed as handled elsewhere"
                                % (chord, ", ".join(sorted(layouts))))
        for chord in HANDLED_ELSEWHERE:
            with self.subTest(exception=chord):
                self.assertIn(chord, self.chords, "stale exception: no layout sends this chord")
                self.assertNotIn(chord, self.bound, "listed as handled elsewhere, but bound in config-pad.toml")

    def test_wheel_popup_reads_the_bumper_keys(self):
        # ctrl+alt+f / ctrl+alt+o reach a terminal as ESC + Ctrl+F / ESC + Ctrl+O
        with open(os.path.join(ROOT, "herdr", "bin", "herdr-kolo"), encoding="utf-8") as f:
            code = f.read()
        for seq in (r"\x1b\x06", r"\x1b\x0f"):
            self.assertIn(seq, code, "herdr-kolo does not read %s" % seq)

    def test_wheel_opens_in_the_direction_of_the_stick(self):
        letter = {"dpad_north": "n", "dpad_east": "e", "dpad_south": "s", "dpad_west": "w"}
        checked = 0
        for ident, keys in tk._wiazania_ukladu_decka():
            source, entry, kind = ident.split(".")[:3]
            if source not in ("joystick", "right_joystick") or entry not in letter or kind not in ("Start_Press", "Chord"):
                continue
            command = self.bound.get(keys.lower(), "")
            m = re.search(r"herdr-menu koło (\S+)", command)
            if not m:
                continue
            checked += 1
            self.assertEqual(m.group(1), letter[entry], "%s (%s) opens the wheel with: %s" % (keys, ident, command))
        self.assertEqual(checked, 16, "two wheels on plain tilts and two on chords, four directions each")

    def test_no_chord_is_taken_by_konsole(self):
        rows, version = konsole_defaults()
        with open(os.path.join(KXMLGUI, "KONSOLE_WERSJA"), encoding="utf-8") as f:
            self.assertEqual(version, f.readline().strip(), "default-shortcuts.tsv describes another Konsole version")
        self.assertGreater(len(rows), 60)
        off = {client: switched_off(rc)[0] for client, rc in RC_OF_CLIENT.items()}
        with open(KONSOLE_README, encoding="utf-8") as f:
            readme = f.read()
        sent = {normalize(chord): chord for chord in self.chords}
        colliding = {client: set() for client in RC_OF_CLIENT}
        for client, action, shortcuts in rows:
            for shortcut in shortcuts:
                chord = sent.get(shortcut)
                if chord is None:
                    continue
                with self.subTest(chord=chord, action=action):
                    if KONSOLE_WANTED.get(chord) == action:
                        self.assertNotIn(action, off.get(client, ()), "Konsole has to keep this shortcut")
                    elif client in RC_OF_CLIENT:
                        colliding[client].add(action)
                        self.assertIn(action, off[client], "%s is the Konsole shortcut of %s: switch it off in %s"
                                      % (chord, action, RC_OF_CLIENT[client]))
                    elif client == "plugin":       # cannot be switched off: the README has to warn about it
                        qt = "+".join(p.capitalize() for p in chord.split("+"))
                        self.assertIn(qt, readme, "konsole-deck/README.md does not mention the plugin shortcut %s" % qt)
                    else:
                        self.assertEqual(client, "global")   # registered only with --background-mode
                        with open(os.path.join(ROOT, "konsole-deck", "org.kde.konsole.desktop"), encoding="utf-8") as f:
                            self.assertNotIn("--background-mode", f.read())
        for chord, action in KONSOLE_WANTED.items():
            self.assertTrue(any(a == action and normalize(chord) in s for _, a, s in rows), "%s is not the default of %s" % (chord, action))
        # the rc files switch off exactly the colliding shortcuts, nothing else
        known = {client: {a for c, a, _ in rows if c == client} for client in RC_OF_CLIENT}
        for client in RC_OF_CLIENT:
            self.assertLessEqual(off[client], known[client], "%s switches off an action unknown to default-shortcuts.tsv" % RC_OF_CLIENT[client])
            self.assertEqual(off[client], colliding[client])

    def test_rc_files_keep_the_bars_hidden(self):
        for rc, bar in (("konsoleui.rc", "mainToolBar"), ("sessionui.rc", "sessionToolbar")):
            doc = switched_off(rc)[1]
            bars = [t for t in doc.getElementsByTagName("ToolBar") if t.getAttribute("name") == bar]
            self.assertEqual(len(bars), 1, rc)
            self.assertEqual(bars[0].getAttribute("hidden"), "true", rc)

    def test_konsole_starts_fullscreen_without_bars(self):
        options = "--fullscreen --hide-menubar --hide-tabbar --profile Deck"
        with open(os.path.join(ROOT, "konsole-deck", "org.kde.konsole.desktop"), encoding="utf-8") as f:
            self.assertIn("Exec=konsole " + options + "\n", f.read())
        with open(os.path.join(STEAM_INPUT, "skrot_konsole.py"), encoding="utf-8") as f:
            self.assertIn('OPCJE = "%s"' % options, f.read())
        with open(os.path.join(ROOT, "konsole-deck", "Deck.profile"), encoding="utf-8") as f:
            self.assertIn("ScrollBarPosition=2\n", f.read())       # 2 = hidden
        with open(os.path.join(ROOT, "konsole-deck", "install.sh"), encoding="utf-8") as f:
            installer = f.read()
        for setting in ("kr --group konsole-deck --key fullscreen true", "kr --group konsole-deck --key fullscreenrule 3",
                        "kr --group konsole-deck --key wmclass konsole",
                        "kw --group KonsoleWindow  --key ShowMenuBarByDefault false",
                        "kw --group TabBar         --key TabBarVisibility AlwaysHideTabBar",
                        "kw --group MainWindow     --key MenuBar Disabled", "kw --group MainWindow     --key StatusBar Disabled"):
            self.assertIn(setting, installer)


if __name__ == "__main__":
    unittest.main()
