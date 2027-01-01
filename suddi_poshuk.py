#!/usr/bin/env python3
"""Пошук судді у «Списку суддів» ВККСУ (суд призначення, стать, досьє) і перевірка статусу судді.

Автор: В'ячеслав Плескач. Версія 1.8.2 (01.01.2027): на початку року, доки ДСА не створила набору ЄДРСР за новий рік, останнє рішення
шукається за два попередні роки (раніше — зупинка). Версія 1.8.1 (24.12.2026; повний аудит 23.12.2026, № 25): порожній ПІБ чи запис без прізвища — пояснення, а
не traceback. Версія 1.8 (23.12.2026; реєстр пропозицій, № 352): останнє рішення в ЄДРСР знаходиться й тоді, коли
суддю записано без по батькові («Лариса ТРОФІМОВА» — так пишуть Черкаський, Чернігівський, частково Вінницький окружні
адміністративні суди); раніше — хибне «⚠ СТАТУС … рішень не знайдено». Такий запис враховується лише в суді призначення чи суді зі
скарги, якщо повне ім'я збігається й іншої особи з тими самими прізвищем та ім'ям у цьому суді за списком ВККСУ немає; інакше — окреме
попередження. ПІБ порівнює edrsr_vybirka.judge_riven, тож знаходяться й інші нестандартні записи реєстру (№ 343).
Версія 1.7 (13.12.2026): основне джерело — XLSX «Список суддів» ВККСУ на data.gov.ua
(набір 9338e3fb, найновіший файл — через datagov.py); PDF з vkksu.gov.ua — запасний: коли портал недоступний або
список на порталі старший за 10 днів і на сайті ВККСУ є новіший; якщо не відповідає ні те, ні інше — найновіша
локальна копія suddi_<дата>.csv з попередженням. Попередні списки для перевірки «зник зі списку» — з порталу.
Версія 1.6 (01.12.2026): якщо бракує edrsr_vybirka.py — зрозуміла підказка (get.sh з дозволеним sha256) замість ImportError. Версія 1.5 (25.11.2026): суди порівнюються за словами назви (місто й область мають збігатися) —
раніше «Індустріальний районний суд міста Дніпра» і «…міста Харкова» вважалися одним судом; серед тезок із тими самими
ініціалами береться суддя суду зі скарги; попередження, якщо vkksu.gov.ua недоступний або список старший за 10 днів;
порожній чи обірваний розбір PDF не кешується; «Верховний Суд» і ВАКС мають свій вид суду; суд зі скарги розпізнається в
родовому, давальному (і «…ому суду»), місцевому й орудному відмінках («Печерського районного суду м. Києва»). 1.4 (18.11.2026): статус судді в ЄДРСР знаходить і за записом «В.І. Бевза»
(ініціали перед прізвищем) — раніше такий суддя давав хибне «⚠ СТАТУС». 1.3 (17.11.2026): суддю шукає за будь-яким написанням ПІБ у скарзі (порядок слів,
ініціали, відмінок, російське написання, описки, частина подвійного прізвища, лише прізвище) і за судом, якщо прізвище
не збігається; рядки «ПІБ за списком ВККСУ» і «✓ / ⚠ ПІБ». 1.2 (14–15.11.2026): сумісність з edrsr_vybirka.py 3.0,
статус, коли рішення знайдено лише в іншому суді.

Використання:
    python3 suddi_poshuk.py "Прізвище [І.Б. | Ім'я По батькові]" ["суд, указаний у скарзі / рішенні"]
        [--url URL] [--pdf] [--bez-edrsr] [--dni 60]
Приклади:
    python3 suddi_poshuk.py "Свіягіна І.М." "Дніпровський апеляційний суд"
    python3 suddi_poshuk.py "Шевчук Юлія Валеріївна" --bez-edrsr
    python3 suddi_poshuk.py "судді Свиягиной И.Н." "Дніпровський апеляційний суд"   # будь-яке написання зі скарги

Що робить (одним запуском):
0. ПІБ передається так, як його написав скаржник (без виправлень). Спершу — точний збіг; якщо його немає —
   нечіткий: інший порядок слів, ініціали замість імені, непрямий відмінок («Свіягіної І.М.»), російське написання
   («Свиягина»), описка, одна частина подвійного прізвища; а якщо вказано суд — особи цього суду з тим самим
   ім'ям та по батькові (можлива зміна прізвища). Підсумок: «ПІБ за списком ВККСУ: …» і рядок «✓ ПІБ» (збіг) або
   «⚠ ПІБ» (написання в скарзі інше / кілька кандидатів / не знайдено) — у висновку ПІБ і суд лише за списком.
1. Знаходить найсвіжіший «Список суддів» ВККСУ: XLSX на data.gov.ua (набір 9338e3fb); PDF з vkksu.gov.ua
   (spysok_suddiv_na_ДД.ММ.РРРР.pdf; перебирає дати назад від сьогодні, до 120 днів, а за наявності списку на
   порталі — лише новіші за нього) — коли портал недоступний або його список старший за 10 днів. Шукає суддю:
   суд призначення, стать, досьє. Якщо суд зі скарги інший, але
   особу знайдено в суді того самого виду, — ймовірне відрядження (у рішеннях і скаргах воно не зазначається).
2. СТАТУС СУДДІ:
   - якщо в найсвіжішому списку судді немає — шукає в попередніх списках і повідомляє, з якого списку суддя зник;
   - дата останнього рішення судді в ЄДРСР (набір data.gov.ua поточного року, а якщо там нічого — і попереднього).
     Використовує edrsr_vybirka.py (має лежати поруч) і його кеш ~/.cache/edrsr — спільний з усіма вибірками ЄДРСР.
     Якщо остання дата давніша за --dni днів (типово 60) — попередження.
   Підсумковий рядок «⚠ СТАТУС: …» означає, що суддя міг бути звільнений (або тривало не здійснює правосуддя:
   відпустка, відсторонення, мобілізація, закінчення строку повноважень) — це треба перевірити до розгляду скарги.
   Рядок «✓ СТАТУС: …» — підстав для такого припущення немає.

Списки кешуються у suddi_<дата>.csv поруч зі скриптом (той самий формат для XLSX і PDF); перелік PDF, знайдених
перебором, — у suddi_spysky_<сьогодні>_<днів>.txt.
--url — конкретний список (посилання на XLSX порталу або PDF vkksu.gov.ua); --pdf — не брати портал.
"""
import argparse, csv, datetime as dt, difflib, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

