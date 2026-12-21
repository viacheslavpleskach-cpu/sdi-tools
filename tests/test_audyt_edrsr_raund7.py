"""Аудит ЄДРСР, рецензія раунду 3, черга Б, № 47: міжрічні конфлікти версій протоколів у читачі.

Автор: В'ячеслав Плескач. 21.12.2026. Покажчик двох років будує protokoly_indeks.py 1.6 (2025 і 2026, той самий протокол
опубліковано вдруге в 2026 з іншим суддею-доповідачем); protokoly_poshuk.py --case має повернути лише пізнішу версію і
назвати конфлікт у межах перевірки; рік, звірений без суми вмісту, — «міжрічні конфлікти не перевірено».
На protokoly_poshuk.py 2.3.1 не проходять (два рядки одного протоколу, немає позначок), на 2.4.0 — проходять.
"""
import importlib
import json
import os
import shutil
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import duckdb
except ImportError:                                   # pragma: no cover
    duckdb = None

from test_audyt_edrsr_raund3b import ProtokolyBaza   # noqa: E402


@unittest.skipIf(duckdb is None, "немає duckdb")
class ProtokolyMizhrichni47(ProtokolyBaza):
    TEGY = {"2025": "ix-2025-20261221-0000", "2026": "ix-2026-20261221-0000"}

    def pobuduvaty(self, bez_sumy_2025=False, new_number="757/1/25"):
        import protokoly_indeks as PI
        PI = importlib.reload(PI)
        dni, out = os.path.join(self.tmp.name, "dni"), os.path.join(self.tmp.name, "out")
        os.makedirs(dni, exist_ok=True)
        con = duckdb.connect()
        F = PI.P.F

        def den(d, suddia):
            con.execute("CREATE OR REPLACE TABLE x (" + ", ".join(f"{c} VARCHAR" for c in F) + ")")
            r = dict.fromkeys(F, "")
            r.update(day_file=d, dzherelo="dsa", court_code="2606", doc_dbid="1", doc_id="1", case_number=("757/1/25" if d=="20251231" else new_number),
                     reporting_judge=suddia, distribution_start="2025-12-30 10:00:00", protocol_type="Протокол")
            con.execute("INSERT INTO x VALUES (" + ", ".join("?" * len(F)) + ")", [r[c] for c in F])
            con.execute(f"COPY x TO '{dni}/den_{d}.parquet' (FORMAT parquet)")

        den("20251231", "Коваль А.А.")
        den("20260105", "Шевчук В.В.")
        PI.cmd_rik(types.SimpleNamespace(rik=2025, dni=dni, out=out, ranishi=None, memory="1GB"))
        kl = os.path.join(out, "kliuchi_2025.parquet")
        if bez_sumy_2025:                              # покажчик 2025, зібраний до 1.6
            st = os.path.join(self.tmp.name, "kliuchi_2025_stari.parquet")
            con.execute(f"COPY (SELECT doc_dbid, doc_id, day_file FROM read_parquet('{kl}')) TO '{st}' (FORMAT parquet)")
            kl = st
        # 2025 у покажчику зберігається окремо — рік 2026 збирається в ту саму теку, тож скопіювати файли 2025 заздалегідь
        roky = {}
        for y in ("2025", "2026"):
            if y == "2026":
                PI.cmd_rik(types.SimpleNamespace(rik=2026, dni=dni, out=out, ranishi=kl, memory="1GB"))
            ch = json.load(open(os.path.join(out, f"chastyna_{y}.json"), encoding="utf-8"))
            d = os.path.join(self.kesh, "ix", self.TEGY[y])
            os.makedirs(d, exist_ok=True)
            for n in ch["fajly"]:
                shutil.copy(os.path.join(out, n), d)
            roky[y] = {"tag": self.TEGY[y], **{k: v for k, v in ch.items() if k != "fajly"}}
        meta = {"roky": roky, "den_pershyi": "20251231", "den_ostannii": "20260105", "onovleno": "-"}
        p = os.path.join(self.tmp.name, "meta.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False)
        return p, roky

    def zapyt(self, meta, number="757/1/25"):
        import csv
        from unittest import mock
        from test_audyt_edrsr_raund3b import zapusk
        out = os.path.join(self.tmp.name, "rez.tsv")
        with mock.patch.dict(os.environ, {"PROTOKOLY_META": meta}):
            o, e, kod = zapusk(self.R.main, ["protokoly_poshuk.py", "--case", number, "--cache", self.kesh,
                                             "--dzherelo", "indeks", "--out", out])
        self.assertIn(kod, (None, 0), e)
        with open(out, encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh, delimiter="\t"))
        mezhi = json.dumps(json.load(open(out + ".pidsumok.json", encoding="utf-8")), ensure_ascii=False)
        return rows, mezhi

    def test_konflikt_lyshe_piznisha_versiia(self):
        meta, roky = self.pobuduvaty()
        self.assertEqual(roky["2026"]["mizhrichni"]["konfliktiv"], 1)
        rows, mezhi = self.zapyt(meta)
        self.assertEqual([(r["day_file"], r["reporting_judge"]) for r in rows], [("20260105", "Шевчук В.В.")])
        self.assertIn("міжрічних конфліктів версій — 1", mezhi)
        self.assertNotIn("міжрічні конфлікти версій протоколів", mezhi)

    def test_rik_bez_sumy_ne_perevireno(self):
        meta, roky = self.pobuduvaty(bez_sumy_2025=True)
        self.assertTrue(roky["2026"]["mizhrichni"]["status"].startswith("міжрічні конфлікти не перевірено"))
        rows, mezhi = self.zapyt(meta)
        self.assertEqual([(r["day_file"], r["reporting_judge"]) for r in rows], [("20251231", "Коваль А.А.")])
        self.assertIn("міжрічні конфлікти версій протоколів", mezhi)
        self.assertIn("2026", mezhi)


if __name__ == "__main__":
    unittest.main()
