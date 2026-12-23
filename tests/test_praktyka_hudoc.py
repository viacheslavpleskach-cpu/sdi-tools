"""Видача hudoc.py на штучних даних: номери й тексти пунктів, пара «оригінал — переклад», реквізити реєстру, фільтри, стан
виконання, попередження про неповноту й старий індекс, кеш після обриву запису.

Автор: В'ячеслав Плескач. 22.12.2026. Без мережі. Самоперевірка після аудиту практики: місця, де вада в коді дала б хибну
цитату, номер пункту, реквізит або стару базу без попередження, а жоден тест її не помічав. Класи мають у назві «Hudoc», тож їх
запускає і espl-hudoc (tests/testy.sh). Справи, назви й тексти вигадані.
"""
import contextlib
import csv
import gzip
import io
import json
import multiprocessing
import os
import re
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_praktyka import AudytRaund5HudocKesh, hudoc  # noqa: E402

DALI = " The Court reiterates the general principles of its case-law, which are well established and apply here."
DALI_U = " Суд повторює загальні принципи своєї практики, які є усталеними і застосовуються в цій справі."
MIN = "[Ukrainian Translation] by the Ministry of Justice of Ukraine"
POCH = "<p>Delivers the following judgment, which was adopted on that date:</p>"
POCH_U = "<p>СПРАВА «ІВАНЕНКО ПРОТИ УКРАЇНИ» (CASE OF IVANENKO v. UKRAINE)</p><p>постановляє таке рішення:</p>"


def html(*abz, poch=POCH):
    return poch + "".join(f"<p>{t}</p>" for t in abz)


def dok(itemid, **k):
    r = dict.fromkeys(hudoc.POLIA_ECHR, "")
    r.update(itemid=itemid, docname="CASE OF IVANENKO v. UKRAINE", doctype="HEJUD", languageisocode="ENG", appno="100/10;200/11", respondent="UKR", importance="2",
             kpdate="2020-03-05T00:00:00", createddate="2020-03-06T00:00:00", ecli="ECLI:CE:ECHR:2020:0305JUD000010010", article="6;6-1", violation="6;6-1", nonviolation="",
             conclusion="Violation of Article 6 - Right to a fair trial (Article 6-1 - Fair hearing)", documentcollectionid2="CASELAW;JUDGMENTS;CHAMBER;ENG", separateopinion="FALSE")
    return {**r, **k}


class _Vydacha(unittest.TestCase):
    """Штучний індекс: DOKY → sqlite; TEKSTY — відповіді конвертера HUDOC; API — записи, які «HUDOC» віддає на запит."""
    META = {"zibrano": time.strftime("%Y-%m-%dT00:00:00Z"), "echr": 5}

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)
        self.api, self.zapyty, self.teksty, self.meta, self.exec_ = [], [], {}, dict(self.META), []

    def baza(self, *doky, pozn=()):
        self.db = str(self.t / "h.sqlite")
        Path(self.db).unlink(missing_ok=True)
        c = sqlite3.connect(self.db)
        for tabl, polia, rows in (("echr", hudoc.POLIA_ECHR, doky), ("exec", hudoc.POLIA_EXEC, self.exec_), ("pozn_perekladiv", hudoc.POZN_POLIA, pozn)):
            c.execute(f"CREATE TABLE {tabl} ({', '.join(p + ' TEXT' for p in polia)})")
            c.executemany(f"INSERT INTO {tabl} VALUES ({','.join('?' * len(polia))})", [[r.get(p, "") for p in polia] for r in rows])
        c.commit()
        c.close()

    def zapyt(self, url, tekst=False, bajty=False, sproby=4):
        self.zapyty.append(hudoc.urllib.parse.unquote(url))
        if self.api is None:
            raise SystemExit("HUDOC: HTTP 503")
        if tekst:
            return self.teksty.get(re.search(r"id=([\w-]+)", url).group(1), "")
        return {"resultcount": len(self.api), "results": [{"columns": r} for r in self.api]} if "/results?" in url else []

    def main(self, *argv, db=True):
        """→ (stdout, stderr); зупинка SystemExit — у кінці stderr."""
        o, e = io.StringIO(), io.StringIO()
        db = self.db if db else None
        sl = {"echr": {"OriginatingBody": {"23": {"nazva": "Fifth Section"}}, "ECHR Keywords": {"445": {"nazva": "(Art. 6) Right to a fair trial"}}},
              "exec": {"Supervision": {"E": {"nazva": "Enhanced"}}, "Document Type": {"AP": {"nazva": "Action plan"}}, "ThemeDomain": {"T1": {"nazva": "Fair trial"}}}}
        with patch.object(hudoc, "zapyt", self.zapyt), patch.object(hudoc, "onovyty_indeks", lambda **k: db), patch.object(hudoc, "indeks_db", lambda: db), \
                patch.object(hudoc, "indeks_meta", lambda: self.meta), patch.object(hudoc, "slovnyky", lambda **k: sl), patch.object(hudoc, "KESH", str(self.t / "k")), \
                patch.object(hudoc.sys, "argv", ["hudoc.py", *argv]), contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
            try:
                hudoc.main()
            except SystemExit as x:
                e.write(f"\nзупинка: {x}")
        return o.getvalue(), e.getvalue()

    def reiestr(self, *argv, **k):
        f = self.t / "r.tsv"
        f.unlink(missing_ok=True)
        _, e = self.main(*argv, "--vyvid", str(f), **k)
        if not f.exists():
            return [], e
        with open(f, encoding="utf-8") as fo:
            return list(csv.DictReader(fo, delimiter="\t")), e