URL_TPL = 'https://vkksu.gov.ua/sites/default/files/field/pdf/spysok_suddiv_na_{}.pdf'
NABIR = '9338e3fb-41a1-486d-a9b1-c49a0a4f7e4a'          # «Список суддів» ВККСУ на data.gov.ua
SVIZHIST = 10                                            # днів: старіший список на порталі — шукати новіший PDF
HERE = os.path.dirname(os.path.abspath(__file__))
FIELDS = ['n', 'dosie', 'pib', 'stat', 'sud']


def _d(s):
    return dt.datetime.strptime(s, '%d.%m.%Y').date()


def norm(s):
    s = s.lower().replace('’', "'").replace('`', "'").replace('ʼ', "'")
    return re.sub(r'\s+', ' ', s).strip()


def _check(rows, what):
    nums = [int(r['n']) for r in rows]
    if len(rows) < 1000 or nums != list(range(1, len(rows) + 1)):   # формат змінився — не кешувати хибний розбір
        raise IOError(f'список ВККСУ {what} розібрано неповно ({len(rows)} рядків, останній № {nums[-1] if nums else "—"}) — '
                      'перевірте файл вручну; розбір потребує оновлення')


def _save(rows, cache):
    with open(cache, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader(); w.writerows(rows)


def load(date, url, kind='pdf'):
    """(рядки, файл кешу). kind: xlsx (data.gov.ua), pdf (vkksu.gov.ua), cache (лише локальна копія)."""
    cache = os.path.join(HERE, f'suddi_{date}.csv')
    if os.path.exists(cache):
        with open(cache, encoding='utf-8') as f:
            return list(csv.DictReader(f)), cache
    if kind == 'xlsx':
        return load_xlsx(date, url, cache)
    if kind != 'pdf':
        raise IOError(f'немає локальної копії {os.path.basename(cache)}')
    pdf = cache[:-4] + '.pdf'
    if subprocess.run(['curl', '-sS', '-f', '-m', '180', '-o', pdf, url]).returncode:
        raise IOError(f'не вдалося завантажити список ВККСУ: {url}')
    txt = subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, check=True).stdout.decode()
    rows = []
    pat = re.compile(r"^\s*(\d+)\s+(\d{5})\s+(.+?)\s{2,}([ЖЧ])\s{2,}(.+?)\s*$")
    last = None
    for line in txt.splitlines():
        m = pat.match(line)
        if m:
            last = {'n': m[1], 'dosie': m[2], 'pib': m[3].strip(), 'stat': m[4], 'sud': m[5].strip()}
            rows.append(last)
        elif last and line.strip() and line.startswith(' ' * 60) and not re.search(r'СПИСОК|досьє|Найменування', line):
            last['sud'] += ' ' + line.strip()   # перенесена назва суду
    os.remove(pdf)
    _check(rows, url)
    _save(rows, cache)
    return rows, cache


def load_xlsx(date, url, cache):
    """XLSX «Список суддів» з data.gov.ua: № з/п, номер досьє, ПІБ, стать, суд (заголовки шукаються за назвами)."""
    import tempfile, urllib.request
    try:
        import openpyxl
    except ImportError:
        raise IOError('немає openpyxl — встановіть: bash get.sh')
    sys.path.insert(0, HERE)
    import datagov
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'suddi.xlsx')
        req = urllib.request.Request(url, headers={'User-Agent': datagov.UA})
        try:
            with urllib.request.urlopen(req, timeout=180) as r, open(path, 'wb') as fh:
                fh.write(r.read())
        except Exception as e:
            raise IOError(f'не вдалося завантажити список ВККСУ з data.gov.ua: {e}')
        ws = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
        rows, col, stan = [], None, None
        for r in ws.iter_rows(max_col=8, values_only=True):
            cells = [re.sub(r'\s+', ' ', str(x)).strip() if x is not None else '' for x in r]
            if col is None:
                m = re.search(r'СТАНОМ НА\s+(\d{2}\.\d{2}\.\d{4})', ' '.join(cells), re.I)
                stan = stan or (m and m.group(1))
                low = [c.lower() for c in cells]
                if any(c.startswith('номер досьє') for c in low):
                    col = {k: next(i for i, c in enumerate(low) if c.startswith(p)) for k, p in
                           (('n', '№'), ('dosie', 'номер досьє'), ('pib', 'прізвище'), ('stat', 'стать'), ('sud', 'найменування суду'))}
                continue
            if not cells[col['n']].replace('.0', '').isdigit() or not cells[col['pib']]:
                continue
            d = cells[col['dosie']].replace('.0', '')
            rows.append({'n': cells[col['n']].replace('.0', ''), 'dosie': d.zfill(5) if d.isdigit() else d,
                         'pib': cells[col['pib']], 'stat': cells[col['stat']].upper()[:1], 'sud': cells[col['sud']]})
    if col is None:
        raise IOError(f'у XLSX {url} немає рядка заголовка «Номер досьє» — формат змінився')
    if stan and stan != date:
        raise IOError(f'у назві ресурсу — список на {date}, а в самому файлі — «станом на {stan}»; перевірте набір вручну')
    _check(rows, url)
    _save(rows, cache)
    return rows, cache


