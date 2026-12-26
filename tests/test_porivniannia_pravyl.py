"""porivniannia_pravyl.py: стара й нова версії правил на тих самих текстах. Реєстр пропозицій, № 488. Автор: В'ячеслав Плескач."""
import contextlib
import csv
import io
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

KORIN = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KORIN))
import porivniannia_pravyl as pp

LYSTOPAD = ("Аналогічні висновки викладено у постановах Верховного Суду від 29 листопада 2025 року у справі № 999/20/25 "
            "та від 14 липня 2025 року у справі № 999/10/25.\nСправу розглянуто за правилами спрощеного провадження.\n")


class TestPorivniannia(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = pathlib.Path(t.name)
        (self.d / "t").mkdir()
        (self.d / "t" / "1.txt").write_text(LYSTOPAD, encoding="utf-8")
        (self.d / "t" / "_sluzhbovyi.txt").write_text(LYSTOPAD, encoding="utf-8")

    def zapusk(self, *a, pravylo="posylannia", teka="t"):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            kod = pp.main(["--pravylo", pravylo, "--dir", str(self.d / teka), "--out", str(self.d / "r"), *map(str, a)])
        return kod, out.getvalue(), err.getvalue()

    def stara(self, bulo, stalo, fail="perevirka_posylan.py"):
        """Копія скриптів із заміненим правилом."""
        k = self.d / "stara"
        k.mkdir()
        for f in KORIN.glob("*.py"):
            shutil.copy(f, k)
        t = (k / fail).read_text(encoding="utf-8")
        self.assertEqual(t.count(bulo), 1)
        (k / fail).write_text(t.replace(bulo, stalo), encoding="utf-8")
        return k

    def zminy(self):
        with open(self.d / "r.tsv", encoding="utf-8", newline="") as h:
            return list(csv.DictReader(h, delimiter="\t"))

    def test_lystopad(self):
        """Вада, заради якої скрипт зроблено: дата наступної справи з переліку втрачає роль. До 1.7.0 її спричиняв «лист» у переліку документів
        (збігався з «листопада»); з 1.8.0 такого переліку немає, тож вада тут інша — без сполучника «та» серед дозволених слів."""
        kod, out, _ = self.zapusk("--bulo", self.stara(r"(?:а\s+також|та|і|й|зокрема", r"(?:а\s+також|і|й|зокрема"))
        self.assertEqual(kod, 0)
        self.assertIn("Текстів: 1,", out)                    # службові файли з «_» не читаються
        self.assertIn("| 0 → 2 | 1 | 1 |", out)
        z, = self.zminy()
        self.assertEqual((z["doc_id"], z["bulo"], z["stalo"]), ("1", "0", "2"))
        self.assertIn("999/10/25 — 2025-07-14", z["odynytsia"])
        self.assertIn("листопада", (self.d / "r.md").read_text(encoding="utf-8"))

    def test_bez_zmin(self):
        kod, out, _ = self.zapusk("--bulo", KORIN)
        self.assertEqual((kod, self.zminy()), (0, []))
        self.assertIn("змінилося: 0 (0.00%)", out)

    def test_dovhi_abzatsy_nazvano(self):
        (self.d / "t" / "2.txt").write_text("Постанова від 14.07.2025 у справі № 999/10/25.", encoding="utf-8")
        self.assertIn("Довгих абзаців (понад 100 знаків) не прочитано: 1", self.zapusk("--bulo", KORIN, "--dovzhyna", 100)[1])

    def test_ne_porivniano(self):
        """Порожній чи зламаний запуск — код 2 з причиною, а не «змін немає»."""
        (self.d / "porozhnia").mkdir()
        (self.d / "bez").mkdir()
        (self.d / "bez" / "1.txt").write_text("Без номерів і дат.", encoding="utf-8")
        for a, teka, prychyna in ((("--bulo", KORIN), "porozhnia", "текстів (.txt) немає"), (("--bulo", KORIN), "bez", "жодної одиниці"),
                                  (("--bulo", "nemaie-takoi"), "t", "не ревізія git"), (("--bulo", self.d), "t", "немає perevirka_posylan.py"),
                                  (("--bulo", KORIN, "--tsv", self.d / "x.tsv"), "t", "таблиці немає")):
            with self.subTest(prychyna):
                kod, _, err = self.zapusk(*a, teka=teka)
                self.assertEqual(kod, 2)
                self.assertIn(prychyna, err)

    def test_zlamana_versiia(self):
        kod, _, err = self.zapusk("--bulo", self.stara("def daty_spravy(tekst, k):", "def daty_spravy_(tekst, k):"))
        self.assertEqual(kod, 2)
        self.assertIn("daty_spravy", err)

    def test_reshta_pravyl(self):
        t = ("КИЇВСЬКИЙ ОКРУЖНИЙ АДМІНІСТРАТИВНИЙ СУД\nРІШЕННЯ\nПозивач просить визнати протиправною відмову Пенсійного фонду у перерахунку пенсії.\n"
             "ВИРІШИВ:\nПозов задовольнити частково.\nРішення може бути оскаржено протягом тридцяти днів.\n")
        (self.d / "t" / "2.txt").write_text(t, encoding="utf-8")
        for p in ("strok", "typy", "elementy"):
            with self.subTest(p):
                kod, out, err = self.zapusk("--bulo", KORIN, pravylo=p)
                self.assertEqual(kod, 0, err)
                self.assertIn("Текстів: 2,", out)
                self.assertIn("змінилося: 0", out)

    def test_reviziia_git(self):
        if subprocess.run(["git", "-C", str(KORIN), "rev-parse", "HEAD"], capture_output=True).returncode:
            self.skipTest("не клон git")
        k, nazva = pp.rozhornuty("HEAD", str(self.d / "h"))
        self.assertTrue(os.path.exists(os.path.join(k, "perevirka_posylan.py")))
        self.assertRegex(nazva, r"^HEAD \([0-9a-f]{7,}\)$")
        with self.assertRaises(pp.Pomylka):
            pp.rozhornuty("--output=x", str(self.d / "h2"))


if __name__ == "__main__":
    unittest.main()
