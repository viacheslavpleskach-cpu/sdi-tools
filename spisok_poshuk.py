#!/usr/bin/env python3
"""Пошук в архіві «Список справ, призначених до розгляду» (приватний GitHub viacheslavpleskach-cpu/spisok-sprav-arkhiv):
засідання справи, судді чи суду і справи за учасником — з історією появи, змін і зникнення записів.

Автор: В'ячеслав Плескач. Версія 1.7.0 (24.12.2026; повний аудит 23.12.2026, № 1, 2, 6): --judge — за особою, а не за підрядком:
«Вигаданко С.В.», «Вигаданко С. В.» і «Вигаданко Сергій Володимирович» дають той самий результат (раніше повне ПІБ — 0 записів без попередження),
а «Вигаданко» не знаходить «Невигаданко»; --case приймає «№ …», «справа № …» і роздільник «;», про номери без записів —
попередження; переставлені --from і --to повертаються на місце. Версія 1.6.0 (23.12.2026; реєстр пропозицій, № 360): у «МЕЖАХ ПЕРЕВІРКИ» — усі дні без змін, а не
лише ті, де немає файла: порожні щоденні файли (05, 10, 11.11.2026) раніше вважалися перевіреними; причини й дні з
імовірно неповним знімком — з data/nepovni_dni.csv архіву. Версія 1.5.0 (22.12.2026): --court приймає і код суду ЄДРСР (раніше код мовчки давав 0 записів);
«м.» і «міста», різні апострофи рівнозначні; якщо такого суду в архіві немає або назві відповідають кілька судів — попередження.
Версія 1.4.1 (21.12.2026; аудит ЄДРСР, рецензія раунду 3, № 34): невідомий початок
версії запису не підтверджує перетину (раніше вважався найранішою датою). Версія 1.4.0 (20.12.2026): ключ справи версії 2 — спільний kliuch_spravy.py (будь-яке тире — «-»; незалежний аудит ЄДРСР № 10); блок «МЕЖІ ПЕРЕВІРКИ» в кінці
виводу і з --out — <out>.pidsumok.json (mezhi_perevirky: що запитано, перевірений період архіву й коміт клону, пропущені
щоденні файли, дні після останнього файла, період до вихідного знімка; запис 188, клас Mezhi з kesh_perevirka.py).
Версія 1.3.0 (20.12.2026; незалежний аудит ЄДРСР, № 2 і 3): фільтри за суддею й учасником
(--judge, --storona) діють після відтворення ПОВНОЇ історії запису — раніше рядки зміни на іншого суддю й зникнення
відкидалися до зведення, і запис судді А, замінений на суддю Б і потім зниклий, показувався як чинний запис А без змін.
Тепер типово видаються записи, чия ОСТАННЯ версія відповідає фільтру; --mynuli — також записи, де суддя чи учасник був
лише в попередній версії (колонка zbig). Колонка versii — період кожної версії («з … по …: суддя»).
--peretyny зараховує лише записи, що були в списку одночасно (спільний період видимості версій) і мали тоді спільного
суддю; збіги часу без спільного знімка — окремо, колонка peretyny_bez_spilnoho_znimka. Спільні учасники — лише з версій,
чинних у спільний період, і лише записів того самого дня (раніше — з усіх записів справи за всі дні).
Версія 1.2 (14.12.2026): у --peretyny — позначка «спільні учасники: …» (за всіма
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
import difflib
import glob
import lzma
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kliuch_spravy as ks  # noqa: E402  (аудит ЄДРСР № 10: ключ справи версії 2)
import kesh_perevirka as kp  # noqa: E402  (1.4.0: межі перевірки — запис 188)

VERSIIA = '1.7.0'
csv.field_size_limit(10 ** 9)
POLIA = ['date', 'judges', 'case', 'court_name', 'court_room', 'case_involved', 'case_description']
ARKHIV = '/home/claude/spisok-sprav-arkhiv'
SLOVO = re.compile(r"[\w'’ʼ-]+")


def case_key(s):
    """Ключ справи, як у protokoly_poshuk.py і edrsr.py: без пробільних символів, малими, без кінцевого суфікса."""
    return ks.kliuch(s)        # 1.4.0 (аудит № 10): ключ версії 2 — kliuch_spravy.py (тире нормалізуються)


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


def kliuch_zapysu(r):
    return (r['court_name'], case_key(r['case']), r['date'])


def zibraty(fls, ok, z_istoriieiu=False):
    """Прохід архіву: зведення за записом «суд + справа + дата й час» (або всі рядки змін для --istoriia).
    1.3.0: у кожного запису — перелік версій versii [{поля…, vid, do}]: vid — день появи версії, do — день, з якого
    її вже немає (заміна чи зникнення; порожньо — чинна на останній день архіву)."""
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
                k = kliuch_zapysu(r)
                z = zapysy.get(k)
                polia = {p: r[p] for p in POLIA}
                if zmina in ('нове', 'вихідний_знімок') or z is None and zmina == 'змінене':
                    if z is None or z['znyklo']:          # перша поява або повернення після зникнення
                        versii = z['versii'] if z else []
                        z = zapysy[k] = dict(polia, poiava=den, zmin=0, znyklo='',
                                             povernen=(z['povernen'] + 1) if z else 0, versii=versii)
                        versii.append(dict(polia, vid=den, do=''))
                    else:
                        z.update(polia)
                        nova_versiia(z, polia, den)
                elif zmina == 'змінене' and z is not None:
                    z.update(polia); z['zmin'] += 1
                    nova_versiia(z, polia, den)
                elif zmina == 'зникле':
                    if z is None:                          # появи цього запису в архіві немає
                        z = zapysy[k] = dict(polia, poiava='', zmin=0, znyklo='', povernen=0,
                                             versii=[dict(polia, vid='', do='')])
                    if z['versii'] and not z['versii'][-1]['do']:
                        z['versii'][-1]['do'] = den
                    z['znyklo'] = den
                # «змінене_було» — попередня версія, вона вже є у versii
    return zapysy, istoriia


def nova_versiia(z, polia, den):
    """Закрити чинну версію днем den і відкрити нову (якщо поля змінилися)."""
    v = z['versii'][-1] if z['versii'] else None
    if v is not None and all(v[p] == polia[p] for p in POLIA):
        return
    if v is not None and not v['do']:
        v['do'] = den
    z['versii'].append(dict(polia, vid=den, do=''))


def opys_versii(z):
    """«2026-11-02–2026-11-05: Головуючий суддя: А. | 2026-11-05–…: …» — період кожної версії й суддя."""
    return ' | '.join(f"{v['vid'] or '?'}–{v['do'] or '…'}: {v['judges']}" for v in z.get('versii', []))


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


NESKINCHENNO = '9999-12-31'


def spilnyi_period(a, b):
    """Спільний період видимості двох версій (день початку, день кінця, кінець — виключно) або None."""
    if not a['vid'] or not b['vid']:
        return None
    poch = max(a['vid'], b['vid'])
    kin = min(a['do'] or NESKINCHENNO, b['do'] or NESKINCHENNO)
    return (poch, kin) if poch < kin else None


def uchasnyky_v_periodi(zapysy_spravy, period):
    """Учасники справи цього дня з версій, чинних у період (усі записи справи того самого дня)."""
    rez = {}
    for z in zapysy_spravy:
        for v in z.get('versii', []):
            if spilnyi_period(v, {'vid': period[0], 'do': period[1]}):
                rez.update(uchasnyky(v['case_involved']))
    return rez


def dodaty_peretyny(zapysy, fls, vikno):
    """Колонка peretyny: засідання ІНШИХ справ того самого судді в тому самому суді, призначені на той самий час
    (vikno = 0) або менш ніж за `vikno` хв до чи після (за всіма записами архіву, не лише за вибіркою).
    1.3.0: зараховується лише збіг записів, що були в списку одночасно й мали в той спільний період спільного суддю;
    збіг часу без спільного знімка — колонка peretyny_bez_spilnoho_znimka.
    Зі спільними учасниками (версії обох справ цього дня, чинні в спільний період) — позначка «спільні учасники: …»:
    це насамперед пов'язані справи або той самий захисник чи представник, а не накладка в розкладі судді."""
    potribni = {(z['court_name'], (z['date'] or '')[:10]) for z in zapysy.values()}
    vsi, _ = zibraty(fls, lambda r: (r['court_name'], (r['date'] or '')[:10]) in potribni)
    za_dnem, spravy_dnia = {}, {}
    for z in vsi.values():
        den = (z['date'] or '')[:10]
        za_dnem.setdefault((z['court_name'], den), []).append(z)
        spravy_dnia.setdefault((z['court_name'], case_key(z['case']), den), []).append(z)
    for z in zapysy.values():
        t, kl, den = chas(z['date']), case_key(z['case']), (z['date'] or '')[:10]
        vz = vsi.get(kliuch_zapysu(z), z)                  # повна історія запису за всім архівом
        spysok, bez_znimka = [], []
        for y in za_dnem.get((z['court_name'], den), []):
            ty = chas(y['date'])
            if t is None or ty is None or case_key(y['case']) == kl:
                continue
            riznytsia = abs((ty - t).total_seconds())
            if not (riznytsia == 0 or riznytsia < vikno * 60):
                continue
            periody, bez_spilnoho = [], False
            for a in vz['versii']:
                for b in y['versii']:
                    if not (suddi(a['judges']) & suddi(b['judges'])):
                        continue
                    per = spilnyi_period(a, b)
                    if per:
                        periody.append(per)
                    else:
                        bez_spilnoho = True
            if not periody:
                if bez_spilnoho:
                    bez_znimka.append(f'{y["case"]} ({ty.strftime("%H:%M")}; '
                                      + opys_vydymosti(vz) + ' / ' + opys_vydymosti(y) + ')')
                continue
            poznaka = ty.strftime('%H:%M')
            if y['znyklo'] and y['znyklo'] < ty.date().isoformat():
                poznaka += f', зник зі списку {y["znyklo"]} — до дати засідання'
            moi, ikhni = {}, {}
            for per in periody:
                moi.update(uchasnyky_v_periodi(spravy_dnia.get((z['court_name'], kl, den), [vz]), per))
                ikhni.update(uchasnyky_v_periodi(spravy_dnia.get((y['court_name'], case_key(y['case']), den), [y]), per))
            spilni = sorted(moi[k] for k in set(moi) & set(ikhni))
            if spilni:
                poznaka += '; спільні учасники: ' + ', '.join(spilni)
            spysok.append(f'{y["case"]} ({poznaka})')
        spysok = sorted(set(spysok))
        z['peretyny'] = '; '.join(spysok)
        z['peretyny_bez_spilnykh'] = sum('спільні учасники' not in x for x in spysok)
        z['peretyny_bez_spilnoho_znimka'] = '; '.join(sorted(set(bez_znimka)))