PORTAL_FAILED = False


def portal_lists():
    """[(дата, посилання XLSX)] набору ВККСУ на data.gov.ua від найновішого; [] і PORTAL_FAILED, якщо портал недоступний."""
    global PORTAL_FAILED
    sys.path.insert(0, HERE)
    try:
        import datagov
        nabir = datagov.package_show(NABIR)
    except Exception as e:            # RuntimeError порталу, відсутній datagov.py
        PORTAL_FAILED = str(e) or type(e).__name__
        return []
    best = {}
    for r in nabir.get('resources') or []:
        if 'xls' not in ((r.get('format') or '') + (r.get('url') or '')).lower():
            continue
        m = re.search(r'(\d{2})\.(\d{2})\.(\d{4})', r.get('name') or '') or \
            re.search(r'(\d{2})-(\d{2})-(\d{4})\.xlsx', r.get('url') or '')
        try:
            date = _d(f'{m[1]}.{m[2]}.{m[3]}').strftime('%d.%m.%Y')
        except (TypeError, ValueError):
            continue
        k = r.get('last_modified') or r.get('created') or ''
        if date not in best or k > best[date][0]:      # кілька файлів на одну дату — найновіший
            best[date] = (k, r['url'])
    return sorted(((d, u) for d, (k, u) in best.items()), key=lambda x: _d(x[0]), reverse=True)


def local_lists():
    """Дати локальних копій suddi_<дата>.csv (від найновішої) — останній запасний варіант."""
    out = [m[1] for f in os.listdir(HERE) if (m := re.fullmatch(r'suddi_(\d{2}\.\d{2}\.\d{4})\.csv', f))]
    return sorted(out, key=_d, reverse=True)


def available(pdf_only=False):
    """[(дата, посилання, вид)] від найновішого списку і примітки для звіту.
    Портал — основне джерело; PDF vkksu.gov.ua — якщо портал недоступний або його список старший за SVIZHIST днів."""
    today, notes = dt.date.today(), []
    px = [] if pdf_only else portal_lists()
    entries = {d: (u, 'xlsx') for d, u in px}
    newest = _d(px[0][0]) if px else None
    if not px or (today - newest).days > SVIZHIST:
        days = (today - newest).days - 1 if newest else 120
        pdfs = lists_available(days) if days >= 0 else []
        newer = [d for d in pdfs if not newest or _d(d) > newest]
        for d in pdfs:
            entries.setdefault(d, (URL_TPL.format(d), 'pdf'))
        if PORTAL_FAILED and pdfs:
            notes.append(f'⚠ СПИСОК: data.gov.ua не відповів ({PORTAL_FAILED}) — список узято з vkksu.gov.ua (запасне джерело).')
        elif PORTAL_FAILED:
            notes.append(f'⚠ СПИСОК: data.gov.ua не відповів ({PORTAL_FAILED}); vkksu.gov.ua — теж.')
        if px and newer:
            notes.append(f'ℹ СПИСОК: на порталі найновіший список — від {px[0][0]}, на vkksu.gov.ua є новіший (PDF від '
                         f'{newer[0]}) — узято його (запасне джерело).')
    loc = local_lists()
    if not entries and loc:
        notes.append(f'⚠ СПИСОК: ні data.gov.ua, ні vkksu.gov.ua не відповіли — узято локальну копію списку на {loc[0]}; '
                     'новіші списки могли вийти. Зазначити це у звіті.')
    newest = max((_d(d) for d in entries), default=None)
    for d in loc:                                     # локальні копії (зокрема проміжні PDF) — для перевірки «зник зі списку»
        if newest is None or _d(d) < newest:
            entries.setdefault(d, (os.path.join(HERE, f'suddi_{d}.csv'), 'cache'))
    return sorted(((d, u, k) for d, (u, k) in entries.items()), key=lambda x: _d(x[0]), reverse=True), notes


def lists_available(days=120):
    """Дати опублікованих PDF-списків ВККСУ за останні days днів (від найновішої). Результат кешується на добу."""
    today = dt.date.today()
    cf = os.path.join(HERE, f'suddi_spysky_{today:%Y%m%d}_{days}.txt')
    if os.path.exists(cf):
        return open(cf).read().split()
    for old in os.listdir(HERE):                       # переліки попередніх днів більше не потрібні
        if re.fullmatch(r'suddi_spysky_\d{8}(_\d+)?\.txt', old) and not old.startswith(f'suddi_spysky_{today:%Y%m%d}'):
            os.remove(os.path.join(HERE, old))
    dates = [(today - dt.timedelta(d)).strftime('%d.%m.%Y') for d in range(days + 1)]

    def ok(d):
        r = subprocess.run(['curl', '-sS', '-I', '-m', '20', '-o', '/dev/null', '-w', '%{http_code}', URL_TPL.format(d)],
                           capture_output=True, text=True)
        return d if r.stdout.strip() == '200' else None
    with ThreadPoolExecutor(16) as ex:
        found = [d for d in ex.map(ok, dates) if d]
    found.sort(key=_d, reverse=True)
    if found:                                          # порожній перебір (сайт недоступний) не кешуємо
        open(cf, 'w').write('\n'.join(found))
    return found


