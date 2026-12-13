#!/usr/bin/env python3
"""Довідник навантаження (проєкт «СДІ»): збирання і поповнення трьох файлів «Навантаження_*.csv».

1.1 (25.11.2026): у PERIODS додано 9 місяців 2026 року (раніше повне перезбирання втрачало цей період);
--append друкує суди, яких раніше не було в довіднику, і суди, що зникли порівняно з попереднім періодом.
1.3 (26.11.2026): --append нагадує, якщо дописаного періоду немає в PERIODS (інакше повне перезбирання його втратить).
1.2 (26.11.2026): зміна запису назви («… м. Кривого Рогу» → «… міста Кривого Рогу Дніпропетровської області», описка
«міськийонний») більше не створює нового суду; --zvesty зводить історію: такі записи — автоматично, перейменовані
суди — лише за переліком пар із позначкою «підтверджено: так»; попередні назви зберігаються в Навантаження_суди.csv
(колонка «попередні_назви»: «назва@останній період», через « | ») і переносяться при повному перезбиранні.
    python3 nav_build.py --zvesty <тека з довідником> [Перейменування_судів_за_Законом_4273-IX.csv]
Перелік пар лежить поруч зі скриптом: 106 пар із додатка до Закону № 1402-VIII у редакції від 25.04.2025; якщо нової
назви в довіднику ще немає (дані суду обриваються раніше), суд перейменовується на місці, щоб знаходився за новою назвою.

1.4 (28.11.2026): 2020 і 2021 роки — з розпізнаних сканів листів ДСА (Навантаження_2020-2021_скани.csv поруч зі скриптом;
джерело «ocr:<код>» у PERIODS). Судді — ті, що здійснювали правосуддя у звітному періоді; нормативного часу й суддів за
нормативами в таблицях тих років немає.
1.5 (29.11.2026): додаткові колонки Навантаження_суди.csv (код_ЄДРПОУ з edr_sudy.py kody) зберігаються під час --append,
--zvesty, --ocr і повного перезбирання (нові суди отримують порожнє значення — після дописування запустити edr_sudy.py kody).
    python3 nav_build.py --ocr <тека з довідником>       # дописати (замінити) 2020_4 і 2021_4 у наявний довідник
Повне перезбирання (архів ДСА «Навантаження на суддів» + таблиці rsu.gov.ua для 2022 р.,
І півріччя і року 2023, І кварталу 2024, де в архіві лише скани):
    python3 nav_build.py <тека_архіву_ДСА> <тека_rsu_csv> <тека_для_довідника>
Довідник — три файли: Навантаження_суди.csv (id, вид суду, регіон, назва), Навантаження_періоди.csv
(період, дата стану, джерело — лист ДСА) і Навантаження_дані.csv (сирі показники ДСА).
Дописати новий період з нового листа ДСА (xlsx у форматі 2024–2026):
    python3 nav_build.py --append <файл.xlsx> 2026_3 "9 місяців 2026 року" 9 30.09.2026 \\
        "інформація ДСА України (вх. ВРП № … від …)" <тека з довідником>
1.6 (13.12.2026): --posady — посади суддів за даними ВККСУ (набір data.gov.ua f37f5de5, «Інформація про кількість посад
суддів у судах, у тому числі вакантних») у Навантаження_посади.csv: без дати — найновіший файл набору (datagov.py),
з датою — файл «станом на» цю дату, або локальний xlsx. Рядки цієї дати замінюються; суди зіставляються за чинною і
попередніми назвами (норма запису як у --append); суди, яких у довіднику немає (ВС, ВАКС, ВСІВ, ще не утворені суди),
лише перелічуються. Нечислові значення («підсудність визначено іншому суду», «-») — у колонку «примітка».
--zvesty переносить на новий id і рядки посад (раніше посади зведеного суду губилися).
    python3 nav_build.py --posady <тека з довідником> [ДД.ММ.РРРР | файл.xlsx] [--perevirka]
З --perevirka нічого не записує: друкує розбіжності з рядками тієї самої дати, що вже є в довіднику.
Методика ДСА (перевірено): днів на суддю = нормативний час / (суддів з повноваженнями × 8);
середньомісячне надходження = надійшло / (місяців × 11/12) / суддів з повноваженнями.
"""
import csv, difflib, os, re, sys
import openpyxl

SECTIONS = ['Місцеві загальні суди', 'Апеляційні загальні суди', 'Окружні адміністративні суди',
            'Апеляційні адміністративні суди', 'Місцеві господарські суди', 'Апеляційні господарські суди']
RSU_KIND = {'mzs': 'Місцеві загальні суди', 'as': 'Апеляційні загальні суди',
            'oas': 'Окружні адміністративні суди', 'aas': 'Апеляційні адміністративні суди',
            'gs': 'Місцеві господарські суди', 'gas': 'Апеляційні господарські суди'}

