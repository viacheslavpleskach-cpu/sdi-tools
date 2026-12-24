#!/usr/bin/env python3
"""Пошук в індексі історії «Стан розгляду справ» (з 01.01.2023; кінець періоду — у stan_indeks_meta.json) для висновків.

Версія 1.16.1 (24.12.2026; повний аудит 23.12.2026, № 1): spysok — сталий порядок рядків: справи з однаковою датою першої
стадії йдуть за номером (раніше — щоразу по-іншому, тож у скороченій видачі показувалися різні справи); judge — суддя за
найпізнішою стадією серед записів вибірки (раніше — довільний, коли в провадженні суддя змінювався).
Версія 1.16.0 (24.12.2026; повний аудит 23.12.2026, № 1, 2): sprava приймає «№ …» і «справа № …», а якщо справи не знайдено —
підказує про рік чотирма цифрами чи номер провадження; suddia і spysok --suddia шукають за особою: повне ПІБ і «Прізвище І.Б.» дають
той самий результат (раніше spysok порівнював підрядок, а suddia — лише початок запису «Прізвище І.Б.»).
Версія 1.15.0 (21.12.2026; аудит ЄДРСР, рецензія R4, № 58, патч аудитора): тека старої збірки видаляється лише тоді,
коли КОЖЕН її parquet є в теці поточної збірки й перевірений (версія збігається, SHA-256 записано й збігається); файли,
яких поточний запуск не читав, лишаються (раніше перевірка одного нового файла видаляла стару теку з іншими частинами).
Версія 1.14.0 (21.12.2026; аудит ЄДРСР, рецензія раунду 3, № 48): теки кешу інших збірок прибираються лише після
успішного запуску з відомою версією збірки й без пошкоджених файлів (раніше — до завантаження нової); остання справна
копія для «версія невідома» — лише з перевіркою SHA-256. Версія 1.13.1 (20.12.2026; незалежний аудит ЄДРСР № 22): примітка suddia — порівняння судді із судом лише як
частота записів системи (однакову похибку не перевірено, Довідник, розд. 4.4), без «для порівняння придатні».
Версія 1.13.0 (20.12.2026): ключ справи версії 2 — спільний kliuch_spravy.py (будь-яке тире — «-»; незалежний аудит ЄДРСР № 10); індекс stan_istoriia заморожено з ключем версії 1 — sprava шукає
за обома ключами (обидва шарди). Версія 1.12.0 (20.12.2026; незалежний аудит ЄДРСР, № 26): кеш і межі перевірки — через kesh_perevirka.py. Якщо
stan_indeks_meta.json не прочитано (немає в теці Диска, перелік теки не отримано, curl з помилкою, непридатний JSON),
стан індексу — «версія невідома»: період індексу не підставляється мовчки (раніше — типове «до 30.10.2026» без
попередження в двох із трьох випадків), кеш іде в окрему теку idx_nevidoma, а теки відомих збірок НЕ видаляються
(раніше один збій читання опису стирав справний кеш). Шард у кеші перевіряється на PAR1 і на початку, і в кінці
(раніше — лише ненульовий розмір: обрізаний файл ішов у запит), новий — у тимчасовий файл і на місце лише після
перевірки; поруч — запис версії (<файл>.versiia.json, збірка індексу й SHA-256). Тижневі прирости — так само (xz із
кінцевою позначкою). У кінці виводу кожної команди — блок «МЕЖІ ПЕРЕВІРКИ» (період індексу, приростів, архіву;
стан файлів кешу; чого не підтверджено); --pidsumok <файл> (у sprava — також поруч із --tsv) пише його в
<файл>.pidsumok.json (mezhi_perevirky). Учасники справи (participants) у виводі sprava — лише з --uchasnyky (аудит
ЄДРСР № 28: персональні дані, зокрема дати народження, у журналах і пакетах аудиту); у --tsv поле лишається.

Версія 1.11.0 (20.12.2026; незалежний аудит ЄДРСР, № 21): у підсумку `sprava` — один перелік дат записів стадії
«Призначено до судового розгляду» (блок «Дати, що можуть відповідати проведеним засіданням» прибрано: він повторював
ті самі дати як можливі засідання); для кожної віхи й судді — окремо дата стадії (як її записав суд) і день першого
спостереження у вивантаженні ДСА, без «з» і «відкрито» як твердження про подію; інтервали між датами записів — не
перерва в розгляді; рядок для висновку — нейтральна формула «у справі вносилися записи…».

Версія 1.10 (12.12.2026): ключ запиту прибирає всі пробільні символи (як edrsr.py 3.11+); 394 номери, які в індексі
записано з нерозривними пробілами (U+00A0 тощо) і через це лежать під «сирим» ключем в іншому шарді, знаходяться за
переліком stan_nbsp.csv (поруч зі скриптом; індекс заморожено й не перебудовується).

Версія 1.9 (11.12.2026): виправлено гонку потоків на чистому кеші — `spysok` (усі шарди в 4 потоки) падав із
«curl: (23) Failure writing output» / «Не вдалося завантажити stan_istoriia_NN.parquet»: поки один потік читав
stan_indeks_meta.json, інші бачили неповні метадані, обчислювали теку кешу «idx_bez_meta» і видаляли теки одне одного.
Тепер метадані читаються під замком і публікуються лише повністю, `all_shards` читає їх до запуску потоків, а старі
теки кешу прибираються один раз за запуск, а не під час кожного завантаження.

Версія 1.8 (02.12.2026): період індексу читається з stan_indeks_meta.json у теці індексу (з 02.12.2026 — 01.2023–30.11.2026,
жовтень і листопад 2026 включено; без файла — як раніше, до 30.10.2026); кеш — окрема тека для кожної збірки індексу
(після заміни частин індексу старий кеш не використовується); `--repo` додає з клону stan-rozghliadu-arkhiv лише дні після
кінця індексу (зараз — 01.12.2026), тож записи не дублюються; ID файлів беруться лише з переліку теки (старі ID видалено).
ОНОВЛЕННЯ ІНДЕКСУ ПРИПИНЕНО 02.12.2026: індекс і архів — довідкова історія; щоденне завдання видалено. Для пізніших днів —
поточний файл ДСА (potochni_dani.py) або архів ДСА за потрібний день. Читання «хвоста» тижневих приростів (поле khvist_folder
у meta) залишено на випадок відновлення оновлень; порожня тека нічого не додає.

Версія 1.7 (01.12.2026): пакети не встановлюються самим скриптом — за відсутності пакета скрипт зупиняється й називає команду встановлення (залежності — явним кроком: bash get.sh). Версія 1.6 (26.11.2026): в індексі немає змін за 01–29.10.2026 (між ретроархівом до 30.09.2026 і знімком на
30.10.2026 — лише сам знімок), тому примітка без --repo тепер називає саме цей проміжок; клон stan-rozghliadu-arkhiv
поруч із sdi-tools, у домашній теці чи в STAN_REPO підхоплюється автоматично (вимкнути — --bez-repo); --repo читає
знайдені файли як CSV, тож записи з розривом рядка всередині поля (номер справи, провадження, учасники) більше не
губляться; у spysok дата реєстрації — найраніша дата, а не найменший рядок «ДД.ММ.РРРР» (раніше помилка в 0,7 %
проваджень, де дат реєстрації кілька).
Версія 1.5 (26.11.2026): `--sud` (sprava, suddia, sud, spysok) розуміє «м.» = «міста», будь-який апостроф і зайві
пробіли; якщо справу знайдено, але не в суді з `--sud`, — так і сказано, з переліком судів, де вона є (раніше
«Справу … в індексі не знайдено»).
Версія 1.4 (26.11.2026): `sprava` попереджає, коли номер справи старший за найранішу реєстрацію в індексі
(справу передано з іншого чи ліквідованого суду, напр. з ОАСК, або перша інстанція завершилася до 01.2023):
«реєстрація» тоді — надходження до цього суду, а попередній етап треба брати з ЄДРСР.
Версія 1.3 (25.11.2026): `spysok` працює на чистому кеші (перелік теки Диска читається один раз, до паралельного
завантаження шардів); невідомий параметр — помилка, а не мовчазне ігнорування; завантажений файл перевіряється
(parquet, а не сторінка Диска); дати `--vid/--do` — РРРР-ММ-ДД або ДД.ММ.РРРР; медіана інтервалів — справжня.
Версія 1.2 (11.11.2026): застереження про дати стадій уточнено за звіркою з реальними засіданнями
(«Довідник_відкритих_даних_судів.md», розд. 4.4); у підсумку `sprava` з'явився блок «Дати, що можуть відповідати
проведеним засіданням (орієнтовно)».

Індекс — тека Google Диска «Індекс історії стану розгляду 2023–2026»
https://drive.google.com/drive/folders/145g1zR_CA36DwwBLhKXnYKPrI2ls-rTi (доступ за посиланням):
  stan_istoriia_00..31.parquet — усі записи ретроархіву 01.2023–30.11.2026 (+ знімок на 30.10.2026; жовтень і листопад
      додано 02.12.2026; далі індекс не оновлюється),
      розкладені за номером справи (шард = md5(ключ) % 32) і відсортовані; ~65 МБ кожен (62,4 млн записів);
  stan_suddi_misiats.parquet   — помісячні показники по суддях і судах (суддя «*» — увесь суд), з 01.2023;
  stan_indeks_meta.json        — період індексу (vid, do, misiats_do, intervaly_do) і тека «хвоста» (khvist_folder);
  stan_suddi_intervaly.parquet — по суддях і судах за видом провадження: медіана й 90-й перцентиль інтервалу між
      датами (пере)призначення до розгляду; медіана днів від реєстрації до «Розглянуто».
Ключ справи: нижній регістр, без пробілів, без кінцевого суфікса «-к», «-ц», «-а»… («757/28368/24-к» → «757/28368/24»),
тож різні записи того самого номера знаходяться разом.

Щоденні зміни 31.10–01.12.2026 — у GitHub stan-rozghliadu-arkhiv (щоденне завдання видалено 02.12.2026); з них
читається лише 01.12.2026 — решта вже в індексі. Клон репозиторію поруч із sdi-tools (../stan-rozghliadu-arkhiv), у домашній теці
або в змінній STAN_REPO підхоплюється автоматично; інакше передайте --repo <тека>; --bez-repo — лише індекс.

Команди:
  stan_poshuk.py sprava "757/28368/24-к" [--sud "Печерський"] [--repo DIR] [--tsv out.tsv]
        хронологія кожного провадження у справі + підсумок: реєстрація, розподіл і зміна суддів, відкриття,
        без руху, дати записів стадії «Призначено до судового розгляду» та інтервали між ними, розгляд, набрання сили,
        направлення до апеляції; для кожної віхи — дата стадії й день першого спостереження окремо
  stan_poshuk.py suddia "Гридасова А.М." --sud "Печерський" [--vyd "кримінальне"]
        помісячні показники судді поряд із судом і інтервали за видами проваджень (без завантаження шардів)
  stan_poshuk.py sud "Печерський районний суд міста Києва"            # помісячні показники суду, перелік суддів
  stan_poshuk.py spysok --sud "Печерський" --suddia "Гридасова" [--etap "Призначено до"] [--vid 2025-01-01 --do 2025-12-31]
        [--uchasnyk "Іваненко"] [--tsv out.tsv]     # провадження за умовами; читає ВСІ шарди (~2 ГБ, 2–3 хв)
Загальні: --dir <тека з файлами індексу> (якщо вже завантажені), --kesh <тека кешу> (типово ~/.cache/stan_indeks).

Застереження (виводяться й у звіті; докладно — «Довідник_відкритих_даних_судів.md», розд. 4.4):
  * stage_date — дата, коли стадію зафіксовано в системі суду. Звірка з реальними засіданнями (11.11.2026):
    - розподіл («Призначено склад суду») і остаточний розгляд («Розглянуто») збігаються з реальними датами майже завжди;
    - «Призначено до судового розгляду»: дата — або день засідання (якщо запис внесли в день засідання), або день
      внесення запису про (пере)призначення (зсув від 1 до 8 днів залежить від суду); у даних є лише частина засідань
      (орієнтовно 40–60 %);
    - засідання, зняті з розгляду або такі, що не відбулися, під своєю датою у даних відсутні; натомість через 2–10 днів
      може з'явитися запис про нове призначення; зупинення й інші процесуальні ухвали не фіксуються.
    Тому відсутність дати в даних НЕ доводить, що засідання не було, кількість засідань за даними не рахується, а
    інтервали між датами — лише орієнтир. Дата, НА ЯКУ призначено засідання, — лише в «Списку справ, призначених до
    розгляду» (архів з 31.10.2026).
  * snapshot_date — день, коли стан уперше видно у вивантаженні ДСА; пропущені дні перелічено в примітці
    (зміни видно наступного дня), червень–липень 2025 вивантаження здебільшого неповні.
  * 01–07.2023 у вивантаженнях ДСА лише події дня (стадії, зафіксовані в день файла): відсутність запису за день
    означає, що подій не опубліковано, а не що їх не було. Дні 0 КБ на сайті ДСА (серпень–листопад 2023) даних не мають.
  * Ретроархів містить лише зміни стадії, судді, результату, дати реєстрації; зміни учасників не зберігалися.
Автор: В'ячеслав Плескач
"""
import argparse, collections, concurrent.futures as cf, datetime as dt, hashlib, json, os, re, shutil, statistics, subprocess, sys, threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kesh_perevirka as kp  # noqa: E402  (1.12.0, аудит ЄДРСР № 26)
import kliuch_spravy as ks  # noqa: E402  (1.13.0, аудит ЄДРСР № 10)

