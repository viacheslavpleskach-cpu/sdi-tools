"""Офлайн-тести zvedennia_koas.py (реєстр пропозицій, № 459, 471): добір матеріалу для щомісячного зведення КОАС.
Справи, позиції й картки вигадані. Перевірка справжнього переліку актів — лише там, де поруч є клон npa-redaktsii.

Автор: В'ячеслав Плескач. З 26.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import contextlib
import csv
import io
import json
import os
import re
import sys
import tempfile
import unittest

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import zvedennia_koas as Z  # noqa: E402

NPA = os.environ.get("NPA_REDAKTSII", "/home/claude/npa-redaktsii")
PENSII = "осіб, звільнених з публічної служби (військової)"


def tsv(shliakh, riadky):
    os.makedirs(os.path.dirname(shliakh), exist_ok=True)
    with open(shliakh, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(riadky[0]), delimiter="\t")
        w.writeheader()
        w.writerows(riadky)


def js(shliakh, d, riadkamy=False):
    os.makedirs(os.path.dirname(shliakh), exist_ok=True)
    with open(shliakh, "w", encoding="utf-8") as f:
        f.write("\n".join(json.dumps(x, ensure_ascii=False) for x in d) + "\n" if riadkamy else json.dumps(d, ensure_ascii=False))


def red(data, opys="Редакція", tekst=True, pidstava=()):
    return {"data": data, "opys": opys, "tekst": tekst, "pidstava_nreg": list(pidstava)}


def karta(n, nazva, redaktsii, perevireno="2027-01-08T04:00:00+00:00"):
    return {"nreg": n, "nazva": nazva, "redaktsii": redaktsii, "podii": [], "perevireno": perevireno}


def rozm(i, case, out, akt="рішення", sud="Київський", d1="2026-10-01", dovzhyna=1000, cat="податки"):
    return {"doc_id": i, "case": case, "sud": sud, "d1": d1, "akt": akt, "len": dovzhyna, "out": out, "cat": cat}


class Baza(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.npa, self.lpd, self.teka = (os.path.join(self.t.name, x) for x in ("npa", "lpd", "rob"))
        r = [rozm("1", "000/1/26", "скасовано", cat=PENSII), rozm("2", "000/2/26", "змінено"),
             rozm("3", "000/3/26", "без змін"), rozm("4", "000/4/26", "скасовано", akt="ухвала", cat=PENSII),
             rozm("5", "000/5/26", "скасовано", sud="Вигаданий"),
             rozm("6", "000/6/26", "скасовано", dovzhyna=100), rozm("7", "000/6/26", "скасовано", dovzhyna=5000)]
        tsv(os.path.join(self.teka, "ap", "r.tsv"), r)
        tsv(os.path.join(self.teka, "ap", "vybirka.tsv"), [{"doc_id": x["doc_id"], "cause_num": x["case"]} for x in r])
        k = [{"doc_id": "11", "sud": "Київський", "out": "скасовано"}, {"doc_id": "12", "sud": "Київський", "out": "без змін"},
             {"doc_id": "13", "sud": "Вигаданий", "out": "скасовано"}]
        tsv(os.path.join(self.teka, "kas", "kas.tsv"), k)
        tsv(os.path.join(self.teka, "kas", "vybirka.tsv"), [{"doc_id": x["doc_id"], "cause_num": "000/9/26"} for x in k])
        js(os.path.join(self.npa, "akty", "A-1", "kartka.json"), karta("A-1", "Про вигадану службу", [
            red("30.11.2026"), red("01.12.2026", "перша"), red("09.01.2027", "у день запуску"), red("10.01.2027", "майбутня", tekst=False),
            red("10.03.2027", "остання"), red("11.03.2027", "поза межею"), red("", "умовна"), red("невідомо", "умовна"),
            red("05.12.2026", "Втрата чинності, підстава - C-3", pidstava=["C-3"])]))
        js(os.path.join(self.npa, "akty", "B-2", "kartka.json"), karta("B-2", "Про інше", [red("01.01.2020")], "2026-12-31T04:00:00+00:00"))
        with open(os.path.join(self.npa, "perelik_aktiv.csv"), "w", encoding="utf-8-sig") as f:
            f.write("nreg;skorocheno;nazva;rezhym\nD-4;;Про чергу;povna\n")
        js(os.path.join(self.npa, "dani", "perevirka.json"), {})
        poz = [(1, "КАС", 4, []), (2, "КЦС", 5, ["C01"]), (3, "КГС", 3, ["P07"]), (4, "КАС", 5, [])]
        js(os.path.join(self.lpd, "data", "pozytsii.jsonl"),
           [{"id": i, "sud": s, "riven": v, "riven_nazva": f"рівень {v}", "nazva": f"Позиція {i}", "poznachka": None} for i, s, v, _ in poz], True)
        js(os.path.join(self.lpd, "data", "klasyfikatsiia.jsonl"), [{"id": i, "haluz": h} for i, _, _, h in poz], True)
        js(os.path.join(self.lpd, "data", "klasyfikatsiia_kolehii.jsonl"), [{"id": 4, "haluz": None}], True)
        js(os.path.join(self.lpd, "zminy", "2026-11-24.json"), {"data": "2026-11-24", "novi": [4], "zmineni": [], "zmina_poznachky": []})
        js(os.path.join(self.lpd, "zminy", "2026-12-08.json"), {"data": "2026-12-08", "novi": [1, 2, 3, 99], "zmineni": [1], "zmina_poznachky": []})
        self.stari, Z.AKTY = Z.AKTY, {"A-1": "вигадану службу", "B-2": "інше", "C-3": "будь-що", "D-4": "чергу"}
        self.addCleanup(setattr, Z, "AKTY", self.stari)

    def zapusk(self, *a):
        o, e = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
            kod = Z.main(list(a))
        return kod, o.getvalue(), e.getvalue()

    def vidbir(self, *a):
        return self.zapusk("vidbir", "--vid", "2026-12-01", "--do", "2026-12-31", "--zapusk", "2027-01-09",
                           "--teka", self.teka, "--npa", self.npa, "--lpd", self.lpd, *a)

    def id(self, nazva):
        return [x["doc_id"] for x in Z.chyt(os.path.join(self.teka, nazva))[0]]

    def tekst(self, nazva):
        with open(os.path.join(self.teka, nazva), encoding="utf-8") as f:
            return f.read()


class TestVidbir(Baza):
    def test_skasuvannia(self):
        kod, o, _ = self.vidbir()
        self.assertEqual(kod, 0, o)
        self.assertEqual(self.id("sk_masovi.tsv"), ["1"])
        self.assertEqual(self.id("sk_inshi.tsv"), ["2", "4", "7"], "ухвала в пенсійній справі — не масова; з двох публікацій — довша")
        self.assertEqual(self.id("sk_vs.tsv"), ["11"])
        self.assertIn("рішення: переглянуто 4, скасовано чи змінено 3", o)
        self.assertIn("ухвала: переглянуто 1, скасовано чи змінено 1", o)

    def test_normy_mezhi(self):
        self.vidbir()
        r = self.tekst("normy.txt").splitlines()
        self.assertEqual([x.split(" | ")[:2] for x in r if " | A-1 | " in x],
                         [["набере чинності", "2027-01-10"], ["набере чинності", "2027-03-10"],
                          ["чинна", "2026-12-01"], ["чинна", "2026-12-05"], ["чинна", "2027-01-09"]])
        self.assertTrue(any(x.endswith("БЕЗ ТЕКСТУ") and "майбутня" in x for x in r))
        self.assertTrue(any(x.startswith("НЕ ПІДТВЕРДЖЕНО | 2026-12-31 | B-2") for x in r))
        self.assertIn("немає в архіві: C-3 D-4", r)

    def test_perevirka_arkhivu_za_piznishoiu_datoiu(self):
        js(os.path.join(self.npa, "dani", "perevirka.json"), {"B-2": {"checked_at": "2027-01-07T00:00:00+00:00"}})
        self.vidbir()
        self.assertNotIn("НЕ ПІДТВЕРДЖЕНО", self.tekst("normy.txt"))

    def test_pozytsii(self):
        self.vidbir()
        self.assertEqual([x.split(" | ")[:2] for x in self.tekst("pozytsii.txt").splitlines()], [["novi", "3"], ["novi", "1"]],
                         "вищий рівень першим; приватна галузь, інший місяць і невідомий id — ні; без повтору в zmineni")

    def test_nemaie_danykh(self):
        os.remove(os.path.join(self.teka, "ap", "r.tsv"))
        kod, _, e = self.vidbir()
        self.assertEqual(kod, 2)
        self.assertIn("r.tsv", e)

    def test_rozmitka_vid_inshoi_vybirky(self):
        tsv(os.path.join(self.teka, "ap", "vybirka.tsv"), [{"doc_id": "1", "cause_num": "000/1/26"}])
        kod, _, e = self.vidbir()
        self.assertEqual(kod, 2)
        self.assertIn("не від цієї вибірки", e)

    def test_khybni_daty(self):
        self.assertEqual(self.zapusk("vidbir", "--vid", "2026-12-31", "--do", "2026-12-01", "--zapusk", "2027-01-09", "--teka", self.teka)[0], 2)

    def test_nemaie_aktiv_sudu(self):
        kod, o, _ = self.vidbir("--sud", "Неіснуючий")
        self.assertEqual(kod, 0)
        self.assertIn("немає жодного акта суду", o)


class TestAkty(Baza):
    def test_stany(self):
        s, p = Z.perevirka_aktiv(self.npa, Z.kartky(self.npa))
        self.assertEqual(p, [])
        self.assertEqual(s, {"A-1": "в архіві", "B-2": "в архіві", "C-3": "згадано", "D-4": "у черзі"})

    def test_nevidomyi_nomer(self):
        Z.AKTY = {**Z.AKTY, "713-9999-п": "захист"}
        kod, o, _ = self.vidbir()
        self.assertEqual(kod, 1)
        self.assertIn("ПОМИЛКА ПЕРЕЛІКУ: 713-9999-п", o)
        self.assertIn("ПОМИЛКА ПЕРЕЛІКУ: 713-9999-п", self.tekst("normy.txt"))
        self.assertTrue(os.path.isfile(os.path.join(self.teka, "pozytsii.txt")), "решту файлів усе одно записано")

    def test_nomer_inshoho_akta(self):
        Z.AKTY = {"B-2": "вигадану службу"}
        kod, o, _ = self.zapusk("akty", "--npa", self.npa)
        self.assertEqual(kod, 1)
        self.assertIn("це інший акт", o)


class TestSpravzhniiPerelik(unittest.TestCase):
    def test_format_nomeriv(self):
        for n, slovo in Z.AKTY.items():
            self.assertRegex(n, r"^(?:\d+-\d{2}|\d+-(?:\d{2}|\d{4})-п|z\d{4}-\d{2})$")
            self.assertTrue(slovo.strip(), n)

    def test_bez_povtoriv_u_teksti(self):
        """Повтор ключа в словнику Python мовчки замінює попередній."""
        with open(os.path.join(KORIN, "zvedennia_koas.py"), encoding="utf-8") as f:
            blok = f.read().split("AKTY = {", 1)[1].split("\n}", 1)[0]
        n = re.findall(r"'([^']+)': '", blok)
        self.assertEqual(sorted(n), sorted(set(n)))
        self.assertEqual(set(n), set(Z.AKTY))

    @unittest.skipUnless(os.path.isdir(os.path.join(NPA, "akty")), "поруч немає клону npa-redaktsii")
    def test_nomery_za_arkhivom(self):
        self.assertEqual(Z.perevirka_aktiv(NPA, Z.kartky(NPA))[1], [])


class Dokazy(Baza):
    """Команда dokazy: чого бракувало суду першої інстанції (№ 471). Тексти вигадані."""
    SHAPKA = "ПОСТАНОВА\nВСТАНОВИВ:\n" + "Виклад обставин справи, який нічого не вирішує і займає місце на початку.\n" * 4

    def tekst(self, i, *abz):
        os.makedirs(os.path.join(self.teka, "ap", "texts"), exist_ok=True)
        with open(os.path.join(self.teka, "ap", "texts", f"{i}.txt"), "w", encoding="utf-8") as f:
            f.write(self.SHAPKA + "\n".join(abz) + "\nПОСТАНОВИВ:\nРішення скасувати.\n")

    def ozn(self):
        with open(os.path.join(self.teka, "dokazy.tsv"), encoding="utf-8") as f:
            return sorted((x["doc_id"], x["oznaka"]) for x in csv.DictReader(f, delimiter="\t"))

    def test_oznaky(self):
        self.tekst("1", "Ухвалою Шостого апеляційного адміністративного суду від 01.02.2026 витребувано у відповідача розрахунок пенсії позивача.",
                   "Таким чином, позовна вимога про виплату без обмеження є передчасною, оскільки перерахунку ще немає.")
        self.tekst("2", "Колегія суддів не погоджується, що ця вимога є передчасною, адже пенсію вже виплачують з обмеженням.")
        self.tekst("7", "Ухвалою Шостого апеляційного адміністративного суду від 01.02.2026 відкрито провадження та витребувано справу із суду першої інстанції.")
        kod, o, _ = self.zapusk("dokazy", "--teka", self.teka)
        self.assertEqual(kod, 0)
        self.assertEqual(self.ozn(), [("1", "апеляція витребувала докази"), ("1", "передчасність"), ("2", "передчасність: суд помилився")])
        self.assertIn("скасовані чи змінені: 3, прочитано: 3", o)      # ухвала, «без змін», інший суд і повтор не рахуються
        self.assertIn("передчасність: 2 (66,7 %)", o)

    def test_ne_vytrebuvannia(self):
        for s in ("Ухвалою Шостого апеляційного адміністративного суду витребувано із Київського окружного адміністративного суду матеріали адміністративної справи № 000/1/26.",
                  "Ухвалою Шостого апеляційного адміністративного суду у задоволенні клопотання про витребування доказів відмовлено повністю.",
                  "Суд першої інстанції витребував у відповідача копію пенсійної справи, проте не дослідив її.",
                  "Колегія суддів зазначає, що обов'язок щодо витребування додаткових документів покладено на пенсійний орган."):
            self.assertIsNone(Z.znaity_vytrebuvannia([s]), s)

    def test_dovody_storony_ne_rakhuiutsia(self):
        ps = ["Виклад справи."] * 5 + ["Апелянт зазначає, що позовна вимога є передчасною, бо права не порушено."]
        self.assertIsNone(Z.znaity_peredchasnist(ps))
        self.assertIsNone(Z.znaity_peredchasnist(["Позовна вимога є передчасною, бо права не порушено."] + ["Далі."] * 9))

    def test_bez_tekstu_i_skorocheni(self):
        self.tekst("1", "Мотивів немає, лише загальний виклад без жодної ознаки, яку шукає скрипт.")
        self.tekst("2", "Позовна вимога є передчасною, оскільки права ще не порушено.")
        tsv(os.path.join(self.teka, "ap", "texts", "_publikatsii.tsv"), [{"doc_id": "2", "publikatsiia": "скорочена"}])
        _, o, _ = self.zapusk("dokazy", "--teka", self.teka)
        self.assertIn("прочитано: 1; без тексту: 1; скорочені публікації: 1", o)
        self.assertEqual(self.ozn(), [])

    def test_inshyi_sud(self):
        kod, o, _ = self.zapusk("dokazy", "--teka", self.teka, "--sud", "Немає такого")
        self.assertEqual(kod, 0)
        self.assertIn("УВАГА", o)


if __name__ == "__main__":
    unittest.main()
