#!/usr/bin/env bash
# herdr/install.sh — linkuje skrypty z herdr/bin do ~/.local/bin na maszynie, na której stoi herdr
# (u autora: VPS; Konsole na Decku łączy się z nią przez ssh).
#
#   bash herdr/install.sh              zainstaluj / przepnij symlinki
#   bash herdr/install.sh --dry-run    tylko pokaż, co by się stało
#   bash herdr/install.sh --uninstall  usuń symlinki wskazujące na to repo (cudzych plików nie rusza)
#
# KONZOLETO_BIN — inny katalog docelowy niż ~/.local/bin.
# Overlay (your own additions; updates of the repo never touch them): scripts from bin/ and key bindings from config-pad.toml
# in <repo>/private (KONZOLETO_PRIVATE_DIR) and in ~/.config/konzoleto are linked and merged too; the later directory wins on
# the same name, and both win over the repo. The bindings go into their own block ("# >>> konzoleto-overlay"). An overlay with
# bin/ gets a link lib -> herdr/lib, so its scripts find the libraries at ../lib like the scripts of the repo.
# Config herdr: część padowa (herdr/config-pad.toml) trafia do HERDR_CONFIG (domyślnie ~/.config/herdr/config.toml) jako blok
# między znacznikami „# >>> konzoleto” i „# <<< konzoleto” plus akordy ctrl+alt w [keys] (herdr/lib/konfig_herdr.py; kopia
# configu: config.toml.bak-konzoleto). --uninstall zdejmuje blok i te akordy. KONZOLETO_BEZ_CONFIGU=1 pomija config.
# Skrypty znajdują dane (menu.tsv, profile-urzadzen.tsv, herdr/lib) po prawdziwej ścieżce pliku, więc repo może leżeć
# gdziekolwiek, ale po przeniesieniu uruchom ten skrypt ponownie.
set -euo pipefail

HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
. "$HERE/../wspolne/jezyk.sh"

# --- teksty dla użytkownika (PL w HI_T_*, EN w HI_E_*; wybór języka: wspolne/jezyk.sh) --------------------------------
HI_T_POMOC='herdr/install.sh — linkuje skrypty z herdr/bin do ~/.local/bin na maszynie, na której stoi herdr
(u autora: VPS; Konsole na Decku łączy się z nią przez ssh).

  bash herdr/install.sh              zainstaluj / przepnij symlinki
  bash herdr/install.sh --dry-run    tylko pokaż, co by się stało
  bash herdr/install.sh --uninstall  usuń symlinki wskazujące na to repo (cudzych plików nie rusza)

