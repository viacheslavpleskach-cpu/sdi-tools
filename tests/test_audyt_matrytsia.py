"""Тести audyt_matrytsia.py і складу audyt_edrsr_matrytsia.json (без запуску тестів інших репозиторіїв).

Автор: В'ячеслав Плескач. З 20.12.2026. Запуск: python3 -I -m unittest discover -s tests.
Перевіряється: у складі — усі 32 знахідки аудиту з допустимим станом; знахідки «виконано» мають регресійні тести;
посилання на тести sdi-tools вказують на наявні класи; відбір результатів тестів за посиланням; версія скрипта з шапки;
1.1.0 (запис 221): onovyty — запис без зміни формату інших, перевірка стану, тестів і скриптів, прибирання поля.
1.3.0 (рецензія раунду 3 аудиту ЄДРСР, черга Г): склад № 1–49; нові знахідки («novyi»), база «до» за раундом («baza»),
тести-скрипти («…:skrypt»), модуль, що на базовому коміті не імпортується, — помилка кожного тесту.
"""
import ast
import json
import os
import subprocess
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

    def test_32_znakhidky(self):          # з 21.12.2026 — № 1–66, з 22.12.2026 — № 1–84
        self.assertEqual(sorted(self.s["znakhidky"], key=int), [str(i) for i in range(1, 85)])
        self.assertEqual(self.s["znakhidky"]["60"]["baza"], "r4integrated")
        self.assertEqual(self.s["znakhidky"]["61"]["baza"], "r4kontrol")
        for n in range(62, 65):
            self.assertEqual(self.s["znakhidky"][str(n)]["baza"], "r4rules")
        for n in (65, 66):
            self.assertEqual(self.s["znakhidky"][str(n)]["baza"], "r4coverage")
        for n in range(67, 70):
            self.assertEqual(self.s["znakhidky"][str(n)]["baza"], "r4vydy")
        for n in range(70, 74):
            self.assertEqual(self.s["znakhidky"][str(n)]["baza"], "r4predmet")
        for n in range(33, 50):
            self.assertEqual(self.s["znakhidky"][str(n)].get("baza"), "r3", n)
        for n in range(50, 60):
            self.assertEqual(self.s["znakhidky"][str(n)].get("baza"), "r4", n)
        for r in ("r3", "r4"):
            self.assertEqual(set(self.s["bazy_raundiv"][r]), {"edrsr-tool", "sdi-tools", "edrsr-indeks"})
        for n, z in self.s["znakhidky"].items():
            self.assertIn(z["stan"], ("виконано", "частково", "не виконано"), n)
            if z["stan"] == "виконано":
                self.assertTrue(z["testy"], f"№ {n}: виконано без регресійного тесту")

    def test_testy_sdi_tools_isnuiut(self):
        for z in self.s["znakhidky"].values():
            for t in z["testy"]:
                repo, fail, klas = t.split(":")
                if repo != "sdi-tools" or klas == "skrypt":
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


