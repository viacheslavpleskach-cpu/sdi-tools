#!/usr/bin/env python3
"""strok_apeliatsii.py — чи правильний строк апеляційного оскарження названо в рішенні адмінсуду. Версія 1.4 (26.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 421, 453, 473, 483, 485 (аналіз КОАС, напрями 7, 12). Стандартна резолютивна частина згадує 30 днів, а для
термінових справ КАС установлює коротші строки (ст. 282 — два дні, ст. 287 — десять тощо). Скрипт порівнює строк, названий у
рішенні, зі строком спеціальної норми.

  python3 -I strok_apeliatsii.py proiekt --fail rishennia.docx [ще.txt …] [--stattia 287] [--data 31.12.2026]
        власний проєкт рішення (DOCX, TXT, MD); --stattia — якщо спеціальна норма відома, а в тексті її не названо;
        --data — дата рішення (типово сьогодні)
  python3 -I strok_apeliatsii.py vybirka --in vybirka.tsv --dir texts [--out strok]
        вибірка edrsr_vybirka.py meta (doc_id; cause_num, adjudication_date, category_name, web_url — якщо є) і тека текстів:
        <out>.tsv (рядок на рішення) і зведення за статтями в консолі
  python3 -I strok_apeliatsii.py norma --tekst 2747-15_РРРРММДД.txt
        звірка таблиці строків скрипта з текстом КАС (файл дає npa.py tekst КАС); виконувати після кожної зміни КАС

Як визначає спеціальну статтю: (1) стаття, названа в тексті разом із КАС, і ознака предмета цієї категорії в тексті; (2) для
вибірки — ще й категорія справи в реєстрі (ст. 287 — і без посилання на неї, якщо в початку рішення названо виконавця). Не враховано: справи, де
виконавець — не відповідач (ст. 287); позови до Держаудитслужби (ст. 282); позови податкового органу в позовному провадженні
(ст. 283 діє для заяв). Якщо підходить кілька статей — «кілька норм», вирішує людина.
Стани: «збігається»; «розбіжність» — названо лише інший строк; «названо обидва» — і спеціальний, і інший (прочитати, котрий
стосується рішення); «лише норма» — строку немає, але в абзаці про оскарження названо статтю; «строку не названо»;
«інша одиниця строку» — строк названо робочими днями, тижнями чи місяцями;
«кілька норм»; «норма ще не чинна» — стаття набирає чинності після дати рішення; «загальний порядок» — ознак спеціальної норми немає; «тексту немає».
Код виходу proiekt і norma: 0 — зауважень немає, 1 — є, 2 — помилка вхідних даних.

Перевірка 25.12.2026 на рішеннях КОАС 2025–2026 (8 107 документів, 1 026 — щодо виконавців): 40 випадкових «розбіжностей» за ст. 287 і всі
24 за ст. 282, 283, 289-2 переглянуто за вступом і абзацом про оскарження — спеціальну норму визначено правильно; пропуски не вимірювалися.

З 1.2 (зовнішній аудит 26.12.2026, № 2, 3, 11, 15): строк шукається лише в резолютивній частині; стаття застосовується з дати, коли
набрала чинності; дві статті з однаковим строком — теж «кілька норм»; коли названо інший початок строку, ніж у нормі (отримання
копії замість проголошення), стан оцінює лише тривалість, а про початок — окрема примітка.
З 1.3 (другий раунд, № 2, 3, 11): речення про минулу подію («скаргу подано протягом 10 днів») строком не вважається; коли слово «вирішив» є,
а після нього порожньо, строку немає; коли його немає — строк береться з кінця тексту з приміткою; без --data сказано, що взято
сьогоднішню дату; у зведенні вибірки окремо пораховано рішення з приміткою.

Межі. Лише рішення першої інстанції за КАС. «Розбіжність» — кандидат для читання, а не встановлена помилка: справу могли розглянути
в загальному порядку (зокрема за заявою податкового органу після відмови за ст. 283), а судове рішення могло стосуватися й інших
вимог. Обов'язку суду поновити строк чи наслідків помилкового роз'яснення скрипт не оцінює. Строки — за редакцією КАС від
23.10.2026 і від 01.01.2027 (ст. 284-1, Закон № 2469-IX); ст. 273–277, 280, 281 (для них строк залежить і від дня голосування чи заходу) звіряються лише за основним строком.
"""
import argparse, collections, csv, datetime, os, re, sys

