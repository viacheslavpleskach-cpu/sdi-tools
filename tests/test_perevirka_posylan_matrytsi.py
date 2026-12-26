"""Постійний контроль perevirka_posylan.py (зовнішній аудит, шостий раунд; версія 1.8.0). Автор: В'ячеслав Плескач.

1. Матриці: tests/matrytsi/sdi_matrix.py — матриця аудитора без змін (483 перевірки), sdi_matrix_2.py — наша, складена до зміни правил (21 412).
   Очікування в них не змінюють під код; нові сценарії — окремим файлом.
2. Вигадані слова: жодна незнайома назва документа чи органу не робить його дату датою судового акта.
3. Окремі правила 1.8.0. Номери справ, дати й назви вигадані."""
import importlib.util
import os
import random
import subprocess
import sys
import tempfile
import unittest

KORIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KORIN)
import perevirka_posylan as p  # noqa: E402

N, A, B = "№ 123/1/26", "02.01.2026", "01.01.2026"
DOCX = all(importlib.util.find_spec(m) for m in ("docx", "openpyxl"))


def zv(tekst, data="2026-01-01", vyd=None, akty=None, sprava="123/1/26"):
    """Результат для тексту з одним [посиланням]."""
    pered, r = tekst.split("[")
    napys, pislia = r.split("]")
    x = dict(doc_id="123456782", napys=napys, kontekst=pered + napys + pislia, poz=len(pered), pered=pered, pislia=pislia, poperednie="", de="")
    m = dict(cause_num=sprava, adjudication_date=data, court_code="2601")
    if vyd:
        m["judgment_code"] = vyd
    return p.zvirka(x, m, "РІШЕННЯ", {}, akty=akty)


def chystyi(o):
    return (o["stan"], o["prymitka"]) == ("збіг", "")


class TestMatrytsi(unittest.TestCase):
    def zapusk(self, skrypt, *argy):
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, os.path.join(KORIN, "tests", "matrytsi", skrypt), os.path.join(d, "o.csv"), *argy], cwd=KORIN, capture_output=True, text=True, encoding="utf-8",
                               env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-1500:])

    @unittest.skipUnless(DOCX, "немає python-docx чи openpyxl")
    def test_matrytsia_audytora(self):
        self.zapusk("sdi_matrix.py")

    @unittest.skipUnless(DOCX, "немає python-docx чи openpyxl")
    def test_matrytsia_2(self):
        self.zapusk("sdi_matrix_2.py")


class TestVyhadaniSlova(unittest.TestCase):
    """Перелік назв документів і органів не потрібен: вигадане слово ніколи не дає хибного «збігу»."""
    SKLADY = "ба ве ги до зу кла мре ня по рус ти фо хи ців шу ля дрі гон вар мек".split()
    RECHENNIA = ("Ухвалою від {A} розглянуто {x} від {B} у справі {N} [тут].", "{X} у справі {N} від {B} [тут].", "У справі {N} досліджено {x} від {B} [тут].",
                 "Ухвалою від {A} розглянуто {x} від {B} у справі [{N}].", "[{X} від {B}] у справі {N}, ухвала від {A}.", "{X} ({B}) у справі {N} [тут].", "{X} {B} у справі {N} [тут].",
                 "Рішення від {A}, змінене {x} від {B}, у справі {N} [тут].")

    def test_vyhadani(self):
        g = random.Random(6)
        slovo = lambda k: "".join(g.choice(self.SKLADY) for _ in range(g.randint(1, 3))) + g.choice(k)
        for _ in range(3000):
            r = [slovo(("ного", "ської", "ового"))] * g.randint(0, 1) + [slovo(("а", "ства", "ора"))]
            x = g.choice(("рішення", "постанову", "ухвалу", slovo(("ення", "ок", "ація", "ник")))) + " " + " ".join(r)
            t = g.choice(self.RECHENNIA).format(A=A, B=B, N=N, x=x, X=x.capitalize())
            self.assertFalse(chystyi(zv(t)), t)

    def test_vidome_lyshaietsia(self):
        for x in ("висновок гоніварного мекбаства", "рішення НВКЗРП", "постанову гоніварної ради"):
            self.assertTrue(chystyi(zv(f"Ухвалою від {A} розглянуто {x} від {B} у справі {N} [тут].", "2026-01-02")), x)


