"""Офлайн-тести skily_audyt.py: конфіг і шаблони, підстановки в команди, підсумок запуску, таблиця запусків,
версія одним файлом (дублікати, частини за бюджетом), розпізнавання секретів.

Автор: В'ячеслав Плескач. З 20.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import skily_audyt as S  # noqa: E402

# «Можливості покращення» черги Г рецензії R3 (№ 46): у пакеті аудиту (03_kod/sdi-tools) є лише файли однієї теми, тож
# тести, що перевіряють шаблони й файли ВСІХ тем конфігу, там пропускаються з поясненням; у клоні (є .git) — ні
# (TestPovnyiKlon стежить, щоб пропуск не спрацював у репозиторії).
POVNYI_KLON = all(pathlib.Path(KORIN, f).is_file() for f in
                  {t.get("shablon") for t in S.konfig()["temy"].values()} - {None})
TILKY_KLON = unittest.skipUnless(POVNYI_KLON, "у пакеті аудиту немає шаблонів і файлів інших тем — тест конфігу "
                                              "всіх тем запускається з клону sdi-tools")


class TestKonfig(unittest.TestCase):
    def setUp(self):
        self.cfg = S.konfig()
        self.temy = {tema: S.tema_konfig(self.cfg, tema) for tema in self.cfg["temy"]}

    @TILKY_KLON
    def test_temy_i_shablony(self):
        self.assertEqual(set(self.cfg["temy"]), {"edrsr", "edrsr_r3", "edrsr_r4", "praktyka", "praktyka_r3", "praktyka_r4",
                                                 "praktyka_r5"})
        for tema, t in self.temy.items():
            s = pathlib.Path(KORIN, t["shablon"]).read_text(encoding="utf-8")
            for k in ("{DATA}", "{VERSII}", "{TABLYTSIA_ZAPUSKIV}", "{NEMAIE}", "{POMICHENO}"):
                self.assertIn(k, s, f"{tema}: {k}")
            self.assertNotIn(S.VLASNYK_NOREPLY, s)
        self.assertTrue(pathlib.Path(KORIN, "skily_audyt_instruktsiia_proektu.md").is_file())

    @TILKY_KLON
    def test_kontrol_symptomiv(self):
        """Тема з ключем kontrol: скрипт існує, шаблон має {KONTROL}, скрипт кладеться в пакет (аудит практики, 20.12.2026)."""
        t = self.cfg["temy"]["praktyka"]
        self.assertEqual(t.get("kontrol"), "audyt_kontrol_praktyky.py")
        self.assertIn(t["kontrol"], t["sdi_tools"])
        self.assertIn("bezpechne_rozpakuvannia.py", t["sdi_tools"])   # № 35: test_vrp_kesh без нього не завантажувався
        self.assertIn("{KONTROL}", pathlib.Path(KORIN, t["shablon"]).read_text(encoding="utf-8"))

    @TILKY_KLON
    def test_kolonka_perevirka(self):
        for tema, t in self.temy.items():
            s = pathlib.Path(KORIN, t["shablon"]).read_text(encoding="utf-8")
            if "testy_paketa" in t:          # раунд 3: позначки В / К / О в таблиці рішень за № 1–36
                self.assertIn("**В**", s, tema)
            else:
                self.assertIn("| Перевірка |", s, tema)

    def test_zapusky(self):
        for tema, t in self.temy.items():
            ids = [z["id"] for z in t["zapusky"]]
            self.assertEqual(len(ids), len(set(ids)), tema)
            for z in t["zapusky"]:
                for k in ("id", "opys", "cmd", "pereviryty"):
                    self.assertIn(k, z, f"{tema} {z.get('id')}: {k}")
                self.assertIsInstance(z["cmd"], list)

    @TILKY_KLON
    def test_faily_sdi_tools_isnuiut(self):
        for tema, t in self.temy.items():
            for f in t["sdi_tools"]:
                self.assertTrue(pathlib.Path(KORIN, f).is_file(), f"{tema}: {f}")

    def test_pryvatni_ne_klonuiutsia(self):
        for t in self.temy.values():
            for opys in t["repo"].values():
                if opys["pryvatnyi"]:
                    self.assertFalse(opys["klonuvaty"], opys["repo"])

    def test_cjeu_lyshe_shar_cellar(self):
        # дані IUROPA (ліцензія CC BY-NC-SA) у пакет не потрапляють: cjeu.py — лише з публічним шаром CELLAR
        for z in self.temy["praktyka"]["zapusky"] + self.temy["praktyka_r3"]["zapusky"]:
            if "cjeu.py" in z["cmd"][0]:
                self.assertEqual(z.get("env", {}).get("CJEU_DZHERELO"), "cellar", z["id"])


class TestRaund3(unittest.TestCase):
    """1.4 (20.12.2026; аудит практики, етап 5): успадкування теми, таблиця стану № 1–36, P18–P19 без текстів."""

    def setUp(self):
        self.cfg = S.konfig()

    @TILKY_KLON
    def test_bazova_tema(self):
        t = S.tema_konfig(self.cfg, "praktyka_r3")
        b = S.tema_konfig(self.cfg, "praktyka")
        self.assertEqual(t["nazva"], "Audyt_Praktyka_R3")
        self.assertEqual([z["id"] for z in t["zapusky"]], [z["id"] for z in b["zapusky"]] + ["P19ф"])
        for z in t["zapusky"]:
            if "smysl_poshuk.py" in z["cmd"][0]:          # без текстів фрагментів (ПІБ), з розбором оцінок
                self.assertIn("--uryvok", z["cmd"]); self.assertEqual(z["cmd"][z["cmd"].index("--uryvok") + 1], "0")
                self.assertIn("--rozbir", z["cmd"])
        self.assertIn("audyt_testy_paketa.py", t["sdi_tools"]); self.assertIn("praktyka_poshuk.py", t["sdi_tools"])
        self.assertIn("sdi-poshuk", t["repo"]); self.assertIn("espl-hudoc", t["repo"])
        self.assertIn("Аудит_практики_раунд_2_рецензія", t["dokumenty"])
        s = pathlib.Path(KORIN, t["shablon"]).read_text(encoding="utf-8")
        for k in ("{STATUSY}", "{TESTY}", "{KONTROL}"):
            self.assertIn(k, s)

    def test_edrsr_r3(self):
        # 1.7: пакет раунду 3 аудиту ЄДРСР — склад edrsr, документи раундів і черг, код виправлень, матриця
        t = S.tema_konfig(self.cfg, "edrsr_r3")
        b = S.tema_konfig(self.cfg, "edrsr")
        self.assertEqual(t["nazva"], "Audyt_EDRSR_R3")
        self.assertEqual([z["id"] for z in t["zapusky"]], [z["id"] for z in b["zapusky"]])
        self.assertEqual(t["matrytsia"], "audyt_edrsr_matrytsia.json")
        for f in ("stan_zvirka.py", "audyt_matrytsia.py", "audyt_edrsr_matrytsia.json", "tests/test_audyt_edrsr_raund5.py",
                  "protokoly_poshuk.py"):
            self.assertIn(f, t["sdi_tools"])
            self.assertTrue(pathlib.Path(KORIN, f).is_file(), f)
        for d in ("Аудит_ЄДРСР_раунд_2_рецензія", "Аудит_ЄДРСР_третя_черга", "Звірка_дат_стадій_ОАСК_2026-12-20",
                  "Довідник_відкритих_даних_судів", "Довідник_стан_розгляду_справ"):      # розд. 4 — окремо з 24.12.2026 (№ 370)
            self.assertIn(d, t["dokumenty"])
        s = pathlib.Path(KORIN, t["shablon"]).read_text(encoding="utf-8")
        self.assertIn("{MATRYTSIA}", s)
        # тести з навмисними «секретами» (зразки для детектора) у пакет не йдуть — інакше пакет не створюється
        for f in ("tests/test_skily_audyt.py", "tests/test_audyt_spilne.py"):
            self.assertNotIn(f, t["sdi_tools"])

    def test_matrytsia_bez_klonu(self):
        # 1.7: без клону з git чи з неповною історією матриця не формується, причина — у «чого бракує»
        with tempfile.TemporaryDirectory() as d:
            nenul = []
            md = S.matrytsia_paketa(pathlib.Path(KORIN, "audyt_matrytsia.py"), pathlib.Path(d), KORIN, pathlib.Path(d), nenul)
            self.assertIn("не сформовано", md)
            self.assertTrue(nenul and "edrsr-tool" in nenul[0])
            nenul = []
            S.matrytsia_paketa(pathlib.Path(KORIN, "audyt_matrytsia.py"), None, KORIN, pathlib.Path(d), nenul)
            self.assertTrue(nenul)

    @TILKY_KLON
    def test_statusy_1_36(self):
        d = json.loads(pathlib.Path(KORIN, "audyt_praktyka_statusy.json").read_text(encoding="utf-8"))
        self.assertEqual([x["n"] for x in d["punkty"]], list(range(1, 37)))
        import audyt_kontrol_praktyky as K
        ids = {str(n) for n, *_ in K.PEREVIRKY}
        for x in d["punkty"]:
            for i in x["kontrol"]:
                self.assertIn(str(i), ids, f"№ {x['n']}: перевірки {i} немає в контролі")
            if not x["kontrol"]:
                self.assertTrue(x.get("do") and x.get("pislia"), f"№ {x['n']}: без контролю потрібні do і pislia")
        md, rez = S.statusy_tablytsia(pathlib.Path(KORIN, "audyt_praktyka_statusy.json"),
                                      {"9а": ("симптому немає", "")}, {"9а": ("симптом", "старий порядок")}, "тест")
        r9 = next(x for x in rez if x["n"] == 9)
        self.assertIn("симптом (9а): старий порядок", r9["do_faktychno"])
        self.assertIn("симптому немає (9а)", r9["pislia_faktychno"])
        self.assertEqual(md.count("\n| "), 37)       # шапка таблиці + 36 рядків


class TestTestyPaketa(unittest.TestCase):
    """audyt_testy_paketa.py (№ 35): архів розпаковується в нову теку; тест, модуль якого не імпортується, —
    «не завантажено», а не мовчки відсутній; пропуск — з причиною; обов'язкові тести мають пройти."""

    def paket(self, t, z_modulem):
        import zipfile
        P = pathlib.Path(t, "src", "Audyt_X")
        tests = P / "03_kod" / "sdi-tools" / "tests"
        tests.mkdir(parents=True)
        (P / "02_skily").mkdir()
        (tests / "test_vrp_kesh.py").write_text(
            "import unittest\nimport bezpechne_rozpakuvannia\n"
            "class T(unittest.TestCase):\n    def test_kesh(self): pass\n", encoding="utf-8")
        (tests / "test_praktyka.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test_a(self): pass\n"
            "    @unittest.skip('немає пакета')\n    def test_b(self): pass\n", encoding="utf-8")
        if z_modulem:
            (P / "03_kod" / "sdi-tools" / "bezpechne_rozpakuvannia.py").write_text("X = 1\n", encoding="utf-8")
        zp = pathlib.Path(t, "p.zip")
        with zipfile.ZipFile(zp, "w") as z:
            for f in P.rglob("*"):
                if f.is_file():
                    z.write(f, f"Audyt_X/{f.relative_to(P).as_posix()}")
        return zp

    def zapusk(self, zp, t):
        import subprocess
        j = pathlib.Path(t, "r.json")
        r = subprocess.run([sys.executable, "-I", os.path.join(KORIN, "audyt_testy_paketa.py"), "--arkhiv", str(zp),
                            "--json", str(j)], capture_output=True, text=True, timeout=300)
        return r.returncode, json.loads(j.read_text(encoding="utf-8"))

    def test_ne_zavantazheno(self):
        with tempfile.TemporaryDirectory() as t:
            kod, d = self.zapusk(self.paket(t, False), t)
        self.assertEqual(kod, 1)
        kesh = next(n for n in d["nabory"] if n["nabir"] == "sdi-tools: test_vrp_kesh")
        self.assertEqual(kesh["lichba"], {"не завантажено": 1})
        o = next(o for o in d["oboviazkovi"] if o["kliuch"] == "test_vrp_kesh.")
        self.assertEqual(o["proishly"], 0)

    def test_usi_zavantazheni(self):
        with tempfile.TemporaryDirectory() as t:
            kod, d = self.zapusk(self.paket(t, True), t)
        pr = next(n for n in d["nabory"] if n["nabir"] == "sdi-tools: test_praktyka")
        self.assertEqual(pr["lichba"], {"пройдено": 1, "пропущено": 1})
        self.assertIn("немає пакета", next(x["info"] for x in pr["testy"] if x["stan"] == "пропущено"))
        kesh = next(n for n in d["nabory"] if n["nabir"] == "sdi-tools: test_vrp_kesh")
        self.assertEqual(kesh["lichba"], {"пройдено": 1})
        self.assertIn("arkhiv", d)
        self.assertEqual(kod, 1)        # обов'язкових тестів cjeu-indeks (DuckDB) у штучному пакеті немає


