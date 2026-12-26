#!/usr/bin/env python3
"""Подвійне читання сканів: Indra OCR — основний текст, Tesseract — друге читання, розбіжності — «перевірити очима».

Автор: В'ячеслав Плескач. Версія 1.1 (26.12.2026; реєстр пропозицій, № 496): легке встановлення — ≈50 МБ на диску замість ≈440:
onnxruntime, numpy, OpenCV і pypdfium2 беруться із середовища, моделі — лише для кирилиці й латиниці, з релізу sdi-tools на
GitHub (запасне джерело — huggingface.co); кожен файл звіряється за SHA-256. Версія 1.0 (26.12.2026; № 491).

Навіщо. На 12 сканованих сторінках скарги, для яких є оригінал DOCX, Indra робить удвічі менше помилок, ніж Tesseract
(0,58 % проти 1,15 % символів; правильних чисел — 218 із 219 проти 213). Але рукописні номери в штампах вона читає
неправильно і правдоподібно (наприклад, «1237/2/6-26» → «1232/2/6-25»), а «Є.С.» інколи стає «С.С.». Тому самій Indra довіряти
реквізити не можна: скрипт порівнює два читання й дає перелік місць, які треба звірити із зображенням.

Команди (запуск з іншої теки: python3 -I /home/claude/sdi-tools/ocr_spilne.py <команда> …):
  chytaty <файл.pdf|файл.png …> --vykhid <тека> [--bez-indra] [--storinky 1-5]
        <назва>.txt — текст за сторінками; <назва>.sumnivni.md — що перевірити; <назва>_vyrizky/ — рядки скану з
        сумнівними місцями. Код 1 — частину сторінок не прочитано.
  vstanovyty       окреме середовище Python з indra-ocr і моделі (≈36 МБ) у ~/.cache/sdi-ocr
  stan             чи готова Indra

Indra встановлюється сама під час першого читання в чаті (теки між чатами не зберігаються). Не вдалося — читає лише Tesseract, про
що сказано у виводі й у переліку сумнівних місць; повторна команда спробує ще раз. SDI_OCR_BEZ_INDRA=1 — не встановлювати.

Що в переліку: рукопис і штампи (рядки з низькою впевненістю Indra), числа, дати, номери справ та ініціали, які дві
програми прочитали по-різному, слова з великої літери з різним написанням, сторінки, де одна з програм майже нічого не
побачила. Порожній перелік не означає, що помилок немає: обидві програми можуть помилитися однаково.
Латинські літери-двійники в українських словах («Mиколаївна», «O.A.») виправляються автоматично; римські числа,
адреси й іншомовні назви не змінюються.

Моделі Indra — ліцензія OpenRAIL-M зі змінами (обмеження для організацій із доходом чи залученим фінансуванням понад 5 млн
доларів США); рішення власника про застосування — № 491. Сторінки обробляються локально й нікуди не надсилаються.
"""
import argparse
import difflib
import glob
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter

