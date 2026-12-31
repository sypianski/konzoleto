# Which Konsole versions the files in konsole-deck/kxmlgui/ are made for. Meant to be sourced; defines functions only.
#
# konsole-deck/kxmlgui/KONSOLE_WERSJA has one version per line. The first one is the version default-shortcuts.tsv describes;
# the others ship the same .rc files and no shortcut that is missing from that table. Only X.Y counts: patch releases do
# not change the interface.

# konsole_version_known <version> <KONSOLE_WERSJA file>
konsole_version_known() {
  awk -F. -v version="$1" 'BEGIN { split(version, v, ".") } NF > 1 && $1 == v[1] && $2 == v[2] { found = 1 } END { exit !found }' "$2" 2>/dev/null
}

# konsole_versions <KONSOLE_WERSJA file>: "26.04, 25.04" for messages, "?" when there is no list
konsole_versions() {
  local list
  list=$(awk -F. 'NF > 1 { printf "%s%s.%s", sep, $1, $2; sep = ", " }' "$1" 2>/dev/null) || true
  printf '%s' "${list:-?}"
}
