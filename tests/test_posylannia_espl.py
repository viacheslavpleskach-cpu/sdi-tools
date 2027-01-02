"""Офлайн-тести posylannia_espl.py (реєстр пропозицій СДІ, № 434, 604, 606): реквізити рішень ЄСПЛ у готовому документі.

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
        akt('001-900006', '600/80', '1987-05-01', nazva='CASE OF OLDMAN v. SPAIN', derzh='ESP'),
        dict(akt('001-900007', '700/15', '2015-04-23', nazva='CASE OF VELYKO v. FRANCE', derzh='FRA'), doctypebranch='GRANDCHAMBER'),
        dict(akt('001-900008', '700/15', '2013-07-11', nazva='CASE OF VELYKO v. FRANCE', derzh='FRA'), doctypebranch='CHAMBER'),
        dict(akt('001-900009', '500/14', '2018-06-07', 'HERES54', 'CASE OF PRYKLAD AGAINST UKRAINE'), doctypebranch='EXECUTION'),
        dict(akt('001-900010', '5500/14', '2014-06-07', 'HERES54', 'CASE OF INSHYI AGAINST UKRAINE'), doctypebranch='EXECUTION')]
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
        bl = p.bloky(f)
        return [p.zvirka(dict(x, fail='d'), SOHODNI) for x in [x for b in bl for x in p.posylannia(b)] + p.posylannia_en(bl)[0]]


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


class TestAnhliiski(unittest.TestCase):
    """№ 604: «Name v. State [GC], no. 1/20, § 5, 5 March 2020» і короткі посилання «Name, § 5»."""

    def rozbir(self, t):
        return p.posylannia_en([dict(kl=[(t, [])], shapka=None, de='x')])

    def test_rozbir(self):
        t = ('The Court held so (Vyhadanko v. Ukraine, nos. 100/10 and 200/11, § 10, 5 March 2020; Oldman v. Spain, no. 600/80, § 7, 1 May 1987). In Velyko v. France [GC], no. 700/15, ECHR 2015, '
             '§§ 12–14, it applied Article 10 § 2 (see also Zrazko v. Ukraine (dec.), no. 400/13, 2 April 2019, and Velyko, cited above, § 17; Oldman, §§ 8 and 9). '
             'See the judgment of 19 January 2017 in Pryklad v. Ukraine (just satisfaction) (application no. 500/14). Compare Chuzhak v. Spain and Mail Ltd v. Judicial Commission.')
        r, bez = self.rozbir(t)
        self.assertEqual([(x['nazva'], x['zaiavy'], x['daty'], x['punkty'], x['korotke']) for x in r],
                         [('Vyhadanko v. Ukraine', ['100/10', '200/11'], ['2020-03-05'], [10], False), ('Oldman v. Spain', ['600/80'], ['1987-05-01'], [7], False),
                          ('Velyko v. France [GC]', ['700/15'], [], [12, 13, 14], False), ('Zrazko v. Ukraine (dec.)', ['400/13'], ['2019-04-02'], [], False),
                          ('Velyko v. France [GC]', ['700/15'], [], [17], True), ('Oldman v. Spain', ['600/80'], ['1987-05-01'], [8, 9], True),
                          ('Pryklad v. Ukraine (just satisfaction)', ['500/14'], ['2017-01-19'], [], False)])
        self.assertEqual([(x['gc'], x['dec'], x['rik']) for x in r[2:4]], [(True, False, 2015), (False, True, None)])
        self.assertEqual(bez, ['Chuzhak v. Spain', 'Mail Ltd v. Judicial Commission'])

    def test_ne_posylannia(self):
        for t in ('case no. 9901/598/19 and Law no. 193-IX, Register no. 101029238', 'Series A no. 316-B', 'Article 6 § 1 and Rule 36 § 2 of the Rules of Court',
                  'рішення у справі «Вигаданко та інший проти України» (Vyhadanko v. Ukraine)'):
            self.assertEqual(self.rozbir(t), ([], []), t)
        self.assertEqual(p.nomery_punktiv('Article 10 § 2 of the Convention; see paragraphs 5, 7 and 9-11; § 156, 8 November 2016'), [5, 7, 9, 10, 11, 156])
        self.assertEqual(p.daty('on 8 November 2016, 5 березня 2020 року'), ['2016-11-08', '2020-03-05'])
        # дата події перед назвою справи — не дата рішення; «([GC], No. …)» у дужках після назви
        r, _ = self.rozbir('the fine imposed on 27 October 2021 (see, Velyko v. France ([GC], No. 700/15, ECHR 2015); Chuzha v. Greece (dec) 59573/09, 4 July 2017, § 28, Oldman v. Spain, no. 600/80, § 7)')
        self.assertEqual([(x['zaiavy'], x['daty'], x['gc'], x['rik'], x['punkty']) for x in r], [(['700/15'], [], True, 2015, []), (['600/80'], [], False, None, [7])])

    def test_zvirka(self):
        for t, stan, slovo in (('Vyhadanko v. Ukraine, nos. 100/10 and 200/11, §§ 10, 13-15, 5 March 2020', 'збіг', ''),
                               ('Vyhadanko and Another v. Ukraine, nos. 100/10 and 200/11, 5 March 2020', 'збіг', ''),
                               ('Vyhadanko v. Ukraine, nos. 100/10 and 200/11, § 10, 6 March 2020', 'РОЗБІЖНІСТЬ', 'дата'),
                               ('Vyhadanko v. Ukraine, nos. 100/10 and 200/11, § 45, 5 March 2020', 'РОЗБІЖНІСТЬ', 'немає пункту 45'),
                               ('Vyhadanko v. Ukraine, nos. 100/10 and 201/11, 5 March 2020', 'РОЗБІЖНІСТЬ', 'номер заяви'),
                               ('Vildanko v. Ukraine, nos. 100/10 and 200/11, 5 March 2020', 'увага', 'назва: у HUDOC «VYHADANKO v. UKRAINE»'),
                               ('Vyhadanko v. Spain, nos. 100/10 and 200/11, 5 March 2020', 'увага', 'назва'),
                               ('Vyhadanko v. Ukraine, no. 100/10, 5 March 2020', 'увага', 'у справі заяв — 2'),
                               ('Zrazko v. Ukraine (dec.), no. 400/13, 2 April 2019', 'збіг', ''), ('Zrazko v. Ukraine, no. 400/13, 2 April 2019', 'увага', 'це ухвала'),
                               ('Oldman v. Spain (dec.), no. 600/80, 1 May 1987', 'увага', 'це рішення'), ('Oldman v. Spain, no. 600/80', 'увага', 'дати немає'),
                               ('Pryklad v. Ukraine (just satisfaction), no. 500/14, 19 January 2017', 'збіг', ''), ('Pryklad v. Ukraine, no. 500/14, § 5', 'не перевірено', 'кілька актів'),
                               ('Pryklad v. Ukraine, no. 500/14, § 5, ECHR 2015', 'збіг', ''), ('Velyko v. France [GC], no. 700/15, ECHR 2015, § 5', 'збіг', ''),
                               ('Velyko v. France [GC], no. 700/15, ECHR 2014, § 5', 'увага', '«ECHR 2014»'), ('Velyko v. France, no. 700/15, 23 April 2015', 'увага', 'позначки «[GC]» немає'),
                               ('Velyko v. France [GC], no. 700/15, 11 July 2013', 'увага', 'не Велика палата'), ('Nihto v. Ukraine, no. 999/99, 1 May 2020', 'не перевірено', 'не знайдено'),
                               ('Novenko v. Ukraine, no. 300/12, 1 December 2026', 'увага', 'ще не остаточне'), ('Novenko v. Ukraine, no. 300/12, 1 December 2026 (not yet final)', 'збіг', '')):
            s, pr = odne(t)
            self.assertEqual(s, stan, (t, pr))
            self.assertIn(slovo, pr, t)

    def test_korotki(self):
        r = perevirka('Oldman v. Spain, no. 600/80, 2 May 1987, § 7. Later the Court (Oldman, cited above, §§ 8 and 45; Oldman, § 9) said so. See also Oldman (no. 2), § 3.')
        self.assertEqual([(x['stan'], x['punkty']) for x in r], [('РОЗБІЖНІСТЬ', [7]), ('РОЗБІЖНІСТЬ', [8, 45]), ('збіг', [9]), ('збіг', [3])])
        self.assertIn('дата', r[0]['prymitka'])
        self.assertEqual(r[1]['prymitka'], 'у тексті немає пункту 45')       # помилку в даті повного посилання коротке не повторює
        r = perevirka('Pryklad v. Ukraine, no. 500/14, 15 January 2015, § 2; Pryklad v. Ukraine (just satisfaction), no. 500/14, 19 January 2017, § 3. Pryklad, § 4.')
        self.assertEqual([x['stan'] for x in r], ['збіг', 'збіг', 'збіг'])

    def test_davnie_bez_final(self):
        ne = 'This judgment will become final in the circumstances set out in Article 44 § 2'
        with mock.patch.dict(SHAPKY, {'001-900006': ne, '001-900004': ne, '001-900005': ne, '001-900008': ne}):
            self.assertIn('три місяці минули', odne('Oldman v. Spain, no. 600/80, 1 May 1987')[1])
            # № 606: резолюція Комітету міністрів за тією самою заявою, пізніша за рішення, — рішення остаточне
            self.assertEqual(odne('Pryklad v. Ukraine, no. 500/14, 15 January 2015'), ('збіг', ''))
            self.assertEqual(odne('рішення у справі «Приклад проти України» від 19 січня 2017 року, заява № 500/14'), ('збіг', ''))
            self.assertIn('названу в документі дату не звірено', odne('рішення у справі «Приклад проти України» від 15 січня 2015 року, заява № 500/14, остаточне з 15 квітня 2015 року')[1])
            # рішення палати, після якого є рішення Великої палати
            s, pr = odne('Velyko v. France, no. 700/15, 11 July 2013')
            self.assertEqual((s, pr), ('увага', 'справу передано до Великої палати: є її рішення від 23.04.2015 — посилатися на нього'))
        self.assertEqual(odne('Velyko v. France [GC], no. 700/15, 23 April 2015')[0], 'збіг')
        # напис у шапці рішення палати раніше читався як «рішення Великої палати», тобто остаточне
        napys = 'JUDGMENT STRASBOURG THIS CASE WAS REFERRED TO THE GRAND CHAMBER WHICH DELIVERED JUDGMENT IN THE CASE ON 23/04/2015'
        with mock.patch.dict(SHAPKY, {'001-900008': napys, '001-900006': napys}):
            self.assertIn('є її рішення від 23.04.2015', odne('Velyko v. France, no. 700/15, 11 July 2013')[1])
            self.assertIn('за шапкою тексту HUDOC', odne('Oldman v. Spain, no. 600/80, 1 May 1987')[1])
        self.assertEqual(p.ostatochnist(AKTY[6], [dict(tekst='GRAND CHAMBER CASE OF VELYKO v. FRANCE JUDGMENT')]), ('так', '2015-04-23'))
        with mock.patch.object(p, '_z_bazy', baza), mock.patch.object(p.H, 'rezultaty', lambda *a, **k: ([], 0)):
            p._kesh.clear()
            self.assertEqual([r['itemid'] for r in p.rezoliutsii('500/14')], ['001-900009'])                 # резолюцію за заявою № 5500/14 не взято

    def test_riadky_z_pdf(self):
        t = 'Heading\n12. The Court held so (Vyhadanko v.\nUkraine, nos. 100/10 and 200/11, § 10,\n5 March 2020) on\n12.03.2021 and\n1.5 times.\n13.See Oldman v. Spain,\nno. 600/80, § 31, 1 May 1987.\n'
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'a.txt')
            with open(f, 'w', encoding='utf-8') as h:
                h.write(t)
            bl = p.bloky(f, True)
            self.assertEqual([b['de'] for b in bl], ['рядок 1', '§ 12', '§ 13'])
            self.assertEqual([(x['zaiavy'], x['punkty'], x['de']) for x in p.posylannia_en(bl)[0]], [(['100/10', '200/11'], [10], '§ 12'), (['600/80'], [31], '§ 13')])
            self.assertEqual(p.posylannia_en(p.bloky(f))[0], [])                 # без злиття рядків назву й номер розірвано
            b = io.StringIO()
            with mock.patch.object(p.H, 'onovyty_indeks', lambda **k: None), mock.patch.object(p.H, 'indeks_meta', lambda: {}), contextlib.redirect_stdout(b), \
                    mock.patch.object(p, 'zvirka', lambda x: dict(x, stan='збіг', akt='001-1', data='2020-03-05', url='u', pereklad='', prymitka='', nazva_hudoc='N')):
                p.main(['--dokument', f, '--out', os.path.join(d, 'z'), '--zlyty-riadky'])
            self.assertIn('Посилань: 2', b.getvalue())
            self.assertNotIn('Без повного перекладу', b.getvalue())


if __name__ == '__main__':
    unittest.main()
