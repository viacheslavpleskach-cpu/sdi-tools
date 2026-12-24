#!/usr/bin/env python3
"""Пошук у покажчику протоколів автоматизованого розподілу (сайт ДСА, з 28.04.2021; запасний — Диск, 16.11.2023–08.02.2026).

Версія 2.8.0 (24.12.2026; повний аудит 23.12.2026, № 2, 5, 6): справа без протоколів без --out — «Протоколів не знайдено» і код 0 (раніше
ValueError, і в картці справи крок «розподіл» мав статус «помилка»); --case приймає «№ …», «справа № …» і «;», про номери без протоколів —
попередження; --court із кодом, якого в покажчику немає (напр. «757» — початок номера справи), або не тим судом — попередження;
переставлені --from і --to повертаються на місце. Порівняння осіб перенесено в kliuch_spravy.py 1.5.0 без змін.
Версія 2.7.6 (23.12.2026; реєстр пропозицій № 344): --judge і --uchasnyk — подвійне прізвище в протоколі з пробілами біля дефіса
(«Ватажок - Сташинська») знаходиться за звичайним записом (раніше — 0 протоколів); підготовка ПІБ — kliuch_spravy.pidhotuvaty_pib.
Версія 2.7.5 (22.12.2026; реєстр пропозицій № 334): --case-file — розбір файла спільний з edrsr.py (kliuch_spravy.nomery_z_tekstu):
перелік через кому, колонки «номер справи», sprava, регістр заголовка, «справа № …»; таблиця без колонки номера — зупинка, як і раніше.
Версія 2.7.4 (22.12.2026): --case-file — номери в одному рядку через пробіл чи «;» і номери в лапках знаходяться (раніше —
0 протоколів: рядок читався як один номер).
Версія 2.7.3 (22.12.2026; штучні вади, mutatsii.py): --storona — апостроф будь-який («Дем'яненко» знаходить і «Дем’яненко»,
«Дем`яненко», «Дем"яненко», «Демьяненко»; раніше за 2026 рік — 1 041 протокол з 1 378 без попередження), лапки навколо слова не
враховуються, запит без жодного слова — помилка (раніше — усі протоколи); запасний покажчик Диска: --case з переліком справ різних
років (і --case-file) — усі справи (раніше рік останньої відкидав файли попередніх років), шаблони з % у переліку — кожен окремо;
номер справи з «_» — помилка (раніше фільтр за справою мовчки не застосовувався).
Версія 2.7.1 (22.12.2026): опис покажчика (meta.json) зі значеннями не того типу — зупинка «опис
покажчика непридатний», а не traceback; файл запасного покажчика без запису суми перевіряється повністю — обрізаний gzip
завантажується знову.
Версія 2.7.2 (22.12.2026; аудит ЄДРСР, № 84): застарілі версії відсіваються після фільтра запиту — результат той самий, пам'яті
потрібно менше (перелік справ різних судів її вичерпував).
Автор: В'ячеслав Плескач. Версія 2.7.0 (22.12.2026; аудит ЄДРСР, № 79): протокол — це суд + doc_dbid + doc_id (кілька судів
мають спільну базу з однаковими номерами документів); роки покажчика, зібрані до protokoly_indeks.py 1.7, — у межах перевірки.
--case-file — номери справ із файла. Версія 2.6.0 (21.12.2026): --judge порівнює ОСОБУ, а не рядок: будь-який запис ПІБ («Вигадько С. В.»,
«Вигадько Сергій Володимирович», «Сергій Володимирович Вигадько») дає той самий результат (раніше «Вигадько С. В.» давало 0 без
попередження), і лише за reporting_judge — суддею, якого визначив САМЕ ЦЕЙ протокол; рівень збігу — колонка judge_zbig.
Протоколи, де суддю названо доповідачем лише в складі на час публікації (judges_field; протокол обрав іншого чи нікого), —
кількістю в межах перевірки, з --usi-polia — у виводі з позначкою. Лише прізвище — попередження з переліком осіб; нічого
не знайдено — перелік подібних прізвищ. Апостроф у прізвищі — будь-який (і для --uchasnyk). Версія 2.5.1 (21.12.2026): ПІБ «Ім'я По батькові Прізвище» і «Ім'я ПРІЗВИЩЕ» — і в запиті
--judge (раніше «Сергій Володимирович Вигадько» шукало «сергій»), і в полі складу (--uchasnyk у 4 судах не впізнавав суддю
«Анжеліка БАБИЧ»); порядок слів — kliuch_spravy.py 1.2.0. Версія 2.5.0 (21.12.2026; аудит ЄДРСР, рецензія R4): № 57 (патч аудитора) — за міжрічного конфлікту
застаріла версія протоколу відкидається за таблицями konflikty_mizhrichni_РРРР усіх охоплених років ДО фільтрів запиту:
запит попереднього номера справи чи суду більше не повертає стару версію (раніше нову версію відсіював фільтр, а стара
лишалася); кількість рядків таблиці має збігатися з описом року, інакше — зупинка. № 45 (залишок) — номери сумнівних
протоколів у <out>.pidsumok.json: sumnivni.uchasnyk_zbig і sumnivni.storona_zbig (doc_dbid, doc_id, case_number, позначка;
до 500 записів кожного виду і загальна кількість), а не лише кількість у попередженні. Версія 2.4.1 (21.12.2026): код суду в --court і у виборі груп покажчика — спільний
kliuch_spravy.kod_sudu (раніше три окремі формули; код «0» у переліку груп ставав порожнім). Версія 2.4.0 (21.12.2026; аудит ЄДРСР, рецензія раунду 3, № 47): протокол, повторно
опублікований у пізнішому році з іншим вмістом (міжрічний конфлікт, protokoly_indeks.py 1.6), є в покажчиках обох років —
у виводі лише пізніша версія; роки, звірені без суми вмісту, — «міжрічні конфлікти не перевірено» в межах перевірки.
Версія 2.3.1 (21.12.2026; аудит ЄДРСР, рецензія раунду 3, № 45): попередження про неповний
збіг особи (--uchasnyk) і про слова --storona в різних учасників — у межах перевірки (MEZHI), а не лише у виводі. Версія 2.3.0 (20.12.2026; незалежний аудит ЄДРСР, № 10 і 23): --case — ключ справи версії 2 — спільний kliuch_spravy.py (будь-яке тире — «-»; незалежний аудит ЄДРСР № 10), з
літерами-двійниками (латинська «b» у запиті — кирилична «в» у покажчику); роки покажчика, зібрані до protokoly_indeks.py
1.5, — шарди обох ключів, фільтр — і за збереженим k, і за ключем 2 з case_number; запасний Диск — та сама формула в SQL.
date_any — ОДНА формула для фільтра, виводу й сортування в обох шляхах і у файлі учасників (--storona): розподіл →
внесення → створення документа, порожній рядок = немає дати (раніше файл учасників брав іншу формулу, і протокол з
порожніми датами розподілу й внесення випадав з фільтра за датою). Конфлікти версій протоколів — з опису року
(konflikty_versii); роки без обліку — «не перевірено» в межах перевірки. Версія 2.2.0 (20.12.2026; незалежний аудит ЄДРСР, № 26): кеш і межі перевірки — через
kesh_perevirka.py. Файл релізу покажчика: розмір і SHA-256 (digest, який повідомляє GitHub) звіряються після
завантаження, формат parquet — на початку й у кінці; заміна — лише після перевірки тимчасового файла. Повторне
використання — лише якщо запис версії поруч із файлом (тег, ID і digest файла релізу) збігається з поточним переліком
файлів релізу; раніше досить було наявності файла. Кеш без запису версії: з digest — звіряється SHA-256 (збіг —
приймається без завантаження), без digest — завантажується наново (рівний розмір не доводить тотожності). Перелік
файлів релізу не отримано (gh, мережа) — кешований файл використовується з позначкою «версія невідома». Непридатний
meta.json (і в PROTOKOLY_META) — окрема причина «опис непридатний», а не «покажчик недоступний»; перехід на Диск — з
поясненням. Запасний покажчик Диска: gzip перевіряється повністю після завантаження; Диск версії не повідомляє, тож
кеш — завжди «версія невідома» (покажчик заморожено 16.11.2023–08.02.2026). У кінці — блок «МЕЖІ ПЕРЕВІРКИ» (дні
публікації покажчика, відомі прогалини, роки, стан файлів кешу), з --out — <out>.pidsumok.json (mezhi_perevirky).
Версія 2.1.0 (20.12.2026; незалежний аудит ЄДРСР, № 8): --uchasnyk розбирає поле складу
(judges_field) на пари «роль — особа» і зіставляє ВСІ компоненти запиту з ОДНІЄЮ особою: прізвище — однакове, ім'я й
по батькові (чи ініціали) — без суперечності. Раніше довгі слова запиту об'єднувалися через «або», тож «Коваль Іван
Петрович» знаходив будь-якого суддю з прізвищем Коваль (і навіть особу на ім'я Іван). Колонка uchasnyk_zbig: «точний»,
«скорочений» (повне ПІБ проти ініціалів), «неповний — перевірити» (лише прізвище чи частина ініціалів),
«невідомий формат — перевірити» (поле не розібрано на ролі, але прізвище в ньому є); суперечливі ініціали
(«Коваль О.П.» на запит «Коваль І.П.») не видаються. Роль із «доповідач» (зокрема «Головуючий суддя (суддя-доповідач)»)
— доповідач: такий протокол відсікається, лише якщо доповідач збігається точно чи скорочено; неповний збіг із
доповідачем — у колонці. Порожній після очищення запит — помилка. --storona: колонка storona_zbig — «в одному учаснику»
або «слова в різних учасниках — перевірити» (раніше слова могли належати різним особам: «Коваль Олена, Петренко Іван»
на запит «Коваль Іван»).
Версія 2.0 (13.12.2026): основний покажчик — приватний GitHub-репозиторій
viacheslavpleskach-cpu/protokoly-indeks (збирач protokoly_indeks.py, раз на два дні; протоколи з 28.04.2021 до останнього
обробленого дня публікації, звіт про розподіл zvit_*, учасники справи uchasnyky); читання — через gh (у чаті Claude —
після add_repo, читання). Нове: --storona (пошук за учасником справи), --dzherelo auto|indeks|dysk; покажчик на Диску —
запасний шлях, якщо protokoly-indeks недоступний. Ключ справи — без усіх пробільних символів (як edrsr.py 3.11+).
Версія 1.7 (12.12.2026): --uchasnyk — протоколи, де суддя --judge є членом колегії
(головуючим чи суддею-учасником), але не доповідачем (рішення таких справ у ЄДРСР записані на доповідача; далі —
edrsr_vybirka.py meta --case-file <out.tsv> --court <код>). Версія 1.6 (08.12.2026): завантаження файлів покажчика — під блокуванням (fcntl.flock на
<файл>.lock) і в тимчасовий файл з PID процесу; раніше кілька одночасних запусків (напр. kartka.py для кількох скарг)
писали в один «.part», і всі, крім першого, падали з FileNotFoundError. Версія 1.5 (01.12.2026): пакети не встановлюються самим скриптом — за відсутності пакета скрипт зупиняється й називає команду встановлення (залежності — явним кроком: bash get.sh). Версія 1.4 (27.11.2026): повідомлення про межі покажчика вказує, що протоколи з 28.04.2021 до
16.11.2023 і після 08.02.2026 є на сайті ДСА (protokoly_portal.py). Версія 1.3 (26.11.2026): межі покажчика (до 08.02.2026) виводяться щоразу, коли проміжок пошуку не закінчується
до 08.02.2026 (зокрема --case без дат): раніше за знайденими протоколами мовчки не було видно, що пізніші не перевірено.
Версія 1.2 (25.11.2026): дати — РРРР-ММ-ДД або ДД.ММ.РРРР; для номера справи з роком
(«…/25») файли ранніх років не завантажуються; завантажений файл перевіряється; межі покажчика і обрізання виводу —
у результаті. УВАГА: у покажчику поле excluded_judges обірване на першому судді, причина виключення якого містить
«[Примітки: …]» (і excluded_count занижений) — для таких протоколів звіряйте з protokoly_portal.py 2.1.
Версія 1.1 (14.11.2026): номер справи порівнюється без пробілів, регістру й кінцевого
суфікса (-к, -ц, -а), як у edrsr_vybirka.py і stan_poshuk.py.

До 2.0 файли покажчика лежали лише на Google Диску (тека https://drive.google.com/drive/folders/1EWOTy7D5kjT3nu2md0p9jEpWQX7aVscx,
доступ за посиланням); скрипт сам завантажує потрібні роки (рік = рік ПУБЛІКАЦІЇ протоколу) і кешує їх.

Приклади:
  python3 protokoly_poshuk.py --case "757/30191/25-к"                     # усі протоколи у справі
  python3 protokoly_poshuk.py --case "757/30191/25-к" --details           # + склад, виключені судді з причинами
  python3 protokoly_poshuk.py --court 2606 --judge "Вигадько" --from 2025-06-01 --to 2025-06-30 --out suddia.tsv
  python3 protokoly_poshuk.py --court 2606 --type "повторного" --years 2024-2025 --out povtorni.tsv

Фільтри (поєднуються через І): --case (номер справи або шаблон із %), --court (код ЄДРСР, 3 чи 4 цифри),
--judge (суддя-доповідач, якого визначив протокол: ПІБ у будь-якому записі або лише прізвище; прізвище — повністю),
--type (частина виду протоколу), --from/--to (дата розподілу або внесення, РРРР-ММ-ДД), --years (роки файлів).
Без --out друкує результат на екран (до 200 рядків).
"""
import argparse, csv, datetime, fcntl, json, os, re, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kesh_perevirka as kp  # noqa: E402  (2.2.0, аудит ЄДРСР № 26)
import kliuch_spravy as ks  # noqa: E402  (2.3.0, аудит ЄДРСР № 10)

