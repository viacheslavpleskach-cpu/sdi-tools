"""Тести audyt_matrytsia.py і складу audyt_edrsr_matrytsia.json (без запуску тестів інших репозиторіїв).

Автор: В'ячеслав Плескач. З 20.12.2026. Запуск: python3 -I -m unittest discover -s tests.
Перевіряється: у складі — усі 32 знахідки аудиту з допустимим станом; знахідки «виконано» мають регресійні тести;
посилання на тести sdi-tools вказують на наявні класи; відбір результатів тестів за посиланням; версія скрипта з шапки.
"""
import ast
import json
import os
import sys
import tempfile
import unittest

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import audyt_matrytsia as M  # noqa: E402


class Sklad(unittest.TestCase):
    def setUp(self):
        with open(M.SKLAD, encoding="utf-8") as f:
            self.s = json.load(f)

    def test_32_znakhidky(self):
        self.assertEqual(sorted(self.s["znakhidky"], key=int), [str(i) for i in range(1, 33)])
        for n, z in self.s["znakhidky"].items():
            self.assertIn(z["stan"], ("виконано", "частково", "не виконано"), n)
            if z["stan"] == "виконано":
                self.assertTrue(z["testy"], f"№ {n}: виконано без регресійного тесту")

    def test_testy_sdi_tools_isnuiut(self):
        for z in self.s["znakhidky"].values():
            for t in z["testy"]:
                repo, fail, klas = t.split(":")
                if repo != "sdi-tools":
                    continue
                p = os.path.join(KORIN, fail)
                self.assertTrue(os.path.exists(p), t)
                derevo = ast.parse(open(p, encoding="utf-8").read())
                klasy = {k.name: {f.name for f in k.body if isinstance(f, ast.FunctionDef)}
                         for k in derevo.body if isinstance(k, ast.ClassDef)}
                k, _, test = klas.partition(".")
                self.assertIn(k, klasy, t)
                if test:
                    self.assertIn(test, klasy[k], t)


class Funktsii(unittest.TestCase):
    def test_vidpovidni(self):
        stany = {"test_x.A.test_1": "ok", "test_x.A.test_2": "fail", "test_x.AB.test_3": "ok", "test_y.A.test_1": "ok"}
        self.assertEqual(M.vidpovidni(stany, "tests/test_x.py:A"), {"test_x.A.test_1": "ok", "test_x.A.test_2": "fail"})
        self.assertEqual(M.vidpovidni(stany, "tests/test_x.py:A.test_2"), {"test_x.A.test_2": "fail"})

    def test_versiia(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "a.py")
            with open(p, "w", encoding="utf-8") as f:
                f.write('"""Скрипт.\n\nАвтор: Х. Версія 2.5 (20.12.2026): …"""\n')
            self.assertEqual(M.versiia_skrypta(p), "2.5")
            with open(p, "w", encoding="utf-8") as f:
                f.write("VERSIIA = '1.4.0'\n")
            self.assertEqual(M.versiia_skrypta(p), "1.4.0")


if __name__ == "__main__":
    unittest.main()
