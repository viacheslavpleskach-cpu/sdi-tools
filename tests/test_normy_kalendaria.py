"""Офлайн-тести normy_kalendaria.py (реєстр пропозицій СДІ, № 511). Автор: В'ячеслав Плескач. Справи й акти вигадані."""
import contextlib
import csv
import datetime as dt
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

KORIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KORIN)
import normy_kalendaria as n  # noqa: E402

try:
    import openpyxl
except ImportError:
    openpyxl = None

NPA = os.path.join(KORIN, 'skills', 'npa-redaktsii', 'scripts', 'skrypty')
D = dt.date


def odyn(norma, arkush='', nayavni=()):
    return [(a, n.pidpys(o)) for a, o, _ in n.rozibraty(norma, arkush, nayavni)[0]]


class Rozbir(unittest.TestCase):
    def test_statti_i_chastyny(self):
        self.assertEqual(odyn('Ст. 43, 63 Закону № 2262-XII; ст. 7 КАС'), [('2262-12', 'ст. 43'), ('2262-12', 'ст. 63'), ('2747-15', 'ст. 7')])
        self.assertEqual(odyn('Ч. 2 ст. 122, ч. 3 ст. 123 КАС'), [('2747-15', 'ч. 2 ст. 122'), ('2747-15', 'ч. 3 ст. 123')])
        self.assertEqual(odyn('П. 3 ч. 1 ст. 45 Закону № 1058-IV'), [('1058-15', 'п. 3 ч. 1 ст. 45')])
        self.assertEqual(odyn('Ч. 5, 6 ст. 37 Закону № 2232-XII'), [('2232-12', 'ч. 5, 6 ст. 37')])

    def test_podatkovyi_kodeks(self):
        self.assertEqual(odyn('П. 44.5, 44.6 ПК'), [('2755-17', 'п. 44.5'), ('2755-17', 'п. 44.6')])
        self.assertEqual(n.rozibraty('Пп. 80.2.5 ПК')[0][0][1]['st'], '80')
        self.assertEqual(odyn('П. 52-1, 69 підрозд. 10 розд. XX ПК'), [('2755-17', 'п. 52-1 підрозд. 10 розд. XX'), ('2755-17', 'п. 69 підрозд. 10 розд. XX')])
        self.assertEqual(odyn('Пп. 129.1.1 ПК; з 01.01.2021 – пп. 129.1.2'), [('2755-17', 'п. 129.1.1'), ('2755-17', 'п. 129.1.2')])

    def test_pidzakonni(self):
        self.assertEqual(odyn('П. 9 Порядку № 850 у попередній редакції'), [('850-2015-п', 'п. 9')])
        self.assertEqual(odyn('Пп. 6 п. 2 постанови КМУ № 209 від 25.02.2025'), [('209-2025-п', 'п. 2')])
        self.assertEqual(len(odyn('Пп. 12–19 Порядку № 1165')), 8)
        self.assertEqual([x[0] for x in odyn('Постанови КМУ № 713, 118, 168')], ['713-2021-п', '118-2022-п', '168-2023-п'])
        self.assertEqual(odyn('Постанова КМУ № 168')[0][0], '168-2022-п')
        self.assertEqual(n.rozibraty('П. 4 постанови КМУ № 704')[0][0][1]['chast'], 'постанова')
        self.assertEqual(n.rozibraty('П. 5 Порядку № 1078')[0][0][1]['chast'], 'порядок')

    def test_diapazon_z_defisom(self):
        self.assertEqual(n.rozghornuty('144-1–144-3'), ['144-1', '144-2', '144-3'])

    def test_redaktsiia_ne_okremyi_akt(self):
        self.assertEqual(odyn('Ч. 3 ст. 87 Закону № 889-VIII у редакції Закону № 1285-IX'), [('889-19', 'ч. 3 ст. 87')])
        self.assertEqual(odyn('Ст. 126, 129 ГПК (аналоги ст. 134, 139 КАС)'), [('1798-12', 'ст. 126'), ('1798-12', 'ст. 129')])

    def test_typovyi_akt_arkusha(self):
        self.assertEqual(odyn('Ст. 54 у редакції Закону № 1584-IX', 'Чорнобильці'), [('796-12', 'ст. 54')])
        self.assertEqual(odyn('П. 2 постанови КМУ № 118; ч. 7 ст. 43', 'Пенсії військових'), [('118-2022-п', 'п. 2'), ('2262-12', 'ч. 7 ст. 43')])

    def test_rishennia_ksu_i_spysky_propuskaiutsia(self):
        self.assertEqual(n.rozibraty('Ст. 62 Закону № 1788-XII; список № 1; рішення КСУ від 23.01.2020 № 1-р/2020'),
                         ([('1788-12', {'st': '62'}, '1788-XII')], []))

    def test_nerozpiznane_nazvano(self):
        self.assertEqual(n.rozibraty('Порядок № 99999; Інкотермс')[1], ['№ 99999', 'Інкотермс'])


