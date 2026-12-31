# menuo-deck

Lokalna Konsole na Decku startuje w **tmux**. Po TASK-15 (2026-11-04) to jedyna rola komponentu: tmux z `set-clipboard on`
przepuszcza OSC 52 od aplikacji w panelu, więc kopiowanie w herdr (zaznaczenie, „Kopiuj komendę”) trafia do schowka Decka,
a Wklej na klawiaturze ekranowej (Ctrl+Shift+V) ma co wkleić. Szczegóły łańcucha: `konsole-deck/README.md`.

    bash install.sh     # na Decku, jako deck, bez sudo; nowa karta Konsole wczytuje zmiany sama
    bash uninstall.sh   # cofnięcie (Konsole znów bez tmux — sprawdź wtedy schowek, patrz niżej)

**Co było i zniknęło.** Wcześniej komponent miał własne menu pada (popupy tmux pod przytrzymanym A/B/Y z lokalnych list
`komendy/konsole/prompty.tsv`, kopia silnika `tabmenu.py`), przełączanie okien/sesji tmux na L1/R1 i fokus pane z gałki.
Nowy układ pada (TASK-14: L1/R1 = warstwy projekty/okna, R2 = menu z zakładkami w herdr) tego nie obsłuży, a dziennik na
Decku miał 1 wpis, więc zdjęte zamiast przenosić. Akordy `ctrl+alt+…` tmux przepuszcza do panelu bez wiązań
(herdr na VPS przez `ssh` dostaje je sam). Zostaje Wklej na L2 przytrzymane (Ctrl+Shift+V działa wszędzie).

**Tryb (TASK-13).** Gdy istnieje `~/.config/konzoleto/tryb` (`bash install.sh tryb` w korzeniu repo), nowa sesja tmux
zaczyna się od `~/.config/menuo-deck/start.sh`: `lokalnie` = herdr z `~/.local/bin`, `ssh` = `ssh -t konzoleto-host` z herdr na
hoście (ten sam mechanizm co u autora: herdr działa na hoście, `LC_URZADZENIE` z `SetEnv`; `herdr --remote` wymagałby herdr także
na Decku), `brak` = jedno zdanie o akordach bez herdr. Po wyjściu zostajesz w powłoce. **Bez pliku trybu wszystko jak dawniej.**

**Start tmux.** Fish `conf.d/menuo-deck.fish`: interaktywny fish w Konsole, bez `$TMUX` i bez `$SSH_CONNECTION`. `lok`
robi to ręcznie, `MENUO_NO_TMUX=1` wyłącza jednorazowo. Tmux jest uruchamiany **bez `exec`**: po odłączeniu (prefix `d`)
albo gdy padnie, zostajesz w zwykłej powłoce, nie z zamkniętą kartą.

**Dlaczego nie odinstalowano całości:** nie wiadomo, czy Konsole sama przyjmie OSC 52 od herdr. Przed ewentualnym
`uninstall.sh` sprawdź schowek (patrz „schowek” w `konsole-deck/README.md`).

**Niezweryfikowane na żywo po zmianie:** schowek po restarcie sesji tmux (zaznaczenie w herdr → CLIPBOARD na `:1`).