VERSIIA = '1.16.1'
MEZHI = kp.Mezhi('stan_poshuk.py', VERSIIA)

FOLDER = '145g1zR_CA36DwwBLhKXnYKPrI2ls-rTi'
NSHARD = 32
KNOWN = {}   # 1.8: ID зведень змінилися після заміни індексу 02.12.2026 — беруться лише з переліку теки
SKIPPED = ['2024-12-04', '2024-12-11', '2024-12-27', '2024-12-30',
           '2025-01-11', '2025-02-11', '2025-02-19', '2025-03-03', '2025-03-05', '2025-03-08', '2025-03-23',
           '2025-04-12', '2025-04-29', '2025-05-27', '2025-05-30']
EMPTY_2023 = ('0 КБ на сайті ДСА: 10, 12, 19.08.2023; 11, 15, 18.09.2023; 11, 16, 20, 23–30.10.2023; '
              '01–03, 06–10, 13–17.11.2023 (20.11.2023 файла немає)')
NOTE = ('Примітка: дата стадії — дата, коли стадію зафіксовано в системі суду. Для «Призначено до судового розгляду» '
        'це або день засідання, або день внесення запису про (пере)призначення (зсув 1–8 днів залежно від суду); у даних '
        'є лише частина засідань (орієнтовно 40–60 %), а засідання, зняті з розгляду, під своєю датою відсутні. '
        'Відсутність дати не доводить, що засідання не було; кількість засідань за даними не рахується; дата, на яку '
        'призначено засідання, у даних відсутня. «Перша поява» — день, коли стан уперше видно у вивантаженні ДСА. '
        '01–07.2023 — лише події дня; ' + EMPTY_2023 + '. Червень–липень 2025 — неповні вивантаження; '
        'пропущені (не завантажені) дні: ' + ', '.join(SKIPPED) + '.')


