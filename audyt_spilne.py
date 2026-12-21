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
        1.2 (20.12.2026; аудит ЄДРСР № 28, залишок — вкладені файли): XLSX знеособлюються так само (колонки учасників
        за заголовком, зокрема «Учасники», «Учасники справи», «Сторони»; дати народження в будь-якій комірці), а в
        перелік неперевірених потрапляють лише ті, яких не вдалося відкрити (і PDF, parquet, архіви).
        1.3 (20.12.2026; аудит ЄДРСР № 28, залишок): vyluchyty_neperevireni — двійкові файли, які не знеособлюються,
        у пакет не йдуть без перевірки: PDF — текст (pypdf) на учасників справ і дати народження, знайдено чи текст не
        прочитано — файл вилучається з пакета; parquet, архіви, DOCX, XLS, RTF — вилучаються завжди (результати
        запусків є в TSV); причина кожного вилучення — у переліку.
        1.4.1 (21.12.2026; «Можливості покращення» черги Г рецензії R3, № 46): адреса власника в константі
        VLASNYK_NOREPLY збирається з частин — у тексті модуля її немає, тож знеособлення пакета не замінює її
        позначкою й модуль у пакеті поводиться так само, як у клоні (тест test_zamina_i_rozshyrennia проходить і з архіву).
        1.4 (21.12.2026; незалежний аудит ЄДРСР, рецензія раунду 3, № 44; патч аудитора): рядки з ролями учасників
        («Позивач», «Відповідач», «Заявник», «Свідок», «Скаржник», «Представник», «Потерпілий», «Обвинувачений»)
        знеособлюються в журналах і в рядкових значеннях JSON; файли з невідомим розширенням ідуть у перелік
        неперевірених (і вилучаються); PDF — посторінково: сторінка без тексту, із зображенням чи анотаціями, вкладення
        у файлі — «текст не прочитано», файл вилучається. Знеособлення за шаблонами не є повним — вільний текст і
        вкладення перевіряються вручну до передачі.
"""
import csv
import io
import json
import hashlib
import pathlib
import re
import zipfile

VERSIIA = "1.4.1"
VLASNYK_NOREPLY = "viacheslavpleskach-cpu" + "@users.noreply.github.com"  # 1.4.1: без літерала в тексті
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
RIADOK_UCHASNYKIV = re.compile(r"(?im)^(\s*(?:Позивач\w*|Відповідач\w*|Заявник\w*|Свідок\w*|Скаржник\w*|Представник\w*|Потерпіл\w*|Обвинувачен\w*|Учасник[иі]?(?:\s+справи)?|participants|case_involved|uchasnyky)\b[^:\n]*:).*$")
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
        o, k = RIADOK_UCHASNYKIV.subn(lambda m: m.group(1) + " " + VYLUCHENO, o)
        n += k
        o, m = DATA_NAR.subn("[вилучено: дата народження]", o)
        n += m
    return o, n


ZAHOLOVKY_UCHASNYKIV = {"учасники", "учасники справи", "сторони", "сторони справи", "учасники (протокол)"}


def _xlsx(f):
    """1.2: XLSX на місці — колонки учасників (заголовок у першому рядку аркуша) і дати народження в комірках.
    → кількість замін або None, якщо файл не відкрився."""
    try:
        import openpyxl
        wb = openpyxl.load_workbook(f)
    except Exception:  # noqa: BLE001 — немає openpyxl чи файл пошкоджено: лишається в переліку неперевірених
        return None
    n = 0
    for ws in wb.worksheets:
        idx = set()
        for c in next(ws.iter_rows(min_row=1, max_row=1), ()):
            h = str(c.value or "").strip().lower()
            if h in KOLONKY_UCHASNYKIV or h in ZAHOLOVKY_UCHASNYKIV:
                idx.add(c.column)
        for row in ws.iter_rows(min_row=2):
            for c in row:
                if not isinstance(c.value, str) or not c.value.strip():
                    continue
                if c.column in idx:
                    c.value, n = VYLUCHENO, n + 1
                    continue
                v2, k = DATA_NAR.subn("[вилучено: дата народження]", c.value)
                if k:
                    c.value, n = v2, n + k
    if n:
        wb.save(f)
    return n


PDF_UCHASNYK = re.compile(r"(?i)\b(?:позивач\w*|відповідач\w*|скаржник\w*|заявник\w*|потерпіл\w*|обвинувачен\w*|"
                          r"учасник\w*\s+справи|представник\w*)\s*:\s*(?!ОСОБА_|\[вилучено)[А-ЯІЇЄҐ][а-яіїєґʼ'’-]+\s+[А-ЯІЇЄҐ]")
PDF_DATA_NAR = re.compile(r"\b\d{1,2}[./]\d{1,2}[./](?:19|20)\d{2}\s*(?:р\.\s?н\.|року\s+народження)")


def _pdf_tekst(f):
    try:
        from pypdf import PdfReader
        doc = PdfReader(str(f))
        pages = []
        for page in doc.pages:
            value = page.extract_text() or ""
            if not value.strip() or len(page.images) or page.get('/Annots'):
                return None
            pages.append(value)
        if doc.attachments or not pages:
            return None
        return "\n".join(pages)
    except Exception:  # noqa: BLE001 — немає pypdf чи файл пошкоджено
        return None


def vyluchyty_neperevireni(T, dviikovi):
    """1.3: двійкові файли з переліку zneosobyty — PDF перевірити за текстом, решту вилучити з пакета.
    → (вилучені [(відносний шлях, причина)], перевірені PDF [відносні шляхи])."""
    T = pathlib.Path(T)
    vyl, perev = [], []
    for rel in dviikovi:
        f = T / rel
        if not f.is_file():
            continue
        if f.suffix.lower() == ".pdf":
            t = _pdf_tekst(f)
            if not t or not t.strip():
                prychyna = "PDF: текст не прочитано — не перевірено на учасників справ"
            elif PDF_UCHASNYK.search(t) or PDF_DATA_NAR.search(t):
                prychyna = "PDF: є учасники справи чи дата народження"
            else:
                perev.append(rel)
                continue
        else:
            prychyna = f"{f.suffix.lower() or 'без розширення'}: вміст не знеособлюється — не передається"
        f.unlink()
        vyl.append((rel, prychyna))
    return vyl, perev


def zneosobyty(T):
    """Знеособити текстові файли теки T на місці → (змінені [(відносний шлях, замін)], двійкові [відносні шляхи])."""
    T = pathlib.Path(T)
    zminy, dviikovi = [], []
    for f in sorted(x for x in T.rglob("*") if x.is_file()):
        rel = f.relative_to(T).as_posix()
        suf = f.suffix.lower()
        if suf == ".xlsx":
            k = _xlsx(f)
            if k is None:
                dviikovi.append(rel)
            elif k:
                zminy.append((rel, k))
            continue
        if suf in DVIIKOVI_PEREVIRYTY:
            dviikovi.append(rel)
            continue
        if suf not in TEKSTOVI_ZNEOSOB:
            dviikovi.append(rel)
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
