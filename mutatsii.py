#!/usr/bin/env python3
"""Мутаційна перевірка тестів: чи помітять тести штучну ваду в скрипті.

Автор: В'ячеслав Плескач. Версія 1.2 (23.12.2026; реєстр пропозицій, № 345): тести — без мережі (з вадою тест «без мережі» міг піти на
справжній сайт і завантажувати гігабайти); вичерпаний час — окремий стан, а не «помічено»; межа часу — від тривалості тестів; дочірні
процеси зупиняються разом із тестом, тимчасова тека — своя для кожної вади; результат кожної вади — одразу на диск, після обриву та
сама команда продовжує. Версія 1.1 (22.12.2026; реєстр пропозицій, № 332): видно й тести, що запускають скрипт окремим процесом;
для вади — лише тести, що виконують змінену функцію, від найшвидших; --povtor зберігає весь перелік вад, --zmineno — після зміни скрипта.
Версія 1.0 (22.12.2026; «Можливості покращення» самоперевірки аудиту ЄДРСР, № 74–83).

У копію скрипта по одній вносяться вади: порівняння (< → <=, == → !=, in → not in), and/or, знятий not, умова завжди істинна чи хибна,
число + 1, підмінений рядок-ключ, одна вилучена альтернатива регулярного виразу, return None, break/continue → pass. Для кожної вади
запускаються тести, що виконують змінену функцію — у процесі тестів чи в дочірньому (для сталих модуля — функції, які ними
користуються, і тести, які їх називають); усі тести — для функцій, що працюють під час імпорту, і коду модуля, яким не користується жодна функція. Вада у функції,
якої не виконує жоден тест, — «вижила» без запуску. «Вижила» — жоден тест не помітив: або бракує тесту, або зміна нічого не змінює (межа
600 → 601 знак, альтернатива, яку покриває інша). Репозиторій не змінюється: робота — в тимчасовій копії. Лише Linux чи macOS (fork), без мережі.

  python3 -I /home/claude/sdi-tools/mutatsii.py ukhvaly_stan_sprav.py --testy test_audyt_edrsr_raund13,test_audyt_edrsr_mutatsii \\
      --out mutatsii.tsv [--vykliuchyty main,vyvid] [--bez-riadkiv 190-222] [--import duckdb,openpyxl] [--procesiv 2]
      [--povtor mutatsii.tsv [--zmineno]] [--usi-testy] [--mezha СЕКУНД] [--z-merezheiu] [--korin <репозиторій>] [--testy-teka tests]
  --vykliuchyty — функції, у які вад не вносити (друк, Excel, розбір параметрів); --bez-riadkiv — так само рядки (таблиці номерів);
  --import — важкі модулі, які завантажити один раз для всіх запусків;
  --povtor — лише вади, що вижили в попередньому прогоні (після додавання тестів); решта переходить у результат як «помічено раніше», тож
  підсумок — за всіма вадами. Скрипт має бути незмінним — інакше відмова; --zmineno — скрипт змінено: перевірити вади, що вижили, і
  вади в нових чи змінених рядках. «Помічено раніше» знову не перевіряється: наявні тести між прогонами не вилучати;
  --usi-testy — ваду, яку пропустили тести функції, перевірити ще й усіма тестами (як у 1.0; довго).
  --mezha — секунд на один запуск тестів (типово — уп'ятеро довше, ніж ці тести тривали без вад, але не менше 40); вичерпано — стан «час»:
  або вада зациклює код, або машина повільна. «Помічено» це не вважається, --povtor такі вади перевіряє знову;
  --z-merezheiu — не закривати тестам мережу (типово HTTP(S)_PROXY указує на неробочу адресу; localhost доступний).
Обрив: результати вад — у <out>.zhurnal.jsonl; та сама команда за незмінних скрипта, тестів і параметрів продовжує з місця обриву, після
завершення журнал вилучається. Довгий прогін можна запускати частинами по кілька хвилин.
Результат: <out> (рядок, функція, вада, стан, текст рядка, перший тест, що впав) і <out>.pidsumok.json; коди: 0 — перевірено, 2 — тести не
проходять і без вад.
Межі: дочірній процес, зупинений сигналом чи os._exit, покриття не передає — якщо такі тести є, додати --usi-testy. Спільна підготовка
класу чи кеш між тестами: функцію, яку виконав перший тест, решта тестів класу «не виконує» — ваду могли б помітити лише вони.
Коли запускати: перед передачею пакета аудитору — для скриптів, змінених після попередньої рецензії.
"""
import argparse, ast, collections, contextlib, csv, glob, hashlib, importlib, io, json, os, re, shutil, signal, sys, tempfile, threading, time, traceback

