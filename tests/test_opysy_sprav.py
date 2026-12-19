"""Офлайн-тести opysy_sprav.py (скіл «opysy-sudovykh-sprav-suddi»; без мережі й OCR).

Автор: В'ячеслав Плескач. З 19.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
Перевіряється: розбивка тексту зі зносками ЄДРСР, сторінки OCR і ключові факти, межі рішень у r.txt,
пункти проєкту зі справою, прив'язка знахідок vrp_lint.py до файлу й рядка (наскрізно), механічні правки
поза цитатами, копія теки перед fixlint, збирання переліку знахідок (DOCX).
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import opysy_sprav as op  # noqa: E402

try:
    import docx  # noqa: F401
    DOCX = True
except ImportError:  # у GitHub Actions python-docx не встановлено
    DOCX = False


class TestZnosky(unittest.TestCase):
    def test_znak_pered_krapkoiu(self):
        self.assertEqual(op.rozbyty_znosky('Відкрив провадження.{{fn:123}}'),
                         [('t', 'Відкрив провадження'), ('fn', '123'), ('t', '.')])

    def test_bez_rozdilovoho(self):
        self.assertEqual(op.rozbyty_znosky('ухвала{{fn:7}} і рішення'),
                         [('t', 'ухвала'), ('fn', '7'), ('t', ' і рішення')])

    def test_dvi_znosky(self):
        r = op.rozbyty_znosky('А;{{fn:1}} Б,{{fn:2}}')
        self.assertEqual([k for k, _ in r], ['t', 'fn', 't', 't', 'fn', 't'])
        self.assertNotIn(('t', ''), r)


class TestOcr(unittest.TestCase):
    T = ('\n===== a.pdf стор. 1 =====\nДата та час початку розподілу 15.07.2024 09:15 '
         'виключені з розподілу: Іваненко І.І. (відрядження) Судді, які брали участь\n'
         '\n===== a.pdf стор. 2 =====\nЗАЯВА  про розгляд без моєї участі, позов визнаю\n'
         '\n===== b.pdf стор. 1 =====\nдовідка внутрішньо переміщеної особи\n')

    def test_storinky_zlyvaiutsia(self):
        P = op.storinky_ocr(self.T)
        self.assertEqual(sorted(P), [1, 2])
        self.assertIn('внутрішньо переміщеної', P[1])

    def test_fakty(self):
        vydy = {(n, v) for n, v, _ in op.fakty(op.storinky_ocr(self.T))}
        self.assertIn((1, 'РОЗПОДІЛ'), vydy)
        self.assertIn((2, 'ЗАЯВА'), vydy)
        self.assertIn((1, 'ВПО'), vydy)
        rozpodil = [t for n, v, t in op.fakty(op.storinky_ocr(self.T)) if v == 'РОЗПОДІЛ'][0]
        self.assertIn('15.07.2024 09:15', rozpodil)
        self.assertIn('Іваненко', rozpodil)


class TestRishennia(unittest.TestCase):
    R = ('Справа № 184/2274/24 · 17.12.2024 · рішення\nВСТАНОВИВ: позов…\nУХВАЛИВ: стягнути. '
         'Рішення може бути оскаржене.\nСправа № 184/2275/24 · 18.12.2024 · рішення\nІнший текст')

    def test_mezha(self):
        t = op.tekst_rishennia(self.R, '184/2274/24')
        self.assertIn('УХВАЛИВ: стягнути', t)
        self.assertNotIn('Інший текст', t)

    def test_nemaie(self):
        self.assertIsNone(op.tekst_rishennia(self.R, '184/9999/24'))

    def test_insha_mezha(self):
        r = 'Справа 1/1/24 (17.12.2024)\nтекст А\nСправа 2/2/24 (18.12.2024)\nтекст Б'
        t = op.tekst_rishennia(r.replace('Справа 1/1/24 (', 'Справа № 1/1/24 · ('), '1/1/24',
                               mezha=r'Справа \S+ \(\d\d\.\d\d\.\d{4}\)')
        self.assertIn('текст А', t)
        self.assertNotIn('текст Б', t)

    def test_chastyny(self):
        v, r = op.chastyny_rishennia('Вступ В С Т А Н О В И В: факти. У Х В А Л И В: відмовити.', 40)
        self.assertTrue(v.startswith('В С Т А Н О В И В'))
        self.assertTrue(r.startswith('У Х В А Л И В'))


class TestProekt(unittest.TestCase):
    def test_punkty(self):
        txt = ('1. Вступ.\n2. У справі № 184/2274/24 суддя …\n3. Справа № 184/2274/245 — інша.\n'
               '4. Справи 184/1/24, 184/2/24, 184/3/24, 184/4/24, 184/5/24 і 184/2274/24.')
        r = op.punkty_zi_spravoiu(txt, '184/2274/24')
        self.assertEqual([x[0] for x in r], ['2', '4'])
        self.assertEqual(r[1][1], 6)


class TestLint(unittest.TestCase):
    def test_abzats(self):
        self.assertEqual(op.abzats_z_loc('абз. 0'), 0)
        self.assertEqual(op.abzats_z_loc('абз. 12'), 12)
        self.assertIsNone(op.abzats_z_loc('документ'))

    def test_pryviazka_naskrizno(self):
        """Знахідка в другому рядку другого файла має прийти саме на нього (у вбудованому mklint.py — зсув)."""
        with tempfile.TemporaryDirectory() as W:
            os.makedirs(os.path.join(W, 'opys'))
            with open(os.path.join(W, 'opys', '01_a.txt'), 'w', encoding='utf-8') as f:
                f.write('H|Судова справа № 1/1/24\nN|Позов надійшов до суду.{{fn:1}}\n')
            with open(os.path.join(W, 'opys', '02_b.txt'), 'w', encoding='utf-8') as f:
                f.write('H|Судова справа № 2/2/24\n\nN|Суддя прийняв до уваги заяву.\n')
            with contextlib.redirect_stdout(io.StringIO()):
                op.main(['lint', W])
            hits = open(os.path.join(W, 'work', 'lint', 'hits.txt'), encoding='utf-8').read()
            riadky = [l for l in hits.splitlines() if 'прийняв до уваги' in l]
            self.assertTrue(riadky, hits)
            self.assertTrue(all(l.startswith('02_b.txt:3|') for l in riadky), riadky)


class TestFixlint(unittest.TestCase):
    def test_poza_tsytatamy(self):
        r = op.vypravyty_riadok('N|Суддя прийняв до уваги «прийняв до уваги» в справі.')
        self.assertEqual(r, 'N|Суддя взяв до уваги «прийняв до уваги» у справі.')

    def test_z_iz(self):
        self.assertEqual(op.fix_z('позов з заявою'), 'позов із заявою')
        self.assertEqual(op.fix_z('разом з сином'), 'разом із сином')
        self.assertEqual(op.fix_z('мати з дитиною'), 'мати з дитиною')

    def test_kopiia(self):
        with tempfile.TemporaryDirectory() as W:
            os.makedirs(os.path.join(W, 'opys'))
            os.makedirs(os.path.join(W, 'work'))
            with open(os.path.join(W, 'opys', '01_a.txt'), 'w', encoding='utf-8') as f:
                f.write('N|Тоді вже о 08:46 справу розподілено.')
            with contextlib.redirect_stdout(io.StringIO()):
                op.main(['fixlint', W])
            self.assertEqual(open(os.path.join(W, 'opys', '01_a.txt'), encoding='utf-8').read(),
                             'N|Тоді уже об 08:46 справу розподілено.')
            kopii = [d for d in os.listdir(os.path.join(W, 'work')) if d.startswith('opys_kopiia_')]
            self.assertEqual(len(kopii), 1)
            self.assertIn('вже о', open(os.path.join(W, 'work', kopii[0], '01_a.txt'), encoding='utf-8').read())


@unittest.skipUnless(DOCX, 'немає python-docx')
class TestZnakhidky(unittest.TestCase):
    def test_docx(self):
        import docx
        with tempfile.TemporaryDirectory() as W:
            vkh = os.path.join(W, 'z.txt')
            with open(vkh, 'w', encoding='utf-8') as f:
                f.write('T|Іваненко – перелік\n# коментар\nH|1. Джерела\nP|Перше.\nP|Друге.\n'
                        'H|5. Знахідки за справами\nR|1/1/24|Факт А.\nR|2/2/24|Факт Б.\n')
            out = os.path.join(W, 'z.docx')
            with contextlib.redirect_stdout(io.StringIO()):
                op.main(['znakhidky', vkh, out])
            d = docx.Document(out)
            self.assertEqual(d.core_properties.author, "В'ячеслав Плескач")
            self.assertEqual(d.core_properties.title, 'Іваненко – перелік')
            self.assertIn('2.\tДруге.', [p.text for p in d.paragraphs])
            self.assertEqual(len(d.tables), 1)
            self.assertEqual([c.text for c in d.tables[0].rows[2].cells], ['2', '2/2/24', 'Факт Б.'])

    def test_nevidomyi_riadok(self):
        with tempfile.TemporaryDirectory() as W:
            vkh = os.path.join(W, 'z.txt')
            with open(vkh, 'w', encoding='utf-8') as f:
                f.write('X|щось\n')
            with self.assertRaises(SystemExit):
                op.main(['znakhidky', vkh, os.path.join(W, 'z.docx')])


if __name__ == '__main__':
    unittest.main()
