"""Безпечне розпакування архівів ZIP і 7z для скриптів sdi-tools.

Автор: В'ячеслав Плескач. Версія 1.0 (06.12.2026; зовнішній аудит, № 22).

Що перевіряється до запису на диск:
- шлях кожного члена архіву: заборонено абсолютні шляхи, букви дисків, «..», символічні посилання;
- кількість файлів і загальний обсяг після розпакування (ліміти задає скрипт, що викликає);
- коефіцієнт стиснення члена (захист від zip-бомб) і вільне місце на диску;
- для ZIP обсяг рахується ще й під час запису, тож хибний заголовок не допоможе обійти ліміт.
Для 7z потрібен py7zr не старіший за 1.1.4 (виправлення шляхів і symlink-ланцюжків).

Використання:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # під python3 -I тека скрипта не в sys.path
    from bezpechne_rozpakuvannia import rozpakuvaty, PomylkaArkhivu
    rozpakuvaty(шлях, тека, maks_obsiah=20 * 2**30, maks_failiv=500_000)
Помилка — виняток PomylkaArkhivu з поясненням українською; тека може лишитися частково заповненою,
тож скрипт, що викликає, має її прибрати.
"""
import os
import re
import shutil
import stat
import zipfile

GiB = 2 ** 30
MiB = 2 ** 20


class PomylkaArkhivu(Exception):
    pass


def _bezpechnyi_shliakh(imia, teka):
    """Повертає повний шлях члена всередині теки або піднімає PomylkaArkhivu."""
    n = imia.replace('\\', '/')
    if not n or n.startswith('/') or re.match(r'^[A-Za-z]:', n) or '\x00' in n:
        raise PomylkaArkhivu(f'Недопустимий шлях в архіві: {imia!r}')
    chastyny = [c for c in n.split('/') if c not in ('', '.')]
    if any(c == '..' for c in chastyny):
        raise PomylkaArkhivu(f'Шлях в архіві виходить за межі теки: {imia!r}')
    koren = os.path.realpath(teka)
    p = os.path.realpath(os.path.join(koren, *chastyny)) if chastyny else koren
    if p != koren and not p.startswith(koren + os.sep):
        raise PomylkaArkhivu(f'Шлях в архіві виходить за межі теки: {imia!r}')
    return p


def _misce(teka, potribno):
    os.makedirs(teka, exist_ok=True)
    vilno = shutil.disk_usage(teka).free
    if potribno > vilno - GiB:
        raise PomylkaArkhivu(f'Замало місця на диску: архів після розпакування займе {potribno / GiB:.1f} ГБ, '
                             f'вільно {vilno / GiB:.1f} ГБ (потрібен запас 1 ГБ)')


def perevirka_zip(z, maks_obsiah, maks_failiv, maks_koef):
    chleny = [i for i in z.infolist() if not i.is_dir()]
    if len(chleny) > maks_failiv:
        raise PomylkaArkhivu(f'В архіві {len(chleny)} файлів — більше за ліміт {maks_failiv}')
    vsogo = 0
    for i in chleny:
        if stat.S_ISLNK(i.external_attr >> 16):
            raise PomylkaArkhivu(f'Символічне посилання в архіві: {i.filename!r}')
        if i.file_size > MiB and i.compress_size and i.file_size / i.compress_size > maks_koef:
            raise PomylkaArkhivu(f'Підозрілий коефіцієнт стиснення ({i.file_size // max(i.compress_size, 1)}:1) '
                                 f'у {i.filename!r} — можлива zip-бомба')
        vsogo += i.file_size
    if vsogo > maks_obsiah:
        raise PomylkaArkhivu(f'Обсяг архіву після розпакування {vsogo / GiB:.1f} ГБ — більше за ліміт {maks_obsiah / GiB:.1f} ГБ')
    return chleny, vsogo


