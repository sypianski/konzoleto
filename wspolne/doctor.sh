# doctor.sh — diagnostyka konzoleto (TASK-17). Do `source`; wołane przez `bash install.sh doctor [--raport]`.
#   . "$HERE/wspolne/doctor.sh"; doctor_uruchom [--raport]
# Każda kontrola kończy się wynikiem OK / UWAGA / BŁĄD / nie dotyczy i, gdy coś jest nie tak, jedną linią „co zrobić”.
# Kod wyjścia: 0, gdy nie ma BŁĘDÓW (UWAGA i „nie dotyczy” się nie liczą), 1, gdy jest choć jeden.
# Wyłącznie ODCZYT: nic się nie instaluje, nie włącza i nie restartuje; urządzeń hidraw się nie otwiera; sieci się nie woła —
# z jednym wyjątkiem: w trybie ssh (wspolne/tryb.sh) kontrola „host herdr” robi `ssh -o BatchMode=yes … true` i `command -v herdr`
# z krótkim limitem czasu (KONZOLETO_SSH_TIMEOUT, tu domyślnie 5 s); bez hasła i bez pytań.
# Poza Deckiem (VPS, desktop) kontrole Decka dają „nie dotyczy”, a nie błąd.
#
# --raport: ten sam wynik jako zwarty blok markdown do wklejenia w zgłoszeniu, ZANONIMIZOWANY (patrz _doc_anon: ścieżka domowa
# → ~, nazwa użytkownika i hosta, adresy IP i MAC, tokeny) i zapisany w ~/.local/state/konzoleto/doctor-raport.md.
# Raport nie zawiera zawartości plików konfiguracyjnych — kontrole czytają tylko stan (istnienie, wersje, aktywność usług).
#
# Zmienne dla testów: KONZOLETO_OS_RELEASE, KONZOLETO_STEAM_DIR, KONZOLETO_HIDRAW_GLOB, KONZOLETO_BIN, HERDR_URZADZENIA_TSV,
# XDG_STATE_HOME.
#
# Wszystkie teksty dla użytkownika są w blokach DOC_T_* (polski) i DOC_E_* (angielski) niżej (wzorzec jak ZAL_T_*/ZAL_E_*
# w zaleznosci.sh; wybór języka: wspolne/jezyk.sh); reszta pliku woła tylko _doc_w (kody wyników ok/uw/bl/nd są wewnętrzne).

DOC_REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
. "$DOC_REPO/wspolne/jezyk.sh"
. "$DOC_REPO/wspolne/zgoda.sh"   # tylko funkcje czytające (zgoda_stan, _zgoda_slady, _zgoda_slowo)
. "$DOC_REPO/wspolne/tryb.sh"    # tylko funkcje czytające (tryb_stan, tryb_host, wersje) i test hosta w trybie ssh
. "$DOC_REPO/wspolne/czcionka.sh" # tylko czc_stan (wgrana | systemowa | brak | nd) i CZC_FONT
. "$DOC_REPO/wspolne/konsole_version.sh"
. "$DOC_REPO/wspolne/daemon.sh"   # read-only parts only: DAEMON_NAMES, daemon_source (whose installation a pad daemon is)

# --- teksty -------------------------------------------------------------------------------------------------------
DOC_T_TYTUL='konzoleto doctor'
DOC_T_PRZEJRZYJ='Przejrzyj przed wysłaniem: raport jest anonimizowany automatycznie (bez nazwy użytkownika, nazw hostów, adresów IP/MAC, tokenów i zawartości plików konfiguracyjnych), ale sprawdź go sam, zanim go wkleisz.'
DOC_T_ET_OK='OK'
DOC_T_ET_UW='UWAGA'
DOC_T_ET_BL='BŁĄD'
DOC_T_ET_ND='nie dotyczy'
DOC_T_CO='co zrobić:'
DOC_T_PODSUMOWANIE='Podsumowanie: %s OK, %s UWAGA, %s BŁĄD, %s nie dotyczy.'
DOC_T_ZAPISANO='Raport zapisany też w: %s'
DOC_T_BLAD_ZAPISU='Nie udało się zapisać kopii raportu w: %s'
DOC_T_NIEZNANA_OPCJA='doctor: nieznana opcja „%s” (dozwolone: --raport)'
DOC_T_POMOC='Użycie: bash install.sh doctor [--raport]'

