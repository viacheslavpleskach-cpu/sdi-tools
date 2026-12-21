#!/usr/bin/env python3
"""Звірка розбору DOCX постанов ВП ВС (praktyka_poshuk.convert) з еталоном на справжніх файлах Диска.

Автор: В'ячеслав Плескач. Версія 1.1.0 (21.12.2026; рецензія раунду 4, Н18): повторний id у реєстрі чи еталоні, id еталона,
якого немає в реєстрі, — код 1; --zapysaty не замінює еталон, якщо є недоступні чи нерозібрані файли або зі старого
еталона зникли id; новий еталон пишеться через тимчасовий файл (os.replace). Версія 1.0.0 (20.12.2026; аудит практики, раунд 3, Н2 — реєстр пропозицій). Синтетичні тести
межі run не ловлять: патч аудитора до convert() проходив їх, а на 168 справжніх DOCX склеював ≈ 50 тис. пар слів.
Скрипт бере перелік DOCX з реєстру постанов ВП ВС (id файла на Диску), завантажує файли (або бере з --teka),
розбирає їх чинним praktyka_poshuk.py і порівнює з еталоном dani/vpvs_docx_etalon.csv: кількість слів, номери
розпізнаних пунктів, SHA-256 тексту. Файл, змінений на Диску (інший SHA-256), — окремо: не звіряється.

  python3 -I vpvs_docx_zvirka.py --reg-vpvs <клон postanovi_VP-VS-monitoring>/indeks/Реєстр_постанов_ВП_ВС.csv
  python3 -I vpvs_docx_zvirka.py --reg-vpvs … --teka <тека для <id>.docx> [--zapysaty]   # --zapysaty — новий еталон

Порядок зміни convert(): запустити до зміни (код 0), змінити, запустити знову; кожну розбіжність переглянути
(порівняти вивід convert() до й після); лише якщо всі — виправлення, записати новий еталон (--zapysaty) у тому самому
коміті. Коди: 0 — збіг; 1 — розбіжності або недоступні файли; 2 — помилка виклику.
"""
import argparse, csv, hashlib, importlib.util, os, subprocess, sys, tempfile, time

VERSIIA = '1.1.0'
HERE = os.path.dirname(os.path.abspath(__file__))
ETALON = os.path.join(HERE, 'dani', 'vpvs_docx_etalon.csv')
POLIA = ['id', 'title', 'sha256_docx', 'slova', 'punkty', 'nomery_punktiv', 'sha256_tekstu']


