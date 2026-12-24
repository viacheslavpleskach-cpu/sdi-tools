"""Офлайн-тести скриптів висновків: build_vysnovok.py, build_vysnovok_skarga.py, vysnovok_lint.py, kartka.py.

Автор: В'ячеслав Плескач. З 22.12.2026 (реєстр пропозицій, № 311). ПІБ, суди й номери вигадані.
"""
import contextlib
import datetime as dt
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

KORIN = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KORIN))
import kartka  # noqa: E402

try:
    import docx
    import vysnovok_lint as vl
    import build_vysnovok as bv
    import build_vysnovok_skarga as bs
except ImportError:
    docx = None

AVTOR = "В'ячеслав Плескач"
GAP = "[ПОТРЕБУЄ ДОЗАПОВНЕННЯ: дата запиту]"

SKARGA = """T за результатами опрацювання скарги на рішення Першої Дисциплінарної палати Вищої ради правосуддя від 7 жовтня 2026 року № 1/1дп/15-26
# І. ПРОЦЕДУРНІ ПИТАННЯ
P 7 жовтня 2026 року до Вищої ради правосуддя надійшла скарга судді Зразка З.З. (вх. № 1/0/6-26).
P Відповідь надійшла [ПОТРЕБУЄ ДОЗАПОВНЕННЯ: дата]. [[Звірити об'єднання справ]]
# ІІІ. СТИСЛИЙ ЗМІСТ РІШЕННЯ ПЕРШОЇ ДИСЦИПЛІНАРНОЇ ПАЛАТИ ВИЩОЇ РАДИ ПРАВОСУДДЯ І СКАРГИ СУДДІ НА НЬОГО
## Стислий зміст рішення
### Щодо строків розгляду
P Дисциплінарна палата встановила:
- перше;
- друге.
# ІV. ОЦІНКА СКАРГИ НА РІШЕННЯ ПЕРШОЇ ДИСЦИПЛІНАРНОЇ ПАЛАТИ ВИЩОЇ РАДИ ПРАВОСУДДЯ
P
"""
REK = """P Статтею 131 Конституції України визначено, що в Україні діє Вища рада правосуддя.
## Щодо порядку розгляду справи
P Суддя стверджує інше. [[ВАРІАНТ: змінити рішення [ПОТРЕБУЄ ДОЗАПОВНЕННЯ: пункт]]]
## Оцінка інших доводів у скарзі судді Зразка З.З.
P Довід не спростовує висновків.
## Висновки
P Пропоную залишити рішення без змін.
"""
POPEREDNIA = """@дата: 22 грудня 2026
@скаржник: Зразок Зразко Зразкович
@скарга: З-1/0/7-26 від 01.12.2026
@суддя: Приклад Приклада Прикладівна - Зразковий районний суд
@пропозиція: Відмовити у відкритті дисциплінарної справи за скаргою Зразка З.З. № З-1/0/7-26 від 1 грудня 2026 року стосовно судді Зразкового районного суду Приклад П.П., оскільки суть скарги зводиться лише до незгоди із судовим рішенням (пункт 4 частини першої статті 45 Закону України «Про Вищу раду правосуддя»).

# І. Процедурні питання

22.12.2026 дисциплінарний інспектор надіслав такі запити:
- перший, %s;
- другий.

# ІІ. Стислий зміст дисциплінарної скарги і встановлені факти

В ухвалі вказано:
> «Перший абзац цитати
> ….
> останній абзац».

Скаржник зазначив, що не згоден з ухвалою у справі № 000/12345/26.

# ІІІ. Оцінка скарги

## Загальні принципи

Перший принцип[^https://example.org/a].

З наявних матеріалів можна зробити висновок, що скарга зводиться до незгоди із судовим рішенням (ухвалою від 02.11.2026 у справі № 000/12345/26) та не розкриває змісту дисциплінарного проступку судді в розумінні статті 106 Закону України «Про судоустрій і статус суддів», що є підставою для відмови у відкритті дисциплінарної справи.
""" % GAP


PROPOZYTSIIA = POPEREDNIA.split("@пропозиція: ")[1].split("\n")[0]
FORMULA = next(r for r in POPEREDNIA.split("\n") if r.startswith("З наявних матеріалів"))
POVERNENNIA = ("Дисциплінарну скаргу Зразка З.З. № З-1/0/7-26 від 1 грудня 2026 року стосовно судді Зразкового районного суду Приклад П.П. залишити "
               "без розгляду та повернути, оскільки відсутні відомості про ознаки дисциплінарного проступку (пункт 2 частини першої статті 44 "
               "Закону України «Про Вищу раду правосуддя»).")


