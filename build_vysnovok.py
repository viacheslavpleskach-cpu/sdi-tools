#!/usr/bin/env python3
"""Збирає DOCX висновку за результатами попередньої перевірки дисциплінарної скарги.

Версія 1.10 (01.12.2026): підзаголовок («## ») завжди вирівнюється ліворуч (правило інспектора від 24.10.2026),
навіть якщо в шаблоні чи висновку, взятому шаблоном, зразок підзаголовка вирівняно за шириною (раніше вирівнювання
копіювалося зі зразка, і в обох шаблонах sdi-tools стояло «за шириною»).
Версія 1.9 (26.11.2026): керуючі символи (\x01, \x1f тощо — трапляються після копіювання з PDF) вилучаються з
попередженням, а не дають пошкоджений DOCX; прогалина «[ПОТРЕБУЄ ДОЗАПОВНЕННЯ…]» із *курсивом* / **жирним** усередині
виділяється жовтим, як і без них (розмітка всередині прогалини не застосовується); рядок шапки на кшталт «@e-mail:» —
помилка невідомого ключа, а не пункт перед розділом I; текст перед першим заголовком «# » — попередження; шаблон без
двох таблиць шапки, без «І. ПРОЦЕДУРНІ ПИТАННЯ» чи без підпису — зрозуміле повідомлення замість traceback.
Версія 1.8 (26.11.2026): рядок «# » / «## » — завжди окремий заголовок: наступний рядок без порожнього рядка між ними
більше не дописується до заголовка (раніше він ставав частиною назви розділу великими літерами); рядок без «- » одразу
після пункту переліку — продовження цього пункту (раніше ставав окремим нумерованим пунктом і розривав перелік, а решта
пунктів знову нумерувалася з «1)»); новий абзац після переліку — через порожній рядок.
Версія 1.7 (26.11.2026): кожен рядок «> » — окремий абзац цитати (раніше рядки одного блоку зливалися в один абзац,
і пропуск «….» між фрагментами виходив окремим абзацом лише через порожні рядки); цитата може йти одразу після
вступного рядка, без порожнього рядка між ними; абзаци однієї цитати йдуть щільно, а після останнього — звичайний
інтервал до наступного пункту (раніше в основному шаблоні інтервалу після цитати не було, а в шаблоні «відкриття»
інтервали стояли між усіма абзацами цитати); якщо шаблоном узято готовий висновок із виносками, його виноски
вилучаються разом з текстом (раніше лишалися у файлі під тими самими номерами).
Версія 1.6 (26.11.2026): назви розділів («# ») завжди великими літерами, як у висновку з пропозицією відкрити
справу; цитата («> ») — на рівні тексту пункту (лівий відступ цитати дорівнює відступу пункту шаблону, типово
1 см; раніше завжди 0,7 см); у шаблонах відступ від номера пункту до тексту — 1 см.
Версія 1.5 (25.11.2026): перевірка шапки (невідомий «@ключ», `@акт` без рядка в шаблоні — помилка; без `@дата`
день і місяць порожні, рік поточний — з попередженням; md з BOM читається; дата — і «22.09.2026»); виноска може
містити квадратні дужки й «[ПОТРЕБУЄ ДОЗАПОВНЕННЯ…]»; знак виноски більше не дублюється поруч із виділеним
пропуском; відступ цитати й абзацу «=» замінює відступ шаблону (раніше в шаблоні «відкриття» додавався другий
w:ind); перелік «- » одразу після вступного рядка і цитата з «> » у кожному рядку; курсив / жирний лише
для «*слово*» / «**слово**» (зірочки всередині слів і формул не чіпаються); дата створення у властивостях — поточна.
Версія 1.4 (21.11.2026): заголовки розділів («# ») і підзаголовки («## ») не відриваються від наступного
абзацу внизу сторінки (w:keepNext).
Версія 1.3 (20.11.2026): вкладений перелік «1) …; 2) …» (рядки блоку, що починаються з «- ») — для розділу I,
коли інспектор того самого дня надіслав кілька запитів (правило від 20.11.2026, зразок «Смик витяг»):
нумерований пункт «[дата] дисциплінарний інспектор … надіслав такі запити:», під ним — підпункти
без наскрізного номера, нумерація «1)» починається заново в кожному переліку.
Версія 1.2 (18.11.2026): кожен фрагмент «[ПОТРЕБУЄ ДОЗАПОВНЕННЯ…]» (і в тексті, і в таблиці, і у виносках)
виділяється жовтим маркером (w:highlight yellow), щоб інспектор одразу бачив прогалини.
1.1 (14.11.2026): автор у властивостях документа — «В'ячеслав Плескач» (dc:creator і cp:lastModifiedBy),
незалежно від шаблону.

Використання:
    python3 build_vysnovok.py ШАБЛОН.docx ЗМІСТ.md РЕЗУЛЬТАТ.docx

ШАБЛОН — «Шаблон_висновку.docx» (за замовчуванням; для висновку з пропозицією відкрити справу —
«Шаблон_висновку_відкриття.docx») або будь-який висновок Плескача В.Ю. тієї самої верстки:
з нього беруться шапка, таблиці, стилі, нумерація, підпис. Шаблони в репозиторії — бланки із заповнювачами
(по одному зразку заголовка, пункту, підзаголовка й цитати), тексту висновків у них немає.

Формат ЗМІСТ.md
---------------
Шапка (рядки на початку файлу):
    @дата: 22 вересня 2026
    @скаржник: Іваненко Іван Іванович
    @скарга: І-1234/0/7-26 від 01.09.2026          (можна кілька рядків @скарга:)
    @суддя: Петренко Петро Петрович - Н-ський районний суд міста Києва   (кілька — кілька рядків)
    @пропозиція: Відмовити у відкритті ...          (кілька абзаців — кілька рядків)
    @акт: Указ Президента України від ... № ...      (лише якщо в шаблоні є рядок «Акт про призначення»)

Тіло (абзаци розділяються порожнім рядком):
    # І. Процедурні питання              -> заголовок розділу (жирний; у документі — великими літерами)
    ## Загальні принципи                 -> підзаголовок (жирний курсив, підкреслений)
    > «Текст цитати...                   -> цитата: курсив, без номера, на рівні тексту пункту; кожен рядок
    > ….                                    «> » — окремий абзац цитати (пропуск «….» між фрагментами — своїм рядком);
    > …продовження цитати».                 рядок без «>» одразу після рядка цитати — продовження того самого абзацу
    звичайний абзац                      -> нумерований пункт (наскрізна автонумерація Word)
    =текст                               -> абзац без номера (звичайний відступ)
    - перший запит;                      -> рядки, що починаються з «- », — вкладений перелік «1) …», «2) …»
    - другий запит.                         (нумерація заново в кожному переліку; може йти одразу після рядка абзацу;
                                            рядок без «- » одразу після пункту — продовження пункту; абзац після
                                            переліку — через порожній рядок)
Рядок «# …» чи «## …» — завжди окремий заголовок, навіть без порожнього рядка після нього.
Усередині абзацу:
    *курсив*, **жирний**, [^текст виноски] -> виноска внизу сторінки
"""
import datetime
import re
import sys
import zipfile
import html