# період: (код, назва, місяців, дата стану, джерело-файл / rsu-період, лист)
PERIODS = [
    ('2022_4', '2022 рік', 12, '31.12.2022', 'rsu:2022',
     'інформація ДСА України (вх. ВРП № 621/0/8-23 від 17.02.2023)'),
    ('2023_1', 'І квартал 2023 року', 3, '31.03.2023',
     '2023 рік/навантаження суддів за І квартал 2023 року/навантаження І квартал 2023.xlsx',
     'інформація ДСА України (вх. ВРП № 2876/0/8-23 від 18.05.2023)'),
    ('2023_2', 'І півріччя 2023 року', 6, '30.06.2023', 'rsu:2023_2',
     'лист ДСА України від 01.08.2023, вх. ВРП № 4031/0/8-23'),
    ('2023_3', '9 місяців 2023 року', 9, '30.09.2023',
     '2023 рік/навантаження суддів за 9 місяців 2023/навантаження 9 місяців в таблиці.xlsx',
     'лист ДСА України від 07.11.2023 № 15-13680/23'),
    ('2023_4', '2023 рік', 12, '31.12.2023', 'rsu:2023_4',
     'лист ДСА України від 23.01.2024 № 15-2403/24'),
    ('2024_1', 'І квартал 2024 року', 3, '31.03.2024', 'rsu:2024_1',
     'інформація ДСА України (вх. ВРП № 6142/0/8-24 від 24.04.2024)'),
    ('2024_2', 'І півріччя 2024 року', 6, '30.06.2024', '2024 рік/навантаження І півріччя 2024 таблиця.xlsx',
     'інформація ДСА України (вх. ВРП № 9698/0/8-24 від 19.07.2024)'),
    ('2024_3', '9 місяців 2024 року', 9, '30.09.2024',
     '2024 рік/навантаження за 9 міс 2024 р. оновлена лист 13552_0_8-24.xlsx',
     'інформація ДСА України (вх. ВРП № 13552/0/8-24 від 29.11.2024)'),
    ('2024_4', '2024 рік', 12, '31.12.2024', '2024 рік/навантаження за 2024 рік.xlsx',
     'інформація ДСА України (вх. ВРП № 985/0/8-25 від 28.01.2025)'),
    ('2025_1', 'І квартал 2025 року', 3, '31.03.2025', '2025 рік/навантаження за І квартал 2025.xlsx',
     'інформація ДСА України (вх. ВРП № 4264/0/8-25 від 25.04.2025)'),
    ('2025_2', 'І півріччя 2025 року', 6, '30.06.2025', '2025 рік/Навантаження І півріччя 2025.xlsx',
     'інформація ДСА України (вх. ВРП № 8058/0/8-25 від 23.07.2025)'),
    ('2025_3', '9 місяців 2025 року', 9, '30.09.2025', '2025 рік/навантаження за 9 місяців 2025 року.xlsx',
     'інформація ДСА України (вх. ВРП № 11376/1/8-25 від 03.11.2025)'),
    ('2025_4', '2025 рік', 12, '31.12.2025', '2025 рік/навантаження за 2025 рік.xlsx',
     'лист ДСА України від 29.01.2026 № 15-2131/26'),
    ('2026_1', 'І квартал 2026 року', 3, '31.03.2026', '2026 рік/навантаження за І квартал 2026 року.xlsx',
     'інформація ДСА України (вх. ВРП № 4244/1/8-26 від 01.05.2026)'),
    ('2026_2', 'І півріччя 2026 року', 6, '30.06.2026', '2026 рік/навантаження за І півріччя 2026.xlsx',
     'інформація ДСА України (вх. ВРП № 7801/0/8-26 від 23.07.2026)'),
    ('2026_3', '9 місяців 2026 року', 9, '30.09.2026', '2026 рік/навантаження за 9 місяців 2026 року.xlsx',
     'інформація ДСА України (вх. ВРП № 11930/0/8-26 від 27.10.2026)'),
    # 2020–2021 — останніми: id судів, створених раніше (на них посилається Навантаження_посади.csv), не змінюються
    ('2020_4', '2020 рік', 12, '31.12.2020', 'ocr:2020_4', 'лист ДСА України від 11.02.2021 № 1-2469/21'),
    ('2021_4', '2021 рік', 12, '31.12.2021', 'ocr:2021_4',
     'інформація ДСА України (вх. ВРП № 1636/0/8-22 від 18.02.2022)'),
]

REGION_RE = re.compile(r'(область|Автономна Республіка Крим|^м\. Київ$|^місто Київ$|Севастополь$)')


def num(v):
    if v is None or v == '':
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace('\xa0', '').replace(' ', '').replace(',', '.')
    try:
        return float(s)
    except ValueError:
        return None


def r1(x):
    return '' if x is None else (str(int(round(x))) if abs(x - round(x)) < 1e-9 else f'{x:.1f}')


def derived(m, inc, nh, act):
    """Методика ДСА (перевірено на 2024–2026): на місяць — надійшло / (місяців·11/12) / суддів
    з повноваженнями; днів — норм. год / (суддів з повноваженнями · 8)."""
    per_m = inc / (m * 11 / 12) / act if inc is not None and act else None
    days = nh / (act * 8) if nh is not None and act else None
    minus = nh / ((act - 1) * 8) if nh is not None and act and act > 1 else None
    plus = nh / ((act + 1) * 8) if nh is not None and act is not None else None
    return per_m, days, minus, plus


