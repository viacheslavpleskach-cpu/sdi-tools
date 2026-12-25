#!/usr/bin/env python3
"""Пошук позицій у рішеннях ВРП і Дисциплінарних палат та в постановах ВП ВС.

Автор: В'ячеслав Плескач. Версія 1.10.0 (25.12.2026; реєстр пропозицій, № 425, 426): таблиця звіреної підстави охоплює й рішення
палат про притягнення за п. 2 ч. 1 ст. 106 — у них звірено лише цей пункт (obsiah «лише п. 2»), решта кодів — з реєстру; якщо
результат у реєстрі порожній, його взято з таблиці (rezultat). Версія 1.9.0 (25.12.2026; реєстр пропозицій, № 415): кваліфікація в реєстрі ВРП визначена
автоматично й містить також пункти, за якими справу лише відкрито чи які орган не підтвердив. Для рішень із таблиці
«Реєстр_ВРП_звірена_підстава.csv» (номер і дата) фільтр --qual і вивід беруть підставу, звірену за текстом рішення, — з
позначкою «звірено за текстом»; підсумок --qual називає, скільки рішень має звірену підставу. Сам реєстр не змінюється.
Версія 1.8.0 (24.12.2026; повний аудит 23.12.2026, № 10, 25): --topic, --folder і --qual, яких немає в
реєстрі, — зупинка з переліком наявних значень (раніше — «після фільтрів 0» і код 0); «п.4», «пункт 4», «п. 1 «а»» і «п.1 а» — та сама
кваліфікація; літера теми — латинська чи кирилична; неправильний регулярний вираз — пояснення, а не traceback.
Версія 1.7.0 (23.12.2026; реєстр пропозицій, № 342): рядки реєстру ВРП з
помилковим номером чи палатою (напр., «488/2дп/15-26», якого немає, — справжнє 488/3дп/15-26) не видаються як рішення:
виправлення — з «ua_vypravlennia.csv», вибір між рядками з тим самим номером — з «ua_dubli.csv» (лише погоджені
власником; ті самі файли, що й для Judex; сам реєстр не змінюється). Версія 1.6.2 (22.12.2026; самоперевірка після аудиту практики): файл
акта завантажується й перетворюється в окремій тимчасовій теці процесу (раніше два одночасні процеси писали в один файл, і
один міг узяти в кеш лише частину тексту). Версія 1.6.1 (22.12.2026; рецензія раунду 5 аудиту практики, Н23 — патч аудитора): якщо номер пункту
неоднозначний, застереження мають і всі абзаци його продовження (раніше «п. 10 (продовження)» друкувався без нього, коли
знайдено лише такий абзац). Версія 1.6.0 (21.12.2026; рецензія раунду 4 аудиту практики, Н2 і Н20 — пошукова частина): межа run
іншого формату між літерами чи цифрами, яку convert() вирішує за словником документа, зберігається в кеші .vpvs3.txt
(службові U+0001 — склеєно, U+0002 — пробіл; .vpvs2.txt більше не читається — перше звернення завантажує DOCX знову);
text_of повертає чистий текст (той самий, що й раніше, — еталон 168 DOCX не змінюється), а пошук в абзаці з такими
межами перевіряє обидва написання кожного стику (до 6 стиків — усі комбінації, понад 6 — крайні варіанти і «ПЕРЕГЛЯД
НЕПОВНИЙ»). У виводі такий абзац має ◊ на неоднозначних межах, номер абзацу й попередження «лише кандидат, звірте DOCX»;
◊ — редакторська позначка, не частина цитати. Явні пробіли й дефіси — як у 1.5.0. Відмінність від
патча аудитора: номер пункту відокремлюється за чистим текстом (poznachyty) — інакше на справжніх постановах вивід
обрізав перші літери пункту, якщо в ньому є склеєна межа (напр., «990◊SCGC»). Версія 1.5.0 (20.12.2026; аудит практики, рецензія раунду 3, Н1, Н2, № 3): DOCX постанов
ВП ВС розбираються в порядку XML (convert(): перенесення рядка PDF — пробіл, зміна формату всередині слова — без пробілу,
номер пункту окремим run — пункт; звірка з еталоном на 168 файлах Диска — vpvs_docx_zvirka.py), кеш тексту — «.vpvs2.txt»
(старий розбір не читається); конфлікт реквізитів у групі ID ЄДРСР — за всіма відомими датами, справами й провадженнями
усіх записів групи (Н1); повтор підпункту «2.1.» — «номер не розпізнано». Версія 1.4.1 (20.12.2026): у постановах ВП ВС абзац без номера після пункту N — «п. N
(продовження)» до заголовка, «Керуючись…», резолютивної частини чи підписів (тексти ЄДРСР і DOCX, де кожен абзац —
окремий блок; пропозиція «Можливості покращення» з чату етапу 2). Версія 1.4 (20.12.2026; аудит практики, раунд 1, № 1, 3–6): постанови ВП ВС групуються
за номером ЄДРСР, а розбіжні номери справи блокують формулу цитування (№ 1); номери пунктів — з перевіркою
послідовності («2.1.» — підпункт, «3.Текст» — пункт; дата, елемент переліку чи номер не по черзі — «номер не
розпізнано»), справжній дефіс на межі рядків DOCX зберігається, скорочення тексту й приховані збіги позначаються,
--povnyi — цілий абзац, перед уривком — назва розділу акта (№ 3); підсумок окремими числами (після фільтрів, узято,
прочитано, недоступно, зі збігами, показано), --offset і --do, стале сортування з ID (№ 4); перевірка HTTP-статусу,
формату файла, коду конвертера й непорожнього тексту, атомарний запис кешу, порожній старий кеш не використовується,
дочірні виклики Python з -I, перелік недоступних текстів (№ 5); --qual — точний код ч. 1 ст. 106 або його підпункт,
а не підрядок («п. 1» не охоплює «п. 19»), та сама умова, що в smysl_poshuk.py (№ 6). Версія 1.3 (01.12.2026): підказка, якщо бракує edrsr_vybirka.py, — get.sh з дозволеним sha256. Версія 1.2 (16.11.2026): практика — у публічній теці Диска
https://drive.google.com/drive/folders/1u3pg4mfNgqvmp7h_WagnwXUeZWomCBzG («Рішення ВРП в DOC», «постанови_ВП_ВС в DOCX»
з підтеками «До 16.05.2026» і «Після 16.05.2026»); постанови ВП ВС з 05.2026 тепер теж мають файли на Диску;
колонка edrsr реєстру ВП ВС — номер документа в ЄДРСР (для посилання reyestr.court.gov.ua/Review/<номер>).
Версія 1.1 (14.11.2026): постанови без файлу на Диску, але з позначкою «ЄДРСР <doc_id>»
у колонці title (нові постанови з дайджесту ВП ВС), завантажуються з ЄДРСР через edrsr_vybirka.py (має лежати поруч);
шляхи до реєстрів — параметрами --reg / --reg-vpvs.

Використання:
    python3 praktyka_poshuk.py "фраза або регулярний вираз" [--vpvs] [--folder 3дп|2дп|1дп|залишення|зміна|скасування]
                                [--qual "п. 2"] [--from 2025] [--do 2024] [--topic T02] [--max 15] [--context 1]
                                [--povnyi] [--limit 120] [--offset 0]
Приклади:
    python3 praktyka_poshuk.py "суддівськ\\w* помилк" --from 2024
    python3 praktyka_poshuk.py "навантаженн" --qual "п. 2" --folder залишення
    python3 praktyka_poshuk.py "навантаженн" --vpvs --topic T02 --reg-vpvs ../postanovi_vp-vs-monitoring/indeks/Реєстр_постанов_ВП_ВС.csv

Реєстр рішень ВРП — «Реєстр_рішень_ВРП.csv» (sdi-tools, поруч зі скриптом). Реєстр постанов ВП ВС —
«Реєстр_постанов_ВП_ВС.csv» з репозиторію postanovi_VP-VS-monitoring (тека indeks; його щодня оновлює дайджест).
Скрипт завантажує лише ті тексти, які проходять фільтри, кешує їх у ./_cache і друкує
нумеровані пункти, де трапляється фраза, з реквізитами для цитування.

Межі виводу (з 1.4): переглядаються найсвіжіші --limit актів після фільтрів (зі зсувом --offset), пошук
зупиняється після --max актів зі збігами; підсумок називає, скільки актів прочитано і скільки недоступно. Якщо
прочитано не всі акти після фільтрів, висновок «практики немає» робити не можна — лише «у переглянутих не знайдено».
Номер пункту — лише кандидат: перед цитуванням звірити з текстом акта; «п. —» означає лише «номер не розпізнано».
"""
import argparse, collections, csv, datetime as dt, hashlib, html, os, re, subprocess, sys, tempfile, zipfile
import concurrent.futures as cf
import itertools

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '_cache')