class Onovyty(unittest.TestCase):
    """onovyty (1.1.0, запис 221): на копії складу."""

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.p = os.path.join(self.t.name, "s.json")
        with open(M.SKLAD, encoding="utf-8") as f:
            self.vykhid = f.read()
        with open(self.p, "w", encoding="utf-8") as f:
            f.write(self.vykhid)
        self.repos = {"edrsr-tool": None, "sdi-tools": KORIN}

    def tearDown(self):
        self.t.cleanup()

    def tekst(self):
        with open(self.p, encoding="utf-8") as f:
            return f.read()

    def test_inshi_zapysy_bez_zmin(self):
        stari = json.loads(self.vykhid)["znakhidky"]
        z, _ = M.onovyty(self.p, "32", {"prymitka": "перевірка", "cherga": "п'ята"}, self.repos)
        novi = json.loads(self.tekst())["znakhidky"]
        self.assertEqual(novi["32"]["prymitka"], "перевірка")
        self.assertEqual({k: v for k, v in novi.items() if k != "32"}, {k: v for k, v in stari.items() if k != "32"})
        # рядки інших записів — дослівно ті самі
        pochatok = self.vykhid.index('  "32": {')
        self.assertEqual(self.tekst()[:pochatok], self.vykhid[:pochatok])
        M.onovyty(self.p, "32", {"prymitka": stari["32"].get("prymitka", ""), "cherga": stari["32"]["cherga"]}, self.repos)
        self.assertEqual(json.loads(self.tekst()), json.loads(self.vykhid))

    def test_vykonano_bez_testu_i_khybnyi_test(self):
        # з 20.12.2026 (шоста черга) записів без тестів у складі немає — «виконано» з порожнім списком тестів
        nevykonana = next(iter(json.loads(self.vykhid)["znakhidky"]))
        with self.assertRaises(ValueError):
            M.onovyty(self.p, nevykonana, {"stan": "виконано", "testy": []}, self.repos)
        with self.assertRaises(ValueError):
            M.onovyty(self.p, nevykonana, {"testy": ["sdi-tools:tests/test_audyt_matrytsia.py:NemaieTakoho"]}, self.repos)
        with self.assertRaises(ValueError):
            M.onovyty(self.p, nevykonana, {"skrypty": ["sdi-tools:nemaie_takoho.py"]}, self.repos)
        self.assertEqual(self.tekst(), self.vykhid)            # за помилки файл не змінюється

    def test_dodaty_test_i_poperedzhennia(self):
        z, poper = M.onovyty(self.p, "4", {"+testy": ["sdi-tools:tests/test_audyt_matrytsia.py:Onovyty"]}, self.repos)
        self.assertIn("sdi-tools:tests/test_audyt_matrytsia.py:Onovyty", z["testy"])
        self.assertTrue(any("edrsr-tool" in p for p in poper))   # тести edrsr-tool без клону — попередження


class OnovytyBahato(Onovyty):
    """onovyty --z-failu (1.2.0): кілька знахідок за один виклик, усе або нічого."""

    def test_inshi_zapysy_bez_zmin(self):            # успадкований тест не повторювати
        pass

    def test_dvi_znakhidky_odnym_vyklykom(self):
        stari = json.loads(self.vykhid)["znakhidky"]
        rez = M.onovyty_bahato(self.p, {"31": {"prymitka": "перевірка 31"}, "32": {"cherga": "шоста", "prymitka": ""}},
                               self.repos)
        self.assertEqual([n for n, _, _ in rez], ["31", "32"])
        novi = json.loads(self.tekst())["znakhidky"]
        self.assertEqual(novi["31"]["prymitka"], "перевірка 31")
        self.assertEqual(novi["32"]["cherga"], "шоста")
        self.assertNotIn("prymitka", novi["32"])
        self.assertEqual({k: v for k, v in novi.items() if k not in ("31", "32")},
                         {k: v for k, v in stari.items() if k not in ("31", "32")})

    def test_use_abo_nichoho(self):
        with self.assertRaises(ValueError) as e:
            M.onovyty_bahato(self.p, {"31": {"prymitka": "добре"}, "32": {"stan": "готово"}, "99": {"prymitka": "x"},
                                      "30": {"nevidome": 1}}, self.repos)
        self.assertIn("склад не змінено", str(e.exception))
        self.assertEqual(self.tekst(), self.vykhid)                    # жодної зміни, і 31 теж
        self.assertFalse([f for f in os.listdir(self.t.name) if f.endswith(".tmp")])


