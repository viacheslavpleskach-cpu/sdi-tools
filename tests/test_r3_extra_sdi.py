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
try:
    import duckdb
except ImportError:                     # з 01.01.2027 (№ 578): без пакета тести № 47 — пропуск, а не помилка
    duckdb = None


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

    def test_33_appeal(self):
        r = self.cases([['2025-01-15','757/1/25','Петренко О.І.','Розподіл апеляційної скарги']])
        self.assertFalse(r.left)
        self.assertFalse(r.pending)
        self.assertEqual(r.stan,'не встановлено')

    def test_33_return(self):
        k = 'повторного автоматизованого розподілу'
        r = self.cases([['2025-01-15','757/1/25','Петренко О.І.',k],
                        ['2025-01-20','757/1/25','Вигадько С.В.',k]])
        self.assertFalse(r.left)
        self.assertFalse(r.pending)

    def test_33_initials(self):
        import ukhvaly_stan_sprav as u
        self.assertFalse(u.toi_samyi_suddia('Вигадько СА','Вигадько С. В.'))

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

    def test_44_log_json(self):
        for name,txt in [('x.log','Позивач: Тестенко Тест Тестович'),('x.json','{"note":"Заявник: Тестенко Тест"}')]:
            f = self.root/name
            f.write_text(txt,encoding='utf-8')
            audyt_spilne.zneosobyty(self.root)
            self.assertNotIn('Тестенко', f.read_text(encoding='utf-8'))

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

    # № 47 (черга Б, рішення власника 21.12.2026): замість зупинки збірки — звірка за сумою вмісту (vmist_sha у kliuchi_РРРР).
    # Тест аудитора test_47_cross_year (очікував зупинку «Міжрічних повторів 1») переписано під цю логіку.
    def _den(self, day, recs):
        import protokoly_indeks as p
        fields = p.P.F
        with duckdb.connect() as c:
            c.execute('create or replace table x (' + ', '.join(f'{x} VARCHAR' for x in fields) + ')')
            for rec in recs:
                record = dict.fromkeys(fields, '')
                record.update(day_file=day, dzherelo='dsa', court_code='2606', doc_dbid='1', case_number='757/1/25')
                record.update(rec)
                c.execute('insert into x values (' + ','.join('?' * len(fields)) + ')', [record[x] for x in fields])
            c.execute(f"copy x to '{self.root}/den_{day}.parquet'")

    def _rik(self, rik, ranishi=None):
        import protokoly_indeks as p
        import json
        p.cmd_rik(SimpleNamespace(rik=rik, dni=str(self.root), out=str(self.root / 'out'), ranishi=ranishi, memory='1GB'))
        return json.load(open(self.root / 'out' / f'chastyna_{rik}.json', encoding='utf-8'))

    def _kliuchi(self, rik):
        with duckdb.connect() as c:
            return c.execute(f"select doc_id, day_file from read_parquet('{self.root}/out/kliuchi_{rik}.parquet') "
                             "order by doc_id").fetchall()

    @unittest.skipIf(duckdb is None, "немає duckdb")
    def test_47_identychnyi_povtor_vidkynuto(self):
        """Той самий вміст у новому році — відкинуто, як і раніше; збірка не зупиняється."""
        self._den('20251231', [dict(doc_id='1', reporting_judge='A')])
        self._den('20260101', [dict(doc_id='1', reporting_judge='A'), dict(doc_id='2', reporting_judge='C')])
        self._rik(2025)
        m = self._rik(2026, str(self.root / 'out' / 'kliuchi_2025.parquet'))
        self.assertEqual(self._kliuchi(2026), [('2', '20260101')])
        mr = m['mizhrichni']
        self.assertEqual((mr['identychnykh_vidkynuto'], mr['konfliktiv'], mr['bez_sumy_vidkynuto']), (1, 0, 0))
        self.assertEqual(mr['status'], 'перевірено')
        self.assertEqual(m['vidkynuto_bulo_v_ranishykh_rokakh'], 1)
        self.assertIn('konflikty_mizhrichni_2026.parquet', m['fajly'])

    @unittest.skipIf(duckdb is None, "немає duckdb")
    def test_47_zminenyi_vmist_konflikt(self):
        """Інший вміст у новому році — konflikty_mizhrichni, лишається пізніша версія; збірка не зупиняється."""
        self._den('20251231', [dict(doc_id='1', reporting_judge='A')])
        self._den('20260101', [dict(doc_id='1', reporting_judge='B')])
        self._rik(2025)
        m = self._rik(2026, str(self.root / 'out' / 'kliuchi_2025.parquet'))
        self.assertEqual(self._kliuchi(2026), [('1', '20260101')])
        self.assertEqual((m['mizhrichni']['konfliktiv'], m['protokoliv']), (1, 1))
        with duckdb.connect() as c:
            k = c.execute(f"select doc_id, rik_ranishe, day_file_ranishe, day_file, zalysheno, vmist_sha <> vmist_sha_ranishe "
                          f"from read_parquet('{self.root}/out/konflikty_mizhrichni_2026.parquet')").fetchall()
            sud = c.execute(f"select reporting_judge from read_parquet('{self.root}/out/sud_2026_*.parquet')").fetchall()
        self.assertEqual(k, [('1', '2025', '20251231', '20260101', 'ця збірка', True)])
        self.assertEqual(sud, [('B',)])

    @unittest.skipIf(duckdb is None, "немає duckdb")
    def test_47_staryi_rik_bez_sumy_ne_perevireno(self):
        """Покажчик року, зібраний до 1.6 (kliuchi без vmist_sha), — повтор відкинуто без звірки й позначка «не перевірено»."""
        import protokoly_indeks as p
        self._den('20251231', [dict(doc_id='1', reporting_judge='A')])
        self._den('20260101', [dict(doc_id='1', reporting_judge='B'), dict(doc_id='2', reporting_judge='C')])
        self._rik(2025)
        kl = self.root / 'out' / 'kliuchi_2025.parquet'
        with duckdb.connect() as c:
            c.execute(f"copy (select doc_dbid, doc_id, day_file from read_parquet('{kl}')) to '{self.root}/stari_2025.parquet'")
        m = self._rik(2026, str(self.root / 'stari_2025.parquet'))
        mr = m['mizhrichni']
        self.assertTrue(mr['status'].startswith(p.MR_NE_PEREVIRENO))
        self.assertEqual((mr['roky_bez_sumy'], mr['bez_sumy_vidkynuto'], mr['konfliktiv']), (['2025'], 1, 0))
        self.assertEqual(self._kliuchi(2026), [('2', '20260101')])

    @unittest.skipIf(duckdb is None, "немає duckdb")
    def test_47_suma_ne_zalezhyt_vid_porozhnoho_polia(self):
        """Порожнє поле, додане до розбору пізніше, суми вмісту не змінює."""
        import protokoly_indeks as p
        with duckdb.connect() as c:
            c.execute("create table t (a VARCHAR, b VARCHAR, nove VARCHAR)")
            c.execute("insert into t values ('1', 'x', NULL)")
            s1 = c.execute(f"select {p.vmist_sha_sql(['a', 'b'], 't')} from t").fetchone()[0]
            s2 = c.execute(f"select {p.vmist_sha_sql(['b', 'nove', 'a'], 't')} from t").fetchone()[0]
            c.execute("update t set nove = 'z'")
            s3 = c.execute(f"select {p.vmist_sha_sql(['a', 'b', 'nove'], 't')} from t").fetchone()[0]
        self.assertEqual(s1, s2)
        self.assertNotEqual(s1, s3)

    def test_48_modified(self):
        x = self.root/'temp'
        y = self.root/'copy'
        x.write_text('{"x":1}')
        cache.pryiniaty(str(x),str(y),'json','V')
        self.assertEqual(cache.stan_keshu(str(y),'json','V')[0],cache.ZBIGAIETSIA)
        y.write_text('{"x":2}')
        self.assertEqual(cache.stan_keshu(str(y),'json','V')[0],'пошкоджений')
