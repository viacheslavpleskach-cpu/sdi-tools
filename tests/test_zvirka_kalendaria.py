"""Офлайн-тести zvirka_kalendaria.py (реєстр пропозицій СДІ, № 397, 408, 410, 444): нові постанови палат і відступи порівняно з таблицею позицій
і документами Word, склад суду, згадки справ з аркушів «Не цитувати» після відступу.

Автор: В'ячеслав Плескач. Номери справ, дати й обставини вигадані; звороти — за зразком постанов ВС.
"""
import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import zvirka_kalendaria as z  # noqa: E402

try:
    import openpyxl
except ImportError:
    openpyxl = None

KOL = "ПОСТАНОВА\nВерховний Суд у складі колегії суддів Касаційного адміністративного суду: судді-доповідача Іваненка І.І.,\n"
PAL = "ПОСТАНОВА\nВерховний Суд у складі cудової палати з розгляду справ щодо захисту соціальних прав Касаційного адміністративного суду:\n"
OBP = "ПОСТАНОВА\nВерховний Суд у складі колегії суддів об`єднаної палати Касаційного адміністративного суду:\n"
KIN = "\nПОСТАНОВИВ:\nКасаційну скаргу залишити без задоволення."


def dok(i, sprava, data="2026-05-05", sud="9921", vyd="4", forma="2"):
    return dict(judgment_code=forma, doc_id=str(i), cause_num=sprava, adjudication_date=data, receipt_date=data, date_publ=data, court_code=sud, justice_kind=vyd, category_name="пенсії")


def word(shliakh, *abzatsy):
    """Документ Word: абзац — рядок або (рівень заголовка, текст)."""
    tilo = "".join(f'<w:p><w:pPr><w:pStyle w:val="H{a[0]}"/></w:pPr><w:r><w:t>{a[1]}</w:t></w:r></w:p>' if isinstance(a, tuple)
                   else f"<w:p><w:hyperlink><w:r><w:t>{a}</w:t></w:r></w:hyperlink></w:p>" for a in abzatsy)
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    with zipfile.ZipFile(shliakh, "w") as f:
        f.writestr("word/document.xml", f"<w:document {w}><w:body>{tilo}</w:body></w:document>")
        f.writestr("word/styles.xml", f'<w:styles {w}>' + "".join(f'<w:style w:styleId="H{n}"><w:name w:val="heading {n}"/></w:style>' for n in (1, 2)) + "</w:styles>")


def run(dokumenty, teksty, osnovni=("999/10/20",), zhadani=()):
    k = z.ks.kliuch
    return z.analiz(dokumenty, lambda i: teksty.get(str(i)), {k(s): "Пенсії, рядок 2" for s in osnovni}, {k(s): "Не цитувати, рядок 3" for s in zhadani})


class TestOznaky(unittest.TestCase):
    def test_zbih(self):
        o = z.oznaky("№ 393 ; пільгов* вислуг* | кратн* обчисленн* ; обов'яз*")
        t = "Постанова №393 визначає порядок обчислення вислуги років для військових.\nСуд вважає, що пільгову  вислугу за №393 орган зобов`язаний зарахувати, це його обов’язок."
        k, abz = z.zbih(o, t)
        self.assertEqual(k, 1)
        self.assertTrue(abz.startswith("Суд вважає"))
        self.assertIsNone(z.zbih(o, "Постанова № 393: пільгова вислуга."))                # бракує третьої умови
        self.assertIsNone(z.zbih(z.oznaky("382"), "Стаття 3821"))

    def test_poriadok_i_povtory(self):
        p = [dict(nomer=1, pytannia="П", stan="", de="Розбіжності, рядок 2", oznaky=z.oznaky("надбавк*"), spravy={z.ks.kliuch("999/3/25"): {"2026-05-05"}, z.ks.kliuch("999/4/25"): set()})]
        slova = "\nКолегія суддів звертає увагу на розмір надбавки за вислугу років."
        akty = z.zibraty([dok(1, "999/1/25"), dok(2, "999/2/25"), dok(3, "999/3/25"), dok(4, "999/4/25")],
                         {"1": KOL + slova + KIN, "2": PAL + slova + KIN, "3": KOL + slova + KIN, "4": KOL + "\nПро інше." + KIN}.get)[0]
        r = z.za_pytanniamy(akty, p)
        self.assertEqual([(x["doc_id"], x["vaha"]) for x in r], [("4", 3), ("2", 2), ("1", 1)])   # № 3 уже на аркуші (та сама дата)
        self.assertIn("ПАЛАТА, № 999/2/25", "\n".join(z.rozdil6(p, r)))


