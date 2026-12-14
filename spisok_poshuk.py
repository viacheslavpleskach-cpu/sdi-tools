#!/usr/bin/env python3
"""Пошук в архіві «Список справ, призначених до розгляду» (приватний GitHub viacheslavpleskach-cpu/spisok-sprav-arkhiv):
засідання справи, судді чи суду і справи за учасником — з історією появи, змін і зникнення записів.

Автор: В'ячеслав Плескач. Версія 1.2 (14.12.2026): у --peretyny — позначка «спільні учасники: …» (за всіма
записами обох справ цього дня, без прокуратур як органів) і колонка peretyny_bez_spilnykh — скільки збігів без
спільних учасників. Версія 1.1 (14.12.2026): --peretyny — засідання інших справ того самого судді в тому
самому суді, призначені на той самий час, а з --vikno N — менш ніж за N хв до чи після (за всім архівом, не лише
за вибіркою). Типово 0: у місцевих судах справи про адмінправопорушення стоять щоп'ять хвилин, тож широке вікно
дає десятки «перетинів».
Версія 1.0 (14.12.2026).

Архів зберігає вихідний знімок набору ДСА oddata/513 на 31.10.2026 і щоденні зміни (нове / змінене / зникле).
Скрипт проходить знімок і всі щоденні файли по черзі (контрольні знімки `_checkpoint` пропускає — вони похідні)
і для кожного запису «суд + справа + дата й час засідання» видає: дату засідання, суд, суддів, зал, учасників,
опис, коли запис з'явився в архіві, скільки разів змінювався і коли зник зі списку.

Підготовка (у чаті — інструкція проєкту, п. 3): add_repo (читання) viacheslavpleskach-cpu/spisok-sprav-arkhiv, потім
  git clone --depth 1 https://github.com/viacheslavpleskach-cpu/spisok-sprav-arkhiv /home/claude/spisok-sprav-arkhiv

Приклади (з іншої теки: cd /home/claude && python3 -I /home/claude/sdi-tools/spisok_poshuk.py …):
  spisok_poshuk.py --case "753/304/25"                                # усі засідання справи
  spisok_poshuk.py --storona "Лантратов Дмитро"                       # справи, де є такий учасник
  spisok_poshuk.py --court "Дарницький" --judge "Монін" --from 2026-12-01 --to 2026-12-31 --out monin.tsv
  spisok_poshuk.py --case "753/3860/26" --istoriia                    # кожен рядок змін окремо
  spisok_poshuk.py --case "753/304/25" --peretyny                     # + інші справи судді на той самий час
  spisok_poshuk.py --court "Дарницький" --judge "Монін" --from 2026-12-01 --peretyny --vikno 20 --out p.tsv

Фільтри поєднуються через І: --case (номер справи; кілька — через кому; без пробілів, регістру й кінцевого
суфікса -к, -ц, -а), --storona (кожне слово запиту — початок окремого слова в полі учасників case_involved, у будь-якому
порядку: «Іваненко Іван» не знаходить «Іваненко Петро», а «Дмитро» знаходить і «Дмитрович»; без урахування регістру),
--judge і --court (частина рядка, без урахування регістру), --from/--to (дата засідання, РРРР-ММ-ДД або ДД.ММ.РРРР).

Застереження (Довідник відкритих даних судів, розд. 3): архів — з 31.10.2026, давнішої історії в джерелі немає
(знімок містить і записи з минулими датами, які ДСА ще не прибрала). Зникнення запису не доводить, що засідання
відбулося; засідання, призначені й проведені між двома запусками архіву, туди не потрапили. Учасники — як їх
записав суд (тезки можливі) і це персональні дані: у висновку — лише ті, що стосуються доводів скарги.
"""
import argparse
import csv
import datetime
import glob
import lzma
import os
import re
import sys

VERSIIA = '1.2'
csv.field_size_limit(10 ** 9)
POLIA = ['date', 'judges', 'case', 'court_name', 'court_room', 'case_involved', 'case_description']
ARKHIV = '/home/claude/spisok-sprav-arkhiv'
SLOVO = re.compile(r"[\w'’ʼ-]+")


