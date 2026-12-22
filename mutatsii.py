#!/usr/bin/env python3
"""Мутаційна перевірка тестів: чи помітять тести штучну ваду в скрипті.

Автор: В'ячеслав Плескач. Версія 1.0 (22.12.2026; «Можливості покращення» самоперевірки аудиту ЄДРСР, № 74–83).

У копію скрипта по одній вносяться вади: порівняння (< → <=, == → !=, in → not in), and/or, знятий not, умова завжди істинна чи хибна,
число + 1, підмінений рядок-ключ, одна вилучена альтернатива регулярного виразу, return None, break/continue → pass. Для кожної вади
запускаються тести, що виконують змінену функцію (для сталих модуля — функції, які ними користуються); якщо вони ваду пропустили, — усі
вказані тести. Вада, яку не помітив жоден тест, — «вижила»: або бракує тесту, або зміна нічого не змінює (межа 600 → 601 знак,
альтернатива, яку покриває інша). Репозиторій не змінюється: робота — в тимчасовій копії. Лише Linux чи macOS (fork), без мережі.

  python3 -I /home/claude/sdi-tools/mutatsii.py ukhvaly_stan_sprav.py --testy test_audyt_edrsr_raund13,test_audyt_edrsr_mutatsii \\
      --out mutatsii.tsv [--vykliuchyty main,vyvid] [--procesiv 2] [--povtor mutatsii.tsv] [--korin <репозиторій>] [--testy-teka tests]
  --vykliuchyty — функції, у які вад не вносити (друк, Excel, розбір параметрів); --povtor — лише вади, що вижили в попередньому
  прогоні (після додавання тестів; скрипт має бути незмінним — інакше відмова).
Результат: <out> (рядок, функція, вада, стан, текст рядка) і <out>.pidsumok.json; коди: 0 — перевірено, 2 — тести не проходять і без вад.
Коли запускати: перед передачею пакета аудитору — для скриптів, змінених після попередньої рецензії.
"""
import argparse, ast, collections, contextlib, csv, glob, hashlib, io, json, os, re, shutil, signal, sys, tempfile

VERSIIA = '1.0'
POROGOVI = {ast.Lt: '<=', ast.LtE: '<', ast.Gt: '>=', ast.GtE: '>', ast.Eq: '!=', ast.NotEq: '==', ast.In: 'not in', ast.NotIn: 'in',
            ast.Is: 'is not', ast.IsNot: 'is'}
FUNKTSII = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def alternatyvy(t):
    """Альтернативи регулярного виразу → [(початок, кінець)] разом з одним роздільником «|»."""
    res, stek, i, klas = [], [[0, []]], 0, False
    while i < len(t):
        c = t[i]
        if c == '\\':
            i += 2
            continue
        if klas:
            klas = c != ']'
        elif c == '[':
            klas = True
            i += 1 + (t[i + 1:i + 2] == '^')
            i += t[i:i + 1] == ']'
            continue
        elif c == '(':
            m = re.match(r'\?(?:[a-zA-Z]*:|=|!|<=|<!|P<\w+>)', t[i + 1:])
            i += 1 + (m.end() if m else 0)
            stek.append([i, []])
            continue
        elif c == ')' and len(stek) > 1:
            res.append((*stek.pop(), i))
        elif c == '|':
            stek[-1][1].append(i)
        i += 1
    res.append((*stek[0], len(t)))
    out = []
    for poch, rysky, kin in res:
        if rysky:
            pochatky, kintsi = [poch] + [x + 1 for x in rysky], rysky + [kin]
            out += [(a, b + 1) for a, b in zip(pochatky[:-1], kintsi)] + [(pochatky[-1] - 1, kintsi[-1])]
    return out