class TestSklad(unittest.TestCase):
    def test_sklad(self):
        self.assertEqual(z.sklad(KOL, "9921"), "колегія")
        self.assertEqual(z.sklad(PAL, "9921"), "палата")               # перша літера «c» — латинська, як у справжніх постановах
        self.assertEqual(z.sklad(OBP, "9921"), "об'єднана палата")
        self.assertEqual(z.sklad(KOL, "9951"), "Велика Палата")
        self.assertEqual(z.sklad(KOL.replace("Касаційного", "Касаційного адміністративного суду: Верховний Суд у складі судової палати"), "9921"), "палата")

    def test_palata_lyshe_v_motyvakh(self):
        t = KOL + "розглянувши касаційну скаргу," + "x" * 1600 + "\nВерховний Суд у складі судової палати у постанові зазначив."
        self.assertEqual(z.sklad(t, "9921"), "колегія")

    def test_palata_z_latynskymy_literamy(self):               # як у № 240/3843/24: «cудoвoї пaлaти» з латинськими c, o, a
        self.assertEqual(z.sklad("ПОСТАНОВА\nВерховний Суд у склaдi cудoвoї пaлaти з розгляду справ щодо податків:\nрозглянув", "9921"), "палата")

    def test_palata_nazvana_kolehiieiu(self):                  # як у № 520/2941/24: шапка — «колегія суддів», розглянула палата
        suddi = ", ".join(f"{p}а А.А." for p in ("Іванов", "Петров", "Сидоров", "Коваль", "Мельник", "Ткач", "Бондар"))
        shapka = f"ПОСТАНОВА\nВерховний Суд у складі колегії суддів: {suddi},\nрозглянувши справу\n"
        palata = shapka + "Справу передано на розгляд судової палати.\nСудова палата зазначає, що строк пропущено." + KIN
        self.assertEqual(z.sklad(palata, "9921"), "палата")
        self.assertEqual(z.sklad(shapka + KIN, "9921"), "колегія")       # у шапці названо й суддів апеляційного суду
        self.assertEqual([r["sprava"] for r in run([dok(1, "999/77/25")], {"1": palata})[0]], ["999/77/25"])

    def test_bez_skladu_v_shaptsi(self):
        self.assertEqual(z.sklad("ПОСТАНОВА\nрозглянувши касаційну скаргу" + KIN, "9921"), "колегія")


class TestSpravy(unittest.TestCase):
    def test_nomery(self):
        self.assertEqual(z.spravy("№ 999/10/20 від 05.05.2026, №600/1/25-а; 1.380.2019.001584; постанова № 704, Закон № 796-XII, 12/05"),
                         ["999/10/20", "600/1/25-а", "1.380.2019.001584"])


