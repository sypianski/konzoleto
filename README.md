# konzoleto

English: [README.en.md](README.en.md)

Konsola na Steam Decku obsługiwana padem: Konsole na pełnym ekranie, układy przycisków Steam Input i wszystkie menu
kontekstowe (menu pod B, koła na gałkach, lista „narzędzia” pod L3, wybieraki projektów i zadań).


## Jak to działa

```
 Steam Deck                                         maszyna z herdr (ten Deck, Twój host albo VPS autora)
┌───────────────────────────────┐   ssh            ┌─────────────────────────────────────────┐
│ pad ─ Steam Input ─▶ akordy   │ ───────────────▶ │ herdr (config.toml wiąże akordy z       │
│      klawiszy (ctrl+alt+…, F) │                  │ popupami) ─▶ herdr/bin/herdr-*          │
│ Konsole (pełny ekran) + tmux  │ ◀── schowek OSC52│        lista pozycji: herdr/menu.tsv    │
└───────────────────────────────┘                  └─────────────────────────────────────────┘
        konsole-deck/  menuo-deck/                              herdr/
```

Pad nie wysyła poleceń, tylko **klawisze**. Steam Input zamienia przyciski na akordy (np. przytrzymane B → `ctrl+alt+d`),
herdr wiąże je z popupami, a popup to jeden ze skryptów `herdr-*`. Dzięki temu wszystko działa przez zwykłe ssh — albo bez
ssh, gdy herdr działa na samym Decku (patrz niżej). Autor trzyma herdr na VPS i łączy się z nim ręcznie z tmux w Konsole.

## Pierwsze uruchomienie: skąd bierze się host

Konsole i układ pada potrzebują herdr: bez niego akordy pada nie mają czego wywołać. Są dwie drogi; wybierasz jedną
w pytaniu `install.sh deck` (Enter = herdr na tym Decku, instalowany od razu) albo później poleceniem
`bash install.sh tryb` (w klonie, na Decku zwykle `~/src/konzoleto`), które pokazuje stan i pyta, a z argumentem
(`lokalnie`, `ssh`, `brak`) od razu robi swoje. Wybór leży w `~/.config/konzoleto/tryb`; bez tego pliku Konsole zachowuje się
jak dotąd (tmux „lokalnie”, połączenie z hostem robisz sam), a `install.sh deck`
bez terminala tylko podpowiada `install.sh tryb` (z `KONZOLETO_HERDR=1` instaluje herdr bez pytania, z `0` pomija ten krok).
`install.sh deck --uninstall` usuwa też herdr wgrany przez konzoleto.

- **A. herdr na Decku** — `bash install.sh tryb lokalnie` (albo samo `bash install.sh herdr-lokalnie`). Instalator **za
  Twoją zgodą** (pytanie y/N albo `KONZOLETO_HERDR=1`) pobiera z oficjalnego wydania herdr (`github.com/herdrdev/herdr`,
  Apache-2.0) wersję przypiętą w `herdr/HERDR_PRZYPIETY`, **sprawdza sumę SHA256 przed instalacją** (zła suma albo jej brak =
  odmowa, nic się nie instaluje), kopiuje plik do `~/.local/bin/herdr` (poprzedni do kopii), wyłącza w configu herdr
  sprawdzanie nowszych wersji i robi `install.sh host` (skrypty `herdr-*`, padowa część configu). Menu startuje z domyślnej
  listy z repo; własną trzymasz w `~/.config/konzoleto/menu.tsv` (sekcja „Własne modyfikacje i aktualizacje”). Nowa karta
  Konsole startuje herdr.
  Cofnięcie: `bash install.sh herdr-lokalnie --uninstall`.
- **B. herdr na własnej maszynie** — `bash install.sh tryb ssh` (albo `bash install.sh polacz`). Kreator pyta o adres hosta i
  użytkownika, a każdy krok najpierw pokazuje: używa klucza `~/.ssh/konzoleto_ed25519` albo (za zgodą) istniejącego
  `~/.ssh/id_ed25519`, albo tworzy nowy dedykowany klucz (istniejących nie nadpisuje; hasło klucza — Twój wybór), dopisuje na
  początku `~/.ssh/config` blok `# >>> konzoleto` … `# <<< konzoleto` z aliasem `konzoleto-host` (`SetEnv LC_URZADZENIE=deck`,
  reszta pliku bez zmian, kopia `config.bak-konzoleto`), wypisuje klucz publiczny i polecenie `ssh-copy-id` (uruchamia je tylko
  na Twoje „y”) i sprawdza połączenie (`BatchMode`, krótki limit czasu) oraz to, czy na hoście jest herdr. W sieci Tailscale
  `HostName` może być adresem z tailnetu (konzoleto niczego tu nie instaluje). Nowa karta Konsole robi `ssh -t konzoleto-host`
  i startuje herdr na hoście. Na hoście potrzebny jest herdr i skrypty: tam `bash install.sh herdr-lokalnie` (Linux x86_64) albo
  własny herdr i `bash install.sh host`. Cofnięcie bloku: `bash install.sh polacz --usun`.
- `bash install.sh tryb brak` — bez herdr: Konsole startuje zwykły tmux i jednym zdaniem przypomina, że akordy pada bez herdr
  nie działają. `bash install.sh tryb --usun` wraca do zachowania domyślnego.

**Agent AI.** herdr uruchamia w panelach agenta (np. Claude Code, polecenie `claude`, albo inny agent w PATH). konzoleto go nie
instaluje i nie loguje: zrób to sam na maszynie, na której działa herdr. `bash install.sh doctor` pokazuje tryb, osiągalność
hosta (tryb ssh), wersję lokalnego herdr względem przypiętej i to, czy `claude` jest w PATH (tryb lokalnie).

Agenta uruchomisz bez klawiatury: **R1 + Y** albo „Uruchom agenta” w menu pod B pokazuje zainstalowanych agentów (Claude Code,
Codex, Antigravity, Gemini CLI, Kimi Code, OpenCode) i dla każdego nową rozmowę oraz, gdy program to umie, kontynuację ostatniej
i wybór z listy. Agent startuje w bieżącym panelu, gdy stoi w nim pusta powłoka, a w innym wypadku w nowym oknie projektu.

**Kolejka poleceń.** Polecenie, które wymaga Ciebie (hasło do `sudo`, logowanie), agent odkłada przez
`herdr-queue add "opis" plik.sh` (albo `-` i treść na wejściu). Ty otwierasz kolejkę przez **R1 + L3** albo „Polecenia do uruchomienia” w menu
pod B, czytasz całą treść i zatwierdzasz ją przyciskiem A, dostępnym dopiero po dojściu do końca. Polecenie rusza w nowym oknie z prawdziwym
terminalem, w katalogu, z którego je dodano; X usuwa je z kolejki. Kilka zaznaczonych idzie po kolei i staje na pierwszym błędzie, a nieudane
zostaje w kolejce. Uruchamia się dokładnie zatwierdzona treść; tekst ze znakami niewidocznymi albo zmieniającymi kierunek pisma jest odrzucany
przy dodawaniu. Kolejka nie jest piaskownicą: zatwierdzone polecenie ma Twoje uprawnienia, a agent, któremu pozwalasz uruchamiać polecenia,
może to zrobić i bez niej. Dane: `~/.local/share/konzoleto/queue/`.

Claude Code zna kolejkę dzięki skillowi `queue` (niżej, „Skille”). Innemu agentowi wpisz do `AGENTS.md`:

```markdown
When a command needs me in person (sudo, a password, a login), do not ask me to paste it. Queue it:
`~/.local/bin/herdr-queue add "<what it does and what it costs, one sentence>" - <<'EOF'` … `EOF`.
It runs only after I approve it, so do not say it is done. No secrets in the text.
```

## Układ repo