def opys_vydymosti(z):
    v = z['versii']
    return f"у списку {v[0]['vid'] or '?'}–{z['znyklo'] or '…'}" if v else 'період невідомий'


def norm_sud(s):
    """1.5.0: назва суду для порівняння — регістр, апостроф, пробіли, «м.» і «міста» рівнозначні."""
    s = re.sub(r"[’ʼ`‘´]", "'", (s or '').lower())
    return re.sub(r'\s+', ' ', re.sub(r'(?<!\w)м\.\s*(?=\w)', 'міста ', s)).strip()


def nazva_za_kodom(kod):
    """1.5.0: код суду ЄДРСР → назва (довідник ЄДРСР, edrsr_vybirka.py courts). В архіві списку справ кодів немає."""
    skrypt = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'edrsr_vybirka.py')
    try:
        r = subprocess.run([sys.executable, '-I', skrypt, 'courts', '--code', kod], capture_output=True, text=True, timeout=900)
        for riadok in r.stdout.splitlines():
            p = riadok.split('\t')
            if len(p) > 1 and p[0].lstrip('0') == kod.lstrip('0'):
                return p[1].strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def pidhotuvaty_zapyt(a):
    """1.7.0: --case, --judge, --from/--to → a.nomery, a.suddia, a.uvahy (спільні функції kliuch_spravy.py 1.5.0)."""
    a.nomery, a.uvahy = ks.nomery_zapytu(a.case)
    if a.case is not None and not a.nomery:
        sys.exit(f'--case «{a.case}»: немає номера справи (потрібно, напр., 000/12345/24-к).')
    a.suddia = None
    if a.judge is not None:
        try:
            a.suddia = ks.Suddia(a.judge)
        except ValueError as e:
            sys.exit(str(e))
    if a.dfrom and a.dto:
        vid, do, u = ks.poriadok_dat(iso(a.dfrom, '--from').isoformat(), iso(a.dto, '--to').isoformat())
        if u:
            a.dfrom, a.dto = vid, do
            a.uvahy.append(u)


