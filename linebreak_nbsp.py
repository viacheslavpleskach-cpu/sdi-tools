#!/usr/bin/env python3
"""linebreak_nbsp.py — нерозривні пробіли лише в місцях невдалих розривів рядка (Довідник редагування ВРП, розд. 12).

Автор: В'ячеслав Плескач.

  python3 linebreak_nbsp.py <вхідний.docx> <вихідний.docx> [--max-iter 6] [--dry-run]

Порядок (рішення користувача від 21.10.2026):
  * завжди — нерозривний пробіл між «а. с.» і номером аркуша, між «т.» і номером тому;
  * лише в місці невдалого розриву рядка:
      1) однолітерне слово (а, в, з, і, й, о, у) у кінці рядка;
      2) ініціали перенесено окремо від прізвища («Петров / І.І.»);
      3) дата словами розірвана як «23 / жовтня 2026 року» або «23 жовтня 2026 / року»;
      4) «№» або «№№» у кінці рядка окремо від номера.
Документ рендериться (LibreOffice → PDF) з прийнятими правками; у кожному знайденому місці
замінюється ОДИН пробіл (а не всі схожі фрагменти), документ рендериться знову — до --max-iter разів.
Наявні нерозривні пробіли не змінюються; правки вносяться без рецензування (розд. 12).
Таблиці (з 18.12.2026, плагін 1.39.2): кожна клітинка таблиці з видимими межами читається окремо,
тому розриви в клітинках знаходяться, а рядки сусідніх колонок не склеюються; у таблицях
без меж колонки можуть склеюватися, як і раніше.
Верстка Word може трохи відрізнятися від LibreOffice, тому поодинокі розриви можливі.
19.12.2026: пробіл ставиться лише у визначеному входженні фрази; якщо там уже нерозривний пробіл або
входження не визначено — розрив лишається у звіті як невиправлений (раніше — пробіл в іншому входженні фрази).
20.12.2026 (плагін 1.54.0): кожна заміна пишеться в журнал змін без рецензування `zhurnal_bez_reviziy.json` (той самий,
що веде `pravky_tools.py build`): абзац, вид (`nbsp`, `podviinyi_probil`), було / стало, контекст, правило. Журнал — з
`--zhurnal ФАЙЛ` або `zhurnal_bez_reviziy.json` у поточній теці, якщо він там уже є; `--bez-zhurnalu` — не писати.
Тоді `pravky_tools.py check` звіряє ці нерозривні пробіли з журналом поабзацно, а не приймає їх гуртом (`--linebreak`).
28.12.2026 (плагін 1.141.1; реєстр пропозицій, № 561): «№№» у кінці рядка — теж розрив. LibreOffice може розірвати й саме «№№»
між двома знаками, тому в копії для рендеру (не в документі) між ними ставиться з'єднувач слів U+2060.
"""
import argparse, copy, io, json, os, re, shutil, subprocess, sys, tempfile, zipfile
from lxml import etree as ET   # lxml зберігає оголошення просторів імен (mc:Ignorable)

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS = '{%s}' % W
XML_SPACE = '{http://www.w3.org/XML/1998/namespace}space'
MON = 'січня|лютого|березня|квітня|травня|червня|липня|серпня|вересня|жовтня|листопада|грудня'
ONE = set('аАвВзЗіІйЙоОуУ')


# ---------------------------------------------------------------- текст абзаців і вузли w:t
def para_nodes(root):
    """Для кожного абзацу: список (вузол w:t, початок у тексті абзацу) без видалених фрагментів."""
    res = []
    def walk(el, acc, pos):
        for ch in el:
            if not isinstance(ch.tag, str):
                continue
            if ch.tag in (NS + 'del', NS + 'moveFrom'):
                continue
            if ch.tag == NS + 'p':
                continue
            if ch.tag == NS + 't':
                acc.append((ch, pos[0]))
                pos[0] += len(ch.text or '')
            elif ch.tag == NS + 'tab':
                acc.append((None, pos[0])); pos[0] += 1
            elif ch.tag in (NS + 'br', NS + 'cr'):
                acc.append((None, pos[0])); pos[0] += 1
            elif ch.tag == NS + 'noBreakHyphen':
                acc.append((None, pos[0])); pos[0] += 1
            else:
                walk(ch, acc, pos)
    for p in root.iter(NS + 'p'):
        acc, pos = [], [0]
        walk(p, acc, pos)
        text = ''
        for node, start in acc:
            if node is None:
                text += ' '
            else:
                text += node.text or ''
        res.append((p, acc, text))
    return res

