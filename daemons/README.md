# Demony pada: salto i rado

[English](README.en.md)

Dwa małe programy w Pythonie (sama biblioteka standardowa), które czytają wbudowany kontroler Steam Decka wprost z
`hidraw` i robią to, czego Steam Input nie potrafi. Układ pada z `konsole-deck/` zakłada, że działają.

| demon | przyciski | co robi |
|---|---|---|
| **salto** | L4 / R4 (tylne łopatki, krótkie przytrzymanie 0,12 s) | poprzednia / następna aplikacja w trybie gry, jak Alt+Tab; kolejność aplikacji jest zapamiętana. L4 + R4 razem nic tu nie robi (akord zostaje wolny dla innego programu). Pilnuje też niewidocznego kursora, żeby kółko myszy nie trafiało w pasek boczny herdr |
| **rado** | R2 + lewa gałka ↑/↓ w Konsole | kółko myszy w tempie zależnym od wychylenia (Steam Input daje stałe tempo) |
| | stuknięcie R2 w Konsole | wysyła `Ctrl+Alt+L` = skok do agenta, który czeka (`herdr-focus-top-agent`, wiązanie w `herdr/config-pad.toml`) |

W trybie pulpitu (bez gamescope) oba nic nie robią. Aplikacje zamyka się z menu Steama.

## Instalacja i cofanie

```bash
bash install.sh salto              # albo: bash install.sh rado
bash install.sh salto --uninstall
```

`bash install.sh deck` instaluje oba jako kroki dodatkowe (`--no-daemons` je pomija), a w Butiko są pozycjami „Salto” i
„Rado”. Instalator (`wspolne/daemon.sh`) przed jakąkolwiek zmianą sprawdza programy (`python3`, `systemctl`, `xprop` dla
salto, `xdotool`), uruchamia testy logiki demona na Pythonie tej maszyny i sprawdza, czy demon nie jest już zainstalowany
z innego źródła. Potem wgrywa `~/.local/bin/<nazwa>.py` i usługę użytkownika `~/.config/systemd/user/<nazwa>.service`
(z kopią zapasową tego, co nadpisuje: `wspolne/kopia.sh`, stan w `~/.local/state/steamdeck/<nazwa>/`), włącza ją i
uruchamia. Odinstalowanie usuwa te pliki i przywraca kopie.

**Uprawnienia.** Żadnych: instalator nie używa `sudo`, nie zmienia grup ani reguł udev. Na SteamOS zalogowany użytkownik
ma dostęp do `hidraw` kontrolera (reguły udev Steama). Na innym systemie instalator tylko mówi, co zrobić, gdy dostępu
brak (pakiet `steam-devices` albo grupa urządzenia), i niczego sam nie zmienia.

**Steam.** rado nie dotyka Steama. salto przełącza aplikacje właściwością gamescope, a dodatkowo, **tylko za zgodą
„debug”** (`bash install.sh steam-zgoda`, opis w głównym README, „Zmiany w kliencie Steama”), mówi interfejsowi Steama
przez zdalne debugowanie CEF (`127.0.0.1:8080`), która aplikacja jest na wierzchu, żeby klawiatura ekranowa trafiała do
niej. Bez zgody instalator nie zakłada flagi zdalnego debugowania, a demon nie łączy się z CEF (sam czyta plik zgody,
więc cofnięcie zgody działa od razu). Bez terminala (Butiko) zgoda pochodzi tylko ze zmiennej `KONZOLETO_STEAM_ZGODA`
albo z zapisanego pliku.

## Demon zainstalowany z innego źródła

Ten sam demon nie może działać dwa razy, a dwa instalatory nie mogą uważać tych samych plików za swoje. Dlatego gdy
`salto.py` / `rado.py` albo ich usługa już leżą na miejscu i nie pochodzą z konzoleto (nie ma ich na liście plików
konzoleto albo zmieniły się od instalacji), instalator **nic nie zmienia** i kończy się kodem 3 z opisem; `install.sh
deck` zgłasza to i idzie dalej, a wpis demona nie trafia na listę Butiko (`butiko/wpisy.sh`). Odinstalowanie też takiej
instalacji nie rusza. `bash install.sh status` i `doctor` pokazują źródło.