def region_of(name):
    m = re.search(r'([А-ЯІЇЄҐ][а-яіїєґ\'’-]+ської області|Автономної Республіки Крим|міста Києва|м\. Києва|'
                  r'міста Севастополя|м\. Севастополя)', name)
    if not m:
        return ''
    g = m.group(1)
    if 'Крим' in g:
        return 'Автономна Республіка Крим'
    if 'Києва' in g:
        return 'м. Київ'
    if 'Севастопол' in g:
        return 'м. Севастополь'
    return g.replace('ської області', 'ська область')


def from_xlsx(path, p):
    code, title, months, state, _, src = p
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    # знайти рядок з номерами колонок «А, 1, 2, ...»
    i0 = next(i for i, r in enumerate(rows) if r and r[0] == 'А')
    nums = {int(c): j for j, c in enumerate(rows[i0]) if isinstance(c, (int, float))}
    wide = 7 in nums and 15 in nums
    out, section, region = [], None, ''
    for r in rows[i0 + 1:]:
        if not r or r[0] is None:
            continue
        name = re.sub(r'\s+', ' ', str(r[0])).strip()
        if name in SECTIONS:
            section, region = name, ''
            continue
        if name.startswith(('Усього', 'Разом')) or section is None:
            if name.startswith('Разом'):
                break
            continue
        vals = [num(c) for c in r]
        if REGION_RE.search(name) and 'суд' not in name.lower():
            region = 'м. Київ' if name in ('м. Київ', 'місто Київ') else name
            continue
        inc, nh, vrp, act, norm = vals[1], vals[2], vals[3], vals[4], vals[5]
        if not inc and not act and not vrp:
            continue  # суди на тимчасово окупованих територіях / зі зміненою підсудністю
        per_m, days, minus, plus = derived(months, inc, nh, act)
        note = []
        if wide:   # формат 2024–2026: середньомісячне надходження — значення ДСА
            per_m = vals[nums[7]] if vals[nums[7]] is not None else per_m
        else:
            note.append('на місяць — розраховано за методикою ДСА')
        if 9 in nums and 13 in nums:   # 9 міс. 2023 і 2024–2026: дні — значення ДСА
            days = vals[nums[9]] if vals[nums[9]] is not None else days
            minus = vals[nums[10]] or None
            plus = vals[nums[13]] or None
        else:
            note.append('дні — розраховано за методикою ДСА')
        note = '; '.join(note)
        out.append({'період_код': code, 'період': title, 'стан_на': state, 'судді_станом_на': state,
                    'вид_суду': section,
                    'регіон': region if section == 'Місцеві загальні суди' else region_of(name),
                    'суд': name, 'надійшло': r1(inc), 'норм_год': r1(nh), 'суддів_ВРП': r1(vrp),
                    'суддів_з_повноваженнями': r1(act), 'суддів_за_нормативами': r1(norm),
                    'на_суддю_на_місяць': r1(per_m), 'днів_на_суддю': r1(days),
                    'днів_якщо_мінус_1_суддя': r1(minus), 'днів_якщо_плюс_1_суддя': r1(plus),
                    'джерело': src, 'примітка': note})
    return out


def from_rsu(rsu_dir, p):
    code, title, months, state, spec, src = p
    per = spec.split(':')[1]
    out, seen = [], set()
    for kind, section in RSU_KIND.items():
        f = os.path.join(rsu_dir, f'rsu_{kind}_{per}.csv')
        with open(f, encoding='utf-8') as fh:
            rd = csv.reader(fh)
            header = next(rd)
            hs = ' '.join(header)
            mm = re.search(r'з повноваженнями станом на (\d\d\.\d\d\.\d{4})', hs)
            jstate = mm.group(1) if mm else state
            for c in rd:
                h = dict(zip(header, c))
                g = lambda pref: next((num(v) for k, v in h.items() if k.startswith(pref)), None)
                inc = g('Надійшло')
                nh = g('Нормативний час')
                act = next((num(v) for k, v in h.items() if 'з повноваженнями' in k), None)
                vrp = next((num(v) for k, v in h.items() if 'рішення ВРП' in k or 'наказів ДСА' in k), None)
                norm = next((num(v) for k, v in h.items() if 'за нормативами' in k), None)
                if not inc and not act and not vrp:
                    continue
                per_m, days, minus, plus = derived(months, inc, nh, act)
                name = re.sub(r'\s+', ' ', c[1]).strip()
                if (section, name) in seen:
                    continue   # на сайті таблиця дублюється
                seen.add((section, name))
                out.append({'період_код': code, 'період': title, 'стан_на': state, 'судді_станом_на': jstate,
                            'вид_суду': section,
                            'регіон': ({'місто Київ': 'м. Київ'}.get(c[0], c[0]) if section == 'Місцеві загальні суди' else region_of(name)),
                            'суд': name, 'надійшло': r1(inc), 'норм_год': r1(nh), 'суддів_ВРП': r1(vrp),
                            'суддів_з_повноваженнями': r1(act), 'суддів_за_нормативами': r1(norm),
                            'на_суддю_на_місяць': r1(per_m), 'днів_на_суддю': r1(days),
                            'днів_якщо_мінус_1_суддя': r1(minus), 'днів_якщо_плюс_1_суддя': r1(plus),
                            'джерело': src,
                            'примітка': 'дані rsu.gov.ua; на місяць і днів — розраховано за методикою ДСА'})
    return out


