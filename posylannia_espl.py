#!/usr/bin/env python3
"""posylannia_espl.py — чи правильні реквізити рішень ЄСПЛ у готовому документі: дата, номер заяви, пункти, остаточність. Версія 1.2.0 (02.01.2027).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 434, 604, 606. Перевіряє за HUDOC кожне посилання на рішення чи ухвалу ЄСПЛ. Документа не змінює.
Для рішень ЄДРСР — perevirka_posylan.py.

  python3 -I posylannia_espl.py --dokument vysnovok.docx [інший.md таблиця.xlsx] [--out posylannia_espl]

  --dokument      DOCX (зокрема виноски й таблиці), XLSX, MD, TXT, HTML, PDF з текстовим шаром; документ Claude спершу експортувати
  --zlyty-riadky  TXT, у якому абзац розбито на рядки по ширині сторінки (текст із PDF): рядки зливаються в абзаци; для PDF — завжди

Що вважається посиланням: (а) адреса hudoc.echr.coe.int із «001-…»; (б) «заява № 21722/11» у тексті або «№ 21722/11» одразу після назви «… проти …»; (в) рядок таблиці, у
шапці якої є стовпець «Заява …» (також «Справа», «Дата», «Остаточне», «Пункти»). Акт для (б) і (в) визначається за номером
заяви й датою; якщо за заявою кілька актів, а дати не названо, — «не перевірено».
З 1.1.0 — і англійський запис: (г) «Name v. State [GC], no. 18030/11, § 156, 8 November 2016» (також «nos. … and …», «(dec.)», «(no. 2)»,
«ECHR 2015», «application no. …» у дужках після назви); (ґ) коротке посилання після повного — «Name, § 62», «Name, cited above, §§ 5-7»:
акт береться з повного посилання з тією самою назвою заявника. Для англійських посилань додатково звіряються назва справи з HUDOC,
позначки «[GC]» і «(dec.)» та рік у «ECHR 2015»; переклад Мін'юсту не шукається. «Article 10 § 2», «Rule 36 § 2» пунктами рішення не вважаються.

Дані — hudoc.py скіла «praktyka-espl»: індекс, а чого в ньому немає — HUDOC. Тексти зберігаються в його кеші.

Остаточність — за шапкою тексту HUDOC. Якщо там «ще не остаточне», а від ухвалення минуло понад 100 днів (1.2.0): рішення Великої палати
за тією самою заявою, ухвалене пізніше (або напис «referred to the Grand Chamber» у шапці), — «увага: справу передано до Великої палати»; резолюція Комітету міністрів за тією самою заявою —
рішення остаточне (нагляд за виконанням буває лише щодо остаточних), зауваження немає; інакше — «перевірити, чи не передано справу».

Що означає позначка:
  РОЗБІЖНІСТЬ     дата, номер заяви чи дата остаточності інші, ніж у HUDOC, або названого пункту в тексті акта немає;
  увага           акт ще не остаточний, а абзац про це не каже; рішення палати, після якого у справі є рішення Великої палати; назва не така, як у перекладі Мін'юсту; ухвалу названо рішенням
                  (чи навпаки); названо не всі заяви; номер пункту в HUDOC зіпсовано — межі пункту звірити; немає номера чи дати;
  не перевірено   акта не знайдено, він неоднозначний або HUDOC не віддає тексту.
Перелік рішень, які треба цитувати за оригіналом (повного перекладу Мін'юсту чи Офісу Уповноваженого немає), — окремим розділом.

Чого НЕ перевіряє: чи правильно передано зміст пункту, чи це позиція Суду, а не доводи сторін, чи не змінилася практика; справи,
названі без номера заяви й без посилання (лише перелічує їх); короткі англійські посилання, назва в яких інша, ніж у повному
(скорочення на зразок «MHB»), і пункти, названі без назви справи («ibid., § 5»).
Результат: <out>.md (звіт), <out>.tsv (рядок на кожне посилання) і той самий звіт у консолі.
"""
import argparse, csv, datetime as dt, difflib, html, importlib.util, os, re, sqlite3, subprocess, sys, unicodedata, zipfile

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)
from perevirka_posylan import DATA as DATA_UA, MISIATSI, R, W, daty as daty_ua, ua  # noqa: E402

VERSIIA = '1.2.0'
_s = importlib.util.spec_from_file_location('hudoc', os.path.join(TUT, 'skills', 'praktyka-espl', 'scripts', 'hudoc.py'))
H = importlib.util.module_from_spec(_s)
_s.loader.exec_module(H)

ADRESA = re.compile(r'https?://hudoc\.echr\.coe\.int/[^\s"\'<>)|]*?(00\d-\d+)', re.I)
NOMER = re.compile(r'(?<![\d/])\d{1,5}/\d{2}(?![\d/])')
ZAIAVA = re.compile(r'\bзаяв(?:а|и|ою|ами|і|ах|у)?\s*(?:№\s*№?|номер\w*\s*)\s*\d{1,5}/\d{2}(?![\d/])(?:(?:\s*(?:,|;|та|і|й)\s*)+(?:№\s*)?\d{1,5}/\d{2}(?![\d/]))*', re.I)
NAZVA = re.compile(r'[«„“"]((?:[^«»„“”"\n]|«[^«»\n]*»|„[^„“”\n]*[“”]){2,160}?\sпроти\s+[^«»„“”"\n]{3,60}?)[»”“"]')
KINETS = re.compile(r'(?<!\sv)(?<!\svs)(?<!\sр)(?<!\sп)(?<!\sст)(?<![\s.][А-ЯІЇЄҐA-Z])\.(?=\s+[А-ЯІЇЄҐA-Z«])|;|\n')
MIS_EN = {m: i for i, m in enumerate('january february march april may june july august september october november december'.split(), 1)}
DATA_EN = re.compile(r'(?<!\d)(\d{1,2})(?:st|nd|rd|th)?\s+(' + '|'.join(MIS_EN) + r')\s+(\d{4})', re.I)
_MIS = '|'.join(list(MISIATSI) + list(MIS_EN))
_N = rf'\d+(?![\d/])(?!\.\d)(?!\s+(?:{_MIS}))(?:\s*[–—-]\s*\d+(?![\d/]))?'
PUNKTY = re.compile(rf'(?:\bпункт(?:ами|ах|ів|ом|и|а|у|і)?|\bпп?\.|§§?|\bparagraphs?|\bparas?\.)\s*({_N}(?:\s*(?:,|і|й|та|and)\s*(?:пункт\w*\s+|§§?\s*)?{_N})*+)'
                    r'(?!\s+(?:частин|ч\.|стат|ст\.|резолютив|розділ|Порядк|Положен|Протокол|Закон|Конвенц|постанов|Правил|Регламент|of\s+(?:the\s+)?(?:Convention|Rules|Protocol|Article|Law|Code|Act|Regulations)))', re.I)