VERSIIA = '2.8.0'
MEZHI = kp.Mezhi('protokoly_poshuk.py', VERSIIA)
SUMNIVNI = {}                                       # 2.5.0 (№ 45): {колонка позначки: номери сумнівних протоколів}
PROGALYNY = ('немає даних за 20–21.11.2021 і 14–16.01.2022; архіви днів публікації 27.08.2026 і 05.11.2026 сайт ДСА '
             'не віддає (404), на data.gov.ua їх немає')

POKRYTTIA = ('Покажчик охоплює протоколи, опубліковані 16.11.2023–08.02.2026; ранніші (з 28.04.2021) і пізніші '
             '(ДСА дозавантажує період після 08.02.2026, зі звітом про розподіл) — protokoly_portal.py.')

FILES = {  # рік: (core, det) — ID файлів на Диску
    2022: ('1b9pJfmypXpiMrAKTVIeZeUwveV2-vqMb', '18_6XnPDXJDmvOeZJ9Zcdruiyhya6pW-N'),
    2023: ('1sQz0BmfvfkrTfAAZp90ot1cH5fAnxAjD', '1VSmTWfslPF06YeoscQqRLHqceHl3OSLN'),
    2024: ('1I9XZYp1f0L45Ukk48Si9SQXiIyI_EW7M', '1tLHwztGQuLGL2reGYiYnov7JPDfCkhKq'),
    2025: ('1ERezgVoZXmkpLeeyUefPdd1K53rF14vx', '1SvH1Z4AU_KM6tF4lDi7Dt5ZXFTMPdoHs'),
    2026: ('1Tm3fJdwG6pJd37nQADF3KDIwgDDLtruv', '1Iq7eJlxJpbt-ZO9MxqrLon8MZXzF0lBC'),
}
COURTS_ID = '1GM-aLV9a1pIJ5zTmFht-BdDn5c7tMY8A'  # sudy_kody.csv


def need(mod):
    try:
        return __import__(mod)
    except ImportError:
        sys.exit(f'Немає пакета «{mod}». Встановіть залежності окремою командою: bash get.sh (або python3 -m pip install -q --break-system-packages {mod})')


