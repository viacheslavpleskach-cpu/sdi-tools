#!/usr/bin/env bash
# Оновлює в sdi-tools копії скриптів, джерело яких — інші репозиторії.
# Зараз: edrsr_vybirka.py ← edrsr.py з edrsr-tool.
# Автор: В'ячеслав Плескач
# Запуск:    bash skil/onovyty-kopii.sh [тека клону edrsr-tool]
#            (без аргументу — клонує публічний edrsr-tool у тимчасову теку)
# Перевірка: bash skil/onovyty-kopii.sh --perevirka [тека клону edrsr-tool]
#            (нічого не змінює; код 1, якщо якась копія відстала від джерела)
# Після оновлення: переглянути git diff, підняти version у .claude-plugin/plugin.json, commit і push.
set -euo pipefail
KORIN="$(cd "$(dirname "$0")/.." && pwd)"
PEREVIRKA=0
if [ "${1:-}" = "--perevirka" ]; then PEREVIRKA=1; shift; fi
EDRSR="${1:-}"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
if [ -z "$EDRSR" ]; then
  git clone -q --depth 1 https://github.com/viacheslavpleskach-cpu/edrsr-tool "$TMP/edrsr-tool"
  EDRSR="$TMP/edrsr-tool"
fi
ZMIN=0
kopiia() {  # kopiia <джерело> <шлях у sdi-tools>
  if cmp -s "$1" "$KORIN/$2"; then
    echo "без змін: $2"
  elif [ "$PEREVIRKA" = 1 ]; then
    ZMIN=1; echo "ВІДСТАЛА: $2 відрізняється від джерела"
  else
    ZMIN=1; mkdir -p "$(dirname "$KORIN/$2")"; cp "$1" "$KORIN/$2"; echo "оновлено: $2"
  fi
}
kopiia "$EDRSR/edrsr.py" edrsr_vybirka.py
if [ "$ZMIN" = 1 ] && [ "$PEREVIRKA" = 1 ]; then
  echo "Запустіть bash skil/onovyty-kopii.sh, підніміть version у .claude-plugin/plugin.json і зробіть push." >&2
  exit 1
fi
if [ "$ZMIN" = 1 ]; then echo "Далі: підняти version у .claude-plugin/plugin.json, commit і push."; fi
