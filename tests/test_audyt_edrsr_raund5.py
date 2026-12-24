"""Регресійні тести за незалежним аудитом ЄДРСР, п'ята черга (20.12.2026): № 27 (praktyka_obshuk.py,
stroky_porivniannia.py), № 29 (bezpechne_rozpakuvannia.py), № 30 (ukhvaly_stan_sprav.py — обмін без pickle), № 28
(audyt_spilne.py — XLSX).

Автор: В'ячеслав Плескач. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію). Без мережі.
Сценарії — рецензія раунду 2, розд. 4:
№ 27 (praktyka_obshuk.py): ухвала іншої категорії, текст якої стосується обшуку, не відкидається мовчки — вона в
  <out>.vidkynuti.tsv з причиною і в попередженні (контрольна вибірка поза 40467); «--poza-katehoriieiu vkliuchaty»
  включає її до аналізу; два схожі тексти в одній справі за різних дат і з різними номерами провадження — дві ухвали
  (до 1.3 одну відкидали за роком у номері справи); той самий номер провадження — одна (лишається примірник, дата
  вступу якого збігається з метаданими). На 1.2 не проходять, на 1.3 — проходять.
№ 27 (stroky_porivniannia.py): відсутній текст ухвали після відкриття — «стан не встановлено», а не «незавершена»;
  поновлення після підсумкової ухвали — окремий стан (до 1.1 справа вважалася завершеною); підсумкова ухвала в
  першій третині короткого тексту (за довгим роз'ясненням оскарження) розпізнається. На 1.0 не проходять, на 1.1 —
  проходять.
№ 29 (bezpechne_rozpakuvannia.py): відмова на недопустимому вході — шлях «../» у 7z (реальний архів із підміненим
  іменем), посилання, однакові імена членів, непорожня тека; ліміт обсягу 7z за заниженого заголовка спрацьовує під час
  запису, а записане прибирається; ZIP понад ліміт — тека лишається порожньою; версія py7zr нижче 1.1.4 — відмова
  (контроль). На 1.0 не проходять (крім контролю), на 1.1 — проходять.
№ 30 (ukhvaly_stan_sprav.py): файл pickle не читається (раніше pd.read_pickle виконав би вкладений код); TSV
  перевіряється за схемою (doc_id лише цифри, дата — дата, вид ухвали — відомий); результат — TSV. На 1.3.0 не
  проходять, на 1.4.0 — проходять.
№ 28 (залишок; audyt_spilne.py 1.2): вкладені XLSX результатів запусків знеособлюються (колонка «Учасники справи»,
  дата народження в комірці), а не лише перелічуються як неперевірені. На 1.1 не проходить, на 1.2 — проходить.
№ 28 (залишок; audyt_spilne.py 1.3): PDF з учасником справи (не «ОСОБА_n») чи датою народження і нечитаний PDF
  вилучаються з пакета, PDF знеособленого рішення лишається (контроль), parquet — вилучається; на 1.2 — помилка.
№ 22 (stan_zvirka.py 1.0.0): відтворювана звірка дат стадій — зсув −1 окремо від 0 / +1 / +2…+10; подія без запису,
  коли суду в даних днів вікна немає, — «не перевірено», а не «немає запису»; об'єднана справа знаходиться за загальним
  номером з позначкою; кожна подія рахується один раз. Скрипта до 1.0.0 не було (помилка імпорту).
№ 32 — у tests/test_skily_audyt.py (клас TestKartaISekundy32).
"""
import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest
import datetime as dt
from unittest import mock

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)

try:
    import openpyxl  # noqa: F401
except ImportError:            # pragma: no cover
    openpyxl = None

MOTYV = ("Слідчий дослідив обставини кримінального провадження та навів доводи щодо наявності достатніх підстав "
         "вважати, що у володінні особи можуть перебувати речі, які мають значення для досудового розслідування. ") * 25
