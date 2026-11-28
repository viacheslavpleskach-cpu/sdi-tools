#!/usr/bin/env python3
"""kartka.py — картка справи для висновку попередньої перевірки: усі стартові перевірки одним запуском. Версія 1.0 (28.11.2026).

Автор: В'ячеслав Плескач. Запускає паралельно наявні скрипти sdi-tools (кроки 1а, 2, 3 скіла «vysnovok-poperednia-perevirka»)
і зводить результати в один файл. Нічого не вирішує за інспектора: це матеріал для висновку, а не висновок.

  python3 -I kartka.py --suddia "ПІБ, як у скарзі" --sud "суд, як у скарзі" [--sprava "номер справи"]
                       [--skarzhnyk "Прізвище І.Б."] [--data ДД.ММ.РРРР] [--edrsr] [--out kartka]

  --data   дата подання скарги (для навантаження й статистики; за замовчуванням — сьогодні)
  --edrsr  ще й вибірка ЄДРСР у справі (meta за роки від року з номера справи до поточного; довше)
Результат: <out>.md (для чату й для роботи) і <out>.json (статус, тривалість і повний вивід кожного кроку).

Кроки (кожен — окремий скрипт, тайм-аут 10 хв, невдалий крок не зупиняє інші):
  суддя      suddi_poshuk.py        — «Список суддів» ВККСУ, ПІБ, стать, статус (останнє рішення в ЄДРСР)
  акти       akty_poshuk.py --akt   — акти про призначення / обрання / переведення
  рух        stan_poshuk.py sprava  — рух і стан справи (з --sprava)
  розподіл   protokoly_poshuk.py    — протоколи автоматизованого розподілу у справі (з --sprava; покажчик до 08.02.2026)
  навантаж.  navantazhennia_poshuk.py --data — навантаження суду (дані ДСА)
  стабільн.  statystyka_sud.py      — стабільність рішень суду в апеляції за останній повний рік
  скаржник   vrp_vidkryti_dani.py skarzhnyk --teksty — попередні скарги скаржника, розглянуті палатами (з --skarzhnyk)
  суддя-ВРП  vrp_vidkryti_dani.py suddia — попередні скарги щодо судді
  ЄДРСР      edrsr_vybirka.py meta  — документи у справі (з --edrsr)
"""
import argparse, concurrent.futures as cf, datetime as dt, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = 600


def run(name, args, cwd):
    t0 = time.time()
    path = os.path.join(HERE, args[0])
    if not os.path.exists(path):
        return dict(крок=name, статус='немає скрипта', сек=0, вивід=f'{args[0]} не знайдено поруч із kartka.py (bash get.sh?)')
    try:
        r = subprocess.run([sys.executable, '-I', path] + args[1:], cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT)
        out = (r.stdout or '') + (('\n[stderr]\n' + r.stderr[-3000:]) if r.returncode and r.stderr else '')
        st = 'ok' if r.returncode == 0 else f'помилка (код {r.returncode})'
    except subprocess.TimeoutExpired as e:
        out, st = (e.stdout or b'').decode('utf-8', 'replace') if isinstance(e.stdout, bytes) else (e.stdout or ''), f'тайм-аут {TIMEOUT} с'
    return dict(крок=name, статус=st, сек=round(time.time() - t0, 1), вивід=out.strip())


def flags(text):
    """Попередження, які інспектор має побачити першими."""
    f = []
    for line in text.splitlines():
        if re.search(r'⚠|не знайдено|недоступн|УВАГА|застар|зупинено|звільнен', line):
            f.append(line.strip()[:220])
    return f[:8]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--suddia', required=True); ap.add_argument('--sud', required=True)
    ap.add_argument('--sprava'); ap.add_argument('--skarzhnyk'); ap.add_argument('--data')
    ap.add_argument('--edrsr', action='store_true'); ap.add_argument('--out', default='kartka')
    a = ap.parse_args()
    data = a.data or dt.date.today().strftime('%d.%m.%Y')
    rik = str(int(data[-4:]) - 1)
    prizv = a.suddia.replace('судді', '').replace('суддя', '').split()[0].strip(',')
    cwd = os.getcwd()
    jobs = [('суддя', ['suddi_poshuk.py', a.suddia, a.sud]),
            ('акти', ['akty_poshuk.py', a.suddia, '--sud', a.sud, '--akt']),
            ('навантаження', ['navantazhennia_poshuk.py', a.sud, '--data', data]),
            ('стабільність', ['statystyka_sud.py', a.sud, '--rik', rik])]
    vrp = []   # набір ВРП завантажується один раз: кроки з ним ідуть послідовно в одному потоці
    if a.skarzhnyk:
        vrp.append(('скаржник', ['vrp_vidkryti_dani.py', 'skarzhnyk', a.skarzhnyk, '--teksty']))
    vrp.append(('суддя-ВРП', ['vrp_vidkryti_dani.py', 'suddia', a.suddia, '--sud', a.sud]))
    if a.sprava:
        jobs += [('рух справи', ['stan_poshuk.py', 'sprava', a.sprava]),
                 ('розподіл', ['protokoly_poshuk.py', '--case', a.sprava, '--details'])]
    if a.edrsr and a.sprava:
        m = re.search(r'/(\d{2})(?:-\w+)?$', a.sprava.strip())
        y0 = 2000 + int(m.group(1)) if m else int(data[-4:]) - 3
        jobs.append(('ЄДРСР', ['edrsr_vybirka.py', 'meta', '--years', f'{y0}-{data[-4:]}', '--case', a.sprava, '--out', a.out + '_sprava.tsv']))
    t0 = time.time()
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        fut = [ex.submit(run, j[0], j[1], cwd) for j in jobs]
        fvrp = ex.submit(lambda: [run(j[0], j[1], cwd) for j in vrp])
        res = [f.result() for f in fut] + fvrp.result()
    order = [j[0] for j in jobs] + [j[0] for j in vrp]
    res.sort(key=lambda r: order.index(r['крок']))
    md = [f'# Картка справи: {a.suddia} — {a.sud}', '',
          f'Скарга від {data}' + (f'; справа № {a.sprava}' if a.sprava else '') + (f'; скаржник {a.skarzhnyk}' if a.skarzhnyk else ''),
          f'Складено {dt.datetime.now().strftime("%d.%m.%Y %H:%M")}, {round(time.time() - t0)} с (kartka.py 1.0). Джерела й дати даних — у виводі кожного кроку; у текст висновку їх не переносити.', '',
          '## Що перевірити насамперед', '']
    any_flag = False
    for r in res:
        fl = ([f"крок не виконано: {r['статус']}"] if r['статус'] != 'ok' else []) + flags(r['вивід'])
        for x in fl:
            md.append(f"- **{r['крок']}**: {x}"); any_flag = True
    if not any_flag:
        md.append('- попереджень немає')
    md += ['', '## Підсумок кроків', '', '| Крок | Статус | с |', '|---|---|---|']
    md += [f"| {r['крок']} | {r['статус']} | {r['сек']} |" for r in res]
    for r in res:
        out = r['вивід']
        if len(out) > 6000:
            out = out[:6000] + f'\n… (обрізано; повністю — у {a.out}.json)'
        md += ['', f"## {r['крок']}", '', '```', out or '(порожньо)', '```']
    open(a.out + '.md', 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    json.dump(dict(параметри=vars(a), кроки=res), open(a.out + '.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n'.join(md[:md.index('## Підсумок кроків') + 4 + len(res)]))
    print(f'\nФайли: {a.out}.md, {a.out}.json')


if __name__ == '__main__':
    main()
