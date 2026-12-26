#!/usr/bin/env python3
"""normy_kalendaria.py — чи не змінилася норма, на якій тримається рядок таблиці позицій (календар КОАС). Версія 1.0 (26.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 511. «Календар норм і практики ВС» зберігає позицію ВС разом із нормою, але норма
змінюється без нової постанови ВС: ч. 2 ст. 24 Закону № 2232-XII — з 10.05.2025, Порядок № 850 — з 03.11.2026. zvirka_kalendaria.py
порівнює лише практику. Цей скрипт порівнює норми: бере стовпець «Норма і редакція», знаходить в архіві НПА названу статтю, частину
чи пункт і показує рядки, де текст змінився. Таблиці він не змінює.

  python3 -I normy_kalendaria.py --tablytsia kalendar.xlsx [--npa /home/claude/npa-redaktsii] [--vid 2026-12-01] [--out normy]
  python3 -I normy_kalendaria.py --tablytsia kalendar.xlsx --rozbir        # лише як прочитано норми, без порівняння

  --vid     показувати лише зміни, чинні від цієї дати (щомісячна звірка — перший день попереднього місяця)
  --na      день, на який порівнюють (типово — сьогодні)
  --napered за скільки днів наперед показувати редакції, що ще наберуть чинності (типово 180)
Результат: <out>.md (звіт), <out>.tsv (усі зміни, зокрема враховані в таблиці) і підсумок у консолі.

З якого дня порівнювати. Постанова ВС 2026 року часто застосовує редакцію 2022 року, бо спір виник тоді. Тому для матеріальних норм
відлік — кінець року, зазначеного в номері справи (спірні відносини не можуть бути пізнішими за позов), але не пізніше дати
постанови; для процесуальних кодексів — дата постанови. Якщо «Період» рядка починається з дати, відлік не раніший за неї.

Розділи звіту:
  1. Норму змінено після постанови ВС — позиція може бути застарілою.
  2. Норму змінено після року справи, але до постанови ВС: перевірити за текстом постанови, яку редакцію застосовано, і чи зазначено
     в рядку період.
  3. Зміна ще набере чинності.
  4. Чого не перевірено: акт не розпізнано, його немає в архіві, немає тексту, статті не знайдено, дати постанови немає.
У .tsv, крім того: «враховано» — дату чи номер закону зміни вже названо в рядку або на аркуші «Редакції …», або «Період» рядка
закінчується раніше; «інша частина» — статтю змінено, а названої частини чи пункту не зачеплено; «акт без статті» — у рядку названо лише
акт, тож показано тільки кількість його нових редакцій.

Коди виходу: 0 — порівняно; 2 — бракує таблиці, стовпців чи архіву НПА або перелік PIDZAKONNI розійшовся з архівом.
Межі. Скрипт бачить зміну тексту, а не її значення: чи впливає вона на позицію, вирішують за текстом. Зміни лише в примітках сайту не
рахуються, крім приміток про неконституційність, втрату чинності чи зупинення. Частину статті видно, лише коли в тексті акта частини
пронумеровано (у законах 1990-х — здебільшого ні): тоді порівнюється вся стаття (або пункт «9)», якщо він у статті один). У підзаконному акті «п. N постанови» шукається
до слова «ЗАТВЕРДЖЕНО», «п. N Порядку» — після нього. Рік справи — наближення: спір міг виникнути раніше. Архів показує зміни до дня його
перевірки (дата — у звіті).
"""
import argparse, csv, datetime as dt, difflib, importlib.util, os, re, sys

VERSIIA = '1.0'
PROTSES = {'2747-15', '1798-12', '1618-15', '4651-17'}
SUFIKS = {'XII': '12', 'XIV': '14', 'III': '14', 'IV': '15', 'V': '16', 'VI': '17', 'VII': '18', 'VIII': '19', 'IX': '20', 'ВР': 'вр'}
KODEKSY = {'КАС': '2747-15', 'ГПК': '1798-12', 'ЦПК': '1618-15', 'КПК': '4651-17', 'ПК': '2755-17', 'МК': '4495-17', 'КЗпП': '322-08', 'ЦК': '435-15',
           'БК': '2456-17', 'КВК': '1129-15'}
