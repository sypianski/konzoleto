"""The optional skills (skills/): installing and removing them, their rows in the menu and wheels, the script of delegate.

    python3 -B -m unittest discover -s tests -p 'test_skills.py' -v
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

import test_konzoleto as tk

NAMES = ("delegate", "decide", "orchestrate", "queue")
SKILLS = os.path.join(tk.ROOT, "skills")
ASK = {"KONZOLETO_INTERAKTYWNIE": "1"}


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.d = tk.Deck(os.path.realpath(self._tmp.name))
        self.d.domyslne.update(KONZOLETO_PRIVATE_DIR=tk.NO_OVERLAY)
        self.target = os.path.join(self.d.home, ".claude", "skills")
        os.makedirs(os.path.join(self.d.home, ".claude"))

    def sh(self, code, answer="", check=True, **extra):
        script = f'. "{tk.ROOT}/wspolne/skills.sh"; {code}'
        return self.d.run(["bash", "--norc", "-euc", f"{{ {script}; }} <<< {answer!r}"], check=check, **extra)

    def path(self, *parts):
        return os.path.join(self.target, *parts)

    def installed(self):
        return sorted(os.listdir(self.target)) if os.path.isdir(self.target) else []

    def write(self, text, *parts):
        os.makedirs(os.path.dirname(self.path(*parts)), exist_ok=True)
        with open(self.path(*parts), "w") as f:
            f.write(text)

    def read(self, *parts):
        with open(self.path(*parts)) as f:
            return f.read()


class Content(unittest.TestCase):
    def test_header_and_language(self):
        self.assertEqual(sorted(os.listdir(SKILLS)), sorted(NAMES))
        for name in NAMES:
            with open(os.path.join(SKILLS, name, "SKILL.md"), encoding="utf-8") as f:
                text = f.read()
            self.assertRegex(text, r"\A---\nname: %s\ndescription: [^\n]+\n---\n" % name)
            self.assertLessEqual(len(re.search(r"description: (.*)", text)[1]), 1024)
            self.assertIsNone(re.search("[ąćęłńóśźż]", text), name)


class Installer(Base):
    def test_default_answer_is_no_and_it_is_asked_once(self):
        self.assertIn("[y/N]", self.sh("skills_offer", **ASK).stdout)
        self.assertEqual(self.installed(), [])
        self.assertEqual(self.sh("skills_offer", "y", **ASK).stdout, "")
        self.sh("skills_command")                                        # asked for by name: installs after all
        self.assertEqual(self.installed(), sorted(NAMES))

    def test_silent_without_a_terminal_or_without_claude_code(self):
        self.assertEqual(self.sh("skills_offer").stdout, "")
        os.rmdir(os.path.join(self.d.home, ".claude"))
        self.d.domyslne["PATH"] = self.d.atrapy + ":/usr/bin:/bin"
        self.assertEqual(self.sh("skills_offer", "y", **ASK).stdout, "")
        self.assertEqual(self.installed(), [])

    def test_yes_installs_and_uninstall_leaves_nothing(self):
        self.sh("skills_offer", "y", **ASK)
        self.assertEqual(self.installed(), sorted(NAMES))
        self.assertTrue(os.access(self.path("delegate", "delegate.sh"), os.R_OK))
        self.sh("skills_command --uninstall")
        self.assertEqual(self.installed(), [])
        self.assertFalse(os.path.exists(os.path.join(self.d.home, ".local", "state", "steamdeck", "skills")))

    def test_own_skill_is_never_touched(self):
        self.write("mine", "decide", "SKILL.md")
        os.symlink(self.path("decide"), self.path("orchestrate"))
        self.assertEqual(self.sh("skills_command").stdout.count("własny"), 2)
        self.sh("skills_command --uninstall")
        self.assertEqual(self.installed(), ["decide", "orchestrate"])
        self.assertEqual(self.read("decide", "SKILL.md"), "mine")

    def test_a_clash_of_names_is_said_before_the_question(self):
        self.write("mine", "decide", "SKILL.md")
        out = self.sh("skills_offer", **ASK).stdout
        self.assertLess(out.index("skill decide: masz już własny"), out.index("[y/N]"))
        self.assertNotIn("skill delegate: masz", out)
        out = self.sh("rm -r ~/.local/state/steamdeck/skills; skills_offer", KONZOLETO_LANG="en", **ASK).stdout
        self.assertLess(out.index("skill decide: you already have"), out.index("[y/N]"))

    def choose(self, answer, **extra):
        return self.sh("skills_command", answer, **{**ASK, **extra}).stdout

    def test_clash_the_choice_and_changing_it(self):
        self.write("mine", "decide", "SKILL.md")
        alias = self.path("konzoleto-decide", "SKILL.md")
        out = self.choose("")                                             # Enter: nothing in the menu
        self.assertIn("Wybór [3]", out)
        self.assertFalse(os.path.exists(alias))
        self.choose("2")
        text = self.read("konzoleto-decide", "SKILL.md")
        self.assertTrue(text.startswith("---\nname: konzoleto-decide\ndisable-model-invocation: true\ndescription: "))
        self.assertNotIn('"/decide"', text)
        self.assertIn('"/konzoleto-decide"', text)
        self.assertIn("Wybór [2]", self.choose(""))
        self.assertTrue(os.path.exists(alias))
        self.assertEqual(self.sh("skills_offer", **ASK).stdout, "")       # an update: nothing to refresh, nothing to ask
        self.assertIn("starts your skill", self.choose("1", KONZOLETO_LANG="en"))
        self.assertFalse(os.path.exists(alias))
        self.assertIn("Wybór [1]", self.choose(""))
        self.sh("skills_command --uninstall")
        self.assertEqual((self.installed(), self.read("decide", "SKILL.md")), (["decide"], "mine"))
        self.assertFalse(os.path.exists(os.path.join(self.d.home, ".local", "state", "steamdeck", "skills")))

    def test_delegate_next_to_an_own_one_points_at_its_script(self):
        self.write("mine", "delegate", "SKILL.md")
        self.choose("2")
        self.assertIn("bash ~/.claude/skills/konzoleto-delegate/delegate.sh", self.read("konzoleto-delegate", "SKILL.md"))
        self.assertTrue(os.path.exists(self.path("konzoleto-delegate", "delegate.sh")))

    def test_changed_or_extended_by_the_user_stays(self):
        self.sh("skills_command")
        self.write("changed", "decide", "SKILL.md")
        self.write("added", "orchestrate", "notes.md")
        self.sh("skills_command")
        self.sh("skills_offer")
        self.sh("skills_command --uninstall")
        self.assertEqual(self.installed(), ["decide", "orchestrate"])
        self.assertEqual(self.read("decide", "SKILL.md"), "changed")
        self.assertEqual(self.read("orchestrate", "notes.md"), "added")

    def test_update_refreshes_only_an_unchanged_installation(self):
        repo = os.path.join(self._tmp.name, "repo")
        subprocess.run(["cp", "-r", SKILLS, os.path.join(tk.ROOT, "wspolne"), "--target-directory", self._mk(repo)], check=True)
        run = lambda code: self.d.run(["bash", "-euc", f'. "{repo}/wspolne/skills.sh"; {code}'])
        run("skills_command")
        self.write("changed", "decide", "SKILL.md")
        for name in NAMES:
            with open(os.path.join(repo, "skills", name, "SKILL.md"), "w") as f:
                f.write("newer")
        os.remove(os.path.join(repo, "skills", "delegate", "delegate.sh"))
        run("skills_offer")
        self.assertEqual([self.read(n, "SKILL.md") for n in NAMES], ["newer", "changed", "newer", "newer"])
        self.assertEqual(os.listdir(self.path("delegate")), ["SKILL.md"])
        self.assertEqual(run("skills_offer").stdout, "")

    @staticmethod
    def _mk(path):
        os.makedirs(path)
        return path

    def test_commands_of_the_main_installer(self):
        self.d.run(["bash", os.path.join(tk.ROOT, "install.sh"), "skills"])
        self.assertEqual(self.installed(), sorted(NAMES))
        self.d.run(["bash", os.path.join(tk.ROOT, "install.sh"), "host", "--uninstall"], KONZOLETO_BEZ_CONFIGU="1")
        self.assertEqual(self.installed(), [])
        r = self.d.run(["bash", os.path.join(tk.ROOT, "install.sh"), "skills", "--what"], check=False)
        self.assertEqual(r.returncode, 2)


class Menu(Base):
    """Rows of herdr/skills-menu.tsv: only for installed skills and only in the default lists."""
    CODE = ("import sys; sys.path.insert(0, sys.argv[1] + '/lib'); import konzoleto_sciezki as k; "
            "sys.stdout.write('\\n'.join(k.menu_lines(sys.argv[2])))")

    def lines(self, path):
        return self.d.run([sys.executable, "-B", "-c", self.CODE, tk.HERDR, path]).stdout.split("\n")

    def test_nothing_changes_without_the_skills(self):
        for name in ("menu.tsv", "menu.en.tsv"):
            path = os.path.join(tk.HERDR, name)
            with open(path, encoding="utf-8") as f:
                self.assertEqual(self.lines(path), f.read().split("\n"))

    def test_rows_of_installed_skills(self):
        self.write("mine", "decide", "SKILL.md")                          # the user's own: stays, and gets no row
        self.write("mine", "orchestrate", "SKILL.md")
        out = self.sh("skills_command").stdout
        self.assertEqual(out.count("bez pozycji"), 2)
        self.write("changed", "delegate", "SKILL.md")                     # ours, changed by the user: the row stays
        for name in ("menu.tsv", "menu.en.tsv"):
            path = os.path.join(tk.HERDR, name)
            with open(path, encoding="utf-8") as f:
                before = f.read().split("\n")
            after = self.lines(path)
            self.assertEqual(len(after), len(before) + 2)                 # delegate and queue; the wheel row took an empty field
            self.assertIn("menu\tskille\t/delegate…\t/delegate…", after)
            self.assertNotRegex("\n".join(after), "/decide|/orchestrate")
            wheel = [l for l in after if l.startswith("koło\tkomendy\t")]
            self.assertEqual((len(wheel), wheel[3].split("\t")[-1]), (8, "/delegate…"))

    def test_clash_the_row_follows_the_choice(self):
        self.write("mine", "decide", "SKILL.md")
        path = os.path.join(tk.HERDR, "menu.tsv")
        for answer, action in (("3", None), ("2", "/konzoleto-decide"), ("1", "/decide")):
            self.sh("skills_command", answer, **ASK)
            rows = [l.split("\t") for l in self.lines(path) if "decide" in l]
            self.assertEqual([r[3] for r in rows], [action] * 2 if action else [], answer)
        os.remove(self.path("decide", "SKILL.md"))
        self.assertNotIn("decide", "\n".join(self.lines(path)))          # the user removed their skill

    def test_every_wheel_row_finds_an_empty_field(self):
        self.sh("skills_command")
        after = "\n".join(self.lines(os.path.join(tk.HERDR, "menu.tsv")))
        for row in tk._menu_rows(os.path.join(tk.HERDR, "skills-menu.tsv")):
            self.assertEqual(len(row), 5)
            self.assertIn(row[0], NAMES)
            self.assertIn("\t".join(row[1:]), after)

    def test_own_list_stays_as_it_is(self):
        self.sh("skills_command")
        own = os.path.join(self.d.home, "menu.tsv")
        with open(own, "w", encoding="utf-8") as f:
            f.write("koło\tkomendy\t-\nmenu\tprompty\tyes\n")
        self.assertEqual(self.lines(own), ["koło\tkomendy\t-", "menu\tprompty\tyes", ""])

    def test_the_menu_shows_them(self):
        self.sh("skills_command")
        out = self.d.run([sys.executable, os.path.join(tk.HERDR, "bin", "herdr-menu-siatka"),
                          os.path.join(tk.HERDR, "menu.en.tsv"), "--tsv"], KONZOLETO_LANG="en").stdout
        self.assertIn("SKILLS · 4", out)
        self.assertIn("/orchestrate", out)


HERDR = r'''echo "herdr $(printf '[%s]' "$@")" >> "$ATRAPY_LOG"
case "$1 $2" in
  "agent get") [ -f "$HOME/agent-runs" ] ;;
  "pane layout") echo '{"result":{"layout":{"panes":[{"pane_id":"w1:p1","rect":{"width":'"${WIDTH:-100}"'}}]}}}' ;;
  "tab create") echo '{"result":{"tab":{"tab_id":"w1:t9"},"root_pane":{"pane_id":"w1:p9"}}}' ;;
  "pane split") echo '{"result":{"pane":{"pane_id":"w1:p8"}}}' ;;
  "agent start") case ${START:-ok} in
      ok) ;;
      busy) [ -f "$HOME/tried" ] || { touch "$HOME/tried"; echo agent_pane_busy >&2; exit 1; } ;;
      timeout) touch "$HOME/agent-runs"; echo timeout >&2; exit 1 ;;
      *) echo "$START" >&2; exit 1 ;;
    esac ;;
esac'''


class Delegate(Base):
    def setUp(self):
        super().setUp()
        self.d.atrapa("herdr", HERDR)
        self.d.atrapa("sleep", ":")
        self.d.domyslne.update(HERDR_ENV="1", HERDR_PANE_ID="w1:p1", HERDR_TAB_ID="w1:t1", HERDR_WORKSPACE_ID="w1")
        self.task = os.path.join(self.d.home, "task one.md")
        with open(self.task, "w") as f:
            f.write("# Task\n$(touch pwned) `x`\n")

    def go(self, *args, check=True, **extra):
        return self.d.run(["bash", os.path.join(SKILLS, "delegate", "delegate.sh"), "--file", self.task, "--cwd", self.d.home, *args],
                          check=check, **extra)

    def test_tab_on_a_narrow_pane_split_on_a_wide_one(self):
        out = json.loads(self.go("--label", 'Zażółć "x"', "--model", "opus", "--about", "Two\nlines").stdout)
        self.assertEqual((out["ok"], out["tab"], out["pane"], out["layout"]), (True, "w1:t9", "w1:p9", "tab"))
        self.assertRegex(out["agent"], r"^[a-z][a-z0-9_-]{0,31}$")
        with open(out["file"]) as a, open(self.task) as b:
            self.assertEqual(a.read(), b.read())
        self.assertEqual(os.stat(out["file"]).st_mode & 0o077, 0)
        calls = self.d.wywolania()
        self.assertIn('[--label][Zażółć "x"][--no-focus]', calls)
        self.assertIn("[--][--model][opus][Two lines (For the agent: Read the file " + out["file"], calls)
        self.assertEqual(json.loads(self.go(WIDTH="200").stdout)["layout"], "right")

    def test_skill_profile_and_focus(self):
        self.go("--skill", "impeccable:polish", "--layout", "down", "--focus", "--env", "NO_MENU=1", CLAUDE_CONFIG_DIR="/x y")
        calls = self.d.wywolania()
        self.assertIn("[--direction][down]", calls)
        self.assertIn("[--env][NO_MENU=1][--env][CLAUDE_CONFIG_DIR=/x y][--focus]", calls)
        self.assertIn("(skill: impeccable:polish)", calls)

    def test_busy_shell_and_timeout_are_not_failures(self):
        self.go(START="busy")
        self.assertEqual(self.d.wywolania().count("herdr [agent][start]"), 2)
        self.go(START="timeout")

    def test_failure_closes_the_empty_tab_but_not_one_waiting_for_consent(self):
        self.assertEqual(self.go(START="no such program", check=False).returncode, 3)
        self.assertIn("herdr [tab][close][w1:t9]", self.d.wywolania())
        open(self.d.log, "w").close()
        self.assertEqual(self.go(START="blocked during startup", check=False).returncode, 3)
        self.assertNotIn("[close]", self.d.wywolania())

    def test_wrong_arguments_open_nothing(self):
        for args, env in ((("--model", "--danger"), {}), (("--model", "a b"), {}), (("--about", "--settings=x"), {}), (("--skill", "x;y"), {}), (("--what",), {}), (("--env", "x"), {}),
                          (("--kind", "codex", "--skill", "ux"), {}), (("--layout", "left"), {}), ((), {"HERDR_ENV": ""})):
            self.assertEqual(self.go(*args, check=False, **env).returncode, 2, args)
        self.assertNotRegex(self.d.wywolania(), r"\[(create|split|start)\]")


if __name__ == "__main__":
    unittest.main()
