#!/usr/bin/env python3
"""Покажчик протоколів автоматизованого розподілу судових справ (сайт ДСА, oddata/757) для protokoly_poshuk.py.

Автор: В'ячеслав Плескач. Версія 1.8 (26.12.2026; реєстр пропозицій, № 498): команда zvirka — чи всі протоколи дня з архіву ДСА є в
опублікованому покажчику (усі роки). Версія 1.7 (22.12.2026; аудит ЄДРСР, № 79): протокол визначається судом, doc_dbid і doc_id. Кілька
судів мають спільний doc_dbid, і номери документів у них збігаються; до 1.7 протокол одного суду відкидався як «повтор»
протоколу іншого (вибірка з 6 днів публікації 2026 р.: 38 із 149 210 протоколів, 7 судів). kliuchi_РРРР має court_code; з
ключами років, зібраних до 1.7 (суду немає), повтором не вважається документ, створений пізніше за день тієї публікації;
лічба — inshyi_dokument_toho_samoho_nomera. Щоб відновити відкинуте, роки перезібрати. Версія 1.6 (21.12.2026; аудит ЄДРСР, рецензія раунду 3, № 47): kliuchi_РРРР містить
vmist_sha — SHA-256 вмісту протоколу (непорожні поля розбору «назва=значення» за абеткою, без day_file і dzherelo; нове
порожнє поле суми не змінює). Протокол, що вже є в покажчику попереднього року (--ranishi): той самий вміст — відкидається,
як і раніше (лічба identychnykh_vidkynuto); інший вміст — міжрічний конфлікт: рядок у konflikty_mizhrichni_РРРР.parquet
і лишається ПІЗНІША версія (правило № 23; зазвичай — версія цього року; читач protokoly_poshuk.py 2.4.0 не дає дубля);
попередній рік без суми (зібраний до 1.6) — повтор відкидається без звірки, в описі року mizhrichni.status
«міжрічні конфлікти не перевірено» з переліком таких років (до перебудови тих років; рішення власника 21.12.2026).
Збірка за міжрічних повторів не зупиняється. Версія 1.5 (20.12.2026; незалежний аудит ЄДРСР № 10 і 23): k — ключ справи версії 2
(kliuch_spravy.py; kliuch_versiia: 2 в описі року); у rik конфлікти версій рахуються ДО зведення (той самий протокол
doc_dbid + doc_id у кілька днів публікації, з різним вмістом — konflikty_versii в описі року) і лишається ПІЗНІША версія
(найпізніший день; того самого дня — сайт ДСА); раніше — найраніша, повтори видалялися без обліку, а рядок з порожнім
полем dzherelo губився; storony_РРРР — з doc_create_date (одна формула date_any у protokoly_poshuk.py 2.3.0).
Роки, зібрані до 1.5, — «конфлікти не перевірено» до повної перебудови з історією версій (окреме рішення власника).
Версія 1.4 (19.12.2026): тимчасова недоступність джерела (HTTP 5xx чи 429, обрив чи тайм-аут
з'єднання на всіх архівах дня) у днях публікації, свіжіших за --terpity-dniv (типово 5), не валить dni: попередження
GitHub (::warning) і код 0; день не позначається обробленим, тож наступний запуск пробує його знову. Старіші дні з таким
збоєм і всі інші помилки — як раніше, код 3. Раніше кожен збій сховища ДСА (19.12.2026 — 502 на всіх файлах) давав
«червоний» запуск і лист, хоча наступний запуск і так дотягував дні. Версія 1.3 (13.12.2026): відомі прогалини ДСА (дні публікації, архіви яких є в паспорті, але
сервер віддає 404; перелік — VIDOMI_PROGALYNY) не валять dni (лише попередження, код 0) і не роблять півріччя «новим» у plan;
їх і далі пробують щоразу, коли півріччя обробляється через інші нові дні, — щойно ДСА виправить архів, день буде оброблено.
Раніше кожен запуск збірки був «червоним» і заново перезбирав і перепубліковував 2026 рік без нових даних. Версія 1.2 (13.12.2026): rik — база на диску й відбір повторів за вузькими колонками (перша збірка
зупинилася на 2023 році: рік цілком у пам'яті перевищив ресурси сервера GitHub). Версія 1.1 (13.12.2026): dni --pivrik 1|2 і plan --pivrichchia — обробка за півріччями (перша збірка
цілими роками тривала 4,1–4,2 год на рік і впиралася в межу часу GitHub). Версія 1.0 (13.12.2026).

Джерело — набір ДСА «Протоколи (та звіти) автоматизованого розподілу…» (з 28.04.2021; архів на день публікації);
дні, яких на ДСА немає (напр. 18.07.2025), — з data.gov.ua. Розбір протоколу — той самий, що в protokoly_portal.py
(колонки F, зокрема звіт про розподіл zvit_* і учасники справи uchasnyky). Покажчик містить учасників справ, тому
публікується лише в ПРИВАТНОМУ репозиторії (viacheslavpleskach-cpu/protokoly-indeks).

Команди:
  dni   --rik РРРР --out ТЕКА [--obrobleno файл.json] [--procesiv N] [--dni РРРРММДД,…] [--terpity-dniv N]
        обробити дні публікації року (лише ті, чиїх архівів ще немає в obrobleno) → ТЕКА/den_РРРРММДД.parquet;
        obrobleno.json: {день: [адреси архівів]} — зміна адреси (ДСА переопублікував архів) = день обробляється знову.
        Код 3 — є помилки; тимчасова недоступність джерела в днях не старших за --terpity-dniv (0 — завжди помилка) —
        лише попередження й код 0 (1.4).
  rik   --rik РРРР --dni ТЕКА --out ТЕКА2 [--ranishi kliuchi_РРРР.parquet,…]
        зібрати рік: повтори одного протоколу (суд + doc_dbid + doc_id; суд — з 1.7) — з 1.5 пізніша версія (конфлікти — konflikty_versii); протоколи, що вже є
        в покажчиках попередніх років (--ranishi): той самий вміст (vmist_sha) — відкидаються; інший — konflikty_mizhrichni_РРРР
        і лишається пізніша версія; рік без суми — відкидаються з позначкою «міжрічні конфлікти не перевірено» (1.6).
        Результат: sud_РРРР_NN (усі колонки, 64 групи за
        кодом суду, код % 64), sprava_РРРР_NN (тонкий покажчик «ключ справи → суд, протокол», 16 шардів, md5 % 16),
        storony_РРРР (учасники — для пошуку за учасником), kliuchi_РРРР (суд — 1.7, doc_dbid, doc_id, день, vmist_sha — 1.6),
        konflikty_mizhrichni_РРРР (1.6),
        chastyna_РРРР.json (кількість, дні, sha256 файлів).
  perevir --rik РРРР --dir ТЕКА2   — перевірка: шарди, кількість, ключі без повторів, sha256.
  plan  --stan ТЕКА                — JSON-перелік років, у яких є нові чи переопубліковані дні (порівняння паспорта
        набору з ТЕКА/obrobleno_РРРР.json); для щоденного запуску.
  publikuj --rik РРРР --dir ТЕКА2 --repo ВЛАСНИК/РЕПО --meta meta.json
        реліз ix-РРРР-<час> з файлами року (gh, токен GH_TOKEN), перевірка кількості файлів, запис у meta.json;
        старі релізи ix-РРРР — видаляються, крім двох найновіших (уже після запису meta.json).
  zvirka --meta meta.json --stan ТЕКА (--dni РРРРММДД,… | --stan-do ТЕКА0 [--maks N]) [--repo ВЛАСНИК/РЕПО] [--kesh ТЕКА]
        1.8: заново завантажити архів дня й перевірити, що кожен ключ «суд + doc_dbid + doc_id» є в kliuchi_РРРР хоч одного
        року з meta.json (протокол, тотожний опублікованому раніше, у пізнішому році не повторюється, тож звірка лише з роком
        публікації дала б хибну нестачу). --stan-do — стан до збірки: звіряються дні, оброблені цією збіркою (не більше --maks
        найновіших, типово 5). Файли kliuchi_РРРР — з --kesh, якщо sha256 збігається з meta.json, інакше з релізу (gh api).
        Звіряє наявність ключів, а не вміст протоколів; нічого не змінює. Код 0 — нестачі не знайдено (день, який не вдалося
        завантажити або архів якого замінено після збірки, — попередження «не звірено»); 3 — бракує протоколів або названий
        день не оброблено.

Учасники справ: покажчик публікується лише в приватному репозиторії; читання з чатів — після add_repo (читання).

Ключ справи k — як у edrsr.py 3.11+: без усіх пробільних символів і регістру, без кінцевого літерного суфікса.
"""
import argparse, csv, glob, hashlib, json, os, re, subprocess, sys, time, zipfile
import datetime as dt
from concurrent.futures import ProcessPoolExecutor

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)
import protokoly_portal as P  # noqa: E402