VERSIIA = '1.2'
KRATNIST, NAIMENSHA = 5, 40                             # межа часу: у скільки разів довше, ніж без вад, і не менше (с)
MAKS_FAIL = 1 << 30                                     # один файл, який може записати тест із вадою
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


def testy_vady(derevo, pokryttia, f, riadok, zghadky=None):
    """Тести, що виконують функцію f; для сталої модуля — функції, які нею (чи похідною сталою) користуються, і тести, які її називають."""
    if f != 'модуль':
        t = set(pokryttia.get(f, []))
        return set() if IMPORT in t else t               # працює під час імпорту — потрібні всі тести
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
    if IMPORT in res:
        return set()
    return res.union(*((zghadky or {}).get(x, ()) for x in nazvy))


def perelik(s):
    import unittest
    for t in s:
        if isinstance(t, unittest.TestSuite):
            yield from perelik(t)
        else:
            yield t


IMPORT = '<імпорт>'                                     # функція виконалася поза тестом (під час завантаження модуля)
SLID = """import atexit as _a, os as _o, sys as _s, threading as _t
_fail, _teka, _vyd = globals().get('__file__'), {teka!r}, set()
try:
    with open(_o.path.join(_teka, 'potochnyi'), encoding='utf-8') as _f:
        _pid, _test = _f.read().split('\\t')
except (OSError, ValueError):
    _pid = str(_o.getpid())
def _slid(k, p, a, _v=_vyd, _n=_fail):
    if p == 'call' and k.f_code.co_flags & 1 and k.f_code.co_filename == _n:
        _v.add(getattr(k.f_code, 'co_qualname', k.f_code.co_name).split('.')[0])
def _zapys(_v=_vyd, _t=globals().get('_test'), _k=_o.path.join(_teka, 'dity.tsv'), _open=open):
    with _open(_k, 'a', encoding='utf-8') as f:
        f.write(''.join(_t + '\\t' + x + '\\n' for x in _v))
if _pid != str(_o.getpid()):
    _s.setprofile(_slid)
    _t.setprofile(_slid)
    _a.register(_zapys)
for _n in ('_a', '_o', '_s', '_t', '_f', '_fail', '_teka', '_vyd', '_pid', '_test', '_slid', '_zapys'):
    globals().pop(_n, None)
globals().pop('_n', None)
"""


def zi_slidom(tekst, teka):
    """Текст скрипта з рядком, що в дочірньому процесі записує виконані функції (після опису й from __future__)."""
    n = 0
    for q in ast.parse(tekst).body:
        if not (isinstance(q, ast.Expr) and isinstance(q.value, ast.Constant) or isinstance(q, ast.ImportFrom) and q.module == '__future__'):
            break
        n = q.end_lineno
    kod = SLID.replace('{teka!r}', repr(teka))
    r = tekst.split('\n')
    if not n:
        n = next((i for i, x in enumerate(r) if not x.startswith('#')), len(r))
    return '\n'.join(r[:n] + [f'exec(compile({kod!r}, "slid", "exec"))'] + r[n:])


