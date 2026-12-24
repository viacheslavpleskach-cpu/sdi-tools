"""Ключ справи — спільний для скриптів sdi-tools (ключ версії 2; незалежний аудит ЄДРСР № 10, рішення власника 20.12.2026).

Автор: В'ячеслав Плескач. Версія 1.0.0 (20.12.2026). Сам не запускається: його імпортують protokoly_poshuk.py,
protokoly_indeks.py, protokoly_portal.py, spisok_poshuk.py, ukhvaly_stan_sprav.py, stan_poshuk.py.

Ключ справи: без усіх пробільних символів (зокрема нерозривних і нульової ширини) і м'якого переносу, усі види тире
(‐ ‑ ‒ – — ― − ﹘ ﹣ －) → «-», нижній регістр, без кінцевого ЛІТЕРНОГО суфікса («757/28368/24–к» → «757/28368/24»);
цифровий хвіст — частина номера («10/б-711»). Ключ версії 1 (до 20.12.2026) тире не нормалізував: «123/1/24–к» і
«123/1/24-к» мали різні ключі, і справа з нестандартним тире випадала мовчки.

Ключ — такий самий, як у edrsr.py 4.5.0 (case_key, case_key_sql); рівність перевіряє tests/test_audyt_edrsr_raund3.py.
Зняття суфікса — для пошуку кандидатів, а не доказ, що це одна справа: різні суфікси під одним ключем ділить
`superechlyvi_sufiksy`. Покажчики, зібрані з ключем 1, до перебудови читаються за обома ключами (`kliuchi(…, v1=True)`).

1.1.0 (21.12.2026; «Можливості покращення» черги В аудиту ЄДРСР R3): kod_sudu — код суду для порівняння між джерелами:
ЄДРСР пише 4 знаки з нулями попереду («0115»), протоколи автоматизованого розподілу — без них («115»). Одна функція
для protokoly_poshuk.py (--court) і ukhvaly_stan_sprav.py (звірка суду протоколу з актами судді); у SQL — ltrim(…, '0').

1.2.0 (21.12.2026; після № 61): misce_prizvyshcha, prizvyshche — де прізвище в ПІБ. У протоколах ДСА 2026 р. порядок різний:
«Ім'я По батькові Прізвище» (≈73 %), «Прізвище І.Б.», «Прізвище Ім'я По батькові», «І.Б. Прізвище», «Ім'я ПРІЗВИЩЕ» (4 суди).
Одна функція для ukhvaly_stan_sprav.py, protokoly_poshuk.py і stroky_porivniannia.py; зразки — tests/zrazky_protokoliv.json.

1.3.0 (22.12.2026; реєстр пропозицій № 334): nomery_z_tekstu — номери справ із файла для --case-file; та сама функція, що в edrsr.py.

1.4.0 (23.12.2026; реєстр пропозицій № 344): pidhotuvaty_pib — нестандартні записи ПІБ (латинські літери-двійники, дефіс із пробілами,
лапка замість апострофа, подвоєні ініціали, друге прізвище в дужках); та сама функція, що в edrsr.py. slova_pib, prizvyshche — на її основі;
inshi_prizvyshcha — прізвища з дужок; defis_pib — поле складу для пошуку прізвища.

1.5.0 (24.12.2026; повний аудит 23.12.2026, № 1, 2, 5, 6): запит користувача — однаково в усіх скриптах. nomery_zapytu — номери справ
з --case («№ …», «справа № …», роздільник «;»), pidkazka_nomera — рік чотирма цифрами, номер провадження замість справи,
nomery_bez_zapysiv — номери, за якими нічого не знайдено; poriadok_dat — дата «з» пізніша за «до». osoba, zbig_osoby, sklad
перенесено з protokoly_poshuk.py; Suddia — фільтр --judge за особою, а не за підрядком («Вигаданко С.В.» = «Вигаданко Сергій Володимирович»).
"""
import csv
import io
import re

