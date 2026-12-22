#!/usr/bin/env python3
"""Матриця «до / після» незалежного аудиту ЄДРСР для наступної рецензії: усі 32 знахідки раунду 1 — стан, скрипти
з версіями й комітами, регресійні тести і їхній результат на коді до виправлень і на поточному коді.

Автор: В'ячеслав Плескач. Версія 1.3.1 (22.12.2026, № 83): невдача всередині subTest і помилка setUpClass зараховуються самому
тесту — раніше такий тест показувався як «проходить». Версія 1.3.0 (21.12.2026; рецензія раунду 3 аудиту ЄДРСР, черга Г — пакет R4): склад
розширюється новими знахідками (onovyty --z-failu з "novyi": true — № більший за наявні, обов'язкові seriozn, sut,
stan, cherga); база «до» знахідки — поле "baza" з набором комітів bazy_raundiv складу (типово — bazy, раунд 1);
третій репозиторій edrsr-indeks (--indeks) і тести-скрипти «репозиторій:файл:skrypt» (код 0 — ok; «до» — поточний
файл скрипта на базовому коміті); модуль тестів, який на базовому коміті не імпортується, — у «до» помилка кожного
тесту посилання (раніше — «0 з 0»). Версія 1.2.0 (20.12.2026; «Можливості покращення» п'ятої черги аудиту ЄДРСР): onovyty
--z-failu ZMINY.json — кілька знахідок за один виклик, усе або нічого (жодна зміна не записується, якщо хоч одна не
пройшла перевірки). Версія 1.1.0 (20.12.2026; запис 221 реєстру пропозицій): підкоманда onovyty — оновлення
запису знахідки в складі без ручного редагування JSON (формат інших записів не змінюється; стан, наявність файлів
тестів і скриптів, класів і методів тестів перевіряються до запису). Версія 1.0.0 (20.12.2026; рецензія раунду 2,
розд. 5, п. 4: «матриця всіх 32 номерів із версією, комітом, тестом та результатом; для № 1–6, 11, 14–16, 18 —
порівнювані приклади до і після»).

Склад — audyt_edrsr_matrytsia.json поруч (знахідки, стан, скрипти, тести, приклади, базові коміти «до»). Скрипт:
  1) для кожного скрипта — версія (VERSION / VERSIIA чи «Версія X.Y» у шапці) і останній коміт, що його змінив
     (незакомічені зміни позначаються);
  2) «після» — тести з поточних клонів; «до» — ті самі (поточні) файли тестів, запущені на базовому коміті репозиторію
     (тимчасовий git worktree; тека tests/ — поточна, код — базовий); тест, що проходить і до, і після, — «контроль»;
  3) результат — <out>.md (таблиця для рецензента) і <out>.json (машинозчитувано).
Персональних даних не містить: лише назви тестів, версії й коміти.

Запуск (з іншої теки, клони edrsr-tool і sdi-tools — повні, з історією; edrsr-indeks — для тестів-скриптів процесів):
  python3 -I /home/claude/sdi-tools/audyt_matrytsia.py --edrsr /home/claude/edrsr-tool --sdi /home/claude/sdi-tools \
      [--indeks /home/claude/edrsr-indeks] --out matrytsia
  … --bez-do      лише «після» (швидше; базові коміти не потрібні)
Оновлення складу після черги (1.1.0; клони потрібні лише для перевірки посилань — без --edrsr тести edrsr-tool не
перевіряються, з попередженням):
  python3 -I /home/claude/sdi-tools/audyt_matrytsia.py onovyty --nomer 4 --stan виконано --cherga четверта \
      --skrypt edrsr-tool:edrsr.py --test edrsr-tool:tests/test_audyt_raund4.py:Publikatsii4 \
      --pryklad "…" [--prymitka "…" | --prymitka ""] [--dodaty-test …] --edrsr /home/claude/edrsr-tool
  (--test і --skrypt замінюють список, --dodaty-test додає; порожня --prymitka чи --pryklad прибирає поле)
Кілька знахідок одним викликом (1.2.0; усе або нічого):
  python3 -I /home/claude/sdi-tools/audyt_matrytsia.py onovyty --z-failu zminy.json --edrsr /home/claude/edrsr-tool
  zminy.json: {"27": {"stan": "виконано", "cherga": "п'ята", "skrypty": ["sdi-tools:praktyka_obshuk.py"],
               "testy": ["sdi-tools:tests/…:Klas"], "dodaty_testy": […], "pryklad": "…", "prymitka": ""}, "29": {…}}
Залежності тестів — як у самих репозиторіях (duckdb, openpyxl, pypdf, striprtf).
"""
import argparse, datetime, json, os, re, shutil, subprocess, sys, tempfile

