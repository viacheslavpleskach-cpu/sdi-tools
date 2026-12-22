"""protokoly_poshuk.py: видача на штучному покажчику (GitHub) і на запасному (Диск) — повнота за фільтрами, особа, реквізити, межі.

Автор: В'ячеслав Плескач. 22.12.2026 (штучні вади, mutatsii.py). Кожен тест ловить ваду, через яку протокол зник би з видачі без
попередження, суддю чи учасника було б названо хибно або неповний покажчик вважався б повним. Без мережі; особи й номери вигадані.
Клас Dysk273 і тести з «273» у назві на protokoly_poshuk.py 2.7.2 падають: перелік справ різних років на запасному шляху втрачав
старіші, шаблон із % у переліку давав 0, --storona з апострофом знаходила лише одне його написання, номер справи з «_» вимикав фільтр.
"""
import contextlib
import csv
import gzip
import importlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import protokoly_poshuk as P  # noqa: E402

try:
    import duckdb
except ImportError:            # pragma: no cover
    duckdb = None

POLIA = ("k case_number court_code doc_dbid doc_id day_file court_name proc_number doc_form protocol_type ground reporting_judge excluded_count participating_count "
         "judges_field excluded_judges zvit_vykliucheni zvit_obrano uchasnyky distribution_start entry_date doc_create_date").split()
STORONY = "doc_dbid doc_id day_file court_code case_number k proc_number protocol_type distribution_start entry_date doc_create_date reporting_judge uchasnyky".split()
KOVAL = "Головуючий суддя (суддя-доповідач): Коваль Іван Петрович"


def r(i, sprava, sud="2606", rozp="", **k):
    return dict(dict.fromkeys(POLIA, ""), case_number=sprava, k=P.kliuch(sprava), court_code=sud, doc_dbid="1", doc_id=str(i), day_file="20250101", distribution_start=rozp, **k)


R24 = [r(1, "757/1/24-к", rozp="2024-02-01 10:00:00", reporting_judge="Коваль І.П.", judges_field=KOVAL, protocol_type="Автоматизований розподіл", uchasnyky="Позивач: Дем'яненко Іван; Відповідач: Петренко Олена",
         proc_number="1-кс/1", doc_form="Протокол", ground="Підстава", excluded_count="2", participating_count="7", excluded_judges="Сидоренко С.С.", zvit_vykliucheni="Звіт1", zvit_obrano="Звіт2"),
       r(7, "200/7/24", sud="2670", rozp="2024-01-02 10:00:00")]                          # 2670 і 2606 — в одній групі файлів (код % 64)
R25 = [r(2, "757/2/25-ц", rozp="2025-03-31 23:59:00", reporting_judge="Коваль Іван Петрович", judges_field=KOVAL, protocol_type="Повторний розподіл", uchasnyky="Позивач: Дем’яненко Іван"),
       r(3, "757/1/24-к", rozp="2025-04-01 00:00:00", reporting_judge="Коваль О.П.", judges_field="Головуючий суддя (суддя-доповідач): Коваль О.П., суддя-учасник колегії: Коваль І.П.", uchasnyky='Позивач: Дем"яненко Олег; Відповідач: Іваненко Петро'),
       r(4, "115/4/25", sud="115", entry_date="2025-05-05 09:00:00", reporting_judge="Коваль", judges_field="Коваль (без ролей)", uchasnyky="ТОВ «Альфа-Плюс», Демьяненко І.")]
R26 = [r(5, "757/2/25-ц", doc_create_date="2026-01-01 08:00:00", reporting_judge="Іваненко А.А.", judges_field=KOVAL, protocol_type="Повторний розподіл"),
       r(6, "760/6/26-а", sud="2609", reporting_judge="Ковальчук І.П.", judges_field="Головуючий суддя: Ковальчук І.П.", uchasnyky="Мар'яненко Ганна")]
ROKY = {2024: R24, 2025: R25, 2026: R26}
SPRAVNYI = dict(kliuch_versiia=2, kliuch_protokolu="суд + doc_dbid + doc_id", konflikty_versii={"z_riznym_vmistom": 0}, mizhrichni={"status": "перевірено", "konfliktiv": 0})


