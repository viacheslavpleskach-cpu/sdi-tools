#!/usr/bin/env python3
"""Суди як юридичні особи за даними ЄДР (Мін'юст, data.gov.ua) — для проєкту «СДІ».

Автор: В'ячеслав Плескач. Версія 1.1 (14.12.2026): UO.zip — найновіший ресурс набору за last_modified
(datagov.ostannii_resurs), а не перший з такою назвою. Версія 1.0 (29.11.2026).

Джерело: набір «Єдиний державний реєстр юридичних осіб, фізичних осіб-підприємців та громадських формувань»
(https://data.gov.ua/dataset/a1799820-195b-4982-8141-6e84f58103e7), файл UO.zip (≈330 МБ, XML ≈3,2 ГБ,
оновлюється щотижня). З нього беруться записи судів: назва, код ЄДРПОУ, стан, керівник і представники
(у частини судів — голова суду з датою і строком повноважень), попередники й правонаступники (реорганізація 2018 р.,
ліквідація), відомості про припинення.

Що ЄДР дає і чого не дає (перевірено 29.11.2026 на даних від 10.11.2026):
  * перейменування без реорганізації (Закон № 4273-IX тощо) — той самий запис і код ЄДРПОУ, назву замінено;
    стару назву у відкритих даних не видно. Старі назви — лише з законодавства (Перейменування_судів_за_Законом_4273-IX.csv);
  * реорганізація і ліквідація — попередники й правонаступники є не завжди (в ОАСК правонаступника не вказано);
  * «в стані припинення» з 2018 р. мають ≈300 чинних судів (окружні суди, які не запрацювали) — стан у ЄДР
    не означає, що суд не діє;
  * написання назв неохайне (префікси «ДЕРЖАВНА ОРГАНІЗАЦІЯ (УСТАНОВА, ЗАКЛАД)», крапки, «областіІ», без області) —
    офіційну назву суду для висновків ЄДР не підтверджує; надійне — код ЄДРПОУ.

Команди:
    python3 -I edr_sudy.py zavantazhyty [--zip uo.zip] [--out Суди_ЄДР.csv]   # завантажити UO.zip і виділити суди
    python3 -I edr_sudy.py poshuk "<фрагмент назви або код ЄДРПОУ>" [--csv Суди_ЄДР.csv]
    python3 -I edr_sudy.py pary Перейменування_судів_за_Законом_4273-IX.csv [--pidtverdyty]
        # колонки «код ЄДРПОУ» і «ЄДР»; з --pidtverdyty — «підтверджено: так», якщо нову назву зареєстровано в ЄДР,
        # а старої там немає (обидві назви з додатка до Закону № 1402-VIII; ЄДР підтверджує державну реєстрацію)
    python3 -I edr_sudy.py kody <тека з Навантаження_суди.csv>   # колонка «код_ЄДРПОУ» у довіднику навантаження
Збіг назв: точний (після очищення запису ЄДР) або «без області» — лише якщо назва до слова «суд» одна в ЄДР
і одна в довіднику; неоднозначні випадки код не отримують і друкуються.
"""
import argparse, csv, json, os, re, sys, tempfile, urllib.request, zipfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
CSV_DEFAULT = os.path.join(HERE, 'Суди_ЄДР.csv')
PACKAGE = 'a1799820-195b-4982-8141-6e84f58103e7'
API = 'https://data.gov.ua/api/3/action/package_show?id=' + PACKAGE
UO_FALLBACK = ('https://data.gov.ua/dataset/03cc1239-3988-4451-aa0d-aadb77448714/resource/'
               'd40cc921-39bb-44fd-be06-dc02589f45c6/download/uo.zip')
UA = 'sdi-tools edr_sudy.py (open data; github.com/viacheslavpleskach-cpu/sdi-tools)'
COURT_OPF = {'СУДИ', 'СУДОВА СИСТЕМА', 'СУД'}
COURT_RE = re.compile(r"(^|\W)СУД(\W|$)|АПЕЛЯЦІЙНИЙ СУД|ВЕРХОВНИЙ СУД|ГОСПОДАРСЬКИЙ СУД|АДМІНІСТРАТИВНИЙ СУД")
FIELDS = ['назва', 'код_ЄДРПОУ', 'форма', 'стан', 'керівник', 'представники', 'попередники', 'правонаступники',
          'початок_припинення', 'припинено', 'реєстрація', 'дані_станом_на']