def fetch(fid, path):
    """Файл запасного покажчика з Диска. 2.2.0: формат перевіряється (повністю — після завантаження), заміна — після
    перевірки; Диск версії не повідомляє — кеш завжди «версія невідома» (покажчик заморожено)."""
    prychyna_nev = 'Диск не повідомляє версії файла; запасний покажчик заморожено (16.11.2023–08.02.2026)'
    stan, info, prob = kp.stan_keshu(path, 'gzip', None)
    if stan == kp.NEVIDOMA and not (info or {}).get('sha256'):   # 2.7.1: запису з сумою немає — файл міг обрізатися: перевірити весь
        prob = kp.perevir_format(path, 'gzip', povno=True)
        if prob:
            stan = 'пошкоджений'
        else:
            kp._zapysaty_versiiu(path, {'versiia': None, 'dzherelo': f'Диск {fid}', 'sha256': kp.sha256(path),
                                        'rozmir': os.path.getsize(path), 'zavantazheno': None, 'vyd': 'gzip',
                                        'skrypt': f'protokoly_poshuk.py {VERSIIA} (перевірено наявний файл)'})
    if stan not in ('немає', 'пошкоджений'):
        MEZHI.fail(path, kp.NEVIDOMA, f'Диск {fid}', None, prychyna_nev)
        return path
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path + '.lock', 'w') as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)        # інший процес уже завантажує цей файл — чекаємо на нього
        try:
            if kp.stan_keshu(path, 'gzip', None)[0] not in ('немає', 'пошкоджений') and \
                    kp.perevir_format(path, 'gzip', povno=stan == 'пошкоджений') is None:   # завантажив процес, на який чекали
                MEZHI.fail(path, kp.NEVIDOMA, f'Диск {fid}', None, prychyna_nev)
                return path
            if stan == 'пошкоджений':
                MEZHI.uvaga(f'{os.path.basename(path)} у кеші непридатний ({prob}) — завантажую наново')
            t = time.time()
            part = f'{path}.{os.getpid()}.part'   # власний тимчасовий файл кожного процесу
            rc = subprocess.run(['curl', '-sS', '-L', '-f', '--retry', '3', '-m', '1800', '-o', part,
                                 f'https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t']).returncode
            try:
                if rc:
                    raise kp.PomylkaKeshu(f'curl з кодом {rc}')
                kp.pryiniaty(part, path, 'gzip', dzherelo=f'Диск {fid}', skrypt=f'protokoly_poshuk.py {VERSIIA}')
            except kp.PomylkaKeshu as e:
                if os.path.exists(part):
                    os.remove(part)
                sys.exit(f'Не вдалося завантажити {os.path.basename(path)} з Диска (id {fid}): {e} — мережа, закритий '
                         'доступ за посиланням або ліміт завантажень.')
            print(f'  завантажено {os.path.basename(path)} за {time.time() - t:.0f} с', file=sys.stderr)
            MEZHI.fail(path, kp.NEVIDOMA, f'Диск {fid}', None, prychyna_nev)
        finally:
            fcntl.flock(lf, fcntl.LOCK_UN)
    return path


def case_key(s):                       # 2.3.0 (аудит № 10): ключ версії 2 — kliuch_spravy.py
    return ks.kliuch(s)


def iso(s, name):
    for f in ('%Y-%m-%d', '%d.%m.%Y'):
        try:
            return datetime.datetime.strptime(s.strip(), f).date().isoformat()
        except ValueError:
            pass
    sys.exit(f'{name}: не розпізнано дату «{s}» (потрібно РРРР-ММ-ДД або ДД.ММ.РРРР).')


# ---------------------------------------------------------------- 2.1.0: особа в полі складу (аудит № 8)
APOS = str.maketrans({'’': "'", 'ʼ': "'", '`': "'", '‘': "'", 'ё': 'е'})
ROLI = ks.ROLI                                       # 2.8.0: osoba, zbig_osoby, sklad — у kliuch_spravy.py 1.5.0, спільні з іншими скриптами
RIVNI = {'точний': 3, 'скорочений': 2, 'неповний': 1}


osoba, zbig_osoby, sklad = ks.osoba, ks.zbig_osoby, ks.sklad


def zbig_uchasnyka(pole, zapyt):
    """--uchasnyk: (позначка, чи включати). Член колегії (головуючий чи учасник), але не доповідач."""
    pary = sklad(pole)
    pr = osoba(zapyt)
    if pary is None:
        if pr and pr[0] in ks.defis_pib(pole):
            return 'невідомий формат — перевірити', True
        return '', False
    kolegiia, dopovidach = None, None
    for rol, imia in pary:
        r = zbig_osoby(zapyt, imia)
        if not r:
            continue
        if 'доповідач' in rol or rol.startswith('слідчий'):
            if dopovidach is None or RIVNI[r] > RIVNI[dopovidach]:
                dopovidach = r
        elif 'головуюч' in rol or 'колегії' in rol or rol.startswith('член') or rol.startswith('суддя'):
            if kolegiia is None or RIVNI[r] > RIVNI[kolegiia]:
                kolegiia = r
    if kolegiia is None:
        return '', False
    if dopovidach in ('точний', 'скорочений'):
        return '', False
    poznaka = kolegiia if kolegiia != 'неповний' else 'неповний — перевірити'
    if dopovidach == 'неповний':
        poznaka += '; неповний збіг із доповідачем — перевірити'
    return poznaka, True


def slova_storony(zapyt):
    """2.7.3: слова запиту --storona без крапок і лапок по краях; апостроф — «'»."""
    slova = (x.strip('.«»"“”„').translate(APOS) for x in re.split(r"[\s,;]+", zapyt or '') if len(x) > 1)
    return [x for x in slova if x.strip("'")]


def zbig_storony(pole, tokeny):
    """--storona: чи всі слова запиту в одному учаснику (сегмент поля між «,», «;», розривом рядка)."""
    # 2.7.3: на місці апострофа — будь-який знак або «ь», «ъ», як і у фільтрі SQL
    vyrazy = [re.compile(r"(?<![\w'-])" + re.escape(t.lower()).replace("'", r"(?:[^\w\s]|[ьъ])")) for t in tokeny]
    for seg in re.split(r'[,;\n]', (pole or '').lower().translate(APOS)):
        if all(v.search(seg) for v in vyrazy):
            return 'в одному учаснику'
    return 'слова в різних учасниках — перевірити'


def prizvyshche_zapytu(judge):
    pr = osoba(judge)
    if not pr or len(pr[0]) < 2:
        sys.exit(f'--judge «{judge}»: після очищення немає прізвища (потрібно «Прізвище І.Б.» чи повне ПІБ).')
    return pr[0]


def like_prizvyshcha(judge):
    """Прізвище запиту для ILIKE: апостроф у даних — «'», «’», «ʼ» чи «`», тож у шаблоні — будь-який один знак;
    2.7.6: дефіс — з пробілами чи без («%»; точний збіг перевіряє zbig_osoby)."""
    return prizvyshche_zapytu(judge).replace("'", '_').replace('-', '%')


LYSHE_SKLAD = 'лише склад на час публікації'


def zbig_dopovidacha(dopovidach, pole, zapyt):
    """--judge (2.6.0): (позначка, вид). Вид: 'так' — протокол визначив цього суддю; 'sklad' — він доповідач лише в
    judges_field (склад на час публікації); 'kolegiia' — лише член колегії; 'insha' — інша особа."""
    r = zbig_osoby(zapyt, dopovidach or '')
    if r:
        if r != 'неповний':
            return r, 'так'
        return ('лише прізвище' if not osoba(zapyt)[1] else 'неповний — перевірити'), 'так'
    kolegiia, pary = False, sklad(pole)
    if pary is None and osoba(zapyt)[0] in ks.defis_pib(pole):
        return 'невідомий формат складу — перевірити', 'sklad'
    for rol, imia in pary or []:
        if zbig_osoby(zapyt, imia):
            if 'доповідач' in rol or rol.startswith('слідчий'):
                return LYSHE_SKLAD, 'sklad'
            kolegiia = True
    return '', 'kolegiia' if kolegiia else 'insha'


SUMNIVNI_MAKS = 500


def sumnivni(cols, rows, kolonka):
    """2.5.0 (рецензія R4, № 45): номери протоколів із позначкою «перевірити» — для <out>.pidsumok.json."""
    i = cols.index(kolonka)
    ids = [c for c in ('doc_dbid', 'doc_id', 'case_number') if c in cols]
    vyb = [dict({c: str(r[cols.index(c)]) for c in ids}, zbig=r[i]) for r in rows if 'перевірити' in str(r[i])]
    return {'kilkist': len(vyb), 'protokoly': vyb[:SUMNIVNI_MAKS], 'obrizano': len(vyb) > SUMNIVNI_MAKS}