def need_duckdb():
    try:
        import duckdb  # noqa
    except ImportError:
        sys.exit('Немає пакета «duckdb». Встановіть залежності окремою командою: bash get.sh (або python3 -m pip install -q --break-system-packages duckdb)')
    import duckdb
    return duckdb


def key(case):
    """1.13.0 (аудит № 10): ключ версії 2 (kliuch_spravy.py) — для порівняння сирих записів; індекс stan_istoriia
    заморожено з ключем версії 1 — у ньому шукаємо за обома (cmd_sprava)."""
    return ks.kliuch(case)


def nbsp_kliuchi(k):
    """1.10: [(сирий ключ індексу, шард)] для номера, записаного в індексі з нерозривними пробілами (stan_nbsp.csv)."""
    import csv
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stan_nbsp.csv')
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', newline='') as fh:
        return [(r['kliuch_indeksu'], int(r['shard'])) for r in csv.DictReader(fh) if r['kliuch'] == k]


def court_norm(s):
    """Назва суду для порівняння: малі літери, «м.» = «міста», один вид апострофа, один пробіл."""
    s = (s or '').lower().replace('’', "'").replace('ʼ', "'").replace('`', "'")
    s = re.sub(r"(?<![\w'])м\.\s*", 'міста ', s)
    return re.sub(r'\s+', ' ', s).strip()


def sud_like(s):
    """--sud для ILIKE: «м.» → «міста», апостроф будь-який (_)."""
    return '%' + court_norm(s).replace("'", '_') + '%'


def shard(k):
    return int(hashlib.md5(k.encode('utf-8')).hexdigest()[:8], 16) % NSHARD


# ---------- файли індексу ----------
_ids = None
_ids_lock = threading.Lock()
def list_folder(folder):
    r = subprocess.run(['curl', '-sS', '-L', '-m', '60', f'https://drive.google.com/embeddedfolderview?id={folder}'],
                       capture_output=True)
    html = r.stdout.decode('utf-8', 'replace')
    return r.returncode, {m.group(2).strip(): m.group(1)
                          for m in re.finditer(r'/file/d/([A-Za-z0-9_-]+).*?flip-entry-title">([^<]+)', html, re.S)}


DEFAULT_META = {'vid': '2023-01-02', 'do': '2026-10-30', 'misiats_do': '2026-09', 'intervaly_do': '2026-10-30', 'khvist_folder': ''}
_meta = None
_meta_lock = threading.Lock()   # 1.9: метадані читаються один раз і публікуються лише повністю
def meta(a):
    """Період індексу (1.8): stan_indeks_meta.json з теки індексу. 1.12.0: якщо опис не прочитано — поле
    «versiia_nevidoma» з причиною; період — типовий, але з явною позначкою в межах перевірки."""
    global _meta
    if _meta is not None:
        return _meta
    with _meta_lock:
        if _meta is None:
            m = dict(DEFAULT_META)
            loc = os.path.join(a.dir, 'stan_indeks_meta.json') if a.dir else None
            prychyna = ''
            try:
                if loc and os.path.exists(loc):
                    m.update(json.load(open(loc, encoding='utf-8')))
                elif folder_ids().get('stan_indeks_meta.json'):
                    fid = folder_ids()['stan_indeks_meta.json']
                    r = subprocess.run(['curl', '-sS', '-L', '-f', '-m', '120',
                                        f'https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t'],
                                       capture_output=True)
                    if r.returncode:
                        prychyna = f'curl з кодом {r.returncode} ({(r.stderr or b"").decode("utf-8", "replace").strip()[:80]})'
                    else:
                        d = json.loads(r.stdout.decode('utf-8'))
                        if not isinstance(d, dict):
                            raise ValueError('опис не є об\'єктом JSON')
                        m.update(d)
                else:
                    prychyna = ('у теці Диска немає stan_indeks_meta.json' if _ids_found
                                else 'перелік теки Диска не отримано')
            except (ValueError, OSError) as e:
                prychyna = f'непридатний JSON ({str(e)[:80]})'
            if not prychyna and not m.get('zibrano'):
                prychyna = 'в описі немає поля zibrano (версії збірки)'
            if prychyna:
                m['versiia_nevidoma'] = prychyna
                MEZHI.uvaga(f'stan_indeks_meta.json: {prychyna} — версія індексу невідома; кінець періоду '
                            f'{m["do"]} — типовий, не підтверджений описом.')
                MEZHI.ne(f'кінець періоду індексу ({m["do"]}) і відповідність кешу поточній збірці — не підтверджено '
                         f'(stan_indeks_meta.json: {prychyna})')
            _meta = m
    return _meta


def fdate(s):
    return f'{s[8:10]}.{s[5:7]}.{s[0:4]}' if s and len(s) >= 10 else s


_ids_found = False


def folder_ids():
    """Назва файла → ID на Диску. Під замком: шарди завантажуються в кілька потоків, і до 1.3 решта потоків
    бачила ще не заповнений перелік («Не знайдено stan_istoriia_NN.parquet»)."""
    global _ids
    with _ids_lock:
        if _ids is None:
            ids = dict(KNOWN)
            rc, found = list_folder(FOLDER)
            ids.update(found)
            global _ids_found
            _ids_found = bool(found) and not rc
            if rc or not found:
                MEZHI.uvaga(f'перелік теки Диска {FOLDER} не отримано (мережа або доступ за посиланням) — '
                    'відомі лише файли показників суддів.')
            _ids = ids
    return _ids


