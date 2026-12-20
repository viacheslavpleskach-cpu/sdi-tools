#!/usr/bin/env python3
"""Матриця «до / після» незалежного аудиту ЄДРСР для наступної рецензії: усі 32 знахідки раунду 1 — стан, скрипти
з версіями й комітами, регресійні тести і їхній результат на коді до виправлень і на поточному коді.

Автор: В'ячеслав Плескач. Версія 1.0.0 (20.12.2026; рецензія раунду 2, розд. 5, п. 4: «матриця всіх 32 номерів із
версією, комітом, тестом та результатом; для № 1–6, 11, 14–16, 18 — порівнювані приклади до і після»).

Склад — audyt_edrsr_matrytsia.json поруч (знахідки, стан, скрипти, тести, приклади, базові коміти «до»). Скрипт:
  1) для кожного скрипта — версія (VERSION / VERSIIA чи «Версія X.Y» у шапці) і останній коміт, що його змінив
     (незакомічені зміни позначаються);
  2) «після» — тести з поточних клонів; «до» — ті самі (поточні) файли тестів, запущені на базовому коміті репозиторію
     (тимчасовий git worktree; тека tests/ — поточна, код — базовий); тест, що проходить і до, і після, — «контроль»;
  3) результат — <out>.md (таблиця для рецензента) і <out>.json (машинозчитувано).
Персональних даних не містить: лише назви тестів, версії й коміти.

Запуск (з іншої теки, клони edrsr-tool і sdi-tools — повні, з історією):
  python3 -I /home/claude/sdi-tools/audyt_matrytsia.py --edrsr /home/claude/edrsr-tool --sdi /home/claude/sdi-tools --out matrytsia
  … --bez-do      лише «після» (швидше; базові коміти не потрібні)
Залежності тестів — як у самих репозиторіях (duckdb, openpyxl, pypdf, striprtf).
"""
import argparse, datetime, json, os, re, shutil, subprocess, sys, tempfile

VERSIIA = '1.0.0'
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
for t, _ in r.failures:
    stan[t.id()] = 'fail'
for t in r.unexpectedSuccesses:
    stan[t.id()] = 'fail'
for t, _ in r.errors:
    stan[t.id()] = 'error'
for t, _ in r.skipped:
    stan[t.id()] = 'skip'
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
    d = repos[repo]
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


def vidpovidni(stany, test_ref):
    """«tests/test_x.py:Klas[.test]» → {id: стан} тестів, що належать до посилання."""
    fail, _, chastyna = test_ref.partition(':')
    modul = os.path.splitext(os.path.basename(fail))[0]
    pref = f'{modul}.{chastyna}' if chastyna else modul
    return {i: s for i, s in (stany or {}).items() if i == pref or i.startswith(pref + '.')}


def bazovyi_worktree(repo_dir, komit, kudy):
    r = subprocess.run(['git', '-C', repo_dir, 'worktree', 'add', '--detach', '-f', kudy, komit], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f'git worktree {komit}: {r.stderr.strip()[:200]}')
    shutil.rmtree(os.path.join(kudy, 'tests'), ignore_errors=True)
    shutil.copytree(os.path.join(repo_dir, 'tests'), os.path.join(kudy, 'tests'),
                    ignore=shutil.ignore_patterns('__pycache__'))


