#!/usr/bin/env python3
"""Спільна перевірка кешу і блок «межі перевірки» для stan_poshuk.py, protokoly_poshuk.py, potochni_dani.py.

Автор: В'ячеслав Плескач. Версія 1.1.0 (21.12.2026; аудит ЄДРСР, рецензія раунду 3, № 48): stan_keshu звіряє SHA-256
файла із записом версії, коли сума записана, — інакше «пошкоджений». Версія 1.0.0 (20.12.2026; незалежний аудит ЄДРСР, № 26; реєстр пропозицій, запис 188).

Навіщо. До цього модуля кеш кожного скрипта перевірявся по-своєму: стан — лише «розмір > 0», протоколи — лише
наявність файла, поточні файли ДСА — збіг рядка версії (зокрема порожнього рядка з порожнім), а попередня копія
видалялася до завантаження нової. Тепер:

  * версія кешованого файла записана поруч із ним (<файл>.versiia.json: версія джерела, джерело, SHA-256, розмір,
    час завантаження); кеш без такого запису або джерело, що не повідомило версії, — явний стан «версія невідома»,
    а не мовчазний збіг;
  * формат перевіряється і після завантаження (повністю: обрізаний gzip/xz/parquet, ZIP без центрального каталогу,
    сторінка HTML замість файла), і перед повторним використанням (швидко: заголовок і кінець файла);
  * хеш і розмір — коли їх повідомляє джерело (реліз GitHub: size і digest sha256);
  * нова версія завантажується в тимчасовий файл і замінює стару лише після перевірки (os.replace); якщо завантаження
    не вдалося, остання справна копія лишається і використовується з позначкою віку;
  * блок mezhi_perevirky — як у edrsr.py 4.3.0: що запитано, що перевірено, чого не підтверджено і чому, стан кожного
    файла кешу. Порожній список попереджень не означає повної перевірки — повноту показує поле «povna».

Сам не запускається.
"""
import datetime as dt
import hashlib
import json
import lzma
import os
import sys
import time
import zipfile
import zlib

VERSIIA = '1.1.0'
SUFIKS = '.versiia.json'

# стани файла кешу (поле «stan» у mezhi_perevirky.kesh)
ZBIGAIETSIA = 'збігається з джерелом'
ZAVANTAZHENO = 'завантажено й перевірено'
NEVIDOMA = 'версія невідома'
ZASTARILA = 'застаріла копія (нову не отримано)'
LOKALNYI = 'локальний файл (--dir)'


class PomylkaKeshu(Exception):
    """Файл не пройшов перевірку (формат, розмір, хеш)."""


def sha256(path, blok=1 << 20):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(blok), b''):
            h.update(b)
    return h.hexdigest()


def perevir_format(path, vyd, povno=True, stovptsi=None):
    """→ None, якщо файл придатний, інакше причина. vyd: parquet | gzip | xz | zip_csv | tsv | json.
    povno=False — швидка перевірка перед повторним використанням (заголовок і кінець файла)."""
    try:
        rozmir = os.path.getsize(path)
    except OSError:
        return 'файла немає'
    if rozmir == 0:
        return 'порожній файл'
    with open(path, 'rb') as f:
        head = f.read(16)
        f.seek(max(0, rozmir - 16))
        tail = f.read(16)
    if head.lstrip()[:1] == b'<' and vyd != 'json':
        return 'замість файла — сторінка HTML (закритий доступ, ліміт або помилка сервера)'
    try:
        if vyd == 'parquet':
            if rozmir < 12 or head[:4] != b'PAR1':
                return 'не parquet (немає PAR1 на початку)'
            if tail[-4:] != b'PAR1':
                return 'parquet обрізаний (немає PAR1 у кінці)'
        elif vyd == 'gzip':
            if head[:2] != b'\x1f\x8b':
                return 'не gzip'
            if povno:
                _gzip_ochikuvanyi_kinets(path)
        elif vyd == 'xz':
            if head[:6] != b'\xfd7zXZ\x00':
                return 'не xz'
            if tail[-2:] != b'YZ':
                return 'xz обрізаний (немає кінцевої позначки YZ)'
            if povno:
                with lzma.open(path) as z:
                    while z.read(1 << 20):
                        pass
        elif vyd == 'zip_csv':
            if head[:2] != b'PK':
                return 'не ZIP'
            with zipfile.ZipFile(path) as z:      # обрізаний ZIP не має центрального каталогу — тут помилка
                csvs = [n for n in z.namelist() if n.lower().endswith('.csv')]
                if not csvs:
                    return 'у ZIP немає CSV'
                if stovptsi:
                    with z.open(csvs[0]) as fh:
                        p = _brak_stovptsiv(fh.readline(), stovptsi)
                        if p:
                            return p
                if povno:
                    bad = z.testzip()
                    if bad:
                        return f'у ZIP пошкоджено {bad}'
        elif vyd == 'tsv':
            with open(path, 'rb') as fh:
                pershyi = fh.readline()
            if b'\t' not in pershyi:
                return 'перший рядок не має табуляцій — не TSV/CSV набору'
            if stovptsi:
                p = _brak_stovptsiv(pershyi, stovptsi)
                if p:
                    return p
        elif vyd == 'json':
            with open(path, encoding='utf-8') as fh:
                json.load(fh)
        else:
            raise ValueError(f'невідомий вид файла {vyd}')
    except PomylkaKeshu as e:
        return str(e)
    except (zipfile.BadZipFile, lzma.LZMAError, zlib.error, EOFError, OSError, ValueError, UnicodeDecodeError) as e:
        return f'файл пошкоджений або обрізаний ({type(e).__name__}: {str(e)[:80]})'
    return None


