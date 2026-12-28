#!/usr/bin/env python3
"""Перелік запитань до судді для співбесіди (DOCX) — скіл «pytannia-suddi-spivbesida».

Автор: В'ячеслав Плескач. Версія 1.2 (28.12.2026; реєстр пропозицій, № 561): підпис не лишається сам на останній сторінці —
останнє запитання переноситься разом із ним. Версія 1.1 (24.12.2026; повний аудит 23.12.2026, № 24): умовні уточнення ловляться й у формах «Якщо Ви
відповісте…», «Якщо скажете…», «У разі відповіді «ні»…», «Якщо відповідь ствердна…». Версія 1.0 (22.12.2026; реєстр пропозицій, № 299):
раніше документ щоразу складався заново.

  python3 -I pytannia_spivbesida.py build <запитання.txt> "<назва> питання (перелік).docx"
  python3 -I pytannia_spivbesida.py check <запитання.txt>

Вхідний файл — UTF-8, рядок — один елемент; порожні рядки й рядки з «#» пропускаються:
  T|судді Зразкового районного суду Зразкової області Зразкового Зразка Зразковича   після «ЗАПИТАННЯ до» (обов'язково, один)
  B|Розподіл справи                                            назва блоку
  Q|Коли Ви дізналися про …? Чи знайомилися Ви з …?            пункт наскрізного переліку (уточнення — тут же)
  D|22 грудня 2026 року                                        дата під підписом (немає — рядок для дати порожній)

Оформлення — за правилом власника від 18.12.2026: A4 книжкова, Times New Roman 14, поля 3 / 1 / 2 / 2 см, нумерований
перелік без таблиці, можливих відповідей, номерів пунктів документа й службових позначок (його іноді надсилають судді).
Помилка (код 1, файл не створено) — те, чого судді бачити не можна, і вади формату; увага (код 0) — переглянути.
Після збирання — vrp_lint.py і linebreak_nbsp.py (sdi-tools).
"""
import argparse
import datetime
import re
import sys

VERSIIA = '1.2'
AVTOR = "В'ячеслав Плескач"
POSADA = ('Дисциплінарний інспектор', 'Вищої ради правосуддя')
PIDPYS = 'В’ячеслав ПЛЕСКАЧ'

ZABORONENO = [
    (re.compile(r'\b(?:мож\w+|ймовірн\w+|очікуван\w+)\s+відповід\w+', re.I), 'можлива відповідь судді'),
    (re.compile(r'\b(?:якщо|коли)\s+(?:(?:суддя|ви|він|вона)\s+)?(?:не\s+)?'
                r'(?:відповіс(?:ть|те)|скаж(?:е|ете)|запереч(?:ить|ите)|підтверд(?:ить|ите)|визна(?:є|єте))\b'
                r'|\bякщо\s+(?:ваша\s+)?відповідь\b|\b(?:у|в)\s+разі\s+(?:(?:ствердної|заперечної|позитивної|негативної|такої|вашої)\s+)?'
                r'(?:відповіді|заперечення|підтвердження|визнання)\b|\bза\s+(?:ствердної|заперечної)\s+відповіді\b', re.I), 'умовне уточнення'),
    (re.compile(r'\[\[|\]\]|\[ПОТРЕБУЄ|\[\?\]|\bTODO\b|⚠|\bУВАГА\b'), 'службова позначка'),
    (re.compile(r'\(\s*(?:див\.\s*)?(?:пп?\.|пункт\w*)\s*\d+(?:\s*[,–-]\s*\d+)*\s*(?:висновку|ухвали|рішення|документа)?\s*\)', re.I),
     'номер пункту документа'),
    (re.compile(r'\b(?:примітк\w+|нотатк\w+)\s+інспектора\b|\bдля\s+інспектора\b', re.I), 'службова нотатка'),
]
TAIEMNYTSIA = re.compile(r'негласн\w+|НСРД|досудов\w+\s+розслідуван\w+|нарадч\w+\s+кімнат\w+|закрит\w+\s+(?:судов\w+\s+)?засідан\w+|'
                         r'усиновлен\w+|лікарськ\w+\s+таємниц\w+|стан\w*\s+здоров|державн\w+\s+таємниц\w+', re.I)
OTSINKA = re.compile(r'\b(?:очевидн\w+|безпідставн\w+|груб\w+\s+поруш\w+|свавільн\w+|умисн\w+|недбал\w+)\b', re.I)