VERSIIA = '1.3.1'
REPOZYTORII = ('edrsr-tool', 'sdi-tools', 'edrsr-indeks')
TUT = os.path.dirname(os.path.abspath(__file__))
SKLAD = os.path.join(TUT, 'audyt_edrsr_matrytsia.json')

# запуск тестів одного файла з машинозчитуваним результатом (без друку тестів у журнал)
RUNNER = r'''
import io, json, sys, unittest, contextlib
pattern, vyhid = sys.argv[1], sys.argv[2]
suite = unittest.TestLoader().discover('tests', pattern=pattern)
def ids(s):
    for t in s:
        if isinstance(t, unittest.TestSuite):
            yield from ids(t)
        else:
            yield t
vsi = list(ids(suite))
r = unittest.TestResult()
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    suite.run(r)
stan = {t.id(): 'ok' for t in vsi}
def poznachyty(t, s):
    # 1.3.1 (№ 83): невдача в subTest — невдача самого тесту; помилка setUpClass / setUpModule — усіх його тестів
    i = getattr(t, 'test_case', t).id()
    m = i[i.find('(') + 1:-1] if i.startswith(('setUp', 'tearDown')) and i.endswith(')') else ''
    for k in ([k for k in stan if k.startswith(m + '.')] if m else [i]):
        stan[k] = s
for t, _ in r.failures:
    poznachyty(t, 'fail')
for t in r.unexpectedSuccesses:
    stan[t.id()] = 'fail'
for t, _ in r.errors:
    poznachyty(t, 'error')
for t, _ in r.skipped:
    if stan.get(getattr(t, 'test_case', t).id()) == 'ok':
        poznachyty(t, 'skip')
for t, _ in r.expectedFailures:
    stan[t.id()] = 'ok'
json.dump(stan, open(vyhid, 'w', encoding='utf-8'), ensure_ascii=False)
'''


def git(repo, *args):
    r = subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ''


def versiia_skrypta(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding='utf-8', errors='replace') as f:
        tekst = f.read(60000)
    m = re.search(r'^(?:VERSION|VERSIIA)\s*=\s*[\'"]([^\'"]+)[\'"]', tekst, re.M)
    if m:
        return m.group(1)
    m = re.search(r'Версія\s+(\d+(?:\.\d+){1,2})', tekst[:6000])
    return m.group(1) if m else None


def skrypt_info(repos, ref):
    repo, fail = ref.split(':', 1)
    d = repos.get(repo)
    if not d:
        return {'repo': repo, 'fail': fail, 'versiia': None, 'komit': None, 'nezakomicheno': False, 'ie': False}
    p = os.path.join(d, fail)
    komit = git(d, 'log', '-1', '--format=%h', '--', fail)
    brudnyi = bool(git(d, 'status', '--porcelain', '--', fail))
    return {'repo': repo, 'fail': fail, 'versiia': versiia_skrypta(p), 'komit': komit or None,
            'nezakomicheno': brudnyi, 'ie': os.path.exists(p)}


def zapustyty_testy(repo_dir, pattern):
    with tempfile.TemporaryDirectory() as t:
        vyhid = os.path.join(t, 'r.json')
        r = subprocess.run([sys.executable, '-I', '-c', RUNNER, pattern, vyhid], cwd=repo_dir, capture_output=True,
                           text=True, timeout=1800)
        if not os.path.exists(vyhid):
            return None, (r.stderr or r.stdout)[-400:]
        with open(vyhid, encoding='utf-8') as f:
            return json.load(f), ''


