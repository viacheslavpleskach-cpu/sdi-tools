#!/usr/bin/env python3
"""Аналіз руху справ судді за всіма документами ЄДРСР (рішення + ухвали).

Автор: В'ячеслав Плескач. Версія 1.4.0 (20.12.2026; незалежний аудит ЄДРСР № 30): обмін між кроками — TSV, а не pickle
(pd.read_pickle виконує код із файла, а обидва шляхи приходили з командного рядка без перевірки походження); вхідні
таблиці перевіряються за схемою — обов'язкові колонки, doc_id лише цифри, дата ухвалення — дата, вид ухвали — з відомого
переліку; файли .pkl / pickle не читаються (повторити крок uhv). Версія 1.3.0 (20.12.2026): ключ справи версії 2 — спільний kliuch_spravy.py (будь-яке тире — «-»; незалежний аудит ЄДРСР № 10). Версія 1.2.0 (20.12.2026; незалежний аудит ЄДРСР, № 1): документи інших суддів беруться
лише до END включно (раніше акт іншого судді, ухвалений ПІСЛЯ дати зрізу, змінював стан на дату зрізу); сам пізніший акт
іншого судді вже не означає «передано іншому» — це стан «не встановлено» з датою цього акта; «передано» — лише за
протоколом автоматизованого розподілу (--protokoly), з датою й суддею-доповідачем як підставою; той самий суддя в іншому
записі ПІБ («Вовк С. В.» / «Вовк Сергій Володимирович») не вважається іншим суддею. У результаті — колонки stan
(завершена / незавершена / передана / не встановлено / без відкриття), pidstava, inshyi_akt, zriz.
Версія 1.1 (14.11.2026): дата оцінки END — параметр (раніше була жорстко 15.12.2022, день ліквідації ОАСК).

1) edrsr_vybirka.py meta --court <код> --judge "<Суддя І. Б.>" (усі форми) → TSV; texts → TXT.
2) python3 -I ukhvaly_stan_sprav.py uhv   <tsv> <txtdir> <kinds.tsv>
   — вид кожної ухвали за резолютивною частиною (OPEN, CLOSE, LEAVE, RETURN, SUSPEND, EVIDENCE …).
3) python3 -I ukhvaly_stan_sprav.py cases <kinds.tsv> <усі_документи_суду.tsv> "<Суддя>" <cases.tsv> [END РРРР-ММ-ДД]
        [--protokoly <протоколи.tsv>]
   — стан кожної справи на END: завершена / незавершена / передана іншому судді (лише за протоколом) /
   не встановлено (є пізніший акт іншого судді до END, протоколу немає); днів без документів.
   END — дата, станом на яку оцінюється стан (типово — сьогодні; для ОАСК — 2022-12-15). Документи після END не
   враховуються ні в справах судді, ні в документах інших суддів.
   <усі_документи_суду.tsv> — результат edrsr_vybirka.py meta по суду (колонки judge, cause_num, adjudication_date).
   Усі таблиці — TSV (UTF-8); з 1.4.0 pickle не читається й не пишеться.
   <протоколи.tsv> — результат protokoly_poshuk.py --case-file/--court … --out (колонки case_number, reporting_judge,
   date_any): передачу підтверджує протокол у справі з датою після останнього документа судді й не пізніше END, у якому
   суддя-доповідач — інший. Провадження, роль і інстанцію в протоколі звіряти вручну (у вибірці ЄДРСР номера
   провадження немає).
Незавершена справа: суддя відкрив/прийняв провадження, а до END немає підсумкового акта
(рішення, закриття провадження, залишення позову без розгляду, повернення, відмова у відкритті,
передача за підсудністю) або після нього провадження продовжено, і до END немає акта іншого судді в цій справі.
Акт іншого судді сам собою передачі не доводить (заміна на час відпустки, інше провадження, слідчий суддя, інша роль) —
такі справи не зараховуються ні до незавершених, ні до переданих: стан «не встановлено», у висновок — лише з протоколом.
Перевірка: такі справи мають з'являтися в документах інших судів у наступних роках.
"""
import sys, os, re, html
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kliuch_spravy as ks  # noqa: E402  (аудит ЄДРСР № 10: ключ справи версії 2)