# підзаконні акти в таблиці названо без року: номер → (номер на zakon.rada.gov.ua, слово з назви акта — перевіряється за архівом)
PIDZAKONNI = {
    '45': ('45-2008-п', 'перерахунку пенсій'), '100': ('100-95-п', 'середньої заробітної плати'), '103': ('103-2018-п', 'перерахунок пенсій'),
    '104': ('104-2001-п', 'матеріального забезпечення'), '118': ('118-2022-п', 'індексацію'), '119': ('119-2022-п', '393'), '124': ('124-2019-п', 'щорічної індексації'),
    '168': ('168-2022-п', 'військовослужбовц'), '185': ('185-2024-п', 'індексацію'), '209': ('209-2025-п', 'індексацію'),
    '260': ('z0745-18', 'грошового забезпечення'), '332': ('332-2022-п', 'внутрішньо переміщеним'), '389': ('389-2015-п', 'надання пільг'), '393': ('393-92-п', 'вислуги років'), '413': ('413-2013-п', 'поважних причин'),
    '481': ('481-2023-п', 'скасування підпункту'), '520': ('z1245-19', 'реєстрацію'), '540': ('540-2022-п', 'разової грошової'), '704': ('704-2017-п', 'грошове забезпечення'),
    '713': ('713-2021-п', 'соціальний захист'), '821': ('821-2025-п', 'Пенсійного фонду'), '850': ('850-2015-п', 'міліції'), '889': ('889-2010-п', 'військовослужбовців'),
    '988': ('988-2015-п', 'поліції'), '1078': ('1078-2003-п', 'індексації'), '1165': ('1165-2019-п', 'зупинення реєстрації'), '1210': ('1210-2011-п', 'Чорнобильської'),
    '1294': ('1294-2007-п', 'військовослужбовців'), '21': ('z0159-16', 'податкової звітності'), '22-1': ('z1566-05', 'призначення (перерахунку) пенсій'), '1115/2009': ('1115/2009', 'проходження'),
    '1': ('1-2025-п', '2025 році'), '1778': ('1778-2025-п', '2026 році'), '1046': ('1046-2026-п', 'Пенсійного фонду'),
}
INDEKSATSIIA = {'118', '185', '209'}               # поруч із ними «№ 168» — постанова 2023 року про індексацію, а не винагорода 2022 року
NAZVANI = [                                          # акт названо словами
    (r'Держбюджет-2024', '3460-20'), (r'Держбюджет-2025', '4059-20'), (r'Держбюджет-2026', '4695-20'),
    (r'Дисциплінарн\w+ статут\w*', '2337-19'), (r'Закон\w* про військовий обов.язок', '2232-12'),
    (r'Закон\w* про Державне бюро розслідувань', '794-19'), (r'Конституції України', '254к/96-вр'), (r'Критеріїв', '1165-2019-п'),
    (r'Бюджетн\w+ кодекс\w*', '2456-17'),
]
TYPOVYI = {'Чорнобильці': '796-12', 'Пенсії військових': '2262-12'}     # «Ст. 54 у редакції Закону № …» без назви самого акта
NOMER = r'\d+(?:-\d+)?(?:\.\d+(?:-\d+)?)*'
DATA = re.compile(r'\b(\d{2})\.(\d{2})\.(\d{4})\b')
MITKA = re.compile(r'(?<![\w.])(підрозд|розд|абз|пп|ст|ч|п)\.\s*((?:«\w+»|[IVX]+\b|' + NOMER + r')(?:\s*(?:,|–|і|та)\s*(?:«\w+»|' + NOMER + r'))*)', re.I)


class Nemaie(Exception):
    """Бракує вхідних даних."""


# ---------- читання норми ----------

def rozghornuty(s):
    """«3–6», «144-1–144-3», «80.2, 80.3» → перелік номерів."""
    out = []
    for ch in re.split(r'\s*(?:,|\bі\b|\bта\b)\s*', s):
        ab = [x.strip() for x in ch.split('–')]
        if len(ab) == 2 and all(re.fullmatch(NOMER, x) for x in ab):
            a, b = (re.fullmatch(r'(.*?)(\d+)', x).groups() for x in ab)
            if a[0] == b[0] and int(a[1]) <= int(b[1]) <= int(a[1]) + 40:
                out += [f'{a[0]}{i}' for i in range(int(a[1]), int(b[1]) + 1)]
                continue
        out += [x for x in ab if x]
    return out


def odynytsi(shmatok, nreg):
    """Статті, частини, пункти перед назвою акта → [{'st','ch','p','pk','pidrozd','rozd'}]."""
    out, rezerv, punkty = [], {}, []
    mitky = [(m.group(1).lower(), rozghornuty(m.group(2))) for m in MITKA.finditer(shmatok)]
    if nreg != '2755-17':                       # «Пп. 6 п. 2 постанови» — підпункт пункту 2: порівнюється весь пункт
        mitky = [x for i, x in enumerate(mitky) if not (x[0] == 'пп' and i + 1 < len(mitky) and mitky[i + 1][0] == 'п')]
    pidr = next((v[0] for k, v in mitky if k == 'підрозд'), None)
    rozd = next((v[0] for k, v in mitky if k == 'розд'), None) or ('Прикінцеві' if re.search(r'Прикінцев', shmatok) else None)
    for k, v in mitky:
        if k == 'ст':
            for i, n in enumerate(v):
                o = {'st': n}
                if i == 0:
                    o.update(rezerv)
                out.append(o)
            rezerv, punkty = {}, []
        elif k == 'ч':
            rezerv['ch'] = v
        elif k in ('п', 'пп'):
            v = [x for x in v if re.fullmatch(NOMER, x)]
            if v:
                rezerv['p'] = v
                punkty += v
    if punkty:
        if rozd:
            out += [{'rozd': rozd, 'pidrozd': pidr, 'p': [n]} for n in punkty]
        elif nreg == '2755-17':
            out += [{'st': n.split('.')[0], 'pk': n} for n in punkty]
        else:
            out += [{'p': [n], 'chast': 'постанова' if re.search(r'постанов', shmatok, re.I) else 'порядок'} for n in punkty]
    elif rozd and not out:
        out.append({'rozd': rozd, 'pidrozd': pidr})
    if nreg == '2755-17':                       # «п. 80.2 ст. 80 ПК»: пункт має номер статті
        for o in out:
            if o.get('st') and o.get('p'):
                o['pk'] = o.pop('p')[0]
    return out


