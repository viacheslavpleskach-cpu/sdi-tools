"""Повний перебір варіантів виду сумнівних актів на малих синтетичних групах (аудит ЄДРСР, № 72; основа — check_mixed.py аудитора).

Автор: В'ячеслав Плескач. Незалежно від ukhvaly_stan_sprav.zalezhni_vydy рахує стан для кожної комбінації видів і звіряє: залежність
є тоді й лише тоді, коли серед станів більше одного. Запуск: python3 -I tests/perebir_vydiv.py [груп на розмір] [зерно]
(типово 100 і 670 — 800 груп); скорочений прогін — у test_audyt_edrsr_raund12.py. Повноти самих альтернатив не перевіряє.
"""
import os
import sys
from itertools import product
from random import Random

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import ukhvaly_stan_sprav as u  # noqa: E402

START = {'OPEN', 'ACCEPT'}
FINAL = {'DECISION', 'CLOSE', 'RETURN', 'REFUSE_OPEN', 'LEAVE', 'TRANSFER', 'VYRISHENO'}
POST = {'POST', 'ENFORCE', 'APPEAL', 'NOTEXT'}
PARY = [('OPEN', ''), ('OPEN', 'DECISION'), ('POST', 'CLOSE'), ('HEARING', 'DECISION'), ('MOTION', 'LEAVE'), ('RETURN', ''),
        ('CLOSE', 'MOTION'), ('POST', ''), ('MOTION', 'OPEN'), ('ACCEPT', 'POST'), ('CLOSE', ''), ('RETURN', 'POST'),
        ('OTHER', 'VYRISHENO'), ('POST', 'VYRISHENO'), ('REFUSE_OPEN', ''), ('HEARING', 'POST'), ('POST', 'MOTION'), ('DECISION', 'POST')]


def stan(daty, vydy):
    ost = max((d for d, k in zip(daty, vydy) if k not in POST), default=None)
    if any(d == ost and k in FINAL for d, k in zip(daty, vydy)):
        return 2
    return int(any(k in START for k in vydy))


def perebir(na_rozmir=100, zerno=670):
    rng, razom = Random(zerno), 0
    for n in range(1, 9):
        for _ in range(na_rozmir):
            daty = sorted(rng.choices(range(4), k=n))
            vydy, inshi = zip(*rng.choices(PARY, k=n))
            g = pd.DataFrame(dict(kind=vydy, d=daty, vyd_inshyi=inshi, vyd_prymitka='?', doc_id=range(n)))
            varianty = [{k} for k in vydy]
            for i, k, _prym in u.sumnivni_vydy(g, START, FINAL):
                varianty[i].add(k)
            stany = {stan(daty, v) for v in product(*varianty)}
            razom += 1
            if bool(u.zalezhni_vydy(g, START, FINAL, POST)) != (len(stany) > 1):
                raise AssertionError((g, varianty, stany))
    return razom


if __name__ == '__main__':
    print(perebir(*map(int, sys.argv[1:3])), 'OK')
