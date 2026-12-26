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
        z = S.perevirka("РІШЕННЯ за заявою органу державного контролю до ТОВ «Вигадка» про зупинення торгівлі. " + n + D30)
        self.assertEqual((z["stan"], z["stattia"], z["treba"]), ("розбіжність", "284-1", "10"))
        self.assertEqual(stan("РІШЕННЯ за заявою органу державного контролю. " + n + D10), "збігається")
        self.assertFalse(S.stattia_u_teksti("стаття 284-1 КАС", "284"))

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