class TestZvirkaKopiiPaketa(unittest.TestCase):
    """audyt_testy_paketa.py 1.5.0 (реєстр пропозицій № 301): 22.12.2026 одна з трьох копій hudoc.py у пакеті лишилася
    старою — 9 невдач тестів, хоча код правильний. Розбіжність копій називається до тестів, а не виглядає як вада коду."""
    MISTSIA = ("02_skily/praktyka-espl/scripts/hudoc.py", "03_kod/sdi-tools/skills/praktyka-espl/scripts/hudoc.py",
               "03_kod/espl-hudoc/hudoc.py")

    def setUp(self):
        import audyt_testy_paketa as A
        self.A = A
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.P = pathlib.Path(t.name, "pak")
        self.slid = pathlib.Path(t.name, "vykonano.txt")
        for f in self.MISTSIA:
            self.pysaty(f, 'VERSIA = "2.0"\n')
        for f in ("02_skily/praktyka-espl/SKILL.md", "03_kod/sdi-tools/skills/praktyka-espl/SKILL.md"):
            self.pysaty(f, "# скіл\n")
        self.pysaty("03_kod/espl-hudoc/tests/hudoc.py", "# однойменний файл тестів — не джерело\n")
        self.pysaty("03_kod/cjeu-cellar/tests/test_a.py",
                    "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n"
                    f"        open({str(self.slid)!r}, 'a').write('x')\n")
        for n, v in (("NABORY", [("cjeu-cellar", "cjeu-cellar", ("discover", "tests", "test_*.py"))]), ("OBOVIAZKOVI", {})):
            p = patch.object(A, n, v)
            p.start()
            self.addCleanup(p.stop)

    def pysaty(self, f, t):
        (self.P / f).parent.mkdir(parents=True, exist_ok=True)
        (self.P / f).write_text(t, encoding="utf-8")

    def derevo(self):
        return {f.relative_to(self.P).as_posix(): f.read_bytes() for f in self.P.rglob("*") if f.is_file()}

    def test_zbihaiutsia(self):
        rez = self.A.vykonaty(self.P)
        self.assertEqual([(x["fail"], x["stan"], len(x["mistsia"])) for x in rez["kopii"]],
                         [("praktyka-espl/SKILL.md", "збігається", 2), ("praktyka-espl/scripts/hudoc.py", "збігається", 3)])
        self.assertTrue(rez["dobre"])
        self.assertTrue(self.slid.exists())
        self.assertIn("звірено 2, усі збігаються", self.A.markdown(rez))

    def test_stara_kopiia_u_kozhnomu_mistsi(self):
        for f in self.MISTSIA:
            with self.subTest(f=f):
                self.pysaty(f, 'VERSIA = "1.0"\n')
                do = self.derevo()
                rez = self.A.vykonaty(self.P)
                self.assertIn("praktyka-espl/scripts/hudoc.py", rez["zupyneno"])
                self.assertFalse(rez["dobre"])
                self.assertEqual(rez["nabory"], [])
                self.assertFalse(self.slid.exists(), "тести запущено попри розбіжність")
                self.assertEqual(self.derevo(), do, "дерево змінено до зупинки")
                md = self.A.markdown(rez)
                for m in self.MISTSIA:
                    self.assertIn(m, md)
                self.assertEqual((md.count("версія 1.0"), md.count("версія 2.0")), (1, 2))
                self.pysaty(f, 'VERSIA = "2.0"\n')

    def test_inshyi_fail_skila_i_vidsutnii(self):
        skil = "03_kod/sdi-tools/skills/praktyka-espl/"
        self.pysaty(skil + "SKILL.md", "# старий\n")
        self.assertIn("praktyka-espl/SKILL.md", self.A.vykonaty(self.P)["zupyneno"])
        (self.P / skil / "SKILL.md").unlink()
        rez = self.A.vykonaty(self.P)
        self.assertEqual([x["stan"] for x in rez["kopii"]], ["бракує", "збігається"])
        self.assertIn(f"`{skil}SKILL.md` — немає", self.A.markdown(rez))

    def test_kesh_python_i_dzherela(self):
        """Кеш Python — не розбіжність; з кількох однаково близьких однойменних файлів досить збігу з одним; скрипт лише
        в скілі (без джерела й другої теки) — не розбіжність, без другої теки скрипт звіряється з джерелом."""
        import shutil
        self.pysaty("03_kod/sdi-tools/skills/praktyka-espl/scripts/__pycache__/hudoc.pyc", "x")
        self.pysaty("03_kod/inshe/hudoc.py", "# інший однойменний скрипт\n")
        self.assertNotIn("zupyneno", self.A.vykonaty(self.P))
        shutil.rmtree(self.P / "03_kod/sdi-tools")
        self.pysaty("02_skily/praktyka-espl/scripts/lyshe_skil.py", "x = 1\n")
        self.assertEqual([(x["fail"], x["stan"]) for x in self.A.zvirka_kopii(self.P)],
                         [("praktyka-espl/scripts/hudoc.py", "збігається")])
        self.pysaty(self.MISTSIA[0], "# старий\n")
        self.assertEqual([x["stan"] for x in self.A.zvirka_kopii(self.P)], ["різниться"])
        # однойменний файл тестів, що збігся зі старою копією, не приховує розбіжності з джерелом
        self.pysaty("03_kod/espl-hudoc/tests/hudoc.py", "# старий\n")
        do = self.derevo()
        self.assertIn("hudoc.py", self.A.vykonaty(self.P)["zupyneno"])
        self.assertEqual(self.derevo(), do, "теку скіла створено до зупинки")

    def test_popry_kopii(self):
        self.pysaty(self.MISTSIA[1], 'VERSIA = "1.0"\n')
        rez = self.A.vykonaty(self.P, popry_kopii=True)
        self.assertTrue(self.slid.exists())
        self.assertEqual(rez["usogo"], {"пройдено": 1})
        self.assertFalse(rez["dobre"])
        self.assertIn("є розбіжності", self.A.markdown(rez))

    def test_kod_i_zbirach_paketa(self):
        """Командний рядок: код 3, JSON замість звіту попереднього запуску; skily_audyt.py називає причину в «чого бракує»."""
        import shutil
        self.pysaty(self.MISTSIA[1], 'VERSIA = "1.0"\n')
        zp = shutil.make_archive(str(self.P.parent / "p"), "zip", self.P.parent, "pak")
        K = self.P.parent / "K"
        K.mkdir()
        (K / "testy_paketa.json").write_text('{"dobre": true}', encoding="utf-8")
        nenul = []
        with patch("builtins.print"):
            md = S.testy_paketa(pathlib.Path(KORIN, "audyt_testy_paketa.py"), zp, K, nenul)
        self.assertEqual(len(nenul), 1)
        self.assertIn("не запускалися", nenul[0])
        self.assertIn("praktyka-espl/scripts/hudoc.py", nenul[0])
        self.assertIn(self.MISTSIA[1], md)
        self.assertFalse(json.loads((K / "testy_paketa.json").read_text(encoding="utf-8"))["dobre"])
        r = __import__("subprocess").run([sys.executable, "-I", os.path.join(KORIN, "audyt_testy_paketa.py"), "--arkhiv", zp],
                                         capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 3, r.stderr)


