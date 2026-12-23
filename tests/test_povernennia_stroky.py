"""Офлайн-тести povernennia_stroky.py (реєстр пропозицій СДІ, № 354): чи не повернуто позов до закінчення строку на усунення недоліків.

Автор: В'ячеслав Плескач. Тексти складено за зразком ухвал різних судів; номери, імена й обставини вигадані.
"""
import contextlib
import csv
import datetime as dt
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import povernennia_stroky as ps  # noqa: E402

try:
    import openpyxl
except ImportError:
    openpyxl = None

REZ = " Керуючись ст. 169 КАС України, суд УХВАЛИВ: Позовну заяву ОСОБА_1 до Установи про визнання дій протиправними повернути позивачеві."
D = dt.date


def ukhvala(otrymav="09.12.2025", strok="п`ять днів", dali="", rez=REZ):
    return (f"Ухвалою від 08.12.2025 позовну заяву залишено без руху та надано позивачеві {strok} з дати отримання копії ухвали для усунення "
            f"недоліків позовної заяви. Відповідно до довідки про доставку копію ухвали позивач отримав {otrymav}, проте станом на "
            f"день постановлення ухвали позивачем недоліки, що зазначені в ухвалі суду від 08.12.2025, не усунуто. {dali}" + rez)


class TestRozbir(unittest.TestCase):
    def stan(self, tekst, d, stan, ostannii=None):
        r = ps.rozbir(tekst, d)
        self.assertEqual(r["stan"], stan, r)
        if ostannii:
            self.assertEqual(r["ostannii"], ostannii, r)
        return r

    def test_try_stany(self):
        # отримано у вівторок 09.12, п'ять днів — неділя 14.12, тож останній день — понеділок 15.12
        self.stan(ukhvala(), D(2025, 12, 12), "до закінчення строку", D(2025, 12, 15))
        self.stan(ukhvala(), D(2025, 12, 15), "в останній день строку", D(2025, 12, 15))
        self.stan(ukhvala(), D(2025, 12, 16), "після строку", D(2025, 12, 15))

    def test_zapysy_stroku_i_daty(self):
        for strok in ("10 днів", "десять днів", "10 (десять) днів", "10-денний строк", "десятиденний строк"):
            self.stan(ukhvala("9 грудня 2025 року", strok), D(2025, 12, 19), "в останній день строку", D(2025, 12, 19))
        r = self.stan(ukhvala("08.12.2025", "3 робочих дні"), D(2025, 12, 12), "після строку", D(2025, 12, 11))
        self.assertIn("робочих", r["prymitka"])

    def test_prodovzhenyi_strok(self):
        """Після продовження діє новий строк і дата отримання нової ухвали."""
        t = ("Ухвалою від 05.12.2025 позовну заяву залишено без руху та надано десять днів для усунення недоліків. Копію ухвали позивач отримав "
             "08.12.2025. 06.01.2026 продовжений строк для усунення недоліків та надано позивачеві п`ять днів з дати отримання копії ухвали. "
             "Представник позивача копію ухвали від 06.01.2026 отримав 07.01.2026, проте недоліки не усунуто." + REZ)
        self.stan(t, D(2026, 1, 12), "в останній день строку", D(2026, 1, 12))

    def test_data_samoi_ukhvaly(self):
        """Дата ухвали про недоліки — не дата отримання, навіть якщо стоїть поруч зі словом «отримано»."""
        t = ("Надано позивачам десятиденний строк для усунення недоліків з дня вручення ухвали. Копію ухвали суду від 07 вересня 2026 року отримано "
             "позивачем 21.09.2026, однак недоліки позовної заяви не усунуто." + REZ)
        self.assertEqual(self.stan(t, D(2026, 10, 1), "в останній день строку")["otrymano"], D(2026, 9, 21))
        t = ukhvala("09.12.2025").replace("суду від 08.12.2025,", "суду від 08.12.2025, 11.12.2025,")
        self.assertEqual(ps.rozbir(t, D(2025, 12, 20))["otrymano"], D(2025, 12, 9))

    def test_daleko_vid_vysnovku(self):
        """Між переказом фактів і висновком — довга практика з іншими датами."""
        prakt = "Верховний Суд у постанові від 12.01.2023 у справі № 000/1/21 зазначав, що учасник має діяти добросовісно. " * 90
        t = ukhvala().replace("недоліки, що зазначені в ухвалі суду від 08.12.2025, не усунуто.", "заяви не подано. " + prakt + "Вимоги ухвали не виконано.")
        self.stan(t, D(2025, 12, 15), "в останній день строку", D(2025, 12, 15))

    def test_nazvano_sudom(self):
        t = ("Позовну заяву залишено без руху. Ухвалу доставлено позивачу того ж дня о 19:31. Тож позивач мав усунути недоліки позовної заяви у строк "
             "до 16.09.2026 включно. Позивач вимоги ухвали не виконав." + REZ)
        r = self.stan(t, D(2026, 9, 16), "в останній день строку", D(2026, 9, 16))
        self.assertIn("названо в ухвалі", r["prymitka"])
        self.assertIn("17:00", r["prymitka"])
        r = ps.rozbir(ukhvala(dali="").replace("проте", "тобто строк на усунення недоліків сплив, адже тривав до 17.12.2025, проте"), D(2025, 12, 17))
        self.assertEqual((r["stan"], r["ostannii"]), ("в останній день строку", D(2025, 12, 17)))   # пізніша з двох дат
        self.assertIn("15.12.2025", r["prymitka"])

    def test_bez_rozrakhunku(self):
        t = ukhvala().replace("отримав 09.12.2025", "не отримав, конверт повернувся за закінченням терміну зберігання")
        self.stan(t, D(2025, 12, 15), "не отримано")
        t = ukhvala().replace("копію ухвали позивач отримав 09.12.2025", "ухвалу надіслано")
        self.assertEqual(self.stan(t, D(2025, 12, 15), "не розпізнано")["prychyna"], "немає дати отримання")
        self.assertIn("пізніша", self.stan(ukhvala("20.12.2025"), D(2025, 12, 15), "не розпізнано")["prychyna"])

    def test_inshi_pidstavy(self):
        norma = "Відповідно до п. 1 ч. 4 ст. 169 КАС України позовна заява повертається, якщо позивач не усунув недоліки позовної заяви. "
        self.stan(norma + "Представник позивача подав заяву про повернення позовної заяви." + REZ, D(2025, 12, 15), "за заявою позивача")
        self.stan(norma + "Позов підписано особою, яка не має права його підписувати." + REZ, D(2025, 12, 15), "інша підстава")
        for rez in (" УХВАЛИВ: Відкрити провадження у справі.",
                    " УХВАЛИВ: Позовну заяву залишити без руху. Роз'яснити, що інакше позовну заяву буде повернути позивачеві.",
                    " УХВАЛИВ: Відмовити у задоволенні заяви про повернення судового збору та позов повернути до канцелярії."):
            self.assertIsNone(ps.rozbir(ukhvala(rez=rez), D(2025, 12, 15)), rez)

    def test_zvernennia_pozyvacha(self):
        r = ps.rozbir(ukhvala(dali="").replace("проте", "представник подав заяву про усунення недоліків, проте"), D(2025, 12, 15))
        self.assertIn("перевірити, коли його подано", r["prymitka"])