PREFIXES = ('ДЕРЖАВНА ОРГАНІЗАЦІЯ (УСТАНОВА, ЗАКЛАД) ', 'ОРГАН ДЕРЖАВНОЇ ВЛАДИ ', 'ДЕРЖАВНА УСТАНОВА ')


def clean(s):
    """Ключ назви суду: регістр, апострофи, «м.» = «міста», без префіксів форми, лапок, крапок, описки «областіІ»;
    для районних судів у містах область наприкінці відкидається (як у nav_build.norm_name)."""
    s = (s or '').upper().replace('’', "'").replace('ʼ', "'").replace('`', "'").replace('’', "'")
    s = re.sub(r'[«»"]', '', s).strip()
    for p in PREFIXES:
        if s.startswith(p):
            s = s[len(p):]
    s = re.sub(r'\bМ\.\s*', 'МІСТА ', s)
    s = s.replace('ОБЛАСТІІ', 'ОБЛАСТІ').replace('МІСЬКИЙОННИЙ', 'МІСЬКИЙ')
    s = re.sub(r'\s+', ' ', s).strip(' .')
    if ' СУД МІСТА ' in s:
        s = re.sub(r" [А-ЯІЇЄҐ'-]+(?:СЬКОЇ|ЦЬКОЇ|ЗЬКОЇ) ОБЛАСТІ$", '', s)
    return s


def stem(s):
    """Назва до слова «суд» включно (для збігу записів без області); для судів у містах — і перші 6 літер назви міста
    (записи ЄДР на кшталт «… СУД М. ЧЕРНІВЦІ» замість «міста Чернівців»)."""
    k = clean(s)
    m = re.search(r'^(.*?\bСУД)\b', k)
    st = m.group(1) if m else k
    c = re.search(r"\bСУД МІСТА ([А-ЯІЇЄҐ'-]{1,6})", k)
    return st + (' МІСТА ' + c.group(1) if c else '')


def _get(url, timeout=120):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=timeout)


def download(dest):
    url, stamp = UO_FALLBACK, ''
    try:
        nabir = json.load(_get(API, 30))['result']
        sys.path.insert(0, HERE)
        import datagov  # 1.1: найновіший UO.zip за last_modified, а не перший у переліку
        r = datagov.ostannii_resurs(nabir, r'^UO\.zip$|/uo\.zip$')
        if r is None:
            raise LookupError('у наборі немає ресурсу UO.zip')
        url, stamp = r['url'], (r.get('last_modified') or '')[:10]
    except Exception as e:  # API не відповів — пряме посилання на ресурс
        print(f'API data.gov.ua не відповів ({e}); беру пряме посилання на UO.zip', file=sys.stderr)
    print('Завантажую', url, file=sys.stderr)
    with _get(url, 1800) as r, open(dest, 'wb') as fo:
        lm = r.headers.get('Last-Modified', '')
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            fo.write(b)
    return stamp or lm


def extract(zpath, out, stamp=''):
    rows = []
    with zipfile.ZipFile(zpath) as z:
        info = z.infolist()[0]
        if not stamp:
            stamp = '%04d-%02d-%02d' % info.date_time[:3]
        with z.open(info) as f:
            for _, el in ET.iterparse(f, events=('end',)):
                if el.tag != 'SUBJECT':
                    continue
                opf = (el.findtext('OPF') or '').strip()
                nm = (el.findtext('NAME') or '').strip()
                if opf in COURT_OPF or COURT_RE.search(nm.upper()):
                    sig = [(s.text or '').strip() for s in el.findall('SIGNERS/SIGNER')]
                    tsi = el.find('TERMINATION_STARTED_INFO')
                    rows.append({
                        'назва': nm, 'код_ЄДРПОУ': el.findtext('EDRPOU') or '', 'форма': opf,
                        'стан': el.findtext('STAN') or '',
                        'керівник': ' || '.join(x for x in sig if x.endswith('- керівник')),
                        'представники': ' || '.join(x for x in sig if not x.endswith('- керівник')),
                        'попередники': '; '.join(f"{p.findtext('NAME')} ({p.findtext('CODE')})"
                                                 for p in el.findall('PREDECESSORS/PREDECESSOR') if p.findtext('NAME')),
                        'правонаступники': '; '.join(f"{p.findtext('NAME')} ({p.findtext('CODE')})"
                                                     for p in el.findall('ASSIGNEES/ASSIGNEE') if p.findtext('NAME')),
                        'початок_припинення': '' if tsi is None else ' '.join(' '.join(tsi.itertext()).split()),
                        'припинено': el.findtext('TERMINATED_INFO') or '',
                        'реєстрація': el.findtext('REGISTRATION') or '', 'дані_станом_на': stamp})
                el.clear()
    rows.sort(key=lambda r: (clean(r['назва']), r['код_ЄДРПОУ']))
    with open(out, 'w', newline='', encoding='utf-8-sig') as fo:
        w = csv.DictWriter(fo, fieldnames=FIELDS, delimiter=';', lineterminator='\n')
        w.writeheader(); w.writerows(rows)
    print(f'{out}: {len(rows)} записів судів, дані станом на {stamp}')


