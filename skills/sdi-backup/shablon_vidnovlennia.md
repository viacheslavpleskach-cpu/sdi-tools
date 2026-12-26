## 1. Де лежать копії

| Шар | Що | Де | Як часто |
|---|---|---|---|
| Знімок конфігурації | інструкція й документи проєкту, пам'ять, скіли користувача, плагін discovery, заплановані завдання з промтами, маніфест GitHub, згадки Диска | приватний репозиторій `viacheslavpleskach-cpu/sdi-backup` (гілка main; історія git — усі попередні знімки) і zip `SDI_znimok_РРРР-ММ-ДД.zip` у теці Диска «СДІ — резервні копії» (id 1iZkUgI7B6DRJLFG7eONUireNijOgyCNV; останні 8) | щонеділі |
| Код, історія і дані, які не зібрати знову | дзеркала всіх репозиторіїв з історією + релізи з `relizy` конфігурації (IUROPA) | NAS: `/Volume1/backup/github/<власник>/<репозиторій>.git` (скрипт `nas_dzerkalo.py`, cron SSSlawik) | щодня |
| Місячні знімки історії | `git bundle --all` усіх дзеркал (захист від force-push і видалень, які дзеркало повторює) | NAS: `/Volume1/backup/github/_bundli/РРРР-ММ/` (останні 3) | перший запуск місяця |
| Налаштування й стан NAS | crontab, контейнери, образи, Dockerfile і compose, конфігурації скриптів, файли токенів (лише назви), стан дзеркала й журналів | sdi-backup `nas/` (`nas_zvit.py` у циклі контейнера `sdi-dzerkalo`, без секретів) | щодня |
| Відтворювані індекси | релізи edrsr-indeks, protokoly-indeks, cjeu-cellar, cjeu-indeks (крім dzherela-iuropa), codices-indeks, espl-hudoc, sdi-poshuk | не копіюються: збираються процесами Actions (Run workflow або `workflow_dispatch`, п. 3 інструкції) | — |

Чого в копіях немає й бути не може: **значень секретів** (назв секретів і змінних Actions середовище сесії теж не віддає — перелік і де взяти значення веде власник у `ruchne/sekrety.md`), налаштувань конекторів claude.ai, історії чатів (запасний шлях — claude.ai → Settings → Privacy → Export data), вмісту Google Диска (перелік тек — `infrastruktura/dysk_zghadky.md`), даних самого NAS поза дзеркалом (архів НПА NAS — `/Volume1/npa/`).

## 2. З чого почати після збою

1. Відкрити новий чат у проєкті «СДІ» (або створити проєкт заново — розд. 3.1) і написати: «Віднови СДІ з резервної копії. Скіл sdi-backup». Якщо плагіна sdi-tools теж немає — завантажити `README_ВІДНОВЛЕННЯ.md` з Диска і діяти за ним вручну.
2. Склонувати знімок: `add_repo` viacheslavpleskach-cpu/sdi-backup (читання) → `git clone`. Якщо GitHub недоступний — zip з Диска, якщо й він — дзеркало NAS (`sdi-backup.git` там теж є: `git clone /Volume1/backup/github/viacheslavpleskach-cpu/sdi-backup.git`).
3. **Що саме втрачено** — Claude збирає живий стан у проміжну теку (як для знімка, SKILL.md, крок 2) і запускає
   `python3 -I sdi_backup.py perevirka --znimok <знімок> --staging <тека> --dokumenty /mnt/project --github <маніфест> --md perevirka.md`.
   Розділ «Втрати» — що відновлювати; «Зміни після знімка» — що новіше за копію (не перезаписувати!).
4. Відновлювати лише втрачене, у порядку розд. 3: проєкт → скіли → репозиторії → секрети → завдання → NAS.

## 3. Відновлення по частинах

### 3.1. Проєкт claude.ai «СДІ»
- Інструкція: `proekt/instruktsiia.md` → Project settings → Instructions (вставити повністю).
- Налаштування користувача (Settings → Instructions for Claude): `proekt/korystuvach.md`.
- Документи: `proekt/dokumenty/claude/*.md` → Projects `project_write` за тим самим шляхом (`claude/<назва>.md`), або додати файли вручну. Перелік — `proekt/proekt.json`.

### 3.2. Пам'ять
`pamiat/` — ті самі шляхи, що в пам'яті Claude (`projects/<uuid>/…` — пам'ять проєкту, решта — загальна). Попросити Claude: «відновлюй пам'ять із pamiat/ знімка» — він записує кожен файл `memory_write` (if_version: new) і пропускає наявні. Якщо uuid проєкту новий — шляхи `projects/<старий uuid>/` переносяться в новий.