def vady(tekst, vykliucheni=()):
    """→ [(байт початку, байт кінця, нові байти, опис, рядок, функція)] — упорядковано, без повторів."""
    b, derevo = tekst.encode(), ast.parse(tekst)
    zsuv = [0]
    for r in b.split(b'\n'):
        zsuv.append(zsuv[-1] + len(r) + 1)
    mezhi = lambda n: (zsuv[n.lineno - 1] + n.col_offset, zsuv[n.end_lineno - 1] + n.end_col_offset)
    batko, funktsiia, res = {}, {}, {}

    def obkhid(n, f):
        for d in ast.iter_child_nodes(n):
            batko[d] = n
            funktsiia[d] = d.name if isinstance(d, FUNKTSII) and f is None else f
            obkhid(d, funktsiia[d])
    obkhid(derevo, None)
    opysy = {id(n.body[0].value) for n in ast.walk(derevo) if isinstance(n, (ast.Module, *FUNKTSII)) and n.body
             and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}

    def u_druku(n):
        while n in batko and not isinstance(n, ast.stmt):
            n = batko[n]
            if isinstance(n, ast.Call) and getattr(n.func, 'id', getattr(n.func, 'attr', '')) in ('print', 'exit'):
                return True
        return False

    def dodaty(s, e, nove, opys, n):
        nove = nove if isinstance(nove, bytes) else nove.encode()
        if nove != b[s:e]:
            res.setdefault((s, e, nove), (opys, n.lineno, funktsiia.get(n) or 'модуль'))

    for n in ast.walk(derevo):
        if n not in batko or funktsiia.get(n) in vykliucheni or u_druku(n):
            continue
        s, e = mezhi(n) if hasattr(n, 'lineno') else (0, 0)
        if isinstance(n, ast.Compare):
            liva = n.left
            for op, prava in zip(n.ops, n.comparators):
                a, z = mezhi(liva)[1], mezhi(prava)[0]
                m = re.search(rb'not\s+in|is\s+not|in|is|[<>=!]=?', b[a:z])
                if m:
                    dodaty(a + m.start(), a + m.end(), POROGOVI[type(op)], f'порівняння {m[0].decode()} → {POROGOVI[type(op)]}', n)
                liva = prava
        elif isinstance(n, ast.BoolOp):
            bulo, stalo = ('or', 'and') if isinstance(n.op, ast.Or) else ('and', 'or')
            for x, y in zip(n.values, n.values[1:]):
                a, z = mezhi(x)[1], mezhi(y)[0]
                m = re.search(rb'\b' + bulo.encode() + rb'\b', b[a:z])
                if m:
                    dodaty(a + m.start(), a + m.end(), stalo, f'{bulo} → {stalo}', n)
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.Not, ast.Invert)):
            o = b[slice(*mezhi(n.operand))]
            dodaty(s, e, (b'bool(' if isinstance(n.op, ast.Not) else b'(') + o + b')', 'заперечення знято', n)
        elif isinstance(n, (ast.If, ast.IfExp)):
            for z in ('True', 'False'):
                dodaty(*mezhi(n.test), f'({z})', f'умова = {z}', n.test)
        elif isinstance(n, (ast.Continue, ast.Break)):
            dodaty(s, e, 'pass', 'continue/break → pass', n)
        elif isinstance(n, ast.Return) and n.value is not None and not (isinstance(n.value, ast.Constant) and n.value.value is None):
            dodaty(*mezhi(n.value), 'None', 'return None', n)
        elif isinstance(n, ast.Constant) and id(n) not in opysy and not isinstance(batko[n], (ast.JoinedStr, ast.FormattedValue)):
            v = n.value
            if isinstance(v, bool):
                dodaty(s, e, str(not v), f'{v} → {not v}', n)
            elif isinstance(v, int):
                dodaty(s, e, str(v + 1), f'{v} → {v + 1}', n)
            elif isinstance(v, str) and '|' in v and re.search(r'[\\(\[?]|\w\|\w', v):
                for p, q in alternatyvy(v):
                    dodaty(s, e, repr(v[:p] + v[q:]), f'вираз без «{v[p:q][:70]}»', n)
            elif isinstance(v, str) and re.fullmatch(r'[A-Z_]{4,}|[а-яіїєґ0-9_a-z ]{2,40}', v):
                dodaty(s, e, repr('жжж'), f'рядок «{v}»', n)
    return [(*k, *v) for k, v in sorted(res.items())]


def testy_vady(derevo, pokryttia, f, riadok):
    """Тести, що виконують функцію f; для сталої модуля — функції, які нею (чи похідною сталою) користуються."""
    if f != 'модуль':
        return set(pokryttia.get(f, []))
    stali = {}
    for q in derevo.body:
        if isinstance(q, ast.Assign):
            imena = {y.id for y in ast.walk(q.value) if isinstance(y, ast.Name)}
            for t in q.targets:
                for x in ast.walk(t):
                    if isinstance(x, ast.Name):
                        stali[x.id] = (q.lineno, q.end_lineno, imena)
    nazvy = {k for k, v in stali.items() if v[0] <= riadok <= v[1]}
    while True:
        dali = {k for k, v in stali.items() if v[2] & nazvy} - nazvy
        if not dali:
            break
        nazvy |= dali
    res = set()
    for g in derevo.body:
        if isinstance(g, FUNKTSII) and {x.id for x in ast.walk(g) if isinstance(x, ast.Name)} & nazvy:
            res |= set(pokryttia.get(g.name, []))
    return res


def perelik(s):
    import unittest
    for t in s:
        if isinstance(t, unittest.TestSuite):
            yield from perelik(t)
        else:
            yield t