VERSIIA = '1.4'
REDAKTSIIA = '23.10.2026'
NABUVAIE = {'284-1': '2027-01-01'}               # стаття ще не чинна: до цієї дати в тексті КАС її немає
STANY = ('збігається', 'розбіжність', 'названо обидва', 'лише норма', 'строку не названо', 'інша одиниця строку', 'кілька норм', 'норма ще не чинна', 'загальний порядок', 'тексту немає')
POHANI = ('розбіжність', 'названо обидва', 'лише норма', 'строку не названо', 'інша одиниця строку', 'кілька норм', 'норма ще не чинна')

# стаття: (днів, словами, ознака предмета в тексті, категорія реєстру, уривок норми для звірки)
NORMY = {
    '273': (2, 'два дні', r'виборч\w+\s+комісі', r'вибор', None),
    '275': (2, 'два дні', r'виборч\w+\s+(?:комісі|процес)|референдум', r'вибор|референдум', None),
    '276': (2, 'два дні', r'виборч\w+\s+(?:комісі|процес)|референдум', r'вибор|референдум', None),
    '277': (2, 'два дні', r'кандидат\w*\s+[^.]{0,40}(?:депутат|посад)|виборч\w+\s+процес', r'вибор', None),
    '280': (1, 'не пізніше наступного дня', r'мирн\w+\s+зібран', r'мирн\w+\s+зібран', r'подається\s+не\s+пізніше\s+дня,\s+наступного\s+за\s+днем'),
    '281': (1, 'не пізніше наступного дня', r'мирн\w+\s+зібран', r'мирн\w+\s+зібран', r'подається\s+не\s+пізніше\s+дня,\s+наступного\s+за\s+днем'),
    '282': (2, 'два дні', r'оборонн\w+\s+закупів|потреб\s+(?:безпеки\s+і\s+)?оборони|державн\w+\s+замовник', r'потреб\s+оборони', r'у\s+дводенний\s+строк\s+з\s+дня\s+їх\s+проголошення'),
    '283': (10, 'десять днів', r'адміністративн\w+\s+арешт|видатков\w+\s+операці|податков\w+\s+заставі|цифров\w+\s+платформ|інвентаризаці', r'арешту\s+коштів', r'протягом\s+десяти\s+днів\s+з\s+дня\s+їх\s+проголошення'),
    '283-2': (15, 'п\'ятнадцять днів', r'керування\s+транспортн', None, r'протягом\s+15\s+днів\s+з\s+дня\s+їх\s+проголошення'),
    '284': (10, 'десять днів', r'терорис', None, r'протягом\s+десяти\s+днів\s+з\s+дня\s+їх\s+постановлення'),
    '284-1': (10, 'десять днів', r'лікарськ\w+\s+засоб', None, r'протягом\s+10\s+днів\s+з\s+дня\s+їх\s+проголошення'),
    '286': (10, 'десять днів', r'адміністративн\w+\s+(?:право)?порушен', r'адміністративн\w+\s+(?:право)?порушен|адміністративної\s+відповідальності', r'протягом\s+десяти\s+днів\s+з\s+дня\s+його\s+проголошення'),
    '287': (10, 'десять днів', r'державн\w+\s+викона\w+|приватн\w+\s+викона\w+|виконавч\w+\s+провадженн', r'виконавч\w+\s+служб|примусового\s+виконання', r'протягом\s+десяти\s+днів\s+з\s+дня\s+їх\s+проголошення'),
    '288': (10, 'десять днів', r'примусов\w+\s+(?:повернен|видворен)', r'примусов\w+\s+(?:повернен|видворен)', r'в\s+десятиденний\s+строк\s+з\s+дня\s+їх\s+проголошення'),
    '289': (10, 'десять днів', r'затриманн\w+\s+(?:\w+\s+){0,6}(?:іноземц|осо)|продовженн\w+\s+строку\s+затриман', r'затриманн\w+\s+іноземц', r'в\s+десятиденний\s+строк\s+з\s+дня\s+проголошення'),
    '289-1': (10, 'десять днів', r'фінансов\w+\s+моніторинг|легалізаці', None, r'у\s+десятиденний\s+строк\s+з\s+дня\s+їх\s+проголошення'),
    '289-2': (10, 'десять днів', r'прав[іа]\s+виїзду|виїзд\w*\s+за\s+меж', None, r'в\s+десятиденний\s+строк\s+із\s+дня\s+їх\s+проголошення'),
    '289-4': (20, 'двадцять днів', r'медіа', None, r'протягом\s+двадцяти\s+днів\s+з\s+дня\s+проголошення'),
    '289-6': (10, 'десять днів', r'цінних\s+паперів', None, r'протягом\s+десяти\s+днів\s+з\s+дня\s+їх\s+проголошення'),
    '289-7': (10, 'десять днів', r'цінних\s+паперів', None, r'протягом\s+десяти\s+днів\s+з\s+дня\s+їх\s+проголошення'),
    '289-8': (10, 'десять днів', r'цінних\s+паперів', None, r'протягом\s+десяти\s+днів\s+з\s+дня\s+їх\s+проголошення'),
    '289-10': (10, 'десять днів', r'цінних\s+паперів', None, r'протягом\s+десяти\s+днів\s+з\s+дня\s+їх\s+проголошення'),
}
VYBORY = ('273', '275', '276', '277')            # строк для них — у ст. 278
NORMA_278 = r'можуть\s+бути\s+подані\s+у\s+дводенний\s+строк\s+з\s+дня\s+їх\s+проголошення'

