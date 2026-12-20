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
#            --lyshe edrsr[,npa,lpd,espl,codices,cjeu] — лише копії названих джерел (інші не клонуються й не змінюються);
#            так після push у одне джерело в sdi-tools не потрапляють зміни інших джерел з інших чатів (з 20.12.2026)
# Перевірка: bash skil/onovyty-kopii.sh --perevirka [ті самі параметри]
#            (нічого не змінює; код 1, якщо якась копія відстала від джерела)
# Після оновлення: переглянути git diff, підняти version у .claude-plugin/plugin.json, commit і push.
set -euo pipefail
KORIN="$(cd "$(dirname "$0")/.." && pwd)"
PEREVIRKA=0; LYSHE=""; EDRSR=""; NPA=""; LPD=""; ESPL=""; CODICES=""; CJEU=""
while [ $# -gt 0 ]; do
  case "$1" in
    --perevirka) PEREVIRKA=1; shift ;;
    --lyshe) LYSHE=",$2,"; shift 2 ;;
    --edrsr) EDRSR="$2"; shift 2 ;;
    --npa)   NPA="$2";   shift 2 ;;
    --lpd)   LPD="$2";   shift 2 ;;
    --espl)  ESPL="$2";  shift 2 ;;
    --codices) CODICES="$2"; shift 2 ;;
    --cjeu) CJEU="$2"; shift 2 ;;
    *) echo "Невідомий параметр: $1" >&2; exit 2 ;;
  esac
done
for x in $(printf '%s' "$LYSHE" | tr ',' ' '); do
  case "$x" in edrsr|npa|lpd|espl|codices|cjeu) ;; *) echo "Невідоме джерело в --lyshe: $x (edrsr, npa, lpd, espl, codices, cjeu)" >&2; exit 2 ;; esac
done
vybrano() { [ -z "$LYSHE" ] || case "$LYSHE" in *",$1,"*) return 0 ;; *) return 1 ;; esac; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
GH=https://github.com/viacheslavpleskach-cpu
chastkovyi() {  # chastkovyi <репозиторій> <тека в ньому> — клон лише потрібної теки
  git clone -q --depth 1 --filter=blob:none --sparse "$GH/$1" "$TMP/$1"
  git -C "$TMP/$1" sparse-checkout set "$2" >/dev/null
}
if vybrano edrsr && [ -z "$EDRSR" ]; then git clone -q --depth 1 "$GH/edrsr-tool" "$TMP/edrsr-tool"; EDRSR="$TMP/edrsr-tool"; fi
if vybrano npa && [ -z "$NPA" ]; then chastkovyi npa-redaktsii skrypty; NPA="$TMP/npa-redaktsii"; fi
if vybrano lpd && [ -z "$LPD" ]; then chastkovyi case-law-supreme-court_lpd.court.gov.ua scripts; LPD="$TMP/case-law-supreme-court_lpd.court.gov.ua"; fi
if vybrano espl && [ -z "$ESPL" ]; then git clone -q --depth 1 "$GH/espl-hudoc" "$TMP/espl-hudoc"; ESPL="$TMP/espl-hudoc"; fi
if vybrano codices && [ -z "$CODICES" ]; then git clone -q --depth 1 "$GH/codices-indeks" "$TMP/codices-indeks"; CODICES="$TMP/codices-indeks"; fi
if vybrano cjeu && [ -z "$CJEU" ]; then git clone -q --depth 1 "$GH/cjeu-cellar" "$TMP/cjeu-cellar"; CJEU="$TMP/cjeu-cellar"; fi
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
if vybrano edrsr; then kopiia "$EDRSR/edrsr.py" edrsr_vybirka.py; fi
N=skills/npa-redaktsii/scripts/skrypty
if vybrano npa; then
  for f in "$NPA"/skrypty/*; do [ -f "$f" ] && kopiia "$f" "$N/$(basename "$f")"; done
  for f in "$KORIN/$N"/*; do  # файл, якого в джерелі вже немає
    [ -e "$f" ] || continue
    if [ ! -f "$NPA/skrypty/$(basename "$f")" ]; then
      ZMIN=1
      if [ "$PEREVIRKA" = 1 ]; then echo "ЗАЙВИЙ: $N/$(basename "$f") — у джерелі його немає"
      else rm -f "$f"; echo "видалено: $N/$(basename "$f")"; fi
    fi
  done
fi
if vybrano lpd; then for f in poshuk.py vidstup_zviazky.py; do kopiia "$LPD/scripts/$f" "skills/praktyka-vs-lpd/scripts/lpd/$f"; done; fi
if vybrano espl; then kopiia "$ESPL/hudoc.py" skills/praktyka-espl/scripts/hudoc.py; fi
if vybrano codices; then kopiia "$CODICES/codices.py" skills/praktyka-codices/scripts/codices.py; fi
if vybrano cjeu; then kopiia "$CJEU/cjeu.py" skills/praktyka-cjeu/scripts/cjeu.py; fi
if [ -n "$LYSHE" ]; then echo "Перевірено лише: $(printf '%s' "$LYSHE" | sed 's/^,//; s/,$//'); інші копії не звірялися."; fi
if [ "$ZMIN" = 1 ] && [ "$PEREVIRKA" = 1 ]; then
  echo "Запустіть bash skil/onovyty-kopii.sh, підніміть version у .claude-plugin/plugin.json і зробіть push." >&2
  exit 1
fi
if [ "$ZMIN" = 1 ]; then echo "Далі: підняти version у .claude-plugin/plugin.json, commit і push."; fi
