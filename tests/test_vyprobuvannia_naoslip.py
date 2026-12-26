"""Офлайн-тести vyprobuvannia_naoslip.py (реєстр пропозицій СДІ, № 482). Автор: В'ячеслав Плескач. Справи, сторони й тексти вигадані."""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import vyprobuvannia_naoslip as v  # noqa: E402

try:
    import docx
except ImportError:
    docx = None

RISH = """РІШЕННЯ
ТОВ «Вигадана Криниця» звернулося до суду з позовом про скасування наказу відповідача від 01.02.2025.
ВСТАНОВИВ:
Позивач подав заяву 03.02.2025, відповідач відмовив йому листом від 10.02.2025 без пояснення причин.
ВИРІШИВ:
У задоволенні позову відмовити повністю, бо так вирішено СЕКРЕТ-СУД."""
POST = """ПОСТАНОВА
ВСТАНОВИВ:
Позивач подав заяву 03.02.2025, відповідач відмовив йому листом від 10.02.2025 без пояснення причин.
До заяви було додано копію свідоцтва, яку відповідач отримав того самого дня під розписку канцелярії.
ПОСТАНОВИВ:
Рішення скасувати, позов задовольнити СЕКРЕТ-АПЕЛ."""


def tykho(*a):
    o, p = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(p):
        k = v.main(list(a))
    return k, o.getvalue() + p.getvalue()


def tsv(shliakh, riadky):
    v.pysh(shliakh, riadky, list(riadky[0]))


