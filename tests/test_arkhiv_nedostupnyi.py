"""Офлайн-тести: архів текстів набору ВРП 16a4fb23 має на порталі позначку «7Z» або його немає зовсім (запуск 02.01.2027).
`ua_sait.py zbir` пропускає рішення, текст яких є лише в архіві, з позначкою у звіті; інші скрипти, як раніше, зупиняються.

Автор: В'ячеслав Плескач. З 02.01.2027. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import contextlib, io, json, os, sys, tempfile, types, unittest
from unittest import mock

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import bezpechne_rozpakuvannia as br  # noqa: E402
import ua_dodatky as UD  # noqa: E402
import ua_sait as US  # noqa: E402
import vrp_vidkryti_dani as V  # noqa: E402

TEKST = ("Третя Дисциплінарна палата Вищої ради правосуддя вирішила: притягнути суддю до дисциплінарної відповідальності "
         "та застосувати до нього дисциплінарне стягнення у виді попередження. " + "Текст рішення. " * 60)
R1 = {"id": "3дп:9001/3дп/15-26", "n": "9001/3дп/15-26", "d": "2026-12-23", "o": "3дп", "v": "притягнення"}
R2 = {"id": "3дп:9002/3дп/15-26", "n": "9002/3дп/15-26", "d": "2026-12-22", "o": "3дп", "v": "притягнення"}
BEZ = {"id": "3дп:9003/3дп/15-26", "n": "9003/3дп/15-26", "d": "2026-12-21", "o": "3дп", "v": "притягнення"}


def resurs(fmt, nazva):
    return {"format": fmt, "url": "https://data.gov.ua/x/" + nazva, "last_modified": "2026-12-31", "name": nazva, "size": 1}


def zapys(nomer, den, teksty):
    return {"decisionNum": nomer, "dateTime": den + "T10:00:00", "authority": "Третя дисциплінарна палата", "texts": teksty}


class Osnova(unittest.TestCase):
    """Кеш набору на диску: метадані свіжі, JSON завантажено — мережа не потрібна навіть окремим процесам."""
    RESURSY = [resurs("JSON", "decisions.json")]

    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.td = td.name
        self.kesh = os.path.join(self.td, ".cache", "vrp_od")
        os.makedirs(self.kesh)
        self.meta(self.RESURSY)
        self.json(os.path.join(self.kesh, "decisions.json"),
                  [zapys(R1["n"], R1["d"], ["9001_23.12.2026.docx"]), zapys(R2["n"], R2["d"], ["9002_22.12.2026.docx"]),
                   zapys(BEZ["n"], BEZ["d"], [])])
        self.json(os.path.join(self.kesh, "decisions.json.stamp"), None, "2026-12-31")
        for p in (mock.patch.dict(os.environ, {"HOME": self.td}), mock.patch.object(V, "CACHE", self.kesh),
                  mock.patch.object(V, "curl", mock.Mock(side_effect=AssertionError("завантаження з мережі"))),
                  mock.patch.object(UD, "_NB", None), mock.patch.object(UD, "_DR", {}),
                  mock.patch.object(UD, "PROPUSKATY", False), mock.patch.object(UD, "ARKHIV", {"prychyna": "", "id": []})):
            p.start()
            self.addCleanup(p.stop)

    def json(self, p, d, tekst=None):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(json.dumps(d, ensure_ascii=False) if tekst is None else tekst)

    def meta(self, resursy):
        self.json(os.path.join(self.kesh, "meta_rishennia.json"), {"resources": resursy})

    def arkhiv_ye(self):
        """Архів уже в кеші й розпакований; тексти — у кеші to_text."""
        self.meta([resurs("JSON", "decisions.json"), resurs("7Z", "decisions.zip")])
        self.json(os.path.join(self.kesh, "decisions.zip"), None, "x")
        t = os.path.join(self.kesh, "teksty_decisions")
        for f in ("9001_23.12.2026.docx", "9002_22.12.2026.docx"):
            self.json(os.path.join(t, f), None, "x")
            self.json(os.path.join(t, f + ".txt"), None, TEKST)
        self.json(os.path.join(t, ".ok"), None, "")


class TestFormat(Osnova):
    def test_poznachka_7z(self):
        for fmt in ("ZIP", "7Z", ".7z"):
            self.meta([resurs("JSON", "decisions.json"), resurs(fmt, "decisions.zip")])
            self.assertEqual(os.path.basename(V.pick("rishennia", V.ARKHIV_FMT)[0]), "decisions.zip", fmt)
            self.assertEqual(os.path.basename(V.pick("rishennia", "JSON")[0]), "decisions.json", fmt)

    def test_resursu_nemaie(self):
        with self.assertRaises(SystemExit) as e:
            V.pick("rishennia", V.ARKHIV_FMT)
        self.assertIn("немає ресурсу ZIP / 7Z (є: JSON)", str(e.exception))


class TestTekstNaboru(Osnova):
    def tekst(self, r):
        return UD.tekst(r, os.path.join(self.td, "kesh"))

    def test_bez_dozvolu_zupynka(self):
        with self.assertRaises(SystemExit):        # ua_perekhid.py не має прийняти недоступний архів за порожній текст
            self.tekst(R1)

    def test_propusk(self):
        UD.PROPUSKATY = True
        with mock.patch.object(V, "texts_dir", mock.Mock(wraps=V.texts_dir)) as td:
            self.assertEqual([self.tekst(r) for r in (R1, R2, R1, BEZ)], ["", "", "", ""])
        td.assert_called_once()                    # архіву вдруге не шукати
        self.assertEqual(UD.ARKHIV["id"], [R1["id"], R2["id"]])        # BEZ — без тексту в самому наборі, архів ні до чого
        self.assertIn("немає ресурсу", UD.ARKHIV["prychyna"])

    def test_zavantazhennia_ne_vdalosia(self):
        UD.PROPUSKATY = True
        self.meta([resurs("JSON", "decisions.json"), resurs("7Z", "decisions.zip")])
        with mock.patch.object(V, "curl", mock.Mock(side_effect=RuntimeError("curl: 503"))), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self.tekst(R1), "")
        self.assertIn("503", UD.ARKHIV["prychyna"])

    def test_nemaie_paketa_zupynka(self):
        UD.PROPUSKATY = True
        self.meta([resurs("JSON", "decisions.json"), resurs("7Z", "decisions.zip")])
        with open(os.path.join(self.kesh, "decisions.zip"), "wb") as f:
            f.write(b"7z\xbc\xaf\x27\x1c" + b"0" * 50)
        with mock.patch.object(br, "py7zr_bezpechnyi", mock.Mock(side_effect=br.PomylkaArkhivu("Немає пакета «py7zr»: bash get.sh"))), \
                self.assertRaises(SystemExit) as e:
            self.tekst(R1)
        self.assertIn("bash get.sh", str(e.exception))


class TestZbir(Osnova):
    """zbir із справжніми підкроками ua_dodatky.py (окремі процеси); ua_dysc.py замінено заглушкою."""

    def setUp(self):
        super().setUp()
        self.hub = os.path.join(self.td, "hub")
        self.robota = os.path.join(self.td, "robota")
        self.json(os.path.join(self.hub, "ua", "dani.json"), {"rishennia": [R1, R2, BEZ], "meta": {}})
        self.json(os.path.join(self.hub, "ua", "dodatky.json"), {})
        spravzhnii = US.py
        for p in (mock.patch.object(US, "py", lambda args, cwd: (0, "заглушка") if args[0].endswith("ua_dysc.py") else spravzhnii(args, cwd)),
                  mock.patch.object(US.shutil, "which", lambda n: "/usr/bin/" + n)):
            p.start()
            self.addCleanup(p.stop)

    def zbir(self, poperedni=()):
        UD._NB, UD.PROPUSKATY = None, False
        UD.ARKHIV.update(prychyna="", id=[])
        a = types.SimpleNamespace(hub=self.hub, robota=self.robota, vpvs_repo=self.td, vpvs_teksty="", zapysy="", rez_max=30)
        out = io.StringIO()
        with mock.patch.object(US, "head_json", lambda *x: {"rishennia": list(poperedni)}), contextlib.redirect_stdout(out):
            US.cmd_zbir(a)
        return out.getvalue(), US.jl(os.path.join(self.robota, "stan.json")), US.jl(os.path.join(self.hub, "ua", "dodatky.json"))

    def test_arkhivu_nemaie(self):
        vyvid, stan, dod = self.zbir()
        self.assertEqual([k["kod"] for k in stan["kroky"]], [0] * len(stan["kroky"]))
        self.assertEqual(stan["arkhiv_tekstiv"]["id"], [R1["id"], R2["id"]])
        self.assertIn("УВАГА: архів текстів", vyvid)
        self.assertIn(R1["id"], vyvid.split("УВАГА")[1])
        self.assertNotIn(BEZ["id"], vyvid.split("УВАГА")[1].split("\n")[0])
        self.assertEqual(dod, {})                                      # наступний запуск візьме їх знову
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            US.dopovid({"rez_zapysano": [], "rez_vidkhyleno": {}, "arkhiv_tekstiv": stan["arkhiv_tekstiv"]},
                       types.SimpleNamespace(hub=self.hub))
        self.assertIn("ЗВІТ: УВАГА: архів текстів", out.getvalue())

    def test_nastupnyi_zapusk_nadoluzhuie(self):
        self.zbir()
        self.arkhiv_ye()
        vyvid, stan, dod = self.zbir(poperedni=[R1, R2, BEZ])          # записи вже опубліковано без тексту
        self.assertNotIn("arkhiv_tekstiv", stan)
        self.assertNotIn("УВАГА", vyvid)
        for r in (R1, R2):
            self.assertEqual(dod[r["id"]]["stj"], ["попередження"])
            self.assertIn("kv", dod[r["id"]])
        self.assertIn("в1а особи", [k["krok"] for k in stan["kroky"]])
        self.assertEqual(stan["rez_zavdannia"], [R1["id"], R2["id"]])

    def test_stari_z_kv_osib_ne_vyznachaty(self):
        self.arkhiv_ye()
        self.json(os.path.join(self.hub, "ua", "dodatky.json"), {r["id"]: {"kv": [], "stj": []} for r in (R1, R2)})
        _, stan, _ = self.zbir(poperedni=[R1, R2, BEZ])
        self.assertNotIn("в1а особи", [k["krok"] for k in stan["kroky"]])


if __name__ == "__main__":
    unittest.main()
