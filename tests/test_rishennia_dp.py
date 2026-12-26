"""Офлайн-тести rishennia_dp.py (скіл «proiekt-rishennia-dp»): збирання проєкту на вигаданих висновках.

Автор: В'ячеслав Плескач. З 22.12.2026 (реєстр пропозицій, № 299). ПІБ, суди й номери вигадані, крім типового складу палати.
Очікувані тексти — буквально за правилами скіла, а не за константами скрипта.
"""
import contextlib
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
try:
    import docx
    import rishennia_dp as rd
except ImportError:
    docx = None

HOLOVNE = ["І. ПРОЦЕДУРНІ ПИТАННЯ",
           "Ухвалою від 1 вересня 2026 року № 100/{n}дп/15-26 {rid} Дисциплінарна палата відкрила дисциплінарну справу.",
           "ІІ. ФАКТИЧНІ ОБСТАВИНИ", "У пункті 2 цього Висновку наведено хід розгляду справи № 000/1111/24.",
           "Скаржник посилався на «цього Висновку» як на доказ.", "ІІІ. ОЦІНКА СКАРГИ",
           "Очевидно, що суддя порушив строк."]
RID = {1: "Перша", 2: "Друга", 3: "Третя"}
SKLAD = {"chair": "Перший ЗРАЗКОВИЙ", "members": ["Другий ЗРАЗКОВИЙ", "Третій ЗРАЗКОВИЙ"]}


def vysnovok(shliakh, n=3, poperednia=False):
    d = docx.Document()
    d.add_paragraph("ВИСНОВОК")
    d.add_paragraph("за результатами " + ("попередньої перевірки" if poperednia else "підготовки дисциплінарної справи до розгляду"))
    for t in HOLOVNE:
        if poperednia and t.startswith("Ухвалою"):
            t = "Скарга надійшла 1 вересня 2026 року."
        d.add_paragraph(t.format(n=n, rid=RID[n]) if "{n}" in t else t)
    if poperednia:
        d.add_paragraph("Отже, наявні ознаки проступку. Пропоную відкрити дисциплінарну справу стосовно судді Зразкового З.З.")
    else:
        d.add_paragraph("Пропоную Дисциплінарній палаті:")
        d.add_paragraph("притягнути суддю Зразкового З.З. до дисциплінарної відповідальності.")
    d.add_paragraph("Додатки: на 5 арк.")
    d.add_paragraph("Дисциплінарний інспектор")
    d.add_paragraph("Вищої ради правосуддя")
    d.save(shliakh)