class Baza(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = t.name
        self.f = lambda *x: os.path.join(self.t, *x)
        for x in ('koas', 'apel'):
            os.mkdir(self.f(x))
        kat = ['осіб, звільнених з публічної служби', 'зупинення, відмова в реєстрації податкових накладних', 'звільнення з публічної служби', 'процедур закупівель']
        self.r = [dict(doc_id=str(1000 + i), case=f'999/{100 + i}/25', date='2026-12-10', sud='Київський', akt='рішення', d1='2026-03-01',
                       out='без змін' if i % 2 else ('скасовано: нове рішення' if i % 4 else 'скасовано частково'), cat=kat[i // 2 % 4], ap='орган', len='500')
                  for i in range(40)]
        self.r += [dict(self.r[0], doc_id='2000', len='100'),                                    # коротка публікація тієї самої постанови
                   dict(self.r[1], doc_id='2001', case='999/900/25', out='скасовано: направлено'),
                   dict(self.r[1], doc_id='2002', case='999/901/25', sud='Черкаський'), dict(self.r[1], doc_id='2003', case='999/902/25', date='2026-12-01')]
        tsv(self.f('r.tsv'), self.r)

    def dobir(self, *a, n='10'):
        return tykho('dobir', '--in', self.f('r.tsv'), '--z', '2026-12-01', '--n', n, '--seed', '7', '--teka', self.f('vn'), *a)

    def lantsiuh(self, bez=()):
        self.assertEqual(self.dobir()[0], 0)
        ks = [dict(doc_id=str(5000 + i), cause_num=f'999/{100 + i}/25', adjudication_date='2026-03-01') for i in range(40) if f'999/{100 + i}/25' not in bez]
        tsv(self.f('koas.tsv'), ks)
        k, x = tykho('zviazaty', '--teka', self.f('vn'), '--koas', self.f('koas.tsv'))
        self.assertEqual(k, 0, x)
        for i in range(40):
            for d, n, t in (('koas', 5000 + i, RISH), ('apel', 1000 + i, POST)):
                with open(self.f(d, f'{n}.txt'), 'w', encoding='utf-8') as f:
                    f.write(t)
        return v.kliuch(self.f('vn', 'zakryto', 'kliuch.tsv')), x

    def arkhiv(self):
        kl, _ = self.lantsiuh()
        k, x = tykho('arkhiv', '--teka', self.f('vn'), '--koas-teksty', self.f('koas'), '--apel-teksty', self.f('apel'), '--out', self.f('k.tar.xz'))
        self.assertEqual(k, 0, x)
        return kl

    def pysh(self, nazva, tekst):
        with open(self.f(nazva), 'w', encoding='utf-8') as f:
            f.write(tekst)
        return self.f(nazva)


class Dobir(Baza):
    def test_porivnu_i_bez_zaivoho(self):
        k, x = self.dobir()
        self.assertEqual(k, 0, x)
        rr = v.chyt(self.f('vn', 'zakryto', 'vidibrani.tsv'))[0]
        o = [r for r in rr if r['stan'] == 'основна']
        self.assertEqual((len(o), sum(r['out'] == 'без змін' for r in o)), (10, 5))
        self.assertEqual(len({r['case'] for r in rr}), len(rr))
        self.assertFalse({'999/900/25', '999/901/25', '999/902/25'} & {r['case'] for r in rr})
        self.assertFalse('2000' in {r['doc_id'] for r in rr})
        self.assertNotRegex(x, r'999/\d')                           # консоль не називає справ

    def test_nazvani_ne_berutsia(self):
        f = self.pysh('d.md', 'Див. справи № 999/100/25, 999/102/25 і 999/101/25.')
        self.dobir('--vyluchyty', f, n='30')
        self.assertFalse({'999/100/25', '999/101/25', '999/102/25'} & {r['case'] for r in v.chyt(self.f('vn', 'zakryto', 'vidibrani.tsv'))[0]})

    def test_zamalo(self):
        k, x = self.dobir(n='60')
        self.assertEqual(k, 2)
        self.assertIn('замало', x)
        self.assertEqual(self.dobir(n='9')[0], 2)


class Lantsiuh(Baza):
    def test_zamina_z_rezervu_zberihaie_porivnu(self):
        self.dobir()
        persha = next(r['case'] for r in v.chyt(self.f('vn', 'zakryto', 'vidibrani.tsv'))[0] if r['stan'] == 'основна')
        kl, x = self.lantsiuh(bez=(persha,))
        self.assertIn('замінено з резерву 1', x)
        self.assertNotIn(persha, [r['sprava'] for r in kl])
        self.assertEqual((len(kl), sum(r['rezultat'] == 'без змін' for r in kl)), (10, 5))
        self.assertEqual([int(r['nomer']) for r in kl], list(range(1, 11)))

    def test_vytiahy_bez_rezoliutyvnoi(self):
        self.lantsiuh()
        self.assertEqual(tykho('vytiahy', '--teka', self.f('vn'), '--koas-teksty', self.f('koas'), '--apel-teksty', self.f('apel'))[0], 0)
        with open(self.f('vn', 'zakryto', 'vytiahy', '01.md'), encoding='utf-8') as f:
            t = f.read()
        self.assertNotIn('СЕКРЕТ', t)
        self.assertIn('під розписку канцелярії', t)
        self.assertEqual(t.count('подав заяву 03.02.2025'), 1)

    def test_kliuch_ne_perezapysuietsia(self):
        self.arkhiv()
        self.assertEqual(tykho('arkhiv', '--teka', self.f('vn'), '--koas-teksty', self.f('koas'), '--apel-teksty', self.f('apel'), '--out', self.f('k.tar.xz'))[0], 2)


class Porivniannia(Baza):
    def zapusk(self, dok):
        k, x = tykho('porivniannia', '--dokument', dok, '--kliuch', self.f('k.tar.xz'), '--out', self.f('por.md'))
        if k:
            return k, x
        with open(self.f('por.md'), encoding='utf-8') as f:
            return k, f.read()

    def test_lyshe_zapovneni(self):
        kl = self.arkhiv()
        d = self.pysh('d.md', '\n'.join(f"### Справа {n}. Тема\nОбставини.\n**Ваша резолютивна частина:** {'Позов задовольнити.' if n == 4 else '…'}" for n in range(1, 11)))
        k, t = self.zapusk(d)
        self.assertEqual((k, t.count('\n## Справа ')), (0, 1))
        self.assertIn('Позов задовольнити.', t)
        self.assertEqual((t.count('СЕКРЕТ-СУД'), t.count('СЕКРЕТ-АПЕЛ')), (1, 1))
        for r in kl:
            self.assertEqual(r['sprava'] in t, r['nomer'] == '4')

    def test_tekst_z_chatu_i_chuzhyi_nomer(self):
        self.arkhiv()
        self.assertEqual(self.zapusk(self.pysh('c.txt', 'Справа 2. Відмовити.\nСправа 5: задовольнити частково'))[1].count('\n## Справа '), 2)
        k, x = self.zapusk(self.pysh('c.txt', 'Справа 77. Відмовити.'))
        self.assertEqual(k, 2)

    @unittest.skipUnless(docx, 'немає python-docx')
    def test_docx_zaholovok_i_posylannia_ne_vidpovid(self):
        """Порожнє поле перед заголовком групи чи в кінці файла не можна прийняти за відповідь: інакше розкриється результат."""
        self.arkhiv()
        d = docx.Document()
        for n in range(1, 11):
            if n in (1, 6):
                d.add_heading('Власна назва групи', 2)
            d.add_heading(f'Справа {n}. Тема', 3)
            d.add_paragraph('Ваша резолютивна частина: …')
        d.part.relate_to('https://example.org/dovidnyk', 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink', is_external=True)
        d.save(self.f('d.docx'))
        self.assertEqual(self.zapusk(self.f('d.docx'))[1].count('\n## Справа '), 0)
        d.paragraphs[-1].add_run(' Відмовити.')
        d.save(self.f('d.docx'))
        self.assertEqual(self.zapusk(self.f('d.docx'))[1].count('\n## Справа '), 1)


class PerevirkaISkhovaty(Baza):
    def test_perevirka(self):
        kl = self.arkhiv()
        chyste = '\n'.join(f'Справа {n}. Тема\nВаша резолютивна частина: …' for n in range(1, 11))
        z = ('--kliuch', self.f('k.tar.xz'), '--koas-teksty', self.f('koas'), '--kartky')
        self.assertEqual(tykho('perevirka', '--dokument', self.pysh('d.md', chyste), *z)[0], 0)
        for pidkazka in (f"справа № {kl[0]['sprava']}", f"https://reyestr.court.gov.ua/Review/{kl[0]['doc_shaas']}", 'Позивач — «Вигадана криниця».'):
            self.assertEqual(tykho('perevirka', '--dokument', self.pysh('d.md', chyste + '\n' + pidkazka), *z)[0], 1, pidkazka)
        k, x = tykho('perevirka', '--dokument', self.pysh('d.md', chyste.replace('Справа 7.', 'Інше.')), *z)
        self.assertEqual(k, 1)
        self.assertIn('немає справи 7', x)
        k, x = tykho('perevirka', '--dokument', self.pysh('d.md', chyste.replace('Справа 7. Тема', 'Справа 7. Тема\nШААС скасував рішення')), *z)
        self.assertIn('увага, справа 7', x)

    def test_skhovaty_povtorno(self):
        kl = self.arkhiv()
        for _ in range(2):                                      # повторний запуск не псує повної копії
            self.assertEqual(tykho('skhovaty', '--kliuch', self.f('k.tar.xz'), '--in', self.f('r.tsv'))[0], 0)
            lyshylosia, povna = v.chyt(self.f('r.tsv'))[0], v.chyt(self.f('r.povna.tsv'))[0]
            self.assertEqual(povna, self.r)
            self.assertFalse({r['case'] for r in lyshylosia} & {r['sprava'] for r in kl})
            tai = {r['sprava'] for r in kl}
            self.assertEqual(len(lyshylosia), sum(r['case'] not in tai for r in self.r))

    def test_ne_kliuch(self):
        self.assertEqual(tykho('skhovaty', '--kliuch', self.f('r.tsv'), '--in', self.f('r.tsv'))[0], 2)
        tsv(self.f('x.tsv'), [dict(a='1')])
        self.arkhiv()
        self.assertEqual(tykho('skhovaty', '--kliuch', self.f('k.tar.xz'), '--in', self.f('x.tsv'))[0], 2)


if __name__ == '__main__':
    unittest.main()
