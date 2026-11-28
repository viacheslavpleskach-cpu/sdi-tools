import pandas as pd, re, sys
df = pd.read_pickle('out_long.pkl')
df['header'] = df['header'].fillna('')
df['label'] = df['label'].fillna('')
yrs = [str(y) for y in range(2020, 2026)]
diag = []

# ---------- 1. Стабільність рішень по судах (додатки апеляційних форм) ----------
STAB = {  # form -> list of (sheet regex, вид акта)
 '2-ц': [(r'^Додаток 1', 'рішення'), (r'^Додаток 2', 'ухвали')],
 '2-а': [(r'^додаток 1', 'рішення'), (r'^додаток 2', 'ухвали')],
 '2-г': [(r'^Розділ 3$', 'рішення')],
 '2-к': [(r'^Додаток 1 до розділу 2', 'вироки'), (r'^Додаток до розділу 3', 'ухвали (суд. провадження)'), (r'^Додаток до розділу 4', 'ухвали слідчих суддів')],
 '2-п': [(r'одаток', 'постанови')],
}
JUR = {'2-ц': 'цивільна', '2-а': 'адміністративна', '2-г': 'господарська', '2-к': 'кримінальна', '2-п': 'адмінправопорушення'}
def last(h): return h.split(' / ')[-1].lower()
def pick(cols, test):
    for c, h in cols:
        if test(h.lower(), last(h)): return c
    return None
REG = re.compile(r'(область|Автономна Республіка Крим|^м\. ?Київ$|^місто Київ$|^м\. ?Севастополь$|^місто Севастополь$)', re.I)
def norm(x):
    x = x.lower().replace('’', "'").replace('`', "'")
    x = re.sub(r'\bміста\b', 'м.', x); x = re.sub(r'м\.\s*', 'м. ', x)
    x = re.sub(r'\bсуд\b', '', x); return re.sub(r'\s+', ' ', x).strip()
rows = []
for form, specs in STAB.items():
    for y in yrs:
        x = df[(df.form == form) & (df.year == y)]
        for rx, vyd in specs:
            sheets = [s for s in x.sheet.unique() if re.search(rx, s.strip(), re.I)]
            for sh in sheets[:1]:
                z = x[x.sheet == sh]
                cols = z.drop_duplicates('colno').sort_values('col')[['colno', 'header']].values.tolist()
                c_tot = pick(cols, lambda h, l: ('переглянут' in h or 'розглянутих апеляційних проваджень' in h) and 'з них' not in l and 'in absentia' not in h)
                c_bz = pick(cols, lambda h, l: 'без змін' in h)
                c_zm = pick(cols, lambda h, l: 'змінен' in h and 'у тому числі' not in h and 'із гр' not in h)
                c_sk = pick(cols, lambda h, l: 'скасован' in h and ('усього' in l or l.startswith('кількість скасован') or l.startswith('ухвалу суду скасовано')))
                diag.append((form, y, sh, vyd, c_tot, c_bz, c_zm, c_sk))
                if not (c_tot and c_sk): continue
                p = z[z.colno.isin([c_tot, c_bz, c_zm, c_sk])].pivot_table(index=['row', 'label'], columns='colno', values='value', aggfunc='first').reset_index()
                region = ''
                for _, r in p.sort_values('row').iterrows():
                    lab = re.sub(r'\s+', ' ', r['label'].strip())
                    if form == '2-г' and lab.startswith('ГС '): lab = 'Господарський суд ' + lab[3:]
                    low = lab.lower()
                    if low.startswith('усього по регіону'): lvl = 'регіон (усього)'; region = ''
                    elif re.match(r'^у\s*с\s*ь\s*о\s*г\s*о$|^усього, у тому числі$|^усього \(', low): lvl = 'Україна'
                    elif form == '2-г' and 'апеляційний' in low: lvl = 'апеляційний округ'; region = lab
                    elif REG.search(lab) and not re.search(r'суд|районн|міськ|окружн', low): lvl = 'регіон'; region = lab
                    else: lvl = 'суд'
                    rows.append(dict(рік=y, юрисдикція=JUR[form], форма=form, вид_акта=vyd,
                        суд=lab, суд_ключ=norm(lab) if lvl == 'суд' else '', регіон=region if lvl != 'Україна' else '', рівень=lvl,
                        переглянуто=r.get(c_tot), без_змін=r.get(c_bz) if c_bz else None,
                        змінено=r.get(c_zm) if c_zm else None, скасовано=r.get(c_sk)))
