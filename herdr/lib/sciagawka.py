"""Czysta logika ściągawki pada (herdr-sciagawka): tabela, nauka skrótów i podział na zakładki — bez terminala.

Konstytucja UI Decka (repo steamdeck, wspolne/konstytucja-ui.md): §2b (PC-008) — bez przewijania, jedna grupa na zakładkę
(L1/R1), pasek podstaw; §2c (PC-009) — licznik użyć (PROG = 5, maks. 99), stopnie 1–4, opanowane osobno, reset. Wygląd wybrał
user z wariantów na ekranie (24–25 XI 2026; opis w herdr-sciagawka). Testy: tests/test_konzoleto.py, klasa Sciagawka.

Liczniki nie są przechowywane: wylicza je `policz` z dziennika użycia menu (~/.local/share/herdr-menu/usage.tsv), w którym
każdy wpis ma od 24 XI 2026 urządzenie (8. kolumna). Liczą się tylko wpisy z Decka, młodsze niż ostatni reset. Plik stanu
(`sciagawka-nauka.json` obok dziennika) trzyma jedynie czas resetu.
"""
import calendar
import fnmatch
import json
import os
import time

PROG = 5
MAKS = 99
OKNO_S = 3            # ten sam skrót częściej niż co tyle sekund = jedno użycie (autopowtarzanie, trzymany przycisk)
PODSTAWY = "podstawy"  # sekcja paska podstaw (zawsze widoczny, bez licznika)
UKRYTE = "-"           # wiersze tylko do sprawdzenia pokrycia układu (rezerwy)
URZADZENIE = "deck"   # wpisy dziennika z tym przedrostkiem urządzenia się liczą (deck, deck:pion)


class Wiersz(tuple):
    """(sekcja, przycisk, opis, wiązania, licznik) z sciagawka.tsv."""
    __slots__ = ()
    sekcja = property(lambda s: s[0])
    przycisk = property(lambda s: s[1])
    opis = property(lambda s: s[2])
    wiazania = property(lambda s: s[3])
    licznik = property(lambda s: s[4])


def wczytaj(path):
    """Wiersze tabeli w kolejności pliku (komentarze # i puste linie pominięte; brak 5. kolumny = bez licznika)."""
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            p = line.rstrip("\n").split("\t")
            if len(p) < 3:
                continue
            p += [""] * (5 - len(p))
            out.append(Wiersz(p[:5]))
    return out


def tlumaczenia(path):
    """Angielska ściągawka (sciagawka.en.tsv, TASK-22): ({(sekcja, przycisk): (opis, przycisk na ekranie)}, {sekcja: nazwa na ekranie}).
    Klucz = sekcja + przycisk z polskiego pliku (to samo, co kluczuje licznik nauki). Kolumny: sekcja, przycisk, opis, [przycisk
    na ekranie; pusty = bez zmian]. Wiersz „@sekcja<TAB>nazwa po polsku<TAB>nazwa po angielsku” tłumaczy nazwę zakładki.
    Brak pliku albo wiersza = polski tekst (nigdy pusty)."""
    wiersze, sekcje = {}, {}
    try:
        f = open(path, encoding="utf-8")
    except (OSError, TypeError):
        return wiersze, sekcje
    with f:
        for line in f:
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            p = line.rstrip("\n").split("\t")
            if len(p) < 3 or not p[2]:
                continue
            if p[0] == "@sekcja":
                sekcje[p[1]] = p[2]
            else:
                wiersze[(p[0], p[1])] = (p[2], p[3] if len(p) > 3 and p[3] else "")
    return wiersze, sekcje


def przetlumacz(wiersze, tl):
    """Wiersze z opisem (i zapisem przycisku) po angielsku wg `tlumaczenia`; nie ruszają sekcji (klucza zakładki), wiązań
    ani licznika. Ponieważ liczniki nauki są wyliczane z dziennika po wzorcach z kolumny „licznik”, a nie z zapisu przycisku,
    zmiana zapisu przycisku nie zmienia żadnego licznika."""
    return [Wiersz((w.sekcja, tl.get((w.sekcja, w.przycisk), (None, ""))[1] or w.przycisk,
                    tl.get((w.sekcja, w.przycisk), (w.opis,))[0], w.wiazania, w.licznik)) for w in wiersze]


def kategorie_menu(menu_tsv):
    """Kategorie menu pod B (grupy zakładek nieukrytych menu.tsv): herdr-menu-siatka zapisuje wybór jako menu = grupa = kategoria."""
    ukryte, kat = set(), set()
    with open(menu_tsv, encoding="utf-8") as f:
        lines = f.read().split("\n")
    for line in lines:
        if line.startswith("#! ukryte"):
            ukryte = set(line.split()[2:])
    for line in lines:
        p = line.split("\t")
        if line.strip() and not line.startswith("#") and len(p) >= 3 and p[0] not in ukryte:
            kat.add(p[1])
    return kat


