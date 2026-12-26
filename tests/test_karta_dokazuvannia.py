"""Офлайн-тести karta_dokazuvannia.py (реєстр пропозицій, № 470): обставини, документи й запитання для ухвали про відкриття.

Автор: В'ячеслав Плескач. З 26.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import karta_dokazuvannia as K  # noqa: E402


def zapusk(*a):
    o, e = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
        kod = K.main(list(a))
    return kod, o.getvalue(), e.getvalue()


class Dani(unittest.TestCase):
    def test_sklad(self):
        k = K.kartky()
        self.assertEqual(sorted(k), list(range(1, 25)))
        self.assertEqual([n for n in k if k[n]["orhan"] == "позивач"], [10, 22])
        for n, v in k.items():
            self.assertEqual([x["n"] for x in v["обставина"]], [str(i) for i in range(1, len(v["обставина"]) + 1)], n)
            for x in v["обставина"]:      # кожну обставину хтось має підтвердити
                self.assertTrue(x["vid_orhanu"] or x["vid_inshoi"] or x["pereviriaie_sud"], (n, x["tekst"]))

    def test_bez_krapky_naprykintsi(self):
        for n, v in K.kartky().items():
            for vyd in K.VYDY:
                for x in v[vyd]:
                    for c in ("tekst", "vid_orhanu", "vid_inshoi", "pereviriaie_sud"):
                        self.assertFalse(x[c].endswith((".", ";")), (n, x[c]))
                        self.assertEqual(x[c], x[c].strip())
                        self.assertNotIn("'", x[c])


class Punkt(unittest.TestCase):
    def test_kozhna_kartka(self):
        for n in range(1, 25):
            kod, o, _ = zapusk("punkt", "--kartka", str(n))
            self.assertEqual(kod, 0, n)
            self.assertIn("суд має встановити", o)
            self.assertNotIn("..", o.replace("https://", ""))
            self.assertNotIn(": .", o)

    def test_orhan_vidpovidach(self):
        d = dict(K.abzatsy(K.skladty(K.kartky(), [4])))
        self.assertIn("Витребувати від [відповідач]", d["Пункт 6 шаблону 1"])
        self.assertIn("у строк для відзиву", d["Пункт 6 шаблону 1"])
        self.assertIn("Запропонувати [позивач]", d["Окремий пункт: інша сторона"])
        self.assertNotIn("Витребувати від [позивач]", " ".join(d.values()))

    def test_orhan_pozyvach(self):
        d = dict(K.abzatsy(K.skladty(K.kartky(), [22])))
        self.assertIn("Витребувати від [позивач]", d["Пункт 6 шаблону 1"])
        self.assertNotIn("для відзиву", d["Пункт 6 шаблону 1"])
        self.assertIn("Запропонувати [відповідач]", d["Окремий пункт: інша сторона"])

    def test_obiednannia_bez_povtoriv(self):
        k = K.kartky()
        a, b = K.skladty(k, [4]), K.skladty(k, [4, 4])
        self.assertEqual(a["dokumenty"], b["dokumenty"])
        c = K.skladty(k, [4, 2])
        self.assertEqual(c["obstavyny"][: len(a["obstavyny"])], a["obstavyny"])
        self.assertEqual(len(c["dokumenty"]), len({x.lower() for x in c["dokumenty"]}))

    def test_bez(self):
        k = K.kartky()
        r = K.skladty(k, [5], ["5.2"])
        self.assertEqual(len(r["obstavyny"]), len(k[5]["обставина"]) - 1)
        self.assertEqual(r["zaproponuvaty"], [])
        self.assertEqual(zapusk("punkt", "--kartka", "5", "--bez", "5.99")[0], 2)
        self.assertEqual(zapusk("punkt", "--kartka", "5", "--bez", ",".join(f"5.{i}" for i in range(1, 6)))[0], 2)

    def test_peredchasnist(self):
        self.assertIn("вже порушено право", zapusk("punkt", "--kartka", "4")[1])
        self.assertNotIn("вже порушено право", zapusk("punkt", "--kartka", "4", "--bez-peredchasnosti")[1])
        self.assertIn("таких вимог: 1) про ", zapusk("punkt", "--kartka", "4,2")[1])

    def test_pomylky(self):
        self.assertEqual(zapusk("punkt", "--kartka", "99")[0], 2)
        self.assertEqual(zapusk("punkt", "--kartka", "4,22")[0], 2)
        self.assertEqual(zapusk("--dani", "nemaie.csv", "perelik")[0], 2)
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            K.main(["punkt", "--kartka", "чотири"])

    def test_mala(self):
        self.assertEqual(K.mala("За яким законом"), "за яким законом")
        self.assertEqual(K.mala("ПФУ отримав"), "ПФУ отримав")


class Docx(unittest.TestCase):
    def setUp(self):
        try:
            import docx  # noqa: F401
        except ImportError:
            self.skipTest("немає python-docx")
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.f = os.path.join(t.name, "a.docx")

    def karta(self, zmina=None):
        """Документ, як його віддає експорт карти: заголовки третього рівня й таблиці."""
        import docx
        d = docx.Document()
        d.add_heading("Картки за типами спорів", 1)
        for n, k in K.kartky().items():
            fakty = [x["tekst"].replace("’", "'") for x in k["обставина"]]
            nazva = k["nazva"]
            if zmina:
                nazva, fakty = zmina(n, nazva, fakty)
            if nazva is None:
                continue
            d.add_heading(f"{n}. {nazva}" + (f" ({k['skelety']})" if k["skelety"] else ""), 3)
            t = d.add_table(rows=1, cols=3)
            t.rows[0].cells[0].text = "Що встановити"
            for x in fakty:
                t.add_row().cells[0].text = x
        d.save(self.f)

    def test_zberezhennia(self):
        import docx
        self.assertEqual(zapusk("punkt", "--kartka", "1", "--docx", self.f)[0], 0)
        d = docx.Document(self.f)
        self.assertEqual(d.core_properties.author, "В'ячеслав Плескач")
        self.assertIn("Витребувати від [відповідач]", "\n".join(p.text for p in d.paragraphs))

    def test_zvirka_zbih(self):
        self.karta()
        kod, o, _ = zapusk("zvirka", "--dokument", self.f)
        self.assertEqual((kod, "РОЗБІЖНІСТЬ" in o), (0, False), o)

    def test_zvirka_rozbizhnist(self):
        self.karta(lambda n, a, f: (None, []) if n == 3 else (a, f[1:] + ["Нова обставина"]) if n == 2 else ("Інша назва", f) if n == 1 else (a, f))
        kod, o, _ = zapusk("zvirka", "--dokument", self.f)
        self.assertEqual(kod, 1)
        self.assertEqual(o.count("РОЗБІЖНІСТЬ"), 4, o)

    def test_zvirka_chuzhyi_fail(self):
        import docx
        docx.Document().save(self.f)
        self.assertEqual(zapusk("zvirka", "--dokument", self.f)[0], 2)
        with open(self.f, "w") as h:
            h.write("не docx")
        self.assertEqual(zapusk("zvirka", "--dokument", self.f)[0], 2)


if __name__ == "__main__":
    unittest.main()