def dodaty_zbig(a, cols, rows):
    """2.1.0: відсіювання й позначки --uchasnyk / --storona в Python за розбором складу й учасників.
    2.5.0: номери сумнівних протоколів — у SUMNIVNI (пишеться в <out>.pidsumok.json)."""
    cols = list(cols)
    SUMNIVNI.clear()
    if a.judge and a.uchasnyk and 'judges_field' in cols:
        i = cols.index('judges_field')
        nov = []
        for r in rows:
            pozn, ok = zbig_uchasnyka(r[i], a.judge)
            if ok:
                nov.append(tuple(r) + (pozn,))
        rows = nov
        cols.append('uchasnyk_zbig')
        n = sum(1 for r in rows if 'перевірити' in r[-1])
        if n:
            SUMNIVNI['uchasnyk_zbig'] = sumnivni(cols, rows, 'uchasnyk_zbig')
            MEZHI.uvaga(f'у {n} протоколах збіг особи неповний чи формат складу не розпізнано (колонка uchasnyk_zbig) — '
                  'звірити з текстом протоколу.')
    if a.judge and not a.uchasnyk and 'reporting_judge' in cols:
        i = cols.index('reporting_judge')
        j = cols.index('judges_field') if 'judges_field' in cols else None
        nov, vyd, osoby, inshi = [], {}, {}, {}
        for r in rows:
            pozn, v = zbig_dopovidacha(r[i], r[j] if j is not None else '', a.judge)
            vyd[v] = vyd.get(v, 0) + 1
            if v == 'так':
                kl = osoba(r[i])
                kl = (kl[0], ''.join(b for b, _ in kl[1]))
                osoby.setdefault(kl, r[i])
            elif v == 'insha' and r[i] and prizvyshche_zapytu(a.judge) in ks.defis_pib(r[i]):
                inshi[r[i]] = inshi.get(r[i], 0) + 1
            if v == 'так' or (v == 'sklad' and a.usi_polia):
                nov.append(tuple(r) + (pozn,))
        rows = nov
        cols.append('judge_zbig')
        n = sum(1 for r in rows if 'перевірити' in r[-1])
        if n:
            SUMNIVNI['judge_zbig'] = sumnivni(cols, rows, 'judge_zbig')
            MEZHI.uvaga(f'у {n} протоколах збіг доповідача із запитом неповний (колонка judge_zbig) — звірити з текстом протоколу.')
        if not osoba(a.judge)[1]:
            MEZHI.uvaga(f'--judge «{a.judge}» — лише прізвище: можливі тезки; осіб за ініціалами: {len(osoby)}'
                        + (' (' + '; '.join(sorted(osoby.values())[:10]) + ('; …' if len(osoby) > 10 else '') + ')' if osoby else ''))
        if vyd.get('sklad'):
            MEZHI.uvaga(f"{vyd['sklad']} протоколів, де суддю названо доповідачем лише в складі на час публікації "
                        '(judges_field), а сам протокол визначив іншого суддю чи нікого, — '
                        + ('включено з позначкою в judge_zbig.' if a.usi_polia else 'не включено (показати: --usi-polia).'))
        if vyd.get('kolegiia'):
            MEZHI.uvaga(f"{vyd['kolegiia']} протоколів, де суддя — лише член колегії, не включено (показати: --uchasnyk).")
        if not vyd.get('так') and inshi:
            MEZHI.uvaga(f'--judge «{a.judge}»: такого доповідача немає; подібні прізвища чи інші ініціали: '
                        + '; '.join(f'{x} ({n})' for x, n in sorted(inshi.items(), key=lambda t: -t[1])[:8]))
    if a.storona and 'uchasnyky' in cols:
        i = cols.index('uchasnyky')
        tok = slova_storony(a.storona)
        rows = [tuple(r) + (zbig_storony(r[i], tok),) for r in rows]
        cols.append('storona_zbig')
        n = sum(1 for r in rows if 'перевірити' in r[-1])
        if n:
            SUMNIVNI['storona_zbig'] = sumnivni(cols, rows, 'storona_zbig')
            MEZHI.uvaga(f'у {n} протоколах слова запиту --storona належать різним учасникам (колонка storona_zbig) — '
                  'це, найімовірніше, інші особи.')
    return cols, rows


CASE_SQL = ks.sql('case_number')        # 2.3.0 (аудит № 10): той самий ключ версії 2, що й у Python


def date_any_sql(z_doc_create=True):
    """2.3.0 (аудит ЄДРСР № 23): ОДНА формула дати протоколу — для фільтра --from/--to, виводу й сортування в обох
    шляхах (покажчик і Диск): дата розподілу, якщо порожня — дата внесення, далі — дата створення документа; порожній
    рядок = немає дати. До 2.3.0 файл учасників (--storona) брав інакшу формулу без дати створення і без nullif для
    дати внесення: протокол з порожніми датами розподілу й внесення там випадав з фільтра за датою."""
    return ("coalesce(nullif(trim(distribution_start),''), nullif(trim(entry_date),'')"
            + (", nullif(trim(doc_create_date),''))" if z_doc_create else ')'))


DATE_ANY = date_any_sql()


def kliuchi_zapytu(case, v1=False):
    """2.3.0 (аудит № 10): ключі версії 2 з літерами-двійниками (з v1 — і версії 1); попередження — у межі перевірки."""
    kl, uvagy = ks.kliuchi(case or '', v1=v1)
    for u in uvagy:
        MEZHI.uvaga(u)
    return kl


def uvahy_pro_nomery(a, cols, rows):
    """2.8.0: номери з --case і --case-file, за якими за заданими умовами немає жодного протоколу."""
    if a.case:
        i = cols.index('case_number') if 'case_number' in cols else None
        for u in ks.uvahy_bez_zapysiv(a.case.split(','), {r[i] or '' for r in rows} if i is not None else set(), 'протоколів за заданими умовами'):
            MEZHI.uvaga(u)