def zapustyty_skrypt(repo_dir, fail, dzherelo=None):
    """1.3.0: тест-скрипт (python3 -I <файл> .) → ({'<модуль>.skrypt': ok|fail}, вивід). dzherelo — поточний файл
    скрипта, який кладеться на місце fail (для «до» на базовому коміті)."""
    p = os.path.join(repo_dir, fail)
    if dzherelo:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        shutil.copyfile(dzherelo, p)
    if not os.path.exists(p):
        return None, f'немає {fail}'
    r = subprocess.run([sys.executable, '-I', p, '.'], cwd=repo_dir, capture_output=True, text=True, timeout=1800)
    modul = os.path.splitext(os.path.basename(fail))[0]
    return {f'{modul}.skrypt': 'ok' if r.returncode == 0 else 'fail'}, (r.stdout or r.stderr)[-400:]


def vidpovidni(stany, test_ref):
    """«tests/test_x.py:Klas[.test]» → {id: стан} тестів, що належать до посилання."""
    fail, _, chastyna = test_ref.partition(':')
    modul = os.path.splitext(os.path.basename(fail))[0]
    pref = f'{modul}.{chastyna}' if chastyna else modul
    return {i: s for i, s in (stany or {}).items() if i == pref or i.startswith(pref + '.')}


def vidpovidni_do(stany_do, test_ref, pislia):
    """1.3.0: як vidpovidni; якщо модуль тестів на базовому коміті не імпортувався (unittest.loader._FailedTest),
    кожен тест посилання з «після» — помилка (а не «0 з 0»)."""
    ds = vidpovidni(stany_do, test_ref)
    if ds or not stany_do:
        return ds
    modul = os.path.splitext(os.path.basename(test_ref.partition(':')[0]))[0]
    if any(i.endswith('_FailedTest.' + modul) for i in stany_do):
        return {i: 'error' for i in pislia}
    return ds


def bazovyi_worktree(repo_dir, komit, kudy):
    r = subprocess.run(['git', '-C', repo_dir, 'worktree', 'add', '--detach', '-f', kudy, komit], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f'git worktree {komit}: {r.stderr.strip()[:200]}')
    if os.path.isdir(os.path.join(repo_dir, 'tests')):
        shutil.rmtree(os.path.join(kudy, 'tests'), ignore_errors=True)
        shutil.copytree(os.path.join(repo_dir, 'tests'), os.path.join(kudy, 'tests'),
                        ignore=shutil.ignore_patterns('__pycache__'))


def pidsumok(stany):
    n = len(stany)
    ok = sum(s == 'ok' for s in stany.values())
    return n, ok


STANY = ('виконано', 'частково', 'не виконано')
PORIADOK_POLIV = ('seriozn', 'sut', 'stan', 'cherga', 'skrypty', 'testy', 'pryklad', 'prymitka')


def format_zapysu(nomer, z):
    """Запис знахідки у форматі складу: перший рядок — seriozn, sut, stan, cherga; далі skrypty і testy; далі
    pryklad, prymitka та інші поля — кожне окремим рядком."""
    j = lambda o: json.dumps(o, ensure_ascii=False)
    r = f'  "{nomer}": {{' + ', '.join(f'"{k}": {j(z[k])}' for k in PORIADOK_POLIV[:4] if k in z)
    rr = ', '.join(f'"{k}": {j(z[k])}' for k in ('skrypty', 'testy') if k in z)
    if rr:
        r += ',\n        ' + rr
    for k in [k for k in PORIADOK_POLIV[6:] if k in z] + [k for k in z if k not in PORIADOK_POLIV]:
        r += f',\n        "{k}": {j(z[k])}'
    return r + '}'