def set_char(acc, idx, ch):
    for node, start in acc:
        if node is None:
            continue
        t = node.text or ''
        if start <= idx < start + len(t):
            node.text = t[:idx - start] + ch + t[idx - start + 1:]
            node.set(XML_SPACE, 'preserve')
            return True
    return False

# ---------------------------------------------------------------- рендер
def accepted_copy(src, dst):
    """Копія DOCX із прийнятими правками (для рендеру)."""
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as zout:
        for it in zin.infolist():
            data = zin.read(it.filename)
            if it.filename == 'word/document.xml':
                s = data.decode('utf-8')
                s = re.sub(r'<w:del\b[^>]*/>', '', s)
                s = re.sub(r'<w:del\b[^>]*>.*?</w:del>', '', s, flags=re.S)
                s = re.sub(r'<w:moveFrom\b[^>]*>.*?</w:moveFrom>', '', s, flags=re.S)
                s = re.sub(r'</?w:(?:ins|moveTo)\b[^>]*>', '', s)
                s = s.replace('№№', '№\u2060№')      # лише в копії для рендеру
                data = s.encode('utf-8')
            zout.writestr(it, data)

def _seg_lines(area):
    out = []
    for ln in area.extract_text_lines(layout=False, strip=True):
        t = ln['text'].replace('\u2060', '').strip()
        if t and not re.fullmatch(r'\d{1,3}', t):   # номери сторінок
            out.append(t)
    return out

def page_segments(pg):
    """Сегменти сторінки (вид, рядки): текст поза таблицями («text») і кожна клітинка таблиці («cell») окремо.

    Без цього pdfplumber склеює в один «рядок» текст сусідніх клітинок, і хвіст рядка
    та початок наступного беруться з різних колонок (виправлення 1.39.2).
    Виявляються таблиці з видимими межами клітинок; у таблицях без меж колонки й далі
    можуть склеюватися.
    """
    segs = []   # (верх, лівий край, [рядки])
    try:
        tables = pg.find_tables()
    except Exception:
        tables = []
    rest = pg
    for tb in tables:
        try:
            rest = rest.outside_bbox(tb.bbox)
        except Exception:
            pass
        for c in tb.cells:
            if not c:
                continue
            x0, top, x1, bottom = c
            x0, top = max(x0, pg.bbox[0]), max(top, pg.bbox[1])
            x1, bottom = min(x1, pg.bbox[2]), min(bottom, pg.bbox[3])
            if x1 - x0 < 1 or bottom - top < 1:
                continue
            ls = _seg_lines(pg.within_bbox((x0, top, x1, bottom)))
            if ls:
                segs.append((top, x0, ('cell', ls)))
    if tables:
        # текст поза таблицями — окремими блоками між таблицями (за вертикаллю)
        cuts = sorted((tb.bbox[1], tb.bbox[3]) for tb in tables)
        y = pg.bbox[1]
        for t0, t1 in cuts + [(pg.bbox[3], pg.bbox[3])]:
            if t0 - y >= 1:
                ls = _seg_lines(rest.within_bbox((pg.bbox[0], y, pg.bbox[2], t0)))
                if ls:
                    segs.append((y, -1, ('text', ls)))
            y = max(y, t1)
    else:
        ls = _seg_lines(pg)
        if ls:
            segs.append((pg.bbox[1], -1, ('text', ls)))
    segs.sort(key=lambda s: (round(s[0], 1), s[1]))
    return [s[2] for s in segs]

def render_lines(docx):
    """Рядки рендеру; None — межа між сегментами (клітинками, текстом поза таблицею), через яку розрив не шукається."""
    import pdfplumber
    d = tempfile.mkdtemp()
    acc = os.path.join(d, 'r.docx')
    accepted_copy(docx, acc)
    subprocess.run(['soffice', '--headless', '--convert-to', 'pdf', '--outdir', d, acc],
                   check=True, capture_output=True, timeout=300)
    lines = []
    with pdfplumber.open(os.path.join(d, 'r.pdf')) as pdf:
        for pg in pdf.pages:
            for kind, seg in page_segments(pg):
                if kind == 'cell':                       # клітинка — окремо від усього іншого
                    if lines and lines[-1] is not None:
                        lines.append(None)
                    lines.extend(seg)
                    lines.append(None)
                else:                                    # текст поза таблицями продовжується між сторінками
                    lines.extend(seg)
    shutil.rmtree(d, ignore_errors=True)
    return lines

