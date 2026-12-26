#!/usr/bin/env python3
"""elementy_rishennia.py — чи є в рішенні або ухвалі окружного адмінсуду обов'язкові елементи. Версія 1.2.2 (26.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 454, 467, 473 (аналіз КОАС, напрям 12). Автоматична частина контрольного переліку перед
підписанням: скрипт показує, чого в тексті не видно, а рішення лишається за людиною.

  python3 -I elementy_rishennia.py proiekt --fail proiekt.docx [ще.txt …] [--typ rishennia|dodatkove|vidkryttia|ukhvala]
        власний проєкт (DOCX, TXT, MD), ЗНЕОСОБЛЕНИЙ: [адреса], [РНОКПП], [код] вважаються заповненими. Скрипт працює локально,
        але сам текст у чат передають лише без персональних даних; про схожі на них номери він попереджає, не друкуючи їх
  python3 -I elementy_rishennia.py vybirka --in vybirka.tsv --dir texts [--out elementy]
        вибірка edrsr_vybirka.py meta і тека текстів: <out>.tsv (рядок на документ) і зведення за елементами

Що перевіряє. Рішення (ст. 246, 371 КАС): вимоги й висновок, розподіл судових витрат, законна сила, строк апеляції (окремо —
strok_apeliatsii.py), адреси й коди сторін, негайне виконання, чи обговорено строк звернення. Додаткове рішення — те саме без витрат,
негайного виконання і строку звернення. Відкриття провадження (ч. 9 ст. 171): суд, суддя, номер; сторони з адресами; предмет;
правила провадження; дата засідання; строки відзиву, відповіді й заперечення; пояснення третіх осіб; вебадреса. Інші ухвали
(ст. 248): вступна частина, норма КАС у мотивах, «керуючись», законна сила й оскарження.

Стани: «є»; «немає» — у тексті не знайдено, хоча закон вимагає; «перевірити» — вирішує людина (елемент залежить від обставин або
знайдено лише частину); «не потрібно». Код виходу proiekt: 0 — немає станів «немає», 1 — є, 2 — помилка вхідних даних.

Перевірка 26.12.2026: 550 випадкових рішень і ухвал КОАС із червня 2026 року, тип визначено в усіх. Правила виправлено за прочитаними
текстами; після виправлень хибних позначок серед прочитаних (близько ста) не знайдено. Частку пропусків не вимірювали.

Межі. Пошук за словами: «є» означає, що слова знайдено, а не що написане правильне; «немає» — привід прочитати. Не перевіряються:
мотиви по суті, оцінка доводів, підстави позову, п. 7 і 12 ч. 9 ст. 171, дата повного рішення. Негайне виконання: для «зобов'язати
нарахувати / виплатити» — «перевірити», бо чи є це присудженням виплати, вирішує суд. З 1.1 (№ 467) — і рішення про бездіяльність щодо
запиту на інформацію та про в'їзд на окуповану територію чи виїзд із неї (п. 1, 5 ч. 1 ст. 263, ч. 1 ст. 371); бездіяльність щодо звернення —
«перевірити»: чи це звернення громадянина, а не заява про виплату чи послугу, вирішує людина. Постанов апеляції й касації не читає.
З 1.2 (зовнішній аудит 26.12.2026, № 3, 4) строк апеляції — лише за резолютивною частиною; «оскарження» — речення про оскарження цієї
ухвали, а не «оскаржуване рішення» в іншому приписі; в ухвалі про відкриття законна сила й оскарження — окремі елементи (п. 4 ч. 1 ст. 248).
Норми — за КАС у редакції від 23.10.2026.
"""
import argparse, collections, csv, os, re, sys

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)
import strok_apeliatsii as sa  # noqa: E402

VERSIIA = '1.2.2'
YE, NEMAIE, PEREVIRYTY, NE_TREBA = 'є', 'немає', 'перевірити', 'не потрібно'
TYPY = {'rishennia': 'рішення', 'dodatkove': 'додаткове рішення', 'vidkryttia': 'ухвала про відкриття провадження', 'ukhvala': 'ухвала'}
ZNAK = {YE: '✓', NEMAIE: '✗', PEREVIRYTY: '?', NE_TREBA: '–'}


