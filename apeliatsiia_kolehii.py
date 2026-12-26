#!/usr/bin/env python3
"""apeliatsiia_kolehii.py — як апеляційний адмінсуд переглядає рішення окружних судів: за судами, колегіями й питаннями. Версія 1.2 (26.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 443. Частку скасувань легко порахувати хибно: одну постанову публікують двічі, після
касації справа повертається, а суди й колегії мають різний склад справ. Скрипт розмічає постанови за текстом, вилучає повтори й порівнює
лише однакові категорії. Мета — зрозуміти стандарти перегляду, а не оцінити суддів: показників окремих доповідачів скрипт не виводить.

  python3 -I apeliatsiia_kolehii.py dani --vid 2026-12-01 --do 2026-12-31 --teka ap              # постанови й тексти з ЄДРСР (за датою оприлюднення)
  python3 -I apeliatsiia_kolehii.py rozmitka --in ap/vybirka.tsv --dir ap/texts --out ap/r.tsv   # колегія, суд, дата акта, результат, апелянт, тип спору
  python3 -I apeliatsiia_kolehii.py porivniannia --in ap/r.tsv [ще.tsv …] --out ap/por           # суди й колегії в межах категорій
  python3 -I apeliatsiia_kolehii.py hrupy --in ap/r.tsv [--dir ap/texts --klastery 260] --out ap/gr   # спори, де результат залежить від колегії
  python3 -I apeliatsiia_kolehii.py pytannia --in ap/r.tsv --dir ap/texts --tablytsia kalendar.xlsx --out ap/pyt   # питання аркуша «Розбіжності …»
  python3 -I apeliatsiia_kolehii.py kasatsiia --in kas.tsv --dir kas_texts --out ap/kas          # що ВС зробив з актами цього апеляційного суду

  --apel    код апеляційного суду, типово 4855 (Шостий); для kasatsiia — --nazva, початок його назви, типово «Шост»
  --likvidovani  префікси справ ліквідованих судів, типово 640,826 (ОАСК): їх розглядають різні суди, тому порівнюються окремо
Результат: .tsv і .md; у porivniannia — <out>.sudy.tsv, <out>.kolehii.tsv, <out>.md.

Як рахується:
- перегляд = справа + дата оскарженого акта + його вид; з повторних публікацій лишається найдовша, після касації — остання постанова;
- «скасовано» — скасовано або змінено повністю чи частково (зокрема лише мотиви);
- «скасовано частково» — і тоді, коли скасовано «в частині …» чи «частково», а решту «залишено в силі» (з 1.1; зовнішній аудит, № 10);
- «скасовано: нове рішення» — лише коли є припис, як вирішено справу; саме слово «скасувати» — «скасовано: наслідок не встановлено» (з 1.2);
- «очікувано» — середня частка для таких самих справ (категорія → апелянт → тип спору → суд) без самої цієї справи; малі групи підтягуються
  до ширших. Різниця з фактичною часткою — це не помилки колегії, а відмінність підходу або складу справ, якого ознаки не вловлюють;
- групи до 30 рішень не порівнюються; z — відхилення у стандартних відхиленнях; «розкид» — стандартне відхилення між колегіями понад випадкове.
Чого НЕ показує: чи правильно вирішено справу; розбіжностей, у яких мало справ. Групи з «hrupy» — кандидати для читання, а не висновок.
Постанови без загального доступу й без тексту не враховано: їх кількість — у підсумку розмітки.
Перевірено 26.12.2026 на 42 846 постановах Шостого ААС за 2025–2026 роки (розмітка — ≈12 хв на двох ядрах): результат звірено вручну на 60 випадкових
постановах (усі правильно) і з 1 452 раніше перевіреними ухвалами (98,3 %); касація — 2 055 постанов КАС ВС, повернення справ Київського ОАС
до першої інстанції (221) перевірено за резолютивними частинами.
"""
import argparse
import csv
import datetime as dt
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict
from multiprocessing import Pool

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)
import typy_sporiv as ts  # noqa: E402
import zvirka_kalendaria as zk  # noqa: E402

VERSIIA = '1.2'
MIN_SPRAV = 30
MIS = ts.MISIATSI
POLIA = 'doc_id case date kol skl cat akt sud d1 out ap typ len'.split()
KATEHORII = [(n, re.compile(v, re.I)) for n, v in (
    ('Пенсії військових і прирівняних осіб', r'звільнених з публічної служби|звільнених з військової служби'),
    ('Чорнобильці', r'Чорнобильськ'),
    ('Пенсійне страхування', r'пенсійного страхування|соціального страхування'),
    ('Соціальний захист', r'соціального захисту|осіб з інвалідністю|зайнятості|житлової|внутрішньо переміщен|ветеран|дітей'),
    ('Податкові накладні', r'податкових накладних'),
    ('Податковий борг і арешт коштів', r'стягнення податкового боргу|погашення податкового боргу|адміністративного арешту'),
    ('Митниця', r'митн'),
    ('Податки (ППР, контроль)', r'податк|збор|єдиного внеску|органів доходів|плати за землю|акциз'),
    ('Публічна служба: звільнення', r'звільнення з публічної служби'),
    ('Публічна і військова служба: проходження', r'проходження служби|військової служби|публічної служби|прокуратури|поліці'),
    ('Мобілізація, військовий облік', r'мобіліз|військового обліку|національної безпеки та оборони|оборони'),
    ('Виконання судових рішень', r'примусового виконання|процесі виконання'),
    ('Публічні закупівлі', r'закупівел'),
    ('Містобудування, земля', r'містобудуван|землеустро|земельних'),
    ('Економіка, регулювання', r'економіки|господарської діяльності|регулювання|ліцензуван|енергетик|грошового обігу|валютного|вкладів|аудиторськ|фінансового контролю|цін і тарифів|реєстрації юридичних'),
    ('Громадянські права, інформація, міграція', r'громадянських прав|звернення|публічної інформації|пересування|громадянства|біженців|іноземц'),
    ("Освіта, охорона здоров'я, транспорт", r'освіти|охорони здоров|цивільного захисту|дорожнього руху|транспорту'),
    ('Адвокатура, нотаріат, юстиція', r'адвокатур|нотаріат|юстиції'))]