stab = pd.DataFrame(rows)
def gen2nom(x):
    m = re.search(r"(\w+(?:ської|цької|зької)) області|Автономної Республіки Крим|(?:міста|м\.)\s*(Києва|Севастополя)", x)
    if not m: return None
    g = m.group(0)
    if 'Крим' in g: return 'Автономна Республіка Крим'
    if 'Києва' in g: return 'м. Київ'
    if 'Севастопол' in g: return 'м. Севастополь'
    return re.sub(r'ської$', 'ська', re.sub(r'цької$', 'цька', re.sub(r'зької$', 'зька', m.group(1)))) + ' область'
out = []
for _, grp in stab.groupby(['форма', 'рік', 'вид_акта'], sort=False):
    grp = grp.copy(); blk = (grp['рівень'] == 'регіон (усього)').cumsum().shift(fill_value=0)
    grp['_b'] = blk.values
    for b, bg in grp.groupby('_b'):
        if (bg['регіон'] == '').all() or bg['регіон'].isna().all():
            cand = bg.loc[bg['рівень'] == 'суд', 'суд'].map(gen2nom).dropna()
            if len(cand): grp.loc[bg.index[bg['рівень'] != 'Україна'], 'регіон'] = cand.mode().iloc[0]
    out.append(grp.drop(columns='_b'))
stab = pd.concat(out)
for c in ['переглянуто', 'без_змін', 'змінено', 'скасовано']: stab[c] = pd.to_numeric(stab[c], errors='coerce')
stab['частка_скасованих_%'] = (stab['скасовано'] / stab['переглянуто'] * 100).round(1)
stab['частка_скасованих_і_змінених_%'] = ((stab['скасовано'] + stab['змінено'].fillna(0)) / stab['переглянуто'] * 100).round(1)
stab = stab[stab['переглянуто'].notna()]

# ---------- 2. Строки за категоріями (форми першої та апеляційної інстанції) ----------
STR = {'1-ц': [r'^Розділ 2', r'^Розділ 3'], '1-а': [r'^розділ 1|^Розділ 1'], '1-г': [r'^Розділ 2'],
       '2-ц': [r'^Розділ 1'], '2-а': [r'^розділ 1'], '2-г': [r'^Розділ 1']}
srows = []
for form, sheets_rx in STR.items():
    for y in yrs:
        x = df[(df.form == form) & (df.year == y)]
        for rx in sheets_rx:
            for sh in [s for s in x.sheet.unique() if re.search(rx, s.strip(), re.I)][:1]:
                z = x[x.sheet == sh]
                cols = z.drop_duplicates('colno').sort_values('col')[['colno', 'header']].values.tolist()
                if form.startswith('2'):
                    c_tot = pick(cols, lambda h, l: 'закінчених апеляційних проваджень' in h and ('усього' in l or l.endswith('од')))
                    c_v = pick(cols, lambda h, l: 'закінчених апеляційних проваджень' in h and 'порушен' in l)
                else:
                    c_tot = pick(cols, lambda h, l: ('розглянутих справ' in h or 'розглянуто справ' in h) and 'позовних заяв' not in h and ('усього' in l or 'розглянутих справ, од' in l) and 'у тому числі' not in l)
                    c_v = pick(cols, lambda h, l: ('порушен' in l and ('строк' in l or 'термін' in l)) and 'позовних заяв' not in h and 'розглянутих заяв' not in h)
                diag.append(('СТРОКИ', form, y, sh, c_tot, c_v))
                if not (c_tot and c_v): continue
                p = z[z.colno.isin([c_tot, c_v])].pivot_table(index=['row', 'rowno', 'label'], columns='colno', values='value', aggfunc='first').reset_index()
                for _, r in p.sort_values('row').iterrows():
                    srows.append(dict(рік=y, форма=form, розділ=sh.strip(), rowno=r['rowno'], категорія=r['label'],
                                      розглянуто=r.get(c_tot), з_порушенням_строків=r.get(c_v)))
