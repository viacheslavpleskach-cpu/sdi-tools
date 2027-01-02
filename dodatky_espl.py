#!/usr/bin/env python3
"""Додатки до подань у ЄСПЛ (і подібних подань): збирання окремих PDF за переліком і звірка посилань на них.

Автор: В'ячеслав Плескач. 1.0, 02.01.2027 (реєстр пропозицій СДІ, № 602, 603).

Навіщо. Для справ «Плескач проти України» (35686/22; 36557/21, 60835/21) додатки двічі збирали разовим кодом чату:
обкладинка зі змістом, штамп на кожній сторінці, без клікабельних посилань, автор у метаданих, межа eComms 50 МБ на файл.
Посилання в тексті подання й самі файли розходилися (посилання без файла, пропуск у нумерації).

Команди:
  python3 -I dodatky_espl.py zibraty perelik.csv --vyvid <тека> [--sprava "Applications nos. …"] [--avtor "…"] [--mezha-mb 50] [--tilky A-3,A-7]
  python3 -I dodatky_espl.py zvirka <текст подання: .md, .txt або .docx> --teka <тека з Annex_A-n_*.pdf> [--perelik perelik.csv]

perelik.csv (UTF-8, роздільник — кома; один рядок — одна частина додатка; поля додатка — у першому його рядку):
  annex        — A-1, A-2, … (обов'язкове в кожному рядку)
  slug         — частина назви файла латиницею (Annex_A-1_<slug>.pdf)
  title_uk     — назва додатка українською (обкладинка)
  title_en     — назва англійською (обкладинка, метадані)
  part         — назва частини для змісту
  path         — файл частини: .pdf; .docx, .doc, .odt, .rtf, .txt — через LibreOffice (soffice); .html, .htm — роздруківка
                 сторінки без зміни вмісту (Chrome через playwright; лише стиль друку, що знімає обмеження прокрутки)
  first, last  — сторінки частини (необов'язково, з 1)
  note         — примітка англійською на обкладинці (кілька — через « | »)

Вихід zibraty: Annex_<n>_<slug>.pdf — обкладинка (справа, назва англійською й українською, зміст зі сторінками, примітки),
штамп «Annex A-n · сторінка/усього» у правому верхньому куті кожної сторінки, без анотацій (посилань), автор у метаданих.
Файл понад --mezha-mb — рядок «ПОНАД МЕЖУ» і код 3. Файли частин не змінюються.

zvirka: номери «додаток A-n», «Annex A-n», «[A-n]» у тексті проти файлів теки (і переліку, якщо дано): посилання без файла,
файл без посилання, пропуски в нумерації. Код 0 — розбіжностей немає, 1 — є, 2 — помилка входу.
"""
import argparse
import csv
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

