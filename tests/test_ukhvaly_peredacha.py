"""ukhvaly_stan_sprav.py 1.7.0 — перевірка передачі справи на реальних форматах протоколів (контроль R4, № 61).

Автор: В'ячеслав Плескач. Дані синтетичні; формати ПІБ і номерів проваджень — з покажчика протоколів 2026 р.

1) ПІБ «Ім'я По батькові Прізвище» (≈73 % протоколів) — повернення справи судді має бути видно (на 1.6.1 — «передана»);
2) розподіл самому судді в день його останнього акта — не ознака передачі;
3) протокол іншого провадження відкидається лише за номерами в усіх актах судді, з запобіжниками.
"""
import contextlib
import io
import os
import tempfile
import unittest

import test_audyt_edrsr_raund8 as R8

pd = R8.pd
POVNYI = "Сергій Володимирович Вигадько"
POVT = "повторного автоматизованого розподілу судової справи між суддями"
POCH = "автоматизованого визначення слідчого судді"


@unittest.skipIf(pd is None, "немає pandas")
class Pib(unittest.TestCase):
    def test_formaty(self):
        import ukhvaly_stan_sprav as U
        for s, k in (("Сергій Володимирович Вигадько", ("вигадько", "св")), ("Вигадько Сергій Володимирович", ("вигадько", "св")),
                     ("Вигадько С. В.", ("вигадько", "св")), ("С. В. Вигадько", ("вигадько", "св")), ("Вигадько С.В.", ("вигадько", "св")),
                     ("Євген Євгенович ФІЛІППОВ", ("філіппов", "єє")), ("Ніколаєв Михайло Ілліч", ("ніколаєв", "мі")),
                     ("Іван Петрович Данилович", ("данилович", "іп")), ("Данилович Іван Петрович", ("данилович", "іп")),
                     ("Різван Ахмед огли Ахмедов", ("ахмедов", "ра")), ("Г . М . Гошовський", ("гошовський", "гм")),
                     ("Валентина Дмитрівна Пироженко (В.Д.)", ("пироженко", "вд")), ("Вигадько", ("вигадько", "")), ("", ("", ""))):
            self.assertEqual(U.kliuch_suddi(s), k, s)
        self.assertTrue(U.toi_samyi_suddia(POVNYI, "Вигадько С. В."))
        self.assertFalse(U.toi_samyi_suddia("Сергій Володимирович Вовчук", "Вигадько С. В."))

    def test_nomery_provadzhen(self):
        import ukhvaly_stan_sprav as U
        for s, k in (("2/378/932/26", ("2", "378", "932", "26")), ("1-кс/306/10/2026", ("1кс", "306", "10", "26")),
                     ("2-307/26", ("2", "", "307", "26")), ("2а-145/26", ("2а", "", "145", "26")),
                     ("2-а-145/26", ("2а", "", "145", "26")), ("1-kc-7/26", ("1кс", "", "7", "26"))):
            self.assertEqual(U.rozbir_provadzhennia(s), {k}, s)
        self.assertEqual(U.rozbir_provadzhennia("757/2031/26-ц"), set())
        self.assertEqual(U.nomery_v_akti("Справа № 757/1/26-ц, провадження № 2-307/26, див. 2-9/25", "757/1/26-ц"), "2-307/26 ~2-9/25")
        z = U.zbih_provadzhennia
        self.assertEqual(z("1-кп-5/26", ["1-кс-7/26"]), "інше")
        self.assertEqual(z("2/530/13/26", ["2/530/13/2026"]), "збіг")
        self.assertEqual(z("2-13/26", ["~2-13/26"]), "збіг")
        for pn, akty in (("1-кп-5/26", ["1-кс-7/26", ""]), ("1-кп-5/26", ["~1-кс-7/26"]), ("2-307/26", ["2-150/25"]),
                         ("", ["1-кс-7/26"]), ("1-кп-5/26", [])):
            self.assertEqual(z(pn, akty), "не встановлено", (pn, akty))


