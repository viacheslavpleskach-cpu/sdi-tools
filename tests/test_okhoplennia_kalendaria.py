"""Офлайн-тести okhoplennia_kalendaria.py (реєстр пропозицій СДІ, № 466). Автор: В'ячеслав Плескач. Справи, норми й тексти вигадані."""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import okhoplennia_kalendaria as o  # noqa: E402

try:
    import openpyxl
except ImportError:
    openpyxl = None

TEKST = """ПОСТАНОВА
Суд першої інстанції помилково застосував шестимісячний строк звернення до вимоги видати довідку про грошове забезпечення (№ 999/10/25).
Відповідно до пункту 41 висновку Консультативної ради європейських суддів суд першої інстанції помилково не названо.
ПОСТАНОВИВ: Апеляційну скаргу задовольнити. Рішення окружного суду скасувати, позов задовольнити."""


def tykho(*a):
    v, p = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(v), contextlib.redirect_stderr(p):
        k = o.main(list(a))
    return k, v.getvalue() + p.getvalue()


def tablytsia(shliakh):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Пенсії"
    ws.append(["№", "Тема", "Питання", "Норма", "Правило", "Справа №"])
    ws.append([1, "Строк", "Строк звернення: вимога видати довідку про грошове забезпечення", "Ст. 122 КАС", "Строк не застосовується", "999/10/25"])
    ws.append([2, "Розмір", "Максимальний розмір пенсії", "Ст. 43", "Не обмежувати", "999/11/25"])
    n = wb.create_sheet("Не цитувати – решта")
    n.append(["Питання", "Справа №"])
    n.append(["Старе", "999/10/25"])
    wb.save(shliakh)


@unittest.skipUnless(openpyxl, "openpyxl")
class Vidbir(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = self.t.name
        tablytsia(self.f("k.xlsx"))
        os.mkdir(self.f("texts"))
        with open(self.f("texts/140000001.txt"), "w", encoding="utf-8") as g:
            g.write(TEKST)
        with open(self.f("sk.tsv"), "w", encoding="utf-8") as g:
            g.write("doc_id\tcause_num\n140000001\t999/50/25\n140000002\t999/51/25\n")

    def tearDown(self):
        self.t.cleanup()

    def f(self, x):
        return os.path.join(self.d, x)

    def test_vidbir(self):
        k, v = tykho("vidbir", "--tablytsia", self.f("k.xlsx"), "--in", self.f("sk.tsv"), "--dir", self.f("texts"), "--out", self.f("o"))
        self.assertEqual(k, 0)
        with open(self.f("o.md"), encoding="utf-8") as g:
            z = g.read()
        self.assertIn("рядків календаря: 2", z)                      # «Не цитувати» не враховано
        self.assertIn("Без тексту: 999/51/25", z)
        self.assertIn("Названо в постанові: Пенсії, № 1", z)
        self.assertIn("За словами: Пенсії, № 1", z)
        self.assertNotIn("Консультативної", z)
        self.assertIn("Результат: Рішення окружного суду скасувати", z)
        self.assertEqual(len(o.tsv(self.f("o_kody.tsv"))), 2)
        self.assertEqual(tykho("pidsumok", "--kody", self.f("o_kody.tsv"))[0], 1)       # кодів ще немає

    def test_vybirka_stala(self):
        a = ("vidbir", "--tablytsia", self.f("k.xlsx"), "--in", self.f("sk.tsv"), "--dir", self.f("texts"), "--maks", "1", "--out")
        tykho(*a, self.f("a"))
        tykho(*a, self.f("b"))
        self.assertEqual(o.tsv(self.f("a_kody.tsv")), o.tsv(self.f("b_kody.tsv")))
        self.assertEqual(len(o.tsv(self.f("a_kody.tsv"))), 1)

    def test_brak_danykh(self):
        self.assertEqual(tykho("vidbir", "--tablytsia", self.f("k.xlsx"), "--in", self.f("nemaie.tsv"), "--dir", self.f("texts"))[0], 2)


class Pidsumok(unittest.TestCase):
    def kody(self, *k):
        t = tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False, encoding="utf-8")
        t.write("doc_id\tsprava\tkod\ttema\n" + "".join(f"14000000{i}\t999/{i}/25\t{x}\tтема {i}\n" for i, x in enumerate(k)))
        t.close()
        self.addCleanup(os.unlink, t.name)
        return t.name

    def test_chastka(self):
        k, v = tykho("pidsumok", "--kody", self.kody("є", "є", "є", "немає", "інше", "спірно"))
        self.assertEqual(k, 0)
        self.assertIn("Охоплення: 3 з 5 (60%", v)
        self.assertIn("зі спірними — 80%", v)
        self.assertIn("не в нормі: 1 з 6", v)
        self.assertIn("тема 3 (№ 999/3/25", v)
        self.assertIn("Менше 30 справ", v)

    def test_nevidomyi_kod(self):
        self.assertEqual(tykho("pidsumok", "--kody", self.kody("є", "так"))[0], 1)

    def test_lyshe_inshe(self):
        k, v = tykho("pidsumok", "--kody", self.kody("інше"))
        self.assertEqual(k, 0)
        self.assertIn("не рахується", v)

    def test_vilson(self):
        d, v = o.vilson(37, 50)
        self.assertAlmostEqual(d, 0.604, places=3)
        self.assertAlmostEqual(v, 0.841, places=3)


if __name__ == "__main__":
    unittest.main()