def _gzip_ochikuvanyi_kinets(path):
    """Повне розпакування gzip потоком (кілька членів підряд дозволено); обрізаний — PomylkaKeshu."""
    with open(path, 'rb') as f:
        d = zlib.decompressobj(16 + zlib.MAX_WBITS)
        ochikuiu_chlen = False                       # після кінця члена далі може бути лише новий член
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            while b:
                ochikuiu_chlen = False
                d.decompress(b)
                if d.eof:
                    b = d.unused_data
                    d = zlib.decompressobj(16 + zlib.MAX_WBITS)
                    ochikuiu_chlen = True
                else:
                    b = b''
        if not (d.eof or ochikuiu_chlen):
            raise PomylkaKeshu('gzip обрізаний (немає кінця потоку)')


def _brak_stovptsiv(ryadok, stovptsi):
    h = ryadok.decode('utf-8', 'replace').lstrip('\ufeff')
    imena = {c.strip().strip('"').strip('\ufeff') for c in h.rstrip('\r\n').split('\t')}
    brak = [c for c in stovptsi if c not in imena]
    return f'немає стовпців {", ".join(brak)} — інша структура набору' if brak else None


def prochytaty_versiiu(path):
    """Запис версії поруч із файлом кешу; None — запису немає або він непридатний (тоді «версія невідома»)."""
    try:
        with open(path + SUFIKS, encoding='utf-8') as f:
            v = json.load(f)
        return v if isinstance(v, dict) else None
    except (OSError, ValueError):
        return None


def _zapysaty_versiiu(path, info):
    tmp = f'{path}{SUFIKS}.{os.getpid()}.part'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path + SUFIKS)


def pryiniaty(tmp, path, vyd, versiia=None, dzherelo='', sha256_ochik=None, rozmir=None, stovptsi=None, skrypt=''):
    """Перевіряє тимчасовий файл і лише тоді атомарно ставить його на місце path разом із записом версії.
    За будь-якої невідповідності tmp видаляється, path лишається попереднім, — PomylkaKeshu з причиною."""
    try:
        if rozmir is not None and os.path.getsize(tmp) != int(rozmir):
            raise PomylkaKeshu(f'розмір {os.path.getsize(tmp)} замість {rozmir} байт (обрив завантаження)')
        p = perevir_format(tmp, vyd, povno=True, stovptsi=stovptsi)
        if p:
            raise PomylkaKeshu(p)
        h = sha256(tmp)
        if sha256_ochik and h != sha256_ochik.lower().split(':')[-1]:
            raise PomylkaKeshu(f'SHA-256 {h[:12]}… не збігається з повідомленим джерелом {sha256_ochik.split(":")[-1][:12]}…')
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    info = {'versiia': versiia or None, 'dzherelo': dzherelo, 'sha256': h, 'rozmir': os.path.getsize(tmp),
            'zavantazheno': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'vyd': vyd,
            'skrypt': skrypt, 'kesh_perevirka': VERSIIA}
    try:                                            # старий запис версії — геть до заміни: збій між кроками дає
        os.remove(path + SUFIKS)                    # «версія невідома», а не чужу версію в нового файла
    except OSError:
        pass
    os.replace(tmp, path)
    _zapysaty_versiiu(path, info)
    return info


def stan_keshu(path, vyd, versiia_dzherela, stovptsi=None):
    """→ (стан, запис версії або None, причина). Стани: 'немає', 'пошкоджений', ZBIGAIETSIA, 'інша версія', NEVIDOMA."""
    if not os.path.exists(path):
        return 'немає', None, ''
    p = perevir_format(path, vyd, povno=False, stovptsi=stovptsi)
    if p:
        return 'пошкоджений', None, p
    info = prochytaty_versiiu(path)
    if info and info.get('sha256') and sha256(path) != info['sha256']:
        return 'пошкоджений', info, 'вміст не відповідає збереженій сумі SHA-256'
    if info is None or not info.get('versiia'):
        return NEVIDOMA, info, 'для кешованого файла версію не записано'
    if not versiia_dzherela:
        return NEVIDOMA, info, 'джерело не повідомило версії'
    if str(info['versiia']) == str(versiia_dzherela):
        return ZBIGAIETSIA, info, ''
    return 'інша версія', info, f'кеш — {info["versiia"]}, джерело — {versiia_dzherela}'