SHARDIV = 16      # тонкий покажчик за справою
GRUP = 64         # повні рядки за кодом суду
# 1.3: дні публікації, архіви яких є в паспорті ДСА (json=757), але сервер віддає 404 (на data.gov.ua їх немає).
# Новий такий день додавати сюди лише після перевірки, що 404 стабільний (кілька запусків), і разом із Довідником
# відкритих даних судів (розд. 2, «Прогалини») та reference/chastyna2.md скіла «edrsr-court-decisions».
VIDOMI_PROGALYNY = {
    '20260827': '404 на сайті ДСА (перевірено 13.12.2026)',
    '20261105': '404 на сайті ДСА (перевірено 13.12.2026)',
}
# 1.4: тимчасова недоступність джерела — коди curl мережі й тайм-ауту; для коду 22 — HTTP 429 і 5xx
CURL_TYMCHASOVI = {5, 6, 7, 16, 18, 28, 35, 52, 55, 56, 92}
TERPITY_DNIV = 5
import kliuch_spravy as ks  # noqa: E402  (1.5: ключ справи версії 2 — аудит ЄДРСР № 10)
PROBILY_SQL = ks.PROBILY_SQL
KEY_SQL = ks.sql('case_number')   # 1.5: тире нормалізуються; рік, зібраний цією версією, — kliuch_versiia 2 в описі
# 1.5 (№ 23): вміст протоколу для порівняння версій — усі поля розбору, крім дня публікації і джерела
KOLONKY_VMISTU = [c for c in P.F if c not in ('day_file', 'dzherelo')]
MR_NE_PEREVIRENO = 'міжрічні конфлікти не перевірено'
# 1.7 (№ 79): протокол — це суд + doc_dbid + doc_id. Кілька судів мають спільну базу (doc_dbid), і номери документів у них
# збігаються: за ключем без суду протокол одного суду відкидався як «повтор» протоколу іншого.
KLIUCH_PROTOKOLU = 'суд + doc_dbid + doc_id'
PERSHYI_RIK = 2021                                  # набір ДСА — з 28.04.2021


def vmist_sha_sql(kolonky, alias='p'):
    """1.6 (№ 47): SQL суми вмісту протоколу — SHA-256 непорожніх полів «назва=значення» за абеткою (concat_ws пропускає
    NULL), тож поле, додане до розбору пізніше й порожнє в протоколі, суми не змінює."""
    chastyny = [f"CASE WHEN coalesce(CAST({alias}.{c} AS VARCHAR), '') <> '' THEN '{c}=' || CAST({alias}.{c} AS VARCHAR) END"
                for c in sorted(kolonky)]
    return f"sha256(concat_ws('|', {', '.join(chastyny)}))"


