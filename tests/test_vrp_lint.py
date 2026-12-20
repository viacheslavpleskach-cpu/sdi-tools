"""Офлайн-тести vrp_lint.py: нумерація абзаців і пунктів, ручний розрив рядка, D11–D13 (без мережі й LibreOffice).

Автор: В'ячеслав Плескач. З 19.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
Перевіряється: «абз. N» від 0 (як paras.txt у pravky_tools.py), номер пункту з автонумерації Word, <w:br/> — не подвійний
пробіл, посилання на пункт (D11, зокрема на неіснуючий), дні між датами (D12) і підсумок «Усього» (D13) у таблиці.
"""
import os
import sys
import tempfile
import unittest
import json
import pathlib
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import vrp_lint as VL  # noqa: E402

NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
NUMBERING = (f'<w:numbering {NS}><w:abstractNum w:abstractNumId="7"><w:lvl w:ilvl="0"><w:start w:val="1"/>'
             '<w:numFmt w:val="decimal"/></w:lvl></w:abstractNum><w:num w:numId="3"><w:abstractNumId w:val="7"/></w:num></w:numbering>')


def p(text, num=False):
    ppr = '<w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="3"/></w:numPr></w:pPr>' if num else ''
    return f'<w:p>{ppr}<w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'


def tc(text):
    return f'<w:tc>{p(text)}</w:tc>'


def tr(*cells):
    return '<w:tr>' + ''.join(tc(c) for c in cells) + '</w:tr>'


def docx(body, folder):
    path = os.path.join(folder, 't.docx')
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('word/document.xml', f'<w:document {NS}><w:body>{body}</w:body></w:document>')
        z.writestr('word/numbering.xml', NUMBERING)
    return path