def filtr(a):
    """1.3.0: (фільтр ключа запису — справа, суд, дата; фільтр версії — суддя, учасник, або None)."""
    if not hasattr(a, 'nomery'):
        pidhotuvaty_zapyt(a)
    keys = {k for c in a.nomery for k in ks.dviinyky(case_key(c))[0]} if a.nomery else None
    tokeny = [t.lower() for t in re.split(r"[\s,;]+", a.storona or '') if len(t) > 1]
    judge, court = a.suddia, norm_sud(a.court)
    sudy = {}                            # назва суду в архіві → чи відповідає --court
    dfrom = iso(a.dfrom, '--from') if a.dfrom else None
    dto = iso(a.dto, '--to') if a.dto else None

    def ok_kliuch(r):
        if court:
            n = r['court_name'] or ''
            if n not in sudy:
                sudy[n] = court in norm_sud(n)
            if not sudy[n]:
                return False
        if keys is not None and case_key(r['case']) not in keys:
            return False
        if dfrom or dto:
            d = data_zasidannia(r['date'])
            if d is None or (dfrom and d < dfrom) or (dto and d > dto):
                return False
        return True

    def ok_versiia(r):
        if tokeny and not rizni_slova(tokeny, SLOVO.findall((r['case_involved'] or '').lower())):
            return False
        if judge and not judge.riven(r['judges']):
            return False
        return True
    ok_kliuch.sudy = sudy
    return ok_kliuch, (ok_versiia if (tokeny or judge) else None)