# відмінки слова «суд» і закінчення прикметників перед ним: «Печерського районного суду» / «Печерському районному суді» /
# «Печерським районним судом» → «Печерський районний суд» (у скарзі суд майже завжди не в називному відмінку)
CASES_SUD = {'суду': ('ого', 'ому'), 'суді': ('ому',), 'судові': ('ому',), 'судом': ('им',),
             'палати': ('ої',), 'палаті': ('ій',), 'палатою': ('ою',)}
NOM_END = {'ого': 'ий', 'ому': 'ий', 'им': 'ий', 'ої': 'а', 'ій': 'а', 'ою': 'а'}


def nominative(s):
    """Назва суду в називному відмінку: змінюються лише «суд» / «палата» і прикметники перед ними; місто й область
    («міста Києва», «Миколаївської області») стоять у родовому в будь-якому відмінку назви — їх не чіпаємо."""
    w = s.split()
    for i, x in enumerate(w):
        ends = CASES_SUD.get(x)
        if not ends:
            continue
        w[i] = 'суд' if x.startswith('суд') else 'палата'
        j = i - 1
        while j >= 0 and any(w[j].endswith(e) for e in ends) and len(w[j]) > 4:
            e = next(e for e in ends if w[j].endswith(e))
            w[j] = w[j][:-len(e)] + NOM_END[e]
            j -= 1
    return ' '.join(w)


def kind(sud):
    s = nominative(norm(sud))
    for k, keys in [('Верховний Суд', ['верховного суду', 'верховний суд', 'касаційний', 'велика палата']),
                    ('апеляційний адміністративний', ['апеляційний адміністративний']),
                    ('апеляційний господарський', ['апеляційний господарський']),
                    ('окружний адміністративний', ['окружний адміністративний']),
                    ('господарський', ['господарський суд']),
                    ('апеляційний', ['апеляційний суд']),
                    ('вищий спеціалізований', ['вищий антикорупційний', 'вищого антикорупційного', 'вищий суд з питань']),
                    ('місцевий загальний', ['районний', 'міськрайонний', 'міський суд'])]:
        if any(x in s for x in keys):
            return k
    return 'інший'


def parse_query(query):
    q = norm(query).replace('.', '. ').split()
    return q[0], [x.strip('.') for x in q[1:] if x.strip('.')]


def name_ok(pib, surname, rest):
    p = norm(pib).replace('.', '. ').split()
    p = [x.strip('.') for x in p if x.strip('.')]
    if p and p[0] != surname and p[-1] == surname:
        p = [p[-1]] + p[:-1]          # ЄДРСР інколи пише «В.І. Бевза» (ініціали перед прізвищем)
    if not p or p[0] != surname:
        return False
    for i, part in enumerate(rest[:2]):
        if i + 1 >= len(p) or not (p[i + 1].startswith(part) or part.startswith(p[i + 1])):
            return False
    return True


def match(rows, query):
    s, rest = parse_query(query)
    return [r for r in rows if name_ok(r['pib'], s, rest)]


# ---- нечіткий пошук (версія 1.3): ПІБ так, як його написав скаржник ----
SLUZHBOVI = {'суддя', 'судді', 'суддею', 'суддю', 'суддів', 'суддям', 'суддями', 'головуючий', 'головуюча',
             'головуючого', 'головуючої', 'головуючим', 'головуючою', 'доповідач', 'доповідача', 'доповідачем',
             'гр', 'громадянина', 'громадянки', 'пан', 'пані', 'та', 'щодо', 'стосовно',
             'на', 'дії', 'дій', 'скарга', 'суддей', 'судья', 'судьи', 'судьей', 'судью'}
RU_UK = str.maketrans({'ы': 'и', 'э': 'е', 'ё': 'е', 'ъ': "'"})


def key(w):
    """Ключ для порівняння без урахування українського / російського написання: є→е, ї→і, и→і, ґ→г, без апострофа."""
    w = norm(w).translate(RU_UK)
    w = w.replace('є', 'е').replace('ї', 'і').replace('и', 'і').replace('ґ', 'г').replace("'", '')
    return re.sub(r'[^a-zа-яі-]', '', w)


def tokens(query):
    q = norm(query).replace('.', '. ').replace(',', ' ').replace('«', ' ').replace('»', ' ').replace('"', ' ')
    out = []
    for t in q.split():
        t = t.strip('.()')
        if t and key(t) and t not in SLUZHBOVI:
            out.append(t)
    return out


def word_sim(q, part):
    """Схожість слова зі скарги з частиною ПІБ у списку (1.0 — точно; ~0.9 — відмінок / написання; далі — описки)."""
    if norm(q) == norm(part):
        return 1.0
    a, b = key(q), key(part)
    if not a or not b:
        return 0.0
    if a == b:
        return 0.95
    pre = len(os.path.commonprefix([a, b]))
    if pre >= 3 and pre >= len(b) - 2 and pre >= len(a) - 3:   # відмінкові закінчення: Свіягіної / Свіягіна, Ткача / Ткач
        return 0.9
    return difflib.SequenceMatcher(None, a, b).ratio()