def rozpakuvaty_zip(shliakh, teka, maks_obsiah=20 * GiB, maks_failiv=500_000, maks_koef=200, imia=None):
    """Розпаковує ZIP у теку. imia(info) -> відносний шлях (напр., для перекодування імен); None — як в архіві."""
    with zipfile.ZipFile(shliakh) as z:
        chleny, vsogo = perevirka_zip(z, maks_obsiah, maks_failiv, maks_koef)
        _misce(teka, vsogo)
        zapysano = 0
        for i in chleny:
            p = _bezpechnyi_shliakh(imia(i) if imia else i.filename, teka)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with z.open(i) as src, open(p, 'wb') as dst:
                while True:
                    b = src.read(MiB)
                    if not b:
                        break
                    zapysano += len(b)
                    if zapysano > maks_obsiah:
                        raise PomylkaArkhivu(f'Під час розпакування перевищено ліміт {maks_obsiah / GiB:.1f} ГБ')
                    dst.write(b)
    return len(chleny), zapysano


def py7zr_bezpechnyi():
    try:
        import py7zr
    except ImportError:
        raise PomylkaArkhivu('Немає пакета «py7zr». Встановіть залежності окремою командою: bash get.sh '
                             '(або python3 -m pip install -q --break-system-packages "py7zr>=1.1.4")')
    v = tuple(int(x) for x in re.findall(r'\d+', py7zr.__version__)[:3])
    if v < (1, 1, 4):   # CVE-2026-23879 (виправлено в 1.1.3) і неповне виправлення symlink-ланцюжків (1.1.4)
        raise PomylkaArkhivu(f'py7zr {py7zr.__version__} має відомі вразливості розпакування; '
                             'потрібна версія 1.1.4 або новіша: bash get.sh')
    return py7zr


def rozpakuvaty_7z(shliakh, teka, maks_obsiah=20 * GiB, maks_failiv=500_000, maks_koef=200):
    py7zr = py7zr_bezpechnyi()
    with py7zr.SevenZipFile(shliakh) as z:
        chleny = [f for f in z.list() if not f.is_directory]
        if len(chleny) > maks_failiv:
            raise PomylkaArkhivu(f'В архіві {len(chleny)} файлів — більше за ліміт {maks_failiv}')
        vsogo = 0
        for f in chleny:
            if f.is_symlink:
                raise PomylkaArkhivu(f'Символічне посилання в архіві: {f.filename!r}')
            _bezpechnyi_shliakh(f.filename, teka)
            vsogo += f.uncompressed or 0
        if vsogo > maks_obsiah:
            raise PomylkaArkhivu(f'Обсяг архіву після розпакування {vsogo / GiB:.1f} ГБ — більше за ліміт {maks_obsiah / GiB:.1f} ГБ')
        stysnuto = os.path.getsize(shliakh)
        if vsogo > MiB and vsogo / max(stysnuto, 1) > maks_koef:
            raise PomylkaArkhivu(f'Підозрілий коефіцієнт стиснення архіву ({vsogo // max(stysnuto, 1)}:1) — можлива бомба')
        _misce(teka, vsogo)
        z.extractall(teka)
    # контроль після розпакування: заголовок 7z міг занизити обсяг
    fakt = sum(os.path.getsize(os.path.join(d, n)) for d, _, ff in os.walk(teka) for n in ff)
    if fakt > maks_obsiah:
        raise PomylkaArkhivu(f'Після розпакування обсяг {fakt / GiB:.1f} ГБ — більше за ліміт {maks_obsiah / GiB:.1f} ГБ')
    return len(chleny), fakt


def rozpakuvaty(shliakh, teka, **limity):
    """ZIP або 7z — за сигнатурою файла."""
    with open(shliakh, 'rb') as f:
        sig = f.read(6)
    if sig.startswith(b'7z\xbc\xaf'):
        return rozpakuvaty_7z(shliakh, teka, **limity)
    if sig.startswith(b'PK'):
        return rozpakuvaty_zip(shliakh, teka, **limity)
    raise PomylkaArkhivu(f'Невідомий формат архіву: {os.path.basename(shliakh)}')