Przejście na wersję z tego repo jest jawne:

```bash
bash install.sh salto --take-over
```

Przejęcie zatrzymuje tamtą usługę, odkłada jej pliki do kopii i instaluje wersję z konzoleto; `--uninstall` przywraca
poprzednią instalację. Jeśli tamtą aktualizuje sklep albo inne repo, wyłącz tam jej aktualizacje, inaczej nadpisze tę.

## Ustawienia

Opcjonalne pliki TOML, czytane przy starcie usługi; późniejszy wygrywa klucz po kluczu, błędny klucz jest pomijany z
wpisem w logu (`journalctl --user -u salto`):

1. `~/.local/share/konzoleto/overlay/<nazwa>.toml`: kopia `private/<nazwa>.toml` z klonu, wgrywana przez instalator
   (nakładka; w wydaniu publicznym jej nie ma);
2. `~/.config/konzoleto/<nazwa>.toml`: własny plik na Decku. Po zmianie: `systemctl --user restart <nazwa>`.

**salto** (`salto.toml`):

| klucz | domyślnie | znaczenie |
|---|---|---|
| `osk_top` | `["konzoleto", "konsoleto", "Konsole"]` | aplikacje (nazwa jak w Steamie), w których klawiatura ekranowa ma być u góry |
| `sidebar` | `0.32` | część szerokości ekranu zajęta przez pasek boczny herdr w Konsole; `0` = nie pilnuj |
| `park` | `[0.75, 0.5]` | gdzie odkładać niewidoczny kursor (ułamek szerokości i wysokości) |
| `ext_pad` | `"8BitDo"` | fragment nazwy zewnętrznego pada (evdev), którego przyciski `BTN_C` / `BTN_Z` działają jak L4 / R4; `""` = bez zewnętrznego pada |
| `ext_l4_macro` | `[307, 308, 310]` (8BitDo; przy innym `ext_pad` `[]`) | kody przycisków evdev, które wciśnięte razem znaczą „L4” (pady nadające L4 jako kilka przycisków naraz); `[]` = wyłączone |

**rado** (`rado.toml`):

| klucz | domyślnie | znaczenie |
|---|---|---|
| `[apps]` | `konsole = { r2 = true, rate_max = 35.0 }` | cała lista aplikacji, w których działa kółko: klasa okna (początek, małe litery) → czy wymaga R2 i najwyższe tempo w ząbkach/s |
| `tap_key` | `"ctrl+alt+l"` | klawisz wysyłany przy stuknięciu R2 (nazwa `xdotool`); `""` = bez skoku |
| `tap_app` | `"konsole"` | klasa okna, w którym działa stuknięcie |
| `dead`, `dead_off`, `full`, `rate_min`, `gamma`, `tap_max` | stałe w `rado.py` | strojenie gałki i czasu stuknięcia (`RADO_DEBUG=1` w środowisku usługi zapisuje w logu czas każdego naciśnięcia R2) |

Zmienne środowiskowe usługi: `SALTO_CONFIG` / `RADO_CONFIG` (jeden plik ustawień zamiast powyższych), `SALTO_DISPLAY`
(ekran X gamescope, domyślnie `:0`), `SALTO_CEF` (adres zdalnego debugowania, domyślnie `127.0.0.1:8080`).

## Testy

Każdy demon ma obok siebie skrypt asercji bez zależności (`test_salto.py`, `test_rado.py`): instalator uruchamia go na
Decku przed zmianą, a `tests/test_daemons.py` w zestawie repo. Ten sam plik sprawdza instalację, cofanie i zasadę „cudzej
instalacji nie ruszamy” na udawanym Decku:

```bash
python3 -B daemons/salto/test_salto.py
python3 -B -m unittest discover -s tests -p 'test_daemons.py' -v
```

Kod demonów jest w całości własny (ramki WebSocket napisane ręcznie wg RFC 6455, bez cudzych bibliotek).