OCR_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Навантаження_2020-2021_скани.csv')
OCR_NOTE = ('розпізнано зі скана листа ДСА (звірено арифметикою рядків і підсумками); судді — ті, що здійснювали '
            'правосуддя у звітному періоді; на місяць — надійшло / 12 / суддів (методика ДСА 2020–2021)')


def from_ocr(p, path=OCR_CSV):
    code, title, months, state, spec, src = p
    out = []
    with open(path, encoding='utf-8') as fh:
        for x in csv.DictReader(fh):
            if x['період'] != code:
                continue
            inc, act = num(x['надійшло']), num(x['здійснювали'])
            out.append({'період_код': code, 'період': title, 'стан_на': state, 'судді_станом_на': '',
                        'вид_суду': x['вид_суду'], 'регіон': x['регіон'], 'суд': x['суд'], 'надійшло': r1(inc),
                        'норм_год': '', 'суддів_ВРП': r1(num(x['визначено_ДСА'])), 'суддів_з_повноваженнями': r1(act),
                        'суддів_за_нормативами': '', 'на_суддю_на_місяць': x['на_суддю_на_місяць'],
                        'днів_на_суддю': '', 'днів_якщо_мінус_1_суддя': '', 'днів_якщо_плюс_1_суддя': '',
                        'джерело': src, 'примітка': OCR_NOTE})
    return out


def ocr_append(argv):
    if len(argv) != 1:
        sys.exit('python3 nav_build.py --ocr <тека з довідником>')
    d = argv[0]
    courts, periods, data = load_compact(d)
    known = {c['id'] for c in courts}
    for p in [p for p in PERIODS if p[4].startswith('ocr:')]:
        rows = from_ocr(p)
        data = [x for x in data if x['період'] != p[0]]
        periods = [x for x in periods if x['код'] != p[0]] + [
            {'код': p[0], 'період': p[1], 'місяців': p[2], 'стан_на': p[3], 'судді_станом_на': '',
             'джерело': p[5], 'примітка': OCR_NOTE}]
        add_rows(courts, data, rows)
        print(f'{p[0]}: {len(rows)} судів')
    periods.sort(key=lambda x: x['код'])
    save_compact(d, courts, periods, data)
    new = [c for c in courts if c['id'] not in known]
    print(f'Нових судів (немає в даних 2022–2026): {len(new)}')
    for c in new:
        print('  ', c['id'], c['суд'])


PERIOD_FIELDS = ['код', 'період', 'місяців', 'стан_на', 'судді_станом_на', 'джерело', 'примітка']
KIND_CODE = {k: str(i) for i, k in enumerate(SECTIONS, 1)}


def norm_name(s):
    """Ключ суду: однаковий для різних записів однієї назви. З 2024 р. ДСА пише районні суди в містах з областю
    («Саксаганський районний суд міста Кривого Рогу Дніпропетровської області»), раніше — без неї («… м. Кривого Рогу»)."""
    s = s.lower().replace('’', "'").replace('`', "'").replace('ʼ', "'")
    s = re.sub(r'\bм\.\s*', 'міста ', s)
    s = s.replace('міськийонний', 'міський')                     # описка в таблиці ДСА (Марганецький, 2022–2023)
    s = re.sub(r'\s+', ' ', s).strip()
    if ' суд міста ' in s:
        s = re.sub(r' [а-яіїєґ\'-]+ської області$', '', s)
    return s


def load_compact(d):
    def rd(n):
        p = os.path.join(d, n)
        if not os.path.exists(p):
            return []
        with open(p, encoding='utf-8') as fh:
            return list(csv.DictReader(fh))
    return rd('Навантаження_суди.csv'), rd('Навантаження_періоди.csv'), rd('Навантаження_дані.csv')


def save_compact(d, courts, periods, data):
    for c in courts:
        c.setdefault('попередні_назви', '')
    court_fields = ['id', 'вид', 'регіон', 'суд', 'попередні_назви']
    court_fields += [k for k in dict.fromkeys(k for c in courts for k in c) if k not in court_fields]  # 1.5: код_ЄДРПОУ тощо
    for name, fields, rows in [('Навантаження_суди.csv', court_fields, courts),
                               ('Навантаження_періоди.csv', PERIOD_FIELDS, periods),
                               ('Навантаження_дані.csv', ['період', 'id', 'надійшло', 'норм_год', 'ВРП',
                                                          'повн', 'норм'], data)]:
        with open(os.path.join(d, name), 'w', newline='', encoding='utf-8') as fh:
            w = csv.DictWriter(fh, fieldnames=fields, lineterminator='\n', restval='')
            w.writeheader(); w.writerows(rows)


def add_rows(courts, data, rows):
    idx = {(c['вид'], norm_name(c['суд'])): c for c in courts}
    for c in courts:                                          # стара назва в новій таблиці — той самий суд
        for x in (c.get('попередні_назви') or '').split(' | '):
            if x:
                idx.setdefault((c['вид'], norm_name(x.rsplit('@', 1)[0])), c)
    nxt = max([int(c['id']) for c in courts] or [0]) + 1
    for r in rows:
        key = (KIND_CODE[r['вид_суду']], norm_name(r['суд']))
        c = idx.get(key)
        if c is None:
            c = {'id': str(nxt), 'вид': key[0], 'регіон': r['регіон'], 'суд': r['суд'], 'попередні_назви': ''}
            nxt += 1; courts.append(c); idx[key] = c
        else:
            if norm_name(c['суд']) == key[1]:   # остання назва (з ДСА — «міста», а не «м.»); не повертати стару назву
                c['суд'] = r['суд']
            c['регіон'] = c['регіон'] or r['регіон']
        nh = r['норм_год']
        data.append({'період': r['період_код'], 'id': c['id'], 'надійшло': r['надійшло'],
                     'норм_год': str(int(round(float(nh)))) if nh else '', 'ВРП': r['суддів_ВРП'],
                     'повн': r['суддів_з_повноваженнями'], 'норм': r['суддів_за_нормативами']})


