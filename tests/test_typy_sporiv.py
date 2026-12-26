"""Офлайн-тести typy_sporiv.py (реєстр пропозицій СДІ, № 400): тип пенсійного чи соціального спору за текстом, частки, перегляд в апеляції.

Автор: В'ячеслав Плескач. Номери справ, дати й суми вигадані; звороти — за зразком позовних вимог у рішеннях адмінсудів.
"""
import contextlib
import csv
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import typy_sporiv as t  # noqa: E402

PFU = "Головного управління Пенсійного фонду України в м. Києві"
Z2262 = "Закону України від 09.04.1992 № 2262-ХІІ «Про пенсійне забезпечення осіб, звільнених з військової служби, та деяких інших осіб»"


def rish(vymohy, rez="Адміністративний позов задовольнити.", vidp=PFU):
    return (f"РІШЕННЯ\nІМЕНЕМ УКРАЇНИ\nОСОБА_1 звернувся до Київського окружного адміністративного суду з позовом до {vidp}, в якому просить:\n{vymohy}\n"
            f"Позовні вимоги обґрунтовано тим, що права порушено.\nСуд дійшов висновку.\nВИРІШИВ:\n{rez}\nРішення набирає законної сили.")


def ap(vymohy, rez, sud="Київського окружного", prokhannia=""):
    return (f"ПОСТАНОВА\nСправа розглянута за апеляційною скаргою {PFU} на рішення {sud} адміністративного суду від 05 травня 2026 року.\n{prokhannia}\n"
            f"ОСОБА_1 звернувся до суду з позовом до {PFU}, в якому просив:\n{vymohy}\nПозовні вимоги обґрунтовано.\n" + "Мотиви суду. " * 200 + f"\nПОСТАНОВИВ:\n{rez}\nПостанова набирає законної сили.")


