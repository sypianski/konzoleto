#!/usr/bin/env python3
"""Scala padowy fragment konzoleto (herdr/config-pad.toml) z configiem herdr użytkownika — herdr nie ma include.

  konfig_herdr.py scal CONFIG [--fragment PLIK] [--overlay PLIK]… [--bin KATALOG] [--dry-run]   wpisz / odśwież
  konfig_herdr.py usun CONFIG [--fragment PLIK] [--dry-run]                                     usuń to, co wpisał scal
  konfig_herdr.py sprawdz CONFIG [--fragment PLIK] [--overlay PLIK]…                            kod 0 = config aktualny, 1 = trzeba scal

Co robi `scal`:
  1. [[keys.command]] z fragmentu ląduje jako jeden blok między znacznikami MARK_BEGIN / MARK_END na końcu configu
     (stary blok jest zastępowany). Bloki [[keys.command]] spoza znaczników z tym samym `key` co we fragmencie są usuwane
     (migracja configu sprzed konzoleto, brak dubli); usunięte wypisuje na stderr, a cudze (nie wołające naszych skryptów)
     zapisuje w CONFIG.konzoleto-replaced, skąd wracają przy `usun`.
  2. Klawisze z [keys] fragmentu dopisuje do tablic wbudowanych akcji w [keys] configu; klawisze użytkownika zostają.
  3. Wynik musi się wczytać jako TOML (tomllib), inaczej nic nie zapisuje. Przed zapisem kopia CONFIG.bak-konzoleto (stan sprzed
     ostatniej zmiany); stan sprzed pierwszego scalenia zostaje na stałe w CONFIG.bak-konzoleto-orig.
`usun` zdejmuje blok i klawisze fragmentu z [keys] (także te, które użytkownik miał sam: są takie same) i przywraca zapisane wiązania.
Symlink configu jest zachowany: zapis idzie do pliku docelowego.

Overlay (--overlay FILE, repeatable; install.sh passes config-pad.toml of <repo>/private and of ~/.config/konzoleto, in this
order): the user's own [[keys.command]] bindings. They land in a second block, between OVERLAY_BEGIN and OVERLAY_END, right
after the repo's block. A later overlay wins over an earlier one on the same `key`, and any overlay wins over the repo's
binding (that command is then left out of the repo's block). An overlay may hold only [[keys.command]]; a file that does
not parse or carries other [keys] entries is skipped with a message. `usun` removes the overlay block as well.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import tomllib

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import konzoleto_sciezki  # noqa: E402

TXT = konzoleto_sciezki.Teksty({
    "markers": ("znaczniki bloku konzoleto są uszkodzone (powinna być jedna para, kończy ją wiersz „%s”); są w wierszach: %s",
                "the markers of the konzoleto block are damaged (there should be one pair, closed by the line “%s”); found in lines: %s"),
    "invalid": ("nie umiem bezpiecznie dopisać do tego pliku: %s", "this file cannot be extended safely: %s"),
    "untouched": ("BŁĄD: %s\n  Plik %s zostaje bez zmian, a skróty pada w herdr nie działają. Popraw go i uruchom instalację ponownie.",
                  "ERROR: %s\n  The file %s is left as it is, and the pad shortcuts in herdr do not work. Fix it and run the installation again."),
    "unreadable": ("nie da się odczytać albo zapisać pliku: %s", "the file cannot be read or written: %s"),
    "odd_line": ("konfig_herdr: nie rozumiem wiersza [keys]: %s — pomijam, ten akord pada nie zadziała",
                 "konfig_herdr: cannot read this [keys] line: %s — skipped, this pad chord will not work"),
    "overlay_skipped": ("konfig_herdr: nakładka pominięta: %s", "konfig_herdr: overlay skipped: %s"),
    "current": ("aktualny", "up to date"),
    "outdated": ("do scalenia", "needs merging"),
    "replaced": ("konfig_herdr: wiązanie %s spoza znaczników zastąpione wersją z konzoleto",
                 "konfig_herdr: the binding of %s outside the markers was replaced by konzoleto's one"),
    "restored": ("konfig_herdr: przywrócone Twoje wiązanie %s", "konfig_herdr: your binding of %s is back"),
    "unchanged": ("config herdr bez zmian (%s)", "herdr config unchanged (%s)"),
    "dry": ("[dry-run] config herdr zmieniłby się (%s): %+d wierszy", "[dry-run] the herdr config would change (%s): %+d lines"),
    "merged": ("config herdr zaktualizowany (%s; kopia: %s.bak-konzoleto)", "herdr config updated (%s; backup: %s.bak-konzoleto)"),
    "cleaned": ("config herdr oczyszczony (%s; kopia: %s.bak-konzoleto)", "herdr config cleaned (%s; backup: %s.bak-konzoleto)"),
})
FRAGMENT = os.path.join(HERE, "..", "config-pad.toml")
MARK_BEGIN = "# >>> konzoleto: ustawienia pada z herdr/config-pad.toml (nie edytuj tu: każda instalacja nadpisuje ten blok)"
MARK_END = "# <<< konzoleto"
BLOCK_PREFIX = "# >>> konzoleto"
OVERLAY_PREFIX = "# >>> konzoleto-overlay"       # the block is found by this prefix, so the wording after it may change
OVERLAY_BEGIN = OVERLAY_PREFIX + ": own key bindings from the overlay's config-pad.toml (do not edit here: every install rewrites this block)"
OVERLAY_END = "# <<< konzoleto-overlay"
DEFAULT_BIN = "$HOME/.local/bin/"
KEY_LINE = re.compile(r"^(\s*)([A-Za-z0-9_]+)(\s*=\s*)(.*)$")
HEADER = re.compile(r"^\s*\[[^\n]*\]\s*(#.*)?$")                             # a candidate; header_lines() decides
KEYS_HEADER = re.compile(r"^\s*\[\s*keys\s*\]\s*(#.*)?$")
COMMAND_HEADER = re.compile(r"^\s*\[\[\s*keys\s*\.\s*command\s*\]\]\s*(#.*)?$")
BACKUP, FIRST_BACKUP, REPLACED = ".bak-konzoleto", ".bak-konzoleto-orig", ".konzoleto-replaced"
SCRIPT_CALL = re.compile(r"/bin/([A-Za-z0-9_-]+)")


def header_lines(lines):
    """Indexes of the table headers, also indented ones and ones with a comment. A line like `["a"]` may as well belong to a
    multi-line array or string: it is a header only when everything since the previous header is complete TOML."""
    heads, since = [], 0
    for i, line in enumerate(lines):
        if not HEADER.match(line):
            continue
        try:
            tomllib.loads("\n".join(lines[since:i]))
        except tomllib.TOMLDecodeError:
            continue
        heads.append(i)
        since = i
    return heads


def fragment(text):
    """(klawisze [keys]: {akcja: [klawisz, …]}, tekst bloków [[keys.command]], zbiór ich `key`)."""
    data = tomllib.loads(text)
    keys = {a: (v if isinstance(v, list) else [v]) for a, v in data.get("keys", {}).items() if a != "command"}
    block_keys = {c["key"] for c in data.get("keys", {}).get("command", [])}
    lines = text.split("\n")
    first = next(i for i in header_lines(lines) if COMMAND_HEADER.match(lines[i]))
    while first > 0 and lines[first - 1].startswith("#"):
        first -= 1
    return keys, "\n".join(lines[first:]).strip("\n"), block_keys


def sections(lines):
    """[(indeks nagłówka, początek, koniec)]: od nagłówka (z komentarzami tuż nad nim) do początku następnej sekcji."""
    heads = header_lines(lines)
    out = []
    for n, h in enumerate(heads):
        start = h
        while (start > 0 and lines[start - 1].startswith("#") and lines[start - 1] not in (MARK_BEGIN, MARK_END, OVERLAY_END)
               and not lines[start - 1].startswith(OVERLAY_PREFIX)):
            start -= 1
        end = heads[n + 1] if n + 1 < len(heads) else len(lines)
        while end - 1 > h and (lines[end - 1].startswith("#") or not lines[end - 1].strip()):
            end -= 1
        out.append((h, start, end))
    return out


class BrokenMarkers(ValueError):
    """Line numbers and the reason are in the message; nothing may be written."""


def marked_block(lines, is_begin, end_mark):
    """(first line, last line) of the one block between the markers, None when there is none."""
    begins = [i for i, ln in enumerate(lines) if is_begin(ln)]
    ends = [i for i, ln in enumerate(lines) if ln.rstrip() == end_mark]
    if not begins and not ends:
        return None
    if len(begins) == 1 and len(ends) == 1 and begins[0] < ends[0]:
        return begins[0], ends[0]
    found = ", ".join("%d: %s" % (i + 1, lines[i].split(":")[0]) for i in sorted(begins + ends))
    raise BrokenMarkers(TXT["markers"] % (end_mark, found))


def drop_block(text):
    """Config bez bloku między znacznikami (bloku z repo i bloku nakładki). Raises BrokenMarkers when a block has no end, no
    start or occurs twice: cutting by such markers would take the user's own settings with it."""
    lines = text.split("\n")
    block = marked_block(lines, lambda ln: ln.startswith(BLOCK_PREFIX) and not ln.startswith(OVERLAY_PREFIX), MARK_END)
    if block:
        lines = lines[:block[0]] + lines[block[1] + 1:]
    block = marked_block(lines, lambda ln: ln.startswith(OVERLAY_PREFIX), OVERLAY_END)
    if block:
        a, b = block
        while a > 0 and not lines[a - 1].strip():                  # the empty line that separated the two blocks
            a -= 1
        lines = lines[:a] + lines[b + 1:]
    return "\n".join(lines)


