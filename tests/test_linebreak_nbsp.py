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
HAS_LXML = 'lxml' in sys.modules and hasattr(sys.modules['lxml'], '__file__')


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

    def test_podviinyi_nomer(self):
        # № 561: «№№» у кінці рядка окремо від номерів — такий самий розрив, як «№»
        for znak in ('№', '№№'):
            br = lb.bad_breaks([f'орган опіки не залучали у справах {znak}', '303/5680/24, 303/5131/24 та 303/4192/24'])
            self.assertEqual([b[0] for b in br], [f'4: «{znak}» у кінці рядка'])
        self.assertEqual(lb.bad_breaks(['у справах №№ 303/5680/24,', '303/5131/24 та 303/4192/24']), [])

    def test_ziednuvach_lyshe_v_renderi(self):
        import tempfile
        import zipfile
        with tempfile.TemporaryDirectory() as d:
            src, dst = os.path.join(d, 'a.docx'), os.path.join(d, 'b.docx')
            with zipfile.ZipFile(src, 'w') as z:
                z.writestr('word/document.xml', '<w:t>у справах №№ 1/24, 2/24 та 3/24, № 4/24</w:t>')
            lb.accepted_copy(src, dst)
            with zipfile.ZipFile(src) as z, zipfile.ZipFile(dst) as r:
                self.assertNotIn('\u2060', z.read('word/document.xml').decode())
                self.assertEqual(r.read('word/document.xml').decode(),
                                 '<w:t>у справах №\u2060№ 1/24, 2/24 та 3/24, № 4/24</w:t>')

    def test_kliuch_ne_peretynaie_mezhu(self):
        # «засідання відкрите і» + «Ваші слова» у двох різних клітинках не утворюють входження ключа
        lines = ['засідання відкрите і', None, 'Ваші слова', None, 'засідання відкрите і', 'Ваші слова тощо', None]
        br = lb.bad_breaks(lines)
        self.assertEqual(len(br), 1)
        self.assertEqual(br[0][3], 0)
        # а той самий фрагмент усередині іншої клітинки — входження (номер 1)
        lines = ['засідання відкрите і Ваші слова', None, 'засідання відкрите і', 'Ваші слова тощо', None]
        self.assertEqual(lb.bad_breaks(lines)[0][3], 1)


@unittest.skipUnless(HAS_LXML, 'потрібен lxml')
class Vkhodzhennia(unittest.TestCase):
    """19.12.2026: нерозривний пробіл — лише у визначеному входженні фрази, не в першому-ліпшому."""

    def test_ne_staviaty_v_inshomu_vkhodzhenni(self):
        import tempfile, zipfile
        ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
        par = lambda s: f'<w:p><w:r><w:t xml:space="preserve">{s}</w:t></w:r></w:p>'
        body = par('Закону «Про судоустрій і статус суддів» перший.') + \
            par('Закону «Про судоустрій і\u00a0статус суддів» другий.') + par('Закону «Про судоустрій і статус суддів» третій.')
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'a.docx')
            with zipfile.ZipFile(f, 'w') as z:
                z.writestr('word/document.xml', f'<w:document {ns}><w:body>{body}</w:body></w:document>')
            n, log = lb.apply(f, f, [('1: однолітерне слово в кінці рядка', 'Про судоустрій і', 'статус суддів»', 1)], always=False)
            x = zipfile.ZipFile(f).read('word/document.xml').decode()
        self.assertEqual(n, 0)
        self.assertEqual(x.count('і\u00a0статус'), 1)
        self.assertTrue(any('не виправлено' in w for w, _ in log), log)



@unittest.skipUnless(HAS_LXML, 'потрібен lxml')
class Zhurnal(unittest.TestCase):
    """20.12.2026: кожна заміна — у журнал змін без рецензування (формат pravky_tools.py), і check його приймає."""

    def test_zapysy_zhurnalu(self):
        import json, tempfile, zipfile
        ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
        par = lambda s: f'<w:p><w:r><w:t xml:space="preserve">{s}</w:t></w:r></w:p>'
        body = par('Перший абзац без змін.') + par('Суд дослідив матеріали і  встановив обставини, а. с. 12.')
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'a.docx')
            with zipfile.ZipFile(f, 'w') as z:
                z.writestr('word/document.xml', f'<w:document {ns}><w:body>{body}</w:body></w:document>')
            zh = []
            n, log = lb.apply(f, f, [('1: однолітерне слово в кінці рядка', 'матеріали і', 'встановив обставини', 0)], always=True, zhurnal=zh)
            x = zipfile.ZipFile(f).read('word/document.xml').decode()
            shliakh = os.path.join(d, 'zhurnal_bez_reviziy.json')
            lb.dopysaty_zhurnal(shliakh, zh)
            dani = json.load(open(shliakh, encoding='utf-8'))
        self.assertEqual(n, 2)
        self.assertIn('і\u00a0встановив', x)
        self.assertIn('а. с.\u00a012', x)
        self.assertEqual(sorted((z['abz'], z['typ']) for z in dani['zminy']),
                         [(1, 'nbsp'), (1, 'nbsp'), (1, 'podviinyi_probil')])


if __name__ == '__main__':
    unittest.main()