def nomer_aktu(n, pered, ves, nayavni):
    """Номер із таблиці → номер на сайті Верховної Ради або None."""
    m = re.fullmatch(r'(\d+[а-я]?(?:/\d+)?)-([IVX]+|ВР)', n)
    if m:
        return f'{m.group(1)}-{SUFIKS[m.group(2)]}' if m.group(2) in SUFIKS else None
    if n == '168' and INDEKSATSIIA & set(re.findall(r'\b\d+\b', ves)):
        return '168-2023-п'
    if n == '1' and not re.search(r'постанов', pered, re.I):
        return None
    rik = re.search(rf'№\s*{re.escape(n)}\s+від\s+\d\d\.\d\d\.(\d{{4}})', ves)
    if rik and f'{n}-{rik.group(1)}-п' in nayavni:
        return f'{n}-{rik.group(1)}-п'
    if n == '260' and re.search(r'№\s*260\s+МВС', ves):
        return None
    return PIDZAKONNI.get(n, (None,))[0]


def rozibraty(norma, arkush='', nayavni=()):
    """Текст клітинки → ([(nreg, одиниця або None, назва акта в таблиці)], [нерозпізнане])."""
    out, nevidomi, ostannii = [], [], None
    norma = re.sub(r'(№\s*\d+)((?:,\s*\d+(?![\d.]*\s*(?:ст|ПК)))+)', lambda m: m.group(1) + re.sub(r',\s*', ', № ', m.group(2)), str(norma or ''))   # «№ 118, 168»
    for seg in norma.split(';'):
        # назви актів у порядку тексту: з номером, кодекси, названі словами
        akty = []
        for m in re.finditer(r'№\s*(\d+[а-я]?(?:/\d+)*(?:-(?:[IVX]+|ВР)(?![\w(])|-\d+(?!\w*[-(]?р))?(?:-р)?)([^№]{0,12})', seg):
            pered, n = seg[:m.start()], m.group(1)
            if re.search(r'(?:КСУ|рішення|[Сс]писо?к\w*)[^;№]*$', pered) or n.endswith('-р') or re.match(r'\d+/\d+/\d+$', n) or re.match(r'-?р\b|\(II\)', m.group(2)):
                continue
            if re.search(r'\([^)]*$', pered) or re.search(r'(?:у|в)\s+редакці\w+\s+\S+\s*(?:КМУ\s*)?$|без\s+(?:нечинних\s+)?змін\s*\S*\s*$|скасування\s+змін\s*$', pered):
                continue
            akty.append((m.start(), m.end(1), n, nomer_aktu(n, pered, str(norma), nayavni)))
        for s, nr in KODEKSY.items():
            akty += [(m.start(), m.end(), s, nr) for m in re.finditer(rf'(?<!\w){s}(?!\w)', seg) if not re.search(r'\(аналоги?[^)]*$', seg[:m.start()])]
        for rx, nr in NAZVANI:
            akty += [(m.start(), m.end(), m.group(0), nr) for m in re.finditer(rx, seg)]
        akty.sort()
        if not akty:
            od = odynytsi(re.split(r'\bу\s+редакці', seg)[0], TYPOVYI.get(arkush))
            if ostannii and re.search(r'-п$|^z', ostannii[0]) and any(o.get('st') for o in od):
                ostannii = None                     # «П. 2 постанови № 118; ч. 7 ст. 43»: статей у постанові немає
            if od and (ostannii or arkush in TYPOVYI):
                a, nazva = ostannii or (TYPOVYI[arkush], '')
                out += [(a, o, nazva) for o in (odynytsi(seg, a) if ostannii else od)]
            elif seg.strip() and not re.search(r'КСУ|[Сс]писо?к', seg):
                nevidomi.append(seg.strip())
            continue
        poch = 0
        for a, b, nazva, nr in akty:
            od = odynytsi(seg[poch:a], nr)
            poch = b
            if nr is None:
                nevidomi.append(f'№ {nazva}' if nazva[0].isdigit() else nazva)
                continue
            ostannii = (nr, nazva)
            out += [(nr, o, nazva) for o in od] or [(nr, None, nazva)]
    return out, nevidomi