OTSINKA = ("Слідчий суддя, дослідивши матеріали клопотання, дійшов висновку, що втручання є пропорційним і "
           "необхідним для досягнення мети кримінального провадження. ") * 4


def tekst_obshuku(data_vstupu, pr):
    return (f"Справа № 757/100/25-к Провадження № {pr} УХВАЛА ІМЕНЕМ УКРАЇНИ {data_vstupu} року слідчий суддя "
            "Печерського районного суду міста Києва, розглянувши клопотання слідчого про надання дозволу на проведення "
            "обшуку житла, ВСТАНОВИВ: " + MOTYV + OTSINKA +
            "Керуючись статтями 234, 235 КПК України, слідчий суддя УХВАЛИВ: Клопотання задовольнити. Надати дозвіл "
            "на проведення обшуку за адресою АДРЕСА_1. Ухвала оскарженню не підлягає.")


@unittest.skipIf(openpyxl is None, "немає openpyxl")
class Obshuk27(unittest.TestCase):
    """№ 27: praktyka_obshuk.py — відкинуті ID, контрольна вибірка поза категорією, повтори за різних дат."""

    def zapusk(self, ryadky, teksty, *dod):
        import praktyka_obshuk as po
        tmp = tempfile.mkdtemp()
        tdir = os.path.join(tmp, "texts"); os.makedirs(tdir)
        for i, t in teksty.items():
            open(os.path.join(tdir, f"{i}.txt"), "w", encoding="utf-8").write(t)
        tsv = os.path.join(tmp, "obshuk.tsv")
        polia = ["doc_id", "cause_num", "judge", "adjudication_date", "category_code", "status"]
        with open(tsv, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=polia, delimiter="\t"); w.writeheader(); w.writerows(ryadky)
        out = os.path.join(tmp, "praktyka")
        argv = ["praktyka_obshuk.py", "--in", tsv, "--texts", tdir, "--suddia", "Петренко І. І.", "--roky-suddi", "2025",
                "--roky-inshi", "2025", "--out", out, *dod]
        buf = io.StringIO()
        with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            po.main()
        return out, buf.getvalue(), json.load(open(out + ".json", encoding="utf-8"))

    def ryadok(self, i, data, kat="40467", sprava="757/100/25-к"):
        return dict(doc_id=str(i), cause_num=sprava, judge="Петренко І. І.", adjudication_date=data,
                    category_code=kat, status="1")

    def test_insha_katehoriia_ne_vidkydaietsia_movchky(self):
        ryadky = [self.ryadok(1, "2025-01-10"), self.ryadok(2, "2025-02-11", kat="41234", sprava="757/200/25-к")]
        teksty = {1: tekst_obshuku("10 січня 2025", "1-кс/757/100/25"),
                  2: tekst_obshuku("11 лютого 2025", "1-кс/757/200/25").replace("757/100/25-к", "757/200/25-к")}
        out, vyvid, js = self.zapusk(ryadky, teksty)
        self.assertEqual([r["doc_id"] for r in js["rows"]], ["1"])
        self.assertTrue(os.path.exists(out + ".vidkynuti.tsv"), "немає переліку відкинутих документів")
        vk = list(csv.DictReader(open(out + ".vidkynuti.tsv", encoding="utf-8"), delimiter="\t"))
        self.assertEqual([(v["doc_id"], v["prychyna"]) for v in vk], [("2", "інша категорія — текст про обшук")])
        self.assertIn("УВАГА", vyvid)
        self.assertIn("2", vyvid.split("УВАГА", 1)[1].split("\n", 1)[0])
        # контрольна вибірка поза категорією — включити до аналізу
        out, _, js = self.zapusk(ryadky, teksty, "--poza-katehoriieiu", "vkliuchaty")
        self.assertEqual(sorted(r["doc_id"] for r in js["rows"]), ["1", "2"])

    def test_skhozhi_teksty_riznykh_dat_riznykh_provadzhen(self):
        # шаблонний текст, різні дати й різні номери провадження — дві різні ухвали; рік у номері справи (25) не
        # збігається з роком однієї з них (2026) — до 1.3 саме вона відкидалася як «повторна публікація»
        ryadky = [self.ryadok(11, "2025-12-30"), self.ryadok(12, "2026-01-05")]
        teksty = {11: tekst_obshuku("30 грудня 2025", "1-кс/757/9001/25"), 12: tekst_obshuku("05 січня 2026", "1-кс/757/15/26")}
        out, _, js = self.zapusk(ryadky, teksty, "--roky-suddi", "2025-2026")
        self.assertEqual(sorted(r["doc_id"] for r in js["rows"]), ["11", "12"])
        vk = list(csv.DictReader(open(out + ".vidkynuti.tsv", encoding="utf-8"), delimiter="\t"))
        self.assertTrue(any("не об'єднано" in v["prychyna"] for v in vk))

    def test_toi_samyi_nomer_provadzhennia_odna_ukhvala(self):
        # та сама ухвала (той самий номер провадження) опублікована двічі з різною датою у вступі; дата вступу
        # першого примірника збігається з метаданими — лишається він, а не той, що «за роком у номері справи»
        ryadky = [self.ryadok(21, "2026-01-05", sprava="757/100/25-к"), self.ryadok(22, "2025-12-30", sprava="757/100/25-к")]
        teksty = {21: tekst_obshuku("05 січня 2026", "1-кс/757/9001/25"), 22: tekst_obshuku("31 грудня 2025", "1-кс/757/9001/25")}
        out, _, js = self.zapusk(ryadky, teksty, "--roky-suddi", "2025-2026")
        self.assertEqual([r["doc_id"] for r in js["rows"]], ["21"])
        vk = list(csv.DictReader(open(out + ".vidkynuti.tsv", encoding="utf-8"), delimiter="\t"))
        self.assertEqual([(v["doc_id"], v["prychyna"]) for v in vk], [("22", "повторна публікація")])


