#!/usr/bin/env python3
"""porivniannia_pravyl.py — що змінилося на справжніх рішеннях після зміни правил у скрипті: стара й нова версії на тих самих текстах. Версія 1.0 (26.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 488. Запускати перед push, коли змінюються вирази чи правила скриптів, що читають тексти
рішень. Штатні тести перевіряють формули, які ми придумали самі; тут видно ті, про які не подумали: 26.12.2026 «лист» у переліку
документів збігався з «листопада» — це показали лише абзаци справжніх рішень (№ 487).

Правила (--pravylo):
  posylannia   perevirka_posylan.py — роль кожної дати біля номера справи (2 — біля номера, 1 — дата рішення, 0 — не видно); одиниця —
               пара «справа, дата» в абзаці; абзаци, довші за --dovzhyna знаків, не читаються (кількість — у підсумку)
  strok        strok_apeliatsii.py — стан, норма й названий строк оскарження; одиниця — рішення
  typy         typy_sporiv.py — тип спору й результат; одиниця — рішення
  elementy     elementy_rishennia.py — стан кожного обов'язкового елемента; одиниця — елемент рішення

Тексти — теки з .txt: edrsr_vybirka.py meta → typy_sporiv.py vybirka (випадковий відбір) → edrsr_vybirka.py texts. Категорії справ
(для strok і typy) — таблиці meta через --tsv.

  python3 -I porivniannia_pravyl.py --pravylo posylannia --bulo origin/main --dir texts [texts2 …] [--tsv r.tsv] --out porivniannia
  --bulo, --stalo   ревізія git цього репозиторію (origin/main, f0eee24) або тека з іншою копією sdi-tools; --stalo типово — робоча копія
  --prykladiv N     прикладів на кожен вид зміни у звіті (типово 8, випадкові, --seed); усі зміни — у .tsv

Результат: <out>.md (підсумок, види змін, приклади) і <out>.tsv (усі зміни). Код 0 — порівняно (зі змінами чи без), 2 — порівняти не вдалося:
немає текстів, скрипта чи жодної одиниці. Скрипт показує відмінності, а не помилки: яка версія права, вирішує людина за текстом.
Обидві версії виконуються окремими процесами, кожна — зі своїми сусідніми модулями. Мережі не потрібно.
"""
import argparse
import collections
import csv
import datetime as dt
import glob
import hashlib
import importlib
import io
import json
import os
import random
import re
import subprocess
import sys
import tarfile
import tempfile

VERSIIA = '1.0'
TUT = os.path.dirname(os.path.abspath(__file__))
NEMAIE = '—'


class Pomylka(Exception):
    """Порівняти не вдалося: повідомлення для користувача, код 2."""


# ---------- правила: (модуль, функція(модуль, текст, рядок meta, довжина) → [(ключ, значення, контекст)]) ----------

def _posylannia(m, t, r, dovzhyna):
    out, bachyly = [], set()
    for a in t.split('\n'):
        a = re.sub(r'[ \t\xa0]+', ' ', a).strip()
        if a in bachyly or not m.SPRAVA.search(a) or not m.DATA.search(a):
            continue
        bachyly.add(a)
        if len(a) > dovzhyna:
            out.append((None, 'довгий абзац', ''))
            continue
        h = hashlib.sha256(a.encode()).hexdigest()[:8]
        for k in dict.fromkeys(m.kliuch_porivniannia(s) for s in m.spravy(a)):
            roli = {}
            for d, v in m.daty_spravy(a, k)[0]:
                roli[d] = max(v, roli.get(d, 0))
            # дата без ролі теж одиниця: інакше поява чи зникнення дати не відрізнялися б від абзацу, якого не прочитано
            out += [(f'{h} № {k} — {d}', str(roli.get(d, NEMAIE)), a) for d in dict.fromkeys(m.daty(a))]
    return out


def _strok(m, t, r, dovzhyna):
    z = m.perevirka(t, r.get('category_name', ''), data=(r.get('adjudication_date') or '')[:10])
    return [('строк', '; '.join(f'{p}: {z[p]}' for p in ('stan', 'stattia', 'nazvano') if z.get(p)), z.get('uryvok', ''))]


def _typy(m, t, r, dovzhyna):
    n = m.norm(t)
    rez = m.rozdilyty(n)[1]
    return [('тип спору', str(m.typ_sporu(t, r.get('category_name', ''))), n[:600]), ('результат', str(m.rezultat(rez)), rez[:600])]