class TestZapusky(unittest.TestCase):
    def test_pidstavyty(self):
        self.assertEqual(S.pidstavyty("{T}/datagov.py", {"T": "/x"}), "/x/datagov.py")
        self.assertEqual(S.pidstavyty("--reg {DYSK}/r.csv", {"DYSK": "/d"}), "--reg /d/r.csv")

    def test_pidsumok(self):
        log = "Завантажую…\nВідібрано 32 документів за 0.1 с → K1.tsv\n  2024: індекс\n"
        self.assertTrue(S.pidsumok(log, "^Відібрано").startswith("Відібрано 32"))
        self.assertEqual(S.pidsumok(log, "^немає такого"), "2024: індекс")
        self.assertEqual(S.pidsumok("", None), "—")

    def test_tablytsia(self):
        z = {"id": "K1", "opys": "справа", "cmd": ["/a/edrsr.py", "meta", "--case", "1|2"], "pereviryty": "повнота"}
        t = S.tablytsia([(z, 0, 3.2, "Відібрано 32 | x")])
        self.assertIn("| K1 | справа | `edrsr.py meta --case 1|2`", t)
        self.assertIn("| 0 | 3.2 |", t)                 # 1.4 (№ 32): код і час — окремими колонками
        self.assertIn("Відібрано 32 / x", t)
        self.assertIn("не запускалося", S.tablytsia([(z, None, None, None)]))


