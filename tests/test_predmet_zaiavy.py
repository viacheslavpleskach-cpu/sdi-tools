"""ukhvaly_stan_sprav.py 1.12.0: у справі лише з провадженням «1-кс» або лише «2-о» повернена чи залишена без розгляду скарга або
заява — предмет самої справи (рішення власника 22.12.2026 після аудиту ЄДРСР). Тексти, номери й особи — вигадані.

Автор: В'ячеслав Плескач.
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_audyt_edrsr_raund11 as r11  # noqa: E402

try:
    import pandas as pd
except ImportError:
    pd = None

KS, O = "1-кс/000/9/25", "2-о/000/9/25"
SKARHA = "Скаргу ОСОБА_1 на бездіяльність слідчого — повернути особі, яка її подала."
ZAIAVA = "Заяву ОСОБА_1 , заінтересована особа: Прикладна міська рада, про встановлення факту родинних відносин — залишити без розгляду."


@unittest.skipIf(pd is None, "немає pandas")
class PredmetZaiavy(unittest.TestCase):
    def setUp(self):
        import ukhvaly_stan_sprav as U
        self.U = U
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.t = d.name

    def stan(self, akty, protokoly=None):
        """akty: [(текст резолютивної частини або готовий вид, дата, номери проваджень)]; вид тексту визначає vyd_akta."""
        ryadky = []
        for i, (x, den, n) in enumerate(akty):
            k, inshyi, pr = (x, "", "") if x.isupper() else self.U.vyd_akta("Ухвала", r11.akt(x), n)
            ryadky.append(dict(doc_id=str(i + 1), court_code="0115", cause_num="000/7/25", judge=r11.SUDDIA, kind=k, vyd_inshyi=inshyi,
                               vyd_prymitka=pr, adjudication_date=den, judgment_form="Ухвала", nomer_provadzhennia=n))
        k, a, c, p = [os.path.join(self.t, x + ".tsv") for x in "kacp"]
        pd.DataFrame(ryadky).to_csv(k, sep="\t", index=False)
        pd.DataFrame(ryadky).drop(columns=["kind"]).to_csv(a, sep="\t", index=False)
        argv = [k, a, r11.SUDDIA, c, "2025-03-31"]
        if protokoly:
            pd.DataFrame([dict(case_number="000/7/25", court_code=sud, proc_number=n, reporting_judge=r11.SUDDIA, protocol_type="",
                               date_any=den, distribution_start=den, zvireno_doc_id="") for n, den, sud in protokoly]).to_csv(p, sep="\t", index=False)
            argv += ["--protokoly", p]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.U.run_cases(argv)
        self.r = pd.read_csv(c, sep="\t", dtype=str, keep_default_na=False).iloc[0]
        return self.r.stan

    def test_slidchyi_suddia(self):
        self.assertEqual(self.stan([(SKARHA, "2025-02-10", KS)]), "без відкриття")
        self.assertIn("предмет провадження «1-кс»", self.r.pidstava)
        self.assertEqual(self.r.finished, "False")
        # раніше повернута скарга давала сумнів, а вирішена по суті — ні
        self.assertEqual(self.stan([("MOTION", "2025-02-10", KS)]), "без відкриття")
        self.assertNotIn("предмет", self.r.pidstava)

    def test_okreme_provadzhennia(self):
        self.assertEqual(self.stan([("NO_MOTION", "2025-01-20", O), (ZAIAVA, "2025-02-10", O)]), "завершена")
        self.assertIn("предмет провадження «2-о»", self.r.pidstava)
        self.assertEqual((self.r.finished, self.r.last_fin[:10]), ("True", "2025-02-10"))
        # № 74 діє й далі: акт після кінцевої дії
        self.assertEqual(self.stan([(ZAIAVA, "2025-02-10", O), ("MOTION", "2025-02-20", O)]), "не встановлено")

    def test_sumniv_lyshaietsia(self):
        for nazva, akty in (
                ("є відкриття", [("OPEN", "2025-01-10", O), (ZAIAVA, "2025-02-10", O)]),
                ("інший вид", [(ZAIAVA, "2025-02-10", "2-сз/000/9/25")]),
                ("виконання", [(ZAIAVA, "2025-02-10", "6/000/9/25")]),
                ("два види", [("MOTION", "2025-01-10", "1-в/000/3/25"), (SKARHA, "2025-02-10", KS)]),
                ("обидва надійні види разом", [("MOTION", "2025-01-10", KS), (ZAIAVA, "2025-02-10", O)]),
                ("два номери в шапці", [(ZAIAVA, "2025-02-10", O + " 2/000/1/25")]),
                ("номера немає", [(ZAIAVA, "2025-02-10", "")]),
                ("номер лише згадано", [(ZAIAVA, "2025-02-10", "~" + O)]),
                ("номер є не в кожному акті", [("NO_MOTION", "2025-01-10", ""), (ZAIAVA, "2025-02-10", O)])):
            with self.subTest(nazva):
                self.assertEqual(self.stan(akty), "не встановлено")
                self.assertIn("чи це предмет справи", self.r.pidstava)

    def test_protokoly(self):
        akty = [(ZAIAVA, "2025-02-10", O)]
        self.assertEqual(self.stan(akty, [(O, "2025-01-05", "115")]), "завершена")
        self.assertEqual(self.stan(akty, [(O, "2025-01-05", "115"), ("2/000/4/25", "2025-01-06", "115")]), "не встановлено")
        # протокол іншого суду чи пізніший за дату зрізу не враховується
        self.assertEqual(self.stan(akty, [("2/000/4/25", "2025-01-06", "116"), ("2/000/4/25", "2025-06-06", "115")]), "завершена")
        # провадження того самого виду з іншим номером — не інший предмет
        self.assertEqual(self.stan([(SKARHA, "2025-02-10", KS)], [("1-кс/000/8/25", "2025-02-01", "0115")]), "без відкриття")

    def test_inshyi_sumniv_ne_znimaietsia(self):
        """Знімається лише сумнів щодо предмета; суперечність форми й змісту — ні."""
        g = pd.DataFrame([dict(kind="MOTION", vyd_inshyi="DECISION", vyd_prymitka="форма «ухвала», а позов вирішено по суті", nomer_provadzhennia=O)])
        g2, ind = self.U.zaiava_predmet(g, {"OPEN"})
        self.assertEqual((g2.vyd_inshyi[0], ind), ("DECISION", ""))
        for kolonka in ("vyd_inshyi", "nomer_provadzhennia"):          # таблиця видів старої версії
            self.assertEqual(self.U.zaiava_predmet(g.drop(columns=[kolonka]), {"OPEN"})[1], "")


if __name__ == "__main__":
    unittest.main()
