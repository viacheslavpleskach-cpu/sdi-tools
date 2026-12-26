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
                  f"у справах {A}, {B} від {D}"):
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

    def test_dvi_daty_odniiei_spravy_bez_pozytsii(self):
        """1.4.0: «№ А від D (див. також № А і № Б від D2)» — у справі А два акти; котрого посилання, без його місця не видно."""
        s, p_ = self.u(f"{self.A} від {self.D} (див. також {self.A} і {self.B} від {self.D2})")
        self.assertEqual(s, "увага")
        self.assertIn("кількох актів цієї справи", p_)

    def test_odna_sprava(self):
        k = f"Рішення від 01.02.2025 скасовано постановою від {self.D} у справі {self.A}"
        self.assertEqual(self.u(k)[0], "увага")              # 1.6.0: два акти справи, а місця посилання не видно
        self.assertEqual(p.zvirka(dict(doc_id="140000001", napys="тут", kontekst=k + " (тут)", pered=k + " (", pislia=")", de=""), riadok(), KOL, {})["stan"], "збіг")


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


class TestKilkaAktivSpravy(unittest.TestCase):
    """1.4.0 (зовнішній аудит, третій раунд, № 1): два акти однієї справи з переставленими адресами — не «збіг» у жодній розкладці."""
    A, B = "123456781", "123456782"                          # рішення від 01.01.2026 і ухвала від 02.01.2026 у справі № 123/1/26
    R, U = "https://reyestr.court.gov.ua/Review/123456781", "https://reyestr.court.gov.ua/Review/123456782"

    def zvir(self, rows):
        out = []
        for x in rows:
            r = riadok(i=x["doc_id"], sprava="123/1/26", data="2026-01-01" if x["doc_id"] == self.A else "2026-01-02", sud="2601")
            o = p.zvirka(x, r, "РІШЕННЯ", {})
            out.append((o["stan"], o["prymitka"]))
        return out

    def docx(self, abzatsy, chast="document", tablytsia=False):
        W, R = p.W[1:-1], p.R[1:-1]
        adresy = {"r1": self.R, "r2": self.U}
        bez = lambda s: f'<w:r><w:t xml:space="preserve">{s}</w:t></w:r>'
        def ab(shm):
            return "<w:p>" + "".join(bez(s) if isinstance(s, str) else f'<w:hyperlink r:id="{s[1]}">{bez(s[0])}</w:hyperlink>' for s in shm) + "</w:p>"
        tilo = "".join(map(ab, abzatsy))
        if tablytsia:
            tilo = "<w:tbl><w:tr>" + "".join(f"<w:tc>{ab(c)}</w:tc>" for c in abzatsy) + "</w:tr></w:tbl>"
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "a.docx")
            with zipfile.ZipFile(f, "w") as z:
                for c in {"document", chast}:
                    z.writestr(f"word/{c}.xml", f'<w:document xmlns:w="{W}" xmlns:r="{R}"><w:body>{tilo if c == chast else ""}</w:body></w:document>')
                z.writestr(f"word/_rels/{chast}.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                           + "".join(f'<Relationship Id="{i}" Target="{a}" TargetMode="External" Type="x"/>' for i, a in adresy.items()) + "</Relationships>")
            return p.z_docx(f)[0]

    ROZKLADKY = (                                            # X — адреса рішення, Y — адреса ухвали; порядок правильний
        ("Рішення у справі № 123/1/26 від 01.01.2026 (", ("тут", "X"), "). Ухвала у справі № 123/1/26 від 02.01.2026 (", ("тут", "Y"), ")."),
        ("Рішення від 01.01.2026 у справі № 123/1/26 (", ("тут", "X"), "). Ухвала від 02.01.2026 у справі № 123/1/26 (", ("тут", "Y"), ")."),
        ("У справі № 123/1/26: рішення від 01.01.2026 (", ("тут", "X"), "), ухвала від 02.01.2026 (", ("тут", "Y"), ")."),
        ("У справі № 123/1/26 рішення від 01.01.2026 (", ("тут", "X"), "), залишене без змін постановою апеляційного суду від 02.01.2026 (", ("тут", "Y"), ")."),
        ("У справі № 123/1/26 ", ("рішення", "X"), " від 01.01.2026 і ", ("ухвала", "Y"), " від 02.01.2026."),
        ("У справі № 123/1/26 ", ("рішення від 01.01.2026", "X"), ", ", ("ухвала від 02.01.2026", "Y")),
    )

    def pidstavyty(self, r, x, y):
        return [s if isinstance(s, str) else (s[0], {"X": x, "Y": y}[s[1]]) for s in r]

    def test_word_i_vynosky(self):
        for r in self.ROZKLADKY:
            for chast in ("document", "footnotes", "endnotes"):
                with self.subTest(r[0], chast=chast):
                    self.assertEqual([s for s, _ in self.zvir(self.docx([self.pidstavyty(r, "r1", "r2")], chast))], ["збіг"] * 2)
                    for s, pr in self.zvir(self.docx([self.pidstavyty(r, "r2", "r1")], chast)):
                        self.assertIn(s, ("увага", "РОЗБІЖНІСТЬ"), pr)

    def test_markdown_i_html(self):
        for r in self.ROZKLADKY:
            for rozsh, vyd in ((".md", "[{}]({})"), (".html", '<a href="{1}">{0}</a>')):
                for x, y, dobre in ((self.R, self.U, True), (self.U, self.R, False)):
                    s = "".join(q if isinstance(q, str) else vyd.format(*q) for q in self.pidstavyty(r, x, y))
                    with self.subTest(r[0], rozsh=rozsh, dobre=dobre), tempfile.TemporaryDirectory() as d:
                        f = os.path.join(d, "a" + rozsh)
                        with open(f, "w", encoding="utf-8") as h:
                            h.write(f"<p>{s}</p>" if rozsh == ".html" else s)
                        for st, pr in self.zvir(p.z_tekstu(f)[0]):
                            self.assertEqual(st == "збіг", dobre, pr)

    def test_tablytsia_word(self):
        for x, y, dobre in (("r1", "r2", True), ("r2", "r1", False)):
            k = [["№ 123/1/26"], ["рішення від 01.01.2026 (", ("тут", x), ")"], ["ухвала від 02.01.2026 (", ("тут", y), ")"]]
            for s, pr in self.zvir(self.docx(k, tablytsia=True)):
                self.assertEqual(s == "збіг", dobre, pr)
        k = [["№ 123/1/26"], ["рішення від 01.01.2026, ухвала від 02.01.2026"], [("тут", "r1")]]     # посилання в окремій клітинці — не видно
        s, pr = self.zvir(self.docx(k, tablytsia=True))[0]
        self.assertEqual(s, "увага")
        self.assertIn("не видно, котрого рішення", pr)

    def test_excel(self):
        import openpyxl

        def rows(*v, hiper=()):
            wb = openpyxl.Workbook()
            wb.active.append(list(v))
            for i, a in hiper:
                wb.active.cell(1, i).hyperlink = a
            with tempfile.TemporaryDirectory() as d:
                f = os.path.join(d, "a.xlsx")
                wb.save(f)
                return p.z_xlsx(f)[0]
        for x, y, dobre in ((self.R, self.U, True), (self.U, self.R, False)):
            for s, pr in self.zvir(rows("№ 123/1/26", "рішення від 01.01.2026", "ухвала від 02.01.2026", hiper=((2, x), (3, y)))):
                self.assertEqual(s == "збіг", dobre, pr)
            s, pr = self.zvir(rows("№ 123/1/26", "01.01.2026", x, "Ухвалою від 02.01.2026 виправлено описку"))[0]      # дата — в окремій клітинці
            self.assertEqual(s == "збіг", dobre, pr)

    def test_bez_pozytsii(self):
        k = "Рішення у справі № 123/1/26 від 01.01.2026. Ухвала у справі № 123/1/26 від 02.01.2026."
        for i in (self.A, self.B):
            s, pr = self.zvir([dict(doc_id=i, napys="тут", kontekst=k, de="текст")])[0]
            self.assertEqual(s, "увага")
            self.assertIn("не видно, котрого рішення", pr)

    def test_chuzhi_daty(self):
        """1.5.0: дата постанови КМУ, відступленої постанови чи «станом на» — не другий акт цієї справи."""
        for k in ("Діє постанова № 1046 від 02.01.2026 | {} | 01.01.2026 | ", "Дата постанови, від якої відступлено, – 02.01.2026 | {} | 01.01.2026 | ",
                  "Довідка на 02.01.2026: чи видавати | {} від 01.01.2026 | 02.01.2026 | "):
            k = k.format("123/1/26")
            with self.subTest(k):
                self.assertEqual({d for d, v in p.daty_spravy(k, p.kliuch_porivniannia("123/1/26"))[0] if v}, {"2026-01-01"})
                self.assertEqual(self.zvir([dict(doc_id=self.A, napys="", kontekst=k, de="")]), [("збіг", "")])
                s, pr = self.zvir([dict(doc_id=self.B, napys="", kontekst=k, de="")])[0]      # акт від 02.01.2026: чужа дата «збігу» не дає
                self.assertEqual(s, "увага", pr)
        for k in ("Ухвала № 15 від 02.01.2026 у справі № 123/1/26, рішення від 01.01.2026", "№ 123/1/26 | рішення від 01.01.2026 | ухвала від 02.01.2026"):
            self.assertEqual({d for d, v in p.daty_spravy(k, p.kliuch_porivniannia("123/1/26"))[0] if v}, {"2026-01-01", "2026-01-02"}, k)

    def test_data_zaiavy(self):
        """«Ухвалою … розглянуто заяву від …» — дата заяви, а не ухвали."""
        for k in ("Ухвалою у справі № 123/1/26 розглянуто заяву від 02.01.2026 (", "Рішенням у справі № 123/1/26 задоволено позов від 02.01.2026 ("):
            s, pr = self.zvir(self.docx([[k, ("тут", "r2"), ")."]]))[0]
            self.assertEqual(s, "увага", k)
            self.assertIn("не видно, що це дата рішення", pr)
        for k in ("Ухвалою про відмову в задоволенні заяви у справі № 123/1/26 від 02.01.2026 (", "За заявою сторони постановлено ухвалу від 02.01.2026 у справі № 123/1/26 ("):
            self.assertEqual(self.zvir(self.docx([[k, ("тут", "r2"), ")."]]))[0], ("збіг", ""), k)


class TestChyiaData(unittest.TestCase):
    """1.6.0 (зовнішній аудит, четвертий раунд): дата перед номером справи — заяви чи ухвали; посилання без власної дати."""
    N, A, R, U = "№ 123/1/26", TestKilkaAktivSpravy.A, TestKilkaAktivSpravy.R, TestKilkaAktivSpravy.U
    zvir, docx = TestKilkaAktivSpravy.zvir, TestKilkaAktivSpravy.docx

    def stany(self, *shm, chast="document", tablytsia=False):
        k = [shm] if not tablytsia else list(shm)
        k = [[s if isinstance(s, str) else (s[0], {"X": "r1", "Y": "r2"}[s[1]]) for s in a] for a in k]
        return self.zvir(self.docx(k, chast, tablytsia))

    def test_data_zaiavy_pered_nomerom(self):
        for n in ("заяву", "скаргу", "клопотання", "податкове повідомлення-рішення", "рішення ГУ ПФУ", "рішення податкового органу", "постанову державного виконавця",
                  "рішення Конституційного Суду України"):
            for poch in ("Ухвалою", "Ухвалою від 01.01.2026"):
                k = f"{poch} розглянуто {n} від 02.01.2026 у справі {self.N} ("
                with self.subTest(k):
                    s, pr = self.stany(k, ("тут", "Y"), ").")[0]
                    self.assertEqual(s, "увага", pr)
            self.assertEqual(self.stany(k, ("тут", "X"), ").")[0], ("збіг", ""), n)       # дата самої ухвали не губиться
        s, pr = self.stany(f"Заява у справі {self.N} від 02.01.2026 (", ("тут", "Y"), ").")[0]
        self.assertEqual(s, "увага", pr)
        self.assertEqual(self.stany(f"Ухвала про відмову в задоволенні заяви у справі {self.N} від 02.01.2026 (", ("тут", "Y"), ").")[0], ("збіг", ""))

    def test_insha_sprava(self):
        """Дата ухвали з того самого речення — цієї справи; дата після іншого номера, зокрема старого формату, — ні."""
        k = f"№ 456/2/26 від 05.05.2026, ухвалою від 01.01.2026 розглянуто заяву від 02.01.2026 у справі {self.N} ("
        self.assertEqual(self.stany(k, ("тут", "X"), ").")[0], ("збіг", ""))
        for k in (f"у постановах від 01.01.2026 у справі № 6-58цс11, від 02.01.2026 у справі {self.N}", f"постанова від 01.01.2026 у справі № 456/2/26, постанова від 02.01.2026 у справі {self.N}"):
            self.assertEqual(p.daty_spravy(k, p.kliuch_porivniannia("123/1/26")), ([("2026-01-02", 2)], True), k)

    def test_spilnyi_nomer(self):
        k = "Рішення від 01.01.2026 (", ") і ухвала від 02.01.2026 (", f") у справі {self.N}."
        self.assertEqual(self.stany(k[0], ("тут", "X"), k[1], ("тут", "Y"), k[2]), [("збіг", "")] * 2)
        self.assertEqual([s for s, _ in self.stany(k[0], ("тут", "Y"), k[1], ("тут", "X"), k[2])], ["увага"] * 2)

    def test_lystopad(self):
        k = f"у постановах Верховного Суду від 7 листопада 2025 року у справі № 456/2/26 та від 2 січня 2026 року у справі {self.N}"
        self.assertEqual(p.daty_spravy(k, p.kliuch_porivniannia("123/1/26"))[0], [("2026-01-02", 2)])

    def test_bez_vlasnoi_daty(self):
        N, R = self.N, f"Рішення у справі {self.N} від 01.01.2026 ("
        for chast in ("document", "footnotes"):
            for druhe in (f"). Ухвала у справі {N} (", "), ухвала (", f"). Ухвала у справі {N}, якою розглянуто заяву від 02.01.2026 ("):      # інший вид акта без дати
                with self.subTest(druhe, chast=chast):
                    a, b = self.stany(R, ("тут", "X"), druhe, ("тут", "X"), ").", chast=chast)
                    self.assertEqual(a, ("збіг", ""))
                    self.assertEqual(b[0], "увага")
                    self.assertIn("без дати", b[1])
                    self.assertEqual(self.stany(R, ("тут", "X"), druhe, ("тут", "Y"), ").", chast=chast)[1][0], "увага")      # правильна адреса: дати в тексті немає
        a, b = self.stany(f"Ухвала у справі {N} (", ("тут", "X"), "). " + R, ("тут", "X"), ").")      # посилання без дати — перше
        self.assertEqual((a[0], b), ("увага", ("збіг", "")))
        a, b = self.stany(R, ("тут", "X"), f"). Рішення у справі {N} (", ("тут", "X"), ").")          # той самий вид акта: лише примітка
        self.assertEqual((a, b[0]), (("збіг", ""), "збіг"))
        self.assertIn("дату не названо", b[1])
        rr = self.stany([f"{N}"], ["рішення від 01.01.2026 (", ("тут", "X"), ")"], ["ухвала (", ("тут", "X"), ")"], tablytsia=True)
        self.assertEqual([s for s, _ in rr], ["збіг", "увага"])

    def test_pravomirne_povtorennia(self):
        R = f"Рішення у справі {self.N} від 01.01.2026 ("
        for druhe in ("). У цьому рішенні суд виснував (", "; див. також ", "). Суд у зазначеному рішенні вказав (", "). Там само ("):
            with self.subTest(druhe):
                self.assertEqual(self.stany(R, ("тут", "X"), druhe, ("тут", "X"), ")."), [("збіг", "")] * 2)
        self.assertEqual(self.stany(f"Ухвала у справі {self.N} (", ("тут", "X"), "), 01.01.2026.")[0], ("збіг", ""))


class TestOrhanyINomerPosylannia(unittest.TestCase):
    """1.7.0 (зовнішній аудит, п'ятий раунд): рішення органу — за формою слів, а не за переліком; дата перед номером, який сам є посиланням."""
    N, A, R, U = "№ 123/1/26", TestKilkaAktivSpravy.A, TestKilkaAktivSpravy.R, TestKilkaAktivSpravy.U
    zvir, docx, stany = TestKilkaAktivSpravy.zvir, TestKilkaAktivSpravy.docx, TestChyiaData.stany

    def md(self, *shm, rozsh=".md"):
        vyd = "[{}]({})" if rozsh == ".md" else '<a href="{1}">{0}</a>'
        s = "".join(q if isinstance(q, str) else vyd.format(q[0], {"X": self.R, "Y": self.U}[q[1]]) for q in shm)
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "a" + rozsh)
            with open(f, "w", encoding="utf-8") as h:
                h.write(f"<p>{s}</p>" if rozsh == ".html" else s)
            return self.zvir(p.z_tekstu(f)[0])

    def test_orhany(self):
        for orhan in ("ВРП", "Вищої ради правосуддя", "Другої Дисциплінарної палати Вищої ради правосуддя", "Третьої Дисциплінарної палати ВРП", "ВККС України", "ВККСУ",
                      "Вищої кваліфікаційної комісії суддів України", "Ради суддів України", "Державної судової адміністрації України", "НКРЗІ", "Київської міської ради",
                      "приватного нотаріуса", "тендерного комітету", "військово-лікарської комісії", "Правління Пенсійного фонду України", "ДПІ у Печерському районі"):
            k = f"Постановою Верховного Суду від 02.01.2026 скасовано рішення {orhan} від 01.01.2026 у справі {self.N} ("
            with self.subTest(orhan):
                self.assertEqual(self.stany(k, ("тут", "Y"), ").")[0], ("збіг", ""))
                self.assertEqual(self.stany(k, ("тут", "X"), ").")[0][0], "увага")

    def test_sudovi(self):
        """Орган — лише сторона спору або суд названо незвично: дата лишається судовою."""
        for k in ("Рішення суду за позовом до ВРП від", "Рішення за позовом судді до Вищої ради правосуддя у справі про звільнення; постанова від", "Рішення від",
                  "Постанова Великої Палати Верховного Суду від", "Рішення суду першої інстанції від", "Постанова колегії суддів від", "Рішення КОАС від", "Постанова Шостого ААС від",
                  "Рішення Окружного адміністративного міста Києва від", "Ухвала слідчого судді від", "Ухвала про відмову від", "Рішення, залишене без змін, від"):
            with self.subTest(k):
                self.assertEqual(self.stany(f"{k} 01.01.2026 у справі {self.N} (", ("тут", "X"), ").")[0], ("збіг", ""))

    def test_ukaz(self):
        k = f"Ухвалою від 01.01.2026 у справі {self.N} відкрито провадження за позовом до Президента України про скасування Указу від 02.01.2026 ("
        self.assertEqual(self.stany(k, ("тут", "X"), ").")[0], ("збіг", ""))
        self.assertEqual(self.stany(k, ("тут", "Y"), ").")[0][0], "увага")

    def test_nomer_yak_posylannia(self):
        for k in ("Ухвала від 01.01.2026 у справі ", "Ухвалою від 01.01.2026 розглянуто заяву від 02.01.2026 у справі ", "01.01.2026, "):
            for zapusk in (self.stany, self.md, lambda *a: self.md(*a, rozsh=".html"), lambda *a: self.stany(*a, chast="footnotes")):
                with self.subTest(k):
                    self.assertEqual(zapusk(k, (self.N, "X"), ".")[0], ("збіг", ""))
                    s, pr = zapusk(k, (self.N, "Y"), ".")[0]
                    self.assertEqual(s, "увага")
                    self.assertIn("01.01.2026 (перед посиланням)", pr)

    def test_nomer_yak_posylannia_ne_ta_data(self):
        """Дата заяви, періоду, іншого акта чи попереднього посилання не приписується номерові."""
        N = self.N
        for k in ("Заява від 02.01.2026 у справі ", "Рішення ВРП від 02.01.2026 у справі ", "Нараховано (з 02.01.2026) і "):
            with self.subTest(k):
                self.assertEqual(self.stany(k, (N, "X"), ".")[0], ("збіг", "дату не названо"))
        self.assertEqual(self.stany("Рішення від 02.01.2026 скасовано ", (f"постановою у справі {N}", "X"), ".")[0], ("збіг", "дату не названо"))
        a, b = self.stany("", (N, "X"), " від 01.01.2026, ", (N, "Y"), ".")
        self.assertEqual((a, b), (("збіг", ""), ("збіг", "дату не названо")))

    def test_dvi_daty_navkolo(self):
        k = ("Ухвала від 01.01.2026 у справі ", (self.N, "X"), " від 02.01.2026.")
        s, pr = self.stany(*k)[0]
        self.assertEqual(s, "увага")
        self.assertIn("01.01.2026 (перед посиланням) і 02.01.2026 (одразу після посилання)", pr)

    def test_riadok_tablytsi(self):
        for dest, ochik in (("X", "збіг"), ("Y", "увага")):
            s, pr = self.stany(["Ухвала"], ["01.01.2026"], [(self.N, dest)], tablytsia=True)[0]
            self.assertEqual((s, "дату не названо" in pr), (ochik, False), pr)
        s, pr = self.stany(["№ 456/2/26"], ["01.01.2026"], [(self.N, "Y")], tablytsia=True)[0]      # у рядку інша справа: чия дата — не видно
        self.assertEqual((s, pr), ("збіг", "дату не названо"))
        s, pr = self.stany(["01.01.2026"], [(self.N, "Y"), " від 02.01.2026"], tablytsia=True)[0]      # дата біля посилання важить більше
        self.assertEqual((s, pr), ("збіг", ""))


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
            elif argy[0] == "meta":                          # 1.8.0: усі акти справ, на які посилається документ
                with open(argy[argy.index("--case-file") + 1], encoding="utf-8") as h:
                    self.assertEqual(h.read(), "999/10/25")
                with open(argy[argy.index("--out") + 1], "w", encoding="utf-8") as h:
                    h.write("doc_id\tcause_num\tadjudication_date\tcourt_code\tjudgment_code\n140000001\t999/10/25\t2026-03-05 00:00:00\t9921\t2\n")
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