def pokryttia_testiv(korin, skrypt, moduli, teka, dity=True):
    """Базовий прогін (в окремому процесі): → {testiv, nevdachi, pokryttia: {функція: [тести]}, tryvalist: {тест: с}}. dity — рахувати й
    дочірні процеси: для цього в копію скрипта додається рядок (якщо через нього тести не проходять — прогін без нього)."""
    fail = os.path.join(korin, skrypt)
    with open(fail, encoding='utf-8') as f:
        pochatkovyi = f.read()
    slidy = tempfile.mkdtemp(prefix='mutslid_')
    if dity:
        with open(fail, 'w', encoding='utf-8') as f:
            f.write(zi_slidom(pochatkovyi, slidy))
    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(r)
        try:
            import unittest
            pidhotovka(korin, teka)
            shliakh, pokr, potochnyi = os.path.realpath(fail), collections.defaultdict(set), [None]
            imia, tryvalist, ostannii = os.path.basename(skrypt), {}, [time.time()]

            def slid(kadr, podiia, arg):
                if podiia == 'call' and kadr.f_code.co_flags & 1 and kadr.f_code.co_filename.endswith(imia) and os.path.realpath(kadr.f_code.co_filename) == shliakh:
                    pokr[getattr(kadr.f_code, 'co_qualname', kadr.f_code.co_name).split('.')[0]].add(potochnyi[0] or IMPORT)

            def poznachyty(t):
                with open(os.path.join(slidy, 'potochnyi'), 'w', encoding='utf-8') as f:
                    f.write(f'{os.getpid()}\t{t}')

            class Rezultat(unittest.TestResult):
                def startTest(self, t):
                    super().startTest(t)
                    potochnyi[0] = t.id()
                    poznachyty(t.id())

                def stopTest(self, t):
                    super().stopTest(t)
                    potochnyi[0], teper = None, time.time()
                    tryvalist[t.id()], ostannii[0] = teper - ostannii[0], teper       # разом із підготовкою класу
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                poznachyty(IMPORT)
                sys.setprofile(slid)
                threading.setprofile(slid)
                nabir = unittest.defaultTestLoader.loadTestsFromNames(moduli)
                z = Rezultat()
                ostannii[0] = time.time()
                nabir.run(z)
                sys.setprofile(None)
                threading.setprofile(None)
            if os.path.exists(os.path.join(slidy, 'dity.tsv')):
                with open(os.path.join(slidy, 'dity.tsv'), encoding='utf-8') as f:
                    for x in f:
                        t, fn = x.rstrip('\n').split('\t')
                        pokr[fn].add(t)
            nevdachi = [getattr(t, 'test_case', t).id() for t, _ in z.failures + z.errors] + [t.id() for t in z.unexpectedSuccesses]
            dani = dict(testiv=z.testsRun, nevdachi=nevdachi, tryvalist=tryvalist,
                        pokryttia={k: sorted(v) for k, v in pokr.items() if not k.startswith('<')})
        except BaseException as pomylka:                 # noqa: BLE001 — причину передаємо батьківському процесу
            dani = dict(testiv=0, nevdachi=[repr(pomylka)], pokryttia={}, tryvalist={})
        with os.fdopen(w, 'w', encoding='utf-8') as f:
            json.dump(dani, f)
        os._exit(0)
    os.close(w)
    with os.fdopen(r, encoding='utf-8') as f:
        dani = json.load(f)
    os.waitpid(pid, 0)
    shutil.rmtree(slidy, ignore_errors=True)
    if dity:
        with open(fail, 'w', encoding='utf-8') as f:
            f.write(pochatkovyi)
        prybraty_pyc(fail)
        if dani['nevdachi']:
            return dict(pokryttia_testiv(korin, skrypt, moduli, teka, dity=False), bez_ditei=True)
    return dani


def zghadky_stalykh(korin, teka, testy):
    """{ім'я: [тести]} — тести, у коді яких є це ім'я (E.VYRAZ, mock.patch.object(E, 'VYRAZ')); ім'я поза методами test_… (setUp,
    допоміжна функція) — усі тести файла. Без цього тест, що перевіряє сталу напряму, не потрапив би до тестів її вади."""
    def imena(n):
        return {x.id if isinstance(x, ast.Name) else x.attr if isinstance(x, ast.Attribute) else x.value for x in ast.walk(n)
                if isinstance(x, (ast.Name, ast.Attribute)) or isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.isidentifier()}
    faily, res = {}, collections.defaultdict(list)
    for t in testy:
        modul, metod = t.split('.')[0], t.rsplit('.', 1)[-1]
        if modul not in faily:
            metody, reshta = collections.defaultdict(set), set()
            fail = os.path.join(korin, teka, modul + '.py')
            if os.path.exists(fail):
                with open(fail, encoding='utf-8') as f:
                    derevo = ast.parse(f.read())
                for q in derevo.body:
                    for x in q.body if isinstance(q, ast.ClassDef) else [q]:
                        if isinstance(q, ast.ClassDef) and isinstance(x, FUNKTSII) and x.name.startswith('test'):
                            metody[x.name] |= imena(x)
                        else:
                            reshta |= imena(x)
            faily[modul] = metody, reshta
        metody, reshta = faily[modul]
        for x in metody.get(metod, set()) | reshta:
            res[x].append(t)
    return dict(res)


