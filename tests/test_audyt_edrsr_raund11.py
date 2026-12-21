"""Аудит ЄДРСР, № 67–69 (22.12.2026): вид акта за резолютивною частиною. Усі тексти, номери й особи — вигадані.

Автор: В'ячеслав Плескач.

№ 67 — ukhvaly_stan_sprav.py 1.9.0: кінцева дія за реченням і її предметом; сумнівний вид не дає категоричного стану.
№ 68 — zaholovky_akta.py 1.0.0: заголовки «УХВАЛИЛА», «ПОСТАНОВИЛИ», «НАКАЗУЮ» у чотирьох скриптах.
№ 69 — stroky_porivniannia.py 1.3: підсумкова ухвала за тією самою логікою.
Разом: protokoly_portal.py 2.6 — --judge за особою.
"""
import contextlib
import io
import os
import sys
import tempfile
import types
import unittest

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
try:
    import pandas as pd
except ImportError:
    pd = None

SUDDIA = "Вигаданий О. О."
STORONY = ("Товариства з обмеженою відповідальністю «Вигадана фінансова компанія» (код 00000000, м. Київ, вул. Прикладна, буд. 1, кв. 2) "
           "до ОСОБА_1 , ОСОБА_2 (АДРЕСА_1), треті особи: приватний нотаріус м. Києва ОСОБА_3 , про стягнення заборгованості")
KINETS = " Ухвала може бути оскаржена до апеляційного суду протягом п'ятнадцяти днів. Суддя О. О. Вигаданий"


def akt(rez, zah="УХВАЛИВ:"):
    return ("УХВАЛА 10 січня 2025 року Суддя розглянув матеріали. ВСТАНОВИВ: " + "обставини справи викладено. " * 20
            + "Керуючись ст. 260 ЦПК України, суд " + zah + " " + rez + KINETS)