def load(path):
    if not os.path.exists(path):
        sys.exit(f'Немає {path}: спершу python3 -I edr_sudy.py zavantazhyty')
    with open(path, encoding='utf-8-sig') as fh:
        return list(csv.DictReader(fh, delimiter=';'))


class Index:
    def __init__(self, rows):
        self.rows = [r for r in rows if r['стан'] != 'скасовано']
        self.exact, self.by_stem = {}, {}
        for r in self.rows:
            self.exact.setdefault(clean(r['назва']), []).append(r)
            self.by_stem.setdefault(stem(r['назва']), []).append(r)

    def find(self, name, stems_in_target=None):
        """('точно' | 'без області' | 'неоднозначно' | 'немає', [записи])."""
        k = clean(name)
        xs = self.exact.get(k, [])
        if xs:
            codes = {x['код_ЄДРПОУ'] for x in xs}
            return ('точно' if len(codes) == 1 else 'неоднозначно'), xs
        st = stem(name)
        cand = [x for x in self.by_stem.get(st, []) if ' МІСТА ' in st or clean(x['назва']) == st
                or k.startswith(clean(x['назва']))]
        if not cand:
            return 'немає', []
        if len({x['код_ЄДРПОУ'] for x in cand}) == 1 and (stems_in_target is None or stems_in_target.get(st, 0) <= 1):
            return 'без області', cand
        return 'неоднозначно', cand


def fmt(xs):
    return '; '.join(f"{x['назва']} [{x['код_ЄДРПОУ']}, {x['стан']}]" for x in xs[:3])


def cmd_poshuk(a):
    rows = load(a.csv)
    q = a.q.strip()
    if q.isdigit():
        hits = [r for r in rows if r['код_ЄДРПОУ'] == q.zfill(8) or q in r['попередники'] + r['правонаступники']]
    else:
        ws = clean(q).split()
        hits = [r for r in rows if all(w in clean(r['назва']) for w in ws)
                or all(w in clean(r['попередники'] + ' ' + r['правонаступники']) for w in ws)]
    if not hits:
        sys.exit('Нічого не знайдено. Спробуйте коротший фрагмент назви.')
    for r in hits[:30]:
        print(f"{r['назва']} | код {r['код_ЄДРПОУ']} | {r['стан']} | {r['форма']} (дані станом на {r['дані_станом_на']})")
        for f in ('керівник', 'представники', 'попередники', 'правонаступники', 'початок_припинення', 'припинено'):
            if r[f]:
                print(f'   {f}: {r[f][:600]}')
    if len(hits) > 30:
        print(f'… ще {len(hits) - 30}; уточніть запит')
    print('Застереження: стан «в стані припинення» з 2018 р. мають і чинні суди; назву перевіряти за законодавством.')


