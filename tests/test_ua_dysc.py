"""Офлайн-тести ua_dysc.py 1.10: вид змішаних рішень ДП, реєстр виправлень ua_vypravlennia.csv, звірка записів
з відкритими даними ВРП (карантин), відповідність видів стягнень набору 305877d5 словнику вкладки.
Приклади — з відповіді на зовнішній аудит Judex 20.12.2026 (знахідки 1–4, 6, 8, 11; нова знахідка Д1).

Автор: В'ячеслав Плескач. З 20.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import os
import sys
import tempfile
import unittest

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import ua_dysc as U  # noqa: E402
import ua_dodatky as UD  # noqa: E402

ZMISHANI = [  # назви з вкладки (знеособлені): набір 305877d5 фіксує стягнення, до 1.10 вид був «відмова у притягненні»
    "Про притягнення судді Печерського районного суду міста Києва П. В.В. до дисциплінарної відповідальності, про відмову"
    " у притягненні суддів Апеляційної палати Вищого антикорупційного суду Б. С.Б., П. І.В., П. В.І. до дисциплінарної"
    " відповідальності та стосовно цих суддів припинення дисциплінарного провадження",
    "Про відмову в притягненні до дисциплінарної відповідальності та припинення дисциплінарного провадження стосовно"
    " судді Орджонікідзевського районного суду міста Харкова С. О.А., про притягнення до дисциплінарної відповідальності"
    " суддів Харківського апеляційного суду Б. В.М., Ч. Я.В., К. О.М.",
    "Про притягнення до дисциплінарної відповідальності судді Львівського апеляційного суду Г. І.П. та відмову у"
    " притягненні суддів апеляційного суду Львівської області М. О.В., Г. С.С.",
    "Про притягнення до дисциплінарної відповідальності судді господарського суду міста Києва Г. Л.Д., відмову у"
    " притягненні до дисциплінарної відповідальності судді І. І.А. та припинення дисциплінарного провадження",
]


class TestVyd(unittest.TestCase):
    def test_zmishani(self):
        for t in ZMISHANI:
            self.assertEqual(U.vyd("3дп", t), "притягнення", t[:60])
            self.assertTrue(U.zmishane("3дп", t))

    def test_vidmova(self):
        t = "Про відмову у притягненні судді Ірпінського міського суду К. Н.Ф. до дисциплінарної відповідальності"
        self.assertEqual(U.vyd("2дп", t), "відмова у притягненні")
        self.assertFalse(U.zmishane("2дп", t))
        t2 = ("Про відмову у притягненні судді В. Н.О. до дисциплінарної відповідальності і припинення дисциплінарного"
              " провадження")
        self.assertEqual(U.vyd("1дп", t2), "відмова у притягненні")

    def test_prytiahnennia(self):
        t = "Про притягнення судді С. М.Ф. до дисциплінарної відповідальності"
        self.assertEqual(U.vyd("1дп", t), "притягнення")
        self.assertFalse(U.zmishane("1дп", t))

    def test_inshe(self):
        self.assertEqual(U.vyd("1дп", "Про внесення подання про звільнення судді К. В.П."), "інше")

    def test_vrp_skasuvannia(self):
        # ВРП:2494/0/15-24 — назва з тексту рішення; до 1.10 вид лишався «інше» з назви реєстру
        t = ("Про скасування рішення Другої Дисциплінарної палати Вищої ради правосуддя від 24 січня 2024 року"
             " № 202/2дп/15-24 «Про відмову у притягненні судді К. Т.В.» та ухвалення нового рішення про притягнення")
        self.assertEqual(U.vyd("ВРП", t), "скасовано")
        self.assertFalse(U.zmishane("ВРП", t))


def csv_tmp(riadky):
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8-sig")
    f.write("id;dia;pole;znachennia;pidstava;dzherelo;data\n" + "\n".join(riadky) + "\n")
    f.close()
    return f.name


class TestVypravlennia(unittest.TestCase):
    def test_reiestr_repozytoriiu(self):
        vyl, zm = U.vypravlennia()
        for i in ("3дп:2426/3дп/15-18", "1дп:344/1дп/15-17", "2дп:488/2дп/15-26", "3дп:299/3дп/15-21",
                  "ВП ВС:11-201сап23:2024-07-04", "ВП ВС:11-71сап24:2024-06-13"):
            self.assertIn(i, vyl)
        self.assertIn(("ВП ВС:9901/251/19:2020-07-08", "dv", "скасовано"), zm)

    def test_spysok(self):
        p = csv_tmp(["x;zminyty;stj;догана | попередження;підстава;джерело;2026-12-20"])
        try:
            self.assertEqual(U.vypravlennia(p)[1], [("x", "stj", ["догана", "попередження"])])
        finally:
            os.unlink(p)

    def test_bez_pidstavy(self):
        p = csv_tmp(["x;vyluchyty;;;;джерело;2026-12-20"])
        try:
            with self.assertRaises(SystemExit):
                U.vypravlennia(p)
        finally:
            os.unlink(p)

    def test_nevidoma_diia_i_zaboronene_pole(self):
        for r in ("x;vydalyty;;;підстава;джерело;2026-12-20", "x;zminyty;id;y;підстава;джерело;2026-12-20"):
            p = csv_tmp([r])
            try:
                with self.assertRaises(SystemExit):
                    U.vypravlennia(p)
            finally:
                os.unlink(p)

    def test_nemaie_faila(self):
        self.assertEqual(U.vypravlennia("/nemaie/takoho.csv"), ({}, []))


class TestZvirka(unittest.TestCase):
    MEZHI = [("2017-01-01", "2024-11-27"), ("2023-11-23", "2026-11-19")]
    OFITS = {"2426/0/15-18": {"2018-07-26"}, "344/1дп/15-17": {"2017-02-24"}, "1896-1/1дп/15-17": {"2017-06-29"}}

    def r(self, i, d, **k):
        o, n = i.split(":", 1)
        return dict(id=i, o=o, n=n, d=d, **k)

    def test_fantomy(self):
        rec = {x["id"]: x for x in [
            self.r("3дп:2426/3дп/15-18", "2018-07-26"),                       # номера немає
            self.r("1дп:344/1дп/15-17", ""),                                  # номер є, дата інша
            self.r("1дп:1896-1/1дп/15-17", "2017-06-29"),                      # підтверджено
            self.r("ВРП:2494/0/15-24", "2024-08-15", hcj="https://hcj.gov.ua/doc/doc/47249"),   # прогалина набору, є hcj
            self.r("3дп:9999/3дп/15-26", "2026-12-09"),                       # після межі набору — не перевіряється
            self.r("ВП ВС:990SCGC/3/23:2024-07-04", "2024-07-04"),
        ]}
        k = U.zvirka_z_naboramy(rec, self.OFITS, self.MEZHI)
        self.assertEqual(sorted(k), ["1дп:344/1дп/15-17", "3дп:2426/3дп/15-18"])
        self.assertIn("2017-02-24", k["1дп:344/1дп/15-17"])

    def test_reiestr_maie_velyki_litery(self):
        # в офіційних переліках трапляється «1ДП» — номер порівнюється без урахування регістру
        rec = {"1дп:1470/1дп/15-20": self.r("1дп:1470/1дп/15-20", "2020-05-22")}
        self.assertEqual(U.zvirka_z_naboramy(rec, {U.nnum("1470/1ДП/15-20"): {"2020-05-22"}}, self.MEZHI), {})


class TestVydyStiahnen(unittest.TestCase):
    def test_slovnyk_vkladky(self):
        for vyd, ochik in [
            ("попередження", "попередження"),
            ("догана з позбавленням права на отримання доплат до посадового окладу судді протягом одного місяця", "догана"),
            ("сувора догана з позбавленням права на отримання доплат до посадового окладу судді протягом трьох місяців",
             "сувора догана"),
            ("подання про звільнення судді з посади", "подання про звільнення"),
            ("подання про тимчасове, строком на шість місяців, відсторонення від здійснення правосуддя з позбавленням права"
             " на отримання доплат", "тимчасове відсторонення (6 міс.)"),
        ]:
            self.assertEqual(UD.klas(vyd), ochik)


if __name__ == "__main__":
    unittest.main()
