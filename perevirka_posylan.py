#!/usr/bin/env python3
"""perevirka_posylan.py — чи правильні реквізити судових рішень у готовому документі: номер справи, дата, склад суду. Версія 1.2.0 (26.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 409, 467, 473. Перевіряє кожне посилання на ЄДРСР (reyestr.court.gov.ua/Review/<номер>) за
метаданими реєстру й шапкою тексту і знаходить справи, які таблиця позицій велить не цитувати. Документа не змінює.

  python3 -I perevirka_posylan.py --dokument analiz.docx [інший.md таблиця.xlsx] [--tablytsia kalendar.xlsx] [--teka posylannia_dani] [--out posylannia]
  python3 -I perevirka_posylan.py --dokument analiz.docx --in vybirka.tsv --dir texts        # готова вибірка edrsr_vybirka.py doc і texts

  --dokument   DOCX (зокрема виноски й таблиці), XLSX, MD, TXT, HTML; документ чи таблицю Claude спершу експортувати
  --tablytsia  таблиця з аркушами «Не цитувати …» (стовпці «Справа №», «Дата», «Чим замінено»), напр. «Календар норм і практики ВС»
Результат: <out>.md (звіт), <out>.tsv (рядок на кожне посилання) і той самий звіт у консолі.

Звідки беруться реквізити документа. З тексту самого посилання («палата, 19.11.2026, № 160/36716/25»); у таблиці — зі стовпців
«Справа №», «Дата», «Склад суду» того самого рядка; якщо номера там немає — з абзацу чи рядка, де стоїть посилання (тоді
перевіряється лише, чи названо в ньому номер і дату цього рішення).

Склад суду — лише для рішень Верховного Суду, за шапкою тексту: Велика Палата, об'єднана палата, палата, колегія. «Колегія суддів
першої палати» (підрозділ касаційного суду) і «колегія суддів Першої судової палати» КЦС і ККС — це колегія. Якщо в шапці названо
колегію, але суддів більше п'яти, справу передано «на розгляд судової палати» і далі мотиви викладає «судова палата», — це палата
(так записано, напр., № 520/2941/24 від 27.02.2025); якщо цього в тексті немає — «колегія?», склад звірити вручну.

З 1.1.0 (№ 467): номери порівнюються без різниці між схожими літерами («990SCGC/20/24» — у реєстрі частина літер кирилична), впізнаються
номери «2а-19248/11/2670», «852/2а-1/19»; склад суду шукається й поруч із посиланням («палата, № …», «№ … (31.03.2021), палата»), а якщо
його названо біля цієї справи деінде в документі, повторні згадки не позначаються. Склад із сусідніх слів лише знімає позначку
«не названо»: розбіжність за ним не встановлюється, бо слово «палата» поруч може стосуватися іншої постанови.

З 1.2.0 (зовнішній аудит 26.12.2026, № 1): коли поруч названо кілька справ, дата звіряється лише та, що стоїть біля номера цієї справи
(«№ А від … та № Б від …», «від … у справі № А», перелік номерів і стільки ж дат у тому самому порядку); раніше «збіг» давала й дата
сусідньої справи. Не видно, котрої справи дата, — «увага». Номер у посиланні, а дата одразу після нього — звіряється й вона.

Що означає позначка:
  РОЗБІЖНІСТЬ     номер, дата чи склад суду в документі інші, ніж у реєстрі;
  НЕ ЦИТУВАТИ     рішення (справа й дата) є на аркуші «Не цитувати»; збіг лише за справою — «увага»: у справі може бути інше, чинне рішення;
  увага           номера чи дати рішення немає в абзаці, або рішення ухвалила палата чи Велика Палата, а документ цього не каже;
  не перевірено   рішення не знайдено, немає тексту або це давнє посилання (номер до 23,9 млн — не реєстраційний номер рішення).

Чого НЕ перевіряє: чи правильно передано зміст рішення, чи чинна позиція (аркуш «Не цитувати» неповний; відступи — zvirka_kalendaria.py
і база lpd), рішення, названі без посилання на ЄДРСР (крім тих, що є на аркушах «Не цитувати»).
"""
import argparse, csv, datetime as dt, html, os, re, subprocess, sys, zipfile

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)
import kliuch_spravy as ks  # noqa: E402