KAS = r'(?:КАСУ?\b|Кодекс\w*\s+адміністративного)'
CHYSLA = {1: r'одн\w+', 2: r'дво\w*|дв[аі]', 3: r'трьо\w*|три', 5: r"п.ят(?:и|ь)", 7: r'с(?:еми|ім)', 10: r'десят[иь]', 15: r"п.ятнадцят[иь]", 20: r'двадцят[иь]', 30: r'тридцят[иь]'}
SLOVO = {n: re.compile(rf'\b(?:{s})(?:[- ]?денн\w+|\s+(?:календарн\w+\s+)?д(?:ень|ня|ні|нів))', re.I) for n, s in CHYSLA.items()}
SLYTNO = {n: re.compile(rf'\b{s}денн\w+', re.I) for n, s in ((2, 'дво'), (3, 'три'), (5, "п.яти"), (10, 'десяти'), (15, "п.ятнадцяти"), (20, 'двадцяти'), (30, 'тридцяти'))}
TSYFRA = re.compile(r'\b(\d{1,2})(?:-?[а-яіїє]{1,2})?(?:\s*\([^)]{3,20}\))?[- ]?(?:денн\w+|\s*(?:календарн\w+\s+)?д(?:ень|ня|ні|нів)\b)', re.I)
BEZ_SLOVA = {n: re.compile(rf'протягом\s+(?:{s}|{n})\s+з\s+(?:дня|моменту)', re.I) for n, s in CHYSLA.items()}   # «протягом десяти з дня»
ZA_ZAIAVOIU = re.compile(r'\bза\s+(?:заявою|поданням)\b', re.I)
VYKONAVETS = re.compile(r'виконавч\w+\s+служб|приватн\w+\s+викона\w+|примусового\s+виконання\s+рішень|управлінн\w+\s+Міністерства\s+юстиції', re.I)
AUDYT = re.compile(r'аудиторськ\w+\s+служб|держаудитслужб|\bофіс\w*\s+держаудит', re.I)
NASTUPNYI = re.compile(r'не\s+пізніше\s+(?:дня,\s+)?наступного', re.I)


def rozr(slovo):
    """«вирішив» і «В И Р І Ш И В»."""
    return r'\s*'.join(slovo)


VYSNOVOK = re.compile(rf'(?<![а-яіїєґ])(?:{rozr("вирішив")}|{rozr("ухвалив")}|{rozr("постановив")})(?![а-яіїєґ])\s*:?'
                      rf'|(?<![а-яіїєґ])(?:{rozr("вирішил")}|{rozr("ухвалил")}|{rozr("постановил")})\s*[аи]\s*:', re.I)      # 1.4: і «у х в а л и л а:»
