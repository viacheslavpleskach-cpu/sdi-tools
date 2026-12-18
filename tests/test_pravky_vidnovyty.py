"""Офлайн-тести pravky_vidnovyty.py (без OCR, DOCX-файлів і мережі).

Автор: В'ячеслав Плескач. З 18.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
Перевіряється: нормалізація токенів (апостроф, тире, лапки), відбір суттєвих розбіжностей (шум OCR і олівця
не показується, вставка голосу палати — показується), прийняття правок у XML.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pravky_vidnovyty as V  # noqa: E402


class TestNorm(unittest.TestCase):
    def test_tokeny(self):
        self.assertEqual(V.tokens("зв'язку — «Так»"), V.tokens("зв’язку – \"так\""))


class TestSuttieva(unittest.TestCase):
    def s(self, a, b, conf=95):
        A, B = V.tokens(a), V.tokens(b)
        return V.suttieva(A, B, [conf] * len(B), usi=False)

    def test_vstavka_holosu_palaty(self):
        self.assertTrue(self.s('', 'Третя Дисциплінарна палата Вищої ради правосуддя вважає, що'))

    def test_shum_ocr(self):
        self.assertFalse(self.s('№', 'ле'))
        self.assertFalse(self.s('задоволенні', 'задохмі ]'))
        self.assertFalse(self.s('', ', ; / й', conf=40))

    def test_lyshe_rozdilovi(self):
        self.assertFalse(self.s('', ', ,'))

    def test_zamina_tekstu(self):
        self.assertTrue(self.s('необхідно врахувати', 'Третя Дисциплінарна палата Вищої ради правосуддя враховує'))

    def test_vyluchennia(self):
        self.assertTrue(self.s('Олександр САСЕВИЧ Олег КАНДЗЮБА', ''))
        self.assertFalse(self.s('і', ''))


class TestPryiniaty(unittest.TestCase):
    def test_xml(self):
        x = ('<w:p><w:r><w:t>A</w:t></w:r><w:del w:id="1" w:author="x"><w:r><w:delText>B</w:delText></w:r></w:del>'
             '<w:ins w:id="2" w:author="x"><w:r><w:t>C</w:t></w:r></w:ins>'
             '<w:r><w:rPr><w:b/><w:rPrChange w:id="3" w:author="x"><w:rPr/></w:rPrChange></w:rPr><w:t>D</w:t></w:r></w:p>')
        y = V.pryiniaty_xml(x)
        self.assertNotIn('delText', y); self.assertNotIn('w:ins', y); self.assertNotIn('rPrChange', y)
        self.assertIn('<w:t>C</w:t>', y); self.assertIn('<w:b/>', y)


if __name__ == '__main__':
    unittest.main()