@unittest.skipIf(pd is None, "немає pandas")
class Peredacha(unittest.TestCase):
    def setUp(self):
        import ukhvaly_stan_sprav
        self.U = ukhvaly_stan_sprav
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = t.name

    def stan(self, protokoly, akty=(("11", "2025-01-01", "1-кс-7/25"),), poza=(), kolonka=True):
        """protokoly: (дата, провадження, вид, доповідач, zvireno); poza — doc_id актів судді поза таблицею видів."""
        p = lambda n: os.path.join(self.t, n)
        k = pd.DataFrame([dict(doc_id=i, court_code="115", cause_num="115/7/25", adjudication_date=d, kind="OPEN",
                               judgment_form="Ухвала", category_name="", judge="Вигадько С. В.", nomer_provadzhennia=n)
                          for i, d, n in akty])
        if not kolonka:
            k = k.drop(columns="nomer_provadzhennia")
        k.to_csv(p("k.tsv"), sep="\t", index=False)
        pd.DataFrame([dict(doc_id=i, judge="Вигадько С. В.", cause_num="115/7/25", adjudication_date="2025-01-01")
                      for i in [a[0] for a in akty] + list(poza)]).to_csv(p("a.tsv"), sep="\t", index=False)
        pd.DataFrame([dict(date_any=d, court_code="115", case_number="115/7/25", proc_number=n, protocol_type=v,
                           distribution_start=d, reporting_judge=s, zvireno_doc_id=z)
                      for d, n, v, s, z in protokoly]).to_csv(p("p.tsv"), sep="\t", index=False)
        with contextlib.redirect_stdout(io.StringIO()):
            self.U.run_cases([p("k.tsv"), p("a.tsv"), "Вигадько С. В.", p("c.tsv"), "2025-01-31", "--protokoly", p("p.tsv")])
        self.r = pd.read_csv(p("c.tsv"), sep="\t", dtype=str, keep_default_na=False).iloc[0]
        return self.r.stan

    PERSHA = ("2025-01-10", "1-кс-7/25", POVT, "Олена Іванівна Петренко", "11")

    def test_povernennia_povnyi_pib(self):
        self.assertEqual(self.stan([self.PERSHA]), "передана")
        for z in ("", "11"):
            self.assertEqual(self.stan([self.PERSHA, ("2025-01-20", "1-кс-7/25", POVT, POVNYI, z)]), "не встановлено")

    def test_sobi_v_den_akta(self):
        self.assertEqual(self.stan([("2025-01-01", "1-кс-7/25", POCH, POVNYI, "")]), "незавершена")
        self.assertIn("самому судді", self.r.protokoly_vidkynuto)

    def test_sobi_i_inshomu_toho_samoho_dnia(self):
        self.assertEqual(self.stan([("2025-01-01", "1-кс-7/25", POCH, POVNYI, ""),
                                    ("2025-01-01", "1-кс-7/25", POVT, "Олена Іванівна Петренко", "")]), "не встановлено")

    def test_sobi_piznishe_abo_nepovni_initsialy(self):
        self.assertEqual(self.stan([("2025-01-02", "1-кс-7/25", POVT, POVNYI, "")]), "не встановлено")
        self.assertEqual(self.stan([("2025-01-01", "1-кс-7/25", POCH, "Вигадько", "")]), "не встановлено")

    INSHE = ("2025-01-10", "1-кп-5/25", POVT, "Олена Іванівна Петренко", "")

    def test_inshe_provadzhennia(self):
        self.assertEqual(self.stan([self.INSHE]), "незавершена")
        self.assertIn("1-кп-5/25", self.r.protokoly_vidkynuto)

    def test_inshe_provadzhennia_zapobizhnyky(self):
        d = "2025-01-01"
        for nazva, kw in (("акт без номера", dict(akty=(("11", d, "1-кс-7/25"), ("12", d, "")))),
                          ("номер без позначки", dict(akty=(("11", d, "~1-кс-7/25"),))),
                          ("той самий індекс, інший рік", dict(akty=(("11", d, "1-кп-9/24"),))),
                          ("акт судді поза таблицею видів", dict(poza=("99",))),
                          ("таблиця видів до 1.7.0", dict(kolonka=False))):
            with self.subTest(nazva):
                self.assertEqual(self.stan([self.INSHE], **kw), "не встановлено")
        self.assertEqual(self.stan([("2024-12-20", "1-кп-5/25", POVT, POVNYI, ""), self.INSHE]), "не встановлено")

    def test_nemozhlyvist_rozpodilu_bez_zmin(self):
        """Правило 3 (протокол неможливості) не застосовано — на розгляді в аудитора."""
        self.assertEqual(self.stan([self.PERSHA, ("2025-01-20", "1-кс-7/25", "щодо неможливості автоматизованого "
                                                  "розподілу судової справи між суддями", "", "")]), "не встановлено")


if __name__ == "__main__":
    unittest.main()