@unittest.skipIf(pd is None, "немає pandas")
class Vyd(unittest.TestCase):
    def setUp(self):
        import ukhvaly_stan_sprav as U
        self.U = U

    def v(self, rez, forma="Ухвала", nomer="", zah="УХВАЛИВ:"):
        return self.U.vyd_akta(forma, akt(rez, zah), nomer)

    def test_kintsevi_z_dovhym_perelikom_storin(self):
        for rez, vyd in (
                (f"Цивільну справу за позовом {STORONY} передати на розгляд до Прикладного районного суду м. Києва.", "TRANSFER"),
                (f"Матеріали позовної заяви {STORONY} - скерувати за підсудністю до Прикладного міського суду.", "TRANSFER"),
                (f"У зв'язку з непідсудністю справи за позовом {STORONY} надіслати її до Прикладного районного суду м. Києва.", "TRANSFER"),
                (f"Позовну заяву {STORONY} - вважати неподаною та повернути позивачу.", "RETURN"),
                (f"Повернути Товариству з обмеженою відповідальністю «Вигадана» (м. Київ, вул. Прикладна, 1) позовну заяву {STORONY}.", "RETURN"),
                (f"Позовну заяву {STORONY} залишити без розгляду.", "LEAVE"),
                (f"Заяву представника задовольнити. Провадження у справі за позовом {STORONY} закрити.", "CLOSE"),
                ("Звільнити ОСОБА_4 від кримінальної відповідальності. Кримінальне провадження № 12000000000000000 закрити. Речові "
                 "докази, які зберігаються при матеріалах провадження, повернути за належністю власнику.", "CLOSE"),
                ("Клопотання керуючого санацією задовольнити. Припинити провадження у справі.", "CLOSE"),
                (f"Відмовити у відкритті провадження у справі за позовом {STORONY}.", "REFUSE_OPEN")):
            with self.subTest(rez[:60]):
                self.assertEqual(self.v(rez), (vyd, "", ""))

    def test_ne_kintsevi(self):
        F = self.U.KINTSEVI
        for rez in (f"Зустрічну позовну заяву {STORONY} повернути заявнику.",
                    f"Позовну заяву {STORONY} залишити без розгляду в частині вимог до ОСОБА_2 .",
                    f"Заяву {STORONY} про забезпечення позову повернути заявнику.",
                    "У задоволенні клопотання про закриття провадження у справі відмовити.",
                    "Закрити підготовче провадження та призначити справу до судового розгляду по суті.",
                    "Матеріали справи передати до відділу організаційного забезпечення Прикладного районного суду для повторного "
                    "автоматизованого розподілу.",
                    "Витребувати з Прикладного районного суду матеріали справи № 000/1/25. Справу направити до апеляційного суду."):
            with self.subTest(rez[:60]):
                self.assertNotIn(self.v(rez)[0], F)

    def test_sumnivni(self):
        for rez, inshyi in (
                ("Матеріали справи № 000/1/25 направити до Верховного Суду для визначення підсудності.", "TRANSFER"),
                ("Матеріали провадження направити до Прикладного апеляційного суду для визначення підсудності.", "TRANSFER"),
                ("Заяву ОСОБА_1 , заінтересована особа: ОСОБА_2 , про встановлення факту батьківства залишити без розгляду.", "LEAVE"),
                ("Повернути ОСОБА_1 заяву про встановлення факту, що має юридичне значення.", "RETURN"),
                (f"Позов {STORONY} - задовольнити повністю. Стягнути з ОСОБА_1 заборгованість.", "DECISION")):
            with self.subTest(rez[:60]):
                vyd, i, prym = self.v(rez)
                self.assertNotIn(vyd, self.U.KINTSEVI | {"DECISION"})
                self.assertEqual(i, inshyi)
                self.assertTrue(prym)

    def test_okreme_provadzhennia(self):
        rez = "Заяву ОСОБА_1 про заміну стягувача у виконавчому листі задовольнити. Замінити стягувача."
        self.assertEqual(self.v(rez, nomer="6/000/1/25")[1], "VYRISHENO")
        self.assertEqual(self.v(rez, nomer="6/000/1/25 ~2/000/5/24")[1], "VYRISHENO")      # «~» — лише згаданий номер
        self.assertEqual(self.v(rez, nomer="2/000/5/24")[1], "")

    def test_forma_ne_zbihaietsia_zi_zmistom(self):
        vyd, inshyi, _ = self.v(f"Відкрити провадження у справі за позовом {STORONY}.", forma="Рішення")
        self.assertEqual((vyd, inshyi), ("OPEN", "DECISION"))
        self.assertEqual(self.v("Визнати ОСОБА_1 винуватим.", forma="Вирок", zah="УХВАЛИВ:")[0], "DECISION")
        self.assertEqual(self.v("Стягнути з ОСОБА_1 заборгованість.", forma="Судовий наказ", zah="НАКАЗУЮ:")[0], "DECISION")

    def test_apeliatsiinyi(self):
        self.assertEqual(self.v("Апеляційну скаргу ОСОБА_1 на рішення Прикладного районного суду повернути особі, яка її подала.")[0], "RETURN")
        self.assertEqual(self.v("Апеляційну скаргу ОСОБА_1 залишити без задоволення. Ухвалу слідчого судді - без змін.")[0], "DECISION")

    def test_zaholovok_zhinochyi_rid_i_mnozhyna(self):
        """До 1.9.0 читалися останні 1 200 знаків: з довгим роз'ясненням кінцева дія губилася."""
        rez = f"Позовну заяву {STORONY} повернути позивачу. " + "Роз'яснити позивачу порядок повторного звернення до суду. " * 30
        for z in ("УХВАЛИЛА:", "ПОСТАНОВИЛА", "П О С Т А Н О В И Л И :", "У Х В А Л И Л А :", "ухвалила:", "ВИРІШИЛА:"):
            with self.subTest(z):
                self.assertEqual(self.v(rez, zah=z)[0], "RETURN")

    def test_bez_zaholovka(self):
        t = "УХВАЛА " + "обставини справи. " * 100
        self.assertEqual(self.U.vyd_akta("Ухвала", t + "Клопотання слідчого задовольнити.")[1:], ("VYRISHENO", "резолютивної частини не знайдено"))
        self.assertEqual(self.U.vyd_akta("Ухвала", t + "Засідання відкладено на 01.02.2025.")[1:], ("", ""))   # лист-виклик


