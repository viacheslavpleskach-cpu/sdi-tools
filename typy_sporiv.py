#!/usr/bin/env python3
"""typy_sporiv.py — типи пенсійних і соціальних спорів в адмінсудах: частки у вибірці рішень і перегляд в апеляції. Версія 1.3 (26.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 400 (КОАС, напрям 4 «Пенсії, соціальний захист, чорнобильці»). Категорія справи в реєстрі
ненадійна, тому тип визначається за текстом вимог. Три команди:

  python3 -I typy_sporiv.py vybirka --in rishennia.tsv --n 1700 --seed 20261225 --out vyb.tsv [--krim poperednia.tsv]
  python3 -I typy_sporiv.py typy --in vyb.tsv --dir teksty [--out typy]
  python3 -I typy_sporiv.py perehliad --in postanovy.tsv --dir teksty_ap [--persha "Київськ\\w+ окружн"] [--out perehliad]

  vybirka    випадкова вибірка рядків із вибірки edrsr_vybirka.py meta (той самий --seed — ті самі рядки); --krim — не брати ці документи
  typy       тип кожного рішення, результат, частка типу з похибкою (95 %); далі потрібні тексти: edrsr_vybirka.py texts --in vyb.tsv --dir teksty
  perehliad  постанови апеляції щодо рішень (не ухвал): без змін чи скасовано / змінено, за типами. Повторні публікації зведено за ключем
             «справа + дата оскарженого рішення»; --persha — лише справи цього суду першої інстанції (вираз шукається в шапці постанови)
Результат: <out>.tsv (документ — тип — результат), <out>.md (таблиця) і та сама таблиця в консолі.

Як визначається тип. За ПЕРШОЮ вимогою позову: справа з кількома вимогами рахується один раз. Якщо перша вимога типу не показує,
беруться решта вимог і резолютивна частина. Документ без тексту чи поза пенсіями й соціальним захистом до часток не входить; їх кількість названо.
Поза напрямом: податки, митниця, мобілізація, грошове забезпечення діючих військових і одноразова допомога військовим за загибель чи поранення.

Точність (ручна звірка вимог, 25.12.2026, рішення КОАС за 2026 рік): правила виправлено за двома вибірками (1 700 і 400 рішень) і перевірено на
третій, 220 рішень: із 136 справ напряму тип визначено правильно у 132–133 (97 %), серед 84 інших пропущених справ напряму немає. Тип і результат визначено за ключовими словами: для висновку про окрему справу
відкрити текст. Частка скасувань — це частка серед ПЕРЕГЛЯНУТИХ рішень, а не всіх ухвалених; для типів, де переглянуто менш як 30 рішень,
вона не порівнюється (позначка «мало»). Правила складено за рішеннями КОАС 2025–2026 років: нові постанови КМУ чи нові формули позовів
потребують нових правил, тож перед повторним використанням прочитати 100 випадкових документів і групу «інше».
"""
import argparse, collections, csv, math, os, random, re, sys

VERSIIA = '1.3'
MIN_PEREHLIAD = 30
MISIATSI = {m: i for i, m in enumerate('січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня'.split(), 1)}

NAZVY = {
    'В3': 'Доплата 2000 грн (постанова № 713)',
    'В1а': 'Видати довідку: прожитковий мінімум на 1 січня',
    'В1б': 'Видати довідку: складові 2018–2019 років',
    'В1в': 'Видати довідку: інше',
    'В2а': 'Перерахунок за довідкою: прожитковий мінімум на 1 січня',
    'В2б': 'Перерахунок за довідкою: складові 2018–2019 років',
    'В2в': 'Перерахунок за довідкою: інше',
    'В4': 'Індексація пенсій військових (№ 118, 168, 185, 209)',
    'В5': 'Відсоток грошового забезпечення',
    'В7': 'Призначення пенсії за вислугою років',
    'М1': 'Обмеження пенсії максимальним розміром',
    'М2': 'Понижувальні коефіцієнти 2025–2026 років',
    'Ч1': 'Чорнобильці, ст. 54: пенсія не нижче 6, 8 чи 10 мінімальних',
    'Ч2': 'Чорнобильці, ст. 56: 1 % заробітку за рік понад стаж',
    'Ч3': 'Чорнобильці, ст. 55: зниження пенсійного віку',
    'Ч4': 'Чорнобильці, ст. 39: доплата за проживання',
    'Ч5': "Чорнобильці, ст. 59: п'ятикратна мінімальна зарплата",
    'Ч9': 'Чорнобильці: інше',
    'Ц1': 'Цивільні пенсії: індексація, показник середньої зарплати',
    'Ц2': 'Стаж і призначення пенсії',
    'Ц3': 'Пенсія держслужбовця',
    'Ц4': 'Компенсація втрати доходів',
    'Ц5': 'Пенсія прокурора',
    'С1': 'Довічне утримання судді',
    'С2': 'Разова допомога ветеранам',
    'С3': 'Допомога ВПО',
    'П1': 'Повернення збору 1 % з купівлі нерухомості',
    'П2': 'Стягнення з підприємств витрат на пільгові пенсії',
    'П3': 'Санкції Фонду соціального захисту осіб з інвалідністю',
    'І1': 'Пенсія: інше',
    'І2': 'Соціальний захист: інше',
    'І3': 'Додаткове рішення (витрати)',
}


