#!/usr/bin/env python3
"""Смисловий пошук по практиці ВРП, Дисциплінарних палат і ВП ВС (гібрид: BM25 + вектори bge-m3).

Автор: В'ячеслав Плескач. Версія 1.3.1 (26.12.2026; зовнішній аудит, № 5): --kvalifikatsiia «п.4», «пункт 4», «4» — той самий
код, що «п. 4» (раніше — 0 актів); коду, якого в індексі немає зовсім, — зупинка з переліком. Версія 1.3.0 (25.12.2026; реєстр пропозицій, № 433): підстава притягнення, звірена за текстом
рішення (Реєстр_ВРП_звірена_підстава.csv), накладається на метадані індексу під час пошуку — тією самою функцією, що й у
praktyka_poshuk.py: --kvalifikatsiia і --rezultat фільтрують за нею, у видачі й --json (pidstava_zvirka) — позначка, що саме
звірено; SHA-256 таблиці — у розділі vidtvoriuvanist (тож --porivniaty з JSON старіших версій назве це поле). Індекс не
змінюється; немає таблиці чи praktyka_poshuk.py поруч — пошук за автоматичною кваліфікацією з попередженням.
Версія 1.2.4 (22.12.2026; самоперевірка після аудиту практики): meta.json не того
типу (рядок, число, список; fajly чи його запис — не словник) — для SDI_POSHUK_DIR зупинка з назвою теки, для релізу — робота
з попереднім комплектом і попередження (раніше — AttributeError чи TypeError); порожній чи обрізаний похідний кеш (pokhidne/)
збирається знову (раніше кожен запуск падав, доки кеш не вилучать вручну). Версія 1.2.3 (22.12.2026; додаток аудитора до протоколу завершення аудиту практики): perevirky.json,
що містить не словник, — як відсутній (SHA-256 обчислюється знову); такий самий aktyvnyi.json без мережі — відмова, а не
AttributeError. Версія 1.2.2 (21.12.2026; P19 на NAS, пакет раунду 5 аудиту практики): --porivniaty — бал на
межі відбору (mezha_K.*.bal_K) порівнюється з тим самим допуском TOCHNIST, що й решта балів (раніше — точно, тож інший процесор
чи версія onnxruntime давали хибну розбіжність 0,00000012). Версія 1.2.1 (21.12.2026; рецензія раунду 4 аудиту практики, Н15): похідні дані
(pokhidne/<SHA>) тримаються спільним замком під час читання і прибираються лише під виключним замком — зокрема для
зовнішнього SDI_POSHUK_DIR; якщо тека похідних даних змінилася під час відкриття — повторити пошук. Версія 1.2.0 (20.12.2026; рецензія раунду 3, Н6 — патч аудитора з доповненням): кожен новий
комплект релізу — окреме покоління ~/.cache/sdi-poshuk/gen-* (і для переопублікованого тегу); попередні теки не
перезаписуються, перемикається лише aktyvnyi.json (поле teka); процес-читач тримає теку свого комплекту спільним замком
(.zamok); після активації лишаються активний і один попередній комплект, старші (і теки за тегом до 1.2.0, залишки
обірваних замін, похідний кеш pokhidne/ видалених комплектів) видаляються, якщо їх не тримає читач, — у журналі
звільнене місце. Тег у meta.json має збігатися з релізом.
Версія 1.1.1 (20.12.2026; рецензія раунду 3, Н7): --porivniaty — спершу склад обох
JSON (розділ vidtvoriuvanist і перелік результатів), далі рекурсивне порівняння всієї стабільної частини: пропущений
чи зайвий запис розбору, інший тип, NaN чи нескінченність — розбіжність; бали — з допуском TOCHNIST; версія скрипта
й бібліотек — довідково (протокол P19 зіставляє 1.0.2 і 1.1.x).
Версія 1.1.0 (20.12.2026): аудит «Судова практика у документах ВРП», етап 5.
№ 9 (протокол P19, рецензія раунду 2, § 3): модель запиту — з фіксованої ревізії huggingface.co (MODEL_REVISIIA) з
перевіркою SHA-256 кожного файла; стале сортування (за рівних оцінок — менший номер фрагмента; відбір перших K теж
стабільний, тож межа K не залежить від порядку в пам'яті); --json має розділ «vidtvoriuvanist» (запит до й після
нормалізації, токени BM25, усі параметри й одиниця ранжування, тег і SHA-256 файлів релізу, ревізія й SHA-256 моделі,
версії бібліотек, правило рівності й точність порівняння) і «komponenty» кожного результату (номер фрагмента, ранг
BM25, сирий і скоригований бал вектора, штраф, внески RRF), а час і шляхи — окремо в «nestabilne»; --rozbir НОМЕР —
розклад для фрагментів акта (місця до й після згортання однакових текстів, за актом і за номером, з якими актами
текст спільний); --porivniaty A.json B.json — порівняння стабільних частин двох запусків (код 1 — розбіжність).
№ 32: файли релізу без SHA-256 у meta.json не беруться; meta.json релізу читається щоразу (той самий тег,
переопублікований з іншими файлами, — новий комплект); кожен файл перевіряється за SHA-256 після завантаження і
щоразу, коли змінилися його розмір чи час зміни (і в теці SDI_POSHUK_DIR); новий комплект збирається в окремій теці
й стає активним лише після перевірки всіх частин, інакше — попередній цілий комплект з попередженням; похідний кеш
(fragmenty.pkl, розпакований BM25) прив'язано до SHA-256 вхідних файлів, а не до тегу.
Версія 1.0.2 (20.12.2026): умова --kvalifikatsiia винесена у kvalif_zbih() — спільна з praktyka_poshuk.py (№ 6).
Версія 1.0.1 (19.12.2026): tokenizers<1. 1.0 (13.12.2026).

Знаходить пункти рішень, у яких та сама позиція сформульована іншими словами, ніж запит («суддя не вжив заходів
для забезпечення явки свідка» ↔ «не застосовано привід»). Результати — лише КАНДИДАТИ: кожну позицію звірити
з текстом рішення перед цитуванням (скіл «praktyka-vrp-vp-vs»).

Індекс — релізи приватного viacheslavpleskach-cpu/sdi-poshuk (у чаті Claude — після add_repo, читання; інструкція
проєкту, п. 3): фрагменти з метаданими, вектори bge-m3, індекс BM25, meta.json. Перший запуск завантажує ≈ 265 МБ
індексу і ≈ 2,3 ГБ моделі запиту (ONNX BAAI/bge-m3 з huggingface.co) у кеш ~/.cache/sdi-poshuk/; далі — лише meta
останнього релізу. SDI_POSHUK_DIR=<тека з файлами релізу> — без мережі (тести, NAS; файли теж звіряються з meta.json);
SDI_POSHUK_MODEL=<тека onnx> (файли звіряються з SHA-256 ревізії MODEL_REVISIIA).
Пакети (окремою командою, get.sh їх не ставить): python3 -m pip install -q --break-system-packages bm25s PyStemmer onnxruntime 'tokenizers<1' numpy

Методи (--metod):
  rrf       (типовий) — злиття рангів (Reciprocal Rank Fusion, k = 60) перших 1000 BM25 і перших 1000 bge-m3;
  perer     — переранжування перших 1000 результатів BM25 векторами bge-m3 (лише ті, де є слова запиту);
  vektory   — лише bge-m3 (смислова близькість);
  slova     — лише BM25 зі стемером (як «розумний grep»).
Типовий метод — попередній: остаточно обирається за другим раундом оцінок на повному корпусі (план напряму 4).
Короткі фрагменти (< 30 слів) отримують штраф до оцінки bge-m3 (λ = 0,06; --shtraf), бо однофразові пункти інакше
витісняють змістовні. Фрагменти з однаковим текстом (дублікати рішень) згортаються: лишається вищий за місцем
(за рівних оцінок — менший номер фрагмента), інші акти з тим самим текстом — у полі «takozh_u».

Фільтри (поєднуються через І): --organ вп|врп|дп|1дп|2дп|3дп (через кому); --vid/--do РРРР (рік акта);
--kvalifikatsiia «п. 1 «а»» (підпункт ч. 1 ст. 106 Закону № 1402-VIII; «п. 1» охоплює й «п. 1 «а»»);
--rezultat (частина тексту: «притягнуто», «скасовано»…); --tema T02 (теми індексу практики); --rozdil otsinka|vstanovyla|vstup|rezoliutyvna.
Вивід: --n (10), --po-rishenniu (лише найкращий фрагмент кожного акта; акт — внутрішній ключ документа), --json <файл>
(для скілів і протоколу відтворюваності), --rozbir НОМЕР (кілька разів; розклад оцінок фрагментів акта).

Приклади:
  python3 -I smysl_poshuk.py "суддя не вжив заходів, щоб свідок з'явився до суду"
  python3 -I smysl_poshuk.py "добросовісна суддівська помилка" --organ вп --vid 2022 --po-rishenniu
  python3 -I smysl_poshuk.py "скаржник сам спровокував порушення" --organ дп --rozdil otsinka --json kandydaty.json
  python3 -I smysl_poshuk.py "…" --rozbir 2149/1дп/15-26 --rozbir 2314/3дп/15-26 --json p19.json
  python3 -I smysl_poshuk.py --porivniaty p19_a.json p19_b.json
"""
import tempfile
import argparse, fcntl, gzip, hashlib, importlib.util, json, os, pickle, platform, re, shutil, subprocess, sys, tarfile, time

