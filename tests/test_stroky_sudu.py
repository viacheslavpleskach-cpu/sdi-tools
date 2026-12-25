"""stroky_sudu.py: строки розгляду й залишок старих справ суду загалом — на вигаданих даних, без мережі.

Автор: В'ячеслав Плескач. 25.12.2026 (реєстр пропозицій, № 414). Номери справ, doc_id і ПІБ вигадані.
"""
import contextlib
import datetime as dt
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

TUT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TUT))
import stroky_sudu as S  # noqa: E402

D = dt.date
VIDKR = "УХВАЛА про відкриття провадження в адміністративній справі. УХВАЛИВ: Відкрити провадження в адміністративній справі."
ZAKR = "УХВАЛА. УХВАЛИВ: Провадження в адміністративній справі закрити."
KOL = "doc_id\tcause_num\tadjudication_date\tjudgment_code\tcategory_code\tstatus\tdoc_url\tjudge\n"


def dok(i, n, d, forma="3", kat="1", status="1"):
    return {"doc_id": str(i), "cause_num": n, "adjudication_date": d, "judgment_code": forma, "category_code": kat, "status": status,
            "k": S.sp.kluch(n), "adj": S.data(d)}


class Funktsii(unittest.TestCase):
    def test_rik_i_nalezhnist_spravy(self):
        self.assertEqual(S.rik_spravy("320/99999/24"), 2024)
        self.assertIsNone(S.rik_spravy("320/99999"))
        self.assertTrue(S.nasha("320/99999/24", "320", 2023))
        self.assertFalse(S.nasha("3200/99999/24", "320", 2023))     # інший префікс, а не початок того самого
        self.assertFalse(S.nasha("320/99999/22", "320", 2023))
        self.assertFalse(S.nasha("640/99999/24", "320", 2023))      # передана з іншого суду

    def test_rishennia_pershe_po_suti(self):
        exc = next(iter(S.sp.EXC_CAT))
        docs = [dok(5, "320/99991/24", "2025-05-01"), dok(4, "320/99991/24", "2025-03-01"), dok(3, "320/99991/24", "2025-01-01", kat=exc),
                dok(2, "320/99991/24", "2024-12-01", forma="5"), dok(1, "320/99992/24", "2025-02-01", status="0")]
        r = S.rishennia(docs, {"3"})
        self.assertEqual(r["320/99991/24"]["doc_id"], "4")
        self.assertIn("320/99992/24", r)                            # рішення без загального доступу теж завершує справу

    def test_pivrichchia_i_vidlik_vid_nadkhodzhennia(self):
        rish = S.rishennia([dok(1, "320/99991/24", "2025-06-30"), dok(2, "320/99992/24", "2025-07-01"), dok(3, "320/99993/24", "2025-07-02"),
                            dok(4, "320/99994/24", "2025-07-03"), dok(5, "320/99995/24", "2026-01-01")], {"3"})
        nad = {"320/99991/24": D(2025, 6, 20), "320/99992/24": D(2024, 6, 1), "320/99994/24": D(2025, 8, 1)}
        r = {x["pivrichchia"]: x for x in S.vid_nadkhodzhennia(rish, nad, D(2025, 1, 1), D(2025, 12, 31))}
        self.assertEqual(list(r), ["2025 I", "2025 II"])
        self.assertEqual((r["2025 I"]["sprav"], r["2025 I"]["mediana"]), (1, 10))
        self.assertEqual((r["2025 II"]["sprav"], r["2025 II"]["mediana"], r["2025 II"]["ponad_365"]), (1, 395, 100.0))
        self.assertEqual((r["2025 II"]["bez_daty_nadkhodzhennia"], r["2025 II"]["nadkhodzhennia_pislia_rishennia"]), (1, 1))

    def test_pokaznyky(self):
        self.assertEqual(S.pokaznyky([]), {"sprav": 0})
        x = S.pokaznyky([60, 61, 365, 366])
        self.assertEqual((x["mediana"], x["ponad_60"], x["ponad_365"]), (213, 75.0, 25.0))      # «понад» — строго більше
        self.assertEqual(S.pokaznyky(list(range(11)))["p90"], 9)

    def test_stari_ne_rakhuiut_rishennia_i_novi(self):
        nad = {"320/99991/23": D(2024, 1, 1), "320/99992/23": D(2024, 1, 1), "320/99993/24": D(2024, 12, 31), "320/99994/23": D(2024, 1, 2)}
        rish = S.rishennia([dok(1, "320/99992/23", "2025-01-01"), dok(2, "320/99994/23", "2026-02-01")], {"3"})
        r = S.stari(rish, nad, D(2025, 12, 31), 365)
        # рішення після --do ще не було на цю дату; рівно 365 днів — не «понад»
        self.assertEqual([k for k, _ in r], ["320/99991/23", "320/99994/23"])

    def test_chastka_z_mezhamy(self):
        x = S.chastka(50, 100, 1000)
        self.assertEqual((x["chastka"], x["sprav"]), (50.0, 500))
        self.assertAlmostEqual(x["vid"], 40.4, places=1)
        self.assertAlmostEqual(x["do"], 59.6, places=1)
        self.assertEqual(S.chastka(0, 20, 100)["vid"], 0.0)
        self.assertIsNone(S.chastka(0, 0, 10))

    def test_stany_vybirky(self):
        t = {"1": VIDKR, "2": VIDKR, "3": ZAKR, "4": "УХВАЛА. УХВАЛИВ: Продовжити строк."}
        po = {"a": [dok(1, "320/1/23", "2024-01-01", "5")], "b": [dok(2, "320/2/23", "2024-01-01", "5"), dok(3, "320/2/23", "2024-05-01", "5")],
              "c": [dok(4, "320/3/23", "2024-01-01", "5")]}
        s = {k: st for k, st, _ in S.stan_vybirky(["a", "b", "c", "d"], po, lambda i: t.get(str(i), ""), D(2025, 12, 31))}
        self.assertEqual(s, {"a": "незавершена", "b": "є підсумкова ухвала", "c": "відкриття не знайдено", "d": "немає документів у ЄДРСР"})

    def test_vidkryttia_z_ukhvaly_abo_nevstanovleno(self):
        docs = [dok(1, "320/99991/24", "2024-02-10", "5"), dok(2, "320/99991/24", "2024-06-01"), dok(3, "320/99992/24", "2024-06-01")]
        rish, po = S.rishennia(docs, {"3"}), {}
        for d in docs:
            po.setdefault(d["k"], []).append(d)
        v, r, nema, z = S.vidkryttia(sorted(rish), rish, {"320/99991/24": D(2024, 2, 1)}, po, lambda i: VIDKR if str(i) == "1" else "")
        self.assertEqual((v, r, nema, z), ([9], [(D(2024, 6, 1) - D(2024, 2, 10)).days], 1, 0))

    def test_parametry(self):
        baza = ["--prefiks", "320", "--do", "2026-12-24", "--vykhid", "t"]
        for argv in (["analiz", *baza, "--vid", "2027-01-01"], ["analiz", *baza, "--vid", "2024-01-01", "--rik-sprav", "2020"], ["dani", *baza]):
            with self.subTest(argv), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                S.argumenty(argv)


