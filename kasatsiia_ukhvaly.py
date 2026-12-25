#!/usr/bin/env python3
"""kasatsiia_ukhvaly.py — як Верховний Суд переглянув ухвали й додаткові рішення окружного адмінсуду. Версія 1.0 (25.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 417. Позиції про ухвали (забезпечення позову, судовий контроль, витрати, повернення позову)
рідко потрапляють до баз правових позицій, а постанову ВС саме у справах свого суду видно лише з резолютивної частини.
Скрипт відбирає такі постанови КАС ВС і показує тему ухвали, хто помилився (суд першої інстанції чи апеляція) і резолютивну частину.

  python3 -I kasatsiia_ukhvaly.py --vid 2026-12-01 [--do 2026-12-31] [--teka kasatsiia_dani] [--out kasatsiia]
  python3 -I kasatsiia_ukhvaly.py --in kas.tsv --dir teksty [--out kasatsiia]          # готова вибірка edrsr_vybirka.py meta і texts
  python3 -I kasatsiia_ukhvaly.py --in kas.tsv --dir teksty --tema забезпечення,контроль,витрати

  --vid, --do   дата ОПРИЛЮДНЕННЯ постанови в ЄДРСР (не ухвалення): надіслані із запізненням не губляться
  --prefiksy    префікси номерів справ суду, типово 320,640 (КОАС і справи, що перейшли від ліквідованого ОАСК)
  --sud         регулярний вираз назви суду першої інстанції в родовому відмінку, типово «Київськ\\w+ окружн»
  --apel        те саме для апеляційного суду, типово «Шост\\w+ апеляц»
  --tema        лише ці теми, через кому (назви — у стовпці «tema»); типово всі
Результат: <out>.md, <out>.tsv, <out>.pidsumok.json і звіт у консолі.

Хто помилився (стовпець «pidsumok»):
  «без змін»                    ухвала суду першої інстанції й постанова апеляції встояли
  «помилилися обидва»           скасовано (зокрема частково) обидва акти
  «помилилася апеляція»         постанову апеляції скасовано, ухвалу суду першої інстанції залишено в силі
  «помилився суд»               апеляція скасувала чи змінила ухвалу, ВС із цим погодився
  «новий апеляційний розгляд»   скасовано лише постанову апеляції, долю ухвали ще не вирішено
  «змінено»                     змінено мотиви чи частину акта
  «перевірити»                  результат за резолютивною частиною не визначено
Стовпець «razom»: «так» — тією самою постановою переглянуто й рішення по суті (доля додаткового рішення може залежати від нього).
Тему визначено за реченням постанови, у якому викладено саму ухвалу (за її датою), далі — за вступною частиною, далі — за частотою слів;
спосіб — у стовпці «tema_za»: «частота» — ненадійно, звірити з текстом.

Чого НЕ показує:
- перегляд рішень по суті (лише їх кількість) і ухвал самого апеляційного суду;
- ухвали ВС про закриття касаційного провадження та про відмову у його відкритті (форма 5);
- постанов без загального доступу й текстів, які не завантажилися: їх кількість — у звіті.
Перш ніж посилатися на постанову, відкрити її повний текст: тема й підсумок визначені автоматично.
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import subprocess
import sys
from collections import Counter

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)
import zaholovky_akta as za  # noqa: E402

VERSIIA = '1.0'
KAS = '9921'
ZAPAS_DNIV = 120          # постанову оприлюднюють пізніше, ніж ухвалюють: на стільки днів раніше беремо дату ухвалення
MISIATSI = {m: i for i, m in enumerate('січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня'.split(), 1)}
DATA = re.compile(r'\b(\d{1,2})\s+(' + '|'.join(MISIATSI) + r')\s+(\d{4})|\b(\d{2})\.(\d{2})\.(\d{4})', re.I)
AKT = r'(?:ухвал(?:а|и|у|і|ою)\b|додаткове\s+(?:судове\s+)?рішення|додаткового\s+(?:судового\s+)?рішення|додатковим\s+(?:судовим\s+)?рішенням)'
# теми: порядок важливий — перший збіг у реченні про ухвалу; вужчі — раніше
TEMY = [
    ('забезпечення', r'забезпеченн\w*\s+(?:адміністративного\s+)?позову|забезпеченн\w*\s+доказ|заход\w*\s+(?:щодо\s+)?забезпеченн'),
    ('контроль', r'судов\w+\s+контрол|звіт\w*\s+(?:про|щодо)\s+виконанн|стат\w+\s+38[23]\b|накладенн\w+\s+штрафу|протиправн\w+\s+(?:рішен\w+,?\s*)?(?:ді[йї]\w*|бездіяльн\w+)[^.]{0,60}на\s+виконанн\w+\s+(?:рішенн|постанов)'),
    ('виконання', r'(?:зміну|зміни|встановлення)\s+(?:чи\s+встановлення\s+)?способ\w*|замін\w+\s+(?:сторон|стягувач|боржник)|правонаступн|виконавч\w+\s+(?:лист|документ)|розстрочен|відстрочен\w+\s+виконанн|поворот\w*\s+виконанн'),
    ('описка', r'\bописк|роз.яснен\w+\s+(?:судового\s+)?(?:рішенн|ухвал|постанов)'),
    ('перегляд', r'нововиявлен|виключн\w+\s+обставин'),
    ('витрати', r'(?:витрат\w*\s+на\s+(?:професійну\s+)?правничу|судов\w+\s+витрат|судов\w+\s+зб[оі]р\w*\s+(?:стягн|повер)|поверненн\w+\s+судового\s+збору)'),
    ('зупинення', r'зупин\w+\s+провадженн|провадженн\w*\s+(?:у|в)\s+(?:\w+\s+){0,6}?(?:справ\w*\s+)?(?:№\s*\S+\s+)?зупинен|поновлен\w+\s+провадженн'),
    ('передача', r'переда\w+\s+(?:\w+\s+){0,8}?(?:за\s+(?:\w+\s+)?підсудн|на\s+розгляд\s+(?:до\s+)?\w+\s+(?:окружн|міськ|районн))'),
    ('повернення', r'(?:\bпозов\w*|\bзаяв\w*\b(?!\s+про))[^.]{0,160}?\bповерн(?:уто|ено|ути|ув|ула)\b|\bповерн(?:уто|ено|ув|ула)\b[^.]{0,60}?позов|поверненн\w+\s+позов|позовн\w+\s+заяв\w+\s+поверта'),
    ('відмова у відкритті', r'відмов\w+\s+(?:\w+\s+){0,3}?(?:у|в)\s+відкритт|(?:у|в)\s+відкритті\s+провадженн[^.]{0,120}?відмов'),
    ('без розгляду', r'без\s+розгляду'),
    ('закриття', r'закри(?:то|тт\w+|в|ла|ти)\s+провадженн|провадженн\w*[^.]{0,300}?\bзакри(?:т|в|ла)'),
    ('відвід', r'\bвідв[оі]д'),
    ('експертиза', r'експертиз'),
    ('окрема ухвала', r'окрем\w+\s+ухвал'),
    ('зустрічний позов', r'зустрічн\w+\s+позов'),
    ('зміна вимог чи сторін', r'(?:зміну|зміни)\s+(?:предмет|підстав)|збільшенн\w+\s+позовн|замін\w+\s+(?:неналежн|відповідач)|залученн\w+\s+(?:співвідповідач|третьо)'),
    ('строк звернення', r'строк\w*\s+(?:на\s+)?звернення'),
]
TEMY = [(n, re.compile(v, re.I)) for n, v in TEMY]
ZAPASNI = {'строк звернення', 'зміна вимог чи сторін'}   # лише якщо в тому самому місці немає іншої теми: про строк ідеться і в ухвалі про повернення
SKASOVANO = re.compile(r'\bскасува(?:ти|в|ла|ли)\b|\bскасован[оаіу]\b|\bвизнати\s+нечинн', re.I)
V_SYLI = re.compile(r'(?:залишити|залиш\w+)\s+(?:в|у)\s+силі|без\s+змін', re.I)
PERSHA_INST = re.compile(r'(?:рішенн\w+|ухвал\w+)\s+[^.;]{0,60}?(?:окружн|міськ|районн)\w+\s+(?:адміністративн\w+\s+)?суд', re.I)
ZMINENO = re.compile(r'\bзмінити\b|мотивувальн\w+\s+частин', re.I)


def norm(t):
    t = t.replace('\xa0', ' ').replace('`', "'").replace('’', "'").replace('ʼ', "'")
    return re.sub(r'\s+', ' ', t).strip()


def daty(t):
    return [f'{m[3]}-{MISIATSI[m[2].lower()]:02d}-{int(m[1]):02d}' if m[1] else f'{m[6]}-{m[5]}-{m[4]}' for m in DATA.finditer(t)]


def rechennia(t):
    """Речення; крапка після ініціала, дати, «ст.», «м.», «р.» речення не закінчує."""
    return [x for x in re.split(r'(?<![\s(«".][А-ЯІЇЄҐA-Zа-яіїєґ])(?<!\bст)(?<!\bім)(?<!\bпп)(?<!\bгрн)(?<!\bтис)[.;]\s+(?=[А-ЯІЇЄҐA-Z0-9«"])', t) if x]


def akt_sudu(sud):
    """Ухвала чи додаткове рішення цього суду: «ухвалою Київського окружного … суду від …»; між видом акта й судом — не інший акт чи суд."""
    return re.compile(r'(?P<vyd>' + AKT + r')(?:(?!суд|рішенн|постанов)[^.;]){0,40}?' + sud, re.I)


def akt_sudu_navpaky(sud):
    """«Київський окружний адміністративний суд (постановив) ухвалою від …»."""
    return re.compile(sud + r'\w*\s+адміністративн\w+\s+суду?\s+(?:[а-яіїєґ]+\s+){0,2}?(?P<vyd>' + AKT + r')\s+від', re.I)


def rezoliutyvna(t):
    p = za.pochatok_rez(t)
    if not p:
        return ''
    r = t[p[1]:p[1] + 3000].lstrip(' :')
    k = re.search(r'Постанова\s+(?:суду\s+)?(?:касаційної\s+інстанції\s+)?(?:Верховного\s+Суду\s+)?(?:є\s+остаточн|набирає)|є\s+остаточною', r)
    return r[:k.start()].strip() if k else r[:1200].strip()


def zhadky(t, vyraz):
    """Згадки акта, крім «апеляційна скарга на ухвалу …»: там вирішено долю скарги, а не акта. «Касаційну скаргу на ухвалу … залишити
    без задоволення, а вказані рішення — без змін» — враховується."""
    return [m for m in vyraz.finditer(t)
            if not re.search(r'\b(?:на|щодо)\s+$', t[:m.start()], re.I) or re.search(r'касаційн\w+\s+скарг[^.]*$', re.sub(r'\d\.\d', '', t[:m.start()]), re.I)]


def chastyny(rez):
    """Речення резолютивної частини, поділені там, де починається інший присудок: «Скасувати постанову …, а ухвалу … залишити в силі»."""
    for r in rechennia(rez):
        mezhi = [0] + [x.start() for x in re.finditer(r',\s*(?:а|але)\s+(?=(?:ухвал|постанов|рішенн|додатков|справ|касац|в\s|у\s))', r)] + [len(r)]
        for a, b in zip(mezhi, mezhi[1:]):
            yield r[a:b]


def dolia(rez, vyraz, razom=None):
    """Що резолютивна частина робить з актом: {'скасовано', 'в силі', 'змінено'}; razom — лише там, де названо й цей інший акт."""
    d = set()
    for ch in chastyny(rez):
        if zhadky(ch, vyraz) and (razom is None or zhadky(ch, razom)):
            d |= {n for n, v in (('в силі', V_SYLI), ('скасовано', SKASOVANO), ('змінено', ZMINENO)) if v.search(ch)}
    return d


def ostatnia_data(rez, vyraz):
    m = next(iter(zhadky(rez, vyraz)), None)
    d = daty(rez[m.start():m.start() + 260]) if m else []
    return d[0] if d else None


def pidsumok(sud_d, apel_d, apel_skasuvala):
    if 'змінено' in sud_d and 'скасовано' not in sud_d:
        return 'змінено'
    if 'скасовано' in sud_d:
        return 'помилилися обидва' if not apel_skasuvala or 'скасовано' in apel_d else 'помилився суд'
    if 'в силі' in sud_d:
        return 'помилилася апеляція' if 'скасовано' in apel_d else 'без змін'
    if sud_d:
        return 'перевірити'
    if 'скасовано' in apel_d:
        return 'новий апеляційний розгляд'
    if 'змінено' in apel_d:
        return 'змінено'
    return 'помилився суд' if apel_skasuvala and 'в силі' in apel_d else 'перевірити'


def persha_tema(t):
    zb = [(z.start(), n) for n, v in TEMY for z in [v.search(t)] if z]
    zb = [x for x in zb if x[1] not in ZAPASNI] or zb
    return min(zb)[1] if zb else None


def tema(t, vyrazy, data):
    """(тема, за чим визначено). Речення про саму ухвалу (її дата) → вступна частина → частота слів."""
    zapasna = None
    for r in rechennia(t)[1:]:                         # перше речення — вступна частина: там названо й предмет спору
        for v in vyrazy:
            m = v.search(r)
            if m and data and data in daty(r[m.start():m.start() + 260]) and not re.search(r'касаційн\w+\s+скарг', r[:m.start()], re.I):
                n = persha_tema(r[m.start():])
                if n and n not in ZAPASNI:
                    return n, 'речення'
                zapasna = zapasna or n
    if zapasna:
        return zapasna, 'речення'
    m = vyrazy[0].search(t[:6000])
    n = persha_tema(t[m.start():m.start() + 330]) if m else None
    if n and n not in ZAPASNI:
        return n, 'вступ'
    c = Counter({n: len(v.findall(t)) for n, v in TEMY if n not in ZAPASNI})
    n, k = c.most_common(1)[0]
    return (n, 'частота') if k >= 3 else ('не визначено', '')


def rozibraty(tekst, sud, apel):
    """None — постанова не про ухвалу чи додаткове рішення суду першої інстанції."""
    t = norm(tekst)
    rez = rezoliutyvna(t)
    if not rez:
        return {'pomylka': 'немає резолютивної частини'}
    v_sud, v_apel = akt_sudu(sud), re.compile(r'постанов\w+\s+(?:[^.;]{0,40}?)' + apel, re.I)
    vyrazy = (v_sud, akt_sudu_navpaky(sud))
    sud_d = dolia(rez, v_sud)
    apel_d = dolia(rez, v_apel, v_sud) or dolia(rez, v_apel)       # у справі може бути кілька постанов апеляції: спершу та, що названа поряд з ухвалою
    skas = re.compile(r'(?:скасов\w+|скасува\w+|змін(?:ено|ив|ила|или))[^;]{0,60}?' + AKT + r'|' + AKT + r'[^;]{0,900}?(?:скасов\w+|скасува\w+|змінено)', re.I)
    data_a = ostatnia_data(rez, v_apel)
    pro_apel = [r for r in rechennia(t[:len(t) - len(rez)]) if data_a and v_apel.search(r) and data_a in daty(r) and not re.search(r'просить|касаційн\w+\s+скарг', r, re.I)]
    apel_skasuvala = any(skas.search(r) for r in pro_apel)
    if zhadky(rez, v_sud):
        data = ostatnia_data(rez, v_sud)
    else:                                              # резолютивна частина називає лише постанову апеляції, яка скасувала ухвалу
        if not v_apel.search(rez) or not apel_skasuvala or PERSHA_INST.search(rez):
            return None
        # дата ухвали цього суду, названа у викладі постанови апеляції; там же або окремим реченням видно, що це акт саме цього суду
        dd = [d for r in pro_apel for z in re.finditer(AKT + r'[^;]{0,200}', r, re.I) for d in daty(z[0]) if d != data_a]
        nashi = {d for r in rechennia(t) for v in vyrazy for m in v.finditer(r) for d in daty(r[m.start():m.start() + 200])[:1]}
        data = next((d for d in dd if d in nashi), None)
        if data is None:
            return None
    n, zvidky = tema(t, vyrazy, data)
    m = v_sud.search(rez) or v_sud.search(t)
    vyd = 'додаткове рішення' if m and m['vyd'].lower().startswith('додатков') else 'ухвала'
    if vyd == 'додаткове рішення' and zvidky != 'речення':
        n, zvidky = 'витрати', 'вид акта'
    razom = bool(re.search(r'рішенн\w+\s+' + sud, re.sub(r'додатков\w+\s+(?:судов\w+\s+)?рішенн', '', rez, flags=re.I), re.I))
    return dict(vyd=vyd, razom='так' if razom else '', data_akta=data, tema=n, tema_za=zvidky, pidsumok=pidsumok(sud_d, apel_d, apel_skasuvala), rezoliutyvna=rez)


def chytaty_tsv(p):
    csv.field_size_limit(10 ** 9)
    with open(p, encoding='utf-8-sig', newline='') as f:
        rr = csv.DictReader(f, delimiter='\t')
        stovptsi, rr = rr.fieldnames or [], list(rr)
    brak = [x for x in ('doc_id', 'cause_num', 'adjudication_date') if x not in stovptsi]
    if brak:
        sys.exit(f"{p}: немає стовпців {', '.join(brak)} — потрібна вибірка edrsr_vybirka.py meta")
    return rr


def zapusk(argy):
    r = subprocess.run([sys.executable, '-I', os.path.join(TUT, 'edrsr_vybirka.py'), *argy], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"edrsr_vybirka.py {argy[0]}: код {r.returncode}. Результату немає — це не означає, що постанов немає.\n{(r.stderr or r.stdout)[-1500:]}")


def zavantazhyty(vid, do, teka, chy_nasha):
    os.makedirs(teka, exist_ok=True)
    z, meta, vyb, texts = vid - dt.timedelta(ZAPAS_DNIV), *(os.path.join(teka, x) for x in ('meta.tsv', 'vybirka.tsv', 'texts'))
    zapusk(['meta', '--court', KAS, '--kind', '4', '--form', '2', '--years', f'{z.year}-{do.year}', '--from', z.isoformat(), '--to', do.isoformat(), '--out', meta])
    usi, uvahy = [r for r in chytaty_tsv(meta) if vid.isoformat() <= (r.get('date_publ') or r['receipt_date'])[:10] <= do.isoformat()], []
    if os.path.exists(meta + '.pidsumok.json'):
        with open(meta + '.pidsumok.json', encoding='utf-8') as f:
            p = json.load(f)
        uvahy += p.get('poperedzhennia') or []
        if p.get('vylucheno_status0'):
            uvahy.append(f"постанов КАС ВС без загального доступу: {p['vylucheno_status0']}, їх не переглянуто")
    nashi = [r for r in usi if chy_nasha(r)]
    if nashi:
        with open(vyb, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(nashi[0]), delimiter='\t', extrasaction='ignore')
            w.writeheader()
            w.writerows(nashi)
        zapusk(['texts', '--in', vyb, '--dir', texts])
    return usi, texts, uvahy


def analiz(dok, chytaty, chy_nasha, sud, apel):
    R, lich, bez_tekstu, seen = [], Counter(), [], {}
    for r in dok:
        if not chy_nasha(r) or str(r.get('judgment_code') or '2') != '2':
            continue
        lich['spravy'] += 1
        t = chytaty(r['doc_id'])
        if not t:
            bez_tekstu.append(r['doc_id'])
            continue
        x = rozibraty(t, sud, apel)
        if x is None:
            lich['inshi'] += 1
            continue
        if 'pomylka' in x:
            bez_tekstu.append(r['doc_id'])
            continue
        klyuch = (r['cause_num'], r['adjudication_date'][:10], x['vyd'], x['data_akta'], x['pidsumok'])
        if klyuch in seen:                              # повторна публікація тієї самої постанови
            lich['povtory'] += 1
            continue
        seen[klyuch] = 1
        R.append(dict(data=r['adjudication_date'][:10], sprava=r['cause_num'], doc_id=r['doc_id'], suddia=r.get('judge', ''),
                      posylannia=r.get('web_url') or f"https://reyestr.court.gov.ua/Review/{r['doc_id']}", **x))
    return sorted(R, key=lambda r: (r['tema'], r['data'], r['sprava'])), lich, bez_tekstu


def zvit(R, lich, bez_tekstu, uvahy, period):
    o = [f"# Перегляд ухвал і додаткових рішень у касації{period}", '',
         f"Постанов КАС ВС у справах суду: {lich['spravy']}; з них щодо ухвал і додаткових рішень — {len(R)}"
         + (f" (показано лише вибрані теми; усього {lich['usoho']})" if lich.get('usoho', len(R)) != len(R) else '')
         + f"; решта — рішення по суті, ухвали апеляції тощо: {lich['inshi']}; повторних публікацій: {lich['povtory']}.", '']
    if bez_tekstu:
        o += [f"⚠ Не переглянуто (немає тексту чи резолютивної частини): {len(bez_tekstu)} — {', '.join(bez_tekstu[:20])}", '']
    o += [f'⚠ {u}' for u in uvahy] + [''] * bool(uvahy)
    kol = ['без змін', 'помилилася апеляція', 'помилився суд', 'помилилися обидва', 'новий апеляційний розгляд', 'змінено', 'перевірити']
    kol = [k for k in kol if any(r['pidsumok'] == k for r in R)]
    if R:
        o += ['| Тема | Усього | ' + ' | '.join(kol) + ' |', '|---' * (len(kol) + 2) + '|']
        for n, k in Counter(r['tema'] for r in R).most_common():
            o.append(f'| {n} | {k} | ' + ' | '.join(str(sum(r['tema'] == n and r['pidsumok'] == x for r in R) or '—') for x in kol) + ' |')
    for n in dict.fromkeys(r['tema'] for r in R):
        o += ['', f'## {n}', '']
        for r in (x for x in R if x['tema'] == n):
            dm = '.'.join(reversed(r['data'].split('-')))
            o.append(f"- **{r['pidsumok']}** — № {r['sprava']}, {dm}, [{r['doc_id']}]({r['posylannia']})" + (' (тему визначено за частотою слів — звірити)' if r['tema_za'] == 'частота' else '') + (' (разом із рішенням по суті)' if r['razom'] else '') + f": {r['rezoliutyvna'][:330]}")
    return '\n'.join(o) + '\n'


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--vid', type=dt.date.fromisoformat)
    a.add_argument('--do', type=dt.date.fromisoformat)
    a.add_argument('--in', dest='vkhid')
    a.add_argument('--dir', dest='teksty')
    a.add_argument('--teka', default='kasatsiia_dani')
    a.add_argument('--out', default='kasatsiia')
    a.add_argument('--prefiksy', default='320,640')
    a.add_argument('--sud', default=r'Київськ\w+ окружн')
    a.add_argument('--apel', default=r'Шост\w+ апеляц')
    a.add_argument('--tema')
    a.add_argument('--version', action='version', version=VERSIIA)
    x = a.parse_args(argv)
    if bool(x.vkhid) != bool(x.teksty):
        a.error('--in і --dir задаються разом')
    if bool(x.vkhid) == bool(x.vid):
        a.error('задати або --vid (скрипт завантажить усе сам), або --in з --dir (готова вибірка; період — у ній)')
    if x.vkhid and x.do:
        a.error('--do діє лише разом з --vid')
    nazvy = [n for n, _ in TEMY] + ['не визначено']
    temy = [s.strip().lower() for s in x.tema.split(',') if s.strip()] if x.tema else []
    if set(temy) - set(nazvy):
        a.error(f"невідома тема: {', '.join(sorted(set(temy) - set(nazvy)))}; є: {', '.join(nazvy)}")
    pref = [p.strip().rstrip('/') for p in x.prefiksy.split(',') if p.strip()]
    if not pref:
        a.error('--prefiksy порожній')

    def chy_nasha(r):
        return r['cause_num'].strip().split('/')[0] in pref

    if x.vkhid:
        dok, texts, uvahy, period = chytaty_tsv(x.vkhid), x.teksty, ['вибірку надано файлом: її повноту й період скрипт не перевіряв'], ''
    else:
        do = x.do or dt.date.today()
        if do < x.vid:
            a.error('--do раніше за --vid')
        dok, texts, uvahy = zavantazhyty(x.vid, do, x.teka, chy_nasha)
        period = f", оприлюднено {x.vid:%d.%m.%Y}–{do:%d.%m.%Y}"
        if not dok:
            uvahy.insert(0, 'ЖОДНОЇ постанови КАС ВС за період: перевірити дати й доступність даних, а не вважати, що практики немає')

    def chytaty(i):
        p = os.path.join(texts, f'{i}.txt')
        if not re.fullmatch(r'\d+', str(i)) or not os.path.exists(p):
            return None
        with open(p, encoding='utf-8', errors='replace') as f:
            return f.read() or None

    R, lich, bez = analiz(dok, chytaty, chy_nasha, x.sud, x.apel)
    lich['usoho'] = len(R)
    if temy:
        R = [r for r in R if r['tema'] in temy]
    z = zvit(R, lich, bez, uvahy, period)
    with open(x.out + '.md', 'w', encoding='utf-8') as f:
        f.write(z)
    with open(x.out + '.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['tema', 'tema_za', 'pidsumok', 'data', 'sprava', 'vyd', 'data_akta', 'razom', 'suddia', 'doc_id', 'posylannia', 'rezoliutyvna'], delimiter='\t')
        w.writeheader()
        w.writerows(R)
    with open(x.out + '.pidsumok.json', 'w', encoding='utf-8') as f:
        json.dump(dict(versiia=VERSIIA, postanov_u_spravakh_sudu=lich['spravy'], pro_ukhvaly=lich['usoho'], pokazano=len(R), inshi=lich['inshi'], povtory=lich['povtory'],
                       bez_tekstu=bez, temy=Counter(r['tema'] for r in R), pidsumky=Counter(r['pidsumok'] for r in R), poperedzhennia=uvahy), f, ensure_ascii=False, indent=1)
    print(z)


if __name__ == '__main__':
    main()
