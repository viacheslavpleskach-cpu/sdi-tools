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

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import skily_audyt as S  # noqa: E402


class TestKonfig(unittest.TestCase):
    def setUp(self):
        self.cfg = S.konfig()

    def test_temy_i_shablony(self):
        self.assertEqual(set(self.cfg["temy"]), {"edrsr", "praktyka"})
        for tema, t in self.cfg["temy"].items():
            s = pathlib.Path(KORIN, t["shablon"]).read_text(encoding="utf-8")
            for k in ("{DATA}", "{VERSII}", "{TABLYTSIA_ZAPUSKIV}", "{NEMAIE}", "{POMICHENO}"):
                self.assertIn(k, s, f"{tema}: {k}")
            self.assertNotIn(S.VLASNYK_NOREPLY, s)
        self.assertTrue(pathlib.Path(KORIN, "skily_audyt_instruktsiia_proektu.md").is_file())

    def test_kontrol_symptomiv(self):
        """Тема з ключем kontrol: скрипт існує, шаблон має {KONTROL}, скрипт кладеться в пакет (аудит практики, 20.12.2026)."""
        t = self.cfg["temy"]["praktyka"]
        self.assertEqual(t.get("kontrol"), "audyt_kontrol_praktyky.py")
        self.assertIn(t["kontrol"], t["sdi_tools"])
        self.assertIn("bezpechne_rozpakuvannia.py", t["sdi_tools"])   # № 35: test_vrp_kesh без нього не завантажувався
        self.assertIn("{KONTROL}", pathlib.Path(KORIN, t["shablon"]).read_text(encoding="utf-8"))

    def test_kolonka_perevirka(self):
        for tema, t in self.cfg["temy"].items():
            s = pathlib.Path(KORIN, t["shablon"]).read_text(encoding="utf-8")
            self.assertIn("| Перевірка |", s, tema)

    def test_zapusky(self):
        for tema, t in self.cfg["temy"].items():
            ids = [z["id"] for z in t["zapusky"]]
            self.assertEqual(len(ids), len(set(ids)), tema)
            for z in t["zapusky"]:
                for k in ("id", "opys", "cmd", "pereviryty"):
                    self.assertIn(k, z, f"{tema} {z.get('id')}: {k}")
                self.assertIsInstance(z["cmd"], list)

    def test_faily_sdi_tools_isnuiut(self):
        for tema, t in self.cfg["temy"].items():
            for f in t["sdi_tools"]:
                self.assertTrue(pathlib.Path(KORIN, f).is_file(), f"{tema}: {f}")

    def test_pryvatni_ne_klonuiutsia(self):
        for t in self.cfg["temy"].values():
            for opys in t["repo"].values():
                if opys["pryvatnyi"]:
                    self.assertFalse(opys["klonuvaty"], opys["repo"])

    def test_cjeu_lyshe_shar_cellar(self):
        # дані IUROPA (ліцензія CC BY-NC-SA) у пакет не потрапляють: cjeu.py — лише з публічним шаром CELLAR
        for z in self.cfg["temy"]["praktyka"]["zapusky"]:
            if "cjeu.py" in z["cmd"][0]:
                self.assertEqual(z.get("env", {}).get("CJEU_DZHERELO"), "cellar", z["id"])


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
        self.assertIn("код 0, 3.2 с; Відібрано 32 / x", t)
        self.assertIn("не запускалося", S.tablytsia([(z, None, None, None)]))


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


class TestSekrety(unittest.TestCase):
    def test_tokeny(self):
        for t in ("ghp_" + "a" * 36, "github_pat_" + "B1_" * 10, "-----BEGIN RSA PRIVATE KEY"):
            self.assertTrue(S.SEKRETY.search(t), t)
        for t in ("EURLEX_PAROL", "secrets.GITHUB_TOKEN", "sha256:abc"):
            self.assertIsNone(S.SEKRETY.search(t), t)


if __name__ == "__main__":
    unittest.main()
