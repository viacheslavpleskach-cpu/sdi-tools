"""Запит користувача: різні записи того самого номера справи й ПІБ дають однаковий результат, а порожній результат не буває мовчазним.

Автор: В'ячеслав Плескач. З 24.12.2026 (повний аудит 23.12.2026, № 1, 2, 5, 6, 10, 22, 25). Без мережі; особи, справи й суди вигадані.
Умова тестів — саме РІВНІСТЬ результатів, а не «код 0 і „не знайдено“»: хибний нуль теж дає код 0. На spisok_poshuk.py 1.6.0,
potochni_dani.py 1.5.0, stan_poshuk.py 1.15.0, protokoly_poshuk.py 2.7.6, kartka.py 1.6.1 і praktyka_poshuk.py 1.7.0 тести падають.
"""
import contextlib
import csv
import importlib
import inspect
import io
import json
import lzma
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

TUT = os.path.dirname(os.path.abspath(__file__))
KOREN = os.path.dirname(TUT)
sys.path.insert(0, KOREN)
sys.path.insert(0, TUT)
import kliuch_spravy as ks  # noqa: E402
import potochni_dani as PD  # noqa: E402
import spisok_poshuk as SP  # noqa: E402
import test_protokoly_vydacha as V  # noqa: E402
import test_vysnovky as W  # noqa: E402

SPRAVA = ("000/1/24-к", "№ 000/1/24-к", "№000/1/24-к", "справа № 000/1/24-к", "у справі № 000/1/24", "«000/1/24-к»", " 000/1/24–к ", "000/1/24")
SUDDIA = ("Вигаданко С.В.", "Вигаданко С. В.", "Вигаданко Сергій Володимирович", "С.В. Вигаданко", "Сергій Володимирович Вигаданко", "вигаданко с.в.")
DVI = ("000/1/24-к,000/2/24-ц", "000/1/24-к;000/2/24-ц", "№ 000/1/24-к; № 000/2/24-ц", "000/1/24-к 000/2/24-ц")


def zapusk(main, argv):
    """→ (stdout + stderr, код зупинки)."""
    o, kod = io.StringIO(), None
    with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(o), contextlib.redirect_stderr(o):
        try:
            main()
        except SystemExit as e:
            kod = e.code
    return o.getvalue(), kod