VERSIIA = '1.5.0'
KLIUCH_VERSIIA = 2
PROBILY = ''.join(chr(c) for c in range(0x3001) if chr(c).isspace()) + '\u200b\u2060\ufeff'
_PROBILY_RE = re.compile('[' + re.escape(PROBILY) + ']+')
PROBILY_SQL = r'[\s\x{0B}\x{1C}-\x{1F}\x{85}\pZ\x{200B}\x{2060}\x{FEFF}]+'
TYRE = '\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe58\ufe63\uff0d'
_TYRE_TR = {ord(c): '-' for c in TYRE}
_TYRE_TR[0xAD] = None
TYRE_SQL = r'[\x{2010}-\x{2015}\x{2212}\x{FE58}\x{FE63}\x{FF0D}]'
SUFIKS = r'-[^/0-9-]{1,4}$'
# літери-двійники (після lower()): латинська ↔ кирилична
DVIINYKY = dict(zip('aceiopxykmhtb', 'асеіорхукмнтв'))
DVIINYKY.update({v: k for k, v in DVIINYKY.items()})
MEZHA_DVIINYKIV = 64


def normalizuvaty(s):
    return _PROBILY_RE.sub('', s or '').translate(_TYRE_TR).lower()


def kliuch(s):
    """Ключ версії 2."""
    return re.sub(SUFIKS, '', normalizuvaty(s))


def kliuch_v1(s):
    """Ключ версії 1 (до 20.12.2026) — лише для читання покажчиків, зібраних раніше."""
    return re.sub(SUFIKS, '', _PROBILY_RE.sub('', s or '').lower())


def sufiks(s):
    """Літерний суфікс номера («к», «ц», «а», …); '' — немає."""
    m = re.search(r'-([^/0-9-]{1,4})$', normalizuvaty(s))
    return m.group(1) if m else ''


def sql(col):
    """Ключ версії 2 у SQL DuckDB (RE2) — той самий, що kliuch()."""
    return (f"regexp_replace(lower(regexp_replace(regexp_replace(regexp_replace(coalesce({col},''), '{PROBILY_SQL}', '', 'g'), "
            f"'\\x{{00AD}}', '', 'g'), '{TYRE_SQL}', '-', 'g')), '{SUFIKS}', '')")


def dviinyky(k, mezha=MEZHA_DVIINYKIV):
    """→ (усі написання ключа з літерами-двійниками, обрізано?). Понад mezha — як є, усі латинські, усі кириличні."""
    poz = [i for i, ch in enumerate(k) if ch in DVIINYKY]
    if not poz:
        return [k], False
    if 2 ** len(poz) > mezha:
        lat = ''.join(DVIINYKY[ch] if ch in DVIINYKY and ch >= 'а' else ch for ch in k)
        kyr = ''.join(DVIINYKY[ch] if ch in DVIINYKY and ch < 'а' else ch for ch in k)
        return list(dict.fromkeys([k, lat, kyr])), True
    out = []
    for m in range(2 ** len(poz)):
        z = list(k)
        for j, i in enumerate(poz):
            if m >> j & 1:
                z[i] = DVIINYKY[z[i]]
        out.append(''.join(z))
    return list(dict.fromkeys(out)), False


def kliuchi(nomery, v1=False, mezha=MEZHA_DVIINYKIV):
    """→ (ключі для пошуку: версії 2 з двійниками, з v1=True — і версії 1, попередження).
    nomery — рядок через кому або перелік; шаблони LIKE (% чи _) пропускаються."""
    if isinstance(nomery, str):
        nomery = nomery.split(',')
    res, uvagy = [], []
    for c in (x.strip() for x in nomery):
        if not c or '%' in c or '_' in c:
            continue
        for fn in ((kliuch, kliuch_v1) if v1 else (kliuch,)):
            ks, obr = dviinyky(fn(c), mezha)
            res += ks
            if obr and fn is kliuch:
                n = sum(ch in DVIINYKY for ch in fn(c))
                uvagy.append(f'номер «{c}» має {n} літер, що пишуться і латиницею, і кирилицею: перевірено лише {len(ks)} '
                             f'написання з {2 ** n} можливих — записи зі змішаним написанням можуть бути не знайдені')
    return list(dict.fromkeys(res)), uvagy