def case_key(s):
    """Ключ справи, як у protokoly_poshuk.py і edrsr.py: без пробільних символів, малими, без кінцевого суфікса."""
    return re.sub(r'-[^/0-9-]{1,4}$', '', re.sub(r'\s+', '', s or '').lower())


def rizni_slova(tokeny, slova, zainiati=frozenset()):
    """Кожне слово запиту — початок окремого (різного) слова поля учасників, у будь-якому порядку."""
    if not tokeny:
        return True
    t = tokeny[0]
    return any(i not in zainiati and w.startswith(t) and rizni_slova(tokeny[1:], slova, zainiati | {i})
               for i, w in enumerate(slova))


def iso(s, name):
    for f in ('%Y-%m-%d', '%d.%m.%Y'):
        try:
            return datetime.datetime.strptime(s.strip(), f).date()
        except ValueError:
            pass
    sys.exit(f'{name}: не розпізнано дату «{s}» (потрібно РРРР-ММ-ДД або ДД.ММ.РРРР).')


def data_zasidannia(s):
    m = re.match(r'\s*(\d{2})\.(\d{2})\.(\d{4})', s or '')
    return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None


def fajly(repo):
    """Вихідний знімок і щоденні файли в порядку дат; контрольні знімки пропускаються."""
    vsi = glob.glob(os.path.join(repo, 'data', '[0-9][0-9][0-9][0-9]', '[0-9][0-9]', '*.tsv.xz'))
    bazovi = [f for f in vsi if f.endswith('_baseline.tsv.xz')]
    shchodenni = [f for f in vsi if re.search(r'/\d{4}-\d{2}-\d{2}\.tsv\.xz$', f)]
    if not bazovi:
        sys.exit(f'У {repo}/data немає вихідного знімка (*_baseline.tsv.xz). Чи склоновано spisok-sprav-arkhiv?')
    bazovyi = sorted(bazovi)[0]
    pochatok = os.path.basename(bazovyi)[:10]
    return [bazovyi] + sorted(f for f in shchodenni if os.path.basename(f)[:10] > pochatok)


def zibraty(fls, ok, z_istoriieiu=False):
    """Прохід архіву: зведення за записом «суд + справа + дата й час» (або всі рядки змін для --istoriia)."""
    zapysy, istoriia = {}, []
    for f in fls:
        with lzma.open(f, 'rt', encoding='utf-8', newline='') as fh:
            for r in csv.DictReader(fh, delimiter='\t'):
                if not ok(r):
                    continue
                zmina, den = r.get('change', ''), r.get('snapshot_date', '')
                if z_istoriieiu:
                    istoriia.append(r)
                    continue
                k = (r['court_name'], case_key(r['case']), r['date'])
                z = zapysy.get(k)
                if zmina in ('нове', 'вихідний_знімок') or z is None and zmina == 'змінене':
                    if z is None or z['znyklo']:          # перша поява або повернення після зникнення
                        z = zapysy[k] = dict({p: r[p] for p in POLIA}, poiava=den, zmin=0, znyklo='',
                                             povernen=(z['povernen'] + 1) if z else 0)
                    else:
                        z.update({p: r[p] for p in POLIA})
                elif zmina == 'змінене' and z is not None:
                    z.update({p: r[p] for p in POLIA}); z['zmin'] += 1
                elif zmina == 'зникле':
                    if z is None:                          # знімка цього запису у вибірці немає (напр. учасників змінено)
                        z = zapysy[k] = dict({p: r[p] for p in POLIA}, poiava='', zmin=0, znyklo='', povernen=0)
                    z['znyklo'] = den
                # «змінене_було» — попередня версія, у зведенні не потрібна
    return zapysy, istoriia


def chas(s):
    m = re.match(r'\s*(\d{2})\.(\d{2})\.(\d{4})\s+(\d{1,2}):(\d{2})', s or '')
    return datetime.datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)), int(m.group(4)), int(m.group(5))) \
        if m else None


def suddi(s):
    """ПІБ суддів із поля judges («Головуючий суддя: Монін І.В., суддя-доповідач: Монін І.В.») — множина."""
    rez = set()
    for chastyna in re.split(r'[,;]', s or ''):
        imia = chastyna.split(':', 1)[-1]
        imia = re.sub(r'\s+', '', imia).lower().replace('ʼ', "'").replace('’', "'")
        if len(imia) > 2:
            rez.add(imia)
    return rez