podil = sa.podil          # поділ на мотиви й резолютивну частину — спільний зі strok_apeliatsii.py (1.2)
ADRESA = re.compile(r"АДРЕСА_\d+|\[[^\[\]]*(?:адрес|місце)[^\[\]]*\]|(?:\bадреса|місцезнаходження|місце\s*(?:проживання|перебування|реєстрації))[^:.;()]{0,40}:\s*(?!http|\S+@|\s)|(?:\bвул(?:\.|иц\w+)|\bпросп(?:\.|ект\w*)|\bбульв(?:\.|ар(?:у|і|ом)?\b(?!\s?-))|\bпров(?:\.|ул\w+)|\bпл\.|\bплощ[аі]\b)", re.I)
# адреса самого суду (де розглядають справу чи видають копії) — не адреса сторони
ADRESA_SUDU = re.compile(r"\(?(?:за\s+)?(?:адрес\w*\s*:?\s*)?(?:\d{5},?\s*)?(?:м(?:\.|істо)\s*Київ,?\s*)?(?:бульвар|бульв\.|бул\.|б-р)\s+Лесі\s+Українки[^;)]{0,25}26(?:[-\s]?[аА]\b)?"
                         r"|(?:в|у)\s+(?:приміщенні\s+)?[^.;]{0,60}суд[уі]\s*,?\s*\(?(?:за\s+)?адрес\w*[^;)]{0,120}", re.I)
KOD = re.compile(r"ЄДРПОУ|ЄДРЮО|РНОКПП|реєстраційн\w+\s+номер\w*\s+облік|ідентифікаційн\w+\s+(?:код|номер)|\bкод\s*:?\s*\d{8}|\bкод\s+(?:юридичної\s+особи|в\s+)|\bпаспорт|\bІПН\b|\[код|\[РНОКПП|і\.?\s?к\.?\s*\d{8}", re.I)
CHAS = re.compile(r'\b\d{1,2}\s*(?:[:.]\s*\d{2}|год)|\[(?:година|час|дата)', re.I)
PORIADOK_SYLY = re.compile(r'законно[їі]\s+сил', re.I)
# речення про оскарження саме цієї ухвали: «оскаржуване рішення», «суд апеляційної інстанції» — ще не воно
OSKARZHENNIA = re.compile(r'оскаржу[єю]ться|оскарженн\w+\s+(?:\w+\s+)?не\s+підляга|не\s+підляга\w+\s+(?:\w+\s+){0,3}оскарженн|(?:бути|можуть|може)\s+[^.;]{0,80}оскаржен'
                          r'|оскаржен[аоиі]\s+(?:бути|в|у|до|протягом|окремо|разом|шляхом)\b|оскаржити|не\s+передбач\w+\s+(?:\w+\s+){0,3}оскарженн|(?:порядк\w+|строк\w*|право)\s+(?:на\s+)?(?:\w+\s+)?оскарженн|апеляційн\w+\s+оскарженн'
                          r'|апеляційн\w+\s+скарг\w+[^.;]{0,120}(?:пода|може|на\s+ухвал)|(?:пода|включ)\w+[^.;]{0,80}апеляційн\w+\s+скарг|заперечення\s+(?:на|проти)\s+(?:неї|ухвал)', re.I)
HROSHI = re.compile(r"пенсі(?:я|ї|ю|й|єю|ями|ях)(?![а-яіїєґ])|грошов\w+\s+(?:забезпеченн|утриманн|допомог)|заробітн|середн\w+\s+заробіт|щомісячн|соціальн\w+\s+(?:допомог|виплат)|державн\w+\s+допомог|доплат|суддівськ\w+\s+винагород|довічн", re.I)
ZAPYT = re.compile(r"запит\w*[^.;]{0,120}?інформаці|публічн\w+\s+інформаці|інформаційн\w+\s+запит", re.I)
ZVERNENNIA = re.compile(r"(?:розгля\w+|відповід\w+|реагуван\w+)[^.;]{0,120}?(?:звернен|скарг(?!\w*\s+на\s+(?:рішенн|податков)))", re.I)
OKUPOVANA = re.compile(r"(?:в|у)[’'`ʼ]?\s?їзд|виїзд", re.I)
RNOKPP_CHYSLO = re.compile(r'(?:РНОКПП|облікової\s+картки\s+платника(?:\s+податків)?|ІПН|ідентифікаційн\w+\s+номер)\W{0,5}\d{10}(?!\d)', re.I)
PASPORT = re.compile(r'паспорт\w*[^.;]{0,40}?(?:\b[А-ЯІЇЄ]{2}\s?\d{6}\b|(?<!\d)\d{9}(?!\d))', re.I)