def get(name, a):
    """Файл індексу → локальний шлях. 1.12.0: перевірка формату (PAR1 на початку й у кінці) і для кешу, і для --dir;
    нове — у тимчасовий файл і на місце лише після перевірки; невідома версія — окрема тека без прибирання інших."""
    mt = meta(a)
    zibrano = None if mt.get('versiia_nevidoma') else mt.get('zibrano')
    if a.dir and os.path.exists(os.path.join(a.dir, name)):
        p = os.path.join(a.dir, name)
        prob = kp.perevir_format(p, 'parquet', povno=False)
        if prob:
            sys.exit(f'{name} у теці --dir непридатний: {prob}. Завантажте файл наново.')
        MEZHI.fail(p, kp.LOKALNYI if zibrano else kp.NEVIDOMA, a.dir, zibrano,
                   '' if zibrano else mt.get('versiia_nevidoma', ''))
        return p
    fid = folder_ids().get(name)
    # 1.8: кеш — окрема тека для кожної збірки індексу (поле zibrano в stan_indeks_meta.json); синхронізація NAS
    # оновлює файли Диска під тим самим ID, тож старий кеш інакше віддавав би попередню версію. Теки старих збірок видаляються
    # — 1.12.0: лише коли версію поточної збірки відомо.
    tag = 'idx_' + re.sub(r'\W', '', zibrano) if zibrano else 'idx_nevidoma'
    kd = os.path.join(a.kesh, tag)
    # Не видаляти останню копію до перевірки повної нової збірки.
    os.makedirs(kd, exist_ok=True)
    p = os.path.join(kd, name)
    if not zibrano and not os.path.exists(p):         # 1.12.0: версія невідома — остання справна копія іншої збірки
        kand = []
        for old in os.listdir(a.kesh):
            q = os.path.join(a.kesh, old, name)
            if old.startswith('idx_') and old != tag and kp.stan_keshu(q, 'parquet', None)[0] == kp.NEVIDOMA:
                kand.append((os.path.getmtime(q), q, old))
        if kand:
            _, q, old = max(kand)
            MEZHI.fail(q, kp.NEVIDOMA, f'кеш збірки {old[4:]}', None,
                       f'{mt["versiia_nevidoma"]}; використано останню справну копію збірки {old[4:]}')
            return q
    stan, info, prychyna = kp.stan_keshu(p, 'parquet', zibrano)
    if stan == 'немає' or stan == 'пошкоджений' or (stan == 'інша версія'):
        pass                                           # завантажити
    elif zibrano and stan == kp.NEVIDOMA and info is None:
        # кеш 1.8–1.11 без запису версії, але в теці цієї збірки: формат перевірено — допускаємо й дописуємо версію
        kp._zapysaty_versiiu(p, {'versiia': zibrano, 'dzherelo': f'Диск {fid}', 'sha256': None,
                                 'zavantazheno': None, 'vyd': 'parquet', 'skrypt': 'stan_poshuk.py ≤ 1.11 (тека збірки)'})
        MEZHI.fail(p, kp.ZBIGAIETSIA, f'Диск {fid}', zibrano)
        return p
    else:
        MEZHI.fail(p, stan, f'Диск {fid}', zibrano, prychyna)
        return p
    if stan == 'пошкоджений':
        MEZHI.uvaga(f'{name} у кеші непридатний ({prychyna}) — завантажую наново')
    if not fid:
        sys.exit(f'Не знайдено {name} у теці Диска {FOLDER}. Завантажте файл через конектор Google Drive '
                 f'(search_files → download_file_content) у теку й передайте --dir.')
    tmp = f'{p}.{os.getpid()}.{threading.get_ident()}.part'
    rc = subprocess.run(['curl', '-sS', '-L', '-f', '--retry', '3', '-m', '900', '-o', tmp,
                         f'https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t']).returncode
    if rc:
        if os.path.exists(tmp):
            os.remove(tmp)
        sys.exit(f'Не вдалося завантажити {name} (id {fid}).')
    try:
        kp.pryiniaty(tmp, p, 'parquet', versiia=zibrano, dzherelo=f'Диск {fid}', skrypt=f'stan_poshuk.py {VERSIIA}')
    except kp.PomylkaKeshu as e:                       # Диск замість файла може віддати сторінку (HTTP 200)
        sys.exit(f'Замість {name} Диск повернув непридатний файл ({e}): закрито доступ за посиланням, вичерпано ліміт '
                 'завантажень або обрив. Завантажте файл через конектор Google Drive і передайте --dir.')
    MEZHI.fail(p, kp.ZAVANTAZHENO if zibrano else kp.NEVIDOMA, f'Диск {fid}', zibrano,
               '' if zibrano else mt.get('versiia_nevidoma', ''))
    return p


def all_shards(a):
    names = [f'stan_istoriia_{i:02d}.parquet' for i in range(NSHARD)]
    folder_ids()                                       # один раз, до потоків
    meta(a)                                            # 1.9: і метадані (тека кешу) — теж до потоків
    with cf.ThreadPoolExecutor(4) as ex:
        return list(ex.map(lambda n: get(n, a), names))


# ---------- допоміжне ----------
def d(s):
    try:
        return dt.datetime.strptime(s, '%d.%m.%Y').date()
    except (TypeError, ValueError):
        return None


def fmt(x):
    return x.strftime('%d.%m.%Y') if x else ''


def jname(j):
    m = re.search(r':\s*([^,;]+)', j or '')
    return m.group(1).strip() if m else (j or '').strip()


COLS = ['snapshot_date', 'change', 'court_name', 'case_number', 'case_proc', 'type', 'registration_date', 'judge',
        'judges', 'stage_date', 'stage_name', 'cause_result', 'description', 'participants']


def khvist_files(a):
    """Тижневі прирости після кінця індексу з теки «хвоста» на Диску (1.8): (останній день, [шляхи])."""
    fold = meta(a).get('khvist_folder')
    if not fold:
        return meta(a)['do'], []
    rc, found = list_folder(fold)
    if rc or not found:                                # 1.12.0: недоступний каталог приростів — явно
        MEZHI.uvaga(f'перелік теки тижневих приростів {fold} не отримано — прирости після {fdate(meta(a)["do"])} не враховано.')
        MEZHI.ne(f'тижневі прирости після {fdate(meta(a)["do"])} — не перевірено (перелік теки Диска не отримано)')
    out = []; last = meta(a)['do']
    for name, fid in sorted(found.items()):
        m = re.fullmatch(r'stan_zminy_(\d{4}-\d\d-\d\d)_(\d{4}-\d\d-\d\d)\.tsv\.xz', name)
        if not m or m.group(2) <= meta(a)['do']:
            continue
        os.makedirs(a.kesh, exist_ok=True)
        p = os.path.join(a.kesh, f'{fid}_{name}')
        stan, _, prychyna = kp.stan_keshu(p, 'xz', name)   # 1.12.0: версія приросту — його назва (дні в ній)
        if stan != kp.ZBIGAIETSIA:
            if stan == kp.NEVIDOMA and kp.perevir_format(p, 'xz', povno=True) is None:
                kp._zapysaty_versiiu(p, {'versiia': name, 'dzherelo': f'Диск {fid}', 'sha256': kp.sha256(p),
                                         'zavantazheno': None, 'vyd': 'xz', 'skrypt': 'stan_poshuk.py ≤ 1.11'})
            else:
                tmp = f'{p}.{os.getpid()}.part'
                rc2 = subprocess.run(['curl', '-sS', '-L', '-f', '--retry', '3', '-m', '900', '-o', tmp,
                                      f'https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t']).returncode
                try:
                    if rc2:
                        raise kp.PomylkaKeshu(f'curl з кодом {rc2}')
                    kp.pryiniaty(tmp, p, 'xz', versiia=name, dzherelo=f'Диск {fid}', skrypt=f'stan_poshuk.py {VERSIIA}')
                except kp.PomylkaKeshu as e:
                    if os.path.exists(tmp):
                        os.remove(tmp)
                    MEZHI.uvaga(f'приріст {name} з Диска не завантажено ({e}) — його дні не враховано.')
                    MEZHI.ne(f'дні приросту {m.group(1)}–{m.group(2)} — не перевірено (файл не отримано)')
                    continue
        MEZHI.fail(p, kp.ZBIGAIETSIA, f'Диск {fid}', name)
        out.append(p); last = max(last, m.group(2))
    return last, out


