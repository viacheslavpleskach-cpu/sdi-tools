"""Тести mutatsii.py на штучному репозиторії (без мережі).

Автор: В'ячеслав Плескач. З 22.12.2026.
"""
import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import mutatsii as M  # noqa: E402

KOD = '''"""Опис: 5 | 6."""
import re
VYRAZ = re.compile(r"кіт|пес")


def dorosla(vik):
    """Чи 18."""
    if vik >= 18:
        return True
    return False


def tvaryna(t):
    return bool(VYRAZ.search(t))


def bez_testu(x):
    return x and not x[0]


def druk(x):
    print("рядок", x == 1)
'''
TEST = '''import unittest
import sk_zrazok as Z
class T(unittest.TestCase):
    def test_vik(self):
        for v, o in ((17, False), (30, True)):
            with self.subTest(v):
                self.assertEqual(Z.dorosla(v), o)
    def test_tvaryna(self):
        self.assertTrue(Z.tvaryna("кіт"))
'''


class Perelik(unittest.TestCase):
    def test_alternatyvy(self):
        def bez(t):
            return [t[:p] + t[q:] for p, q in M.alternatyvy(t)]
        self.assertEqual(bez("а|б|в"), ["б|в", "а|в", "а|б"])
        self.assertEqual(bez(r"(?:а|б)в"), ["(?:б)в", "(?:а)в"])
        self.assertEqual(bez(r"[а|б]\|в"), [])
        self.assertEqual(sorted(bez("(?:а|(?:б|в))г")), sorted(["(?:а|(?:в))г", "(?:а|(?:б))г", "(?:(?:б|в))г", "(?:а)г"]))
        self.assertEqual(bez("[]|]а|б"), ["б", "[]|]а"])

    def test_vady(self):
        v = [(x[3], x[4], x[5]) for x in M.vady(KOD)]
        for ochik in (("порівняння >= → >", 8, "dorosla"), ("18 → 19", 8, "dorosla"), ("умова = True", 8, "dorosla"), ("True → False", 9, "dorosla"),
                      ("вираз без «кіт|»", 3, "модуль"), ("вираз без «|пес»", 3, "модуль"), ("and → or", 18, "bez_testu"), ("заперечення знято", 18, "bez_testu"),
                      ("return None", 14, "tvaryna")):
            self.assertIn(ochik, v)
        self.assertFalse([x for x in v if x[2] == "druk" or x[1] in (1, 7)])               # друк і описи не змінюються
        self.assertFalse([x for x in M.vady(KOD, {"dorosla"}) if x[5] == "dorosla"])
        for s, e, nove, opys, *_ in M.vady(KOD):
            compile(KOD.encode()[:s] + nove + KOD.encode()[e:], "z", "exec")


@unittest.skipUnless(hasattr(os, "fork"), "потрібен fork")
class Prohin(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = t.name
        os.makedirs(self.t + "/r/tests")
        self.pysaty("sk_zrazok.py", KOD)
        self.pysaty("tests/test_zrazok.py", TEST)

    def pysaty(self, n, x):
        with open(f"{self.t}/r/{n}", "w", encoding="utf-8") as f:
            f.write(x)

    def zapusk(self, out, *argv):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.kod = M.main(["sk_zrazok.py", "--testy", "test_zrazok.py", "--korin", self.t + "/r", "--procesiv", "2", "--out", f"{self.t}/{out}", *argv])
        if self.kod:
            return None
        with open(f"{self.t}/{out}", encoding="utf-8", newline="") as f:
            return {(r["funktsiia"], r["vada"], r["riadok"]): r["stan"] for r in csv.DictReader(f, delimiter="\t")}

    def test_prohin_i_povtor(self):
        r = self.zapusk("a.tsv", "--vykliuchyty", "bez_testu")
        self.assertEqual(r["dorosla", "порівняння >= → >", "8"], "вижила")                 # межу 18 тест не перевіряє
        self.assertEqual(r["dorosla", "умова = False", "8"], "помічено")
        self.assertEqual(r["модуль", "вираз без «кіт|»", "3"], "помічено")
        self.assertEqual(r["модуль", "вираз без «|пес»", "3"], "вижила")
        with open(self.t + "/a.tsv.pidsumok.json", encoding="utf-8") as f:
            p = json.load(f)
        self.assertEqual((p["vad"], p["vyzhylo"]), (len(r), sum(x == "вижила" for x in r.values())))
        with open(self.t + "/r/sk_zrazok.py", encoding="utf-8") as f:
            self.assertEqual(f.read(), KOD)                                                  # репозиторій не змінено
        self.pysaty("tests/test_zrazok.py", TEST.replace("(30, True)", "(18, True)").replace('Z.tvaryna("кіт"))', 'Z.tvaryna("кіт") and Z.tvaryna("пес"))'))
        r2 = self.zapusk("b.tsv", "--vykliuchyty", "bez_testu", "--povtor", self.t + "/a.tsv")
        self.assertEqual(set(r2), {k for k, x in r.items() if x == "вижила"})
        self.assertEqual(r2["dorosla", "порівняння >= → >", "8"], "помічено")
        self.assertEqual(r2["модуль", "вираз без «|пес»", "3"], "помічено")
        self.pysaty("sk_zrazok.py", KOD + "\n")
        with self.assertRaises(SystemExit):
            self.zapusk("c.tsv", "--povtor", self.t + "/a.tsv")

    def test_dochirnii_proces_i_pyc(self):
        """Дочірній «python -I» пише .pyc; вада тієї самої довжини в ту саму секунду не має читатися з кешу попередньої."""
        self.pysaty("sk_zrazok.py", "def f(x):\n    z = 0\n    a = 1\n    y = 0\n    b = 2\n    w = 0\n    c = 3\n    return (a, b, c)\n")
        self.pysaty("tests/test_zrazok.py", "import os, subprocess, sys, unittest\nK = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')\n"
                    "class T(unittest.TestCase):\n    def test_f(self):\n        import sk_zrazok\n        self.assertTrue(sk_zrazok.f(0) or True)\n"
                    "        r = subprocess.run([sys.executable, '-I', '-c', f'import sys; sys.path.insert(0, {K!r}); import sk_zrazok; print(sk_zrazok.f(0))'],\n"
                    "                           capture_output=True, text=True)\n        self.assertEqual(r.stdout.strip(), '(1, 2, 3)')\n")
        r = self.zapusk("a.tsv", "--procesiv", "1")
        self.assertEqual({int(k[2]): v for k, v in r.items() if " → " in k[1]},
                         {2: "вижила", 3: "помічено", 4: "вижила", 5: "помічено", 6: "вижила", 7: "помічено"})

    def test_testy_ne_prokhodiat(self):
        self.pysaty("tests/test_zrazok.py", TEST.replace("(17, False)", "(17, True)"))
        self.assertIsNone(self.zapusk("a.tsv"))
        self.assertEqual(self.kod, 2)
        self.assertFalse(os.path.exists(self.t + "/a.tsv"))


if __name__ == "__main__":
    unittest.main()
