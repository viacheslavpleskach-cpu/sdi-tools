#!/usr/bin/env python3
"""okhoplennia_kalendaria.py — чи є в календарі норм питання, через які апеляція скасовує нові рішення. Версія 1.0 (26.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 466 (аудит напрямів КОАС). Охоплення календаря 83 % пораховано на тих самих справах, з яких
його складено; на 60 нових скасуваннях вийшло 74–76 %. Скрипт готує таку перевірку щомісяця. Таблиці він не змінює.

  1. python3 -I okhoplennia_kalendaria.py vidbir --tablytsia kalendar.xlsx --in sk_masovi.tsv sk_inshi.tsv --dir texts [--maks 40] [--out okhoplennia]
        --in — скасовані рішення (zvedennia_koas.py vidbir; стовпець doc_id), --dir — тексти постанов (edrsr_vybirka.py texts).
        Понад --maks справ — випадкова вибірка, однакова для тих самих даних. Результат: <out>.md — мотиви кожної постанови
        й найближчі рядки календаря; <out>_kody.tsv — порожні коди
  2. Прочитати мотиви й записати код у стовпець kod: «є» — питання є в календарі; «немає» — помилка в нормі, а питання немає;
     «спірно»; «інше» — помилка не в нормі (межі вимог, відповідач, склад суду, дата, підсудність, оцінка доказів). Для «немає» — тему в стовпець tema
  3. python3 -I okhoplennia_kalendaria.py pidsumok --kody okhoplennia_kody.tsv
        частка охоплення з межами 95 % (Вілсон) і перелік прогалин; «інше» у частку не входить

Як дібрано рядки. «Названо в постанові» — у тексті є справа зі стовпця «Справа №» цього рядка. «За словами» — збіг слів рядка (питання,
норма, правило) з мотивами, рідкісні слова важать більше. Обидві ознаки — лише підказка, де шукати: код ставить той, хто прочитав мотиви.
Перевірка 26.12.2026 на 60 постановах із відомим кодом — у README; порога, за яким можна було б не читати, немає.

Коди виходу: 0 — зроблено; 1 — у файлі кодів є незаповнені чи невідомі; 2 — бракує вхідних даних.
Межі. Читається автоматичний витяг мотивів, а не вся постанова: якщо його не досить, відкрити посилання. Аркуші «Не цитувати», «Редакції»,
«Перевірка», «Показники», «Стежити» до добору не входять; «Розбіжності» — входять.
"""
import argparse, csv, math, os, random, re, sys

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)
import kliuch_spravy as ks  # noqa: E402
import perevirka_posylan as pp  # noqa: E402

VERSIIA = '1.0'
KODY = ('є', 'немає', 'спірно', 'інше')
NE_ARKUSHI = ('про таблицю', 'не цитувати', 'редакції', 'перевірка', 'показники', 'стежити', 'dropdown')
STOVPTSI = ('тема', 'питання', 'норма', 'правило', 'позиція', 'період', 'ризик', 'підхід', 'для рішення')
SLOVO = re.compile(r"[а-яіїєґ][а-яіїєґ'’`]{3,}|\d{3,4}(?:-[а-яivxl]+)?", re.I)
STOP = set('який яка яке які його цього якщо може бути були було через після справа справі суду судом лише коли щодо також період увесь чинна колегія палата'.split())
POMYLKA = re.compile(r"помилков|не\s+врахува|не\s+звернув|передчасн|не\s+погоджу|вийшов\s+за\s+меж|поза\s+увагою|не\s+з.ясува|неправильн|безпідставн|не\s+підляга|хибн|не\s+відповіда", re.I)
ZAHALNE = re.compile(r"Консультативн\w+\s+рад|Серявін|Проніна|Ruiz|Ґарсія|Hirvisaari|підстав\w+\s+для\s+скасування\s+судового\s+рішення|набирає\s+законної\s+сили|не\s+погоджуючись", re.I)


class Nemaie(Exception):
    """Бракує вхідних даних."""


def korin(slovo):
    s = slovo.lower().replace('’', "'").replace('`', "'")
    return s if s[0].isdigit() else s[:6]


def slova(tekst):
    return {korin(w) for w in SLOVO.findall(tekst) if w.lower() not in STOP}