class TestParametryZapuskiv(unittest.TestCase):
    """№ 218 реєстру пропозицій (20.12.2026): число P02 не вдалося відтворити — у пакеті не було дати індексу, а команда
    в таблиці обрізалася. Тепер кожен запуск має повний командний рядок, теку, час і стан індексу скрипта."""

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        T = pathlib.Path(self.t.name)
        (T / "kesh" / "indeks").mkdir(parents=True)
        (T / "kesh" / "indeks" / "meta.json").write_text(json.dumps(
            {"zibrano": "2026-12-14T03:40:00Z", "versiia_skrypta": "0.6.0", "sha256_gz": "ab" * 32, "echr": 1}))
        self.skrypt = T / "hudoc.py"
        self.skrypt.write_text("import sys\nprint('Знайдено 56 рішень', sys.argv[1:])\n")
        self.K = T / "K"
        self.K.mkdir()
        self.env = dict(os.environ, HUDOC_CACHE=str(T / "kesh"))
        self.z = {"id": "P02", "opys": "ЄСПЛ", "pereviryty": "лічба", "rezultat": "^Знайдено",
                  "cmd": ["{T}/hudoc.py", "meta", "--derzhava", "UKR", "--porushennia", "6-1", "--vid", "2025-12-01",
                          "--vyvid", "P02_espl_meta.tsv"]}

    def tearDown(self):
        self.t.cleanup()

    def vykonaty(self):
        return S.vykonaty(self.z, self.K, {"T": self.skrypt.parent}, self.env)

    def test_parametry_u_paketi(self):
        self.vykonaty()
        z = json.loads((self.K / "zapusky.json").read_text(encoding="utf-8"))
        p = z["P02"]
        self.assertIn("--vid 2025-12-01 --vyvid P02_espl_meta.tsv", p["komanda"])
        self.assertEqual(p["shablon"], " ".join(self.z["cmd"]))
        self.assertEqual(p["indeksy"]["HUDOC"]["zibrano"], "2026-12-14T03:40:00Z")
        self.assertEqual(p["kod"], 0)
        self.assertTrue(p["pochatok"].endswith("Z"))

    def test_shapka_logu(self):
        self.vykonaty()
        log = (self.K / "P02.log").read_text(encoding="utf-8")
        self.assertIn("# індекс HUDOC: зібрано 2026-12-14T03:40:00Z", log)
        self.assertIn("# тека запуску:", log)

    def test_tablytsia_povna_komanda_i_indeks(self):
        rez = self.vykonaty()
        t = S.tablytsia([(rez[3] if len(rez) > 3 else self.z, rez[0], rez[1], rez[2])])
        self.assertIn("--vyvid P02_espl_meta.tsv`", t)
        self.assertIn("HUDOC від 14.12.2026", t)