def vporiadkuvaty(testy, tryvalist):
    """Від найшвидших, але класами: інакше підготовка класу (setUpClass) повторювалася б."""
    klas = lambda t: t.rsplit('.', 1)[0]
    chas = collections.defaultdict(list)
    for t in testy:
        chas[klas(t)].append(tryvalist.get(t, 0))
    return sorted(testy, key=lambda t: (sum(chas[klas(t)]) / len(chas[klas(t)]), klas(t), tryvalist.get(t, 0), t))


def pidhotovka(korin, teka):
    sys.dont_write_bytecode = True
    os.chdir(korin)
    sys.path[:0] = [os.path.join(korin, teka), korin]


@contextlib.contextmanager
def bez_merezhi(zakryty=True):
    """Вихід назовні — через неробочий проксі: curl, urllib, requests у тестах і дочірніх процесах одразу дають помилку."""
    buly = dict(os.environ)
    if zakryty:
        for k in ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY'):
            os.environ[k] = os.environ[k.lower()] = 'http://127.0.0.1:9'
        os.environ['NO_PROXY'] = os.environ['no_proxy'] = 'localhost,127.0.0.1,::1'
    try:
        yield
    finally:
        os.environ.clear()
        os.environ.update(buly)


def razom_iz_batkom():
    """Linux: процес зупиняється, коли зупинено батьківський (обрив прогону не лишає зациклених тестів)."""
    with contextlib.suppress(Exception):
        import ctypes
        ctypes.CDLL(None).prctl(1, signal.SIGKILL)       # PR_SET_PDEATHSIG


def zapusk(korin, teka, testy, mezha):
    """→ (стан, перший тест, що впав): 'вижила' — усі тести пройшли, 'помічено', 'час' — межу вичерпано. Тести — в окремій групі процесів
    і з власною тимчасовою текою: і те, й те прибирається, хоч як завершився запуск."""
    svoia = tempfile.mkdtemp(prefix='mutvada_')
    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        try:
            import resource
            import unittest
            os.setsid()
            razom_iz_batkom()
            os.close(r)
            os.environ['TMPDIR'], tempfile.tempdir = svoia, None
            zhorstka = resource.getrlimit(resource.RLIMIT_FSIZE)[1]
            resource.setrlimit(resource.RLIMIT_FSIZE, (MAKS_FAIL if zhorstka < 0 else min(MAKS_FAIL, zhorstka), zhorstka))
            n = os.open(os.devnull, os.O_RDWR)
            for i in (0, 1, 2):
                os.dup2(n, i)
            pidhotovka(korin, teka)
            z = unittest.TestResult()
            z.failfast = True
            unittest.defaultTestLoader.loadTestsFromNames(testy).run(z)
            if not z.wasSuccessful():
                t = [x for x, _ in z.failures + z.errors] + list(z.unexpectedSuccesses)
                os.write(w, getattr(t[0], 'test_case', t[0]).id().encode()[:4000])
            os._exit(0 if z.wasSuccessful() else 1)
        except BaseException:                            # noqa: BLE001 — вада, що валить імпорт чи тест, помічена
            os._exit(1)
    os.close(w)
    kinets, kod = time.monotonic() + mezha, None
    while kod is None:
        p, st = os.waitpid(pid, os.WNOHANG)
        if p:
            kod = st
        elif time.monotonic() > kinets:
            break
        else:
            time.sleep(0.005)
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pid, signal.SIGKILL)                   # і дочірні: зациклений не лишається працювати
    if kod is None:
        os.waitpid(pid, 0)
    with os.fdopen(r, 'rb') as f:
        test = f.read().decode('utf-8', 'replace') if kod is not None else ''
    shutil.rmtree(svoia, ignore_errors=True)
    return ('час' if kod is None else 'вижила' if kod == 0 else 'помічено'), test


def prybraty_pyc(fail):
    """Дочірній «python -I» у тесті пише .pyc попри dont_write_bytecode, а Python звіряє його лише за секундою й розміром: вада тієї самої
    довжини читалася б з кешу попередньої (реєстр пропозицій, № 317, 320)."""
    tek, imia = os.path.split(fail)
    for f in glob.glob(os.path.join(glob.escape(tek), '__pycache__', glob.escape(imia[:-3]) + '.*.pyc')):
        os.remove(f)


def mezha_chasu(a, testy, tryvalist):
    return a.mezha or max(NAIMENSHA, KRATNIST * sum(tryvalist.get(t, 0) for t in testy))