DOC_T_N_WERSJA='wersja konzoleto'
DOC_T_D_WERSJA='%s, commit klonu: %s'
DOC_T_BRAK_GITA='brak gita'
DOC_T_C_BRAK_VERSION='uruchom doctor z klonu repo konzoleto (brak pliku VERSION)'
DOC_T_N_SYSTEM='system'
DOC_T_D_STEAMOS='SteamOS %s (wariant %s, build %s)'
DOC_T_D_INNY_SYSTEM='%s (to nie SteamOS)'
DOC_T_D_NIEZNANY_SYSTEM='nie udało się odczytać wersji systemu'
DOC_T_N_KONSOLE='Konsole'
DOC_T_D_KONSOLE_OK='%s (kopie pasków kxmlgui są pod %s)'
DOC_T_D_KONSOLE_INNA='%s, a kopie pasków kxmlgui są pod %s'
DOC_T_C_KONSOLE_INNA='paski narzędzi mogą zostać widoczne (reszta ustawień działa); podaj wersję w zgłoszeniu — kopie kxmlgui/*.rc trzeba przygotować pod tę wersję'
DOC_T_D_KONSOLE_NIEZNANA='nie udało się odczytać wersji (konsole --version)'
DOC_T_C_KONSOLE_NIEZNANA='sprawdź, czy Konsole jest zainstalowana (Deck: powinna być)'
DOC_T_D_BRAK_KONSOLE='Konsole nie jest zainstalowana'
DOC_T_N_STEAM='Steam'
DOC_T_D_STEAM='klient %s, zdalne debugowanie CEF %s'
DOC_T_D_CEF_JEST='włączone (plik znacznika jest)'
DOC_T_D_CEF_BRAK='wyłączone (brak pliku znacznika)'
DOC_T_C_CEF_BRAK='frapo nie otworzy klawiatury ekranowej: bash install.sh steam-zgoda (zgoda „debug” zakłada znacznik) i zrestartuj Steama'
DOC_T_D_CEF_BEZ_ZGODY='wyłączone (bez zgody na zdalne debugowanie; zgoda: bash install.sh steam-zgoda)'
DOC_T_D_CEF_NIE_NASLUCHUJE='znacznik jest, ale Steam nie nasłuchuje na 127.0.0.1:8080 (port zdalnego debugowania)'
DOC_T_C_CEF_NIE_NASLUCHUJE='zrestartuj Steama (flaga działa dopiero od jego następnego startu) albo uruchom Steama, jeśli jest wyłączony'
DOC_T_D_PORT_NIESPRAWDZONY='port debugowania nie sprawdzony (brak ss)'
DOC_T_D_BRAK_STEAMA='nie znaleziono Steama (~/.local/share/Steam)'
DOC_T_D_WERSJA_NIEZNANA='nieznana'
DOC_T_N_LATKI='łatki Steama'
DOC_T_D_LATKA_OK='nałożone (klawisz „Wklej”, ≡ chowa klawiaturę ekranową)'
DOC_T_D_LATKA_COFNIETE='cofnięte (aktualizacja klienta Steama przywróciła oryginalne pliki)'
DOC_T_C_LATKA_COFNIETE='uruchom aktualizację konzoleto („Aktualizuj” w Butiko albo bash install.sh deck), żeby nałożyć łatki ponownie przy najbliższym restarcie Steama; od razu: bash ~/.config/konsole-deck/steam-input/uklad.sh teraz (restartuje Steama)'
DOC_T_C_LATKA_BEZ_ZGODY='bez zgody na łatki nie nałożę ich ponownie; zgoda: bash install.sh steam-zgoda'
DOC_T_D_LATKA_NIGDY='jeszcze nie nałożone'
DOC_T_C_LATKA_NIGDY='nałoży je najbliższe wgranie układu (usługa konzoleto-uklad); od razu: bash ~/.config/konsole-deck/steam-input/uklad.sh teraz (restartuje Steama)'
DOC_T_D_LATKA_NIE_NAKLADANE='nie nałożone (bez zgody na łatki klienta Steama; zgoda: bash install.sh steam-zgoda)'
DOC_T_D_LATKA_NIE_SPRAWDZONE='nie sprawdzono (brak python3)'
DOC_T_N_ZGODA='zgoda na zmiany w Steamie'
DOC_T_D_ZGODA='debugowanie CEF: %s, łatki: %s, restart: %s'
DOC_T_D_ZGODA_MIGRACJA='%s (instalacja sprzed zgód: najbliższa aktualizacja przyjmie zgodę na wszystkie trzy)'
DOC_T_C_ZGODA_BRAK='zdecyduj: bash install.sh steam-zgoda (bez zgody: ≡ nie otwiera klawiatury, brak łatek, układ pada wgrywasz sam)'
DOC_T_D_FRAPO_BEZ_ZGODY='wyłączona — bez zgody na zdalne debugowanie Steama frapo nie ma nic do zrobienia'
DOC_T_C_UKLAD_CZEKA_BEZ_ZGODY='bez zgody na samoczynny restart Steama: zastosuj sam: bash ~/.config/konsole-deck/steam-input/uklad.sh teraz (restartuje Steama) albo daj zgodę: bash install.sh steam-zgoda'
DOC_T_D_LATKA_NIEZNANA='nie znalazłem pliku steamui z kodem klawiatury ekranowej (nowy build Steama albo Steam nie był jeszcze uruchomiony)'
DOC_T_N_USLUGA='usługa %s'
DOC_T_D_USLUGA_BRAK='nie jest zainstalowana'
DOC_T_C_USLUGA_BRAK='uruchom bash install.sh deck (albo „Aktualizuj” w Butiko)'
DOC_T_D_USLUGA_DZIALA='działa (%s)'
DOC_T_D_USLUGA_CZEKA='bez zadania do wykonania (%s) — to normalne'
DOC_T_D_USLUGA_WYLACZONA='działa, ale nie startuje po ponownym uruchomieniu (%s)'
DOC_T_C_USLUGA_WLACZ='systemctl --user enable %s.service'
DOC_T_D_USLUGA_NIE='nie działa (%s, %s)'
DOC_T_C_USLUGA_RESTART='systemctl --user restart %s.service; przyczyna: journalctl --user -u %s.service'
DOC_T_D_USLUGA_ZEW_BRAK='nie zainstalowana (demon spoza tego repo)'
# co przestaje działać, gdy demona brakuje (jedno zdanie na demona; dopisywane do linii usługi, TASK-20)
DOC_T_BEZ_FRAPO='bez niego stuknięcie ≡ nie otworzy klawiatury ekranowej (przytrzymanie ≡ i reszta układu działają)'
DOC_T_BEZ_SALTO='bez niego L4/R4 nie przełączą aplikacji'
DOC_T_D_DAEMON_MISSING='nie zainstalowana'
DOC_T_C_DAEMON_MISSING='bash install.sh %s (albo pozycja „%s” w Butiko)'
DOC_T_SOURCE_OURS=' [źródło: to repo]'
DOC_T_SOURCE_OTHER=' [źródło: inna instalacja, nie konzoleto]'
DOC_T_SALTO_NO_CONSENT='; bez zgody „debug” nie mówi Steamowi, która aplikacja jest na wierzchu (bash install.sh steam-zgoda)'
DOC_T_BEZ_RADO='bez niego R2 + lewa gałka ↑/↓ nie przewija, a stuknięcie R2 nie skacze do agenta, który czeka'
DOC_T_BEZ_INNY='bez niego odpowiednie przyciski pada nie działają'
DOC_T_N_SYSTEMD='usługi systemd użytkownika'
DOC_T_D_BRAK_SYSTEMCTL='brak systemctl (pominięto)'
DOC_T_D_BRAK_SESJI='nie ma sesji systemd użytkownika (np. ssh bez dbus) — usług nie sprawdzono'
DOC_T_C_BRAK_SESJI='uruchom doctor w terminalu na Decku (Konsole) albo po zalogowaniu przez pełną sesję'
DOC_T_N_HIDRAW='grupa input i hidraw'
DOC_T_D_HIDRAW_OK='%s urządzeń hidraw do odczytu, grupa input: %s'
DOC_T_D_HIDRAW_BRAK_DOSTEPU='odczyt hidraw: %s z %s urządzeń; grupa input: %s'
DOC_T_C_HIDRAW='frapo i demony pada nie zobaczą przycisków: sudo usermod -aG input "$USER" i zaloguj się od nowa'
DOC_T_D_BRAK_HIDRAW='nie ma urządzeń /dev/hidraw*'
DOC_T_TAK='tak'
DOC_T_NIE='nie'
DOC_T_N_MIKROFON='mikrofon'
DOC_T_D_MIKROFON_OK='wykryty'
DOC_T_D_MIKROFON_BRAK='nie wykryto (arecord -l / pactl list sources short)'
DOC_T_D_MIKROFON_NIESPRAWDZONY='nie sprawdzono (brak arecord i pactl)'
DOC_T_N_CZCIONKA='czcionka'
DOC_T_D_CZCIONKA_OK='%s jest zainstalowana (%s)'
DOC_T_CZC_WGRANA='wgrana przez konzoleto'
DOC_T_CZC_SYSTEMOWA='systemowa albo użytkownika, nie z konzoleto'
DOC_T_D_CZCIONKA_BRAK='brak czcionki %s — Konsole użyje zastępczej'
DOC_T_C_CZCIONKA='bash %s/install.sh czcionka (pobierze ją za zgodą z wydań Nerd Fonts, licencja SIL OFL, suma SHA256 sprawdzana przed rozpakowaniem) i uruchom Konsole od nowa'
DOC_T_D_BRAK_FCLIST='brak fc-list (nie sprawdzono)'
DOC_T_N_ZAL='zależności (%s)'
DOC_T_D_ZAL_OK='wszystkie na miejscu'
DOC_T_D_ZAL_WYMAGANE='brakuje wymaganych: %s'
DOC_T_D_ZAL_ZALECANE='brakuje zalecanych: %s'
DOC_T_C_ZAL='%s'
DOC_T_N_UKLAD='układ pada (Steam Input)'
DOC_T_D_UKLAD_AKTUALNY='aktualny'
DOC_T_D_UKLAD_CZEKA='nowy układ czeka na restart Steama'
DOC_T_C_UKLAD_CZEKA='restart zrobi usługa konzoleto-uklad, gdy w trybie gry nic nie jest otwarte; od razu: bash ~/.config/konsole-deck/steam-input/uklad.sh teraz'
DOC_T_D_UKLAD_BRAK='nie zastosowany'
DOC_T_C_UKLAD_BRAK='uruchom bash install.sh deck (albo „Aktualizuj” w Butiko)'
DOC_T_D_UKLAD_NIEZNANY='nie udało się odczytać stanu'
DOC_T_N_HERDR='herdr'
DOC_T_D_HERDR_OK='%s, serwer odpowiada'
DOC_T_D_HERDR_BEZ_SERWERA='%s, ale serwer nie odpowiada'
DOC_T_C_HERDR_BEZ_SERWERA='uruchom herdr (sam serwer wstaje z pierwszą sesją) i powtórz doctor'
DOC_T_D_HERDR_BRAK='nie ma herdr (ani w PATH, ani w ~/.local/bin)'
DOC_T_C_HERDR_BRAK='zainstaluj herdr (README, „Maszyna z herdr”); skrypty herdr-* bez niego nic nie otworzą'
DOC_T_D_HERDR_ND='nie ma herdr ani podlinkowanych skryptów (to nie maszyna z herdr)'
DOC_T_N_SKRYPTY='skrypty herdr-*'
DOC_T_D_SKRYPTY='%s z %s podlinkowanych do %s'
DOC_T_C_SKRYPTY='uruchom bash install.sh host (ponownie podlinkuje skrypty)'
DOC_T_N_TRYB='tryb (skąd herdr)'
DOC_T_D_TRYB_NIE='nie wybrano (zachowanie domyślne)'
DOC_T_D_TRYB_LOKALNIE='lokalnie — herdr na tym urządzeniu'
DOC_T_D_TRYB_SSH='ssh — herdr na hoście %s'
DOC_T_D_TRYB_BRAK='brak — bez herdr; akordy pada nie są obsługiwane'
DOC_T_C_TRYB_BRAK='uruchom bash install.sh tryb i wybierz lokalnie albo ssh'
DOC_T_D_TRYB_ZLY='nieznana wartość w ~/.config/konzoleto/tryb (dozwolone: lokalnie, ssh, brak)'
DOC_T_C_TRYB_ZLY='bash install.sh tryb lokalnie | ssh | brak (albo --usun)'
DOC_T_N_HOST_HERDR='host herdr'
DOC_T_N_HERDR_LOKALNIE='herdr lokalnie'
DOC_T_D_HL_OK='%s (zgodna z przypiętą %s)'
DOC_T_D_HL_INNA='%s, a przypięta to %s'
DOC_T_C_HL_INNA='bash install.sh herdr-lokalnie (wraca do przypiętej wersji)'
DOC_T_D_HL_BRAK='brak herdr w %s'
DOC_T_C_HL_BRAK='bash install.sh herdr-lokalnie'
DOC_T_N_AGENT='agent AI'
DOC_T_D_AGENT_OK='polecenie claude jest w PATH (inny agent też działa — herdr uruchamia to, co mu wskażesz)'
DOC_T_D_AGENT_BRAK='nie ma polecenia claude w PATH'
DOC_T_C_AGENT_BRAK='herdr uruchamia agenta, którego instalujesz i logujesz sam (np. Claude Code — polecenie claude — albo inny agent w PATH)'
DOC_T_N_URZADZENIA='urządzenia (herdr-urzadzenie)'
DOC_T_D_URZADZENIA='tabela urzadzenia.tsv: %s (adresy ukryte)'
DOC_T_D_URZADZENIA_BRAK='brak tabeli urzadzenia.tsv (urządzenie poznaje się po LC_URZADZENIE z ssh)'
DOC_T_D_URZADZENIA_PUSTA='tabela urzadzenia.tsv jest pusta'
DOC_T_D_NIE_DECK='to nie Deck'

