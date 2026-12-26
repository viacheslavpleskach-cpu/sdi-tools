"""Офлайн-тести ocr_spilne.py (без мережі, Indra й Tesseract; ПІБ і номери вигадані).

Автор: В'ячеслав Плескач. З 26.12.2026 (реєстр пропозицій, № 491). Запуск: python3 -I -m unittest discover -s tests
Перевіряється: літери-двійники (і що римські числа, адреси та іншомовні назви не псуються), перелік сумнівних місць,
вибір тексту сторінки, встановлення з повтором після ліміту сайту, перехід на Tesseract без мовчазної втрати якості.
"""
import contextlib
import hashlib
import io
import json
import os
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ocr_spilne as oc  # noqa: E402


def storinka(*riadky):
    return {'riadky': [{'t': t, 'c': c, 'r': [0, 40 * i, 600, 40 * i + 30]} for i, (t, c) in enumerate(riadky)], 'povorot': 0}


def vydy(misca):
    return [(m['vyd'], m['indra'], m['tess']) for m in misca]


class TestAbetka(unittest.TestCase):
    def test_dviinyky_v_ukrainskomu_slovi(self):
        r = oc.vypravyty_abetku('Скарга Mиколаївни O.A. щодо судді Bигадька C.B.')
        self.assertFalse([c for c in r if c.isascii() and c.isalpha()], r)

    def test_inshomovne_y_rymske_ne_zminiuietsia(self):
        for t in ('ноутбук Lenovo s/n CBG4117, MacBook Pro', 'Закон України № 2262-XII, розділ V', 'пункт 1 розділу XX Конституції',
                  'web: http://pc.ki.court.gov.ua, e-mail: inbox@pc.ki.court.gov.ua', 'the case of Koval v. Ukraine, no. 1/02'):
            self.assertEqual(oc.vypravyty_abetku(t), t)

    def test_zmishane_rymske_i_nazva(self):
        self.assertEqual(oc.vypravyty_abetku('розділ VIІ'), 'розділ VII')
        self.assertEqual(oc.vypravyty_abetku('телефон іPhone'), 'телефон iPhone')


class TestSumnivni(unittest.TestCase):
    def test_zbih_bez_mists(self):
        t = 'Ухвала від 13.07.2026 у справі № 757/99999/25-к, суддя Вигадько С.В.'
        self.assertEqual(oc.sumnivni(storinka((t, .99)), t), [])

    def test_rukopys_i_shtamp(self):
        m = oc.sumnivni(storinka(('Вхідний № 1232/2/6-25', .68), ('Пояснення судді', .99)), 'Пояснення судді')
        self.assertEqual(vydy(m), [('рукопис або штамп', 'Вхідний № 1232/2/6-25', '')])

    def test_data_nomer_initsialy_prizvyshche(self):
        m = oc.sumnivni(storinka(('Дата: 13.07.2026, рішення № 1373/3дп/15-21', .99), ('Вигадько С.С. проживає в м. Киева', .99)),
                        'Дата: 15.07.2026, рішення № 1373/Здп/15-21\nВигадько Є.С. проживає в м. Києва')
        self.assertEqual(vydy(m), [('число', '13.07.2026', '15.07.2026'), ('число', '1373/3', '1373'),
                                   ('ініціали', 'С.С.', 'Є.С.'), ('слово', 'Киева', 'Києва')])

    def test_nul_zamist_litery_v_initsialakh_ne_rozbizhnist(self):
        self.assertEqual(oc.sumnivni(storinka(('Вигадько О.А. і Коваль І.О.', .99)), 'Вигадько 0.А. і Коваль 1.О.'), [])

    def test_nomer_punktu_okremo_vid_tekstu(self):
        self.assertEqual(oc.sumnivni(storinka(('49. Відповідно до закону', .99)), '49.\n\nВідповідно до закону'), [])

    def test_propushchene_indra(self):
        slova = 'Суд розглянув матеріали клопотання та дійшов висновку про його обґрунтованість. ' * 8
        m = oc.sumnivni(storinka(('Суд розглянув матеріали', .99)), slova + 'Справа № 22025101110000999')
        self.assertIn('сторінка', [x['vyd'] for x in m])
        self.assertIn(('число', '', '22025101110000999'), vydy(m))

    def test_bez_tesseract(self):
        self.assertEqual([x['vyd'] for x in oc.sumnivni(storinka(('Ухвала суду', .99)), None)], ['сторінка'])