def superechlyvi_sufiksy(nomery):
    """Ключі, під якими є різні літерні суфікси («-к» і «-ц»): {ключ: [написання]}."""
    za_k = {}
    for n in nomery:
        za_k.setdefault(kliuch(n), set()).add(n)
    return {k: sorted(v) for k, v in za_k.items() if len({sufiks(x) for x in v} - {''}) > 1}


def kod_sudu(v):
    """1.1.0: «0115», «115», « 115 » → «115»; «0» і «000» → «0»; порожнє чи None → ''."""
    v = str(v if v is not None else '').strip()
    return v.lstrip('0') or ('0' if v else '')


PO_BATKOVI = re.compile(r'.(?:ич|лліч|івна|ївна|ічна|овна|евна)$', re.I)


APOS = str.maketrans({'’': "'", 'ʼ': "'", '`': "'", '‘': "'", 'ё': 'е'})
_L = r'[^\W\d_]'                                  # будь-яка літера
_LAPKA_V_PRIZV = re.compile(rf'(?<={_L})["«»“”„](?={_L})')                       # «Кут»я» — апостроф
_DEFIS_PIB = re.compile(rf'(?<={_L}{{2}})\s*[-‐‑‒–—−]\s*(?={_L}{{2}})')            # «Ватажок - Сташинська»
_PRYMITKA_PIB = re.compile(r'зв[іi]льн|декр|перевед|судд|\d', re.I)              # «(звільнений)», «(2)» — не прізвище
_LAT_PIB = str.maketrans('ABCEHIKMOPTXYaceikmoptxy', 'АВСЕНІКМОРТХУасеікмортху')   # «Васильєва Л.I.»: латинська I
_TSYFRA_INITSIAL = {'0': 'О', '3': 'З', '1': 'І'}                              # «Савін 0.І.»


def pidhotuvaty_pib(s):
    """Запис ПІБ → ([слова й ініціали], [інші прізвища малими]). 4.8.8: нестандартні записи реєстру — «Пироженко (С.А.) С. А.»,
    «Скользнєва(Швидка) Н. Г.» (друге прізвище — окремо), «Ватажок - Сташинська», «Собко В.М. В. М.», «Л.I.» з латинською I,
    «0.І.», лапка замість апострофа, примітки «(звільнений)», «*». 4.8.9: та сама функція, рядок у рядок, — в edrsr.py (edrsr-tool)
    і kliuch_spravy.py (sdi-tools); рівність перевіряє tests/test_pib.py у sdi-tools. Змінювати в обох."""
    s = _LAPKA_V_PRIZV.sub("'", (s or '').translate(APOS).translate(_LAT_PIB))
    inshi = []

    def duzhky(m):
        if not _PRYMITKA_PIB.search(m[1]):
            inshi.extend([t.lower() for t in re.split(r'[\s.,]+', m[1]) if len(t) > 2 and t.replace("'", '').replace('-', '').isalpha()][:1])
        return ' '
    bez = re.sub(r'\(([^()]*)\)', duzhky, s)
    if '(' in s and not inshi and len(re.findall(rf'{_L}+', bez)) == 1 and not _PRYMITKA_PIB.search(s):
        bez = re.sub(r'[()]', ' ', s)               # «Вигадько (С. В.)»: ініціали є лише в дужках
    bez = _DEFIS_PIB.sub('-', re.sub(r'-?\s*не обирати', ' ', bez))
    slova = [_TSYFRA_INITSIAL.get(t) or re.sub(r"[^\w'-]|_", '', t) for t in re.split(r'[\s.,]+', bez)]
    slova = [t for t in slova if re.search(_L, t)]
    inits = [i for i, t in enumerate(slova) if len(t) == 1]
    if len(inits) == 4 and [slova[i].lower() for i in inits[:2]] == [slova[i].lower() for i in inits[2:]]:
        slova = [t for i, t in enumerate(slova) if i not in inits[2:]]      # «В.М. В. М.»
    return slova, inshi


