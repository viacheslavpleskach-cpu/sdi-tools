"""Регресійні тести за незалежним аудитом ЄДРСР, третя черга: № 26 (кеш і межі перевірки) і № 28 у частині
виводу stan_poshuk.py (учасники справи).

Автор: В'ячеслав Плескач. Запуск: python3 -I -m unittest discover -s tests (потрібні duckdb для класів stan і
протоколів). Сценарії — з рецензії раунду 2, розд. 4, рядок «24–26»: застарілість, відсутність доступу, відсутня
дата, недоступний каталог, обрив завантаження, непридатний JSON; остання справна копія лишається з позначкою віку;
кеш стану й протоколів — поряд із поточним файлом. На potochni_dani.py 1.4, stan_poshuk.py 1.11.0 і
protokoly_poshuk.py 2.1.0 тести не проходять, на 1.5.0 / 1.12.0 / 2.2.0 — проходять (матриця «до / після»).
Тести не імпортують kesh_perevirka.py, щоб їх можна було запустити й на старому коді. Без мережі: зовнішні виклики
(curl, gh, перелік теки Диска) підмінено.
"""
import contextlib
import csv
import hashlib
import importlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)

try:
    import duckdb
except ImportError:            # pragma: no cover
    duckdb = None


def zapusk(fn, argv):
    """→ (stdout, stderr, код виходу або None)."""
    out, err, kod = io.StringIO(), io.StringIO(), None
    with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            fn()
        except SystemExit as e:
            kod = e.code
    return out.getvalue(), err.getvalue(), kod


