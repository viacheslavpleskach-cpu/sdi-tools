#!/usr/bin/env python3
"""Спільне для скриптів пакетів зовнішнього аудиту (judex_audyt.py, skily_audyt.py): секрети, адреси, суми, архів.

Автор: В'ячеслав Плескач. Версія 1.0 (20.12.2026): винесено з judex_audyt.py 1.0 і skily_audyt.py 1.0 без зміни
поведінки (пропозиція «Можливості покращення» з чату пакетів аудиту скілів), щоб нове правило перевірки діяло
для всіх пакетів одразу. Сам по собі не запускається — модуль імпортують скрипти пакетів.

  znaity(P, zaminyty_noreply=False, rozshyrennia=None, propustyty=(".gz",))
      → (sekrety, adresy): схоже на токени й ключі (рядки «файл: початок…») і адреси e-mail поза DOZVOLENI_ADRESY;
        із zaminyty_noreply — noreply-адреса власника у файлах замінюється позначкою (файли перезаписуються).
  sumy(P) → рядки SHA256SUMS.txt (файл записується в P).
  arkhiv(P, shliakh, korin, riadky_sum) → None або текст помилки: ZIP із теками під korin/, testzip, звірка сум.
  zneosobyty(T) → [(файл, кількість замін)]: 1.1 (20.12.2026; аудит ЄДРСР № 28) — учасники справ і дати народження
        вилучаються з текстових результатів запусків (TSV/CSV — значення колонок учасників, JSON — ті самі ключі,
        журнали й інший текст — рядки «Учасники…», «дата народження …», «… р.н.»). Значення не друкуються й не
        зберігаються; двійкові файли (xlsx, pdf, parquet) не переглядаються — їх перелічує другий елемент результату.
"""
import csv
import io
import json
import hashlib
import pathlib
import re
import zipfile

VERSIIA = "1.1"
VLASNYK_NOREPLY = "viacheslavpleskach-cpu@users.noreply.github.com"
POZNACHKA_ADRESY = "<noreply-адреса власника на GitHub>"
DOZVOLENI_ADRESY = {VLASNYK_NOREPLY, "noreply@anthropic.com", "41898282+github-actions[bot]@users.noreply.github.com"}
SEKRETY = re.compile(r"ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|gh[osu]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}"
                     r"|sk-[A-Za-z0-9]{20,}|xox[bp]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY")