| Katalog | Gdzie działa | Co zawiera |
|---|---|---|
| `konsole-deck/` | Deck | profil Konsole, schematy kolorów, paski ukryte przez `kxmlgui`, reguła KWin, **układy Steam Input** (`steam-input/`: generatory `gen*.py`, `apply_neptune.py`, gotowe `controller_*_konsole.vdf` dla Decka, DualSense, Xbox, Switch Pro, 8BitDo). Opis przycisków: [`konsole-deck/README.md`](konsole-deck/README.md) |
| `menuo-deck/` | Deck | tmux ze `set-clipboard on`, żeby zaznaczenie w herdr trafiało do schowka Decka; `start.sh` startuje herdr lokalnie albo przez ssh, gdy wybrano tryb |
| `herdr/` | maszyna z herdr | skrypty w `herdr/bin/` (`herdr-*`: menu, koła, wybieraki, ściągawka skrótów pada, wysyłka linków i plików na Decka), `config-pad.toml` (akordy pada dla herdr) i **domyślne dane**: `menu.tsv` + `menu.en.tsv` (pozycje menu i kół, po polsku i angielsku), `menu-ikony.tsv`, `skroty.tsv` + `skroty.en.tsv` (prompty pod akordami), `kimi-mapa.tsv`, `agents.tsv` (agenci AI do uruchomienia), `project-categories.tsv` (kategorie kreatora projektów), `profile-urzadzen.tsv`, `urzadzenia.przyklad.tsv` (przykład tabeli adresów urządzeń), `sciagawka.tsv` + `sciagawka.en.tsv` (treść ściągawki pod przytrzymanym ≡), `lib/` (rozwiązywanie ścieżek, scalanie configu) |
| `wspolne/` | Deck / host | `tryb.sh` (`install.sh tryb`, `herdr-lokalnie`, `polacz`: skąd herdr; `blok_ssh.py` = blok w `~/.ssh/config`), `kopia.sh` (instalacja z kopią zapasową i deinstalacją), `zaleznosci.sh` (sprawdzenie zależności), `doctor.sh` (`install.sh doctor`: diagnostyka i raport do zgłoszenia), `vdf.py` i `steaminput.py` (klocki układów Steam Input) |
| `daemons/` | Deck | demony pada czytające kontroler z hidraw: `salto` (L4/R4 = przełączanie aplikacji) i `rado` (R2 + lewa gałka = kółko myszy, stuknięcie R2 = skok do agenta); program, usługa użytkownika, instalator i testy każdego. Opis i ustawienia: [`daemons/README.md`](daemons/README.md) |
| `butiko/` | Deck | wpisy `apps.d/` (konzoleto, Menuo, Salto, Rado) i przepis dla sklepu Butiko (`nakladka.sh`, `wpisy.sh`) |
| `skills/` | maszyna z agentami | opcjonalne skille dla Claude Code: `delegate`, `decide`, `orchestrate`, `queue` (niżej, „Skille”) |
| `art/` | — | okładki i ikona konzoleto: pozycja „konzoleto” w Butiko i grafiki skrótu „konzoleto” w bibliotece Steama |
| `.github/ISSUE_TEMPLATE/` | GitHub | dwujęzyczne formularze zgłoszeń (błąd z raportem `doctor`, propozycja) |
| `tests/` | — | testy regresji (patrz niżej) |

Własnych rzeczy nie trzyma się w tych katalogach, tylko w nakładce `~/.config/konzoleto/` (sekcja „Własne modyfikacje i
aktualizacje”).


## Składniki i zależności

Co do czego służy, skąd się bierze i co przestaje działać, gdy go zabraknie. `bash install.sh doctor` sprawdza te składniki
(usługi demonów z jednozdaniowym „co przestaje działać bez niego”, herdr, czcionkę, zależności), a `status` pokazuje stan skrótowo.
Układ pada zakłada, że demony działają: bez któregoś odpowiedni przycisk jest po prostu martwy (reszta układu działa), ale układ
tego jeszcze nie ukrywa (patrz „Czego repo nie zawiera”).