def chytaty(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def sidecar(path, versiia):
    """Запис версії поруч із файлом кешу — як його пише kesh_perevirka 1.0.0 (тут без імпорту модуля)."""
    with open(path + ".versiia.json", "w", encoding="utf-8") as f:
        json.dump({"versiia": versiia, "dzherelo": "тест", "sha256": None, "zavantazheno": "2026-12-19T08:00:00Z"}, f)


class FalshyvyiCurl:
    """Підміна subprocess.run для curl: пише вміст у файл після -o; код — як задано."""

    def __init__(self, vmist=b"", kod=0):
        self.vmist, self.kod, self.vyklyky = vmist, kod, 0

    def __call__(self, cmd, *a, **kw):
        self.vyklyky += 1
        if "-o" in cmd:
            with open(cmd[cmd.index("-o") + 1], "wb") as f:
                f.write(self.vmist)
        if kw.get("check") and self.kod:
            raise subprocess.CalledProcessError(self.kod, cmd)
        return subprocess.CompletedProcess(cmd, self.kod, b"", b"")


# ------------------------------------------------------------------------------------------------ potochni_dani.py
SPYSOK_HEAD = "date\tjudges\tcase\tcourt_name\n"


def spysok(*spravy):
    return (SPYSOK_HEAD + "".join(f"20.12.2026 10:00\tВигадько С.В.\t{c}\tПечерський районний суд міста Києва\n"
                                  for c in spravy)).encode("utf-8")


class Audyt26PotochniDani(unittest.TestCase):
    """№ 26: поточний файл ДСА — версія, формат, заміна після перевірки, остання справна копія."""

    NAZVA = "spisok-sprav-dsa.csv"

    def setUp(self):
        import potochni_dani
        self.P = importlib.reload(potochni_dani)
        self.tmp = tempfile.TemporaryDirectory()
        self.kesh = os.path.join(self.tmp.name, "kesh")
        os.makedirs(self.kesh)
        self.shliakh = os.path.join(self.kesh, self.NAZVA)

    def tearDown(self):
        self.tmp.cleanup()

    def staryi_kesh(self, versiia, vmist=None):
        """Справна копія у форматі і старого (.stamp), і нового (запис версії) коду."""
        with open(self.shliakh, "wb") as f:
            f.write(vmist or spysok("757/1/26"))
        with open(self.shliakh + ".stamp", "w") as f:
            f.write(versiia)
        sidecar(self.shliakh, versiia)

    def meta(self, versiia):
        return ("https://dsa.example/spisok.csv", self.NAZVA, versiia, "сайт ДСА (oddata/513)", versiia)

    def run_p(self, curl, meta_dsa, meta_portal=None, *dod):
        out = os.path.join(self.tmp.name, "rez.tsv")
        mp = meta_portal or mock.Mock(side_effect=RuntimeError("портал недоступний"))
        with mock.patch.object(self.P, "meta_dsa", meta_dsa), mock.patch.object(self.P, "meta_portal", mp), \
                mock.patch.object(self.P.subprocess, "run", curl):
            o, e, kod = zapusk(self.P.main, ["potochni_dani.py", "spisok", "--case", "757/1/26,757/2/26",
                                             "--cache", self.kesh, "--out", out, *dod])
        rows = []
        if os.path.exists(out):
            with open(out, encoding="utf-8") as fh:
                rows = [r["case"] for r in csv.DictReader(fh, delimiter="\t")]
        return rows, e, kod, out

    def test_vidsutnia_data_ne_zbihaietsia_z_porozhnim_kesh(self):
        # джерело без Last-Modified; старий кеш записано з порожньою версією → раніше вважався поточним
        with open(self.shliakh, "wb") as f:
            f.write(spysok("757/1/26"))
        with open(self.shliakh + ".stamp", "w") as f:
            f.write("")
        curl = FalshyvyiCurl(spysok("757/1/26", "757/2/26"))
        rows, err, kod, _ = self.run_p(curl, mock.Mock(return_value=self.meta("")))
        self.assertEqual(curl.vyklyky, 1, "файл без відомої версії має бути завантажений наново")
        self.assertIn("757/2/26", rows)
        self.assertIn("версія невідома", err)

    def test_obryv_html_zamist_faila_lyshaie_spravnu_kopiiu(self):
        self.staryi_kesh("2026-12-19T06:00:00")
        curl = FalshyvyiCurl(b"<html><body>429 Too Many Requests</body></html>")     # HTTP 200, але сторінка
        rows, err, kod, out = self.run_p(curl, mock.Mock(return_value=self.meta("2026-12-20T06:00:00")))
        self.assertEqual(rows, ["757/1/26"], "остання справна копія має лишитися й читатися")
        self.assertIn("застаріла копія", err)
        with open(self.shliakh, "rb") as f:
            self.assertTrue(f.read().startswith(b"date\t"))
        p = chytaty(out + ".pidsumok.json")
        self.assertFalse(p["mezhi_perevirky"]["povna"])
        self.assertTrue(any("вік" in k or "vik" in k for z in p["mezhi_perevirky"]["kesh"] for k in z))

    def test_obryv_curl_ne_vydaliaie_poperednioi(self):
        self.staryi_kesh("2026-12-19T06:00:00")
        rows, err, kod, _ = self.run_p(FalshyvyiCurl(b"date\tjud", kod=18),
                                       mock.Mock(return_value=self.meta("2026-12-20T06:00:00")))
        self.assertEqual(rows, ["757/1/26"])
        self.assertTrue(os.path.exists(self.shliakh))

    def test_vidsutnist_dostupu_do_dzherel(self):
        self.staryi_kesh("2026-12-19T06:00:00")
        curl = FalshyvyiCurl(b"")
        rows, err, kod, out = self.run_p(curl, mock.Mock(side_effect=RuntimeError("ДСА 502")))
        self.assertEqual(curl.vyklyky, 0)
        self.assertEqual(rows, ["757/1/26"])
        self.assertIn("застаріла копія", err)

    def test_zbih_versii_bez_zavantazhennia_i_pidsumok(self):
        self.staryi_kesh("2026-12-20T06:00:00")
        curl = FalshyvyiCurl(b"")
        rows, err, kod, out = self.run_p(curl, mock.Mock(return_value=self.meta("2026-12-20T06:00:00")),
                                         mock.Mock(return_value=self.meta("2026-12-20T05:00:00")))
        self.assertEqual(curl.vyklyky, 0)
        p = chytaty(out + ".pidsumok.json")
        self.assertEqual(p["mezhi_perevirky"]["kesh"][0]["stan"], "збігається з джерелом")
        self.assertIn("МЕЖІ ПЕРЕВІРКИ", err)


# ------------------------------------------------------------------------------------------------ stan_poshuk.py
@unittest.skipIf(duckdb is None, "немає duckdb")
class Audyt26Stan(unittest.TestCase):
    """№ 26: кеш індексу стану розгляду; № 28: учасники справи у виводі sprava."""

    SPRAVA = "757/1/25"
    TEKA = "idx_202612021000"          # тека кешу збірки «2026-12-02 10:00» (як у stan_poshuk.get)

    def setUp(self):
        import stan_poshuk
        self.SP = importlib.reload(stan_poshuk)
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.dir = os.path.join(t, "dir")
        self.kesh = os.path.join(t, "kesh")
        os.makedirs(self.dir)
        k = self.SP.key(self.SPRAVA)
        self.shard = f"stan_istoriia_{self.SP.shard(k):02d}.parquet"
        cols = ["k"] + self.SP.COLS
        con = duckdb.connect()
        con.execute("CREATE TABLE t (" + ", ".join(f"{c} VARCHAR" for c in cols) + ")")
        r = dict.fromkeys(cols, "")
        r.update(k=k, snapshot_date="2025-01-10", change="нове", court_name="Печерський районний суд міста Києва",
                 case_number=self.SPRAVA, case_proc="2/757/1/25", type="Цивільне", registration_date="05.01.2025",
                 judge="Головуючий суддя: Арсенюк А.А.", stage_date="10.01.2025", stage_name="Призначено склад суду",
                 participants="Позивач: Тестовий Учасник Іванович, 01.01.1970 р.н.")
        con.execute("INSERT INTO t VALUES (" + ", ".join("?" * len(cols)) + ")", [r[c] for c in cols])
        self.dobryi = os.path.join(t, "dobryi.parquet")
        con.execute(f"COPY t TO '{self.dobryi}' (FORMAT parquet)")

    def tearDown(self):
        self.tmp.cleanup()

    def meta(self, **kw):
        m = {"vid": "2023-01-02", "do": "2026-11-30", "misiats_do": "2026-11", "intervaly_do": "2026-11-30",
             "khvist_folder": "", "zibrano": "2026-12-02 10:00"}
        m.update(kw)
        with open(os.path.join(self.dir, "stan_indeks_meta.json"), "w", encoding="utf-8") as f:
            json.dump(m, f)

    def v_kesh(self, teka, vmist=None):
        d = os.path.join(self.kesh, teka)
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, self.shard)
        with open(self.dobryi, "rb") as f:
            dani = f.read()
        with open(p, "wb") as f:
            f.write(vmist if vmist is not None else dani)
        return p

    def run_s(self, *dod, folder=(0, {}), curl=None):
        self.SP = importlib.reload(self.SP)          # стан модуля (опис, перелік теки) — заново для кожного запуску
        with mock.patch.object(self.SP, "list_folder", mock.Mock(return_value=folder)), \
                mock.patch.object(self.SP.subprocess, "run", curl or FalshyvyiCurl(b"", kod=22)):
            return zapusk(self.SP.main, ["stan_poshuk.py", "--dir", self.dir, "--kesh", self.kesh,
                                         "sprava", self.SPRAVA, "--bez-repo", *dod])

    def test_neprydatnyi_json_ne_styraie_spravnyi_kesh(self):
        with open(os.path.join(self.dir, "stan_indeks_meta.json"), "w", encoding="utf-8") as f:
            f.write('{"vid": "2023-01-02", "do": ')                 # обірваний опис
        staryi = self.v_kesh("idx_20261202100")
        out, err, kod = self.run_s()
        self.assertTrue(os.path.exists(staryi), "справний кеш відомої збірки не можна видаляти через збій опису")
        self.assertIn("Призначено склад суду", out)
        self.assertIn("версія невідома", out + err)

    def test_obrizanyi_shard_u_keshi_zaminiuietsia(self):
        self.meta()
        with open(self.dobryi, "rb") as f:
            dani = f.read()
        self.v_kesh(self.TEKA, dani[: len(dani) // 2])  # PAR1 на початку є, у кінці — ні
        with open(self.dobryi, "rb") as f:
            curl = FalshyvyiCurl(f.read())
        out, err, kod = self.run_s(folder=(0, {self.shard: "FID"}), curl=curl)
        self.assertEqual(curl.vyklyky, 1, "обрізаний шард має бути завантажений наново")
        self.assertIn("Призначено склад суду", out)

    def test_nedostupnyi_kataloh_pryrostiv(self):
        self.meta(khvist_folder="KHVIST")
        self.v_kesh(self.TEKA)
        out, err, kod = self.run_s(folder=(6, {}))
        self.assertIn("НЕ підтверджено", out)
        self.assertIn("тижневі прирости", out)

    def test_uchasnyky_lyshe_na_zapyt(self):
        self.meta()
        self.v_kesh(self.TEKA)
        out, _, _ = self.run_s()
        self.assertNotIn("Тестовий Учасник", out)
        self.assertNotIn("01.01.1970", out)
        out2, _, _ = self.run_s("--uchasnyky")
        self.assertIn("Тестовий Учасник", out2)

    def test_pidsumok_mezh(self):
        self.meta()
        self.v_kesh(self.TEKA)
        tsv = os.path.join(self.tmp.name, "sprava.tsv")
        self.run_s("--tsv", tsv)
        p = chytaty(tsv + ".pidsumok.json")
        m = p["mezhi_perevirky"]
        self.assertFalse(m["povna"])
        self.assertTrue(any("30.11.2026" in t for t in m["ne_pidtverdzheno"]))


# ------------------------------------------------------------------------------------------------ protokoly_poshuk.py
@unittest.skipIf(duckdb is None, "немає duckdb")
class Audyt26Protokoly(unittest.TestCase):
    """№ 26 (і № 16 для кешу): файл релізу покажчика — хеш, розмір, формат, непридатний опис."""

    POLIA = ["court_code", "case_number", "proc_number", "doc_form", "protocol_type", "ground", "reporting_judge",
             "judges_field", "uchasnyky", "distribution_start", "entry_date", "doc_create_date", "doc_dbid", "doc_id",
             "excluded_count", "participating_count", "excluded_judges", "zvit_vykliucheni", "zvit_obrano"]
    TAG, NAZVA = "ix-2026-20261219-0000", "sud_2026_46.parquet"

    def setUp(self):
        import protokoly_poshuk
        self.R = importlib.reload(protokoly_poshuk)
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.meta = {"roky": {"2026": {"tag": self.TAG}}, "den_pershyi": "20260101", "den_ostannii": "20261218",
                     "onovleno": "-"}
        self.kesh = os.path.join(t, "kesh")
        self.d = os.path.join(self.kesh, "ix", self.TAG)
        os.makedirs(self.d)
        self.staryi = self.parquet(["1"])
        self.novyi = self.parquet(["1", "2"])

    def tearDown(self):
        self.tmp.cleanup()

    def parquet(self, nomery):
        con = duckdb.connect()
        con.execute("CREATE TABLE t (" + ", ".join(f"{c} VARCHAR" for c in self.POLIA) + ")")
        for i in nomery:
            r = dict.fromkeys(self.POLIA, "")
            r.update(court_code="2606", case_number=f"757/{i}/26", distribution_start=f"2026-12-0{i} 10:00:00",
                     doc_dbid=i, doc_id=i, reporting_judge="Коваль І.П.")
            con.execute("INSERT INTO t VALUES (" + ", ".join("?" * len(self.POLIA)) + ")", [r[c] for c in self.POLIA])
        p = os.path.join(self.tmp.name, f"p{len(nomery)}.parquet")
        con.execute(f"COPY t TO '{p}' (FORMAT parquet)")
        with open(p, "rb") as f:
            return f.read()

    def falshyvyi_gh(self, aktyvy, meta_json=None):
        def gh(*args):
            if args[1].endswith("contents/meta.json"):
                return (meta_json if meta_json is not None else json.dumps(self.meta)).encode("utf-8")
            if "/releases/tags/" in args[1]:
                return json.dumps({"assets": aktyvy}).encode("utf-8")
            raise RuntimeError("неочікуваний виклик gh " + " ".join(args))
        return gh

    def falshyvyi_run(self, vmist):
        def run(cmd, *a, **kw):
            if cmd[:2] == ["gh", "api"] and "/releases/assets/" in cmd[2]:
                kw["stdout"].write(vmist)
                return subprocess.CompletedProcess(cmd, 0, None, b"")
            raise RuntimeError("неочікуваний виклик " + " ".join(map(str, cmd)))
        return run

    def zapusk_r(self, gh, run, *dod):
        out = os.path.join(self.tmp.name, "rez.tsv")
        env = {k: v for k, v in os.environ.items() if k != "PROTOKOLY_META"}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(self.R, "gh", gh), \
                mock.patch.object(self.R.subprocess, "run", run):
            o, e, kod = zapusk(self.R.main, ["protokoly_poshuk.py", "--court", "2606", "--cache", self.kesh,
                                             "--dzherelo", "indeks", "--out", out, *dod])
        rows = []
        if os.path.exists(out):
            with open(out, encoding="utf-8") as fh:
                rows = [r["case_number"] for r in csv.DictReader(fh, delimiter="\t")]
        return rows, e, kod, out

    def aktyv(self, dani):
        return [{"name": self.NAZVA, "id": 77, "size": len(dani), "digest": "sha256:" + hashlib.sha256(dani).hexdigest()}]

    def test_kesh_z_khybnym_khesh_i_tym_samym_rozmirom(self):
        # кеш — інший вміст тієї самої довжини, що й поточний файл релізу (аудит № 16: такий кеш приймався)
        staryi = bytearray(self.novyi)
        staryi[len(staryi) // 2] ^= 0xFF
        with open(os.path.join(self.d, self.NAZVA), "wb") as f:
            f.write(bytes(staryi))
        rows, err, kod, out = self.zapusk_r(self.falshyvyi_gh(self.aktyv(self.novyi)), self.falshyvyi_run(self.novyi))
        self.assertIsNone(kod, err)
        self.assertEqual(sorted(rows), ["757/1/26", "757/2/26"])
        with open(os.path.join(self.d, self.NAZVA), "rb") as f:
            self.assertEqual(hashlib.sha256(f.read()).hexdigest(), hashlib.sha256(self.novyi).hexdigest())

    def test_obryv_zavantazhennia_ne_potrapliaie_v_kesh(self):
        obrizanyi = self.novyi[: len(self.novyi) // 2]
        rows, err, kod, out = self.zapusk_r(self.falshyvyi_gh(self.aktyv(self.novyi)), self.falshyvyi_run(obrizanyi))
        self.assertIsNotNone(kod)
        self.assertFalse(os.path.exists(os.path.join(self.d, self.NAZVA)), "обрізаний файл не можна лишати в кеші")

    def test_neprydatnyi_meta_json(self):
        rows, err, kod, out = self.zapusk_r(self.falshyvyi_gh([], meta_json='{"roky": '), self.falshyvyi_run(b""))
        self.assertIsNotNone(kod)
        self.assertIn("непридатний", str(kod))

    def test_kesh_zbihaietsia_bez_zavantazhennia_i_mezhi(self):
        with open(os.path.join(self.d, self.NAZVA), "wb") as f:
            f.write(self.staryi)
        sidecar(os.path.join(self.d, self.NAZVA), f"{self.TAG}/77/sha256:{hashlib.sha256(self.staryi).hexdigest()}")
        rows, err, kod, out = self.zapusk_r(self.falshyvyi_gh(self.aktyv(self.staryi)), self.falshyvyi_run(b"NE MAIE"))
        self.assertEqual(rows, ["757/1/26"])
        p = chytaty(out + ".pidsumok.json")
        m = p["mezhi_perevirky"]
        self.assertEqual(m["kesh"][0]["stan"], "збігається з джерелом")
        self.assertTrue(any("18.12.2026" in t for t in m["ne_pidtverdzheno"]))


if __name__ == "__main__":
    unittest.main()