KONZOLETO_BIN — inny katalog docelowy niż ~/.local/bin.
Nakładka (własne dodatki, aktualizacje repo ich nie ruszają): skrypty z bin/ i wiązania klawiszy z config-pad.toml
w <repo>/private (KONZOLETO_PRIVATE_DIR) i w ~/.config/konzoleto też są linkowane i scalane; przy tej samej nazwie wygrywa
drugi katalog, a oba wygrywają z repo. Wiązania trafiają do osobnego bloku („# >>> konzoleto-overlay”).
Config herdr: część padowa (herdr/config-pad.toml) trafia do HERDR_CONFIG (domyślnie ~/.config/herdr/config.toml) jako blok
między znacznikami „# >>> konzoleto” i „# <<< konzoleto” plus akordy ctrl+alt w [keys] (herdr/lib/konfig_herdr.py; kopia
configu: config.toml.bak-konzoleto). --uninstall zdejmuje blok i te akordy. KONZOLETO_BEZ_CONFIGU=1 pomija config.
Skrypty znajdują dane (menu.tsv, profile-urzadzen.tsv, herdr/lib) po prawdziwej ścieżce pliku, więc repo może leżeć'
HI_T_NIEZNANA_OPCJA='Nieznana opcja: %s (użyj --dry-run, --uninstall)'
HI_T_PRZEPIETO='  przepięto: %s (był: %s)'
HI_T_IDENTYCZNY='  zastąpiono identyczny plik: %s'
HI_T_INNY_PLIK='  UWAGA: %s to inny zwykły plik — zachowuję jako %s.bak-konzoleto'
HI_T_PRZELADOWANY='  herdr: config przeładowany'
HI_T_PRZELADUJ='  herdr: przeładuj config ręcznie (herdr server reload-config)'
HI_T_USUNIETO='Usunięto symlinków: %s (z %s).'
HI_T_GOTOWE='Gotowe: nowych %s, przepiętych %s, już dobrych %s, kopii zapasowych %s  (katalog: %s).'
HI_T_PATH='UWAGA: %s nie jest w $PATH tej powłoki.'
HI_T_OVERLAY='  nakładka: %s skryptów z %s'
HI_T_OVERLAY_REPLACES='  nakładka: %s zastępuje skrypt z repo (%s)'
HI_T_OVERLAY_LIB='  UWAGA: %s istnieje i nie jest linkiem do bibliotek konzoleto; skrypty nakładki nie znajdą ../lib'
HI_T_DANGLING='  usunięto wiszący link: %s (był: %s)'
HI_E_POMOC='herdr/install.sh — links the scripts from herdr/bin into ~/.local/bin on the machine where herdr runs
(the author uses a VPS; Konsole on the Deck connects to it over ssh).

  bash herdr/install.sh              install / relink the symlinks
  bash herdr/install.sh --dry-run    only show what would happen
  bash herdr/install.sh --uninstall  remove the symlinks pointing at this repo (files from elsewhere are not touched)

KONZOLETO_BIN — a target directory other than ~/.local/bin.
Overlay (your own additions; repo updates never touch them): scripts from bin/ and key bindings from config-pad.toml
in <repo>/private (KONZOLETO_PRIVATE_DIR) and in ~/.config/konzoleto are linked and merged too; on the same name the
second directory wins, and both win over the repo. The bindings go into their own block ("# >>> konzoleto-overlay").
herdr config: the pad part (herdr/config-pad.toml) goes into HERDR_CONFIG (default ~/.config/herdr/config.toml) as a block
between the markers "# >>> konzoleto" and "# <<< konzoleto", plus the ctrl+alt chords in [keys] (herdr/lib/konfig_herdr.py;
config backup: config.toml.bak-konzoleto). --uninstall removes the block and those chords. KONZOLETO_BEZ_CONFIGU=1 skips the config.
The scripts find their data (menu.tsv, profile-urzadzen.tsv, herdr/lib) by the real file path, so the repo can live
anywhere, but after moving it run this script again.'
HI_E_NIEZNANA_OPCJA='Unknown option: %s (use --dry-run, --uninstall)'
HI_E_PRZEPIETO='  relinked: %s (was: %s)'
HI_E_IDENTYCZNY='  replaced an identical file: %s'
HI_E_INNY_PLIK='  WARNING: %s is a different regular file — keeping it as %s.bak-konzoleto'
HI_E_PRZELADOWANY='  herdr: config reloaded'
HI_E_PRZELADUJ='  herdr: reload the config by hand (herdr server reload-config)'
HI_E_USUNIETO='Symlinks removed: %s (from %s).'
HI_E_GOTOWE='Done: new %s, relinked %s, already fine %s, backups %s  (directory: %s).'
HI_E_PATH='WARNING: %s is not in $PATH of this shell.'
HI_E_OVERLAY='  overlay: %s scripts from %s'
HI_E_OVERLAY_REPLACES='  overlay: %s replaces the script from the repo (%s)'
HI_E_OVERLAY_LIB='  WARNING: %s exists and is not a link to the konzoleto libraries; overlay scripts will not find ../lib'
HI_E_DANGLING='  removed a dangling link: %s (was: %s)'
jezyk_wybierz HI
BINDIR=${KONZOLETO_BIN:-$HOME/.local/bin}
tryb=install dry=0
for a in "$@"; do
  case $a in
    --uninstall) tryb=uninstall ;;
    --dry-run)   dry=1 ;;
    -h|--help)   printf '%s\n' "$HI_T_POMOC"; exit 0 ;;
    *) printf "$HI_T_NIEZNANA_OPCJA\n" "$a" >&2; exit 2 ;;
  esac
