"""Офлайн-тести motyvy_vytiah.py (реєстр пропозицій СДІ, № 394): витяг мотивів із теки постанов.

Автор: В'ячеслав Плескач. Тексти складено за зразком постанов; номери, імена й обставини вигадані.
"""
import contextlib
import csv
import io
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import motyvy_vytiah as mv  # noqa: E402

SHABLON = "Перевіряючи законність та обґрунтованість судових рішень, колегія суддів виходить із загальних засад адміністративного судочинства."
NORMA = "Відповідно до пункту 44.1 статті 44 Податкового кодексу України платники податків зобов'язані вести облік доходів і витрат."
STORONA = "Не погоджуючись із рішенням, позивач подав скаргу, у якій зазначає, що суд першої інстанції не дослідив доказів оплати товару."
PEREKAZ = "Відмовляючи в задоволенні позову, суд першої інстанції виходив з того, що позивач не надав доказів перевезення товару."
ZAHALNA = "Отже, суди попередніх інстанцій не з'ясували всіх обставин, що мають значення для правильного вирішення справи."


def pomylka(n):
    return f"Суд першої інстанції не врахував, що склад № {n} у селі {chr(1072 + n) * 60} згорів до початку перевірки, а накладні подано ще {n} травня."


def postanova(*abzatsy, rez="ПОСТАНОВИВ:\nСкаргу задовольнити."):
    return "Верховний Суд розглянув справу.\nВСТАНОВИВ:\n" + "\n".join(abzatsy) + "\n" + rez


class Osnova(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)

    def vytiah(self, teksty, spravy=None, **k):
        for d, t in teksty.items():
            with open(os.path.join(self.t.name, d + ".txt"), "w", encoding="utf-8") as h:
                h.write(t)
        r = [{"doc_id": d, "cause_num": (spravy or {}).get(d, f"320/{d}/25")} for d in teksty]
        return {x["doc_id"]: (s, v) for x, s, v in mv.vytiah(r, self.t.name, **k)}


class TestVidbir(Osnova):
    def test_lyshe_motyv_spravy(self):
        """Норма, доводи сторони й переказ рішення попередньої інстанції до витягу не входять."""
        stan, v = self.vytiah({"1": postanova(NORMA, STORONA, PEREKAZ, pomylka(1))})["1"]
        self.assertEqual(stan, "мотиви")
        self.assertEqual([(p, t) for _, p, t in v], [("помилка", pomylka(1))])

    def test_rezoliutyvna_ne_vkhodyt(self):
        v = self.vytiah({"1": postanova(pomylka(1), rez="ПОСТАНОВИЛА:\nРішення, у якому суд першої інстанції не врахував доказів про згорілий склад і накладні, скасувати.")})["1"][1]
        self.assertEqual(len(v), 1)

    def test_shablon_vidkydaietsia_a_povtorna_publikatsiia_ni(self):
        """Поріг — різні справи: три публікації однієї постанови шаблону не створюють."""
        t = {str(i): postanova(SHABLON, pomylka(i)) for i in range(1, 4)}
        self.assertTrue(all(SHABLON not in [x[2] for x in v] for _, v in self.vytiah(t).values()))
        odna = self.vytiah(t, spravy={d: "320/1/25" for d in t})
        self.assertTrue(all(SHABLON in [x[2] for x in v] for _, v in odna.values()))
        self.assertTrue(all(SHABLON in [x[2] for x in v] for _, v in self.vytiah(t, spilnykh=0).values()))

    def test_povtorna_pomylka_lyshaietsia(self):
        """Той самий мотив у кількох справах — не шаблон, доки він не в п'ятій частині вибірки."""
        t = {str(i): postanova(pomylka(3) if i <= 3 else pomylka(i)) for i in range(1, 31)}
        r = self.vytiah(t)
        self.assertEqual([r[str(i)][1][0][2] for i in (1, 2, 3)], [pomylka(3)] * 3)
        odnakovi = self.vytiah({str(i): postanova(pomylka(3)) for i in range(1, 31)})
        self.assertEqual({s for s, _ in odnakovi.values()}, {"лише загальні фрази"})

    def test_zahalna_fraza_ostannia(self):
        """Коли місця мало, лишається конкретна помилка, а не підсумкова фраза без змісту."""
        v = self.vytiah({"1": postanova(pomylka(1), ZAHALNA)}, znakiv=len(pomylka(1)) + 5)["1"][1]
        self.assertEqual([x[1] for x in v], ["помилка"])
        v = self.vytiah({"1": postanova(ZAHALNA)})["1"][1]
        self.assertEqual([x[1] for x in v], ["загальна"])

    def test_ne_sprostovuiut_ne_pomylka(self):
        self.assertIsNone(mv.POMYLKA.search("Доводи скарги не спростовують правильних висновків суду першої інстанції."))
        self.assertIsNotNone(mv.POMYLKA.search("Поза увагою судів попередніх інстанцій залишилися показання свідків."))

    def test_poriadok_i_obrizannia(self):
        dovhyi = "Суд першої інстанції помилково визнав склад згорілим, " + "бо акт огляду складено іншою датою " * 40
        v = self.vytiah({"1": postanova(pomylka(1), dovhyi)}, abzats=200, znakiv=5000)["1"][1]
        self.assertEqual([x[0] for x in v], [0, 1])
        self.assertTrue(v[1][2].endswith("…") and len(v[1][2]) <= 201)