def pidsumok(stany):
    n = len(stany)
    ok = sum(s == 'ok' for s in stany.values())
    return n, ok


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--edrsr', required=True, help='клон edrsr-tool (з історією)')
    ap.add_argument('--sdi', required=True, help='клон sdi-tools (з історією)')
    ap.add_argument('--sklad', default=SKLAD)
    ap.add_argument('--out', required=True, help='основа назв: <out>.md, <out>.json')
    ap.add_argument('--bez-do', action='store_true', help='не запускати тести на базових комітах')
    a = ap.parse_args()
    sklad = json.load(open(a.sklad, encoding='utf-8'))
    repos = {'edrsr-tool': os.path.abspath(a.edrsr), 'sdi-tools': os.path.abspath(a.sdi)}
    for n, d in repos.items():
        if not os.path.isdir(os.path.join(d, '.git')):
            sys.exit(f'{n}: {d} — не клон git')
    # файли тестів, на які посилається матриця
    potribni = {}
    for z in sklad['znakhidky'].values():
        for t in z.get('testy', []):
            repo, fail = t.split(':')[:2]
            potribni.setdefault(repo, set()).add(os.path.basename(fail))
    pislia, do, pomylky = {}, {}, []
    for repo, faily in potribni.items():
        for f in sorted(faily):
            st, err = zapustyty_testy(repos[repo], f)
            pislia[(repo, f)] = st
            if st is None:
                pomylky.append(f'після: {repo} {f} — {err}')
    bazy = {}
    if not a.bez_do:
        tmp = tempfile.mkdtemp(prefix='matrytsia_')
        try:
            for repo, faily in potribni.items():
                b = sklad['bazy'][repo]['komit']
                kudy = os.path.join(tmp, repo)
                bazovyi_worktree(repos[repo], b, kudy)
                bazy[repo] = git(repos[repo], 'rev-parse', '--short', b)
                for f in sorted(faily):
                    st, err = zapustyty_testy(kudy, f)
                    do[(repo, f)] = st
                    if st is None:
                        pomylky.append(f'до: {repo} {f} — {err}')
        finally:
            for repo in potribni:
                subprocess.run(['git', '-C', repos[repo], 'worktree', 'remove', '--force', os.path.join(tmp, repo)],
                               capture_output=True)
            shutil.rmtree(tmp, ignore_errors=True)
    holovni = {r: {'komit': git(d, 'rev-parse', '--short', 'HEAD'), 'nezakomicheno': bool(git(d, 'status', '--porcelain'))}
               for r, d in repos.items()}
    riadky = []
    for nomer in sorted(sklad['znakhidky'], key=int):
        z = sklad['znakhidky'][nomer]
        sk = [skrypt_info(repos, s) for s in z.get('skrypty', [])]
        testy = []
        for t in z.get('testy', []):
            repo, rest = t.split(':', 1)
            fail = rest.split(':', 1)[0]
            ps = vidpovidni(pislia.get((repo, os.path.basename(fail))), rest)
            ds = vidpovidni(do.get((repo, os.path.basename(fail))), rest) if not a.bez_do else {}
            testy.append({'test': t, 'pislia': ps, 'do': ds})
        n_p = sum(len(x['pislia']) for x in testy)
        ok_p = sum(s == 'ok' for x in testy for s in x['pislia'].values())
        n_d = sum(len(x['do']) for x in testy)
        ok_d = sum(s == 'ok' for x in testy for s in x['do'].values())
        kontrol = sorted(i for x in testy for i, s in x['do'].items() if s == 'ok' and x['pislia'].get(i) == 'ok')
        riadky.append({'nomer': int(nomer), **{k: z.get(k) for k in ('seriozn', 'sut', 'stan', 'cherga', 'pryklad', 'prymitka')},
                       'skrypty': sk, 'testy': testy, 'pislia': {'testiv': n_p, 'prokhodyt': ok_p},
                       'do': None if a.bez_do else {'testiv': n_d, 'prokhodyt': ok_d}, 'kontrol': kontrol})
    rez = {'skrypt': f'audyt_matrytsia.py {VERSIIA}', 'avtor': "В'ячеслав Плескач",
           'chas': datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2))).strftime('%d.%m.%Y %H:%M'),
           'repozytorii': holovni, 'bazy_do': bazy or None, 'znakhidky': riadky, 'pomylky_zapusku': pomylky}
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
    if rez['bazy_do']:
        r.append('Код «до»: ' + ', '.join(f"{k} {v} — {sklad['bazy'][k]['opys']}" for k, v in rez['bazy_do'].items())
                 + '. Тести «до» — ті самі поточні файли тестів, запущені на цьому коді.')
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