def uchasnyky(s):
    """Учасники з поля case_involved: {нормалізоване ім'я: як записано}. Прокуратури як органи не беруться —
    одна окружна прокуратура є майже в усіх кримінальних справах суду."""
    rez = {}
    for chastyna in re.split(r'[,;\n]', s or ''):
        imia = re.sub(r'\s+', ' ', chastyna.split(':', 1)[-1]).strip()
        kliuch = imia.lower().replace('ʼ', "'").replace('’', "'")
        if len(kliuch) >= 5 and 'прокуратур' not in kliuch:
            rez.setdefault(kliuch, imia)
    return rez


def dodaty_peretyny(zapysy, fls, vikno):
    """Колонка peretyny: засідання ІНШИХ справ того самого судді в тому самому суді, призначені на той самий час
    (vikno = 0) або менш ніж за `vikno` хв до чи після (за всіма записами архіву, не лише за вибіркою).
    Зі спільними учасниками (за всіма записами обох справ цього дня) — позначка «спільні учасники: …»: це
    насамперед пов'язані справи або той самий захисник чи представник, а не накладка в розкладі судді."""
    potribni = {(z['court_name'], (z['date'] or '')[:10]) for z in zapysy.values()}
    vsi, _ = zibraty(fls, lambda r: (r['court_name'], (r['date'] or '')[:10]) in potribni)
    za_dnem, uch = {}, {}
    for z in list(vsi.values()) + list(zapysy.values()):
        uch.setdefault((z['court_name'], case_key(z['case'])), {}).update(uchasnyky(z['case_involved']))
    for z in vsi.values():
        za_dnem.setdefault((z['court_name'], (z['date'] or '')[:10]), []).append(z)
    for z in zapysy.values():
        t, s, kl = chas(z['date']), suddi(z['judges']), case_key(z['case'])
        moi = uch.get((z['court_name'], kl), {})
        spysok, pov_iazani = [], 0
        for y in za_dnem.get((z['court_name'], (z['date'] or '')[:10]), []):
            ty = chas(y['date'])
            if t is None or ty is None or case_key(y['case']) == kl or not (s & suddi(y['judges'])):
                continue
            riznytsia = abs((ty - t).total_seconds())
            if riznytsia == 0 or riznytsia < vikno * 60:
                poznaka = ty.strftime('%H:%M')
                if y['znyklo'] and y['znyklo'] < ty.date().isoformat():
                    poznaka += f', зник зі списку {y["znyklo"]} — до дати засідання'
                spilni = sorted(moi[k] for k in set(moi) & set(uch.get((y['court_name'], case_key(y['case'])), {})))
                if spilni:
                    poznaka += '; спільні учасники: ' + ', '.join(spilni)
                spysok.append(f'{y["case"]} ({poznaka})')
        spysok = sorted(set(spysok))
        z['peretyny'] = '; '.join(spysok)
        z['peretyny_bez_spilnykh'] = sum('спільні учасники' not in x for x in spysok)

