#!/usr/bin/env python3
"""Описи перебігу судових справ судді для проєкту рішення ДП (скіл «opysy-sudovykh-sprav-suddi»).

Автор: В'ячеслав Плескач. Версія 1.4 (26.12.2026; реєстр пропозицій, № 491): `ocr` читає скани двічі (ocr_spilne.py) — текст
ocr.txt дає Indra OCR, Tesseract — друге читання; рукопис, штампи й розбіжності в числах, датах, ініціалах — у sumnivni.md справи з
вирізками скану; сторінки — 200 dpi замість 150. Indra недоступна — читає Tesseract, справа має стан `uvaha`.
Версія 1.3 (24.12.2026; повний аудит 23.12.2026, № 7): `fixlint` приведено до чинного зводу (зміни
19–20.12.2026) — «об» лише перед 11-ю годиною, «, у якій» (не «, в якій»), «зокрема» і «вже / уже» автоматично не змінюються (залежать
від змісту); заміни — лише цілих слів (раніше «присвоїв справі» ставало «присвоїу справі»); абзаци `Q|` і весь текст у «…», зокрема з
вкладеними лапками, не змінюються, крім апострофа. Версія 1.1 (22.12.2026; аудит ЄДРСР, № 68): brief і rr знаходять частини рішень суддів-жінок і
колегій («ВСТАНОВИЛА», «УХВАЛИЛИ») — раніше резолютивна частина в них була порожня. Версія 1.0 (19.12.2026): дев'ять скриптів, що жили в тексті скіла
(ocr_fetch, facts, brief, rr, draft, build, znakhidky, mklint, fixlint), зібрано в один скрипт sdi-tools
з підкомандами й тестами (tests/test_opysy_sprav.py). Відмінності від вбудованих версій:
- `ocr` розпаковує ZIP і 7z через bezpechne_rozpakuvannia.py (раніше — лише ZIP з власною перевіркою шляхів);
- `lint` правильно прив'язує знахідки vrp_lint.py до файлу й рядка (vrp_lint рахує абзаци від 0, а вбудований
  mklint.py брав (N-1)//2 — знахідки могли потрапляти на попередній рядок); результат — у $W/work/lint/, не в /tmp;
- `fixlint` сам робить копію теки opys перед правками;
- `rr` — межу рішень у rish/r.txt можна задати (--mezha), якщо формат заголовка інший;
- `draft` — шлях до зведеної таблиці задається (--tablytsia).

Робоча тека W — як у скілі: src/ (проєкт, таблиця), work/, rish/r.txt, all/ (map.json, edrsr.tsv, etexts/, cases/),
opys/ (NN_<справа>.txt, рядки H|N|D|Q з {{fn:<doc_id>}}).

Команди (запуск з іншої теки: python3 -I /home/claude/sdi-tools/opysy_sprav.py <команда> …):
  ocr W [--potoky 2] [--bez-indra]        завантаження матеріалів з Диска за all/map.json і OCR; порціями: timeout 560 …, повторювати;
                                          місця для звірки із зображенням — all/cases/<справа>/sumnivni.md
  facts W <справа>                        ключові сторінки OCR: розподіл, ДДР, оголошення, заяви, висновок ООП, ВПО
  brief W <справа> [--dovzhyna 1500]      документи ЄДРСР у справі: встановлювальна й резолютивна частини
  rr W <справа> [шаблон …] [--mezha RE]   повний текст рішення з rish/r.txt: ВСТАНОВИВ, фрагменти, резолютивна частина
  draft W <справа> [--tablytsia F]        рядок зведеної таблиці й пункти проєкту рішення зі справою
  shablon <proekt.docx> [--kilkist 250]   індекси абзаців проєкту для build (num — нумерований, i/b — курсив/жирний)
  build <proekt.docx> <opys> <out.docx> --h I --n I --d I --q I --title "…"   DOCX описів зі зносками на ЄДРСР
  znakhidky <вхід.txt> <вихід.docx>       «<Прізвище> – перелік додаткових знахідок.docx» (рядки T|H|P|R)
  lint W                                  vrp_lint.py по opys/*.txt → W/work/lint/hits.txt (файл:рядок|збіг|фрагмент)
  fixlint W [--bez-kopii]                 безпечні механічні правки в opys/*.txt поза «…» (копія теки — у work/)

Версія 1.2 (22.12.2026; реєстр пропозицій, № 291): `ocr` не приймає сторінку входу Google за PDF
(раніше — «ok» і порожній ocr.txt), називає непрочитані файли й справи з малою кількістю тексту, за помилок — код 1;
перерваний запуск продовжується з наступної сторінки, тож його виконують порціями (`timeout 560 …`).
"""
import argparse
import concurrent.futures as cf
import copy
import csv
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

