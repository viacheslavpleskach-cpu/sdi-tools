"""Офлайн-тести strok_apeliatsii.py (реєстр пропозицій, № 421, 453): строк апеляції в рішенні проти спеціальної норми КАС.
Усі тексти вигадані, імен і справжніх номерів справ немає.

Автор: В'ячеслав Плескач. З 25.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import contextlib
import csv
import io
import os
import sys
import tempfile
import unittest

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import strok_apeliatsii as S  # noqa: E402

VYK = ("РІШЕННЯ за позовом Товариства «Вигадка» до Вигаданого відділу державної виконавчої служби про скасування постанови, "
       "ВСТАНОВИВ: … ")
NOR = "Відповідно до статті 287 Кодексу адміністративного судочинства України … ВИРІШИВ: позов задовольнити. "
D30 = "Апеляційна скарга на рішення суду подається до апеляційного суду протягом тридцяти днів з дня його проголошення."
D10 = "Апеляційна скарга на рішення суду подається до апеляційного суду протягом десяти днів з дня його проголошення."


def stan(t, **k):
    return S.perevirka(t, **k)["stan"]


def zapusk(*a):
    with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()):
        kod = S.main(list(a))
    return kod, o.getvalue()


class Stany(unittest.TestCase):
    def test_vykonavets(self):
        self.assertEqual(stan(VYK + NOR + D10), "збігається")
        z = S.perevirka(VYK + NOR + D30)
        self.assertEqual((z["stan"], z["stattia"], z["treba"], z["nazvano"]), ("розбіжність", "287", "10", "30"))
        self.assertEqual(stan(VYK + NOR + D10 + " " + D30), "названо обидва")

    def test_katehoriia_bez_posylannia_na_normu(self):
        kat = "дій органів державної виконавчої служби"
        self.assertEqual(stan(VYK + D30, katehoriia=kat), "розбіжність")
        self.assertEqual(stan(VYK + D30), "загальний порядок")

    def test_vykonavets_lyshe_zghadanyi(self):
        t = "РІШЕННЯ за позовом особи до Пенсійного фонду, ВСТАНОВИВ: державний виконавець відкрив провадження. " + NOR
        self.assertEqual(stan(t + D30, katehoriia="примусового виконання"), "загальний порядок")

    def test_propushcheno_slovo_dniv(self):
        z = S.perevirka(VYK + NOR + "Апеляційна скарга подається протягом десяти з дня його проголошення.")
        self.assertEqual((z["stan"], z["prymitka"]), ("збігається", "пропущено слово «днів»"))

    def test_formy_zapysu_stroku(self):
        for s, n in (("протягом 10 днів", {10}), ("у десятиденний строк", {10}), ("у дводенний строк", {2}), ("протягом двох днів", {2}),
                     ("протягом 30 (тридцяти) днів", {30}), ("не пізніше дня, наступного за днем", {1}), ("до суду", set())):
            self.assertEqual(S.stroky(s), n, s)

    def test_lyshe_norma_i_bez_stroku(self):
        self.assertEqual(stan(VYK + NOR + "Рішення може бути оскаржене в апеляційному порядку за правилами ст. 287 КАС."), "лише норма")
        self.assertEqual(stan(VYK + NOR + "Рішення може бути оскаржене в апеляційному порядку."), "строку не названо")

    def test_oboronni_zakupivli(self):
        n = "Справу розглянуто за статтею 282 КАС щодо закупівель для потреб оборони. "
        self.assertEqual(stan("РІШЕННЯ за позовом ТОВ «Вигадка» до державного замовника про скасування рішення. " + n + D30), "розбіжність")
        self.assertEqual(stan("РІШЕННЯ за позовом ТОВ «Вигадка» до Державної аудиторської служби про скасування висновку. " + n + D30),
                         "загальний порядок")

    def test_podatkova_zaiava_i_pozov(self):
        n = " про адміністративний арешт майна. Стаття 283 Кодексу адміністративного судочинства України … "
        self.assertEqual(stan("РІШЕННЯ за заявою податкового органу" + n + D30), "розбіжність")
        self.assertEqual(stan("РІШЕННЯ у порядку спрощеного позовного провадження за позовом податкового органу" + n + D30), "загальний порядок")

    def test_likarski_zasoby(self):
        n = "Заяву про зупинення торгівлі лікарськими засобами розглянуто за статтею 284-1 КАС. "
        z = S.perevirka("РІШЕННЯ за заявою органу державного контролю до ТОВ «Вигадка» про зупинення торгівлі. " + n + D30, data="2027-01-01")
        self.assertEqual((z["stan"], z["stattia"], z["treba"]), ("розбіжність", "284-1", "10"))
        self.assertEqual(stan("РІШЕННЯ за заявою органу державного контролю. " + n + D10, data="2027-01-01"), "збігається")
        self.assertFalse(S.stattia_u_teksti("стаття 284-1 КАС", "284"))

    def test_norma_shche_ne_chynna(self):
        """Зовнішній аудит 26.12.2026, № 2: ст. 284-1 КАС діє з 01.01.2027, а «збігається» було й для раніших рішень."""
        t = "РІШЕННЯ за заявою органу державного контролю. Лікарські засоби, стаття 284-1 КАС. ВИРІШИВ: заяву задовольнити. " + D10
        self.assertEqual(stan(t, data="2026-12-31"), "норма ще не чинна")
        self.assertEqual(stan(t, data="2027-01-01"), "збігається")
        self.assertEqual(stan(D10, stattia="284-1", data="2026-12-31"), "норма ще не чинна")
        z = S.perevirka(t, data="")                                                    # дати рішення у вибірці немає
        self.assertEqual(z["stan"], "норма ще не чинна")
        self.assertIn("дати рішення немає", z["prymitka"])
        z = S.perevirka(VYK + "Стаття 284-1 КАС, лікарські засоби. " + NOR + D10, data="2026-12-31")   # чинна норма — далі як завжди
        self.assertEqual((z["stan"], z["stattia"]), ("збігається", "287"))

    def test_strok_lyshe_z_rezoliutyvnoi(self):
        """Зовнішній аудит 26.12.2026, № 3: строк з історії справи підтверджував роз'яснення, якого в рішенні немає."""
        t = VYK + "Апеляційну скаргу подано протягом 10 днів. " + NOR
        z = S.perevirka(t)
        self.assertEqual((z["stan"], z["nazvano"]), ("строку не названо", ""))
        self.assertEqual(stan(t + D10), "збігається")
        self.assertEqual(stan(t + D30), "розбіжність")
        # «суд, який ухвалив рішення» в останньому абзаці — не початок резолютивної частини
        self.assertEqual(stan(VYK + NOR + D10 + " Скарга подається через суд, який ухвалив оскаржуване рішення."), "збігається")

    def test_mynula_podiia_i_porozhnia_chastyna(self):
        """Другий раунд, № 3: строк з опису події не підтверджує роз'яснення — ні з порожньою резолютивною частиною, ні без «вирішив»."""
        for t in ("Апеляційну скаргу подано протягом 10 днів. ВИРІШИВ:", "Суд установив, що апеляційну скаргу подано протягом 10 днів. Позов задовольнити.",
                  "Позивач подав апеляційну скаргу протягом десяти днів.", D10 + " ВИРІШИВ:"):
            z = S.perevirka(t, stattia="287")
            self.assertEqual((z["stan"], z["nazvano"]), ("строку не названо", ""), t)
        for t in (D10, "Апеляційна скарга може бути подана протягом десяти днів з дня його проголошення.", "Рішення може бути оскаржено в апеляційному порядку протягом десяти днів з дня його проголошення."):
            z = S.perevirka("Позов задовольнити. " + t, stattia="287")
            self.assertEqual(z["stan"], "збігається", t)
            self.assertIn("«вирішив» немає", z["prymitka"])
            self.assertEqual(S.perevirka("ВИРІШИВ: позов задовольнити. " + t, stattia="287")["prymitka"], "", t)

    def test_insha_odynytsia(self):
        for s in ("10 робочих днів", "десяти робочих днів", "двох тижнів", "одного місяця"):
            z = S.perevirka(f"ВИРІШИВ: позов задовольнити. Апеляційна скарга подається протягом {s} з дня його проголошення.", stattia="287")
            self.assertEqual(z["stan"], "інша одиниця строку", s)
            self.assertIn(s, z["prymitka"])
        self.assertIn("інша одиниця строку", S.POHANI)

    def test_pochatok_stroku(self):
        """Зовнішній аудит 26.12.2026, № 11: ч. 6 ст. 287 — з дня проголошення."""
        r = VYK + NOR + "Апеляційна скарга подається протягом десяти днів з дня "
        z = S.perevirka(r + "отримання копії рішення.")
        self.assertEqual(z["stan"], "збігається")
        self.assertIn("початок строку", z["prymitka"])
        self.assertIn("ч. 1 ст. 295", S.perevirka(r + "складення повного судового рішення.")["prymitka"])
        self.assertEqual(S.perevirka(r + "його проголошення.")["prymitka"], "")
        self.assertEqual(S.perevirka(r + "його проголошення, а якщо проголошено вступну та резолютивну частини, — з дня складення повного рішення.")["prymitka"], "")
        self.assertEqual(S.perevirka("ВИРІШИВ: позов задовольнити. Апеляційна скарга подається протягом 30 днів з дня складення повного рішення.")["prymitka"], "")

    def test_kilka_statei_z_odnym_strokom(self):
        """Зовнішній аудит 26.12.2026, № 15: ст. 286 і 288 по 10 днів — «кілька норм», як обіцяє опис."""
        t = "Вступ без ознак. " * 200 + "Статті 286, 288 КАС: адміністративне правопорушення, примусове видворення. ВИРІШИВ: відмовити. "
        z = S.perevirka(t + D10)
        self.assertEqual((z["stan"], z["stattia"], z["treba"]), ("кілька норм", "286, 288", "10"))
        self.assertIn("строк однаковий", z["prymitka"])
        self.assertEqual(stan(t + D30), "розбіжність")                                # 30 днів не підходить за жодною

    def test_kilka_norm(self):
        t = "Вступ без ознак. " * 200 + "Статті 283, 289-4 КАС: адміністративний арешт, медіа. "
        self.assertEqual(stan(t + D30), "кілька норм")

    def test_indeks_statti(self):
        self.assertTrue(S.stattia_u_teksti("статті 9, 77, 287 КАС", "287"))
        self.assertTrue(S.stattia_u_teksti("стаття 289–2 КАС", "289-2"))
        self.assertFalse(S.stattia_u_teksti("стаття 289-2 КАС", "289"))
        self.assertFalse(S.stattia_u_teksti("стаття 283-2 КАС", "283"))
        self.assertFalse(S.stattia_u_teksti("стаття 287 Цивільного кодексу", "287"))

    def test_porozhnii(self):
        self.assertEqual(stan("  \n"), "тексту немає")