PERED_PUNKTOM = re.compile(r'(?:\bArticles?|\bArt\.|\bRules?|\bSections?|\bстатт\w+|\bст\.|\bПравил\w+)\s*\d+[a-zа-я]?\s*$')   # «Article 10 § 2», «стаття 6 § 1» — не пункт рішення
PISLIA_NAZVY = re.compile(r'(?:\s*\([^()«»№]*\))?[^«»;\n№]{0,60}?(?<!вх\. )(?<!вих\. )(?<!справа )(?<!справі )(?<!справи )(№\s*№?\s*\d{1,5}/\d{2}(?![\d/]))')      # «… проти України» (2021, № 66885/10)
INSHI = re.compile(r'\bінш|\bта ін\.', re.I)
NE_OST = re.compile(r'не\s+(?:є\s+)?(?:\w+\s+)?остаточн|не\s+набул\w*\s+(?:статусу\s+)?остаточн|ще\s+ні\b|not\s+(?:yet\s+)?(?:become\s+)?final', re.I)
UKHVALY = {'HEDEC', 'HFDEC'}
RISHENNIA = {'HEJUD', 'HFJUD'}
PROSTA = dict(zip('абвгґдежзиійклмнопрстуфцьєїхчшщюя', 'a b v h g d e zh z y i y k l m n o p r s t u f c'.split() + ['', 'ie', 'i', 'h', 'ch', 'sh', 'shch', 'iu', 'ia']))
STANY = ('РОЗБІЖНІСТЬ', 'не перевірено', 'увага', 'збіг')
_kesh = {}


def daty(t):
    """Дати тексту за порядком: «5 березня 2020 року», «05.03.2020», «5 March 2020»."""
    t = t or ''
    x = [(m.start(), d) for m, d in zip(DATA_UA.finditer(t), daty_ua(t))] + [(m.start(), f'{m[3]}-{MIS_EN[m[2].lower()]:02d}-{int(m[1]):02d}') for m in DATA_EN.finditer(t)]
    return [d for _, d in sorted(x)]


# ---------- документ: [{kl: [(текст, [(початок, кінець, itemid)])], shapka: [...] | None, de}] ----------

def _iz_shmatkiv(shmatky):
    t, pos = '', []
    for s, a in shmatky:
        m = ADRESA.search(a or '')
        if m:
            pos.append((len(t), len(t) + len(s), m[1]))
        t += s
    if not pos:                                              # адресу надруковано просто в тексті
        pos = [(m.start(), m.end(), m[1]) for m in ADRESA.finditer(t)]
    zlyti = []
    for p in pos:                                            # Word ділить одне посилання на кілька фрагментів
        if zlyti and zlyti[-1][2] == p[2] and zlyti[-1][1] == p[0]:
            zlyti[-1] = (zlyti[-1][0], p[1], p[2])
        else:
            zlyti.append(p)
    return t, zlyti


def _zlyty(chastyny):
    t, pos = '', []
    for x, pp in chastyny:
        z = len(t) + (1 if t else 0)
        t += ('\n' if t else '') + x
        pos += [(a + z, b + z, i) for a, b, i in pp]
    return t, pos


def z_docx(shliakh):
    import xml.etree.ElementTree as ET
    out = []

    def abzats(p, adresy):
        shmatky, pole = [], None

        def obkhid(e, adr):
            nonlocal pole
            for d in e:
                if d.tag == W + 'hyperlink':
                    obkhid(d, adresy.get(d.get(R + 'id'), ''))
                elif d.tag == W + 'instrText':
                    pole = (pole or '') + (d.text or '')
                elif d.tag == W + 'fldChar' and d.get(W + 'fldCharType') == 'end':
                    pole = None
                elif d.tag == W + 't':
                    shmatky.append((d.text or '', adr or (pole if pole and ADRESA.search(pole) else '')))
                elif d.tag in (W + 'tab', W + 'br'):
                    shmatky.append((' ', ''))
                elif d.tag == W + 'noBreakHyphen':
                    shmatky.append(('-', ''))
                elif d.tag not in (W + 'del', W + 'p'):      # вилучене в режимі правок і написи-рамки не читаються як текст абзацу
                    obkhid(d, adr)
        obkhid(p, '')
        return _iz_shmatkiv(shmatky)

    with zipfile.ZipFile(shliakh) as z:
        for chast in ('document', 'footnotes', 'endnotes'):
            if f'word/{chast}.xml' not in z.namelist():
                continue
            rel = f'word/_rels/{chast}.xml.rels'
            adresy = {e.get('Id'): e.get('Target') or '' for e in ET.fromstring(z.read(rel))} if rel in z.namelist() else {}
            kor = ET.fromstring(z.read(f'word/{chast}.xml'))
            misce = 'виноска' if chast != 'document' else 'абзац'
            u_tabl = set()
            for n, tbl in enumerate(kor.iter(W + 'tbl'), 1):
                shapka = None
                for k, tr in enumerate(tbl.findall(W + 'tr'), 1):
                    kl = []
                    for tc in tr.findall(W + 'tc'):
                        pp = [p for p in tc.iter(W + 'p') if p not in u_tabl]
                        u_tabl.update(pp)
                        kl.append(_zlyty([abzats(p, adresy) for p in pp]))
                    shapka = _shapka(kl) or shapka
                    out.append(dict(kl=kl, shapka=None if _shapka(kl) else shapka, de=f'таблиця {n}, рядок {k}'))
            n = 0
            for p in kor.iter(W + 'p'):
                n += 1
                if p not in u_tabl:
                    out.append(dict(kl=[abzats(p, adresy)], shapka=None, de=f'{misce} {n}'))
    return out


def z_xlsx(shliakh):
    import openpyxl
    out = []
    for ws in openpyxl.load_workbook(shliakh, data_only=True).worksheets:
        shapka = None
        for n, r in enumerate(ws.iter_rows(), 1):
            kl = [_iz_shmatkiv([(ua(c.value.strftime('%Y-%m-%d')) if isinstance(c.value, dt.date) else str(c.value) if c.value is not None else '',
                                 (c.hyperlink.target or '') if c.hyperlink else '')]) for c in r]
            sh = _shapka(kl)
            shapka = sh or shapka
            out.append(dict(kl=kl, shapka=None if sh else shapka, de=f'{ws.title}, рядок {n}'))
    return out


POSYL_MD = re.compile(r'\[((?:\\.|[^\[\]\\])*)\]\(([^()\s]*)\)')


