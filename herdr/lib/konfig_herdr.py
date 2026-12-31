#!/usr/bin/env python3
"""Scala padowy fragment konzoleto (herdr/config-pad.toml) z configiem herdr użytkownika — herdr nie ma include.

  konfig_herdr.py scal CONFIG [--fragment PLIK] [--overlay PLIK]… [--bin KATALOG] [--dry-run]   wpisz / odśwież
  konfig_herdr.py usun CONFIG [--fragment PLIK] [--dry-run]                                     usuń to, co wpisał scal
  konfig_herdr.py sprawdz CONFIG [--fragment PLIK] [--overlay PLIK]…                            kod 0 = config aktualny, 1 = trzeba scal

Co robi `scal`:
  1. [[keys.command]] z fragmentu ląduje jako jeden blok między znacznikami MARK_BEGIN / MARK_END na końcu configu
     (stary blok jest zastępowany). Bloki [[keys.command]] spoza znaczników z tym samym `key` co we fragmencie są usuwane
     (migracja configu sprzed konzoleto, brak dubli); usunięte wypisuje na stderr.
  2. Klawisze z [keys] fragmentu dopisuje do tablic wbudowanych akcji w [keys] configu; klawisze użytkownika zostają.
  3. Wynik musi się wczytać jako TOML (tomllib), inaczej nic nie zapisuje. Przed zapisem kopia CONFIG.bak-konzoleto.
`usun` zdejmuje blok i klawisze fragmentu z [keys] (także te, które użytkownik miał sam: są takie same).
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
import sys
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


def fragment(text):
    """(klawisze [keys]: {akcja: [klawisz, …]}, tekst bloków [[keys.command]], zbiór ich `key`)."""
    data = tomllib.loads(text)
    keys = {a: (v if isinstance(v, list) else [v]) for a, v in data.get("keys", {}).items() if a != "command"}
    block_keys = {c["key"] for c in data.get("keys", {}).get("command", [])}
    lines = text.split("\n")
    first = next(i for i, ln in enumerate(lines) if ln.strip() == "[[keys.command]]")
    while first > 0 and lines[first - 1].startswith("#"):
        first -= 1
    return keys, "\n".join(lines[first:]).strip("\n"), block_keys


def sections(lines):
    """[(nagłówek, początek, koniec)]: od nagłówka (z komentarzami tuż nad nim) do początku następnej sekcji."""
    heads = [i for i, ln in enumerate(lines) if ln.startswith("[")]
    out = []
    for n, h in enumerate(heads):
        start = h
        while (start > 0 and lines[start - 1].startswith("#") and lines[start - 1] not in (MARK_BEGIN, MARK_END, OVERLAY_END)
               and not lines[start - 1].startswith(OVERLAY_PREFIX)):
            start -= 1
        end = heads[n + 1] if n + 1 < len(heads) else len(lines)
        while end - 1 > h and (lines[end - 1].startswith("#") or not lines[end - 1].strip()):
            end -= 1
        out.append((lines[h], start, end))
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
    """Usuwa bloki [[keys.command]] o `key` z `keys`; zwraca (tekst, usunięte klawisze)."""
    lines = text.split("\n")
    cut, removed = [], []
    for head, start, end in sections(lines):
        if head.strip() != "[[keys.command]]":
            continue
        body = [ln for ln in lines[start:end] if not ln.startswith("#") and ln.strip() != "[[keys.command]]"]
        try:
            key = tomllib.loads("\n".join(body)).get("key")
        except tomllib.TOMLDecodeError:
            continue
        if key in keys:
            cut.append((start, end))
            removed.append(key)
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


def edit_keys(text, wanted, add):
    """Dopisuje (add=True) albo zdejmuje klawisze `wanted` z akcji w [keys]."""
    lines = text.split("\n")
    try:
        start = lines.index("[keys]")
    except ValueError:
        if not add:
            return text
        insert = next((i for i, ln in enumerate(lines) if ln.startswith("[[keys.command]]") or ln == MARK_BEGIN), len(lines))
        lines[insert:insert] = ["[keys]"] + ["%s = %s" % (a, json.dumps(v, ensure_ascii=False)) for a, v in wanted.items()] + [""]
        return "\n".join(lines)
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("[")), len(lines))
    seen = set()
    for i in range(start + 1, end):
        m = KEY_LINE.match(lines[i])
        if not m or lines[i].lstrip().startswith("#") or m[2] not in wanted:
            continue
        indent, action, eq, rest = m.groups()
        current, comment = split_value(rest)
        if current is None:
            print("konfig_herdr: nie rozumiem wiersza [keys]: %s — pomijam" % lines[i], file=sys.stderr)
            seen.add(action)
            continue
        current = current if isinstance(current, list) else [current]
        if add:
            new = current + [k for k in wanted[action] if k not in current]
        else:
            new = [k for k in current if k not in wanted[action]]
        seen.add(action)
        if new == current:
            continue
        lines[i] = None if not new else "%s%s%s%s%s" % (indent, action, eq, json.dumps(new if len(new) > 1 else new[0], ensure_ascii=False), comment)
    if add:
        missing = ["%s = %s" % (a, json.dumps(v, ensure_ascii=False)) for a, v in wanted.items() if a not in seen]
        last = end                                   # przed pustymi wierszami i komentarzami nad następną sekcją
        while last - 1 > start and (not lines[last - 1].strip() or lines[last - 1].lstrip().startswith("#")):
            last -= 1
        lines[last:last] = missing
    return "\n".join(ln for ln in lines if ln is not None)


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


def main(argv):
    if len(argv) < 2 or argv[0] not in ("scal", "usun", "sprawdz"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    cmd, config = argv[0], os.path.expanduser(argv[1])
    opts = dict(zip(argv[2::1], argv[3::1]))
    frag_path = opts.get("--fragment", FRAGMENT)
    dry = "--dry-run" in argv
    frag_text = open(frag_path, encoding="utf-8").read()
    real = os.path.realpath(config)
    old = open(real, encoding="utf-8").read() if os.path.exists(real) else ""
    overlays = []
    home = os.path.expanduser("~")
    for path in (argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--overlay"):
        label = "~" + path[len(home):] if path.startswith(home + os.sep) else path
        try:
            with open(path, encoding="utf-8") as f:
                candidate = (label, f.read())
            overlay_commands([candidate])                           # a bad overlay must not block the repo's part
            overlays.append(candidate)
        except (OSError, ValueError) as e:
            print("konfig_herdr: overlay skipped: %s" % e, file=sys.stderr)
    try:
        if old.strip():
            tomllib.loads(old)
        if cmd == "usun":
            new, removed = usun(old, frag_text), []
        else:
            new, removed = scal(old, frag_text, opts.get("--bin"), overlays)
    except BrokenMarkers as e:
        print(TXT["untouched"] % (e, real), file=sys.stderr)
        return 3
    except (tomllib.TOMLDecodeError, TypeError, AttributeError, KeyError, StopIteration) as e:
        print(TXT["untouched"] % (TXT["invalid"] % (str(e) or type(e).__name__), real), file=sys.stderr)
        return 3
    if cmd == "sprawdz":
        print("aktualny" if new == old else "do scalenia")
        return 0 if new == old else 1
    for key in removed:
        print("konfig_herdr: blok %s spoza znaczników zastąpiony wersją z config-pad.toml" % key, file=sys.stderr)
    if new == old:
        print("config herdr bez zmian (%s)" % real)
        return 0
    if dry:
        print("[dry-run] config herdr zmieniłby się (%s): %+d wierszy" % (real, new.count("\n") - old.count("\n")))
        return 0
    if old:
        with open(real + ".bak-konzoleto", "w", encoding="utf-8") as f:
            f.write(old)
    os.makedirs(os.path.dirname(real) or ".", exist_ok=True)
    with open(real, "w", encoding="utf-8") as f:
        f.write(new)
    print("config herdr %s (%s; kopia: %s.bak-konzoleto)" % ("zaktualizowany" if cmd == "scal" else "oczyszczony", real, real))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
