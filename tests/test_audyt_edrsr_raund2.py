"""Регресійні тести за незалежним аудитом ЄДРСР (раунд 1, 20.12.2026), друга черга: № 1, 2, 3, 8, 21.

Автор: В'ячеслав Плескач. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію; потрібні pandas, duckdb).
Кожен тест відтворює сценарій аудитора. На ukhvaly_stan_sprav.py 1.1, spisok_poshuk.py 1.2, protokoly_poshuk.py 2.0 і
stan_poshuk.py 1.10 вони не проходять, на 1.2.0 / 1.3.0 / 2.1.0 / 1.11.0 — проходять (матриця «до / після» для
наступної рецензії). Без мережі: фікстури — у тимчасових теках.
"""
import contextlib
import csv
import importlib
import io
import json
import lzma
import os
import sys
import tempfile
import unittest
from unittest import mock

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)

try:
    import pandas as pd
except ImportError:            # pragma: no cover
    pd = None
try:
    import duckdb
except ImportError:            # pragma: no cover
    duckdb = None


def vykonaty(fn, argv):
    out = io.StringIO()
    with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out), \
            contextlib.redirect_stderr(io.StringIO()):
        fn()
    return out.getvalue()


# ------------------------------------------------------------------------------------------------ № 1
@unittest.skipIf(pd is None, "немає pandas")
class Audyt01StanSprav(unittest.TestCase):
    """№ 1: відсікання за END і пізніший акт іншого судді (ukhvaly_stan_sprav.py cases)."""

    SUDDIA = "Вигадько С. В."

    def setUp(self):
        import ukhvaly_stan_sprav
        self.U = ukhvaly_stan_sprav
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def zapusk(self, inshi, end="2025-01-31", protokoly=None):
        t = self.tmp.name
        k = pd.DataFrame([dict(doc_id="1", court_code="2606", cause_num="757/1/25", adjudication_date="2025-01-01", kind="OPEN",
                               judgment_form="Ухвала", category_name="Цивільні", judge=self.SUDDIA)])
        allc = pd.DataFrame([dict(judge=self.SUDDIA, cause_num="757/1/25", adjudication_date="2025-01-01")]
                            + [dict(judge=j, cause_num="757/1/25", adjudication_date=d) for j, d in inshi])
        # ukhvaly_stan_sprav.py 1.4.0 (аудит № 30): обмін — TSV, не pickle
        k.to_csv(os.path.join(t, "k.tsv"), sep="\t", index=False); allc.to_csv(os.path.join(t, "a.tsv"), sep="\t", index=False)
        argv = [os.path.join(t, "k.tsv"), os.path.join(t, "a.tsv"), self.SUDDIA, os.path.join(t, "c.tsv"), end]
        if protokoly:
            p = os.path.join(t, "pr.tsv")
            with open(p, "w", encoding="utf-8", newline="") as fh:
                w = csv.writer(fh, delimiter="\t")
                w.writerow(["date_any", "case_number", "reporting_judge", "protocol_type",
                            "court_code", "proc_number", "distribution_start", "zvireno_doc_id"])
                w.writerows([*row, "2606", "2/757/1/25", row[0], "1"] for row in protokoly)
            argv += ["--protokoly", p]
        with contextlib.redirect_stdout(io.StringIO()):
            self.U.run_cases(argv)
        return pd.read_csv(os.path.join(t, "c.tsv"), sep="\t").iloc[0]

    def test_akt_pislia_end_ne_zminiuie_stanu(self):
        # сценарій аудитора: відкриття 01.01.2025, документ іншого судді 01.03, стан на 31.01
        r = self.zapusk([("Петренко О. І.", "2025-03-01")])
        self.assertFalse(bool(r.left))
        self.assertTrue(bool(r.pending))

    def test_akt_do_end_bez_protokolu_ne_pidtverdzhuie_peredachi(self):
        r = self.zapusk([("Петренко О. І.", "2025-01-20")])
        self.assertFalse(bool(r.left))
        self.assertFalse(bool(r.pending))
        self.assertEqual(r.stan, "не встановлено")
        self.assertIn("2025-01-20", r.pidstava)

    def test_peredacha_za_protokolom(self):
        r = self.zapusk([("Петренко О. І.", "2025-01-20")],
                        protokoly=[["2025-01-15 10:00:00", "757/1/25-ц", "Петренко О.І.", "повторного автоматизованого розподілу"],
                                   ["2025-02-15 10:00:00", "757/1/25", "Іваненко А.А.", "повторного"]])
        self.assertTrue(bool(r.left))
        self.assertEqual(r.stan, "передана")
        self.assertIn("2025-01-15", r.pidstava)
        self.assertEqual(str(r.zriz)[:10], "2025-01-31")

    def test_toi_samyi_suddia_v_inshomu_zapysi(self):
        r = self.zapusk([("Вигадько Сергій Володимирович", "2025-01-20")])
        self.assertTrue(bool(r.pending))
        self.assertEqual(r.stan, "незавершена")