# --- texts (English; same keys, see jezyk.sh) ---------------------------------------------------------------------
DOC_E_TYTUL='konzoleto doctor'
DOC_E_PRZEJRZYJ='Review before sending: the report is anonymised automatically (no user name, host names, IP/MAC addresses, tokens or config file contents), but check it yourself before pasting it.'
DOC_E_ET_OK='OK'
DOC_E_ET_UW='WARNING'
DOC_E_ET_BL='ERROR'
DOC_E_ET_ND='n/a'
DOC_E_CO='what to do:'
DOC_E_PODSUMOWANIE='Summary: %s OK, %s WARNING, %s ERROR, %s n/a.'
DOC_E_ZAPISANO='Report also saved in: %s'
DOC_E_BLAD_ZAPISU='Could not save a copy of the report in: %s'
DOC_E_NIEZNANA_OPCJA='doctor: unknown option "%s" (allowed: --raport)'
DOC_E_POMOC='Usage: bash install.sh doctor [--raport]'

DOC_E_N_WERSJA='konzoleto version'
DOC_E_D_WERSJA='%s, clone commit: %s'
DOC_E_BRAK_GITA='no git'
DOC_E_C_BRAK_VERSION='run doctor from a konzoleto repo clone (the VERSION file is missing)'
DOC_E_N_SYSTEM='system'
DOC_E_D_STEAMOS='SteamOS %s (variant %s, build %s)'
DOC_E_D_INNY_SYSTEM='%s (not SteamOS)'
DOC_E_D_NIEZNANY_SYSTEM='could not read the system version'
DOC_E_N_KONSOLE='Konsole'
DOC_E_D_KONSOLE_OK='%s (the kxmlgui toolbar copies are for %s)'
DOC_E_D_KONSOLE_INNA='%s, but the kxmlgui toolbar copies are for %s'
DOC_E_C_KONSOLE_INNA='the toolbars may stay visible (the other settings work); include the version in your report — the kxmlgui/*.rc copies have to be prepared for this version'
DOC_E_D_KONSOLE_NIEZNANA='could not read the version (konsole --version)'
DOC_E_C_KONSOLE_NIEZNANA='check that Konsole is installed (it should be on a Deck)'
DOC_E_D_BRAK_KONSOLE='Konsole is not installed'
DOC_E_N_STEAM='Steam'
DOC_E_D_STEAM='client %s, CEF remote debugging %s'
DOC_E_D_CEF_JEST='enabled (the marker file exists)'
DOC_E_D_CEF_BRAK='disabled (no marker file)'
DOC_E_C_CEF_BRAK='frapo will not be able to open the on-screen keyboard: bash install.sh steam-zgoda (the "debug" consent creates the marker) and restart Steam'
DOC_E_D_CEF_BEZ_ZGODY='disabled (no consent to remote debugging; to consent: bash install.sh steam-zgoda)'
DOC_E_D_CEF_NIE_NASLUCHUJE='the marker exists, but Steam is not listening on 127.0.0.1:8080 (the remote debugging port)'
DOC_E_C_CEF_NIE_NASLUCHUJE='restart Steam (the flag only takes effect from its next start) or start Steam if it is not running'
DOC_E_D_PORT_NIESPRAWDZONY='debugging port not checked (no ss)'
DOC_E_D_BRAK_STEAMA='Steam not found (~/.local/share/Steam)'
DOC_E_D_WERSJA_NIEZNANA='unknown'
DOC_E_N_LATKI='Steam patches'
DOC_E_D_LATKA_OK='applied (the "Paste" key, ≡ hides the on-screen keyboard)'
DOC_E_D_LATKA_COFNIETE='reverted (a Steam client update restored the original files)'
DOC_E_C_LATKA_COFNIETE='run a konzoleto update ("Update" in Butiko or bash install.sh deck) to reapply the patches at the next Steam restart; right away: bash ~/.config/konsole-deck/steam-input/uklad.sh teraz (restarts Steam)'
DOC_E_C_LATKA_BEZ_ZGODY='without consent to the patches I will not reapply them; to consent: bash install.sh steam-zgoda'
DOC_E_D_LATKA_NIGDY='not applied yet'
DOC_E_C_LATKA_NIGDY='the next layout application will apply them (konzoleto-uklad service); right away: bash ~/.config/konsole-deck/steam-input/uklad.sh teraz (restarts Steam)'
DOC_E_D_LATKA_NIE_NAKLADANE='not applied (no consent to Steam client patches; to consent: bash install.sh steam-zgoda)'
DOC_E_D_LATKA_NIE_SPRAWDZONE='not checked (no python3)'
DOC_E_N_ZGODA='consent to Steam changes'
DOC_E_D_ZGODA='CEF debugging: %s, patches: %s, restart: %s'
DOC_E_D_ZGODA_MIGRACJA='%s (installation from before consents: the next update will take it as consent to all three)'
DOC_E_C_ZGODA_BRAK='decide: bash install.sh steam-zgoda (without consent: ≡ does not open the keyboard, no patches, you apply the pad layout yourself)'
DOC_E_D_FRAPO_BEZ_ZGODY='disabled — without consent to Steam remote debugging frapo has nothing to do'
DOC_E_C_UKLAD_CZEKA_BEZ_ZGODY='no consent to the automatic Steam restart: apply it yourself: bash ~/.config/konsole-deck/steam-input/uklad.sh teraz (restarts Steam) or give consent: bash install.sh steam-zgoda'
DOC_E_D_LATKA_NIEZNANA='could not find the steamui file with the on-screen keyboard code (a new Steam build, or Steam has not been started yet)'
DOC_E_N_USLUGA='service %s'
DOC_E_D_USLUGA_BRAK='is not installed'
DOC_E_C_USLUGA_BRAK='run bash install.sh deck (or "Update" in Butiko)'
DOC_E_D_USLUGA_DZIALA='running (%s)'
DOC_E_D_USLUGA_CZEKA='nothing to do (%s) — this is normal'
DOC_E_D_USLUGA_WYLACZONA='running, but will not start after a reboot (%s)'
DOC_E_C_USLUGA_WLACZ='systemctl --user enable %s.service'
DOC_E_D_USLUGA_NIE='not running (%s, %s)'
DOC_E_C_USLUGA_RESTART='systemctl --user restart %s.service; cause: journalctl --user -u %s.service'
DOC_E_D_USLUGA_ZEW_BRAK='not installed (a daemon from outside this repo)'
DOC_E_BEZ_FRAPO='without it a tap of ≡ will not open the on-screen keyboard (holding ≡ and the rest of the layout work)'
DOC_E_BEZ_SALTO='without it L4/R4 will not switch apps'
DOC_E_D_DAEMON_MISSING='not installed'
DOC_E_C_DAEMON_MISSING='bash install.sh %s (or the "%s" entry in Butiko)'
DOC_E_SOURCE_OURS=' [source: this repo]'
DOC_E_SOURCE_OTHER=' [source: another installation, not konzoleto]'
DOC_E_SALTO_NO_CONSENT='; without the consent "debug" it does not tell Steam which app is on top (bash install.sh steam-zgoda)'
DOC_E_BEZ_RADO='without it R2 + left stick ↑/↓ will not scroll, and a tap of R2 will not jump to the agent that is waiting'
DOC_E_BEZ_INNY='without it the matching pad buttons do not work'
DOC_E_N_SYSTEMD='systemd user services'
DOC_E_D_BRAK_SYSTEMCTL='no systemctl (skipped)'
DOC_E_D_BRAK_SESJI='there is no systemd user session (e.g. ssh without dbus) — services were not checked'
DOC_E_C_BRAK_SESJI='run doctor in a terminal on the Deck (Konsole) or after logging in with a full session'
DOC_E_N_HIDRAW='input group and hidraw'
DOC_E_D_HIDRAW_OK='%s hidraw devices readable, input group: %s'
DOC_E_D_HIDRAW_BRAK_DOSTEPU='hidraw read access: %s of %s devices; input group: %s'
DOC_E_C_HIDRAW='frapo and the pad daemons will not see the buttons: sudo usermod -aG input "$USER" and log in again'
DOC_E_D_BRAK_HIDRAW='there are no /dev/hidraw* devices'
DOC_E_TAK='yes'
DOC_E_NIE='no'
DOC_E_N_MIKROFON='microphone'
DOC_E_D_MIKROFON_OK='detected'
DOC_E_D_MIKROFON_BRAK='not detected (arecord -l / pactl list sources short)'
DOC_E_D_MIKROFON_NIESPRAWDZONY='not checked (no arecord or pactl)'
DOC_E_N_CZCIONKA='font'
DOC_E_D_CZCIONKA_OK='%s is installed (%s)'
DOC_E_CZC_WGRANA='installed by konzoleto'
DOC_E_CZC_SYSTEMOWA='system or user font, not from konzoleto'
DOC_E_D_CZCIONKA_BRAK='font %s is missing — Konsole will use a fallback'
DOC_E_C_CZCIONKA='bash %s/install.sh czcionka (downloads it with consent from the Nerd Fonts releases, SIL OFL licence, SHA256 checked before unpacking) and restart Konsole'
DOC_E_D_BRAK_FCLIST='no fc-list (not checked)'
DOC_E_N_ZAL='dependencies (%s)'
DOC_E_D_ZAL_OK='all present'
DOC_E_D_ZAL_WYMAGANE='missing required: %s'
DOC_E_D_ZAL_ZALECANE='missing recommended: %s'
DOC_E_C_ZAL='%s'
DOC_E_N_UKLAD='pad layout (Steam Input)'
DOC_E_D_UKLAD_AKTUALNY='up to date'
DOC_E_D_UKLAD_CZEKA='a new layout is waiting for a Steam restart'
DOC_E_C_UKLAD_CZEKA='the konzoleto-uklad service will restart Steam when nothing is open in Game Mode; to do it right away: bash ~/.config/konsole-deck/steam-input/uklad.sh teraz'
DOC_E_D_UKLAD_BRAK='not applied'
DOC_E_C_UKLAD_BRAK='run bash install.sh deck (or "Update" in Butiko)'
DOC_E_D_UKLAD_NIEZNANY='could not read the state'
DOC_E_N_HERDR='herdr'
DOC_E_D_HERDR_OK='%s, the server responds'
DOC_E_D_HERDR_BEZ_SERWERA='%s, but the server does not respond'
DOC_E_C_HERDR_BEZ_SERWERA='start herdr (the server comes up with the first session) and run doctor again'
DOC_E_D_HERDR_BRAK='there is no herdr (neither in PATH nor in ~/.local/bin)'
DOC_E_C_HERDR_BRAK='install herdr (README, "Machine with herdr"); the herdr-* scripts will not open anything without it'
DOC_E_D_HERDR_ND='there is no herdr and no linked scripts (this is not a herdr machine)'
DOC_E_N_SKRYPTY='herdr-* scripts'
DOC_E_D_SKRYPTY='%s of %s linked into %s'
DOC_E_C_SKRYPTY='run bash install.sh host (it links the scripts again)'
DOC_E_N_TRYB='mode (where herdr comes from)'
DOC_E_D_TRYB_NIE='not chosen (default behaviour)'
DOC_E_D_TRYB_LOKALNIE='lokalnie — herdr on this device'
DOC_E_D_TRYB_SSH='ssh — herdr on host %s'
DOC_E_D_TRYB_BRAK='brak — no herdr; pad chords are not handled'
DOC_E_C_TRYB_BRAK='run bash install.sh tryb and choose lokalnie or ssh'
DOC_E_D_TRYB_ZLY='unknown value in ~/.config/konzoleto/tryb (allowed: lokalnie, ssh, brak)'
DOC_E_C_TRYB_ZLY='bash install.sh tryb lokalnie | ssh | brak (or --usun)'
DOC_E_N_HOST_HERDR='herdr host'
DOC_E_N_HERDR_LOKALNIE='local herdr'
DOC_E_D_HL_OK='%s (matches the pinned %s)'
DOC_E_D_HL_INNA='%s, but the pinned one is %s'
DOC_E_C_HL_INNA='bash install.sh herdr-lokalnie (goes back to the pinned version)'
DOC_E_D_HL_BRAK='no herdr in %s'
DOC_E_C_HL_BRAK='bash install.sh herdr-lokalnie'
DOC_E_N_AGENT='AI agent'
DOC_E_D_AGENT_OK='the claude command is in PATH (another agent works too — herdr starts whatever you point it at)'
DOC_E_D_AGENT_BRAK='there is no claude command in PATH'
DOC_E_C_AGENT_BRAK='herdr starts an agent that you install and log in to yourself (e.g. Claude Code — the claude command — or another agent in PATH)'
DOC_E_N_URZADZENIA='devices (herdr-urzadzenie)'
DOC_E_D_URZADZENIA='table urzadzenia.tsv: %s (addresses hidden)'
DOC_E_D_URZADZENIA_BRAK='no urzadzenia.tsv table (the device is recognised from LC_URZADZENIE sent by ssh)'
DOC_E_D_URZADZENIA_PUSTA='the urzadzenia.tsv table is empty'
DOC_E_D_NIE_DECK='this is not a Deck'

