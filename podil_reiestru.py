#!/usr/bin/env python3
"""podil_reiestru.py — поділ «Реєстр_пропозицій_виконані.md»: найстаріші записи — у новий закритий архів. Версія 1.1.0 (02.01.2027).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 510, 586, 608. Правило — «Реєстр_пропозицій.md», «Як вести», п. 6: робочий документ виконаних пропозицій
тримають у межах ≈100 КБ. До № 504 скрипт для кожного поділу писали в чаті заново.

  python3 -I podil_reiestru.py stan   [--teka /mnt/project]
      розмір документа, кількість записів, наступний вільний номер, пропозиція межі для --do; код 1 — час ділити (від 95 КБ)
  python3 -I podil_reiestru.py podil  --do 465 --nomer 504 --chat "Чат «…» (після № 503)" --vykhid <тека>
                                      [--data ДД.ММ.РРРР] [--chas ГГ:ХХ] [--prymitka "…"] [--chynni "506 504 …"]
      записи з номером до 465 включно (зокрема давніші, що лишилися з попередніх поділів) — у новий архів; у --vykhid три файли:
      архів, новий робочий документ (із записом № 504 про поділ) і zminy_yak_vesty.txt — блоки для project_write (edits) до
      «Реєстр_пропозицій.md», п. 1 і 6. --chynni — номери записів із щойно прочитаної (project_read) чинної версії документа:
      розходяться зі знімком — код 3, файлів немає
      --suma <version> (1.1.0) — замість --chynni, коли цей чат щойно сам записав робочий документ (project_write з edits): `version`
      з відповіді — це SHA-256 збереженого тексту; якщо вона не збігається з документом у --teka — код 3, файлів немає
  python3 -I podil_reiestru.py dopys  --zapysy <файл> --vykhid <тека> [--teka /mnt/project]
      (1.1.0) дописати перед поділом свої записи (рядки таблиці у файлі, по одному на рядок) згори таблиці робочого документа. У --vykhid —
      копія документів реєстру з уже дописаними записами (вона й буде --teka для podil), pravka_dopys.txt — блок для project_write (edits)
      і очікувана SHA-256. Якщо `version` у відповіді project_write дорівнює їй, чинний документ побайтно такий самий, як копія:
      перечитувати його (project_read) не треба, далі — podil --teka <та сама тека> --suma <version>
  python3 -I podil_reiestru.py zvirka --vykhid <тека> [--arkhiv <version>] [--robochyi <version>] [--teka /mnt/project]
      чи збережено саме підготовлене: `version` у відповіді project_write — це SHA-256 збереженого тексту (перевірено 26.12.2026);
      без них — порівняння з /mnt/project, але лише в наступній відповіді чату, бо під час поточної тека не оновлюється

Порядок у чаті: stan → запис рішення власника → project_read чинного документа → podil --chynni → project_write (local_path) архіву, потім
робочого документа → edits до «Реєстр_пропозицій.md» → zvirka. Коротший шлях, коли є що дописати (свій виконаний запис): stan → dopys →
project_write (edits) з pravka_dopys.txt → podil --teka <тека dopys> --suma <version> → далі так само. Сам скрипт документів проєкту не
змінює й мережі не потребує.

Коди: 0 — гаразд; 1 — stan: час ділити, zvirka: не збігається; 2 — поділ неможливий (незрозуміла будова документа, зайнятий номер, порожня
частина); 3 — знімок застарів. Перед записом файлів перевіряється, що кожен запис є рівно в одній з двох частин і не змінився жодним знаком.
"""
import argparse
import collections
import datetime as dt
import hashlib
import pathlib
import re
import sys
import zoneinfo