def repo_rows(repo, case, after=None, files=None):
    """Записи з архіву GitHub (жовтневий шар і щоденні файли) або з файлів приросту для справи; after — лише дні
    після цієї дати (1.8: те, що вже є в індексі чи «хвості», не дублюється)."""
    import glob, lzma, csv, io
    k = key(case)
    out = []
    if files is None:
        files = sorted(glob.glob(os.path.join(repo, 'data', '*', '*', '*.tsv.xz')))
        if after:
            files = [f for f in files if os.path.basename(f)[:10] > after]
    needle = (k.split('/')[1] if '/' in k else k)
    rec = re.compile(r'\d{4}-\d\d-\d\d\t')

    def take(row):
        if after and (row.get('snapshot_date') or '') <= after:
            return
        if key(re.sub(r'\s+', ' ', row.get('case_number', ''))) == k and row.get('stage_name'):
            out.append({c: row.get(c, '') for c in COLS})
    for f in files:
        r = subprocess.run(['xzgrep', '-h', '-i', '-F', needle, f], capture_output=True)
        if not r.stdout:
            continue
        with lzma.open(f, 'rt', encoding='utf-8') as fh:
            h = fh.readline().rstrip('\n').split('\t')
        lines = r.stdout.decode('utf-8', 'replace').splitlines()
        # 1.6: запис цієї справи з непарною кількістю лапок у першому рядку триває в наступних (розрив рядка всередині
        # поля) — такий файл читається повністю як CSV, щоб запис не загубився і колонки не зсунулися; рядки-продовження
        # інших записів пропускаються
        def broken(l):                                   # початок запису цієї справи, що триває в наступних рядках
            f5 = l.split('\t')
            return len(f5) > 4 and needle.lower() in f5[4].lower() and l.count('"') % 2 == 1
        if not any(rec.match(l) and broken(l) for l in lines):
            for l in lines:
                if rec.match(l):
                    take(dict(zip(h, next(csv.reader([l], delimiter='\t')))))
            continue
        with lzma.open(f, 'rt', encoding='utf-8', newline='') as fh:
            rd = csv.reader(fh, delimiter='\t')
            next(rd)
            for x in rd:
                if needle.lower() in x[4].lower() if len(x) > 4 else False:
                    take(dict(zip(h, x)))
    return out


def find_repo(a):
    """--repo, або клон stan-rozghliadu-arkhiv поруч із sdi-tools, у домашній теці чи в STAN_REPO (1.6)."""
    if a.repo or getattr(a, 'bez_repo', False):
        return a.repo
    here = os.path.dirname(os.path.abspath(__file__))
    for c in (os.environ.get('STAN_REPO'), os.path.join(here, '..', 'stan-rozghliadu-arkhiv'),
              os.path.expanduser('~/stan-rozghliadu-arkhiv')):
        if c and os.path.isdir(os.path.join(c, 'data')):
            print(f'Додано зміни з клону stan-rozghliadu-arkhiv: {os.path.abspath(c)} (знайдено автоматично; --bez-repo — без них)')
            a.repo = os.path.abspath(c)
            return a.repo
    return None


# ---------- sprava ----------
def pidsumok_provadzhennia(rs, evl, regs):
    """1.11.0 (аудит № 21): рядки підсумку провадження. Дата стадії — як її записав суд; «уперше видно» — день першого
    спостереження у вивантаженні ДСА. Жоден рядок не стверджує, що засідання відбулося чи суддя діяв «з» дати."""
    out = ['\nПідсумок (записи системи суду; не встановлені події):']
    judges = []
    for r in sorted(rs, key=lambda r: r['snapshot_date']):
        j = jname(r['judge'])
        if j and (not judges or judges[-1][0] != j):
            judges.append((j, r['stage_date'] or '', str(r['snapshot_date'])))
    if judges:
        out.append('  суддя в записах (у порядку появи): ' + '; '.join(
            f'{j} — запис зі стадією від {s or "без дати"}, уперше видно {v}' for j, s, v in judges))
        if len(judges) > 1:
            out.append('  ! інше прізвище в записах — ознака зміни судді чи складу; дату й підставу брати з протоколу розподілу '
                       '(protokoly_poshuk.py) і рішень, а не з дати стадії чи першої появи')

    def first(pred):
        x = [(d(r['stage_date']), str(r['snapshot_date'])) for r in evl if pred(r['stage_name'] or '') and d(r['stage_date'])]
        return min(x) if x else None
    reg = min([d(s) for s in regs if d(s)] or [None]) if regs else None
    milestones = [('«Призначено склад суду» / «Передано судді»', first(lambda s: s in ('Призначено склад суду', 'Передано судді', 'Передано в доповідь'))),
                  ('«Залишено без руху»', first(lambda s: s == 'Залишено без руху')),
                  ('«Відкрито провадження»', first(lambda s: s == 'Відкрито провадження')),
                  ('перший запис «Призначено до судового розгляду»', first(lambda s: s == 'Призначено до судового розгляду')),
                  ('стадія «…упинено…»', first(lambda s: 'упинено' in s)),
                  ('«Розглянуто»', first(lambda s: s.startswith('Розглянуто') and 'законної сили' not in s)),
                  ('стадія «…законної сили»', first(lambda s: 'законної сили' in s)),
                  ('«Направлено до…» (апеляційного / касаційного суду)', first(lambda s: s.startswith('Направлено до'))),
                  ('«Повернуто» / «Відмовлено» / «Закрито» / «Залишено без розгляду»', first(lambda s: s.startswith(('Повернуто', 'Відмовлено', 'Закрито', 'Залишено без розгляду')))),
                  ('«Направлено за підсудністю»', first(lambda s: s.startswith('Направлено за підсудністю')))]
    if reg:
        out.append(f'  дата реєстрації в записах: {fmt(reg)}')
    for n, x in milestones:
        if x:
            out.append(f'  запис {n}: дата стадії {fmt(x[0])}, уперше видно {x[1]}'
                       + (f' (дата стадії через {(x[0] - reg).days} дн. після реєстрації)' if reg and x[0] >= reg else ''))
    pr = sorted({d(r['stage_date']) for r in evl if r['stage_name'] == 'Призначено до судового розгляду' and d(r['stage_date'])})
    if pr:
        gaps = [(pr[i] - pr[i - 1]).days for i in range(1, len(pr))]
        out.append(f'  різних дат записів стадії «Призначено до судового розгляду»: {len(pr)}: ' + ', '.join(fmt(x) for x in pr))
        if gaps:
            mx = max(gaps); i = gaps.index(mx)
            out.append(f'  інтервали між датами записів, днів: {gaps}; медіана {statistics.median(gaps):g}; найбільший {mx} '
                       f'({fmt(pr[i])} → {fmt(pr[i + 1])}) — це відстань між записами, а не перерва в розгляді')
        out.append('  ! дата запису — день засідання або день внесення запису про (пере)призначення; частини засідань у даних '
                   'немає, зняті з розгляду не видно; кількість записів — не кількість засідань')
        out.append('  у висновок без підтвердження ухвалами, журналами чи поясненнями судді — лише «у справі вносилися записи '
                   'про призначення її до розгляду», без дат засідань, їх кількості й інтервалів')
    last = evl[-1]
    out.append(f'  останній запис: «{last["stage_name"]}», дата стадії {last["stage_date"] or "—"}, уперше видно {last["snapshot_date"]}'
               + (f', результат: {last["cause_result"]}' if last['cause_result'] else ''))
    return out