def katehoriia(nazva):
    return next((n for n, r in KATEHORII if r.search(nazva or '')), 'Інше')


# ---------- розмітка однієї постанови ----------
GOL = 'аеєиіїоуюя'


def osnova(prizvyshche):
    """Вираз для прізвища в будь-якому відмінку: чергування о/і, випадні е та о, м'який знак; «Вигадько», «Вигаданець», «Вигадів»."""
    s = prizvyshche.split()[0]
    zh = lambda x: re.escape(x).replace("'", "['’`ʼ]?")
    if s.endswith(('ець', 'єць')):
        v = zh(s[:-3]) + r'(?:[еє]ць|[йь]?ц\w{1,3})'
    elif len(s) > 5 and s.endswith(('ів', 'їв')):
        v = zh(s[:-2]) + r'(?:[іїоеє]в)\w{0,3}'
    elif len(s) > 6 and re.search(r'[бвгґджзклмнпрстфхцчшщ][ео][кл]ь?$', s):
        o = s.rstrip('ь')
        v = zh(o[:-2]) + '(?:' + o[-2] + '?' + o[-1] + r')\w{0,4}'
    elif s.endswith(('ий', 'ій')):
        v = zh(s[:-2]) + r'\w{1,4}'
    elif s[-1] in GOL + 'ьй':
        v = zh(s[:-1]) + r'\w{1,4}' if s[-1] != 'ь' else zh(s[:-1]) + r'\w{0,4}'
    else:
        v = zh(s) + r'\w{0,4}'
    return re.compile(r"(?<![\w'’-])" + v + r"(?![\w'’])")


def suddi(vidrizok, slovnyk):
    """Прізвища зі словника {прізвище: вираз} у порядку появи; «ІВАНЕНКО» — теж."""
    f = []
    if re.search(r'[А-ЯІЇЄҐ]{4}', vidrizok):
        vidrizok = re.sub(r"[А-ЯІЇЄҐ][А-ЯІЇЄҐ'’]{2,}", lambda m: m[0].capitalize(), vidrizok)
    for s, r in slovnyk.items():
        m = r.search(vidrizok)
        if m:
            f.append((m.start(), s))
    return [s for _, s in sorted(f)]


SUD = [('ОАСК', re.compile(r'Окружн\w+ адміністративн\w+ суд\w* (?:м(?:іста|\.) ?)?Києв', re.I))]
OKR = re.compile(r"([А-ЯІЇЄҐ][а-яіїєґ'’-]+(?:ого|ький|им|ому)) окружн\w+ адміністративн")
RAI = re.compile(r'(?:районн|міськрайонн|міськ)\w+(?: районн\w+)? суд', re.I)
DAT = re.compile(r'від\s*(\d\d?)[ .]+(' + '|'.join(MIS) + r'|\d\d)[ .]+(20\d\d)', re.I)
AKT = re.compile(r'(додатков\w+\s+(?:судов\w+\s+)?рішення|рішення|ухвал[ауи]\w*|постанов[ауи])', re.I)
REZ = re.compile(r'п\s*о\s*с\s*т\s*а\s*н\s*о\s*в\s*и\s*(?:в|л\s*а|л\s*и)\s*[:\-–.]|у\s*х\s*в\s*а\s*л\s*и\s*(?:в|л\s*а|л\s*и)\s*[:\-–.]|в\s*и\s*р\s*і\s*ш\s*и\s*(?:в|л\s*а|л\s*и)\s*:', re.I)
VLADA = re.compile(r'ІНФОРМАЦІЯ_|Головн\w+ управлін|Пенсійн|податков|ДПС|митн|Міністерств|МВС|військов\w+ частин|Національн\w+ поліц|прокуратур|прокурор|Держав|Управлін|Департамент|рад[аи]\b|комісі'
                   r'|центр\w* комплект|ТЦК|інспекці|служб|Кабінет|Фонд|виконавц|Офіс|Агентств|НАБУ|Бюро|університет|заклад|суд[уі]?\b|інститут|Лікарн|академі|установ|Центр|спілк|асоціац|НОМЕР_', re.I)
OSOBA = re.compile(r'ОСОБА_|товариств|ТОВ|підприємств|підприємц|ФОП|адвокат|представник|концерн|корпорац|компан', re.I)
BEZ_PEREHLIADU = {'додаткова постанова', 'не визначено', 'описка', 'закрито апеляційне'}


def sud(t):
    p = [(m.start(), n) for n, r in SUD for m in [r.search(t)] if m]
    m = OKR.search(t)
    if m:
        p.append((m.start(), re.sub(r'(ого|им|ому)$', 'ий', m[1])))
    m = RAI.search(t)
    if m:
        p.append((m.start(), 'місцевий загальний'))
    return min(p)[1] if p else ''


def data(t):
    m = DAT.search(t)
    return f"{m[3]}-{int(MIS.get(m[2].lower(), m[2])):02d}-{int(m[1]):02d}" if m else ''


V_CHASTYNI = re.compile(r"скасувати\s+частково|частково\s+скасувати|скасувати(?:(?!\bта\b|\bі\b|ухвалити|прийняти|постановити|визнати|зобов)[^.;]){0,260}?\b[ву]\s+частині")