def je(vyraz, tekst):
    return bool(re.search(vyraz, tekst, re.I | re.S))


def norm(t):
    t = t.replace('\xa0', ' ').translate(str.maketrans({'’': "'", '`': "'", 'ʼ': "'", '–': '-', '—': '-'}))
    return re.sub(r'[ \t]+', ' ', t)


# ---------- частини тексту ----------
REZ = re.compile(r'\n\s*(?:суд\s*)?(?:(?:в\s*и\s*р\s*і\s*ш|у\s*х\s*в\s*а\s*л)\s*и\s*(?:в\s*:?|л\s*[аи]\s*:))', re.I)      # 1.3: і «ВИРІШИЛА:»
REZ_AP = re.compile(r'п\s*о\s*с\s*т\s*а\s*н\s*о\s*в\s*и\s*(?:в|л\s*а|л\s*и)\s*:|у\s*х\s*в\s*а\s*л\s*и\s*(?:в|л\s*а|л\s*и)\s*:', re.I)
POCHATOK = re.compile(r'(?:в якому|в якій|у якому|у якій|з позовом|позовні вимоги|просить|просив|просила|звернувся|звернулася|звернулась)', re.I)
# постанова апеляції: прохання апелянта — не вимога позову
PROKHANNIA_APEL = re.compile(r"(?:просить|просив|просила|просять|прохає)[^;]{0,260}?(?:скасувати|змінити)\s+(?:\w+\s+){0,3}(?:рішення|судов)\w*.{0,400}?(?:відмовити|задовольнити|постанову|розгляд)\w*[^.]{0,200}\.", re.I | re.S)
KINETS = re.compile(r'обґрунтов|обгрунтов|мотивов|Ухвалою|аргументу|На думку позивача|Позивач вважа|Позивач зазнача|Представник відповідача|Відповідач ')
VYMOHA = re.compile(r"[Вв]изнати (?:прот\s?иправн|незаконн|неправомірн|дії|бездіяльн|такими)|[Зз]обов.{0,2}язати|[Сс]касувати|вимога позивача")


def rozdilyty(t):
    """(текст до резолютивної частини, резолютивна частина)."""
    ms = list(REZ.finditer(t))
    return (t[:ms[-1].start()], t[ms[-1].end():]) if ms else (t, t[-2500:])


def chastyny(t):
    """(вимоги, резолютивна частина без кінцівки, ширший фрагмент довкола вимог, увесь текст до резолютивної частини)."""
    do_rez, rez = rozdilyty(t)
    m = POCHATOK.search(do_rez)
    s = m.start() if m else 0
    v = do_rez[s:s + 9000]
    k = KINETS.search(v[60:])
    v = v[:k.start() + 60 if k else 2500][:5000]
    rez = re.split(r'(?:Рішення (?:суду )?набирає|Апеляційна скарга|Рішення може бути)', rez)[0][:6000]
    return v, rez, do_rez[max(0, s - 700):s + 9000], do_rez


def persha_vymoha(v):
    """(перша вимога разом із початком другої, лише перша вимога)."""
    m = VYMOHA.search(v)
    k = v[m.start():] if m else v
    k1 = k[:520]
    # перша вимога закінчується там, де починається наступна «визнати / зобов'язати»
    n = re.search(r"[;.\n-]\s*(?:\d[.)]\s*)?(?:[Зз]обов.{0,2}язати|[Вв]изнати)", k1[25:])
    return k1, k1[:n.start() + 25] if n else k1