VERSIIA = '1.2.0'
DAVNI = 23_900_000        # до цього номера адреса Review/<n> на сайті веде на інше рішення, ніж doc_id набору
PACHKA = 200
ADRESA = re.compile(r'https?://(?:www\.)?reyestr\.court\.gov\.ua/Review/(\d+)', re.I)
SPRAVA = re.compile(r'(?<![\w/.-])(?:\d{1,4}/)?\d{1,2}-?[аa](?:[а-яіїєґ]{1,3})?[-/]\d{1,6}(?:/\d{1,6}){1,3}(?![\d/])'      # 2а-19248/11/2670, 852/2а-1/19
                    r'|(?<![\w/.])(?:[ПпНнHhP]/)?\d{1,4}(?:[SЅ][CС]G[CС])?(?:\.\d{3}\.\d{4}\.\d{6}|/\d{1,6}/\d{2,4})(?:-[а-яіїєґa-z]{1,2}\b)?(?![\d/])', re.I)
MISIATSI = {m: i for i, m in enumerate('січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня'.split(), 1)}
DATA = re.compile(r'(?<!\d)(\d{1,2})\s+(' + '|'.join(MISIATSI) + r')\s+(\d{4})|(?<!\d)(\d{2})\.(\d{2})\.(\d{4})', re.I)
DVIINYKY = str.maketrans('ABCEHIKMOPTXaceiopxy', 'АВСЕНІКМОРТХасеіорху')
IMIA = re.compile(r"[А-ЯІЇЄҐ][а-яіїєґ'’`ʼ-]+\s+[А-ЯІЇЄҐ]\.\s*[А-ЯІЇЄҐ]\.|[А-ЯІЇЄҐ]\.\s*[А-ЯІЇЄҐ]\.\s*[А-ЯІЇЄҐ][а-яіїєґ'’`ʼ-]+")
KINETS_SKLADU = re.compile(r'розглян|перевірив|переглян|дослідив|ознайомив|провівши|учасники\s+справи|касаційн(?:у|і)\s+скарг|за\s+участ|секретар|представник|\bВСТАНОВ')
PALATA_V_TEKSTI = re.compile(r'судова\s+палата\s+(?:також\s+|окремо\s+)?(?:зазнача|вважа|уважа|дійшла|зауважу|не\s+вбача|вбача|відступа|виходить|наголошу)', re.I)
RANH = {'колегія': 0, 'колегія?': 0, 'палата': 1, "об'єднана палата": 2, 'Велика Палата': 3}
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'


def daty(tekst):
    return [f'{m[3]}-{MISIATSI[m[2].lower()]:02d}-{int(m[1]):02d}' if m[1] else f'{m[6]}-{m[5]}-{m[4]}' for m in DATA.finditer(tekst or '')]


def spravy(tekst):
    return list(dict.fromkeys(m[0] for m in SPRAVA.finditer(tekst or '')))


def kliuch_porivniannia(s):
    """Ключ справи без різниці між схожими літерами кирилиці й латиниці."""
    return ks.kliuch(s).upper().translate(DVIINYKY)


DO_NOMERA = re.compile(r'^\s*(?:р\.|року)?[\s,()|–-]*(?:(?:у|в|по|за)\s+)?(?:\w+\s+)?(?:справ\w*)?\s*(?:№|N)?\s*$', re.I)   # «від <дата> у справі № <номер>»
PISLIA_NOMERA = re.compile(r'^[\s,(|–-]*(?:від|за)?\s*$', re.I)                                                              # «№ <номер> від <дата>»


