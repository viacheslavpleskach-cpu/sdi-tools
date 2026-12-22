"""Аудит Judex, раунд 5 (20.12.2026), § 3.2 висновку раунду 4: С4/С5 у ua_sait.py.

Автор: В'ячеслав Плескач. Шість сценаріїв Judex_R4_check.py як тести з очікуваннями аудитора, а також перше створення
таблиці перенаправлень, зміна цілі, втрата старої адреси в другому випуску, відмова в погодженні, тестовий режим і
повторна перевірка в push_khab після pull --rebase. Усе — у тимчасових git-репозиторіях (віддалений — локальний bare),
без мережі й без доступу до справжнього сайту.
"""
import contextlib, io, json, os, subprocess, sys, tempfile, types, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ua_sait as S  # noqa: E402

AVTOR = ["-c", "user.name=В'ячеслав Плескач", "-c", "user.email=viacheslavpleskach-cpu@users.noreply.github.com"]
OK = {"do": "B", "dia": "perenapravyty", "prychyna": "тест", "data": "2026-12-20", "pohodzheno": True}


def git(d, *a):
    return subprocess.run(["git", "-C", d, *AVTOR, *a], check=True, capture_output=True, text=True).stdout


class Sait:
    """Клон сайту з чотирма файлами; базовий стан закомічено й надіслано в локальний bare-репозиторій."""

    def __init__(self, tmp, ua=None, vp=None, red=None, z_tablytseiu=True):
        self.remote = os.path.join(tmp, "remote.git")
        self.d = os.path.join(tmp, "klon")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.remote], check=True)
        subprocess.run(["git", "clone", "-q", self.remote, self.d], check=True, capture_output=True)
        # автор — у самому клоні, як у кроці С1 завдання: push_khab робить pull --rebase без -c user.*, а на сервері GitHub
        # загальних налаштувань git немає («Committer identity unknown»)
        for i in (1, 3):
            subprocess.run(["git", "-C", self.d, "config", *AVTOR[i].split("=", 1)], check=True)
        git(self.d, "checkout", "-q", "-b", "main")
        self.ua = ua if ua is not None else [{"id": i, "o": "ВРП", "n": i, "d": "2020-01-01"} for i in "AB"]
        self.vp = vp if vp is not None else [{"i": "X"}, {"i": "Y"}]
        self.red = red if red is not None else {"old": dict(OK)}
        self.dod = {}
        self.write(z_tablytseiu)
        git(self.d, "add", "-A"); git(self.d, "commit", "-qm", "base"); git(self.d, "push", "-q", "origin", "main")

    def write(self, z_tablytseiu=True, onovleno="2026-12-20"):
        dani = {"meta": {"onovleno": onovleno, "nabir": "2026-11-19"}, "rishennia": self.ua}
        for f, v in zip(S.FAILY, [dani, self.dod, {"meta": {"onovleno": onovleno}, "p": self.vp},
                                  {"meta": {"onovleno": onovleno}, "perenapravlennia": self.red}]):
            if f in ("ua/dani.json", "ua/perenapravlennia.json"):
                v["meta"]["judex_origin"] = S.reiestry_origin()
            p = os.path.join(self.d, f)
            if f == "ua/perenapravlennia.json" and not z_tablytseiu:
                if os.path.exists(p):
                    os.remove(p)
                continue
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(v, fh, ensure_ascii=False)

    def run(self, **kw):
        a = types.SimpleNamespace(hub=self.d, commit=False, push=False, trailer=[], **kw)
        z = {"rez_zapysano": [], "rez_vidkhyleno": {}}
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = S.porivniannia_i_perevirka(a, z)
        z["_vyvid"] = out.getvalue()
        return rc, z

    def tablytsia(self):
        p = os.path.join(self.d, "ua/perenapravlennia.json")
        return json.load(open(p, encoding="utf-8"))["perenapravlennia"] if os.path.exists(p) else None


