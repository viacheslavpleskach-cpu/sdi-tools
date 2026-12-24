"""Аудит ЄДРСР, № 65–66 (21.12.2026) — доповнення до патча аудитора (tests/test_r4_coverage.py) і пошук судді за особою.

Автор: В'ячеслав Плескач.

ukhvaly_stan_sprav.py 1.8.0: <out>.povnyi_perelik.tsv (повний перелік актів для повтору), провадження актів після рішення,
справи поза таблицею видів, група кандидатів слідчого судді — стан і рядок кандидата не змінюються.
protokoly_poshuk.py 2.6.0: --judge порівнює особу, а не рядок («Вигадько С. В.» давало 0 протоколів без попередження).
"""
import contextlib
import io
import json
import os
import tempfile
import unittest

import test_audyt_edrsr_raund2 as R2
import test_audyt_edrsr_raund8 as R8
import protokoly_poshuk as P

pd = R8.pd
SUDDIA = "Вигадько С. В."
POVNYI = "Сергій Володимирович Вигадько"


@unittest.skipIf(pd is None, "немає pandas")
class Povnota(unittest.TestCase):
    def setUp(self):
        import ukhvaly_stan_sprav as U
        self.U = U
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = t.name

    def doc(self, i, kind="OPEN", den="2025-01-10", nomer="2/115/4/25", sprava="115/7/25", judge=SUDDIA):
        return dict(doc_id=str(i), court_code="0115", cause_num=sprava, judge=judge, kind=kind, adjudication_date=den,
                    judgment_form="Рішення" if kind == "DECISION" else "Ухвала", nomer_provadzhennia=nomer, doc_url=f"u{i}")

    def cases(self, vydy, sud=None, prot=None):
        k, a, c, p = [os.path.join(self.t, n + ".tsv") for n in "kacp"]
        pd.DataFrame(vydy).to_csv(k, sep="\t", index=False)
        pd.DataFrame(sud if sud is not None else vydy).drop(columns=["kind", "nomer_provadzhennia"]).to_csv(a, sep="\t", index=False)
        argv = [k, a, SUDDIA, c, "2025-01-31"]
        if prot is not None:
            pd.DataFrame(prot).to_csv(p, sep="\t", index=False)
            argv += ["--protokoly", p]
        self.err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(self.err):
            self.U.run_cases(argv)
        self.perelik = c + ".povnyi_perelik.tsv"
        self.kand = c + ".peredacha_na_zvirku.tsv"
        return pd.read_csv(c, sep="\t", dtype=str, keep_default_na=False).set_index("case")

    def test_povnyi_perelik(self):
        """Бракує рішення: файл має ВСІ акти судді у справах таблиці видів (для texts → uhv), відсутній позначено."""
        v = [self.doc(1), self.doc(5, sprava="115/8/25")]
        r = self.cases(v, v + [self.doc(2, "DECISION", "2025-01-15"), self.doc(3, den="2025-02-05"),
                               self.doc(4, den="2025-01-16", judge="Петренко О. І.")])
        self.assertEqual((r.stan["115/7/25"], r.stan["115/8/25"]), ("не встановлено", "незавершена"))
        f = pd.read_csv(self.perelik, sep="\t", dtype=str, keep_default_na=False)
        self.assertEqual(f[["doc_id", "brakuie"]].values.tolist(), [["1", ""], ["5", ""], ["2", "так"]])
        self.assertIn("doc_url", f.columns)
        self.cases(v)                                   # повні дані — старий файл прибрано
        self.assertFalse(os.path.exists(self.perelik))

    def test_provadzhennia_pislia_rishennia(self):
        b = [self.doc(1), self.doc(2, "DECISION", "2025-01-15")]
        for nomer, ochik in (("6/115/9/25", "інше: 6/115/9/25"), ("2-4/25", "те саме"), ("", "не встановлено"),
                             ("6/115/9/25 ~2/115/4/25", "те саме")):
            with self.subTest(nomer):
                r = self.cases(b + [self.doc(3, "ACCEPT", "2025-01-20", nomer)]).iloc[0]
                self.assertEqual((r.stan, r.pislia_rishennia_doc_id, r.pislia_rishennia_provadzhennia),
                                 ("не встановлено", "3", ochik))
        r = self.cases(b).iloc[0]
        self.assertEqual((r.stan, r.pislia_rishennia_provadzhennia), ("завершена", ""))

    def test_sprava_poza_tablytseiu_vydiv(self):
        v = [self.doc(1)]
        r = self.cases(v, v + [self.doc(9, sprava="115/99/25")])
        self.assertEqual(list(r.index), ["115/7/25"])
        self.assertIn("1 справ цього судді є в таблиці суду, але немає в таблиці видів", self.err.getvalue())

    def prot(self, **zminy):
        r = dict(date_any="2025-01-10", distribution_start="", entry_date="2025-01-10", doc_create_date="2025-01-10 09:00:00",
                 court_code="115", case_number="115/7/25", proc_number="1-кс/115/4/25",
                 protocol_type="автоматизованого визначення слідчого судді", reporting_judge=POVNYI)
        r.update(zminy)
        return r

    def hrupa(self, prot, sud=()):
        v = [self.doc(1, "MOTION", nomer="1-кс/115/4/25")]
        r = self.cases(v, v + list(sud), prot).iloc[0]
        self.assertEqual(r.stan, "не встановлено")      # групування стану не змінює
        return pd.read_csv(self.kand, sep="\t", dtype=str, keep_default_na=False)

    def test_hrupa_slidchoho_suddi(self):
        f = self.hrupa([self.prot()])
        self.assertEqual(len(f), 1)                     # рядок лишається в кандидатах
        self.assertEqual(f.hrupa_zvirky[0], self.U.HRUPA_DEN_AKTA)
        self.assertEqual(f.dzherelo_daty[0], "дата внесення (дата розподілу невідома)")
        self.assertEqual(f.zvireno_doc_id[0], "")

    def test_hrupa_umovy(self):
        """Інший суддя, розбіжність допоміжних дат, інший суд, другий протокол, акт іншого судді — без групи."""
        inshyi = self.prot(date_any="2025-01-20", entry_date="2025-01-20", doc_create_date="2025-01-20",
                           reporting_judge="Олександр Іванович Петренко")
        for nazva, prot, sud in (
                ("інший суддя", [self.prot(reporting_judge="Олександр Іванович Петренко")], ()),
                ("різні дати", [self.prot(doc_create_date="2025-01-11")], ()),
                ("інший суд", [self.prot(court_code="116")], ()),
                ("код 0", [self.prot(court_code="0")], ()),
                ("другий протокол", [self.prot(), inshyi], ()),
                ("акт іншого судді того дня", [self.prot()], [self.doc(7, judge="Петренко О. І.")])):
            with self.subTest(nazva):
                self.assertEqual(set(self.hrupa(prot, sud).hrupa_zvirky), {""})