def ryadky(tekst):
    """[(номер рядка, вид, текст)]; рядок без виду — помилка, а не мовчазний пропуск."""
    rez, pom = [], []
    for n, r in enumerate(tekst.lstrip('\ufeff').splitlines(), 1):
        if not r.strip() or r.lstrip().startswith('#'):
            continue
        vyd, risk, t = r.partition('|')
        vyd, t = vyd.strip(), re.sub(r'\s+', ' ', t.replace('\xa0', ' ')).strip()
        if not risk or vyd not in ('T', 'B', 'Q', 'D'):
            pom.append(f'рядок {n}: має починатися з T|, B|, Q| або D| — «{r.strip()[:60]}»')
        elif not t:
            pom.append(f'рядок {n}: порожній елемент {vyd}|')
        else:
            rez.append((n, vyd, re.sub(r"(?<=[А-Яа-яҐґЄєІіЇї])['ʼ`](?=[А-Яа-яҐґЄєІіЇї])", '’', t)))
    return rez, pom


def perevirka(el, pom):
    """(помилки, уваги)."""
    pom, uvahy = list(pom), []
    for v, nazva in (('T', 'T| (кому запитання)'), ('D', 'D| (дата)')):
        k = sum(1 for _, x, _ in el if x == v)
        if k > 1 or (v == 'T' and not k):
            pom.append(f'{nazva}: рядків {k}, має бути {"один" if v == "T" else "не більше одного"}')
    if not any(v == 'Q' for _, v, _ in el):
        pom.append('немає жодного запитання (Q|)')
    bachyly, num, blok = {}, 0, None
    for n, v, t in el:
        for rx, shcho in ZABORONENO:
            m = rx.search(t)
            if m:
                pom.append(f'рядок {n}: {shcho} — «{m.group(0)}»')
        if v == 'B':
            if blok:
                pom.append(f'рядок {blok[0]}: блок без запитань — «{blok[1]}»')
            blok = (n, t)
        if v != 'Q':
            continue
        num, blok = num + 1, None
        if re.match(r'\d+[.)]\s', t):
            pom.append(f'рядок {n}: номер зайвий — перелік нумерується сам')
        kliuch = re.sub(r'\W+', ' ', t).strip().lower()
        if kliuch in bachyly:
            pom.append(f'запитання {num}: повторює запитання {bachyly[kliuch]}')
        bachyly.setdefault(kliuch, num)
        if '?' not in t:
            uvahy.append(f'запитання {num}: немає знака питання')
        m = OTSINKA.search(re.sub(r'«[^»]*»', '', t))
        if m:
            uvahy.append(f'запитання {num}: можлива оцінка — «{m.group(0)}»')
        m = TAIEMNYTSIA.search(t)
        if m:
            uvahy.append(f'запитання {num}: можлива охоронювана інформація — «{m.group(0)}» (назвати у звіті, крок 5 скіла)')
        if re.search(r'(?<![\w«])ви\b|(?<!\w)вас\b|(?<!\w)вам\b|(?<!\w)ваш\w*', re.sub(r'«[^»]*»', '', t)):
            uvahy.append(f'запитання {num}: звертання на «Ви» — з великої літери')
    if blok:
        pom.append(f'рядок {blok[0]}: блок без запитань — «{blok[1]}»')
    return pom, uvahy


def numeratsiia(d):
    """Власний наскрізний перелік «1.» (не стиль List Number: у ньому інший відступ і шрифт)."""
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls, qn
    root = d.part.numbering_part.element
    aid = max([int(x.get(qn('w:abstractNumId'))) for x in root.findall(qn('w:abstractNum'))] or [0]) + 1
    nid = max([int(x.get(qn('w:numId'))) for x in root.findall(qn('w:num'))] or [0]) + 1
    absn = parse_xml(f'<w:abstractNum {nsdecls("w")} w:abstractNumId="{aid}"><w:multiLevelType w:val="singleLevel"/>'
                     '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:suff w:val="tab"/><w:lvlText w:val="%1."/>'
                     '<w:lvlJc w:val="left"/><w:pPr><w:tabs><w:tab w:val="num" w:pos="1276"/></w:tabs>'
                     '<w:ind w:left="0" w:firstLine="709"/></w:pPr></w:lvl></w:abstractNum>')
    pershyi = root.find(qn('w:num'))                       # за схемою всі abstractNum — перед num
    pershyi.addprevious(absn) if pershyi is not None else root.append(absn)
    root.append(parse_xml(f'<w:num {nsdecls("w")} w:numId="{nid}"><w:abstractNumId w:val="{aid}"/></w:num>'))
    return nid