RES = re.compile(r'У\s?Х\s?В\s?А\s?Л\s?И\s?В|П\s?О\s?С\s?Т\s?А\s?Н\s?О\s?В\s?И\s?В|В\s?И\s?Р\s?І\s?Ш\s?И\s?В|ухвалив\s*:|постановив\s*:|вирішив\s*:')


def clean(t):
    if re.search(r'<(html|meta|body|!--)', t[:5000], re.I):
        t = re.sub(r'(?is)<(style|script|head)[^>]*>.*?</\1>', ' ', t)
        t = re.sub(r'(?s)<!--.*?-->', ' ', t)
        t = re.sub(r'<[^>]+>', ' ', t)
        t = html.unescape(t)
    t = t.replace('`', "'").replace('’', "'").replace('ʼ', "'")
    return re.sub(r'\s+', ' ', t)


def resol(t):
    ms = list(RES.finditer(t))
    if ms:
        return t[ms[-1].end():ms[-1].end() + 1500]
    return t[-1200:]


def kind(r):
    s = r.lower()
    head = s[:600]
    if re.search(r'відмовити\s+(у|в)\s+відкритті|(у|в)\s+відкритті\s+провадження[^.]{0,300}відмовити', head): return 'REFUSE_OPEN'
    if re.search(r'передати[^.]{0,160}(за\s+підсудністю|за\s+територіальною)|направити[^.]{0,120}за\s+(територіальною\s+)?підсудністю', head): return 'TRANSFER'
    if re.search(r'закрити\s+провадження', head) and 'підготовче' not in head[:80]: return 'CLOSE'
    if re.search(r'(позов\w*\s+заяв\w*|позов|адміністративн\w+\s+справ\w*)[^.]{0,150}залишити\s+без\s+розгляду|залишити\s+без\s+розгляду[^.]{0,60}(позов|адміністративн\w+\s+справ)', head) and not re.search(r'забезпеч', head[:250]):
        return 'LEAVE'
    if re.search(r'(позовну\s+заяву|позов)[^.]{0,80}повернути|повернути[^.]{0,80}позовн', head): return 'RETURN'
    if re.search(r'відкрити\s+(\w+\s+){0,3}провадження|відкрити\s+провадження|прийняти\s+позовну\s+заяву\s+до\s+розгляду', head) and not re.search(r'апеляц', head[:200]): return 'OPEN'
    if re.search(r'прийняти\s+(адміністративну\s+)?справу[^.]{0,60}до\s+(свого\s+)?провадження|прийняти\s+до\s+(свого\s+)?провадження', head): return 'ACCEPT'
    if 'без руху' in head: return 'NO_MOTION'
    if re.search(r'зупинити\s+провадження', head): return 'SUSPEND'
    if re.search(r'поновити\s+провадження', head): return 'RESUME'
    if re.search(r"об'єднати", head): return 'JOIN'
    if re.search(r'відвід|самовідвід', head): return 'RECUSAL'
    if re.search(r'витребувати|зобов\'язати[^.]{0,80}(надати|подати)', head): return 'EVIDENCE'
    if re.search(r'загального\s+позовного\s+провадження|спрощеного\s+позовного', head): return 'PROC_FORM'
    if re.search(r'призначити[^.]{0,80}(засідання|розгляд)|закрити\s+підготовче', head): return 'HEARING'
    if re.search(r'описк|арифметичн|роз\'ясн', head): return 'POST'
    if re.search(r'судов\w+\s+контрол|звіт|виконавч\w+\s+(лист|документ)|замін\w+\s+(сторон|стягувач|боржник)', head): return 'ENFORCE'
    if re.search(r'забезпеч', head): return 'SECURE'
    if re.search(r'апеляційн', head): return 'APPEAL'
    if re.search(r'залучити|третьої\s+особи|третьою\s+особою', head): return 'PARTY'
    if re.search(r'клопотанн|заяв', head): return 'MOTION'
    return 'OTHER'