L = r'[A-Za-zА-ЯІЇЄҐа-яіїєґ’\'`ʼ0-9]'                # літера чи цифра (як у convert() до 1.5.0)
MEZHA_PISLIA = re.compile(r'[,.;:)»”]$')          # кінець попереднього тексту — розділовий знак
MEZHA_PERED = re.compile(r'[A-Za-zА-ЯІЇЄҐа-яіїєґ’\'`ʼ0-9«(“]')   # початок наступного — слово, число, дужка, лапки


# XML 1.0 не допускає U+0001/2. Тільки у внутрішньому кеші DOCX.
JOIN, SPACE = '\x01', '\x02'
RUN = re.compile(r'[\x01\x02]')


def plain(raw):
    return raw.replace(JOIN, '').replace(SPACE, ' ')


def unpack(row, raw):
    if not row.get('_vpvs'):
        return raw
    row['_mezhi'] = {i: b for i, b in enumerate(raw.split('\n\n')) if RUN.search(b)}
    return plain(raw)


def variants(rx, text, raw):
    """Пошук у межах абзацу без перенесення альтернативної нумерації."""
    if not raw:
        return bool(rx.search(text)), False
    # Розмітка знімає лише префікс номера. Не змінювати його.
    prefix = len(plain(raw)) - len(text)
    if prefix < 0 or not plain(raw).endswith(text):
        return bool(rx.search(text)), True
    offset = 0
    while prefix and offset < len(raw):
        prefix -= raw[offset] != JOIN
        offset += 1
    parts = RUN.split(raw[offset:])
    if rx.search(text):
        return True, False
    count = len(parts) - 1
    # Ліміт 64 варіанти на абзац навіть для довільного регулярного виразу.
    if count > 6:
        return any(rx.search(sep.join(parts)) for sep in ('', ' ')), True
    for gaps in itertools.product(('', ' '), repeat=count):
        candidate = parts[0] + ''.join(gap + part for gap, part in zip(gaps, parts[1:]))
        if candidate != text and rx.search(candidate):
            return True, False
    return False, False


def poznachyty(raw, text):
    """Абзац для виводу: ◊ на неоднозначних межах лише в text (абзац без префікса номера) → (рядок, номер неоднозначний).
    Префікс відрізається за чистим текстом, як у variants(): склеєна межа (U+0001) знака не займає, а ◊ — займає, тож
    зріз за довжиною рядка з ◊ (додаток R4 Plus) обрізав початок пункту («аким чином» замість «Таким чином»)."""
    pl = plain(raw)
    if not pl.endswith(text):
        return text, False
    prefix = len(pl) - len(text)
    offset = 0
    while prefix and offset < len(raw):
        prefix -= raw[offset] != JOIN
        offset += 1
    if RUN.search(raw[:offset]):
        return RUN.sub('◊', raw), True
    return RUN.sub('◊', raw[offset:]), False


