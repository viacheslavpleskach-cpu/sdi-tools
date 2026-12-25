#!/usr/bin/env python3
"""stroky_sudu.py 1.0 — строки розгляду справ і залишок старих справ суду загалом за відкритими даними ЄДРСР і
протоколами автоматизованого розподілу (В'ячеслав Плескач, 25.12.2026; реєстр пропозицій, № 414).

Показники — лише по суду; окремих суддів скрипт не показує й не порівнює (суддя на тлі суду — stroky_porivniannia.py).
Дні від ухвалення до надходження до реєстру по суду — edrsr_vybirka.py zatrymka без --judge.

Три кроки (з робочої теки, не з теки sdi-tools; команди — з тими самими --vykhid, --sud-kod, --vyd, --prefiks, --do):

1) Дані: документи суду й протоколи (у чаті — після add_repo protokoly-indeks для читання):
    python3 -I /home/claude/sdi-tools/stroky_sudu.py dani --sud-kod 1070 --vyd 4 --prefiks 320 \\
        --rik-sprav 2021 --do 2026-12-24 --vykhid koas
   → koas/docs.tsv, koas/prot.tsv
2) Вибірки для показників, які потребують тексту (необов'язково; ≈10 документів на секунду):
    python3 -I /home/claude/sdi-tools/stroky_sudu.py vybirka --prefiks 320 --vid 2026-01-01 --do 2026-12-24 --vykhid koas
   → vyb_rishennia.tsv, vyb_zalyshok.tsv, vyb_docs.tsv, texts/
3) Підсумок:
    python3 -I /home/claude/sdi-tools/stroky_sudu.py analiz --prefiks 320 --vid 2024-01-01 --do 2026-12-24 --vykhid koas
   → stroky_sudu.xlsx, stroky_sudu.json; підсумок у консолі

Що рахується:
  * рішення — перше рішення по суті у справі (форма «Рішення»; з --postanovy — і «Постанова»: до 15.12.2017 в
    адмінсудах); додаткові рішення, описки, забезпечення, відвід не рахуються; документи без загального доступу
    (status 0) враховуються, бо рішення без доступу теж завершує справу;
  * надходження — найраніша дата розподілу (distribution_start) у протоколах справи. Дата внесення чи створення
    протоколу не береться: вона буває пізнішою. Протоколи є з 28.04.2021, тож --rik-sprav (рік у номері справи, з якого
    справи враховуються) менший за 2021 не приймається; справи без дати розподілу в строки не входять (їх кількість названо);
  * вік справ — рік у номері справ, вирішених за останнє півріччя періоду;
  * від відкриття до рішення (вибірка) — перша ухвала, у резолютивній частині якої відкрито провадження, а якщо її
    немає — дата з тексту рішення (is_open, opening_from_text — stroky_porivniannia.py);
  * старі справи без рішення: справи, що надійшли раніше ніж за --starshi днів до --do і не мають рішення. Частина з них
    закінчилася ухвалою (повернення, закриття, без розгляду, передача), тому за випадковою вибіркою визначається частка
    справ, у яких провадження відкрито, а підсумкової ухвали немає (stan_nezavershenoi); оцінка — з межами 95 %.

--rik-sprav відсікає давніші справи: з 2023 замість 2021 строки перших років періоду занижено, тож для порівняння за
роками — 2021.

Обмеження: дата відкриття й підсумкова ухвала визначаються за текстом автоматично — перед поданням показників вибірково
звірити; серед справ без рішення можуть бути зупинені, об'єднані й справи з документами, яких немає в ЄДРСР; рахуються
лише справи з префіксом --prefiks (передані з інших судів — ні); останні дні реєстру неповні. Показник суду не доводить
порушення строку в окремій справі.
"""
import argparse, collections, csv, datetime as dt, json, math, os, random, re, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stroky_porivniannia as sp  # noqa: E402  (is_open, stan_nezavershenoi, ключ справи, EXC_CAT)

TUT = os.path.dirname(os.path.abspath(__file__))
VERSIIA = '1.0'
AVTOR = "В'ячеслав Плескач"
csv.field_size_limit(2 ** 31 - 1)
POLIA_DOK = ('doc_id', 'cause_num', 'adjudication_date', 'judgment_code', 'category_code', 'status', 'doc_url')


