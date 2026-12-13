#!/usr/bin/env bash
# Підготовка робочої теки sdi-tools у новому середовищі. Автор: В'ячеслав Плескач. Версія 2.3 (13.12.2026): ijson — потоковий розбір набору розподілу ВРП (vrp_vidkryti_dani.py rozpodil, 1,7 ГБ). Версія 2.2.1 (13.12.2026): підказка застарілого режиму <sha256> не посилається на неіснуючу фразу інструкції. Версія 2.2 (01.12.2026): українська мова OCR — насамперед з репозиторію (tessdata/ukr.traineddata), apt — запасний.
# Запуск із робочої теки sdi-tools, окремою командою:
#   bash get.sh            — звичайний режим: лише залежності, OCR і посилання на реєстр ВП ВС;
#                            edrsr_vybirka.py з 02.12.2026 лежить у репозиторії (копія edrsr.py з edrsr-tool);
#   bash get.sh <sha256>   — застарілий режим: завантажує edrsr.py з edrsr-tool поверх наявної копії і звіряє sha256.
# Що робить:
#   1) лише якщо передано sha256: отримує скрипт ЄДРСР клонуванням публічного edrsr-tool як edrsr_vybirka.py
#      (єдина копія скрипта) і сам звіряє його sha256 з переданим. Не збігається — файл видаляє, показує
#      версію, коміт і останні зміни edrsr-tool і зупиняється з кодом 3 (нічого більше не робить);
#      без sha256 скрипт ЄДРСР не завантажує (наявну копію не чіпає, але й не звіряє);
#   2) жодних скриптів не запускає; перевірка доступу (check) за потреби — окремою командою:
#      cd ~ && python3 -I <тека>/edrsr_vybirka.py check;
#   3) якщо поруч склоновано postanovi_VP-VS-monitoring — робить посилання на реєстр постанов ВП ВС;
#   4) встановлює відсутні залежності скриптів sdi-tools і edrsr_vybirka.py (самі скрипти пакетів не ставлять);
#   5) ставить українську мову для OCR сканів: копіює tessdata/ukr.traineddata з цього репозиторію (набір tessdata,
#      точніший за tessdata_fast із пакета apt; Apache 2.0) після звірки sha256 — також замість уже встановленої
#      іншої версії; якщо файл не підходить — tesseract-ocr-ukr через apt.
set -e
cd "$(dirname "$0")"

SHA_DOZVIL="${1:-}"
if [ -n "$SHA_DOZVIL" ]; then
  if ! printf '%s' "$SHA_DOZVIL" | grep -qiE '^[0-9a-f]{64}$'; then
    echo "! Аргумент має бути повним sha256 (64 шістнадцяткові знаки): bash get.sh <sha256>" >&2
    exit 2
  fi
  SHA_DOZVIL=$(printf '%s' "$SHA_DOZVIL" | tr 'A-F' 'a-f')
  rm -rf .edrsr-tool
  git clone --depth 5 -q https://github.com/viacheslavpleskach-cpu/edrsr-tool .edrsr-tool
  SHA_FAKT=$(sha256sum .edrsr-tool/edrsr.py | cut -d' ' -f1)
  VERSIIA=$(grep -m1 -o 'Версія [0-9.]*' .edrsr-tool/edrsr.py || echo 'версія не вказана')
  KOMIT=$(git -C .edrsr-tool log -1 --format=%h)
  if [ "$SHA_FAKT" != "$SHA_DOZVIL" ]; then
    echo "! sha256 edrsr.py не збігається з дозволеним (оновлено edrsr-tool або передано хибний хеш)." >&2
    echo "  У edrsr-tool зараз: $VERSIIA, коміт $KOMIT, sha256 $SHA_FAKT" >&2
    echo "  Дозволено sha256 $SHA_DOZVIL — скрипт ЄДРСР НЕ збережено, edrsr_vybirka.py видалено." >&2
    echo "  Останні зміни edrsr-tool:" >&2
    git -C .edrsr-tool log -5 --format='    %h %ad %s' --date=format:'%d.%m.%Y %H:%M' >&2
    rm -rf .edrsr-tool edrsr_vybirka.py
    echo "  Застарілий режим: у чатах edrsr_vybirka.py береться з плагіна sdi-tools (get.sh без аргументу). Якщо цей режим усе ж потрібен — запитайте користувача, чи дозволяє він нову версію, і запустіть get.sh з новим sha256." >&2
    exit 3
  fi
  cp .edrsr-tool/edrsr.py edrsr_vybirka.py
  rm -rf .edrsr-tool
  echo "edrsr_vybirka.py: $VERSIIA, коміт $KOMIT, sha256 $SHA_FAKT — збігається з дозволеним"
  echo "Перевірка доступу — окремою командою, за потреби: cd ~ && python3 -I $(pwd)/edrsr_vybirka.py check"
