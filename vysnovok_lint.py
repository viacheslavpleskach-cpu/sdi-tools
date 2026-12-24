#!/usr/bin/env python3
"""vysnovok_lint.py — перевірка оформлення висновку ВРП і механічні автоправки. Версія 1.4 (24.12.2026).

Версія 1.4 (24.12.2026; реєстр пропозицій, № 366): звірка реквізитів усередині висновку попередньої перевірки (--typ poperednia, vidkryttia):
підстава в пропозиції — її пункт статті 44 чи 45, вид пропозиції й підсумкові формули розділу ІІІ; номери й дати скарг, ПІБ і суди суддів,
ПІБ скаржника — таблиця першої сторінки й пропозиція; номер справи з підсумкової формули — чи є він раніше в тексті. З матеріалами
(скарга, штамп, протокол розподілу, список ВККСУ) нічого не звіряється: однакову помилку в таблиці й пропозиції скрипт не помітить.
Версія 1.3 (24.12.2026; повний аудит 23.12.2026, № 15): у кінці звіту сказано, чого скрипт не звіряє.
Версія 1.2 (22.12.2026; реєстр пропозицій, № 311): --typ skarga — висновок на скаргу на рішення палати і файл рекомендацій до розділу IV; прогалини, дати
й «наступні запити» перевіряються і у вкладених переліках (раніше переліки пропускалися).
1.1 (01.12.2026): fix вирівнює підзаголовки ліворуч. 1.0 (28.11.2026).

Автор: В'ячеслав Плескач. Доповнює vrp_lint.py (мова, звід редагування): тут — оформлення за постійними
правилами інспектора (скіл «vysnovok-poperednia-perevirka», «Постійне оформлення»; правила від 24.10, 26.11.2026)
і кілька механічних текстових замін.

  python3 -I vysnovok_lint.py check <висновок.docx> [--typ poperednia|vidkryttia|po-suti|skarga] [--json звіт.json]
  python3 -I vysnovok_lint.py fix   <висновок.docx> <вихід.docx> [--typ …]

--typ: poperednia (за замовчуванням; основний текст 13 пт), vidkryttia (висновок з пропозицією відкрити справу:
кегль 14, дати словами, норми повністю), po-suti (висновок по суті: кегль 14),
skarga (висновок на скаргу на рішення палати або рекомендації до розділу IV з build_vysnovok_skarga.py: кегль 14, дати словами,
норми повністю, підзаголовки двох рівнів, позначки [[…]], дослівні повтори речень між пунктами). --vidkryttia = --typ vidkryttia.

check — звіт без змін у файлі.
fix   — 1) оформлення напряму (без режиму правок): назви розділів І–ІІІ великими літерами, поля 3 / 1 / 2 / 2 см,
           жовтий маркер для «[ПОТРЕБУЄ ДОЗАПОВНЕННЯ: …]», автор у властивостях,
           вирівнювання підзаголовків ліворуч (з 1.1);
        2) механічні текстові заміни в режимі правок (автор «Лінтер СДІ»; через pravky_tools.py, який має лежати поруч):
           «наступні запити» → «такі запити»; прямий апостроф → ’; « - » між словами → « – »; подвійні пробіли;
           з --typ vidkryttia чи skarga — дати «14.07.2026 [року]» → «14 липня 2026 року»
           поза таблицею й цитатами.
        Решта (відступи пунктів і цитат, шрифт і нумерація підзаголовків, скорочення «ч. 1 ст. 45» у висновку про відкриття) — у звіті:
        відмінок і контекст вирішує людина.
Дослівні цитати (абзаци цитат, курсив, «…» від 8 слів) текстовими замінами не змінюються, крім технічних
(апостроф, тире, пробіли).
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, zipfile
import docx
from docx.shared import Cm
from docx.enum.text import WD_COLOR_INDEX, WD_ALIGN_PARAGRAPH

MON = ['січня', 'лютого', 'березня', 'квітня', 'травня', 'червня', 'липня', 'серпня', 'вересня', 'жовтня', 'листопада', 'грудня']
TITLE_RX = re.compile(r'^(І{1,3}|[ІI]V|V)\.\s+\S')
SUBHEADS = ('Загальні принципи', 'Застосування загальних принципів у цій справі')
MINOR_HEADS = ('Зміст скарги', 'Зміст дисциплінарної скарги', 'Зміст дисциплінарних скарг', 'Позиція судді', 'Позиція суддів', 'Пояснення судді')
GAP_RX = re.compile(r'\[ПОТРЕБУЄ ДОЗАПОВНЕННЯ[^\]]*\]')
DATE_RX = re.compile(r'(?<![\d./№-])(\d{1,2})\.(\d{2})\.((?:19|20)\d\d)(\s+року)?(?![\d/])')
SHORT_RX = re.compile(r'(?<![А-Яа-яІіЇїЄєҐґ])(?:п\.\s*\d+\s+)?ч\.\s*\d+\s+ст\.\s*\d+')
AUTHOR = "В'ячеслав Плескач"


def is_numbered(p):
    ppr = p._p.pPr
    if ppr is not None and ppr.numPr is not None:
        return True
    s = p.style
    while s is not None:
        if s.element.pPr is not None and s.element.pPr.numPr is not None:
            return True
        s = s.base_style
    return False


def eff(p, attr):
    v = getattr(p.paragraph_format, attr)
    s = p.style
    while v is None and s is not None:
        v = getattr(s.paragraph_format, attr); s = s.base_style
    return v


def body_paras(d, typ=''):
    """Основний текст — від назви розділу «І. …» до кінця (шапка й таблиця першої сторінки не перевіряються).
    Файл рекомендацій до розділу IV (typ skarga) назв розділів не має — тоді весь текст."""
    out, on = [], typ == 'skarga' and not any(TITLE_RX.match(p.text.strip()) for p in d.paragraphs)
    for el in d.element.body.iterchildren():
        if not el.tag.endswith('}p'):
            continue
        p = docx.text.paragraph.Paragraph(el, d._body)
        if not on and TITLE_RX.match(p.text.strip()):
            on = True
        if on:
            out.append(p)
    return out


def is_quote(p):
    t = p.text.strip()
    if not t or is_numbered(p):
        return False
    li = eff(p, 'left_indent')
    italic = sum(len(r.text) for r in p.runs if r.italic) > 0.6 * max(1, len(t))
    return (li is not None and li.cm > 0.5) or italic or t.startswith('«') or t.startswith('…') or t.startswith('<…>')


def num_id(p):
    ppr = p._p.pPr
    if ppr is not None and ppr.numPr is not None and ppr.numPr.numId is not None:
        lvl = ppr.numPr.ilvl.val if ppr.numPr.ilvl is not None else 0
        return (ppr.numPr.numId.val, lvl)
    return ('style', 0)


SIGN_RX = re.compile(r'(Дисциплінарний інспектор|Вищої ради правосуддя\s)')


def subhead_level(p):
    """Підзаголовок висновку на скаргу: 1 — жирний курсив з підкресленням, 2 — курсив з підкресленням, 0 — не підзаголовок."""
    runs = [r for r in p.runs if r.text.strip()]
    if not runs or is_numbered(p) or not all(r.italic and r.underline for r in runs):
        return 0
    return 1 if all(r.bold for r in runs) else 2


def povtory(ps):
    """Речення від 80 знаків, що дослівно трапляються у двох пунктах (цитати в лапках і назви актів не враховуються)."""
    seen, out = {}, []
    for i, p in enumerate(ps, 1):
        if subhead_level(p):
            continue
        t = re.sub(r'\s+', ' ', p.text.replace('\xa0', ' ')).strip()
        for s in re.split(r'(?<=[.;!?])\s+(?=[А-ЯІЇЄҐ«])', t):
            s = s.strip(' .;')
            if len(s) < 80 or s.startswith('«'):
                continue
            if s in seen and seen[s] != i:
                out.append((i, seen[s], s))
            seen.setdefault(s, i)
    return out


# ---------------------------------------------------------------- звірка реквізитів усередині висновку (з 1.4)
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
# підстави за текстом: пропозиція і підсумкова формула («Посібник_стилю_висновків.md», розд. 5.4, 5.5)
PIDSTAVY = [
    ('44.2', re.compile(r'(?:не міст(?:ить|ять)|відсутні) (?:жодних )?відомост(?:ей|і) про ознаки дисциплінарного проступку')),
    ('44.3', re.compile(r'не міст(?:ить|ять)[^.]{0,120}?посилан\w+ на фактичні дані')),
    ('44.6', re.compile(r'ґрунту(?:ється|ються) лише на доводах, (?:що|які) можуть бути перевірені виключно судом вищої інстанції')),
    ('45.1', re.compile(r'вже були предметом перевірки (?:та|і) розгляду')),
    ('45.2', re.compile(r'(?:закінчився|сплив) (?:встановлений|визначений) законом строк')),
    ('45.3', re.compile(r'спонукання судді до ухвалення певного')),
    ('45.4', re.compile(r'звод(?:и|я)ться (?:лише )?до незгоди (?:із|з) судов')),
]
PUNKTY_RX = re.compile(r'пункт(?:и|ів|у|ом|ами)?\s+((?:\d+(?:\s*(?:,|і|й|та)\s*)?)+)\s*частини першої статті (44|45)\b')
PIDSUMOK_RX = re.compile(r'(?:З наявних матеріалів|За таких обставин|З огляду|З урахуванням|[УВ]раховуючи|Отже|Таким чином|Тому)\b')
ZAPER_RX = re.compile(r'(?:відсутні|немає) підстав|не можна (?:дійти|зробити) висновк')
SKARGA_RX = re.compile(r'(?<![\w/-])((?:[А-ЯІЇЄҐ]\s?-\s?)?\d+/\d+/\d+-\d{2})(?![\w/])')
SLOVO = r"[А-ЯІЇЄҐ][а-яіїєґ’']+"
OSOBA_TABL_RX = re.compile(rf"({SLOVO}(?:-{SLOVO})?)\s+({SLOVO})\s+({SLOVO})")
OSOBA_PROP_RX = re.compile(rf"({SLOVO}(?:-{SLOVO})?)\s+(?:([А-ЯІЇЄҐ])\.\s?([А-ЯІЇЄҐ])\.|([А-ЯІЇЄҐ])[а-яіїєґ’']+\s+([А-ЯІЇЄҐ])[а-яіїєґ’']+(?:ича|івни|ївни|вни)\b)")
SPRAVA_RX = re.compile(r'№\s*((?:[\w-]+/)?\d+/\d+(?:/\d+)?(?:-[а-яіїєґ]+)?)')


def tekst_vuzla(el):
    """Текст вузла з прийнятими правками: у p.text немає вставок режиму рецензування, а вилучене (w:delText) не потрібне."""
    out = []
    for x in el.iter():
        if x.tag == W + 't':
            out.append(x.text or '')
        elif x.tag in (W + 'tab', W + 'br', W + 'cr'):
            out.append(' ')
        elif x.tag == W + 'noBreakHyphen':
            out.append('-')
    return re.sub(r'\s+', ' ', ''.join(out).replace('\xa0', ' ').replace('\u2011', '-')).strip()


def tablytsia(d):
    """Поля таблиці першої сторінки → {'skarzhnyk' | 'skarga' | 'suddia' | 'propozytsiia': [абзаци]}; значення — у клітинках під назвою,
    аж до рядка з наступною назвою (кілька скарг бувають окремими рядками таблиці)."""
    nazvy = (('skarzhnyk', 'Скаржник'), ('skarga', 'Дисциплінарна скарга'), ('suddia', 'Суддя/судді'), ('propozytsiia', 'Пропозиція'))
    out = {}
    for t in d.tables:
        polia = {}                                            # стовпчик → поле, назва якого стоїть вище
        for r in t.rows:
            nove = {}
            for j, c in enumerate(r.cells):
                n = c.text.strip()
                k = next((k for k, pochatok in nazvy if n.startswith(pochatok) and len(n) < 40), 'inshe' if n.startswith('Акт про') and n.endswith(':') else None)
                if k:
                    nove[j] = k
            if nove:
                polia = nove
                continue
            for c, k in {r.cells[j]._tc: (r.cells[j], k) for j, k in polia.items() if j < len(r.cells)}.values():
                out.setdefault(k, []).extend(x for x in (tekst_vuzla(p._p) for p in c.paragraphs) if x)
    return out


def ta_sama(nom, inshe):
    """Чи може прізвище в непрямому відмінку бути тим самим: спільний початок (закінчення змінюється — «Швець — Швеця», «Кіт — Кота»)."""
    a, b = nom.lower().replace("'", '’'), inshe.lower().replace("'", '’')
    if '-' in a or '-' in b:                                  # подвійне прізвище — кожна частина окремо
        ca, cb = a.split('-'), b.split('-')
        return len(ca) == len(cb) and all(ta_sama(x, y) for x, y in zip(ca, cb))
    spilne = len(os.path.commonprefix([a, b]))
    return spilne >= max(1, len(a) - (3 if len(a) <= 5 else 4)) and abs(len(a) - len(b)) <= 4


def data_tsyframy(t):
    m = re.search(r'(\d{1,2})\.(\d{2})\.(\d{4})', t)
    if m:
        return f'{int(m[1]):02d}.{m[2]}.{m[3]}'
    m = re.search(r'(\d{1,2})\s+(' + '|'.join(MON) + r')\s+(\d{4})', t)
    return f'{int(m[1]):02d}.{MON.index(m[2]) + 1:02d}.{m[3]}' if m else ''


def skargy(t):
    """{номер скарги: дата}: дата стоїть після номера; «№№ А, Б від [дата]» — та сама дата для обох."""
    out, m = {}, list(SKARGA_RX.finditer(t))
    for i, x in enumerate(m):
        kin = m[i + 1].start() if i + 1 < len(m) else len(t)
        out[re.sub(r'\s', '', x[1])] = data_tsyframy(t[x.end():min(kin, x.end() + 40)])
    nomery = list(out)
    for i in range(len(nomery) - 2, -1, -1):
        out[nomery[i]] = out[nomery[i]] or out[nomery[i + 1]]
    return out


def nazva_p(k):
    return f'п. {k[3:]} ч. 1 ст. {k[:2]}'


def zvirka(d, vidk=False):
    """Звірка реквізитів між таблицею, пропозицією і підсумковими формулами → ([(де, що)], None) або ([], чому не звірено)."""
    T = tablytsia(d)
    brak = [n for k, n in (('skarga', 'Дисциплінарна скарга'), ('suddia', 'Суддя/судді'), ('propozytsiia', 'Пропозиція')) if not T.get(k)]
    if brak:
        return [], 'у таблиці першої сторінки не знайдено: ' + ', '.join(brak)
    F = []
    abz = [p for p in T['propozytsiia'] if not re.match(r"Об[’']єднати|Проведення підготовки", p)]
    prop = ' '.join(abz)
    vidkryttia = vidk or any(p.startswith('Відкрити') for p in abz)
    # 1. підстава: пункт у дужках — текст після «оскільки» — вид пропозиції
    pidstavy, vidomi = set(), {k for k, _ in PIDSTAVY}
    for n, p in enumerate(abz, 1):
        de = 'пропозиція' + (f', абз. {n}' if len(abz) > 1 else '')
        nazvani = {f'{m[2]}.{x}' for m in PUNKTY_RX.finditer(p) for x in re.findall(r'\d+', m[1])}
        za_tekstom = {k for k, rx in PIDSTAVY if rx.search(p)}
        pidstavy |= nazvani or za_tekstom
        for k in sorted((nazvani & vidomi) - za_tekstom):
            F.append((de, f'названо {nazva_p(k)}, а тексту цієї підстави немає'))
        for k in sorted(za_tekstom - nazvani):
            F.append((de, f'текст підстави — {nazva_p(k)}, а цього пункту в дужках немає'))
        if p.startswith('Відмовити') and any(k.startswith('44') for k in nazvani):
            F.append((de, 'відмова у відкритті справи — за статтею 45, а названо статтю 44'))
        if 'залишити без розгляду' in p and any(k.startswith('45') for k in nazvani):
            F.append((de, 'залишення без розгляду — за статтею 44, а названо статтю 45'))
    # 2. підсумкові формули розділу ІІІ
    ps = [(p, tekst_vuzla(p._p)) for p in body_paras(d)]
    poch = max((i for i, (p, t) in enumerate(ps) if re.match(r'(?:І|I){3}\.', t)), default=None)
    formuly, spravy = {}, {}
    if poch is not None:
        for i, (p, t) in enumerate(ps):
            if i <= poch or is_quote(p):
                continue
            for s in re.split(r'(?<=[.;])\s+(?=[А-ЯІЇЄҐ])', t):
                if PIDSUMOK_RX.match(s) and 'скарг' in s and not ZAPER_RX.search(s):
                    for k, rx in PIDSTAVY:
                        if rx.search(s):
                            formuly.setdefault(k, i + 1)
                            for m in SPRAVA_RX.finditer(s):
                                spravy.setdefault(m[1], i)
    if pidstavy and formuly:
        for k in sorted(set(formuly) - pidstavy):
            F.append((f'абз. {formuly[k]}', f'підсумкова формула — {nazva_p(k)}, а в пропозиції — {", ".join(nazva_p(x) for x in sorted(pidstavy))}'))
        for k in sorted((pidstavy & vidomi) - set(formuly)):
            F.append(('розділ ІІІ', f'немає підсумкової формули для підстави з пропозиції ({nazva_p(k)})'))
    elif pidstavy & vidomi and poch is not None:
        F.append(('розділ ІІІ', 'підсумкової формули з підставою не знайдено (Посібник стилю, розд. 5.4)'))
    # 3. номер справи з підсумкової формули — чи є в тексті раніше
    for nomer, i in spravy.items():
        if nomer not in ' '.join(t for _, t in ps[:i]):
            F.append((f'абз. {i + 1}', f'справи № {nomer} з підсумкової формули немає раніше в тексті висновку'))
    # 4. номери й дати скарг
    tab, vpr = skargy(' ; '.join(T['skarga'])), skargy(prop)
    if vpr:
        for n in tab:
            if n not in vpr:
                F.append(('таблиця — пропозиція', f'скарги № {n} з таблиці немає в пропозиції'))
            elif tab[n] and vpr[n] and tab[n] != vpr[n]:
                F.append(('таблиця — пропозиція', f'дата скарги № {n}: у таблиці {tab[n]}, у пропозиції {vpr[n]}'))
        for n in vpr:
            if n not in tab:
                F.append(('таблиця — пропозиція', f'скарги № {n} з пропозиції немає в таблиці'))
    elif not vidkryttia:                                      # у пропозиції відкрити справу номера скарги немає
        F.append(('пропозиція', 'номера скарги не розпізнано'))
    # 5. судді, скаржник, суди
    suddi, sudy = [], []
    for r in T['suddia']:
        liudy, *sud = re.split(r'\s+[-–—]\s+', r, maxsplit=1)
        suddi += [x for x in OSOBA_TABL_RX.findall(liudy) if x not in suddi]
        sudy += [re.sub(r'\([^)]*\)', '', x).strip() for x in sud]
    skarzhnyky = list(dict.fromkeys(m for r in T.get('skarzhnyk', []) + T['skarga'] for m in OSOBA_TABL_RX.findall(r)))
    v_interesakh = [m for r in T.get('skarzhnyk', []) for x in r.split('в інтересах')[1:] for m in OSOBA_TABL_RX.findall(x)]
    u_prop = list(dict.fromkeys((m[1], m[2] or m[4], m[3] or m[5]) for m in OSOBA_PROP_RX.finditer(prop)))

    def ta_osoba(o, x):
        return ta_sama(o[0], x[0]) and (o[1][0], o[2][0]) == (x[1], x[2])
    for o in suddi:
        if not any(ta_osoba(o, x) for x in u_prop):
            F.append(('таблиця — пропозиція', f'судді «{" ".join(o)}» з таблиці немає в пропозиції (або інші ініціали)'))
    for x in u_prop:
        if not any(ta_osoba(o, x) for o in suddi + skarzhnyky):
            F.append(('таблиця — пропозиція', f'особи «{x[0]} {x[1]}.{x[2]}.» з пропозиції немає в таблиці (або інші ініціали)'))
    if not vidkryttia:
        for o in skarzhnyky:                                   # особа, в інтересах якої подано скаргу, у пропозиції не обов'язкова
            if o not in v_interesakh and not any(ta_osoba(o, x) for x in u_prop):
                F.append(('таблиця — пропозиція', f'скаржника «{" ".join(o)}» з таблиці немає в пропозиції (або інші ініціали)'))
    slova = re.findall(r"[\w’'-]+", prop.lower())
    for s in dict.fromkeys(sudy):
        bez = [w for w in re.findall(r"[\w’'-]+", s.lower()) if not any(z.startswith(w[:max(3, len(w) - 3)]) for z in slova)]
        if bez:
            F.append(('таблиця — пропозиція', f'суду «{s}» з таблиці немає в пропозиції (не знайдено: {", ".join(bez)})'))
    return F, None


def check(path, vidk=False, typ='poperednia'):
    skarga = typ == 'skarga'
    vidk = vidk or typ in ('vidkryttia', 'skarga')
    hto = 'у висновку на скаргу' if skarga else 'у висновку про відкриття'
    size_want = 13 if typ == 'poperednia' and not vidk else 14
    d = docx.Document(path)
    from collections import Counter
    main_num = Counter(num_id(p) for p in body_paras(d, typ) if is_numbered(p) and p.text.strip()).most_common(1)
    main_num = main_num[0][0] if main_num else None
    F = []
    def add(kind, where, msg, fix=False): F.append(dict(вид=kind, де=where, що=msg, автоправка=fix))
    s = d.sections[0]
    want = dict(left=3.0, right=1.0, top=2.0, bottom=2.0)
    got = dict(left=s.left_margin, right=s.right_margin, top=s.top_margin, bottom=s.bottom_margin)
    bad = {k: round(v.cm, 2) for k, v in got.items() if v is None or abs(v.cm - want[k]) > 0.05}
    if bad: add('поля', 'документ', f'поля {bad}, потрібно 3 / 1 / 2 / 2 см', True)
    if (d.core_properties.author or '') != AUTHOR:
        add('властивості', 'документ', f'автор «{d.core_properties.author}», потрібно «{AUTHOR}»', True)
    ps = body_paras(d, typ)
    prev_quote = None
    if skarga:
        for i, j, s_ in povtory(ps):
            add('повтор', f'абз. {i}', f'речення дослівно повторює абз. {j}: «{s_[:90]}…»')
    for i, p in enumerate(ps, 1):
        t = p.text.strip()
        if not t:
            continue
        where = f'абз. {i}: «{t[:50]}»'
        # шрифт 14
        sizes = {round((r.font.size or p.style.font.size).pt) for r in p.runs if r.text.strip() and (r.font.size or p.style.font.size)}
        if sizes and sizes != {size_want} and not TITLE_RX.match(t) and not SIGN_RX.match(t):
            add('шрифт', where, f'кегль {sorted(sizes)}, потрібно {size_want}')
        names = {(r.font.name or p.style.font.name) for r in p.runs if r.text.strip()} - {None}
        if names and names != {'Times New Roman'}:
            add('шрифт', where, f'шрифт {sorted(names)}')
        # назви розділів
        if TITLE_RX.match(t) and len(t) < (300 if skarga else 120) and not is_numbered(p):
            if t != t.upper():
                add('назва розділу', where, 'назва розділу — великими літерами', True)
            continue
        if skarga:                                   # вирівнювання підзаголовків — за шириною, як у висновках інспектора
            if '[[' in p.text or ']]' in p.text:
                add('позначка', where, 'службові дужки [[ ]] лишилися в тексті')
            if SIGN_RX.match(t):
                continue
            if subhead_level(p):
                if t.endswith('.') and not re.search(r'[А-ЯІЇЄҐ]\.$', t):      # «… судді Зразка З.З.» — крапка ініціалів
                    add('підзаголовок', where, 'підзаголовок без крапки')
                if re.match(r'\d+\.\s', t): add('підзаголовок', where, 'підзаголовок не нумерується')
                continue
            if t.startswith(('Щодо ', 'Оцінка інших доводів', 'Висновки')) and len(t) < 250 and not t.endswith(('.', ':')) and not is_numbered(p):
                add('підзаголовок', where, 'підзаголовок — курсив із підкресленням (перший рівень — ще й напівжирний)')
                continue
        # підзаголовки
        if t in SUBHEADS or (t.startswith('Щодо ') and len(t) < 150 and not t.endswith('.') and not is_numbered(p)):
            runs = [r for r in p.runs if r.text.strip()]
            fmt_ok = runs and all(r.bold for r in runs) and all(r.italic for r in runs) and all(r.underline for r in runs)
            al = eff(p, 'alignment')
            if not fmt_ok: add('підзаголовок', where, 'підзаголовок — напівжирний курсив із підкресленням')
            if al is not None and 'LEFT' not in str(al): add('підзаголовок', where, f'вирівнювання {str(al).split(".")[-1]}, потрібно ліворуч')
            if is_numbered(p): add('підзаголовок', where, 'підзаголовок не нумерується')
            if t.endswith('.'): add('підзаголовок', where, 'підзаголовок без крапки')
            continue
        if t in MINOR_HEADS:
            continue
        # прогалини й текст — у всіх абзацах, зокрема у вкладених переліках (до 1.2 переліки пропускалися)
        for m in GAP_RX.finditer(p.text):
            hl = any(r.font.highlight_color == WD_COLOR_INDEX.YELLOW for r in p.runs if m.group(0)[:15] in r.text or r.text in m.group(0))
            if not hl: add('прогалина', where, f'«{m.group(0)[:40]}» без жовтого маркера', True)
        # текст
        if 'наступні запити' in t: add('формула', where, '«наступні запити» → «такі запити»', True)
        if vidk and not is_quote(p):
            for m in DATE_RX.finditer(p.text):
                add('дата', where, f'«{m.group(0)}» — {hto} дата словами', True)
            for m in SHORT_RX.finditer(p.text):
                add('скорочення', where, f'«{m.group(0)}» — {hto} норми повністю («частина перша статті …»)')
        # пункти (основна нумерація; вкладені переліки «1)», «–» — без перевірки відступів)
        if is_numbered(p) and num_id(p) != main_num:
            prev_quote = None
            continue
        if is_numbered(p):
            li, fi = eff(p, 'left_indent'), eff(p, 'first_line_indent')
            if li is not None and fi is not None and not (abs(li.cm - 1.0) < 0.06 and abs(fi.cm + 1.0) < 0.06):
                add('відступ пункту', where, f'лівий {li.cm:.2f} см, перший рядок {fi.cm:.2f} см; потрібно: текст з 1 см, номер на полі')
            if prev_quote is not None:
                sa = eff(prev_quote, 'space_after'); sb = eff(p, 'space_before')
                if (sa is None or sa.pt < 3) and (sb is None or sb.pt < 3):
                    add('інтервал після цитати', where, 'після цитати немає видимого інтервалу перед пунктом')
            prev_quote = None
        elif is_quote(p):
            li = eff(p, 'left_indent')
            if li is not None and abs(li.cm - 1.0) > 0.06:
                add('відступ цитати', where, f'лівий відступ цитати {li.cm:.2f} см, потрібно 1 см (на рівні тексту пункту)')
            prev_quote = p
        else:
            prev_quote = None
    if typ in ('poperednia', 'vidkryttia'):
        for de, shcho in zvirka(d, vidk)[0]:
            add('реквізити', de, shcho)
    return F


def date_words(m):
    dd, mm, yy = int(m.group(1)), int(m.group(2)), m.group(3)
    if not (1 <= mm <= 12 and 1 <= dd <= 31): return m.group(0)
    return f'{dd} {MON[mm - 1]} {yy} року'


def fix(path, out, vidk=False, typ='poperednia'):
    vidk = vidk or typ in ('vidkryttia', 'skarga')
    here = os.path.dirname(os.path.abspath(__file__))
    d = docx.Document(path)
    s = d.sections[0]
    for sec in d.sections:
        sec.left_margin, sec.right_margin, sec.top_margin, sec.bottom_margin = Cm(3), Cm(1), Cm(2), Cm(2)
    d.core_properties.author = AUTHOR
    direct = 0
    for p in body_paras(d, typ):
        t = p.text.strip()
        if TITLE_RX.match(t) and len(t) < (300 if typ == 'skarga' else 120) and not is_numbered(p) and t != t.upper():
            for r in p.runs: r.text = r.text.upper()
            direct += 1
        if typ != 'skarga' and (t in SUBHEADS or t in MINOR_HEADS or (t.startswith('Щодо ') and len(t) < 150 and not t.endswith('.'))) \
                and not is_numbered(p) and p.alignment != WD_ALIGN_PARAGRAPH.LEFT:
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            direct += 1
        if GAP_RX.search(p.text):
            for r in p.runs:
                if r.text.strip(): r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    work = tempfile.mkdtemp(prefix='vlint_')
    d.save(os.path.join(work, 'orig.docx'))
    # текстові заміни — у режимі правок через pravky_tools.py
    d2 = docx.Document(os.path.join(work, 'orig.docx'))
    subprocess.run([sys.executable, '-I', os.path.join(here, 'pravky_tools.py'), 'index'], cwd=work, check=True, capture_output=True)
    idx = {}
    for line in open(os.path.join(work, 'paras.txt'), encoding='utf-8'):
        m = re.match(r'\[(\d+)\]\s?(.*)', line.rstrip('\n'))
        if m: idx[int(m.group(1))] = m.group(2)
    E = []
    quotes = set()
    body_texts = [p.text for p in body_paras(d2, typ) if is_quote(p)]
    for k, txt in idx.items():
        plain = re.sub(r'[{}]', '', txt)
        if any(plain.strip() and plain.strip()[:60] == q.strip()[:60] for q in body_texts): quotes.add(k)
    body_set = {re.sub(r'\s+', ' ', p.text).strip()[:80] for p in body_paras(d2, typ) if p.text.strip()}
    for k, txt in idx.items():
        plain = txt.replace('{', '').replace('}', '')
        if re.sub(r'\s+', ' ', plain).strip()[:80] not in body_set:
            continue          # шапка, таблиця першої сторінки («ПІБ - Суд» — формула інспектора), колонтитули
        if 'наступні запити' in plain and k not in quotes:
            E.append((k, 'наступні запити', 'такі запити', plain.count('наступні запити')))
        if vidk and k not in quotes and '{' not in txt:
            for m in DATE_RX.finditer(plain):
                new = date_words(m)
                if new != m.group(0): E.append((k, m.group(0), new, plain.count(m.group(0))))
        for a, b in ((r"(?<=[А-Яа-яІіЇїЄєҐґ])'(?=[А-Яа-яІіЇїЄєҐґ])", '’'),):
            for mm in sorted(set(re.findall(r"[А-Яа-яІіЇїЄєҐґ]'[А-Яа-яІіЇїЄєҐґ]", plain))):
                E.append((k, mm, mm.replace("'", '’'), plain.count(mm), True))
        for mm in sorted(set(re.findall(r'(?<=[А-Яа-яІіЇїЄєҐґa-z»)]) - (?=[А-Яа-яІіЇїЄєҐґa-z«(])', plain))):
            pass
        for mm in sorted(set(re.findall(r'[А-Яа-яІіЇїЄєҐґ»)] - [А-Яа-яІіЇїЄєҐґ«(]', plain))):
            E.append((k, mm, mm.replace(' - ', ' – '), plain.count(mm), True))
        if '  ' in plain.strip():
            for mm in sorted(set(re.findall(r'\S {2,}\S', plain.strip()))):
                E.append((k, mm, re.sub(' {2,}', ' ', mm), plain.count(mm), True))
    with open(os.path.join(work, 'edits.py'), 'w', encoding='utf-8') as f:
        f.write('RANGE = (0, 0)\nE = ' + repr(E) + '\nGENERIC = []\nCOMMENTS = []\n')
    tools = open(os.path.join(here, 'pravky_tools.py'), encoding='utf-8').read()
    tools = tools.replace('AUTHOR = "Літературний редактор"', 'AUTHOR = "Лінтер СДІ"').replace('INITIALS = "ЛР"', 'INITIALS = "ЛС"')
    open(os.path.join(work, 'pt.py'), 'w', encoding='utf-8').write(tools)
    r = subprocess.run([sys.executable, '-I', 'pt.py', 'build'], cwd=work, capture_output=True, text=True)
    r2 = subprocess.run([sys.executable, '-I', 'pt.py', 'pack', 'out.docx'], cwd=work, capture_output=True, text=True)
    if r2.returncode != 0 or not os.path.exists(os.path.join(work, 'out.docx')):
        sys.exit('Збирання не вдалося:\n' + r.stdout[-1500:] + r.stderr[-1500:] + r2.stderr[-1500:])
    shutil.copy(os.path.join(work, 'out.docx'), out)
    fails = [l for l in r.stdout.splitlines() if 'НЕ ЗНАЙДЕНО' in l or 'не застосована' in l]
    return dict(напряму=direct, правок=len(E), не_застосовано=fails, тека=work)


MEZHI = 'Норми, цитати, дати подій і зміст не звіряються — за контрольним списком скіла.'


def mezhi(path, vidk=False, typ='poperednia'):
    """Рядок у кінці звіту: що звірено, а що ні."""
    if typ not in ('poperednia', 'vidkryttia'):
        return 'Перевірено лише оформлення; реквізити для цього виду висновку не звіряються. ' + MEZHI
    chomu = zvirka(docx.Document(path), vidk)[1]
    if chomu:
        return f'⚠ Реквізити НЕ звірено: {chomu}. Перевірено лише оформлення. ' + MEZHI
    return ('Реквізити звірено лише всередині висновку (таблиця, пропозиція, підсумкові формули), а не зі скаргою, штампом, протоколом розподілу '
            'чи списком ВККСУ. ' + MEZHI)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['check', 'fix']); ap.add_argument('docx'); ap.add_argument('out', nargs='?')
    ap.add_argument('--vidkryttia', action='store_true'); ap.add_argument('--json')
    ap.add_argument('--typ', choices=['poperednia', 'vidkryttia', 'po-suti', 'skarga'], default='poperednia')
    a = ap.parse_args()
    vidk = a.vidkryttia or a.typ == 'vidkryttia'
    F = check(a.docx, a.vidkryttia, a.typ)
    if a.cmd == 'fix':
        if not a.out: sys.exit('fix: потрібен вихідний файл')
        res = fix(a.docx, a.out, a.vidkryttia, a.typ)
        print(f"Напряму: назв розділів і підзаголовків — {res['напряму']}, поля, автор, маркери. Текстових правок у режимі рецензування: {res['правок']}.")
        for l in res['не_застосовано']: print('  !', l)
        print('Робоча тека (orig.docx, edits.py, out.docx):', res['тека'])
        F2 = check(a.out, a.vidkryttia, a.typ)
        print(f'Після виправлення лишилося знахідок: {len(F2)} (з {len(F)})')
        F = F2
    from collections import Counter
    c = Counter(f['вид'] for f in F)
    print(f'Знахідок: {len(F)}' + (' — ' + ', '.join(f'{k}: {v}' for k, v in c.most_common()) if F else ''))
    for f in F[:80]:
        print(f"  [{f['вид']}] {f['де']} — {f['що']}" + (' (автоправка)' if f['автоправка'] and a.cmd == 'check' else ''))
    if len(F) > 80: print(f'  … ще {len(F) - 80}')
    print(mezhi(a.out if a.cmd == 'fix' else a.docx, vidk, a.typ))
    if a.json: json.dump(F, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