def poshuk_dysk(a):
    """Покажчик на Google Диску (16.11.2023–08.02.2026) — запасний шлях з 2.0."""
    duckdb = need('duckdb')
    os.makedirs(a.cache, exist_ok=True)
    a.dfrom = iso(a.dfrom, '--from') if a.dfrom else None
    a.dto = iso(a.dto, '--to') if a.dto else None
    y1, _, y2 = (a.years or '2022-2026').partition('-')
    years = [y for y in range(int(y1), int(y2 or y1) + 1) if y in FILES]
    if a.dfrom:  # файл року публікації не раніше року розподілу
        years = [y for y in years if y >= int(a.dfrom[:4])]
    m = re.search(r'/(\d{2})$', case_key(a.case)) if a.case and ',' not in a.case and '%' not in a.case else None
    if m and 20 <= int(m.group(1)) <= datetime.date.today().year % 100:   # «757/30191/25»: протоколів до 2025 року бути не може
        years = [y for y in years if y >= 2000 + int(m.group(1))]
    if not years:
        sys.exit(f'Для заданих умов у покажчику немає файлів (роки файлів: {min(FILES)}–{max(FILES)}). ' + POKRYTTIA)
    con = duckdb.connect()
    w = []
    esc = lambda s: s.replace("'", "''")
    if a.case:
        kl = kliuchi_zapytu(a.case)               # 2.7.3: номери й шаблони з % можуть бути в одному переліку
        w.append('(' + ' OR '.join(([f"{CASE_SQL} IN ({','.join(chr(39) + esc(k) + chr(39) for k in kl)})"] if kl else []) +
                                   [f"case_number LIKE '{esc(c.strip())}'" for c in a.case.split(',') if '%' in c]) + ')')
    if a.court:
        w.append('court_code IN (' + ','.join(f"'{ks.kod_sudu(c)}'" for c in a.court.split(',') if c.strip()) + ')')
    if a.type:
        w.append(f"protocol_type ILIKE '%{esc(a.type)}%'")
    dexpr = DATE_ANY                              # 2.3.0 (№ 23): одна формула
    if a.dfrom: w.append(f"substr({dexpr},1,10) >= '{a.dfrom}'")
    if a.dto: w.append(f"substr({dexpr},1,10) <= '{a.dto}'")
    # 2.6.0: у SQL — лише прізвище; особа — dodaty_zbig
    jl = esc(like_prizvyshcha(a.judge)) if a.judge else None
    jw = f"(reporting_judge ILIKE '%{jl}%'" + (f" OR judges_field ILIKE '%{jl}%')" if a.details else ')') if a.judge else None
    if a.uchasnyk:                                   # 2.1.0: у SQL — лише прізвище; особа й роль — dodaty_zbig
        jw = f"judges_field ILIKE '%{jl}%'"
    parts = []
    for y in years:
        core = fetch(FILES[y][0], os.path.join(a.cache, f'protokoly_core_{y}.tsv.gz'))
        rc = f"read_csv('{core}', delim='\t', header=true, quote='\"', all_varchar=true, max_line_size=20000000)"
        if a.details:
            det = fetch(FILES[y][1], os.path.join(a.cache, f'protokoly_det_{y}.tsv.gz'))
            rd = f"read_csv('{det}', delim='\t', header=true, quote='\"', all_varchar=true, max_line_size=20000000)"
            sel = f"SELECT c.*, d.court_name, d.subject, d.distribution_end, d.collegium, d.participating_judges, d.excluded_judges, d.replaced_judges, d.judges_field FROM {rc} c JOIN {rd} d USING (doc_dbid, doc_id)"
        else:
            sel = f"SELECT * FROM {rc}"
        cond = w + ([jw] if jw else [])
        parts.append(f"SELECT * FROM ({sel}) WHERE " + ' AND '.join(cond))
    q = f"SELECT *, {dexpr} AS date_any FROM ({' UNION ALL '.join(parts)}) ORDER BY date_any, doc_create_date"
    t = time.time()
    res = con.execute(q); cols = [c[0] for c in res.description]; rows = res.fetchall()
    cols, rows = dodaty_zbig(a, cols, rows)
    uvahy_pro_nomery(a, cols, rows)
    print(f'Знайдено {len(rows)} протоколів за {time.time() - t:.1f} с', file=sys.stderr)
    if not rows:
        print('Протоколів не знайдено. ' + POKRYTTIA)
    elif not a.dto or a.dto > '2026-02-08':           # 1.3: і для --case без дат
        print('УВАГА: ' + POKRYTTIA + ' Протоколи, опубліковані після 08.02.2026, тут не перевірено.')
    MEZHI.perevireno(f'запасний покажчик Диска: протоколи, опубліковані 16.11.2023–08.02.2026; роки файлів: '
                     f'{", ".join(str(y) for y in years)}; знайдено: {len(rows)}')
    MEZHI.ne('протоколи, опубліковані до 16.11.2023 і після 08.02.2026, — не перевірено (protokoly_portal.py); '
             'звітів про розподіл і учасників у запасному покажчику немає')
    print(MEZHI.tekst(), file=sys.stderr)
    if a.out:
        with open(a.out, 'w', encoding='utf-8', newline='') as f:
            wr = csv.writer(f, delimiter='\t', lineterminator='\n'); wr.writerow(cols); wr.writerows(rows)
        print(f'  → {a.out}', file=sys.stderr)
        MEZHI.zapysaty(a.out, dzherelo='dysk', znaideno=len(rows), sumnivni=dict(SUMNIVNI))
    else:
        show = ['date_any', 'court_code', 'case_number', 'proc_number', 'doc_form', 'protocol_type', 'ground', 'reporting_judge', 'excluded_count', 'participating_count']
        if a.details: show += ['judges_field', 'excluded_judges']
        if 'uchasnyk_zbig' in cols: show += ['uchasnyk_zbig']
        if 'judge_zbig' in cols: show += ['judge_zbig']
        idx = [cols.index(c) for c in show]
        print('\t'.join(show))
        for r in rows[:200]:
            print('\t'.join(str(r[i])[:300] for i in idx))
        if len(rows) > 200:
            print(f'… показано 200 з {len(rows)}; повний результат — з параметром --out файл.tsv')


# ---------------------------------------------------------------- 2.0: покажчик protokoly-indeks (GitHub, приватний)
REPO = os.environ.get('PROTOKOLY_INDEKS', 'viacheslavpleskach-cpu/protokoly-indeks')
SHARDIV, GRUP = 16, 64
PROBILY = ''.join(chr(c) for c in range(0x3001) if chr(c).isspace()) + '\u200b\u2060\ufeff'


def kliuch(s):
    """Ключ справи як у покажчику й edrsr.py: 2.3.0 — версія 2 (kliuch_spravy.py: тире нормалізуються)."""
    return ks.kliuch(s)


def shard(k):
    import hashlib
    return int(hashlib.md5(k.encode('utf-8')).hexdigest()[:8], 16) % SHARDIV


def gh(*args):
    r = subprocess.run(['gh', *args], capture_output=True)
    if r.returncode:
        raise RuntimeError((r.stderr or b'').decode('utf-8', 'replace').strip()[:300])
    return r.stdout


def ix_meta(a):
    """meta.json покажчика. 2.2.0: непридатний опис — окрема причина (раніше — як «недоступний»)."""
    if os.environ.get('PROTOKOLY_META'):          # тести й робота без мережі: локальний meta.json, файли — у кеші
        try:
            m = json.load(open(os.environ['PROTOKOLY_META'], encoding='utf-8'))
        except (OSError, ValueError) as e:
            raise RuntimeError(f'опис покажчика (PROTOKOLY_META) непридатний: {str(e)[:120]}')
    else:
        try:
            syri = gh('api', f'repos/{REPO}/contents/meta.json', '-H', 'Accept: application/vnd.github.raw')
        except Exception as e:
            raise RuntimeError(f'покажчик {REPO} недоступний ({str(e)[:160]}) — у чаті Claude підключіть його через add_repo '
                               '(читання; інструкція проєкту, п. 3)')
        try:
            m = json.loads(syri)
        except ValueError as e:
            raise RuntimeError(f'опис покажчика {REPO}/meta.json непридатний (JSON: {str(e)[:100]})')
    brak = [k for k in ('roky', 'den_pershyi', 'den_ostannii') if k not in (m if isinstance(m, dict) else {})]
    if brak or not isinstance(m.get('roky'), dict):
        raise RuntimeError(f'опис покажчика непридатний: немає {", ".join(brak) or "переліку років"}')
    # 2.7.1: значення не того типу — та сама причина (до 2.7.1 — AttributeError чи KeyError під час пошуку)
    zli = [k for k in ('den_pershyi', 'den_ostannii') if not re.fullmatch(r'\d{8}', str(m[k])) or not isinstance(m[k], str)]
    for y, r in m['roky'].items():
        if not (re.fullmatch(r'\d{4}', y) and isinstance(r, dict) and r.get('tag') and isinstance(r['tag'], str)
                and re.fullmatch(r'\d+', str(r.get('kliuch_versiia') or 1))
                and all(isinstance(r.get(x) or {}, dict) for x in ('mizhrichni', 'konflikty_versii'))):
            zli.append(f'рік {y}')
    if zli or not m['roky']:
        raise RuntimeError(f'опис покажчика непридатний: {", ".join(zli) or "перелік років порожній"}')
    return m


_ASSETS = {}


def _aktyvy(tag):
    """Перелік файлів релізу: назва → {id, size, digest}. 2.2.0: None — перелік не отримано (gh, мережа, офлайн-режим)."""
    if tag not in _ASSETS:
        if os.environ.get('PROTOKOLY_META'):
            _ASSETS[tag] = None
        else:
            try:                                   # лише REST: у сесіях Claude GraphQL (а з ним «gh release download») заблоковано
                _ASSETS[tag] = {x['name']: {'id': x['id'], 'size': x.get('size'), 'digest': x.get('digest')}
                                for x in json.loads(gh('api', f'repos/{REPO}/releases/tags/{tag}'))['assets']}
            except Exception as e:
                MEZHI.uvaga(f'перелік файлів релізу {tag} не отримано ({str(e)[:100]}) — версію кешу не звірено')
                _ASSETS[tag] = None
    return _ASSETS[tag]