class HudocVydachaPunkt(_Vydacha):
    def test_punkty_z_perekladom(self):
        self.baza(dok("001-1"), dok("001-2", docname="CASE OF IVANENKO v. UKRAINE - " + MIN, doctype="HJUDUKR", languageisocode="UKR"),
                  pozn=[{"itemid": "001-2", "punktiv": "4", "vypravleni": "3«3O»", "pereviryno": "2026-12-20"}])
        self.teksty = {"001-1": html("THE FACTS", *(f"{n}. Fact {n}.{DALI}" for n in range(1, 4)), "THE LAW", f"4. Law four.{DALI}", "(a) sub-item of four;", f"5. Law five.{DALI}"),
                       "001-2": html("ФАКТИ", *(f"{n}. Факт {n}.{DALI_U}" for n in range(1, 4)), "ПРАВО", f"4. Право чотири.{DALI_U}", poch=POCH_U)}
        o, _ = self.main("punkt", "001-1", "2-3,5", "--pereklad")
        self.assertIn("# Переклад: 001-2 — переклад Мін'юсту / Офісу Уповноваженого (the Ministry of Justice of Ukraine)".replace("(the ", "("), o)
        self.assertIn("назва: «Іваненко проти України»", o)
        self.assertIn("(таблиця індексу, перевірено 2026-12-20): виправлені номери: § 3 (у джерелі «3O»)", o)
        self.assertEqual(re.findall(r"^(§ \d+|--- укр\. § \d+)", o, re.M), ["§ 2", "--- укр. § 2", "§ 3", "--- укр. § 3", "§ 5", "--- укр. § 5"])
        self.assertIn(f"\n§ 2  [THE FACTS]\nFact 2.{DALI}\n--- укр. § 2:\nФакт 2.{DALI_U}\n", o)
        self.assertIn(f"\n§ 5  [THE LAW]\nLaw five.{DALI}\n--- укр. § 5: окремого пункту в перекладі немає (номер пропущено) — найімовірніше, його текст у кінці § 4 перекладу:\n"
                      f"Право чотири.{DALI_U}\n", o)
        self.assertTrue(o.rstrip().endswith("Джерело: https://hudoc.echr.coe.int/eng?i=001-1"))
        o, _ = self.main("punkt", "001-1", "4", "--pereklad")
        self.assertIn(f"Law four.{DALI}\n(a) sub-item of four;\n--- укр. § 4:", o)
        self.assertIn("# увага: сусідні §§ 5 є лише в оригіналі — межі пункту звірити обома мовами.", o)
        self.assertNotIn("увага: сусідні", self.main("punkt", "001-1", "2", "--pereklad")[0])
        o, _ = self.main("punkt", "001-1", "9")
        self.assertIn("Пунктів 9 у основному тексті не знайдено", o)
        self.assertNotIn("Переклад", o)

    def test_dubl_i_propusk_nomera(self):
        self.baza(dok("001-1"), dok("001-2", docname="CASE OF IVANENKO v. UKRAINE - " + MIN, doctype="HJUDUKR", languageisocode="UKR"))
        self.teksty = {"001-1": html(f"1. A.{DALI}", f"2. B.{DALI}", f"2. B-bis.{DALI}", f"3. C.{DALI}", f"5. E.{DALI}"),
                       "001-2": html(f"1. А.{DALI_U}", f"2. Б.{DALI_U}", f"3. В.{DALI_U}", f"4. Г.{DALI_U}", f"5. Д.{DALI_U}", poch=POCH_U)}
        o, _ = self.main("punkt", "001-1", "2", "--pereklad")
        self.assertEqual(len(re.findall(r"^§ 2 .*\n#   увага: дубль номера: у джерелі кілька абзаців № 2", o, re.M)), 2)
        self.assertEqual(o.count("автоматичну пару не створено — дубль номера в оригіналі; кандидати перекладу:\n    [кандидат]\nБ."), 2)
        o, _ = self.main("punkt", "001-1", "4", "--pereklad")
        self.assertIn(f"\n# § 4 у тексті немає окремим пунктом (номер пропущено в джерелі) — найімовірніше, його текст у кінці § 3; перевірте за оригіналом.\n\n§ 3  [Шапка]\nC.{DALI}\n", o)
        self.assertIn("сусідні §§ 4 є лише в перекладі", o)
        self.assertIn("#   увага: перед цим пунктом у джерелі немає № 4\n", self.main("punkt", "001-1", "5")[0])
        self.teksty = {"001-2": self.teksty["001-1"], "001-1": self.teksty["001-2"]}
        hudoc.shutil.rmtree(self.t / "k")
        self.assertIn("дубль номера в перекладі; кандидати перекладу:\n    [кандидат]\n    увага: дубль номера", self.main("punkt", "001-1", "2", "--pereklad")[0])

    def test_okremi_dumky(self):
        self.baza(dok("001-1"))
        self.teksty = {"001-1": html(f"1. A.{DALI}", "PARTLY DISSENTING OPINION OF JUDGE FIRST", f"1. First one.{DALI}", f"2. First two.{DALI}", "CONCURRING OPINION OF JUDGE SECOND",
                                     f"1. Second one.{DALI}", "APPENDIX", f"1. Row.{DALI}")}
        o, _ = self.main("punkt", "001-1", "1", "--dumka")
        self.assertEqual(re.findall(r"^§ 1  \[(.*?)\] \[(.*?)\]\n(\w+ \w+)", o, re.M), [(x, x, t) for x, t in (
            ("PARTLY DISSENTING OPINION OF JUDGE FIRST", "First one"), ("CONCURRING OPINION OF JUDGE SECOND", "Second one"))])
        self.assertEqual(re.findall(r"^§ .*\n(\w+)", self.main("punkt", "001-1", "1")[0], re.M), ["A"])
        self.assertIn("Пунктів 7 у окремих думках не знайдено", self.main("punkt", "001-1", "7", "--dumka")[0])

    def test_pereklad_ne_obrano(self):
        t = {"001-1": html(f"1. A.{DALI}")}
        for inshi, slova in (((), "Повного українського перекладу цього акта в HUDOC немає"),
                             ((dok("001-3", docname="CASE OF IVANENKO v. UKRAINE - [Ukrainian Translation] summary by the Ministry of Justice of Ukraine", doctype="CLINUKR", languageisocode="UKR"),),
                              "Повного українського перекладу цього акта в HUDOC немає"),
                             (tuple(dok(f"001-{i}", docname="CASE OF IVANENKO v. UKRAINE - " + MIN, doctype="HJUDUKR", languageisocode="UKR") for i in (4, 5)),
                              "Перекладу автоматично не обрано: кілька документів"),
                             ((dok("001-6", docname="CASE OF IVANENKO v. UKRAINE - " + MIN, doctype="HDECUKR", languageisocode="UKR", ecli="", kpdate="2018-01-01T00:00:00"),),
                              "Повного українського перекладу цього акта в HUDOC немає")):
            with self.subTest(slova, inshi=[x["itemid"] for x in inshi]):
                self.baza(dok("001-1"), *inshi)
                self.teksty = t
                o, _ = self.main("punkt", "001-1", "1", "--pereklad")
                self.assertIn(slova, o)
                self.assertNotIn("--- укр.", o)
        self.baza()
        self.assertIn("# Метаданих 001-1 не знайдено — переклад не підбирається.", self.main("punkt", "001-1", "1", "--pereklad")[0])

    def test_dumky_z_perekladom(self):
        """Пункти окремих думок зіставляються лише за однакової кількості думок в оригіналі й перекладі."""
        self.baza(dok("001-1"), dok("001-2", docname="CASE OF IVANENKO v. UKRAINE - " + MIN, doctype="HJUDUKR", languageisocode="UKR"))
        dumka = ("ОКРЕМА ДУМКА СУДДІ ПЕРШОГО", f"1. Думка перша.{DALI_U}")
        en = html(f"1. A.{DALI}", "DISSENTING OPINION OF JUDGE FIRST", f"1. First one.{DALI}", "CONCURRING OPINION OF JUDGE SECOND", f"1. Second one.{DALI}")
        for dod, para in (((), False), (("ОКРЕМА ДУМКА СУДДІ ДРУГОГО", f"1. Думка друга.{DALI_U}"), True)):
            with self.subTest(para=para):
                hudoc.shutil.rmtree(self.t / "k", ignore_errors=True)
                self.teksty = {"001-1": en, "001-2": html(f"1. А.{DALI_U}", *dumka, *dod, poch=POCH_U)}
                o = self.main("punkt", "001-1", "1", "--dumka", "--pereklad")[0]
                self.assertEqual("# Окремих думок в оригіналі 2, у перекладі 1 — пункти думок не зіставлено." in o, not para)
                self.assertEqual(re.findall(r"^(First|Second|Думка \w+)", o, re.M), ["First", "Думка перша", "Second", "Думка друга"] if para else ["First", "Second"])
                self.assertIn(f"--- укр. § 1:\nА.{DALI_U}", self.main("punkt", "001-1", "1", "--pereklad")[0])

    def test_para_toi_samyi_akt(self):
        """Пара — лише той самий акт: ECLI (а без нього — дата й вид); рішення й ухвала однієї справи не змішуються."""
        def u(i="B", ecli="E1", data="2020-03-05", typ="HJUDUKR", nazva="CASE X - " + MIN):
            return hudoc.klasyfikuvaty_pereklad(dict(itemid=i, ecli=ecli, kpdate=data, doctype=typ, docname=nazva))
        m = dict(itemid="A", ecli="E1", kpdate="2020-03-05T00:00:00", doctype="HEJUD")
        bez = {**m, "ecli": ""}
        for orig, pp, ochik in ((m, [u()], "B"), (m, [u(ecli="")], "B"), (m, [u(ecli="", data="2020-03-06")], None), (m, [u(ecli="", typ="HDECUKR")], None), (m, [u(ecli="E2")], None),
                                (m, [u(data="2019-01-01")], None), (m, [u(typ="HDECUKR")], None), (m, [u(typ="")], "B"), (bez, [u(ecli="")], "B"), (bez, [u(data="2020-03-06")], None),
                                (bez, [u(typ="HDECUKR")], None), ({**bez, "kpdate": ""}, [u()], None), ({**bez, "doctype": ""}, [u()], None), (m, [u("A")], None),
                                (m, [u("C", nazva="CASE X - [Ukrainian Translation] by Somebody"), u()], "B"), (m, [u("C", nazva="CASE X - [Ukrainian Translation] by Somebody")], "C")):
            with self.subTest(orig=orig, pp=[(x["itemid"], x["ecli"], x["data"], x["typ"]) for x in pp]):
                r = hudoc.vybraty_pereklad(orig, pp)
                self.assertEqual(r[0] and r[0]["itemid"], ochik)
                self.assertTrue(r[0] or r[1])
        self.assertIn("документи невизначеного виду N — перевірити вручну", hudoc.vybraty_pereklad(m, [u("N", nazva="CASE X")])[1])

    def test_nazva_ukr(self):
        for shapka, tilo, ochik in (("СПРАВА «О’НІЛ ПРОТИ УКРАЇНИ» (CASE OF X)", "У справі «О’Ніл проти України» Суд", "О’Ніл проти України"),
                                    ("СПРАВА «ІВАНЕНКО ТА ІНШІ</p><p>ПРОТИ УКРАЇНИ»", "", "Іваненко та інші проти України"),
                                    ("Рішення", "", ""), ("У справі «Перша проти Другої»", "", "Перша проти Другої")):
            with self.subTest(shapka):
                p = hudoc.rozibraty(f"<p>{shapka}</p><p>постановляє таке рішення:</p><p>1. {tilo}{DALI_U}</p>")
                with patch.object(hudoc, "tekst", lambda x: p):
                    self.assertEqual(hudoc.nazva_ukr("x"), ochik)

    def test_grep(self):
        self.baza(dok("001-1"))
        self.teksty = {"001-1": html("THE FACTS", f"1. Alpha needle beta.{DALI}", "THE LAW", f"2. Gamma needle delta.{DALI}", "DISSENTING OPINION OF JUDGE X", f"1. Needle in opinion.{DALI}")}
        rows, e = self.reiestr("grep", "needle", "001-1", "--kontekst", "6")
        self.assertEqual([(r["punkt"], r["rozdil"], r["fragment"]) for r in rows], [("1", "THE FACTS", "Alpha needle beta.…"), ("2", "THE LAW", "Gamma needle delta…")])
        self.assertIn("Збігів 2 у 1 з 1 документів", e)
        self.assertEqual([r["punkt"] for r in self.reiestr("grep", "needle", "001-1", "--rozdil", "LAW")[0]], ["2"])
        rows = self.reiestr("grep", "needle", "001-1", "--dumky")[0]
        self.assertEqual([(r["punkt"], r["chastyna"]) for r in rows], [("1", "osnovna"), ("2", "osnovna"), ("1", "dumka")])

    def test_struktura(self):
        self.baza()
        self.teksty = {"001-1": html("THE FACTS", f"1. A.{DALI}", f"2. B.{DALI}", f"2. B.{DALI}", "THE LAW", f"3O. C.{DALI}".replace("3O", "3"), f"5. E.{DALI}", "DISSENTING OPINION OF JUDGE X", f"1. N.{DALI}")}
        o, _ = self.main("struktura", "001-1")
        self.assertIn("пунктів основного тексту 4 різних номерів (записів 5; 1–5); пропущені номери: [4]; окремих думок: 1\n  дублі номерів (кандидати, межі звірити): [2]; "
                      "виправлені номери: немає; відокремлені від попереднього пункту: немає\n", o)
        self.assertIn("  THE LAW  (з § 3)\n", o)