class TestStany(Osnova):
    def test_stany(self):
        with open(os.path.join(self.t.name, "_publikatsii.tsv"), "w", encoding="utf-8") as h:
            h.write("doc_id\tpublikatsiia\n2\tскорочена (вступна й резолютивна частини)\n")
        r = self.vytiah({"1": postanova(NORMA), "2": postanova(pomylka(2)), "3": pomylka(3), "4": postanova(pomylka(4))})
        self.assertEqual([r[d][0] for d in "1234"], ["лише загальні фрази", "без мотивів", "межі не встановлено", "мотиви"])
        self.assertEqual(mv.vytiah([{"doc_id": "9"}], self.t.name)[0][1:], ("тексту немає", []))

    def test_vyraz(self):
        r = self.vytiah({"1": postanova(NORMA, pomylka(1)), "2": postanova(pomylka(2))}, vyraz=re.compile("статті 44"))
        self.assertEqual(r["1"][1], [(0, "збіг", NORMA)])
        self.assertEqual(r["2"], ("немає збігів", []))


class TestZapusk(Osnova):
    def zapusk(self, vkhid, *dod):
        f = os.path.join(self.t.name, "v.tsv")
        with open(f, "w", encoding="utf-8") as h:
            h.write(vkhid)
        b = io.StringIO()
        with contextlib.redirect_stdout(b):
            mv.main(["--in", f, "--dir", self.t.name, "--out", os.path.join(self.t.name, "o"), *dod])
        return b.getvalue()

    def test_faily_i_pidsumok(self):
        with open(os.path.join(self.t.name, "1.txt"), "w", encoding="utf-8") as h:
            h.write(postanova(pomylka(1)))
        out = self.zapusk("doc_id\tcause_num\tadjudication_date\n1\t320/1/25\t2026-01-02\n1\t320/1/25\t2026-01-02\n2\t320/2/25\t2026-01-03\n../x\t\t\n")
        self.assertIn("Постанов: 2, справ: 2. мотиви — 1; тексту немає — 1", out)
        self.assertIn("нечисловим doc_id пропущено: 1", out)
        self.assertIn("Справ лише 2", out)
        with open(os.path.join(self.t.name, "o.tsv"), encoding="utf-8", newline="") as h:
            r = list(csv.DictReader(h, delimiter="\t"))
        self.assertEqual([(x["doc_id"], x["stan"], x["poznachka"]) for x in r], [("1", "мотиви", "помилка"), ("2", "тексту немає", "")])

    def test_pomylky_vkhodu(self):
        for v in ("a\tb\n1\t2\n", "doc_id\n", "doc_id\nabc\n"):
            with self.assertRaises(SystemExit):
                self.zapusk(v)
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.zapusk("doc_id\n1\n", "--vyraz", "(")


if __name__ == "__main__":
    unittest.main()
