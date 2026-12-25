"""Офлайн-тести posylannia_espl.py (реєстр пропозицій СДІ, № 434): реквізити рішень ЄСПЛ у готовому документі.

Автор: В'ячеслав Плескач. Справи, заяви, дати й ідентифікатори вигадані; HUDOC підмінено.
"""
import contextlib
import datetime as dt
import io
import os
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import posylannia_espl as p  # noqa: E402

try:
    import openpyxl
except ImportError:
    openpyxl = None

SOHODNI = dt.date(2026, 12, 26)


def akt(i, zaiavy, data, typ='HEJUD', nazva='CASE OF VYHADANKO v. UKRAINE', derzh='UKR'):
    return dict(itemid=i, appno=zaiavy, kpdate=data + 'T00:00:00', doctype=typ, docname=nazva, respondent=derzh, ecli='ECLI:' + i, languageisocode='ENG')


AKTY = [akt('001-900001', '100/10;200/11', '2020-03-05'),
        akt('001-900002', '300/12', '2026-12-01', nazva='CASE OF NOVENKO v. UKRAINE'),
        akt('001-900003', '400/13', '2019-04-02', 'HEDEC', 'ZRAZKO v. UKRAINE'),
        akt('001-900004', '500/14', '2015-01-15', nazva='CASE OF PRYKLAD v. UKRAINE'),
        akt('001-900005', '500/14', '2017-01-19', nazva='CASE OF PRYKLAD v. UKRAINE (just satisfaction)'),
        akt('001-900006', '600/80', '1987-05-01', nazva='CASE OF OLDMAN v. SPAIN', derzh='ESP')]
PEREKLAD = dict(akt('001-910001', '100/10;200/11', '2020-03-05', 'HJUDUKR', 'CASE OF VYHADANKO v. UKRAINE - [Ukrainian Translation] by the Ministry of Justice of Ukraine'),
                ecli='ECLI:001-900001', languageisocode='UKR')
SHAPKY = {'001-900001': 'JUDGMENT FINAL 05/06/2020 This judgment is final', '001-900002': 'This judgment will become final in the circumstances set out in Article 44 § 2'}


def tekst(i, baza='ECHR'):
    sh = [dict(n=None, chastyna='shapka', rozdil='Шапка', tekst=SHAPKY.get(i, 'STRASBOURG'))]
    if i == '001-910001':
        sh = [dict(n=None, chastyna='shapka', rozdil='Шапка', tekst='СПРАВА «ВИГАДАНКО ТА ІНШИЙ ПРОТИ УКРАЇНИ»'),
              dict(n=None, chastyna='osnovna', rozdil='ПРОЦЕДУРА', tekst='У справі «Вигаданко та інший проти України»')]
    return sh + [dict(n=n, chastyna='osnovna', rozdil='THE LAW', tekst=f'P {n}') for n in range(1, 31) if not (i == '001-910001' and n == 12)]


def baza(umova, par):
    if umova.startswith('appno'):
        return [a for a in AKTY if par[0].strip('%') in a['appno']]
    return [a for a in AKTY if a['ecli'] == par[0]]


def perevirka(t, rozsh='.md'):
    """Документ із тексту → рядки результату."""
    p._kesh.clear()
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, 'd' + rozsh)
        if isinstance(t, bytes):
            with open(f, 'wb') as h:
                h.write(t)
        else:
            with open(f, 'w', encoding='utf-8') as h:
                h.write(t)
        return perevirka_faila(f)


def perevirka_faila(f):
    usi = {a['itemid']: a for a in AKTY + [PEREKLAD]}
    with mock.patch.object(p, '_z_bazy', baza), mock.patch.object(p.H, 'metadani_dok', usi.get), mock.patch.object(p.H, 'tekst', tekst), \
            mock.patch.object(p.H, 'rezultaty', lambda *a, **k: ([], 0)), \
            mock.patch.object(p.H, 'pereklady_aktu', lambda m: [p.H.klasyfikuvaty_pereklad(PEREKLAD)] if m['itemid'] == '001-900001' else []):
        return [p.zvirka(dict(x, fail='d'), SOHODNI) for b in p.bloky(f) for x in p.posylannia(b)]


def odne(t):
    r = perevirka(t)
    assert len(r) == 1, [(x['nazva'], x['zaiavy']) for x in r]
    return r[0]['stan'], r[0]['prymitka']


DOBRE = 'рішення у справі «Вигаданко та інший проти України» (Vyhadanko v. Ukraine) від 5 березня 2020 року, заяви № 100/10 та 200/11, пункти 10, 13–15.'


