"""Аудит Judex, раунд 5 (20.12.2026): ua_dysc.py 1.13 — повтори id до згортання, доповнювані рядки, формат погодження.

Автор: В'ячеслав Плескач. Знеособлені синтетичні входи; набори data.gov.ua не потрібні.
"""
import json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ua_dysc as U  # noqa: E402


def riadok(pidpys, **kw):
    r = {"id": "ВРП:1/0/15-18", "o": "ВРП", "d": "", "n": "1/0/15-18", "_full": "Про залишення без змін рішення",
         "rz": [], "kv": [], "tm": [], "hcj": "", "hcjf": "", "s": "", "_dp": "", "_pidpys": pidpys}
    r.update(kw)
    return r


class Pohodzhennia(unittest.TestCase):
    def test_dopustymyi_format(self):
        self.assertTrue(U.pohodzhennia("власник: погоджено 20.12.2026"))
        self.assertTrue(U.pohodzhennia("власник: погоджено 20.12.2026 (0773cf2)"))
        self.assertFalse(U.pohodzhennia(""))
        self.assertFalse(U.pohodzhennia("   "))

    def test_neodnoznachni_zupyniaiut(self):
        for v in ("ні", "так", "+", "1", "true", "погоджено", "власник", "власник: погоджено 31.02.2026",
                  "власник: не погоджено 20.12.2026", "власник: погоджено 20.12.2026 ні"):
            with self.subTest(v=v), self.assertRaises(SystemExit):
                U.pohodzhennia(v)

    def test_reiestr_vypravlen_z_ni(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "v.csv")
            with open(p, "w", encoding="utf-8") as f:
                f.write("id;dia;pole;bulo;znachennia;do_id;pidstava;dzherelo;data;skhvalyv\n"
                        "1дп:1/1дп/15-17;perenapravyty;;;;1дп:2/1дп/15-17;тест;тест;2026-12-20;ні\n")
            with self.assertRaises(SystemExit):
                U.vypravlennia(p)

    def test_reiestr_repozytoriiu_chynnyi(self):
        # чинні ua_vypravlennia.csv і ua_dubli.csv мають читатися без зупинки
        U.vypravlennia(U.VYPR, nepohodzheni=True)
        U.dubli_tablytsia(os.path.join(os.path.dirname(U.VYPR), "ua_dubli.csv"))


class PovtoryDoZgortannia(unittest.TestCase):
    def test_json_povtor_kliucha(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "d.json")
            with open(p, "w", encoding="utf-8") as f:
                f.write('{"A": {"rez": "1"}, "A": {"rez": "2"}}')
            with self.assertRaises(SystemExit):
                U.json_bez_povtoriv(p)
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"A": {"rez": "1"}, "B": {}}, f)
            self.assertEqual(set(U.json_bez_povtoriv(p)), {"A", "B"})

    def test_tablytsia_dubliv_povtor_id(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "d.csv")
            with open(p, "w", encoding="utf-8") as f:
                f.write("id;pidpys;pidstava;dzherelo;data;skhvalyv\nX;a;b;c;;\nX;d;b;c;;\n")
            with self.assertRaises(SystemExit):
                U.dubli_tablytsia(p)


class DopovniuvaniRiadky(unittest.TestCase):
    def test_dopovnennia_bez_vidminnykh_nazv(self):
        rec, dub, ner = U.rozviazaty_dubli({"X": [riadok("a", d="2018-07-26"), riadok("b", rz=["змінено"])]}, {})
        self.assertEqual(ner, [])
        self.assertEqual(rec["X"]["d"], "2018-07-26"); self.assertEqual(rec["X"]["rz"], ["змінено"])
        self.assertEqual(dub[0]["nazvy_rizni"], "")
        self.assertNotIn("назви відмінні", dub[0]["stan"])

    def test_vidminni_nazvy_okremo_ale_ne_pomylka(self):
        rec, dub, ner = U.rozviazaty_dubli({"X": [riadok("a", d="2018-07-26", _full="Про скасування рішення"),
                                                  riadok("b", _full="Скасування рішення 3ДП")]}, {})
        self.assertEqual(ner, [])                  # акт той самий — не зупинка
        self.assertEqual(dub[0]["nazvy_rizni"], 1)
        self.assertIn("назви відмінні — звірити джерела", dub[0]["stan"])
        self.assertIn("назва:", dub[0]["riznytsia"])

    def test_vidminni_zviazky_z_dp_konflikt(self):
        kk = [riadok("a", d="2018-07-26", _dp="1/3дп/15-18"), riadok("b", _dp="2/3дп/15-18")]
        rec, dub, ner = U.rozviazaty_dubli({"X": kk}, {})
        self.assertEqual(ner, ["X"])               # без рішення в таблиці — зупинка
        self.assertNotIn("X", rec)
        self.assertEqual(dub[0]["dp_rizni"], 1)
        self.assertIn("_dp:", dub[0]["riznytsia"])
        rec, dub, ner = U.rozviazaty_dubli({"X": kk}, {}, avtomatychno=True)   # тестовий запуск — детерміновано
        self.assertEqual(rec["X"]["_pidpys"], "a")

    def test_porozhnii_dp_v_odnomu_riadku_dopovniuietsia(self):
        rec, dub, ner = U.rozviazaty_dubli({"X": [riadok("a", d="2018-07-26"), riadok("b", _dp="2/3дп/15-18")]}, {})
        self.assertEqual(ner, [])
        self.assertEqual(rec["X"]["_dp"], "2/3дп/15-18")

    def test_rishennia_tablytsi_lyshe_pohodzhene(self):
        kk = [riadok("a", d="2021-02-06", rz=["скасовано"]), riadok("b", d="2021-02-11", rz=["залишено без змін"])]
        tabl = {"X": {"pidpys": "b", "skhvalyv": "", "pidstava": "p", "kandydaty": "a b"}}
        self.assertEqual(U.rozviazaty_dubli({"X": kk}, tabl)[2], ["X"])
        tabl["X"]["skhvalyv"] = "так"
        rec, dub, ner = U.rozviazaty_dubli({"X": kk}, tabl)
        self.assertEqual((ner, rec["X"]["_pidpys"]), ([], "b"))