def pidpys(o):
    if not o:
        return 'акт загалом'
    s = []
    if o.get('pk'):
        return f"п. {o['pk']}"
    if o.get('p'):
        s.append('п. ' + ', '.join(o['p']))
    if o.get('ch'):
        s.append('ч. ' + ', '.join(o['ch']))
    if o.get('st'):
        s.append('ст. ' + o['st'])
    if o.get('pidrozd'):
        s.append('підрозд. ' + o['pidrozd'])
    if o.get('rozd'):
        s.append('розд. ' + o['rozd'])
    return ' '.join(s)


# ---------- текст норми ----------

POCHATOK_P = re.compile(rf'^({NOMER})\.\s+\S')
DODATOK = re.compile(r'^\s*Додаток(?:\s+\d[\d-]*)?\s*$')


def bez_poznachok(radky):
    """Архів бере в /* … */ текст, який сайт показує як неконституційний чи нечинний: без знаків видно межі статей."""
    return [re.sub(r'/\*|\*/', '', l) for l in radky]


def chastyna_aktu(radky, chast):
    """Постанова й затверджений нею порядок мають однакові номери пунктів: «постанова» — до «ЗАТВЕРДЖЕНО», «порядок» — після."""
    zat = next((i for i, l in enumerate(radky) if re.match(r'^\s*ЗАТВЕРДЖЕН', l)), None)
    dod = next((i for i, l in enumerate(radky) if DODATOK.match(l) and (chast == 'постанова' or zat is None or i > zat)), len(radky))
    if chast == 'постанова':
        return radky[:min(dod, len(radky) if zat is None else zat)]
    return radky[zat or 0:dod]


def bloky(radky, n, duzhka=False):
    """Рядки пункту чи частини n разом із підпунктами («69» — і «69.1»), перше місце; None — такого номера немає."""
    out, u = [], False
    for l in radky:
        m = re.match(rf'^({NOMER})\)\s*', l) if duzhka else POCHATOK_P.match(l)
        if m:
            u = m.group(1) == n or m.group(1).startswith(n + '.')
            if out and not u:
                break
        if u:
            out.append(l)
    return out or None


def rozdil(radky, o):
    zrazok = r'^(?:розділ\s+[IVX]+\.?\s*)?прикінцев' if o['rozd'] == 'Прикінцеві' else rf'^(?:розділ\s+)?{o["rozd"]}\b(?:\.|\s|$)'
    poch = next((i for i, l in enumerate(radky) if re.match(zrazok, l, re.I)), None)
    if poch is None:
        return None
    kin = next((i for i in range(poch + 1, len(radky)) if re.match(r'^(?:розділ\s+[IVX]+\b|[IVX]+\.\s+\S)', radky[i], re.I)), len(radky))
    rr = radky[poch:kin]
    if o.get('pidrozd'):
        p = next((i for i, l in enumerate(rr) if re.match(rf'^підрозділ\s+{o["pidrozd"]}\b', l, re.I)), None)
        if p is None:
            return None
        k = next((i for i in range(p + 1, len(rr)) if re.match(r'^підрозділ\s+\d', rr[i], re.I)), len(rr))
        rr = rr[p:k]
    return rr


def tekst_normy(npa, radky, o, zah=None):
    """(рядки статті чи всього пункту, рядки названої частини або None)."""
    if o.get('rozd'):
        rr = rozdil(radky, o)
        if rr is None or not o.get('p'):
            return rr, rr
        b = bloky(rr, o['p'][0])
        return b, b
    if not o.get('st'):
        b = bloky(chastyna_aktu(radky, o.get('chast')), o['p'][0]) or bloky(radky, o['p'][0])
        return b, b
    st = npa.stattia_z(radky, o['st'], zah)
    if not st:
        return None, None
    if o.get('pk'):
        return st, bloky(st[1:], o['pk']) if o['pk'] != o['st'] else st
    if o.get('ch'):
        zib = []
        for c in o['ch']:
            b = bloky(st[1:], c)
            if b is None:                       # частини не пронумеровано, але пункт «9)» у статті один
                pp = [bloky(st[1:], x, True) if sum(l.startswith(f'{x})') for l in st) == 1 else None for x in o.get('p') or []]
                return st, [l for x in pp for l in x] if pp and all(pp) else None
            if o.get('p'):
                pp = [bloky(b, x, True) for x in o['p']]
                b = [l for x in pp for l in x] if all(pp) else b
            zib += b
        return st, zib
    if o.get('p'):
        pp = [bloky(st[1:], x, True) or bloky(st[1:], x) for x in o['p']]
        return st, [l for x in pp for l in x] if all(pp) else None
    return st, st


