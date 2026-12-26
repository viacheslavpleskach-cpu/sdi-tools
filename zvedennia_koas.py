#!/usr/bin/env python3
"""zvedennia_koas.py — добір матеріалу для щомісячного зведення «КОАС: що змінилося для судді». Версія 1.1 (26.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 459, 471 (аналіз КОАС, напрями 13 і 17). До того добірник був текстом у промті запланованого
завдання, і помилки в номері акта (713-2017-п замість 713-2021-п) ніщо не показувало.

  python3 -I zvedennia_koas.py vidbir --vid 2026-12-01 --do 2026-12-31 --zapusk 2027-01-09 [--teka .] [--npa …] [--lpd …]
        --vid і --do — перший і останній день місяця, --zapusk — день запуску. У теці мають бути ap/vybirka.tsv і ap/r.tsv
        (apeliatsiia_kolehii.py dani, rozmitka), kas/vybirka.tsv і kas/kas.tsv (kasatsiia_ukhvaly.py; apeliatsiia_kolehii.py kasatsiia)
  python3 -I zvedennia_koas.py akty [--npa …]
        лише перевірка переліку актів AKTY за архівом НПА
  python3 -I zvedennia_koas.py dokazy [--teka .] [--sud Київський]
        чого бракувало суду першої інстанції: за ap/r.tsv і ap/texts, лише рішення, скасовані чи змінені в апеляції (№ 471)

Що дає vidbir (файли — у --teka):
  sk_vs.tsv      акти КОАС, які ВС скасував чи змінив;
  sk_inshi.tsv, sk_masovi.tsv — скасовані чи змінені в апеляції, без повторних публікацій: масові — рішення у пенсійних справах
                 і справах звільнених зі служби, решта — інші (усі три — рядки вибірки, придатні для motyvy_vytiah.py);
  normy.txt      редакції актів AKTY, що набрали чинності від --vid до --zapusk («чинна») або наберуть за 60 днів після запуску;
                 «НЕ ПІДТВЕРДЖЕНО» — архів перевіряв акт не пізніше ніж --do; «БЕЗ ТЕКСТУ» — тексту редакції ще немає;
                 останні рядки — акти, яких немає в архіві, і помилки переліку;
  pozytsii.txt   нові й змінені позиції бази lpd за її журналом змін від --vid до --zapusk: КАС або публічні галузі.

Що дає dokazy: dokazy.tsv — рядок на ознаку (справа, дата, посилання, речення мотивів) і кількості в консолі. Ознаки: «апеляція витребувала
докази» — суд апеляційної інстанції сам витребував документи чи пояснення (не справу із суду); «передчасність» — у мотивах обговорено,
чи не передчасна вимога; «передчасність: суд помилився» — апеляція не погодилася, що вимога передчасна. Для порівняння — BAZA: 2 176
рішень КОАС за 02.01.2025–22.12.2026. Перевірено на цій вибірці: усі 63 речення про витребування прочитано, хибних немає;
передчасність — 38 правильних із 40 випадкових. Пропуски не вимірювали. «Суд помилився» — лише кандидат (вручну підтверджено 21 із 30).

Перевірка переліку актів. Кожен номер AKTY має бути в архіві НПА, у черзі perelik_aktiv.csv або серед підстав у картках архіву, а назва
в архіві чи черзі — містити назване біля номера слово. Інакше — рядок «ПОМИЛКА ПЕРЕЛІКУ» і код виходу 1 (файли все одно записано).
«Згадано» — номер підтверджено лише як підставу в картці іншого акта, назви не звірено.

Коди виходу: 0 — усе зроблено; 1 — помилка в переліку актів; 2 — бракує вхідних даних або хибні дати.
Межі. Добір, а не аналіз: що змінилося в нормі чи позиції, встановлюють за текстом. Скасування визначено автоматично (розмітка
apeliatsiia_kolehii.py). Для іншого окружного суду — --sud з назвою, як у стовпці sud розмітки.
"""
import argparse, csv, datetime as dt, glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from motyvy_vytiah import publikatsii  # noqa: E402
from zaholovky_akta import pochatok_rez, pochatok_vstan  # noqa: E402

