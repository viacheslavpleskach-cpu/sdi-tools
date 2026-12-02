#!/usr/bin/env bash
# Збирає ZIP скіла «sdi-tools»: SKILL.md і repo.tar.gz (знімок репозиторію, edrsr_vybirka.py з edrsr-tool, VERSIIA.txt).
# Автор: В'ячеслав Плескач
# Запуск: bash skil/zibraty.sh <тека для результату> [тека клону edrsr-tool]
# Результат: <тека>/sdi-tools.zip, sdi-tools.kliuch (ключ вмісту), sdi-tools.versiia.txt (з чого зібрано).
set -euo pipefail
NAZVA="sdi-tools"
KORIN="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "${1:?Вкажіть теку для результату}"
OUT="$(cd "$1" && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
S="$TMP/$NAZVA"
komit() { git -C "$1" log -1 --format='%h від %ad — %s' --date=format:%d.%m.%Y; }
EDRSR="${2:-}"
if [ -z "$EDRSR" ]; then
  git clone -q --depth 1 https://github.com/viacheslavpleskach-cpu/edrsr-tool "$TMP/edrsr-tool"
  EDRSR="$TMP/edrsr-tool"
fi
mkdir -p "$S" "$TMP/znimok"
cp "$KORIN/skills/$NAZVA/SKILL.md" "$S/"
# знімок — лише закомічені файли, без службових тек skil, skills, .claude-plugin і .github
git -C "$KORIN" archive HEAD -- . ':(exclude)skil' ':(exclude)skills' ':(exclude).claude-plugin' ':(exclude).github' | tar -x -C "$TMP/znimok"
cp "$EDRSR/edrsr.py" "$TMP/znimok/edrsr_vybirka.py"
EV="$(grep -o -m1 -E 'Версія [0-9]+(\.[0-9]+)+' "$EDRSR/edrsr.py" | cut -d' ' -f2)"
ES="$(sha256sum "$EDRSR/edrsr.py" | cut -d' ' -f1)"
VERSIIA="Знімок репозиторію sdi-tools для скіла «sdi-tools». Автор: В'ячеслав Плескач
sdi-tools: коміт $(komit "$KORIN")
edrsr_vybirka.py: edrsr.py ${EV:-?}, edrsr-tool коміт $(git -C "$EDRSR" log -1 --format=%h), sha256 $ES
Зібрано: $(TZ=Europe/Kyiv date +%d.%m.%Y)"
printf '%s\n' "$VERSIIA" > "$TMP/znimok/VERSIIA.txt"
# ключ вмісту — без VERSIIA.txt (у ньому дата збирання)
( cd "$TMP" && sha256sum "$NAZVA/SKILL.md" && cd znimok && find . -type f ! -name VERSIIA.txt -print0 | xargs -0 sha256sum ) > "$TMP/vmist.txt"
tar --sort=name --owner=0 --group=0 --numeric-owner -czf "$S/repo.tar.gz" -C "$TMP/znimok" .

# --- перевірка шляхів, ключ вмісту, ZIP ---
if ( cd "$TMP" && find "$NAZVA" | LC_ALL=C grep -q '[^ -~]' ); then
  echo "Помилка: у скілі є шлях не з ASCII — claude.ai такий ZIP не прийме" >&2; exit 1
fi
KLIUCH="$(LC_ALL=C sort "$TMP/vmist.txt" | sha256sum | cut -c1-12)"
rm -f "$OUT/$NAZVA.zip"
( cd "$TMP" && find "$NAZVA" | LC_ALL=C sort | zip -X -q "$OUT/$NAZVA.zip" -@ )
printf '%s\n' "$KLIUCH" > "$OUT/$NAZVA.kliuch"
printf '%s\n' "$VERSIIA" > "$OUT/$NAZVA.versiia.txt"
echo "Зібрано: $OUT/$NAZVA.zip (ключ вмісту $KLIUCH)"
printf '%s\n' "$VERSIIA"