jezyk_wybierz DOC

FONT_DOCTOR=$CZC_FONT   # jedna nazwa dla instalatora, doctora i profilu Konsole (wspolne/czcionka.sh; test pilnuje Deck.profile)

DOC_LINES=() DOC_N_OK=0 DOC_N_UW=0 DOC_N_BL=0 DOC_N_ND=0

# _doc_w KOD NAZWA SZCZEGÓŁ [CO_ZROBIĆ]; KOD: ok | uw | bl | nd
_doc_w() {
  local k=$1 n=$2 d=$3 c=${4:-} et
  case $k in
    ok) DOC_N_OK=$((DOC_N_OK + 1)); et=$DOC_T_ET_OK ;;
    uw) DOC_N_UW=$((DOC_N_UW + 1)); et=$DOC_T_ET_UW ;;
    bl) DOC_N_BL=$((DOC_N_BL + 1)); et=$DOC_T_ET_BL ;;
    *)  DOC_N_ND=$((DOC_N_ND + 1)); et=$DOC_T_ET_ND ;;
  esac
  DOC_LINES+=("[$et] $n: $d")
  case $k in uw|bl) [ -z "$c" ] || DOC_LINES+=("    → $DOC_T_CO $c") ;; esac
}

# --- anonimizacja (tylko dla --raport) ------------------------------------------------------------------------------------
_doc_esc() { printf '%s' "$1" | sed 's/[][\.*^$/+?(){}|]/\\&/g'; }

# _doc_ssh_wartosci → linie „host:WARTOŚĆ” / „user:WARTOŚĆ” z bloku `# >>> konzoleto … # <<< konzoleto` w ~/.ssh/config (Host,
# HostName, User). Czyta tylko ten blok i tylko w pamięci; reszty pliku (inne hosty użytkownika) nie dotyka.
_doc_ssh_wartosci() {
  local cfg=${HOME:-/nonexistent}/.ssh/config k v
  [ -r "$cfg" ] || return 0
  sed -n '/^# >>> konzoleto/,/^# <<< konzoleto/p' "$cfg" 2>/dev/null | while read -r k v _; do
    v=${v//\"/}
    case ${k,,} in
      host|hostname) printf 'host:%s\n' "$v" ;;
      user)          printf 'user:%s\n' "$v" ;;
    esac
  done
}