class HudocVydachaRozbir(unittest.TestCase):
    """rozibraty(): номер пункту не береться з нумерації цитованого закону, з переліку чи з таблиці."""

    def nom(self, *abz):
        return [(y["n"], y["tekst"].split(DALI)[0]) for y in hudoc.rozibraty(html(*abz)) if y["n"]]

    def test_nomer_zlytyi_z_kintsem(self):
        """«…(see above).3. Фраза» — § 3 відокремлюється; у § 2 і § 3 — позначки."""
        p = [y for y in hudoc.rozibraty(html("THE LAW", f"1. A.{DALI}", f"2. B (see above).3. C.{DALI}", f"4. D.{DALI}")) if y["n"]]
        self.assertEqual([(y["n"], y["tekst"], y["rozdil"]) for y in p[1:3]], [(2, "B (see above).", "THE LAW"), (3, "C." + DALI, "THE LAW")])
        self.assertIn("усередині цього пункту", p[1]["pozn"][0])
        self.assertIn("злитий з кінцем § 2", p[2]["pozn"][0])
        self.assertNotIn("pozn", p[3])
        z, pr = hudoc.punkty_dlia_tsytaty(p, [1, 3, 9])
        self.assertEqual((sorted(z), len(pr), pr[1]), ([1, 3], 2, "§ 9: у тексті немає"))

    def test_chuzha_numeratsiia(self):
        self.assertEqual(self.nom(f"1. A.{DALI}", "“15. Everyone has the right.”", f"40. Quoted.{DALI}", f"2. B.{DALI}")[1], (2, "B."))
        self.assertEqual([n for n, _ in self.nom(f"1. A.{DALI}", f"4. In.{DALI}", f"8. Out.{DALI}", f"5. B.{DALI}")], [1, 4, 5])   # пропуск — не більше двох
        self.assertEqual([n for n, _ in self.nom(f"1. A.{DALI}", f"5. Out.{DALI}", f"2. B.{DALI}")], [1, 2])

    def test_vypravlenyi_nomer_z_poznachkoiu(self):
        p = [y for y in hudoc.rozibraty(html(*(f"{n}. A.{DALI}" for n in range(1, 10)), f"1O. B.{DALI}")) if y["n"]]
        self.assertEqual((p[-1]["n"], p[-1]["n_dzherelo"], p[-1]["pozn"]), (10, "1O", ["номер у джерелі «1O.» прочитано як 10"]))
        self.assertEqual(hudoc.anomalii(p), {"dubli": [], "vypravleni": {10: "1O"}, "vidokremleni": [], "propusk_pered": []})
        self.assertEqual(hudoc.poznachky_dokumenta(p), {"punktiv": 10, "maks_n": 10, "dubli": "", "vypravleni": "10«1O»", "vidokremleni": "", "propusky": "", "bez_nomeriv": 0})

    def test_zaholovky_i_tekst_bez_nomera(self):
        """Заголовок великими літерами закриває пункт; абзаци після нього без номера не приєднуються до попереднього пункту."""
        p = hudoc.rozibraty(html("THE LAW", f"1. A.{DALI}", "“quoted provision”", "ADMISSIBILITY OF THE CLAIM", f"Unnumbered.{DALI}", "A. General principles", f"2. B.{DALI}", "FOR THESE REASONS, THE COURT",
                                 "Holds that there has been a violation."))
        self.assertEqual([(y["n"], y["rozdil"], y["tekst"].split(DALI)[0]) for y in p if y["rozdil"] != "Шапка"], [
            (1, "THE LAW", "A."), (None, "ADMISSIBILITY OF THE CLAIM", "Unnumbered."), (2, "ADMISSIBILITY OF THE CLAIM > A. General principles", "B."),
            (None, "FOR THESE REASONS, THE COURT", "Holds that there has been a violation.")])
        self.assertTrue(next(y for y in p if y["n"] == 1)["tekst"].endswith("“quoted provision”"))

    def test_tablytsi_i_rozryvy(self):
        """Комірки таблиці, <br>, вкладене форматування і текст без закритого абзацу лишаються в тексті пункту; стилі — ні."""
        p = hudoc.rozibraty(POCH + f"<style>p {{x: 1}}</style><p>1. Before<br/>the <b>table</b>.{DALI}</p><table><tr><td>Period</td><td><p>2010</p></td></tr>\n<tr><th>Award</th><td>EUR 5</td></tr></table>"
                            f"<p>2. After.{DALI}</p><p>3. Unclosed{DALI}")
        n = {y["n"]: y["tekst"] for y in p if y["n"]}
        self.assertEqual(sorted(n), [1, 2, 3])
        t = re.sub(r"\s+", " ", n[1])
        self.assertTrue(t.startswith("Before the table."), t)
        self.assertRegex(t, r"Period\W+2010\W+Award\W+EUR 5$")
        self.assertEqual((n[2], n[3]), ("After." + DALI, "Unclosed" + DALI))
        self.assertNotIn("x: 1", str(p))

    def test_dumka_dlia_tsytaty(self):
        p = hudoc.rozibraty(html(f"1. A.{DALI}", "DISSENTING OPINION OF JUDGE FIRST", f"1. B.{DALI}", "CONCURRING OPINION OF JUDGE SECOND", f"1. C.{DALI}"))
        for argv, ochik in ((([1],), "A."), (([1], "dumka", 1), "B."), (([1], "dumka", 2), "C.")):
            self.assertEqual({k: v.split(DALI)[0] for k, v in hudoc.punkty_dlia_tsytaty(p, *argv)[0].items()}, {1: ochik})
        self.assertEqual(hudoc.punkty_dlia_tsytaty(p, [1], "dumka")[0], {})                          # думку не названо — § 1 неоднозначний

    def test_diapazon(self):
        self.assertEqual(hudoc.diapazon("3,7-9"), {3, 7, 8, 9})