def slova_pib(s):
    """ПІБ → слова й ініціали без крапок, ком і дужок: «Валентина Дмитрівна Пироженко (В.Д.)» → 3 слова."""
    return pidhotuvaty_pib(s)[0]


def inshi_prizvyshcha(s):
    """Прізвища з дужок, малими: «Скользнєва(Швидка) Н. Г.» → ['швидка']."""
    return pidhotuvaty_pib(s)[1]


def defis_pib(pole):
    """Поле складу суду малими, апостроф — «'», дефіс — без пробілів: щоб знайти прізвище «Ватажок-Сташинська» в «Ватажок - Сташинська»."""
    return _DEFIS_PIB.sub('-', (pole or '').translate(APOS)).lower()


def misce_prizvyshcha(slova):
    """Номер слова-прізвища (від 0) у списку slova_pib(); None — прізвища немає (порожньо або самі ініціали)."""
    dovhi = [i for i, t in enumerate(slova) if len(t) > 1]
    if not dovhi:
        return None
    if len(slova[0]) == 1:                                       # «С. В. Вигадько»
        return dovhi[-1]
    if len(slova) > 3 and slova[2].lower() in ('огли', 'кизи'):  # «Різван Ахмед огли Ахмедов»
        return 3
    if len(slova) > 2 and PO_BATKOVI.search(slova[1]):           # «Сергій Володимирович Вигадько»
        return 2
    if len(slova) == 2 and len(slova[1]) > 2 and slova[1].isupper() and not slova[0].isupper():
        return 1                                                 # «Анжеліка БАБИЧ»; «Вигадько СВ» — ініціали
    return 0                                                     # «Вигадько С. В.», «Вигадько Сергій Володимирович»


def prizvyshche(s):
    """Прізвище з ПІБ у будь-якому порядку; «ТКАЧЕНКО» → «Ткаченко»; '' — немає."""
    slova = slova_pib(s)
    i = misce_prizvyshcha(slova)
    if i is None:
        return ''
    return '-'.join(x[:1] + x[1:].lower() for x in slova[i].split('-')) if slova[i].isupper() else slova[i]


KOLONKY_SPRAVY = ('case_number', 'cause_num', 'номер справи', '№ справи', 'nomer_spravy', 'sprava', 'справа', 'case')


