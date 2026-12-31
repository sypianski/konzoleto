"""The herdr side on somebody else's machine: no icon map, no PyYAML, no saved device, hostile text in a backlog or a link."""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
HERDR = os.path.join(ROOT, "herdr")
sys.dont_write_bytecode = True


def script(name):
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_") + "_test", os.path.join(HERDR, "bin", name))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


class Home(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = tmp.name
        self.env = {"HOME": self.home, "PATH": "/usr/bin:/bin", "KONZOLETO_LANG": "en", "KONZOLETO_PRIVATE_DIR": "/nonexistent"}

    def write(self, rel, text):
        path = os.path.join(self.home, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def py(self, code):
        r = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, %r); import konzoleto_sciezki as k; %s"
                            % (os.path.join(HERDR, "lib"), code)], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()


class Elsewhere(Home):
    def test_outside_file(self):
        ask = "print(repr(k.outside_file('icon-map.path', 'HERDR_ICON_MAP')))"
        self.assertEqual(self.py(ask), "''")
        self.write(".config/konzoleto/icon-map.path", "~/icons.sh\n")
        self.assertEqual(self.py(ask), "''")                                   # the file it names does not exist
        icons = self.write("icons.sh", "")
        self.assertEqual(self.py(ask), repr(icons))
        self.env["HERDR_ICON_MAP"] = ""
        self.assertEqual(self.py(ask), "''")

    def test_without_a_saved_state_the_entry_counts_as_the_deck(self):
        bash = '. "%s/lib/sciezki.sh"; konzoleto_urzadzenie' % HERDR

        def both():
            r = subprocess.run(["bash", "-euc", bash], env=self.env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), self.py("print(k.urzadzenie())"))
            return r.stdout.strip()

        self.assertEqual(both(), "deck")                    # nobody set up the detection: the cheat sheet still learns
        self.write(".config/konzoleto/tryb", "lokalnie\n")
        self.assertEqual(both(), "deck")
        self.write(".cache/herdr-urzadzenie.ostatnie", "mac")
        self.assertEqual(both(), "mac")

    def test_tasks_without_pyyaml(self):
        self.write("mods/yaml.py", "raise ImportError\n")
        self.env["PYTHONPATH"] = os.path.join(self.home, "mods")
        r = subprocess.run([sys.executable, "-B", os.path.join(HERDR, "bin", "herdr-zadania"), "--lista"], env=self.env, cwd=self.home,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("PyYAML is missing", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_tasks_ignore_a_hostile_id_and_control_characters(self):
        for n, tid in ((1, "TASK-1"), (2, "TASK-2.1"), (3, "TASK-3; rm x"), (4, "x\\nTASK-4")):
            self.write("backlog/tasks/task-%d.md" % n, '---\nid: "%s"\ntitle: "a\x1b]0;x\x07b\u202ec"\nstatus: To Do\n---\n' % tid)
        try:
            tasks = script("herdr-zadania").load_tasks(self.home)
        except AttributeError:
            self.skipTest("no PyYAML here")
        self.assertEqual(sorted(t["id"] for t in tasks), ["TASK-1", "TASK-2.1"])
        self.assertEqual({t["title"] for t in tasks}, {"a]0;xbc"})

    def test_tasks_clean_yaml_escapes_after_decoding(self):
        self.write("backlog/tasks/task-1.md", '---\nid: TASK-1\ntitle: "a\\e]0;x\\x07b\\u202ec\\nd"\nstatus: To Do\npriority: "\\x9bhigh"\n'
                   'labels: ["l\\x1b[2J"]\n---\n')
        try:
            data = script("herdr-zadania").read_task(os.path.join(self.home, "backlog/tasks/task-1.md"))[0]
        except AttributeError:
            self.skipTest("no PyYAML here")
        self.assertEqual((data["title"], data["priority"], data["labels"]), ("a]0;xbc d", "high", ["l[2J"]))

    def test_lists_drop_control_characters(self):
        path = self.write("list.tsv", "g\ta\x1b[31mb\u202ec\tv\x9b1\n")
        self.assertEqual(script("herdr-wybierak").read_items(path)[0][0][:2], ("a[31mbc", "v1"))
        self.assertEqual(script("herdr-tabmenu").load(path)[1], [[("a[31mbc", "v1")]])

    def test_missing_python_modules_are_named_before_anything_is_linked(self):
        self.write("bin/python3", '#!/bin/sh\ncase "$*" in *tomllib*|*yaml*) exit 1 ;; esac\nexec %s "$@"\n' % sys.executable)
        os.chmod(os.path.join(self.home, "bin/python3"), 0o755)
        self.env["PATH"] = os.path.join(self.home, "bin") + ":/usr/bin:/bin"
        r = subprocess.run(["bash", os.path.join(HERDR, "install.sh")], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("python3 ≥ 3.11", r.stderr)
        self.assertIn("PyYAML", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.home, ".local/bin")))

    def test_update_in_the_local_mode_refreshes_the_scripts(self):
        call = 'set -eu; . "%s/wspolne/tryb.sh"; tryb_refresh' % ROOT
        link = os.path.join(self.home, ".local/bin/herdr-menu")

        def run():
            r = subprocess.run(["bash", "-c", call], env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        run()
        self.assertFalse(os.path.lexists(link))
        self.write(".config/konzoleto/tryb", "lokalnie\n")
        run()
        self.assertFalse(os.path.lexists(link))                              # herdr from another source: not ours to touch
        self.write(".local/state/steamdeck/herdr-lokalnie/pliki", os.path.join(self.home, ".local/bin/herdr") + "\n")
        run()
        self.assertTrue(os.path.islink(link))


class LinkApps(Home):
    """link-apps.tsv in the overlay: links of an app get their own group and program; without the file every web link goes to the browser."""

    def setUp(self):
        super().setUp()
        self.log = os.path.join(self.home, "log")
        self.program("talk", "echo 'https://notes.example/n/ab?x=1 https://notes.example/n/ab https://example.org/a ftp://x.example/file'")
        self.program(".local/bin/my-notes", 'echo "notes $1" >>%s' % self.log)
        self.program(".local/bin/herdr", ":")
        self.program(".local/bin/systemd-run", "exit 1")
        self.env.update(HERDR_ROZMOWA=os.path.join(self.home, "talk"), HERDR_LISTA="1")

    def program(self, rel, body):
        os.chmod(self.write(rel, "#!/bin/sh\n%s\n" % body), 0o755)

    def links(self, app=""):
        r = subprocess.run(["bash", os.path.join(HERDR, "bin", "herdr-ligilo"), "p"], env=dict(self.env, HERDR_LINK_APP=app),
                           capture_output=True, text=True)
        self.assertEqual(r.stderr, "")
        return [line.split("\t")[1:3] for line in r.stdout.splitlines()]

    def test_no_file(self):
        self.assertEqual([u for _, u in self.links()], ["https://example.org/a", "https://notes.example/n/ab", "https://notes.example/n/ab?x=1"])

    def test_group_and_program(self):
        self.write(".config/konzoleto/link-apps.tsv", "# comment\nNotes\thttps://notes\\.example/n/(\\w+)\tmy-notes\n")
        self.assertEqual(self.links(), [["example.org/a", "https://example.org/a"]])
        self.assertEqual(self.links("Notes"), [["Notes · ab", "https://notes.example/n/ab"]])
        r = subprocess.run(["bash", os.path.join(HERDR, "bin", "herdr-wyslij"), "--tlo", "app:Notes", "https://notes.example/n/ab"],
                           env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(self.log) as f:
            self.assertEqual(f.read(), "notes https://notes.example/n/ab\n")

    def test_tools_list_shows_the_group_and_sends_to_it(self):
        self.write(".config/konzoleto/link-apps.tsv", "Notes\thttps://notes\\.example/n/(\\w+)\tmy-notes\n")
        for name in ("herdr-ligilo", "herdr-wyslij"):
            os.symlink(os.path.join(HERDR, "bin", name), os.path.join(self.home, ".local/bin", name))
        self.program("pick", "cat \"$1\" >&2; grep -o 'a0:[^\t]*' \"$1\"")
        r = subprocess.run(["bash", os.path.join(HERDR, "bin", "herdr-narzedzia")], capture_output=True, text=True,
                           env=dict(self.env, HERDR_WYBIERAK=os.path.join(self.home, "pick"), HERDR_NARZEDZIA_SUCHO="1"))
        self.assertIn("Open in Notes on the Deck", r.stderr)
        self.assertRegex(r.stdout, r"SUCHO: \S*herdr-wyslij app:Notes https://notes")


if __name__ == "__main__":
    unittest.main()