VERSIIA = '1.1'
DNIV_NAPERED = 60
MASOVI = ('осіб, звільнених з публічної служби', 'загальнообов', 'громадян, які постраждали', 'осіб, звільнених з військової служби')

# номер на zakon.rada.gov.ua → слово, яке має бути в назві акта (перевіряє perevirka_aktiv)
AKTY = {
    '2747-15': 'адміністративного судочинства', '1058-15': 'державне пенсійне страхування', '2262-12': 'звільнених з військової служби',
    '796-12': 'Чорнобильської', '2011-12': 'захист військовослужбовців', '2232-12': 'військову службу', '3543-12': 'мобілізаційну',
    '3551-12': 'ветеранів війни', '875-12': 'осіб з інвалідністю', '1788-12': 'пенсійне забезпечення', '2136-20': 'трудових відносин',
    '889-19': 'державну службу', '580-19': 'Національну поліцію', '2337-19': 'Дисциплінарний статут', '322-08': 'законів про працю',
    '2755-17': 'Податковий кодекс', '4495-17': 'Митний кодекс', '2464-17': 'єдиного внеску', '2939-17': 'публічної інформації',
    '3038-17': 'містобудівної', '808-20': 'оборонні закупівлі', '922-19': 'публічні закупівлі', '3671-17': 'біженців',
    '5403-17': 'цивільного захисту', '1404-19': 'виконавче провадження', '3674-17': 'судовий збір', '4695-20': 'Державний бюджет',
    '3668-17': 'пенсійної системи',
    '45-2008-п': 'перерахунку пенсій', '100-95-п': 'середньої заробітної плати', '103-2018-п': 'перерахунок пенсій',
    '118-2022-п': 'індексацію пенсій', '119-2022-п': '№ 393', '168-2022-п': 'виплат військовослужбовцям', '168-2023-п': 'індексацію',
    '185-2024-п': 'індексацію', '209-2025-п': 'індексацію', '236-2026-п': 'індексацію', '332-2022-п': 'внутрішньо переміщеним',
    '393-92-п': 'вислуги років', '413-2013-п': 'сімейних обставин', '481-2023-п': 'скасування підпункту 1 пункту 3',
    '560-2024-п': 'призову громадян', '704-2017-п': 'грошове забезпечення військовослужбовців', '713-2021-п': 'додатковий соціальний захист',
    '821-2025-п': 'видатків на виплату пенсій', '988-2015-п': 'грошове забезпечення поліцейських', '1046-2026-п': 'пенсій',
    '1-2025-п': 'виплати пенсій', '1778-2025-п': 'виплати пенсій', '1039-2019-п': 'дисциплінарного провадження',
    '1042-2019-п': 'доведення інформації', '1078-2003-п': 'індексації грошових доходів', '1165-2019-п': 'зупинення реєстрації',
    '1246-2010-п': 'реєстру податкових накладних',
    'z0745-18': 'грошового забезпечення', 'z1109-08': 'військово-лікарську', 'z1245-19': 'податкових накладних',
}


class Nemaie(Exception):
    """Бракує вхідного файла чи стовпця."""


def chyt(shliakh, *treba):
    if not os.path.isfile(shliakh):
        raise Nemaie(f'немає файла {shliakh}')
    with open(shliakh, encoding='utf-8-sig', newline='') as f:
        r = csv.DictReader(f, delimiter='\t')
        brak = [x for x in treba if x not in (r.fieldnames or [])]
        if brak:
            raise Nemaie(f'{shliakh}: немає стовпців {", ".join(brak)}')
        return list(r), r.fieldnames


def pysh(shliakh, riadky, pole):
    with open(shliakh, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=pole, delimiter='\t')
        w.writeheader()
        w.writerows(riadky)
    print(os.path.basename(shliakh), len(riadky))


