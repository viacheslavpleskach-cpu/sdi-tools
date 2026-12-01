#!/usr/bin/env python3
"""vysnovok_lint.py — перевірка оформлення висновку ВРП і механічні автоправки. Версія 1.1 (01.12.2026): fix вирівнює підзаголовки ліворуч. 1.0 (28.11.2026).

Автор: В'ячеслав Плескач. Доповнює vrp_lint.py (мова, звід редагування): тут — оформлення за постійними
правилами інспектора (скіл «vysnovok-poperednia-perevirka», «Постійне оформлення»; правила від 24.10, 26.11.2026)
і кілька механічних текстових замін.

  python3 -I vysnovok_lint.py check <висновок.docx> [--typ poperednia|vidkryttia|po-suti] [--json звіт.json]
  python3 -I vysnovok_lint.py fix   <висновок.docx> <вихід.docx> [--typ …]

--typ: poperednia (за замовчуванням; основний текст 13 пт), vidkryttia (висновок з пропозицією відкрити справу:
кегль 14, дати словами, норми повністю), po-suti (висновок по суті: кегль 14). --vidkryttia = --typ vidkryttia.

check — звіт без змін у файлі.
fix   — 1) оформлення напряму (без режиму правок): назви розділів І–ІІІ великими літерами, поля 3 / 1 / 2 / 2 см,
           жовтий маркер для «[ПОТРЕБУЄ ДОЗАПОВНЕННЯ: …]», автор у властивостях,
           вирівнювання підзаголовків ліворуч (з 1.1);
        2) механічні текстові заміни в режимі правок (автор «Лінтер СДІ»; через pravky_tools.py, який має лежати поруч):
           «наступні запити» → «такі запити»; прямий апостроф → ’; « - » між словами → « – »; подвійні пробіли;
           з --vidkryttia (висновок з пропозицією відкрити справу) — дати «14.07.2026 [року]» → «14 липня 2026 року»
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
TITLE_RX = re.compile(r'^(І{1,3}|IV|V)\.\s+\S')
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


def body_paras(d):
    """Основний текст — від назви розділу «І. …» до кінця (шапка й таблиця першої сторінки не перевіряються)."""
    out, on = [], False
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


def check(path, vidk=False, typ='poperednia'):
    vidk = vidk or typ == 'vidkryttia'
    size_want = 13 if typ == 'poperednia' and not vidk else 14
    d = docx.Document(path)
    from collections import Counter
    main_num = Counter(num_id(p) for p in body_paras(d) if is_numbered(p) and p.text.strip()).most_common(1)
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
    ps = body_paras(d)
    prev_quote = None
    for i, p in enumerate(ps, 1):
        t = p.text.strip()
        if not t:
            continue
        where = f'абз. {i}: «{t[:50]}»'
        # шрифт 14
        sizes = {round((r.font.size or p.style.font.size).pt) for r in p.runs if r.text.strip() and (r.font.size or p.style.font.size)}
        if sizes and sizes != {size_want} and not TITLE_RX.match(t) and not re.match(r'(Дисциплінарний інспектор|Вищої ради правосуддя\s)', t):
            add('шрифт', where, f'кегль {sorted(sizes)}, потрібно {size_want}')
        names = {(r.font.name or p.style.font.name) for r in p.runs if r.text.strip()} - {None}
        if names and names != {'Times New Roman'}:
            add('шрифт', where, f'шрифт {sorted(names)}')
        # назви розділів
        if TITLE_RX.match(t) and len(t) < 120 and not is_numbered(p):
            if t != t.upper():
                add('назва розділу', where, 'назва розділу — великими літерами', True)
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
        # пункти (основна нумерація; вкладені переліки «1)», «–» не перевіряються)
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
        # прогалини
        for m in GAP_RX.finditer(p.text):
            hl = any(r.font.highlight_color == WD_COLOR_INDEX.YELLOW for r in p.runs if m.group(0)[:15] in r.text or r.text in m.group(0))
            if not hl: add('прогалина', where, f'«{m.group(0)[:40]}» без жовтого маркера', True)
        # текст
        if 'наступні запити' in t: add('формула', where, '«наступні запити» → «такі запити»', True)
        if vidk and not is_quote(p):
            for m in DATE_RX.finditer(p.text):
                add('дата', where, f'«{m.group(0)}» — у висновку про відкриття дата словами', True)
            for m in SHORT_RX.finditer(p.text):
                add('скорочення', where, f'«{m.group(0)}» — у висновку про відкриття норми повністю («частина перша статті …»)')
    return F


def date_words(m):
    dd, mm, yy = int(m.group(1)), int(m.group(2)), m.group(3)
    if not (1 <= mm <= 12 and 1 <= dd <= 31): return m.group(0)
    return f'{dd} {MON[mm - 1]} {yy} року'


def fix(path, out, vidk=False, typ='poperednia'):
    vidk = vidk or typ == 'vidkryttia'
    here = os.path.dirname(os.path.abspath(__file__))
    d = docx.Document(path)
    s = d.sections[0]
    for sec in d.sections:
        sec.left_margin, sec.right_margin, sec.top_margin, sec.bottom_margin = Cm(3), Cm(1), Cm(2), Cm(2)
    d.core_properties.author = AUTHOR
    direct = 0
    for p in body_paras(d):
        t = p.text.strip()
        if TITLE_RX.match(t) and len(t) < 120 and not is_numbered(p) and t != t.upper():
            for r in p.runs: r.text = r.text.upper()
            direct += 1
        if (t in SUBHEADS or t in MINOR_HEADS or (t.startswith('Щодо ') and len(t) < 150 and not t.endswith('.'))) \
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
    body_texts = [p.text for p in body_paras(d2) if is_quote(p)]
    for k, txt in idx.items():
        plain = re.sub(r'[{}]', '', txt)
        if any(plain.strip() and plain.strip()[:60] == q.strip()[:60] for q in body_texts): quotes.add(k)
    body_set = {re.sub(r'\s+', ' ', p.text).strip()[:80] for p in body_paras(d2) if p.text.strip()}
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['check', 'fix']); ap.add_argument('docx'); ap.add_argument('out', nargs='?')
    ap.add_argument('--vidkryttia', action='store_true'); ap.add_argument('--json')
    ap.add_argument('--typ', choices=['poperednia', 'vidkryttia', 'po-suti'], default='poperednia')
    a = ap.parse_args()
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
    if a.json: json.dump(F, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