def hladko(t):
    return re.sub(r'[\s|]+', ' ', t or '').strip()      # «|» — межі комірок таблиці в текстах реєстру


def adres(s):
    """Скільки різних адрес: «місцезнаходження: м. Київ, вул. Перша» — одна; повтор тієї самої вулиці чи АДРЕСА_1 — теж одна."""
    rez, mitka = [], None                        # mitka — кінець слова «адреса:», за яким іде сама адреса
    for m in ADRESA.finditer(s):
        k = re.match(r'\W*([\w’\'`-]*)', s[m.end():m.end() + 40]).group(1).upper()
        k = m.group().upper() if re.match(r'АДРЕСА_|\[', m.group(), re.I) else k
        if mitka is not None and m.start() - mitka <= 60:
            rez[-1] = k
        else:
            rez.append(k)
        mitka = m.end() if ':' in m.group() else None
    return len(set(rez)) if not any('[' in k for k in rez) else len(rez)


def kodiv(s):
    """Скільки різних кодів (ЄДРПОУ, РНОКПП): за самим номером, а без нього — за місцем."""
    rez = set()
    for m in KOD.finditer(s):
        n = re.search(r'\d{8,10}|НОМЕР_\d+', s[m.start():m.end() + 45])
        rez.add(n.group() if n else m.start())
    return len(rez)


def vyznachyty_typ(t):
    m, r = podil(t)
    shapka = t[:1500]
    if re.search(rf'(?<![а-яіїєґ]){sa.rozr("ПОСТАНОВА")}(?![а-яіїєґ])', shapka) and not re.search(sa.rozr('РІШЕННЯ'), shapka):
        return None
    if re.search(rf'{sa.rozr("ДОДАТКОВЕ")}\s+(?:{sa.rozr("СУДОВЕ")}\s+)?{sa.rozr("РІШЕННЯ")}|(?-i:Додаткове\s+(?:судове\s+)?рішення)\s', shapka[:700]):
        return 'dodatkove'
    u = re.search(rf'(?<![А-ЯІЇЄҐ]){sa.rozr("УХВАЛА")}(?![А-ЯІЇЄҐ])', shapka)
    d = re.search(rf'(?<![А-ЯІЇЄҐ]){sa.rozr("РІШЕННЯ")}(?![А-ЯІЇЄҐ])', shapka)
    if u and (not d or u.start() < d.start()):
        if re.search(r"(?<![а-яіїєґ])відкрити\s+(?:\w+\s+){0,3}провадження|прийняти\s+(?:адміністративн\w+\s+)?позовн\w+\s+заяв\w+", r[:700], re.I) \
                and not re.search(r'відмовити\s+у\s+відкритті|апеляційн\w+\s+провадженн|закрити\s+підготовче', r[:700], re.I):
            return 'vidkryttia'
        return 'ukhvala'
    return 'rishennia' if d else None


def storony(s):
    a, k = adres(s), kodiv(s)
    if a >= 2 and k >= 2:
        return YE, ''
    if not a and not k:
        return NEMAIE, 'адрес і кодів сторін у резолютивній частині не видно (п. 4 ч. 5 ст. 246)'
    return PEREVIRYTY, f'різних адрес — {a}, кодів — {k}: чи є дані обох сторін'


def vymohy(r):
    """Окремі приписи резолютивної частини, без адрес і кодів у дужках."""
    bez = re.sub(r'\([^()]*\)', ' ', r)
    return re.split(r"(?<=[.;:])\s*(?:\d+\s*[.)]\s*)?(?=(?:Стягнути|Зобов.язати|Визнати|Скасувати|Поновити|Рішення|Апеляційн|У\s+задоволенні|В\s+задоволенні|В\s+іншій|У\s+решті))", bez)


