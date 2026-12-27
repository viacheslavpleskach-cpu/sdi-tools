"""Видача praktyka_poshuk.py і smysl_poshuk.py на штучних даних: реквізити, номери пунктів, фільтри, повнота перегляду, і поведінка
з пошкодженим кешем чи meta.json.

Автор: В'ячеслав Плескач. 22.12.2026. Без мережі й моделі. Самоперевірка після аудиту практики: місця, де вада в коді дала б хибний
реквізит, номер пункту або «не знайдено» без попередження, а жоден тест її не помічав. Для smysl_poshuk.py потрібні numpy, bm25s,
PyStemmer (без них — пропуск).
"""
import contextlib
import csv
import gzip
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_praktyka import kontrol, zavantazhyty  # noqa: E402

P = zavantazhyty("praktyka_vydacha", "praktyka_poshuk.py")


class Tymchasova(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)


class PraktykaVydacha(Tymchasova):
    REG = [  # ВРП: org, номер, дата, кваліфікація, тека, id, теми
        ("ВРП", "10/0/15-25", "03.02.2025", "п. 2", "зміна", "A", "T01 T02"), ("1дп", "20/1дп/15-24", "28.12.2024", "п. 4", "1дп", "B", "T02"),
        ("3дп", "30/3дп/15-25", "02.03.2025", "п. 1 «а»", "3дп", "C", ""), ("2дп", "40/2дп/15-23", "05.05.2023", "п. 19", "2дп", "D", "T01"),
        ("ВРП", "50/0/15-25", "04.03.2025", "", "Окремі думки", "E", "T01")]
    TEKST = "11.  Суддя затягував розгляд.\n\n12.  Навантаження судді {i} було надмірним.\n    Продовження рядка.\n\n13.  Інше.\n"

    def zapusk(self, *argv, teksty=None, rows=None, vpvs=False, nedostupni=()):
        reg = self.t / "reg.csv"
        rows = rows if rows is not None else [dict(org=o, number=n, date=d, about="суддя " + i, result="притягнуто", qual_106=q, folder=f, id=i, title=i + ".docx",
                                                   topics=t) for o, n, d, q, f, i, t in self.REG]
        with open(reg, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader(); w.writerows(rows)

        def text_of(r):
            if r["id"] in nedostupni:
                P.NEDOSTUPNI[r["id"]] = "HTTP 403"
                return ""
            return P.unpack(r, (teksty or {}).get(r["id"], self.TEKST.format(i=r["id"])))
        out = io.StringIO()
        with patch.object(P, "text_of", text_of), patch.object(P, "CACHE", str(self.t)), contextlib.redirect_stdout(out):
            self.rez = P.main([*argv, *(["--vpvs", "--reg-vpvs"] if vpvs else ["--reg"]), str(reg)])
        return out.getvalue()

    def id_(self, *argv, **k):
        import re
        return re.findall(r"\(id (\w+)\)", self.zapusk(*argv, **k))

    # --- звірена підстава (№ 415; дані вигадані) ---
    def zvirena(self, *riadky):
        f = self.t / "zvirena.csv"
        f.write_text("number,date,qual_zvirena,stiahnennia,zakon,zvireno,prymitka,obsiah,rezultat\n" + "".join(x + "\n" for x in riadky), encoding="utf-8-sig")
        sprav = P.zvirena_pidstava
        return patch.object(P, "zvirena_pidstava", lambda rows, path=None: sprav(rows, str(f)))

    def test_zvirena_pidstava_u_filtri_i_vyvodi(self):
        with self.zvirena("20/1дп/15-24,28.12.2024,п. 2,догана,106,25.12.2026,пункт 4 не підтверджено,усі пункти,",
                          "10/0/15-25,04.02.2025,п. 9,догана,106,25.12.2026,,усі пункти,"):       # інша дата — інше рішення
            o = self.zapusk("навантаження", "--qual", "п. 2", "--max", "99")
        self.assertIn("[притягнуто; п. 2 — звірено за текстом] (id B)\n  [підстава: пункт 4 не підтверджено]\n", o)
        self.assertIn("[притягнуто; п. 2] (id A)", o)                                # не звірено — без позначки
        self.assertIn("Підстава «п. 2»: звірено за текстом — 1 з 2;", o)

    def test_zvirena_pidstava_vyluchaie_nepidtverdzhenyi_punkt(self):
        with self.zvirena("20/1дп/15-24,28.12.2024,п. 2,догана,106,25.12.2026,,усі пункти,"), self.assertRaises(SystemExit):
            self.zapusk("навантаження", "--qual", "п. 4")                            # п. 4 був лише в рядку B

    def test_lyshe_punkt_2(self):
        """№ 425: звірено тільки п. 2 — інші коди лишаються з реєстру."""
        def kod(kval, z):
            with self.zvirena(f"1/3дп/15-25,01.02.2025,{z},,,25.12.2026,,лише п. 2,"):
                r = [{"number": "1/3дп/15-25", "date": "01.02.2025", "qual_106": kval, "folder": "рішення_3дп"}]
                P.zvirena_pidstava(r)
            return r[0]["qual_106"], P.poznachka_zvirky(r[0])
        self.assertEqual(kod("п. 1 «а»; п. 4", "п. 2"), ("п. 1 «а»; п. 2; п. 4", " — п. 2 звірено за текстом"))
        self.assertEqual(kod("п. 2; п. 3; п. 12", "п. 2"), ("п. 2; п. 3; п. 12", " — п. 2 звірено за текстом"))
        self.assertEqual(kod("п. 2; п. 3; п. 12", "не п. 2"), ("п. 3; п. 12", " — п. 2 за текстом не підтверджено"))

    def test_lyshe_punkt_2_ne_ie_zvirkoiu_inshykh(self):
        with self.zvirena("30/3дп/15-25,02.03.2025,п. 2,,,25.12.2026,,лише п. 2,"):
            self.assertIn("Підстава «п. 1»: звірено за текстом — 0 з 1;", self.zapusk("навантаження", "--qual", "п. 1"))
            self.assertIn("Підстава «п. 2»: звірено за текстом — 1 з 2;", self.zapusk("навантаження", "--qual", "п. 2"))

    def test_porozhnii_rezultat_i_okrema_dumka(self):
        """№ 426: результат — лише замість порожнього; окрема думка з тим самим номером не змінюється."""
        def r(result, folder="рішення_3дп", date="01.02.2025"):
            return {"number": "1/3дп/15-25", "date": date, "qual_106": "п. 3", "result": result, "folder": folder}
        with self.zvirena("1/3дп/15-25,01.02.2025,,,,25.12.2026,,,притягнуто"):
            rows = [r(""), r("відмовлено у притягненні"), r("", "рішення_3дп/Окремі думки"), r("", date="")]
            self.assertEqual(P.zvirena_pidstava(rows), 0)
        self.assertEqual([x["result"] for x in rows], ["притягнуто", "відмовлено у притягненні", "", ""])
        self.assertEqual({x["qual_106"] for x in rows}, {"п. 3"})
        self.assertFalse(any("_zvireno" in x for x in rows))

    def test_zvirena_pidstava_bez_tablytsi(self):
        rows = [{"number": "1/0/15-25", "date": "01.02.2025", "qual_106": "п. 4"}]
        self.assertEqual(P.zvirena_pidstava(rows, str(self.t / "nemaie.csv")), 0)
        self.assertEqual(rows[0]["qual_106"], "п. 4")

    def test_zvirena_tablytsia_vidpovidaie_reiestru(self):
        """Кожен рядок таблиці — рішення з реєстру (номер і дата), без повторів, з кодами ч. 1 ст. 106."""
        tut = Path(__file__).resolve().parents[1]

        def chyt(n):
            with open(tut / n, encoding="utf-8-sig", newline="") as f:
                return list(csv.DictReader(f))
        reiestr = {(x["number"], x["date"]): x for x in chyt("Реєстр_рішень_ВРП.csv") if "Окремі" not in x["folder"]}
        t = chyt("Реєстр_ВРП_звірена_підстава.csv")
        kliuchi = [(x["number"], x["date"]) for x in t]
        self.assertEqual(len(kliuchi), len(set(kliuchi)))
        self.assertEqual(set(kliuchi) - set(reiestr), set())        # рядок окремої думки (без дати) — не рішення
        for x in t:
            with self.subTest(x["number"]):
                self.assertTrue(x["qual_zvirena"] or x["rezultat"])
                self.assertRegex(x["zvireno"], r"^\d{2}\.\d{2}\.\d{4}$")
                if x["obsiah"] == "усі пункти":
                    self.assertRegex(x["qual_zvirena"], r"^п\. (1 «[а-д]»|[2-9]|1\d)(; п\. (1 «[а-д]»|[2-9]|1\d))*$")
                    self.assertIn(x["stiahnennia"], {"попередження", "догана", "сувора догана", "відсторонення", "звільнення", "переведення"})
                else:
                    self.assertIn((x["obsiah"], x["qual_zvirena"]), {("лише п. 2", "п. 2"), ("лише п. 2", "не п. 2"), ("", "")})
                if x["rezultat"]:
                    # з 27.12.2026 (№ 239, п. «д») результат внесено й до реєстру; таблиця потрібна індексу практики
                    self.assertEqual(reiestr[x["number"], x["date"]]["result"], x["rezultat"])

    def test_rekvizyty_i_nomer_punktu(self):
        o = self.zapusk("навантаження", "--context", "0", "--max", "99")
        self.assertIn("\n=== 3ДП, рішення від 02.03.2025 № 30/3дп/15-25 — суддя C [притягнуто; п. 1 «а»] (id C)\n  п. 12: Навантаження судді C було надмірним. Продовження рядка.\n",
                      o)
        for r in ("10/0/15-25", "03.02.2025", "20/1дп/15-24", "28.12.2024"):
            self.assertIn(r, o)
        self.assertIn("Підсумок: у реєстрі 5; після фільтрів 4; узято 4 (від найновіших, зсув 0, --limit 120); прочитано 4; недоступно 0; зі збігами 4; показано уривків 4.", o)
        self.assertNotIn("НЕПОВНИЙ", o)
        o = self.zapusk("навантаження", "--folder", "3дп", "--context", "1")
        self.assertIn("  п. 11: Суддя затягував розгляд.\n  п. 12: Навантаження судді C було надмірним. Продовження рядка.\n  п. 13: Інше.\n", o)

    def test_poriadok_i_filtry(self):
        self.assertEqual(self.id_("навантаження"), ["C", "A", "B", "D"])                           # найновіші перші; окремі думки — ні
        daty = ("02.03.2025", "03.02.2025", "01.12.2024", "31.01.2025", "02.03.2024", "", "2025", "10.03.2025")
        rows = [dict(org="ВРП", number="1", date=d, result="", qual_106="", folder="зміна", id=str(i), title="x.docx", topics="") for i, d in enumerate(daty)]
        self.assertEqual("".join(self.id_("навантаження", rows=rows)), "70132465")                    # рік, місяць, день; без дати — останні
        for argv, ochik in ((("--from", "2025"), ["C", "A"]), (("--do", "2024"), ["B", "D"]), (("--from", "2024", "--do", "2024"), ["B"]), (("--folder", "3дп"), ["C"]),
                            (("--qual", "п. 1"), ["C"]), (("--topic", "T01"), ["A", "D"]), (("--limit", "2"), ["C", "A"]), (("--limit", "2", "--offset", "1"), ["A", "B"]), (("--max", "1"), ["C"])):
            with self.subTest(argv):
                self.assertEqual(self.id_("навантаження", *argv), ochik)

    def test_nepovnyi_perehliad_nazvano(self):
        for argv, k, slova in ((("--limit", "2"), {}, "взято акти 1–2 з 4"), (("--limit", "2", "--offset", "2"), {}, "взято акти 3–4 з 4"), (("--max", "1"), {}, "зупинено після --max 1"),
                               ((), {"nedostupni": {"A"}}, "1 текстів недоступні")):
            with self.subTest(argv):
                o = self.zapusk("навантаження", *argv, **k)
                self.assertIn("ПЕРЕГЛЯД НЕПОВНИЙ (" + slova, o)
                self.assertIn("не допускається", o)
        self.assertIn("Недоступні тексти: A — HTTP 403\n", o)

    def test_dovhyi_abzats_i_bahato_zbihiv(self):
        t = "".join(f"{n}.  Навантаження {n} " + "слово " * 400 + "\n\n" for n in range(1, 6))
        o = self.zapusk("навантаження", "--folder", "3дп", "--context", "0", teksty={"C": t})
        self.assertEqual(o.count("[…скорочено: ще "), 3)
        self.assertIn("… ще 2 збіг(и) в цьому акті не показано", o)
        self.assertNotIn("скорочено", self.zapusk("навантаження", "--folder", "3дп", "--povnyi", teksty={"C": t}))

    def _vyprav(self, vypr=(), dubli=()):
        """Тека зі скриптом (HERE) зі штучними таблицями виправлень."""
        h = self.t / "here"
        h.mkdir(exist_ok=True)
        (h / "ua_vypravlennia.csv").write_text("\ufeffid;dia;pole;bulo;znachennia;do_id;pidstava;dzherelo;data;skhvalyv\n" + "".join(
            f"{i};{dia};;;;{do};підстава;джерело;2026-12-20;{ok}\n" for i, dia, do, ok in vypr), encoding="utf-8")
        (h / "ua_dubli.csv").write_text("id;pidpys;pidstava;dzherelo;data;skhvalyv;kandydaty\n" + "".join(
            f"{i};{p};підстава;джерело;2026-12-20;{ok};\n" for i, p, ok in dubli), encoding="utf-8")
        return patch.object(P, "HERE", str(h))

    @staticmethod
    def _riadok(org, number, i, folder="3дп", date="25.03.2026"):
        return dict(org=org, number=number, date=date, about="суддя " + i, result="", qual_106="", folder=folder, id=i, title=i + ".docx", topics="")

    OK = "власник: погоджено 22.12.2026 (перший випуск)"

    def test_pomylkovyi_nomer_ne_vydaietsia(self):
        # № 342: «488/2дп/15-26» не існує — рішення ухвалила Третя палата
        rows = [self._riadok("2дп", "488/2дп/15-26", "X", "2дп"), self._riadok("3дп", "488/3дп/15-26", "Y"),
                self._riadok("", " 344/1дп/15-17 ", "Z", "1дп"), self._riadok("1дп", "1896-1/1дп/15-17", "W", "1дп")]
        with self._vyprav([("2дп:488/2дп/15-26", "perenapravyty", "3дп:488/3дп/15-26", self.OK), ("1дп:344/1дп/15-17", "perenapravyty", "1дп:1896-1/1дп/15-17", self.OK)]):
            o = self.zapusk("навантаження", rows=[dict(r) for r in rows])
            self.assertEqual(self.rez["vylucheno"], 2)
            self.assertNotIn("(id X)", o); self.assertNotIn("(id Z)", o)
            self.assertIn("№ 488/3дп/15-26 — суддя Y", o); self.assertIn("(id W)", o)
            self.assertIn("Вилучено рядків реєстру з помилковими реквізитами: 2 (2дп:488/2дп/15-26 → 3дп:488/3дп/15-26; 1дп:344/1дп/15-17 → 1дп:1896-1/1дп/15-17).", o)
            self.assertIn("у реєстрі 4; після фільтрів 2;", o)
            # справжнього запису в реєстрі немає — текст лишається, але без формули цитування
            o = self.zapusk("навантаження", rows=[dict(rows[0])])
            self.assertIn("ПОМИЛКОВИЙ НОМЕР", o); self.assertIn("справжній запис — 3дп:488/3дп/15-26", o)
            self.assertNotIn("2ДП, рішення від", o)
        with self._vyprav([("2дп:488/2дп/15-26", "perenapravyty", "3дп:488/3дп/15-26", "")]):     # не погоджено — не застосовується
            self.assertIn("(id X)", self.zapusk("навантаження", rows=[dict(r) for r in rows]))

    def test_dubl_nomera_za_tablytseiu(self):
        a, b = self._riadok("ВРП", "330/0/15-21", "A", "зміна", "11.02.2021"), self._riadok("ВРП", "330/0/15-21", "B", "скасування", "06.02.2021")
        with self._vyprav(dubli=[("ВРП:330/0/15-21", P.pidpys_riadka(a), self.OK)]):
            self.assertEqual(self.id_("навантаження", rows=[dict(a), dict(b)]), ["A"])
        with self._vyprav(dubli=[("ВРП:330/0/15-21", "0" * 12, self.OK)]):                         # вибраного рядка немає — нічого не вилучати
            self.assertEqual(sorted(self.id_("навантаження", rows=[dict(a), dict(b)])), ["A", "B"])

    def test_tablyts_nemaie_poperedzhennia(self):
        with patch.object(P, "HERE", str(self.t / "nemaie")):
            o = self.zapusk("навантаження")
        self.assertIn("⚠ Немає ua_vypravlennia.csv", o); self.assertIn("(id C)", o)

    def test_vypravlennia_yak_na_saiti(self):
        # справжні таблиці: підпис рядка й формат погодження — ті самі, що в ua_dysc.py; жоден хибний номер не лишається
        D = zavantazhyty("ua_dysc_vydacha", "ua_dysc.py")
        rows = list(csv.DictReader(open(os.path.join(P.HERE, "Реєстр_рішень_ВРП.csv"), encoding="utf-8")))
        self.assertEqual([P.pidpys_riadka(r) for r in rows], [D.pidpys_riadka(r) for r in rows])
        self.assertEqual(P.POHODZHENO.pattern.replace("(", "").replace(")", ""), D.R_POHODZHENO.pattern.replace("(", "").replace(")", ""))
        out, vyl = P.bez_pomylkovykh([dict(r) for r in rows])
        perenapr = {i for i in D.vypravlennia()[0] if not i.startswith("ВП ВС")}
        self.assertEqual({x for x, _ in vyl if " від " not in x}, perenapr)
        self.assertFalse([r for r in out if r.get("_pomylka")])
        self.assertFalse({f"{r['org']}:{r['number'].strip()}" for r in out} & perenapr)
        self.assertEqual(len(rows) - len(out), len(vyl))

    def test_vpvs_rozdil_i_prodovzhennia(self):
        t = "Доводи скаржника\n\n5. Скаржник вказує.\n\nНавантаження було надмірним.\n\nПозиція Великої Палати\n\n6. Навантаження не звільняє.\n\nКеруючись статтями\n\nНавантаження поза пунктом."
        rows = [dict(date="19.11.2026", case="990SCGC/31/26", provadzhennia="11-1сап26", id="V", title="v.docx", edrsr="777", result="відмовлено", qual_106="", topics="", subject="скарга")]
        o = self.zapusk("навантаження", "--context", "0", teksty={"V": t}, rows=rows, vpvs=True)
        self.assertIn("=== ВП ВС, постанова від 19.11.2026 у справі № 990SCGC/31/26 (провадження № 11-1сап26) [ЄДРСР 777] — скарга [відмовлено; ] (id V)\n"
                      "  [розділ: «Доводи скаржника»]\n  п. 5 (продовження): Навантаження було надмірним.\n  [розділ: «Позиція Великої Палати»]\n  п. 6: Навантаження не звільняє.\n", o)
        self.assertIn("  п. — (номер не розпізнано): Навантаження поза пунктом.", o)

    def test_vpvs_rekvizyty_reiestru(self):
        """Кілька записів реєстру з одним номером ЄДРСР; рядок без джерела тексту; постанова без файла — текст з ЄДРСР."""
        def ryad(**k):
            return dict(dict(date="19.11.2026", case="990SCGC/31/26", provadzhennia="11-1сап26", id="V", title="v.docx", edrsr="777", result="", qual_106="", topics="", subject=""), **k)
        def vydacha(*rr):
            with patch.object(P, "prefetch_edrsr", lambda rows: self.pobacheno.extend(rows)):
                self.pobacheno = []
                return self.zapusk("навантаження", "--context", "0", rows=list(rr), vpvs=True)
        o = vydacha(ryad(id=""), ryad(id="W", title="w.docx", case="990SСGC/31/26"))                 # «С» кирилицею — та сама справа
        self.assertIn("=== ВП ВС, постанова від 19.11.2026 у справі № 990SCGC/31/26 (провадження № 11-1сап26) [ЄДРСР 777]", o)
        self.assertIn("(id W)\n  інший запис реєстру з тим самим ЄДРСР: справа 990SСGC/31/26, провадження 11-1сап26, файл w.docx\n", o)
        self.assertEqual(o.count("\n=== "), 1)
        for pole, znach, opys in (("date", "20.11.2026", "дата 20.11.2026, справа 990SCGC/31/26, провадження 11-1сап26"), ("provadzhennia", "11-2сап26", "дата 19.11.2026, справа 990SCGC/31/26, "
                                  "провадження 11-2сап26"), ("case", "9901/1/26", "дата 19.11.2026, справа 9901/1/26, провадження 11-1сап26")):
            o = vydacha(ryad(), ryad(id="W", **{pole: znach}))
            self.assertIn(f"⚠ КОНФЛІКТ РЕКВІЗИТІВ: ЄДРСР 777 має в реєстрі кілька записів (дата 19.11.2026, справа 990SCGC/31/26, провадження 11-1сап26; {opys})", o)
            self.assertNotIn("постанова від", o)
        for k in ({"date": ""}, {"provadzhennia": ""}):                                              # порожнє поле — не розбіжність
            self.assertNotIn("КОНФЛІКТ", vydacha(ryad(), ryad(id="W", **k)))
        o = vydacha(ryad(), ryad(id="", edrsr="", title="nemaie.docx"), ryad(id="", edrsr="888"))
        self.assertIn("Пропущено 1 рядків без джерела тексту: nemaie.docx\n", o)
        self.assertEqual([r["edrsr"] for r in self.pobacheno], ["777", "888"])

    def test_nomery_punktiv(self):
        for bloky, ochik in ((["1. А", "2. Б", "2.1. В", "2.1. Г", "3. Д"], ["1", "2", "2.1", "", "3"]), (["5. А", "25. Б"], ["5", "25"]), (["5. А", "26. Б"], ["5", ""]),
                             (["12. А", "1. перший", "13. Б"], ["12", "", "13"]), (["7. А", "12.03.2024 подано", "8. Б"], ["7", "", "8"]), (["40. А", "41. Б"], ["40", "41"])):
            with self.subTest(bloky):
                self.assertEqual([n for n, _ in P.rozmityty(bloky)], ochik)
        self.assertEqual(P.paragraphs("12.  Текст\n    далі\n     3. елемент переліку\nновий абзац\n\n13. Б"),
                         [("12", "Текст далі 3. елемент переліку"), ("", "новий абзац"), ("13", "Б")])

    def test_zaholovok_i_rozdil(self):
        for t, z in (("ПОСТАНОВИЛА:", True), ("Позиція суду", True), ("Суд зазначив таке:", False), ("Довгий " * 30, False), ("Речення.", False), ("ОЦІНКА ДОВОДІВ СКАРЖНИКА:", True), ("ДОВГИЙ РЯДОК ВЕЛИКИМИ ЛІТЕРАМИ, ЩО ЗАКІНЧУЄТЬСЯ ДВОКРАПКОЮ, АЛЕ НЕ Є НАЗВОЮ:", False), ("Керуючись статтею 1, суд.", True)):
            self.assertEqual(P.zaholovok(t), z, t)
        ps = [("", "Доводи скаржника"), ("1", "А"), ("", "Рішення № 5"), ("2", "Б"), ("", "ВИСНОВКИ"), ("3", "Оцінка"), ("4", "В")]
        self.assertEqual([P.rozdil(ps, i) for i in (0, 1, 3, 6)], ["", "Доводи скаржника", "Доводи скаржника", "Доводи скаржника"])

    # --- завантаження
    def tekst(self, vmist, ext, konverter=b"", kod=0, curl=0, **row):
        def run(cmd, **kw):
            if cmd[0] == "curl":
                Path(cmd[cmd.index("-o") + 1]).write_bytes(vmist)
                return subprocess.CompletedProcess(cmd, curl, "403" if curl else "200", "")
            if cmd[0] == "soffice" and konverter:
                d = Path(cmd[cmd.index("--outdir") + 1]); d.mkdir(exist_ok=True)
                (d / (Path(cmd[-1]).stem + ".txt")).write_bytes(konverter)
            self.konverter = cmd[0]
            return subprocess.CompletedProcess(cmd, kod, konverter, b"")
        P.NEDOSTUPNI.clear()
        shutil.rmtree(self.t / "k", ignore_errors=True)
        with patch.object(P, "CACHE", str(self.t / "k")), patch.object(P.subprocess, "run", run):
            s = P.text_of({"id": "F", "title": "a" + ext, **row})
            povtor = P.text_of({"id": "F", "title": "a" + ext, **row}) if s else ""
        self.assertEqual(s, povtor)
        self.assertEqual(sorted(os.listdir(self.t / "k")), ["F.txt"] if s else [])                 # у кеші — лише текст
        return s, P.NEDOSTUPNI.get("F", "")

    def test_formaty_failiv(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("x", "y")
        ole = b"\xd0\xcf\x11\xe0" + bytes(20)
        for ext, vmist, konv in ((".docx", b.getvalue(), "pandoc"), (".pdf", b"%PDF-1.4", "pdftotext"), (".doc", ole, "soffice"), (".doc", b.getvalue(), "soffice"), (".rtf", b"{\\rtf1", "soffice")):
            with self.subTest(ext):
                self.assertEqual((self.tekst(vmist, ext, "1. Текст".encode())[0], self.konverter), ("1. Текст", konv))
                s, pr = self.tekst(vmist, ext, "1. Частина".encode(), kod=1)
                self.assertEqual((s, "код 1" in pr), ("", True), pr)
                self.assertEqual(self.tekst(vmist, ext, b" \n")[0], "")
                self.assertTrue(P.NEDOSTUPNI)
        for ext, vmist, slovo in ((".docx", b"PK", "не ZIP"), (".pdf", b"{\\rtf", "%PDF"), (".doc", b"%PDF", "невідомий формат"), (".rtf", b"%PDF", "RTF"), (".pdf", b"", "порожній"),
                                  (".pdf", b"  <!DOCTYPE html>", "HTML"), (".doc", b"<HTML>", "HTML")):
            with self.subTest(ext, slovo=slovo):
                s, pr = self.tekst(vmist, ext, b"text")
                self.assertEqual((s, slovo in pr), ("", True), pr)
        self.assertEqual(self.tekst(b"%PDF", ".pdf", b"x", curl=22), ("", "завантаження з Диска: curl 22, HTTP 403"))

    def test_odnochasne_zavantazhennia(self):
        """Інший процес, що завантажує той самий акт, не обрізає файл посеред конвертації (до 1.6.2 — спільний файл у кеші)."""
        povnyi = b"%PDF" + b"riadok\n" * 100
        faily = []

        def run(cmd, **kw):
            if cmd[0] == "curl":
                faily.append(Path(cmd[cmd.index("-o") + 1]))
                faily[-1].write_bytes(povnyi)
            elif len(faily) == 1:                                       # інший процес починає завантажувати той самий акт
                with patch.object(P.os, "getpid", lambda: 999), patch.object(P.subprocess, "run", lambda c, **k: (
                        Path(c[c.index("-o") + 1]).write_bytes(povnyi[:50]), subprocess.CompletedProcess(c, 28, "000", ""))[1]):
                    P.text_of({"id": "F", "title": "a.pdf"})
                return subprocess.CompletedProcess(cmd, 0, faily[0].read_bytes(), b"")
            return subprocess.CompletedProcess(cmd, 0, "200", "")
        with patch.object(P, "CACHE", str(self.t)), patch.object(P.subprocess, "run", run):
            self.assertEqual(P.text_of({"id": "F", "title": "a.pdf"}).count("riadok"), 100)

    def test_prefetch_edrsr(self):
        """Постанови без файла на Диску: тексти за doc_id; збій ЄДРСР і відсутній текст — у переліку недоступних."""
        rows = [{"title": f"ЄДРСР {i}", "date": "01.02.2025"} for i in (11, 12, 13)]
        for kod, tex, nedost in ((0, {"11": "Рядок  один\n\nРядок два\n", "12": " \n"}, {"12": "порожній текст ЄДРСР", "13": "ЄДРСР не повернув текст"}), (3, {}, None)):
            zapyty = []

            def run(cmd, **kw):
                zapyty.append(cmd[2:])
                if cmd[3] == "texts":
                    for i, x in tex.items():
                        (Path(cmd[cmd.index("--dir") + 1]) / f"{i}.txt").write_text(x, encoding="utf-8")
                return subprocess.CompletedProcess(cmd, kod, "", "рядок\nДСА не відповідає")
            P.NEDOSTUPNI.clear()
            k = self.t / str(kod)
            with patch.object(P, "CACHE", str(k)), patch.object(P.subprocess, "run", run):
                k.mkdir()
                P.prefetch_edrsr(rows)
                self.assertEqual(zapyty[0][zapyty[0].index("--id") + 1], "11,12,13")
                self.assertTrue(zapyty[0][zapyty[0].index("--years") + 1].startswith("2025-20"))
                teksty = [P.text_of(dict(r)) for r in rows]
            if nedost is None:
                self.assertEqual((teksty, len(zapyty)), (["", "", ""], 1))
                self.assertEqual(set(P.NEDOSTUPNI.values()), {"edrsr_vybirka.py doc: код 3; ДСА не відповідає"})
            else:
                self.assertEqual(teksty, ["Рядок один\n\nРядок два", "", ""])
                self.assertEqual({k_: v for k_, v in P.NEDOSTUPNI.items()}, nedost)


FRAH = [  # organ, номер, дата, рік, кваліфікація, результат, доля, теми, пункт, розділ, текст
    ("3дп", "300/3дп/15-26", "02.03.2026", "2026", "п. 1 «а»", "притягнуто", "змінено", "T01", "12", "otsinka", "суддя порушив розумні строки розгляду справи про адміністративне правопорушення щодо керування у стані сп'яніння"),
    ("ВП ВС", "990SCGC/5/25", "05.06.2025", "2025", "п. 19", "скасовано", "", "T02", "77", "otsinka", "строки розгляду скарги порушено"),
    ("ВРП", "10/0/15-24", "07.08.2024", "2024", "п. 2; п. 1", "залишено без змін", "", "T01 T02", "—", "rezoliutyvna", "строки"),
    ("3дп", "300/3дп/15-26", "02.03.2026", "2026", "п. 1 «а»", "притягнуто", "", "T01", "13", "vstanovyla", "строки розгляду справи судді встановлено палатою"),
    ("1дп", "11/1дп/15-23", "09.10.2023", "2023", "", "відмовлено", "", "", "4", "vstup", "суддя не позбавив права керування водія"),
    ("2дп", "22/2дп/15-23", "10.10.2023", "2023", "", "відмовлено", "", "", "9", "vstup", "суддя не позбавив права керування водія")]


@unittest.skipUnless(all(__import__("importlib.util").util.find_spec(x) for x in ("numpy", "bm25s", "Stemmer")), "потрібні numpy, bm25s, PyStemmer")
class SmyslVydacha(Tymchasova):
    @classmethod
    def setUpClass(cls):
        cls.m = zavantazhyty("smysl_vydacha", "smysl_poshuk.py")

    def setUp(self):
        super().setUp()
        self.addCleanup(self.kinets)
        self.r = self.t / "r"

    def kinets(self):
        for f in self.m._zamky.values():
            f.close()
        self.m._zamky.clear()

    def reliz(self, teka=None, **k):
        """Штучний реліз із FRAH; вектори: фрагмент i — уздовж осі i."""
        import numpy as np
        teka = teka or self.r
        meta = kontrol._smysl_reliz(self.m, teka, teg="indeks-1", teksty=[x[-1] for x in FRAH], vektory=np.eye(6), **k)
        p = teka / "fragmenty.jsonl.gz"
        with gzip.open(p, "wt", encoding="utf-8") as f:
            for i, x in enumerate(FRAH):
                f.write(json.dumps(dict(zip(("organ", "nomer", "data", "rik", "kvalif", "rezultat", "dolia_vrp", "temy", "punkt", "rozdil", "tekst"), x), id=f"f{i}", kliuch=x[1],
                                        posylannia="https://x/" + str(i)), ensure_ascii=False) + "\n")
        meta["fajly"][p.name]["sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
        (teka / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        return meta

    def poshuk(self, zapyt, *argv, q=None):
        """→ (stdout, JSON); q — вектор запиту замість моделі."""
        import numpy as np
        f = self.t / "o.json"
        with patch.object(self.m, "koduvaty", lambda z, d: np.array(q or [0] * 6, dtype=np.float32)), patch.object(self.m, "model_dir", lambda: ""):
            kod, out = kontrol._smysl_main(self.m, self.r, self.t / "k", [*argv, "--json", str(f), zapyt])
        self.assertIn(kod, (0, None), out)
        return out, json.loads(f.read_text(encoding="utf-8"))

    def test_rekvizyty_i_uryvok(self):
        self.reliz()
        o, d = self.poshuk("розумні строки сп'яніння", "--metod", "slova", "--n", "1", "--uryvok", "40")
        self.assertIn("Індекс indeks-1: 6 актів, 6 фрагментів", o)
        self.assertIn("\n1. 3ДП, рішення від 02.03.2026 № 300/3дп/15-26, п. 12 — кваліфікація п. 1 «а»; притягнуто; доля у ВРП: змінено\n   суддя порушив розумні строки розгляду …\n"
                      "   https://x/0\n", o)
        r = d["rezultaty"][0]
        self.assertEqual({k: r[k] for k in ("misce", "akt", "nomer", "data", "punkt", "rozdil", "tekst")},
                         {"misce": 1, "akt": "3ДП, рішення від 02.03.2026 № 300/3дп/15-26, п. 12", "nomer": "300/3дп/15-26", "data": "02.03.2026", "punkt": "12", "rozdil": "otsinka", "tekst": FRAH[0][-1]})
        akty = {x["nomer"] + x["punkt"]: x["akt"] for x in self.poshuk("строки", "--metod", "slova")[1]["rezultaty"]}
        self.assertEqual(akty["990SCGC/5/2577"], "ВП ВС, постанова від 05.06.2025 № 990SCGC/5/25, п. 77")
        self.assertEqual(akty["10/0/15-24—"], "ВРП, рішення від 07.08.2024 № 10/0/15-24, пункт без номера")
        self.assertIn("Нічого не знайдено", self.poshuk("немаєтакогослова", "--metod", "slova")[0])

    def test_filtry(self):
        self.reliz()
        for argv, ochik in (((), {0, 1, 2, 3}), (("--organ", "вп"), {1}), (("--organ", "врп"), {2}), (("--organ", "дп"), {0, 3}), (("--organ", "3дп,вп"), {0, 1, 3}), (("--vid", "2025"), {0, 1, 3}),
                            (("--do", "2025"), {1, 2}), (("--vid", "2025", "--do", "2025"), {1}), (("--kvalifikatsiia", "п. 1"), {0, 2, 3}), (("--rezultat", "Скасовано"), {1}), (("--tema", "t02"), {1, 2}),
                            (("--rozdil", "rezoliutyvna"), {2}), (("--organ", "1дп"), set())):
            for metod in ("slova", "perer"):
                with self.subTest(argv, metod=metod):
                    d = self.poshuk("строки", "--metod", metod, *argv, q=[1, 0, 0, 0, 0, 0])[1]
                    self.assertEqual({int(x["id"][1:]) for x in d["rezultaty"]}, ochik)

    def test_zapys_koda_pidstavy(self):
        """Зовнішній аудит 26.12.2026, № 5: інший запис того самого коду — та сама видача; невідомий код — зупинка, а не нуль."""
        self.reliz()
        def ids(kod):
            return {int(x["id"][1:]) for x in self.poshuk("строки", "--metod", "slova", "--kvalifikatsiia", kod)[1]["rezultaty"]}
        for k, inshi in (("п. 1", ("п.1", "пункт 1", "1")), ("п. 1 «а»", ("п.1а", 'п. 1 "а"')), ("п. 19", ("п.19", "19"))):
            for x in inshi:
                with self.subTest(x):
                    self.assertTrue(ids(k))
                    self.assertEqual(ids(x), ids(k))
        for k in ("п. 7", "7", "строки"):
            with self.subTest(k), self.assertRaises(SystemExit) as e:
                kod, _ = kontrol._smysl_main(self.m, self.r, self.t / "k", ["--metod", "slova", "--kvalifikatsiia", k, "строки"])
                raise SystemExit(kod)
            self.assertIn("такої підстави в індексі немає. Є: п. 1, п. 1 «а», п. 2", str(e.exception.code))

    def test_zvirena_pidstava(self):
        """№ 433: --kvalifikatsiia і видача — за таблицею звіреної підстави, як у praktyka_poshuk.py; кеш індексу не змінюється."""
        self.reliz()
        tabl = self.t / "zvirena.csv"
        def tablytsia(*riadky):
            polia = ["number", "date", "qual_zvirena", "obsiah", "rezultat"]
            with open(tabl, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow(polia)
                w.writerows(riadky)
        def ids(kod):
            o, d = self.poshuk("строки", "--metod", "slova", "--kvalifikatsiia", kod)
            return o, d, {int(x["id"][1:]) for x in d["rezultaty"]}
        with patch.object(self.m, "ZVIRENA", str(tabl)):
            tablytsia()
            bulo = {x: ids(x)[2] for x in ("п. 1", "п. 2")}
            self.assertEqual(bulo["п. 1"], {0, 2, 3})
            nomer, data = FRAH[0][1], FRAH[0][2]
            tablytsia((nomer, data, "п. 2", "усі пункти", ""))
            o, d, z = ids("п. 2")
            self.assertEqual(z, bulo["п. 2"] | {0, 3})                                                      # обидва фрагменти акта
            self.assertIn("кваліфікація п. 2; звірено за текстом;", o)
            self.assertRegex(o, r"Підстава «п. 2»: в індексі \d+ актів .*звірено за текстом — 1;")
            self.assertEqual({x["pidstava_zvirka"] for x in d["rezultaty"] if x["nomer"] == nomer}, {"звірено за текстом"})
            self.assertEqual(d["vidtvoriuvanist"]["zvirena_pidstava"]["aktiv"], 1)
            self.assertEqual(ids("п. 1")[2], bulo["п. 1"] - {0, 3})
            tablytsia((nomer, data, "п. 2", "лише п. 2", ""))                                               # інші коди — з індексу і не звірені
            o, d, z = ids("п. 1")
            self.assertEqual(z, bulo["п. 1"])
            self.assertIn("п. 2 звірено за текстом", o)
            self.assertIn("звірено за текстом — 0;", o)
            tablytsia((nomer, "01.01.2020", "п. 2", "усі пункти", ""))                                      # інша дата — інший акт
            self.assertEqual(ids("п. 2")[2], bulo["п. 2"])
            tabl.unlink()
            _, d, z = ids("п. 1")
            self.assertEqual((z, d["vidtvoriuvanist"]["zvirena_pidstava"]), (bulo["п. 1"], None))

    def test_metody_i_poriadok(self):
        self.reliz()
        q = [0.1, 0.9, 0.2, 0.3, 0.05, 0.05]
        def ids(*a): return [x["id"] for x in self.poshuk("строки", *a, q=q)[1]["rezultaty"]]
        self.assertEqual(ids("--metod", "vektory", "--shtraf", "0"), ["f1", "f3", "f2", "f0", "f4"])           # f5 — той самий текст, що f4
        self.assertEqual(ids("--metod", "perer", "--shtraf", "0"), ["f1", "f3", "f2", "f0"])
        d = self.poshuk("строки", "--metod", "vektory", "--shtraf", "0", "--po-rishenniu", q=q)[1]["rezultaty"]
        self.assertEqual([x["nomer"] for x in d], ["990SCGC/5/25", "300/3дп/15-26", "10/0/15-24", "11/1дп/15-23"])  # один акт — один раз
        self.assertEqual((d[1]["punkt"], d[3]["takozh_u"]), ("13", ["22/2дп/15-23"]))
        d = self.poshuk("строки", "--metod", "rrf", q=q)[1]["rezultaty"]
        for x in d:
            k = x["komponenty"]
            self.assertAlmostEqual(k["bal"], (1 / (60 + k["rang_bm25"]) if k["rang_bm25"] else 0) + 1 / (60 + k["rang_vektor"]), 8)
            self.assertAlmostEqual(k["bal_vektora"], k["bal_vektora_syryi"] - k["shtraf"], 5)
            self.assertAlmostEqual(k["bal_vektora_syryi"], q[int(x["id"][1:])], 4)
            self.assertAlmostEqual(k["shtraf"], 0.06 * (30 - k["sliv"]) / 30, 5)
        self.assertEqual(d, sorted(d, key=lambda x: (-x["komponenty"]["bal"], x["komponenty"]["fragment"])))

    def test_rozbir(self):
        self.reliz()
        o, d = self.poshuk("строки", "--metod", "vektory", "--shtraf", "0", "--rozbir", "300/3дп/15-26", "--rozbir", "22/2дп/15-23", "--rozbir", "1/1", q=[0.1, 0.9, 0.2, 0.3, 0.05, 0.05])
        a, b, c = d["rozbir"]
        self.assertEqual((a["fragmentiv_akta"], a["misce_za_nomerom"], [(k["id"], k["misce_do_zghortannia"], k["misce_fragmenta"], k["misce_akta"]) for k in a["naikrashchi"]]),
                         (2, 2, [("f3", 2, 2, 2), ("f0", 4, 4, None)]))
        self.assertEqual((b["misce_za_nomerom"], b["naikrashchi"][0]["zghornuto_v"]), (None, {"fragment": 4, "nomer": "11/1дп/15-23", "punkt": "4"}))
        self.assertEqual(c["stan"], "акта немає в індексі")
        self.assertIn("22/2дп/15-23: фрагментів 1, серед кандидатів злиття 1; місце за першою появою номера — поза видачею", o)

    def test_porivniaty_kod_i_povidomlennia(self):
        """--porivniaty: той самий результат — код 0; інший ранг, бал понад допуск чи склад — код 1; версія — лише довідково."""
        self.reliz()
        self.poshuk("строки", "--metod", "slova")
        a, b = self.t / "o.json", self.t / "b.json"
        dob = json.loads(a.read_text(encoding="utf-8"))

        def por(zmina):
            d = json.loads(json.dumps(dob))
            zmina(d)
            b.write_text(json.dumps(d), encoding="utf-8")
            o = io.StringIO()
            with patch.object(sys, "argv", ["x", "--porivniaty", str(a), str(b)]), contextlib.redirect_stdout(o):
                return self.m.main(), o.getvalue()
        self.assertEqual(por(lambda d: None), (0, "Стабільні частини збігаються.\n"))
        self.assertEqual(por(lambda d: d["nestabilne"].update(chas_s=99))[0], 0)
        r = por(lambda d: d["vidtvoriuvanist"].update(skrypt="0.0"))
        self.assertEqual((r[0], f"Довідково: версія скрипта: {self.m.VERSIIA} ≠ 0.0" in r[1]), (0, True), r[1])
        self.assertIn("Довідково: бібліотеки", por(lambda d: d["vidtvoriuvanist"].update(biblioteky={}))[1])
        for zmina in (lambda d: d["rezultaty"].reverse(), lambda d: d["rezultaty"].pop(), lambda d: d["rezultaty"][0].update(punkt="99"), lambda d: d["rezultaty"][0].update(data="01.01.2020"),
                      lambda d: d["rezultaty"][0]["komponenty"].update(bal_bm25=0.5), lambda d: d["rezultaty"][0]["komponenty"].update(rang_bm25=9), lambda d: d.pop("vidtvoriuvanist")):
            kod, o = por(zmina)
            self.assertEqual((kod, "Стабільні частини збігаються" in o), (1, False), o)

    def test_komplekt_ne_do_skrypta(self):
        """Інша токенізація чи кількість векторів, ніж фрагментів, — зупинка, а не хибне зіставлення."""
        import numpy as np
        meta = self.reliz()
        with patch.object(self.m, "CACHE", str(self.t / "k")):
            with self.assertRaisesRegex(SystemExit, "Токенізація індексу"):
                self.m.Indeks(str(self.r), {**meta, "tokenizatsiia": "інша"})
            np.save(self.r / "vektory_bge_m3.npy", np.eye(5, 6, dtype=np.float16))
            with self.assertRaisesRegex(SystemExit, "Кількість векторів не збігається"):
                self.m.Indeks(str(self.r), meta)

    def test_model_lyshe_z_sha(self):
        """Файл моделі запиту береться лише з очікуваним SHA-256 — з мережі, з кешу й із SDI_POSHUK_MODEL."""
        sha = hashlib.sha256(b"model").hexdigest()
        viddaie, zapyty = [b"model"], []

        def run(cmd, **k):
            zapyty.append(cmd[-1])
            Path(cmd[cmd.index("-o") + 1]).write_bytes(viddaie[0])
            return subprocess.CompletedProcess(cmd, 0)
        sered = {k: v for k, v in os.environ.items() if k != "SDI_POSHUK_MODEL"}
        with patch.object(self.m, "MODEL_FILES", {"m.onnx": sha}), patch.object(self.m, "CACHE", str(self.t)), patch.object(self.m.subprocess, "run", run), patch.dict(os.environ, sered, clear=True), \
                contextlib.redirect_stderr(io.StringIO()):
            f = self.t / "bge-m3-onnx" / "m.onnx"
            viddaie[0] = b"inshyi"
            with self.assertRaisesRegex(SystemExit, "контрольна сума не збігається"):
                self.m.model_dir()
            self.assertEqual([x.name for x in f.parent.iterdir() if not x.name.endswith(".lock")], [])
            viddaie[0] = b"model"
            for _ in range(2):
                self.assertEqual(self.m.model_dir(), str(f.parent))
            self.assertEqual(len(zapyty), 2)
            f.write_bytes(b"zipsovano")
            self.m.model_dir()
            self.assertEqual((f.read_bytes(), len(zapyty)), (b"model", 3))
            os.environ["SDI_POSHUK_MODEL"] = str(f.parent)
            self.assertEqual(self.m.model_dir(), str(f.parent))
            f.write_bytes(b"zipsovano")
            with self.assertRaisesRegex(SystemExit, r"не збігаються з ревізією .*m\.onnx"):
                self.m.model_dir()

    # --- службовий JSON і похідний кеш (1.2.4)
    def neprydatni_meta(self, meta):
        f, n = meta["fajly"], "vektory_bge_m3.npy"
        yield from (("рядок", '"text"'), ("число", "3"), ("true", "true"), ("список", "[1]"), ("null", "null"), ("порожній", ""), ("обрізаний", '{"teg"'), ("порожній словник", "{}"))
        for nazva, fajly in (("fajly рядок", " ".join(f)), ("fajly число", 5), ("fajly список", list(f)), ("запис рядок", {**f, n: "x"}), ("запис число", {**f, n: 1}), ("запис список", {**f, n: ["x"]})):
            yield nazva, json.dumps({**meta, "fajly": fajly})

    def test_meta_sdi_poshuk_dir(self):
        """SDI_POSHUK_DIR: meta.json не зі словником чи з частинами не того типу — зупинка з назвою теки, а не AttributeError."""
        meta = self.reliz()
        for nazva, vmist in self.neprydatni_meta(meta):
            with self.subTest(nazva):
                (self.r / "meta.json").write_text(vmist, encoding="utf-8")
                with patch.object(self.m, "CACHE", str(self.t / "k")), patch.dict(os.environ, SDI_POSHUK_DIR=str(self.r)), self.assertRaises(SystemExit) as e:
                    self.m.indeks()
                self.assertTrue(str(e.exception.code).startswith(f"SDI_POSHUK_DIR={self.r}: "), e.exception.code)

    def test_meta_relizu_i_keshu(self):
        """meta.json релізу не того типу — попередній комплект із попередженням (без нього — зупинка); meta.json у кеші — відновлюється."""
        meta = self.reliz()
        zlyi = self.t / "zlyi"
        self.reliz(zlyi)
        for nazva, vmist in self.neprydatni_meta({**meta, "teg": "indeks-2"}):
            (zlyi / "meta.json").write_text(vmist, encoding="utf-8")
            for ye in (False, True):
                with self.subTest(nazva, ye_poperednii=ye):
                    shutil.rmtree(self.t / "k", ignore_errors=True)
                    g = kontrol._GhRelizy({"indeks-1": str(self.r), "indeks-2": str(zlyi)}, "indeks-1")
                    d1 = kontrol._smysl_vyklyk(self.m, g, self.t / "k")[0] if ye else None
                    self.kinets()
                    g.latest = "indeks-2"
                    d, m, log = kontrol._smysl_vyklyk(self.m, g, self.t / "k")
                    self.kinets()
                    if ye:
                        self.assertEqual((d, m["teg"], "не активовано" in log), (d1, "indeks-1", True), log)
                        Path(d, "meta.json").write_text(vmist, encoding="utf-8")
                        for merezha in (False, True):
                            g.latest = "indeks-1"
                            gh, g.gh = g.gh, g.gh if merezha else lambda *a: (_ for _ in ()).throw(RuntimeError("немає мережі"))
                            d, m, log = kontrol._smysl_vyklyk(self.m, g, self.t / "k")
                            g.gh = gh
                            self.kinets()
                            self.assertTrue(d and m == meta and kontrol._sha_teky(d, meta), log)
                    else:
                        self.assertIsNone(d)
                        self.assertIn("SystemExit: Індекс indeks-2 не завантажено", log)

    def test_pokhidnyi_kesh_obirvano(self):
        """Порожній, обрізаний чи зниклий похідний файл (втрата живлення) — збирається знову з перевірених файлів релізу."""
        self.reliz()
        dobre = self.poshuk("строки", "--metod", "slova")[1]["rezultaty"]
        self.kinets()
        k = next((self.t / "k" / "pokhidne").iterdir())
        for f, vmist in ((f, v) for f in ("fragmenty.pkl", "bm25_stem/params.index.json", "bm25_stem/data.csc.index.npy", "bm25_stem/vocab.index.json") for v in (b"", None, "nemaie")):
            with self.subTest(f, vmist=vmist):
                b = (k / f).read_bytes()
                (k / f).unlink() if vmist == "nemaie" else (k / f).write_bytes(b[:len(b) // 2] if vmist is None else vmist)
                self.assertEqual(self.poshuk("строки", "--metod", "slova")[1]["rezultaty"], dobre)
                self.kinets()
                self.assertGreater((k / f).stat().st_size, 0)
        shutil.rmtree(k / "bm25_stem")
        self.assertEqual(self.poshuk("строки", "--metod", "slova")[1]["rezultaty"], dobre)


if __name__ == "__main__":
    unittest.main()