def nomer_spravy(zapyt):
    """1.16.0: один номер справи з аргументу: «№», «справа №» і лапки — не частина номера."""
    nomery, uvahy = ks.nomery_zapytu(zapyt)
    if len(nomery) != 1:
        sys.exit(f'sprava «{zapyt}»: ' + ('потрібен номер справи, напр. 000/12345/24-к.' if not nomery else
                 f'команда приймає один номер, а тут {len(nomery)}: {", ".join(nomery)} — запустити для кожного окремо.'))
    for u in uvahy:
        MEZHI.uvaga(u)
    return nomery[0]


def osoba_zapytu(zapyt):
    try:
        return ks.Suddia(zapyt)
    except ValueError as e:
        sys.exit(str(e).replace('--judge', '--suddia'))


def umova_prizvyshch(osoba, kolonky):
    """→ (умова SQL, параметри): у колонках є прізвище запиту; особу за ініціалами чи ім'ям перевіряє вже osoba.riven()."""
    sh = ['%' + o[0].replace("'", '_').replace('-', '%') + '%' for o in osoba.osoby]
    return '(' + ' or '.join(f'{k} ilike ?' for k in kolonky for _ in sh) + ')', sh * len(kolonky)


def ne_znaideno(case):
    p = ks.pidkazka_nomera(case)
    if p:
        MEZHI.uvaga(f'за номером «{case}» записів не знайдено: {p}', druk=False)
    return f' Підказка: {p}.' if p else ''


def cmd_sprava(a):
    duckdb = need_duckdb()
    a.case = nomer_spravy(a.case)
    k, k1 = key(a.case), ks.kliuch_v1(a.case)
    con = duckdb.connect()
    rows = []
    for kk in dict.fromkeys([k1, k]):                   # 1.13.0: індекс — ключ версії 1; запит — обидва ключі
        f = get(f'stan_istoriia_{shard(kk):02d}.parquet', a)
        rows += [dict(zip(COLS, r)) for r in con.execute(f"select {', '.join(COLS)} from read_parquet('{f}') where k = ?",
                                                          [kk]).fetchall()]
    if k1 != k:
        MEZHI.uvaga('номер записано з нестандартним тире: індекс стану (ключ версії 1) перевірено за обома ключами; записи '
                    'з іншим тире, ніж у запиті, могли лишитися в іншому шарді', druk=False)
    for kr, sh in nbsp_kliuchi(k1):                      # 1.10: номер з нерозривними пробілами в індексі
        fr = get(f'stan_istoriia_{sh:02d}.parquet', a)
        rows += [dict(zip(COLS, r)) for r in con.execute(f"select {', '.join(COLS)} from read_parquet('{fr}') where k = ?", [kr]).fetchall()]
    do = meta(a)['do']
    kh_do, kh = khvist_files(a)
    a._kh_do = kh_do
    if kh:
        rows += repo_rows(None, a.case, after=do, files=kh)
        print(f'Додано тижневі прирости після індексу: {len(kh)} файл(и), до {fdate(kh_do)}')
    find_repo(a)
    if a.repo:
        rows += repo_rows(a.repo, a.case, after=kh_do)
        a._repo_vykorystano = True
    if a.sud:
        everywhere = sorted({r['court_name'] or '' for r in rows})
        rows = [r for r in rows if court_norm(a.sud) in court_norm(r['court_name'])]
        if not rows and everywhere:
            print(f'Справу {a.case} (ключ {k}) в індексі знайдено, але не в суді «{a.sud}». Суди, де вона є: '
                  + '; '.join(everywhere)); return
    if not rows:
        print(f'Справу {a.case} (ключ {k}) в індексі не знайдено.{ne_znaideno(a.case)}'); return
    if a.tsv:
        import csv
        with open(a.tsv, 'w', encoding='utf-8', newline='') as fh:
            w = csv.writer(fh, delimiter='\t'); w.writerow(COLS)
            for r in sorted(rows, key=lambda r: (r['court_name'], r['case_proc'] or '', r['snapshot_date'])):
                w.writerow([r[c] or '' for c in COLS])
    procs = collections.defaultdict(list)
    for r in rows:
        procs[(r['court_name'], r['case_proc'] or '', r['type'] or '')].append(r)
    order = sorted(procs, key=lambda p: min((d(r['registration_date']) or dt.date(2100, 1, 1)) for r in procs[p]))
    # номер справи старший за найранішу реєстрацію в індексі: попередній етап (інший чи ліквідований суд) сюди не входить
    my = re.search(r'/(\d{2})(?:-[^/0-9-]{1,4})?$', re.sub(r'\s+', '', a.case))
    reg0 = min((d(r['registration_date']) for r in procs[order[0]] if d(r['registration_date'])), default=None)
    if my and reg0 and reg0.year > 2000 + int(my.group(1)):
        print(f'! Номер справи — 20{my.group(1)} року, а найраніше провадження в індексі зареєстровано {reg0:%d.%m.%Y} '
              f'({order[0][0]}).\n  Індекс починається з 01.2023, тож попереднього етапу (у цьому, іншому чи ліквідованому суді, '
              f'зокрема в ОАСК до 15.12.2022) у ньому немає;\n  «реєстрація» нижче — це надходження справи до суду, а строки '
              f'«після реєстрації» відлічено від неї, а не від подання позову.\n  Попередній етап — за рішеннями ЄДРСР: '
              f'edrsr_vybirka.py meta --case "{a.case.strip()}" --years 20{my.group(1)}-{dt.date.today().year}')
    for p in order:
        rs = sorted(procs[p], key=lambda r: (r['snapshot_date'], d(r['stage_date']) or dt.date(1900, 1, 1)))
        print('=' * 100)
        print(f'{p[0]} | справа {rs[0]["case_number"]} | провадження {p[1] or "—"} | {p[2]}')
        regs = sorted({r['registration_date'] for r in rs if r['registration_date']}, key=lambda s: d(s) or dt.date(1900, 1, 1))
        desc = next((r['description'] for r in rs if r['description']), '')
        print(f'Дата реєстрації: {", ".join(regs) or "—"}' + (f' | предмет: {desc[:150]}' if desc else ''))
        part = next((r['participants'] for r in reversed(rs) if r['participants']), '')
        if part and not a.uchasnyky:                  # 1.12.0 (аудит № 28): без персональних даних у журналі
            print('Учасники: є в даних — показати з --uchasnyky (або в --tsv)')
        elif part:
            print(f'Учасники (останній запис): {part[:300]}')
        # події: стадія + дата стадії, найраніша поява
        ev = {}
        for r in rs:
            kk = (r['stage_name'], r['stage_date'], r['cause_result'] or '')
            if kk not in ev or r['snapshot_date'] < ev[kk]['snapshot_date']:
                ev[kk] = r
        evl = sorted(ev.values(), key=lambda r: (d(r['stage_date']) or dt.date(1900, 1, 1), r['snapshot_date']))
        print(f'\n{"дата стадії":<12} {"перша поява":<12} {"стадія":<45} {"результат":<35} суддя')
        last_j = None
        for r in evl:
            j = jname(r['judge'])
            print(f'{r["stage_date"] or "":<12} {str(r["snapshot_date"]):<12} {(r["stage_name"] or "")[:45]:<45} '
                  f'{(r["cause_result"] or "")[:35]:<35} {j if j != last_j else "〃"}')
            last_j = j
        for l in pidsumok_provadzhennia(rs, evl, regs):
            print(l)
    print('\n' + NOTE)
    if not a.repo:
        print(f'Індекс охоплює зміни до {fdate(do)}' + (f', тижневі прирости — до {fdate(kh_do)}' if kh_do > do else '')
              + '; пізніші зміни тут не враховано (оновлення індексу припинено 02.12.2026): поточний стан — potochni_dani.py '
              '(поточний файл ДСА); день 01.12.2026 — --repo <клон stan-rozghliadu-arkhiv>.')