VERSIIA = '1.1'
PAKET = 'indra-ocr==1.3.1'
MODEL = 'datalab-to/indra-ocr'
REVIZIIA = 'a04fa100e778192aa54d040a983983c6d3ee4ce5'   # v1.2.0 — набір, з яким працює indra-ocr 1.3.1
RELIZ = 'https://github.com/viacheslavpleskach-cpu/sdi-tools/releases/download/ocr-modeli-v1.2.0/indra-modeli-v1.2.0.tar'
HF = f'https://huggingface.co/{MODEL}/resolve/{REVIZIIA}/'
PAKETY = ('onnxruntime', 'numpy', 'cv2', 'pypdfium2')   # є в середовищі — не завантажувати вдруге
# Без моделей для китайського, японського, корейського, арабського, індійських письмен і формул: на 39 сканованих
# сторінках друк прочитано так само, як повним набором (різниця — у трьох рядках рукопису й плям).
FAILY = {   # файл: (байтів, SHA-256)
    'config.json': (703, '8d23884924b5ee9f6a1eb33e477b6b367d1a6da2d2a007fab7323008b4c189a8'),
    'det.onnx': (389948, 'f2bd4cba23e9c328cf7ec824634e423e191a2c6aacbbf35c62bd79dd70f62f59'),
    'hw.onnx': (191005, 'a93343c37e5566669252b718145bc6419b359a3bc44c4e22121a12a6d76fec4a'),
    'lm.npz': (15375436, 'c5846a4fd7b56419a75d9555a8372fcacf922e88b7b5bf514658f16614f8b6de'),
    'meta.json': (212035, '8c28c6f0aeb81fa23b39ba4e5a89279a19755719fde5b948e0c8dacd71700115'),
    'order.onnx': (3025760, '39e88629bca761896834379e33e65ffbf5a4b92bb937d60a73797cf8d23a7fc0'),
    'orient.onnx': (371802, '20eaf670f55a7cf9facfe1bdd6c7b8e40be75bbf4d48a3df43f66aa3bbd874fd'),
    'rec.onnx': (5040846, 'f70335cbbe4162130a414d6c360857f05b6380d4f9af5d8980685508be7bb0f7'),
    'rec_hw.onnx': (5073807, '727feec5fa3f0258e74194e55a6904b9d588a0943e79496b09db24602c9c489b'),
    'rotcls.onnx': (58060, 'bcc035ac8b60696b1464e6c10d9eaa3e51a8f725617849dd3e1be00fd96c5bcd'),
    'script.onnx': (191630, 'b6ce4e926e19c243faaf37bd46880398bf2cb4ae56a29e1177a3b017c1280e36'),
    'table_verify.json': (6407, '3aa1e21044109c17d46842f8306b68c4919e506840fa3a76ba071ca2c850edd9'),
    'tsr_refine.onnx': (472688, '742c4f35c44935f723e24ec0d41361b0ac7d8de72372c0812a9730356db34f8e'),
    'tsr_rel.onnx': (5632014, '013cc764c34978cf762c59e1c774f643112b8afd7a3409a1ae840da0ff8f59fc'),
    'tsr_split.onnx': (1521197, '1df1e71a0da41251d3da15f1e61b9426ab9b83454674e8a5f43ac1461d309454'),
}
PORTSIIA = 24           # сторінок за один запуск Indra: перерваний запуск утрачає не більше порції
NYZKA = 0.92            # нижча впевненість рядка — рукопис, штамп, пляма (на 39 сторінках друк — понад 0,95)
DPI = 200               # Indra на 150 dpi помиляється частіше (0,97 % проти 0,58 %), Tesseract — однаково


def kesh():
    return os.environ.get('SDI_OCR_KESH') or os.path.join(os.path.expanduser('~'), '.cache', 'sdi-ocr')


def shliakhy():
    k = kesh()
    return os.path.join(k, 'venv', 'bin', 'indra-ocr'), os.path.join(k, 'modeli-' + REVIZIIA[:8]), os.path.join(k, 'gotovo.json')


# ---------------------------------------------------------------- встановлення
def rozmir(f):
    return os.path.getsize(f) if os.path.exists(f) else -1


def hotova():
    indra, modeli, gotovo = shliakhy()
    try:
        with open(gotovo, encoding='utf-8') as f:
            g = json.load(f)
    except (OSError, ValueError):
        return False
    return (isinstance(g, dict) and g.get('paket') == PAKET and g.get('reviziia') == REVIZIIA and os.path.exists(indra)
            and all(rozmir(os.path.join(modeli, x)) == n for x, (n, _) in FAILY.items()))


def tsilyi(teka, nazva):
    """Файл моделі є і збігається за SHA-256."""
    f = os.path.join(teka, nazva)
    if rozmir(f) != FAILY[nazva][0]:
        return False
    with open(f, 'rb') as x:
        return hashlib.sha256(x.read()).hexdigest() == FAILY[nazva][1]


def pauza(chas, sproba):
    """Скільки чекати: сайт називає час сам (Retry-After), інакше — зростаюча пауза."""
    return min(120, (int(chas) if str(chas or '').isdigit() else 10) + 5 + 10 * sproba)


