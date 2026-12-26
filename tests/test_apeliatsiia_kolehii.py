"""Офлайн-тести apeliatsiia_kolehii.py (реєстр пропозицій СДІ, № 443): розмітка постанов апеляції, повтори, поправка на склад справ, касація.

Автор: В'ячеслав Плескач. Прізвища, номери справ і дати вигадані; звороти — за зразком постанов.
"""
import contextlib
import csv
import io
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import apeliatsiia_kolehii as a  # noqa: E402

SUDDI = ['Вигадько', 'Вигаданець', 'Прикладів', 'Зразковий', 'Умовна', 'Вигадок']
SLOV = {s: a.osnova(s) for s in SUDDI}


def postanova(rez, sklad="Вигадька В.В., суддів: Прикладова П.П., Умовної У.У.", skarha="апеляційну скаргу Головного управління Пенсійного фонду України", akt="рішення Київського окружного адміністративного суду від 05 травня 2026 року"):
    return (f"ПОСТАНОВА\nІМЕНЕМ УКРАЇНИ\nСправа № 999/10/26\nШостий апеляційний адміністративний суд у складі колегії суддів: судді-доповідача {sklad} "
            f"розглянувши у порядку письмового провадження {skarha} на {akt} у справі за позовом ОСОБА_1 про перерахунок пенсії,\nВСТАНОВИВ:\n"
            + "ОСОБА_1 звернувся до суду з позовом про перерахунок пенсії. " * 12 + f"\nПОСТАНОВИВ:\n{rez}\nПостанова набирає законної сили з дати ухвалення.\nСуддя-доповідач Вигадько В.В.")


def meta(i=1, sprava="999/10/26", data="2026-09-01", kat="осіб, звільнених з публічної служби", status="1", suddia="Вигадько Василь Васильович", forma="2"):
    return dict(doc_id=str(i), cause_num=sprava, adjudication_date=data, receipt_date=data, date_publ=data, category_name=kat, status=status, judge=suddia, judgment_code=forma)


def riadok(i, sprava, data="2026-09-01", out="без змін", kol="А; Б; В", sud="Київський", ap="орган", d1="2026-05-05", akt="рішення", dovzhyna=1000, typ="т"):
    return dict(doc_id=str(i), case=sprava, date=data, kol=kol, skl="заголовок", cat="осіб, звільнених з публічної служби", akt=akt, sud=sud, d1=d1, out=out, ap=ap, typ=typ, len=str(dovzhyna))


class TestPrizvyshcha(unittest.TestCase):
    def test_vidminky(self):
        for s, formy in {"Вигадько": "Вигадька Вигадьком Вигадько", "Вигаданець": "Вигаданця Вигаданець Вигаданцю", "Прикладів": "Прикладів Прикладова Прикладовим",
                         "Зразковий": "Зразкового Зразковий Зразковим", "Умовна": "Умовної Умовна Умовною", "Вигадок": "Вигадка Вигадок Вигадком"}.items():
            for f in formy.split():
                self.assertRegex(f, SLOV[s], (s, f))
        self.assertNotRegex("Умовно", a.osnova("Умовчак"))
        self.assertNotRegex("Прикладовська", SLOV["Прикладів"])

    def test_poriadok_i_velyki_litery(self):
        self.assertEqual(a.suddi("судді УМОВНА У.У., Вигадько В.В.", SLOV), ["Умовна", "Вигадько"])


