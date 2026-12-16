#!/usr/bin/env bash
# Збирає запасні ZIP семи скілів плагіна sdi-tools (основний шлях — сам плагін, цей — на випадок, якщо плагін недоступний):
#   sdi-tools        — SKILL.md і repo.tar.gz (знімок репозиторію з VERSIIA.txt);
#   npa-redaktsii    — тека skills/npa-redaktsii як є;
#   praktyka-vs-lpd  — тека skills/praktyka-vs-lpd як є;
#   praktyka-espl    — тека skills/praktyka-espl як є;
#   praktyka-codices — тека skills/praktyka-codices як є;
#   praktyka-cjeu    — тека skills/praktyka-cjeu як є;
#   sdi-backup       — тека skills/sdi-backup як є.
# Автор: В'ячеслав Плескач
# Запуск: bash skil/zibraty.sh <тека для результату>
# Результат: <тека>/<назва>.zip для кожного скіла, skily.kliuch (ключ вмісту всіх скілів), skily.versiia.txt (з чого зібрано).
set -euo pipefail
KORIN="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "${1:?Вкажіть теку для результату}"
OUT="$(cd "$1" && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
SKILY="sdi-tools npa-redaktsii praktyka-vs-lpd praktyka-espl praktyka-codices praktyka-cjeu sdi-backup"

# 1. sdi-tools: знімок — лише закомічені файли, без службових тек skil, skills, .claude-plugin і .github
S="$TMP/sdi-tools"; mkdir -p "$S" "$TMP/znimok"
cp "$KORIN/skills/sdi-tools/SKILL.md" "$S/"
git -C "$KORIN" archive HEAD -- . ':(exclude)skil' ':(exclude)skills' ':(exclude).claude-plugin' ':(exclude).github' | tar -x -C "$TMP/znimok"
EV="$(grep -o -m1 -E 'Версія [0-9]+(\.[0-9]+)+' "$TMP/znimok/edrsr_vybirka.py" | cut -d' ' -f2)"
ES="$(sha256sum "$TMP/znimok/edrsr_vybirka.py" | cut -d' ' -f1)"
VERSIIA="Знімок репозиторію sdi-tools для скіла «sdi-tools». Автор: В'ячеслав Плескач
sdi-tools: коміт $(git -C "$KORIN" log -1 --format='%h від %ad — %s' --date=format:%d.%m.%Y)
edrsr_vybirka.py: edrsr.py ${EV:-?}, sha256 $ES
Зібрано: $(TZ=Europe/Kyiv date +%d.%m.%Y)"
printf '%s\n' "$VERSIIA" > "$TMP/znimok/VERSIIA.txt"
# ключ вмісту — без VERSIIA.txt (у ньому дата збирання й коміт)
( cd "$TMP" && sha256sum sdi-tools/SKILL.md && cd znimok && find . -type f ! -name VERSIIA.txt -print0 | xargs -0 sha256sum ) > "$TMP/vmist.txt"
tar --sort=name --owner=0 --group=0 --numeric-owner -czf "$S/repo.tar.gz" -C "$TMP/znimok" .

# 2. npa-redaktsii, praktyka-vs-lpd, praktyka-espl, praktyka-codices, praktyka-cjeu і sdi-backup: теки скілів як є
for N in npa-redaktsii praktyka-vs-lpd praktyka-espl praktyka-codices praktyka-cjeu sdi-backup; do
  cp -r "$KORIN/skills/$N" "$TMP/$N"
  ( cd "$TMP" && find "$N" -type f -print0 | xargs -0 sha256sum ) >> "$TMP/vmist.txt"
done

# 3. перевірка шляхів, ключ вмісту, ZIP
for N in $SKILY; do
  if ( cd "$TMP" && find "$N" | LC_ALL=C grep -q '[^ -~]' ); then
    echo "Помилка: у скілі $N є шлях не з ASCII — claude.ai такий ZIP не прийме" >&2; exit 1
  fi
  rm -f "$OUT/$N.zip"
  ( cd "$TMP" && find "$N" | LC_ALL=C sort | zip -X -q "$OUT/$N.zip" -@ )
done
KLIUCH="$(LC_ALL=C sort "$TMP/vmist.txt" | sha256sum | cut -c1-12)"
printf '%s\n' "$KLIUCH" > "$OUT/skily.kliuch"
printf '%s\n' "$VERSIIA" > "$OUT/skily.versiia.txt"
echo "Зібрано в $OUT: sdi-tools.zip, npa-redaktsii.zip, praktyka-vs-lpd.zip, praktyka-espl.zip, praktyka-codices.zip, praktyka-cjeu.zip, sdi-backup.zip (ключ вмісту $KLIUCH)"
printf '%s\n' "$VERSIIA"
