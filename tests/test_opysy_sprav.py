"""Офлайн-тести opysy_sprav.py (скіл «opysy-sudovykh-sprav-suddi»; без мережі й OCR).

Автор: В'ячеслав Плескач. З 19.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
Перевіряється: розбивка тексту зі зносками ЄДРСР, сторінки OCR і ключові факти, межі рішень у r.txt,
пункти проєкту зі справою, прив'язка знахідок vrp_lint.py до файлу й рядка (наскрізно), механічні правки
поза цитатами, копія теки перед fixlint, збирання переліку знахідок (DOCX).
"""
import contextlib
import io
import json
import os
import subprocess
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


class TestOcrFaily(unittest.TestCase):
    """№ 291: сторінка входу Google замість PDF давала «ok» і порожній ocr.txt. Мережа, pdftoppm і tesseract — підставні."""
    PDF, HTML = b'%PDF-1.4 zrazok', b'<!doctype html><html><title>Google Drive</title>' + b'x' * 3000

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.W = self.tmp.name
        self.vmist, self.tekst, self.vyklyky = {}, 'Текст сторінки протоколу судового засідання у справі', []
        self.run_, op.subprocess.run = op.subprocess.run, self.pidstavnyi
        self.pidh, op.oc.pidhotuvaty = op.oc.pidhotuvaty, lambda bez=False: (True, '')   # № 491: Indra — підставна
        self.indra_, op.oc.indra = op.oc.indra, self.pidstavna_indra
        self.indra_ie, self.indra_tekst = True, None

    def pidstavna_indra(self, storinky, iadra=1):
        if not self.indra_ie:
            return list(storinky)
        for pg in storinky:
            if not os.path.exists(op.oc.indra_kesh(pg)):
                self.vyklyky.append('indra')
                t = self.tekst if self.indra_tekst is None else self.indra_tekst
                with open(op.oc.indra_kesh(pg), 'w', encoding='utf-8') as f:
                    json.dump({'riadky': [{'t': t, 'c': .99, 'r': None}] if t.strip() else [], 'povorot': 0}, f)
        return []

    def tearDown(self):
        op.oc.pidhotuvaty, op.oc.indra = self.pidh, self.indra_
        op.subprocess.run = self.run_
        self.tmp.cleanup()

    def pidstavnyi(self, cmd, **_):
        kod, vyvid = 0, ''
        self.vyklyky.append(cmd[0])
        if cmd[0] == 'curl':
            fid = cmd[-1].split('id=')[1].split('&')[0]
            with open(cmd[cmd.index('-o') + 1], 'wb') as f:
                f.write(self.vmist[fid])
        elif cmd[0] == 'pdftoppm':
            for n in (1, 2):
                open(f'{cmd[-1]}-{n}.png', 'w').close()
        else:
            vyvid = self.tekst
        return op.subprocess.CompletedProcess(cmd, kod, vyvid, '')

    def ocr(self, faily):
        os.makedirs(os.path.join(self.W, 'all'), exist_ok=True)
        with open(os.path.join(self.W, 'all', 'map.json'), 'w', encoding='utf-8') as f:
            op.json.dump({'rows': [[1, '1/2/24']], 'files': {'1/2/24': faily}}, f)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            kod = op.main(['ocr', self.W])
        with contextlib.suppress(FileNotFoundError):
            with open(os.path.join(self.W, 'all', 'cases', '1_2_24', 'ocr.txt'), encoding='utf-8') as f:
                return kod, buf.getvalue(), f.read()
        return kod, buf.getvalue(), ''

    def test_storinka_vkhodu_ne_pdf(self):
        self.vmist['a'] = self.HTML
        kod, vyvid, _ = self.ocr([['m.pdf', 'a', 1]])
        self.assertEqual(kod, 1)
        self.assertIn('вебсторінка', vyvid)
        self.assertFalse(os.path.exists(os.path.join(self.W, 'all', 'cases', '1_2_24', 'DONE')))
        self.vmist['a'] = self.PDF  # доступ відкрито — та сама команда доробляє
        kod, vyvid, tekst = self.ocr([['m.pdf', 'a', 1]])
        self.assertEqual((kod, tekst.count('=====')), (0, 4))

    def test_porozhnii_done_z_10(self):
        d = os.path.join(self.W, 'all', 'cases', '1_2_24')
        os.makedirs(d)
        for n, v in (('DONE', b'ok'), ('ocr.txt', b''), ('m.pdf', self.HTML)):
            with open(os.path.join(d, n), 'wb') as f:
                f.write(v)
        self.vmist['a'] = self.PDF
        kod, vyvid, tekst = self.ocr([['m.pdf', 'a', 1]])
        self.assertEqual(kod, 0)
        self.assertIn('протоколу', tekst)

    def test_prodovzhennia_i_skip(self):
        self.vmist['a'] = self.PDF
        self.ocr([['m.pdf', 'a', 1]])
        d = os.path.join(self.W, 'all', 'cases', '1_2_24')
        os.remove(os.path.join(d, 'DONE'))
        self.vyklyky.clear()
        kod, _, tekst = self.ocr([['m.pdf', 'a', 1]])
        self.assertEqual((kod, self.vyklyky, tekst.count('=====')), (0, [], 4))
        self.assertIn('skip', self.ocr([['m.pdf', 'a', 1]])[1])

    def sumnivni(self):
        with open(os.path.join(self.W, 'all', 'cases', '1_2_24', 'sumnivni.md'), encoding='utf-8') as f:
            return f.read()

    def test_dva_chytannia(self):
        """№ 491: основний текст — Indra, розбіжність у даті — у переліку, а не мовчки."""
        self.vmist['a'] = self.PDF
        self.tekst, self.indra_tekst = 'Засідання 15.07.2026 у справі відкладено', 'Засідання 13.07.2026 у справі відкладено'
        kod, vyvid, tekst = self.ocr([['m.pdf', 'a', 1]])
        self.assertEqual(kod, 0)
        self.assertIn('перевірити місць — 2', vyvid)
        self.assertIn('13.07.2026', tekst)
        self.assertNotIn('15.07.2026', tekst)
        self.assertIn('| число | 13.07.2026 | 15.07.2026 |', self.sumnivni())

    def test_bez_indra_potim_dochytuie(self):
        """Indra недоступна — текст Tesseract і «uvaha»; коли з'явилася, та сама команда дочитує."""
        self.vmist['a'], self.indra_ie = self.PDF, False
        op.oc.pidhotuvaty = lambda bez=False: (False, 'моделі Indra не завантажено')
        kod, vyvid, tekst = self.ocr([['m.pdf', 'a', 1]])
        self.assertEqual((kod, 'uvaha' in vyvid, 'протоколу' in tekst), (0, True, True))
        self.assertIn('лише Tesseract', self.sumnivni())
        self.assertIn('uvaha', self.ocr([['m.pdf', 'a', 1]])[1])
        op.oc.pidhotuvaty, self.indra_ie = (lambda bez=False: (True, '')), True
        vyvid = self.ocr([['m.pdf', 'a', 1]])[1]
        self.assertIn('1/2/24 ok', vyvid)
        self.assertNotIn('лише Tesseract', self.sumnivni())

    def test_malo_tekstu(self):
        self.vmist['a'], self.tekst = self.PDF, ' '
        for _ in range(2):  # попередження не зникає під час повторного запуску
            kod, vyvid, _t = self.ocr([['m.pdf', 'a', 1]])
            self.assertEqual(kod, 0)
            self.assertIn('тексту мало', vyvid)

    def test_odnakovi_nazvy(self):
        self.vmist.update(a=self.PDF, b=self.PDF + b' 2')
        self.assertEqual(self.ocr([['m.pdf', 'a', 1], ['m.pdf', 'b', 1]])[2].count('====='), 8)
        self.assertEqual(self.vyklyky.count('curl'), 2)  # у 1.0 другий файл не завантажувався — читався перший двічі

    def test_bez_failiv(self):
        kod, vyvid, _ = self.ocr([])
        self.assertEqual(kod, 0)
        self.assertIn('немає файлів справи', vyvid)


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

    def test_tsytaty(self):
        """24.12.2026 (повний аудит, № 7): вкладені лапки і абзаци Q| — дослівні цитати."""
        ts = '«Суд, посилаючись на «Правила», зазначив, що в справі, в якій строк вже сплив, зокрема, об 08:30»'
        self.assertEqual(op.vypravyty_riadok('N|Зазначено: ' + ts + ' в справі.'), 'N|Зазначено: ' + ts + ' у справі.')
        q = 'Q|Суддя прийняв до уваги, що в справі, в якій строк вже сплив, об 08:30'
        self.assertEqual(op.vypravyty_riadok(q), q)
        self.assertEqual(op.vypravyty_riadok('N|в справі «незакрита в справі'), 'N|у справі «незакрита в справі')

    def test_tsili_slova(self):
        for r in ('Суд присвоїв справі № 1/1/24 номер.', 'Суддя надав справі пріоритет.', 'Суд навів справі оцінку.'):
            self.assertEqual(op.vypravyty_riadok('N|' + r), 'N|' + r)

    def test_chynnyi_zvid(self):
        """Звід 3.1, 3.4, 4.1: «об» лише перед 11; «, у якій»; «зокрема» і «вже» — без автозамін."""
        for bulo, stalo in (('Засідання об 08:30, об 01:15, о 11:05, о 18:10.', 'Засідання о 08:30, о 01:15, об 11:05, о 18:10.'),
                            ('Заяву, в якій суддя діяв.', 'Заяву, у якій суддя діяв.'), ('Заяву, у якій суддя діяв.', None),
                            ('До заяви додано, зокрема, довідку.', None), ('Відповідач вже звертався.', None)):
            self.assertEqual(op.vypravyty_riadok('N|' + bulo), 'N|' + (stalo or bulo))

    def test_rezultat_bez_zauvazhen_lintera(self):
        """Текст після fixlint не має порушувати правил, які fixlint сам і застосовує."""
        import vrp_lint
        t = op.vypravyty_riadok('N|Засідання об 08:30 і о 11:05. Суддя прийняв до уваги заяву в справі № 1/1/24.')
        with tempfile.TemporaryDirectory() as W:
            f, j = os.path.join(W, 't.txt'), os.path.join(W, 'l.json')
            with open(f, 'w', encoding='utf-8') as o:
                o.write(t[2:] + '\n')
            with contextlib.redirect_stdout(io.StringIO()):
                subprocess.run([sys.executable, '-I', vrp_lint.__file__, f, '--out', os.path.join(W, 'l.md'), '--json', j], check=True, stdout=subprocess.DEVNULL)
            ids = {h['id'] for h in json.load(open(j, encoding='utf-8'))['hits']}
        self.assertFalse(ids & {'M14', 'M01', 'L052', 'P09'}, ids)

    def test_z_iz(self):
        self.assertEqual(op.fix_z('позов з заявою'), 'позов із заявою')
        self.assertEqual(op.fix_z('разом з сином'), 'разом із сином')
        self.assertEqual(op.fix_z('мати з дитиною'), 'мати з дитиною')

    def test_kopiia(self):
        with tempfile.TemporaryDirectory() as W:
            os.makedirs(os.path.join(W, 'opys'))
            os.makedirs(os.path.join(W, 'work'))
            with open(os.path.join(W, 'opys', '01_a.txt'), 'w', encoding='utf-8') as f:
                f.write('N|Тоді вже об 08:46 справу розподілено.')
            with contextlib.redirect_stdout(io.StringIO()):
                op.main(['fixlint', W])
            self.assertEqual(open(os.path.join(W, 'opys', '01_a.txt'), encoding='utf-8').read(),
                             'N|Тоді вже о 08:46 справу розподілено.')
            kopii = [d for d in os.listdir(os.path.join(W, 'work')) if d.startswith('opys_kopiia_')]
            self.assertEqual(len(kopii), 1)
            self.assertIn('вже об', open(os.path.join(W, 'work', kopii[0], '01_a.txt'), encoding='utf-8').read())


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
