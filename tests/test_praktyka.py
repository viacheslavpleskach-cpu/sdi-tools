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

Клас AudytEtap2 (з 20.12.2026) — етап 2 плану виправлень: praktyka_poshuk.py 1.4 (№ 1, 3–6), smysl_poshuk.py
(№ 6), publichni_indeksy.py 1.3 (№ 7); копія lpd (№ 10–14) — тести в репозиторії-джерелі
(tests/test_poshuk_audyt.py), тут — лише матриця № 11 і № 10 через audyt_kontrol_praktyky.py.

Клас AudytRaund1 (з 20.12.2026) — штучні приклади зовнішнього аудиту «Судова практика у документах ВРП» (раунд 1,
уточнення раунду 2) для копій у sdi-tools: № 3, 10, 11, 17, 18 — усі виправлено (етапи 2–3), позначок
@unittest.expectedFailure більше немає.

Клас AudytEtap3 (з 20.12.2026) — етап 3: hudoc.py 0.7.0 (№ 15–18, 20, 21, 36); перевірки спільні з
audyt_kontrol_praktyky.py 1.2.0 (p15 … p36b), тож тест і контроль на пакеті аудиту перевіряють те саме.
№ 26–27 (cellar/punkty.py, iuropa/punkty_iuropa.py) — у тестах cjeu-cellar і cjeu-indeks; усі сім разом —
audyt_kontrol_praktyky.py на пакеті аудиту.

Класи HudocZbirDubli і HudocPoznachkyPerekladiv (з 20.12.2026) — hudoc.py 0.8.0, «Можливості покращення» етапу 3
(реєстр пропозицій № 217, 216). Класи AudytEtap5Smysl і AudytEtap5Hudoc (з 20.12.2026) — етап 5: smysl_poshuk.py
1.1.0 (№ 9 — протокол P19, № 32) і hudoc.py 0.9.0 (№ 32); для AudytEtap5Smysl потрібні numpy, bm25s, PyStemmer (без них
— пропуск із причиною; у GitHub Actions ставляться окремим кроком). Тести hudoc.py (класи Hudoc…, Daty, AudytRaund1, AudytEtap3) запускає й процес
«Тести hudoc.py» репозиторію espl-hudoc (tests/testy.sh) — на hudoc.py з push у джерело, до оновлення копії.

Клас AudytRaund3 (з 20.12.2026) — рецензія раунду 3, етапи R3-1 і R3-3 (Н1, Н2, № 3, Н7, Н9, Н12). Клас AudytRaund3Hudoc
(з 20.12.2026) — етап R3-2: hudoc.py 0.10.0 — Н3 (резюме з префіксом) і Н6 (покоління індексу HUDOC з очищенням; читач
в окремому процесі); на 0.9.0 падають усі 9, запускає й tests/testy.sh espl-hudoc. Клас AudytRaund3Smysl (з 20.12.2026) —
Н6 для smysl_poshuk.py 1.2.0 (та сама схема поколінь і очищення; на 1.1.1 падають усі 5).