def zavantazhyty(url, kudy, sprob=4, spaty=time.sleep):
    """'' або причина. Повтор — лише для тимчасових помилок (408, 429, 5xx, обрив); 403 і 404 — одразу причина."""
    prychyna = ''
    for i in range(sprob):
        chas = None
        try:
            zapyt = urllib.request.Request(url, headers={'User-Agent': 'sdi-tools ocr_spilne'})
            with urllib.request.urlopen(zapyt, timeout=120) as r, open(kudy + '.part', 'wb') as f:
                shutil.copyfileobj(r, f)
            os.replace(kudy + '.part', kudy)
            return ''
        except urllib.error.HTTPError as e:
            prychyna, tymchasova = f'HTTP {e.code}', e.code in (408, 429) or e.code >= 500
            chas = e.headers.get('Retry-After') if e.headers else None
        except (urllib.error.URLError, OSError) as e:
            prychyna = str(getattr(e, 'reason', e))
            tymchasova = 'Forbidden' not in prychyna                 # відмова проксі середовища — не тимчасова
        if not tymchasova or i == sprob - 1:
            break
        spaty(pauza(chas, i))
    return prychyna


def modeli_z_relizu(teka, spaty):
    """Один архів з релізу sdi-tools; беруться лише відомі файли потрібного розміру, без тек і посилань."""
    arkhiv = os.path.join(teka, 'modeli.tar')
    prychyna = zavantazhyty(RELIZ, arkhiv, sprob=2, spaty=spaty)
    if prychyna:
        return prychyna
    try:
        with tarfile.open(arkhiv) as t:
            for ch in t.getmembers():
                if ch.isfile() and ch.name in FAILY and ch.size == FAILY[ch.name][0]:
                    with open(os.path.join(teka, ch.name), 'wb') as f:
                        shutil.copyfileobj(t.extractfile(ch), f)
    except (tarfile.TarError, OSError) as e:
        return f'архів не прочитано: {e}'
    finally:
        os.remove(arkhiv)
    return ''


def modeli_na_mistse(teka, spaty):
    """'' або причина, чому набору немає."""
    os.makedirs(teka, exist_ok=True)
    if all(tsilyi(teka, x) for x in FAILY):
        return ''
    reliz = modeli_z_relizu(teka, spaty)
    for x in FAILY:
        if tsilyi(teka, x):
            continue
        prychyna = zavantazhyty(HF + x, os.path.join(teka, x), spaty=spaty)
        if prychyna or not tsilyi(teka, x):
            return (f'моделі не завантажено: реліз sdi-tools — {reliz or "файли не збігаються"}; '
                    f'huggingface.co, {x} — {prychyna or "SHA-256 не збігається"}')
    return ''


def vstanovyty(spaty=time.sleep):
    """(True, '') або (False, причина)."""
    if hotova():
        return True, ''
    indra, modeli, gotovo = shliakhy()
    os.makedirs(kesh(), exist_ok=True)
    if not os.path.exists(indra):
        svoi = all(importlib.util.find_spec(x) for x in PAKETY)
        venv, pip = os.path.join(kesh(), 'venv'), os.path.join(os.path.dirname(indra), 'pip')
        for k in ([sys.executable, '-m', 'venv', '--clear', *(['--system-site-packages'] if svoi else []), venv],
                  [pip, 'install', '-q', '--disable-pip-version-check', *(['--no-deps'] if svoi else []), PAKET]):
            r = subprocess.run(k, capture_output=True, text=True)
            if r.returncode:
                return False, 'не встановлено пакет indra-ocr: ' + (r.stderr or r.stdout or '').strip()[-300:]
    prychyna = modeli_na_mistse(modeli, spaty)
    if prychyna:
        return False, prychyna
    with open(gotovo + '.tmp', 'w', encoding='utf-8') as f:
        json.dump({'paket': PAKET, 'reviziia': REVIZIIA}, f)
    os.replace(gotovo + '.tmp', gotovo)
    return True, ''


def pidhotuvaty(bez_indra=False):
    """(чи читати Indra, пояснення): причина — для виводу й переліку сумнівних місць, а не мовчазний перехід."""
    if bez_indra or os.environ.get('SDI_OCR_BEZ_INDRA') == '1':
        return False, 'Indra вимкнено'
    ie, prychyna = vstanovyty()
    return ie, prychyna


# ---------------------------------------------------------------- читання
def tesseract(pg, dpi=None):
    """Текст сторінки або None; кеш — поруч, <сторінка>.txt."""
    if os.path.exists(pg + '.txt'):
        with open(pg + '.txt', encoding='utf-8') as f:
            return f.read()
    cmd = ['tesseract', pg, '-', '-l', 'ukr', '--psm', '3'] + (['--dpi', str(dpi)] if dpi else [])
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        return None
    with open(pg + '.tmp', 'w', encoding='utf-8') as f:
        f.write(r.stdout)
    os.replace(pg + '.tmp', pg + '.txt')
    return r.stdout