def daty_spravy(tekst, k):
    """(дати справи з ключем k, чи видно, що це її дати) — коли в тексті кілька справ. Дата належить номеру, біля якого стоїть;
    перелік номерів і стільки ж дат за ним — за порядком; кілька номерів і інша кількість дат — ([усі дати], False)."""
    t = [('s', m.start(), m.end(), kliuch_porivniannia(m[0])) for m in SPRAVA.finditer(tekst)]
    zainiato = [(a, b) for _, a, b, _ in t]
    t += [('d', m.start(), m.end(), daty(m[0])[0]) for m in DATA.finditer(tekst) if not any(a < m.end() and m.start() < b for a, b in zainiato)]
    t.sort(key=lambda x: x[1])
    persha_sprava = bool(t) and t[0][0] == 's'
    svoi, neiasni, i = [], [], 0
    chyia, slabko = {}, {}                                   # індекс дати → індекс справи; slabko — дата стоїть перед номером через інші слова
    while i < len(t):                                        # ділянки «справи підряд, потім дати підряд»
        j = i
        while j < len(t) and t[j][0] == 's':
            j += 1
        m = j
        while m < len(t) and t[m][0] == 'd':
            m += 1
        spr, dd = list(range(i, j)), list(range(j, m))
        if dd and m < len(t):                                # остання дата ділянки може стосуватися наступного номера
            d = dd[-1]
            mizh = tekst[t[d][2]:t[m][1]]                    # сила зв'язку: 2 — «у справі №», «№ … від»; 1 — кома чи пропуск; 0 — інші слова
            do = (2 if 'справ' in mizh.lower() else 1) if DO_NOMERA.match(mizh) else 0
            mizh = tekst[t[spr[-1]][2]:t[d][1]] if len(dd) == 1 and spr else 'х'
            pislia = (2 if re.match(r'^\s*\(?\s*від\s*$', mizh, re.I) else 1) if PISLIA_NOMERA.match(mizh) else 0
            if do > pislia or do and do == pislia and not persha_sprava:
                chyia[d] = m
                dd.pop()
            elif not spr:
                slabko[d] = m
                dd.pop()
        riznykh = len({t[s][3] for s in spr})
        if len(spr) > 1 and riznykh > 1 and len(dd) > 1:
            if len(spr) == len(dd):
                chyia.update(zip(dd, spr))
            elif any(t[s][3] == k for s in spr):
                neiasni += [t[d][3] for d in dd]
        elif spr:
            chyia.update((d, spr[-1]) for d in dd)
            if len(dd) == 1 and len(spr) > 1 and any(t[s][3] == k for s in spr[:-1]):
                svoi.append(t[dd[0]][3])                     # «у справах № А, № Б від …»: одна дата на всіх
        i = m if m > i else i + 1
    svoi = [t[d][3] for d, s in sorted(chyia.items()) if t[s][3] == k] + svoi
    svoi = svoi or [t[d][3] for d, s in slabko.items() if t[s][3] == k and not neiasni]
    return (svoi, True) if svoi else (neiasni, False)


def data_poruch(x):
    """Дата одразу після посилання («[№ А](…) від …») або ''."""
    k, n = x['kontekst'], x['napys']
    i = k.find(n, max(0, x.get('poz', 0))) if n else -1
    i = k.find(n) if i < 0 and n else i
    if i < 0:
        return ''
    m = DATA.search(k, i + len(n))
    return daty(m[0])[0] if m and re.match(r'^[\s,()]*від\s+$|^\s*\(\s*$', k[i + len(n):m.start()], re.I) else ''


def ua(data):
    return '.'.join(reversed(data.split('-'))) if data else ''


# ---------- посилання документа: [{doc_id, napys, kontekst, de}] ----------