VERSIIA = '1.1.0'
MEZHA_KB = 100          # правило № 209
CHAS_KB = 95            # звідси stan радить ділити: один-два нові записи — і межу перевищено
TSIL_KB = 55            # до якого розміру stan пропонує зменшити робочий документ
ROBOCHYI = 'Реєстр_пропозицій_виконані.md'
NEVYKONANI = 'Реєстр_пропозицій.md'
ARKHIV = 'Реєстр_пропозицій_виконані_архів_{data}_{vid}-{do}.md'
PRAVKA = 'pravka_dopys.txt'
ZMINY = 'zminy_yak_vesty.txt'
RIADOK = re.compile(r'\| (\d+) \| (\d\d\.\d\d\.\d{4}) \| (.*) \|$')
PORIADKOVI = ('перший другий третій четвертий п\'ятий шостий сьомий восьмий дев\'ятий десятий одинадцятий дванадцятий тринадцятий чотирнадцятий '
              'п\'ятнадцятий шістнадцятий сімнадцятий вісімнадцятий дев\'ятнадцятий двадцятий').split()
PORIADKOVI += [f'двадцять {p}' for p in PORIADKOVI[:9]] + ['тридцятий'] + [f'тридцять {p}' for p in PORIADKOVI[:9]]


class Pomylka(Exception):
    """Поділ неможливий або ненадійний: повідомлення для користувача і код виходу."""

    def __init__(self, tekst, kod=2):
        super().__init__(tekst)
        self.kod = kod


def imia_v_teci(nazva):
    """Ім'я документа проєкту в /mnt/project: префікс теки «claude/» і крапки в назві стають підкресленнями."""
    p = pathlib.PurePath(nazva)
    return 'claude_' + p.stem.replace('.', '_') + p.suffix


def chytaty(teka, nazva):
    f = pathlib.Path(teka) / imia_v_teci(nazva)
    if not f.is_file():
        raise Pomylka(f'немає файла {f} — документи проєкту доступні лише в чаті проєкту')
    return f.read_bytes().decode('utf-8')


def kb(tekst):
    return len(tekst.encode('utf-8')) / 1000


def zapysy(chysla):
    """«1 запис», «3 записи», «33 записи», «28 записів»."""
    n = chysla % 100
    f = 'записів' if 11 <= n <= 14 else {1: 'запис', 2: 'записи', 3: 'записи', 4: 'записи'}.get(n % 10, 'записів')
    return f'{chysla} {f}'


def perelik(nomery):
    return ', '.join(str(n) for n in sorted(nomery))


def nomer(riadok):
    return int(RIADOK.match(riadok)[1])


def rozbir(tekst):
    """→ (рядки до таблиці, [заголовок, розділювач], [рядки записів]). Усе незрозуміле — зупинка, а не мовчазна втрата."""
    L = tekst.splitlines()
    holovy = [i for i, l in enumerate(L) if l.startswith('| № |')]
    if len(holovy) != 1 or not re.fullmatch(r'\|[-|]+\|', L[holovy[0] + 1] if holovy[0] + 1 < len(L) else ''):
        raise Pomylka(f'очікувалася рівно одна таблиця записів із заголовком «| № | …», знайдено {len(holovy)}')
    i = holovy[0]
    riadky = []
    for n, l in enumerate(L[i + 2:], i + 3):
        if not l.strip():
            continue
        if not RIADOK.match(l):
            raise Pomylka(f'рядок {n} після заголовка таблиці — не запис реєстру: «{l[:80]}»')
        riadky.append(l)
    povtory = [n for n, k in collections.Counter(map(nomer, riadky)).items() if k > 1]
    if povtory:
        raise Pomylka(f'номери повторюються: № {perelik(povtory)}')
    if not riadky:
        raise Pomylka('у таблиці немає записів')
    return L[:i], L[i:i + 2], riadky


def usi_nomery(teka):
    """Номери записів у всіх документах реєстру теки: {номер: [документи]}."""
    out = collections.defaultdict(list)
    for f in sorted(pathlib.Path(teka).glob('claude_Реєстр_пропозицій*.md')):
        for l in f.read_text(encoding='utf-8').splitlines():
            m = re.match(r'\| (\d+) \|', l)
            if m:
                out[int(m[1])].append(f.name)
    return out


def zamina(tekst, stare, nove, shcho):
    if tekst.count(stare) != 1:
        raise Pomylka(f'{shcho}: фрагмент «{stare[-90:]}» трапляється {tekst.count(stare)} раз(ів), а має один')
    return tekst.replace(stare, nove)