class Baza(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.P = importlib.reload(P)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = self.tmp.name
        self.kesh, self.out = os.path.join(self.t, "kesh"), os.path.join(self.t, "rez.tsv")

    def pusk(self, *argv, dzherelo="indeks", out=True, env=None):
        """→ (рядки TSV або None, stdout, stderr, код зупинки)."""
        self.P = importlib.reload(P)                                  # межі перевірки накопичуються за один запуск
        for f in (self.out, self.out + ".pidsumok.json"):
            if os.path.exists(f):
                os.remove(f)
        o, e, kod = io.StringIO(), io.StringIO(), None
        a = ["protokoly_poshuk.py", "--cache", self.kesh, "--dzherelo", dzherelo, *(["--out", self.out] if out else []), *argv]
        with mock.patch.dict(os.environ, env or {}), mock.patch.object(sys, "argv", a), contextlib.redirect_stdout(o), contextlib.redirect_stderr(e), \
                (mock.patch.object(self.P, "fetch", self.fetch) if hasattr(self, "fetch") else contextlib.nullcontext()):
            try:
                self.P.main()
            except SystemExit as x:
                kod = x.code
        rows = None
        if os.path.exists(self.out):
            with open(self.out, encoding="utf-8") as f:
                rows = list(csv.DictReader(f, delimiter="\t"))
        return rows, o.getvalue(), e.getvalue(), kod

    def ids(self, *argv, **k):
        rows, _, e, kod = self.pusk(*argv, **k)
        self.assertIsNone(kod, e)
        return [int(x["doc_id"]) for x in rows]

    def mezhi(self):
        with open(self.out + ".pidsumok.json", encoding="utf-8") as f:
            return json.load(f)


@unittest.skipIf(duckdb is None, "немає duckdb")
class Indeks(Baza):
    @classmethod
    def setUpClass(cls):
        cls.spilna = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.spilna.cleanup)
        con = duckdb.connect()
        for y, rr in ROKY.items():
            d = os.path.join(cls.spilna.name, "ix", f"t-{y}")
            os.makedirs(d)
            con.execute("CREATE OR REPLACE TABLE t (" + ", ".join(f"{c} VARCHAR" for c in POLIA) + ")")
            por = os.path.join(d, "porozhnii")
            con.execute(f"COPY t TO '{por}' (FORMAT parquet)")
            for g in range(P.GRUP):
                shutil.copy(por, os.path.join(d, f"sud_{y}_{g:02d}.parquet"))
            for g in range(P.SHARDIV):
                shutil.copy(por, os.path.join(d, f"sprava_{y}_{g:02d}.parquet"))
            con.executemany("INSERT INTO t VALUES (" + ", ".join("?" * len(POLIA)) + ")", [[x[c] for c in POLIA] for x in rr])
            for g in {int(x["court_code"]) % P.GRUP for x in rr}:
                con.execute(f"COPY (SELECT * FROM t WHERE court_code::INT % {P.GRUP} = {g}) TO '{d}/sud_{y}_{g:02d}.parquet' (FORMAT parquet)")
            for g in {P.shard(x["k"]) for x in rr}:
                kk = ",".join(f"'{x['k']}'" for x in rr if P.shard(x["k"]) == g)
                con.execute(f"COPY (SELECT * FROM t WHERE k IN ({kk})) TO '{d}/sprava_{y}_{g:02d}.parquet' (FORMAT parquet)")
            con.execute(f"COPY (SELECT {', '.join(STORONY)} FROM t) TO '{d}/storony_{y}.parquet' (FORMAT parquet)")

    def setUp(self):
        super().setUp()
        self.kesh = self.spilna.name
        self.meta({})

    def meta(self, zminy, **k):
        m = dict({"roky": {str(y): dict(SPRAVNYI, tag=f"t-{y}", **zminy.get(y, {})) for y in ROKY}, "den_pershyi": "20210428", "den_ostannii": "20261218", "onovleno": "2026-12-19"}, **k)
        self.m = os.path.join(self.t, "meta.json")
        with open(self.m, "w", encoding="utf-8") as f:
            json.dump(m, f)

    def pusk(self, *a, **k):
        return super().pusk(*a, **{**k, "env": {"PROTOKOLY_META": self.m}})

    def test_povnota_za_filtramy(self):
        for a, ochik in (
                (("--case", "757/1/24-к"), [1, 3]), (("--case", "757/1/24"), [1, 3]), (("--case", "757/2/25,757/1/24"), [1, 2, 3, 5]), (("--case", "757/%"), [1, 2, 3, 5]), (("--case", "757/1/24, 760/%"), [1, 3, 6]),
                (("--case", "757/2/25", "--court", "2606"), [2, 5]), (("--case", "757/2/25", "--court", "2609"), []), (("--case", "760/%,757/%", "--court", "2609"), [6]),
                (("--court", "2606"), [1, 2, 3, 5]), (("--court", "0115"), [4]), (("--court", "2609, 115"), [4, 6]), (("--type", "повторн"), [2, 5]), (("--type", "повторн", "--court", "2606", "--years", "2025"), [2]),
                (("--from", "2025-03-31", "--to", "31.03.2025"), [2]), (("--from", "2025-04-01", "--court", "2606"), [3, 5]), (("--court", "2606", "--to", "2025-03-31"), [1, 2]), (("--from", "01.01.2026"), [5]),
                (("--court", "2606", "--years", "2024-2025"), [1, 2, 3]), (("--court", "2606", "--years", "2025-2025"), [2, 3]), (("--court", "2606", "--years", "2026"), [5])):
            with self.subTest(a):
                self.assertEqual(self.ids(*a), ochik)
        self.assertEqual([x["date_any"][:10] for x in self.pusk("--case", "757/%,115/%,760/%")[0]], ["2024-02-01", "2025-03-31", "2025-04-01", "2025-05-05", "2026-01-01", ""])      # одна формула дати

    def test_roky_spravy(self):
        """Файли років до року справи не читаються; для переліку й шаблону межі року немає."""
        for a, ochik in ((("757/2/25",), "2025, 2026"), (("757/1/24",), "2024, 2025, 2026"), (("757/2/25,757/1/24",), "2024, 2025, 2026"), (("757/%/25",), "2024, 2025, 2026"), (("757/1/99",), "2024, 2025, 2026"), (("757/1/26",), "2026")):
            with self.subTest(a):
                self.pusk("--case", *a)
                self.assertTrue(any(f"роки файлів: {ochik};" in x for x in self.mezhi()["mezhi_perevirky"]["pereviriano"]))
        self.assertIn("немає років", str(self.pusk("--case", "757/2/25", "--years", "2024")[3]))

    def test_suddia(self):
        def zbih(*a):
            return [(int(x["doc_id"]), x["judge_zbig"]) for x in self.pusk("--judge", *a)[0]]
        self.assertEqual(zbih("Коваль Іван Петрович"), [(1, "скорочений"), (2, "точний"), (4, "неповний — перевірити")])
        self.assertEqual(self.mezhi()["sumnivni"], {"judge_zbig": {"kilkist": 1, "protokoly": [{"doc_dbid": "1", "doc_id": "4", "case_number": "115/4/25", "zbig": "неповний — перевірити"}], "obrizano": False}})
        u = "\n".join(self.mezhi()["poperedzhennia"])
        for x in ("у 1 протоколах збіг доповідача із запитом неповний", "1 протоколів, де суддю названо доповідачем лише в складі на час публікації (judges_field), а сам протокол визначив іншого суддю чи нікого, — не включено",
                  "1 протоколів, де суддя — лише член колегії, не включено"):
            self.assertIn(x, u)
        self.assertNotIn("лише прізвище", u)
        self.assertEqual(zbih("І.П. Коваль", "--usi-polia", "--court", "2606"), [(1, "точний"), (2, "скорочений"), (5, "лише склад на час публікації")])
        self.assertIn("включено з позначкою в judge_zbig.", "\n".join(self.mezhi()["poperedzhennia"]))
        self.assertEqual(self.mezhi()["sumnivni"], {})
        self.assertEqual(zbih("Коваль"), [(1, "лише прізвище"), (2, "лише прізвище"), (3, "лише прізвище"), (4, "лише прізвище")])
        self.assertIn("--judge «Коваль» — лише прізвище: можливі тезки; осіб за ініціалами: 3 (Коваль; Коваль І.П.; Коваль О.П.)", self.mezhi()["poperedzhennia"])
        self.assertEqual(zbih("Коваль С.С.", "--court", "2606"), [])
        self.assertIn("--judge «Коваль С.С.»: такого доповідача немає; подібні прізвища чи інші ініціали: Коваль І.П. (1); Коваль Іван Петрович (1); Коваль О.П. (1)", self.mezhi()["poperedzhennia"])

    def test_uchasnyk(self):
        rows = self.pusk("--judge", "Коваль Іван Петрович", "--uchasnyk")[0]
        self.assertEqual([(int(x["doc_id"]), x["uchasnyk_zbig"]) for x in rows], [(3, "скорочений"), (4, "невідомий формат — перевірити")])
        self.assertEqual(self.mezhi()["sumnivni"]["uchasnyk_zbig"]["kilkist"], 1)
        self.assertIn("--uchasnyk потребує --judge", str(self.pusk("--uchasnyk", "--court", "2606")[3]))

    def test_storona_273(self):
        def zbih(*a):
            return [(int(x["doc_id"]), x["storona_zbig"].split()[0]) for x in self.pusk("--storona", *a)[0]]
        ochik = [(1, "в"), (2, "в"), (3, "слова")]
        self.assertEqual(zbih("Дем'яненко Іван"), ochik)                                          # 3: «Дем"яненко Олег», «Іваненко Петро»
        self.assertEqual(self.mezhi()["sumnivni"]["storona_zbig"]["protokoly"][0]["doc_id"], "3")
        self.assertEqual(zbih("Дем’яненко Іван"), ochik)
        self.assertEqual(zbih("дем`яненко"), [(1, "в"), (2, "в"), (3, "в"), (4, "в")])           # усі написання апострофа, зокрема «ь» і «"»
        self.assertEqual(self.mezhi()["sumnivni"], {})
        self.assertEqual(zbih('"Альфа-Плюс" ТОВ'), [(4, "в")])
        self.assertEqual(zbih("дем'яненко", "--court", "115"), [(4, "в")])                       # повний файл суду, а не тонкий
        self.assertEqual(zbih("дем'яненко", "--type", "повторн"), [(2, "в")])
        self.assertEqual(zbih("дем'яненко", "--judge", "Коваль О.П."), [(3, "в"), (4, "в")])
        for z in ("І", "« »", "..", "'"):
            self.assertIn("немає слова для пошуку", str(self.pusk("--storona", z)[3]), z)

    def test_nomer_spravy_273(self):
        for z in ("757_1_24", "757/1/24,757_2_25", " , "):
            rows, _, _, kod = self.pusk("--court", "2606", "--case", z)
            self.assertEqual((rows, "це не номер справи" in str(kod)), (None, True), z)

    def test_vyvid_na_ekran(self):
        def shapka(*a):
            return self.pusk(*a, out=False)[1].splitlines()[1:]
        osn = "date_any\tcourt_code\tcase_number\tproc_number\tdoc_form\tprotocol_type\tground\treporting_judge\texcluded_count\tparticipating_count"
        r1 = "2024-02-01 10:00:00\t2606\t757/1/24-к\t1-кс/1\tПротокол\tАвтоматизований розподіл\tПідстава\tКоваль І.П.\t2\t7"
        uch = "Позивач: Дем'яненко Іван; Відповідач: Петренко Олена"
        self.assertEqual(shapka("--case", "757/1/24", "--years", "2024"), [osn, r1])
        self.assertEqual(shapka("--case", "757/1/24", "--years", "2024", "--details", "--judge", "Коваль І.П."),
                         [osn + "\tjudges_field\texcluded_judges\tzvit_vykliucheni\tzvit_obrano\tjudge_zbig\tuchasnyky", f"{r1}\t{KOVAL}\tСидоренко С.С.\tЗвіт1\tЗвіт2\tточний\t{uch}"])
        self.assertEqual(shapka("--storona", "Петренко", "--years", "2024"),
                         ["date_any\tcourt_code\tcase_number\tproc_number\tprotocol_type\treporting_judge\tuchasnyky\tstorona_zbig", f"2024-02-01 10:00:00\t2606\t757/1/24-к\t1-кс/1\tАвтоматизований розподіл\tКоваль І.П.\t{uch}\tв одному учаснику"])
        self.assertTrue(shapka("--judge", "Коваль І.П.", "--uchasnyk", "--court", "2606")[0].endswith("\tzvit_obrano\tuchasnyk_zbig\tuchasnyky"))

    def test_obrizanyi_vyvid(self):
        """Понад 200 рядків — екран показує 200 і каже про це."""
        for n in (200, 201):
            with self.subTest(n):
                d = os.path.join(self.t, "k", "ix", "t-2026")
                os.makedirs(d, exist_ok=True)
                duckdb.connect().execute(f"COPY (SELECT i::VARCHAR doc_id, '1' doc_dbid, '20260101' day_file, '1' court_code, '1/1/26' case_number, '' k, '' proc_number, '' protocol_type, "
                                         f"'2026-01-01' distribution_start, '' entry_date, '' doc_create_date, '' reporting_judge, 'Коваль' uchasnyky FROM range({n}) t(i)) TO '{d}/storony_2026.parquet' (FORMAT parquet)")
                self.kesh = os.path.join(self.t, "k")
                o = self.pusk("--storona", "Коваль", "--years", "2026", out=False)[1]
                self.assertEqual((o.count("1/1/26"), "… показано 200 з 201" in o), (200, n == 201))

    def test_mezhi(self):
        """Повний покажчик — лише відомі прогалини; кожна неповнота року — окремим рядком."""
        self.pusk("--court", "2606")
        m = self.mezhi()
        ne = [x for x in m["mezhi_perevirky"]["ne_pidtverdzheno"] if "файли кешу" not in x]
        self.assertEqual((len(ne), ne[0].startswith("відомі прогалини: немає даних за 20–21.11.2021"), ne[1]), (2, True, "протоколи, опубліковані після 18.12.2026, — не перевірено (protokoly_portal.py)"))
        self.assertEqual((m["poperedzhennia"], m["dzherelo"], m["znaideno"]), ([], "indeks", 4))
        self.assertIn("дні публікації 28.04.2021–18.12.2026, оновлено 2026-12-19; роки файлів: 2024, 2025, 2026; файлів прочитано: 3", m["mezhi_perevirky"]["pereviriano"][0])
        for do, ye in (("2026-12-18", False), ("2026-12-19", True)):
            self.pusk("--court", "2606", "--to", do)
            self.assertEqual(any("опубліковані після 18.12.2026" in x for x in self.mezhi()["mezhi_perevirky"]["ne_pidtverdzheno"]), ye, do)
        self.meta({2025: dict(konflikty_versii={"z_riznym_vmistom": 12}, kliuch_versiia=None), 2026: dict(mizhrichni={}, kliuch_protokolu=None)})
        self.pusk("--case", "757/2/25")
        m = self.mezhi()
        ne = "\n".join(m["mezhi_perevirky"]["ne_pidtverdzheno"])
        for x in ("роки 2026 зібрано до protokoly_indeks.py 1.7", "у роках 2026 не перевірено: попередні роки зібрано без суми вмісту"):
            self.assertIn(x, ne)
        self.assertIn("2025: протоколів з кількома версіями різного вмісту — 12 (у покажчику — пізніша версія)", m["mezhi_perevirky"]["pereviriano"])
        self.assertIn("роки покажчика 2025 зібрано з ключем справи версії 1", m["poperedzhennia"][0])
        self.pusk("--court", "2606")
        self.assertNotIn("з ключем справи версії 1", str(self.mezhi()["poperedzhennia"]))

    def test_bez_daty(self):
        self.assertEqual(self.ids("--case", "760/6/26"), [6])
        self.assertEqual(self.mezhi()["poperedzhennia"], ["1 протоколів без жодної дати (розподілу, внесення, створення документа) — у виводі дата порожня"])
        self.pusk("--case", "757/1/24")
        self.assertEqual(self.mezhi()["poperedzhennia"], [])

    def test_storony_bez_daty_stvorennia(self):
        """Файл учасників збірки до 1.5 (без doc_create_date): за фільтром дати — рядок у межах перевірки."""
        d = os.path.join(self.t, "k", "ix", "t-2026")
        os.makedirs(d)
        duckdb.connect().execute(f"COPY (SELECT * EXCLUDE (doc_create_date) FROM read_parquet('{self.spilna.name}/ix/t-2026/storony_2026.parquet')) TO '{d}/storony_2026.parquet' (FORMAT parquet)")
        self.kesh = os.path.join(self.t, "k")
        for a, ye in (((), False), (("--from", "2026-01-01"), True), (("--to", "2026-01-01"), True)):
            self.pusk("--storona", "Мар'яненко", "--years", "2026", *a)
            self.assertEqual(any("не має дати створення документа" in x for x in self.mezhi()["mezhi_perevirky"]["ne_pidtverdzheno"]), ye, a)

    def test_staryi_kliuch(self):
        """Рік з ключем версії 1: номер з іншим тире лежить у шарді ключа 1 — читаються обидва."""
        s = next(x for x in (f"757/{i}/26–к" for i in range(9, 99)) if P.shard(P.ks.kliuch_v1(x)) != P.shard(P.kliuch(x)))
        k1 = P.ks.kliuch_v1(s)
        d = os.path.join(self.t, "k", "ix", "t-2026")
        shutil.copytree(os.path.join(self.spilna.name, "ix", "t-2026"), d)
        x = dict(r(9, s, rozp="2026-02-02"), k=k1)
        con = duckdb.connect()
        for f in (f"sud_2026_{2606 % P.GRUP:02d}", f"sprava_2026_{P.shard(k1):02d}"):
            con.execute(f"COPY (SELECT " + ", ".join(f"'{x[c]}' AS {c}" for c in POLIA) + f") TO '{d}/{f}.parquet' (FORMAT parquet)")
        self.kesh = os.path.join(self.t, "k")
        for v, ochik in ((1, [9]), (None, [9]), (2, [])):
            self.meta({2026: dict(kliuch_versiia=v)})
            self.assertEqual(self.ids("--case", s), ochik, v)

    def test_kilkist_konfliktiv(self):
        """Таблиця міжрічних конфліктів з іншою кількістю рядків, ніж в описі, — зупинка, а не застаріла версія у видачі."""
        d = os.path.join(self.t, "k", "ix", "t-2026")
        shutil.copytree(os.path.join(self.spilna.name, "ix", "t-2026"), d)
        duckdb.connect().execute(f"COPY (SELECT '2606' court_code, '1' doc_dbid, '5' doc_id, '20260301' day_file, '20250101' day_file_ranishe) TO '{d}/konflikty_mizhrichni_2026.parquet' (FORMAT parquet)")
        self.kesh = os.path.join(self.t, "k")
        self.meta({2026: dict(mizhrichni={"status": "перевірено", "konfliktiv": 2})})
        self.assertIn("Не підтверджено кількість конфліктів протоколів за 2026", str(self.pusk("--court", "2606", "--years", "2026")[3]))
        self.meta({2026: dict(mizhrichni={"status": "перевірено", "konfliktiv": 1})})
        self.assertEqual(self.ids("--court", "2606", "--years", "2026"), [])                      # рядок 01.01.2025 старіший за версію 01.03.2026