def fragment(do, pislia, dovzh=230):
    """Перше змінене місце: «було» → «стало»."""
    do, pislia = ([l for l in x or [] if not re.match(r'^\s*\{.*\}\s*$', l)] for x in (do, pislia))
    nove = [l for l in pislia if l not in do]
    stare = [l for l in do if l not in pislia]
    if not nove and not stare:
        return '', ''
    a, b = (stare or [''])[0], (nove or [''])[0]
    if a and b:
        najkr = max(nove, key=lambda x: difflib.SequenceMatcher(None, a[:600], x[:600], autojunk=False).quick_ratio())
        b = najkr
        k = len(os.path.commonprefix([a, b]))
        k = max(0, a.rfind(' ', 0, max(0, k - 40)) + 1) if k > 60 else 0
        a, b = ('…' if k else '') + a[k:], ('…' if k else '') + b[k:]
    return tuple(x if len(x) <= dovzh else x[:dovzh].rsplit(' ', 1)[0] + ' …' for x in (a, b))


# ---------- архів ----------

def zavantazhyty_npa(npa):
    f = os.path.join(npa, 'skrypty', 'npa.py')
    if not os.path.isfile(f) or not os.path.isdir(os.path.join(npa, 'akty')):
        raise Nemaie(f'немає архіву НПА в {npa} (склонувати npa-redaktsii або вказати --npa)')
    spec = importlib.util.spec_from_file_location('npa_arkhiv', f)
    m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(f))
    try:
        spec.loader.exec_module(m)
    finally:
        sys.path.pop(0)
    return m


def istoriia(npa, nreg, odynytsi_, vid, do):
    """Зміни одиниць акта за редакціями, чинними після vid до do включно.
    → ({індекс: [зміна]}, {індекс: чому не перевірено}, [дати редакцій, чинних після vid], [дати редакцій без тексту])."""
    k = npa.kartka(nreg)
    red = [(npa.ed2d(r['ed']), r) for r in k['redaktsii']]
    red = [(d, r) for d, r in red if d and d <= do]
    pochatkova = max((i for i, (d, _) in enumerate(red) if d <= vid), default=0)
    zminy, vady, bez, stan = {}, {}, [], {}
    for d, r in red[pochatkova:]:
        radky = npa.tekst(nreg, r['ed'])[0] if r.get('tekst') else None
        if radky is None:
            bez.append(d)
            continue
        radky = bez_poznachok(npa.norm_apos(radky))
        zah = npa.zaholovky(radky)
        for i, o in odynytsi_:
            if o is None:
                continue
            uves, chast = tekst_normy(npa, radky, o, zah)
            riven = 'частина' if chast is not None and chast is not uves else 'стаття' if chast is None else 'норма'
            nr = (uves or None, chast or None, riven)
            if i in stan and d > vid and nr[:2] != stan[i][:2]:
                b = stan[i]
                zm_u, zm_ch = _zmina(npa, b[0], nr[0]), _zmina(npa, b[1], nr[1])
                if zm_u:
                    e_ch = b[1] is not None and nr[1] is not None
                    _, zak = npa.vyd_zminy(b[0], nr[0], r.get('pidstava') or [])
                    riven = ('названа частина' if e_ch and nr[2] == 'частина' else 'уся стаття (частину в тексті не виокремлено)'
                             if 'стаття' in (nr[2], b[2]) else 'норма')
                    if zm_u == 'примітка':
                        zm_ch = zm_ch or ('' if e_ch else 'примітка')
                        prym = npa.prymitky_pro_diiu(*((b[1], nr[1]) if e_ch and zm_ch else (b[0], nr[0])))
                        vyd, bs = 'примітка про дію норми', ('', ' '.join(prym)[:900])
                        zak = re.findall(r'Рішенням Конституційного Суду (?:України )?(№\s*[\w()/-]+)', bs[1]) or zak
                    else:
                        vyd = 'додано' if b[0] is None else 'виключено' if nr[0] is None else 'змінено'
                        bs = fragment(*((b[1], nr[1]) if e_ch and zm_ch else (b[0], nr[0])))
                    if e_ch and not zm_ch:
                        vyd = 'інша частина'
                    zminy.setdefault(i, []).append({'data': d, 'zakony': list(dict.fromkeys(zak)), 'vyd': vyd, 'riven': riven, 'bulo_stalo': bs})
            stan[i] = nr
    for i, o in odynytsi_:
        if o is not None and (i not in stan or stan[i][0] is None) and i not in zminy:
            vady[i] = 'немає тексту редакцій' if i not in stan else 'статті чи пункту не знайдено в тексті акта'
    return zminy, vady, [d for d, _ in red if d > vid], [d for d in bez if d > vid]


def _zmina(npa, a, b):
    if a is None and b is None:
        return ''
    if a is None or b is None or npa._norma(a) != npa._norma(b):
        return 'текст'
    return 'примітка' if npa.prymitky_pro_diiu(a, b) else ''


# ---------- таблиця ----------

