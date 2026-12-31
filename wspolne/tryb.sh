# tryb.sh — skąd Konsole na Decku bierze herdr (TASK-13, część TASK-14 i TASK-20). Do `source` z install.sh (cele `tryb`,
# `herdr-lokalnie`, `polacz`), z doctor.sh (tylko funkcje czytające) i pośrednio przez menuo-deck/start.sh (ten czyta plik sam).
#
# Tryb to jedna linia w ~/.config/konzoleto/tryb:
#   lokalnie  herdr na tym urządzeniu: przypięta wersja (herdr/HERDR_PRZYPIETY) pobrana za zgodą i sprawdzona sumą SHA256,
#             skrypty herdr-* i padowa część configu (`install.sh host`); Konsole startuje lokalny herdr
#   ssh       herdr na własnej maszynie: alias `konzoleto-host` w ~/.ssh/config (kreator `install.sh polacz`), nazwa aliasu
#             w ~/.config/konzoleto/host; Konsole startuje `ssh -t konzoleto-host` z herdr po drugiej stronie
#   brak      bez herdr: zwykła Konsole w tmux i jedno zdanie, że akordy pada bez herdr nie działają
#   (brak pliku) zachowanie sprzed TASK-13 („autorskie”): Konsole w tmux „lokalnie”, połączenie z hostem robisz sam
# Niczego nie wybieramy za użytkownika: plik powstaje tylko przez `install.sh tryb …` / `herdr-lokalnie` / `polacz`.
#
# Zmienne dla testów i obejść: KONZOLETO_BIN (katalog herdr, domyślnie ~/.local/bin), KONZOLETO_HERDR_PRZYPIETY (plik wersji),
# KONZOLETO_ARCH (zamiast `uname -m`), KONZOLETO_HERDR=1|0 (zgoda na pobranie bez pytania / odmowa), KONZOLETO_INTERAKTYWNIE=1
# (pytania czytane ze stdin także bez terminala), KONZOLETO_SSH_TIMEOUT (sekundy, domyślnie 8), HERDR_CONFIG.

TRY_REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
. "$TRY_REPO/wspolne/jezyk.sh"

# --- teksty (PL w TRY_T_*, EN w TRY_E_*; wybór języka: jezyk.sh) -------------------------------------------------------
TRY_T_PREF_BLAD='BŁĄD'
TRY_T_PREF_UWAGA='UWAGA'
TRY_T_ST_TRYB='tryb:  %s'
TRY_T_ST_NIE_WYBRANO='nie wybrano (zachowanie domyślne)'
TRY_T_ST_HOST='       host ssh: %s'
TRY_T_OPIS_LOKALNIE='lokalnie — herdr na tym urządzeniu (instalator pobiera przypiętą wersję, za zgodą)'
TRY_T_OPIS_SSH='ssh      — połączenie z własną maszyną, na której działa herdr (kreator krok po kroku)'
TRY_T_OPIS_BRAK='brak     — bez herdr: sama Konsole; akordy pada nie będą obsługiwane'
TRY_T_MENU='Wybierz tryb: 1 = lokalnie, 2 = ssh, 3 = brak, Enter = bez zmian: '
TRY_T_INST_MENU='Gdzie mają działać agenci AI?
  1 = na tym Decku (Enter): instalator pobierze herdr %s (menedżer okien w terminalu, Apache-2.0) i sprawdzi jego sumę SHA256
  2 = na moim komputerze: połączenie przez ssh, instalator zapyta o adres
  3 = zdecyduję później