# ---------- suddia / sud ----------
def cmd_suddia(a):
    duckdb = need_duckdb()
    m = get('stan_suddi_misiats.parquet', a); g = get('stan_suddi_intervaly.parquet', a)
    con = duckdb.connect()
    sud = sud_like(a.sud) if a.sud else '%'
    osoba = osoba_zapytu(a.suddia)                       # 1.16.0: за особою; у SQL — лише прізвище
    um, par = umova_prizvyshch(osoba, ['suddia'])
    pary = [(c, j) for c, j in con.execute(f"select distinct court_name, suddia from '{m}' where court_name ilike ? and {um} order by 1, 2",
                                           [sud] + par).fetchall() if osoba.riven(j)]
    for u in osoba.uvahy():
        MEZHI.uvaga(u)
    if not pary:
        print(f'Суддю «{a.suddia}» не знайдено (уточніть ПІБ чи --sud).'); return
    for c in dict.fromkeys(x[0] for x in pary):
        for j in [x[1] for x in pary if x[0] == c]:
            print('=' * 100); print(f'{c} | суддя {j}')
            df = con.execute(f"""select a.ym місяць, a.provadzhen_z_rukhom "проваджень з рухом", a.rozpodileno розподілено,
                 a.pryznachen "(пере)призначень", a.rozghlianuto розглянуто, a.bez_rukhu "без руху", a.povernuto повернуто,
                 b.provadzhen_z_rukhom "суд: з рухом", b.rozpodileno "суд: розподілено", b.rozghlianuto "суд: розглянуто"
                 from '{m}' a left join '{m}' b on b.court_name=a.court_name and b.suddia='*' and b.ym=a.ym
                 where a.court_name=? and a.suddia=? order by 1""", [c, j]).fetchdf()
            print(df.to_string(index=False))
            vyd = f'%{a.vyd}%' if a.vyd else '%'
            df = con.execute(f"""select a.type вид, a.intervaliv "інтервалів", a.med_interval "медіана інт.", a.p90_interval "p90 інт.",
                 b.med_interval "суд: медіана інт.", b.p90_interval "суд: p90", a.rozghl_n "розглянуто", a.med_dniv_reiestr_rozghl "днів реєстр.→розгляд",
                 b.med_dniv_reiestr_rozghl "суд: днів реєстр.→розгляд"
                 from '{g}' a left join '{g}' b on b.court_name=a.court_name and b.suddia='*' and b.type=a.type
                 where a.court_name=? and a.suddia=? and a.type ilike ? and coalesce(a.intervaliv,0)+coalesce(a.rozghl_n,0) >= 5
                 order by coalesce(a.intervaliv,0)+coalesce(a.rozghl_n,0) desc""", [c, j, vyd]).fetchdf()
            print('\nІнтервали між датами стадії «Призначено до судового розгляду» та тривалість (днів), суддя поряд із судом:')
            print(df.to_string(index=False))
    mt = meta(a)
    print(f'\nПримітка: показники обчислено за змінами стану розгляду (01.2023–{mt["misiats_do"][5:7]}.{mt["misiats_do"][:4]}, '
          f'для інтервалів і тривалості — до {fdate(mt["intervaly_do"])}); '
          'це непрямі дані про рух справ, а не офіційна статистика навантаження. «Розподілено» — провадження з записом '
          '«Призначено склад суду / Передано судді (в доповідь)» у місяці (охоплює й повторні розподіли). Інтервали — між '
          'датами стадії «Призначено до судового розгляду» (дні засідань або внесення запису): у даних є лише частина '
          'засідань, тож інтервали завищені, а кількість (пере)призначень занижена. Порівняння судді із судом — лише '
          'як частота записів системи, а не засідань: однакову похибку для різних суддів, судів і періодів не перевірено '
          '(звірка Довідника, розд. 4.4, — 4 справи окремих судів і 20 справ одного судді); абсолютні величини — лише '
          'орієнтир. До 07.2023 у вивантаженнях '
          'лише події дня, серпень–листопад 2023 містять дні 0 КБ, червень–липень 2025 неповні.')


def cmd_sud(a):
    duckdb = need_duckdb()
    m = get('stan_suddi_misiats.parquet', a)
    con = duckdb.connect()
    for (c,) in con.execute(f"select distinct court_name from '{m}' where court_name ilike ? order by 1", [sud_like(a.sud)]).fetchall():
        print('=' * 100); print(c)
        print(con.execute(f"""select ym місяць, provadzhen_z_rukhom "з рухом", rozpodileno розподілено, pryznachen "(пере)призначень",
              rozghlianuto розглянуто, bez_rukhu "без руху", povernuto повернуто from '{m}' where court_name=? and suddia='*' order by 1""", [c]).fetchdf().to_string(index=False))
        print('\nСудді (сума проваджень з рухом по місяцях, перші місяць і останній місяць):')
        print(con.execute(f"""select suddia, sum(provadzhen_z_rukhom) "з рухом", min(ym) "з", max(ym) "по" from '{m}'
              where court_name=? and suddia not in ('*','') group by 1 order by 2 desc""", [c]).fetchdf().to_string(index=False))