elif [ -f edrsr_vybirka.py ]; then
  echo "edrsr_vybirka.py: наявну копію не змінено й не звірено (sha256 $(sha256sum edrsr_vybirka.py | cut -d' ' -f1))"
else
  echo "edrsr_vybirka.py не завантажено: для скриптів ЄДРСР (kartka.py, suddi_poshuk.py, praktyka_poshuk.py) — bash get.sh <дозволений sha256>"
fi

for d in ../postanovi_vp-vs-monitoring ../postanovi_VP-VS-monitoring; do
  if [ -f "$d/indeks/Реєстр_постанов_ВП_ВС.csv" ]; then
    ln -sf "$d/indeks/Реєстр_постанов_ВП_ВС.csv" Реєстр_постанов_ВП_ВС.csv
    echo "Реєстр ВП ВС: посилання на $d/indeks"
    break
  fi
done

# Залежності скриптів sdi-tools і edrsr_vybirka.py (самі скрипти пакетів не встановлюють)
# py7zr — не старіше 1.1.4 (CVE-2026-23879 і неповне виправлення symlink-ланцюжків у 1.1.3); версію перевіряти й тоді, коли пакет уже є
if python3 -c "import duckdb, openpyxl, docx, py7zr, striprtf, pypdf, pandas, ijson, re, sys; sys.exit(tuple(int(x) for x in re.findall(r'\d+', py7zr.__version__)[:3]) < (1, 1, 4))" 2>/dev/null; then
  echo "Залежності: усі вже встановлено (py7zr $(python3 -c 'import py7zr; print(py7zr.__version__)'))"
else
  python3 -m pip install -q --break-system-packages duckdb openpyxl python-docx "py7zr>=1.1.4" striprtf pypdf pandas ijson
  echo "Залежності: встановлено (duckdb, openpyxl, python-docx, py7zr>=1.1.4, striprtf, pypdf, pandas, ijson)"
fi
UKR_SHA=640c9fbda1ac45d1c88741ef01c688c337559c37f563c36e62e7e5f990a60893
if command -v tesseract >/dev/null; then
  TD=$(tesseract --list-langs 2>&1 | sed -n 's/^List of available languages in "\(.*\)".*/\1/p')
  if [ -n "$TD" ] && [ -f "$TD/ukr.traineddata" ] && [ "$(sha256sum "$TD/ukr.traineddata" | cut -d' ' -f1)" = "$UKR_SHA" ]; then
    echo "OCR: українська мова з репозиторію вже встановлена"
  elif [ -n "$TD" ] && [ -f tessdata/ukr.traineddata ] && [ "$(sha256sum tessdata/ukr.traineddata | cut -d' ' -f1)" = "$UKR_SHA" ] \
       && cp tessdata/ukr.traineddata "$TD/ukr.traineddata" 2>/dev/null && tesseract --list-langs 2>/dev/null | grep -qx ukr; then
    echo "OCR: українську мову встановлено з tessdata/ukr.traineddata репозиторію (набір tessdata)"
  elif tesseract --list-langs 2>/dev/null | grep -qx ukr; then
    echo "! OCR: копія з репозиторію не підійшла — лишається наявна українська мова (інша версія)"
  elif (apt-get install -y -qq tesseract-ocr-ukr >/dev/null 2>&1 || (apt-get update -qq >/dev/null 2>&1 && apt-get install -y -qq tesseract-ocr-ukr >/dev/null 2>&1)) \
       && tesseract --list-langs 2>/dev/null | grep -qx ukr; then
    echo "! OCR: копія з репозиторію не підійшла — встановлено tesseract-ocr-ukr через apt (tessdata_fast, менш точний)"
  else
    echo "! OCR: української мови немає (копія з репозиторію не підійшла, apt недоступний) — скани читати візуально"
  fi
fi
echo "Готово."
