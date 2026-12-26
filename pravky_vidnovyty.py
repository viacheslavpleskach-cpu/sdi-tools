# -*- coding: utf-8 -*-
"""Відновлення DOCX, якого не збереглося, за сканом роздруку (режим «відновити з друку»).
Автор: В'ячеслав Плескач. Версія 1.1 (26.12.2026; реєстр пропозицій, № 491): кожну розбіжність звіряє Indra OCR (ocr_spilne.py) —
«Indra читає, як у DOCX» (імовірно, шум Tesseract; такі — окремим розділом у кінці) чи «Indra підтверджує друк». Нічого не
приховується: межу між друком і олівцем і далі визначає впевненість Tesseract, рішення — за вирізкою. Версія 1.0 (18.12.2026). Доповнює pravky_tools.py (промт правок редактора, розд. 11.7).

Коли: на правки редактора надійшов скан роздруку, а DOCX, з якого друкували, загубився. Береться найближче джерело
(висновок → проєкт рішення скілом «proiekt-rishennia-dp», попередня версія проєкту тощо), скрипт порівнює його текст із
розпізнаним текстом скану і показує, де друк відрізняється. Розбіжності переносять у DOCX (data.json скіла чи правки),
приймають усі правки (`pryiniaty`) і запускають `porivniaty` ще раз — доки не лишиться лише шум розпізнавання й олівця.

Робоча тека — поточна: orig.docx (джерело), scan.pdf; спершу `pravky_tools.py scan` (теки pg/, half/).

  python3 -I pravky_vidnovyty.py porivniaty [--docx X.docx] [--usi] [--bez-vyrizok] [--bez-indra]
        OCR сторінок pg/ (tesseract ukr, кеш ocr/), вирівнювання з текстом DOCX («прийняти все») →
        vidnovlennia.md (розбіжності за абзацами DOCX зі сторінкою скану) і vidn/NN_K.png (вирізка рядків скану з
        розбіжністю — звіряти очима: олівець і OCR дають хибні збіги й розбіжності); vidnovlennia.json.
        --usi — показувати й дрібні розбіжності (1–2 знаки, лише розділові знаки — зазвичай олівець або OCR).
  python3 -I pravky_vidnovyty.py pryiniaty ВХІД.docx ВИХІД.docx
        прийняти всі правки в режимі рецензування (w:ins лишаються, w:del і зміни форматування зникають);
        коментарі не чіпає. Для відновленого «чистого» проєкту, на який лягають правки редактора.

Що вважається суттєвим (без --usi): вставка чи вилучення від 3 слів; заміна, у якій слова друку й DOCX подібні менш як
на 60 % (а не одна-дві літери, як в OCR-помилці). Лише розділові знаки, апострофи, лапки, тире — не показуються:
у скані поряд олівцеві коми редактора, і їх від друкованих не відрізнити автоматично.
Вирізки — за рамками слів tesseract (рядки ±1), тож поля з надписами редактора туди не потрапляють.
Межі: таблиці шапки, колонтитули й виноски не порівнюються; рукописні вставки редактора OCR часто розпізнає як друк —
кожну розбіжність підтверджувати за вирізкою або half/NNa|b.png.
"""
import difflib, glob, json, os, re, subprocess, sys, unicodedata, zipfile

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)  # під python3 -I тека скрипта не в sys.path
import ocr_spilne as oc  # noqa: E402
TESSDATA = os.path.join(TUT, 'tessdata')
MIN_CONF = 55   # слова OCR з нижчою впевненістю (олівець, плями) не порівнюються
SLOVO = re.compile(r"[\w’']+|[^\w\s]", re.U)


# ---------- текст DOCX («прийняти все») ----------
def _xml_body(path):
    with zipfile.ZipFile(path) as z:
        return z.read('word/document.xml').decode('utf8')


def docx_paras(path):
    """Абзаци тіла документа (як у paras.txt pravky_tools: усі w:p у порядку документа, з таблицями) — текст «прийняти все»."""
    x = _xml_body(path)
    x = re.sub(r'<w:del\b[^>]*/>', '', x)
    x = re.sub(r'<w:del\b[^>]*>.*?</w:del>', '', x, flags=re.S)
    out = []
    for p in re.findall(r'<w:p[ >].*?</w:p>|<w:p/>', x, flags=re.S):
        p = re.sub(r'<w:tab/>', '\t', p).replace('<w:noBreakHyphen/>', '<w:t>-</w:t>').replace('<w:softHyphen/>', '')
        out.append(''.join(re.findall(r'<w:t(?:\s[^>]*)?>([^<]*)</w:t>', p)).replace('&lt;', '<').replace('&gt;', '>')
                   .replace('&amp;', '&').replace('&quot;', '"'))
    return out


