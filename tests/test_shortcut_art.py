"""Steam library artwork of the "konzoleto" shortcut (konsole-deck/steam-input/shortcut_art.py) on a pretend Deck.

    python3 -B -m unittest discover -s tests -p 'test_shortcut_art.py' -v

A temporary HOME with a pretend Steam (userdata/<account>/config) and pretend images: nothing here needs a real picture,
only bytes with a checksum. Covered: a fresh installation, a repeated one, missing source images, images from another
source, the take-over, removal, several accounts, and the calls from the installers.
"""
import os
import subprocess
import sys
import tempfile
import unittest

import test_konzoleto as tk   # the module, not its classes: importing classes would run their tests here a second time

SCRIPT = os.path.join(tk.STEAM_INPUT, "shortcut_art.py")
NAMES = {"grid_p.png": "p", "grid.png": "", "hero.png": "_hero", "logo.png": "_logo", "icon.png": "_icon"}


def planned_appid():
    """The id skrot_konsole.py gives the shortcut it creates."""
    sys.path.insert(0, os.path.join(tk.ROOT, "wspolne"))
    sys.path.insert(0, tk.STEAM_INPUT)
    import vdf
    return vdf.shortcut_appid('"/usr/bin/konsole"', "konzoleto")[0]


class ShortcutArt(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = tk.Deck(self._tmp.name)
        self.d.atrapa("pgrep", 'case "$*" in *steam*) [ -f "$ATRAPY/steam-dziala" ] && echo 4242 ;; *) exit 1 ;; esac')
        self.shortcuts = tk._fake_steam(self.d.home)
        self.userdata = os.path.join(self.d.home, ".local", "share", "Steam", "userdata")
        self.art = os.path.join(self._tmp.name, "art")
        os.makedirs(self.art)
        for name in NAMES:
            self.source(name, b"image " + name.encode())
        self.d.domyslne["KONZOLETO_ART_DIR"] = self.art
        self.state = os.path.join(self.d.home, ".local", "state", "steamdeck", "konsole-deck-art", "installed.sha256")
        self.appid = planned_appid()

    def tearDown(self):
        self._tmp.cleanup()

    def source(self, name, content):
        with open(os.path.join(self.art, name), "wb") as f:
            f.write(content)

    def intent(self):
        os.makedirs(self.d.stan, exist_ok=True)
        open(os.path.join(self.d.stan, "skrot-konsole"), "w").close()

    def run_art(self, *args, **extra):
        return self.d.run([sys.executable, "-B", SCRIPT, *args], **extra)

    def grid(self, account="1001"):
        return os.path.join(self.userdata, account, "config", "grid")

    def image(self, name, account="1001", appid=None):
        return os.path.join(self.grid(account), "%d%s.png" % (appid or self.appid, NAMES[name]))

    def content(self, path):
        with open(path, "rb") as f:
            return f.read()

    def listing(self, account="1001"):
        return sorted(os.listdir(self.grid(account))) if os.path.isdir(self.grid(account)) else []

    # --- installation -----------------------------------------------------------------------------------------------

    def test_fresh_installation_for_a_planned_shortcut(self):
        self.intent()
        open(os.path.join(self.d.atrapy, "steam-dziala"), "w").close()        # a running Steam is not an obstacle
        before = self.content(self.shortcuts)
        r = self.run_art("install")
        for name in NAMES:
            self.assertEqual(self.content(self.image(name)), b"image " + name.encode(), name)
        self.assertEqual(len(self.listing()), 5)
        self.assertIn("wgrano 5", r.stdout)
        self.assertIn("po najbliższym zwykłym restarcie", r.stdout)
        self.assertEqual(self.content(self.shortcuts), before, "shortcuts.vdf is not written")
        self.assertNotIn("shutdown", self.d.wywolania())
        with open(self.state, encoding="utf-8") as f:
            self.assertEqual(len(f.read().splitlines()), 5)

    def test_existing_shortcut_gives_the_appid(self):
        """A shortcut the user added by hand has its own id: the images are named after it, also while the shortcut
        still has the old name "Konsole" (renaming keeps the id)."""
        sys.path.insert(0, tk.STEAM_INPUT)
        import skrot_herdr
        import vdf
        items = [skrot_herdr.entry(0, -4321, "", "Konsole", '"/usr/bin/konsole"', '"/usr/bin/"', "--inne")]
        with open(self.shortcuts, "wb") as f:
            f.write(vdf.bdumps([[0x00, "shortcuts", items]]))
        self.intent()                                                          # even with an intent: no second shortcut is coming
        self.run_art("install")
        self.assertTrue(os.path.exists(self.image("grid_p.png", appid=-4321 & 0xFFFFFFFF)))
        self.assertFalse(os.path.exists(self.image("grid_p.png")))
        items[0][2][1][2] = "konzoleto"                                        # renamed in place: same id, same images
        with open(self.shortcuts, "wb") as f:
            f.write(vdf.bdumps([[0x00, "shortcuts", items]]))
        self.assertIn("bez zmian (5)", self.run_art("install").stdout)

    def test_shortcut_created_by_the_installer_keeps_the_planned_appid(self):
        self.intent()
        self.run_art("install")
        self.d.run([sys.executable, "-B", os.path.join(tk.STEAM_INPUT, "skrot_konsole.py"), "dodaj"])
        os.remove(os.path.join(self.d.stan, "skrot-konsole"))                  # as apply-on-deck.sh does when it is ready
        r = self.run_art("install")
        self.assertIn("bez zmian (5)", r.stdout)
        self.assertIn(self.image("icon.png").encode(), self.content(self.shortcuts), "the icon field points at our image")

    def test_no_shortcut_and_no_intent_skips_the_account(self):
        r = self.run_art("install")
        self.assertIn("skrótu nie ma", r.stdout)
        self.assertEqual(self.listing(), [])
        self.assertFalse(os.path.exists(self.state))

    def test_repeated_installation_changes_nothing(self):
        self.intent()
        self.run_art("install")
        os.utime(self.image("hero.png"), (5, 5))
        with open(self.state, encoding="utf-8") as f:
            state = f.read()
        r = self.run_art("install")
        self.assertIn("bez zmian (5)", r.stdout)
        self.assertNotIn("restarcie", r.stdout, "nothing new: no talk about a restart")
        self.assertEqual(os.stat(self.image("hero.png")).st_mtime, 5, "an identical image is not rewritten")
        self.assertEqual(len(self.listing()), 5)
        with open(self.state, encoding="utf-8") as f:
            self.assertEqual(f.read(), state)

    def test_new_version_of_an_image_replaces_ours(self):
        self.intent()
        self.run_art("install")
        self.source("grid.png", b"a newer wide cover")
        r = self.run_art("install")
        self.assertIn("wgrano 1, bez zmian 4", r.stdout)
        self.assertEqual(self.content(self.image("grid.png")), b"a newer wide cover")
        self.assertEqual(len(self.listing()), 5, "our own image is replaced without a backup")

    def test_missing_source_images_are_skipped(self):
        self.intent()
        for name in ("grid.png", "hero.png", "logo.png"):
            os.remove(os.path.join(self.art, name))
        r = self.run_art("install")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(self.listing(), sorted(os.path.basename(self.image(n)) for n in ("grid_p.png", "icon.png")))
        self.assertIn("wgrano 2", r.stdout)
        for name in os.listdir(self.art):
            os.remove(os.path.join(self.art, name))
        r = self.run_art("install")
        self.assertEqual(r.returncode, 0)
        self.assertIn("brak plików", r.stdout)

    def test_images_shipped_in_the_repo(self):
        """The real art/ of the tree: every image it has today is installed, a missing one is not an error."""
        self.intent()
        del self.d.domyslne["KONZOLETO_ART_DIR"]
        shipped = [n for n in NAMES if os.path.isfile(os.path.join(tk.ROOT, "art", n))]
        self.assertIn("grid_p.png", shipped)
        self.assertIn("icon.png", shipped)
        r = self.run_art("install")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.listing(), sorted(os.path.basename(self.image(n)) for n in shipped))
        self.assertEqual(self.content(self.image("icon.png")), self.content(os.path.join(tk.ROOT, "art", "icon.png")))

    def test_several_accounts(self):
        self.intent()
        os.makedirs(os.path.join(self.userdata, "1002", "config"))             # an account without shortcuts.vdf
        os.makedirs(os.path.join(self.userdata, "0", "config"))                # the anonymous one is not an account
        r = self.run_art("install")
        self.assertEqual(len(self.listing("1001")), 5)
        self.assertEqual(len(self.listing("1002")), 5)
        self.assertEqual(self.listing("0"), [])
        self.assertEqual(r.stdout.count("wgrano 5"), 2)
        self.run_art("remove")
        self.assertEqual(self.listing("1001") + self.listing("1002"), [])

    def test_no_steam_is_not_an_error(self):
        import shutil
        shutil.rmtree(self.userdata)
        r = self.run_art("install")
        self.assertEqual(r.returncode, 0)
        self.assertIn("brak kont Steama", r.stdout)

    # --- images from another source -----------------------------------------------------------------------------------

    def foreign(self, name, content=b"somebody else's image"):
        os.makedirs(self.grid(), exist_ok=True)
        with open(self.image(name), "wb") as f:
            f.write(content)

    def test_image_from_another_source_stays(self):
        self.intent()
        self.foreign("grid_p.png")
        r = self.run_art("install")
        self.assertEqual(self.content(self.image("grid_p.png")), b"somebody else's image")
        lines = [line for line in r.stdout.splitlines() if "innego źródła" in line]
        self.assertEqual(len(lines), 1, r.stdout)
        self.assertIn(os.path.basename(self.image("grid_p.png")), lines[0])
        self.assertIn("install.sh art --take-over", lines[0])
        self.assertIn("wgrano 4", r.stdout, "the other images are installed")
        with open(self.state, encoding="utf-8") as f:
            self.assertNotIn(self.image("grid_p.png"), f.read())
        self.run_art("remove")
        self.assertEqual(self.listing(), [os.path.basename(self.image("grid_p.png"))], "removal leaves it too")

    def test_our_image_changed_by_another_source_is_theirs(self):
        self.intent()
        self.run_art("install")
        self.foreign("logo.png", b"changed after our installation")
        self.source("logo.png", b"a newer logo")
        r = self.run_art("install")
        self.assertIn("innego źródła", r.stdout)
        self.assertEqual(self.content(self.image("logo.png")), b"changed after our installation")

    def test_identical_image_from_another_source_is_not_claimed(self):
        self.intent()
        self.foreign("icon.png", b"image icon.png")
        self.run_art("install")
        self.run_art("remove")
        self.assertEqual(self.listing(), [os.path.basename(self.image("icon.png"))])

    def test_take_over_replaces_and_removal_puts_the_other_image_back(self):
        self.intent()
        self.foreign("grid_p.png")
        self.foreign("icon.png", b"image icon.png")                            # identical: claimed, no backup needed
        r = self.run_art("install", "--take-over")
        self.assertNotIn("innego źródła", r.stdout)
        self.assertEqual(self.content(self.image("grid_p.png")), b"image grid_p.png")
        backup = self.image("grid_p.png") + ".konzoleto-bak"
        self.assertEqual(self.content(backup), b"somebody else's image")
        self.assertFalse(os.path.exists(self.image("icon.png") + ".konzoleto-bak"))
        r = self.run_art("install")
        self.assertIn("bez zmian (5)", r.stdout, "after the take-over the images are ours")
        r = self.run_art("remove")
        self.assertIn("usunięto 5, przywrócono z kopii 1", r.stdout)
        self.assertEqual(self.listing(), [os.path.basename(self.image("grid_p.png"))])
        self.assertEqual(self.content(self.image("grid_p.png")), b"somebody else's image")

    # --- removal ------------------------------------------------------------------------------------------------------

    def test_removal_deletes_only_unchanged_images_of_ours(self):
        self.intent()
        self.run_art("install")
        self.foreign("hero.png", b"changed after our installation")
        with open(os.path.join(self.grid(), "123p.png"), "wb") as f:           # another shortcut's cover
            f.write(b"another app")
        open(os.path.join(self.d.atrapy, "steam-dziala"), "w").close()         # a running Steam is not an obstacle
        r = self.run_art("remove")
        self.assertEqual(self.listing(), sorted(["123p.png", os.path.basename(self.image("hero.png"))]))
        self.assertIn("usunięto 4", r.stdout)
        self.assertIn(os.path.basename(self.image("hero.png")), r.stdout)
        self.assertFalse(os.path.exists(os.path.dirname(self.state)), "the state goes away with the last image")
        r = self.run_art("remove")
        self.assertIn("nic do usunięcia", r.stdout)

    # --- status, language, command line ---------------------------------------------------------------------------------

    def test_status_tells_ours_from_others(self):
        self.intent()
        self.foreign("grid_p.png")
        os.remove(os.path.join(self.art, "hero.png"))
        self.run_art("install")
        out = self.run_art("status").stdout
        self.assertIn(os.path.basename(self.image("grid_p.png")) + ": z innego źródła", out)
        self.assertIn(os.path.basename(self.image("icon.png")) + ": nasza", out)
        self.assertIn(os.path.basename(self.image("hero.png")) + ": brak pliku w art/", out)

    def test_english_messages(self):
        self.intent()
        self.foreign("grid_p.png")
        r = self.run_art("install", KONZOLETO_LANG="en")
        self.assertIn("4 installed", r.stdout)
        self.assertIn("come from another source", r.stdout)
        self.assertIsNone(tk._DIAKRYTYKI.search(r.stdout), r.stdout)
        self.assertIn("removed", self.run_art("remove", KONZOLETO_LANG="en").stdout)

    def test_unknown_arguments(self):
        for args in ((), ("install", "--force"), ("remove", "x"), ("nope",)):
            r = self.run_art(*args, check=False)
            self.assertEqual(r.returncode, 2, args)
            self.assertIn("shortcut_art.py install [--take-over]", r.stderr)
        self.assertEqual(self.listing(), [])

    # --- the installers -------------------------------------------------------------------------------------------------

    def installer(self, script, *args, **extra):
        extra.setdefault("SHELL", "/usr/bin/fish")
        extra.setdefault("KONZOLETO_BEZ_UKLADU", "1")
        return subprocess.run(["bash", os.path.join(tk.ROOT, script), *args], env=self.d.env(**extra),
                              capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)

    def test_deck_installer_installs_and_uninstaller_removes(self):
        self.foreign("logo.png")
        r = self.installer("konsole-deck/install.sh", KONZOLETO_SKROT="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("wgrano 4", r.stdout)
        self.assertIn("install.sh art --take-over", r.stdout)
        self.assertEqual(len(self.listing()), 5)
        self.assertNotIn("steam -shutdown", self.d.wywolania())
        r = self.installer("konsole-deck/install.sh", KONZOLETO_SKROT="1")
        self.assertIn("bez zmian (4)", r.stdout)
        open(os.path.join(self.d.atrapy, "steam-dziala"), "w").close()         # the uninstaller does not wait for Steam
        r = self.installer("konsole-deck/uninstall.sh")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("usunięto 4", r.stdout)
        self.assertEqual(self.listing(), [os.path.basename(self.image("logo.png"))])
        self.assertEqual(self.content(self.image("logo.png")), b"somebody else's image")

    def test_deck_installer_without_the_shortcut_installs_nothing(self):
        r = self.installer("konsole-deck/install.sh", KONZOLETO_SKROT="0")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.listing(), [])

    def test_top_level_target(self):
        self.intent()
        self.foreign("grid_p.png")
        r = self.installer("install.sh", "art")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("innego źródła", r.stdout)
        r = self.installer("install.sh", "art", "--take-over")
        self.assertEqual(self.content(self.image("grid_p.png")), b"image grid_p.png")
        r = self.installer("install.sh", "art", "--uninstall")
        self.assertIn("przywrócono z kopii 1", r.stdout)
        self.assertEqual(self.content(self.image("grid_p.png")), b"somebody else's image")
        for lang, word in (("pl", "grafiki skrótu"), ("en", "library artwork")):
            self.assertIn(word, self.installer("install.sh", "--help", KONZOLETO_LANG=lang).stdout)

    def test_artwork_is_not_part_of_the_pad_layout(self):
        """Files of the layout set restart Steam when they change (uklad.sh); the artwork must never do that."""
        with open(os.path.join(tk.STEAM_INPUT, "uklad.sh"), encoding="utf-8") as f:
            layout = f.read()
        with open(os.path.join(tk.STEAM_INPUT, "apply-on-deck.sh"), encoding="utf-8") as f:
            apply = f.read()
        self.assertNotIn("shortcut_art", layout)
        self.assertNotIn("shortcut_art", apply)
        with open(SCRIPT, encoding="utf-8") as f:
            code = f.read()
        self.assertNotIn("pgrep", code)
        self.assertNotIn("shutdown", code)


if __name__ == "__main__":
    unittest.main()