def vidibraty(fls, ok_kliuch, ok_versiia, z_istoriieiu=False):
    """1.3.0: спершу ключі записів, у яких хоч одна версія відповідає фільтру, потім повна історія цих ключів."""
    if ok_versiia is None:
        return zibraty(fls, ok_kliuch, z_istoriieiu)
    kliuchi = set()
    for f in fls:
        with lzma.open(f, 'rt', encoding='utf-8', newline='') as fh:
            for r in csv.DictReader(fh, delimiter='\t'):
                if ok_kliuch(r) and ok_versiia(r):
                    kliuchi.add(kliuch_zapysu(r))
    zapysy, istoriia = zibraty(fls, lambda r: kliuch_zapysu(r) in kliuchi, z_istoriieiu)
    for z in zapysy.values():
        ostannia = z['versii'][-1] if z['versii'] else z
        z['zbig'] = 'остання версія' if ok_versiia(ostannia) else 'лише попередня версія'
    return zapysy, istoriia


def uvahy_pro_sud(zapyt, sudy):
    """1.5.0: суду з такою назвою в архіві немає — це не «засідань немає»; назві відповідають кілька судів."""
    zbih = sorted(n for n, ok in sudy.items() if ok)
    if not zbih:
        za_normoiu = {norm_sud(n): n for n in sudy}
        podibni = [za_normoiu[x] for x in difflib.get_close_matches(norm_sud(zapyt), za_normoiu, n=3, cutoff=0.6)]
        return [f'суду з назвою «{zapyt}» в архіві списку справ немає: 0 записів не означає, що засідань не було'
                + (f' (подібні: {"; ".join(podibni)})' if podibni else '')]
    if len(zbih) > 1:
        return [f'назві «{zapyt}» відповідають {len(zbih)} судів: {"; ".join(zbih[:10])}{" …" if len(zbih) > 10 else ""}']
    return []