class TestTyp(unittest.TestCase):
    def typ(self, vymohy, ochikuvano, **k):
        kat = k.pop("kat", "")
        self.assertEqual(t.typ_sporu(rish(vymohy, **k), kat), ochikuvano, vymohy[:90])

    def test_dovidky(self):
        voienkomat = "ІНФОРМАЦІЯ_1"
        self.typ(f"визнати протиправними дії ІНФОРМАЦІЯ_1 щодо відмови підготувати і надати до {PFU} довідку про розмір грошового забезпечення станом на 01.01.2023 відповідно до {Z2262}; зобов'язати ІНФОРМАЦІЯ_1 підготувати довідку.", "В1а", vidp=voienkomat)
        self.typ(f"визнати протиправною бездіяльність ІНФОРМАЦІЯ_1, яка полягає у невиготовленні та ненаправленні до {PFU} нової довідки про розмір грошового забезпечення станом на 01.03.2018 з урахуванням додаткових видів грошового забезпечення.", "В1б", vidp=voienkomat)
        self.typ("визнати протиправними дії Служби безпеки України щодо не проведення перерахунку розміру грошового забезпечення позивача з урахуванням прожиткового мінімуму, встановленого законом на 01.01.2023; зобов'язати видати довідку для перерахунку пенсії.", "В1а", vidp="Служби безпеки України")
        self.typ(f"визнати протиправними дії {PFU} щодо відмови у проведенні перерахунку та виплати пенсії з 01.02.2023 на підставі довідки від 05.05.2025 № 1/2 про розмір грошового забезпечення станом на 01.01.2023.", "В2а")
        self.typ(f"визнати протиправними дії {PFU} щодо відмови перерахувати пенсію з 01.04.2019 на підставі довідки від 05.05.2025 № 1/2 про розмір грошового забезпечення станом на 05.03.2019.", "В2б")

    def test_dovidok_rodovyi_vidminok(self):
        self.typ(f"визнати протиправними дії {PFU} щодо відмови в перерахунку пенсії на підставі нових довідок про розмір грошового забезпечення станом на 01.01.2020, 01.01.2021.", "В2а")

    def test_persha_vymoha_vyznachaie(self):
        self.typ(f"визнати протиправними дії {PFU} щодо зменшення основного розміру пенсії з 90% до 70% грошового забезпечення; зобов'язати нараховувати щомісячну доплату 2000 грн за постановою № 713.", "В5")
        self.typ(f"визнати протиправними дії {PFU} щодо обмеження пенсії максимальним розміром; визнати протиправним припинення доплати 2000 грн за постановою № 713 від 14.07.2021.", "М1")
        self.typ(f"визнати протиправними дії {PFU} щодо ненарахування доплати до пенсії 2000 грн згідно з постановою № 713 від 14.07.2021 та обмеження пенсії максимальним розміром.", "В3")

    def test_bez_obmezhennia_z_indeksatsiieiu(self):
        self.typ(f"визнати протиправними дії {PFU} щодо відмови у виплаті з 01.03.2025 пенсії без обмеження максимальним розміром, з урахуванням індексації за постановою № 209; зобов'язати виплатити доплату 2000 грн.", "В4")
        self.typ(f"визнати протиправними дії {PFU} щодо виплати пенсії в розмірі десяти прожиткових мінімумів, установлених для осіб, які втратили працездатність; зобов'язати провести індексацію.", "М1")
        self.typ(f"визнати протиправними дії {PFU} щодо відмови у здійсненні перерахунку пенсії без обмеження її максимальним розміром на підставі довідок ІНФОРМАЦІЯ_1 від 19.07.2024 № 1/2 про грошове забезпечення станом на 01.01.2023.", "В2а")

    def test_koefitsiienty(self):
        self.typ(f"визнати протиправними дії {PFU} щодо виплати пенсії із застосуванням понижуючих коефіцієнтів, встановлених постановою від 03.01.2025 № 1.", "М2")
        self.typ(f"визнати протиправними дії {PFU} щодо виплати пенсії у зниженому розмірі з урахуванням коефіцієнтів зменшення пенсії, передбачених статтею 30 Закону; застосувати показник середньої заробітної плати.", "М2")

    def test_chornobyl(self):
        z = "Закону України «Про статус і соціальний захист громадян, які постраждали внаслідок Чорнобильської катастрофи»"
        self.typ(f"визнати протиправними дії {PFU} щодо невиплати пенсії по інвалідності в розмірі восьми мінімальних пенсій за віком відповідно до статті 54 {z}.", "Ч1")
        self.typ(f"визнати протиправними дії {PFU} щодо відмови у перерахунку пенсії зі збільшенням на 1% заробітку за кожен рік роботи понад стаж 20 років відповідно до статті 56 {z}.", "Ч2")
        self.typ(f"визнати протиправною відмову {PFU} у перерахунку пенсії з п'ятикратного розміру мінімальної заробітної плати відповідно до статті 59 {z}.", "Ч5")

    def test_tsyvilni(self):
        self.typ(f"визнати протиправними дії {PFU} щодо непроведення індексації пенсії із застосуванням коефіцієнта збільшення показника середньої заробітної плати (доходу) в Україні.", "Ц1")
        self.typ(f"визнати протиправним рішення {PFU} про відмову у призначенні пенсії за віком; зарахувати до страхового стажу періоди роботи за трудовою книжкою.", "Ц2")

    def test_insha_nazva_poriadku_821_ne_robyt_spravu_suddivskoiu(self):
        self.typ(f"визнати протиправними дії {PFU} щодо застосування понижуючих коефіцієнтів за постановою від 30.12.2025 № 1778 та Порядком здійснення з бюджету видатків на виплату пенсій (щомісячного довічного грошового утримання суддям у відставці), призначених (перерахованих) на виконання судових рішень.", "М2")
        self.typ(f"визнати протиправними дії {PFU} щодо відмови у перерахунку щомісячного довічного грошового утримання судді у відставці.", "С1")

    def test_sotsialni(self):
        usn = "Управління соціального захисту населення"
        self.typ(f"визнати протиправною бездіяльність {usn} щодо невиплати щорічної разової грошової допомоги до 5 травня в розмірі восьми мінімальних пенсій за віком.", "С2", vidp=usn)
        self.assertEqual(t.typ_sporu(rish("стягнути заборгованість на відшкодування витрат на виплату та доставку пільгових пенсій у сумі 100,00 грн.", vidp="ТОВ «Приклад»")), "П2")

    def test_poza_napriamom(self):
        self.typ("визнати протиправним та скасувати податкове повідомлення-рішення від 01.02.2025 № 1; осіб з інвалідністю на підприємстві немає.", None, vidp="Головного управління ДПС")
        self.typ("визнати протиправною бездіяльність військової частини щодо ненарахування індексації грошового забезпечення за 2016-2018 роки.", None, vidp="військової частини НОМЕР_1")
        self.typ(f"визнати протиправною відмову {PFU} у наданні відповіді на запит на інформацію.", None)
        self.typ("визнати протиправною відмову в реєстрації пенсійного фонду.", None, kat="податку на додану вартість")

    def test_kozhen_kod_maie_nazvu(self):
        import re
        with open(t.__file__, encoding="utf-8") as f:
            kody = set(re.findall(r"'([ВМЧЦСПІ]\d)'", f.read()))
        for k in kody:
            self.assertTrue(k in t.NAZVY or k + "а" in t.NAZVY, k)