Wybór: '
TRY_T_INST_BLAD='herdr nie jest jeszcze gotowy (reszta instalacji idzie dalej). Ponów sam ten krok: bash %s/install.sh tryb'
TRY_T_BEZ_ZMIAN='Bez zmian.'
TRY_T_ZMIEN='Zmiana: bash install.sh tryb lokalnie | ssh | brak   (bash install.sh tryb --usun = zachowanie domyślne)'
TRY_T_ZAPISANO='Zapisano tryb: %s (%s). Nowa karta Konsole użyje go od razu.'
TRY_T_USUNIETO='Usunięto wybór trybu: Konsole wraca do zachowania domyślnego.'
TRY_T_NIEZNANY='Nieznany tryb: %s (dozwolone: lokalnie, ssh, brak, --usun)'
TRY_T_PODPOWIEDZ_DECK='Skąd Konsole ma brać herdr (lokalnie albo przez ssh)? Wybierz: bash install.sh tryb'
TRY_T_TAK_NIE=' [y/N] '
TRY_T_NIE_TAK=' [Y/n] '
TRY_T_PRZERWANO='Przerwano — nic więcej nie zmieniono.'
TRY_T_BEZ_TERMINALA='%s potrzebuje terminala (pytania krok po kroku). Uruchom w Konsole.'
TRY_T_BRAK_PROGRAMU='brakuje programu %s (potrzebny do: %s)'
# herdr-lokalnie
TRY_T_HL_TYTUL='herdr lokalnie: wersja %s, plik %s'
TRY_T_HL_SKAD='  skąd:  %s'
TRY_T_HL_DOKAD='  dokąd: %s (poprzedni plik trafia do kopii i wraca przy --uninstall)'
TRY_T_HL_SUMA='  suma SHA256 (sprawdzana PRZED instalacją): %s'
TRY_T_HL_LICENCJA='  herdr jest na licencji Apache-2.0 (github.com/herdrdev/herdr); konzoleto go nie zawiera, tylko pobiera.'
TRY_T_HL_BRAK_PLIKU='brak pliku wersji %s'
TRY_T_HL_ZLY_PLIK='plik %s nie ma WERSJA albo URL'
TRY_T_HL_BRAK_SUMY='brak zweryfikowanej sumy SHA256 dla architektury %s w %s (wpis SHA256_%s pusty albo DO_UZUPELNIENIA) — nic nie pobieram'
TRY_T_HL_JUZ_JEST='herdr %s już jest w %s (suma się zgadza) — nie pobieram ponownie.'
TRY_T_HL_PYTANIE='Pobrać i zainstalować herdr %s?'
TRY_T_HL_ODMOWA='Bez zgody nic nie pobieram. Zgoda bez pytania: KONZOLETO_HERDR=1 bash install.sh herdr-lokalnie'
TRY_T_HL_POBIERAM='Pobieram %s …'
TRY_T_HL_BLAD_POBRANIA='pobieranie się nie udało (%s) — nic nie zainstalowano'
TRY_T_HL_ZLA_SUMA='suma SHA256 pobranego pliku się nie zgadza (oczekiwana %s, jest %s) — plik usunięty, nic nie zainstalowano'
TRY_T_HL_SUMA_OK='Suma SHA256 się zgadza.'
TRY_T_HL_ZAINSTALOWANO='Zainstalowano herdr %s w %s.'
TRY_T_HL_AKT_WYLACZONE='herdr config: sprawdzanie nowszych wersji wyłączone ([update] version_check = false), żeby trzymać przypiętą wersję.'
TRY_T_HL_AKT_UZYTKOWNIKA='herdr config: masz własne [update] version_check — zostawiam bez zmian.'
TRY_T_HL_AKT_BLAD='herdr config: nie udało się wyłączyć sprawdzania wersji (config nie wczytuje się jako TOML?) — nic w nim nie zmieniono.'
TRY_T_HL_HOST='Instaluję skrypty herdr-* i padową część configu herdr (install.sh host) …'
TRY_T_HL_MENU_DEFAULT='Menu: domyślna lista z repo (%s). Własna: skopiuj ją do %s i zmieniaj tam; aktualizacje jej nie ruszają.'
TRY_T_HL_MENU_JEST='Menu: zostaje Twoja lista %s.'
TRY_T_HL_AGENT='Agent: herdr uruchamia w panelach agenta AI (np. Claude Code — polecenie `claude` — albo inny agent w PATH). konzoleto go nie instaluje: zainstaluj i zaloguj go sam.'
TRY_T_HL_GOTOWE='Gotowe. Nowa karta Konsole startuje herdr lokalnie (gdy tryb = lokalnie).'
TRY_T_HL_ODINSTALOWANO='herdr lokalnie odinstalowany (poprzedni plik przywrócony, jeśli był).'
# polacz
TRY_T_PO_TYTUL='Kreator połączenia z własną maszyną z herdr. Każdy krok najpierw pokazuje, co zrobi; Ctrl+C przerywa w dowolnej chwili.'
TRY_T_PO_ADRES='Adres albo nazwa hosta (HostName; w sieci Tailscale może to być nazwa lub adres z tailnetu): '
TRY_T_PO_ZLY_ADRES='to nie wygląda na nazwę hosta ani adres: %s'
TRY_T_PO_USER='Użytkownik na hoście [%s]: '
TRY_T_PO_ZLY_USER='niedozwolona nazwa użytkownika: %s'
TRY_T_PO_URZADZENIE='Nazwa tego urządzenia dla herdr (LC_URZADZENIE; profil w herdr/profile-urzadzen.tsv) [%s]: '
TRY_T_PO_ZLE_URZADZENIE='nazwa urządzenia może mieć tylko litery, cyfry, - i _: %s'
TRY_T_PO_KLUCZ_JEST='Klucz: używam istniejącego %s.'
TRY_T_PO_KLUCZ_ID='Użyć istniejącego klucza %s?'
TRY_T_PO_KLUCZ_NOWY='Utworzę NOWY klucz %s (ssh-keygen -t ed25519). Istniejących kluczy nie nadpisuję.'
TRY_T_PO_KLUCZ_TWORZ='Utworzyć ten klucz?'
TRY_T_PO_KLUCZ_BEZ_HASLA='Klucz bez hasła? (wygodniej z pada, ale kto ma plik, ten wejdzie na host; bez zgody ssh-keygen zapyta o hasło)'
TRY_T_PO_KLUCZ_BLAD='nie udało się utworzyć klucza %s'
TRY_T_PO_BLOK='Do %s trafi ten blok (na początku pliku; reszta pliku zostaje bez zmian, kopia: %s.bak-konzoleto):'
TRY_T_PO_BLOK_ZAPISAC='Zapisać?'
TRY_T_PO_BLOK_ZAPISANY='Zapisano blok w %s.'
TRY_T_PO_BLOK_BEZ_ZMIAN='Blok w %s już jest taki sam — bez zmian.'
TRY_T_PO_BLOK_BLAD='nie udało się zapisać bloku w %s — tryb nie został zmieniony'
TRY_T_PO_KOPIUJ='Klucz publiczny (dopisz go na hoście do ~/.ssh/authorized_keys):'
TRY_T_PO_KOPIUJ_CMD='Najprościej poleceniem (zapyta o hasło konta na hoście):'
TRY_T_PO_KOPIUJ_TERAZ='Uruchomić teraz ssh-copy-id?'
TRY_T_PO_KOPIUJ_BLAD='ssh-copy-id zakończył się błędem — skopiuj klucz ręcznie i sprawdź: bash install.sh doctor'
TRY_T_PO_TEST='Test połączenia: ssh -o BatchMode=yes -o ConnectTimeout=%s %s true'
TRY_T_PO_TAILSCALE='Wskazówka: w sieci Tailscale HostName może być nazwą lub adresem z tailnetu; konzoleto niczego tu nie instaluje.'
TRY_T_PO_GOTOWE='Gotowe: tryb ssh, alias %s. Nowa karta Konsole łączy się z hostem i startuje tam herdr.'
TRY_T_PO_USUNIETO='Usunięto blok konzoleto z %s i plik aliasu hosta.'
# wyniki testu hosta (kreator i doctor)
TRY_T_H_OK='host %s odpowiada, herdr jest na hoście'
TRY_T_H_OK_BEZ_HERDR='host %s odpowiada'
TRY_T_H_ODMOWA='host %s odmówił logowania kluczem (Permission denied)'
TRY_T_H_ODMOWA_CO='skopiuj klucz publiczny na host (ssh-copy-id, patrz wyżej albo bash install.sh polacz) i powtórz'
TRY_T_H_NIEOSIAGALNY='host %s jest nieosiągalny (nie rozpoznano nazwy, przekroczony czas albo odmowa połączenia)'
TRY_T_H_NIEOSIAGALNY_CO='sprawdź sieć, adres w ~/.ssh/config (blok konzoleto) i czy na hoście działa sshd; w Tailscale: czy oba urządzenia są w tailnecie'
TRY_T_H_KLUCZ_HOSTA='host %s ma nieznany (albo zmieniony) klucz hosta'
TRY_T_H_KLUCZ_HOSTA_CO='połącz się raz ręcznie (ssh konzoleto-host) i sprawdź oraz potwierdź odcisk klucza hosta'
TRY_T_H_BLAD='połączenie z %s się nie udało: %s'
TRY_T_H_BLAD_CO='spróbuj ręcznie: ssh -v konzoleto-host'
TRY_T_H_BLAD_BEZ='połączenie z hostem się nie udało (szczegóły: uruchom `ssh konzoleto-host true` ręcznie)'
TRY_T_H_BRAK_HERDR='host %s odpowiada, ale nie ma na nim herdr (ani w PATH, ani w ~/.local/bin)'
TRY_T_H_BRAK_HERDR_CO='zainstaluj herdr na hoście: z klonu konzoleto `bash install.sh herdr-lokalnie` (przypięta wersja, Linux x86_64) albo według dokumentacji https://herdr.dev'
TRY_E_PREF_BLAD='ERROR'
TRY_E_PREF_UWAGA='WARNING'
TRY_E_ST_TRYB='mode:  %s'
TRY_E_ST_NIE_WYBRANO='not chosen (default behaviour)'
TRY_E_ST_HOST='       ssh host: %s'
TRY_E_OPIS_LOKALNIE='lokalnie — herdr on this device (the installer downloads the pinned version, with your consent)'
TRY_E_OPIS_SSH='ssh      — connect to your own machine running herdr (step-by-step wizard)'
TRY_E_OPIS_BRAK='brak     — no herdr: plain Konsole; pad chords will not be handled'
TRY_E_MENU='Choose a mode: 1 = lokalnie (local), 2 = ssh, 3 = brak (none), Enter = no change: '
TRY_E_INST_MENU='Where should the AI agents run?
  1 = on this Deck (Enter): the installer downloads herdr %s (a window manager for the terminal, Apache-2.0) and checks its SHA256
  2 = on my computer: over ssh, the installer asks for the address
  3 = decide later
