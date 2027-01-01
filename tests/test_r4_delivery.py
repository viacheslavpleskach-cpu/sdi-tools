from pathlib import Path
import unittest
import test_audyt_edrsr_raund8 as A
import test_audyt_edrsr_raund7 as B


class Candidates(unittest.TestCase):
    def setUp(self):
        x = self.x = A.Raund8_33PeredachaNaZvirku()
        x.setUp()
        self.addCleanup(x.doCleanups)

    def read(self,p):
        return A.pd.read_csv(p,sep='\t',dtype=str).fillna('')

    def write(self,df,p):
        df.to_csv(p,sep='\t',index=False)

    def test_same_path(self):
        x = self.x
        x.cases(x.protokoly([x.RIADOK]))
        df = self.read(x.kand)
        df['zvireno_doc_id'] = '11'
        self.write(df,x.kand)
        before = Path(x.kand).read_bytes()
        with self.assertRaises(SystemExit):
            x.cases(x.kand)
        self.assertEqual(Path(x.kand).read_bytes(),before)

    def test_zero(self):
        x = self.x
        p = Path(x.t)/'k.tsv'
        df = self.read(p)
        df['court_code'] = '000'
        self.write(df,p)
        self.assertEqual(x.cases(x.protokoly([[x.RIADOK[0],'0',*x.RIADOK[2:]]],'11')).stan,'не встановлено')

    def test_preserve(self):
        x = self.x
        for filename in ['k.tsv','a.tsv']:
            path = Path(x.t)/filename
            df = self.read(path)
            self.write(A.pd.concat([df,df.replace({'115/7/25':'115/8/25','11':'12'})]),path)
        p = x.protokoly([x.RIADOK,[*x.RIADOK[:2],'115/8/25',*x.RIADOK[3:]]],'11')
        df = self.read(p)
        df.loc[1,'zvireno_doc_id'] = ''
        self.write(df,p)
        x.cases(p)
        z = self.read(x.kand)
        z['zvireno_doc_id'] = '12'
        saved = str(Path(x.t)/'checked.tsv')
        self.write(z,saved)
        x.cases(p,'--zvirka',saved)
        self.assertEqual(self.read(x.out).stan.tolist(),['передана','передана'])
        z['proc_number'] = 'changed'
        self.write(z,saved)
        with self.assertRaises(SystemExit):
            x.cases(p,'--zvirka',saved)


    def test_waves(self):
        x = self.x
        p = x.protokoly([x.RIADOK])
        x.cases(p)
        z = self.read(x.kand)
        a, b = [str(Path(x.t)/name) for name in ('first.tsv','second.tsv')]
        z['zvireno_doc_id'] = '11'
        self.write(z,a)
        z['zvireno_doc_id'] = ''
        self.write(z,b)
        for left, right in [(a,b),(b,a),(a,a)]:
            self.assertEqual(x.cases(p,'--zvirka',left,'--zvirka',right).stan,'передана')
        before = Path(x.out).read_bytes()
        z['zvireno_doc_id'] = '12'
        self.write(z,b)
        with self.assertRaisesRegex(SystemExit, 'Суперечливі'):
            x.cases(p,'--zvirka',a,'--zvirka',b)
        self.assertEqual(before,Path(x.out).read_bytes())

    def test_ambiguous(self):
        x = self.x
        p = x.protokoly([x.RIADOK,x.RIADOK])
        df = self.read(p).iloc[:1].copy()
        df['zvireno_doc_id'] = '11'
        z = str(Path(x.t)/'dup.tsv')
        self.write(df,z)
        with self.assertRaisesRegex(SystemExit,'не унікальний'):
            x.cases(p,'--zvirka',z)

    def test_wave_path_collision(self):
        x = self.x
        p = x.protokoly([x.RIADOK])
        x.cases(p)
        before = Path(x.kand).read_bytes()
        with self.assertRaisesRegex(SystemExit,'Вхід збігається'):
            x.cases(p,'--zvirka',x.kand)
        self.assertEqual(before,Path(x.kand).read_bytes())


class Export(unittest.TestCase):
    def test_source(self):
        import tempfile, skily_audyt as S, hashlib
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            f = root/'_manifest.json'
            original = b'{"teksty":{"1":{"txt":"old"}}}'
            f.write_bytes(original)
            (root/'1.txt').write_bytes(b'clean')
            self.assertIn('- _manifest_dzherela.json', S.oznachyty_manifest_dzherela(root))
            self.assertFalse(f.exists())
            self.assertEqual((root/'_manifest_dzherela.json').read_bytes(), original)
            self.assertEqual(S.manifest_bajtiv(root)['1.txt']['sha256'],hashlib.sha256(b'clean').hexdigest())
            self.assertEqual(S.oznachyty_manifest_dzherela(root), [])

    def test_existing(self):
        import tempfile, skily_audyt as S
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            f = root/'_manifest.json'
            f.write_text('{"other":1}')
            self.assertEqual(S.oznachyty_manifest_dzherela(root), [])
            f.write_text('{"teksty":{}}')
            dest = root/'_manifest_dzherela.json'
            dest.write_text('saved')
            with self.assertRaises(FileExistsError):
                S.oznachyty_manifest_dzherela(root)
            self.assertEqual(dest.read_text(),'saved')
            self.assertTrue(f.exists())


@unittest.skipIf(B.duckdb is None, "немає duckdb")   # з 01.01.2027 (№ 578)
class Conflict(unittest.TestCase):
    def test_changed_case(self):
        x = B.ProtokolyMizhrichni47()
        x.setUp()
        self.addCleanup(x.tearDown)
        self.addCleanup(x.doCleanups)
        meta, years = x.pobuduvaty(new_number='757/2/25')
        self.assertEqual(years['2026']['mizhrichni']['konfliktiv'],1)
        self.assertEqual(x.zapyt(meta)[0],[])
        self.assertEqual([r['day_file'] for r in x.zapyt(meta,'757/2/25')[0]],['20260105'])


@unittest.skipIf(B.duckdb is None, "немає duckdb")   # з 01.01.2027 (№ 578)
class Cache(unittest.TestCase):
    def test_partial(self):
        import test_audyt_edrsr_raund6 as C
        x = C.Kesh48()
        x.setUp()
        self.addCleanup(x.doCleanups)
        other = Path(x.d)/'idx_staryi'/'b.parquet'
        C.parquet(str(other))
        C.S.prybraty_staryi_kesh(x.a, x.mt)
        self.assertTrue(other.is_file())


class Warnings(unittest.TestCase):
    def test_protocol_summary(self):
        import tempfile, json, protokoly_poshuk as P
        from types import SimpleNamespace
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d, patch.object(P,'MEZHI',P.kp.Mezhi('test','1')):
            a = SimpleNamespace(judge='Коваль',uchasnyk=True,storona='Дуб Ліс')
            cols, rows = P.dodaty_zbig(a,['judges_field','uchasnyky'],[('Коваль','Дуб; Ліс')])
            self.assertEqual(len(rows),1)
            out = P.MEZHI.zapysaty(str(Path(d)/'x.tsv'))
            warnings = json.loads(Path(out).read_text(encoding='utf-8'))['poperedzhennia']
            for name in ('uchasnyk_zbig','storona_zbig'):
                self.assertIn(name,cols)
                self.assertTrue(any(name in msg for msg in warnings))
