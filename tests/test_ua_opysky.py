"""Офлайн-тести другого випуску української вкладки (реєстр СДІ, № 239): ухвали про виправлення описки, номери з опискою
в наборі 16a4fb23, «пропоную» замість «вирішила», змінене прізвище судді, номери 990/…, заповнення кешу текстів.

Автор: В'ячеслав Плескач. З 27.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import argparse, contextlib, io, os, sys, tempfile, unittest
from unittest import mock

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import ua_dodatky as UD  # noqa: E402
import ua_dysc as U  # noqa: E402
import vrp_vidkryti_dani as V  # noqa: E402


def z(num, day, title, texts=(), org="2ДП"):
    return {"decisionNum": num, "day": day, "title": title, "texts": list(texts), "org": org}


OPYSKA = z("2187/2дп/15-26", "2026-10-21", "Про виправлення описки в рішенні Другої Дисциплінарної палати Вищої ради правосуддя "
           "від 23 вересня 2026 року 829/0/15-26", ["2187_21.10.2026.docx"])


class TestOpysky(unittest.TestCase):
    def test_pokazhchyk(self):
        d = V.opysky([
            OPYSKA, dict(OPYSKA),
            z("1637/2дп/15-25", "2025-08-06", "Про виправлення описки в ухвалі … від 19 березня 2025 року № 568/2дп/15-25 та в ухвалі … "
              "від 4 червня 2025 року № 1193/2дп/15-25"),
            z("1957/0/15-24", "2024-06-25", "Про відмову в задоволенні заяви П. І.Г. про виправлення описки в рішенні … від 25 січня 2024 року № 228/0/15-24"),
            z("2464/1дп/15-25", "2025-11-17", "Про виправлення помилки в протоколі засідання … від 15 вересня 2025 року № 1/1дп/15-25"),
            z("1572/0/15-26", "2026-07-30", "Про виправлення арифметичних помилок у рішенні … від 2 червня 2026 року № 1067/0/15-26", org="ВРП"),
        ])
        self.assertEqual(sorted(d), [("1067/0/15-26", "2026-06-02"), ("1193/2дп/15-25", "2025-06-04"),
                                     ("568/2дп/15-25", "2025-03-19"), ("829/0/15-26", "2026-09-23")])
        self.assertEqual(len(d[("829/0/15-26", "2026-09-23")]), 1)      # кілька голосувань однієї ухвали — один запис

    def test_novyi_nomer(self):
        self.assertEqual(V.OP_NOMER.search("замінивши номер 829/0/15-26 на 1942/2дп/15-26. Ухвала").groups(), ("829/0/15-26", "1942/2дп/15-26"))

    def test_nomer_lyshe_adresno(self):
        n = U.nomery_vypravleni()
        self.assertEqual(n[("829/0/15-26", "2026-09-23")]["nomer"], "1942/2дп/15-26")
        nab = [z("829/0/15-26", "2026-09-23", "Про притягнення судді"), z("829/0/15-26", "2026-05-04", "Про інше", org="ВРП"),
               z("829/0/15-26", "2026-09-23", "Про інше", org="ВРП"), OPYSKA]
        nab = [dict(x) for x in nab]
        self.assertEqual(U.zastosuvaty_nomery(nab, n, V.opysky(nab)), ["829/0/15-26 → 1942/2дп/15-26"])
        self.assertEqual([x["decisionNum"] for x in nab[:3]], ["1942/2дп/15-26", "829/0/15-26", "829/0/15-26"])

    def test_bez_ukhvaly_v_nabori_ne_zminiuietsia(self):
        nab = [z("829/0/15-26", "2026-09-23", "Про притягнення судді")]
        self.assertEqual(U.zastosuvaty_nomery(nab, U.nomery_vypravleni(), V.opysky(nab)), [])

    def test_nepohodzhenyi_riadok(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "n.csv")
            shapka = "nomer_naboru;data;organ;nomer;ukhvala;data_ukhvaly;pidstava;dzherelo;skhvalyv\n"
            riadok = "5/0/15-26;2026-01-01;2дп;6/2дп/15-26;7/2дп/15-26;2026-01-02;описка;набір;"
            open(p, "w", encoding="utf-8").write(shapka + riadok + "\n")
            self.assertEqual(U.nomery_vypravleni(p), {})
            open(p, "w", encoding="utf-8").write(shapka + riadok.replace("6/2дп", "6/3дп") + "\n")
            with self.assertRaises(SystemExit):
                U.nomery_vypravleni(p)

    def test_fajl_za_datoiu(self):
        self.assertEqual(U.fajly_akta(["829_04.05.2026.doc", "829_23.09.2026.rtf", "829_23.09.2026_od.rtf"], "2026-09-23"), ["829_23.09.2026.rtf"])
        self.assertEqual(U.fajly_akta(["5_01.02.2026.doc"], "2026-02-02"), ["5_01.02.2026.doc"])

    def test_pole_vo(self):
        vo = U.pole_vo([{"n": "2187/2дп/15-26", "d": "2026-10-21", "org": "2ДП", "fajly": ["2187_21.10.2026.docx"]}], "829/0/15-26")
        self.assertEqual(vo, [{"n": "2187/2дп/15-26", "d": "2026-10-21", "u": U.HCJF + "2187_21.10.2026.docx", "nn": "829/0/15-26"}])


class TestPropon(unittest.TestCase):
    T = ("Скаржник зазначає: пропоную притягнути суддю. На підставі наведеного Друга Дисциплінарна палата Вищої ради правосуддя пропоную "
         "відмовити у притягненні судді Сумського районного суду Петренка Івана Івановича до дисциплінарної відповідальності.")

    def test_lyshe_z_ukhvaloiu(self):
        self.assertEqual(UD.rezultaty_osib(self.T), [])
        self.assertEqual([o["diia"] for o in UD.rezultaty_osib(self.T, True)], ["відмова у притягненні"])

    def test_vyrishyla_maie_perevahu(self):
        t = self.T + " Друга Дисциплінарна палата Вищої ради правосуддя вирішила: притягнути суддю Петренка Івана Івановича до відповідальності."
        self.assertEqual(UD.rezolutyvna(t, True), UD.rezolutyvna(t))


class TestPrizvyshche(unittest.TestCase):
    DP = ("Суддя Коваленко (Мороз) Олена Петрівна. У зв'язку із одруженням змінено прізвище «Коваленко» на «Мороз». Палата вирішила: "
          "притягнути суддю Київського районного суду Коваленко Олену Петрівну до дисциплінарної відповідальності та застосувати до неї "
          "дисциплінарне стягнення у виді догани.")
    VRP = ("Вища рада правосуддя вирішила: залишити без змін рішення Дисциплінарної палати про притягнення судді Київського районного суду "
           "Мороз О.П. до дисциплінарної відповідальності.")

    def test_za_priamoiu_frazoiu(self):
        self.assertEqual(UD.poznachky_perehliadu(self.VRP, self.DP), [{"o": "суддя 1", "diia": "без змін"}])

    def test_bez_frazy_ne_zistavliaietsia(self):
        dp = self.DP.replace("змінено прізвище", "згадано прізвище")
        self.assertIn("не знайдено", UD.poznachky_perehliadu(self.VRP, dp)[0]["o"])

    def test_inshi_initsialy(self):
        self.assertIn("не знайдено", UD.poznachky_perehliadu(self.VRP.replace("О.П.", "І.П."), self.DP)[0]["o"])


class TestPozytsii(unittest.TestCase):
    MD = ("## 1. Строки\n\n1. **Навантаження враховується разом з іншими обставинами**: № 990/594/25 (11-126сап25), п. 76.\n"
          "2. **Позов про звільнення не є дисциплінарним спором**: № 990/12/24, п. 5.\n"
          "## 10. Таблиця\n\n| 04.06.2026 | 990/44/26 (11-55сап26) | а | б | в | Догана пропорційна (п. 24) |\n")

    def test_990(self):
        p = UD.pozytsii(self.MD)
        self.assertEqual(set(p), {"990/594/25", "11-126сап25", "990/44/26", "11-55сап26"})     # без провадження «сап» — не дисциплінарна
        self.assertEqual(p["990/44/26"], ["Догана пропорційна (п. 24)"])


class TestKesh(unittest.TestCase):
    def zapusk(self, td, lyshe, zav, per):
        a = argparse.Namespace(teksty=td, paralelno=3, paket=2, lyshe=lyshe)
        b = io.StringIO()
        with mock.patch.object(UD, "_zavantazhyty", zav), mock.patch.object(UD, "_peretvoryty", per), \
                mock.patch.object(UD.shutil, "which", lambda n: n), contextlib.redirect_stdout(b):
            try:
                UD.cmd_teksty(a); kod = 0
            except SystemExit as e:
                kod = e.code
        return kod, b.getvalue()

    def test_gotovi_ne_chipaie_i_povtoriuie_poodyntsi(self):
        zapusky = []

        def zav(fid, td):
            return "" if fid == "nema" else os.path.join(td, fid + ".docx")

        def per(srcs, td, timeout=300):
            ids = [os.path.basename(s)[:-5] for s in srcs]
            zapusky.append(ids)
            if len(ids) > 1 and "zlam" in ids:
                return                                  # пошкоджений файл зірвав увесь пакет
            for i in ids:
                if i != "zlam":
                    open(os.path.join(td, i + ".txt"), "w").write("текст " + i)
        with tempfile.TemporaryDirectory() as td:
            open(os.path.join(td, "ye.txt"), "w").write("старий")
            kod, v = self.zapusk(td, "ye,a,zlam,b,nema", zav, per)
            self.assertEqual(kod, 1)
            self.assertEqual(sorted(os.listdir(td)), ["a.txt", "b.txt", "ye.txt"])
            self.assertEqual(open(os.path.join(td, "ye.txt")).read(), "старий")
        self.assertIn("не отримано: zlam nema", v)
        self.assertEqual(zapusky, [["a", "zlam"], ["a"], ["zlam"], ["b"]])


class TestReiestr(unittest.TestCase):
    def test_rezultat_zapovneno(self):
        import csv
        with open(os.path.join(KORIN, "Реєстр_рішень_ВРП.csv"), encoding="utf-8-sig") as f:
            bez = [x["number"] for x in csv.DictReader(f) if not x["result"] and "прокурор" not in x["folder"].lower() and "окремі думки" not in x["folder"].lower()]
        self.assertEqual(bez, [])


if __name__ == "__main__":
    unittest.main()
