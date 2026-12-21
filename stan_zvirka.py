#!/usr/bin/env python3
"""Звірка дат стадій «Стану розгляду справ» з реальними подіями у справах — відтворювана таблиця відповідностей.

Автор: В'ячеслав Плескач. Версія 1.0.1 (21.12.2026; аудит ЄДРСР, рецензія раунду 3, № 43): неповне покриття суду
за D…D+10 — «не перевірено», а не «не знайдено». Версія 1.0.0 (20.12.2026; незалежний аудит ЄДРСР № 22, рецензія раунду 2, розд. 4: «з'ясувати,
до яких подій належать позначки −1; таблицю звіряти за унікальними подіями»). Довідник відкритих даних судів, § 4.4,
спирався на звірку 11.11.2026, первинну таблицю якої не збережено; цей скрипт зберігає її щоразу.

Дві команди (обидві — з робочої теки, не з теки sdi-tools):

1) zbir — записи стану розгляду для справ із переліку подій з архівів сайту ДСА (набір oddata/532, паспорт json=532):
   щоденні файли з 01.11.2019 (до 19.11.2023 у них лише події дня), місячні файли до 11.2019; для кожної події — файли
   днів від D−1 до D+10 (місячні — місяців, що їх покривають). Кеш — ~/.cache/stan_zvirka (файли без змін не
   завантажуються вдруге; розмір звіряється із заголовком Content-Length).
    python3 -I /home/claude/sdi-tools/stan_zvirka.py zbir --podii podii.tsv --vykhid zapysy.tsv
   → zapysy.tsv: суд, справа, провадження, дата реєстрації, дата стадії, стадія, результат, вид, файл джерела (без
     учасників і складу суду); zapysy.tsv.pokryttia.json — які файли взято і яких днів у джерелі немає.
   Записи з індексу стану розгляду (2023–11.2026) — `stan_poshuk.py sprava "<номер>" --tsv f.tsv` і далі --zapysy f.tsv.

2) zvirka — таблиця відповідностей і зведення:
    python3 -I /home/claude/sdi-tools/stan_zvirka.py zvirka --podii podii.tsv --zapysy zapysy.tsv [--zapysy f2.tsv] \\
        --out zvirka
   → zvirka.tsv (подія → найближчий запис стадії тієї самої справи й суду в межах −1…+10 днів, зсув, усі записи вікна),
     zvirka.zvedennia.tsv (за видом події: 0, +1, +2…+10, −1, немає запису, не перевірено — кожна подія один раз),
     zvirka.md (те саме для документа проєкту), zvirka.pidsumok.json.

Формат podii.tsv (UTF-8, табуляція): id, sprava, sud (частина назви суду), vyd (вид події), data (РРРР-ММ-ДД),
dzherelo (де в документі; без персональних даних); необов'язково inshi_nomery — інші номери, під якими справа може бути
в даних (через кому; напр. загальний номер після об'єднання справ — у стані розгляду об'єднані провадження записано
під ним). Вид події — вільний текст; у зведенні групується як є.

Що є в джерелі (перевірено 20.12.2026): щоденні файли до 19.11.2023 — лише записи, внесені того дня (stage_date =
день файла), і не всі суди подають їх щодня (ОАСК у січні–лютому 2022 — 0–2 записи на день); місячні файли 2017 —
10.2019 — провадження, ЗАРЕЄСТРОВАНІ в цьому місяці, з кількома записами стадій, зокрема пізнішими (експорт 09.2020).
Тому подія без запису, коли суду в даних днів вікна немає взагалі, — «не перевірено», а не «немає запису».

Правила звірки: збіг — запис тієї самої справи (ключ справи версії 2, kliuch_spravy.py — інстанції з тим самим номером
разом) і суду (назва містить sud); зсув = дата стадії − дата події; найближчий — найменший |зсув|, за рівності —
додатний (запис після події). −1 рахується окремо (у звірці 11.11.2026 такі записи були записами про розподіл).
«Не перевірено» — якщо записів у вікні немає, а файлів хоча б одного дня вікна в джерелі немає (прогалини ДСА:
22.03–05.08.2021, 31.03–10.08.2022 тощо) або в днях D…D+10 суду в даних немає зовсім; dni_z_danymy_sudu — у скількох
із 11 днів D…D+10 суд у даних є (для «немає запису» з малим числом — покриття часткове). Учасників справи скрипт не
читає й не пише.
"""
import argparse, csv, datetime as dt, json, os, re, subprocess, sys, urllib.request

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)
import kliuch_spravy as ks  # noqa: E402