def zhovte(d):
    return [r.text for p in d.paragraphs for r in p.runs if r.font.highlight_color is not None]


def vydy(znakhidky):
    return sorted({f["вид"] for f in znakhidky})


class Tymchasova(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.t = pathlib.Path(self._t.name)


@unittest.skipIf(docx is None, "потрібен python-docx")
class TestSkarga(Tymchasova):
    def zibraty(self, tekst, rezhym, date=None):
        (self.t / "z.txt").write_text(tekst, encoding="utf-8")
        out = self.t / "r.docx"
        with contextlib.redirect_stdout(io.StringIO()):
            bs.build(str(KORIN / "Шаблон_висновку_скарга.docx"), str(self.t / "z.txt"), str(out), rezhym, date)
        return docx.Document(str(out)), str(out)

    def check(self, tekst):
        (self.t / "c.txt").write_text(tekst, encoding="utf-8")
        b = io.StringIO()
        with contextlib.redirect_stdout(b):
            kod = bs.check(str(self.t / "c.txt"))
        return kod, b.getvalue()

    def test_full(self):
        d, f = self.zibraty(SKARGA, "full", "22 грудня 2026")
        t = "\n".join(p.text for p in d.paragraphs)
        self.assertIn("«22» грудня 2026 року", t)
        self.assertIn("скарги на рішення Першої", t)
        self.assertNotIn("\xa0", "\n".join(p.text for p in d.paragraphs if "вх. №" in p.text or "за результатами" in p.text))
        self.assertIn("об’єднання", t)
        self.assertNotIn("[[", t)
        self.assertEqual(d.core_properties.author, AVTOR)
        self.assertEqual(d.core_properties.last_modified_by, AVTOR)
        self.assertEqual(zhovte(d), ["[ПОТРЕБУЄ ДОЗАПОВНЕННЯ: дата]", "Звірити об’єднання справ"])
        self.assertEqual(vl.check(f, typ="skarga"), [])

    def test_plain_i_vkladena_poznachka(self):
        d, f = self.zibraty(REK, "plain")
        self.assertEqual(zhovte(d), ["ВАРІАНТ: змінити рішення [ПОТРЕБУЄ ДОЗАПОВНЕННЯ: пункт]"])
        self.assertEqual(vl.check(f, typ="skarga"), [])

    def test_poznachka_v_nazvi(self):
        d, _ = self.zibraty(SKARGA.replace("№ 1/1дп/15-26", "№ [ПОТРЕБУЄ ДОЗАПОВНЕННЯ: номер]"), "full")
        self.assertIn("[ПОТРЕБУЄ ДОЗАПОВНЕННЯ: номер]", zhovte(d))

    def test_check(self):
        kod, v = self.check(SKARGA)
        self.assertEqual(kod, 0)
        self.assertIn("виділень [[…]]: 1 | [ПОТРЕБУЄ ДОЗАПОВНЕННЯ…]: 1", v)
        for vada in ("P Текст [[без кінця", "P Текст без початку]]", "P Текст [ПОТРЕБУЄ ДОЗАПОВНЕННЯ: дата"):
            kod, v = self.check(SKARGA + vada)
            self.assertEqual(kod, 2, vada)
            self.assertIn("незакрита позначка", v)

    def test_nevidoma_rozmitka(self):
        with self.assertRaises(SystemExit):
            self.zibraty("текст без позначки", "plain")
        with self.assertRaises(SystemExit):
            self.zibraty(REK, "full")                       # немає рядка T

    def test_linter_znakhodyt(self):
        rechennia = "Дисциплінарна палата навела достатні мотиви, а доводи судді зводяться до незгоди з оцінкою доказів у справі"
        tekst = REK + ("P Рішення від 07.10.2026 ухвалено за ч. 2 ст. 220 ЦК України.\n## 1. Щодо строків.\n"
                       f"P {rechennia}. Перше.\nP {rechennia}. Друге.\n")
        _, f = self.zibraty(tekst, "plain")
        z = vl.check(f, typ="skarga")
        self.assertEqual(vydy(z), ["дата", "повтор", "підзаголовок", "скорочення"])
        self.assertEqual(sum(x["вид"] == "повтор" for x in z), 1)
        self.assertEqual(sum(x["вид"] == "підзаголовок" for x in z), 2)
        self.assertTrue(all("про відкриття" not in x["що"] for x in z))

    def test_linter_duzhky_i_marker(self):
        d, _ = self.zibraty(REK, "plain")
        d.paragraphs[0].runs[0].text = "Лишилося [[звірити]] і [ПОТРЕБУЄ ДОЗАПОВНЕННЯ: дата]"
        f = str(self.t / "v.docx")
        d.save(f)
        self.assertEqual(vydy(vl.check(f, typ="skarga")), ["позначка", "прогалина"])

    def test_fix(self):
        _, f = self.zibraty(REK + "P Рішення від 07.10.2026 чинне.\n", "plain")
        out = str(self.t / "fix.docx")
        r = subprocess.run([sys.executable, "-I", str(KORIN / "vysnovok_lint.py"), "fix", f, out, "--typ", "skarga"],
                           capture_output=True, text=True, cwd=self.t)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("лишилося знахідок: 0", r.stdout)
        xml = docx.Document(out).element.xml
        self.assertIn("7 жовтня 2026 року", xml)
        self.assertIn("Лінтер СДІ", xml)


class Zibranyi(Tymchasova):
    def zibraty(self, md, shablon="Шаблон_висновку.docx"):
        d = bv.Doc(str(KORIN / shablon))
        d.build(md)
        out = str(self.t / "p.docx")
        d.save(out)
        return docx.Document(out), out, d


@unittest.skipIf(docx is None, "потрібен python-docx")
class TestPoperednia(Zibranyi):
    def test_dokument(self):
        d, f, x = self.zibraty(POPEREDNIA)
        t = [p.text for p in d.paragraphs]
        self.assertIn("ІІ. СТИСЛИЙ ЗМІСТ ДИСЦИПЛІНАРНОЇ СКАРГИ І ВСТАНОВЛЕНІ ФАКТИ", t)
        self.assertEqual(zhovte(d), [GAP])
        self.assertEqual(d.core_properties.author, AVTOR)
        tabl = "\n".join(c.text for tb in d.tables for r in tb.rows for c in r.cells)
        for s in ("Зразок Зразко Зразкович", "З-1/0/7-26 від 01.12.2026", "Приклад Приклада", "Відмовити", "грудня"):
            self.assertIn(s, tabl)
        self.assertEqual(x.warn, [])
        self.assertEqual(vl.check(f), [])

    def test_shablon_vidkryttia(self):
        md = POPEREDNIA.replace(PROPOZYTSIIA, "Відкрити дисциплінарну справу стосовно судді Зразкового районного суду Приклад Приклади Прикладівни."
                                "\n@акт: Указ Президента України").replace(FORMULA, "Вважаю, що є ознаки дисциплінарного проступку.")
        d, f, _ = self.zibraty(md.replace("22.12.2026 дисц", "22 грудня 2026 року дисц"), "Шаблон_висновку_відкриття.docx")
        self.assertIn("Указ Президента України", "\n".join(c.text for tb in d.tables for r in tb.rows for c in r.cells))
        self.assertEqual(vl.check(f, typ="vidkryttia"), [])
        with self.assertRaises(SystemExit):
            self.zibraty(md)                                # рядка «Акт» в основному шаблоні немає

    def test_pomylky_shapky(self):
        for vada in ("@дата: 31.02.2026", "@дата: колись", "@скаржнык: Х"):
            with self.assertRaises(SystemExit, msg=vada):
                self.zibraty(POPEREDNIA.replace("@дата: 22 грудня 2026", vada))

    def test_linter_znakhodyt(self):
        _, f, _ = self.zibraty(POPEREDNIA)
        d = docx.Document(f)
        d.core_properties.author = "Хтось"
        d.sections[0].left_margin = docx.shared.Cm(2)
        for p in d.paragraphs:
            if p.text.startswith("ІІІ."):
                p.runs[0].text = "ІІІ. Оцінка скарги"
            for r in p.runs:
                r.font.highlight_color = None
                r.text = r.text.replace("такі запити", "наступні запити")
        f2 = str(self.t / "v.docx")
        d.save(f2)
        self.assertEqual(vydy(vl.check(f2)), ["властивості", "назва розділу", "поля", "прогалина", "формула"])


@unittest.skipIf(docx is None, "потрібен python-docx")
class TestZvirka(Zibranyi):
    """Звірка реквізитів усередині висновку (реєстр пропозицій, № 366): кожна розбіжність — окрема знахідка, узгоджений висновок — жодної."""

    def znakhidky(self, *zaminy, typ="poperednia"):
        md = POPEREDNIA
        for a, b in zaminy:
            self.assertEqual(md.count(a) >= 1, True, a)
            md = md.replace(a, b)
        f = self.zibraty(md)[1]
        return [x["де"] + ": " + x["що"] for x in vl.check(f, typ=typ) if x["вид"] == "реквізити"]

    def test_uzghodzhenyi(self):
        self.assertEqual(self.znakhidky(), [])
        self.assertEqual(self.znakhidky((PROPOZYTSIIA, POVERNENNIA), (FORMULA, "З наявних матеріалів можна зробити висновок, що скарга не містить "
                         "відомостей про ознаки дисциплінарного проступку судді, що є підставою для повернення скарги.")), [])

    def test_pidstava_i_formula(self):
        """Приклад аудиту: пропозиція — п. 2 ч. 1 ст. 44, формула — п. 4 ч. 1 ст. 45, а лінтер показував «Знахідок: 0»."""
        r = self.znakhidky((PROPOZYTSIIA, POVERNENNIA))
        self.assertEqual(len(r), 2, r)
        self.assertIn("підсумкова формула — п. 4 ч. 1 ст. 45, а в пропозиції — п. 2 ч. 1 ст. 44", r[0])
        self.assertIn("немає підсумкової формули для підстави з пропозиції (п. 2 ч. 1 ст. 44)", r[1])

    def test_kozhna_rozbizhnist(self):
        for zamina, ochikuvano in (
                (("(пункт 4 частини", "(пункт 1 частини"), "текст підстави — п. 4 ч. 1 ст. 45"),
                (("першої статті 45 Закону України «Про Вищу", "першої статті 44 Закону України «Про Вищу"), "а названо статтю 44"),
                (("№ З-1/0/7-26 від 1 грудня", "№ З-1/1/7-26 від 1 грудня"), "скарги № З-1/1/7-26 з пропозиції немає в таблиці"),
                (("від 1 грудня 2026 року", "від 2 грудня 2026 року"), "у таблиці 01.12.2026, у пропозиції 02.12.2026"),
                (("суду Приклад П.П.", "суду Приклад П.Г."), "судді «Приклад Приклада Прикладівна» з таблиці немає"),
                (("суду Приклад П.П.", "суду Шаблон П.П."), "особи «Шаблон П.П.» з пропозиції немає в таблиці"),
                (("за скаргою Зразка З.З.", "за скаргою Іншого З.З."), "скаржника «Зразок Зразко Зразкович» з таблиці немає"),
                (("Зразкового районного суду", "Іншого районного суду"), "суду «Зразковий районний суд» з таблиці немає"),
                (("02.11.2026 у справі № 000/12345/26", "02.11.2026 у справі № 000/12354/26"), "справи № 000/12354/26 з підсумкової формули немає"),
                ((FORMULA, "Підстав для відкриття немає."), "підсумкової формули з підставою не знайдено")):
            with self.subTest(ochikuvano):
                r = self.znakhidky(zamina)
                self.assertTrue(any(ochikuvano in x for x in r), r)

    def test_vidminky_i_perelik(self):
        """Кілька скарг і суддів різних судів, «№№ А, Б від», подвійні прізвища, відрядження, адвокат в інтересах — без хибних знахідок."""
        r = self.znakhidky(
            ("@скаржник: Зразок Зразко Зразкович", "@скаржник: адвокат Швець Ігор Олегович в інтересах Зразка Зразка Зразковича"),
            ("@скарга: З-1/0/7-26 від 01.12.2026", "@скарга: З-1/0/7-26 від 01.12.2026\n@скарга: З-1/1/7-26 від 03.12.2026\n@скарга: З-1/2/7-26 від 03.12.2026"),
            ("@суддя: Приклад Приклада Прикладівна - Зразковий районний суд",
             "@суддя: Приклад-Зразкова Ольга Іванівна, Кіт Петро Ілліч – Зразковий районний суд міста Києва\n"
             "@суддя: Заєць Олег Юрійович - Вигаданий апеляційний суд (відряджений до Шостого апеляційного суду)"),
            (PROPOZYTSIIA, "Відмовити у відкритті дисциплінарної справи за скаргами Швеця І.О. № З-1/0/7-26 від 1 грудня 2026 року, №№ З-1/1/7-26, "
             "З-1/2/7-26 від 3 грудня 2026 року стосовно суддів Зразкового районного суду міста Києва Приклад-Зразкової О.І., Кота П.І., судді "
             "Вигаданого апеляційного суду Зайця О.Ю. (відрядженого до Шостого апеляційного суду), оскільки суть скарг зводиться лише до незгоди із "
             "судовими рішеннями (пункт 4 частини першої статті 45 Закону України «Про Вищу раду правосуддя»)."))
        self.assertEqual(r, [])

    def test_mezhi(self):
        f = self.zibraty(POPEREDNIA)[1]
        self.assertIn("Реквізити звірено лише всередині висновку", vl.mezhi(f))
        self.assertIn("реквізити для цього виду висновку не звіряються", vl.mezhi(f, typ="po-suti"))
        d = docx.Document(f)
        for t in list(d.tables):
            t._tbl.getparent().remove(t._tbl)
        f2 = str(self.t / "bez.docx")
        d.save(f2)
        self.assertIn("Реквізити НЕ звірено", vl.mezhi(f2))

    def test_pravky_v_rezhymi_retsenzuvannia(self):
        """Вставлене правкою читається, вилучене — ні: інакше виправлений у режимі правок номер давав би хибну знахідку."""
        d = docx.Document(self.zibraty(POPEREDNIA)[1])
        W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        c = next(c for t in d.tables for r in t.rows for c in r.cells if c.text == "З-1/0/7-26 від 01.12.2026")
        p = c.paragraphs[0]._p
        for r in list(p.iter("{%s}r" % W)):
            r.getparent().remove(r)
        for tag, inner in (("del", "<w:delText>З-1/9/7-26 від 01.12.2026</w:delText>"), ("ins", "<w:t>З-1/0/7-26 від 01.12.2026</w:t>")):
            p.append(docx.oxml.parse_xml(f'<w:{tag} xmlns:w="{W}" w:id="9" w:author="А"><w:r>{inner}</w:r></w:{tag}>'))
        f = str(self.t / "r.docx")
        d.save(f)
        self.assertEqual([x for x in vl.check(f) if x["вид"] == "реквізити"], [])


class TestKartka(Tymchasova):
    def test_data(self):
        for s in ("22.12.2026", "2026-12-22"):
            self.assertEqual(kartka.norm_data(s), "22.12.2026")
        self.assertEqual(kartka.norm_data("1.2.2026"), "01.02.2026")
        with self.assertRaises(SystemExit):
            kartka.norm_data("32.12.2026")

    def test_poperedzhennia(self):
        self.assertEqual(kartka.flags("суддю звільнено", "суддя"), ["суддю звільнено"])
        self.assertEqual(kartka.flags("набір: звільнення", "стягнення"), [])
        f = kartka.flags("\n".join("⚠ %d" % i for i in range(11)))
        self.assertEqual(len(f), 9)
        self.assertIn("ще 3 повідомлень", f[-1])

    def skrypt(self, nazva, kod):
        (self.t / nazva).write_text(kod, encoding="utf-8")

    def test_kroky(self):
        self.skrypt("dobryi.py", "print('усе гаразд')")
        self.skrypt("pohanyi.py", "import sys; sys.exit('причина')")
        self.skrypt("dovhyi.py", "import subprocess, sys; print('старт', flush=True); subprocess.run(['sleep', '60'])")
        with mock.patch.object(kartka, "HERE", str(self.t)), mock.patch.object(kartka, "TIMEOUT", 1):
            self.assertEqual(kartka.run("а", ["dobryi.py"], str(self.t))["статус"], "ok")
            r = kartka.run("а", ["pohanyi.py"], str(self.t))
            self.assertIn("код 1", r["статус"])
            self.assertIn("причина", r["вивід"])
            self.assertEqual(kartka.run("а", ["nema.py"], str(self.t))["статус"], "немає скрипта")
            t0 = time.time()
            r = kartka.run("а", ["dovhyi.py"], str(self.t))
            self.assertLess(time.time() - t0, 20)            # дочірній процес теж знято
            self.assertIn("тайм-аут", r["статус"])

    def test_kartka_tsila(self):
        for n in ("suddi_poshuk.py", "akty_poshuk.py", "navantazhennia_poshuk.py", "statystyka_sud.py", "stan_poshuk.py",
                  "protokoly_poshuk.py"):
            self.skrypt(n, "import sys; print('крок', *sys.argv[1:])")
        self.skrypt("suddi_poshuk.py", "print('⚠ ПІБ: перевірити')")
        self.skrypt("vrp_vidkryti_dani.py", "import sys; sys.exit('немає мережі')")
        argv = ["kartka.py", "--suddia", "Приклад П.П.", "--sud", "Зразковий районний суд", "--sprava", "000/1/24",
                "--skarzhnyk", "Зразок З.З.", "--data", "2026-12-01", "--out", str(self.t / "k")]
        zamok = str(self.t / "lock" / "l")
        tut = os.getcwd()
        self.addCleanup(os.chdir, tut)
        os.chdir(self.t)
        with mock.patch.object(kartka, "HERE", str(self.t)), mock.patch.object(kartka, "EDRSR_LOCK", zamok), \
                mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
            kartka.main()
        md = (self.t / "k.md").read_text(encoding="utf-8")
        verkh = md.split("## Підсумок кроків")[0]
        self.assertIn("⚠ ПІБ: перевірити", verkh)
        self.assertIn("**стягнення**: крок не виконано", verkh)
        self.assertIn("--data 01.12.2026", md)
        self.assertIn("sprava 000/1/24 --uchasnyky", md)
        self.assertTrue((self.t / "k.json").exists())

    def test_edrsr_roky_do_potochnoho(self):
        """№ 353: роки вибірки ЄДРСР — від року справи до поточного, а не до року скарги."""
        self.skrypt("edrsr_vybirka.py", "import sys; print('ARG', '|'.join(sys.argv[1:]))")
        for sprava, data, z in (("000/1/24", "15.12.2024", "2024"), ("000/1/24-ц", "01.02.2025", "2024"), ("2-15", "01.02.2025", "2022")):
            r, _, k = self.kartka_z("✓ ПІБ", "Приклад Ірина Іванівна", "Зразковий районний суд",
                                    kliuchi=("--edrsr", "--data", data, "--sprava", sprava))
            self.assertIn(f"--years|{z}-{dt.date.today().year}|--case|{sprava}|", k["ЄДРСР"])

    # --- 1.6.0: спершу суддя за списком ВККСУ, решта кроків — за ПІБ і судом зі списку ---
    INSHI = ("akty_poshuk.py", "navantazhennia_poshuk.py", "statystyka_sud.py", "stan_poshuk.py", "protokoly_poshuk.py",
             "vrp_vidkryti_dani.py")

    def kartka_z(self, vyvid, pib, sud, kod=0, kliuchi=()):
        """Картка з підставним suddi_poshuk.py; повертає (код виходу, верх картки, вивід кроків за назвою)."""
        for n in self.INSHI:
            self.skrypt(n, "import sys; print('ARG', '|'.join(sys.argv[1:]))")
        self.skrypt("suddi_poshuk.py", "import sys\nprint(%r)\nsys.exit(%d)" % (vyvid, kod))
        argv = ["kartka.py", "--suddia", pib, "--sud", sud, "--sprava", "000/1/24", "--skarzhnyk", "Зразок З.З.",
                "--out", str(self.t / "k"), *kliuchi]
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.t)
        with mock.patch.object(kartka, "HERE", str(self.t)), mock.patch.object(kartka, "EDRSR_LOCK", str(self.t / "lock" / "l")), \
                mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
            r = kartka.main()
        d = json.loads((self.t / "k.json").read_text(encoding="utf-8"))
        md = (self.t / "k.md").read_text(encoding="utf-8")
        return r, md.split("## Підсумок кроків")[0], {k["крок"]: k["вивід"] for k in d["кроки"]}

    def test_osoba_za_spyskom(self):
        r, verkh, k = self.kartka_z("⚠ ПІБ: у скарзі «Прикладова Наталія Іванівна», у списку ВККСУ — «Прікладова Наталя Іванівна» (інше написання).\n"
                                    "ПІБ за списком ВККСУ: Прікладова Наталя Іванівна — Південний районний суд міста Зразкова Зразківської області",
                                    "Прикладова Наталія Іванівна", "Південний районний суд м. Зразкова")
        self.assertEqual(r, 0)
        for n in ("акти", "суддя-ВРП", "скаржник щодо цього судді", "скарги щодо судді", "стягнення"):
            self.assertIn("Прікладова Наталя Іванівна", k[n], n)
            self.assertNotIn("Прикладова Наталія", k[n], n)
        self.assertTrue(k["скарги щодо судді"].split("--sud|")[1].startswith("Південний районний суд міста Зразкова|"))  # без області
        self.assertIn("Зразківської області", k["навантаження"])
        self.assertIn("**особа судді**: ⚠ у скарзі «Прикладова Наталія Іванівна»", verkh)

    def test_osoba_kilka(self):
        r, verkh, k = self.kartka_z("- Приклад Ірина Іванівна — Зразковий районний суд (стать: жінка; досьє № 1)\n"
                                    "- Приклад Інна Ігорівна — Зразковий районний суд (стать: жінка; досьє № 2)\n"
                                    "⚠ ПІБ: однозначно встановити суддю за написанням у скарзі не вдалося (кілька осіб)",
                                    "Приклад І.І.", "Зразковий районний суд")
        self.assertEqual(r, 3)
        for n in ("акти", "суддя-ВРП", "скаржник щодо цього судді", "скарги щодо судді", "стягнення"):
            self.assertNotIn(n, k)
        for n in ("рух справи", "звернення скаржника", "навантаження"):
            self.assertIn(n, k)
        self.assertIn("Приклад Інна Ігорівна — Зразковий районний суд", verkh)
        self.assertIn("НЕ шукалися", verkh)

    def test_osoba_yak_ie(self):
        r, verkh, k = self.kartka_z("⚠ ПІБ: однозначно встановити суддю за написанням у скарзі не вдалося (кілька осіб)",
                                    "Приклад Ірина Іванівна", "Зразковий районний суд", kliuchi=("--pib-yak-ie",))
        self.assertEqual(r, 0)
        self.assertIn("Приклад Ірина Іванівна", k["скарги щодо судді"])
        self.assertIn("не звірялося", verkh)

    def test_osoba_inshyi_sud(self):
        _, verkh, k = self.kartka_z("ПІБ за списком ВККСУ: Приклад Ірина Іванівна — Перший апеляційний суд",
                                    "Приклад Ірина Іванівна", "Другий апеляційний суд")
        self.assertNotIn("--sud|", k["скарги щодо судді"])
        self.assertIn("--sud|Перший апеляційний суд", k["акти"])
        self.assertIn("Другий апеляційний суд", k["навантаження"])
        self.assertIn("перевірте тезок", verkh)

    def test_osoba_bez_spysku(self):
        for vyvid, kod, slovo in (("⚠ СПИСОК: жодного списку ВККСУ не знайдено", 1, "список ВККСУ не отримано"),
                                  ("⚠ ПІБ: «Приклад І.І.» не знайдено в списку ВККСУ за жодним написанням.", 0, "судді немає в списку")):
            r, verkh, k = self.kartka_z(vyvid, "Приклад І.І.", "Зразковий районний суд", kod)
            self.assertEqual(r, 0)
            self.assertIn("Приклад І.І.", k["скарги щодо судді"])
            self.assertIn(slovo, verkh)
            self.assertIn("порожній результат нічого не доводить", verkh)

    def test_bez_oblasti(self):
        for a, b in (("Південний районний суд міста Кам’янського Дніпропетровської області", "Південний районний суд міста Кам’янського"),
                     ("Долинський районний суд Івано-Франківської області", "Долинський районний суд"),
                     ("Господарський суд Миколаївської області", "Господарський суд Миколаївської області"),
                     ("Київський апеляційний суд", "Київський апеляційний суд")):
            self.assertEqual(kartka.bez_oblasti(a), b)

    def test_nazvy_sudu(self):
        self.skrypt("dovidnyk.py", "import sys; sys.exit(0 if sys.argv[1] == 'друга' else 'Суд не знайдено')")
        with mock.patch.object(kartka, "HERE", str(self.t)):
            self.assertEqual(kartka.run_nazvy("а", [["dovidnyk.py", s] for s in ("перша", "друга", "третя")], str(self.t))["статус"], "ok")
            self.assertIn("код 1", kartka.run_nazvy("а", [["dovidnyk.py", "перша"]], str(self.t))["статус"])



if __name__ == "__main__":
    unittest.main()