Класи AudytRaund4Hudoc, AudytRaund4Cjeu, AudytRaund4Smysl і AudytRaund4 (з 21.12.2026) — рецензія раунду 4 і додаток
аудитора R4 Plus: Н14 (hudoc.py 0.10.2), Н16 і Н6 (cjeu.py 1.5.1), Н15 (smysl_poshuk.py 1.2.1), Н18, Н19, Н21, Н22 і
пошукова частина Н2 / Н20 (praktyka_poshuk.py 1.6.0); перенесено з audit4/regression.py і extra4/test_plus.py.
test_N20_convert_napysannia — @unittest.expectedFailure: точне написання в convert() — рішення власника.
"""
import argparse
import importlib.util
import os
import re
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
            # з codices.py 1.6.0 (аудит № 23): лише точні посилання; посилання без номера — окремо, як припущення
            self.assertNotIn("e.nomer IS NULL", u, z)
            self.assertEqual(p, ["21722/11"], z)
            self.assertEqual(codices.nomery_zaiav(z), ["21722/11"], z)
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

    def test_03_nomery_punktiv(self):   # № 3, виправлено на етапі 2 (praktyka_poshuk.py 1.4)
        p = praktyka.paragraphs("1. First\n2. Second\n2.1. Sub\n3.No space")
        self.assertTrue(all(n for n, _ in p), p)

    def test_10_druhe_rishennia_pozytsii(self):   # № 10, виправлено на етапі 2 (lpd poshuk.py)
        symptom, vyvid = kontrol.p10(lpd)
        self.assertFalse(symptom, vyvid)

    def test_11_sufiks_spravy(self):   # № 11, виправлено на етапі 2 (lpd poshuk.py)
        r = [lpd.case_match("111/22" + s, "111/22-ц") for s in ("-к", "-c", "", "-ц")]
        self.assertEqual(r, [False, True, True, True])

    def test_11_p14_lyshaietsia(self):
        self.assertTrue(lpd.case_match("990SCGC/11/24", "990SСGС/11/24"))

    def test_17_rezume_kyrylytseiu(self):   # № 17, виправлено на етапі 3 (hudoc.py 0.7.0)
        tr = hudoc.klasyfikuvaty_pereklad({"itemid": "x",
                                          "docname": "CASE [Ukrainian translation] Резюме by Ministry of Justice of Ukraine"})
        self.assertNotEqual(tr["vyd"], "повний переклад", tr)

    def test_18_dubl_nomera(self):   # № 18, виправлено на етапі 3 (hudoc.py 0.7.0)
        p = hudoc.rozibraty("<p>1. First.</p><p>2. Quoted rule.</p><p>2. Court text.</p><p>3. Next.</p>")
        self.assertFalse(any("Quoted rule." in x["tekst"] and "Court text." in x["tekst"] for x in p), p)


class AudytEtap2(unittest.TestCase):
    """Аудит практики, етап 2 (20.12.2026): ВРП і ВП ВС у praktyka_poshuk.py, smysl_poshuk.py, publichni_indeksy.py."""

    # № 1: один документ ЄДРСР — один акт; розбіжні номери блокують формулу цитування
    def test_01_hrupuvannia_za_id(self):
        r1 = dict(date="04.07.2024", case="11-201сап23", provadzhennia="11-201сап23", edrsr="120247503", title="a.docx",
                  id="F1", _vpvs=1)
        r2 = dict(date="04.07.2024", case="990SCGC/3/23", provadzhennia="11-201сап23", edrsr="120247503", title="b.docx",
                  id="F2", _vpvs=1)
        r3 = dict(date="05.07.2024", case="990SCGC/4/23", provadzhennia="11-1сап23", edrsr="1", title="c.docx", id="F3", _vpvs=1)
        out = praktyka.zghrupuvaty_vpvs([r1, r2, r3])
        self.assertEqual(len(out), 2)
        self.assertTrue(out[0].get("_konflikt"))
        self.assertIn("КОНФЛІКТ РЕКВІЗИТІВ", praktyka.cite(out[0]))
        self.assertNotIn("ВП ВС, постанова від", praktyka.cite(out[0]))
        self.assertEqual(praktyka.cite(out[1]), "ВП ВС, постанова від 05.07.2024 у справі № 990SCGC/4/23 (провадження № 11-1сап23) [ЄДРСР 1]")

    def test_01_ne_ob_iednuie_rizni_id(self):
        r1 = dict(date="01.01.2024", case="990SCGC/1/24", edrsr="10", title="a", _vpvs=1)
        r2 = dict(date="01.01.2024", case="990SCGC/1/24", edrsr="11", title="b", _vpvs=1)
        self.assertEqual(len(praktyka.zghrupuvaty_vpvs([r1, r2])), 2)

    def test_01_reiestr_vpvs_bez_konfliktiv(self):
        """На знімку 19.12.2026 — 180 рядків і 178 ID; після виправлення реєстру конфліктів немає."""
        p = next((x for x in (os.path.join(KORIN, "..", t, "indeks", "Реєстр_постанов_ВП_ВС.csv")   # клон поруч або пакет аудиту
                              for t in ("postanovi_vp-vs-monitoring", "postanovi_VP-VS-monitoring")) if os.path.exists(x)), None)
        if not p:
            self.skipTest("немає клону postanovi_vp-vs-monitoring поруч")
        import csv
        rows = [dict(r, _vpvs=1) for r in csv.DictReader(open(p, encoding="utf-8"))]
        out = praktyka.zghrupuvaty_vpvs(rows)
        self.assertEqual(len(out), len(rows))
        self.assertFalse([r for r in out if r.get("_konflikt")])

    # № 3: дата, перелік, дубль — не підтверджені пункти; справжній дефіс на межі рядків DOCX
    def test_03_data_i_perelik_ne_punkty(self):
        p = praktyka.paragraphs("1. 25 грудня 2023 року скаржник звернувся\n\n12.03.2024 року\n\n2. Текст\n\n1. перелік\n\n3.Далі")
        self.assertEqual([n for n, _ in p], ["1", "", "2", "", "3"])
        self.assertIn("1. перелік", p[3][1])

    def test_03_defis_na_mezhi_riadkiv(self):
        import tempfile, zipfile
        xml = ('<w:document><w:body><w:p><w:r><w:t>висновок судово-</w:t></w:r><w:r><w:t>медичної експертизи і '
               'дисципл</w:t></w:r><w:r><w:t>інарної</w:t></w:r></w:p></w:body></w:document>')
        with tempfile.TemporaryDirectory() as t:
            f = os.path.join(t, "x.docx")
            with zipfile.ZipFile(f, "w") as z:
                z.writestr("word/document.xml", xml)
            s = praktyka.convert(f)
        self.assertIn("судово-медичної", s)
        # Межа run того самого формату між літерами — перенесення рядка PDF, тобто межа слів (так у 151 зі 168
        # DOCX ВП ВС, ≈ 45 тис. місць); слово, розірване без дефіса, не відрізняється від неї (рецензія раунду 3, Н2:
        # зміну формату всередині слова перевіряє AudytRaund3.test_N2_mezhi_run)
        self.assertIn("дисципл інарної", s)

    def test_03_skorochennia_i_prykhovani_zbihy(self):
        dovhyi = "навантаження " * 200
        tekst = "\n\n".join(f"{k}. {dovhyi}" for k in range(1, 6))
        out = self.zapusk([dict(org="3дп", number="1/3дп/15-26", date="01.12.2026", about="x", result="r", qual_106="п. 2",
                                folder="3дп", id="F1", title="a.docx")], {"F1": tekst}, ["навантажен"])
        self.assertIn("скорочено: ще", out)
        self.assertIn("ще 2 збіг(и)", out)
        out = self.zapusk([dict(org="3дп", number="1/3дп/15-26", date="01.12.2026", about="x", result="r", qual_106="п. 2",
                                folder="3дп", id="F1", title="a.docx")], {"F1": tekst}, ["навантажен", "--povnyi"])
        self.assertNotIn("скорочено: ще", out)

    def test_03_prodovzhennia_punktu_vpvs(self):
        """1.4.1: абзаци без номера після п. N у постанові ВП ВС — «N (продовження)» до заголовка, «Керуючись…»,
        резолютивної частини й підписів (тексти ЄДРСР, де кожен абзац — окремий рядок)."""
        t = "\n\n".join(["ВСТАНОВИЛА:", "1. Палата притягнула суддю за такі порушення:", "порушення норм процесу;",
                          "немотивованість рішення.", "Позиція Великої Палати Верховного Суду", "Щось без номера.",
                          "2. Велика Палата погоджується.", "Друга частина пункту 2.", "Керуючись статтями 243, 245 КАС,",
                          "ПОСТАНОВИЛА:", "Скаргу залишити без задоволення.", "Головуючий В. С. Князєв"])
        n = [x for x, _ in praktyka.paragraphs_vpvs(t)]
        self.assertEqual(n, ["", "1", "1 (продовження)", "1 (продовження)", "", "", "2", "2 (продовження)", "", "", "", ""])

    # № 4: окремі лічильники і неповний перегляд
    def zapusk(self, rows, teksty, argv, nedostupni=()):
        import csv, io, tempfile, contextlib
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t:
            reg = os.path.join(t, "r.csv")
            with open(reg, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader(); w.writerows(rows)

            def text_of(r):
                if r["id"] in nedostupni:
                    praktyka.NEDOSTUPNI[r["id"]] = "штучно недоступний"
                    return ""
                return teksty.get(r["id"], "")
            out = io.StringIO()
            with patch.object(praktyka, "text_of", text_of), patch.object(praktyka, "CACHE", t), \
                    contextlib.redirect_stdout(out):
                self.rez = praktyka.main(argv + ["--reg", reg])
        return out.getvalue()

    def riadky(self, n, data=lambda k: f"{1 + k % 28:02d}.0{1 + k % 9}.2025"):
        return [dict(org="3дп", number=f"{k}/3дп/15-25", date=data(k), about="x", result="r", qual_106="п. 2", folder="3дп",
                     id=f"F{k:03d}", title="a.docx") for k in range(n)]

    def test_04_lichylnyky(self):
        rows = self.riadky(102)
        teksty = {r["id"]: "1. навантаження судді" for r in rows}
        out = self.zapusk(rows, teksty, ["навантаж", "--max", "8"], nedostupni={"F005"})
        self.assertEqual(self.rez["pislia_filtriv"], 102)
        self.assertEqual(self.rez["zi_zbihamy"], 8)
        self.assertLess(self.rez["prochytano"], 102)
        self.assertIn("ПЕРЕГЛЯД НЕПОВНИЙ", out)
        self.assertNotIn("переглянуто до", out)
        self.assertIn("не допускається", out)

    def test_04_offset_stalyi_poriadok(self):
        rows = self.riadky(30, data=lambda k: "01.01.2025")   # однакова дата — сторінки не гублять і не повторюють актів
        teksty = {r["id"]: "1. навантаження" for r in rows}
        bachyly = []
        for off in (0, 10, 20):
            out = self.zapusk(rows, teksty, ["навантаж", "--limit", "10", "--offset", str(off), "--max", "99"])
            bachyly += re.findall(r"\(id (F\d+)\)", out)
        self.assertEqual(sorted(bachyly), sorted(r["id"] for r in rows))

    def test_04_povnyi_perehliad(self):
        rows = self.riadky(5)
        out = self.zapusk(rows, {r["id"]: "1. текст" for r in rows}, ["нічого"])
        self.assertEqual((self.rez["prochytano"], self.rez["zi_zbihamy"]), (5, 0))
        self.assertNotIn("ПЕРЕГЛЯД НЕПОВНИЙ", out)

    # № 5: недоступний текст не кешується і не маскується під «немає збігу»
    def test_05_html_zamist_faila(self):
        self.assertTrue(self.zavantazhennia(b"<!DOCTYPE html><html>Google Drive - virus scan</html>", 0, ".docx")[1])

    def test_05_kod_konvertera(self):
        import tempfile, zipfile, io
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("word/document.xml", "<w:document/>")
        tekst, prychyna, kesh = self.zavantazhennia(b.getvalue(), 1, ".docx", konverter_vyvid=b"chastkovyi tekst")
        self.assertEqual((tekst, kesh), ("", False))
        self.assertIn("pandoc: код 1", prychyna)

    def test_05_staryi_porozhnii_kesh_i_vdalyi_zapys(self):
        import io, zipfile
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("word/document.xml", "<w:document/>")
        tekst, prychyna, kesh = self.zavantazhennia(b.getvalue(), 0, ".docx", konverter_vyvid=b"1. Text", staryi_kesh="  \n")
        self.assertEqual((tekst, prychyna, kesh), ("1. Text", "", True))

    def test_05_validnyi_kesh_ne_zaminiuietsia(self):
        tekst, prychyna, kesh = self.zavantazhennia(b"<html></html>", 0, ".docx", staryi_kesh="1. Valid")
        self.assertEqual(tekst, "1. Valid")

    def zavantazhennia(self, vmist, kod_konvertera, ext, konverter_vyvid=b"", staryi_kesh=None):
        import tempfile
        from unittest.mock import patch
        import subprocess as sp
        with tempfile.TemporaryDirectory() as t:
            if staryi_kesh is not None:
                open(os.path.join(t, "F1.txt"), "w", encoding="utf-8").write(staryi_kesh)

            def run(cmd, **kw):
                if cmd[0] == "curl":
                    open(cmd[cmd.index("-o") + 1], "wb").write(vmist)
                    return sp.CompletedProcess(cmd, 0, "200", "")
                return sp.CompletedProcess(cmd, kod_konvertera, konverter_vyvid, b"")
            praktyka.NEDOSTUPNI.clear()
            with patch.object(praktyka, "CACHE", t), patch.object(praktyka.subprocess, "run", run):
                s = praktyka.text_of(dict(id="F1", title="a" + ext))
            kesh = os.path.exists(os.path.join(t, "F1.txt")) and open(os.path.join(t, "F1.txt"), encoding="utf-8").read().strip() != ""
            return s, praktyka.NEDOSTUPNI.get("F1", ""), kesh

    def test_05_dochirni_vyklyky_z_I(self):
        import inspect
        self.assertIn("sys.executable, '-I'", inspect.getsource(praktyka.prefetch_edrsr))

    # № 6: «п. 1» — точний код і підпункт, не «п. 19»; обидва пошуки однаково
    def test_06_kvalifikatsiia_obydva_poshuky(self):
        smysl = zavantazhyty("smysl_poshuk", "smysl_poshuk.py")
        vypadky = [("п. 1", "п. 19", False), ("п. 1", "п. 10; п. 2", False), ("п. 1", "п. 1", True),
                   ("п. 1", "п. 1 «а»; п. 4", True), ("п. 1 «а»", "п. 1 «а»", True), ("п. 1 «а»", "п. 1", False),
                   ("п. 19", "п. 1; п. 19", True), ("п. 19", "п. 1 «а»", False)]
        for k, pole, ochik in vypadky:
            with self.subTest(k=k, pole=pole):
                self.assertEqual(praktyka.kvalif_zbih(k, pole), ochik)
                self.assertEqual(smysl.kvalif_zbih(k, pole), ochik)

    def test_06_zapys_koda_obydva_poshuky(self):
        """Зовнішній аудит 26.12.2026, № 5: «п.4», «пункт 4», «4» — той самий код, що «п. 4», в обох пошуках."""
        smysl = zavantazhyty("smysl_poshuk", "smysl_poshuk.py")
        for k, ochik in (("п. 4", "п. 4"), ("п.4", "п. 4"), ("пункт 4", "п. 4"), ("4", "п. 4"), (" П. 4 ", "п. 4"), ("п.1а", "п. 1 «а»"),
                         ('п. 1 "а"', "п. 1 «а»"), ("п. 1 підп. а", "п. 1 «а»"), ("п. 19", "п. 19"), ("строк", "строк"), ("", "")):
            with self.subTest(k=k):
                self.assertEqual(praktyka.norm_kvalif(k), ochik)
                self.assertEqual(smysl.norm_kvalif(k), ochik)

    def test_06_reiestr_vrp(self):
        """Сирий CSV: старий фільтр підрядка мав на 149 рядків більше, після штатних виключень — на 145
        (знімок 19.12.2026); перевіряється множина ID, а не лише кількість."""
        import csv
        rows = list(csv.DictReader(open(os.path.join(KORIN, "Реєстр_рішень_ВРП.csv"), encoding="utf-8")))
        for etap in ("CSV", "після виключень"):
            if etap != "CSV":
                rows = [x for x in rows if not re.search("окремі|прокурор", x["folder"], re.I)]
            novi = {x["id"] for x in rows if praktyka.kvalif_zbih("п. 1", x["qual_106"])}
            nezalezhno = {x["id"] for x in rows if re.search(r"(^|;)\s*п\. 1(\s|;|$)", x["qual_106"])}
            stari = {x["id"] for x in rows if "п. 1" in x["qual_106"]}
            self.assertEqual(novi, nezalezhno, etap)
            self.assertTrue(novi <= stari)
            self.assertFalse([x for x in rows if x["id"] in novi and not any(
                c.strip() == "п. 1" or c.strip().startswith("п. 1 ") for c in x["qual_106"].split(";"))])
            if len(rows) in (2524, 2334):   # знімок 19.12.2026
                self.assertEqual(len(stari) - len(novi), {2524: 149, 2334: 145}[len(rows)], etap)

    # № 7: шапка публічних копій — межа охоплення з реєстру, а не день запуску
    def test_07_shapka(self):
        import datetime as dt, tempfile
        pub = zavantazhyty("publichni_indeksy", "publichni_indeksy.py")
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "r.csv")
            open(p, "w", encoding="utf-8").write("date,case,id\n19.11.2026,990SCGC/31/26,\n01.05.2020,11-1сап20,X\n")
            s, n = pub.stan_reiestru(p, vpvs=True, sformovano=dt.date(2026, 12, 20))
        self.assertIn("Сформовано 20.12.2026", s)
        self.assertIn("найпізніший акт — 19.11.2026", s)
        self.assertIn("постанов без файлу на Диску — 1", s)
        self.assertEqual(n, 2)

    # № 8 (рішення власника 21.12.2026, варіант «в»): публічна копія ВРП не знеособлюється і прямо про це каже;
    # слова «знеособлено» без заперечення в шапках немає, індекс ВП ВС не змінюється
    def test_08_ne_znoosobleno(self):
        pub = zavantazhyty("publichni_indeksy", "publichni_indeksy.py")
        tekst = "Вступ\n**Пріоритет:** практика ВП ВС має перевагу.\nРішення щодо судді Іваненка І.І."
        s = pub.vrp(tekst, "Сформовано 21.12.2026.", 1)
        self.assertIn("не знеособлено", s)
        self.assertIn("hcj.gov.ua", s.split("**Джерело текстів:**")[0])
        self.assertIn("Іваненка І.І.", s)                        # текст не знеособлюється
        self.assertFalse(re.search(r"(?<!не )знеособлено", s))
        v = pub.vpvs("**Пріоритет (рішення інспектора від 23.10.2026): x", "")
        self.assertNotIn("знеособ", v)


class AudytEtap3(unittest.TestCase):
    """Аудит практики, етап 3 (20.12.2026): ЄСПЛ, hudoc.py (копія з espl-hudoc). Перевірки — спільні з
    audyt_kontrol_praktyky.py (критерії закриття раунду 2: № 15–18, 20, 21, 36)."""

    def perevir(self, f):
        symptom, vyvid = f(hudoc)
        self.assertFalse(symptom, vyvid)

    def test_15_derzhava_porushennia(self): self.perevir(kontrol.p15)
    def test_16_vybir_perekladu(self): self.perevir(kontrol.p16)
    def test_17_rezume_nevidomyi_povnyi(self): self.perevir(kontrol.p17b)
    def test_18_okremi_dumky(self): self.perevir(kontrol.p18b)
    def test_18_zbyrach_kartok(self): self.perevir(kontrol.p18c)
    def test_20_okhoplennia(self): self.perevir(kontrol.p20)
    def test_21_tezaurus_61(self): self.perevir(kontrol.p21a)
    def test_21_limit_pislia_filtra(self): self.perevir(kontrol.p21b)
    def test_21_porozhnii_kesh(self): self.perevir(kontrol.p21c)
    def test_21_vykonannia(self): self.perevir(kontrol.p21d)
    def test_36_zlytyi_151(self): self.perevir(kontrol.p36a)
    def test_36_zipsovanyi_216(self): self.perevir(kontrol.p36b)


class HudocZbirDubli(unittest.TestCase):
    """Збирання частинами (з 20.12.2026, реєстр пропозицій № 217): лічильник dubli розкладено за причинами;
    подвійний запис у самому HUDOC (той самий ID двічі за обох порядків і двічі за лічильником HUDOC за самим ID) —
    пояснений, а не «непояснено»; повтор на межі сторінок з пропуском — запис добирається зворотним порядком;
    документ, датований добою межі вікон (будь-яка година), — у двох вікнах (HUDOC виконує «<» з точністю до доби й
    включно), mezha_vikon."""
    CHASTYNY = [dict(zq="A", n=3, opys="W1, doctype=X", vikno="W1"), dict(zq="B", n=2, opys="W1, doctype=Y", vikno="W1"),
                dict(zq="C", n=4, opys="W2", vikno="W2"), dict(zq="D", n=2, opys="W3", vikno="W3"),
                dict(zq="E", n=1, opys="W4", vikno="W4", vid="2021-01-01T00:00:00.0Z")]
    VYDACHA = {("A", 0): "abc", ("A", 1): "cba", ("B", 0): "cd", ("B", 1): "dc", ("C", 0): "effi", ("C", 1): "iffe",
               ("D", 0): "gg", ("D", 1): "hg", ("E", 0): "i", ("E", 1): "i"}
    # c — у двох частинах однієї доби за багатозначним полем; f — HUDOC має два записи з одним ID; D — за спадного
    # порядку g повторився на межі сторінок, h пропущено; i датовано рівно межею W2/W4 — HUDOC віддає його в обох

    @staticmethod
    def lichba(zq, baza=None):   # HUDOC: 9 записів (f — двічі); за самим ID f — 2, за іншим ID — 1
        return 2 if 'itemid:"f"' in zq else 1 if "itemid:" in zq else 10

    def zibraty(self):
        from unittest.mock import patch

        def storinky(zq, polia, sort, limit, baza, filtr=None, stan=None):
            return [{"itemid": x, "kpdate": "2021-01-01T10:31:49" if x == "i" else "2019-05-05T00:00:00"}
                    for x in self.VYDACHA[(zq, int("Ascending" in sort))]]
        with patch.object(hudoc, "MEZHA", 5), patch.object(hudoc, "lichba", self.lichba), \
                patch.object(hudoc, "chastyny_za_datamy", lambda zq, baza: [dict(c) for c in self.CHASTYNY]), \
                patch.object(hudoc, "_storinky", storinky), patch("sys.stderr"):
            return hudoc.zbir_chastyn("Q", "itemid", "kpdate Descending", hudoc.ECHR)

    def test_prychyny_dubliv(self):
        rows, z = self.zibraty()
        self.assertEqual(sorted(r["itemid"] for r in rows), list("abcdefghi"))
        self.assertEqual(z["dubli"], 4)
        self.assertEqual(z.get("dubli_prychyny"), {"mezha_vikon": 1, "perekryttia_za_polem": 1, "povtory_storinok": 2,
                                                   "mizh_chastynamy_inshe": 0}, z)

    def test_podviinyi_zapys_hudoc_poiasneno(self):
        _, z = self.zibraty()
        self.assertEqual(z.get("podviini_zapysy_hudoc"), 1, z)
        self.assertEqual(z.get("podviini_pryklady"), ["f"], z)
        self.assertEqual((z["unikalnykh"], z["nepoiasneno"], z["nepovni_chastyny"], z["povne"]), (9, 0, [], True), z)

    def test_dobir_zvorotnym_poriadkom(self):
        _, z = self.zibraty()
        self.assertEqual(z.get("dobrano_zvorotnym"), 1, z)

    def test_povne_v_meta_indeksu(self):
        """Випуск 20.12.2026 (0.8.0): EXEC nepoiasneno 0, але povne = false — zibraty_indeks порівнював записи індексу
        з лічильником HUDOC без подвійних записів HUDOC."""
        import json, tempfile
        from unittest.mock import patch

        def zbir(zq, polia, sort, baza, obrobka=None, limit_chastyn=None, **k):
            ids = ["a", "b"] if baza == hudoc.ECHR else ["x", "y"]
            obrobka([{hudoc.ID_POLE[baza]: i} for i in ids])
            pod = 0 if baza == hudoc.ECHR else 1
            return [], {"hudoc": 2 + pod, "unikalnykh": 2, "dubli": pod, "podviini_zapysy_hudoc": pod,
                        "nepoiasneno": 0, "povne": True, "nepovni_chastyny": [], "perepovnennia": [], "riadkiv": 2 + pod,
                        "bez_daty": 0, "dubli_prychyny": {}}
        with tempfile.TemporaryDirectory() as t, patch.object(hudoc, "zbir_chastyn", zbir), \
                patch.object(hudoc, "zibraty_slovnyky", lambda: {}), patch("sys.stderr"):
            hudoc.zibraty_indeks(t, poznachky=False)
            m = json.load(open(os.path.join(t, "meta.json"), encoding="utf-8"))
        self.assertTrue(m["povnota"]["exec"]["povne"], m["povnota"]["exec"])
        self.assertTrue(m["povne_okhoplennia"])


class HudocPoznachkyPerekladiv(unittest.TestCase):
    """Позначки нумерації перекладів Мін'юсту (з 20.12.2026, реєстр пропозицій № 216): після збирання індексу —
    таблиця «itemid → позначки» (дублі, відокремлені, виправлені номери, пропуски) у hudoc.sqlite і TSV релізу;
    pereklad і punkt --pereklad показують позначки до цитування. HUDOC і реліз підмінено."""
    MJ = "CASE OF X v. UKRAINE - [Ukrainian Translation] by the Ministry of Justice of Ukraine"
    POCH = "<p>Delivers the following judgment, which was adopted on that date:</p>"
    D = " The Court reiterates the general principles of its case-law, which are well established and apply here."

    def setUp(self):
        import sqlite3, tempfile
        self.t = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.t.name, "hudoc.sqlite")
        con = sqlite3.connect(self.db)
        con.execute("CREATE TABLE echr (%s)" % ", ".join(f"{p} TEXT" for p in hudoc.POLIA_ECHR))
        for i, nm in (("001-1", self.MJ), ("001-2", self.MJ), ("001-3", self.MJ), ("001-4", "X - [Ukrainian Translation] Summary"),
                      ("001-5", self.MJ)):
            r = dict.fromkeys(hudoc.POLIA_ECHR, "")
            r.update(itemid=i, docname=nm, languageisocode="UKR", doctype="HJUDUKR", createddate="2020-01-01T00:00:00")
            con.execute(f"INSERT INTO echr VALUES ({','.join('?' * len(hudoc.POLIA_ECHR))})", [r[p] for p in hudoc.POLIA_ECHR])
        con.commit(); con.close()
        h = lambda *abz: self.POCH + "".join(f"<p>{a}</p>" for a in abz)
        self.html = {
            "001-1": h(*[f"{k}." + self.D for k in range(1, 4)], "3." + self.D, "4." + self.D),          # дубль § 3
            "001-2": h(*[f"{k}." + self.D for k in range(1, 6)] + ["6199." + self.D, "7." + self.D]),     # § 6 з «6199»
            "001-3": h("Текст без нумерації пунктів, лише абзаци, як у частині перекладів Мін'юсту."),
            "001-5": None}                                                                                 # HUDOC — помилка
        self.zapyty = []

    def tearDown(self):
        self.t.cleanup()

    def tekst_html(self, itemid):
        self.zapyty.append(itemid)
        if self.html.get(itemid) is None:
            raise SystemExit("HUDOC: HTTP 500")
        return hudoc.rozibraty(self.html[itemid])

    def zibraty(self, poperedni=None):
        from unittest.mock import patch
        with patch.object(hudoc, "tekst", self.tekst_html), patch("sys.stderr"):
            return hudoc.zibraty_poznachky(self.db, self.t.name, poperedni=poperedni)

    def test_poznachky_dokumenta(self):
        p = hudoc.rozibraty(self.html["001-2"])
        z = hudoc.poznachky_dokumenta(p)
        self.assertEqual((z["vypravleni"], z["dubli"], z["bez_nomeriv"]), ("6«6199»", "", 0), z)
        self.assertEqual(hudoc.poznachky_dokumenta(hudoc.rozibraty(self.html["001-1"]))["dubli"], "3")

    def test_tablytsia_v_indeksi_i_tsv(self):
        import sqlite3
        zv = self.zibraty()
        self.assertEqual(sorted(self.zapyty), ["001-1", "001-2", "001-3", "001-5"])   # резюме 001-4 не береться
        con = sqlite3.connect(self.db); con.row_factory = sqlite3.Row
        r = {x["itemid"]: dict(x) for x in con.execute("SELECT * FROM pozn_perekladiv")}
        self.assertEqual(r["001-1"]["dubli"], "3")
        self.assertEqual(r["001-3"]["bez_nomeriv"], "1")
        self.assertIn("HTTP 500", r["001-5"]["pomylka"])
        self.assertTrue(os.path.exists(os.path.join(self.t.name, "pereklady_poznachky.tsv")))
        self.assertEqual((zv["perekladiv"], zv["pereviryno"], zv["pomylok"], zv["z_poznachkamy"]), (4, 3, 1, 3), zv)

    def test_porozhnii_tekst_ne_bez_nomeriv(self):
        """Випуск 20.12.2026 (0.8.0): 001-221420 — HUDOC віддав порожній текст, а таблиця записала «без номерів пунктів»
        замість помилки (порожній розбір мав bez_nomeriv = 1)."""
        import sqlite3
        self.html["001-3"] = ""
        self.zibraty()
        con = sqlite3.connect(self.db); con.row_factory = sqlite3.Row
        r = dict(con.execute("SELECT * FROM pozn_perekladiv WHERE itemid='001-3'").fetchone())
        self.assertIn("порожн", r["pomylka"], r)
        self.assertNotEqual(r["bez_nomeriv"], "1", r)

    def test_poperedni_ne_perechytuiutsia(self):
        self.zibraty()
        poperedni = os.path.join(self.t.name, "pereklady_poznachky.tsv")
        import shutil
        shutil.copy(poperedni, poperedni + ".old")
        self.zapyty.clear()
        zv = self.zibraty(poperedni + ".old")
        self.assertEqual(self.zapyty, ["001-5"])   # повторюється лише документ із помилкою
        self.assertEqual(zv["z_poperednoho"], 3, zv)

    def test_staryi_bez_nomeriv_perechytuietsia_raz(self):
        """hudoc.py 0.10.1: рядок попереднього випуску «без номерів» без жодного пункту, записаний до правила 0.8.1
        (TSV без поля pozn), — можливо, порожній текст (001-221420 переходив із випуску у випуск як «без номерів»),
        тож перечитується один раз; рядки з пунктами й рядки за новими правилами (pozn = 2) — без запиту."""
        import csv, sqlite3
        stari = [k for k in hudoc.POZN_POLIA if k != "pozn"]
        poperedni = os.path.join(self.t.name, "stara.tsv")
        with open(poperedni, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=stari, delimiter="\t", lineterminator="\n")
            w.writeheader()
            for i, punktiv, bez in (("001-1", 4, 0), ("001-2", 7, 0), ("001-3", 0, 1)):
                w.writerow(dict(dict.fromkeys(stari, ""), itemid=i, createddate="2020-01-01T00:00:00",
                                rozbir=str(hudoc.ROZBIR_VERSIA), punktiv=punktiv, bez_nomeriv=bez, pereviryno="2026-12-20"))
        self.html["001-3"] = ""                       # HUDOC віддає порожній текст
        zv = self.zibraty(poperedni)
        self.assertEqual(sorted(self.zapyty), ["001-3", "001-5"])
        self.assertEqual((zv["z_poperednoho"], zv["povtorno_bez_nomeriv"]), (2, 1), zv)
        con = sqlite3.connect(self.db); con.row_factory = sqlite3.Row
        r = {x["itemid"]: dict(x) for x in con.execute("SELECT * FROM pozn_perekladiv")}
        con.close()
        self.assertIn("порожн", r["001-3"]["pomylka"], r["001-3"])
        self.assertEqual({x["pozn"] for x in r.values()}, {hudoc.POZN_VERSIA})
        # справжній текст без номерів за новими правилами — наступного разу без запиту
        self.html["001-3"] = self.POCH + "<p>Текст без нумерації пунктів, лише абзаци.</p>"
        self.zibraty(os.path.join(self.t.name, "pereklady_poznachky.tsv"))
        nova = os.path.join(self.t.name, "nova.tsv")
        os.replace(os.path.join(self.t.name, "pereklady_poznachky.tsv"), nova)
        self.zapyty.clear()
        zv = self.zibraty(nova)
        self.assertEqual(self.zapyty, ["001-5"])
        self.assertEqual(zv["povtorno_bez_nomeriv"], 0, zv)

    def test_punkt_i_pereklad_pokazuiut(self):
        import io, contextlib
        from types import SimpleNamespace
        from unittest.mock import patch
        self.zibraty()
        u = hudoc.klasyfikuvaty_pereklad({"itemid": "001-2", "docname": self.MJ})
        with patch.object(hudoc, "indeks_db", lambda: self.db), patch.object(hudoc, "tekst", self.tekst_html), \
                patch.object(hudoc, "metadani_dok", lambda x: {"itemid": x}), patch.object(hudoc, "pereklady_aktu", lambda m: [u]), \
                patch.object(hudoc, "vybraty_pereklad", lambda m, pp: (u, "", [u])), patch.object(hudoc, "nazva_ukr", lambda x: ""), \
                patch.object(hudoc, "onovyty_indeks", lambda **k: self.db), patch("sys.stderr"):
            self.html["001-9"] = self.html["001-2"]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                hudoc.cmd_punkt(SimpleNamespace(itemid="001-9", punkty="6", pereklad=True, dumka=False))
            self.assertIn("Позначки нумерації перекладу", out.getvalue())
            self.assertIn("§ 6 (у джерелі «6199»)", out.getvalue())
            ryadky = []
            with patch.object(hudoc, "ukr_pereklady", lambda **k: [dict(u)]), \
                    patch.object(hudoc, "zapysaty", lambda r, *a, **k: ryadky.extend(r)):
                hudoc.cmd_pereklad(SimpleNamespace(sprava="12345/10", vyvid=None, bez_nazv=True))
            self.assertIn("§ 6 (у джерелі «6199»)", ryadky[0].get("poznachky", ""), ryadky)
class AudytEtap4(unittest.TestCase):
    """Аудит практики, етап 4 (20.12.2026): CODICES і Суд ЄС — копії codices.py і cjeu.py (№ 23, 28, 32, 33, 34).
    Перевірки спільні з audyt_kontrol_praktyky.py 1.3.0; № 22, 26, 27, 29, 31 стосуються збирачів і перевіряються в
    репозиторіях-джерелах (codices-indeks, cjeu-cellar, cjeu-indeks) і в контролі на пакеті аудиту."""

    def perevir(self, f, m):
        symptom, vyvid = f(m)
        self.assertFalse(symptom, vyvid)

    def test_23_tochni_posylannia_espl(self): self.perevir(kontrol.p23a, codices)
    def test_23_zhyvo_tochnyi_kod(self): self.perevir(kontrol.p23b, codices)
    def test_28_konflikt_u_reiestri(self): self.perevir(kontrol.p28, cjeu)
    def test_32_cjeu_bez_khesha(self): self.perevir(kontrol.p32a, cjeu)
    def test_32_codices_bez_khesha(self): self.perevir(kontrol.p32b, codices)
    def test_33_cjeu_kliient(self): self.perevir(kontrol.p33a, cjeu)
    def test_33_codices_kliient(self): self.perevir(kontrol.p33b, codices)
    def test_34_cjeu_nul(self): self.perevir(kontrol.p34, cjeu)
    def test_34_codices_nul(self): self.perevir(kontrol.p34, codices)


def _smysl_pakety():
    try:
        import numpy, bm25s, Stemmer  # noqa: F401
        return True
    except ImportError:
        return False


@unittest.skipUnless(_smysl_pakety(), "потрібні numpy, bm25s, PyStemmer (у GitHub Actions ставляться окремим кроком)")
class AudytEtap5Smysl(unittest.TestCase):
    """Аудит практики, етап 5 (20.12.2026): smysl_poshuk.py 1.1.0 — № 9 (протокол P19: стале сортування, JSON
    відтворюваності, розбір місць еталонного акта) і № 32 (SHA-256, змінений файл, переопублікований тег, обрив між
    частинами, похідний кеш). Перевірки спільні з audyt_kontrol_praktyky.py 1.4.0; модель запиту не потрібна."""

    @classmethod
    def setUpClass(cls):
        cls.smysl = zavantazhyty("smysl_poshuk_e5", "smysl_poshuk.py")

    def perevir(self, f):
        symptom, vyvid = f(self.smysl)
        self.assertFalse(symptom, vyvid)

    def test_09_stalyi_poriadok_rivnykh(self): self.perevir(kontrol.p09a)
    def test_09_json_vidtvoriuvanosti(self): self.perevir(kontrol.p09b)
    def test_09_rozbir_etalona(self): self.perevir(kontrol.p09c)
    def test_32_smysl_tsilisnist(self): self.perevir(kontrol.p32g)

    def test_09_porivniaty(self):
        """--porivniaty: та сама стабільна частина — код 0; інший порядок видачі — код 1."""
        import json, tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t:
            a = {"vidtvoriuvanist": {"parametry": {"n": 2}}, "rezultaty": [
                {"misce": 1, "nomer": "1", "punkt": "1", "komponenty": {"fragment": 5, "bal": 0.5}}],
                "nestabilne": {"chas_s": 1}}
            b = json.loads(json.dumps(a)); b["nestabilne"]["chas_s"] = 9
            c = json.loads(json.dumps(a)); c["rezultaty"][0]["komponenty"]["fragment"] = 6
            for n, d in (("a", a), ("b", b), ("c", c)):
                with open(f"{t}/{n}.json", "w", encoding="utf-8") as f:
                    json.dump(d, f)
            self.assertEqual(self.smysl.porivniaty(f"{t}/a.json", f"{t}/b.json"), [])
            self.assertTrue(self.smysl.porivniaty(f"{t}/a.json", f"{t}/c.json"))
            with patch.object(sys, "argv", ["s", "--porivniaty", f"{t}/a.json", f"{t}/c.json"]), patch("sys.stdout"):
                self.assertEqual(self.smysl.main(), 1)

    def test_09_model_fiksovana_reviziia(self):
        self.assertNotIn("/resolve/main/", self.smysl.HF)
        self.assertIn(self.smysl.MODEL_REVISIIA, self.smysl.HF)
        self.assertEqual(sorted(self.smysl.MODEL_FILES), sorted(["model.onnx", "model.onnx_data",
                                                                  "Constant_7_attr__value", "tokenizer.json"]))


class AudytEtap5Hudoc(unittest.TestCase):
    """Аудит практики, етап 5 (20.12.2026): hudoc.py 0.9.0 — № 32 (індекс без SHA-256 не активується, змінена локальна
    база виявляється, обрив між частинами — попередній цілий комплект)."""

    def test_32_hudoc_tsilisnist(self):
        symptom, vyvid = kontrol.p32v(hudoc)
        self.assertFalse(symptom, vyvid)

    def test_32_meta_zbirky_mae_sha_kozhnoho_failu(self):
        """Збирання пише fajly.<файл>.sha256 для кожного файла випуску (клієнт без суми файл не бере)."""
        import inspect
        self.assertIn('meta["fajly"]', inspect.getsource(hudoc.zibraty_indeks))
        self.assertEqual(hudoc.sha_vypusku({"fajly": {"slovnyky.json": {"sha256": "a" * 64}}}, "slovnyky.json"), "a" * 64)
        self.assertIsNone(hudoc.sha_vypusku({}, "slovnyky.json"))


class AudytRaund3(unittest.TestCase):
    """Аудит практики, рецензія раунду 3 (20.12.2026; документ проєкту «Аудит_практики_раунд_3_рішення_і_план.md»):
    тести аудитора (Praktyka_R3_tests.py, extra.py) у межах sdi-tools — Н1, Н2, № 3 (повтор «2.1»), Н7, Н9, Н12.
    На коді плагіна 1.70.0 падають усі, крім позитивних контролів (test_N1_bez_id, перший випадок Н7)."""

    @classmethod
    def setUpClass(cls):
        cls.smysl = zavantazhyty("smysl_poshuk_r3", "smysl_poshuk.py")
        cls.paket = zavantazhyty("audyt_testy_paketa_r3", "audyt_testy_paketa.py")

    def perevir(self, f, m):
        symptom, vyvid = f(m)
        self.assertFalse(symptom, vyvid)

    # Н1
    def test_N1_konflikt_dat_i_provadzhen(self): self.perevir(kontrol.pN1, praktyka)

    def test_N1_bez_id_ne_hrupuietsia(self):
        self.assertEqual(len(praktyka.zghrupuvaty_vpvs([{}, {}])), 2)

    def test_N1_perestanovka_riadkiv(self):
        rows = [dict(_vpvs=True, edrsr="9", case="1/2", date=d) for d in ("", "01.02.2025", "02.02.2025")]
        for r in (rows, rows[::-1]):
            self.assertTrue(praktyka.zghrupuvaty_vpvs([dict(x) for x in r])[0].get("_konflikt"))

    # Н2 — межі run у DOCX ВП ВС
    def test_N2_mezhi_run(self): self.perevir(kontrol.pN2, praktyka)

    def test_N2_defis_tab_br(self):
        import tempfile, zipfile
        xml = ('<w:document xmlns:w="urn:w"><w:body><w:p><w:r><w:t>судово-</w:t></w:r><w:r><w:t>медична</w:t>'
               '<w:tab/><w:t>експертиза</w:t><w:br/><w:t>від </w:t><w:t>суду</w:t></w:r></w:p></w:body></w:document>')
        with tempfile.TemporaryDirectory() as t:
            f = os.path.join(t, "a.docx")
            with zipfile.ZipFile(f, "w") as z:
                z.writestr("word/document.xml", xml)
            self.assertEqual(praktyka.convert(f), "судово-медична експертиза від суду")

    def test_N2_kesh_novoho_rozboru(self):
        """Старий кеш тексту ВП ВС (розбір до 1.5.0) не читається: інша назва файла кешу."""
        import inspect
        self.assertIn(".vpvs3.txt", inspect.getsource(praktyka.text_of))

    # № 3: повтор підпункту
    def test_03_povtor_pidpunktu(self):
        self.assertEqual([x for x, _ in praktyka.rozmityty(["2. Abc", "2.1. Foo", "2.1. Bar"])], ["2", "2.1", ""])

    # Н7
    def test_N7_porivniaty(self): self.perevir(kontrol.pN7, self.smysl)

    def test_porivniaty_bal_na_mezhi_vidboru(self):
        """P19 на NAS 21.12.2026 (smysl_poshuk.py 1.2.2): бал на межі K — з допуском, як решта балів; кількість рівних за
        межею — точно; понад допуск — розбіжність."""
        import json, pathlib, tempfile

        def dani(v, b, n=0):
            return {"rezultaty": [], "vidtvoriuvanist": {"mezha_K": {"vektor": {"bal_K": v, "rivnykh_za_mezheiu": n},
                                                                     "bm25": {"bal_K": b, "rivnykh_za_mezheiu": 0}}}}
        with tempfile.TemporaryDirectory() as t:
            f = [str(pathlib.Path(t) / x) for x in "ab"]
            for d, ochik in ((dani(0.5277502536773682, 4.29), 0), (dani(0.5279, 4.29), 1), (dani(0.5277501344680786, 4.2902), 1),
                             (dani(0.5277501344680786, 4.29, 1), 1)):
                for p, x in zip(f, (dani(0.5277501344680786, 4.29), d)):
                    pathlib.Path(p).write_text(json.dumps(x), encoding="utf-8")
                self.assertEqual(len(self.smysl.porivniaty(*f)), ochik, d)

    # Н9 — тести пакета: порожній набір і неповний перелік обов'язкових методів
    def _paket(self, nabory, z_codices):
        import pathlib, tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t:
            for name in ("sdi-tools", "cjeu-indeks") + (("codices-indeks",) if z_codices else ()):
                p = pathlib.Path(t) / "03_kod" / name / "tests"
                p.mkdir(parents=True)
                if name != "codices-indeks":
                    fn = "test_vrp_kesh.py" if name == "sdi-tools" else "test_zbir.py"
                    (p / fn).write_text("import unittest\nclass T(unittest.TestCase):\n    def test_one(self): pass\n")
            with patch.object(self.paket, "NABORY", [self.paket.NABORY[i] for i in nabory]), patch("sys.stdout"):
                return self.paket.vykonaty(pathlib.Path(t))

    def test_N9_porozhnii_nabir(self):
        self.assertFalse(self._paket([1, 3, 5], True)["dobre"])

    def test_N9_nepovnyi_pereli_oboviazkovykh(self):
        self.assertFalse(self._paket([1, 5], False)["dobre"])

    # етап R3-4 (Н8, Н13): тести протоколу P19 sdi-poshuk — у пакеті і в наборах audyt_testy_paketa.py
    def test_R3_4_nabir_sdi_poshuk(self):
        import json, pathlib, tempfile
        from unittest.mock import patch
        nabir = [n for n in self.paket.NABORY if n[1] == "sdi-poshuk"]
        self.assertEqual(nabir, [("sdi-poshuk: test_p19", "sdi-poshuk", ("discover", "tests", "test_p19*.py"))])
        for z_testamy in (True, False):
            with tempfile.TemporaryDirectory() as t:
                if z_testamy:
                    p = pathlib.Path(t) / "03_kod" / "sdi-poshuk" / "tests"
                    p.mkdir(parents=True)
                    (p / "test_p19.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test_one(self): pass\n")
                with patch.object(self.paket, "NABORY", nabir), patch("sys.stdout"):
                    rez = self.paket.vykonaty(pathlib.Path(t))
            self.assertEqual(rez["nabory"][0]["stan"], "добре" if z_testamy else "немає в пакеті")
        with open(os.path.join(KORIN, "skily_audyt.json"), encoding="utf-8") as f:
            faily = json.load(f)["temy"]["praktyka_r3"]["repo_dodatkovo"]["sdi-poshuk"]["faily"]
        self.assertTrue({"otsinka/p19_matrix.py", "tests/test_p19.py", "zbirka/zberihaty_relizy.txt"} <= set(faily))

    # Звірка розбору DOCX ВП ВС з еталоном (vpvs_docx_zvirka.py)
    def test_vpvs_docx_zvirka(self):
        import pathlib, subprocess, tempfile
        with tempfile.TemporaryDirectory() as t:
            teka = pathlib.Path(t) / "docx"; teka.mkdir()
            kontrol._docx(str(teka), [[("1.", False), ("Текст пункту", False)], [("2. Далі", False)]])
            (teka / "t.docx").rename(teka / "F1.docx")
            reg = pathlib.Path(t) / "reg.csv"
            reg.write_text("id,title\nF1,ВП-ВС_01.01.2026_990scgc-1-26.docx\n", encoding="utf-8")
            et = pathlib.Path(t) / "et.csv"
            skr = os.path.join(KORIN, "vpvs_docx_zvirka.py")
            vyklyk = [sys.executable, "-I", skr, "--reg-vpvs", str(reg), "--teka", str(teka), "--etalon", str(et)]
            self.assertEqual(subprocess.run(vyklyk + ["--zapysaty"], capture_output=True).returncode, 0)
            r = subprocess.run(vyklyk, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("розбіжностей 0", r.stdout)
            et.write_text(et.read_text(encoding="utf-8").replace(",1 2,", ",1,").replace(",2,1 ", ",1,1 "),
                          encoding="utf-8")
            r = subprocess.run(vyklyk, capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("РОЗБІЖНІСТЬ", r.stdout)

    # Н12 — резолютивна частина порівнюється повністю
    def test_N12_kinets_tekstu(self):
        class Parser:
            def rozbyty(self, html):
                return {"rezoliutyvna": ("On those grounds, the Court hereby: " + "declares " * 800).strip()[:-1]}
        self.assertTrue(kontrol.p26b(Parser())[0])


class AudytRaund3Hudoc(unittest.TestCase):
    """Аудит практики, рецензія раунду 3, етап R3-2 (20.12.2026): hudoc.py 0.10.0 — Н3 (резюме перед «[Ukrainian
    Translation]») і Н6 (покоління індексу: перевірений комплект в окремій теці, одне перемикання покажчика, читач
    тримає своє покоління, прибирання старих поколінь). Тести аудитора (Praktyka_R3_tests.py: test_N3_prefix_*,
    test_N6_install; extra.py: test_classification_pair, test_failure_and_reader) і нові тести очищення. На hudoc.py
    0.9.0 падають усі, крім test_N6_install (позитивний контроль: збій заміни словників і в 0.9.0 не чіпав бази)."""

    def setUp(self):
        import pathlib, tempfile
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.t = pathlib.Path(self._t.name)
        if hasattr(hudoc, "_zamky"):
            self.addCleanup(self._kinets_procesu)

    # ---------- Н3 ----------
    def _rezume(self, tytul):
        d = hudoc.klasyfikuvaty_pereklad(dict(itemid="test", docname=tytul + " – CASE X [Ukrainian Translation] by the "
                                                                                  "Ministry of Justice of Ukraine"))
        self.assertNotEqual(d["vyd"], "повний переклад")

    def test_N3_prefix_ua(self): self._rezume("Резюме")

    def test_N3_prefix_en(self): self._rezume("Legal summary")

    def test_N3_para_perekladu(self):
        """extra.py test_classification_pair: резюме з префіксом не стає парою оригіналу."""
        for prefix, ok in [("", True), ("Резюме ", False), ("Legal summary ", False)]:
            row = hudoc.klasyfikuvaty_pereklad(dict(itemid="B", ecli="E", docname=prefix + "CASE X [Ukrainian Translation]"))
            self.assertEqual(bool(hudoc.vybraty_pereklad(dict(itemid="A", ecli="E"), [row])[0]), ok, prefix)

    # ---------- Н6: допоміжне ----------
    def _vypusk(self, mitka):
        """Тека релізу: hudoc.sqlite.gz (echr з одним рядком mitka), slovnyky.json, meta.json із SHA-256."""
        import gzip, hashlib, json, sqlite3
        d = self.t / ("reliz-" + mitka)
        d.mkdir()
        db = d / "x.sqlite"
        con = sqlite3.connect(db); con.execute("CREATE TABLE echr(itemid TEXT)")
        con.execute("INSERT INTO echr VALUES (?)", (mitka,)); con.commit(); con.close()
        (d / "hudoc.sqlite.gz").write_bytes(gzip.compress(db.read_bytes()))
        db.unlink()
        (d / "slovnyky.json").write_text(json.dumps({"tag": mitka}), encoding="utf-8")
        meta = {"zibrano": "2026-12-20T00:00:" + mitka[-2:].rjust(2, "0") + "Z", "echr": 1,
                "sha256_gz": hashlib.sha256((d / "hudoc.sqlite.gz").read_bytes()).hexdigest(),
                "fajly": {"slovnyky.json": {"sha256": hashlib.sha256((d / "slovnyky.json").read_bytes()).hexdigest()}}}
        (d / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        return d

    def _onovyty(self, reliz, kesh):
        """onovyty_indeks(prymusovo=True) з релізом із теки reliz (мережу підмінено); повертає (шлях бази, журнал)."""
        import contextlib, contextvars, io, shutil
        from unittest.mock import patch

        def zav(url, sh):
            shutil.copy(reliz / url.rsplit("/", 1)[1], sh)

        def urlopen(req, timeout=None):
            return kontrol._V((reliz / "meta.json").read_bytes())

        def zapusk():
            with patch.object(hudoc, "KESH", str(kesh)), patch.object(hudoc, "zavantazhyty", zav), \
                    patch.object(hudoc.urllib.request, "urlopen", urlopen), contextlib.redirect_stderr(io.StringIO()) as e:
                return hudoc.onovyty_indeks(prymusovo=True), e.getvalue()
        try:
            return contextvars.Context().run(zapusk)   # кожен запуск — як окремий процес CLI (свій закріплений покажчик)
        finally:
            self._kinets_procesu()

    def _kinets_procesu(self):
        """Кінець «процесу» CLI: замки поколінь, які він тримав, відпускаються (як під час виходу процесу)."""
        z = getattr(hudoc, "_zamky", {})
        for f in z.values():
            f.close()
        z.clear()

    def _mitka(self, db):
        import sqlite3
        con = sqlite3.connect(db)
        try:
            return con.execute("SELECT itemid FROM echr").fetchone()[0]
        finally:
            con.close()

    def _pokolinnia(self, kesh):
        return sorted(x.name for x in (kesh / "indeks").iterdir() if x.is_dir() and x.name.startswith("gen-"))

    def _chytach(self, kesh):
        """Окремий процес-читач: закріплює активне покоління (indeks_db), друкує мітку, чекає файла stop."""
        import subprocess, time
        kod = ("import importlib.util,sys,os,time,sqlite3\n"
               "s=importlib.util.spec_from_file_location('h',sys.argv[1]);h=importlib.util.module_from_spec(s);"
               "s.loader.exec_module(h)\n"
               "h.KESH=sys.argv[2];db=h.indeks_db();c=sqlite3.connect(db);"
               "print(c.execute('SELECT itemid FROM echr').fetchone()[0],flush=True);c.close()\n"
               "while not os.path.exists(sys.argv[3]): time.sleep(0.05)\n"
               "print(sqlite3.connect(h.indeks_db()).execute('SELECT itemid FROM echr').fetchone()[0],flush=True)\n")
        stop = self.t / ("stop-" + str(time.time_ns()))
        pr = subprocess.Popen([sys.executable, "-I", "-c", kod, hudoc.__file__, str(kesh), str(stop)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        pershyi = pr.stdout.readline().strip()

        def zupynyty():
            stop.touch()
            out, err = pr.communicate(timeout=30)
            return out.strip(), err
        return pershyi, zupynyty

    # ---------- Н6: тести аудитора ----------
    def test_N6_install(self):
        """Praktyka_R3_tests.py test_N6_install: збій заміни словників не чіпає попередньої бази й словників."""
        import gzip, hashlib, os
        from unittest.mock import patch
        k = self.t / "indeks"; k.mkdir()
        db = k / "hudoc.sqlite"; db.write_bytes(b"old")
        sl = self.t / "slovnyky.json"; sl.write_bytes(b"{}")
        files = {"hudoc.sqlite.gz": gzip.compress(b"new"), "slovnyky.json": b'{"new":1}'}
        meta = {"sha256_gz": hashlib.sha256(files["hudoc.sqlite.gz"]).hexdigest(),
                "fajly": {"slovnyky.json": {"sha256": hashlib.sha256(files["slovnyky.json"]).hexdigest()}}}
        orig = os.replace

        def move(a, b):
            if os.path.abspath(b) == str(sl):
                raise OSError("simulated")
            orig(a, b)

        def download(url, dst):
            with open(dst, "wb") as f:
                f.write(files[url.split("/")[-1]])
        with patch.object(hudoc, "KESH", str(self.t)), patch.object(hudoc, "zavantazhyty", download), \
                patch.object(os, "replace", move), patch("sys.stderr"):
            try:
                hudoc.aktyvuvaty_indeks(meta)
            except (OSError, hudoc.KomplektNeAktyvovano):
                pass
        self.assertEqual((db.read_bytes(), sl.read_bytes()), (b"old", b"{}"))

    def test_N6_zbii_i_chytach(self):
        """extra.py test_failure_and_reader: читач лишається на своєму поколінні; збій перед заміною бази, словників чи
        покажчика не змінює активного; новий випуск після збоїв — активний; чужі словники в теці — база не цілісна."""
        import contextvars, gzip, hashlib, json, os, pathlib, sqlite3
        from unittest.mock import patch
        (self.t / "indeks").mkdir()

        def release(tag):
            f = self.t / tag
            db = sqlite3.connect(f); db.execute("CREATE TABLE echr(itemid TEXT)")
            db.execute("INSERT INTO echr VALUES (?)", (tag,)); db.commit(); db.close()
            files = {"hudoc.sqlite.gz": gzip.compress(f.read_bytes()), "slovnyky.json": json.dumps({"tag": tag}).encode()}
            meta = {"sha256_gz": hashlib.sha256(files["hudoc.sqlite.gz"]).hexdigest(),
                    "fajly": {"slovnyky.json": {"sha256": hashlib.sha256(files["slovnyky.json"]).hexdigest()}}}

            def download(url, dst):
                pathlib.Path(dst).write_bytes(files[url.split("/")[-1]])
            with patch.object(hudoc, "zavantazhyty", download):
                hudoc.aktyvuvaty_indeks(meta)

        def current():
            path = hudoc.indeks_db()
            self.assertTrue(path)
            db = sqlite3.connect(path)
            try:
                return db.execute("SELECT itemid FROM echr").fetchone()[0], hudoc.slovnyky()["tag"]
            finally:
                db.close()
        with patch.object(hudoc, "KESH", str(self.t)), patch.object(hudoc, "zibraty_slovnyky", side_effect=AssertionError), \
                patch("sys.stderr"):
            contextvars.Context().run(release, "A")
            reader = contextvars.Context()
            self.assertEqual(reader.run(current), ("A", "A"))
            move = os.replace
            for i, name in enumerate(["hudoc.sqlite", "slovnyky.json", "active"]):
                def crash(src, dst, name=name):
                    if pathlib.Path(dst).name == name:
                        raise OSError("simulated")
                    move(src, dst)
                with patch.object(os, "replace", crash), self.assertRaises((OSError, hudoc.KomplektNeAktyvovano)):
                    contextvars.Context().run(release, "B" + str(i))
                self.assertEqual(contextvars.Context().run(current), ("A", "A"), name)
            contextvars.Context().run(release, "C")
            self.assertEqual(contextvars.Context().run(current), ("C", "C"))
            self.assertEqual(reader.run(current), ("A", "A"))
            self.assertEqual(len(self._pokolinnia(self.t)), 2, "збій лишив неповну теку покоління")

            def zipsuvaty():
                pathlib.Path(hudoc.indeks_teka(), "slovnyky.json").write_text('{"tag":"wrong"}')
                return hudoc.indeks_db()
            self.assertIsNone(contextvars.Context().run(zipsuvaty))

    # ---------- Н6: очищення поколінь (нові) ----------
    def test_N6_chotyry_vypusky_dva_pokolinnia(self):
        """Чотири випуски поспіль: лишаються активне й одне попереднє; у журналі — звільнене місце."""
        kesh = self.t / "kesh"
        for i, m in enumerate(["R01", "R02", "R03", "R04"]):
            db, log = self._onovyty(self._vypusk(m), kesh)
            self.assertEqual(self._mitka(db), m)
            self.assertEqual(len(self._pokolinnia(kesh)), min(i + 1, 2), log)
        self.assertIn("звільнено", log)

    def test_N6_chytach_trymaie_staroie(self):
        """Читач в окремому процесі тримає покоління R01: два наступні оновлення його не видаляють (читач і далі читає
        R01), після завершення читача — наступне оновлення видаляє."""
        kesh = self.t / "kesh"
        self._onovyty(self._vypusk("R01"), kesh)
        r01 = self._pokolinnia(kesh)
        pershyi, zupynyty = self._chytach(kesh)
        self.assertEqual(pershyi, "R01")
        for m in ("R02", "R03"):
            _, log = self._onovyty(self._vypusk(m), kesh)
        self.assertIn(r01[0], self._pokolinnia(kesh), log)
        self.assertEqual(len(self._pokolinnia(kesh)), 3)
        self.assertIn("зайняті читачами", log)
        out, err = zupynyty()
        self.assertEqual(out.split(), ["R01"], err[-2000:])   # перший рядок прочитано раніше (pershyi)
        _, log = self._onovyty(self._vypusk("R04"), kesh)
        self.assertNotIn(r01[0], self._pokolinnia(kesh), log)
        self.assertEqual(len(self._pokolinnia(kesh)), 2)

    def test_N6_stara_rozkladka(self):
        """Розкладка до 0.10.0 (база, meta.json, lokalni.json у корені indeks/, словники в корені кешу) без
        підтвердженого стану не читається (повторне завантаження в покоління); після першого перемикання файли кореня
        видаляються, звільнене місце — у журналі."""
        import json, os, shutil
        kesh = self.t / "kesh"
        idx = kesh / "indeks"; idx.mkdir(parents=True)
        db, _ = self._onovyty(self._vypusk("R00"), self.t / "dzherelo")
        for x in ("hudoc.sqlite", "meta.json", "lokalni.json"):
            shutil.copy(os.path.join(os.path.dirname(db), x), idx / x)
        (kesh / "slovnyky.json").write_text(json.dumps({"tag": "R00"}), encoding="utf-8")
        db, log = self._onovyty(self._vypusk("R01"), kesh)
        self.assertEqual(self._mitka(db), "R01")
        self.assertFalse(any((idx / x).exists() for x in ("hudoc.sqlite", "meta.json", "lokalni.json")), log)
        self.assertFalse((kesh / "slovnyky.json").exists())
        self.assertIn("звільнено", log)
        self.assertEqual(len(self._pokolinnia(kesh)), 1)

    def test_N6_nezavershene_pokolinnia(self):
        """Незавершена тека novyi-*: свіжа (може писати інший процес) чи під замком — лишається; стара без замка —
        видаляється."""
        import os
        kesh = self.t / "kesh"
        self._onovyty(self._vypusk("R01"), kesh)
        idx = kesh / "indeks"
        svizha, stara, zamknena = idx / "novyi-svizha", idx / "novyi-stara", idx / "novyi-zamknena"
        for d in (svizha, stara, zamknena):
            d.mkdir(); (d / "hudoc.sqlite.gz").write_bytes(b"x" * 1000)
        for d in (stara, zamknena):
            os.utime(d, (1, 1))
        z = hudoc._zamok(str(zamknena), vykliuchnyi=True) if hasattr(hudoc, "_zamok") else None
        try:
            self._onovyty(self._vypusk("R02"), kesh)
        finally:
            if z:
                z.close()
        self.assertTrue(svizha.exists())
        self.assertFalse(stara.exists())
        self.assertTrue(zamknena.exists())


class AudytRaund3Smysl(unittest.TestCase):
    """Аудит практики, рецензія раунду 3, Н6 для smysl_poshuk.py 1.2.0 (виконано разом з етапом R3-2, «Можливості
    покращення»): покоління комплектів, читач тримає свою теку, очищення до активного й одного попереднього (і похідного
    кешу). Тест аудитора extra.py test_same_tag_switch, нові і контроль Н6с. На 1.1.1 падають усі 5. Потрібні numpy, bm25s, PyStemmer."""

    @classmethod
    def setUpClass(cls):
        try:
            kontrol._smysl_paket()
        except Exception as e:  # noqa: BLE001
            raise unittest.SkipTest(f"немає залежностей смислового пошуку: {e}")
        cls.m = zavantazhyty("smysl_poshuk_r3s", "smysl_poshuk.py")

    def setUp(self):
        import pathlib, tempfile
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.t = pathlib.Path(self._t.name)
        self.kesh = self.t / "kesh"
        self.addCleanup(self._kinets_procesu)

    def _kinets_procesu(self):
        z = getattr(self.m, "_zamky", {})
        for f in z.values():
            f.close()
        z.clear()

    def _reliz(self, teg, teksty=None):
        d = self.t / ("r-" + teg)
        kontrol._smysl_reliz(self.m, str(d), teg=teg, teksty=teksty)
        return d

    def _aktyvuvaty(self, teg, teksty=None, z_pokhidnym=True):
        """Один «процес»: indeks() з релізом teg (gh підмінено), за потреби — похідний кеш (Indeks), потім вихід."""
        from unittest.mock import patch
        g = kontrol._GhRelizy({teg: str(self._reliz(teg, teksty))}, teg)
        d, meta, log = kontrol._smysl_vyklyk(self.m, g, self.kesh)
        self.assertTrue(d, log)
        if z_pokhidnym:
            with patch.object(self.m, "CACHE", str(self.kesh)):
                self.m.Indeks(d, meta)
        self._kinets_procesu()
        return d, log

    def _teky(self):
        import os
        return sorted(x for x in os.listdir(self.kesh) if x.startswith(("gen-", "indeks-")))

    def test_N6_toi_samyi_teg(self):
        """extra.py test_same_tag_switch: переопублікований тег — нове покоління; збій перемикання aktyvnyi.json лишає
        попередній комплект; повтор — новий; обидві теки цілі."""
        import os, pathlib
        from unittest.mock import patch
        teg = "indeks-T1"
        a, b = self._reliz(teg), self.t / "b"
        kontrol._smysl_reliz(self.m, str(b), teg=teg, teksty=kontrol.SMYSL_TEKSTY[::-1])
        g = kontrol._GhRelizy({teg: str(a)}, teg)
        first, meta, log = kontrol._smysl_vyklyk(self.m, g, self.kesh)
        self.assertTrue(first, log)
        g.relizy[teg] = str(b)
        move = os.replace

        def crash(src, dst):
            if pathlib.Path(dst).name == "aktyvnyi.json":
                raise OSError("simulated")
            move(src, dst)
        with patch.object(os, "replace", crash):
            second, other, log = kontrol._smysl_vyklyk(self.m, g, self.kesh)
        self.assertEqual((first, meta), (second, other), log)
        third, changed, log = kontrol._smysl_vyklyk(self.m, g, self.kesh)
        self.assertNotEqual(first, third)
        self.assertTrue(kontrol._sha_teky(first, meta) and kontrol._sha_teky(third, changed))

    def test_N6_chotyry_vypusky(self):
        """Чотири релізи: лишаються два комплекти (активний і попередній) і два набори похідного кешу; у журналі —
        звільнене місце."""
        import os
        for i, teg in enumerate(["indeks-A", "indeks-B", "indeks-C", "indeks-D"]):
            d, log = self._aktyvuvaty(teg, kontrol.SMYSL_TEKSTY[i:] + kontrol.SMYSL_TEKSTY[:i])
            self.assertEqual(len(self._teky()), min(i + 1, 2), log)
            self.assertEqual(len(os.listdir(self.kesh / "pokhidne")), min(i + 1, 2), log)
        self.assertIn("звільнено", log)

    def test_N6_chytach_trymaie(self):
        """Читач в окремому процесі тримає теку першого комплекту: два наступні релізи її не видаляють; після виходу
        читача — наступний реліз видаляє."""
        import subprocess, time
        d1, _ = self._aktyvuvaty("indeks-A", z_pokhidnym=False)
        stop = self.t / "stop"
        kod = ("import importlib.util,sys,os,time\n"
               "s=importlib.util.spec_from_file_location('m',sys.argv[1]);m=importlib.util.module_from_spec(s);"
               "s.loader.exec_module(m)\n"
               "m._trymaty(sys.argv[2]);print('ok',flush=True)\n"
               "while not os.path.exists(sys.argv[3]): time.sleep(0.05)\n")
        pr = subprocess.Popen([sys.executable, "-I", "-c", kod, self.m.__file__, d1, str(stop)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            self.assertEqual(pr.stdout.readline().strip(), "ok")
            for teg, n in (("indeks-B", 1), ("indeks-C", 2)):
                _, log = self._aktyvuvaty(teg, kontrol.SMYSL_TEKSTY[n:] + kontrol.SMYSL_TEKSTY[:n], z_pokhidnym=False)
            self.assertTrue(os.path.isdir(d1), log)
            self.assertEqual(len(self._teky()), 3)
            self.assertIn("зайняті читачами", log)
        finally:
            stop.touch()
            pr.communicate(timeout=30)
        self._aktyvuvaty("indeks-D", kontrol.SMYSL_TEKSTY[3:] + kontrol.SMYSL_TEKSTY[:3], z_pokhidnym=False)
        self.assertFalse(os.path.isdir(d1))
        self.assertEqual(len(self._teky()), 2)

    def test_zamok_pislia_zboiu(self):
        """Зовнішній аудит, п'ятий раунд: замок читача звільняється, коли процес упав з винятком або його вбито."""
        import subprocess
        d1, _ = self._aktyvuvaty("indeks-A", z_pokhidnym=False)
        kod = ("import importlib.util,sys,time\n"
               "s=importlib.util.spec_from_file_location('m',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)\n"
               "m._trymaty(sys.argv[2]);print('ok',flush=True);sys.stdin.readline()\nraise RuntimeError('збій')\n")
        for vbyty in (False, True):
            with self.subTest(vbyty=vbyty):
                pr = subprocess.Popen([sys.executable, "-I", "-c", kod, self.m.__file__, d1], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, text=True)
                self.assertEqual(pr.stdout.readline().strip(), "ok")
                self.assertIsNone(self.m._zamok(d1, vykliuchnyi=True, cekaty=False))      # поки процес живий — зайнято
                if vbyty:
                    pr.kill()
                _, err = pr.communicate("" if vbyty else "\n", timeout=30)
                self.assertNotEqual(pr.returncode, 0)
                self.assertEqual("збій" in err, not vbyty)
                z = self.m._zamok(d1, vykliuchnyi=True, cekaty=False)
                self.assertIsNotNone(z)
                z.close()

    def test_N6_kontrol(self):
        symptom, vyvid = kontrol.pN6s(self.m)
        self.assertFalse(symptom, vyvid)

    def test_N6_teky_do_1_2_0(self):
        """Теки за тегом до 1.2.0 (indeks-*) і залишки обірваних замін (*.novyi.<pid>) прибираються після активації,
        крім одного попереднього завершеного."""
        import json, os, shutil
        for x, chas in (("indeks-STARYI1", 1000), ("indeks-STARYI2", 2000)):
            p = self.kesh / x
            p.mkdir(parents=True)
            (p / "meta.json").write_text(json.dumps({"teg": x}), encoding="utf-8")
            os.utime(p / "meta.json", (chas, chas))
        (self.kesh / "indeks-STARYI2.novyi.123").mkdir()
        self._aktyvuvaty("indeks-NOVYI", z_pokhidnym=False)
        self.assertEqual(sorted(x for x in os.listdir(self.kesh) if x.startswith("indeks-")), ["indeks-STARYI2"])
        self.assertEqual(len(self._teky()), 2)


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
        self.assertEqual([x["n"] for x in rez], [3, 10, 11, 17, 18, 26, 27, 1, "3б", 4, 5, "6б", 12, 13, 14,
                                                 15, 16, "17б", "18б", "18в", 20, "21а", "21б", "21в", "21г", "36а", "36б",
                                                 22, "23а", "23б", "26б", "26в", "26г", "27б", 28, "29а", "29б", 31, "32а",
                                                 "32б", "33а", "33б", "34а", "34б", "9а", "9б", "9в", "32в", "32г",
                                                 "Н1", "Н2", "Н7", "Н3", "Н6", "Н6с"])
        self.assertTrue(all(x["stan"] == "не перевірено" for x in rez))
        self.assertIsNone(l06)