class Stroky27(unittest.TestCase):
    """№ 27: stroky_porivniannia.py — неповна історія і поновлення провадження."""
    VIDKR = ("Справа № 760/1/24 УХВАЛА про прийняття до розгляду та відкриття провадження 10 лютого 2024 року " + "текст " * 80 +
             "УХВАЛИВ: Прийняти позовну заяву до розгляду та відкрити провадження у справі.")
    ZAKR = ("УХВАЛА 10 травня 2024 року ВСТАНОВИВ: позивач відмовився від позову. УХВАЛИВ: Провадження у справі закрити. " +
            "Ухвала може бути оскаржена до апеляційного суду протягом п'ятнадцяти днів з дня її складення. " * 12)
    PONOV = ("УХВАЛА 01 серпня 2024 року ВСТАНОВИВ: " + "текст " * 80 + "УХВАЛИВ: Поновити провадження у справі. "
             "Призначити справу до розгляду.")
    BEZ_RUKHU = "УХВАЛА 20 березня 2024 року ВСТАНОВИВ: " + "текст " * 80 + "УХВАЛИВ: Відкласти розгляд справи."
    DO = dt.date(2024, 12, 31)

    def docs(self, *pary):
        return [dict(doc_id=i, adj=d, judgment_code="5", category_code="", web_url="") for i, d in pary]

    def stan(self, docs, teksty):
        import stroky_porivniannia as sp
        return sp.stan_nezavershenoi(docs, self.DO, lambda i: teksty.get(i))

    def test_nemaie_tekstu_pislia_vidkryttia(self):
        docs = self.docs(("1", dt.date(2024, 2, 10)), ("2", dt.date(2024, 5, 10)))
        r = self.stan(docs, {"1": self.VIDKR, "2": None})
        self.assertIsNotNone(r)
        self.assertEqual(r["stan"], "стан не встановлено")
        self.assertIn("2", r["pidstava"])

    def test_povnyi_tekst_nezavershena(self):
        docs = self.docs(("1", dt.date(2024, 2, 10)), ("2", dt.date(2024, 3, 20)))
        self.assertEqual(self.stan(docs, {"1": self.VIDKR, "2": self.BEZ_RUKHU})["stan"], "незавершена")

    def test_pidsumkova_v_pershii_tretyni(self):
        # коротка ухвала про закриття з довгим роз'ясненням порядку оскарження — справа завершена
        docs = self.docs(("1", dt.date(2024, 2, 10)), ("2", dt.date(2024, 5, 10)))
        self.assertIsNone(self.stan(docs, {"1": self.VIDKR, "2": self.ZAKR}))

    def test_ponovlennia_pislia_zakryttia(self):
        docs = self.docs(("1", dt.date(2024, 2, 10)), ("2", dt.date(2024, 5, 10)), ("3", dt.date(2024, 8, 1)))
        r = self.stan(docs, {"1": self.VIDKR, "2": self.ZAKR, "3": self.PONOV})
        self.assertIsNotNone(r, "поновлену справу вважено завершеною")
        self.assertEqual(r["stan"], "поновлено після підсумкової ухвали")

    def test_bez_tekstu_pislia_zakryttia(self):
        docs = self.docs(("1", dt.date(2024, 2, 10)), ("2", dt.date(2024, 5, 10)), ("3", dt.date(2024, 8, 1)))
        r = self.stan(docs, {"1": self.VIDKR, "2": self.ZAKR, "3": None})
        self.assertEqual(r["stan"], "стан не встановлено")