# ---------------------------------------------------------------- пошук невдалих розривів
def norm(s):
    return re.sub(r'\s+', ' ', s.replace('\u00a0', ' '))

def normmap(text):
    """Нормалізований текст (послідовність пробілів → один пробіл) і відповідність індексів оригіналу."""
    out, imap, prev_sp = [], [], False
    for i, ch in enumerate(text):
        sp = ch in ' \u00a0\t'
        if sp and prev_sp:
            continue
        out.append(' ' if sp else ch); imap.append(i); prev_sp = sp
    return ''.join(out), imap

def bad_breaks(lines):
    out = []   # (опис, хвіст рядка, початок наступного, номер входження в потоці тексту)
    flow = ''
    for idx, (a, b) in enumerate(zip(lines, lines[1:])):
        if a is None:                 # межа сегмента (клітинки таблиці): ключ не перетинає її
            flow += '\n'
            continue
        flow += norm(a) + ' '
        if b is None:
            continue
        wa, wb = a.split(), b.split()
        if not wa or not wb:
            continue
        last, first = wa[-1], wb[0]
        why = None
        if len(last) == 1 and last in ONE:
            why = '1: однолітерне слово в кінці рядка'
        elif re.fullmatch(r'[А-ЯІЇЄҐ]\.[А-ЯІЇЄҐ]\.[,;:.)»]?', first) and re.fullmatch(r'[А-ЯІЇЄҐ][а-яіїєґ’\'-]+', last):
            why = '2: ініціали окремо від прізвища'
        elif re.fullmatch(r'\d{1,2}', last) and re.match(rf'(?:{MON})\b', first):
            why = '3а: дата словами — число окремо від місяця'
        elif re.fullmatch(r'\d{4}', last) and re.match(r'року\b', first) and len(wa) >= 2 and re.fullmatch(MON, wa[-2]):
            why = '3б: дата словами — «року» окремо від року'
        elif last in ('№', '№№'):
            why = f'4: «{last}» у кінці рядка'
        if why:
            tail = ' '.join(wa[-3:])
            head = ' '.join(wb[:2])
            key = norm(tail) + ' ' + norm(head)
            nth = (flow + norm(b)).count(key) - 1 if key in (flow + norm(b)) else 0
            out.append((why, tail, head, max(nth, 0)))
    return out

def norm(s):
    return re.sub(r'\s+', ' ', s.replace(' ', ' '))

def apply(docx_in, docx_out, breaks, always=True, zhurnal=None):
    """zhurnal — список, у який дописуються зміни (журнал змін без рецензування; None — не вести)."""
    zh = zhurnal if zhurnal is not None else []
    with zipfile.ZipFile(docx_in) as z:
        xml = z.read('word/document.xml')
    root = ET.fromstring(xml)
    paras = para_nodes(root)
    done, log = 0, []
    nevyznacheno = []   # розриви, для яких входження в документі не визначено (не виправлено)
    # а) завжди: «а. с.» + номер, «т.» + номер тому
    if always:
        for pi, (p, acc, text) in enumerate(paras):
            for m in re.finditer(r'а\. с\.( )(?=\d)|(?:(?<=\()|(?<=,\s)|(?<=;\s))т\.( )(?=\d)', text):
                i = m.start(1) if m.group(1) else m.start(2)
                if set_char(acc, i, ' '):
                    done += 1; log.append(('завжди: «а. с.» / «т.» + номер', text[max(0, i-12):i+6]))
                    zh.append({'abz': pi, 'typ': 'nbsp', 'bulo': ' ', 'stalo': '\u00a0', 'kontekst': text[max(0, i-20):i+20],
                               'pravylo': 'linebreak_nbsp: завжди «а. с.» / «т.» + номер'})
        paras = para_nodes(root)
    for why, tail, head, nth in breaks:
        key = norm(tail) + ' ' + norm(head)
        occ = []   # (абзац, індекс пробілу)
        for pi, (p, acc, text) in enumerate(paras):
            nt, imap = normmap(text)
            j = nt.find(key)
            while j >= 0:
                k = j + len(norm(tail))          # пробіл між хвостом і наступним рядком (у нормалізованому тексті)
                a0 = imap[k]
                b0 = a0
                while b0 + 1 < len(text) and text[b0 + 1] in ' \u00a0':
                    b0 += 1
                occ.append((pi, a0, b0))
                j = nt.find(key, j + 1)
        if not occ:
            continue
        # 19.12.2026: лише входження з номером nth; якщо номер не визначено однозначно або там уже
        # нерозривний пробіл — нічого не ставити (раніше пробіл ставився в першому-ліпшому іншому входженні
        # фрази, а розрив лишався: проєкт щодо Татіщевої — 8 зайвих нерозривних пробілів за 4 ітерації)
        if nth < len(occ):
            pi, a0, b0 = occ[nth]
        elif len(occ) == 1:
            pi, a0, b0 = occ[0]
        else:
            nevyznacheno.append((why, tail + ' / ' + head))
            continue
        p, acc, text = paras[pi]
        run = text[a0:b0 + 1]
        if ' ' in run:                           # є звичайний пробіл, на якому рядок рветься
            for i in range(b0, a0, -1):          # зайві пробіли вилучити (подвійний пробіл — технічна описка)
                set_char(acc, i, '')
            if b0 > a0:
                zh.append({'abz': pi, 'typ': 'podviinyi_probil', 'bulo': text[a0:b0 + 1], 'stalo': ' ',
                           'kontekst': text[max(0, a0-20):b0+20], 'pravylo': f'linebreak_nbsp: {why}'})
            set_char(acc, a0, '\u00a0')
            zh.append({'abz': pi, 'typ': 'nbsp', 'bulo': ' ', 'stalo': '\u00a0', 'kontekst': text[max(0, a0-20):b0+20],
                       'pravylo': f'linebreak_nbsp: {why}'})
            done += 1; log.append((why, (tail + ' ° ' + head)))
        else:
            nevyznacheno.append((why, tail + ' / ' + head))
        paras = para_nodes(root)
    with zipfile.ZipFile(docx_in) as zin, zipfile.ZipFile(docx_out + '.tmp', 'w', zipfile.ZIP_DEFLATED) as zout:
        for it in zin.infolist():
            data = zin.read(it.filename)
            if it.filename == 'word/document.xml':
                data = ET.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
            zout.writestr(it, data)
    os.replace(docx_out + '.tmp', docx_out)
    for why, frag in nevyznacheno:
        log.append(('не виправлено — входження фрази не визначено', frag))
    return done, log

