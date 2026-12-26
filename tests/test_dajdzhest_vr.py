"""Дата раніше оприлюднених вступної та резолютивної частин у записах дайджесту ВП ВС (ua_dodatky.py dajdzhest, поле vrr).

Автор: В'ячеслав Плескач. З 26.12.2026. Синтетичні записи, без мережі.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ua_dodatky as UD  # noqa: E402
import ua_sait as S  # noqa: E402


def zapys(doc_id, **kw):
    return {"doc_id": doc_id, "case": "990/1/26", "provadzhennia": "11-1заі26", "date": "03.11.2026",
            "oprylyudneno": "24.12.2026", "grupa": "adm", "vyd": "повна постанова", "sut": "Суть", "rezultat": "Залишено без змін.",
            "rez": "Резюме постанови.", "vidstup": False, **kw}


class TestVrRanishe(unittest.TestCase):
    def zapusk(self, zapysy):
        with tempfile.TemporaryDirectory() as t:
            zp = os.path.join(t, "zapysy.json")
            with open(zp, "w", encoding="utf-8") as f:
                json.dump(zapysy, f, ensure_ascii=False)
            with contextlib.redirect_stdout(io.StringIO()):
                UD.cmd_dajdzhest(types.SimpleNamespace(zapysy=zp, hub=t))
            with open(os.path.join(t, "vpvs", "dajdzhest.json"), encoding="utf-8") as f:
                return {x["i"]: x for x in json.load(f)["p"]}

    def test_data_v_oboh_formatakh(self):
        p = self.zapusk([zapys("1", vr_ranishe="09.11.2026"), zapys("2", vr_ranishe="2026-11-09")])
        self.assertEqual([p["dg1"]["vrr"], p["dg2"]["vrr"]], ["2026-11-09", "2026-11-09"])
        self.assertEqual(p["dg1"]["op"], "2026-12-24")

    def test_bez_daty_zapys_nezminnyi(self):
        p = self.zapusk([zapys("1"), zapys("2", vr_ranishe=""), zapys("3", vr_ranishe=None), zapys("4", vr_ranishe="раніше")])
        self.assertTrue(all("vrr" not in x for x in p.values()))

    def test_ne_ranishe_za_povnyi_tekst(self):
        """Справа № 990/369/25: повний текст — 22.12.2026, вступна та резолютивна частини — 23.12.2026."""
        p = self.zapusk([zapys("1", oprylyudneno="22.12.2026", vr_ranishe="23.12.2026"), zapys("2", vr_ranishe="24.12.2026")])
        self.assertTrue(all("vrr" not in x for x in p.values()))

    def test_ne_dlia_vstupnoi_ta_rezoliutyvnoi(self):
        p = self.zapusk([zapys("1", vyd="вступна та резолютивна частини", vr_ranishe="09.11.2026")])
        self.assertNotIn("vrr", p["dg1"])


class TestAvtorOkremoiDumky(unittest.TestCase):
    """PROMT.md, розд. 3: автора окремої думки в rez не називати — С5 зупиняє коміт на будь-якому «Прізвище І. Б.»."""

    def test_c5(self):
        z = lambda rez: S.pd_diahnostyka([("vpvs/dajdzhest.json", "dg1", {"x": rez})])
        self.assertTrue(z("До постанови є окрема думка судді Іваненко О. А."))
        self.assertEqual(z("До постанови висловлено окрему думку судді Великої Палати."), [])


if __name__ == "__main__":
    unittest.main()
