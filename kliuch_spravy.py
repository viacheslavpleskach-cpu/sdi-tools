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
"""
import csv
import io
import re

VERSIIA = '1.4.0'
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
        bez = re.sub(r'[()]', ' ', s)               # «Вовк (С. В.)»: ініціали є лише в дужках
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
    if len(slova[0]) == 1:                                       # «С. В. Вовк»
        return dovhi[-1]
    if len(slova) > 3 and slova[2].lower() in ('огли', 'кизи'):  # «Різван Ахмед огли Ахмедов»
        return 3
    if len(slova) > 2 and PO_BATKOVI.search(slova[1]):           # «Сергій Володимирович Вовк»
        return 2
    if len(slova) == 2 and len(slova[1]) > 2 and slova[1].isupper() and not slova[0].isupper():
        return 1                                                 # «Анжеліка БАБИЧ»; «Вовк СВ» — ініціали
    return 0                                                     # «Вовк С. В.», «Вовк Сергій Володимирович»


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