def nehaine(m, r):
    """Негайне виконання: ч. 1 ст. 371."""
    zadovoleno = re.search(r"задовольнити|зобов.яза[тв]|стягнут|поновити|підтвердити", r, re.I)
    if not zadovoleno:
        return NE_TREBA, 'позов не задоволено'
    if re.search(r'негайн\w+', r, re.I):
        return YE, ''
    if re.search(r'поновити\s+[^.;]{0,160}(?:посад|служб|робот)', r, re.I):
        return NEMAIE, 'поновлення на посаді — п. 3 ч. 1 ст. 371'
    if sa.stattia_u_teksti(m, '283') and re.search(r'(?:за\s+)?заяв\w+', m[:900], re.I) and re.search(r'підтвердити|зупинити', r, re.I):
        return NEMAIE, 'заява податкового чи митного органу — ч. 1 ст. 371, ст. 283'
    if OKUPOVANA.search(r) and re.search(r'окупован', r, re.I):
        return NEMAIE, "в'їзд на тимчасово окуповану територію чи виїзд із неї — п. 5 ч. 1 ст. 263, ч. 1 ст. 371"
    for v in vymohy(r):
        if not re.search(r"бездіяльн|відмов|\bді[їй]\b|не(?:на|роз)\w+", v, re.I) or re.match(r'\s*(?:У|В)\s', v):
            continue
        if ZAPYT.search(v):
            return (NEMAIE if re.search('бездіяльн', v, re.I) else PEREVIRYTY), 'розгляд запиту на інформацію — п. 1 ч. 1 ст. 263, ч. 1 ст. 371 (названо бездіяльність; відмову чи дії оцінити окремо)'
        if ZVERNENNIA.search(v):
            return PEREVIRYTY, 'бездіяльність щодо розгляду звернення: якщо це звернення громадянина, рішення виконують негайно (п. 1 ч. 1 ст. 263, ч. 1 ст. 371)'
    for v in vymohy(r):
        if not HROSHI.search(v):
            continue
        if re.match(r'стягнути', v, re.I) and not re.search(r'на\s+користь\s+(?:Держав|Головн|ГУ\b|Управлін|Пенсійн|Військов|бюджет)|\bз\s+(?:ТОВ\b|Товариств|ФОП\b|ОСОБА)|відшкодуванн', v, re.I):
            return NEMAIE, 'стягнуто періодичні виплати — п. 1, 2 ч. 1 ст. 371, у межах одного місяця'
    for v in vymohy(r):
        if re.match(r"зобов.яза", v, re.I) and HROSHI.search(v) and not re.search(r'(?:підготувати|надати|скласти|виготовити|оформити|направити|видати)\s[^;]{0,300}довідк|повторно\s+розглянути', v, re.I) \
                and re.search(r'нарах|виплат|виплач|перерах|призначити|поновити|відновити', v, re.I):
            return PEREVIRYTY, 'зобов\'язано нарахувати чи виплатити: чи звертати до негайного виконання в межах місяця (п. 1, 2 ч. 1 ст. 371)'
    return NE_TREBA, ''


def strok_nazvano(s):
    return bool(sa.stroky(s)) or bool(re.search(r"\[(?:строк|дн|число|дат|кільк)|\b\d{1,2}[- ]?(?:ти|х)?[- ]?денн|п.ятнадцят\w+|п.яти\b|до\s+\d{1,2}[ .]", s, re.I))


def rechennia(s, slovo):
    """Речення з указаним словом і наступне (строк часто в ньому)."""
    r = re.split(r'(?<=[.;:])\s+(?=[А-ЯІЇЄҐ\d«–-])', s)
    return ' '.join(' '.join(r[i:i + 2]) for i, x in enumerate(r) if re.search(slovo, x, re.I))