SKARHA = re.compile(r'апеляційн\w+\s+скарг.{0,1500}?(?:задовольнити(?:\s+частково)?|без задоволення)')      # результат скарги — ще не результат справи
NOVE = re.compile(r"\b(?:ухвалити|прийняти|постановити|винести)\b[^.;]{0,80}(?:нов|рішення|постанов|ухвал)|\b(?:позов|вимог|заяв|клопотан)\w*[^.;]{0,900}\b(?:задовольнити|відмовити)\b"
                  r"|\bвідмовити\s+(?:[ву]\s+)?(?:задоволенн|відкритт|позов)|\bвизнати\b|\bзобов.{0,2}язати\b|\bвстановити\b|\bпоновити\b|\bзупинити\b|\bзамінити\b")


def rezultat(rez):
    r = re.sub(r'(?<=\d)\.(?=\d)', '-', re.sub(r'(?<=\d)\s*р\.', '', rez.lower()))   # «18.06.2026 р.» — не кінець речення
    r1 = r[:1500]
    if re.match(r'\W*(?:заяв|клопотан)\w*[^.]{0,300}(?:додатков|судов\w+ витрат|правнич|правов\w* допомог)|\W*(?:ухвалити|прийняти|постановити) додатков|\W*стягнути', r1):
        return 'додаткова постанова'
    if re.search(r'виправити (?:описк|допущ)', r1):
        return 'описка'
    sk, zm, bz = re.search(r'\bскасувати\b|\bскасовано\b', r), re.search(r'\bзмінити\b|\bвиключити\b|виклавши', r), re.search(r'без змін', r)
    if sk and bz and re.search(r'скасувати (?:рішення|постанову|дії|наказ|ппр|податк|вимогу)', r) and not re.search(
            r'(?:рішення|ухвал\w+)[^.;]{0,250}суд\w*[^.;]{0,200}(?:скасувати|змінити)|(?:скасувати|змінити)[^.;]{0,60}(?:рішення|ухвал\w+)[^.;]{0,80}суд', r):
        sk = None                                              # скасовано акт відповідача, а не судове рішення
    if sk:
        if re.search(r'направити|передати|повернути[^.]{0,120}суду першої', r) and re.search(r'продовженн\w+ розгляду|до суду першої|для розгляду|до \w+ окружн|новий розгляд', r):
            return 'скасовано: направлено'
        if re.search(r'провадження[^.]{0,250}закрити|закрити провадження', r):
            return 'скасовано: закрито'
        if re.search(r'залишити без розгляду|- без розгляду', r):
            return 'скасовано: без розгляду'
        reshta = re.search(r'(?:решт|інш\w+ частин)[^.]{0,400}(?:без змін|(?:в|у) силі)', r)
        if reshta or V_CHASTYNI.search(r):
            return 'скасовано частково'
        return 'скасовано: нове рішення' if NOVE.search(SKARHA.sub(' ', r)) else 'скасовано: наслідок не встановлено'
    if zm:
        return 'змінено'
    if re.search(r'закрити апеляційне провадження|апеляційне провадження[^.]{0,200}закрити', r1):
        return 'закрито апеляційне'
    return 'без змін' if bz or re.search(r'без задоволення', r1) else 'не визначено'


def rozbir(t0, m, slovnyk):
    """Рядок розмітки за текстом постанови апеляції й рядком метаданих; None — тексту немає або він обірваний."""
    if not t0 or len(t0) < 300:
        return None
    t = re.sub(r'[ \t\xa0]+', ' ', t0).replace('–', '-').replace('—', '-')
    ms = [x for x in REZ.finditer(t) if x.start() > len(t) * .3]
    if ms:
        rs = ms[-1].end()
    else:
        k = [x for x in re.finditer(r'апеляційн\w+ скарг\w+(?=[^;]{0,400}?(?:залишити|задовольнити))', t, re.I) if x.start() > len(t) * .55]
        rs = k[-1].start() if k else max(0, len(t) - 2500)
    rezt = re.sub(r'\s+', ' ', t[rs:])
    rez = re.split(r'(?:Постанова|Рішення|Судове рішення)(?: \w+){0,4} (?:набирає|може бути|є остаточ)|Постанова у вказаній', rezt)[0][:7000]
    k = re.search(r'у складі', t[:4500])
    hs = k.start() if k else 0
    ke = re.search(r'розглян|при секретар|за участ|секретар|перевірив|ВСТАНОВИВ|В С Т', t[hs:hs + 2500])
    he = hs + (ke.start() if ke and ke.start() > 40 else 900)
    kol = suddi(t[hs:he], slovnyk)
    pid = suddi(t[rs + len(rez):][:3000] if len(t) - rs > len(rez) else t[-1200:], slovnyk)
    kk, skl = (kol, 'заголовок') if len(kol) == 3 else (pid, 'підписи') if len(pid) == 3 else (max(kol, pid, key=len), 'неповний')
    pochatok = re.sub(r'\s+', ' ', t[max(he - 5, 0):he + 3500])
    akt = ds = d1 = ''
    for src in (rez[:1200], pochatok):
        for a in AKT.finditer(src):
            dali = src[a.end():a.end() + 170]
            s = sud(dali)
            if s or re.match(r'\s*суду (?:першої|від)', dali):
                w = a[1].lower()
                akt = 'додаткове' if w.startswith('додатк') else 'ухвала' if w.startswith('ухвал') else 'рішення' if w.startswith('ріш') else 'постанова'
                ds, d1 = ds or s, d1 or data(dali)
                break
        if akt and ds and d1:
            break
    ds = ds or sud(pochatok[:2500]) or sud(t[:6000])
    a = re.search(r'апеляційн\w+ скарг\w+(.{0,400}?)(?= на (?:рішення|ухвал|додатков|постанов))', pochatok, re.I) or re.search(r'апеляційн\w+ скарг\w+(.{0,250})', rez)
    x = a[1] if a else ''
    osoba, vlada = bool(OSOBA.search(x)), bool(VLADA.search(x))
    ap = 'обидві' if osoba and vlada and re.search(r'\bта\b|,', x) and 'ОСОБА_' in x else 'орган' if vlada else 'особа' if osoba else '?'
    return dict(doc_id=m['doc_id'], case=m['cause_num'], date=m['adjudication_date'][:10], kol='; '.join(sorted(kk)), skl=skl, cat=m['category_name'] or '', akt=akt, sud=ds, d1=d1,
                out=rezultat(rez), ap=ap, typ=ts.typ_sporu(t, m['category_name'] or '', True) or '', len=len(t))