class TestAnaliz(unittest.TestCase):
    def test_nova_palata(self):
        t = PAL + "Судова палата формулює такий правовий висновок: пільга не діє." + KIN
        novi, v, d, l, _ = run([dok(1, "999/77/25")], {"1": t})
        self.assertEqual([r["sprava"] for r in novi], ["999/77/25"])
        self.assertIn("пільга не діє", novi[0]["tekst"])
        self.assertEqual((v, d, l["palat"]), ([], [], 1))

    def test_kolehiia_ne_pokazuietsia(self):
        self.assertEqual(run([dok(1, "999/77/25")], {"1": KOL + "Отже, позов обґрунтований." + KIN})[0], [])

    def test_uzhe_v_tablytsi_i_zhadano(self):
        t = {"1": PAL + KIN, "2": PAL + KIN}
        novi = run([dok(1, "999/10/20-а"), dok(2, "999/11/20")], t, zhadani=("999/11/20",))[0]
        self.assertEqual([(r["sprava"], r["de"]) for r in novi], [("999/11/20", "Не цитувати, рядок 3")])

    def test_vidstup_palaty(self):
        for r in ("Судова палата вважає за необхідне відступити від висновку, викладеного у постанові від 01.02.2020 у справі № 999/10/20.",
                  "Отже, судова палата уважає за необхідне відступити від указаних висновків у справі №999/10/20.",
                  "Судова палата відступає від висновків, викладених у постанові у справі № 999/10/20."):
            _, v, d, _, _ = run([dok(1, "999/77/25")], {"1": PAL + r + KIN})
            self.assertEqual([(x["vid_spravy"], x["de"]) for x in v], [("999/10/20", "Пенсії, рядок 2")], r)

    def test_vidstup_pereliky_abzatsamy(self):
        t = PAL + "Судова палата вважає за необхідне відступити від висновків, викладених у постановах:\n- від 01.02.2020 у справі № 999/5/19;\n- від 03.02.2020 у справі № 999/10/20.\nДалі суд зазначає у справі № 999/6/19." + KIN
        novi, v, _, _, _ = run([dok(1, "999/77/25")], {"1": t})
        self.assertEqual([x["vid_spravy"] for x in v], ["999/10/20"])
        self.assertEqual(novi[0]["vid_spravy"], "999/5/19; 999/10/20")

    def test_vidmova_vid_vidstupu(self):
        for r in ("Судова палата не вбачає підстав для відступу від висновку у справі № 999/10/20.",
                  "Скаржник вважає за необхідне відступити від висновку у справі № 999/10/20."):
            self.assertEqual(run([dok(1, "999/77/25")], {"1": PAL + r + KIN})[1], [], r)

    def test_kolehiia_ne_vidstupaie(self):
        _, v, d, _, _ = run([dok(1, "999/77/25")], {"1": KOL + "Позивач просить відступити від висновку у справі № 999/10/20." + KIN})
        self.assertEqual((v, [x["vid_spravy"] for x in d]), ([], ["999/10/20"]))

    def test_mynulyi_vidstup_ne_dovid(self):
        t = KOL + "У постанові у справі № 999/10/20 судова палата відступила від висновку у справі № 999/5/19." + KIN
        self.assertEqual(run([dok(1, "999/77/25")], {"1": t})[1:3], ([], []))

    def test_dvi_publikatsii(self):
        povna = PAL + "Судова палата відступає від висновків у справі № 999/10/20." + KIN
        novi, v, _, l, _ = run([dok(1, "999/77/25"), dok(2, "999/77/25")], {"1": PAL + KIN, "2": povna})
        self.assertEqual((len(novi), len(v), l["aktiv"], novi[0]["doc_id"]), (1, 1, 1, "2"))

    def test_velyka_palata(self):
        t = {"1": KIN, "2": KIN, "3": "Висновок у справі № 999/10/20 застосовний." + KIN, "4": KIN}
        d = [dok(1, "999/1/25", sud="9951"), dok(2, "999/2/25", sud="9951", vyd="1"), dok(3, "999/3/25", sud="9951", vyd="1"), dok(4, "990SCGC/4/25", sud="9951")]
        self.assertEqual(sorted(r["sprava"] for r in run(d, t)[0]), ["999/1/25", "999/3/25"])

    def test_persha_instantsiia(self):
        t = {"1": KIN, "2": KIN, "3": "Велика Палата відступає від висновків у справі № 999/10/20." + KIN, "4": KIN}
        d = [dok(1, "990/1/25", sud="9951"), dok(2, "990S\u0421G\u0421/2/25", sud="9951"), dok(3, "990/3/25", sud="9951"), dok(4, "П/800/4/13", sud="9951")]
        novi, v, _, l, _ = run(d, t)
        self.assertEqual(([r["sprava"] for r in novi], len(v), l["persha"]), (["990/3/25"], 1, 3))
        self.assertFalse(z.PERSHA.match("999/990/20"))

    def test_zrazkova(self):
        t = {"1": "РІШЕННЯ у зразковій справі" + KIN, "2": "РІШЕННЯ" + KIN, "3": "РІШЕННЯ, клопотання про зразкову справу" + KIN}
        novi, _, _, l, _ = run([dok(1, "999/1/25", forma="3"), dok(2, "999/2/25", forma="3"), dok(3, "990/3/25", forma="3"), dok(4, "999/4/25", forma="13")], dict(t, **{"4": t["1"]}))
        self.assertEqual((sorted((r["sprava"], r["sklad"]) for r in novi), l["zrazkovykh"]), ([("999/1/25", "зразкова справа"), ("999/4/25", "зразкова справа")], 2))

    def test_peredachi(self):
        r = ["Ухвалою Верховного Суду від 22 травня 2026 року справу №999/30/26 (провадження № К/990/1/26) передано на розгляд об`єднаної палати Касаційного адміністративного суду.",
             "Колегія суддів ухвалою від 01.06.2026 передала справу № 999/77/25 на розгляд судової палати.",
             "Справу № 999/31/26 передано на розгляд до суду першої інстанції."]
        self.assertEqual({s: v[:2] for s, v in z.peredachi(r, "999/77/25").items()}, {"999/30/26": ("2026-05-22", "об`єднаної палати")})

    def test_ukhvala_ne_akt(self):
        t = "УХВАЛА про відмову у відкритті провадження у зразковій справі\nСправу № 999/30/26 передано на розгляд судової палати."
        novi, _, _, l, p = run([dok(1, "999/1/26", forma="15")], {"1": t})
        self.assertEqual((novi, l["ukhval"], [r["sprava"] for r in p.values()]), ([], 1, ["999/30/26"]))

    def test_nevyrisheni(self):
        k = z.ks.kliuch
        p = {k(s): dict(sprava=s, koly=d, kudy="судової палати") for s, d in (("999/30/26", "2026-05-22"), ("999/31/26", "2026-05-22"), ("999/32/26", "2026-05-22"))}
        rr = [dok(1, "999/30/26", "2026-06-01", forma="5"), dok(2, "999/31/26", "2026-06-01"), dok(3, "999/32/26", "2026-03-01")]
        with tempfile.TemporaryDirectory() as t:
            def zapusk(argy):
                with open(os.path.join(t, "peredani.tsv"), "w", encoding="utf-8", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=list(rr[0]), delimiter="\t")
                    w.writeheader()
                    w.writerows(rr)
            with mock.patch.object(z, "zapusk", zapusk):
                self.assertEqual(sorted(r["sprava"] for r in z.nevyrisheni(p, {k("999/30/26"): "Пенсії, рядок 2"}, {}, t)), ["999/30/26", "999/32/26"])
        self.assertEqual(z.nevyrisheni({}, {}, {}, "/nema"), [])

    def test_bez_tekstu(self):
        self.assertEqual(run([dok(1, "999/77/25")], {})[3]["bez_tekstu"], 1)


