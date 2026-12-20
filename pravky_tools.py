# -*- coding: utf-8 -*-
"""Інструменти для перенесення олівцевих правок літературного редактора в DOCX
у режимі рецензування (tracked changes). Версія 3.4 (20.12.2026).

Робоча тека — поточна (cwd). Очікувані файли: orig.docx, scan.pdf, edits.py.

  python3 pravky_tools.py scan              # scan.pdf → pg/ (200 dpi), half/ (напівсторінки 1550 px), grid/ (огляд 8 стор.)
  python3 pravky_tools.py zoom P y0 y1 [x0 x1] [rot] [out.png]   # фрагмент сторінки P → z.png (частки 0..1; rot = 90/-90/180)
  python3 pravky_tools.py index             # orig.docx → u/ + paras.txt («[індекс] текст», {курсив})
  python3 pravky_tools.py build             # правки з edits.py → unpacked/word/document.xml
  python3 pravky_tools.py comments          # коментарі з edits.COMMENTS
  python3 pravky_tools.py pack out.docx
  python3 pravky_tools.py check out.docx [--tochna] [--linebreak]   # відхилити поточні правки = оригінал + журнал; попередні ревізії й коментарі збережено
  python3 pravky_tools.py review A B        # текст «прийняти все» змінених абзаців A..B-1 (NBSP показано «°»)
  python3 pravky_tools.py all out.docx      # build + comments + pack + validate + check

Великий документ (800+ абзаців, сотні правок) збирається 2–4 хв — запускати у фоні.
Великий скан (понад ~50 сторінок) — паралельними агентами: pravky_veliki.py (сторінки, поділ, зведення).

3.3 (20.12.2026, звід v5.10, Р-31/32): нові ревізії отримують ідентифікатори, більші за всі наявні в документі
(раніше завжди з 9001 — у файлі з правками попередньої частини номери повторювалися); `check` відхиляє й приймає
лише ревізії поточного проходу (ідентифікаторів яких немає в orig.docx), а не всі: файл з чужими чи попередніми
правками більше не дає хибного «≠ оригінал»; попередні ревізії (автор, дата, текст) і коментарі мають зберегтися.
Відбір за автором ненадійний (повторна перевірка під тим самим ім'ям), тому — за ідентифікаторами.
Нові коментарі нумеруються після наявних (раніше з 0 — номер повторював коментар оригіналу).
3.4 (20.12.2026, «Реєстр_пропозицій» № 192): мінімальні межі ревізій — у точковій і системній правці незмінні
слова на початку й у кінці фрагмента лишаються поза ревізією («О 11:15» → «Об 11:15» дає «О» → «Об», а не весь
фрагмент); межі — цілими словами (комбіновані символи, поля, якорі коментарів не розриваються: фрагмент лише
звужується всередині вже знайденого збігу, тож бар'єри й унікальність перевіряються за повним фрагментом);
незмінні частини лишаються у своїх runs із власним форматуванням. Вимкнути — `MINIMALNI_REVIZII = False` в edits.py.
3.3.2 (20.12.2026, технічне приймання v5.10): абзаци TOCHNI захищено й від правок у режимі рецензування —
точкова правка (E) у такому абзаці — невдача, системні заміни, лапки, «<…>» і кінцівки його пропускають
(попередження); `check` звіряє прийнятий текст абзаців TOCHNI з оригіналом (раніше системна заміна змінювала
захищений абзац, а `check` цього не бачив). Системна заміна (GENERIC, `gen` у HOOK) переносить нерозривні
пробіли з фрагмента, як точкова (раніше «Кореспонденцію°отримано» після GENERIC ставало звичайним пробілом).
У журналі кожна зміна `build` має позицію `poz` у тексті абзацу оригіналу; `check` звіряє зміни за позицією
(подвійний пробіл — у межах ряду пробілів), записи без `poz` (`linebreak_nbsp.py`) — за видом і кількістю, як раніше.
`TOCHNA_KOPIIA` (без змін без рецензування в усьому документі) правок у режимі рецензування не блокує.
3.3.1 (20.12.2026, приймання аудитора): `check` порівнює текст абзаців (з табуляціями, розривами,
нерозривними дефісами) без нормалізації пробілів і лапок; дозволені лише зміни, записані `build` у журналі
`zhurnal_bez_reviziy.json` (нерозривний пробіл, апостроф, подвійний пробіл — поабзацно, за видом і кількістю),
у захищених абзацах (`TOCHNI` в edits.py, `check --tochna`) — жодних; звіряє текст, автора, дату й якорі
попередніх коментарів і вміст, автора й дату попередніх ревізій; будь-яка розбіжність — код 1.
`build` повертає код 1, якщо є невдачі; дата нових ревізій — фактичний час початку проходу (UTC; стала —
лише через змінну PRAVKY_DATA для тестів); автоматичні технічні правила не зачіпають попередні ревізії й
абзаци TOCHNI; нерозривні пробіли зі знайденого фрагмента переносяться в нову редакцію на незмінних
початку й кінці (раніше «Петров°І.І.» у заміненій фразі ставав звичайним пробілом); нерозривний пробіл
усередині «а. с.» автоматично більше не ставиться (лише «а. с.» + номер і «т.» + номер, промт правок, розд. 4).
`linebreak_nbsp.py` дописує свої заміни в той самий журнал, тож після нього — звичайний `check`; `check --linebreak` —
лише для файла, обробленого без журналу: нерозривні пробіли поза журналом тоді допускаються й лічаться.
3.2 (19.12.2026): розмітка між runs (якорі коментарів, закладки для перехресних посилань, межі прав доступу) —
бар'єр: раніше правка через неї мовчки її видаляла (зник якір чужого коментаря); `proofErr` бар'єром не є;
`check` звіряє ідентифікатори коментарів і закладок оригіналу з результатом.
3.1 (16.12.2026): правка не може захопити фрагмент через уже внесену правку (tracked-фрагмент — бар'єр;
раніше заміна «через» ins/del стирала текст між ними); zoom і scan — для сканів понад 99 сторінок (p-NNN.png).
"""
import collections, datetime, difflib, html, json, os, re, shutil, subprocess, sys, zipfile

