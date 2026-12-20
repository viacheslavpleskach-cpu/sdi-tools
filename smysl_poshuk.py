#!/usr/bin/env python3
"""Смисловий пошук по практиці ВРП, Дисциплінарних палат і ВП ВС (гібрид: BM25 + вектори bge-m3).

Автор: В'ячеслав Плескач. Версія 1.0.2 (20.12.2026): умова --kvalifikatsiia винесена у kvalif_zbih() — спільна з
praktyka_poshuk.py (аудит практики, № 6; поведінка не змінилася). Версія 1.0.1 (19.12.2026): tokenizers<1 — версія 1.0 змінила API (немає encode,
enable_truncation); стара версія пакета — зрозуміла підказка замість AttributeError. 1.0 (13.12.2026).

Знаходить пункти рішень, у яких та сама позиція сформульована іншими словами, ніж запит («суддя не вжив заходів
для забезпечення явки свідка» ↔ «не застосовано привід»). Результати — лише КАНДИДАТИ: кожну позицію звірити
з текстом рішення перед цитуванням (скіл «praktyka-vrp-vp-vs»).

Індекс — релізи приватного viacheslavpleskach-cpu/sdi-poshuk (у чаті Claude — після add_repo, читання; інструкція
проєкту, п. 3): фрагменти з метаданими, вектори bge-m3, індекс BM25, meta.json. Перший запуск завантажує ≈ 265 МБ
індексу і ≈ 2,3 ГБ моделі запиту (ONNX BAAI/bge-m3 з huggingface.co) у кеш ~/.cache/sdi-poshuk/; далі — лише meta
останнього релізу. SDI_POSHUK_DIR=<тека з файлами релізу> — без мережі (тести, NAS); SDI_POSHUK_MODEL=<тека onnx>.
Пакети (окремою командою, get.sh їх не ставить): python3 -m pip install -q --break-system-packages bm25s PyStemmer onnxruntime 'tokenizers<1' numpy

Методи (--metod):
  rrf       (типовий) — злиття рангів (Reciprocal Rank Fusion, k = 60) перших 1000 BM25 і перших 1000 bge-m3;
  perer     — переранжування перших 1000 результатів BM25 векторами bge-m3 (лише ті, де є слова запиту);
  vektory   — лише bge-m3 (смислова близькість);
  slova     — лише BM25 зі стемером (як «розумний grep»).
Типовий метод — попередній: остаточно обирається за другим раундом оцінок на повному корпусі (план напряму 4).
Короткі фрагменти (< 30 слів) отримують штраф до оцінки bge-m3 (λ = 0,06; --shtraf), бо однофразові пункти інакше
витісняють змістовні. Фрагменти з однаковим текстом (дублікати рішень) згортаються.

Фільтри (поєднуються через І): --organ вп|врп|дп|1дп|2дп|3дп (через кому); --vid/--do РРРР (рік акта);
--kvalifikatsiia «п. 1 «а»» (підпункт ч. 1 ст. 106 Закону № 1402-VIII; «п. 1» охоплює й «п. 1 «а»»);
--rezultat (частина тексту: «притягнуто», «скасовано»…); --tema T02 (теми індексу практики); --rozdil otsinka|vstanovyla|vstup|rezoliutyvna.
Вивід: --n (10), --po-rishenniu (лише найкращий фрагмент кожного акта), --json <файл> (для скілів).

Приклади:
  python3 -I smysl_poshuk.py "суддя не вжив заходів, щоб свідок з'явився до суду"
  python3 -I smysl_poshuk.py "добросовісна суддівська помилка" --organ вп --vid 2022 --po-rishenniu
  python3 -I smysl_poshuk.py "скаржник сам спровокував порушення" --organ дп --rozdil otsinka --json kandydaty.json
"""
import argparse, fcntl, gzip, hashlib, json, os, pickle, re, subprocess, sys, tarfile, time