def z_docx(shliakh):
    import xml.etree.ElementTree as ET
    out, teksty = [], []
    with zipfile.ZipFile(shliakh) as z:
        for chast in ('document', 'footnotes', 'endnotes'):
            if f'word/{chast}.xml' not in z.namelist():
                continue
            rel = f'word/_rels/{chast}.xml.rels'
            adresy = {e.get('Id'): e.get('Target') for e in ET.fromstring(z.read(rel))} if rel in z.namelist() else {}
            kor = ET.fromstring(z.read(f'word/{chast}.xml'))
            riadok = {p: tr for tr in kor.iter(W + 'tr') for p in tr.iter(W + 'p')}      # вкладений рядок перезаписує зовнішній
            for p in kor.iter(W + 'p'):
                shmatky, pole = [], None                                                   # [текст, адреса]

                def obkhid(e, adr):
                    nonlocal pole
                    for d in e:
                        if d.tag == W + 'p':                                               # напис чи рамка: окремий абзац
                            continue
                        if d.tag == W + 'hyperlink':
                            obkhid(d, adresy.get(d.get(R + 'id'), ''))
                        elif d.tag == W + 'instrText':
                            pole = (pole or '') + (d.text or '')
                        elif d.tag == W + 'fldChar' and d.get(W + 'fldCharType') == 'end':
                            pole = None
                        elif d.tag == W + 't':
                            a = adr or (pole if pole and ADRESA.search(pole) else '')
                            if shmatky and shmatky[-1][1] == a:
                                shmatky[-1][0] += d.text or ''
                            else:
                                shmatky.append([d.text or '', a])
                        elif d.tag in (W + 'tab', W + 'br'):
                            if shmatky:
                                shmatky[-1][0] += ' '
                        elif d.tag != W + 'del':
                            obkhid(d, adr)
                obkhid(p, '')
                t = ''.join(s for s, _ in shmatky)
                teksty.append(t)
                poz = 0
                for s, a in shmatky:
                    for m in ADRESA.finditer(a or s):
                        out.append(dict(doc_id=m[1], napys=ADRESA.sub('', s).strip() if a else '', kontekst=t, poz=poz, riadok=riadok.get(p), de='виноска' if chast != 'document' else 'текст'))
                    poz += len(s)
            for x in out:                                                                 # у таблиці реквізити часто в сусідній клітинці
                tr = x.pop('riadok', None)
                if tr is not None:
                    x['riadok_tekst'] = ' | '.join(''.join(t.text or '' for t in p.iter(W + 't')) for p in tr.iter(W + 'p'))
                    if not spravy(x['kontekst']):
                        x.update(kontekst=x['riadok_tekst'], poz=-1)
    return out, '\n'.join(teksty)


def z_xlsx(shliakh):
    import openpyxl
    out, teksty = [], []
    for ws in openpyxl.load_workbook(shliakh, data_only=True).worksheets:
        if ws.title.lower().startswith('не цитувати'):
            continue
        shapka = {}
        for n, r in enumerate(ws.iter_rows(), 1):
            v = [ua(c.value.strftime('%Y-%m-%d')) if isinstance(c.value, dt.date) else str(c.value) if c.value is not None else '' for c in r]
            nyzhnia = [x.strip().lower() for x in v]
            if not shapka and ('справа №' in nyzhnia or '№ справи' in nyzhnia):
                shapka = {x: i for i, x in enumerate(nyzhnia) if x}
                continue
            teksty.append(' | '.join(v))
            for i, c in enumerate(r):
                a = (c.hyperlink.target or '') if c.hyperlink else ''
                stov = next((k for k, j in shapka.items() if j == i), '')
                for m in {m[1]: m for m in ADRESA.finditer(a + ' ' + v[i])}.values():
                    napys = ', '.join(v[shapka[k]] for k in ('склад суду', 'дата', 'справа №', '№ справи') if k in shapka and v[shapka[k]]) if stov.startswith('посилання') else ''
                    out.append(dict(doc_id=m[1], napys=napys, kontekst=' | '.join(v), de=f'{ws.title}, рядок {n}'))
    return out, '\n'.join(teksty)


def z_tekstu(shliakh):
    with open(shliakh, encoding='utf-8-sig', errors='replace') as f:
        t = f.read()
    if shliakh.lower().endswith(('.html', '.htm')):
        t = re.sub(r'<a\b[^>]*?href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', lambda m: f"[{re.sub('<[^>]+>', '', m[2])}]({m[1]})", t, flags=re.S | re.I)
        t = html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'</(?:p|li|tr|h\d|div)>|<br\s*/?>', '\n', t, flags=re.I)))
    out = []
    for n, r in enumerate(t.splitlines(), 1):
        chysto = re.sub(r'\[([^\[\]]*)\]\([^()\s]*\)', r'\1', r)
        for m in ADRESA.finditer(r):
            h = re.search(r'\[([^\[\]]*)\]\($', r[:m.start()])
            out.append(dict(doc_id=m[1], napys=h[1].replace('\\', '').strip() if h else '', kontekst=chysto.replace('\\', ''), de=f'рядок {n}'))
    return out, re.sub(r'\]\([^()\s]*\)', ']', t)