class Naskriz(unittest.TestCase):
    """dani замінено готовими файлами; vybirka --bez-tekstiv і analiz — справжні."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)
        docs = KOL + "".join(f"{i}\t{n}\t{d}\t{f}\t1\t{st}\t\tВигадько Сергій Володимирович\n" for i, n, d, f, st in (
            (1, "320/99991/23", "2023-02-01", "5", 1), (2, "320/99991/23", "2025-08-01", "3", 1), (3, "320/99992/23", "2023-03-01", "5", 1),
            (4, "320/99993/25", "2025-09-01", "3", 0), (5, "640/99994/23", "2025-09-01", "3", 1)))
        (self.t / "docs.tsv").write_text(docs, encoding="utf-8")
        # дату внесення протоколу (date_any) за надходження не брати; у 99995 її немає взагалі
        (self.t / "prot.tsv").write_text("case_number\tdistribution_start\tdate_any\n320/99991/23\t2023-01-20\t2023-01-20\n320/99991/23\t2023-01-15\t2023-01-15\n"
                                         "320/99992/23\t2023-02-20\t2023-02-20\n320/99993/25\t2025-08-01\t2025-08-01\n320/99995/23\t\t2023-01-01\n", encoding="utf-8")

    def zapusk(self, *argv):
        a = S.argumenty([*argv, "--prefiks", "320", "--do", "2025-12-31", "--vid", "2025-07-01", "--vykhid", str(self.t)])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            a.f(a)
        return out.getvalue()

    def test_analiz_i_vidsutnist_pib(self):
        self.zapusk("vybirka", "--bez-tekstiv")
        o = self.zapusk("analiz")
        r = json.loads((self.t / "stroky_sudu.json").read_text(encoding="utf-8"))
        self.assertEqual(r["vid_nadkhodzhennia"][0]["sprav"], 2)
        self.assertEqual(r["vid_nadkhodzhennia"][0]["mediana"], ((D(2025, 8, 1) - D(2023, 1, 15)).days + 31) / 2)
        self.assertEqual(r["bez_rishennia"], {"usoho": 1, "za_rokom": {"2023": 1}})
        self.assertEqual(r["sprav_bez_daty_rozpodilu"], 1)
        self.assertEqual(r["vik"], [{"rik": 2025, "rishen": 1, "chastka": 50.0}, {"rik": 2023, "rishen": 1, "chastka": 50.0}])
        self.assertIn("немає тексту", o)
        import openpyxl
        wb = openpyxl.load_workbook(self.t / "stroky_sudu.xlsx")
        self.assertEqual(wb.properties.creator, "В'ячеслав Плескач")
        use = o + json.dumps(r, ensure_ascii=False) + " ".join(str(c.value) for w in wb for row in w for c in row)
        self.assertNotIn("Вигадько", use)

    def test_insha_vibirka_ne_zmishuietsia(self):
        self.zapusk("vybirka", "--bez-tekstiv")
        self.assertIn("вибірку зроблено з іншими параметрами (--starshi)", self.zapusk("analiz", "--starshi", "200"))
        r = json.loads((self.t / "stroky_sudu.json").read_text(encoding="utf-8"))
        self.assertNotIn("vybirka_zalyshok", r)

    def test_bez_danykh(self):
        os.remove(self.t / "prot.tsv")
        with self.assertRaises(SystemExit) as e:
            self.zapusk("analiz")
        self.assertIn("спершу команда dani", str(e.exception))


if __name__ == "__main__":
    unittest.main()
