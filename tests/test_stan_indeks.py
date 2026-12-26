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


if __name__ == "__main__":
    unittest.main()