def perevir_posylannia(z, repos):
    """→ (помилки, попередження) для testy і skrypty запису; repos — {назва: тека клону або None}."""
    import ast
    pomylky, poperedzh = [], []
    for t in z.get('testy', []):
        chastyny = t.split(':')
        if len(chastyny) != 3 or chastyny[0] not in REPOZYTORII:
            pomylky.append(f'тест «{t}»: формат «репозиторій:файл:Клас[.тест]» чи «репозиторій:файл:skrypt», '
                           f'репозиторій — {", ".join(REPOZYTORII)}'); continue
        repo, fail, klas = chastyny
        if not repos.get(repo):
            poperedzh.append(f'тест «{t}» не перевірено: клон {repo} не задано'); continue
        p = os.path.join(repos[repo], fail)
        if not os.path.exists(p):
            pomylky.append(f'тест «{t}»: файла {fail} у {repo} немає'); continue
        if klas == 'skrypt':
            continue
        with open(p, encoding='utf-8') as f:
            derevo = ast.parse(f.read())
        klasy = {k.name: {f_.name for f_ in k.body if isinstance(f_, ast.FunctionDef)}
                 for k in derevo.body if isinstance(k, ast.ClassDef)}
        k, _, metod = klas.partition('.')
        if k not in klasy:
            pomylky.append(f'тест «{t}»: класу {k} у {fail} немає')
        elif metod and metod not in klasy[k]:
            pomylky.append(f'тест «{t}»: методу {metod} у класі {k} немає')
    for s_ in z.get('skrypty', []):
        repo, _, fail = s_.partition(':')
        if repo not in REPOZYTORII or not fail:
            pomylky.append(f'скрипт «{s_}»: формат «репозиторій:файл»'); continue
        if repos.get(repo) and not os.path.exists(os.path.join(repos[repo], fail)):
            pomylky.append(f'скрипт «{s_}»: файла {fail} у {repo} немає')
    if z.get('stan') not in STANY:
        pomylky.append(f'стан «{z.get("stan")}» — допустимі: {", ".join(STANY)}')
    if z.get('stan') == 'виконано' and not z.get('testy'):
        pomylky.append('стан «виконано» без регресійного тесту')
    return pomylky, poperedzh


def onovyty(sklad_path, nomer, zminy, repos):
    """Оновити запис знахідки nomer у складі. zminy — {поле: значення}; '' для pryklad / prymitka прибирає поле;
    '+testy' — тести, що додаються. Формат інших записів не змінюється. → (новий запис, попередження)."""
    with open(sklad_path, encoding='utf-8') as f:
        tekst = f.read()
    sklad = json.loads(tekst)
    zminy = dict(zminy)
    novyi = bool(zminy.pop('novyi', False))
    if nomer not in sklad['znakhidky']:
        if not novyi:
            raise ValueError(f'знахідки № {nomer} у складі немає (нова — з "novyi": true)')
        if not nomer.isdigit() or int(nomer) <= max(map(int, sklad['znakhidky'])):
            raise ValueError(f'нова знахідка № {nomer}: номер має бути більшим за наявні')
        brak = [k for k in ('seriozn', 'sut', 'stan', 'cherga') if not zminy.get(k)]
        if brak:
            raise ValueError(f'нова знахідка № {nomer}: бракує полів {brak}')
        z = {'testy': [], 'skrypty': []}
    elif novyi:
        raise ValueError(f'знахідка № {nomer} уже є — "novyi" лише для нових')
    else:
        z = dict(sklad['znakhidky'][nomer])
    if zminy.get('baza') and zminy['baza'] not in sklad.get('bazy_raundiv', {}):
        raise ValueError(f'база «{zminy["baza"]}» не з bazy_raundiv складу')
    for k, v in zminy.items():
        if k == '+testy':
            z['testy'] = list(dict.fromkeys(z.get('testy', []) + list(v)))
        elif v == '' and k in ('pryklad', 'prymitka', 'baza'):
            z.pop(k, None)
        else:
            z[k] = v
    pomylky, poperedzh = perevir_posylannia(z, repos)
    if pomylky:
        raise ValueError('; '.join(pomylky))
    if nomer in sklad['znakhidky']:
        m = re.search(r'^  "%s": \{.*?(?=^  "\d+": \{|^ \}\s*\n\})' % re.escape(nomer), tekst, re.M | re.S)
        if not m:
            raise ValueError(f'запис № {nomer} у файлі складу не знайдено (змінено формат?)')
        koma = ',' if m.group(0).rstrip().endswith(',') else ''
        novyi = tekst[:m.start()] + format_zapysu(nomer, z) + koma + '\n' + tekst[m.end():]
    else:                                              # 1.3.0: нова знахідка — у кінець складу
        m = re.search(r'\}\s*\n \}\s*\n\}\s*$', tekst)
        if not m:
            raise ValueError('кінець складу не знайдено (змінено формат?)')
        novyi = tekst[:m.start()] + '},\n' + format_zapysu(nomer, z) + '\n }\n}\n'
    sklad2 = json.loads(novyi)                         # файл лишається справним JSON
    if sklad2['znakhidky'].get(nomer) != z or {k: v for k, v in sklad2['znakhidky'].items() if k != nomer} != \
            {k: v for k, v in sklad['znakhidky'].items() if k != nomer} or \
            {k: v for k, v in sklad2.items() if k != 'znakhidky'} != {k: v for k, v in sklad.items() if k != 'znakhidky'}:
        raise ValueError('після заміни склад змінився не лише в записі № ' + nomer + ' — запис скасовано')
    tmp = sklad_path + f'.{os.getpid()}.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(novyi)
    os.replace(tmp, sklad_path)
    return z, poperedzh


