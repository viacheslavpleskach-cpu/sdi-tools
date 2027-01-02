"""Офлайн-тести dodatky_espl.py: збирання додатків до подань у ЄСПЛ і звірка посилань на них (без мережі).

Автор: В'ячеслав Плескач. З 02.01.2027 (реєстр пропозицій СДІ, № 602, 603). Назви й тексти вигадані.
Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import csv
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

try:
    import pypdf  # noqa: F401
    import reportlab  # noqa: F401
    PAKETY = True
except ImportError:
    PAKETY = False

import dodatky_espl as D  # noqa: E402


def pdf_z_tekstom(shliakh, storinky, z_posylanniam=False, landscape=False):
    from reportlab.lib.pagesizes import A4, landscape as lsc
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(shliakh, pagesize=lsc(A4) if landscape else A4)
    for i in range(storinky):
        c.drawString(72, 700 if not landscape else 500, f"Storinka {i + 1}")
        if z_posylanniam:
            c.linkURL("https://example.org/", (72, 690, 200, 710))
        c.showPage()
    c.save()


def zapysaty_perelik(shliakh, riadky):
    polia = ["annex", "slug", "title_uk", "title_en", "part", "path", "first", "last", "note"]
    with open(shliakh, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=polia)
        w.writeheader()
        for r in riadky:
            w.writerow({k: r.get(k, "") for k in polia})


def tykho(fn, *a):
    buf = io.StringIO()
    with redirect_stdout(buf):
        kod = fn(*a)
    return kod, buf.getvalue()


@unittest.skipUnless(PAKETY, "потрібні pypdf і reportlab (tests/vymohy.txt)")
class TestZibraty(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = self.t.name
        pdf_z_tekstom(os.path.join(self.d, "a.pdf"), 3, z_posylanniam=True)
        pdf_z_tekstom(os.path.join(self.d, "b.pdf"), 5)
        pdf_z_tekstom(os.path.join(self.d, "c.pdf"), 1, landscape=True)
        self.perelik = os.path.join(self.d, "p.csv")
        zapysaty_perelik(self.perelik, [
            {"annex": "A-2", "slug": "Letter", "title_uk": "Лист", "title_en": "Letter", "part": "Лист", "path": os.path.join(self.d, "a.pdf"),
             "note": "First note | Second note"},
            {"annex": "A-1", "slug": "Decision", "title_en": "Decision", "part": "Частина 1", "path": os.path.join(self.d, "b.pdf"), "first": "2", "last": "4"},
            {"annex": "A-1", "part": "Квитанція", "path": os.path.join(self.d, "c.pdf")},
        ])
        self.vyvid = os.path.join(self.d, "out")

    def tearDown(self):
        self.t.cleanup()

    def test_faily_storinky_shtamp_metadani(self):
        from pypdf import PdfReader
        kod, vyvid = tykho(D.main, ["zibraty", self.perelik, "--vyvid", self.vyvid, "--sprava", "Application no. 1/00"])
        self.assertEqual(kod, 0, vyvid)
        self.assertEqual(sorted(os.listdir(self.vyvid)), ["Annex_A-1_Decision.pdf", "Annex_A-2_Letter.pdf"])
        r1 = PdfReader(os.path.join(self.vyvid, "Annex_A-1_Decision.pdf"))
        self.assertEqual(len(r1.pages), 1 + 3 + 1)
        self.assertEqual(r1.metadata["/Author"], D.AVTOR)
        obkl = r1.pages[0].extract_text()
        self.assertIn("Annex A-1", obkl)
        self.assertIn("2–4", obkl)       # частина 1 — с. 2–4 файла додатка
        self.assertIn("Application no. 1/00", obkl)
        for i, s in enumerate(r1.pages, 1):
            self.assertIn(f"Annex A-1 · {i}/5", s.extract_text())
        self.assertIn("Storinka 2", r1.pages[1].extract_text())   # перша взята сторінка — 2-га файла
        r2 = PdfReader(os.path.join(self.vyvid, "Annex_A-2_Letter.pdf"))
        self.assertTrue(all("/Annots" not in s for s in r2.pages))
        self.assertIn("Second note", r2.pages[0].extract_text())

    def test_mezha_rozmiru(self):
        kod, vyvid = tykho(D.main, ["zibraty", self.perelik, "--vyvid", self.vyvid, "--mezha-mb", "0.0001", "--tilky", "A-2"])
        self.assertEqual(kod, 3)
        self.assertIn("ПОНАД МЕЖУ", vyvid)
        self.assertEqual(os.listdir(self.vyvid), ["Annex_A-2_Letter.pdf"])

    def test_storinky_poza_mezhamy(self):
        zapysaty_perelik(self.perelik, [{"annex": "A-1", "title_en": "X", "path": os.path.join(self.d, "a.pdf"), "first": "2", "last": "9"}])
        self.assertEqual(D.main(["zibraty", self.perelik, "--vyvid", self.vyvid]), 2)

    def test_nemaie_faila(self):
        zapysaty_perelik(self.perelik, [{"annex": "A-1", "title_en": "X", "path": os.path.join(self.d, "nema.pdf")}])
        self.assertEqual(D.main(["zibraty", self.perelik, "--vyvid", self.vyvid]), 2)


class TestPerelik(unittest.TestCase):
    def test_pomylky_pereliku(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "p.csv")
            zapysaty_perelik(p, [{"annex": "B-1", "title_en": "X", "path": "x.pdf"}])
            self.assertRaises(D.Pomylka, D.chytaty_perelik, p)
            zapysaty_perelik(p, [{"annex": "A-1", "path": "x.pdf"}])
            self.assertRaises(D.Pomylka, D.chytaty_perelik, p)   # немає title_en
            zapysaty_perelik(p, [{"annex": "A-1", "title_en": "Only title"}])
            self.assertRaises(D.Pomylka, D.chytaty_perelik, p)   # немає частин
            zapysaty_perelik(p, [{"annex": "A-10", "title_en": "Ten", "path": "x.pdf"}, {"annex": "A-9", "title_en": "Nine: test", "path": "y.pdf"}])
            dod = D.chytaty_perelik(p)
            self.assertEqual([x["annex"] for x in dod], ["A-9", "A-10"])   # порядок за номером, не за рядками
            self.assertEqual(dod[0]["slug"], "Nine_test")


class TestZvirka(unittest.TestCase):
    TEKST = ("**11.** Лист від 19 квітня 2021 року \\[додаток A-1\\]. Див. також [A-3] і Annexes A-5–A-6.\n"
             "Заявник сплатив штраф [додаток A-4].\n\n| A-2 | Окрема думка | § 56 |\n")

    def zvirka(self, faily, perelik=None):
        with tempfile.TemporaryDirectory() as d:
            t = os.path.join(d, "t.md")
            with open(t, "w", encoding="utf-8") as f:
                f.write(self.TEKST)
            teka = os.path.join(d, "out")
            os.makedirs(teka)
            for n in faily:
                open(os.path.join(teka, f"Annex_A-{n}_x.pdf"), "wb").close()
            argv = ["zvirka", t, "--teka", teka]
            if perelik:
                p = os.path.join(d, "p.csv")
                zapysaty_perelik(p, [{"annex": f"A-{n}", "title_en": "X", "path": "x.pdf"} for n in perelik])
                argv += ["--perelik", p]
            return tykho(D.main, argv)

    def test_use_zbihaietsia(self):
        kod, vyvid = self.zvirka([1, 2, 3, 4, 5, 6])
        self.assertEqual(kod, 0, vyvid)
        self.assertIn("Розбіжностей немає", vyvid)

    def test_posylannia_bez_faila_i_propusk(self):
        kod, vyvid = self.zvirka([1, 2, 3, 5, 6, 8])
        self.assertEqual(kod, 1)
        self.assertIn("A-4: посилання без файла", vyvid)
        self.assertIn("A-8: файл без посилання в тексті", vyvid)
        self.assertIn("Пропуски в нумерації: A-7", vyvid)

    def test_perelik(self):
        kod, vyvid = self.zvirka([1, 2, 3, 4, 5, 6], perelik=[1, 2, 3, 4, 5])
        self.assertEqual(kod, 1)
        self.assertIn("A-6: немає в переліку", vyvid)

    def test_diapazon_i_docx(self):
        self.assertEqual(D.posylannia("Annexes A-5–A-7 and Annex A-9"), {5, 6, 7, 9})
        with tempfile.TemporaryDirectory() as d:
            import zipfile
            p = os.path.join(d, "t.docx")
            with zipfile.ZipFile(p, "w") as z:
                z.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>[Annex A-3]</w:t></w:r></w:p></w:body></w:document>")
            self.assertEqual(D.posylannia(D.tekst_podannia(p)), {3})


if __name__ == "__main__":
    unittest.main()
