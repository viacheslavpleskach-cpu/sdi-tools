#!/usr/bin/env python3
"""Пошук у поточних знімках ДСА: «Інформація щодо стану розгляду справ» і «Список справ, призначених до
розгляду». Обидва набори щодня перезаписуються, тому скрипт щоразу бере свіжий файл (кешує його до наступного
оновлення набору).

Автор: В'ячеслав Плескач. Версія 1.6.0 (24.12.2026; повний аудит 23.12.2026, № 1, 2, 6): --judge — за особою, а не за
підрядком: у stan ПІБ записано повністю, у spisok — з ініціалами, тож раніше «Вигаданко С.В.» давав 0 у stan, а «Вигаданко Сергій
Володимирович» — 0 у spisok, обидва без попередження; --case — за ключем справи («№ …», «справа № …», «;», без суфікса чи з ним),
про номери без записів — попередження; --from/--to приймають і ДД.ММ.РРРР (раніше таку дату порівнювали як рядок), переставлені
дати повертаються на місце. Версія 1.5.0 (20.12.2026; незалежний аудит ЄДРСР, № 26): кеш — через kesh_perevirka.py.
Нова версія набору завантажується в тимчасовий файл і замінює стару лише після перевірки формату (ZIP з CSV чи TSV
з потрібними стовпцями; сторінка HTML, обрізаний ZIP — відмова); до цього попередню копію видаляли ДО завантаження,
тож збій лишав без даних. Джерело без дати оновлення (порожній Last-Modified) — «версія невідома»: раніше порожній
рядок версії збігався з порожнім рядком кешу, і старий файл мовчки вважався поточним; тепер такий файл завантажується
наново. Недоступні обидва джерела або збій завантаження — використовується остання справна копія з позначкою віку
(«застаріла копія»), а не помилка без даних. Межі перевірки — у кінці виводу і в <out>.pidsumok.json
(mezhi_perevirky: запит, джерело й версія набору, стан файла кешу, чого не підтверджено; також за 0 знайдених).
Версія 1.4 (14.12.2026): spisok з data.gov.ua — найновіший ресурс набору за last_modified
(datagov.ostannii_resurs), а не перший у переліку. Версія 1.3 (27.11.2026): --dzherelo auto — свіжіший із двох джерел: сайт ДСА або data.gov.ua, якщо
в нього новіший знімок (stan) чи файл новіший більш ніж на 12 год (spisok). Версія 1.2 (27.11.2026): основне джерело — сайт ДСА (court.gov.ua/opendata, ті самі
файли, оновлюються щодня; data.gov.ua після збою 19.11.2026 відповідає, але віддає знімки 15–16.11.2026):
stan — https://dsa.court.gov.ua/dsa/inshe/oddata/532/, spisok — …/oddata/513/. --dzherelo auto (типово: сайт ДСА,
а якщо не відповідає — data.gov.ua) | portal | dsa. Версія 1.1 (21.11.2026): резервне джерело — сайт ДСА.

  stan   — https://data.gov.ua/dataset/7e659fca-90c7-4002-bd96-00f9dbbbd251 (архів ~900 МБ; Верховний Суд — уся
           історія з 2018 р., місцеві й апеляційні суди — лише записи з рухом за останні тижні)
  spisok — https://data.gov.ua/dataset/42eaff6e-45da-4426-b4a1-f30989bfd36f (CSV ~400 МБ; засідання на тижні вперед)

Приклади:
  python3 potochni_dani.py stan --case "757/30191/25-к"
  python3 potochni_dani.py stan --court "Печерський районний суд міста Києва" --judge "Вигадько" --out stan.tsv
  python3 potochni_dani.py spisok --case "757/30191/25-к"
  python3 potochni_dani.py spisok --court "Печерський" --judge "Вигадько" --from 2026-11-09 --to 2026-11-13
Фільтри: --case (номер справи; кілька — через кому або «;»), --court (частина назви, без урахування регістру), --judge (ПІБ у
будь-якому записі або прізвище повністю), --from/--to (для stan — дата стадії, для spisok — дата засідання).
"""
import argparse, csv, io, json, os, re, subprocess, sys, time, zipfile, datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kesh_perevirka as kp  # noqa: E402  (1.5.0, аудит ЄДРСР № 26)
import kliuch_spravy as ks  # noqa: E402  (1.6.0: номер справи, особа, дати — спільні з іншими скриптами)