@unittest.skipUnless(docx, "python-docx або lxml не встановлено")
class Osnova(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, n_vysn=3, poperednia=False, **dani):
        vysnovok(self.t / "v.docx", n_vysn, poperednia)
        data = {"kind": "vidkryttia" if poperednia else "prytiahnennia", "title": "Про притягнення судді", "intro": "розглянувши висновок,",
                "operative": ["притягнути суддю Зразкового З.З."]}
        if poperednia:
            data["pidsumok"] = "Розглянувши висновок дисциплінарного інспектора, палата дійшла висновку про наявність підстав."
        data.update(dani)
        (self.t / "d.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return self.pusk("build", "--in", self.t / "v.docx", "--data", self.t / "d.json", "--out", self.t / "r.docx")

    def pusk(self, *args):
        buf, stari = io.StringIO(), sys.argv
        sys.argv = ["rishennia_dp.py", *map(str, args)]
        try:
            with contextlib.redirect_stdout(buf):
                rd.main()
            kod = 0
        except SystemExit as e:
            kod = e.code
        finally:
            sys.argv = stari
        return kod, buf.getvalue()

    def tekst(self, mode="accept"):
        return [rd.view(p, mode).strip() for p in rd.Pkg(str(self.t / "r.docx")).paras()]


class TestFormuly(unittest.TestCase):
    """24.12.2026 (повний аудит 23.12.2026, № 16): текст, який скрипт вставляє сам, не має порушувати зводу редагування."""
    @unittest.skipIf(docx is None, "немає python-docx")
    def test_perevirka(self):
        self.assertEqual(rd.PEREVIRKA, "Перевірку та дослідження наведених обставин здійснюватиме дисциплінарний інспектор під час підготовки "
                                       "дисциплінарної справи до розгляду.")
        korin = pathlib.Path(rd.__file__).resolve().parent
        with tempfile.TemporaryDirectory() as t:
            f = pathlib.Path(t) / "f.txt"
            f.write_text("\n\n".join([rd.PEREVIRKA, *rd.KERUIUCHYS.values(), *rd.APPEALS.values()]), encoding="utf-8")
            subprocess.run([sys.executable, "-I", str(korin / "vrp_lint.py"), str(f), "--out", t + "/l.md", "--json", t + "/l.json"], check=True, stdout=subprocess.DEVNULL)
            hits = json.loads(pathlib.Path(t, "l.json").read_text(encoding="utf-8"))["hits"]
        self.assertEqual([h["id"] for h in hits], [])


class TestTretiaPalata(Osnova):
    def test_rishennia(self):
        kod, zvit = self.build()
        self.assertEqual(kod, 0, zvit)
        t = self.tekst()
        s = "\n".join(t)
        for x in ("ТРЕТЯ ДИСЦИПЛІНАРНА ПАЛАТА", "ІІІ. ВИСНОВКИ ТРЕТЬОЇ ДИСЦИПЛІНАРНОЇ ПАЛАТИ ВИЩОЇ РАДИ ПРАВОСУДДЯ", "встановила:", "вирішила:",
                  "Рішення Третьої Дисциплінарної палати Вищої ради правосуддя може бути оскаржене в порядку і в строки, встановлені "
                  "статтею 51 Закону України «Про Вищу раду правосуддя».", "Члени Третьої Дисциплінарної палати", "Олександр САСЕВИЧ"):
            self.assertIn(x, s)
        self.assertIn("/3дп/15-", s)
        self.assertTrue(any(x.startswith("Керуючись викладеним") and x.endswith("Третя Дисциплінарна палата Вищої ради правосуддя") for x in t))
        self.assertIn("підставлено типовий склад", zvit)
        self.assertFalse(any(x.startswith(("Пропоную", "Додатки:", "Дисциплінарний інспектор")) for x in t))
        self.assertNotIn("{{", s)

    def test_samoposylannia(self):
        self.build()
        t = self.tekst()
        self.assertIn("У пункті 2 цього рішення наведено хід розгляду справи № 000/1111/24.", t)
        self.assertIn("Скаржник посилався на «цього Висновку» як на доказ.", t)     # у цитаті — без змін

    def test_pravky_vidnovliuiutsia(self):
        """«Відхилити все» повертає текст висновку; правки — від імені власника."""
        kod, zvit = self.build(edits=[{"p": 8, "old": "Очевидно, що", "new": "Палата вважає, що"}])
        self.assertEqual(kod, 0, zvit)
        self.assertIn("Палата вважає, що суддя порушив строк.", self.tekst())
        r = self.tekst("reject")
        for x in ("Очевидно, що суддя порушив строк.", "У пункті 2 цього Висновку наведено хід розгляду справи № 000/1111/24.",
                  "Пропоную Дисциплінарній палаті:"):
            self.assertIn(x, r)
        with zipfile.ZipFile(self.t / "r.docx") as z:
            self.assertEqual(set(rd.re.findall(r'w:author="([^"]*)"', z.read("word/document.xml").decode())), {"В'ячеслав Плескач"})

    def test_nezastosovana_pravka(self):
        kod, zvit = self.build(edits=[{"p": 8, "old": "немає такого", "new": "x"}])
        self.assertEqual(kod, 2)
        self.assertIn("ПОМИЛКИ", zvit)

    def test_nepravylni_dani(self):
        for d in ({"title": ""}, {"operative": []}, {"palata": 4}, {"palata": True}, {"edits": [{"old": "a"}]}, {"composition": "Сасевич"}):
            kod, _ = self.build(**d)
            self.assertIn("Помилки в data.json", str(kod), d)

    def test_porozhnii_sklad(self):
        """Зовнішній аудит 26.12.2026, № 7: порожні імена давали документ без складу палати."""
        for s in ({}, [], "", {"chair": "", "members": ["Другий ЗРАЗКОВИЙ"]}, {"chair": " ", "members": ["Другий ЗРАЗКОВИЙ"]},
                  {"chair": "Перший ЗРАЗКОВИЙ", "members": []}, {"chair": "Перший ЗРАЗКОВИЙ", "members": ["Другий ЗРАЗКОВИЙ", "\u00a0"]}):
            with self.subTest(s=s):
                kod, _ = self.build(composition=s)
                self.assertIn("composition", str(kod))
                self.assertFalse((self.t / "r.docx").exists())
        kod, zvit = self.build()                              # поля немає — типовий склад і попередження, як і раніше
        self.assertEqual(kod, 0, zvit)
        self.assertIn("підставлено типовий склад", zvit)

    def test_nevydymi_symvoly_povtor_i_null(self):
        """Зовнішній аудит, другий раунд, № 7: U+200B замість імені, головуючий серед членів, явний null."""
        g, ch = "Перший ЗРАЗКОВИЙ", "Другий ЗРАЗКОВИЙ"
        for s, slovo in ((None, "composition"), ({"chair": g, "members": ["\u200b"]}, "непорожні"), ({"chair": "\ufeff", "members": [ch]}, "непорожні"),
                         ({"chair": g, "members": [ch, g]}, "двічі"), ({"chair": g, "members": [ch, "другий  Зразковий\u200b"]}, "двічі")):
            with self.subTest(s=s):
                kod, _ = self.build(composition=s)
                self.assertIn(slovo, str(kod))
                self.assertFalse((self.t / "r.docx").exists())

    def test_ukhvala_pro_vidkryttia(self):
        kod, zvit = self.build(poperednia=True)
        self.assertEqual(kod, 0, zvit)
        s = "\n".join(self.tekst())
        for x in ("УХВАЛА", "ухвалила:", "Ухвала оскарженню не підлягає.", "Розглянувши висновок", "Третя Дисциплінарна палата Вищої ради правосуддя"):
            self.assertIn(x, s)
        self.assertNotIn("Пропоную відкрити", s)


class TestInshaPalata(Osnova):
    def test_usi_mistsia(self):
        """До 1.10 бланк, підписи, розділ III, номер і оскарження завжди називали Третю палату."""
        for poperednia in (False, True):
            for n, (velyki, rodovyi) in {1: ("ПЕРША", "Першої"), 2: ("ДРУГА", "Другої")}.items():
                with self.subTest(n=n, poperednia=poperednia):
                    kod, zvit = self.build(n, poperednia, palata=n, composition=SKLAD)
                    self.assertEqual(kod, 0, zvit)
                    s = "\n".join(self.tekst())
                    self.assertNotRegex(s, r"(?i)трет\w+\s+дисциплінарн")
                    self.assertNotIn("/3дп/", s)
                    for x in (f"{velyki} ДИСЦИПЛІНАРНА ПАЛАТА", f"/{n}дп/15-", f"Члени {rodovyi} Дисциплінарної палати", "Перший ЗРАЗКОВИЙ",
                              f"ІІІ. ВИСНОВКИ {rodovyi.upper()} ДИСЦИПЛІНАРНОЇ ПАЛАТИ ВИЩОЇ РАДИ ПРАВОСУДДЯ",
                              f"{velyki.capitalize()} Дисциплінарна палата Вищої ради правосуддя"):
                        self.assertIn(x, s)
                    if not poperednia:
                        self.assertIn(f"Рішення {rodovyi} Дисциплінарної палати Вищої ради правосуддя може бути оскаржене", s)
                    self.assertNotIn("УВАГА: поле", zvit)

    def test_sklad_oboviazkovyi(self):
        kod, _ = self.build(2, palata=2)
        self.assertIn("composition", str(kod))
        self.assertFalse((self.t / "r.docx").exists())

    def test_poperedzhennia(self):
        self.assertIn("справу відкрила палата 2", self.build(2)[1])                               # palata забули
        self.assertNotIn("справу відкрила палата", self.build(2, palata=2, composition=SKLAD)[1])
        zvit = self.build(2, palata=2, composition=SKLAD, intro="Третя Дисциплінарна палата Вищої ради правосуддя у складі,")[1]
        self.assertIn('поле "intro" називає палату 3', zvit)

    def test_khto_vidkryv(self):
        """Формула справжніх висновків — без номера ухвали: «… палата … відкрила дисциплінарну справу стосовно судді …»."""
        for t, chekaty in (("11 листопада 2026 року Друга Дисциплінарна палата Вищої ради правосуддя відкрила дисциплінарну справу "
                            "стосовно судді Зразкової М.С.", {2}),
                           ("Ухвалою № 12/1дп/15-26 відкрито дисциплінарну справу.", {1}),
                           ("Третя Дисциплінарна палата зазначала про це в рішенні № 5/3дп/15-25.", set()),
                           ("Підстав для відмови у відкритті дисциплінарної справи немає.", set())):
            self.assertEqual(rd.palata_vidkryttia([t])[0], chekaty, t)

    def test_vidminky(self):
        for bulo, n, stalo in (("Третьою Дисциплінарною палатою", 2, "Другою Дисциплінарною палатою"),
                               ("у Третій Дисциплінарній палаті", 1, "у Першій Дисциплінарній палаті"),
                               ("Третю Дисциплінарну палату", 2, "Другу Дисциплінарну палату"),
                               ("Друга Дисциплінарна палата", 3, "Третя Дисциплінарна палата"),
                               ("ПЕРШОЇ ДИСЦИПЛІНАРНОЇ ПАЛАТИ", 3, "ТРЕТЬОЇ ДИСЦИПЛІНАРНОЇ ПАЛАТИ"),
                               ("частини третьої статті 106", 1, "частини третьої статті 106")):
            self.assertEqual(rd.nazva_palaty(bulo, n), stalo)


class TestExtract(Osnova):
    def test_palata_i_typ(self):
        vysnovok(self.t / "v.docx", 2)
        kod, _ = self.pusk("extract", "--in", self.t / "v.docx", "--out", self.t / "v.md")
        md = (self.t / "v.md").read_text(encoding="utf-8")
        self.assertEqual(kod, 0)
        self.assertIn("справу відкрила — 2", md)
        self.assertIn("проєкт РІШЕННЯ", md)


if __name__ == "__main__":
    unittest.main()