class TestVrpLint(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_numeracia_i_posylannia(self):
        body = (p('ВИСНОВОК') + p('Перший пункт.', True) + p('Другий пункт.', True) +
                p('Як зазначено в пункті 1 цього висновку, а також у пункті 9 цього висновку.', True))
        paras, hits, inq, dch = VL.run(docx(body, self.tmp.name))
        self.assertEqual([x[3] for x in paras], [None, 1, 2, 3])
        d11 = [d for r, _, d in dch if r == 'D11']
        self.assertTrue(any(d.startswith('абз. 3 (п. 3)') and '→ п. 1 (абз. 1)' in d for d in d11), d11)
        self.assertTrue(any('пункт 9, якого в документі немає' in d for d in d11), d11)

    def test_rozryv_riadka_ne_podviinyi_probil(self):
        body = ('<w:p><w:r><w:t xml:space="preserve">надійшла </w:t></w:r><w:r><w:br/><w:t>9 листопада.</w:t></w:r></w:p>' +
                p('надійшла  9 листопада.'))
        paras, hits, inq, dch = VL.run(docx(body, self.tmp.name))
        t16 = [it for k, v in hits.items() if k[0] == 'T16' for it in v]
        self.assertEqual([loc for loc, _, _ in t16], ['абз. 1'], t16)   # лише справжній подвійний пробіл, від 0

    def test_tablytsia_dni_i_pidsumok(self):
        tbl = ('<w:tbl>' + tr('Дата виїзду', 'Тривалість (кількість днів)', 'Дата в’їзду') +
               tr('06.08.2024', '12', '18.08.2024') + tr('14.01.2025', '10', '25.01.2025') +
               tr('Усього:', '23', '') + '</w:tbl>')
        paras, hits, inq, dch = VL.run(docx(p('Таблиця:') + tbl, self.tmp.name))
        d12 = [d for r, _, d in dch if r == 'D12']
        d13 = [d for r, _, d in dch if r == 'D13']
        self.assertEqual(len(d12), 1, d12)          # 14.01 → 25.01 = 11, а не 10
        self.assertIn('рядок 3', d12[0])
        self.assertEqual(len(d13), 1, d13)          # 12 + 10 = 22 ≠ 23
        self.assertIn('сумі рядків вище (22)', d13[0])

    def test_tablytsia_bez_pomylok(self):
        tbl = ('<w:tbl>' + tr('Дата', 'Інтервал (днів)', 'Дата') + tr('16.06.2025', '9', '25.06.2025') +
               tr('Усього', '9', '') + '</w:tbl>')
        paras, hits, inq, dch = VL.run(docx(tbl, self.tmp.name))
        self.assertFalse([d for r, _, d in dch if r in ('D12', 'D13')])


class TestStresTest(unittest.TestCase):
    """1.1 (19.12.2026): знахідки стрес-тесту скіла і звід v5.8."""

    def ids(self, text):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 't.txt')
            with open(f, 'w', encoding='utf-8') as fh:
                fh.write(text)
            _paras, hits, inq, _dch = VL.run(f)
        return {k[0] for k in hits}, {k[0] for k in inq}

    def test_statti_z_indeksom_ne_diapazon(self):
        self.assertNotIn('T04', self.ids('Порушено статтю 172-6 КУпАП і статтю 366-2 КК України.')[0])
        self.assertIn('T04', self.ids('Події відбулися у 2023-2025 роках.')[0])

    def test_slovo_z_velykoi(self):
        h = self.ids('Даний висновок зроблено. Згідно закону суд діяв.')[0]
        self.assertIn('L024', h)
        self.assertTrue(any(i.startswith('L') and i != 'L024' for i in h), h)

    def test_iz_na_pochatku_rechennia(self):
        self.assertIn('M13', self.ids('Суд розглянув. З того самого листа видно, що строк сплив.')[0])

    def test_korotka_tsytata_zakhyshchena(self):
        h, q = self.ids('Суд зазначив: «даний позов підлягає задоволенню».')
        self.assertNotIn('L024', h)
        self.assertIn('L024', q)

    def test_o_ob(self):
        self.assertNotIn('M14', self.ids('Засідання почалося о 08:30 і о 01:15.')[0])
        self.assertIn('M14', self.ids('Засідання почалося о 11:30.')[0])
        self.assertIn('M14', self.ids('Засідання почалося об 08:30.')[0])

    def test_iz_pershoho_sichnia(self):
        self.assertIn('M16', self.ids('Мораторій діяв у період з 1 січня до 12 січня 2007 року.')[0])

    def test_zokrema_i_skarga_suddi(self):
        self.assertNotIn('P03', self.ids('У постанові, зокрема, зазначено таке.')[0])
        self.assertNotIn('V08', self.ids('Вища рада правосуддя розглянула справу за скаргою судді на рішення палати.')[0])
        self.assertIn('V08', self.ids('Скаржник у скарзі просив притягнути особу.')[0])

    def test_oficiini_nazvy(self):
        h = self.ids('Європейський суд з прав людини у справі «Бурдов проти Росії» констатував порушення.')[0]
        self.assertNotIn('V01', h)
        self.assertNotIn('M11', h)

    def test_dopovidacha_i_rymski_tsyfry(self):
        h = self.ids('Розглянувши висновок доповідача – дисциплінарного інспектора Вищої ради правосуддя. Закон № 1402-УП.')[0]
        self.assertIn('V23', h)
        self.assertIn('T28', h)          # 1.4: «УП» — не двійник, звірка без розшифровки
        self.assertNotIn('T27', h)
        self.assertNotIn('T27', self.ids('Закон України № 1402-VIII.')[0])