def filtr(a):
    keys = {case_key(c) for c in a.case.split(',')} if a.case else None
    tokeny = [t.lower() for t in re.split(r"[\s,;]+", a.storona or '') if len(t) > 1]
    judge, court = (a.judge or '').lower(), (a.court or '').lower()
    dfrom = iso(a.dfrom, '--from') if a.dfrom else None
    dto = iso(a.dto, '--to') if a.dto else None

    def ok(r):
        if keys is not None and case_key(r['case']) not in keys:
            return False
        if tokeny:
            if not rizni_slova(tokeny, SLOVO.findall((r['case_involved'] or '').lower())):
                return False
        if judge and judge not in (r['judges'] or '').lower():
            return False
        if court and court not in (r['court_name'] or '').lower():
            return False
        if dfrom or dto:
            d = data_zasidannia(r['date'])
            if d is None or (dfrom and d < dfrom) or (dto and d > dto):
                return False
        return True
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--repo', default=ARKHIV, help=f'клон spisok-sprav-arkhiv (типово {ARKHIV})')
    ap.add_argument('--case', help='номер(и) справи через кому')
    ap.add_argument('--storona', help="учасник справи: прізвище й ім'я (усі слова мають бути в полі учасників)")
    ap.add_argument('--judge'); ap.add_argument('--court')
    ap.add_argument('--from', dest='dfrom'); ap.add_argument('--to', dest='dto')
    ap.add_argument('--istoriia', action='store_true', help='друкувати кожен рядок змін, а не зведення за записом')
    ap.add_argument('--peretyny', action='store_true',
                    help='колонка peretyny: інші справи того самого судді в тому самому суді на той самий час (або в межах --vikno хв)')
    ap.add_argument('--vikno', type=int, default=0, help='вікно для --peretyny, хвилин (типово 0 — лише той самий час)')
    ap.add_argument('--out', help='TSV з усіма колонками')
    ap.add_argument('--max', type=int, default=200, help='рядків на екран (типово 200)')
    a = ap.parse_args()
    if not any([a.case, a.storona, a.judge, a.court, a.dfrom, a.dto]):
        sys.exit('Задайте хоча б один фільтр (--case, --storona, --judge, --court, --from, --to).')
    if not os.path.isdir(os.path.join(a.repo, 'data')):
        sys.exit(f'Немає архіву {a.repo}. Спершу add_repo (читання) viacheslavpleskach-cpu/spisok-sprav-arkhiv і '
                 f'git clone --depth 1 https://github.com/viacheslavpleskach-cpu/spisok-sprav-arkhiv {a.repo}')
    ok = filtr(a)
    fls = fajly(a.repo)

    if a.istoriia and a.peretyny:
        sys.exit('--peretyny працює зі зведенням за записом, а не з --istoriia.')
    zapysy, istoriia = zibraty(fls, ok, a.istoriia)
    if a.peretyny:
        dodaty_peretyny(zapysy, fls, a.vikno)

    ostannii = os.path.basename(fls[-1])[:10]
    pochatok = os.path.basename(fls[0])[:10]
    if a.istoriia:
        kol = ['snapshot_date', 'change'] + POLIA
        rows = istoriia
    else:
        kol = ['date', 'case', 'court_name', 'judges', 'court_room', 'case_involved', 'case_description',
               'poiava', 'zmin', 'znyklo', 'povernen'] + (['peretyny', 'peretyny_bez_spilnykh'] if a.peretyny else [])
        rows = sorted(zapysy.values(), key=lambda z: (z['court_name'], case_key(z['case']),
                                                       data_zasidannia(z['date']) or datetime.date.min, z['date']))
    pidsumok = (f'Знайдено {len(rows)} {"рядків змін" if a.istoriia else "записів засідань"} '
                f'(архів spisok-sprav-arkhiv: {pochatok} – {ostannii}, файлів {len(fls)}; spisok_poshuk.py {VERSIIA}).')
    if a.out:
        with open(a.out, 'w', encoding='utf-8', newline='') as fh:
            w = csv.writer(fh, delimiter='\t', lineterminator='\n')
            w.writerow(kol)
            for z in rows:
                w.writerow([str(z.get(c, '')).replace('\t', ' ').replace('\r', ' ').replace('\n', ' ') for c in kol])
        print(f'{pidsumok} Записано у {a.out}.')
    else:
        print('\t'.join(kol))
        for z in rows[:a.max]:
            print('\t'.join(str(z.get(c, '')).replace('\n', ' ')[:160] for c in kol))
        if len(rows) > a.max:
            print(f'… показано {a.max} з {len(rows)}; усі — з --out.')
        print(pidsumok)
    print('Архів — з 31.10.2026 (давнішої історії списку засідань у відкритих даних немає); «znyklo» — день, коли '
          'запис зник зі списку: це не доводить, що засідання відбулося. Учасники — персональні дані: у висновку лише '
          'ті, що стосуються доводів скарги.')
    if a.peretyny:
        print(f'Перетини ({"той самий час" if a.vikno == 0 else f"вікно {a.vikno} хв"}) — за записами списку, а не за фактом засідань: запис іншої справи міг '
              'лишитися з минулою датою або засідання перенесли без зникнення запису; у висновок — лише підтверджене '
              'ухвалами, журналами чи поясненнями судді. «Спільні учасники» — насамперед пов\'язані справи (об\'єднані '
              'провадження) або той самий захисник чи представник; peretyny_bez_spilnykh — збіги без спільних учасників.')


if __name__ == '__main__':
    main()