AUTHOR = "В'ячеслав Плескач"
W_T = re.compile(r'<w:t(?:\s[^>]*)?>([^<]*)</w:t>')


def esc(s):
    return html.escape(s, quote=False)


def top_elements(body):
    return re.findall(r'(<w:p[ >].*?</w:p>|<w:tbl>.*?</w:tbl>|<w:sectPr.*?</w:sectPr>)', body, re.S)


def text_of(e):
    return ''.join(W_T.findall(e))


def ppr_of(p):
    m = re.search(r'<w:pPr>.*?</w:pPr>', p, re.S)
    return m.group(0) if m else ''


def first_rpr(p):
    m = re.search(r'<w:r(?:\s[^>]*)?>\s*(<w:rPr>.*?</w:rPr>)', p, re.S)
    return m.group(1) if m else '<w:rPr></w:rPr>'


def rpr_with(rpr, italic=None, bold=None):
    inner = rpr[len('<w:rPr>'):-len('</w:rPr>')]
    if italic is not None:
        inner = re.sub(r'<w:i/>|<w:iCs/>', '', inner)
    if bold is not None:
        inner = re.sub(r'<w:b/>|<w:bCs/>', '', inner)
    add = ''
    if bold:
        add += '<w:b/><w:bCs/>'
    if italic:
        add += '<w:i/><w:iCs/>'
    # rFonts має йти першим
    m = re.match(r'(<w:rFonts[^>]*/>)(.*)', inner, re.S)
    if m:
        inner = m.group(1) + add + m.group(2)
    else:
        inner = add + inner
    return '<w:rPr>' + inner + '</w:rPr>'