class Daty(unittest.TestCase):
    def test_period(self):
        self.assertEqual(n.period('до 18.05.2024'), (None, D(2024, 5, 18)))
        self.assertEqual(n.period('з 24.02.2022'), (D(2022, 2, 24), None))
        self.assertEqual(n.period('01.01.2023 – 31.12.2023'), (D(2023, 1, 1), D(2024, 1, 1)))
        self.assertEqual(n.period('увесь період'), (None, None))

    def test_vidlik(self):
        r = {'data': D(2026, 3, 1), 'sprava': '999/12345/22', 'period': 'увесь період'}
        self.assertEqual(n.vidlik(r, '2262-12'), D(2022, 12, 31))
        self.assertEqual(n.vidlik(r, '2747-15'), D(2026, 3, 1))
        self.assertEqual(n.vidlik(dict(r, period='з 01.06.2025'), '2262-12'), D(2025, 6, 1))
        self.assertIsNone(n.vidlik(dict(r, data=None), '2262-12'))


class Teksty(unittest.TestCase):
    def test_punkt_z_pidpunktamy(self):
        t = ['68. Інше.', '69. Установити:', 'абзац', '69.1. Перше.', '69-1. Сусідній.', '70. Далі.']
        self.assertEqual(n.bloky(t, '69'), t[1:4])
        self.assertIsNone(n.bloky(t, '7'))

    def test_postanova_i_poriadok(self):
        t = ['1. Затвердити Порядок.', '2. Набирає чинності.', 'ЗАТВЕРДЖЕНО', 'ПОРЯДОК', '1. Цей Порядок.', '2. Виплата.', 'Додаток 1', '2. Рядок додатка.']
        self.assertEqual(n.bloky(n.chastyna_aktu(t, 'постанова'), '2'), ['2. Набирає чинності.'])
        self.assertEqual(n.bloky(n.chastyna_aktu(t, 'порядок'), '2'), ['2. Виплата.'])

    def test_poznachky_nechynnoho(self):
        self.assertEqual(n.bez_poznachok(['/*Стаття 2. Назва', '1. Текст*/']), ['Стаття 2. Назва', '1. Текст'])

    def test_fragment_bez_prymitok(self):
        self.assertEqual(n.fragment(['1. Строк – місяць.'], ['1. Строк – три місяці.', '{Частина в редакції Закону № 1-IX}']),
                         ('1. Строк – місяць.', '1. Строк – три місяці.'))


ST_A = ['Стаття 1. Мета', '1. Закон визначає мету.', 'Стаття 2. Допомога', '1. Допомогу платять щомісяця.', '2. Строк звернення – один місяць.',
        'Стаття 3. Спори', 'Спори вирішує суд.']