VERSIIA = '1.6.0'

csv.field_size_limit(10 ** 9)
PKG = {'stan': '7e659fca-90c7-4002-bd96-00f9dbbbd251', 'spisok': '42eaff6e-45da-4426-b4a1-f30989bfd36f'}
DSA = {'stan': 532, 'spisok': 513}


def meta_portal(kind):
    """→ (url, локальна назва, позначка версії, джерело) з data.gov.ua."""
    meta = json.loads(subprocess.run(['curl', '-sS', '-f', '-m', '60', '--retry', '1',
                                      f'https://data.gov.ua/api/3/action/package_show?id={PKG[kind]}'],
                                     check=True, capture_output=True).stdout)['result']
    rs = meta['resources']
    if kind == 'stan':
        rs = [r for r in rs if re.search(r'vid-\d\d-\d\d-\d{4}', r['name'])]
        r = sorted(rs, key=lambda r: re.search(r'vid-(\d\d)-(\d\d)-(\d{4})', r['name']).groups()[::-1])[-1]
    else:
        try:  # 1.4: найновіший ресурс за last_modified, а не перший у переліку (порядок порталу не гарантований)
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import datagov
            r = datagov.ostannii_resurs(meta, r'\.csv') or datagov.ostannii_resurs(meta)
        except ImportError:
            r = max(rs, key=lambda x: x.get('last_modified') or x.get('created') or '')
    return r['url'], r['name'], meta['metadata_modified'], 'data.gov.ua', r.get('last_modified') or meta['metadata_modified']


def meta_dsa(kind):
    """→ (url, локальна назва, позначка версії, джерело) з паспорта набору на сайті ДСА."""
    n = DSA[kind]
    pas = json.loads(subprocess.run(['curl', '-sS', '-f', '-m', '120', '--retry', '2',
                                     f'https://dsa.court.gov.ua/open_data_json.php?json={n}'],
                                    check=True, capture_output=True).stdout)
    fs = [(k, v) for f in pas.get('Файли', []) for k, v in f.items()]
    if kind == 'stan':
        c = []
        for k, v in fs:
            m = re.search(r'від (\d\d)\.(\d\d)\.(\d{4})\.zip$', k)
            if m:
                c.append(((m[3], m[2], m[1]), v, f'stan-rozglyadu-sprav-vid-{m[1]}-{m[2]}-{m[3]}.zip'))
        _, url, name = max(c)
    else:
        url = fs[0][1]; name = 'spisok-sprav-dsa.csv'
    hdr = subprocess.run(['curl', '-sS', '-f', '-I', '-m', '60', url], check=True, capture_output=True).stdout.decode('latin-1')
    lm = (re.search(r'(?im)^last-modified:\s*(.+?)\s*$', hdr) or [0, ''])[1]
    try:
        import email.utils
        lm = email.utils.parsedate_to_datetime(lm).astimezone(dt.timezone.utc).replace(tzinfo=None).isoformat()
    except Exception:
        pass
    return url, name, lm, f'сайт ДСА (oddata/{n})', lm


SVIZHIST_H = 12  # на скільки годин файл data.gov.ua має бути новішим за файл ДСА, щоб брати його (режим auto)


def _vers(kind, m):
    """Ключ свіжості: для stan — дата знімка з назви файлу, далі час файлу (UTC, ISO); для spisok — час файлу."""
    d = re.search(r'vid-(\d\d)-(\d\d)-(\d{4})', m[1])
    t = (m[4] or '')[:19]
    try:
        ts = dt.datetime.fromisoformat(t).replace(tzinfo=dt.timezone.utc).timestamp()
    except ValueError:
        ts = None
    return (d.groups()[::-1] if (kind == 'stan' and d) else None), ts


