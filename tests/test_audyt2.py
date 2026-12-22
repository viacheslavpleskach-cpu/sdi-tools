"""Офлайн-тести гілки audyt-2-p1 (аудит Judex, другий раунд, критерії приймання П1): заперечення в кваліфікації,
змішані рішення, обидва порядки дій, хибні форми «у притягнення», однакові ініціали різних суддів, подвійні прізвища
в знеособленні й перевірці, реєстр виправлень 2 (перенаправлення, злиття, очікуване попереднє значення, погодження),
тип постанови ВП ВС і предмет оскарження. Усі приклади синтетичні: імена вигадані, документів немає.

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
import ua_sait as S  # noqa: E402

SHAPKA = "Третя Дисциплінарна палата Вищої ради правосуддя … розглянувши … вирішила:\n"
KINETS = "\nРішення може бути оскаржене до Вищої ради правосуддя."


def rez(t):
    return [(o["k"], o["diia"], o["stj"]) for o in UD.rezultaty_osib(SHAPKA + t + KINETS)]


class Kvalifikatsiia(unittest.TestCase):
    def test_zaperechennia_ne_daie_punktiv(self):
        t = ("Дисциплінарна палата не встановила ознак дисциплінарного проступку, передбаченого пунктом 3 частини першої "
             "статті 106 Закону України «Про судоустрій і статус суддів».")
        self.assertEqual(UD.kvalifikatsiia(t)[0], [])
        st = UD.kvalifikatsiia_stadii(t)
        self.assertIn("п. 3", st["vidkhyleno"])
        self.assertNotIn("п. 3", st["zgadano"])

    def test_bez_zaperechennia(self):
        t = ("Дисциплінарна палата дійшла висновку, що суддя вчинив дисциплінарний проступок, передбачений пунктом 3 "
             "частини першої статті 106 Закону України «Про судоустрій і статус суддів».")
        self.assertEqual(UD.kvalifikatsiia(t)[0], ["п. 3"])


class Vyd(unittest.TestCase):
    def test_zmishane_obydva_poriadky(self):
        a = "Про притягнення судді П. В.В. до дисциплінарної відповідальності та відмову у притягненні судді Б. С.Б."
        b = "Про відмову у притягненні судді Б. С.Б. та притягнення до дисциплінарної відповідальності судді П. В.В."
        self.assertEqual(U.vyd("2дп", a), "змішане")
        self.assertEqual(U.vyd("2дп", b), "змішане")
        self.assertEqual(U.rezultat({"o": "2дп", "v": "змішане"}),
                         "змішане: частину суддів притягнуто, щодо інших відмовлено")

    def test_khybna_forma_u_prytiahnennia(self):
        self.assertEqual(U.vyd("2дп", "Про відмову у притягнення судді В. С.В."), "відмова у притягненні")
        self.assertEqual(U.vyd("3дп", "Про відмову в притягнення судді В. С.В. та припинення провадження"),
                         "відмова у притягненні")

    def test_lyshe_vidmova(self):
        self.assertEqual(U.vyd("1дп", "Про відмову у притягненні судді К. О.М. до дисциплінарної відповідальності"),
                         "відмова у притягненні")


class Osoby(unittest.TestCase):
    def test_prytiahnuty_potim_vidmovyty(self):
        r = rez("1. Притягнути суддю Петренка Івана Петровича до дисциплінарної відповідальності та застосувати до нього "
                "дисциплінарне стягнення у виді догани.\n2. Відмовити у притягненні до дисциплінарної відповідальності "
                "судді Коваля Олега Андрійовича.")
        self.assertEqual([x[1:] for x in r], [("притягнення", "догана"), ("відмова у притягненні", "")])

    def test_vidmovyty_potim_prytiahnuty(self):
        r = rez("1. Відмовити у притягненні до дисциплінарної відповідальності судді Коваля Олега Андрійовича.\n"
                "2. Притягнути суддю Петренка Івана Петровича до дисциплінарної відповідальності та застосувати до нього "
                "дисциплінарне стягнення у виді суворої догани.")
        self.assertEqual([x[1] for x in r], ["відмова у притягненні", "притягнення"])

    def test_odnakovi_initsialy_riznykh_suddiv(self):
        r = rez("Притягнути суддів Петренка Івана Петровича та Пилипенка Ігоря Павловича до дисциплінарної "
                "відповідальності та застосувати до них дисциплінарне стягнення у виді попередження.")
        self.assertEqual(len(r), 2)
        self.assertNotEqual(r[0][0], r[1][0])
        publ = UD.osoby_publ(UD.rezultaty_osib(SHAPKA + "Притягнути суддю Петренка Івана Петровича до дисциплінарної "
                                               "відповідальності та застосувати стягнення у виді догани." + KINETS))
        self.assertEqual(publ[0]["o"], "суддя 1")
        self.assertNotIn("Петренк", str(publ))

    def test_khybna_forma_v_rezolutyvnii(self):
        r = rez("Відмовити у притягнення до дисциплінарної відповідальності судді Коваля Олега Андрійовича.")
        self.assertEqual([x[1] for x in r], ["відмова у притягненні"])


class Znoesoblennia(unittest.TestCase):
    def test_podviine_prizvyshche_pislia_initsialiv(self):
        self.assertEqual(U.anon("стосовно судді районного суду І.П. Вербицький-Коваль"),
                         "стосовно судді районного суду І.П. В.")

    def test_perevirka_lovyt_obkhid(self):
        w = S.sudw_z_sudiv()
        for t in ("…стосовно судді районного суду І.П. Вербицький-Коваль", "Вербицький-Коваль І.П. порушив",
                  "Петро Іванович Сидоренко", "Сидоренко Петро Іванович"):
            self.assertTrue(S.perevirka_imen(t, w), t)
        for t in ("суддя Л. О.А. та суддя В. І.П.", "міста Харкова Х. А.М.", "Велика Палата Верховного Суду"):
            self.assertEqual(S.perevirka_imen(t, w), [], t)
        self.assertTrue(any("І.Б. Прізвище" in p for p in S.perevirka_rez("Суддя районного суду І.П. Вербицький-Коваль "
                                                                          "порушив строки розгляду справи, що встановлено.")))


class Vypravlennia2(unittest.TestCase):
    SHAPKA = "id;dia;pole;bulo;znachennia;do_id;pidstava;dzherelo;data;skhvalyv\n"

    def csv(self, riadky):
        f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
        f.write(self.SHAPKA + riadky)
        f.close()
        self.addCleanup(os.unlink, f.name)
        return f.name

    def test_perenapravlennia_i_zlyttia(self):
        p = self.csv("a;perenapravyty;;;;b;підстава;джерело;2026-12-20;власник: погоджено 20.12.2026\n"
                     "c;obiednaty;;;;d;підстава;джерело;2026-12-20;власник: погоджено 20.12.2026\n")
        per, zm, prop = U.vypravlennia(p)
        self.assertEqual(per["a"]["do"], "b")
        self.assertEqual(per["c"]["dia"], "obiednaty")
        self.assertEqual((zm, prop), ([], []))

    def test_nepohodzhene_ne_zastosovuietsia(self):
        p = self.csv("a;zminyty;dv;без змін;скасовано;;підстава;джерело;2026-12-20;\n")
        per, zm, prop = U.vypravlennia(p)
        self.assertEqual(zm, [])
        self.assertEqual(prop, [("a", "zminyty", "не погоджено")])
        self.assertEqual(len(U.vypravlennia(p, nepohodzheni=True)[1]), 1)

    def test_bez_tsili_chy_bulo_pomylka(self):
        with self.assertRaises(SystemExit):
            U.vypravlennia(self.csv("a;perenapravyty;;;;;підстава;джерело;2026-12-20;власник: погоджено 20.12.2026\n"))
        with self.assertRaises(SystemExit):
            U.vypravlennia(self.csv("a;zminyty;dv;;скасовано;;підстава;джерело;2026-12-20;власник: погоджено 20.12.2026\n"))
        with self.assertRaises(SystemExit):
            U.vypravlennia(self.csv("a;vyluchyty;;;;;підстава;джерело;2026-12-20;власник: погоджено 20.12.2026\n"))

    def test_bulo(self):
        self.assertTrue(U.bulo_zbihaietsia("без змін", "без змін"))
        self.assertFalse(U.bulo_zbihaietsia("без змін", "скасовано"))
        self.assertTrue(U.bulo_zbihaietsia("∅", None))
        self.assertTrue(U.bulo_zbihaietsia("T01|T02", ["T01", "T02"]))
        self.assertTrue(U.bulo_zbihaietsia(U.znach_khesh({"x": 1}), {"x": 1}))
        self.assertFalse(U.bulo_zbihaietsia(U.znach_khesh({"x": 1}), {"x": 2}))

    def test_chynnyi_reiestr_pohodzhenyi_chy_nazvanyi(self):
        # перший випуск (22.12.2026): власник погодив шість старих адрес, 11-386сап18 і 800/623/16; непогоджених рядків немає
        per, zm, prop = U.vypravlennia()
        self.assertEqual({i: (v["dia"], v["do"]) for i, v in per.items()}, {
            "3дп:2426/3дп/15-18": ("perenapravyty", "ВРП:2426/0/15-18"),
            "1дп:344/1дп/15-17": ("perenapravyty", "1дп:1896-1/1дп/15-17"),
            "2дп:488/2дп/15-26": ("perenapravyty", "3дп:488/3дп/15-26"),
            "3дп:299/3дп/15-21": ("perenapravyty", "1дп:299/1дп/15-21"),
            "ВП ВС:11-201сап23:2024-07-04": ("obiednaty", "ВП ВС:990SCGC/3/23:2024-07-04"),
            "ВП ВС:11-71сап24:2024-06-13": ("obiednaty", "ВП ВС:990SCGC/6/24:2024-06-13")})
        self.assertEqual({(z["id"], z["pole"]) for z in zm},
                         {("ВП ВС:9901/251/19:2020-07-08", "dv"), ("ВП ВС:11-386сап18:2018-10-18", "vrp"),
                          ("ВП ВС:800/623/16:2019-12-12", "dv")})
        self.assertNotIn("1дп:1132/1дп/15-17", [i for i, _, _ in prop])   # раунд 3: вид — за назвою акта, без рядка реєстру
        self.assertEqual(prop, [])


class PostanovaVPVS(unittest.TestCase):
    POCH = ("ВСТАНОВИЛА: У серпні 2019 року ОСОБА_1 звернувся до суду з позовом, у якому просив визнати протиправним "
            "і скасувати рішення ВРП від 6 серпня 2019 року № {n} {nazva}. ")

    def test_kadrova(self):
        t = self.POCH.format(n="2032/0/15-19", nazva="про звільнення його з посади судді") + \
            "Велика Палата постановила: Апеляційну скаргу залишити без задоволення."
        self.assertEqual(U.pr_typ({}, t), ("кадрова", "текст"))
        self.assertEqual(U.predmet_oskarzhennia(t), "2032/0/15-19")

    def test_dystsyplinarna_po_suti(self):
        t = self.POCH.format(n="321/0/15-20", nazva="«Про залишення без змін рішення Другої Дисциплінарної палати "
                             "про притягнення судді до дисциплінарної відповідальності»") + \
            "Велика Палата постановила: Скаргу залишити без задоволення, рішення ВРП — без змін."
        self.assertEqual(U.pr_typ({}, t)[0], "по суті")

    def test_dodatkova_i_protsesualna(self):
        self.assertEqual(U.pr_typ({}, "… постановила: Постановити додаткове судове рішення, яким стягнути судові витрати.")[0],
                         "додаткова")
        self.assertEqual(U.pr_typ({}, "… ухвалила: Відмовити у відкритті провадження за скаргою.")[0], "процесуальна")
        # з раунду 3: тема «Звільнення…» за реєстром — не кадрова (буває подання про звільнення як стягнення)
        self.assertEqual(U.pr_typ({"t": "Звільнення судді", "rz": []}), ("по суті", "реєстр"))
        self.assertEqual(U.pr_typ({"t": "Повернення скарги на рішення", "rz": []})[0], "процесуальна")


if __name__ == "__main__":
    unittest.main()