# stdin → stdout. Kolejność: ścieżka domowa, nazwa użytkownika i hosta (krótkie nazwy tylko jako całe słowa, bez „deck”/„root”/„steamdeck”/
# „localhost”: to domyślne, nieosobowe nazwy, a słowo „deck” jest też nazwą programu), alias/HostName/User z bloku konzoleto
# w ~/.ssh/config (także krótka etykieta nazwy DNS), IPv4, IPv6, MAC, tokeny, wzorzec `słowo@słowo`, a w wierszach o ssh/hoście
# także nazwy DNS (≥ 2 etykiety, TLD z liter; wersje typu 25.04.3 i nazwy plików typu install.sh zostają).
_doc_anon() {
  local home user host e=() w x th l
  local lista=()
  home=${HOME:-}; user=${USER:-$(id -un 2>/dev/null || true)}
  host=$(hostname 2>/dev/null || uname -n 2>/dev/null || true)
  [ "${#home}" -gt 1 ] && e+=(-e "s/$(_doc_esc "$home")/~/g")
  lista=("user:$user" "host:$host" "host:${host%%.*}")
  if declare -F tryb_host >/dev/null 2>&1; then   # host z pliku trybu (może być „user@host”)
    th=$(tryb_host 2>/dev/null || true); lista+=("host:$th")
  fi
  while IFS= read -r l; do
    [ -n "$l" ] || continue
    lista+=("$l")
    x=${l#*:}   # DNS (z literą i kropką): maskujemy też krótką etykietę („moj-serwer” z „moj-serwer.example.org”)
    case $x in *.*[A-Za-z]*|*[A-Za-z]*.*) lista+=("${l%%:*}:${x%%.*}") ;; esac
  done < <(_doc_ssh_wartosci)
  for w in "${lista[@]}"; do
    x=${w#*:}
    case $x in ""|deck|root|steamdeck|localhost|konzoleto-host) continue ;; esac
    [ "${#x}" -ge 3 ] || continue
    x=$(_doc_esc "$x")
    if [ "${#x}" -ge 5 ]; then   # dłuższa nazwa: maskujemy każde wystąpienie (także w „nazwa-123”)
      e+=(-e "s/$x/<${w%%:*}>/g")
    else   # krótka: tylko całe słowa, żeby nie psuć zwykłych (np. „konsole-deck”)
      # dwa przebiegi, bo sąsiednie wystąpienia dzielą znak graniczny
      e+=(-e "s/(^|[^A-Za-z0-9_-])$x([^A-Za-z0-9_-]|\$)/\\1<${w%%:*}>\\2/g" -e "s/(^|[^A-Za-z0-9_-])$x([^A-Za-z0-9_-]|\$)/\\1<${w%%:*}>\\2/g")
    fi
  done
  sed -E ${e[@]+"${e[@]}"} \
    -e 's/([0-9]{1,3}\.){3}[0-9]{1,3}/<ukryte>/g' \
    -e 's/([0-9A-Fa-f]{1,4}:){3,7}[0-9A-Fa-f]{1,4}/<ukryte>/g' \
    -e 's/([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}/<ukryte>/g' \
    -e 's/(token|secret|password|passwd|api[_-]?key)([=: ]+)[^ ]+/\1\2<ukryte>/Ig' \
    -e 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9][A-Za-z0-9._-]*/<user>@<host>/g' |
  awk '
    BEGIN {
      n = split("sh md tsv toml json service conf py js txt log env profile desktop vdf socket timer pub dev", L, " ")
      for (i = 1; i <= n; i++) rozsz[L[i]] = 1
      dozw["github.com"] = 1
    }
    tolower($0) ~ /ssh|host/ {
      out = ""; s = $0
      while (match(s, /[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+/)) {
        tok = substr(s, RSTART, RLENGTH); pre = substr(s, 1, RSTART - 1); s = substr(s, RSTART + RLENGTH)
        m = split(tok, P, "."); last = P[m]
        if (last ~ /^[A-Za-z][A-Za-z]+$/ && !(m == 2 && (last in rozsz)) && !(tolower(tok) in dozw)) tok = "<host>"
        out = out pre tok
      }
      $0 = out s
    }
    { print }'
}

# --- kontrole -------------------------------------------------------------------------------------------------------------
_doc_deck() {
  _zal_czy_steamos || [ -f "$HOME/.local/share/konsole/Deck.profile" ] || [ -f "$HOME/.config/systemd/user/frapo.service" ]
}

_doc_bin() { printf '%s' "${KONZOLETO_BIN:-$HOME/.local/bin}"; }

_doc_host() {
  [ -z "$(herdr_path)" ] || return 0
  local f l
  for f in "$DOC_REPO"/herdr/bin/*; do
    [ -f "$f" ] || continue
    l=$(_doc_bin)/${f##*/}
    [ -L "$l" ] && return 0
  done
  return 1
}

_doc_os_val() { { sed -n "s/^$1=//p" "${KONZOLETO_OS_RELEASE:-/etc/os-release}" 2>/dev/null || true; } | head -1 | tr -d '"'; }