# ---------- ознаки ----------
CHOR = r'чорнобил|796[- ]?(?:XII|ХІІ|XІІ|ХII|12)|радіоактивн|ЧАЕС'
DOV = r'довід(?:к|ок)'
ZA_DOVIDKOIU = r'(?:на підставі|згідно|відповідно до|з урахуванням|врахуванням|за|зазначен\w+ у|вказан\w+ у)[^|;]{0,80}(?:оновлен\w+ |нов\w+ )?' + DOV
VYDATY = (r'(?:виготов|підготув|підготов|склас|складен|складан|видат|видач|надан|надат|ненадан|надіслан|надіслат|направл|направит|оформ|'
          r'оновлен\w+ довідк|(?:не)?вида\w+)')
PONYZH = (r'понижу|знижувальн|коефіцієнт\w* зменшенн|зменшувальн\w+ коефіцієнт|обмежу\w+ коефіцієнт|коефіцієнт\w*[^|]{0,120}(?:стат\w+ 46|ст\. ?46|№ ?1\b|03\.01\.2025|3 січня 2025|1778|30\.12\.2025)'
          r'|постанов\w+[^|]{0,60}(?:03\.01\.2025|03 січня 2025|3 січня 2025|№ ?1778)')
MAKSYMUM = (r'максимальн\w+(?: \w+)? розмір|граничн\w+ розмір|десят\w+ прожитков|10 прожитков|обмежен\w+[^|]{0,60}(?:максимальн|граничн|десят)|без обмежен'
            r'|обмеженн\w+ (?:пенсії|її|розмір)')
VIDSOTOK = (r'(?:\d\d ?%|\d\d відсотк|відсотк\w+)[^|]{0,60}(?:грошов\w+ забезпеч|ГЗ)|грошов\w+ забезпеч\w+[^|]{0,60}\d\d ?%'
            r'|основн\w+ розмір\w* пенсії[^|]{0,60}(?:\d\d ?%|відсот)')
ZMENSH_VIDSOTKA = (r'(?:зменшенн|зниженн|заниженн)\w*[^;|]{0,140}(?:(?:з|із) \d\d ?(?:%|відсот\w+)[^;|]{0,25} )?(?:до|на) \d\d ?(?:%|відсот)')
VIDMOVA_VYDATY = (r'(?:відмов\w+|не\w*|зменшенн\w+)[^;]{0,60}(?:підготув|підготов|виготов|склад|склас|надан|надат|оформ|видач|видат|направ|надісл|внес)[^;]{0,220}' + DOV)
N713 = r'№ ?713|2 ?000(?:,00)? ?грн|14\.07\.2021'
POKAZNYK = r'показник\w* (?:середньої )?заробітн|середньої заробітн\w+ плат\w+ (?:\(доходу\) )?в Україні'
INDEKS = r'№ ?(?:118|168|185|209)\b|індексаці'
NE_NAPRIAM_KAT = r'акцизн|подат|єдиного внеску|цивільного захисту$|мобілізац|митн'
NE_NAPRIAM_VYM = r"податков\w+ повідомленн|податков\w+[ -]повідомлень|постанов\w+[^;]{0,120}(?:державн\w+ виконав|приватн\w+ виконав|примусового виконання)|запит\w* (?:на|про) (?:отримання |надання |публічн\w+ )?інформаці"


def data_slovom(x):
    return re.sub(r'(\d\d?) (' + '|'.join(MISIATSI) + r') (20\d\d)', lambda m: f'{int(m[1]):02d}.{MISIATSI[m[2]]:02d}.{m[3]}', x)


def period_dovidky(v, rez, chy_vydaty):
    """а — прожитковий мінімум на 1 січня 2020 року й пізніше; б — складові 2018–2019 років; в — не визначено."""
    d = data_slovom(v[:900])
    novi = re.search(r'(?:станом на|з|на) 01\.0[12]\.202\d', d)
    stari = re.search(r'(?:з|із|станом на|починаючи з) (?:05\.03\.2019|01\.04\.2019|01\.12\.2019|01\.01\.2018|01\.03\.2018)|станом на листопад 2019', d)
    if stari and (not novi or (not chy_vydaty and stari.start() < novi.start())):
        return 'б'
    x = data_slovom(v + ' ' + rez[:2500])
    roky = set(re.findall(r'станом на (?:дату )?\d\d\.\d\d\.(20\d\d)', x))
    roky |= set(re.findall(r'(?:з|із|починаючи з|на|с) (?:01|1)\.(?:01|02|03)\.(20\d\d)', x)) | set(re.findall(r'з (?:лютого|січня) (20\d\d)', x))
    roky |= set(re.findall(r'(20\d\d),? ?(?:20\d\d)? ?р\.р', x))
    if je(r'18\.06\.2025|01\.07\.2025|липня 2025', x):
        roky.add('2025')
    if any(r >= '2020' for r in roky):
        return 'а'
    if je(r'05\.03\.2019|01\.04\.2019|11\.2019|12\.2019|листопад\w* 2019|01\.01\.2018|01\.03\.2018|квітня 2019|грудня 2019|з січня 2018|додаткових видів грошового забезпечення', x):
        return 'б'
    return 'а' if je(r'прожитков\w+ мінімум\w*[^|]{0,100}(?:202\d|на 1 січня|1762)', v + ' || ' + rez[:4000]) else 'в'