class TestKartaISekundy32(unittest.TestCase):
    """Незалежний аудит ЄДРСР № 32 (skily_audyt.py 1.4): карта шляхів пакета; час запуску окремо від сторінок PDF."""

    def test_storinky_okremo_vid_sekund(self):
        p = S.pokaznyky_vyvodu("Відібрано 32 документи\nPDF: 32 документів, 99 сторінок → K6_rishennia.pdf\n"
                               "Індекс охоплює 01.01.2023–30.11.2026")
        self.assertEqual((p["dokumentiv_pdf"], p["storinok_pdf"]), (32, 99))
        self.assertIn("Індекс охоплює 01.01.2023–30.11.2026", p["mezhi_danykh"])
        z = {"id": "K6", "opys": "тексти", "cmd": ["/a/edrsr.py", "texts"], "pereviryty": "—", "_parametry": dict(p, sekund=5.0)}
        t = S.tablytsia([(z, 0, 5.0, "PDF: 32 документів, 99 сторінок")])
        self.assertIn("| 0 | 5.0 |", t)
        self.assertIn("PDF: 32 док., 99 стор.", t)

    def test_karta_shliakhiv(self):
        with tempfile.TemporaryDirectory() as d:
            K = pathlib.Path(d)
            (K / "K6_teksty").mkdir()
            (K / "K6_teksty" / "_manifest.json").write_text("{}")
            (K / "K1_sprava.tsv").write_text("doc_id\n1\n")
            (K / "K1_sprava.tsv.pidsumok.json").write_text(json.dumps(
                {"teksty": {"manifest": "K6_texts/_manifest.json"}, "vyhid": "K1_sprava.tsv"}))
            z = {"id": "K6", "cmd": ["{EDRSR}", "texts", "--in", "K1_sprava.tsv", "--dir", "K6_teksty"],
                 "dali": [["{EDRSR}", "report", "--pdf", "K6_rishennia.pdf"]]}
            karta = S.karta_shliakhiv(K, [(z, 0, 1.0, "")], {"*.pdf": "виключено з пакета (розмір)"})
            za = {k["shliakh"]: k for k in karta}
            self.assertEqual(za["K6_texts/_manifest.json"]["u_paketi"], "K6_teksty/_manifest.json")
            self.assertEqual(za["K6_rishennia.pdf"]["prychyna"], "виключено з пакета (розмір)")
            self.assertNotIn("K1_sprava.tsv", za)
            self.assertTrue((K / "karta_shliakhiv.md").is_file())


class TestOdnymFailom(unittest.TestCase):
    def test_dublikaty_i_chastyny(self):
        with tempfile.TemporaryDirectory() as d:
            P = pathlib.Path(d) / "pak"
            (P / "02_skil").mkdir(parents=True)
            (P / "03_kod").mkdir()
            (P / "00_ЗАВДАННЯ.md").write_text("завдання\n", encoding="utf-8")
            (P / "02_skil" / "a.py").write_text("x = 1\n" * 300, encoding="utf-8")
            (P / "03_kod" / "a_kopiia.py").write_text("x = 1\n" * 300, encoding="utf-8")
            (P / "03_kod" / "b.py").write_text("y = 2\n" * 300, encoding="utf-8")
            (P / "03_kod" / "r.xlsx").write_bytes(b"PK\x03\x04")
            odn = S.odnym_failom(P, "Тест", str(pathlib.Path(d) / "T"), 10_000_000)
            self.assertEqual(len(odn), 1)
            t = odn[0].read_text(encoding="utf-8")
            self.assertTrue(t.index("00_ЗАВДАННЯ.md") < t.index("02_skil/a.py") < t.index("03_kod/b.py"))
            self.assertIn("тотожний файлу 02_skil/a.py", t)
            self.assertIn("r.xlsx === (лише в ZIP", t)
            chastyny = S.odnym_failom(P, "Тест", str(pathlib.Path(d) / "T2"), 600)
            self.assertGreater(len(chastyny), 1)
            self.assertTrue(all("_chastyna" in f.name for f in chastyny))