def surname_sim(q, surname):
    best = word_sim(q, surname)
    if '-' in surname:   # подвійне прізвище: у скарзі часто лише одна частина
        best = max([best] + [0.88 * word_sim(q, x) for x in surname.split('-') if x])
    return best


def parts(pib):
    p = [x.strip('.') for x in norm(pib).replace('.', '. ').split() if x.strip('.')]
    return (p + ['', '', ''])[:3] if p else ['', '', '']


def given_sim(toks, name, patr):
    """Ім'я та по батькові: ініціали чи повні слова в порядку «ім'я, по батькові» (будь-яка форма, відмінок)."""
    sims = []
    for t, part in zip(toks, [name, patr]):
        if not part:
            return 0.0
        if len(key(t)) == 1:
            sims.append(1.0 if key(part).startswith(key(t)) else 0.0)
        else:
            sims.append(word_sim(t, part))
    if len(toks) > 2:
        sims.append(0.0)
    return min(sims) if sims else 1.0


def fuzzy(rows, query, sud=None, porig=0.8):
    """[(оцінка, рядок, причина)] за спаданням оцінки. Прізвище — будь-яке слово запиту (не ініціал)."""
    toks = tokens(query)
    words = [i for i, t in enumerate(toks) if len(key(t)) > 1]
    out = {}
    for r in rows:
        sur, name, patr = parts(r['pib'])
        best = None
        for i in words:
            ss = surname_sim(toks[i], sur)
            if ss < porig:
                continue
            g = given_sim([t for j, t in enumerate(toks) if j != i], name, patr)
            if g < porig:
                continue
            sc = min(ss, g)
            if best is None or sc > best[0]:
                best = (sc, 'збіг ПІБ' if sc == 1.0 else 'інше написання ПІБ (відмінок, порядок слів, описка, мова)')
        if best:
            out[r['dosie'] + r['sud']] = (best[0], r, best[1])
    if sud:   # прізвище не збігається, але в суді зі скарги є особа з тим самим ім'ям та по батькові
        for r in rows:
            if not same_court(sud, r['sud']):
                continue
            sur, name, patr = parts(r['pib'])
            for i in words:
                rest = [t for j, t in enumerate(toks) if j != i]
                if len(rest) >= 2 and all(len(key(t)) > 1 for t in rest[:2]) and given_sim(rest, name, patr) >= 0.9:
                    k = r['dosie'] + r['sud']
                    if k not in out:
                        out[k] = (0.7, r, 'у суді зі скарги — те саме ім\'я та по батькові, інше прізвище (зміна прізвища?)')
            if not words or len(toks) == 2 and len(words) == 2:   # прізвища в скарзі немає («Наталія Сергіївна»)
                if len(toks) >= 2 and given_sim(toks[:2], name, patr) >= 0.9:
                    out.setdefault(r['dosie'] + r['sud'], (0.7, r, 'у скарзі немає прізвища; ім\'я та по батькові збігаються'))
    if not out:   # останній рівень: збігається лише прізвище (ініціали інші — описка, російські ініціали «А.» замість «О.»)
        for r in rows:
            sur = parts(r['pib'])[0]
            if any(surname_sim(toks[i], sur) >= 0.9 for i in words):
                out[r['dosie'] + r['sud']] = (0.6, r, 'збігається лише прізвище, ім\'я / по батькові інші')
    res = sorted(out.values(), key=lambda x: (-x[0], x[1]['pib']))
    if sud:   # спершу — суд зі скарги, потім суди того самого виду
        res.sort(key=lambda x: (not same_court(sud, x[1]['sud']), kind(x[1]['sud']) != kind(sud), -x[0]))
    return res


def find(rows, query, sud=None):
    """(знайдені рядки, примітка про ПІБ або None). Спершу точний пошук, потім нечіткий."""
    toks = tokens(query)
    exact = match(rows, ' '.join(toks)) if toks and len(key(toks[0])) > 1 else []
    if exact:
        if sud and len(exact) > 1:           # тезки з тими самими ініціалами: суддя суду зі скарги, якщо він там один
            here = [r for r in exact if same_court(sud, r['sud'])]
            if len(here) == 1:
                return here, None
        return exact, None
    fz = fuzzy(rows, query, sud)
    if not fz:
        return [], None
    full = [x for x in fz if x[0] == 1.0]   # точний збіг, лише інший порядок слів
    if full and (not sud or any(same_court(sud, x[1]['sud']) for x in full) or len(full) == 1):
        here = [x[1] for x in full if sud and same_court(sud, x[1]['sud'])]
        return here or [x[1] for x in full], None
    if sud:
        here = [x for x in fz if same_court(sud, x[1]['sud'])]
        if len(here) == 1:
            return [here[0][1]], here[0][2]
        if len(here) > 1:
            return [x[1] for x in here], 'кілька кандидатів у суді зі скарги'
    if sud and fz[0][0] < 0.7:   # лише прізвище: брати тільки суди того самого виду
        fz = [x for x in fz if kind(x[1]['sud']) == kind(sud)] or fz
    top = [x for x in fz if x[0] >= 0.85]
    if len(top) == 1:
        return [top[0][1]], top[0][2]
    return [x[1] for x in (top or fz)[:8]], 'кілька можливих кандидатів' if len(top or fz) > 1 else (top or fz)[0][2]


