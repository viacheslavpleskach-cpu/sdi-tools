"""Незалежний аудит ЄДРСР, рецензія раунду 3, № 48 (доповнення Claude): stan_poshuk.py прибирає теки кешу інших
збірок лише після успішного запуску з відомою версією і без пошкоджених файлів. Автор: В'ячеслав Плескач."""
import os
import sys
import tempfile
import types
import unittest

KORIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KORIN)
import stan_poshuk as S  # noqa: E402
import kesh_perevirka as kp  # noqa: E402
try:
    import duckdb                       # є в CI sdi-tools (pyarrow — немає)
except ImportError:                     # з 01.01.2027 (№ 578): без пакета — пропуск, а не помилка
    duckdb = None


def parquet(path, n=3):
    duckdb.sql(f"COPY (SELECT range AS x FROM range({n})) TO '{path}' (FORMAT parquet)")


@unittest.skipIf(duckdb is None, "немає duckdb")
class Kesh48(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(__import__('shutil').rmtree, self.d, True)
        self.a = types.SimpleNamespace(kesh=self.d)
        self.mt = {'zibrano': '2026-12-20T10:00'}
        self.tag = 'idx_20261220T1000'
        for t in ('idx_staryi', self.tag):
            os.makedirs(os.path.join(self.d, t))
        parquet(os.path.join(self.d, 'idx_staryi', 'a.parquet'))
        self.novyi = os.path.join(self.d, self.tag, 'a.parquet')
        tmp = self.novyi + '.tmp'
        parquet(tmp)
        kp.pryiniaty(tmp, self.novyi, 'parquet', versiia='2026-12-20T10:00', skrypt='test')

    def test_pislia_uspikhu_staryi_prybrano(self):
        S.prybraty_staryi_kesh(self.a, self.mt)
        self.assertEqual(sorted(os.listdir(self.d)), [self.tag])

    def test_poshkodzhenyi_novyi_staryi_lyshaietsia(self):
        with open(self.novyi, 'r+b') as f:
            f.seek(8)
            f.write(b'\x00\x01')
        S.prybraty_staryi_kesh(self.a, self.mt)
        self.assertIn('idx_staryi', os.listdir(self.d))

    def test_versiia_nevidoma_nichoho_ne_prybyraie(self):
        S.prybraty_staryi_kesh(self.a, {'versiia_nevidoma': 'причина', 'zibrano': 'x'})
        self.assertIn('idx_staryi', os.listdir(self.d))


if __name__ == '__main__':
    unittest.main()