Choice: '
TRY_E_INST_BLAD='herdr is not ready yet (the rest of the installation continues). Repeat only this step: bash %s/install.sh tryb'
TRY_E_BEZ_ZMIAN='No change.'
TRY_E_ZMIEN='Change: bash install.sh tryb lokalnie | ssh | brak   (bash install.sh tryb --usun = default behaviour)'
TRY_E_ZAPISANO='Mode saved: %s (%s). A new Konsole tab uses it right away.'
TRY_E_USUNIETO='Mode choice removed: Konsole goes back to the default behaviour.'
TRY_E_NIEZNANY='Unknown mode: %s (allowed: lokalnie, ssh, brak, --usun)'
TRY_E_PODPOWIEDZ_DECK='Where should Konsole get herdr from (locally or over ssh)? Choose with: bash install.sh tryb'
TRY_E_TAK_NIE=' [y/N] '
TRY_E_NIE_TAK=' [Y/n] '
TRY_E_PRZERWANO='Aborted — nothing else was changed.'
TRY_E_BEZ_TERMINALA='%s needs a terminal (step-by-step questions). Run it in Konsole.'
TRY_E_BRAK_PROGRAMU='the program %s is missing (needed for: %s)'
TRY_E_HL_TYTUL='herdr locally: version %s, file %s'
TRY_E_HL_SKAD='  from: %s'
TRY_E_HL_DOKAD='  to:   %s (the previous file is backed up and restored by --uninstall)'
TRY_E_HL_SUMA='  SHA256 checksum (verified BEFORE installing): %s'
TRY_E_HL_LICENCJA='  herdr is licensed under Apache-2.0 (github.com/herdrdev/herdr); konzoleto does not ship it, it only downloads it.'
TRY_E_HL_BRAK_PLIKU='the version file %s is missing'
TRY_E_HL_ZLY_PLIK='the file %s has no WERSJA or URL'
TRY_E_HL_BRAK_SUMY='no verified SHA256 checksum for architecture %s in %s (entry SHA256_%s is empty or DO_UZUPELNIENIA) — not downloading anything'
TRY_E_HL_JUZ_JEST='herdr %s is already in %s (checksum matches) — not downloading again.'
TRY_E_HL_PYTANIE='Download and install herdr %s?'
TRY_E_HL_ODMOWA='Without consent nothing is downloaded. Consent without a question: KONZOLETO_HERDR=1 bash install.sh herdr-lokalnie'
TRY_E_HL_POBIERAM='Downloading %s …'
TRY_E_HL_BLAD_POBRANIA='the download failed (%s) — nothing was installed'
TRY_E_HL_ZLA_SUMA='the SHA256 checksum of the downloaded file does not match (expected %s, got %s) — file deleted, nothing was installed'
TRY_E_HL_SUMA_OK='The SHA256 checksum matches.'
TRY_E_HL_ZAINSTALOWANO='Installed herdr %s in %s.'
TRY_E_HL_AKT_WYLACZONE='herdr config: checking for newer versions is off ([update] version_check = false) to keep the pinned version.'
TRY_E_HL_AKT_UZYTKOWNIKA='herdr config: you have your own [update] version_check — leaving it unchanged.'
TRY_E_HL_AKT_BLAD='herdr config: could not turn off the version check (the config does not parse as TOML?) — nothing in it was changed.'
TRY_E_HL_HOST='Installing the herdr-* scripts and the pad part of the herdr config (install.sh host) …'
TRY_E_HL_MENU_DEFAULT='Menu: the default list from the repo (%s). Your own: copy it to %s and edit it there; updates never touch it.'
TRY_E_HL_MENU_JEST='Menu: keeping your list %s.'
TRY_E_HL_AGENT='Agent: herdr starts an AI agent in its panes (e.g. Claude Code — the `claude` command — or another agent in PATH). konzoleto does not install it: install it and log in yourself.'
TRY_E_HL_GOTOWE='Done. A new Konsole tab starts herdr locally (when the mode is lokalnie).'
TRY_E_HL_ODINSTALOWANO='Local herdr uninstalled (the previous file restored, if there was one).'
TRY_E_PO_TYTUL='Wizard for connecting to your own machine running herdr. Every step shows what it will do first; Ctrl+C aborts at any time.'
TRY_E_PO_ADRES='Host address or name (HostName; on a Tailscale network it can be a tailnet name or address): '
TRY_E_PO_ZLY_ADRES='this does not look like a host name or address: %s'
TRY_E_PO_USER='User on the host [%s]: '
TRY_E_PO_ZLY_USER='user name not allowed: %s'
TRY_E_PO_URZADZENIE='Name of this device for herdr (LC_URZADZENIE; profile in herdr/profile-urzadzen.tsv) [%s]: '
TRY_E_PO_ZLE_URZADZENIE='a device name may contain only letters, digits, - and _: %s'
TRY_E_PO_KLUCZ_JEST='Key: using the existing %s.'
TRY_E_PO_KLUCZ_ID='Use the existing key %s?'
TRY_E_PO_KLUCZ_NOWY='I will create a NEW key %s (ssh-keygen -t ed25519). Existing keys are never overwritten.'
TRY_E_PO_KLUCZ_TWORZ='Create this key?'
TRY_E_PO_KLUCZ_BEZ_HASLA='Key without a passphrase? (easier from the pad, but whoever has the file gets into the host; if not, ssh-keygen asks for a passphrase)'
TRY_E_PO_KLUCZ_BLAD='could not create the key %s'
TRY_E_PO_BLOK='This block goes into %s (at the top of the file; the rest of the file stays unchanged, backup: %s.bak-konzoleto):'
TRY_E_PO_BLOK_ZAPISAC='Save it?'
TRY_E_PO_BLOK_ZAPISANY='Block saved in %s.'
TRY_E_PO_BLOK_BEZ_ZMIAN='The block in %s is already the same — no change.'
TRY_E_PO_BLOK_BLAD='could not save the block in %s — the mode was not changed'
TRY_E_PO_KOPIUJ='Public key (add it on the host to ~/.ssh/authorized_keys):'
TRY_E_PO_KOPIUJ_CMD='The simplest way is this command (it asks for the host account password):'
TRY_E_PO_KOPIUJ_TERAZ='Run ssh-copy-id now?'
TRY_E_PO_KOPIUJ_BLAD='ssh-copy-id failed — copy the key by hand and check: bash install.sh doctor'
TRY_E_PO_TEST='Connection test: ssh -o BatchMode=yes -o ConnectTimeout=%s %s true'
TRY_E_PO_TAILSCALE='Tip: on a Tailscale network HostName can be a tailnet name or address; konzoleto does not install anything for it.'
TRY_E_PO_GOTOWE='Done: ssh mode, alias %s. A new Konsole tab connects to the host and starts herdr there.'
TRY_E_PO_USUNIETO='Removed the konzoleto block from %s and the host alias file.'
TRY_E_H_OK='host %s responds, herdr is on the host'
TRY_E_H_OK_BEZ_HERDR='host %s responds'
TRY_E_H_ODMOWA='host %s refused the key login (Permission denied)'
TRY_E_H_ODMOWA_CO='copy the public key to the host (ssh-copy-id, see above or bash install.sh polacz) and try again'
TRY_E_H_NIEOSIAGALNY='host %s is unreachable (name not resolved, timed out or connection refused)'
TRY_E_H_NIEOSIAGALNY_CO='check the network, the address in ~/.ssh/config (konzoleto block) and that sshd runs on the host; with Tailscale: that both devices are in the tailnet'
TRY_E_H_KLUCZ_HOSTA='host %s has an unknown (or changed) host key'
TRY_E_H_KLUCZ_HOSTA_CO='connect once by hand (ssh konzoleto-host), check and confirm the host key fingerprint'
TRY_E_H_BLAD='connecting to %s failed: %s'
TRY_E_H_BLAD_CO='try by hand: ssh -v konzoleto-host'
TRY_E_H_BLAD_BEZ='connecting to the host failed (details: run `ssh konzoleto-host true` by hand)'
TRY_E_H_BRAK_HERDR='host %s responds, but herdr is not there (neither in PATH nor in ~/.local/bin)'
TRY_E_H_BRAK_HERDR_CO='install herdr on the host: from a konzoleto clone `bash install.sh herdr-lokalnie` (pinned version, Linux x86_64) or following https://herdr.dev'
jezyk_wybierz TRY

