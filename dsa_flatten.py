"""Flatten DSA statistical workbooks to a long CSV: year,form,sheet,row,label,col,header,value"""
import sys, os, re, csv, glob
import xlrd, openpyxl

def load(path):
    """yield (sheetname, grid) with merged cells filled"""
    if path.lower().endswith('.xlsx'):
        wb = openpyxl.load_workbook(path, data_only=True)
        for ws in wb.worksheets:
            if ws.sheet_state != 'visible': continue
            R, C = ws.max_row, ws.max_column
            if R > 3000 or C > 200: R, C = min(R, 3000), min(C, 200)
            g = [[ws.cell(r+1, c+1).value for c in range(C)] for r in range(R)]
            for mr in ws.merged_cells.ranges:
                v = g[mr.min_row-1][mr.min_col-1] if mr.min_row-1 < R and mr.min_col-1 < C else None
                for r in range(mr.min_row-1, min(mr.max_row, R)):
                    for c in range(mr.min_col-1, min(mr.max_col, C)):
                        g[r][c] = v
            yield ws.title, g
    else:
        wb = xlrd.open_workbook(path, formatting_info=True)
        for sh in wb.sheets():
            if sh.visibility != 0: continue
            g = [[sh.cell_value(r, c) for c in range(sh.ncols)] for r in range(sh.nrows)]
            for (r0, r1, c0, c1) in sh.merged_cells:
                v = g[r0][c0]
                for r in range(r0, r1):
                    for c in range(c0, c1): g[r][c] = v
            yield sh.name, g

def s(v):
    if v is None: return ''
    if isinstance(v, float) and v.is_integer(): v = int(v)
    return re.sub(r'\s+', ' ', str(v)).strip()

def num_row(g):
    """index of the numbering row: contains 'А' and 'Б' (or A/B) in first cells and digits after"""
    for i, row in enumerate(g[:40]):
        cells = [s(x) for x in row]
        if any(c in ('А', 'A') for c in cells[:4]) and any(c in ('Б', 'B', 'В') for c in cells[:5]):
            return i
    return None

def hdr_row(g):
    """fallback: header row containing '№ рядка' / '№ з/п'; returns (row, col)"""
    for i, row in enumerate(g[:15]):
        for c, x in enumerate(row[:6]):
            if re.match(r'^№\s*(рядка|з/п|з\\п)', s(x)): return i, c
    return None

def main(root, out):
    w = csv.writer(open(out, 'w', newline='', encoding='utf-8'))
    w.writerow(['year', 'form', 'file', 'sheet', 'row', 'rowno', 'label', 'col', 'colno', 'header', 'value'])
    stats = []
    for path in sorted(glob.glob(os.path.join(root, '*', '*.xls*'))):
        year = os.path.basename(os.path.dirname(path))
        fn = os.path.basename(path)
        form = formcode(fn)
        n = 0
        try:
            for sname, g in load(path):
                nr = num_row(g)
                fake = False
                if nr is None:
                    h = hdr_row(g)
                    if not h: continue
                    hr, hc = h
                    # synthesize numbering row right at header row: label cols = 0..hc
                    nrow = ['А'] * hc + ['Б'] + [str(k) for k in range(1, max(len(r) for r in g) - hc)]
                    g = g[:hr + 1] + [nrow] + g[hr + 1:]
                    nr = hr + 1; fake = True
                hdr_top = max(0, nr - 8)
                ncol = max(len(r) for r in g)
                headers = []
                for c in range(ncol):
                    parts = []
                    for r in range(hdr_top, nr):
                        v = s(g[r][c]) if c < len(g[r]) else ''
                        if v and (not parts or parts[-1] != v) and not re.match(r'^(Таблиця|Розділ)\b', v): parts.append(v)
                    headers.append(' / '.join(parts))
                nums = [s(x) for x in g[nr]] + [''] * ncol
                # label columns: those whose numbering cell is А/Б/В
                lab_cols = [c for c in range(ncol) if nums[c] in ('А', 'Б', 'В', 'A', 'B')]
                for r in range(nr + 1, len(g)):
                    row = g[r] + [None] * (ncol - len(g[r]))
                    labs = []
                    for c in lab_cols:
                        v = s(row[c])
                        if v and v not in labs: labs.append(v)
                    if not labs: continue
                    rowno = labs[0] if re.match(r'^\d+(\.0)?$', labs[0]) else ''
                    label = ' | '.join(l for l in labs if l != rowno)
                    for c in range(ncol):
                        if c in lab_cols: continue
                        v = row[c]
                        if isinstance(v, (int, float)) and not isinstance(v, bool):
                            w.writerow([year, form, fn, sname, r + 1, rowno, label, c + 1, nums[c], headers[c], v]); n += 1
        except Exception as e:
            print('ERR', path, e)
        stats.append((year, fn, form, n))
    for st in stats: print(*st, sep='\t')

FORMS = [('мгс','1-мгс'),('mgs','1-мгс'),('мзс','1-мзс'),('mzs','1-мзс'),('оас','1-оас'),('oas','1-оас'),
         ('аас','2-аас'),('aas','2-аас'),('агс','2-агс'),('ags','2-агс'),('азс','2-азс'),('azs','2-азс'),('azc','2-азс')]
def formcode(fn):
    f = fn.lower()
    if f.startswith('at') or f.startswith('ат') or 'tabl' in f or 'analytics' in f: return 'АТ'
    for k, v in FORMS:
        if k in f: return v
    m = re.match(r'^(\d+)\s*[-_ ]?\s*([a-zа-яєі]{1,2})?', f)
    lat = {'a':'а','c':'ц','ts':'ц','ц':'ц','g':'г','г':'г','k':'к','к':'к','p':'п','п':'п','lt':'ЛТ','лт':'ЛТ','а':'а'}
    if f.startswith('6-7-8'): return '6-7-8'
    d, l = m.group(1), (m.group(2) or '')
    return d + ('-' + lat.get(l, l) if l else '')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