class _R4(unittest.TestCase):
    def setUp(self):
        import pathlib, tempfile
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.t = pathlib.Path(tmp.name)


class AudytRaund4Hudoc(_R4):
    """Рецензія раунду 4 аудиту практики, Н14 (hudoc.py 0.10.2): перемикання active між переліком поколінь і видаленням
    не призводить до видалення активної теки. Тест аудитора regression.py test_14_active; на 0.10.1 — невдача."""

    def test_N14_aktyvne_ne_vydaliaietsia(self):
        from unittest.mock import patch
        t = self.t

        def opublikuvaty(nazva):
            (t / nazva).mkdir()
            (t / nazva / "meta.json").write_text("{}")
            (t / "active").write_text(nazva)
        opublikuvaty("gen-a")
        perelik = hudoc.pokolinnia

        def peremknuty(root):
            znimok = perelik(root)
            if not (t / "gen-b").exists():
                opublikuvaty("gen-b")
            return znimok
        with patch.object(hudoc, "pokolinnia", peremknuty):
            hudoc.prybraty_pokolinnia(str(t), tykho=True)
        self.assertTrue((t / (t / "active").read_text() / "meta.json").exists())

    def test_teka_znykla_pid_chas_pereliku(self):
        """Самоперевірка раунду 5 (hudoc.py 0.10.3): теку покоління прибрав інший процес між переліком і читанням — раніше
        FileNotFoundError у двох із чотирьох одночасних перших запусків."""
        import shutil
        from unittest.mock import patch
        for x in "ab":
            (self.t / f"gen-{x}").mkdir()
            (self.t / f"gen-{x}" / "meta.json").write_text("{}")
        rozmir = hudoc.os.path.getmtime

        def getmtime(p):
            if str(p).endswith("gen-a/meta.json"):
                shutil.rmtree(self.t / "gen-a")
            return rozmir(p)
        with patch.object(hudoc.os.path, "getmtime", getmtime):
            self.assertEqual([x[0] for x in hudoc.pokolinnia(str(self.t))], ["gen-b"])

    def test_N14_bez_fcntl(self):
        """Рецензія R4, § 2 (Н14): без fcntl очищення не виконується взагалі."""
        from unittest.mock import patch
        for x in "abc":
            (self.t / f"gen-{x}").mkdir()
            (self.t / f"gen-{x}" / "meta.json").write_text("{}")
        (self.t / "active").write_text("gen-c")
        with patch.object(hudoc, "_fcntl_ie", lambda: False):
            self.assertEqual(hudoc.prybraty_pokolinnia(str(self.t), zalyshyty_poperednikh=0, tykho=True), (0, 0, []))
        self.assertEqual(sorted(p.name for p in self.t.glob("gen-*")), ["gen-a", "gen-b", "gen-c"])

    def test_zipsovanyi_pokazhchyk(self):
        """Втрата живлення могла лишити indeks/active порожнім (на hudoc.py 0.10.3 без мережі — ValueError у кожній команді):
        зіпсований покажчик — як відсутній, теку з нього не беруть."""
        from unittest.mock import patch
        (self.t / "gen-a").mkdir()
        (self.t / "gen-a" / "meta.json").write_text("{}")
        for vmist in (b"", bytes(9), b"../x", "ген".encode(), b"gen-a"):
            with self.subTest(vmist=vmist), patch.object(hudoc, "korin_indeksu", lambda: str(self.t)):
                (self.t / "active").write_bytes(vmist)
                znak = hudoc._pokolinnia.set(None)
                self.addCleanup(hudoc._pokolinnia.reset, znak)
                self.assertEqual(hudoc.indeks_teka(), str(self.t / "gen-a") if vmist == b"gen-a" else str(self.t))
        for f in hudoc._zamky.values():
            f.close()
        hudoc._zamky.clear()