class TestZapusk(unittest.TestCase):
    @unittest.skipUnless(openpyxl, "немає openpyxl")
    def test_tsilyi(self):
        with tempfile.TemporaryDirectory() as t:
            r = [("1", "2025-12-15"), ("2", "2025-12-16"), ("3", "2025-12-15"), ("../4", "2025-12-15"), ("1", "2025-12-15")]
            with open(t + "/v.tsv", "w", encoding="utf-8") as f:
                f.write("doc_id\tcause_num\tadjudication_date\tjudge\n" + "".join(f"{i}\t=000/{i}/25\t{d}\tПриклад П.П.\n" for i, d in r))
            os.mkdir(t + "/tx")
            for i in "12":
                with open(f"{t}/tx/{i}.txt", "w", encoding="utf-8") as f:
                    f.write(ukhvala())
            with contextlib.redirect_stdout(io.StringIO()) as v:
                ps.main(["--in", t + "/v.tsv", "--dir", t + "/tx", "--out", t + "/r"])
            v = v.getvalue()
            self.assertIn("в останній день — 1, після строку — 1", v)
            self.assertIn("без тексту: 1", v)
            self.assertIn("результат неповний", v)
            wb = openpyxl.load_workbook(t + "/r.xlsx")
            self.assertEqual(wb.properties.creator, "В'ячеслав Плескач")
            self.assertEqual([wb["Перевірити"].max_row, wb["Усі повернення"].max_row], [2, 3])
            self.assertTrue(wb["Перевірити"]["A2"].value.startswith("'="))              # формула з даних — текст
            self.assertFalse(wb["Перевірити"]["I2"].value)                                # порожня примітка лишається порожньою
            with open(t + "/r.tsv", encoding="utf-8", newline="") as f:
                self.assertEqual([x["Стан"] for x in csv.DictReader(f, delimiter="\t")], ["в останній день строку", "після строку"])


if __name__ == "__main__":
    unittest.main()