def overlay_commands(overlays):
    """(text of the [[keys.command]] blocks of all overlays, set of their keys). `overlays` = [(label, text), …] from the
    lowest to the highest priority: a later one wins on the same key. Raises ValueError naming the label of a bad overlay."""
    parts = []                                       # [(label, block text, keys)]
    for label, text in overlays:
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError as e:
            raise ValueError("%s: %s" % (label, e)) from None
        extra = sorted(k for k in data if k != "keys") + sorted("keys." + k for k in data.get("keys", {}) if k != "command")
        if extra:
            raise ValueError("%s: only [[keys.command]] is supported in an overlay (found: %s)" % (label, ", ".join(extra)))
        commands = data.get("keys", {}).get("command", [])
        if not commands:
            continue
        if any("key" not in c for c in commands):
            raise ValueError("%s: a [[keys.command]] block without `key`" % label)
        _, block, keys = fragment(text)
        parts = [(lab, drop_commands(blk, keys)[0], ks - keys) for lab, blk, ks in parts]      # the later overlay wins
        parts.append((label, block, keys))
    parts = [(lab, blk.strip("\n"), ks) for lab, blk, ks in parts if ks]
    return ("\n\n".join("# overlay: %s\n%s" % (lab, blk) for lab, blk, _ in parts),
            set().union(*(ks for _, _, ks in parts)) if parts else set())