strk = pd.DataFrame(srows)
strk = strk[pd.to_numeric(strk['розглянуто'], errors='coerce') > 0].copy()
strk['з_порушенням_строків'] = pd.to_numeric(strk['з_порушенням_строків'], errors='coerce').fillna(0)
strk['частка_%'] = (strk['з_порушенням_строків'] / strk['розглянуто'] * 100).round(2)

# ---------- 3. Оперативність (форми за видом суду, розділ 2) і загальні показники (розділ 1) ----------
OP = {'1-мзс': 'місцеві загальні', '1-оас': 'окружні адміністративні', '1-мгс': 'місцеві господарські',
      '2-азс': 'апеляційні загальні', '2-аас': 'апеляційні адміністративні', '2-агс': 'апеляційні господарські'}
orows = []
for form, vid in OP.items():
    x = df[(df.form == form)]
    for sh in x.sheet.unique():
        z = x[x.sheet == sh]
        for _, r in z.iterrows():
            orows.append(dict(рік=r.year, вид_судів=vid, форма=form, розділ=sh.strip(), rowno=r.rowno,
                              показник=r.label, графа=r.header, значення=r.value))
oper = pd.DataFrame(orows)

# ---------- 4. Регіони (аналітичні таблиці, лише поточний рік таблиці) ----------
at = df[(df.form == 'АТ') & df.sheet.str.match(r'^\d\.3')].copy()
at['year'] = at['year'].str.replace('AT', '')
def hyear(h):
    m = re.search(r'(20\d\d)(\.0)?$', h); return m.group(1) if m else None
at['рік_даних'] = at.header.map(hyear)
at['src_same'] = at['рік_даних'] == at['year']
at = at[at['рік_даних'].notna()]
# own-year data preferred; previous-year columns used only for years without own table
own = set(at.loc[at.src_same, 'year'])
at = at[at.src_same | ~at['рік_даних'].isin(own)]
at['year'] = at['рік_даних']
at['h2'] = at.header.str.replace(r'^.*?округів\)\*?\s*/\s*', '', regex=True)
at['показник'] = at.h2.map(lambda h: h.split(' / ')[0])
at['вид_судів'] = at.h2.map(lambda h: h.split(' / ')[1] if len(h.split(' / ')) > 2 else '')
at['label'] = at['label'].str.replace(r'\s*\|\s*\d+(\.0)?$', '', regex=True).str.replace(r'^\d+(\.0)?\s*\|\s*', '', regex=True).str.strip()
at = at[at['label'].str.match(r'(?i)^усього$') | at['label'].str.contains(REG)]
at = at.sort_values('row').drop_duplicates(['year', 'sheet', 'label', 'h2'], keep='first')
reg = at[['year', 'sheet', 'label', 'показник', 'вид_судів', 'value']].rename(columns={'year': 'рік', 'sheet': 'таблиця', 'label': 'регіон', 'value': 'значення'})
reg['регіон'] = reg['регіон'].replace({'Усього': 'Україна (усього)'})
with open('diag.txt', 'w') as f:
    for d in diag: print(*d, sep='\t', file=f)
pd.to_pickle(dict(stab=stab, strk=strk, oper=oper, reg=reg), 'extract.pkl')
print('stab', stab.shape, stab.groupby(['форма', 'рік']).size().unstack().to_string())
print('strk', strk.shape, strk.groupby(['форма', 'рік']).size().unstack().to_string())
print('oper', oper.shape, oper.groupby(['форма', 'рік']).size().unstack().to_string())
print('reg', reg.shape, reg.groupby(['таблиця', 'рік']).size().unstack().to_string())