VERSIIA = '1.0.1'
PASPORT = 'https://dsa.court.gov.ua/open_data_json.php?json=532'
KESH = os.path.expanduser(os.environ.get('STAN_ZVIRKA_KESH', '~/.cache/stan_zvirka'))
UA = 'SDI-stan-zvirka/1.0 (+https://github.com/viacheslavpleskach-cpu/sdi-tools)'
VIKNO = (-1, 10)
POLIA = ['court_name', 'case_number', 'case_proc', 'registration_date', 'stage_date', 'stage_name', 'cause_result',
         'type', 'fail']
MIS = {'січень': 1, 'лютий': 2, 'березень': 3, 'квітень': 4, 'травень': 5, 'червень': 6, 'липень': 7, 'серпень': 8,
       'вересень': 9, 'жовтень': 10, 'листопад': 11, 'грудень': 12}
csv.field_size_limit(2 ** 31 - 1)


def d_(s):
    s = (s or '').strip()
    if re.fullmatch(r'\d{4}-\d\d-\d\d.*', s):
        return dt.date.fromisoformat(s[:10])
    m = re.fullmatch(r'(\d\d)\.(\d\d)\.(\d{4}).*', s)
    return dt.date(int(m[3]), int(m[2]), int(m[1])) if m else None


def chytaty_podii(path):
    with open(path, encoding='utf-8', newline='') as f:
        podii = list(csv.DictReader(f, delimiter='\t'))
    brak = [k for k in ('id', 'sprava', 'sud', 'vyd', 'data') if podii and k not in podii[0]]
    if brak or not podii:
        sys.exit(f'{path}: немає колонок {brak or "(порожній файл)"}')
    for p in podii:
        if d_(p['data']) is None:
            sys.exit(f'{path}: подія {p["id"]} — дата «{p["data"]}» не РРРР-ММ-ДД')
    return podii


# ---------------------------------------------------------------- zbir
def pasport():
    req = urllib.request.Request(PASPORT, headers={'User-Agent': UA})
    d = json.loads(urllib.request.urlopen(req, timeout=120).read().decode('utf-8'))
    dni, misiatsi = {}, {}
    for it in d['Файли']:
        (n, u), = it.items()
        m = re.search(r'від (\d\d)\.(\d\d)\.(\d{4})', n)
        if m:
            dni[dt.date(int(m[3]), int(m[2]), int(m[1]))] = (n, u)
            continue
        m = re.search(r'за (\w+) (\d{4}) року', n)
        if m and m[1] in MIS:
            misiatsi[(int(m[2]), MIS[m[1]])] = (n, u)
    return dni, misiatsi


def zavantazhyty(n, u):
    """Файл набору в кеш (через тимчасовий, розмір — за Content-Length). → шлях."""
    os.makedirs(KESH, exist_ok=True)
    p = os.path.join(KESH, os.path.basename(u))
    r = subprocess.run(['curl', '-sIL', '--max-time', '60', '-A', UA, u], capture_output=True, text=True)
    dov = [int(x.split(':', 1)[1]) for x in r.stdout.splitlines() if x.lower().startswith('content-length:')]
    dov = dov[-1] if dov else None
    if os.path.exists(p) and (dov is None or os.path.getsize(p) == dov):
        return p
    tmp = p + '.tmp'
    r = subprocess.run(['curl', '-sSL', '--fail', '--max-time', '1800', '-A', UA, '-o', tmp, u], capture_output=True, text=True)
    if r.returncode or (dov is not None and os.path.getsize(tmp) != dov):
        if os.path.exists(tmp):
            os.remove(tmp)
        raise IOError(f'{n}: не завантажено ({r.stderr.strip()[:120] or "розмір не збігається"})')
    os.replace(tmp, p)
    return p


def potribni_faily(podii, dni, misiatsi):
    """→ ({(назва, адреса): {дні, які файл покриває}}, [дні вікон, яких у джерелі немає])."""
    faily, nemaie = {}, set()
    for p in podii:
        D = d_(p['data'])
        for k in range(VIKNO[0], VIKNO[1] + 1):
            x = D + dt.timedelta(days=k)
            if x in dni:
                faily.setdefault(dni[x], set()).add(x.isoformat())
            elif (x.year, x.month) in misiatsi and x < dt.date(2019, 11, 1):
                faily.setdefault(misiatsi[(x.year, x.month)], set()).add(x.isoformat())
            else:
                nemaie.add(x.isoformat())
    return faily, sorted(nemaie)


def kliuchi_podii(p):
    return {ks.kliuch(x) for x in [p['sprava']] + (p.get('inshi_nomery') or '').split(',') if x.strip()}