class TestRozbir(unittest.TestCase):
    def test_punkty(self):
        for t, o in (('пункти 10, 13–15 і 20', [10, 13, 14, 15, 20]), ('§ 103, 104', [103, 104]), ('п. 40', [40]), ('пункт 1 статті 6 Конвенції', []),
                     ('пункти 3, 4 частини другої', []), ('пункт 73 рішення від 5 березня', [73]), ('пункт 5, 6 березня 2020 року', [5]), ('пункт 2.3', []), ('Рішення 100', [])):
            self.assertEqual(p.nomery_punktiv(t), o, t)

    def test_kilka_v_rechenni(self):
        t = ('рішення у справах «Вигаданко та інший проти України» (заяви № 100/10, 200/11, пункт 10, від 5 березня 2020 року), «Новенко проти України» від 01.12.2026, '
             'заява № 300/12, пункт 3; а також від 1 травня 1987 року у справі «Олдман проти Іспанії», № 600/80, § 7')
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'a.txt')
            with open(f, 'w', encoding='utf-8') as h:
                h.write(t)
            r = [x for b in p.bloky(f) for x in p.posylannia(b)]
        self.assertEqual([(x['nazva'], x['zaiavy'], x['daty'], x['punkty']) for x in r],
                         [('Вигаданко та інший проти України', ['100/10', '200/11'], ['2020-03-05'], [10]), ('Новенко проти України', ['300/12'], ['2026-12-01'], [3]),
                          ('Олдман проти Іспанії', ['600/80'], ['1987-05-01'], [7])])

    def test_inshi_spravy_poruch(self):
        # у тексті поруч названо справи без номера заяви: їхні дата й пункти до сусідньої справи не належать
        r = perevirka('рішення у справах «Чужа проти Іспанії», від 9 грудня 1994 року, пункт 29, та «Олдман проти Іспанії», заява № 600/80, пункт 26, і «Дальша та інші проти Іспанії», пункти 421–424')
        self.assertEqual([(x['nazva'], x['daty'], x['punkty'], x['stan'], x['prymitka']) for x in r], [('Олдман проти Іспанії', [], [26], 'увага', 'дати немає')])

    def test_nomery_skarh_u_vysnovku(self):
        # № 438: вхідний номер скарги чи номер справи після назви — не заява до ЄСПЛ
        for t in ('у справі «Олдман проти Іспанії» (рішення від 01.05.1987, заява № 600/80, § 23) Суд зазначив, що скарга (вх. № 12345/26 від 01.10.2026) обґрунтована',
                  '«Олдман проти Іспанії», 01.05.1987, № 600/80, пункт 23; скарга, вх. № 12345/26'):
            self.assertEqual([(x['zaiavy'], x['stan']) for x in perevirka(t)], [(['600/80'], 'збіг')], t)
        for t in ('позиція у справі «Олдман проти Іспанії» і скарга (вх. № 12345/26)', '«Олдман проти Іспанії», справа № 757/26'):
            self.assertEqual(perevirka(t), [], t)
        self.assertIn('якщо це заява до ЄСПЛ', odne('заява № 12/25 про відвід')[1])
        self.assertEqual(p.nomery_punktiv('п. 14 ч. 2 ст. 3'), [])

    def test_nazva(self):
        for u, d, o in (('зубач', 'CASE OF ZUBAC v. CROATIA', True), ('шекс', 'CASE OF ŠEKS v. CROATIA', True), ('чужак', 'CASE OF OLDMAN v. SPAIN', False),
                        ('олдман', 'AFFAIRE OLDMAN c. ESPAGNE', True), ('центр соціальних і політичних технологій', 'CASE OF PUBLIC RELATIONS v. UKRAINE', True)):
            self.assertEqual(p.skhozha_nazva(u, d), o, u)

    def test_ne_nashi_nomery(self):
        for t in ('справа № 100/10 від 05.03.2020', 'рішення ВРП від 07.04.2026 № 588/0/15-26', 'Закон проти чогось № 100/10', 'заява № 55 від 01.02.2020', 'заява № 100/10/25'):
            self.assertEqual(perevirka(t), [], t)


