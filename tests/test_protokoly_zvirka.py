"""Офлайн-тести команди zvirka в protokoly_indeks.py (1.8; реєстр пропозицій, № 498).

Автор: В'ячеслав Плескач. 26.12.2026. Без мережі: паспорт набору, curl і gh підмінено; потрібен duckdb.
"""
import contextlib, io, json, os, subprocess, sys, tempfile, unittest, zipfile
from unittest import mock

TUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TUT)
import protokoly_indeks as M  # noqa: E402

try:
    import duckdb
except ImportError:
    duckdb = None

DEN = '20261225'
URL = 'https://example.invalid/a.zip'


def arkhiv(zapysy):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        z.writestr('0.json', json.dumps({'items': [dict(zip(('EDRSR_CODE_2007', 'DOC_DBID', 'DOC_ID'), k)) for k in zapysy]}))
    return b.getvalue()


@unittest.skipIf(duckdb is None, 'немає duckdb')
class Zvirka(unittest.TestCase):
    """Покажчик: 2025 — (1, 10, 100); 2026 — (1, 10, 200) за 24.12 і (1, 10, 300) за 25.12."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = t.name
        self.kesh = os.path.join(self.t, 'kesh')
        os.makedirs(self.kesh)
        self.meta = {'roky': {}}
        self.rik('2025', [('1', '10', '100', '20250301')])
        self.rik('2026', [('1', '10', '200', '20261224'), ('1', '10', '300', DEN)])
        self.stan('stan', {'20261224': ['u0'], DEN: [URL]})
        self.stan('stan_do', {'20261224': ['u0']})
        self.res = {DEN: [(URL, 'a.zip', 'сайт ДСА')], '20261224': [('u0', 'b.zip', 'сайт ДСА')]}

    def rik(self, y, riadky):
        p = os.path.join(self.kesh, f'kliuchi_{y}.parquet')
        c = duckdb.connect()
        c.execute('CREATE TABLE k (court_code VARCHAR, doc_dbid VARCHAR, doc_id VARCHAR, day_file VARCHAR)')
        c.executemany('INSERT INTO k VALUES (?, ?, ?, ?)', riadky)
        c.execute(f"COPY k TO '{p}' (FORMAT parquet)")
        self.meta['roky'][y] = {'tag': f'ix-{y}-t', 'fajly': {f'kliuchi_{y}.parquet': M.sha256(p)}}

    def stan(self, teka, obr):
        os.makedirs(os.path.join(self.t, teka), exist_ok=True)
        with open(os.path.join(self.t, teka, 'obrobleno_2026.json'), 'w', encoding='utf-8') as f:
            json.dump(obr, f)

    def zapusk(self, vmist, *argy, kod_curl=0):
        """→ (код виходу, stdout + stderr)."""
        with open(os.path.join(self.t, 'meta.json'), 'w', encoding='utf-8') as f:
            json.dump(self.meta, f)

        def run(cmd, **k):
            self.assertEqual(cmd[0], 'curl')
            if not kod_curl:
                with open(cmd[cmd.index('-o') + 1], 'wb') as f:
                    f.write(vmist)
            return subprocess.CompletedProcess(cmd, kod_curl, '', 'The requested URL returned error: 502' if kod_curl else '')
        argv = ['x', 'zvirka', '--meta', os.path.join(self.t, 'meta.json'), '--stan', os.path.join(self.t, 'stan'),
                '--kesh', self.kesh, *argy]
        out, kod = io.StringIO(), 0
        with mock.patch.object(sys, 'argv', argv), mock.patch.object(M.P, 'resources', return_value=(self.res, '')), \
                mock.patch.object(M.subprocess, 'run', side_effect=run), mock.patch.object(M.time, 'sleep'), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                M.main()
            except SystemExit as e:
                kod = e.code
                if isinstance(kod, str):
                    out.write(kod)
        return kod, out.getvalue()

    def test_usi_ye_i_tsei_rik_i_poperednii(self):
        # протокол 100 опубліковано ще 2025 року: у 2026-му його немає, але це не нестача
        kod, t = self.zapusk(arkhiv([('1', '10', '300'), ('1', '10', '100')]), '--dni', DEN)
        self.assertEqual(kod, 0, t)
        self.assertIn('записів у файлі 2, унікальних ключів 2, є в покажчику 2, бракує 0 (під цим днем 1, лише в інших роках 1)', t)

    def test_brakuie(self):
        kod, t = self.zapusk(arkhiv([('1', '10', '300'), ('1', '10', '999')]), '--dni', DEN)
        self.assertEqual(kod, 3)
        self.assertIn('бракує 1 з 2', t)
        self.assertIn('1/10/999', t)

    def test_sud_u_kliuchi(self):
        # той самий номер документа в іншого суду — інший протокол (аудит ЄДРСР, № 79)
        kod, t = self.zapusk(arkhiv([('2', '10', '300')]), '--dni', DEN)
        self.assertEqual(kod, 3)
        self.assertIn('2 — 1', t)

    def test_den_bez_sudu_i_chyslovi_kliuchi(self):
        self.rik('2026', [(None, '10', '300', DEN), ('1', '10', '7', DEN)])
        kod, t = self.zapusk(arkhiv([(None, 10, 300), (1, 10, 7)]), '--dni', DEN)
        self.assertEqual(kod, 0, t)

    def test_nyni_obrobleni_dni(self):
        kod, t = self.zapusk(arkhiv([('1', '10', '300')]), '--stan-do', os.path.join(self.t, 'stan_do'))
        self.assertEqual(kod, 0, t)
        self.assertIn('днів звірено 1 з 1', t)
        self.assertNotIn('20261224:', t)

    def test_novykh_dniv_nemaie(self):
        kod, t = self.zapusk(b'', '--stan-do', os.path.join(self.t, 'stan'))
        self.assertEqual(kod, 0)
        self.assertIn('нових днів у цій збірці немає', t)

    def test_maks_nainovishi(self):
        self.stan('stan_do', {})
        kod, t = self.zapusk(arkhiv([('1', '10', '300')]), '--stan-do', os.path.join(self.t, 'stan_do'), '--maks', '1')
        self.assertEqual(kod, 0, t)
        self.assertIn('нових днів 2, звіряються 1 найновіших', t)
        self.assertNotIn('20261224:', t)
        self.assertNotEqual(self.zapusk(b'', '--dni', DEN, '--maks', '0')[0], 0)

    def test_dzherelo_nedostupne_ne_zbii(self):
        kod, t = self.zapusk(b'', '--dni', DEN, kod_curl=22)
        self.assertEqual(kod, 0, t)
        self.assertIn('::warning', t)
        self.assertIn('днів звірено 0 з 1', t)
        self.assertNotIn('бракує', t)

    def test_poshkodzhenyi_arkhiv_ne_nul_protokoliv(self):
        kod, t = self.zapusk(b'ne zip', '--dni', DEN)
        self.assertEqual(kod, 0)
        self.assertIn('::warning', t)
        self.assertIn('днів звірено 0 з 1', t)

    def test_arkhiv_zamineno(self):
        self.res[DEN] = [('https://example.invalid/novyi.zip', 'a.zip', 'сайт ДСА')]
        kod, t = self.zapusk(arkhiv([('1', '10', '999')]), '--dni', DEN)
        self.assertEqual(kod, 0)
        self.assertIn('архів замінено після збірки', t)

    def test_den_ne_obrobleno(self):
        self.stan('stan', {'20261224': ['u0']})
        kod, t = self.zapusk(arkhiv([('1', '10', '300')]), '--dni', DEN)
        self.assertEqual(kod, 3)
        self.assertIn('день не оброблено', t)

    def test_chuzhyi_fajl_kliuchiv(self):
        # sha256 не з meta.json, а репозиторій не названо — зупинка, а не звірка зі старим покажчиком
        self.meta['roky']['2025']['fajly']['kliuchi_2025.parquet'] = '0' * 64
        kod, t = self.zapusk(arkhiv([('1', '10', '300')]), '--dni', DEN)
        self.assertNotEqual(kod, 0)
        self.assertIn('kliuchi_2025.parquet', t)

    def test_khybnyi_den(self):
        self.assertIn('РРРРММДД', self.zapusk(b'', '--dni', '25.12.2026')[1])


if __name__ == '__main__':
    unittest.main()