class TestKontrolnyiTekst26(TestStresTest):
    """1.3 (20.12.2026): контрольний текст «Тест_ВРП_26» — пастки, де правило зводу v5.9 не діє, і де діє."""

    def lid(self, phrase):
        """Номер правила LEX за фрагментом його шаблону (номери L… залежать від порядку в LEX)."""
        for k, (rx, _d, _s) in enumerate(VL.LEX, 1):
            if phrase in rx:
                return 'L%03d' % k
        raise AssertionError(phrase)

    def test_poza_rozumnym_sumnivom(self):
        # 1.4 (звід v5.10, Р-02): заміни «очевидно» немає взагалі — правило вимкнено зі збереженням номера
        lid = self.lid('поза розумним')
        self.assertNotIn(lid, self.ids('Представник порівняв стандарт доказування поза розумним сумнівом зі стандартом чітких доказів.')[0])
        self.assertNotIn(lid, self.ids('Суддя поза розумним сумнівом знав про строк.')[0])

    def test_z_momentu(self):
        # 1.4 (звід v5.10, Р-03): «з моменту» → «з дня» не пропонується
        lid = self.lid('з моменту')
        self.assertNotIn(lid, self.ids('Заборона діяла з моменту постановлення ухвали о 16:00, а дія відбулася о 09:00 того дня.')[0])
        self.assertNotIn(lid, self.ids('Строк обчислюється з моменту постановлення ухвали.')[0])

    def test_mety_i_zavdan(self):
        lid = self.lid('мети і завдань')
        self.assertNotIn(lid, self.ids('Комісія обговорила визначення мети і завдань перевірки. Перелік містив три завдання.')[0])
        self.assertIn(lid, self.ids('Комісія обговорила визначення мети і завдань перевірки.')[0])
        opys = [r[3] for r in VL.R if r[0] == lid][0]
        self.assertNotIn('→', opys)       # 1.4: без напрямку заміни, лише запит на перевірку числа

    def test_i_pered_i(self):
        # 1.4 (звід v5.10, Р-16): у парному «як …, так і» сполучник не змінюється — ні «й», ні «та»
        h = self.ids('Суд заслухав як заявника, так і інших учасників.')[0]
        self.assertNotIn('M09b', h)
        self.assertNotIn('M09', h)
        h = self.ids('Він перебуває і інше майно. Суд витребував документи і інформацію.')[0]
        self.assertIn('M09b', h)
        self.assertIn('M09', h)
        self.assertIn('M09', self.ids('Шкода для здоров’я і майна.')[0])

    def test_rymski_tsyfry_bez_pidkazky_viii(self):
        # 1.4: жодної розшифровки «УП» в описах — ні VII, ні VIII
        for rid in ('T27', 'T28'):
            opys = [r[3] for r in VL.R if r[0] == rid][0]
            self.assertNotIn('VIII', opys)
            self.assertNotIn('VII»', opys)
            self.assertNotIn('«УП» →', opys)

    def test_odnoridni_prysudky_pidkazka(self):
        lid = self.lid('(?:було|були|був|була|буде|будуть)')
        opys = [r[3] for r in VL.R if r[0] == lid][0]
        self.assertIn('і їх повернуто', opys)
        self.assertIn(lid, self.ids('Повістки не були вручені й повернулися до суду.')[0])