def te_same(riadky, v_arkhiv):
    """Записи «Те саме…» без номера, на який вони посилаються, чий найближчий повний запис (вище чи нижче) опинився в іншій частині."""
    tsile = [RIADOK.match(l)[3] for l in riadky]
    vidnosnyi = [bool(re.match(r'Те саме(?! \([^)]*\d)', t)) for t in tsile]
    out = []
    for i, l in enumerate(riadky):
        if not vidnosnyi[i]:
            continue
        for krok in (-1, 1):
            j = i + krok
            while 0 <= j < len(riadky) and vidnosnyi[j]:
                j += krok
            if 0 <= j < len(riadky) and v_arkhiv(riadky[j]) != v_arkhiv(l):
                out.append((nomer(l), nomer(riadky[j])))
    return out


def shapka_robochoho(shapka, data, por, nom, vid, do, arkhiv, davni):
    t = '\n'.join(shapka)
    m = re.search(r'^Створено: .*\)$', t, re.M)
    if not m:
        raise Pomylka('у шапці немає рядка «Створено: … (…)»')
    t = zamina(t, m[0], f'{m[0][:-1]}; {data} — {por} поділ, № {nom})', 'рядок «Створено»')
    # давніші номери чати дописують по-різному: «від 498 (а також № 361).» і «від 498, а також № 361.» (№ 586)
    m = re.search(r'з номером від \d+(?: \(а також № [\d, і]+\)|, а також № [\d, і]+)?\.', t)
    if not m:
        raise Pomylka('у шапці не розпізнано межу номерів: очікується «з номером від N.», «з номером від N (а також № …).» або '
                      '«з номером від N, а також № ….»')
    t = zamina(t, m[0], f'з номером від {do + 1}.', 'межа номерів')
    m = re.search(r'Закриті архіви: (.*?\))\. Невиконані', t)
    if not m or m[1].count(' і «') != 1:
        raise Pomylka('у шапці не розпізнано речення «Закриті архіви: …, … і «…» (…). Невиконані …»')
    dodatok = f', а також № {perelik(davni)}' if davni else ''
    nove = m[1].replace(' і «', ', «') + f' і «{arkhiv}» (№ {vid}–{do}{dodatok})'
    return zamina(t, m[1], nove, 'перелік архівів').split('\n')


def zminy_yak_vesty(tekst, arkhiv, por, nom, vid, do):
    """Блоки SEARCH/REPLACE до п. 1 і 6 «Як вести»; кожен шуканий фрагмент — рівно один раз у документі."""
    m1 = re.search(r' та («Реєстр_пропозицій_виконані_архів_[^»]+»)( \(і кожен)', tekst)
    m6 = re.search(r'([а-яіїєґ\' ]+ — № \d+, архів № \d+–\d+)(\)\. В архів записів не додають)', tekst)
    if not m1 or not m6:
        raise Pomylka(f'«{NEVYKONANI}», «Як вести»: не розпізнано перелік архівів у п. 1 або поділів у п. 6')
    pary = [(m1[0], f', {m1[1]} та «{arkhiv}»{m1[2]}'), (m6[0].strip(), f'{m6[1].strip()}; {por} — № {nom}, архів № {vid}–{do}{m6[2]}')]
    for stare, nove in pary:
        zamina(tekst, stare, nove, f'«{NEVYKONANI}»')
    return '\n'.join(f'<<<<<<< SEARCH\n{s}\n=======\n{n}\n>>>>>>> REPLACE' for s, n in pary) + '\n'