class TestZvirka(unittest.TestCase):
    def test_zbih(self):
        for t in (DOBRE, DOBRE.replace(' та 200/11', ' та інші'), DOBRE.replace(' та 200/11', ' та ін.'), 'у справі [Вигаданко та інший](https://hudoc.echr.coe.int/ukr?i=001-910001) від 05.03.2020, № 100/10, 200/11, пункт 10',
                  'у справі «Олдман проти Іспанії» від 1 травня 1987 року, заява № 600/80, пункт 7',
                  'рішення у справі «Приклад проти України» від 19 січня 2017 року (заява № 500/14)', 'ухвала щодо прийнятності у справі «Зразко проти України» від 02.04.2019, заява № 400/13'):
            self.assertEqual(odne(t), ('збіг', ''), t)

    def test_rozbizhnosti(self):
        for zmina, slovo in ((('5 березня', '6 березня'), 'дата: у HUDOC'), (('200/11', '201/11'), 'номер заяви'), (('13–15', '29–32'), 'немає пунктів 31, 32')):
            t = DOBRE.replace(*zmina)
            stan, pr = odne(t.replace('рішення у справі «Вигаданко та інший проти України»', '[Вигаданко та інший](https://hudoc.echr.coe.int/eng?i=001-900001)'))
            self.assertEqual(stan, 'РОЗБІЖНІСТЬ', t)
            self.assertIn(slovo, pr)
        self.assertEqual(odne(DOBRE.replace('5 березня', '6 березня'))[0], 'РОЗБІЖНІСТЬ')                     # без посилання: за заявою інша дата
        self.assertIn('у HUDOC 05.06.2020, у документі 06.06.2020', odne(DOBRE.replace('пункти', 'остаточне 06.06.2020, пункти'))[1])

    def test_uvaha(self):
        for t, slovo in ((DOBRE.replace(' та 200/11', ''), 'у справі заяв — 2'), (DOBRE.replace('10, 13', '12, 13'), "у перекладі Мін'юсту немає пункту 12"),
                         (DOBRE.replace('Вигаданко та інший', 'Вигаданко'), "назва в перекладі Мін'юсту — «Вигаданко та інший проти України»"),
                         ('рішення у справі «Новенко проти України» від 1 грудня 2026 року, заява № 300/12', 'ще не остаточне'),
                         ('рішення у справі «Зразко проти України» від 2 квітня 2019 року, заява № 400/13', 'це ухвала, а не рішення'),
                         ('ухвала у справі «Олдман проти Іспанії» від 01.05.1987, заява № 600/80', 'це рішення, а не ухвала'),
                         ('рішення у справі «Чужак проти Іспанії» від 01.05.1987, заява № 600/80', 'назва не схожа'), ('у справі «Олдман проти Іспанії», заява № 600/80', 'дати немає')):
            stan, pr = odne(t)
            self.assertEqual(stan, 'увага', (t, pr))
            self.assertIn(slovo, pr)
        self.assertEqual(odne('рішення (ще не остаточне) у справі «Новенко проти України» від 1 грудня 2026 року, заява № 300/12')[0], 'збіг')

    def test_ne_perevireno(self):
        for t, slovo in (('«Туман проти України» (2021, № 999/10)', 'не знайдено'), ('у справі «Приклад проти України», заява № 500/14', 'кілька актів'),
                         ('[Щось](https://hudoc.echr.coe.int/eng?i=001-999999) від 05.03.2020', 'не знайдено')):
            stan, pr = odne(t)
            self.assertEqual(stan, 'не перевірено', t)
            self.assertIn(slovo, pr)

    def test_hudoc_nedostupnyi(self):
        with mock.patch.object(p, 'oryhinal', side_effect=SystemExit('403')):
            stan, pr = p.zvirka(dict(itemid='001-1', nazva='', zaiavy=[], daty=[], punkty=[], ost=[], pered='', uves='', inshi=False, de='', fail=''))['stan'], ''
        self.assertEqual(stan, 'не перевірено')

    def test_tablytsia(self):
        t = ('| Справа | Дата | Заява № | Остаточне | Пункти |\n| :---- | --- | --- | --- | --- |\n| Вигаданко та інший | 05.03.2020 | 100/10, 200/11 | 05.06.2020 | 10, 13 |\n'
             '| [Новенко](https://hudoc.echr.coe.int/eng?i=001-900002) | 01.12.2026 | 300/12 | не остаточне | 3 |\n| Вигаданко та інший | 05.03.2020 | 100/10, 200/11 | 07.06.2020 | 40 |\n')
        r = perevirka(t)
        self.assertEqual([x['stan'] for x in r], ['збіг', 'збіг', 'РОЗБІЖНІСТЬ'])
        r2 = perevirka('| Справа | Заява № | Дата | Примітка |\n|---|---|---|---|\n| Олдман | 600/80 | 01.05.1987 | див. «Вигаданко та інший проти України», заяви № 100/10, 200/11, пункт 77 |\n')
        self.assertEqual([(x['stan'], x['zaiavy']) for x in r2], [('збіг', ['600/80']), ('РОЗБІЖНІСТЬ', ['100/10', '200/11'])])
        self.assertIn('остаточність', r[2]['prymitka'])
        self.assertIn('немає пункту 40', r[2]['prymitka'])