# ------------------------------------------------------------------------------------------------ № 29
try:
    import py7zr
except ImportError:            # pragma: no cover
    py7zr = None


def zlyi_7z(path, imia, dani=b"x" * 10):
    """Справжній 7z із членом під іменем imia (якого бібліотека не дає записати): ім'я-заглушку тієї самої довжини
    замінено в незашифрованому заголовку, CRC заголовка перераховано."""
    import struct, zlib
    fake = "Q" * len(imia)
    with py7zr.SevenZipFile(path, "w") as z:
        z.encoded_header_mode = False
        z.writestr(dani, fake)
    b = bytearray(open(path, "rb").read())
    f16, r16 = fake.encode("utf-16-le"), imia.encode("utf-16-le")
    i = b.find(f16)
    b[i:i + len(f16)] = r16
    off, size = struct.unpack("<QQ", b[12:28])
    h = 32 + off
    b[28:32] = struct.pack("<I", zlib.crc32(bytes(b[h:h + size])))
    b[8:12] = struct.pack("<I", zlib.crc32(bytes(b[12:32])))
    open(path, "wb").write(b)


@unittest.skipIf(py7zr is None, "немає py7zr")
class Rozpakuvannia29(unittest.TestCase):
    def setUp(self):
        import bezpechne_rozpakuvannia as br
        self.br = br
        self.d = tempfile.mkdtemp(prefix="audyt29_")

    def faily(self, teka):
        return sorted(os.path.relpath(os.path.join(r, f), teka) for r, _, ff in os.walk(teka) for f in ff)

    def test_7z_shliakh_za_mezhi_teky(self):
        a = os.path.join(self.d, "z.7z"); zlyi_7z(a, "../evil.txt")
        t = os.path.join(self.d, "out")
        with self.assertRaises(self.br.PomylkaArkhivu):
            self.br.rozpakuvaty(a, t)
        self.assertFalse(os.path.exists(os.path.join(self.d, "evil.txt")))

    def test_7z_dubli_imen(self):
        a = os.path.join(self.d, "d.7z")
        with py7zr.SevenZipFile(a, "w") as z:
            z.writestr(b"pershyi", "a.txt"); z.writestr(b"druhyi", "a.txt")
        t = os.path.join(self.d, "out")
        with self.assertRaises(self.br.PomylkaArkhivu):
            self.br.rozpakuvaty(a, t)
        self.assertEqual(self.faily(t), [])

    def test_zip_dubli_imen(self):
        import zipfile, warnings
        a = os.path.join(self.d, "d.zip")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(a, "w") as z:
                z.writestr("a.txt", "pershyi"); z.writestr("a.txt", "druhyi")
        with self.assertRaises(self.br.PomylkaArkhivu):
            self.br.rozpakuvaty(a, os.path.join(self.d, "out"))

    def test_neporozhnia_teka(self):
        a = os.path.join(self.d, "ok.7z")
        with py7zr.SevenZipFile(a, "w") as z:
            z.writestr(b"dani", "a.txt")
        t = os.path.join(self.d, "out"); os.makedirs(t)
        open(os.path.join(t, "chuzhyi.txt"), "w").write("не з архіву")
        with self.assertRaises(self.br.PomylkaArkhivu):
            self.br.rozpakuvaty(a, t)
        self.assertEqual(self.faily(t), ["chuzhyi.txt"])

    def test_7z_zanyzhenyi_zaholovok_limit_pid_chas_zapysu(self):
        a = os.path.join(self.d, "b.7z")
        with py7zr.SevenZipFile(a, "w") as z:
            z.writestr(os.urandom(300_000), "velykyi.bin")
        spravzhnii = py7zr.SevenZipFile.list

        def zanyzhenyi(self_):
            r = spravzhnii(self_)
            for f in r:
                f.uncompressed = 1       # заголовок «бреше» про обсяг
            return r
        t = os.path.join(self.d, "out")
        with mock.patch.object(py7zr.SevenZipFile, "list", zanyzhenyi):
            with self.assertRaises(self.br.PomylkaArkhivu):
                self.br.rozpakuvaty_7z(a, t, maks_obsiah=100_000)
        self.assertEqual(self.faily(t), [], "частково розпаковане не прибрано")

    def test_zip_limit_teka_porozhnia(self):
        import zipfile
        a = os.path.join(self.d, "v.zip")
        with zipfile.ZipFile(a, "w") as z:
            z.writestr("1.bin", os.urandom(60_000)); z.writestr("2.bin", os.urandom(60_000))
        t = os.path.join(self.d, "out")
        with mock.patch.object(self.br, "perevirka_zip", lambda z, *a_: ([i for i in z.infolist()], 1)):
            with self.assertRaises(self.br.PomylkaArkhivu):
                self.br.rozpakuvaty_zip(a, t, maks_obsiah=100_000)
        self.assertEqual(self.faily(t), [])

    def test_7z_poryadnyi_i_porozhnii_fail(self):
        a = os.path.join(self.d, "ok.7z")
        with py7zr.SevenZipFile(a, "w") as z:
            z.writestr(b"hello", "dir/x.txt"); z.writestr(b"", "empty.txt")
        t = os.path.join(self.d, "out")
        n, _ = self.br.rozpakuvaty(a, t)
        self.assertEqual(n, 2)
        self.assertEqual(self.faily(t), ["dir/x.txt", "empty.txt"])

    def test_staryi_py7zr_kontrol(self):
        with mock.patch.object(py7zr, "__version__", "1.1.3"):
            with self.assertRaises(self.br.PomylkaArkhivu):
                self.br.py7zr_bezpechnyi()