def zdarzenia(usage_tsv):
    """[(czas_epoch, menu, grupa, urządzenie)] z dziennika użycia; wiersze bez czasu albo za krótkie odpadają."""
    out = []
    try:
        f = open(usage_tsv, encoding="utf-8")
    except OSError:
        return out
    with f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) < 7:
                continue
            try:
                t = time.mktime(time.strptime(p[0], "%Y-%m-%dT%H:%M:%S"))
            except ValueError:
                continue
            out.append((t, p[1], p[2], p[7] if len(p) > 7 else ""))
    return out


def pasuje(wzorzec, menu, grupa, kategorie=()):
    """Czy wpis dziennika (menu, grupa) to użycie skrótu: `@menu-b` = wybór w menu pod B (menu == grupa == kategoria),
    inaczej wzorzec fnmatch na „menu/grupa” (np. koło/prompty*, narzędzia/*, zdarzenie/nowe-okno)."""
    if wzorzec == "@menu-b":
        return menu == grupa and menu in kategorie
    return fnmatch.fnmatchcase("%s/%s" % (menu, grupa), wzorzec)


def policz(wiersze, zdarz, od=0.0, kategorie=(), okno=OKNO_S, urzadzenie=URZADZENIE):
    """{przycisk: liczba użyć} (maks. MAKS) dla wierszy z licznikiem. Liczą się wpisy z urządzenia `urzadzenie` (przedrostek),
    nie starsze niż `od`; wpisy tego samego skrótu w odstępie krótszym niż `okno` s to jedno użycie."""
    wzorce = [(w.przycisk, w.licznik.split()) for w in wiersze if w.licznik and w.licznik != "-"]
    uzycia, ostatnie = {}, {}
    for t, menu, grupa, dev in sorted(zdarz):
        if t < od or not (dev or "").startswith(urzadzenie):
            continue
        for przycisk, wz in wzorce:
            if any(pasuje(x, menu, grupa, kategorie) for x in wz):
                if t - ostatnie.get(przycisk, -1e18) >= okno:
                    uzycia[przycisk] = min(MAKS, uzycia.get(przycisk, 0) + 1)
                ostatnie[przycisk] = t
    return uzycia


def stopien(n):
    """0 = nieużywany, 1–4 = zielenieje, PROG = opanowany."""
    return max(0, min(PROG, int(n or 0)))


def podstawy(wiersze):
    return [(w.opis, w.przycisk) for w in wiersze if w.sekcja == PODSTAWY]


def pierwszy_przycisk(przycisk):
    """Zapis przycisku na ekranie: tylko pierwszy z kilku („A + →  ·  R5” → „A + →”; wybór usera w selektorze ux2,
    bo zwykłe pady nie mają łopatek). Klucz licznika nauki zostaje pełnym zapisem."""
    return przycisk.split("  ·  ")[0].strip()


def nauka(wiersze, uzycia):
    """(opanowanych, w nauce) wśród wierszy z licznikiem: do stopki."""
    licz = [w for w in wiersze if w.sekcja not in (PODSTAWY, UKRYTE) and w.licznik and w.licznik != "-"]
    n = [(uzycia or {}).get(w.przycisk, 0) for w in licz]
    return sum(1 for x in n if x >= PROG), sum(1 for x in n if 0 < x < PROG)


OPANOWANE = "opanowane"