def data_kl(v):
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    m = DATA.search(str(v or '')) or None
    if m:
        return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    m = re.match(r'(\d{4})-(\d\d)-(\d\d)', str(v or ''))
    return dt.date(*map(int, m.groups())) if m else None


def period(s):
    """«з А», «до Б», «А – Б» → (початок, кінець): кінець — перший день, коли рядок уже не діє."""
    s = str(s or '')
    dd = [dt.date(int(y), int(m), int(d)) for d, m, y in DATA.findall(s)]
    if len(dd) >= 2:
        return dd[0], dd[1] + dt.timedelta(days=1)
    if not dd:
        return None, None
    return (None, dd[0]) if re.match(r'\s*до\b', s, re.I) else (dd[0], None)


def rik_spravy(s):
    m = re.search(r'\d+/\d+/(\d{2})(?!\d)', str(s or ''))
    return dt.date(2000 + int(m.group(1)), 12, 31) if m else None


def chytaty(shliakh):
    import openpyxl
    if not os.path.isfile(shliakh):
        raise Nemaie(f'немає таблиці {shliakh}')
    wb = openpyxl.load_workbook(shliakh, read_only=True, data_only=True)
    riadky, redaktsii = [], []
    for ws in wb.worksheets:
        h = None
        for n, r in enumerate(ws.iter_rows(values_only=True), 1):
            if h is None:
                h = [str(v or '').strip() for v in r]
                continue
            if not any(v is not None for v in r):
                continue
            if ws.title.startswith('Редакції'):
                redaktsii.append(' | '.join(str(v) for v in r if v is not None))
                continue
            if 'Норма і редакція' not in h or 'Позиція ВС' not in h:
                break
            g = {a: (r[i] if i < len(r) else None) for i, a in enumerate(h) if a}
            if g.get('Питання'):
                riadky.append({'arkush': ws.title, 'riadok': n, 'nomer': str(g.get('№') or '').removesuffix('.0'), 'pytannia': str(g['Питання']),
                               'norma': str(g['Норма і редакція'] or ''), 'period': str(g.get('Період') or ''), 'data': data_kl(g.get('Дата')),
                               'sprava': str(g.get('Справа №') or ''), 'stan': str(g.get('Стан') or ''), 'url': str(g.get('Посилання') or ''),
                               'ves': ' | '.join(str(v) for v in r if v is not None)})
    if not riadky:
        raise Nemaie('у таблиці немає аркушів зі стовпцями «Норма і редакція» і «Позиція ВС»')
    return riadky, redaktsii


def vrakhovano(z, r, redaktsii, nreg, o):
    """Чому зміна вже врахована в таблиці, або ''."""
    _, kin = period(r['period'])
    if kin and z['data'] >= kin:
        return 'період рядка закінчується раніше'
    dd = z['data'].strftime('%d.%m.%Y')
    nomery = [re.sub(r'-\d{4}-п$', '', x) for x in z['zakony']]
    def nazvano(t):
        return dd in t or any(re.search(rf'№\s*{re.escape(x)}(?![\d-])', t) for x in nomery)
    if nazvano(r['ves']):
        return 'названо в рядку'
    for t in redaktsii:
        akty = rozibraty(t.split(' | ')[1] if t.count(' | ') else t)[0]
        if dd in t and any(a[0] == nreg and (not o or not a[1] or a[1].get('st') == o.get('st')) for a in akty):
            return 'названо на аркуші «Редакції»'
    return ''


# ---------- порівняння ----------

def vidlik(r, nreg):
    """Дата, після якої зміна норми важлива для рядка."""
    vs, rik, (poch, _) = r['data'], rik_spravy(r['sprava']), period(r['period'])
    if vs is None:
        return None
    b = vs if nreg in PROTSES or not rik else min(vs, rik)
    return min(vs, max(b, poch)) if poch else b