class TestRezultat(unittest.TestCase):
    def test_rezultat(self):
        for tekst, r in (("Адміністративний позов задовольнити частково.", "частково"), ("У задоволенні позову відмовити.", "відмовлено"),
                         ("Позов задовольнити повністю.", "задоволено"), ("Позовну заяву залишити без розгляду.", "без розгляду"), ("Інше.", "не визначено")):
            self.assertEqual(t.rezultat(tekst), r)

    def test_chastkovo_bez_slova_zadovolnyty(self):
        """Зовнішній аудит 26.12.2026, № 9: позитивний припис і відмова в решті рахувалися повною відмовою."""
        for tekst, r in (("Визнати протиправною відмову та зобов'язати нарахувати пенсію. У решті вимог відмовити.", "частково"),
                         ("1. Визнати протиправними дії. 2. Зобов'язати нарахувати пенсію. 3. В іншій частині позову відмовити.", "частково"),
                         ("Скасувати рішення про відмову. У задоволенні решти вимог відмовити.", "частково"),
                         ("Визнати протиправною бездіяльність. У задоволенні вимоги про стягнення шкоди відмовити.", "не визначено"),
                         ("У задоволенні позову про визнання протиправними дій та зобов'язання нарахувати пенсію відмовити.", "відмовлено"),
                         ("Відмовити в задоволенні позову. Стягнути з позивача судові витрати.", "відмовлено")):
            self.assertEqual(t.rezultat(tekst), r, tekst)

    def test_mezhi(self):
        lo, hi = t.mezhi(1096, 1700)
        self.assertTrue(62 < lo < 64.5 < hi < 67)
        self.assertEqual(t.mezhi(0, 0), (0.0, 0.0))


class TestPerehliad(unittest.TestCase):
    V = f"визнати протиправними дії {PFU} щодо ненарахування доплати до пенсії 2000 грн за постановою № 713 від 14.07.2021."
    SKARHA = "Апеляційну скаргу залишити без задоволення, а рішення Київського окружного адміністративного суду від 05 травня 2026 року - без змін."

    def test_stany(self):
        self.assertEqual(t.pereglianuto(t.norm(ap(self.V, self.SKARHA))), ("без змін", "2026-05-05"))
        self.assertEqual(t.pereglianuto(t.norm(ap(self.V, "Змінити резолютивну частину рішення Київського окружного адміністративного суду від 05.05.2026. В іншій частині рішення залишити без змін.")))[0], "скасовано чи змінено")

    def test_rozbyte_slovo_i_bez_nioho(self):
        self.assertEqual(t.pereglianuto(t.norm(ap(self.V, self.SKARHA).replace("ПОСТАНОВИВ:", "П О С Т АН О В И В:")))[0], "без змін")
        self.assertEqual(t.pereglianuto(t.norm(ap(self.V, self.SKARHA).replace("ПОСТАНОВИВ:", "")))[0], "без змін")

    def test_rezultat_pislia_dovhoho_opysu(self):
        dovho = "Рішення Київського окружного адміністративного суду від 05 травня 2026 року в частині " + "зобов'язання вчинити певні дії щодо виплати пенсії позивачу, " * 25 + "- скасувати."
        self.assertEqual(t.pereglianuto(t.norm(ap(self.V, dovho)))[0], "скасовано чи змінено")

    def test_ukhvala_i_inshyi_sud(self):
        self.assertIsNone(t.pereglianuto(t.norm(ap(self.V, "Ухвалу Київського окружного адміністративного суду від 05 травня 2026 року скасувати.")))[0])
        self.assertEqual(t.pereglianuto(t.norm(ap(self.V, self.SKARHA.replace("Київського", "Вигаданого"), sud="Вигаданого окружного")), r"Київськ\w+ окружн"), (None, "інший суд"))

    def test_prokhannia_apelianta_ne_vymoha(self):
        p = "Апелянт просить скасувати рішення суду першої інстанції та ухвалити нове, яким у задоволенні позову відмовити повністю."
        self.assertEqual(t.typ_sporu(ap(self.V, self.SKARHA, prokhannia=p), "", True), "В3")