class TestPriamaOznaka(unittest.TestCase):
    def test_ne_sudovi(self):
        for t in ("Постановою Верховного Суду від {A} скасовано ухвалу Третьої Дисциплінарної палати ВРП від {B} у справі {N} [тут].", "Рішенням від {A} враховано проєкт ухвали від {B} у справі {N} [тут].",
                  "Протокольне рішення від {B} у справі {N} [тут].", "Висновок експерта у справі {N} від {B} [тут].", "Ухвала про долучення висновку експерта від {B} [тут] у справі {N}.",
                  "Рішення зборів суддів окружного адміністративного суду від {B} у справі {N} [тут].", "У справі {N} розмір визначено станом на 01.01.2025, {B} [тут]."):
            with self.subTest(t):
                self.assertNotEqual(zv(t.format(A=A, B=B, N=N))["stan"], "збіг")

    def test_sudovi(self):
        for t in ("Висновок Верховного Суду від {B} у справі {N} [тут].", "Верховний Суд {B} скасував рішення у справі {N} [тут].", "Постанова судової палати з розгляду справ щодо захисту соціальних прав Касаційного адміністративного суду у складі Верховного Суду від {B} у справі {N} [тут].",
                  "Ухвала про залишення позову без руху від {B} у справі {N} [тут].", "Постанови Верховного Суду, зокрема, від 05.05.2025 у справі № 456/2/25 (пункт 41), від {B} у справі {N} [тут].", "Ухвала іншого судді від {B} у справі {N} [тут].",
                  "Рішення Окружного адміністративного суду міста Києва від {B} р. у справі {N} [тут].", "Див. {N} від {B} [тут]."):
            with self.subTest(t):
                self.assertTrue(chystyi(zv(t.format(B=B, N=N))), zv(t.format(B=B, N=N)))

    def test_nerozpiznanyi_akt_blyzhche(self):
        """Ближче до посилання — акт із незнайомою назвою суду: дальша дата нічого не підтверджує."""
        o = zv(f"Рішення від {A}, залишене без змін постановою ХСЮС від {B} у справі {N} [тут].", "2026-01-02")
        self.assertEqual(o["stan"], "увага")
        self.assertIn("ближче до посилання", o["prymitka"])

    def test_nomer_akta_vrp(self):
        self.assertEqual(p.spravy("Рішення № 1942/0/15-26, справа № 123/1/26-а, № 757/99999/24-к"), ["123/1/26-а", "757/99999/24-к"])

    def test_pidstavy(self):
        o = zv(f"Ухвалою від {A} розглянуто висновок експерта від {B} у справі {N} [тут].", "2026-01-02", "5")
        self.assertEqual(o["zvireno"], "номер, дата, вид акта")
        self.assertIn("01.01.2026 — іншого документа", o["dokaz"])
        self.assertEqual(zv(f"Див. [{N}].")["zvireno"], "лише номер")

    def test_metadani_bez_daty(self):
        for d in (None, ""):
            o = zv(f"Ухвала від {B} у справі {N} [тут].", d)
            self.assertEqual(o["stan"], "увага")
            self.assertIn("немає дати", o["prymitka"])

    def test_lantsiuh_shvydko(self):
        """Довгий перелік не спричиняє перебору (перша редакція правила зависала)."""
        t = "у постановах Верховного Суду " + ", ".join(f"від 05.05.2025 у справі № {i}/2/25 (пункт {i})" for i in range(100, 160)) + " та рішення Касаційного адміністративного суду у складі Верховного Суду " * 20
        with self.subTest():
            p.rol_daty(t + "від 01.01.2026", len(t) + 4, len(t) + 14)