def perevirka(tekst, typ=None, data=None):
    """→ (тип, [(елемент, стан, пояснення)])."""
    t = hladko(tekst)
    typ = typ or vyznachyty_typ(t)
    if not t or not typ:
        return None, []
    m, r = podil(t)
    z = []

    def d(nazva, stan, poiasnennia=''):
        z.append((nazva, stan, poiasnennia))

    def ye(nazva, umova, poiasnennia):
        d(nazva, YE if umova else NEMAIE, '' if umova else poiasnennia)

    if not r:
        d('резолютивна частина', NEMAIE, 'немає слова «вирішив» чи «ухвалив» або тексту після нього')
        return typ, z
    vstup = t[:2500]
    if typ in ('rishennia', 'dodatkove'):
        ye('висновок щодо вимог', re.search(r"задовольнити|відмовити|зобов.яза|визнати|скасувати|стягнути|підтвердити|зупинити|ухвалити\s+додаткове|обмежити|заборонити|припинити|присудити", r, re.I), 'п. 1 ч. 5 ст. 246')
        if typ == 'rishennia':
            ye('судові витрати', re.search(r"судов\w+\s+(?:збір|збор|витрат)|витрат\w+\s+на\s+професійну|розподіл\w*\s+(?:судових\s+)?витрат", r, re.I)
               or re.search(r"(?:розподіл\w*[^.]{0,60}витрат|судов\w+\s+(?:витрат|збір|збор)\w*)[^.]{0,200}(?:не\s+(?:підляга|здійсню|розподіля|стягу|вирішу|поклада)|відсутн|немає|звільнен)", m[-6000:], re.I),
               'п. 2 ч. 5 ст. 246: розподіл або пояснення, чому його немає')
        ye('законна сила', PORIADOK_SYLY.search(r), 'п. 3 ч. 5 ст. 246')
        s = sa.perevirka(t, data=data)
        if s['stan'] in ('розбіжність', 'названо обидва', 'кілька норм', 'норма ще не чинна', 'інша одиниця строку'):
            d('строк апеляції', PEREVIRYTY, f"{s['stan']}: ст. {s['stattia']} — {s['treba']} дн., названо {s['nazvano'] or 'інакше'} (strok_apeliatsii.py)")
        else:
            ye('строк апеляції', s['nazvano'], 'п. 3 ч. 5 ст. 246: у кінцевій частині строку в днях не видно')
        d('дані сторін', *storony(r))
        if typ == 'rishennia':
            d('негайне виконання', *nehaine(m, r))
            if re.search(r"строк\w*\s+(?:на\s+)?(?:звернення|для\s+звернення)|(?:шести|три|шість|місячн)\w*\s*(?:місяц\w*\s+)?строк|статт\w+\s+122\b|ст\.\s?122\b", m, re.I):
                d('строк звернення', YE)
            else:
                d('строк звернення', PEREVIRYTY, 'у мотивах не згадано: чи є сумнів щодо дотримання ст. 122')
    elif typ == 'vidkryttia':
        sud = re.search(r'адміністративн\w+\s+суд', vstup, re.I) and re.search(r'судд[яіюе]', vstup, re.I) and re.search(r'\b\d{3}/\d+/\d{2}\b|№\s*\[|\[номер', t, re.I)
        ye('суд, суддя, номер справи', sud, 'п. 1 ч. 9 ст. 171')
        a = adres(ADRESA_SUDU.sub(' ', t))
        d('сторони й адреси', *((YE, '') if a >= 2 else (NEMAIE, 'п. 2 ч. 9 ст. 171: адрес сторін не видно') if not a else (PEREVIRYTY, 'знайдено одну адресу (п. 2 ч. 9 ст. 171)')))
        ye('предмет позову', re.search(r"\bпро\s+(?:\[|визнан|зобов|скасуван|стягнен|поновлен|оскаржен|протиправ|встановлен|заборон|тимчасов|припинен|анулюв|накладен|вчинен|усунен|видворен|примусов|затриман|перерах|призначен|зупинен|підтвердж|обмежен|дострок|застосуван|звернен|надан|відшкод)", t, re.I), 'п. 3 ч. 9 ст. 171')
        spr = re.search(r'спрощен\w+', r, re.I)
        zah = re.search(r'загальн\w+\s+позовн\w+|підготовч\w+', r, re.I)
        termin = re.search(r"статт\w+\s+(?:\d+[,\s–-]+)*2(?:8\d|7[3-7])(?:-\d+)?\b", r[:3000] + m[-2500:]) and not spr
        ye('правила провадження', spr or zah or re.search(r'спрощен\w+\s+(?:позовн|провадж)|загальн\w+\s+позовн', t, re.I) or termin, 'п. 4 ч. 9 ст. 171')
        if spr and not re.search(r'підготовч\w+\s+(?:судов\w+\s+)?засідан', r, re.I):
            if re.search(r'без\s+(?:повідомлення|виклику|проведення\s+(?:судового\s+)?засідан)|письмов\w+\s+провадженн', t, re.I):
                d('дата засідання', NE_TREBA, 'без виклику сторін')
            else:
                ye('дата засідання', CHAS.search(r), 'п. 6 ч. 9 ст. 171: або зазначити «без повідомлення сторін»')
        else:
            ye('дата засідання', CHAS.search(r), 'п. 5, 6 ч. 9 ст. 171')
        v = rechennia(r, r'відзив')
        ye('строк відзиву', v and strok_nazvano(v), 'п. 8 ч. 9 ст. 171')
        if spr:
            v = rechennia(r, r'відповід\w+\s+на\s+відзив|заперечен')
            povni = re.search(r'відповід\w+\s+на\s+(?:відзив|нього)', r, re.I) and re.search(r'заперечен\w+', r, re.I)
            d('відповідь і заперечення', *((YE, '') if povni and strok_nazvano(v) else (NEMAIE, 'п. 9 ч. 9 ст. 171: строки для відповіді на відзив і заперечень')))
        else:
            d('відповідь і заперечення', NE_TREBA, 'п. 9 ч. 9 ст. 171 — лише спрощене провадження')
        if re.search(r'залучити[^.;]{0,250}трет\w+\s+ос[оі]б|трет\w+\s+ос[оі]б\w*[^.;]{0,250}залучити', r, re.I):
            v = rechennia(r, r'пояснен')
            d('пояснення третіх осіб', *((YE, '') if v and strok_nazvano(v) else (NEMAIE, 'п. 10 ч. 9 ст. 171: строк для пояснень')))
        else:
            d('пояснення третіх осіб', NE_TREBA)
        ye('вебадреса', re.search(r'court\.gov\.ua|веб-?\s?(?:адрес|сторін|портал)|\[веб', t, re.I), 'п. 11 ч. 9 ст. 171')
        ye('законна сила', PORIADOK_SYLY.search(r), 'п. 4 ч. 1 ст. 248')
        ye('оскарження', OSKARZHENNIA.search(r), 'п. 4 ч. 1 ст. 248: строк або застереження, що окремо не оскаржується')
    else:
        ye('суд і суддя', re.search(r'адміністративн\w+\s+суд', vstup, re.I) and re.search(r'судд[яіюеів]', vstup, re.I), 'п. 1 ч. 1 ст. 248')
        ye('дата', re.search(r'\d{1,2}\s+(?:січ|лют|берез|квіт|трав|черв|лип|серп|верес|жовт|листоп|груд)\w+|\b\d{2}\.\d{2}\.\d{4}|\[дата', vstup, re.I), 'п. 1 ч. 1 ст. 248')
        ye('учасники', re.search(r'за\s+(?:адміністративн\w+\s+)?позов|за\s+заяв|позивач|заявник|\bдо\s+[А-ЯІЇЄҐ\[]', vstup, re.I), 'п. 1 ч. 1 ст. 248')
        ye('норма в мотивах', re.search(rf'(?:статт\w+|ст\.)\s*\d+[^.]{{0,120}}{sa.KAS}|{sa.KAS}', m, re.I), 'п. 3 ч. 1 ст. 248')
        ye('«керуючись»', re.search(r'керуючись|керується|на\s+підставі\s+(?:викладеного|наведеного|статт)', m[-1500:], re.I), 'п. 3 ч. 1 ст. 248')
        ye('законна сила', PORIADOK_SYLY.search(r), 'п. 4 ч. 1 ст. 248')
        ye('оскарження', OSKARZHENNIA.search(r), 'п. 4 ч. 1 ст. 248: строк або застереження, що окремо не оскаржується')
    return typ, z