def iso(data):
    """«ДД.ММ.РРРР» → «РРРР-ММ-ДД»; умовна дата чи порожнє поле → ''."""
    try:
        return dt.datetime.strptime((data or '').strip(), '%d.%m.%Y').date().isoformat()
    except ValueError:
        return ''


# ---------------------------------------------------------------- скасування
def bez_povtoriv(rozmitka, sud):
    """Одна постанова на «справа + дата оскарженого акта + вид акта»: лишається довша публікація."""
    b = {}
    for x in rozmitka:
        if x['sud'] != sud:
            continue
        k = (x['case'], x['d1'], x['akt'])
        if k not in b or int(x['len']) > int(b[k]['len']):
            b[k] = x
    return list(b.values())


def riadky_vybirky(vybrani, vybirka, de):
    za_id = {x['doc_id']: x for x in vybirka}
    brak = [x['doc_id'] for x in vybrani if x['doc_id'] not in za_id]
    if brak:
        raise Nemaie(f'{de}: розмітка не від цієї вибірки, немає doc_id {", ".join(brak[:3])} (усього {len(brak)})')
    return [za_id[x['doc_id']] for x in vybrani]


def skasuvannia(teka, sud):
    p = lambda *x: os.path.join(teka, *x)
    v, pole = chyt(p('ap', 'vybirka.tsv'), 'doc_id')
    r, _ = chyt(p('ap', 'r.tsv'), 'doc_id', 'sud', 'case', 'd1', 'akt', 'len', 'out', 'cat')
    vk, pole_k = chyt(p('kas', 'vybirka.tsv'), 'doc_id')
    k, _ = chyt(p('kas', 'kas.tsv'), 'doc_id', 'sud', 'out')
    b = bez_povtoriv(r, sud)
    sk = [x for x in b if not x['out'].startswith('без змін')]
    masovi = [x for x in sk if x['akt'] == 'рішення' and x['cat'].startswith(MASOVI)]
    id_m = {x['doc_id'] for x in masovi}
    inshi = [x for x in sk if x['doc_id'] not in id_m]
    kv = [x for x in k if x['sud'] == sud and x['out'] != 'без змін']
    rez = [('sk_masovi.tsv', riadky_vybirky(masovi, v, 'ap'), pole), ('sk_inshi.tsv', riadky_vybirky(inshi, v, 'ap'), pole),
           ('sk_vs.tsv', riadky_vybirky(kv, vk, 'kas'), pole_k)]
    for nazva, riadky, stovp in rez:
        pysh(p(nazva), riadky, stovp)
    if not b:
        print(f'УВАГА: у ap/r.tsv немає жодного акта суду «{sud}» — перевірити --sud і період')
    for a in ('рішення', 'ухвала', 'додаткове'):
        print(f"апеляція щодо суду «{sud}», {a}: переглянуто {sum(x['akt'] == a for x in b)}, скасовано чи змінено {sum(x['akt'] == a for x in sk)}")


# ---------------------------------------------------------------- чого бракувало суду першої інстанції (№ 471)
# частки серед 2 176 рішень КОАС, скасованих чи змінених 02.01.2025–22.12.2026 (цей самий код)
BAZA = {'апеляція витребувала докази': 63, 'передчасність': 267, 'передчасність: суд помилився': 30}
BAZA_USOHO = 2176
RECHENNIA = re.compile(r'(?<=[.;])\s+(?=[А-ЯІЇЄҐ«])')
PEREDCHASNO = re.compile(
    r"(?:вимог\w*|захист\w*|перерахун\w*|компенсаці\w*|виріш\w+)[^.;]{0,260}(?:передчасн\w*|на\s+майбутн\w*)"
    r"|(?:передчасн\w*|на\s+майбутн\w*)[^.;]{0,200}вимог\w*|ймовірно\s+будуть\s+порушен|потенційно\s+можлив\w+\s+у\s+майбутн"
    r"|спор\w*,\s+який\s+наразі\s+не\s+виник|право\s+на\s+(?:таку\s+)?компенсацію[^.;]{0,80}ще\s+не\s+виник"
    r"|право\s+на\s+звернення\s+до\s+суду[^.;]{0,30}ще\s+не|звернувся[^.;]{0,60}тобто\s+передчасно"
    r"|про\s+стягнення\s+податкового\s+боргу\s+є\s+передчасн|дійшов\s+передчасного\s+висновку\s+(?:в\s+частині|щодо\s+наявності\s+підстав\s+для)\s+зобов'язання", re.I)