def u_napriami(kategoriia, v, x):
    if je(NE_NAPRIAM_KAT, kategoriia):
        return False
    pensiia = je(r'пенсі|Пенсійн|довічн\w+ грошов', x)
    sots = je(r'соціальн\w+ (?:захист|політик|полі|підтримк|та ветеран|послуг|страхув)|соціальної та|Нацсоцслужб|осіб з інвалідніст|експертн\w+ команд|МСЕК'
              r'|медико-соціальн|внутрішньо переміщен|чорнобил|постраждал\w+ внаслідок|учасник\w* бойових дій|постійн\w+ сторонн|житлов\w+ субсиді'
              r'|статус\w* (?:особи|учасник|постраждал|члена)', x)
    if je(r'(?:до|щодо) військової частини', v[:400]) and not pensiia:
        return False
    return pensiia or sots


def typ_sporu(tekst, kategoriia='', apeliatsiia=False):
    """Код типу (ключ NAZVY) або None, якщо справа поза напрямом. apeliatsiia — текст постанови апеляції."""
    t = norm(tekst)
    if apeliatsiia:
        t = PROKHANNIA_APEL.sub(' ', t)
    v, rez, shyrshe, do_rez = chastyny(t)
    x = v + ' || ' + rez
    if not u_napriami(kategoriia, v, x):
        return None
    k1, k0 = persha_vymoha(v)
    pfu = je(r'Пенсійн\w+ фонд|ПФУ', shyrshe[:3000] + x)
    if je(NE_NAPRIAM_VYM, k0) and not je(r'пенсі(?:ї|ю|я|й|єю)\b', k0):
        return None
    if 'додаткового рішення' in kategoriia or je(r'^\W*(?:Заяв\w+|Клопотанн\w+)[^.]{0,200}(?:додатков|судов\w+ витрат)', rez):
        return 'І3'

    # 1. предмети, які видно за власними словами незалежно від черги вимог
    chor = je(CHOR, x)
    if chor and je(r'1 ?% (?:від )?заробітку|один відсоток заробітку|(?:ст\.?|статт\w+) ?56\b', x):
        return 'Ч2'
    if je(r'відшкодуван\w+ (?:фактичних )?витрат\w* (?:\w+ ){0,3}(?:на )?виплат|(?:відшкодуванн|понесених)[^|]{0,120}(?:пільгов|доставк)|виплату (?:та|і) доставку', x) \
            and je(r'стягн|заборгован', x):
        return 'П2'
    if je(r'адміністративно[- ]?господарськ\w+ санкці', x):
        return 'П3'
    if je(r'одноразов\w+ грошов\w+ допомог', x) and je(r'Міністерств\w+ оборони|військов\w+ частин', v[:900]) and not je(r'пенсі(?:ї|ю|я|й|єю)\b', k0):
        return None
    if chor:
        kod = _chornobyl(k1, x, v)
        if kod:
            return kod
    if je(r'суддівськ\w+ винагород|судд\w+ (?:у|в) відставц', re.sub(r'щомісячн\w+ довічн\w+ грошов\w+ утриманн\w+ суддям у відставці\), призначен', '', v)):   # назва Порядку № 821
        return 'С1'

    # 2. перша вимога
    kod = _za_pershoiu(k0, k1, v, x, rez, pfu, shyrshe)
    if kod:
        return kod
    if not chor and je(r'збор\w+[^|]{0,120}(?:нерухом|житл)|придбан\w+ житл\w+ вперше|повернен\w+[^|]{0,90}збор', do_rez[:6000]) and je(r'повернен|поверну|поданн', x):
        return 'П1'

    # 3. решта вимог і резолютивна частина
    return _za_reshtoiu(v, x, do_rez, pfu)