def posylannia(shliakh):
    r = os.path.splitext(shliakh)[1].lower()
    if r not in ('.docx', '.xlsx', '.md', '.txt', '.html', '.htm'):
        sys.exit(f'{shliakh}: формат не підтримується (DOCX, XLSX, MD, TXT, HTML)')
    return (z_docx if r == '.docx' else z_xlsx if r == '.xlsx' else z_tekstu)(shliakh)


# ---------- реєстр ----------

def sklad(tekst, kod_sudu):
    """(склад, скільки суддів названо в шапці); для судів, крім Верховного, — ('', 0)."""
    if not str(kod_sudu).startswith('99'):
        return '', 0
    if str(kod_sudu) == '9951':
        return 'Велика Палата', 0
    use_ = re.sub(r'\s+', ' ', tekst.replace('\xa0', ' ')).translate(DVIINYKY)
    h = use_[:3000]
    h = KINETS_SKLADU.split(h, maxsplit=1)[0]                # далі названо суддів попередніх інстанцій
    suddiv = len({re.sub(r'\s', '', x) for x in IMIA.findall(h)})
    if re.search(r'об.?єднан\w+\s+палат', h, re.I):
        return "об'єднана палата", suddiv
    if re.search(r'(?<!перш..\s)(?<!перша\s)(?<!друг..\s)(?<!друга\s)(?<!трет...\s)(?<!третя\s)судов\w+\s+палат|у\s+складі\s+палати', h, re.I):
        return 'палата', suddiv
    if suddiv > 5:                                           # у шапці «колегія суддів», а справу передано палаті й вирішено нею
        return ('палата' if PALATA_V_TEKSTI.search(use_) and re.search(r'на\s+розгляд\s+судової\s+палати', use_, re.I) else 'колегія?'), suddiv
    return 'колегія' if suddiv or re.search(r'колегі|суд\w*\s+у\s+складі|палати', h, re.I) else '', suddiv


NAZVY = ((r'(?i:велик\w+\s+палат)|\bВП\b', 'Велика Палата'), (r'(?i:об.?єднан\w+\s+палат)|\bОП\b', "об'єднана палата"), (r'(?i:\bпалат)', 'палата'), (r'(?i:\bколегі)', 'колегія'))


def nazvanyi_sklad(napys):
    return next((s for v, s in NAZVY if re.search(v, napys)), '')


SKLAD_PEREDLINK = re.compile(r'велик\w+\s+палат\w*|об.?єднан\w+\s+палат\w*|\bпалат\w*|\bколегі\w*', re.I)
SKLAD_PISLIA = re.compile(r"^[\s,(–-]*(?:(?:від\s+)?\(?\d{2}\.\d{2}\.\d{4}\)?)?[\s,(–-]*(велик\w+\s+палат|об.?єднан\w+\s+палат|(?:судов\w+\s+)?палат|колегі)", re.I)


def sklad_poruch(x):
    """Склад суду, названий поруч із посиланням: одразу після нього або перед ним, якщо між ними немає іншої справи й кінця частини речення."""
    k, n = x['kontekst'], x['napys']
    i = x.get('poz', -1)
    if i < 0 or not n or n[:12] not in k[i:i + len(n) + 12]:
        i = k.find(n) if n else -1
    if i < 0:
        return ''
    m = SKLAD_PISLIA.match(k[i + len(n):].lstrip() if k[i:i + len(n)] == n else k[k.find(n, i) + len(n):])
    if m:
        return nazvanyi_sklad(m[1])
    pered = k[max(0, i - 220):i]
    inshi = [s.end() for s in SPRAVA.finditer(pered)]
    pered = re.split(r';|\|', pered[inshi[-1]:] if inshi else pered)[-1]
    m = SKLAD_PEREDLINK.findall(pered)
    return nazvanyi_sklad(m[-1]) if m else ''