GAP = re.compile(r'\[ПОТРЕБУЄ ДОЗАПОВНЕННЯ[^\]]*\]')
RUN = re.compile(r'<w:r>(<w:rPr>(?:(?!</w:rPr>).)*</w:rPr>)?<w:t(?: xml:space="preserve")?>([^<]*)</w:t></w:r>', re.S)
MARK = re.compile(r'(?<![\w*])(\*\*|\*)(?=\S)([^*]+?)(?<=\S)\1(?![\w*])')
MONTHS = ['січня', 'лютого', 'березня', 'квітня', 'травня', 'червня', 'липня', 'серпня', 'вересня', 'жовтня',
          'листопада', 'грудня']
BAD_XML = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]')   # недопустимі в XML 1.0
POINT_LEFT = 567                     # відступ від номера пункту до тексту, якщо в шаблоні його не задано: 1 см
META_KEYS = ('скаржник', 'скарга', 'суддя', 'пропозиція', 'дата', 'акт')


def split_footnotes(text):
    """[(вид, текст)]: 'text' або 'fn'. Виноска «[^…]» може містити вкладені квадратні дужки."""
    out, pos = [], 0
    while True:
        k = text.find('[^', pos)
        if k < 0:
            break
        depth, j = 1, k + 2
        while j < len(text) and depth:
            depth += {'[': 1, ']': -1}.get(text[j], 0)
            j += 1
        if depth:
            raise ValueError('Виноску «[^…» не закрито: ' + text[k:k + 60])
        if k > pos:
            out.append(('text', text[pos:k]))
        out.append(('fn', text[k + 2:j - 1]))
        pos = j
    if pos < len(text):
        out.append(('text', text[pos:]))
    return out


def upper_title(text):
    """Назва розділу великими літерами; текст виносок не змінюється."""
    return ''.join(f'[^{part}]' if kind == 'fn' else part.upper() for kind, part in split_footnotes(text))


def set_ind(ppr, ind):
    """pPr без нумерації з відступом ind: наявний w:ind замінюється, а не дублюється; місце — після w:spacing."""
    ppr = re.sub(r'<w:numPr>.*?</w:numPr>', '', ppr, flags=re.S)
    if not ppr:
        return f'<w:pPr>{ind}</w:pPr>'
    if re.search(r'<w:ind [^>]*/>', ppr):
        return re.sub(r'<w:ind [^>]*/>', ind, ppr, count=1)
    m = re.search(r'<w:spacing [^>]*/>', ppr)
    if m:
        return ppr[:m.end()] + ind + ppr[m.end():]
    m = re.search(r'<w:(?:contextualSpacing|jc|rPr)[ >/]', ppr)
    k = m.start() if m else ppr.rindex('</w:pPr>')
    return ppr[:k] + ind + ppr[k:]


def set_ctx(ppr, off):
    """«Не додавати інтервал між абзацами одного стилю» (успадковується від стилю «Абзац списку»): off=True —
    вимкнути в цьому абзаці (w:contextualSpacing w:val="0"), off=False — лишити як у стилі. У висновках інспектора
    абзаци цитати йдуть щільно, а останній має звичайний інтервал до наступного пункту."""
    ppr = re.sub(r'<w:contextualSpacing(?: w:val="\w+")?/>', '', ppr)
    if not off:
        return ppr
    el = '<w:contextualSpacing w:val="0"/>'
    m = re.search(r'<w:ind [^>]*/>', ppr) or re.search(r'<w:spacing [^>]*/>', ppr)
    if m:
        return ppr[:m.end()] + el + ppr[m.end():]
    m = re.search(r'<w:(?:jc|rPr)[ >/]', ppr)
    k = m.start() if m else ppr.rindex('</w:pPr>')
    return ppr[:k] + el + ppr[k:]