def _chornobyl(k1, x, v):
    if je(r"п.ятикратн\w+ розмір\w* мінімальн\w+ заробітн", k1):
        return 'Ч5'
    if je(r'мінімальн\w+ пенс\w+ за віком|(?:ст\.?|статт\w+) ?54\b|1210|1-[рp] ?\((?:ІІ|II)\)|230/96', x):
        return 'М2' if je(PONYZH, x) else 'Ч1'
    if je(r'(?:ст\.?|статт\w+) ?55\b|(?:зменшенн|зниженн)\w+ (?:пенсійного )?віку', x):
        return 'Ч3'
    if je(r'(?:ст\.?|статт\w+) ?39\b|непрацююч\w+ пенсіонер', x):
        return 'Ч4'
    if je(r'(?:ст\.?|статт\w+) ?5[01]\b|додатков\w+ пенсі', x):
        return 'Ч1'
    if je(r'посвідченн|статус\w* (?:особи|учасник|потерп)|оздоровленн|харчуванн', x):
        return 'Ч9'
    if je(PONYZH, x):
        return 'М2'
    if je(MAKSYMUM, x):
        return 'М1'
    return 'В5' if je(r'ст(?:атт\w+|\.) ?13', x) and je('2262|грошов', x) else 'Ч9'


def _za_pershoiu(k0, k1, v, x, rez, pfu, shyrshe):
    hz = je(r'грошов\w+ забезпеч|704|2262', x) or (pfu and je(r'(?:на підставі|згідно)[^;]{0,60}' + DOV, k1) and not je(r'заробітн|призначенн\w+ пенсі', k1))
    m_dov, m_max = re.search(DOV, k0, re.I), re.search(r'обмеженн\w+[^;|]{0,60}(?:максимальн|граничн|десят)|максимальн\w+ розмір|розмірі десят\w+ прожитков', k0, re.I)
    if je(r'внутрішньо переміщен|переміщен\w+ особ', v[:900]) and je('допомог', v):
        return 'С3'
    if je(ZMENSH_VIDSOTKA, k0):
        return 'В5'
    if je(PONYZH, k0):
        return 'М2'
    if m_max and not je(N713, k0[:m_max.start()]) and (not m_dov or m_max.start() < m_dov.start()):
        # «відмова виплатити пенсію без обмеження … з урахуванням індексації» — спір про індексацію (або про довідку), а не про обмеження
        bez = je(r'без\s+(?:\w+\s+)?$', k0[:m_max.start()])
        if not bez or not (m_dov or je(INDEKS, k0)):
            return 'М1'
        if not m_dov:
            return 'В4'
    if je(N713, k1) and not je(r'на підставі (?:\w+ ){0,3}' + DOV, k1) and (je(N713, k0) or not je(INDEKS, k0)):
        return 'В3'
    if je(r"(?:шести|восьми|десяти|\b6|\b8|\b10)[^.;]{0,16} мінімальн\w+ пенс\w+ за віком", k1) and not je(r'травня|разов', k1):
        return 'Ч1'
    if hz:
        vidpovidach_pfu = je(r"(?:дії|бездіяльність|відмов\w+|рішення|зобов.{0,2}язати)[^,;-]{0,40}(?:Г\w+ управлінн\w+ (?:Пенсійн|ПФ)|ГУ ПФ|Пенсійн\w+ фонд|пенсійного органу)", k1)
        za_dov = je(r'на підставі[^;]{0,60}' + DOV + r'|(?:згідно|відповідно до)[^;]{0,40}' + DOV + r'|за ' + DOV + r'|довідк\w* .{0,200}(?:№|N) ?\S*\d', k1)
        ne_pererakhuvav = je(r'не (?:здійсн|прове)\w+ (?:\w+ ){0,3}перерахун\w+ (?:\w+ ){0,3}пенсі\w+[^.;]{0,80}' + DOV, v)
        vydaty = je(VYDATY + r'[^;]{0,220}' + DOV + '|' + DOV + r'[^;]{0,120}' + VYDATY, k1)
        if je(VIDMOVA_VYDATY, k0) and not ne_pererakhuvav and not je(r'(?:на підставі|згідно)[^;]{0,60}' + DOV, k0):
            return 'В1' + period_dovidky(v, rez, True)
        if je(DOV, k1) and vydaty and not za_dov and not ne_pererakhuvav:
            return 'В1' + period_dovidky(v, rez, True)
        if je(DOV, k1) and not vidpovidach_pfu and not ne_pererakhuvav and not je(r'(?:на підставі|згідно)[^;]{0,60}' + DOV, k1) and not je(r'перерах\w+[^;]{0,120}пенсі[юї]', k0):
            return 'В1' + period_dovidky(v, rez, True)
        if not vidpovidach_pfu and je(r'перерах\w+ розміру грошового забезпечення', k0) and je(DOV, x):
            return 'В1' + period_dovidky(v, rez, True)
        if je(DOV, k1) and (za_dov or ne_pererakhuvav or vidpovidach_pfu):
            return 'В2' + period_dovidky(v, rez, False)
        if not vidpovidach_pfu and je(VYDATY + r'[^|]{0,200}' + DOV, x) and je(DOV + r'[^|]{0,160}(?:грошов\w+ забезпеч|для перерахунку|для обчисленн)', x) \
                and not je(r'перерах\w+[^|;]{0,260}' + ZA_DOVIDKOIU, x):
            return 'В1' + period_dovidky(v, rez, True)
    return None