done

[ "$tryb" = uninstall ] || { . "$HERE/../wspolne/zaleznosci.sh"; zal_sprawdz host || exit 1; }   # wymagane braki przerywają przed zmianami

# settings and blocks of an installation from before the change of the technical name
if [ "$dry" != 1 ]; then . "$HERE/../wspolne/migrate.sh"; migrate_run "$HERE/.."; HERE=$(cd "$HERE" && pwd -P); fi

wykonaj() { if [ "$dry" = 1 ]; then echo "    [dry-run] $*"; else "$@"; fi; }
[ "$dry" = 1 ] || mkdir -p "$BINDIR"

# Overlay directories, from the lowest to the highest priority (see the header). The repo's own scripts come first.
REPO=$(dirname "$HERE")
OVERLAY_PRIVATE=${KONZOLETO_PRIVATE_DIR:-$REPO/private}
OVERLAY_CONFIG=${XDG_CONFIG_HOME:-$HOME/.config}/konzoleto
OVERLAYS=("$OVERLAY_PRIVATE" "$OVERLAY_CONFIG")
SOURCES=("$HERE/bin"); for o in "${OVERLAYS[@]}"; do SOURCES+=("$o/bin"); done

nowe=0 przepiete=0 ok=0 kopie=0 usuniete=0

# Links left behind by scripts that no longer exist (renamed in the repo, deleted from an overlay): only ours, only dangling.
for l in "$BINDIR"/*; do
  [ -L "$l" ] && [ ! -e "$l" ] || continue
  t=$(readlink "$l")
  for d in "${SOURCES[@]}"; do
    case $t in "$d"/*) printf "$HI_T_DANGLING\n" "${l##*/}" "$t"; wykonaj rm "$l"; break ;; esac
  done
done

if [ "$tryb" = uninstall ]; then
  for d in "${SOURCES[@]}"; do
    for f in "$d"/*; do
      [ -f "$f" ] || continue
      cel=$BINDIR/${f##*/}
      if [ -L "$cel" ] && [ "$(readlink -f "$cel")" = "$(readlink -f "$f")" ]; then
        wykonaj rm "$cel"; usuniete=$((usuniete + 1))
      fi
    done
  done
  # the library links of overlays outside the repo (the one in <repo>/private belongs to that tree and stays)
  for o in "${OVERLAYS[@]}"; do
    if [ "$o" != "$REPO/private" ] && [ -L "$o/lib" ] && [ "$(readlink -f "$o/lib")" = "$HERE/lib" ]; then wykonaj rm "$o/lib"; fi
  done
