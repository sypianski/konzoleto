"""herdr-start-agent: which agents are listed, and where the chosen command is typed.

    python3 -B -m unittest discover -s tests -p 'test_start_agent.py' -v

The programs are stubs in a temporary HOME, herdr is a stub that answers from files and writes down what it was asked,
the picker is a stub that prints a prepared answer. Nothing talks to a running herdr and no agent is started.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import test_konzoleto as tk

SCRIPT = os.path.join(tk.HERDR, "bin", "herdr-start-agent")
FAKE_HERDR = """#!%s -I
import json, os, sys
a = sys.argv[1:]
home = os.environ["HOME"]
with open(home + "/calls", "a") as f:
    f.write(json.dumps(a) + "\\n")
try:
    print(open(home + "/answers/" + "-".join(a[:2])).read())
except OSError:
    sys.exit(1 if a[1] not in ("send-text", "send-keys") else 0)
""" % sys.executable


class StartAgent(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home)
        # the PATH of the login shell must not bring in programs of this machine
        self.program("shell", 'printf "\\n%s" "$LOGIN_PATH"')
        self.program("pick", 'cat "$1" >"$HOME/list"; [ -z "$PICK" ] || echo "$PICK"')
        self.write("bin/herdr", FAKE_HERDR, 0o755)
        for tool in ("bash", "sh", "cat", "readlink", "dirname", "jq", "grep", "head", "sed"):
            os.symlink(shutil.which(tool), os.path.join(self.home, "bin", tool))
        self.env = {"HOME": self.home, "PATH": self.path("bin"), "SHELL": self.path("shell"), "KONZOLETO_LANG": "en",
                    "HERDR_BIN_PATH": self.path("bin/herdr"), "HERDR_WYBIERAK": self.path("pick"),
                    "HERDR_ACTIVE_PANE_ID": "w1:p1", "KONZOLETO_PRIVATE_DIR": tk.NO_OVERLAY}
        self.answer("pane-current", {"pane": {"workspace_id": "w1", "cwd": "/work/dir"}})
        self.answer("tab-create", {"root_pane": {"pane_id": "w1:p9"}})
        self.shell_in_front()

    def path(self, rel):
        return os.path.join(self.home, rel)

    def write(self, rel, text, mode=0o644):
        os.makedirs(os.path.dirname(self.path(rel)), exist_ok=True)
        with open(self.path(rel), "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(self.path(rel), mode)

    def program(self, rel, body=":"):
        self.write(rel, "#!/bin/sh\n%s\n" % body, 0o755)

    def answer(self, name, result):
        self.write("answers/" + name, json.dumps({"result": result}))

    def shell_in_front(self, argv=("/bin/bash",), name="bash", pid=10, group=10):
        self.answer("pane-process-info", {"process_info": {
            "shell_pid": 10, "foreground_process_group_id": group,
            "foreground_processes": [{"argv": list(argv), "name": name, "pid": pid}]}})

    def run_script(self, pick="", **env):
        self.output = subprocess.run([sys.executable, "-B", SCRIPT], env={**self.env, "PICK": pick, **env}, text=True,
                                     capture_output=True, stdin=subprocess.DEVNULL, start_new_session=True)
        return self.output.returncode

    def listed(self):
        """[(agent, [commands])] as the picker got them."""
        out = []
        with open(self.path("list"), encoding="utf-8") as f:
            for line in f:
                cols = line.rstrip("\n").split("\t")
                out.append((cols[1], [])) if cols[0] == "#=" else out[-1][1].append(cols[3])
        return out

    def calls(self, *start):
        with open(self.path("calls"), encoding="utf-8") as f:
            return [c for c in map(json.loads, f) if c[:len(start)] == list(start)]

    def test_only_installed_agents_with_their_commands(self):
        self.program("bin/claude")
        self.program("login/agy")
        self.assertEqual(self.run_script(LOGIN_PATH=self.path("login")), 0)
        self.assertEqual(self.listed(), [("Claude Code", ["claude", "claude --continue", "claude --resume"]),
                                         ("Antigravity", ["agy", "agy --continue"])])
        self.assertFalse(os.path.exists(self.path("calls")), "nothing chosen, nothing asked of herdr")

    def test_program_outside_of_path_gets_its_full_path(self):
        self.program(".npm-global/bin/codex")
        self.run_script()
        full = self.path(".npm-global/bin/codex")
        self.assertIn(("Codex", [full, full + " resume --last", full + " resume"]), self.listed())

    def test_own_list_replaces_the_default(self):
        self.program("bin/claude")
        self.program("bin/mine")
        self.write(".config/konzoleto/agents.tsv", "# comment\nMine\tmine\tmine --chat\t\tmine --pick\nBroken\tmine\n")
        self.run_script()
        self.assertEqual(self.listed(), [("Mine", ["mine --chat", "mine --pick"])])

    def test_idle_shell_gets_the_command(self):
        self.program("bin/claude")
        self.assertEqual(self.run_script(pick="1"), 0)
        self.assertEqual(self.output.stderr, "")
        self.assertEqual(self.calls("pane", "send-text"), [["pane", "send-text", "w1:p1", "\x05\x15claude --continue"]])
        self.assertEqual(self.calls("pane", "send-keys"), [["pane", "send-keys", "w1:p1", "Enter"]])
        self.assertEqual(self.calls("tab"), [])

    def test_anything_else_in_the_pane_means_a_new_window(self):
        self.program("bin/claude")

        def agent():
            self.answer("pane-current", {"pane": {"workspace_id": "w1", "cwd": "/work/dir", "agent": "claude"}})

        cases = {"agent": agent,
                 "program in front": lambda: self.shell_in_front(("vim",), "vim", 11, 11),
                 "shell runs a script": lambda: self.shell_in_front(("/bin/bash", "backup.sh")),
                 "shell runs a command": lambda: self.shell_in_front(("/bin/bash", "-c", "read x")),
                 "nested shell": lambda: self.shell_in_front(pid=11, group=11),
                 "no answer": lambda: os.remove(self.path("answers/pane-process-info"))}
        for name, prepare in cases.items():
            with self.subTest(name):
                self.shell_in_front()
                self.answer("pane-current", {"pane": {"workspace_id": "w1", "cwd": "/work/dir"}})
                prepare()
                if os.path.exists(self.path("calls")):
                    os.remove(self.path("calls"))
                self.assertEqual(self.run_script(pick="0"), 0)
                self.assertEqual(self.calls("tab"), [["tab", "create", "--workspace", "w1", "--cwd", "/work/dir", "--focus"]])
                self.assertEqual(self.calls("pane", "send-text"), [["pane", "send-text", "w1:p9", "claude"]])

    def test_new_window_opens_in_the_project(self):
        self.program("bin/claude")
        os.makedirs(self.path("project"))
        self.write(".config/herdr/plugins/config/cloudmanic.herdr-plus/projects/p.toml",
                   'name = "proj"\nworking_dir = "%s"\n' % self.path("project"))
        self.answer("workspace-get", {"workspace": {"label": "proj"}})
        self.shell_in_front(("vim",), "vim", 11, 11)
        self.run_script(pick="0")
        self.assertIn(self.path("project"), self.calls("tab")[0])

    def test_environment_of_a_new_window_from_the_hook(self):
        self.program("bin/claude")
        self.program(".config/konzoleto/hooks/window-env", "echo NO_MENU=1; echo garbage; echo 'A=b c'")
        self.shell_in_front(("vim",), "vim", 11, 11)
        self.run_script(pick="0")
        self.assertEqual(self.calls("tab")[0][-5:], ["--env", "NO_MENU=1", "--env", "A=b c", "--focus"])

    def test_no_window_means_nothing_is_typed(self):
        self.program("bin/claude")
        self.shell_in_front(("vim",), "vim", 11, 11)
        os.remove(self.path("answers/tab-create"))
        self.assertEqual(self.run_script(pick="0"), 1)
        self.assertEqual(self.calls("pane", "send-text"), [])
        self.assertIn("Could not open", self.output.stderr)

    def test_nothing_installed_says_what_to_do(self):
        self.write("agents.tsv", "Ghost\tno-such-agent\tno-such-agent\n")
        for lang, text in (("en", "No AI agent found"), ("pl", "Nie znalazłem żadnego agenta")):
            self.assertEqual(self.run_script(KONZOLETO_LANG=lang, HERDR_AGENTS_TSV=self.path("agents.tsv")), 1)
            self.assertIn(text, self.output.stdout)
            self.assertIn("no-such-agent", self.output.stdout)
        self.assertFalse(os.path.exists(self.path("list")), "the picker must not open with an empty list")

    def test_default_list_is_well_formed(self):
        with open(os.path.join(tk.HERDR, "agents.tsv"), encoding="utf-8") as f:
            rows = [line.rstrip("\n").split("\t") for line in f if not line.startswith("#")]
        self.assertGreaterEqual(len(rows), 6)
        for row in rows:
            self.assertEqual(len(row), 5, row)
            for command in filter(None, row[2:]):
                self.assertEqual(command.split()[0], row[1], "the first word of a command is the program")


if __name__ == "__main__":
    unittest.main()