class Komandy(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)

    def shliakh(self, nazva, tekst):
        p = os.path.join(self.t.name, nazva)
        with open(p, "w", encoding="utf-8") as f:
            f.write(tekst)
        return p

    def test_proiekt(self):
        self.assertEqual(zapusk("proiekt", "--fail", self.shliakh("a.txt", VYK + NOR + D10))[0], 0)
        kod, o = zapusk("proiekt", "--fail", self.shliakh("b.txt", VYK + NOR + D30))
        self.assertEqual(kod, 1)
        self.assertIn("ст. 287 КАС; треба — 10 дн.; названо — 30", o)
        self.assertEqual(zapusk("proiekt", "--fail", self.shliakh("v.txt", D30), "--stattia", "282")[0], 1)
        self.assertEqual(zapusk("proiekt", "--fail", self.shliakh("v.rtf", D30))[0], 2)
        self.assertEqual(zapusk("proiekt", "--fail", os.path.join(self.t.name, "nema.txt"))[0], 2)

    def test_proiekt_prymitka_i_data(self):
        """Другий раунд, № 2, 11: з приміткою — «⚠», а не «✓»; без --data сказано, що взято сьогоднішню."""
        p = self.shliakh("p.txt", VYK + NOR + "Апеляційна скарга подається протягом десяти днів з дня отримання копії рішення.")
        kod, o = zapusk("proiekt", "--fail", p)
        self.assertEqual(kod, 1)
        self.assertNotIn("✓", o)
        self.assertIn("--data не задано", o)
        self.assertNotIn("--data не задано", zapusk("proiekt", "--fail", p, "--data", "01.12.2026")[1])

    def test_vybirka_potrebuie_zvirky(self):
        self.shliakh("1.txt", VYK + NOR + "Апеляційна скарга подається протягом десяти днів з дня отримання копії рішення.")
        self.shliakh("2.txt", VYK + NOR + D10)
        v = self.shliakh("v.tsv", "doc_id\tcause_num\tadjudication_date\n1\t000/1/25\t2025-01-01\n2\t000/2/25\t2025-01-01\n")
        self.assertIn("збігається 2; потребує звірки (є примітка) 1", zapusk("vybirka", "--in", v, "--dir", self.t.name, "--out", os.path.join(self.t.name, "rez"))[1])

    def test_proiekt_docx(self):
        import docx
        d = docx.Document()
        for r in (VYK, NOR, D30):
            d.add_paragraph(r)
        p = os.path.join(self.t.name, "r.docx")
        d.save(p)
        self.assertEqual(zapusk("proiekt", "--fail", p)[0], 1)

    def test_vybirka(self):
        for i, x in ((1, D30), (2, D30), (3, D10)):
            self.shliakh(f"{i}.txt", VYK + NOR + x)
        r = [("1", "000/1/25"), ("2", "000/1/25"), ("3", "000/2/25"), ("4", "000/3/25"), ("../1", "000/4/25")]
        v = self.shliakh("v.tsv", "doc_id\tcause_num\tadjudication_date\n" + "".join(f"{a}\t{b}\t2025-01-01\n" for a, b in r))
        vykh = os.path.join(self.t.name, "rez")
        kod, o = zapusk("vybirka", "--in", v, "--dir", self.t.name, "--out", vykh)
        self.assertEqual(kod, 0)
        self.assertIn("повторних публікацій пропущено: 1", o)
        with open(vykh + ".tsv", encoding="utf-8") as f:
            s = {x["doc_id"]: x["stan"] for x in csv.DictReader(f, delimiter="\t")}
        self.assertEqual(s, {"1": "розбіжність", "3": "збігається", "4": "тексту немає", "../1": "тексту немає"})

    def test_data_rishennia(self):
        t = "РІШЕННЯ за заявою органу державного контролю. Лікарські засоби, стаття 284-1 КАС. ВИРІШИВ: заяву задовольнити. " + D10
        p = self.shliakh("1.txt", t)
        self.shliakh("2.txt", t)
        self.assertEqual(zapusk("proiekt", "--fail", p, "--data", "31.12.2026")[0], 1)
        self.assertEqual(zapusk("proiekt", "--fail", p, "--data", "2027-01-01")[0], 0)
        self.assertEqual(zapusk("proiekt", "--fail", p, "--data", "31.02.2027")[0], 2)
        v, vykh = self.shliakh("v.tsv", "doc_id\tcause_num\tadjudication_date\n1\t000/1/26\t2026-12-31\n2\t000/2/27\t2027-01-01\n"), os.path.join(self.t.name, "rez")
        self.assertEqual(zapusk("vybirka", "--in", v, "--dir", self.t.name, "--out", vykh)[0], 0)
        with open(vykh + ".tsv", encoding="utf-8") as f:
            self.assertEqual([x["stan"] for x in csv.DictReader(f, delimiter="\t")], ["норма ще не чинна", "збігається"])

    def test_vybirka_bez_kolonky(self):
        self.assertEqual(zapusk("vybirka", "--in", self.shliakh("p.tsv", "id\n1\n"), "--dir", self.t.name)[0], 2)

    def kodeks(self, zamina=None, dodaty="", bez=(), nazva="kas.txt"):
        uryvky = {"280": "подається не пізніше дня, наступного за днем", "281": "подається не пізніше дня, наступного за днем",
                  "282": "у дводенний строк з дня їх проголошення", "283-2": "протягом 15 днів з дня їх проголошення",
                  "284": "протягом десяти днів з дня їх постановлення", "284-1": "протягом 10 днів з дня їх проголошення", "286": "протягом десяти днів з дня його проголошення",
                  "288": "в десятиденний строк з дня їх проголошення", "289": "в десятиденний строк з дня проголошення",
                  "289-1": "у десятиденний строк з дня їх проголошення", "289-2": "в десятиденний строк із дня їх проголошення",
                  "289-4": "протягом двадцяти днів з дня проголошення"}
        uryvky.update(zamina or {})
        r = [f"Стаття {n}. Назва\n{uryvky.get(n, 'протягом десяти днів з дня їх проголошення')}" for n in S.NORMY if n not in bez]
        r.append("Стаття 278. Назва\nможуть бути подані у дводенний строк з дня їх проголошення")
        return self.shliakh(nazva, "\n".join(r) + "\n" + dodaty)

    def test_norma(self):
        self.assertEqual(zapusk("norma", "--tekst", self.kodeks())[0], 0)
        kod, o = zapusk("norma", "--tekst", self.kodeks({"287": "протягом п'яти днів з дня їх проголошення"}))
        self.assertEqual(kod, 1)
        self.assertIn("ст. 287: у тексті немає строку", o)

    def test_norma_stattia_shche_ne_chynna(self):
        kod, o = zapusk("norma", "--tekst", self.kodeks(bez=("284-1",), nazva="2747-15_20261023.txt"))
        self.assertEqual(kod, 0)
        self.assertIn("ст. 284-1: набирає чинності 2027-01-01", o)
        self.assertEqual(zapusk("norma", "--tekst", self.kodeks(bez=("284-1",), nazva="2747-15_20270101.txt"))[0], 1)

    def test_norma_nova_stattia(self):
        kod, o = zapusk("norma", "--tekst", self.kodeks(dodaty="Стаття 289-11. Нова\nАпеляційні скарги подаються протягом трьох днів\n"))
        self.assertEqual(kod, 1)
        self.assertIn("ст. 289-11", o)

    def test_norma_ne_toi_akt(self):
        self.assertEqual(zapusk("norma", "--tekst", self.shliakh("x.txt", "Стаття 1. Щось"))[0], 2)


if __name__ == "__main__":
    unittest.main()