class AudytRaund5HudocKesh(_R4):
    """Мутаційна перевірка перед раундом 5 (22.12.2026), hudoc.py: коли індекс звертається до мережі, відмова від
    непридатного випуску, порядок очищення — місця, де вади в коді не помічав жоден тест. Без мережі."""

    def setUp(self):
        from unittest.mock import patch
        super().setUp()
        for x in (patch.object(hudoc, "korin_indeksu", lambda: str(self.t / "indeks")),):
            x.start()
            self.addCleanup(x.stop)
        znak = hudoc._pokolinnia.set(None)
        self.addCleanup(hudoc._pokolinnia.reset, znak)
        self.addCleanup(self._kinets)
        self.zapyty = []

    def _kinets(self):
        for f in hudoc._zamky.values():
            f.close()
        hudoc._zamky.clear()

    @staticmethod
    def vypusk(mitka, baza=None):
        import gzip, hashlib, json, sqlite3, tempfile
        with tempfile.TemporaryDirectory() as t:
            c = sqlite3.connect(t + "/x")
            c.execute("CREATE TABLE echr(itemid TEXT)")
            c.execute("INSERT INTO echr VALUES (?)", (mitka,))
            c.commit()
            c.close()
            with open(t + "/x", "rb") as f:
                b = gzip.compress(baza if baza is not None else f.read())
        sl = json.dumps({"mitka": mitka}).encode()
        sha = lambda x: hashlib.sha256(x).hexdigest()  # noqa: E731
        return {"hudoc.sqlite.gz": b, "slovnyky.json": sl, "meta.json": json.dumps(
            {"zibrano": mitka, "sha256_gz": sha(b), "fajly": {"slovnyky.json": {"sha256": sha(sl)}}}).encode()}

    def onovyty(self, fajly, **kw):
        """→ (шлях бази, None або текст зупинки; журнал); новий «процес» — без закріплених поколінь."""
        import contextlib, io
        from unittest.mock import patch
        self._kinets()
        self.zapyty = []

        def urlopen(req, timeout=None):
            n = req.full_url.rsplit("/", 1)[1]
            self.zapyty.append(n)
            if fajly is None or n not in fajly:
                raise OSError("немає мережі")
            return contextlib.closing(io.BytesIO(fajly[n]))
        with patch.object(hudoc.urllib.request, "urlopen", urlopen), contextlib.redirect_stderr(io.StringIO()) as e, \
                contextlib.redirect_stdout(io.StringIO()) as o:
            try:
                r = hudoc.onovyty_indeks(**kw)
            except SystemExit as x:
                r = f"зупинка: {x}"
        return r, e.getvalue() + o.getvalue()

    def mitky(self):
        import json, sqlite3
        c = sqlite3.connect(hudoc.indeks_db())
        try:
            return c.execute("SELECT itemid FROM echr").fetchone()[0], hudoc.indeks_meta()["zibrano"], hudoc.slovnyky()["mitka"]
        finally:
            c.close()

    def zstaryty(self):
        import time
        chas = time.time() - 7 * 3600
        os.utime(self.t / "indeks" / ".perevireno", (chas, chas))

    def test_koly_zvertatysia_do_merezhi(self):
        v1, v2 = self.vypusk("v1"), self.vypusk("v2")
        self.onovyty(v1)
        self.assertEqual(self.zapyty, ["meta.json", "hudoc.sqlite.gz", "slovnyky.json"])
        self.assertEqual((self.onovyty(v2)[0], self.zapyty, self.mitky()), (hudoc.indeks_db(), [], ("v1",) * 3))
        self.zstaryty()
        self.assertTrue(self.onovyty(v1)[0])                    # випуск той самий — лише meta.json, і це запам'ятано
        self.assertEqual(self.zapyty, ["meta.json"])
        self.onovyty(v1)
        self.assertEqual(self.zapyty, [])
        self.onovyty(v1, prymusovo=True)
        self.assertEqual(len(self.zapyty), 3)
        self.zstaryty()
        self.assertTrue(self.onovyty(v2)[0])
        self.assertEqual(self.mitky(), ("v2",) * 3)

    def test_neprydatnyi_vypusk(self):
        import json, shutil
        v1, v2 = self.vypusk("v1"), self.vypusk("v2")
        sl_ne_slovnyk = {**v2, "slovnyky.json": b"[]"}
        m = json.loads(v2["meta.json"])
        import hashlib
        m["fajly"]["slovnyky.json"]["sha256"] = hashlib.sha256(b"[]").hexdigest()
        sl_ne_slovnyk["meta.json"] = json.dumps(m).encode()
        for nazva, zlyi in (("інший вміст бази", {**v2, "hudoc.sqlite.gz": v1["hudoc.sqlite.gz"]}),
                            ("база без таблиці", self.vypusk("v2", baza=b"")),
                            ("інші словники", {**v2, "slovnyky.json": v1["slovnyky.json"]}), ("словники — не словник", sl_ne_slovnyk),
                            ("без SHA-256", {**v2, "meta.json": b'{"zibrano": "v2"}'}),
                            ("без бази", {k: v for k, v in v2.items() if k != "hudoc.sqlite.gz"}),
                            ("без словників", {k: v for k, v in v2.items() if k != "slovnyky.json"})):
            with self.subTest(nazva):
                shutil.rmtree(self.t / "indeks", ignore_errors=True)
                r, _ = self.onovyty(zlyi)
                self.assertIn("зупинка", str(r))
                self.assertIsNone(self.onovyty(zlyi, tykho=True)[0])
                self.onovyty(v1)
                r, log = self.onovyty(zlyi, prymusovo=True)
                self.assertTrue(r and "зупинка" not in r, r)
                self.assertIn("не активовано", log)
                self.assertEqual(self.mitky(), ("v1",) * 3)
                self.assertEqual([p.name for p in (self.t / "indeks").iterdir() if not p.name.startswith("gen-")
                                  and p.name not in ("active", ".perevireno")], [])
                gen, = (self.t / "indeks").glob("gen-*")
                self.assertEqual(sorted(p.name for p in gen.iterdir()),
                                 [".zamok", "hudoc.sqlite", "lokalni.json", "meta.json", "slovnyky.json"])

    def test_sluzhbovyi_json_ne_slovnyk(self):
        """Додаток аудитора до протоколу завершення (test_cache.py): lokalni.json і meta.json не зі словником — як відсутні."""
        v1 = self.vypusk("v1")
        for nazva in ("lokalni.json", "meta.json"):
            for vmist in ("[]", "null", '"text"', "3", "true", "{", ""):
                with self.subTest(nazva=nazva, vmist=vmist):
                    self.onovyty(v1, prymusovo=True)
                    sha = hudoc.indeks_meta()["sha256_gz"]
                    with open(os.path.join(hudoc.indeks_teka(), nazva), "w", encoding="utf-8") as f:
                        f.write(vmist)
                    if nazva == "meta.json":
                        self.assertIsNone(hudoc.indeks_meta())
                    else:
                        self.assertEqual(hudoc.lok_stan(), {})
                        self.assertFalse(hudoc.lok_tsilyi("hudoc.sqlite", sha))
                    r, _ = self.onovyty(None, prymusovo=True)
                    self.assertTrue(r is None or "зупинка" in r, r)
                    self.assertTrue(self.onovyty(v1, prymusovo=True)[0])
                    self.assertEqual(self.mitky(), ("v1",) * 3)

    def test_lok_tsilyi_kozhna_umova(self):
        self.onovyty(self.vypusk("v1"))
        from unittest.mock import patch
        sha = hudoc.indeks_meta()["sha256_gz"]
        db = hudoc.indeks_db()
        os.utime(db, (1, 1))
        with patch.object(hudoc, "sha_failu", wraps=hudoc.sha_failu) as s:
            self.assertEqual([hudoc.lok_tsilyi("hudoc.sqlite", sha) for _ in range(2)], [True, True])
        self.assertEqual(s.call_count, 1)
        self.assertTrue(hudoc.lok_tsilyi("hudoc.sqlite"))
        self.assertFalse(hudoc.lok_tsilyi("hudoc.sqlite", "0" * 64))
        self.assertFalse(hudoc.lok_tsilyi("nema"))
        st = hudoc.lok_stan()
        for z in ({}, "рядок", {k: v for k, v in st["hudoc.sqlite"].items() if k != "sha256"}):
            hudoc.zapysaty_stan({**st, "hudoc.sqlite": z})
            self.assertFalse(hudoc.lok_tsilyi("hudoc.sqlite", sha))

    def _gen(self, nazva, chas, meta=True):
        p = self.t / "indeks" / nazva
        p.mkdir(parents=True)
        (p / "x").write_bytes(b"1234567")
        if meta:
            (p / "meta.json").write_text("{}")
            os.utime(p / "meta.json", (chas, chas))
        os.utime(p, (chas, chas))

    def _teky(self):
        return sorted(p.name for p in (self.t / "indeks").iterdir() if p.is_dir())

    def test_pokolinnia_ta_ochyshchennia(self):
        """Лишаються активне (навіть найстаріше) й одне найновіше з решти; незавершене — лише молодше за добу; чужа тека й
        файл — не чіпаються; повернуто кількість і обсяг."""
        import time
        teper = time.time()
        for n, c in (("gen-aaaaaaaa", 1000), ("gen-bbbbbbbb", 2000), ("gen-cccccccc", 3000), ("gen-dddddddd", 4000)):
            self._gen(n, c)
        self._gen("novyi-eeeeeeee", teper, meta=False)
        self._gen("novyi-ffffffff", teper - 90000, meta=False)
        self._gen("chuzha", 1, meta=True)
        k = str(self.t / "indeks")
        self.assertEqual([(x[0], x[2] is None) for x in hudoc.pokolinnia(k)][:4], [(f"gen-{b * 8}", False) for b in "dcba"])
        self.assertEqual({x[0] for x in hudoc.pokolinnia(k)[4:]}, {"novyi-eeeeeeee", "novyi-ffffffff"})
        self.assertEqual(hudoc.prybraty_pokolinnia(k, tykho=True), (0, 0, []))        # без покажчика — нічого
        (self.t / "indeks" / "active").write_text("gen-zzzzzzzz")
        self.assertEqual(hudoc.prybraty_pokolinnia(k, tykho=True), (0, 0, []))        # активного немає — нічого
        self.assertEqual(len(self._teky()), 7)
        (self.t / "indeks" / "active").write_text("gen-aaaaaaaa")
        vydaleno, zvilneno, zaniati = hudoc.prybraty_pokolinnia(k, tykho=True)
        self.assertEqual(self._teky(), ["chuzha", "gen-aaaaaaaa", "gen-dddddddd", "novyi-eeeeeeee"])
        self.assertEqual((vydaleno, zvilneno, zaniati), (3, 7 * 3 + 2 * 2, []))

    def test_chytach_zakriplenyi(self):
        """Після onovyty_indeks читач тримає замок свого покоління; зникле покоління не закріплюється."""
        self.onovyty(self.vypusk("v1"))
        teka = hudoc.indeks_teka()
        self.assertIn(teka, hudoc._zamky)
        self.assertIsNone(hudoc._zamok(teka, vykliuchnyi=True, cekaty=False))
        druhyi = hudoc._zamok(teka, cekaty=False)               # замок спільний: інший читач не чекає
        self.assertIsNotNone(druhyi)
        druhyi.close()
        self.assertTrue(self.onovyty(None, prymusovo=True)[0])
        self.assertIn(teka, hudoc._zamky)
        self.assertTrue(hudoc._trymaty(teka))
        self.assertFalse(hudoc._trymaty(str(self.t / "nema")))
        (self.t / "porozhnia").mkdir()
        self.assertFalse(hudoc._trymaty(str(self.t / "porozhnia")))
        self.assertNotIn(str(self.t / "porozhnia"), hudoc._zamky)