_doc_wersja_konsole() {
  command -v konsole >/dev/null 2>&1 || return 0
  local v
  v=$(QT_QPA_PLATFORM=offscreen timeout 10 konsole --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+(\.[0-9]+)?' | head -1) || true
  printf '%s' "$v"
}

_doc_k_wersja() {
  local v c
  v=$(head -1 "$DOC_REPO/VERSION" 2>/dev/null || true)
  if [ -z "$v" ]; then _doc_w bl "$DOC_T_N_WERSJA" "?" "$DOC_T_C_BRAK_VERSION"; return; fi
  c=$DOC_T_BRAK_GITA
  if command -v git >/dev/null 2>&1; then c=$(git -C "$DOC_REPO" rev-parse --short HEAD 2>/dev/null) || c=$DOC_T_BRAK_GITA; fi
  _doc_w ok "$DOC_T_N_WERSJA" "$(printf "$DOC_T_D_WERSJA" "$v" "$c")"
}

_doc_k_system() {
  local id pretty ver var bid
  id=$(_doc_os_val ID)
  if [ -z "$id" ]; then _doc_w uw "$DOC_T_N_SYSTEM" "$DOC_T_D_NIEZNANY_SYSTEM"; return; fi
  if _zal_czy_steamos; then
    ver=$(_doc_os_val VERSION_ID); var=$(_doc_os_val VARIANT_ID); bid=$(_doc_os_val BUILD_ID)
    _doc_w ok "$DOC_T_N_SYSTEM" "$(printf "$DOC_T_D_STEAMOS" "${ver:-?}" "${var:-?}" "${bid:-?}")"
  else
    pretty=$(_doc_os_val PRETTY_NAME)
    _doc_w nd "$DOC_T_N_SYSTEM" "$(printf "$DOC_T_D_INNY_SYSTEM" "${pretty:-$id}")"
  fi
}

_doc_k_konsole() {
  local baz bie
  if ! command -v konsole >/dev/null 2>&1; then
    if _doc_deck; then _doc_w uw "$DOC_T_N_KONSOLE" "$DOC_T_D_BRAK_KONSOLE" "$DOC_T_C_KONSOLE_NIEZNANA"; else _doc_w nd "$DOC_T_N_KONSOLE" "$DOC_T_D_BRAK_KONSOLE"; fi
    return
  fi
  baz=$(konsole_versions "$DOC_REPO/konsole-deck/kxmlgui/KONSOLE_WERSJA")
  bie=$(_doc_wersja_konsole)
  if [ -z "$bie" ]; then _doc_w uw "$DOC_T_N_KONSOLE" "$DOC_T_D_KONSOLE_NIEZNANA" "$DOC_T_C_KONSOLE_NIEZNANA"
  elif ! konsole_version_known "$bie" "$DOC_REPO/konsole-deck/kxmlgui/KONSOLE_WERSJA"; then
    _doc_w uw "$DOC_T_N_KONSOLE" "$(printf "$DOC_T_D_KONSOLE_INNA" "$bie" "$baz")" "$DOC_T_C_KONSOLE_INNA"
  else _doc_w ok "$DOC_T_N_KONSOLE" "$(printf "$DOC_T_D_KONSOLE_OK" "$bie" "$baz")"; fi
}

_doc_steam_dir() { printf '%s' "${KONZOLETO_STEAM_DIR:-$HOME/.local/share/Steam}"; }

_doc_k_steam() {
  local sd m ver cef lis=1
  sd=$(_doc_steam_dir)
  if [ ! -d "$sd" ]; then _doc_w nd "$DOC_T_N_STEAM" "$DOC_T_D_BRAK_STEAMA"; return; fi
  ver=$DOC_T_D_WERSJA_NIEZNANA
  for m in "$sd"/package/steam_client_*.manifest; do
    [ -f "$m" ] || continue
    ver=$(sed -n 's/^[[:space:]]*"version"[[:space:]]*"\([^"]*\)".*/\1/p' "$m" | head -1)
    [ -n "$ver" ] || ver=$DOC_T_D_WERSJA_NIEZNANA
    break
  done
  if [ ! -e "$sd/.cef-enable-remote-debugging" ] && ! zgoda_tak debug; then
    _doc_w ok "$DOC_T_N_STEAM" "$(printf "$DOC_T_D_STEAM" "$ver" "$DOC_T_D_CEF_BEZ_ZGODY")"; return
  fi
  if [ ! -e "$sd/.cef-enable-remote-debugging" ]; then
    _doc_w uw "$DOC_T_N_STEAM" "$(printf "$DOC_T_D_STEAM" "$ver" "$DOC_T_D_CEF_BRAK")" "$DOC_T_C_CEF_BRAK"; return
  fi
  if command -v ss >/dev/null 2>&1; then
    ss -ltn 2>/dev/null | grep -qE '127\.0\.0\.1:8080[[:space:]]' || lis=0
    if [ "$lis" = 0 ]; then
      _doc_w uw "$DOC_T_N_STEAM" "$(printf "$DOC_T_D_STEAM" "$ver" "$DOC_T_D_CEF_NIE_NASLUCHUJE")" "$DOC_T_C_CEF_NIE_NASLUCHUJE"; return
    fi
    cef=$DOC_T_D_CEF_JEST
  else
    cef="$DOC_T_D_CEF_JEST; $DOC_T_D_PORT_NIESPRAWDZONY"
  fi
  _doc_w ok "$DOC_T_N_STEAM" "$(printf "$DOC_T_D_STEAM" "$ver" "$cef")"
}

# Łatki plików klienta Steama: stan wylicza apply_neptune.py stan (znaczniki łatek w plikach klienta i kopie *.konsole-bak):
# nałożone | cofnięte (aktualizacja klienta Steama przywróciła oryginał) | nigdy | nie dotyczy. Co zrobić zależy od zgody „latki”.
_doc_k_latki() {
  local sd s
  sd=$(_doc_steam_dir)
  if [ ! -d "$sd" ]; then _doc_w nd "$DOC_T_N_LATKI" "$DOC_T_D_BRAK_STEAMA"; return; fi
  if ! command -v python3 >/dev/null 2>&1; then _doc_w nd "$DOC_T_N_LATKI" "$DOC_T_D_LATKA_NIE_SPRAWDZONE"; return; fi
  s=$(KONZOLETO_STEAM_DIR=$sd PYTHONIOENCODING=utf-8 python3 -B "$DOC_REPO/konsole-deck/steam-input/apply_neptune.py" stan 2>/dev/null) || s=""
  case $s in
    nałożone) _doc_w ok "$DOC_T_N_LATKI" "$DOC_T_D_LATKA_OK" ;;
    cofnięte)
      if zgoda_tak latki; then _doc_w uw "$DOC_T_N_LATKI" "$DOC_T_D_LATKA_COFNIETE" "$DOC_T_C_LATKA_COFNIETE"
      else _doc_w uw "$DOC_T_N_LATKI" "$DOC_T_D_LATKA_COFNIETE" "$DOC_T_C_LATKA_BEZ_ZGODY"; fi ;;
    nigdy)
      if zgoda_tak latki; then _doc_w uw "$DOC_T_N_LATKI" "$DOC_T_D_LATKA_NIGDY" "$DOC_T_C_LATKA_NIGDY"
      else _doc_w nd "$DOC_T_N_LATKI" "$DOC_T_D_LATKA_NIE_NAKLADANE"; fi ;;
    *) _doc_w uw "$DOC_T_N_LATKI" "$DOC_T_D_LATKA_NIEZNANA" ;;
  esac
}

# Zgody na zmiany w kliencie Steama (wspolne/zgoda.sh); brak decyzji = UWAGA z „co zrobić”, odmowa to świadomy wybór (OK)
_doc_k_zgoda() {
  if ! _doc_deck; then _doc_w nd "$DOC_T_N_ZGODA" "$DOC_T_D_NIE_DECK"; return; fi
  local d k brak=0
  d=$(printf "$DOC_T_D_ZGODA" "$(_zgoda_slowo "$(zgoda_stan debug)")" "$(_zgoda_slowo "$(zgoda_stan latki)")" "$(_zgoda_slowo "$(zgoda_stan restart)")")
  for k in $ZGODA_KLUCZE; do [ "$(zgoda_stan "$k")" != brak ] || brak=1; done
  if [ "$brak" = 1 ] && [ ! -f "$ZGODA_PLIK" ] && _zgoda_slady; then
    _doc_w ok "$DOC_T_N_ZGODA" "$(printf "$DOC_T_D_ZGODA_MIGRACJA" "$d")"
  elif [ "$brak" = 1 ]; then _doc_w uw "$DOC_T_N_ZGODA" "$d" "$DOC_T_C_ZGODA_BRAK"
  else _doc_w ok "$DOC_T_N_ZGODA" "$d"; fi
}

# _doc_bez NAZWA RODZAJ — " — <co przestaje działać bez demona>" (znane demony; inna usługa spoza repo: zdanie ogólne; reszta: nic)
_doc_bez() {
  case $1 in
    frapo) printf ' — %s' "$DOC_T_BEZ_FRAPO" ;;
    salto) printf ' — %s' "$DOC_T_BEZ_SALTO" ;;
    rado)  printf ' — %s' "$DOC_T_BEZ_RADO" ;;
    *)     [ "${2:-}" != zew ] || printf ' — %s' "$DOC_T_BEZ_INNY" ;;
  esac
}

# _doc_usluga NAZWA RODZAJ: RODZAJ = wlasna (usługa z tego repo: brak = BŁĄD) | uklad (jak wlasna, ale bez zadania stoi) | zew (spoza repo)
# | demon (a pad daemon from daemons/, installed separately: missing = UWAGA with the command; the line also says whose
# installation it is, this repo's or another source's)
_doc_usluga() {
  local u=$1 rodzaj=$2 stan akt n bez nazwa
  n=$(printf "$DOC_T_N_USLUGA" "$u"); bez=$(_doc_bez "$u" "$rodzaj")
  if [ "$rodzaj" = demon ]; then
    case $(daemon_source "$u") in konzoleto) bez+=$DOC_T_SOURCE_OURS ;; other) bez+=$DOC_T_SOURCE_OTHER ;; esac
    if [ "$u" = salto ] && ! zgoda_tak debug; then bez+=$DOC_T_SALTO_NO_CONSENT; fi
  fi
  stan=$(systemctl --user is-enabled "$u.service" 2>/dev/null | head -1) || true
  akt=$(systemctl --user is-active "$u.service" 2>/dev/null | head -1) || true
  case ${stan:-} in ""|not-found) stan="" ;; esac
  if [ -z "$stan" ]; then
    if [ "$rodzaj" = zew ]; then _doc_w nd "$n" "$DOC_T_D_USLUGA_ZEW_BRAK$bez"
    elif [ "$rodzaj" = demon ]; then
      nazwa=${u^}
      _doc_w uw "$n" "$DOC_T_D_DAEMON_MISSING$(_doc_bez "$u" "$rodzaj")" "$(printf "$DOC_T_C_DAEMON_MISSING" "$u" "$nazwa")"
    else _doc_w bl "$n" "$DOC_T_D_USLUGA_BRAK$bez" "$DOC_T_C_USLUGA_BRAK"; fi
    return
  fi
  if [ "${akt:-}" = active ]; then
    if [ "$stan" = disabled ]; then
      _doc_w uw "$n" "$(printf "$DOC_T_D_USLUGA_WYLACZONA" "$stan")$bez" "$(printf "$DOC_T_C_USLUGA_WLACZ" "$u")"
    else
      _doc_w ok "$n" "$(printf "$DOC_T_D_USLUGA_DZIALA" "$stan")$bez"
    fi
  elif [ "$rodzaj" = uklad ] && [ "${akt:-}" != failed ] && [ "$stan" != disabled ]; then
    _doc_w ok "$n" "$(printf "$DOC_T_D_USLUGA_CZEKA" "${akt:-?}")$bez"
  else
    _doc_w uw "$n" "$(printf "$DOC_T_D_USLUGA_NIE" "$stan" "${akt:-?}")$bez" "$(printf "$DOC_T_C_USLUGA_RESTART" "$u" "$u")"
  fi
}