def praktyka():
    spec = importlib.util.spec_from_file_location('praktyka_poshuk', os.path.join(HERE, 'praktyka_poshuk.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fail_docx(i, teka):
    f = os.path.join(teka, i + '.docx')
    if os.path.isfile(f) and os.path.getsize(f):
        return f
    k = subprocess.run(['curl', '-sS', '-f', '-L', '-m', '120', '-o', f,
                        f'https://drive.usercontent.google.com/download?id={i}&export=download&confirm=t'],
                       capture_output=True, text=True)
    time.sleep(0.3)
    return f if k.returncode == 0 and os.path.isfile(f) else None


def rozibraty(m, f):
    t = m.convert(f)
    nomery = [n for n, _ in m.rozmityty(t.split('\n\n')) if n]
    return t, {'slova': str(len(t.split())), 'punkty': str(len(nomery)), 'nomery_punktiv': ' '.join(nomery),
               'sha256_tekstu': sha(t.encode('utf-8'))}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--reg-vpvs', required=True, help='Реєстр_постанов_ВП_ВС.csv (колонки id, title)')
    ap.add_argument('--teka', help='тека з <id>.docx (інакше — тимчасова, файли завантажуються з Диска)')
    ap.add_argument('--etalon', default=ETALON)
    ap.add_argument('--zapysaty', action='store_true', help='записати еталон з чинного розбору')
    a = ap.parse_args()
    with open(a.reg_vpvs, encoding='utf-8') as fh:
        rows = [r for r in csv.DictReader(fh) if r.get('id') and (r.get('title') or '').lower().endswith('.docx')]
    if not rows:
        print('У реєстрі немає DOCX з id файла на Диску', file=sys.stderr)
        return 2
    ids = {r['id'] for r in rows}
    if len(ids) != len(rows):
        print('Повторний id у реєстрі DOCX', file=sys.stderr)
        return 1
    etalon = {}
    if not a.zapysaty:
        if not os.path.isfile(a.etalon):
            print(f'Немає еталона {a.etalon} (--zapysaty — створити)', file=sys.stderr)
            return 2
        with open(a.etalon, encoding='utf-8') as fh:
            entries = list(csv.DictReader(fh))
            etalon = {r['id']: r for r in entries}
        if len(entries) != len(etalon) or set(etalon) - ids:
            print('Повторний id в еталоні або неповний реєстр DOCX', file=sys.stderr)
            return 1
    m = praktyka()
    tmp = None if a.teka else tempfile.TemporaryDirectory()
    teka = a.teka or tmp.name
    os.makedirs(teka, exist_ok=True)
    novi, nedostupni, zmineni, bez_etalona, rozbizhni = [], [], [], [], []
    for r in rows:
        f = fail_docx(r['id'], teka)
        if not f:
            nedostupni.append(r['id']); continue
        with open(f, 'rb') as fh:
            h = sha(fh.read())
        try:
            tekst, d = rozibraty(m, f)
        except Exception as e:                          # noqa: BLE001 — будь-яка помилка розбору — розбіжність
            rozbizhni.append((r, f'помилка розбору: {e}')); continue
        d.update(id=r['id'], title=r['title'], sha256_docx=h)
        novi.append(d)
        if a.zapysaty:
            continue
        e = etalon.get(r['id'])
        if not e:
            bez_etalona.append(r['id']); continue
        if e['sha256_docx'] != h:
            zmineni.append(r['id']); continue
        vidminni = [k for k in ('slova', 'punkty', 'nomery_punktiv', 'sha256_tekstu') if e[k] != d[k]]
        if vidminni:
            opys = ', '.join(f'{k}: {e[k] if k != "nomery_punktiv" else len(e[k].split())} → '
                             f'{d[k] if k != "nomery_punktiv" else len(d[k].split())}' for k in vidminni if k != 'sha256_tekstu')
            if 'nomery_punktiv' in vidminni:
                stari, novi_n = set(e['nomery_punktiv'].split()), set(d['nomery_punktiv'].split())
                opys += f'; пункти зникли: {sorted(stari - novi_n)[:10]}, з\'явилися: {sorted(novi_n - stari)[:10]}'
            rozbizhni.append((r, opys or 'інший текст за тієї самої кількості слів'))
    if a.zapysaty:
        if nedostupni or rozbizhni or len(novi) != len(rows):
            print(f'Еталон збережено без змін. Недоступні {len(nedostupni)}, помилки {len(rozbizhni)}', file=sys.stderr)
            return 1
        directory = os.path.dirname(os.path.abspath(a.etalon))
        os.makedirs(directory, exist_ok=True)
        if os.path.isfile(a.etalon):
            with open(a.etalon, encoding='utf-8') as old:
                if {r['id'] for r in csv.DictReader(old)} - ids:
                    print('Спочатку звірте вилучення і створіть окремий еталон', file=sys.stderr)
                    return 1
        with tempfile.TemporaryDirectory(dir=directory) as stage:
            target = os.path.join(stage, 'ref.csv')
            with open(target, 'w', encoding='utf-8', newline='') as fh:
                w = csv.DictWriter(fh, POLIA)
                w.writeheader()
                w.writerows(sorted(novi, key=lambda x: x['id']))
            os.replace(target, a.etalon)
        print(f'Еталон записано: {a.etalon} — {len(novi)} файлів; недоступні: {len(nedostupni)}')
        return 1 if nedostupni else 0
    print(f'vpvs_docx_zvirka.py {VERSIIA}: DOCX у реєстрі {len(rows)}, звірено {len(novi) - len(zmineni) - len(bez_etalona)}, '
          f'розбіжностей {len(rozbizhni)}, змінено на Диску {len(zmineni)}, без еталона {len(bez_etalona)}, '
          f'недоступні {len(nedostupni)}')
    for r, opys in rozbizhni:
        print(f'  РОЗБІЖНІСТЬ {r["title"]} ({r["id"]}): {opys}')
    for nazva, xs in (('змінено на Диску (не звірено)', zmineni), ('без еталона', bez_etalona), ('недоступні', nedostupni)):
        if xs:
            print(f'  {nazva}: {", ".join(xs[:20])}{" …" if len(xs) > 20 else ""}')
    if tmp:
        tmp.cleanup()
    return 1 if (rozbizhni or nedostupni or zmineni or bez_etalona) else 0


if __name__ == '__main__':
    sys.exit(main())