class Raund4Matrytsia(Onovyty):
    """1.3.0: нові знахідки, база за раундом, тести-скрипти, неімпортований модуль на базовому коміті."""

    def test_inshi_zapysy_bez_zmin(self):
        pass

    def test_nova_znakhidka(self):
        stari = json.loads(self.vykhid)
        n = str(max(map(int, stari["znakhidky"])) + 1)
        z, _ = M.onovyty(self.p, n, {"novyi": True, "seriozn": "незначна", "sut": "перевірка", "stan": "частково",
                                     "cherga": "тест", "baza": "r3"}, self.repos)
        novi = json.loads(self.tekst())
        self.assertEqual(novi["znakhidky"][n]["baza"], "r3")
        self.assertEqual({k: v for k, v in novi["znakhidky"].items() if k != n}, stari["znakhidky"])
        self.assertEqual(self.tekst()[:self.vykhid.rindex("}\n }")], self.vykhid[:self.vykhid.rindex("}\n }")])

    def test_nova_znakhidka_pomylky(self):
        with self.assertRaises(ValueError):          # без "novyi"
            M.onovyty(self.p, "999", {"seriozn": "x", "sut": "x", "stan": "частково", "cherga": "x"}, self.repos)
        with self.assertRaises(ValueError):          # номер не більший за наявні
            M.onovyty(self.p, "3", {"novyi": True, "seriozn": "x", "sut": "x", "stan": "частково", "cherga": "x"}, self.repos)
        with self.assertRaises(ValueError):          # бракує полів
            M.onovyty(self.p, "999", {"novyi": True, "sut": "x", "stan": "частково"}, self.repos)
        with self.assertRaises(ValueError):          # невідома база
            M.onovyty(self.p, "4", {"baza": "r9"}, self.repos)
        self.assertEqual(self.tekst(), self.vykhid)

    def test_skrypt_posylannia(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, ".github"))
            for imia, kod in (("dobre.py", 0), ("pohane.py", 1)):
                with open(os.path.join(d, ".github", imia), "w", encoding="utf-8") as f:
                    f.write(f"import sys\nsys.exit({kod})\n")
            st, _ = M.zapustyty_skrypt(d, ".github/dobre.py")
            self.assertEqual(M.vidpovidni(st, ".github/dobre.py:skrypt"), {"dobre.skrypt": "ok"})
            st, _ = M.zapustyty_skrypt(d, ".github/pohane.py")
            self.assertEqual(st, {"pohane.skrypt": "fail"})
            pomylky, _ = M.perevir_posylannia({"stan": "виконано", "testy": ["edrsr-indeks:.github/dobre.py:skrypt"]},
                                              {"edrsr-indeks": d})
            self.assertEqual(pomylky, [])

    def test_neimportovanyi_modul_do(self):
        pislia = {"test_x.A.test_1": "ok", "test_x.A.test_2": "ok"}
        do = {"unittest.loader._FailedTest.test_x": "error", "test_y.B.test_1": "ok"}
        self.assertEqual(M.vidpovidni_do(do, "tests/test_x.py:A", pislia),
                         {"test_x.A.test_1": "error", "test_x.A.test_2": "error"})
        self.assertEqual(M.vidpovidni_do(do, "tests/test_y.py:B", {"test_y.B.test_1": "ok"}), {"test_y.B.test_1": "ok"})

    def test_83_subtest_i_setup(self):
        """Невдача в subTest — невдача тесту; помилка setUpClass — помилка всіх тестів класу."""
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "tests"))
            with open(os.path.join(d, "tests", "test_z.py"), "w", encoding="utf-8") as f:
                f.write("import unittest\nclass A(unittest.TestCase):\n"
                        "    def test_1(self):\n        for i in (1, 2):\n            with self.subTest(i):\n                self.assertEqual(i, 1)\n"
                        "    def test_2(self):\n        with self.subTest('x'):\n            raise KeyError\n    def test_3(self):\n        pass\n"
                        "    def test_4(self):\n        self.skipTest('ні')\n"
                        "class B(unittest.TestCase):\n    @classmethod\n    def setUpClass(cls):\n        raise KeyError\n    def test_1(self):\n        pass\n")
            subprocess.run([sys.executable, "-c", M.RUNNER, "test_z.py", os.path.join(d, "r.json")], cwd=d, check=True)
            with open(os.path.join(d, "r.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"test_z.A.test_1": "fail", "test_z.A.test_2": "error", "test_z.A.test_3": "ok", "test_z.A.test_4": "skip",
                                                "test_z.B.test_1": "error"})


if __name__ == "__main__":
    unittest.main()