REPO = 'viacheslavpleskach-cpu/sdi-poshuk'
VERSIIA = '1.3.1'
TOKENIZATSIIA = 'v1: norm (апострофи, пробіли, нижній регістр) + STOP + Snowball ukrainian (PyStemmer), bm25s'
# Модель запиту — фіксована ревізія (аудит № 9: раніше файли бралися з main без перевірки). SHA-256 — LFS-oid
# huggingface.co для ревізії; Constant_7_attr__value — не LFS, сума пораховано після завантаження з тієї ж ревізії.
MODEL_REVISIIA = '5617a9f61b028005a4858fdac845db406aefb181'
HF = f'https://huggingface.co/BAAI/bge-m3/resolve/{MODEL_REVISIIA}/onnx/'
MODEL_FILES = {
    'model.onnx': 'f84251230831afb359ab26d9fd37d5936d4d9bb5d1d5410e66442f630f24435b',
    'model.onnx_data': '1eebfb28493f67bba03ce0ef64bfdc7fc5a3bd9d7493f818bb1d78cd798416b4',
    'Constant_7_attr__value': 'cdf16f72c5d07b36484056e601ed9687f78477e5d85cee85a34f2406b7fb5906',
    'tokenizer.json': '6710678b12670bc442b99edc952c4d996ae309a7020c1fa0096dd245c2faf790',
}
OBOVIAZKOVI = ('fragmenty.jsonl.gz', 'vektory_bge_m3.npy', 'bm25_stem.tar.gz')
HERE = os.path.dirname(os.path.abspath(__file__))
ZVIRENA = os.path.join(HERE, 'Реєстр_ВРП_звірена_підстава.csv')
CACHE = os.path.expanduser(os.environ.get('SDI_POSHUK_CACHE', '~/.cache/sdi-poshuk'))
LAMBDA, KRATKYI = 0.06, 30
K_KANDYDATIV, K_RRF = 1000, 60
TOCHNIST = {'bal_vektora': 1e-4, 'bal_bm25': 1e-4, 'bal_rrf': 1e-9}   # допуск порівняння балів (--porivniaty)
PORIADOK = 'оцінка за спаданням, за рівних — менший номер фрагмента (стале сортування; так само відбір перших K)'
# ті самі norm() і STOP, що в sdi-poshuk/zbirka/tekst.py (версія TOKENIZATSIIA звіряється з meta.json)
STOP = set('''і й та а але або чи що як який яка які яке це той ця ці цей його її їх він вона вони воно для від до на у в з із зі
за по при про через після перед між під над без не ні так також тому оскільки якщо коли де тобто зокрема лише саме
бути був була були є має мають може можуть було щодо чий своїх свого своєї свою свої себе собі вже ще ж б би'''.split())
ORG = {'ВП ВС': 'ВП ВС, постанова', 'ВРП': 'ВРП, рішення', '1дп': '1ДП, рішення', '2дп': '2ДП, рішення', '3дп': '3ДП, рішення'}


class KomplektNeAktyvovano(Exception):
    """Новий комплект файлів релізу не перевірено повністю — не активується (аудит № 32)."""


def log(s):
    print(s, file=sys.stderr)


def cytaty_json(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def pysaty_json(dani, p, **kw):
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(dani, f, **kw)


def norm(s):
    s = s.replace('`', '’').replace("'", '’').replace('ʼ', '’').replace('‑', '-')
    return re.sub(r'\s+', ' ', s).strip().lower()


def kvalif_zbih(k, pole):
    """Точний код ч. 1 ст. 106 («п. 1») або його підпункт («п. 1 «а»») у переліку через «;»; «п. 1» не охоплює
    «п. 19». Та сама умова — у praktyka_poshuk.py (аудит практики, № 6; тест — tests/test_praktyka.py)."""
    k = (k or '').strip()
    return any(c.strip() == k or c.strip().startswith(k + ' ') for c in (pole or '').split(';'))


def norm_kvalif(k):
    """1.3.1: «п.4», «пункт 4», «4» → «п. 4»; «п.1а», «п. 1 "а"» → «п. 1 «а»». Та сама функція — у praktyka_poshuk.py
    (тест — tests/test_praktyka.py)."""
    m = re.fullmatch(r'(?:п|пункт)?\.?\s*(\d{1,2})\s*(?:[,;]?\s*(?:пп?\.?|підп\.?|підпункт)?\s*["\'«“„]?\s*([а-гґд])\s*["\'»”“]?)?', (k or '').strip(), re.I)
    return (f'п. {int(m[1])}' + (f' «{m[2].lower()}»' if m[2] else '')) if m else (k or '').strip()


def perevirka_koda(k, F):
    """1.3.1: код підстави в тому записі, що в індексі; коду немає в жодному акті — помилка запиту, а не «практики немає»."""
    k = norm_kvalif(k)
    kody = {c.strip() for f in F for c in (f['kvalif'] or '').split(';') if c.strip()}
    if not any(kvalif_zbih(k, c) for c in kody):
        nom = lambda c: (int(re.search(r'\d+', c)[0]) if re.search(r'\d', c) else 99, c)
        sys.exit(f'--kvalifikatsiia «{k}»: такої підстави в індексі немає. Є: {", ".join(sorted(kody, key=nom)) or "жодної"}.')
    return k


def naklasty_zvirku(F, tablytsia=None):
    """№ 433: звірена за текстом підстава (і результат, якщо в реєстрі він порожній) — у метадані фрагментів. Правила — у
    praktyka_poshuk.zvirena_pidstava(), тут лише перетворення «фрагменти → акти → фрагменти». Акт — номер разом із датою.
    F змінюється в пам'яті, похідний кеш — ні. → {'sha256', 'aktiv'} або None (таблиці чи скрипта немає)."""
    tablytsia = tablytsia or ZVIRENA
    skrypt = os.path.join(HERE, 'praktyka_poshuk.py')
    brakuie = [os.path.basename(x) for x in (tablytsia, skrypt) if not os.path.isfile(x)]
    if brakuie:
        log(f'УВАГА: немає {", ".join(brakuie)} — кваліфікація лише автоматична, без звірки за текстом рішень.')
        return None
    spec = importlib.util.spec_from_file_location('praktyka_poshuk_zvirka', skrypt)
    pp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pp)
    akty = {}
    for f in F:
        if f['organ'] != 'ВП ВС':
            akty.setdefault((f['nomer'], f['data']), {'number': f['nomer'], 'date': f['data'], 'qual_106': f['kvalif'],
                                                      'result': f['rezultat'], 'folder': f.get('folder') or ''})
    pp.zvirena_pidstava(akty.values(), tablytsia)
    n = 0
    for r in akty.values():
        r['poznachka'] = pp.poznachka_zvirky(r).removeprefix(' — ')
        n += bool(r['poznachka'])
    for f in F:
        r = akty.get((f['nomer'], f['data'])) if f['organ'] != 'ВП ВС' else None
        if r:
            f['kvalif'], f['rezultat'], f['zvirka'] = r['qual_106'], r['result'], r['poznachka']
    return {'sha256': sha(tablytsia), 'aktiv': n}