STOVPTSI = {'stan': ['court_name', 'case_number'], 'spisok': ['court_name', 'case']}
PREFIKS = {'stan': 'stan-rozglyadu', 'spisok': 'spisok'}
OKHOPLENNIA = {'stan': 'поточний знімок: Верховний Суд — уся історія з 2018 р., місцеві й апеляційні суди — лише записи '
                       'з рухом за останні тижні (відсутність справи не означає, що руху не було)',
               'spisok': 'поточний список засідань на тижні вперед; минулі засідання й зняті з розгляду в ньому відсутні'}


def _vyd(name):
    return 'zip_csv' if name.endswith('.zip') else 'tsv'


def _ostannia_spravna(kind, cache):
    """1.5.0: остання справна копія набору в кеші (за часом зміни) або None."""
    kand = []
    for f in os.listdir(cache) if os.path.isdir(cache) else []:
        p = os.path.join(cache, f)
        if not f.startswith(PREFIKS[kind]) or f.endswith(('.part', '.stamp', kp.SUFIKS, '.lock')):
            continue
        if kp.perevir_format(p, _vyd(f), povno=False, stovptsi=STOVPTSI[kind]) is None:
            kand.append((os.path.getmtime(p), p))
    return max(kand)[1] if kand else None


def fresh(kind, cache, src='auto', mezhi=None):
    """auto (1.3): свіжіший із двох — сайт ДСА (основне) або data.gov.ua, якщо в нього новіший знімок (stan) чи файл
    новіший більш ніж на SVIZHIST_H год (spisok), або якщо ДСА не відповідає.
    1.5.0: → (шлях, назва, позначка версії); стан файла кешу — у mezhi (kesh_perevirka.Mezhi)."""
    mezhi = mezhi or kp.Mezhi('potochni_dani.py', VERSIIA)
    os.makedirs(cache, exist_ok=True)
    got = por = None
    if src in ('auto', 'dsa'):
        try:
            got = meta_dsa(kind)
        except Exception as e:
            if src == 'dsa':
                return _bez_dzherela(kind, cache, mezhi, f'сайт ДСА не відповідає ({str(e)[:80]})')
            mezhi.uvaga('сайт ДСА не відповідає — резервне джерело: data.gov.ua (може бути застарілим)')
    if src == 'portal' or got is None:
        try:
            got = meta_portal(kind)
        except Exception as e:
            return _bez_dzherela(kind, cache, mezhi, f'data.gov.ua не відповідає ({str(e)[:80]})'
                                 + ('' if src == 'portal' else '; сайт ДСА теж'))
    elif src == 'auto':
        try:
            por = meta_portal(kind)
        except Exception as e:
            mezhi.uvaga(f'data.gov.ua не відповідає ({str(e)[:60]}) — звірку свіжості пропущено')
            mezhi.ne('чи не новіший набір на data.gov.ua — не перевірено (портал не відповів)')
        if por:
            (dd, dts), (pd, pts) = _vers(kind, got), _vers(kind, por)
            newer = (pd > dd) if (pd and dd and pd != dd) else bool(dts and pts and pts - dts > SVIZHIST_H * 3600)
            if newer:
                print(f'[{kind}] файл data.gov.ua новіший за файл сайту ДСА ({por[1]}, {por[4][:16]} проти '
                      f'{got[1]}, {got[4][:16]} UTC) — беру з порталу', file=sys.stderr)
                got = por
    url, name, stamp_v, where = got[:4]
    stamp_v = (stamp_v or '').strip() or None          # 1.5.0: порожня дата оновлення — версія невідома, а не ''
    path = os.path.join(cache, name)
    vyd = _vyd(name)
    stan, info, prychyna = kp.stan_keshu(path, vyd, stamp_v, STOVPTSI[kind])
    if stan == kp.ZBIGAIETSIA:
        print(f'[{kind}] кеш {name} з {where} (набір оновлено {stamp_v[:16]})', file=sys.stderr)
        mezhi.fail(path, kp.ZBIGAIETSIA, where, stamp_v)
    else:
        if stan == 'пошкоджений':
            mezhi.uvaga(f'кеш {name} непридатний ({prychyna}) — завантажую наново')
        tmp = f'{path}.{os.getpid()}.part'
        t = time.time()
        try:
            subprocess.run(['curl', '-sS', '-L', '-f', '--retry', '3', '-m', '1800', '-o', tmp, url], check=True)
            kp.pryiniaty(tmp, path, vyd, versiia=stamp_v, dzherelo=f'{where}: {url}', stovptsi=STOVPTSI[kind],
                         skrypt=f'potochni_dani.py {VERSIIA}')
        except (subprocess.CalledProcessError, kp.PomylkaKeshu, OSError) as e:
            try:
                os.remove(tmp)
            except OSError:
                pass
            return _bez_dzherela(kind, cache, mezhi, f'{name} з {where} не завантажено ({str(e)[:120]})')
        for f in os.listdir(cache):                   # 1.5.0: старі копії — лише ПІСЛЯ успішної заміни
            if f.startswith(PREFIKS[kind]) and not f.startswith(name) and not f.endswith('.part'):
                try:
                    os.remove(os.path.join(cache, f))
                except OSError:
                    pass
        print(f'[{kind}] завантажено {name} з {where} за {time.time() - t:.0f} с '
              f'(набір оновлено {stamp_v[:16] if stamp_v else "— дата невідома"})', file=sys.stderr)
        if stamp_v:
            mezhi.fail(path, kp.ZAVANTAZHENO, where, stamp_v)
        else:
            mezhi.fail(path, kp.NEVIDOMA, where, None, 'джерело не повідомило дати оновлення набору; файл завантажено щойно')
    mezhi.perevireno(f'{name} з {where}, набір оновлено {stamp_v[:16] if stamp_v else "— невідомо"}')
    return path, name, (stamp_v or 'дата невідома') + (f' ({where})' if where != 'data.gov.ua' else '')


