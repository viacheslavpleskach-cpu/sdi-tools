import pandas as pd, re
from openpyxl import load_workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter
d = pd.read_pickle('extract.pkl')
stab, strk, oper, reg = d['stab'], d['strk'], d['oper'], d['reg']
m_ = oper['показник'].str.extract(r'^(.*?)\s*\|\s*(\d+(?:\.0)?)$')
oper['rowno'] = m_[1].fillna('').str.replace('.0', '', regex=False)
oper['показник'] = m_[0].fillna(oper['показник'])
strk['rowno'] = strk['rowno'].astype(str).replace('nan', '')
for _df in (strk, oper, reg):
    for _c in _df.select_dtypes(exclude='number').columns: _df[_c] = _df[_c].fillna('').astype(str)
Y = [str(y) for y in range(2020, 2026)]

# --- стабільність: суди + середні по регіону і Україні
c = stab[stab['рівень'] == 'суд'].copy()
agg = c.groupby(['рік', 'форма', 'вид_акта', 'регіон'])[['переглянуто', 'скасовано', 'змінено']].sum().reset_index()
agg['регіон_скасовано_%'] = (agg['скасовано'] / agg['переглянуто'] * 100).round(1)
ua = c.groupby(['рік', 'форма', 'вид_акта'])[['переглянуто', 'скасовано', 'змінено']].sum().reset_index()
ua['Україна_скасовано_%'] = (ua['скасовано'] / ua['переглянуто'] * 100).round(1)
c = c.merge(agg[['рік', 'форма', 'вид_акта', 'регіон', 'регіон_скасовано_%']], on=['рік', 'форма', 'вид_акта', 'регіон'], how='left')
c = c.merge(ua[['рік', 'форма', 'вид_акта', 'Україна_скасовано_%']], on=['рік', 'форма', 'вид_акта'], how='left')
c['ранг_у_регіоні'] = c.groupby(['рік', 'форма', 'вид_акта', 'регіон'])['частка_скасованих_%'].rank(ascending=False, method='min')
c['судів_у_регіоні'] = c.groupby(['рік', 'форма', 'вид_акта', 'регіон'])['суд'].transform('count')
cols = ['рік', 'юрисдикція', 'форма', 'вид_акта', 'регіон', 'суд', 'суд_ключ', 'переглянуто', 'без_змін', 'змінено', 'скасовано',
        'частка_скасованих_%', 'частка_скасованих_і_змінених_%', 'регіон_скасовано_%', 'Україна_скасовано_%', 'ранг_у_регіоні', 'судів_у_регіоні']
stab_out = c[cols].sort_values(['суд_ключ', 'юрисдикція', 'вид_акта', 'рік'])
stab_out.to_csv('out/Стабільність_рішень_суди_2020-2025.csv', index=False, encoding='utf-8-sig')

ua_tab = ua.pivot_table(index=['форма', 'вид_акта'], columns='рік', values='Україна_скасовано_%').reset_index()

# --- строки
sw = strk.pivot_table(index=['форма', 'розділ', 'rowno', 'категорія'], columns='рік', values='частка_%', aggfunc='first')
sn = strk.pivot_table(index=['форма', 'розділ', 'rowno', 'категорія'], columns='рік', values='з_порушенням_строків', aggfunc='first')
sw.columns = [f'{y}, %' for y in sw.columns]; sn.columns = [f'{y}, справ' for y in sn.columns]
strk_w = sw.join(sn).reset_index()
strk_w['_n'] = pd.to_numeric(strk_w['rowno'], errors='coerce'); strk_w = strk_w.sort_values(['форма', 'розділ', '_n']).drop(columns='_n').rename(columns={'rowno': '№ рядка'})
order = ['форма', 'розділ', '№ рядка', 'категорія'] + [f'{y}, %' for y in Y if f'{y}, %' in strk_w] + [f'{y}, справ' for y in Y if f'{y}, справ' in strk_w]
strk_w = strk_w[order]

# --- оперативність
oper = oper[~oper['графа'].str.contains('№', na=False) & (oper['графа'] != '')]
ow = oper.pivot_table(index=['вид_судів', 'форма', 'розділ', 'rowno', 'показник', 'графа'], columns='рік', values='значення', aggfunc='first').reset_index()
ow['_n'] = pd.to_numeric(ow['rowno'], errors='coerce'); ow = ow.sort_values(['форма', 'розділ', '_n']).drop(columns='_n').rename(columns={'rowno': '№ рядка'})

# --- регіони
rw = reg.pivot_table(index=['таблиця', 'показник', 'вид_судів', 'регіон'], columns='рік', values='значення', aggfunc='first').reset_index()
eff = rw['таблиця'].str.startswith('5')
for y in [c_ for c_ in rw.columns if re.match(r'20\d\d', str(c_))]:
    rw.loc[eff, y] = (rw.loc[eff, y] * 100).round(1)
