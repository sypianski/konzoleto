#!/usr/bin/env python3
"""Moves the width of the herdr sidebar by some columns: sidebar_width.py CONFIG +3|-3 (called by herdr-sidebar-krok).

The width lives only in the config, so the three lines sidebar_width / _min_width / _max_width of [ui] get the same value
(min = max switches off the automatic scaling); missing lines are added. Exit code: 0 = changed, 10 = already at the limit,
1 = the file cannot be changed (one sentence on stderr, the file stays as it was).
"""
import os
import re
import sys
import tomllib

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import konfig_herdr  # noqa: E402  (table headers, atomic write)

MIN, MAX = 12, 70            # below 12 columns herdr drops the tokens and only the state dot is left
DEFAULT = 26                 # herdr's own default
NAMES = ("sidebar_width", "sidebar_min_width", "sidebar_max_width")
UI_HEADER = re.compile(r"^\s*\[\s*ui\s*\]\s*(#.*)?$")


def resize(text, step):
    """New text, or None when the width is already at the limit."""
    width = tomllib.loads(text).get("ui", {}).get("sidebar_width", DEFAULT)
    new = max(MIN, min(MAX, width + step))
    if new == width:
        return None
    lines = text.split("\n")
    heads = konfig_herdr.header_lines(lines)
    start = next((i for i in heads if UI_HEADER.match(lines[i])), None)
    if start is None:
        start = heads[0] if heads else len(lines)
        lines[start:start] = ["[ui]", ""]
        heads = konfig_herdr.header_lines(lines)
    end = next((i for i in heads if i > start), len(lines))
    missing = []
    for name in NAMES:
        found = next((i for i in range(start + 1, end) if re.match(r"\s*%s\s*=" % name, lines[i])), None)
        if found is None:
            missing.append("%s = %d" % (name, new))
        else:
            lines[found] = re.sub(r"=\s*[0-9]+", "= %d" % new, lines[found], count=1)
    lines[start + 1:start + 1] = missing
    result = "\n".join(lines)
    ui = tomllib.loads(result)["ui"]
    if any(ui[name] != new for name in NAMES):
        raise ValueError("[ui] sidebar_width")
    return result


def main(argv):
    path = os.path.realpath(argv[1])
    try:
        text = ""
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                text = f.read()
        new = resize(text, int(argv[2]))
        if new is None:
            return 10
        konfig_herdr.write_file(path, new, path)
    except (OSError, ValueError, TypeError, AttributeError, KeyError) as e:
        print("herdr-sidebar-krok: %s: %s" % (path, e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