POCHATOK = (('отримання чи вручення', r'отриманн|одержанн|врученн'), ('складення', r'складенн|складанн|виготовленн'))


def podil(t):
    """(вступ і мотиви, резолютивна частина); немає слова «вирішив» — резолютивної не знайдено. Слово з двокрапкою чи великими
    літерами важить більше: «через суд, який ухвалив рішення» — ще не початок резолютивної частини."""
    m = list(VYSNOVOK.finditer(t))
    x = ([y for y in m if ':' in y.group() or re.sub(r'\W', '', y.group()).isupper()] or m or [None])[-1]
    return (t[:x.start()], t[x.end():].strip()) if x else (t, '')


def stattia_u_teksti(t, nomer):
    """Чи названо статтю разом із КАС: «статті 287 КАС», «статтями 9, 77, 287 Кодексу адміністративного …»."""
    n = re.escape(nomer).replace(r'\-', '[-–]')
    return bool(re.search(rf'(?:статт\w+|статей|ст\.\s?(?:ст\.)?)\s*(?:[\d\s,;–\-]|та|і|й|частин\w*|пункт\w*)*?(?<![\d\-–]){n}(?![\d]|[-–]\d)(?:[\d\s,;–\-]|та|і|й)*{KAS}', t, re.I))


def vidpovidach(t):
    """Початок рішення від слів «за позовом … до …»: сторони й предмет, без назв органів з інших частин тексту."""
    m = re.search(r'(?:за|з[іи]?)\s+(?:адміністративн\w+\s+)?позов(?:ом|ною\s+заявою)', t[:4000], re.I)
    return t[m.start():m.start() + 500] if m else t[:1200]


def normy_dlia(t, katehoriia=''):
    """Спеціальні статті, які стосуються рішення."""
    rez, pochatok = [], t[:2500]
    for n, (_, _, oznaka, kat, _) in NORMY.items():
        if n == '283' and re.search(r'позовного\s+провадження', pochatok, re.I) and not ZA_ZAIAVOIU.search(pochatok[:900]):
            continue                             # позов податкового органу в загальному порядку, а не заява за ст. 283
        if n == '287' and not VYKONAVETS.search(vidpovidach(t)):
            continue                             # виконавче провадження лише згадано, спір — не з виконавцем
        if n == '282' and AUDYT.search(vidpovidach(t)):
            continue                             # спір із Держаудитслужбою про висновок моніторингу — не ст. 282
        za_kat = bool(kat and katehoriia and re.search(kat, katehoriia, re.I))
        if stattia_u_teksti(t, n) and (za_kat or re.search(oznaka, t, re.I)):
            rez.append(n)
        elif za_kat and n == '287':              # суди часто не називають ст. 287, хоча відповідач — виконавець
            rez.append(n)
    if len(rez) > 1:                             # ст. 283, 289-2 і 287 згадують поряд: лишити ту, чий предмет — у перших реченнях
        vuzhche = [n for n in rez if re.search(NORMY[n][2], pochatok, re.I)]
        if len(vuzhche) == 1:
            return vuzhche
    return rez


MYNULE = re.compile(r'(?<!бути )(?:\bподан(?:о|а|у|ої|і)\b|\bподав\b|\bподал[аио]\b|\bоскаржи(?:в|ла|ли|ло)\b|\bзвернув|\bзвернул|\bнадійшл)', re.I)
PRYPYS = re.compile(r"мож(?:е|уть)\s+бути|пода(?:ється|ються|ти|ння)|оскаржу(?:ється|ються)|підляга|ма(?:є|ють)\s+право|вправі", re.I)
INSHA_ODYNYTSIA = re.compile(r"(?:\d{1,2}(?:\s*\([^)]{3,20}\))?|[а-яіїє'’]{2,14})\s+(?:робоч\w+\s+д(?:ень|ня|нів|ні)|тиж\w+|місяц\w+)", re.I)


def abzats_oskarzhennia(t):
    """Речення резолютивної частини про апеляційне оскарження; слова «вирішив» немає — з кінця тексту (примітка — у perevirka)."""
    kinets = (podil(t)[1] if VYSNOVOK.search(t) else t)[-3500:]
    rech = re.split(r'(?<=[.;:])(?<!\bст\.)(?<!\bч\.)(?<!\bп\.)\s+(?=[А-ЯІЇЄҐ\d])', kinets)
    return ' '.join(r for r in rech if re.search(r'апеляц', r, re.I) and re.search(r'оскарж|пода(?:н|ється|ються|ти)|днів|денн', r, re.I)
                    and not (MYNULE.search(r) and not PRYPYS.search(r)))