_S = {}


def _robota(z):
    m, teka = z
    p = os.path.join(teka, f"{m['doc_id']}.txt")
    if not os.path.exists(p):
        return None
    with open(p, encoding='utf-8', errors='replace') as f:
        return rozbir(f.read(), m, _S)


def _pochatok(slovnyk):
    _S.update({s: osnova(s) for s in slovnyk})


def cmd_rozmitka(a):
    rr = zk.chytaty_tsv(a.vkhid[0])
    bez_dostupu = sum(str(r['status']) == '0' for r in rr)
    slov = sorted({r['judge'].split()[0].strip(',.') for r in rr if r.get('judge', '').strip()} | {s.strip() for s in (a.suddi or '').split(',') if s.strip()})
    robota = [(r, a.dir) for r in rr if str(r['status']) != '0']
    with Pool(a.jobs, _pochatok, (slov,)) as p:
        out = [x for x in p.imap(_robota, robota, 50) if x]
    zapysaty(a.out, out, POLIA)
    nepovni = sum(x['skl'] == 'неповний' for x in out)
    print(f"Постанов: {len(rr)}; без загального доступу: {bez_dostupu}; без тексту: {len(robota) - len(out)}; розмічено: {len(out)}. "
          f"Колегію встановлено не повністю: {nepovni}; результат не визначено: {sum(x['out'] == 'не визначено' for x in out)}; суд не визначено: {sum(not x['sud'] for x in out)}.")
    if len(slov) < 6:
        print('⚠ У вибірці мало суддів-доповідачів: прізвищ інших членів колегій скрипт не впізнає; додати їх через --suddi або взяти довший період.')


# ---------- порівняння ----------
def perehliady(rr):
    """Без повторних публікацій; після повернення з касації — остання постанова."""
    hr = defaultdict(list)
    for r in rr:
        if r['out'] not in BEZ_PEREHLIADU and r['akt'] in ('рішення', 'ухвала', 'додаткове') and r['sud']:
            hr[r['case'], r['d1'] or '?' + r['date'], r['akt']].append(r)
    out = []
    for v in hr.values():
        r = max(v, key=lambda x: (x['date'], int(x['len'])))
        out.append(dict(r, rev=int(r['out'] != 'без змін'), grp=katehoriia(r['cat']), typ=r['typ'] or katehoriia(r['cat'])))
    return out


def ochikuvane(rr, z_sudom=True, m=20):
    """Очікувана частка для кожного рядка (поле och): середня в щораз вужчих групах без самого рядка, підтягнута до ширшої (m умовних справ)."""
    rivni = [lambda r: (), lambda r: (r['grp'],), lambda r: (r['grp'], r['ap']), lambda r: (r['typ'], r['ap'])] + [lambda r: (r['typ'], r['ap'], r['sud'])] * z_sudom
    suma = [defaultdict(lambda: [0, 0]) for _ in rivni]
    for r in rr:
        for s, f in zip(suma, rivni):
            x = s[f(r)]
            x[0] += r['rev']
            x[1] += 1
    for r in rr:
        p = .5
        for s, f in zip(suma, rivni):
            k, n = s[f(r)]
            p = (k - r['rev'] + m * p) / (n - 1 + m)
        r['och'] = min(max(p, .005), .995)
    return rr


def za(rr, kliuch, mn=MIN_SPRAV):
    hr = defaultdict(list)
    for r in rr:
        hr[r[kliuch]].append(r)
    out = []
    for k, v in hr.items():
        n = len(v)
        if n >= mn:
            f, o, d = sum(r['rev'] for r in v), sum(r['och'] for r in v), sum(r['och'] * (1 - r['och']) for r in v)
            out.append(dict(nazva=k, n=n, skas=f, pct=100 * f / n, och=100 * o / n, z=(f - o) / math.sqrt(d), dysp=d))
    return sorted(out, key=lambda x: -x['n'])


def rozkyd(gg):
    """Стандартне відхилення між групами понад випадкове, в. п. (ДерСімоніан — Лерд)."""
    if len(gg) < 3:
        return None
    w = [g['n'] ** 2 / g['dysp'] for g in gg]
    q = sum(x * ((g['pct'] - g['och']) / 100) ** 2 for x, g in zip(w, gg))
    return 100 * math.sqrt(max(0, (q - len(gg) + 1) / (sum(w) - sum(x * x for x in w) / sum(w))))


def imovirnist(gg):
    """Імовірність, що різниця між колегіями випадкова (χ² із поправкою на склад справ, наближення Вілсона — Гілферті)."""
    k, x = len(gg), sum(g['z'] ** 2 for g in gg)
    return .5 * math.erfc((((x / k) ** (1 / 3) - (1 - 2 / (9 * k))) / math.sqrt(2 / (9 * k))) / math.sqrt(2)) if k else 1