class TestVydAkta(unittest.TestCase):
    def test_vyd(self):
        t = f"Рішення від {B} у справі {N} [тут]."
        self.assertTrue(chystyi(zv(t, vyd="3")))
        o = zv(t, vyd="5")
        self.assertEqual(o["stan"], "увага")
        self.assertIn("вид акта: у реєстрі — ухвала, у документі — «рішення»", o["prymitka"])
        self.assertTrue(chystyi(zv(t)))                      # виду в метаданих немає — не звіряється

    def test_ukhvala_toho_samoho_dnia(self):
        akty = [dict(adjudication_date="2026-01-01 00:00:00", judgment_code=k) for k in "25"]
        t = f"Див. {N} від {B} [тут]."
        self.assertIn("того самого дня в цій справі є й постанова", zv(t, vyd="5", akty=akty)["prymitka"])
        self.assertTrue(chystyi(zv(t, vyd="2", akty=akty)))
        self.assertTrue(chystyi(zv(t, vyd="5", akty=akty[1:])))
        self.assertEqual(zv(t, vyd="10")["stan"], "увага")   # окрема думка, про яку документ не каже
        self.assertEqual(zv(f"Див. [{N}].", vyd="5")["stan"], "увага")
        self.assertEqual(zv(f"Див. ухвалу у справі [{N}].", vyd="5")["stan"], "збіг")

    def test_data_aktu_inshoho_vydu(self):
        t = f"Приклад: [ухвала] в справі {N}, постанова від {A}."
        o = zv(t, "2026-01-02", "5")
        self.assertEqual(o["stan"], "увага")
        self.assertIn("іншого виду", o["prymitka"])
        self.assertEqual((zv(t, "2026-01-01", "5")["stan"], zv(t, "2026-01-01", "5")["zvireno"]), ("збіг", "лише номер"))


@unittest.skipUnless(DOCX, "немає python-docx чи openpyxl")
class TestStovptsi(unittest.TestCase):
    """Заголовок стовпця з датою читається за тим самим правилом, що й текст."""

    def xlsx(self, *ryadky):
        import openpyxl
        wb = openpyxl.Workbook()
        for r in ryadky:
            wb.active.append(r)
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "a.xlsx")
            wb.save(f)
            return p.z_xlsx(f)[0]

    def docx(self, *ryadky):
        import docx
        d = docx.Document()
        t = d.add_table(0, len(ryadky[0]))
        for r in ryadky:
            for c, v in zip(t.add_row().cells, r):
                c.text = v
        with tempfile.TemporaryDirectory() as k:
            f = os.path.join(k, "a.docx")
            d.save(f)
            return p.z_docx(f)[0]

    def stan(self, x, data, vyd="2"):
        return p.zvirka(x, dict(cause_num="123/1/26", adjudication_date=data, court_code="2601", judgment_code=vyd), "РІШЕННЯ", {})["stan"]

    def test_zaholovky(self):
        for z, tak in (("Дата", 1), ("Дата рішення", 1), ("Постанова ВС", 1), ("Рішення КОАС, дата", 1), ("Дата звернення", 0), ("Подано", 0), ("Рішення ВРП", 0), ("Дата набрання законної сили", 0)):
            self.assertEqual(p.stovpets_akta(z), bool(tak), z)

    def test_podana(self):
        for robyty in (self.xlsx, self.docx):
            x, = robyty(["Справа", "Дата звернення", "Адреса"], ["123/1/26", B, p_url])
            self.assertEqual(self.stan(x, "2026-01-01"), "увага")
            x, = robyty(["Справа", "Дата", "Дата звернення", "Адреса"], ["123/1/26", A, B, p_url])
            self.assertEqual((self.stan(x, "2026-01-02"), self.stan(x, "2026-01-01")), ("збіг", "увага"))

    def test_dva_sudovi_stovptsi(self):
        """Помилка проміжної редакції, знайдена на відкладеному документі: відкинутий стовпець робив іншу дату «єдиною»."""
        x, = self.xlsx(["Тема", "Постанова ВС", "Справа №", "Акт", "Дата акта", "Адреса"], ["строк", A, "123/1/26", "ухвала", B, p_url])
        self.assertEqual((self.stan(x, "2026-01-02"), self.stan(x, "2026-01-01", "5")), ("увага", "увага"))


p_url = "https://reyestr.court.gov.ua/Review/123456782"

if __name__ == "__main__":
    unittest.main()