AUTHOR = "Літературний редактор"
INITIALS = "ЛР"
# 3.3: дата нових ревізій — фактичний час початку проходу (UTC); стала дата — лише для тестів через PRAVKY_DATA
DATE = os.environ.get('PRAVKY_DATA') or datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
ZHURNAL = 'zhurnal_bez_reviziy.json'
NB = ' '
COMMENT_SCRIPT = '/mnt/skills/public/docx/scripts/comment.py'
VALIDATE_SCRIPT = '/mnt/skills/public/docx/scripts/office/validate.py'

RUN_RE = re.compile(r'<w:r(?:\s[^>]*)?>(?:(?!</?w:r[ >]).)*?</w:r>', re.S)
T_RE = re.compile(r'<w:t(?:\s[^>]*)?>(.*?)</w:t>', re.S)
RPR_RE = re.compile(r'<w:rPr>.*?</w:rPr>', re.S)
PARA_RE = re.compile(r'<w:p[ >].*?</w:p>', re.S)
TRACKED_RE = re.compile(r'<w:(?:ins|del)(?:\s[^>]*)?>.*?</w:(?:ins|del)>', re.S)
SPLIT = re.compile(r'<w:r((?:\s[^>]*)?)>(<w:rPr>(?:(?!</w:rPr>).)*</w:rPr>)?((?:<w:(?:br|tab|noBreakHyphen)/>)+)(<w:t(?:\s[^>]*)?>[^<]*</w:t>)</w:r>', re.S)
# розмітка між runs, яку правка не може поглинути (якорі коментарів, закладки REF-полів, межі прав доступу тощо);
# proofErr (позначки перевірки правопису) поглинати можна
GAP_IGNORE = re.compile(r'<w:proofErr\b[^>]*/>|\s+')
COMPLEX = re.compile(r'<w:(?:noBreakHyphen|softHyphen|tab|br|cr|sym|fldChar|instrText|footnoteReference|endnoteReference|drawing|object)\b')


# ───────────────────────── підготовка XML ─────────────────────────
def safe_merge(xml):
    """Зливає суміжні runs з одним <w:t> і однаковим <w:rPr>, лише якщо між ними нічого немає."""
    def render(it):
        return (f'<w:r>{it["rpr"]}<w:t xml:space="preserve">{it["text"]}</w:t></w:r>'
                if it['only_t'] else it['raw'])
    out, last, pos, merged = [], None, 0, 0
    for m in RUN_RE.finditer(xml):
        gap, pos, run = xml[pos:m.start()], m.end(), m.group(0)
        tm, rm = T_RE.search(run), RPR_RE.search(run)
        rpr = rm.group(0) if rm else ''
        only_t = tm is not None and run.count('<w:t') == 1 and RPR_RE.sub('', run).count('<') == 4
        if last is not None and gap == '' and only_t and last['only_t'] and last['rpr'] == rpr:
            last['text'] += tm.group(1); merged += 1; continue
        if last is not None: out.append(render(last))
        out.append(gap)
        last = {'rpr': rpr, 'text': tm.group(1) if tm else '', 'raw': run, 'only_t': only_t}
    if last is not None: out.append(render(last))
    out.append(xml[pos:])
    return ''.join(out), merged


def prepare(xml):
    xml = xml.replace('<w:lastRenderedPageBreak/>', '')
    xml = re.sub(r'</w:t><w:t(?:\s[^>]*)?>', '', xml)
    before = [''.join(T_RE.findall(p)) for p in PARA_RE.findall(xml)]
    xml, nm = safe_merge(xml)
    xml = SPLIT.sub(lambda m: f'<w:r{m[1]}>{m[2] or ""}{m[3]}</w:r><w:r{m[1]}>{m[2] or ""}{m[4]}</w:r>', xml)
    assert before == [''.join(T_RE.findall(p)) for p in PARA_RE.findall(xml)], 'підготовка змінила текст'
    return xml, nm


# ───────────────────────── tracked-заміна ─────────────────────────
REV_ID = re.compile(r'<w:(?:ins|del)\s[^>]*?w:id="(\d+)"')
ANY_ID = re.compile(r'\bw:id="(\d+)"')


