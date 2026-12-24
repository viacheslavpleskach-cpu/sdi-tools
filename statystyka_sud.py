#!/usr/bin/env python3
"""Стабільність рішень місцевого суду за даними судової статистики ДСА (форми 2-ц, 2-а, 2-к, 2-п, 2-г, 2020–2025).

python3 statystyka_sud.py "Київський районний суд м. Одеси"            # усі роки й види актів
python3 statystyka_sud.py "Барський" --rik 2025 --yur цивільна          # один рік, одна юрисдикція
Дані: Стабільність_рішень_суди_2020-2025.csv (поруч зі скриптом або --csv шлях).

1.1 (29.11.2026): перейменовані суди — одна історія під чинною назвою: пари з Перейменування_судів_за_Законом_4273-IX.csv
(поруч зі скриптом; --pary шлях; --bez-pereimenuvan вимикає); суд шукається і за старою, і за новою назвою, роки під
старою назвою позначаються в таблиці. Раніше за чинною назвою знаходився лише 2025 рік (103 зі 106 перейменованих судів).
1.2 (24.12.2026; повний аудит 23.12.2026, № 22, 23): суд є, а даних за --rik, --yur чи --akt немає — так і сказано, з переліком наявних
(раніше — «Суд не знайдено»); абзац для висновку — за зводом редагування: тире «–», «міста Києва», чотирицифрові числа без пробілу.
1.3 (24.12.2026; реєстр пропозицій, № 367): апостроф в абзаці — ’.

Автор: В'ячеслав Плескач.
"""
import argparse, csv, os, re, sys
from collections import defaultdict

ROD = {'цивільна': 'у цивільних справах', 'адміністративна': 'в адміністративних справах', 'кримінальна': 'у кримінальних провадженнях',
       'адмінправопорушення': 'у справах про адміністративні правопорушення', 'господарська': 'у господарських справах'}
PL = {'рішення': ('рішення', 'рішення', 'рішень'), 'вироки': ('вирок', 'вироки', 'вироків'), 'постанови': ('постанову', 'постанови', 'постанов')}
def pl(n, akt):
    n = int(n or 0); f = PL[akt]
    if n % 10 == 1 and n % 100 != 11: return f'{n0(n)} {f[0]}'
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14: return f'{n0(n)} {f[1]}'
    return f'{n0(n)} {f[2]}'
AKT = {'рішення': 'рішень', 'ухвали': 'ухвал', 'вироки': 'вироків', 'постанови': 'постанов',
       'ухвали (суд. провадження)': 'ухвал (судове провадження)', 'ухвали слідчих суддів': 'ухвал слідчих суддів'}

def norm(x):
    x = x.lower().replace('’', "'").replace('`', "'")
    x = re.sub(r'\bміста\b', 'м.', x); x = re.sub(r'м\.\s*', 'м. ', x)
    x = re.sub(r'\bсуд\b', '', x); return re.sub(r'\s+', ' ', x).strip()

def kk(x):
    """Ключ для зведення перейменувань: norm() + без області в назвах районних судів у містах."""
    x = norm(x)
    if ' м. ' in x:
        x = re.sub(r" [а-яіїєґ'-]+(?:ської|цької|зької) області$", '', x)
    return x

def renames(path):
    """{ключ старої назви: ключ нової} за переліком перейменувань (Закон № 4273-IX)."""
    if not path or not os.path.exists(path): return {}
    with open(path, encoding='utf-8-sig') as fh:
        m = {kk(r['стара назва']): kk(r['нова назва']) for r in csv.DictReader(fh, delimiter=';') if r.get('стара назва')}
    for k in list(m):                                   # ланцюжки перейменувань
        seen = {k}
        while m[k] in m and m[k] not in seen:
            seen.add(m[k]); m[k] = m[m[k]]
    return m

def num(v):
    try: return float(v)
    except (TypeError, ValueError): return None

def pct(v): return ('%.1f' % v).replace('.', ',') + ' %' if v is not None else '—'
def n0(v):
    """Розряди — пробілом від п'яти цифр (звід, 4.6): 2562, 17 000."""
    if v is None: return '—'
    v = int(v)
    return '{:,}'.format(v).replace(',', ' ') if abs(v) >= 10000 else str(v)

