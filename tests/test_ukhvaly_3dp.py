"""ukhvaly_3dp.py build: склад палати в ухвалі (зовнішній аудит 26.12.2026, № 7). Синтетичні дані, без мережі.

Автор: В'ячеслав Плескач. З 26.12.2026.
"""
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest

KORIN = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KORIN))
import ukhvaly_3dp as U  # noqa: E402

SKLAD = {"chair": {"gen": "Зразкового П.П.", "sign": "Перший ЗРАЗКОВИЙ"}, "members": [{"gen": "Зразкової Д.Д.", "sign": "Друга ЗРАЗКОВА"}]}


@unittest.skipUnless(importlib.util.find_spec("docx"), "немає python-docx")
class TestSklad(unittest.TestCase):
    def build(self, **dani):
        with tempfile.TemporaryDirectory() as t:
            f, r = os.path.join(t, "d.json"), os.path.join(t, "r.docx")
            with open(f, "w", encoding="utf-8") as h:
                json.dump({"kind": "vidmova", "date": "26 грудня 2026 року", "established": ["1) Текст."], "operative": ["Відмовити."], **dani}, h, ensure_ascii=False)
            stari, buf = sys.argv, io.StringIO()
            sys.argv = ["ukhvaly_3dp.py", "build", "--data", f, "--out", r]
            try:
                with contextlib.redirect_stdout(buf):
                    U.main()
                kod = 0
            except SystemExit as e:
                kod = e.code
            finally:
                sys.argv = stari
            tekst = ""
            if os.path.exists(r):
                import docx
                d = docx.Document(r)
                tekst = "\n".join([p.text for p in d.paragraphs] + [c.text for row in d.tables[-1].rows for c in row.cells])
            return kod, buf.getvalue(), tekst

    def test_nazvanyi_sklad(self):
        kod, zvit, t = self.build(composition=SKLAD)
        self.assertEqual(kod, 0, zvit)
        self.assertIn("у складі головуючого – Зразкового П.П., членів Третьої Дисциплінарної палати Вищої ради правосуддя Зразкової Д.Д.,", t)
        self.assertIn("Перший ЗРАЗКОВИЙ", t)
        self.assertIn("Друга ЗРАЗКОВА", t)
        self.assertNotIn("УВАГА", zvit)

    def test_porozhnii_sklad(self):
        def z(chair=None, chlen=None):
            return {"chair": {**SKLAD["chair"], **(chair or {})}, "members": [{**SKLAD["members"][0], **(chlen or {})}]}
        for s in ({}, [], "", z({"gen": ""}), z({"sign": " "}), z(None, {"gen": "\u00a0"}), z(None, {"sign": ""}), {**SKLAD, "members": []},
                  {**SKLAD, "members": SKLAD["members"] + [{"gen": "", "sign": ""}]}):
            with self.subTest(s=s):
                kod, _, t = self.build(composition=s)
                self.assertIn("composition", str(kod))
                self.assertEqual(t, "")

    def test_bez_skladu_typovyi_z_poperedzhenniam(self):
        kod, zvit, t = self.build()
        self.assertEqual(kod, 0, zvit)
        self.assertIn("підставлено типовий склад", zvit)
        self.assertIn(U.DEFAULT_COMPOSITION["chair"]["gen"], t)

    def test_nevydymi_symvoly_povtor_i_null(self):
        """Зовнішній аудит, другий раунд, № 7: U+200B замість імені, головуючий серед членів, явний null."""
        g, ch = SKLAD["chair"], SKLAD["members"][0]
        for s, slovo in ((None, "composition"), ({"chair": g, "members": [{"gen": "\u200b", "sign": "\u200b"}]}, "непорожні"),
                         ({"chair": {**g, "sign": "\ufeff\u00ad"}, "members": [ch]}, "непорожні"), ({"chair": g, "members": [{"gen": ".", "sign": "—"}]}, "непорожні"),
                         ({"chair": g, "members": [ch, g]}, "двічі"), ({"chair": g, "members": [ch, ch]}, "двічі"),
                         ({"chair": g, "members": [{"gen": "Іншого І.І.", "sign": "перший\u00a0 ЗРАЗКОВИЙ\u200b"}]}, "двічі"),
                         ({"chair": g, "members": [{"gen": g["gen"], "sign": "Інший ВИГАДАНИЙ"}]}, "двічі")):
            with self.subTest(s=s):
                kod, _, t = self.build(composition=s)
                self.assertIn(slovo, str(kod))
                self.assertEqual(t, "")
        imia = {"gen": "О’Вигаданої-Прикладової Д.Д.", "sign": "Дар’я О’ВИГАДАНА-ПРИКЛАДОВА"}                  # справжні написання — як задано
        kod, zvit, t = self.build(composition={"chair": g, "members": [ch, imia]})
        self.assertEqual(kod, 0, zvit)
        self.assertIn(imia["sign"], t)


if __name__ == "__main__":
    unittest.main()
