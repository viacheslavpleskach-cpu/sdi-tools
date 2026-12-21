"""protokoly_zriz.py (разовий інструмент № 47): три контрольні зрізи аудитора (check_zriz.py з EDRSR_R3_fixes.zip).

Автор: В'ячеслав Плескач. 21.12.2026.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import duckdb
except ImportError:                                   # pragma: no cover
    duckdb = None


@unittest.skipIf(duckdb is None, "немає duckdb")
class Zriz47(unittest.TestCase):
    def test_try_zrizy(self):
        from protokoly_zriz import zriz
        with tempfile.TemporaryDirectory() as d, duckdb.connect() as c:
            root = Path(d)
            for day, values in [('20251231', ['A']), ('20260101', ['B']), ('20260102', ['C', 'D'])]:
                c.execute('create or replace table t(doc_dbid varchar, doc_id varchar, reporting_judge varchar, '
                          'day_file varchar, dzherelo varchar)')
                c.executemany('insert into t values (?,?,?,?,?)', [('1', '1', n, day, 'dsa') for n in values])
                c.execute(f"copy t to '{root / f'den_{day}.parquet'}' (format parquet)")
            for day, expected in [('20251231', ['A']), ('20260101', ['B']), ('20260102', [])]:
                with self.subTest(day=day):
                    counts = zriz(root, day, root / day)
                    result = c.execute(f"select reporting_judge from read_parquet('{root / day / 'final_rows.parquet'}')").fetchall()
                    self.assertEqual([x[0] for x in result], expected)
                    self.assertEqual(counts['changed'], int(day != '20251231'))
                    self.assertEqual(counts['ambiguous'], 2 if day == '20260102' else 0)

    def test_isnuiucha_teka(self):
        from protokoly_zriz import zriz
        with tempfile.TemporaryDirectory() as d, duckdb.connect() as c:
            root = Path(d)
            c.execute("create table t as select '1' doc_dbid, '1' doc_id, '20260101' day_file, 'dsa' dzherelo")
            c.execute(f"copy t to '{root / 'den_20260101.parquet'}' (format parquet)")
            (root / 'out').mkdir()
            with self.assertRaises(FileExistsError):
                zriz(root, '20260101', root / 'out')


if __name__ == "__main__":
    unittest.main()