ADRESA = re.compile(r"[A-Za-z0-9._%+\-\[\]]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def ochyshchennia_adres(tekst):
    return tekst.replace(VLASNYK_NOREPLY, POZNACHKA_ADRESY)


def znaity(P, zaminyty_noreply=False, rozshyrennia=None, propustyty=(".gz",)):
    """Секрети й сторонні адреси в текстових файлах пакета P; rozshyrennia — лише ці суфікси (None — усі)."""
    P = pathlib.Path(P)
    sekrety, adresy = [], set()
    for f in sorted(P.rglob("*")):
        if not f.is_file() or f.suffix.lower() in propustyty:
            continue
        if rozshyrennia is not None and f.suffix.lower() not in rozshyrennia:
            continue
        try:
            t = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if zaminyty_noreply and VLASNYK_NOREPLY in t:
            t = ochyshchennia_adres(t)
            f.write_text(t, encoding="utf-8")
        for m in SEKRETY.finditer(t):
            sekrety.append(f"{f.relative_to(P)}: {m.group(0)[:12]}…")
        for m in ADRESA.finditer(t):
            if m.group(0) not in DOZVOLENI_ADRESY:
                adresy.add(f"{f.relative_to(P)}: {m.group(0)}")
    return sekrety, adresy


def sumy(P):
    P = pathlib.Path(P)
    riadky = [f"{hashlib.sha256(f.read_bytes()).hexdigest()}  ./{f.relative_to(P).as_posix()}"
              for f in sorted(x for x in P.rglob("*") if x.is_file() and x.name != "SHA256SUMS.txt")]
    (P / "SHA256SUMS.txt").write_text("\n".join(riadky) + "\n", encoding="utf-8")
    return riadky


def arkhiv(P, shliakh, korin, riadky_sum):
    P = pathlib.Path(P)
    with zipfile.ZipFile(shliakh, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(x for x in P.rglob("*") if x.is_file()):
            z.write(f, f"{korin}/{f.relative_to(P).as_posix()}")
    with zipfile.ZipFile(shliakh) as z:
        if z.testzip() is not None:
            return "архів пошкоджено"
        for riadok in riadky_sum:
            h, shl = riadok.split("  ./", 1)
            if hashlib.sha256(z.read(f"{korin}/{shl}")).hexdigest() != h:
                return f"контрольна сума не збігається: {shl}"
    return None


# 1.1: персональні дані учасників справ у результатах контрольних запусків (аудит ЄДРСР, раунд 1, № 28)
KOLONKY_UCHASNYKIV = {"uchasnyky", "case_involved", "participants", "involved", "litigants", "storony", "uchasnyky_spravy"}
VYLUCHENO = "[вилучено: учасники справи]"
DATA_NAR = re.compile(r"(?i)(дат[аиі]\s+народження|д\.\s?н\.|р\.\s?н\.|н\.\s?р\.|народ(?:ився|илася|ження))[^\n,;)]*"
                      r"|\b\d{1,2}[./]\d{1,2}[./](?:19|20)\d{2}\s*(?:р\.\s?н\.|року\s+народження)")
RIADOK_UCHASNYKIV = re.compile(r"(?im)^(\s*(?:Учасник[иі]?(?:\s+справи)?|participants|case_involved|uchasnyky)\b[^:\n]*:).*$")
TEKSTOVI_ZNEOSOB = {".tsv", ".csv", ".log", ".txt", ".json", ".md", ".out", ".err", ""}
DVIIKOVI_PEREVIRYTY = {".xlsx", ".xls", ".pdf", ".parquet", ".docx", ".zip", ".gz", ".xz", ".rtf"}


def _tablytsia(t, rozdil):
    """TSV/CSV: значення колонок учасників → VYLUCHENO; (новий текст, кількість)."""
    riadky = list(csv.reader(io.StringIO(t), delimiter=rozdil))
    if not riadky:
        return t, 0
    idx = [i for i, k in enumerate(riadky[0]) if k.strip().lower() in KOLONKY_UCHASNYKIV]
    n = 0
    for r in riadky[1:]:
        for i in idx:
            if i < len(r) and r[i].strip():
                r[i] = VYLUCHENO
                n += 1
    for r in riadky[1:]:
        for i, v in enumerate(r):
            v2, k = DATA_NAR.subn("[вилучено: дата народження]", v)
            if k:
                r[i], n = v2, n + k
    if not n:
        return t, 0
    buf = io.StringIO()
    csv.writer(buf, delimiter=rozdil, lineterminator="\n").writerows(riadky)
    return buf.getvalue(), n


def _json(o):
    n = 0
    if isinstance(o, dict):
        for k in list(o):
            if k.lower() in KOLONKY_UCHASNYKIV and o[k]:
                o[k], n = VYLUCHENO, n + 1
            else:
                o[k], m = _json(o[k])
                n += m
    elif isinstance(o, list):
        for i, v in enumerate(o):
            o[i], m = _json(v)
            n += m
    elif isinstance(o, str):
        o, m = DATA_NAR.subn("[вилучено: дата народження]", o)
        n += m
    return o, n


def zneosobyty(T):
    """Знеособити текстові файли теки T на місці → (змінені [(відносний шлях, замін)], двійкові [відносні шляхи])."""
    T = pathlib.Path(T)
    zminy, dviikovi = [], []
    for f in sorted(x for x in T.rglob("*") if x.is_file()):
        rel = f.relative_to(T).as_posix()
        suf = f.suffix.lower()
        if suf in DVIIKOVI_PEREVIRYTY:
            dviikovi.append(rel)
            continue
        if suf not in TEKSTOVI_ZNEOSOB:
            continue
        try:
            t = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            dviikovi.append(rel)
            continue
        n = 0
        if suf in (".tsv", ".csv"):
            t2, n = _tablytsia(t, "\t" if suf == ".tsv" else ",")
        elif suf == ".json":
            try:
                o, n = _json(json.loads(t))
                t2 = json.dumps(o, ensure_ascii=False, indent=1) if n else t
            except ValueError:
                t2, n = t, 0
        else:
            t2, n = t, 0
        if suf not in (".tsv", ".csv") and (suf != ".json" or not n):
            t2, k1 = RIADOK_UCHASNYKIV.subn(lambda m: m.group(1) + " " + VYLUCHENO, t2)
            t2, k2 = DATA_NAR.subn("[вилучено: дата народження]", t2)
            n += k1 + k2
        if n:
            f.write_text(t2, encoding="utf-8")
            zminy.append((rel, n))
    return zminy, dviikovi
