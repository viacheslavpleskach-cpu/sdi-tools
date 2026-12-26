#!/usr/bin/env python3
"""sklad_palaty.py — перевірка складу палати в даних для проєкту рішення чи ухвали. Версія 1.0 (26.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 483 (зовнішній аудит, другий раунд, № 7). Спільний модуль для rishennia_dp.py і
ukhvaly_3dp.py: самостійно не запускається. Імена лише порівнюються — у документ вони йдуть такими, як їх задано.
"""
import re
import unicodedata


def dlia_porivniannia(imia):
    """Ім'я без невидимих символів форматування (U+200B, U+FEFF, U+00AD тощо), зайвих пробілів і різниці регістру."""
    s = ''.join(ch for ch in unicodedata.normalize('NFC', imia) if unicodedata.category(ch) not in ('Cf', 'Cc') or ch.isspace())
    return re.sub(r'\s+', ' ', s).strip().casefold()


def vydyme(imia):
    """Чи є в рядку хоч дві літери, які видно в документі."""
    return isinstance(imia, str) and sum(ch.isalpha() for ch in dlia_porivniannia(imia)) >= 2


def povtory(imena):
    """Імена, що повторюються (головуючий серед членів, двічі той самий член палати), — як у даних."""
    bacheni, rez = set(), []
    for x in imena:
        k = dlia_porivniannia(x)
        if k in bacheni and x not in rez:
            rez.append(x)
        bacheni.add(k)
    return rez