KINDS_VIDOMI = {'DECISION', 'NOTEXT', 'REFUSE_OPEN', 'TRANSFER', 'CLOSE', 'LEAVE', 'RETURN', 'OPEN', 'ACCEPT', 'NO_MOTION',
                'SUSPEND', 'RESUME', 'JOIN', 'RECUSAL', 'EVIDENCE', 'PROC_FORM', 'HEARING', 'POST', 'ENFORCE', 'SECURE',
                'APPEAL', 'PARTY', 'MOTION', 'OTHER'}   # 1.4.0: усі види, які пише крок uhv


def chytaty_tablytsiu(path, kolonky, imia, z_doc_id=False, z_kind=False):
    """1.4.0 (аудит ЄДРСР № 30): вхідна таблиця — лише TSV з перевіркою схеми. pickle (pd.read_pickle виконує код із
    файла) не читається; бракує колонки, doc_id не цифри, дата не дата, невідомий вид ухвали — зупинка з причиною."""
    with open(path, 'rb') as f:
        poch = f.read(2)
    if path.lower().endswith(('.pkl', '.pickle')) or poch[:1] == b'\x80':
        sys.exit(f'{imia}: {path} — файл pickle; з 1.4.0 таблиці лише TSV (pickle може виконати код). '
                 'Повторіть крок uhv (kinds.tsv) і візьміть результат meta (TSV) для документів суду.')
    df = pd.read_csv(path, sep='\t', dtype=str)
    brak = [c for c in kolonky if c not in df.columns]
    if brak:
        sys.exit(f'{imia}: у {path} немає колонок {", ".join(brak)}')
    pomylky = []
    if z_doc_id:
        bad = df[~df.doc_id.fillna('').str.fullmatch(r'\d{1,12}')]
        pomylky += [f'doc_id {v!r} — не число' for v in bad.doc_id.head(5)]
    d = pd.to_datetime(df.adjudication_date.fillna('').str[:10], format='%Y-%m-%d', errors='coerce')
    bad = df[d.isna()]
    pomylky += [f'дата ухвалення {v!r} ({r})' for v, r in zip(bad.adjudication_date.head(5), bad.get('doc_id', bad.cause_num).head(5))]
    if z_kind:
        bad = df[~df.kind.isin(KINDS_VIDOMI)]
        pomylky += [f'вид ухвали {v!r} — невідомий' for v in bad.kind.head(5)]
    if pomylky:
        sys.exit(f'{imia}: {path} не відповідає схемі ({len(pomylky)}+): ' + '; '.join(pomylky))
    return df


def zapysaty_tablytsiu(df, path):
    """TSV через тимчасовий файл; ім'я .pkl / .pickle замінюється на .tsv (1.4.0)."""
    if path.lower().endswith(('.pkl', '.pickle')):
        path = os.path.splitext(path)[0] + '.tsv'
        print(f'Таблицю записано як TSV: {path} (з 1.4.0 pickle не пишеться)')
    tmp = f'{path}.{os.getpid()}.tmp'
    df.to_csv(tmp, sep='\t', index=False)
    os.replace(tmp, path)
    return path


def run_uhv(argv):
    tsv, d, out = argv[0:3]
    df = chytaty_tablytsiu(tsv, ('doc_id', 'cause_num', 'adjudication_date', 'judgment_form'), 'uhv', z_doc_id=True)
    kinds, snips = [], []
    for _, r in df.iterrows():
        p = os.path.join(d, r.doc_id + '.txt')
        if r.judgment_form == 'Рішення':
            k = 'DECISION'; sn = ''
            if os.path.exists(p):
                sn = resol(clean(open(p, encoding='utf-8', errors='ignore').read()))[:300]
        elif not os.path.exists(p):
            k = 'NOTEXT'; sn = ''
        else:
            ct = clean(open(p, encoding='utf-8', errors='ignore').read())
            if len(ct) < 300:
                k = 'NOTEXT'; sn = ''
            else:
                rr = resol(ct); k = kind(rr); sn = rr[:300]
        kinds.append(k); snips.append(sn)
    df['kind'] = kinds; df['res'] = snips
    zapysaty_tablytsiu(df, out)
    print(df.kind.value_counts())