def ch(x, d=1):
    return f'{x:.{d}f}'.replace('.', ',')


def cmd_porivniannia(a):
    e = perehliady([r for f in a.vkhid for r in zk.chytaty_tsv(f)])
    likv = [p.strip() for p in a.likvidovani.split(',') if p.strip()]
    rish = [r for r in e if r['akt'] == a.akt and r['sud'] != 'місцевий загальний']
    if not rish:
        sys.exit(f'Переглядів актів виду «{a.akt}» у розмітці немає: порівнювати нічого.')
    svoi, chuzhi = [r for r in rish if r['case'].split('/')[0] not in likv], [r for r in rish if r['case'].split('/')[0] in likv]
    o = [f'# Перегляд в апеляції: {a.akt}, {min(r["date"] for r in rish)} – {max(r["date"] for r in rish)}', '',
         f'Переглядів без повторних публікацій: {len(e)}, з них порівнюються {len(rish)}. Групи до {MIN_SPRAV} справ не показано.', '']
    sudy = []
    for nazva, q in (('власні справи', svoi), ('справи ліквідованих судів', chuzhi)):
        t = za(ochikuvane(q, z_sudom=False), 'sud') if q else []
        if not t:
            continue
        o += [f'## Суди: {nazva}', '', '| Суд | Справ | Скасовано, % | Очікувано за складом справ, % | z |', '|---|---|---|---|---|']
        o += [f"| {x['nazva']} | {x['n']} | {ch(x['pct'])} | {ch(x['och'])} | {ch(x['z'])} |" for x in t] + ['']
        for g in [None] + sorted({r['grp'] for r in q}):
            for ap in ('', 'орган', 'особа', 'обидві'):
                for x in za([r for r in q if (g is None or r['grp'] == g) and (not ap or r['ap'] == ap)], 'sud'):
                    lo, hi = ts.mezhi(x['skas'], x['n'])
                    sudy.append(dict(spravy=nazva, katehoriia=g or 'усі', apeliant=ap or 'усі', sud=x['nazva'], n=x['n'], skasovano=x['skas'], pct=round(x['pct'], 1), vid95=round(lo, 1), do95=round(hi, 1)))
    ochikuvane(rish)
    usi = za(rish, 'kol', a.min_kol)
    usi = [x for x in usi if x['nazva'].count(';') == 2]
    syryi = rozkyd([dict(x, och=100 * sum(r['rev'] for r in rish) / len(rish)) for x in usi])
    o += ['## Колегії', '', f'Колегій від {a.min_kol} справ: {len(usi)}. ' + (f'Розкид між ними понад випадковий: {ch(syryi)} в. п. без поправок, {ch(rozkyd(usi))} в. п. з поправкою на склад справ.' if len(usi) > 2 else 'Для розкиду замало.'), '',
          '| Категорія | Справ | Колегій | Найменша, % | Найбільша, % | Випадковість |', '|---|---|---|---|---|---|']
    kol = [dict(katehoriia='усі', kolehiia=x['nazva'], n=x['n'], skasovano=x['skas'], pct=round(x['pct'], 1), ochikuvano=round(x['och'], 1), z=round(x['z'], 1)) for x in usi]
    for g, n in Counter(r['grp'] for r in rish).most_common():
        t = [x for x in za([r for r in rish if r['grp'] == g], 'kol') if x['nazva'].count(';') == 2]
        kol += [dict(katehoriia=g, kolehiia=x['nazva'], n=x['n'], skasovano=x['skas'], pct=round(x['pct'], 1), ochikuvano=round(x['och'], 1), z=round(x['z'], 1)) for x in t]
        if len(t) > 2:
            p = imovirnist(t)
            o.append(f"| {g} | {n} | {len(t)} | {ch(min(x['pct'] for x in t))} | {ch(max(x['pct'] for x in t))} | {'менше 0,001' if p < .001 else ch(p, 3)} |")
    o += ['', 'Вища частка не означає помилок колегії чи суду. Перелік — у .kolehii.tsv і .sudy.tsv.']
    zapysaty(a.out + '.sudy.tsv', sudy, 'spravy katehoriia apeliant sud n skasovano pct vid95 do95'.split())
    zapysaty(a.out + '.kolehii.tsv', kol, 'katehoriia kolehiia n skasovano pct ochikuvano z'.split())
    vyvid(a.out, o)


# ---------- групи спорів, де результат залежить від колегії ----------
def neodnoridnist(v, povtoriv=300, zerno=1):
    """(z, частки за колегіями): наскільки результат усередині групи однакових спорів залежить від колегії (перестановочна оцінка)."""
    p = sum(r['rev'] for r in v) / len(v)
    ind = {k: i for i, k in enumerate(sorted({r['kol'] for r in v}))}
    lab, y, n = [ind[r['kol']] for r in v], [r['rev'] for r in v], [0] * len(ind)
    for i in lab:
        n[i] += 1

    def stat(yy):
        s = [0] * len(n)
        for i, x in zip(lab, yy):
            s[i] += x
        return sum((a - b * p) ** 2 / b for a, b in zip(s, n))
    rnd, s0, sims = random.Random(zerno), stat(y), []
    for _ in range(povtoriv):
        rnd.shuffle(y)
        sims.append(stat(y))
    ser = sum(sims) / povtoriv
    vidkh = math.sqrt(sum((x - ser) ** 2 for x in sims) / povtoriv)
    chastky = sorted(((sum(r['rev'] for r in v if r['kol'] == k), n[i], k) for k, i in ind.items() if n[i] >= 4), key=lambda x: x[0] / x[1])
    return ((s0 - ser) / vidkh if vidkh else 0), chastky