@unittest.skipUnless(openpyxl, 'openpyxl')
class Naskriz(unittest.TestCase):
    """Штучний архів: акт 9999-20 (Закон № 9999-IX) з редакціями 2020, 2023, 2025 і 2027 років."""

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = self.t.name
        self.npa = os.path.join(self.d, 'npa')
        shutil.copytree(NPA, os.path.join(self.npa, 'skrypty'), ignore=shutil.ignore_patterns('__pycache__'))
        red = {'20200101': (ST_A, '9999-IX'), '20230101': ([x.replace('щомісяця', 'щокварталу') for x in ST_A], '1111-IX'),
               '20250601': ([x.replace('один місяць', 'три місяці') for x in ST_A], '2222-IX')}
        red['20250601'] = ([x.replace('щомісяця', 'щокварталу') for x in red['20250601'][0]], '2222-IX')
        red['20260301'] = (red['20250601'][0][:-1] + ['Спори вирішує суд. {Статтю 3 визнано такою, що не відповідає Конституції України (є неконституційною), '
                           'згідно з Рішенням Конституційного Суду № 9-р/2026 від 01.03.2026}'], '9-р/2026')
        red['20270101'] = ([x.replace('щокварталу', 'щороку') for x in red['20260301'][0]], '3333-IX')
        teka = os.path.join(self.npa, 'akty', '9999-20')
        os.makedirs(os.path.join(teka, 'red'))
        for e, (rr, _) in red.items():
            with open(os.path.join(teka, 'red', f'{e}.txt'), 'w', encoding='utf-8') as f:
                f.write('\n'.join(rr) + '\n')
        with open(os.path.join(teka, 'kartka.json'), 'w', encoding='utf-8') as f:
            json.dump({'nreg': '9999-20', 'nazva': 'Про вигадану допомогу', 'stan': 'Чинний', 'rezhym': 'povna', 'perevireno': '2026-12-20T04:00:00+00:00',
                       'redaktsii': [{'ed': e, 'data': f'{e[6:]}.{e[4:6]}.{e[:4]}', 'data_na_saiti': '', 'umovna': False, 'opys': '', 'pidstava': [p], 'tekst': True}
                                     for e, (_, p) in red.items()], 'podii': []}, f, ensure_ascii=False)
        with open(os.path.join(self.npa, 'perelik_aktiv.csv'), 'w', encoding='utf-8') as f:
            f.write('nreg;skorocheno;nazva;rezhym;aliasy;vysnovkiv;prymitka\n9999-20;Закон про допомогу;Про вигадану допомогу;povna;;0;\n'
                    '8888-20;Закон у черзі;Про інше;povna;;0;\n')

    def tearDown(self):
        self.t.cleanup()

    def tablytsia(self, riadky, redaktsii=()):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Соціальний захист'
        ws.append(['№', 'Тема', 'Питання', 'Період', 'Норма і редакція', 'Позиція ВС', 'Дата', 'Справа №', 'Склад суду', 'Посилання', 'Стан', 'Що змінилося, ризик'])
        for i, (norma, data, spr, per, ryzyk) in enumerate(riadky, 1):
            ws.append([i, 'Т', f'Питання {i}', per, norma, 'Так', data, spr, 'колегія', '', 'чинна', ryzyk])
        w2 = wb.create_sheet('Редакції норм')
        w2.append(['Дата', 'Норма', 'Зміна'])
        for x in redaktsii:
            w2.append(list(x))
        w3 = wb.create_sheet('Розбіжності')
        w3.append(['№', 'Питання', 'Позиція ВС'])
        w3.append([1, 'Не читати', 'Ст. 2 Закону № 9999-IX'])
        f = os.path.join(self.d, 'k.xlsx')
        wb.save(f)
        return f

    def zapusk(self, tabl, *a, na='2026-12-26'):
        v, p = io.StringIO(), io.StringIO()
        out = os.path.join(self.d, 'n')
        with contextlib.redirect_stdout(v), contextlib.redirect_stderr(p):
            kod = n.main(['--tablytsia', tabl, '--npa', self.npa, '--na', na, '--out', out, *a])
        if kod:
            return kod, p.getvalue(), []
        with open(out + '.tsv', encoding='utf-8') as f:
            z = list(csv.DictReader(f, delimiter='\t'))
        with open(out + '.md', encoding='utf-8') as f:
            return kod, f.read(), z

    @staticmethod
    def korotko(z):
        return [(x['nomer'], x['data_zminy'], x['rozdil'], x['vyd']) for x in z]

    def test_pislia_do_i_insha_chastyna(self):
        t = self.tablytsia([('Ч. 2 ст. 2 Закону № 9999-IX', D(2024, 5, 1), '999/1/22', '', ''),
                            ('Ч. 1 ст. 2 Закону № 9999-IX', D(2024, 5, 1), '999/2/22', '', '')])
        kod, md, z = self.zapusk(t, '--napered', '0')
        self.assertEqual(kod, 0)
        self.assertEqual(self.korotko(z), [('1', '2023-01-01', 'інша частина', 'інша частина'), ('1', '2025-06-01', 'після ВС', 'змінено'),
                                           ('2', '2023-01-01', 'до ВС', 'змінено'), ('2', '2025-06-01', 'інша частина', 'інша частина')])
        self.assertIn('(2222-IX)', md)
        self.assertIn('три місяці', md)

    def test_maibutnia_i_vid(self):
        t = self.tablytsia([('Ст. 2 Закону № 9999-IX', D(2024, 5, 1), '999/1/22', '', '')])
        self.assertEqual(self.korotko(self.zapusk(t, '--vid', '2026-12-01')[2]), [('1', '2027-01-01', 'майбутня', 'змінено')])
        self.assertEqual(self.zapusk(t, '--vid', '2026-12-01', '--napered', '3')[2], [])

    def test_prymitka_pro_diiu(self):
        t = self.tablytsia([('Ст. 3 Закону № 9999-IX', D(2024, 5, 1), '999/1/22', '', '')])
        kod, md, z = self.zapusk(t)
        self.assertEqual([(x['data_zminy'], x['zakony'], x['vyd']) for x in z], [('2026-03-01', '№ 9-р/2026', 'примітка про дію норми')])

    def test_vrakhovano(self):
        t = self.tablytsia([('Ч. 2 ст. 2 Закону № 9999-IX', D(2024, 5, 1), '999/1/22', '', 'З 01.06.2025 строк інший'),
                            ('Ч. 2 ст. 2 Закону № 9999-IX', D(2024, 5, 1), '999/2/22', '', 'Закон № 2222-IX збільшив строк'),
                            ('Ч. 2 ст. 2 Закону № 9999-IX', D(2024, 5, 1), '999/3/22', 'до 01.06.2025', '')])
        z = [x for x in self.zapusk(t, '--napered', '0')[2] if x['data_zminy'] == '2025-06-01']
        self.assertEqual([x['vrakhovano'] for x in z], ['названо в рядку', 'названо в рядку', 'період рядка закінчується раніше'])
        t = self.tablytsia([('Ч. 2 ст. 2 Закону № 9999-IX', D(2024, 5, 1), '999/1/22', '', '')], [('01.06.2025', 'Ст. 2 Закону № 9999-IX', 'Строк')])
        self.assertEqual([x['vrakhovano'] for x in self.zapusk(t, '--napered', '0')[2] if x['data_zminy'] == '2025-06-01'], ['названо на аркуші «Редакції»'])

    def test_ne_perevireno_nazvano(self):
        t = self.tablytsia([('Ст. 2 Закону № 8888-IX', D(2024, 5, 1), '999/1/22', '', ''), ('Ст. 5 Закону № 7777-IX', D(2024, 5, 1), '999/2/22', '', ''),
                            ('Ст. 77 Закону № 9999-IX', D(2024, 5, 1), '999/3/22', '', ''), ('Ст. 2 Закону № 9999-IX', None, '', '', ''),
                            ('Закон № 9999-IX', D(2024, 5, 1), '999/4/22', '', '')])
        kod, md, z = self.zapusk(t)
        self.assertEqual(z, [])
        for x in ('у черзі архіву НПА', 'акта немає в архіві НПА', 'не знайдено в тексті акта', 'немає дати постанови', '9999-20 — 3, остання 01.03.2026'):
            self.assertIn(x, md)

    def test_pomylka_pereliku_i_brak_danykh(self):
        t = self.tablytsia([('Ст. 2 Закону № 9999-IX', D(2024, 5, 1), '999/1/22', '', '')])
        with open(os.path.join(self.npa, 'perelik_aktiv.csv'), 'a', encoding='utf-8') as f:
            f.write('850-2015-п;Постанова КМУ № 850;Про зовсім інше;povna;;0;\n')
        kod, err, _ = self.zapusk(t)
        self.assertEqual(kod, 2)
        self.assertIn('ПОМИЛКА ПЕРЕЛІКУ', err)
        shutil.rmtree(os.path.join(self.npa, 'akty'))
        self.assertEqual(self.zapusk(t)[0], 2)
        self.assertEqual(self.zapusk(os.path.join(self.d, 'немає.xlsx'))[0], 2)


if __name__ == '__main__':
    unittest.main()
