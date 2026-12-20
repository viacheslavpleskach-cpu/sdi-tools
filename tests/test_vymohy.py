"""Залежності тестів: процес «Тести sdi-tools» ставить їх лише з tests/vymohy.txt.

Автор: В'ячеслав Плескач. 20.12.2026. Раніше пакети дописувалися в один рядок pip install у testy.yml, і два чати,
що додали залежності паралельно, давали конфлікт у тому самому рядку (8fc4e0f і шоста черга аудиту ЄДРСР).
"""
import pathlib
import re
import unittest

KORIN = pathlib.Path(__file__).resolve().parent.parent


class TestVymohy(unittest.TestCase):
    def test_testy_yml_stavyt_z_failu(self):
        t = (KORIN / ".github/workflows/testy.yml").read_text(encoding="utf-8")
        self.assertIn("pip install -q -r tests/vymohy.txt", t)
        # жодного іншого pip install з переліком пакетів у процесі тестів
        inshi = [r for r in re.findall(r"pip install[^\n]*", t) if "-r tests/vymohy.txt" not in r]
        self.assertEqual(inshi, [])

    def test_perelik_bez_povtoriv(self):
        pakety = []
        for r in (KORIN / "tests/vymohy.txt").read_text(encoding="utf-8").splitlines():
            r = r.split("#", 1)[0].strip()
            if r:
                pakety.append(re.split(r"[<>=!~\[ ]", r, 1)[0].lower())
        self.assertTrue(pakety)
        self.assertEqual(len(pakety), len(set(pakety)), "пакет записано двічі")
        for p in ("pandas", "duckdb", "pyyaml", "reportlab", "pypdf"):
            self.assertIn(p, pakety)


if __name__ == "__main__":
    unittest.main()