def _slova(z):
    i, teka = z
    p = os.path.join(teka, f'{i}.txt')
    if not os.path.exists(p):
        return ''
    with open(p, encoding='utf-8', errors='replace') as f:
        t = re.sub(r'\s+', ' ', f.read())
    t = re.sub(r"[`’ʼ]", "'", t[600:int(len(t) * .93)][:26000].lower())
    t = re.sub(r'\d\d\.\d\d\.\d{4}|\d{3,}/\d+/\d+|особа_\d+|\d{5,}', ' ', t)
    return ' '.join(x[:7] if x[0].isalpha() and not re.search(r'\d', x) else x.replace(' ', '') for x in re.findall(r"[а-яіїєґ']{4,}|(?:№ ?|ст\.? ?|статт\w+ )\d[\d\-]*|\d{3,4}-[a-zа-яіx]+", t))


def klastery(e, teka, k, jobs):
    try:
        from sklearn.cluster import MiniBatchKMeans
        from sklearn.feature_extraction.text import TfidfVectorizer
    except ImportError:
        sys.exit('Для --klastery потрібен scikit-learn: python3 -m pip install --break-system-packages scikit-learn (або запустити без --klastery — групи за типом спору).')
    if not teka:
        sys.exit('Для --klastery потрібна тека текстів --dir.')
    with Pool(jobs) as p:
        x = p.map(_slova, [(r['doc_id'], teka) for r in e], 50)
    v = TfidfVectorizer(max_df=.35, min_df=min(8, max(1, len(e) // 50)), sublinear_tf=True, max_features=60000)
    a = v.fit_transform(x)
    km = MiniBatchKMeans(min(k, len(e)), random_state=1, n_init=3, batch_size=4096, max_iter=200).fit(a)
    im = v.get_feature_names_out()
    slova = {c: ' '.join(im[j] for j in (-km.cluster_centers_[c]).argsort()[:18]) for c in set(km.labels_)}
    for r, c in zip(e, km.labels_):
        r['kl'] = f'група {c}'
    return {f'група {c}': s for c, s in slova.items()}


def cmd_hrupy(a):
    e = [r for r in perehliady([r for f in a.vkhid for r in zk.chytaty_tsv(f)]) if r['akt'] == a.akt and r['kol'].count(';') == 2 and r['ap'] != '?']
    slova = klastery(e, a.dir, a.klastery, a.jobs) if a.klastery else {}
    hr = defaultdict(list)
    for r in e:
        for k in ['typ'] + ['kl'] * bool(slova):
            hr[r[k], r['ap']].append(r)
    rr = []
    for (k, ap), v in hr.items():
        s = sum(r['rev'] for r in v)
        if len(v) >= 25 and 5 <= s <= len(v) - 5:
            z, ch_ = neodnoridnist(v)
            f = lambda x: '; '.join(f"{c.replace('; ', '+')} {s_}/{n}" for s_, n, c in x)
            rr.append(dict(hrupa=ts.NAZVY.get(k, k), apeliant=ap, n=len(v), skasovano=s, pct=round(100 * s / len(v)), z=round(z, 1), typ=(lambda x: ts.NAZVY.get(x, x))(Counter(r['typ'] for r in v).most_common(1)[0][0]), nyzhche=f(ch_[:4]), vyshche=f(ch_[::-1][:4]),
                           spravy=', '.join(r['doc_id'] for r in sorted(v, key=lambda r: r['date'], reverse=True)[:12]), slova=slova.get(k, '')))
    rr.sort(key=lambda r: -r['z'])
    zapysaty(a.out + '.tsv', rr, 'hrupa apeliant n skasovano pct z typ nyzhche vyshche spravy slova'.split())
    kand = [r for r in rr if r['z'] > 2.5]
    o = [f'# Спори, де результат залежить від колегії: {len(kand)} груп із {len(rr)}', '', 'Кандидати для читання: різницю можуть пояснювати й обставини справ. z — наскільки різниця більша за випадкову.', '']
    for r in kand:
        o += [f"- **{r['hrupa']}**, скаржиться {r['apeliant']}: справ {r['n']}, скасовано {r['pct']} %, z = {ch(r['z'])}" + (f"; {r['typ']}" if r['typ'] != r['hrupa'] else ''), f"  - рідше: {r['nyzhche']}", f"  - частіше: {r['vyshche']}"] + [f"  - слова: {r['slova']}"] * bool(r['slova'])
    vyvid(a.out, o)


# ---------- питання аркуша «Розбіжності …» ----------
def _pytannia(z):
    r, teka, pyt = z
    p = os.path.join(teka, f"{r['doc_id']}.txt")
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', errors='replace') as f:
        t = f.read()
    return [dict(nomer=x['nomer'], abzatsiv=s[0], tekst=s[1][:500], **{k: r[k] for k in 'doc_id case date kol sud akt out ap'.split()}) for x in pyt for s in [zk.zbih(x['oznaky'], t)] if s]


def cmd_pytannia(a):
    pyt, uvahy = zk.rozbizhnosti(a.tablytsia)
    if not pyt:
        sys.exit('У таблиці немає аркуша «Розбіжності …» зі стовпцями «Питання» й «Ознаки для пошуку».')
    rr = [r for f in a.vkhid for r in zk.chytaty_tsv(f) if r['date'] >= (a.vid or '') and r['out'] not in BEZ_PEREHLIADU]
    with Pool(a.jobs) as p:
        z = [x for v in p.imap(_pytannia, [(r, a.dir, pyt) for r in rr], 50) for x in v]
    na_arkushi = {(k, d) for x in pyt for k, dd in x['spravy'].items() for d in dd}
    z = [x for x in z if (zk.ks.kliuch(x['case']), x['date']) not in na_arkushi]
    zapysaty(a.out + '.tsv', sorted(z, key=lambda x: (x['nomer'], x['date'])), 'nomer date case sud akt ap out kol abzatsiv doc_id tekst'.split())
    o = [f'# Нові постанови апеляції за питаннями, де практика розходиться{" з " + a.vid if a.vid else ""}', '', 'Добір за словами: чи та сама позиція, видно лише з тексту. Спершу — де ознаки стоять в одному абзаці.', ''] + [f'⚠ {u}' for u in uvahy]
    for p in pyt:
        v = sorted((x for x in z if x['nomer'] == p['nomer']), key=lambda x: (x['abzatsiv'], x['date']), reverse=True)
        o.append(f"- **{p['nomer']}. {p['pytannia']}** ({p['stan']}): {len(v) or 'нових постанов немає'}")
        o += [f"  - № {x['case']} від {x['date']}, {x['kol'].replace('; ', ', ')}: {x['out']} ({x['akt']}, {x['sud']}; скаржиться {x['ap']}). https://reyestr.court.gov.ua/Review/{x['doc_id']}" for x in v[:a.pokazaty]]
        if len(v) > a.pokazaty:
            o.append(f'  - ще {len(v) - a.pokazaty} — у .tsv')
    vyvid(a.out, o)


# ---------- касація ----------
NAPR = re.compile(r'\b(?:направити|передати|скерувати)\b[^.;]{0,200}?розгляд\w*[^.;]{0,200}|\b(?:направити|передати|скерувати)\b[^.;]{0,120}?до\s+(?:цього\s+ж\s+)?суду[^.;]{0,200}|\b(?:для|на)\s+(?:новий|продовження)[^.;]{0,200}', re.I)
VYDY = ['без змін', 'новий розгляд: перша інстанція', 'новий розгляд: апеляція', 'нове рішення', 'у силі акт першої інстанції', 'змінено']


def rezultat_vs(rez):
    """Результат касації за резолютивною частиною. Повернення «до Київського окружного адміністративного суду» — теж перша інстанція."""
    r = re.split(r'Постанова(?: \w+){0,4} набирає', re.sub(r'\s+', ' ', rez))[0]
    if re.search('додатков', r[:300], re.I) and re.search('ухвал|заяв', r[:200], re.I):
        return 'додаткова'
    skas = re.search(r'\bскасувати\b', r, re.I)
    if re.search(r'залишити\s+(?:в|у)\s+силі', r, re.I):
        return 'у силі акт першої інстанції'
    m = NAPR.search(r)
    if m and not re.search(r'(?:ухвалити|прийняти|постановити)\s+(?:у\s+справі\s+)?нов\w+\s+(?:судове\s+)?(?:рішення|постанову)', r[:m.start()], re.I):
        k = m[0]
        if re.search(r'першої\s+інстанції|окружн|районн|міськ\w+\s+суд', k, re.I):
            return 'новий розгляд: перша інстанція'
        return 'новий розгляд: апеляція'
    if skas or re.search(r'(?:ухвалити|прийняти|постановити)\s+(?:[ув]\s+(?:цій|справі|скасован\w+)\s+(?:частині\s+)?)?нов\w+\s+(?:судове\s+)?(?:рішення|постанову)', r, re.I):
        return 'нове рішення'
    if re.search(r'\bзмінити\b(?!\s+розподіл)', r, re.I):
        return 'змінено'
    return 'без змін' if re.search(r'без\s+змін|без\s+задоволення', r, re.I) else 'не визначено'


def rozbir_vs(t0, m, nazva):
    t = re.sub(r'\s+', ' ', t0 or '').replace('–', '-').replace('—', '-')
    h = t[:6500]
    ap = nazva + r'\w+ апеляційн\w+ адміністративн\w+ суд'
    persha = re.search(r'(?:постанов|ухвал)\w+ (\S+) апеляційн\w+ адміністративн', h, re.I)
    if not persha or not persha[1].startswith(nazva):                  # перший названий акт апеляції — іншого суду: наш лише згадано
        return None
    a = re.search(r'(?:на\s|скасувати\s|про оскарження\s)?(додатков\w+ рішення|рішення|ухвал\w+)\s((?:\S+ ){0,3}(?:окружн|районн|міськ)\w*.{0,140})', h)
    x = re.search(r'(?:постанов|ухвал)\w* ' + ap + r'\w*(.{0,400})', h, re.I)
    ms = [z for z in REZ.finditer(t) if z.start() > len(t) * .4]
    if not ms:                                                        # заголовка немає: остання формула про долю касаційної скарги
        ms = [z for z in re.finditer(r'(?=касаційн\w+\s+скарг\w+[^.]{0,400}?(?:залишити\s+без|задовольнити))', t, re.I) if z.start() > len(t) * .5]
    rez = t[ms[-1].end():][:3000] if ms else t[-1200:]
    return dict(doc_id=m['doc_id'], case=m['cause_num'], date=m['adjudication_date'][:10], cat=m['category_name'] or '', sud=(sud(a[2]) if a else '') or sud(h), akt=a[1].split()[0].lower() if a else '',
                d2=data(x[1]) if x else '', out=rezultat_vs(rez), rezoliutyvna=rez[:400])


def _vs(z):
    m, teka, nazva = z
    p = os.path.join(teka, f"{m['doc_id']}.txt")
    if not os.path.exists(p):
        return 'немає'
    with open(p, encoding='utf-8', errors='replace') as f:
        return rozbir_vs(f.read(), m, nazva)


def cmd_kasatsiia(a):
    dok = [r for f in a.vkhid for r in zk.chytaty_tsv(f) if str(r['status']) != '0' and str(r['judgment_code']) == '2']
    with Pool(a.jobs) as p:
        z = list(p.imap(_vs, [(r, a.dir, a.nazva) for r in dok], 50))
    rr = {}
    for x in (x for x in z if isinstance(x, dict)):
        rr.setdefault((x['case'], x['date'], x['d2']), x)              # дві публікації однієї постанови — один рядок
    rr = [x for x in rr.values() if x['out'] != 'додаткова']
    zapysaty(a.out + '.tsv', rr, 'doc_id case date sud akt d2 out cat rezoliutyvna'.split())
    o = [f'# Касація на акти апеляційного суду «{a.nazva}…»: {len(rr)} постанов', '', f"Без тексту: {sum(x == 'немає' for x in z)}; результат не визначено: {sum(x['out'] == 'не визначено' for x in rr)}. Рішення й ухвали разом, повторні публікації вилучено.", '',
         '| Суд першої інстанції | Постанов | ' + ' | '.join(VYDY) + ' |', '|---' * (len(VYDY) + 2) + '|']
    for s, n in [('усі', len(rr))] + Counter(x['sud'] or 'не визначено' for x in rr).most_common():
        if n >= MIN_SPRAV:
            c = Counter(x['out'] for x in rr if s == 'усі' or (x['sud'] or 'не визначено') == s)
            o.append(f'| {s} | {n} | ' + ' | '.join(f'{c[v]} ({ch(100 * c[v] / n)} %)' for v in VYDY) + ' |')
    vyvid(a.out, o)


# ---------- дані й запис ----------
def cmd_dani(a):
    vid, do = dt.date.fromisoformat(a.vid), dt.date.fromisoformat(a.do) if a.do else dt.date.today()
    if do < vid:
        sys.exit('--do раніше за --vid')
    os.makedirs(a.teka, exist_ok=True)
    out, vid_ukhv = os.path.join(a.teka, 'meta.tsv'), vid - dt.timedelta(zk.ZAPAS_DNIV)
    zk.zapusk(['meta', '--court', a.apel, '--kind', '4', '--form', '2', '--years', f'{vid_ukhv.year}-{do.year}', '--from', vid_ukhv.isoformat(), '--to', do.isoformat(), '--include-removed', '--out', out])
    rr = [r for r in zk.chytaty_tsv(out) if vid.isoformat() <= (r.get('date_publ') or r['receipt_date'])[:10] <= do.isoformat()]
    if not rr:
        sys.exit('ЖОДНОЇ постанови за період: перевірити дати, код суду й доступність даних.')
    v = os.path.join(a.teka, 'vybirka.tsv')
    zapysaty(v, rr, list(rr[0]))
    zk.zapusk(['texts', '--in', v, '--dir', os.path.join(a.teka, 'texts')])
    print(f"Постанов, оприлюднених {vid:%d.%m.%Y}–{do:%d.%m.%Y}: {len(rr)}. Далі — rozmitka --in {v} --dir {os.path.join(a.teka, 'texts')}. Застереження вибірки — у {out}.pidsumok.json.")


def zapysaty(shliakh, rr, polia):
    with open(shliakh, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=polia, delimiter='\t', extrasaction='ignore')
        w.writeheader()
        w.writerows(rr)


def vyvid(out, o):
    z = '\n'.join(o) + f'\n\napeliatsiia_kolehii.py {VERSIIA}, {dt.date.today():%d.%m.%Y}\n'
    with open(out + '.md', 'w', encoding='utf-8') as f:
        f.write(z)
    print(z)


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--version', action='version', version=VERSIIA)
    s = a.add_subparsers(dest='komanda', required=True)
    vsi = {n: s.add_parser(n) for n in ('dani', 'rozmitka', 'porivniannia', 'hrupy', 'pytannia', 'kasatsiia')}
    for n, p in vsi.items():
        if n != 'dani':
            p.add_argument('--in', dest='vkhid', nargs='+', required=True)
            p.add_argument('--out', required=True)
            p.add_argument('--jobs', type=int, default=os.cpu_count() or 1)
            p.add_argument('--dir', required=n in ('rozmitka', 'pytannia', 'kasatsiia'))
    d = vsi['dani']
    d.add_argument('--apel', default='4855')
    d.add_argument('--vid', required=True)
    d.add_argument('--do')
    d.add_argument('--teka', default='apeliatsiia_dani')
    vsi['rozmitka'].add_argument('--suddi', help='прізвища суддів через кому, якщо в короткій вибірці вони не були доповідачами')
    for n in ('porivniannia', 'hrupy'):
        vsi[n].add_argument('--akt', default='рішення', choices=['рішення', 'ухвала', 'додаткове'])
    vsi['porivniannia'].add_argument('--likvidovani', default='640,826')
    vsi['porivniannia'].add_argument('--min-kol', type=int, default=100)
    vsi['hrupy'].add_argument('--klastery', type=int, default=0)
    vsi['pytannia'].add_argument('--tablytsia', required=True)
    vsi['pytannia'].add_argument('--vid')
    vsi['pytannia'].add_argument('--pokazaty', type=int, default=8)
    vsi['kasatsiia'].add_argument('--nazva', default='Шост')
    x = a.parse_args(argv)
    if x.komanda == 'rozmitka' and len(x.vkhid) > 1:
        a.error('rozmitka приймає одну вибірку')
    globals()['cmd_' + x.komanda](x)


if __name__ == '__main__':
    main()