class AudytRaund4Cjeu(_R4):
    """Рецензія раунду 4, Н16 (cjeu.py 1.5.1): локальний файл зі станом до 1.5.0 (лише SHA архіву) і файл без очікуваного
    SHA архіву з маніфесту не вважаються перевіреними; переривання активації (Н6, вузький висновок R3-3). Тести аудитора
    regression.py test_16_*; на 1.5.0 перші два — невдача."""

    def kesh(self):
        from unittest.mock import patch
        import contextlib
        st = contextlib.ExitStack()
        st.enter_context(patch.object(cjeu, "KESH", str(self.t)))
        st.enter_context(patch.object(cjeu, "FAILY", cjeu.FAILY_CELLAR))
        self.addCleanup(st.close)

    def test_N16_staryi_stan(self):
        import pathlib
        self.kesh()
        pathlib.Path(cjeu.shliakh("meta")).write_bytes(b"broken")
        cjeu.zapysaty_stan({cjeu.FAILY["meta"] + ".gz": "1" * 64})
        self.assertFalse(cjeu.lok_tsilyi("meta", "1" * 64))

    def test_N16_bez_khesha_manifestu(self):
        import pathlib
        self.kesh()
        p = cjeu.shliakh("meta")
        pathlib.Path(p).write_bytes(b"old")
        cjeu.zapysaty_stan({cjeu.FAILY["meta"] + ".gz": dict(sha256=cjeu.sha_failu(p), vidbytok=cjeu.vidbytok(p),
                                                              sha256_gz="1" * 64)})
        self.assertTrue(cjeu.lok_tsilyi("meta", "1" * 64))
        self.assertFalse(cjeu.lok_tsilyi("meta", None))

    def test_N6_pereryvannia_aktyvatsii(self):
        import pathlib
        from unittest.mock import patch
        self.kesh()
        c = cjeu

        def manifest(i):
            return {"fajly": {c.FAILY[k] + ".gz": {"sha256": i * 64} for k in ("meta", "C")}}

        def zavantazhennia(nazva, sha, tmp):
            pathlib.Path(tmp).write_bytes(b"first" if sha[0] == "1" else b"second")
        zaminyty = c.os.replace

        def zupynka(src, dst):
            if dst == c.shliakh("C"):
                raise OSError("simulated stop")
            return zaminyty(src, dst)
        with patch.object(c, "log"), patch.object(c, "zavantazhyty_gz", zavantazhennia):
            c.aktyvuvaty(manifest("1"), None, ["C"])
            with patch.object(c.os, "replace", zupynka), self.assertRaises(OSError):
                c.aktyvuvaty(manifest("2"), manifest("1"), ["C"])
            self.assertEqual([pathlib.Path(c.shliakh(k)).read_bytes() for k in ("meta", "C")], [b"second", b"first"])
            for i in ("1", "2"):
                self.assertFalse(all(c.lok_tsilyi(k, i * 64) for k in ("meta", "C")))
            c.aktyvuvaty(manifest("2"), manifest("1"), ["C"])
            self.assertTrue(all(c.lok_tsilyi(k, "2" * 64) for k in ("meta", "C")))


