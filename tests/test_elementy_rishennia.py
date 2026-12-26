"""Офлайн-тести elementy_rishennia.py (реєстр пропозицій, № 454): обов'язкові елементи рішення й ухвали окружного адмінсуду.
Усі тексти вигадані, імен, адрес і справжніх номерів справ немає.

Автор: В'ячеслав Плескач. З 26.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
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
import elementy_rishennia as E  # noqa: E402

SHAPKA_R = ("ВИГАДАНИЙ ОКРУЖНИЙ АДМІНІСТРАТИВНИЙ СУД Р І Ш Е Н Н Я 1 січня 2026 року № 000/1/26 Суддя Вигадько В.В., розглянувши справу "
            "за позовом [позивач] до Головного управління Пенсійного фонду України про зобов'язання вчинити дії, ВСТАНОВИВ: … Строк звернення до суду дотримано. ")
STORONY = "[позивач] (АДРЕСА_1, РНОКПП НОМЕР_1); відповідач (місцезнаходження: м. Вигадів, вул. Перша, 1, код ЄДРПОУ 00000001). "
KINETS = ("Рішення набирає законної сили після закінчення строку подання апеляційної скарги. "
          "Апеляційна скарга подається протягом тридцяти днів з дня складення повного рішення. Суддя Вигадько В.В.")
PENSIIA = "ВИРІШИВ: Позов задовольнити. Зобов'язати Головне управління Пенсійного фонду України (вул. Перша, 1; код 00000001) нарахувати та виплатити [позивач] пенсію з 01.01.2026. "
ZBIR = "Стягнути на користь [позивач] судовий збір у розмірі 1 грн. "

SHAPKA_V = ("ВИГАДАНИЙ ОКРУЖНИЙ АДМІНІСТРАТИВНИЙ СУД У Х В А Л А про відкриття провадження 1 січня 2026 року № 000/1/26 Суддя Вигадько В.В., розглянувши "
            "позовну заяву ОСОБА_1 (АДРЕСА_1) до Вигаданого органу (м. Вигадів, вул. Перша, 1) про визнання протиправним рішення, встановив: … ")
VIDKR = ("Керуючись статтями 171, 248, 262 КАС України, суддя ухвалила: 1. Прийняти позовну заяву до розгляду та відкрити провадження в адміністративній справі. "
         "2. Справу розглядати за правилами спрощеного позовного провадження без повідомлення сторін. "
         "3. Установити відповідачу строк для подання відзиву – п'ятнадцять днів з дня вручення ухвали. ")
VIDPOVID = "4. Установити позивачу строк для відповіді на відзив – п'ять днів, відповідачу для заперечення – п'ять днів. "
KIN_V = "5. Інформація про справу: https://adm.ko.court.gov.ua. Ухвала набирає законної сили з моменту підписання та окремо не оскаржується."


def stany(t, typ=None):
    n, z = E.perevirka(t, typ)
    return n, {a: b for a, b, _ in z}


def zapusk(*a):
    with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()) as e:
        kod = E.main(list(a))
    return kod, o.getvalue() + e.getvalue()


class Rishennia(unittest.TestCase):
    def test_povne(self):
        n, s = stany(SHAPKA_R + PENSIIA + "Рішення підлягає негайному виконанню в межах суми за один місяць. " + ZBIR + STORONY + KINETS)
        self.assertEqual(n, "rishennia")
        self.assertEqual(set(s.values()), {E.YE}, s)

    def test_brakuie(self):
        n, s = stany(SHAPKA_R + "ВИРІШИВ: У задоволенні позову відмовити. " + KINETS)
        self.assertEqual((s["судові витрати"], s["дані сторін"], s["негайне виконання"]), (E.NEMAIE, E.NEMAIE, E.NE_TREBA))

    def test_vytraty_v_motyvakh(self):
        t = SHAPKA_R + "Розподіл судових витрат не здійснюється, бо позивача звільнено від сплати судового збору. ВИРІШИВ: У задоволенні позову відмовити. " + KINETS
        self.assertEqual(stany(t)[1]["судові витрати"], E.YE)

    def test_nehaine_vykonannia(self):
        def n(r):
            return E.nehaine("", "Позов задовольнити. " + r)[0]
        self.assertEqual(n("Зобов'язати управління (вул. Перша; код 1) перерахувати та виплатити пенсію."), E.PEREVIRYTY)
        self.assertEqual(n("Зобов'язати управління виплатити пенсію на підставі довідки від 01.01.2026."), E.PEREVIRYTY)
        self.assertEqual(n("Зобов'язати орган підготувати і надати до управління Пенсійного фонду в м. Вигадів довідку про грошове забезпечення для перерахунку пенсії."), E.NE_TREBA)
        self.assertEqual(n("Зобов'язати управління Пенсійного фонду повторно розглянути заяву про перерахунок пенсії."), E.NE_TREBA)
        self.assertEqual(n("Стягнути на користь [позивач] середній заробіток за час вимушеного прогулу."), E.NEMAIE)
        self.assertEqual(n("Стягнути на користь [позивач] судовий збір за рахунок управління Пенсійного фонду України."), E.NE_TREBA)
        self.assertEqual(n("Стягнути з ТОВ «Вигадка» на користь управління витрати на виплату пенсій."), E.NE_TREBA)
        self.assertEqual(n("Поновити [позивач] на посаді інспектора."), E.NEMAIE)
        self.assertEqual(E.nehaine("", "У задоволенні позову про поновлення на посаді відмовити.")[0], E.NE_TREBA)

    def test_nehaine_zapyt_i_okupovana_terytoriia(self):
        def n(r):
            return E.nehaine("", r)
        zapyt = "Позов задовольнити. Визнати протиправною бездіяльність Вигаданої ради щодо ненадання відповіді на запит [позивач] на публічну інформацію від 01.02.2026."
        self.assertEqual(n(zapyt)[0], E.NEMAIE)
        self.assertIn("ст. 263", n(zapyt)[1])
        self.assertEqual(n(zapyt + " Рішення виконати негайно.")[0], E.YE)
        self.assertEqual(n("Позов задовольнити. Визнати протиправною бездіяльність Вигаданої ради щодо нерозгляду звернення від 01.02.2026.")[0], E.PEREVIRYTY)
        self.assertEqual(n("Позов задовольнити. Визнати протиправною відмову Вигаданої ради у наданні публічної інформації.")[0], E.PEREVIRYTY)
        self.assertEqual(n("Позов задовольнити. Визнати протиправною відмову в наданні дозволу на в'їзд на тимчасово окуповану територію.")[0], E.NEMAIE)
        self.assertEqual(n("У задоволенні позову про визнання протиправною бездіяльності щодо запиту на інформацію відмовити.")[0], E.NE_TREBA)
        self.assertEqual(n("Позов задовольнити. Визнати протиправним та скасувати рішення про відмову в реєстрації податкової накладної. Зобов'язати зареєструвати накладну.")[0], E.NE_TREBA)

    def test_strok_spetsialnoi_normy(self):
        t = ("РІШЕННЯ суддя за позовом ТОВ «Вигадка» до відділу державної виконавчої служби про скасування постанови, стаття 287 КАС. ВИРІШИВ: Відмовити. " + KINETS)
        self.assertEqual(stany(t)[1]["строк апеляції"], E.PEREVIRYTY)

    def test_dodatkove(self):
        n, s = stany("СУД ДОДАТКОВЕ РІШЕННЯ суддя … ВИРІШИВ: Стягнути на користь [позивач] витрати. " + STORONY + KINETS)
        self.assertEqual(n, "dodatkove")
        self.assertNotIn("негайне виконання", s)


class Ukhvaly(unittest.TestCase):
    def test_vidkryttia_povne(self):
        n, s = stany(SHAPKA_V + VIDKR + VIDPOVID + KIN_V)
        self.assertEqual(n, "vidkryttia")
        self.assertEqual({k for k, v in s.items() if v == E.NE_TREBA}, {"дата засідання", "пояснення третіх осіб"})
        self.assertNotIn(E.NEMAIE, s.values())
        self.assertNotIn(E.PEREVIRYTY, s.values())

    def test_vidkryttia_brakuie(self):
        t = SHAPKA_V.replace("(АДРЕСА_1) ", "").replace(" (м. Вигадів, вул. Перша, 1)", "")
        s = stany(t + VIDKR + "Залучити третю особу до участі. Ухвала окремо не оскаржується.")[1]
        self.assertEqual({k for k, v in s.items() if v == E.NEMAIE}, {"сторони й адреси", "відповідь і заперечення", "пояснення третіх осіб", "вебадреса", "законна сила"})

    def test_oskarzhennia_samoi_ukhvaly(self):
        """Зовнішній аудит 26.12.2026, № 4: «оскаржуване рішення» в іншому приписі не замінює порядку оскарження цієї ухвали."""
        t = ("ВИГАДАНИЙ ОКРУЖНИЙ АДМІНІСТРАТИВНИЙ СУД У Х В А Л А 1 січня 2026 року № 000/1/26 Суддя Вигадько В.В. за позовом ОСОБА_1 до Вигаданого органу. "
             "Керуючись статтею 80 КАС України, суд УХВАЛИВ: ")
        for r in ("Витребувати копію оскаржуваного рішення.", "Витребувати копію оскарженого рішення.", "Надіслати справу до Вигаданого апеляційного суду.",
                  "Витребувати матеріали перевірки, за якою прийнято оскаржувані накази. Ухвала набирає законної сили негайно."):
            self.assertEqual(stany(t + r, "ukhvala")[1]["оскарження"], E.NEMAIE, r)
        for r in ("Ухвала окремо не оскаржується.", "Ухвала оскарженню не підлягає.", "Ухвала не підлягає оскарженню.", "Ухвала може бути оскаржена до апеляційного суду.",
                  "Ухвалу може бути оскаржено протягом п'ятнадцяти днів.", "Апеляційна скарга подається протягом п'ятнадцяти днів.", "Заперечення на ухвалу включаються до апеляційної скарги.",
                  "Кодексом не передбачено оскарження ухвали про призначення справи до розгляду.", "Ухвала оскаржується в апеляційному порядку."):
            self.assertEqual(stany(t + "Витребувати копію рішення. " + r, "ukhvala")[1]["оскарження"], E.YE, r)
        s = stany(SHAPKA_V + VIDKR + VIDPOVID + "5. Вебадреса: https://adm.ko.court.gov.ua. Ухвала набирає законної сили з моменту підписання.")[1]
        self.assertEqual((s["законна сила"], s["оскарження"]), (E.YE, E.NEMAIE))

    def test_strok_ne_z_istorii_spravy(self):
        """Зовнішній аудит 26.12.2026, № 3."""
        self.assertEqual(stany(SHAPKA_R + "Апеляційну скаргу подано протягом 10 днів. ВИРІШИВ: Позов задовольнити.", "rishennia")[1]["строк апеляції"], E.NEMAIE)

    def test_zahalne_provadzhennia_bez_daty(self):
        t = SHAPKA_V + VIDKR.replace("спрощеного позовного провадження без повідомлення сторін", "загального позовного провадження")
        self.assertEqual(stany(t + KIN_V)[1]["дата засідання"], E.NEMAIE)
        self.assertEqual(stany(t + "Підготовче засідання – 1 лютого 2026 року о 10:30. " + KIN_V)[1]["дата засідання"], E.YE)

    def test_adresa_sudu_ne_storony(self):
        t = "за адресою: м. Київ, бульвар Лесі Українки, будинок 26а; веб-адреса: http://sud.court.gov.ua; на електронну адресу суду"
        self.assertEqual(E.adres(E.ADRESA_SUDU.sub(" ", t)), 0)

    def test_povtor_adresy(self):
        self.assertEqual(E.adres("А (вул. Перша, 1) … " + "слово " * 20 + "Б (вул. Перша, 1)"), 1)
        self.assertEqual(E.adres("ОСОБА_1 (АДРЕСА_1) до ОСОБА_2 (АДРЕСА_2)"), 2)
        self.assertEqual(E.adres("управління (адреса: 00001, м. Вигадів, вул. Бульварно-Вигадна, 1)"), 1)
        self.assertEqual(E.adres("[позивач] ([адреса]) до [орган] (місцезнаходження: м. Вигадів, вул. Перша, 1)"), 2)

    def test_kody(self):
        self.assertEqual(E.kodiv("код ЄДРПОУ 00000001 … код ЄДРПОУ 00000001 … РНОКПП НОМЕР_1"), 2)

    def test_insha_ukhvala(self):
        t = SHAPKA_V.replace("про відкриття провадження", "") + "Згідно зі статтею 169 КАС … Керуючись статтями 169, 248 КАС, суд УХВАЛИВ: Повернути позовну заяву. "
        n, s = stany(t + "Ухвала набирає законної сили з моменту підписання. Апеляційна скарга подається протягом п'ятнадцяти днів.")
        self.assertEqual(n, "ukhvala")
        self.assertEqual(set(s.values()), {E.YE}, s)
        self.assertEqual(stany(t)[1]["законна сила"], E.NEMAIE)

    def test_ne_vidkryttia(self):
        for r in ("Відмовити у відкритті провадження.", "Закрити підготовче провадження.", "Прийняти до провадження адміністративну справу."):
            self.assertEqual(E.vyznachyty_typ("УХВАЛА суд … УХВАЛИВ: " + r), "ukhvala", r)

    def test_bez_rezoliutyvnoi(self):
        self.assertEqual(E.perevirka("УХВАЛА суд, встановив: …")[1][0][:2], ("резолютивна частина", E.NEMAIE))

    def test_postanova_i_porozhnie(self):
        self.assertEqual(E.perevirka("ПОСТАНОВА суд ПОСТАНОВИВ: Скаргу залишити без задоволення."), (None, []))
        self.assertEqual(E.perevirka(" \n"), (None, []))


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
        self.assertEqual(zapusk("proiekt", "--fail", self.shliakh("a.txt", SHAPKA_R + PENSIIA + ZBIR + STORONY + KINETS))[0], 0)
        kod, o = zapusk("proiekt", "--fail", self.shliakh("b.txt", SHAPKA_R + "ВИРІШИВ: {Задовольнити.} Відмовити [дата]. " + KINETS))
        self.assertEqual(kod, 1)
        self.assertIn("✗ судові витрати", o)
        self.assertIn("у фігурних дужках лишилося: 1", o)
        self.assertEqual(zapusk("proiekt", "--fail", self.shliakh("v.txt", "Просто текст"))[0], 2)
        self.assertEqual(zapusk("proiekt", "--fail", os.path.join(self.t.name, "nema.txt"))[0], 2)

    def test_personalni_dani_ne_drukuiutsia(self):
        kod, o = zapusk("proiekt", "--fail", self.shliakh("a.txt", SHAPKA_R + PENSIIA + "РНОКПП 0000000001. " + ZBIR + KINETS))
        self.assertIn("проєкт не знеособлено", o)
        self.assertNotIn("0000000001", o)

    def test_vybirka(self):
        self.shliakh("1.txt", SHAPKA_R + PENSIIA + ZBIR + STORONY + KINETS)
        self.shliakh("2.txt", SHAPKA_V + VIDKR + KIN_V)
        v = self.shliakh("v.tsv", "doc_id\tcause_num\tadjudication_date\n1\t000/1/26\t2026-01-01\n2\t000/1/26\t2026-01-01\n3\t000/2/26\t2026-01-01\n../1\tx\t\n")
        vykh = os.path.join(self.t.name, "rez")
        kod, o = zapusk("vybirka", "--in", v, "--dir", self.t.name, "--out", vykh)
        self.assertEqual(kod, 0)
        with open(vykh + ".tsv", encoding="utf-8") as f:
            r = {x["doc_id"]: x for x in csv.DictReader(f, delimiter="\t")}
        self.assertEqual(r["1"]["nemaie"], "")
        self.assertEqual(r["2"]["nemaie"], "відповідь і заперечення")
        self.assertEqual((r["3"]["typ"], r["../1"]["typ"]), ("тексту немає", "тексту немає"))
        self.assertEqual(zapusk("vybirka", "--in", self.shliakh("p.tsv", "id\n1\n"), "--dir", self.t.name)[0], 2)


class TestZaholovokVrozriadku(unittest.TestCase):
    def test_zhinochyi_rid(self):
        """1.2.2 (зовнішній аудит, третій раунд): «у х в а л и л а:» — 6 із 500 ухвал вибірки мали хибне «резолютивна частина: немає»."""
        for s in ("ухвалила:", "у х в а л и л а:", "у х в а л и ла:", "У Х В А Л И Л А :", "П О С Т А Н О В И Л И:"):
            with self.subTest(s):
                self.assertEqual(stany(SHAPKA_V + VIDKR.replace("ухвалила:", s) + VIDPOVID + KIN_V), stany(SHAPKA_V + VIDKR + VIDPOVID + KIN_V))
        self.assertEqual(stany(SHAPKA_V + VIDKR.replace("ухвалила:", "у х в а л и л а:") + VIDPOVID + KIN_V)[0], "vidkryttia")


if __name__ == "__main__":
    unittest.main()