NE_PEREDCHASNO = re.compile(
    r"не\s+створює\s+нових\s+соціальних|поважними\s+причин|порушив?\w*\s+норм\w*[^.]{0,60}передчасн|дійшо\w+\s+(?:до\s+)?передчасн\w+\s+висновк\w+\s+про"
    r"|передчасн\w+\s+та\s+необґрунтован\w+\s+виснов|неналежн\w+\s+відповідач|належного\s+відповідача", re.I)
KHYBNO = re.compile(
    r"(?:помилков\w+|неправильн\w+|не\s+погодж\w+|не\s+може\s+погод\w+|безпідставн\w+)[^.]{0,220}передчасн"
    r"|передчасн\w*[^.]{0,220}(?:є\s+помилков|є\s+неправильн|не\s+відповіда|помилков\w+)|не\s+(?:є|можуть\s+вважатися)\s+передчасн", re.I)
CHUZHE = re.compile(r"^(?:\d[\d.]*\s*)?(?:Відповідно|Згідно|Частин|Статт)|апелянт|(?:в|у)\s+апеляційній\s+скарзі|у\s+відзив|Верховн\w+\s+Суд\w*\s+(?:у|в)\s+(?:постанові|рішенні)", re.I)
# апеляція сама витребувала докази (а не справу чи її матеріали із суду)
VYTR = re.compile(r"витребува(?:но|в|ла|ли|ні|ний|ної|них|не|ну|ння)(?![а-яіїєґ])", re.I)
APEL = re.compile(
    r"ухвал\w*[^.;]{0,60}апеляційн\w+[^;]{0,300}?витребува(?:но|ла|в|ні|ння)|витребува(?:но|ні|ла|в)[^.;]{0,120}ухвал\w*[^.;]{0,40}апеляційн"
    r"|суд(?:ом)?\s+апеляційної\s+інстанції[^;]{0,120}витребува(?:но|в|ні)|колегі(?:я|єю)\s+суддів[^;]{0,120}витребува(?:ла|но|ні)"
    r"|(?:на\s+виконання|у\s+відповідь\s+на)[^.;]{0,60}(?:вимог\w*\s+)?ухвал\w*[^;]{0,120}(?:апеляційн|протокол)[^;]{0,120}витребува|(?:на\s+виконання)[^.;]{0,60}ухвал\w*\s+(?:суду\s+)?апеляційн[^;]{0,200}витребува|протокольн\w+\s+ухвал\w*[^;]{0,120}витребува", re.I)
NE_VYTR = re.compile(
    r"витребува\w+\s+(?:з\s+[^.;]{0,60}суд\w*[^.;]{0,30})?(?:(?:матеріал\w*|дан\w+)\s+)?(?:адміністративн\w+\s+|цивільн\w+\s+)?справ[уиа]?(?![а-яіїєґ])(?!\s+про\s+дисципл)"
    r"|витребува\w+[^;]{0,160}матеріал\w*\s+(?:адміністративн\w+\s+)?справ[иу](?!\s+про)|матеріал\w*\s+справи[^.;]{0,40}витребува"
    r"|(?:відмов|без\s+задоволення|не\s+підляга|підстав\w*\s+для|питання|обов'яз\w+|повноважен\w+)[^.;]{0,120}витребуванн|витребуванн[^.;]{0,160}(?:відмов|без\s+задоволення|не\s+підляга|є\s+обов)"
    r"|не\s+(?:було\s+)?витребува|окружн\w+\s+адміністративн\w+\s+суд\w*[^;]{0,80}витребува|суд\w*\s+першої\s+інстанції[^.;]{0,120}витребува", re.I)