# ------------------------------------------------------------------------------------------------ № 30
try:
    import pandas as pd
except ImportError:            # pragma: no cover
    pd = None


@unittest.skipIf(pd is None, "немає pandas")
class Pickle30(unittest.TestCase):
    def setUp(self):
        import ukhvaly_stan_sprav
        self.U = ukhvaly_stan_sprav
        self.d = tempfile.mkdtemp(prefix="audyt30_")

    def k(self, **zmina):
        r = dict(doc_id="1", cause_num="757/1/25", adjudication_date="2025-01-01", kind="OPEN", judgment_form="Ухвала",
                 category_name="Цивільні", judge="Вигадько С. В.")
        r.update(zmina)
        return pd.DataFrame([r])

    def zapusk(self, kf, af):
        out = os.path.join(self.d, "c.tsv")
        with contextlib.redirect_stdout(io.StringIO()):
            self.U.run_cases([kf, af, "Вигадько С. В.", out, "2025-01-31"])
        return out

    def test_pickle_ne_chytaietsia(self):
        class Pastka:
            def __reduce__(self):
                return (os.makedirs, (os.path.join(self.d_, "VYKONANO"),))
        p = Pastka(); p.d_ = self.d
        import pickle
        kf = os.path.join(self.d, "k.pkl"); af = os.path.join(self.d, "a.pkl")
        pickle.dump(p, open(kf, "wb")); pickle.dump(p, open(af, "wb"))
        with self.assertRaises(SystemExit):
            self.zapusk(kf, af)
        self.assertFalse(os.path.exists(os.path.join(self.d, "VYKONANO")), "pickle виконав вкладений код")

    def test_tsv_skhema(self):
        af = os.path.join(self.d, "a.tsv")
        pd.DataFrame([dict(judge="Вигадько С. В.", cause_num="757/1/25", adjudication_date="2025-01-01")]).to_csv(af, sep="\t", index=False)
        for zmina in (dict(doc_id="../1"), dict(adjudication_date="колись"), dict(kind="os.system")):
            kf = os.path.join(self.d, "k.tsv")
            self.k(**zmina).to_csv(kf, sep="\t", index=False)
            with self.assertRaises(SystemExit, msg=str(zmina)):
                self.zapusk(kf, af)
        kf = os.path.join(self.d, "k.tsv")
        self.k().to_csv(kf, sep="\t", index=False)
        out = self.zapusk(kf, af)
        r = pd.read_csv(out, sep="\t").iloc[0]
        self.assertEqual(r.stan, "незавершена")