def ne_tsytuvaty(shliakh):
    """{ключ справи: [(дата або '', чим замінено, аркуш і рядок)]}; дати відповідають справам за порядком через «;»."""
    import openpyxl
    out, arkushiv = {}, 0
    for ws in openpyxl.load_workbook(shliakh, data_only=True).worksheets:
        if not ws.title.lower().startswith('не цитувати'):
            continue
        s = {}
        for n, r in enumerate(ws.iter_rows(values_only=True), 1):
            v = [ua(x.strftime('%Y-%m-%d')) if isinstance(x, dt.date) else str(x or '') for x in r]
            if not s:
                m = {x.strip().lower(): i for i, x in enumerate(v)}
                s = m if 'справа №' in m else {}
                arkushiv += bool(s)
                continue
            nom, dd = spravy(v[s['справа №']]), daty(v[s['дата']]) if 'дата' in s else []
            for i, x in enumerate(nom):
                out.setdefault(kliuch_porivniannia(x), []).append((dd[i] if len(dd) == len(nom) else '', v[s['чим замінено']] if 'чим замінено' in s else '', f'{ws.title}, рядок {n}'))
    if not arkushiv:
        sys.exit(f'{shliakh}: аркушів «Не цитувати …» зі стовпцем «Справа №» немає — ця частина перевірки неможлива.')
    return out


def zvirka(x, r, tekst, zaborony, nazvani=()):
    """Рядок результату: x — посилання документа, r — рядок реєстру або None; nazvani — doc_id, біля яких склад у документі названо."""
    o = dict(x, sprava='', data='', sklad='', stan='', prymitka='')
    if int(x['doc_id']) < DAVNI:
        return dict(o, stan='не перевірено', prymitka='давнє посилання: число в адресі — не реєстраційний номер рішення; звірити на сайті')
    if not r:
        return dict(o, stan='не перевірено', prymitka='рішення з таким номером у відкритих даних не знайдено')
    o.update(sprava=r['cause_num'], data=r['adjudication_date'][:10])
    o['sklad'], suddiv = sklad(tekst, r['court_code']) if tekst else ('Велика Палата', 0) if str(r['court_code']) == '9951' else ('', 0)
    pomylky, uvahy, k, bez_daty = [], [], kliuch_porivniannia(r['cause_num']), False
    vlasnyi = bool(spravy(x['napys']))                       # реквізити — в самому посиланні; інакше — в абзаці
    dzh = x['napys'] if vlasnyi else x['kontekst']
    nom, dd = spravy(dzh), daty(dzh)
    if k and not vlasnyi and k not in map(kliuch_porivniannia, nom) and k in map(kliuch_porivniannia, spravy(x.get('riadok_tekst', ''))):
        dzh = x['riadok_tekst']
        nom, dd = spravy(dzh), daty(dzh)  # номер — в іншій клітинці того самого рядка таблиці
    if not k:
        uvahy.append('у реєстрі немає номера справи: звірено лише дату')
    elif not nom:
        uvahy.append('номера справи поруч із посиланням немає')
    elif k not in map(kliuch_porivniannia, nom):
        pomylky.append(f"номер справи: у реєстрі № {r['cause_num']}, у документі № {', № '.join(nom[:3])}")
    if k and dd and len({kliuch_porivniannia(s) for s in nom}) > 1 and k in map(kliuch_porivniannia, nom):
        dd, vydno = daty_spravy(dzh, k)
        if dd and not vydno and o['data'] in dd:
            uvahy.append(f"дату {ua(o['data'])} поруч названо, але не видно, якої справи вона стосується")
    if vlasnyi and not dd and not daty(x['napys']) and data_poruch(x):
        d = data_poruch(x)
        dd = [d]
        if d != o['data']:                                   # дата поруч, а не в самому посиланні — для перегляду
            uvahy.append(f"дата: у реєстрі {ua(o['data'])}, у документі {ua(d)} (одразу після посилання)")
            dd = [d, o['data']]
    if not dd:
        bez_daty = True
    elif o['data'] not in dd:
        (pomylky if vlasnyi else uvahy).append(f"дата: у реєстрі {ua(o['data'])}, у документі {', '.join(map(ua, dd[:3]))}")
    naz = nazvanyi_sklad(x['napys']) if vlasnyi else ''
    if naz and o['sklad'] and RANH[naz] != RANH[o['sklad']]:
        t = f"склад суду: за шапкою — {o['sklad'].rstrip('?')}, у документі — {naz}"
        (uvahy if o['sklad'] == 'колегія?' and naz == 'палата' else pomylky).append(t + (f' (суддів у шапці — {suddiv}; звірити)' if o['sklad'] == 'колегія?' else ''))
    elif o['sklad'] == 'колегія?':
        uvahy.append(f'у шапці — колегія, але суддів {suddiv}: імовірно, палата; звірити')
    elif not naz and vlasnyi and RANH.get(o['sklad'], 0) > 0 and x['doc_id'] not in nazvani:
        uvahy.append(f"рішення ухвалила {o['sklad']}, у документі цього не названо")
    bez = str(r['court_code']).startswith('99') and not o['sklad']
    if bez:
        uvahy.append('склад суду не перевірено: ' + ('у шапці не розпізнано' if tekst else 'тексту немає'))
    zab = zaborony.get(k, [])
    tochni = [z for z in zab if z[0] in ('', o['data'])]
    if zab and not tochni:
        uvahy.append(f"інше рішення в цій справі — на аркуші «Не цитувати» ({zab[0][2]}, від {ua(zab[0][0])})")
    if tochni:
        pomylky.append(f"{tochni[0][2]}: не цитувати" + (f"; чинне — {tochni[0][1]}" if tochni[0][1] else ''))
    o['stan'] = 'НЕ ЦИТУВАТИ' if tochni else 'РОЗБІЖНІСТЬ' if pomylky else 'увага' if uvahy else 'збіг'
    if (bez or not tekst) and o['stan'] == 'увага':
        o['stan'] = 'не перевірено'
    o['prymitka'] = '; '.join(pomylky + uvahy + ['дату не названо'] * bez_daty)
    return o