def nomery_z_tekstu(tekst):
    """Номери справ із тексту файла → (номери без повторів, заголовки таблиці без колонки з номерами справ або None).
    Файл — таблиця TSV/CSV з колонкою номера справи (KOLONKY_SPRAVY; регістр байдужий) чи без неї (тоді перша колонка), або
    перелік: по номеру в рядку чи кілька через кому, «;», табуляцію, пробіл. Лапки й «справа №» — не частина номера.
    Та сама функція, рядок у рядок, — в edrsr.py (edrsr-tool) і kliuch_spravy.py (sdi-tools); рівність перевіряє
    tests/test_fail_sprav.py у sdi-tools. Змінювати в обох."""
    rjadky = [r for r in tekst.splitlines() if r.strip()]
    if not rjadky:
        return [], None
    persh, bez_kolonky = rjadky[0], None
    rozd = '\t' if '\t' in persh else ';' if ';' in persh else ',' if ',' in persh and not re.search(r'\d\s*/\s*\d', persh) else None
    if rozd:
        csv.field_size_limit(1 << 30)
        lapky = csv.QUOTE_NONE if tekst.count('"') % 2 else csv.QUOTE_MINIMAL      # непарна лапка — просто знак, а не початок поля
        tabl = [r for r in csv.reader(io.StringIO(tekst, newline=''), delimiter=rozd, quoting=lapky) if any(c.strip() for c in r)]
        shapka = [h.strip().lower() for h in tabl[0]]
        kol = next((shapka.index(h) for h in KOLONKY_SPRAVY if h in shapka), None)
        persha = [c for c in tabl[0] if c.strip()]
        if kol is None and len(persha) > 1 and all(re.search(r'\d\s*[/-]', c) and '/' in c for c in persha):
            vals = [c for r in tabl for c in r]                     # перелік номерів, а не таблиця
        else:
            dani = tabl[1:] if kol is not None or not re.search(r'\d', ' '.join(tabl[0])) else tabl
            vals = [r[kol or 0] for r in dani if len(r) > (kol or 0)]
            bez_kolonky = None if kol is not None else [h.strip() for h in tabl[0]]
    else:
        vals = [v for r in rjadky for v in re.split('[,;]', r)]
    nomery = []
    for v in vals:
        v = re.sub(r'^[\s"«“„]*(?:справ[аиу]\b)?\s*№?\s*', '', v, flags=re.I)
        kilka = len(re.findall(r'(?<![\d/])\d+/\d+/\d{2}(?!\d)', v)) > 1            # «757/1/24-к 757/2/24» — два номери
        nomery += [x.strip('"«»“”„()') for x in re.split(r'[\s,;№]+', v)] if kilka else [v.strip(' \t"«»“”„')]
    return list(dict.fromkeys(x for x in nomery if re.search(r'\d', x))), bez_kolonky


# ---------------------------------------------------------------- 1.5.0: запит користувача (повний аудит 23.12.2026, № 1, 2, 5, 6)
PREFIKS_NOMERA = re.compile(r'^[\s"\'«“„(]*(?:у\s+)?(?:номери?\s+)?(?:судов\w+\s+)?(?:справ\w*(?=[\s№:]))?[\s№:]*', re.I)


def nomery_zapytu(zapyt):
    """Аргумент --case → (номери без повторів, попередження). Роздільники — кома, «;», розрив рядка; «№», «справа №» і лапки —
    не частина номера; два номери через пробіл — два номери. Шаблони з % лишаються. Невідомий формат не відкидається:
    «990SCGC/16/25», «1-кп-2223/24», «10/б-711» — законні номери. Частина без цифр — не номер: про неї попередження."""
    nomery, uvahy = [], []
    for x in re.split(r'[,;\n\r\t]+', zapyt or ''):
        v = PREFIKS_NOMERA.sub('', x).strip(' \t"\'«»“”„()')
        if not v:
            if x.strip():
                uvahy.append(f'«{x.strip()}» — не номер справи: пропущено')
        elif not re.search(r'\d', v):
            uvahy.append(f'«{v}» — не номер справи (немає цифр): пропущено')
        elif len(re.findall(r'(?<![\d/])\d+/\d+/\d{2}(?!\d)', v)) > 1:            # «757/1/24-к 757/2/24» — два номери
            nomery += [t for t in re.split(r'[\s№]+', v) if re.search(r'\d', t)]
        else:
            nomery.append(v)
    return list(dict.fromkeys(nomery)), uvahy


def pidkazka_nomera(nomer):
    """Чому за номером могло нічого не знайтися: рік чотирма цифрами чи номер провадження; '' — підказки немає."""
    n = re.sub(r'\s+', '', nomer or '').lower()
    m = re.fullmatch(r'(\d+/\d+)/20(\d\d)(-[^/\d-]{1,4})?', n)
    if m:
        return f'рік у номері справи пишуть двома цифрами: «{m[1]}/{m[2]}{m[3] or ""}»'
    if re.fullmatch(r'(?:\d{1,2}(?:-?[а-яіїєґa-z]{1,4})?|[а-яіїєґa-z])/\d+/\d+/(?:20)?\d\d(?:-[^/\d-]{1,4})?', n):
        return 'схоже на номер провадження, а не справи (номер справи — без «1-кс/», «2/», «22-ц/» на початку; він може бути зовсім іншим)'
    return ''


