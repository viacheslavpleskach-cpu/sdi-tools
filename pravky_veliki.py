# -*- coding: utf-8 -*-
"""Великий скан олівцевих правок (понад ~50 сторінок): паралельні агенти замість одного читання.
Автор: В'ячеслав Плескач. Версія 1.0 (16.12.2026). Доповнює pravky_tools.py (промт правок редактора, розд. 11.6).

Робоча тека — поточна (як для pravky_tools.py): orig.docx, scan.pdf; спершу `pravky_tools.py scan` і `index`.

  python3 -I pravky_veliki.py storinky          # друковані номери сторінок скану (OCR колонтитула) → storinky.tsv:
                                                #   пропуски й дублі сторінок, орієнтовний перший абзац кожної сторінки
  python3 -I pravky_veliki.py podil N           # N діапазонів сторінок → теки a1…aN (посилання orig.docx, pg, half),
                                                #   BRIEF.md із шаблону, zavdannia.md — тексти завдань для агентів
  python3 -I pravky_veliki.py zvesty [post.py]  # a*/edits.py → final/edits.py (HOOK усіх агентів ланцюжком; дублікати,
                                                #   перетини, абзаци на стиках); post.py: post(E, GEN, COM) і HOOK(t)
  python3 -I pravky_veliki.py styk aX aY …      # спільна перевірочна збірка кількох агентів (теки styk/)

Далі — звичайний `pravky_tools.py all` у теці final/ (orig.docx туди кладе zvesty).
Друкований номер ≠ номер сторінки скану: у скані бувають пропуски й дублі — `storinky` показує їх до роботи агентів.
Абзаци сторінок, яких немає в скані, не правлять (промт, розд. 2.3) — вони перелічуються в загальному коментарі.
"""
import glob, importlib.util, json, os, pprint, re, shutil, subprocess, sys

TUT = os.path.dirname(os.path.abspath(__file__))
SHABLON = os.path.join(TUT, 'pravky_brief_shablon.md')
PRAVKY = os.path.join(TUT, 'pravky_tools.py')


def _pages():
    fs = sorted(glob.glob('pg/p-*.png'), key=lambda f: int(re.search(r'-(\d+)\.png$', f).group(1)))
    if not fs: sys.exit('немає pg/ — спершу pravky_tools.py scan')
    return fs


def _ocr_num(f):
    from PIL import Image
    im = Image.open(f).convert('L'); W, H = im.size
    for x0, x1, y0, y1 in ((0.4, 0.6, 0, 0.07), (0.35, 0.65, 0, 0.12), (0.4, 0.6, 0.93, 1.0)):   # угорі; нижче; унизу
        im.crop((int(W * x0), int(H * y0), int(W * x1), int(H * y1))).save('/tmp/_kolontytul.png')
        t = subprocess.run(['tesseract', '/tmp/_kolontytul.png', '-', '--psm', '6', '-c', 'tessedit_char_whitelist=0123456789'],
                           capture_output=True, text=True).stdout.split()
        nums = [int(x) for x in t if x.isdigit() and 0 < int(x) < 2000]
        if nums: return nums[0]
    return None


def _uzghodyty(nums):
    """Номер приймається, якщо він більший за попередній прийнятий не більш як на 20 і менший за наступний розпізнаний;
    решта — None. Пропуски між прийнятими заповнюються лише тоді, коли проміжок номерів = проміжку сторінок скану."""
    ok = [None] * len(nums)
    for i, v in enumerate(nums):
        if v is None: continue
        prev = next(((j, ok[j]) for j in range(i - 1, -1, -1) if ok[j]), None)
        nxt = next((nums[j] for j in range(i + 1, min(i + 4, len(nums))) if nums[j]), None)
        if prev and not (prev[1] < v <= prev[1] + 20): continue
        if nxt and v >= nxt and not prev: continue
        ok[i] = v
    for i in range(len(ok)):
        if ok[i] is None:
            p = next(((j, ok[j]) for j in range(i - 1, -1, -1) if ok[j]), None)
            n = next(((j, ok[j]) for j in range(i + 1, len(ok)) if ok[j]), None)
            if p and n and n[1] - p[1] == n[0] - p[0]: ok[i] = p[1] + (i - p[0])
            elif p and not n: ok[i] = None
    return ok


