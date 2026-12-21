"""Лише тимчасові файли, локальні фікстури та окремий процес для тесту блокування."""
import json,sys,tempfile,unittest,subprocess
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import test_audyt5_perekhid as base
from test_audyt5_dysc import riadok
import ua_dysc as U, ua_sait as S, ua_osoby_diahnostyka as D

class Transition(unittest.TestCase):
    def setUp(self):
        self.p=base.Perekhid()
        self.p.setUp()
        self.addCleanup(self.p.tearDown)
    def test_content_changed(self):
        self.assertEqual(self.p.zapusk()[0],0)
        with patch.dict(base.TEKSTY,{next(iter(base.TEKSTY)):"Зміна"}):
            self.assertEqual(self.p.zapusk()[0],2)
    def test_old_result_needs_fresh_text(self):
        Path(self.p.ids).write_text("1дп:3/1дп/15-20")
        data=json.loads(Path(self.p.dod).read_text())
        data["1дп:3/1дп/15-20"]["osoby"]=[{"o":"суддя 1"}]
        Path(self.p.dod).write_text(json.dumps(data))
        self.assertEqual(self.p.zapusk()[0],2)
        self.assertFalse(Path(self.p.out).exists())
    def test_crash(self):
        with patch.object(base.PH.os,"replace",side_effect=OSError("interrupted")):
            with self.assertRaises(OSError): self.p.zapusk()
        self.assertTrue(Path(self.p.out).exists())
        self.assertEqual(self.p.zapusk()[0],2)
    def test_missing_output(self):
        self.assertEqual(self.p.zapusk()[0],0)
        Path(self.p.out).unlink()
        self.assertEqual(self.p.zapusk()[0],2)
    def test_lock(self):
        for f in (Path(self.p.out+".lock"),Path(self.p.rez)/".perekhid.lock"):
            f.parent.mkdir(exist_ok=True)
            cmd=[sys.executable,"-c","import fcntl,sys; f=open(sys.argv[1],'a'); fcntl.flock(f,fcntl.LOCK_EX); print(1,flush=True); input()",str(f)]
            with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as process:
                try:
                    self.assertEqual(process.stdout.readline().strip(),"1")
                    self.assertEqual(self.p.zapusk()[0],2)
                    self.assertFalse(Path(self.p.out).exists())
                finally:process.communicate("done\n",timeout=5)
        self.assertEqual(self.p.zapusk()[0],0)

class Choice(unittest.TestCase):
    def setUp(self):
        self.i="ВРП:330/0/15-21"
        self.rules=U.dubli_tablytsia(str(Path(U.__file__).with_name("ua_dubli.csv")))
        self.kk=[riadok("155308aec607",d="2021-02-06"),riadok("a2c2100e2970",d="2021-02-11")]
    def test_no_real_approval(self):
        self.rules[self.i]["skhvalyv"]=""  # у пам’яті тесту: без погодження — зупинка (чинний рядок погоджено 22.12.2026)
        self.assertEqual(U.rozviazaty_dubli({self.i:self.kk},self.rules)[2],[self.i])
    def test_unchanged_and_reversed(self):
        for kk in (self.kk,self.kk[::-1]):
            rec,_,pending=U.rozviazaty_dubli({self.i:kk},self.rules,nepohodzheni=True)
            self.assertEqual((pending,rec[self.i]["d"]),([],"2021-02-11"))
    def test_changed(self):
        self.rules[self.i]["skhvalyv"]="так"  # у пам’яті тесту
        for kk in [self.kk+[riadok("other")],self.kk[1:],[self.kk[1],riadok("other")],self.kk+[self.kk[0]]]:
            rec,_,pending=U.rozviazaty_dubli({self.i:kk},self.rules)
            self.assertEqual((rec,pending),({},[self.i]))
    def test_same_title_other_dp(self):
        kk=[riadok("a",_dp="one"),riadok("b",_dp="two")]
        self.assertEqual(U.rozviazaty_dubli({"A":kk},{})[2],["A"])

class Publication(unittest.TestCase):
    def test_synthetic(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"copy.csv"
            a=SimpleNamespace(nepohodzheni=False,dubli_avtomatychno=False,dubli=str(p),vypravlennia="")
            p.write_text("id;skhvalyv\na;\n")
            self.assertFalse(U.testovyi_vypusk(a))
            p.write_text("id;skhvalyv\na;СИНТЕТИЧНЕ ПОГОДЖЕННЯ ДЛЯ ТЕСТУ\n")
            self.assertTrue(U.testovyi_vypusk(a))
    def test_flags(self):
        for x,y in [(True,False),(False,True)]:
            self.assertTrue(U.testovyi_vypusk(SimpleNamespace(nepohodzheni=x,dubli_avtomatychno=y)))
    def test_files(self):
        for f in ("ua/dani.json","ua/perenapravlennia.json"):
            marked={f:{"meta":{"judex_test_only":True}}}
            self.assertTrue(S.perevirka_publikatsii({},marked)[0])
            err,warn=S.perevirka_publikatsii({},marked,test=True)
            self.assertTrue(warn and not err)

class Reference(unittest.TestCase):
    def test_count_and_kind(self):
        r={"id":"X","o":"1дп","d":"2020-01-01"}
        refs={"X":{"data":r["d"],"stj_nabir":"догана","riadkiv_naboru":"2"}}
        item={"diia":"притягнення","stj":"догана"}
        for persons,expected in (([item]*2,"збіг"),([item],"розбіжність"),([dict(item,stj="інше")]*2,"розбіжність")):
            self.assertEqual(D.compare_reference(r,"ok",persons,refs)[0],expected)
        self.assertEqual(D.compare_reference(r,"немає тексту",[],refs)[0],"не перевірено")
        self.assertEqual(D.compare_reference(r,"ok",[],{})[0],"немає ID у звірці")
    def test_duplicate(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"ref.csv"
            p.write_text("id;data;riadkiv_naboru;stj_nabir\n"+"X;d;0;\n"*2)
            with self.assertRaises(ValueError): D.read_reference(p)
