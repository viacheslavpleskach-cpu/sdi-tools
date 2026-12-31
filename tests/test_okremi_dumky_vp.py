"""Окремі думки до постанов ВП ВС з журналу дайджесту (реєстр № 573): ua_dodatky.py dajdzhest --zhurnal (поле od
у vpvs/dajdzhest.json) і ua_dysc.okremi_dumky_vp (поле od записів ВП ВС на українській вкладці).

Автор: В'ячеслав Плескач. З 31.12.2026. Синтетичні дані, без мережі.
"""
import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ua_dodatky as UD  # noqa: E402
import ua_dysc as D  # noqa: E402

POLIA = ["doc_id", "cause_num", "grupa", "vyd", "adjudication_date", "date_publ", "u_daidzhesti", "opratsovano"]


def zhurnal(t, riadky):
    p = os.path.join(t, "zhurnal.csv")
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, POLIA)
        w.writeheader()
        for r in riadky:
            w.writerow({**{k: "" for k in POLIA}, **r})
    return p


def od(doc_id, case, d, publ, vyd="окрема думка"):
    return {"doc_id": doc_id, "cause_num": case, "grupa": "scgc", "vyd": vyd, "adjudication_date": d, "date_publ": publ}


def zapys(doc_id, case="990SCGC/5/25", date="03.11.2026", vyd="повна постанова"):
    return {"doc_id": doc_id, "case": case, "provadzhennia": "11-74сап25", "date": date, "oprylyudneno": "29.12.2026",
            "grupa": "scgc", "vyd": vyd, "sut": "Суть", "rezultat": "Без змін.", "rez": "Резюме.", "vidstup": False}


class TestDajdzhest(unittest.TestCase):
    def zapusk(self, t, zapysy=None, riadky=(), zh=True):
        zp = ""
        if zapysy is not None:
            zp = os.path.join(t, "zapysy.json")
            with open(zp, "w", encoding="utf-8") as f:
                json.dump(zapysy, f, ensure_ascii=False)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            UD.cmd_dajdzhest(types.SimpleNamespace(zapysy=zp, zhurnal=zhurnal(t, riadky) if zh else "", hub=t))
        self.vyvid = buf.getvalue()
        with open(os.path.join(t, "vpvs", "dajdzhest.json"), encoding="utf-8") as f:
            return {x["i"]: x for x in json.load(f)["p"]}

    def test_dumka_do_novoi_i_ranishe_opublikovanoi(self):
        """Думка оприлюднена пізніше за постанову: дописується і до повної постанови, і до вступної та резолютивної частин."""
        with tempfile.TemporaryDirectory() as t:
            p = self.zapusk(t, [zapys("142792913"), zapys("141267335", vyd="вступна та резолютивна частини")])
            self.assertTrue(all("od" not in x for x in p.values()))
            # наступний запуск без нових записів: лише журнал (кирилиця в номері справи, як у ЄДРСР)
            p = self.zapusk(t, None, [od("142805395", "990SСGС/5/25", "2026-11-03", "2026-12-30"),
                                      od("142254437", "990SСGС/5/25", "2026-11-03", "2026-12-10"),
                                      od("142792913", "990SСGС/5/25", "2026-11-03", "2026-12-29", vyd="повна постанова")])
            self.assertEqual(p["dg142792913"]["od"], ["142254437", "142805395"])     # за датою оприлюднення
            self.assertEqual(p["dg141267335"]["od"], ["142254437", "142805395"])
            self.assertIn("окремих думок до записів додано: 4", self.vyvid)

    def test_bez_zmin_fail_ne_perepysuietsia(self):
        with tempfile.TemporaryDirectory() as t:
            r = [od("142805395", "990SCGC/5/25", "2026-11-03", "2026-12-30")]
            self.zapusk(t, [zapys("142792913")], r)
            f = os.path.join(t, "vpvs", "dajdzhest.json")
            bulo = open(f, encoding="utf-8").read()
            os.utime(f, (0, 0))
            self.zapusk(t, None, r)
            self.assertIn("змін немає", self.vyvid)
            self.assertEqual(os.path.getmtime(f), 0)
            self.assertEqual(open(f, encoding="utf-8").read(), bulo)

    def test_insha_sprava_chy_data_ne_pryviazuiutsia(self):
        with tempfile.TemporaryDirectory() as t:
            p = self.zapusk(t, [zapys("1")], [od("9", "990SCGC/5/25", "2026-11-04", "2026-12-30"),
                                             od("8", "990SCGC/6/25", "2026-11-03", "2026-12-30"),
                                             od("7", "990SCGC/5/25", "2026-02-31", "2026-12-30")])
            self.assertNotIn("od", p["dg1"])

    def test_potriben_odyn_iz_dvokh(self):
        with self.assertRaises(SystemExit):
            UD.cmd_dajdzhest(types.SimpleNamespace(zapysy="", zhurnal="", hub="/nema"))

    def test_bez_zhurnalu_iak_ranishe(self):
        with tempfile.TemporaryDirectory() as t:
            p = self.zapusk(t, [zapys("1")], zh=False)
            self.assertNotIn("od", p["dg1"])


class TestUaDysc(unittest.TestCase):
    def test_okremi_dumky_vp(self):
        with tempfile.TemporaryDirectory() as t:
            p = zhurnal(t, [od("142792924", "990SСGС/30/24", "2026-09-10", "2026-12-29"),
                            od("140000001", "990SCGC/30/24", "2026-09-10", "2026-09-20"),
                            od("140000002", "990/391/24", "2026-10-08", "2026-12-30"),
                            od("x", "990SCGC/1/26", "2026-09-10", "2026-12-29"),
                            od("140000003", "990SCGC/2/26", "2026-09-10", "2026-12-29", vyd="повна постанова")])
            v = D.okremi_dumky_vp(p)
            self.assertEqual(v[("990SCGC/30/24", "2026-09-10")], ["140000001", "142792924"])
            self.assertEqual(v[("990/391/24", "2026-10-08")], ["140000002"])
            self.assertEqual(len(v), 2)
            self.assertEqual(D.okremi_dumky_vp(os.path.join(t, "nema.csv")), {})
            self.assertEqual(D.okremi_dumky_vp(""), {})


if __name__ == "__main__":
    unittest.main()