@unittest.skipIf(pd is None, "немає pandas")
class Stan(unittest.TestCase):
    def setUp(self):
        import ukhvaly_stan_sprav as U
        self.U = U
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = t.name

    def cases(self, vydy, stara=False):
        """vydy: [(вид, інший вид, дата)]."""
        d = pd.DataFrame([dict(doc_id=str(i + 1), court_code="0115", cause_num="000/7/25", judge=SUDDIA, kind=k, vyd_inshyi=z,
                               vyd_prymitka="сумнів" if z else "", adjudication_date=den, judgment_form="Ухвала", nomer_provadzhennia="")
                          for i, (k, z, den) in enumerate(vydy)])
        if stara:
            d = d.drop(columns=["vyd_inshyi", "vyd_prymitka"])
        k, a, c = [os.path.join(self.t, n + ".tsv") for n in "kac"]
        d.to_csv(k, sep="\t", index=False)
        d.drop(columns=["kind"]).to_csv(a, sep="\t", index=False)
        self.err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(self.err):
            self.U.run_cases([k, a, SUDDIA, c, "2025-03-31"])
        return pd.read_csv(c, sep="\t", dtype=str, keep_default_na=False).iloc[0]

    def test_stan_zalezhyt_vid_vydu(self):
        r = self.cases([("OPEN", "", "2025-01-10"), ("APPEAL", "LEAVE", "2025-02-10")])
        self.assertEqual(r.stan, "не встановлено")
        self.assertIn("стан залежить від виду акта 2", r.pidstava)

    def test_sumniv_bez_vplyvu(self):
        r = self.cases([("OPEN", "", "2025-01-10"), ("MOTION", "RETURN", "2025-02-10"), ("CLOSE", "", "2025-03-10")])
        self.assertEqual(r.stan, "завершена")

    def test_dva_sumnivni_akty_razom(self):
        """Кожен окремо стану не змінює, обидва разом — змінюють: справа не може бути категорично «завершена»."""
        r = self.cases([("OPEN", "", "2025-01-10"), ("CLOSE", "MOTION", "2025-02-10"), ("CLOSE", "MOTION", "2025-02-10")])
        self.assertEqual(r.stan, "не встановлено")

    def test_povernennia_pislia_vidkryttia(self):
        r = self.cases([("OPEN", "", "2025-01-10"), ("RETURN", "", "2025-02-10")])
        self.assertEqual(r.stan, "не встановлено")
        self.assertIn("після відкриття провадження", r.pidstava)
        self.assertEqual(self.cases([("RETURN", "", "2025-02-10")]).stan, "завершена")

    def test_stara_tablytsia(self):
        self.cases([("OPEN", "", "2025-01-10")], stara=True)
        self.assertIn("Повторіть крок uhv", self.err.getvalue())