class TestDokumenty(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.d = os.path.join(self.t.name, "Картки.docx")

    def test_vidstup_vid_spravy_z_dokumenta(self):
        k = z.ks.kliuch
        t = {"1": PAL + "Судова палата відступає від висновків у справах № 999/10/20 і № 999/40/21." + KIN, "2": PAL + KIN}
        u_dok = {k("999/40/21"): "«Картки», розділ «Картка 1»", k("999/78/25"): "«Картки»", k("999/10/20"): "«Картки»"}
        novi, v, _, _, _ = z.analiz([dok(1, "999/77/25"), dok(2, "999/78/25")], lambda i: t.get(str(i)), {k("999/10/20"): "Пенсії, рядок 2"}, {}, u_dok)
        self.assertEqual({r["vid_spravy"]: r["de"] for r in v}, {"999/10/20": "Пенсії, рядок 2; «Картки»", "999/40/21": "«Картки», розділ «Картка 1»"})
        self.assertEqual({r["sprava"]: r["de"] for r in novi}, {"999/77/25": "", "999/78/25": "«Картки»"})     # документ таблиці не замінює

    def test_z_dokumenta(self):
        word(self.d, "Вступ, № 999/1/20.", (1, "Картка 1"), "№ 999/40/21 від 01.02.2026", (2, "Доводи"), "№ 999/41/21; № 999/40/21", (1, "Картка 2"), "№ 999/42/21")
        self.assertEqual(z.z_dokumenta(self.d), {z.ks.kliuch(s): de for s, de in (
            ("999/1/20", "«Картки»"), ("999/40/21", "«Картки», розділ «Картка 1»"),
            ("999/41/21", "«Картки», розділ «Картка 1 / Доводи»"), ("999/42/21", "«Картки», розділ «Картка 2»"))})


def ryadok(sprava, data="2025-02-01", vidstup="2026-03-01", nova="999/50/24", de="Не цитувати, рядок 2"):
    k = z.ks.kliuch
    return {k(sprava): [dict(data=data, vidstup=vidstup, zamina=f"№ {nova}", novi={k(nova)} - {k(sprava)}, de=de)]}


class TestPisliaVidstupu(unittest.TestCase):
    """Справа 999/5/19 — на аркуші «Не цитувати», від неї відступлено 01.03.2026 у справі № 999/50/24."""
    ZGADKA = "Аналогічний висновок викладено у постанові Верховного Суду від 01.02.2025 у справі № 999/5/19."

    def stan(self, tekst, data="2026-05-05", zab=None, **k):
        out, inshi = z.pislia_vidstupu(z.zibraty([dok(1, "999/77/25", data, **k)], lambda i: KOL + tekst + KIN)[0], zab or ryadok("999/5/19"))
        return [r["stan"] for r in out], inshi

    def test_motyvy(self):
        self.assertEqual(self.stan(self.ZGADKA), (["мотиви"], 0))
        self.assertEqual(self.stan("12. Колегія суддів відхиляє посилання скаржника на постанову у справі № 999/5/19."), (["мотиви"], 0))

    def test_do_vidstupu_i_toho_dnia(self):
        self.assertEqual(self.stan(self.ZGADKA, "2026-02-28"), ([], 0))
        self.assertEqual(self.stan(self.ZGADKA, "2026-03-01"), ([], 0))

    def test_dovody(self):
        for r in ("Скаржник посилається на постанову від 01.02.2025 у справі № 999/5/19.",
                  "Також відповідач зазначив, що у справі № 999/5/19 вирішено інакше.",
                  "8. Суд апеляційної інстанції керувався висновком у справі № 999/5/19.",
                  "10. Задовольняючи позов, суд першої інстанції виходив з того, що у справі № 999/5/19 строк не застосовано."):
            self.assertEqual(self.stan(r), (["доводи"], 0), r)
            self.assertEqual(self.stan(r + "\n" + self.ZGADKA), (["мотиви"], 0), r)

    def test_vidstup_nazvano(self):
        self.assertEqual(self.stan(self.ZGADKA + "\nСудова палата у справі № 999/50/24 відступила від цього висновку."), (["відступ названо"], 0))
        self.assertEqual(self.stan("У постанові від 01.03.2026 палата відступила від висновку у справі № 999/5/19."), (["відступ названо"], 0))  # описка в номері новішої

    def test_novishu_nazvala_lyshe_storona(self):
        self.assertEqual(self.stan("Скаржник посилається на постанову у справі № 999/50/24.\n" + self.ZGADKA), (["мотиви"], 0))

    def test_inshe_rishennia_tiiei_spravy(self):
        self.assertEqual(self.stan("Ухвалою від 12 серпня 2022 року у справі №999/5/19 строк поновлено."), ([], 1))
        self.assertEqual(self.stan("У постановах від 3 січня, 1 лютого та 10 жовтня 2025 року (справи №№ 999/4/19, 999/5/19) сказано те саме."), (["мотиви"], 0))

    def test_zamineno_v_tii_samii_spravi(self):
        zab = ryadok("999/5/19", nova="999/5/19")
        self.assertEqual(self.stan("Рішенням окружного адміністративного суду від 01.02.2025 у справі № 999/5/19 норму визнано нечинною. Суд погоджується.", zab=zab)[0], ["доводи"])
        self.assertEqual(self.stan("Отже, рішення у справі № 999/5/19 було чинним.", zab=zab), (["мотиви"], 0))
        self.assertEqual(self.stan("Отже, рішення у справі № 999/5/19 було чинним.\nПостановою Верховного Суду від 01.03.2026 у справі № 999/5/19 його скасовано.", zab=zab),
                         (["відступ названо"], 0))

    def test_vlasna_sprava_i_ukhvala(self):
        a = z.zibraty([dok(1, "999/5/19")], lambda i: KOL + self.ZGADKA + KIN)[0]
        self.assertEqual(z.pislia_vidstupu(a, ryadok("999/5/19")), ([], 0))
        a = z.zibraty([dok(1, "999/77/25", forma="15")], lambda i: "УХВАЛА\n" + self.ZGADKA)[0]
        self.assertEqual(z.pislia_vidstupu(a, ryadok("999/5/19")), ([], 0))

    def test_dvi_spravy_odnoho_riadka(self):
        zab = {**ryadok("999/5/19"), **ryadok("999/6/19")}
        a = z.zibraty([dok(1, "999/77/25")], lambda i: KOL + "Скаржник посилається на справу № 999/5/19.\nТак само вирішено справу № 999/6/19." + KIN)[0]
        out, _ = z.pislia_vidstupu(a, zab)
        self.assertEqual([(r["stan"], r["vid_spravy"]) for r in out], [("мотиви", "999/5/19; 999/6/19")])
        self.assertIn("Так само вирішено", out[0]["tekst"])


@unittest.skipUnless(openpyxl, "немає openpyxl")
class TestZapusk(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.x = os.path.join(self.t.name, "k.xlsx")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Пенсії"
        ws.append(["№", "Питання", "Справа №", "Що змінилося"])
        ws.append([1, "Строк", "999/10/20", "Так само № 999/12/21"])
        n = wb.create_sheet("Не цитувати – решта")
        n.append(["Категорія", "Справа №", "Дата", "Чим замінено"])
        n.append(["Пенсії", "999/5/19; 999/6/19", "01.02.2025; 03.02.2025", "№ 999/50/24 від 01.03.2026"])
        n.append(["Пенсії", "999/7/19", "04.02.2025", "Норму змінено"])
        wb.save(self.x)

    def main(self, *a):
        with contextlib.redirect_stdout(io.StringIO()) as o:
            z.main(["--tablytsia", self.x, "--out", os.path.join(self.t.name, "o"), "--teka", os.path.join(self.t.name, "d"), *a])
        return o.getvalue()

    def test_tablytsia(self):
        o, zh = z.z_tablytsi(self.x)
        self.assertEqual(o, {z.ks.kliuch("999/10/20"): "Пенсії, рядок 2"})
        self.assertEqual(sorted(zh), sorted(map(z.ks.kliuch, ("999/12/21", "999/5/19", "999/6/19", "999/7/19", "999/50/24"))))

    def test_zaborony(self):
        zab, uv = z.zaborony(self.x)
        self.assertEqual({k: [(r["data"], r["vidstup"]) for r in v] for k, v in zab.items()},
                         {z.ks.kliuch("999/5/19"): [("2025-02-01", "2026-03-01")], z.ks.kliuch("999/6/19"): [("2025-02-03", "2026-03-01")]})
        self.assertIn("рядок 3", uv[0])                                             # рядок без дати відступу не губиться мовчки
        wb = openpyxl.load_workbook(self.x)
        del wb["Не цитувати – решта"]
        wb.save(self.x)
        zab, uv = z.zaborony(self.x)
        self.assertEqual((zab, len(uv)), ({}, 1))

    def test_tablytsia_bez_stovptsia(self):
        openpyxl.Workbook().save(self.x)
        with self.assertRaises(SystemExit):
            self.main("--vid", "2026-05-01")

    def _merezha(self, status="2026-05-20"):
        def zapusk(argy):
            out = argy[argy.index("--out") + 1] if "--out" in argy else None
            if argy[0] == "meta":
                self.assertEqual(argy[argy.index("--from") + 1], "2026-01-01")      # ухвалено раніше, оприлюднено пізніше
                rr = [dok(1, "999/77/25", "2026-04-01"), dok(2, "999/78/25", "2026-04-30"), dok(3, "999/79/25", "2026-05-12", forma="5")] if "9921" in argy else []
                for r in rr:
                    r["date_publ"] = {"1": "2026-05-10", "2": "2026-04-30", "3": "2026-05-12"}[r["doc_id"]]
                with open(out, "w", encoding="utf-8", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=list(dok(1, "")), delimiter="\t")
                    w.writeheader()
                    w.writerows(rr)
                with open(out + ".pidsumok.json", "w", encoding="utf-8") as f:
                    json.dump(dict(poperedzhennia=["останній день неповний"], vylucheno_status0=3, ostannii_den_nepovnyi=[status, status]), f)
            else:
                teka = argy[argy.index("--dir") + 1]
                os.makedirs(teka)
                with open(os.path.join(teka, "1.txt"), "w", encoding="utf-8") as f:
                    f.write(PAL + "Судова палата відступає від висновків у справі № 999/10/20.\nТак само вирішено справу № 999/6/19." + KIN)
        return mock.patch.object(z, "zapusk", zapusk)

    def test_povnyi_zapusk(self):
        with self._merezha():
            o = self.main("--vid", "2026-05-01", "--do", "2026-05-21")
        self.assertIn("Постанов у вибірці: 1,", o)                                 # оприлюднену 30.04 і ухвалу відкинуто
        self.assertIn("немає в таблиці: 1", o)
        self.assertIn("## 2. Відступи від постанов із таблиці: 1", o)
        self.assertIn("документів без загального доступу (разом з ухвалами) — 3", o)
        self.assertIn("наступний запуск — з --vid 2026-05-20", o)
        self.assertEqual(o.count("останній день неповний"), 1)
        self.assertIn("без згадки про відступ: 1", o)
        self.assertIn("**№ 999/77/25** від 2026-04-01, палата: названо № 999/6/19", o)
        self.assertEqual({r["vid"] for r in z.chytaty_tsv(os.path.join(self.t.name, "o.tsv"))}, {"нова", "відступ", "після відступу: мотиви"})

    def test_zapusk_z_dokumentom(self):
        d = os.path.join(self.t.name, "Картки.docx")
        word(d, (1, "Картка 1"), "Див. № 999/10/20.")
        with self._merezha():
            o = self.main("--vid", "2026-05-01", "--do", "2026-05-21", "--dokumenty", d)
        self.assertIn("Документи: Картки.docx.", o)
        self.assertIn("## 2. Відступи від постанов із таблиці і документів: 1", o)
        self.assertIn("(Пенсії, рядок 2; «Картки», розділ «Картка 1»)", o)

    def _arkush(self, *riadky, shapka=("№", "Питання", "Стан", "Підхід 1", "Ознаки для пошуку")):
        wb = openpyxl.load_workbook(self.x)
        s = wb.create_sheet("Розбіжності апеляції")
        s.append(shapka)
        for r in riadky:
            s.append(r)
        wb.save(self.x)

    def test_rozbizhnosti(self):
        self._arkush((1, "Розмір надбавки", "розходяться", "№ 999/77/25 від 01.02.2026\n№ 999/80/25 від 03.04.2026", "надбавк* ; довідк* | № 45"), (2, "Без ознак", "", "№ 999/81/25", None))
        pyt, uv = z.rozbizhnosti(self.x)
        self.assertEqual([(p["nomer"], p["pytannia"], p["stan"]) for p in pyt], [(1, "Розмір надбавки", "розходяться")])
        self.assertEqual(pyt[0]["spravy"][z.ks.kliuch("999/77/25")], {"2026-02-01"})
        self.assertIn("немає ознак", uv[0])
        self.assertNotIn(z.ks.kliuch("999/77/25"), z.z_tablytsi(self.x)[0])              # справа з аркуша розбіжностей не стає «позицією таблиці»
        with self._merezha():
            o = self.main("--vid", "2026-05-01", "--do", "2026-05-21")
        self.assertIn("## 6. Питання, де практика розходиться: 1; переглянуто справ з аркуша або вирішено палатою: 1", o)
        self.assertIn("СПРАВА З АРКУША, № 999/77/25 від 2026-04-01, палата", o)
        self.assertIn("Розбіжності апеляції, рядок 3: немає ознак", o)

    def test_bez_arkusha_rozdilu_nemaie(self):
        with self._merezha():
            self.assertNotIn("## 6.", self.main("--vid", "2026-05-01", "--do", "2026-05-21"))

    def test_khybni_oznaky_ne_hubliatsia(self):
        self._arkush((1, "Питання", "", "", "надбавк* ; | довідк*"))
        with self.assertRaises(SystemExit) as e:
            z.rozbizhnosti(self.x)
        self.assertIn("порожня умова", str(e.exception))

    def test_dokument_bez_sprav(self):
        d = os.path.join(self.t.name, "Інший.docx")
        word(d, "Тут немає номерів справ.")
        with self.assertRaises(SystemExit) as e:
            self.main("--vid", "2026-05-01", "--dokumenty", d)
        self.assertIn("Інший.docx", str(e.exception))

    def test_pomylka_zavantazhennia_ne_nul(self):
        with mock.patch.object(z.subprocess, "run", return_value=mock.Mock(returncode=2, stderr="недоступно", stdout="")):
            with self.assertRaises(SystemExit) as e:
                self.main("--vid", "2026-05-01", "--do", "2026-05-21")
        self.assertIn("не означає, що нової практики немає", str(e.exception))


if __name__ == "__main__":
    unittest.main()
