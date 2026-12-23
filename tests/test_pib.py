"""Запис ПІБ судді: edrsr.py, protokoly_poshuk.py і ukhvaly_stan_sprav.py читають його однаково (реєстр пропозицій № 344).

Автор: В'ячеслав Плескач. 23.12.2026. Підготовка — pidhotuvaty_pib у kliuch_spravy.py і в edrsr.py (тут — копія edrsr_vybirka.py):
функція й сталі мусять бути ті самі рядок у рядок. Форми записів — з реєстру й протоколів, прізвища змінено. Без мережі.
На protokoly_poshuk.py 2.7.5 і ukhvaly_stan_sprav.py 1.12.0 test_formy, test_sklad і Protokoly падають.
"""
import inspect
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edrsr_vybirka as E  # noqa: E402
import kliuch_spravy as K  # noqa: E402
import protokoly_poshuk as P  # noqa: E402
import test_protokoly_vydacha as V  # noqa: E402
import ukhvaly_stan_sprav as U  # noqa: E402

FORMY = [("Вигаданко С. А.", "Вигаданко (С.А.) С. А."), ("Нова Н. Г.", "Нова(Давня) Н. Г."), ("Давня Н. Г.", "Нова (Давня) Н. Г."), ("Перша-Друга А. В.", "Перша - Друга А. В."), ("Перша-Друга А. В.", "Перша–Друга А. В."), ("Вигаданко В. М.", "Вигаданко В.М. В. М."),
         ("Вигаданко Л. І.", "Вигаданко Л.I."), ("Івигаданко С. С.", "Iвигаданко C.C."), ("Вигадан'ян Т. В.", 'Вигадан"ян Т. В.'), ("Вигадан'ян Т. В.", "Вигадан’ян Т. В."), ("Вигаданко О. І.", "Вигаданко 0.І."), ("Вигаданко М. С.", "Вигаданко* М. С."),
         ("Вигаданко І. М.", "Вигаданко І.М. (переведена)"), ("Вигаданко С. В.", "Вигаданко (С. В.)"), ("Вигаданко С. В.", "С.В. Вигаданко"), ("Вигаданко С. В.", "Вигаданко СВ"), ("Вигаданко Сергій Володимирович", "Вигаданко С. В.")]
PROTOKOL = [("Перша-Друга А. В.", "Аліна Віталіївна Перша - Друга"), ("Вигаданко С. А.", "Сергій Андрійович Вигаданко (С.А.)"), ("Вигадан'ян Т. В.", "Тетяна Володимирівна Вигадан`ян"), ("Вигаданко А.", "Анжеліка ВИГАДАНКО")]