REPO = 'viacheslavpleskach-cpu/sdi-poshuk'
VERSIIA = '1.0.2'
TOKENIZATSIIA = 'v1: norm (апострофи, пробіли, нижній регістр) + STOP + Snowball ukrainian (PyStemmer), bm25s'
HF = 'https://huggingface.co/BAAI/bge-m3/resolve/main/onnx/'
MODEL_FILES = ['model.onnx', 'model.onnx_data', 'Constant_7_attr__value', 'tokenizer.json']
CACHE = os.path.expanduser(os.environ.get('SDI_POSHUK_CACHE', '~/.cache/sdi-poshuk'))
LAMBDA, KRATKYI = 0.06, 30
# ті самі norm() і STOP, що в sdi-poshuk/zbirka/tekst.py (версія TOKENIZATSIIA звіряється з meta.json)
STOP = set('''і й та а але або чи що як який яка які яке це той ця ці цей його її їх він вона вони воно для від до на у в з із зі
за по при про через після перед між під над без не ні так також тому оскільки якщо коли де тобто зокрема лише саме
бути був була були є має мають може можуть було щодо чий своїх свого своєї свою свої себе собі вже ще ж б би'''.split())
ORG = {'ВП ВС': 'ВП ВС, постанова', 'ВРП': 'ВРП, рішення', '1дп': '1ДП, рішення', '2дп': '2ДП, рішення', '3дп': '3ДП, рішення'}


def norm(s):
    s = s.replace('`', '’').replace("'", '’').replace('ʼ', '’').replace('‑', '-')
    return re.sub(r'\s+', ' ', s).strip().lower()


def kvalif_zbih(k, pole):
    """Точний код ч. 1 ст. 106 («п. 1») або його підпункт («п. 1 «а»») у переліку через «;»; «п. 1» не охоплює
    «п. 19». Та сама умова — у praktyka_poshuk.py (аудит практики, № 6; тест — tests/test_praktyka.py)."""
    k = (k or '').strip()
    return any(c.strip() == k or c.strip().startswith(k + ' ') for c in (pole or '').split(';'))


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


def locked(path, fill):
    """Створити файл path функцією fill(tmp) під блокуванням (кілька одночасних запусків)."""
    if os.path.exists(path):
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.lock', 'w') as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        try:
            if not os.path.exists(path):
                tmp = f'{path}.{os.getpid()}.part'
                try:
                    fill(tmp)
                except BaseException:
                    if os.path.exists(tmp):
                        os.remove(tmp)
                    raise
                os.replace(tmp, path)
        finally:
            fcntl.flock(lf, fcntl.LOCK_UN)
    return path


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def indeks():
    """→ (тека з файлами релізу, meta)."""
    if os.environ.get('SDI_POSHUK_DIR'):
        d = os.environ['SDI_POSHUK_DIR']
        return d, json.load(open(os.path.join(d, 'meta.json'), encoding='utf-8'))
    try:
        rel = json.loads(gh('api', f'repos/{REPO}/releases/latest'))
    except Exception as e:
        sys.exit(f'Індекс {REPO} недоступний ({str(e)[:160]}). У чаті Claude підключіть репозиторій через add_repo '
                 '(читання; інструкція проєкту, п. 3). Інших шляхів не шукати.')
    teg = rel['tag_name']; d = os.path.join(CACHE, teg)
    assets = {a['name']: a['id'] for a in rel['assets']}

    def get(name):
        def fill(tmp):
            with open(tmp, 'wb') as fo:
                r = subprocess.run(['gh', 'api', f'repos/{REPO}/releases/assets/{assets[name]}',
                                    '-H', 'Accept: application/octet-stream'], stdout=fo, stderr=subprocess.PIPE)
            if r.returncode:
                raise RuntimeError(f'не вдалося завантажити {name}: ' + r.stderr.decode('utf-8', 'replace')[:200])
        return locked(os.path.join(d, name), fill)

    meta = json.load(open(get('meta.json'), encoding='utf-8'))
    for name in meta['fajly']:
        p = os.path.join(d, name)
        if not os.path.exists(p):
            t = time.time(); print(f'Завантажую {name} ({meta["fajly"][name]["bait"] / 1e6:.0f} МБ)…', file=sys.stderr)
            get(name)
            if sha(p) != meta['fajly'][name]['sha256']:
                os.remove(p); sys.exit(f'{name}: контрольна сума не збігається з meta.json — файл видалено, запустіть ще раз')
            print(f'  {time.time() - t:.0f} с', file=sys.stderr)
    return d, meta