# ------------------------------------------------------------------------------------------------ № 28
@unittest.skipIf(openpyxl is None, "немає openpyxl")
class Zneosoblennia28Xlsx(unittest.TestCase):
    def test_xlsx_znesobleno(self):
        import audyt_spilne as A
        import pathlib
        from openpyxl import Workbook, load_workbook
        with tempfile.TemporaryDirectory() as d:
            T = pathlib.Path(d)
            wb = Workbook(); ws = wb.active
            ws.append(["Справа", "Суддя", "Учасники справи", "Примітка"])
            ws.append(["757/1/24", "Вигадько С.В.", "Іваненко Петро Іванович", "свідок 01.02.1980 р.н."])
            wb.save(T / "K7_protokoly.xlsx")
            zminy, dviikovi = A.zneosobyty(T)
            self.assertEqual(dviikovi, [])
            self.assertEqual([f for f, _ in zminy], ["K7_protokoly.xlsx"])
            vals = [c.value for row in load_workbook(T / "K7_protokoly.xlsx").active.iter_rows() for c in row]
            vse = " ".join(str(v) for v in vals)
            self.assertNotIn("Іваненко", vse)
            self.assertNotIn("1980", vse)
            self.assertIn("Вигадько С.В.", vse)


def _pdf(path, ryadky):
    """Простий PDF з текстом (кирилиця — через вбудований шрифт reportlab, якщо є; інакше пропуск тесту)."""
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import glob as g
    shryft = next(iter(g.glob("/usr/share/fonts/**/DejaVuSans.ttf", recursive=True)), None)
    if not shryft:
        raise unittest.SkipTest("немає шрифту DejaVuSans")
    pdfmetrics.registerFont(TTFont("DV", shryft))
    c = canvas.Canvas(str(path)); c.setFont("DV", 11)
    for i, r in enumerate(ryadky):
        c.drawString(40, 800 - 16 * i, r)
    c.save()


