"""Перелік paths процесу «Тести sdi-tools»: по одному файлу на рядок і без пропущених скриптів.

Автор: В'ячеслав Плескач. 25.12.2026 (реєстр пропозицій СДІ, № 404). Раніше перелік був одним рядком: два чати, що
додавали скрипти паралельно, давали конфлікт, а пропущений скрипт ніхто не помічав — його зміна тестів не запускала.
"""
import fnmatch
import pathlib
import re
import unittest

KORIN = pathlib.Path(__file__).resolve().parent.parent
YML = KORIN / ".github/workflows/testy.yml"


def perelik():
    """Елементи paths дослівно з тексту: формат теж перевіряється."""
    m = re.search(r"^    paths:[^\n\[]*\n((?:      - '[^'\n]+'\n)+)", YML.read_text(encoding="utf-8"), re.M)
    return re.findall(r"- '([^']+)'", m[1]) if m else []


class TestPaths(unittest.TestCase):
    def test_po_odnomu_na_riadok_za_abetkoiu(self):
        p = perelik()
        self.assertTrue(p, "paths у testy.yml: кожен файл — окремим рядком «      - 'файл'»")
        self.assertEqual(p, sorted(set(p)), "paths у testy.yml: без повторів, за абеткою (порядок sorted() Python)")

    def test_faily_isnuiut(self):
        self.assertEqual([x for x in perelik() if not any(KORIN.glob(x))], [], "таких файлів немає — вилучити з paths у testy.yml")

    def test_skrypty_z_testamy_v_pereliku(self):
        """Скрипт кореня, який імпортує чи називає хоч один тест, має бути в paths."""
        teksty = "\n".join(f.read_text(encoding="utf-8") for f in (KORIN / "tests").glob("test_*.py"))
        p, brak = perelik(), []
        for f in sorted(x.name for x in KORIN.glob("*.py")):
            n = re.escape(f[:-3])
            if re.search(rf"\b(?:import|from)\s+(?:\w+\s*,\s*)*{n}\b|\b{n}\.py\b", teksty) and not any(fnmatch.fnmatch(f, x) for x in p):
                brak.append(f)
        self.assertEqual(brak, [], "додати до paths у testy.yml окремим рядком")


if __name__ == "__main__":
    unittest.main()