def abzatsy_motyviv(t):
    t = re.sub(r"[’`ʼ]", "'", t.replace('\xa0', ' '))
    v, r = pochatok_vstan(t), pochatok_rez(t)
    a, b = v[1] if v else 0, r[0] if r else len(t)
    if b <= a:
        b = len(t)
    return [re.sub(r'\s+', ' ', p).strip() for p in t[a:b].split('\n') if len(p.strip()) > 50]


def znaity_peredchasnist(ps):
    """→ (суд помилився?, речення) або None. Перша третина мотивів — виклад справи — не читається."""
    z = None
    for j, p in enumerate(ps):
        if j < len(ps) * .35 or CHUZHE.search(p[:220]):
            continue
        for s in RECHENNIA.split(p):
            if PEREDCHASNO.search(s) and not NE_PEREDCHASNO.search(s):
                k = bool(KHYBNO.search(s))
                if z is None or (k and not z[0]):
                    z = (k, s)
    return z


def znaity_vytrebuvannia(ps):
    for p in ps:
        if CHUZHE.match(p):
            continue
        for s in RECHENNIA.split(p):
            if len(s) < 1500 and VYTR.search(s) and APEL.search(s) and not NE_VYTR.search(s):
                return s
    return None


def k_dokazy(a):
    p = lambda *x: os.path.join(a.teka, *x)
    r, _ = chyt(p('ap', 'r.tsv'), 'doc_id', 'sud', 'case', 'd1', 'akt', 'len', 'out')
    pub = publikatsii(p('ap', 'texts'))
    sk = [x for x in bez_povtoriv(r, a.sud) if x['akt'] == 'рішення' and not x['out'].startswith('без змін')]
    out, bez_t, skor = [], [], []
    for x in sorted(sk, key=lambda x: x['doc_id']):
        f = p('ap', 'texts', x['doc_id'] + '.txt')
        if not os.path.isfile(f):
            bez_t.append(x['doc_id'])
            continue
        if pub.get(x['doc_id'], '').startswith('скорочена'):
            skor.append(x['doc_id'])
            continue
        with open(f, encoding='utf-8', errors='replace') as h:
            ps = abzatsy_motyviv(h.read())
        ozn = []
        s = znaity_vytrebuvannia(ps)
        if s:
            ozn.append(('апеляція витребувала докази', s))
        z = znaity_peredchasnist(ps)
        if z:
            ozn.append(('передчасність: суд помилився' if z[0] else 'передчасність', z[1]))
        out += [{'oznaka': o, 'case': x['case'], 'date': x.get('date') or '', 'cat': x.get('cat') or '', 'doc_id': x['doc_id'],
                 'posylannia': 'https://reyestr.court.gov.ua/Review/' + x['doc_id'], 'rechennia': t[:700]} for o, t in ozn]
    pysh(p('dokazy.tsv'), sorted(out, key=lambda x: (x['oznaka'], x['case'])),
         ['oznaka', 'case', 'date', 'cat', 'doc_id', 'posylannia', 'rechennia'])
    n = len(sk) - len(bez_t) - len(skor)
    print(f'рішення суду «{a.sud}», скасовані чи змінені: {len(sk)}, прочитано: {n}'
          + (f'; без тексту: {len(bez_t)}' if bez_t else '') + (f'; скорочені публікації: {len(skor)}' if skor else ''))
    if not sk:
        print(f'УВАГА: у ap/r.tsv немає скасованих рішень суду «{a.sud}» — перевірити --sud і період')
        return 0
    for o in BAZA:
        k = sum(y['oznaka'] == o or (o == 'передчасність' and y['oznaka'].startswith(o)) for y in out)
        print(f"{o}: {k}" + (f" ({100 * k / n:.1f} %)".replace('.', ',') if n else '')
              + f"; за 2025–2026 роки — {BAZA[o]} із {BAZA_USOHO} ({100 * BAZA[o] / BAZA_USOHO:.1f} %)".replace('.', ','))
    return 0