def _z_md(t):
    shm, k = [], 0
    for m in POSYL_MD.finditer(t):
        shm += [(t[k:m.start()], ''), (m[1], m[2])]
        k = m.end()
    chysto = [(re.sub(r'\\([^\w\s])', r'\1', s).replace('**', ''), a) for s, a in shm + [(t[k:], '')]]
    return _iz_shmatkiv(chysto)


def _abzatsy(riadky):
    """Рядки (номер, сторінка чи None, текст), розбиті по ширині сторінки, → абзаци [(текст, місце)]. Новий абзац — після порожнього рядка й перед «12. Текст»."""
    out, cur, de = [], [], ['']

    def zakryty():
        if cur:
            out.append((' '.join(cur), de[0]))
            cur.clear()
    for n, stor, r in riadky:
        x = r.strip()
        m = re.match(r'(\d{1,3})\.\s*(?=[^\d\s])', x)               # «12. Текст» і «12.Текст», але не «12.03.2021» і не «1.5»
        if not x or m:
            zakryty()
        if x:
            if not cur:
                de[0] = (f'стор. {stor}, ' if stor else '') + (f'§ {m[1]}' if m else f'рядок {n}')
            cur.append(x)
    zakryty()
    return out


def _bloky_abzatsiv(riadky):
    return [dict(kl=[(t, [(m.start(), m.end(), m[1]) for m in ADRESA.finditer(t)])], shapka=None, de=de) for t, de in _abzatsy(riadky)]


def z_pdf(shliakh):
    try:
        import pypdf
        storinky = [s.extract_text() or '' for s in pypdf.PdfReader(shliakh).pages]
    except ImportError:
        try:
            storinky = subprocess.run(['pdftotext', '-layout', shliakh, '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace').split('\f')
        except (OSError, subprocess.CalledProcessError):
            sys.exit(f'{shliakh}: для PDF потрібен пакет pypdf (python3 -m pip install pypdf) або програма pdftotext')
    riadky = [(n, k, r) for k, s in enumerate(storinky, 1) for n, r in enumerate(s.splitlines(), 1) if not re.fullmatch(r'\s*\d{1,4}\s*', r)]   # без номерів сторінок
    if not any(r.strip() for _, _, r in riadky):
        sys.exit(f'{shliakh}: у PDF немає текстового шару (скан) — спершу розпізнати текст')
    return _bloky_abzatsiv(riadky)


def z_tekstu(shliakh, zlyty=False):
    with open(shliakh, encoding='utf-8-sig', errors='replace') as f:
        t = f.read()
    if zlyty and not shliakh.lower().endswith(('.html', '.htm')):
        return _bloky_abzatsiv([(n, None, r) for n, r in enumerate(t.replace('\f', '\n').splitlines(), 1)])
    if shliakh.lower().endswith(('.html', '.htm')):
        t = re.sub(r'(?is)<(script|style)\b.*?</\1>', ' ', t)
        t = re.sub(r'<a\b[^>]*?href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', lambda m: f"[{re.sub('<[^>]+>', '', m[2])}]({m[1]})", t, flags=re.S | re.I)
        t = re.sub(r'(?i)</t[dh]>\s*(?=<t[dh])', ' | ', re.sub(r'\s*\n\s*', ' ', t))
        t = re.sub(r'(?i)<tr\b[^>]*>', '\n| ', re.sub(r'(?i)</tr>', ' |\n', t))
        t = re.sub(r'\n\s*\n', '\n', html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'</(?:p|li|h\d|div|table)>|<br\s*/?>', '\n', t, flags=re.I))))
    out, shapka = [], None
    for n, r in enumerate(t.splitlines(), 1):
        if r.strip().startswith('|'):
            if re.fullmatch(r'[\s|:-]+', r):
                continue
            kl = [_z_md(x.strip()) for x in re.split(r'(?<!\\)\|', r.strip().strip('|'))]
            sh = _shapka(kl)
            shapka = sh or shapka
            out.append(dict(kl=kl, shapka=None if sh else shapka, de=f'рядок {n}'))
        else:
            shapka = None
            out.append(dict(kl=[_z_md(r)], shapka=None, de=f'рядок {n}'))
    return out


def _shapka(kl):
    """Рядок-шапка реєстру: {роль: номер стовпця}; потрібен короткий стовпець «Заява …» без самих номерів."""
    if len(kl) < 2:
        return None
    s = {}
    for i, (t, _) in enumerate(kl):
        x = t.strip().lower()
        if len(x) > 40 or NOMER.search(x):
            return None
        for rol, v in (('zaiava', r'(?:№\s*)?заяв'), ('sprava', r'справа|назва'), ('ost', r'остаточн'), ('data', r'дата|рішення від'), ('punkty', r'пункт')):
            if rol not in s and re.match(v, x):
                s[rol] = i
                break
    return s if 'zaiava' in s else None


def bloky(shliakh, zlyty=False):
    r = os.path.splitext(shliakh)[1].lower()
    if r not in ('.docx', '.xlsx', '.md', '.txt', '.html', '.htm', '.pdf'):
        sys.exit(f'{shliakh}: формат не підтримується (DOCX, XLSX, MD, TXT, HTML, PDF)')
    return z_docx(shliakh) if r == '.docx' else z_xlsx(shliakh) if r == '.xlsx' else z_pdf(shliakh) if r == '.pdf' else z_tekstu(shliakh, zlyty)


# ---------- посилання ----------

def nomery_punktiv(t):
    out = []
    for m in PUNKTY.finditer(t or ''):
        if PERED_PUNKTOM.search(t[:m.start()]):
            continue
        for a, b in re.findall(r'(\d+)(?:\s*[–—-]\s*(\d+))?', m[1]):
            a, b = int(a), int(b or a)
            out += range(a, b + 1) if a <= b < a + 400 else [a, b]
    return list(dict.fromkeys(out))


def _do_kintsia(t):
    """Частина тексту після посилання, що ще стосується його: до кінця речення, «;» або дужки, яку відкрито раніше."""
    m = KINETS.search(t)
    t = t[:m.start()] if m else t
    glyb = 0
    for i, c in enumerate(t):
        glyb += (c == '(') - (c == ')')
        if glyb < 0:
            if re.match(r'\)\s*,?\s*(?:від\s+\d|пункт|§)', t[i:]):   # «(заява № 1/20) від 5 березня 2020 року, пункт 7»
                glyb = 0
                continue
            return t[:i]
    return t