class AudytRaund4Smysl(_R4):
    """Рецензія раунду 4, Н15 (smysl_poshuk.py 1.2.1): похідні дані зовнішнього SDI_POSHUK_DIR не видаляються, поки
    читач живий, і прибираються після його завершення. Тест аудитора regression.py test_15_external; на 1.2.0 — невдача.
    Потрібні numpy, bm25s, PyStemmer."""

    @classmethod
    def setUpClass(cls):
        try:
            kontrol._smysl_paket()
        except Exception as e:  # noqa: BLE001
            raise unittest.SkipTest(f"немає залежностей смислового пошуку: {e}")
        cls.m = zavantazhyty("smysl_poshuk_r4", "smysl_poshuk.py")

    def setUp(self):
        super().setUp()
        self.addCleanup(self._kinets_procesu)

    def _kinets_procesu(self):
        z = getattr(self.m, "_zamky", {})
        for f in z.values():
            f.close()
        z.clear()

    def _prybraty(self, k):
        from unittest.mock import patch
        g = k / "gen-A"
        kontrol._smysl_reliz(self.m, g, teg="indeks-A", teksty=[x + " раз" for x in kontrol.SMYSL_TEKSTY])
        (g / ".aktyvovano").touch()
        (k / "aktyvnyi.json").write_text('{"teka":"gen-A"}')
        with patch.object(self.m, "CACHE", str(k)):
            self.m.prybraty_komplekty(tykho=True)

    def test_N15_zovnishnii_komplekt(self):
        ext, k = self.t / "external", self.t / "cache"
        kontrol._smysl_reliz(self.m, ext)
        kontrol._smysl_ix(self.m, ext, k)
        pk = next((k / "pokhidne").glob("*/fragmenty.pkl"))
        self._prybraty(k)
        self.assertTrue(pk.exists(), "похідні дані живого читача видалено")
        self._kinets_procesu()
        import shutil
        shutil.rmtree(k / "gen-A")
        self._prybraty(k)
        self.assertFalse(pk.parent.exists(), "після завершення читача похідні дані не прибрано")

    # --- мутаційна перевірка перед раундом 5: місця, де вада в коді не помічалася жодним тестом
    def _aktyvuvaty(self, g):
        d, meta, log = kontrol._smysl_vyklyk(self.m, g, self.t / "k")
        self._kinets_procesu()
        return d, meta, log

    def test_vidmova_vid_nepryidatnoho_relizu(self):
        """Реліз з іншим тегом у meta.json, без файла, з обривом чи з іншим вмістом файла — не активується: перший запуск —
        зупинка, за наявного комплекту — попередній цілий."""
        import json, shutil
        kontrol._smysl_reliz(self.m, self.t / "dobryi", teg="indeks-1")
        for vada in ("teg", "bez_meta", "bez_failu", "obryv", "inshyi_vmist"):
            for ye_poperednii in (False, True):
                with self.subTest(vada=vada, ye_poperednii=ye_poperednii):
                    shutil.rmtree(self.t / "k", ignore_errors=True)
                    shutil.rmtree(self.t / "zlyi", ignore_errors=True)
                    g = kontrol._GhRelizy({"indeks-1": str(self.t / "dobryi"), "indeks-2": str(self.t / "zlyi")}, "indeks-1")
                    if ye_poperednii:
                        self.assertTrue(self._aktyvuvaty(g)[0])
                    kontrol._smysl_reliz(self.m, self.t / "zlyi", teg="indeks-2", teksty=kontrol.SMYSL_TEKSTY[:3])
                    g.latest, npy = "indeks-2", self.t / "zlyi" / "vektory_bge_m3.npy"
                    if vada == "teg":
                        m = json.loads((self.t / "zlyi" / "meta.json").read_text(encoding="utf-8"))
                        (self.t / "zlyi" / "meta.json").write_text(json.dumps({**m, "teg": "indeks-3"}), encoding="utf-8")
                    elif vada == "bez_meta":
                        (self.t / "zlyi" / "meta.json").unlink()
                    elif vada == "bez_failu":
                        npy.unlink()
                    elif vada == "obryv":
                        g.fail = {npy.name}
                    else:
                        npy.write_bytes(npy.read_bytes()[:-1] + b"!")
                    d, meta, log = self._aktyvuvaty(g)
                    if ye_poperednii:
                        self.assertEqual(meta["teg"], "indeks-1", log)
                        self.assertTrue(kontrol._sha_teky(d, meta))
                        self.assertIn("не активовано", log)
                    else:
                        self.assertIsNone(d, log)
                        self.assertIn("SystemExit: Індекс indeks-2 не завантажено", log)
                    self.assertEqual(len(list((self.t / "k").glob("gen-*"))), int(ye_poperednii))

    def test_chytach_zakriplenyi_pislia_kozhnoho_shliakhu(self):
        """indeks() тримає замок теки, яку повернув, — після завантаження, повторного запуску й роботи з попереднім."""
        kontrol._smysl_reliz(self.m, self.t / "r", teg="indeks-1")
        g = kontrol._GhRelizy({"indeks-1": str(self.t / "r")}, "indeks-1")
        for nazva in ("завантаження", "повторно", "без мережі"):
            with self.subTest(nazva):
                if nazva == "без мережі":
                    g.gh = lambda *a: (_ for _ in ()).throw(RuntimeError("немає мережі"))
                d, _, log = kontrol._smysl_vyklyk(self.m, g, self.t / "k")
                self.assertIn(os.path.abspath(d), self.m._zamky, log)
                self._kinets_procesu()

    def test_sluzhbovyi_json_ne_slovnyk(self):
        """Додаток аудитора до протоколу завершення (test_cache.py): perevirky.json не зі словником — SHA-256 обчислюється знову,
        пошкодженому файлу не довіряють; aktyvnyi.json — без мережі зупинка, з мережею комплект відновлюється."""
        import hashlib, json
        from unittest.mock import patch
        f, st = self.t / "f", self.t / "k" / "perevirky.json"
        st.parent.mkdir()
        kontrol._smysl_reliz(self.m, self.t / "r", teg="indeks-1")
        for vmist in ("[]", "null", '"text"', "3", "true", "{", ""):
            with self.subTest(vmist=vmist):
                f.write_bytes(b"dobryi")
                h = hashlib.sha256(b"dobryi").hexdigest()
                with patch.object(self.m, "CACHE", str(st.parent)):
                    st.write_text(vmist)
                    self.assertTrue(self.m.tsilyi(str(f), h))
                    self.assertEqual(json.loads(st.read_text())[str(f)]["sha256"], h)
                    st.write_text(vmist)
                    f.write_bytes(b"zlyi")
                    self.assertFalse(self.m.tsilyi(str(f), h))
                (self.t / "k" / "aktyvnyi.json").write_text(vmist)
                g = kontrol._GhRelizy({"indeks-1": str(self.t / "r")}, "indeks-1")
                spravzhnii, g.gh = g.gh, lambda *a: (_ for _ in ()).throw(RuntimeError("немає мережі"))
                d, _, log = self._aktyvuvaty(g)
                self.assertIsNone(d)
                self.assertIn("SystemExit", log)
                g.gh = spravzhnii
                d, meta, log = self._aktyvuvaty(g)
                self.assertTrue(d and kontrol._sha_teky(d, meta), log)

    def test_porivniaty_pola_i_typy(self):
        """--porivniaty: зникле поле, інший тип, інша кількість, нечисловий бал чи файл без даних — розбіжність."""
        import json
        dobre = {"vidtvoriuvanist": {"n": 2, "x": None}, "rezultaty": [{"nomer": "1", "bal_vektora": 0.5}]}

        def zi(**z):
            return {**json.loads(json.dumps(dobre)), **z}
        for inshe in (zi(vidtvoriuvanist={"n": 2}), zi(vidtvoriuvanist={"n": "2", "x": None}), zi(rezultaty=[]),
                      zi(rezultaty=[{"nomer": "1", "bal_vektora": float("nan")}]), zi(rezultaty=None), zi(vidtvoriuvanist=None), []):
            for a, b in ((dobre, inshe), (inshe, dobre)):
                with self.subTest(a=a, b=b):
                    (self.t / "a").write_text(json.dumps(a), encoding="utf-8")
                    (self.t / "b").write_text(json.dumps(b), encoding="utf-8")
                    self.assertTrue(self.m.porivniaty(str(self.t / "a"), str(self.t / "b")))
        (self.t / "b").write_text(json.dumps(dobre), encoding="utf-8")
        self.assertEqual(self.m.porivniaty(str(self.t / "b"), str(self.t / "b")), [])