def drop_commands(text, keys):
    """Usuwa bloki [[keys.command]] o `key` z `keys`; zwraca (tekst, [(klawisz, tekst bloku)])."""
    lines = text.split("\n")
    cut, removed = [], []
    for head, start, end in sections(lines):
        if not COMMAND_HEADER.match(lines[head]):
            continue
        try:
            key = tomllib.loads("\n".join(lines[head:end]))["keys"]["command"][0].get("key")
        except tomllib.TOMLDecodeError:
            continue
        if key in keys:
            cut.append((start, end))
            removed.append((key, "\n".join(lines[start:end])))
    for start, end in reversed(cut):
        while end < len(lines) and not lines[end].strip():      # pusta linia po bloku też znika
            end += 1
        del lines[start:end]
    return "\n".join(lines), removed


def split_value(rest):
    """(wartość TOML, komentarz na końcu wiersza z wiodącymi spacjami albo "") albo (None, "")."""
    cuts = [i for i, ch in enumerate(rest) if ch == "#"] + [len(rest)]
    for i in cuts:                                   # pierwszy „#”, przed którym stoi poprawna wartość, zaczyna komentarz
        head = rest[:i].rstrip()
        try:
            value = tomllib.loads("v = " + head)["v"]
        except tomllib.TOMLDecodeError:
            continue
        return value, rest[len(head):] if i < len(rest) else ""
    return None, ""


def multi_line_value(lines, first, end):
    """Index of the last line of a value that starts in lines[first] and goes on below, None when it never ends."""
    rest = KEY_LINE.match(lines[first])[4]
    for last in range(first + 1, end):
        rest += "\n" + lines[last]
        try:
            tomllib.loads("v = " + rest)
            return last
        except tomllib.TOMLDecodeError:
            continue
    return None


def edit_multi_line(lines, first, last, wanted, add):
    """New lines of an array written one key per line: the user's lines and comments stay as they are. None = cannot tell how."""
    chunk = lines[first:last + 1]
    current = tomllib.loads("\n".join(chunk))
    (current,) = current.values()
    if not add:
        ours = re.compile(r"^\s*,?\s*(?:%s)\s*,?\s*$" % "|".join(re.escape(json.dumps(k)) for k in wanted))
        new = [ln for ln in chunk if not ours.match(ln)]
    else:
        missing = [k for k in wanted if k not in current]
        if not missing:
            return chunk
        if not chunk[-1].lstrip().startswith("]"):
            return None
        for form in ("  %s,", "  , %s"):                       # the user's last item has a trailing comma, or it does not
            new = chunk[:-1] + [form % json.dumps(k) for k in missing] + chunk[-1:]
            try:
                tomllib.loads("\n".join(new))
                break
            except tomllib.TOMLDecodeError:
                continue
    try:
        tomllib.loads("\n".join(new))
    except tomllib.TOMLDecodeError:
        return None
    return new