def robota(a, nomer, tekst, spysok, nomery, baza, zhurnal, tymch):
    """Один процес: вади з номерами nomer, nomer + procesiv, …; результат кожної — одразу рядком у журнал."""
    pokryttia, usi, chasy = baza['pokryttia'], a.usi_testy or baza.get('bez_ditei'), baza['tryvalist']
    korin = os.path.join(tymch, str(nomer))
    kopiia(a.korin, korin)
    b, derevo = tekst.encode(), ast.parse(tekst)
    fail, ostannii = os.path.join(korin, a.skrypt), time.time()
    for i, (s, e, nove, opys, riadok, f) in enumerate(spysok):
        if i % a.procesiv != nomer:
            continue
        x, test = b[:s] + nove + b[e:], ''
        try:
            compile(x, a.skrypt, 'exec')
        except (SyntaxError, ValueError):
            stan = 'непридатна'
        else:
            prybraty_pyc(fail)
            with open(fail, 'wb') as h:
                h.write(x)
            vlasni, stan = vporiadkuvaty(testy_vady(derevo, pokryttia, f, riadok, baza['zghadky']), chasy), 'вижила'
            if vlasni:
                stan, test = zapusk(korin, a.testy_teka, vlasni, mezha_chasu(a, vlasni, chasy))
            if stan == 'вижила' and (usi or not vlasni and (f == 'модуль' or f in pokryttia)):
                stan, test = zapusk(korin, a.testy_teka, a.testy, mezha_chasu(a, chasy, chasy))
        with open(zhurnal, 'a', encoding='utf-8') as h:                      # один рядок — один запис: процеси не перемішують його
            h.write(json.dumps([nomery[i], stan, test], ensure_ascii=False) + '\n')
        if nomer == 0 and time.time() - ostannii > 300:
            ostannii = time.time()
            print(f'  перевірено ≈{i + 1} з {len(spysok)}', flush=True)


def kliuch_prohonu(a, tekst):
    """Скрипт, тести й параметри, від яких залежать номери вад і їхні стани: журнал іншого прогону не продовжується."""
    h = hashlib.sha256(json.dumps([VERSIIA, a.skrypt, a.testy, a.vykliuchyty, a.bez_riadkiv, a.usi_testy, a.mezha, a.z_merezheiu, a.zmineno]).encode() + tekst.encode())
    for f in sorted(glob.glob(os.path.join(glob.escape(os.path.join(a.korin, a.testy_teka)), '*.py'))) + ([a.povtor] if a.povtor else []):
        with open(f, 'rb') as x:
            h.update(x.read())
    return h.hexdigest()


def pochaty_zhurnal(shliakh, kliuch):
    """→ {номер вади: (стан, тест)} з обірваного прогону з тим самим ключем; інший чи зіпсований журнал починається заново."""
    if os.path.exists(shliakh):
        with open(shliakh, encoding='utf-8', errors='replace') as f:
            riadky = f.read().split('\n')
        if riadky[0] == kliuch:
            res = {}
            for r in riadky[1:]:
                with contextlib.suppress(ValueError, TypeError):             # останній рядок міг обірватися
                    i, stan, test = json.loads(r)
                    res[i] = stan, test
            with open(shliakh, 'a', encoding='utf-8') as f:
                f.write('\n')
            return res
    with open(shliakh, 'w', encoding='utf-8') as f:
        f.write(kliuch + '\n')
    return {}


def kopiia(zvidky, kudy):
    shutil.copytree(zvidky, kudy, symlinks=True, ignore=shutil.ignore_patterns('.git', '__pycache__', 'tessdata', '*.tar.gz'))


def kliuchi(riadky):
    """Ключ вади, що не залежить від номера рядка: (функція, вада, текст рядка, котра така сама за порядком)."""
    lichba, res = collections.Counter(), []
    for k in riadky:
        lichba[k] += 1
        res.append((*k, lichba[k]))
    return res