class TestRozmitka(unittest.TestCase):
    def rozbir(self, rez, **k):
        return a.rozbir(postanova(rez, **k), meta(), SLOV)

    def test_povnyi_riadok(self):
        r = self.rozbir("Апеляційну скаргу Головного управління Пенсійного фонду України залишити без задоволення, а рішення Київського окружного адміністративного суду від 05 травня 2026 року - без змін.")
        self.assertEqual((r["kol"], r["skl"], r["akt"], r["sud"], r["d1"], r["out"], r["ap"]),
                         ("Вигадько; Прикладів; Умовна", "заголовок", "рішення", "Київський", "2026-05-05", "без змін", "орган"))

    def test_rezultaty(self):
        ris = "рішення Київського окружного адміністративного суду від 05 травня 2026 року"
        for rez, ochik in ((f"Апеляційну скаргу задовольнити. Скасувати {ris}. Ухвалити нове рішення.", "скасовано: нове рішення"),
                           ("Апеляційну скаргу задовольнити. Ухвалу Київського окружного адміністративного суду від 05.05.2026 скасувати, а справу направити до суду першої інстанції для продовження розгляду.", "скасовано: направлено"),
                           (f"Апеляційну скаргу задовольнити частково. {ris.capitalize()} змінити, виклавши мотивувальну частину в іншій редакції.", "змінено"),
                           (f"Апеляційну скаргу задовольнити частково. {ris.capitalize()} скасувати в частині витрат. В решті рішення залишити без змін.", "скасовано частково")):
            self.assertEqual(self.rozbir(rez)["out"], ochik, rez)
        # зовнішній аудит 26.12.2026, № 10: скасування в частині — не «нове рішення»
        for rez, ochik in (("Рішення суду першої інстанції скасувати в частині судових витрат.", "скасовано частково"),
                           (f"{ris.capitalize()} скасувати частково.", "скасовано частково"),
                           (f"{ris.capitalize()} - скасувати в частині задоволення позовних вимог. У цій частині прийняти нову постанову, якою у позові відмовити. "
                            "В іншій частині - рішення залишити в силі.", "скасовано частково"),
                           ("Рішення Вигаданого окружного адміністративного суду від 18.06.2026 скасувати у частині шкоди та ухвалити нове. В іншій частині рішення "
                            "Вигаданого окружного адміністративного суду від 18.06.2026 р. залишити без змін.", "скасовано частково"),
                           (f"Скасувати {ris} та ухвалити нове рішення, яким позов задовольнити частково. В іншій частині позовних вимог відмовити.", "скасовано: нове рішення"),
                           (f"Скасувати {ris}. Прийняти нову постанову, якою визнати протиправним рішення органу в частині нарахування штрафу.", "скасовано: нове рішення")):
            self.assertEqual(a.rezultat(rez), ochik, rez)
        # другий раунд, № 10: саме слово «скасувати» — ще не нове рішення
        for rez, ochik in (("Рішення суду першої інстанції скасувати.", "скасовано: наслідок не встановлено"),
                           (f"Апеляційну скаргу органу на {ris} у справі за позовом ОСОБА_1 задовольнити. {ris.capitalize()} скасувати.", "скасовано: наслідок не встановлено"),
                           (f"Апеляційну скаргу задовольнити. {ris.capitalize()} скасувати. У задоволенні позову відмовити.", "скасовано: нове рішення"),
                           (f"{ris.capitalize()} скасувати. Позов ОСОБА_1 задовольнити.", "скасовано: нове рішення"),
                           (f"Ухвалу суду скасувати. Заяву ОСОБА_1 про зміну способу виконання рішення задовольнити.", "скасовано: нове рішення")):
            self.assertEqual(a.rezultat(rez), ochik, rez)
        # «скасувати» стосується наказу відповідача, а не рішення суду
        self.assertEqual(a.rezultat("Апеляційну скаргу залишити без задоволення, рішення суду першої інстанції - без змін. Вимогу скасувати наказ розглянуто."), "без змін")

    def test_apeliant_i_inshyi_sud(self):
        r = self.rozbir("Скаргу залишити без задоволення, рішення - без змін.", skarha="апеляційну скаргу ОСОБА_1", akt="ухвалу Черкаського окружного адміністративного суду від 12.03.2026")
        self.assertEqual((r["ap"], r["sud"], r["akt"], r["d1"]), ("особа", "Черкаський", "ухвала", "2026-03-12"))
        self.assertEqual(a.sud("рішення Окружного адміністративного суду міста Києва"), "ОАСК")

    def test_obirvanyi_tekst(self):
        self.assertIsNone(a.rozbir("ПОСТАНОВА", meta(), SLOV))


class TestPorivniannia(unittest.TestCase):
    def test_povtory(self):
        e = a.perehliady([riadok(1, "999/1/26", out="без змін", dovzhyna=500), riadok(2, "999/1/26", out="змінено", dovzhyna=9000),       # скорочена й повна публікації
                          riadok(3, "999/2/26", out="без змін", data="2026-01-01"), riadok(4, "999/2/26", out="скасовано частково", data="2026-08-01", dovzhyna=10),   # після касації
                          riadok(5, "999/3/26", out="описка"), riadok(6, "999/1/26", akt="ухвала")])
        self.assertEqual(sorted((r["doc_id"], r["rev"]) for r in e), [("2", 1), ("4", 1), ("6", 0)])
        self.assertEqual(e[0]["grp"], "Пенсії військових і прирівняних осіб")

    def test_popravka_na_sklad_sprav(self):
        # колегії вирішують однаково, але перша має більше скарг осіб, які задовольняють частіше
        rnd, rr, i = random.Random(5), [], 0
        for kol, chastka in (("А; Б; В", .8), ("Г; Д; Е", .1), ("Ж; З; И", .4)):
            for _ in range(700):
                i += 1
                osoba = rnd.random() < chastka
                rr.append(riadok(i, f"999/{i}/26", kol=kol, ap="особа" if osoba else "орган", out="змінено" if rnd.random() < (.5 if osoba else .1) else "без змін"))
        t = a.za(a.ochikuvane(a.perehliady(rr)), "kol")
        self.assertGreater(max(x["pct"] for x in t) - min(x["pct"] for x in t), 20)
        self.assertTrue(all(abs(x["z"]) < 3 for x in t), t)
        self.assertGreater(a.imovirnist(t), .01)

    def test_neodnoridnist(self):
        odnakovo = [dict(kol="АБ"[i % 2], rev=int(i % 10 == 0 or i % 10 == 1)) for i in range(200)]
        rizno = [dict(kol="АБ"[i % 2], rev=int(i % 2 == 0 and i % 4 == 0)) for i in range(200)]
        self.assertLess(a.neodnoridnist(odnakovo)[0], 1)
        z, chastky = a.neodnoridnist(rizno)
        self.assertGreater(z, 5)
        self.assertEqual([(s, n) for s, n, _ in chastky], [(0, 100), (50, 100)])