def merge(courts, data, old_id, new_id, record_name=True):
    """Історію суду old_id перенести до new_id. Повертає текст причини, якщо зводити не можна."""
    if old_id == new_id:
        return 'той самий суд'
    po = {x['період'] for x in data if x['id'] == old_id}
    pn = {x['період'] for x in data if x['id'] == new_id}
    if po & pn:
        return 'обидва суди мають дані за ' + ', '.join(sorted(po & pn)[:3]) + ' — це не перейменування'
    if po and pn and max(po) > min(pn):
        return f'стара назва має дані пізніше ({max(po)}), ніж з\'являється нова ({min(pn)})'
    co = next(c for c in courts if c['id'] == old_id)
    cn = next(c for c in courts if c['id'] == new_id)
    if co['вид'] != cn['вид']:
        return 'різний вид суду'
    prev = [x for x in (co.get('попередні_назви') or '').split(' | ') if x]
    if record_name and po:
        prev.append(f"{co['суд']}@{max(po)}")
    prev += [x for x in (cn.get('попередні_назви') or '').split(' | ') if x]
    cn['попередні_назви'] = ' | '.join(dict.fromkeys(prev))
    cn['регіон'] = cn['регіон'] or co['регіон']
    for x in data:
        if x['id'] == old_id:
            x['id'] = new_id
    courts.remove(co)
    MERGED.append((old_id, new_id))
    return None


MERGED = []   # 1.6: пари (старий id, новий id) зведених судів — для перенесення рядків посад


def merge_same_names(courts, data):
    """Записи однієї назви (різний запис «м.» / області, описка) — під один id, з останньою назвою."""
    last = {}
    for x in data:
        last[x['id']] = max(last.get(x['id'], ''), x['період'])
    groups = {}
    for c in courts:
        groups.setdefault((c['вид'], norm_name(c['суд'])), []).append(c)
    done = []
    for cs in groups.values():
        if len(cs) < 2:
            continue
        cs = sorted(cs, key=lambda c: last.get(c['id'], ''))
        keep = cs[-1]
        for c in cs[:-1]:
            why = merge(courts, data, c['id'], keep['id'], record_name=False)
            done.append(f"{c['суд']} → {keep['суд']}" + (f' — НЕ зведено: {why}' if why else ''))
    return done


def read_pairs(path):
    """Пари з переліку кандидатів (CSV з «;»): лише рядки з «підтверджено» = так."""
    with open(path, encoding='utf-8-sig') as fh:
        rows = list(csv.DictReader(fh, delimiter=';'))
    if rows and 'підтверджено' not in rows[0]:
        sys.exit(f'У {path} немає колонки «підтверджено»: зводяться лише пари, які ви позначили «так».')
    return [(r['стара назва'].strip(), r['нова назва'].strip()) for r in rows
            if (r.get('підтверджено') or '').strip().lower() in ('так', 'yes', '+')]


def apply_renames(courts, data, pairs):
    out = []
    for old, new in pairs:
        by = {norm_name(c['суд']): c for c in courts}
        co, cn = by.get(norm_name(old)), by.get(norm_name(new))
        if not co and cn and any(norm_name(x.rsplit('@', 1)[0]) == norm_name(old)
                                 for x in (cn.get('попередні_назви') or '').split(' | ') if x):
            out.append(f'{old} → {new} — уже зведено')
            continue
        if co and not cn:          # нової назви в довіднику ще немає (дані суду обриваються до перейменування):
            last = max((x['період'] for x in data if x['id'] == co['id']), default='')   # перейменувати на місці, id той самий
            prev = [x for x in (co.get('попередні_назви') or '').split(' | ') if x]
            if last:
                prev.append(f"{co['суд']}@{last}")
            co['попередні_назви'] = ' | '.join(dict.fromkeys(prev))
            co['суд'] = new
            out.append(f'{old} → {new} — перейменовано на місці (нової назви в довіднику не було)')
            continue
        if not co or not cn:
            out.append(f'{old} → {new} — НЕ зведено: ' + ('немає старої назви' if not co else 'немає нової назви'))
            continue
        why = merge(courts, data, co['id'], cn['id'])
        out.append(f'{old} → {new}' + (f' — НЕ зведено: {why}' if why else ''))
    return out


