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
        p = os.path.join(KORIN, "..", "postanovi_vp-vs-monitoring", "indeks", "Реєстр_постанов_ВП_ВС.csv")
        if not os.path.exists(p):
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
        # межа рядка всередині слова без дефіса не відрізняється від кінця рядка — пробіл (обмеження, див. звіт етапу 2)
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
                                                 15, 16, "17б", "18б", "18в", 20, "21а", "21б", "21в", "21г", "36а", "36б"])
        self.assertTrue(all(x["stan"] == "не перевірено" for x in rez))
        self.assertIsNone(l06)

if __name__ == "__main__":
    unittest.main()