def pokryttia_testiv(korin, skrypt, moduli, teka):
    """Базовий прогін (в окремому процесі): → (чи всі тести проходять, {функція: [тести]})."""
    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(r)
        try:
            import unittest
            pidhotovka(korin, teka)
            shliakh, pokr, potochnyi = os.path.realpath(os.path.join(korin, skrypt)), collections.defaultdict(set), [None]

            def slid(kadr, podiia, arg):
                if potochnyi[0] and kadr.f_code.co_filename.endswith(os.path.basename(skrypt)) and os.path.realpath(kadr.f_code.co_filename) == shliakh:
                    pokr[getattr(kadr.f_code, 'co_qualname', kadr.f_code.co_name).split('.')[0]].add(potochnyi[0])

            class Rezultat(unittest.TestResult):
                def startTest(self, t):
                    super().startTest(t)
                    potochnyi[0] = t.id()

                def stopTest(self, t):
                    super().stopTest(t)
                    potochnyi[0] = None
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                nabir = unittest.defaultTestLoader.loadTestsFromNames(moduli)
                z = Rezultat()
                sys.settrace(slid)
                nabir.run(z)
                sys.settrace(None)
            nevdachi = [getattr(t, 'test_case', t).id() for t, _ in z.failures + z.errors] + [t.id() for t in z.unexpectedSuccesses]
            dani = dict(testiv=z.testsRun, nevdachi=nevdachi, pokryttia={k: sorted(v) for k, v in pokr.items()})
        except BaseException as pomylka:                 # noqa: BLE001 — причину передаємо батьківському процесу
            dani = dict(testiv=0, nevdachi=[repr(pomylka)], pokryttia={})
        with os.fdopen(w, 'w', encoding='utf-8') as f:
            json.dump(dani, f)
        os._exit(0)
    os.close(w)
    with os.fdopen(r, encoding='utf-8') as f:
        dani = json.load(f)
    os.waitpid(pid, 0)
    return dani


def pidhotovka(korin, teka):
    sys.dont_write_bytecode = True
    os.chdir(korin)
    sys.path[:0] = [os.path.join(korin, teka), korin]


def zapusk(korin, teka, testy, mezha):
    """True — усі тести пройшли (ваду не помічено)."""
    pid = os.fork()
    if pid == 0:
        try:
            import unittest
            signal.alarm(mezha)
            n = os.open(os.devnull, os.O_RDWR)
            for i in (0, 1, 2):
                os.dup2(n, i)
            pidhotovka(korin, teka)
            z = unittest.TestResult()
            z.failfast = True
            unittest.defaultTestLoader.loadTestsFromNames(sorted(testy)).run(z)
            os._exit(0 if z.wasSuccessful() else 1)
        except BaseException:                            # noqa: BLE001 — вада, що валить імпорт чи тест, помічена
            os._exit(1)
    return os.waitpid(pid, 0)[1] == 0


def prybraty_pyc(fail):
    """Дочірній «python -I» у тесті пише .pyc попри dont_write_bytecode, а Python звіряє його лише за секундою й розміром: вада тієї самої
    довжини читалася б з кешу попередньої (реєстр пропозицій, № 317, 320)."""
    tek, imia = os.path.split(fail)
    for f in glob.glob(os.path.join(glob.escape(tek), '__pycache__', glob.escape(imia[:-3]) + '.*.pyc')):
        os.remove(f)


def robota(a, nomer, tekst, spysok, pokryttia, vykhid, tymch):
    """Один процес: вади з номерами nomer, nomer + procesiv, …"""
    korin = os.path.join(tymch, str(nomer))
    kopiia(a.korin, korin)
    b, derevo = tekst.encode(), ast.parse(tekst)
    fail = os.path.join(korin, a.skrypt)
    with open(vykhid, 'w', encoding='utf-8') as out:
        for i, (s, e, nove, opys, riadok, f) in enumerate(spysok):
            if i % a.procesiv != nomer:
                continue
            x = b[:s] + nove + b[e:]
            try:
                compile(x, a.skrypt, 'exec')
            except (SyntaxError, ValueError):
                stan = 'непридатна'
            else:
                prybraty_pyc(fail)
                with open(fail, 'wb') as h:
                    h.write(x)
                vlasni = testy_vady(derevo, pokryttia, f, riadok)
                stan = 'вижила' if (not vlasni or zapusk(korin, a.testy_teka, vlasni, a.mezha)) and zapusk(
                    korin, a.testy_teka, a.testy, a.mezha) else 'помічено'
            out.write(json.dumps([i, stan]) + '\n')
            out.flush()