class TestZvesty(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pg = os.path.join(self.tmp.name, 'p-1.png')

    def tearDown(self):
        self.tmp.cleanup()

    def zapys(self, d):
        with open(oc.indra_kesh(self.pg), 'w', encoding='utf-8') as f:
            json.dump(d, f)

    def test_bez_indra(self):
        self.assertEqual(oc.zvesty(self.pg, 'текст'), ('текст', []))

    def test_osnovna_indra(self):
        self.zapys(storinka(('Закон № 2262-XII', .99)))
        self.assertEqual(oc.zvesty(self.pg, 'Закон № 2262-ХП')[0], 'Закон № 2262-XII')

    def test_indra_propustyla_storinku(self):
        self.zapys(storinka(('Ухвала', .99)))
        t = 'Повний текст сторінки, якого Indra не побачила. ' * 20
        tekst, m = oc.zvesty(self.pg, t)
        self.assertEqual(tekst, t)
        self.assertEqual(m[0]['vyd'], 'сторінка')

    def test_poshkodzhenyi_kesh(self):
        with open(oc.indra_kesh(self.pg), 'w', encoding='utf-8') as f:
            f.write('{"riadky": [')
        self.assertIsNone(oc.indra_zapysane(self.pg))

    def test_indra_porozhnii_i_chuzhyi_vyvid(self):
        """Рядок не JSON і чужий файл не псують кешу; непрочитана сторінка названа."""
        inshyi = self.pg.replace('p-1', 'p-2')
        ln = json.dumps({'file': self.pg, 'rotation': 0, 'lines': [{'text': 'Ухвала', 'conf': .991, 'box': [1.2, 2, 3, 4]},
                                                                  {'text': ' ', 'conf': 0, 'box': [0, 0, 1, 1]}]})
        vyvid = 'warning\n' + ln + '\n' + json.dumps({'file': '/etc/passwd', 'lines': []}) + '\n'
        with mock.patch.object(oc.subprocess, 'run', return_value=oc.subprocess.CompletedProcess([], 0, vyvid, '')):
            self.assertEqual(oc.indra([self.pg, inshyi]), [inshyi])
        self.assertEqual(oc.indra_zapysane(self.pg)['riadky'], [{'t': 'Ухвала', 'c': .991, 'r': [1, 2, 3, 4]}])


class TestVstanovlennia(unittest.TestCase):
    """№ 496: пакети — із середовища, моделі — з релізу, запасне джерело — huggingface.co; SHA-256 кожного файла."""
    FAILY = {'det.onnx': b'model-1', 'meta.json': b'{}'}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        faily = {n: (len(v), hashlib.sha256(v).hexdigest()) for n, v in self.FAILY.items()}
        self.latky = [mock.patch.dict(os.environ, {'SDI_OCR_KESH': self.tmp.name}), mock.patch.object(oc, 'FAILY', faily),
                      mock.patch.object(oc.subprocess, 'run', self.run_), mock.patch.object(oc.urllib.request, 'urlopen', self.urlopen)]
        for x in self.latky:
            x.start()
        os.environ.pop('SDI_OCR_BEZ_INDRA', None)
        self.komandy, self.adresy, self.pauzy, self.vidpovidi = [], [], [], {}

    def tearDown(self):
        for x in reversed(self.latky):
            x.stop()
        self.tmp.cleanup()

    def run_(self, cmd, **_):
        self.komandy.append(cmd)
        bin_ = os.path.join(self.tmp.name, 'venv', 'bin')
        os.makedirs(bin_, exist_ok=True)
        open(os.path.join(bin_, 'pip' if 'venv' in cmd else 'indra-ocr'), 'w').close()
        return oc.subprocess.CompletedProcess(cmd, 0, '', '')

    def urlopen(self, zapyt, timeout=None):
        """vidpovidi: 'reliz' чи назва файла → черга відповідей: bytes або код помилки."""
        url = zapyt.full_url
        self.adresy.append(url)
        cherha = self.vidpovidi.get('reliz' if url == oc.RELIZ else url.rsplit('/', 1)[1], [404])
        v = cherha.pop(0) if len(cherha) > 1 else cherha[0]
        if isinstance(v, int):
            raise oc.urllib.error.HTTPError(url, v, 'x', {'Retry-After': '6'}, None)
        return io.BytesIO(v)

    def arkhiv(self, zaivi=(), **inshi):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode='w') as t:
            for n, v in [*{**self.FAILY, **inshi}.items(), *zaivi]:
                i = tarfile.TarInfo(n)
                i.size = len(v)
                t.addfile(i, io.BytesIO(v))
        return buf.getvalue()

    def test_z_relizu(self):
        self.vidpovidi['reliz'] = [self.arkhiv(zaivi=[('../vtecha.txt', b'x')])]
        self.assertEqual(oc.vstanovyty(self.pauzy.append), (True, ''))
        self.assertEqual((self.adresy, self.pauzy, oc.hotova()), ([oc.RELIZ], [], True))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, 'vtecha.txt')))
        self.assertEqual(oc.vstanovyty(self.pauzy.append), (True, ''))               # удруге — нічого не завантажує
        self.assertEqual((len(self.adresy), len(self.komandy)), (1, 2))

    def test_zminenyi_fail_relizu_berietsia_z_huggingface(self):
        self.vidpovidi = {'reliz': [self.arkhiv(**{'det.onnx': b'model-X'})], 'det.onnx': [429, self.FAILY['det.onnx']]}
        self.assertEqual(oc.vstanovyty(self.pauzy.append), (True, ''))
        self.assertEqual(self.pauzy, [11])                                           # 429: чекати, скільки просить сайт
        self.assertNotIn(oc.HF + 'meta.json', self.adresy)

    def test_pidmina_skriz(self):
        self.vidpovidi = {'reliz': [404], 'det.onnx': [b'model-X'], 'meta.json': [b'{}']}
        ie, prychyna = oc.vstanovyty(self.pauzy.append)
        self.assertEqual((ie, oc.hotova()), (False, False))
        self.assertIn('SHA-256', prychyna)

    def test_zaborony_ne_povtoriuie(self):
        self.vidpovidi = {'reliz': [403], 'det.onnx': [403]}
        ie, prychyna = oc.vstanovyty(self.pauzy.append)
        self.assertEqual((ie, len(self.adresy), self.pauzy), (False, 2, []))
        self.assertIn('HTTP 403', prychyna)

    def test_pakety_seredovyshcha(self):
        self.vidpovidi['reliz'] = [self.arkhiv()]
        for ie, ochikuvano in ((True, True), (None, False)):
            self.komandy.clear()
            with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, {'SDI_OCR_KESH': t}), \
                    mock.patch.object(oc.importlib.util, 'find_spec', return_value=ie):
                oc.vstanovyty(self.pauzy.append)
            self.assertEqual(['--system-site-packages' in self.komandy[0], '--no-deps' in self.komandy[1]], [ochikuvano] * 2)

    def test_vymkneno(self):
        self.assertFalse(oc.pidhotuvaty(bez_indra=True)[0])
        with mock.patch.dict(os.environ, {'SDI_OCR_BEZ_INDRA': '1'}):
            self.assertFalse(oc.pidhotuvaty()[0])
        self.assertEqual((self.komandy, self.adresy), ([], []))


class TestVyvid(unittest.TestCase):
    def test_zvit(self):
        m = {'vyd': 'число', 'indra': '1|2', 'tess': '', 'riadok': 'а\nб', 'r': None}
        z = oc.zvit('скарга', [('скарга', 3, m, '')])
        self.assertIn('| скарга, 3 | число | 1\\|2 | — | а б | — |', z)
        self.assertIn('лише Tesseract', oc.zvit('скарга', [], 'моделі не завантажено'))
        self.assertIn('не доводить', oc.zvit('скарга', []))

    def test_storinky(self):
        self.assertEqual(oc.storinky_z('1-3,7,40', 8), [1, 2, 3, 7])
        with self.assertRaises(SystemExit):
            oc.storinky_z('а-б', 8)

    def test_faila_nemaie(self):
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(oc.main(['chytaty', os.path.join(t, 'x.pdf'), '--vykhid', t, '--bez-indra']), 1)
        self.assertIn('файла немає', buf.getvalue())


if __name__ == '__main__':
    unittest.main()
