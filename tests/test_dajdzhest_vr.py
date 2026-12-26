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
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                UD.cmd_dajdzhest(types.SimpleNamespace(zapysy=zp, hub=t))
            self.vyvid = buf.getvalue()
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

    def test_neisnuiucha_data(self):
        """Зовнішній аудит 26.12.2026, № 12: «31.02.2026» потрапляло на сайт як 2026-02-31. Записи інших постанов лишаються."""
        p = self.zapusk([zapys("1", vr_ranishe="31.11.2026"), zapys("2", vr_ranishe="2026-11-31"), zapys("3", vr_ranishe="09.11.2026")])
        self.assertEqual({k: x.get("vrr") for k, x in p.items()}, {"dg1": None, "dg2": None, "dg3": "2026-11-09"})
        self.assertIn("1: vr_ranishe «31.11.2026»", self.vyvid)
        self.assertIn("2: vr_ranishe «2026-11-31»", self.vyvid)
        self.assertNotIn("3: vr_ranishe", self.vyvid)

    def test_ranishe_za_samu_postanovu(self):
        p = self.zapusk([zapys("1", vr_ranishe="02.11.2026"), zapys("2", vr_ranishe="03.11.2026")])
        self.assertEqual({k: x.get("vrr") for k, x in p.items()}, {"dg1": None, "dg2": "2026-11-03"})
        self.assertIn("1: vr_ranishe «02.11.2026»", self.vyvid)

    def test_data_postanovy_neisnuie(self):
        """Дата входить до адреси запису: з неіснуючою датою нічого не записувати, назвати doc_id."""
        for d in ({"date": "31.11.2026"}, {"date": ""}, {"oprylyudneno": "24.13.2026"}):
            with self.subTest(d=d), self.assertRaises(SystemExit) as e:
                self.zapusk([zapys("1"), zapys("77", **d)])
            self.assertIn("77", str(e.exception.code))

    def test_oprylyudneno_ranishe_za_postanovu(self):
        """Другий раунд, № 12: постанова від 03.11 з оприлюдненням 02.11 потрапляла на сайт. Нічого не записувати, файл незмінний."""
        with tempfile.TemporaryDirectory() as t:
            zp, dp = os.path.join(t, "z.json"), os.path.join(t, "vpvs", "dajdzhest.json")
            a = types.SimpleNamespace(zapysy=zp, hub=t)
            for zapysy, dobre in (([zapys("1", oprylyudneno="03.11.2026")], True), ([zapys("2"), zapys("77", oprylyudneno="02.11.2026")], False)):
                with open(zp, "w", encoding="utf-8") as f:
                    json.dump(zapysy, f, ensure_ascii=False)
                if dobre:
                    with contextlib.redirect_stdout(io.StringIO()):
                        UD.cmd_dajdzhest(a)
                    with open(dp, encoding="utf-8") as f:
                        bulo = f.read()
                else:
                    with self.assertRaises(SystemExit) as e:
                        UD.cmd_dajdzhest(a)
                    for s in ("77", "03.11.2026", "02.11.2026"):
                        self.assertIn(s, str(e.exception.code))
            with open(dp, encoding="utf-8") as f:
                self.assertEqual(f.read(), bulo)

    def test_ne_dlia_vstupnoi_ta_rezoliutyvnoi(self):
        p = self.zapusk([zapys("1", vyd="вступна та резолютивна частини", vr_ranishe="09.11.2026")])
        self.assertNotIn("vrr", p["dg1"])


class TestNemaieZapysiv(unittest.TestCase):
    """Файла записів немає — зупинка, а не «нових записів 0» (до 26.12.2026 записи дайджесту губилися мовчки)."""

    def test_ua_dodatky(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(SystemExit) as e:
                UD.cmd_dajdzhest(types.SimpleNamespace(zapysy=os.path.join(t, "nemaie.json"), hub=t))
            self.assertIn("файла немає", str(e.exception.code))
            self.assertFalse(os.path.exists(os.path.join(t, "vpvs")))

    def zbir(self, t, zapysy):
        """main() із zbir: шлях, який дійшов до cmd_zbir, або код зупинки."""
        otrymano, bulo, tut, argv = [], S.cmd_zbir, os.getcwd(), sys.argv
        S.cmd_zbir = lambda a: otrymano.append(a)
        sys.argv = ["ua_sait.py", "zbir", "--hub", "hub", "--vpvs-repo", "repo", "--zapysy", zapysy]
        os.chdir(t)
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                S.main()
        except SystemExit as e:
            return e.code
        finally:
            os.chdir(tut); S.cmd_zbir, sys.argv = bulo, argv
        return otrymano[0]

    def test_ua_sait(self):
        with tempfile.TemporaryDirectory() as t:
            t = os.path.realpath(t)
            self.assertEqual(self.zbir(t, "nemaie.json"), 2)
            open(os.path.join(t, "z.json"), "w").close()
            a = self.zbir(t, "z.json")
            self.assertEqual([a.zapysy, a.vpvs_repo], [os.path.join(t, "z.json"), os.path.join(t, "repo")])


class TestAvtorOkremoiDumky(unittest.TestCase):
    """PROMT.md, розд. 3: автора окремої думки в rez не називати — С5 зупиняє коміт на будь-якому «Прізвище І. Б.»."""

    def test_c5(self):
        z = lambda rez: S.pd_diahnostyka([("vpvs/dajdzhest.json", "dg1", {"x": rez})])
        self.assertTrue(z("До постанови є окрема думка судді Іваненко О. А."))
        self.assertEqual(z("До постанови висловлено окрему думку судді Великої Палати."), [])


if __name__ == "__main__":
    unittest.main()