def mizhrichni(con, ranishi):
    """1.6 (№ 47): звірка таблиці r (уже з vmist_sha) з покажчиками попередніх років (kliuchi_РРРР).
    Той самий вміст — видалити з r; рік без суми — видалити без звірки (позначка «не перевірено»); інший вміст — таблиця
    konflikty, лишається пізніша версія (за днем публікації). → (опис для chastyna, скільки видалено)."""
    z_sumoiu, bez_sumy, chastyny = [], [], []
    for f in [f for f in (ranishi or '').split(',') if f]:
        m = re.search(r'(\d{4})', os.path.basename(f))
        rik = m.group(1) if m else os.path.basename(f)
        q = "'" + f.replace("'", "''") + "'"
        kol = {r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet({q})").fetchall()}
        z = 'vmist_sha' in kol
        sud = "coalesce(court_code, '')" if 'court_code' in kol else 'NULL::VARCHAR'      # до 1.7 суду в kliuchi_РРРР немає
        (z_sumoiu if z else bez_sumy).append(rik)
        chastyny.append(f"SELECT {sud} AS rc, doc_dbid, doc_id, day_file AS rd, {'vmist_sha' if z else 'NULL::VARCHAR'} AS rs, "
                        f"'{rik}' AS rr FROM read_parquet({q})")
    con.execute('CREATE TABLE ran AS SELECT * FROM (' + ' UNION ALL '.join(chastyny) + ') '
                'QUALIFY row_number() OVER (PARTITION BY rc, doc_dbid, doc_id ORDER BY rd DESC, rr DESC) = 1')
    # суд у ключах попереднього року невідомий (збірка до 1.7) — документ, створений пізніше за день тієї публікації, не може
    # бути її повтором: лишається; решта, як і раніше, — повтор
    toi = ("CASE WHEN ran.rc IS NOT NULL THEN ran.rc = coalesce(r.court_code, '') ELSE "
           "coalesce(replace(substr(CAST(r.doc_create_date AS VARCHAR), 1, 10), '-', ''), '') <= ran.rd END")
    para = 'FROM r JOIN ran ON r.doc_dbid = ran.doc_dbid AND r.doc_id = ran.doc_id'
    inshyi = con.execute(f'SELECT count(*) {para} AND NOT ({toi})').fetchone()[0]
    spoluka = f'{para} AND {toi}'
    rizne = 'ran.rs IS NOT NULL AND ran.rs <> r.vmist_sha'
    con.execute(f"""CREATE TABLE konflikty AS SELECT r.doc_dbid, r.doc_id, r.court_code, r.case_number, r.k,
                        ran.rr AS rik_ranishe, ran.rd AS day_file_ranishe, ran.rs AS vmist_sha_ranishe, r.day_file, r.vmist_sha,
                        CASE WHEN ran.rd > r.day_file THEN 'попередній рік' ELSE 'ця збірка' END AS zalysheno
                    {spoluka} WHERE {rizne}""")
    ident, bez, konf, konf_star = con.execute(f"""SELECT
                count(*) FILTER (WHERE ran.rs IS NOT NULL AND ran.rs = r.vmist_sha), count(*) FILTER (WHERE ran.rs IS NULL),
                count(*) FILTER (WHERE {rizne}), count(*) FILTER (WHERE {rizne} AND ran.rd > r.day_file) {spoluka}""").fetchone()
    # видалити: збіг вмісту; рік без суми; конфлікт, у якому пізніша версія — у попередньому році (аномалія публікації)
    con.execute(f"""DELETE FROM r WHERE rowid IN (SELECT r.rowid {spoluka}
                    WHERE ran.rs IS NULL OR ran.rs = r.vmist_sha OR ran.rd > r.day_file)""")
    con.execute('DROP TABLE ran')
    if bez:
        status = (f'{MR_NE_PEREVIRENO} з роками {", ".join(bez_sumy)} (покажчики без vmist_sha, зібрані до '
                  f'protokoly_indeks.py 1.6): {bez} повторів відкинуто без звірки вмісту')
    else:
        status = 'перевірено' + (f' (повторів з роками без суми {", ".join(bez_sumy)} немає)' if bez_sumy else '')
    return {'status': status, 'roky_z_sumoiu': z_sumoiu, 'roky_bez_sumy': bez_sumy, 'identychnykh_vidkynuto': ident,
            'bez_sumy_vidkynuto': bez, 'konfliktiv': konf, 'konfliktiv_zalysheno_ranishyi_rik': konf_star,
            'inshyi_dokument_toho_samoho_nomera': inshyi, 'zalysheno': 'пізніша версія'}, ident + bez + konf_star


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def need(mod):
    try:
        return __import__(mod)
    except ImportError:
        sys.exit(f'Немає пакета «{mod}»: python3 -m pip install -q --break-system-packages {mod}')


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def tymchasova(kod, stderr):
    """1.4: чи збій curl — тимчасова недоступність джерела (обрив, тайм-аут, HTTP 429 чи 5xx), а не відсутній файл."""
    if kod in CURL_TYMCHASOVI:
        return True
    if kod == 22:
        m = re.search(r'error:\s*(\d{3})', stderr or '')
        return bool(m) and (m.group(1) == '429' or m.group(1).startswith('5'))
    return False


def vik_dniv(day, sohodni=None):
    """Скільки днів минуло від дня публікації РРРРММДД (1.4)."""
    d = dt.date(int(day[:4]), int(day[4:6]), int(day[6:8]))
    return ((sohodni or dt.date.today()) - d).days


def obrobyty_den(args):
    """Один день публікації: усі його архіви → den_РРРРММДД.parquet.
    → (день, протоколів, помилка, тимчасова: усі помилки — недоступність джерела)."""
    day, files, out = args
    duckdb = need('duckdb')
    rows, errs, tymch = [], [], True
    for url, name, src in files:
        z = os.path.join(out, f'_{day}_{name}')
        for att in range(4):
            rc = subprocess.run(['curl', '-sS', '-L', '-f', '-m', '1200', '-o', z, url], capture_output=True, text=True)
            if rc.returncode == 0:
                break
            time.sleep(10 * (att + 1))
        else:
            errs.append(f'{name}: {rc.stderr[:120]}')
            tymch = tymch and tymchasova(rc.returncode, rc.stderr)
            continue
        try:
            with zipfile.ZipFile(z) as zf:
                for nm in zf.namelist():
                    if nm.endswith('.json'):
                        for x in json.loads(zf.read(nm)).get('items', []):
                            rows.append(P.row(x, day, src))
        except Exception as e:
            errs.append(f'{name}: {repr(e)[:120]}')
            tymch = False
        finally:
            if os.path.exists(z):
                os.remove(z)
    if errs:
        return day, None, '; '.join(errs)[:400], tymch
    con = duckdb.connect()
    con.execute('CREATE TABLE t (' + ', '.join(f'"{c}" VARCHAR' for c in P.F) + ')')
    if rows:
        con.executemany('INSERT INTO t VALUES (' + ','.join('?' * len(P.F)) + ')',
                        [[None if v is None else str(v) for v in r] for r in rows])
    tmp = os.path.join(out, f'den_{day}.parquet.part')
    con.execute(f"COPY t TO '{tmp}' (FORMAT parquet, COMPRESSION zstd)")
    os.replace(tmp, os.path.join(out, f'den_{day}.parquet'))
    return day, len(rows), '', False


def cmd_dni(a):
    os.makedirs(a.out, exist_ok=True)
    res, note = P.resources('auto')
    if note:
        log(note)
    obr = json.load(open(a.obrobleno, encoding='utf-8')) if a.obrobleno and os.path.exists(a.obrobleno) else {}
    days = sorted(d for d in res if d.startswith(str(a.rik)))
    if a.dni:
        days = [d for d in days if d in set(a.dni.split(','))]
    if a.pivrik:                                   # 1.1: півріччя — щоб один запуск укладався в межу часу GitHub
        days = [d for d in days if (d[4:6] <= '06') == (a.pivrik == 1)]
    todo = [d for d in days if sorted(u for u, _, _ in res[d]) != sorted(obr.get(d, []))]
    log(f'{a.rik}: днів у наборі {len(days)}, до обробки {len(todo)} (процесів {a.procesiv})')
    t, done, fail, progalyny, vidkladeno = time.time(), 0, [], [], []
    with ProcessPoolExecutor(a.procesiv) as ex:
        for day, n, err, tymch in ex.map(obrobyty_den, [(d, res[d], a.out) for d in todo]):
            if n is None:
                if day in VIDOMI_PROGALYNY:        # 1.3: відома прогалина — не помилка запуску
                    progalyny.append(day)
                    log(f'  {day}: відома прогалина ({VIDOMI_PROGALYNY[day]}) — пропущено: {err[:160]}')
                    continue
                if tymch and a.terpity_dniv > 0 and vik_dniv(day) <= a.terpity_dniv:   # 1.4
                    vidkladeno.append(day)
                    log(f'  {day}: джерело тимчасово недоступне — повтор наступним запуском: {err}')
                    continue
                fail.append(day)
                log(f'  {day}: ПОМИЛКА {err}')
                continue
            obr[day] = sorted(u for u, _, _ in res[day])
            done += 1
            if done % 20 == 0 or done == len(todo):
                log(f'  оброблено {done}/{len(todo)} днів за {time.time() - t:.0f} с')
                if a.obrobleno:
                    json.dump(obr, open(a.obrobleno, 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True)
    if a.obrobleno:
        json.dump(obr, open(a.obrobleno, 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True)
    log(f'Готово: {done} днів за {time.time() - t:.0f} с; помилок {len(fail)}' + (f': {", ".join(fail[:10])}' if fail else '')
        + (f'; відкладено (джерело недоступне): {", ".join(vidkladeno)}' if vidkladeno else '')
        + (f'; відомі прогалини пропущено: {", ".join(progalyny)}' if progalyny else ''))
    if vidkladeno:                                 # 1.4: попередження в анотаціях GitHub, а не збій
        print(f'::warning title=Джерело тимчасово недоступне::{a.rik}: дні {", ".join(vidkladeno)} не завантажено '
              f'(HTTP 5xx/429, обрив чи тайм-аут); наступний запуск спробує знову. Помилкою стане день, старший за '
              f'{a.terpity_dniv} дн.', flush=True)
    if fail:
        sys.exit(3)


def cmd_rik(a):
    duckdb = need('duckdb')
    os.makedirs(a.out, exist_ok=True)
    y = str(a.rik)
    fs = sorted(glob.glob(os.path.join(a.dni, f'den_{y}*.parquet')))
    if not fs:
        sys.exit(f'Немає файлів днів {y} у {a.dni}')
    # 1.2: база на диску (а не в пам'яті) — рік має кілька ГБ широких рядків; повтори — за вузькими колонками
    db = os.path.join(a.out, f'_rik_{y}.duckdb')
    for f in (db, db + '.wal'):
        if os.path.exists(f):
            os.remove(f)
    con = duckdb.connect(db)
    con.execute(f"SET memory_limit='{a.memory}'")
    con.execute(f"SET temp_directory='{os.path.join(a.out, '_tmp')}'")
    con.execute('SET preserve_insertion_order=false')
    lst = '[' + ','.join("'" + f.replace("'", "''") + "'" for f in fs) + ']'
    # 1.5 (аудит ЄДРСР № 23): конфлікти версій рахуються ДО зведення — той самий протокол (doc_dbid + doc_id), опублікований
    # у кілька днів, з різним вмістом; у покажчику лишається ПІЗНІША версія (найпізніший день публікації; того самого
    # дня — сайт ДСА перед порталом). До 1.5 лишалася найраніша, а повтори видалялися без обліку.
    kol_dniv = {r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet({lst}, union_by_name=true)").fetchall()}
    vmist = ", ".join(f"coalesce(CAST({c} AS VARCHAR), '')" for c in KOLONKY_VMISTU if c in kol_dniv)
    kv = con.execute(f"""SELECT count(*) FILTER (WHERE n > 1), count(*) FILTER (WHERE h > 1) FROM (
                            SELECT count(*) AS n, count(DISTINCT md5(concat_ws('|', {vmist}))) AS h
                            FROM read_parquet({lst}, union_by_name=true) GROUP BY court_code, doc_dbid, doc_id)""").fetchone()
    con.execute(f"""CREATE TABLE vybir AS SELECT court_code AS vs, doc_dbid, doc_id, day_file AS vd, dzherelo AS vz FROM (
                        SELECT court_code, doc_dbid, doc_id, day_file, dzherelo, row_number() OVER (PARTITION BY court_code, doc_dbid, doc_id
                               ORDER BY day_file DESC, CASE WHEN dzherelo = 'dsa' THEN 0 ELSE 1 END, dzherelo) AS n
                        FROM read_parquet({lst}, union_by_name=true)) WHERE n = 1""")
    # 1.6 (№ 47): сума вмісту — для міжрічної звірки (kliuchi_РРРР)
    con.execute(f"""CREATE TABLE r AS SELECT p.*, {KEY_SQL.replace('case_number', 'p.case_number')} AS k,
                           {vmist_sha_sql([c for c in KOLONKY_VMISTU if c in kol_dniv])} AS vmist_sha
                    FROM read_parquet({lst}, union_by_name=true) p
                    JOIN vybir v ON p.court_code IS NOT DISTINCT FROM v.vs AND p.doc_dbid = v.doc_dbid AND p.doc_id = v.doc_id
                                AND p.day_file = v.vd AND p.dzherelo IS NOT DISTINCT FROM v.vz""")
    # той самий протокол двічі в одному дні й джерелі (повтор в архіві) — лишити один рядок
    con.execute("""DELETE FROM r WHERE rowid IN (SELECT rowid FROM (SELECT rowid, row_number() OVER
                    (PARTITION BY court_code, doc_dbid, doc_id ORDER BY rowid) AS n FROM r) WHERE n > 1)""")
    con.execute('DROP TABLE vybir')
    vsogo = con.execute('SELECT count(*) FROM r').fetchone()[0]
    if a.ranishi and [f for f in a.ranishi.split(',') if f]:
        # 1.6 (№ 47): міжрічні повтори — за сумою вмісту; збірка не зупиняється
        mr, vidkynuto = mizhrichni(con, a.ranishi)
        vsogo = con.execute('SELECT count(*) FROM r').fetchone()[0]
    else:
        vidkynuto = 0
        con.execute("""CREATE TABLE konflikty AS SELECT doc_dbid, doc_id, court_code, case_number, k,
                           NULL::VARCHAR AS rik_ranishe, NULL::VARCHAR AS day_file_ranishe, NULL::VARCHAR AS vmist_sha_ranishe,
                           day_file, vmist_sha, NULL::VARCHAR AS zalysheno FROM r WHERE false""")
        mr = {'status': 'попередніх років немає (набір — з 28.04.2021)' if int(y) <= PERSHYI_RIK else
                        f'{MR_NE_PEREVIRENO}: покажчики попередніх років не передано (--ranishi)', 'roky_z_sumoiu': [],
              'roky_bez_sumy': [], 'identychnykh_vidkynuto': 0, 'bez_sumy_vidkynuto': 0, 'konfliktiv': 0,
              'konfliktiv_zalysheno_ranishyi_rik': 0, 'inshyi_dokument_toho_samoho_nomera': 0, 'zalysheno': 'пізніша версія'}
    for f in glob.glob(os.path.join(a.out, f'*_{y}_*.parquet')) + glob.glob(os.path.join(a.out, f'*_{y}.parquet')):
        os.remove(f)
    # повні рядки — лише за судом (GRUP груп); за справою — тонкий покажчик «справа → суд, протокол» (SHARDIV шардів)
    for p in range(GRUP):
        con.execute(f"""COPY (SELECT * EXCLUDE (vmist_sha) FROM r WHERE coalesce(TRY_CAST(court_code AS INT), 0) % {GRUP} = {p}
                              ORDER BY court_code, k, day_file)
                        TO '{a.out}/sud_{y}_{p:02d}.parquet' (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 50000)""")
    for p in range(SHARDIV):
        con.execute(f"""COPY (SELECT k, case_number, court_code, doc_dbid, doc_id, day_file FROM r
                              WHERE coalesce(TRY_CAST('0x' || substr(md5(k), 1, 8) AS BIGINT) % {SHARDIV}, 0) = {p} ORDER BY k)
                        TO '{a.out}/sprava_{y}_{p:02d}.parquet' (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 200000)""")
    con.execute(f"""COPY (SELECT doc_dbid, doc_id, day_file, court_code, case_number, k, proc_number, protocol_type,
                                 distribution_start, entry_date, doc_create_date, reporting_judge, uchasnyky
                          FROM r WHERE coalesce(uchasnyky, '') <> '' ORDER BY court_code, k)
                    TO '{a.out}/storony_{y}.parquet' (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 200000)""")
    con.execute(f"COPY (SELECT court_code, doc_dbid, doc_id, day_file, vmist_sha FROM r ORDER BY doc_dbid, doc_id, court_code) TO '{a.out}/kliuchi_{y}.parquet' (FORMAT parquet, COMPRESSION zstd)")
    con.execute(f"COPY (SELECT * FROM konflikty ORDER BY doc_dbid, doc_id) TO '{a.out}/konflikty_mizhrichni_{y}.parquet' (FORMAT parquet, COMPRESSION zstd)")
    d1, d2, zv, uch = con.execute("""SELECT min(day_file), max(day_file), count(*) FILTER (WHERE coalesce(zvit_vypadkove_chyslo,'') <> ''),
                                            count(*) FILTER (WHERE coalesce(uchasnyky,'') <> '') FROM r""").fetchone()
    dni = sorted(os.path.basename(f)[4:12] for f in fs)
    files = {os.path.basename(f): {'sha256': sha256(f), 'bytes': os.path.getsize(f)}
             for f in sorted(glob.glob(os.path.join(a.out, f'*_{y}_*.parquet')) + glob.glob(os.path.join(a.out, f'*_{y}.parquet')))}
    meta = {'rik': int(y), 'protokoliv': vsogo, 'vidkynuto_bulo_v_ranishykh_rokakh': vidkynuto, 'zi_zvitom': zv,
            'z_uchasnykamy': uch, 'den_pershyi': d1, 'den_ostannii': d2, 'dniv': len(dni), 'shardiv': SHARDIV, 'grup': GRUP,
            'kliuch_versiia': ks.KLIUCH_VERSIIA, 'kliuch_protokolu': KLIUCH_PROTOKOLU,
            'konflikty_versii': {'protokoliv_z_kilkoma_publikatsiiamy': kv[0], 'z_riznym_vmistom': kv[1],
                                 'zalysheno': 'пізніша версія'},
            'vmist_sha': 'SHA-256 непорожніх полів розбору «назва=значення» за абеткою, без day_file і dzherelo (1.6)',
            'mizhrichni': mr,
            'zibrano': time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), 'fajly': files}
    json.dump(meta, open(os.path.join(a.out, f'chastyna_{y}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    con.close()
    for f in (db, db + '.wal'):
        if os.path.exists(f):
            os.remove(f)
    import shutil
    shutil.rmtree(os.path.join(a.out, '_tmp'), ignore_errors=True)
    log(f'{y}: {vsogo} протоколів ({d1}–{d2}, {len(dni)} днів), зі звітом {zv}, з учасниками {uch}; '
        f'відкинуто як уже наявні в попередніх роках: {vidkynuto}; міжрічних конфліктів вмісту: {mr["konfliktiv"]}; '
        f'файлів {len(files)}' + (f'\n  УВАГА: {mr["status"]}' if mr['status'].startswith(MR_NE_PEREVIRENO) else ''))


def cmd_perevir(a):
    duckdb = need('duckdb')
    y = str(a.rik)
    meta = json.load(open(os.path.join(a.dir, f'chastyna_{y}.json'), encoding='utf-8'))
    con = duckdb.connect()
    pomylky = []
    for n, f in meta['fajly'].items():
        p = os.path.join(a.dir, n)
        if not os.path.exists(p) or (a.sha and sha256(p) != f['sha256']):
            pomylky.append(f'{n}: немає або sha256 не збігається')
    for vyd in ('sprava', 'sud'):
        n = con.execute(f"SELECT count(*) FROM read_parquet('{a.dir}/{vyd}_{y}_*.parquet')").fetchone()[0]
        if n != meta['protokoliv']:
            pomylky.append(f'{vyd}: {n} рядків замість {meta["protokoliv"]}')
    n, u = con.execute(f"SELECT count(*), count(DISTINCT (coalesce(court_code, ''), doc_dbid, doc_id)) FROM read_parquet('{a.dir}/kliuchi_{y}.parquet')").fetchone()
    if n != u or n != meta['protokoliv']:
        pomylky.append(f'kliuchi: {n} рядків, {u} унікальних, очікується {meta["protokoliv"]}')
    zle = con.execute(f"""SELECT count(*) FROM (SELECT k, filename FROM read_parquet('{a.dir}/sprava_{y}_*.parquet', filename=true))
                          WHERE (TRY_CAST('0x' || substr(md5(k), 1, 8) AS BIGINT) % {SHARDIV}) <> TRY_CAST(regexp_extract(filename, '_(\\d+)\\.parquet$', 1) AS INT)""").fetchone()[0]
    if zle:
        pomylky.append(f'sprava: {zle} записів не у своєму шарді')
    if pomylky:
        sys.exit('Перевірка НЕ пройдена:\n  ' + '\n  '.join(pomylky))
    log(f'{y}: перевірку пройдено ({meta["protokoliv"]} протоколів, {len(meta["fajly"])} файлів)')


def _obr(stan, y):
    p = os.path.join(stan, f'obrobleno_{y}.json')
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}


def cmd_plan(a):
    res, note = P.resources('auto')
    if note:
        log(note)
    roky = set()
    novi = [d for d in res if d not in VIDOMI_PROGALYNY      # 1.3: відома прогалина сама півріччя не запускає
            and sorted(u for u, _, _ in res[d]) != sorted(_obr(a.stan, d[:4]).get(d, []))]
    for d in novi:
        roky.add(int(d[:4]))
    if a.pivrichchia:                              # 1.1: для матриці — «РРРР-1»/«РРРР-2» з новими днями
        print(json.dumps(sorted({f'{d[:4]}-{1 if d[4:6] <= "06" else 2}' for d in novi})))
        return
    print(json.dumps(sorted(roky)))


def gh(*args, check=True):
    r = subprocess.run(['gh', *args], capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f'gh {" ".join(args[:3])}: {r.stderr.strip()[:300]}')
    return r.stdout


def cmd_publikuj(a):
    y = str(a.rik)
    ch = json.load(open(os.path.join(a.dir, f'chastyna_{y}.json'), encoding='utf-8'))
    tag = f'ix-{y}-' + time.strftime('%Y%m%d-%H%M', time.gmtime())
    files = [os.path.join(a.dir, n) for n in ch['fajly']] + [os.path.join(a.dir, f'chastyna_{y}.json')]
    gh('release', 'create', tag, '--repo', a.repo, '--title', f'Покажчик протоколів {y} ({ch["den_pershyi"]}–{ch["den_ostannii"]})',
       '--notes', f'Протоколів: {ch["protokoliv"]}; днів: {ch["dniv"]}; зібрано {ch["zibrano"]}.', '--latest=false')
    for i in range(0, len(files), 20):
        gh('release', 'upload', tag, '--repo', a.repo, '--clobber', *files[i:i + 20])
    n = len(json.loads(gh('release', 'view', tag, '--repo', a.repo, '--json', 'assets'))['assets'])
    if n != len(files):
        raise SystemExit(f'{tag}: завантажено {n} файлів із {len(files)} — meta.json не оновлено')
    meta = json.load(open(a.meta, encoding='utf-8')) if os.path.exists(a.meta) else {'roky': {}}
    meta['roky'][y] = {'tag': tag, **{k: v for k, v in ch.items() if k != 'fajly'},
                       'fajly': {k: v['sha256'] for k, v in ch['fajly'].items()}}
    meta['onovleno'] = time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())
    meta['den_ostannii'] = max(v['den_ostannii'] for v in meta['roky'].values())
    meta['den_pershyi'] = min(v['den_pershyi'] for v in meta['roky'].values())
    json.dump(meta, open(a.meta, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
    log(f'{tag}: опубліковано {n} файлів; meta.json оновлено')


def cmd_prybraty(a):
    """Видалити старі релізи ix-РРРР (крім двох найновіших і тих, що в meta.json)."""
    meta = json.load(open(a.meta, encoding='utf-8'))
    chynni = {v['tag'] for v in meta['roky'].values()}
    tags = [t['tagName'] for t in json.loads(gh('release', 'list', '--repo', a.repo, '--limit', '200', '--json', 'tagName'))]
    for y in meta['roky']:
        stari = sorted((t for t in tags if t.startswith(f'ix-{y}-')), reverse=True)[2:]
        for t in stari:
            if t not in chynni:
                gh('release', 'delete', t, '--repo', a.repo, '--yes', '--cleanup-tag', check=False)
                log(f'видалено {t}')


def kliuchi_arkhiviv(files, teka):
    """1.8: архіви одного дня → (записів, множина ключів «суд, doc_dbid, doc_id», помилка)."""
    os.makedirs(teka, exist_ok=True)
    zapysiv, kliuchi = 0, set()
    for url, name, _ in files:
        z = os.path.join(teka, f'_zv_{name}')
        try:
            for att in range(4):
                rc = subprocess.run(['curl', '-sS', '-L', '-f', '-m', '1200', '-o', z, url], capture_output=True, text=True)
                if rc.returncode == 0:
                    break
                if att < 3:
                    time.sleep(10 * (att + 1))
            else:
                return zapysiv, kliuchi, f'{name}: {rc.stderr.strip()[:120]}'
            with zipfile.ZipFile(z) as zf:
                for nm in zf.namelist():
                    if nm.endswith('.json'):
                        for x in json.loads(zf.read(nm)).get('items', []):
                            zapysiv += 1
                            kliuchi.add(tuple('' if x.get(c) is None else str(x.get(c))
                                              for c in ('EDRSR_CODE_2007', 'DOC_DBID', 'DOC_ID')))
        except Exception as e:                     # пошкоджений архів — день не звірено, а не «0 протоколів»
            return zapysiv, kliuchi, f'{name}: {repr(e)[:120]}'
        finally:
            if os.path.exists(z):
                os.remove(z)
    return zapysiv, kliuchi, ''


def fajly_kliuchiv(meta, repo, kesh):
    """1.8: kliuchi_РРРР усіх років з meta.json, звірені за sha256: з --kesh або з релізу. → {рік: шлях}."""
    os.makedirs(kesh, exist_ok=True)
    out = {}
    for y, r in sorted(meta['roky'].items()):
        n = f'kliuchi_{y}.parquet'
        p, ochik = os.path.join(kesh, n), r['fajly'][n]
        if not (os.path.exists(p) and sha256(p) == ochik):
            if not repo:
                sys.exit(f'{n}: немає в --kesh файла із sha256 з meta.json, а --repo не задано')
            rel = json.loads(gh('api', f'repos/{repo}/releases/tags/{r["tag"]}'))
            ids = [a['id'] for a in rel['assets'] if a['name'] == n]
            if not ids:
                sys.exit(f'{r["tag"]}: у релізі немає {n}')
            with open(p + '.part', 'wb') as f:     # gh api, а не gh release download: у чатах Claude працює лише REST
                rc = subprocess.run(['gh', 'api', '-H', 'Accept: application/octet-stream',
                                     f'repos/{repo}/releases/assets/{ids[0]}'], stdout=f, stderr=subprocess.PIPE)
            if rc.returncode or sha256(p + '.part') != ochik:
                sys.exit(f'{r["tag"]}/{n}: не завантажено або sha256 не збігається з meta.json')
            os.replace(p + '.part', p)
        out[y] = p
    return out


def zvirka_kliuchiv(con, day, kliuchi, fajly, teka):
    """1.8: чи кожен ключ дня є в покажчику хоч одного року. → словник з кількостями й прикладами нестачі."""
    os.makedirs(teka, exist_ok=True)
    shliakh = os.path.join(teka, f'_zv_{day}.csv')
    with open(shliakh, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(('s', 'b', 'i'))
        w.writerows(sorted(kliuchi))
    lapky = lambda p: "'" + p.replace("'", "''") + "'"
    try:
        con.execute(f"""CREATE OR REPLACE TEMP TABLE zv_d AS SELECT coalesce(s, '') AS s, coalesce(b, '') AS b, coalesce(i, '') AS i
                        FROM read_csv({lapky(shliakh)}, header=true, all_varchar=true, delim=',', quote='"')""")
    finally:
        os.remove(shliakh)
    usi = ' UNION ALL '.join(
        f"""SELECT '{y}' AS rik, coalesce(CAST(court_code AS VARCHAR), '') AS s, coalesce(CAST(doc_dbid AS VARCHAR), '') AS b,
                   coalesce(CAST(doc_id AS VARCHAR), '') AS i, CAST(day_file AS VARCHAR) AS df
            FROM read_parquet({lapky(p)})""" for y, p in sorted(fajly.items()))
    con.execute(f"""CREATE OR REPLACE TEMP TABLE zv_z AS
                    SELECT d.s, d.b, d.i, count(x.rik) AS n, coalesce(bool_or(x.df = '{day}'), false) AS tsei,
                           coalesce(bool_or(x.rik = '{day[:4]}'), false) AS tsei_rik
                    FROM zv_d d LEFT JOIN ({usi}) x ON x.s = d.s AND x.b = d.b AND x.i = d.i GROUP BY 1, 2, 3""")
    u, ye, tsei, inshi = con.execute("""SELECT count(*), count(*) FILTER (WHERE n > 0), count(*) FILTER (WHERE tsei),
                                               count(*) FILTER (WHERE n > 0 AND NOT tsei_rik) FROM zv_z""").fetchone()
    return {'unikalnykh': u, 'ye': ye, 'brakuie': u - ye, 'pid_tsym_dnem': tsei, 'lyshe_v_inshykh_rokakh': inshi,
            'sudy': con.execute('SELECT s, count(*) FROM zv_z WHERE n = 0 GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 5').fetchall(),
            'pryklady': con.execute('SELECT s, b, i FROM zv_z WHERE n = 0 ORDER BY 1, 2, 3 LIMIT 5').fetchall()}


def cmd_zvirka(a):
    duckdb = need('duckdb')
    if a.maks < 1:
        sys.exit('--maks: потрібне число від 1')
    meta = json.load(open(a.meta, encoding='utf-8'))
    if a.dni:
        dni = sorted({d.strip() for d in a.dni.split(',') if d.strip()})
        zle = [d for d in dni if not re.fullmatch(r'\d{8}', d)]
        if zle or not dni:
            sys.exit(f'--dni: потрібні дні РРРРММДД через кому ({", ".join(zle) or "порожньо"})')
    else:                                          # дні, оброблені цією збіркою: адреси архівів відрізняються від стану до неї
        dni = sorted(d for y in meta['roky'] for d, u in _obr(a.stan, y).items()
                     if sorted(u) != sorted(_obr(a.stan_do, y).get(d, [])))
        if not dni:
            log('Звірка: нових днів у цій збірці немає')
            return
        if len(dni) > a.maks:
            log(f'Звірка: нових днів {len(dni)}, звіряються {a.maks} найновіших')
            dni = dni[-a.maks:]
    res, note = P.resources('auto')
    if note:
        log(note)
    fajly, con = fajly_kliuchiv(meta, a.repo, a.kesh), duckdb.connect()
    bida, ne_zvireno = [], []
    for day in dni:
        obr = _obr(a.stan, day[:4]).get(day)
        if day not in res:
            ne_zvireno.append(f'{day} (немає в паспорті набору)')
            continue
        if obr and sorted(obr) != sorted(u for u, _, _ in res[day]):
            ne_zvireno.append(f'{day} (архів замінено після збірки — його візьме наступна)')
            continue
        if not obr:
            bida.append(f'{day}: день не оброблено (немає в stan/obrobleno_{day[:4]}.json)')
        zapysiv, kliuchi, err = kliuchi_arkhiviv(res[day], a.kesh)
        if err:
            ne_zvireno.append(f'{day} ({err})')
            continue
        z = zvirka_kliuchiv(con, day, kliuchi, fajly, a.kesh)
        log(f'{day}: записів у файлі {zapysiv}, унікальних ключів {z["unikalnykh"]}, є в покажчику {z["ye"]}, бракує {z["brakuie"]} '
            f'(під цим днем {z["pid_tsym_dnem"]}, лише в інших роках {z["lyshe_v_inshykh_rokakh"]})')
        if z['brakuie']:
            bida.append(f'{day}: бракує {z["brakuie"]} з {z["unikalnykh"]}; суди: '
                        + ', '.join(f'{s or "без коду"} — {n}' for s, n in z['sudy'])
                        + '; приклади (суд/doc_dbid/doc_id): ' + ', '.join('/'.join(p) for p in z['pryklady']))
    if ne_zvireno:
        print(f'::warning title=Дні протоколів не звірено::{"; ".join(ne_zvireno)}', flush=True)
    if bida:
        print(f'::error title=У покажчику бракує протоколів::{" | ".join(bida)}', flush=True)
        sys.exit(3)
    log(f'Звірка: нестачі не знайдено; днів звірено {len(dni) - len(ne_zvireno)} з {len(dni)}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    d = sp.add_parser('dni'); d.add_argument('--rik', type=int, required=True); d.add_argument('--out', required=True)
    d.add_argument('--obrobleno'); d.add_argument('--procesiv', type=int, default=max(1, (os.cpu_count() or 2)))
    d.add_argument('--dni', help='лише ці дні, РРРРММДД через кому')
    d.add_argument('--pivrik', type=int, choices=[1, 2], help='лише січень–червень (1) або липень–грудень (2)')
    d.add_argument('--terpity-dniv', type=int, default=TERPITY_DNIV,
                   help='тимчасова недоступність джерела в днях, не старших за N, — попередження, а не помилка (1.4; 0 — завжди помилка)')
    r = sp.add_parser('rik'); r.add_argument('--rik', type=int, required=True); r.add_argument('--dni', required=True)
    r.add_argument('--out', required=True); r.add_argument('--ranishi', help='kliuchi_РРРР.parquet попередніх років через кому')
    r.add_argument('--memory', default='4GB')
    v = sp.add_parser('perevir'); v.add_argument('--rik', type=int, required=True); v.add_argument('--dir', required=True)
    v.add_argument('--sha', action='store_true')
    pl = sp.add_parser('plan'); pl.add_argument('--stan', required=True)
    pl.add_argument('--pivrichchia', action='store_true', help='вивести півріччя «РРРР-1»/«РРРР-2», а не роки')
    pb = sp.add_parser('publikuj'); pb.add_argument('--rik', type=int, required=True); pb.add_argument('--dir', required=True)
    pb.add_argument('--repo', required=True); pb.add_argument('--meta', required=True)
    pr = sp.add_parser('prybraty'); pr.add_argument('--repo', required=True); pr.add_argument('--meta', required=True)
    z = sp.add_parser('zvirka'); z.add_argument('--meta', required=True); z.add_argument('--stan', required=True)
    g = z.add_mutually_exclusive_group(required=True)
    g.add_argument('--dni', help='дні публікації РРРРММДД через кому')
    g.add_argument('--stan-do', help='тека стану до збірки: звірити дні, оброблені збіркою')
    z.add_argument('--maks', type=int, default=5, help='не більше N найновіших днів для --stan-do (типово 5)')
    z.add_argument('--repo', help='ВЛАСНИК/РЕПО з релізами покажчика'); z.add_argument('--kesh', default='zvirka_kesh')
    a = ap.parse_args()
    {'dni': cmd_dni, 'rik': cmd_rik, 'perevir': cmd_perevir, 'plan': cmd_plan, 'publikuj': cmd_publikuj,
     'prybraty': cmd_prybraty, 'zvirka': cmd_zvirka}[a.cmd](a)


if __name__ == '__main__':
    main()
