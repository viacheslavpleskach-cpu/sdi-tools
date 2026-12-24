"""Скрипти, що читають протоколи розподілу, — на справжніх форматах полів (tests/zrazky_protokoliv.json).

Автор: В'ячеслав Плескач. З 21.12.2026: ваду № 61 (ПІБ «Ім'я По батькові Прізвище» у 73 % протоколів) тести не ловили, бо
мали лише «Вигадько С. В.». Новий скрипт, що читає ПІБ, номер провадження чи вид протоколу, перевіряти на тих самих зразках.
"""
import json
import os
import sys
import unittest

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(TUT, ".."), TUT]
import kliuch_spravy as ks  # noqa: E402
import protokoly_poshuk as pp  # noqa: E402

try:
    import pandas as pd
    import stroky_porivniannia as sp
    import ukhvaly_stan_sprav as us
except ImportError:            # pragma: no cover
    pd = None

with open(os.path.join(TUT, "zrazky_protokoliv.json"), encoding="utf-8") as fh:
    Z = json.load(fh)


@unittest.skipIf(pd is None, "немає pandas")
class Formaty(unittest.TestCase):
    def test_pib_u_vsikh_skryptakh(self):
        for z in Z["pib"]:
            s = z["zrazok"]
            with self.subTest(s):
                self.assertEqual(us.kliuch_suddi(s), (z["prizvyshche"], z["initsialy"]))
                pr, komp = pp.osoba(s)
                self.assertEqual((pr, "".join(b for b, _ in komp)[:len(z["initsialy"])]), (z["prizvyshche"], z["initsialy"]))
                self.assertEqual(sp.prizv(s, {}).lower(), z["prizvyshche"])
                self.assertFalse(ks.prizvyshche(s).isupper())

    def test_odna_osoba_v_riznykh_formatakh(self):
        """Кожен формат запису того самого судді — той самий суддя; іншого — інший."""
        for x in Z["pib"]:
            for y in Z["pib"]:
                toi = x["prizvyshche"] == y["prizvyshche"] and (x["initsialy"].startswith(y["initsialy"])
                                                              or y["initsialy"].startswith(x["initsialy"]))
                with self.subTest(x=x["zrazok"], y=y["zrazok"]):
                    self.assertEqual(us.toi_samyi_suddia(x["zrazok"], y["zrazok"]), toi)
                    self.assertEqual(bool(pp.zbig_osoby(x["zrazok"], y["zrazok"])), toi)

    def test_zapyt_judge(self):
        for z in Z["pib"]:
            self.assertEqual(pp.prizvyshche_zapytu(z["zrazok"]), z["prizvyshche"], z["zrazok"])

    def test_vidome_obmezhennia(self):
        """Без по батькові й великих літер порядок слів не визначити — зафіксовано, щоб зміна поведінки була видна."""
        for z in Z["pib_ne_rozpiznaietsia"]:
            self.assertEqual(ks.misce_prizvyshcha(ks.slova_pib(z["zrazok"])), 0)

    def test_nomery_provadzhennia(self):
        for z in Z["nomer_provadzhennia"]:
            ochik = {tuple(z["rozbir"])} if z["rozbir"] else set()
            self.assertEqual(us.rozbir_provadzhennia(z["zrazok"]), ochik, z["zrazok"])

    def test_vyd_protokolu(self):
        """Повторний розподіл між суддями — єдиний вид, що може підтвердити передачу (умова аудитора, № 33)."""
        for z in Z["vyd_protokolu"]:
            p = us.prychyny_protokolu(pd.Timestamp("2025-01-10"), dict(
                reporting_judge="Коваленко С.А.", protocol_type=z["zrazok"], zvireno_doc_id="1", court_code="115",
                proc_number="2-1/25", distribution_start="2025-01-10", date_any="2025-01-10"),
                pd.Timestamp("2025-01-01"), {"115"}, {"1"})
            self.assertEqual(not p, z["povtornyi_rozpodil"], (z["zrazok"], p))

    def test_sklad_kolehii(self):
        for z in Z["judges_field"]:
            for u in z["uchasnyk"]:
                self.assertTrue(pp.zbig_uchasnyka(z["zrazok"], u)[1], (z["zrazok"], u))
            self.assertFalse(pp.zbig_uchasnyka(z["zrazok"], "Іваненко П. П.")[1])

    def test_kod_sudu(self):
        for z in Z["kod_sudu"]:
            self.assertEqual(ks.kod_sudu(z["zrazok"]), ks.kod_sudu(z["yedrsr"]))

    def test_povernennia_v_kozhnomu_formati(self):
        """Наскрізно: повернення справи судді видно за будь-якого запису його ПІБ (№ 60, 61)."""
        import test_ukhvaly_peredacha as T
        t = T.Peredacha()
        t.setUp()
        self.addCleanup(t.doCleanups)
        for z in Z["pib"]:
            if z["prizvyshche"] != "коваленко" or not "са".startswith(z["initsialy"]):
                continue
            with self.subTest(z["zrazok"]):
                nash = z["zrazok"].replace("Коваленко", "Вигадько").replace("КОВАЛЕНКО", "ВИГАДЬКО").replace("Андрійович", "Володимирович") \
                    .replace("АНДРІЙОВИЧ", "ВОЛОДИМИРОВИЧ").replace("А.", "В.").replace("А .", "В .")
                pov = ("2025-01-20", "1-кс-7/25", T.POVT, nash, "")
                self.assertEqual(t.stan([t.PERSHA, pov]), "не встановлено", nash)


if __name__ == "__main__":
    unittest.main()
