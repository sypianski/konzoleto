#!/usr/bin/env python3
"""Blok konzoleto w ~/.ssh/config (kreator `install.sh polacz`, TASK-13).

  blok_ssh.py wstaw CONFIG PLIK_Z_BLOKIEM   wpisz / podmień blok (na POCZĄTKU pliku: w ssh_config wygrywa pierwsza wartość,
                                            więc wcześniejsze `Host *` nie nadpiszą HostName/User/IdentityFile aliasu)
  blok_ssh.py usun CONFIG                   zdejmij blok
  blok_ssh.py scope CONFIG                  add the closing "Match all" to a block written before 0.9.2

The block ends with "Match all": without it everything below, up to the next Host or Match, would belong to our Host and the
user's own global options (Include, User, IdentityFile) would stop working for all other hosts.

Blok to linie od „# >>> konzoleto” do „# <<< konzoleto” (ten sam wzorzec co blok configu herdr z herdr/config-pad.toml) plus
jedna pusta linia za nim, jeśli dopisał ją ten skrypt. Wszystko poza blokiem zostaje bajt w bajt. Przed zmianą istniejącego
pliku kopia CONFIG.bak-konzoleto (jednorazowa); plik zawsze dostaje prawa 600 (katalog 700). Bez zmian (ten sam blok) = brak zapisu.
Kod wyjścia: 0 = zapisano, 3 = bez zmian, 1 = błąd (np. niedomknięty blok — wtedy nic nie ruszamy).
"""
import os
import sys

POCZ = b"# >>> konzoleto"
KON = b"# <<< konzoleto"


def bez_bloku(dane):
    """Treść bez bloku (i jednej pustej linii tuż za nim)."""
    linie = dane.splitlines(keepends=True)
    out, w_bloku, po_bloku = [], False, False
    for ln in linie:
        if not w_bloku and ln.startswith(POCZ):
            w_bloku = True
            continue
        if w_bloku:
            if ln.startswith(KON):
                w_bloku, po_bloku = False, True
            continue
        if po_bloku:
            po_bloku = False
            if ln.strip() == b"":
                continue
        out.append(ln)
    if w_bloku:
        raise ValueError("niedomknięty blok konzoleto (brak „# <<< konzoleto”)")
    return b"".join(out)


def with_scope(data):
    """The same content with "Match all" as the last line of our block; unchanged when it is there or there is no block."""
    lines = data.splitlines(keepends=True)
    start = next((i for i, ln in enumerate(lines) if ln.startswith(POCZ)), None)
    end = next((i for i, ln in enumerate(lines) if start is not None and i > start and ln.startswith(KON)), None)
    if end is None or lines[end - 1].split() == [b"Match", b"all"]:
        return data
    eol = b"\r\n" if lines[end - 1].endswith(b"\r\n") else b"\n"
    return b"".join(lines[:end] + [b"Match all" + eol] + lines[end:])


def zapisz(sciezka, dane, stare):
    katalog = os.path.dirname(os.path.abspath(sciezka))
    os.makedirs(katalog, mode=0o700, exist_ok=True)
    kopia = sciezka + ".bak-konzoleto"
    if stare is not None and not os.path.exists(kopia):      # the first copy is the file from before konzoleto: keep it
        with os.fdopen(os.open(kopia, os.O_WRONLY | os.O_CREAT, 0o600), "wb") as f:
            f.write(stare)
    sciezka = os.path.realpath(sciezka)                      # a symlinked config stays a symlink
    tmp = sciezka + ".konzoleto-tmp"
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
        f.write(dane)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(tmp, 0o600)
    os.replace(tmp, sciezka)


def main(argv):
    if len(argv) < 3 or argv[1] not in ("wstaw", "usun", "scope") or (argv[1] == "wstaw" and len(argv) < 4):
        print(__doc__.strip().split("\n\n")[1], file=sys.stderr)
        return 2
    cfg = argv[2]
    try:
        with open(cfg, "rb") as f:
            stare = f.read()
    except FileNotFoundError:
        stare = None
    if argv[1] == "scope":
        nowe = with_scope(stare or b"")
        if nowe == (stare or b""):
            return 3
        zapisz(cfg, nowe, stare)
        return 0
    try:
        reszta = bez_bloku(stare or b"")
    except ValueError as e:
        print(f"{cfg}: {e}", file=sys.stderr)
        return 1
    if argv[1] == "wstaw":
        with open(argv[3], "rb") as f:
            blok = f.read()
        if not blok.endswith(b"\n"):
            blok += b"\n"
        if not (blok.startswith(POCZ) and blok.rstrip(b"\n").split(b"\n")[-1].startswith(KON)):
            print("blok musi zaczynać się od „# >>> konzoleto” i kończyć „# <<< konzoleto”", file=sys.stderr)
            return 1
        nowe = blok + (b"\n" + reszta if reszta else b"")
    else:
        if stare is None:
            return 3
        nowe = reszta
    if stare is not None and nowe == stare:
        os.chmod(cfg, 0o600)
        return 3
    zapisz(cfg, nowe, stare)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