__version__ = "1.0"
AVTOR = "В'ячеслав Плескач"
SHRYFTY = ["/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
SHRYFTY_B = ["/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
NOMER = re.compile(r"A-(\d{1,3})\b")


class Pomylka(Exception):
    pass


def kliuch(annex):
    m = re.fullmatch(r"A-(\d{1,3})", annex.strip())
    if not m:
        raise Pomylka(f"Незрозумілий номер додатка: «{annex}» (потрібно A-1, A-2, …)")
    return int(m.group(1))


# ---------- перелік ----------

def chytaty_perelik(shliakh):
    dodatky = {}
    poriadok = []
    with open(shliakh, encoding="utf-8-sig", newline="") as f:
        for i, r in enumerate(csv.DictReader(f), 2):
            r = {k.strip(): (v or "").strip() for k, v in r.items() if k}
            if not r.get("annex"):
                raise Pomylka(f"{shliakh}, рядок {i}: порожнє поле annex")
            a = r["annex"]
            kliuch(a)
            if a not in dodatky:
                dodatky[a] = {"annex": a, "slug": r.get("slug", ""), "title_uk": r.get("title_uk", ""),
                              "title_en": r.get("title_en", ""), "notes": [], "parts": []}
                poriadok.append(a)
            d = dodatky[a]
            for pole in ("slug", "title_uk", "title_en"):
                if r.get(pole) and not d[pole]:
                    d[pole] = r[pole]
            if r.get("note"):
                d["notes"] += [n.strip() for n in r["note"].split(" | ") if n.strip()]
            if r.get("path"):
                d["parts"].append({"part": r.get("part") or os.path.basename(r["path"]), "path": r["path"],
                                   "first": int(r["first"]) if r.get("first") else None,
                                   "last": int(r["last"]) if r.get("last") else None})
    for a in poriadok:
        d = dodatky[a]
        if not d["parts"]:
            raise Pomylka(f"Додаток {a}: немає жодної частини (поле path)")
        if not d["title_en"]:
            raise Pomylka(f"Додаток {a}: немає назви англійською (title_en)")
        if not d["slug"]:
            d["slug"] = re.sub(r"[^A-Za-z0-9]+", "_", d["title_en"]).strip("_")[:60] or "annex"
    return [dodatky[a] for a in sorted(poriadok, key=kliuch)]


# ---------- перетворення частин у PDF ----------

def soffice_pdf(shliakh, tymch):
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise Pomylka(f"Для {shliakh} потрібен LibreOffice (soffice), його немає")
    subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", tymch, shliakh],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    rez = os.path.join(tymch, os.path.splitext(os.path.basename(shliakh))[0] + ".pdf")
    if not os.path.exists(rez):
        raise Pomylka(f"LibreOffice не перетворив {shliakh}")
    return rez


STYL_DRUKU = ('<style media="print">*{overflow:visible!important;max-height:none!important}'
              '[style*="overflow: auto"],[style*="overflow:auto"]{height:auto!important}</style>')


def html_pdf(shliakh, tymch):
    """Роздруківка збереженої сторінки: вміст не змінюється, додається лише стиль друку; мережу й JavaScript вимкнено."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        raise Pomylka(f"Для {shliakh} потрібен пакет playwright (pip install playwright) і Chrome") from e
    with open(shliakh, encoding="utf-8", errors="replace") as f:
        s = f.read()
    i = s.lower().find("</head>")
    kopiia = os.path.join(tymch, "druk_" + os.path.basename(shliakh))
    with open(kopiia, "w", encoding="utf-8") as f:
        f.write(s[:i] + STYL_DRUKU + s[i:] if i >= 0 else STYL_DRUKU + s)
    rez = os.path.join(tymch, os.path.splitext(os.path.basename(shliakh))[0] + "_html.pdf")
    chrome = next((p for p in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser") if os.path.exists(p)), None)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"]) if chrome else p.chromium.launch(args=["--no-sandbox"])
        ctx = b.new_context(java_script_enabled=False)
        ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file://") else r.abort())
        pg = ctx.new_page()
        pg.goto("file://" + os.path.abspath(kopiia), wait_until="commit", timeout=60000)
        pg.wait_for_timeout(2000)
        pg.emulate_media(media="print")
        pg.pdf(path=rez, format="A4", print_background=True, scale=1.3,
               margin={"top": "12mm", "bottom": "12mm", "left": "12mm", "right": "12mm"})
        b.close()
    return rez


def yak_pdf(shliakh, tymch):
    if not os.path.exists(shliakh):
        raise Pomylka(f"Немає файла частини: {shliakh}")
    r = os.path.splitext(shliakh)[1].lower()
    if r == ".pdf":
        return shliakh
    if r in (".html", ".htm"):
        return html_pdf(shliakh, tymch)
    if r in (".docx", ".doc", ".odt", ".rtf", ".txt"):
        return soffice_pdf(shliakh, tymch)
    raise Pomylka(f"Непідтримуваний тип частини: {shliakh}")


# ---------- обкладинка й штамп ----------

def shryft():
    """Власні назви шрифтів, щоб не залежати від шрифтів, зареєстрованих іншими модулями в тому самому процесі."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.fonts import addMapping
    if "DodatkyEspl" in pdfmetrics.getRegisteredFontNames():
        return "DodatkyEspl", "DodatkyEsplB"
    z = next((p for p in SHRYFTY if os.path.exists(p)), None)
    zb = next((p for p in SHRYFTY_B if os.path.exists(p)), None)
    if not z:
        raise Pomylka("Немає шрифту DejaVu для кирилиці (/usr/share/fonts/truetype/dejavu)")
    pdfmetrics.registerFont(TTFont("DodatkyEspl", z))
    pdfmetrics.registerFont(TTFont("DodatkyEsplB", zb or z))
    for zhyr, kursyv, nazva in ((0, 0, "DodatkyEspl"), (1, 0, "DodatkyEsplB"), (0, 1, "DodatkyEspl"), (1, 1, "DodatkyEsplB")):
        addMapping("DodatkyEspl", zhyr, kursyv, nazva)
        addMapping("DodatkyEsplB", zhyr, kursyv, nazva)
    return "DodatkyEspl", "DodatkyEsplB"


def obkladynka(d, zmist, sprava):
    from pypdf import PdfReader
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape as E
    z, zb = shryft()
    b = ParagraphStyle("b", fontName=z, fontSize=10.5, leading=14)
    sm = ParagraphStyle("s", parent=b, fontSize=8.5, leading=11)
    h1 = ParagraphStyle("h1", parent=b, fontName=zb, fontSize=14, leading=18, spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=b, fontName=zb, fontSize=11, leading=15, spaceBefore=8, spaceAfter=3)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=22 * mm, rightMargin=18 * mm, topMargin=22 * mm, bottomMargin=18 * mm)
    a = d["annex"]
    S = []
    if sprava:
        S += [Paragraph(E(sprava), sm), Spacer(1, 10)]
    S += [Paragraph(f"Annex {a} / Додаток {a}", h1), Paragraph(E(d["title_en"]), h2)]
    if d["title_uk"]:
        S.append(Paragraph(E(d["title_uk"]), b))
    S += [Spacer(1, 8), Paragraph("Contents / Зміст", h2)]
    dani = [[Paragraph("<b>No.</b>", sm), Paragraph("<b>Document / Документ</b>", sm), Paragraph("<b>Pages / Сторінки</b>", sm)]]
    for i, (nazva, st) in enumerate(zmist, 1):
        dani.append([Paragraph(str(i), sm), Paragraph(E(nazva), sm), Paragraph(st, sm)])
    t = Table(dani, colWidths=[12 * mm, 125 * mm, 30 * mm], repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee"))]))
    S.append(t)
    if d["notes"]:
        S.append(Paragraph("Notes / Примітки", h2))
        for n in d["notes"]:
            S += [Paragraph(E(n), sm), Spacer(1, 3)]
    doc.build(S)
    buf.seek(0)
    return PdfReader(buf)


def shtamp(annex, n, vsogo):
    from pypdf import PdfReader
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    z, _ = shryft()
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont(z, 8)
    c.drawRightString(A4[0] - 12 * mm, A4[1] - 8 * mm, f"Annex {annex} · {n}/{vsogo}")
    c.save()
    buf.seek(0)
    return PdfReader(buf).pages[0]


def zibraty_odyn(d, vyvid, sprava, avtor, tymch):
    from pypdf import PdfReader, PdfWriter, Transformation
    from pypdf.generic import NameObject
    from reportlab.lib.pagesizes import A4
    chastyny = []
    for p in d["parts"]:
        r = PdfReader(yak_pdf(p["path"], tymch))
        n = len(r.pages)
        f = (p["first"] or 1) - 1
        l = p["last"] or n
        if not (0 <= f < l <= n):
            raise Pomylka(f"Додаток {d['annex']}: сторінки {f + 1}–{l} поза межами {p['path']} ({n} с.)")
        chastyny.append((p["part"], [r.pages[i] for i in range(f, l)]))
    zmist, st = [], 2
    for nazva, pl in chastyny:
        zmist.append((nazva, f"{st}–{st + len(pl) - 1}" if len(pl) > 1 else f"{st}"))
        st += len(pl)
    storinky = list(obkladynka(d, zmist, sprava).pages) + [s for _, pl in chastyny for s in pl]
    vsogo = len(storinky)

    def napysaty(stysnuty):
        w = PdfWriter()
        for i, s in enumerate(storinky, 1):
            w.add_page(s)
            nova = w.pages[-1]
            if "/Annots" in nova:
                del nova[NameObject("/Annots")]
            box = nova.mediabox
            shyr, vys = float(box.width), float(box.height)
            sh = shtamp(d["annex"], i, vsogo)
            if abs(shyr - A4[0]) < 5 and abs(vys - A4[1]) < 5:
                nova.merge_page(sh)
            else:
                k = shyr / A4[0]
                nova.merge_transformed_page(sh, Transformation().scale(k, k).translate(0, vys - A4[1] * k))
        w.add_metadata({"/Author": avtor, "/Title": f"Annex {d['annex']}. {d['title_en']}", "/Producer": "", "/Creator": ""})
        if stysnuty:
            w.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
        buf = io.BytesIO()
        w.write(buf)
        return buf.getvalue()

    try:
        dani = napysaty(True)
    except Exception:  # напр., JBIG2 без jbig2dec: стиснення пропускається, файл пишеться наново
        dani = napysaty(False)
    shliakh = os.path.join(vyvid, f"Annex_{d['annex']}_{d['slug']}.pdf")
    with open(shliakh, "wb") as f:
        f.write(dani)
    return shliakh, vsogo, len(dani)


def zibraty(args):
    dodatky = chytaty_perelik(args.perelik)
    if args.tilky:
        tilky = {t.strip() for t in args.tilky.split(",")}
        dodatky = [d for d in dodatky if d["annex"] in tilky]
    os.makedirs(args.vyvid, exist_ok=True)
    kod = 0
    with tempfile.TemporaryDirectory() as tymch:
        for d in dodatky:
            shliakh, st, bait = zibraty_odyn(d, args.vyvid, args.sprava, args.avtor, tymch)
            mb = bait / 1e6
            ponad = mb > args.mezha_mb
            kod = 3 if ponad else kod
            print(f"{d['annex']}\t{os.path.basename(shliakh)}\t{st} с.\t{mb:.1f} МБ" + ("\tПОНАД МЕЖУ" if ponad else ""))
    return kod


# ---------- звірка ----------

def tekst_podannia(shliakh):
    if shliakh.lower().endswith(".docx"):
        with zipfile.ZipFile(shliakh) as z:
            x = z.read("word/document.xml").decode("utf-8")
        x = re.sub(r"</w:p>", "\n", x)
        return re.sub(r"<[^>]+>", "", x)
    with open(shliakh, encoding="utf-8") as f:
        return f.read()


POSYLANNIA = re.compile(r"(?:додат(?:ок|ки|ку|ком|ків|ках)|Annex(?:es)?)\s*\\?\[?\s*(A-\d{1,3}(?:\s*(?:,|і|та|and|–|-)\s*A-\d{1,3})*)"
                        r"|\\?\[(A-\d{1,3})\\?\]", re.I)


def posylannia(tekst):
    nomery = set()
    for m in POSYLANNIA.finditer(tekst):
        grupa = m.group(1) or m.group(2)
        cisla = [int(n) for n in NOMER.findall(grupa)]
        if re.search(r"A-\d+\s*[–-]\s*A-\d+", grupa) and len(cisla) == 2:
            nomery.update(range(cisla[0], cisla[1] + 1))
        else:
            nomery.update(cisla)
    # рядки таблиці переліку: «| A-5 |»
    nomery.update(int(n) for n in re.findall(r"^\|\s*A-(\d{1,3})\s*\|", tekst, re.M))
    return nomery


def zvirka(args):
    tekst = tekst_podannia(args.tekst)
    u_teksti = posylannia(tekst)
    faily = {}
    for f in os.listdir(args.teka):
        m = re.fullmatch(r"Annex_A-(\d{1,3})_.*\.pdf", f)
        if m:
            faily.setdefault(int(m.group(1)), []).append(f)
    u_pereliku = {kliuch(d["annex"]) for d in chytaty_perelik(args.perelik)} if args.perelik else None
    rozb = 0
    vsi = u_teksti | set(faily) | (u_pereliku or set())
    print(f"У тексті: {len(u_teksti)} номерів; файлів: {len(faily)}" + (f"; у переліку: {len(u_pereliku)}" if u_pereliku is not None else ""))
    for n in sorted(vsi):
        vady = []
        if n in u_teksti and n not in faily:
            vady.append("посилання без файла")
        if n in faily and n not in u_teksti:
            vady.append("файл без посилання в тексті")
        if n in faily and len(faily[n]) > 1:
            vady.append("кілька файлів: " + ", ".join(sorted(faily[n])))
        if u_pereliku is not None and (n in u_teksti or n in faily) and n not in u_pereliku:
            vady.append("немає в переліку")
        if vady:
            rozb += 1
            print(f"A-{n}: " + "; ".join(vady))
    if vsi:
        propusky = [n for n in range(1, max(vsi) + 1) if n not in vsi]
        if propusky:
            rozb += 1
            print("Пропуски в нумерації: " + ", ".join(f"A-{n}" for n in propusky))
    print("Розбіжностей немає" if not rozb else f"Розбіжностей: {rozb}")
    return 1 if rozb else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Додатки до подань у ЄСПЛ: збирання PDF і звірка посилань")
    ap.add_argument("--version", action="version", version=__version__)
    sp = ap.add_subparsers(dest="komanda", required=True)
    z = sp.add_parser("zibraty", help="зібрати Annex_A-n_*.pdf за переліком CSV")
    z.add_argument("perelik")
    z.add_argument("--vyvid", required=True)
    z.add_argument("--sprava", default="", help="рядок справи на обкладинці, напр. «Applications nos. 36557/21 and 60835/21, Pleskach v. Ukraine»")
    z.add_argument("--avtor", default=AVTOR)
    z.add_argument("--mezha-mb", type=float, default=50.0)
    z.add_argument("--tilky", default="", help="лише ці додатки, через кому")
    v = sp.add_parser("zvirka", help="звірити посилання на додатки в тексті з файлами")
    v.add_argument("tekst")
    v.add_argument("--teka", required=True)
    v.add_argument("--perelik")
    a = ap.parse_args(argv)
    try:
        return zibraty(a) if a.komanda == "zibraty" else zvirka(a)
    except Pomylka as e:
        print(f"ПОМИЛКА: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