# ---------- нормалізація токенів ----------
def norm(t):
    t = unicodedata.normalize('NFC', t)
    t = t.replace('ʼ', '’').replace("'", '’').replace('`', '’')
    t = re.sub('[‐‑‒–—―-]', '–', t)
    t = re.sub('[«»“”„"]', '"', t)
    return t.replace('\xa0', ' ').lower()


def tokens(s):
    return [norm(t) for t in SLOVO.findall(s)]


def is_punct(ts):
    return all(not re.search(r'\w', t) for t in ts)


# ---------- OCR ----------
def pages():
    fs = sorted(glob.glob('pg/p-*.png'), key=lambda f: int(re.search(r'-(\d+)\.png$', f).group(1)))
    if not fs: sys.exit('немає pg/ — спершу pravky_tools.py scan')
    return fs


def ocr(f):
    """Слова сторінки з рамками: [(слово, лінія_id, x0, y0, x1, y1, впевненість)]; кеш ocr/<сторінка>.tsv."""
    os.makedirs('ocr', exist_ok=True)
    n = re.search(r'-(\d+)\.png$', f).group(1)
    tsv = f'ocr/{n}.tsv'
    if not os.path.exists(tsv):
        cmd = ['tesseract', f, f'ocr/{n}', '-l', 'ukr', '--psm', '6', '-c', 'tessedit_create_tsv=1']
        if os.path.isfile(os.path.join(TESSDATA, 'ukr.traineddata')): cmd[1:1] = ['--tessdata-dir', TESSDATA]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode or not os.path.exists(tsv): sys.exit(f'tesseract не спрацював для {f}: {r.stderr[-300:]}')
    rows = []
    for ln in open(tsv, encoding='utf8').read().splitlines()[1:]:
        c = ln.split('\t')
        if len(c) < 12 or not c[11].strip(): continue
        try: conf = float(c[10])
        except ValueError: continue
        x, y, w, h = map(int, c[6:10])
        rows.append((c[11], (int(c[2]), int(c[3]), int(c[4])), x, y, x + w, y + h, conf))
    # колонка друкованого тексту — за впевнено розпізнаними словами; поля з олівцем відкидаються
    dobri = sorted(r[2] for r in rows if r[6] >= 85 and len(r[0]) >= 3)
    if len(dobri) >= 20:
        lx = dobri[len(dobri) // 50]; rx = sorted(r[4] for r in rows if r[6] >= 85 and len(r[0]) >= 3)[-len(dobri) // 50 - 1]
    else:
        lx, rx = -1, 10 ** 9
    words = []
    for t0, line, x0, y0, x1, y1, conf in rows:
        if x1 < lx - 15 or x0 > rx + 15: continue
        for t in SLOVO.findall(t0):
            words.append((t, line, x0, y0, x1, y1, conf))
    return words


# ---------- порівняння ----------
def _slova(ts):
    return [t for t in ts if re.search(r'\w', t)]


CHYSTE = re.compile(r"^[а-щьюяіїєґ’a-z]{3,}$")


def suttieva(a, b, bconf, usi):
    """a — токени DOCX, b — токени скану (bconf — впевненість OCR кожного)."""
    if usi: return bool(_slova(a) or _slova(b))
    wa = [w for w in _slova(a) if len(w) >= 3]
    chysti = [t for t, c in zip(b, bconf) if c >= 80 and CHYSTE.match(t)]          # слова друку, а не олівця
    if not wa and not chysti: return False
    sa, sb = set(a), set(b)
    nove = [w for w in chysti if w not in sa]                                        # є в друку, немає в DOCX
    nemaie = [w for w in wa if w not in sb]                                          # є в DOCX, немає в друку
    smittia = sum(1 for t, c in zip(b, bconf) if c < 80 or not re.search(r'\w{2,}', t)) / max(1, len(b))
    if not b: return len(nemaie) >= 3                                                # вилучення
    if not a: return len(nove) >= 3                                                  # вставка
    if len(nove) >= 2: return True
    return len(nemaie) >= 3 and smittia < 0.5                                       # замість слів DOCX — інший чистий друк


def _ie_u_syromu(a, Sw, j1, syri):
    """Вилучення, якого насправді немає: слова DOCX є в рядках скану, але OCR розпізнав їх невпевнено (олівець поверх)."""
    f, w0 = Sw[max(0, j1 - 1)]
    f1, w1 = Sw[min(j1, len(Sw) - 1)]
    y0, y1 = w0[3] - 70, (w1[5] + 70 if f1 == f else 10 ** 9)
    syri_slova = [norm(w[0]) for w in syri[f] if y0 <= w[3] <= y1]
    if f1 != f: syri_slova += [norm(w[0]) for w in syri[f1] if w[3] <= w1[5] + 70]
    slova = [t for t in a if re.search(r'\w{3,}', t)]
    if not slova: return True
    znaideno = sum(1 for t in slova if any(difflib.SequenceMatcher(None, t, x).ratio() >= 0.7 for x in syri_slova))
    return znaideno / len(slova) >= 0.5


def dumka_indra(a, b, riadky, y0, y1):
    """'docx' | 'druk' | '' — чиє читання підтримує Indra в рядках скану між y0 і y1 (riadky — [(текст, рамка)]).
    a — слова DOCX, b — слова, які в цьому місці прочитав Tesseract; рахуються лише слова, що їх розрізняють."""
    bachyt = set()
    for t, r in riadky:
        if r[3] >= y0 and r[1] <= y1: bachyt.update(tokens(t))
    if not bachyt: return ''
    dov = lambda ts, inshi: [t for t in ts if re.search(r'\w{3,}', t) and t not in inshi]
    sa, sb = dov(a, set(b)), dov(b, set(a))
    ca = sum(t in bachyt for t in sa) / len(sa) if sa else None
    cb = sum(t in bachyt for t in sb) / len(sb) if sb else None
    if ca is not None and ca >= 0.8 and (cb is None or cb < 0.5): return 'docx'
    if cb is not None and cb >= 0.8 and (ca is None or ca < 0.5): return 'druk'
    if cb is None and ca == 0: return 'druk'                                         # слів DOCX немає і в Indra
    return ''


def vyrizka(f, ws, n, k):
    from PIL import Image
    im = Image.open(f); W, H = im.size
    y0 = max(0, min(w[3] for w in ws) - 45); y1 = min(H, max(w[5] for w in ws) + 45)
    os.makedirs('vidn', exist_ok=True)
    out = f'vidn/{n}_{k}.png'
    im.crop((0, y0, W, y1)).save(out)
    return out


def porivniaty(docx='orig.docx', usi=False, vyrizky=True, bez_indra=False):
    paras = docx_paras(docx)
    D, Dp = [], []                                          # токени DOCX і номер абзацу кожного
    for i, s in enumerate(paras):
        for t in tokens(s): D.append(t); Dp.append(i)
    S, Sw, Sc, syri = [], [], [], {}                                          # токени скану і (сторінка, слово)
    fs = pages()
    ie, prychyna = oc.pidhotuvaty(bez_indra)
    bez = oc.indra(fs, iadra=os.cpu_count() or 1) if ie else fs
    if bez: print(f'УВАГА: без звірки Indra — {prychyna or f"не прочитано сторінок: {len(bez)}"}')
    chytannia = {f: [(oc.vypravyty_abetku(r['t']), r['r']) for r in (oc.indra_zapysane(f) or {}).get('riadky', [])] for f in fs if f not in bez}
    for f in fs:
        ws = ocr(f)
        syri[f] = ws
        for w in ws:
            if w[6] < MIN_CONF: continue
            S.append(norm(w[0])); Sw.append((f, w)); Sc.append(w[6])
    sm = difflib.SequenceMatcher(None, D, S, autojunk=False)
    zn, k = [], {}
    pokryto = set()
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == 'equal':
            pokryto.update(Dp[i1:i2]); continue
        a, b = D[i1:i2], S[j1:j2]
        if not suttieva(a, b, Sc[j1:j2], usi): continue
        if not b and not usi and Sw and _ie_u_syromu(a, Sw, j1, syri): continue
        pi = Dp[i1] if i1 < len(D) else (Dp[-1] if Dp else 0)
        if not a and i1 > 0: pi = Dp[i1 - 1]
        f = Sw[j1][0] if j1 < len(Sw) else (Sw[j1 - 1][0] if Sw else '')
        n = re.search(r'-(\d+)\.png$', f).group(1) if f else '?'
        ws = [w for ff, w in Sw[max(0, j1 - 3):j2 + 3] if ff == f] or [w for ff, w in Sw[max(0, j1 - 3):j1 + 1] if ff == f]
        img = None
        if vyrizky and ws:
            k[n] = k.get(n, 0) + 1
            img = vyrizka(f, ws, n, k[n])
        ctx_d = ' '.join(D[max(0, i1 - 6):i1]); ctx_s = ' '.join(D[i2:i2 + 6])
        dumka = dumka_indra(a, b, chytannia.get(f, []), min(w[3] for w in ws) - 10, max(w[5] for w in ws) + 10) if ws else ''
        zn.append({'indra': dumka, 'abzac': pi, 'storinka': int(n) if n.isdigit() else None, 'vyd': op,
                   'docx': ' '.join(a), 'druk': ' '.join(b), 'pered': ctx_d, 'pislia': ctx_s, 'vyrizka': img})
    # абзаци DOCX, жоден токен яких не знайдено в скані (≥5 слів) — імовірно, у друці їх немає
    vidsutni = [i for i, s in enumerate(paras) if len([t for t in tokens(s) if re.search(r'\w', t)]) >= 5 and i not in pokryto]
    json.dump({'docx': docx, 'storinok': len(fs), 'rozbizhnosti': zn, 'nemaie_u_druku': vidsutni},
              open('vidnovlennia.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    L = [f'# Відновлення з друку: {docx} ↔ скан ({len(fs)} с.)', '',
         f'Розбіжностей: {len(zn)}' + (' (усі, з дрібними)' if usi else ' (суттєві; дрібні — `--usi`)') +
         '. Кожну підтвердити за вирізкою: OCR і олівець редактора дають хибні розбіжності.', '']
    if vidsutni:
        L += ['## Абзаци DOCX, яких, імовірно, немає в друку', ''] + [f'- [{i}] {paras[i][:120]}' for i in vidsutni] + ['']
    def riadok(z):
        return (f"- [{z['abzac']}] с. {z['storinka']} · {z['vyd']} · …{z['pered']} **DOCX:** «{z['docx']}» **ДРУК:** «{z['druk']}» {z['pislia']}…"
                + {'docx': ' · Indra: як у DOCX', 'druk': ' · Indra: підтверджує друк'}.get(z['indra'], '')
                + (f" · `{z['vyrizka']}`" if z['vyrizka'] else ''))
    shum = [z for z in zn if z['indra'] == 'docx']
    reshta = [z for z in zn if z['indra'] != 'docx']
    L += ['## Розбіжності (вставки й заміни — імовірно, друк відрізняється)', '']
    L += [riadok(z) for z in reshta if z['vyd'] != 'delete']
    L += ['', '## Вилучення (часто це слова, закреслені олівцем, яких OCR не прочитав, — звірити з вирізкою)', '']
    L += [riadok(z) for z in reshta if z['vyd'] == 'delete']
    if shum:
        L += ['', '## Імовірно, шум розпізнавання (Indra читає, як у DOCX) — переглянути побіжно', ''] + [riadok(z) for z in shum]
    open('vidnovlennia.md', 'w', encoding='utf8').write('\n'.join(L) + '\n')
    print(f'розбіжностей: {len(zn)} (з них імовірно шум — {len(shum)}); абзаців без збігу: {len(vidsutni)} → vidnovlennia.md, vidnovlennia.json'
          + (', vidn/' if vyrizky and zn else ''))
    return zn, vidsutni


# ---------- прийняти всі правки ----------
ZMINY = ('rPrChange', 'pPrChange', 'sectPrChange', 'tblPrChange', 'trPrChange', 'tcPrChange', 'tblGridChange', 'numberingChange')


def pryiniaty_xml(s):
    s = re.sub(r'<w:del\b[^>]*/>', '', s)
    s = re.sub(r'<w:del\b[^>]*>.*?</w:del>', '', s, flags=re.S)
    s = re.sub(r'<w:ins\b[^>]*/>', '', s)
    s = re.sub(r'<w:ins\b[^>]*>', '', s).replace('</w:ins>', '')
    s = re.sub(r'<w:(moveFrom|moveTo)RangeStart\b[^>]*/>|<w:(moveFrom|moveTo)RangeEnd\b[^>]*/>', '', s)
    s = re.sub(r'<w:moveFrom\b[^>]*>.*?</w:moveFrom>', '', s, flags=re.S)
    s = re.sub(r'<w:moveTo\b[^>]*>', '', s).replace('</w:moveTo>', '')
    for t in ZMINY:
        s = re.sub(r'<w:%s\b[^>]*/>' % t, '', s)
        s = re.sub(r'<w:%s\b[^>]*>.*?</w:%s>' % (t, t), '', s, flags=re.S)
    return s


def pryiniaty(src, dst):
    zin = zipfile.ZipFile(src)
    with zipfile.ZipFile(dst + '.tmp', 'w', zipfile.ZIP_DEFLATED) as zout:
        for it in zin.infolist():
            data = zin.read(it.filename)
            if it.filename.startswith('word/') and it.filename.endswith('.xml'):
                data = pryiniaty_xml(data.decode('utf8')).encode('utf8')
            zout.writestr(it, data)
    zin.close()
    os.replace(dst + '.tmp', dst)
    print(f'→ {dst}: усі правки прийнято')


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a or a[0] in ('-h', '--help'): print(__doc__); sys.exit(0)
    if a[0] == 'porivniaty':
        dx = a[a.index('--docx') + 1] if '--docx' in a else 'orig.docx'
        porivniaty(dx, usi='--usi' in a, vyrizky='--bez-vyrizok' not in a, bez_indra='--bez-indra' in a)
    elif a[0] == 'pryiniaty' and len(a) == 3:
        pryiniaty(a[1], a[2])
    else:
        sys.exit(__doc__)
