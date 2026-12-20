"""Офлайн-тести скриптів скілів практики (копії в skills/praktyka-*/scripts): перевірка й нормалізація введення.

Автор: В'ячеслав Плескач. З 19.12.2026 (за стрес-тестами скілів практики). Запуск: python3 -I -m unittest discover -s tests
(з кореня репозиторію). Без мережі й без індексів: перевіряються лише функції розбору введення, тому тести
падають, якщо повернеться одна з вад, знайдених 19.12.2026:
- lpd (poshuk.py): апостроф ' у запиті завершував пошук помилкою shlex; чотири види апострофа в базі не зводилися;
  AND / OR шукалися як слова; номер справи без суфікса чи з латинською «c» не знаходився;
- hudoc.py, codices.py, cjeu.py: дата «01.01.2020» чи неіснуюча дата мовчки знімала фільтр; невідомий склад
  скидав фільтр (hudoc.py); номер заяви «21722-11», «no. 21722/11», «21722/2011» давав нуль;
- codices.py, cjeu.py: слова з дефісом чи апострофом ламали запит FTS5; нерозривний дефіс у текстах рішень Суду ЄС
  («C‑896/19») не знаходився за звичайним; назва справи ЄСПЛ із діакритикою не знаходилася.
- hudoc.py 0.6.0: зіпсовані номери пунктів («216199.», «3O.»), короткий пункт перед переліком і рядки переліку
  «(a) …; and» давали пропуски номерів і хибні заголовки розділів.
Звірка самих даних із HUDOC, EUR-Lex і тематичними добірками (потрібна мережа) — tests/zvirka_praktyky.py, вручну.

Клас AudytRaund1 (з 20.12.2026) — штучні приклади зовнішнього аудиту «Судова практика у документах ВРП» (раунд 1,
уточнення раунду 2) для копій у sdi-tools: № 3, 10, 11, 17, 18. Поки ваду не виправлено, тест позначено
@unittest.expectedFailure; виправлення дає «unexpected success» — тоді позначку зняти в тому самому коміті.
№ 26–27 (cellar/punkty.py, iuropa/punkty_iuropa.py) — у тестах cjeu-cellar і cjeu-indeks; усі сім разом —
audyt_kontrol_praktyky.py на пакеті аудиту.
"""
import argparse
import importlib.util
import os
import sys
import unittest

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def zavantazhyty(imia, shliakh):
    p = os.path.join(KORIN, shliakh)
    sys.path.insert(0, os.path.dirname(p))
    spec = importlib.util.spec_from_file_location(imia, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


lpd = zavantazhyty("lpd_poshuk", "skills/praktyka-vs-lpd/scripts/lpd/poshuk.py")
hudoc = zavantazhyty("hudoc", "skills/praktyka-espl/scripts/hudoc.py")
codices = zavantazhyty("codices", "skills/praktyka-codices/scripts/codices.py")
cjeu = zavantazhyty("cjeu", "skills/praktyka-cjeu/scripts/cjeu.py")
praktyka = zavantazhyty("praktyka_poshuk", "praktyka_poshuk.py")
kontrol = zavantazhyty("audyt_kontrol_praktyky", "audyt_kontrol_praktyky.py")


class LpdZapyt(unittest.TestCase):
    TEKST = "Суб’єкт оскарження рішення ВРП; строк звернення до суду"

    def test_apostrof_ne_lamaie_rozbir(self):
        for q in ("суб'єкт* оскарж*", "суб’єкт* оскарж*", "субʼєкт* оскарж*", "суб`єкт* оскарж*"):
            with self.subTest(q=q):
                self.assertTrue(lpd.hit(self.TEKST, lpd.patterns(q)))

    def test_apostrof_u_teksti_zvodytsia(self):
        p = lpd.patterns("суб'єкт*")
        for t in ("суб'єкт", "суб’єкт", "субʼєкт", "суб`єкт"):
            self.assertTrue(lpd.hit(t, p), t)

    def test_fraza_i_lapky(self):
        self.assertTrue(lpd.hit(self.TEKST, lpd.patterns('"строк звернення"')))
        self.assertTrue(lpd.hit(self.TEKST, lpd.patterns("«строк звернення»")))
        self.assertFalse(lpd.hit(self.TEKST, lpd.patterns('"звернення строк"')))

    def test_and_or_not(self):
        self.assertTrue(lpd.hit(self.TEKST, lpd.patterns("строк* AND звернення")))
        self.assertTrue(lpd.hit(self.TEKST, lpd.patterns("преюдиці* OR строк*")))
        self.assertFalse(lpd.hit(self.TEKST, lpd.patterns("преюдиці* OR давніст*")))
        self.assertFalse(lpd.hit(self.TEKST, lpd.patterns("строк* NOT ВРП")))
        self.assertTrue(lpd.hit(self.TEKST, lpd.patterns("строк* NOT ВККС")))

    def test_slovo_bez_zirochky_tochne(self):
        self.assertFalse(lpd.hit(self.TEKST, lpd.patterns("суб")))
        self.assertTrue(lpd.hit(self.TEKST, lpd.patterns("суб*")))

    def test_pomylky_zapytu(self):
        for q in ('"незакрита', "строк* OR", "NOT"):
            with self.subTest(q=q):
                self.assertRaises(lpd.ZapytError, lpd.patterns, q)

    def test_nomer_spravy(self):
        self.assertTrue(lpd.case_match("990SCGC/11/24", "990SСGС/11/24"))   # кириличні «С» у базі
        self.assertTrue(lpd.case_match("990scgc/11/24", "990SСGС/11/24"))
        self.assertTrue(lpd.case_match("587/1382/15", "587/1382/15-ц"))
        self.assertTrue(lpd.case_match("587/1382/15-c", "587/1382/15-ц"))
        self.assertFalse(lpd.case_match("587/1382/16", "587/1382/15-ц"))
        self.assertFalse(lpd.case_match("922/2416", "922/2416/17"))


class Daty(unittest.TestCase):
    def test_usi_try_skrypty(self):
        for m in (hudoc, codices, cjeu):
            with self.subTest(m=m.__name__):
                self.assertEqual(m.data_iso("2020-01-01"), "2020-01-01")
                self.assertEqual(m.data_iso("01.01.2020"), "2020-01-01")
                self.assertEqual(m.data_iso("1.2.2020"), "2020-02-01")
                self.assertEqual(m.data_iso("2020", "--vid"), "2020-01-01")
                self.assertEqual(m.data_iso("2020", "--do"), "2020-12-31")
                self.assertIsNone(m.data_iso(None))
                for pogana in ("2025-13-45", "31.02.2020", "2020/01/01", "вчора"):
                    self.assertRaises(SystemExit, m.data_iso, pogana)

    def test_mezhi_hudoc(self):
        self.assertEqual(hudoc.mezhi_dat("01.01.2024", "2024"), ("2024-01-01", "2024-12-31"))
        self.assertRaises(SystemExit, hudoc.mezhi_dat, "2025-01-01", "2024-01-01")


class Hudoc(unittest.TestCase):
    def ns(self, **kw):
        base = dict(typ=None, mova=None, derzhava=None, sklad=None, vazhlyvist=None, stattia=None, porushennia=None,
                    neporushennia=None, zaiava=None, ecli=None, vid=None, do=None, okrema_dumka=False, tezaurus=None)
        base.update(kw)
        return argparse.Namespace(**base)

    def test_zaiava(self):
        for z in ("21722/11", "21722-11", " 21722/11 ", "no. 21722/11", "№21722/11", "21722/2011", "21722‑11"):
            self.assertEqual(hudoc.norm_zaiava(z), "21722/11", z)
        self.assertEqual(hudoc.filtry(self.ns(zaiava="21722/11, 20437/05"), {})["zaiava"], ["21722/11", "20437/05"])

    def test_stattia(self):
        for s, ochik in (("6§1", "6-1"), ("6 § 1", "6-1"), ("6.1", "6-1"), ("Art. 8", "8"), ("ст. 8", "8"),
                         ("p1-1", "P1-1"), ("6-1", "6-1"), ("P1-1", "P1-1")):
            self.assertEqual(hudoc.norm_stattia(s), ochik, s)

    def test_sklad_ne_skydaie_filtr(self):
        self.assertEqual(hudoc.filtry(self.ns(sklad="grand"), {})["sklad"], set(hudoc.SKLAD["vp"]))
        self.assertEqual(hudoc.filtry(self.ns(sklad="Велика палата"), {})["sklad"], set(hudoc.SKLAD["vp"]))
        self.assertRaises(SystemExit, hudoc.filtry, self.ns(sklad="xyz"), {})

    def test_typ_bez_movnoi_versii(self):
        self.assertRaises(SystemExit, hudoc.filtry, self.ns(typ="rezume", mova="ukr"), {})
        self.assertEqual(hudoc.filtry(self.ns(typ="rishennia", mova="ukr"), {})["doctype"], {"HJUDUKR"})

    def test_derzhava_i_ecli(self):
        self.assertRaises(SystemExit, hudoc.filtry, self.ns(derzhava="UKRAINE"), {})
        self.assertEqual(hudoc.filtry(self.ns(derzhava="ukr"), {})["derzhava"], {"UKR"})
        self.assertEqual(hudoc.filtry(self.ns(ecli="ecli:ce:echr:2013:0109jud002172211"), {})["ecli"],
                         "ECLI:CE:ECHR:2013:0109JUD002172211")

    def test_daty_u_filtrakh(self):
        f = hudoc.filtry(self.ns(vid="01.01.2025", do="2025"), {})
        self.assertEqual((f["vid"], f["do"]), ("2025-01-01", "2025-12-31"))


class HudocRozbir(unittest.TestCase):
    """rozibraty(): зіпсовані номери пунктів, короткий пункт перед переліком, рядки переліку (з 0.6.0)."""
    POCH = "<p>Delivers the following judgment, which was adopted on that date:</p>"
    DOVHYI = " The Court reiterates the general principles of its case-law, which are well established and apply here."

    def rozbir(self, *abz):
        p = hudoc.rozibraty(self.POCH + "".join(f"<p>{t}</p>" for t in abz))
        return {y["n"]: y for y in p if y["n"]}, {y["rozdil"] for y in p}

    def test_zipsovanyi_nomer(self):
        abz = [f"{k}." + self.DOVHYI for k in (1, 2)] + ["3199." + self.DOVHYI, "44." + self.DOVHYI]
        abz += [f"{k}." + self.DOVHYI for k in range(5, 10)] + ["1O." + self.DOVHYI]
        n, _ = self.rozbir(*abz)
        self.assertEqual(sorted(n), list(range(1, 11)))
        self.assertTrue(n[3]["tekst"].startswith("The Court"))

    def test_rymski_ne_nomer(self):
        n, rozd = self.rozbir("1." + self.DOVHYI, "2." + self.DOVHYI, "II. THE LAW", "3." + self.DOVHYI)
        self.assertEqual(sorted(n), [1, 2, 3])
        self.assertIn("II. THE LAW", rozd)

    def test_korotkyi_punkt_pered_perelikom(self):
        n, rozd = self.rozbir("1." + self.DOVHYI, "2. On the merits, the Supreme Court noted",
                              "(a) that there had been no manifest error; and", "(b) that the penalty was fair.",
                              "3." + self.DOVHYI)
        self.assertEqual(sorted(n), [1, 2, 3])
        self.assertIn("(a) that there had been no manifest error; and", n[2]["tekst"])
        self.assertFalse(any("(a) that" in r for r in rozd))

    def test_pidzaholovok_lyshaietsia(self):
        n, rozd = self.rozbir("1." + self.DOVHYI, "2." + self.DOVHYI, "3. The first applicant", "3." + self.DOVHYI,
                              "(a) The applicant's submissions", "4." + self.DOVHYI)
        self.assertEqual(sorted(n), [1, 2, 3, 4])
        self.assertTrue(any(r.endswith("3. The first applicant") for r in rozd))
        self.assertTrue(any(r.endswith("(a) The applicant's submissions") for r in rozd))


class FtsZapyt(unittest.TestCase):
    def test_defisy_apostrofy(self):
        for m in (codices, cjeu):
            with self.subTest(m=m.__name__):
                self.assertEqual(m.fts_zapyt("self-government"), '"self-government"')
                self.assertEqual(m.fts_zapyt("judge's"), '"judge\'s"')
                self.assertEqual(m.fts_zapyt("judge’s"), '"judge\'s"')
                self.assertEqual(m.fts_zapyt("C‑896/19"), '"C-896/19"')
                self.assertEqual(m.fts_zapyt("self-gov*"), '"self-gov"*')
                self.assertEqual(m.fts_zapyt('"self-government" AND judge*'), '"self-government" AND judge*')
                self.assertEqual(m.fts_zapyt("NEAR(judge disciplinary, 5)"), "NEAR(judge disciplinary, 5)")


class Codices(unittest.TestCase):
    def test_bez_diakrytyky(self):
        self.assertEqual(codices.bez_diakrytyky("Guðmundur Andri Ástráðsson"), "gudmundur andri astradsson")
        self.assertEqual(codices.bez_diakrytyky("Grzęda"), "grzeda")

    def test_espl_nomer(self):
        for z in ("21722/11", "21722-11", "21722/2011", "no. 21722/11"):
            u, p = codices.umova_espl(z)
            self.assertIn("e.nomer IN", u, z)
            self.assertIn("e.nomer IS NULL", u, z)   # посилання без номера — за назвою справи
            self.assertEqual(p, ["21722/11", "21722/11"], z)
        u, p = codices.umova_espl("Ástráðsson")
        self.assertEqual(p, ["%astradsson%"])

    def test_pole_i_daty(self):
        a = argparse.Namespace(vid="01.01.2020", do="2021", tekst="self-government", pole="nazva,headnote",
                               krajina=None, kontynent=None, tezaurus=None)
        codices.pereviryty_argumenty(a)
        self.assertEqual((a.vid, a.do, a.tekst), ("2020-01-01", "2021-12-31", '"self-government"'))
        self.assertRaises(SystemExit, codices.pereviryty_argumenty,
                          argparse.Namespace(pole="tekst", krajina=None, kontynent=None, tezaurus=None))
        self.assertRaises(SystemExit, codices.pereviryty_argumenty,
                          argparse.Namespace(vid="2021", do="2020", krajina=None, kontynent=None, tezaurus=None))


class Cjeu(unittest.TestCase):
    def ns(self, **kw):
        return argparse.Namespace(**kw)

    def test_norm_tekst(self):
        self.assertIn(cjeu.norm_tekst("C-896/19"), cjeu.norm_tekst("judgment of 20 April 2021, Repubblika, C‑896/19"))

    def test_punkty_obernenyi_diapazon(self):
        self.assertEqual(cjeu.rozibraty_punkty("135-134"), {134, 135})
        self.assertEqual(cjeu.rozibraty_punkty("1,3-4"), {1, 3, 4})

    def test_sklad_i_provadzhennia(self):
        a = self.ns(sklad="grand", provadzhennia="preliminary")
        cjeu.pereviryty_argumenty(a)
        self.assertEqual((a.sklad, a.provadzhennia), ("velyka", "REFER_PREL"))
        a = self.ns(sklad="3", provadzhennia="nevykonannia")
        cjeu.pereviryty_argumenty(a)
        self.assertEqual((a.sklad, a.provadzhennia), ("3", "ACTION_FAIL_OBLIG"))
        self.assertRaises(SystemExit, cjeu.pereviryty_argumenty, self.ns(sklad="xyz"))
        self.assertRaises(SystemExit, cjeu.pereviryty_argumenty, self.ns(provadzhennia="xyz"))

    def test_daty(self):
        a = self.ns(vid="01.01.2020", do="31.12.2020", z=None, tekst="self-government", slova=None)
        cjeu.pereviryty_argumenty(a)
        self.assertEqual((a.vid, a.do, a.tekst), ("2020-01-01", "2020-12-31", '"self-government"'))
        self.assertRaises(SystemExit, cjeu.pereviryty_argumenty, self.ns(vid="2021", do="2020"))

    def test_do_vkliuchno(self):
        u, p = cjeu.umovy(self.ns(do="2019-12-31"))
        self.assertIn("r.data <= ?", u)



class AudytRaund1(unittest.TestCase):
    """Аудит практики, раунд 1–2 (20.12.2026). Очікування — за уточненнями аудитора в раунді 2."""

    @unittest.expectedFailure   # № 3, етап 2: «2.1.» — підпункт, «3.Текст» — пункт 3
    def test_03_nomery_punktiv(self):
        p = praktyka.paragraphs("1. First\n2. Second\n2.1. Sub\n3.No space")
        self.assertTrue(all(n for n, _ in p), p)

    @unittest.expectedFailure   # № 10, етап 2: за --sprava 200/02 у виводі — рішення B, а не перше рішення позиції
    def test_10_druhe_rishennia_pozytsii(self):
        symptom, vyvid = kontrol.p10(lpd)
        self.assertFalse(symptom, vyvid)

    @unittest.expectedFailure   # № 11, етап 2: явний суфікс «-к» не збігається з «-ц»
    def test_11_sufiks_spravy(self):
        r = [lpd.case_match("111/22" + s, "111/22-ц") for s in ("-к", "-c", "", "-ц")]
        self.assertEqual(r, [False, True, True, True])

    def test_11_p14_lyshaietsia(self):
        self.assertTrue(lpd.case_match("990SCGC/11/24", "990SСGС/11/24"))

    @unittest.expectedFailure   # № 17, етап 3: «Резюме» кирилицею — не повний переклад
    def test_17_rezume_kyrylytseiu(self):
        tr = hudoc.klasyfikuvaty_pereklad({"itemid": "x",
                                          "docname": "CASE [Ukrainian translation] Резюме by Ministry of Justice of Ukraine"})
        self.assertNotEqual(tr["vyd"], "повний переклад", tr)

    @unittest.expectedFailure   # № 18, етап 3: дубль номера — два окремі записи, без злиття
    def test_18_dubl_nomera(self):
        p = hudoc.rozibraty("<p>1. First.</p><p>2. Quoted rule.</p><p>2. Court text.</p><p>3. Next.</p>")
        self.assertFalse(any("Quoted rule." in x["tekst"] and "Court text." in x["tekst"] for x in p), p)


class KontrolSymptomiv(unittest.TestCase):
    """audyt_kontrol_praktyky.py: механіка, а не стан вад (стан — у AudytRaund1)."""

    def test_bez_03_kod(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t, patch.object(sys, "argv", ["k", t]), patch("sys.stderr"):
            self.assertEqual(kontrol.main(), 2)

    def test_nemaie_modulia_ne_pereviryno(self):
        import pathlib, tempfile
        with tempfile.TemporaryDirectory() as t:
            (pathlib.Path(t) / "03_kod").mkdir()
            rez, l06 = kontrol.vykonaty(pathlib.Path(t))
        self.assertEqual([x["n"] for x in rez], [3, 10, 11, 17, 18, 26, 27])
        self.assertTrue(all(x["stan"] == "не перевірено" for x in rez))
        self.assertIsNone(l06)

if __name__ == "__main__":
    unittest.main()