def highlight_gaps(xml):
    """Розбиває прогони з «[ПОТРЕБУЄ ДОЗАПОВНЕННЯ…]» і виділяє ці фрагменти жовтим маркером."""
    def one(m):
        rpr, text = m.group(1) or '<w:rPr></w:rPr>', m.group(2)
        if 'ПОТРЕБУЄ ДОЗАПОВНЕННЯ' not in text:
            return m.group(0)
        hl = re.sub(r'<w:highlight [^>]*/>', '', rpr)
        # порядок у w:rPr за схемою: highlight — перед u, effect, bdr, shd, fitText, vertAlign, rtl, cs, em, lang …
        m2 = re.search(r'<w:(?:u|effect|bdr|shd|fitText|vertAlign|rtl|cs|em|lang|eastAsianLayout|specVanish|oMath)[ >/]', hl)
        cut = m2.start() if m2 else hl.rindex('</w:rPr>')
        hl = hl[:cut] + '<w:highlight w:val="yellow"/>' + hl[cut:]
        out, pos = [], 0
        for g in GAP.finditer(text):
            if g.start() > pos:
                out.append(f'<w:r>{rpr}<w:t xml:space="preserve">{text[pos:g.start()]}</w:t></w:r>')
            out.append(f'<w:r>{hl}<w:t xml:space="preserve">{g.group(0)}</w:t></w:r>')
            pos = g.end()
        if pos < len(text):
            out.append(f'<w:r>{rpr}<w:t xml:space="preserve">{text[pos:]}</w:t></w:r>')
        return ''.join(out)
    return RUN.sub(one, xml)


def set_author(core):
    a = esc(AUTHOR)
    for tag in ('dc:creator', 'cp:lastModifiedBy'):
        if re.search(rf'<{tag}[ >/]', core):
            core = re.sub(rf'<{tag}(?:\s[^>]*)?(?:/>|>.*?</{tag}>)', f'<{tag}>{a}</{tag}>', core, flags=re.S)
        else:
            core = core.replace('</cp:coreProperties>', f'<{tag}>{a}</{tag}></cp:coreProperties>')
    now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    core = re.sub(r'(<dcterms:(?:created|modified)[^>]*>)[^<]*', lambda m: m.group(1) + now, core)
    core = re.sub(r'<cp:revision>[^<]*</cp:revision>', '<cp:revision>1</cp:revision>', core)
    core = re.sub(r'<cp:lastPrinted>[^<]*</cp:lastPrinted>', '', core)
    return core


def align_left(p):
    """Підзаголовок — ліворуч (1.10): прибрати вирівнювання зразка і поставити w:jc left."""
    p = re.sub(r'<w:jc w:val="[^"]*"/>', '', p, count=1)
    if '<w:pPr>' in p:
        return re.sub(r'(<w:pPr>.*?)(<w:rPr>|</w:pPr>)', lambda m: m.group(1) + '<w:jc w:val="left"/>' + m.group(2), p, count=1, flags=re.S)
    return p.replace('<w:p>', '<w:p><w:pPr><w:jc w:val="left"/></w:pPr>', 1)


def keep_next(p):
    """Заголовок не лишається внизу сторінки окремо від тексту (w:keepNext)."""
    if '<w:keepNext/>' in p:
        return p
    if '<w:pPr>' in p:
        m = re.search(r'<w:pPr>(<w:pStyle [^>]*/>)?', p)
        return p[:m.end()] + '<w:keepNext/>' + p[m.end():]
    return p.replace('<w:p>', '<w:p><w:pPr><w:keepNext/></w:pPr>', 1)