@unittest.skipIf(duckdb is None, "немає duckdb")
class Dysk273(Baza):
    CORE = "doc_dbid doc_id court_code case_number proc_number doc_form protocol_type ground reporting_judge excluded_count participating_count distribution_start entry_date doc_create_date".split()
    DET = "doc_dbid doc_id court_name subject distribution_end collegium participating_judges excluded_judges replaced_judges judges_field".split()

    def fetch(self, fid, path):
        self.zavantazheno.append(os.path.basename(path))
        y = int(path[-11:-7])
        self.assertEqual(fid, self.P.FILES[y][0 if "core" in path else 1])
        os.makedirs(os.path.dirname(path), exist_ok=True)
        polia = self.CORE if "core" in path else self.DET
        with gzip.open(path, "wt", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n")
            w.writerow(polia)
            w.writerows([x.get(c, "") for c in polia] for x in ROKY.get(y, []))
        return path

    def pusk(self, *a, **k):
        self.zavantazheno = []
        return super().pusk(*a, **{"dzherelo": "dysk", **k})

    def test_filtry(self):
        for a, ochik in (
                (("--case", "757/1/24-к"), [1, 3]), (("--case", "757/1/24-к,757/2/25-ц"), [1, 2, 3, 5]), (("--case", "757/%"), [1, 2, 3, 5]), (("--case", "115/4/25, 760/%"), [4, 6]), (("--court", "0115"), [4]), (("--court", "2609,115"), [4, 6]),
                (("--type", "повторн"), [2, 5]), (("--from", "2025-03-31", "--to", "31.03.2025"), [2]), (("--from", "2025-04-01"), [3, 4, 5]), (("--court", "2606", "--to", "2025-03-31"), [1, 2]), (("--court", "2606", "--years", "2025"), [2, 3]),
                (("--court", "2606", "--years", "2024-2025"), [1, 2, 3]), (("--judge", "Коваль І.П."), [1, 2, 4]), (("--judge", "Коваль І.П.", "--court", "2606"), [1, 2]), (("--judge", "Коваль І.П.", "--uchasnyk"), [3, 4]),
                (("--judge", "Коваль І.П.", "--details", "--usi-polia", "--court", "2606"), [1, 2, 5])):
            with self.subTest(a):
                self.assertEqual([x for x in self.ids(*a) if x], ochik)

    def test_roky(self):
        def roky(*a):
            self.pusk(*a)
            return sorted({int(x[-11:-7]) for x in self.zavantazheno})
        vsi = [2022, 2023, 2024, 2025, 2026]
        for a, ochik in ((("--court", "1"), vsi), (("--case", "1/1/25"), [2025, 2026]), (("--case", "1/1/22,1/1/26"), vsi), (("--case", "1/%/26"), vsi), (("--case", "1/1/19"), vsi), (("--case", "1/1/98"), vsi), (("--from", "2024-12-31"), [2024, 2025, 2026]),
                         (("--court", "1", "--years", "2023"), [2023]), (("--court", "1", "--years", "2020-2023"), [2022, 2023])):
            self.assertEqual(roky(*a), ochik, a)
        self.assertIn("немає файлів (роки файлів: 2022–2026)", str(self.pusk("--court", "1", "--years", "2021")[3]))

    def test_mezhi_i_poperedzhennia(self):
        """Запасний покажчик закінчується 08.02.2026 — це видно у виводі й у межах перевірки; дата після межі — теж."""
        for a, ye in (((), True), (("--to", "2026-02-08"), False), (("--to", "2026-02-09"), True)):
            o = self.pusk("--court", "2606", *a)[1]
            self.assertEqual("Протоколи, опубліковані після 08.02.2026, тут не перевірено." in o, ye, a)
        m = self.mezhi()
        self.assertEqual((m["dzherelo"], m["znaideno"]), ("dysk", 4))
        self.assertIn("запасний покажчик Диска: протоколи, опубліковані 16.11.2023–08.02.2026; роки файлів: 2022, 2023, 2024, 2025, 2026; знайдено: 4", m["mezhi_perevirky"]["pereviriano"])
        self.assertTrue(m["mezhi_perevirky"]["ne_pidtverdzheno"][0].startswith("протоколи, опубліковані до 16.11.2023 і після 08.02.2026, — не перевірено"))
        self.assertIn("Протоколів не знайдено. Покажчик охоплює", self.pusk("--court", "9999")[1])

    def test_ekran(self):
        o = self.pusk("--case", "757/1/24", "--years", "2024", "--details", "--judge", "Коваль І.П.", out=False)[1].splitlines()
        self.assertEqual(o[-2:], ["date_any\tcourt_code\tcase_number\tproc_number\tdoc_form\tprotocol_type\tground\treporting_judge\texcluded_count\tparticipating_count\tjudges_field\texcluded_judges\tjudge_zbig",
                                  f"2024-02-01 10:00:00\t2606\t757/1/24-к\t1-кс/1\tПротокол\tАвтоматизований розподіл\tПідстава\tКоваль І.П.\t2\t7\t{KOVAL}\tСидоренко С.С.\tточний"])
        o = self.pusk("--case", "757/1/24", "--judge", "Коваль І.П.", "--uchasnyk", out=False)[1].splitlines()
        self.assertTrue(o[-2].endswith("\tjudges_field\texcluded_judges\tuchasnyk_zbig"), o[-2])
        self.assertTrue(self.pusk("--case", "757/1/24", out=False)[1].splitlines()[-2].endswith("\t2\t7"))

    def test_perekhid_na_dysk(self):
        """Основний покажчик недоступний: auto — Диск з поясненням, indeks — зупинка, --storona — зупинка."""
        env = {"PROTOKOLY_META": os.path.join(self.t, "nemaie.json")}
        self.assertEqual(self.ids("--court", "115", dzherelo="auto", env=env), [4])
        m = self.mezhi()
        self.assertIn("Пошук — у покажчику на Диску (16.11.2023–08.02.2026", m["poperedzhennia"][0])
        self.assertTrue(m["mezhi_perevirky"]["ne_pidtverdzheno"][0].startswith("основний покажчик protokoly-indeks не використано: "))
        self.assertIn("непридатний", str(self.pusk("--court", "115", dzherelo="indeks", env=env)[3]))
        self.assertIn("--storona працює лише", str(self.pusk("--storona", "Коваль", dzherelo="auto", env=env)[3]))
        self.assertIn("Задайте хоча б один фільтр", str(self.pusk("--years", "2025")[3]))


class Osoba(unittest.TestCase):
    def test_osoba(self):
        for t, ochik in (("Коваль І.П.", ("коваль", ["і", "п"])), ("Коваль ІП", ("коваль", ["і", "п"])), ("І.П. Коваль", ("коваль", ["і", "п"])), ("Коваль Іван Петрович", ("коваль", ["іван", "петрович"])), ("Іван Петрович Коваль", ("коваль", ["іван", "петрович"])),
                         ("Іван КОВАЛЬ", ("коваль", ["іван"])), ("Коваль Ян Юрійович", ("коваль", ["ян", "юрійович"])), ("Коваль", ("коваль", [])), ('Овсеп"ян Т. В.', ("овсеп'ян", ["т", "в"])), ("ОМС І. П.", ("омс", ["і", "п"])), ("І.П.", None), ("", None), (None, None)):
            z = P.osoba(t)
            self.assertEqual(z and (z[0], [w or b for b, w in z[1]]), ochik, t)

    def test_riven(self):
        for q, v, ochik in (("Коваль Іван Петрович", "Іван Петрович Коваль", "точний"), ("Коваль І.П.", "Коваль І. П.", "точний"), ("Коваль І.П.", "Коваль Іван Петрович", "скорочений"), ("Коваль Іван П.", "Коваль І. Петрович", "скорочений"),
                            ("Коваль І.", "Коваль І.П.", "неповний"), ("Коваль", "Коваль І.П.", "неповний"), ("Коваль І.П.", "Коваль", "неповний"), ("Коваль", "Коваль", "неповний"), ("Коваль Іван", "Коваль І.П.", "неповний"),
                            ("Коваль І.П.", "Коваль О.П.", None), ("Коваль І.П.", "Коваль І.О.", None), ("Коваль Іван П.", "Коваль Ігор П.", None), ("Коваль І.П.", "Ковальчук І.П.", None), ("І.П.", "Коваль І.П.", None)):
            self.assertEqual(P.zbig_osoby(q, v), ochik, (q, v))

    def test_sklad(self):
        """Кожна роль у полі складу: доповідач і слідчий суддя — не «член колегії», решта — так."""
        q, i = "Коваль Іван Петрович", "Іваненко А.А."
        for pole, ochik in (
                (f"головуючий суддя: {q}, суддя-доповідач: {i}", ("точний", True)), (f"Член колегії: Коваль І.П.; суддя-доповідач: {i}", ("скорочений", True)), (f"Запасний член колегії: {q}", ("точний", True)), (f"Член суду: {q}", ("точний", True)),
                (f"Суддя: {q}, суддя-доповідач: {i}", ("точний", True)), (f"Слідчий суддя: {q}", ("", False)), (f"Головуючий суддя: {q}, суддя-доповідач: Коваль І.П.", ("", False)), (f"Головуючий суддя: {q}, суддя-доповідач: {q}", ("", False)),
                (f"Головуючий суддя: {q}, суддя-доповідач: Коваль", ("точний; неповний збіг із доповідачем — перевірити", True)), (f"Суддя: Коваль, суддя-доповідач: {i}", ("неповний — перевірити", True)),
                (f"Суддя: Коваль, суддя: {q}, суддя: Коваль І.П.", ("точний", True)), (f"Суддя: {q}, суддя-доповідач: Коваль, головуючий (доповідач): Коваль І.П.", ("", False)), (f"Суддя: {i}", ("", False)),
                ("Коваль І.П.", ("невідомий формат — перевірити", True)), ("Іваненко", ("", False)), ("", ("", False)), (None, ("", False))):
            self.assertEqual(P.zbig_uchasnyka(pole, q), ochik, pole)
        for pole, ochik in ((f"Слідчий суддя: {q}", (P.LYSHE_SKLAD, "sklad")), (f"Суддя-доповідач: {q}", (P.LYSHE_SKLAD, "sklad")), (f"Суддя: {q}", ("", "kolegiia")), (f"Суддя: {i}", ("", "insha")), ("Коваль", ("невідомий формат складу — перевірити", "sklad"))):
            self.assertEqual(P.zbig_dopovidacha("", pole, q), ochik, pole)
        self.assertEqual(P.sklad("Головуючий: А Б; запасний суддя: В Г, "), [("головуючий", "А Б"), ("запасний суддя", "В Г")])

    def test_zapyt_prizvyshcha(self):
        self.assertEqual((P.prizvyshche_zapytu("Ян С."), P.like_prizvyshcha("Мар’яненко І.")), ("ян", "мар_яненко"))
        for z in ("І.", "", "Я"):
            with self.assertRaises(SystemExit):
                P.prizvyshche_zapytu(z)


class Kesh(Baza):
    """Файли покажчика: чужа, стара чи непридатна копія не вважається чинною мовчки."""

    def ix(self, aktyvy, vmist=None, kod=0, info=None, novyi=b"PAR1" + b"n" * 20 + b"PAR1"):
        import argparse
        import hashlib
        self.novyi, self.sha = novyi, hashlib.sha256(novyi).hexdigest()
        d = os.path.join(self.kesh, "ix", "t")
        os.makedirs(d, exist_ok=True)
        f = os.path.join(d, "a.parquet")
        for x in (f, f + ".versiia.json"):
            if os.path.exists(x):
                os.remove(x)
        if vmist is not None:
            with open(f, "wb") as h:
                h.write(vmist)
        if info:
            with open(f + ".versiia.json", "w") as h:
                json.dump(info, h)
        self.vyklyky = []

        def run(cmd, **k):
            self.vyklyky.append(cmd)
            k["stdout"].write(novyi)
            return subprocess.CompletedProcess(cmd, kod, None, "збій".encode())
        self.P = importlib.reload(P)
        akt = None if aktyvy is None else {"a.parquet": dict({"id": 7, "size": len(novyi), "digest": "sha256:" + self.sha}, **aktyvy)} if aktyvy != "inshyi" else {"b": {}}
        with mock.patch.object(self.P.kp, "perevir_format", lambda p, v, povno=True, stovptsi=None: None if open(p, "rb").read(4) == b"PAR1" else "не parquet"), \
                mock.patch.dict(self.P._ASSETS, {"t": akt}), mock.patch.object(self.P.subprocess, "run", run), contextlib.redirect_stderr(io.StringIO()):
            try:
                p = self.P.ix_file(argparse.Namespace(cache=self.kesh), "t", "a.parquet")
            except RuntimeError as e:
                return str(e)
        self.assertEqual(p, f)
        with open(f, "rb") as h:
            return h.read(), self.P.MEZHI.kesh[-1]["stan"], len(self.vyklyky)

    def test_ix_file(self):
        kp, dobryi = P.kp, b"PAR1" + b"n" * 20 + b"PAR1"
        staryi = b"PAR1" + b"s" * 20 + b"PAR1"
        self.assertEqual(self.ix({}), (dobryi, kp.ZAVANTAZHENO, 1))
        self.assertIn("releases/assets/7", self.vyklyky[0][2])
        self.assertEqual(self.ix({}, dobryi), (dobryi, kp.ZBIGAIETSIA, 0))                                   # без запису версії: звірено за SHA-256
        with open(os.path.join(self.kesh, "ix", "t", "a.parquet.versiia.json"), encoding="utf-8") as f:
            z = json.load(f)
        self.assertEqual((z["versiia"], z["sha256"], z["rozmir"]), (f"t/7/sha256:{self.sha}", self.sha, 28))
        self.assertEqual(self.ix({}, staryi), (dobryi, kp.ZAVANTAZHENO, 1))
        self.assertEqual(self.ix({}, dobryi, info={"versiia": f"t/7/sha256:{self.sha}", "sha256": self.sha}), (dobryi, kp.ZBIGAIETSIA, 0))
        self.assertEqual(self.ix({}, staryi, info={"versiia": "t/6/інша"}), (dobryi, kp.ZAVANTAZHENO, 1))
        self.assertEqual(self.ix({"digest": None}, staryi, info={"versiia": "t/7/27"}), (dobryi, kp.ZAVANTAZHENO, 1))
        self.assertEqual(self.ix({"digest": None}, staryi, info={"versiia": "t/7/28"}), (staryi, kp.ZBIGAIETSIA, 0))          # без суми — за розміром
        self.assertEqual(self.ix({}, b"zle"), (dobryi, kp.ZAVANTAZHENO, 1))
        self.assertIn("a.parquet у кеші непридатний (не parquet) — завантажую наново", self.P.MEZHI.poperedzhennia)
        self.assertEqual(self.ix(None, staryi), (staryi, kp.NEVIDOMA, 0))
        self.assertIn("перелік файлів релізу не отримано", str(self.P.MEZHI.ne_pidtverdzheno))
        self.assertIn("справної копії в кеші немає", self.ix(None))
        self.assertIn("справної копії в кеші немає (не parquet)", self.ix(None, b"zle"))
        self.assertIn("у релізі t немає файла a.parquet", self.ix("inshyi", dobryi))
        self.assertIn("не вдалося завантажити a.parquet: збій", self.ix({}, kod=1))
        self.assertIn("не прийнято: розмір 28 замість 29", self.ix({"size": 29}))
        self.assertIn("не прийнято: SHA-256", self.ix({"digest": "sha256:" + "0" * 64}))

    def test_aktyvy_i_meta(self):
        def gh(*a):
            self.vyklyky.append(a)
            return json.dumps({"assets": [{"name": "a", "id": 1, "size": 5, "digest": "sha256:x"}], "roky": {"2026": {"tag": "t"}}, "den_pershyi": "20210428", "den_ostannii": "20261218"}).encode()
        self.vyklyky = []
        env = {k: v for k, v in os.environ.items() if k != "PROTOKOLY_META"}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(self.P, "gh", gh):
            for _ in range(2):
                self.assertEqual(self.P._aktyvy("t9"), {"a": {"id": 1, "size": 5, "digest": "sha256:x"}})
            self.assertEqual(self.P.ix_meta(None)["roky"], {"2026": {"tag": "t"}})
        self.assertEqual([x[:2] for x in self.vyklyky], [("api", f"repos/{P.REPO}/releases/tags/t9"), ("api", f"repos/{P.REPO}/contents/meta.json")])

    def test_gh(self):
        for kod in (0, 1):
            with mock.patch.object(self.P.subprocess, "run", lambda c, **k: subprocess.CompletedProcess(c, kod, b"dani", b"\xffvidmova")):
                if kod:
                    self.assertRaisesRegex(RuntimeError, "vidmova", self.P.gh, "api")
                else:
                    self.assertEqual(self.P.gh("api"), b"dani")

    def test_fetch(self):
        """Запасний покажчик: збій curl чи сторінка замість файла — зупинка; справний файл — «версія невідома»."""
        dobryi = gzip.compress(b"a\tb\n")
        for vmist, kod, ochik in ((dobryi, 0, None), (dobryi, 22, "curl з кодом 22"), (b"<html>", 0, "сторінка HTML"), (dobryi[:-5], 0, "обрізаний")):
            with self.subTest(ochik):
                self.P = importlib.reload(P)
                f = os.path.join(self.t, f"{len(vmist)}-{kod}.gz")

                def run(cmd, **k):
                    with open(cmd[cmd.index("-o") + 1], "wb") as h:
                        h.write(vmist)
                    return subprocess.CompletedProcess(cmd, kod)
                with mock.patch.object(self.P.subprocess, "run", run), contextlib.redirect_stderr(io.StringIO()):
                    if ochik:
                        with self.assertRaises(SystemExit) as e:
                            self.P.fetch("ID", f)
                        self.assertIn(ochik, str(e.exception.code))
                        self.assertEqual([x for x in os.listdir(self.t) if x.startswith(os.path.basename(f)) and not x.endswith(".lock")], [])
                    else:
                        self.assertEqual((self.P.fetch("ID", f), self.P.MEZHI.kesh[0]["stan"]), (f, P.kp.NEVIDOMA))


class Fail(Baza):
    def test_spravy_z_faila(self):
        f = os.path.join(self.t, "s")
        for vmist, ochik in (("case_number\tx\n1/1/24\ta\n\tb\n1/1/24\tc\n", ["1/1/24"]), ("\ufeffx,cause_num\na,2/2/25\n", ["2/2/25"]), ("case\n3/3/26\n", ["3/3/26"]), ("4/4/26\n 5/5/26 \n", ["4/4/26", "5/5/26"]),
                             # 2.7.4: кілька номерів у рядку й лапки
                             ("4/4/26-к 5/5/26\n", ["4/4/26-к", "5/5/26"]), ("4/4/26-к;5/5/26\n", ["4/4/26-к", "5/5/26"]), ('"4/4/26"\n«5/5/26»\n', ["4/4/26", "5/5/26"]), ("4/4/26 -к\n", ["4/4/26 -к"]),
                             ('case\n"1/1/24,2/2/24"\n', ["1/1/24", "2/2/24"])):            # 2.7.5: раніше — зупинка
            with open(f, "w", encoding="utf-8") as h:
                h.write(vmist)
            self.assertEqual(P.spravy_z_faila(f), ochik, vmist)
        for vmist, ochik in (("a,b\n1/1/24,2\n", "немає колонки"), ("a\tb\n1\t2\n", "немає колонки"), ("", "не знайдено"), ("case\n1/%/24\n", "кому чи %")):
            with open(f, "w", encoding="utf-8") as h:
                h.write(vmist)
            with self.assertRaises(SystemExit) as e:
                P.spravy_z_faila(f)
            self.assertIn(ochik, str(e.exception.code), vmist)

    def test_iso(self):
        self.assertEqual((P.iso(" 2026-01-02", "x"), P.iso("02.01.2026", "x")), ("2026-01-02", "2026-01-02"))
        self.assertRaises(SystemExit, P.iso, "2026/01/02", "x")


if __name__ == "__main__":
    unittest.main()
