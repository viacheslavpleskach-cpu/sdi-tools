"""Офлайн-тести pravky_tools.py і pravky_veliki.py (без DOCX і без мережі).

Автор: В'ячеслав Плескач. З 16.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
Перевіряється: правка не захоплює фрагмент через уже внесену правку (tracked-фрагмент — бар'єр; до 3.1 текст між
ins/del стирався), звичайна заміна через кілька runs, сторінки скану p-NN / p-NNN, узгодження друкованих номерів сторінок.
"""
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pravky_tools as P  # noqa: E402
import pravky_veliki as V  # noqa: E402


def para(*runs):
    return '<w:body><w:p>' + ''.join(f'<w:r><w:t xml:space="preserve">{t}</w:t></w:r>' for t in runs) + '</w:p></w:body>'


def tekst(xml, accept=True):
    x = re.sub(r'<w:del\s.*?</w:del>', '', xml, flags=re.S) if accept else \
        re.sub(r'<w:ins\s.*?</w:ins>', '', xml, flags=re.S).replace('w:delText', 'w:t')
    return ''.join(re.findall(r'<w:t(?:\s[^>]*)?>([^<]*)</w:t>', x))


class TestReplace(unittest.TestCase):
    def test_cherez_kilka_runs(self):
        d = P.Doc(para('Стандарт, з якого ', 'виходила Палата, має дві складові.'))
        self.assertEqual(d.replace('якого виходила Палата', 'якого виходила Дисциплінарна палата', expect=1, para=0), 1)
        self.assertEqual(tekst(d.xml), 'Стандарт, з якого виходила Дисциплінарна палата, має дві складові.')
        self.assertEqual(tekst(d.xml, accept=False), 'Стандарт, з якого виходила Палата, має дві складові.')

    def test_bariier_tracked(self):
        orig = 'Стандарт, з якого виходила Палата, має дві складові. Палата виходила з того.'
        d = P.Doc(para(orig))
        d.replace('складові. Палата', 'складові частини. Дисциплінарна палата', expect=1, para=0)
        # фрагмент, що перетинає внесену правку, не знаходиться — і нічого не стирається
        with self.assertRaises(AssertionError):
            d.replace('має дві складові. Палата виходила', 'X', expect=1, para=0)
        self.assertEqual(tekst(d.xml, accept=False), orig)
        # фрагмент поза правкою — як і раніше
        d.replace('виходила Палата,', 'виходила Дисциплінарна палата,', expect=1, para=0)
        self.assertEqual(tekst(d.xml, accept=False), orig)
        self.assertIn('Дисциплінарна палата, має дві складові частини. Дисциплінарна палата виходила', tekst(d.xml))


class TestStorinky(unittest.TestCase):
    def test_page_png(self):
        with tempfile.TemporaryDirectory() as t:
            cwd = os.getcwd(); os.chdir(t)
            try:
                os.makedirs('pg')
                open('pg/p-007.png', 'w').close()
                self.assertEqual(P.page_png(7), 'pg/p-007.png')
                open('pg/p-08.png', 'w').close()
                self.assertEqual(P.page_png('8'), 'pg/p-08.png')
                with self.assertRaises(SystemExit):
                    P.page_png(9)
            finally:
                os.chdir(cwd)

    def test_uzghodyty(self):
        # скан 90 — дубль друк. 90, далі пропуски 91–95, 97–100; хибні OCR «431», «1», «5»
        nums = [86, 88, 89, 90, 431, 96, 101, 106, 107, 5, 109]
        ok = V._uzghodyty(nums)
        self.assertEqual(ok, [86, 88, 89, 90, None, 96, 101, 106, 107, 108, 109])

    def test_ranges(self):
        self.assertEqual(V._ranges([87, 91, 92, 93, 97]), '87, 91–93, 97')


if __name__ == '__main__':
    unittest.main()