def _elementy(m, t, r, dovzhyna):
    typ, z = m.perevirka(t, data=(r.get('adjudication_date') or '')[:10] or None)
    k = re.sub(r'\s+', ' ', t)[-600:]
    return [('тип акта', str(typ), k)] + [(str(x[0]), str(x[1]), k) for x in z]


PRAVYLA = dict(posylannia=('perevirka_posylan', _posylannia), strok=('strok_apeliatsii', _strok),
               typy=('typy_sporiv', _typy), elementy=('elementy_rishennia', _elementy))


def teksty(teky):
    ff = {}
    for d in teky:
        for f in sorted(glob.glob(os.path.join(d, '*.txt'))):
            if not os.path.basename(f).startswith('_'):
                ff.setdefault(os.path.basename(f)[:-4], f)
    return ff


def odyn(korin, pravylo, teky, tablytsi, dovzhyna, vyvid):
    """Одна версія (окремий процес): рядки JSON [документ, ключ, значення, контекст]."""
    sys.path.insert(0, korin)
    nazva, funktsiia = PRAVYLA[pravylo]
    m = importlib.import_module(nazva)
    if os.path.dirname(os.path.abspath(m.__file__)) != os.path.abspath(korin):
        raise Pomylka(f'{nazva}.py завантажено не з {korin}')
    csv.field_size_limit(10 ** 9)
    meta = {}
    for f in tablytsi:
        with open(f, encoding='utf-8-sig', newline='') as h:
            meta.update((r.get('doc_id', ''), r) for r in csv.DictReader(h, delimiter='\t'))
    with open(vyvid, 'w', encoding='utf-8') as o:
        for i, f in teksty(teky).items():
            with open(f, encoding='utf-8', errors='replace') as h:
                t = h.read()
            for z in funktsiia(m, t, meta.get(i, {}), dovzhyna):
                o.write(json.dumps([i, *z], ensure_ascii=False) + '\n')


def rozhornuty(versiia, kudy):
    """Тека з кодом версії: наявна тека або ревізія git, розпакована в kudy. → (тека, назва для звіту)."""
    if os.path.isdir(versiia):
        return os.path.abspath(versiia), versiia
    if versiia.startswith('-'):
        raise Pomylka(f'незрозуміла версія: {versiia}')
    git = lambda *a: subprocess.run(['git', '-C', TUT, *a], capture_output=True)
    r = git('rev-parse', '--short', '--verify', versiia + '^{commit}')
    if r.returncode:
        raise Pomylka(f'«{versiia}» — не тека і не ревізія git у {TUT}: ' + (r.stderr.decode(errors='replace').strip().splitlines() or [''])[-1])
    a = git('archive', '--format=tar', versiia, '--', ':(glob)*.py', ':(glob)*.csv', ':(glob)*.json')
    if a.returncode:
        raise Pomylka(f'git archive {versiia}: {a.stderr.decode(errors="replace").strip()[:200]}')
    os.makedirs(kudy)
    with tarfile.open(fileobj=io.BytesIO(a.stdout)) as z:
        z.extractall(kudy, filter='data')
    return kudy, f'{versiia} ({r.stdout.decode().strip()})'


def chytaty(f):
    dani, dovhi = {}, 0
    with open(f, encoding='utf-8') as h:
        for r in h:
            i, k, v, kont = json.loads(r)
            if k is None:
                dovhi += 1
            else:
                dani[(i, k)] = (v, kont)
    return dani, dovhi


def porivniaty(a):
    ff = teksty(a.dir)
    if not ff:
        raise Pomylka('текстів (.txt) немає в: ' + ', '.join(a.dir))
    with tempfile.TemporaryDirectory() as d:
        versii = [rozhornuty(v, os.path.join(d, n)) for v, n in ((a.bulo, 'bulo'), (a.stalo or TUT, 'stalo'))]
        faily = [os.path.join(d, n + '.jsonl') for n in ('bulo', 'stalo')]
        procesy = []
        for (t, _), f in zip(versii, faily):
            if not os.path.exists(os.path.join(t, PRAVYLA[a.pravylo][0] + '.py')):
                raise Pomylka(f'у версії {t} немає {PRAVYLA[a.pravylo][0]}.py')
            procesy.append(subprocess.Popen([sys.executable, '-I', os.path.abspath(__file__), '--odyn', json.dumps([t, a.pravylo, a.dir, a.tsv, a.dovzhyna, f])],
                                            stderr=subprocess.PIPE))
        zboi = [(n, p.communicate()[1].decode(errors='replace').strip()[-600:], p.returncode) for (_, n), p in zip(versii, procesy)]
        for n, e, kod in zboi:
            if kod:
                raise Pomylka(f'версія {n} впала: {e}')
        (x, dovhi), (y, dovhi2) = map(chytaty, faily)
    if not x and not y:
        raise Pomylka(f'жодної одиниці порівняння в {len(ff)} текстах: перевірити теку й правило')
    zminy = []
    for k in sorted(set(x) | set(y)):
        s, n = x.get(k, (NEMAIE, ''))[0], y.get(k, (NEMAIE, ''))[0]
        if s != n:
            zminy.append(dict(doc_id=k[0], odynytsia=k[1], bulo=s, stalo=n, kontekst=(y.get(k) or x.get(k))[1]))
    return dict(tekstiv=len(ff), odynyts=len(set(x) | set(y)), dovhykh=max(dovhi, dovhi2), versii=[n if a_ else 'робоча копія' for (_, n), a_ in zip(versii, (1, a.stalo))], zminy=zminy)