def ix_file(a, tag, name):
    """Файл релізу покажчика → локальний шлях (кеш ~/.cache/protokoly/ix/<тег>/, блокування як у fetch).
    2.2.0: версія кешу = тег/ID/digest файла релізу; формат, розмір і SHA-256 — перед заміною."""
    d = os.path.join(a.cache, 'ix', tag)
    path = os.path.join(d, name)
    os.makedirs(d, exist_ok=True)
    with open(path + '.lock', 'w') as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        try:
            akt = _aktyvy(tag)
            x = (akt or {}).get(name)
            if akt is not None and x is None:
                raise RuntimeError(f'у релізі {tag} немає файла {name}')
            versiia = f'{tag}/{x["id"]}/{x.get("digest") or x.get("size")}' if x else None
            stan, info, prob = kp.stan_keshu(path, 'parquet', versiia)
            if stan == kp.ZBIGAIETSIA:
                MEZHI.fail(path, stan, f'реліз {tag}', versiia)
                return path
            if akt is None:                        # перелік релізу недоступний: лише справний кеш, з позначкою
                if stan in ('немає', 'пошкоджений'):
                    raise RuntimeError(f'{name}: перелік файлів релізу {tag} не отримано, а справної копії в кеші немає'
                                       + (f' ({prob})' if prob else ''))
                MEZHI.fail(path, kp.NEVIDOMA, f'реліз {tag}', None,
                           'перелік файлів релізу не отримано' + (' (PROTOKOLY_META — офлайн)' if os.environ.get('PROTOKOLY_META') else ''))
                return path
            dig = (x.get('digest') or '').split(':')[-1]
            if stan == kp.NEVIDOMA and info is None and dig and kp.sha256(path) == dig:
                kp._zapysaty_versiiu(path, {'versiia': versiia, 'dzherelo': f'реліз {tag}', 'sha256': dig,
                                            'rozmir': os.path.getsize(path), 'zavantazheno': None, 'vyd': 'parquet',
                                            'skrypt': 'protokoly_poshuk.py ≤ 2.1 (звірено за SHA-256)'})
                MEZHI.fail(path, kp.ZBIGAIETSIA, f'реліз {tag}', versiia)
                return path
            if stan == 'пошкоджений':
                MEZHI.uvaga(f'{name} у кеші непридатний ({prob}) — завантажую наново')
            tmp = f'{path}.{os.getpid()}.part'
            with open(tmp, 'wb') as fo:
                r = subprocess.run(['gh', 'api', f'repos/{REPO}/releases/assets/{x["id"]}',
                                    '-H', 'Accept: application/octet-stream'], stdout=fo, stderr=subprocess.PIPE)
            if r.returncode:
                os.remove(tmp)
                raise RuntimeError(f'не вдалося завантажити {name}: ' + r.stderr.decode('utf-8', 'replace')[:200])
            try:
                kp.pryiniaty(tmp, path, 'parquet', versiia=versiia, dzherelo=f'реліз {tag}',
                             sha256_ochik=x.get('digest'), rozmir=x.get('size'), skrypt=f'protokoly_poshuk.py {VERSIIA}')
            except kp.PomylkaKeshu as e:
                raise RuntimeError(f'{name} з релізу {tag} не прийнято: {e}')
            MEZHI.fail(path, kp.ZAVANTAZHENO, f'реліз {tag}', versiia)
        finally:
            fcntl.flock(lf, fcntl.LOCK_UN)
    return path


def sql_lst(paths):
    return '[' + ','.join("'" + p.replace("'", "''") + "'" for p in paths) + ']'