def chytaty(p):
    with open(p, encoding='utf-8', newline='') as f:
        yield from csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE)


def data(s):
    try:
        return dt.date.fromisoformat((s or '').strip()[:10])
    except ValueError:
        return None


def rik_spravy(k):
    """Рік з ключа справи «320/123/24» → 2024; None — не розпізнано."""
    m = re.search(r'/(\d\d)$', k or '')
    return 2000 + int(m[1]) if m else None


def nasha(k, prefiks, rik):
    y = rik_spravy(k)
    return bool(y) and k.startswith(prefiks.rstrip('/') + '/') and y >= rik


def rishennia(docs, formy):
    """{ключ: перший за датою документ по суті}."""
    r = {}
    for d in docs:
        if d['judgment_code'] in formy and d['category_code'] not in sp.EXC_CAT and d['adj']:
            x = r.get(d['k'])
            if x is None or (d['adj'], d['doc_id']) < (x['adj'], x['doc_id']):
                r[d['k']] = d
    return r


def dokumenty(p, prefiks, rik):
    kesh, r = {}, []
    for d in chytaty(p):
        n = d['cause_num']
        if n not in kesh:
            kesh[n] = sp.kluch(n)
        if nasha(kesh[n], prefiks, rik):
            r.append({**{c: d.get(c) or '' for c in POLIA_DOK}, 'k': kesh[n], 'adj': data(d['adjudication_date'])})
    return r


def nadkhodzhennia(p, prefiks, rik):
    """({ключ: найраніша дата розподілу}, скільки справ мають протокол без жодної дати розподілу)."""
    kesh, r, bez = {}, {}, set()
    for x in chytaty(p):
        n = x['case_number']
        if n not in kesh:
            kesh[n] = sp.kluch(n)
        k = kesh[n]
        if not nasha(k, prefiks, rik):
            continue
        z = data(x.get('distribution_start'))
        if z is None:
            bez.add(k)
        elif k not in r or z < r[k]:
            r[k] = z
    return r, len(bez - set(r))


def kvantyl(xs, q):
    xs = sorted(xs)
    i = (len(xs) - 1) * q
    lo = int(i)
    return xs[lo] + (xs[min(lo + 1, len(xs) - 1)] - xs[lo]) * (i - lo)


def pokaznyky(xs):
    """Медіана, p75, p90 і частки понад 60, 180, 365, 730 днів."""
    if not xs:
        return {'sprav': 0}
    return {'sprav': len(xs), 'mediana': round(statistics.median(xs), 1), 'p75': round(kvantyl(xs, .75), 1),
            'p90': round(kvantyl(xs, .9), 1),
            **{f'ponad_{g}': round(100 * sum(x > g for x in xs) / len(xs), 1) for g in (60, 180, 365, 730)}}


def pivrichchia(d):
    return f"{d.year} {'I' if d.month <= 6 else 'II'}"


def vid_nadkhodzhennia(rish, nad, vid, do):
    """Рядки за півріччями ухвалення: від надходження до рішення."""
    g = collections.defaultdict(lambda: [[], 0, 0])
    for k, d in rish.items():
        if not (vid <= d['adj'] <= do):
            continue
        z = g[pivrichchia(d['adj'])]
        if k not in nad:
            z[1] += 1
        elif nad[k] > d['adj']:
            z[2] += 1
        else:
            z[0].append((d['adj'] - nad[k]).days)
    return [{'pivrichchia': p, **pokaznyky(g[p][0]), 'bez_daty_nadkhodzhennia': g[p][1], 'nadkhodzhennia_pislia_rishennia': g[p][2]}
            for p in sorted(g)]


def vik(rish, do):
    """Роки в номерах справ, вирішених за останнє півріччя періоду."""
    p = pivrichchia(do)
    c = collections.Counter(rik_spravy(k) for k, d in rish.items() if d['adj'] <= do and pivrichchia(d['adj']) == p)
    n = sum(c.values())
    return p, [{'rik': y, 'rishen': c[y], 'chastka': round(100 * c[y] / n, 1)} for y in sorted(c, reverse=True)]