class SuddiaOsoba(unittest.TestCase):
    """zbig_dopovidacha: хто визначений протоколом і хто лише в складі на час публікації."""
    SKLAD = "Головуючий суддя: {0}, Суддя-доповідач: {0}"

    def test_vyd(self):
        inshyi = "Олександр Іванович Петренко"
        for zapyt in ("Вигадько С. В.", "Вигадько С.В.", "С.В. Вигадько", "Вигадько Сергій Володимирович", POVNYI, "ВИГАДЬКО Сергій Володимирович"):
            with self.subTest(zapyt):
                self.assertEqual(P.zbig_dopovidacha(POVNYI, "", zapyt)[1], "так")
                self.assertEqual(P.zbig_dopovidacha(inshyi, self.SKLAD.format("Вигадько Сергій Володимирович"), zapyt),
                                 (P.LYSHE_SKLAD, "sklad"))
                self.assertEqual(P.zbig_dopovidacha("", self.SKLAD.format("Вигадько Сергій Володимирович"), zapyt)[1], "sklad")
                self.assertEqual(P.zbig_dopovidacha("Іван Петрович Вигадько", "", zapyt)[1], "insha")
        self.assertEqual(P.zbig_dopovidacha(inshyi, "Головуючий суддя: Петренко Олександр Іванович, Суддя-доповідач: "
                                            "Петренко Олександр Іванович, Суддя-учасник колегії: Вигадько Сергій Володимирович",
                                            "Вигадько С. В.")[1], "kolegiia")
        self.assertEqual(P.zbig_dopovidacha(POVNYI, "", "Вигадько"), ("лише прізвище", "так"))
        self.assertEqual(P.zbig_dopovidacha("Вигадько С.", "", "Вигадько С. В."), ("неповний — перевірити", "так"))

    def test_apostrof(self):
        self.assertEqual(P.like_prizvyshcha("Лук’яненко І. О."), "лук_яненко")
        self.assertEqual(P.zbig_dopovidacha("Лукʼяненко Іван Олегович", "", "Лук'яненко І. О.")[1], "так")