def convert(path, *, marked=False):
    """Текст DOCX у порядку XML (з 1.5.0; рецензія раунду 3, Н2). Межа run сама по собі пробілу не додає: зміна
    форматування всередині слова («дисцип» + «лінарна», різні rPr) не розриває його; дефіс на межі («судово-» +
    «медична») — справжній. Пробіл додається: (1) після розділового знака перед літерою, цифрою, відкривною дужкою
    чи лапкою — номер пункту буває окремим run («36.» + «16 листопада…»), без пробілу «36.16» читалося б як підпункт
    (990scgc-22-25); (2) між літерами чи цифрами на межі run того самого формату (той самий rPr) — так у постановах,
    конвертованих з PDF, записано перенесення рядка («правосуддя» + «від»; звірка 168 DOCX з Диска 20.12.2026: без
    цього правила склеюються ≈ 45 тис. пар слів у 151 файлі). Межа run іншого формату між літерами (108 місць на
    168 файлах) — або слово з виділеною частиною («д» + «исциплінарне»), або дві частини («Суду» + «ПОСТАНОВИЛА:»):
    склеюється, лише якщо склеєне слово є в тексті цього ж документа, інакше — пробіл. Табуляція й розрив рядка —
    пробіл."""
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(path) as archive:
        xml = archive.read('word/document.xml')
    try:
        doc = ET.fromstring(xml)
    except ET.ParseError as err:
        # Мінімальні приклади старого конвертера не оголошують простір назв.
        if b'<w:document>' not in xml or b'xmlns:w' in xml:
            raise ValueError('некоректний XML') from err
        try:
            doc = ET.fromstring(xml.replace(b'<w:document>', b'<w:document xmlns:w="urn:w">', 1))
        except ET.ParseError as exc:
            raise ValueError('некоректний XML') from exc
    ns = doc.tag.rpartition('}')[0] + '}'
    markers = {'tab': ' ', 'br': ' ', 'cr': ' ', 'noBreakHyphen': '-'}

    def visible(node):
        # Не дублювати вкладені абзаци текстових блоків і вилучені редакції.
        for child in node:
            if child.tag not in (ns + 'p', ns + 'del', ns + 'moveFrom'):
                yield child
                yield from visible(child)

    abzatsy = []                    # абзац — список частин: рядок або None (межа run іншого формату — вирішити далі)
    for paragraph in doc.iter(ns + 'p'):
        parts, run_kliuch, poperednii_kliuch, novyi_run, ostannii = [], b'', None, False, ''
        for node in visible(paragraph):
            if not node.tag.startswith(ns):
                continue
            name = node.tag[len(ns):]
            if name == 'r':
                rpr = node.find(ns + 'rPr')
                run_kliuch, novyi_run = (ET.tostring(rpr) if rpr is not None else b''), True
            elif name == 't':
                t = node.text or ''
                if not t:
                    continue
                if ostannii:
                    if MEZHA_PISLIA.search(ostannii) and MEZHA_PERED.match(t):
                        parts.append(' ')
                    elif novyi_run and re.search(L + '$', ostannii) and re.match(L, t):
                        # той самий формат — перенесення рядка PDF; інший — або зміна формату всередині слова,
                        # або межа слів (заголовок жирним після рядка): вирішує словник документа
                        parts.append(' ' if run_kliuch == poperednii_kliuch else None)
                parts.append(t)
                ostannii, poperednii_kliuch, novyi_run = t, run_kliuch, False
            elif name in markers:
                parts.append(markers[name])
                ostannii = markers[name]
        abzatsy.append(parts)
    slova = collections.Counter(w.lower() for parts in abzatsy
                                for w in re.findall(L + '+', ''.join(x if x is not None else ' ' for x in parts)))
    out = []
    for parts in abzatsy:
        tekst, encoded = '', []
        for i, x in enumerate(parts):
            if x is None:
                livo = re.search(L + '+$', tekst).group(0)
                pravo = re.match(L + '+', next(y for y in parts[i + 1:] if y is not None)).group(0)
                x = '' if slova[(livo + pravo).lower()] else ' '
                encoded.append(SPACE if x else JOIN)
            else:
                encoded.append(x)
            tekst += x
        text = ' '.join((''.join(encoded) if marked else tekst).split())
        if text:
            out.append(text)
    return '\n\n'.join(out)


def edrsr_id(row):
    m = re.match(r'ЄДРСР\s+(\d+)', row.get('title') or '')
    return m.group(1) if m else (row.get('edrsr') or None)


NEDOSTUPNI = {}   # id акта → причина, чому текст недоступний (№ 5)


def zapysaty_atomarno(path, s):
    tmp = path + '.tmp%d' % os.getpid()
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(s)
    os.replace(tmp, path)


def kesh(path):
    """Текст із кешу або None: порожній чи пробільний кеш (старі версії записували його після збою) — як відсутній."""
    if os.path.exists(path):
        s = open(path, encoding='utf-8', errors='replace').read()
        if s.strip():
            return s
    return None