class HudocVydachaMeta(_Vydacha):
    def doky(self):
        return [dok("001-1"), dok("001-2", respondent="POL", kpdate="2021-07-08T00:00:00", violation="8", article="8", nonviolation="6-1", appno="300/12", importance="1", ecli="E2",
                                  conclusion="Violation of Article 8 - Private life", documentcollectionid2="GRANDCHAMBER", separateopinion="TRUE", originatingbody="23", kpthesaurus="445;9"),
                dok("001-3", doctype="HEDEC", kpdate="2019-01-02T00:00:00", violation="", conclusion="Inadmissible", documentcollectionid2="ADMISSIBILITYCOM", importance="4", ecli="E3"),
                dok("001-4", respondent="RUS;UKR", kpdate="2022-02-03T00:00:00", violation="6;6-1;P1-1", conclusion="Violation of Article 6 - Right to a fair trial (Russia);"
                    "Violation of Article 1 of Protocol No. 1 - Protection of property (Ukraine)", ecli="E4"),
                dok("001-5", respondent="RUS;UKR", kpdate="2022-02-04T00:00:00", conclusion="Violation of Article 6 - Right to a fair trial", ecli="E5")]

    def ids(self, *a, **k):
        return [r["itemid"] for r in self.reiestr("meta", *a, **k)[0]]

    def test_rekvizyty_reiestru(self):
        self.baza(*self.doky())
        rows, e = self.reiestr("meta")
        self.assertEqual([r["itemid"] for r in rows], ["001-5", "001-4", "001-2", "001-1", "001-3"])
        r = rows[2]
        self.assertEqual({k: r[k] for k in ("data", "typ", "sklad", "orhan", "vazhlyvist", "zaiavy", "derzhava", "statti", "porushennia", "neporushennia", "derzhava_porushennia", "tezaurus",
                                            "okrema_dumka", "ecli", "dodano", "url")},
                         {"data": "2021-07-08", "typ": "HEJUD", "sklad": "Велика палата", "orhan": "Fifth Section", "vazhlyvist": hudoc.VAZHL_NAZVA["1"], "zaiavy": "300/12", "derzhava": "POL",
                          "statti": "8", "porushennia": "8", "neporushennia": "6-1", "derzhava_porushennia": "POL: 8", "tezaurus": "(Art. 6) Right to a fair trial; 9", "okrema_dumka": "так",
                          "ecli": "E2", "dodano": "2020-03-06", "url": "https://hudoc.echr.coe.int/eng?i=001-2"})
        self.assertEqual([(x["itemid"], x["sklad"], x["derzhava_porushennia"]) for x in rows if x["itemid"] != "001-2"],
                         [("001-5", "Палата", "?: 6"), ("001-4", "Палата", "RUS: 6; UKR: P1-1"), ("001-1", "Палата", "UKR: 6, 6-1"), ("001-3", "Комітет", "")])
        self.assertIn("знайдено 5;", e)

    def test_filtry(self):
        self.baza(*self.doky())
        for argv, ochik in (("--derzhava ukr", "5413"), ("--derzhava pol,ukr", "54213"), ("--porushennia 6", "541"), ("--porushennia 6-1 --derzhava ukr", "541"), ("--neporushennia 6", "2"),
                            ("--stattia 8", "2"), ("--sklad vp", "2"), ("--sklad komitet", "3"), ("--vazhlyvist key", "2"), ("--vazhlyvist 1", "541"), ("--vazhlyvist 3", "3"), ("--zaiava 300/12", "2"), ("--ecli e4", "4"), ("--vid 2021-07-08", "542"),
                            ("--do 08.07.2021", "213"), ("--vid 2020 --do 2021", "21"), ("--typ ukhvaly", "3"), ("--okrema-dumka", "2"), ("--tezaurus 445", "2"), ("--limit 2", "54")):
            with self.subTest(argv):
                self.assertEqual("".join(x[-1] for x in self.ids(*argv.split())), ochik)

    def test_tochna_perevirka_zapysu(self):
        """vidpovidaie(): запис, який HUDOC віддав неточно, відкидається за кожним фільтром окремо."""
        dobryi = dok("A", kpthesaurus="445", separateopinion="TRUE", nonviolation="8")
        f = dict(doctype={"HEJUD"}, ukr=False, derzhava={"UKR"}, sklad={"CHAMBER"}, vazhl={"2"}, stattia=["6"], por=["6"], nepor=["8"], zaiava=["200/11"], ecli=dobryi["ecli"], vid="2020-03-05",
                 do="2020-03-05", dumka=True, tez={"445"})
        self.assertIs(hudoc.vidpovidaie(dobryi, f), True)
        for k, v in dict(doctype="HEDEC", respondent="POL", documentcollectionid2="COMMITTEE", importance="3", article="8", violation="8", nonviolation="6", appno="1200/11", ecli="E", separateopinion="FALSE",
                         kpthesaurus="4455").items():
            for znach in (v, None):
                self.assertFalse(hudoc.vidpovidaie({**dobryi, k: znach}, f), (k, znach))
        for d in ("2020-03-04", "2020-03-06"):
            self.assertFalse(hudoc.vidpovidaie({**dobryi, "kpdate": d}, f), d)
        pereklad = {**dobryi, "doctype": "HJUDUKR", "languageisocode": "UKR"}
        self.assertFalse(hudoc.vidpovidaie(pereklad, f))
        self.assertTrue(hudoc.vidpovidaie(pereklad, {**f, "doctype": set(), "ukr": True}))
        self.assertFalse(hudoc.vidpovidaie(dobryi, {**f, "doctype": set(), "ukr": True}))

    def test_derzhava_porushennia(self):
        """Порушення приписується державі лише за висновком: кілька відповідачів, частина сегментів без назви, протоколи з параграфами."""
        def r(vysnovok, resp="RUS;UKR"):
            return dict(respondent=resp, conclusion=vysnovok, violation="6")
        v6, v8 = "Violation of Article 6 - Right to a fair trial", "Violation of Article 8 - Private life"
        for zapys, d, ochik in ((r(v6 + " (Russia)"), "RUS", "tak"), (r(v6 + " (Russia)"), "UKR", "insha"), (r(v6), "UKR", "nevyznacheno"), (r(f"{v6} (Russia);{v6}"), "UKR", "nevyznacheno"),
                                (r(f"{v6} (Russia);{v6} (Ukraine)"), "UKR", "tak"), (r(f"{v6} (Russia);{v8} (Ukraine)"), "UKR", "insha"), (r("", "UKR"), "UKR", "tak"), (r(""), "UKR", "nevyznacheno"),
                                (r(f"No {v6.lower()} (Ukraine);{v6} (Russia)"), "UKR", "insha"), (r(v6 + " (the Republic of Moldova)", "MDA;RUS"), "MDA", "tak"),
                                (r(v6 + " (Article 6-1 - Fair hearing (Ukraine))"), "UKR", "nevyznacheno")):
            with self.subTest(zapys["conclusion"], d=d):
                self.assertEqual(hudoc.atrybutsiia_porushennia(zapys, {d}, ["6"]), ochik)
        t = hudoc.derzhava_porushennia_tekst(r("Violation of Article 2 para. 1 of Protocol No. 4 - Movement (Ukraine);Violation of Article 6+13 - Remedy (Russia);No violation of Article 8 (Ukraine)"))
        self.assertEqual(t, "RUS: 13, 6; UKR: P4-2-1")

    def test_derzhava_porushennia_nazvana(self):
        self.baza(*self.doky())
        e = self.reiestr("meta", "--derzhava", "UKR", "--porushennia", "6")[1]
        self.assertIn("Порушення ст. 6 — держава UKR (за висновками в метаданих HUDOC, резолютивні частини НЕ звірено): 1; у справах із кількома відповідачами порушення приписано іншій "
                      "державі — 1 (001-4): у вибірці за участю UKR лишаються, у лічбу порушень UKR не входять; держава порушення не визначена — 1 (001-5): звірити резолютивну частину.", e)
        self.assertNotIn("серед показаних", e)
        e = self.reiestr("meta", "--derzhava", "UKR", "--porushennia", "6", "--limit", "1")[1]             # до 0.10.6 — «: 0» без застереження
        self.assertIn("НЕ звірено): лише серед показаних 1: 0; ", e)

    def test_limit_i_kolonky(self):
        self.baza(*self.doky())
        rows, e = self.reiestr("meta", "--limit", "2", "--kolonky", "itemid,data")
        self.assertEqual((list(rows[0]), len(rows)), (["itemid", "data"], 2))
        self.assertIn("знайдено 5, показано 2 (--limit 2)", e)
        self.assertIn("немає колонок nemaie", self.reiestr("meta", "--kolonky", "itemid,nemaie")[1])

    def test_dodani_pislia_zbyrannia_i_poperedzhennia(self):
        self.baza(*self.doky())
        self.meta["max_createddate"] = "2026-12-20T01:02:03"
        self.api = [dok("001-9", kpdate="2026-12-19T00:00:00"), dok("001-8", respondent="POL", kpdate="2026-12-18T00:00:00"), dok("001-1")]
        rows, e = self.reiestr("meta", "--derzhava", "UKR")
        self.assertEqual([r["itemid"] for r in rows], ["001-9", "001-5", "001-4", "001-1", "001-3"])
        self.assertIn("+ 1 доданих у HUDOC після збирання", e)
        self.assertIn('AND createddate>"2026-12-20T01:02:03"', self.zapyty[0])
        self.assertNotIn("УВАГА", e)
        self.api = None
        rows, e = self.reiestr("meta", "--derzhava", "UKR")
        self.assertEqual(len(rows), 4)
        self.assertIn("документи, додані після 2026-12-20, не перевірено", e.split("Джерело: ")[1])
        for meta, slova in (({"zibrano": time.strftime("%Y-%m-%dT00:00:00Z", time.gmtime(time.time() - (hudoc.STARYI_INDEKS + 2) * 86400))}, "УВАГА: індекс старший за"),
                            ({"povnota": {"echr": {"v_indeksi": 90, "hudoc": 100, "povne": False}}}, "індекс echr неповний: 90 з 100 за лічильником HUDOC (непояснено 10)"),
                            ({"povnota": {"echr": {"v_indeksi": 99, "hudoc": 100}}}, "індекс echr неповний: 99 з 100")):
            self.meta = {**self.META, **meta}
            self.assertIn(slova, self.reiestr("meta")[1])
        self.meta = {**self.META, "povnota": {"echr": {"v_indeksi": 100, "hudoc": 100, "povne": True}}}
        self.assertNotIn("УВАГА", self.reiestr("meta")[1])

    def test_napriamu_z_hudoc(self):
        """Повнотекстовий пошук і відсутній індекс — HUDOC напряму; записи, що не відповідають фільтру, відкидаються."""
        self.baza()
        self.api = self.doky()
        rows, e = self.reiestr("poshuk", "fair hearing", "--derzhava", "UKR")
        self.assertEqual([r["itemid"][-1] for r in rows], list("5413"))
        self.assertIn('respondent:UKR) AND "fair hearing"', self.zapyty[0])
        self.assertIn("HUDOC 5, після точного фільтра 4", e)
        rows, e = self.reiestr("meta", "--derzhava", "POL", db=False)
        self.assertEqual([r["itemid"] for r in rows], ["001-2"])
        rows, e = self.reiestr("poshuk", "x", "--limit", "2")
        self.assertIn("знайдено ≥2 (перегляд зупинено на --limit; HUDOC за запитом — 5), показано 2", e)          # до 0.10.6 — «знайдено 2»
        for limit, slova in (("5", "знайдено 5;"), ("9", "знайдено 5;"), ("4", "знайдено ≥4 ")):
            self.assertIn(slova, self.reiestr("poshuk", "x", "--limit", limit)[1])

    def test_zapyt_z_usima_filtramy(self):
        """Кожен фільтр потрапляє в запит HUDOC: інакше --limit і межа 10 000 обрізали б не ту вибірку."""
        self.baza()
        argv = ("--derzhava ukr,pol --sklad vp --vazhlyvist key --stattia 6 --porushennia 6§1 --neporushennia 8 --zaiava 100/10 --ecli e1 --vid 2020 --do 2021 --okrema-dumka --tezaurus 445").split()
        self.main("poshuk", "fair hearing", "a AND b", *argv, "--zapyt", "x OR y")
        q = self.zapyty[0].split("query=")[1].split("&select")[0]
        self.assertEqual(q, 'contentsitename:ECHR AND (doctype:HEDEC OR doctype:HEJUD) AND (respondent:POL OR respondent:UKR) AND (documentcollectionid2:"DECGRANDCHAMBER" OR '
                         'documentcollectionid2:"GRANDCHAMBER") AND (importance:1) AND (article:6) AND (violation:"6-1") AND (nonviolation:"8") AND (appno:"100/10") AND ecli:"E1" AND '
                         'kpdate>="2020-01-01T00:00:00.0Z" AND kpdate<="2021-12-31T23:59:59.0Z" AND separateopinion:TRUE AND (kpthesaurus:445) AND "fair hearing" AND (a AND b) AND (x OR y)')
        for fraza, ochik in (('"a b" OR "c d"', '("a b" OR "c d")'), ("(a OR b)", "((a OR b))"), ("(a) OR (b)", "((a) OR (b))"), ("a b", '"a b"')):      # до 0.10.6 — без дужок
            self.zapyty.clear()
            self.main("poshuk", fraza)
            self.assertTrue(self.zapyty[0].split("&select")[0].endswith(" AND " + ochik), self.zapyty[0])

    def test_predmet_i_report(self):
        self.baza(*self.doky())
        self.teksty = {"001-3": "<p>Art 6 • Fair hearing • Delay</p>" + html("THE FACTS", f"1. Fact.{DALI}", "COMPLAINTS", f"2. The applicant complained about length.{DALI}", "THE LAW",
                       "3. It follows that this complaint is manifestly ill-founded and must be rejected in accordance with Article 35."), "001-1": html("SUBJECT MATTER OF THE CASE", f"1. The case concerns X.{DALI}")}
        rows = {r["itemid"]: r for r in self.reiestr("predmet", "001-3", "001-1", "--dovzhyna", "40")[0]}
        r = rows["001-3"]
        self.assertEqual((r["predmet_punkt"], r["predmet"], r["pidstavy"], r["kliuchovi"], r["data"], r["sklad"]),
                         ("2", ("The applicant complained about length." + DALI)[:40], "явно необґрунтована (ст. 35 § 3 (a))", "Art 6 • Fair hearing • Delay", "2019-01-02", "Комітет"))
        self.assertTrue(r["pidstavy_tekst"].startswith("§ 3: It follows"))
        self.assertEqual((rows["001-1"]["predmet_punkt"], rows["001-1"]["pidstavy"]), ("1", ""))
        try:
            import openpyxl
        except ImportError:
            return
        self.main("report", "001-2", "001-1", "--xlsx", str(self.t / "r.xlsx"))
        ws = openpyxl.load_workbook(self.t / "r.xlsx").active
        self.assertEqual([[c.value for c in row][:3] for row in ws.iter_rows(min_row=2)], [["001-2", "2021-07-08", "CASE OF IVANENKO v. UKRAINE"], ["001-1", "2020-03-05", "CASE OF IVANENKO v. UKRAINE"]])

    def test_pereklad(self):
        self.baza(dok("001-1"), dok("001-2", docname="CASE OF IVANENKO v. UKRAINE - " + MIN, doctype="HJUDUKR", languageisocode="UKR"),
                  dok("001-7", docname="CASE OF OTHER v. UKRAINE - " + MIN, doctype="HJUDUKR", languageisocode="UKR", appno="1100/10", ecli="E7"),
                  pozn=[{"itemid": "001-2", "punktiv": "4", "dubli": "7,9", "pereviryno": "2026-12-20"}])
        rows, _ = self.reiestr("pereklad", "100/10", "--bez-nazv")
        self.assertEqual([(r["itemid"], r["data"], r["vyd"], r["poznachky"]) for r in rows], [("001-2", "2020-03-05", "повний переклад", "дублі номерів §§ 7, 9 (межі пунктів не визначено)")])
        self.assertIn("Переклад акта 001-1: 001-2 (переклад Мін'юсту", self.reiestr("pereklad", "001-1", "--bez-nazv")[1])
        for r, ochik in ((False, "у локальному індексі немає таблиці"), (None, "документа немає в таблиці"), ({"pomylka": "HTTP 500"}, "не перевірено (HTTP 500)"),
                         ({"bez_nomeriv": "1"}, "текст без номерів пунктів"), ({"punktiv": "8"}, "без позначок (8 пунктів)"),
                         ({"vidokremleni": "5", "propusky": ",".join(map(str, range(1, 18)))}, "номер відокремлено від попереднього пункту: §§ 5; пропущені номери: §§ 1, 2, 3, 4, 5, 6, 7, 8, 9, "
                          "10, 11, 12, 13, 14, 15 … (усього 17)")):
            self.assertIn(ochik, hudoc.opys_poznachok(r))

    def test_vykonannia(self):
        z = dict(execappno="100/10;200/11", execlanguage="ENG")
        self.exec_ = [dict(z, execidentifier="1", exectitle="IVANENKO v. Ukraine", execdocumenttype="CEC", execsupervision="E", execisclosed="False", execthemedomain="T1",
                           execjudgmentdateastext="05/03/2020", execfinaljudgmentdateastext="05/06/2020"),
                      *(dict(z, execidentifier=str(i), exectitle=f"Plan {i}", execdocumenttype="AP", execpublisheddate=f"2024-0{i}-01", execpublisheddateastext=f"01/0{i}/2024") for i in (2, 4, 3)),
                      dict(z, execappno="1100/10", execidentifier="9", exectitle="ALIEN", execdocumenttype="CEC")]
        self.baza()
        self.api = self.exec_
        for napriamu in (True, False):
            with self.subTest(napriamu=napriamu):
                if not napriamu:
                    self.api = None
                o, _ = self.main("vykonannia", "100/10", "--ostanni", "2")
                self.assertIn("Картка справи: IVANENKO v. Ukraine (100/10;200/11)\n  нагляд: Enhanced; ", o)
                self.assertIn("закрито: False\n  теми: Fair trial\n  рішення: 05/03/2020; остаточне: 05/06/2020; фінальна резолюція: —\n", o)
                self.assertIn("Останні документи:\n  01/04/2024  Action plan: Plan 4\n  01/03/2024  Action plan: Plan 3\n", o)
                self.assertNotIn("Plan 2", o)
                self.assertNotIn("ALIEN", o)
                self.assertNotIn("старший за", o)
                self.assertIn("HUDOC-EXEC напряму, станом на " if napriamu else "документи й зміни стану після цієї дати не перевірено", o.splitlines()[0])

        self.meta["zibrano"] = "2026-01-01T00:00:00Z"
        self.assertIn(f"індекс від 2026-01-01 — HUDOC-EXEC недоступний", self.main("vykonannia", "100/10")[0])
        self.assertIn(f"; індекс старший за {hudoc.STARYI_INDEKS} днів (", self.main("vykonannia", "100/10")[0])
        self.assertIn("локального індексу немає — стан виконання не встановлено", self.main("vykonannia", "100/10", db=False)[1])
        self.assertIn("У HUDOC-EXEC нічого не знайдено.", self.main("vykonannia", "999/99")[0])

    def test_pozytsii(self):
        f = self.t / "p.csv"
        polia = "id tema pidtema teza sprava_ukr sprava_en tsytata_en tsytata_ukr stattia zaiava data punkty status_kartky pereklad_status".split()
        with open(f, "w", encoding="utf-8", newline="") as fo:
            w = csv.DictWriter(fo, polia)
            w.writeheader()
            for i, st, nazva in (("P1", "6, 6-1", "Іваненко проти України"), ("P2", "8", "")):
                w.writerow(dict(id=i, tema="Незалежність", pidtema="строк", teza="Теза " + i, sprava_ukr=nazva, sprava_en="Case " + i, tsytata_en="Quote " + i, tsytata_ukr="Цитата " + i, stattia=st,
                                zaiava="100/10", data="05.03.2020", punkty="55", pereklad_status="Мін'юст"))
        self.baza()
        with patch.dict(os.environ, HUDOC_POZYTSII=str(f)):
            o, e = self.main("pozytsii", "quote", "--stattia", "6", "--povno")
            self.assertEqual(o, "[P1] Незалежність — строк (ст. 6, 6-1)\n  «Іваненко проти України», заява № 100/10, 05.03.2020, пп. 55\n  Теза P1\n  --- англ.:\nQuote P1\n"
                                "  --- укр. (Мін'юст):\nЦитата P1\n\n")
            self.assertIn("Карток: 1 з 2", e)
            self.assertTrue(self.main("pozytsii", "--id", "P2")[0].startswith("[P2] Незалежність — строк (ст. 8)\n  Case P2, заява"))