TRY_ALIAS=konzoleto-host
TRY_CFG=${XDG_CONFIG_HOME:-$HOME/.config}/konzoleto

_try_blad()  { printf '%s: %s\n' "$TRY_T_PREF_BLAD" "$*" >&2; }
_try_uwaga() { printf '%s: %s\n' "$TRY_T_PREF_UWAGA" "$*" >&2; }
_try_bin()   { printf '%s' "${KONZOLETO_BIN:-$HOME/.local/bin}"; }
_try_przypiety() { printf '%s' "${KONZOLETO_HERDR_PRZYPIETY:-$TRY_REPO/herdr/HERDR_PRZYPIETY}"; }
_try_herdr_config() { printf '%s' "${HERDR_CONFIG:-$HOME/.config/herdr/config.toml}"; }
_try_timeout() { printf '%s' "${KONZOLETO_SSH_TIMEOUT:-8}"; }

# --- odczyt stanu (tylko odczyt; używa też doctor) ---------------------------------------------------------------------
# tryb_stan → lokalnie | ssh | brak | (pusto = nie wybrano)
tryb_stan() {
  local v=""
  [ -r "$TRY_CFG/tryb" ] && { read -r v < "$TRY_CFG/tryb" || true; }
  v=${v//[[:space:]]/}
  case $v in lokalnie|ssh|brak) printf '%s' "$v" ;; *) ;; esac
}
tryb_host() {
  local v=""
  [ -r "$TRY_CFG/host" ] && { read -r v < "$TRY_CFG/host" || true; }
  v=${v//[[:space:]]/}
  printf '%s' "${v:-$TRY_ALIAS}"
}
tryb_zapisz() { mkdir -p "$TRY_CFG" && printf '%s\n' "$1" > "$TRY_CFG/tryb"; }

# _try_klucz NAZWA PLIK — wartość NAZWA=… z pliku wersji (bez `source`: plik to dane)
_try_klucz() { sed -n "s/^$1=//p" "$2" 2>/dev/null | head -1 | tr -d '[:space:]'; }
tryb_wersja_przypieta() { _try_klucz WERSJA "$(_try_przypiety)"; }
# wersja herdr w KONZOLETO_BIN (pusto, gdy go nie ma); uruchamia tylko plik już zainstalowany (zweryfikowany przy instalacji)
tryb_wersja_lokalna() {
  local h; h=$(_try_bin)/herdr
  [ -x "$h" ] || return 0
  timeout 5 "$h" --version 2>/dev/null | head -1 | awk '{print $NF}'
}

# --- pytania -------------------------------------------------------------------------------------------------------
_try_interaktywnie() { [ "${KONZOLETO_INTERAKTYWNIE:-}" = 1 ] || { [ -t 0 ] && [ -t 1 ]; }; }
# _try_czytaj PROMPT → TRY_ODP (pusto przy końcu wejścia)
_try_czytaj() { printf '%s' "$1"; TRY_ODP=""; IFS= read -r TRY_ODP || TRY_ODP=""; TRY_ODP=${TRY_ODP%$'\r'}; }
# _try_tak PYTANIE [t] — domyślnie NIE (z „t”: domyślnie TAK)
_try_tak() {
  if [ "${2:-}" = t ]; then _try_czytaj "$1$TRY_T_NIE_TAK"; else _try_czytaj "$1$TRY_T_TAK_NIE"; fi
  case ${TRY_ODP,,} in
    y|yes|t|tak) return 0 ;;
    n|no|nie)    return 1 ;;
    "")          [ "${2:-}" = t ] ;;
    *)           return 1 ;;
  esac
}