class R4Stsenarii(unittest.TestCase):
    """Шість сценаріїв Judex_R4_check.py з очікуваннями § 3.2."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.s = Sait(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_1_zamina_id_u_daidzhesti(self):
        self.s.vp[0]["i"] = "Z"; self.s.write()
        rc, z = self.s.run()
        self.assertEqual(rc, 2)
        self.assertTrue(any("vpvs/dajdzhest.json: зникли записи ['X']" in p for p in z["problemy"]))

    def test_2_lyshe_novyi_pohodzhenyi_perekhid_ne_vidkydaietsia(self):
        self.s.red["added"] = dict(OK); self.s.write()
        rc, z = self.s.run()
        self.assertEqual(rc, 0)
        self.assertTrue(z["zminy"])
        self.assertEqual(z["zmineni_faily"], ["ua/perenapravlennia.json"])
        self.assertIn("added", self.s.tablytsia())        # С4 не відновила старий файл
        self.assertEqual(z["perenapravlennia"]["novi"], ["added"])

    def test_3_vtrata_istorychnoho_perekhodu_razom_z_inshoiu_zminoiu(self):
        self.s.red.clear(); self.s.ua[0]["v"] = "new"; self.s.write()
        rc, z = self.s.run()
        self.assertEqual(rc, 2)
        self.assertTrue(any("втрачено історичне перенаправлення ['old']" in p for p in z["problemy"]))

    def test_4_perekhid_z_pohodzheno_false_zupyniaie_vypusk(self):
        self.s.ua.pop(0); self.s.red["A"] = {**OK, "pohodzheno": False}; self.s.write()
        rc, z = self.s.run()
        self.assertEqual(rc, 2)
        self.assertTrue(any("без погодження власника" in p and "'A'" in p for p in z["problemy"]))

    def test_5_povtor_id_u_daidzhesti(self):
        self.s.vp.append({"i": "Y"}); self.s.ua[0]["v"] = "new"; self.s.write()
        rc, z = self.s.run()
        self.assertEqual(rc, 2)
        self.assertTrue(any("vpvs/dajdzhest.json: повтор id" in p and "'Y'" in p for p in z["problemy"]))

    def test_6_aktyvnyi_id_vodnochas_stara_adresa(self):
        self.s.red["A"] = dict(OK); self.s.ua[0]["v"] = "new"; self.s.write()
        rc, z = self.s.run()
        self.assertEqual(rc, 2)
        self.assertTrue(any("стара адреса водночас є активним записом ['A']" in p for p in z["problemy"]))


class NoviStsenarii(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_zmin_nemaie_lyshe_data(self):
        s = Sait(self.tmp.name); s.write(onovleno="2026-12-22")
        rc, z = s.run()
        self.assertEqual((rc, z["zminy"]), (0, False))
        self.assertEqual(git(s.d, "status", "--porcelain").strip(), "")

    def test_zmina_prohalyn_ne_vvazhaietsia_vidsutnistiu_zmin(self):
        s = Sait(self.tmp.name)
        p = os.path.join(s.d, "ua/dani.json"); d = json.load(open(p, encoding="utf-8"))
        d["meta"]["prohalyny"] = [{"data": "2026-11-20", "opys": "тест"}]
        json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
        rc, z = s.run()
        self.assertEqual((rc, z["zminy"], z["zmineni_faily"]), (0, True, ["ua/dani.json"]))

    def test_pershe_stvorennia_tablytsi(self):
        s = Sait(self.tmp.name, red={}, z_tablytseiu=False)
        s.ua.pop(0); s.red["A"] = dict(OK); s.write()
        rc, z = s.run()
        self.assertEqual(rc, 0, z.get("problemy"))
        self.assertEqual(z["vylucheno_za_vypravlenniam"], ["A"])
        self.assertEqual(z["perenapravlennia"]["bulo"], 0)

    def test_pershe_stvorennia_bez_pohodzhennia(self):
        s = Sait(self.tmp.name, red={}, z_tablytseiu=False)
        s.ua.pop(0); s.red["A"] = {**OK, "pohodzheno": False}; s.write()
        self.assertEqual(s.run()[0], 2)

    def test_zmina_tsili(self):
        s = Sait(self.tmp.name, ua=[{"id": i, "o": "ВРП", "n": i, "d": "2020-01-01"} for i in "ABC"])
        s.red["old"]["do"] = "C"; s.write()
        rc, z = s.run()
        self.assertEqual(rc, 2)
        self.assertTrue(any("змінено ціль чи дію історичного перенаправлення ['old']" in p for p in z["problemy"]))
        rc, z = s.run(dozvil_perenapravlennia=["old"])     # з окремим дозволом власника — допустимо
        self.assertEqual(rc, 0, z.get("problemy"))

    def test_zmina_dii(self):
        s = Sait(self.tmp.name); s.red["old"]["dia"] = "obiednaty"; s.write()
        self.assertEqual(s.run()[0], 2)

    def test_vtrata_staroi_adresy_u_druhomu_vypusku(self):
        s = Sait(self.tmp.name)
        # випуск 1: A вилучено з погодженим перенаправленням A → B
        s.ua.pop(0); s.red["A"] = dict(OK); s.write()
        self.assertEqual(s.run()[0], 0)
        git(s.d, "commit", "-qm", "випуск 1")
        # випуск 2: рядок реєстру виправлень зник — таблиця без A, запису A теж немає
        del s.red["A"]; s.ua[0]["v"] = "new"; s.write()
        rc, z = s.run()
        self.assertEqual(rc, 2)
        self.assertTrue(any("втрачено історичне перенаправлення ['A']" in p for p in z["problemy"]))

    def test_vidmova_v_pohodzhenni_riadky_ne_true(self):
        for v in (False, "ні", "так", "true", 1, None, "  "):
            with self.subTest(pohodzheno=v):
                with tempfile.TemporaryDirectory() as t:
                    s = Sait(t); s.ua.pop(0); s.red["A"] = {**OK, "pohodzheno": v}; s.write()
                    self.assertEqual(s.run()[0], 2)

    def test_lantsiuh_perenapravlen(self):
        s = Sait(self.tmp.name); s.ua.pop(0); s.red["A"] = dict(OK, do="old"); s.write()
        rc, z = s.run()
        self.assertEqual(rc, 2)
        self.assertTrue(any("інша стара адреса ['A']" in p for p in z["problemy"]))

    def test_tsil_vidsutnia(self):
        s = Sait(self.tmp.name); s.ua.pop(0); s.red["A"] = dict(OK, do="NEMA"); s.write()
        self.assertEqual(s.run()[0], 2)

    def test_testovyi_rezhym_blokuie_publikatsiiu(self):
        s = Sait(self.tmp.name); s.ua.pop(0); s.red["A"] = {**OK, "pohodzheno": False}; s.write()
        rc, z = s.run(test_bez_publikatsii=True)
        self.assertEqual(rc, 0, z.get("problemy"))
        self.assertEqual(z["publikatsiia"], "заблоковано (тестовий режим)")
        self.assertTrue(z["poperedzhennia"])
        self.assertEqual(git(s.d, "rev-list", "--count", "HEAD").strip(), "1")      # коміту немає
        a = types.SimpleNamespace(hub=s.d, commit=True, push=False, trailer=[], test_bez_publikatsii=True)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(S.porivniannia_i_perevirka(a, {"rez_zapysano": [], "rez_vidkhyleno": {}}), 2)

    def test_testovyi_rezhym_ne_vybachaie_vtraty_adresy(self):
        s = Sait(self.tmp.name); s.red.clear(); s.ua[0]["v"] = "new"; s.write()
        self.assertEqual(s.run(test_bez_publikatsii=True)[0], 2)

    def test_povtor_id_u_rishenniakh(self):
        s = Sait(self.tmp.name); s.ua.append(dict(s.ua[0])); s.write()
        rc, z = s.run()
        self.assertEqual(rc, 2)
        self.assertTrue(any("ua/dani.json: повтор id" in p for p in z["problemy"]))


class PovtornaPerevirkaPisliaRebase(unittest.TestCase):
    """push_khab: перший push відхилено, pull --rebase приносить чужу зміну, після якої стан непридатний — push не робиться."""

    def test_rebase_i_aktyvna_stara_adresa(self):
        with tempfile.TemporaryDirectory() as t:
            s = Sait(t)
            # інший запуск: у віддаленому main з'являється перенаправлення Q → B
            inshyi = os.path.join(t, "inshyi")
            subprocess.run(["git", "clone", "-q", s.remote, inshyi], check=True, capture_output=True)
            p = os.path.join(inshyi, "ua/perenapravlennia.json"); d = json.load(open(p, encoding="utf-8"))
            d["perenapravlennia"]["Q"] = dict(OK)
            json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
            git(inshyi, "commit", "-qam", "інший запуск"); git(inshyi, "push", "-q", "origin", "main")
            # наш запуск додає активний запис Q (локально допустимо)
            s.ua.append({"id": "Q", "o": "ВРП", "n": "Q", "d": "2020-01-02"}); s.write()
            a = types.SimpleNamespace(hub=s.d, commit=True, push=True, trailer=[])
            z = {"rez_zapysano": [], "rez_vidkhyleno": {}}
            with contextlib.redirect_stdout(io.StringIO()) as out:
                rc = S.porivniannia_i_perevirka(a, z)
            self.assertEqual(rc, 2, out.getvalue())
            self.assertTrue(any("активним записом ['Q']" in p for p in z["problemy_pered_push"]))
            # у віддаленому main — лише коміт іншого запуску
            self.assertEqual(subprocess.run(["git", "-C", s.remote, "log", "--format=%s", "main"], capture_output=True,
                                            text=True).stdout.split("\n")[0], "інший запуск")

    def test_rebase_bez_problem_push(self):
        with tempfile.TemporaryDirectory() as t:
            s = Sait(t)
            inshyi = os.path.join(t, "inshyi")
            subprocess.run(["git", "clone", "-q", s.remote, inshyi], check=True, capture_output=True)
            p = os.path.join(inshyi, "vpvs/dajdzhest.json"); d = json.load(open(p, encoding="utf-8"))
            d["p"].append({"i": "W"})
            json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
            git(inshyi, "commit", "-qam", "інший запуск"); git(inshyi, "push", "-q", "origin", "main")
            s.ua[0]["v"] = "new"; s.write()
            a = types.SimpleNamespace(hub=s.d, commit=True, push=True, trailer=[])
            with contextlib.redirect_stdout(io.StringIO()):
                rc = S.porivniannia_i_perevirka(a, {"rez_zapysano": [], "rez_vidkhyleno": {}})
            self.assertEqual(rc, 0)


class FunktsiiaPerevirky(unittest.TestCase):
    """perevirka_publikatsii — чиста функція: та сама, що в С5 і в push_khab."""

    def st(self, ua, vp, red):
        return {"ua/dani.json": {"rishennia": ua}, "ua/dodatky.json": {}, "vpvs/dajdzhest.json": {"p": vp},
                "ua/perenapravlennia.json": {"perenapravlennia": red}}

    def test_zhyvyi_znimok_usi_adresy(self):
        st = self.st([{"id": i} for i in "ABC"], [], {"old": dict(OK)})
        nv = self.st([{"id": "B"}], [], {"old": dict(OK), "A": dict(OK)})
        pr, _ = S.perevirka_publikatsii(st, nv, sudw=set())
        self.assertTrue(any("зникли записи без перенаправлення ['C']" in p for p in pr))


if __name__ == "__main__":
    unittest.main()