def stany_poperedni(a, sha, usi, riadky):
    """Стани вад за попереднім прогоном (--povtor): {номер вади: стан}; для нових вад (--zmineno) запису немає."""
    with open(a.povtor + '.pidsumok.json', encoding='utf-8') as f:
        nezminnyi = json.load(f)['sha256'] == sha
    if not nezminnyi and not a.zmineno:
        sys.exit('Скрипт змінено після попереднього прогону: запустіть без --povtor або додайте --zmineno')
    with open(a.povtor, encoding='utf-8', newline='') as f:
        buly = list(csv.DictReader(f, delimiter='\t'))
    if nezminnyi:
        stari = dict(zip(kliuchi((r['misce'], r['vada']) for r in buly), (r['stan'] for r in buly)))      # 1.2: дві вади з однаковим описом
        novi = kliuchi((f'{v[0]}:{v[1]}', v[3]) for v in usi)
    else:
        stari = dict(zip(kliuchi((r['funktsiia'], r['vada'], r['tekst']) for r in buly), (r['stan'] for r in buly)))
        novi = kliuchi((v[5], v[3], tekst_riadka(riadky, v[4])) for v in usi)
    return {i: stari[k] for i, k in enumerate(novi) if k in stari}


def tekst_riadka(riadky, n):
    return riadky[n - 1].strip()[:200].replace('\t', ' ')


