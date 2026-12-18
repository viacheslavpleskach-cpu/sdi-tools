"""Офлайн-тести пошуку невдалих розривів у linebreak_nbsp.py 1.39.2: межі клітинок таблиць.

Автор: В'ячеслав Плескач. 18.12.2026.

Рендер (LibreOffice → PDF) і поділ сторінки на клітинки тут не перевіряються — лише те,
що bad_breaks не поєднує рядки через межу сегмента (None) і знаходить розриви всередині нього.
"""
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import lxml.etree  # noqa: F401
except ImportError:                      # для bad_breaks lxml не потрібен
    lx = types.ModuleType('lxml')
    lx.etree = types.ModuleType('lxml.etree')
    sys.modules['lxml'] = lx
    sys.modules['lxml.etree'] = lx.etree
import linebreak_nbsp as lb  # noqa: E402


class BadBreaks(unittest.TestCase):
    def test_mezha_klitynky(self):
        # кінець однієї клітинки («… і») і початок іншої — не розрив
        lines = ['Чи усвідомлювали Ви, що засідання відкрите і', None, 'Так, наводив приклад', None]
        self.assertEqual(lb.bad_breaks(lines), [])

    def test_rozryv_u_klitynci(self):
        lines = [None, 'Чи усвідомлювали Ви, що засідання відкрите і', 'Ваші слова можуть бути оприлюднені?', None]
        br = lb.bad_breaks(lines)
        self.assertEqual(len(br), 1)
        why, tail, head, nth = br[0]
        self.assertTrue(why.startswith('1:'))
        self.assertEqual(head, 'Ваші слова')
        self.assertEqual(nth, 0)

    def test_tekst_bez_tablyts(self):
        lines = ['Указ Президента України від 21', 'травня 2009 року № 1406-VI']
        br = lb.bad_breaks(lines)
        self.assertEqual([b[0][:2] for b in br], ['3а'])

    def test_kliuch_ne_peretynaie_mezhu(self):
        # «засідання відкрите і» + «Ваші слова» у двох різних клітинках не утворюють входження ключа
        lines = ['засідання відкрите і', None, 'Ваші слова', None, 'засідання відкрите і', 'Ваші слова тощо', None]
        br = lb.bad_breaks(lines)
        self.assertEqual(len(br), 1)
        self.assertEqual(br[0][3], 0)
        # а той самий фрагмент усередині іншої клітинки — входження (номер 1)
        lines = ['засідання відкрите і Ваші слова', None, 'засідання відкрите і', 'Ваші слова тощо', None]
        self.assertEqual(lb.bad_breaks(lines)[0][3], 1)


if __name__ == '__main__':
    unittest.main()
