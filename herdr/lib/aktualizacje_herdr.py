#!/usr/bin/env python3
"""Wyłącza w configu herdr sprawdzanie nowszych wersji, żeby przypięta wersja (herdr/HERDR_PRZYPIETY) nie podpowiadała
aktualizacji — `install.sh herdr-lokalnie` (TASK-13/14).

  aktualizacje_herdr.py wylacz CONFIG [--dry-run]   dopisz `version_check = false` w [update] (z linią-znacznikiem)
  aktualizacje_herdr.py przywroc CONFIG [--dry-run] usuń to, co dopisało `wylacz`

herdr (0.9.5) ma w [update] klucz `version_check` (sprawdzanie herdr.dev w tle) i `channel`; sam z siebie się nie
aktualizuje (robi to tylko `herdr update`). Zasady:
  - [update] z własnym `version_check` użytkownika: nic nie zmieniamy (decyzja użytkownika wygrywa), kod 10;
  - [update] bez `version_check`: linia znacznika + `version_check = false` zaraz pod nagłówkiem;
  - brak [update]: nowa sekcja PRZED pierwszą tabelą configu (klucze najwyższego poziomu zostają nad nią, a koniec pliku
    z blokiem `# >>> konzoleto` z konfig_herdr.py zostaje nietknięty).
Wynik musi się wczytać jako TOML, inaczej nic nie zapisujemy (kod 1). Zapis przez otwarcie pliku (symlink configu zostaje).
Kody: 0 = zrobione albo nic do zrobienia, 10 = ustawienie użytkownika zostawione, 1 = błąd. Komunikaty po polsku i angielsku
wypisuje wołający skrypt (wspolne/tryb.sh), więc tu stdout jest pusty.
"""
import os
import re
import sys
import tomllib

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import konfig_herdr  # noqa: E402  (table headers, atomic write)

ZNACZNIK = "# konzoleto: przypięta wersja herdr (install.sh herdr-lokalnie) — bez sprawdzania nowszych"
LINIA = "version_check = false"


def wylacz(tekst):
    """(nowy tekst, komunikat); nowy tekst None = bez zmian."""
    if ZNACZNIK in tekst:
        return None, 0
    dane = tomllib.loads(tekst) if tekst.strip() else {}
    if "version_check" in dane.get("update", {}):
        return None, 10
    linie = tekst.split("\n")
    if "update" in dane:
        i = next(n for n, l in enumerate(linie) if re.match(r"\s*\[\s*update\s*\]", l))
        linie[i + 1:i + 1] = [ZNACZNIK, LINIA]
    else:
        i = next(iter(konfig_herdr.header_lines(linie)), None)
        nowe = [ZNACZNIK, "[update]", LINIA, ""]
        if i is None:
            if linie and linie[-1] == "":
                linie.pop()
            linie += ([""] if any(l.strip() for l in linie) else []) + nowe
        else:
            linie[i:i] = nowe
    wynik = "\n".join(linie)
    tomllib.loads(wynik)
    return wynik, 0


def przywroc(tekst):
    if ZNACZNIK not in tekst:
        return None, 0
    linie = tekst.split("\n")
    i = linie.index(ZNACZNIK)
    if linie[i + 1:i + 2] == ["[update]"]:   # sekcja nasza: znacznik, nagłówek, linia, pusta linia
        koniec = i + 3
        if linie[koniec:koniec + 1] == [""]:
            koniec += 1
        dane_reszta = linie[i + 3:]
        # gdy użytkownik dopisał coś do naszej sekcji, zostawiamy nagłówek
        kolejne = []
        for l in dane_reszta:
            if l.startswith("["):
                break
            kolejne.append(l)
        if any(l.strip() and not l.startswith("#") for l in kolejne):
            del linie[i + 2]
            del linie[i]
        else:
            del linie[i:koniec]
    else:
        del linie[i:i + 2]
    wynik = "\n".join(linie)
    tomllib.loads(wynik)
    return wynik, 0


def main(argv):
    if len(argv) < 3 or argv[1] not in ("wylacz", "przywroc"):
        print(__doc__.strip().split("\n\n")[1], file=sys.stderr)
        return 2
    akcja, cfg, dry = argv[1], argv[2], "--dry-run" in argv[3:]
    try:
        with open(cfg, encoding="utf-8") as f:
            tekst = f.read()
    except FileNotFoundError:
        if akcja == "przywroc":
            return 0
        tekst = ""
    try:
        nowy, kod = (wylacz if akcja == "wylacz" else przywroc)(tekst)
    except (tomllib.TOMLDecodeError, StopIteration, TypeError) as e:      # not TOML, or [update] written in an unusual way
        print("herdr config: TOML: %s" % (str(e) or "[update]"), file=sys.stderr)
        return 1
    if nowy is not None and not dry:
        real = os.path.realpath(cfg)
        konfig_herdr.write_file(real, nowy, real)
    return kod


if __name__ == "__main__":
    sys.exit(main(sys.argv))
