#!/usr/bin/env python3
"""kartka.py — картка справи для висновку попередньої перевірки: усі стартові перевірки одним запуском. Версія 1.5.2 (20.12.2026).

Версія 1.5.2 (20.12.2026; аудит ЄДРСР № 28): крок «рух справи» — stan_poshuk.py sprava з --uchasnyky (з 1.12.0 учасники
справи без цього ключа не друкуються; картка — робочий документ інспектора, учасники в ній потрібні для звірки зі скаргою).

Версія 1.5.1 (20.12.2026; незалежний аудит ЄДРСР, раунд 1, № 24): якщо крок дав понад 8 попереджень, у картці —
рядок «… ще N повідомлень» замість мовчазного обрізання.

Версія 1.5 (18.12.2026): кроки vrp_vidkryti_dani.py мають власний тайм-аут 45 хв (TIMEOUT_VRP; інші кроки — 10 хв): перший
запуск завантажує набір розподілу ВРП (1,8 ГБ) і будує індекс, і за 10 хв крок знімався посеред завантаження, а наступний
починав його знову; на тайм-аут такого кроку — пояснення в картці. Разом із vrp_vidkryti_dani.py 2.2 (прибирання
незавершених завантажень, перевірка вільного місця, очікування замка з повідомленнями й межею).

Версія 1.4 (13.12.2026): інші набори ВРП (vrp_vidkryti_dani.py 2.1) — розподіл матеріалів за скаржником, суддею й обома разом з 2017 р.
(зокрема ще не розглянуті скарги; спершу найновіші), стягнення, відсторонення й звільнення судді, повідомлення про втручання; з --skarga —
розподіл і засідання палат за номером скарги. Для кроків ВРП попередження — лише «⚠» і недоступність (слово
«звільнення» в назві набору не є попередженням).
Версія 1.3.1 (13.12.2026): у шапці картки — чинна версія скрипта (раніше завжди «kartka.py 1.1»).
Версія 1.3 (13.12.2026): --data приймає ДД.ММ.РРРР, Д.М.РРРР і РРРР-ММ-ДД (раніше РРРР-ММ-ДД давало ValueError
на рядку з роком); неправильна дата — зрозуміле повідомлення до запуску кроків.

Версія 1.2 (01.12.2026): підказка, якщо бракує edrsr_vybirka.py, — get.sh з дозволеним sha256 (get.sh 2.0).

Версія 1.1 (01.12.2026): кроки, що читають і поповнюють кеш ЄДРСР (~/.cache/edrsr: «суддя» і «ЄДРСР»), виконуються
під спільним файловим замком — і в межах однієї картки, і між картками, запущеними одночасно (раніше вони разом
розпаковували той самий річний архів у x<рік>.new і падали з FileNotFoundError); на тайм-аут знімається вся група
процесів кроку, зокрема curl (раніше curl лишався працювати після тайм-ауту); у картці видно час очікування кешу.
Кеш відкритих даних ВРП безпечний для одночасних запусків з vrp_vidkryti_dani.py 1.3. 1.0 (28.11.2026) — перша версія.

Автор: В'ячеслав Плескач. Запускає паралельно наявні скрипти sdi-tools (кроки 1а, 2, 3 скіла «vysnovok-poperednia-perevirka»)
і зводить результати в один файл. Нічого не вирішує за інспектора: це матеріал для висновку, а не висновок.

  python3 -I kartka.py --suddia "ПІБ, як у скарзі" --sud "суд, як у скарзі" [--sprava "номер справи"]
                       [--skarzhnyk "Прізвище І.Б."] [--skarga "С-5256/30/7-26"] [--data ДД.ММ.РРРР] [--edrsr]
                       [--out kartka]

  --data   дата подання скарги (для навантаження й статистики; за замовчуванням — сьогодні)
  --skarga номер скарги з протоколу розподілу ВРП (розподіл і засідання палат саме за цією скаргою)
  --edrsr  ще й вибірка ЄДРСР у справі (meta за роки від року з номера справи до поточного; довше)
Результат: <out>.md (для чату й для роботи) і <out>.json (статус, тривалість і повний вивід кожного кроку).

Кроки (кожен — окремий скрипт, тайм-аут 10 хв, кроки ВРП — 45 хв, невдалий крок не зупиняє інші; «суддя» і «ЄДРСР» — по черзі, під замком кешу ЄДРСР):
  суддя      suddi_poshuk.py        — «Список суддів» ВККСУ, ПІБ, стать, статус (останнє рішення в ЄДРСР)
  акти       akty_poshuk.py --akt   — акти про призначення / обрання / переведення
  рух        stan_poshuk.py sprava  — рух і стан справи (з --sprava)
  розподіл   protokoly_poshuk.py    — протоколи автоматизованого розподілу у справі (з --sprava; покажчик protokoly-indeks з 28.04.2021, запасний — Диск)
  навантаж.  navantazhennia_poshuk.py --data — навантаження суду (дані ДСА)
  стабільн.  statystyka_sud.py      — стабільність рішень суду в апеляції за останній повний рік
  скаржник   vrp_vidkryti_dani.py skarzhnyk --teksty — попередні скарги скаржника, розглянуті палатами (з --skarzhnyk)
  суддя-ВРП  vrp_vidkryti_dani.py suddia — попередні скарги щодо судді
  скаржник щодо цього судді  vrp_vidkryti_dani.py rozpodil --skarzhnyk --suddia --sud — чи скаржився вже на цього суддю (з --skarzhnyk)
  звернення скаржника  vrp_vidkryti_dani.py rozpodil --skarzhnyk — усі розподілені звернення з 2017 р., зокрема ще не розглянуті (з --skarzhnyk)
  скарги щодо судді    vrp_vidkryti_dani.py rozpodil --suddia --sud — розподілені скарги щодо судді з 2017 р.
  стягнення  vrp_vidkryti_dani.py stiahnennia — стягнення, звільнення, відсторонення судді, повідомлення про втручання
  ця скарга  vrp_vidkryti_dani.py rozpodil --nomer і poriadok --nomer — доповідач, розподіл, засідання палат (з --skarga)
  ЄДРСР      edrsr_vybirka.py meta  — документи у справі (з --edrsr)
"""
VERSIIA = '1.5.2'
import argparse, concurrent.futures as cf, datetime as dt, fcntl, json, os, re, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = 600
TIMEOUT_VRP = 2700   # кроки vrp_vidkryti_dani.py: перший запуск завантажує набір розподілу ВРП (1,8 ГБ) і будує індекс
EDRSR_STEPS = {'суддя', 'ЄДРСР'}          # кроки, що читають і поповнюють кеш ЄДРСР
EDRSR_LOCK = os.path.expanduser('~/.cache/edrsr/.kartka.lock')
VRP_STEPS = {'скаржник щодо цього судді', 'звернення скаржника', 'скарги щодо судді', 'стягнення', 'ця скарга: розподіл', 'ця скарга: засідання'}