class Zneosoblennia28Pdf(unittest.TestCase):
    def test_pdf_i_parquet(self):
        try:
            import reportlab  # noqa: F401
            import pypdf  # noqa: F401
        except ImportError:
            self.skipTest("немає reportlab чи pypdf")
        import audyt_spilne as A
        import pathlib
        with tempfile.TemporaryDirectory() as d:
            T = pathlib.Path(d)
            _pdf(T / "K6_rishennia.pdf", ["Справа № 757/1/24", "позивач: ОСОБА_1, відповідач: ОСОБА_2",
                                          "ухвалив: позов задовольнити"])                      # знеособлене — лишається
            _pdf(T / "K7_vyvid.pdf", ["Справа № 757/1/24", "позивач: Іваненко Петро Іванович"])  # учасник — вилучити
            _pdf(T / "K8_vyvid.pdf", ["свідок 01.02.1980 р.н."])                                 # дата народження
            (T / "zlamanyi.pdf").write_bytes(b"%PDF-1.4 " + b"x" * 4000)                       # не читається
            (T / "sprava_081.parquet").write_bytes(b"PAR1" + b"\0" * 64)
            _, dviikovi = A.zneosobyty(T)
            vyl, perev = A.vyluchyty_neperevireni(T, dviikovi)
            self.assertEqual(perev, ["K6_rishennia.pdf"])
            self.assertEqual(sorted(f for f, _ in vyl), ["K7_vyvid.pdf", "K8_vyvid.pdf", "sprava_081.parquet", "zlamanyi.pdf"])
            self.assertEqual(sorted(x.name for x in T.iterdir()), ["K6_rishennia.pdf"])


class Zvirka22(unittest.TestCase):
    def test_zvirka(self):
        import stan_zvirka as Z
        O = "Окружний адміністративний суд міста Києва"
        podii = [dict(id="E1", sprava="640/1/19", sud=O, vyd="відкриття", data="2019-03-21"),
                 dict(id="E2", sprava="640/1/19", sud=O, vyd="відвід", data="2019-06-25"),
                 dict(id="E3", sprava="640/2/19", sud=O, vyd="відкриття", data="2019-04-09", inshi_nomery="640/1/19"),
                 dict(id="E4", sprava="640/1/19", sud=O, vyd="засідання", data="2022-01-24"),
                 dict(id="E5", sprava="640/1/19", sud=O, vyd="засідання", data="2021-11-08")]
        def z(sprava, data, stadiia):
            return {"court_name": O, "case_number": sprava, "stage_date": data, "stage_name": stadiia,
                    "_d": Z.d_(data), "_k": Z.ks.kliuch(sprava)}
        zapysy = [z("640/1/19", "21.03.2019", "Відкрито провадження"), z("640/1/19", "24.06.2019", "Призначено склад суду"),
                  z("640/1/19", "09.04.2019", "Відкрито провадження")]
        dni = lambda d0: {(Z.d_(d0) + Z.dt.timedelta(days=k)).isoformat() for k in range(-1, 11)}
        sud_dnia = {d: {O.lower(): 0} for d in dni("2022-01-24")}
        sud_dnia.update({d: {O.lower(): 50} for d in dni("2021-11-08")})
        r = {x["id"]: x for x in Z.zvirka(podii, zapysy, (), sud_dnia)}
        self.assertEqual((r["E1"]["stan"], r["E1"]["zsuv"]), ("знайдено", 0))
        self.assertEqual((r["E2"]["stan"], r["E2"]["zsuv"]), ("знайдено", -1))
        self.assertEqual((r["E3"]["stan"], r["E3"]["zsuv"]), ("знайдено за іншим номером", 0))
        self.assertEqual(r["E4"]["stan"], "не перевірено (суду немає в даних днів D…D+10)")
        self.assertEqual(r["E5"]["stan"], "немає запису")
        zv = Z.zvedennia(list(r.values()))
        self.assertEqual(zv["відвід"]["−1"], 1)
        self.assertEqual(zv["відкриття"]["0"], 2)
        self.assertEqual((zv["засідання"]["не перевірено"], zv["засідання"]["немає запису"]), (1, 1))
        self.assertEqual(sum(sum(c.values()) for c in zv.values()), 5)       # кожна подія — один раз


if __name__ == "__main__":
    unittest.main()
