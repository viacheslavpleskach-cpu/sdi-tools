"""Офлайн-тести stroky_porivniannia.py (розбір текстів; без мережі й без pandas).

Автор: В'ячеслав Плескач. З 18.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
Перевіряється: дати словами й цифрами, ухвала про відкриття (і не відкриття), дата відкриття з тексту рішення,
дата надходження, ознака ст. 286 КАС, підсумкові ухвали, ключ справи й зміна прізвища судді.
"""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import stroky_porivniannia as sp  # noqa: E402


class TestDaty(unittest.TestCase):
    def test_slovamy_i_tsyframy(self):
        self.assertEqual(sp.pdate("10 лютого 2021"), dt.date(2021, 2, 10))
        self.assertEqual(sp.pdate("06.08.2025"), dt.date(2025, 8, 6))
        self.assertEqual(sp.pdate("06.08.25"), dt.date(2025, 8, 6))
        self.assertIsNone(sp.pdate("31.02.2025"))


class TestVidkryttia(unittest.TestCase):
    def test_ukhvala_pro_vidkryttia(self):
        t = ("Справа №760/99999/21 У Х В А Л А про прийняття до розгляду та відкриття провадження у справі 10 лютого 2021 року "
             "Суддя … В С Т А Н О В И В: … позов про скасування постанови … " * 3 +
             "У Х В А Л И В: Прийняти позовну заяву до розгляду та відкрити провадження у справі.")
        self.assertTrue(sp.is_open(sp.norm(t)))

    def test_vidmova_i_bez_rukhu(self):
        self.assertFalse(sp.is_open("У Х В А Л А " + "текст " * 50 + "У Х В А Л И В: Відмовити у відкритті провадження."))
        self.assertFalse(sp.is_open("У Х В А Л А " + "текст " * 50 + "У Х В А Л И В: Позовну заяву залишити без руху."))

    def test_data_z_rishennia(self):
        t = "Ухвалою Солом'янського районного суду міста Києва від 10.02.2021 відкрито спрощене позовне провадження у справі."
        self.assertEqual(sp.opening_from_text(t), dt.date(2021, 2, 10))
        self.assertIsNone(sp.opening_from_text("Ухвалою від 10.02.2021 відмовлено у відкритті провадження."))

    def test_nadkhodzhennia(self):
        self.assertEqual(sp.receipt_from_text("11 січня 2021 року до суду надійшла позовна заява ОСОБА_1"), dt.date(2021, 1, 11))
        self.assertEqual(sp.receipt_from_text("Позовна заява надійшла до суду 15.01.2024 і передана судді"), dt.date(2024, 1, 15))


class TestKategoriiaIPidsumok(unittest.TestCase):
    def test_286(self):
        self.assertTrue(sp.A286.search("відповідно до ст. 286 КАС України"))
        self.assertTrue(sp.A286.search("керуючись статтями 2, 72-77, 243-246, 286 КАС"))
        self.assertTrue(sp.SUBJ286.search("про скасування постанови про накладення адміністративного стягнення"))
        self.assertTrue(sp.SUBJ286.search("скасування постанови серії ЕАС № 1 у справі про адміністративне правопорушення"))
        self.assertFalse(sp.SUBJ286.search("про визнання протиправною бездіяльності щодо перерахунку пенсії"))

    def test_pidsumkovi_ukhvaly(self):
        for x in ["Провадження у справі закрити провадження", "позовну заяву залишити позовну заяву без розгляду",
                  "Повернути позивачу позовну заяву", "Передати адміністративну справу за підсудністю до Київського окружного",
                  "Відмовити у відкритті провадження"]:
            self.assertTrue(sp.FINRE.search(x), x)
        self.assertFalse(sp.FINRE.search("Передати справу для повторного автоматизованого розподілу між суддями"))
        self.assertFalse(sp.FINRE.search("Призначити справу до розгляду в порядку спрощеного провадження"))


class TestKliuch(unittest.TestCase):
    def test_kliuch_i_prizvyshche(self):
        self.assertEqual(sp.kluch("760/99999/21 "), "760/99999/21")
        self.assertEqual(sp.kluch("757/99999/24-к"), "757/99999/24")
        self.assertEqual(sp.prizv("Жовноватюк В. С.", {"Жовноватюк": "Кицюк"}), "Кицюк")
        self.assertEqual(sp.prizv("Гречана Н. М.", {}), "Гречана")


if __name__ == "__main__":
    unittest.main()