def _render_first():
    """Перший абзац кожної сторінки DOCX у рендері LibreOffice (орієнтир; верстка Word може зсуватися на 1–3 с.)."""
    os.makedirs('render', exist_ok=True)
    if not os.path.exists('render/orig.pdf'):
        subprocess.run(['soffice', '--headless', '--convert-to', 'pdf', '--outdir', 'render', 'orig.docx'], capture_output=True, timeout=600)
    n = int(re.search(r'Pages:\s+(\d+)', subprocess.run(['pdfinfo', 'render/orig.pdf'], capture_output=True, text=True).stdout).group(1))
    pages = [re.sub(r'\s+', '', subprocess.run(['pdftotext', '-f', str(p), '-l', str(p), 'render/orig.pdf', '-'],
                                                capture_output=True, text=True).stdout) for p in range(1, n + 1)]
    paras = []
    for line in open('paras.txt', encoding='utf-8'):
        m = re.match(r'\[(\d+)\] ?(.*)', line.rstrip('\n'))
        paras.append(re.sub(r'\s+', '', m.group(2).replace('{', '').replace('}', '')) if m else '')
    cur, first = 0, {}
    for i, t in enumerate(paras):
        if len(t) < 25: continue
        for p in range(cur, min(cur + 4, n)):
            if t[:25] in pages[p]:
                cur = p; first.setdefault(p + 1, i); break
    return first, len(paras)


def cmd_storinky():
    if not os.path.exists('paras.txt'): sys.exit('немає paras.txt — спершу pravky_tools.py index')
    fs = _pages()
    nums = [_ocr_num(f) for f in fs]
    fixed = _uzghodyty(nums)
    first, npar = _render_first()
    keys = sorted(first)
    def para_for(pn):
        if pn is None or not keys: return ''
        k = max([x for x in keys if x <= pn] or [keys[0]])
        return first[k]
    with open('storinky.tsv', 'w', encoding='utf-8') as out:
        out.write('скан\tдрук_OCR\tдрук\tорієнтовний_абзац\n')
        for i, (a, b) in enumerate(zip(nums, fixed), 1):
            out.write(f'{i}\t{a if a else ""}\t{b if b else ""}\t{para_for(b)}\n')
    known = [b for b in fixed if b]
    dubli = sorted({x for x in known if known.count(x) > 1})
    propusky = [x for x in range(min(known), max(known) + 1) if x not in known] if known else []
    print(f'сторінок скану: {len(fs)}; друковані {min(known) if known else "?"}–{max(known) if known else "?"}; '
          f'сторінок DOCX у рендері: {max(keys) if keys else "?"}; абзаців: {npar}')
    print('сторінки скану без надійного номера (перегляньте очима):', [i + 1 for i, v in enumerate(fixed) if v is None] or 'немає')
    print('дублі друкованих сторінок:', dubli or 'немає')
    print('пропущені друковані сторінки:', _ranges(propusky) or 'немає')
    print('→ storinky.tsv (перевірте сумнівні номери очима: колонтитул може бути в іншому місці)')


def _ranges(xs):
    out, xs = [], sorted(xs)
    for x in xs:
        if out and x == out[-1][1] + 1: out[-1][1] = x
        else: out.append([x, x])
    return ', '.join(f'{a}' if a == b else f'{a}–{b}' for a, b in out)


def _read_storinky():
    rows = []
    if os.path.exists('storinky.tsv'):
        for line in open('storinky.tsv', encoding='utf-8').read().splitlines()[1:]:
            c = line.split('\t'); rows.append((int(c[0]), c[2], c[3]))
    return rows