# ------------------------------------------------------------------------------------------------ № 2, 3
KOL = ["snapshot_date", "change", "date", "judges", "case", "court_name", "court_room", "case_involved", "case_description"]
SUD = "Дарницький районний суд міста Києва"


def ryadok(den, zmina, data, sprava, suddia="Монін І.В.", uch=""):
    return [den, zmina, data, f"Головуючий суддя: {suddia}", sprava, SUD, "", uch, "Опис"]


def zapysaty(teka, imia, rows):
    shliakh = os.path.join(teka, "data", imia[:4], imia[5:7], imia)
    os.makedirs(os.path.dirname(shliakh), exist_ok=True)
    with lzma.open(shliakh, "wt", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(KOL)
        w.writerows(rows)


class Audyt02_03Spysok(unittest.TestCase):
    def setUp(self):
        import spisok_poshuk
        self.S = spisok_poshuk
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def zapusk(self, *args):
        out = os.path.join(self.tmp.name, "rez.tsv")
        vykonaty(self.S.main, ["spisok_poshuk.py", "--repo", self.tmp.name, "--out", out, *args])
        with open(out, encoding="utf-8") as fh:
            return list(csv.DictReader(fh, delimiter="\t"))

    def arkhiv_zamina(self):
        # сценарій аудитора: запис з'явився з суддею А, замінено на Б, зник із Б
        t = self.tmp.name
        zapysaty(t, "2026-10-31_baseline.tsv.xz", [ryadok("2026-10-31", "вихідний_знімок", "05.12.2026 10:00", "753/1/26", "Арсенюк А.А.")])
        zapysaty(t, "2026-11-10.tsv.xz", [ryadok("2026-11-10", "змінене", "05.12.2026 10:00", "753/1/26", "Бойко Б.Б."),
                                          ryadok("2026-11-10", "змінене_було", "05.12.2026 10:00", "753/1/26", "Арсенюк А.А.")])
        zapysaty(t, "2026-11-20.tsv.xz", [ryadok("2026-11-20", "зникле", "05.12.2026 10:00", "753/1/26", "Бойко Б.Б.")])

    def test_02_zaminenyi_suddia_ne_v_hrafiku(self):
        self.arkhiv_zamina()
        self.assertEqual(self.zapusk("--judge", "Арсенюк"), [])          # остання версія — суддя Б

    def test_02_mynuli_z_istoriieiu(self):
        self.arkhiv_zamina()
        rows = self.zapusk("--judge", "Арсенюк", "--mynuli")
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual(r["zbig"], "лише попередня версія")
        self.assertEqual((r["zmin"], r["znyklo"]), ("1", "2026-11-20"))
        self.assertIn("2026-10-31–2026-11-10: Головуючий суддя: Арсенюк", r["versii"])
        self.assertIn("2026-11-10–2026-11-20: Головуючий суддя: Бойко", r["versii"])

    def test_02_novyi_suddia_z_povnoiu_istoriieiu(self):
        self.arkhiv_zamina()
        r = self.zapusk("--judge", "Бойко")[0]
        self.assertEqual(r["poiava"], "2026-10-31")                       # запис існував до заміни судді
        self.assertEqual((r["zmin"], r["znyklo"], r["zbig"]), ("1", "2026-11-20", "остання версія"))

    def test_03_bez_spilnoho_znimka(self):
        # сценарій аудитора: перший запис зник 03.12, другий з'явився 04.12; обидва на 05.12 о 10:00
        t = self.tmp.name
        zapysaty(t, "2026-10-31_baseline.tsv.xz", [ryadok("2026-10-31", "вихідний_знімок", "05.12.2026 10:00", "753/1/26")])
        zapysaty(t, "2026-12-03.tsv.xz", [ryadok("2026-12-03", "зникле", "05.12.2026 10:00", "753/1/26")])
        zapysaty(t, "2026-12-04.tsv.xz", [ryadok("2026-12-04", "нове", "05.12.2026 10:00", "753/2/26")])
        r = self.zapusk("--case", "753/1/26", "--peretyny")[0]
        self.assertEqual(r["peretyny"], "")
        self.assertIn("753/2/26", r["peretyny_bez_spilnoho_znimka"])

    def test_03_uchasnyky_toho_samoho_dnia(self):
        # спільний учасник є лише в записі справи іншого дня — це не спільні учасники засідання 05.12
        t = self.tmp.name
        zapysaty(t, "2026-10-31_baseline.tsv.xz", [
            ryadok("2026-10-31", "вихідний_знімок", "05.12.2026 10:00", "753/1/26", uch="Позивач: Іванов Іван"),
            ryadok("2026-10-31", "вихідний_знімок", "10.12.2026 10:00", "753/1/26", uch="Позивач: Сидоренко Ганна"),
            ryadok("2026-10-31", "вихідний_знімок", "05.12.2026 10:00", "753/2/26", uch="Відповідач: Сидоренко Ганна"),
        ])
        r = {x["date"]: x for x in self.zapusk("--case", "753/1/26", "--peretyny")}["05.12.2026 10:00"]
        self.assertEqual(r["peretyny"], "753/2/26 (10:00)")
        self.assertEqual(r["peretyny_bez_spilnykh"], "1")


# ------------------------------------------------------------------------------------------------ № 8
@unittest.skipIf(duckdb is None, "немає duckdb")
class Audyt08Uchasnyk(unittest.TestCase):
    """№ 8: --uchasnyk за повним ПІБ не спрацьовує за самим прізвищем; --storona — слова в одному учаснику."""

    POLIA = ["court_code", "case_number", "proc_number", "doc_form", "protocol_type", "ground", "reporting_judge",
             "excluded_count", "participating_count", "judges_field", "excluded_judges", "zvit_vykliucheni", "zvit_obrano",
             "uchasnyky", "distribution_start", "entry_date", "doc_create_date", "doc_dbid", "doc_id"]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        meta = {"roky": {"2026": {"tag": "p-2026"}}, "den_pershyi": "20260101", "den_ostannii": "20261218", "onovleno": "-"}
        with open(os.path.join(t, "meta.json"), "w", encoding="utf-8") as fh:
            json.dump(meta, fh)
        ryadky = [
            ("1", "Головуючий суддя: Коваль О.П., суддя-учасник колегії: Петренко В.В., суддя-доповідач: Петренко В.В.",
             "Позивач: Коваль Олена; Відповідач: Петренко Іван"),
            ("2", "Головуючий суддя: Іваненко А.А., суддя-учасник колегії: Коваль І.П., суддя-доповідач: Іваненко А.А.",
             "Позивач: Коваль Іван"),
            ("3", "Головуючий суддя (суддя-доповідач): Коваль І.П., суддя-учасник колегії: Іваненко А.А.", ""),
            ("4", "Коваль І.П. (склад без ролей)", ""),
        ]
        d = os.path.join(t, "kesh", "ix", "p-2026")
        os.makedirs(d)
        con = duckdb.connect()
        vals = []
        for i, sklad, uch in ryadky:
            r = dict.fromkeys(self.POLIA, "")
            r.update(court_code="2606", case_number=f"757/{i}/26", judges_field=sklad, uchasnyky=uch,
                     distribution_start=f"2026-12-0{i} 10:00:00", doc_dbid=i, doc_id=i, reporting_judge="—")
            vals.append(r)
        con.execute("CREATE TABLE t (" + ", ".join(f"{c} VARCHAR" for c in self.POLIA) + ")")
        con.executemany("INSERT INTO t VALUES (" + ", ".join("?" * len(self.POLIA)) + ")",
                        [[r[c] for c in self.POLIA] for r in vals])
        con.execute(f"COPY t TO '{os.path.join(d, 'sud_2026_46.parquet')}' (FORMAT parquet)")
        con.execute(f"COPY (SELECT court_code, case_number, proc_number, protocol_type, reporting_judge, uchasnyky, "
                    f"distribution_start, entry_date, doc_dbid, doc_id FROM t) TO '{os.path.join(d, 'storony_2026.parquet')}' (FORMAT parquet)")

    def tearDown(self):
        self.tmp.cleanup()

    def zapusk(self, *args):
        import protokoly_poshuk
        importlib.reload(protokoly_poshuk)
        out = os.path.join(self.tmp.name, "rez.tsv")
        with mock.patch.dict(os.environ, {"PROTOKOLY_META": os.path.join(self.tmp.name, "meta.json")}):
            vykonaty(protokoly_poshuk.main, ["protokoly_poshuk.py", "--cache", os.path.join(self.tmp.name, "kesh"),
                                             "--dzherelo", "indeks", "--out", out, *args])
        with open(out, encoding="utf-8") as fh:
            return list(csv.DictReader(fh, delimiter="\t"))

    def test_povnyi_pib_ne_za_prizvyshchem(self):
        rows = self.zapusk("--court", "2606", "--judge", "Коваль Іван Петрович", "--uchasnyk")
        spravy = {r["case_number"]: r.get("uchasnyk_zbig") for r in rows}
        self.assertNotIn("757/1/26", spravy)              # Коваль О.П. — інша особа
        self.assertNotIn("757/3/26", spravy)              # доповідач — не «член колегії, але не доповідач»
        self.assertEqual(spravy.get("757/2/26"), "скорочений")
        self.assertEqual(spravy.get("757/4/26"), "невідомий формат — перевірити")

    def test_storona_v_odnomu_uchasnyku(self):
        rows = {r["case_number"]: r.get("storona_zbig") for r in self.zapusk("--storona", "Коваль Іван")}
        self.assertEqual(rows.get("757/1/26"), "слова в різних учасниках — перевірити")
        self.assertEqual(rows.get("757/2/26"), "в одному учаснику")

    def test_porozhnii_zapyt(self):
        import protokoly_poshuk
        with mock.patch.dict(os.environ, {"PROTOKOLY_META": os.path.join(self.tmp.name, "meta.json")}), \
                self.assertRaises(SystemExit) as cm:
            vykonaty(protokoly_poshuk.main, ["protokoly_poshuk.py", "--judge", "І.", "--uchasnyk", "--court", "2606",
                                             "--cache", os.path.join(self.tmp.name, "kesh"), "--dzherelo", "indeks"])
        self.assertIn("немає прізвища", str(cm.exception.code))


# ------------------------------------------------------------------------------------------------ № 21
@unittest.skipIf(duckdb is None, "немає duckdb")
class Audyt21Stan(unittest.TestCase):
    """№ 21: дати стадій не подаються як можливі проведені засідання; дата стадії й перша поява — окремо."""

    def setUp(self):
        import stan_poshuk
        self.SP = importlib.reload(stan_poshuk)
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        with open(os.path.join(t, "stan_indeks_meta.json"), "w", encoding="utf-8") as fh:
            json.dump({"vid": "2023-01-02", "do": "2026-11-30", "misiats_do": "2026-11", "intervaly_do": "2026-11-30",
                       "khvist_folder": "", "zibrano": "test"}, fh)
        k = self.SP.key("757/1/25")
        zapysy = [
            ("2025-01-10", "Призначено склад суду", "10.01.2025", "Головуючий суддя: Арсенюк А.А."),
            ("2025-01-20", "Відкрито провадження", "15.01.2025", "Головуючий суддя: Арсенюк А.А."),
            ("2025-02-03", "Призначено до судового розгляду", "01.02.2025", "Головуючий суддя: Арсенюк А.А."),
            ("2025-05-05", "Призначено до судового розгляду", "01.05.2025", "Головуючий суддя: Бойко Б.Б."),
            ("2025-06-02", "Призначено до судового розгляду", "01.06.2025", "Головуючий суддя: Бойко Б.Б."),
        ]
        con = duckdb.connect()
        cols = ["k"] + self.SP.COLS
        con.execute("CREATE TABLE t (" + ", ".join(f"{c} VARCHAR" for c in cols) + ")")
        for sn, st, sd, j in zapysy:
            r = dict.fromkeys(cols, "")
            r.update(k=k, snapshot_date=sn, change="змінене", court_name="Печерський районний суд міста Києва",
                     case_number="757/1/25", case_proc="2/757/1/25", type="Цивільне", registration_date="05.01.2025",
                     judge=j, stage_date=sd, stage_name=st)
            con.execute("INSERT INTO t VALUES (" + ", ".join("?" * len(cols)) + ")", [r[c] for c in cols])
        con.execute(f"COPY t TO '{os.path.join(t, f'stan_istoriia_{self.SP.shard(k):02d}.parquet')}' (FORMAT parquet)")

    def tearDown(self):
        self.tmp.cleanup()

    def test_pidsumok_bez_zasidan(self):
        t = self.tmp.name
        out = vykonaty(self.SP.main, ["stan_poshuk.py", "--dir", t, "--kesh", os.path.join(t, "kesh"),
                                      "sprava", "757/1/25", "--bez-repo"])
        self.assertIn("Призначено до судового розгляду", out)
        self.assertNotIn("можуть відповідати проведеним засіданням", out)
        self.assertNotIn("(з 15.01.2025)", out)                      # суддя «з» дати стадії
        self.assertNotIn("відкрито провадження: 15.01.2025", out)    # віха як подія
        self.assertIn("дата стадії 15.01.2025, уперше видно 2025-01-20", out)
        self.assertIn("Арсенюк А.А. — запис зі стадією від 10.01.2025, уперше видно 2025-01-10", out)
        self.assertIn("не перерва в розгляді", out)
        self.assertEqual(out.count("01.02.2025, 01.05.2025, 01.06.2025"), 1)   # один перелік дат записів стадії


if __name__ == "__main__":
    unittest.main()
