#!/bin/sh
# Цикл дзеркала репозиторіїв і звіту NAS у контейнері sdi-dzerkalo (--restart unless-stopped).
# Автор: В'ячеслав Плескач. Версія 1.0 (15.12.2026).
# Навіщо контейнер, а не cron: TOS при перезавантаженні заново створює /var/spool/cron, і cron користувача зникає
# (14.12.2026). Раз на день, не раніше години GODYNA (типово 3): nas_dzerkalo.py, потім nas_zvit.py (звіт іде й тоді,
# коли дзеркало впало). Якщо NAS був вимкнений — запуск після увімкнення того самого дня. Позначки — stan_dzerkalo/<дата>
# (код виходу дзеркала), старші за 30 днів прибираються.
K=${K:-/Volume1/npa/github_zapusk}
STAN=$K/stan_dzerkalo
GODYNA=${GODYNA:-3}
mkdir -p "$STAN"
echo "$(date '+%Y-%m-%d %H:%M:%S') цикл дзеркала запущено (година старту — $GODYNA)"
while true; do
  D=$(date +%Y-%m-%d)
  H=$(date +%H)
  H=${H#0}
  if [ ! -f "$STAN/$D" ] && [ "${H:-0}" -ge "$GODYNA" ]; then
    echo "$(date '+%Y-%m-%d %H:%M:%S') дзеркало…"
    python3 "$K/nas_dzerkalo.py" --konfih "$K/nas_dzerkalo.json" >/dev/null 2>&1
    KOD=$?
    python3 "$K/nas_zvit.py" --konfih "$K/nas_zvit.json"
    echo "$KOD" > "$STAN/$D"
    echo "$(date '+%Y-%m-%d %H:%M:%S') готово: дзеркало — код $KOD"
    find "$STAN" -type f -mtime +30 -delete 2>/dev/null
  fi
  sleep 600
done
