"""The licence files: the official text is not edited, the notice names no mailbox, the README points at everything.

    python3 -B -m unittest discover -s tests -p 'test_license.py' -v
"""
import hashlib
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# SHA256 of https://polyformproject.org/licenses/noncommercial/1.0.0.txt as downloaded on 2026-12-26
POLYFORM_NONCOMMERCIAL_1_0_0 = "ffcca38841adb694b6f380647e15f17c446a4d1656fed51a1e2041d064c94cc8"


def read(*path, mode="r"):
    with open(os.path.join(ROOT, *path), mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        return f.read()


class Licence(unittest.TestCase):
    def test_licence_is_the_official_text_after_the_required_notice(self):
        notice, blank, text = read("LICENSE", mode="rb").split(b"\n", 2)
        self.assertRegex(notice.decode(), r"^Required Notice: Copyright \d{4} \S.* \(https://github\.com/[\w-]+/konzoleto\)$")
        self.assertNotIn(b"@", notice, "the notice names the account, not a mailbox")
        self.assertEqual(blank, b"")
        self.assertEqual(hashlib.sha256(text).hexdigest(), POLYFORM_NONCOMMERCIAL_1_0_0,
                         "the text of the licence must stay byte for byte what polyformproject.org publishes")
        self.assertTrue(text.startswith(b"# PolyForm Noncommercial License 1.0.0\n"))

    def test_additional_permission_is_separate_and_says_both_things(self):
        text = " ".join(read("ADDITIONAL-PERMISSION.md").split())
        self.assertIn("That license is not changed by this file", text)
        self.assertIn("including paid and commercial work", text)
        self.assertIn("sell konzoleto", text)
        self.assertIn("products or services based on konzoleto", text)
        self.assertIn("it takes nothing away", text)

    def test_contributions_need_the_commercial_grant(self):
        text = " ".join(read("CONTRIBUTING.md").split())
        self.assertIn("is accepted only with the statement below", text)
        self.assertIn("including commercially", text)
        self.assertIn("także komercyjnie", text)

    def test_readme_names_the_licence_and_never_calls_the_project_open_source(self):
        for name, heading in (("README.md", "## Licencja"), ("README.en.md", "## Licence")):
            text = read(name)
            before, section = text.split(heading, 1)
            section = section.split("\n## ", 1)[0].split("<!-- private-only", 1)[0]
            self.assertEqual(before.count("private-only" + ":start"), before.count("private-only" + ":end"),
                             name + ": the section has to reach the public release")
            for needed in ("PolyForm Noncommercial", "](LICENSE)", "](ADDITIONAL-PERMISSION.md)", "](CONTRIBUTING.md)",
                           "konsole-deck/colorschemes/NOTICE.md", "konsole-deck/kxmlgui/NOTICE.md"):
                self.assertIn(needed, section, name)
            self.assertIsNone(re.search(r"open[ -]source|otwart\w+ (oprogramowani|źródł)", text, re.I), name)

    def test_files_from_konsole_have_their_notice_and_licence(self):
        notice = read("konsole-deck", "kxmlgui", "NOTICE.md")
        for name in ("konsoleui.rc", "sessionui.rc", "LICENSE.GPL-2.0"):
            self.assertIn(name, notice)
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "konsole-deck", "kxmlgui", name)), name)
        self.assertIn("GNU GENERAL PUBLIC LICENSE", read("konsole-deck", "kxmlgui", "LICENSE.GPL-2.0"))
        self.assertIn("Version 2, June 1991", read("konsole-deck", "kxmlgui", "LICENSE.GPL-2.0"))


if __name__ == "__main__":
    unittest.main()