def zvesty(argv):
    if len(argv) not in (1, 2):
        sys.exit('python3 nav_build.py --zvesty <тека з довідником> [пари.csv]')
    d = argv[0]
    courts, periods, data = load_compact(d)
    n0 = len(courts)
    MERGED.clear()
    lines = merge_same_names(courts, data)
    if len(argv) == 2:
        lines += apply_renames(courts, data, read_pairs(argv[1]))
    trace = list(MERGED)                                 # 1.6: старий id → новий (для посад)
    save_compact(d, courts, periods, data)
    posady = load_posady(d)
    if trace and posady:
        to = dict(trace)
        for x in posady:
            while x['id'] in to:
                x['id'] = to[x['id']]
        dup = {}
        for x in posady:                                  # той самий суд і дата двічі — лишається запис новішої назви
            dup[(x['стан_на'], x['id'])] = x
        save_posady(d, list(dup.values()))
        print(f'Посади ВККСУ: перенесено на новий id рядки {len(trace)} зведених суд(ів)')
    print(f'Судів: {n0} → {len(courts)}')
    for x in lines:
        print('  ' + x)


# ---- 1.6: посади суддів за даними ВККСУ ----
POSADY_CSV = 'Навантаження_посади.csv'
POSADY_FIELDS = ['стан_на', 'id', 'гранична', 'призначено', 'вакантні', 'триває_добір', 'примітка']
POSADY_NABIR = 'f37f5de5-8892-4525-808f-ff3a9475efe2'
POSADY_POZA = ('не розпочав роботу', 'не визначено', 'припинено роботу')   # суди поза довідником ДСА — не перелічувати
POSADY_ARKUSHI = ('МС', 'АС')          # місцеві й апеляційні суди; ВСС і ВС у довіднику ДСА немає


def load_posady(d):
    p = os.path.join(d, POSADY_CSV)
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def _dkey(s):
    dd, mm, yy = s.split('.')
    return yy + mm + dd


def save_posady(d, rows):
    rows = sorted(rows, key=lambda x: (_dkey(x['стан_на']), int(x['id']) if x['id'].isdigit() else 10 ** 9))
    with open(os.path.join(d, POSADY_CSV), 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=POSADY_FIELDS, lineterminator='\n', restval='', extrasaction='ignore')
        w.writeheader(); w.writerows(rows)