def court_key(s):
    s = norm(s).replace('"', '').replace('«', '').replace('»', '')
    s = re.sub(r'\bм\.\s*', 'міста ', s)
    s = re.sub(r'\bобл\.', 'області', s)
    return nominative(re.sub(r'\s+', ' ', re.sub(r'[^a-zа-яіїєґ\' -]', ' ', s)).strip())


def _court_words(s):
    w = [x for x in court_key(s).split() if x not in ('міста', 'місто', 'м')]
    while w and w[0] in ('у', 'в', 'до', 'з', 'із', 'зі', 'суддя', 'судді'):   # «у Печерському районному суді…»
        w = w[1:]
    return w


def _word_eq(x, y, first=False):
    """Слова назви суду: однакові, відмінок («Львова» / «Львів») або описка в одній-двох літерах («Шевченковський»)."""
    if x == y:
        return True
    pre = len(os.path.commonprefix([x, y]))
    if not first and pre >= 3 and pre >= min(len(x), len(y)) - 2 and abs(len(x) - len(y)) <= 2:
        return True
    return abs(len(x) - len(y)) <= 1 and x[0] == y[0] and difflib.SequenceMatcher(None, x, y).ratio() >= 0.9


def same_court(a, b):
    """Той самий суд: назви збігаються слово в слово (з поправкою на відмінок і описку), або коротша назва —
    початок довшої («Печерський», «Печерський районний суд»). Місто й область мають збігатися: «Індустріальний
    районний суд міста Дніпра» і «…міста Харкова» — різні суди (до 1.5 порівняння було за схожістю рядків)."""
    wa, wb = _court_words(a), _court_words(b)
    if not wa or not wb:
        return False
    if len(wa) == len(wb):
        return all(_word_eq(x, y, i == 0) for i, (x, y) in enumerate(zip(wa, wb)))
    short, long_ = (wa, wb) if len(wa) < len(wb) else (wb, wa)
    return all(_word_eq(x, y, i == 0) for i, (x, y) in enumerate(zip(short, long_)))   # коротша назва — початок довшої


def bez_batkovi(pib, zapys, ev):
    """Запис ЄДРСР без по батькові («Лариса ТРОФІМОВА», «Трофімова Лариса») для судді з повним ПІБ: прізвище й повне ім'я ті самі."""
    p, _ = ev.pidhotuvaty_pib(pib)
    z, _ = ev.pidhotuvaty_pib(zapys)
    if len(p) != 3 or len(z) != 2 or any(len(x) < 2 for x in p + z):
        return False
    return {x.lower() for x in z} == {p[0].lower(), p[1].lower()}


def edrsr_last(pib, sudy=()):
    """(збіги, збіги без по батькові, джерела): [(суддя, суд, остання дата, к-сть рішень)] за роком надходження — поточний, а якщо
    там нічого — попередній. sudy — суди судді: запис без по батькові береться лише з них (в іншому суді це може бути тезка).
    Працює з edrsr_vybirka.py 4.8.8+: year_dir() → тека з documents.parquet і довідниками CSV; ПІБ порівнює judge_riven."""
    sys.path.insert(0, HERE)
    if not os.path.exists(os.path.join(HERE, 'edrsr_vybirka.py')):
        sys.exit('Немає edrsr_vybirka.py поруч — отримайте його окремою командою: bash get.sh <дозволений sha256 edrsr.py> (у проєкті «СДІ» — п. 3 інструкції).')
    import edrsr_vybirka as ev
    if not hasattr(ev, 'year_dir') or not hasattr(ev, 'pidhotuvaty_pib'):
        sys.exit('edrsr_vybirka.py застарів (потрібна версія 4.8.8 або новіша). Запустіть окремою командою: bash get.sh <дозволений sha256 edrsr.py> (у проєкті «СДІ» — п. 3 інструкції).')
    duckdb = ev.need('duckdb')
    y = dt.date.today().year
    zapyt = parse_query(pib)
    povne = len(ev.pidhotuvaty_pib(pib)[0]) >= 2      # саме прізвище — будь-який збіг прізвища, як і раніше
    out, bez, used = [], [], []
    roky = [y, y - 1]
    if hasattr(ev, 'naboru_shche_nemaie') and ev.naboru_shche_nemaie(y):   # 1–5 січня: ДСА ще не створила набору за новий рік
        used.append(f'{y}: набору ЄДРСР ще немає')
        roky = [y - 1, y - 2]
    for year in roky:
        d, src = ev.year_dir(year)
        used.append(f'{year}: {src}')
        con = duckdb.connect()
        rows = con.execute(f"""SELECT x.judge, trim(coalesce(c.name, x.court_code)), max(substr(x.adjudication_date,1,10)), count(*)
            FROM read_parquet('{d}/documents.parquet') x LEFT JOIN {ev.rd(d, 'courts.csv')} c ON c.court_code = x.court_code
            WHERE x.judge IS NOT NULL GROUP BY 1, 2""").fetchall()
        for r in rows:
            riven = ev.judge_riven(pib, r[0])
            if riven in ev.SYLNI_PIB or riven and not povne or name_ok(r[0], *zapyt):   # name_ok — як у 1.7 («… Ахмед огли»)
                out.append(r)
            elif riven and bez_batkovi(pib, r[0], ev) and any(same_court(r[1], c) for c in sudy):
                bez.append(r)
        if out or bez:
            break
    return sorted(out, key=lambda r: r[2], reverse=True), sorted(bez, key=lambda r: r[2], reverse=True), used