def dlia_tekstu(s):
    """Готовий абзац — за зводом (4.2, 4.5, 4.9): «–» замість «—», апостроф ’, «міста» замість «м.»."""
    return re.sub(r'\bм\.\s*(?=[А-ЯІЇЄҐ])', 'міста ', s.replace('—', '–').replace("'", '’'))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('sud'); ap.add_argument('--rik'); ap.add_argument('--yur'); ap.add_argument('--akt')
    ap.add_argument('--csv', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Стабільність_рішень_суди_2020-2025.csv'))
    ap.add_argument('--pary', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Перейменування_судів_за_Законом_4273-IX.csv'))
    ap.add_argument('--bez-pereimenuvan', action='store_true')
    a = ap.parse_args()
    q = norm(a.sud).split()
    ren = {} if a.bez_pereimenuvan else renames(a.pary)
    data = list(csv.DictReader(open(a.csv, encoding='utf-8-sig')))
    for r in data:
        k = kk(r['суд_ключ'])
        r['_old'] = k in ren
        r['суд_ключ'] = ren.get(k, k) if ren else r['суд_ключ']
        r['_orig'] = k
    hit = lambda key: all(any(w.startswith(t) for w in key.split()) for t in q)
    keys_hit = {r['суд_ключ'] for r in data if hit(r['суд_ключ']) or hit(r['_orig'])}
    rows = [r for r in data if r['суд_ключ'] in keys_hit]
    allrows = list(rows)
    if not allrows: sys.exit('Суд не знайдено. Спробуйте коротший фрагмент назви (напр. «Барський»).')
    if a.rik: rows = [r for r in rows if r['рік'] == a.rik]
    if a.yur: rows = [r for r in rows if r['юрисдикція'].startswith(a.yur)]
    if a.akt: rows = [r for r in rows if r['вид_акта'].startswith(a.akt)]
    if not rows:
        ye = lambda k: ', '.join(sorted({r[k] for r in allrows}))
        umovy = ', '.join(f'{n} «{v}»' for n, v in (('--rik', a.rik), ('--yur', a.yur), ('--akt', a.akt)) if v)
        sys.exit(f"Суд знайдено ({'; '.join(sorted({r['суд'] for r in allrows})[:5])}), але даних за умовами {umovy} немає. "
                 f"Є: роки — {ye('рік')}; юрисдикції — {ye('юрисдикція')}; акти — {ye('вид_акта')}.")
    names = sorted({r['суд'] for r in rows})
    keys = sorted({r['суд_ключ'] for r in rows})
    if len(keys) > 1:
        print('Знайдено кілька судів — уточніть назву:'); [print('  ', k) for k in keys]; return
    print('Суд:', ' / '.join(names), '| регіон:', rows[0]['регіон'])
    old = sorted({(r['суд'], r['рік']) for r in allrows if r['_old']})
    if old:
        yrs = {}
        for n_, y in old: yrs.setdefault(n_, []).append(y)
        print('Попередня назва (перейменування за Законом № 4273-IX): ' + '; '.join(f"{n_} — {min(y)}–{max(y)}" for n_, y in yrs.items()))
    print('%-5s %-20s %-26s %9s %9s %9s %9s %9s %9s %s' % ('рік', 'юрисдикція', 'вид акта', 'перегл.', 'скас.', 'змін.', '% скас.', 'регіон %', 'Україна %', 'місце в регіоні'))
    for r in sorted(rows, key=lambda r: (r['юрисдикція'], r['вид_акта'], r['рік'])):
        print('%-5s %-20s %-26s %9s %9s %9s %9s %9s %9s %s' % (r['рік'], r['юрисдикція'], r['вид_акта'], n0(num(r['переглянуто'])), n0(num(r['скасовано'])),
              n0(num(r['змінено'])), pct(num(r['частка_скасованих_%'])), pct(num(r['регіон_скасовано_%'])), pct(num(r['Україна_скасовано_%'])),
              '%s з %s' % (r['ранг_у_регіоні'].replace('.0', ''), r['судів_у_регіоні'])) + ('  [стара назва]' if r['_old'] else ''))
    last = max(r['рік'] for r in rows)
    nice = max((r['суд'] for r in allrows if ' суд ' in ' ' + r['суд'] + ' '), key=lambda s: (s in [x['суд'] for x in rows if x['рік'] == max(y['рік'] for y in allrows)], len(s)), default=names[0])
    reg = rows[0]['регіон']
    reg_g = {'м. Київ': 'м. Києва', 'Автономна Республіка Крим': 'Автономної Республіки Крим', 'м. Севастополь': 'м. Севастополя'}.get(
        reg, re.sub(r'ська область$', 'ської області', re.sub(r'цька область$', 'цької області', re.sub(r'зька область$', 'зької області', reg))))
    print('\nЧернетка абзацу (останній рік, основні акти; перевірити й адаптувати):')
    for r in rows:
        if r['рік'] != last or r['вид_акта'] not in ('рішення', 'вироки', 'постанови'): continue
        form = {'цивільна': '2-ц', 'адміністративна': '2-а', 'кримінальна': '2-к', 'адмінправопорушення': '2-п', 'господарська': '2-г'}[r['юрисдикція']]
        print(dlia_tekstu(f"За даними судової статистики Державної судової адміністрації України (форма № {form} за {last} рік), {ROD[r['юрисдикція']]} "
              f"апеляційною інстанцією переглянуто {pl(num(r['переглянуто']), r['вид_акта'])} суду ({nice}), з них скасовано {pl(num(r['скасовано']), r['вид_акта'])} "
              f"({pct(num(r['частка_скасованих_%']))}), змінено — {n0(num(r['змінено']))}. Середня частка скасованих {AKT[r['вид_акта']]} місцевих судів "
              f"{reg_g} становила {pct(num(r['регіон_скасовано_%']))}, по Україні — {pct(num(r['Україна_скасовано_%']))}; за цим показником суд посідав "
              f"{r['ранг_у_регіоні'].replace('.0', '')} місце серед {r['судів_у_регіоні']} судів регіону (1 — найбільша частка скасованих).\n"))

if __name__ == '__main__':
    main()