def podilyty(robochyi, nevykonani, zaniati, do, nom, chat, data, chas=None, prymitka=''):
    """→ {ім'я файла: текст}, звіт (рядки). Нічого не записує."""
    shapka, tablytsia, riadky = rozbir(robochyi)
    m = re.search(r'з номером від (\d+)', '\n'.join(shapka))
    if not m:
        raise Pomylka('у шапці немає слів «з номером від …»')
    vid = int(m[1])
    if zaniati.get(nom):
        raise Pomylka(f'номер {nom} уже зайнято ({", ".join(zaniati[nom])}); наступний вільний — {max(zaniati) + 1}')
    if do >= nom:
        raise Pomylka(f'--do {do} має бути меншим за номер запису про поділ ({nom})')
    v_arkhiv = lambda l: nomer(l) <= do
    A = [l for l in riadky if v_arkhiv(l)]
    Z = [l for l in riadky if not v_arkhiv(l)]
    mezhi = [l for l in A if nomer(l) >= vid]
    davni = [nomer(l) for l in A if nomer(l) < vid]
    if not mezhi or not Z:
        raise Pomylka(f'за --do {do} одна з частин порожня (записів у діапазоні № {vid}–{do}: {len(mezhi)}, лишається: {len(Z)})')
    por = PORIADKOVI[len(re.findall(r'поділ', next((l for l in shapka if l.startswith('Створено: ')), '')))]
    daty = sorted({dt.datetime.strptime(RIADOK.match(l)[2], '%d.%m.%Y').date() for l in mezhi})
    arkhiv = ARKHIV.format(data=daty[-1].strftime('%d.%m.%Y'), vid=vid, do=do)

    tut = {nomer(l) for l in mezhi}
    v_nevyk = {int(n): s for n, s in re.findall(r'^\| (\d+) \|.*\| (прийнята|частково|відкладена|відхилена) \|', nevykonani, re.M)}
    propuskiv = [n for n in range(vid, do + 1) if n not in tut]
    nevyk = [n for n in propuskiv if n in v_nevyk]
    inshi = [n for n in propuskiv if n not in v_nevyk]
    daty_t = daty[0].strftime('%d.%m.%Y') if len(daty) == 1 else f'{daty[0]:%d.%m}–{daty[-1]:%d.%m.%Y}'
    opys = (f'Виконані пропозиції з номерами {vid}–{do} ({"дата" if len(daty) == 1 else "дати"} запису {daty_t})'
            + (f', а також давніші № {perelik(davni)}' if davni else '') + f' — {zapysy(len(A))}.'
            + (' На час поділу серед невиконаних: ' + ', '.join(f'№ {n} ({v_nevyk[n]})' for n in nevyk) + '.' if nevyk else '')
            + (f' {prymitka.strip()}' if prymitka.strip() else '')
            + f' Документ закрито: нових записів сюди не додають і наявних не змінюють. Чинні виконані (№ {do + 1} і далі) — у «{ROBOCHYI}», '
            f'там само — перелік решти закритих архівів; невиконані й правила ведення — у «{NEVYKONANI}».')
    kilk = f'{kb(robochyi):.0f} КБ'
    arkhiv_t = '\n'.join([f'# Реєстр пропозицій покращень СДІ — виконані, архів {daty[-1]:%d.%m.%Y} (№ {vid}–{do})', '',
                          "Автор: В'ячеслав Плескач", f'Створено: {data} ({por} поділ «{ROBOCHYI}», № {nom})', '', opys, '',
                          f'Поділ {data}{" ≈" + chas if chas else ""}: робочий документ виконаних мав {kilk} (правило № 209).', '', '## Записи', '']
                         + tablytsia + A) + '\n'

    chasy = f' {chas}' if chas else ''
    novyi = (f'| {nom} | {data} | {chat}: «{ROBOCHYI}» має {kilk} за межі ≈{MEZHA_KB} КБ (правило № 209) | {por.capitalize()} поділ: записи № {vid}–{do}'
             + (f' і № {perelik(davni)}' if davni else '') + ' — у новий закритий архів (`podil_reiestru.py`, запис через `local_path`) | '
             f'«{ROBOCHYI}», новий «{arkhiv}», «{NEVYKONANI}» («Як вести», п. 1, 6) | виконана | {data}{chasy} — власник доручив виконати. '
             f'В архів — {zapysy(len(A))}; записи перенесено дослівно: разом {len(riadky)}, жодного не втрачено й не змінено |')
    if not RIADOK.match(novyi) or '\n' in novyi:
        raise Pomylka('запис про поділ має бути одним рядком таблиці: перевірте --chat')
    shapka_n = shapka_robochoho(shapka, data, por, nom, vid, do, arkhiv, davni)
    robochyi_n = '\n'.join(shapka_n + tablytsia + [novyi] + Z) + '\n'

    # контроль: читаємо готові тексти заново тим самим розбором, а не довіряємо спискам вище
    a, z = rozbir(arkhiv_t)[2], rozbir(robochyi_n)[2]
    if z[0] != novyi or a != A or z[1:] != Z or collections.Counter(a + z[1:]) != collections.Counter(riadky):
        raise Pomylka('контроль не пройдено: записи в частинах не збігаються з вихідним документом')

    zvit = [f'Архів: «{arkhiv}» — {zapysy(len(A))}, {kb(arkhiv_t):.0f} КБ',
            f'Робочий документ: {zapysy(len(z))} разом із № {nom}, {kb(robochyi_n):.0f} КБ (було {len(riadky)}, {kilk})',
            f'Перенесено дослівно: {len(riadky)} з {len(riadky)}']
    if inshi:
        zvit.append(f'УВАГА: № {perelik(inshi)} немає ні серед виконаних, ні серед невиконаних — перевірити архіви й «Як вести», п. 4')
    for n, s in te_same(riadky, v_arkhiv):
        zvit.append(f'УВАГА: № {n} починається з «Те саме», а сусідній повний запис № {s} — в іншій частині; якщо йдеться про нього, '
                    f'додати --prymitka "«Те саме» в № {n} — щодо № {s}."')
    if kb(robochyi_n) > MEZHA_KB:
        zvit.append(f'УВАГА: робочий документ і далі більший за {MEZHA_KB} КБ — узяти більшу межу --do')
    return {arkhiv: arkhiv_t, ROBOCHYI: robochyi_n, ZMINY: zminy_yak_vesty(nevykonani, arkhiv, por, nom, vid, do)}, zvit


