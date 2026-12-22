"""Файл зі справами (--case-file): edrsr.py і protokoly_poshuk.py читають його однаково (реєстр пропозицій № 334).

Автор: В'ячеслав Плескач. 22.12.2026. Розбір — nomery_z_tekstu у kliuch_spravy.py і в edrsr.py (тут — копія edrsr_vybirka.py):
функція мусить бути та сама рядок у рядок. Різниться лише дозволене: таблиця без колонки номера в edrsr.py — перша колонка, якщо
в ній номери, у protokoly_poshuk.py — зупинка. Без мережі.
"""
import inspect
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import edrsr_vybirka as E  # noqa: E402
import kliuch_spravy as K  # noqa: E402
import protokoly_poshuk as P  # noqa: E402

DVA = ["757/1/24-к", "757/2/24"]
OBYDVA = {                                                                 # однаково в обох скриптах
    "по одному в рядку, повтор": ("757/1/24-к\n\n 757/2/24 \n757/1/24-к\n", DVA),
    "через кому": ("757/1/24-к, 757/2/24", DVA),
    "через крапку з комою": ("757/1/24-к;757/2/24\n", DVA),
    "через табуляцію": ("757/1/24-к\t757/2/24\n", DVA),
    "через пробіл": ("757/1/24-к 757/2/24\n", DVA),
    "різна кількість у рядках": ("757/1/24-к\n757/2/24, 757/3/24 757/4/24\n", [*DVA, "757/3/24", "757/4/24"]),
    "лапки": ('"757/1/24-к"\n«757/2/24»\n', DVA),
    "BOM і повні рядки Windows": ("\ufeff757/1/24-к\r\n757/2/24\r\n", DVA),
    "«справа №»": ("справа № 757/1/24-к\n№757/2/24\n", DVA),
    "речення з двома номерами": ("справи № 757/1/24-к та № 757/2/24 (757/3/24)\n", [*DVA, "757/3/24"]),
    "пробіл усередині номера": ("757/1/24 -к\n", ["757/1/24 -к"]),
    "номери без року": ("2-98-09\n10/б-711\n", ["2-98-09", "10/б-711"]),
    "TSV case_number": ("case_number\tx\n757/1/24-к\t5/5/25\n\t1\n757/2/24\t2\n", DVA),
    "TSV, два номери в клітинці": ("case_number\tx\n757/1/24-к, 757/2/24\t1\n", DVA),
    "CSV, колонка не перша": ("x,cause_num\n5/5/25,757/1/24-к\n1,757/2/24\n", DVA),
    "CSV Excel": ('"№";"Номер справи"\n"1";"757/1/24-к"\n"2";"757/2/24"\n', DVA),
    "заголовок зі скісною рискою": ("№ з/п,Номер справи\n1,757/1/24-к\n2,757/2/24\n", DVA),
    "регістр заголовка": ("CASE_NUMBER\tx\n757/1/24-к\t1\n757/2/24\t1\n", DVA),
    "одна колонка case": ('case\n757/1/24-к\n"757/2/24"\n', DVA),
    "розрив рядка в полі": ('sprava\tuch\n757/1/24-к\t"Іванов\nПетро 5/5"\n757/2/24\tА\n', DVA),
    "рядок без колонки номера": ("x,cause_num\n1,757/1/24-к\nпримітка\n2,757/2/24\n", DVA),
    "непарна лапка": ('cause_num\tuch\n757/1/24-к\t"Альфа\n757/2/24\tА\n', DVA),
}
BEZ_KOLONKY = {                                                            # (вміст, що бере edrsr.py; None — зупинка)
    "заголовок без номера справи": ("а,б\n757/1/24-к,2\n757/2/24,3\n", DVA),
    "без заголовка": ("757/1/24-к\tІванов\n757/2/24\tПетренко\n", DVA),
    "номерів немає": ("№;суд\n1;Печерський\n", None),
}


class FailSprav(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.f = os.path.join(t.name, "s.txt")

    def chytaty(self, funktsiia, vmist):
        with open(self.f, "w", encoding="utf-8", newline="") as h:
            h.write(vmist)
        return funktsiia(self.f)

    def test_ta_sama_funktsiia(self):
        self.assertEqual(inspect.getsource(E.nomery_z_tekstu), inspect.getsource(K.nomery_z_tekstu))
        self.assertEqual(E.KOLONKY_SPRAVY, K.KOLONKY_SPRAVY)

    def test_odnakovo(self):
        for nazva, (vmist, ochik) in OBYDVA.items():
            with self.subTest(nazva):
                self.assertEqual(self.chytaty(E.spravy_z_failu, vmist), ochik, "edrsr.py")
                self.assertEqual(self.chytaty(P.spravy_z_faila, vmist), ochik, "protokoly_poshuk.py")

    def test_porozhnii_fail_i_nazvy_kolonok(self):
        for vmist in ("", "\n \n", "case_number\tx\n"):
            self.assertEqual(self.chytaty(E.spravy_z_failu, vmist), [])             # cmd_meta: «У файлі … немає номерів справ»
            with self.assertRaisesRegex(SystemExit, "номерів справ не знайдено"):
                self.chytaty(P.spravy_z_faila, vmist)
        for f in (E.spravy_z_failu, P.spravy_z_faila):
            with self.assertRaisesRegex(SystemExit, "колонки: №, суд$"):
                self.chytaty(f, "№;суд\n1;Печерський\n")

    def test_tablytsia_bez_kolonky(self):
        for nazva, (vmist, ochik) in BEZ_KOLONKY.items():
            with self.subTest(nazva):
                with self.assertRaisesRegex(SystemExit, "немає колонки"):
                    self.chytaty(P.spravy_z_faila, vmist)
                if ochik:
                    self.assertEqual(self.chytaty(E.spravy_z_failu, vmist), ochik)
                else:
                    with self.assertRaisesRegex(SystemExit, "немає колонки"):
                        self.chytaty(E.spravy_z_failu, vmist)


if __name__ == "__main__":
    unittest.main()
