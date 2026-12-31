# jezyk.sh — wybór języka komunikatów instalatorów: polski albo angielski (TASK-22). Do `source`.
#   . "$HERE/wspolne/jezyk.sh"
# Język (KONZOLETO_JEZYK=pl|en; to wynik, nie wejście — nie ustawiaj go z zewnątrz) wybierany po kolei z:
#   1. KONZOLETO_LANG (pl | en; pl_PL.UTF-8 też się liczy),
#   2. pliku ~/.config/konzoleto/lang (jedna linia, np. „pl”) — dla skryptów odpalanych przez Butiko, które nie widzą
#      zmiennych z powłoki użytkownika,
#   3. pierwszej niepustej z LC_ALL, LC_MESSAGES, LANG.
# Prefiks „pl” → polski, wszystko inne (także pusty, C, POSIX) → angielski.
#
# Konwencja tekstów: w skrypcie leżą dwa bloki zmiennych o tych samych nazwach końcówek,
#   PREF_T_NAZWA='tekst po polsku'     PREF_E_NAZWA='text in English'
# a po obu blokach skrypt woła `jezyk_wybierz PREF`: przy angielskim kopiuje każde PREF_E_X do PREF_T_X. Reszta skryptu
# czyta tylko PREF_T_*. Brak angielskiego odpowiednika = zostaje polski (nigdy pusty tekst). Test w tests/ pilnuje, żeby
# każda zmienna PREF_T_X miała PREF_E_X (i odwrotnie) i tyle samo znaczników %s.

# The variables were called KONSOLETO_* until 0.8.x (own scripts, an older redirect into the Butiko recipe): a former
# name counts when the new one is not set.
_jez_former_variables() {
  local old new
  for old in ${!KONSOLETO_@}; do
    new=KONZOLETO_${old#KONSOLETO_}
    [ -n "${!new+x}" ] || export "$new=${!old}"
  done
}
_jez_former_variables

_jez_wykryj() {
  local v=${KONZOLETO_LANG:-} plik
  if [ -z "$v" ]; then
    plik=${XDG_CONFIG_HOME:-${HOME:-/nonexistent}/.config}/konzoleto/lang
    [ -r "$plik" ] || plik=${plik%/konzoleto/lang}/konsoleto/lang        # before the move (wspolne/migrate.sh)
    if [ -r "$plik" ]; then read -r v < "$plik" || true; v=${v//[[:space:]]/}; fi   # bez zewnętrznych poleceń
  fi
  [ -n "$v" ] || v=${LC_ALL:-}
  [ -n "$v" ] || v=${LC_MESSAGES:-}
  [ -n "$v" ] || v=${LANG:-}
  case ${v,,} in
    pl|pl_*|pl.*|pl@*|pl-*) KONZOLETO_JEZYK=pl ;;
    *)                      KONZOLETO_JEZYK=en ;;
  esac
}
_jez_wykryj

# jezyk_wybierz PREF — przy angielskim podmienia PREF_T_* na PREF_E_*
jezyk_wybierz() {
  [ "$KONZOLETO_JEZYK" = en ] || return 0
  local pre="${1}_E_" n
  for n in $(compgen -A variable "$pre"); do
    printf -v "${1}_T_${n#"$pre"}" '%s' "${!n}"
  done
}
