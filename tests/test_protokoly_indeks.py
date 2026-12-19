"""Офлайн-тести protokoly_indeks.py (1.4): тимчасова недоступність джерела не валить dni.

Автор: В'ячеслав Плескач. 19.12.2026. Без мережі й без duckdb: curl, resources і пул процесів підмінено.
"""
import contextlib, datetime as dt, io, json, os, subprocess, sys, tempfile, types, unittest
from unittest import mock

TUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TUT)
import protokoly_indeks as M  # noqa: E402


class SyncPool:
    """Замість ProcessPoolExecutor: та сама map, але в цьому процесі."""
    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def map(self, f, it):
        return map(f, it)


def den(dniv_tomu):
    return (dt.date.today() - dt.timedelta(days=dniv_tomu)).strftime('%Y%m%d')


class Tymchasova(unittest.TestCase):
    def test_kody(self):
        self.assertTrue(M.tymchasova(22, 'curl: (22) The requested URL returned error: 502\n'))
        self.assertTrue(M.tymchasova(22, 'curl: (22) The requested URL returned error: 429'))
        self.assertTrue(M.tymchasova(28, 'curl: (28) Operation timed out'))
        self.assertTrue(M.tymchasova(7, 'curl: (7) Failed to connect'))
        self.assertTrue(M.tymchasova(56, 'curl: (56) Recv failure: Connection reset by peer'))
        self.assertFalse(M.tymchasova(22, 'curl: (22) The requested URL returned error: 404'))
        self.assertFalse(M.tymchasova(22, ''))
        self.assertFalse(M.tymchasova(23, 'curl: (23) Failure writing output'))

    def test_vik(self):
        self.assertEqual(M.vik_dniv('20261217', dt.date(2026, 12, 19)), 2)
        self.assertEqual(M.vik_dniv('20261219', dt.date(2026, 12, 19)), 0)


class ObrobytyDen(unittest.TestCase):
    def zapusk(self, vidpovidi):
        """vidpovidi: {назва архіву: (код curl, stderr)} — усі спроби повертають те саме."""
        def run(cmd, **k):
            imia = os.path.basename(cmd[-1])
            kod, err = vidpovidi[imia]
            return subprocess.CompletedProcess(cmd, kod, '', err)
        files = [(f'https://example.invalid/{n}', n, 'сайт ДСА') for n in vidpovidi]
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(M, 'need', return_value=types.SimpleNamespace()), \
                mock.patch.object(M.subprocess, 'run', side_effect=run), \
                mock.patch.object(M.time, 'sleep'):
            return M.obrobyty_den(('20261218', files, tmp))

    def test_502_tymchasova(self):
        day, n, err, tymch = self.zapusk({'a.zip': (22, 'curl: (22) The requested URL returned error: 502')})
        self.assertIsNone(n)
        self.assertIn('502', err)
        self.assertTrue(tymch)

    def test_404_ne_tymchasova(self):
        _, n, _, tymch = self.zapusk({'a.zip': (22, 'curl: (22) The requested URL returned error: 502'),
                                      'b.zip': (22, 'curl: (22) The requested URL returned error: 404')})
        self.assertIsNone(n)
        self.assertFalse(tymch)


class CmdDni(unittest.TestCase):
    def zapusk(self, rezultaty, terpity=M.TERPITY_DNIV):
        """rezultaty: {день: (протоколів або None, тимчасова)} → (код виходу, stdout, obrobleno)."""
        res = {d: [(f'https://example.invalid/{d}.zip', f'{d}.zip', 'сайт ДСА')] for d in rezultaty}

        def obr(args):
            d = args[0]
            n, tymch = rezultaty[d]
            return (d, n, '', False) if n is not None else (d, None, f'{d}.zip: curl: (22) error: 502', tymch)
        rik = int(next(iter(rezultaty))[:4])
        with tempfile.TemporaryDirectory() as tmp:
            fobr = os.path.join(tmp, 'obrobleno.json')
            a = types.SimpleNamespace(out=tmp, obrobleno=fobr, rik=rik, dni=None, pivrik=None, procesiv=1,
                                      terpity_dniv=terpity)
            out, kod = io.StringIO(), 0
            with mock.patch.object(M.P, 'resources', return_value=(res, '')), \
                    mock.patch.object(M, 'obrobyty_den', side_effect=obr), \
                    mock.patch.object(M, 'ProcessPoolExecutor', SyncPool), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                try:
                    M.cmd_dni(a)
                except SystemExit as e:
                    kod = e.code
            with open(fobr, encoding='utf-8') as f:
                return kod, out.getvalue(), json.load(f)

    def test_svizhyi_zbii_dzherela_poperedzhennia(self):
        d1, d2 = den(2), den(1)
        if d1[:4] != d2[:4]:
            self.skipTest('межа року')
        kod, out, obr = self.zapusk({d1: (None, True), d2: (None, True)})
        self.assertEqual(kod, 0)
        self.assertIn('::warning', out)
        self.assertNotIn(d1, obr)
        self.assertNotIn(d2, obr)

    def test_starishyi_den_pomylka(self):
        d = den(M.TERPITY_DNIV + 1)
        kod, out, obr = self.zapusk({d: (None, True)})
        self.assertEqual(kod, 3)
        self.assertNotIn('::warning', out)

    def test_ne_tymchasova_pomylka(self):
        kod, _, _ = self.zapusk({den(1): (None, False)})
        self.assertEqual(kod, 3)

    def test_terpity_0(self):
        kod, _, _ = self.zapusk({den(1): (None, True)}, terpity=0)
        self.assertEqual(kod, 3)

    def test_zmishano(self):
        d1, d2 = den(2), den(1)
        if d1[:4] != d2[:4]:
            self.skipTest('межа року')
        kod, out, obr = self.zapusk({d1: (5, False), d2: (None, True)})
        self.assertEqual(kod, 0)
        self.assertIn(d1, obr)
        self.assertNotIn(d2, obr)
        self.assertIn('::warning', out)


if __name__ == '__main__':
    unittest.main()