class Doc:
    def __init__(self, xml):
        # 3.3: ідентифікатори нових ревізій — після всіх наявних (попередні частини, чужі правки, коментарі)
        self.xml, self._id = xml, max([9000] + [int(i) for i in ANY_ID.findall(xml)])

    def nid(self):
        self._id += 1
        return self._id

    def paras(self):
        return list(PARA_RE.finditer(self.xml))

    @staticmethod
    def _plain(rpr, text):
        return f'<w:r>{rpr}<w:t xml:space="preserve">{text}</w:t></w:r>'

    def _mk(self, rpr, old, new):
        out = []
        if old:
            out.append(f'<w:del w:id="{self.nid()}" w:author="{AUTHOR}" w:date="{DATE}">'
                       f'<w:r>{rpr}<w:delText xml:space="preserve">{old}</w:delText></w:r></w:del>')
        if new:
            out.append(f'<w:ins w:id="{self.nid()}" w:author="{AUTHOR}" w:date="{DATE}">'
                       f'<w:r>{rpr}<w:t xml:space="preserve">{new}</w:t></w:r></w:ins>')
        return ''.join(out)

    def replace(self, old, new, expect=None, para=None, skip_italic=True, mezhi=(0, 0)):
        """Замінює old → new (del+ins) у вказаному абзаці. Runs у <w:ins>/<w:del> пропускаються;
        runs із полями, виносками, br/tab/noBreakHyphen — бар'єри; розмітка між runs (крім proofErr) — теж бар'єр;
        курсивні runs — лише з skip_italic=False."""
        applied = 0
        while True:
            paras = self.paras()
            rng = range(len(paras)) if para is None else ([para] if isinstance(para, int) else para)
            found = None
            for pi in rng:
                pm = paras[pi]; ptxt = pm.group(0)
                marked = [(mm.start(), mm.end()) for mm in TRACKED_RE.finditer(ptxt)]
                runs, last_mark = [], None
                for rm in RUN_RE.finditer(ptxt):
                    mk = next((ab for ab in marked if ab[0] <= rm.start() < ab[1]), None)
                    if mk is not None:   # tracked-фрагмент — бар'єр: збіг через нього неможливий
                        if mk != last_mark:
                            runs.append([rm.start(), rm.end(), '', '\x00', False, False]); last_mark = mk
                        continue
                    r = rm.group(0); tm = T_RE.search(r)
                    cx = bool(COMPLEX.search(r)) or len(T_RE.findall(r)) > 1
                    runs.append([rm.start(), rm.end(), r, tm.group(1) if tm else '', '<w:i/>' in r, tm is not None and not cx])
                if not runs: continue
                concat = ''.join(r[3] for r in runs)
                cmap = [(ri, off) for ri, r in enumerate(runs) for off in range(len(r[3]))]
                idx = concat.find(old)
                while idx >= 0:
                    span = cmap[idx: idx + len(old)]
                    inv = sorted({c[0] for c in span})
                    if (skip_italic and any(runs[i][4] for i in inv)) or any(not runs[i][5] for i in range(inv[0], inv[-1] + 1)) \
                            or any(GAP_IGNORE.sub('', ptxt[runs[i - 1][1]:runs[i][0]]) for i in range(inv[0] + 1, inv[-1] + 1)):
                        idx = concat.find(old, idx + 1); continue
                    found = (pm.start(), runs, span, inv); break
                if found: break
            if not found: break
            pstart, runs, span, inv = found
            p_, s_ = mezhi   # 3.4: ревізія — лише ядро всередині знайденого збігу
            if p_ or s_:
                span = span[p_:len(span) - s_]
                old_r, new_r = old[p_:len(old) - s_], new[p_:len(new) - s_]
                inv = sorted({c[0] for c in span})
            else:
                old_r, new_r = old, new
            first, last = inv[0], inv[-1]
            rf = RPR_RE.search(runs[first][2]); rf = rf.group(0) if rf else ''
            rl = RPR_RE.search(runs[last][2]); rl = rl.group(0) if rl else ''
            pre, post = runs[first][3][:span[0][1]], runs[last][3][span[-1][1] + 1:]
            parts = ([self._plain(rf, pre)] if pre else []) + [self._mk(rf, old_r, new_r)] + ([self._plain(rl, post)] if post else [])
            self.xml = self.xml[:pstart + runs[first][0]] + ''.join(parts) + self.xml[pstart + runs[last][1]:]
            applied += 1
            if expect is not None and applied >= expect: break
        if expect is not None and applied != expect:
            raise AssertionError(f"{old!r}: застосовано {applied}, очікувалось {expect}")
        if applied == 0:
            raise AssertionError(f"{old!r}: НЕ ЗНАЙДЕНО")
        return applied


# ───────────────────────── допоміжне ─────────────────────────
APOSTROFY = "'`ʼ"


def vyd_zminy(bulo, stalo):
    """Вид дозволеної зміни без рецензування (для журналу й check)."""
    if bulo == ' ' and stalo == NB: return 'nbsp'
    if bulo in APOSTROFY and stalo == '’': return 'apostrof'
    return 'inshe'


SLOVO_RE = re.compile(r'\S+\s*|\s+')


def minimalni_mezhi(old, new):
    """3.4: (p, s) — довжини спільних цілих слів (разом із пробілами після них) на початку й у кінці old і new;
    ядро ревізії — old[p:len(old)-s] → new[p:len(new)-s]. Ядро старого тексту не буває порожнім (тоді — чисте
    вставлення без опори; одне слово повертається в ревізію)."""
    if old == new: return 0, 0
    to, tn = SLOVO_RE.findall(old), SLOVO_RE.findall(new)
    i = 0
    while i < min(len(to), len(tn)) and to[i] == tn[i]: i += 1
    j = 0
    while j < min(len(to), len(tn)) - i and to[-1 - j] == tn[-1 - j]: j += 1
    while i + j >= len(to) and (i or j):   # ядро старого порожнє — повернути слово в ревізію
        if j: j -= 1
        else: i -= 1
    p = sum(map(len, to[:i])); s = sum(map(len, to[len(to) - j:])) if j else 0
    # спільні пробіли на краях ядра — теж поза ревізією («О » → «Об » дає «О» → «Об»)
    while len(old) - s - p > 1 and len(new) - s - p > 1 and old[p].isspace() and old[p] == new[p]: p += 1
    while len(old) - s - p > 1 and len(new) - s - p > 1 and old[-1 - s].isspace() and old[-1 - s] == new[-1 - s]: s += 1
    return p, s


def perenesty_nbsp(a, new):
    """3.3: нерозривні пробіли зі знайденого фрагмента a — у new на тих самих місцях незмінних початку й кінця.
    Повертає (new, кількість нерозривних пробілів у зміненій середині, які перенести не можна)."""
    if NB not in a: return new, 0
    a_s = a.replace(NB, ' ')
    p = 0
    while p < min(len(a_s), len(new)) and a_s[p] == new[p]: p += 1
    s = 0
    while s < min(len(a_s), len(new)) - p and a_s[-1 - s] == new[-1 - s]: s += 1
    out, vtr = list(new), 0
    for i, ch in enumerate(a):
        if ch != NB: continue
        if i < p: out[i] = NB
        elif i >= len(a) - s: out[len(new) - (len(a) - i)] = NB
        else: vtr += 1
    return ''.join(out), vtr


def _cwd_import_edits():
    sys.path.insert(0, os.getcwd())
    import importlib, edits
    importlib.reload(edits)
    return edits