class TestRaund4(unittest.TestCase):
    """1.8 (20.12.2026; аудит практики, етап R3-5): пакет раунду 4 — тема praktyka_r4 на основі praktyka_r3 (вкладене
    успадкування), стан № 1–36 і Н1–Н13, тести аудитора до / після, фільтр тестів і перевірок із викликами Judex,
    звірка копій скриптів, протокол передачі з SHA-256 кінцевого ZIP."""

    def setUp(self):
        self.cfg = S.konfig()

    @TILKY_KLON
    def test_tema_r4(self):
        t = S.tema_konfig(self.cfg, "praktyka_r4")
        r3 = S.tema_konfig(self.cfg, "praktyka_r3")
        self.assertEqual(t["nazva"], "Audyt_Praktyka_R4")
        # вкладене успадкування: склад R3 (P18, P19 без текстів, P19ф) — без змін
        self.assertEqual([z["id"] for z in t["zapusky"]], [z["id"] for z in r3["zapusky"]])
        self.assertEqual({z["id"]: z["cmd"] for z in t["zapusky"]}, {z["id"]: z["cmd"] for z in r3["zapusky"]})
        for d in ("Аудит_практики_раунд_2_рецензія", "Аудит_практики_раунд_3_рецензія",
                  "Аудит_практики_раунд_3_рішення_і_план", "Аудит_практики_контекст_і_план"):
            self.assertIn(d, t["dokumenty"])
        pv = t["repo"]["postanovi_VP-VS-monitoring"]["faily"]
        for f in ("vpvs_daidzhest.py", "indeks/Реєстр_постанов_ВП_ВС.csv", "tests/test_reiestr.py",
                  "indeks/Реєстр_ВП_ВС_альтернативні_записи.csv"):
            self.assertIn(f, pv)
        self.assertIn("otsinka/p19", t["repo"]["sdi-poshuk"]["teky"])
        self.assertEqual(set(t["vykliuchyty_testy"]), {"test_judex.", "Pokhodzhennia31"})
        self.assertEqual(set(t["kontrol_bez"]), {"31"})
        self.assertEqual(t["testy_audytora"]["sha256"], "698c38f3b77d460c331e6c055e8fbaa41005d75731ec22ec0f7d9f13e21a45b0")
        self.assertTrue(t.get("zvirka_kopii"))
        s = pathlib.Path(KORIN, t["shablon"]).read_text(encoding="utf-8")
        for k in ("{STATUSY}", "{TESTY}", "{KONTROL}", "{TESTY_AUDYTORA}", "{ZVIRKA_KOPII}", "{TESTY_DO_PISLIA}"):
            self.assertIn(k, s)
        for f in (t["statusy"], "audyt_kontrol_praktyky.py", "audyt_testy_paketa.py", "vpvs_docx_zvirka.py"):
            self.assertIn(f, t["sdi_tools"])

    @TILKY_KLON
    def test_statusy_r4(self):
        t = S.tema_konfig(self.cfg, "praktyka_r4")
        d = json.loads(pathlib.Path(KORIN, t["statusy"]).read_text(encoding="utf-8"))
        ids = [str(x["n"]) for x in d["punkty"]]
        self.assertEqual(ids, [str(i) for i in range(1, 37)] + [f"Н{i}" for i in range(1, 14)])
        import audyt_kontrol_praktyky as K
        vidomi = {str(n) for n, *_ in K.PEREVIRKY}
        for x in d["punkty"]:
            for k in ("status", "rishennia_r3", "etap", "versii", "testy", "zalyshok"):
                self.assertIn(k, x, f"{x['n']}: {k}")
            for k in x.get("kontrol", []):
                self.assertIn(str(k), vidomi, f"{x['n']}: перевірки {k} немає в контролі")

    def test_kontrol_bez(self):
        import audyt_kontrol_praktyky as K
        vyklykano = []
        perevirky = [(31, "judex_cj", "judex", lambda m: vyklykano.append(31) or (False, "")),
                     ("Н1", "praktyka_poshuk", "інша", lambda m: (False, "ок"))]
        with tempfile.TemporaryDirectory() as d, patch.object(K, "PEREVIRKY", perevirky), \
                patch.object(K, "zavantazhyty", return_value=(object(), "")):
            (pathlib.Path(d) / "03_kod").mkdir()
            rez, _ = K.vykonaty(pathlib.Path(d), bez={"31": "виклики Judex"})
        self.assertEqual(vyklykano, [])
        self.assertEqual([(x["n"], x["stan"]) for x in rez], [(31, "виключено"), ("Н1", "симптому немає")])
        self.assertIn("Judex", rez[0]["vyvid"])

    def test_vykliuchennia_testiv(self):
        import audyt_testy_paketa as A
        with tempfile.TemporaryDirectory() as d:
            P = pathlib.Path(d) / "pak"
            tt = P / "03_kod" / "cjeu-cellar" / "tests"
            tt.mkdir(parents=True)
            slid = pathlib.Path(d) / "vykonano.txt"
            (tt / "test_judex.py").write_text(
                "import unittest\nclass Judex(unittest.TestCase):\n    def test_a(self):\n"
                f"        open({str(slid)!r}, 'a').write('judex')\n", encoding="utf-8")
            (tt / "test_inshyi.py").write_text(
                "import unittest\nclass Pokhodzhennia31(unittest.TestCase):\n    def test_b(self): raise RuntimeError\n"
                "class Inshyi(unittest.TestCase):\n    def test_c(self): pass\n", encoding="utf-8")
            with patch.object(A, "NABORY", [("cjeu-cellar", "cjeu-cellar", ("discover", "tests", "test_*.py"))]), \
                    patch.object(A, "OBOVIAZKOVI", {}):
                rez = A.vykonaty(P, vykliuchyty={"test_judex.": "Judex", "Pokhodzhennia31": "Judex"})
            self.assertFalse(slid.exists(), "виключений тест виконано")
            st = {x["test"]: x["stan"] for x in rez["nabory"][0]["testy"]}
            self.assertEqual(st["cjeu-cellar/test_judex.Judex.test_a"], "виключено")
            self.assertEqual(st["cjeu-cellar/test_inshyi.Pokhodzhennia31.test_b"], "виключено")
            self.assertEqual(st["cjeu-cellar/test_inshyi.Inshyi.test_c"], "пройдено")
            self.assertTrue(rez["dobre"])
            self.assertEqual(rez["vykliucheno"], {"test_judex.": "Judex", "Pokhodzhennia31": "Judex"})

    def test_postanovi_u_naborakh(self):
        import audyt_testy_paketa as A
        self.assertIn(("discover", "tests", "test_reiestr.py"),
                      [n[2] for n in A.NABORY if n[1] == "postanovi_VP-VS-monitoring"])

    def test_pidhotovka_postanovi(self):
        # test_reiestr.py копіює indeks/Індекс_практики_ВП_ВС.md; робочого індексу (з іменами — № 8) у пакеті немає —
        # підготовка дерева бере публічну копію з 06_indeksy_i_dobirky і записує це у звіт
        import audyt_testy_paketa as A
        with tempfile.TemporaryDirectory() as d:
            P = pathlib.Path(d)
            (P / "03_kod/postanovi_VP-VS-monitoring/tests").mkdir(parents=True)
            (P / "03_kod/postanovi_VP-VS-monitoring/indeks").mkdir()
            (P / "06_indeksy_i_dobirky").mkdir()
            (P / "06_indeksy_i_dobirky/Індекс_практики_ВП_ВС_публічний.md").write_text("# публічний\n", encoding="utf-8")
            dii = A.pidhotovka(P)
            self.assertEqual((P / "03_kod/postanovi_VP-VS-monitoring/indeks/Індекс_практики_ВП_ВС.md").read_text(encoding="utf-8"),
                             "# публічний\n")
            self.assertTrue(any("Індекс_практики_ВП_ВС_публічний.md" in x for x in dii))

    def test_zvirka_kopii(self):
        with tempfile.TemporaryDirectory() as d:
            P = pathlib.Path(d)
            for f, t in (("02_skily/praktyka-espl/scripts/hudoc.py", 'VERSIA = "0.10.0"\n'),
                         ("03_kod/espl-hudoc/hudoc.py", 'VERSIA = "0.10.0"\n'),
                         ("02_skily/praktyka-codices/scripts/codices.py", 'VERSION = "1.7.0"\n'),
                         ("03_kod/codices-indeks/codices.py", 'VERSION = "1.6.0"\n'),
                         ("02_skily/praktyka-cjeu/scripts/cjeu.py", "x = 1\n")):
                (P / f).parent.mkdir(parents=True, exist_ok=True)
                (P / f).write_text(t, encoding="utf-8")
            rez = {x["kopiia"]: x for x in S.zvirka_kopii(P)}
            self.assertEqual(rez["02_skily/praktyka-espl/scripts/hudoc.py"]["stan"], "збігається")
            self.assertEqual(rez["02_skily/praktyka-codices/scripts/codices.py"]["stan"], "різниться")
            self.assertEqual(rez["02_skily/praktyka-codices/scripts/codices.py"]["versii"], "1.7.0 / 1.6.0")
            self.assertEqual(rez["02_skily/praktyka-cjeu/scripts/cjeu.py"]["stan"], "джерела в пакеті немає")

    def test_rozbir_unittest(self):
        vyvid = ("test_a (__main__.R3.test_a) ... ok\n"
                 "test_b (__main__.R3.test_b) ... zhyvo: з кешу\nFAIL\n"
                 "test_c (__main__.R3.test_c) ... ERROR\n"
                 "test_d (__main__.R3.test_d) ... skipped 'немає'\n\nRan 4 tests in 0.1s\n")
        self.assertEqual(S.rozibraty_unittest(vyvid),
                         {"R3.test_a": "OK", "R3.test_b": "FAIL", "R3.test_c": "ERROR", "R3.test_d": "пропущено"})

    def test_dani_v_paketi_u_protokoli(self):
        # 1.8.3 («Можливості покращення» R4): SHA-256 і коміт файлів dani/ пакета — у протоколі передачі
        import hashlib
        with tempfile.TemporaryDirectory() as t:
            P = pathlib.Path(t) / "Pak"
            d = P / "03_kod" / "sdi-tools" / "dani"
            d.mkdir(parents=True)
            (d / "vpvs_docx_etalon.csv").write_bytes(b"id\n1\n")
            et = S.dani_v_paketi(P)
            kl = "`dani/vpvs_docx_etalon.csv`"
            self.assertIn(kl, et)
            self.assertIn(hashlib.sha256(b"id\n1\n").hexdigest(), et[kl])
            z = pathlib.Path(t) / "a.zip"
            z.write_bytes(b"x")
            txt = S.protokol_peredachi(z, {"дані sdi-tools у пакеті (SHA-256 · коміт)": et}, "т").read_text(encoding="utf-8")
            self.assertIn("vpvs_docx_etalon.csv", txt)
            self.assertEqual(S.dani_v_paketi(pathlib.Path(t) / "nema"), {})

    def test_stan_komitu(self):
        # 1.13.0: коміт поза main і зміни без коміту — видно; пакет раунду 5 практики називав коміт, якого після rebase немає
        import subprocess
        with tempfile.TemporaryDirectory() as t:
            def git(d, *a):
                subprocess.run(["git", "-C", str(d), "-c", "user.name=a", "-c", "user.email=a@a", *a], check=True, capture_output=True)
            t = pathlib.Path(t)
            dzh, kl = t / "dzh", t / "kl"
            dzh.mkdir()
            self.assertEqual(S.stan_komitu(dzh), "не в git")
            git(dzh, "init", "-b", "main")
            (dzh / "f").write_text("1")
            git(dzh, "add", "f")
            git(dzh, "commit", "-m", "1")
            self.assertRegex(S.stan_komitu(dzh), r"^[0-9a-f]{7,} \d{4}-\d\d-\d\d; origin/main невідомий$")
            git(t, "clone", str(dzh), str(kl))
            self.assertRegex(S.stan_komitu(kl), r"^[0-9a-f]{7,} \d{4}-\d\d-\d\d$")
            (kl / "f").write_text("2")
            self.assertTrue(S.stan_komitu(kl).endswith("; є зміни без коміту"))
            git(kl, "commit", "-am", "2")
            self.assertTrue(S.stan_komitu(kl).endswith("; НЕ в main"))
            (kl / "p").mkdir()
            self.assertEqual(S.stan_komitu(kl / "p"), "не в git")

    def test_ochikuvani_vidminnosti(self):
        # 1.8.1 (реєстр пропозицій № 249): відома за задумом невдача тесту аудитора — не нестача пакета й не код 1;
        # нова невдача іншого тесту і «очікувана» відмінність, що зникла, — видно в «чого бракує»
        och = {"R3.test_N2_run": "межа run іншого формату — лише якщо слово є в тексті; AudytRaund3"}
        rez = S.otsinka_audytora({"R3.test_N1_date": "OK", "R3.test_N2_run": "FAIL"}, 1, och)
        self.assertEqual(rez["nespodivani"], [])
        self.assertEqual(rez["za_zadumom"], ["R3.test_N2_run"])
        rez = S.otsinka_audytora({"R3.test_N1_date": "FAIL", "R3.test_N2_run": "FAIL"}, 1, och)
        self.assertEqual(rez["nespodivani"], ["R3.test_N1_date"])
        rez = S.otsinka_audytora({"R3.test_N1_date": "OK", "R3.test_N2_run": "OK"}, 0, och)
        self.assertEqual(rez["znykly"], ["R3.test_N2_run"])
        rez = S.otsinka_audytora({}, 1, och)                 # процес упав, тестів не розібрано
        self.assertTrue(rez["nespodivani"])
        t = S.tema_konfig(self.cfg, "praktyka_r4")
        self.assertIn("R3.test_N2_run", t["testy_audytora"]["ochikuvani_vidminnosti"])
        self.assertIn("AudytRaund3", t["testy_audytora"]["ochikuvani_vidminnosti"]["R3.test_N2_run"])

    def test_protokol_peredachi(self):
        with tempfile.TemporaryDirectory() as d:
            z = pathlib.Path(d) / "Audyt_X_2026-12-20.zip"
            z.write_bytes(b"PK test")
            f = S.protokol_peredachi(z, {"faiiv": 3, "vkhody": {"попередній пакет": "abc"}}, "Аудит X")
            import hashlib
            h = hashlib.sha256(b"PK test").hexdigest()
            self.assertIn(h, f.read_text(encoding="utf-8"))
            self.assertEqual(pathlib.Path(str(z) + ".sha256").read_text(encoding="utf-8"), f"{h}  {z.name}\n")
            self.assertFalse(f.name.endswith(".zip"))