def zibraty(el, vykhid):
    import docx
    from docx.enum.text import WD_ALIGN_PARAGRAPH as AL
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt
    d = docx.Document()
    s = d.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin, s.right_margin, s.top_margin, s.bottom_margin = Cm(3), Cm(1), Cm(2), Cm(2)
    st = d.styles['Normal']
    st.font.name, st.font.size = 'Times New Roman', Pt(14)
    for a in ('w:ascii', 'w:hAnsi', 'w:cs', 'w:eastAsia'):
        st.element.get_or_add_rPr().get_or_add_rFonts().set(qn(a), 'Times New Roman')
    mova = OxmlElement('w:lang')
    mova.set(qn('w:val'), 'uk-UA')
    st.element.rPr.append(mova)
    st.paragraph_format.space_before = st.paragraph_format.space_after = Pt(0)
    st.paragraph_format.line_spacing = 1
    nid = numeratsiia(d)

    def abz(t='', al=AL.JUSTIFY, zhyrnyi=False):
        p = d.add_paragraph()
        p.alignment = al
        if t:
            p.add_run(t).bold = zhyrnyi
        return p
    abz('ЗАПИТАННЯ', AL.CENTER, True)
    abz('до ' + next(t for _, v, t in el if v == 'T'), AL.CENTER, True)
    abz()
    k, ostannie = 0, None
    for _, v, t in el:
        if v == 'B':
            p = abz(t, AL.CENTER, True)
            p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(12), Pt(6)
            p.paragraph_format.keep_with_next = True
        elif v == 'Q':
            k += 1
            ostannie = abz(t)
            pr = ostannie._p.get_or_add_pPr().get_or_add_numPr()
            pr.get_or_add_ilvl().val, pr.get_or_add_numId().val = 0, nid
    # підпис — на одній сторінці з останнім запитанням (№ 561)
    for p in (ostannie, abz(), abz()):
        p.paragraph_format.keep_with_next = True
    ostannie.paragraph_format.keep_together = True
    for i, r in enumerate(POSADA):
        p = abz('', AL.LEFT)
        p.paragraph_format.keep_with_next = True
        if i + 1 < len(POSADA):
            p.add_run(r)
        else:
            p.paragraph_format.tab_stops.add_tab_stop(Cm(17), docx.enum.text.WD_TAB_ALIGNMENT.RIGHT)
            p.add_run(r + '\t' + PIDPYS)
    abz('', AL.LEFT).paragraph_format.keep_with_next = True
    abz(next((t for _, v, t in el if v == 'D'), f'___ ____________ {datetime.date.today().year} року'), AL.LEFT)
    zoom = d.settings.element.find(qn('w:zoom'))              # порожній шаблон python-docx — без обов'язкового percent
    if zoom is not None:
        zoom.set(qn('w:percent'), '100')
    cp = d.core_properties
    cp.author = cp.last_modified_by = AVTOR
    cp.title, cp.comments, cp.language = 'Запитання до судді', '', 'uk-UA'
    d.save(vykhid)
    return k


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--versiia', action='version', version=VERSIIA)
    sp = ap.add_subparsers(dest='cmd', required=True)
    for k in ('build', 'check'):
        p = sp.add_parser(k)
        p.add_argument('vkhid')
        if k == 'build':
            p.add_argument('vykhid')
    a = ap.parse_args(argv)
    with open(a.vkhid, encoding='utf-8') as f:
        el, pom = ryadky(f.read())
    pom, uvahy = perevirka(el, pom)
    for u in uvahy:
        print('УВАГА:', u)
    if pom:
        print('ПОМИЛКИ' + (' (файл не створено)' if a.cmd == 'build' else '') + ':')
        for x in pom:
            print('  -', x)
        return 1
    bl, q = sum(1 for _, v, _ in el if v == 'B'), sum(1 for _, v, _ in el if v == 'Q')
    if a.cmd == 'build':
        zibraty(el, a.vykhid)
        print(f'{a.vykhid}: ', end='')
    print(f'блоків {bl}, запитань {q}, уваг {len(uvahy)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