def prefetch_edrsr(rows):
    """Завантажує тексти постанов з ЄДРСР (за doc_id) одним запуском edrsr_vybirka.py; кешує _cache/edrsr_<id>.txt."""
    need = [r for r in rows if not r.get('id') and edrsr_id(r) and
            kesh(os.path.join(CACHE, f'edrsr_{edrsr_id(r)}.txt')) is None]
    if not need:
        return
    ev = os.path.join(HERE, 'edrsr_vybirka.py')
    if not os.path.exists(ev):
        print('Немає edrsr_vybirka.py поруч — постанови з позначкою «ЄДРСР» пропущено (отримайте його окремою командою: bash get.sh <дозволений sha256 edrsr.py>; у проєкті «СДІ» — п. 3 інструкції).')
        for r in need:
            NEDOSTUPNI[edrsr_id(r)] = 'немає edrsr_vybirka.py'
        return
    years = sorted({int(r['date'][-4:]) for r in need})
    tmp = os.path.join(CACHE, '_edrsr')
    os.makedirs(tmp, exist_ok=True)
    ids = ','.join(edrsr_id(r) for r in need)
    tsv = os.path.join(tmp, 'docs.tsv')
    for cmd in (['doc', '--id', ids, '--years', f'{years[0]}-{min(years[-1] + 1, dt.date.today().year)}', '--out', tsv],
                ['texts', '--in', tsv, '--dir', tmp]):
        k = subprocess.run([sys.executable, '-I', ev, *cmd], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if k.returncode:   # з 1.4: збій ЄДРСР — у перелік недоступних, а не мовчазний нуль збігів
            prychyna = f"edrsr_vybirka.py {cmd[0]}: код {k.returncode}; " + (k.stderr.strip().splitlines() or [''])[-1][:200]
            for r in need:
                NEDOSTUPNI.setdefault(edrsr_id(r), prychyna)
            if cmd[0] == 'doc':
                return
    for r in need:
        i = edrsr_id(r)
        src = os.path.join(tmp, i + '.txt')
        if not os.path.exists(src):
            NEDOSTUPNI.setdefault(i, 'ЄДРСР не повернув текст')
            continue
        lines = [re.sub(r'\s+', ' ', l).strip() for l in open(src, encoding='utf-8', errors='replace')]
        t = '\n\n'.join(l for l in lines if l)
        if t.strip():
            zapysaty_atomarno(os.path.join(CACHE, f'edrsr_{i}.txt'), t)
        else:
            NEDOSTUPNI.setdefault(i, 'порожній текст ЄДРСР')


def format_faila(f, ext):
    """Перевірка завантаженого файла (№ 5): HTML-сторінка Google (вірус-сканер, квота, доступ) зі статусом 200
    чи обрізаний файл не мають іти в конвертер. Повертає причину або ''."""
    try:
        poch = open(f, 'rb').read(512)
    except OSError as e:
        return f'файл не прочитано ({e})'
    if not poch:
        return 'порожній файл'
    if poch.lstrip()[:15].lower().startswith((b'<!doctype html', b'<html')):
        return 'замість файла — HTML-сторінка'
    if ext == '.docx' and not zipfile.is_zipfile(f):
        return 'DOCX пошкоджений (не ZIP)'
    if ext == '.pdf' and not poch.startswith(b'%PDF'):
        return 'PDF пошкоджений (немає заголовка %PDF)'
    if ext == '.doc' and not poch.startswith(b'\xd0\xcf\x11\xe0') and not zipfile.is_zipfile(f):
        return 'DOC пошкоджений (невідомий формат)'
    if ext == '.rtf' and not poch.startswith(b'{\\rtf'):
        return 'RTF пошкоджений'
    return ''


def text_of(row):
    """Текст акта або '' (тоді причина — у NEDOSTUPNI). Кеш — лише непорожній текст, запис атомарний (№ 5)."""
    os.makedirs(CACHE, exist_ok=True)
    if not row.get('id'):
        i = edrsr_id(row)
        p = os.path.join(CACHE, f'edrsr_{i}.txt') if i else ''
        s = kesh(p) if p else None
        if s is None:
            NEDOSTUPNI.setdefault(i or row.get('case', '?'), 'текст ЄДРСР не отримано')
        return s or ''
    # Старий .vpvs2.txt не зберігає неоднозначні межі run.
    t = os.path.join(CACHE, row['id'] + ('.vpvs3.txt' if row.get('_vpvs') else '.txt'))
    s = kesh(t)
    if s is not None:
        return unpack(row, s)
    # 1.6.2: завантаження й конвертація — у власній тимчасовій теці; зі спільним файлом інший процес, що завантажував той самий
    # акт, міг обрізати його посеред читання, і частина тексту видавалася за повний (збіг губився без попередження)
    with tempfile.TemporaryDirectory(prefix='_zavantazhennia_', dir=CACHE) as teka:
        s = zavantazhyty_tekst(row, teka)
    if not s:
        return ''
    zapysaty_atomarno(t, s)
    return unpack(row, s)


def zavantazhyty_tekst(row, teka):
    """Файл акта з Диска → текст у теці teka (внутрішній формат) або '' (тоді причина — у NEDOSTUPNI)."""
    ext = os.path.splitext(row['title'])[1].lower()
    f = os.path.join(teka, row['id'] + ext)
    k = subprocess.run(['curl', '-sS', '-f', '-L', '-m', '120', '-o', f, '-w', '%{http_code}',
                        f"https://drive.usercontent.google.com/download?id={row['id']}&export=download&confirm=t"],
                       capture_output=True, text=True)
    if k.returncode:
        NEDOSTUPNI[row['id']] = f"завантаження з Диска: curl {k.returncode}, HTTP {k.stdout.strip() or '?'}"
        return ''
    vada = format_faila(f, ext)
    if vada:
        NEDOSTUPNI[row['id']] = vada
        return ''
    if row.get('_vpvs'):
        try:
            s = convert(f, marked=True)
        except (zipfile.BadZipFile, KeyError, ValueError) as e:
            NEDOSTUPNI[row['id']] = f'DOCX не розібрано ({e})'
            return ''
    elif ext == '.docx':
        k = subprocess.run(['pandoc', f, '-t', 'plain', '--wrap=none'], capture_output=True)
        s = k.stdout.decode('utf-8', 'replace') if k.returncode == 0 else ''
        if k.returncode:
            NEDOSTUPNI[row['id']] = f'pandoc: код {k.returncode}'
    elif ext == '.pdf':
        k = subprocess.run(['pdftotext', '-layout', f, '-'], capture_output=True)
        s = k.stdout.decode('utf-8', 'replace') if k.returncode == 0 else ''
        if k.returncode:
            NEDOSTUPNI[row['id']] = f'pdftotext: код {k.returncode}'
    else:
        out = os.path.join(teka, 'txt')
        k = subprocess.run(['soffice', '--headless', '--convert-to', 'txt:Text (encoded):UTF8', '--outdir', out, f],
                           capture_output=True)
        p = os.path.join(out, os.path.splitext(os.path.basename(f))[0] + '.txt')
        s = open(p, encoding='utf-8', errors='replace').read() if k.returncode == 0 and os.path.exists(p) else ''
        if not s:
            NEDOSTUPNI[row['id']] = f'soffice: код {k.returncode}' + ('' if os.path.exists(p) else ', текст не створено')
    if not s.strip():
        NEDOSTUPNI.setdefault(row['id'], 'порожній текст після конвертації')
        return ''
    return s


# --- номери пунктів (№ 3) ---
# «12. Текст», «3.Текст», «2.1. Текст»; не «12.03.2024» (після крапки — пробіл або літера, лапки, дужка)
NOMER = re.compile(r'^\s{0,4}(\d{1,3})\.(?:(\d{1,3})\.?)?(?:\s+|(?=[«"“„(\'A-Za-zА-ЯІЇЄҐа-яіїєґ]))(?=\S)(.*)$', re.S)


ZUPYNKA = re.compile(r'^(?:Керуючись|На підставі|ПОСТАНОВИ|УХВАЛИ|ВИРІШИ|П О С Т А Н О В|Головуючий|Суддя-доповідач|Судді:)')


def zaholovok(t):
    """Блок без номера, після якого абзаци вже не продовжують попередній пункт: назва розділу («Позиція Великої
    Палати…», «УСТАНОВИЛА:»), резолютивна частина, підписи."""
    t = t.strip()
    return bool(ZUPYNKA.match(t) or (len(t) <= 150 and not re.search(r'[.;,:!?…»"”)]$', t))
                or (t.endswith(':') and len(t) <= 60 and t.upper() == t))


def prodovzhyty(ps):
    """Постанови ВП ВС: пункт часто має кілька абзаців, а в текстах ЄДРСР і DOCX кожен абзац — окремий блок без номера.
    Такий абзац після пункту N (до заголовка, «Керуючись…», резолютивної частини чи підписів) — «N (продовження)».
    Номер продовження — з послідовності, не з тексту: перед цитуванням звірити межі пункту з актом (з 1.4.1)."""
    out, n = [], ''
    for num, t in ps:
        if num:
            n = num
            out.append((num, t))
        elif zaholovok(t):
            n = ''
            out.append(('', t))
        else:
            out.append((f'{n} (продовження)' if n else '', t))
    return out


def rozmityty(bloky):
    """[(номер, текст)] з блоків тексту. Номер приймається, лише якщо він продовжує нумерацію: наступний за
    останнім (з пропуском — теж, бо інакше текст поглинув би попередній пункт), або підпункт «2.1.» поточного
    пункту 2. Дата («12.03.2024»), елемент переліку чи повтор номера («1.», «2.» усередині п. 12) номером пункту
    не стають: '' — «номер не розпізнано», маркер лишається в тексті."""
    out, ost, seen = [], 0, set()
    for b in bloky:
        m = NOMER.match(b)
        if m:
            n, pid, tekst = int(m.group(1)), m.group(2), m.group(3).strip()
            if pid is None and n > ost and (n <= ost + 20 or ost == 0):
                out.append((str(n), tekst)); ost = n; continue
            if pid is not None and n == ost and (n, int(pid)) not in seen:
                seen.add((n, int(pid)))
                out.append((f'{n}.{int(pid)}', tekst)); continue
        out.append(('', b.strip()))
    return out


def paragraphs(s):
    """[(номер пункту або '', текст)] — пункти нумерованих списків pandoc: '12.  Текст' (з 1.4 — через rozmityty)."""
    bloky, cur = [], []
    for line in s.splitlines():
        if NOMER.match(line) and not line.startswith('     '):
            if cur:
                bloky.append(' '.join(cur))
            cur = [line.strip()]
        elif line.strip():
            if cur and line.startswith('    '):
                cur.append(line.strip())
            else:
                if cur:
                    bloky.append(' '.join(cur))
                cur = [line.strip()]
        elif cur:
            bloky.append(' '.join(cur)); cur = []
    if cur:
        bloky.append(' '.join(cur))
    return rozmityty(bloky)


def paragraphs_vpvs(s):
    return prodovzhyty(rozmityty([p for p in s.split('\n\n') if p.strip()]))


ROZDIL = re.compile(r'^(?:Короткий зміст|Доводи|Аргументи|Позиці|Оцінк|Мотив|Висновк|Обставин|Фактичні|Установлен|'
                    r'Встановлен|Пояснення|Відзив|Релевантн|Застосовн|Нормативн|Джерела права|Рух справи|Щодо|Стосовно)'
                    r'[^.;:]{0,140}$')


def rozdil(ps, i):
    """Назва розділу акта перед пунктом i — найближчий короткий абзац без номера й крапки, що починається з
    типового слова заголовка («Доводи скаржника», «Позиція Великої Палати…», «Щодо доводів…»): підказка, чиї це
    слова (№ 3), а не встановлений автор. '' — не визначено."""
    for j in range(i - 1, -1, -1):
        n, p = ps[j]
        if not n and ROZDIL.match(p.strip()) and not p.strip().isupper() and not re.search(r'[№\d]', p):
            return p.strip()
    return ''


# --- кваліфікація за ч. 1 ст. 106 (№ 6) ---
def kvalif_zbih(k, pole):
    """Точний код («п. 1») або його підпункт («п. 1 «а»») у переліку через «;». «п. 1» не охоплює «п. 19» чи
    «п. 10». Та сама умова — у smysl_poshuk.py (Pokazhchyk.maska)."""
    k = (k or '').strip()
    return any(c.strip() == k or c.strip().startswith(k + ' ') for c in (pole or '').split(';'))


def zvirena_pidstava(rows, path=None):
    """1.9.0 (№ 415): підстава, звірена за текстом рішення, замість автоматичної qual_106 → кількість таких рядків. Рішення
    визначають номер і дата разом. Викликати після bez_pomylkovykh(): підпис рядка (ua_dubli.csv) рахується з полів реєстру.
    1.10.0: obsiah «лише п. 2» — звірено тільки цей пункт («п. 2» чи «не п. 2»), інші коди лишаються з реєстру; rezultat —
    лише для рядків, де результат у реєстрі порожній. Окремі думки мають той самий номер — їх не змінювати."""
    path = path or os.path.join(HERE, 'Реєстр_ВРП_звірена_підстава.csv')
    if not os.path.exists(path):
        return 0
    kl = lambda x: (re.sub(r'\s+', '', x.get('number') or ''), (x.get('date') or '').strip())
    with open(path, encoding='utf-8-sig', newline='') as f:
        tabl = {kl(x): x for x in csv.DictReader(f)}
    n = 0
    for r in rows:
        z = tabl.get(kl(r))
        if not z or 'окремі' in (r.get('folder') or '').lower():
            continue
        if not (r.get('result') or '').strip() and (z.get('rezultat') or '').strip():
            r['result'] = z['rezultat'].strip()
        q = (z.get('qual_zvirena') or '').strip()
        if not q:
            continue
        r['_qual_reiestru'], r['_zvireno'] = r.get('qual_106', ''), z
        if z.get('obsiah') == 'лише п. 2':
            kody = [c.strip() for c in (r.get('qual_106') or '').split(';') if c.strip() and c.strip() != 'п. 2']
            if q == 'п. 2':
                nom = lambda c: int(re.search(r'\d+', c)[0]) if re.search(r'\d', c) else 99
                kody = sorted(kody + ['п. 2'], key=nom)
            q = '; '.join(kody)
        r['qual_106'] = q
        n += 1
    return n


def poznachka_zvirky(r):
    """1.10.0: що саме звірено за текстом рішення — для виводу поряд із кваліфікацією."""
    z = r.get('_zvireno')
    if not z:
        return ''
    if z.get('obsiah') != 'лише п. 2':
        return ' — звірено за текстом'
    return ' — п. 2 звірено за текстом' if z['qual_zvirena'].strip() == 'п. 2' else ' — п. 2 за текстом не підтверджено'


def norm_kvalif(k):
    """1.8.0: «п.4», «пункт 4», «4» → «п. 4»; «п.1а», «п. 1 "а"» → «п. 1 «а»»."""
    m = re.fullmatch(r'(?:п|пункт)?\.?\s*(\d{1,2})\s*(?:[,;]?\s*(?:пп?\.?|підп\.?|підпункт)?\s*["\'«“„]?\s*([а-гґд])\s*["\'»”“]?)?', (k or '').strip(), re.I)
    return (f'п. {int(m[1])}' + (f' «{m[2].lower()}»' if m[2] else '')) if m else (k or '').strip()


def perevirka_filtriv(a, rows):
    """1.8.0: значення фільтра, якого в реєстрі немає зовсім, — помилка запиту, а не «практики немає»."""
    if a.topic:
        a.topic = a.topic.strip().upper().replace('Т', 'T')                  # кирилична «Т»
        ye = {t for r in rows for t in (r.get('topics') or '').split()}
        if a.topic not in ye:
            sys.exit(f'--topic «{a.topic}»: такої теми в реєстрі немає. Є: {", ".join(sorted(ye))} (назви — в Індексі).')
    if a.folder:
        teky = sorted({r['folder'] for r in rows if r.get('folder')})
        if not any(a.folder.lower() in t.lower() for t in teky):
            sys.exit(f'--folder «{a.folder}»: ' + (f'такої теки в реєстрі немає. Є: {", ".join(t for t in teky if "/" not in t)}.' if teky
                                                   else 'у реєстрі ВП ВС тек немає — приберіть фільтр.'))
    if a.qual:
        a.qual = norm_kvalif(a.qual)
        kody = {c.strip() for r in rows for c in (r.get('qual_106') or '').split(';') if c.strip()}
        if not any(kvalif_zbih(a.qual, c) for c in kody):
            nom = lambda c: (int(re.search(r'\d+', c)[0]) if re.search(r'\d', c) else 99, c)
            sys.exit(f'--qual «{a.qual}»: ' + (f'такої кваліфікації в реєстрі немає. Є: {", ".join(sorted(kody, key=nom))}.' if kody
                                               else 'у реєстрі ВП ВС кваліфікації немає — приберіть фільтр.'))
    roky = [int(r['date'][-4:]) for r in rows if (r.get('date') or '')[-4:].isdigit()]
    if roky and ((a.yfrom and a.yfrom > max(roky)) or (a.ydo and a.ydo < min(roky)) or (a.yfrom and a.ydo and a.yfrom > a.ydo)):
        sys.exit(f'--from {a.yfrom or "—"} --do {a.ydo or "—"}: за ці роки актів у реєстрі немає (є {min(roky)}–{max(roky)}).')


# --- реквізити постанов ВП ВС: один документ ЄДРСР — один акт (№ 1) ---
def zghrupuvaty_vpvs(rows):
    """Рядки реєстру ВП ВС з тим самим номером ЄДРСР зводяться в один акт (рядки без номера не зводяться).
    Альтернативні написання зберігаються в '_alt'; якщо номери справи чи провадження розходяться — '_konflikt'
    (формула цитування тоді не друкується, доки розбіжність не розв'язано звіркою з шапкою постанови)."""
    out, po_id = [], {}
    for r in rows:
        i = edrsr_id(r)
        if not i:
            out.append(r); continue
        if i not in po_id:
            po_id[i] = r; r['_alt'] = []; out.append(r); continue
        g = po_id[i]
        g['_alt'].append(r)
        def known(field):
            return {re.sub(r'\s+', '', str(x[field])).upper().replace('С', 'C')
                    for x in [g, *g['_alt']] if str(x.get(field) or '').strip()}
        if any(len(known(field)) > 1 for field in ('case', 'provadzhennia', 'date')):
            g['_konflikt'] = 1
        if not g.get('id') and r.get('id'):
            g['id'], g['title'] = r['id'], r['title']
    return out


# Погодження власника у «ua_vypravlennia.csv» і «ua_dubli.csv» — той самий формат, що й в ua_dysc.py (R_POHODZHENO)
POHODZHENO = re.compile(r'^власник: погоджено \d{2}\.\d{2}\.\d{4}(?: \([^()]+\))?$')


def pidpys_riadka(x):
    """Підпис рядка реєстру, як в ua_dysc.pidpys_riadka (рівність перевіряє тест): за ним «ua_dubli.csv» називає рядок."""
    k = '|'.join((x.get(c) or '').strip() for c in ('org', 'number', 'date', 'about', 'result', 'qual_106', 'title', 'hcj'))
    return hashlib.sha256(k.encode('utf-8')).hexdigest()[:12]


def tablytsia_vyprav(path):
    """Погоджені рядки таблиці виправлень; якщо файлу немає — попередження, бо помилкові номери тоді видаються."""
    if not os.path.exists(path):
        print(f'⚠ Немає {os.path.basename(path)}: рядки реєстру з помилковими номерами не вилучено — номер рішення звірити з текстом.')
        return []
    with open(path, encoding='utf-8-sig', newline='') as f:
        riadky = [{k: (v or '').strip() for k, v in x.items() if isinstance(k, str) and isinstance(v, (str, type(None)))}
                  for x in csv.DictReader(f, delimiter=';')]
    return [x for x in riadky if x.get('id') and POHODZHENO.match(x.get('skhvalyv', ''))]


def bez_pomylkovykh(rows, vypr=None, dubli=None):
    """Рядки реєстру ВРП без записів з помилковими реквізитами → (рядки, [(хибний id, справжній id)]).
    Рядок вилучається, лише коли справжній запис є в тому самому реєстрі; інакше він лишається з позначкою '_pomylka'
    (cite() тоді не дає формули цитування) — щоб текст рішення не зник з пошуку мовчки."""
    def ident(r):   # орган не зазначено — за номером рішення (правило ua_dysc.py: «0» — ВРП, «1дп» — палата)
        n = re.sub(r'\s+', '', r.get('number') or '')
        m = re.search(r'/([123]дп|0)/', n)
        return f"{r.get('org') or (('ВРП' if m[1] == '0' else m[1]) if m else '')}:{n}"
    vypr = tablytsia_vyprav(vypr or os.path.join(HERE, 'ua_vypravlennia.csv'))
    dubli = tablytsia_vyprav(dubli or os.path.join(HERE, 'ua_dubli.csv'))
    perenapr = {x['id']: x['do_id'] for x in vypr if x.get('dia') in ('perenapravyty', 'obiednaty') and x.get('do_id')}
    vybrani = {x['id']: x['pidpys'] for x in dubli if x.get('pidpys')}
    nayavni = {ident(r) for r in rows}
    pidpysy = {pidpys_riadka(r) for r in rows if ident(r) in vybrani}
    out, vylucheno = [], []
    for r in rows:
        i = ident(r)
        if i in perenapr:
            if perenapr[i] in nayavni and perenapr[i] not in perenapr:
                vylucheno.append((i, perenapr[i])); continue
            r['_pomylka'] = perenapr[i]
        elif i in vybrani and vybrani[i] in pidpysy and pidpys_riadka(r) != vybrani[i]:
            vylucheno.append((f"{i} від {r.get('date', '')}", i)); continue
        out.append(r)
    return out, vylucheno


def cite(row):
    if row.get('_pomylka'):
        return (f"⚠ ПОМИЛКОВИЙ НОМЕР у реєстрі ({row.get('number', '')} від {row.get('date', '')}): справжній запис — "
                f"{row['_pomylka']}; формулу цитування не наведено, реквізити звірити з текстом рішення")
    if row.get('_vpvs'):
        i = edrsr_id(row)
        if row.get('_konflikt'):
            vary = '; '.join(f"дата {x.get('date') or '—'}, справа {x.get('case')}, провадження {x.get('provadzhennia') or '—'}"
                             for x in [row] + row.get('_alt', []))
            return (f"⚠ КОНФЛІКТ РЕКВІЗИТІВ: ЄДРСР {i} має в реєстрі кілька записів ({vary}) — формулу цитування "
                    f"не наведено; звірити з шапкою постанови в ЄДРСР")
        pr = f" (провадження № {row['provadzhennia']})" if row.get('provadzhennia') else ''
        return f"ВП ВС, постанова від {row['date']} у справі № {row['case']}{pr}" + (f' [ЄДРСР {i}]' if i else '')
    org = {'ВРП': 'ВРП, рішення', '1дп': '1ДП, рішення', '2дп': '2ДП, рішення', '3дп': '3ДП, рішення'}.get(row['org'], row['org'])
    return f"{org} від {row['date']} № {row.get('number', '')}".strip()


def kliuch_daty(r):
    d = r['date']
    return d[-4:] + d[3:5] + d[:2] if re.match(r'\d\d\.\d\d\.\d{4}$', d or '') else ''


MEZHA = 1200


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('pattern'); ap.add_argument('--folder'); ap.add_argument('--qual')
    ap.add_argument('--from', dest='yfrom', type=int); ap.add_argument('--max', type=int, default=15)
    ap.add_argument('--do', dest='ydo', type=int, help='рік акта до (включно) — для давнішої практики')
    ap.add_argument('--context', type=int, default=0, help='скільки сусідніх абзаців друкувати з кожного боку')
    ap.add_argument('--povnyi', action='store_true', help=f'друкувати абзаци повністю (типово — до {MEZHA} знаків)')
    ap.add_argument('--vpvs', action='store_true', help='шукати в постановах ВП ВС')
    ap.add_argument('--topic', help='код теми: T01…T14 (див. Індекс), фільтр за колонкою topics')
    ap.add_argument('--limit', type=int, default=120, help='скільки найсвіжіших рішень переглянути')
    ap.add_argument('--offset', type=int, default=0, help='пропустити стільки найсвіжіших (наступна «сторінка»)')
    ap.add_argument('--reg', default=os.path.join(HERE, 'Реєстр_рішень_ВРП.csv'))
    ap.add_argument('--reg-vpvs', default=os.path.join(HERE, 'Реєстр_постанов_ВП_ВС.csv'))
    a = ap.parse_args(argv)
    try:
        re.compile(a.pattern, re.I)
    except re.error as e:
        sys.exit(f'Неправильний регулярний вираз «{a.pattern}»: {e}. Дужки, «+», «?», «*» і «.» як звичайні знаки — зі зворотною скісною: «\\(».')
    NEDOSTUPNI.clear()
    if a.vpvs:
        if not os.path.exists(a.reg_vpvs):
            sys.exit(f'Немає {a.reg_vpvs}. Підключіть postanovi_VP-VS-monitoring і передайте --reg-vpvs <клон>/indeks/Реєстр_постанов_ВП_ВС.csv')
        rows = list(csv.DictReader(open(a.reg_vpvs, encoding='utf-8')))
        for r in rows:
            r['_vpvs'] = 1; r.setdefault('folder', ''); r['qual_106'] = r.get('qual_106') or ''
            r['subject'] = r.get('subject', ''); r['title'] = r.get('title') or 'x.docx'
        rows = zghrupuvaty_vpvs(rows)
        konf = [r for r in rows if r.get('_konflikt')]
        if konf:
            print(f"⚠ У реєстрі ВП ВС {len(konf)} документ(и) ЄДРСР з розбіжними номерами справи: "
                  + ', '.join(edrsr_id(r) for r in konf) + ' — формулу цитування для них не наведено.')
    else:
        rows = list(csv.DictReader(open(a.reg, encoding='utf-8')))
    vsogo = len(rows)
    vylucheno = []
    if not a.vpvs:
        rows, vylucheno = bez_pomylkovykh(rows)
        if vylucheno:
            print(f'Вилучено рядків реєстру з помилковими реквізитами: {len(vylucheno)} ('
                  + '; '.join(dict.fromkeys(f'{x} → {y}' for x, y in vylucheno)) + ').')
        zvirena_pidstava(rows)
    perevirka_filtriv(a, rows)
    if a.folder:
        rows = [r for r in rows if a.folder.lower() in r['folder'].lower()]
    if a.qual:
        rows = [r for r in rows if kvalif_zbih(a.qual, r.get('qual_106', ''))]
    if a.yfrom:
        rows = [r for r in rows if r['date'][-4:].isdigit() and int(r['date'][-4:]) >= a.yfrom]
    if a.ydo:
        rows = [r for r in rows if r['date'][-4:].isdigit() and int(r['date'][-4:]) <= a.ydo]
    if a.topic:
        rows = [r for r in rows if a.topic in (r.get('topics') or '').split()]
    rows = [r for r in rows if 'окремі' not in r.get('folder', '').lower() and 'прокурор' not in r.get('folder', '').lower()]
    no_src = [r for r in rows if not r.get('id') and not edrsr_id(r)]
    if no_src:
        print(f"Пропущено {len(no_src)} рядків без джерела тексту: "
              + ', '.join(r.get('title') or r.get('case', '') for r in no_src[:5]) + (' …' if len(no_src) > 5 else ''))
    rows = [r for r in rows if r.get('id') or edrsr_id(r)]
    # стале сортування: дата, далі ID — щоб сторінки --offset не губили і не повторювали акти з однаковою датою (№ 4)
    rows.sort(key=lambda r: (kliuch_daty(r), r.get('id') or edrsr_id(r) or ''), reverse=True)
    pislia_filtriv = len(rows)
    zvireni = sum(r.get('_zvireno', {}).get('obsiah', 'усі пункти') == 'усі пункти' or a.qual == 'п. 2' for r in rows if '_zvireno' in r)
    rows = rows[a.offset:a.offset + a.limit]
    os.makedirs(CACHE, exist_ok=True)
    prefetch_edrsr(rows)
    rx = re.compile(a.pattern, re.I)
    hits = prochytano = pokazano = 0
    incomplete = 0
    nedostupni = []
    with cf.ThreadPoolExecutor(8) as ex:   # паралельне завантаження з Диска
        list(ex.map(text_of, [r for r in rows[:40] if r.get('id')]))
    for r in rows:
        tekst = text_of(r)
        if not tekst:
            nedostupni.append(r); continue
        prochytano += 1
        ps = paragraphs_vpvs(tekst) if r.get('_vpvs') else paragraphs(tekst)
        found = []
        boundaries = r.get('_mezhi', {}) if r.get('_vpvs') else {}
        uncertain_follow = set()
        uncertain = False
        for i, (number, p) in enumerate(ps):
            # Визначаємо походження номера ще до відбору збігів і контексту.
            if 'продовження' in number:
                if uncertain:
                    uncertain_follow.add(i)
            else:
                uncertain = bool(number and i in boundaries and poznachyty(boundaries[i], p)[1])
            hit, limited = variants(rx, p, boundaries.get(i))
            if limited:
                incomplete += 1
                print(f"ПЕРЕГЛЯД НЕПОВНИЙ — {r.get('id')}, абзац {i+1}, не всі межі перевірено. Звірте DOCX.")
            if hit:
                found.append(i)
        if not found:
            continue
        print(f"\n=== {cite(r)} — {r.get('about') or r.get('subject', '')} [{r['result']}; {r.get('qual_106', '')}{poznachka_zvirky(r)}] (id {r.get('id') or edrsr_id(r)})")
        if r.get('_zvireno', {}).get('prymitka'):
            print(f"  [підстава: {r['_zvireno']['prymitka']}]")
        for x in r.get('_alt', []):
            print(f"  інший запис реєстру з тим самим ЄДРСР: справа {x.get('case')}, провадження {x.get('provadzhennia') or '—'}, файл {x.get('title')}")
        for i in found[:3]:
            rz = rozdil(ps, i)
            if rz:
                print(f"  [розділ: «{rz[:120]}»]")
            for j in range(max(0, i - a.context), min(len(ps), i + a.context + 1)):
                n, p = ps[j]
                if j in uncertain_follow:
                    n = '— (продовження, неоднозначний номер, звірте DOCX)'
                if j in boundaries:
                    print(f'  [абзац {j+1} · ◊ позначає неоднозначну межу. Лише кандидат, звірте DOCX перед цитуванням]')
                    if n and 'продовження' not in n:
                        shown, neodnoznachnyi = poznachyty(boundaries[j], p)
                        if neodnoznachnyi:
                            n = '— (неоднозначний номер, звірте DOCX)'
                    else:
                        shown = RUN.sub('◊', boundaries[j])
                    p = shown
                vyvid = p if a.povnyi or len(p) <= MEZHA else p[:MEZHA] + f' […скорочено: ще {len(p) - MEZHA} знаків; --povnyi]'
                print(f"  п. {n or '— (номер не розпізнано)'}: {vyvid}")
            pokazano += 1
        if len(found) > 3:
            print(f"  … ще {len(found) - 3} збіг(и) в цьому акті не показано (звузьте вираз або відкрийте текст акта)")
        hits += 1
        if hits >= a.max:
            break
    nedostupni_id = [r.get('id') or edrsr_id(r) for r in nedostupni]
    print(f"\nПідсумок: у реєстрі {vsogo}; після фільтрів {pislia_filtriv}; узято {len(rows)} "
          f"(від найновіших, зсув {a.offset}, --limit {a.limit}); прочитано {prochytano}; недоступно {len(nedostupni)}; "
          f"зі збігами {hits}; показано уривків {pokazano}.")
    if a.qual and not a.vpvs:
        print(f"Підстава «{a.qual}»: звірено за текстом — {zvireni} з {pislia_filtriv}; решта — автоматична колонка реєстру "
              "(могла врахувати пункт, за яким справу лише відкрито чи який не підтверджено): перевірити в мотивувальній частині.")
    if nedostupni:
        print('Недоступні тексти: ' + '; '.join(f"{i} — {NEDOSTUPNI.get(i, 'текст не отримано')}" for i in nedostupni_id[:20])
              + (' …' if len(nedostupni) > 20 else ''))
    if prochytano < pislia_filtriv or incomplete:
        prychyny = [f'обмежено перебір у {incomplete} абзацах'] if incomplete else []
        if hits >= a.max:
            prychyny.append(f'зупинено після --max {a.max} актів зі збігами')
        if a.offset or a.offset + a.limit < pislia_filtriv:
            prychyny.append(f'взято акти {a.offset + 1}–{a.offset + len(rows)} з {pislia_filtriv}')
        if nedostupni:
            prychyny.append(f'{len(nedostupni)} текстів недоступні')
        print('ПЕРЕГЛЯД НЕПОВНИЙ (' + '; '.join(prychyny) + f'): прочитано {prochytano} з {pislia_filtriv}. '
              'Висновок «практики немає» не допускається — лише «у переглянутих актах не знайдено»; '
              'решта — --offset, --do чи вужчі фільтри.')
    return {**({'nepovni_abzatsy': incomplete} if incomplete else {}), **({'vylucheno': len(vylucheno)} if vylucheno else {}), 'pislia_filtriv': pislia_filtriv, 'uziato': len(rows), 'prochytano': prochytano,
            'nedostupno': len(nedostupni), 'zi_zbihamy': hits, 'pokazano': pokazano}


if __name__ == '__main__':
    main()
