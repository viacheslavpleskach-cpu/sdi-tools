"""podil_reiestru.py: поділ реєстру виконаних пропозицій — записи дослівно, шапка, архів, зупинки. Реєстр пропозицій, № 510, 586. Автор: В'ячеслав Плескач."""
import contextlib
import hashlib
import io
import pathlib
import re
import sys
import tempfile
import unittest

KORIN = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KORIN))
import podil_reiestru as pr

SHAPKA = """# Реєстр — виконані

Автор: В'ячеслав Плескач
Створено: 20.12.2026 (поділ «Реєстр_пропозицій.md»; 21.12.2026 — другий поділ, № 9)

Виконані пропозиції з номером від 10 (а також № 3). Закриті архіви: «Реєстр_пропозицій_виконані_архів_19.12.2026_1-4.md» (№ 1–4) і «Реєстр_пропозицій_виконані_архів_20.12.2026_5-9.md» (№ 5–9, а також № 2). Невиконані (прийняті) і правила ведення — у «Реєстр_пропозицій.md».

## Записи

| № | Дата | Завдання / чат | Суть пропозиції | Де змінювати | Статус | Рішення, примітка |
|---|------|----------------|-----------------|--------------|--------|-------------------|
"""
NEVYK = """# Реєстр

1. Перевіряє архіви «Реєстр_пропозицій_виконані_архів_19.12.2026_1-4.md» та «Реєстр_пропозицій_виконані_архів_20.12.2026_5-9.md» (і кожен наступний архів).
6. Тримати в межах (рішення № 7; другий — № 9, архів № 5–9). В архів записів не додають.

| № | Дата | Завдання / чат | Суть пропозиції | Де змінювати | Статус | Рішення, примітка |
|---|------|----------------|-----------------|--------------|--------|-------------------|
| 12 | 22.12.2026 | Чат | Суть | Де | відкладена | Примітка |
"""


def zapys(n, data="23.12.2026", chat="Чат", prym="Коміт `a|b` — OK"):
    return f"| {n} | {data} | {chat} | Суть {n} | скрипт | виконана | {prym} |"


RIADKY = [zapys(16), zapys(15, chat="Те саме, п. 2"), zapys(14, chat="Те саме (запис 13), п. 1"), zapys(13), zapys(3, "19.12.2026"),
          zapys(11, "22.12.2026"), zapys(10, "22.12.2026")]