class TestPovtornyiAudyt(TestStresTest):
    """1.4 (20.12.2026): повторний зовнішній аудит — діагностика check_vrp.py (20 рядків), цитати, номери L…."""

    PROBY = [
        'Скаржник повідомив про можливе вчинення злочину.',
        'Суд заслухав як заявника, так і інших учасників справи.',
        'Суд, однак, не врахував висновку.',
        'Закон України № 1402-УП.',
        'Закон України № 2825-ІХ.',
        'Порушення слід установити поза розумним сумнівом.',
        'Строк обчислюють з моменту вручення повідомлення.',
        'Комісія перейшла до визначення мети і завдань перевірки.',
        'Перелік містить три завдання.',
        'Суд процитував: «Так і інших».',
        'У тексті зазначено: «З моменту».',
        'Закон України № 1402-УШ.',
        'Закон України № 1402-VІІІ.',
        'Закон України № 1402-УІІІ.',
        'Автор дослівно зазначив: «У цій справі',
        'з моменту отримання заяви',
        'повноваження припинилися».',
        'Закон України № 1234-С.',
        'У протоколі зафіксовано: «В подальшому».',
        'В подальшому суд оголосив перерву.',
    ]

    def zvit(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'p.txt')
            pathlib.Path(f).write_text('\n'.join(self.PROBY), encoding='utf-8')
            paras, hits, inq, dch = VL.run(f)
        po_riadkah = {}
        for (rid, *_r), v in hits.items():
            for loc, _f, _m in v:
                po_riadkah.setdefault(int(loc.split()[1]) + 1, set()).add(rid)
        return po_riadkah, dict(VL.run.korotki), dch

    def test_diahnostyka_audytora(self):
        r, kor, dch = self.zvit()
        lid = lambda ph: next('L%03d' % k for k, (rx, _d, _s) in enumerate(VL.LEX, 1) if ph in rx)
        self.assertEqual(r.get(1, set()), set())                         # можливе — без підказки
        self.assertEqual(r.get(2, set()), set())                         # як …, так і
        self.assertEqual(r.get(3, set()), set())                         # «Суд, однак,» — вставне слово
        for n in (4, 12, 14, 18):
            self.assertIn('T28', r.get(n, set()), n)
            self.assertNotIn('T27', r.get(n, set()), n)
        for n in (5, 13):
            self.assertIn('T27', r.get(n, set()), n)
        self.assertNotIn(lid('поза розумним'), r.get(6, set()))
        self.assertNotIn(lid('з моменту'), r.get(7, set()))
        for n in (10, 11, 15, 16, 17, 19):
            self.assertEqual(r.get(n, set()) - {'T03'}, set(), n)
        self.assertIn(lid('подальшому'), r.get(20, set()))             # позитивний контроль поза цитатою
        self.assertIn('M05', r.get(20, set()))
        self.assertTrue(any(k[0] == lid('подальшому') for k in kor))   # «В подальшому» в лапках — у розділі ручної перевірки
        self.assertFalse([d for d in dch if d[0] == 'D14'])

    def test_tsytata_na_kilka_abzatsiv(self):
        sp, vidkr = VL.quote_spans('Автор зазначив: «У цій справі', [], 3)
        self.assertTrue(vidkr)
        sp, vidkr = VL.quote_spans('з моменту отримання заяви', [], 3, True)
        self.assertEqual((sp, vidkr), ([(0, 25)], True))
        sp, vidkr = VL.quote_spans('припинилися». В подальшому суд', [], 3, True)
        self.assertEqual(sp, [(0, 12)])
        self.assertFalse(vidkr)
        self.assertFalse(VL.inq(sp, 15, 27))

    def test_nezakryta_lapka(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'p.txt')
            pathlib.Path(f).write_text('\n'.join(['Він написав: «Помилка без закриття'] + ['В подальшому суд вирішив.'] * 20), encoding='utf-8')
            paras, hits, inq, dch = VL.run(f)
        self.assertTrue([x for x in dch if x[0] == 'D14'])
        # 1.4.1 (приймання аудитора): після D14 текст не вважається гарантовано авторським — ручна перевірка
        self.assertFalse(any(k[0] == 'M05' for k in hits))
        self.assertTrue(any(k[0] == 'M05' for k in VL.run.nevyzn))

    def test_m06_za_zvukom_142(self):
        """1.4.2: «вже / уже» — лише невідповідність звуку; «вже» після голосного (тест B, B07) не позначається."""
        self.assertNotIn('M06', self.ids('Повідомлення надійшло вже після відправлення товару.')[0])
        self.assertNotIn('M06', self.ids('Суд уже розглянув справу.')[0])
        self.assertIn('M06', self.ids('Суд вже розглянув справу.')[0])
        self.assertIn('M06', self.ids('Вже наступного дня скарга надійшла.')[0])
        self.assertIn('M06', self.ids('Справу було уже розглянуто.')[0])

    def test_l127_vkliuchno_v_duzhkakh_142(self):
        lid = next('L%03d' % k for k, (rx, _d, _s) in enumerate(VL.LEX, 1) if rx == r'\bвключно\b')
        self.assertNotIn(lid, self.ids('Акт діє з 12 лютого до 18 лютого (включно).')[0])
        self.assertIn(lid, self.ids('Акт діє з 12 лютого до 18 лютого включно.')[0])

    def test_nomery_L_stabilni(self):
        znimok = json.loads(pathlib.Path(os.path.dirname(__file__), 'dani', 'vrp_lint_lex_1.3.json').read_text(encoding='utf-8'))['lex']
        teper = {'L%03d' % k: rx for k, (rx, _d, _s) in enumerate(VL.LEX, 1)}
        self.assertEqual(teper, znimok)                                  # жоден рядок LEX не зсунуто й не змінено
        diiut = {r[0] for r in VL.R}
        for k in VL.VYMKNENO:
            self.assertNotIn('L%03d' % k, diiut)

    def test_absoliutna_bilshist(self):
        lid = next('L%03d' % k for k, (rx, _d, _s) in enumerate(VL.LEX, 1) if 'абсолютна більшість' in rx)
        self.assertNotIn(lid, self.ids('Статут вимагав абсолютної більшості голосів. Потрібна абсолютна більшість від складу ради.')[0])
        self.assertIn(lid, self.ids('Абсолютна більшість учасників погодилася.')[0])

    def test_p03_funktsiia(self):
        self.assertNotIn('P03', self.ids('Суд, однак, не врахував висновку.')[0])
        self.assertIn('P03', self.ids('Скаржник просив надати документи, однак, відповіді не отримав.')[0])
        opys = [r[3] for r in VL.R if r[0] == 'P03'][0]
        self.assertIn('функц', opys)

    def test_t27_ne_chipaie_vr_i_spravy(self):
        h = self.ids('Конституція України № 254к/96-ВР. Закон № 80/94-ВР. Справа № 11-125сап20. Скарга № Ж-3399/3/7-26.')[0]
        self.assertNotIn('T27', h)
        self.assertNotIn('T28', h)


