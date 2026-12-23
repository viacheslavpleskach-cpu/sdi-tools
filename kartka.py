#!/usr/bin/env python3
"""kartka.py — картка справи для висновку попередньої перевірки: усі стартові перевірки одним запуском. Версія 1.7.0 (24.12.2026).

Версія 1.7.0 (24.12.2026; повний аудит 23.12.2026, № 2, 5): --sprava приймає «№ …» і «справа № …» (раніше кроки щодо справи давали 0
без попередження); крок «ЄДРСР» показує кількість документів і попередження вибірки, а 0 документів — серед «Що перевірити насамперед»
(раніше — «ok»); попередження «УВАГА» інших скриптів із потоку помилок теж видно в картці.

Версія 1.6.1 (23.12.2026; реєстр пропозицій, № 353): крок «ЄДРСР» — роки від року справи до ПОТОЧНОГО, як і було описано; раніше — до
року з --data (дати скарги), тож у справі № 580/13272/25 за скаргою від грудня 2025 року картка не показала ухвал апеляції 2026 року.

Версія 1.6.0 (22.12.2026; контрольний прогін на трьох скаргах, реєстр пропозицій СДІ): спершу суддю встановлюють за «Списком суддів»
ВККСУ (suddi_poshuk.py --bez-edrsr), і решта кроків шукає за ПІБ і судом зі списку, а не за написанням зі скарги. Раніше для «Петухова
Наталія» (за списком — Пєтухова Наталя) картка без попередження показувала 0 актів, 0 скарг щодо судді й «акт не знайдено».
Кілька кандидатів — кроки, що залежать від судді, не запускаються (нуль за чужим ПІБ нічого не доводить), код виходу 3;
для звільненого судді, якого в списку вже немає, — ключ --pib-yak-ie.
Списку немає або судді в ньому немає — пошук за написанням зі скарги з попередженням. Для наборів ВРП суд передається без області
(«Дніпровський районний суд міста Кам’янського» — так його там записано; з областю скарг щодо суддів цих судів не знаходило).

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
  --pib-yak-ie  не підставляти ПІБ зі списку ВККСУ: суддю звільнено, ПІБ узято з рішення
  --edrsr  ще й вибірка ЄДРСР у справі (meta за роки від року з номера справи до поточного; довше)
Код виходу: 0 — картку складено; 3 — суддю однозначно не встановлено, кроки щодо судді не запускалися.
Результат: <out>.md (для чату й для роботи) і <out>.json (статус, тривалість і повний вивід кожного кроку).

Кроки (кожен — окремий скрипт, тайм-аут 10 хв, кроки ВРП — 45 хв, невдалий крок не зупиняє інші; «суддя» і «ЄДРСР» — по черзі, під замком кешу ЄДРСР):
  (спершу)   suddi_poshuk.py --bez-edrsr — ПІБ і суд за списком ВККСУ для всіх кроків нижче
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
VERSIIA = '1.7.0'
import argparse, concurrent.futures as cf, datetime as dt, fcntl, json, os, re, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                  # python3 -I не додає теку скрипта
import kliuch_spravy as ks  # noqa: E402  (1.7.0: номер справи — спільна функція)
try:
    from suddi_poshuk import same_court
except ImportError:                       # без suddi_poshuk.py картка все одно працює — за написанням зі скарги
    same_court = None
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
        if p.returncode:
            out = (so or '') + (('\n[stderr]\n' + se[-3000:]) if se else '')
        else:                                 # 1.7.0: попередження успішного кроку — теж у картку
            uv = [r for r in dict.fromkeys((se or '').splitlines()) if r.startswith('УВАГА') and r not in (so or '')]
            out = (so or '') + ('\n' + '\n'.join(uv) if uv else '')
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


def pidsumok_edrsr(r, fail, sprava):
    """1.7.0: скільки документів справи дала вибірка ЄДРСР і її попередження — на початок виводу кроку."""
    if r['статус'] != 'ok':
        return r
    try:
        with open(fail + '.pidsumok.json', encoding='utf-8') as f:
            d = json.load(f)
        n, uv = int(d['dokumentiv']), [str(x) for x in d.get('poperedzhennia') or []]
    except (OSError, ValueError, KeyError, TypeError):
        return dict(r, вивід='⚠ підсумок вибірки ЄДРСР не прочитано — кількість документів невідома\n' + r['вивід'])
    ryadky = [f'Документів у справі № {sprava}: {n}'] + ([f'⚠ у ЄДРСР за номером «{sprava}» документів не знайдено — перевірити номер і роки; '
                                                          'це не доводить, що рішень немає'] if not n else [])
    return dict(r, вивід='\n'.join(ryadky + ['⚠ ' + x for x in uv if '⚠ ' + x not in r['вивід']] + [r['вивід']]).strip())


def osoba_suddi(pib, sud, cwd):
    """Суддя за «Списком суддів» ВККСУ — до решти кроків. Повертає dict: stan — «є» / «кілька» / «немає» / «без списку»,
    pib і sud — чим шукати далі, toi_samyi_sud — чи суд зі списку той самий, що в скарзі, kandydaty, vyvid."""
    o = dict(stan='без списку', pib=pib, sud=sud, toi_samyi_sud=True, kandydaty=[], vyvid='')
    path = os.path.join(HERE, 'suddi_poshuk.py')
    if not os.path.exists(path):
        return dict(o, vyvid='suddi_poshuk.py не знайдено поруч із kartka.py')
    r = run_step('особа', path, ['suddi_poshuk.py', pib, sud, '--bez-edrsr'], cwd, 0, TIMEOUT)
    o['vyvid'] = r['вивід']
    if r['статус'] != 'ok':
        return o
    m = re.search(r'^ПІБ за списком ВККСУ: (.+?) — (.+)$', r['вивід'], re.M)
    if m:
        toi = bool(same_court and same_court(sud, m[2].strip()))
        return dict(o, stan='є', pib=m[1].strip(), sud=m[2].strip(), toi_samyi_sud=toi)
    if re.search(r'^⚠ ПІБ: однозначно', r['вивід'], re.M):
        return dict(o, stan='кілька', kandydaty=[f'{a} — {b}' for a, b in re.findall(r'^- (.+?) — (.+?) \(стать', r['вивід'], re.M)])
    if re.search(r'^⚠ ПІБ: .* не знайдено', r['вивід'], re.M):
        return dict(o, stan='немає')
    return o


def bez_oblasti(sud):
    """Назва суду без області наприкінці: у наборах ВРП районні суди міст записано без неї. «Господарський суд
    Миколаївської області» лишається повністю — без області це вже не назва суду."""
    k = re.sub(r"\s+[А-ЯІЇЄҐ][\w'’ʼ-]+ої\s+(?:області|обл\.?)\s*$", '', sud)
    return k if len(k.split()) > 2 else sud


def run_nazvy(name, sproby, cwd):
    """Крок довідника про суд: назви — від офіційної до написаної в скарзі, до першого вдалого виклику."""
    for args in sproby:
        r = run(name, args, cwd)
        if r['статус'] == 'ok':
            break
    return r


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
    ap.add_argument('--pib-yak-ie', action='store_true', help='шукати за написанням --suddia, не за списком ВККСУ')
    ap.add_argument('--edrsr', action='store_true'); ap.add_argument('--out', default='kartka')
    a = ap.parse_args()
    if a.sprava:
        nomery, _ = ks.nomery_zapytu(a.sprava)
        if len(nomery) != 1:
            sys.exit(f'--sprava «{a.sprava}»: потрібен один номер справи, напр. 000/12345/24-к (на кожну справу — окрема картка).')
        a.sprava = nomery[0]
    data = norm_data(a.data) if a.data else dt.date.today().strftime('%d.%m.%Y')
    rik = str(int(data[-4:]) - 1)
    cwd = os.getcwd()
    t0 = time.time()
    o = (dict(stan='як є', pib=a.suddia, sud=a.sud, toi_samyi_sud=True, kandydaty=[], vyvid='') if a.pib_yak_ie
         else osoba_suddi(a.suddia, a.sud, cwd))
    pib, sud = o['pib'], o['sud']
    osoba = []                                 # рядки для «Що перевірити насамперед»
    if o['stan'] == 'є' and pib != a.suddia.strip():
        osoba.append(f'⚠ у скарзі «{a.suddia}» — усі кроки щодо судді шукали за списком ВККСУ: «{pib}»')
    if o['stan'] == 'є' and not o['toi_samyi_sud']:
        osoba.append(f'⚠ суд за списком — «{sud}», у скарзі — «{a.sud}»: у наборах ВРП шукали за ПІБ у всіх судах, перевірте тезок; '
                     'навантаження й стабільність — суду зі скарги')
    if o['stan'] == 'кілька':
        osoba.append('⚠ суддю однозначно не встановлено — акти, скарги щодо судді й стягнення НЕ шукалися. Кандидати: '
                     + ('; '.join(o['kandydaty']) or 'див. крок «суддя»') + '. Уточніть ПІБ за рішеннями у справі й повторіть запуск; якщо ПІБ правильне, а судді в списку немає (звільнено), — з --pib-yak-ie')
    prychyna = {'немає': 'судді немає в списку ВККСУ', 'без списку': 'список ВККСУ не отримано',
                'як є': 'ПІБ зі списком ВККСУ не звірялося (--pib-yak-ie)'}.get(o['stan'])
    if prychyna:
        osoba.append(f'⚠ {prychyna} — усі кроки шукали за написанням «{a.suddia}»: порожній результат нічого не доводить')
    ye_suddia = o['stan'] != 'кілька'
    # суд для наборів ВРП: офіційна назва без області; якщо суд інший, ніж у скарзі (відрядження, переведення), — без фільтра
    sud_vrp = ['--sud', bez_oblasti(sud)] if o['toi_samyi_sud'] else []
    sudy = list(dict.fromkeys([sud, bez_oblasti(sud), a.sud])) if o['toi_samyi_sud'] else [a.sud]
    jobs = [('суддя', ['suddi_poshuk.py', a.suddia, a.sud])]
    if ye_suddia:
        jobs.append(('акти', ['akty_poshuk.py', pib, '--sud', sud, '--akt']))
    jobs += [('навантаження', [['navantazhennia_poshuk.py', s, '--data', data] for s in sudy]),
             ('стабільність', [['statystyka_sud.py', s, '--rik', rik] for s in sudy])]
    vrp = []   # набір ВРП завантажується один раз: кроки з ним ідуть послідовно в одному потоці
    if a.skarzhnyk:
        vrp.append(('скаржник', ['vrp_vidkryti_dani.py', 'skarzhnyk', a.skarzhnyk, '--teksty']))
    if ye_suddia:
        vrp.append(('суддя-ВРП', ['vrp_vidkryti_dani.py', 'suddia', pib] + sud_vrp))
    if a.skarzhnyk:
        if ye_suddia:
            vrp.append(('скаржник щодо цього судді', ['vrp_vidkryti_dani.py', 'rozpodil', '--skarzhnyk', a.skarzhnyk, '--suddia', pib]
                        + sud_vrp + ['--novishi', '--limit', '40']))
        vrp.append(('звернення скаржника', ['vrp_vidkryti_dani.py', 'rozpodil', '--skarzhnyk', a.skarzhnyk, '--novishi', '--limit', '40']))
    if ye_suddia:
        vrp.append(('скарги щодо судді', ['vrp_vidkryti_dani.py', 'rozpodil', '--suddia', pib] + sud_vrp + ['--novishi', '--limit', '40']))
        vrp.append(('стягнення', ['vrp_vidkryti_dani.py', 'stiahnennia', pib] + sud_vrp))
    if a.skarga:
        vrp += [('ця скарга: розподіл', ['vrp_vidkryti_dani.py', 'rozpodil', '--nomer', a.skarga]),
                ('ця скарга: засідання', ['vrp_vidkryti_dani.py', 'poriadok', '--nomer', a.skarga])]
    if a.sprava:
        jobs += [('рух справи', ['stan_poshuk.py', 'sprava', a.sprava, '--uchasnyky']),
                 ('розподіл', ['protokoly_poshuk.py', '--case', a.sprava, '--details'])]
    if a.edrsr and a.sprava:
        m = re.search(r'/(\d{2})(?:-\w+)?$', a.sprava.strip())
        potochnyi = dt.date.today().year       # не рік скарги: рішення вищої інстанції часто пізніші за скаргу
        y0 = 2000 + int(m.group(1)) if m else int(data[-4:]) - 3
        jobs.append(('ЄДРСР', ['edrsr_vybirka.py', 'meta', '--years', f'{min(y0, potochnyi)}-{potochnyi}', '--case', a.sprava, '--out', a.out + '_sprava.tsv']))
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        fut = [ex.submit(run_nazvy if isinstance(j[1][0], list) else run, j[0], j[1], cwd) for j in jobs]
        fvrp = ex.submit(lambda: [run(j[0], j[1], cwd) for j in vrp])
        res = [f.result() for f in fut] + fvrp.result()
    res = [pidsumok_edrsr(r, os.path.join(cwd, a.out + '_sprava.tsv'), a.sprava) if r['крок'] == 'ЄДРСР' else r for r in res]
    order = [j[0] for j in jobs] + [j[0] for j in vrp]
    res.sort(key=lambda r: order.index(r['крок']))
    md = [f'# Картка справи: {pib} — {sud}', '',
          f'Скарга' + (f' № {a.skarga}' if a.skarga else '') + f' від {data}' + (f'; справа № {a.sprava}' if a.sprava else '') + (f'; скаржник {a.skarzhnyk}' if a.skarzhnyk else ''),
          f'Складено {dt.datetime.now().strftime("%d.%m.%Y %H:%M")}, {round(time.time() - t0)} с (kartka.py {VERSIIA}). Джерела й дати даних — у виводі кожного кроку; у текст висновку їх не переносити.', '',
          '## Що перевірити насамперед', '']
    md += [f'- **особа судді**: {x}' for x in osoba]
    any_flag = bool(osoba)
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
    with open(a.out + '.md', 'w', encoding='utf-8') as f:
        f.write('\n'.join(md) + '\n')
    with open(a.out + '.json', 'w', encoding='utf-8') as f:
        json.dump(dict(параметри=vars(a), особа=o, кроки=res), f, ensure_ascii=False, indent=1)
    print('\n'.join(md[:md.index('## Підсумок кроків') + 4 + len(res)]))
    print(f'\nФайли: {a.out}.md, {a.out}.json')
    return 0 if ye_suddia else 3


if __name__ == '__main__':
    sys.exit(main())
