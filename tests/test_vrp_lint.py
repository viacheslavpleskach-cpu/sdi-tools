"""Офлайн-тести vrp_lint.py: нумерація абзаців і пунктів, ручний розрив рядка, D11–D13 (без мережі й LibreOffice).

Автор: В'ячеслав Плескач. З 19.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
Перевіряється: «абз. N» від 0 (як paras.txt у pravky_tools.py), номер пункту з автонумерації Word, <w:br/> — не подвійний
пробіл, посилання на пункт (D11, зокрема на неіснуючий), дні між датами (D12) і підсумок «Усього» (D13) у таблиці.
"""
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import vrp_lint as VL  # noqa: E402

NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
NUMBERING = (f'<w:numbering {NS}><w:abstractNum w:abstractNumId="7"><w:lvl w:ilvl="0"><w:start w:val="1"/>'
             '<w:numFmt w:val="decimal"/></w:lvl></w:abstractNum><w:num w:numId="3"><w:abstractNumId w:val="7"/></w:num></w:numbering>')


def p(text, num=False):
    ppr = '<w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="3"/></w:numPr></w:pPr>' if num else ''
    return f'<w:p>{ppr}<w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'


def tc(text):
    return f'<w:tc>{p(text)}</w:tc>'


def tr(*cells):
    return '<w:tr>' + ''.join(tc(c) for c in cells) + '</w:tr>'


def docx(body, folder):
    path = os.path.join(folder, 't.docx')
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('word/document.xml', f'<w:document {NS}><w:body>{body}</w:body></w:document>')
        z.writestr('word/numbering.xml', NUMBERING)
    return path


class TestVrpLint(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_numeracia_i_posylannia(self):
        body = (p('ВИСНОВОК') + p('Перший пункт.', True) + p('Другий пункт.', True) +
                p('Як зазначено в пункті 1 цього висновку, а також у пункті 9 цього висновку.', True))
        paras, hits, inq, dch = VL.run(docx(body, self.tmp.name))
        self.assertEqual([x[3] for x in paras], [None, 1, 2, 3])
        d11 = [d for r, _, d in dch if r == 'D11']
        self.assertTrue(any(d.startswith('абз. 3 (п. 3)') and '→ п. 1 (абз. 1)' in d for d in d11), d11)
        self.assertTrue(any('пункт 9, якого в документі немає' in d for d in d11), d11)

    def test_rozryv_riadka_ne_podviinyi_probil(self):
        body = ('<w:p><w:r><w:t xml:space="preserve">надійшла </w:t></w:r><w:r><w:br/><w:t>9 листопада.</w:t></w:r></w:p>' +
                p('надійшла  9 листопада.'))
        paras, hits, inq, dch = VL.run(docx(body, self.tmp.name))
        t16 = [it for k, v in hits.items() if k[0] == 'T16' for it in v]
        self.assertEqual([loc for loc, _, _ in t16], ['абз. 1'], t16)   # лише справжній подвійний пробіл, від 0

    def test_tablytsia_dni_i_pidsumok(self):
        tbl = ('<w:tbl>' + tr('Дата виїзду', 'Тривалість (кількість днів)', 'Дата в’їзду') +
               tr('06.08.2024', '12', '18.08.2024') + tr('14.01.2025', '10', '25.01.2025') +
               tr('Усього:', '23', '') + '</w:tbl>')
        paras, hits, inq, dch = VL.run(docx(p('Таблиця:') + tbl, self.tmp.name))
        d12 = [d for r, _, d in dch if r == 'D12']
        d13 = [d for r, _, d in dch if r == 'D13']
        self.assertEqual(len(d12), 1, d12)          # 14.01 → 25.01 = 11, а не 10
        self.assertIn('рядок 3', d12[0])
        self.assertEqual(len(d13), 1, d13)          # 12 + 10 = 22 ≠ 23
        self.assertIn('сумі рядків вище (22)', d13[0])

    def test_tablytsia_bez_pomylok(self):
        tbl = ('<w:tbl>' + tr('Дата', 'Інтервал (днів)', 'Дата') + tr('16.06.2025', '9', '25.06.2025') +
               tr('Усього', '9', '') + '</w:tbl>')
        paras, hits, inq, dch = VL.run(docx(tbl, self.tmp.name))
        self.assertFalse([d for r, _, d in dch if r in ('D12', 'D13')])


if __name__ == '__main__':
    unittest.main()