def mezhi_riadkiv(s):
    """«190-222,300» → [(190, 222), (300, 300)]"""
    res = []
    for x in filter(None, (y.strip() for y in s.split(','))):
        m = re.fullmatch(r'(\d+)(?:-(\d+))?', x)
        if not m:
            sys.exit(f'--bez-riadkiv: не розпізнано «{x}» (очікується 190-222 або 300)')
        res.append((int(m[1]), int(m[2] or m[1])))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('skrypt', help='скрипт відносно кореня репозиторію')
    ap.add_argument('--testy', required=True, help='модулі тестів через кому (без .py)')
    ap.add_argument('--out', required=True)
    ap.add_argument('--vykliuchyty', default='', help='функції, у які вад не вносити')
    ap.add_argument('--procesiv', type=int, default=os.cpu_count() or 1)
    ap.add_argument('--povtor', help='TSV попереднього прогону: перевірити лише вади, що вижили')
    ap.add_argument('--zmineno', action='store_true', help='з --povtor: скрипт змінено — вади, що вижили, і вади в нових рядках')
    ap.add_argument('--usi-testy', action='store_true', help='ваду, яку пропустили тести функції, перевірити всіма тестами')
    ap.add_argument('--bez-riadkiv', default='', help='рядки, у які вад не вносити: 190-222,300')
    ap.add_argument('--import', dest='moduli', default='', help='модулі через кому, які завантажити один раз')
    ap.add_argument('--korin', default=os.path.dirname(os.path.abspath(__file__)))
    ap.add_argument('--testy-teka', default='tests')
    ap.add_argument('--mezha', type=float, help=f'секунд на один запуск тестів (типово — у {KRATNIST} разів довше, ніж без вад, не менше {NAIMENSHA})')
    ap.add_argument('--z-merezheiu', action='store_true', help='не закривати тестам мережу')
    a = ap.parse_args(argv)
    if not hasattr(os, 'fork'):
        sys.exit('Потрібна система з fork (Linux, macOS)')
    a.korin, a.out = os.path.realpath(a.korin), os.path.abspath(a.out)
    a.testy = [re.sub(r'\.py$', '', t.strip()) for t in a.testy.split(',') if t.strip()]
    a.procesiv = max(1, a.procesiv)
    with open(os.path.join(a.korin, a.skrypt), encoding='utf-8') as f:
        tekst = f.read()
    sha = hashlib.sha256(tekst.encode()).hexdigest()
    riadky, bez = tekst.split('\n'), mezhi_riadkiv(a.bez_riadkiv)
    usi = [v for v in vady(tekst, {x.strip() for x in a.vykliuchyty.split(',') if x.strip()}) if not any(p <= v[4] <= k for p, k in bez)]
    ranishe = stany_poperedni(a, sha, usi, riadky) if a.povtor else {}
    stany = {i: x if x == 'непридатна' else 'помічено раніше' for i, x in ranishe.items() if x not in ('вижила', 'час')}
    zhurnal, kliuch = a.out + '.zhurnal.jsonl', kliuch_prohonu(a, tekst)
    zrobleni = pochaty_zhurnal(zhurnal, kliuch)
    nomery = [i for i in range(len(usi)) if i not in stany and i not in zrobleni]
    spysok = [usi[i] for i in nomery]
    if zrobleni:
        print(f'Продовжую обірваний прогін: уже перевірено {len(zrobleni)}', flush=True)
    for x in filter(None, (y.strip() for y in a.moduli.split(','))):
        importlib.import_module(x)
    with bez_merezhi(not a.z_merezheiu), tempfile.TemporaryDirectory(prefix='mutatsii_') as tymch:
        kopiia(a.korin, os.path.join(tymch, 'baza'))
        baza = pokryttia_testiv(os.path.join(tymch, 'baza'), a.skrypt, a.testy, a.testy_teka)
        if baza['nevdachi'] or not baza['testiv']:
            print('Тести не проходять і без вад: ' + '; '.join(baza['nevdachi'][:5] or ['тестів не знайдено'])
                  + ('' if a.z_merezheiu else ' (мережу закрито; якщо вона потрібна тестам — --z-merezheiu)'), file=sys.stderr)
            return 2
        baza['zghadky'] = zghadky_stalykh(a.korin, a.testy_teka, baza['tryvalist'])
        if baza.get('bez_ditei'):
            print('Покриття дочірніх процесів не враховано (тести не проходять із доданим рядком) — ваду, що вижила, перевіряють усі тести', file=sys.stderr)
        print(f'{a.skrypt}: вад {len(spysok)}' + (f' з {len(usi)}' if a.povtor else '') + f', тестів {baza["testiv"]}, процесів {a.procesiv}', flush=True)
        dity = []
        for n in range(a.procesiv):
            pid = os.fork()
            if pid == 0:
                kod = 1
                try:
                    razom_iz_batkom()
                    robota(a, n, tekst, spysok, nomery, baza, zhurnal, tymch)
                    kod = 0
                except BaseException:                    # noqa: BLE001 — причину показати, код 1 зупинить прогін
                    traceback.print_exc()
                    sys.stderr.flush()
                finally:
                    os._exit(kod)
            dity.append(pid)
        if any([os.waitpid(p, 0)[1] for p in dity]):
            sys.exit(f'Один із процесів зупинився — повторіть ту саму команду: перевірене збережено в {zhurnal}')
    zrobleni = pochaty_zhurnal(zhurnal, kliuch)
    stany.update((i, x[0]) for i, x in zrobleni.items())
    brak = [i for i in range(len(usi)) if i not in stany]
    if brak:
        sys.exit(f'Немає результату для {len(brak)} вад — повторіть ту саму команду')
    lichba = collections.Counter(stany.values())
    with open(a.out, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['riadok', 'funktsiia', 'vada', 'stan', 'misce', 'tekst', 'test'])
        for i, (s, e, _, opys, r, fn) in enumerate(usi):
            w.writerow([r, fn, opys, stany[i], f'{s}:{e}', tekst_riadka(riadky, r), zrobleni.get(i, ('', ''))[1]])
    pomicheno = lichba['помічено'] + lichba['помічено раніше']
    prydatni = pomicheno + lichba['вижила'] + lichba['час']
    pidsumok = dict(skrypt='mutatsii.py', versiia=VERSIIA, avtor="В'ячеслав Плескач", perevireno=a.skrypt, sha256=sha, testy=a.testy, vad=prydatni,
                    pomicheno=pomicheno, pomicheno_ranishe=lichba['помічено раніше'], vyzhylo=lichba['вижила'], chas_vycherpano=lichba['час'], merezha=a.z_merezheiu, neprydatnykh=lichba['непридатна'], povtor=bool(a.povtor),
                    vykliucheno=dict(funktsii=a.vykliuchyty, riadky=a.bez_riadkiv), pokryttia_ditei=not baza.get('bez_ditei'), usi_testy=a.usi_testy,
                    vyzhyly_za_funktsiiamy=dict(collections.Counter(v[5] for i, v in enumerate(usi) if stany[i] == 'вижила').most_common()))
    with open(a.out + '.pidsumok.json', 'w', encoding='utf-8') as f:
        json.dump(pidsumok, f, ensure_ascii=False, indent=1)
    print(f'Помічено {pomicheno} з {prydatni} ({100 * pomicheno / prydatni if prydatni else 0:.0f} %)'
          + (f', з них раніше {lichba["помічено раніше"]}' if a.povtor else '') + f', вижило {lichba["вижила"]}'
          + (f', час вичерпано {lichba["час"]} (перевірити окремо: --povtor з більшою --mezha)' if lichba['час'] else '') + f' → {a.out}')
    os.remove(zhurnal)
    return 0


if __name__ == '__main__':
    sys.exit(main())