def stari(rish, nad, do, starshi):
    """Справи без рішення на --do, що надійшли раніше ніж за --starshi днів: [(ключ, дата)]."""
    mezha = do - dt.timedelta(days=starshi)
    return sorted((k, z) for k, z in nad.items() if z < mezha and not (k in rish and rish[k]['adj'] <= do))


def chastka(x, n, zahal):
    """Частка й межі 95 % (Вілсон) і відповідна кількість справ у генеральній сукупності."""
    if not n:
        return None
    p, z = x / n, 1.96
    s = (p + z * z / (2 * n)) / (1 + z * z / n)
    e = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    lo, hi = max(0, s - e), min(1, s + e)
    return {'u_vybirtsi': x, 'z': n, 'chastka': round(100 * p, 1), 'vid': round(100 * lo, 1), 'do': round(100 * hi, 1),
            'sprav': round(zahal * p), 'sprav_vid': round(zahal * lo), 'sprav_do': round(zahal * hi)}


def stan_vybirky(vyb, po_sprav, txt, do):
    """Стан кожної справи вибірки: незавершена, є підсумкова ухвала, відкриття не знайдено тощо."""
    r = []
    for k in vyb:
        g = [d for d in po_sprav.get(k, []) if d['adj'] and d['adj'] <= do]
        s = sp.stan_nezavershenoi(g, do, txt)
        if s:
            stan = s['stan']
        elif not g:
            stan = 'немає документів у ЄДРСР'
        elif any(d['judgment_code'] == '5' and sp.is_fin(txt(d['doc_id'])) for d in g):
            stan = 'є підсумкова ухвала'
        else:
            stan = 'відкриття не знайдено'
        r.append((k, stan, max((d['adj'] for d in g), default=None)))
    return r


def vidkryttia(vyb, rish, nad, po_sprav, txt):
    """(дні від надходження до відкриття, дні від відкриття до рішення, скільки не встановлено, скільки з тексту рішення)."""
    v, r, nema, z_tekstu = [], [], 0, 0
    for k in vyb:
        d = rish[k]
        op = min((x['adj'] for x in po_sprav[k] if x['judgment_code'] == '5' and x['adj'] and x['adj'] <= d['adj']
                  and sp.is_open(txt(x['doc_id']))), default=None)
        if op is None:
            op = sp.opening_from_text(txt(d['doc_id']))
            z_tekstu += op is not None and op <= d['adj']
        if op is None or op > d['adj']:
            nema += 1
            continue
        r.append((d['adj'] - op).days)
        if k in nad and nad[k] <= op:
            v.append((op - nad[k]).days)
    return v, r, nema, z_tekstu