@unittest.skipIf(R2.duckdb is None, "немає duckdb")
class SuddiaNaskrizno(R2.Audyt08Uchasnyk):
    test_povnyi_pib_ne_za_prizvyshchem = test_storona_v_odnomu_uchasnyku = test_porozhnii_zapyt = None

    def setUp(self):
        super().setUp()
        f = os.path.join(self.tmp.name, "kesh", "ix", "p-2026", "sud_2026_46.parquet")
        con = R2.duckdb.connect()
        con.execute(f"CREATE TABLE t AS SELECT * FROM read_parquet('{f}')")
        for i, imia in (("1", "Олена Петрівна Коваль"), ("2", "Анатолій Андрійович Іваненко"),
                        ("3", "Іван Петрович Коваль"), ("4", "")):
            con.execute("UPDATE t SET reporting_judge = ? WHERE doc_dbid = ?", [imia, i])
        con.execute("INSERT INTO t SELECT * REPLACE ('5' AS doc_dbid, '5' AS doc_id, '757/5/26' AS case_number, "
                    "'Анатолій Андрійович Іваненко' AS reporting_judge) FROM t WHERE doc_dbid = '3'")
        con.execute(f"COPY t TO '{f}' (FORMAT parquet)")

    def pidsumok(self):
        with open(os.path.join(self.tmp.name, "rez.tsv.pidsumok.json"), encoding="utf-8") as fh:
            return json.load(fh)["poperedzhennia"]

    def judge(self, *a):
        return {r["doc_dbid"]: r["judge_zbig"] for r in self.zapusk("--court", "2606", "--judge", *a)}

    def test_zapys_ne_vplyvaie(self):
        """Той самий суддя в різних записах — той самий результат; на 2.5.1 «Коваль І. П.» — порожньо, без попередження."""
        for z in ("Коваль І. П.", "Коваль І.П.", "Коваль Іван Петрович", "Іван Петрович Коваль"):
            with self.subTest(z):
                self.assertEqual(set(self.judge(z)), {"3"})
                p = " ".join(self.pidsumok())
                self.assertIn("2 протоколів, де суддю названо доповідачем лише в складі", p)
                self.assertIn("1 протоколів, де суддя — лише член колегії", p)

    def test_usi_polia(self):
        self.assertEqual(self.judge("Коваль І. П.", "--usi-polia"),
                         {"3": "скорочений", "4": "невідомий формат складу — перевірити", "5": P.LYSHE_SKLAD})

    def test_nemaie_takoho(self):
        self.assertEqual(self.judge("Коваль А. А."), {})
        self.assertTrue(any("такого доповідача немає" in u and "Іван Петрович Коваль (1)" in u for u in self.pidsumok()))

    def test_lyshe_prizvyshche(self):
        self.assertEqual(self.judge("Коваль"), {"1": "лише прізвище", "3": "лише прізвище"})
        self.assertTrue(any("осіб за ініціалами: 2" in u for u in self.pidsumok()))
