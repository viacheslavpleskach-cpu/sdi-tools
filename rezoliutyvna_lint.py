#!/usr/bin/env python3
"""rezoliutyvna_lint.py — чи узгоджена резолютивна частина рішення окружного адмінсуду з мотивами й сама з собою. Версія 1.0 (26.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 478 (аналіз КОАС, напрям 15): 712 рішень за 2025–2026 роки апеляція змінила лише в
резолютивній частині, найчастіше через період, дату, суму чи обсяг обов'язку. Скрипт показує, що перечитати; вирішує людина.

  python3 -I rezoliutyvna_lint.py proiekt --fail proiekt.docx [ще.txt …]
        власний проєкт (DOCX, TXT, MD), знеособлений. Скрипт працює локально й мережі не використовує
  python3 -I rezoliutyvna_lint.py vybirka --in vybirka.tsv --dir texts [--out rezoliutyvna]
        вибірка edrsr_vybirka.py meta і тека текстів: <out>.tsv (рядок на позначку) і зведення за перевірками

Перевірки. ✗ — суперечність у самому тексті:
  data      — такої дати немає в календарі (31.02.2025);
  mezha     — між «за період … по [дата] залишити без розгляду» і початком зобов'язання пропущено або подвоєно дні;
  obsiah    — частину вимог не задоволено, а «частково» не написано.
? — перевірити, рішення залежить від справи:
  data_mot  — дати з резолютивної частини немає в попередньому тексті (поруч — найближча, якщо різниця до трьох днів);
  suma_mot  — суми немає в попередньому тексті;
  dovidka   — довідка станом на 1 січня, а перерахунок не з 1 лютого того самого року (для довідок із 2020 року);
  dvi_daty  — в одному пункті два обов'язки з різними датами початку;
  vyplach   — «виплачувати» на майбутнє замість «нарахувати та виплатити»;
  mzp       — ст. 39 Закону № 796-XII і мінімальна заробітна плата замість прожиткового мінімуму;
  abstrakt  — «усі передбачені доплати», «всіх індексацій» замість названих;
  duzhky    — лишилися квадратні дужки чи трикрапка шаблону.

Код виходу proiekt: 0 — позначок ✗ немає, 1 — є, 2 — помилка вхідних даних або резолютивної частини не знайдено.

Перевірка 26.12.2026 на рішеннях КОАС: із 588, у яких апеляція виправила лише резолютивну частину, позначки є в 111 (19 %); із 427
випадкових, лишених без змін, – у 33 (8 %). ✗ – у 5 і 0, усі п'ять правильні. Найкраще видно не ту розрахункову величину (24 із 28 справ),
гірше – зайве зобов'язання (26 із 168), дату (20 із 124) й орган (3 із 35). Отже, відсутність позначок нічого не гарантує. Межу
періодів перевірено на тестах і шести постановах апеляції (хибних позначок немає): у жодному з 588 рішень КОАС вимог «без розгляду» в
самому рішенні не залишали.

Межі. Пошук за словами. «Немає в попередньому тексті» рахує й виклад позову: дату, яку просив позивач, скрипт вважає наявною, навіть якщо
суд у мотивах визначив іншу. Правильність дати, суми, строку чи органу не перевіряється. Обов'язкові елементи — elementy_rishennia.py,
строк апеляції — strok_apeliatsii.py.
"""
import argparse, collections, csv, datetime as dt, os, re, sys

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)
import elementy_rishennia as er  # noqa: E402
import strok_apeliatsii as sa  # noqa: E402

VERSIIA = '1.0'
SUPER, PEREV = '✗', '?'
NAZVY = {'data': 'неіснуюча дата', 'mezha': 'межа періодів', 'obsiah': 'не вказано «частково»', 'data_mot': 'дати немає в мотивах', 'suma_mot': 'суми немає в мотивах',
         'dovidka': 'дата довідки й перерахунку', 'dvi_daty': 'два обов’язки з різними датами', 'vyplach': '«виплачувати» на майбутнє', 'mzp': 'мінімальна зарплата замість прожиткового мінімуму',
         'abstrakt': 'неконкретний обов’язок', 'duzhky': 'незаповнений шаблон'}