else
  declare -A zrodlo=()          # script name -> file that gets linked (the last directory holding the name wins)
  for d in "${SOURCES[@]}"; do
    n_overlay=0
    for f in "$d"/*; do
      [ -f "$f" ] || continue                     # tylko zwykłe pliki (nie __pycache__); bez warunku +x: herdr-fokus-historio
                                                  # ma tryb 644, bo usługa systemd uruchamia go przez `python3 …`
      n=${f##*/}
      if [ "$d" != "$HERE/bin" ]; then
        n_overlay=$((n_overlay + 1))
        [ -z "${zrodlo[$n]:-}" ] || printf "$HI_T_OVERLAY_REPLACES\n" "$n" "$f"
      fi
      zrodlo[$n]=$f
    done
    if [ "$d" != "$HERE/bin" ] && [ "$n_overlay" -gt 0 ]; then
      printf "$HI_T_OVERLAY\n" "$n_overlay" "$d"
      # ../lib next to the overlay's bin/: relative inside the repo (survives moving the clone), absolute elsewhere
      lib=${d%/bin}/lib; cel_lib=$HERE/lib; [ "${d%/bin}" = "$REPO/private" ] && cel_lib=../herdr/lib
      if [ -L "$lib" ] || [ ! -e "$lib" ]; then
        [ "$(readlink "$lib" 2>/dev/null)" = "$cel_lib" ] || wykonaj ln -sfn "$cel_lib" "$lib"
      else
        printf "$HI_T_OVERLAY_LIB\n" "$lib"
      fi
    fi
  done

  for n in $(printf '%s\n' "${!zrodlo[@]}" | LC_ALL=C sort); do
    f=${zrodlo[$n]}; cel=$BINDIR/$n
    if [ -L "$cel" ]; then
      if [ "$(readlink -f "$cel")" = "$(readlink -f "$f")" ]; then ok=$((ok + 1)); continue; fi
      printf "$HI_T_PRZEPIETO\n" "$n" "$(readlink "$cel")"; przepiete=$((przepiete + 1))
    elif [ -e "$cel" ]; then
      if cmp -s "$f" "$cel"; then
        printf "$HI_T_IDENTYCZNY\n" "$n"; przepiete=$((przepiete + 1))
      else
        printf "$HI_T_INNY_PLIK\n" "$cel" "$n"
        wykonaj mv "$cel" "$cel.bak-konzoleto"; kopie=$((kopie + 1))
      fi
    else
      nowe=$((nowe + 1))
    fi
    wykonaj ln -sfn "$f" "$cel"
  done
fi

CFG=${HERDR_CONFIG:-$HOME/.config/herdr/config.toml}
if [ "${KONZOLETO_BEZ_CONFIGU:-0}" != 1 ]; then
  akcja=scal; [ "$tryb" = uninstall ] && akcja=usun
  opcje=(); [ "$dry" = 1 ] && opcje+=(--dry-run)
  [ "$BINDIR" != "$HOME/.local/bin" ] && opcje+=(--bin "$BINDIR")
  if [ "$akcja" = scal ]; then
    for o in "${OVERLAYS[@]}"; do [ -f "$o/config-pad.toml" ] && opcje+=(--overlay "$o/config-pad.toml"); done
  fi
  if [ "$akcja" = usun ] && [ ! -e "$CFG" ]; then :
  else
    python3 -B "$HERE/lib/konfig_herdr.py" "$akcja" "$CFG" "${opcje[@]+"${opcje[@]}"}" \
      || [ "$akcja" = usun ] || exit $?          # a config that cannot be cleaned does not stop the uninstallation
    if [ "$dry" != 1 ] && command -v herdr >/dev/null && herdr status server >/dev/null 2>&1; then
      herdr server reload-config >/dev/null 2>&1 && echo "$HI_T_PRZELADOWANY" || echo "$HI_T_PRZELADUJ"
    fi
  fi
fi

if [ "$tryb" = uninstall ]; then
  printf "$HI_T_USUNIETO\n" "$usuniete" "$BINDIR"
else
  printf "$HI_T_GOTOWE\n" "$nowe" "$przepiete" "$ok" "$kopie" "$BINDIR"
  case ":$PATH:" in *":$BINDIR:"*) ;; *) printf "$HI_T_PATH\n" "$BINDIR" ;; esac
fi

# the optional skills for Claude Code (skills/): asked about once; the uninstallation takes back only our unchanged files
if [ "$dry" != 1 ]; then
  . "$HERE/../wspolne/skills.sh"
  if [ "$tryb" = uninstall ]; then skills_remove
  else
    skills_offer
    . "$HERE/../wspolne/customize.sh"; customize_hint
  fi
fi
