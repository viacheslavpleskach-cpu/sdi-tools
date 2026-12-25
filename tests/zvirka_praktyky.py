#!/usr/bin/env python3
"""Звірка даних скілів практики з першоджерелами й тематичними добірками (потрібна мережа; не unittest — запуск вручну).

Автор: В'ячеслав Плескач. З 19.12.2026 (за стрес-тестами скілів практики).
Запуск з кореня sdi-tools:  python3 -I tests/zvirka_praktyky.py [--bez-kartok]
Код виходу: 0 — розбіжностей немає; 1 — є (перелік у виводі).

Що звіряється:
1. Індекс HUDOC і живий HUDOC — кількість документів у п'яти вибірках (рішення щодо України за 2025 р., Key щодо
   України, ухвали щодо України за 2024 р., переклади HJUDUKR щодо України, рішення Великої палати за 2024 р.).
2. Картки позицій ЄСПЛ (`hudoc.py pozytsii`) — початок і кінець англійської цитати кожного пункту є в тексті HUDOC
   (цитати зі «[…]» і вкладені цитати перевіряються до пропуску); номери пунктів у цитаті — у межах пунктів картки.
3. `Конституційні_суди_незалежність_суддів.csv` — код, дата й номер рішення є в індексі CODICES так само.
4. `Суд_ЄС_незалежність_суддів.csv` — дата, склад і CELEX збігаються з карткою індексу Суду ЄС.
"""
import argparse
import csv
import importlib.util
import os
import re
import sqlite3
import subprocess
import sys
import unicodedata

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
H = os.path.join(KORIN, "skills/praktyka-espl/scripts/hudoc.py")
C = os.path.join(KORIN, "skills/praktyka-codices/scripts/codices.py")
J = os.path.join(KORIN, "skills/praktyka-cjeu/scripts/cjeu.py")
PROBLEMY = []


def zapusk(skrypt, *arg):
    return subprocess.run([sys.executable, "-I", skrypt, *arg], capture_output=True, text=True).stdout


def modul(imia, shliakh):
    spec = importlib.util.spec_from_file_location(imia, shliakh)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def norm(s):
    s = unicodedata.normalize("NFKC", s).replace("\u2011", "-").replace("\u2010", "-")
    return re.sub(r"\s+", " ", re.sub(r"[“”\"«»’']", "", s)).strip().lower()


def hudoc_lichylnyky():
    h = modul("hudoc", H)
    vybirky = {
        "рішення UKR 2025": (dict(derzhava="UKR", typ="rishennia", vid="2025-01-01", do="2025-12-31"),
                             'contentsitename:ECHR AND (doctype:HEJUD) AND (respondent:UKR) AND kpdate>="2025-01-01T00:00:00.0Z" AND kpdate<="2025-12-31T23:59:59.0Z"'),
        "Key UKR": (dict(derzhava="UKR", typ="rishennia", vazhlyvist="key"),
                    "contentsitename:ECHR AND (doctype:HEJUD) AND (respondent:UKR) AND (importance:1)"),
        "ухвали UKR 2024": (dict(derzhava="UKR", typ="ukhvaly", vid="2024-01-01", do="2024-12-31"),
                            'contentsitename:ECHR AND (doctype:HEDEC) AND (respondent:UKR) AND kpdate>="2024-01-01T00:00:00.0Z" AND kpdate<="2024-12-31T23:59:59.0Z"'),
        "переклади HJUDUKR": (dict(derzhava="UKR", typ="rishennia", mova="ukr"),
                              "contentsitename:ECHR AND (doctype:HJUDUKR) AND (respondent:UKR)"),
        "Велика палата 2024": (dict(sklad="vp", typ="rishennia", vid="2024-01-01", do="2024-12-31"),
                               'contentsitename:ECHR AND (doctype:HEJUD) AND (documentcollectionid2:GRANDCHAMBER) AND kpdate>="2024-01-01T00:00:00.0Z" AND kpdate<="2024-12-31T23:59:59.0Z"'),
    }
    for nazva, (filtr, zapyt) in vybirky.items():
        arg = ["meta", "--dzherelo", "indeks", "--vyvid", os.devnull]
        for k, v in filtr.items():
            arg += [f"--{k}", v]
        vyvid = subprocess.run([sys.executable, "-I", H, *arg], capture_output=True, text=True).stderr
        m = re.search(r"знайдено (\d+)", vyvid)
        v_indeksi = int(m.group(1)) if m else None
        _, na_saiti = h.rezultaty(zapyt, ["itemid"], limit=1)
        stan = "збіг" if v_indeksi == na_saiti else "РОЗБІЖНІСТЬ"
        print(f"  HUDOC, {nazva}: індекс {v_indeksi}, HUDOC {na_saiti} — {stan}")
        if v_indeksi != na_saiti:
            PROBLEMY.append(f"HUDOC {nazva}: індекс {v_indeksi}, HUDOC {na_saiti}")