# --- test hosta (kreator i doctor; tylko odczyt: `true` i `command -v herdr`) -------------------------------------------
# tryb_sprawdz_hosta ALIAS [--herdr] → TRY_STAN = ok | odmowa | nieosiagalny | klucz_hosta | blad | brak_herdr, TRY_BLAD = stderr ssh
tryb_sprawdz_hosta() {
  local t; t=$(_try_timeout)
  TRY_BLAD=$(ssh -o BatchMode=yes -o ConnectTimeout="$t" "$1" true 2>&1 >/dev/null </dev/null) && TRY_STAN=ok || {
    case $TRY_BLAD in
      *"Permission denied"*) TRY_STAN=odmowa ;;
      *"Host key verification failed"*|*"REMOTE HOST IDENTIFICATION HAS CHANGED"*) TRY_STAN=klucz_hosta ;;
      *"Could not resolve"*|*"Name or service not known"*|*"timed out"*|*"No route to host"*|*"Connection refused"*|*"Network is unreachable"*)
        TRY_STAN=nieosiagalny ;;
      *) TRY_STAN=blad ;;
    esac
    return 1
  }
  [ "${2:-}" = --herdr ] || return 0
  # zdalna powłoka logowania bywa fishem: całe polecenie w apostrofach dla sh, bez składni specyficznej dla basha
  if ssh -o BatchMode=yes -o ConnectTimeout="$t" "$1" \
       "sh -lc 'command -v herdr >/dev/null 2>&1 || test -x \"\$HOME/.local/bin/herdr\"'" </dev/null >/dev/null 2>&1; then
    TRY_STAN=ok
  else
    TRY_STAN=brak_herdr; return 2
  fi
}
# tryb_opis_hosta ALIAS [--herdr] [--bez-szczegolow] — jedna linia opisu wyniku i (2. linia, gdy jest) co zrobić.
# --bez-szczegolow (raport doctora, który user wkleja publicznie): w gałęzi „inny błąd” NIE wstawia stderr ssh (zawiera nazwę
# hosta, użytkownika, adres) — tylko stałe zdanie; pozostałe kategorie nie niosą danych poza podanym ALIAS-em.
tryb_opis_hosta() {
  case " $* " in
    *" --bez-szczegolow "*) [ "$TRY_STAN" != blad ] || { printf "$TRY_T_H_BLAD_BEZ\n"; return 0; } ;;
  esac
  case $TRY_STAN in
    ok)           if [ "${2:-}" = --herdr ]; then printf "$TRY_T_H_OK\n" "$1"; else printf "$TRY_T_H_OK_BEZ_HERDR\n" "$1"; fi ;;
    odmowa)       printf "$TRY_T_H_ODMOWA\n%s\n" "$1" "$TRY_T_H_ODMOWA_CO" ;;
    nieosiagalny) printf "$TRY_T_H_NIEOSIAGALNY\n%s\n" "$1" "$TRY_T_H_NIEOSIAGALNY_CO" ;;
    klucz_hosta)  printf "$TRY_T_H_KLUCZ_HOSTA\n%s\n" "$1" "$TRY_T_H_KLUCZ_HOSTA_CO" ;;
    brak_herdr)   printf "$TRY_T_H_BRAK_HERDR\n%s\n" "$1" "$TRY_T_H_BRAK_HERDR_CO" ;;
    *)            printf "$TRY_T_H_BLAD\n%s\n" "$1" "$(printf '%s' "${TRY_BLAD:-?}" | tail -1)" "$TRY_T_H_BLAD_CO" ;;
  esac
}