TEKA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TEKA)  # під python3 -I тека скрипта не в sys.path
import ocr_spilne as oc  # noqa: E402  (№ 491: Indra OCR і друге читання Tesseract)
import zaholovky_akta as za  # noqa: E402  (аудит ЄДРСР, № 68: спільні заголовки частин акта)
VERSIIA = "1.4"
AVTOR = "В'ячеслав Плескач"
MEZHA = r'Справа № \S+ · \d\d\.\d\d\.\d{4} ·'


def kliuch(sprava):
    return sprava.replace('/', '_')


# ---------------------------------------------------------------- ocr
PIDPYSY = {'.pdf': (b'%PDF-', 1024), '.zip': (b'PK', 2), '.7z': (b"7z\xbc\xaf'\x1c", 6)}
MALO_TEKSTU = 40  # знаків на сторінку в середньому: менше — імовірно, скан не розпізнано


def vada_failu(shliakh):
    """'' — вміст відповідає розширенню; інакше причина. Файл, не відкритий за посиланням, Диск віддає сторінкою входу
    (HTML, HTTP 200): без цієї перевірки вона ставала «PDF» без сторінок, а справа — «ok» з порожнім ocr.txt."""
    with open(shliakh, 'rb') as f:
        pochatok = f.read(4096)
    pidpys, mezha = PIDPYSY.get(os.path.splitext(shliakh)[1].lower(), (b'', 0))
    if pidpys in pochatok[:mezha] or not pidpys:
        return ''
    if b'<html' in pochatok.lower() or b'<!doctype' in pochatok.lower():
        return 'замість файлу — вебсторінка (не відкритий за посиланням або ліміт завантажень Диска)'
    return 'вміст не відповідає розширенню'


def storinky_pdf(pdf, img):
    """Сторінки PDF зображеннями; перерваний рендер починається спочатку, завершений — не повторюється."""
    if not os.path.exists(os.path.join(img, 'RENDER')):
        shutil.rmtree(img, ignore_errors=True)
        os.makedirs(img)
        r = subprocess.run(['pdftoppm', '-r', str(oc.DPI), '-gray', '-png', pdf, os.path.join(img, 'p')],
                           capture_output=True, text=True)
        if r.returncode == 0:
            open(os.path.join(img, 'RENDER'), 'w').close()
    return sorted(glob.glob(os.path.join(img, 'p-*.png')), key=lambda x: int(x.rsplit('-', 1)[1][:-4]))


