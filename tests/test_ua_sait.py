"""Офлайн-тести ua_sait.py: перевірка резюме (в2) перед записом у ua/dodatky.json; з 19.12.2026 — перевірка авторів
ненадісланих комітів перед push (на тимчасових локальних репозиторіях, без мережі).

Автор: В'ячеслав Плескач. З 17.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ua_sait  # noqa: E402

OSNOVA = ("Суддя Шевченківського районного суду міста Києва Г. О.В. понад рік не призначала справу до розгляду. "
          "Палата визнала проступок за п. 2 ч. 1 ст. 106 Закону і застосувала попередження.")


class TestPerevirkaRez(unittest.TestCase):
    def test_znesobleno(self):
        self.assertEqual(ua_sait.perevirka_rez(OSNOVA), [])

    def test_misto_pered_suddeiu(self):
        self.assertEqual(ua_sait.perevirka_rez(OSNOVA + " Суддю районного суду міста Харкова Х. А.М. не притягнуто."), [])

    def test_vo(self):
        self.assertEqual(ua_sait.perevirka_rez(OSNOVA + " Скаргу підписав голова в. о."), [])

    def test_prizvyshche_inicialy(self):
        self.assertTrue(ua_sait.perevirka_rez(OSNOVA + " Скаржник Іваненко П.С. просив звільнити."))

    def test_mali_litery(self):
        self.assertTrue(ua_sait.perevirka_rez(OSNOVA + " щодо судді радченка в. є."))

    def test_pib(self):
        self.assertTrue(ua_sait.perevirka_rez(OSNOVA + " Скаржник Петренко Олег Миколайович."))

    def test_osoba(self):
        self.assertTrue(ua_sait.perevirka_rez(OSNOVA + " Позивач ОСОБА_1 звернувся."))

    def test_kontakty(self):
        self.assertTrue(ua_sait.perevirka_rez(OSNOVA + " Пошта: a.b@example.com."))
        self.assertTrue(ua_sait.perevirka_rez(OSNOVA + " Телефон +380501234567."))
        self.assertTrue(ua_sait.perevirka_rez(OSNOVA + " РНОКПП 1234567890."))

    def test_dvi_duzhky(self):
        self.assertTrue(ua_sait.perevirka_rez("Проступок за п. 1 ч. 1 ст. 106 Закону (затягування) (порушення строків) визнано. "
                                              + OSNOVA))

    def test_porozhnie(self):
        self.assertTrue(ua_sait.perevirka_rez(""))
        self.assertTrue(ua_sait.perevirka_rez(None))


SVII = ("В'ячеслав Плескач", "viacheslavpleskach-cpu@users.noreply.github.com")
CHUZHYI = ("Claude", "noreply@anthropic.com")


def git(cwd, *c, avtor=None):
    pre = ["-c", f"user.name={avtor[0]}", "-c", f"user.email={avtor[1]}"] if avtor else []
    return subprocess.run(["git", *pre, *c], cwd=cwd, check=True, capture_output=True, text=True).stdout


class TestChuzhiAvtory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.origin, self.hub = os.path.join(t, "origin.git"), os.path.join(t, "hub")
        git(t, "init", "-q", "--bare", "-b", "main", self.origin)
        git(t, "clone", "-q", self.origin, self.hub)
        git(self.hub, "checkout", "-q", "-b", "main")
        self.komit("a.txt", "база", SVII)
        git(self.hub, "push", "-q", "origin", "main")

    def tearDown(self):
        self.tmp.cleanup()

    def komit(self, f, tema, avtor):
        with open(os.path.join(self.hub, f), "a", encoding="utf-8") as fh:
            fh.write(tema + "\n")
        git(self.hub, "add", f)
        git(self.hub, "commit", "-q", "-m", tema, avtor=avtor)

    def origin_head(self):
        return git(self.origin, "rev-parse", "main").strip()

    def test_lyshe_svii(self):
        self.komit("ua.json", "Сайт 19.12.2026", SVII)
        self.assertEqual(ua_sait.chuzhi_avtory(self.hub), [])

    def test_nemaie_nenadislanykh(self):
        self.assertEqual(ua_sait.chuzhi_avtory(self.hub), [])

    def test_chuzhyi_sered_nenadislanykh(self):
        self.komit("b.txt", "ручний коміт", CHUZHYI)
        self.komit("ua.json", "Сайт 19.12.2026", SVII)
        ch = ua_sait.chuzhi_avtory(self.hub)
        self.assertEqual(len(ch), 1)
        self.assertIn("Claude <noreply@anthropic.com>", ch[0])
        self.assertIn("ручний коміт", ch[0])

    def test_push_svii(self):
        self.komit("ua.json", "Сайт 19.12.2026", SVII)
        lokalnyi = git(self.hub, "rev-parse", "HEAD").strip()
        zvit = {}
        self.assertEqual(ua_sait.push_khab(self.hub, zvit), 0)
        self.assertEqual(self.origin_head(), lokalnyi)
        self.assertNotIn("push_chuzhi_avtory", zvit)

    def test_push_ne_robytsia(self):
        do = self.origin_head()
        self.komit("b.txt", "ручний коміт", CHUZHYI)
        self.komit("ua.json", "Сайт 19.12.2026", SVII)
        zvit = {}
        self.assertEqual(ua_sait.push_khab(self.hub, zvit), 1)
        self.assertEqual(self.origin_head(), do)          # у origin нічого не надіслано
        self.assertEqual(len(zvit["push_chuzhi_avtory"]), 1)
        self.assertEqual(git(self.hub, "log", "-1", "--format=%s").strip(), "Сайт 19.12.2026")  # коміти лишилися


if __name__ == "__main__":
    unittest.main()