def edit_keys(text, wanted, add):
    """Dopisuje (add=True) albo zdejmuje klawisze `wanted` z akcji w [keys]."""
    lines = text.split("\n")
    heads = header_lines(lines)
    start = next((i for i in heads if KEYS_HEADER.match(lines[i])), None)
    if start is None:
        if not add:
            return text
        insert = next((i for i in heads if COMMAND_HEADER.match(lines[i])), len(lines))
        while 0 < insert < len(lines) and lines[insert - 1].startswith("#"):      # the comment above a binding stays with it
            insert -= 1
        lines[insert:insert] = ["[keys]"] + ["%s = %s" % (a, json.dumps(v, ensure_ascii=False)) for a, v in wanted.items()] + [""]
        return "\n".join(lines)
    end = next((i for i in heads if i > start), len(lines))
    seen, out, i = set(), [], start + 1
    while i < end:
        m = KEY_LINE.match(lines[i])
        if not m or m[2] not in wanted:
            out.append(lines[i])
            i += 1
            continue
        indent, action, eq, rest = m.groups()
        seen.add(action)
        current, comment = split_value(rest)
        if current is None:
            last = multi_line_value(lines, i, end)
            new = edit_multi_line(lines, i, last, wanted[action], add) if last is not None else None
            if new is None:
                print(TXT["odd_line"] % lines[i], file=sys.stderr)
                new = lines[i:last + 1] if last is not None else [lines[i]]
            out += new
            i = i + 1 if last is None else last + 1
            continue
        current = current if isinstance(current, list) else [current]
        if add:
            new = current + [k for k in wanted[action] if k not in current]
        else:
            new = [k for k in current if k not in wanted[action]]
        if new == current:
            out.append(lines[i])
        elif new:
            out.append("%s%s%s%s%s" % (indent, action, eq, json.dumps(new if len(new) > 1 else new[0], ensure_ascii=False), comment))
        i += 1
    if add:
        missing = ["%s = %s" % (a, json.dumps(v, ensure_ascii=False)) for a, v in wanted.items() if a not in seen]
        last = len(out)                              # przed pustymi wierszami i komentarzami nad następną sekcją
        while last and (not out[last - 1].strip() or out[last - 1].lstrip().startswith("#")):
            last -= 1
        out[last:last] = missing
    return "\n".join(lines[:start + 1] + out + lines[end:])


def foreign(blocks):
    """The replaced bindings worth giving back at uninstall: not the ones that run a script of this repo (older copies of our
    own blocks, whose scripts disappear together with konzoleto)."""
    ours = set(os.listdir(os.path.join(HERE, "..", "bin")))
    return [(key, block) for key, block in blocks if not ours & set(SCRIPT_CALL.findall(block))]


def restore(text, saved):
    """(text with the saved bindings whose keys are free, their keys)."""
    bound = {c.get("key") for c in tomllib.loads(text).get("keys", {}).get("command", [])}
    lines = saved.split("\n")
    back = []
    for head, start, end in sections(lines):
        key = tomllib.loads("\n".join(lines[head:end]))["keys"]["command"][0].get("key")
        if key not in bound:
            bound.add(key)
            back.append((key, "\n".join(lines[start:end])))
    if not back:
        return text, []
    new = text.rstrip("\n") + "\n\n" + "\n\n".join(block for _, block in back) + "\n"
    tomllib.loads(new)
    return new, [key for key, _ in back]