rw['показник'] = rw['показник'].where(~eff, rw['показник'] + ' (розглянуто / надійшло, %)')

expl = pd.DataFrame({'Аркуш': ['Стабільність_суди', 'Строки_категорії', 'Оперативність', 'Регіони', 'Україна_скасовано'],
  'Зміст': ['Результати апеляційного перегляду рішень кожного місцевого суду (форми 2-ц, 2-а, 2-к, 2-п, 2-г — додатки «у розрізі місцевих судів»): переглянуто, без змін, змінено, скасовано; частка скасованих порівняно з регіоном і Україною; ранг суду в регіоні (1 — найбільша частка скасованих). 2020–2025.',
            'Частка справ, розглянутих із порушенням процесуальних строків, за категоріями справ (Україна загалом): 1-ц (позовне й окреме провадження), 1-а, 1-г, апеляційні 2-ц, 2-а, 2-г. 2020–2025.',
            'Форми за видом суду (1-мзс, 1-оас, 1-мгс, 2-азс, 2-аас, 2-агс): загальні показники, оперативність (не розглянуто понад 6 місяців / 1–2 роки / понад 2 роки), причини відкладення, заходи; Україна загалом. 2022–2025 (за 2020–2021 таких форм на сайті немає).',
            'Аналітичні таблиці ДСА в розрізі регіонів і видів судів: перебувало, надійшло, розглянуто, залишок, ефективність (розглянуто / надійшло). 2021–2025 (2021 — з порівняльних граф таблиць за 2022 рік).',
            'Середня по Україні частка скасованих рішень за видами актів і роками (сума по місцевих судах).'],
})
src = pd.DataFrame([(y, f'https://court.gov.ua/inshe/sudova_statystyka/{s}') for y, s in
    [('2025 звіти', 'zvit_dsau_2025'), ('2024 звіти', 'zvit_dsau_2024'), ('2023 звіти', 'zvit_dsau_2023'), ('2022 звіти', 'zvit_dsau_2022'), ('2021 звіти', 'zvitnist_21'), ('2020 звіти', 'rik_2020'),
     ('2025 аналітичні таблиці', 'analitychni_tablytsi_shchodo'), ('2024 аналітичні таблиці', 'analitychni_tablytsi_2024'), ('2023 аналітичні таблиці', 'AT_2023'), ('2022 аналітичні таблиці', 'AT_2022'), ('2021 аналітичні таблиці', 'analit_tabl_2021_4_2021'), ('2020 аналітичні таблиці', 'tabli_2020')]],
    columns=['Період', 'Сторінка ДСА'])
fn = 'out/Судова_статистика_ДСА_2020-2025.xlsx'
with pd.ExcelWriter(fn, engine='openpyxl') as w:
    expl.to_excel(w, 'Пояснення', index=False)
    stab_out.drop(columns='суд_ключ').to_excel(w, 'Стабільність_суди', index=False)
    ua_tab.to_excel(w, 'Україна_скасовано', index=False)
    strk_w.to_excel(w, 'Строки_категорії', index=False)
    ow.to_excel(w, 'Оперативність', index=False)
    rw.to_excel(w, 'Регіони', index=False)
    src.to_excel(w, 'Джерела', index=False)
wb = load_workbook(fn)
wb.properties.creator = "В'ячеслав Плескач"; wb.properties.title = 'Судова статистика ДСА 2020–2025 (вижимка)'
hdr = PatternFill('solid', fgColor='DDE5F0')
for ws in wb.worksheets:
    for cell in ws[1]: cell.font = Font(bold=True); cell.fill = hdr; cell.alignment = Alignment(wrap_text=True, vertical='top')
    ws.freeze_panes = 'A2'
    if ws.max_row > 1: ws.auto_filter.ref = ws.dimensions
    for i, col in enumerate(ws.iter_cols(min_row=1, max_row=min(ws.max_row, 300)), 1):
        L = max(len(str(c.value)) if c.value is not None else 0 for c in col)
        ws.column_dimensions[get_column_letter(i)].width = min(max(9, L * 0.9), 70)
ws = wb['Пояснення']; ws.column_dimensions['B'].width = 120
for r in ws.iter_rows(min_row=2):
    for c_ in r: c_.alignment = Alignment(wrap_text=True, vertical='top')
wb.save(fn)
pd.to_pickle(dict(ua_tab=ua_tab, strk_w=strk_w, ow=ow, rw=rw, stab_out=stab_out), 'wide.pkl')
print('ok', stab_out.shape, strk_w.shape, ow.shape, rw.shape)
print(ua_tab.to_string(index=False))