def _za_reshtoiu(v, x, do_rez, pfu):
    pens = je('пенс', x)
    viisk = je(r'2262|військов\w+ служб|грошов\w+ забезпеч', x)
    if je(r'5 травня|Дня Незалежності|щорічн\w+ разов\w+', x):
        return 'С2'
    if je(r'втрат\w+ (?:частини )?(?:доход|час)', x) and je('компенсаці', x):
        return 'Ц4'
    if je(PONYZH, x):
        return 'М2'
    if je(POKAZNYK, x) or je(r'(?:ст\.?|статт\w+) ?42\b[^|]{0,60}загальнообов', x):
        return 'В4' if je('2262', x) and not je('1058|середньої заробітн', x) else 'Ц1'
    if je(ZA_DOVIDKOIU, x) and pfu and viisk:
        return 'В2' + period_dovidky(v, x.split(' || ', 1)[1], False)
    if je(r'№ ?713|2 ?000(?:,00)? ?(?:грн|\()|доплат\w+[^|]{0,60}2000', x):
        return 'В3'
    if je(INDEKS, x) and pens:
        return 'В4' if viisk or je(r'грошов\w+ забезпеч|2262', do_rez[:9000]) else 'Ц1'
    if je(VIDSOTOK, x):
        return 'В5'
    if je(r'прокур|1697|1789', x) and pens:
        return 'Ц5'
    if je(MAKSYMUM, x) and pens:
        return 'М1'
    if pens:
        if je(r'призначи\w* |призначенн\w+ (?:\w+ ){0,3}пенсі|відмов\w+ (?:у|в) призначенн|стаж|трудов\w+ книж', x):
            return 'В7' if je(r'2262|вислуг\w+ років.{0,100}(?:військ|393)|календарн', x) else 'Ц2'
        return 'Ц3' if je(r'держав\w+ служб|3723|889-VIII', x) else 'І1'
    return 'І2'


PRYPYS = re.compile(r"(?:^|[.;:]\s*)(?:\d+\s*[.)]\s*)?(?:визнати\s+(?:протиправн|незаконн|недійсн|нечинн)|зобов.{0,2}язати|стягнути|скасувати|поновити)", re.I)


VIDMOVA_VYMOH = re.compile(r"(?:позов|вимог)[^.;]{0,200}?\bвідмовити|\bвідмовити[^.;]{0,120}?(?:позов|вимог)", re.I)
VYTRATY = re.compile(r"витрат|судов\w+\s+зб[оі]р|правнич|правов\w+\s+допомог", re.I)


def prypys_pislia(h):
    """Чи є в тексті припис на користь позивача, крім розподілу судових витрат."""
    return any(not VYTRATY.search(re.split(r'[;]|\.\s', h[m.start() + 1:] + '. ', maxsplit=1)[0]) for m in PRYPYS.finditer(h))


def rezultat(rez):
    h = rez[:700]
    if je(r'задовольнити частково|частково задовольнити|задоволити частково|частково\.', h):
        return 'частково'
    m = re.search(r'відмовити|відмова(?!\w)', h[:350], re.I)
    v = VIDMOVA_VYMOH.search(h)                  # 1.2 (другий раунд, № 9): одну вимогу відхилено, іншу задоволено — порядок не важить
    if v and je(r'задовольнити|задоволити', h[:v.start()] + ' ' + h[v.end():]):
        return 'частково'
    if m and not je('задовольнити', h[:350]):
        if PRYPYS.search(h[:m.start()]):         # 1.1 (зовнішній аудит, № 9): до відмови є припис на користь позивача
            return 'частково' if je(r'(?:решт|інш\w+\s+частин)[^.;]{0,120}відмов|відмов[^.;]{0,120}(?:решт|інш\w+\s+частин)', h) else 'не визначено'
        return 'не визначено' if prypys_pislia(h[m.end():]) else 'відмовлено'       # після відмови є припис — вирішує людина
    if je(r'задоволь|задовіль|задоволити', h):
        return 'задоволено'
    return 'без розгляду' if je('без розгляду', h) else 'не визначено'