class TestPdfAbzatsy(unittest.TestCase):
    """1.2 (19.12.2026): абзаци PDF з рядків за версткою (без PDF-файла — рядки підставляються)."""

    def abz(self, rows):
        stare = VL._riadky_pdf
        VL._riadky_pdf = lambda path: (rows, True)
        try:
            return VL.paras_pdf('x.pdf')
        finally:
            VL._riadky_pdf = stare

    def test_skleiuvannia(self):
        rows = [
            (0, 300, 306, 30, '2', []),                                   # номер сторінки
            (0, 85, 566, 70, 'недбалості незазначення в судовому рішенні мотивів прийняття', []),
            (0, 85, 566, 86, 'аргументів сторін щодо суті спору; допущення поведінки, що пору-', []),
            (0, 85, 300, 102, 'шує звання судді.', [(4, 10)]),
            (0, 121, 566, 118, '4. Копію ухвали Третьої Дисциплінарної палати Вищої ради', []),
            (0, 85, 566, 134, 'правосуддя надіслано судді листом від 27 серпня 2026 року, а копію', []),
            (1, 85, 566, 70, 'скарги — скаржниці листом від того самого дня і за тим самим номером.', []),
            (1, 85, 200, 86, 'Кінець абзацу.', []),
        ]
        p = self.abz(rows)
        self.assertEqual(len(p), 2, [x[0] for x in p])
        self.assertTrue(p[0][0].startswith('недбалості'))
        self.assertIn('порушує звання', p[0][0])
        self.assertTrue(p[1][0].startswith('4. Копію'))
        self.assertIn('а копію скарги', p[1][0])
        a, b = p[0][1][0]
        self.assertEqual(p[0][0][a:b], 'звання')

    def test_skleity_defis(self):
        self.assertEqual(VL._skleity('справу № 15-', '26')[0], 'справу № 15- 26')
        self.assertEqual(VL._skleity('пору-', 'шує')[0], 'порушує')


if __name__ == '__main__':
    unittest.main()


class TestPryimannia141(unittest.TestCase):
    """1.4.1: контрольні випадки приймання аудитора (verify.py, 20.12.2026)."""

    RIADKY = ['Номер справи № 123-ІХ/2024.', 'Вхідний № 123-ІХ-25.', 'Закон України № 123-ІХ.',
              'Акт: «Він передав «лист', 'до архіву» вчора. В подальшому роботу продовжено».',
              'У відповіді зазначено: "В подальшому не надходило".', 'В подальшому заяву повернули.',
              'Додати або опис, або витяг.', 'Вхідний № 77-ІХ без назви акта.',
              'Заява: “В подальшому прошу розглядати без мене”.', 'Він написав: "В подальшому не надходило.',
              'Додати опис, або витяг.']

    def setUp(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'p.txt')
            pathlib.Path(f).write_text('\n'.join(self.RIADKY), encoding='utf-8')
            _p, self.hits, self.inq, self.dch = VL.run(f)
        self.nev = dict(VL.run.nevyzn)

    def ye(self, rid, i, de=None):
        de = self.hits if de is None else de
        return any(k[0] == rid and any(x[0].split()[1] == str(i) for x in v) for k, v in de.items())

    def test_t27_tsilyi_token_i_typ(self):
        self.assertFalse(self.ye('T27', 0) or self.ye('T28', 0))
        self.assertFalse(self.ye('T27', 1) or self.ye('T28', 1))
        self.assertTrue(self.ye('T27', 2))
        self.assertTrue(self.ye('T28', 8))     # двійники, але закону не видно — звірка, не заміна
        self.assertFalse(self.ye('T27', 8))

    def test_vkladeni_lapky_mizh_abzatsamy(self):
        self.assertFalse(self.ye('L005', 4))

    def test_priami_i_angliiski_lapky(self):
        self.assertFalse(self.ye('L005', 5))
        self.assertFalse(self.ye('L005', 9))
        self.assertTrue(self.ye('L005', 6))    # позитивний контроль
        self.assertTrue(self.ye('L005', 10, self.nev))   # неспарена пряма лапка — невизначена межа
        self.assertFalse(self.ye('L005', 10))

    def test_p06(self):
        self.assertFalse(self.ye('P06', 7))
        self.assertTrue(self.ye('P06', 11))