class Rozbir(unittest.TestCase):
    def test_nomer(self):
        for z in SPRAVA:
            n, u = ks.nomery_zapytu(z)
            self.assertEqual(([ks.kliuch(x) for x in n], u), (["000/1/24"], []), z)
        for z in DVI:
            self.assertEqual([ks.kliuch(x) for x in ks.nomery_zapytu(z)[0]], ["000/1/24", "000/2/24"], z)

    def test_netypovi_nomery_ne_zupyniaiutsia(self):
        for n in ("990SCGC/16/25", "1-кп-2223/24", "10/б-711", "2-1234/2010", "2а-1870/1234/12", "К/9901/12/18", "11-141сап25", "000/1/%", "б/н-5"):
            self.assertEqual(ks.nomery_zapytu("справа № " + n), ([n], []), n)

    def test_ne_nomer(self):
        for z in ("абв", "№", "справа"):
            n, u = ks.nomery_zapytu(z)
            self.assertEqual((n, len(u)), ([], 1), z)
        self.assertEqual(ks.nomery_zapytu(""), ([], []))
        self.assertEqual(ks.nomery_zapytu(None), ([], []))

    def test_pidkazky(self):
        self.assertIn("«000/1/24-к»", ks.pidkazka_nomera("000/1/2024-к"))
        for n in ("1-кс/000/5/24", "22-ц/000/1/24", "2/000/1/24"):
            self.assertIn("номер провадження", ks.pidkazka_nomera(n), n)
        for n in ("000/1/24-к", "990SCGC/16/25", "1-кп-2223/24"):
            self.assertEqual(ks.pidkazka_nomera(n), "", n)

    def test_bez_zapysiv(self):
        u = ks.uvahy_bez_zapysiv(["000/1/24-к", "000/9/2024", "000/8/24", "000/%"], {"000/1/24"})
        self.assertEqual(len(u), 2)
        self.assertIn("000/8/24", u[1])
        self.assertNotIn("000/1/24-к", " ".join(u))
        self.assertEqual(ks.uvahy_bez_zapysiv(["990SCGC/1/25"], {"990SСGС/1/25"}), [])            # кирилична «С» у даних

    def test_daty(self):
        self.assertEqual(ks.poriadok_dat("2026-12-01", "2026-12-05"), ("2026-12-01", "2026-12-05", ""))
        a, b, u = ks.poriadok_dat("2026-12-05", "2026-12-01")
        self.assertEqual((a, b), ("2026-12-01", "2026-12-05"))
        self.assertIn("пізніша", u)
        self.assertEqual(ks.poriadok_dat("2026-12-05", None), ("2026-12-05", None, ""))

    def test_suddia(self):
        polia = ("Головуючий суддя: Вигаданко С.В., суддя-доповідач: Вигаданко С.В.", "головуючий суддя: Вигаданко Сергій Володимирович",
                 "член колегії: Інший І.І.; член колегії: Вигаданко С. В.", "Вигаданко С.В.")
        for z in SUDDIA:
            s = ks.Suddia(z)
            self.assertTrue(all(s.riven(p) in ("точний", "скорочений") for p in polia), z)
            self.assertFalse(any(s.riven(p) for p in ("Вигаданко І.В.", "Невигаданко С.В.", "", None)), z)
        s = ks.Suddia("Вигаданко")
        self.assertTrue(s.riven("Вигаданко І.В."))
        self.assertFalse(s.riven("Невигаданко С.В."))                                          # частина іншого прізвища
        self.assertIn("тезки", s.uvahy()[0])
        s = ks.Suddia("Вигаданко О.О.")
        self.assertFalse(s.riven("Вигаданко С.В."))
        self.assertIn("Вигаданко С.В.", s.uvahy()[0])                                          # нуль із підказкою
        for z in ("", "С.В.", ";"):
            self.assertRaises(ValueError, ks.Suddia, z)


class SpilnyiKod(unittest.TestCase):
    """Розбір номера в kliuch_spravy.py і edrsr.py (копія edrsr_vybirka.py) — той самий: інакше один скрипт знайде справу, інший — ні."""

    def test_rivnist(self):
        import edrsr_vybirka as E
        self.assertEqual(ks.PREFIKS_NOMERA.pattern, E.PREFIKS_NOMERA.pattern)
        for n in ("pidkazka_nomera", "nomery_zapytu", "pidhotuvaty_pib"):
            with self.subTest(n):
                self.assertEqual(inspect.getsource(getattr(ks, n)), inspect.getsource(getattr(E, n)))