def _bez_dzherela(kind, cache, mezhi, prychyna):
    """1.5.0: нову версію не отримано — остання справна копія з позначкою віку або зупинка."""
    stara = _ostannia_spravna(kind, cache)
    if not stara:
        sys.exit(f'[{kind}] {prychyna}; справної копії в кеші {cache} немає — даних немає.')
    info = kp.prochytaty_versiiu(stara) or {}
    mezhi.uvaga(f'{prychyna}. Використано останню справну копію {os.path.basename(stara)} '
                f'(набір оновлено {info.get("versiia") or "— невідомо"}; {kp.vik(stara)})')
    mezhi.fail(stara, kp.ZASTARILA, info.get('dzherelo', ''), info.get('versiia'), prychyna)
    return stara, os.path.basename(stara), f'{info.get("versiia") or "дата невідома"} (застаріла копія)'


def rows(path):
    def rd(t):
        r = csv.reader(t, delimiter='\t')
        h = [c.strip('"').strip('﻿') for c in next(r)]
        for x in r:
            yield dict(zip(h, x))
    if path.endswith('.zip'):
        z = zipfile.ZipFile(path)
        for nm in z.namelist():
            if nm.lower().endswith('.csv'):
                with z.open(nm) as f:
                    yield from rd(io.TextIOWrapper(f, encoding='utf-8', errors='replace', newline=''))
    else:
        with open(path, encoding='utf-8', errors='replace', newline='') as f:
            yield from rd(f)


def iso(d):
    try:
        return dt.datetime.strptime(d[:10], '%d.%m.%Y').date().isoformat()
    except Exception:
        return ''


def data_zapytu(s, name):
    for f in ('%Y-%m-%d', '%d.%m.%Y'):
        try:
            return dt.datetime.strptime(s.strip(), f).date().isoformat()
        except ValueError:
            pass
    sys.exit(f'{name}: не розпізнано дату «{s}» (потрібно РРРР-ММ-ДД або ДД.ММ.РРРР).')