### 3.3. Скіли й плагіни
- Скіли користувача (лише в claude.ai): `python3 -I sdi_backup.py skil <назва> --znimok <знімок> --out <назва>.zip` → Customize → Skills → Upload a skill. Перелік — `skily/korystuvacha/`.
- Плагіни: `skily/plahiny.json`. sdi-tools і edrsr-court-decisions — Customize → Plugins → додати джерело (репозиторій GitHub) → Check for updates; discovery — файли в `skily/plahiny/discovery/` (завантажити як плагін); youtube-transcriber — каталог Anthropic.

### 3.4. Репозиторії GitHub
- Маніфест кожного: `github/<власник>__<репозиторій>/manifest.json` — видимість, гілки й теги з HEAD, процеси Actions і їхній стан, rulesets, безпека, релізи з активами (розмір, digest); назви секретів, змінні й Pages — якщо середовище їх віддало (інакше `nedostupno_v_sesii`, див. `ruchne/sekrety.md`). Копії процесів — `…/workflows/`.
- Репозиторій зник чи зіпсований: створити порожній з тією самою назвою й видимістю, далі
  `git clone <bundle або дзеркало NAS> r && cd r && git remote set-url origin https://github.com/<власник>/<репозиторій> && git push origin --all && git push origin --tags`.
  Звідки брати: дзеркало NAS (найсвіжіше) або, якщо в дзеркалі вже повторено руйнівну зміну, bundle місячної давнини з `_bundli/` (`git bundle verify` перед використанням). Примусовий push у наявний репозиторій — лише за окремим рішенням власника.
- Після відновлення: увімкнути процеси, що мали `state: active` (Actions → Enable), Pages (`pages` у маніфесті), rulesets (за назвами), secret scanning (`bezpeka`), секрети (розд. 3.5), змінні (`zminni`, якщо зібрано).
- Індекси в релізах не відновлювати з копій — запустити процеси збірки (таблиця п. 3 інструкції проєкту). Виняток — `dzherela-iuropa` (cjeu-indeks): активи з NAS `_relizy/`.
- Плагін sdi-tools / edrsr-tool після відновлення — Customize → Plugins → Check for updates.

### 3.5. Секрети
Назви — `sekrety_nazvy` у маніфестах; де взяти значення і як перевипустити — `ruchne/sekrety.md` (веде власник; скрипт файл не змінює). Токени з обмеженим строком — нагадування в запланованих завданнях.

### 3.6. Заплановані завдання
- Повні дані — `zavdannia/zavdannia.json`; людська версія — `zavdannia/prompty/*.md` (розклад, модель, конектори, прив'язка до комп'ютера, промт).
- `python3 -I sdi_backup.py zavdannia <id або назва> --znimok <знімок>` друкує параметри `create_trigger`. Вимкнене чи прострочене завдання — «АРХІВНЕ», параметри лише з `--arkhivne`: спершу перевірити, чи його не замінено іншим. Якщо завдання було прив'язане до комп'ютера без тек або приходило в певний чат, скрипт називає це окремо.
- Завдання успадковує репозиторії, підключені в чаті, де його створено: спершу `add_repo` усіх репозиторіїв, у які воно пише чи які читає через `gh api` (публічні — з правом запису), потім створити. Завдання з прив'язкою до комп'ютера (Chrome) — створювати, коли комп'ютер у мережі.
- Ідентифікатори нових завдань відрізнятимуться — оновити «Реєстр_запланованих_завдань.md» і промти, що посилаються на id.

### 3.7. NAS
`ruchne/nas.md` — порядок налаштування, токени, cron. Що саме стояло на NAS востаннє — `nas/konfihuratsiia/` (crontab, `docker.json` — контейнери з теками й командами, Dockerfile і compose, конфігурації скриптів, `tokeny.json` — які файли токенів були, без вмісту) і `nas/stan.json` (дата останнього звіту — коли NAS востаннє працював). Копії скриптів NAS — у npa-vkhid (`nas/`) і sdi-tools (`skills/sdi-backup/scripts/nas_dzerkalo.py`, `nas_zvit.py`). Значення токенів — створити наново (`ruchne/sekrety.md`).

## 4. Перевірка копії (без відновлення)
- `sha256sum -c SHA256SUMS.txt` у корені знімка — цілісність файлів.
- NAS: `cd _bundli/РРРР-ММ && sha256sum -c SHA256SUMS`; `git bundle verify <файл>.bundle`.
- NAS: `_stan.json` — дата, HEAD і `fsck` кожного дзеркала; ззовні — `nas/stan.json` у цьому репозиторії (дата звіту й `problemy`).
- Пробне відновлення раз на квартал: один скіл (`skil`) і один репозиторій з bundle в тимчасову теку; достатньо звіту в чаті.
