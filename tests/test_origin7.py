import sys, unittest, tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ua_dysc as D
import ua_sait as S

class Origin(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        base=Path(td.name)
        here=patch.object(S,'HERE',td.name)
        here.start()
        self.addCleanup(here.stop)
        self.v=base/'ua_vypravlennia.csv'
        self.d=base/'ua_dubli.csv'
        self.v.write_text('id;dia;do_id;pidstava;dzherelo;skhvalyv\nA;perenapravyty;B;why;source;\n')
        self.d.write_text('id;pidpys;pidstava;dzherelo;skhvalyv\nQ;abc;why;source;\n')
        self.data={'meta':{'judex_origin':S.reiestry_origin()},'rishennia':[]}
        self.red={'meta':{'judex_origin':S.reiestry_origin()},'perenapravlennia':{}}
        self.nv={'ua/dani.json':self.data,'ua/perenapravlennia.json':self.red}
    def errors(self,test=False):
        return S.perevirka_publikatsii({},self.nv,test=test)[0]
    def test_match(self):
        self.assertEqual([],self.errors())
    def test_missing(self):
        self.red['meta'].clear()
        self.assertTrue(self.errors())
    def test_stripped(self):
        for obj in self.nv.values():
            obj['meta']['judex_origin']['mode']='test'
        self.assertTrue(self.errors())
        self.assertEqual([],self.errors(True))
    def test_changed(self):
        self.d.write_text(self.d.read_text()+'\n')
        self.assertTrue(self.errors())
    def test_missing_csv(self):
        self.v.unlink()
        self.assertTrue(self.errors())
    def test_unsigned_duplicate(self):
        self.data['rishennia'].append(dict(id='Q'))
        self.assertIn('вибір дубля',str(self.errors()))
    def test_unsigned_redirect(self):
        self.red['perenapravlennia']['A']=dict(do='B',dia='perenapravyty',pohodzheno=True,prychyna='why')
        self.assertIn('не підтверджене реєстром',str(self.errors()))

class Links(unittest.TestCase):
    def setUp(self):
        self.v=dict(o='ВРП',d='2019-04-11',hcj='https://hcj.gov.ua/doc/doc/10725',_dp='3658/3дп/15-18')
        self.d=dict(o='1дп',d='2018-11-30',hcj='https://hcj.gov.ua/doc/doc/155',n='3658/1дп/15-18')
        self.rec={'ВРП:1127/0/15-19':self.v,'1дп:3658/1дп/15-18':self.d}
    def test_twice(self):
        D.zviryty_dp(self.rec)
        D.zviryty_dp(self.rec)
        self.assertEqual(self.v['_dp'],self.d['n'])
        self.assertEqual(self.v['dpn_source'],'3658/3дп/15-18')
    def test_conflict(self):
        self.rec['other']=dict(self.d,n=self.v['_dp'])
        with self.assertRaises(SystemExit):D.zviryty_dp(self.rec)
    def test_wrong_date(self):
        self.d['d']='2018-11-29'
        with self.assertRaises(SystemExit):D.zviryty_dp(self.rec)
    def test_year(self):
        v=dict(o='ВРП',d='2018-11-08',hcj='https://hcj.gov.ua/doc/doc/19598',_dp='2356/2дп/15-17')
        d=dict(o='2дп',d='2018-07-23',hcj='https://hcj.gov.ua/doc/doc/125',n='2356/2дп/15-18')
        D.zviryty_dp({'ВРП:3437/0/15-18':v,'2дп:2356/2дп/15-18':d})
        self.assertEqual(v['_dp'],d['n'])
