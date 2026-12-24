"""Регресійні тести за незалежним аудитом ЄДРСР, третя черга (продовження): № 10 (ключ справи версії 2) у скриптах
sdi-tools; № 23 і запис 188 (межі перевірки spisok_poshuk.py) додано нижче окремими класами.

Автор: В'ячеслав Плескач. Запуск: python3 -I -m unittest discover -s tests (потрібен duckdb). Без мережі: покажчик
протоколів — локальний meta.json (PROTOKOLY_META) і файли року в кеші.
Сценарії № 10 (рецензія раунду 2, розд. 2 і 4; рішення власника 20.12.2026):
- номер з іншим тире («–», «—», «−») і номер з «-» — один ключ, той самий у kliuch_spravy.py, edrsr.py (копія
  edrsr_vybirka.py), SQL збирача протоколів і Python читача;
- протоколи розгортають літери-двійники (латинська «b» у запиті — кирилична «в» у покажчику);
- рік покажчика, зібраний з ключем 1, читається за обома ключами (запит із «–» знаходить запис із «-»);
- різні суфікси під одним ключем позначаються (superechlyvi_sufiksy), обрізання двійників — попередження.
На protokoly_poshuk.py 2.2.0, spisok_poshuk.py 1.3.0, stan_poshuk.py 1.12.0 (без kliuch_spravy.py) тести не
проходять, на 2.3.0 / 1.4.0 / 1.13.0 — проходять.
Сценарії № 23 (рецензія раунду 2, розд. 4): одна формула date_any — протокол з порожніми distribution_start і
entry_date та заповненою doc_create_date знаходиться фільтром за датою і в покажчику за судом, і у файлі учасників
(--storona); конфлікти версій рахуються за сирими днями до зведення, у покажчику лишається пізніша версія, роки без
обліку — «не перевірено». На protokoly_poshuk.py 2.2.0 і protokoly_indeks.py 1.4 не проходять, на 2.3.0 / 1.5 — проходять.
Запис 188 (spisok_poshuk.py): блок «МЕЖІ ПЕРЕВІРКИ» і <out>.pidsumok.json — пропущені щоденні файли архіву, дні після
останнього файла, період до вихідного знімка. На 1.3.0 не проходить, на 1.4.0 — проходить.
"""
import contextlib
import csv
import hashlib
import importlib
import io
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)

try:
    import duckdb
except ImportError:            # pragma: no cover
    duckdb = None

TYRE = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe58\ufe63\uff0d"


def zapusk(fn, argv):
    out, err, kod = io.StringIO(), io.StringIO(), None
    with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            fn()
        except SystemExit as e:
            kod = e.code
    return out.getvalue(), err.getvalue(), kod


class Kliuch10(unittest.TestCase):
    def test_tyre_i_rivnist_z_edrsr(self):
        import kliuch_spravy as ks
        spec = importlib.util.spec_from_file_location("edrsr_vybirka", os.path.join(KORIN, "edrsr_vybirka.py"))
        E = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(E)
        nomery = ["123/1/24-к"] + [f"123/1/24{t}к" for t in TYRE] + ["123/1/24 – к", "123/1/24\u00ad-ц", "10/б-711",
                                                                       "757/99999/24-К", "990SСGС/1/24"]
        for n in nomery[:12]:
            self.assertEqual(ks.kliuch(n), "123/1/24", n)
        for n in nomery:
            self.assertEqual(ks.kliuch(n), E.case_key(n), n)
        self.assertEqual(ks.KLIUCH_VERSIIA, E.KLIUCH_VERSIIA)
        if duckdb is None:   # без duckdb — перевірено лише Python; рівність SQL = Python пропущено (з 20.12.2026, № 219)
            self.skipTest("немає duckdb — рівність SQL і Python не перевірено")
        con = duckdb.connect()
        for n in nomery:
            self.assertEqual(con.execute(f"SELECT {ks.sql('?')}", [n]).fetchone()[0], ks.kliuch(n), n)
            self.assertEqual(con.execute(f"SELECT {E.case_key_sql('?')}", [n]).fetchone()[0], ks.kliuch(n), n)

    def test_sufiksy_i_dviinyky(self):
        import kliuch_spravy as ks
        self.assertEqual(ks.superechlyvi_sufiksy(["123/1/24-к", "123/1/24–ц", "757/2/25-к", "757/2/25"]),
                         {"123/1/24": ["123/1/24-к", "123/1/24–ц"]})
        kl, uv = ks.kliuchi("990SCGC/AAAA/MMM/24")
        self.assertLessEqual(len(kl), 3)
        self.assertTrue(uv and "можливих" in uv[0])
        kl, uv = ks.kliuchi("b/757/9/26")
        self.assertIn("в/757/9/26", kl)
        self.assertEqual(uv, [])

    def test_spisok_i_ukhvaly_tyre(self):
        import spisok_poshuk
        S = importlib.reload(spisok_poshuk)
        self.assertEqual(S.case_key("757/1/26–к"), S.case_key("757/1/26-к"))
        import protokoly_portal
        P = importlib.reload(protokoly_portal)
        self.assertEqual(P.case_key("757/1/26—к"), P.case_key("757/1/26-к"))