def cmd_stan(a):
    t = chytaty(a.teka, ROBOCHYI)
    _, _, riadky = rozbir(t)
    nom = sorted(map(nomer, riadky))
    chas = kb(t) >= CHAS_KB
    print(f'«{ROBOCHYI}»: {kb(t):.0f} КБ, {zapysy(len(riadky))} (№ {nom[0]}–{nom[-1]}); межа ≈{MEZHA_KB} КБ — {"ЧАС ДІЛИТИ" if chas else "запас є"}')
    zaniati = usi_nomery(a.teka)
    print(f'Наступний вільний номер за знімком: {max(zaniati) + 1} (звірити з чинним «{NEVYKONANI}»: номер міг узяти інший чат)')
    zalyshok = kb(t)
    for l in sorted(riadky, key=nomer):
        if zalyshok <= TSIL_KB:
            break
        zalyshok -= kb(l + '\n')
        do = nomer(l)
    else:
        do = None
    if zalyshok < kb(t) and do:
        print(f'Можлива межа: --do {do} (лишиться ≈{zalyshok:.0f} КБ); зручніше — кінець теми поруч із нею')
    return 1 if chas else 0


def cmd_podil(a):
    vykhid = pathlib.Path(a.vykhid).resolve()
    if vykhid == pathlib.Path(a.teka).resolve():
        raise Pomylka('--vykhid не може бути текою документів проєкту')
    t = chytaty(a.teka, ROBOCHYI)
    if a.suma:
        moia = hashlib.sha256(t.encode('utf-8')).hexdigest()
        if moia != a.suma.strip().lower():
            raise Pomylka(f'«{ROBOCHYI}» у {a.teka} не збігається зі щойно записаним (SHA-256 {moia[:12]}…, а version — {a.suma.strip()[:12]}…): документ змінив '
                          'інший чат або правку записано не так, як у копії; прочитати чинну версію (project_read) і почати з dopys або --chynni', 3)
    if a.chynni:
        chynni = {int(n) for n in re.findall(r'\d+', a.chynni)}
        tut = set(map(nomer, rozbir(t)[2]))
        if chynni != tut:
            raise Pomylka(f'знімок {a.teka} застарів: лише в чинній версії — № {perelik(chynni - tut) or "немає"}, лише в знімку — '
                          f'№ {perelik(tut - chynni) or "немає"}; повторити в наступній відповіді чату', 3)
    teper = dt.datetime.now(zoneinfo.ZoneInfo('Europe/Kyiv'))
    data = a.data or teper.strftime('%d.%m.%Y')
    if not re.fullmatch(r'\d\d\.\d\d\.\d{4}', data):
        raise Pomylka(f'--data має бути ДД.ММ.РРРР, а не «{data}»')
    fajly, zvit = podilyty(t, chytaty(a.teka, NEVYKONANI), usi_nomery(a.teka), a.do, a.nomer, a.chat.strip(), data,
                           a.chas or (None if a.data else teper.strftime('%H:%M')), a.prymitka)
    vykhid.mkdir(parents=True, exist_ok=True)
    stari = [f.name for f in vykhid.glob('Реєстр_пропозицій_виконані*.md') if f.name not in fajly]
    if stari:
        raise Pomylka(f'у {vykhid} лишилися файли іншого поділу: {", ".join(stari)} — узяти порожню теку')
    for n, x in fajly.items():
        (vykhid / n).write_bytes(x.encode('utf-8'))
    print('\n'.join(zvit))
    if not a.chynni and not a.suma:
        print('УВАГА: --chynni не задано — перед записом прочитати чинну версію (project_read) і порівняти номери записів зі знімком')
    for n in fajly:
        print(f'{hashlib.sha256((vykhid / n).read_bytes()).hexdigest()}  {vykhid / n}')
    print(f'Далі: project_write (local_path) архіву, потім робочого документа; edits до «{NEVYKONANI}» — з {ZMINY}; zvirka')
    return 0