def nomery_bez_zapysiv(zapytani, znaideni):
    """[(номер, підказка)] — номери запиту (без шаблонів), яких немає серед знайдених; порівняння — за ключем із літерами-двійниками."""
    ye = {kliuch(z) for z in znaideni}
    out = []
    for n in zapytani:
        if '%' in n or '_' in n or any(k in ye for k in dviinyky(kliuch(n))[0]):
            continue
        out.append((n, pidkazka_nomera(n)))
    return out


def uvahy_bez_zapysiv(zapytani, znaideni, shcho='записів', maks=20):
    """Готові попередження про номери без жодного запису: у запиті з кількома справами така справа не випадає мовчки."""
    bez = nomery_bez_zapysiv(zapytani, znaideni)
    out = [f'за номером «{n}» {shcho} не знайдено: {p}' for n, p in bez if p]
    prosti = [n for n, p in bez if not p]
    if prosti:
        out.append(f'{shcho} не знайдено за номером: ' + ', '.join(prosti[:maks]) + (f' … (усього {len(prosti)})' if len(prosti) > maks else ''))
    return out


def poriadok_dat(vid, do):
    """Дати РРРР-ММ-ДД (або date) → (з, до, попередження). Переставлені дати повертаються на місце з попередженням, як у npa.py."""
    if vid and do and vid > do:
        return do, vid, f'дата «з» ({vid}) пізніша за дату «до» ({do}): шукаю за період {do} – {vid}'
    return vid, do, ''


# ПІБ судді: перенесено з protokoly_poshuk.py 2.1.0–2.7.6 без змін
ROLI = re.compile(r"(?i)(?:^|[,;]\s*)((?:головуючий|суддя|слідчий|член|запасний)[^,;:]{0,60}?)\s*:\s*")


def osoba(tekst):
    """ПІБ → (прізвище, [компоненти: (буква, повне слово або '')]) або None, якщо прізвища немає.
    «Коваль І.П.», «Коваль Іван Петрович», «І.П. Коваль», «Коваль ІП» (ініціали великими без крапок)."""
    toks = slova_pib(tekst)                                # 2.7.6: «Овсеп"ян», «Ватажок - Сташинська»
    misce = misce_prizvyshcha(toks)                       # 2.5.1: порядок слів — спільна функція
    komp = []
    for i, t in enumerate(toks):
        if len(t) == 1 or (i > 0 and i != misce and len(t) <= 3 and t.isupper() and t.isalpha() and len(toks) <= 3):
            komp += [(c.lower(), '') for c in t]          # ініціал(и)
        else:
            komp.append((t[0].lower(), t.lower()))
    if misce is None:
        return None
    pr = misce if misce else next((i for i, (_, w) in enumerate(komp) if w), None)
    if pr is None:
        return None
    return komp[pr][1], [c for i, c in enumerate(komp) if i != pr]


def zbig_osoby(zapyt, imia):
    """Рівень збігу особи з полем: 'точний', 'скорочений', 'неповний' або None (інше прізвище чи суперечність)."""
    q, v = osoba(zapyt), osoba(imia)
    if not q or not v or q[0] != v[0] and q[0] not in inshi_prizvyshcha(imia) and v[0] not in inshi_prizvyshcha(zapyt):
        return None
    riven = 'точний'
    for i in range(max(len(q[1]), len(v[1]))):
        a = q[1][i] if i < len(q[1]) else None
        b = v[1][i] if i < len(v[1]) else None
        if a is None or b is None:
            riven = 'неповний'
            continue
        if a[0] != b[0] or (a[1] and b[1] and a[1] != b[1]):
            return None                                   # суперечливі ініціали чи ім'я
        if bool(a[1]) != bool(b[1]) and riven == 'точний':
            riven = 'скорочений'
    if not q[1] or not v[1]:
        riven = 'неповний'
    return riven