def pereglianuto(t, persha=None):
    """(стан, ключ дати оскарженого рішення) для постанови апеляції; стан None — постанова не про рішення суду першої інстанції."""
    if persha and not re.search(persha, t[:3500], re.I):
        return None, 'інший суд'
    ms = list(REZ_AP.finditer(t))
    if not ms or ms[-1].start() < len(t) * .4:        # слова «ПОСТАНОВИВ:» немає — шукаємо саму формулу
        ms = [m for m in re.finditer(r'апеляційн\w+ скарг\w+(?=[^;]{0,400}?(?:залишити|задовольнити))', t, re.I) if m.start() > len(t) * .6]
        ms = ms and [re.compile(r'').match(t, ms[-1].start())]
    rez = re.sub(r'\s+', ' ', t[ms[-1].end():] if ms else t[-2500:])
    rez = re.split(r'(?:Постанова|Рішення|Судове рішення)(?: \w+){0,4} набирає', rez)[0][:6000]
    h = rez[:900]
    a, b = re.search(r'ухвал[ау]\w* (?:\w+ (?:окружн|районн|міськ)|суду)', h, re.I), re.search(r'рішення (?:\w+ (?:окружн|районн|міськ)|суду)', h, re.I)
    if (a and (not b or a.start() < b.start())) or not b or je(r'додатков\w+ рішення', h[:700]):
        return None, 'ухвала чи додаткове рішення'
    m = re.search(r'від (\d\d?)[ .](' + '|'.join(MISIATSI) + r'|\d\d)[ .](20\d\d)', rez, re.I)
    kliuch = f"{m[3]}-{MISIATSI.get(m[2].lower(), m[2]):0>2}-{int(m[1]):02d}" if m else ''
    # спершу початок резолютивної частини; якщо там результату немає (довгий опис вимог) — решта її тексту
    for x in (h, rez):
        if je(r'\b(?:скасувати|змінити|скасовано)\b', x):
            return 'скасовано чи змінено', kliuch
        if je(r'без змін', x):
            return 'без змін', kliuch
    return None, 'результат не визначено'


# ---------- введення й таблиці ----------
def chytaty_tsv(p):
    csv.field_size_limit(10 ** 9)
    with open(p, encoding='utf-8-sig', newline='') as f:
        rr = list(csv.DictReader(f, delimiter='\t'))
    if not rr or 'doc_id' not in rr[0]:
        sys.exit(f'{p}: немає рядків або стовпця doc_id — потрібна вибірка edrsr_vybirka.py meta')
    return rr


def tekst(teka, i):
    p = os.path.join(teka, f'{i}.txt')
    if not re.fullmatch(r'\d+', str(i)) or not os.path.exists(p):
        return None
    with open(p, encoding='utf-8', errors='replace') as f:
        return f.read() or None


def mezhi(k, n):
    """Межі 95 % для частки (Вілсон), у відсотках."""
    if not n:
        return 0.0, 0.0
    z, p = 1.96, k / n
    s = p + z * z / (2 * n)
    d = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return 100 * (s - d) / (1 + z * z / n), 100 * (s + d) / (1 + z * z / n)


def kom(x, d=1):
    return f'{x:.{d}f}'.replace('.', ',')


def zapysaty(out, riadky, polia, zvit):
    with open(out + '.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=polia, delimiter='\t', extrasaction='ignore')
        w.writeheader()
        w.writerows(riadky)
    with open(out + '.md', 'w', encoding='utf-8') as f:
        f.write(zvit + '\n')
    print(zvit)


def cmd_vybirka(a):
    rr = chytaty_tsv(a.vkhid)
    krim = {r['doc_id'] for p in a.krim or [] for r in chytaty_tsv(p)}
    baza = sorted({r['doc_id']: r for r in rr if r['doc_id'] not in krim}.values(), key=lambda r: int(r['doc_id']) if r['doc_id'].isdigit() else 0)
    if a.n > len(baza):
        sys.exit(f'Просили {a.n} рядків, а є {len(baza)}')
    v = random.Random(a.seed).sample(baza, a.n)
    with open(a.out, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rr[0]), delimiter='\t', extrasaction='ignore')
        w.writeheader()
        w.writerows(v)
    print(f'{a.out}: {a.n} з {len(baza)} документів, seed {a.seed}')