class AudytRaund4(_R4):
    """Рецензія раунду 4 аудиту практики і додаток R4 Plus (21.12.2026): Н18 (vpvs_docx_zvirka.py 1.1.0), Н19
    (audyt_kontrol_praktyky.py 1.8.1), Н21 (мова цитати в SKILL.md), Н22 (skily_audyt.py 1.8.2), Н2 і Н20 — пошукова
    частина (praktyka_poshuk.py 1.6.0). Тести аудитора regression.py (test_18_*, test_19, test_21, test_20_space) і
    extra4/test_plus.py; на попередніх версіях — невдачі, крім test_explicit."""

    # --- Н18
    def zvirka(self, *dod):
        import contextlib, io
        from unittest.mock import patch
        v = zavantazhyty("vpvs_docx_zvirka", "vpvs_docx_zvirka.py")
        cmd = ["check", "--teka", str(self.t), "--reg-vpvs", str(self.t / "reg"), "--etalon", str(self.t / "ref"), *dod]
        with patch.object(sys, "argv", cmd), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            return v.main() or 0        # sys.exit(None) — теж код 0

    def korpus(self):
        import pathlib
        for nazva in ("a", "b"):
            pathlib.Path(kontrol._docx(self.t, [[("Суд", False)]])).rename(self.t / (nazva + ".docx"))
        (self.t / "reg").write_text("id,title\na,a.docx\nb,b.docx\n")
        self.assertEqual(self.zvirka("--zapysaty"), 0)
        self.assertEqual(self.zvirka(), 0)

    def test_N18_vidsutnii_riadok_reiestru(self):
        self.korpus()
        (self.t / "reg").write_text("id,title\na,a.docx\n")
        self.assertNotEqual(self.zvirka(), 0)

    def test_N18_poshkodzhenyi_docx_ne_zaminiuie_etalon(self):
        self.korpus()
        bulo = (self.t / "ref").read_bytes()
        (self.t / "b.docx").write_bytes(b"bad")
        self.assertTrue(self.zvirka("--zapysaty"))
        self.assertEqual((self.t / "ref").read_bytes(), bulo)

    def test_N18_kozhen_stan_nazvano(self):
        """Мутаційна перевірка перед раундом 5: код 1 і назва стану — для кожного з чотирьох станів окремо."""
        import csv, hashlib, subprocess
        self.korpus()
        (self.t / "ref").replace(self.t / "ref0")
        with open(self.t / "ref0", encoding="utf-8") as f:
            riadky = list(csv.DictReader(f))

        def zapusk(zmina=lambda r: r, *dod):
            with open(self.t / "ref", "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, riadky[0].keys())
                w.writeheader()
                w.writerows(x for x in (zmina(dict(r)) for r in riadky) if x)
            k = subprocess.run([sys.executable, "-I", os.path.join(KORIN, "vpvs_docx_zvirka.py"), "--reg-vpvs", str(self.t / "reg"),
                                "--teka", str(self.t), "--etalon", str(self.t / "ref"), *dod], capture_output=True, text=True,
                               env={**os.environ, "https_proxy": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9"})
            return k.returncode, k.stdout + k.stderr
        a = lambda **z: lambda r: {**r, **z} if r["id"] == "a" else r   # noqa: E731
        self.assertEqual(zapusk()[0], 0)
        for zmina, ryadok in ((lambda r: r if r["id"] != "a" else None, "без еталона: a"),
                              (a(sha256_docx="0" * 64), "змінено на Диску (не звірено): a"),
                              (a(sha256_tekstu="0" * 64), "інший текст за тієї самої кількості слів"),
                              (a(slova="999"), "slova: 999 →"),
                              (a(nomery_punktiv="77"), "пункти зникли: ['77']")):
            with self.subTest(ryadok=ryadok):
                kod, t = zapusk(zmina)
                self.assertEqual(kod, 1, t)
                self.assertIn(ryadok, t)
        docx = (self.t / "a.docx").read_bytes()
        (self.t / "a.docx").write_bytes(b"bad")
        kod, t = zapusk(a(sha256_docx=hashlib.sha256(b"bad").hexdigest()))
        self.assertEqual((kod, "помилка розбору" in t), (1, True), t)
        (self.t / "a.docx").unlink()
        kod, t = zapusk()
        self.assertEqual((kod, "недоступні: a" in t), (1, True), t)
        self.assertEqual(zapusk(lambda r: r, "--zapysaty")[0], 1)
        (self.t / "a.docx").write_bytes(docx)
        (self.t / "ref").unlink()

    def test_N18_kody_nepovnoho_vkhodu(self):
        """Порожній реєстр, немає еталона — 2; повторний id, вилучений з реєстру акт за --zapysaty — 1, еталон той самий."""
        self.korpus()
        bulo, dobryi = (self.t / "ref").read_bytes(), (self.t / "reg").read_text()
        for reg, dod, kod in (("id,title\n", (), 2), ("id,title\na,a.pdf\n,b.docx\n", (), 2), (dobryi + "a,a.docx\n", (), 1),
                              ("id,title\na,a.docx\n", ("--zapysaty",), 1)):
            with self.subTest(reg=reg):
                (self.t / "reg").write_text(reg)
                self.assertEqual(self.zvirka(*dod), kod)
                self.assertEqual((self.t / "ref").read_bytes(), bulo)
        (self.t / "reg").write_text(dobryi)
        (self.t / "ref").unlink()
        self.assertEqual(self.zvirka(), 2)

    # --- Н19
    def test_N19_vtrata_ostannoho_abzatsu(self):
        from unittest.mock import patch
        m = zavantazhyty("praktyka_poshuk_r4", "praktyka_poshuk.py")
        orig = m.convert
        with patch.object(m, "convert", lambda f: orig(f).rsplit("\n\n", 1)[0]):
            self.assertTrue(kontrol.pN2(m)[0])

    # --- Н21
    def test_N21_mova_tsytaty(self):
        for skil in ("codices", "cjeu", "espl"):
            with self.subTest(skil=skil):
                with open(os.path.join(KORIN, "skills", "praktyka-" + skil, "SKILL.md"), encoding="utf-8") as f:
                    pravylo = f.read()
                self.assertFalse("англійським оригіналом" in pravylo or "англійський оригінал" in pravylo)
                self.assertIn("мовою фактично використаного джерела", pravylo)

    # --- Н22
    def test_N22_paket(self):
        import ast, json, pathlib
        s = pathlib.Path(KORIN, "skily_audyt.py").read_text(encoding="utf-8")
        tree = ast.parse(s)
        tree.body = [x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name in ("tema_konfig", "protokol_peredachi")]
        import datetime, hashlib, re as _re, shutil  # noqa: F401 — потрібні функціям
        env = dict(globals(), VERSIIA="test", datetime=datetime, hashlib=hashlib, re=_re, shutil=shutil, json=json,
                   pathlib=pathlib)
        exec(compile(tree, "helpers", "exec"), env)
        cfg = env["tema_konfig"](json.loads(pathlib.Path(KORIN, "skily_audyt.json").read_bytes()), "praktyka_r4")
        self.assertIn("dani/vpvs_docx_etalon.csv", cfg["sdi_tools"])
        self.assertIn('(K / "testy_audytora.md").write_text(ta_md', s)
        z = self.t / "a.zip"
        z.write_bytes(b"test")
        self.assertIn("a.zip.sha256.txt", env["protokol_peredachi"](z, {}, "test").read_text(encoding="utf-8"))

    # --- Н2 / Н20: пошук обох написань неоднозначного стику
    def poshuk(self, abzatsy, zapyt):
        import contextlib, io, shutil
        from types import SimpleNamespace
        from unittest.mock import patch
        m = praktyka
        doc = kontrol._docx(self.t, abzatsy)
        reg = self.t / "r.csv"
        reg.write_text("id,title,date,case,result,edrsr\nabc,a.docx,01.01.2024,1/2,x,123\n")
        (self.t / "abc.vpvs2.txt").write_text("OLD DATA")

        def otrymaty(cmd, **kw):
            shutil.copyfile(doc, cmd[cmd.index("-o") + 1])
            return SimpleNamespace(stdout="200", returncode=0)
        out = io.StringIO()
        with patch.object(m, "CACHE", str(self.t)), patch.object(m.subprocess, "run", otrymaty), \
                contextlib.redirect_stdout(out):
            r = m.main([zapyt, "--vpvs", "--reg-vpvs", str(reg)])
        t = out.getvalue()
        self.assertNotIn("OLD DATA", t)
        self.assertNotRegex(t, r"[\x01\x02]")
        return r, t

    def test_N2_skleiene_slovo(self):
        for z in ("дисциплінарна", r"дисцип\s+лінарна"):
            with self.subTest(z=z):
                r, t = self.poshuk([[("1. дисцип", False), ("лінарна", True)]], z)
                self.assertEqual(r["zi_zbihamy"], 1)
                self.assertIn("дисцип◊лінарна", t)
                self.assertIn("кандидат", t)

    def test_N20_obydva_napysannia(self):
        for z in ("Суд не має права", "Суд немає права"):
            with self.subTest(z=z):
                r, t = self.poshuk([[("Доказів немає.", False)], [("Суд не", False), ("має права", True)]], z)
                self.assertEqual(r["zi_zbihamy"], 1)
                self.assertIn("Суд не◊має права", t)

    def test_yavnyi_probil_ne_zmishuietsia(self):
        r, _ = self.poshuk([[("реальне ", False), ("слово", True)]], "реальнеслово")
        self.assertEqual(r["zi_zbihamy"], 0)

    def test_dva_styky(self):
        r, _ = self.poshuk([[("пра", False), ("во", True), ("суду", False)]], "^право суду$")
        self.assertEqual(r["zi_zbihamy"], 1)

    def test_nomer_zi_stykom(self):
        _, t = self.poshuk([[("10. Текст", False)], [("1", False), ("0. Новий", True)]], "Новий")
        self.assertIn("1◊0.", t)

    def test_nomer_neodnoznachnyi(self):
        _, t = self.poshuk([[("1", False), ("0. Новий", True)], [("10. Раніше", False)]], "Новий")
        self.assertIn("неоднозначний номер", t)

    def test_mezha_pereboru(self):
        _, t = self.poshuk([[(str(i), bool(i % 2)) for i in range(9)]], "немає")
        self.assertIn("ПЕРЕГЛЯД НЕПОВНИЙ", t)

    def test_nomer_i_skleiena_mezha_v_tekst(self):
        """Знайдено на справжніх постановах 21.12.2026 (вада патча R4 Plus): склеєна межа в тексті пункту («990◊SCGC»)
        зсувала зріз номера — вивід «п. 38: аким чином» замість «Таким чином»."""
        _, t = self.poshuk([[("4. Справа 990SCGC раніше.", False)],
                            [("5. Таким чином, справа № 990", False), ("SCGC", True), ("/7/24 і далі", False)]], "SCGC")
        self.assertIn("п. 5: Таким чином, справа № 990◊SCGC/7/24", t)

    def test_N23_prodovzhennia_neodnoznachnoho_nomera(self):
        """Рецензія раунду 5, Н23 (reg5.py, test_23_follow): номер пункту неоднозначний — застереження мають усі абзаци його
        продовження, навіть коли знайдено лише такий абзац; новий пункт чи заголовок ознаку знімає."""
        import contextlib, io
        from unittest.mock import patch
        m = zavantazhyty("praktyka_poshuk_r5", "praktyka_poshuk.py")
        (self.t / "r.csv").write_text("id,title,date,case,result,edrsr\nabc,a.docx,01.01.2024,1/2,x,123\n")

        def vyvid(tekst, vyraz, *dod):
            (self.t / "abc.vpvs3.txt").write_text(tekst, encoding="utf-8")
            with patch.object(m, "CACHE", str(self.t)), patch.object(m.subprocess, "run", side_effect=AssertionError), \
                    contextlib.redirect_stdout(io.StringIO()) as o:
                self.assertEqual(m.main([vyraz, "--vpvs", "--reg-vpvs", str(self.t / "r.csv"), *dod])["zi_zbihamy"], 1)
            return o.getvalue()
        zaster = "п. — (продовження, неоднозначний номер, звірте DOCX): "
        t = ("9. Справа 10.\n\nДо межі.\n\n1" + m.JOIN + "0. Вступ.\n\nПерше речення.\n\nДру" + m.JOIN + "ге речення.\n\n"
             "11. Вис" + m.JOIN + "новок.\n\nДалі.")
        self.assertIn("п. 9 (продовження): До межі.", vyvid(t, "До межі"))
        self.assertIn(zaster + "Перше речення.", vyvid(t, "Перше"))
        self.assertIn(zaster + "Дру◊ге речення.", vyvid(t, "Друге"))
        self.assertIn("п. 11 (продовження): Далі.", vyvid(t, "Далі"))
        for vyraz in ("До межі", "Далі"):
            o = vyvid(t, vyraz, "--context", "9")
            self.assertNotIn("п. 10", o)
            self.assertEqual(o.count(zaster), 2)
        o = vyvid("9. А.\n\n1" + m.JOIN + "0. Вступ.\n\nПозиція Великої Палати\n\nПісля заголовка.", "Після")
        self.assertIn("п. — (номер не розпізнано): Після заголовка.", o)

    def test_variants_povnota(self):
        """Мутаційна перевірка: друге значення variants() — «перебір неповний»: лише понад 6 меж або коли розмітка не
        відповідає абзацу; понад 6 меж пробуються два крайні написання."""
        import re as _re
        m = zavantazhyty("praktyka_poshuk_r4v", "praktyka_poshuk.py")
        S, J = m.SPACE, m.JOIN
        self.assertEqual(m.variants(_re.compile("немає"), "а", None), (False, False))
        self.assertEqual(m.variants(_re.compile("аб"), "а б", "а" + S + "б"), (True, False))
        self.assertEqual(m.variants(_re.compile("в"), "а б", "а" + S + "б"), (False, False))
        for n, nepovnyi in ((6, False), (7, True)):
            raw, text = J.join("а" * (n + 1)), "а" * (n + 1)
            self.assertEqual(m.variants(_re.compile("^" + " ".join(text) + "$"), text, raw), (True, nepovnyi))
            self.assertEqual(m.variants(_re.compile("б"), text, raw), (False, nepovnyi))
        self.assertEqual(m.variants(_re.compile("а"), "а", "інше"), (True, True))
        self.assertEqual(m.variants(_re.compile("б"), "а", "інше"), (False, True))
        self.assertEqual(m.poznachyty("інше", "а"), ("а", False))

    def test_convert_zipsovanyi_xml(self):
        import zipfile
        m = zavantazhyty("praktyka_poshuk_r4x", "praktyka_poshuk.py")
        for xml in ("<w:document><w:body>", '<w:document xmlns:w="urn:w"><w:body>', "не xml"):
            with self.subTest(xml=xml):
                with zipfile.ZipFile(self.t / "x.docx", "w") as z:
                    z.writestr("word/document.xml", xml)
                with self.assertRaisesRegex(ValueError, "некоректний XML"):
                    m.convert(str(self.t / "x.docx"))

    @unittest.expectedFailure
    def test_N20_convert_napysannia(self):
        """Відома відмінність за задумом (як R3.test_N2_run): convert() зберігає написання R4 для еталона 168 DOCX
        («Суд немає права» тут), а обидва написання знаходить пошук. Чи вимагати точного написання вже в convert —
        рішення власника (план раунду 4, розд. 3 п. 4). Якщо тест почне проходити — переглянути еталон."""
        path = kontrol._docx(self.t, [[("Доказів немає.", False)], [("Суд не", False), ("має права", True)]])
        self.assertIn("Суд не має права", praktyka.convert(path))


if __name__ == "__main__":
    unittest.main()