def cmd_scan():
    from PIL import Image
    import glob
    for dname in ('pg', 'half', 'grid'): os.makedirs(dname, exist_ok=True)
    subprocess.run(['pdftoppm', '-r', '200', '-png', 'scan.pdf', 'pg/p'], check=True)
    fs = sorted(glob.glob('pg/p-*.png'))
    w = 3 if len(fs) > 99 else 2
    for f in fs:
        n = re.search(r'-(\d+)\.png$', f).group(1).zfill(w)
        if not f.endswith(f'p-{n}.png'): os.rename(f, f'pg/p-{n}.png'); f = f'pg/p-{n}.png'
        im = Image.open(f); W, H = im.size
        for k, (a, b) in enumerate([(0, 0.52), (0.48, 1)]):
            c = im.crop((0, int(H * a), W, int(H * b))); s = 1550 / W
            c.resize((1550, int(c.height * s))).convert('L').save(f'half/{n}{"ab"[k]}.png')
    fs = sorted(glob.glob('pg/p-*.png'))
    for g in range(0, len(fs), 8):
        ims = [Image.open(f).convert('L').resize((413, 584)) for f in fs[g:g + 8]]
        G = Image.new('L', (413 * 4, 584 * 2), 255)
        for i, im in enumerate(ims): G.paste(im, ((i % 4) * 413, (i // 4) * 584))
        G.save(f'grid/g{g // 8:02d}.png')
    print('сторінок:', len(fs))


def page_png(pg):
    """Файл сторінки скану: pdftoppm дає p-01.png або p-001.png залежно від кількості сторінок."""
    import glob
    for w in (2, 3, 4):
        f = f'pg/p-{int(pg):0{w}d}.png'
        if os.path.exists(f): return f
    raise SystemExit(f'немає сторінки {pg} у pg/ (є: {", ".join(sorted(glob.glob("pg/p-*.png"))[:3])} …)')


def cmd_zoom(pg, y0, y1, x0='0', x1='1', rot='0', out='z.png'):
    from PIL import Image
    im = Image.open(page_png(pg)); W, H = im.size
    c = im.crop((int(W * float(x0)), int(H * float(y0)), int(W * float(x1)), int(H * float(y1))))
    if int(rot): c = c.rotate(int(rot), expand=True)
    s = 1550 / c.width
    c.resize((int(c.width * s), int(c.height * s))).save(out)
    print(out)


def cmd_index():
    shutil.rmtree('u', ignore_errors=True)
    subprocess.run(['unzip', '-q', 'orig.docx', '-d', 'u/'], check=True)
    x = open('u/word/document.xml', encoding='utf-8').read()
    ps = PARA_RE.findall(x)
    with open('paras.txt', 'w', encoding='utf-8') as out:
        for i, p in enumerate(ps):
            t = ''
            for rm in RUN_RE.finditer(p):
                r = rm.group(0); tt = ''.join(T_RE.findall(r))
                if '<w:noBreakHyphen/>' in r: tt = '‑' + tt
                t += ('{' + tt + '}') if '<w:i/>' in r and tt else tt
            out.write(f'[{i}] {t}\n')
    print('абзаців:', len(ps), '→ paras.txt')


# ───────────────────────── збирання ─────────────────────────
def cmd_build():
    ed = _cwd_import_edits()
    shutil.rmtree('unpacked', ignore_errors=True)
    subprocess.run(['unzip', '-q', 'orig.docx', '-d', 'unpacked/'], check=True)
    P = 'unpacked/word/document.xml'
    xml, nm = prepare(open(P, encoding='utf-8').read())
    d = Doc(xml)
    st = {'n': 0, 'fails': [], 'poperedzhennia': []}
    zhurnal = []
    tochni_povni = set(getattr(ed, 'TOCHNI', []))   # 3.3.2: захищені й від правок у режимі рецензування
    tochni = set(range(len(PARA_RE.findall(xml)))) if getattr(ed, 'TOCHNA_KOPIIA', False) else set(tochni_povni)
    orig_ids = set(REV_ID.findall(xml))
    minimalni = getattr(ed, 'MINIMALNI_REVIZII', True)   # 3.4

    def poz_u_originali(seg, indeksy):
        """3.3.2: позиції символів seg[і] у тексті абзацу оригіналу (tekst_z_reviziiamy після відхилення поточних правок)."""
        lst = list(seg)
        for k, i in enumerate(indeksy): lst[i] = chr(0xE000 + k)
        m = ''.join(lst)
        t = tekst_z_reviziiamy(vidkhylyty(m, set(REV_ID.findall(m)) - orig_ids))
        return [t.find(chr(0xE000 + k)) for k in range(len(indeksy))]

    def zakhyshchenyi(pi, shcho):
        if pi in tochni_povni:
            st['poperedzhennia'].append(f'[{pi}] абзац захищено (TOCHNI) — {shcho} не застосовано')
            return True
        return False

    def ptext(pi):   # текст без tracked-фрагментів (ні ins, ні del); на їхньому місці — бар'єр \x00
        return ''.join(T_RE.findall(TRACKED_RE.sub('<w:t>\x00</w:t>', d.paras()[pi].group(0))))

    def atext(pi):   # текст «прийняти все»
        x = re.sub(r'<w:del(?:\s[^>]*)?>.*?</w:del>', '', d.paras()[pi].group(0), flags=re.S)
        return ''.join(T_RE.findall(x))

    def adapt(pi, old):  # дозволяє NBSP на місці пробілу в old
        b = ptext(pi)
        if old in b: return old
        m = re.search('[  ]+'.join(re.escape(p) for p in old.split(' ')), b)
        return m.group(0) if m else None

    def rep(pi, old, new, exp=1, it=False):
        if pi in tochni_povni:
            st['fails'].append(f'[{pi}] абзац захищено (TOCHNI): правку {old[:40]!r} не внесено'); return
        a = adapt(pi, old)
        if a is None:
            st['fails'].append(f'[{pi}] НЕ ЗНАЙДЕНО {old[:60]!r}'); return
        new, vtracheno = perenesty_nbsp(a, new)
        if vtracheno:
            st['poperedzhennia'].append(f'[{pi}] нерозривних пробілів у зміненій частині фрагмента {old[:40]!r}: {vtracheno} — не перенесено')
        try:
            st['n'] += d.replace(a, new, expect=exp, para=pi, skip_italic=not it,
                                 mezhi=minimalni_mezhi(a, new) if minimalni else (0, 0))
        except AssertionError as e:
            st['fails'].append(f'[{pi}] {e}')

    def gen(paras, old, new, it=True):
        """Системна заміна в кожному з абзаців paras (усі входження)."""
        for pi in paras:
            if zakhyshchenyi(pi, f'системну заміну {old[:40]!r}'): continue
            for _ in range(60):
                a = adapt(pi, old)
                if a is None: break
                nove, vtr = perenesty_nbsp(a, new)   # 3.3.2: як у точковій правці
                if vtr:
                    st['poperedzhennia'].append(f'[{pi}] нерозривних пробілів у зміненій частині фрагмента {old[:40]!r}: {vtr} — не перенесено')
                try:
                    st['n'] += d.replace(a, nove, expect=1, para=pi, skip_italic=not it,
                                         mezhi=minimalni_mezhi(a, nove) if minimalni else (0, 0))
                except AssertionError:
                    st['fails'].append(f'[{pi}] системна заміна не застосована {old!r}'); break

    def tail(pi, fn):
        """Зміна кінця абзацу: fn(хвіст) → новий хвіст (напр. додати «;»)."""
        if zakhyshchenyi(pi, 'зміну кінцівки'): return
        t = ptext(pi).rstrip(); k = 6
        while t.count(t[-k:]) > 1 and k < len(t): k += 2
        old = t[-k:]; new = fn(old)
        if '\x00' in old: st['fails'].append(f'[{pi}] кінцівка перетинає наявну правку'); return
        if new != old:
            try: st['n'] += d.replace(old, new, expect=1, para=pi, skip_italic=False)
            except AssertionError as e: st['fails'].append(f'[{pi}] кінцівка {e}')

    # 1) точкові правки
    for item in ed.E:
        pi, old, new, exp = item[:4]
        rep(pi, old, new, exp, item[4] if len(item) > 4 else False)
    # 2) системні заміни: (абзаци, old, new[, курсив=True])
    for g in getattr(ed, 'GENERIC', []):
        gen(g[0], g[1], g[2], g[3] if len(g) > 3 else True)
    # 3) вкладені лапки «…» → “…” в абзацах-фрагментах цитат (зовнішніх лапок у них немає)
    for pi in getattr(ed, 'NESTED', []):
        if zakhyshchenyi(pi, 'внутрішні лапки'): continue
        for q, r in (('«', '“'), ('»', '”')):
            for _ in range(30):
                if q not in ptext(pi): break
                try: st['n'] += d.replace(q, r, expect=1, para=pi, skip_italic=False)
                except AssertionError: st['fails'].append(f'[{pi}] лапки {q}'); break
    # 4) абзаци з крапками («…..», «<...>») → «<…>»
    for pi in getattr(ed, 'ELLIPSIS', []):
        if zakhyshchenyi(pi, '«<…>»'): continue
        t = ptext(pi).strip()
        if '\x00' in t: st['fails'].append(f'[{pi}] <…> абзац уже має правки'); continue
        try: st['n'] += d.replace(t, '&lt;…&gt;', expect=1, para=pi, skip_italic=False)
        except AssertionError as e: st['fails'].append(f'[{pi}] <…> {e}')
    # 5) довільний гачок для специфічних системних правил документа
    if hasattr(ed, 'HOOK'):
        ed.HOOK(dict(d=d, rep=rep, gen=gen, tail=tail, ptext=ptext, atext=atext, st=st, re=re))

    # ── технічні зміни без рецензування ──
    def set_chars(pi, fn, dzherelo):
        # 3.3: текст усередині ревізій (попередніх і поточних) і захищені абзаци (TOCHNI) не змінюються; кожна зміна — у журнал
        if pi in tochni: return 0
        spans = list(PARA_RE.finditer(d.xml)); m = spans[pi]; seg = m.group(0)
        trek = [(x.start(), x.end()) for x in TRACKED_RE.finditer(seg)]
        cells = []
        for tm in re.finditer(r'<w:t(?:\s[^>]*)?>([^<]*)</w:t>', seg):
            if any(a <= tm.start() < b for a, b in trek): continue
            cells += [tm.start(1) + j for j in range(len(tm.group(1)))]
        c_ = ''.join(seg[c] for c in cells)
        ch = fn(c_)
        if not ch: return 0
        lst = list(seg)
        pozy = dict(zip(sorted(ch), poz_u_originali(seg, [cells[o] for o in sorted(ch)])))
        for off, c in sorted(ch.items()):
            zhurnal.append({'abz': pi, 'typ': vyd_zminy(lst[cells[off]], c), 'bulo': lst[cells[off]], 'stalo': c, 'poz': pozy[off],
                            'kontekst': c_[max(0, off - 20):off + 20], 'pravylo': dzherelo})
            lst[cells[off]] = c
        d.xml = d.xml[:m.start()] + ''.join(lst) + d.xml[m.end():]
        return len(ch)

    auto = 0
    for pi, frag in getattr(ed, 'NBSP', []):
        def f(c, frag=frag, pi=pi):
            parts = frag.split('~')
            pat = '([  ])'.join(re.escape(p).replace('\\ ', '[  ]') for p in parts)
            out, found = {}, False
            for mm in re.finditer(pat, c):
                found = True
                for g in range(1, len(parts)):
                    if c[mm.start(g)] == ' ': out[mm.start(g)] = NB
            if not found: st['fails'].append(f'[{pi}] NBSP не знайдено {frag!r}')
            return out
        auto += set_chars(pi, f, 'NBSP (позначка редактора)')

    A, B = ed.RANGE   # межі частини (абзаци A..B включно) для автоматичних правил
    # 3.3: лише «а. с.» + номер і «т.» + номер (промт правок, розд. 4); усередині «а. с.» — не ставити
    RULES = [r'(?<![А-Яа-яІЇЄҐіїєґ])а\.[  ]с\. (?=\d)', r'(?<![А-Яа-яІЇЄҐіїєґ])т\. (?=\d)']
    for pi in range(A, B + 1):
        def f(c):
            out = {}
            for r in RULES:
                for mm in re.finditer(r, c): out[mm.end() - 1] = NB
            for mm in re.finditer(r'(?<=[А-Яа-яІЇЄҐіїєґ])["\'`ʼ](?=[а-яіїєґ])', c): out[mm.start()] = '’'
            return out
        auto += set_chars(pi, f, 'RANGE: а. с., т., апостроф')
    cnt = [0]
    for pi in range(A, B + 1):   # подвійні пробіли — поза ревізіями й захищеними абзацами, кожен випадок у журнал
        if pi in tochni: continue
        m = list(PARA_RE.finditer(d.xml))[pi]; seg = m.group(0)
        trek = [(x.start(), x.end()) for x in TRACKED_RE.finditer(seg)]
        def dbl(tm, pi=pi, trek=trek, seg=seg):
            if any(a <= tm.start() < b for a, b in trek): return tm.group(0)
            s = tm.group(2)
            for mm in re.finditer(r'(?<=\S)(  +)(?=\S)', s):
                cnt[0] += 1
                poz = poz_u_originali(seg, [tm.start(2) + mm.start(1) + 1])[0]   # перший зайвий пробіл
                zhurnal.append({'abz': pi, 'typ': 'podviinyi_probil', 'bulo': mm.group(1), 'stalo': ' ', 'poz': poz,
                                'kontekst': s[max(0, mm.start() - 20):mm.end() + 20], 'pravylo': 'RANGE: подвійні пробіли'})
            return tm.group(1) + re.sub(r'(?<=\S)  +(?=\S)', ' ', s) + tm.group(3)
        nova = re.sub(r'(<w:t(?:\s[^>]*)?>)([^<]*)(</w:t>)', dbl, seg)
        d.xml = d.xml[:m.start()] + nova + d.xml[m.end():]
    open(P, 'w', encoding='utf-8').write(d.xml)
    with open(ZHURNAL, 'w', encoding='utf-8') as fz:
        json.dump({'data': DATE, 'tochni': sorted(tochni), 'tochni_povni': sorted(tochni_povni), 'zminy': zhurnal}, fz, ensure_ascii=False, indent=1)
    print('злито runs', nm, '| правок', st['n'], '| NBSP/апостроф', auto, '| подвійні пробіли', cnt[0], '| невдачі', len(st['fails']),
          '| змін без рецензування (журнал', ZHURNAL + ')', len(zhurnal), '| дата правок', DATE)
    for f_ in st['fails']: print('  ', f_)
    for f_ in st['poperedzhennia']: print('   увага:', f_)
    return len(st['fails'])


def cmd_comments():
    ed = _cwd_import_edits()
    P = 'unpacked/word/document.xml'
    PPR = re.compile(r'^<w:p[^>]*>\s*<w:pPr>.*?</w:pPr>', re.S)
    CR = '<w:r><w:rPr><w:rStyle w:val="CommentReference"/></w:rPr><w:commentReference w:id="{i}"/></w:r>'
    s = open(P, encoding='utf-8').read()
    # 3.3: номери нових коментарів — після наявних (раніше з 0: у файлі з коментарями попередньої частини
    # чи чужими коментарями номер повторювався, і якір вів не до того коментаря)
    cx = 'unpacked/word/comments.xml'
    nayavni = [int(i) for i in re.findall(r'<w:comment\s[^>]*?w:id="(\d+)"', open(cx, encoding='utf-8').read())] if os.path.exists(cx) else []
    nayavni += [int(i) for i in re.findall(r'<w:comment(?:RangeStart|Reference)\s[^>]*?w:id="(\d+)"', s)]
    cid = max(nayavni) + 1 if nayavni else 0
    pochatok = cid
    for pi, text in sorted(ed.COMMENTS, key=lambda x: -x[0]):   # з кінця документа
        spans = list(PARA_RE.finditer(s)); p = spans[pi].group(0)
        subprocess.run(['python3', COMMENT_SCRIPT, 'unpacked/', text, '--id', str(cid), '--author', AUTHOR, '--initials', INITIALS], check=True, capture_output=True)
        m = PPR.search(p); pos = m.end() if m else p.index('>') + 1
        new = p[:pos] + f'<w:commentRangeStart w:id="{cid}"/>' + p[pos:-len('</w:p>')] + f'<w:commentRangeEnd w:id="{cid}"/>' + CR.format(i=cid) + '</w:p>'
        s = s[:spans[pi].start()] + new + s[spans[pi].end():]
        cid += 1
    open(P, 'w', encoding='utf-8').write(s)
    print('коментарів:', cid - pochatok)


def cmd_pack(out):
    src = 'unpacked'
    names = sorted((os.path.relpath(os.path.join(r, f), src) for r, _, fs in os.walk(src) for f in fs),
                   key=lambda n: (n != '[Content_Types].xml', n))
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for n in names: z.write(os.path.join(src, n), n)
    print('→', out)


REV_EL = re.compile(r'<w:(ins|del)(\s[^>]*)>(.*?)</w:\1>', re.S)


def potochni_ids(orig, new):
    """Ідентифікатори ревізій поточного проходу: є в результаті, немає в оригіналі."""
    return set(REV_ID.findall(new)) - set(REV_ID.findall(orig))


def _rev_id(attrs):
    m = re.search(r'w:id="(\d+)"', attrs)
    return m.group(1) if m else None


def vidkhylyty(xml, ids):
    """Відхилити лише ревізії з ids: вставки прибрати, вилучення повернути як звичайний текст."""
    def f(m):
        if _rev_id(m[2]) not in ids:
            return m[0]
        return '' if m[1] == 'ins' else m[3].replace('<w:delText', '<w:t').replace('</w:delText>', '</w:t>')
    return REV_EL.sub(f, xml)


def pryiniaty(xml, ids):
    """Прийняти лише ревізії з ids: вставки розгорнути, вилучення прибрати."""
    def f(m):
        if _rev_id(m[2]) not in ids:
            return m[0]
        return m[3] if m[1] == 'ins' else ''
    return REV_EL.sub(f, xml)


TEKST_TOK = re.compile(r'<w:(?:t|delText)(?:\s[^>]*)?>([^<]*)</w:(?:t|delText)>|<w:(tab|br|cr|noBreakHyphen|softHyphen|sym)\b[^>]*/>')
SPETS = {'tab': '\t', 'br': '\n', 'cr': '\n', 'noBreakHyphen': '\u2011', 'softHyphen': '\u00ad', 'sym': '\ufffc'}


def tokeny(xml):
    """3.3: текст фрагмента з табуляціями, розривами й нерозривними дефісами (властивості абзацу — не текст)."""
    xml = re.sub(r'<w:pPr>.*?</w:pPr>', '', xml, flags=re.S)
    return html.unescape(''.join(m[1] if m[2] is None else SPETS[m[2]] for m in TEKST_TOK.finditer(xml)))


def tekst_z_reviziiamy(par):
    """Текст абзацу з видимими ревізіями: {+вставка|автор+}, [-вилучення|автор-] — для порівняння з оригіналом."""
    out, pos = [], 0
    for m in REV_EL.finditer(par):
        out.append(tokeny(par[pos:m.start()]))
        avt = (re.search(r'w:author="([^"]*)"', m[2]) or [None, ''])[1]
        txt = tokeny(m[3])
        out.append(('{+' if m[1] == 'ins' else '[-') + txt + '|' + avt + ('+}' if m[1] == 'ins' else '-]'))
        pos = m.end()
    out.append(tokeny(par[pos:]))
    return ''.join(out)


def rozbizhnosti_poz(a, b):
    """3.3.2: як rozbizhnosti, але дозволені зміни — переліком (вид, i1, i2) з позиціями в a."""
    zminy, inshi = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == 'equal': continue
        if op == 'replace' and i2 - i1 == j2 - j1:
            for k, (x, y) in enumerate(zip(a[i1:i2], b[j1:j2])):
                v = vyd_zminy(x, y)
                if v == 'inshe': inshi.append(f'{x!r}→{y!r} у «{a[max(0, i1 - 15):i2 + 15]}»')
                else: zminy.append((v, i1 + k, i1 + k + 1))
        elif op == 'delete' and set(a[i1:i2]) == {' '} and ((i1 and a[i1 - 1] in ' ' + NB) or (i2 < len(a) and a[i2] in ' ' + NB)):
            zminy.append(('podviinyi_probil', i1, i2))
        else:
            inshi.append(f'{op}: «{a[i1:i2]}» → «{b[j1:j2]}» у «{a[max(0, i1 - 15):i2 + 15]}»')
    return zminy, inshi


def zistavyty_zhurnal(zminy, zapysy):
    """3.3.2: зміни (вид, i1, i2) абзацу ↔ записи журналу. Записи з poz — за позицією (подвійний пробіл — у межах ряду),
    без poz — за видом. Повертає (зміни без запису, записи без зміни)."""
    z_poz = [z for z in zapysy if 'poz' in z]
    bez_poz = collections.Counter(z['typ'] for z in zapysy if 'poz' not in z)
    zalyshok = []
    for v, i1, i2 in zminy:
        for z in z_poz:
            if z['typ'] != v: continue
            p = z['poz']
            if (v == 'podviinyi_probil' and i1 - 1 <= p <= i2) or (v != 'podviinyi_probil' and p == i1):
                z_poz.remove(z); break
        else:
            zalyshok.append((v, i1, i2))
    bez_zapysu = []
    for v, i1, i2 in zalyshok:
        if bez_poz[v] > 0: bez_poz[v] -= 1
        else: bez_zapysu.append((v, i1, i2))
    zaivi = [(z['typ'], z['poz']) for z in z_poz] + [(v, None) for v, k in bez_poz.items() for _ in range(k)]
    return bez_zapysu, zaivi


def rozbizhnosti(a, b):
    """Порівняння тексту абзацу оригіналу (a) з результатом «відхилити поточні правки» (b), без нормалізації.
    Повертає (лічильник дозволених видів змін, перелік інших розбіжностей)."""
    lich, inshi = collections.Counter(), []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == 'equal': continue
        if op == 'replace' and i2 - i1 == j2 - j1:
            for x, y in zip(a[i1:i2], b[j1:j2]):
                v = vyd_zminy(x, y)
                if v == 'inshe': inshi.append(f'{x!r}→{y!r} у «{a[max(0, i1 - 15):i2 + 15]}»')
                else: lich[v] += 1
        elif op == 'delete' and set(a[i1:i2]) == {' '} and ((i1 and a[i1 - 1] in ' ' + NB) or (i2 < len(a) and a[i2] in ' ' + NB)):
            lich['podviinyi_probil'] += 1
        else:
            inshi.append(f'{op}: «{a[i1:i2]}» → «{b[j1:j2]}» у «{a[max(0, i1 - 15):i2 + 15]}»')
    return lich, inshi


KOMENTAR = re.compile(r'<w:comment\b([^>]*)>(.*?)</w:comment>', re.S)


def _attr(s, n):
    m = re.search(rf'w:{n}="([^"]*)"', s)
    return m.group(1) if m else None


def komentari(z):
    """id → (автор, дата, ініціали, текст) з comments.xml."""
    try: x = z.read('word/comments.xml').decode()
    except KeyError: return {}
    return {_attr(m[1], 'id'): (_attr(m[1], 'author'), _attr(m[1], 'date'), _attr(m[1], 'initials'), tokeny(m[2])) for m in KOMENTAR.finditer(x)}


def yakori(xml):
    """(тег, id) → (номер абзацу, 12 знаків тексту після якоря)."""
    res = {}
    for pi, p in enumerate(PARA_RE.findall(xml)):
        for m in re.finditer(r'<w:(commentRangeStart|commentRangeEnd|commentReference)\s[^>]*?w:id="(\d+)"', p):
            res[(m[1], m[2])] = (pi, tokeny(p[m.end():])[:12].replace(NB, ' '))
    return res


def reviziyi(xml):
    """id → (тип, автор, дата, текст) усіх ревізій."""
    return {_attr(m[2], 'id'): (m[1], _attr(m[2], 'author'), _attr(m[2], 'date'), tokeny(m[3])) for m in REV_EL.finditer(xml)}


def cmd_check(out, *opcii):
    """3.3: код 0 — лише якщо «відхилити поточні правки» дає оригінал з точністю до змін із журналу build;
    попередні ревізії й коментарі (текст, автор, дата, якорі) збережено; ідентифікатори без повторів."""
    tochna, linebreak = '--tochna' in opcii, '--linebreak' in opcii
    zo, zn = zipfile.ZipFile('orig.docx'), zipfile.ZipFile(out)
    orig, new = zo.read('word/document.xml').decode(), zn.read('word/document.xml').decode()
    ids = potochni_ids(orig, new)
    reject = vidkhylyty(new, ids)          # лише поточний прохід
    accept = pryiniaty(new, ids)
    zh = {'zminy': [], 'tochni': []}
    if os.path.exists(ZHURNAL):
        with open(ZHURNAL, encoding='utf-8') as f: zh = json.load(f)
    dozv = collections.Counter((z['abz'], z['typ']) for z in zh['zminy'])
    tochni = set(zh.get('tochni', []))
    tochni_povni = set(zh.get('tochni_povni', []))
    if 'tochni_povni' not in zh and os.path.exists('edits.py'):   # журнал до 3.3.2 — захищені абзаци з edits.py
        tochni_povni = set(getattr(_cwd_import_edits(), 'TOCHNI', []))
    za_abz = collections.defaultdict(list)
    for z in zh['zminy']: za_abz[z['abz']].append(z)
    problemy = []
    po, pr, pa = [PARA_RE.findall(x) for x in (orig, reject, accept)]
    if not (len(po) == len(pr) == len(pa)):
        problemy.append(f'кількість абзаців (оригінал / відхилити / прийняти): {len(po)} {len(pr)} {len(pa)}')
    poza_zhurnalom = collections.Counter()
    for i in range(min(len(po), len(pr))):
        a_ = tekst_z_reviziiamy(po[i])
        zminy, inshi = rozbizhnosti_poz(a_, tekst_z_reviziiamy(pr[i]))
        for x in inshi: problemy.append(f'абзац {i}: {x}')
        if zminy and (tochna or i in tochni):
            for v, k in collections.Counter(v for v, _, _ in zminy).items():
                problemy.append(f'абзац {i} (точна копія): зміна без рецензування «{v}» ×{k}')
            continue
        bez_zapysu, zaivi = zistavyty_zhurnal(zminy, za_abz.get(i, []))
        for v, i1, i2 in bez_zapysu:
            if linebreak and v in ('nbsp', 'podviinyi_probil'):
                poza_zhurnalom[v] += 1; continue
            problemy.append(f'абзац {i}: «{v}» на позиції {i1} («{a_[max(0, i1 - 12):i2 + 12]}») поза журналом')
        for v, p in zaivi:
            problemy.append(f'абзац {i}: у журналі «{v}»' + (f' на позиції {p}' if p is not None else '') + ', у файлі такої зміни немає')
    for i in sorted(tochni_povni):   # 3.3.2: захищений абзац не змінюють і правки в режимі рецензування
        if i < min(len(po), len(pa)) and tokeny(po[i]) != tokeny(pa[i]):
            problemy.append(f'абзац {i} (TOCHNI): прийнятий текст відрізняється від оригіналу')
    # попередні ревізії: вміст, автор, дата
    ro, rn = reviziyi(orig), reviziyi(new)
    for rid, v in ro.items():
        if rn.get(rid) != v:
            problemy.append(f'попередня ревізія {rid}: було {v}, стало {rn.get(rid)}')
    rid_all = REV_ID.findall(new)
    dubli = sorted({i for i in rid_all if rid_all.count(i) > 1})
    if dubli: problemy.append(f'повторні ідентифікатори ревізій: {dubli}')
    # попередні коментарі: текст, автор, дата, ініціали, якорі
    ko, kn = komentari(zo), komentari(zn)
    for cid, v in ko.items():
        if kn.get(cid) != v:
            problemy.append(f'попередній коментар {cid}: було {v}, стало {kn.get(cid)}')
    yo, yr = yakori(orig), yakori(reject)
    for k, v in yo.items():
        if yr.get(k) != v:
            problemy.append(f'якір {k[0]} {k[1]}: було {v}, стало {yr.get(k)}')
    vtr = vtracheni_yakori(orig, new)
    if vtr: problemy.append('втрачено якорі й закладки: ' + ', '.join(vtr))
    for tag in ['<w:br/>', '<w:noBreakHyphen/>', '<w:tab/>', '<w:fldChar ', '<w:footnoteReference ']:
        c = (orig.count(tag), reject.count(tag))
        if c[0] != c[1]: problemy.append(f'{tag}: оригінал {c[0]}, відхилити {c[1]}')
    ch = [i for i in range(min(len(po), len(pa))) if tokeny(po[i]) != tokeny(pa[i])]
    print('абзаців (оригінал / відхилити / прийняти):', len(po), len(pr), len(pa))
    print('ревізій поточного проходу:', len(ids), '; попередніх ревізій в оригіналі:', len(ro), '; попередніх коментарів:', len(ko))
    print('змін без рецензування за журналом:', sum(dozv.values()), dict(collections.Counter(v for _, v in dozv.elements())) or '',
          '; захищених абзаців:', 'усі (--tochna)' if tochna else len(tochni))
    if linebreak: print('нерозривні пробіли й подвійні пробіли поза журналом (linebreak_nbsp.py):', dict(poza_zhurnalom) or 0)
    print('змінено абзаців:', len(ch), 'від', ch[:1], 'до', ch[-1:])
    print('розбіжностей:', len(problemy) or 'немає')
    for x in problemy[:60]: print('  ', x)
    return 1 if problemy else 0


YAKIR = re.compile(r'<w:(commentRangeStart|commentRangeEnd|commentReference|bookmarkStart|bookmarkEnd)\s[^>]*?w:id="(\d+)"')


def vtracheni_yakori(orig, new):
    """Якорі коментарів і закладки, що були в оригіналі, але зникли з результату (тег + id)."""
    return sorted(f'{t} {i}' for t, i in set(YAKIR.findall(orig)) - set(YAKIR.findall(new)))


def cmd_review(a, b):
    s = open('unpacked/word/document.xml', encoding='utf-8').read()
    acc = re.sub(r'<w:del\s[^>]*>.*?</w:del>', '', s, flags=re.S)
    TOK = re.compile(r'<w:t(?:\s[^>]*)?>([^<]*)</w:t>')
    raw, ps = PARA_RE.findall(s), PARA_RE.findall(acc)
    for i in range(int(a), min(int(b), len(raw))):
        if '<w:ins ' in raw[i] or '<w:del ' in raw[i]:
            print(f'[{i}]', html.unescape(''.join(TOK.findall(ps[i]))).replace(NB, '°'))


def cmd_all(out):
    if cmd_build(): sys.exit('є невдачі — виправте edits.py')
    cmd_comments(); cmd_pack(out)
    subprocess.run(['python3', VALIDATE_SCRIPT, out], check=True)
    sys.exit(cmd_check(out))


if __name__ == '__main__':
    c, args = sys.argv[1], sys.argv[2:]
    kod = {'scan': cmd_scan, 'zoom': cmd_zoom, 'index': cmd_index, 'build': cmd_build, 'comments': cmd_comments,
           'pack': cmd_pack, 'check': cmd_check, 'review': cmd_review, 'all': cmd_all}[c](*args)
    if c in ('check', 'build'):   # 3.3: код 1 — розбіжність (check) чи невдачі (build); раніше завжди 0
        sys.exit(1 if kod else 0)