def sklad(pole):
    """Поле складу → [(роль малими, ПІБ)] або None, якщо ролей не розпізнано."""
    pole = pole or ''
    ms = list(ROLI.finditer(pole))
    if not ms:
        return None
    return [(m.group(1).strip().lower(), pole[m.end():ms[i + 1].start() if i + 1 < len(ms) else len(pole)].strip(' ,;'))
            for i, m in enumerate(ms)]


class Suddia:
    """Фільтр --judge за особою: «Вигаданко С.В.», «Вигаданко С. В.», «С.В. Вигаданко», «Вигаданко Сергій Володимирович» — той самий суддя; лише
    прізвище — усі особи з таким прізвищем (не частина іншого прізвища: «Невигаданко» — ні). Кілька записів ПІБ — через «;»."""
    RIVNI = {'точний': 3, 'скорочений': 2, 'неповний': 1}

    def __init__(self, zapyt):
        self.zapyt = zapyt or ''
        self.zapysy = [z.strip() for z in self.zapyt.split(';') if z.strip()]
        self.osoby = [osoba(z) for z in self.zapysy]
        if not self.zapysy or any(not o or len(o[0]) < 2 for o in self.osoby):
            raise ValueError(f'--judge «{self.zapyt}»: немає прізвища (потрібно «Прізвище І.Б.», повне ПІБ або прізвище повністю)')
        self._kesh, self.zbihy, self.podibni = {}, {}, {}

    def riven(self, pole):
        """Поле з одним чи кількома суддями (з ролями чи без) → рівень збігу або None."""
        if pole in self._kesh:
            return self._kesh[pole]
        naikr = None
        for imia in ([i for _, i in sklad(pole) or []] or re.split(r'[,;]', pole or '')):
            for z, o in zip(self.zapysy, self.osoby):
                r = zbig_osoby(z, imia)
                if r:
                    self.zbihy[' '.join(imia.split())] = r
                    if naikr is None or self.RIVNI[r] > self.RIVNI[naikr]:
                        naikr = r
                elif imia and o[0] in defis_pib(imia):
                    self.podibni[' '.join(imia.split())] = 1
        self._kesh[pole] = naikr
        return naikr

    def uvahy_sudy(self, sudy):
        """Записи з кількох судів: у відкритих даних суддю записано без ідентифікатора, тож це можуть бути тезки."""
        sudy = sorted({x for x in sudy if x})
        return [f'записи судді «{self.zapyt}» — з {len(sudy)} судів, можливі тезки (уточнити судом): ' + '; '.join(sudy[:6])
                + (' …' if len(sudy) > 6 else '')] if len(sudy) > 1 else []

    def uvahy(self):
        """Попередження: записи, що збіглися неповно; тезки за самим прізвищем; якщо збігу немає — подібні записи."""
        out = []
        if not self.zbihy:
            if self.podibni:
                out.append(f'суддю «{self.zapyt}» не знайдено; подібні записи: ' + '; '.join(sorted(self.podibni)[:8])
                           + (' …' if len(self.podibni) > 8 else ''))
            return out
        lyshe = [z for z, o in zip(self.zapysy, self.osoby) if not o[1]]
        if lyshe:
            out.append(f'--judge «{"; ".join(lyshe)}» — лише прізвище: можливі тезки; записи, що збіглися: '
                       + '; '.join(sorted(self.zbihy)[:10]) + (' …' if len(self.zbihy) > 10 else ''))
        else:
            nep = sorted(i for i, r in self.zbihy.items() if r == 'неповний')
            if nep:
                out.append('неповний збіг ПІБ — перевірити, чи це той самий суддя: ' + '; '.join(nep[:8]) + (' …' if len(nep) > 8 else ''))
        return out