def ocr_spravy(W, sprava, fails, indra=False, prychyna=''):
    """(стан, опис): 'ok' | 'skip' | 'uvaha' — OCR є, але перевірити; 'nemaie' — у map.json немає файлів; 'pomylka'."""
    from bezpechne_rozpakuvannia import rozpakuvaty, PomylkaArkhivu
    d = os.path.join(W, 'all', 'cases', kliuch(sprava))
    os.makedirs(d, exist_ok=True)
    gotovo, ocr_txt = os.path.join(d, 'DONE'), os.path.join(d, 'ocr.txt')
    if os.path.exists(gotovo) and os.path.exists(ocr_txt) and os.path.getsize(ocr_txt):
        with open(gotovo, encoding='utf-8') as f:
            poperedno = f.read()
        if not (indra and 'Indra' in poperedno):                     # минулого разу читав лише Tesseract — тепер дочитати
            return ('uvaha', poperedno[7:]) if poperedno.startswith('uvaha: ') else ('skip', '')
    if not fails:
        return 'nemaie', 'у map.json немає файлів справи'
    pdfs, vady, zauvahy, nazvy = [], [], [], {}
    for nazva, i, _rozmir in fails:
        baza = os.path.basename(nazva)
        if nazvy.setdefault(baza, i) != i:  # інший файл з тією самою назвою: раніше він мовчки губився
            baza = f'{i[:8]}_{baza}'
        out = os.path.join(d, baza)
        if os.path.exists(out) and vada_failu(out):
            os.remove(out)
        if not os.path.exists(out) or not os.path.getsize(out):
            r = subprocess.run(['curl', '-sS', '-L', '--fail', '--max-time', '900', '-o', out + '.part',
                                f'https://drive.usercontent.google.com/download?id={i}&export=download&confirm=t'],
                               capture_output=True, text=True)
            if r.returncode or not os.path.exists(out + '.part'):
                vady.append(f'{nazva}: не завантажено — {r.stderr.strip()[-200:]}')
                continue
            os.replace(out + '.part', out)
        vada = vada_failu(out)
        if vada:
            os.remove(out)
            vady.append(f'{nazva}: {vada}')
            continue
        if out.lower().endswith(('.zip', '.7z')):
            ex = os.path.join(d, 'arkhiv_' + os.path.splitext(os.path.basename(out))[0])
            if not os.path.isdir(ex):
                try:
                    rozpakuvaty(out, ex, maks_obsiah=5 * 2 ** 30, maks_failiv=20_000)
                except PomylkaArkhivu as e:
                    shutil.rmtree(ex, ignore_errors=True)
                    vady.append(f'архів {nazva}: {e}')
                    continue
            u_arkhivi = sorted(p for p in glob.glob(os.path.join(ex, '**', '*'), recursive=True) if p.lower().endswith('.pdf'))
            if not u_arkhivi:
                zauvahy.append(f'архів {nazva}: PDF немає — прочитати вміст окремо')
            pdfs += u_arkhivi
        elif out.lower().endswith('.pdf'):
            pdfs.append(out)
        else:
            zauvahy.append(f'{nazva}: не PDF і не архів — прочитати окремо')
    storinok, znakiv, chastyny, misca, bez_indra = 0, 0, [], [], 0
    for p in pdfs:
        img = os.path.join(d, 'img_' + hashlib.sha256(os.path.relpath(p, d).encode()).hexdigest()[:12])
        storinky = storinky_pdf(p, img)
        if not storinky or not os.path.exists(os.path.join(img, 'RENDER')):
            vady.append(f'{os.path.basename(p)}: сторінки не прочитано (пошкоджений або захищений PDF)')
        if indra:
            bez_indra += len(oc.indra(storinky))
        for pg in storinky:
            n = int(pg.rsplit('-', 1)[1][:-4])
            t, sumn = oc.zvesty(pg, oc.tesseract(pg))
            if t is None:
                vady.append(f'{os.path.basename(p)} стор. {n}: tesseract не спрацював')
                continue
            storinok += 1
            znakiv += len(t.strip())
            if sumn:
                v = oc.vyrizky(pg, sumn, os.path.join(d, 'vyrizky', os.path.basename(img)[4:] + f'_{n:03d}.png'))
                misca += [(os.path.basename(p), n, m, os.path.relpath(v, d) if v and m['r'] else '') for m in sumn]
            chastyny.append(f'\n===== {os.path.basename(p)} стор. {n} =====\n{t}')
    with open(ocr_txt, 'w', encoding='utf-8') as txt:
        txt.write(''.join(chastyny))
    bez = prychyna or (f'Indra не прочитала сторінок: {bez_indra}' if bez_indra else '')
    with open(os.path.join(d, 'sumnivni.md'), 'w', encoding='utf-8') as f:
        f.write(oc.zvit(sprava, misca, bez))
    if bez and storinok:
        zauvahy.append(bez + ' — реквізити звірити із зображенням')
    if vady:
        return 'pomylka', f'розпізнано сторінок: {storinok}; ' + '; '.join(vady + zauvahy)
    if not storinok:
        zauvahy.insert(0, 'жодної сторінки не розпізнано')
    elif znakiv < MALO_TEKSTU * storinok:
        zauvahy.insert(0, f'сторінок {storinok}, тексту мало (≈{znakiv // storinok} зн. на сторінку) — переглянути зображення')
    uvaha = '; '.join(zauvahy)
    with open(gotovo, 'w', encoding='utf-8') as f:
        f.write('uvaha: ' + uvaha if uvaha else 'ok')
    return ('uvaha', uvaha) if uvaha else ('ok', f'сторінок {storinok}; перевірити місць — {len(misca)} (sumnivni.md)')


def cmd_ocr(a):
    """Код 1 — є справи з помилками: їхній OCR неповний, висновків «немає в матеріалах» за ним не робити."""
    with open(os.path.join(a.W, 'all', 'map.json'), encoding='utf-8') as f:
        m = json.load(f)
    os.environ['OMP_THREAD_LIMIT'] = '1'
    indra, prychyna = oc.pidhotuvaty(a.bez_indra)
    if not indra:
        print(f'УВАГА: {prychyna} — читає лише Tesseract')
    spravy = [c for _, c in m['rows']]
    stany = {}
    with cf.ThreadPoolExecutor(a.potoky) as ex:
        for sprava, (stan, opys) in zip(spravy, ex.map(lambda c: ocr_spravy(a.W, c, m['files'].get(c, []), indra, prychyna), spravy)):
            stany.setdefault(stan, []).append(sprava)
            print(sprava, stan + (': ' + opys if opys else ''), flush=True)
    print('Разом: ' + ', '.join(f'{k} — {len(v)}' for k, v in stany.items()))
    if stany.get('pomylka'):
        print('OCR НЕПОВНИЙ: ' + ', '.join(stany['pomylka']) + '. Відкрити файли за посиланням або завантажити конектором '
              'Диска в all/cases/<справа>/ під тією самою назвою і повторити команду.')
        return 1
    return 0


# ---------------------------------------------------------------- facts
def storinky_ocr(t):
    """{номер сторінки: текст одним рядком}; сторінки з однаковим номером у різних PDF зливаються."""
    chast = re.split(r'===== .*? стор\. (\d+) =====', t)
    P = {}
    for i in range(1, len(chast), 2):
        n = int(chast[i])
        P[n] = P.get(n, '') + ' ' + re.sub(r'\s+', ' ', chast[i + 1])
    return P