# --- droga A: herdr lokalnie ---------------------------------------------------------------------------------------
# tryb_herdr_ours — the herdr program in KONZOLETO_BIN came from here (whatever the mode is now)
tryb_herdr_ours() { [ -s "${XDG_STATE_HOME:-$HOME/.local/state}/steamdeck/herdr-lokalnie/pliki" ]; }
# tryb_refresh — an update of konzoleto in the local mode: new scripts and key bindings, and in a terminal the question about
# a newer pinned herdr. A failure is reported and does not stop the update.
tryb_refresh() {
  [ "$(tryb_stan)" = lokalnie ] && tryb_herdr_ours || return 0
  if _try_interaktywnie; then tryb_herdr_lokalnie && return 0; fi
  bash "$TRY_REPO/herdr/install.sh" || _try_uwaga "$(printf "$TRY_T_INST_BLAD" "$TRY_REPO")"
}
# tryb_herdr_lokalnie [--uninstall] — kod 0 = herdr przypiętej wersji jest w KONZOLETO_BIN, skrypty i config zrobione
tryb_herdr_lokalnie() {
  local plik arch wersja url sha cel tmpd got rc
  if [ "${1:-}" = --uninstall ]; then
    ( KOMPONENT=herdr-lokalnie; . "$TRY_REPO/wspolne/kopia.sh"; zdejmij_wszystko )
    python3 -B "$TRY_REPO/herdr/lib/aktualizacje_herdr.py" przywroc "$(_try_herdr_config)" || true
    bash "$TRY_REPO/herdr/install.sh" --uninstall || true
    [ "$(tryb_stan)" = lokalnie ] && rm -f "$TRY_CFG/tryb"
    echo "$TRY_T_HL_ODINSTALOWANO"
    return 0
  fi
  plik=$(_try_przypiety)
  [ -f "$plik" ] || { _try_blad "$(printf "$TRY_T_HL_BRAK_PLIKU" "$plik")"; return 1; }
  arch=${KONZOLETO_ARCH:-$(uname -m)}
  wersja=$(_try_klucz WERSJA "$plik"); url=$(_try_klucz URL "$plik"); sha=$(_try_klucz "SHA256_$arch" "$plik")
  [ -n "$wersja" ] && [ -n "$url" ] || { _try_blad "$(printf "$TRY_T_HL_ZLY_PLIK" "$plik")"; return 1; }
  url=${url//\{WERSJA\}/$wersja}; url=${url//\{ARCH\}/$arch}
  cel=$(_try_bin)/herdr
  printf "$TRY_T_HL_TYTUL\n" "$wersja" "${url##*/}"
  printf "$TRY_T_HL_SKAD\n" "$url"
  printf "$TRY_T_HL_DOKAD\n" "$cel"
  case $sha in
    ""|DO_UZUPELNIENIA|*[!0-9a-f]*) _try_blad "$(printf "$TRY_T_HL_BRAK_SUMY" "$arch" "$plik" "$arch")"; return 1 ;;
  esac
  [ "${#sha}" = 64 ] || { _try_blad "$(printf "$TRY_T_HL_BRAK_SUMY" "$arch" "$plik" "$arch")"; return 1; }
  printf "$TRY_T_HL_SUMA\n" "$sha"
  echo "$TRY_T_HL_LICENCJA"

  if [ -f "$cel" ] && [ "$(sha256sum "$cel" | cut -d' ' -f1)" = "$sha" ]; then
    printf "$TRY_T_HL_JUZ_JEST\n" "$wersja" "$cel"
  else
    case ${KONZOLETO_HERDR:-} in
      1) ;;
      0) echo "$TRY_T_HL_ODMOWA"; return 1 ;;
      *) if ! _try_interaktywnie || ! _try_tak "$(printf "$TRY_T_HL_PYTANIE" "$wersja")"; then
           echo "$TRY_T_HL_ODMOWA"; return 1
         fi ;;
    esac
    for rc in curl sha256sum; do
      command -v "$rc" >/dev/null 2>&1 || { _try_blad "$(printf "$TRY_T_BRAK_PROGRAMU" "$rc" "herdr-lokalnie")"; return 1; }
    done
    tmpd=$(mktemp -d "${TMPDIR:-/tmp}/konzoleto-herdr.XXXXXX") || return 1
    printf "$TRY_T_HL_POBIERAM\n" "$url"
    # tylko https, bez wykonywania czegokolwiek z pobranego pliku przed sprawdzeniem sumy
    if ! curl -fL --proto '=https' --tlsv1.2 --retry 2 --connect-timeout 20 -o "$tmpd/herdr" "$url"; then
      rm -rf "$tmpd"; _try_blad "$(printf "$TRY_T_HL_BLAD_POBRANIA" "$url")"; return 1
    fi
    got=$(sha256sum "$tmpd/herdr" | cut -d' ' -f1)
    if [ "$got" != "$sha" ]; then
      rm -rf "$tmpd"; _try_blad "$(printf "$TRY_T_HL_ZLA_SUMA" "$sha" "$got")"; return 1
    fi
    echo "$TRY_T_HL_SUMA_OK"
    ( KOMPONENT=herdr-lokalnie; . "$TRY_REPO/wspolne/kopia.sh"; wstaw 755 "$tmpd/herdr" "$cel" ) || { rm -rf "$tmpd"; return 1; }
    rm -rf "$tmpd"
    printf "$TRY_T_HL_ZAINSTALOWANO\n" "$wersja" "$cel"
  fi

  rc=0; python3 -B "$TRY_REPO/herdr/lib/aktualizacje_herdr.py" wylacz "$(_try_herdr_config)" || rc=$?
  case $rc in 0) echo "$TRY_T_HL_AKT_WYLACZONE" ;; 10) echo "$TRY_T_HL_AKT_UZYTKOWNIKA" ;; *) _try_uwaga "$TRY_T_HL_AKT_BLAD" ;; esac

  echo "$TRY_T_HL_HOST"
  PATH="$(_try_bin):$PATH" bash "$TRY_REPO/herdr/install.sh" || return 1

  # The menu is not copied: without a list of their own the scripts read the default from the repo (by language) at run time.
  if [ -e "$TRY_CFG/menu.tsv" ]; then
    printf "$TRY_T_HL_MENU_JEST\n" "$TRY_CFG/menu.tsv"
  else
    printf "$TRY_T_HL_MENU_DEFAULT\n" "$(. "$TRY_REPO/herdr/lib/sciezki.sh"; konzoleto_menu_list)" "$TRY_CFG/menu.tsv"
  fi
  echo "$TRY_T_HL_AGENT"
  echo "$TRY_T_HL_GOTOWE"
}