def need(mod, pip=None):
    try:
        return __import__(mod)
    except ImportError:
        sys.exit(f'Немає пакета «{pip or mod}». Встановіть окремою командою: python3 -m pip install -q '
                 '--break-system-packages bm25s PyStemmer onnxruntime "tokenizers<1" numpy')


def gh(*args):
    r = subprocess.run(['gh', *args], capture_output=True)
    if r.returncode:
        raise RuntimeError((r.stderr or b'').decode('utf-8', 'replace').strip()[:300])
    return r.stdout


def gh_aktyv(asset_id, tmp):
    """Файл релізу (REST, octet-stream) у tmp."""
    with open(tmp, 'wb') as fo:
        r = subprocess.run(['gh', 'api', f'repos/{REPO}/releases/assets/{asset_id}',
                            '-H', 'Accept: application/octet-stream'], stdout=fo, stderr=subprocess.PIPE)
    if r.returncode:
        raise RuntimeError('не вдалося завантажити: ' + (r.stderr or b'').decode('utf-8', 'replace')[:200])


class Blokuvannia:
    """Ексклюзивне блокування файла (кілька одночасних запусків)."""

    def __init__(self, path):
        self.path = path

    def __enter__(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.f = open(self.path, 'w')
        fcntl.flock(self.f, fcntl.LOCK_EX)
        return self

    def __exit__(self, *a):
        fcntl.flock(self.f, fcntl.LOCK_UN)
        self.f.close()
        return False


def locked(path, fill):
    """Створити файл path функцією fill(tmp) під блокуванням (кілька одночасних запусків)."""
    if os.path.exists(path):
        return path
    with Blokuvannia(path + '.lock'):
        if not os.path.exists(path):
            tmp = f'{path}.{os.getpid()}.part'
            try:
                fill(tmp)
            except BaseException:
                if os.path.exists(tmp):
                    if os.path.isdir(tmp):
                        shutil.rmtree(tmp)
                    else:
                        os.remove(tmp)
                raise
            os.replace(tmp, path)
    return path


def pokhidnyi(path, fill, chytaty):
    """Похідний файл чи теку path створити (locked) і прочитати. Не читається (порожній чи обрізаний після втрати живлення) —
    один раз зібрати знову з перевірених файлів релізу; до 1.2.4 кожен запуск падав, доки кеш не вилучали вручну."""
    locked(path, fill)
    try:
        return chytaty(path)
    except Exception as e:  # noqa: BLE001 — вид помилки залежить від місця обриву
        log(f'УВАГА: похідний кеш {os.path.basename(path)} не читається ({type(e).__name__}) — збираю знову.')
    with Blokuvannia(path + '.lock'):
        try:
            return chytaty(path)      # інший процес уже зібрав
        except Exception:  # noqa: BLE001
            if os.path.isdir(path):
                shutil.rmtree(path)
            elif os.path.exists(path):
                os.remove(path)
    return chytaty(locked(path, fill))


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


# ---------- цілісність файлів (аудит № 32) ----------
def vidbytok(p):
    st = os.stat(p)
    return [st.st_size, st.st_mtime_ns]


def _stan_shliakh():
    return os.path.join(CACHE, 'perevirky.json')


def _stan():
    try:
        state = cytaty_json(_stan_shliakh())
        return state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        return {}


def _zapysaty_stan(st):
    os.makedirs(CACHE, exist_ok=True)
    tmp = f'{_stan_shliakh()}.{os.getpid()}.tmp'
    pysaty_json(st, tmp, indent=1)
    os.replace(tmp, _stan_shliakh())


def tsilyi(p, ochikuvanyi):
    """Файл p існує і його SHA-256 = ochikuvanyi. SHA-256 перераховується, коли змінилися розмір чи час зміни
    (запам'ятовується в perevirky.json кешу за абсолютним шляхом)."""
    if not ochikuvanyi or not os.path.isfile(p):
        return False
    k = os.path.abspath(p)
    st = _stan()
    z = st.get(k)
    if isinstance(z, dict) and z.get('vidbytok') == vidbytok(p) and z.get('sha256'):
        return z['sha256'] == ochikuvanyi
    h = sha(p)
    st = _stan()
    st[k] = {'sha256': h, 'vidbytok': vidbytok(p)}
    _zapysaty_stan(st)
    return h == ochikuvanyi


def perevir_meta(meta):
    """→ {файл: sha256} для всіх файлів комплекту; KomplektNeAktyvovano, якщо meta.json не має SHA-256 файла
    (раніше перевірку тоді пропускали — аудит № 32)."""
    if not isinstance(meta, dict):
        raise KomplektNeAktyvovano('meta.json релізу містить не словник')
    fajly = meta.get('fajly') or {}
    if not isinstance(fajly, dict):
        raise KomplektNeAktyvovano('у meta.json релізу «fajly» — не словник')
    brak = [n for n in OBOVIAZKOVI if n not in fajly]
    bez = [n for n, v in fajly.items()
           if not (isinstance(v, dict) and re.fullmatch(r'[0-9a-f]{64}', str(v.get('sha256', ''))))]
    if brak or bez:
        raise KomplektNeAktyvovano('у meta.json релізу ' + '; '.join(
            ([f'немає файлів: {", ".join(brak)}'] if brak else []) + ([f'немає SHA-256: {", ".join(bez)}'] if bez else [])))
    return {n: v['sha256'] for n, v in fajly.items()}


def komplekt_tsilyi(d, meta):
    """Усі файли комплекту в теці d є й збігаються з meta.json (SHA-256)."""
    try:
        sumy = perevir_meta(meta)
    except KomplektNeAktyvovano:
        return False
    return all(tsilyi(os.path.join(d, n), h) for n, h in sumy.items())


def _aktyvnyi_shliakh():
    return os.path.join(CACHE, 'aktyvnyi.json')


def indeks():
    """→ (тека з файлами релізу, meta)."""
    if os.environ.get('SDI_POSHUK_DIR'):
        d = os.environ['SDI_POSHUK_DIR']
        try:
            meta = cytaty_json(os.path.join(d, 'meta.json'))
            sumy = perevir_meta(meta)
        except (OSError, ValueError, KomplektNeAktyvovano) as e:
            sys.exit(f'SDI_POSHUK_DIR={d}: {e}')
        zle = [n for n, h in sumy.items() if not tsilyi(os.path.join(d, n), h)]
        if zle:
            sys.exit(f'SDI_POSHUK_DIR={d}: файли не збігаються з meta.json (SHA-256) або відсутні: {", ".join(zle)}')
        return d, meta
    try:
        rel = json.loads(gh('api', f'repos/{REPO}/releases/latest'))
    except Exception as e:
        return _poperednii(f'реліз недоступний ({str(e)[:160]})',
                           f'Індекс {REPO} недоступний ({str(e)[:160]}). У чаті Claude підключіть репозиторій через '
                           'add_repo (читання; інструкція проєкту, п. 3). Інших шляхів не шукати.')
    teg = rel['tag_name']
    assets = {a['name']: a['id'] for a in rel['assets']}
    d = os.path.join(CACHE, teg)
    with Blokuvannia(os.path.join(CACHE, '.komplekt.lock')):
        try:
            if 'meta.json' not in assets:
                raise KomplektNeAktyvovano(f'у релізі {teg} немає meta.json')
            try:
                previous = cytaty_json(_aktyvnyi_shliakh())
                if previous['teg'] == teg:
                    d = os.path.join(CACHE, previous.get('teka', teg))
            except (OSError, ValueError, KeyError, TypeError):
                pass
            nova = tempfile.mkdtemp(prefix='gen-', dir=CACHE)   # новий комплект — окреме покоління (Н6)
            try:
                gh_aktyv(assets['meta.json'], os.path.join(nova, 'meta.json'))   # щоразу: тег міг бути переопублікований
                meta = cytaty_json(os.path.join(nova, 'meta.json'))
                sumy = perevir_meta(meta)
                if meta.get('teg') != teg:
                    raise KomplektNeAktyvovano('тег meta.json не збігається з релізом')
                if os.path.isdir(d):
                    try:
                        stara = cytaty_json(os.path.join(d, 'meta.json'))
                    except (OSError, ValueError):
                        stara = None
                    if stara == meta and komplekt_tsilyi(d, meta):
                        _zapamiatati(teg, meta, d)
                        _trymaty(d)
                        shutil.rmtree(nova, ignore_errors=True)   # тимчасова тека з meta.json — не комплект
                        nova = None
                        prybraty_komplekty()
                        return d, meta
                for n, h in sumy.items():
                    p = os.path.join(nova, n)
                    stary = os.path.join(d, n)
                    if tsilyi(stary, h):                      # той самий файл уже є — без повторного завантаження
                        shutil.copy2(stary, p)
                        continue
                    if n not in assets:
                        raise KomplektNeAktyvovano(f'у релізі {teg} немає файла {n}')
                    t = time.time()
                    bait = meta['fajly'][n].get('bait')
                    log(f'Завантажую {n}' + (f' ({bait / 1e6:.0f} МБ)' if isinstance(bait, (int, float)) else '') + '…')
                    try:
                        gh_aktyv(assets[n], p)
                    except RuntimeError as e:
                        raise KomplektNeAktyvovano(f'{n}: {e}')
                    if not tsilyi(p, h):
                        raise KomplektNeAktyvovano(f'{n}: контрольна сума не збігається з meta.json')
                    log(f'  {time.time() - t:.0f} с')
                # усі частини перевірено: попередні покоління не перезаписуються (їх можуть читати інші процеси) —
                # перемикається лише aktyvnyi.json
                open(os.path.join(nova, AKTYVOVANO), 'w').close()
                _zapamiatati(teg, meta, nova)
                d, nova = nova, None
                _trymaty(d)
                prybraty_komplekty()
                return d, meta
            finally:
                if nova and os.path.isdir(nova):
                    shutil.rmtree(nova, ignore_errors=True)
        except (KomplektNeAktyvovano, OSError, ValueError, RuntimeError) as e:
            return _poperednii(f'новий комплект {teg} не активовано ({e})',
                               f'Індекс {teg} не завантажено: {e}. Назвіть користувачу дію і причину; обхідних шляхів '
                               'не шукати.')


def _zapamiatati(teg, meta, d):
    tmp = f'{_aktyvnyi_shliakh()}.{os.getpid()}.tmp'
    try:
        pysaty_json({'teg': teg, 'meta': meta, 'teka': os.path.basename(d)}, tmp, ensure_ascii=False)
        os.replace(tmp, _aktyvnyi_shliakh())
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


# ---------- покоління комплектів і очищення (раунд 3 аудиту практики, Н6; та сама схема, що в hudoc.py 0.10.0) ----------
ZAMOK = '.zamok'            # читач тримає спільний замок своєї теки до кінця процесу; прибирання бере виключний
AKTYVOVANO = '.aktyvovano'  # комплект перевірено й активовано (час файла — порядок поколінь)
_zamky = {}


def _zamok(teka, vykliuchnyi=False, cekaty=True):
    try:
        f = open(os.path.join(teka, ZAMOK), 'a+b')
    except OSError:
        return None
    try:
        fcntl.flock(f, (fcntl.LOCK_EX if vykliuchnyi else fcntl.LOCK_SH) | (0 if cekaty else fcntl.LOCK_NB))
    except OSError:
        f.close()
        return None
    return f


def _trymaty(d):
    """Процес-читач закріплює теку комплекту спільним замком: прибирання її не видалить, поки процес працює."""
    d = os.path.abspath(d)
    if d not in _zamky and os.path.isdir(d):
        f = _zamok(d)
        if f:
            _zamky[d] = f


def _rozmir(teka):
    n = 0
    for k, _, ff in os.walk(teka):
        for x in ff:
            try:
                n += os.path.getsize(os.path.join(k, x))
            except OSError:
                pass
    return n


def _pokhidne_imia(meta):
    try:
        sumy = {n: v['sha256'] for n, v in meta['fajly'].items()}
        return f'{sumy["fragmenty.jsonl.gz"][:16]}_{sumy["bm25_stem.tar.gz"][:16]}'
    except (KeyError, TypeError, AttributeError):
        return None


def komplekty():
    """Теки комплектів у кеші: [(назва, шлях, час активації або None — незавершений), …], новіші — першими.
    gen-* — покоління з 1.2.0 (час — .aktyvovano); indeks-* — теки за тегом до 1.2.0 (час — meta.json);
    *.novyi.<pid>, *.staryi.<pid> — залишки обірваних замін до 1.2.0."""
    rez = []
    try:
        imena = os.listdir(CACHE)
    except FileNotFoundError:
        return rez
    for x in imena:
        p = os.path.join(CACHE, x)
        if not os.path.isdir(p):
            continue
        if re.fullmatch(r'gen-[A-Za-z0-9_]+', x):
            m = os.path.join(p, AKTYVOVANO)
            rez.append((x, p, os.path.getmtime(m) if os.path.isfile(m) else None))
        elif re.fullmatch(r'.+\.(?:novyi|staryi)\.\d+', x):
            rez.append((x, p, None))
        elif x.startswith('indeks-'):
            m = os.path.join(p, 'meta.json')
            rez.append((x, p, os.path.getmtime(m) if os.path.isfile(m) else None))
    return sorted(rez, key=lambda r: (r[2] is not None, r[2] or 0), reverse=True)


def prybraty_komplekty(poperednikh=1, tykho=False):
    """Під блокуванням .komplekt.lock: лишає активний комплект і poperednikh попередніх завершених; решту (і похідний
    кеш pokhidne/ комплектів, яких більше немає) видаляє, якщо теку не тримає читач. → (видалено, байтів, зайняті)."""
    try:
        aktyvna = cytaty_json(_aktyvnyi_shliakh()).get('teka')
    except (OSError, ValueError, AttributeError):
        return 0, 0, []
    vsi = komplekty()
    if not aktyvna or aktyvna not in {x[0] for x in vsi}:
        return 0, 0, []
    zaversheni = [x for x in vsi if x[2] is not None and x[0] != aktyvna]
    lyshyty = {aktyvna} | {x[0] for x in zaversheni[:max(poperednikh, 0)]}
    vydaleno, zvilneno, zaniati = 0, 0, []
    for nazva, p, _ in vsi:
        if nazva in lyshyty:
            continue
        z = _zamok(p, vykliuchnyi=True, cekaty=False)
        if z is None:
            zaniati.append(nazva)
            lyshyty.add(nazva)
            continue
        try:
            r = _rozmir(p)
            shutil.rmtree(p)
            vydaleno += 1
            zvilneno += r
        except OSError:
            zaniati.append(nazva)
            lyshyty.add(nazva)
        finally:
            z.close()
            _zamky.pop(os.path.abspath(p), None)
    potribni = set()
    for nazva in lyshyty:
        try:
            potribni.add(_pokhidne_imia(cytaty_json(os.path.join(CACHE, nazva, 'meta.json'))))
        except (OSError, ValueError):
            pass
    ph = os.path.join(CACHE, 'pokhidne')
    for x in (os.listdir(ph) if os.path.isdir(ph) else []):
        p = os.path.join(ph, x)
        if x in potribni or not os.path.isdir(p):
            continue
        z = _zamok(p, vykliuchnyi=True, cekaty=False)
        if z is None:
            zaniati.append('pokhidne/' + x)
            continue
        try:
            r = _rozmir(p)
            shutil.rmtree(p)
            vydaleno += 1
            zvilneno += r
        except OSError:
            zaniati.append('pokhidne/' + x)
        finally:
            z.close()
    if not tykho and (vydaleno or zaniati):
        log(f'Кеш смислового пошуку: прибрано {vydaleno} (старі комплекти й похідні файли), звільнено '
            f'{zvilneno / 1e6:.0f} МБ' + (f'; лишено зайняті читачами: {", ".join(zaniati)}' if zaniati else '') + '.')
    return vydaleno, zvilneno, zaniati


def _poperednii(prychyna, pomylka):
    """Попередній активний комплект, якщо він цілий, — з попередженням; інакше зупинка."""
    try:
        a = cytaty_json(_aktyvnyi_shliakh())
        d = os.path.join(CACHE, a.get('teka', a['teg']))
        _trymaty(d)
        if komplekt_tsilyi(d, a['meta']):
            log(f'УВАГА: {prychyna}; працюю з попереднім комплектом {a["teg"]}.')
            return d, a['meta']
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    sys.exit(pomylka)


def model_dir():
    """Тека моделі запиту: файли ревізії MODEL_REVISIIA, звірені за SHA-256 (аудит № 9, 32)."""
    if os.environ.get('SDI_POSHUK_MODEL'):
        d = os.environ['SDI_POSHUK_MODEL']
        zle = [f for f, h in MODEL_FILES.items() if not tsilyi(os.path.join(d, f), h)]
        if zle:
            sys.exit(f'SDI_POSHUK_MODEL={d}: файли моделі не збігаються з ревізією {MODEL_REVISIIA[:12]} '
                     f'(SHA-256): {", ".join(zle)}')
        return d
    d = os.path.join(CACHE, 'bge-m3-onnx')
    for f, h in MODEL_FILES.items():
        p = os.path.join(d, f)
        if tsilyi(p, h):
            continue
        with Blokuvannia(p + '.lock'):
            if tsilyi(p, h):
                continue
            log(f'Завантажую модель запиту {f} з huggingface.co (BAAI/bge-m3, ревізія {MODEL_REVISIIA[:12]})…')
            tmp = f'{p}.{os.getpid()}.part'
            try:
                subprocess.run(['curl', '-sS', '-L', '-f', '--retry', '3', '-m', '3600', '-o', tmp, HF + f], check=True)
                if sha(tmp) != h:
                    sys.exit(f'Модель запиту {f}: контрольна сума не збігається з ревізією {MODEL_REVISIIA[:12]} — '
                             'файл не взято. Назвіть користувачу дію і причину.')
                os.replace(tmp, p)
            finally:
                if os.path.exists(tmp):
                    os.remove(tmp)
    return d


class Indeks:
    def __init__(self, d, meta):
        np = need('numpy')
        self.d, self.meta = d, meta
        if meta.get('tokenizatsiia') != TOKENIZATSIIA:
            sys.exit(f'Токенізація індексу ({meta.get("tokenizatsiia")}) не збігається зі скриптом ({TOKENIZATSIIA}): '
                     'оновіть sdi-tools (Check for updates).')
        sumy = {n: v['sha256'] for n, v in meta['fajly'].items()}
        # похідні файли — у кеші, за SHA-256 вхідних (аудит № 32: раніше — за тегом, і переопублікований тег
        # лишав старі метадані й BM25)
        kd = os.path.join(CACHE, 'pokhidne', f'{sumy["fragmenty.jsonl.gz"][:16]}_{sumy["bm25_stem.tar.gz"][:16]}')
        # Зовнішній SDI_POSHUK_DIR також використовує спільний кеш.
        os.makedirs(kd, exist_ok=True)
        _trymaty(kd)
        lock = _zamky.get(os.path.abspath(kd))
        if lock is None or not os.path.exists(os.path.join(kd, ZAMOK)) or not os.path.samestat(
                os.fstat(lock.fileno()), os.stat(os.path.join(kd, ZAMOK))):
            raise KomplektNeAktyvovano('Похідний кеш змінився під час відкриття. Повторіть пошук.')
        pk = os.path.join(kd, 'fragmenty.pkl')         # розібрані метадані, довжини, дублікати — швидше за JSON

        def zibraty_pk(tmp):
            with gzip.open(os.path.join(d, 'fragmenty.jsonl.gz'), 'rt', encoding='utf-8') as fi:
                fr = [json.loads(l) for l in fi]
            L = np.array([len(f['tekst'].split()) for f in fr], dtype=np.int32)
            canon, seen = np.empty(len(fr), dtype=np.int64), {}
            for i, f in enumerate(fr):
                canon[i] = seen.setdefault(f['tekst'], i)
            with open(tmp, 'wb') as fo:
                pickle.dump((fr, L, canon), fo, protocol=pickle.HIGHEST_PROTOCOL)
            pysaty_json({'fragmenty.jsonl.gz': sumy['fragmenty.jsonl.gz'], 'bm25_stem.tar.gz': sumy['bm25_stem.tar.gz']},
                        os.path.join(kd, 'dzherela.json'))

        def chytaty_pk(p):
            with open(p, 'rb') as fi:
                return pickle.load(fi)
        self.F, self.L, self.canon = pokhidnyi(pk, zibraty_pk, chytaty_pk)
        self.zvirka = naklasty_zvirku(self.F)
        self.V = np.load(os.path.join(d, 'vektory_bge_m3.npy'), mmap_mode='r')
        if self.V.shape[0] != len(self.F):
            sys.exit('Кількість векторів не збігається з кількістю фрагментів — пошкоджений комплект, видаліть ' + d)
        bm = os.path.join(kd, 'bm25_stem')

        def rozpakuvaty_bm(tmp):
            with tempfile.TemporaryDirectory(dir=kd) as x:
                with tarfile.open(os.path.join(d, 'bm25_stem.tar.gz')) as tf:
                    tf.extractall(x, filter='data')
                os.replace(os.path.join(x, 'bm25_stem'), tmp)
        bm25s = need('bm25s')
        self.bm = pokhidnyi(bm, rozpakuvaty_bm, lambda p: bm25s.BM25.load(p, mmap=True))
        self.tekst_akty = None

    def maska(self, a):
        np = need('numpy')
        m = np.ones(len(self.F), dtype=bool)
        if a.organ:
            want = set()
            for o in a.organ.lower().replace(' ', '').split(','):
                want |= {'вп': {'ВП ВС'}, 'впвс': {'ВП ВС'}, 'врп': {'ВРП'}, 'дп': {'1дп', '2дп', '3дп'}}.get(o, {o})
            m &= np.array([f['organ'] in want for f in self.F])
        if a.vid or a.do:
            lo, hi = a.vid or 0, a.do or 9999
            m &= np.array([f['rik'].isdigit() and lo <= int(f['rik']) <= hi for f in self.F])
        if a.kvalifikatsiia:
            m &= np.array([kvalif_zbih(a.kvalifikatsiia, f['kvalif']) for f in self.F])
        if a.rezultat:
            r = a.rezultat.lower()
            m &= np.array([r in f['rezultat'].lower() for f in self.F])
        if a.tema:
            ts = set(a.tema.upper().replace(',', ' ').split())
            m &= np.array([bool(ts & set(f['temy'].split())) for f in self.F])
        if a.rozdil:
            m &= np.array([f['rozdil'] == a.rozdil for f in self.F])
        return m

    def tokeny(self, zapyt):
        Stemmer = need('Stemmer', 'PyStemmer'); bm25s = need('bm25s')
        return bm25s.tokenize([norm(zapyt)], stopwords=list(STOP), stemmer=Stemmer.Stemmer('ukrainian'),
                              show_progress=False, return_ids=False)[0]

    def ranzhuvaty(self, zapyt, a, q_vec):
        """Повне ранжування з компонентами (аудит № 9). → dict: order (усі кандидати злиття за місцем), score,
        komponenty, b_ids, d_ids, mezha (оцінки на межі K і кількість рівних там)."""
        np = need('numpy')
        m = self.maska(a)
        K = K_KANDYDATIV
        r = {'order': [], 'score': {}, 'b_ids': [], 'd_ids': [], 'bs': None, 'ds_syri': None, 'shtraf': None,
             'ds': None, 'mezha': {}, 'tokeny': []}
        if not m.any():
            return r
        if a.metod != 'vektory':
            r['tokeny'] = list(self.tokeny(zapyt))
            bs = self.bm.get_scores(r['tokeny']).astype(np.float32)
            bs[~m] = -1
            po = np.argsort(-bs, kind='stable')               # стале: за рівних — менший номер фрагмента
            r['b_ids'] = [int(i) for i in po[:K] if bs[i] > 0]
            r['bs'] = bs
            if len(po) > K:
                r['mezha']['bm25'] = {'bal_K': float(bs[po[K - 1]]),
                                      'rivnykh_za_mezheiu': int(np.sum(bs[po[K:]] == bs[po[K - 1]]))}
        if a.metod != 'slova':
            ds = np.empty(len(self.F), dtype=np.float32)
            for b in range(0, len(self.F), 20000):
                ds[b:b + 20000] = self.V[b:b + 20000].astype(np.float32) @ q_vec
            r['ds_syri'] = ds.copy()
            pen = (a.shtraf * np.clip((KRATKYI - self.L) / KRATKYI, 0, 1)).astype(np.float32) if a.shtraf \
                else np.zeros(len(self.F), dtype=np.float32)
            ds -= pen
            r['shtraf'] = pen
            ds[~m] = -9
            po = np.argsort(-ds, kind='stable')
            r['d_ids'] = [int(i) for i in po[:K] if m[i]]
            r['ds'] = ds
            if len(po) > K:
                r['mezha']['vektor'] = {'bal_K': float(ds[po[K - 1]]),
                                        'rivnykh_za_mezheiu': int(np.sum(ds[po[K:]] == ds[po[K - 1]]))}
        b_ids, d_ids = r['b_ids'], r['d_ids']
        if a.metod == 'slova':
            score = {i: float(r['bs'][i]) for i in b_ids}
        elif a.metod == 'vektory':
            score = {i: float(r['ds'][i]) for i in d_ids}
        elif a.metod == 'perer':
            score = {i: float(r['ds'][i]) for i in b_ids}
        else:
            score = {}
            for L_ in (b_ids, d_ids):
                for rr, i in enumerate(L_):
                    score[i] = score.get(i, 0.0) + 1 / (K_RRF + rr + 1)
        r['score'] = score
        r['order'] = sorted(score, key=lambda i: (-score[i], i))
        r['rang_b'] = {i: k + 1 for k, i in enumerate(b_ids)}
        r['rang_d'] = {i: k + 1 for k, i in enumerate(d_ids)}
        return r

    def komponenty(self, r, i, a):
        """Складові оцінки фрагмента i (аудит № 9: ранги BM25 і вектора, сирий і скоригований бал, штраф, внески RRF)."""
        rb, rd = r.get('rang_b', {}).get(i), r.get('rang_d', {}).get(i)
        k = {'fragment': int(i), 'id': self.F[i]['id'], 'sliv': int(self.L[i]),
             'rang_bm25': rb, 'bal_bm25': None if r['bs'] is None else round(float(r['bs'][i]), 6),
             'rang_vektor': rd,
             'bal_vektora_syryi': None if r['ds_syri'] is None else round(float(r['ds_syri'][i]), 6),
             'shtraf': None if r['shtraf'] is None else round(float(r['shtraf'][i]), 6),
             'bal_vektora': None if r['ds'] is None else round(float(r['ds_syri'][i] - r['shtraf'][i]), 6)}
        if a.metod == 'rrf':
            k['rrf_bm25'] = round(1 / (K_RRF + rb), 9) if rb else 0.0
            k['rrf_vektor'] = round(1 / (K_RRF + rd), 9) if rd else 0.0
        k['bal'] = round(r['score'][i], 9) if i in r['score'] else None
        return k

    def vydacha(self, r, po_rishenniu, n=None):
        """Згортання однакових текстів і (за потреби) актів → [(i, місце фрагмента до згортання)]."""
        out, seen_t, seen_d = [], set(), set()
        for pos, i in enumerate(r['order'], 1):
            c = int(self.canon[i])
            if c in seen_t:
                continue
            seen_t.add(c)
            if po_rishenniu:
                if self.F[i]['kliuch'] in seen_d:
                    continue
                seen_d.add(self.F[i]['kliuch'])
            out.append((i, pos))
            if n and len(out) == n:
                break
        return out

    def takozh_u(self, i):
        """Інші акти (номери), де є фрагмент з тим самим текстом."""
        if self.tekst_akty is None:
            self.tekst_akty = {}
            for j, c in enumerate(self.canon):
                self.tekst_akty.setdefault(int(c), set()).add(self.F[j]['nomer'])
        return sorted(self.tekst_akty.get(int(self.canon[i]), set()) - {self.F[i]['nomer']})

    def rozbir(self, r, a, nomery):
        """Розклад для фрагментів актів nomery: компоненти, місця до й після згортань (аудит № 9, протокол P19)."""
        frag = self.vydacha(r, False)
        akt = self.vydacha(r, True)
        m_frag = {i: k for k, (i, _) in enumerate(frag, 1)}
        m_akt = {i: k for k, (i, _) in enumerate(akt, 1)}
        poz = {i: k for k, i in enumerate(r['order'], 1)}
        persha_nomer, nomery_poriadok = {}, []
        for i, _ in frag:
            nm = self.F[i]['nomer']
            if nm not in persha_nomer:
                nomery_poriadok.append(nm)
                persha_nomer[nm] = len(nomery_poriadok)
        rez = []
        for nm in nomery:
            fr = [i for i, f in enumerate(self.F) if f['nomer'] == nm]
            if not fr:
                rez.append({'nomer': nm, 'stan': 'акта немає в індексі'})
                continue
            fr.sort(key=lambda i: (poz.get(i, 10 ** 9), i))
            ryadky = []
            for i in fr[:5]:
                k = self.komponenty(r, i, a)
                c = int(self.canon[i])
                k.update(punkt=self.F[i]['punkt'], kliuch=self.F[i]['kliuch'],
                         misce_do_zghortannia=poz.get(i), misce_fragmenta=m_frag.get(i), misce_akta=m_akt.get(i),
                         zghornuto_v=None, takozh_u=self.takozh_u(i))
                if i not in m_frag and i in poz:   # згорнуто з однаковим текстом вищого за місцем фрагмента
                    for j, _ in frag:
                        if int(self.canon[j]) == c:
                            k['zghornuto_v'] = {'fragment': int(j), 'nomer': self.F[j]['nomer'], 'punkt': self.F[j]['punkt']}
                            break
                ryadky.append(k)
            rez.append({'nomer': nm, 'fragmentiv_akta': len(fr), 'kandydativ_zlyttia': sum(1 for i in fr if i in poz),
                        'misce_za_nomerom': persha_nomer.get(nm),
                        'naikrashchi': ryadky})
        return rez


def koduvaty(zapyt, md):
    np = need('numpy'); ort = need('onnxruntime'); tk = need('tokenizers')
    if not tk.__version__.startswith('0.'):
        sys.exit(f'Пакет tokenizers {tk.__version__} не підходить (з 1.0 інший API — немає encode). Окремою командою: '
                 "python3 -m pip install -q --break-system-packages 'tokenizers<1'")
    so = ort.SessionOptions(); so.intra_op_num_threads = os.cpu_count() or 2
    s = ort.InferenceSession(os.path.join(md, 'model.onnx'), so, providers=['CPUExecutionProvider'])
    tok = tk.Tokenizer.from_file(os.path.join(md, 'tokenizer.json')); tok.enable_truncation(512)
    e = tok.encode(zapyt)
    ids = np.array([e.ids], dtype=np.int64); am = np.ones_like(ids)
    feed = {'input_ids': ids, 'attention_mask': am}
    if 'token_type_ids' in [i.name for i in s.get_inputs()]:
        feed['token_type_ids'] = np.zeros_like(ids)
    v = s.run(None, feed)[0][0, 0].astype(np.float32)
    return v / np.linalg.norm(v)


def pidpys(f):
    p = f['punkt']
    p = f'п. {p}' if p[:1].isdigit() else 'пункт без номера'
    return f"{ORG.get(f['organ'], f['organ'])} від {f['data']} № {f['nomer']}, {p}"


def versii():
    from importlib import metadata
    rez = {'python': platform.python_version()}
    for m in ('numpy', 'bm25s', 'PyStemmer', 'onnxruntime', 'tokenizers'):
        try:
            rez[m] = metadata.version(m)
        except metadata.PackageNotFoundError:
            rez[m] = None
    return rez


def vidtvoriuvanist(a, meta, r, zvirka=None):
    """Усе, від чого залежить видача (аудит № 9): без часу й шляхів."""
    return {
        'zapyt': a.zapyt, 'zapyt_normovanyi': norm(a.zapyt), 'tokeny_bm25': r.get('tokeny', []),
        'parametry': {'metod': a.metod, 'K': K_KANDYDATIV, 'k_rrf': K_RRF, 'shtraf': a.shtraf, 'kratkyi_slova': KRATKYI,
                      'n': a.n, 'po_rishenniu': a.po_rishenniu,
                      'odynytsia': 'акт (внутрішній ключ документа)' if a.po_rishenniu else 'фрагмент',
                      'zghortannia': 'однаковий текст фрагмента',
                      'filtry': {k: getattr(a, k) for k in ('organ', 'vid', 'do', 'kvalifikatsiia', 'rezultat', 'tema',
                                                            'rozdil')}},
        'indeks': {'teg': meta.get('teg'), 'zibrano': meta.get('zibrano'), 'fragmentiv': meta.get('fragmentiv'),
                   'fajly': {n: v.get('sha256') for n, v in sorted(meta.get('fajly', {}).items())}},
        'model': None if a.metod == 'slova' else {'nazva': 'BAAI/bge-m3 (ONNX, CLS + нормалізація, до 512 токенів)',
                                                   'revisiia': MODEL_REVISIIA, 'fajly': MODEL_FILES},
        'zvirena_pidstava': zvirka,
        'tokenizatsiia': TOKENIZATSIIA, 'skrypt': VERSIIA, 'biblioteky': versii(),
        'poriadok': PORIADOK, 'tochnist': TOCHNIST, 'mezha_K': r.get('mezha', {}),
    }


def stabilna(d):
    return {k: v for k, v in d.items() if k != 'nestabilne'}


def porivniaty(f1, f2):
    """Порівняння стабільних частин двох JSON: впорядковані фрагменти й ранги — точно, бали — з допуском TOCHNIST.
    → список розбіжностей."""
    import math
    a, b = cytaty_json(f1), cytaty_json(f2)
    rozb = []
    tol = {"bal_vektora_syryi": TOCHNIST["bal_vektora"], "bal_vektora": TOCHNIST["bal_vektora"],
           "bal_bm25": TOCHNIST["bal_bm25"], "bal": TOCHNIST["bal_rrf"],
           "rrf_bm25": TOCHNIST["bal_rrf"], "rrf_vektor": TOCHNIST["bal_rrf"]}
    mezha = "$.vidtvoriuvanist.mezha_K."
    tol_mezhi = {mezha + "vektor.bal_K": TOCHNIST["bal_vektora"], mezha + "bm25.bal_K": TOCHNIST["bal_bm25"]}

    def check(x, y, path, key=None):
        dopusk = tol_mezhi.get(path, tol.get(key))
        if any(isinstance(z, float) and not math.isfinite(z) for z in (x, y)):
            rozb.append(path + ": нечисловий або нескінченний бал")
        elif dopusk is not None and all(type(z) in (int, float) for z in (x, y)):
            if abs(x - y) > dopusk:
                rozb.append(path + ": різниця перевищує допуск")
        elif type(x) is not type(y):
            rozb.append(path + ": різні типи")
        elif isinstance(x, dict):
            for k in sorted(x.keys() ^ y.keys()):
                rozb.append(path + "." + k + ": поля немає в одному запуску")
            for k in sorted(x.keys() & y.keys()):
                check(x[k], y[k], path + "." + k, k)
        elif isinstance(x, list):
            if len(x) != len(y):
                rozb.append(f"{path}: кількість {len(x)} ≠ {len(y)}")
            for i, (u, v) in enumerate(zip(x, y)):
                check(u, v, f"{path}[{i}]")
        elif x != y:
            rozb.append(path + ": значення відрізняються")

    for d in (a, b):
        if not isinstance(d, dict) or not isinstance(d.get("vidtvoriuvanist"), dict) or not isinstance(d.get("rezultaty"), list):
            return ["Немає даних відтворюваності або списку результатів"]
    check(bez_dovidkovykh(a), bez_dovidkovykh(b), "$")
    return rozb


def bez_dovidkovykh(d):
    """Стабільна частина без версії скрипта й бібліотек: їх порівнюють довідково (dovidkovo()), бо протокол P19
    зіставляє запуски різних версій (рецензія раунду 3, § 3); результат видачі від них не залежить напряму."""
    d = stabilna(d)
    d.pop('skrypt', None)
    v = dict(d.get('vidtvoriuvanist') or {})
    for k in ('skrypt', 'biblioteky'):
        v.pop(k, None)
    d['vidtvoriuvanist'] = v
    return d


def dovidkovo(f1, f2):
    """Відмінності версії скрипта й бібліотек — довідково, не розбіжність."""
    a, b = cytaty_json(f1), cytaty_json(f2)
    va, vb = a.get('vidtvoriuvanist') or {}, b.get('vidtvoriuvanist') or {}
    out = []
    if va.get('skrypt') != vb.get('skrypt'):
        out.append(f'версія скрипта: {va.get("skrypt")} ≠ {vb.get("skrypt")}')
    if va.get('biblioteky') != vb.get('biblioteky'):
        out.append(f'бібліотеки (середовище не тотожне): {va.get("biblioteky")} ≠ {vb.get("biblioteky")}')
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('zapyt', nargs='?')
    ap.add_argument('--metod', choices=['rrf', 'perer', 'vektory', 'slova'], default='rrf')
    ap.add_argument('--organ'); ap.add_argument('--vid', type=int); ap.add_argument('--do', type=int)
    ap.add_argument('--kvalifikatsiia'); ap.add_argument('--rezultat'); ap.add_argument('--tema')
    ap.add_argument('--rozdil', choices=['otsinka', 'vstanovyla', 'vstup', 'rezoliutyvna'])
    ap.add_argument('--n', type=int, default=10); ap.add_argument('--po-rishenniu', action='store_true')
    ap.add_argument('--shtraf', type=float, default=LAMBDA, help='штраф коротким фрагментам (0 — вимкнути)')
    ap.add_argument('--json'); ap.add_argument('--uryvok', type=int, default=500,
                                            help='довжина уривка в символах (0 — без тексту)')
    ap.add_argument('--rozbir', action='append', default=[], metavar='НОМЕР',
                    help='розклад оцінок фрагментів акта з цим номером (можна кілька разів)')
    ap.add_argument('--porivniaty', nargs=2, metavar=('A.json', 'B.json'),
                    help='порівняти стабільні частини двох --json і завершити (код 1 — є розбіжності)')
    a = ap.parse_args()
    if a.porivniaty:
        rozb = porivniaty(*a.porivniaty)
        print('Стабільні частини збігаються.' if not rozb else f'Розбіжностей: {len(rozb)}\n' + '\n'.join(rozb))
        for x in dovidkovo(*a.porivniaty):
            print(f'Довідково: {x}')
        return 1 if rozb else 0
    if not a.zapyt:
        ap.error('потрібен запит')
    t0 = time.time()
    d, meta = indeks()
    q = None
    if a.metod != 'slova':
        q = koduvaty(a.zapyt, model_dir())
    ix = Indeks(d, meta)
    if a.kvalifikatsiia:
        a.kvalifikatsiia = perevirka_koda(a.kvalifikatsiia, ix.F)
    r = ix.ranzhuvaty(a.zapyt, a, q)
    res = ix.vydacha(r, a.po_rishenniu, a.n)
    dt = time.time() - t0
    print(f'Індекс {meta["teg"]}: {meta["dokumentiv"]} актів, {meta["fragmentiv"]} фрагментів, '
          f'{meta["persha_data"]}–{meta["ostannia_data"]}; метод {a.metod}; {dt:.1f} с. '
          'Кандидати — звірити з текстом рішення перед цитуванням.')
    if a.kvalifikatsiia:
        vidpovidni = {(f['nomer'], f['data']): f.get('zvirka', '') for f in ix.F if kvalif_zbih(a.kvalifikatsiia, f['kvalif'])}
        # «п. 2 звірено за текстом» — звірено лише цей пункт, тож для іншого коду акт не рахується звіреним
        zv = sum(x == 'звірено за текстом' or (x == 'п. 2 звірено за текстом' and a.kvalifikatsiia.strip() == 'п. 2')
                 for x in vidpovidni.values())
        print(f'Підстава «{a.kvalifikatsiia}»: в індексі {len(vidpovidni)} актів (без інших фільтрів), із них звірено '
              f'за текстом — {zv}; решта — автоматична кваліфікація: перевірити в мотивувальній частині.')
    rows = []
    for k, (i, pos) in enumerate(res, 1):
        f = ix.F[i]; t = f['tekst'].strip()
        ur = t if len(t) <= a.uryvok else t[:a.uryvok].rsplit(' ', 1)[0] + ' …'
        tu = ix.takozh_u(i)
        rows.append(dict(misce=k, akt=pidpys(f), organ=f['organ'], nomer=f['nomer'], data=f['data'], punkt=f['punkt'],
                         rozdil=f['rozdil'], kvalifikatsiia=f['kvalif'],
                         pidstava_zvirka=f.get('zvirka', ''), rezultat=f['rezultat'], dolia_vrp=f['dolia_vrp'],
                         temy=f['temy'], posylannia=f['posylannia'], id=f['id'], otsinka=round(r['score'][i], 4),
                         misce_do_zghortannia=pos, takozh_u=tu, komponenty=ix.komponenty(r, i, a), tekst=t))
        dod = '; '.join(x for x in [f['kvalif'] and 'кваліфікація ' + f['kvalif'], f.get('zvirka'), f['rezultat'],
                                     f['dolia_vrp'] and 'доля у ВРП: ' + f['dolia_vrp']] if x)
        print(f'\n{k}. {pidpys(f)}' + (f' — {dod}' if dod else ''))
        if a.uryvok > 0:                                  # --uryvok 0 — без тексту (пакети аудиту без ПІБ)
            print('   ' + ur)
        if tu:
            print('   Той самий текст і в: ' + ', '.join(tu))
        if f['posylannia']:
            print('   ' + f['posylannia'])
    if not res:
        print('\nНічого не знайдено (перевірте фільтри).')
    rozbir = ix.rozbir(r, a, a.rozbir) if a.rozbir else None
    if rozbir:
        print('\nРозбір оцінок (протокол відтворюваності):')
        for x in rozbir:
            if 'naikrashchi' not in x:
                print(f'  {x["nomer"]}: {x["stan"]}')
                continue
            print(f'  {x["nomer"]}: фрагментів {x["fragmentiv_akta"]}, серед кандидатів злиття {x["kandydativ_zlyttia"]}; '
                  f'місце за першою появою номера — {x["misce_za_nomerom"] or "поза видачею"}')
            for k in x['naikrashchi']:
                print(f'    фр. {k["fragment"]} ({k["punkt"]}, {k["sliv"]} сл.): BM25 ранг {k["rang_bm25"]} бал '
                      f'{k["bal_bm25"]}; вектор ранг {k["rang_vektor"]} сирий {k["bal_vektora_syryi"]} штраф {k["shtraf"]} '
                      f'→ {k["bal_vektora"]}' + (f'; RRF {k.get("rrf_bm25")} + {k.get("rrf_vektor")} = {k["bal"]}'
                                                 if 'rrf_bm25' in k else f'; бал {k["bal"]}')
                      + f'; місце до згортання {k["misce_do_zghortannia"]}, фрагмента {k["misce_fragmenta"]}, '
                        f'акта {k["misce_akta"]}'
                      + (f'; згорнуто в {k["zghornuto_v"]["nomer"]}' if k.get('zghornuto_v') else '')
                      + (f'; той самий текст: {", ".join(k["takozh_u"])}' if k['takozh_u'] else ''))
    if a.json:
        rez = dict(zapyt=a.zapyt, metod=a.metod, indeks=meta['teg'], skrypt=VERSIIA,
                   vidtvoriuvanist=vidtvoriuvanist(a, meta, r, ix.zvirka), rezultaty=rows,
                   nestabilne={'chas_s': round(dt, 2), 'teka_indeksu': d, 'zapushcheno': time.strftime('%Y-%m-%dT%H:%M:%S')})
        if rozbir is not None:
            rez['rozbir'] = rozbir
        pysaty_json(rez, a.json, ensure_ascii=False, indent=1)
        print(f'\nJSON: {a.json}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