_doc_k_uslugi() {
  if ! _doc_deck; then _doc_w nd "$DOC_T_N_SYSTEMD" "$DOC_T_D_NIE_DECK"; return; fi
  if ! command -v systemctl >/dev/null 2>&1; then _doc_w nd "$DOC_T_N_SYSTEMD" "$DOC_T_D_BRAK_SYSTEMCTL"; return; fi
  export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u 2>/dev/null || echo 1000)}"
  export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=$XDG_RUNTIME_DIR/bus}"
  if ! systemctl --user show-environment >/dev/null 2>&1; then
    _doc_w uw "$DOC_T_N_SYSTEMD" "$DOC_T_D_BRAK_SESJI" "$DOC_T_C_BRAK_SESJI"; return
  fi
  _doc_usluga konzoleto-uklad uklad
  if zgoda_tak debug; then _doc_usluga frapo wlasna
  else _doc_w nd "$(printf "$DOC_T_N_USLUGA" frapo)" "$DOC_T_D_FRAPO_BEZ_ZGODY$(_doc_bez frapo wlasna)"; fi
  local u
  for u in $DAEMON_NAMES; do _doc_usluga "$u" demon; done
  for u in ${KONZOLETO_DEMONY_ZEW-}; do _doc_usluga "$u" zew; done    # other pad daemons, from outside this repo
}

_doc_k_hidraw() {
  if ! _doc_deck; then _doc_w nd "$DOC_T_N_HIDRAW" "$DOC_T_D_NIE_DECK"; return; fi
  local grupy g dev n=0 ok=0 wglob
  grupy=$(id -nG 2>/dev/null || true)
  g=$DOC_T_NIE; [[ " $grupy " == *" input "* ]] && g=$DOC_T_TAK
  wglob=${KONZOLETO_HIDRAW_GLOB:-/dev/hidraw*}
  for dev in $wglob; do
    [ -e "$dev" ] || continue
    n=$((n + 1)); [ -r "$dev" ] && ok=$((ok + 1))   # test uprawnień, urządzenia nie otwieramy
  done
  if [ "$n" = 0 ]; then _doc_w uw "$DOC_T_N_HIDRAW" "$DOC_T_D_BRAK_HIDRAW"; return; fi
  if [ "$ok" = "$n" ]; then _doc_w ok "$DOC_T_N_HIDRAW" "$(printf "$DOC_T_D_HIDRAW_OK" "$ok" "$g")"
  else _doc_w uw "$DOC_T_N_HIDRAW" "$(printf "$DOC_T_D_HIDRAW_BRAK_DOSTEPU" "$ok" "$n" "$g")" "$DOC_T_C_HIDRAW"; fi
}

_doc_k_mikrofon() {
  if ! command -v arecord >/dev/null 2>&1 && ! command -v pactl >/dev/null 2>&1; then
    _doc_w nd "$DOC_T_N_MIKROFON" "$DOC_T_D_MIKROFON_NIESPRAWDZONY"; return
  fi
  if _zal_mikrofon_jest; then _doc_w ok "$DOC_T_N_MIKROFON" "$DOC_T_D_MIKROFON_OK"
  elif _doc_deck; then _doc_w uw "$DOC_T_N_MIKROFON" "$DOC_T_D_MIKROFON_BRAK" "$ZAL_T_MIKROFON_JAK"
  else _doc_w nd "$DOC_T_N_MIKROFON" "$DOC_T_D_MIKROFON_BRAK"; fi
}

_doc_k_czcionka() {
  local stan; stan=$(czc_stan)
  case $stan in
    nd) _doc_w nd "$DOC_T_N_CZCIONKA" "$DOC_T_D_BRAK_FCLIST"; return ;;
    wgrana)    _doc_w ok "$DOC_T_N_CZCIONKA" "$(printf "$DOC_T_D_CZCIONKA_OK" "$FONT_DOCTOR" "$DOC_T_CZC_WGRANA")" ;;
    systemowa) _doc_w ok "$DOC_T_N_CZCIONKA" "$(printf "$DOC_T_D_CZCIONKA_OK" "$FONT_DOCTOR" "$DOC_T_CZC_SYSTEMOWA")" ;;
    *)
      if _doc_deck; then
        _doc_w uw "$DOC_T_N_CZCIONKA" "$(printf "$DOC_T_D_CZCIONKA_BRAK" "$FONT_DOCTOR")" "$(printf "$DOC_T_C_CZCIONKA" "$DOC_REPO")"
      else
        _doc_w nd "$DOC_T_N_CZCIONKA" "$DOC_T_D_NIE_DECK"
      fi ;;
  esac
}

# zależności: korzysta z _zal_zbierz (ZAL_W/ZAL_R) z zaleznosci.sh, niczego nie duplikuje
_doc_k_zal() {
  local profil=$1 czy=$2 n w r x
  n=$(printf "$DOC_T_N_ZAL" "$profil")
  if [ "$czy" != 1 ]; then _doc_w nd "$n" "$([ "$profil" = host ] && echo "$DOC_T_D_HERDR_ND" || echo "$DOC_T_D_NIE_DECK")"; return; fi
  _zal_zbierz "$profil"
  w=$(for x in ${ZAL_W[@]+"${ZAL_W[@]}"}; do printf '%s, ' "${x%%|*}"; done); w=${w%, }
  r=$(for x in ${ZAL_R[@]+"${ZAL_R[@]}"}; do printf '%s, ' "${x%%|*}"; done); r=${r%, }
  if [ -n "$w" ]; then
    x=${ZAL_W[0]}; x=${x##*|}
    _doc_w bl "$n" "$(printf "$DOC_T_D_ZAL_WYMAGANE" "$w")${r:+; $(printf "$DOC_T_D_ZAL_ZALECANE" "$r")}" "$(printf "$DOC_T_C_ZAL" "$x")"
  elif [ -n "$r" ]; then
    x=${ZAL_R[0]}; x=${x##*|}
    _doc_w uw "$n" "$(printf "$DOC_T_D_ZAL_ZALECANE" "$r")" "$(printf "$DOC_T_C_ZAL" "$x")"
  else _doc_w ok "$n" "$DOC_T_D_ZAL_OK"; fi
}

_doc_k_uklad() {
  if ! _doc_deck; then _doc_w nd "$DOC_T_N_UKLAD" "$DOC_T_D_NIE_DECK"; return; fi
  local s
  s=$(bash "$DOC_REPO/konsole-deck/steam-input/uklad.sh" stan 2>/dev/null | head -1) || s=""
  case $s in
    aktualny) _doc_w ok "$DOC_T_N_UKLAD" "$DOC_T_D_UKLAD_AKTUALNY" ;;
    czeka)    if zgoda_tak restart && [ ! -f "$HOME/.config/konzoleto/uklad-recznie" ]; then
                _doc_w uw "$DOC_T_N_UKLAD" "$DOC_T_D_UKLAD_CZEKA" "$DOC_T_C_UKLAD_CZEKA"
              else _doc_w uw "$DOC_T_N_UKLAD" "$DOC_T_D_UKLAD_CZEKA" "$DOC_T_C_UKLAD_CZEKA_BEZ_ZGODY"; fi ;;
    brak)     _doc_w uw "$DOC_T_N_UKLAD" "$DOC_T_D_UKLAD_BRAK" "$DOC_T_C_UKLAD_BRAK" ;;
    *)        _doc_w uw "$DOC_T_N_UKLAD" "$DOC_T_D_UKLAD_NIEZNANY" ;;
  esac
}

_doc_k_herdr() {
  local v bin
  bin=$(herdr_path)
  if [ -n "$bin" ]; then
    v=$(timeout 5 "$bin" --version 2>/dev/null | head -1) || v=""
    if timeout 5 "$bin" workspace list >/dev/null 2>&1; then _doc_w ok "$DOC_T_N_HERDR" "$(printf "$DOC_T_D_HERDR_OK" "${v:-herdr}")"
    else _doc_w uw "$DOC_T_N_HERDR" "$(printf "$DOC_T_D_HERDR_BEZ_SERWERA" "${v:-herdr}")" "$DOC_T_C_HERDR_BEZ_SERWERA"; fi
  elif _doc_host; then _doc_w uw "$DOC_T_N_HERDR" "$DOC_T_D_HERDR_BRAK" "$DOC_T_C_HERDR_BRAK"
  else _doc_w nd "$DOC_T_N_HERDR" "$DOC_T_D_HERDR_ND"; fi
}