def cmd_dopys(a):
    vykhid = pathlib.Path(a.vykhid).resolve()
    if vykhid == pathlib.Path(a.teka).resolve():
        raise Pomylka('--vykhid не може бути текою документів проєкту')
    t = chytaty(a.teka, ROBOCHYI)
    _, holova, riadky = rozbir(t)
    novi = [l.rstrip() for l in pathlib.Path(a.zapysy).read_text(encoding='utf-8').splitlines() if l.strip()]
    if not novi:
        raise Pomylka(f'у {a.zapysy} немає записів')
    for l in novi:
        if not RIADOK.match(l) or not l.endswith('|') or l.count(' | ') < 6:
            raise Pomylka(f'не запис реєстру (очікувався рядок таблиці «| № | дата | … |»): «{l[:80]}»')
    zaniati = usi_nomery(a.teka)
    povtory = [n for n, k in collections.Counter(map(nomer, novi)).items() if k > 1 or (set(zaniati.get(n, [])) - {imia_v_teci(NEVYKONANI)})]
    if povtory:
        raise Pomylka(f'номер уже є в реєстрі виконаних чи в архіві або повторюється у файлі: № {perelik(povtory)}')
    stare = holova[1] + '\n' + riadky[0]
    if t.count(stare) != 1:
        raise Pomylka('таблиця записів починається не одразу після розділювача або її початок повторюється в документі — дописати вручну')
    yakir = holova[1] + '\n' + riadky[0][:90].rstrip()           # початок першого запису: короткий блок SEARCH, без пробілу в кінці рядка
    if t.count(yakir) != 1:
        yakir = stare
    nove = holova[1] + '\n' + '\n'.join(novi) + '\n' + yakir[len(holova[1]) + 1:]
    t2 = t.replace(yakir, nove)
    vykhid.mkdir(parents=True, exist_ok=True)
    for f in sorted(pathlib.Path(a.teka).glob('claude_Реєстр_пропозицій*.md')):
        (vykhid / f.name).write_bytes(f.read_bytes())
    (vykhid / imia_v_teci(ROBOCHYI)).write_bytes(t2.encode('utf-8'))
    (vykhid / PRAVKA).write_text(f'<<<<<<< SEARCH\n{yakir}\n=======\n{nove}\n>>>>>>> REPLACE\n', encoding='utf-8')
    suma = hashlib.sha256(t2.encode('utf-8')).hexdigest()
    print(f'Дописано згори таблиці: {zapysy(len(novi))} (№ {perelik(map(nomer, novi))}); «{ROBOCHYI}» — {kb(t2):.0f} КБ')
    print(f'Блок для project_write (edits) до «{ROBOCHYI}»: {vykhid / PRAVKA}')
    print(f'Очікувана version після запису: {suma}')
    print(f'Якщо version у відповіді така сама — чинний документ збігається з копією: далі podil --teka {vykhid} --suma {suma} …; якщо інша — '
          'документ змінив інший чат: project_read і почати заново')
    print(f'Записи, що переїхали з «{NEVYKONANI}», вилучити звідти окремим project_write (edits)')
    return 0