def stroky(s):
    """Строки в днях, названі в тексті."""
    rez = {int(m.group(1)) for m in TSYFRA.finditer(s)}
    for n, v in SLOVO.items():
        if v.search(s):
            rez.add(n)
    for n, v in SLYTNO.items():
        if v.search(s):
            rez.add(n)
    rez |= {n for n, v in BEZ_SLOVA.items() if v.search(s)}
    if NASTUPNYI.search(s):
        rez.add(1)
    return rez


def pochatok_stroku(a, statti):
    """Примітка, якщо в роз'ясненні початок строку інший, ніж у нормі («з дня проголошення»; ст. 284 — постановлення)."""
    if not statti or re.search(r'проголошенн|постановленн|наступного', a, re.I):
        return ''
    for nazva, v in POCHATOK:
        if re.search(rf'з\s+(?:дня|дати|моменту|часу)\s+[^.;]{{0,40}}?(?:{v})', a, re.I):
            return (f"початок строку — з дня {'складення' if nazva == 'складення' else 'отримання чи вручення'}, а в ст. {', '.join(statti)} — інакше: звірити"
                    + (' (письмове провадження чи скорочене рішення — ч. 1 ст. 295)' if nazva == 'складення' else ''))
    return ''


def perevirka(tekst, katehoriia='', stattia=None, data=None):
    """→ dict(stan, stattia, treba, nazvano, uryvok, prymitka). data — дата рішення РРРР-ММ-ДД; None — сьогодні, '' — невідома."""
    t = re.sub(r'\s+', ' ', tekst or '').strip()
    if not t:
        return dict(stan='тексту немає', stattia='', treba='', nazvano='', uryvok='', prymitka='')
    n = [stattia] if stattia else normy_dlia(t, katehoriia)
    na = datetime.date.today().isoformat() if data is None else data
    ne_chynni = [x for x in n if na < NABUVAIE.get(x, '')]          # '' (дати немає) менше за будь-яку дату: потрібна звірка
    n = [x for x in n if x not in ne_chynni]
    a = abzats_oskarzhennia(t)
    nazvani = stroky(a)
    m = re.search(r'протягом|строк\w*\s+(?:на|для)\s|денн\w+\s+строк', a, re.I)
    prymitky = ['пропущено слово «днів»'] if any(v.search(a) for v in BEZ_SLOVA.values()) else []
    prymitky += [x for x in [pochatok_stroku(a, n)] if x]
    if nazvani and not VYSNOVOK.search(t):
        prymitky.append('слова «вирішив» немає: строк узято з кінця тексту, звірити')
    insha = INSHA_ODYNYTSIA.search(a)
    if insha and re.search(r'(?:протягом|строк\w*|упродовж|через)\s+$', a[:insha.start()], re.I):
        prymitky.append(f'строк названо не календарними днями: «{insha.group()}»')
    else:
        insha = None
    z = dict(stattia=', '.join(n), treba='', nazvano=', '.join(map(str, sorted(nazvani))), uryvok=a[max(0, m.start() - 150) if m else 0:][:400],
             prymitka='; '.join(prymitky))
    if ne_chynni and not n:
        x = ne_chynni[0]
        return dict(z, stan='норма ще не чинна', stattia=x, treba=str(NORMY[x][0]), prymitka='; '.join(
            [f"ст. {x} набирає чинності {'.'.join(reversed(NABUVAIE[x].split('-')))}" + ('' if na else ', а дати рішення немає: звірити')] + prymitky))
    if not n:
        return dict(z, stan='загальний порядок')
    treba = {NORMY[x][0] for x in n}
    if len(treba) > 1:
        return dict(z, stan='кілька норм', treba=', '.join(map(str, sorted(treba))))
    d = treba.pop()
    z['treba'] = str(d)
    if len(n) > 1 and nazvani == {d}:
        return dict(z, stan='кілька норм', prymitka='; '.join(['строк однаковий за кожною, яка саме застосовна — вирішує людина'] + prymitky))
    if d in nazvani:
        return dict(z, stan='збігається' if nazvani == {d} else 'названо обидва')
    if nazvani:
        return dict(z, stan='розбіжність')
    if insha:
        return dict(z, stan='інша одиниця строку')
    if any(re.search(rf'(?:статт\w+|ст\.)\s*(?:[\d\s,–\-]*\D)?{re.escape(x)}(?!\d)', a) for x in n):
        return dict(z, stan='лише норма')
    return dict(z, stan='строку не названо')


