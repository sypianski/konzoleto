"""The Steam shortcut changes its name from "Konsole" to "konzoleto" (after 0.3.3), on a pretend Deck.

    python3 -B -m unittest discover -s tests -p 'test_shortcut_rename.py' -v

Covered: a fresh installation gets the new name; our old shortcut is renamed in place at the Steam restart (the real
apply-on-deck.sh runs against a pretend Steam that is not running) and keeps its number, artwork and pad layout; a
shortcut somebody added by hand is left alone unless the user asks; repeated runs change nothing; several accounts;
uninstalling. Nothing here can show what Steam itself does with the files: that needs a Deck.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

import test_konzoleto as tk   # the module, not its classes: importing classes would run their tests here a second time

sys.path.insert(0, os.path.join(tk.ROOT, "wspolne"))
sys.path.insert(0, tk.STEAM_INPUT)
import skrot_herdr  # noqa: E402
import vdf  # noqa: E402

EXE = '"/usr/bin/konsole"'
OPTIONS = "--fullscreen --hide-menubar --hide-tabbar --profile Deck"
OLD_ID = vdf.shortcut_appid(EXE, "Konsole")[0]        # what 0.3.3 gave the shortcut it created
NEW_ID = vdf.shortcut_appid(EXE, "konzoleto")[0]      # what a shortcut created now gets
HAND_MADE_ID = 3310000001                             # Steam's own number for a shortcut added in its interface
OLD = b"\x01AppName\x00Konsole\x00"
NEW = b"\x01AppName\x00konzoleto\x00"


def signed(appid):
    return appid - 2 ** 32


class ShortcutRename(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = tk.Deck(self._tmp.name)
        # Steam is not running (apply-on-deck.sh then writes straight away and "brings the session back" at the end)
        self.d.atrapa("pgrep", 'case "$*" in *steam*) [ -f "$ATRAPY/steam-dziala" ] && echo 4242 ;; *) exit 1 ;; esac')
        self.d.atrapa("steamos-session-select", 'echo "steamos-session-select $*" >> "$ATRAPY_LOG"')
        self.d.domyslne["PYTHONDONTWRITEBYTECODE"] = "1"       # apply-on-deck.sh runs python without -B
        self.art = os.path.join(self._tmp.name, "art")
        os.makedirs(self.art)
        for name in ("grid_p.png", "grid.png", "hero.png", "logo.png", "icon.png"):
            with open(os.path.join(self.art, name), "wb") as f:
                f.write(b"image " + name.encode())
        self.d.domyslne["KONZOLETO_ART_DIR"] = self.art
        self.steam = os.path.join(self.d.home, ".local", "share", "Steam")
        self.shortcuts = tk._fake_steam(self.d.home)           # account 1001 with two shortcuts of other programs
        self.intent = os.path.join(self.d.stan, "skrot-konsole")
        self.take_over = os.path.join(self.d.stan, "shortcut-take-over")
        self.apply_log = os.path.join(self._tmp.name, "apply.log")

    def tearDown(self):
        self._tmp.cleanup()

    # --- the pretend Deck -------------------------------------------------------------------------------------------

    def shortcuts_of(self, account):
        return os.path.join(self.steam, "userdata", account, "config", "shortcuts.vdf")

    def cfg(self, account="1001"):
        return os.path.join(self.steam, "steamapps", "common", "Steam Controller Configs", account, "config")

    def grid(self, account="1001"):
        return os.path.join(self.steam, "userdata", account, "config", "grid")

    def read(self, path, mode="rb"):
        with open(path, mode) as f:
            return f.read()

    def write(self, path, content):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb" if isinstance(content, bytes) else "w") as f:
            f.write(content)

    def add_shortcut(self, name, appid, options=OPTIONS, exe=EXE, account="1001"):
        path = self.shortcuts_of(account)
        root = vdf.bloads(self.read(path)) if os.path.exists(path) else [[0x00, "shortcuts", []]]
        items = root[0][2]
        index = 1 + max([int(k) for _t, k, _v in items], default=-1)
        icon = os.path.join(self.grid(account), "%d_icon.png" % appid)
        items.append(skrot_herdr.entry(index, signed(appid), icon, name, exe, '"/usr/bin/"', options))
        self.write(path, vdf.bdumps(root))

    def old_layout(self, appid=OLD_ID, account="1001"):
        """What 0.3.3 left in Steam Input for the shortcut "Konsole", next to an entry of another game."""
        cfg = self.cfg(account)
        self.write(os.path.join(cfg, "konsole", "controller_neptune.vdf"), '"controller_mappings"\n{\n}\n')
        self.write(os.path.join(cfg, "konsole", "controller_ps5.vdf"), '"controller_mappings"\n{\n}\n')
        self.write(os.path.join(cfg, "configset_controller_neptune.vdf"),
                   '"controller_config"\n{\n\t"cudza gra"\n\t{\n\t\t"template"\t\t"x.vdf"\n\t}\n'
                   '\t"konsole"\n\t{\n\t\t"autosave"\t\t"1"\n\t}\n}\n')
        self.write(os.path.join(cfg, "configset_controller_ps5.vdf"),
                   '"controller_config"\n{\n\t"cudza gra"\n\t{\n\t\t"template"\t\t"x.vdf"\n\t}\n'
                   '\t"konsole"\n\t{\n\t\t"template"\t\t"controller_ps5_konsole.vdf"\n\t}\n'
                   '\t"%d"\n\t{\n\t\t"template"\t\t"controller_ps5_konsole.vdf"\n\t}\n}\n' % appid)

    def keys(self, name, account="1001"):
        path = os.path.join(self.cfg(account), name)
        if not os.path.exists(path):
            return []
        return [k for k, _v in vdf.get(vdf.loads(self.read(path, "r")), "controller_config")]

    def names(self, account="1001"):
        root = vdf.bloads(self.read(self.shortcuts_of(account)))
        return [next(v for _t, k, v in entry if k == "AppName") for _t, _k, entry in root[0][2]]

    def appid_of(self, name, account="1001"):
        root = vdf.bloads(self.read(self.shortcuts_of(account)))
        for _t, _k, entry in root[0][2]:
            fields = {k: v for _t2, k, v in entry}
            if fields["AppName"] == name:
                return fields["appid"] & 0xFFFFFFFF
        return None

    # --- the commands -----------------------------------------------------------------------------------------------

    def shortcut(self, *args, check=True):
        return self.d.run([sys.executable, "-B", os.path.join(tk.STEAM_INPUT, "skrot_konsole.py"), *args], check=check)

    def state(self):
        return self.shortcut("stan").stdout.strip()

    def artwork(self, *args):
        return self.d.run([sys.executable, "-B", os.path.join(tk.STEAM_INPUT, "shortcut_art.py"), *args]).stdout

    def installer(self, **extra):
        extra.setdefault("SHELL", "/usr/bin/fish")
        extra.setdefault("KONZOLETO_BEZ_UKLADU", "1")
        r = subprocess.run(["bash", os.path.join(tk.KONSOLE_DECK, "install.sh")], env=self.d.env(**extra),
                           capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def apply(self):
        """The Steam restart: the real apply-on-deck.sh, with Steam already gone."""
        self.d.run(["bash", os.path.join(tk.STEAM_INPUT, "apply-on-deck.sh")], timeout=120,
                   KONZOLETO_APPLY_LOG=self.apply_log, KONZOLETO_STEAM_POWROT="1")
        log = self.read(self.apply_log, "r")
        os.remove(self.apply_log)
        return log

    # --- a fresh installation -----------------------------------------------------------------------------------------

    def test_fresh_installation_gets_the_new_name(self):
        out = self.installer(KONZOLETO_SKROT="1")
        self.assertIn("Skrót „konzoleto” w Steamie powstanie", out)
        self.assertTrue(os.path.exists(self.intent))
        log = self.apply()
        self.assertIn("dodano skrót konzoleto", log)
        self.assertEqual(self.names().count("konzoleto"), 1)
        self.assertNotIn("Konsole", self.names())
        self.assertEqual(self.appid_of("konzoleto"), NEW_ID)
        self.assertEqual(self.state(), "gotowy")
        self.assertFalse(os.path.exists(self.intent), "the intent goes away once the shortcut has the layout")
        self.assertIn("konzoleto", self.keys("configset_controller_neptune.vdf"))
        self.assertNotIn("konsole", self.keys("configset_controller_neptune.vdf"))
        self.assertFalse(os.path.exists(os.path.join(self.cfg(), "konsole")))
        self.assertTrue(os.path.isfile(os.path.join(self.cfg(), "konzoleto", "controller_neptune.vdf")))
        self.assertTrue(os.path.isfile(os.path.join(self.grid(), "%dp.png" % NEW_ID)), "artwork under the planned number")
        self.assertIn("jest w Steamie z przypisanym układem", self.installer())

    # --- our shortcut from 0.3.3 ----------------------------------------------------------------------------------------

    def old_installation(self):
        """0.3.3 on the Deck: our "Konsole" shortcut with the layout, our artwork and one image from another source."""
        self.add_shortcut("Konsole", OLD_ID)
        self.old_layout()
        self.write(os.path.join(self.grid(), "%d_logo.png" % OLD_ID), b"a logo set by hand in Steam")
        self.assertEqual(self.state(), "rename-pending")
        self.assertIn("wgrano 4", self.artwork("install"))                     # named after the shortcut as it is today

    def test_our_konzoleto_shortcut_gets_the_new_spelling(self):
        """The name of 0.4–0.7 ("konsoleto") is a former name too: renamed in place, the number stays."""
        self.add_shortcut("konsoleto", OLD_ID)
        self.assertEqual(self.state(), "rename-pending")
        self.shortcut("rename")
        self.assertEqual(self.names().count("konzoleto"), 1)
        self.assertNotIn("konsoleto", self.names())
        self.assertEqual(self.appid_of("konzoleto"), OLD_ID)

    def test_our_shortcut_is_renamed_in_place(self):
        self.old_installation()
        before = self.read(self.shortcuts)
        images = {n: self.read(os.path.join(self.grid(), n)) for n in sorted(os.listdir(self.grid()))}
        # the update: the installer changes nothing in Steam, says what will happen and leaves the task for the restart
        out = self.installer()
        self.assertIn("zmieni nazwę na „konzoleto” przy najbliższym restarcie Steama", out)
        self.assertIn("bez zmian (4)", out, "the artwork is found under the number of the shortcut that is there")
        self.assertTrue(os.path.exists(self.intent))
        self.assertEqual(self.read(self.shortcuts), before)
        self.assertNotIn("steam -shutdown", self.d.wywolania())
        # the restart
        log = self.apply()
        self.assertIn("skrót Konsole ma teraz nazwę konzoleto (appid %d bez zmian)" % OLD_ID, log)
        after = self.read(self.shortcuts)
        self.assertEqual(after, before.replace(OLD, NEW), "only the name changes; other shortcuts byte for byte")
        self.assertEqual(after.count(NEW), 1)
        self.assertEqual(self.appid_of("konzoleto"), OLD_ID, "the number stays, so the artwork and Steam's data stay")
        self.assertEqual(self.read(self.shortcuts + ".konzoleto-bak"), before, "a backup from before the change")
        # the pad layout follows the name; nothing of ours is left under the old one, other entries stay
        for name in ("configset_controller_neptune.vdf", "configset_controller_ps5.vdf"):
            keys = self.keys(name)
            self.assertIn("konzoleto", keys, name)
            self.assertNotIn("konsole", keys, name)
            self.assertIn("cudza gra", keys, name)
        self.assertIn(str(OLD_ID), self.keys("configset_controller_ps5.vdf"), "the number keeps the layout of the pads")
        self.assertFalse(os.path.exists(os.path.join(self.cfg(), "konsole")), "layout files of the old name are gone")
        self.assertTrue(os.path.isfile(os.path.join(self.cfg(), "konzoleto", "controller_neptune.vdf")))
        self.assertIn("układ zdjęty spod starej nazwy", log)
        # the artwork did not move: ours is still ours, the image from another source is still there
        self.assertEqual({n: self.read(os.path.join(self.grid(), n)) for n in sorted(os.listdir(self.grid()))}, images)
        status = self.artwork("status")
        self.assertIn("%dp.png: nasza" % OLD_ID, status)
        self.assertIn("%d_logo.png: z innego źródła" % OLD_ID, status)
        # done: ready, no intent left
        self.assertEqual(self.state(), "gotowy")
        self.assertFalse(os.path.exists(self.intent))
        self.assertIn("skrót konzoleto: gotowy", log)

    def test_second_restart_and_second_update_change_nothing(self):
        self.old_installation()
        self.installer()
        self.apply()
        shortcuts = self.read(self.shortcuts)
        neptune = self.read(os.path.join(self.cfg(), "configset_controller_neptune.vdf"))
        images = sorted(os.listdir(self.grid()))
        log = self.apply()
        self.assertNotIn("ma teraz nazwę", log)
        self.assertNotIn("zdjęty spod starej nazwy", log)
        self.assertEqual(self.read(self.shortcuts), shortcuts)
        self.assertEqual(self.read(os.path.join(self.cfg(), "configset_controller_neptune.vdf")), neptune)
        out = self.installer()
        self.assertIn("jest w Steamie z przypisanym układem", out)
        self.assertIn("bez zmian (4)", out)
        self.assertFalse(os.path.exists(self.intent))
        self.assertEqual(sorted(os.listdir(self.grid())), images)
        self.assertEqual(self.read(self.shortcuts), shortcuts)

    def test_rename_does_not_need_the_intent(self):
        """A Deck that gets the new files another way (the layout changed, so Steam restarts anyway): our shortcut is
        renamed even though nobody saved an intent."""
        self.old_installation()
        self.assertFalse(os.path.exists(self.intent))
        self.apply()
        self.assertEqual(self.state(), "gotowy")
        self.assertNotIn("Konsole", self.names())

    def test_rename_waits_for_a_closed_steam(self):
        self.old_installation()
        before = self.read(self.shortcuts)
        open(os.path.join(self.d.atrapy, "steam-dziala"), "w").close()
        r = self.shortcut("rename", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Steam działa", r.stderr)
        self.assertEqual(self.read(self.shortcuts), before)

    def test_uninstalling_removes_the_renamed_shortcut_and_one_not_yet_renamed(self):
        clean = self.read(self.shortcuts)
        self.old_installation()
        self.shortcut("usun")                                                  # 0.3.3 removed before any restart
        self.assertEqual(self.read(self.shortcuts), clean)
        self.add_shortcut("Konsole", OLD_ID)
        self.apply()
        self.assertIn("konzoleto", self.names())
        self.shortcut("usun")
        self.assertEqual(self.read(self.shortcuts), clean, "our shortcut is gone, the others byte for byte")
        self.assertIn("usunięto 4", self.artwork("remove"))
        self.assertEqual(os.listdir(self.grid()), ["%d_logo.png" % OLD_ID], "the image from another source stays")

    # --- a shortcut somebody added by hand --------------------------------------------------------------------------------

    def hand_made(self):
        self.add_shortcut("Konsole", HAND_MADE_ID, options="--profile Deck")
        self.old_layout(HAND_MADE_ID)

    def test_hand_made_shortcut_keeps_its_name_and_its_layout(self):
        self.hand_made()
        before = self.read(self.shortcuts)
        self.assertEqual(self.state(), "legacy-name")
        out = self.installer(KONZOLETO_SKROT="1")
        self.assertIn("dodany poza konzoleto: zostaje pod swoją nazwą", out)
        self.assertIn("uklad.sh shortcut-take-over", out)
        self.assertFalse(os.path.exists(self.intent), "nothing to do at the restart")
        log = self.apply()
        self.assertIn("dodany poza konzoleto — zostaje pod swoją nazwą", log)
        self.assertEqual(self.read(self.shortcuts), before, "not ours: not a byte changes")
        self.assertFalse(os.path.exists(self.shortcuts + ".konzoleto-bak"))
        keys = self.keys("configset_controller_neptune.vdf")
        self.assertIn("konsole", keys, "the layout stays assigned under the name the shortcut has")
        self.assertTrue(os.path.isfile(os.path.join(self.cfg(), "konsole", "controller_neptune.vdf")))
        self.assertIn(str(HAND_MADE_ID), self.keys("configset_controller_ps5.vdf"))
        self.assertEqual(self.state(), "legacy-name")
        # no second shortcut next to it, even with an intent
        os.makedirs(self.d.stan, exist_ok=True)
        open(self.intent, "w").close()
        log = self.apply()
        self.assertIn("drugiego nie dodaję", log)
        self.assertEqual(self.read(self.shortcuts), before)
        self.assertFalse(os.path.exists(self.intent), "a hand-made shortcut with the layout counts as ready")
        self.shortcut("usun")
        self.assertEqual(self.read(self.shortcuts), before, "uninstalling does not remove somebody else's shortcut")

    def test_take_over_renames_the_hand_made_shortcut(self):
        self.hand_made()
        before = self.read(self.shortcuts)
        repo = os.path.join(self._tmp.name, "repo")
        uklad = tk._kopia_repo(repo)
        out = self.d.run(["bash", uklad, "shortcut-take-over"], KONZOLETO_STEAM_ZGODA="restart").stdout
        self.assertIn("dostanie nazwę „konzoleto” przy najbliższym restarcie Steama", out)
        self.assertTrue(os.path.exists(self.take_over))
        self.assertTrue(os.path.exists(self.intent), "the intent makes the service restart Steam")
        self.assertTrue(os.path.exists(os.path.join(self.d.stan, "czeka")))
        self.assertIn("restart --no-block konzoleto-uklad.service", self.d.wywolania())
        self.assertEqual(self.read(self.shortcuts), before, "nothing is written while Steam may be running")
        log = self.apply()
        self.assertIn("skrót Konsole ma teraz nazwę konzoleto (appid %d bez zmian)" % HAND_MADE_ID, log)
        self.assertEqual(self.read(self.shortcuts), before.replace(OLD, NEW), "the program and the options stay as they were")
        self.assertFalse(os.path.exists(self.take_over))
        self.assertFalse(os.path.exists(self.intent))
        self.assertEqual(self.state(), "gotowy")
        self.assertNotIn("konsole", self.keys("configset_controller_neptune.vdf"))
        self.assertIn(str(HAND_MADE_ID), self.keys("configset_controller_ps5.vdf"))
        renamed = self.read(self.shortcuts)
        self.shortcut("usun")
        self.assertEqual(self.read(self.shortcuts), renamed, "renamed, but still not ours to remove")

    def test_shortcut_renamed_by_hand_in_steam_gets_the_layout(self):
        """The user renames the hand-made shortcut in its Properties: the next installation notices a shortcut without
        the layout and the restart moves the layout to the new name."""
        self.hand_made()
        self.write(self.shortcuts, self.read(self.shortcuts).replace(OLD, NEW))
        self.assertEqual(self.state(), "bez-ukladu")
        self.installer()
        self.assertTrue(os.path.exists(self.intent), "no question: the shortcut exists, only the layout is missing")
        self.apply()
        self.assertEqual(self.state(), "gotowy")
        self.assertNotIn("konsole", self.keys("configset_controller_neptune.vdf"))
        self.assertFalse(os.path.exists(os.path.join(self.cfg(), "konsole")))

    def test_ours_next_to_a_hand_made_one(self):
        self.hand_made()
        self.add_shortcut("Konsole", OLD_ID)
        self.assertEqual(self.state(), "rename-pending")
        self.apply()
        self.assertEqual(sorted(n for n in self.names() if n in ("Konsole", "konzoleto")), ["Konsole", "konzoleto"])
        self.assertEqual(self.appid_of("konzoleto"), OLD_ID)
        self.assertEqual(self.appid_of("Konsole"), HAND_MADE_ID)
        keys = self.keys("configset_controller_neptune.vdf")
        self.assertIn("konzoleto", keys)
        self.assertIn("konsole", keys, "the hand-made shortcut still has the layout under its name")
        self.assertEqual(self.state(), "gotowy")

    def test_old_shortcut_next_to_a_new_one_is_a_leftover(self):
        """Both of ours on one account (the new one already exists): the old one goes, with its layout entries and with
        our artwork under its number; an image from another source under that number stays."""
        self.old_installation()                                                # artwork under the old number
        self.add_shortcut("konzoleto", NEW_ID)
        log = self.apply()
        self.assertIn("usunięto dawny skrót Konsole (appid %d)" % OLD_ID, log)
        self.assertEqual([n for n in self.names() if n in ("Konsole", "konzoleto")], ["konzoleto"])
        ps5 = self.keys("configset_controller_ps5.vdf")
        self.assertNotIn(str(OLD_ID), ps5)
        self.assertIn(str(NEW_ID), ps5)
        self.assertNotIn("konsole", ps5)
        self.assertIn("wgrano 5", self.artwork("install"))
        self.assertEqual(sorted(n for n in os.listdir(self.grid()) if n.startswith(str(OLD_ID))), ["%d_logo.png" % OLD_ID])
        self.assertEqual(len([n for n in os.listdir(self.grid()) if n.startswith(str(NEW_ID))]), 5)

    # --- a hand-made shortcut with a pad layout of the user's own ---------------------------------------------------------

    OWN = '"controller_mappings"\n{\n\t"title"\t\t"My terminal"\n}\n'

    def own_layout(self):
        self.add_shortcut("Konsole", HAND_MADE_ID, options="")
        cfg = self.cfg()
        self.write(os.path.join(cfg, "konsole", "controller_neptune.vdf"), self.OWN)
        self.write(os.path.join(cfg, "configset_controller_neptune.vdf"),
                   '"controller_config"\n{\n\t"cudza gra"\n\t{\n\t\t"template"\t\t"x.vdf"\n\t}\n'
                   '\t"konsole"\n\t{\n\t\t"workshop"\t\t"12345"\n\t}\n}\n')
        self.write(os.path.join(cfg, "configset_controller_ps5.vdf"),
                   '"controller_config"\n{\n\t"%d"\n\t{\n\t\t"workshop"\t\t"777"\n\t}\n}\n' % HAND_MADE_ID)

    def entry(self, name, key):
        return dict(vdf.get(vdf.loads(self.read(os.path.join(self.cfg(), name), "r")), "controller_config")).get(key)

    def remove_layout(self):
        self.d.run([sys.executable, "-B", os.path.join(tk.STEAM_INPUT, "apply_neptune.py"), "usun"])

    def test_own_layout_is_left_alone_and_konzoleto_gets_a_shortcut_of_its_own(self):
        self.own_layout()
        before = {n: self.read(os.path.join(self.cfg(), n)) for n in
                  ("konsole/controller_neptune.vdf", "configset_controller_neptune.vdf", "configset_controller_ps5.vdf")}
        self.assertEqual(self.state(), "foreign-layout")
        out = self.installer(KONZOLETO_SKROT="1")
        self.assertIn("z Twoim własnym układem pada", out)
        self.assertIn("uklad.sh shortcut-take-over", out)
        log = self.apply()
        self.assertIn("skrót Konsole ma własny układ, nie od konzoleto — zostaje bez zmian", log)
        self.assertEqual(self.state(), "gotowy")
        self.assertEqual(sorted(n for n in self.names() if n in ("Konsole", "konzoleto")), ["Konsole", "konzoleto"])
        self.apply()
        self.remove_layout()
        self.shortcut("usun")
        self.assertIn("Konsole", self.names())
        self.assertNotIn("konzoleto", self.names())
        self.assertEqual(self.read(os.path.join(self.cfg(), "konsole/controller_neptune.vdf")), before["konsole/controller_neptune.vdf"])
        self.assertEqual(self.entry("configset_controller_neptune.vdf", "konsole"), [["workshop", "12345"]])
        self.assertEqual(self.entry("configset_controller_ps5.vdf", str(HAND_MADE_ID)), [["workshop", "777"]])

    def test_without_consent_to_a_shortcut_nothing_of_the_users_changes(self):
        self.own_layout()
        before = self.read(self.shortcuts)
        self.installer()
        self.apply()
        self.assertEqual(self.read(self.shortcuts), before)
        self.assertEqual(self.read(os.path.join(self.cfg(), "konsole/controller_neptune.vdf"), "r"), self.OWN)
        self.assertEqual(self.state(), "foreign-layout")

    def test_take_over_keeps_a_copy_and_uninstalling_brings_it_back(self):
        self.own_layout()
        repo = os.path.join(self._tmp.name, "repo")
        self.d.run(["bash", tk._kopia_repo(repo), "shortcut-take-over"], KONZOLETO_STEAM_ZGODA="restart")
        self.apply()
        self.assertEqual(self.state(), "gotowy")
        self.assertNotIn("Konsole", self.names())
        self.assertEqual(self.entry("configset_controller_ps5.vdf", str(HAND_MADE_ID)), [["template", "controller_ps5_konsole.vdf"]])
        self.apply()                                                            # later updates do not touch the copy
        self.remove_layout()
        self.assertEqual(self.read(os.path.join(self.cfg(), "konzoleto", "controller_neptune.vdf"), "r"), self.OWN)
        self.assertEqual(self.entry("configset_controller_neptune.vdf", "konzoleto"), [["workshop", "12345"]])
        self.assertEqual(self.entry("configset_controller_ps5.vdf", str(HAND_MADE_ID)), [["workshop", "777"]])

    def test_broken_steam_files_do_not_stop_the_layout(self):
        self.write(os.path.join(self.cfg(), "configset_controller_xbox360.vdf"), "")
        self.write(os.path.join(self.steam, "controller_base", "basicui_neptune.vdf"), "game_action Keyboard START, Submit Text")
        r = self.d.run([sys.executable, "-B", os.path.join(tk.STEAM_INPUT, "apply_neptune.py")], check=False, KONZOLETO_STEAM_ZGODA="latki")
        self.assertEqual(r.returncode, 1)
        self.assertIn("nie udało się: basicui_neptune.vdf", r.stderr)
        self.assertIn("konzoleto", self.keys("configset_controller_neptune.vdf"))
        self.assertIn("konzoleto", self.keys("configset_controller_xbox360.vdf"))

    # --- several accounts -------------------------------------------------------------------------------------------------

    def test_several_accounts(self):
        """1001: our old shortcut; 1002: a hand-made one; 1003: none yet (no shortcuts.vdf at all)."""
        self.old_installation()
        for account in ("1002", "1003"):
            os.makedirs(os.path.join(self.steam, "userdata", account, "config"))
            os.makedirs(self.cfg(account))
        self.add_shortcut("Konsole", HAND_MADE_ID, options="", account="1002")
        self.old_layout(HAND_MADE_ID, account="1002")
        hand_made = self.read(self.shortcuts_of("1002"))
        self.assertEqual(self.state(), "brak")                                 # the worst of the three
        self.installer(KONZOLETO_SKROT="1")                                    # consent: the account without one gets it
        log = self.apply()
        self.assertEqual(self.appid_of("konzoleto", "1001"), OLD_ID)
        self.assertEqual(self.read(self.shortcuts_of("1002")), hand_made)
        self.assertEqual(self.appid_of("konzoleto", "1003"), NEW_ID)
        self.assertEqual(self.names("1003"), ["konzoleto"])
        self.assertNotIn("konsole", self.keys("configset_controller_neptune.vdf", "1001"))
        self.assertIn("konsole", self.keys("configset_controller_neptune.vdf", "1002"))
        self.assertIn("konzoleto", self.keys("configset_controller_neptune.vdf", "1003"))
        self.assertEqual(self.state(), "legacy-name", "ready everywhere; one account keeps the old name")
        self.assertFalse(os.path.exists(self.intent))
        self.assertIn("skrót konzoleto: legacy-name", log)
        # without consent nothing is added, but ours is still renamed
        shutil.rmtree(os.path.join(self.steam, "userdata", "1003"))
        os.makedirs(os.path.join(self.steam, "userdata", "1003", "config"))
        self.write(self.shortcuts, self.read(self.shortcuts).replace(NEW, OLD))
        self.apply()
        self.assertIn("konzoleto", self.names("1001"))
        self.assertFalse(os.path.exists(self.shortcuts_of("1003")))

    # --- words and the store entry ------------------------------------------------------------------------------------------

    def test_english_messages(self):
        self.old_installation()
        out = self.installer(KONZOLETO_LANG="en")
        self.assertIn('will be renamed to "konzoleto" at the next Steam restart', out)
        self.apply()
        self.assertIn('The "konzoleto" shortcut is in Steam', self.installer(KONZOLETO_LANG="en"))
        shutil.rmtree(os.path.join(self.steam, "userdata", "1001"))
        os.makedirs(os.path.join(self.steam, "userdata", "1001", "config"))
        self.hand_made()
        self.assertIn("was not added by konzoleto: it keeps its name", self.installer(KONZOLETO_LANG="en"))

    def test_store_entry_has_the_new_name_and_starts_either_shortcut(self):
        with open(os.path.join(tk.ROOT, "butiko", "apps.d", "konsole-deck.toml"), "rb") as f:
            (entry,) = tomllib.load(f)["app"]
        self.assertEqual(entry["id"], "konsole-deck", "the id stays: the store keeps its state under it")
        self.assertEqual(entry["name"], "konzoleto")
        words = entry["launch"].split()
        self.assertLess(words.index("konzoleto"), words.index("Konsole"), "the new name first, the old one as the fallback")
        self.assertEqual(words[-2:], ["konsole", "--fullscreen"], "and the program itself when Steam has neither")

    def test_names_in_the_code_agree(self):
        import apply_neptune
        import skrot_konsole
        self.assertEqual((apply_neptune.SHORTCUT, apply_neptune.LEGACY_SHORTCUTS), ("konzoleto", ("konsoleto", "Konsole")))
        self.assertEqual(apply_neptune.SHORTCUTS[:3], ("konzoleto", "konsoleto", "Konsole"))
        self.assertEqual((skrot_konsole.EXE, skrot_konsole.OPCJE), (EXE, OPTIONS))
        sys.path.insert(0, os.path.join(tk.ROOT, "daemons", "salto"))
        import salto
        self.assertEqual(salto.OSK_TOP[0], "konzoleto", "the on-screen keyboard goes to the top in the renamed shortcut")
        self.assertIn("Konsole", salto.OSK_TOP, "and still in one that keeps the old name")


if __name__ == "__main__":
    unittest.main()