class TestKasatsiia(unittest.TestCase):
    def test_povernennia_do_pershoi_instantsii(self):
        poch = "Касаційну скаргу задовольнити частково. Рішення Київського окружного адміністративного суду від 01.02.2026 та постанову Шостого апеляційного адміністративного суду від 01.06.2026 скасувати"
        for rez, ochik in ((poch + ". Справу направити на новий розгляд до суду першої інстанції.", "новий розгляд: перша інстанція"),
                           (poch + ". Справу № 999/1/26 направити на новий розгляд до Київського окружного адміністративного суду.", "новий розгляд: перша інстанція"),     # формула, яку раніше пропускали
                           (poch + ", а справу скерувати до суду першої інстанції для продовження розгляду.", "новий розгляд: перша інстанція"),
                           ("Постанову Шостого апеляційного адміністративного суду скасувати, а справу направити до цього ж суду для продовження розгляду.", "новий розгляд: апеляція"),
                           ("Постанову Шостого апеляційного адміністративного суду скасувати. Справу передати новий розгляд до суду апеляційної інстанції.", "новий розгляд: апеляція"),
                           ("Постанову скасувати, а рішення Київського окружного адміністративного суду залишити в силі.", "у силі акт першої інстанції"),
                           (poch + ". Ухвалити нове судове рішення. Зобов'язати підготувати та направити довідку для розгляду.", "нове рішення"),
                           ("Касаційну скаргу залишити без задоволення, постанову - без змін. Змінити розподіл судових витрат.", "без змін"),
                           ("Мотивувальну частину постанови змінити.", "змінено")):
            self.assertEqual(a.rezultat_vs(rez), ochik, rez)

    def test_akt_inshoi_apeliatsii(self):
        t = "ПОСТАНОВА Верховний Суд розглянув касаційну скаргу на постанову {} апеляційного адміністративного суду від 01.06.2026. Позивач послався на постанову Шостого апеляційного адміністративного суду." + " слово" * 300 + " ПОСТАНОВИВ: Касаційну скаргу залишити без задоволення."
        self.assertIsNone(a.rozbir_vs(t.format("Сьомого"), meta(), "Шост"))
        self.assertEqual(a.rozbir_vs(t.format("Шостого"), meta(), "Шост")["out"], "без змін")


class TestZapusk(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.p = lambda x: os.path.join(self.t.name, x)

    def tsv(self, nazva, rr):
        with open(self.p(nazva), "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rr[0]), delimiter="\t")
            w.writeheader()
            w.writerows(rr)

    def zapusk(self, *argy):
        o = io.StringIO()
        with contextlib.redirect_stdout(o):
            a.main(list(argy))
        return o.getvalue()

    def test_rozmitka(self):
        self.tsv("m.tsv", [meta(1), meta(2, status="0"), meta(3)])
        os.makedirs(self.p("t"))
        with open(self.p("t/1.txt"), "w", encoding="utf-8") as f:
            f.write(postanova("Апеляційну скаргу залишити без задоволення, а рішення - без змін."))
        o = self.zapusk("rozmitka", "--in", self.p("m.tsv"), "--dir", self.p("t"), "--out", self.p("r.tsv"), "--jobs", "1", "--suddi", "Прикладів,Умовна")
        self.assertIn("без загального доступу: 1; без тексту: 1; розмічено: 1", o)
        self.assertIn("мало суддів-доповідачів", o)
        self.assertEqual(a.zk.chytaty_tsv(self.p("r.tsv"))[0]["kol"], "Вигадько; Прикладів; Умовна")

    def test_porivniannia_i_hrupy(self):
        rr = [riadok(i, f"{'640' if i % 5 == 0 else '320'}/{i}/26", kol=k, out="змінено" if (i % 3 == 0 and k[0] == "А") else "без змін", sud=s)
              for i, (k, s) in enumerate([(k, s) for k in ("А; Б; В", "Г; Д; Е", "Ж; З; И") for s in ("Київський", "Черкаський")] * 60)]
        self.tsv("r.tsv", rr)
        o = self.zapusk("porivniannia", "--in", self.p("r.tsv"), "--out", self.p("x"), "--min-kol", "100")
        self.assertIn("## Суди: справи ліквідованих судів", o)
        self.assertIn("Колегій від 100 справ: 3", o)
        self.assertIn("не означає помилок", o)
        self.assertNotIn("доповідач", o)
        o = self.zapusk("hrupy", "--in", self.p("r.tsv"), "--out", self.p("g"))
        self.assertIn("1 груп із 1", o)
        with self.assertRaises(SystemExit):
            self.zapusk("porivniannia", "--in", self.p("r.tsv"), "--out", self.p("x"), "--akt", "ухвала")


if __name__ == "__main__":
    unittest.main()