def zapysaty(p, riadky, polia):
    with open(p, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n', quoting=csv.QUOTE_NONE, escapechar='\\')
        w.writerow(polia)
        w.writerows(riadky)


# ---------------------------------------------------------------- команди
def dani(a):
    out = os.path.abspath(a.vykhid)
    os.makedirs(out, exist_ok=True)
    y1 = max(dt.date.today().year, a.do.year)
    ed = os.path.join(TUT, 'edrsr_vybirka.py')
    if sp.run([sys.executable, '-I', ed, 'meta', '--years', f'{a.rik_sprav}-{y1}', '--court', a.sud_kod, '--kind', a.vyd,
               '--include-removed', '--out', 'docs.tsv'], out):
        sys.exit('Вибірку ЄДРСР не отримано (див. повідомлення edrsr_vybirka.py).')
    if sp.run([sys.executable, '-I', os.path.join(TUT, 'protokoly_poshuk.py'), '--court', a.sud_kod, '--from', f'{a.rik_sprav}-01-01',
               '--to', str(a.do), '--out', 'prot.tsv'], out):
        sys.exit('Протоколи не отримано: без них дати надходження немає (у чаті потрібен add_repo '
                 'viacheslavpleskach-cpu/protokoly-indeks для читання).')
    print('Готово. Далі — vybirka (показники за текстами) або одразу analiz.')


def zavantazhyty(a):
    for f in ('docs.tsv', 'prot.tsv'):
        if not os.path.exists(os.path.join(a.vykhid, f)):
            sys.exit(f'Немає {f} у теці {a.vykhid} — спершу команда dani.')
    docs = dokumenty(os.path.join(a.vykhid, 'docs.tsv'), a.prefiks, a.rik_sprav)
    if not docs:
        sys.exit(f'У docs.tsv немає справ із номером {a.prefiks}/… від {a.rik_sprav} року — перевірте --prefiks (edrsr_vybirka.py courts --prefix).')
    nad, bez = nadkhodzhennia(os.path.join(a.vykhid, 'prot.tsv'), a.prefiks, a.rik_sprav)
    if not nad:
        sys.exit(f'У prot.tsv немає дат розподілу справ {a.prefiks}/… — строки порахувати неможливо.')
    return docs, rishennia(docs, {'2', '3'} if a.postanovy else {'3'}), nad, bez


def vybirka(a):
    docs, rish, nad, _ = zavantazhyty(a)
    rnd = random.Random(a.zerno)
    r1 = sorted(k for k, d in rish.items() if a.vid <= d['adj'] <= a.do and d['status'] != '0' and k in nad)
    r2 = stari(rish, nad, a.do, a.starshi)
    v1 = sorted(rnd.sample(r1, min(a.rishen, len(r1))))
    v2 = sorted(rnd.sample(r2, min(a.sprav, len(r2))))
    zapysaty(os.path.join(a.vykhid, 'vyb_rishennia.tsv'), [[k] for k in v1], ['k'])
    zapysaty(os.path.join(a.vykhid, 'vyb_zalyshok.tsv'), [[k, z] for k, z in v2], ['k', 'nadkhodzhennia'])
    s1, s2 = set(v1), {k for k, _ in v2}
    treba = {d['doc_id'] for d in docs if d['status'] != '0' and (
        (d['k'] in s1 and (d['judgment_code'] == '5' or d is rish[d['k']])) or (d['k'] in s2 and d['judgment_code'] == '5'))}
    # повні рядки вибірки — для edrsr_vybirka.py texts
    p, n = os.path.join(a.vykhid, 'vyb_docs.tsv'), 0
    with open(os.path.join(a.vykhid, 'docs.tsv'), encoding='utf-8', newline='') as f, open(p, 'w', encoding='utf-8', newline='') as g:
        for i, r in enumerate(f):
            if i == 0 or r.split('\t', 1)[0] in treba:
                g.write(r)
                n += i > 0
    with open(os.path.join(a.vykhid, 'vybirka.json'), 'w', encoding='utf-8') as f:
        json.dump({'vid': str(a.vid), 'do': str(a.do), 'starshi': a.starshi, 'zerno': a.zerno, 'rishen_usoho': len(r1),
                   'zalyshok_usoho': len(r2), 'prefiks': a.prefiks, 'rik_sprav': a.rik_sprav,
                   'postanovy': a.postanovy}, f, ensure_ascii=False, indent=1)
    print(f'Вибірка: {len(v1)} рішень із {len(r1)}, {len(v2)} справ без рішення з {len(r2)}; текстів — {n} (≈ {n // 600 + 1} хв)')
    if n and not a.bez_tekstiv:
        sp.run([sys.executable, '-I', os.path.join(TUT, 'edrsr_vybirka.py'), 'texts', '--in', 'vyb_docs.tsv', '--dir', 'texts',
                '--threads', '8'], os.path.abspath(a.vykhid))


def analiz(a):
    docs, rish, nad, bez = zavantazhyty(a)
    uv = []
    os_nad = max(nad.values())
    os_dok = max((d['adj'] for d in docs if d['adj']), default=None)
    if os_dok and a.do > os_dok:
        uv.append(f'період до {a.do:%d.%m.%Y}, а найпізніший документ — від {os_dok:%d.%m.%Y}')
    if a.do > os_nad:
        uv.append(f'період до {a.do:%d.%m.%Y}, а найпізніша дата розподілу — {os_nad:%d.%m.%Y}')
    r = {'versiia': VERSIIA, 'prefiks': a.prefiks, 'rik_sprav': a.rik_sprav, 'vid': str(a.vid), 'do': str(a.do), 'sprav_z_nadkhodzhenniam': len(nad),
         'sprav_bez_daty_rozpodilu': bez, 'vid_nadkhodzhennia': vid_nadkhodzhennia(rish, nad, a.vid, a.do)}
    if not r['vid_nadkhodzhennia']:
        sys.exit(f'Рішень у справах {a.prefiks}/… за {a.vid} – {a.do} немає: перевірте період.')
    r['vik_pivrichchia'], r['vik'] = vik(rish, a.do)
    st = stari(rish, nad, a.do, a.starshi)
    r['starshi_dniv'] = a.starshi
    r['bez_rishennia'] = {'usoho': len(st), 'za_rokom': dict(sorted(collections.Counter(rik_spravy(k) for k, _ in st).items()))}
    pj = os.path.join(a.vykhid, 'vybirka.json')
    if os.path.exists(pj):
        with open(pj, encoding='utf-8') as f:
            v = json.load(f)
        nezbih = [n for n, x, y in (('--do', v['do'], str(a.do)), ('--starshi', v['starshi'], a.starshi), ('--prefiks', v['prefiks'], a.prefiks),
                                   ('--rik-sprav', v['rik_sprav'], a.rik_sprav),
                                   ('--postanovy', v.get('postanovy', False), a.postanovy)) if x != y]
        if nezbih:
            uv.append(f"вибірку зроблено з іншими параметрами ({', '.join(nezbih)}) — показники за текстами пропущено; повторіть vybirka")
        else:
            txt = sp.Teksty(os.path.join(a.vykhid, 'texts'))
            po = collections.defaultdict(list)
            for d in docs:
                po[d['k']].append(d)
            v1 = [x['k'] for x in chytaty(os.path.join(a.vykhid, 'vyb_rishennia.tsv'))]
            v2 = {x['k']: data(x['nadkhodzhennia']) for x in chytaty(os.path.join(a.vykhid, 'vyb_zalyshok.tsv'))}
            nadviv, dorish, nema, zt = vidkryttia(v1, rish, nad, po, txt)
            r['vybirka_vidkryttia'] = {'period': f"{v['vid']} – {v['do']}", 'rishen': len(v1), 'ne_vstanovleno': nema, 'z_tekstu_rishennia': zt,
                                       'nadkhodzhennia_vidkryttia': pokaznyky(nadviv), 'vidkryttia_rishennia': pokaznyky(dorish)}
            s = stan_vybirky(v2, po, txt, a.do)
            c = collections.Counter(x[1] for x in s)
            nez = [x for x in s if x[1] == 'незавершена']
            r['vybirka_zalyshok'] = {'sprav': len(s), 'stany': dict(c.most_common()), 'nezaversheni': chastka(len(nez), len(s), len(st)),
                                     'mediana_viku': round(statistics.median((a.do - v2[x[0]]).days for x in nez)) if nez else None,
                                     'bez_akta_ponad_rik': round(100 * sum((a.do - x[2]).days > 365 for x in nez) / len(nez), 1) if nez else None}
            zapysaty(os.path.join(a.vykhid, 'zalyshok_stany.tsv'), [[k, st_, o or ''] for k, st_, o in s], ['k', 'stan', 'ostannii_akt'])
            bt = sum(1 for x in chytaty(os.path.join(a.vykhid, 'vyb_docs.tsv')) if not txt(x['doc_id']))
            if bt:
                uv.append(f'немає тексту {bt} документів вибірки — стан цих справ може бути не встановлено')
    else:
        uv.append('вибірок немає (команда vybirka) — показники від відкриття й оцінку залишку не пораховано')
    if bez:
        uv.append(f'{bez} справ мають протоколи без дати розподілу — у строки не входять')
    r['poperedzhennia'] = uv
    druk(r)
    with open(os.path.join(a.vykhid, 'stroky_sudu.json'), 'w', encoding='utf-8') as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    excel(r, os.path.join(a.vykhid, 'stroky_sudu.xlsx'))


SHAPKA = (('pivrichchia', 'Півріччя рішення'), ('sprav', 'Справ'), ('mediana', 'Медіана, днів'), ('p75', 'p75'), ('p90', 'p90'),
          ('ponad_60', 'Понад 60 днів, %'), ('ponad_180', 'Понад 180, %'), ('ponad_365', 'Понад 365, %'), ('ponad_730', 'Понад 730, %'),
          ('bez_daty_nadkhodzhennia', 'Без дати надходження'), ('nadkhodzhennia_pislia_rishennia', 'Розподіл після рішення'))


def druk(r):
    print(f"\nСправи {r['prefiks']}/… з {r['rik_sprav']} року. Від надходження (перший розподіл) до рішення:")
    for x in r['vid_nadkhodzhennia']:
        if x['sprav']:
            print(f"  {x['pivrichchia']:<8} справ {x['sprav']:>6}  медіана {x['mediana']:>6}  p75 {x['p75']:>6}  p90 {x['p90']:>6}  "
                  f"понад рік {x['ponad_365']:>5} %  (без дати — {x['bez_daty_nadkhodzhennia']})")
    print(f"Рік справ, вирішених за {r['vik_pivrichchia']}: " + ', '.join(f"{x['rik']} — {x['chastka']} %" for x in r['vik']))
    print(f"Без рішення, надійшли понад {r['starshi_dniv']} днів тому: {r['bez_rishennia']['usoho']} (зокрема закінчені ухвалою)")
    w = r.get('vybirka_vidkryttia')
    if w and w['vidkryttia_rishennia']['sprav']:
        n, d = w['nadkhodzhennia_vidkryttia'], w['vidkryttia_rishennia']
        print(f"Вибірка {w['rishen']} рішень ({w['period']}): від відкриття до рішення — медіана {d['mediana']}, понад 60 днів {d['ponad_60']} %, "
              f"понад рік {d['ponad_365']} %; відкриття не встановлено — {w['ne_vstanovleno']}")
        if n['sprav']:
            print(f"  від надходження до відкриття — медіана {n['mediana']}, p90 {n['p90']}")
    z = r.get('vybirka_zalyshok')
    if z and z['nezaversheni']:
        q = z['nezaversheni']
        print(f"Вибірка {z['sprav']} старих справ без рішення: незавершених {q['chastka']} % ({q['vid']}–{q['do']} %) ≈ {q['sprav']} справ "
              f"({q['sprav_vid']}–{q['sprav_do']}); медіана віку {z['mediana_viku']} днів; без нового акта понад рік — {z['bez_akta_ponad_rik']} %")
        print('  стани: ' + ', '.join(f'{k} — {v}' for k, v in z['stany'].items()))
    for u in r['poperedzhennia']:
        print('УВАГА:', u)


def excel(r, p):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
    except ImportError:
        print('УВАГА: немає openpyxl — Excel не створено (дані — у stroky_sudu.json)')
        return
    wb = Workbook()
    ws = wb.active
    ws.title = 'Від надходження'
    ws.append([n for _, n in SHAPKA])
    for x in r['vid_nadkhodzhennia']:
        ws.append([x.get(k) for k, _ in SHAPKA])
    w2 = wb.create_sheet('Вік справ')
    w2.append(['Рік справи', f"Рішень за {r['vik_pivrichchia']}", 'Частка, %'])
    for x in r['vik']:
        w2.append([x['rik'], x['rishen'], x['chastka']])
    w3 = wb.create_sheet('Справи без рішення')
    w3.append(['Рік справи', f"Без рішення, надійшли понад {r['starshi_dniv']} днів тому"])
    for y, n in r['bez_rishennia']['za_rokom'].items():
        w3.append([y, n])
    if 'vybirka_zalyshok' in r:
        z = r['vybirka_zalyshok']
        w3.append([])
        w3.append(['Стан у вибірці', 'Справ'])
        for k, v in z['stany'].items():
            w3.append([k, v])
        q = z['nezaversheni']
        if q:
            w3.append([])
            for k, v in (('Незавершені, %', q['chastka']), ('Межі 95 %, %', f"{q['vid']}–{q['do']}"), ('Оцінка, справ', q['sprav']),
                         ('Межі оцінки, справ', f"{q['sprav_vid']}–{q['sprav_do']}"), ('Медіана віку, днів', z['mediana_viku']),
                         ('Без нового акта понад рік, %', z['bez_akta_ponad_rik'])):
                w3.append([k, v])
    if 'vybirka_vidkryttia' in r:
        v = r['vybirka_vidkryttia']
        w4 = wb.create_sheet('Від відкриття (вибірка)')
        w4.append(['Показник', 'Від надходження до відкриття', 'Від відкриття до рішення'])
        for k, n in SHAPKA[1:9]:
            w4.append([n, v['nadkhodzhennia_vidkryttia'].get(k), v['vidkryttia_rishennia'].get(k)])
        w4.append(['Рішень у вибірці', v['rishen'], v['period']])
        w4.append(['Дату відкриття не встановлено', v['ne_vstanovleno']])
    w5 = wb.create_sheet('Методика')
    w5.append([f"stroky_sudu.py {VERSIIA}; справи {r['prefiks']}/… з {r['rik_sprav']} року; період {r['vid']} – {r['do']}"])
    for x in __doc__.split('Що рахується:')[1].strip().splitlines():
        w5.append([x.strip()])
    for u in r['poperedzhennia']:
        w5.append(['Попередження: ' + u])
    for w in wb.worksheets:
        w.freeze_panes = 'A2'
        for c in w[1]:
            c.font = Font(bold=True)
        for c in 'ABC':
            w.column_dimensions[c].width = 30
    w5.column_dimensions['A'].width = 130
    wb.properties.creator = AVTOR
    wb.save(p)
    print('→', p)


def argumenty(argv=None):
    ap = argparse.ArgumentParser(description='Строки розгляду й залишок старих справ суду загалом (ЄДРСР і протоколи розподілу).')
    sub = ap.add_subparsers(dest='cmd', required=True)
    for n, f, h in (('dani', dani, 'документи суду й протоколи'), ('vybirka', vybirka, 'випадкові вибірки й тексти'), ('analiz', analiz, 'підсумок')):
        p = sub.add_parser(n, help=h)
        p.set_defaults(f=f)
        p.add_argument('--vykhid', required=True, help='тека даних')
        p.add_argument('--do', required=True, type=dt.date.fromisoformat, help='кінець періоду, РРРР-ММ-ДД')
        p.add_argument('--rik-sprav', type=int, default=2021, help='справи з номером від цього року (не раніше 2021: протоколи — з 28.04.2021)')
        p.add_argument('--prefiks', required=True, help='префікс номера справи суду, напр. 320')
        if n == 'dani':
            p.add_argument('--sud-kod', required=True, help='код суду ЄДРСР, напр. 1070')
            p.add_argument('--vyd', default='4', help='вид судочинства (типово 4 — адміністративне)')
            continue
        p.add_argument('--vid', required=True, type=dt.date.fromisoformat, help='початок періоду рішень')
        p.add_argument('--starshi', type=int, default=365, help='старі справи — надійшли понад стільки днів до --do (типово 365)')
        p.add_argument('--postanovy', action='store_true', help='рахувати й форму «Постанова» (КУпАП, адмінсправи до 15.12.2017)')
        if n == 'vybirka':
            p.add_argument('--rishen', type=int, default=1200, help='рішень у вибірці (типово 1200)')
            p.add_argument('--sprav', type=int, default=900, help='справ без рішення у вибірці (типово 900)')
            p.add_argument('--zerno', type=int, default=1, help='зерно випадкового вибору: те саме — та сама вибірка')
            p.add_argument('--bez-tekstiv', action='store_true', help='лише скласти вибірки, без завантаження текстів')
    a = ap.parse_args(argv)
    if a.rik_sprav < 2021:
        ap.error('--rik-sprav: протоколів розподілу до 28.04.2021 немає — найраніше 2021')
    if getattr(a, 'vid', None) and a.vid > a.do:
        ap.error('--vid пізніше за --do')
    return a


if __name__ == '__main__':
    _a = argumenty()
    _a.f(_a)
