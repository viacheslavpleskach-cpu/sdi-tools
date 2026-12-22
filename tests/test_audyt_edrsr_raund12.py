"""Аудит ЄДРСР, № 70–73 (22.12.2026): доповнення до патча аудитора r4.patch. Тексти, номери й особи — вигадані.

Автор: В'ячеслав Плескач.

№ 70 — предмет, умова й заперечення дії; № 71 — цитати й лапки; № 72 — змішані комбінації (повний перебір);
№ 73 — рішення в іншому провадженні, ніж відкрито. Тести самого патча — test_r4_mixed.py.
"""
import contextlib
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_audyt_edrsr_raund11 as r11  # noqa: E402

try:
    import pandas as pd
except ImportError:
    pd = None


@unittest.skipIf(pd is None, "немає pandas")
class Predmet70(unittest.TestCase):
    def setUp(self):
        import stroky_porivniannia as S
        import ukhvaly_stan_sprav as U
        self.U, self.S = U, S

    def perevirka(self, teksty, ochik):
        for x in teksty:
            with self.subTest(x):
                t = r11.akt(x)
                self.assertEqual(self.S.pidsumkova(t), ochik)
                self.assertEqual(self.U.vyd_akta("Ухвала", t)[0] in self.U.KINTSEVI, ochik == "tak")

    def test_sumnivni(self):
        self.perevirka(("Закрити провадження за заявою про перегляд заочного рішення.",
                        "Відмовити у відкритті провадження за нововиявленими обставинами.",
                        "Закрити провадження за заявою про забезпечення позову.",
                        "Закрити провадження щодо відповідача ОСОБА_2 .",
                        "Кримінальне провадження щодо ОСОБА_1 закрити, а щодо ОСОБА_2 продовжити.",
                        "Скасувати ухвалу від 01.01.2025, якою постановлено провадження у справі закрити.",
                        "Відмовити у прийнятті відмови від позову.",
                        "Відмовити у прийнятті заяви про зміну предмета позову.",
                        "Позовну заяву третьої особи із самостійними вимогами повернути."), "sumnivno")

    def test_ne_dii(self):
        self.perevirka(("Залишити позовну заяву без руху. У разі неусунення недоліків позовну заяву повернути позивачу.",
                        "Прийняти позовну заяву та відкрити провадження у справі. Якщо позивач не з'явиться, позовну заяву залишити без розгляду.",
                        "Роз'яснити, що провадження у справі закрити неможливо.",
                        "Відмовити у прийнятті звіту керівника товариства."), "ni")

    def test_kintsevi_lyshylysia(self):
        self.perevirka(("Скасувати заходи забезпечення позову. Провадження у справі закрити.",
                        "Прийняти відмову від позову. Закрити провадження у справі.",
                        "Закрити провадження за скаргою на дії державного виконавця.",
                        "Кримінальне провадження щодо ОСОБА_1 закрити.",
                        "Позовну заяву ОСОБА_1 до ОСОБА_2 , третя особа, яка не заявляє самостійних вимог: ОСОБА_3 , повернути позивачу.",
                        "Відмовити у прийнятті позовної заяви. Відмовити у відкритті провадження у справі."), "tak")


@unittest.skipIf(pd is None, "немає pandas")
class Tsytaty71(unittest.TestCase):
    def setUp(self):
        import ukhvaly_stan_sprav as U
        import zaholovky_akta as Z
        self.U, self.Z = U, Z

    def v(self, x):
        return self.U.vyd_akta("Ухвала", r11.akt(x))[:2]

    def test_tsytaty(self):
        for x, ochik in (("Виправити описку: «у тексті «УХВАЛИВ: Провадження у справі закрити.» замість іншого».", ("POST", "")),
                         ('Виправити описку у словах "Провадження у справі закрити".', ("POST", "")),
                         ("Роз'яснити резолютивну частину «ПОСТАНОВИВ: Провадження у справі закрити.»", ("POST", "")),
                         ("Виправити описку у тексті «провадження у справі закрити.", ("POST", "CLOSE")),          # лапки не закрито
                         ("Виправити описку, виклавши абзац так: Провадження у справі закрити.", ("POST", "CLOSE")),
                         ("Виправити описку в назві «А». Провадження у справі закрити.", ("CLOSE", ""))):
            with self.subTest(x):
                self.assertEqual(self.v(x), ochik)

    def test_zakryvni_lapky_pered_zaholovkom(self):
        """Закривні лапки назви перед справжнім заголовком — не початок цитати."""
        for nazva in ('АТ "Банк"', "ТОВ „Назва“", "ТОВ “Назва”", "ТОВ «Назва»"):
            with self.subTest(nazva):
                t = f"УХВАЛА Раніше суд УХВАЛИВ: допитати свідка. У справі за позовом {nazva} ПОСТАНОВИВ: Провадження у справі закрити."
                self.assertEqual(self.Z.pochatok_rez(t)[0], t.index("ПОСТАНОВИВ"))
        t = "УХВАЛА УХВАЛИЛА: Виправити описку у тексті «суд ПОСТАНОВИВ: Провадження закрити.»"
        self.assertEqual(self.Z.pochatok_rez(t)[0], t.index("УХВАЛИЛА"))


@unittest.skipIf(pd is None, "немає pandas")
class Perebir72(unittest.TestCase):
    def test_perebir(self):
        import perebir_vydiv
        for zerno in (1, 2):
            self.assertEqual(perebir_vydiv.perebir(15, zerno), 120)


@unittest.skipIf(pd is None, "немає pandas")
class InsheProvadzhennia73(unittest.TestCase):
    setUp = r11.Stan.setUp

    def stan(self, akty):
        d = pd.DataFrame([dict(doc_id=str(i + 1), court_code="0115", cause_num="000/7/25", judge=r11.SUDDIA, kind=k, vyd_inshyi="",
                               vyd_prymitka="", adjudication_date=den, judgment_form="Ухвала", nomer_provadzhennia=n)
                          for i, (k, den, n) in enumerate(akty)])
        k, a, c = [os.path.join(self.t, x + ".tsv") for x in "kac"]
        d.to_csv(k, sep="\t", index=False)
        d.drop(columns=["kind"]).to_csv(a, sep="\t", index=False)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.U.run_cases([k, a, r11.SUDDIA, c, "2025-03-31"])
        return pd.read_csv(c, sep="\t", dtype=str, keep_default_na=False).iloc[0]

    def test_inshe(self):
        r = self.stan([("OPEN", "2025-01-10", "2/000/1/25"), ("DECISION", "2025-01-15", "2-о/000/9/25")])
        self.assertEqual(r.stan, "не встановлено")
        self.assertIn("відкрито провадження «2», а кінцеві акти — у «2о»: 2", r.pidstava)

    def test_te_same(self):
        for n in ("2/000/77/26", "", "~2-о/000/9/25"):       # номер змінено з новим роком; невідомий; лише згаданий
            with self.subTest(n):
                self.assertEqual(self.stan([("OPEN", "2025-01-10", "2/000/1/25"), ("DECISION", "2025-01-15", n)]).stan, "завершена")
        self.assertEqual(self.stan([("OPEN", "2025-01-10", "2/000/1/25"), ("DECISION", "2025-01-15", "2/000/1/25"),
                                    ("DECISION", "2025-01-20", "2-др/000/3/25")]).stan, "завершена")


if __name__ == "__main__":
    unittest.main()