def fakty(P):
    rez = []
    for n, s in P.items():
        if 'Дата та час початку розподілу' in s or 'розподілу судової справи між суддями' in s:
            tm = re.findall(r'\d\d\.\d\d\.20\d\d\s+\d{1,2}:\d\d', s)
            ex = re.search(r'виключені з розподілу:(.{0,400}?)Судді, які', s)
            rez.append((n, 'РОЗПОДІЛ', f"{tm[:2]} | викл: {ex.group(1)[:250] if ex else ''}"))
        if 'демографічн' in s and 'Відповідь' in s:
            rez.append((n, 'ДДР', s[:200]))
        if 'Оголоше' in s[:300]:
            rez.append((n, 'ОГОЛОШЕННЯ', str(re.findall(r'\d\d\.\d\d\.\d\d', s)[:4])))
        if re.search(r'ЗАЯВА|Заява', s[:400]):
            m = re.search(r'визна|не заперечу|відсутност', s)
            if m:
                rez.append((n, 'ЗАЯВА', '..' + s[max(0, m.start() - 250):m.start() + 250]))
        if re.search(r'В И С Н О В О К|ВИСНОВОК|Висновок', s[:600]):
            rez.append((n, 'ВИСНОВОК', s[:300]))
        if 'внутрішньо переміщ' in s:
            rez.append((n, 'ВПО', s[:160]))
    return rez


def cmd_facts(a):
    t = open(os.path.join(a.W, 'all', 'cases', kliuch(a.sprava), 'ocr.txt'), encoding='utf-8').read()
    P = storinky_ocr(t)
    print('сторінок', len(P))
    for n, vyd, tekst in fakty(P):
        print(f'[{n}] {vyd} {tekst}')


# ---------------------------------------------------------------- brief
def chastyny_rishennia(t, L):
    t = re.sub(r'\s+', ' ', t)
    v = za.pochatok_vstan(t)                      # № 68: «ВСТАНОВИЛА», «УХВАЛИЛИ» тощо — спільний zaholovky_akta.py
    vstan = t[v[0]:v[0] + L] if v else t[:L]
    r = za.pochatok_rez(t)
    rez = t[r[0]:r[0] + L] if r else ''
    return vstan, rez


def cmd_brief(a):
    for r in csv.DictReader(open(os.path.join(a.W, 'all', 'edrsr.tsv'), encoding='utf-8'), delimiter='\t'):
        if r['cause_num'].replace(' ', '') != a.sprava.replace(' ', ''):
            continue
        f = os.path.join(a.W, 'all', 'etexts', f"{r['doc_id']}.txt")
        t = open(f, encoding='utf-8').read() if os.path.exists(f) else ''
        print('=====', r['doc_id'], r['adjudication_date'], r['judgment_form'], r['court_name'][:40], r['judge'], len(t))
        v, rz = chastyny_rishennia(t, a.dovzhyna)
        print(' В:', v)
        print(' Р:', rz)


# ---------------------------------------------------------------- rr
def tekst_rishennia(r, sprava, mezha=MEZHA):
    i = r.find('Справа № ' + sprava + ' ·')
    if i < 0:
        return None
    m = re.compile(mezha).search(r, i + 10)
    return re.sub(r'\s+', ' ', r[i:m.start() if m else len(r)])


def cmd_rr(a):
    r = open(os.path.join(a.W, 'rish', 'r.txt'), encoding='utf-8').read()
    t = tekst_rishennia(r, a.sprava, a.mezha)
    if t is None:
        sys.exit('рішення немає в r.txt — брати текст з ЄДРСР (brief)')
    k0 = (za.pochatok_vstan(t) or (0, 0))[0]
    print('#H', t[k0:k0 + 900])
    for pat in a.shablony:
        for x in list(re.finditer(pat, t[k0:]))[:2]:
            s = k0 + x.start()
            print('#', pat, ':', t[max(k0, s - 200):s + 500])
    r_ = za.REZ.search(t, k0)
    k = r_.start() if r_ else -1
    e = t.find('може бути оскаржен', k)
    print('#R', t[k:(e if e > 0 else k + 2500)] if k >= 0 else '(резолютивну частину не знайдено)')
    print('#LEN', len(t))


# ---------------------------------------------------------------- draft
def punkty_zi_spravoiu(txt, sprava):
    rez = []
    for p in re.split(r'\n(?=\d{1,3}\.\s)', txt):
        m = re.match(r'(\d{1,3})\.\s', p)
        if m and re.search(re.escape(sprava) + r'(?!\d)', p):
            n = len(re.findall(r'\d{3}/\d+/\d{2}', p))
            rez.append((m.group(1), n, re.sub(r'\s+', ' ', p)[:(3000 if n <= 4 else 600)]))
    return rez