def cmd_zbir(a):
    podii = chytaty_podii(a.podii)
    kliuchi = set().union(*(kliuchi_podii(p) for p in podii))
    sudy = sorted({p['sud'].strip().lower() for p in podii})
    dni, misiatsi = pasport()
    faily, nemaie = potribni_faily(podii, dni, misiatsi)
    print(f'Подій {len(podii)}, справ {len(kliuchi)}; файлів ДСА {len(faily)}; днів вікон без файла в джерелі {len(nemaie)}')
    zapysy, vziato, pomylky = [], [], []
    for i, ((n, u), dni_f) in enumerate(sorted(faily.items()), 1):
        try:
            p = zavantazhyty(n, u)
        except IOError as e:
            pomylky.append(str(e)); print('  !', e); continue
        k0, za_sudom = 0, {sd: 0 for sd in sudy}
        with open(p, encoding='utf-8', errors='replace', newline='') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                sud_r = (r.get('court_name') or '').lower()
                for sd in sudy:
                    if sd in sud_r:
                        za_sudom[sd] += 1
                if ks.kliuch(r.get('case_number', '')) in kliuchi:
                    zapysy.append({k: (r.get(k) or '').strip() for k in POLIA[:-1]} | {'fail': n})
                    k0 += 1
        vziato.append({'fail': n, 'adresa': u, 'dni': sorted(dni_f), 'zapysiv_sprav': k0, 'zapysiv_sudu': za_sudom})
        print(f'  [{i}/{len(faily)}] {n}: записів цих справ {k0}; суду: ' + ', '.join(str(v) for v in za_sudom.values()))
    with open(a.vykhid, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, POLIA, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(zapysy)
    pokr = {'versiia': VERSIIA, 'dzherelo': PASPORT, 'faily': vziato, 'dni_bez_faila': nemaie, 'pomylky': pomylky,
            'zapysiv': len(zapysy)}
    json.dump(pokr, open(a.vykhid + '.pokryttia.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'→ {a.vykhid}: {len(zapysy)} записів; покриття — {a.vykhid}.pokryttia.json'
          + (f'; ПОМИЛКИ завантаження: {len(pomylky)}' if pomylky else ''))
    return 1 if pomylky else 0


# ---------------------------------------------------------------- zvirka
def chytaty_zapysy(shliakhy):
    """→ (записи, дні без файла, {день: {суд: записів суду у файлах дня}} — лише для зібраних zbir)."""
    zap, nemaie, sud_dnia = [], set(), {}
    for s in shliakhy:
        with open(s, encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                r['_d'] = d_(r.get('stage_date'))
                r['_k'] = ks.kliuch(r.get('case_number', ''))
                zap.append(r)
        pj = s + '.pokryttia.json'
        if os.path.exists(pj):
            pk = json.load(open(pj, encoding='utf-8'))
            nemaie |= set(pk.get('dni_bez_faila', []))
            for f in pk.get('faily', []):
                for dn in f.get('dni', []):
                    for sd, n in (f.get('zapysiv_sudu') or {}).items():
                        sud_dnia.setdefault(dn, {}).setdefault(sd, 0)
                        sud_dnia[dn][sd] += n
    return zap, nemaie, sud_dnia


def zvirka(podii, zapysy, nemaie=(), sud_dnia=None):
    """→ рядки таблиці відповідностей (по одному на подію). sud_dnia — {день: {суд: записів}}: якщо в усіх днях вікна
    записів суду немає, подія без запису — «не перевірено (суду немає в даних днів вікна)»."""
    nemaie, sud_dnia = set(nemaie), sud_dnia or {}
    za_kl = {}
    for r in zapysy:
        if r['_d']:
            za_kl.setdefault(r['_k'], []).append(r)
    ryadky = []
    for p in podii:
        D, kk, sud = d_(p['data']), kliuchi_podii(p), p['sud'].strip().lower()
        vikno = sorted((r for k in kk for r in za_kl.get(k, []) if sud in r.get('court_name', '').lower()
                        and VIKNO[0] <= (r['_d'] - D).days <= VIKNO[1]), key=lambda r: ((r['_d'] - D).days, r.get('stage_name', '')))
        if vikno:
            best = min(vikno, key=lambda r: (abs((r['_d'] - D).days), -(r['_d'] - D).days))
            zsuv = (best['_d'] - D).days
            stan, stadiia, data_st = 'знайдено', best.get('stage_name', ''), best['_d'].isoformat()
            if ks.kliuch(best.get('case_number', '')) != ks.kliuch(p['sprava']):
                stan = 'знайдено за іншим номером'
        else:
            dni = {(D + dt.timedelta(days=x)).isoformat() for x in range(VIKNO[0], VIKNO[1] + 1)}
            zsuv, stadiia, data_st = '', '', ''
            pislia = {(D + dt.timedelta(days=x)).isoformat() for x in range(0, VIKNO[1] + 1)}
            pokryto = [d for d in pislia if d in sud_dnia]
            if dni & nemaie:
                stan = 'не перевірено (немає файлів днів вікна)'
            elif pokryto and all(sud_dnia[d].get(sud, 0) == 0 for d in pokryto):
                stan = 'не перевірено (суду немає в даних днів D…D+10)'
            elif len(pokryto) != len(pislia) or any(sud_dnia[d].get(sud, 0) <= 0 for d in pokryto):
                stan = 'не перевірено (неповне покриття суду за D…D+10)'
            else:
                stan = 'немає запису'
        dni_sudu = ''
        if sud_dnia:
            dni_sudu = sum(1 for x in range(0, VIKNO[1] + 1)
                           if sud_dnia.get((D + dt.timedelta(days=x)).isoformat(), {}).get(sud, 0) > 0)
        ryadky.append({'id': p['id'], 'sprava': p['sprava'], 'sud': p['sud'], 'vyd': p['vyd'], 'data': D.isoformat(),
                       'stan': stan, 'zsuv': zsuv, 'dni_z_danymy_sudu': dni_sudu, 'stadiia': stadiia, 'data_stadii': data_st,
                       'zapysy_vikna': '; '.join(f"{r.get('stage_name', '')} {r['_d']:%d.%m.%Y} ({(r['_d'] - D).days:+d})" for r in vikno),
                       'dzherelo': p.get('dzherelo', '')})
    return ryadky


def koshyk(r):
    if not r['stan'].startswith('знайдено'):
        return 'немає запису' if r['stan'] == 'немає запису' else 'не перевірено'
    z = int(r['zsuv'])
    return {-1: '−1', 0: '0', 1: '+1'}.get(z, '+2…+10')


KOSHYKY = ['0', '+1', '+2…+10', '−1', 'немає запису', 'не перевірено']


def zvedennia(ryadky):
    zv = {}
    for r in ryadky:
        zv.setdefault(r['vyd'], {k: 0 for k in KOSHYKY})[koshyk(r)] += 1
    return zv


def cmd_zvirka(a):
    podii = chytaty_podii(a.podii)
    zapysy, nemaie, sud_dnia = chytaty_zapysy(a.zapysy)
    ryadky = zvirka(podii, zapysy, nemaie, sud_dnia)
    zv = zvedennia(ryadky)
    pol = list(ryadky[0])
    with open(a.out + '.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, pol, delimiter='\t', lineterminator='\n'); w.writeheader(); w.writerows(ryadky)
    with open(a.out + '.zvedennia.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['vyd', 'podii'] + KOSHYKY)
        for v, c in zv.items():
            w.writerow([v, sum(c.values())] + [c[k] for k in KOSHYKY])
    md = [f'# Звірка дат стадій із подіями ({len(ryadky)} подій)', '',
          f'stan_zvirka.py {VERSIIA}; вікно {VIKNO[0]}…+{VIKNO[1]} днів; кожна подія — один раз.', '',
          '| Вид події | Подій | ' + ' | '.join(KOSHYKY) + ' |', '|---|---|' + '---|' * len(KOSHYKY)]
    md += [f'| {v} | {sum(c.values())} | ' + ' | '.join(str(c[k]) for k in KOSHYKY) + ' |' for v, c in zv.items()]
    md += ['', '| id | Справа | Подія | Дата | Результат | Зсув | Стадія | Днів D…D+10 із даними суду | Записи у вікні |',
           '|---|---|---|---|---|---|---|---|---|']
    md += [f"| {r['id']} | {r['sprava']} | {r['vyd']} | {r['data']} | {r['stan']} | {r['zsuv']} | {r['stadiia']} | "
           f"{r['dni_z_danymy_sudu']} | {r['zapysy_vikna'] or '—'} |" for r in ryadky]
    open(a.out + '.md', 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    json.dump({'versiia': VERSIIA, 'podii': len(ryadky), 'zvedennia': zv,
               'dni_bez_faila': sorted(nemaie), 'zapysy': a.zapysy}, open(a.out + '.pidsumok.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\n'.join(md[:6 + len(zv)]))
    print(f'→ {a.out}.tsv, .zvedennia.tsv, .md, .pidsumok.json')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sp = ap.add_subparsers(dest='cmd', required=True)
    z = sp.add_parser('zbir'); z.add_argument('--podii', required=True); z.add_argument('--vykhid', required=True)
    v = sp.add_parser('zvirka'); v.add_argument('--podii', required=True)
    v.add_argument('--zapysy', action='append', required=True); v.add_argument('--out', required=True)
    a = ap.parse_args()
    return cmd_zbir(a) if a.cmd == 'zbir' else cmd_zvirka(a)


if __name__ == '__main__':
    sys.exit(main())