def model_dir():
    if os.environ.get('SDI_POSHUK_MODEL'):
        return os.environ['SDI_POSHUK_MODEL']
    d = os.path.join(CACHE, 'bge-m3-onnx')
    for f in MODEL_FILES:
        if not os.path.exists(os.path.join(d, f)):
            print(f'Завантажую модель запиту {f} з huggingface.co (BAAI/bge-m3)…', file=sys.stderr)
            locked(os.path.join(d, f), lambda tmp: subprocess.run(
                ['curl', '-sS', '-L', '-f', '--retry', '3', '-m', '3600', '-o', tmp, HF + f], check=True))
    return d


class Indeks:
    def __init__(self, d, meta):
        np = need('numpy')
        self.d, self.meta = d, meta
        if meta.get('tokenizatsiia') != TOKENIZATSIIA:
            sys.exit(f'Токенізація індексу ({meta.get("tokenizatsiia")}) не збігається зі скриптом ({TOKENIZATSIIA}): '
                     'оновіть sdi-tools (Check for updates).')
        kd = os.path.join(CACHE, meta['teg'])          # похідні файли — завжди в кеші, не поруч з файлами релізу
        pk = os.path.join(kd, 'fragmenty.pkl')         # розібрані метадані, довжини, дублікати — швидше за JSON
        if not os.path.exists(pk):
            def fill(tmp):
                fr = [json.loads(l) for l in gzip.open(os.path.join(d, 'fragmenty.jsonl.gz'), 'rt', encoding='utf-8')]
                L = np.array([len(f['tekst'].split()) for f in fr], dtype=np.int32)
                canon, seen = np.empty(len(fr), dtype=np.int64), {}
                for i, f in enumerate(fr):
                    canon[i] = seen.setdefault(f['tekst'], i)
                pickle.dump((fr, L, canon), open(tmp, 'wb'), protocol=pickle.HIGHEST_PROTOCOL)
            locked(pk, fill)
        self.F, self.L, self.canon = pickle.load(open(pk, 'rb'))
        self.V = np.load(os.path.join(d, 'vektory_bge_m3.npy'), mmap_mode='r')
        if self.V.shape[0] != len(self.F):
            sys.exit('Кількість векторів не збігається з кількістю фрагментів — пошкоджений кеш, видаліть ' + d)
        bm = os.path.join(kd, 'bm25_stem')
        if not os.path.isdir(bm):
            def fill(tmp):
                os.makedirs(tmp)
                with tarfile.open(os.path.join(d, 'bm25_stem.tar.gz')) as tf:
                    tf.extractall(tmp, filter='data')
            locked(bm + '.gotovo', lambda tmp: (fill(tmp + '.x'), os.replace(os.path.join(tmp + '.x', 'bm25_stem'), bm),
                                                 os.rmdir(tmp + '.x'), open(tmp, 'w').close()))
        bm25s = need('bm25s')
        self.bm = bm25s.BM25.load(bm, mmap=True)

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

    def shukaty(self, zapyt, a, q_vec):
        np = need('numpy'); Stemmer = need('Stemmer', 'PyStemmer'); bm25s = need('bm25s')
        m = self.maska(a)
        if not m.any():
            return []
        K = 1000
        res = {}
        if a.metod != 'vektory':
            qt = bm25s.tokenize([norm(zapyt)], stopwords=list(STOP), stemmer=Stemmer.Stemmer('ukrainian'),
                                show_progress=False, return_ids=False)[0]
            bs = self.bm.get_scores(qt).astype(np.float32)
            bs[~m] = -1
            top = np.argpartition(-bs, min(K, len(bs) - 1))[:K]
            b_ids = [int(i) for i in top[np.argsort(-bs[top])] if bs[i] > 0]
        if a.metod != 'slova':
            ds = np.empty(len(self.F), dtype=np.float32)
            for b in range(0, len(self.F), 20000):
                ds[b:b + 20000] = self.V[b:b + 20000].astype(np.float32) @ q_vec
            if a.shtraf:
                ds -= a.shtraf * np.clip((KRATKYI - self.L) / KRATKYI, 0, 1).astype(np.float32)
            ds[~m] = -9
            top = np.argpartition(-ds, min(K, len(ds) - 1))[:K]
            d_ids = [int(i) for i in top[np.argsort(-ds[top])] if m[i]]
        if a.metod == 'slova':
            order = b_ids; score = {i: float(bs[i]) for i in b_ids}
        elif a.metod == 'vektory':
            order = d_ids; score = {i: float(ds[i]) for i in d_ids}
        elif a.metod == 'perer':
            order = sorted(b_ids, key=lambda i: -ds[i]); score = {i: float(ds[i]) for i in b_ids}
        else:
            sc = {}
            for L_ in (b_ids, d_ids):
                for r, i in enumerate(L_):
                    sc[i] = sc.get(i, 0.0) + 1 / (60 + r + 1)
            order = sorted(sc, key=lambda i: -sc[i]); score = sc
        out, seen_t, seen_d = [], set(), set()
        for i in order:
            c = int(self.canon[i])
            if c in seen_t:
                continue
            seen_t.add(c)
            if a.po_rishenniu:
                if self.F[i]['kliuch'] in seen_d:
                    continue
                seen_d.add(self.F[i]['kliuch'])
            out.append((i, score[i]))
            if len(out) == a.n:
                break
        return out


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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('zapyt')
    ap.add_argument('--metod', choices=['rrf', 'perer', 'vektory', 'slova'], default='rrf')
    ap.add_argument('--organ'); ap.add_argument('--vid', type=int); ap.add_argument('--do', type=int)
    ap.add_argument('--kvalifikatsiia'); ap.add_argument('--rezultat'); ap.add_argument('--tema')
    ap.add_argument('--rozdil', choices=['otsinka', 'vstanovyla', 'vstup', 'rezoliutyvna'])
    ap.add_argument('--n', type=int, default=10); ap.add_argument('--po-rishenniu', action='store_true')
    ap.add_argument('--shtraf', type=float, default=LAMBDA, help='штраф коротким фрагментам (0 — вимкнути)')
    ap.add_argument('--json'); ap.add_argument('--uryvok', type=int, default=500, help='довжина уривка в символах')
    a = ap.parse_args()
    t0 = time.time()
    d, meta = indeks()
    q = None
    if a.metod != 'slova':
        q = koduvaty(a.zapyt, model_dir())
    ix = Indeks(d, meta)
    res = ix.shukaty(a.zapyt, a, q)
    dt = time.time() - t0
    print(f'Індекс {meta["teg"]}: {meta["dokumentiv"]} актів, {meta["fragmentiv"]} фрагментів, '
          f'{meta["persha_data"]}–{meta["ostannia_data"]}; метод {a.metod}; {dt:.1f} с. '
          'Кандидати — звірити з текстом рішення перед цитуванням.')
    rows = []
    for k, (i, s) in enumerate(res, 1):
        f = ix.F[i]; t = f['tekst'].strip()
        ur = t if len(t) <= a.uryvok else t[:a.uryvok].rsplit(' ', 1)[0] + ' …'
        rows.append(dict(misce=k, akt=pidpys(f), organ=f['organ'], nomer=f['nomer'], data=f['data'], punkt=f['punkt'],
                         rozdil=f['rozdil'], kvalifikatsiia=f['kvalif'], rezultat=f['rezultat'], dolia_vrp=f['dolia_vrp'],
                         temy=f['temy'], posylannia=f['posylannia'], id=f['id'], otsinka=round(s, 4), tekst=t))
        dod = '; '.join(x for x in [f['kvalif'] and 'кваліфікація ' + f['kvalif'], f['rezultat'],
                                     f['dolia_vrp'] and 'доля у ВРП: ' + f['dolia_vrp']] if x)
        print(f'\n{k}. {pidpys(f)}' + (f' — {dod}' if dod else ''))
        print('   ' + ur)
        if f['posylannia']:
            print('   ' + f['posylannia'])
    if not res:
        print('\nНічого не знайдено (перевірте фільтри).')
    if a.json:
        json.dump(dict(zapyt=a.zapyt, metod=a.metod, indeks=meta['teg'], skrypt=VERSIIA, rezultaty=rows),
                  open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f'\nJSON: {a.json}')


if __name__ == '__main__':
    main()