def chytaty(shliakh):
    if shliakh.lower().endswith('.docx'):
        import docx
        d = docx.Document(shliakh)
        riadky = []
        for el in d.element.body.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p'):
            riadky.append(''.join(x.text or '' for x in el.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t')))
        return '\n'.join(riadky)
    if not shliakh.lower().endswith(('.txt', '.md')):
        raise ValueError(f'{shliakh}: підтримуються DOCX, TXT, MD')
    with open(shliakh, encoding='utf-8') as f:
        return f.read()


def data_iso(s):
    """ДД.ММ.РРРР чи РРРР-ММ-ДД → РРРР-ММ-ДД; дати немає в календарі — помилка."""
    m = re.fullmatch(r'(\d{2})\.(\d{2})\.(\d{4})', s.strip())
    try:
        return datetime.date.fromisoformat(f'{m[3]}-{m[2]}-{m[1]}' if m else s.strip()).isoformat()
    except ValueError:
        raise ValueError(f'--data {s}: потрібна дата ДД.ММ.РРРР') from None


def cmd_proiekt(a):
    kod, na = 0, data_iso(a.data) if a.data else None
    if not na:
        print(f'Дата рішення: {datetime.date.today():%d.%m.%Y} — сьогодні, бо --data не задано; для рішення з іншою датою задати --data.')
    for f in a.fail:
        z = perevirka(chytaty(f), stattia=a.stattia, data=na)
        if z['stan'] in POHANI:
            kod = 1
        print(f"{'⚠' if z['stan'] in POHANI or z['prymitka'] else '✓'} {os.path.basename(f)}: {z['stan']}")
        if z['stattia']:
            print(f"  спеціальна норма: ст. {z['stattia']} КАС; треба — {z['treba'] or '?'} дн.; названо — {z['nazvano'] or 'нічого'}")
        else:
            print(f"  ознак термінової справи не знайдено; названо — {z['nazvano'] or 'нічого'} дн. Якщо справа термінова — повторити з --stattia")
        if z['prymitka']:
            print(f"  ⚠ {z['prymitka']}")
            kod = 1
        if z['uryvok'] and (z['stan'] in POHANI or z['prymitka']):
            print(f"  «{z['uryvok']}»")
    print(f'Строки — за КАС у редакції від {REDAKTSIIA} (ст. 284-1 — від 01.01.2027); після змін КАС виконати команду norma.')
    return kod


def cmd_vybirka(a):
    csv.field_size_limit(10 ** 9)
    with open(a.vkhid, encoding='utf-8-sig', newline='') as f:
        riadky = list(csv.DictReader(f, delimiter='\t'))
    if not riadky or 'doc_id' not in riadky[0]:
        raise ValueError(f'{a.vkhid}: немає рядків або колонки doc_id')
    rez, bacheni, povtory = [], set(), 0
    for r in riadky:
        k = (r.get('cause_num'), (r.get('adjudication_date') or '')[:10], r.get('judgment_code'))
        if r.get('cause_num') and k in bacheni:   # повторна публікація
            povtory += 1
            continue
        f = os.path.join(a.dir, r['doc_id'] + '.txt')
        t = ''
        if r['doc_id'].isdigit() and os.path.exists(f):
            with open(f, encoding='utf-8', errors='replace') as h:
                t = h.read()
        z = perevirka(t, r.get('category_name') or '', data=k[1])
        if z['stan'] != 'тексту немає':
            bacheni.add(k)
        rez.append(dict(doc_id=r['doc_id'], cause_num=r.get('cause_num', ''), data=k[1], **z, web_url=r.get('web_url', '')))
    polia = ['doc_id', 'cause_num', 'data', 'stan', 'stattia', 'treba', 'nazvano', 'prymitka', 'uryvok', 'web_url']
    with open(a.out + '.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, polia, delimiter='\t')
        w.writeheader()
        w.writerows(rez)
    c = collections.defaultdict(collections.Counter)
    for z in rez:
        c[z['stattia'] or '—'][z['stan']] += 1
    pr = collections.Counter(z['stattia'] or '—' for z in rez if z['prymitka'] and z['stan'] not in POHANI)
    print(f'Рішень: {len(rez)}; повторних публікацій пропущено: {povtory}')
    for s in sorted(c, key=lambda x: -sum(c[x].values())):
        print(f"  ст. {s}: {sum(c[s].values())} — " + ', '.join(f'{x} {c[s][x]}' for x in STANY if c[s][x])
              + (f'; потребує звірки (є примітка) {pr[s]}' if pr[s] else ''))
    print(f'→ {a.out}.tsv. «Розбіжність» — кандидат для читання (межі — у шапці скрипта).')
    return 0


def statti_kas(t):
    rez = {}
    m = list(re.finditer(r'^Стаття\s+(\d+(?:[-–]\d+)?)\.', t, re.M))
    for i, x in enumerate(m):
        rez.setdefault(x.group(1).replace('–', '-'), t[x.start():m[i + 1].start() if i + 1 < len(m) else len(t)])
    return rez


def cmd_norma(a):
    with open(a.tekst, encoding='utf-8') as f:
        s = statti_kas(f.read())
    if '282' not in s or '287' not in s:
        raise ValueError(f'{a.tekst}: не схоже на текст КАС (немає ст. 282 і 287)')
    vady = []
    m = re.search(r'_(\d{4})(\d\d)(\d\d)\.txt$', a.tekst)      # дата редакції — з назви файла npa.py tekst
    na = '-'.join(m.groups()) if m else datetime.date.today().isoformat()
    for n, (_, slovamy, _, _, uryvok) in NORMY.items():
        if n not in s and na < NABUVAIE.get(n, ''):
            print(f'ст. {n}: набирає чинності {NABUVAIE[n]}, у цій редакції її ще немає')
            continue
        de, u = ('278', NORMA_278) if n in VYBORY else (n, uryvok)
        if n not in s or de not in s or not re.search(u, re.sub(r'\s+', ' ', s[de]), re.I):
            vady.append(f'ст. {n}: у тексті немає строку «{slovamy}»' + (f' (ст. {de})' if de != n else ''))
    # нові спеціальні строки, яких немає в таблиці
    for n, tx in s.items():
        if n not in NORMY and re.fullmatch(r'28\d(?:-\d+)?', n) and re.search(r'Апеляційн\w+\s+скарг\w+[^.]{0,160}(?:протягом|строк)', re.sub(r'\s+', ' ', tx)):
            if n not in ('283-1', '285', '289-3', '289-5', '289-9'):   # ВАКС, ВС та апеляційний суд як перша інстанція
                vady.append(f'ст. {n}: є власний строк апеляції, а в таблиці скрипта її немає')
    for v in vady:
        print('⚠', v)
    print(f'Звірено статей: {len(NORMY)}; зауважень: {len(vady)}')
    return 1 if vady else 0


def main(argv=None):
    p = argparse.ArgumentParser(description='Строк апеляційного оскарження в рішенні адмінсуду проти спеціальної норми КАС')
    p.add_argument('--versiia', action='version', version=VERSIIA)
    s = p.add_subparsers(dest='cmd', required=True)
    x = s.add_parser('proiekt'); x.add_argument('--fail', nargs='+', required=True); x.add_argument('--stattia', choices=sorted(NORMY)); x.add_argument('--data'); x.set_defaults(f=cmd_proiekt)
    x = s.add_parser('vybirka'); x.add_argument('--in', dest='vkhid', required=True); x.add_argument('--dir', required=True); x.add_argument('--out', default='strok'); x.set_defaults(f=cmd_vybirka)
    x = s.add_parser('norma'); x.add_argument('--tekst', required=True); x.set_defaults(f=cmd_norma)
    a = p.parse_args(argv)
    try:
        return a.f(a)
    except (OSError, ValueError) as e:
        print(f'Помилка: {e}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