def posylannia(blok):
    """Посилання блока: itemid або '', назва, заяви, дати, пункти, контекст."""
    out = []
    sh = blok['shapka']
    if sh and sh['zaiava'] < len(blok['kl']):
        def kl(rol):
            return blok['kl'][sh[rol]][0].strip() if rol in sh and sh[rol] < len(blok['kl']) else ''
        zz = NOMER.findall(kl('zaiava'))
        if zz:
            ids = [i for _, pp in blok['kl'] for _, _, i in pp]
            uves = ' | '.join(t for t, _ in blok['kl'])
            inshi_kl = [(t, []) for i, (t, _) in enumerate(blok['kl']) if i not in sh.values()]   # цитати й примітки рядка: справи, названі в них
            return [dict(itemid=ids[0] if ids else '', nazva=kl('sprava'), zaiavy=zz, daty=daty(kl('data')) or daty(uves), punkty=nomery_punktiv(kl('punkty')) or nomery_punktiv('пункти ' + kl('punkty')),
                         ost=daty(kl('ost'))[:1], pered='', uves=uves, inshi=bool(INSHI.search(kl('zaiava'))), de=blok['de'])] \
                + posylannia(dict(kl=inshi_kl, shapka=None, de=blok['de']))
    for t, pos in blok['kl']:
        mitky = [(a, b, i) for a, b, i in pos]
        zaiavy = [m.span() for m in ZAIAVA.finditer(t)]
        for n in NAZVA.finditer(t):                          # номер без слова «заява» одразу після назви справи
            m = PISLIA_NAZVY.match(t, n.end())               # лише перший «№» після назви: далі — вхідні номери скарг, справи тощо
            if m and not any(x < m.end(1) and m.start(1) < y for x, y in zaiavy):
                zaiavy.append(m.span(1))
        for zp, zk in sorted(zaiavy):
            vlasnyk = max((x for x in pos if x[1] <= zp), default=None)
            # номер заяви після посилання HUDOC, якщо між ними немає іншої заяви чи кінця речення, належить йому
            if vlasnyk and not KINETS.search(t[vlasnyk[1]:zp]) and not ZAIAVA.search(t[vlasnyk[1]:zp]):
                continue
            nast = min((x for x in pos if x[0] >= zk), default=None)
            if nast and re.fullmatch(r'[\s,;(—–-]*', t[zk:nast[0]]) and t[nast[0]:nast[1]].startswith('http'):
                continue                                     # надрукована адреса одразу після реквізитів
            mitky.append((zp, zk, ''))
        mitky.sort()
        mezhi = []                                           # де починається посилання: з назви справи перед реквізитами або з тексту-посилання
        for k, (a, b, i) in enumerate(mitky):
            z = mitky[k - 1][1] if k else 0
            nn = [] if i and not ADRESA.search(t[a:b]) else list(NAZVA.finditer(t[z:a]))
            mezhi.append((z + nn[-1].start() if nn else a, nn[-1][1] if nn else ''))
        for k, (a, b, i) in enumerate(mitky):
            napys, z = t[a:b], mitky[k - 1][1] if k else 0
            pislia = _do_kintsia(t[b:mezhi[k + 1][0] if k + 1 < len(mitky) else len(t)])
            pochatok, nz = mezhi[k]
            chuzha = next((n for n in NAZVA.finditer(pislia) if n[1] != (nz or napys)), None)
            pislia = pislia[:chuzha.start()] if chuzha else pislia          # далі — інша справа, названа без номера заяви
            pered = t[z + len(_do_kintsia(t[z:pochatok])) if k else 0:pochatok]
            kinci = [m.end() for m in KINETS.finditer(pered)]
            pered = pered[kinci[-1]:] if kinci else pered    # слова того самого речення перед назвою: «рішення від … у справі»
            if i and not ADRESA.search(napys):
                nz, seg = napys, pislia
            else:
                seg = t[pochatok + (len(nz) + 2 if nz else 0):a] + napys + pislia
            m = re.search(r'остаточн\w*\s*(?:з|від|–|—|-|:)?\s*(\d.{0,25})', seg)
            ost = daty(m[1])[:1] if m else []
            do_nazvy = '' if NAZVA.search(pered) else pered  # дата й пункт перед назвою — лише якщо між ними немає іншої справи
            out.append(dict(itemid=i, nazva=nz.strip(), zaiavy=list(dict.fromkeys(NOMER.findall(seg))), daty=daty(seg) or daty(do_nazvy)[-1:],
                            punkty=nomery_punktiv(seg) or nomery_punktiv(do_nazvy), ost=ost, pered=pered[-90:], uves=t, inshi=bool(INSHI.search(seg)), de=blok['de']))
    return out


# ---------- англомовні посилання (1.1.0, № 604) ----------

_ZN = r'\d{1,5}/\d{2}(?![\d/])'
_DOD = r'(?:\s*\((?:[Nn]o\.\s*\d+|dec\.|just satisfaction|merits|revision|striking out|preliminary objections?|interpretation)\)|\s*\[(?:GC|Committee)\])*'
_VEL = r"[^\W\d_a-z][\w'’\-]*"                               # слово з великої літери
V = re.compile(r'\sv\.\s+')
DATA_PERED = re.compile(r'\b(?:judgment|decision)\s+of\s+(\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]+\s+\d{4})\s+in(?:\s+the\s+case\s+of)?[\s(]*$')
PISLIA_V = re.compile(rf"(?:the\s+)?(?P<derzh>{_VEL}(?:\s+(?:and|of|the|{_VEL}))*?)(?P<dod>{_DOD})\s*[,(]\s*(?:\[GC\]\s*,?\s*)?(?:(?:see\s+)?[Aa]pplications?\s+)?"
                      rf"(?P<z>[Nn]os?\.\s*{_ZN}(?:(?:\s*(?:,|and|&)\s*)+(?:nos?\.\s*)?{_ZN})*)(?P<inshi>\s+and\s+(?:\d+\s+)?others)?")
PISLIA_V_BEZ = re.compile(rf"(?:the\s+)?(?P<derzh>{_VEL}(?:\s+(?:(?:and|of|the)\s+)?{_VEL}){{0,4}})(?P<dod>{_DOD})(?![\w'’\-])")
SPOLUCHNI = set('and et e y i és de del della di du des da dos van von der den ten ter la le el al of for the zur und für e.v. a.s. d.o.o. s.r.o. d.d. sp. z o.o. za'.split())
NE_NAZVA = set('in see compare cf also as thus likewise similarly unlike under but however accordingly following like contrast court its judgment judgments decision decisions case cases by from both '
               'neither nor or either although while whereas since because that this those these such applicant government convention article mutatis mutandis inter alia among e.g i.e when where'.split())
NE_SLOVA = {'the', 'and', 'others', 'other', 'another', 'for', 'von', 'van', 'der', 'den'}


def _bez_diakrytyky(x):
    return ''.join(c for c in unicodedata.normalize('NFKD', (x or '').lower().replace('’', "'")) if not unicodedata.combining(c)).replace('turkiye', 'turkey')