def nepovni_dni(repo):
    """data/nepovni_dni.csv архіву: день → (вид, причина); у клоні, старішому за 23.12.2026, файла немає."""
    p = os.path.join(repo, 'data', 'nepovni_dni.csv')
    if not os.path.exists(p):
        return {}
    with open(p, encoding='utf-8', newline='') as fh:
        return {r['den']: (r.get('vyd') or '', r.get('prychyna') or '') for r in csv.DictReader(fh) if r.get('den')}


def porozhnii(f):
    """Щоденний файл без жодного рядка змін (лише заголовок)."""
    if os.path.getsize(f) > 1000:
        return False
    with lzma.open(f, 'rt', encoding='utf-8', newline='') as fh:
        return next(csv.DictReader(fh, delimiter='\t'), None) is None


def mezhi_perevirky(a, fls, rows, lyshe_mynuli, sudy=None):
    """1.4.0 (запис 188, аудит ЄДРСР № 26): межі перевірки — що запитано, що перевірено, чого не підтверджено."""
    m = kp.Mezhi('spisok_poshuk.py', VERSIIA, 'istoriia' if a.istoriia else 'zapysy')
    m.zapyt(sprava=a.case, storona=a.storona, suddia=a.judge, sud=a.court, vid=a.dfrom, do=a.dto,
            mynuli=a.mynuli, peretyny=(f'вікно {a.vikno} хв' if a.peretyny else None))
    for u in a.uvahy + (uvahy_pro_sud(a.court, sudy) if a.court and sudy is not None else []):
        m.uvaga(u)
    if a.nomery:
        for u in ks.uvahy_bez_zapysiv(a.nomery, {r['case'] for r in rows} | {z['case'] for z in lyshe_mynuli}, 'записів засідань'):
            m.uvaga(u)
    for u in (a.suddia.uvahy() + a.suddia.uvahy_sudy(r['court_name'] for r in rows) if a.suddia else []):
        m.uvaga(u)
    pochatok, ostannii = os.path.basename(fls[0])[:10], os.path.basename(fls[-1])[:10]
    try:
        g = subprocess.run(['git', '-C', a.repo, 'log', '-1', '--format=%h %cI'], capture_output=True, text=True, timeout=10)
        komit = g.stdout.strip() if g.returncode == 0 else ''
    except Exception:
        komit = ''
    m.perevireno(f'архів spisok-sprav-arkhiv: знімок {pochatok} і щоденні файли до {ostannii} ({len(fls)} файлів'
                 + (f'; клон — коміт {komit}' if komit else '') + ')')
    m.perevireno(f'знайдено {len(rows)} ' + ('рядків змін' if a.istoriia else 'записів засідань'))
    dni = sorted(os.path.basename(f)[:10] for f in fls[1:])
    if dni:
        d0 = datetime.date.fromisoformat(pochatok)
        usi = {(d0 + datetime.timedelta(days=i)).isoformat()
               for i in range(1, (datetime.date.fromisoformat(dni[-1]) - d0).days + 1)}
        vidomi = nepovni_dni(a.repo)
        brak = sorted((usi - set(dni)) | {os.path.basename(f)[:10] for f in fls[1:] if porozhnii(f)})
        if brak:
            opys = [d + (f' — {vidomi[d][1]}' if d in vidomi and vidomi[d][1] else '') for d in brak[-10:]]
            m.ne(f'змін немає за {len(brak)} дн. ({"; ".join(opys)}{"; …" if len(brak) > 10 else ""}): '
                 'записи, що з\'явилися й зникли між сусідніми файлами, не відображено, а решту змін датовано наступним файлом')
        nepovni = [d for d, (vyd, _) in sorted(vidomi.items()) if vyd == 'imovirno_nepovnyi' and d in set(dni)]
        if nepovni:
            m.ne(f'імовірно неповні знімки ({len(nepovni)}): '
                 + '; '.join(f'{d} — {vidomi[d][1]}' for d in nepovni[-10:])
                 + ' — дата появи, зміни чи зникнення запису може бути зсунута на наступний файл')
    dfrom = iso(a.dfrom, '--from') if a.dfrom else None
    dto = iso(a.dto, '--to') if a.dto else None
    if not dfrom or dfrom < datetime.date.fromisoformat(pochatok):
        m.ne(f'засідання до {pochatok}: у знімку — лише записи, які ДСА ще не прибрала зі списку; давнішої історії немає')
    sjogodni = datetime.date.today()
    if (sjogodni - datetime.date.fromisoformat(ostannii)).days > 2:
        m.uvaga(f'останній файл архіву — {ostannii}: клон застарів чи архів не оновлювався (git pull у клоні; '
                f'«Реєстр_запланованих_завдань.md»)')
    if not dto or dto > datetime.date.fromisoformat(ostannii):
        m.ne(f'зміни списку після {ostannii} — не перевірено (наступні щоденні файли)')
    m.ne('чи засідання відбулося — список цього не встановлює (зникнення запису не доводить проведення)')
    if lyshe_mynuli and not a.mynuli:
        m.ne(f'{len(lyshe_mynuli)} записів відповідають фільтру лише в попередній версії — не показано (--mynuli)')
    return m