POLIA_ZMIN = {'stan', 'cherga', 'seriozn', 'sut', 'skrypty', 'testy', 'dodaty_testy', 'pryklad', 'prymitka',
              'novyi', 'baza'}


def onovyty_bahato(sklad_path, zminy_za_nomeramy, repos):
    """1.2.0: кілька знахідок за один виклик — усе або нічого. zminy_za_nomeramy: {номер: {поле: значення}}, поля —
    POLIA_ZMIN (dodaty_testy — додати до наявних). Зміни застосовуються до тимчасової копії складу; якщо хоч одна
    не пройшла перевірки, склад не змінюється. → [(номер, запис, попередження)]."""
    if not isinstance(zminy_za_nomeramy, dict) or not zminy_za_nomeramy:
        raise ValueError('файл змін: очікується непорожній об\'єкт {номер: {поле: значення}}')
    tmp = sklad_path + f'.{os.getpid()}.bahato.tmp'
    shutil.copyfile(sklad_path, tmp)
    rez, pomylky = [], []
    try:
        for nomer, pol in zminy_za_nomeramy.items():
            nomer = str(nomer)
            if not isinstance(pol, dict) or not pol:
                pomylky.append(f'№ {nomer}: немає змін'); continue
            zaivi = set(pol) - POLIA_ZMIN
            if zaivi:
                pomylky.append(f'№ {nomer}: невідомі поля {sorted(zaivi)}'); continue
            if pol.get('stan') is not None and pol['stan'] not in STANY:
                pomylky.append(f'№ {nomer}: стан «{pol["stan"]}» не з {STANY}'); continue
            zminy = {k: v for k, v in pol.items() if k != 'dodaty_testy' and v is not None}
            if pol.get('dodaty_testy'):
                zminy['+testy'] = pol['dodaty_testy']
            try:
                z, poperedzh = onovyty(tmp, nomer, zminy, repos)
                rez.append((nomer, z, poperedzh))
            except ValueError as e:
                pomylky.append(f'№ {nomer}: {e}')
        if pomylky:
            raise ValueError('склад не змінено — ' + '; '.join(pomylky))
        os.replace(tmp, sklad_path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return rez


def main_onovyty(argv):
    ap = argparse.ArgumentParser(prog='audyt_matrytsia.py onovyty', description='оновити запис знахідки в складі')
    ap.add_argument('--nomer')
    ap.add_argument('--z-failu', help='JSON {номер: {поле: значення}} — кілька знахідок за один виклик (усе або нічого)')
    ap.add_argument('--stan', choices=STANY)
    ap.add_argument('--cherga')
    ap.add_argument('--seriozn')
    ap.add_argument('--sut')
    ap.add_argument('--skrypt', action='append', help='замінює список скриптів (repo:файл), можна кілька')
    ap.add_argument('--test', action='append', help='замінює список тестів (repo:файл:Клас[.тест]), можна кілька')
    ap.add_argument('--dodaty-test', action='append', help='додає тест до наявних')
    ap.add_argument('--pryklad', help='приклад «до / після»; порожній рядок — прибрати')
    ap.add_argument('--prymitka', help='примітка; порожній рядок — прибрати')
    ap.add_argument('--sklad', default=SKLAD)
    ap.add_argument('--edrsr', help='клон edrsr-tool для перевірки посилань на тести й скрипти')
    ap.add_argument('--sdi', default=TUT, help='клон sdi-tools (типово — тека цього скрипта)')
    ap.add_argument('--indeks', help='клон edrsr-indeks для перевірки посилань на тести-скрипти процесів')
    a = ap.parse_args(argv)
    repos = {'edrsr-tool': os.path.abspath(a.edrsr) if a.edrsr else None, 'sdi-tools': os.path.abspath(a.sdi),
             'edrsr-indeks': os.path.abspath(a.indeks) if a.indeks else None}
    if a.z_failu:
        if a.nomer or any(v is not None for v in (a.stan, a.cherga, a.seriozn, a.sut, a.skrypt, a.test, a.dodaty_test,
                                                   a.pryklad, a.prymitka)):
            sys.exit('onovyty: --z-failu не поєднується з --nomer і полями змін')
        try:
            with open(a.z_failu, encoding='utf-8') as f:
                rez = onovyty_bahato(a.sklad, json.load(f), repos)
        except (OSError, ValueError) as e:
            sys.exit(f'onovyty: {e}')
        for nomer, z, poperedzh in rez:
            for p in poperedzh:
                print(f'УВАГА: № {nomer}: {p}', file=sys.stderr)
            print(f'№ {nomer}: стан «{z["stan"]}», черга «{z["cherga"]}», тестів {len(z["testy"])}')
        print(f'Оновлено знахідок: {len(rez)} → {a.sklad}')
        return 0
    if not a.nomer:
        sys.exit('onovyty: потрібен --nomer або --z-failu')
    zminy = {k: v for k, v in (('stan', a.stan), ('cherga', a.cherga), ('seriozn', a.seriozn), ('sut', a.sut),
                               ('skrypty', a.skrypt), ('testy', a.test), ('pryklad', a.pryklad),
                               ('prymitka', a.prymitka)) if v is not None}
    if a.dodaty_test:
        zminy['+testy'] = a.dodaty_test
    if not zminy:
        sys.exit('onovyty: не задано жодної зміни')
    try:
        z, poperedzh = onovyty(a.sklad, a.nomer, zminy, repos)
    except ValueError as e:
        sys.exit(f'onovyty: {e}')
    for p in poperedzh:
        print(f'УВАГА: {p}', file=sys.stderr)
    print(f'№ {a.nomer}: стан «{z["stan"]}», черга «{z["cherga"]}», тестів {len(z["testy"])} → {a.sklad}')
    return 0


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'onovyty':
        return main_onovyty(sys.argv[2:])
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--edrsr', required=True, help='клон edrsr-tool (з історією)')
    ap.add_argument('--sdi', required=True, help='клон sdi-tools (з історією)')
    ap.add_argument('--sklad', default=SKLAD)
    ap.add_argument('--out', required=True, help='основа назв: <out>.md, <out>.json')
    ap.add_argument('--bez-do', action='store_true', help='не запускати тести на базових комітах')
    ap.add_argument('--indeks', help='клон edrsr-indeks (з історією) — для тестів-скриптів процесів (1.3.0)')
    a = ap.parse_args()
    sklad = json.load(open(a.sklad, encoding='utf-8'))
    repos = {'edrsr-tool': os.path.abspath(a.edrsr), 'sdi-tools': os.path.abspath(a.sdi),
             'edrsr-indeks': os.path.abspath(a.indeks) if a.indeks else None}
    for n, d in repos.items():
        if d and not os.path.isdir(os.path.join(d, '.git')):
            sys.exit(f'{n}: {d} — не клон git')
    bazy_skladu = {'': sklad['bazy'], **sklad.get('bazy_raundiv', {})}
    # файли тестів, на які посилається матриця: (репозиторій, база) → {файл: вид}; вид — unittest чи skrypt
    potribni = {}
    for z in sklad['znakhidky'].values():
        for t in z.get('testy', []):
            repo, fail, klas = t.split(':')
            vyd = 'skrypt' if klas == 'skrypt' else 'unittest'
            kliuch = fail if vyd == 'skrypt' else os.path.basename(fail)
            potribni.setdefault((repo, z.get('baza', '')), {})[kliuch] = vyd
    pislia, do, pomylky = {}, {}, []

    def zapusk_failu(repo_dir, f, vyd, dzherelo=None):
        return zapustyty_skrypt(repo_dir, f, dzherelo) if vyd == 'skrypt' else zapustyty_testy(repo_dir, f)

    for (repo, _), faily in potribni.items():
        for f, vyd in sorted(faily.items()):
            if (repo, f) in pislia:
                continue
            if not repos.get(repo):
                pislia[(repo, f)] = None
                pomylky.append(f'після: {repo} {f} — клон {repo} не задано')
                continue
            st, err = zapusk_failu(repos[repo], f, vyd)
            pislia[(repo, f)] = st
            if st is None:
                pomylky.append(f'після: {repo} {f} — {err}')
    bazy = {}
    if not a.bez_do:
        tmp = tempfile.mkdtemp(prefix='matrytsia_')
        dodani = []
        try:
            for (repo, baza), faily in potribni.items():
                if not repos.get(repo):
                    continue
                opys_bazy = bazy_skladu.get(baza, {}).get(repo)
                if not opys_bazy:
                    pomylky.append(f'до: {repo} — у базі «{baza or "раунд 1"}» немає коміту')
                    continue
                b = opys_bazy['komit']
                kudy = os.path.join(tmp, f'{baza or "r1"}_{repo}')
                bazovyi_worktree(repos[repo], b, kudy)
                dodani.append((repo, kudy))
                bazy.setdefault(baza, {})[repo] = git(repos[repo], 'rev-parse', '--short', b)
                for f, vyd in sorted(faily.items()):
                    st, err = zapusk_failu(kudy, f, vyd, os.path.join(repos[repo], f) if vyd == 'skrypt' else None)
                    do[(baza, repo, f)] = st
                    if st is None:
                        pomylky.append(f'до: {repo} {f} ({baza or "раунд 1"}) — {err}')
        finally:
            for repo, kudy in dodani:
                subprocess.run(['git', '-C', repos[repo], 'worktree', 'remove', '--force', kudy], capture_output=True)
            shutil.rmtree(tmp, ignore_errors=True)
    holovni = {r: {'komit': git(d, 'rev-parse', '--short', 'HEAD'), 'nezakomicheno': bool(git(d, 'status', '--porcelain'))}
               for r, d in repos.items() if d}
    riadky = []
    for nomer in sorted(sklad['znakhidky'], key=int):
        z = sklad['znakhidky'][nomer]
        sk = [skrypt_info(repos, s) for s in z.get('skrypty', [])]
        testy = []
        for t in z.get('testy', []):
            repo, rest = t.split(':', 1)
            fail, _, klas = rest.partition(':')
            kl = fail if klas == 'skrypt' else os.path.basename(fail)
            ps = vidpovidni(pislia.get((repo, kl)), rest)
            ds = vidpovidni_do(do.get((z.get('baza', ''), repo, kl)), rest, ps) if not a.bez_do else {}
            testy.append({'test': t, 'pislia': ps, 'do': ds})
        n_p = sum(len(x['pislia']) for x in testy)
        ok_p = sum(s == 'ok' for x in testy for s in x['pislia'].values())
        n_d = sum(len(x['do']) for x in testy)
        ok_d = sum(s == 'ok' for x in testy for s in x['do'].values())
        kontrol = sorted(i for x in testy for i, s in x['do'].items() if s == 'ok' and x['pislia'].get(i) == 'ok')
        riadky.append({'nomer': int(nomer), **{k: z.get(k) for k in ('seriozn', 'sut', 'stan', 'cherga', 'baza', 'pryklad', 'prymitka')},
                       'skrypty': sk, 'testy': testy, 'pislia': {'testiv': n_p, 'prokhodyt': ok_p},
                       'do': None if a.bez_do else {'testiv': n_d, 'prokhodyt': ok_d}, 'kontrol': kontrol})
    rez = {'skrypt': f'audyt_matrytsia.py {VERSIIA}', 'avtor': "В'ячеслав Плескач",
           'chas': datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2))).strftime('%d.%m.%Y %H:%M'),
           'repozytorii': holovni, 'bazy_do': bazy.get('') or None,
           'bazy_raundiv_do': {k: v for k, v in bazy.items() if k} or None, 'znakhidky': riadky, 'pomylky_zapusku': pomylky}
    with open(a.out + '.json', 'w', encoding='utf-8') as f:
        json.dump(rez, f, ensure_ascii=False, indent=1)
    with open(a.out + '.md', 'w', encoding='utf-8') as f:
        f.write(markdown(rez, sklad))
    stany = {}
    for r in riadky:
        stany[r['stan']] = stany.get(r['stan'], 0) + 1
    print(f'Матриця: {len(riadky)} знахідок (' + ', '.join(f'{k} — {v}' for k, v in stany.items()) + f') → {a.out}.md, {a.out}.json')
    for p in pomylky:
        print('УВАГА: ' + p, file=sys.stderr)
    return 1 if pomylky else 0