class TestKomandy(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)

    def shliakh(self, *n):
        return os.path.join(self.d.name, *n)

    def tsv(self, nazva, riadky):
        with open(self.shliakh(nazva), "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(riadky[0]), delimiter="\t")
            w.writeheader()
            w.writerows(riadky)
        return self.shliakh(nazva)

    def teksty(self, slovnyk):
        os.makedirs(self.shliakh("t"), exist_ok=True)
        for i, x in slovnyk.items():
            with open(self.shliakh("t", f"{i}.txt"), "w", encoding="utf-8") as f:
                f.write(x)
        return self.shliakh("t")

    def run_(self, *a):
        with contextlib.redirect_stdout(io.StringIO()) as o:
            t.main(list(a))
        return o.getvalue()

    def chyt(self, p):
        with open(p, encoding="utf-8") as f:
            return list(csv.DictReader(f, delimiter="\t"))

    def test_vybirka_vidtvoriuvana_i_krim(self):
        p = self.tsv("usi.tsv", [dict(doc_id=str(i), cause_num=f"999/{i}/26") for i in range(1, 101)])
        for o in ("a", "b"):
            self.run_("vybirka", "--in", p, "--n", "30", "--seed", "7", "--out", self.shliakh(o))
        a, b = self.chyt(self.shliakh("a")), self.chyt(self.shliakh("b"))
        self.assertEqual(a, b)
        self.run_("vybirka", "--in", p, "--n", "70", "--seed", "8", "--out", self.shliakh("c"), "--krim", self.shliakh("a"))
        self.assertFalse({r["doc_id"] for r in a} & {r["doc_id"] for r in self.chyt(self.shliakh("c"))})
        with self.assertRaises(SystemExit):
            self.run_("vybirka", "--in", p, "--n", "71", "--seed", "8", "--out", self.shliakh("c"), "--krim", self.shliakh("a"))

    def test_typy_nazyvaie_dokumenty_bez_tekstu(self):
        p = self.tsv("v.tsv", [dict(doc_id=str(i), cause_num=f"999/{i}/26", adjudication_date="2026-05-05", category_name="", web_url="u") for i in (1, 2, 3)])
        d = self.teksty({1: rish(TestPerehliad.V), 2: rish("скасувати рішення про відмову у видачі ліцензії.", vidp="Міністерства")})
        o = self.run_("typy", "--in", p, "--dir", d, "--out", self.shliakh("typy"))
        self.assertIn("Прочитано 2 документів, до напряму належать 1 (50,0 %", o)
        self.assertIn("Без тексту 1 документів — до часток не входять: 3", o)
        self.assertEqual([(r["doc_id"], r["typ"], r["rezultat"]) for r in self.chyt(self.shliakh("typy.tsv"))], [("1", "В3", "задоволено")])

    def test_perehliad_povtorni_publikatsii(self):
        x = ap(TestPerehliad.V, TestPerehliad.SKARHA)
        p = self.tsv("p.tsv", [dict(doc_id=str(i), cause_num="999/1/26", adjudication_date="2026-09-09", category_name="", web_url="u") for i in (1, 2)])
        o = self.run_("perehliad", "--in", p, "--dir", self.teksty({1: x, 2: x + "\nДодатковий текст."}), "--out", self.shliakh("per"))
        self.assertIn("(без повторів): 1", o)
        self.assertIn("повторна публікація — 1", o)
        self.assertIn("(мало)", o)
        self.assertEqual([r["doc_id"] for r in self.chyt(self.shliakh("per.tsv"))], ["2"])


if __name__ == "__main__":
    unittest.main()