def zapusk(argy):
    r = subprocess.run([sys.executable, '-I', os.path.join(TUT, 'edrsr_vybirka.py'), *argy], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"edrsr_vybirka.py {argy[0]}: код {r.returncode}. Перевірку не виконано — це не означає, що реквізити правильні.\n{(r.stderr or r.stdout)[-1500:]}")


def tsv(shliakh):
    csv.field_size_limit(10 ** 8)
    with open(shliakh, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def zavantazhyty(nomery, teka):
    os.makedirs(teka, exist_ok=True)
    usi, texts = [], os.path.join(teka, 'texts')
    for i in range(0, len(nomery), PACHKA):
        out = os.path.join(teka, f'doc_{i // PACHKA}.tsv')
        if os.path.exists(out):
            os.remove(out)                                   # інакше порожній результат узяв би файл попереднього запуску
        zapusk(['doc', '--id', ','.join(nomery[i:i + PACHKA]), '--out', out])
        rr = tsv(out) if os.path.exists(out) else []
        usi += rr
        if rr:
            zapusk(['texts', '--in', out, '--dir', texts])
    return usi, texts


def zvit(rr, bez_posylan, dokumenty, zaborony_e):
    bez_daty = sum(r['prymitka'].endswith('дату не названо') for r in rr)
    lich = {s: sum(r['stan'] == s for r in rr) for s in ('НЕ ЦИТУВАТИ', 'РОЗБІЖНІСТЬ', 'увага', 'не перевірено', 'збіг')}
    o = [f"# Перевірка посилань на ЄДРСР: {', '.join(map(os.path.basename, dokumenty))}", '',
         f"perevirka_posylan.py {VERSIIA}, {dt.date.today():%d.%m.%Y}. Посилань: {len(rr)}, різних рішень: {len({r['doc_id'] for r in rr})}. " + ', '.join(f'{k}: {v}' for k, v in lich.items()) + '.' + (f' Дату біля посилання не названо: {bez_daty} (не помилка; звірено номер).' if bez_daty else ''), '']
    for s in ('НЕ ЦИТУВАТИ', 'РОЗБІЖНІСТЬ', 'не перевірено', 'увага'):
        hr = {}
        for r in rr:
            if r['stan'] == s:
                hr.setdefault((r['fail'], r['doc_id'], r['prymitka']), []).append(r)
        if hr:
            o += [f'## {s}: {lich[s]}', '']
            o += [f"- № {x[0]['sprava'] or '?'} від {ua(x[0]['data']) or '?'}: {x[0]['prymitka']}. {f}, {'; '.join(dict.fromkeys(r['de'] for r in x))[:200]}. https://reyestr.court.gov.ua/Review/{i}\n  «{(x[0]['napys'] or x[0]['kontekst'])[:200]}»" for (f, i, _), x in hr.items()]
            o.append('')
    if bez_posylan:
        o += [f'## Справи з аркушів «Не цитувати», згадані без посилання: {len(bez_posylan)}', ''] + [f'- № {s} ({f}): {a}; чинне — {z or "не вказано"}' for f, s, a, z in bez_posylan] + ['']
    return '\n'.join(o + ['## Межі перевірки', '', '- Зміст позицій, їх чинність і рішення, названі без посилання на ЄДРСР, не перевірено.',
                          *([] if zaborony_e else ['- Аркушів «Не цитувати» не задано (--tablytsia): справи, від яких відступлено, не шукалися.'])]) + '\n'


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--dokument', required=True, nargs='+')
    a.add_argument('--tablytsia')
    a.add_argument('--teka', default='posylannia_dani')
    a.add_argument('--out', default='posylannia')
    a.add_argument('--in', dest='vkhid')
    a.add_argument('--dir', dest='teksty')
    a.add_argument('--version', action='version', version=VERSIIA)
    x = a.parse_args(argv)
    if bool(x.vkhid) != bool(x.teksty):
        a.error('--in і --dir задаються разом')
    zab = ne_tsytuvaty(x.tablytsia) if x.tablytsia else {}
    usi, bez, nazvani = [], [], {}
    for d in x.dokument:
        pp, tekst = posylannia(d)
        f = os.path.basename(d)
        usi += [dict(p, fail=f) for p in pp]
        nazvani[f] = {p['doc_id'] for p in pp if RANH.get(nazvanyi_sklad(p['napys']) or sklad_poruch(p), 0) > 0}
        z_posylanniam = {kliuch_porivniannia(s) for p in pp for s in spravy(p['napys'] or p['kontekst'])}
        bez += [(f, s, zab[kliuch_porivniannia(s)][0][2], zab[kliuch_porivniannia(s)][0][1]) for s in spravy(tekst) if kliuch_porivniannia(s) in zab and kliuch_porivniannia(s) not in z_posylanniam]
    if not usi:
        sys.exit('Посилань на reyestr.court.gov.ua/Review/… у документі не знайдено: перевіряти немає чого (це не означає, що реквізити правильні).')
    nomery = sorted({p['doc_id'] for p in usi if int(p['doc_id']) >= DAVNI})
    dok, texts = (tsv(x.vkhid), x.teksty) if x.vkhid else zavantazhyty(nomery, x.teka) if nomery else ([], '')
    reiestr, teksty = {r['doc_id']: r for r in dok}, {}
    for i in nomery:
        p = os.path.join(texts, f'{i}.txt')
        if os.path.exists(p):
            with open(p, encoding='utf-8', errors='replace') as f:
                teksty[i] = f.read()
    rr = [zvirka(p, reiestr.get(p['doc_id']), teksty.get(p['doc_id'], ''), zab, nazvani[p['fail']]) for p in usi]
    z = zvit(rr, bez, x.dokument, bool(x.tablytsia))
    with open(x.out + '.md', 'w', encoding='utf-8') as f:
        f.write(z)
    with open(x.out + '.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['stan', 'fail', 'de', 'doc_id', 'sprava', 'data', 'sklad', 'prymitka', 'napys', 'kontekst'], delimiter='\t', extrasaction='ignore')
        w.writeheader()
        w.writerows({k: re.sub(r'\s+', ' ', v)[:1000] if isinstance(v, str) else v for k, v in r.items()} for r in rr)
    print(z)


if __name__ == '__main__':
    main()