MISIATSI = {m: n for n, m in enumerate('січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня'.split(), 1)}
D = rf"(?:\d{{1,2}}\.\d{{1,2}}\.\d{{4}}|\d{{1,2}}\s+(?:{'|'.join(MISIATSI)})\s+\d{{4}})"
DATA = re.compile(rf'(?<![\d.]){D}(?!\d)', re.I)
SUMA = re.compile(r'(?<![\d.,])(\d{1,3}(?:[ \xa0\u202f]\d{3})+|\d+)(?:[.,](\d{1,2}))?\s*(?:\([^()]{3,160}\)\s*)?(?:грн|гривень|гривні|гривня)', re.I)
# пункти резолютивної частини: у текстах ЄДРСР і DOCX переноси рядків ненадійні, тому межа — слово, з якого пункт починається
PUNKT = re.compile(r"(?=(?<![А-Яа-яІЇЄҐіїєґ])(?:Зобов.{0,2}язати|Визнати|Стягнути|Скасувати|Поновити|Допустити|Присудити|Звернути|(?:Адміністративний |Позовну заяву|Уточнений )?[Пп]озов(?:ну|ні)?(?=\s)|[УВ] (?:задоволенні|решті|іншій|частині)|Рішення (?:в|у) частині|Провадження))")
KINETS = re.compile(r"Рішення\s+(?:суду\s+)?(?:набирає|може\s+бути\s+оскаржен|підлягає\s+оскарж)|Апеляційн\w+\s+скарг|Відповідно\s+до\s+(?:ст\w*\.?|част\w+)\s*[^.]{0,40}(?:255|295)", re.I)
BEZ_ROZGL = re.compile(r'без\s+розгляду', re.I)
PO = re.compile(rf'(?:за\s+період|період\w*|вимог\w*)(?:[^.;]|\.(?=\d)){{0,160}}?(?<!\w)(по|до)\s+(?:день\s+)?({D})(?:\s*(?:р\.|року|р))?(\s*включно)?', re.I)
Z = re.compile(rf'(?<![а-яіїєґ])(?:з|із|зі|починаючи\s+з)\s+({D})', re.I)
OBOV = re.compile(r"Зобов.{0,2}язати", re.I)
ZOBOV = re.compile(r'нарах\w+|виплат\w+|перерах\w+|провести|здійснити|поновити', re.I)
NAKLADNA = re.compile(r'податков\w+\s+накладн|розрахунк\w+\s+коригув', re.I)
STANOM = re.compile(rf'станом\s+на\s+({D})', re.I)
VYPLACH = re.compile(r'(?<!\w)виплачувати(?!\w)', re.I)
MZP = re.compile(r'мінімальн\w+\s+заробітн\w+\s+плат', re.I)
ST39 = re.compile(r'(?:ст\.|статт\w+)\s*39(?!\d)|підвищення\s+до\s+пенсії[^.;]{0,120}(?:проживає|зон)', re.I)
ABSTRAKT = re.compile(r"(?:усіх|всіх|усі|всі|усіма|всіма)\s+(?:[\w-]+\s+){0,3}(?:доплат|підвищен|надбавок|надбавк|індексаці|виплат)\w*", re.I)
ZBIR = re.compile(r'судов\w+\s+(?:збор|збір|витрат)|витрат\w*\s+(?:на|зі|із|по|з)\s+|правнич\w+\s+допомог', re.I)
RIAD_DAT = re.compile(r'коефіцієнт|індексац|станом\s+на|показник', re.I)                      # кілька дат тут звичні: щорічні 1 березня, довідки різних років
AKT = re.compile(r"(?:Закон\w*|постанов\w*|наказ\w*\s+Міністерств\w*|Порядк\w*|Конституці\w*|Кодекс\w*|рішенн\w+\s+Конституційн\w*|редакці\w*)[^;]{0,220}$", re.I)
CHASTKOVO = re.compile(r'частков', re.I)
ZADOV = re.compile(r'(?:позов\w*|вимог\w*|заяв\w*)[^.;]{0,120}?задовольнити|задовольнити[^.;]{0,60}(?:позов|вимог)', re.I)
RESHTA = re.compile(r"(?:(?:решт|інш)\w*\s+(?:частин\w*\s+)?[^.;]{0,60}(?:відмовити|без\s+розгляду)|(?:відмовити)[^.;]{0,40}(?:решт|інш)\w*)", re.I)
SHABLON = re.compile(r'\[[^\[\]\n]{0,120}\]|…{1}|\.{4,}')
BEZPECHNI = re.compile(r'\[(?:позивач\w*|відповідач\w*|адрес\w*|РНОКПП|код|ПІБ|особа[^\]]*|дані[^\]]*)\]', re.I)


def yak_datu(s):
    """date або None, якщо такого дня немає."""
    m = re.match(r'(\d{1,2})\.(\d{1,2})\.(\d{4})$', s)
    d, mis, r = m.groups() if m else re.split(r'\s+', s.lower())
    try:
        return dt.date(int(r), int(mis) if m else MISIATSI[mis], int(d))
    except ValueError:
        return None