def kopiia(zvidky, kudy):
    shutil.copytree(zvidky, kudy, symlinks=True, ignore=shutil.ignore_patterns('.git', '__pycache__', 'tessdata', '*.tar.gz'))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('skrypt', help='скрипт відносно кореня репозиторію')
    ap.add_argument('--testy', required=True, help='модулі тестів через кому (без .py)')
    ap.add_argument('--out', required=True)
    ap.add_argument('--vykliuchyty', default='', help='функції, у які вад не вносити')
    ap.add_argument('--procesiv', type=int, default=os.cpu_count() or 1)
    ap.add_argument('--povtor', help='TSV попереднього прогону: перевірити лише вади, що вижили')
    ap.add_argument('--korin', default=os.path.dirname(os.path.abspath(__file__)))
    ap.add_argument('--testy-teka', default='tests')
    ap.add_argument('--mezha', type=int, default=120, help='секунд на один запуск тестів; перевищення — вада помічена')
    a = ap.parse_args(argv)
    if not hasattr(os, 'fork'):
        sys.exit('Потрібна система з fork (Linux, macOS)')
    a.korin, a.out = os.path.realpath(a.korin), os.path.abspath(a.out)
    a.testy = [re.sub(r'\.py$', '', t.strip()) for t in a.testy.split(',') if t.strip()]
    a.procesiv = max(1, a.procesiv)
    with open(os.path.join(a.korin, a.skrypt), encoding='utf-8') as f:
        tekst = f.read()
    sha = hashlib.sha256(tekst.encode()).hexdigest()
    vsi = vady(tekst, {x.strip() for x in a.vykliuchyty.split(',') if x.strip()})
    if a.povtor:
        with open(a.povtor + '.pidsumok.json', encoding='utf-8') as f:
            if json.load(f)['sha256'] != sha:
                sys.exit('Скрипт змінено після попереднього прогону: запустіть без --povtor')
        with open(a.povtor, encoding='utf-8', newline='') as f:
            zhyvi = {(r['riadok'], r['funktsiia'], r['vada'], r['misce']) for r in csv.DictReader(f, delimiter='\t') if r['stan'] == 'вижила'}
        spysok = [v for v in vsi if (str(v[4]), v[5], v[3], f'{v[0]}:{v[1]}') in zhyvi]
    else:
        spysok = vsi
    with tempfile.TemporaryDirectory(prefix='mutatsii_') as tymch:
        kopiia(a.korin, os.path.join(tymch, 'baza'))
        baza = pokryttia_testiv(os.path.join(tymch, 'baza'), a.skrypt, a.testy, a.testy_teka)
        if baza['nevdachi'] or not baza['testiv']:
            print('Тести не проходять і без вад: ' + '; '.join(baza['nevdachi'][:5] or ['тестів не знайдено']), file=sys.stderr)
            return 2
        print(f'{a.skrypt}: вад {len(spysok)}, тестів {baza["testiv"]}, процесів {a.procesiv}', flush=True)
        dity = []
        for n in range(a.procesiv):
            pid = os.fork()
            if pid == 0:
                kod = 1
                try:
                    robota(a, n, tekst, spysok, baza['pokryttia'], os.path.join(tymch, f'r{n}.jsonl'), tymch)
                    kod = 0
                finally:
                    os._exit(kod)
            dity.append(pid)
        if any([os.waitpid(p, 0)[1] for p in dity]):
            sys.exit('Один із процесів зупинився з помилкою — результату немає')
        stany = {}
        for n in range(a.procesiv):
            with open(os.path.join(tymch, f'r{n}.jsonl'), encoding='utf-8') as f:
                stany.update(json.loads(r) for r in f)
    riadky, lichba = tekst.split('\n'), collections.Counter(stany.values())
    with open(a.out, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['riadok', 'funktsiia', 'vada', 'stan', 'misce', 'tekst'])
        for i, (s, e, _, opys, r, fn) in enumerate(spysok):
            w.writerow([r, fn, opys, stany[i], f'{s}:{e}', riadky[r - 1].strip()[:200].replace('\t', ' ')])
    prydatni = lichba['помічено'] + lichba['вижила']
    pidsumok = dict(skrypt='mutatsii.py', versiia=VERSIIA, avtor="В'ячеслав Плескач", perevireno=a.skrypt, sha256=sha, testy=a.testy, vad=prydatni,
                    pomicheno=lichba['помічено'], vyzhylo=lichba['вижила'], neprydatnykh=lichba['непридатна'], povtor=bool(a.povtor),
                    vyzhyly_za_funktsiiamy=dict(collections.Counter(v[5] for i, v in enumerate(spysok) if stany[i] == 'вижила').most_common()))
    with open(a.out + '.pidsumok.json', 'w', encoding='utf-8') as f:
        json.dump(pidsumok, f, ensure_ascii=False, indent=1)
    print(f'Помічено {lichba["помічено"]} з {prydatni} ({100 * lichba["помічено"] / prydatni if prydatni else 0:.0f} %), вижило {lichba["вижила"]} → {a.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
