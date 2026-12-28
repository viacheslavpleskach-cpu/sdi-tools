"""Офлайн-тести posylannia_zsuv.py: посилання на пункти документа після вставлення чи вилучення пункту (без мережі й LibreOffice).

Автор: В'ячеслав Плескач. З 28.12.2026 (реєстр пропозицій СДІ, № 558). Приклади вигадані.
Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import posylannia_zsuv as Z  # noqa: E402

NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
NUMBERING = (f'<w:numbering {NS}><w:abstractNum w:abstractNumId="7"><w:lvl w:ilvl="0"><w:start w:val="1"/>'
             '<w:numFmt w:val="decimal"/></w:lvl></w:abstractNum><w:num w:numId="3"><w:abstractNumId w:val="7"/></w:num></w:numbering>')
NUM = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="3"/></w:numPr>'
A = 'w:id="1" w:author="Т" w:date="2026-12-28T10:00:00Z"'


def r(t):
    return f'<w:r><w:t xml:space="preserve">{t}</w:t></w:r>'


def ins(t):
    return f'<w:ins {A}>{r(t)}</w:ins>'


def dl(t):
    return f'<w:del {A}><w:r><w:delText xml:space="preserve">{t}</w:delText></w:r></w:del>'


def pole(zakladka, rezultat):
    return ('<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> REF ' + zakladka +
            r' \n \h </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>' + rezultat +
            '<w:r><w:fldChar w:fldCharType="end"/></w:r>')


def zakl(nazva):
    return f'<w:bookmarkStart w:id="9" w:name="{nazva}"/><w:bookmarkEnd w:id="9"/>'


def p(vmist, num=True, znak=''):
    """znak: 'ins' чи 'del' — вставлений або вилучений знак абзацу."""
    rpr = f'<w:rPr><w:{znak} {A}/></w:rPr>' if znak else ''
    return f'<w:p><w:pPr>{NUM if num else ""}{rpr}</w:pPr>{vmist if vmist.startswith("<") else r(vmist)}</w:p>'


PERSHYI = 'Перший пункт про надходження скарги до ради.'
DRUHYI = 'Другий пункт про перелік судових справ судді.'
TRETII = 'Третій пункт про строки розгляду цих справ.'


class TestZsuv(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.n = 0

    def tearDown(self):
        self.tmp.cleanup()

    def docx(self, *abzatsy, vynoska=None):
        self.n += 1
        path = os.path.join(self.tmp.name, f'{self.n}.docx')
        with zipfile.ZipFile(path, 'w') as z:
            z.writestr('word/document.xml', f'<w:document {NS}><w:body>{"".join(abzatsy)}</w:body></w:document>')
            z.writestr('word/numbering.xml', NUMBERING)
            if vynoska:
                z.writestr('word/footnotes.xml', f'<w:footnotes {NS}><w:footnote w:id="2">{vynoska}</w:footnote></w:footnotes>')
        return path

    def res(self, *abzatsy, **kw):
        return Z.perevirka([self.docx(*abzatsy, **kw)])

    NOVYI = p(ins('Новий пункт про запити.'), znak='ins')

    def test_vstavleno_punkt_nomer_staryi(self):
        x = self.res(p(PERSHYI), self.NOVYI, p(DRUHYI), p('У справах, перелічених у\u00a0пункті 2 цього рішення, строк порушено.'))
        self.assertEqual([(z['fraza'], z['maie']) for z in x['zminyty']], [('пункті 2 цього рішення', '3')])
        self.assertEqual((x['novi_punkty'], x['zviryty'], x['pravylni']), ([2], [], 0))
        self.assertIn('Другий', x['zminyty'][0]['kudy'][3])

    def test_uzhe_onovleno(self):
        x = self.res(p(PERSHYI), self.NOVYI, p(DRUHYI), p(r('Див. пункт ') + dl('2') + ins('3') + r(' цього рішення.')))
        self.assertEqual((x['zminyty'], x['zviryty'], x['pravylni'], x['onovleni']), ([], [], 1, 1))

    def test_onovleno_ne_na_toi(self):
        x = self.res(p(PERSHYI), self.NOVYI, p(DRUHYI), p(r('Див. пункт ') + dl('2') + ins('4') + r(' цього рішення.')))
        self.assertEqual([z['maie'] for z in x['zviryty']], ['3'])

    def test_posylannia_do_vstavky_ne_zminiuietsia(self):
        x = self.res(p(PERSHYI), self.NOVYI, p('Див. пункт 1 цього висновку.'))
        self.assertEqual((x['zminyty'], x['zviryty'], x['pravylni'], x['onovleni']), ([], [], 1, 0))

    def test_perelik_i_diapazon(self):
        x = self.res(self.NOVYI, p(PERSHYI), p(DRUHYI), p(TRETII), p('Четвертий.'), p('П’ятий.'),
                     p('Справи з пунктів 1–3, 5 цього рішення.'))
        self.assertEqual(x['zminyty'][0]['maie'], '2–4, 6')

    def test_novyi_punkt_u_diapazoni(self):
        x = self.res(p(PERSHYI), self.NOVYI, p(DRUHYI), p(TRETII), p(r('Див. пункти 1–') + dl('3') + ins('4') + r(' цього рішення.')))
        self.assertEqual(x['zminyty'], [])
        self.assertIn('діапазон охоплював 3', x['zviryty'][0]['prychyna'])
        self.assertIn('нові в ньому: 2', x['zviryty'][0]['prychyna'])

    def test_vylucheno_punkt(self):
        x = self.res(p(PERSHYI), p(dl(DRUHYI), znak='del'), p(TRETII), p('Див. пункт 2 цього рішення і пункт 3 цього рішення.'))
        self.assertEqual(x['vylucheni_punkty'], [2])
        self.assertIn('пункт 2', x['zviryty'][0]['prychyna'])
        self.assertEqual([(z['fraza'], z['maie']) for z in x['zminyty']], [('пункт 3 цього рішення', '2')])

    def test_enter_u_kintsi_punktu(self):
        """Word: новий абзац після Enter у кінці пункту — знак вставлено у старого абзацу, а новий текст має старий знак."""
        x = self.res(p(PERSHYI, znak='ins'), p(ins('Новий пункт.')), p(DRUHYI), p('Див. пункти 1 та 2 цього рішення.'))
        self.assertEqual(x['novi_punkty'], [2])
        self.assertEqual(x['zminyty'][0]['maie'], '1, 3')

    def test_norma_ne_posylannia(self):
        x = self.res(self.NOVYI, p(PERSHYI), p('Відповідно до пункту 1 Правил та пункту 1 частини першої статті 106 Закону, підпункт 1 цього рішення.'))
        self.assertEqual((x['zminyty'], x['zviryty'], x['novi'], x['pravylni']), ([], [], [], 0))

    def test_tsytata_v_lapkakh_ne_vymahaie_zminy(self):
        x = self.res(self.NOVYI, p(PERSHYI), p('Суд зазначив: «перелік – у пункті 1 цього рішення».'))
        self.assertEqual(x['zminyty'], [])
        self.assertIn('в лапках', x['zviryty'][0]['prychyna'])

    def test_vynoska(self):
        x = self.res(self.NOVYI, p(PERSHYI), vynoska=p('Див. п. 1 цього рішення.', num=False))
        self.assertEqual((x['zminyty'][0]['de'], x['zminyty'][0]['maie']), ('виноска', '2'))

    def test_nove_posylannia(self):
        x = self.res(p(PERSHYI), p(ins('Нове: пункт 1 цього рішення, пункт 77 цього рішення.'), znak='ins'))
        self.assertEqual([z['fraza'] for z in x['novi']], ['пункт 1 цього рішення'])
        self.assertIn('77', x['zviryty'][0]['prychyna'])

    def test_pidpunkt_ne_perevireno(self):
        x = self.res(self.NOVYI, p(PERSHYI), p('Див. пункт 5.2 цього рішення.'))
        self.assertIn('підпунктом', x['zviryty'][0]['prychyna'])

    # ---- поля Word (REF)
    def test_pole_onovyt_word(self):
        x = self.res(self.NOVYI, p(zakl('_Ref1') + r(PERSHYI)), p(r('Див. пункт ') + pole('_Ref1', r('1')) + r(' цього рішення.')))
        self.assertEqual([z['maie'] for z in x['polia']], ['2'])
        self.assertEqual((x['zminyty'], x['zviryty']), ([], []))

    def test_pole_onovleno_useredyni(self):
        x = self.res(self.NOVYI, p(zakl('_Ref1') + r(PERSHYI)),
                     p(r('Див. пункт ') + pole('_Ref1', dl('1') + ins('2')) + r(' цього рішення.')))
        self.assertEqual((x['zminyty'], x['polia'], x['zviryty'], x['pravylni']), ([], [], [], 1))

    def test_zlamani_polia_diapazonu(self):
        """Увесь діапазон набрано в першому полі, друге порожнє: на вигляд правильно, після F9 — «23» замість «2–3» (випадок 28.12.2026)."""
        x = self.res(self.NOVYI, p(zakl('_Ref1') + r(PERSHYI)), p(zakl('_Ref2') + r(DRUHYI)),
                     p(r('Див. пункти ') + pole('_Ref1', dl('1') + dl('–') + ins('2–3')) + pole('_Ref2', dl('2')) + r(' цього рішення.')))
        self.assertEqual(len([z for z in x['zviryty'] if 'F9' in z['prychyna']]), 2)

    def test_zakladka_na_inshomu_punkti(self):
        x = self.res(self.NOVYI, p(PERSHYI), p(zakl('_Ref1') + r(DRUHYI)),
                     p(r('Див. пункт ') + pole('_Ref1', r('1')) + r(' цього рішення.')))
        self.assertIn('до іншого пункту', x['zviryty'][0]['prychyna'])

    def test_zakladky_nemaie(self):
        x = self.res(self.NOVYI, p(PERSHYI), p(r('Див. пункт ') + pole('_Ref1', dl('1') + ins('2')) + r(' цього рішення.')))
        self.assertIn('закладки _Ref1', x['zviryty'][0]['prychyna'])

    # ---- два файли
    def test_dva_faily(self):
        do = self.docx(p(PERSHYI), p(DRUHYI), p('У справах, перелічених у пункті 2 цього рішення, строк порушено.'))
        pislia = self.docx(p(PERSHYI), p('Зовсім інший текст: надіслано запити.'), p(DRUHYI + ' Дописано речення про апеляцію.'),
                           p('У справах, перелічених у пункті 2 цього рішення, строк порушено.'))
        x = Z.perevirka([do, pislia])
        self.assertEqual((x['novi_punkty'], [z['maie'] for z in x['zminyty']]), ([2], ['3']))

    def test_dva_odnakovi(self):
        f = self.docx(p(PERSHYI), p('Див. пункт 1 цього рішення.'))
        x = Z.perevirka([f, f])
        self.assertEqual((x['pravylni'], x['zminyty'], x['zviryty'], x['novi_punkty']), (1, [], [], []))

    # ---- коди виходу
    def kod(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()) as e:
            k = Z.main(list(argv))
        return k, o.getvalue() + e.getvalue()

    def test_kody(self):
        zsuv = self.docx(self.NOVYI, p(PERSHYI), p('Див. пункт 1 цього рішення.'))
        self.assertEqual(self.kod(zsuv)[0], 1)
        self.assertEqual(self.kod(self.docx(self.NOVYI, p(PERSHYI)))[0], 0)
        k, t = self.kod(self.docx(p(PERSHYI)))
        self.assertEqual(k, 2)
        self.assertIn('немає правок', t)
        self.assertEqual(self.kod(self.docx(p(ins('А'), num=False)))[0], 2)          # немає автонумерації
        self.assertEqual(self.kod(os.path.join(self.tmp.name, 'nemaie.docx'))[0], 2)
        self.assertEqual(self.kod('a.pdf')[0], 2)
        bytyi = os.path.join(self.tmp.name, 'b.docx')
        with open(bytyi, 'w') as f:
            f.write('не zip')
        self.assertEqual(self.kod(bytyi)[0], 2)


if __name__ == '__main__':
    unittest.main()
