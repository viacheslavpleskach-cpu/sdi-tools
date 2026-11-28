#!/usr/bin/env python3
"""Стабільність рішень місцевого суду за даними судової статистики ДСА (форми 2-ц, 2-а, 2-к, 2-п, 2-г, 2020–2025).

python3 statystyka_sud.py "Київський районний суд м. Одеси"            # усі роки й види актів
python3 statystyka_sud.py "Барський" --rik 2025 --yur цивільна          # один рік, одна юрисдикція
Дані: Стабільність_рішень_суди_2020-2025.csv (поруч зі скриптом або --csv шлях).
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

def num(v):
    try: return float(v)
    except (TypeError, ValueError): return None

def pct(v): return ('%.1f' % v).replace('.', ',') + ' %' if v is not None else '—'
def n0(v): return '{:,}'.format(int(v)).replace(',', ' ') if v is not None else '—'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('sud'); ap.add_argument('--rik'); ap.add_argument('--yur'); ap.add_argument('--akt')
    ap.add_argument('--csv', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Стабільність_рішень_суди_2020-2025.csv'))
    a = ap.parse_args()
    q = norm(a.sud).split()
    rows = [r for r in csv.DictReader(open(a.csv, encoding='utf-8-sig'))
            if all(any(w.startswith(t) for w in r['суд_ключ'].split()) for t in q)]
    allrows = list(rows)
    if a.rik: rows = [r for r in rows if r['рік'] == a.rik]
    if a.yur: rows = [r for r in rows if r['юрисдикція'].startswith(a.yur)]
    if a.akt: rows = [r for r in rows if r['вид_акта'].startswith(a.akt)]
    if not rows: sys.exit('Суд не знайдено. Спробуйте коротший фрагмент назви (напр. «Барський»).')
    names = sorted({r['суд'] for r in rows})
    keys = sorted({r['суд_ключ'] for r in rows})
    if len(keys) > 1:
        print('Знайдено кілька судів — уточніть назву:'); [print('  ', k) for k in keys]; return
    print('Суд:', ' / '.join(names), '| регіон:', rows[0]['регіон'])
    print('%-5s %-20s %-26s %9s %9s %9s %9s %9s %9s %s' % ('рік', 'юрисдикція', 'вид акта', 'перегл.', 'скас.', 'змін.', '% скас.', 'регіон %', 'Україна %', 'місце в регіоні'))
    for r in sorted(rows, key=lambda r: (r['юрисдикція'], r['вид_акта'], r['рік'])):
        print('%-5s %-20s %-26s %9s %9s %9s %9s %9s %9s %s' % (r['рік'], r['юрисдикція'], r['вид_акта'], n0(num(r['переглянуто'])), n0(num(r['скасовано'])),
              n0(num(r['змінено'])), pct(num(r['частка_скасованих_%'])), pct(num(r['регіон_скасовано_%'])), pct(num(r['Україна_скасовано_%'])),
              '%s з %s' % (r['ранг_у_регіоні'].replace('.0', ''), r['судів_у_регіоні'])))
    last = max(r['рік'] for r in rows)
    nice = max((r['суд'] for r in allrows if ' суд ' in ' ' + r['суд'] + ' '), key=lambda s: (s in [x['суд'] for x in rows if x['рік'] == max(y['рік'] for y in allrows)], len(s)), default=names[0])
    reg = rows[0]['регіон']
    reg_g = {'м. Київ': 'м. Києва', 'Автономна Республіка Крим': 'Автономної Республіки Крим', 'м. Севастополь': 'м. Севастополя'}.get(
        reg, re.sub(r'ська область$', 'ської області', re.sub(r'цька область$', 'цької області', re.sub(r'зька область$', 'зької області', reg))))
    print('\nЧернетка абзацу (останній рік, основні акти; перевірити й адаптувати):')
    for r in rows:
        if r['рік'] != last or r['вид_акта'] not in ('рішення', 'вироки', 'постанови'): continue
        form = {'цивільна': '2-ц', 'адміністративна': '2-а', 'кримінальна': '2-к', 'адмінправопорушення': '2-п', 'господарська': '2-г'}[r['юрисдикція']]
        print(f"За даними судової статистики Державної судової адміністрації України (форма № {form} за {last} рік), {ROD[r['юрисдикція']]} "
              f"апеляційною інстанцією переглянуто {pl(num(r['переглянуто']), r['вид_акта'])} суду ({nice}), з них скасовано {pl(num(r['скасовано']), r['вид_акта'])} "
              f"({pct(num(r['частка_скасованих_%']))}), змінено — {n0(num(r['змінено']))}. Середня частка скасованих {AKT[r['вид_акта']]} місцевих судів "
              f"{reg_g} становила {pct(num(r['регіон_скасовано_%']))}, по Україні — {pct(num(r['Україна_скасовано_%']))}; за цим показником суд посідав "
              f"{r['ранг_у_регіоні'].replace('.0', '')} місце серед {r['судів_у_регіоні']} судів регіону (1 — найбільша частка скасованих).\n")

if __name__ == '__main__':
    main()