def run(name, args, cwd):
    path = os.path.join(HERE, args[0])
    if not os.path.exists(path):
        return dict(крок=name, статус='немає скрипта', сек=0, вивід=f'{args[0]} не знайдено поруч із kartka.py — ' + (
            'bash get.sh <дозволений sha256 edrsr.py> (у проєкті «СДІ» — п. 3 інструкції)' if args[0] == 'edrsr_vybirka.py' else 'чи повний клон sdi-tools?'))
    if name not in EDRSR_STEPS:
        return run_step(name, path, args, cwd, 0, TIMEOUT_VRP if args[0] == 'vrp_vidkryti_dani.py' else TIMEOUT)
    # Кеш ЄДРСР спільний для всіх процесів: один крок за раз, інші чекають (замок знімається й після аварії процесу)
    os.makedirs(os.path.dirname(EDRSR_LOCK), exist_ok=True)
    t0 = time.time()
    with open(EDRSR_LOCK, 'w') as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        try:
            return run_step(name, path, args, cwd, time.time() - t0, TIMEOUT)
        finally:
            fcntl.flock(lf, fcntl.LOCK_UN)


def run_step(name, path, args, cwd, wait, timeout):
    t0 = time.time()
    # окрема група процесів: на тайм-аут знімається і скрипт, і запущені ним curl / unzip
    p = subprocess.Popen([sys.executable, '-I', path] + args[1:], cwd=cwd, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        so, se = p.communicate(timeout=timeout)
        out = (so or '') + (('\n[stderr]\n' + se[-3000:]) if p.returncode and se else '')
        st = 'ok' if p.returncode == 0 else f'помилка (код {p.returncode})'
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        so, _ = p.communicate()
        out, st = so or '', f'тайм-аут {timeout} с'
        if args[0] == 'vrp_vidkryti_dani.py':
            out += ('\n⚠ Крок не встиг: імовірно, ще завантажувався набір ВРП. Незавершене завантаження прибере наступний запуск '
                    'vrp_vidkryti_dani.py; повторіть крок окремо.')
    if wait >= 1:
        out = f'(очікування кешу ЄДРСР: {round(wait)} с)\n' + out
    return dict(крок=name, статус=st, сек=round(time.time() - t0 + wait, 1), вивід=out.strip())


def flags(text, name=''):
    """Попередження, які інспектор має побачити першими. Для нових кроків ВРП — лише «⚠» і недоступність:
    у їхньому виводі «звільнення» — назва набору, а не статус судді."""
    f = []
    rx = r'⚠|недоступн|УВАГА|зупинено' if name in VRP_STEPS else r'⚠|не знайдено|недоступн|УВАГА|застар|зупинено|звільнен'
    for line in text.splitlines():
        if re.search(rx, line):
            f.append(line.strip()[:220])
    if len(f) > 8:                            # аудит ЄДРСР № 24: кількість прихованих повідомлень не губиться
        return f[:8] + [f'… ще {len(f) - 8} повідомлень цього кроку — див. повний вивід кроку']
    return f


def norm_data(s):
    """ДД.ММ.РРРР, Д.М.РРРР або РРРР-ММ-ДД → ДД.ММ.РРРР (так дату беруть інші скрипти картки)."""
    s = s.strip()
    for f in ('%d.%m.%Y', '%Y-%m-%d'):
        try:
            return dt.datetime.strptime(s, f).strftime('%d.%m.%Y')
        except ValueError:
            pass
    sys.exit(f'--data: незрозуміла дата «{s}» — ДД.ММ.РРРР або РРРР-ММ-ДД')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--suddia', required=True); ap.add_argument('--sud', required=True)
    ap.add_argument('--sprava'); ap.add_argument('--skarzhnyk'); ap.add_argument('--skarga'); ap.add_argument('--data')
    ap.add_argument('--edrsr', action='store_true'); ap.add_argument('--out', default='kartka')
    a = ap.parse_args()
    data = norm_data(a.data) if a.data else dt.date.today().strftime('%d.%m.%Y')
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
    if a.skarzhnyk:
        vrp += [('скаржник щодо цього судді', ['vrp_vidkryti_dani.py', 'rozpodil', '--skarzhnyk', a.skarzhnyk, '--suddia', a.suddia,
                                                '--sud', a.sud, '--novishi', '--limit', '40']),
                ('звернення скаржника', ['vrp_vidkryti_dani.py', 'rozpodil', '--skarzhnyk', a.skarzhnyk, '--novishi', '--limit', '40'])]
    vrp.append(('скарги щодо судді', ['vrp_vidkryti_dani.py', 'rozpodil', '--suddia', a.suddia, '--sud', a.sud, '--novishi', '--limit', '40']))
    vrp.append(('стягнення', ['vrp_vidkryti_dani.py', 'stiahnennia', a.suddia, '--sud', a.sud]))
    if a.skarga:
        vrp += [('ця скарга: розподіл', ['vrp_vidkryti_dani.py', 'rozpodil', '--nomer', a.skarga]),
                ('ця скарга: засідання', ['vrp_vidkryti_dani.py', 'poriadok', '--nomer', a.skarga])]
    if a.sprava:
        jobs += [('рух справи', ['stan_poshuk.py', 'sprava', a.sprava, '--uchasnyky']),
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
          f'Скарга' + (f' № {a.skarga}' if a.skarga else '') + f' від {data}' + (f'; справа № {a.sprava}' if a.sprava else '') + (f'; скаржник {a.skarzhnyk}' if a.skarzhnyk else ''),
          f'Складено {dt.datetime.now().strftime("%d.%m.%Y %H:%M")}, {round(time.time() - t0)} с (kartka.py {VERSIIA}). Джерела й дати даних — у виводі кожного кроку; у текст висновку їх не переносити.', '',
          '## Що перевірити насамперед', '']
    any_flag = False
    for r in res:
        fl = ([f"крок не виконано: {r['статус']}"] if r['статус'] != 'ok' else []) + flags(r['вивід'], r['крок'])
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
