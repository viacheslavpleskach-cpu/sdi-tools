"""Офлайн-тести perevirka_posylan.py (реєстр пропозицій СДІ, № 409): реквізити рішень біля посилань на ЄДРСР.

Автор: В'ячеслав Плескач. Номери справ, дати й прізвища вигадані; звороти шапок — за зразком постанов ВС.
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import perevirka_posylan as p  # noqa: E402

try:
    import openpyxl
except ImportError:
    openpyxl = None

URL = "https://reyestr.court.gov.ua/Review/"
TROIE = "судді-доповідача Іваненка І.І., суддів: Петренка П.П., Сидоренка С.С., розглянувши справу"
SIM = "суддів: Іваненка І.І., Петренка П.П., Сидоренка С.С., Коваля К.К., Шевця Ш.Ш., Бондаря Б.Б., Мельника М.М., розглянувши справу"
KOL = "ПОСТАНОВА Верховний Суд у складі колегії суддів Касаційного адміністративного суду: " + TROIE


def riadok(i="140000001", sprava="999/10/25", data="2026-03-05", sud="9921"):
    return dict(doc_id=i, cause_num=sprava, adjudication_date=data + " 00:00:00", court_code=sud)


def pos(napys="", kontekst="", i="140000001"):
    return dict(doc_id=i, napys=napys, kontekst=kontekst or napys, de="рядок 1", fail="d.md")


def stan(napys, r=None, tekst=KOL, zab=None, kontekst=""):
    x = p.zvirka(pos(napys, kontekst), r or riadok(), tekst, zab or {})
    return x["stan"], x["prymitka"]


class TestSklad(unittest.TestCase):
    def test_shapky(self):
        for t, s in ((KOL, "колегія"),
                     (KOL.replace("колегії суддів", "колегії суддів першої палати"), "колегія"),
                     (KOL.replace("колегії суддів Касаційного адміністративного", "колегії суддів Першої судової палати Касаційного цивільного"), "колегія"),
                     ("справа № 999/10/25 " + TROIE, "колегія"),                                              # шапка без слів «у складі»
                     (KOL.replace("колегії суддів", "судової палати з розгляду справ щодо податків"), "палата"),
                     (KOL.replace("колегії суддів", "судoвoї палати з рoзгляду справ щoдo пoдатків"), "палата"),   # «o» латинська
                     (KOL.replace("Верховний Суд у складі колегії суддів", "Колегія суддів судової палати з розгляду справ"), "палата"),
                     (KOL.replace("колегії суддів", "колегії суддів об`єднаної палати"), "об'єднана палата"),
                     (KOL.replace(TROIE, SIM), "колегія?"),
                     (KOL.replace(TROIE, SIM) + " Ухвалою справу передано на розгляд судової палати. Судова палата зазначає таке.", "палата")):
            self.assertEqual(p.sklad(t, "9921")[0], s, t)
        self.assertEqual(p.sklad("", "9951")[0], "Велика Палата")
        self.assertEqual(p.sklad(KOL, "4855"), ("", 0))

    def test_suddi_poperednikh_instantsii(self):
        # № 420: після складу — «перевіривши касаційну скаргу … (суддя …) … (судді …)»; суддів першої й апеляційної інстанцій не рахувати
        nyzhchi = " на рішення окружного суду (суддя Вигадана О. О.) та постанову апеляційного суду (судді: Вигадько А. Г., Приклад А. В., Зразок О. А.)"
        for diia in ("перевіривши касаційну скаргу", "розглянувши касаційну скаргу", "переглянувши справу за скаргою", "касаційну скаргу",
                     "учасники справи: позивач - ОСОБА_1, провівши попередній розгляд справи за касаційною скаргою"):
            for skl, ochik in ((TROIE, ("колегія", 3)), (SIM, ("колегія?", 7))):
                shapka = KOL.replace(TROIE, skl.replace(", розглянувши справу", ""))
                self.assertNotIn("розглян", shapka)
                self.assertEqual(p.sklad(shapka + ", " + diia + nyzhchi, "9921"), ochik, diia)

    def test_palata_lyshe_v_motyvakh(self):
        self.assertEqual(p.sklad(KOL + " Верховний Суд у складі судової палати зазначив. На розгляд судової палати справу передано.", "9921")[0], "колегія")

    def test_nazvanyi(self):
        self.assertEqual([p.nazvanyi_sklad(x) for x in ("Велика Палата, 05.03.2026", "ВП, № 1", "ОП КАС ВС", "судова палата", "колегія", "№ 999/10/25")],
                         ["Велика Палата", "Велика Палата", "об'єднана палата", "палата", "колегія", ""])


class TestZvirka(unittest.TestCase):
    def test_zbih(self):
        for n in ("05.03.2026, № 999/10/25", "колегія, 5 березня 2026 року, № 999/10/25-а"):
            self.assertEqual(stan(n), ("збіг", ""), n)
        self.assertEqual(stan("№ 999/10/25"), ("збіг", "дату не названо"))

    def test_rozbizhnosti(self):
        for n, slovo in (("05.03.2026, № 999/11/25", "номер справи"), ("06.03.2026, № 999/10/25", "дата"), ("палата, 05.03.2026, № 999/10/25", "склад суду")):
            s, u = stan(n)
            self.assertEqual(s, "РОЗБІЖНІСТЬ", n)
            self.assertTrue(u.startswith(slovo), u)
        self.assertEqual(stan("колегія, 05.03.2026, № 999/10/25", tekst=KOL.replace("колегії суддів", "судової палати"))[0], "РОЗБІЖНІСТЬ")

    def test_uvaha(self):
        self.assertIn("ухвалила палата", stan("05.03.2026, № 999/10/25", tekst=KOL.replace("колегії суддів", "судової палати"))[1])
        s, u = stan("палата, 05.03.2026, № 999/10/25", tekst=KOL.replace(TROIE, SIM))
        self.assertEqual(s, "увага")
        self.assertIn("суддів у шапці — 7", u)

    def test_kontekst(self):
        self.assertEqual(stan("тут", kontekst="Див. постанову від 5 березня 2026 року у справі № 999/10/25 (тут)")[0], "збіг")
        self.assertEqual(stan("тут", kontekst="Див. постанову у справі № 999/12/25 (тут)")[0], "РОЗБІЖНІСТЬ")
        self.assertEqual(stan("тут", kontekst="Див. постанову (тут)")[0], "увага")

    def test_ne_tsytuvaty(self):
        zab = {p.ks.kliuch("999/10/25"): [("2026-03-05", "№ 999/20/25", "Не цитувати, рядок 2")]}
        s, u = stan("05.03.2026, № 999/10/25", zab=zab)
        self.assertEqual(s, "НЕ ЦИТУВАТИ")
        self.assertIn("999/20/25", u)
        self.assertEqual(stan("06.04.2026, № 999/10/25", r=riadok(data="2026-04-06"), zab=zab)[0], "увага")       # пізніше рішення в тій самій справі

    def test_ne_perevireno(self):
        self.assertEqual(p.zvirka(pos("№ 999/10/25"), None, "", {})["stan"], "не перевірено")
        self.assertEqual(p.zvirka(pos("№ 999/10/25", i="20000000"), riadok(), KOL, {})["stan"], "не перевірено")
        self.assertEqual(stan("05.03.2026, № 999/10/25", tekst="")[0], "не перевірено")


class TestParaNomerData(unittest.TestCase):
    """1.2.0 (зовнішній аудит 26.12.2026, № 1): дата сусідньої справи в тому самому абзаці не підтверджує цієї."""
    A, B, D, D2 = "№ 999/10/25", "№ 999/20/25", "05.03.2026", "06.04.2026"        # справа A — від D (реєстр)

    def u(self, k, napys="тут"):
        return stan(napys, kontekst=k)

    def test_chuzha_data(self):
        A, B, D, D2 = self.A, self.B, self.D, self.D2
        for k in (f"{A} від {D2} та {B} від {D}", f"{B} від {D} та {A} від {D2}", f"{A} від {D2}, {B} від {D}", f"{A} від {D2}; {B} від {D}",
                  f"постанови від {D2} у справі {A} та від {D} у справі {B}", f"{D2}, {A}; {D}, {B}", f"{A} ({D2}), {B} ({D})",
                  f"у справах {A} та {B} від {D2} та {D} відповідно", f"{A}; {B} | {D2}; {D}",
                  f"{A} від 6 квітня 2026 року та {B} від 5 березня 2026 року"):
            with self.subTest(k):
                s, p_ = self.u(k)
                self.assertEqual(s, "увага", p_)
                self.assertIn("у документі 06.04.2026", p_)
                s, p_ = self.u("", napys=k)                                       # обидві пари — в тексті самого посилання
                self.assertIn(s, ("РОЗБІЖНІСТЬ", "увага"), p_)
                self.assertIn("у документі 06.04.2026", p_)

    def test_vlasna_data(self):
        A, B, D, D2 = self.A, self.B, self.D, self.D2
        for k in (f"{A} від {D} та {B} від {D2}", f"{B} від {D2} та {A} від {D}", f"постанови від {D} у справі {A} та від {D2} у справі {B}", f"{D}, {A}; {D2}, {B}",
                  f"у справах {A} та {B} від {D} та {D2} відповідно", f"{A}; {B} | {D}; {D2}", f"{A} від {D}, постанова від {D2} у справі {B}",
                  f"у справах {A}, {B} від {D}", f"{A} від {D} (див. також {A} і {B} від {D2})"):
            with self.subTest(k):
                self.assertEqual(self.u(k), ("збіг", ""))
                self.assertEqual(self.u("", napys=k), ("збіг", ""))

    def test_riadok_tablytsi_z_datoiu_v_nazvi(self):
        """Дата в назві питання («станом на 01.01.2026») не зсуває пар далі в рядку."""
        A, B, D, D2 = self.A, self.B, self.D, self.D2
        k = f"Довідка на 01.01.2026: чи видавати | ні | {B} від {D2} № 999/30/25 від 07.05.2026 | так | {A} від {D} № 999/40/25 від 08.05.2026"
        self.assertEqual(self.u(k), ("збіг", ""))
        self.assertIn("у документі 06.04.2026", self.u(k.replace(D2, "09.05.2026").replace(D, D2))[1])
        self.assertEqual(self.u(f"Відмова до 28.08.2025 | розходяться | {A} від {D} {B} від {D2}"), ("збіг", ""))
        self.assertEqual(self.u(f"{D} | палата, пенсії | {A} | див. також {B}"), ("збіг", ""))

    def test_ne_vydno_chyia_data(self):
        A, B, D, D2 = self.A, self.B, self.D, self.D2
        s, p_ = self.u(f"у справах {A}, {B} від {D}, {D2}, 07.05.2026")
        self.assertEqual(s, "увага")
        self.assertIn("якої справи", p_)
        self.assertEqual(self.u(f"{B} від {D} та {A}"), ("збіг", "дату не названо"))      # D — дата іншої справи

    def test_data_odrazu_pislia_posylannia(self):
        """Номер — у посиланні, дата — поруч із ним: раніше лише «дату не названо», навіть коли дата хибна."""
        s, p_ = self.u(f"Див. {self.A} від {self.D2} та інші", napys=self.A)
        self.assertEqual(s, "увага")
        self.assertIn("у документі 06.04.2026", p_)
        self.assertEqual(self.u(f"Див. {self.A} від {self.D} та інші", napys=self.A), ("збіг", ""))
        self.assertEqual(self.u(f"Див. {self.A}, у якій 06.04.2026 відкрито провадження", napys=self.A), ("збіг", "дату не названо"))

    def test_odna_sprava(self):
        self.assertEqual(self.u(f"Рішення від 01.02.2025 скасовано постановою від {self.D} у справі {self.A}"), ("збіг", ""))


class TestRolDaty(unittest.TestCase):
    """1.3.0 (зовнішній аудит, другий раунд, № 1): дата через межу речення й дата іншої події не підтверджує рішення."""
    A, B, D, D2 = "№ 999/10/25", "№ 999/20/25", "05.03.2026", "06.04.2026"        # справа A — від D (реєстр)

    def test_perelik_ne_cherez_rechennia(self):
        A, B, D = self.A, self.B, self.D
        for k in (f"У справі {A} рішення не ухвалено. Постанова у справі {B} від {D}.", f"У справі {A} розгляд триває, а у справі {B} від {D} рішення є",
                  f"{A}. {B} від {D}"):
            with self.subTest(k):
                self.assertEqual(stan("тут", kontekst=k), ("збіг", "дату не названо"))
        for k in (f"у справах {A}, {B} від {D}", f"у справах {A} та {B} від {D}", f"у справах {A}, 999/30/25 і {B} ({D})", f"{A}; {B} | {D}"):
            with self.subTest(k):
                self.assertEqual(stan("тут", kontekst=k), ("збіг", ""))

    def test_data_bilia_nomera_perevazhaie(self):
        A, D, D2 = self.A, self.D, self.D2
        for k in (f"{A} від {D2}. Заяву подано {D}.", f"{A} ({D2}), засідання {D}", f"постанова від {D2} у справі {A}, скаргу подано {D}", f"{A} від {D2} | Заяву подано {D}",
                  f"{A} від {D2}. Заяву подано {D}. {self.B} від 07.05.2026"):
            with self.subTest(k):
                s, p_ = stan("тут", kontekst=k)
                self.assertEqual(s, "увага")
                self.assertIn("у документі 06.04.2026", p_)
                self.assertEqual(stan(k)[0], "РОЗБІЖНІСТЬ")                       # те саме — в тексті самого посилання
        s, p_ = stan("тут", kontekst=f"Рішення у справі {A} від {D2} залишено без змін постановою від {D}")
        self.assertEqual(s, "увага")
        self.assertIn("котрого рішення", p_)

    def test_rol_ne_zrozumila(self):
        A, D = self.A, self.D
        for k in (f"У справі {A} заяву подано {D}", f"Заяву подано {D} у справі {A}", f"{A}: станом на {D} розгляд триває", f"{A}, касаційне провадження відкрито {D}"):
            with self.subTest(k):
                s, p_ = stan("тут", kontekst=k)
                self.assertEqual(s, "увага")
                self.assertIn("не видно, що це дата рішення", p_)

    def test_rol_zrozumila(self):
        A, D = self.A, self.D
        for k in (f"У справі {A} Верховний Суд виснував (постанова від {D})", f"{A}, ВС залишив без змін {D}", f"{A} | пенсії | {D} | так", f"У справі {A} {D} Верховний Суд відмовив",
                  f"Заяву у справі {A} задоволено постановою від {D}", f"{A}, палата, {D}", f"Постанова у справі {A} від {D}. Заяву подано 01.01.2025."):
            with self.subTest(k):
                self.assertEqual(stan("тут", kontekst=k)[0], "збіг")

    def test_perestavleni_posylannia(self):
        A, B, D, D2 = self.A, self.B, self.D, self.D2
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "d.md")
            for a, b, ochik in (("140000001", "140000002", "збіг"), ("140000002", "140000001", "увага")):
                with open(f, "w", encoding="utf-8") as h:
                    h.write(f"{A} від {D} ([тут]({URL}{a})), {B} від {D2} ([тут]({URL}{b}))\n")
                x = [y for y in p.posylannia(f)[0] if y["doc_id"] == "140000001"]
                r = p.zvirka(x[0], riadok(), KOL, {})
                self.assertEqual(r["stan"], ochik, r["prymitka"])

    @unittest.skipUnless(openpyxl, "openpyxl")
    def test_docx_i_xlsx(self):
        """Той самий контрприклад аудитора: гіперпосилання в абзаці Word, у таблиці Word і в сусідній клітинці Excel."""
        ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
        k = f"{self.A} від {self.D2}. Заяву подано {self.D}. "
        tekst, link = f"<w:r><w:t>{k}</w:t></w:r>", '<w:hyperlink r:id="r1"><w:r><w:t>тут</w:t></w:r></w:hyperlink>'
        tila = (f"<w:p>{tekst}{link}</w:p>", f"<w:tbl><w:tr><w:tc><w:p>{tekst}</w:p></w:tc><w:tc><w:p>{link}</w:p></w:tc></w:tr></w:tbl>")
        with tempfile.TemporaryDirectory() as d:
            shliakhy = []
            for i, tilo in enumerate(tila):
                shliakhy.append(os.path.join(d, f"{i}.docx"))
                with zipfile.ZipFile(shliakhy[-1], "w") as h:
                    h.writestr("word/document.xml", f"<w:document {ns}><w:body>{tilo}</w:body></w:document>")
                    h.writestr("word/_rels/document.xml.rels", f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Target="{URL}140000001"/></Relationships>')
            wb = openpyxl.Workbook()
            wb.active.append(["Опис", "Джерело"])
            wb.active.append([k, "тут"])
            wb.active["B2"].hyperlink = URL + "140000001"
            shliakhy.append(os.path.join(d, "t.xlsx"))
            wb.save(shliakhy[-1])
            for f in shliakhy:
                x, = p.posylannia(f)[0]
                r = p.zvirka(x, riadok(), KOL, {})
                self.assertEqual(r["stan"], "увага", f)
                self.assertIn("у документі 06.04.2026", r["prymitka"])


class TestVersiia11(unittest.TestCase):
    """1.1.0, № 467: схожі літери в номері, номери «2а-…», склад суду поруч із посиланням."""

    def test_skhozhi_litery(self):
        r = riadok(sprava="990S\u0421G\u0421/99/25", sud="9951")
        self.assertEqual(stan("Велика Палата, № 990SCGC/99/25 від 05.03.2026", r, tekst="Велика Палата")[0], "збіг")

    def test_nomery_2a(self):
        self.assertEqual(p.spravy("№ 2а-99248/11/2670, № 852/2а-1/19, № 999/10/25"), ["2а-99248/11/2670", "852/2а-1/19", "999/10/25"])
        self.assertEqual(stan("05.03.2026, № 2а-99248/11/2670", riadok(sprava="2а-99248/11/2670"))[0], "збіг")

    def test_nomera_v_reiestri_nemaie(self):
        s, u = stan("№ 999/10/25 від 05.03.2026", riadok(sprava=""))
        self.assertEqual(s, "увага")
        self.assertIn("немає номера справи", u)

    def test_sklad_poruch(self):
        def f(k, n="№ 999/10/25"):
            return p.sklad_poruch(pos(n, k))
        self.assertEqual(f("Позиція: палата, № 999/10/25, п. 5"), "палата")
        self.assertEqual(f("№ 999/10/25 (05.03.2026), Велика Палата"), "Велика Палата")
        self.assertEqual(f("№ 999/10/25, об'єднана палата, 05.03.2026"), "об'єднана палата")
        self.assertEqual(f("палата, № 999/11/25; № 999/10/25"), "")
        self.assertEqual(f("палата, № 999/11/25, підтверджено в № 999/10/25"), "")
        self.assertEqual(f("Без складу: № 999/10/25"), "")

    def test_nazvano_raz(self):
        palata = "ПОСТАНОВА Верховний Суд у складі судової палати з розгляду справ щодо податків: " + SIM
        self.assertEqual(p.zvirka(pos("№ 999/10/25 від 05.03.2026"), riadok(), palata, {})["stan"], "увага")
        self.assertEqual(p.zvirka(pos("№ 999/10/25 від 05.03.2026"), riadok(), palata, {}, {"140000001"})["stan"], "збіг")

    def test_nomer_v_inshii_klityntsi(self):
        x = dict(pos("05.03.2026", "05.03.2026, раніше № 999/77/25"), riadok_tekst="999/10/25 | 05.03.2026, раніше № 999/77/25")
        self.assertEqual(p.zvirka(x, riadok(), KOL, {})["stan"], "збіг")


class TestVkhid(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = t.name

    def fail_(self, nazva, tekst):
        f = os.path.join(self.t, nazva)
        with open(f, "w", encoding="utf-8") as h:
            h.write(tekst)
        return f

    def test_md_i_html(self):
        md = p.posylannia(self.fail_("a.md", f"Так ([палата, № 999/10/25]({URL}140000001) \\*; № 999/11/25, {URL}140000002).\n"))[0]
        self.assertEqual([(x["doc_id"], x["napys"]) for x in md], [("140000001", "палата, № 999/10/25"), ("140000002", "")])
        h = p.posylannia(self.fail_("a.html", f'<p>Див. <a class="x" href="{URL}140000001">№ <b>999/10/25</b></a></p>'))[0]
        self.assertEqual([(x["doc_id"], x["napys"]) for x in h], [("140000001", "№ 999/10/25")])

    def test_docx(self):
        w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
        run = "<w:r><w:t>%s</w:t></w:r>"
        dokument = (f"<w:document {w}><w:body><w:p>{run % 'Див. '}<w:hyperlink r:id='r1'>{run % '№ 999/'}{run % '10/25'}</w:hyperlink></w:p>"
                    f"<w:p><w:r><w:instrText> HYPERLINK \"{URL}140000002\" </w:instrText></w:r><w:r><w:fldChar w:fldCharType='separate'/></w:r>{run % '№ 999/11/25'}<w:r><w:fldChar w:fldCharType='end'/></w:r>{run % ' далі'}</w:p>"
                    f"<w:tbl><w:tr><w:tc><w:p>{run % '№ 999/12/25'}</w:p></w:tc><w:tc><w:p><w:hyperlink r:id='r2'>{run % 'текст'}</w:hyperlink></w:p></w:tc></w:tr></w:tbl></w:body></w:document>")
        rel = "<Relationships xmlns='http://schemas.openxmlformats.org/package/2006/relationships'>" + "".join(f"<Relationship Id='r{k}' Target='{URL}{i}' TargetMode='External'/>" for k, i in ((1, 140000001), (2, 140000003))) + "</Relationships>"
        f = os.path.join(self.t, "a.docx")
        with zipfile.ZipFile(f, "w") as z:
            z.writestr("word/document.xml", dokument)
            z.writestr("word/_rels/document.xml.rels", rel)
        x = p.posylannia(f)[0]
        self.assertEqual([(y["doc_id"], y["napys"]) for y in x], [("140000001", "№ 999/10/25"), ("140000002", "№ 999/11/25"), ("140000003", "текст")])
        self.assertIn("999/12/25", x[2]["kontekst"])

    def test_format(self):
        with self.assertRaises(SystemExit):
            p.posylannia(self.fail_("a.pdf", ""))

    @unittest.skipUnless(openpyxl, "немає openpyxl")
    def test_povnyi_zapusk(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Податки"
        ws.append(["№", "Дата", "Справа №", "Склад суду", "Посилання", "Ризик"])
        ws.append([1, "05.03.2026", "999/10/25", "палата", URL + "140000001", "Раніше інакше: № 999/30/20"])
        n = wb.create_sheet("Не цитувати – решта")
        n.append(["Справа №", "Дата", "Чим замінено"])
        n.append(["999/30/20; 999/31/20", "01.02.2021; 02.02.2021", "№ 999/40/22"])
        f = os.path.join(self.t, "k.xlsx")
        wb.save(f)

        def zapusk(argy):
            if argy[0] == "doc":
                self.assertEqual(argy[argy.index("--id") + 1], "140000001")
                with open(argy[argy.index("--out") + 1], "w", encoding="utf-8") as h:
                    h.write("doc_id\tcause_num\tadjudication_date\tcourt_code\n140000001\t999/10/25\t2026-03-05 00:00:00\t9921\n")
            else:
                t = argy[argy.index("--dir") + 1]
                os.makedirs(t)
                with open(os.path.join(t, "140000001.txt"), "w", encoding="utf-8") as h:
                    h.write(KOL)
        with mock.patch.object(p, "zapusk", zapusk), contextlib.redirect_stdout(io.StringIO()) as o:
            p.main(["--dokument", f, "--tablytsia", f, "--teka", os.path.join(self.t, "d"), "--out", os.path.join(self.t, "o")])
        o = o.getvalue()
        self.assertIn("РОЗБІЖНІСТЬ: 1", o)
        self.assertIn("за шапкою — колегія, у документі — палата", o)
        self.assertIn("№ 999/30/20 (k.xlsx)", o)
        self.assertEqual(p.ne_tsytuvaty(f)[p.ks.kliuch("999/31/20")][0][:2], ("2021-02-02", "№ 999/40/22"))

    def test_bez_posylan_ne_nul(self):
        with self.assertRaises(SystemExit) as e:
            p.main(["--dokument", self.fail_("a.md", "Без посилань, № 999/10/25")])
        self.assertIn("не означає", str(e.exception))

    def test_zbii_ne_nul(self):
        with mock.patch.object(p.subprocess, "run", return_value=mock.Mock(returncode=2, stderr="недоступно", stdout="")), self.assertRaises(SystemExit) as e:
            p.main(["--dokument", self.fail_("a.md", f"[№ 999/10/25]({URL}140000001)"), "--teka", os.path.join(self.t, "d")])
        self.assertIn("не означає", str(e.exception))


if __name__ == "__main__":
    unittest.main()