def vidibraty(zapysy, kind, nomery, court, suddia, dfrom, dto):
    """1.6.0: записи набору за фільтрами: справа — за ключем (kliuch_spravy.py), суддя — за особою."""
    kliuchi = {k for n in nomery for k in ks.dviinyky(ks.kliuch(n))[0]}
    ck, jk, nk, dk = ('court_name', 'judge', 'case_number', 'stage_date') if kind == 'stan' else ('court_name', 'judges', 'case', 'date')
    out = []
    for x in zapysy:
        if kliuchi and ks.kliuch(x.get(nk) or '') not in kliuchi: continue
        if court and court.lower() not in (x.get(ck) or '').lower(): continue
        if suddia:
            r = [suddia.riven(x.get(p) or '') for p in dict.fromkeys((jk, 'judges'))]
            if not any(r): continue
        d = iso(x.get(dk) or '')
        if dfrom and d < dfrom: continue
        if dto and d > dto: continue
        out.append(x)
    out.sort(key=lambda x: (iso(x.get(dk) or ''), x.get(dk) or ''))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('kind', choices=['stan', 'spisok'])
    ap.add_argument('--case'); ap.add_argument('--court'); ap.add_argument('--judge')
    ap.add_argument('--from', dest='dfrom'); ap.add_argument('--to', dest='dto')
    ap.add_argument('--cache', default='potochni_cache'); ap.add_argument('--out')
    ap.add_argument('--dzherelo', choices=['auto', 'portal', 'dsa'], default='auto',
                    help='auto — свіжіший із двох (сайт ДСА; data.gov.ua — якщо новіший або ДСА не відповідає); portal; dsa')
    a = ap.parse_args()
    if not (a.case or a.court or a.judge):
        sys.exit('Задайте --case, --court або --judge.')
    nomery, uvahy = ks.nomery_zapytu(a.case)
    if a.case is not None and not nomery:
        sys.exit(f'--case «{a.case}»: немає номера справи (потрібно, напр., 000/12345/24-к).')
    try:
        suddia = ks.Suddia(a.judge) if a.judge is not None else None
    except ValueError as e:
        sys.exit(str(e))
    a.dfrom = data_zapytu(a.dfrom, '--from') if a.dfrom else None
    a.dto = data_zapytu(a.dto, '--to') if a.dto else None
    a.dfrom, a.dto, u = ks.poriadok_dat(a.dfrom, a.dto)
    mezhi = kp.Mezhi('potochni_dani.py', VERSIIA, a.kind)
    for x in uvahy + ([u] if u else []):
        mezhi.uvaga(x)
    mezhi.zapyt(nabir=a.kind, case=a.case, court=a.court, judge=a.judge, vid=a.dfrom, do=a.dto)
    path, name, stamp = fresh(a.kind, a.cache, a.dzherelo, mezhi)
    mezhi.ne(OKHOPLENNIA[a.kind])
    t = time.time()
    out = vidibraty(rows(path), a.kind, nomery, a.court, suddia, a.dfrom, a.dto)
    nk = 'case_number' if a.kind == 'stan' else 'case'
    for x in ks.uvahy_bez_zapysiv(nomery, {x.get(nk) or '' for x in out}) + (
            suddia.uvahy() + suddia.uvahy_sudy(x.get('court_name') for x in out) if suddia else []):
        mezhi.uvaga(x)
    for k, v in ks.superechlyvi_sufiksy({x.get(nk) or '' for x in out}).items() if nomery else []:
        mezhi.uvaga(f'під номером {k} — справи з різними літерами в кінці: {", ".join(v)}; перевірити, чи це та сама справа')
    print(f'Знайдено {len(out)} записів за {time.time() - t:.0f} с. Джерело: {name}, набір оновлено {stamp}', file=sys.stderr)
    mezhi.perevireno(f'записів, що відповідають умовам: {len(out)}')
    if a.out:                                          # 1.5.0: підсумок — і за 0 знайдених
        mezhi.zapysaty(a.out, znaideno=len(out), dzherelo=name, nabir_onovleno=stamp)
    print(mezhi.tekst(), file=sys.stderr)
    if not out:
        return
    cols = list(out[0].keys())
    if a.out:
        with open(a.out, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=cols, delimiter='\t', lineterminator='\n'); w.writeheader(); w.writerows(out)
        print(f'  → {a.out}', file=sys.stderr)
    else:
        print('\t'.join(cols))
        for x in out[:200]:
            print('\t'.join(str(x.get(c, ''))[:250] for c in cols))


if __name__ == '__main__':
    main()
