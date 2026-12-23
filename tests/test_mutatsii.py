"""Тести mutatsii.py на штучному репозиторії (без мережі).

Автор: В'ячеслав Плескач. З 22.12.2026.
"""
import argparse
import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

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
        self.assertEqual({k for k, x in r2.items() if x != "помічено раніше"}, {k for k, x in r.items() if x == "вижила"})
        self.assertEqual(set(r2), set(r))                                                    # перелік вад — повний
        with open(self.t + "/b.tsv.pidsumok.json", encoding="utf-8") as f:
            p = json.load(f)
        self.assertEqual((p["vad"], p["pomicheno_ranishe"], p["pomicheno"] + p["vyzhylo"]), (len(r), sum(x == "помічено" for x in r.values()), len(r)))
        self.assertEqual(r2["dorosla", "порівняння >= → >", "8"], "помічено")
        self.assertEqual(r2["модуль", "вираз без «|пес»", "3"], "помічено")
        self.pysaty("sk_zrazok.py", KOD + "\n")
        with self.assertRaises(SystemExit):
            self.zapusk("c.tsv", "--povtor", self.t + "/a.tsv")

    def test_zmineno(self):
        """Скрипт змінено: перевіряються вади, що вижили, і вади в нових рядках; зсув рядків і однакові рядки ключа не плутають."""
        dva = "\n\ndef dva(x):\n    if x == 1:\n        return 5\n    if x == 2:\n        return 5\n    return 7\n"
        self.pysaty("sk_zrazok.py", KOD + dva)
        self.pysaty("tests/test_zrazok.py", TEST + "    def test_dva(self):\n        self.assertEqual(Z.dva(2), 5)\n")
        r = self.zapusk("a.tsv")
        r5 = {k[2]: x for k, x in r.items() if k[0] == "dva" and k[1] == "5 → 6"}
        self.assertEqual(r5, {"27": "вижила", "29": "помічено"})
        self.pysaty("sk_zrazok.py", "# новий рядок\n" + KOD.replace("vik >= 18", "vik >= 21") + dva)
        r2 = self.zapusk("b.tsv", "--povtor", self.t + "/a.tsv", "--zmineno")
        self.assertEqual({k[2]: x for k, x in r2.items() if k[0] == "dva" and k[1] == "5 → 6"}, {"28": "вижила", "30": "помічено раніше"})
        self.assertEqual(r2["dorosla", "21 → 22", "9"], "вижила")
        self.assertEqual(r2["dorosla", "умова = False", "9"], "помічено")                    # рядок змінено — перевірено знову
        self.assertEqual(r2["dorosla", "True → False", "10"], "помічено раніше")
        r3 = self.zapusk("c.tsv", "--povtor", self.t + "/b.tsv")                              # повтор від повтору: стани не губляться
        self.assertEqual({k for k, x in r3.items() if x == "вижила"}, {k for k, x in r2.items() if x == "вижила"})
        self.assertEqual(set(r3.values()), {"вижила", "помічено раніше"})

    def test_bez_riadkiv(self):
        r = self.zapusk("a.tsv", "--bez-riadkiv", "8-10, 18", "--import", "json")
        self.assertEqual({k[2] for k in r}, {"3", "14"})
        with self.assertRaises(SystemExit):
            self.zapusk("a.tsv", "--bez-riadkiv", "8-")

    def baza(self, kod, test, **k):
        self.pysaty("sk_zrazok.py", kod)
        self.pysaty("tests/test_zrazok.py", test)
        b = M.pokryttia_testiv(self.t + "/r", "sk_zrazok.py", ["test_zrazok"], "tests", **k)
        with open(self.t + "/r/sk_zrazok.py", encoding="utf-8") as f:
            self.assertEqual(f.read(), kod)                                                  # доданий рядок прибрано
        return b

    def test_pokryttia_ditei(self):
        """№ 332: функція, яку виконує лише дочірній процес (зокрема потік і вихід через sys.exit), має свої тести."""
        kod = ('#!/usr/bin/env python3\n"""Опис."""\nfrom __future__ import annotations\nimport sys, threading\n\n\ndef f(x):\n    return x + 1\n\n\ndef g():\n    print(f(1))\n    sys.exit(3)\n\n\n'
               'def u_pototsi():\n    pass\n\n\ndef nichyia():\n    return 5\n\n\ndef na_importi():\n    return 4\n\n\nclass K:\n    a = 1\n\n    def m(self):\n        return self.a\n\n\nSTALA = na_importi()\n'
               'if __name__ == "__main__":\n    p = threading.Thread(target=u_pototsi)\n    p.start()\n    p.join()\n    g()\n')
        test = ("import os, subprocess, sys, unittest\nS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sk_zrazok.py')\n"
                "class A(unittest.TestCase):\n    def test_ditia(self):\n        r = subprocess.run([sys.executable, '-I', S], capture_output=True, text=True)\n        self.assertEqual((r.returncode, r.stdout), (3, '2\\n'))\n"
                "    def test_importu(self):\n        import sk_zrazok\n        self.assertEqual(sk_zrazok.K().m(), 1)\n")
        b = self.baza(kod, test)
        self.assertEqual((b["nevdachi"], b["testiv"], b.get("bez_ditei")), ([], 2, None))
        d, i = "test_zrazok.A.test_ditia", "test_zrazok.A.test_importu"
        p = b["pokryttia"]
        self.assertEqual({k: p.get(k) for k in ("f", "g", "u_pototsi", "K", "nichyia")}, dict(f=[d], g=[d], u_pototsi=[d], K=[i], nichyia=None))
        self.assertLessEqual({d, i}, set(p["na_importi"]))
        self.assertEqual(set(b["tryvalist"]), {d, i})
        self.assertNotIn("f", self.baza(kod, test, dity=False)["pokryttia"])
        r = self.zapusk("a.tsv")
        self.assertEqual({k[0]: x for k, x in r.items() if k[1] in ("1 → 2", "3 → 4", "5 → 6", "4 → 5")}, {"f": "помічено", "K": "помічено", "nichyia": "вижила", "na_importi": "вижила"})

    def test_testy_bachat_dodanyi_riadok(self):
        """Тест звіряє байти скрипта: прогін без доданого рядка, а ваду, що вижила, перевіряють усі тести."""
        import hashlib
        test = ("import hashlib, os, unittest\nimport sk_zrazok as Z\nclass T(unittest.TestCase):\n    def test_sha(self):\n        with open(Z.__file__, 'rb') as f:\n"
                f"            self.assertEqual(hashlib.sha256(f.read()).hexdigest(), '{hashlib.sha256(KOD.encode()).hexdigest()}')\n")
        b = self.baza(KOD, test)
        self.assertEqual((b["nevdachi"], b.get("bez_ditei")), ([], True))
        self.assertEqual(set(self.zapusk("a.tsv").values()), {"помічено"})

    def test_stala_napriamu(self):
        """Тест звертається до сталої, а не до функції, яка нею користується: вада сталої має бути помічена (і через похідну сталу)."""
        self.pysaty("sk_zrazok.py", KOD + "MEZHA = 40\nPODVIINA = MEZHA * 1\n\n\ndef mezha(x):\n    return x > PODVIINA\n")
        self.pysaty("tests/test_zrazok.py", TEST + "        self.assertTrue(Z.mezha(99))\n    def test_stala(self):\n        self.assertTrue(Z.VYRAZ.search('пес'))\n        self.assertEqual(getattr(Z, 'PODVIINA'), 40)\n")
        r = self.zapusk("a.tsv")
        self.assertEqual({r["модуль", "вираз без «|пес»", "3"], r["модуль", "40 → 41", "23"], r["модуль", "1 → 2", "24"]}, {"помічено"})
        self.assertEqual(M.zghadky_stalykh(self.t + "/r", "tests", ["test_zrazok.T.test_stala", "test_zrazok.T.test_vik"])["VYRAZ"], ["test_zrazok.T.test_stala"])

    def test_poriadok(self):
        ch = {"m.A.x": 3, "m.A.y": 1, "m.B.x": 0.5, "m.B.y": 0.1}
        self.assertEqual(M.vporiadkuvaty(set(ch), ch), ["m.B.y", "m.B.x", "m.A.y", "m.A.x"])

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

    def ryadky(self, out):
        with open(f"{self.t}/{out}", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f, delimiter="\t"))

    def test_chas_12(self):
        """1.2: зациклений код — окремий стан, а не «помічено»; повтор перевіряє такі вади знову; дочірній процес теж зупинено."""
        self.pysaty("sk_zrazok.py", "def f(n):\n    if n > 5:\n        while True:\n            pass\n    return n\n")
        self.pysaty("tests/test_zrazok.py", f"import subprocess, unittest\nimport sk_zrazok as Z\nclass T(unittest.TestCase):\n    def test_f(self):\n        p = subprocess.Popen(['sleep', '60'])\n"
                    f"        with open({self.t + '/pid'!r}, 'a') as f:\n            f.write(f'{{p.pid}}\\n')\n        self.assertEqual(Z.f(3), 3)\n        p.kill()\n        p.wait()\n")
        r = self.zapusk("a.tsv", "--mezha", "1.5")
        self.assertEqual(r["f", "умова = True", "2"], "час")
        self.assertEqual((r["f", "умова = False", "2"], r["f", "return None", "5"]), ("вижила", "помічено"))
        with open(self.t + "/a.tsv.pidsumok.json", encoding="utf-8") as f:
            p = json.load(f)
        self.assertEqual((p["chas_vycherpano"], p["vad"]), (sum(x == "час" for x in r.values()), p["pomicheno"] + p["vyzhylo"] + p["chas_vycherpano"]))
        with open(self.t + "/pid", encoding="utf-8") as f:
            for x in f.read().split():
                with contextlib.suppress(FileNotFoundError), open(f"/proc/{x}/stat", encoding="utf-8") as g:
                    self.assertEqual(g.read().rsplit(")", 1)[1].split()[0], "Z", x)                 # щонайбільше — уже зупинений
        self.assertEqual(self.zapusk("b.tsv", "--mezha", "1.5", "--povtor", self.t + "/a.tsv")["f", "умова = True", "2"], "час")
        self.assertEqual(M.mezha_chasu(argparse.Namespace(mezha=None), ["a", "b"], {"a": 30, "b": 10, "c": 99}), 200)
        self.assertEqual((M.mezha_chasu(argparse.Namespace(mezha=None), ["a"], {"a": 1}), M.mezha_chasu(argparse.Namespace(mezha=7), ["a"], {"a": 30})), (40, 7))

    def test_merezha_i_teka_12(self):
        """1.2: вихід назовні закрито (і після прогону змінні — як були), тимчасова тека — своя й прибирається; --z-merezheiu лишає проксі."""
        self.pysaty("tests/test_zrazok.py", TEST + f"    def test_seredovyshche(self):\n        import os, tempfile\n        t = tempfile.mkdtemp()\n        with open({self.t + '/s'!r}, 'a') as f:\n"
                    "            f.write(os.environ.get('HTTPS_PROXY', '-') + ' ' + os.environ.get('NO_PROXY', '-') + ' ' + t + '\\n')\n        Z.dorosla(1)\n")
        buly = dict(os.environ)
        self.zapusk("a.tsv")
        self.assertEqual(dict(os.environ), buly)
        with open(self.t + "/s", encoding="utf-8") as f:
            r = [x.split(" ") for x in f.read().splitlines()]
        self.assertEqual({x[0] for x in r}, {"http://127.0.0.1:9"})
        self.assertIn("localhost", r[0][1])
        svoi = [x[2] for x in r if "mutvada_" in x[2]]
        self.assertGreater(len(svoi), 1)
        self.assertEqual((len({os.path.dirname(x) for x in svoi}), [x for x in svoi if os.path.exists(x)]), (len(svoi), []))
        os.remove(self.t + "/s")
        self.zapusk("b.tsv", "--z-merezheiu")
        with open(self.t + "/s", encoding="utf-8") as f:
            self.assertEqual({x.split(" ")[0] for x in f}, {buly.get("HTTPS_PROXY", "-")})

    def test_obryv_12(self):
        """1.2: після обриву та сама команда перевіряє лише решту; зміна тестів чи параметрів починає спочатку; журнал після успіху прибрано."""
        povnyi, zh = self.zapusk("a.tsv"), self.t + "/b.tsv.zhurnal.jsonl"
        vad = len(self.ryadky("a.tsv"))
        self.assertFalse(os.path.exists(self.t + "/a.tsv.zhurnal.jsonl"))
        spravzhnia = M.os.remove
        with mock.patch.object(M.os, "remove", lambda x: None if x == zh else spravzhnia(x)):
            self.zapusk("b.tsv")
        with open(zh, encoding="utf-8") as f:
            riadky = f.read().split("\n")
        self.assertEqual(len(riadky), vad + 3)                                                 # ключ, вади, розрив перед підсумком і порожній після останнього
        with open(zh, "w", encoding="utf-8") as f:
            f.write("\n".join(riadky[:6]) + "\n" + riadky[6][:9])                              # п'ять вад і обірваний рядок
        robota = M.robota
        with mock.patch.object(M, "robota", lambda a, n, t, s, nn, *x: (self.zapysaty(len(nn)), robota(a, n, t, s, nn, *x))):
            self.assertEqual(self.zapusk("b.tsv"), povnyi)
        with open(self.t + "/n", encoding="utf-8") as f:
            self.assertEqual(set(f.read().split()), {str(vad - 5)})
        self.assertFalse(os.path.exists(zh))
        a = argparse.Namespace(korin=self.t + "/r", skrypt="sk_zrazok.py", testy=["test_zrazok"], testy_teka="tests", vykliuchyty="", bez_riadkiv="", usi_testy=False, mezha=None, z_merezheiu=False,
                               zmineno=False, povtor=None)
        k = M.kliuch_prohonu(a, KOD)
        self.assertNotEqual(k, M.kliuch_prohonu(argparse.Namespace(**{**vars(a), "vykliuchyty": "druk"}), KOD))
        self.assertNotEqual(k, M.kliuch_prohonu(a, KOD + "\n"))
        self.pysaty("tests/test_zrazok.py", TEST + "\n")
        self.assertNotEqual(k, M.kliuch_prohonu(a, KOD))
        self.assertEqual(M.pochaty_zhurnal(zh, "k1"), {})
        with open(zh, "a", encoding="utf-8") as f:
            f.write('[3, "вижила", ""]\n')
        self.assertEqual((M.pochaty_zhurnal(zh, "k1"), M.pochaty_zhurnal(zh, "k2"), M.pochaty_zhurnal(zh, "k1")), ({3: ("вижила", "")}, {}, {}))

    def zapysaty(self, n):
        with open(self.t + "/n", "a", encoding="utf-8") as f:
            f.write(f"{n}\n")

    def test_test_i_dubli_12(self):
        """1.2: названо тест, що помітив ваду (і з subTest); дві вади з однаковим місцем та описом у повторі не зливаються."""
        self.zapusk("a.tsv")
        t = {(x["funktsiia"], x["vada"]): x["test"] for x in self.ryadky("a.tsv")}
        self.assertEqual((t["dorosla", "умова = False"], t["модуль", "вираз без «кіт|»"], t["dorosla", "порівняння >= → >"]), ("test_zrazok.T.test_vik", "test_zrazok.T.test_tvaryna", ""))
        a = argparse.Namespace(povtor=self.t + "/d.tsv", zmineno=False)
        with open(a.povtor, "w", encoding="utf-8") as f:
            f.write("riadok\tfunktsiia\tvada\tstan\tmisce\ttekst\n1\tf\tв\tвижила\t5:6\tx\n1\tf\tв\tпомічено\t5:6\tx\n")
        with open(a.povtor + ".pidsumok.json", "w", encoding="utf-8") as f:
            json.dump({"sha256": "s"}, f)
        self.assertEqual(M.stany_poperedni(a, "s", [(5, 6, b"a", "в", 1, "f"), (5, 6, b"b", "в", 1, "f")], ["x"]), {0: "вижила", 1: "помічено"})

    def test_testy_ne_prokhodiat(self):
        self.pysaty("tests/test_zrazok.py", TEST.replace("(17, False)", "(17, True)"))
        self.assertIsNone(self.zapusk("a.tsv"))
        self.assertEqual(self.kod, 2)
        self.assertFalse(os.path.exists(self.t + "/a.tsv"))


if __name__ == "__main__":
    unittest.main()