def _zaiavnyk(pered):
    """(назва заявника перед « v. », де вона починається): слова з великої літери та сполучні слова між ними."""
    z = max(0, len(pered) - 240)
    out = []
    for m in reversed(list(re.finditer(r'\S+', pered[z:]))):
        x = m[0]
        ch = x.lstrip('([“"«‘\'')
        if not ch or x[-1] in ',;:)' or not (ch[0].isupper() or ch.lower() in SPOLUCHNI) or len(out) >= 14:
            break
        out.append((ch, z + m.start() + len(x) - len(ch)))
        if ch != x:                                          # дужка чи лапки перед словом — далі назва не йде
            break
    out.reverse()
    while out and (out[0][0].lower() in SPOLUCHNI or out[0][0].lower().rstrip('.') in NE_NAZVA):
        out.pop(0)
    return (' '.join(x for x, _ in out), out[0][1]) if out else ('', 0)


def _mitka_nomera(dod):
    m = re.search(r'\([Nn]o\.\s*(\d+)\)', dod or '')
    return m[1] if m else ''


def posylannia_en(bl):
    """Англомовні посилання документа: ([посилання], [справи, названі без номера заяви]). Повне — «Name v. State [GC], no. 1/20, § 5, 5 March 2020»;
    коротке — «Name, § 5» або «Name, cited above, § 5» за повним посиланням із тією самою назвою заявника."""
    povni, klitynky, bez = {}, [], {}
    for blok in bl:
        for t, pos in blok['kl']:
            mitky, nazvy, z = [], [], 0
            for v in (V.finditer(t) if ' v. ' in t else ()):
                chast = t[z:v.start()]
                i = chast.rfind(' and ') if z else -1               # «A v. Spain and B v. France»: після «and» — уже інша справа
                zn, a = _zaiavnyk(chast)
                if i >= 0 and a <= i:
                    zn, a = _zaiavnyk(chast[i + 5:])
                    a += i + 5
                nazvy.append((v, zn, z + a))
                z = v.end()
            for k, (v, zn, a) in enumerate(nazvy):
                m = PISLIA_V.match(t, v.end()) if zn else None
                if m:
                    mitky.append(dict(a=a, b=m.end(), zn=zn, m=m))
                elif zn and not NAZVA.search(t):
                    m = PISLIA_V_BEZ.match(t, v.end(), nazvy[k + 1][2] if k + 1 < len(nazvy) else len(t))
                    if m:
                        bez.setdefault((zn, _mitka_nomera(m['dod'])), f"{zn} v. {m['derzh']}{m['dod']}")
            klitynky.append((blok, t, pos, mitky))
            for x in mitky:
                povni.setdefault((x['zn'], _mitka_nomera(x['m']['dod'])), x)
    if not povni:
        return [], []
    nazvy = sorted({zn for zn, _ in povni}, key=len, reverse=True)
    korotke = re.compile(r'(?<![\w.’\'-])(?P<n>' + '|'.join(map(re.escape, nazvy)) + rf')(?P<dod>{_DOD})(?:,?\s*cited above)?,\s*(?=§|[Pp]aras?\.|[Pp]aragraphs?\b)')
    out, neodnoznachni = [], {}
    for blok, t, pos, mitky in klitynky:
        for m in korotke.finditer(t):
            if not any(x['a'] <= m.start() < x['b'] for x in mitky):
                kk = [k for k in povni if k[0] == m['n']]
                k = (m['n'], _mitka_nomera(m['dod']))
                k = k if k in povni else kk[0] if len(kk) == 1 else None
                if k:
                    mitky.append(dict(a=m.start(), b=m.end(), zn=m['n'], povne=k))
                else:
                    neodnoznachni.setdefault(m['n'], f"{m['n']}{m['dod']} — коротке посилання, а справ із такою назвою заявника кілька")
        mitky.sort(key=lambda x: x['a'])
        for k, x in enumerate(mitky):
            pislia = _do_kintsia(t[x['b']:mitky[k + 1]['a'] if k + 1 < len(mitky) else len(t)])
            if any(x['a'] <= p[0] <= x['b'] + len(pislia) for p in pos):
                continue                                     # поруч є посилання HUDOC: його перевіряє posylannia()
            if 'povne' in x:
                pv = povni[x['povne']]['dani']
                out.append(dict(pv, punkty=nomery_punktiv(pislia), uves=t, de=blok['de'], korotke=True))
                continue
            m = x['m']
            pered = DATA_PERED.search(t[max(0, x['a'] - 90):x['a']])    # «judgment of 19 January 2017 in Name v. State»: інша дата перед назвою — не дата акта
            rik = re.search(r'\bECHR\s+(\d{4})', pislia)
            dod = m[0] + pislia[:12]
            d = dict(itemid='', nazva=f"{x['zn']} v. {m['derzh']}{m['dod']}", nazva_bez=f"{x['zn']} v. {m['derzh']}", zaiavy=list(dict.fromkeys(NOMER.findall(m['z']))), daty=daty(pislia) or (daty(pered[1]) if pered else []), punkty=nomery_punktiv(pislia),
                     ost=[], pered='', uves=t, inshi=bool(m['inshi']), de=blok['de'], en=True, korotke=False, gc='[GC]' in dod, dec='(dec.)' in dod, rik=int(rik[1]) if rik else None)
            x['dani'] = d
            out.append(d)
    vidomi = {zn for zn, _ in povni}
    return out, [n for (zn, _), n in bez.items() if zn not in vidomi] + list(neodnoznachni.values())


# ---------- HUDOC ----------

def _z_bazy(umova, par):
    db = H.onovyty_indeks(tykho=True)
    if not db:
        return []
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute('SELECT * FROM echr WHERE ' + umova, par)]
    finally:
        con.close()


def _akty(rows):
    """Рішення й ухвали мовою оригіналу, по одному рядку на акт (англійська версія, а без неї — французька)."""
    out = {}
    for r in sorted(rows, key=lambda r: (r.get('doctype') not in ('HEJUD', 'HEDEC'), r.get('itemid') or '')):
        if r.get('doctype') in UKHVALY | RISHENNIA:
            out.setdefault((r.get('ecli') or '', (r.get('kpdate') or '')[:10], r['doctype'] in UKHVALY), r)
    return sorted(out.values(), key=lambda r: r.get('kpdate') or '')


def akty_zaiavy(z):
    if ('z', z) not in _kesh:
        def toi(rr):
            return _akty(r for r in rr if z in H.tokeny(r.get('appno')))
        rr = toi(_z_bazy('appno LIKE ?', (f'%{z}%',)))
        if not rr:
            rr = toi(H.rezultaty(f'contentsitename:ECHR AND appno:"{z}"', H.POLIA_ECHR)[0])
        _kesh['z', z] = rr
    return _kesh['z', z]