def kartky_espl():
    shliakh = "/tmp/zvirka_pozytsii.tsv"
    zapusk(H, "pozytsii", "--vyvid", shliakh)
    kartky = list(csv.DictReader(open(shliakh, encoding="utf-8"), delimiter="\t"))
    kesh = {}
    for k in kartky:
        kl = (k["itemid"], k["punkty"])
        if kl not in kesh:
            kesh[kl] = norm(zapusk(H, "punkt", k["itemid"], k["punkty"]))
        tekst = kesh[kl]
        for ch in re.split(r'(?:^|\n|\s)(?=\d{1,3}\.\s)', k["tsytata_en"]):
            m = re.match(r'\s*"?(\d{1,3})\.\s*(.*)', ch, re.S)
            if not m:
                continue
            tilo = m.group(2)
            tilo = re.split(r"\[…\]|\[\.\.\.\]|“\d{1,3}\.", tilo)[0]   # до пропуску чи вкладеної цитати
            t = norm(tilo)
            if len(t) < 40:
                continue
            if t[:80] not in tekst or t[-50:] not in tekst:
                PROBLEMY.append(f"картка {k['id']} ({k['itemid']}, пп. {k['punkty']}): цитату п. {m.group(1)} не знайдено в тексті HUDOC")
    print(f"  Картки позицій ЄСПЛ: {len(kartky)} карток, {len(kesh)} звернень до текстів")


def dobirka_codices():
    db = os.path.expanduser("~/.cache/codices/codices.sqlite")
    zapusk(C, "indeks")
    con = sqlite3.connect(db)
    riadky = list(csv.DictReader(open(os.path.join(KORIN, "Конституційні_суди_незалежність_суддів.csv"), encoding="utf-8-sig")))
    for r in riadky:
        p = con.execute("SELECT data, nomer FROM precis WHERE kod = ?", (r["код CODICES"],)).fetchone()
        if not p:
            PROBLEMY.append(f"CODICES: {r['код CODICES']} немає в індексі"); continue
        data = ".".join(reversed(p[0][:10].split("-")))
        if data != r["дата"] or (p[1] or "").strip() != r["номер рішення"].strip():
            PROBLEMY.append(f"CODICES {r['код CODICES']}: у добірці {r['дата']} № {r['номер рішення']}, в індексі {data} № {p[1]}")
    print(f"  Добірка конституційних судів: {len(riadky)} рішень")


def dobirka_cjeu():
    riadky = list(csv.DictReader(open(os.path.join(KORIN, "Суд_ЄС_незалежність_суддів.csv"), encoding="utf-8-sig")))
    for r in riadky:
        k = zapusk(J, "kartka", r["ECLI"])
        m = re.search(r"^\S+ — (.+?), (.+?), рішення від (\d\d\.\d\d\.\d{4})", k, re.M)
        if not m:
            PROBLEMY.append(f"Суд ЄС {r['справа']}: картки немає"); continue
        if m.group(3) != r["дата"] or r["склад"].lower() not in m.group(2).lower() or r["CELEX"] not in k:
            PROBLEMY.append(f"Суд ЄС {r['справа']}: у добірці {r['дата']}, {r['склад']}, {r['CELEX']}; у картці {m.group(3)}, {m.group(2)}")
    print(f"  Добірка Суду ЄС: {len(riadky)} рішень")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bez-kartok", action="store_true", help="не звіряти карток позицій (найдовший крок, ≈2–4 хв)")
    a = ap.parse_args()
    print("Звірка скілів практики:")
    hudoc_lichylnyky()
    if not a.bez_kartok:
        kartky_espl()
    dobirka_codices()
    dobirka_cjeu()
    if PROBLEMY:
        print(f"\nРозбіжностей: {len(PROBLEMY)}")
        for p in PROBLEMY:
            print("  - " + p)
        sys.exit(1)
    print("\nРозбіжностей немає.")


if __name__ == "__main__":
    main()
