"""Офлайн-тести ua_sait.py: перевірка резюме (в2) перед записом у ua/dodatky.json.

Автор: В'ячеслав Плескач. З 17.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ua_sait  # noqa: E402

OSNOVA = ("Суддя Шевченківського районного суду міста Києва Г. О.В. понад рік не призначала справу до розгляду. "
          "Палата визнала проступок за п. 2 ч. 1 ст. 106 Закону і застосувала попередження.")


class TestPerevirkaRez(unittest.TestCase):
    def test_znesobleno(self):
        self.assertEqual(ua_sait.perevirka_rez(OSNOVA), [])

    def test_misto_pered_suddeiu(self):
        self.assertEqual(ua_sait.perevirka_rez(OSNOVA + " Суддю районного суду міста Харкова Х. А.М. не притягнуто."), [])

    def test_vo(self):
        self.assertEqual(ua_sait.perevirka_rez(OSNOVA + " Скаргу підписав голова в. о."), [])

    def test_prizvyshche_inicialy(self):
        self.assertTrue(ua_sait.perevirka_rez(OSNOVA + " Скаржник Іваненко П.С. просив звільнити."))

    def test_mali_litery(self):
        self.assertTrue(ua_sait.perevirka_rez(OSNOVA + " щодо судді радченка в. є."))

    def test_pib(self):
        self.assertTrue(ua_sait.perevirka_rez(OSNOVA + " Скаржник Петренко Олег Миколайович."))

    def test_osoba(self):
        self.assertTrue(ua_sait.perevirka_rez(OSNOVA + " Позивач ОСОБА_1 звернувся."))

    def test_kontakty(self):
        self.assertTrue(ua_sait.perevirka_rez(OSNOVA + " Пошта: a.b@example.com."))
        self.assertTrue(ua_sait.perevirka_rez(OSNOVA + " Телефон +380501234567."))
        self.assertTrue(ua_sait.perevirka_rez(OSNOVA + " РНОКПП 1234567890."))

    def test_dvi_duzhky(self):
        self.assertTrue(ua_sait.perevirka_rez("Проступок за п. 1 ч. 1 ст. 106 Закону (затягування) (порушення строків) визнано. "
                                              + OSNOVA))

    def test_porozhnie(self):
        self.assertTrue(ua_sait.perevirka_rez(""))
        self.assertTrue(ua_sait.perevirka_rez(None))


if __name__ == "__main__":
    unittest.main()