class TestRaund5Praktyky(unittest.TestCase):
    """1.12.0 (21.12.2026): тема praktyka_r5 — вузький пакет після перенесення R4 Plus: стан № 1–36 і Н1–Н22, у завданні —
    лише змінені пункти, рішення рецензії R4, додаткові результати поза скриптом (P19 на NAS)."""

    def setUp(self):
        self.cfg = S.konfig()

    @TILKY_KLON
    def test_tema_r5(self):
        t = S.tema_konfig(self.cfg, "praktyka_r5")
        r4 = S.tema_konfig(self.cfg, "praktyka_r4")
        ids = [z["id"] for z in t["zapusky"]]
        self.assertEqual(ids[:len(r4["zapusky"])], [z["id"] for z in r4["zapusky"]])
        self.assertEqual(ids[len(r4["zapusky"]):], [f"P{i}" for i in range(20, 27)])
        self.assertEqual(t["testy_audytora"]["sha256"], "238c128b49a21aaf037fc276edc460e66794af44ee283635d5129e4eea7076bf")
        self.assertEqual(set(t["testy_audytora"]["ochikuvani_vidminnosti"]), {"R3.test_N2_run", "R4.test_20_space"})
        self.assertIn("tests/test_p19_r4.py", t["repo"]["sdi-poshuk"]["faily"])
        for f in ("dani/vpvs_docx_etalon.csv", "vpvs_docx_zvirka.py", "audyt_spilne.py", t["statusy"], t["shablon"]):
            self.assertIn(f, t["sdi_tools"])
        self.assertEqual(set(t["kontrol_bez"]), {"31"})
        s = pathlib.Path(KORIN, t["shablon"]).read_text(encoding="utf-8")
        for k in ("{STATUSY}", "{TESTY}", "{KONTROL}", "{TESTY_AUDYTORA}", "{ZVIRKA_KOPII}", "{TESTY_DO_PISLIA}"):
            self.assertIn(k, s)

    @TILKY_KLON
    def test_statusy_r5(self):
        import audyt_kontrol_praktyky as K
        t = S.tema_konfig(self.cfg, "praktyka_r5")
        d = json.loads(pathlib.Path(KORIN, t["statusy"]).read_text(encoding="utf-8"))
        ids = [str(x["n"]) for x in d["punkty"]]
        self.assertEqual(ids, [str(i) for i in range(1, 37)] + [f"Н{i}" for i in range(1, 23)])
        self.assertTrue({str(n) for n in t["statusy_u_zavdanni"]} <= set(ids))
        vidomi = {str(n) for n, *_ in K.PEREVIRKY}
        for x in d["punkty"]:
            for k in ("status", "rishennia_r4", "etap", "versii", "testy", "zalyshok"):
                self.assertIn(k, x, f"{x['n']}: {k}")
            self.assertTrue({str(k) for k in x["kontrol"]} <= vidomi, x["n"])
        # рішення рецензії R4: 39 закрити, 9 відкрито, 1 — докази
        r4 = [x["rishennia_r4"] for x in d["punkty"][:49]]
        self.assertEqual([r4.count(k) for k in ("закрити", "залишити відкритим", "потрібні докази")], [39, 9, 1])

    def test_statusy_tablytsia_vybir(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "s.json"
            f.write_text(json.dumps({"punkty": [{"n": 1, "status": "а", "rishennia_r3": "старе", "rishennia_r4": "нове"},
                                                {"n": "Н2", "status": "б", "rishennia_r3": "лише R3"}, {"n": 3, "status": "в"}]}),
                         encoding="utf-8")
            md, rez = S.statusy_tablytsia(f, {}, {}, "")
            self.assertEqual(len(rez), 3)
            self.assertIn("а (рецензія R4: нове)", md)
            self.assertNotIn("старе", md)
            self.assertIn("б (рецензія R3: лише R3)", md)
            _, rez = S.statusy_tablytsia(f, {}, {}, "", ["Н2", 3])
            self.assertEqual([x["n"] for x in rez], ["Н2", 3])

    def test_versiia_kontroliu(self):
        """Рядок VERSION скрипта контролю — та сама версія, що першою в шапці (у 1.8.1 розходилися)."""
        import re
        import audyt_kontrol_praktyky as K
        self.assertEqual(re.search(r"Версія (\d+\.\d+\.\d+)", K.__doc__)[1], K.VERSION)


class TestSekrety(unittest.TestCase):
    def test_tokeny(self):
        for t in ("ghp_" + "a" * 36, "github_pat_" + "B1_" * 10, "-----BEGIN " + "RSA PRIVATE KEY"):  # зразки збираються під час запуску (аудит ЄДРСР № 46)
            self.assertTrue(S.SEKRETY.search(t), t)
        for t in ("EURLEX_PAROL", "secrets.GITHUB_TOKEN", "sha256:abc"):
            self.assertIsNone(S.SEKRETY.search(t), t)


class TestPaketR4_46(unittest.TestCase):
    """Незалежний аудит ЄДРСР, рецензія раунду 3, № 46: у пакеті R4 є файли, без яких тести й перевірки раунду 3 не
    відтворювалися, і жоден файл sdi-tools пакета не містить зразка секрету в тексті (інакше збирання зупиняється)."""

    def setUp(self):
        self.t = S.tema_konfig(S.konfig(), "edrsr_r4")

    def test_sklad(self):
        for f in ("edrsr_vybirka.py", "tests/test_skily_audyt.py", "tests/test_audyt_spilne.py",
                  "audyt_matrytsia.py", "audyt_edrsr_matrytsia.json"):
            self.assertIn(f, self.t["sdi_tools"], f)
            self.assertTrue(pathlib.Path(KORIN, f).is_file(), f)
        ix = self.t["repo"]["edrsr-indeks"]
        self.assertIn(".github", ix["teky"])                    # perevirka.yml і скрипти перевірки процесів
        self.assertIn("CHANGELOG.md", ix["faily"])
        self.assertEqual(self.t["syri_faily"], {})              # edrsr-indeks — з клону, не з raw
        self.assertEqual(self.t["matrytsia"], "audyt_edrsr_matrytsia.json")
        self.assertIn("Аудит_ЄДРСР_раунд_3_рішення_і_план", self.t["dokumenty"])

    def test_bez_zrazkiv_sekretiv(self):
        for f in self.t["sdi_tools"]:
            p = pathlib.Path(KORIN, f)
            if p.suffix in (".py", ".md", ".json", ".txt", ".sh", ".csv") and p.is_file():
                self.assertIsNone(S.SEKRETY.search(p.read_text(encoding="utf-8", errors="replace")), f)


class TestPovnyiKlon(unittest.TestCase):
    def test_u_kloni_ne_propuskaietsia(self):
        if pathlib.Path(KORIN, ".git").exists():
            self.assertTrue(POVNYI_KLON, "у клоні sdi-tools бракує шаблону якоїсь теми skily_audyt.json")


if __name__ == "__main__":
    unittest.main()