def cmd_pary(a):
    idx = Index(load(a.csv))
    stamp = idx.rows[0]['дані_станом_на'] if idx.rows else ''
    with open(a.pary, encoding='utf-8-sig') as fh:
        rd = csv.DictReader(fh, delimiter=';')
        fields, rows = list(rd.fieldnames), list(rd)
    for f in ('код ЄДРПОУ', 'ЄДР'):
        if f not in fields:
            fields.append(f)
    n_conf = 0
    for r in rows:
        so, xo = idx.find(r['стара назва'])
        sn, xn = idx.find(r['нова назва'])
        if sn in ('точно', 'без області') and so != 'точно':
            r['код ЄДРПОУ'] = xn[0]['код_ЄДРПОУ']
            r['ЄДР'] = (f"нову назву зареєстровано ({sn}: {xn[0]['назва']}; {xn[0]['стан']}), старої назви в ЄДР немає; "
                        f"дані станом на {stamp}")
            if a.pidtverdyty and (r.get('підтверджено') or '').strip().lower() != 'так':
                r['підтверджено'] = 'так'; n_conf += 1
        elif so == 'точно' and sn != 'точно':
            r['код ЄДРПОУ'] = xo[0]['код_ЄДРПОУ']
            r['ЄДР'] = f"у ЄДР досі стара назва ({xo[0]['назва']}; {xo[0]['стан']}); дані станом на {stamp}"
        else:
            r['код ЄДРПОУ'] = ''
            r['ЄДР'] = (f'у ЄДР немає запису ні під старою, ні під новою назвою; дані станом на {stamp}' if sn == so == 'немає'
                        else f'неоднозначно: стара — {so} ({fmt(xo)}), нова — {sn} ({fmt(xn)}); дані станом на {stamp}')
        print(f"{r['стара назва']} → {r['нова назва']}: {r['ЄДР']}")
    with open(a.pary, 'rb') as fh:
        eol = '\r\n' if b'\r\n' in fh.read(4096) else '\n'          # зберегти закінчення рядків файлу
    with open(a.pary, 'w', newline='', encoding='utf-8-sig') as fo:
        w = csv.DictWriter(fo, fieldnames=fields, delimiter=';', lineterminator=eol)
        w.writeheader(); w.writerows(rows)
    print(f'Пар: {len(rows)}; з кодом ЄДРПОУ: {sum(1 for r in rows if r["код ЄДРПОУ"])}; нових «підтверджено: так»: {n_conf}')


def cmd_kody(a):
    idx = Index(load(a.csv))
    p = os.path.join(a.teka, 'Навантаження_суди.csv')
    with open(p, encoding='utf-8') as fh:
        rd = csv.DictReader(fh)
        fields, rows = list(rd.fieldnames), list(rd)
    if 'код_ЄДРПОУ' not in fields:
        fields.append('код_ЄДРПОУ')
    stems = {}
    for r in rows:
        stems[stem(r['суд'])] = stems.get(stem(r['суд']), 0) + 1
    stat, miss = {}, []
    for r in rows:
        s, xs = idx.find(r['суд'], stems)
        if s == 'немає':   # суд перейменовано в ЄДР пізніше або раніше: пробуємо попередні назви
            for old in (r.get('попередні_назви') or '').split(' | '):
                if old:
                    s2, xs2 = idx.find(old.rsplit('@', 1)[0], stems)
                    if s2 in ('точно', 'без області'):
                        s, xs = s2 + ' (попередня назва)', xs2
                        break
        stat[s] = stat.get(s, 0) + 1
        if s.startswith(('точно', 'без області')):
            r['код_ЄДРПОУ'] = xs[0]['код_ЄДРПОУ']
        else:
            r['код_ЄДРПОУ'] = r.get('код_ЄДРПОУ') or ''
            miss.append(f"{r['суд']} — {s}" + (f': {fmt(xs)}' if xs else ''))
    with open(p, 'w', newline='', encoding='utf-8') as fo:
        w = csv.DictWriter(fo, fieldnames=fields, lineterminator='\n')
        w.writeheader(); w.writerows(rows)
    print('Судів:', len(rows), stat)
    if miss:
        print('Без коду (перевірити вручну):\n  ' + '\n  '.join(miss))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sp = ap.add_subparsers(dest='cmd', required=True)
    z = sp.add_parser('zavantazhyty'); z.add_argument('--zip'); z.add_argument('--out', default=CSV_DEFAULT)
    s = sp.add_parser('poshuk'); s.add_argument('q'); s.add_argument('--csv', default=CSV_DEFAULT)
    p = sp.add_parser('pary'); p.add_argument('pary'); p.add_argument('--pidtverdyty', action='store_true')
    p.add_argument('--csv', default=CSV_DEFAULT)
    k = sp.add_parser('kody'); k.add_argument('teka'); k.add_argument('--csv', default=CSV_DEFAULT)
    a = ap.parse_args()
    if a.cmd == 'zavantazhyty':
        if a.zip:
            extract(a.zip, a.out)
        else:
            d = os.path.join(os.path.expanduser('~'), '.cache', 'edr'); os.makedirs(d, exist_ok=True)
            zp = os.path.join(d, 'uo.zip')
            stamp = download(zp)
            extract(zp, a.out, stamp[:10] if stamp[:4].isdigit() else '')
    elif a.cmd == 'poshuk':
        cmd_poshuk(a)
    elif a.cmd == 'pary':
        cmd_pary(a)
    else:
        cmd_kody(a)


if __name__ == '__main__':
    main()