def rezoliutsii(z):
    """Резолюції Комітету міністрів щодо виконання рішень за заявою z (нагляд — лише за остаточними рішеннями)."""
    if ('r', z) not in _kesh:
        rr = _z_bazy('appno LIKE ?', (f'%{z}%',)) or H.rezultaty(f'contentsitename:ECHR AND appno:"{z}"', H.POLIA_ECHR)[0]
        _kesh['r', z] = sorted((r for r in rr if re.match(r'H[EF]RES', r.get('doctype') or '') and z in H.tokeny(r.get('appno'))), key=lambda r: r.get('kpdate') or '')
    return _kesh['r', z]


def pislia_palaty(r):
    """Для рішення, у тексті якого немає позначки остаточності: ('vp', дата рішення Великої палати) | ('km', дата резолюції) | ('', '')."""
    d = (r.get('kpdate') or '')[:10]
    for z in sorted(H.tokeny(r.get('appno')))[:1]:
        vp = [a for a in akty_zaiavy(z) if a.get('doctypebranch') == 'GRANDCHAMBER' and a['doctype'] in RISHENNIA and (a.get('kpdate') or '')[:10] > d]
        if vp and r.get('doctypebranch') != 'GRANDCHAMBER':
            return 'vp', vp[0]['kpdate'][:10]
        km = [x for x in rezoliutsii(z) if (x.get('kpdate') or '')[:10] > d]
        if km:
            return 'km', km[0]['kpdate'][:10]
    return '', ''


def oryhinal(itemid):
    """(акт мовою оригіналу, рядок документа, на який веде посилання)."""
    if ('i', itemid) not in _kesh:
        r = H.metadani_dok(itemid)
        o = r
        if r and r.get('doctype') not in UKHVALY | RISHENNIA:
            rr = _akty(_z_bazy('ecli=?', (r['ecli'],))) if r.get('ecli') else []
            rr = rr or [x for z in sorted(H.tokeny(r.get('appno')))[:1] for x in akty_zaiavy(z) if (x.get('kpdate') or '')[:10] == (r.get('kpdate') or '')[:10]]
            o = rr[0] if len(rr) == 1 else None
        _kesh['i', itemid] = (o, r)
    return _kesh['i', itemid]


def ofitsiinyi_pereklad(r):
    """Повний переклад Мін'юсту чи Офісу Уповноваженого того самого акта або None; лише для справ щодо України."""
    if ('u', r['itemid']) not in _kesh:
        pary = H.pereklady_aktu(r) if 'UKR' in (r.get('respondent') or '') else []
        u = H.vybraty_pereklad(r, pary)[0] if pary else None
        _kesh['u', r['itemid']] = u if u and u['status'] == H.MINIUST else None
    return _kesh['u', r['itemid']]


def ostatochnist(r, punkty):
    """('так', дата) | ('ні', '') | ('vp', '') — справу передано до Великої палати | ('', '') — за шапкою тексту; ухвали остаточні з дати ухвалення."""
    d = (r.get('kpdate') or '')[:10]
    if r['doctype'] in UKHVALY:
        return 'так', d
    t = '\n'.join(p['tekst'] for p in punkty[:60])[:6000]
    if re.search(r'REFERRED\s+TO\s+THE\s+GRAND\s+CHAMBER|RENVOY\w+\s+DEVANT\s+LA\s+GRANDE\s+CHAMBRE', t[:1500], re.I):   # 1.2.0: раніше такий напис читався як «рішення Великої палати»
        return 'vp', ''
    m = re.search(r'(?:FINAL|D[ÉE]FINITIF)\s+(\d{2})/(\d{2})/(\d{4})', t)
    if m:
        return 'так', f'{m[3]}-{m[2]}-{m[1]}'
    if re.search(r'will become final|deviendra d[ée]finitif', t):
        return 'ні', ''
    if re.search(r'judgment is final|arr[êe]t est d[ée]finitif', t) or 'GRAND CHAMBER' in t[:200] or 'GRANDE CHAMBRE' in t[:200]:
        return 'так', d
    return '', ''


def norm_nazvy(s):
    s = re.sub(r'\([^()]*\)|[«»„“”"()\[\].,]|\bсправа\b', ' ', (s or '').lower().replace('’', "'").replace('ʼ', "'").replace('`', "'").replace('\xa0', ' '))
    return re.sub(r'\s+', ' ', s).strip()


def skhozha_nazva(ukr, docname):
    """Чи схоже хоч одне слово української назви на слово назви HUDOC: транслітерація або близьке написання (Зубач — Zubac)."""
    vv = H.vyrazy_nazvy(ukr)
    if not vv or len(vv) > 3:                                # довга назва — перекладена назва організації
        return True
    nz = ''.join(c for c in unicodedata.normalize('NFKD', docname.replace('’', "'")) if not unicodedata.combining(c)).lower()
    if any(v.search(nz) for v in vv):
        return True
    lat = [''.join(PROSTA.get(c, c) for c in w) for w in re.findall(r"[\w']+", ukr.lower()) if w not in H.SLUZHBOVI]
    return any(difflib.SequenceMatcher(None, a, b).ratio() >= 0.6 for a in lat for b in re.findall(r"[a-z']{3,}", nz.split(' v. ')[0].split(' c. ')[0]))