# ---------------------------------------------------------------- норми
def kartky(npa):
    fayly = sorted(glob.glob(os.path.join(glob.escape(npa), 'akty', '*', 'kartka.json')))
    if not fayly:
        raise Nemaie(f'немає карток архіву НПА в {npa} (склонувати npa-redaktsii або вказати --npa)')
    rez = {}
    for f in fayly:
        with open(f, encoding='utf-8') as h:
            d = json.load(h)
        rez[d['nreg']] = d
    return rez


def perevirka_aktiv(npa, karty, akty=None):
    """→ (стани, помилки). Стан: «в архіві» | «у черзі» | «згадано»."""
    akty = AKTY if akty is None else akty
    cherha, f = {}, os.path.join(npa, 'perelik_aktiv.csv')
    if os.path.isfile(f):
        with open(f, encoding='utf-8-sig', newline='') as h:
            cherha = {r['nreg']: r['nazva'] for r in csv.DictReader(h, delimiter=';')}
    pidstavy = {s for d in karty.values() for r in d.get('redaktsii', []) + d.get('podii', []) for s in r.get('pidstava_nreg') or []}
    stany, pomylky = {}, []
    rivn = lambda s: ' '.join(s.replace('’', "'").replace('ʼ', "'").lower().split())
    for n, slovo in akty.items():
        nazva = karty[n]['nazva'] if n in karty else cherha.get(n)
        if nazva is None:
            if n in pidstavy:
                stany[n] = 'згадано'
            else:
                pomylky.append(f'{n}: немає ні в архіві НПА, ні в черзі, ні серед підстав — перевірити номер')
            continue
        stany[n] = 'в архіві' if n in karty else 'у черзі'
        if rivn(slovo) not in rivn(nazva):
            pomylky.append(f'{n}: у назві немає «{slovo}» — це інший акт: {nazva[:90]}')
    return stany, pomylky


def normy(karty, perevireno, vid, do, zapusk, akty=None):
    akty = AKTY if akty is None else akty
    mezha = (dt.date.fromisoformat(zapusk) + dt.timedelta(DNIV_NAPERED)).isoformat()
    out = []
    for n in akty:
        d = karty.get(n)
        if not d:
            continue
        ost = max(d.get('perevireno') or '', (perevireno.get(n) or {}).get('checked_at') or '')[:10]
        if ost <= do:
            out.append(('НЕ ПІДТВЕРДЖЕНО', ost, n, d['nazva'][:70], 'архів перевірено до кінця місяця', ''))
        for r in d['redaktsii']:
            i = iso(r.get('data'))
            if i and vid <= i <= mezha:
                out.append(('чинна' if i <= zapusk else 'набере чинності', i, n, d['nazva'][:70], r.get('opys') or '', '' if r.get('tekst') else 'БЕЗ ТЕКСТУ'))
    return sorted(out)


# ---------------------------------------------------------------- база lpd
def pozytsii(lpd, vid, zapusk):
    def jsonl(nazva):
        f = os.path.join(lpd, 'data', nazva)
        if not os.path.isfile(f):
            raise Nemaie(f'немає файла {f} (склонувати базу lpd або вказати --lpd)')
        with open(f, encoding='utf-8') as h:
            return {d['id']: d for d in map(json.loads, h)}
    poz = jsonl('pozytsii.jsonl')
    klas = {**jsonl('klasyfikatsiia.jsonl'), **jsonl('klasyfikatsiia_kolehii.jsonl')}
    bulo, out, daty = set(), [], []
    for f in sorted(glob.glob(os.path.join(glob.escape(lpd), 'zminy', '*.json'))):
        with open(f, encoding='utf-8') as h:
            z = json.load(h)
        daty.append(z['data'])
        if not vid <= z['data'] <= zapusk:
            continue
        for vyd in ('zmina_poznachky', 'novi', 'zmineni'):
            for i in z.get(vyd, []):
                if i in bulo or i not in poz:
                    continue
                d, h = poz[i], (klas.get(i) or {}).get('haluz') or []
                if d['sud'] == 'КАС' or any(x[0] == 'P' for x in h):
                    bulo.add(i)
                    out.append((d['riven'], vyd, str(i), d['riven_nazva'], d['sud'] or '', ','.join(h), d.get('poznachka') or '', d['nazva']))
    if not any(vid <= x <= zapusk for x in daty):
        print(f"УВАГА: у журналі змін lpd немає записів за період; останній — {max(daty, default='немає')}")
    return [x[1:] for x in sorted(out)]