class TestPodil(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = pathlib.Path(t.name) / "project"
        self.v = pathlib.Path(t.name) / "vykhid"
        self.d.mkdir()
        self.pysaty(RIADKY)

    def pysaty(self, riadky, shapka=SHAPKA, nevyk=NEVYK):
        (self.d / "claude_Реєстр_пропозицій_виконані.md").write_text(shapka + "\n".join(riadky) + "\n", encoding="utf-8")
        (self.d / "claude_Реєстр_пропозицій.md").write_text(nevyk, encoding="utf-8")

    def zapusk(self, *a):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            kod = pr.main([a[0], "--teka", str(self.d), *a[1:]])
        return kod, out.getvalue() + err.getvalue()

    def podil(self, *a, do="13", nomer="17", chat="Чат «П»"):
        return self.zapusk("podil", "--do", do, "--nomer", nomer, "--chat", chat, "--data", "24.12.2026", "--vykhid", str(self.v), *a)

    def test_zapysy_doslivno_i_v_tomu_samomu_poriadku(self):
        kod, t = self.podil()
        self.assertEqual(kod, 0, t)
        a = (self.v / "Реєстр_пропозицій_виконані_архів_23.12.2026_10-13.md").read_text(encoding="utf-8")
        z = (self.v / pr.ROBOCHYI).read_text(encoding="utf-8")
        self.assertEqual(pr.rozbir(a)[2], RIADKY[3:])
        self.assertEqual(pr.rozbir(z)[2][1:], RIADKY[:3])
        self.assertTrue(pr.rozbir(z)[2][0].startswith("| 17 | 24.12.2026 | Чат «П»: "))
        self.assertIn("4 записи; записи перенесено дослівно: разом 7,", z)

    def test_shapky(self):
        self.podil()
        a = (self.v / "Реєстр_пропозицій_виконані_архів_23.12.2026_10-13.md").read_text(encoding="utf-8")
        z = (self.v / pr.ROBOCHYI).read_text(encoding="utf-8")
        self.assertIn("другий поділ, № 9; 24.12.2026 — третій поділ, № 17)", z)
        self.assertIn("з номером від 14. Закриті архіви: ", z)
        self.assertIn("(№ 1–4), «Реєстр_пропозицій_виконані_архів_20.12.2026_5-9.md» (№ 5–9, а також № 2) і "
                      "«Реєстр_пропозицій_виконані_архів_23.12.2026_10-13.md» (№ 10–13, а також № 3). Невиконані", z)
        self.assertIn("(дати запису 22.12–23.12.2026), а також давніші № 3 — 4 записи. На час поділу серед невиконаних: № 12 (відкладена).", a)
        self.assertNotIn("УВАГА: № 12", self.podil()[1])

    def test_druhyi_podil_pislia_pershoho(self):
        """Вихід скрипта — придатний вхід для наступного поділу: шапка й «Як вести» розпізнаються знову."""
        self.podil()
        nevyk = NEVYK
        for s, n in re.findall(r"<<<<<<< SEARCH\n(.*?)\n=======\n(.*?)\n>>>>>>> REPLACE", (self.v / pr.ZMINY).read_text(encoding="utf-8"), re.S):
            self.assertEqual(nevyk.count(s), 1)
            nevyk = nevyk.replace(s, n)
        self.assertIn("другий — № 9, архів № 5–9; третій — № 17, архів № 10–13). В архів", nevyk)
        self.assertIn("5-9.md» та «Реєстр_пропозицій_виконані_архів_23.12.2026_10-13.md» (і кожен", nevyk)
        (self.d / "claude_Реєстр_пропозицій_виконані.md").write_bytes((self.v / pr.ROBOCHYI).read_bytes())
        (self.d / "claude_Реєстр_пропозицій.md").write_text(nevyk, encoding="utf-8")
        self.v = self.v / "druhyi"
        kod, t = self.podil(do="15", nomer="18")
        self.assertEqual(kod, 0, t)
        self.assertIn("четвертий поділ, № 18)", (self.v / pr.ROBOCHYI).read_text(encoding="utf-8"))

    def test_mezha_nomeriv_riznymy_zapysamy(self):
        """№ 586: 01.01.2027 у шапці було «від 498, а також № 155, 266, 361.» без дужок — скрипт падав з помилкою Python."""
        self.podil()
        zrazok = (self.v / pr.ROBOCHYI).read_text(encoding="utf-8")
        for mezha in ("від 10, а також № 3.", "від 10, а також № 3, 7 і 8.", "від 10 (а також № 3 і 8).", "від 10."):
            with self.subTest(mezha):
                self.pysaty(RIADKY, SHAPKA.replace("від 10 (а також № 3).", mezha))
                kod, t = self.podil()
                self.assertEqual(kod, 0, t)
                self.assertEqual((self.v / pr.ROBOCHYI).read_text(encoding="utf-8"), zrazok)

    def test_nezrozumila_mezha_nomeriv(self):
        self.pysaty(RIADKY, SHAPKA.replace("від 10 (а також № 3).", "від 10 та кілька давніших."))
        kod, t = self.podil()
        self.assertEqual(kod, 2, t)
        self.assertIn("не розпізнано межу номерів", t)
        self.assertFalse(self.v.exists())

    def test_te_same_na_mezhi(self):
        _, t = self.podil(do="14")
        self.assertIn("№ 15 починається з «Те саме», а сусідній повний запис № 14", t)
        self.assertNotIn("№ 14 починається", t)                    # посилання з номером зрозуміле й без сусіда

    def test_zupynky_bez_fajliv(self):
        for opys, a, kod, slovo in (
                ("номер зайнято", dict(nomer="16"), 2, "зайнято"),
                ("номер невиконаної", dict(do="11", nomer="12"), 2, "зайнято"),
                ("нічого не лишається", dict(do="16"), 2, "порожня"),
                ("нічого архівувати", dict(do="9"), 2, "порожня"),
                ("рядок у --chat", dict(chat="а\nб"), 2, "одним рядком")):
            with self.subTest(opys):
                k, t = self.podil(**a)
                self.assertEqual(k, kod, t)
                self.assertIn(slovo, t)
                self.assertFalse(self.v.exists())

    def test_nezrozumila_budova(self):
        for opys, riadky in (("текст між записами", RIADKY[:2] + ["Примітка власника"] + RIADKY[2:]),
                             ("повтор номера", RIADKY + [zapys(16)]),
                             ("обірваний запис", RIADKY[:2] + ["| 14 | 23.12.2026 | Чат"] + RIADKY[3:])):
            with self.subTest(opys):
                self.pysaty(riadky)
                kod, t = self.podil()
                self.assertEqual(kod, 2, t)
                self.assertFalse(self.v.exists())

    def test_zastarilyi_znimok(self):
        kod, t = self.podil("--chynni", "17 16 15 14 13 11 10 3", nomer="18")
        self.assertEqual(kod, 3, t)
        self.assertIn("лише в чинній версії — № 17", t)
        self.assertFalse(self.v.exists())
        self.assertEqual(self.podil("--chynni", "16 15 14 13 11 10 3")[0], 0)

    def test_suma_zamist_chynnykh(self):
        # № 608: version із project_write — SHA-256 збереженого тексту; збігається з документом у теці — номери звіряти не треба
        t = (self.d / "claude_Реєстр_пропозицій_виконані.md").read_bytes()
        kod, out = self.podil("--suma", hashlib.sha256(t).hexdigest().upper() + " ")
        self.assertEqual(kod, 0, out)
        self.assertNotIn("--chynni не задано", out)
        self.v.joinpath(pr.ROBOCHYI).unlink()
        next(self.v.glob("*архів*")).unlink()
        kod, out = self.podil("--suma", hashlib.sha256(t + b"x").hexdigest())
        self.assertEqual(kod, 3, out)
        self.assertIn("не збігається зі щойно записаним", out)
        self.assertEqual(list(self.v.glob("Реєстр*")), [])

    def test_dopys(self):
        f = self.d.parent / "novi.txt"
        f.write_text(zapys(18, chat="Новий чат") + "\n\n" + zapys(17, chat="Те саме (запис 18)") + "\n", encoding="utf-8")
        t = (self.d / "claude_Реєстр_пропозицій_виконані.md").read_text(encoding="utf-8")
        kod, out = self.zapusk("dopys", "--zapysy", str(f), "--vykhid", str(self.v))
        self.assertEqual(kod, 0, out)
        novyi = (self.v / "claude_Реєстр_пропозицій_виконані.md").read_text(encoding="utf-8")
        self.assertEqual(list(map(pr.nomer, pr.rozbir(novyi)[2])), [18, 17, 16, 15, 14, 13, 3, 11, 10])
        self.assertEqual((self.v / "claude_Реєстр_пропозицій.md").read_text(encoding="utf-8"), NEVYK)
        # блок для project_write (edits): SEARCH є в документі рівно раз, заміна дає той самий текст, що й копія
        m = re.fullmatch(r"<<<<<<< SEARCH\n(.*)\n=======\n(.*)\n>>>>>>> REPLACE\n", (self.v / pr.PRAVKA).read_text(encoding="utf-8"), re.S)
        self.assertEqual(t.count(m[1]), 1)
        self.assertFalse(any(l != l.rstrip() for l in m[1].splitlines()))
        self.assertEqual(t.replace(m[1], m[2]), novyi)
        suma = hashlib.sha256(novyi.encode("utf-8")).hexdigest()
        self.assertIn(f"Очікувана version після запису: {suma}", out)
        # далі поділ із копії за контрольною сумою
        self.d, stara, self.v = self.v, self.d, self.v.parent / "podil"
        kod, out = self.podil("--suma", suma, nomer="19")
        self.assertEqual(kod, 0, out)
        self.assertIn("Перенесено дослівно: 9 з 9", out)
        self.d = stara

    def test_dopys_zupynky(self):
        f = self.d.parent / "novi.txt"
        for tekst, slovo in ((zapys(16), "номер уже є"), (zapys(18) + "\n" + zapys(18), "номер уже є"), ("| 18 | не запис |", "не запис реєстру"), ("\n", "немає записів")):
            f.write_text(tekst, encoding="utf-8")
            kod, out = self.zapusk("dopys", "--zapysy", str(f), "--vykhid", str(self.v))
            self.assertEqual(kod, 2, out)
            self.assertIn(slovo, out)
            self.assertFalse(self.v.exists())
        f.write_text(zapys(12), encoding="utf-8")                  # № 12 стоїть серед невиконаних — переїзд дозволено
        self.assertEqual(self.zapusk("dopys", "--zapysy", str(f), "--vykhid", str(self.v))[0], 0)
        self.assertEqual(self.zapusk("dopys", "--zapysy", str(f), "--vykhid", str(self.d))[0], 2)

    def test_zvirka(self):
        self.podil()
        a = next(self.v.glob("*архів*"))
        h = [hashlib.sha256(f.read_bytes()).hexdigest() for f in (a, self.v / pr.ROBOCHYI)]
        self.assertEqual(self.zapusk("zvirka", "--vykhid", str(self.v), "--arkhiv", h[0], "--robochyi", h[1])[0], 0)
        self.assertEqual(self.zapusk("zvirka", "--vykhid", str(self.v), "--arkhiv", h[1], "--robochyi", h[1])[0], 1)
        self.assertEqual(self.zapusk("zvirka", "--vykhid", str(self.v))[0], 1)          # знімок ще старий
        for f in (a, self.v / pr.ROBOCHYI):
            (self.d / pr.imia_v_teci(f.name)).write_bytes(f.read_bytes())
        self.assertTrue((self.d / "claude_Реєстр_пропозицій_виконані_архів_23_12_2026_10-13.md").is_file())
        self.assertEqual(self.zapusk("zvirka", "--vykhid", str(self.v))[0], 0)

    def test_stan(self):
        kod, t = self.zapusk("stan")
        self.assertEqual(kod, 0)
        self.assertIn("7 записів (№ 3–16)", t)
        self.assertIn("вільний номер за знімком: 17", t)
        self.pysaty([zapys(n, prym="я" * 5000) for n in range(29, 9, -1)])
        kod, t = self.zapusk("stan")
        self.assertEqual(kod, 1)
        self.assertRegex(t, r"--do \d+ \(лишиться ≈(4|5)\d КБ\)")

    def test_vidminky_i_poriadkovi(self):
        self.assertEqual([pr.zapysy(n) for n in (1, 3, 11, 14, 21, 28, 33)],
                         ["1 запис", "3 записи", "11 записів", "14 записів", "21 запис", "28 записів", "33 записи"])
        self.assertEqual([pr.PORIADKOVI[i - 1] for i in (2, 11, 20, 21, 30, 32)],
                         ["другий", "одинадцятий", "двадцятий", "двадцять перший", "тридцятий", "тридцять другий"])


if __name__ == "__main__":
    unittest.main()
