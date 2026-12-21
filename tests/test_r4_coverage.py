"""№ 65–66. Штучні дані без мережі."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
import test_audyt_edrsr_raund8 as R

@unittest.skipIf(R.pd is None, 'потрібен pandas')
class Coverage(unittest.TestCase):
    def run_sample(self, kinds, extra=(), drop=None, prot=False):
        import ukhvaly_stan_sprav as U
        with tempfile.TemporaryDirectory() as d:
            k,a,c,p=[str(Path(d)/(n+'.tsv')) for n in 'kacp']
            def doc(i,kind='OPEN',judge=R.SUDDIA,date=None):
                return dict(doc_id=str(i),court_code='0115',cause_num='115/7/25',judge=judge,kind=kind,
                            adjudication_date=date or '2025-01-%02d'%i,
                            judgment_form='Рішення' if kind=='DECISION' else 'Ухвала',
                            nomer_provadzhennia='6/115/3/25' if i>2 else '2/115/4/25')
            docs=[doc(i,q) for i,q in enumerate(kinds,1)]
            R.pd.DataFrame(docs).to_csv(k,sep='\t',index=False)
            court=[x for x in docs if x['doc_id']!=drop]+[doc(*x) for x in extra]
            R.pd.DataFrame(court).to_csv(a,sep='\t',index=False)
            argv=[k,a,R.SUDDIA,c,'2025-01-31']
            if prot:
                R.pd.DataFrame([dict(date_any='2025-01-15',distribution_start='2025-01-15',court_code='115',
                    case_number='115/7/25',proc_number='2/115/4/25',protocol_type='повторного розподілу',
                    reporting_judge='Іваненко В. П.',zvireno_doc_id='1')]).to_csv(p,sep='\t',index=False)
                argv+=['--protokoly',p]
            with contextlib.redirect_stdout(io.StringIO()):
                U.run_cases(argv)
            return R.pd.read_csv(c,sep='\t',dtype=str,keep_default_na=False).iloc[0]

    def unknown(self,r):
        self.assertEqual((r.stan,r.pending,r.finished,r.left),('не встановлено','False','False','False'))

    def test_missing_decision(self):
        r=self.run_sample(['OPEN'],[(2,'DECISION')])
        self.unknown(r)
        self.assertEqual(r.brakuie_doc_id,'2')

    def test_missing_after_decision(self):
        self.unknown(self.run_sample(['OPEN','DECISION'],[(3,'RESUME')]))

    def test_transfer_missing(self):
        self.unknown(self.run_sample(['OPEN'],[(2,'DECISION')],prot=True))

    def test_future(self):
        self.assertEqual(self.run_sample(['OPEN'],[(2,'DECISION',R.SUDDIA,'2025-02-01')]).stan,'незавершена')

    def test_other_judge(self):
        self.assertEqual(self.run_sample(['OPEN'],[(2,'DECISION','Петренко В. О.','2025-01-01')]).stan,'незавершена')

    def test_reverse(self):
        self.unknown(self.run_sample(['OPEN','DECISION'],drop='2'))

    def test_no_text(self):
        self.unknown(self.run_sample(['OPEN','NOTEXT']))

    def test_decision(self):
        self.assertEqual(self.run_sample(['OPEN','DECISION']).stan,'завершена')

    def test_after_decision(self):
        self.unknown(self.run_sample(['OPEN','DECISION','HEARING']))

    def test_enforcement(self):
        r=self.run_sample(['OPEN','DECISION','ENFORCE'])
        self.assertEqual(r.stan,'завершена')
        self.assertIn('3',r.pislia_rishennia_doc_id)

    def test_original_complete(self):
        self.assertEqual(self.run_sample(['OPEN']).stan,'незавершена')

    def test_transfer_complete(self):
        self.assertEqual(self.run_sample(['OPEN'],prot=True).stan,'передана')
