"""stan_indeks.py perevir --case: ключ справи за запитом (зовнішній аудит 26.12.2026, № 13). Без мережі.

Автор: В'ячеслав Плескач. З 26.12.2026.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import stan_indeks as S  # noqa: E402


class TestKliuchZapytu(unittest.TestCase):
    def test_zapys_nomera(self):
        for z in ("123/1/26", "№ 123/1/26", "справа № 123/1/26", " 123/1/26 ", "123/1/26-ц"):
            self.assertEqual(S.kliuch_zapytu(z), "123/1/26", z)

    def test_kilka_nomeriv_i_bez_nomera(self):
        for z in ("123/1/26; 123/2/26", "123/1/26, 123/2/26", "справа"):
            with self.assertRaises(SystemExit) as e:
                S.kliuch_zapytu(z)
            self.assertIn("--case", str(e.exception.code), z)

    def test_slova_zamist_nomera(self):
        """Другий раунд, № 13: текст із цифрами не стає ключем; нестандартні номери — стають."""
        for z in ("немає номера, звернення 2026 року", "текст 42", "без номера № 2026", "лист 2026 року"):
            with self.assertRaises(SystemExit, msg=z):
                S.kliuch_zapytu(z)
        for z, k in (("990SCGC/16/25", "990scgc/16/25"), ("2а-19248/11/2670", "2а-19248/11/2670"), ("1-кп-2223/24", "1-кп-2223/24"), ("10/б-711", "10/б-711"), ("123", "123")):
            self.assertEqual(S.kliuch_zapytu(z), k)


if __name__ == "__main__":
    unittest.main()