def zakladki(wiersze, uzycia, wysokosc, dwie_kolumny=False):
    """Zakładki (§2b pkt 3) bez przewijania: [{nazwa, strona, stron, kolumny, pozycje}]. Grupy z tabeli w jej kolejności,
    bez opanowanych; na końcu zakładka „opanowane” (wybór usera w selektorze ux: osobna zakładka), gdy jest choć jeden
    opanowany skrót, z podtytułem grupy nad jej wierszami. Pozycja = ("w", (opis, przycisk, n, licznik?)), ("g", grupa)
    albo ("", None) (pusty wiersz). Za długa grupa (ux2: „dwie kolumny”): najpierw dwie kolumny, gdy `dwie_kolumny`
    (ekran dość szeroki), dopiero potem strony; `wysokosc` = wierszy treści w jednej kolumnie."""
    grupy, kolej, opan = {}, [], {}
    for w in wiersze:
        if w.sekcja in (PODSTAWY, UKRYTE):
            continue
        if w.sekcja not in grupy:
            grupy[w.sekcja] = []
            kolej.append(w.sekcja)
        n = (uzycia or {}).get(w.przycisk, 0)
        licz = bool(w.licznik and w.licznik != "-")
        r = (w.opis, w.przycisk, n, licz)
        (opan.setdefault(w.sekcja, []) if licz and n >= PROG else grupy[w.sekcja]).append(r)
    listy = [(g, [("w", r) for r in grupy[g]]) for g in kolej if grupy[g]]
    if opan:
        poz = []
        for g in kolej:
            if g in opan:
                poz += ([("", None)] if poz else []) + [("g", g)] + [("w", r) for r in opan[g]]
        listy.append(("%s (%d)" % (OPANOWANE, sum(len(v) for v in opan.values())), poz))
    h = max(2, wysokosc)
    out = []
    for nazwa, poz in listy:
        if len(poz) <= h:
            strony, kol = [poz], 1
        else:
            kol = 2 if dwie_kolumny else 1
            na = h * kol
            strony = [poz[i:i + na] for i in range(0, len(poz), na)]
            strony = [s[1:] if s and s[0][0] == "" else s for s in strony]   # strona nie zaczyna się pustym wierszem
        for i, st in enumerate(strony):
            out.append({"nazwa": nazwa, "strona": i + 1, "stron": len(strony), "kolumny": kol if len(st) > h else 1,
                        "pozycje": st})
    return out


# ---- „tu jesteś”: zakładka pasująca do panelu (wybór usera w selektorze ux2) ----
PANEL = {"przewiniety": "widok", "agent": "pisanie", "powloka": "okna i projekty"}
AGENCI = {"claude": "Claude Code", "codex": "Codex"}
# powody „tu jesteś” po angielsku (klucz = polski tekst z zakladka_dla_panelu; „X w panelu” składa się osobno)
POWODY_EN = {"panel przewinięty": "pane scrolled back", "powłoka w panelu": "shell in the pane", " w panelu": " in the pane"}
OPANOWANE_EN = "mastered"


def powod(tekst, lang):
    """Powód „◆ …” na ekranie w danym języku (`tekst` z zakladka_dla_panelu)."""
    if lang != "en":
        return tekst
    if tekst in POWODY_EN:
        return POWODY_EN[tekst]
    return tekst[:-len(" w panelu")] + POWODY_EN[" w panelu"] if tekst.endswith(" w panelu") else tekst


def nazwa_zakladki(nazwa, sekcje, lang="pl"):
    """Nazwa zakładki na ekranie: z tabeli @sekcja (angielski) albo polska; „opanowane (N)” → „mastered (N)”."""
    if lang != "en":
        return nazwa
    if nazwa.startswith(OPANOWANE):
        return OPANOWANE_EN + nazwa[len(OPANOWANE):]
    return sekcje.get(nazwa, nazwa)


def zakladka_dla_panelu(pane, nazwy):
    """(nazwa zakładki, powód) dla panelu z `herdr pane current` (.result.pane) albo (None, ""): panel przewinięty → widok,
    agent w panelu → pisanie, zwykła powłoka → okna i projekty. Zakładka musi istnieć w `nazwy`."""
    if not isinstance(pane, dict):
        return None, ""
    if ((pane.get("scroll") or {}).get("offset_from_bottom") or 0) > 0:
        wynik = PANEL["przewiniety"], "panel przewinięty"
    elif pane.get("agent"):
        wynik = PANEL["agent"], AGENCI.get(pane["agent"], str(pane["agent"])) + " w panelu"
    else:
        wynik = PANEL["powloka"], "powłoka w panelu"
    return wynik if wynik[0] in nazwy else (None, "")


# ---- stan nauki (czas resetu) ----
def plik_stanu(usage_tsv):
    return os.path.join(os.path.dirname(usage_tsv), "sciagawka-nauka.json")


def od_kiedy(stan):
    """Czas ostatniego resetu nauki (epoch) albo 0, gdy resetu nie było lub plik jest zły."""
    try:
        with open(stan, encoding="utf-8") as f:
            return float(calendar.timegm(time.strptime(json.load(f)["od"], "%Y-%m-%dT%H:%M:%SZ")))
    except (OSError, ValueError, KeyError, TypeError):
        return 0.0


def wyzeruj(stan, teraz=None):
    """Reset nauki (§2c pkt 6): od teraz liczniki startują od zera. Zwraca nowy czas albo None, gdy zapis się nie udał."""
    teraz = time.time() if teraz is None else teraz
    try:
        os.makedirs(os.path.dirname(stan), exist_ok=True)
        with open(stan, "w", encoding="utf-8") as f:
            json.dump({"od": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(teraz))}, f)
        return float(int(teraz))
    except OSError:
        return None