APOS = str.maketrans({'’': "'", 'ʼ': "'", '`': "'", '‘': "'"})


def kliuch_suddi(s):
    """«Вовк С. В.», «Вовк Сергій Володимирович», «С.В. Вовк» → ('вовк', 'св'): прізвище й ініціали для порівняння."""
    toks = [t for t in re.split(r'[\s.,]+', (s or '').lower().translate(APOS)) if t]
    slova = [t for t in toks if len(t) > 1]
    if not slova:
        return ('', '')
    if len(toks) > 1 and len(toks[0]) == 1:          # «С.В. Вовк»
        return (slova[-1], ''.join(t[0] for t in toks if t != slova[-1]))
    return (slova[0], ''.join(t[0] for t in toks[1:]))


def toi_samyi_suddia(a, b):
    """Той самий суддя: однакове прізвище, ініціали не суперечать (порожні — не суперечать)."""
    (pa, ia), (pb, ib) = kliuch_suddi(a), kliuch_suddi(b)
    return bool(pa) and pa == pb and (ia.startswith(ib) or ib.startswith(ia))


def kliuch_spravy(s):                # 1.3.0 (аудит № 10): ключ версії 2 — kliuch_spravy.py (тире нормалізуються)
    return ks.kliuch(s)


def chytaty_protokoly(path):
    """TSV protokoly_poshuk.py → {ключ справи: [(дата, суддя-доповідач, вид протоколу)]}."""
    if not path:
        return None
    pr = pd.read_csv(path, sep='\t', dtype=str).fillna('')
    for c in ('case_number', 'reporting_judge', 'date_any'):
        if c not in pr.columns:
            sys.exit(f'У {path} немає колонки {c} (потрібен результат protokoly_poshuk.py --out).')
    out = {}
    for _, r in pr.iterrows():
        d = pd.to_datetime(r.date_any[:10], errors='coerce')
        if pd.notna(d):
            out.setdefault(kliuch_spravy(r.case_number), []).append((d, r.reporting_judge, r.get('protocol_type', '')))
    return out