class Pib(unittest.TestCase):
    def test_ta_sama_funktsiia(self):
        self.assertEqual(inspect.getsource(E.pidhotuvaty_pib), inspect.getsource(K.pidhotuvaty_pib))
        for x in ("APOS", "_L", "_LAPKA_V_PRIZV", "_DEFIS_PIB", "_PRYMITKA_PIB", "_LAT_PIB", "_TSYFRA_INITSIAL"):
            self.assertEqual(getattr(E, x), getattr(K, x), x)

    def test_formy(self):
        for q, v in FORMY + PROTOKOL:
            with self.subTest(zapyt=q, zapys=v):
                if (q, v) in FORMY:                                                       # порядок «Ім'я По батькові Прізвище з дужками» — лише в протоколах
                    self.assertIn(E.judge_riven(q, v), E.SYLNI_PIB)
                self.assertIn(P.zbig_osoby(q, v), ("точний", "скорочений"))
                self.assertIn(P.zbig_osoby(v, q), ("точний", "скорочений"))
                self.assertTrue(U.toi_samyi_suddia(v, q) and U.toi_samyi_suddia(q, v))
            for insha in ("Вигаданко Ю. Ю.", "Перша-Друга Ю. Ю.", "Нова Ю. Ю.", "Інший С. А."):
                self.assertFalse(P.zbig_osoby(insha, v) or U.toi_samyi_suddia(v, insha) or E.judge_riven(insha, v), (insha, v))
        self.assertFalse(U.toi_samyi_suddia("", "Нова(Давня) Н. Г.") or U.toi_samyi_suddia("", ""))

    def test_slova(self):
        self.assertEqual(K.slova_pib("Валентина Дмитрівна Вигаданко (В.Д.)"), ["Валентина", "Дмитрівна", "Вигаданко"])
        self.assertEqual((K.prizvyshche("Аліна Віталіївна Перша - Друга"), K.prizvyshche("ПЕРША - ДРУГА А. В."), K.prizvyshche("")), ("Перша-Друга", "Перша-Друга", ""))
        self.assertEqual((K.inshi_prizvyshcha("Нова(Давня) (Третя) Н. Є."), K.inshi_prizvyshcha("Нова Н. Є. (звільнена)"), K.inshi_prizvyshcha(None)), (["давня", "третя"], [], []))

    def test_sklad(self):
        """Поле складу без розпізнаних ролей і SQL-фільтр: дефіс із пробілами не ховає прізвища."""
        self.assertEqual(P.zbig_dopovidacha("", "Перша - Друга Аліна", "Перша-Друга А. В."), ("невідомий формат складу — перевірити", "sklad"))
        self.assertEqual(P.zbig_uchasnyka("Перша - Друга Аліна", "Перша-Друга А. В."), ("невідомий формат — перевірити", True))
        self.assertEqual((K.defis_pib("Перша - Друга, Дем’ян — 5"), K.defis_pib(None)), ("перша-друга, дем'ян — 5", ""))
        sh = P.like_prizvyshcha("Перша-Дем'янко А. В.")
        self.assertTrue(re.fullmatch(sh.replace("%", ".*").replace("_", "."), "перша - дем’янко"), sh)


@unittest.skipUnless(V.duckdb, "потрібен duckdb")
class Protokoly(V.Baza):
    @classmethod
    def setUpClass(cls):
        cls.sklad = "Головуючий суддя (суддя-доповідач): Аліна Віталіївна Перша - Друга"

    def test_podviine_prizvyshche(self):
        """--judge за звичайним записом знаходить протоколи, де біля дефіса пробіли (на 2.7.5 — 0 протоколів)."""
        con = V.duckdb.connect()
        rr = [V.r(1, "1/1/25", rozp="2025-01-01 10:00:00", reporting_judge="Аліна Віталіївна Перша - Друга", judges_field=self.sklad), V.r(2, "1/2/25", rozp="2025-01-02 10:00:00", reporting_judge="Перша-Друга А.В.", judges_field="Головуючий суддя: Перша-Друга А.В."),
              V.r(3, "1/3/25", rozp="2025-01-03 10:00:00", reporting_judge="Перша - Друга О.О.", judges_field="Головуючий суддя: Перша - Друга О.О."), V.r(4, "1/4/25", rozp="2025-01-04 10:00:00", reporting_judge="Інша І.І.", judges_field="Головуючий суддя: Інша І.І., суддя-учасник колегії: Перша - Друга А.В.")]
        f = os.path.join(self.t, "p.parquet")
        con.execute("COPY (SELECT * FROM (VALUES " + ",".join("(" + ",".join("'" + str(x[c]).replace("'", "''") + "'" for c in V.POLIA) + ")" for x in rr) + f") t({','.join(V.POLIA)})) TO '{f}' (FORMAT parquet)")
        lw = lambda dod: [r[0] for r in con.execute(f"SELECT reporting_judge FROM read_parquet('{f}') WHERE {dod} ORDER BY doc_id").fetchall()]
        jl = P.like_prizvyshcha("Перша-Друга А. В.")
        self.assertEqual(len(lw(f"reporting_judge ILIKE '%{jl}%' OR judges_field ILIKE '%{jl}%'")), 4)
        self.assertEqual([P.zbig_dopovidacha(x["reporting_judge"], x["judges_field"], "Перша-Друга А. В.")[1] for x in rr], ["так", "так", "insha", "kolegiia"])


if __name__ == "__main__":
    unittest.main()