# ---------- spysok ----------
def cmd_spysok(a):
    duckdb = need_duckdb()
    fs = all_shards(a)
    con = duckdb.connect(); con.execute('SET threads=4')
    w, p = ['1=1'], []
    if a.sud: w.append('court_name ilike ?'); p.append(sud_like(a.sud))
    if a.suddia:                                         # 1.16.0: за особою, а не за підрядком
        osoba = osoba_zapytu(a.suddia)
        um, par = umova_prizvyshch(osoba, ['judge', 'judges'])
        dobri = [(j or '', js or '') for j, js in con.execute(f'select distinct judge, judges from read_parquet({fs}) where {um}', par).fetchall()
                 if osoba.riven(j or '') or osoba.riven(js or '')]
        for u in osoba.uvahy():
            MEZHI.uvaga(u)
        con.execute('create temp table dobri (j varchar, js varchar)')
        if dobri:
            con.executemany('insert into dobri values (?, ?)', dobri)
        w.append("(coalesce(judge, ''), coalesce(judges, '')) in (select (j, js) from dobri)")
    if a.etap: w.append('stage_name ilike ?'); p.append(f'%{a.etap}%')
    if a.uchasnyk: w.append('participants ilike ?'); p.append(f'%{a.uchasnyk}%')
    if a.vyd: w.append('type ilike ?'); p.append(f'%{a.vyd}%')
    sd = "try_strptime(stage_date,'%d.%m.%Y')::date"

    def iso(s, name):
        for f in ('%Y-%m-%d', '%d.%m.%Y'):
            try:
                return dt.datetime.strptime(s.strip(), f).date().isoformat()
            except ValueError:
                pass
        sys.exit(f'{name}: не розпізнано дату «{s}» (потрібно РРРР-ММ-ДД або ДД.ММ.РРРР).')
    if a.vid: w.append(f'{sd} >= ?'); p.append(iso(a.vid, '--vid'))
    if a.do: w.append(f'{sd} <= ?'); p.append(iso(a.do, '--do'))
    q = f"""select court_name, case_number, case_proc, type, strftime(min(try_strptime(registration_date, '%d.%m.%Y')), '%d.%m.%Y') registration, count(*) zapysiv,
            count(distinct stage_date) filter (where stage_name='Призначено до судового розгляду') pryznachen,
            min({sd}) persha_stadiia, max({sd}) ostannia_stadiia, max_by(judge, (coalesce({sd}, date '1900-01-01'), judge)) judge
            from read_parquet({fs}) where {' and '.join(w)} group by all
            order by court_name, persha_stadiia, case_number, case_proc, type, registration"""
    df = con.execute(q, p).fetchdf()
    print(df.to_string(index=False, max_rows=a.max))
    print(f'\nПроваджень: {len(df)}')
    print('Примітка: «pryznachen» — кількість різних дат стадії «Призначено до судового розгляду»; це не кількість засідань '
          '(у даних є лише частина засідань; розд. 4.4 Довідника).')
    if a.tsv:
        df.to_csv(a.tsv, sep='\t', index=False); print('Збережено:', a.tsv)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dir'); ap.add_argument('--kesh', default=os.path.expanduser('~/.cache/stan_indeks'))
    sp = ap.add_subparsers(dest='cmd', required=True)
    s = sp.add_parser('sprava'); s.add_argument('case'); s.add_argument('--sud'); s.add_argument('--repo'); s.add_argument('--tsv')
    s.add_argument('--bez-repo', action='store_true', dest='bez_repo')
    s.add_argument('--uchasnyky', action='store_true', help='показати учасників справи (персональні дані) у виводі')
    s = sp.add_parser('suddia'); s.add_argument('suddia'); s.add_argument('--sud'); s.add_argument('--vyd')
    s = sp.add_parser('sud'); s.add_argument('sud')
    s = sp.add_parser('spysok')
    for o in ('--sud', '--suddia', '--etap', '--uchasnyk', '--vyd', '--vid', '--do', '--tsv'):
        s.add_argument(o)
    s.add_argument('--max', type=int, default=200)
    ap.add_argument('--pidsumok', help='1.12.0: записати межі перевірки в <файл>.pidsumok.json')
    a, rest = ap.parse_known_args()
    for o in ('dir', 'kesh', 'pidsumok'):  # дозволити --dir / --kesh після назви команди
        if f'--{o}' in rest:
            i = rest.index(f'--{o}')
            if i + 1 >= len(rest):
                ap.error(f'--{o} потребує значення')
            setattr(a, o, rest[i + 1]); del rest[i:i + 2]
    if rest:                   # до 1.3 зайві параметри мовчки ігнорувалися — фільтр з помилкою в назві не діяв
        ap.error(f'невідомі параметри для «{a.cmd}»: {" ".join(rest)} (див. --help)')
    for k in ('uchasnyky', 'repo', 'bez_repo', 'tsv', 'case', 'sud', 'suddia', 'vyd', 'etap', 'uchasnyk', 'vid', 'do'):
        if not hasattr(a, k):
            setattr(a, k, None)
    a._kh_do, a._repo_vykorystano = None, False
    {'sprava': cmd_sprava, 'suddia': cmd_suddia, 'sud': cmd_sud, 'spysok': cmd_spysok}[a.cmd](a)
    mezhi_zapusku(a)


def mezhi_zapusku(a):
    """1.12.0 (аудит ЄДРСР № 26; запис 188): межі перевірки — у кінці виводу і в <файл>.pidsumok.json."""
    mt = meta(a)
    MEZHI.komanda = a.cmd
    MEZHI.zapyt(komanda=a.cmd, sprava=a.case, sud=a.sud, suddia=a.suddia, vyd=a.vyd, etap=a.etap, vid=a.vid, do=a.do)
    pr = ' (кінець — типовий, опис не прочитано)' if mt.get('versiia_nevidoma') else ''
    if a.cmd in ('sprava', 'spysok'):
        MEZHI.perevireno(f'індекс стану розгляду: зміни {fdate(mt["vid"])}–{fdate(mt["do"])}{pr}'
                         + (f', збірка {mt["zibrano"]}' if mt.get('zibrano') and not pr else ''))
        ostannii = mt['do']
        if a.cmd == 'sprava' and a._kh_do and a._kh_do > mt['do']:
            MEZHI.perevireno(f'тижневі прирости: до {fdate(a._kh_do)}')
            ostannii = a._kh_do
        if a._repo_vykorystano:
            MEZHI.perevireno('архів stan-rozghliadu-arkhiv (--repo): день 01.12.2026')
        else:
            MEZHI.ne(f'зміни після {fdate(ostannii)} — не перевірено (оновлення індексу припинено; поточний стан — '
                     'potochni_dani.py stan, день 01.12.2026 — --repo)')
        if a.cmd == 'spysok' and mt.get('khvist_folder'):
            MEZHI.ne(f'spysok читає лише шарди індексу: тижневі прирости після {fdate(mt["do"])} не враховано')
        MEZHI.ne('пропущені дні й неповні вивантаження ДСА в періоді індексу (див. примітку): '
                 + str(len(SKIPPED)) + ' днів не завантажено, червень–липень 2025 неповні, серпень–листопад 2023 — дні 0 КБ')
    else:
        MEZHI.perevireno(f'зведення суддів: місяці 01.2023–{mt["misiats_do"][5:7]}.{mt["misiats_do"][:4]}, '
                         f'інтервали й тривалість — до {fdate(mt["intervaly_do"])}{pr}')
        MEZHI.ne('показники — непрямі дані про рух справ, не офіційна статистика навантаження')
    print(MEZHI.tekst())
    out = a.pidsumok or (a.tsv if a.cmd in ('sprava', 'spysok') else None)
    if out:
        print('Межі перевірки:', MEZHI.zapysaty(out, indeks_do=mt['do'], prirosty_do=a._kh_do))
    prybraty_staryi_kesh(a, mt)


def prybraty_staryi_kesh(a, mt):
    """1.14.0 (аудит ЄДРСР, рецензія R3, № 48): теки кешу інших збірок прибираються лише після успішного запуску
    з відомою версією поточної збірки — коли кожен прочитаний цим запуском файл перевірено (stan_keshu). Остання
    справна копія не видаляється до підтвердження нової."""
    zibrano = None if mt.get('versiia_nevidoma') else mt.get('zibrano')
    if not zibrano or not os.path.isdir(a.kesh):
        return
    tag = 'idx_' + re.sub(r'\W', '', zibrano)
    kd = os.path.join(a.kesh, tag)
    if not os.path.isdir(kd) or not os.listdir(kd):
        return
    checked = set()
    for name in os.listdir(kd):
        q = os.path.join(kd, name)
        if os.path.isfile(q) and name.endswith('.parquet'):
            state, info, _ = kp.stan_keshu(q, 'parquet', zibrano)
            if state != kp.ZBIGAIETSIA or not info or not info.get('sha256'):
                return
            checked.add(name)
    if not checked:
        return
    for old in os.listdir(a.kesh):
        path = os.path.join(a.kesh, old)
        if old.startswith('idx_') and old != tag and os.path.isdir(path) and not os.path.islink(path):
            names = {n for n in os.listdir(path) if n.endswith('.parquet')}
            if names and names <= checked:
                shutil.rmtree(path, ignore_errors=True)


if __name__ == '__main__':
    main()