def markdown(rez, sklad):
    r = ['# Незалежний аудит ЄДРСР · матриця «до / після»', '',
         f"Автор: В'ячеслав Плескач. Сформовано {rez['chas']} скриптом {rez['skrypt']}.", '']
    rr = ', '.join(f"{k} {v['komit']}" + (' (є незакомічені зміни)' if v['nezakomicheno'] else '') for k, v in rez['repozytorii'].items())
    r.append(f'Поточний код («після»): {rr}.')
    if rez['bazy_do'] or rez.get('bazy_raundiv_do'):
        if rez['bazy_do']:
            r.append('Код «до» (типово): ' + ', '.join(f"{k} {v} — {sklad['bazy'][k]['opys']}" for k, v in rez['bazy_do'].items())
                     + '.')
        for nazva, b in (rez.get('bazy_raundiv_do') or {}).items():
            r.append(f'Код «до» для знахідок з базою «{nazva}»: ' + ', '.join(
                f"{k} {v} — {sklad['bazy_raundiv'][nazva][k]['opys']}" for k, v in b.items()) + '.')
        r.append('Тести «до» — ті самі поточні файли тестів (і поточні тести-скрипти), запущені на цьому коді; модуль, '
                 'який там не імпортується, — помилка кожного тесту.')
    else:
        r.append('Тести «до» не запускалися (--bez-do).')
    r += ['', '| № | Серйозність | Суть | Стан | Скрипти (версія, коміт) | Тести | До | Після |', '|---|---|---|---|---|---|---|---|']
    for z in rez['znakhidky']:
        sk = '; '.join(f"{s['fail']} {s['versiia'] or '?'} ({s['komit'] or '—'}{', незакомічено' if s['nezakomicheno'] else ''})"
                       for s in z['skrypty']) or '—'
        ts = '; '.join(t['test'].split(':', 1)[1].replace('tests/', '') for t in z['testy']) or 'немає'
        if not z['testy']:
            do_, pis = '—', '—'
        else:
            p = z['pislia']
            pis = f"{p['prokhodyt']} з {p['testiv']} проходять"
            if z['do'] is None:
                do_ = 'не запускалося'
            else:
                d = z['do']
                do_ = f"{d['testiv'] - d['prokhodyt']} з {d['testiv']} не проходять" + (f" (контроль: {len(z['kontrol'])})" if z['kontrol'] else '')
                if z.get('baza'):
                    do_ += f" (база «{z['baza']}»)"
        r.append(f"| {z['nomer']} | {z['seriozn']} | {z['sut']} | {z['stan']} | {sk} | {ts} | {do_} | {pis} |")
    r += ['', '## Приклади «до / після» і примітки', '']
    for z in rez['znakhidky']:
        if z.get('pryklad') or z.get('prymitka'):
            r.append(f"- **№ {z['nomer']}.** " + ' '.join(x for x in (z.get('pryklad'), (f"Примітка: {z['prymitka']}." if z.get('prymitka') else None)) if x))
    if rez['pomylky_zapusku']:
        r += ['', '## Помилки запуску тестів', ''] + [f'- {p}' for p in rez['pomylky_zapusku']]
    r += ['', 'Контроль — тест, що проходить і до, і після (перевіряє, що виправлення не зламало звичайний випадок). '
          'Приватні сирі дані в матриці не використовуються.', '']
    return '\n'.join(r)


if __name__ == '__main__':
    sys.exit(main())