def dopysaty_zhurnal(shliakh, zminy):
    """Дописати зміни в журнал змін без рецензування (формат pravky_tools.py: {'data', 'tochni', 'zminy'})."""
    dani = {'data': None, 'tochni': [], 'zminy': []}
    if os.path.exists(shliakh):
        with open(shliakh, encoding='utf-8') as f:
            dani = json.load(f)
    dani.setdefault('zminy', []).extend(zminy)
    with open(shliakh, 'w', encoding='utf-8') as f:
        json.dump(dani, f, ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--max-iter', type=int, default=6)
    ap.add_argument('--dry-run', action='store_true', help='лише показати невдалі розриви')
    ap.add_argument('--zhurnal', help='журнал змін без рецензування (типово zhurnal_bez_reviziy.json у поточній теці, якщо він є)')
    ap.add_argument('--bez-zhurnalu', action='store_true', help='не писати журнал')
    a = ap.parse_args()
    zh_shliakh = None if a.bez_zhurnalu else (a.zhurnal or ('zhurnal_bez_reviziy.json' if os.path.exists('zhurnal_bez_reviziy.json') else None))
    zhurnal = []
    if a.dry_run:
        for why, tail, head, _n in bad_breaks(render_lines(a.src)):
            print(f'{why}: …{tail} / {head}…')
        return
    if os.path.abspath(a.src) != os.path.abspath(a.dst):   # дозволено запуск «на місці»
        shutil.copy(a.src, a.dst)
    total, first = 0, True
    for it in range(1, a.max_iter + 1):
        br = bad_breaks(render_lines(a.dst))
        if not br and not first:
            print(f'ітерація {it}: невдалих розривів немає'); break
        n, log = apply(a.dst, a.dst, br, always=first, zhurnal=zhurnal)
        first = False
        total += n
        print(f'ітерація {it}: знайдено розривів {len(br)}, замінено пробілів {n}')
        for why, frag in log:
            print(f'   {why}: …{frag}…')
        if n == 0:
            break
    left = bad_breaks(render_lines(a.dst))
    print(f'усього нерозривних пробілів: {total}; невдалих розривів лишилося: {len(left)}')
    if zh_shliakh:
        dopysaty_zhurnal(zh_shliakh, zhurnal)
        print(f'журнал змін без рецензування: {zh_shliakh} (+{len(zhurnal)})')
    for why, tail, head, _n in left:
        print(f'   не виправлено ({why}): …{tail} / {head}…')

if __name__ == '__main__':
    main()