def zvirka(x, sohodni=None):
    """Рядок результату для посилання x."""
    o = dict(x, akt='', data='', url='', pereklad='', stan='', prymitka='', nazva_hudoc='')
    pomylky, uvahy, ne = [], [], []

    def hotovo():
        o['stan'] = 'РОЗБІЖНІСТЬ' if pomylky else 'не перевірено' if ne else 'увага' if uvahy else 'збіг'
        o['prymitka'] = '; '.join(pomylky + ne + uvahy)
        return o
    try:
        if x['itemid']:
            r, dok = oryhinal(x['itemid'])
            if not dok:
                ne.append(f"документа {x['itemid']} у HUDOC не знайдено")
                return hotovo()
            if dok is not r and H.klasyfikuvaty_pereklad(dok)['vyd'] == 'резюме':
                uvahy.append('посилання веде на резюме, а не на текст рішення')
            if not r:
                ne.append(f"оригіналу для {x['itemid']} ({dok.get('docname')}) не визначено")
                return hotovo()
        else:
            aa = {a['itemid']: a for z in x['zaiavy'] for a in akty_zaiavy(z)}
            aa = sorted(aa.values(), key=lambda a: a.get('kpdate') or '')
            if not aa:
                ne.append(f"рішень чи ухвал за заявою № {', '.join(x['zaiavy'])} у HUDOC не знайдено: " + ('перевірити номер і назву, до того не цитувати; якщо це справа, у якій рішення ще немає (зокрема власна справа заявника), — зауваження немає' if x.get('en') else 'перевірити номер і назву, до того не цитувати' if x['nazva'] else 'якщо це заява до ЄСПЛ, а не до суду чи органу в Україні, — перевірити номер'))
                return hotovo()
            if x.get('en') and len([a for a in aa if (a.get('kpdate') or '')[:10] in x['daty']]) != 1:   # дата не вказує на один акт: вибір звужують «(dec.)», «ECHR 2015», «[GC]»
                for umova in (lambda a: (a['doctype'] in UKHVALY) == bool(x.get('dec')), lambda a: not x.get('rik') or (a.get('kpdate') or '')[:4] == str(x['rik']),
                              lambda a: not x.get('gc') or a.get('doctypebranch') in (None, 'GRANDCHAMBER')):
                    aa = [a for a in aa if umova(a)] or aa
            zd = [a for a in aa if (a.get('kpdate') or '')[:10] in x['daty']]
            if len(zd) == 1 or len(aa) == 1:
                r = (zd or aa)[0]
            elif x['daty'] and not zd:
                pomylky.append(f"дата: у документі {', '.join(map(ua, x['daty'][:2]))}, у HUDOC за цією заявою — {', '.join(ua(a['kpdate'][:10]) for a in aa[:6])}")
                return hotovo()
            else:
                ne.append(f"за заявою кілька актів ({', '.join(ua(a['kpdate'][:10]) + (' ухвала' if a['doctype'] in UKHVALY else '') for a in aa[:6])}), дати в документі немає")
                return hotovo()
        o.update(akt=r['itemid'], data=(r.get('kpdate') or '')[:10], url=f"https://hudoc.echr.coe.int/eng?i={r['itemid']}", nazva_hudoc=re.sub(r'^CASE OF |^AFFAIRE ', '', r.get('docname') or ''))
        ukhvala, vsi = r['doctype'] in UKHVALY, sorted(H.tokeny(r.get('appno')))
        chuzhi = [z for z in x['zaiavy'] if z not in vsi]
        if x.get('korotke'):
            pass                                             # реквізити звірено на повному посиланні
        elif chuzhi:
            pomylky.append(f"номер заяви: у HUDOC № {', '.join(vsi[:4])}{' …' if len(vsi) > 4 else ''}, у документі № {', '.join(chuzhi)}")
        elif not x['zaiavy']:
            uvahy.append('номера заяви поруч із посиланням немає')
        elif len(x['zaiavy']) < len(vsi) and not x['inshi']:
            uvahy.append(f"у справі заяв — {len(vsi)}, у документі названо {len(x['zaiavy'])} без слів «та інші»")
        if x.get('korotke'):
            pass
        elif not x['daty'] and x.get('rik'):
            if str(x['rik']) != o['data'][:4]:
                uvahy.append(f"«ECHR {x['rik']}», а акт ухвалено {ua(o['data'])}")
        elif not x['daty']:
            uvahy.append('дати немає')
        elif o['data'] not in x['daty']:
            pomylky.append(f"дата: у HUDOC {ua(o['data'])}, у документі {', '.join(map(ua, x['daty'][:3]))}")
        if x['itemid'] or x['pered']:
            p = x['pered'].lower()
            if ukhvala and re.search(r'рішенн\w+\s+(?:\w+\s+){0,6}у\s+справі\W*$|рішенн\w+\W*$', p):
                uvahy.append('це ухвала, а не рішення')
            elif not ukhvala and re.search(r'ухвал\w+\s+(?:\w+\s+){0,6}у\s+справі\W*$|ухвал\w+\W*$', p):
                uvahy.append('це рішення, а не ухвала')
        if x.get('en') and not x.get('korotke'):
            if ukhvala != bool(x.get('dec')):
                uvahy.append('це ухвала (decision), а позначки «(dec.)» немає' if ukhvala else 'позначено «(dec.)», а це рішення (judgment)')
            vp = r.get('doctypebranch')
            if vp and (vp == 'GRANDCHAMBER') != bool(x.get('gc')):
                uvahy.append('акт Великої палати, а позначки «[GC]» немає' if vp == 'GRANDCHAMBER' else 'позначено «[GC]», а акт ухвалила не Велика палата')
            dn = _bez_diakrytyky(o['nazva_hudoc'])
            if ' c. ' not in dn and [w for w in re.findall(r'[^\W\d_]{3,}', _bez_diakrytyky(x['nazva_bez'])) if w not in NE_SLOVA and w not in dn]:
                uvahy.append(f"назва: у HUDOC «{o['nazva_hudoc']}», у документі «{x['nazva']}»")
        tekst = H.tekst(r['itemid'])
        ofits = None if x.get('en') else ofitsiinyi_pereklad(r)
        o['pereklad'] = ofits['itemid'] if ofits else ''
        if not tekst:
            ne.append('HUDOC не віддає тексту: пункти й остаточність не перевірено')
        else:
            stan, d = ostatochnist(r, tekst)
            davnie = (sohodni or dt.date.today()) > dt.date.fromisoformat(o['data']) + dt.timedelta(days=100)
            # 1.2.0: у тексті HUDOC немає позначки FINAL — чи є за тією самою заявою рішення Великої палати або резолюція Комітету міністрів
            shcho, koly = pislia_palaty(r) if stan == 'vp' or (stan != 'так' and davnie) else ('', '')
            if stan == 'vp' or shcho == 'vp':
                uvahy.append('справу передано до Великої палати' + (f': є її рішення від {ua(koly)} — посилатися на нього' if shcho == 'vp' else ' (за шапкою тексту HUDOC): перевірити, чи є її рішення'))
                stan = 'vp'
            elif shcho == 'km':
                if x['ost']:
                    uvahy.append(f'дати остаточності в тексті HUDOC немає (є резолюція Комітету міністрів від {ua(koly)}): названу в документі дату не звірено')
                stan = 'так'
            elif stan == 'ні' and davnie:                        # 1.1.0: спершу давність — у тексті HUDOC давнього рішення може не бути позначки FINAL
                uvahy.append('за текстом HUDOC рішення ще не остаточне, хоча три місяці минули: перевірити, чи не передано справу до Великої палати')
            elif stan == 'ні' and not NE_OST.search(x['uves']):
                uvahy.append('рішення ще не остаточне, у документі цього не сказано')
            elif stan == 'так' and NE_OST.search(x['uves']) and x['itemid'] == '' and len(ZAIAVA.findall(x['uves'])) == 1:
                uvahy.append(f'у документі сказано, що рішення не остаточне, а воно остаточне з {ua(d)}')
            if not stan and (x['ost'] or (sohodni or dt.date.today()) < dt.date.fromisoformat(o['data']) + dt.timedelta(days=200)):
                uvahy.append('остаточність за текстом HUDOC не встановлено')   # давнє рішення без позначки в шапці — не зауваження
            if x['ost'] and stan == 'так' and d and x['ost'][0] != d:
                pomylky.append(f"остаточність: у HUDOC {ua(d)}, у документі {ua(x['ost'][0])}")
            for tt, de in ((tekst, 'тексті'), (H.tekst(ofits['itemid']) if ofits and x['punkty'] else None, "перекладі Мін'юсту")):
                if tt is None or not x['punkty']:
                    continue
                if not any(p['n'] for p in tt):
                    (ne if de == 'тексті' else uvahy).append(f'у {de} HUDOC немає номерів пунктів')
                    continue
                _, prob = H.punkty_dlia_tsytaty(tt, x['punkty'])
                nema = [p.split(':')[0].strip('§ ') for p in prob if 'у тексті немає' in p]
                if nema:
                    (pomylky if de == 'тексті' else uvahy).append(f"у {de} немає пункт{'ів' if len(nema) > 1 else 'у'} {', '.join(nema[:8])}{' …' if len(nema) > 8 else ''}")
                uvahy += [f'{de}: {p}' for p in prob if 'у тексті немає' not in p][:3]
        if x['nazva'] and not x.get('en'):
            hr = norm_nazvy(x['nazva'])
            if ofits:
                n = H.nazva_ukr(ofits['itemid'])
                if n and norm_nazvy(n) != hr and norm_nazvy(n).split(' проти ')[0] != hr:
                    uvahy.append(f"назва в перекладі Мін'юсту — «{n}»")
            elif 'проти' in hr and re.search('[а-яіїєґ]', hr):
                if not skhozha_nazva(hr.split(' проти ')[0], r.get('docname') or ''):
                                       uvahy.append(f"назва не схожа на «{o['nazva_hudoc']}»")
    except SystemExit as e:                                  # hudoc.py: HUDOC недоступний чи відмовив
        ne.append(f'HUDOC недоступний: {str(e)[:120]}')
    return hotovo()


