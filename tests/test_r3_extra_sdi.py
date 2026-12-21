"""Додаткові тести приймання R3, синтетичні дані."""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
import datetime as dt

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import test_audyt_edrsr_raund2 as fixtures
import kesh_perevirka as cache
import stan_zvirka
import audyt_spilne


class Review(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def cases(self, records):
        x = fixtures.Audyt01StanSprav()
        x.setUp()
        self.addCleanup(x.tearDown)
        return x.zapusk([],protokoly=records)

    @unittest.skip('черга В (№ 33)')
    def test_33_appeal(self):
        r = self.cases([['2025-01-15','757/1/25','Петренко О.І.','Розподіл апеляційної скарги']])
        self.assertFalse(r.left)
        self.assertFalse(r.pending)
        self.assertEqual(r.stan,'не встановлено')

    @unittest.skip('черга В (№ 33)')
    def test_33_return(self):
        k = 'повторного автоматизованого розподілу'
        r = self.cases([['2025-01-15','757/1/25','Петренко О.І.',k],
                        ['2025-01-20','757/1/25','Вовк С.В.',k]])
        self.assertFalse(r.left)
        self.assertFalse(r.pending)

    @unittest.skip('черга В (№ 33)')
    def test_33_initials(self):
        import ukhvaly_stan_sprav as u
        self.assertFalse(u.toi_samyi_suddia('Вовк СА','Вовк С. В.'))

    def test_34_orphan(self):
        b = fixtures.Audyt02_03Spysok()
        b.setUp()
        self.addCleanup(b.tearDown)
        for day,action,case in [('2026-10-31','вихідний_знімок','753/1/26'),('2026-11-01','зникле','753/1/26'),
                                ('2026-11-22','зникле','753/2/26')]:
            fixtures.zapysaty(b.tmp.name,day+('_baseline' if '10-31' in day else '')+'.tsv.xz',
                              [fixtures.ryadok(day,action,'05.12.2026 10:00',case)])
        r = b.zapusk('--case','753/1/26','--peretyny')[0]
        self.assertEqual(r['peretyny'],'')
        self.assertIn('753/2/26',r['peretyny_bez_spilnoho_znimka'])

    def test_43_gap(self):
        for days in ({},{'2023-03-01':{'суд':1}}):
            r = stan_zvirka.zvirka([dict(id='1',sprava='1/2/23',sud='Суд',data='2023-03-01',vyd='X')],[],(),days)
            self.assertEqual(stan_zvirka.koshyk(r[0]),'не перевірено')

    @unittest.skip('черга В (№ 44)')
    def test_44_log_json(self):
        for name,txt in [('x.log','Позивач: Тестенко Тест Тестович'),('x.json','{"note":"Заявник: Тестенко Тест"}')]:
            f = self.root/name
            f.write_text(txt,encoding='utf-8')
            audyt_spilne.zneosobyty(self.root)
            self.assertNotIn('Тестенко', f.read_text(encoding='utf-8'))

    @unittest.skip('черга В (№ 44)')
    def test_44_blank_page_and_unknown(self):
        from reportlab.pdfgen.canvas import Canvas
        c = Canvas(str(self.root/'mixed.pdf'))
        c.drawString(30,50,'title')
        c.showPage()
        c.showPage()
        c.save()
        (self.root/'doc.bin').write_bytes(b'demo')
        _,files = audyt_spilne.zneosobyty(self.root)
        v,ok = audyt_spilne.vyluchyty_neperevireni(self.root,files)
        self.assertEqual(sorted(n for n,_ in v),['doc.bin','mixed.pdf'])
        self.assertFalse(ok)

    @unittest.skip('черга Б (№ 47 — інше рішення)')
    def test_47_cross_year(self):
        import duckdb
        import protokoly_indeks as p
        with duckdb.connect() as c:
            for day,judge in [('20251231','A'),('20260101','B'),('20260102','C')]:
                fields = p.P.F
                record = dict.fromkeys(fields,'')
                record.update(day_file=day,dzherelo='dsa',court_code='2606',doc_id='2' if judge=='C' else '1',
                              doc_dbid='1',case_number='757/1/25',reporting_judge=judge)
                c.execute('create or replace table x ('+', '.join(f'{x} VARCHAR' for x in fields)+')')
                c.execute('insert into x values ('+','.join('?'*len(fields))+')',[record[x] for x in fields])
                c.execute(f"copy x to '{self.root}/den_{day}.parquet'")
        a = SimpleNamespace(rik=2025,dni=str(self.root),out=str(self.root/'out'),ranishi=None,memory='1GB')
        p.cmd_rik(a)
        a.rik = 2026
        a.ranishi = str(self.root/'out'/'kliuchi_2025.parquet')
        with self.assertRaisesRegex(SystemExit,'Міжрічних повторів 1'):
            p.cmd_rik(a)

    def test_48_modified(self):
        x = self.root/'temp'
        y = self.root/'copy'
        x.write_text('{"x":1}')
        cache.pryiniaty(str(x),str(y),'json','V')
        self.assertEqual(cache.stan_keshu(str(y),'json','V')[0],cache.ZBIGAIETSIA)
        y.write_text('{"x":2}')
        self.assertEqual(cache.stan_keshu(str(y),'json','V')[0],'пошкоджений')