def write_file(path, text, mode_of=None):
    """Whole or not at all: a full disk or a lost connection must not leave half of the user's config."""
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix="." + os.path.basename(path) + ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if mode_of and os.path.exists(mode_of):
            shutil.copymode(mode_of, tmp)
        else:
            umask = os.umask(0)
            os.umask(umask)
            os.chmod(tmp, 0o666 & ~umask)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def scal(text, frag_text, bindir=None, overlays=()):
    keys, blocks, block_keys = fragment(frag_text)
    own, own_keys = overlay_commands(overlays)
    if own_keys:
        blocks = drop_commands(blocks, own_keys)[0].strip("\n")       # the overlay's binding replaces the repo's one
    if bindir and os.path.normpath(os.path.expandvars(bindir)) != os.path.normpath(os.path.expandvars(DEFAULT_BIN)):
        blocks = blocks.replace(DEFAULT_BIN, bindir.rstrip("/") + "/")
        own = own.replace(DEFAULT_BIN, bindir.rstrip("/") + "/")
    text = drop_block(text)
    text, removed = drop_commands(text, block_keys | own_keys)
    text = edit_keys(text, keys, add=True).rstrip("\n")
    text = (text + "\n\n" if text.strip() else "") + MARK_BEGIN + "\n" + blocks + "\n" + MARK_END + "\n"
    if own:
        text += "\n" + OVERLAY_BEGIN + "\n" + own + "\n" + OVERLAY_END + "\n"
    tomllib.loads(text)
    return text, removed


def usun(text, frag_text):
    keys, _, _ = fragment(frag_text)
    text = edit_keys(drop_block(text), keys, add=False).rstrip("\n") + "\n"
    tomllib.loads(text)
    return text


def run(argv):
    cmd, config = argv[0], os.path.expanduser(argv[1])
    opts = dict(zip(argv[2::1], argv[3::1]))
    frag_path = opts.get("--fragment", FRAGMENT)
    dry = "--dry-run" in argv
    with open(frag_path, encoding="utf-8") as f:
        frag_text = f.read()
    real = os.path.realpath(config)
    old = ""
    if os.path.exists(real):
        with open(real, encoding="utf-8") as f:
            old = f.read()
    overlays = []
    home = os.path.expanduser("~")
    for path in (argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--overlay"):
        label = "~" + path[len(home):] if path.startswith(home + os.sep) else path
        try:
            with open(path, encoding="utf-8") as f:
                candidate = (label, f.read())
            overlay_commands([candidate])                           # a bad overlay must not block the repo's part
            overlays.append(candidate)
        except (OSError, ValueError, TypeError, AttributeError, KeyError, StopIteration) as e:
            print(TXT["overlay_skipped"] % (e if str(e) else "%s: [[keys.command]]" % label), file=sys.stderr)
    if old.strip():
        tomllib.loads(old)
    removed, back = [], []
    store = real + REPLACED
    if cmd == "usun":
        new = usun(old, frag_text)
        if os.path.exists(store):
            with open(store, encoding="utf-8") as f:
                new, back = restore(new, f.read())
    else:
        new, removed = scal(old, frag_text, opts.get("--bin"), overlays)
    if cmd == "sprawdz":
        print(TXT["current"] if new == old else TXT["outdated"])
        return 0 if new == old else 1
    for key, _ in removed:
        print(TXT["replaced"] % key, file=sys.stderr)
    if new == old:
        print(TXT["unchanged"] % real)
        return 0
    if dry:
        print(TXT["dry"] % (real, new.count("\n") - old.count("\n")))
        return 0
    if old:
        write_file(real + BACKUP, old, real)
        if BLOCK_PREFIX not in old and not os.path.exists(real + FIRST_BACKUP):
            write_file(real + FIRST_BACKUP, old, real)
    kept = foreign(removed)
    if kept:                                                        # before the config: a binding must never exist nowhere
        saved = ""
        if os.path.exists(store):
            with open(store, encoding="utf-8") as f:
                saved = drop_commands(f.read(), {key for key, _ in kept})[0].strip("\n")
        write_file(store, (saved + "\n\n" if saved else "") + "\n\n".join(block for _, block in kept) + "\n", real)
    write_file(real, new, real)
    if cmd == "usun" and os.path.exists(store):
        os.unlink(store)
    for key in back:
        print(TXT["restored"] % key)
    print(TXT["merged" if cmd == "scal" else "cleaned"] % (real, real))
    return 0


def main(argv):
    if len(argv) < 2 or argv[0] not in ("scal", "usun", "sprawdz"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    real = os.path.realpath(os.path.expanduser(argv[1]))
    try:
        return run(argv)
    except BrokenMarkers as e:
        reason = str(e)
    except (OSError, UnicodeDecodeError) as e:
        reason = TXT["unreadable"] % e
    except (tomllib.TOMLDecodeError, TypeError, AttributeError, KeyError, StopIteration) as e:
        reason = TXT["invalid"] % (str(e) or type(e).__name__)
    print(TXT["untouched"] % (reason, real), file=sys.stderr)
    return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