def pole(z, c):
    return z.get('versii_opys', '') if c == 'versii' else z.get(c, '')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--repo', default=ARKHIV, help=f'клон spisok-sprav-arkhiv (типово {ARKHIV})')
    ap.add_argument('--case', help='номер(и) справи через кому або «;»')
    ap.add_argument('--storona', help="учасник справи: прізвище й ім'я (усі слова мають бути в полі учасників)")
    ap.add_argument('--judge', help='ПІБ судді в будь-якому записі («Вигаданко С.В.», «Вигаданко Сергій Володимирович») або прізвище повністю')
    ap.add_argument('--court', help='частина назви суду або код ЄДРСР (4 цифри — назву буде взято з довідника ЄДРСР)')
    ap.add_argument('--from', dest='dfrom'); ap.add_argument('--to', dest='dto')
    ap.add_argument('--istoriia', action='store_true', help='друкувати кожен рядок змін, а не зведення за записом')
    ap.add_argument('--peretyny', action='store_true',
                    help='колонка peretyny: інші справи того самого судді в тому самому суді на той самий час (або в межах --vikno хв)')
    ap.add_argument('--vikno', type=int, default=0, help='вікно для --peretyny, хвилин (типово 0 — лише той самий час)')
    ap.add_argument('--mynuli', action='store_true',
                    help='з --judge / --storona: також записи, де суддя чи учасник був лише в попередній версії (колонка zbig)')
    ap.add_argument('--out', help='TSV з усіма колонками')
    ap.add_argument('--max', type=int, default=200, help='рядків на екран (типово 200)')
    a = ap.parse_args()
    if not any([a.case, a.storona, a.judge, a.court, a.dfrom, a.dto]):
        sys.exit('Задайте хоча б один фільтр (--case, --storona, --judge, --court, --from, --to).')
    if not os.path.isdir(os.path.join(a.repo, 'data')):
        sys.exit(f'Немає архіву {a.repo}. Спершу add_repo (читання) viacheslavpleskach-cpu/spisok-sprav-arkhiv і '
                 f'git clone --depth 1 https://github.com/viacheslavpleskach-cpu/spisok-sprav-arkhiv {a.repo}')
    if re.fullmatch(r'\s*\d{1,4}\s*', a.court or ''):
        kod, a.court = a.court.strip(), nazva_za_kodom(a.court.strip())
        if not a.court:
            sys.exit(f'--court {kod}: в архіві списку справ судів записано назвами, а назву за кодом не отримано '
                     f'(edrsr_vybirka.py courts --code {kod}). Задайте назву суду або перевірте код.')
        print(f'Суд за кодом {kod}: {a.court}')
    pidhotuvaty_zapyt(a)
    ok_kliuch, ok_versiia = filtr(a)
    fls = fajly(a.repo)

    if a.istoriia and a.peretyny:
        sys.exit('--peretyny працює зі зведенням за записом, а не з --istoriia.')
    zapysy, istoriia = vidibraty(fls, ok_kliuch, ok_versiia, a.istoriia)
    lyshe_mynuli = [z for z in zapysy.values() if z.get('zbig') == 'лише попередня версія']
    if lyshe_mynuli and not a.mynuli:
        zapysy = {k: z for k, z in zapysy.items() if z.get('zbig') != 'лише попередня версія'}
    if a.peretyny:
        dodaty_peretyny(zapysy, fls, a.vikno)

    ostannii = os.path.basename(fls[-1])[:10]
    pochatok = os.path.basename(fls[0])[:10]
    if a.istoriia:
        kol = ['snapshot_date', 'change'] + POLIA
        rows = istoriia
    else:
        kol = ['date', 'case', 'court_name', 'judges', 'court_room', 'case_involved', 'case_description',
               'poiava', 'zmin', 'znyklo', 'povernen', 'versii'] + (['zbig'] if ok_versiia else []) \
            + (['peretyny', 'peretyny_bez_spilnykh', 'peretyny_bez_spilnoho_znimka'] if a.peretyny else [])
        for z in zapysy.values():
            z['versii_opys'] = opys_versii(z)
        rows = sorted(zapysy.values(), key=lambda z: (z['court_name'], case_key(z['case']),
                                                       data_zasidannia(z['date']) or datetime.date.min, z['date']))
    pidsumok = (f'Знайдено {len(rows)} {"рядків змін" if a.istoriia else "записів засідань"} '
                f'(архів spisok-sprav-arkhiv: {pochatok} – {ostannii}, файлів {len(fls)}; spisok_poshuk.py {VERSIIA}).')
    if a.out:
        with open(a.out, 'w', encoding='utf-8', newline='') as fh:
            w = csv.writer(fh, delimiter='\t', lineterminator='\n')
            w.writerow(kol)
            for z in rows:
                w.writerow([str(pole(z, c)).replace('\t', ' ').replace('\r', ' ').replace('\n', ' ') for c in kol])
        print(f'{pidsumok} Записано у {a.out}.')
    else:
        print('\t'.join(kol))
        for z in rows[:a.max]:
            print('\t'.join(str(pole(z, c)).replace('\n', ' ')[:160] for c in kol))
        if len(rows) > a.max:
            print(f'… показано {a.max} з {len(rows)}; усі — з --out.')
        print(pidsumok)
    if lyshe_mynuli and not a.istoriia:
        print(f'Ще {len(lyshe_mynuli)} записів відповідають фільтру лише в попередній версії (суддю чи учасників потім '
              f'змінено) — ' + ('позначено в колонці zbig.' if a.mynuli else 'не показано; усі — з --mynuli.'))
    print('Архів — з 31.10.2026 (давнішої історії списку засідань у відкритих даних немає); «znyklo» — день, коли '
          'запис зник зі списку: це не доводить, що засідання відбулося. Учасники — персональні дані: у висновку лише '
          'ті, що стосуються доводів скарги.')
    mezhi = mezhi_perevirky(a, fls, rows, lyshe_mynuli, ok_kliuch.sudy)
    print(mezhi.tekst())
    if a.out:
        mezhi.zapysaty(a.out, znaideno=len(rows))
    if a.peretyny:
        print(f'Перетини ({"той самий час" if a.vikno == 0 else f"вікно {a.vikno} хв"}) — за записами списку, а не за фактом засідань: запис іншої справи міг '
              'лишитися з минулою датою або засідання перенесли без зникнення запису; у висновок — лише підтверджене '
              'ухвалами, журналами чи поясненнями судді. «Спільні учасники» — насамперед пов\'язані справи (об\'єднані '
              'провадження) або той самий захисник чи представник; peretyny_bez_spilnykh — збіги без спільних учасників. '
              'Зараховано лише записи, що були в списку одночасно й мали тоді спільного суддю; '
              'peretyny_bez_spilnoho_znimka — збіги часу записів, яких одночасно в списку не було (не перетин).')


if __name__ == '__main__':
    main()