def zauvazhennia_proiektu(t):
    """Сліди шаблону й номери, схожі на персональні дані (самих номерів не показує)."""
    rez = []
    n = len(re.findall(r'\{[^{}]+\}', t))
    if n:
        rez.append(f'варіантів у фігурних дужках лишилося: {n}')
    n = len(re.findall(r'\[[^\[\]]+\]', t))
    if n:
        rez.append(f'місць для заповнення у квадратних дужках: {n}')
    n = len(RNOKPP_CHYSLO.findall(t)) + len(PASPORT.findall(t))
    if n:
        rez.append(f'номерів, схожих на РНОКПП чи паспорт: {n} — проєкт не знеособлено')
    return rez


def cmd_proiekt(a):
    kod = 0
    for f in a.fail:
        t = sa.chytaty(f)
        typ, z = perevirka(t, a.typ)
        if not typ:
            raise ValueError(f'{f}: тип не визначено (потрібне рішення чи ухвала першої інстанції) — задайте --typ')
        nemaie = sum(s == NEMAIE for _, s, _ in z)
        kod = 1 if nemaie else kod
        print(f'{os.path.basename(f)}: {TYPY[typ]}; немає — {nemaie}, перевірити — {sum(s == PEREVIRYTY for _, s, _ in z)}')
        for n, s, p in z:
            print(f'  {ZNAK[s]} {n}: {s}' + (f' — {p}' if p else ''))
        for x in zauvazhennia_proiektu(t):
            print(f'  ⚠ {x}')
    print('«Є» — слова знайдено, а не перевірено по суті. Людині: мотиви, підстави позову, клопотання (п. 7 і 12 ч. 9 ст. 171), дата повного рішення.')
    return kod