def porivniaty(npa, riadky, redaktsii, na, napered, vid=None):
    nayavni = {x['nreg'] for x in npa.perelik()}
    aktyvni = [r for r in riadky if not re.search(r'відступлено|неактуальн', r['stan'], re.I)]
    za_aktom, neperevireni = {}, []
    for r in aktyvni:
        normy, nevid = rozibraty(r['norma'], r['arkush'], nayavni)
        neperevireni += [(r, x, 'акт не розпізнано') for x in nevid]
        for nreg, o, nazva in normy:
            if npa.kartka(nreg) is None:
                neperevireni.append((r, f'{nazva or nreg} ({nreg})', 'у черзі архіву НПА, тексту ще немає' if nreg in nayavni else 'акта немає в архіві НПА'))
                continue
            b = vidlik(r, nreg)
            if b is None:
                neperevireni.append((r, f'{pidpys(o)} {nazva}'.strip(), 'у рядку немає дати постанови'))
                continue
            za_aktom.setdefault(nreg, []).append((r, o, nazva, b))
    zminy, zahalni, perevireno, bez_tekstu = [], [], {}, {}
    for nreg, zap in za_aktom.items():
        k = npa.kartka(nreg)
        perevireno[nreg] = npa.data_perevirky(k)
        odn = {repr(x[1]): x[1] for x in zap}
        pochatok = min(x[3] for x in zap)
        zm, vady, _, bez = istoriia(npa, nreg, list(odn.items()), max(pochatok, vid - dt.timedelta(days=1)) if vid else pochatok,
                                    na + dt.timedelta(days=napered))
        for r, o, nazva, b in zap:
            i = repr(o)
            if i in vady:
                neperevireni.append((r, f'{pidpys(o)} {nazva}'.strip(), vady[i]))
            if o is not None and any(max(b, vid or b) < d <= na for d in bez):
                bez_tekstu.setdefault((nazva or nreg, len([d for d in bez if d <= na]), max(d for d in bez if d <= na)), []).append(r)
            if o is None:
                dd = sorted({npa.ed2d(x['ed']) for x in k['redaktsii'] if npa.ed2d(x['ed']) and max(b, vid or b) < npa.ed2d(x['ed']) <= na})
                if dd:
                    zahalni.append((r, nazva, nreg, dd))
                continue
            for z in zm.get(i, []):
                if z['data'] <= b or (vid and z['data'] < vid):
                    continue
                z = dict(z, r=r, nreg=nreg, nazva=nazva, o=o, vidlik=b)
                z['vrakh'] = vrakhovano(z, r, redaktsii, nreg, o)
                z['rozdil'] = ('враховано' if z['vrakh'] else 'інша частина' if z['vyd'] == 'інша частина' else 'майбутня' if z['data'] > na
                               else 'після ВС' if z['data'] > r['data'] else 'до ВС')
                zminy.append(z)
    for (nazva, k, d), rr in bez_tekstu.items():       # ПК: тексти з 01.01.2021, зміни між ранішими редакціями не видно
        neperevireni += [(r, nazva, f'частина редакцій без тексту в архіві ({k}, остання — {d:%d.%m.%Y}): зміни в них не показано') for r in rr]
    return zminy, zahalni, neperevireni, perevireno, len(aktyvni)


def perevirka_pereliku(npa):
    """Чи справді номер переліку PIDZAKONNI — той самий акт (слово з назви)."""
    nazvy = {x['nreg']: x['nazva'] for x in npa.perelik()}
    out = []
    for n, (nreg, slovo) in PIDZAKONNI.items():
        nazva = (npa.kartka(nreg) or {}).get('nazva') or nazvy.get(nreg)
        if nazva and slovo.lower() not in nazva.lower():
            out.append(f'№ {n} → {nreg}: у назві «{nazva[:90]}» немає «{slovo}»')
    return out


# ---------- звіт ----------

def akt_pidpys(z):
    n = z['nazva']
    return f"{pidpys(z['o'])} {'№ ' + n if n[:1].isdigit() else n}".strip() + ('' if n else f" ({z['nreg']})")