def daty(t):
    return [(m[0], yak_datu(m[0])) for m in DATA.finditer(t)]


def sumy(t):
    return [(m[0], (int(re.sub(r'\D', '', m[1])), int((m[2] or '0').ljust(2, '0')))) for m in SUMA.finditer(t)]


def chysla(t):
    """Усі числа попереднього тексту: суму в мотивах часто пишуть без «грн» (у таблиці чи формулі)."""
    return {(int(re.sub(r'\D', '', m[1])), int((m[2] or '0').ljust(2, '0'))) for m in re.finditer(r'(?<![\d.,])(\d{1,3}(?:[ \xa0\u202f]\d{3})+|\d+)(?:[.,](\d{1,2}))?(?!\d)', t)}


def uk(d):
    return d.strftime('%d.%m.%Y')


def punkty(r):
    mm = [m.start() for m in PUNKT.finditer(r)]
    return [x.strip() for x in ([r[:mm[0]]] if mm else []) + [r[a:b] for a, b in zip(mm, mm[1:] + [len(r)])] if x.strip()] or [r]


def perevirka(tekst):
    """[(позначка, код, пояснення)] або None, якщо резолютивної частини не знайдено."""
    mot, r = er.podil(er.hladko(tekst))
    if not r:
        return None
    k = KINETS.search(r)
    r = r[:k.start()] if k and k.start() else r
    pp, out = punkty(r), []
    dm, bulo = {d for _, d in daty(mot) if d}, set()
    for m in DATA.finditer(r):
        s, d = m[0], yak_datu(m[0])
        if d is None:
            out.append((SUPER, 'data', f'{s} – такого дня немає'))
        elif d not in dm and d not in bulo and not (re.search(r'від\s*$', r[:m.start()]) and AKT.search(r[:m.start()])):
            bulo.add(d)
            blyz = min(dm, key=lambda x: abs((x - d).days), default=None)
            out.append((PEREV, 'data_mot', f'{uk(d)}' + (f'; найближча в мотивах – {uk(blyz)}' if blyz and abs((blyz - d).days) <= 3 else '')))
    cm = chysla(mot)
    for s, n in dict((n, (s, n)) for p in pp if not ZBIR.search(p) for s, n in sumy(p)).values():
        if n not in cm:
            out.append((PEREV, 'suma_mot', s.strip()))

    bez = [p for p in pp if BEZ_ROZGL.search(p)]
    zob = [p for p in pp if OBOV.match(p) and not NAKLADNA.search(p)]
    kin = [(m[1].lower(), yak_datu(m[2]), bool(m[3])) for p in bez for m in PO.finditer(p)]
    kin = [x for x in kin if x[1]]
    poch = {d for p in zob if ZOBOV.search(p) for m in Z.finditer(STANOM.sub('', p)) for d in [yak_datu(m[1])] if d}
    if len(kin) == 1 and poch:
        slovo, k, vkl = kin[0]
        dob = {k + dt.timedelta(1)} | ({k} if slovo == 'до' and not vkl else set())
        blyz = min(poch, key=lambda x: abs((x - k).days))
        if not dob & poch and abs((blyz - k).days) <= 62:
            riz = (blyz - k).days
            out.append((SUPER, 'mezha', f'без розгляду – {slovo} {uk(k)}, зобов’язання – з {uk(blyz)}: ' + ('день подвоєно' if riz == 0 else f'період подвоєно, днів: {1 - riz}' if riz < 0 else f'пропущено днів: {riz - 1}')))
    if (bez or RESHTA.search(r)) and ZADOV.search(r) and not CHASTKOVO.search(r):
        out.append((SUPER, 'obsiah', 'є «відмовити» чи «без розгляду» щодо частини вимог, а «частково» немає'))

    for p in zob:
        st = {d for m in STANOM.finditer(p) for d in [yak_datu(m[1])] if d}
        pochatky = [d for m in Z.finditer(STANOM.sub('', p)) for d in [yak_datu(m[1])] if d]
        sichni = {d.year for d in st if (d.day, d.month) == (1, 1) and d.year >= 2020}
        if sichni and pochatky and re.search('перерах', p, re.I) and len(st) == 1:
            pohani = [d for d in pochatky if d.year in sichni and (d.day, d.month) == (1, 1)]
            if pohani:
                out.append((PEREV, 'dovidka', f'довідка станом на 01.01.{min(sichni)}, перерахунок – з {uk(pohani[0])}, а не з 01.02.{min(sichni)}'))
        bez_periodiv = re.sub(rf'(?:з|із)\s+{D}(?:\s*(?:року|р\.))?\s*(?:по|до)\s+{D}', ' ', STANOM.sub('', p), flags=re.I)
        ps = {d for m in Z.finditer(bez_periodiv) for d in [yak_datu(m[1])] if d}
        if len(ps) > 1 and not RIAD_DAT.search(p):
            out.append((PEREV, 'dvi_daty', ', '.join(uk(d) for d in sorted(ps))))
        if VYPLACH.search(p):
            out.append((PEREV, 'vyplach', 'замінити на «нарахувати та виплатити» або пояснити, чому обов’язок на майбутнє'))
        if MZP.search(p) and ST39.search(p):
            out.append((PEREV, 'mzp', 'для ст. 39 – два прожиткові мінімуми для працездатних осіб (ВП ВС, № 240/19227/21)'))
        if ABSTRAKT.search(p):
            out.append((PEREV, 'abstrakt', '«' + ABSTRAKT.search(p)[0] + '»'))
    zal = [x for x in SHABLON.findall(r) if not BEZPECHNI.fullmatch(x)]
    if zal:
        out.append((PEREV, 'duzhky', '; '.join(dict.fromkeys(zal))[:160]))
    return list(dict.fromkeys(out))