def cmd_draft(a):
    import openpyxl
    tabl = a.tablytsia or os.path.join(a.W, 'src', 'tablytsia.xlsx')
    ws = openpyxl.load_workbook(tabl, data_only=True).worksheets[0]
    for row in ws.iter_rows(values_only=True):
        if any(isinstance(v, str) and v.replace('№', '').strip() == a.sprava for v in row):
            print('ТАБЛИЦЯ:', ' | '.join(str(v) for v in row if v is not None))
    txt = open(os.path.join(a.W, 'work', 'proekt.txt'), encoding='utf-8').read()
    for nomer, n, tekst in punkty_zi_spravoiu(txt, a.sprava):
        print(f'\n--- п. {nomer} (номерів справ у пункті: {n}):\n{tekst}')


# ---------------------------------------------------------------- build
def rozbyty_znosky(text):
    """Текст із {{fn:<doc_id>}} → [('t', текст) | ('fn', doc_id)]; знак зноски стає перед . , ; :"""
    rez = []
    for s in re.split(r'(\{\{fn:\d+\}\})', text):
        m = re.match(r'\{\{fn:(\d+)\}\}', s)
        if m and rez and rez[-1][0] == 't' and rez[-1][1][-1:] in ('.', ',', ';', ':'):
            pm = rez[-1][1][-1]
            rez[-1] = ('t', rez[-1][1][:-1])
            rez += [('fn', m.group(1)), ('t', pm)]
        elif m:
            rez.append(('fn', m.group(1)))
        elif s:
            rez.append(('t', s))
    return [x for x in rez if x[0] == 'fn' or x[1]]


def cmd_shablon(a):
    import docx
    from docx.oxml.ns import qn
    d = docx.Document(a.proekt)
    for i, p in enumerate(d.paragraphs[:a.kilkist]):
        pp = p._p.pPr
        num = 'num' if (pp is not None and pp.find(qn('w:numPr')) is not None) else '   '
        it = 'i' if any(r.italic for r in p.runs) else ' '
        b = 'b' if any(r.bold for r in p.runs) else ' '
        print(f'{i:4} {num} {it}{b} {p.style.name[:18]:18} {p.text[:90]}')


def cmd_build(a):
    import docx
    from docx.oxml.ns import qn
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from lxml import etree
    d = docx.Document(a.proekt)
    ps = d.paragraphs
    tH, tN, tD, tQ = [copy.deepcopy(ps[i]._p) for i in (a.h, a.n, a.d, a.q)]
    ref_r = None
    for r in d.element.body.iter(qn('w:r')):
        if r.find(qn('w:footnoteReference')) is not None:
            ref_r = copy.deepcopy(r)
            break
    if ref_r is None:
        sys.exit('у проєкті немає жодної зноски — додайте одну вручну як шаблон')
    body = d.element.body
    for el in list(body):
        if el.tag != qn('w:sectPr'):
            body.remove(el)
    sect = body.find(qn('w:sectPr'))
    fpart = d.part.part_related_by(RT.FOOTNOTES)
    froot = etree.fromstring(fpart.blob) if not hasattr(fpart, '_element') else fpart._element
    fns = froot.findall(qn('w:footnote'))
    ftpl = next((copy.deepcopy(f) for f in fns if int(f.get(qn('w:id'))) > 0), None)
    if ftpl is None:
        sys.exit('у проєкті немає тексту зноски — додайте одну вручну як шаблон')
    for f in fns:
        if int(f.get(qn('w:id'))) > 0:
            froot.remove(f)
    fid = [0]

    def add_fn(docid):
        fid[0] += 1
        f = copy.deepcopy(ftpl)
        f.set(qn('w:id'), str(fid[0]))
        ts = f.findall('.//' + qn('w:t'))
        ts[0].text = ' https://reyestr.court.gov.ua/Review/' + docid
        for t in ts[1:]:
            t.getparent().getparent().remove(t.getparent())
        froot.append(f)
        r = copy.deepcopy(ref_r)
        r.find(qn('w:footnoteReference')).set(qn('w:id'), str(fid[0]))
        return r

    def base(t, underline_keep=True):
        p = copy.deepcopy(t)
        runs = p.findall(qn('w:r'))
        for r in runs[1:]:
            p.remove(r)
        for el in list(p):
            if el.tag not in (qn('w:pPr'), qn('w:r')):
                p.remove(el)
        r = runs[0]
        for el in list(r):
            if el.tag != qn('w:rPr'):
                r.remove(el)
        if not underline_keep:
            ppr = p.find(qn('w:pPr'))
            for rp in (r.find(qn('w:rPr')), ppr.find(qn('w:rPr')) if ppr is not None else None):
                if rp is not None and rp.find(qn('w:u')) is not None:
                    rp.remove(rp.find(qn('w:u')))
        return p, r

    def mk(t, text, underline=True):
        p, r0 = base(t, underline)
        p.remove(r0)
        for k, v in rozbyty_znosky(text):
            if k == 't':
                r = copy.deepcopy(r0)
                tt = r.makeelement(qn('w:t'), {})
                tt.text = v
                tt.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
                r.append(tt)
                p.append(r)
            else:
                p.append(add_fn(v))
        return p

    def ins(p):
        body.insert(list(body).index(sect), p)

    ins(mk(tH, a.title, True))
    files = sorted(glob.glob(os.path.join(a.opys, '*.txt')))
    for fpath in files:
        with open(fpath, encoding='utf-8') as fh:
            riadky_f = fh.read().split('\n')
        for nr, line in enumerate(riadky_f, 1):
            line = line.rstrip('\n')
            if not line:
                continue
            k, _, txt = line.partition('|')
            if k not in 'HNDQ' or len(k) != 1:
                sys.exit(f'{os.path.basename(fpath)}:{nr}: невідомий тип рядка «{k}» (дозволено H, N, D, Q)')
            ins(mk({'H': tH, 'N': tN, 'D': tD, 'Q': tQ}[k], txt, k != 'H'))
    if not hasattr(fpart, '_element'):
        fpart._blob = etree.tostring(froot, xml_declaration=True, encoding='UTF-8', standalone=True)
    d.core_properties.author = AVTOR
    d.core_properties.last_modified_by = AVTOR
    d.core_properties.title = 'Стислий аналіз справ'
    d.save(a.out)
    print('зносок', fid[0], 'файлів', len(files))


