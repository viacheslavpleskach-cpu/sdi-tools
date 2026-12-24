#!/usr/bin/env python3
"""Звірка форматів протоколів у покажчику зі зразками tests/zrazky_protokoliv.json (вручну, не входить у CI: потрібен
приватний protokoly-indeks — add_repo для читання).

Автор: В'ячеслав Плескач. Версія 1.0.0 (21.12.2026; після № 61: тести мали лише ПІБ «Вигадько С. В.», а у 73 % протоколів інший
порядок слів). Запускати після зміни формату в ДСА чи перед зміною розбору ПІБ і номерів:

    python3 -I tests/zvirka_formativ.py '<кеш>/ix/<тег>/sud_2026_*.parquet' [--mezha 200]

1) формати reporting_judge, proc_number, protocol_type, яких немає серед зразків, від --mezha протоколів — код 1;
2) розбір ПІБ на всіх парах «reporting_judge — доповідач у judges_field»: скільки протоколів збіглося і чи є пари, де ті самі
   слова розібрано по-різному (вада порядку слів). Різні судді в полях — не помилка (див. «polia» у зразках).
Файли покажчика завантажує protokoly_poshuk.py у свій кеш; повний 2026 рік — ≈1,2 ГБ, звірка — ≈1 хв.
"""
import argparse
import collections
import json
import os
import re
import sys

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(TUT))
import kliuch_spravy as ks  # noqa: E402

ZRAZKY = os.path.join(TUT, 'zrazky_protokoliv.json')


def maska_pib(s):
    """«Сергій Андрійович Коваленко» → «С Б С»: І — ініціал, Б — по батькові, В — слово великими, С — інше слово."""
    m = []
    for t in re.findall(r"[^\W\d_][\w'’ʼ`-]*|[().]", re.sub(r'\s+\.', '.', s)):
        if t in '().':
            m.append(t)
        elif len(t) == 1:
            m.append('І')
        elif ks.PO_BATKOVI.search(t):
            m.append('Б')
        else:
            m.append('В' if t.isupper() else 'С')
    return ' '.join(m).replace(' .', '.')


def maska_nomera(s):
    return re.sub(r'[^\W\d_]+', 'x', re.sub(r'\d+', '9', re.sub(r'\s+', ' ', (s or '').strip().lower())))


def main():
    import duckdb
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('fajly')
    ap.add_argument('--mezha', type=int, default=200)
    a = ap.parse_args()
    z = json.load(open(ZRAZKY, encoding='utf-8'))
    c = duckdb.connect()
    t = "read_parquet('%s')" % a.fajly.replace("'", "''")
    novi = 0
    for pole, maska, vidomi in (
            ('reporting_judge', maska_pib, [x['zrazok'] for x in z['pib'] + z['pib_ne_rozpiznaietsia']]),
            ('proc_number', maska_nomera, [x['zrazok'] for x in z['nomer_provadzhennia']]),
            ('protocol_type', str, [x['zrazok'] for x in z['vyd_protokolu']])):
        v = {maska(x) for x in vidomi}
        n, pr = collections.Counter(), {}
        for s, k in c.execute(f"select coalesce({pole},''), count(*) from {t} group by 1").fetchall():
            m = maska(s)
            n[m] += k
            pr.setdefault(m, s)
        insh = [(k, m, pr[m]) for m, k in n.most_common() if m not in v and k >= a.mezha and m]
        novi += len(insh)
        print(f'{pole}: форматів {len(n)}, зразки покривають {sum(k for m, k in n.items() if m in v):,} з {sum(n.values()):,}')
        for k, m, s in insh[:15]:
            print(f'   немає зразка: {k:>8}  {m}   напр. «{s}»')
    r = c.execute(f"""select reporting_judge, regexp_extract(judges_field, 'Суддя-доповідач: ([^,]+)', 1), count(*) from {t}
                      where reporting_judge <> '' and judges_field like '%Суддя-доповідач:%' group by 1, 2""").fetchall()
    odn = vada = 0
    for x, y, k in r:
        if ks.prizvyshche(x).lower() == ks.prizvyshche(y).lower():
            odn += k
        elif sorted(map(str.lower, ks.slova_pib(x))) == sorted(map(str.lower, ks.slova_pib(y))):
            vada += k
            print(f'   порядок слів не визначено: {k}  «{x}» — «{y}»')
    print(f'ПІБ у двох полях: те саме прізвище — {odn:,} з {sum(k for *_, k in r):,}; порядок слів не визначено — {vada:,}')
    return 1 if novi else 0


if __name__ == '__main__':
    sys.exit(main())