def indra_kesh(pg):
    return pg + '.indra.json'


def indra_zapysane(pg):
    """{'riadky': [{'t', 'c', 'r'}], 'povorot'} або None."""
    try:
        with open(indra_kesh(pg), encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) and isinstance(d.get('riadky'), list) else None


def rozibraty(zapys):
    """Сторінка з виводу indra-ocr --format json → наш формат кешу."""
    riadky = [{'t': l['text'], 'c': round(float(l['conf']), 3), 'r': [round(x) for x in l['box']]}
              for l in zapys['lines'] if l.get('text', '').strip()]
    return {'riadky': riadky, 'povorot': zapys.get('rotation') or 0}


def indra(storinky, iadra=1):
    """Читає сторінки порціями й кладе поруч <сторінка>.indra.json; повертає непрочитані."""
    prohrama, modeli, _ = shliakhy()
    cherha = [p for p in storinky if indra_zapysane(p) is None]
    for i in range(0, len(cherha), PORTSIIA):
        portsiia = cherha[i:i + PORTSIIA]
        r = subprocess.run([prohrama, '--mode', 'ocr', '--format', 'json', '--no-math', '--keep-furniture', '--cores', str(iadra),
                            '--model-dir', modeli, *portsiia], capture_output=True, text=True)
        for ln in (r.stdout or '').splitlines():
            try:
                z = json.loads(ln)
                pg, d = z['file'], rozibraty(z)
            except (ValueError, KeyError, TypeError):
                continue
            if pg not in portsiia:
                continue
            with open(indra_kesh(pg) + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(d, f, ensure_ascii=False)
            os.replace(indra_kesh(pg) + '.tmp', indra_kesh(pg))
    return [p for p in storinky if indra_zapysane(p) is None]


# ---------------------------------------------------------------- абетка
LAT, KYR = 'ABCEHIKMOPTXaceiopxyi', 'АВСЕНІКМОРТХасеіорхуі'
U_KYR, U_LAT = dict(zip(LAT, KYR)), dict(zip(KYR, LAT))
SLOVO = re.compile(r"[^\W\d_]+(?:['’ʼ`][^\W\d_]+)*")
RYMSKE = re.compile(r'^[IVXLCDMІХСМ]+$')


def _kyr(c):
    return 'Ѐ' <= c <= 'ӿ'


def _lat(c):
    return c.isascii() and c.isalpha()


def slovo_abetka(s):
    """Слово з двома абетками → одна; None — вирішити за самим словом не можна (усі літери — двійники)."""
    lat, kyr = [c for c in s if _lat(c)], [c for c in s if _kyr(c)]
    if not lat:
        return s
    if RYMSKE.match(s) and len(s) > 1 and not set(s) <= set('СМCM'):
        return ''.join(U_LAT.get(c, c) for c in s)                   # «VIІ» → «VII»
    lat_dv, kyr_dv = all(c in U_KYR for c in lat), all(c in U_LAT for c in kyr)
    if not kyr:
        return None if lat_dv else s                                 # «OAO», «KoMy» — вирішує оточення; «Nokia» — латиниця
    if lat_dv:
        return ''.join(U_KYR.get(c, c) for c in s)                   # «Mиколаївна»
    if kyr_dv:
        return ''.join(U_LAT.get(c, c) for c in s)                   # «іPhone» з кириличною «і»
    return s


def vypravyty_abetku(t):
    """Рядок з виправленими літерами-двійниками. Слова з самих латинських двійників («O.A.», «KoMy») переводяться в
    кирилицю, лише якщо рядок український, і не всередині адрес, пошти чи номерів."""
    kyr, lat = sum(map(_kyr, t)), sum(map(_lat, t))
    ukr = kyr > 2 * lat
    def zamina(m):
        s = m.group(0)
        n = slovo_abetka(s)
        if n is not None:
            return n
        do, pislia = t[max(0, m.start() - 1):m.start()], t[m.end():m.end() + 1]
        if not ukr or do in tuple('/@_') and do or pislia in tuple('/@_') and pislia or do.isdigit():
            return s
        if RYMSKE.match(s) and pislia != '.':
            return s                                                 # «I», «X», «CC» — може бути римське число
        return ''.join(U_KYR.get(c, c) for c in s)
    return SLOVO.sub(zamina, t)


def tekst_indra(d):
    return '\n'.join(vypravyty_abetku(r['t']) for r in d['riadky'])


# ---------------------------------------------------------------- порівняння двох читань
CHYSLO = re.compile(r'\d(?:[\d/.:\-–]*\d)?')
INIT = re.compile(r'(?<![\w.])([^\W\d_]|[013])\.\s?([^\W\d_]|[013])\.')
VELYKE = re.compile(r"(?<![\w’'])[А-ЩЬЮЯІЇЄҐ][а-щьюяіїєґ’']{3,}(?![\w’'])")
SKHOZHI = str.maketrans({**U_KYR, '0': 'О', '1': 'І', '3': 'З'})


def initsialy(t):
    return [f'{m.group(1)}.{m.group(2)}.' for m in INIT.finditer(t)]


def _init(s):
    return s.translate(SKHOZHI).upper()


def bez_initsialiv(t):
    return INIT.sub(' ', t)


def chysla(t, spysky=False):
    """Числа без номерів пунктів на початку рядка («49. …»): їх Tesseract часто відриває від тексту."""
    rez = []
    for ln in bez_initsialiv(t).split('\n'):
        if not spysky:
            ln = re.sub(r'^\s*\d{1,3}(?:\.\d{1,2})*[.)]?(?=\s|$)', ' ', ln)
        rez += [x.replace('–', '-') for x in CHYSLO.findall(ln)]
    return rez


def _napys(s):
    s = unicodedata.normalize('NFC', s).lower()
    return re.sub("[’'ʼ`]", '', s).replace('ґ', 'г')


def velyki(t):
    return [x for x in VELYKE.findall(t)]


def blyzkyi(x, inshi, porih):
    b = [(difflib.SequenceMatcher(None, x, y).ratio(), y) for y in inshi]
    b = max(b, default=(0, ''))
    return b[1] if b[0] >= porih else ''


def sumnivni(d, tess):
    """Перелік місць сторінки для звірки: [{'vyd', 'indra', 'tess', 'riadok', 'r'}]; tess — текст Tesseract або None."""
    rez = []
    riadky = [(vypravyty_abetku(r['t']), r) for r in d['riadky']]
    druk = []
    for t, r in riadky:
        if r['c'] < NYZKA and len(re.findall(r'\w', t)) >= 2:
            rez.append({'vyd': 'рукопис або штамп', 'indra': t, 'tess': '', 'riadok': t, 'r': r['r']})
        else:
            druk.append((t, r))
    if tess is None:
        return rez + [{'vyd': 'сторінка', 'indra': '', 'tess': 'не прочитав', 'riadok': 'порівняти нема з чим', 'r': None}]
    ves = '\n'.join(t for t, _ in riadky)
    di, dt = len(re.findall(r'\w', ves)), len(re.findall(r'\w', tess))
    if max(di, dt) > 200 and min(di, dt) < 0.75 * max(di, dt):
        rez.append({'vyd': 'сторінка', 'indra': f'{di} літер і цифр', 'tess': f'{dt} літер і цифр',
                    'riadok': 'одна з програм пропустила частину сторінки', 'r': None})

    def porivniaty(vyd, vytiah, vytiah_t, porih, kliuch=lambda x: x):
        napysy = {kliuch(x): x for x in vytiah_t(tess)}                # як саме прочитав Tesseract — для переліку
        u_tess = Counter(kliuch(x) for x in vytiah_t(tess))
        zaivi = Counter(u_tess)
        zaivi.subtract(Counter(kliuch(x) for t, _ in riadky for x in vytiah(t)))
        zaivi = [x for x, n in zaivi.items() if n > 0]
        for t, r in druk:
            for x in vytiah(t):
                if u_tess[kliuch(x)] > 0:
                    u_tess[kliuch(x)] -= 1
                    continue
                y = blyzkyi(kliuch(x), zaivi, porih)
                if y:
                    zaivi.remove(y)
                if vyd == 'слово' and not y:
                    continue                                         # саме Tesseract розсипав слово — не показувати
                rez.append({'vyd': vyd, 'indra': x, 'tess': napysy.get(y, ''), 'riadok': t, 'r': r['r']})
        return zaivi

    zaivi = porivniaty('число', chysla, lambda s: chysla(s, spysky=True), 0.5)
    for x in zaivi:
        if len(re.sub(r'\D', '', x)) >= 4 and x not in ves:          # велике число бачить лише Tesseract — можливо, Indra пропустила
            rez.append({'vyd': 'число', 'indra': '', 'tess': x, 'riadok': kontekst(tess, x), 'r': None})
    porivniaty('ініціали', initsialy, initsialy, 0.5, _init)
    porivniaty('слово', velyki, velyki, 0.75, _napys)
    return rez


def kontekst(t, x, n=45):
    i = t.find(x)
    return re.sub(r'\s+', ' ', t[max(0, i - n):i + len(x) + n]).strip() if i >= 0 else ''


def zvesty(pg, tess):
    """(текст сторінки, сумнівні місця) за двома читаннями; без Indra — текст Tesseract і порожній перелік."""
    d = indra_zapysane(pg)
    if d is None:
        return tess, []
    t, s = tekst_indra(d), sumnivni(d, tess)
    if tess is not None and len(t.strip()) < 0.6 * len(tess.strip()) and len(tess.strip()) > 300:
        return tess, s                                               # Indra пропустила більшість сторінки; у переліку це названо
    return t, s


# ---------------------------------------------------------------- вивід
def vyrizky(pg, misca, vykhid):
    """Рядки скану із сумнівними місцями одним зображенням, зверху вниз; '' — вирізати нема чого."""
    ramky = []
    for m in misca:
        if m['r'] and m['r'] not in ramky:
            ramky.append(m['r'])
    if not ramky:
        return ''
    from PIL import Image
    im = Image.open(pg).convert('L')
    smuhy = []
    for x0, y0, x1, y1 in sorted(ramky, key=lambda r: r[1]):
        h = max(12, (y1 - y0) // 2)
        smuhy.append(im.crop((max(0, x0 - 40), max(0, y0 - h), min(im.width, x1 + 40), min(im.height, y1 + h))))
    v = Image.new('L', (max(s.width for s in smuhy), sum(s.height + 10 for s in smuhy)), 128)
    y = 0
    for s in smuhy:
        v.paste(s, (0, y))
        y += s.height + 10
    os.makedirs(os.path.dirname(vykhid), exist_ok=True)
    v.save(vykhid)
    return vykhid


def _kl(s):
    return re.sub(r'\s+', ' ', str(s)).replace('|', '\\|').strip() or '—'


def zvit(nazva, misca, prychyna=''):
    """Markdown: misca — [(файл, сторінка, місце, шлях вирізки)]."""
    L = [f'# Перевірити за зображенням: {nazva}', '']
    if prychyna:
        L += [f'**Друге читання не виконано: {prychyna}. Текст — лише Tesseract; усі реквізити звірити із зображенням.**', '']
    if not misca:
        return '\n'.join(L + ['Розбіжностей між двома читаннями немає. Це не доводить, що помилок немає.' if not prychyna else '', ''])
    L += ['Рукопис і штампи тут прочитано ненадійно: реквізити з них брати лише із зображення.', '',
          '| Файл, стор. | Що | Indra | Tesseract | Рядок | Вирізка |', '|---|---|---|---|---|---|']
    for f, n, m, v in misca:
        L.append(f"| {_kl(f)}, {n} | {m['vyd']} | {_kl(m['indra'])} | {_kl(m['tess'])} | {_kl(m['riadok'])[:160]} | {_kl(v)} |")
    return '\n'.join(L) + '\n'


# ---------------------------------------------------------------- команди
def storinky_z(diapazon, vsoho):
    if not diapazon:
        return list(range(1, vsoho + 1))
    rez = set()
    for ch in diapazon.split(','):
        m = re.fullmatch(r'\s*(\d+)(?:-(\d+))?\s*', ch)
        if not m:
            sys.exit(f'--storinky: незрозуміло «{ch}» (приклад: 1-5,8)')
        rez.update(range(int(m[1]), int(m[2] or m[1]) + 1))
    return sorted(n for n in rez if 1 <= n <= vsoho)


def zobrazhennia(fail, tmp):
    """Зображення сторінок файла; [] — не прочитано."""
    if not fail.lower().endswith('.pdf'):
        kopiia = os.path.join(tmp, 'p-1.png')
        if not os.path.exists(kopiia):
            from PIL import Image
            Image.open(fail).convert('L').save(kopiia)
        return [kopiia]
    if not os.path.exists(os.path.join(tmp, 'RENDER')):
        r = subprocess.run(['pdftoppm', '-r', str(DPI), '-gray', '-png', fail, os.path.join(tmp, 'p')], capture_output=True, text=True)
        if r.returncode:
            return []
        open(os.path.join(tmp, 'RENDER'), 'w').close()
    return sorted(glob.glob(os.path.join(tmp, 'p-*.png')), key=lambda x: int(re.search(r'-(\d+)\.png$', x)[1]))


def cmd_chytaty(a):
    ie, prychyna = pidhotuvaty(a.bez_indra)
    if not ie:
        print(f'УВАГА: {prychyna} — читає лише Tesseract')
    os.makedirs(a.vykhid, exist_ok=True)
    kod, nazvy = 0, Counter()
    for fail in a.faily:
        if not os.path.isfile(fail):
            print(f'{fail}: файла немає'); kod = 1
            continue
        nazva = os.path.splitext(os.path.basename(fail))[0]
        nazvy[nazva] += 1
        if nazvy[nazva] > 1:
            nazva += f'_{nazvy[nazva]}'
        tmp = os.path.join(a.vykhid, '.ocr', nazva)
        mitka = json.dumps([os.path.getsize(fail), os.path.getmtime(fail), DPI])
        if os.path.exists(tmp) and (not os.path.exists(tmp + '/FAIL') or open(tmp + '/FAIL', encoding='utf-8').read() != mitka):
            shutil.rmtree(tmp)                                       # інший файл з тією самою назвою
        os.makedirs(tmp, exist_ok=True)
        with open(tmp + '/FAIL', 'w', encoding='utf-8') as f:
            f.write(mitka)
        vsi = zobrazhennia(fail, tmp)
        if not vsi:
            print(f'{fail}: сторінки не прочитано (пошкоджений або захищений PDF)'); kod = 1
            continue
        nomery = storinky_z(a.storinky, len(vsi))
        pgs = [vsi[n - 1] for n in nomery]
        bez = indra(pgs, iadra=os.cpu_count() or 1) if ie else []
        chastyny, misca, vtracheno = [], [], []
        for n, pg in zip(nomery, pgs):
            t, s = zvesty(pg, tesseract(pg, DPI))
            if t is None:
                vtracheno.append(n)
                continue
            v = vyrizky(pg, s, os.path.join(a.vykhid, nazva + '_vyrizky', f'{n:03d}.png')) if s else ''
            misca += [(nazva, n, m, os.path.relpath(v, a.vykhid) if v and m['r'] else '') for m in s]
            chastyny.append(f'===== {os.path.basename(fail)} стор. {n} =====\n{t.strip()}\n')
        with open(os.path.join(a.vykhid, nazva + '.txt'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(chastyny))
        prych = prychyna if not ie else (f'Indra не прочитала сторінок: {len(bez)}' if bez else '')
        with open(os.path.join(a.vykhid, nazva + '.sumnivni.md'), 'w', encoding='utf-8') as f:
            f.write(zvit(nazva, misca, prych))
        print(f'{nazva}: сторінок {len(chastyny)} із {len(nomery)}, перевірити місць — {len(misca)}'
              + (f'; Indra не прочитала сторінок: {len(bez)}' if bez else '')
              + (f'; НЕ ПРОЧИТАНО сторінки {", ".join(map(str, vtracheno))}' if vtracheno else ''))
        kod = 1 if vtracheno else kod
    return kod


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='komanda', required=True)
    c = s.add_parser('chytaty')
    c.add_argument('faily', nargs='+')
    c.add_argument('--vykhid', required=True)
    c.add_argument('--bez-indra', action='store_true')
    c.add_argument('--storinky')
    s.add_parser('vstanovyty')
    s.add_parser('stan')
    a = p.parse_args(argv)
    if a.komanda == 'chytaty':
        return cmd_chytaty(a)
    if a.komanda == 'vstanovyty':
        ie, prychyna = vstanovyty()
        print('Indra готова: ' + kesh() if ie else prychyna)
        return 0 if ie else 1
    print('Indra готова' if hotova() else 'Indra не встановлено')
    return 0


if __name__ == '__main__':
    sys.exit(main())