def zvit(zminy, zahalni, neper, perevireno, vsoho, a, na):
    def riadkiv(g):
        return len({(z['r']['arkush'], z['r']['riadok']) for z in zminy if z['rozdil'] == g})
    def riadok(r):
        return f"{r['arkush']} № {r['nomer']} ({r['data']:%d.%m.%Y})"
    out = [f'# Зміни норм у таблиці позицій: {os.path.basename(a.tablytsia)}', '',
           f'normy_kalendaria.py {VERSIIA}, порівняно на {na:%d.%m.%Y}' + (f', лише зміни від {a.vid:%d.%m.%Y}' if a.vid else '')
           + f'. Рядків таблиці: {vsoho}. Актів порівняно: {len(perevireno)}'
           + (f', архів перевірено {min(perevireno.values()):%d.%m.%Y}–{max(perevireno.values()):%d.%m.%Y}' if perevireno else '') + '.', '',
           f'Рядків, де норму змінено після постанови ВС: {riadkiv("після ВС")}; після року справи, але до постанови: {riadkiv("до ВС")}; '
           f'де зміна ще набере чинності: {riadkiv("майбутня")}. Уже враховано в таблиці — {riadkiv("враховано")}, змінено іншу частину статті — '
           f'{riadkiv("інша частина")} (обидва — у .tsv; рядок може бути в кількох групах). Не перевірено норм: {len(neper)}.', '']
    for g, t, p in (('після ВС', '1. Норму змінено після постанови ВС', 'Позиція може не стосуватися нових відносин: прочитати зміну й уточнити «Період» або «Що змінилося, ризик».'),
                    ('до ВС', '2. Змінено після року справи, але до постанови ВС', 'Перевірити за постановою, яку редакцію застосовано, і зазначити її період у рядку.'),
                    ('майбутня', '3. Зміна ще набере чинності', '')):
        normy = {}
        for z in zminy:
            if z['rozdil'] == g:
                normy.setdefault((z['nreg'], pidpys(z['o'])), {}).setdefault(z['data'], []).append(z)
        out += [f'## {t}: рядків — {riadkiv(g)}, норм — {len(normy)}', ''] + ([p, ''] if p and normy else [])
        for zz in sorted(normy.values(), key=lambda q: not any(z['riven'] == 'названа частина' for w in q.values() for z in w)):
            persha = next(iter(zz.values()))[0]
            out.append(f"### {akt_pidpys(persha)} [{persha['nreg']}]")
            for d, w in sorted(zz.items()):
                z = w[0]
                out.append(f"- {z['vyd']} з {d:%d.%m.%Y} ({', '.join(z['zakony']) or 'підстави не названо'}); порівняно: {z['riven']}. Рядки: "
                           + ', '.join(dict.fromkeys(riadok(x['r']) for x in w)))
                bulo, stalo = z['bulo_stalo']
                if z['vyd'].startswith('примітка'):
                    out.append(f'  - {stalo}')
                elif bulo or stalo:
                    out.append(f'  - було: «{bulo or "—"}» → стало: «{stalo or "—"}»')
            out.append('')
    out += [f'## 4. Не перевірено: {len(neper)}', '']
    za_pr = {}
    for r, x, pr in neper:
        za_pr.setdefault((pr, x), []).append(f"{r['arkush']} № {r['nomer']}")
    out += [f'- {pr}: {x} — {", ".join(dict.fromkeys(v))}' for (pr, x), v in sorted(za_pr.items(), key=lambda t: t[0])]
    out += ['', f'## Рядки, де названо лише акт, без статті: {len(zahalni)}', '',
            'Показано, скільки нових редакцій акта з’явилося після відліку; чи стосуються вони питання, скрипт не знає.', '']
    out += [f"- {r['arkush']} № {r['nomer']}: {nreg} — {len(dd)}, остання {dd[-1]:%d.%m.%Y}" for r, _, nreg, dd in zahalni]
    return '\n'.join(out) + '\n'


def zapysaty(zminy, shliakh):
    with open(shliakh, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['rozdil', 'arkush', 'nomer', 'pytannia', 'norma', 'nreg', 'data_zminy', 'zakony', 'vyd', 'riven', 'vrakhovano', 'data_vs', 'sprava',
                    'vidlik', 'bulo', 'stalo'])
        for z in zminy:
            r = z['r']
            w.writerow([z['rozdil'], r['arkush'], r['nomer'], r['pytannia'], akt_pidpys(z), z['nreg'], z['data'].isoformat(), ', '.join(z['zakony']), z['vyd'],
                        z['riven'], z['vrakh'], r['data'].isoformat(), r['sprava'], z['vidlik'].isoformat(), *z['bulo_stalo']])


def main(argv=None):
    p = argparse.ArgumentParser(description='Чи не змінилися норми, на яких тримаються рядки таблиці позицій')
    p.add_argument('--tablytsia', required=True)
    p.add_argument('--npa', default='/home/claude/npa-redaktsii')
    p.add_argument('--vid', type=dt.date.fromisoformat)
    p.add_argument('--na', type=dt.date.fromisoformat, default=None)
    p.add_argument('--napered', type=int, default=180)
    p.add_argument('--out', default='normy')
    p.add_argument('--rozbir', action='store_true')
    a = p.parse_args(argv)
    na = a.na or dt.date.today()
    try:
        riadky, redaktsii = chytaty(a.tablytsia)
        npa = zavantazhyty_npa(a.npa)
        pomylky = perevirka_pereliku(npa)
        if pomylky:
            raise Nemaie('ПОМИЛКА ПЕРЕЛІКУ PIDZAKONNI: ' + '; '.join(pomylky))
    except Nemaie as e:
        print(f'СТОП: {e}', file=sys.stderr)
        return 2
    if a.rozbir:
        nayavni = {x['nreg'] for x in npa.perelik()}
        for r in riadky:
            n, nev = rozibraty(r['norma'], r['arkush'], nayavni)
            print(f"{r['arkush']} № {r['nomer']}: {r['norma']} → " + '; '.join(f'{x[0]} {pidpys(x[1])}' for x in n) + (f' | НЕ РОЗПІЗНАНО: {"; ".join(nev)}' if nev else ''))
        return 0
    zm, zah, nep, per, vsoho = porivniaty(npa, riadky, redaktsii, na, a.napered, a.vid)
    t = zvit(zm, zah, nep, per, vsoho, a, na)
    with open(a.out + '.md', 'w', encoding='utf-8') as f:
        f.write(t)
    zapysaty(zm, a.out + '.tsv')
    print(t.split('\n## ')[0] + f'\nПовний звіт: {a.out}.md, усі зміни: {a.out}.tsv')
    return 0


if __name__ == '__main__':
    sys.exit(main())