def _chytach(teka, html_, vorota, cherha):
    hudoc.KESH, hudoc.zapyt, pomylky = teka, (lambda *a, **k: html_), []
    with contextlib.redirect_stderr(io.StringIO()):
        for v in vorota:
            v.wait()
            try:
                n = len(hudoc.tekst("001-1"))
                pomylky += [] if n == 401 else [f"пунктів {n}"]
            except Exception as e:  # noqa: BLE001
                pomylky.append(type(e).__name__)
    cherha.put(pomylky)


class HudocKeshPislaObryvu(_Vydacha):
    """Файл кешу порожній, обрізаний чи не того типу (обрив запису, втрата живлення) — як відсутній (0.10.6)."""

    def setUp(self):
        super().setUp()
        self.zapytiv = 0
        x = patch.object(hudoc, "KESH", str(self.t))
        x.start()
        self.addCleanup(x.stop)

    def tekst(self):
        self.zapytiv = 0

        def zapyt(*a, **k):
            self.zapytiv += 1
            return html(f"1. A.{DALI}", f"2. B.{DALI}")
        with patch.object(hudoc, "zapyt", zapyt), contextlib.redirect_stderr(io.StringIO()):
            return hudoc.tekst("001-1")

    def test_kesh_tekstiv(self):
        dobre = self.tekst()
        fj, fh = self.t / "teksty" / "001-1.json", self.t / "teksty" / "001-1.html.gz"
        j, h = fj.read_bytes(), fh.read_bytes()
        self.assertEqual((self.tekst(), self.zapytiv), (dobre, 0))
        v = str(hudoc.ROZBIR_VERSIA).encode()
        for bj in (b"", j[:len(j) // 2], b"null", b"[1]", b'"text"', b'{"v": ' + v + b', "punkty": "abc"}', b'{"v": ' + v + b', "punkty": []}', b'{"v": ' + v + b"}", j.replace(b'"v": ' + v, b'"v": 1')):
            for bh, zap in ((h, 0), (b"", 1), (h[:len(h) // 2], 1), (h[:-4], 1), (h[:20] + b"\xff" * 20 + h[40:], 1), (b"<html>", 1)):
                with self.subTest(json=bj[:20], html=bh[:12]):
                    fj.write_bytes(bj)
                    fh.write_bytes(bh)
                    self.assertEqual((self.tekst(), self.zapytiv), (dobre, zap))
                    self.assertEqual((self.tekst(), self.zapytiv), (dobre, 0))                       # відновлено в кеші
        self.assertEqual(sorted(os.listdir(self.t / "teksty")), ["001-1.html.gz", "001-1.json"])

    @unittest.skipUnless("fork" in multiprocessing.get_all_start_methods(), "потрібен fork")
    def test_odnochasni_protsesy(self):
        """Два процеси беруть той самий текст: ніхто не читає чужий недописаний файл (до 0.10.6 — JSONDecodeError, EOFError)."""
        c = multiprocessing.get_context("fork")
        vorota, ch = [c.Barrier(4) for _ in range(40)], c.Queue()
        h = html(*(f"{n}. P{n}.{DALI}" for n in range(1, 401)))
        pp = [c.Process(target=_chytach, args=(str(self.t / "o"), h, vorota, ch)) for _ in range(3)]
        for p in pp:
            p.start()
        for v in vorota:
            for f in (self.t / "o" / "teksty").glob("*"):
                f.unlink(missing_ok=True)
            v.wait()
        rez = sum((ch.get(timeout=60) for _ in pp), [])
        for p in pp:
            p.join()
        self.assertEqual([x for x in rez if x != "FileNotFoundError"], [])

    def test_slovnyky_api(self):
        with patch.object(hudoc, "zibraty_slovnyky", lambda: {"echr": {"x": 1}}), patch.object(hudoc, "indeks_teka", lambda: str(self.t)):
            for b in (None, b"", b'{"echr"', b"[]", b"null", b"{}"):
                if b is not None:
                    (self.t / "slovnyky-api.json").write_bytes(b)
                self.assertEqual(hudoc.slovnyky(), {"echr": {"x": 1}}, b)
                self.assertEqual(json.loads((self.t / "slovnyky-api.json").read_text()), {"echr": {"x": 1}})

    def test_pozytsii_csv(self):
        """Порожній кеш карток — завантажити знову; без мережі — зупинка, а не «Карток: 0»."""
        def zav(url, f):
            Path(f).write_text("id,tema\nP1,T\n", encoding="utf-8")

        def nemaie(url, f):
            raise OSError("немає мережі")
        f = self.t / "pozytsii.csv"
        with patch.dict(os.environ, HUDOC_POZYTSII=str(self.t / "nemaie.csv")), contextlib.redirect_stderr(io.StringIO()) as e:
            f.write_bytes(b"")
            with patch.object(hudoc, "zavantazhyty", nemaie), self.assertRaises(SystemExit):
                hudoc.pozytsii_dani()
            with patch.object(hudoc, "zavantazhyty", zav):
                self.assertEqual(hudoc.pozytsii_dani(), [{"id": "P1", "tema": "T"}])
            with patch.object(hudoc, "zavantazhyty", nemaie):
                self.assertEqual(len(hudoc.pozytsii_dani()), 1)
                os.utime(f, (1, 1))
                self.assertEqual(len(hudoc.pozytsii_dani()), 1)
                self.assertIn("Картки не оновлено (немає мережі); працюю з кешем від 01.01.1970", e.getvalue())


class HudocKeshVypusku(AudytRaund5HudocKesh):
    """Старий індекс — лише з попередженням; meta.json випуску не того типу — попередній комплект, а не AttributeError (0.10.6)."""
    test_koly_zvertatysia_do_merezhi = test_neprydatnyi_vypusk = None

    def test_stara_baza_lyshe_z_poperedzhenniam(self):
        v1, v2 = self.vypusk("v1"), self.vypusk("v2")
        zlyi = {**v2, "slovnyky.json": b"{}"}
        for prymusovo in (False, True):                                  # прямий виклик --onovyty зі свіжою позначкою .perevireno
            with self.subTest(prymusovo=prymusovo):
                hudoc.shutil.rmtree(self.t / "indeks", ignore_errors=True)
                self.onovyty(v1)
                if not prymusovo:
                    self.zstaryty()
                r, e = self.onovyty(zlyi, prymusovo=prymusovo)
                self.assertEqual((self.mitky()[0], "УВАГА: новий випуск індексу від v2 не активовано" in e), ("v1", True), e)
                r, e = self.onovyty(zlyi)                                # наступний запуск — теж із попередженням (до 0.10.6 — мовчки)
                self.assertEqual((self.mitky()[0], "УВАГА: новий випуск індексу від v2 не активовано" in e), ("v1", True), e)
                self.onovyty(v2)
                self.assertEqual(self.mitky(), ("v2",) * 3)

    def test_meta_vypusku_ne_toho_typu(self):
        v1, m = self.vypusk("v1"), json.loads(self.vypusk("v2")["meta.json"])
        for vmist in ('"text"', "3", "true", "[1]", "[]", "null", "", "{}", json.dumps({**m, "fajly": "slovnyky.json"}), json.dumps({**m, "fajly": [1]}),
                      json.dumps({**m, "fajly": {"slovnyky.json": "x"}}), json.dumps({**m, "rozmir_gz": "x"}), json.dumps({**m, "zibrano": 5})):
            for ye in (True, False):
                with self.subTest(vmist=vmist[:60], ye_baza=ye):
                    hudoc.shutil.rmtree(self.t / "indeks", ignore_errors=True)
                    if ye:
                        self.onovyty(v1)
                        self.zstaryty()
                    r, e = self.onovyty({**self.vypusk("v2"), "meta.json": vmist.encode()})
                    self.assertIn("Реліз індексу недоступний", e)
                    self.assertEqual(self.mitky()[0] if ye else r, "v1" if ye else None)

    def test_lokalni_sluzhbovi_faily(self):
        """meta.json чи lokalni.json локального покоління порожній або не того типу — індекс завантажується знову."""
        v1 = self.vypusk("v1")
        for f in ("meta.json", "lokalni.json"):
            for vmist in ("", "null", "[1]", '"x"', "3", '{"fajly": 3}', '{"hudoc.sqlite": 3}'):
                with self.subTest(f, vmist=vmist):
                    hudoc.shutil.rmtree(self.t / "indeks", ignore_errors=True)
                    self.onovyty(v1)
                    (Path(hudoc.indeks_teka()) / f).write_text(vmist)
                    self.assertTrue(self.onovyty(v1)[0])
                    self.assertEqual(self.mitky(), ("v1",) * 3)


class HudocZapyt(_Vydacha):
    """0.10.7 (повний аудит 23.12.2026, № 2, 11, 26): назва справи замість номера, «заява № …», помилка запиту — не «0»."""

    def setUp(self):
        super().setUp()
        self.baza(dok("001-1"), dok("001-2", languageisocode="UKR", doctype="HJUDUKR", docname="CASE OF IVANENKO v. UKRAINE - " + MIN),
                  dok("001-3", appno="300/12", docname="CASE OF PETRO IVANENKO v. UKRAINE", ecli="E3"),
                  dok("001-4", appno="400/13", docname="CASE OF SHCHERBAKOVA v. UKRAINE - " + MIN, languageisocode="UKR", doctype="HJUDUKR", ecli="E4"),
                  dok("001-5", appno="500/14", docname="CASE OF PETRENKO v. UKRAINE", ecli="E5"))

    def pereklad(self, x):
        o, e = self.main("pereklad", x, "--bez-nazv")
        return [r.split("\t")[0] for r in o.splitlines()[1:]], e

    def test_za_nazvoiu(self):
        etalon = self.pereklad("400/13")[0]
        self.assertEqual(etalon, ["001-4"])
        for z in ("заява № 400/13", "№ 400/13", "400/2013", "Щербакова", "щербакова проти України", "Shcherbakova v. Ukraine", "справа «Щербакова проти України»"):
            self.assertEqual(self.pereklad(z)[0], etalon, z)
        self.assertEqual(self.pereklad("Іваненко")[0], ["001-2"])                 # переклад є лише в однієї зі справ із такою назвою
        self.assertIn("без українського перекладу", self.pereklad("Іваненко")[1])

    def test_nazva_bez_perekladu_i_nevidoma(self):
        self.assertIn("українського перекладу в HUDOC", self.pereklad("Петренко")[1])
        self.assertIn("не означає, що перекладу немає", self.pereklad("Неіснуючий")[1])
        self.assertIn("потрібен", self.pereklad("справа проти України")[1])
        self.baza(dok("001-2", languageisocode="UKR", docname="CASE OF IVANENKO v. UKRAINE - " + MIN), dok("001-6", languageisocode="UKR", appno="600/15", docname="CASE OF O. IVANENKO v. UKRAINE - " + MIN))
        o, e = self.pereklad("Іваненко")
        self.assertEqual(o, [])
        self.assertIn("600/15", e)
        self.assertIn("100/10", e)

    def test_pomylka_zapytu_ne_nul(self):
        for a, slovo in ((("meta", "--derzhava", "UKR", "--porushennia", "99"), "такої статті"), (("meta", "--stattia", "P99-1"), "такої статті"), (("poshuk", '"непарна'), "лапок")):
            self.assertIn(slovo, self.main(*a)[1], a)
        for st in ("6 § 1", "14+8", "P1-1", "35-3-a", "8", "46"):
            self.assertTrue(hudoc.stattia_ye(hudoc.norm_stattia(st)), st)
        self.api = []
        self.assertIn("фраза українська", self.main("poshuk", "незалежність суду")[1])
        self.assertNotIn("фраза українська", self.main("poshuk", "незалежність суду", "--typ", "pereklady")[1])

    def test_zaiava(self):
        for z in ("заява № 21722/11", "заяви №№ 21722/11", "application no. 21722/11", "№21722/11", "21722/2011"):
            self.assertEqual(hudoc.norm_zaiava(z), "21722/11", z)

    def test_tema(self):
        k = [dict.fromkeys(("id", "tema", "pidtema", "teza", "sprava_ukr", "sprava_en", "zaiava", "data", "punkty", "stattia", "tsytata_en", "tsytata_ukr", "status_kartky", "pereklad_status"), "") | dict(id="1", tema="Тема А", stattia="6-1")]
        with patch.object(hudoc, "pozytsii_dani", lambda o: k):
            self.assertIn("Є: Тема А", self.main("pozytsii", "--tema", "немає")[1])
            self.assertIn("Карток: 1 з 1", self.main("pozytsii", "--stattia", "6 § 1")[1])


del AudytRaund5HudocKesh

if __name__ == "__main__":
    unittest.main()