def zvit(o, a):
    vydy = collections.defaultdict(list)
    for z in o['zminy']:
        ozn = '' if a.pravylo == 'posylannia' else z['odynytsia'] + ': '
        vydy[f"{ozn}{z['bulo']} → {z['stalo']}"].append(z)
    n, k = len(o['zminy']), o['odynyts']
    r = [f"# Порівняння правил «{a.pravylo}» на справжніх текстах", '',
         f"porivniannia_pravyl.py {VERSIIA}, {dt.date.today():%d.%m.%Y}. Було: {o['versii'][0]}; стало: {o['versii'][1]}.", '',
         f"Текстів: {o['tekstiv']}, одиниць порівняння: {k}, змінилося: {n} ({n / k:.2%})." +
         (f" Довгих абзаців (понад {a.dovzhyna} знаків) не прочитано: {o['dovhykh']}." if o['dovhykh'] else ''), '']
    if n:
        r += ['Приклади — випадкові; решта — у .tsv. Яка версія права, видно лише з тексту.', '', '| Зміна | Випадків | Рішень |', '|---|---:|---:|']
        cherha = sorted(vydy.items(), key=lambda v: (-len(v[1]), v[0]))
        r += [f"| {v.replace('|', '/')} | {len(z)} | {len({q['doc_id'] for q in z})} |" for v, z in cherha]
        g = random.Random(a.seed)
        for v, z in cherha:
            r += ['', f'## {v} ({len(z)})', '']
            r += [f"- {q['doc_id']}, {q['odynytsia']}: {re.sub(r'\s+', ' ', q['kontekst'])[:a.kontekst]}" for q in g.sample(z, min(a.prykladiv, len(z)))]
    return '\n'.join(r) + '\n'


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ['--odyn']:                               # службовий запуск однієї версії
        return odyn(*json.loads(argv[1]))
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--pravylo', required=True, choices=sorted(PRAVYLA))
    p.add_argument('--bulo', default='origin/main')
    p.add_argument('--stalo')
    p.add_argument('--dir', nargs='+', required=True)
    p.add_argument('--tsv', nargs='*', default=[])
    p.add_argument('--out', required=True)
    p.add_argument('--prykladiv', type=int, default=8)
    p.add_argument('--kontekst', type=int, default=500)
    p.add_argument('--dovzhyna', type=int, default=1500)
    p.add_argument('--seed', type=int, default=1)
    a = p.parse_args(argv)
    try:
        a.dir, a.tsv = [os.path.abspath(x) for x in a.dir], [os.path.abspath(x) for x in a.tsv]
        for f in a.tsv:
            if not os.path.isfile(f):
                raise Pomylka(f'таблиці немає: {f}')
        o = porivniaty(a)
    except Pomylka as e:
        print(f'НЕ ПОРІВНЯНО: {e}', file=sys.stderr)
        return 2
    t = zvit(o, a)
    with open(a.out + '.md', 'w', encoding='utf-8') as h:
        h.write(t)
    with open(a.out + '.tsv', 'w', encoding='utf-8', newline='') as h:
        w = csv.DictWriter(h, ['doc_id', 'odynytsia', 'bulo', 'stalo', 'kontekst'], delimiter='\t')
        w.writeheader()
        w.writerows(o['zminy'])
    print(t.split('\n## ')[0].strip())
    print(f'\n→ {a.out}.md, {a.out}.tsv')
    return 0


if __name__ == '__main__':
    sys.exit(main())
