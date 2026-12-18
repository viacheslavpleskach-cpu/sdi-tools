"""Офлайн-тести кешу vrp_vidkryti_dani.py 2.2: незавершені завантаження, вільне місце, очікування замка.

Автор: В'ячеслав Плескач. 18.12.2026.
"""
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import vrp_vidkryti_dani as v  # noqa: E402


def chytaty(f):
    with open(f) as h:
        return h.read()


def mertvyi_pid():
    p = subprocess.Popen([sys.executable, '-c', 'pass'])
    p.wait()
    return p.pid


class TestKesh(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.stare = v.CACHE, v.ZAMOK_KHV
        v.CACHE = self.d

    def tearDown(self):
        v.CACHE, v.ZAMOK_KHV = self.stare

    def test_syroty(self):
        path = os.path.join(self.d, 'distributions.json')
        mertvyi = f'{path}.part.{mertvyi_pid()}'
        mertvyi_body = f'{path}.part.{mertvyi_pid()}.body'
        zhyvyi = f'{path}.part.{os.getpid()}'
        for f in (mertvyi, mertvyi_body, zhyvyi):
            with open(f, 'w') as h:
                h.write('x' * 10)
        v.prybraty_syroty(path)
        self.assertFalse(os.path.exists(mertvyi))
        self.assertFalse(os.path.exists(mertvyi_body))
        self.assertTrue(os.path.exists(zhyvyi))

    def test_mistse(self):
        path = os.path.join(self.d, 'x.json')
        v.perevirka_mistsia(path, 1, 'x.json')          # 1 байт є завжди
        with self.assertRaises(SystemExit) as e:
            v.perevirka_mistsia(path, 10 ** 18, 'x.json')
        self.assertIn('Недостатньо місця', str(e.exception))

    def test_zamok_mezha(self):
        v.ZAMOK_KHV = 0
        lp = os.path.join(self.d, 'res.lock')
        with v.cache_lock('res'):
            self.assertIn(f'pid {os.getpid()}', chytaty(lp))
            with self.assertRaises(SystemExit) as e:      # другий опис файла в тому самому процесі — замок зайнятий
                with v.cache_lock('res'):
                    pass
            self.assertIn(f'pid {os.getpid()}', str(e.exception))
        self.assertEqual(chytaty(lp), '')            # після звільнення файл замка порожній
        with v.cache_lock('res'):                         # і замок знову можна взяти
            pass


if __name__ == '__main__':
    unittest.main()