_doc_k_skrypty() {
  local n=0 ile=0 f l
  for f in "$DOC_REPO"/herdr/bin/*; do
    [ -f "$f" ] || continue
    ile=$((ile + 1)); l=$(_doc_bin)/${f##*/}
    [ -L "$l" ] && [ "$(readlink -f "$l")" = "$f" ] && n=$((n + 1))
  done
  if ! _doc_host; then _doc_w nd "$DOC_T_N_SKRYPTY" "$DOC_T_D_HERDR_ND"; return; fi
  if [ "$n" = "$ile" ]; then _doc_w ok "$DOC_T_N_SKRYPTY" "$(printf "$DOC_T_D_SKRYPTY" "$n" "$ile" "$(_doc_bin)")"
  else _doc_w uw "$DOC_T_N_SKRYPTY" "$(printf "$DOC_T_D_SKRYPTY" "$n" "$ile" "$(_doc_bin)")" "$DOC_T_C_SKRYPTY"; fi
}

# tylko NAZWY urządzeń (2. kolumna), nigdy adresy (1. kolumna)
_doc_k_urzadzenia() {
  local tsv=${HERDR_URZADZENIA_TSV:-$HOME/.config/konzoleto/urzadzenia.tsv} nazwy
  if ! _doc_host; then _doc_w nd "$DOC_T_N_URZADZENIA" "$DOC_T_D_HERDR_ND"; return; fi
  if [ ! -f "$tsv" ]; then _doc_w nd "$DOC_T_N_URZADZENIA" "$DOC_T_D_URZADZENIA_BRAK"; return; fi
  nazwy=$(grep -v '^[[:space:]]*#' "$tsv" | awk -F'\t' 'NF >= 2 && $2 != "" {print $2}' | sort -u | paste -sd, - | sed 's/,/, /g') || nazwy=""
  if [ -n "$nazwy" ]; then _doc_w ok "$DOC_T_N_URZADZENIA" "$(printf "$DOC_T_D_URZADZENIA" "$nazwy")"
  else _doc_w nd "$DOC_T_N_URZADZENIA" "$DOC_T_D_URZADZENIA_PUSTA"; fi
}

# tryb (TASK-13): stan pliku ~/.config/konzoleto/tryb, a zależnie od niego host ssh albo lokalny herdr i agent
# (wiersze „host herdr” / „herdr lokalnie” / „agent AI” tylko w trybie, którego dotyczą — bez trybu jeden wiersz)
_doc_k_tryb() {
  local t surowy="" lw pw opis hh fl=(--herdr)
  t=$(tryb_stan); pw=$(tryb_wersja_przypieta)
  # w raporcie (wklejanym publicznie) nie wstawiamy nazwy hosta ani surowego błędu ssh (stderr zawiera host, użytkownika, adres)
  hh=$(tryb_host); [ "${DOC_RAPORT:-0}" != 1 ] || { hh='<host>'; fl+=(--bez-szczegolow); }
  [ -r "$TRY_CFG/tryb" ] && { read -r surowy < "$TRY_CFG/tryb" || true; }
  case $t in
    lokalnie) _doc_w ok "$DOC_T_N_TRYB" "$DOC_T_D_TRYB_LOKALNIE" ;;
    ssh)      _doc_w ok "$DOC_T_N_TRYB" "$(printf "$DOC_T_D_TRYB_SSH" "$hh")" ;;
    brak)     _doc_w uw "$DOC_T_N_TRYB" "$DOC_T_D_TRYB_BRAK" "$DOC_T_C_TRYB_BRAK" ;;
    *) if [ -n "${surowy//[[:space:]]/}" ]; then _doc_w uw "$DOC_T_N_TRYB" "$DOC_T_D_TRYB_ZLY" "$DOC_T_C_TRYB_ZLY"
       else _doc_w nd "$DOC_T_N_TRYB" "$DOC_T_D_TRYB_NIE"; fi ;;
  esac
  if [ "$t" = ssh ]; then
    KONZOLETO_SSH_TIMEOUT=${KONZOLETO_SSH_TIMEOUT:-5}
    if tryb_sprawdz_hosta "$(tryb_host)" --herdr; then
      _doc_w ok "$DOC_T_N_HOST_HERDR" "$(tryb_opis_hosta "$hh" "${fl[@]}")"
    else
      opis=$(tryb_opis_hosta "$hh" "${fl[@]}")
      _doc_w bl "$DOC_T_N_HOST_HERDR" "$(printf '%s' "$opis" | head -1)" "$(printf '%s' "$opis" | sed -n 2p)"
    fi
  fi
  if [ "$t" = lokalnie ]; then
    lw=$(tryb_wersja_lokalna)
    if [ -z "$lw" ]; then _doc_w bl "$DOC_T_N_HERDR_LOKALNIE" "$(printf "$DOC_T_D_HL_BRAK" "$(_doc_bin)")" "$DOC_T_C_HL_BRAK"
    elif [ "$lw" = "$pw" ]; then _doc_w ok "$DOC_T_N_HERDR_LOKALNIE" "$(printf "$DOC_T_D_HL_OK" "$lw" "$pw")"
    else _doc_w uw "$DOC_T_N_HERDR_LOKALNIE" "$(printf "$DOC_T_D_HL_INNA" "$lw" "$pw")" "$DOC_T_C_HL_INNA"; fi
    if command -v claude >/dev/null 2>&1; then _doc_w ok "$DOC_T_N_AGENT" "$DOC_T_D_AGENT_OK"
    else _doc_w uw "$DOC_T_N_AGENT" "$DOC_T_D_AGENT_BRAK" "$DOC_T_C_AGENT_BRAK"; fi
  fi
}

# --- główna funkcja -------------------------------------------------------------------------------------------------------
doctor_uruchom() {
  local raport=0 a wersja deck host wynik plik
  for a in "$@"; do
    case $a in
      --raport) raport=1 ;;
      -h|--help) printf '%s\n' "$DOC_T_POMOC"; return 0 ;;
      *) printf "%s: $DOC_T_NIEZNANA_OPCJA\n" "$DOC_T_ET_BL" "$a" >&2; return 2 ;;
    esac
  done
  DOC_LINES=() DOC_N_OK=0 DOC_N_UW=0 DOC_N_BL=0 DOC_N_ND=0 DOC_RAPORT=$raport
  deck=0; _doc_deck && deck=1
  host=0; _doc_host && host=1

  _doc_k_wersja
  _doc_k_system
  _doc_k_konsole
  _doc_k_steam
  _doc_k_zgoda
  _doc_k_latki
  _doc_k_uslugi
  _doc_k_hidraw
  _doc_k_mikrofon
  _doc_k_czcionka
  _doc_k_zal deck "$deck"
  _doc_k_zal host "$host"
  _doc_k_uklad
  _doc_k_herdr
  _doc_k_skrypty
  _doc_k_urzadzenia
  _doc_k_tryb

  wersja=$(head -1 "$DOC_REPO/VERSION" 2>/dev/null || echo '?')
  wynik=$(
    if [ "$raport" = 1 ]; then
      printf '%s\n\n' "$DOC_T_PRZEJRZYJ"
      printf '**%s %s**\n\n```\n' "$DOC_T_TYTUL" "$wersja"
    else
      printf '%s %s\n' "$DOC_T_TYTUL" "$wersja"
    fi
    printf '%s\n' "${DOC_LINES[@]}"
    printf "$DOC_T_PODSUMOWANIE\n" "$DOC_N_OK" "$DOC_N_UW" "$DOC_N_BL" "$DOC_N_ND"
    [ "$raport" = 1 ] && printf '```\n'
    true
  )
  if [ "$raport" = 1 ]; then
    wynik=$(printf '%s\n' "$wynik" | _doc_anon)
    plik=${XDG_STATE_HOME:-$HOME/.local/state}/konzoleto/doctor-raport.md
    if mkdir -p "$(dirname "$plik")" 2>/dev/null && printf '%s\n' "$wynik" > "$plik" 2>/dev/null; then
      printf '%s\n' "$wynik"
      printf "$DOC_T_ZAPISANO\n" "$(printf '%s' "$plik" | _doc_anon)" >&2
    else
      printf '%s\n' "$wynik"
      printf "$DOC_T_BLAD_ZAPISU\n" "$(printf '%s' "$plik" | _doc_anon)" >&2
    fi
  else
    printf '%s\n' "$wynik"
  fi
  [ "$DOC_N_BL" -eq 0 ]
}