class Spisok(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = self.tmp.name
        d = os.path.join(self.t, "data", "2026", "10")
        os.makedirs(d)
        r = lambda data, spr, sud, s: ["2026-10-31", "вихідний_знімок", data, f"Головуючий суддя: {sud}, суддя-доповідач: {sud}", spr, s, "", "", "Опис"]
        with lzma.open(os.path.join(d, "2026-10-31_baseline.tsv.xz"), "wt", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n")
            w.writerow(["snapshot_date", "change"] + SP.POLIA)
            w.writerows([r("09.11.2026 09:00", "000/1/24-к", "Вигаданко С.В.", "Зразковий суд"), r("10.11.2026 09:00", "000/2/24-ц", "Вигаданко С.В.", "Зразковий суд"),
                         r("11.11.2026 09:00", "000/3/24", "Невигаданко С.В.", "Зразковий суд"), r("12.11.2026 09:00", "000/4/24", "Вигаданко І.В.", "Зразковий суд")])

    def pusk(self, *argv):
        out = os.path.join(self.t, "o.tsv")
        if os.path.exists(out):
            os.remove(out)
        t, kod = zapusk(SP.main, ["spisok_poshuk.py", "--repo", self.t, "--out", out, *argv])
        if kod is not None:
            return None, [str(kod)]
        with open(out, encoding="utf-8") as f, open(out + ".pidsumok.json", encoding="utf-8") as g:
            return sorted(x["case"] for x in csv.DictReader(f, delimiter="\t")), json.load(g)["poperedzhennia"]

    def test_rivnist(self):
        for z in SPRAVA:
            self.assertEqual(self.pusk("--case", z)[0], ["000/1/24-к"], z)
        for z in DVI:
            self.assertEqual(self.pusk("--case", z)[0], ["000/1/24-к", "000/2/24-ц"], z)
        for z in SUDDIA:
            self.assertEqual(self.pusk("--judge", z)[0], ["000/1/24-к", "000/2/24-ц"], z)
        self.assertEqual(self.pusk("--judge", "Вигаданко")[0], ["000/1/24-к", "000/2/24-ц", "000/4/24"])
        for a in (("01.11.2026", "09.11.2026"), ("09.11.2026", "01.11.2026"), ("2026-11-09", "2026-11-01")):
            self.assertEqual(self.pusk("--from", a[0], "--to", a[1])[0], ["000/1/24-к"], a)

    def test_nul_ne_movchaznyi(self):
        for a, slovo in ((("--case", "000/9/24"), "000/9/24"), (("--case", "000/1/2024"), "двома цифрами"), (("--case", "1-кс/000/1/24"), "провадження"),
                         (("--case", "000/1/24,000/9/24"), "000/9/24"), (("--judge", "Вигаданко О.О."), "подібні"), (("--court", "Зразковий", "--judge", ""), "прізвища"), (("--case", "абв"), "номера справи")):
            _, u = self.pusk(*a)
            self.assertIn(slovo, " ".join(u), a)


class Potochni(unittest.TestCase):
    STAN = [{"court_name": "Зразковий суд", "case_number": n, "judge": f"головуючий суддя: {j}", "judges": f"суддя-доповідач: {j}", "stage_date": d} for n, j, d in (
        ("000/1/24-к", "Вигаданко Сергій Володимирович", "05.12.2026"), ("000/2/24-ц", "Невигаданко Олена Іванівна", "06.12.2026"))]
    SPYSOK = [{"court_name": "Зразковий суд", "case": n, "judges": f"Головуючий суддя: {j}, суддя-доповідач: {j}", "date": d + " 09:00"} for n, j, d in (
        ("000/1/24-к", "Вигаданко С.В.", "05.12.2026"), ("000/2/24-ц", "Невигаданко О.І.", "06.12.2026"))]

    def pusk(self, kind, *argv):
        with tempfile.TemporaryDirectory() as t:
            out = os.path.join(t, "o.tsv")
            with mock.patch.object(PD, "fresh", lambda *a: ("x", "x", "щойно")), mock.patch.object(PD, "rows", lambda p: iter(self.STAN if kind == "stan" else self.SPYSOK)):
                _, kod = zapusk(PD.main, ["potochni_dani.py", kind, "--out", out, *argv])
            if kod is not None:
                return None, [str(kod)]
            with open(out + ".pidsumok.json", encoding="utf-8") as g:
                d = json.load(g)
            return d["znaideno"], d["poperedzhennia"]

    def test_rivnist(self):
        for kind in ("stan", "spisok"):
            for z in SPRAVA:
                self.assertEqual(self.pusk(kind, "--case", z)[0], 1, (kind, z))
            for z in DVI:
                self.assertEqual(self.pusk(kind, "--case", z)[0], 2, (kind, z))
            for z in SUDDIA:
                self.assertEqual(self.pusk(kind, "--judge", z)[0], 1, (kind, z))
            for a in (("2026-12-05", "2026-12-05"), ("05.12.2026", "05.12.2026"), ("05.12.2026", "01.12.2026")):
                self.assertEqual(self.pusk(kind, "--court", "зразковий", "--from", a[0], "--to", a[1])[0], 1, (kind, a))

    def test_nul_ne_movchaznyi(self):
        for a, slovo in ((("--case", "000/9/24"), "000/9/24"), (("--case", "000/1/2024"), "двома цифрами"), (("--judge", "Вигаданко О.О."), "подібні"), (("--court", "з", "--judge", ""), "прізвища")):
            self.assertIn(slovo, " ".join(self.pusk("stan", *a)[1]), a)


@unittest.skipIf(V.duckdb is None, "немає duckdb")
class Protokoly(V.Indeks):
    """Той самий штучний покажчик, що в test_protokoly_vydacha.py; успадковані тести тут не повторюються."""

    def test_rivnist_zapytiv(self):
        for z in ("757/1/24-к", "№ 757/1/24-к", "справа № 757/1/24-к", "«757/1/24»"):
            self.assertEqual(self.ids("--case", z), [1, 3], z)
        for z in ("757/2/25,757/1/24", "757/2/25;757/1/24", "№ 757/2/25; № 757/1/24"):
            self.assertEqual(sorted(self.ids("--case", z)), [1, 2, 3, 5], z)
        self.assertEqual(self.ids("--court", "2606", "--from", "2024-02-01", "--to", "2025-03-31"), self.ids("--court", "2606", "--from", "2025-03-31", "--to", "2024-02-01"))

    def test_nul_na_ekran_i_v_fail(self):
        """№ 5: справа, якої немає в покажчику, — код 0 і повідомлення, а не ValueError; і з --out, і без нього."""
        for a, slovo in ((("--case", "757/99999/26"), "757/99999/26"), (("--case", "757/1/2024"), "двома цифрами"), (("--case", "1-кс/757/1/24"), "провадження"),
                         (("--case", "757/1/24", "--court", "757"), "2606"), (("--court", "757"), "суду з таким кодом"), (("--case", "757/1/24,757/99999/26"), "757/99999/26")):
            for out in (False, True):
                _, o, e, kod = self.pusk(*a, out=out)
                self.assertIsNone(kod, (a, e[-300:]))
                self.assertIn(slovo, e, a)
                if not out and "," not in a[1]:
                    self.assertIn("Протоколів не знайдено", o, a)

    def test_pomylky_zapytu(self):
        for a in (("--case", "абв"), ("--judge", ""), ("--court", "2606", "--judge", " ")):
            self.assertIsInstance(self.pusk(*a)[3], str, a)


for _n in [n for n in dir(V.Indeks) if n.startswith("test_")]:
    setattr(Protokoly, _n, None)


@unittest.skipIf(V.duckdb is None, "немає duckdb")
class Stan(unittest.TestCase):
    def setUp(self):
        import stan_poshuk
        self.S = importlib.reload(stan_poshuk)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = self.tmp.name
        con = V.duckdb.connect()
        rr = [("000/1/24-к", "Вигаданко Сергій Володимирович"), ("000/2/24-ц", "Невигаданко Олена Іванівна"), ("000/3/24", "Вигаданко Ірина Василівна")]
        rows = [dict(dict.fromkeys(self.S.COLS, ""), snapshot_date="2026-10-01", court_name="Зразковий суд", case_number=n, case_proc="1-кп/1", type="на провадження", registration_date="01.02.2024",
                     judge=f"головуючий суддя: {j}", judges=f"суддя-доповідач: {j}", stage_date="05.03.2024", stage_name="Призначено до судового розгляду", k=ks.kliuch(n)) for n, j in rr]
        kol = self.S.COLS + ["k"]
        con.execute("CREATE TABLE t (" + ", ".join(c + " VARCHAR" for c in kol) + ")")
        con.executemany("INSERT INTO t VALUES (" + ",".join("?" * len(kol)) + ")", [[r[c] for c in kol] for r in rows])
        self.shard = os.path.join(self.t, "s.parquet")
        con.execute(f"COPY t TO '{self.shard}' (FORMAT parquet)")
        self.mis = os.path.join(self.t, "m.parquet")
        cols = "provadzhen_z_rukhom rozpodileno pryznachen rozghlianuto bez_rukhu povernuto".split()
        con.execute(f"COPY (SELECT 'Зразковий суд' court_name, s suddia, '2026-01' ym, " + ", ".join("1 " + c for c in cols) + f" FROM (VALUES ('Вигаданко С.В.'), ('Вигаданко І.В.'), ('*')) v(s)) TO '{self.mis}' (FORMAT parquet)")
        self.inter = os.path.join(self.t, "i.parquet")
        con.execute("COPY (SELECT 'Зразковий суд' court_name, 'Вигаданко С.В.' suddia, 'x' \"type\", 9 intervaliv, 1 med_interval, 1 p90_interval, 9 rozghl_n, 1 med_dniv_reiestr_rozghl) "
                    f"TO '{self.inter}' (FORMAT parquet)")

    def pusk(self, *argv):
        S = self.S
        get = lambda n, a: self.mis if "misiats" in n else self.inter if "intervaly" in n else self.shard
        with mock.patch.object(S, "get", get), mock.patch.object(S, "all_shards", lambda a: [self.shard]), mock.patch.object(S, "khvist_files", lambda a: ("2026-11-30", [])), \
                mock.patch.object(S, "find_repo", lambda a: None), mock.patch.object(S, "mezhi_zapusku", lambda a: None), \
                mock.patch.object(S, "meta", lambda a: {"do": "2026-11-30", "misiats_do": "2026-11", "intervaly_do": "2026-11-30"}):
            return zapusk(S.main, ["stan_poshuk.py", *argv])

    def test_sprava(self):
        etalon = self.pusk("sprava", "000/1/24-к")[0]
        self.assertIn("справа 000/1/24-к", etalon)
        for z in SPRAVA:
            if "–" not in z:                                        # нестандартне тире додає власне попередження
                self.assertEqual(self.pusk("sprava", z)[0], etalon, z)
        self.assertIn("двома цифрами", self.pusk("sprava", "000/1/2024-к")[0])
        self.assertIn("один номер", self.pusk("sprava", "000/1/24;000/2/24")[1])

    @unittest.skipIf(importlib.util.find_spec("pandas") is None, "немає pandas")
    def test_suddia(self):
        for cmd in (("suddia",), ("spysok", "--suddia")):
            for z in SUDDIA:
                t, kod = self.pusk(*cmd, z)
                self.assertIsNone(kod, t)
                self.assertIn("суддя Вигаданко С.В." if cmd[0] == "suddia" else "000/1/24-к", t, (cmd, z))
                self.assertNotIn("Вигаданко І.В." if cmd[0] == "suddia" else "000/2/24-ц", t, (cmd, z))
        self.assertIn("Проваджень: 0", self.pusk("spysok", "--suddia", "Вигаданко О.О.")[0])

    @unittest.skipIf(importlib.util.find_spec("pandas") is None, "немає pandas")
    def test_stalyi_poriadok(self):
        """1.16.1: та сама видача незалежно від порядку записів у файлі; суддя — за найпізнішою стадією."""
        riad = [dict(dict.fromkeys(self.S.COLS, ""), snapshot_date="2026-10-01", court_name="Зразковий суд", case_number=f"000/{i}/24", case_proc="1-кп/1",
                     type="на провадження", registration_date="01.02.2024", judge=f"головуючий суддя: {j}", stage_date=d, stage_name="Призначено до судового розгляду", k=f"000/{i}/24")
                for i in range(1, 60) for j, d in (("Перший П.П.", "05.03.2024"), ("Другий Д.Д.", "06.03.2024"))]
        kol = self.S.COLS + ["k"]
        vydachi = []
        for poriadok in (riad, riad[::-1], riad[1::2] + riad[::2]):
            con = V.duckdb.connect()
            con.execute("CREATE TABLE t (" + ", ".join(c + " VARCHAR" for c in kol) + ")")
            con.executemany("INSERT INTO t VALUES (" + ",".join("?" * len(kol)) + ")", [[r[c] for c in kol] for r in poriadok])
            con.execute(f"COPY t TO '{self.shard}' (FORMAT parquet)")
            vydachi.append(self.pusk("spysok", "--sud", "Зразков", "--max", "10")[0])
        self.assertEqual(len(set(vydachi)), 1, vydachi[:2])
        self.assertIn("Проваджень: 59", vydachi[0])
        self.assertNotIn("Перший", vydachi[0])
        self.assertIn("не знайдено", self.pusk("suddia", "Вигаданко О.О.")[0])


class Kartka(W.TestKartka if hasattr(W, "TestKartka") else unittest.TestCase):
    def test_nomer_i_nul(self):
        if not hasattr(self, "kartka_z"):
            self.skipTest("немає помічника")
        kod = ("import json,sys\no=sys.argv[sys.argv.index('--out')+1]\njson.dump({'dokumentiv':%d,'poperedzhennia':['увага з вибірки']},open(o+'.pidsumok.json','w'))\n"
               "print('ARG', '|'.join(sys.argv[1:]))\nprint('УВАГА: з потоку помилок', file=sys.stderr)")
        for n, ye in ((0, True), (5, False)):
            self.skrypt("edrsr_vybirka.py", kod % n)
            r, verkh, k = self.kartka_z("✓ ПІБ", "Приклад Ірина Іванівна", "Зразковий районний суд", kliuchi=("--edrsr", "--sprava", "справа № 000/1/24-к"))
            self.assertIn("|--case|000/1/24-к|", k["ЄДРСР"])
            self.assertIn("sprava|000/1/24-к|", k["рух справи"])
            self.assertIn(f"Документів у справі № 000/1/24-к: {n}", k["ЄДРСР"])
            self.assertEqual("документів не знайдено" in verkh, ye)
            self.assertIn("увага з вибірки", verkh)
            self.assertIn("УВАГА: з потоку помилок", verkh)
        with self.assertRaises(SystemExit):
            self.kartka_z("✓ ПІБ", "Приклад Ірина Іванівна", "Зразковий районний суд", kliuchi=("--sprava", "000/1/24, 000/2/24"))


for _n in [n for n in dir(Kartka) if n.startswith("test_") and n != "test_nomer_i_nul"]:
    setattr(Kartka, _n, None)


class Praktyka(unittest.TestCase):
    def pusk(self, *argv):
        with tempfile.TemporaryDirectory() as t:
            reg = os.path.join(t, "r.csv")
            with open(reg, "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow("org number date about result qual_106 folder id title topics".split())
                w.writerow(["3дп", "1/3дп/15-26", "01.02.2026", "Вигаданко", "", "п. 4; п. 1 «а»", "рішення_3дп", "abc", "a.docx", "T02 T05"])
            r = subprocess.run([sys.executable, "-I", os.path.join(KOREN, "praktyka_poshuk.py"), "слово", "--reg", reg, "--offset", "5", *argv], capture_output=True, text=True, cwd=t)
            return r.returncode, r.stdout + r.stderr

    def test_filtry(self):
        for a in (("--qual", "п. 4"), ("--qual", "п.4"), ("--qual", "пункт 4"), ("--qual", "п.1а"), ("--qual", "п. 1 «а»"), ("--topic", "T02"), ("--topic", "т02"), ("--folder", "3ДП")):
            k, t = self.pusk(*a)
            self.assertEqual(k, 0, t)
            self.assertIn("після фільтрів 1", t, a)
        for a, slovo in ((("--qual", "п. 7"), "п. 4"), (("--topic", "T99"), "T05"), (("--folder", "4дп"), "рішення_3дп"), (("--from", "2027"), "2026")):
            k, t = self.pusk(*a)
            self.assertEqual(k, 1, a)
            self.assertIn(slovo, t, a)

    def test_vyraz(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(KOREN, "praktyka_poshuk.py"), "(слово"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)


class Statystyka(unittest.TestCase):
    def pusk(self, skrypt, *argv):
        r = subprocess.run([sys.executable, "-I", os.path.join(KOREN, skrypt), *argv], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_povidomlennia(self):
        k, t = self.pusk("statystyka_sud.py", "Печерський", "--rik", "1999")
        self.assertIn("Суд знайдено", t)
        self.assertIn("2025", t)
        self.assertIn("Суд не знайдено", self.pusk("statystyka_sud.py", "Неіснуючий")[1])

    def test_abzats_za_zvodom(self):
        t = self.pusk("statystyka_sud.py", "Печерський", "--rik", "2025")[1].split("Чернетка абзацу")[1].split("\n", 1)[1]
        self.assertNotRegex(t, r"—|\bм\. ")
        import navantazhennia_poshuk as N
        self.assertEqual([N.fmt(x) for x in (561, 2562, 9999.4, 9999.6, 12345)], ["561", "2562", "9999", "10 000", "12 345"])
        t = self.pusk("navantazhennia_poshuk.py", "Печерський районний суд міста Києва", "--data", "14.07.2026")[1]
        abz = [r for r in t.splitlines() if r.startswith("За даними Державної")]
        self.assertTrue(abz)
        for a in abz:
            self.assertNotRegex(a, r"—|(?<!\d )\b\d \d{3}\b")


if __name__ == "__main__":
    unittest.main()