| Składnik | Do czego służy | Skąd się bierze | Co przestaje działać bez niego |
|---|---|---|---|
| **Konsole + układ pada** (`konsole-deck/`) | pełnoekranowa Konsole (profil, kolory, czcionka, reguła KWin) i układ Steam Input, który zamienia Decka w pilota do herdr | to repo; Butiko: pozycja „konzoleto” albo `install.sh deck` | pad nie ma układu (przyciski robią to, co w domyślnym układzie Steama), Konsole jest zwykła |
| **Menuo** (`menuo-deck/`) | Konsole startuje w tmux ze schowkiem OSC 52 | to repo; Butiko: pozycja „Menuo” | zaznaczenie w herdr nie trafia do schowka Decka (Wklej z klawiatury ekranowej nie ma czego wkleić) |
| **herdr** | menedżer okien i paneli w terminalu (agenci AI w panelach); w nim otwierają się menu, koła i skróty pada | inny projekt (Apache-2.0): przypięta wersja pobierana za zgodą (`install.sh herdr-lokalnie`) albo herdr na własnej maszynie przez ssh (`install.sh polacz`); skrypty `herdr/bin/*` z tego repo (`install.sh host`) | akordy pada nic nie robią; zostaje zwykła Konsole w tmux |
| **frapo** (`konsole-deck/frapo/`) | stuknięcie ≡ otwiera klawiaturę ekranową Steama (nie otwiera jej, gdy ≡ jest wciśnięte razem z View) | to repo, `install.sh deck`; usługa i zdalne debugowanie Steama (CEF) tylko za zgodą „debug” | stuknięcie ≡ nie otwiera klawiatury ekranowej (przytrzymanie ≡ = ściągawka i reszta układu działają) |
| **salto** (`daemons/salto/`) | przełącznik aplikacji na łopatkach: L4 poprzednia, R4 następna (aplikacje zamyka się z menu Steama) | to repo: `install.sh salto` (robi to też `install.sh deck`) albo Butiko: pozycja „Salto”. Bez sudo; rozmowa z interfejsem Steama (CEF) tylko za zgodą „debug” | L4/R4 nie przełączają aplikacji |
| **rado** (`daemons/rado/`) | R2 + lewa gałka ↑/↓ = kółko myszy (przewijanie); stuknięcie R2 = skok do agenta, który czeka | to repo: `install.sh rado` (robi to też `install.sh deck`) albo Butiko: pozycja „Rado”. Bez sudo, Steama nie dotyka | to przewijanie i ten skok nie działają (na wbudowanym Decku układ nie ma wtedy kółka w Steam Input) |
| **klavaro** | poza tym repo, jego działania tu nie opisujemy | poza tym repo (Butiko: „Klavaro”) | nic w układzie ani w skryptach tego repo go nie wymaga |
| **yuntilo** | poza tym repo, jego działania tu nie opisujemy | poza tym repo | nic w układzie ani w skryptach tego repo go nie wymaga |
| **Diktilo** (`diktilo-deck`) | dyktowanie: stuknięcie View (pierwsze zaczyna, drugie kończy i wpisuje tekst; na zewnętrznych padach stuknięcie Select) i fidbek głosowy: L4 + R4 przytrzymane razem | część rodziny vaporilo, ale osobny program (GPL-3.0) spoza tego repo; `install.sh deck` najpierw pyta w terminalu, czy go zainstalować, osobno: `install.sh diktilo` | dyktowanie i fidbek głosowy nie działają (stuknięcie View nic wtedy nie robi; reszta układu działa) |
| **Butiko** | sklep aplikacji Decka: instaluje i aktualizuje „konzoleto”, „Menuo”, „Salto” i „Rado” z tego repo (przycisk „Aktualizuj”) | poza tym repo: [publiczna paczka](https://github.com/sypianski/butiko-versioni), darmowa do użytku niekomercyjnego; `install.sh deck` instaluje ją razem z resztą (`--no-butiko` pomija), osobno: `install.sh butiko` | aktualizujesz ponowną komendą instalacji, bez przycisku „Aktualizuj” |

Czcionka „FantasqueSansM Nerd Font Mono” jest osobnym składnikiem opisanym w „Instalacja i aktualizacja” (jest pobierana za zgodą, repo jej nie zawiera).

## Instalacja i aktualizacja

Dwie strony: na **Decku** jedna komenda (niżej), na **maszynie z herdr** `install.sh host`. Komenda instaluje też
Butiko, sklep, który potem aktualizuje konzoleto przyciskiem; aktualizować możesz też, uruchamiając tę samą komendę ponownie.

Komunikaty instalatora są po polsku i po angielsku. Język wybiera się z `$LANG`, zmienną `KONZOLETO_LANG=pl|en` albo plikiem `~/.config/konzoleto/lang`; bez żadnego z nich (lub przy innym języku niż polski) są po angielsku.

### Steam Deck — Butiko

W Butiko pozycje **konzoleto** (ustawienia Konsole + układ pada; do 0.3.3 pozycja nazywała się „Konsole”), **Menuo** (tmux ze schowkiem) oraz **Salto** i **Rado**
(demony pada z `daemons/`, każdy osobno). „Zainstaluj” klonuje repo do
`~/src/konzoleto` i uruchamia przepis `butiko/nakladka.sh`; gdy jest nowa wersja, Butiko pokazuje „Aktualizuj” i robi
resztę sam. Nic nie kopiujesz ręcznie i nic nie odpalasz z innej maszyny.

Butiko nie ma terminala, więc po pierwszej instalacji pytania (układ pada, skrót w Steamie, czcionka, herdr, dyktowanie) otwierają się w oknie
Konsole (`wspolne/first_run.sh`): w trybie pulpitu same, raz, zaraz po instalacji, a poza tym po naciśnięciu „Uruchom” przy konzoleto,
dopóki na nie nie odpowiesz. „n” na początku znaczy „nie teraz i nie pytaj więcej”; zgody na zmiany w Steamie są domyślnie na „nie”.

- **Skąd Butiko zna wpisy.** Manifest Butiko (`apps.toml` w repo `butiko`, od wydania po 0.7.0) wskazuje konzoleto. Starsze wydania
  wskazują repo `steamdeck`, gdzie `konsole-deck/install.sh` i `menuo-deck/install.sh` są przekierowaniem: klonują konzoleto
  i uruchamiają jego przepis. Przepis przy każdej aktualizacji wgrywa wpisy `butiko/apps.d/*.toml` do
  `~/.config/butiko/apps.d/` (wygrywają z manifestem i przeżywają samoaktualizację Butiko), więc opis, `paths` czy przepis
  zmieniasz w tym repo, bez nowego wydania Butiko. Przy przekierowaniu przepis przenosi też znaczniki Butiko
  (`~/.local/state/butiko/<id>.commit`) na commity konzoleto, żeby obie pozycje były od razu „aktualne”.
  Wpisów Salto i Rado przepis nie wgrywa na Decka, na którym tym demonem zarządza inne źródło (opis:
  [`daemons/README.md`](daemons/README.md), „Demon zainstalowany z innego źródła”).
- **Kiedy jest „Aktualizuj”.** To zależy od kanału we wpisie Butiko (`butiko/apps.d/*.toml`, pole `channel`).
  W wydaniu publicznym wpisy mają `channel = "tags"`: Butiko idzie za **wydaniami**, czyli tagami `vX.Y.Z` publicznego
  repo, a nie za czubkiem gałęzi. „Aktualizuj” pojawia się, gdy jest wydanie nowsze od zainstalowanego; aktualizacja
  przełącza klon w `~/src/konzoleto` na ten tag i uruchamia przepis. Kod spoza wydania się nie instaluje, a w Butiko da
  się wrócić do poprzedniego wydania. Numer, który Butiko pokazuje, to `VERSION` z tagu.
- **Układ pada (Steam Input).** Krok 3 przepisu Konsole porównuje skrót plików układu (`controller_*_konsole.vdf` bez
  `proba/`, `apply_neptune.py`, `apply-on-deck.sh`, `skrot_herdr.py`, `wspolne/vdf.py`) z ostatnio zastosowanym. Bez zmiany
  nic się nie dzieje. Po zmianie pliki trafiają do `~/.config/konsole-deck/steam-input/`, a wgranie wymaga restartu Steama,
  który w trybie gry zamyka uruchomione aplikacje, więc **nie dzieje się w trakcie aktualizacji**: usługa użytkownika
  `konzoleto-uklad` czeka, aż w trybie gry nic nie będzie otwarte (Butiko i Konsole też nie) przez dwa odczyty z rzędu,
  i dopiero wtedy restartuje Steama (ok. pół minuty) — **tylko za zgodą „restart”** (sekcja „Zmiany w kliencie Steama”);
  bez niej układ czeka, aż wgrasz go sam (`uklad.sh teraz`). W trybie pulpitu czeka dalej; czekanie przeżywa ponowne uruchomienie Decka.
  Szczegóły i stan: `konsole-deck/steam-input/uklad.sh` (`stan`, `teraz`), log `journalctl --user -u konzoleto-uklad`
  i `/tmp/konsole-apply.log`.
  - Od razu, bez czekania (np. z Konsole w trybie pulpitu): `bash ~/.config/konsole-deck/steam-input/uklad.sh teraz`.
  - Bez samoczynnego restartu: `touch ~/.config/konzoleto/uklad-recznie` (wtedy tylko `uklad.sh teraz`).
  - **Aktualizacja klienta Steama** cofa łatki `apply_neptune.py` w plikach Steama (klawisz „Wklej”, ≡ chowa klawiaturę).
    Skrót plików układu się wtedy nie zmienia, ale cofnięcie wykrywa `apply_neptune.py stan` (widać je w `status` i `doctor`),
    a przy zgodzie „latki” aktualizacja i usługa `konzoleto-uklad` nakładają łatki ponownie (sekcja „Zmiany w kliencie Steama”).
- **Zależności i skrót „konzoleto”.** Przed jakąkolwiek zmianą instalator (Butiko, `install.sh deck`, `install.sh host`) sprawdza
  programy (`wspolne/zaleznosci.sh`): wymagane braki (Deck: tmux, xprop, xdotool, kwriteconfig6, kreadconfig6, python3;
  host: jq, tmux, python3) przerywają instalację z listą „brakuje: X — potrzebne do: Y — jak doinstalować: Z” (tylko
  wskazówka, instalator niczego nie instaluje); zalecane (bash albo fish jako powłoka logowania — z inną tmux
  z menuo-deck, a w nim herdr, nie startuje sam; mikrofon, a na hoście herdr, backlog, claude, gh) tylko ostrzegają. `install.sh
  status` pokazuje braki krótko; `KONZOLETO_BEZ_ZALEZNOSCI=1` pomija sprawdzenie. Konsole z innej wersji niż kopie
  `kxmlgui/*.rc` (`kxmlgui/KONSOLE_WERSJA`) dostaje ostrzeżenie i pominięty krok pasków. Uruchomiony z Konsole instalator
  jej nie zamyka (zapisany układ okna czyści sam, gdy zamkniesz ostatnie okno); po błędzie w połowie mówi, co zrobił, a
  `konsole-deck/uninstall.sh` cofa stan. **Skrót non-Steam „konzoleto”** w bibliotece Steama (dla trybu gry; układ pada
  przypisuje się tylko jemu) powstaje za zgodą: pytanie y/N w terminalu, a bez terminala (Butiko) tylko przy
  `KONZOLETO_SKROT=1` albo pliku `~/.config/konzoleto/skrot-konsole`. Instalator zapisuje wtedy zamiar, a skrót dopisuje
  restart Steama, który i tak zrobi usługa `konzoleto-uklad` (Steam trzyma `shortcuts.vdf` w pamięci; kopia pliku:
  `shortcuts.vdf.konzoleto-bak`), w tym samym oknie co przypisanie układu; zamiar znika, gdy skrót ma układ.
  **Zmiana nazwy.** Do wydania 0.3.3 skrót nazywał się „Konsole”. Skrót utworzony przez konzoleto dostaje nową nazwę przy
  tym samym restarcie Steama, bez pytania: zmienia się tylko nazwa, a numer skrótu, układ pada, grafiki i ustawienia
  zostają (do restartu działa pod starą nazwą). Skrót „Konsole” dodany ręcznie zostaje pod
  swoją nazwą; jeśli ma własny układ pada, ten układ też zostaje, a obok powstaje skrót „konzoleto” z naszym. Nazwę
  „konzoleto” i nasz układ (dotychczasowy trafia do kopii i wraca przy odinstalowaniu) nada mu `bash konsole-deck/steam-input/uklad.sh shortcut-take-over` (przy najbliższym restarcie
  Steama) albo zmiana we Właściwościach skrótu w Steamie i ponowna instalacja.
  **Grafiki skrótu** (okładka pionowa i szeroka, baner, logo, ikona z `art/`) instalator kopiuje do
  `userdata/<konto>/config/grid/` od razu, bez zamykania i restartu Steama; widać je po jego najbliższym zwykłym restarcie.
  Grafiki z innego źródła zostają (jedna linia w wyniku instalacji); przejęcie: `bash install.sh art --take-over`
  (poprzedni plik zostaje obok jako `*.konzoleto-bak`), usunięcie własnych: `bash install.sh art --uninstall`.
- **Czcionka.** Profil Konsole używa „FantasqueSansM Nerd Font Mono” (Fantasque Sans Mono z łatkami Nerd Fonts, licencja SIL OFL 1.1:
  zezwala na pobieranie i redystrybucję). Repo jej nie zawiera. Gdy czcionki nie ma w systemie, instalator **pyta** (y/N w terminalu;
  bez terminala, np. w Butiko, tylko przy `KONZOLETO_CZCIONKA=1`) i pobiera przypiętą paczkę z wydań Nerd Fonts (wersja, adres i suma
  SHA256 w `konsole-deck/CZCIONKA_PRZYPIETA`; suma jest sprawdzana przed rozpakowaniem). Z paczki rozpakowuje tylko cztery pliki wariantu
  Mono oraz `OFL.txt` i `README.md` (licencje) do `~/.local/share/fonts/konzoleto/`, odświeża pamięć fontconfig i nie nadpisuje cudzych
  plików. Bez zgody (albo bez sieci) instalacja trwa dalej z ostrzeżeniem: Konsole użyje czcionki zastępczej, a ikony Nerd Font mogą wyglądać
  jak puste kwadraty; doinstalujesz ją później `bash install.sh czcionka`. `bash install.sh czcionka --uninstall` (i `install.sh deck
  --uninstall`) usuwa wyłącznie pliki wgrane przez instalator. `doctor` pokazuje, czy czcionka jest „wgrana przez konzoleto”, „systemowa”
  czy jej brakuje.
- **Motyw.** Profil „Deck” jest ciemny (Tokyo Night); `bash install.sh theme light` przełącza go na jasny Tokyo Night Day,
  `theme dark` z powrotem (bez terminala: `KONZOLETO_THEME=light`). `theme auto` włącza **sunilo**: jasny w dzień, ciemny w nocy,
  według godzin (`--hours 07:00-19:00`, domyślnie) albo wschodu i zachodu słońca (`--location 52.23,21.01`; liczone na Decku,
  nic nie jest wysyłane). `install.sh deck` pyta o motyw raz, w terminalu. Wybór przeżywa aktualizacje. Szczegóły, pochodzenie
  i licencje schematów: `konsole-deck/README.md`, `konsole-deck/colorschemes/NOTICE.md`.
- **Diktilo i Butiko.** Należą do rodziny vaporilo, ale to osobne programy z własnymi licencjami; repo nie zawiera żadnych
  ich plików. O Diktilo instalator najpierw pyta: w terminalu opisuje, co ono robi (nagrywa mikrofon po stuknięciu View, czyta przyciski pada, wpisuje tekst, działa w tle, pobiera model mowy
  574 MB albo wysyła nagrania na podany serwer), i pyta o zgodę; Enter = nie. Pobiera przypiętą wersję z
  `wspolne/COMPANIONS_PINNED` i przed użyciem sprawdza sumę SHA256. Bez terminala tylko przy `KONZOLETO_DIKTILO=1` (rozpoznawanie na
  tym urządzeniu); `KONZOLETO_DIKTILO=0` = nie pytaj. Istniejącej instalacji Diktilo nie rusza. `install.sh deck --uninstall` usuwa
  tylko Diktilo zainstalowane stąd i niezaktualizowane skądinąd; ustawienia, historia i model zostają. **Butiko** należy do zwykłej
  instalacji: `install.sh deck` pobiera je (82 MB, z tą samą kontrolą sumy) bez osobnego pytania i od razu ma ono konzoleto na
  liście. `--no-butiko` albo `KONZOLETO_BUTIKO=0` pomija je; konzoleto aktualizujesz wtedy ponowną komendą instalacji.
  Skrót Butiko w bibliotece Steama powstaje tylko wtedy, gdy zgodzisz się na skrót „konzoleto”. Istniejącego Butiko
  instalator nie rusza, a `install.sh deck --uninstall` je zostawia (usuwa je `install.sh butiko --uninstall`).
- **Jedna komenda (instalacja, aktualizacja, naprawa).** Na Decku, w Konsole w trybie pulpitu:

  ```bash
  curl -fsSL https://raw.githubusercontent.com/sypianski/konzoleto/master/bootstrap.sh | bash
  ```

  Bez argumentów skrypt rozpoznaje SteamOS, wybiera stronę Decka i oddaje instalatorowi terminal, więc instalator zadaje
  swoje pytania jak przy ręcznym uruchomieniu: motyw, miejsce pracy agentów (herdr), trzy zgody na zmiany w Steamie, pobranie czcionki (gdy jej brak), skrót
  „konzoleto” w bibliotece Steama i Diktilo. Zgód można odmówić, a wybór miejsca agentów odłożyć. Ta sama komenda
  instaluje też demony pada `salto` i `rado` oraz Butiko (bez pytań i bez sudo; istniejące z innego źródła zostawia bez
  zmian). Pominięcie ma skutki: `install.sh deck --no-daemons` = nie działa przewijanie lewą gałką ani przełączanie
  aplikacji na L4/R4, `--no-butiko` = konzoleto aktualizujesz ponowną komendą instalacji. Na końcu jest jeden ekran: co zrobione, czego nie (i dlaczego, także dla każdego demona) oraz
  następne komendy. Poza Deckiem ta sama
  komenda niczego nie instaluje, tylko podpowiada, jaki cel dopisać.
  `install.sh deck` robi to samo co pozycje konzoleto, Menuo, Salto i Rado w Butiko razem (pliki, układ z odroczonym
  restartem, demony, wpisy i znaczniki Butiko, jeśli Butiko jest). Z jawnym celem skrypt o nic nie pyta (do automatów); to samo ręcznie, z pytaniami w terminalu:

  ```bash
  curl -fsSL https://raw.githubusercontent.com/sypianski/konzoleto/master/bootstrap.sh | bash -s -- deck
  git clone https://github.com/sypianski/konzoleto.git ~/src/konzoleto && bash ~/src/konzoleto/install.sh deck
  ```

- **Z innej maszyny przez ssh** (zapasowo, gdy Deck jest w sieci): `bash konsole-deck/steam-input/install-layout.sh` wgrywa
  układ i restartuje Steama od razu. Butiko rozpozna potem, że układ jest już wgrany, i nie zrestartuje Steama drugi raz.

### Maszyna z herdr (menu i koła)

Strona herdr żyje tam, gdzie herdr: na Twoim hoście, u autora na VPS, a w trybie lokalnym na samym Decku (`install.sh
herdr-lokalnie` robi wtedy i herdr, i ten krok). Butiko jej nie dotyczy. Skrypty są symlinkami do repo,
więc aktualizacja to `git pull` w klonie (nowe skrypty: ponownie `install.sh host`):

```bash
git clone https://github.com/sypianski/konzoleto.git ~/src/konzoleto
bash ~/src/konzoleto/install.sh host --dry-run   # co zostanie podlinkowane do ~/.local/bin
bash ~/src/konzoleto/install.sh host
```

**Akordy w herdr.** Skróty `ctrl+alt+…` i F-klawisze z układu pada wiąże z popupami padowa część configu herdr:
`herdr/config-pad.toml` (bloki `[[keys.command]]` wołające `herdr-menu`, `herdr-kolo`, `herdr-zadania`… i akordy `ctrl+alt`
przy wbudowanych akcjach). herdr nie ma include, więc `install.sh host` wpisuje ją do Twojego configu
(`HERDR_CONFIG`, domyślnie `~/.config/herdr/config.toml`): bloki między znacznikami `# >>> konzoleto` / `# <<< konzoleto` na
końcu pliku, akordy dopisane do tablic w `[keys]`; Twoje ustawienia zostają, stare kopie tych samych bloków są zastępowane,
a przed zmianą powstają kopie: `config.toml.bak-konzoleto` (stan sprzed ostatniej zmiany) i `config.toml.bak-konzoleto-orig` (pierwsza,
już nienadpisywana). Twoje wiązania zastąpione naszymi czekają w `config.toml.konzoleto-replaced` i wracają przy odinstalowaniu. Blok nadpisuje każda instalacja: nie edytuj go ręcznie. Własne wiązania
dawaj poza znacznikami albo w nakładce (`~/.config/konzoleto/config-pad.toml`, sekcja „Własne modyfikacje i aktualizacje”).
Ręcznie: `python3 herdr/lib/konfig_herdr.py scal|usun|sprawdz ~/.config/herdr/config.toml`.

### Zmiany w kliencie Steama

Trzy rzeczy wykraczają poza Konsole i dotykają samego Steama, więc są **opcjonalne i każda wymaga osobnej zgody**
(`wspolne/zgoda.sh`, stan w `~/.config/konzoleto/zgoda-steam`). Bez zgody żadna z nich się nie dzieje, a instalator na końcu
mówi, czego przez to brakuje i jak zgodę dać.

| zgoda | co zmienia | po co | bez niej |
|---|---|---|---|
| `debug` | plik `~/.local/share/Steam/.cef-enable-remote-debugging`: od następnego startu Steam nasłuchuje na `127.0.0.1:8080` (zdalne debugowanie CEF, tylko lokalnie); włącza demon `frapo`, a demonowi `salto` pozwala mówić interfejsowi Steama, która aplikacja jest na wierzchu | stuknięcie ≡ w Konsole otwiera klawiaturę ekranową; po przełączeniu L4/R4 klawiatura trafia do właściwej aplikacji | ≡ nie otwiera klawiatury (zostaje Steam + X), `frapo` wyłączony; `salto` przełącza aplikacje, ale nie łączy się ze Steamem. Ryzyko przy zgodzie: każdy program na Decku może przez ten port sterować interfejsem Steama |
| `latki` | łatki plików klienta (`apply_neptune.py`): `controller_base/basicui_neptune.vdf` i `basicui_gamepad.vdf` (≡ chowa klawiaturę, D-pad = strzałki), `steamui/sp.js` albo `chunk~*.js` (klawisz „Wklej” = Ctrl+Shift+V), pozycja klawiatury w `localconfig.vdf`; kopie oryginałów `*.konsole-bak` obok | wygodna klawiatura ekranowa w Konsole | klawiatura Steama bez zmian |
| `restart` | usługa `konzoleto-uklad` sama restartuje Steama (z powiadomieniem przed), gdy jest nowy układ pada albo łatki do nałożenia, a w trybie gry nic nie jest otwarte | aktualizacje bez ręcznej roboty | układ czeka („czeka na restart Steama” w `status` i `doctor`), wgrywasz go sam: `bash ~/.config/konsole-deck/steam-input/uklad.sh teraz` |

Układ pada (configsety Steam Input) i skrót „konzoleto” (osobna zgoda, wyżej) do tych trzech nie należą.

- **Jak dać albo cofnąć zgodę.** W terminalu instalator pyta (y/N) z opisem zmian, gdy decyzji jeszcze nie ma. Później
  `bash install.sh steam-zgoda` pokazuje stan i pozwala zmienić każdą (bez terminala: `bash install.sh steam-zgoda debug=tak
  latki=nie restart=nie`). Butiko (bez terminala) bierze zgodę z `KONZOLETO_STEAM_ZGODA=debug,latki,restart` albo z
  zapisanego pliku. Cofnięcie `debug` od razu usuwa flagę (jeśli założył ją konzoleto; cudzą zostawia) i
  wyłącza `frapo`; cofnięcie `latki` zatrzymuje nakładanie łatek (już nałożone znikają z aktualizacją Steama albo przy
  odinstalowaniu).
- **Istniejące instalacje.** Deck, na którym konzoleto wcześniej nałożył łatki (są po nich kopie `*.konsole-bak`), a pliku
  zgody nie ma, dostaje przy aktualizacji zgodę na wszystkie trzy (z komunikatem), więc nic nie przestaje działać. Sama
  flaga zdalnego debugowania zgodą nie jest: zakłada ją też np. Decky Loader.
- **Cofnięte łatki.** Aktualizacja klienta Steama co kilka tygodni przywraca oryginalne pliki. `apply_neptune.py stan`
  rozpoznaje to po znacznikach łatek i kopiach (`nałożone | cofnięte | nigdy | nie dotyczy`); widać to w `install.sh status`
  i `install.sh doctor`. Przy zgodzie `latki` aktualizacja konzoleto i usługa `konzoleto-uklad` (start przy logowaniu)
  nakładają łatki ponownie przy najbliższym restarcie Steama — raz na build Steama, żeby łatka niepasująca do nowego buildu
  nie restartowała Steama w kółko.
- **Odinstalowanie** usuwa to wszystko (niżej).

### Cofanie

**Jednym kliknięciem:** w trybie pulpitu wybierz w menu aplikacji „Odinstaluj konzoleto” (`wspolne/uninstaller.sh`; pozycję zakłada
instalator). Najpierw pokazuje, co zniknie i co zostanie, a każda odpowiedź domyślna to „nie”. Gdy Steam działa, pyta, czy go
zamknąć (to zamyka też uruchomione gry); bez zgody usuwa resztę, a pozycja w menu zostaje do dokończenia. Osobno pyta o Twoje
ustawienia w `~/.config/konzoleto`, o Butiko (jeśli zainstalowało je konzoleto) i o klon `~/src/konzoleto`; klonu nie usunie, jeśli są w nim Twoje pliki, zmiany albo
niewypchnięte commity. Butiko pokazuje potem konzoleto jako niezainstalowane.

**Poleceniem, bez pytań:** `install.sh deck --uninstall` cofa wszystko na Decku: usługi `konzoleto-uklad` i `frapo` (wyłączone i usunięte), flagę
zdalnego debugowania (tylko jeśli założył ją konzoleto), plik zgody i przygotowane pliki układu, a przy **zamkniętym**
Steamie także pliki klienta z kopii `*.konsole-bak` (kopie są potem kasowane), układ pada ze Steam Input (szablony i wpisy
w configsetach; cudze wpisy zostają) i skrót „konzoleto” (kopia `shortcuts.vdf.konzoleto-bak` zostaje). Grafiki skrótu wgrane
przez konzoleto usuwa od razu (cudze i zmienione zostają, plik sprzed przejęcia wraca z kopii). Steama nie zamyka ani
nie restartuje: gdy działa, mówi, co zostało do dokończenia — wtedy po zamknięciu Steama (tryb pulpitu → Steam → Wyjdź)
uruchom ponownie `bash konsole-deck/uninstall.sh` (to drugie uruchomienie rusza już tylko pliki Steama). `install.sh host --uninstall` cofa stronę herdr. Demony `salto` i `rado` znikają razem z `deck --uninstall` (albo osobno: `install.sh salto --uninstall`), ale tylko wtedy, gdy zainstalował je konzoleto; instalacji z innego źródła deinstalacja nie rusza. Pliki cudze nadpisane przy instalacji wracają z kopii
w `~/.local/state/steamdeck/<komponent>/` (ta nazwa katalogu zostaje po dawnym repo, żeby istniejące instalacje nie
straciły kopii), a z nimi Twoje poprzednie ustawienia Konsole (domyślny profil, zakładki, paski); stan układu pada: `~/.local/state/steamdeck/konsole-deck-uklad/`.

## Własne modyfikacje i aktualizacje

Repo dostarcza neutralne domyślne, a wszystko własne leży **poza nim, w nakładce `~/.config/konzoleto/`**. Aktualizacja
(`git pull` w klonie, „Aktualizuj” w Butiko) zmienia tylko pliki repo, więc nakładki nie rusza i nie ma czego rozwiązywać.

**Kolejność szukania** każdego pliku danych, ta sama w bashu (`herdr/lib/sciezki.sh`) i w Pythonie
(`herdr/lib/konzoleto_sciezki.py`); wygrywa pierwszy, który istnieje:

1. zmienna środowiskowa (kolumna niżej),
2. `~/.config/konzoleto/<plik>`: Twoja nakładka,
3. `<repo>/private/<plik>`: nakładka trzymana w klonie. Tak robi autor w repo roboczym; wydanie publiczne tego katalogu
   nie zawiera. `KONZOLETO_PRIVATE_DIR` wskazuje inny katalog,
4. `<repo>/herdr/<plik>`: domyślne.

| Plik | Zmienna | Co zawiera |
|---|---|---|
| `menu.tsv` | `HERDR_MENU_LIST` | pozycje menu pod B i pola kół (format w nagłówku pliku) |
| `menu-ikony.tsv` | | ikony pozycji; szukany najpierw obok wybranej listy |
| `skroty.tsv` | `HERDR_SKROTY_TSV` | ponumerowane prompty dla własnych skrótów klawiatury: `herdr-menu skrot N` w `config-pad.toml` nakładki |
| `kimi-mapa.tsv` | `HERDR_KIMI_MAPA` | odpowiedniki komend ze `/` w panelu z Kimi Code |
| `agents.tsv` | `HERDR_AGENTS_TSV` | agenci AI w oknie „uruchom agenta” i ich komendy (format w nagłówku pliku) |
| `project-categories.tsv` | `HERDR_PROJECT_CATEGORIES` | katalogi-kategorie w kreatorze nowego projektu |
| `profile-urzadzen.tsv` | `HERDR_PROFILE_TSV` | układ paska bocznego herdr zależnie od urządzenia |
| `urzadzenia.tsv` | `HERDR_URZADZENIA_TSV` | adresy urządzeń; tylko w nakładce, repo ma sam przykład |

**Język.** Domyślne `menu.tsv` i `skroty.tsv` mają angielskie bliźniaki (`menu.en.tsv`, `skroty.en.tsv`); skrypty wybierają
wersję w chwili użycia: `KONZOLETO_LANG=pl|en`, plik `~/.config/konzoleto/lang`, potem `LANG` (inny język niż polski =
angielski). Tak samo wybierają teksty popupów (ściągawka pod ≡, menu, potwierdzenia; angielskie opisy skrótów ściągawki
są w `herdr/sciagawka.en.tsv`, brak wiersza = polski opis). **Własne pliki nie są tłumaczone**: etykiety i prompty zostają
takie, jak je wpisano.

**Najprościej: prompt dla Twojego agenta.** Domyślne menu zakłada Claude Code oraz język angielski albo polski. `bash install.sh customize`
(na maszynie, na której działa herdr) pokazuje prompt ([`wspolne/customize-prompt.md`](wspolne/customize-prompt.md)), z którym agent
sprawdza, jakich agentów i skilli używasz, zadaje kilka pytań, pokazuje plan i po Twojej zgodzie dopasowuje menu, w razie potrzeby
tłumacząc je i skille konzoleto na Twój język. Zmienia tylko pliki nakładki i te skille, a przedtem robi ich kopię. Polecenie pyta też,
czy od razu uruchomić agenta z tym promptem (domyślnie „nie”).

**Własne menu.** Skopiuj domyślną listę do nakładki i edytuj kopię:

```bash
mkdir -p ~/.config/konzoleto && cp herdr/menu.tsv ~/.config/konzoleto/menu.tsv    # po angielsku: herdr/menu.en.tsv
```

Od tej chwili obowiązuje Twoja lista w całości (pliki się nie łączą), więc nowe pozycje z aktualizacji repo dopisujesz
sam; `diff ~/.config/konzoleto/menu.tsv herdr/menu.tsv` pokazuje różnice. Zestawy kół `prompty`, `komendy`, `praca`
i `sesja` muszą w niej zostać: otwiera je układ pada.

**Warianty pod X i Y.** Pola kół „prompty” i „komendy” mogą mieć po trzy pozycje: wychyl gałkę i naciśnij A, X albo Y (popup pokazuje,
co wyśle każdy przycisk). W liście to zestawy z dopiskiem `+X` i `+Y`, np. `prompty+X`; `-` zostawia przycisk bez wariantu.

**Dodatki: własne skrypty i skróty.** Nakładka może nieść katalog `bin/` i plik `config-pad.toml`:

- `~/.config/konzoleto/bin/*`: `bash install.sh host` linkuje je do `~/.local/bin` razem ze skryptami repo. Skrypt o tej
  samej nazwie co w repo zastępuje wersję z repo. Skrypt nakładki znajduje biblioteki tak jak skrypty repo, przez `../lib`
  (instalator zakłada link `~/.config/konzoleto/lib`).
- `~/.config/konzoleto/config-pad.toml`: własne bloki `[[keys.command]]` (nic poza nimi). Instalator wpisuje je do configu
  herdr w osobnym bloku `# >>> konzoleto-overlay` … `# <<< konzoleto-overlay`; wiązanie z tym samym `key` co w repo
  zastępuje wiązanie z repo. Plik z błędem jest pomijany z komunikatem, reszta instalacji przechodzi.
- `~/.config/konzoleto/hooks/ZDARZENIE`: własne haki, opisane niżej; działają od razu, bez instalowania.
- Po dodaniu, zmianie nazwy albo usunięciu skryptu lub wiązania uruchom `bash install.sh host` ponownie.
  `bash install.sh host --uninstall` zdejmuje linki i oba bloki; plików nakładki nie kasuje.

**Skille.** `install.sh host` pyta raz (domyślnie „nie”), czy dołożyć do `~/.claude/skills` cztery skille dla Claude Code,
napisane po angielsku; później instaluje je `bash install.sh skills`:

- `delegate` przekazuje zadanie nowej sesji: agent pisze zlecenie, a skrypt otwiera kartę herdr i uruchamia w niej sesję,
- `decide` przeprowadza przez otwarte decyzje, po jednej naraz, z krótkim opisem i rekomendacją,
- `orchestrate` prowadzi listę zadań [Backlog.md](https://github.com/MrLesk/Backlog.md): rozdziela je podagentom i sprawdza wyniki
  (potrzebuje programu `backlog`),
- `queue` odkłada do kolejki polecenie, które wymaga Ciebie (wyżej, „Kolejka poleceń”). Kto zainstalował skille przed wersją z kolejką,
  dostanie go po ponownym `bash install.sh skills`.

Skill zainstalowany stąd dostaje pozycję w domyślnym menu pod B i pole w kole (`herdr/skills-menu.tsv`); do własnej listy
`~/.config/konzoleto/menu.tsv` dopisujesz go sam. Masz już własny skill o takiej nazwie? Zostaje bez zmian, a instalator pyta, co ma uruchamiać
pozycja w menu: Twój skill, nasz (zainstalowany obok, np. jako `/konzoleto-decide`) czy nic (domyślnie). Wybór zmienisz, uruchamiając
`bash install.sh skills` ponownie. Skill zmieniony przez Ciebie też zostaje,
także przy odinstalowaniu (`bash install.sh skills --uninstall`).

**Własne haki.** Wykonywalny plik w `~/.config/konzoleto/hooks/` o nazwie zdarzenia podłącza Twój program tam, gdzie konzoleto
nie zna Twojego sprzętu ani narzędzi:

| Hak | Kiedy i z czym |
|---|---|
| `open-link` | otwiera na Decku jeden link (argument); bez haka link otwiera domyślna przeglądarka |
| `open-file` | otwiera na Decku jeden plik PDF/EPUB/DjVu (argument). Gdy herdr działa na innej maszynie niż Konsole, bez tego haka „Otwórz na Decku” tylko o nim przypomina |
| `link-target` | wypisuje `mac ALIAS-SSH`, gdy linki mają się teraz otwierać na Macu; brak wyniku = na Decku |
| `menu-action` | pozycja menu `herdr:NAZWA`, której konzoleto nie zna: argument to nazwa, w środowisku są `HERDR`, `PANE`, `WS`, `TAB`, `CWD`; kod 127 = to nie moja nazwa |
| `sidebar-changed` | po zmianie szerokości albo profilu paska bocznego herdr |
| `window-env` | wypisuje wiersze `NAZWA=wartość`: środowisko okna, w którym konzoleto zaraz wpisze polecenie (np. start agenta). Przydatny, gdy Twoja powłoka otwiera na starcie własne menu |

**Wróć do poprzedniej rozmowy.** `herdr-wroc` przełącza między dwiema ostatnimi rozmowami z agentem. Instalacja go nie włącza: historię
rozmów prowadzi program `herdr-fokus-historio`, który musi działać stale, a skrót wybierasz sam. Usługa
(`~/.config/systemd/user/herdr-fokus-historio.service`, potem `systemctl --user enable --now herdr-fokus-historio`):

```ini
[Service]
ExecStart=%h/.local/bin/herdr-fokus-historio
Restart=on-failure

[Install]
WantedBy=default.target
```

i wiązanie w `config-pad.toml` nakładki (potem `bash install.sh host`):

```toml
[[keys.command]]
key = "f8"
type = "shell"
command = "$HOME/.local/bin/herdr-wroc"
```

**Fork.** Zmiany w samych skryptach albo w układzie pada rób we własnym forku i instaluj z niego:
`KONZOLETO_REPO=<adres forka> bash bootstrap.sh deck` (albo `host`). Przy instalacji przez Butiko popraw w forku także pole
`repo` we wpisach `butiko/apps.d/*.toml`. Wpis z `channel = "tags"` idzie za tagami `vX.Y.Z` forka (bez żadnego tagu
Butiko zgłosi brak wydań); bez tego pola idzie za gałęzią z pola `branch`. Nakładka w `~/.config/konzoleto/` działa
z forkiem tak samo.

**Dane urządzeń** też leżą tylko w `~/.config/konzoleto/`:

- `urzadzenia.tsv` (adres źródłowy ssh → nazwa urządzenia, np. adres z tailnetu; wzór: `herdr/urzadzenia.przyklad.tsv`):
  zapasowy sposób, w jaki `herdr-urzadzenie` poznaje Decka lub Maca. Główny sposób to zmienna `LC_URZADZENIE` z `SetEnv` w
  `~/.ssh/config` klienta. Nieznane urządzenie dostaje profil `ogolne` z `profile-urzadzen.tsv`, a gdy go tam nie ma,
  konfiguracja herdr zostaje bez zmian. Rozpoznawanie nie jest włączane przez instalator: uruchamiaj `herdr-urzadzenie` z pliku startowego
  powłoki przy logowaniu przez ssh. Bez tego każde użycie skrótu liczy się w nauce ściągawki jako użycie z Decka.
- `link-apps.tsv` (opcjonalny; kolumny: nazwa, wyrażenie regularne, program): linki pasujące do wyrażenia dostają na liście
  „narzędzia” własną grupę „Otwórz w <nazwa>” i trafiają do podanego programu zamiast do przeglądarki. Pierwsza grupa w
  nawiasie, jeśli jest, wskazuje pozycję (ta sama pod dwoma adresami pokazuje się raz).
- Alias ssh Decka to `deck` (zmienna `KONZOLETO_DECK_HOST` zmienia go dla `herdr-menu` i `herdr-wklej`; skrypty
  `install-layout*.sh` biorą `DECK`).

## Co wychodzi z urządzenia

Samo konzoleto niczego nie wysyła. Na zewnątrz idą dwie rzeczy, obie tylko na Twoje polecenie: prompty do agenta AI oraz skrót
„nazwij okna” (`prefix+k`, `herdr-nomizilo`), który przez Twoje polecenie `claude` przekazuje Claude koniec ekranu każdej karty (do 1800
znaków na kartę), żeby dostać jednowyrazowe nazwy.

## Zgłaszanie błędów / Reporting problems

Coś nie działa? Zacznij od `doctor`: sprawdza stan instalacji (tylko odczyt, niczego nie zmienia ani nie włącza) i mówi, co zrobić.
Something not working? Start with `doctor`: it checks the installation (read-only, it changes and enables nothing) and says what to do.

```bash
bash install.sh doctor              # wynik na ekran / output on screen; kod wyjścia 1 tylko przy BŁĘDZIE / exit code 1 only on an error
bash install.sh doctor --raport     # blok markdown do wklejenia w zgłoszeniu / a markdown block to paste into an issue
```

Na Decku uruchamiaj to w klonie repo (zwykle `~/src/konzoleto`), na maszynie z herdr w jej klonie. On the Deck run it in the repo clone (usually `~/src/konzoleto`), on the herdr machine in its clone.

**Co sprawdza.** Wersję konzoleto i commit klonu, SteamOS i Konsole (zgodność z kopiami pasków `kxmlgui`), Steama (wersja, zdalne debugowanie CEF, cofnięte łatki klawiatury ekranowej), usługi `konzoleto-uklad`, `frapo` i demony pada (`salto`, `rado`), grupę `input` i dostęp do `hidraw`, mikrofon, czcionkę, zależności (te same co `status`), układ pada, herdr (czy odpowiada, czy skrypty `herdr-*` są podlinkowane) i nazwy urządzeń z `urzadzenia.tsv`. Każda kontrola kończy się wynikiem OK / UWAGA / BŁĄD / nie dotyczy (np. na maszynie bez Decka) i jedną linią „co zrobić”.

**Co zawiera raport (`--raport`).** Tylko wyniki powyższych kontroli: wersje, stany usług i krótkie opisy. Jest anonimizowany automatycznie: ścieżka domowa zamieniona na `~`, nazwa użytkownika i nazwa hosta ukryte, adresy IP i MAC oraz tokeny zastąpione `<ukryte>`; z `urzadzenia.tsv` trafiają do niego same nazwy urządzeń, bez adresów. Raport **nie zawiera** treści plików konfiguracyjnych, kluczy ani historii poleceń. Mimo to przejrzyj go przed wysłaniem (pierwsza linia raportu o tym przypomina). Kopia zapisuje się w `~/.local/state/konzoleto/doctor-raport.md`.

**What the report contains.** Only the results of the checks above: versions, service states and short descriptions. It is anonymized automatically: the home path becomes `~`, the user name and host name are hidden, IP and MAC addresses and tokens are replaced with `<ukryte>` ("hidden"); from `urzadzenia.tsv` only device names are included, never addresses. It does **not** contain configuration file contents, keys or shell history. Still, review it before sending (the first line of the report says so). A copy is saved to `~/.local/state/konzoleto/doctor-raport.md`. The labels in the report are in Polish for now; the English translation is a separate task.

**Gdzie zgłosić / Where to report.** [Issues repozytorium / repository issues](https://github.com/sypianski/konzoleto/issues) — formularz „Błąd / Bug report” ma pole na raport `doctor` (szablony: `.github/ISSUE_TEMPLATE/`, dwujęzyczne). The “Bug report” form has a field for the `doctor` report (templates: `.github/ISSUE_TEMPLATE/`, bilingual).

Przycisku zgłoszeń w samej aplikacji (Butiko, Konsole) jeszcze nie ma: to osobne zadanie. There is no report button inside the apps (Butiko, Konsole) yet; that is a separate task.

## Czego repo nie zawiera (celowo)

- **Czcionka FantasqueSansM Nerd Font Mono** (SIL OFL 1.1): nie leży w repo, instalator pobiera ją za zgodą z wydań Nerd Fonts
  (opis w „Instalacja i aktualizacja”).
- **Pozostałe demony czytające pad z hidraw** (osobne projekty): `diktilo-deck`
  (dyktowanie stuknięciem View i fidbek L4+R4). Przełącznik motywu `sunilo` jest w `konsole-deck/sunilo/`. `salto` i `rado` są od tego wydania w tym repo (`daemons/`).
- **Konfiguracja herdr poza częścią padową:** reszta `config.toml` (prefiks, motyw, własne skróty), jednostki systemd i mapa ikon projektów (plik basha wskazany w
  `icon-map.path` nakładki; bez niej kreator projektów nie pyta o ikonkę).
- **Programy, z których skrypty korzystają, gdy są:** sam `herdr` i `herdr-gen` (proponuje nazwy i ikonki w kreatorze projektów, w `~/.local/bin`;
  bez niego tych pól nie ma).
- **Backlog i decyzje.** Oznaczenia `TASK-N` i `PC-NNN` w komentarzach i README to numery z backlogu repo `steamdeck`
  (m.in. TASK-11…16 to historia menu i układu pada). Tam zostały.

## Testy

```bash
python3 -B -m unittest discover -s tests -v
```

Sprawdzają, że generatory odtwarzają bajt w bajt wszystkie 8 plików `controller_*_konsole.vdf`, że ścieżki danych herdr
rozwiązują się tak samo w bashu i Pythonie na wszystkich czterech poziomach (zmienna, `~/.config/konzoleto`, `private/`,
domyślne), że domyślne menu po polsku i angielsku jest kompletne (koła, ikony, skróty), że dodatki z nakładki są linkowane,
scalane i cofane, że skrypty przechodzą kontrolę składni, a na udawanym Decku (tymczasowy `HOME`,
atrapy `systemctl`, `xprop`, `pgrep`): że układ pada jest stosowany tylko po zmianie i tylko w bezpiecznej chwili, bez
`proba/`, że zawieszony po `steam -shutdown` Steam jest dokańczany (TERM, potem KILL), a nie zostawiany bez interfejsu, oraz że przepis Butiko wgrywa wpisy `apps.d` i przenosi znaczniki przy przekierowaniu ze `steamdeck`. Ściągawka pada
(`herdr/sciagawka.tsv`) musi pokrywać każde wiązanie `gen_deck.py` z tymi samymi klawiszami, a każda jej zakładka mieścić się w karcie
na Decku (82 × 26) i na pełnym ekranie (103 × 30) bez przewijania i ucięć; nauka skrótów (`herdr/lib/sciagawka.py`) liczy tylko
wpisy dziennika z Decka od resetu, opanowane trafiają na osobną zakładkę, ściągawka otwiera się na zakładce pasującej do
panelu, a każdy licznik „zdarzenie/…” ma skrypt, który je zapisuje; popup
zamyka się drugim F1, ale nie autopowtarzaniem (popup w pseudoterminalu).
Osobne pliki sprawdzają: akordy pada (każdy ma wiązanie w herdr albo jest jawnie obsługiwany gdzie indziej i żaden nie
jest domyślnym skrótem Konsole, `test_pad_shortcuts.py`), komendę bez argumentów i ekran podsumowania
(`test_bootstrap.py`), motyw (`test_theme.py`), tytuł koła w obu językach (`test_wheel_title.py`), napisy popupów po polsku
i angielsku i stopki w wąskim popupie (`test_popup_texts.py`), puste i uszkodzone listy, haki, dziennik użycia i zamykanie paneli
(`test_herdr_popups.py`), kreator projektów (`test_nowy_projekt.py`; przebieg w pseudoterminalu wymaga modułu `pyte` i bez niego jest pomijany,
a z `KONZOLETO_TESTS_STRICT=1` jego brak jest błędem), grafiki skrótu „konzoleto” (`test_shortcut_art.py`), zmianę jego nazwy z „Konsole” (`test_shortcut_rename.py`), to, że Python wołany przez skrypty nie ładuje modułów z katalogu roboczego (`test_python_isolation.py`), oraz demony pada: ich logikę, instalację i cofanie,
zasadę „cudzej instalacji nie ruszamy” i wpisy Butiko (`test_daemons.py`).
Zestaw działa na neutralnych domyślnych; kontrole zawartości nakładki `private/` są pomijane, gdy jej nie ma.
**Nie sprawdzają** działania na żywym Decku (gamescope, restart Steama) ani popupów w żywym herdr.

## Licencja

Kod konzoleto jest jawny: wolno go czytać, uruchamiać, zmieniać i przekazywać dalej na warunkach licencji
[PolyForm Noncommercial 1.0.0](LICENSE), czyli do celów niekomercyjnych. Tekst licencji jest w pliku `LICENSE`
(po angielsku, bez zmian względem oryginału).

- **Dodatkowe zezwolenie autora** ([ADDITIONAL-PERMISSION.md](ADDITIONAL-PERMISSION.md)): konzoleto wolno używać jako
  terminala także do pracy zarobkowej. Zastrzeżone zostaje sprzedawanie konzoleto oraz produktów i usług na nim
  opartych; do tego potrzebna jest osobna licencja od autora.
- **Poprawki od innych** ([CONTRIBUTING.md](CONTRIBUTING.md)): przyjmujemy je tylko z oświadczeniem, że autor poprawki
  udziela właścicielowi projektu prawa do użycia jej także komercyjnie.
- **Cudze składniki zachowują własne licencje.** Schematy kolorów: Tokyo Night i Tokyo Night Day (Apache 2.0),
  Catppuccin Mocha (MIT); opis w `konsole-deck/colorschemes/NOTICE.md`. Pliki `konsole-deck/kxmlgui/*.rc` to zmienione
  kopie plików interfejsu programu Konsole (GPL w wersji 2 lub nowszej); opis w `konsole-deck/kxmlgui/NOTICE.md`.
  Czcionki, herdr ani Diktilo repo nie zawiera: instalator pobiera je po zgodzie z ich własnych wydań, na ich licencjach.