def run_cases(argv):
    FINAL = {'DECISION', 'CLOSE', 'LEAVE', 'TRANSFER', 'REFUSE_OPEN', 'RETURN'}
    START = {'OPEN', 'ACCEPT'}
    POSTK = {'POST', 'ENFORCE', 'APPEAL', 'NOTEXT'}
    argv = list(argv)
    prot_path = None
    if '--protokoly' in argv:
        i = argv.index('--protokoly')
        if i + 1 >= len(argv):
            sys.exit('--protokoly потребує шляху до TSV протоколів')
        prot_path = argv[i + 1]
        del argv[i:i + 2]
    END = pd.Timestamp(argv[4]) if len(argv) > 4 else pd.Timestamp.today().normalize()
    print('Стан на', END.date(), '(документи й протоколи після цієї дати не враховано)')

    k = chytaty_tablytsiu(argv[0], ('doc_id', 'cause_num', 'adjudication_date', 'kind', 'judgment_form'), 'cases (види ухвал)',
                          z_doc_id=True, z_kind=True)
    allc = chytaty_tablytsiu(argv[1], ('judge', 'cause_num', 'adjudication_date'), 'cases (документи суду)')
    judge = argv[2]
    if 'category_name' not in k.columns:
        k['category_name'] = None
    prot = chytaty_protokoly(prot_path)
    k['d'] = pd.to_datetime(k.adjudication_date)
    k = k[k.d <= END]
    allc = allc.copy()
    allc['d'] = pd.to_datetime(allc.adjudication_date, errors='coerce')
    # 1.2.0 (аудит № 1): документи інших суддів — лише до END включно; той самий суддя в іншому записі ПІБ — не інший
    inshi = ~allc.judge.fillna('').map(lambda v: toi_samyi_suddia(v, judge))
    oth = allc[inshi & (allc.d <= END) & allc.cause_num.isin(k.cause_num.unique())]
    othlast = oth.groupby('cause_num').d.max()
    rows = []
    for c, g in k.sort_values(['d', 'doc_id']).groupby('cause_num'):
        st = g[g.kind.isin(START)]
        start = st.d.min() if len(st) else pd.NaT
        fin = g[g.kind.isin(FINAL)]
        last_fin = fin.d.max() if len(fin) else pd.NaT
        # активні дії після останнього підсумкового акта
        if pd.notna(last_fin):
            after = g[(g.d > last_fin) & ~g.kind.isin(POSTK | FINAL)]
            finished = len(after) == 0
        else:
            finished = False
        first_fin = fin.d.min() if len(fin) else pd.NaT
        lastdoc = g.d.max()
        lastact = lastdoc
        ol = othlast.get(c, pd.NaT)
        inshyi_akt = ol if (not finished) and pd.notna(ol) and ol > lastdoc else pd.NaT
        # передачу підтверджує лише протокол: після останнього документа судді, не пізніше END, доповідач — інший
        pidtv = None
        if prot is not None and not finished:
            kand = [p for p in prot.get(kliuch_spravy(c), []) if lastdoc < p[0] <= END and p[1]
                    and not toi_samyi_suddia(p[1], judge)]
            if kand:
                pidtv = min(kand)
        left = pidtv is not None
        if finished:
            stan, pidstava = 'завершена', f'підсумковий акт {last_fin.date()}'
        elif left:
            stan = 'передана'
            pidstava = f'протокол {pidtv[0].date()} ({pidtv[2] or "розподіл"}; доповідач {pidtv[1]})'
        elif pd.notna(inshyi_akt):
            stan = 'не встановлено'
            pidstava = (f'пізніший акт іншого судді {inshyi_akt.date()}; передачу не підтверджено протоколом'
                        + ('' if prot is not None else ' (протоколи не задано: --protokoly)'))
        elif pd.notna(start):
            stan, pidstava = 'незавершена', f'відкрито {start.date()}, підсумкового акта до {END.date()} немає'
        else:
            stan, pidstava = 'без відкриття', 'ухвали про відкриття чи прийняття у вибірці немає'
        ds = g.d.sort_values().drop_duplicates()
        gaps = ds.diff().dt.days
        maxgap = gaps.max() if len(ds) > 1 else 0
        rows.append(dict(case=c, start=start, first_doc=g.d.min(), first_fin=first_fin, last_fin=last_fin,
                         finished=finished, left=left, inshyi_akt=inshyi_akt, stan=stan, pidstava=pidstava,
                         zriz=END, lastdoc=lastdoc, lastact=lastact, ndocs=len(g),
                         nuhv=(g.judgment_form == 'Ухвала').sum(), nrish=(g.kind == 'DECISION').sum(),
                         kinds=' '.join(g.kind), cat=g.category_name.dropna().iloc[0] if g.category_name.notna().any() else '',
                         maxgap=maxgap, has_start=pd.notna(start)))
    cs = pd.DataFrame(rows)
    cs['pending'] = cs.has_start & ~cs.finished & ~cs.left & cs.inshyi_akt.isna()
    cs['idle'] = (END - cs.lastact).dt.days
    cs['age'] = (END - cs.start).dt.days
    cs['dur'] = (cs.last_fin - cs.start).dt.days
    zapysaty_tablytsiu(cs, argv[3])
    nevst = int((cs.stan == 'не встановлено').sum())
    print('справ', len(cs), 'з відкриттям', cs.has_start.sum(), 'завершено', cs.finished.sum(),
          'передано іншим (за протоколом)', cs.left.sum(), 'незавершено', cs.pending.sum(), 'стан не встановлено', nevst)
    if nevst:
        print(f'УВАГА: у {nevst} справах є пізніший (до {END.date()}) акт іншого судді без протоколу передачі — стан не '
              'встановлено; для висновку перевірити протоколи розподілу (protokoly_poshuk.py --case …, далі --protokoly), '
              'провадження, роль судді й інстанцію.')


if __name__ == '__main__':
    {'uhv': run_uhv, 'cases': run_cases}[sys.argv[1]](sys.argv[2:])