def cmd_zvirka(a):
    vykhid = pathlib.Path(a.vykhid)
    arkhivy = sorted(vykhid.glob('Реєстр_пропозицій_виконані_архів_*.md'))
    if len(arkhivy) != 1 or not (vykhid / ROBOCHYI).is_file():
        raise Pomylka(f'у {vykhid} немає результату одного поділу (архів і робочий документ)')
    kod = 0
    for f, versiia in ((arkhivy[0], a.arkhiv), (vykhid / ROBOCHYI, a.robochyi)):
        moie = f.read_bytes()
        if versiia:
            ok, dzherelo = hashlib.sha256(moie).hexdigest() == versiia.strip().lower(), 'version із project_write'
        else:
            p = pathlib.Path(a.teka) / imia_v_teci(f.name)
            ok, dzherelo = p.is_file() and p.read_bytes().strip() == moie.strip(), str(p) if p.is_file() else f'{p} — файла немає'
        print(f'{"✓ збігається" if ok else "✗ НЕ ЗБІГАЄТЬСЯ"}: «{f.name}» ({dzherelo})')
        kod = kod if ok else 1
    if kod and not (a.arkhiv and a.robochyi):
        print('Тека документів — знімок на початок відповіді чату: щойно записане видно лише в наступній; пізніше документ міг змінити й інший чат')
    return kod


def main(argv=None):
    p = argparse.ArgumentParser(description='Поділ «Реєстр_пропозицій_виконані.md» на робочий документ і закритий архів')
    p.add_argument('--version', action='version', version=VERSIIA)
    s = p.add_subparsers(dest='komanda', required=True)
    for n, f in (('stan', cmd_stan), ('dopys', cmd_dopys), ('podil', cmd_podil), ('zvirka', cmd_zvirka)):
        q = s.add_parser(n)
        q.set_defaults(f=f)
        q.add_argument('--teka', default='/mnt/project')
        if n != 'stan':
            q.add_argument('--vykhid', required=True)
        if n == 'podil':
            q.add_argument('--do', type=int, required=True, help='останній номер, що йде в архів')
            q.add_argument('--nomer', type=int, required=True, help='номер запису про сам поділ')
            q.add_argument('--chat', required=True, help='стовпець «Завдання / чат» запису про поділ')
            q.add_argument('--data')
            q.add_argument('--chas')
            q.add_argument('--prymitka', default='')
            q.add_argument('--chynni', default='')
            q.add_argument('--suma', default='', help='version із відповіді project_write, яким цей чат щойно записав робочий документ')
        if n == 'dopys':
            q.add_argument('--zapysy', required=True, help='файл із рядками таблиці, які треба дописати згори')
        if n == 'zvirka':
            q.add_argument('--arkhiv')
            q.add_argument('--robochyi')
    a = p.parse_args(argv)
    try:
        return a.f(a)
    except Pomylka as e:
        print(f'СТОП: {e}', file=sys.stderr)
        return e.kod


if __name__ == '__main__':
    sys.exit(main())