def posady_from_xlsx(path):
    """(дата «станом на», [(аркуш, назва суду, гранична, призначено, вакантні, триває, примітка)], [пропущені аркуші])."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out, stan, skipped = [], None, []
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        for r in rows[:3]:
            m = re.search(r'СТАНОМ НА\s+(\d{2}\.\d{2}\.\d{4})', ' '.join(str(x) for x in r if x), re.I)
            if m:
                stan = stan or m.group(1)
        if ws.title.strip() not in POSADY_ARKUSHI:
            skipped.append(ws.title.strip())
            continue
        hdr = next((i for i, r in enumerate(rows[:6]) if any(str(x or '').strip() == 'Гранична' for x in r)), None)
        if hdr is None:
            sys.exit(f'{path}: аркуш «{ws.title}» — немає рядка заголовка з «Гранична»; формат змінився')
        h = [re.sub(r'\s+', ' ', str(x or '')).strip().lower() for x in rows[hdr]]
        col = {k: next(i for i, x in enumerate(h) if x.startswith(k)) for k in ('гранична', 'призначено', 'вакантні', 'триває')}
        name_col = next(i for i, x in enumerate(rows[hdr - 1]) if 'найменування' in str(x or '').lower())
        for r in rows[hdr + 1:]:
            if not isinstance(r[0], (int, float)) or not r[name_col]:
                continue
            vals, notes = [], []
            for k in ('гранична', 'призначено', 'вакантні', 'триває'):
                v = r[col[k]] if col[k] < len(r) else None
                if isinstance(v, (int, float)):
                    vals.append(str(int(v)))
                else:
                    vals.append('')
                    t = re.sub(r'\s+', ' ', str(v or '')).strip()
                    if t and t not in ('-', '–', '—') and t not in notes:
                        notes.append(t)
            out.append((ws.title.strip(), re.sub(r'\s+', ' ', str(r[name_col])).strip(), *vals, '; '.join(notes)))
    if not stan:
        sys.exit(f'{path}: у заголовках аркушів немає «станом на ДД.ММ.РРРР»')
    return stan, out, skipped


def _posady_file(arg, tmp):
    """Локальний xlsx або файл набору ВККСУ з data.gov.ua (найновіший чи «станом на» дату)."""
    if arg and os.path.exists(arg):
        return arg, 'локальний файл'
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import datagov, urllib.request
    nabir = datagov.package_show(POSADY_NABIR)
    if arg:
        if not re.fullmatch(r'\d{2}\.\d{2}\.\d{4}', arg):
            sys.exit(f'«{arg}»: потрібна дата ДД.ММ.РРРР або шлях до xlsx')
        res = datagov.ostannii_resurs(nabir, re.escape(arg))
        if not res:
            sys.exit(f'У наборі {POSADY_NABIR} немає файлу станом на {arg}')
    else:
        res = datagov.ostannii_resurs(nabir, r'xlsx')
    path = os.path.join(tmp, 'posady.xlsx')
    req = urllib.request.Request(res['url'], headers={'User-Agent': datagov.UA})
    with urllib.request.urlopen(req, timeout=180) as r, open(path, 'wb') as fh:
        fh.write(r.read())
    return path, f"data.gov.ua, набір {POSADY_NABIR}: «{res.get('name')}» (змінено {(res.get('last_modified') or '')[:10]})"


def posady(argv):
    perevirka = '--perevirka' in argv
    argv = [a for a in argv if a != '--perevirka']
    if len(argv) not in (1, 2):
        sys.exit('python3 nav_build.py --posady <тека з довідником> [ДД.ММ.РРРР | файл.xlsx] [--perevirka]')
    import tempfile
    d = argv[0]
    courts = load_compact(d)[0]
    by = {}
    for c in courts:
        names = [c['суд']] + [x.rsplit('@', 1)[0] for x in (c.get('попередні_назви') or '').split(' | ') if x]
        for n in names:
            by.setdefault(norm_name(n), set()).add(c['id'])
    with tempfile.TemporaryDirectory() as tmp:
        path, src = _posady_file(argv[1] if len(argv) == 2 else None, tmp)
        stan, rows, skipped = posady_from_xlsx(path)
    new, nomatch, twice, fuzzy_hits = {}, [], [], []
    keys = list(by)
    for ark, name, g, pr, v, t, note in rows:
        ids = by.get(norm_name(name), set())
        if not ids and ' суд міста ' in norm_name(name):   # norm_name знімає лише «…ської області», а не «Донецької»
            ids = by.get(re.sub(r" [а-яіїєґ'-]+ої області$", '', norm_name(name)), set())
        if not ids and not any(x in note for x in POSADY_POZA):   # інший запис назви: «Ржищевський», «міста Чернівці»
            sc = sorted(((difflib.SequenceMatcher(None, norm_name(name), k).ratio(), k) for k in keys), reverse=True)
            if sc and sc[0][0] >= 0.95 and (len(sc) < 2 or sc[1][0] < sc[0][0] - 0.02) and len(by[sc[0][1]]) == 1:
                ids = by[sc[0][1]]
                fuzzy_hits.append((name, sc[0][1], round(sc[0][0], 3)))
        if len(ids) != 1:
            nomatch.append((ark, name, g, note, len(ids)))
            continue
        i = next(iter(ids))
        if i in new:
            twice.append(name)
            continue
        new[i] = {'стан_на': stan, 'id': i, 'гранична': g, 'призначено': pr, 'вакантні': v, 'триває_добір': t, 'примітка': note}
    old = load_posady(d)
    same_date = {x['id']: x for x in old if x['стан_на'] == stan}
    known = {c['id'] for c in courts}
    print(f'Посади ВККСУ станом на {stan} — {src}')
    print(f'  рядків у файлі (аркуші {", ".join(POSADY_ARKUSHI)}): {len(rows)}; зіставлено з довідником: {len(new)}'
          + (f'; пропущено аркуші: {", ".join(skipped)}' if skipped else ''))
    ne = [x for x in nomatch if x[4] == 0]
    started = [x for x in ne if not any(p in x[3] for p in POSADY_POZA)]
    poza = {p: sum(1 for x in ne if p in x[3]) for p in POSADY_POZA}
    print(f'  судів, яких у довіднику немає: {len(ne)} (' + ', '.join(f'«{p}» — {n}' for p, n in poza.items() if n)
          + f', інші — {len(started)})')
    for ark, name, g, note, _ in started:
        print(f'    {ark}: {name}' + (f' — {note}' if note else f' — гранична {g}'))
    for name, k, r in fuzzy_hits:
        print(f'  за схожістю назви ({r}): «{name}» → «{k}»')
    for ark, name, g, note, k in nomatch:
        if k > 1:
            print(f'  НЕОДНОЗНАЧНО ({k} id у довіднику): {name}')
    for name in twice:
        print(f'  ДВІЧІ у файлі (взято перший рядок): {name}')
    dsa_ids = known - set(new)
    print(f'  судів довідника без рядка у файлі: {len(dsa_ids)}' + (
        ': ' + '; '.join(sorted(c['суд'] for c in courts if c['id'] in dsa_ids)) if 0 < len(dsa_ids) <= 15 else ''))
    if same_date:
        def differs(a, b, k):                             # у листах ВККСУ 2023 р. колонки «триває» не було
            return a.get(k, '') != b[k] and not (k == 'триває_добір' and a.get(k, '') == '')
        diff = [(i, same_date[i], new[i]) for i in same_date if i in new and any(
            differs(same_date[i], new[i], k) for k in ('гранична', 'призначено', 'вакантні', 'триває_добір'))]
        only_old = [i for i in same_date if i not in new]
        print(f'  у довіднику вже є {len(same_date)} рядків цієї дати: розбіжностей зі файлом {len(diff)}, '
              f'немає у файлі {len(only_old)} (з них id, відсутні в довіднику судів: {sum(1 for i in only_old if i not in known)})')
        name = {c['id']: c['суд'] for c in courts}
        for i, a, b in diff[:20]:
            print(f'    {name.get(i, i)}: було {a["гранична"]}/{a["призначено"]}/{a["вакантні"]}/{a["триває_добір"]}, '
                  f'у файлі {b["гранична"]}/{b["призначено"]}/{b["вакантні"]}/{b["триває_добір"]}')
    if perevirka:
        print('  --perevirka: нічого не записано')
        return
    rest = [x for x in old if x['стан_на'] != stan]
    orphans = [x for x in rest if x['id'] not in known]   # id, яких немає в довіднику судів: рядки недосяжні для пошуку
    if orphans:
        print(f'  вилучено рядків інших дат з id, яких немає в довіднику судів: {len(orphans)} ('
              + ', '.join(f'{k} — {sum(1 for x in orphans if x["стан_на"] == k)}' for k in dict.fromkeys(x['стан_на'] for x in orphans)) + ')')
        rest = [x for x in rest if x['id'] in known]
    save_posady(d, rest + list(new.values()))
    print(f'  записано {len(new)} рядків станом на {stan}; усього в {POSADY_CSV}: {len(rest) + len(new)}')


def renames_of(courts):
    """Пари «стара назва → нова» з колонки попередні_назви (для повного перезбирання)."""
    out = []
    for c in courts:
        for x in (c.get('попередні_назви') or '').split(' | '):
            if x:
                out.append((x.rsplit('@', 1)[0], c['суд']))
    return out


def main():
    dsa_dir, rsu_dir, out_dir = sys.argv[1:4]
    old_courts = load_compact(out_dir)[0]                  # попередні назви, підтверджені раніше, не втрачати
    courts, periods, data = [], [], []
    for p in PERIODS:
        spec = p[4]
        rows = (from_rsu(rsu_dir, p) if spec.startswith('rsu:') else from_ocr(p) if spec.startswith('ocr:')
                else from_xlsx(os.path.join(dsa_dir, spec), p))
        print(p[0], len(rows))
        jst = rows[0]['судді_станом_на'] if rows else p[3]
        note = ('дані rsu.gov.ua (у теці ДСА — лише скан листа)' if spec.startswith('rsu:') else
                OCR_NOTE if spec.startswith('ocr:') else '')
        periods.append({'код': p[0], 'період': p[1], 'місяців': p[2], 'стан_на': p[3],
                        'судді_станом_на': jst, 'джерело': p[5], 'примітка': note})
        add_rows(courts, data, rows)
    for x in apply_renames(courts, data, renames_of(old_courts)):
        print('  перейменування:', x)
    extra = [k for k in dict.fromkeys(k for c in old_courts for k in c) if k not in ('id', 'вид', 'регіон', 'суд', 'попередні_назви')]
    old_by = {(c['вид'], norm_name(c['суд'])): c for c in old_courts}                      # 1.5: перенести код_ЄДРПОУ тощо
    for c in courts:
        o = old_by.get((c['вид'], norm_name(c['суд'])))
        for k in extra:
            c[k] = (o or {}).get(k, '')
    periods.sort(key=lambda x: x['код'])
    save_compact(out_dir, courts, periods, data)
    print('судів:', len(courts), 'рядків даних:', len(data))


def append(argv):
    """Дописати новий період з таблиці ДСА (xlsx у форматі 2024–2026):
    python3 nav_build.py --append <файл.xlsx> <код 2026_3> "<9 місяців 2026 року>" <місяців 9>
        <стан_на 30.09.2026> "<джерело>" <тека з довідником>"""
    if len(argv) != 7:
        sys.exit('Потрібно 7 аргументів: <файл.xlsx> <код 2026_3> "<назва періоду>" <місяців> <стан_на ДД.ММ.РРРР> '
                 '"<джерело>" <тека з довідником>')
    xlsx, code, title, months, state, src, d = argv
    courts, periods, data = load_compact(d)
    rows = from_xlsx(xlsx, (code, title, int(months), state, xlsx, src))
    data = [x for x in data if x['період'] != code]
    known = {c['id'] for c in courts}
    prev = max((x['період'] for x in data if x['період'] < code), default=None)
    prev_ids = {x['id'] for x in data if x['період'] == prev}
    periods = [x for x in periods if x['код'] != code] + [
        {'код': code, 'період': title, 'місяців': months, 'стан_на': state, 'судді_станом_на': state,
         'джерело': src, 'примітка': ''}]
    periods.sort(key=lambda x: x['код'])
    add_rows(courts, data, rows)
    save_compact(d, courts, periods, data)
    print(f'{code}: дописано {len(rows)} судів; усього рядків {len(data)}')
    name = {c['id']: c['суд'] for c in courts}
    new = [c['суд'] for c in courts if c['id'] not in known]
    gone = sorted(name[i] for i in prev_ids - {x['id'] for x in data if x['період'] == code})
    if new:
        print(f'УВАГА: судів, яких раніше не було в довіднику (нова назва = новий id; якщо суд перейменовано, '
              f'його історія лишилася під старою назвою): {len(new)}\n  ' + '\n  '.join(new))
    if gone:
        print(f'УВАГА: були в {prev}, але немає в {code}: {len(gone)}\n  ' + '\n  '.join(gone))
    if code not in {p[0] for p in PERIODS}:                # 1.3
        print(f'УВАГА: періоду {code} немає в PERIODS у nav_build.py — допишіть рядок ({code!r}, {title!r}, {months}, '
              f'{state!r}, \'<шлях до xlsx у теці ДСА>\', {src!r}), інакше повне перезбирання його втратить.')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--append':
        append(sys.argv[2:])
    elif len(sys.argv) > 1 and sys.argv[1] == '--ocr':
        ocr_append(sys.argv[2:])
    elif len(sys.argv) > 1 and sys.argv[1] == '--zvesty':
        zvesty(sys.argv[2:])
    elif len(sys.argv) > 1 and sys.argv[1] == '--posady':
        posady(sys.argv[2:])
    else:
        main()