def cmd_vybirka(a):
    csv.field_size_limit(10 ** 9)
    with open(a.vkhid, encoding='utf-8-sig', newline='') as f:
        riadky = list(csv.DictReader(f, delimiter='\t'))
    if not riadky or 'doc_id' not in riadky[0]:
        raise ValueError(f'{a.vkhid}: немає рядків або колонки doc_id')
    rez, c, typiv = [], collections.defaultdict(collections.Counter), collections.Counter()
    for r in riadky:
        f = os.path.join(a.dir, r['doc_id'] + '.txt')
        t = ''
        if r['doc_id'].isdigit() and os.path.exists(f):
            with open(f, encoding='utf-8', errors='replace') as h:
                t = h.read()
        typ, z = perevirka(t, data=(r.get('adjudication_date') or '')[:10])
        nazva = TYPY.get(typ) or ('тип не визначено' if t.strip() else 'тексту немає')
        typiv[nazva] += 1
        for n, s, _ in z:
            c[(nazva, n)][s] += 1
        rez.append(dict(doc_id=r['doc_id'], cause_num=r.get('cause_num', ''), data=(r.get('adjudication_date') or '')[:10], typ=nazva,
                        nemaie='; '.join(n for n, s, _ in z if s == NEMAIE), pereviryty='; '.join(n for n, s, _ in z if s == PEREVIRYTY),
                        web_url=r.get('web_url', '')))
    with open(a.out + '.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, list(rez[0]), delimiter='\t')
        w.writeheader()
        w.writerows(rez)
    for nazva, n in typiv.most_common():
        print(f'{nazva}: {n}')
        for (x, el), s in c.items():
            if x == nazva:
                print(f'  {el}: ' + ', '.join(f'{k} {s[k]}' for k in (YE, NEMAIE, PEREVIRYTY, NE_TREBA) if s[k]))
    print(f'→ {a.out}.tsv. «Немає» — кандидат для читання (межі — у шапці скрипта).')
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Обов'язкові елементи рішення чи ухвали окружного адмінсуду (ст. 171, 246, 248, 371 КАС)")
    p.add_argument('--versiia', action='version', version=VERSIIA)
    s = p.add_subparsers(dest='cmd', required=True)
    x = s.add_parser('proiekt'); x.add_argument('--fail', nargs='+', required=True); x.add_argument('--typ', choices=list(TYPY)); x.set_defaults(f=cmd_proiekt)
    x = s.add_parser('vybirka'); x.add_argument('--in', dest='vkhid', required=True); x.add_argument('--dir', required=True); x.add_argument('--out', default='elementy'); x.set_defaults(f=cmd_vybirka)
    a = p.parse_args(argv)
    try:
        return a.f(a)
    except (OSError, ValueError) as e:
        print(f'Помилка: {e}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