class Doc:
    def __init__(self, tpl):
        self.z = zipfile.ZipFile(tpl)
        self.files = {n: self.z.read(n) for n in self.z.namelist()}
        d = self.files['word/document.xml'].decode('utf8')
        b0 = d.find('<w:body>') + len('<w:body>')
        b1 = d.rfind('</w:body>')
        self.head, self.tail = d[:b0], d[b1:]
        self.els = top_elements(d[b0:b1])
        if 'word/footnotes.xml' not in self.files:
            sys.exit('У шаблоні немає word/footnotes.xml: візьміть шаблон із sdi-tools або висновок, у якому є хоча б одна виноска.')
        self.fn_xml = self.files['word/footnotes.xml'].decode('utf8')
        self._find_protos()
        self._drop_old_footnotes()

    def _drop_old_footnotes(self):
        """Шаблоном може бути готовий висновок із виносками: його текст відкидається, тож і виноски до нього
        вилучаються (інакше вони лишалися б у файлі під тими самими номерами, що й нові). Виноски, на які
        посилаються шапка чи підпис, зберігаються; нові нумеруються після них."""
        kept_src = ''.join(self.els[:self.i_h1] + self.els[self.i_post:])
        keep = {int(x) for x in re.findall(r'<w:footnoteReference [^>]*w:id="(\d+)"', kept_src)}

        def one(m):
            n = int(m.group(1))
            return m.group(0) if n <= 0 or n in keep else ''
        self.fn_xml = re.sub(r'<w:footnote\b[^>]*\bw:id="(-?\d+)"[^>]*>.*?</w:footnote>', one, self.fn_xml, flags=re.S)
        self.fn_next = max(keep, default=0) + 1

    def _find_protos(self):
        els = self.els
        idx = {}
        tables = [i for i, e in enumerate(els) if e.startswith('<w:tbl>')]
        if len(tables) < 2:
            sys.exit('Шаблон іншої верстки: потрібні дві таблиці шапки (дата і «Скаржник / Скарга / Пропозиція»). '
                     'Візьміть Шаблон_висновку.docx або Шаблон_висновку_відкриття.docx із sdi-tools.')
        self.i_date, self.i_info = tables[0], tables[1]
        for i, e in enumerate(els):
            t = text_of(e).strip()
            if 'h1' not in idx and 'ПРОЦЕДУРНІ ПИТАННЯ' in t.upper():
                idx['h1'] = i
            if 'h2' not in idx and t.lower() in ('загальні принципи', 'зміст скарги',
                                                 'зміст дисциплінарної скарги',
                                                 'застосування загальних принципів у цій справі'):
                idx['h2'] = i
            if t.startswith('Дисциплінарний інспектор'):
                idx['sign'] = i
        for k, what in (('h1', 'заголовка «І. ПРОЦЕДУРНІ ПИТАННЯ»'), ('sign', 'підпису «Дисциплінарний інспектор…»')):
            if k not in idx:
                sys.exit(f'У шаблоні немає {what}: візьміть шаблон із sdi-tools.')
        self.i_h1 = idx['h1']
        self.p_head = els[idx['h1']]
        self.p_sub = els[idx['h2']] if 'h2' in idx else None
        self.i_sign = idx['sign']
        nums = [e for e in els if '<w:numPr>' in e and e.startswith('<w:p')]
        self.p_num = nums[0]
        quotes = [e for e in els if e.startswith('<w:p') and '<w:numPr>' not in e
                  and re.search(r'<w:ind w:left="\d+" w:firstLine="454"/>', e)]
        self.p_quote = quotes[0] if quotes else None
        m = re.search(r'<w:ind [^>]*w:left="(\d+)"', ppr_of(self.p_num).split('<w:rPr>')[0])
        self.quote_ind = f'<w:ind w:left="{m.group(1) if m else POINT_LEFT}" w:firstLine="454"/>'  # на рівні тексту пункту
        # шапка до першого заголовка; хвіст: порожній абзац перед підписом + підпис + sectPr
        self.i_post = idx['sign'] - 1

    # --- побудова абзаців ---
    def runs(self, text, base_rpr, italic=False):
        out = []

        def emit(s, b, i):
            if not s:
                return
            rp = rpr_with(base_rpr, italic=True, bold=b) if (i or italic) else (
                rpr_with(base_rpr, bold=True) if b else base_rpr)
            out.append(f'<w:r>{rp}<w:t xml:space="preserve">{esc(s)}</w:t></w:r>')
        for kind, part in split_footnotes(text):
            if kind == 'fn':
                out.append(self.footnote(part, base_rpr))
                continue
            for j, seg in enumerate(re.split(r'(\[ПОТРЕБУЄ ДОЗАПОВНЕННЯ[^\]]*\])', part)):
                if j % 2:                    # прогалина — один прогін без розмітки, щоб її виділив highlight_gaps (1.9)
                    emit(MARK.sub(lambda m: m.group(2), seg), False, False)
                    continue
                pos = 0
                for m in MARK.finditer(seg):
                    emit(seg[pos:m.start()], False, False)
                    emit(m.group(2), m.group(1) == '**', m.group(1) == '*')
                    pos = m.end()
                emit(seg[pos:], False, False)
        return ''.join(out)

    def footnote(self, text, base_rpr):
        n = self.fn_next
        self.fn_next += 1
        sup = rpr_with(base_rpr).replace('</w:rPr>', '<w:vertAlign w:val="superscript"/></w:rPr>')
        small = ('<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" '
                 'w:cs="Times New Roman"/><w:sz w:val="20"/><w:szCs w:val="20"/><w:lang w:val="uk-UA"/></w:rPr>')
        small_sup = small.replace('</w:rPr>', '<w:vertAlign w:val="superscript"/></w:rPr>')
        fn = (f'<w:footnote w:id="{n}"><w:p><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/>'
              f'</w:pPr><w:r>{small_sup}<w:footnoteRef/></w:r><w:r>{small}<w:t xml:space="preserve"> '
              f'{esc(text)}</w:t></w:r></w:p></w:footnote>')
        self.fn_xml = self.fn_xml.replace('</w:footnotes>', fn + '</w:footnotes>')
        return f'<w:r>{sup}<w:footnoteReference w:id="{n}"/></w:r>'

    def para(self, proto, text, italic=False):
        ppr = ppr_of(proto)
        rpr = first_rpr(proto)
        return f'<w:p>{ppr}{self.runs(text, rpr, italic)}</w:p>'

    def quote(self, text, last=True):
        ppr = set_ctx(set_ind(ppr_of(self.p_quote or self.p_num), self.quote_ind), off=last)
        rpr = rpr_with(first_rpr(self.p_num), italic=False, bold=False)
        lead = ''
        if text.startswith('«'):
            lead = f'<w:r>{rpr}<w:t>«</w:t></w:r>'
            text = text[1:]
        return f'<w:p>{ppr}{lead}{self.runs(text, rpr, italic=True)}</w:p>'

    def plain(self, text):
        ppr = set_ind(ppr_of(self.p_num), '<w:ind w:firstLine="709"/>')
        return f'<w:p>{ppr}{self.runs(text, first_rpr(self.p_num))}</w:p>'

    def sublist(self, items):
        """Вкладений перелік «1)» з окремою нумерацією для кожного блоку (запити одного дня)."""
        n = self.files['word/numbering.xml'].decode('utf8')
        if not hasattr(self, 'abs_sub'):
            ids = [int(x) for x in re.findall(r'w:abstractNumId="(\d+)"', n)]
            self.abs_sub = max(ids) + 1 if ids else 0
            rpr = re.sub(r'<w:b/>|<w:bCs/>|<w:i/>|<w:iCs/>', '', first_rpr(self.p_num))
            absn = (f'<w:abstractNum w:abstractNumId="{self.abs_sub}"><w:multiLevelType w:val="hybridMultilevel"/>'
                    f'<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1)"/>'
                    f'<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="709" w:firstLine="284"/></w:pPr>{rpr}</w:lvl>'
                    f'</w:abstractNum>')
            # abstractNum мають стояти перед першим w:num
            k = n.find('<w:num ')
            n = n[:k] + absn + n[k:] if k > 0 else n.replace('</w:numbering>', absn + '</w:numbering>')
        nums = [int(x) for x in re.findall(r'<w:num w:numId="(\d+)"', n)]
        nid = max(nums) + 1 if nums else 1
        n = n.replace('</w:numbering>', f'<w:num w:numId="{nid}"><w:abstractNumId w:val="{self.abs_sub}"/>'
                      f'<w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num></w:numbering>')
        self.files['word/numbering.xml'] = n.encode('utf8')
        ppr = ppr_of(self.p_num)
        ppr = re.sub(r'<w:numId w:val="\d+"/>', f'<w:numId w:val="{nid}"/>', ppr)
        ppr = re.sub(r'<w:ind [^>]*/>', '<w:ind w:left="709" w:firstLine="284"/>', ppr)
        ppr = re.sub(r'<w:spacing w:before="\d+"', '<w:spacing w:before="60"', ppr)
        rpr = first_rpr(self.p_num)
        return ''.join(f'<w:p>{ppr}{self.runs(t, rpr)}</w:p>' for t in items)

    # --- таблиці ---
    @staticmethod
    def fill_cell(tc, lines):
        ps = re.findall(r'<w:p[ >].*?</w:p>', tc, re.S)
        proto = ps[0]
        ppr = ppr_of(proto)
        rpr = first_rpr(proto)
        new = ''.join(f'<w:p>{ppr}<w:r>{rpr}<w:t xml:space="preserve">{esc(l)}</w:t></w:r></w:p>'
                      for l in lines) or f'<w:p>{ppr}</w:p>'
        start = tc.find(ps[0])
        end = tc.rfind(ps[-1]) + len(ps[-1])
        return tc[:start] + new + tc[end:]

    def fill_info(self, meta):
        t = self.els[self.i_info]
        rows = re.findall(r'<w:tr[ >].*?</w:tr>', t, re.S)
        labels = [text_of(r).strip() for r in rows]

        def row_after(label_start):
            for k, lab in enumerate(labels):
                if lab.startswith(label_start):
                    return k + 1
            raise ValueError('Не знайдено рядок ' + label_start)

        def set_row(k, cols):
            cells = re.findall(r'<w:tc>.*?</w:tc>', rows[k], re.S)
            r = rows[k]
            for c, lines in zip(cells, cols):
                if lines is None:
                    continue
                r = r.replace(c, self.fill_cell(c, lines), 1)
            return r

        new_rows = list(rows)
        k = row_after('Скаржник')
        new_rows[k] = set_row(k, [meta['скаржник'], None])
        k = row_after('Дисциплінарна скарга')
        new_rows[k] = set_row(k, [meta['скарга'], meta['суддя']])
        k = row_after('Пропозиція')
        new_rows[k] = set_row(k, [meta['пропозиція']])
        if any(l.startswith('Акт про призначення') for l in labels):
            k = row_after('Акт про призначення')
            cells_k = re.findall(r'<w:tc>.*?</w:tc>', rows[k], re.S)
            cols = [None] * (len(cells_k) - 1) + [meta.get('акт') or ['']]
            new_rows[k] = set_row(k, cols)
        elif meta.get('акт'):
            sys.exit('У шапці є «@акт», але в шаблоні немає рядка «Акт про призначення»: '
                     'для висновку з пропозицією відкрити справу потрібен Шаблон_висновку_відкриття.docx.')
        for a, b in zip(rows, new_rows):
            t = t.replace(a, b, 1)
        self.els[self.i_info] = t

    def fill_date(self, date):
        m = re.fullmatch(r'\s*(\d{1,2})\.(\d{1,2})\.(\d{4})\s*', date or '')
        if m and 1 <= int(m.group(2)) <= 12:
            day, month, year = str(int(m.group(1))), MONTHS[int(m.group(2)) - 1], m.group(3)
        elif date is None:                 # дати немає: день і місяць порожні, рік поточний (не лишати дату шаблону)
            day, month, year = '', '', str(datetime.date.today().year)
        else:
            parts = date.replace('«', ' ').replace('»', ' ').split()
            if len(parts) < 3 or not parts[0].isdigit() or parts[1].lower() not in MONTHS or not re.fullmatch(r'\d{4}', parts[2]):
                sys.exit(f'Не розпізнано «@дата: {date}». Потрібно «22 вересня 2026» або «22.09.2026».')
            day, month, year = str(int(parts[0])), parts[1].lower(), parts[2]
        if day:                            # «31.02.2026», «32 вересня 2026» — помилка, а не дата в таблиці
            try:
                datetime.date(int(year), MONTHS.index(month) + 1, int(day))
            except ValueError:
                sys.exit(f'Неможлива дата «@дата: {date}».')
        t = self.els[self.i_date]
        cells = re.findall(r'<w:tc>.*?</w:tc>', t, re.S)
        vals = {1: day, 3: month, 4: year}
        for k, v in vals.items():
            t = t.replace(cells[k], self.fill_cell(cells[k], [v]), 1)
        self.els[self.i_date] = t

    def build(self, md):
        meta = {'скаржник': [], 'скарга': [], 'суддя': [], 'пропозиція': [], 'дата': [], 'акт': []}
        body_lines, bad = [], []
        md = md.lstrip('\ufeff')
        nbad = len(BAD_XML.findall(md))
        md = BAD_XML.sub('', md)
        for line in md.splitlines():
            m = re.match(r'\s*@\s*([^\W\d_][\w-]*)\s*:\s*(.*)$', line)
            if m and m.group(1).lower() in meta:
                meta[m.group(1).lower()].append(m.group(2).strip())
            elif m:
                bad.append(line.strip()[:60])
            else:
                body_lines.append(line)
        if bad:
            sys.exit('Невідомі рядки шапки (допустимі: ' + ', '.join('@' + k for k in META_KEYS) + '):\n  ' + '\n  '.join(bad))
        self.warn = [f'у шапці немає «@{k}:» — клітинку таблиці залишено порожньою'
                     for k in ('скаржник', 'скарга', 'суддя', 'пропозиція') if not meta[k]]
        if nbad:
            self.warn.append(f'вилучено керуючих символів: {nbad} (недопустимі в DOCX; звірте текст поруч із ними)')
        if not meta['дата']:
            self.warn.append('у шапці немає «@дата:» — день і місяць залишено порожніми, рік поточний')
        self.fill_date(meta['дата'][0] if meta['дата'] else None)
        self.fill_info(meta)
        raw = [b.strip() for b in re.split(r'\n\s*\n', '\n'.join(body_lines)) if b.strip()]
        blocks = []                              # (рядки, вид): 'p' — абзац, 'li' — перелік, 'q' — абзац цитати
        for b in raw:
            items = []
            for x in (y.strip() for y in b.splitlines() if y.strip()):
                if x.startswith('>'):            # кожен рядок «> » — окремий абзац цитати
                    if x[1:].strip():
                        items.append(['q', [x[1:].strip()]])
                elif x.startswith('- '):         # рядки «- » поспіль — один вкладений перелік
                    if items and items[-1][0] == 'li':
                        items[-1][1].append(x)
                    else:
                        items.append(['li', [x]])
                elif x.startswith(('# ', '## ')):   # заголовок — завжди окремий рядок (1.8)
                    items.append(['h', [x]])
                elif items and items[-1][0] in ('p', 'q', 'li'):   # продовження абзацу, абзацу цитати чи пункту переліку
                    items[-1][1][-1] += ' ' + x
                else:
                    items.append(['p', [x]])
            blocks += [(lines, kind) for kind, lines in items]
        if blocks and not blocks[0][0][0].startswith('# '):
            self.warn.append('текст перед першим заголовком «# …» стоїть у документі перед розділом I: '
                             + blocks[0][0][0][:60])
        out = []
        for n, (lines, kind) in enumerate(blocks):
            if kind == 'li':
                out.append(self.sublist([x[2:].strip() for x in lines]))
                continue
            b = lines[0]
            if kind == 'q':                      # останній абзац цитати — зі звичайним інтервалом до наступного пункту
                last = n + 1 == len(blocks) or blocks[n + 1][1] != 'q'
                out.append(self.quote(b, last))
            elif b.startswith('## '):
                if self.p_sub:
                    out.append(keep_next(align_left(self.para(self.p_sub, b[3:]))))
                else:  # у шаблоні немає підзаголовка — жирний курсив без номера
                    ppr = re.sub(r'<w:numPr>.*?</w:numPr>', '', ppr_of(self.p_num), flags=re.S)
                    rp = rpr_with(first_rpr(self.p_num), italic=True, bold=True)
                    out.append(keep_next(align_left(f'<w:p>{ppr}<w:r>{rp}<w:t xml:space="preserve">{esc(b[3:])}</w:t></w:r></w:p>')))
            elif b.startswith('# '):
                out.append(keep_next(self.para(self.p_head, upper_title(b[2:]))))
            elif b.startswith('='):
                out.append(self.plain(b[1:].strip()))
            else:
                out.append(self.para(self.p_num, b))
        pre, post = self.els[:self.i_h1], self.els[self.i_post:]
        doc = self.head + ''.join(pre) + ''.join(out) + ''.join(post) + self.tail
        self.files['word/document.xml'] = doc.encode('utf8')
        self.files['word/footnotes.xml'] = self.fn_xml.encode('utf8')
        if 'docProps/core.xml' in self.files:
            self.files['docProps/core.xml'] = set_author(self.files['docProps/core.xml'].decode('utf8')).encode('utf8')

    def save(self, path):
        for n in ('word/document.xml', 'word/footnotes.xml'):
            if n in self.files:
                self.files[n] = highlight_gaps(self.files[n].decode('utf8')).encode('utf8')
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
            for n in self.z.namelist():
                z.writestr(n, self.files[n])


def main():
    if len(sys.argv) < 4:
        sys.exit('Використання: python3 build_vysnovok.py ШАБЛОН.docx ЗМІСТ.md РЕЗУЛЬТАТ.docx')
    tpl, md, out = sys.argv[1:4]
    d = Doc(tpl)
    try:
        d.build(open(md, encoding='utf-8-sig').read())
    except ValueError as e:
        sys.exit(str(e))
    d.save(out)
    import xml.dom.minidom
    with zipfile.ZipFile(out) as z:
        for n in ('word/document.xml', 'word/footnotes.xml', 'docProps/core.xml'):
            if n in z.namelist():
                xml.dom.minidom.parseString(z.read(n))
    for w in d.warn:
        print('УВАГА:', w)
    print('OK', out)


if __name__ == '__main__':
    main()
