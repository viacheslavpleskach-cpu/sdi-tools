"""Офлайн-тести judex_audyt.py: вибірка зразків, заміна адреси власника, рядки «Реєстру пропозицій» про Judex,
витяг розділу документа, розпізнавання секретів, шаблон інструкції.

Автор: В'ячеслав Плескач. З 19.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import os
import sys
import unittest

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import judex_audyt as J  # noqa: E402


class TestZrazok(unittest.TestCase):
    def test_pershi_i_vypadkovi(self):
        m = list(range(100))
        z = J.zrazok(m, "2026-12-19")
        self.assertEqual(len(z), 20)
        self.assertEqual(z[:10], list(range(10)))
        self.assertTrue(all(x >= 10 for x in z[10:]))
        self.assertEqual(z, J.zrazok(m, "2026-12-19"))  # те саме зерно — та сама вибірка

    def test_malyi_masyv(self):
        self.assertEqual(J.zrazok([1, 2, 3], "x"), [1, 2, 3])
        self.assertEqual(len(J.zrazok(list(range(15)), "x")), 15)


class TestAdresy(unittest.TestCase):
    def test_zamina_noreply(self):
        t = 'git config user.email "' + J.VLASNYK_NOREPLY + '"'
        self.assertNotIn(J.VLASNYK_NOREPLY, J.ochyshchennia_adres(t))
        self.assertIn(J.POZNACHKA_ADRESY, J.ochyshchennia_adres(t))

    def test_inshi_adresy_rozpiznaiutsia(self):
        znaideni = [m.group(0) for m in J.ADRESA.finditer("пишіть на someone@example.org або 41898282+github-actions[bot]@users.noreply.github.com")]
        self.assertIn("someone@example.org", znaideni)
        self.assertTrue(set(znaideni) - J.DOZVOLENI_ADRESY == {"someone@example.org"})


class TestSekrety(unittest.TestCase):
    def test_tokeny(self):
        for t in ("ghp_" + "a" * 36, "github_pat_" + "B1_" * 10, "AKIA" + "ABCDEFGHIJKLMNOP", "-----BEGIN RSA PRIVATE KEY"):
            self.assertTrue(J.SEKRETY.search(t), t)

    def test_bez_khybnykh(self):
        for t in ("DZHERELA_TOKEN", "secrets.DZHERELA", "trig_01Dhqm4VtUyJ3q6iMKjHGi7d", "sha256:abc"):
            self.assertIsNone(J.SEKRETY.search(t), t)


class TestDokumenty(unittest.TestCase):
    REIESTR = ("# Реєстр\n\n| № | Дата | Суть |\n|---|---|---|\n| 1 | 14.12 | вкладка Judex: лічильник |\n"
               "| 2 | 14.12 | висновок по скарзі |\n| 3 | 15.12 | Сторож — розклад |\n")

    def test_riadky_judex(self):
        r = J.riadky_judex(self.REIESTR)
        self.assertEqual(len(r), 4)  # шапка (2) + рядки 1 і 3
        self.assertTrue(r[0].startswith("| № |"))
        self.assertNotIn("висновок по скарзі", "\n".join(r))

    def test_rozdil(self):
        t = "# Д\n\n## 4б. Інше\nx\n\n## 4в. Вкладка\nрядок 1\n### підрозділ\nрядок 2\n\n## 5. Далі\ny\n"
        r = J.rozdil(t, "## 4в.")
        self.assertTrue(r.startswith("## 4в. Вкладка"))
        self.assertIn("підрозділ", r)
        self.assertNotIn("## 5.", r)
        self.assertIsNone(J.rozdil(t, "## 9."))


class TestShablon(unittest.TestCase):
    def test_zapovniuvachi(self):
        with open(os.path.join(KORIN, "judex_audyt_instruktsiia.md"), encoding="utf-8") as f:
            s = f.read()
        for k in ("{DATA}", "{TABLYTSIA}", "{BUILD_CHECK}", "{POMICHENO}", "{NEMAIE}"):
            self.assertEqual(s.count(k), 1, k)
        self.assertNotIn(J.VLASNYK_NOREPLY, s)


if __name__ == "__main__":
    unittest.main()
