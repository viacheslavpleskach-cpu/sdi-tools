"""Офлайн-тести suddi_poshuk.py 1.8 (реєстр пропозицій СДІ, № 352): суддя, записаний у ЄДРСР без по батькові.

Автор: В'ячеслав Плескач. Особи й суди вигадані; мережі немає — річний набір ЄДРСР підставлено.
Запуск: python3 -I -m unittest discover -s tests
"""
import contextlib
import datetime as dt
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import edrsr_vybirka as ev  # noqa: E402
import suddi_poshuk as sp  # noqa: E402

try:
    import duckdb
except ImportError:
    duckdb = None

SUD, INSHYI = "Зразковий окружний адміністративний суд", "Прикладовий районний суд м. Взірцева"
VCHORA = (dt.date.today() - dt.timedelta(1)).isoformat()


def osoba(pib, sud=SUD):
    return {"pib": pib, "sud": sud, "stat": "жінка", "dosie": "1"}


class TestZapys(unittest.TestCase):
    def test_bez_batkovi(self):
        for z in ("Лариса ЗРАЗКОВА", "Зразкова Лариса"):
            self.assertTrue(sp.bez_batkovi("Зразкова Лариса Іванівна", z, ev), z)
        for z in ("Зразкова Л.", "Зразкова Л.І.", "Зразкова", "Зразкова Лариса Іванівна", "Олена ЗРАЗКОВА", "Лариса ПРИКЛАДОВА"):
            self.assertFalse(sp.bez_batkovi("Зразкова Лариса Іванівна", z, ev), z)
        self.assertFalse(sp.bez_batkovi("Зразкова Л.І.", "Лариса ЗРАЗКОВА", ev))     # ініціали імені не підтверджують

    def test_tezky(self):
        my, tezka = osoba("Зразкова Лариса Іванівна"), osoba("Зразкова Лариса Петрівна")
        rows = [my, tezka, osoba("Зразкова Лариса Олегівна", INSHYI), osoba("Зразкова Олена Іванівна")]
        self.assertEqual(sp.tezky(rows, my, [SUD]), [tezka])


@unittest.skipUnless(duckdb, "немає duckdb")
class TestEdrsr(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = t.name

    def nabir(self, zapysy):
        """Річний набір: documents.parquet + courts.csv; zapysy — [(суддя, код суду, дата)]."""
        with open(os.path.join(self.t, "courts.csv"), "w", encoding="utf-8") as f:
            f.write(f'court_code\tname\n1\t"{SUD}"\n2\t"{INSHYI}"\n')
        con = duckdb.connect()
        con.execute("CREATE TABLE d(judge VARCHAR, court_code VARCHAR, adjudication_date VARCHAR)")
        con.executemany("INSERT INTO d VALUES (?, ?, ?)", zapysy)
        con.execute(f"COPY d TO '{self.t}/documents.parquet' (FORMAT parquet)")
        return mock.patch.object(ev, "year_dir", lambda *a, **k: (self.t, "підставний набір"))

    def test_edrsr_last(self):
        with self.nabir([("Лариса ЗРАЗКОВА", "1", VCHORA), ("Лариса ЗРАЗКОВА", "2", VCHORA), ("Зразкова Олена Іванівна", "1", VCHORA)]):
            out, bez, _ = sp.edrsr_last("Зразкова Лариса Іванівна", [SUD])
        self.assertEqual(out, [])
        self.assertEqual([(r[0], r[1]) for r in bez], [("Лариса ЗРАЗКОВА", SUD)])       # лише в суді судді

    def test_zvychaini_zapysy(self):
        zap = [("Зразкова Лариса Іванівна", "1", VCHORA), ("Зразкова Л.І.", "2", VCHORA), ("Приклад Різван Ахмед огли", "1", VCHORA)]
        with self.nabir(zap):
            self.assertEqual(len(sp.edrsr_last("Зразкова Лариса Іванівна", [SUD])[0]), 2)
            self.assertEqual(len(sp.edrsr_last("Приклад Різван Ахмед огли", [SUD])[0]), 1)

    def zapusk(self, rows, zapysy):
        with self.nabir(zapysy), mock.patch.object(sp, "load", lambda *a, **k: (rows, "підставний список")), \
                mock.patch.object(sp, "available", lambda *a, **k: ([(f"{dt.date.today():%d.%m.%Y}", "u", "xlsx")], [])), \
                mock.patch.object(sys, "argv", ["suddi_poshuk.py", "Зразкова Лариса Іванівна", SUD]), \
                contextlib.redirect_stdout(io.StringIO()) as v:
            sp.main()
        return v.getvalue()

    def test_status(self):
        v = self.zapusk([osoba("Зразкова Лариса Іванівна")], [("Лариса ЗРАЗКОВА", "1", VCHORA)])
        self.assertIn("✓ СТАТУС", v)
        self.assertIn("без по батькові", v)
        self.assertNotIn("не знайдено", v.split("ЄДРСР")[1])

    def test_status_tezka(self):
        v = self.zapusk([osoba("Зразкова Лариса Іванівна"), osoba("Зразкова Лариса Петрівна")], [("Лариса ЗРАЗКОВА", "1", VCHORA)])
        self.assertIn("⚠ СТАТУС", v)
        self.assertIn("Зразкова Лариса Петрівна", v.split("⚠ СТАТУС")[1])


if __name__ == "__main__":
    unittest.main()