def cmd_podil(n):
    n = int(n); fs = _pages(); total = len(fs); rows = {r[0]: r for r in _read_storinky()}
    if not os.path.exists(SHABLON): sys.exit(f'немає шаблону {SHABLON}')
    tut = os.getcwd()
    open('BRIEF.md', 'w', encoding='utf-8').write(open(SHABLON, encoding='utf-8').read().replace('{ТЕКА}', tut).replace('{SDI}', TUT))
    z = ['# Завдання для агентів (скопіювати в Agent, subagent_type general-purpose, run_in_background)\n']
    size = -(-total // n)
    for k in range(n):
        a, b = k * size + 1, min(total, (k + 1) * size)
        if a > b: break
        d = f'a{k + 1}'; os.makedirs(d, exist_ok=True)
        for src, dst in (('../orig.docx', 'orig.docx'), ('../pg', 'pg'), ('../half', 'half')):
            p = os.path.join(d, dst)
            if not os.path.lexists(p): os.symlink(src, p)
        dr = f'{rows[a][1]}–{rows[b][1]}' if a in rows and b in rows else '?'
        pa = f'~{rows[a][2]}–~{rows[b + 1][2] if b + 1 in rows else "кінець"}' if a in rows else '?'
        z.append(f'\n## Агент {k + 1}\nТи — агент №{k + 1}. Спершу прочитай {tut}/BRIEF.md і виконай його повністю. Відповідай українською.\n'
                 f'Твій діапазон: сторінки скану {a}–{b} (друковані {dr}). Тека: {tut}/{d}/. Орієнтовно абзаци {pa} у {tut}/paras.txt '
                 f'(точні межі визнач за текстом).\n')
    open('zavdannia.md', 'w', encoding='utf-8').write(''.join(z))
    print(f'теки a1…a{min(n, -(-total // size))}, BRIEF.md (заповніть розділ «Загальні примітки редактора» і шляхи), zavdannia.md')


def _load(path, name):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


def _merge(dirs, out_dir, post=None):
    E, GEN, NEST, ELL, NB, COM, hooks, owners = [], [], [], [], [], [], [], {}
    for d in dirs:
        p = os.path.join(d, 'edits.py')
        if not os.path.exists(p): print('НЕМАЄ', p); continue
        m = _load(p, 'e_' + os.path.basename(d))
        print(f'{d}: RANGE {getattr(m, "RANGE", None)} E {len(getattr(m, "E", []))} GENERIC {len(getattr(m, "GENERIC", []))} '
              f'NBSP {len(getattr(m, "NBSP", []))} COMMENTS {len(getattr(m, "COMMENTS", []))}' + (' HOOK' if hasattr(m, 'HOOK') else ''))
        for x in getattr(m, 'E', []):
            E.append(tuple(x)); owners.setdefault(x[0], set()).add(d)
        GEN += [(list(g[0]),) + tuple(g[1:]) for g in getattr(m, 'GENERIC', [])]
        NEST += list(getattr(m, 'NESTED', [])); ELL += list(getattr(m, 'ELLIPSIS', []))
        NB += list(getattr(m, 'NBSP', [])); COM += list(getattr(m, 'COMMENTS', []))
        if hasattr(m, 'HOOK'): hooks.append(os.path.abspath(p))
    seen, E2 = set(), []
    for x in E:
        if (x[0], x[1], x[2]) in seen: continue
        seen.add((x[0], x[1], x[2])); E2.append(x)
    by = {}
    for x in E2: by.setdefault(x[0], []).append(x)
    for pi, xs in sorted(by.items()):
        for i in range(len(xs)):
            for j in range(i + 1, len(xs)):
                if xs[i][1] in xs[j][1] or xs[j][1] in xs[i][1]: print('ПЕРЕТИН', pi, repr(xs[i][1]), '|', repr(xs[j][1]))
    styky = sorted(pi for pi, o in owners.items() if len(o) > 1)
    print('абзаци, які правили кілька агентів (перевірити review):', styky or 'немає')
    post_code = ''
    if post:
        pm = _load(post, 'post_');
        if hasattr(pm, 'post'): E2, GEN, COM = pm.post(E2, GEN, COM)
        if hasattr(pm, 'HOOK'): hooks.append(os.path.abspath(post))
    os.makedirs(out_dir, exist_ok=True)
    if not os.path.lexists(os.path.join(out_dir, 'orig.docx')):
        os.symlink(os.path.abspath('orig.docx'), os.path.join(out_dir, 'orig.docx'))
    npar = sum(1 for _ in open('paras.txt', encoding='utf-8')) if os.path.exists('paras.txt') else 100000
    with open(os.path.join(out_dir, 'edits.py'), 'w', encoding='utf-8') as f:
        f.write(f'# зведено pravky_veliki.py з: {", ".join(dirs)}\nRANGE = (0, {npar - 1})\n')
        f.write('import importlib.util as _iu\n_HOOKS = []\n')
        f.write(f'for _p in {hooks!r}:\n    _s = _iu.spec_from_file_location("h" + str(len(_HOOKS)), _p); _m = _iu.module_from_spec(_s); '
                '_s.loader.exec_module(_m); _HOOKS.append(_m.HOOK)\n')
        f.write('def HOOK(t):\n    for _h in _HOOKS: _h(t)\n')
        for name, val in (('E', E2), ('GENERIC', GEN), ('NESTED', sorted(set(NEST))), ('ELLIPSIS', sorted(set(ELL))), ('NBSP', NB), ('COMMENTS', COM)):
            f.write(f'{name} = ' + pprint.pformat(val, width=200) + '\n')
    print(f'→ {out_dir}/edits.py: E {len(E2)}, GENERIC {len(GEN)}, NBSP {len(NB)}, COMMENTS {len(COM)}, HOOK {len(hooks)}')


def cmd_zvesty(post=None):
    dirs = sorted((d for d in glob.glob('a*') if re.fullmatch(r'a\d+', d) and os.path.isdir(d)), key=lambda d: int(d[1:]))
    _merge(dirs, 'final', post)
    print('далі: cd final && python3 -I', PRAVKY, 'all "<назва> (перевірено Claude).docx"')


def cmd_styk(*dirs):
    _merge(list(dirs), 'styk')
    os.chdir('styk'); sys.exit(subprocess.run(['python3', '-I', PRAVKY, 'build']).returncode)


if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit(__doc__)
    c, args = sys.argv[1], sys.argv[2:]
    {'storinky': cmd_storinky, 'podil': cmd_podil, 'zvesty': cmd_zvesty, 'styk': cmd_styk}[c](*args)
