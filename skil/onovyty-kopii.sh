#!/usr/bin/env bash
# Оновлює в sdi-tools копії скриптів, джерело яких — інші репозиторії:
#   edrsr_vybirka.py                            ← edrsr-tool: edrsr.py
#   skills/npa-redaktsii/scripts/skrypty/       ← npa-redaktsii: skrypty/ (усі файли)
#   skills/praktyka-vs-lpd/scripts/lpd/         ← case-law-supreme-court_lpd.court.gov.ua: scripts/poshuk.py, vidstup_zviazky.py
#   skills/praktyka-espl/scripts/hudoc.py       ← espl-hudoc: hudoc.py
#   skills/praktyka-codices/scripts/codices.py  ← codices-indeks: codices.py
#   skills/praktyka-cjeu/scripts/cjeu.py        ← cjeu-cellar: cjeu.py
# Автор: В'ячеслав Плескач
# Запуск:    bash skil/onovyty-kopii.sh [--edrsr ТЕКА] [--npa ТЕКА] [--lpd ТЕКА] [--espl ТЕКА] [--codices ТЕКА] [--cjeu ТЕКА]
#            (ТЕКА — клон відповідного репозиторію; без неї скрипт сам клонує публічний репозиторій у тимчасову теку)
# Перевірка: bash skil/onovyty-kopii.sh --perevirka [ті самі параметри]
#            (нічого не змінює; код 1, якщо якась копія відстала від джерела)
# Після оновлення: переглянути git diff, підняти version у .claude-plugin/plugin.json, commit і push.
set -euo pipefail
KORIN="$(cd "$(dirname "$0")/.." && pwd)"
PEREVIRKA=0; EDRSR=""; NPA=""; LPD=""; ESPL=""; CODICES=""; CJEU=""
while [ $# -gt 0 ]; do
  case "$1" in
    --perevirka) PEREVIRKA=1; shift ;;
    --edrsr) EDRSR="$2"; shift 2 ;;
    --npa)   NPA="$2";   shift 2 ;;
    --lpd)   LPD="$2";   shift 2 ;;
    --espl)  ESPL="$2";  shift 2 ;;
    --codices) CODICES="$2"; shift 2 ;;
    --cjeu) CJEU="$2"; shift 2 ;;
    *) echo "Невідомий параметр: $1" >&2; exit 2 ;;
  esac
done
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
GH=https://github.com/viacheslavpleskach-cpu
chastkovyi() {  # chastkovyi <репозиторій> <тека в ньому> — клон лише потрібної теки
  git clone -q --depth 1 --filter=blob:none --sparse "$GH/$1" "$TMP/$1"
  git -C "$TMP/$1" sparse-checkout set "$2" >/dev/null
}
if [ -z "$EDRSR" ]; then git clone -q --depth 1 "$GH/edrsr-tool" "$TMP/edrsr-tool"; EDRSR="$TMP/edrsr-tool"; fi
if [ -z "$NPA" ]; then chastkovyi npa-redaktsii skrypty; NPA="$TMP/npa-redaktsii"; fi
if [ -z "$LPD" ]; then chastkovyi case-law-supreme-court_lpd.court.gov.ua scripts; LPD="$TMP/case-law-supreme-court_lpd.court.gov.ua"; fi
if [ -z "$ESPL" ]; then git clone -q --depth 1 "$GH/espl-hudoc" "$TMP/espl-hudoc"; ESPL="$TMP/espl-hudoc"; fi
if [ -z "$CODICES" ]; then git clone -q --depth 1 "$GH/codices-indeks" "$TMP/codices-indeks"; CODICES="$TMP/codices-indeks"; fi
if [ -z "$CJEU" ]; then git clone -q --depth 1 "$GH/cjeu-cellar" "$TMP/cjeu-cellar"; CJEU="$TMP/cjeu-cellar"; fi
ZMIN=0
kopiia() {  # kopiia <джерело> <шлях у sdi-tools>
  if [ ! -f "$1" ]; then echo "Помилка: немає джерела $1" >&2; exit 2; fi
  if cmp -s "$1" "$KORIN/$2"; then
    echo "без змін: $2"
  elif [ "$PEREVIRKA" = 1 ]; then
    ZMIN=1; echo "ВІДСТАЛА: $2 відрізняється від джерела"
  else
    ZMIN=1; mkdir -p "$(dirname "$KORIN/$2")"; cp "$1" "$KORIN/$2"; echo "оновлено: $2"
  fi
}
kopiia "$EDRSR/edrsr.py" edrsr_vybirka.py
N=skills/npa-redaktsii/scripts/skrypty
for f in "$NPA"/skrypty/*; do [ -f "$f" ] && kopiia "$f" "$N/$(basename "$f")"; done
for f in "$KORIN/$N"/*; do  # файл, якого в джерелі вже немає
  [ -e "$f" ] || continue
  if [ ! -f "$NPA/skrypty/$(basename "$f")" ]; then
    ZMIN=1
    if [ "$PEREVIRKA" = 1 ]; then echo "ЗАЙВИЙ: $N/$(basename "$f") — у джерелі його немає"
    else rm -f "$f"; echo "видалено: $N/$(basename "$f")"; fi
  fi
done
for f in poshuk.py vidstup_zviazky.py; do kopiia "$LPD/scripts/$f" "skills/praktyka-vs-lpd/scripts/lpd/$f"; done
kopiia "$ESPL/hudoc.py" skills/praktyka-espl/scripts/hudoc.py
kopiia "$CODICES/codices.py" skills/praktyka-codices/scripts/codices.py
kopiia "$CJEU/cjeu.py" skills/praktyka-cjeu/scripts/cjeu.py
if [ "$ZMIN" = 1 ] && [ "$PEREVIRKA" = 1 ]; then
  echo "Запустіть bash skil/onovyty-kopii.sh, підніміть version у .claude-plugin/plugin.json і зробіть push." >&2
  exit 1
fi
if [ "$ZMIN" = 1 ]; then echo "Далі: підняти version у .claude-plugin/plugin.json, commit і push."; fi