# ---------------------------------------------------------------- команди
def zvit_aktiv(stany, pomylky):
    for s in ('в архіві', 'у черзі', 'згадано'):
        n = [k for k, v in stany.items() if v == s]
        print(f'акти, {s}: {len(n)}' + (f" ({' '.join(n)})" if n and s != 'в архіві' else ''))
    for x in pomylky:
        print('ПОМИЛКА ПЕРЕЛІКУ:', x)


def k_akty(a):
    stany, pomylky = perevirka_aktiv(a.npa, kartky(a.npa))
    zvit_aktiv(stany, pomylky)
    return 1 if pomylky else 0


def k_vidbir(a):
    if not a.vid <= a.do < a.zapusk:
        raise Nemaie('дати: має бути --vid ≤ --do < --zapusk')
    skasuvannia(a.teka, a.sud)
    karty = kartky(a.npa)
    f, perev = os.path.join(a.npa, 'dani', 'perevirka.json'), {}
    if os.path.isfile(f):
        with open(f, encoding='utf-8') as h:
            perev = json.load(h)
    stany, pomylky = perevirka_aktiv(a.npa, karty)
    n = normy(karty, perev, a.vid, a.do, a.zapusk)
    nemaie = [k for k in sorted(AKTY) if k not in karty]
    with open(os.path.join(a.teka, 'normy.txt'), 'w', encoding='utf-8') as h:
        h.write('\n'.join([' | '.join(x) for x in n] + ['немає в архіві: ' + ' '.join(nemaie)] + ['ПОМИЛКА ПЕРЕЛІКУ: ' + x for x in pomylky]) + '\n')
    print('normy.txt', len(n))
    zvit_aktiv(stany, pomylky)
    p = pozytsii(a.lpd, a.vid, a.zapusk)
    with open(os.path.join(a.teka, 'pozytsii.txt'), 'w', encoding='utf-8') as h:
        h.write('\n'.join(' | '.join(x) for x in p) + '\n')
    print('pozytsii.txt', len(p))
    return 1 if pomylky else 0


def data(s):
    try:
        return dt.date.fromisoformat(s).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f'дата «{s}»: потрібно РРРР-ММ-ДД')


def main(argv=None):
    p = argparse.ArgumentParser(description='Добір матеріалу для щомісячного зведення КОАС')
    p.add_argument('--version', action='version', version=VERSIIA)
    s = p.add_subparsers(dest='komanda', required=True)
    v = s.add_parser('vidbir', help='скасування, норми, позиції lpd за місяць')
    for k in ('--vid', '--do', '--zapusk'):
        v.add_argument(k, type=data, required=True)
    v.add_argument('--teka', default='.')
    v.add_argument('--sud', default='Київський')
    v.add_argument('--lpd', default='/home/claude/lpd')
    v.set_defaults(f=k_vidbir)
    k = s.add_parser('akty', help='перевірити перелік актів за архівом НПА')
    k.set_defaults(f=k_akty)
    d = s.add_parser('dokazy', help='докази, витребувані апеляцією, і передчасність вимог')
    d.add_argument('--teka', default='.')
    d.add_argument('--sud', default='Київський')
    d.set_defaults(f=k_dokazy)
    for x in (v, k):
        x.add_argument('--npa', default='/home/claude/npa-redaktsii')
    a = p.parse_args(argv)
    try:
        return a.f(a)
    except Nemaie as e:
        print('ЗУПИНКА:', e, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