def cmd_typy(a):
    rr, bez, poza, out = chytaty_tsv(a.vkhid), [], 0, []
    for r in rr:
        t = tekst(a.dir, r['doc_id'])
        if t is None:
            bez.append(r['doc_id'])
            continue
        k = typ_sporu(t, r.get('category_name') or '')
        if k is None:
            poza += 1
            continue
        out.append(dict(r, typ=k, nazva=NAZVY[k], rezultat=rezultat(rozdilyty(norm(t))[1])))
    n, usi = len(out), len(out) + poza
    lo, hi = mezhi(n, usi)
    ryad = [f'Прочитано {usi} документів, до напряму належать {n} ({kom(100 * n / usi if usi else 0)} %; межі 95 %: {kom(lo)}–{kom(hi)} %).']
    if bez:
        ryad.append(f'⚠ Без тексту {len(bez)} документів — до часток не входять: ' + ', '.join(bez[:20]) + (' …' if len(bez) > 20 else ''))
    ryad += ['', '| Код | Тип спору | Рішень | Частка, % | Межі 95 % | Задоволено | Частково | Відмовлено |', '|---|---|---|---|---|---|---|---|']
    hrupy = collections.defaultdict(collections.Counter)
    for r in out:
        hrupy[r['typ']][r['rezultat']] += 1
    for k, c in sorted(hrupy.items(), key=lambda i: (-sum(i[1].values()), i[0])):
        s = sum(c.values())
        lo, hi = mezhi(s, n)
        ryad.append(f"| {k} | {NAZVY[k]} | {s} | {kom(100 * s / n)} | {kom(lo)}–{kom(hi)} | {c['задоволено']} | {c['частково']} | {c['відмовлено']} |")
    ryad += ['', 'Тип визначено автоматично за першою вимогою; окремі справи можуть бути віднесені не туди.']
    zapysaty(a.out, out, ['doc_id', 'cause_num', 'adjudication_date', 'typ', 'nazva', 'rezultat', 'web_url'], '\n'.join(ryad))


def cmd_perehliad(a):
    rr, lich, akty = chytaty_tsv(a.vkhid), collections.Counter(), {}
    for r in rr:
        t = tekst(a.dir, r['doc_id'])
        if t is None:
            lich['без тексту'] += 1
            continue
        t = norm(t)
        stan, kl = pereglianuto(t, a.persha)
        if stan is None:
            lich[kl] += 1
            continue
        k = typ_sporu(t, r.get('category_name') or '', apeliatsiia=True)
        if k is None:
            lich['поза напрямом'] += 1
            continue
        kliuch = (r['cause_num'], kl)
        if kliuch in akty:
            lich['повторна публікація'] += 1
            if akty[kliuch]['_dovzhyna'] >= len(t):
                continue
        akty[kliuch] = dict(r, typ=k, nazva=NAZVY[k], stan=stan, oskarzhene=kl, _dovzhyna=len(t))
    ryad = [f'Переглянутих рішень (без повторів): {len(akty)}. Не враховано: ' + ('; '.join(f'{k} — {v}' for k, v in lich.most_common()) or 'немає') + '.',
            '', '| Код | Тип спору | Переглянуто | Скасовано чи змінено | Частка, % |', '|---|---|---|---|---|']
    hrupy = collections.defaultdict(collections.Counter)
    for r in akty.values():
        hrupy[r['typ']][r['stan']] += 1
    for k, c in sorted(hrupy.items(), key=lambda i: (-sum(i[1].values()), i[0])):
        s, z = sum(c.values()), c['скасовано чи змінено']
        ryad.append(f"| {k} | {NAZVY[k]} | {s} | {z} | {kom(100 * z / s)}{'' if s >= MIN_PEREHLIAD else ' (мало)'} |")
    ryad += ['', 'Частка — серед переглянутих рішень, а не всіх ухвалених.']
    zapysaty(a.out, list(akty.values()), ['doc_id', 'cause_num', 'adjudication_date', 'oskarzhene', 'typ', 'nazva', 'stan', 'web_url'], '\n'.join(ryad))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--version', action='version', version=VERSIIA)
    s = p.add_subparsers(dest='komanda', required=True)
    v = s.add_parser('vybirka')
    v.add_argument('--in', dest='vkhid', required=True)
    v.add_argument('--n', type=int, required=True)
    v.add_argument('--seed', type=int, required=True)
    v.add_argument('--out', required=True)
    v.add_argument('--krim', nargs='*')
    for nazva in ('typy', 'perehliad'):
        q = s.add_parser(nazva)
        q.add_argument('--in', dest='vkhid', required=True)
        q.add_argument('--dir', required=True)
        q.add_argument('--out', default=nazva)
        if nazva == 'perehliad':
            q.add_argument('--persha')
    a = p.parse_args(argv)
    {'vybirka': cmd_vybirka, 'typy': cmd_typy, 'perehliad': cmd_perehliad}[a.komanda](a)


if __name__ == '__main__':
    main()