def cmd_proiekt(a):
    kod = 0
    for f in a.fail:
        z = perevirka(sa.chytaty(f))
        print(os.path.basename(f))
        if z is None:
            print('  резолютивної частини не знайдено: немає слова «вирішив» чи «ухвалив»', file=sys.stderr)
            kod = 2
            continue
        for s, k, t in sorted(z, key=lambda x: x[0] != SUPER):
            print(f'  {s} {NAZVY[k]}: {t}')
        if not z:
            print('  позначок немає')
        if any(s == SUPER for s, _, _ in z):
            kod = max(kod, 1)
    print('Скрипт шукає за словами: відсутність позначок не означає, що дати, суми й межі вимог правильні.')
    return kod


def cmd_vybirka(a):
    with open(a.vkhid, encoding='utf-8', newline='') as f:
        rr = list(csv.DictReader(f, delimiter='\t'))
    if rr and 'doc_id' not in rr[0]:
        raise ValueError(f'{a.vkhid}: немає стовпця doc_id')
    lich, dok, nemaie, bez, ryadky = collections.Counter(), 0, 0, 0, []
    for r in rr:
        if not re.fullmatch(r'\d{1,12}', r['doc_id'] or ''):
            raise ValueError(f"{a.vkhid}: нецифровий doc_id «{r['doc_id']}»")
        f = os.path.join(a.dir, r['doc_id'] + '.txt')
        if not os.path.exists(f):
            nemaie += 1
            continue
        with open(f, encoding='utf-8', errors='replace') as h:
            z = perevirka(h.read())
        if z is None:
            bez += 1
            continue
        dok += 1
        for k in {k for _, k, _ in z}:
            lich[k] += 1
        lich['✗'] += any(s == SUPER for s, _, _ in z)
        lich['усі'] += bool(z)
        ryadky += [(r['doc_id'], r.get('cause_num', ''), (r.get('adjudication_date') or '')[:10], s, k, t) for s, k, t in z]
    with open(a.out + '.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['doc_id', 'cause_num', 'date', 'poznachka', 'kod', 'poiasnennia'])
        w.writerows(ryadky)
    print(f"Рішень: {dok}; з позначками: {lich['усі']}, зокрема ✗: {lich['✗']}" + f'; без резолютивної частини: {bez}' * bool(bez) + f'; немає тексту: {nemaie}' * bool(nemaie))
    for k, n in NAZVY.items():
        if lich[k]:
            print(f"  {n} ({k}): {lich[k]} ({100 * lich[k] / dok:.1f} %)".replace('.', ',', 1))
    print(f'{a.out}.tsv')
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description='Узгодженість резолютивної частини рішення з мотивами: дати, суми, періоди, обсяг')
    p.add_argument('--versiia', action='version', version=VERSIIA)
    s = p.add_subparsers(dest='cmd', required=True)
    x = s.add_parser('proiekt'); x.add_argument('--fail', nargs='+', required=True); x.set_defaults(f=cmd_proiekt)
    x = s.add_parser('vybirka'); x.add_argument('--in', dest='vkhid', required=True); x.add_argument('--dir', required=True); x.add_argument('--out', default='rezoliutyvna'); x.set_defaults(f=cmd_vybirka)
    a = p.parse_args(argv)
    try:
        return a.f(a)
    except (OSError, ValueError) as e:
        print(f'Помилка: {e}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