def riadky_kalendaria(shliakh):
    """[{de, pytannia, spravy, slova}]"""
    import openpyxl
    out = []
    for ws in openpyxl.load_workbook(shliakh, data_only=True).worksheets:
        if ws.title.lower().startswith(NE_ARKUSHI):
            continue
        sh = None
        for r in ws.iter_rows(values_only=True):
            v = [str(x) if x is not None else '' for x in r]
            n = [x.strip().lower() for x in v]
            if sh is None:
                if 'питання' in n:
                    sh = n
                continue
            if not any(v):
                continue
            pyt = v[sh.index('питання')]
            tekst = ' '.join(x for x, s in zip(v, sh) if s.startswith(STOVPTSI))
            out.append(dict(de=f"{ws.title}, № {re.sub(r'[.]0$', '', v[0])}", pytannia=pyt, spravy={pp.kliuch_porivniannia(s) for x in v for s in pp.spravy(x)}, slova=slova(ws.title + ' ' + tekst)))
    if not out:
        raise Nemaie(f'{shliakh}: аркушів зі стовпцем «Питання» немає')
    return out


def motyvy(tekst, skilky=5, dovzhyna=450):
    """Абзаци, де апеляція називає помилку першої інстанції; останні — найважливіші."""
    a = [re.sub(r'\s+', ' ', x).strip() for x in tekst.replace('\xa0', ' ').split('\n')]
    d = [x for x in a if len(x) > 60 and POMYLKA.search(x) and not ZAHALNE.search(x) and re.search(r'перш\w+\s+інстанц|колегі|апеляц', x)]
    return [x if len(x) <= dovzhyna else x[:dovzhyna] + '…' for x in d[-skilky:]]


def rezoliutsiia(tekst, dovzhyna=500):
    t = re.sub(r'\s+', ' ', tekst)
    m = list(re.finditer(r'П\s?О\s?С\s?Т\s?А\s?Н\s?О\s?В\s?И\s?(?:В|Л\s?А)\b|УХВАЛИ(?:В|ЛА)\b', t))
    r = t[m[-1].end():] if m else t[-1500:]
    r = re.sub(r'^[\s:]*Апеляційн\w+\s+скарг\w+.{0,260}?(?:задовольнити(?:\s+частково)?|без\s+задоволення)\s*\.?', '', r)
    return r[:dovzhyna].strip(' :')


def kandydaty(tekst, kal, skilky=3):
    """([рядки, чию справу названо], [рядки за словами])"""
    nazvani = {pp.kliuch_porivniannia(s) for s in pp.spravy(tekst)}
    za_spravoiu = [r for r in kal if r['spravy'] & nazvani]
    n = len(kal)
    chastota = {}
    for r in kal:
        for w in r['slova']:
            chastota[w] = chastota.get(w, 0) + 1
    u = slova(' '.join(motyvy(tekst, 12, 2000)) or tekst)
    ots = []
    for r in kal:
        vaha = sum(math.log(n / chastota[w]) for w in r['slova'] & u)
        ots.append((vaha / math.sqrt(sum(math.log(n / chastota[w]) for w in r['slova']) or 1), r))
    ots.sort(key=lambda x: -x[0])
    return za_spravoiu, [r for v, r in ots[:skilky] if v > 0]