# ---------- звіт ----------

def nazvani_bez_nomera(bl, rr):
    vidomi = {norm_nazvy(r['nazva']) for r in rr if r['nazva']} | {norm_nazvy(r['nazva']) + ' проти україни' for r in rr if r['nazva']}
    out = {}
    for b in bl:
        for t, _ in b['kl']:
            for n in NAZVA.findall(t):
                if norm_nazvy(n) not in vidomi:
                    out.setdefault(norm_nazvy(n), n.strip())
    return list(out.values())


def zvit(rr, bez, dokumenty, dzherelo):
    lich = {s: sum(r['stan'] == s for r in rr) for s in STANY}
    o = [f"# Перевірка посилань на ЄСПЛ: {', '.join(map(os.path.basename, dokumenty))}", '',
         f"posylannia_espl.py {VERSIIA}, {dt.date.today():%d.%m.%Y}; {dzherelo}. Посилань: {len(rr)}, різних актів: {len({r['akt'] for r in rr if r['akt']})}. " + ', '.join(f'{k}: {v}' for k, v in lich.items()) + '.', '']
    for s in STANY[:3]:
        hr = {}
        for r in rr:
            if r['stan'] == s:
                hr.setdefault((r['fail'], r['akt'] or tuple(r['zaiavy']), r['prymitka']), []).append(r)
        if hr:
            o += [f'## {s}: {lich[s]}', '']
            for (f, _, p), x in hr.items():
                r = x[0]
                o.append(f"- «{r['nazva'].strip('«»') or r['nazva_hudoc'] or '?'}», № {', '.join(r['zaiavy'][:3]) or '?'}: {p}. {f}, {'; '.join(dict.fromkeys(y['de'] for y in x))[:200]}." + (f" {r['url']}" if r['url'] else ''))
            o.append('')
    bezp = {}
    for r in rr:
        if r['akt'] and not r['pereklad'] and not r.get('en'):
            bezp.setdefault(r['akt'], r)
    if bezp:
        o += [f"## Без повного перекладу Мін'юсту чи Офісу Уповноваженого — цитувати оригінал: {len(bezp)}", '']
        o += [f"- {r['nazva_hudoc']}, № {', '.join(r['zaiavy'][:2]) or '?'}, {ua(r['data'])}. {r['url']}" for r in bezp.values()] + ['']
    if bez:
        o += [f'## Справи, названі без номера заяви й без посилання (не перевірено): {len(bez)}', ''] + [f'- «{n}»' for n in bez[:60]] + ([f'- … ще {len(bez) - 60}'] if len(bez) > 60 else []) + ['']
    return '\n'.join(o + ['## Межі перевірки', '', '- Зміст пунктів, їх стосунок до доводу й актуальність практики не перевірено: пункт відкрити командою hudoc.py punkt.']) + '\n'


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--dokument', required=True, nargs='+')
    a.add_argument('--out', default='posylannia_espl')
    a.add_argument('--zlyty-riadky', action='store_true', help='TXT із рядками, розбитими по ширині сторінки (текст із PDF)')
    a.add_argument('--version', action='version', version=VERSIIA)
    x = a.parse_args(argv)
    usi, bl, bez_en = [], [], []
    for d in x.dokument:
        b = bloky(d, x.zlyty_riadky)
        bl += b
        en, bn = posylannia_en(b)
        bez_en += bn
        usi += [dict(p, fail=os.path.basename(d)) for p in [p for y in b for p in posylannia(y)] + en]
    if not usi:
        bez = nazvani_bez_nomera(bl, []) + bez_en
        sys.exit('Посилань на ЄСПЛ («заява № …», «… v. …, no. …» чи hudoc.echr.coe.int) у документі не знайдено: перевіряти немає чого (це не означає, що реквізити правильні).'
                 + (f" Без номера заяви названо справ: {len(bez)} ({'; '.join(bez[:5])})." if bez else ''))
    H.onovyty_indeks(tykho=True)
    m = H.indeks_meta() or {}
    dzherelo = f"індекс HUDOC від {str(m['zibrano'])[:10]}" if m.get('zibrano') else 'індексу HUDOC немає — лише запити до HUDOC'
    rr = [zvirka(p) for p in usi]
    z = zvit(rr, nazvani_bez_nomera(bl, usi) + bez_en, x.dokument, dzherelo)
    with open(x.out + '.md', 'w', encoding='utf-8') as f:
        f.write(z)
    with open(x.out + '.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['stan', 'fail', 'de', 'nazva', 'zaiavy', 'daty', 'punkty', 'akt', 'data', 'pereklad', 'prymitka', 'url'], delimiter='\t', extrasaction='ignore')
        w.writeheader()
        w.writerows({k: ', '.join(map(str, v)) if isinstance(v, list) else re.sub(r'\s+', ' ', v) if isinstance(v, str) else v for k, v in r.items()} for r in rr)
    print(z)


if __name__ == '__main__':
    main()
