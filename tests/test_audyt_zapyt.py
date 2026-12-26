"""Офлайн-тести audyt_zapyt.py (skily_audyt.py zapyt): журнали змін, стан знімка sdi-backup, шаблон, застереження.

Автор: В'ячеслав Плескач. З 26.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import json
import os
import pathlib
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import audyt_zapyt as Z  # noqa: E402

SDI = "## 26.12.2026\n\n- Плагін 1.120.0. Нове {ABC}.\n- Плагін 1.100.1. Дрібне.\n- Плагін 1.100.0. Межа.\n- Плагін 1.99.1. Старе.\n"
EDR = "- **6.15.0** (25.12.2026): нове\n- **6.13.0** (24.12.2026): межа\n- **6.9.9** (01.12.2026): старе\n"


def dzherela(manifest, holova=lambda v, o, k: ("abcdef0", ""), sdi=SDI, edr=EDR):
    def fail(_v, repo, _f, _p=False):
        return {"sdi-tools": sdi, "edrsr-tool": edr, "sdi-backup": manifest}[repo]
    return {"holova": holova, "fail": fail}


class TestZapyt(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads(Z.KONFIG.read_text(encoding="utf-8"))
        for x in self.cfg["zhurnaly"]:                                 # межі — під вигадані журнали вище: у конфігу вони зростають з кожним аудитом
            x["pislia_versii"] = {"sdi-tools": "1.100.0", "edrsr-tool": "6.13.0"}[x["nazva"]]
        self.shablon = Z.SHABLON.read_text(encoding="utf-8")
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.docs = pathlib.Path(t.name)
        for i in range(3):
            (self.docs / f"claude_{i}.md").write_text("x", encoding="utf-8")
        (self.docs / ".in_memory").write_text("", encoding="utf-8")   # службовий файл /mnt/project — не документ
        self.svizhyi = json.dumps({"data": "2026-12-26", "kilkist": {"dokumenty": 3}})

    def sklasty(self, dz):
        return Z.sklasty(self.cfg, self.shablon, "2026-12-26", (), str(self.docs), dz)

    def test_povnyi_bez_zasterezhen(self):
        t, uvaha = self.sklasty(dzherela(self.svizhyi))
        self.assertEqual(uvaha, [])
        self.assertIn("від 26.12.2026, документів проєкту в ньому 3", t)
        self.assertIn("1.120.0: Нове {ABC}.", t)                    # дужки з журналу — не поле шаблону
        self.assertEqual(re.findall(r"\{[A-Z_]+\}", t), ["{ABC}"])   # усі поля шаблону заповнено
        for o in self.cfg["repozytorii"]:
            self.assertIn(f"- {o['repo']}", t)

    def test_nove_lyshe_pislia_mezhi(self):
        z = {x["nazva"]: x for x in self.cfg["zhurnaly"]}
        self.assertEqual([v for v, _ in Z.nove_z_zhurnalu(SDI, z["sdi-tools"]["vzirets"], "1.100.0")], ["1.120.0", "1.100.1"])
        self.assertEqual([v for v, _ in Z.nove_z_zhurnalu(EDR, z["edrsr-tool"]["vzirets"], "6.13.0")], ["6.15.0"])

    @unittest.skipUnless(pathlib.Path(KORIN, "CHANGELOG.md").is_file(), "немає CHANGELOG.md")
    def test_spravzhnii_zhurnal(self):
        """Формат CHANGELOG.md збігається зі взірцем конфігу: перший запис — чинна версія плагіна."""
        z = next(x for x in self.cfg["zhurnaly"] if x["nazva"] == "sdi-tools")
        r = Z.nove_z_zhurnalu(pathlib.Path(KORIN, "CHANGELOG.md").read_text(encoding="utf-8"), z["vzirets"], "1.0.0")
        pj = pathlib.Path(KORIN, ".claude-plugin", "plugin.json")
        if pj.is_file():
            self.assertEqual(r[0][0], json.loads(pj.read_text(encoding="utf-8"))["version"])

    def test_znimok_zastarilyi(self):
        _, uvaha = self.sklasty(dzherela(json.dumps({"data": "2026-12-20", "kilkist": {"dokumenty": 2}})))
        self.assertEqual(len(uvaha), 2)
        self.assertIn("оновити знімок", uvaha[0])
        self.assertIn("у знімку 2 документів, у проєкті зараз 3", uvaha[1])

    def test_znimok_nedostupnyi(self):
        for m in (None, "не json", "[]", '{"data": 5}', '{"data": "2026-12-26", "kilkist": null}'):
            _, uvaha = self.sklasty(dzherela(m))
            self.assertTrue(any("знімок" in u or "знімку" in u for u in uvaha), m)

    def test_nemaie_dostupu(self):
        t, uvaha = self.sklasty(dzherela(self.svizhyi, holova=lambda v, o, k: (None, "немає доступу") if o.get("pryvatnyi")
                                         else ("abcdef0", "за клоном") if o["repo"] == "sdi-tools" else ("abcdef0", "")))
        pryvatnykh = sum(1 for o in self.cfg["repozytorii"] if o.get("pryvatnyi"))
        self.assertEqual(len(uvaha), pryvatnykh + 1)
        self.assertIn("коміт назви сам", t)

    def test_zhurnal_bez_zapysiv(self):
        for sdi in (None, "інший формат\n"):
            t, uvaha = self.sklasty(dzherela(self.svizhyi, sdi=sdi))
            self.assertEqual(len(uvaha), 1)
            self.assertIn("журнал sdi-tools", uvaha[0])
            self.assertIn("CHANGELOG.md", t)

    def test_novykh_versii_nemaie(self):
        """Верхній запис журналу — саме межа аудиту: нових версій немає, це не збій формату."""
        t, uvaha = self.sklasty(dzherela(self.svizhyi, edr="- **6.13.0** (24.12.2026): межа\n- **6.9.9** (01.12.2026): старе\n"))
        self.assertEqual(uvaha, [])
        self.assertIn("edrsr-tool — після версії 6.13.0 нових версій немає", t)
        # журнал закінчується раніше за межу — конфіг і журнал розійшлися: попередження лишається
        _, uvaha = self.sklasty(dzherela(self.svizhyi, edr="- **6.9.9** (01.12.2026): старе\n"))
        self.assertEqual(len(uvaha), 1)
        self.assertIn("остання — 6.9.9", uvaha[0])

    def test_skorotyty(self):
        s = Z.skorotyty("слово " * 100)
        self.assertLessEqual(len(s), Z.DOVZHYNA + 2)
        self.assertTrue(s.endswith("слово …"))
        self.assertEqual(Z.skorotyty("коротко"), "коротко")

    def test_komanda_kody(self):
        import argparse
        with tempfile.TemporaryDirectory() as t:
            for uvaha, kod in (([], 0), (["x"], 1)):
                a = argparse.Namespace(out=os.path.join(t, "n", "z.md"), kloni=None, dokumenty=str(self.docs), data="2026-12-26")
                with patch.object(Z, "sklasty", return_value=("текст", uvaha)), patch("builtins.print"):
                    self.assertEqual(Z.komanda(a), kod)
                self.assertEqual(pathlib.Path(a.out).read_text(encoding="utf-8"), "текст")


if __name__ == "__main__":
    unittest.main()
