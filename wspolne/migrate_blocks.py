#!/usr/bin/env python3
"""Renames the blocks konzoleto wrote under its former name (konsoleto, until 0.8.x) in a config file it shares with the user.

  migrate_blocks.py herdr CONFIG    the marker lines of the herdr config (both blocks: ours and the overlay's)
  migrate_blocks.py ssh CONFIG      the marker lines in ~/.ssh/config, and the alias: "Host konsoleto-host" becomes
                                    "Host konzoleto-host konsoleto-host", so commands with the old alias keep working

Only marker lines and the Host line inside our own block change; everything else stays byte for byte. When the file already
has the block under the new name, the old one is a leftover (e.g. a config brought back from a backup) and is removed, so
there are never two. Before the change the file is copied to CONFIG.bak-konzoleto. A symlinked config stays a symlink.
Exit code: 0 = changed, 3 = nothing to do, 1 = error (an old block without its end; the file is left alone).
"""
import os
import re
import shutil
import sys

START = re.compile(rb"^# >>> konsoleto(-overlay)?(?![A-Za-z0-9-])")
HOST = re.compile(rb"^(\s*Host\s+)konsoleto-host[ \t]*(\r?\n?)$", re.IGNORECASE)


def migrate(data, kind):
    """The content with the blocks renamed; raises ValueError for a block that is not closed."""
    lines = data.splitlines(keepends=True)
    out, i = [], 0
    while i < len(lines):
        m = START.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        suffix = m[1] or b""
        end = next((j for j in range(i + 1, len(lines)) if lines[j].rstrip() == b"# <<< konsoleto" + suffix), None)
        if end is None:
            raise ValueError("block without its end: %s" % lines[i].decode("utf-8", "replace").strip())
        new_start = re.compile(rb"^# >>> konzoleto" + suffix + rb"(?![A-Za-z0-9-])")
        if any(new_start.match(ln) for ln in lines) or any(new_start.match(ln) for ln in out):
            i = end + 1
            if i < len(lines) and not lines[i].strip():          # the empty line that separated the block
                i += 1
            continue
        for ln in lines[i:end + 1]:
            if ln is lines[i] or ln is lines[end]:
                ln = ln.replace(b"konsoleto", b"konzoleto", 1)
            elif kind == "ssh":
                ln = HOST.sub(rb"\g<1>konzoleto-host konsoleto-host\g<2>", ln)
            out.append(ln)
        i = end + 1
    return b"".join(out)


def main(argv):
    if len(argv) != 3 or argv[1] not in ("herdr", "ssh"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    path = os.path.realpath(argv[2])
    try:
        with open(path, "rb") as f:
            old = f.read()
        new = migrate(old, argv[1])
    except FileNotFoundError:
        return 3
    except (OSError, ValueError) as e:
        print("%s: %s" % (argv[2], e), file=sys.stderr)
        return 1
    if new == old:
        return 3
    shutil.copy2(path, path + ".bak-konzoleto")                  # keeps the mode (600 for the ssh config)
    tmp = path + ".konzoleto-tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(new)
    shutil.copymode(path, tmp)
    os.replace(tmp, path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