# --- droga B: kreator ssh --------------------------------------------------------------------------------------------
_try_tylda() { case $1 in "$HOME"/*) printf '~/%s' "${1#"$HOME"/}" ;; *) printf '%s' "$1" ;; esac; }

# tryb_polacz [--usun] — kod 0 = blok zapisany i tryb ssh ustawiony (nawet gdy test połączenia jeszcze nie przechodzi)
tryb_polacz() {
  local sshd=$HOME/.ssh adres user dev klucz kn kid blok tmp rc t
  sshd=$HOME/.ssh
  if [ "${1:-}" = --usun ]; then
    python3 -B "$TRY_REPO/wspolne/blok_ssh.py" usun "$sshd/config"; rc=$?
    [ "$rc" = 0 ] || [ "$rc" = 3 ] || return 1
    rm -f "$TRY_CFG/host"
    [ "$(tryb_stan)" = ssh ] && rm -f "$TRY_CFG/tryb"
    printf "$TRY_T_PO_USUNIETO\n" "$sshd/config"
    return 0
  fi
  _try_interaktywnie || { _try_blad "$(printf "$TRY_T_BEZ_TERMINALA" "install.sh polacz")"; return 2; }
  for t in ssh ssh-keygen python3; do
    command -v "$t" >/dev/null 2>&1 || { _try_blad "$(printf "$TRY_T_BRAK_PROGRAMU" "$t" "install.sh polacz")"; return 1; }
  done
  echo "$TRY_T_PO_TYTUL"
  echo "$TRY_T_PO_TAILSCALE"
  echo

  _try_czytaj "$TRY_T_PO_ADRES"; adres=$TRY_ODP
  [ -n "$adres" ] || { echo "$TRY_T_PRZERWANO"; return 1; }
  [[ $adres =~ ^[A-Za-z0-9][A-Za-z0-9._:%-]*$ ]] || { _try_blad "$(printf "$TRY_T_PO_ZLY_ADRES" "$adres")"; return 1; }
  user=${USER:-$(id -un 2>/dev/null || echo user)}
  _try_czytaj "$(printf "$TRY_T_PO_USER" "$user")"; [ -z "$TRY_ODP" ] || user=$TRY_ODP
  [[ $user =~ ^[A-Za-z_][A-Za-z0-9._-]*$ ]] || { _try_blad "$(printf "$TRY_T_PO_ZLY_USER" "$user")"; return 1; }
  dev=deck
  _try_czytaj "$(printf "$TRY_T_PO_URZADZENIE" "$dev")"; [ -z "$TRY_ODP" ] || dev=$TRY_ODP
  [[ $dev =~ ^[A-Za-z0-9_-]+$ ]] || { _try_blad "$(printf "$TRY_T_PO_ZLE_URZADZENIE" "$dev")"; return 1; }

  # klucz: dedykowany konzoleto_ed25519 → istniejący id_ed25519 (za zgodą) → nowy dedykowany (za zgodą); nigdy nie nadpisujemy
  kn=$sshd/konzoleto_ed25519; kid=$sshd/id_ed25519
  if [ -f "$kn" ]; then
    klucz=$kn; printf "$TRY_T_PO_KLUCZ_JEST\n" "$(_try_tylda "$kn")"
  elif [ -f "$kid" ] && _try_tak "$(printf "$TRY_T_PO_KLUCZ_ID" "$(_try_tylda "$kid")")" t; then
    klucz=$kid
  else
    printf "$TRY_T_PO_KLUCZ_NOWY\n" "$(_try_tylda "$kn")"
    _try_tak "$TRY_T_PO_KLUCZ_TWORZ" || { echo "$TRY_T_PRZERWANO"; return 1; }
    mkdir -p "$sshd" && chmod 700 "$sshd"
    if _try_tak "$TRY_T_PO_KLUCZ_BEZ_HASLA"; then
      ssh-keygen -q -t ed25519 -N '' -C konzoleto -f "$kn" </dev/null || true
    else
      ssh-keygen -t ed25519 -C konzoleto -f "$kn" || true
    fi
    [ -f "$kn" ] && [ -f "$kn.pub" ] || { _try_blad "$(printf "$TRY_T_PO_KLUCZ_BLAD" "$kn")"; return 1; }
    klucz=$kn
  fi

  blok="# >>> konzoleto: połączenie z hostem herdr (install.sh polacz; nie edytuj tu, kreator nadpisuje ten blok)
Host $TRY_ALIAS
    HostName $adres
    User $user
    IdentityFile $(_try_tylda "$klucz")
    IdentitiesOnly yes
    SetEnv LC_URZADZENIE=$dev
    ServerAliveInterval 30
Match all
# <<< konzoleto"
  echo
  printf "$TRY_T_PO_BLOK\n" "$(_try_tylda "$sshd/config")" "$(_try_tylda "$sshd/config")"
  printf '%s\n' "$blok" | sed 's/^/    /'
  _try_tak "$TRY_T_PO_BLOK_ZAPISAC" || { echo "$TRY_T_PRZERWANO"; return 1; }
  tmp=$(mktemp) || return 1
  printf '%s\n' "$blok" > "$tmp"
  rc=0; python3 -B "$TRY_REPO/wspolne/blok_ssh.py" wstaw "$sshd/config" "$tmp" || rc=$?
  rm -f "$tmp"
  case $rc in
    0) printf "$TRY_T_PO_BLOK_ZAPISANY\n" "$(_try_tylda "$sshd/config")" ;;
    3) printf "$TRY_T_PO_BLOK_BEZ_ZMIAN\n" "$(_try_tylda "$sshd/config")" ;;
    *) _try_blad "$(printf "$TRY_T_PO_BLOK_BLAD" "$sshd/config")"; return 1 ;;
  esac
  mkdir -p "$TRY_CFG"
  printf '%s\n' "$TRY_ALIAS" > "$TRY_CFG/host"
  tryb_zapisz ssh
  printf "$TRY_T_ZAPISANO\n" ssh "$TRY_ALIAS"

  # klucz na host: tylko pokazujemy; ssh-copy-id wyłącznie za wyraźną zgodą
  echo
  echo "$TRY_T_PO_KOPIUJ"
  cat "$klucz.pub" 2>/dev/null
  echo "$TRY_T_PO_KOPIUJ_CMD"
  echo "    ssh-copy-id -i $(_try_tylda "$klucz.pub") $user@$adres"
  if command -v ssh-copy-id >/dev/null 2>&1 && _try_tak "$TRY_T_PO_KOPIUJ_TERAZ"; then
    ssh-copy-id -i "$klucz.pub" "$user@$adres" || _try_uwaga "$TRY_T_PO_KOPIUJ_BLAD"
  fi

  echo
  printf "$TRY_T_PO_TEST\n" "$(_try_timeout)" "$TRY_ALIAS"
  tryb_sprawdz_hosta "$TRY_ALIAS" --herdr || true
  tryb_opis_hosta "$TRY_ALIAS" --herdr
  echo
  printf "$TRY_T_PO_GOTOWE\n" "$TRY_ALIAS"
}

# --- cel `install.sh tryb` ---------------------------------------------------------------------------------------------
tryb_pokaz() {
  local s; s=$(tryb_stan)
  printf "$TRY_T_ST_TRYB\n" "${s:-$TRY_T_ST_NIE_WYBRANO}"
  [ "$s" = ssh ] && printf "$TRY_T_ST_HOST\n" "$(tryb_host)"
  return 0
}

tryb_polecenie() {
  local w=${1:-}
  if [ -z "$w" ]; then
    tryb_pokaz
    echo
    printf '  %s\n' "$TRY_T_OPIS_LOKALNIE" "$TRY_T_OPIS_SSH" "$TRY_T_OPIS_BRAK"
    if ! _try_interaktywnie; then echo "$TRY_T_ZMIEN"; return 0; fi
    _try_czytaj "$TRY_T_MENU"
    case $TRY_ODP in
      1|lokalnie) w=lokalnie ;;
      2|ssh)      w=ssh ;;
      3|brak)     w=brak ;;
      *)          echo "$TRY_T_BEZ_ZMIAN"; return 0 ;;
    esac
  fi
  case $w in
    lokalnie) if declare -F zal_sprawdz >/dev/null; then ZAL_HERDR_COMES=1 zal_sprawdz host || return 1; fi   # install.sh ładuje zaleznosci.sh
              tryb_herdr_lokalnie || return 1
              tryb_zapisz lokalnie && printf "$TRY_T_ZAPISANO\n" lokalnie "herdr $(tryb_wersja_przypieta)" ;;
    ssh)      tryb_polacz || return $? ;;
    brak)     tryb_zapisz brak && printf "$TRY_T_ZAPISANO\n" brak "-" ;;
    --usun|-u) rm -f "$TRY_CFG/tryb"; echo "$TRY_T_USUNIETO" ;;
    *)        _try_blad "$(printf "$TRY_T_NIEZNANY" "$w")"; return 2 ;;
  esac
}

# tryb_install REPO — the herdr step of `install.sh deck`. One question in a terminal: on this Deck (Enter), over ssh, later.
# The question names the download, so the answer is the consent and tryb_herdr_lokalnie does not ask again. Without a
# terminal only KONZOLETO_HERDR=1 installs herdr; otherwise the closing summary names the command. A saved mode is never
# changed, and a failure here does not stop the rest of the installation.
tryb_install() {
  local mode=""
  [ -z "$(tryb_stan)" ] || return 0
  case ${KONZOLETO_HERDR:-} in
    0) return 0 ;;
    1) mode=lokalnie ;;
    *) _try_interaktywnie || return 0
       _try_czytaj "$(printf "$TRY_T_INST_MENU" "$(tryb_wersja_przypieta)")"
       case $TRY_ODP in ""|1) mode=lokalnie ;; 2) mode=ssh ;; *) return 0 ;; esac ;;
  esac
  if [ "$mode" = lokalnie ]; then KONZOLETO_HERDR=1 tryb_polecenie lokalnie; else tryb_polecenie ssh; fi \
    || _try_uwaga "$(printf "$TRY_T_INST_BLAD" "$1")"
}

# jedno zdanie po `install.sh deck`, gdy trybu nie wybrano i ktoś patrzy w terminal; niczego nie wybiera
tryb_podpowiedz() {
  [ -n "$(tryb_stan)" ] && return 0
  [ -e "$TRY_CFG/tryb" ] && return 0
  [ -t 0 ] && [ -t 1 ] || return 0
  echo "$TRY_T_PODPOWIEDZ_DECK"
}
