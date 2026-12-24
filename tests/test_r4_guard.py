"""Синтетичний контроль № 61–64 для 7175608."""
import contextlib
import io
from pathlib import Path
import unittest
import test_ukhvaly_peredacha as T


@unittest.skipIf(T.pd is None, 'потрібен pandas')
class Guard(unittest.TestCase):
    def setUp(self):
        self.x = x = T.Peredacha()
        x.setUp()
        self.addCleanup(x.doCleanups)
        self.other = x.INSHE
        self.selfrow = ('2025-01-01','1-кс-7/25',T.POCH,T.POVNYI,'')

    def rerun(self,judge='Вигадько С. В.',code=None):
        x=self.x
        paths=[Path(x.t)/(n+'.tsv') for n in 'kapc']
        for path in paths[:3]:
            df=T.pd.read_csv(path,sep='\t',dtype=str,keep_default_na=False)
            if 'judge' in df:
                df['judge']=judge
            if code and 'court_code' in df:
                df['court_code']=code
            df.to_csv(path,sep='\t',index=False)
        k,a,p,c=map(str,paths)
        with contextlib.redirect_stdout(io.StringIO()):
            x.U.run_cases([k,a,judge,c,'2025-01-31','--protokoly',p])
        return T.pd.read_csv(c,sep='\t',dtype=str).iloc[0].stan

    def test_61_illich(self):
        self.assertTrue(self.x.U.toi_samyi_suddia('Михайло Ілліч Ніколаєв','Ніколаєв М. І.'))

    def test_61_return(self):
        for z in ('','11'):
            with self.subTest(checked=z):
                self.x.stan([self.x.PERSHA,('2025-01-20','1-кс-7/25',T.POVT,'Михайло Ілліч Ніколаєв',z)])
                self.assertEqual(self.rerun('Ніколаєв М. І.'),'не встановлено')

    def test_62_future(self):
        before=self.x.stan([self.other])
        self.assertEqual(before,'незавершена')
        self.assertEqual(self.x.stan([self.other,('2025-02-01','1-кп-5/25',T.POVT,T.POVNYI,'')]),before)

    def test_62_no_date(self):
        self.assertEqual(self.x.stan([('',*self.other[1:])]),'не встановлено')

    def test_63_short(self):
        self.assertEqual(self.x.stan([('2024-12-20','1-кп/115/5/25',T.POVT,T.POVNYI,''),self.other]),'не встановлено')

    def test_63_long(self):
        self.assertEqual(self.x.stan([('2024-12-20','1-кп-5/25',T.POVT,T.POVNYI,''),
                                     (self.other[0],'1-кп/0115/5/2025',*self.other[2:])]),'не встановлено')

    def test_64_zero(self):
        self.x.stan([self.selfrow])
        self.assertEqual(self.rerun(code='000'),'не встановлено')

    def test_64_text(self):
        self.x.stan([self.other])
        self.assertEqual(self.rerun(code='ABC'),'не встановлено')

    def test_64_same_day(self):
        self.assertEqual(self.x.stan([self.selfrow,(self.selfrow[0],*self.other[1:])]),'не встановлено')

    def test_keep_first(self):
        self.assertEqual(self.x.stan([self.selfrow]),'незавершена')

    def test_keep_other(self):
        self.assertEqual(self.x.stan([self.other]),'незавершена')

    def test_keep_checked(self):
        self.assertEqual(self.x.stan([self.x.PERSHA]),'передана')