# ---------------------------------------------------------------- znakhidky
def cmd_znakhidky(a):
    from docx import Document
    from docx.shared import Pt, Twips, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.section import WD_ORIENT
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

    d = Document()
    st = d.styles['Normal']
    st.font.name = 'Times New Roman'
    st.font.size = Pt(12)
    st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
    st.paragraph_format.space_after = Twips(80)
    st.paragraph_format.line_spacing = 1.0
    h1 = d.styles['Heading 1']
    h1.font.name = 'Times New Roman'
    h1.font.size = Pt(14)
    h1.font.bold = True
    h1.font.color.rgb = RGBColor(0, 0, 0)
    for at in ('w:asciiTheme', 'w:hAnsiTheme', 'w:eastAsiaTheme', 'w:cstheme'):
        h1.element.rPr.rFonts.attrib.pop(qn(at), None)
    h1.element.rPr.rFonts.set(qn('w:ascii'), 'Times New Roman')
    h1.element.rPr.rFonts.set(qn('w:hAnsi'), 'Times New Roman')
    h1.paragraph_format.space_before = Twips(240)
    h1.paragraph_format.space_after = Twips(120)
    s = d.sections[0]
    s.orientation = WD_ORIENT.PORTRAIT
    s.page_width, s.page_height = Twips(11906), Twips(16838)
    s.left_margin, s.right_margin = Twips(1417), Twips(850)
    s.top_margin = s.bottom_margin = Twips(1134)
    fp = s.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = fp.add_run()
    for t, txt in (('begin', None), (None, 'PAGE'), ('end', None)):
        if t:
            e = OxmlElement('w:fldChar')
            e.set(qn('w:fldCharType'), t)
        else:
            e = OxmlElement('w:instrText')
            e.set(qn('xml:space'), 'preserve')
            e.text = txt
        r._r.append(e)

    W = (680, 1587, 7370)

    def cell_p(c, text, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER):
        p = c.paragraphs[0]
        p.alignment = align
        p.paragraph_format.space_after = Twips(0)
        run = p.add_run(text)
        run.font.size = Pt(11)
        run.bold = bold

    def new_table():
        t = d.add_table(rows=1, cols=3)
        t.style = 'Table Grid'
        t.autofit = False
        t.alignment = 1
        lay = OxmlElement('w:tblLayout')
        lay.set(qn('w:type'), 'fixed')
        t._tbl.tblPr.append(lay)
        for gc, w in zip(t._tbl.tblGrid.findall(qn('w:gridCol')), W):
            gc.set(qn('w:w'), str(w))
        for col, w in zip(t.columns, W):
            col.width = Twips(w)
        for i, (c, h) in enumerate(zip(t.rows[0].cells, ('№', 'Справа', 'Знахідки'))):
            c.width = Twips(W[i])
            cell_p(c, h, bold=True)
        t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
        return t

    n = 0
    tbl = None
    tn = 0
    title = None
    with open(a.vkhid, encoding='utf-8') as f:
        riadky_vkhodu = f.read().split('\n')
    for nr, line in enumerate(riadky_vkhodu, 1):
        line = line.rstrip('\n')
        if not line.strip() or line.startswith('#'):
            continue
        k, _, rest = line.partition('|')
        if k == 'T':
            title = rest
        elif k == 'H':
            d.add_paragraph(rest, style='Heading 1')
            n = 0
            tbl = None
        elif k == 'P':
            n += 1
            p = d.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.left_indent = Twips(425)
            p.paragraph_format.first_line_indent = Twips(-425)
            p.paragraph_format.tab_stops.add_tab_stop(Twips(425))
            p.add_run(f'{n}.\t{rest}')
        elif k == 'R':
            case, _, txt = rest.partition('|')
            if tbl is None:
                tbl = new_table()
                tn = 0
            tn += 1
            row = tbl.add_row()
            for i, c in enumerate(row.cells):
                c.width = Twips(W[i])
            cell_p(row.cells[0], str(tn))
            cell_p(row.cells[1], case)
            cell_p(row.cells[2], txt, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
        else:
            sys.exit(f'рядок {nr}: невідомий тип рядка: {line[:60]}')
    cp = d.core_properties
    cp.author = AVTOR
    cp.last_modified_by = AVTOR
    if title:
        cp.title = title
    d.save(a.vykhid)
    print('збережено', a.vykhid)


# ---------------------------------------------------------------- lint
def riadky_opysiv(teka_opys):
    """[(файл, № рядка, текст без {{fn}})] — по одному на кожен непорожній рядок описів."""
    rez = []
    for f in sorted(glob.glob(os.path.join(teka_opys, '*.txt'))):
        with open(f, encoding='utf-8') as fh:
            riadky_f = fh.read().split('\n')
        for i, l in enumerate(riadky_f, 1):
            l = l.rstrip('\n')
            if not l:
                continue
            _k, _, t = l.partition('|')
            rez.append((os.path.basename(f), i, re.sub(r'\{\{fn:\d+\}\}', '', t)))
    return rez


def abzats_z_loc(loc):
    """«абз. 5» → 5 (vrp_lint рахує абзаци від 0); None, якщо не абзац."""
    m = re.search(r'абз\.\s*(\d+)', loc or '')
    return int(m.group(1)) if m else None


def cmd_lint(a):
    out = os.path.join(a.W, 'work', 'lint')
    os.makedirs(out, exist_ok=True)
    R = riadky_opysiv(os.path.join(a.W, 'opys'))
    if not R:
        sys.exit('у opys/ немає описів')
    vse = os.path.join(out, 'all.txt')
    with open(vse, 'w', encoding='utf-8') as f:
        f.write('\n'.join(t for _, _, t in R) + '\n')
    subprocess.run([sys.executable, '-I', os.path.join(TEKA, 'vrp_lint.py'), vse,
                    '--out', os.path.join(out, 'lint.md'), '--json', os.path.join(out, 'lint.json')],
                   check=True, cwd=out)
    j = json.load(open(os.path.join(out, 'lint.json'), encoding='utf-8'))
    bez_mistsia = 0
    with open(os.path.join(out, 'hits.txt'), 'w', encoding='utf-8') as o:
        for h in j['hits']:
            o.write(f"## {h['id']} {h['rule'][:80]} — {len(h['items'])}\n")
            for it in h['items']:
                n = abzats_z_loc(it.get('loc'))
                if n is not None and 0 <= n < len(R):
                    o.write(f"{R[n][0]}:{R[n][1]}|{it['match']}|{it['frag']}\n")
                else:
                    bez_mistsia += 1
                    o.write(f"?:{it.get('loc')}|{it['match']}|{it['frag']}\n")
    print(open(os.path.join(out, 'lint.md'), encoding='utf-8').read().split('\n')[2])
    print('знахідки за правилами:', os.path.join(out, 'hits.txt'))
    for l in open(os.path.join(out, 'hits.txt'), encoding='utf-8'):
        if l.startswith('## '):
            print(l.rstrip())
    if bez_mistsia:
        print(f'увага: {bez_mistsia} знахідок без прив\'язки до рядка (позначено «?:»)')


# ---------------------------------------------------------------- fixlint
PRYHOLOSNI = 'бвгґджзйклмнпрстфхцчшщБВГҐДЖЗЙКЛМНПРСТФХЦЧШЩь'


def fix_z(seg):
    """з → із / зі (Робочий звід, 3.3)."""
    C = PRYHOLOSNI

    def rep(m):
        p, w = m.group(1), m.group(2)
        if w[0] in 'зсцчшщЗСЦЧШЩ':
            return p + (' зі ' if (w[0] in 'зсшщЗСШЩ' and len(w) > 1 and w[1] in C) else ' із ') + w
        if p in C and w[0] in C:
            return p + ' із ' + w
        if p in C and w[0].isdigit() and not re.match(r'1(\D|1\D|$)', w + ' '):
            return p + ' із ' + w
        return m.group(0)
    return re.sub(r'(\S) з (\S+)', rep, seg)


ZAMINY = [(re.compile(r'\b' + a + r'\b'), b) for a, b in (        # лише цілі слова: «присвоїв справі» не чіпати
    ('того самого дня', 'того ж дня'),
    ('спливу строку', 'закінчення строку'),
    ('до свого провадження', 'до провадження'),
    ('прийняв до уваги', 'взяв до уваги'),
    ('в справі', 'у справі'),
    ('В справі', 'У справі'),
    ('були виключені з розподілу', 'не брали участі в розподілі'),
    ('перебувала в провадженні', 'перебувала у провадженні'),
    ('визначив всупереч', 'визначив усупереч'),
    ('виклав всупереч', 'виклав усупереч'))]


def vypravyty(s):
    """Механічні заміни, які не залежать від змісту речення. «Зокрема» (кома — за функцією слова, звід 4.1) і «вже / уже» (за
    милозвучністю й контекстом, звід 3.1) тут не змінюються: їх показує lint, вирішує людина."""
    s = re.sub(r', в (як(?:ий|ій|ому|их|ого|им|у|і|е))\b', r', у \1', s)                    # звід 3.1 (з 19.12.2026)
    s = re.sub(r'\bоб (?!11[:.])(\d{1,2}[:.]\d\d)\b', r'о \1', s)                  # звід 3.4 (з 19.12.2026): «об» — лише перед 11
    s = re.sub(r'\bо (11[:.]\d\d)\b', r'об \1', s)
    s = s.replace(', –', ' –')
    for rx, na in ZAMINY:
        s = rx.sub(na, s)
    return fix_z(s)


def chastyny(t):
    """Текст → [(частина, чи це цитата)]; «…» з вкладеними «…» — одна цитата; незакрита лапка — цитата до кінця рядка."""
    out, poch, hlyb = [], 0, 0
    for i, c in enumerate(t):
        if c == '«':
            if not hlyb:
                out.append((t[poch:i], False)); poch = i
            hlyb += 1
        elif c == '»' and hlyb:
            hlyb -= 1
            if not hlyb:
                out.append((t[poch:i + 1], True)); poch = i + 1
    out.append((t[poch:], bool(hlyb)))
    return [x for x in out if x[0]]


def vypravyty_riadok(line):
    if '|' not in line:
        return line
    k, t = line.split('|', 1)
    if k.strip() != 'Q':                                   # Q| — абзац дослівної цитати
        t = ''.join(p if tsytata else vypravyty(p) for p, tsytata in chastyny(t))
    return k + '|' + t.replace('`', '’')


def cmd_fixlint(a):
    opys = os.path.join(a.W, 'opys')
    if not a.bez_kopii:
        kopiia = os.path.join(a.W, 'work', 'opys_kopiia_' + time.strftime('%Y%m%d_%H%M%S'))
        shutil.copytree(opys, kopiia)
        print('копія:', kopiia)
    n = 0
    for f in sorted(glob.glob(os.path.join(opys, '*.txt'))):
        o = open(f, encoding='utf-8').read()
        s = '\n'.join(vypravyty_riadok(l) for l in o.split('\n'))
        if s != o:
            open(f, 'w', encoding='utf-8').write(s)
            n += 1
    print('змінено файлів', n)


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--version', action='version', version=VERSIIA)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('ocr')
    p.add_argument('W')
    p.add_argument('--potoky', type=int, default=2)
    p.add_argument('--bez-indra', action='store_true')
    p.set_defaults(f=cmd_ocr)
    for nazva, f in (('facts', cmd_facts),):
        p = sp.add_parser(nazva)
        p.add_argument('W')
        p.add_argument('sprava')
        p.set_defaults(f=f)
    p = sp.add_parser('brief')
    p.add_argument('W')
    p.add_argument('sprava')
    p.add_argument('dovzhyna_poz', nargs='?', type=int, help=argparse.SUPPRESS)
    p.add_argument('--dovzhyna', type=int, default=1500)
    p.set_defaults(f=cmd_brief)
    p = sp.add_parser('rr')
    p.add_argument('W')
    p.add_argument('sprava')
    p.add_argument('shablony', nargs='*')
    p.add_argument('--mezha', default=MEZHA, help='регулярний вираз початку рішення в r.txt')
    p.set_defaults(f=cmd_rr)
    p = sp.add_parser('draft')
    p.add_argument('W')
    p.add_argument('sprava')
    p.add_argument('--tablytsia')
    p.set_defaults(f=cmd_draft)
    p = sp.add_parser('shablon')
    p.add_argument('proekt')
    p.add_argument('--kilkist', type=int, default=250)
    p.set_defaults(f=cmd_shablon)
    p = sp.add_parser('build')
    p.add_argument('proekt')
    p.add_argument('opys')
    p.add_argument('out')
    for k in 'hndq':
        p.add_argument('--' + k, type=int, required=True)
    p.add_argument('--title', required=True)
    p.set_defaults(f=cmd_build)
    p = sp.add_parser('znakhidky')
    p.add_argument('vkhid')
    p.add_argument('vykhid')
    p.set_defaults(f=cmd_znakhidky)
    p = sp.add_parser('lint')
    p.add_argument('W')
    p.set_defaults(f=cmd_lint)
    p = sp.add_parser('fixlint')
    p.add_argument('W')
    p.add_argument('--bez-kopii', action='store_true')
    p.set_defaults(f=cmd_fixlint)
    a = ap.parse_args(argv)
    if getattr(a, 'dovzhyna_poz', None):
        a.dovzhyna = a.dovzhyna_poz
    return a.f(a) or 0


if __name__ == '__main__':
    sys.exit(main())