class TestFormaty(unittest.TestCase):
    def test_docx(self):
        w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'

        def r(t):
            return f'<w:r><w:t xml:space="preserve">{t}</w:t></w:r>'
        kl = ''.join(f'<w:tc><w:p>{r(x)}</w:p></w:tc>' for x in ('Вигаданко та інший', '05.03.2020', '100/10, 200/11'))
        sh = ''.join(f'<w:tc><w:p>{r(x)}</w:p></w:tc>' for x in ('Справа', 'Дата', 'Заява №'))
        dok = (f'<w:document {w}><w:body><w:p>{r("Суд у справі ")}<w:hyperlink r:id="r1">{r("Вигаданко")}{r(" та інший")}</w:hyperlink>{r(" від 5 березня 2020 року, заяви № 100/10, 200/11, пункт 31.")}'
               f'<w:del><w:r><w:delText>заява № 300/12</w:delText></w:r></w:del></w:p><w:tbl><w:tr>{sh}</w:tr><w:tr>{kl}</w:tr></w:tbl></w:body></w:document>')
        vyn = f'<w:footnotes {w}><w:footnote><w:p>{r(DOBRE)}</w:p></w:footnote></w:footnotes>'
        rel = '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Target="https://hudoc.echr.coe.int/ukr?i=001-910001"/></Relationships>'
        f = io.BytesIO()
        with zipfile.ZipFile(f, 'w') as z:
            z.writestr('word/document.xml', dok), z.writestr('word/footnotes.xml', vyn), z.writestr('word/_rels/document.xml.rels', rel)
        rr = sorted(perevirka(f.getvalue(), '.docx'), key=lambda x: x['de'])
        self.assertEqual([(x['de'], x['stan']) for x in rr], [('абзац 1', 'РОЗБІЖНІСТЬ'), ('виноска 1', 'збіг'), ('таблиця 1, рядок 2', 'збіг')])

    @unittest.skipUnless(openpyxl, 'немає openpyxl')
    def test_xlsx(self):
        wb = openpyxl.Workbook()
        for r in (['Справа', 'Дата', 'Заява №', 'Пункти'], ['Вигаданко та інший', dt.datetime(2020, 3, 5), '100/10, 200/11', '10'], ['Вигаданко та інший', '06.03.2020', '100/10, 200/11', 10]):
            wb.active.append(r)
        f = io.BytesIO()
        wb.save(f)
        self.assertEqual([x['stan'] for x in perevirka(f.getvalue(), '.xlsx')], ['збіг', 'РОЗБІЖНІСТЬ'])

    def test_html(self):
        t = '<p>У справі <a href="https://hudoc.echr.coe.int/ukr?i=001-910001"><i>Вигаданко</i> та інший</a> від 05.03.2020,\n№ 100/10, 200/11</p><table><tr><th>Справа</th><th>Заява №</th><th>Дата</th></tr>' \
            '<tr><td>Олдман</td><td>600/80</td><td>02.05.1987</td></tr></table>'
        self.assertEqual([x['stan'] for x in perevirka(t, '.html')], ['збіг', 'РОЗБІЖНІСТЬ'])

    def test_main(self):
        with tempfile.TemporaryDirectory() as d:
            f, o = os.path.join(d, 'a.md'), os.path.join(d, 'z')
            for t in (DOBRE + ' Див. також «Хтось проти Іспанії».', 'Без посилань на Суд.'):
                with open(f, 'w', encoding='utf-8') as h:
                    h.write(t)
                b = io.StringIO()
                p._kesh.clear()
                with mock.patch.object(p.H, 'onovyty_indeks', lambda **k: None), mock.patch.object(p.H, 'indeks_meta', lambda: {'zibrano': '2026-12-21T01:00'}), \
                        mock.patch.object(p, 'zvirka', lambda x: dict(x, stan='збіг', akt='001-1', data='2020-03-05', url='u', pereklad='', prymitka='', nazva_hudoc='N')), contextlib.redirect_stdout(b):
                    if 'Без' in t:
                        with self.assertRaises(SystemExit) as e:
                            p.main(['--dokument', f, '--out', o])
                        self.assertIn('не знайдено', str(e.exception))
                        continue
                    p.main(['--dokument', f, '--out', o])
                self.assertIn('індекс HUDOC від 2026-12-21. Посилань: 1, різних актів: 1. РОЗБІЖНІСТЬ: 0, не перевірено: 0, увага: 0, збіг: 1.', b.getvalue())
                self.assertIn('- «Хтось проти Іспанії»', b.getvalue())
                self.assertNotIn('- «Вигаданко та інший проти України»', b.getvalue())
                with open(o + '.tsv', encoding='utf-8') as h:
                    self.assertIn('10, 13, 14, 15', h.read())


if __name__ == '__main__':
    unittest.main()