def tezky(rows, osoba, sudy):
    """Інші особи списку ВККСУ з тими самими прізвищем та ім'ям у судах sudy: запис ЄДРСР без по батькові їх не розрізняє."""
    p = parts(osoba['pib'])
    return [r for r in rows if r['pib'] != osoba['pib'] and parts(r['pib'])[:2] == p[:2] and any(same_court(r['sud'], c) for c in sudy)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('pib')
    ap.add_argument('sud', nargs='?')
    ap.add_argument('--url', help='конкретний список ВККСУ: XLSX data.gov.ua або PDF vkksu.gov.ua (інакше — найсвіжіший)')
    ap.add_argument('--pdf', action='store_true', help='не брати портал data.gov.ua, лише PDF з vkksu.gov.ua')
    ap.add_argument('--bez-edrsr', action='store_true', help='не перевіряти дату останнього рішення в ЄДРСР')
    ap.add_argument('--dni', type=int, default=60, help='поріг «давно не ухвалює рішень», днів (типово 60)')
    ap.add_argument('--cache', help=argparse.SUPPRESS)   # сумісність з версією 1.1; кеш ЄДРСР — ~/.cache/edrsr
    a = ap.parse_args()
    if not any(len(re.sub(r"[^\w]|\d", '', t)) > 1 for t in re.split(r'[\s.]+', a.pib)):
        sys.exit(f'ПІБ «{a.pib}»: немає прізвища (потрібно «Прізвище І.Б.» або повне ПІБ).')

    if a.url:
        m = re.search(r'(\d{2})[.-](\d{2})[.-](\d{4})', a.url)
        if not m:
            sys.exit('⚠ СПИСОК: у --url немає дати списку (ДД.ММ.РРРР або ДД-ММ-РРРР).')
        lists, notes = [(f'{m[1]}.{m[2]}.{m[3]}', a.url, 'pdf' if a.url.lower().endswith('.pdf') else 'xlsx')], []
    else:
        lists, notes = available(a.pdf)
    if not lists:
        sys.exit('⚠ СПИСОК: жодного списку ВККСУ не знайдено (data.gov.ua і vkksu.gov.ua не відповіли, локальних копій '
                 'немає). Статус судді не перевірено — повторіть пізніше або передайте --url.')
    rows, cached = None, False
    for i, (date, url, kind_) in enumerate(lists[:3]):  # файл найновішого списку не відкрився — наступний, з попередженням
        cached = os.path.exists(os.path.join(HERE, f'suddi_{date}.csv'))
        try:
            rows, cache = load(date, url, kind_)
            break
        except (IOError, subprocess.CalledProcessError) as e:
            notes.append(f'⚠ СПИСОК: {e}.')
    if rows is None:
        sys.exit('\n'.join(notes) + '\n⚠ СПИСОК: Статус судді не перевірено — повторіть пізніше або передайте --url.')
    lists = lists[i:]
    date, url, kind_ = lists[0]
    for n in notes:
        print(n)
    age = (dt.date.today() - _d(date)).days
    if not a.url and age > SVIZHIST:
        print(f'⚠ СПИСОК: найсвіжіший опублікований список — від {date} ({age} дн. тому); зміни після цієї дати не враховано.')
    found, pib_note = find(rows, a.pib, a.sud)
    warn = []
    dzh = {'xlsx': 'data.gov.ua, XLSX', 'pdf': 'vkksu.gov.ua, PDF', 'cache': 'локальна копія'}[kind_]
    if cached and kind_ != 'cache':                    # список цієї дати вже розібрано раніше (з XLSX чи PDF — однаково)
        dzh += ', збережена копія'
    print(f'Список ВККСУ на {date}: {len(rows)} суддів ({dzh}; {os.path.basename(cache)})')
    print(f'ПІБ у скарзі: «{a.pib}»')
    if not found:
        print(f'«{a.pib}» у списку не знайдено ні точно, ні за іншим написанням.')
        if not a.url:
            for d, u, k in lists[1:6]:
                try:
                    older, note = find(load(d, u, k)[0], a.pib, a.sud)
                except Exception:
                    continue
                if older:
                    print(f'  У списку на {d} суддя був: ' + '; '.join(f"{r['pib']} — {r['sud']}" for r in older) + '.')
                    warn.append(f'суддя зник зі списку ВККСУ (є у списку на {d}, немає у списку на {date})')
                    found, pib_note = older, note
                    break
            else:
                warn.append(f'судді немає у списку ВККСУ на {date} і в попередніх списках')
        else:
            warn.append('судді немає у вказаному списку ВККСУ')
    if found and pib_note and not a.url and not (a.sud and any(same_court(a.sud, r['sud']) for r in found)):
        for d, u, k in lists[1:6]:                    # 1.7: неточний збіг — чи не було в попередньому списку саме цієї особи
            try:
                older, note = find(load(d, u, k)[0], a.pib, a.sud)
            except Exception:
                continue
            if older and not note:
                print(f'«{a.pib}» у списку на {date} точно не знайдено; у списку на {d} суддя був: '
                      + '; '.join(f"{r['pib']} — {r['sud']}" for r in older) + '.')
                warn.append(f'суддя зник зі списку ВККСУ (є у списку на {d}, немає у списку на {date})')
                found, pib_note = older, None
                break
    if pib_note:
        print(f'≈ Точного збігу немає — {pib_note}:')
    for r in found:
        stat = 'жінка' if r['stat'] == 'Ж' else 'чоловік'
        print(f"- {r['pib']} — {r['sud']} (стать: {stat}; досьє № {r['dosie']})")
    if a.sud and found and not warn:
        same = [r for r in found if same_court(a.sud, r['sud'])]
        if same:
            print(f'✓ Суддя значиться у суді «{a.sud}».')
        else:
            k = kind(a.sud)
            cand = [r for r in found if kind(r['sud']) == k]
            print(f'⚠ У суді «{a.sud}» особи з таким ПІБ немає.')
            if cand:
                print('  Ймовірне відрядження. Суд призначення: ' + '; '.join(r['sud'] for r in cand) + '.' +
                      ' У таблиці висновку: «[ПІБ] - [суд призначення] (відряджена / відряджений до [суд зі скарги])».')
            else:
                print('  Особи з таким ПІБ у суді того самого виду немає — перевірте вручну.')

    if not a.bez_edrsr:
        courts = [r['sud'] for r in found] + ([a.sud] if a.sud else [])
        hits, bez, used = edrsr_last(found[0]['pib'] if len(found) == 1 else ' '.join(tokens(a.pib)) or a.pib, courts)
        inshi = tezky(rows, found[0], courts) if bez and len(found) == 1 else []
        if bez and not inshi and len(found) == 1:
            hits = sorted(hits + bez, key=lambda h: h[2], reverse=True)
        elif bez:
            warn.append('у суді є рішення, де суддю записано без по батькові (' + ', '.join(f'«{h[0]}» — останнє {dt.date.fromisoformat(h[2]):%d.%m.%Y}' for h in bez)
                        + '), але чи це саме ця особа, за записом не встановлено' + (': у суді є ' + '; '.join(r['pib'] for r in inshi) if inshi else ''))
        mine = [h for h in hits if any(same_court(h[1], c) for c in courts)] if courts else hits
        print('ЄДРСР (' + '; '.join(used) + '):')
        for h in hits[:6]:
            mark = '*' if h in mine else ' '
            print(f'  {mark} {h[0]} — {h[1]}: останнє рішення {dt.date.fromisoformat(h[2]):%d.%m.%Y}, рішень {h[3]}')
        if len(hits) > 6:
            print(f'    … ще {len(hits) - 6} збігів (тезки)')
        if courts and hits and not mine:
            print('  (у суді призначення / суді зі скарги рішень немає — збіги вище можуть бути тезками)')
        if not mine and hits:
            last = max(h[2] for h in hits)
            warn.append(f'у суді призначення рішень у ЄДРСР немає; збіги ПІБ в інших судах (відрядження або тезки) — '
                        f'останнє рішення {dt.date.fromisoformat(last):%d.%m.%Y}')
        elif not mine and not bez:
            warn.append('рішень судді в ЄДРСР за поточний і попередній роки не знайдено')
        elif mine:
            last = max(h[2] for h in mine)
            days = (dt.date.today() - dt.date.fromisoformat(last)).days
            if any(h in bez for h in mine):
                print("  (у реєстрі суддю записано без по батькові; іншої особи з тими самими прізвищем та ім'ям у цьому суді за списком ВККСУ немає)")
            print(f'  Останнє рішення судді (* — суд призначення / суд зі скарги): {dt.date.fromisoformat(last):%d.%m.%Y}, {days} дн. тому.')
            if days > a.dni:
                warn.append(f'останнє рішення в ЄДРСР — {dt.date.fromisoformat(last):%d.%m.%Y} ({days} дн. тому, поріг {a.dni})')

    if len(found) > 1:
        print('⚠ У списку кілька осіб з таким ПІБ — статус нижче оцінено сукупно; уточніть ініціали або суд.')
    if len(found) == 1 and not pib_note:
        print(f"✓ ПІБ: «{found[0]['pib']}» — збігається зі списком ВККСУ.")
    elif len(found) == 1:
        print(f"⚠ ПІБ: у скарзі «{a.pib}», у списку ВККСУ — «{found[0]['pib']}» ({pib_note}). "
              'У висновку — ПІБ за списком; розбіжність — у звіт.')
    elif found:
        print(f'⚠ ПІБ: однозначно встановити суддю за написанням у скарзі не вдалося ({pib_note or "кілька осіб"}) — '
              'уточнити за текстами рішень у справі (ЄДРСР) або запитати інспектора.')
    else:
        print(f'⚠ ПІБ: «{a.pib}» не знайдено в списку ВККСУ за жодним написанням.')
    if len(found) == 1:
        print(f"ПІБ за списком ВККСУ: {found[0]['pib']} — {found[0]['sud']}")
    if warn:
        print('⚠ СТАТУС: суддя міг бути звільнений або тривало не здійснює правосуддя — ' + '; '.join(warn) + '.')
        print('  Перевірити (рішення ВРП про звільнення, укази, hcj.gov.ua) і запитати інспектора, чи продовжувати.')
    else:
        print('✓ СТАТУС: суддя є в чинному списку ВККСУ' + ('' if a.bez_edrsr else ' і ухвалює рішення') + '.')


if __name__ == '__main__':
    main()
