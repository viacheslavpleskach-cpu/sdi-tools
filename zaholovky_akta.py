#!/usr/bin/env python3
"""Заголовки частин судового акта — спільні для скриптів, що читають тексти з ЄДРСР.

Автор: В'ячеслав Плескач. Версія 1.1.0 (22.12.2026; № 71, патч аудитора і доповнення): заголовок у цитаті після власного заголовка
акта не враховується; закривні лапки назви перед справжнім заголовком — не цитата. Версія 1.0.0 (22.12.2026; аудит ЄДРСР, № 68). Раніше кожен скрипт мав свій вираз, і більшість знала
лише чоловічий рід («УХВАЛИВ», «ВСТАНОВИВ»): в актах суддів-жінок і колегій («УХВАЛИЛА», «ПОСТАНОВИЛИ») заголовка не знаходили
й брали кінець тексту або нічого. Використовують: ukhvaly_stan_sprav.py, opysy_sprav.py, praktyka_obshuk.py,
stroky_porivniannia.py.

  REZ — заголовок резолютивної частини; VSTAN — заголовок мотивувальної («ВСТАНОВИВ / УСТАНОВИЛА»); KERUIUCHYS — «Керуючись … суд»
  без заголовка після нього (запасний шлях).
  pochatok_rez(t) → (початок заголовка, кінець заголовка) або None; pochatok_vstan(t) → те саме для мотивувальної.
"""
import re

VERSIIA = '1.1.0'


def _rozr(slovo):
    """Слово, можливо, набране врозрядку: «У Х В А Л И Л А»."""
    return r'\s{0,3}'.join(slovo)


_KIN = r'\s{0,3}(?:' + '|'.join(_rozr(z) for z in ('В', 'ЛА', 'ЛИ', 'ЛО')) + r')(?!\s?Ш)'          # не «УХВАЛИВШИ»
_KIN_MAL = r'\s{0,3}(?:' + '|'.join(_rozr(z) for z in ('в', 'ла', 'ли', 'ло')) + r')(?!\s?ш)\s*:'   # малими — лише з двокрапкою


def _formy(osnovy):
    return '|'.join([_rozr(o.upper()) + _KIN for o in osnovy]
                    + [f'[{o[0].upper()}{o[0]}]' + r'\s{0,3}' + _rozr(o[1:]) + _KIN_MAL for o in osnovy])


REZ = re.compile(_formy(('ухвали', 'постанови', 'виріши')) + '|' + _rozr('ЗАСУДИ') + _KIN + '|'
                 + '|'.join(_rozr(x) for x in ('НАКАЗУЮ', 'НАКАЗУЄ', 'НАКАЗАВ', 'НАКАЗАЛА', 'ПОВІДОМЛЯЄ', 'ПОВІДОМЛЯЮ')))
VSTAN = re.compile(_formy(('встанови', 'установи')))
KERUIUCHYS = re.compile(r'(?i:керуючись)\b[^:]{5,900}?(?:\b(?i:суд\w*)\b\s*[-–—,]?|(?i:кодексу\s+україни)\s*[-–—,:]|[:–—])\s+'
                        r'(?=[А-ЯІЇЄҐ0-9])')


def _u_tsytati(t, vid, i):
    """№ 71: чи стоїть заголовок на місці i у цитаті, відкритій після попереднього заголовка (vid). Закривні лапки назви перед
    справжнім заголовком («… АТ "Банк" УХВАЛИВ:») — не цитата."""
    pered = t[max(vid, i - 200):i]
    m = re.search(r'[«„“"]\s{0,3}$', pered)
    if m:
        lapka, do = pered[m.start()], pered[:m.start()][-1:]
        return lapka in '«„' or not do or do.isspace() or do in '([:'
    return bool(re.search(r'«[^«»]*$', pered)) and '»' in t[i:i + 3000]


def _ostannii(vyraz, t):
    m = None
    for z in vyraz.finditer(t):
        if m is None or not _u_tsytati(t, m.end(), z.start()):
            m = z
    return m


def pochatok_rez(t, zapasnyi=True):
    """Останній заголовок резолютивної частини; без нього (zapasnyi) — кінець останнього «Керуючись … суд»."""
    m = _ostannii(REZ, t) or (_ostannii(KERUIUCHYS, t) if zapasnyi else None)
    if m is None:
        return None
    return (m.end(), m.end()) if m.re is KERUIUCHYS else (m.start(), m.end())


def pochatok_vstan(t):
    m = VSTAN.search(t)
    return (m.start(), m.end()) if m else None
