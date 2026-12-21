"""Офлайн-тести раунду 3 аудиту Judex (розд. 2, А–Г): особи й дії в резолютивній частині, кваліфікація за стадіями,
поля кваліфікації на сайті, порівняння збірок, підпис рядка реєстру, тип постанови ВП ВС, орган предмета оскарження,
діагностика персональних даних без фрагментів. Приклади синтетичні: імена вигадані, документів немає.

Автор: В'ячеслав Плескач. З 20.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import ua_dysc as U  # noqa: E402
import ua_dodatky as UD  # noqa: E402
import ua_sait as S  # noqa: E402

SH = "Третя Дисциплінарна палата … вирішила:\n"
KIN = "\nРішення може бути оскаржене до Вищої ради правосуддя."
P, K, M = "Петренка Івана Петровича", "Коваля Олега Андрійовича", "Мельник Ганни Степанівни"


def rez(t):
    return [(o["diia"], o["stj"]) for o in UD.rezultaty_osib(SH + t + KIN)]


class Osoby(unittest.TestCase):
    def test_odne_rechennia_prytiahnuty_a_vidmovyty(self):
        self.assertEqual(rez(f"Притягнути суддю {P} до дисциплінарної відповідальності, а у притягненні судді {K} відмовити."),
                         [("притягнення", ""), ("відмова у притягненні", "")])

    def test_odne_rechennia_prytiahnuty_a_zakryty(self):
        self.assertEqual(rez(f"Притягнути суддю {P} до дисциплінарної відповідальності та застосувати до нього стягнення "
                             f"у виді догани, а щодо судді {K} закрити дисциплінарну справу."),
                         [("притягнення", "догана"), ("справу закрито", "")])

    def test_zakryty_okremym_rechenniam_obydva_poriadky(self):
        self.assertEqual(rez(f"Закрити дисциплінарну справу стосовно судді {K}."), [("справу закрито", "")])
        self.assertEqual(rez(f"Дисциплінарну справу стосовно судді {K} закрити."), [("справу закрито", "")])

    def test_kilka_rechen_i_rizni_stiahnennia(self):
        r = rez(f"Притягнути суддів {P} та {K} до дисциплінарної відповідальності та застосувати дисциплінарні стягнення: "
                f"до судді {P} – у виді догани; до судді {K} – у виді попередження. Відмовити у притягненні до "
                f"дисциплінарної відповідальності судді {M}.")
        self.assertEqual(r, [("притягнення", "догана"), ("притягнення", "попередження"), ("відмова у притягненні", "")])

    def test_ta_vidmovyty_v_tomu_zh_rechenni(self):
        self.assertEqual(rez(f"Притягнути суддю {P} до дисциплінарної відповідальності та застосувати до нього стягнення "
                             f"у виді суворої догани та відмовити у притягненні судді {K}."),
                         [("притягнення", "сувора догана"), ("відмова у притягненні", "")])

    def test_rizni_suddi_spilnyi_pochatok_i_initsialy(self):
        o = UD.rezultaty_osib(SH + "Притягнути суддів Петренка Івана Петровича та Петриченка Ігоря Павловича до "
                              "дисциплінарної відповідальності та застосувати до них стягнення у виді попередження." + KIN)
        self.assertEqual(len(o), 2)                           # до раунду 3 — одна особа (ключ — 4 літери)
        self.assertTrue(all(x["neodn"] for x in o))           # схожі — позначка для ручної звірки
        publ = UD.osoby_publ(o)
        self.assertEqual([x["o"] for x in publ], ["суддя 1", "суддя 2"])
        self.assertTrue(all("perevirka" in x for x in publ))
        self.assertNotIn("Петр", json.dumps(publ, ensure_ascii=False))

    def test_vidminky_odniiei_osoby(self):
        o = UD.rezultaty_osib(SH + f"Притягнути суддю {P} до дисциплінарної відповідальності. Застосувати до судді "
                              "Петренка Івана Петровича дисциплінарне стягнення у виді догани." + KIN)
        self.assertEqual([(x["diia"], x["stj"], x["neodn"]) for x in o], [("притягнення", "догана", False)])
        self.assertEqual(UD._osnova("Петренко"), UD._osnova("Петренком"))
        self.assertEqual(UD._osnova("Іванова"), UD._osnova("Іванової"))
        self.assertEqual(UD._osnova("Ластовка"), UD._osnova("Ластовки"))


class OsobyFormy(unittest.TestCase):
    """Раунд 3, А.3 (повний корпус): лише судді; дівоче прізвище в дужках; «Прізвище І.Б.»; стягнення без «у виді»."""
    def test_advokat_ne_suddia(self):
        o = UD.rezultaty_osib(SH + "За участю адвоката Сидоренка Максима Олеговича. Притягнути суддю "
                              f"{P} до дисциплінарної відповідальності та застосувати до нього стягнення у виді догани." + KIN)
        self.assertEqual([(x["diia"], x["stj"]) for x in o], [("притягнення", "догана")])

    def test_divoche_prizvyshche_i_initsialy(self):
        o = UD.rezultaty_osib(SH + "Притягнути суддю Шевчук (Гнатюк) Олену Іванівну до дисциплінарної відповідальності "
                              "та застосувати до неї стягнення у виді попередження. Відмовити у притягненні судді Бондаря О.В." + KIN)
        self.assertEqual([(x["diia"], x["stj"]) for x in o], [("притягнення", "попередження"), ("відмова у притягненні", "")])

    def test_stiahnennia_bez_u_vydi(self):
        o = UD.rezultaty_osib(SH + f"Притягнути суддю {M} до дисциплінарної відповідальності та застосувати до неї "
                              "дисциплінарне стягнення – тимчасове (від одного до шести місяців) відсторонення від здійснення правосуддя." + KIN)
        self.assertEqual(len(o), 1)
        self.assertEqual(o[0]["diia"], "притягнення")
        self.assertIn("відсторонення", o[0]["stj"])


class Kvalifikatsiia(unittest.TestCase):
    KIN = " дисциплінарного проступку, передбаченого пунктом 3 частини першої статті 106 Закону України «Про судоустрій і статус суддів»."

    def st(self, t):
        return UD.kvalifikatsiia_stadii(t)

    def test_chotyry_pochatky_audytora(self):
        self.assertEqual(self.st("Палата не встановила ознак" + self.KIN), {"vidkryttia": [], "zgadano": [], "vidkhyleno": ["п. 3"]})
        self.assertEqual(self.st("Палата не відкрила дисциплінарну справу за ознаками" + self.KIN),
                         {"vidkryttia": [], "zgadano": [], "vidkhyleno": ["п. 3"]})
        self.assertEqual(self.st("Палата відкрила дисциплінарну справу за ознаками" + self.KIN),
                         {"vidkryttia": ["п. 3"], "zgadano": [], "vidkhyleno": []})
        self.assertEqual(self.st("Палата дійшла висновку про відсутність у діях судді ознак" + self.KIN),
                         {"vidkryttia": [], "zgadano": [], "vidkhyleno": ["п. 3"]})

    def test_protylezhni_vysnovky_v_odnomu_rechenni(self):
        t = ("Палата встановила в діях судді ознаки дисциплінарного проступку, передбаченого пунктом 3, але не встановила "
             "ознак проступку, передбаченого пунктом 4 частини першої статті 106 Закону України «Про судоустрій і статус суддів».")
        self.assertEqual(self.st(t), {"vidkryttia": [], "zgadano": ["п. 3"], "vidkhyleno": ["п. 4"]})

    def test_vidkryttia_ne_dubliuietsia(self):
        z = " частини першої статті 106 Закону України «Про судоустрій і статус суддів»."
        t = ("Ухвалою відкрито дисциплінарну справу за ознаками проступку, передбаченого пунктом 1" + z +
             " Палата дійшла висновку, що суддя вчинив проступок, передбачений пунктом 1" + z)
        st = self.st(t)
        self.assertEqual(st["vidkryttia"], ["п. 1"])
        self.assertEqual(st["zgadano"], [])

    def test_polia_saitu(self):
        r = {}
        U.kvaliv(r, {"kvs": {"vidkryttia": ["п. 1"], "zgadano": ["п. 3"], "vidkhyleno": ["п. 4"]}})
        # раунд 5: kvn поділено за стадією; kvs без "etap" (старий витяг) — kvnn (стадію не визначено)
        self.assertEqual((r["kv"], r["kvz"], r["kvnn"], r["kvd"]),
                         (["п. 1 ч. 1 ст. 106"], ["п. 3 ч. 1 ст. 106"], ["п. 4 ч. 1 ст. 106"], "відкриття"))
        r = {}
        U.kvaliv(r, {"kv": ["п. 3"], "kvd": "висновки"})     # старий запис без стадій — у фільтр відкриття не йде
        self.assertEqual((r["kv"], r["kvz"], r["kvd"]), ([], ["п. 3 ч. 1 ст. 106"], ""))


class Porivniannia(unittest.TestCase):
    def kod(self, a, b, per):
        with tempfile.TemporaryDirectory() as d:
            for f, x in (("a", {"rishennia": a}), ("b", {"rishennia": b}), ("c", {"perenapravlennia": per})):
                json.dump(x, open(os.path.join(d, f), "w"))
            return subprocess.run([sys.executable, "-I", os.path.join(KORIN, "ua_porivniannia.py"), "a", "b", "--out", "o.csv",
                                   "--perenapr", "c"], cwd=d, capture_output=True).returncode

    def test_chotyry_vypadky_audytora(self):
        x = {"id": "A", "o": "ВРП"}
        self.assertEqual(self.kod([x], [], {}), 2)                                      # зник
        self.assertEqual(self.kod([x], [], {"A": {"do": "B"}}), 2)                      # ціль відсутня
        self.assertEqual(self.kod([x], [x, x], {}), 2)                                  # повтор id
        self.assertEqual(self.kod([dict(x, poz=["P"])], [{"id": "B", "o": "ВРП"}], {"A": {"do": "B", "dia": "obiednaty"}}), 2)
        self.assertEqual(self.kod([dict(x, poz=["P"])], [{"id": "B", "o": "ВРП", "poz": ["P"]}],
                                  {"A": {"do": "B", "dia": "obiednaty"}}), 0)


class Reiestr(unittest.TestCase):
    def test_pidpys_ne_zalezhyt_vid_poriadku(self):
        rows = [{"org": "ВРП", "number": f"{i}/0/15-18", "date": "01.01.2018", "about": "x", "result": "", "qual_106": "",
                 "title": f"t{i}", "hcj": ""} for i in range(5)]
        a = {U.pidpys_riadka(r) for r in rows}
        random.Random(1).shuffle(rows)
        self.assertEqual(a, {U.pidpys_riadka(r) for r in rows})

    def test_tablytsia_rishen(self):
        r = U.dubli_tablytsia(os.path.join(KORIN, "ua_dubli.csv"))
        self.assertIn("ВРП:330/0/15-21", r)
        self.assertEqual((r["ВРП:330/0/15-21"]["skhvalyv"], r["ВРП:330/0/15-21"]["pidpys"]), ("так", "a2c2100e2970"))   # власник, 22.12.2026
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("id;pidpys;pidstava;dzherelo;data;skhvalyv\nX;;;;;\n")
        with self.assertRaises(SystemExit):
            U.dubli_tablytsia(f.name)
        os.unlink(f.name)

    def test_1132_vyd_za_nazvoiu_podannia(self):
        """Раунд 3, А.1: рішення ДП «Про внесення подання про звільнення судді …» — притягнення за назвою акта;
        окремий рядок реєстру виправлень (і погодження власника) не потрібен; правило не охоплює ВРП і назв
        без «внесення подання»."""
        self.assertEqual(U.vyd("1дп", "Про внесення подання про звільнення судді Смілянського міськрайонного суду К. В.П."), "притягнення")
        self.assertEqual(U.vyd("ВРП", "Про звільнення судді … на підставі подання Першої Дисциплінарної палати"), "інше")
        self.assertEqual(U.vyd("1дп", "Про звільнення судді у відставку"), "інше")
        self.assertEqual(U.vyd("1дп", "Про відмову у притягненні судді … до дисциплінарної відповідальності"), "відмова у притягненні")
        self.assertFalse([z for z in U.vypravlennia(nepohodzheni=True)[1] if z["id"] == "1дп:1132/1дп/15-17"])


class PostanovyVPVS(unittest.TestCase):
    def test_organ_predmeta(self):
        self.assertEqual(U.rezultat({"o": "ВП ВС", "dv": "скасовано", "pred_org": "ВРЮ"}), "рішення ВРЮ скасовано")
        self.assertEqual(U.rezultat({"o": "ВП ВС", "dv": "без змін"}), "рішення ВРП залишено без змін")

    def test_dystsyplinarnyi_perehliad_z_podanniam_pro_zvilnennia(self):
        t = ("ВСТАНОВИЛА: ОСОБА_1 звернувся до Великої Палати зі скаргою, у якій просив скасувати рішення ВРП від 1 лютого "
             "2018 року «Про залишення без змін рішення Третьої Дисциплінарної палати про притягнення судді до дисциплінарної "
             "відповідальності у виді внесення подання про звільнення з посади судді». … постановила: відмовити в задоволенні скарги.")
        self.assertEqual(U.pr_typ({"t": "звільнення"}, t), ("по суті", "текст"))


class PerehliadUkhvalyVRP(unittest.TestCase):
    def test_povernennia_skarhy(self):
        t = "… постановила: скаргу ОСОБА_1 залишити без задоволення. Ухвалу Вищої ради правосуддя від 2 червня 2026 року — без змін."
        self.assertEqual(U.pr_typ({}, t), ("процесуальна", "текст"))


class DiahnostykaPD(unittest.TestCase):
    def test_bez_fragmentiv(self):
        d = S.pd_diahnostyka([("ua/perenapravlennia.json", "X", {"prychyna": "стосовно судді І.П. Вербицький-Коваль"}),
                              ("ua/dani.json", "Y", {"t": "Про притягнення судді Л. О.А."})], S.sudw_z_sudiv())
        self.assertEqual(d, ["ua/perenapravlennia.json X prychyna: І.Б. Прізвище"])
        self.assertNotIn("Вербицьк", " ".join(d))


if __name__ == "__main__":
    unittest.main()