class Zaholovky(unittest.TestCase):
    def test_formy(self):
        import zaholovky_akta as Z
        for z in ("УХВАЛИВ:", "УХВАЛИЛА", "УХВАЛИЛИ:", "ПОСТАНОВИЛА:", "В И Р І Ш И В :", "ЗАСУДИЛА:", "НАКАЗУЮ:", "Н А К А З У Є:",
                  "ПОВІДОМЛЯЄ:", "у х в а л и л а :", "Постановив:"):
            with self.subTest(z):
                self.assertIsNotNone(Z.pochatok_rez("текст " + z + " зміст", zapasnyi=False))
        for z in ("УХВАЛИВШИ рішення", "суд ухвалив рішення про", "постановила ухвалу"):
            with self.subTest(z):
                self.assertIsNone(Z.pochatok_rez("текст " + z + " зміст", zapasnyi=False))
        for z in ("ВСТАНОВИЛА:", "В С Т А Н О В И В:", "УСТАНОВИЛИ:"):
            self.assertIsNotNone(Z.pochatok_vstan("текст " + z + " зміст"))

    def test_keruiuchys(self):
        import zaholovky_akta as Z
        t = "мотиви. Керуючись ст. 185 ЦПК України, суд Позовну заяву повернути."
        self.assertIsNone(Z.pochatok_rez(t, zapasnyi=False))
        self.assertEqual(t[Z.pochatok_rez(t)[1]:], "Позовну заяву повернути.")

    def test_opysy_i_obshuk(self):
        import opysy_sprav as O
        import praktyka_obshuk as P
        t = "УХВАЛА ВСТАНОВИЛА: обставини. Керуючись ст. 234 КПК України, ПОСТАНОВИЛА: Клопотання задовольнити."
        self.assertTrue(O.chastyny_rishennia(t, 900)[1].startswith("ПОСТАНОВИЛА: Клопотання"))
        self.assertTrue(O.chastyny_rishennia(t, 900)[0].startswith("ВСТАНОВИЛА: обставини"))
        a, b, c = P.parts(P.norm(t))
        self.assertEqual((a.strip(), c), ("УХВАЛА", "ПОСТАНОВИЛА: Клопотання задовольнити."))
        self.assertTrue(b.startswith("ВСТАНОВИЛА"))


@unittest.skipIf(pd is None, "немає pandas")
class Stroky(unittest.TestCase):
    def test_pidsumkova(self):
        import stroky_porivniannia as S
        for rez, ochik in ((f"Цивільну справу за позовом {STORONY} передати на розгляд до Прикладного районного суду.", "tak"),
                           (f"Позовну заяву {STORONY} залишити без розгляду.", "tak"),
                           (f"Зустрічну позовну заяву {STORONY} повернути позивачу.", "ni"),
                           ("Повернути ОСОБА_1 заяву про встановлення факту, що має юридичне значення.", "sumnivno"),
                           ("Відкласти розгляд справи.", "ni")):
            with self.subTest(rez[:50]):
                self.assertEqual(S.pidsumkova(akt(rez, "УХВАЛИЛА:")), ochik)

    def test_stan(self):
        import datetime as dt
        import stroky_porivniannia as S
        teksty = {"1": akt("Прийняти позовну заяву до розгляду та відкрити провадження у справі."),
                  "2": akt(f"Цивільну справу за позовом {STORONY} передати на розгляд до Прикладного районного суду."),
                  "3": akt("Заяву ОСОБА_1 , заінтересована особа ОСОБА_2 , про встановлення факту залишити без розгляду.")}
        docs = lambda *n: [dict(doc_id=i, adj=dt.date(2025, 1, int(i)), judgment_code="5", category_code="") for i in n]
        self.assertIsNone(S.stan_nezavershenoi(docs("1", "2"), dt.date(2025, 3, 1), teksty.get))
        self.assertEqual(S.stan_nezavershenoi(docs("1", "3"), dt.date(2025, 3, 1), teksty.get)["stan"], "стан не встановлено")
        self.assertEqual(S.stan_nezavershenoi(docs("1"), dt.date(2025, 3, 1), teksty.get)["stan"], "незавершена")


class Portal(unittest.TestCase):
    def test_judge_za_osoboiu(self):
        import protokoly_portal as PP
        pole = "Суддя-доповідач: Вигаданий Остап Орестович"
        a = lambda j: types.SimpleNamespace(case=None, court=None, judge=j)
        for j, ochik in (("Вигаданий О. О.", True), ("Вигаданий Остап Орестович", True), ("Остап Орестович Вигаданий", True),
                         ("Вигаданий", True), ("Вигаданий П. О.", False), ("Вигадан", False)):
            with self.subTest(j):
                self.assertEqual(PP.match({"JUDGES": pole}, a(j)), ochik)


if __name__ == "__main__":
    unittest.main()