def poshuk_indeks(a):
    duckdb = need('duckdb')
    meta = ix_meta(a)
    roky = sorted(int(y) for y in meta['roky'])
    if a.years:
        y1, _, y2 = a.years.partition('-')
        roky = [y for y in roky if int(y1) <= y <= int(y2 or y1)]
    if a.dfrom:                                    # рік публікації — не раніше року розподілу
        roky = [y for y in roky if y >= int(a.dfrom[:4])]
    m = re.search(r'/(\d{2})$', kliuch(a.case)) if a.case and ',' not in a.case and '%' not in a.case else None
    if m and 20 <= int(m.group(1)) <= datetime.date.today().year % 100:
        roky = [y for y in roky if y >= 2000 + int(m.group(1))]
    if not roky:
        sys.exit('Для заданих умов у покажчику немає років (є: ' + ', '.join(meta['roky']) + ').')
    t = time.time()
    con = duckdb.connect()
    esc = lambda x: x.replace("'", "''")
    tag = lambda y: meta['roky'][str(y)]['tag']
    sudy = [ks.kod_sudu(c) for c in a.court.split(',') if c.strip()] if a.court else []
    # 2.3.0 (аудит № 10): ключ версії 2 з літерами-двійниками; роки покажчика, зібрані з ключем 1 (kliuch_versiia
    # немає чи 1), — ще й ключі версії 1 (шарди обох ключів); фільтр — і за збереженим k, і за ключем 2 з case_number
    kl = kliuchi_zapytu(a.case) if a.case else []
    kl_v1 = [k for k in kliuchi_zapytu(a.case, v1=True) if k not in kl] if a.case else []
    stari_roky = [y for y in roky if int(meta['roky'][str(y)].get('kliuch_versiia') or 1) < ks.KLIUCH_VERSIIA]
    if kl and stari_roky:
        MEZHI.uvaga(f'роки покажчика {", ".join(map(str, stari_roky))} зібрано з ключем справи версії 1: прочитано шарди '
                    'обох ключів; записи, номер яких у покажчику має інше тире, ніж у запиті, до перебудови року можуть '
                    'бути не знайдені', druk=False)
    kl_r = lambda y: kl + (kl_v1 if y in stari_roky else [])
    like = [c.strip() for c in a.case.split(',') if '%' in c] if a.case else []
    # які файли sud_РРРР_NN читати
    inshi_sudy = set()                             # 2.8.0: справа є, але не в суді --court
    if kl or like:
        grupy = {}
        for y in roky:
            names = sorted({f'sprava_{y}_{shard(k):02d}.parquet' for k in kl_r(y)}) if not like else \
                [f'sprava_{y}_{p:02d}.parquet' for p in range(SHARDIV)]
            fs = [ix_file(a, tag(y), n) for n in names]
            cw = ([f"k IN ({','.join(chr(39) + esc(k) + chr(39) for k in kl_r(y))})",
                   f"{CASE_SQL} IN ({','.join(chr(39) + esc(k) + chr(39) for k in kl)})"] if kl else []) + \
                 [f"case_number LIKE '{esc(c)}'" for c in like]
            for (c,) in con.execute(f"SELECT DISTINCT court_code FROM read_parquet({sql_lst(fs)}) WHERE {' OR '.join(cw)}").fetchall():
                if not sudy or ks.kod_sudu(c) in sudy:
                    grupy.setdefault(y, set()).add(int(c or 0) % GRUP)
                else:
                    inshi_sudy.add(str(c))
    elif sudy:
        grupy = {y: {int(c) % GRUP for c in sudy} for y in roky}
    else:
        grupy = None                               # без справи й суду — усі групи (або storony для --storona)
    w = []
    if kl or like:
        w.append('(' + ' OR '.join(([f"k IN ({','.join(chr(39) + esc(k) + chr(39) for k in kl + kl_v1)})",
                                     f"{CASE_SQL} IN ({','.join(chr(39) + esc(k) + chr(39) for k in kl)})"] if kl else []) +
                                   [f"case_number LIKE '{esc(c)}'" for c in like]) + ')')
    if sudy:
        w.append('ltrim(court_code, \'0\') IN (' + ','.join(f"'{c}'" for c in sudy) + ')')
    if a.type:
        w.append(f"protocol_type ILIKE '%{esc(a.type)}%'")
    dexpr = DATE_ANY                              # 2.3.0 (№ 23): одна формула
    if a.dfrom: w.append(f"substr({dexpr},1,10) >= '{a.dfrom}'")
    if a.dto: w.append(f"substr({dexpr},1,10) <= '{a.dto}'")
    if a.storona:
        for tok in slova_storony(a.storona):       # 2.7.3: апостроф у даних — різні знаки, тож у шаблоні — будь-який один
            w.append("uchasnyky ILIKE '%" + tok.replace("'", '_') + "%'")
    if a.judge and a.uchasnyk:                     # 2.1.0: у SQL — лише прізвище; особа й роль — dodaty_zbig
        w.append(f"judges_field ILIKE '%{esc(like_prizvyshcha(a.judge))}%'")
    elif a.judge:
        jl = esc(like_prizvyshcha(a.judge))        # 2.6.0: у SQL — лише прізвище; особа — dodaty_zbig
        w.append(f"(reporting_judge ILIKE '%{jl}%' OR judges_field ILIKE '%{jl}%')")
    fs = []
    if grupy is None and a.storona and not (a.type or a.judge):
        fs = [ix_file(a, tag(y), f'storony_{y}.parquet') for y in roky]     # лише учасник: тонкий файл
    else:
        if grupy is None:
            print(f'  без --case і --court читаються всі файли років {roky[0]}–{roky[-1]} (~1 ГБ на рік уперше)', file=sys.stderr)
            grupy = {y: set(range(GRUP)) for y in roky}
        fs = [ix_file(a, tag(y), f'sud_{y}_{g:02d}.parquet') for y, gs in sorted(grupy.items()) for g in sorted(gs)]
    if not fs:
        rows, cols = [], ['date_any']
    else:
        tonkyi = os.path.basename(fs[0]).startswith('storony_')
        # 2.3.0 (№ 23): та сама формула; storony_РРРР збірок до protokoly_indeks.py 1.5 не має doc_create_date —
        # тоді без неї, і це — у межах перевірки
        kolonky = {r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet({sql_lst(fs)}, union_by_name=true)").fetchall()}
        z_dc = 'doc_create_date' in kolonky
        dx = date_any_sql(z_dc)
        if not z_dc and (a.dfrom or a.dto):
            MEZHI.ne('файл учасників покажчика (збірка до 1.5) не має дати створення документа: протоколи з порожніми '
                     'датами розподілу й внесення фільтром за датою не охоплено')
        # 2.7.2 (№ 84): спершу фільтр запиту, потім відсів застарілих версій. Рядок застарілий за власним ключем і днем публікації
        # (таблиці конфліктів), а не за тим, чи є у вибірці новіша версія, тож порядок дій результату не змінює, а відсів серед усіх
        # рядків усіх файлів (до 2.7.2) для переліку справ різних судів вичерпував пам'ять.
        dzherelo = (f"(SELECT *, {dx} AS date_any FROM read_parquet({sql_lst(fs)}, union_by_name=true)"
                    + (' WHERE ' + ' AND '.join(w).replace(dexpr, dx) if w else '') + ')')
        if any((meta['roky'][str(y)].get('mizhrichni') or {}).get('konfliktiv') for y in roky):
            # 2.4.0 (№ 47): протокол, повторно опублікований у пізнішому році з іншим вмістом, є в покажчиках обох років —
            # лишається пізніша версія (за днем публікації)
            # 2.5.0 (рецензія R4, № 57, патч аудитора): старий номер справи чи суд можуть відсіяти нову версію ще на етапі
            # вибору файлів — застарілі ключі відкидаються за таблицями конфліктів усіх охоплених років.
            for y in roky:
                count = (meta['roky'][str(y)].get('mizhrichni') or {}).get('konfliktiv')
                if not count:
                    continue
                path = ix_file(a, tag(y), f'konflikty_mizhrichni_{y}.parquet')
                source = f"read_parquet('{esc(path)}')"
                if con.execute(f"SELECT count(*) FROM {source}").fetchone()[0] != int(count):
                    sys.exit(f'Не підтверджено кількість конфліктів протоколів за {y}')
                con.execute(f"CREATE TEMP TABLE conflicts_{y} AS SELECT court_code, doc_dbid, doc_id, "
                            f"greatest(day_file, day_file_ranishe) AS latest FROM {source}")
                dzherelo = (f"(SELECT p.* FROM {dzherelo} p ANTI JOIN conflicts_{y} c "
                            f"ON p.court_code IS NOT DISTINCT FROM c.court_code AND p.doc_dbid=c.doc_dbid AND p.doc_id=c.doc_id AND p.day_file<c.latest)")
            dzherelo = (f"(SELECT * FROM {dzherelo} QUALIFY row_number() OVER (PARTITION BY court_code, doc_dbid, doc_id "
                        f"ORDER BY day_file DESC) = 1)")
        res = con.execute(f"SELECT * FROM {dzherelo}"
                          + (' ORDER BY date_any, doc_create_date' if z_dc else ' ORDER BY date_any'))
        cols = [c[0] for c in res.description]
        rows = res.fetchall()
    bez_daty = sum(1 for r in rows if r[cols.index('date_any')] is None) if rows else 0
    if bez_daty:
        MEZHI.uvaga(f'{bez_daty} протоколів без жодної дати (розподілу, внесення, створення документа) — у виводі дата порожня')
    # 2.3.0 (№ 23): конфлікти версій одного протоколу (той самий doc_dbid і doc_id у різні дні публікації з різним
    # вмістом) — порахувано лише для років, зібраних protokoly_indeks.py 1.5+; старі роки — «не перевірено»
    # 2.7.0 (№ 79): роки, зібрані за ключем без суду, — протоколи судів зі спільною базою могли бути відкинуті як повтори
    bez_sudu = [str(y) for y in roky if not meta['roky'][str(y)].get('kliuch_protokolu')]
    if bez_sudu:
        MEZHI.ne(f'роки {", ".join(bez_sudu)} зібрано до protokoly_indeks.py 1.7: протокол суду, що має спільний doc_dbid з іншим '
                 f'судом, міг бути відкинутий як повтор (≈0,03 % протоколів, окремі суди) — відсутність протоколу у справі '
                 f'звіряти з protokoly_portal.py')
    ne_perev = [str(y) for y in roky if 'konflikty_versii' not in meta['roky'][str(y)]]
    if ne_perev:
        MEZHI.ne(f'конфлікти версій протоколів (повторна публікація з іншим вмістом) у роках {", ".join(ne_perev)} не '
                 f'перевірено: збірка до protokoly_indeks.py 1.5 лишала найранішу версію')
    for y in roky:
        kv = meta['roky'][str(y)].get('konflikty_versii')
        if kv and kv.get('z_riznym_vmistom'):
            MEZHI.perevireno(f'{y}: протоколів з кількома версіями різного вмісту — {kv["z_riznym_vmistom"]} '
                             f'(у покажчику — пізніша версія)')
    # 2.4.0 (№ 47): міжрічні конфлікти — протокол, що вже є в покажчику попереднього року, повторно опубліковано з іншим
    # вмістом; звірено лише з роками, у ключах яких є сума вмісту (protokoly_indeks.py 1.6+)
    pershyi = min(int(x) for x in meta['roky'])
    ne_perev_mr = [str(y) for y in roky if int(y) > pershyi and not str(
        (meta['roky'][str(y)].get('mizhrichni') or {}).get('status', '')).startswith('перевірено')]
    if ne_perev_mr:
        MEZHI.ne(f'міжрічні конфлікти версій протоколів (повторна публікація в пізнішому році з іншим вмістом) у роках '
                 f'{", ".join(ne_perev_mr)} не перевірено: попередні роки зібрано без суми вмісту (до protokoly_indeks.py 1.6), '
                 f'повтор лишено в ранішому році')
    for y in roky:
        mr = meta['roky'][str(y)].get('mizhrichni') or {}
        if mr.get('konfliktiv'):
            MEZHI.perevireno(f'{y}: міжрічних конфліктів версій — {mr["konfliktiv"]} (у виводі — пізніша версія)')
    cols, rows = dodaty_zbig(a, cols, rows)
    if sudy and not (kl or like) and fs and not tonkyi:
        ye = {c for (c,) in con.execute(f"SELECT DISTINCT ltrim(court_code, '0') FROM read_parquet({sql_lst(fs)}, union_by_name=true) "
                                        f"WHERE ltrim(court_code, '0') IN ({','.join(chr(39) + c + chr(39) for c in sudy)})").fetchall()}
        for c in [c for c in sudy if c not in ye]:
            MEZHI.uvaga(f'--court {c}: суду з таким кодом у покажчику за ці роки немає, тож 0 протоколів не означає, що розподілу не було '
                        '(код суду — не початок номера справи; коди: edrsr_vybirka.py courts --prefix <початок номера>)')
    if inshi_sudy and not rows:
        MEZHI.uvaga(f'у суді --court {a.court} протоколів за номером «{a.case}» немає, але вони є в судах з кодами: ' + ', '.join(sorted(inshi_sudy)[:10]))
    uvahy_pro_nomery(a, cols, rows)
    print(f'Знайдено {len(rows)} протоколів за {time.time() - t:.1f} с (покажчик {REPO}: '
          f'дні публікації {meta["den_pershyi"]}–{meta["den_ostannii"]}, оновлено {meta.get("onovleno", "—")})', file=sys.stderr)
    dp, do = meta["den_pershyi"], meta["den_ostannii"]
    print(f'Покажчик охоплює протоколи, опубліковані {dp[6:]}.{dp[4:6]}.{dp[:4]}–'
          f'{do[6:]}.{do[4:6]}.{do[:4]} (сайт ДСА); пізніші — protokoly_portal.py. '
          'Немає даних за 20–21.11.2021 і 14–16.01.2022; архіви днів публікації 27.08.2026 і 05.11.2026 сайт ДСА '
          'не віддає (404), на data.gov.ua їх немає.')
    # 2.2.0 (аудит № 26; запис 188): межі перевірки
    MEZHI.perevireno(f'покажчик {REPO}: дні публікації {dp[6:]}.{dp[4:6]}.{dp[:4]}–{do[6:]}.{do[4:6]}.{do[:4]}, '
                     f'оновлено {meta.get("onovleno", "—")}; роки файлів: {", ".join(str(y) for y in roky)}; файлів прочитано: {len(fs)}')
    MEZHI.perevireno(f'знайдено протоколів: {len(rows)}')
    MEZHI.ne('відомі прогалини: ' + PROGALYNY)
    do_iso = f'{do[:4]}-{do[4:6]}-{do[6:]}'
    if not a.dto or a.dto > do_iso:
        MEZHI.ne(f'протоколи, опубліковані після {do[6:]}.{do[4:6]}.{do[:4]}, — не перевірено (protokoly_portal.py)')
    print(MEZHI.tekst(), file=sys.stderr)
    if a.out:
        with open(a.out, 'w', encoding='utf-8', newline='') as f:
            wr = csv.writer(f, delimiter='\t', lineterminator='\n'); wr.writerow(cols); wr.writerows(rows)
        print(f'  → {a.out}', file=sys.stderr)
        MEZHI.zapysaty(a.out, dzherelo='indeks', znaideno=len(rows), den_pershyi=dp, den_ostannii=do,
                       sumnivni=dict(SUMNIVNI))
        return
    show = ['date_any', 'court_code', 'case_number', 'proc_number', 'doc_form', 'protocol_type', 'ground', 'reporting_judge',
            'excluded_count', 'participating_count']
    if 'doc_form' not in cols:                     # storony_РРРР: тонкий файл
        show = ['date_any', 'court_code', 'case_number', 'proc_number', 'protocol_type', 'reporting_judge']
    if a.details and 'judges_field' in cols:
        show += ['judges_field', 'excluded_judges', 'zvit_vykliucheni', 'zvit_obrano']
    if 'uchasnyk_zbig' in cols:
        show += ['uchasnyk_zbig']
    if 'judge_zbig' in cols:
        show += ['judge_zbig']
    if a.storona or a.details:
        show += ['uchasnyky']
    if 'storona_zbig' in cols:
        show += ['storona_zbig']
    if not rows:                                   # 2.8.0 (№ 5): без жодного файла покажчика колонок немає
        print('Протоколів не знайдено за заданими умовами.')
        return
    idx = [cols.index(c) for c in show]
    print('\t'.join(show))
    for r in rows[:200]:
        print('\t'.join(str(r[i] if r[i] is not None else '')[:300] for i in idx))
    if len(rows) > 200:
        print(f'… показано 200 з {len(rows)}; повний результат — з параметром --out файл.tsv')


def spravy_z_faila(shliakh):
    """2.7.0: номери справ із файла (2.7.5: розбір — kliuch_spravy.nomery_z_tekstu, спільний з edrsr.py). Таблиця без колонки з
    номером справи — зупинка: перша колонка тут не вгадується."""
    with open(shliakh, encoding='utf-8-sig', newline='') as f:
        nomery, bez_kolonky = ks.nomery_z_tekstu(f.read())
    if bez_kolonky:
        sys.exit(f'{shliakh}: немає колонки з номером справи (case_number, cause_num, case, «номер справи»); колонки: ' + ', '.join(bez_kolonky[:8]))
    if not nomery:
        sys.exit(f'{shliakh}: номерів справ не знайдено')
    if any(',' in x or '%' in x for x in nomery):
        sys.exit(f'{shliakh}: номер справи містить кому чи %')
    return nomery


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--case', help='номер(и) справи через кому або шаблон із %%')
    ap.add_argument('--case-file', help='TSV/CSV з колонкою case_number, cause_num, case чи «номер справи» або перелік номерів (додається до --case)')
    ap.add_argument('--court'); ap.add_argument('--judge'); ap.add_argument('--type')
    ap.add_argument('--storona', help='учасник справи: прізвище й ім\'я (усі слова мають бути в полі учасників)')
    ap.add_argument('--from', dest='dfrom'); ap.add_argument('--to', dest='dto')
    ap.add_argument('--years', help='роки ПУБЛІКАЦІЇ протоколів, напр. 2024-2026 (типово — усі з покажчика)')
    ap.add_argument('--details', action='store_true', help='у виводі на екран: склад, виключені судді, звіт про розподіл, учасники')
    ap.add_argument('--uchasnyk', action='store_true',
                    help='лише протоколи, де --judge — член колегії (головуючий чи учасник), але не доповідач; вмикає --details')
    ap.add_argument('--usi-polia', action='store_true',
                    help='з --judge: також протоколи, де суддя — доповідач лише в складі на час публікації (judges_field)')
    ap.add_argument('--dzherelo', choices=['auto', 'indeks', 'dysk'], default='auto',
                    help='auto — покажчик protokoly-indeks (GitHub), якщо недоступний — Диск (16.11.2023–08.02.2026)')
    ap.add_argument('--cache', default=os.path.expanduser('~/.cache/protokoly'))
    ap.add_argument('--out')
    a = ap.parse_args()
    if a.case is not None:                         # 2.8.0: «№ …», «справа № …», «;» — kliuch_spravy.nomery_zapytu
        nomery, uvahy = ks.nomery_zapytu(a.case)
        if not nomery:
            sys.exit(f'--case «{a.case}»: це не номер справи (потрібно, напр., 000/12345/24-к).')
        for u in uvahy:
            MEZHI.uvaga(u)
        a.case = ','.join(nomery)
    if a.judge is not None and not a.judge.strip():
        sys.exit('--judge порожній: потрібно «Прізвище І.Б.» або повне ПІБ.')
    if a.case_file:
        a.case = ','.join(([a.case] if a.case else []) + spravy_z_faila(a.case_file))
    if not any([a.case, a.court, a.judge, a.type, a.dfrom, a.storona]):
        sys.exit('Задайте хоча б один фільтр (--case, --court, --judge, --storona, --type, --from).')
    if a.case:                                     # 2.7.3: kliuch_spravy.kliuchi такі номери пропускає — фільтр не застосувався б
        pohani = [x.strip() for x in a.case.split(',') if '_' in x and '%' not in x]
        if pohani or not a.case.strip(' ,'):
            sys.exit(f'--case «{", ".join(pohani) or a.case}»: це не номер справи (роздільник — «/», напр. 757/30191/25-к).')
    if a.storona and not slova_storony(a.storona):
        sys.exit(f'--storona «{a.storona}»: немає слова для пошуку.')
    if a.uchasnyk and not a.judge:
        sys.exit('--uchasnyk потребує --judge (прізвище, можна з ініціалами: «Крейбух О.Г.»).')
    if a.uchasnyk:
        a.details = True
        prizvyshche_zapytu(a.judge)                # 2.1.0: порожній після очищення запит — помилка до читання файлів
    os.makedirs(a.cache, exist_ok=True)
    a.dfrom = iso(a.dfrom, '--from') if a.dfrom else None
    a.dto = iso(a.dto, '--to') if a.dto else None
    a.dfrom, a.dto, u = ks.poriadok_dat(a.dfrom, a.dto)
    if u:
        MEZHI.uvaga(u)
    MEZHI.komanda = 'protokoly_poshuk.py'
    MEZHI.zapyt(case=a.case, court=a.court, judge=a.judge, uchasnyk=a.uchasnyk, storona=bool(a.storona) or None,
                type=a.type, vid=a.dfrom, do=a.dto, years=a.years, dzherelo=a.dzherelo)
    if a.dzherelo != 'dysk':
        try:
            return poshuk_indeks(a)
        except RuntimeError as e:
            if a.dzherelo == 'indeks':
                sys.exit(str(e))
            MEZHI.uvaga(f'{e}. Пошук — у покажчику на Диску (16.11.2023–08.02.2026, без звітів про розподіл і учасників).')
            MEZHI.ne(f'основний покажчик protokoly-indeks не використано: {str(e)[:160]}')
    if a.storona:
        sys.exit('--storona працює лише з покажчиком protokoly-indeks (на Диску учасників немає).')
    poshuk_dysk(a)


if __name__ == '__main__':
    main()