def tsv(shliakh):
    if not os.path.isfile(shliakh):
        raise Nemaie(f'немає файла {shliakh}')
    csv.field_size_limit(10 ** 8)
    with open(shliakh, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def k_vidbir(a):
    kal = riadky_kalendaria(a.tablytsia)
    usi = {}
    for s in a.vkhid:
        for r in tsv(s):
            if not r.get('doc_id'):
                raise Nemaie(f'{s}: немає стовпця doc_id')
            usi.setdefault(r['doc_id'], r)
    if not usi:
        raise Nemaie('скасувань у вхідних файлах немає')
    nomery = sorted(usi, key=int)
    vybir = sorted(random.Random(len(nomery) * 7919 + int(nomery[0])).sample(nomery, a.maks), key=int) if len(nomery) > a.maks else nomery
    o, kody, bez_tekstu = [], [], []
    for i in vybir:
        r, p = usi[i], os.path.join(a.teksty, f'{i}.txt')
        sprava = r.get('cause_num') or r.get('case') or r.get('sprava') or '?'
        kody.append(dict(doc_id=i, sprava=sprava, kod='', tema=''))
        if not os.path.isfile(p):
            bez_tekstu.append(sprava)
            continue
        with open(p, encoding='utf-8', errors='replace') as f:
            t = f.read()
        za, sl = kandydaty(t, kal)
        o += [f"## № {sprava}", f"https://reyestr.court.gov.ua/Review/{i}", '', 'Мотиви:', *([f'- {x}' for x in motyvy(t)] or ['- витягу немає: відкрити текст']), '',
              f'Результат: {rezoliutsiia(t)}', '',
              'Названо в постанові: ' + ('; '.join(f"{x['de']} ({x['pytannia']})" for x in za[:6]) or 'жодної справи з календаря'),
              'За словами: ' + ('; '.join(f"{x['de']} ({x['pytannia']})" for x in sl) or '–'), '']
    shapka = ['# Охоплення календаря: що прочитати', '', f'okhoplennia_kalendaria.py {VERSIIA}. Скасувань: {len(nomery)}; у добірці: {len(vybir)}' + (' (випадкова вибірка)' if len(vybir) < len(nomery) else '') + f'; рядків календаря: {len(kal)}.'
              + (f" Без тексту: {', '.join(bez_tekstu)}." if bez_tekstu else ''), '', 'Мотиви — автоматичний витяг, рядки календаря — підказка. Код ставить той, хто прочитав.', '']
    with open(a.out + '.md', 'w', encoding='utf-8') as f:
        f.write('\n'.join(shapka + o))
    with open(a.out + '_kody.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['doc_id', 'sprava', 'kod', 'tema'], delimiter='\t')
        w.writeheader()
        w.writerows(kody)
    print('\n'.join(shapka[2:3]) + f'\n{a.out}.md, {a.out}_kody.tsv')
    return 0


def vilson(k, n, z=1.96):
    if not n:
        return 0.0, 0.0
    p, d = k / n, 1 + z * z / n
    c, h = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / d), min(1.0, (c + h) / d)


def k_pidsumok(a):
    rr = tsv(a.kody)
    pohani = [r.get('sprava') or r.get('doc_id') or '?' for r in rr if (r.get('kod') or '').strip().lower() not in KODY]
    if not rr or pohani:
        print(f"Коду немає або він невідомий ({len(pohani)}): {', '.join(pohani[:20])}. Допустимі: {', '.join(KODY)}." if rr else 'Файл кодів порожній.', file=sys.stderr)
        return 1
    k = {x: [r for r in rr if r['kod'].strip().lower() == x] for x in KODY}
    n = len(rr) - len(k['інше'])
    ye = len(k['є'])
    if not n:
        print(f'Помилок у застосуванні норми серед {len(rr)} скасувань немає: охоплення не рахується.')
        return 0
    d, v = vilson(ye, n)
    s = f"Охоплення: {ye} з {n} ({ye / n:.0%}; межі 95 % — {d:.0%}–{v:.0%})"
    if k['спірно']:
        s += f"; зі спірними — {(ye + len(k['спірно'])) / n:.0%}"
    print(s + f". Помилка не в нормі: {len(k['інше'])} з {len(rr)}." + (' Менше 30 справ: частку місяця не порівнювати, додати до попередніх місяців.' if n < 30 else ''))
    for r in k['немає']:
        print(f"- немає в календарі: {(r.get('tema') or 'тему не названо').strip()} (№ {r['sprava']}, https://reyestr.court.gov.ua/Review/{r['doc_id']})")
    return 0


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--version', action='version', version=VERSIIA)
    s = a.add_subparsers(dest='kom', required=True)
    v = s.add_parser('vidbir', help='мотиви скасувань і найближчі рядки календаря')
    v.add_argument('--tablytsia', required=True)
    v.add_argument('--in', dest='vkhid', nargs='+', required=True)
    v.add_argument('--dir', dest='teksty', required=True)
    v.add_argument('--maks', type=int, default=40)
    v.add_argument('--out', default='okhoplennia')
    v.set_defaults(f=k_vidbir)
    p = s.add_parser('pidsumok', help='частка охоплення за кодами')
    p.add_argument('--kody', required=True)
    p.set_defaults(f=k_pidsumok)
    x = a.parse_args(argv)
    if x.kom == 'vidbir' and x.maks < 1:
        a.error('--maks має бути додатним')
    try:
        return x.f(x)
    except Nemaie as e:
        print(f'ПОМИЛКА: {e}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
