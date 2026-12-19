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
"""
import hashlib
import pathlib
import re
import zipfile

VERSIIA = "1.0"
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