def vik(path):
    """Вік файла кешу людською мовою (за записом версії, а без нього — за часом зміни файла)."""
    info = prochytaty_versiiu(path) or {}
    try:
        t = dt.datetime.strptime(info['zavantazheno'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt.timezone.utc).timestamp()
        dzh = 'завантажено'
    except (KeyError, ValueError, TypeError):
        try:
            t = os.path.getmtime(path); dzh = 'файл змінено'
        except OSError:
            return 'вік невідомий'
    h = (time.time() - t) / 3600
    kiyiv = dt.datetime.fromtimestamp(t, dt.timezone(dt.timedelta(hours=2))).strftime('%d.%m.%Y %H:%M')
    return f'{dzh} {kiyiv} (≈{h:.0f} год тому)' if h < 72 else f'{dzh} {kiyiv} (≈{h / 24:.0f} дн. тому)'


class Mezhi:
    """Межі перевірки одного запуску — машинозчитувано (<out>.pidsumok.json) і текстом у кінці виводу."""

    def __init__(self, skrypt, versiia, komanda=''):
        self.skrypt, self.versiia, self.komanda = skrypt, versiia, komanda
        self.zapytano, self.pereviriano, self.ne_pidtverdzheno, self.kesh, self.poperedzhennia = {}, [], [], [], []

    def zapyt(self, **kw):
        self.zapytano.update({k: v for k, v in kw.items() if v not in (None, '', [], False)})

    def perevireno(self, tekst):
        if tekst not in self.pereviriano:
            self.pereviriano.append(tekst)

    def ne(self, tekst):
        if tekst not in self.ne_pidtverdzheno:
            self.ne_pidtverdzheno.append(tekst)

    def uvaga(self, tekst, druk=True):
        if tekst not in self.poperedzhennia:
            self.poperedzhennia.append(tekst)
            if druk:
                print(f'УВАГА: {tekst}', file=sys.stderr)

    def fail(self, path, stan, dzherelo='', versiia=None, prychyna=''):
        z = {'fail': os.path.basename(path), 'stan': stan, 'dzherelo': dzherelo,
             'versiia_dzherela': versiia or 'невідома'}
        if prychyna:
            z['prychyna'] = prychyna
        info = prochytaty_versiiu(path) if path and os.path.exists(path) else None
        if info and info.get('sha256'):
            z['sha256'] = info['sha256']
        if stan == ZASTARILA:
            z['vik'] = vik(path)
            self.ne(f'{os.path.basename(path)}: {stan}' + (f' — {prychyna}' if prychyna else '') + f'; {z["vik"]}')
        elif stan == NEVIDOMA:                       # кілька файлів з тією самою причиною — один рядок
            z['vik'] = vik(path)
            self.ne(f'файли кешу: {stan}' + (f' — {prychyna}' if prychyna else '') + ' (перелік і вік — mezhi_perevirky.kesh)')
        for i, s in enumerate(self.kesh):
            if s['fail'] == z['fail']:
                self.kesh[i] = z
                return
        self.kesh.append(z)

    def slovnyk(self):
        return {'zapytano': self.zapytano, 'pereviriano': self.pereviriano, 'ne_pidtverdzheno': self.ne_pidtverdzheno,
                'kesh': self.kesh, 'povna': not self.ne_pidtverdzheno}

    def tekst(self):
        r = ['', 'МЕЖІ ПЕРЕВІРКИ' + (' (повні)' if not self.ne_pidtverdzheno else ' — є непідтверджене')]
        if self.zapytano:
            r.append('  запитано: ' + '; '.join(f'{k} {v}' for k, v in self.zapytano.items()))
        for t in self.pereviriano:
            r.append('  перевірено: ' + t)
        for t in self.ne_pidtverdzheno:
            r.append('  НЕ підтверджено: ' + t)
        stany = {}
        for k in self.kesh:
            stany[k['stan']] = stany.get(k['stan'], 0) + 1
        if stany:
            r.append('  файли кешу: ' + '; '.join(f'{s} — {n}' for s, n in stany.items()))
        return '\n'.join(r)

    def zapysaty(self, out, **dani):
        p = {'skrypt': self.skrypt, 'versiia': self.versiia, 'komanda': self.komanda,
             'chas': dt.datetime.now(dt.timezone(dt.timedelta(hours=2))).strftime('%d.%m.%Y %H:%M'), **dani,
             'poperedzhennia': list(self.poperedzhennia), 'mezhi_perevirky': self.slovnyk()}
        path = out + '.pidsumok.json'
        tmp = f'{path}.{os.getpid()}.part'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(p, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
        return path