class ProtokolyBaza(unittest.TestCase):
    """Спільна підготовка покажчика протоколів (без власних тестів)."""

    POLIA = ["court_code", "case_number", "proc_number", "doc_form", "protocol_type", "ground", "reporting_judge",
             "judges_field", "uchasnyky", "distribution_start", "entry_date", "doc_create_date", "doc_dbid", "doc_id",
             "excluded_count", "participating_count", "excluded_judges", "zvit_vykliucheni", "zvit_obrano", "day_file"]
    TAG = "ix-2026-20261220-0000"

    def setUp(self):
        import protokoly_poshuk
        self.R = importlib.reload(protokoly_poshuk)
        self.tmp = tempfile.TemporaryDirectory()
        self.kesh = os.path.join(self.tmp.name, "kesh")
        self.d = os.path.join(self.kesh, "ix", self.TAG)
        os.makedirs(self.d)

    def tearDown(self):
        self.tmp.cleanup()

    def pokazhchyk(self, zapysy, kliuch_v1=True, kliuch_versiia=None):
        """Рік 2026: sprava_2026_NN і sud_2026_NN; k — ключем версії 1 (як у покажчиках до 20.12.2026) чи 2."""
        import re
        k1 = lambda s: re.sub(r"-[^/0-9-]{1,4}$", "", re.sub(r"\s+", "", s or "").lower())
        k2 = lambda s: k1(re.sub("[" + TYRE + "]", "-", s or ""))      # без kliuch_spravy — щоб тест ішов і на старому коді
        con = duckdb.connect()
        con.execute("CREATE TABLE r (" + ", ".join(f"{c} VARCHAR" for c in self.POLIA + ["k"]) + ")")
        for i, n in enumerate(zapysy, 1):
            r = dict.fromkeys(self.POLIA, "")
            r.update(court_code="2606", case_number=n, distribution_start=f"2026-12-0{i} 10:00:00", doc_dbid=str(i),
                     doc_id=str(i), reporting_judge="Коваль І.П.", day_file="20261210", protocol_type="Протокол")
            k = k1(n) if kliuch_v1 else k2(n)
            con.execute("INSERT INTO r VALUES (" + ", ".join("?" * (len(self.POLIA) + 1)) + ")",
                        [r[c] for c in self.POLIA] + [k])
        for p in range(16):
            con.execute(f"""COPY (SELECT k, case_number, court_code, doc_dbid, doc_id, day_file FROM r
                            WHERE coalesce(TRY_CAST('0x' || substr(md5(k), 1, 8) AS BIGINT) % 16, 0) = {p})
                            TO '{self.d}/sprava_2026_{p:02d}.parquet' (FORMAT parquet)""")
        con.execute(f"COPY (SELECT * FROM r) TO '{self.d}/sud_2026_{2606 % 64:02d}.parquet' (FORMAT parquet)")
        rik = {"tag": self.TAG, "den_pershyi": "20260101", "den_ostannii": "20261218"}
        if kliuch_versiia:
            rik["kliuch_versiia"] = kliuch_versiia
        meta = {"roky": {"2026": rik}, "den_pershyi": "20260101", "den_ostannii": "20261218", "onovleno": "-"}
        p = os.path.join(self.tmp.name, "meta.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(meta, f)
        return p

    def shukaty(self, meta, case):
        out = os.path.join(self.tmp.name, "rez.tsv")
        with mock.patch.dict(os.environ, {"PROTOKOLY_META": meta}):
            o, e, kod = zapusk(self.R.main, ["protokoly_poshuk.py", "--case", case, "--cache", self.kesh,
                                             "--dzherelo", "indeks", "--out", out])
        self.assertIn(kod, (None, 0), e)
        with open(out, encoding="utf-8") as fh:
            return [r["case_number"] for r in csv.DictReader(fh, delimiter="\t")], e



@unittest.skipIf(duckdb is None, "немає duckdb")
class Protokoly10(ProtokolyBaza):
    """protokoly_poshuk.py --case: тире, двійники, рік покажчика з ключем версії 1."""

    def test_inshe_tyre_u_zapyti_rik_kliucha_1(self):
        m = self.pokazhchyk(["757/5/26-к"])
        rows, e = self.shukaty(m, "757/5/26\u2013к")
        self.assertEqual(rows, ["757/5/26-к"])

    def test_inshe_tyre_u_pokazhchyku_rik_kliucha_2(self):
        m = self.pokazhchyk(["757/6/26\u2014к"], kliuch_v1=False, kliuch_versiia=2)
        rows, e = self.shukaty(m, "757/6/26-к")
        self.assertEqual(rows, ["757/6/26\u2014к"])

    def test_dviinyky(self):
        m = self.pokazhchyk(["в/757/9/26"], kliuch_v1=False, kliuch_versiia=2)
        rows, e = self.shukaty(m, "b/757/9/26")
        self.assertEqual(rows, ["в/757/9/26"])


@unittest.skipIf(duckdb is None, "немає duckdb")
class Protokoly23(ProtokolyBaza):
    def pokazhchyk23(self, z_konfliktamy):
        con = duckdb.connect()
        kol = self.POLIA + ["k", "uchasnyky_"]
        r = dict.fromkeys(self.POLIA, "")
        r.update(court_code="2606", case_number="757/7/26-к", doc_create_date="2026-12-05 09:00:00", doc_dbid="7",
                 doc_id="7", reporting_judge="Коваль І.П.", day_file="20261210", uchasnyky="Петренко Іван Іванович",
                 protocol_type="Протокол")
        con.execute("CREATE TABLE r (" + ", ".join(f"{c} VARCHAR" for c in self.POLIA + ["k"]) + ")")
        con.execute("INSERT INTO r VALUES (" + ", ".join("?" * (len(self.POLIA) + 1)) + ")",
                    [r[c] for c in self.POLIA] + ["757/7/26"])
        for p in range(16):
            con.execute(f"COPY (SELECT k, case_number, court_code, doc_dbid, doc_id, day_file FROM r WHERE "
                        f"coalesce(TRY_CAST('0x' || substr(md5(k), 1, 8) AS BIGINT) % 16, 0) = {p}) "
                        f"TO '{self.d}/sprava_2026_{p:02d}.parquet' (FORMAT parquet)")
        con.execute(f"COPY (SELECT * FROM r) TO '{self.d}/sud_2026_{2606 % 64:02d}.parquet' (FORMAT parquet)")
        con.execute(f"COPY (SELECT doc_dbid, doc_id, day_file, court_code, case_number, k, protocol_type, distribution_start, "
                    f"entry_date, doc_create_date, reporting_judge, uchasnyky FROM r) TO '{self.d}/storony_2026.parquet' (FORMAT parquet)")
        rik = {"tag": self.TAG, "den_pershyi": "20260101", "den_ostannii": "20261218", "kliuch_versiia": 2}
        if z_konfliktamy:
            rik["konflikty_versii"] = {"protokoliv_z_kilkoma_publikatsiiamy": 0, "z_riznym_vmistom": 0}
        p = os.path.join(self.tmp.name, "meta.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"roky": {"2026": rik}, "den_pershyi": "20260101", "den_ostannii": "20261218", "onovleno": "-"}, f)
        return p

    def zapyt(self, meta, *argv):
        out = os.path.join(self.tmp.name, "rez.tsv")
        if os.path.exists(out):
            os.remove(out)
        with mock.patch.dict(os.environ, {"PROTOKOLY_META": meta}):
            o, e, kod = zapusk(self.R.main, ["protokoly_poshuk.py", *argv, "--cache", self.kesh, "--dzherelo", "indeks",
                                             "--out", out])
        self.assertIn(kod, (None, 0), e)
        with open(out, encoding="utf-8") as fh:
            return list(csv.DictReader(fh, delimiter="\t")), e

    def test_date_any_odna_formula(self):
        m = self.pokazhchyk23(True)
        for argv in (["--court", "2606"], ["--storona", "Петренко Іван"]):
            rows, e = self.zapyt(m, *argv, "--from", "2026-12-01", "--to", "2026-12-10")
            self.assertEqual([r["case_number"] for r in rows], ["757/7/26-к"], argv)
            self.assertTrue(rows[0]["date_any"].startswith("2026-12-05"), argv)

    def test_konflikty_ne_perevireno(self):
        m = self.pokazhchyk23(False)
        rows, e = self.zapyt(m, "--court", "2606")
        p = json.load(open(os.path.join(self.tmp.name, "rez.tsv.pidsumok.json"), encoding="utf-8"))
        self.assertTrue(any("конфлікти версій" in x for x in json.dumps(p, ensure_ascii=False).split("\"")))


@unittest.skipIf(duckdb is None, "немає duckdb")
class ProtokolyIndeks23(unittest.TestCase):
    """protokoly_indeks.py rik: пізніша версія протоколу, облік конфліктів до зведення."""

    def test_piznisha_versiia_i_konflikty(self):
        import protokoly_indeks as PI
        PI = importlib.reload(PI)
        with tempfile.TemporaryDirectory() as t:
            dni, out = os.path.join(t, "dni"), os.path.join(t, "out")
            os.makedirs(dni)
            con = duckdb.connect()
            F = PI.P.F
            def den(d, zapysy):
                con.execute("CREATE OR REPLACE TABLE x (" + ", ".join(f"{c} VARCHAR" for c in F) + ")")
                for z in zapysy:
                    r = dict.fromkeys(F, "")
                    r.update(day_file=d, dzherelo="dsa", court_code="2606", **z)
                    con.execute("INSERT INTO x VALUES (" + ", ".join("?" * len(F)) + ")", [r[c] for c in F])
                con.execute(f"COPY x TO '{dni}/den_{d}.parquet' (FORMAT parquet)")
            den("20260105", [dict(doc_dbid="1", doc_id="1", case_number="757/1/26", reporting_judge="Коваль А.А."),
                             dict(doc_dbid="2", doc_id="2", case_number="757/2/26", reporting_judge="Бондар Б.Б.")])
            den("20260210", [dict(doc_dbid="1", doc_id="1", case_number="757/1/26", reporting_judge="Шевчук В.В."),
                             dict(doc_dbid="2", doc_id="2", case_number="757/2/26", reporting_judge="Бондар Б.Б.")])
            PI.cmd_rik(types.SimpleNamespace(rik=2026, dni=dni, out=out, ranishi=None, memory="1GB"))
            r = dict(con.execute(f"SELECT doc_id, reporting_judge FROM read_parquet('{out}/sud_2026_*.parquet')").fetchall())
            self.assertEqual(r, {"1": "Шевчук В.В.", "2": "Бондар Б.Б."})
            ch = json.load(open(os.path.join(out, "chastyna_2026.json"), encoding="utf-8"))
            self.assertEqual(ch["konflikty_versii"]["protokoliv_z_kilkoma_publikatsiiamy"], 2)
            self.assertEqual(ch["konflikty_versii"]["z_riznym_vmistom"], 1)
            self.assertEqual(ch["kliuch_versiia"], 2)
            st = con.execute(f"SELECT * FROM read_parquet('{out}/storony_2026.parquet') LIMIT 0").description
            self.assertIn("doc_create_date", [c[0] for c in st])


class SpisokMezhi188(unittest.TestCase):
    def test_mezhi_perevirky(self):
        import lzma
        import spisok_poshuk
        S = importlib.reload(spisok_poshuk)
        kol = ["snapshot_date", "change"] + S.POLIA
        with tempfile.TemporaryDirectory() as t:
            for imia, den in (("2026-10-31_baseline.tsv.xz", "2026-10-31"), ("2026-11-01.tsv.xz", "2026-11-01"),
                              ("2026-11-04.tsv.xz", "2026-11-04")):
                p = os.path.join(t, "data", "2026", imia[5:7], imia)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with lzma.open(p, "wt", encoding="utf-8", newline="") as fh:
                    w = csv.writer(fh, delimiter="\t", lineterminator="\n")
                    w.writerow(kol)
                    w.writerow([den, "нове" if den != "2026-10-31" else "вихідний_знімок", "10.11.2026 09:00",
                                "Монін І.В.", f"753/{den[-2:]}/26", "Суд", "", "", "Опис"])
            out = os.path.join(t, "r.tsv")
            o, e, kod = zapusk(S.main, ["spisok_poshuk.py", "--repo", t, "--court", "Суд", "--out", out])
            self.assertIn(kod, (None, 0), e)
            self.assertIn("МЕЖІ ПЕРЕВІРКИ", o + e)
            m = json.load(open(out + ".pidsumok.json", encoding="utf-8"))["mezhi_perevirky"]
            ne = " ".join(m["ne_pidtverdzheno"])
            self.assertIn("2026-11-02", ne)                                     # пропущені дні архіву
            self.assertIn("після 2026-11-04", ne)
            self.assertIn("до 2026-10-31", ne)
            self.assertFalse(m["povna"])
            self.assertEqual(m["zapytano"]["sud"], "Суд")


if __name__ == "__main__":
    unittest.main()