class ZviazkyPostanov(unittest.TestCase):
    """§ 3.4 висновку раунду 4: постанови без номера акта ВРП чи з опискою в номері (синтетичні реквізити)."""

    def test_normalizatsiia_nomeriv(self):
        s, n = U.normalizuvaty_nomery("рішення № 4/о/15-20 і № 4113/0/1517, але № 12/3дп/15-18 і 2019/о/15")
        self.assertIn("№ 4/0/15-20", s); self.assertIn("№ 4113/0/15-17", s)
        self.assertIn("12/3дп/15-18", s); self.assertIn("2019/о/15", s)      # інші сегменти й без року — не чіпаються
        self.assertEqual(n, 2)
        self.assertEqual(U.normalizuvaty_nomery("№ 4/0/15-20")[1], 0)

    def rec(self):
        R = {"3дп:1/3дп/15-18": {"id": "3дп:1/3дп/15-18", "o": "3дп", "d": "2018-03-14", "n": "1/3дп/15-18"},
             "3дп:2/3дп/15-18": {"id": "3дп:2/3дп/15-18", "o": "3дп", "d": "2018-03-14", "n": "2/3дп/15-18"},
             "ВРП:10/0/15-18": {"id": "ВРП:10/0/15-18", "o": "ВРП", "d": "2018-06-07", "n": "10/0/15-18", "dp": "3дп:1/3дп/15-18",
                                "s": "Тестоградський районний суд", "_full": ""},
             "ВРП:11/0/15-18": {"id": "ВРП:11/0/15-18", "o": "ВРП", "d": "2018-06-07", "n": "11/0/15-18", "dp": "3дп:2/3дп/15-18",
                                "s": "Іншомістський районний суд", "_full": ""}}
        return R

    H = ("скаргу на рішення Вищої ради правосуддя від 07 червня 2018 року, ухвалене за результатами розгляду скарги на "
         "рішення її Третьої Дисциплінарної палати від 14 березня 2018 року, УСТАНОВИЛА:")

    def test_daty(self):
        self.assertEqual(U.daty_vrp_dp(self.H), ("2018-06-07", "3дп", "2018-03-14"))
        self.assertIsNone(U.daty_vrp_dp("скаргу на рішення Вищої ради правосуддя від 07 червня 2018 року № 10/0/15-18"))

    def test_kandydaty_odyn_i_dva(self):
        R = self.rec()
        self.assertEqual(U.kandydaty_za_datamy(("2018-06-07", "3дп", "2018-03-14"), R), ["ВРП:10/0/15-18", "ВРП:11/0/15-18"])
        # звуження за судом: у тексті — суддя Тестоградського районного суду
        self.assertEqual(U.kandydaty_za_datamy(("2018-06-07", "3дп", "2018-03-14"), R, self.H + " судді Тестоградського районного суду"),
                         ["ВРП:10/0/15-18"])
        del R["ВРП:11/0/15-18"]
        self.assertEqual(U.kandydaty_za_datamy(("2018-06-07", "3дп", "2018-03-14"), R), ["ВРП:10/0/15-18"])
        self.assertEqual(U.kandydaty_za_datamy(("2018-06-07", "2дп", "2018-03-14"), R), [])   # інша палата — не кандидат
        self.assertEqual(U.kandydaty_za_datamy(("2018-06-08", "3дп", "2018-03-14"), R), [])   # лише дата ДП — не досить

    def test_vp_ne_perezapysuietsia(self):
        v = {}
        U.dodaty_vp(v, "ВП ВС:A"); self.assertEqual(v["vp"], "ВП ВС:A")
        U.dodaty_vp(v, "ВП ВС:A"); self.assertEqual(v["vp"], "ВП ВС:A")
        U.dodaty_vp(v, "ВП ВС:B"); self.assertEqual(v["vp"], ["ВП ВС:A", "ВП ВС:B"])
        U.dodaty_vp(v, "ВП ВС:C"); self.assertEqual(v["vp"], ["ВП ВС:A", "ВП ВС:B", "ВП ВС:C"])


if __name__ == "__main__":
    unittest.main()
