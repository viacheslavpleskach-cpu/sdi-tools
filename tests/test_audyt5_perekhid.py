"""Аудит Judex, раунд 5: одноразовий перехід додатків (ua_perekhid.py) і порівняння 1.2 (ua_porivniannia.py).

Автор: В'ячеслав Плескач. Синтетичні знеособлені тексти; Диск і набори не потрібні (ua_dodatky.tekst підмінено).
"""
import contextlib, hashlib, io, json, os, subprocess, sys, tempfile, unittest
from unittest import mock

KORIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KORIN)
import ua_dodatky as UD  # noqa: E402
import ua_perekhid as PH  # noqa: E402

Z = " частини першої статті 106 Закону України «Про судоустрій і статус суддів»."
TEKSTY = {
    "1дп:1/1дп/15-20": ("Палата відкрила дисциплінарну справу за ознаками проступку, передбаченого пунктом 3" + Z
                        + " Дослідивши матеріали, Палата не встановила ознак проступку, передбаченого пунктом 3" + Z),
    "1дп:2/1дп/15-20": "Палата відкрила дисциплінарну справу за ознаками проступку, передбаченого пунктом 1" + Z,
}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


class Perekhid(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); d = self.t.name
        self.dani = os.path.join(d, "dani.json"); self.dod = os.path.join(d, "dod.json"); self.ids = os.path.join(d, "ids.txt")
        json.dump({"rishennia": [{"id": i, "o": "1дп"} for i in list(TEKSTY) + ["1дп:3/1дп/15-20"]]
                   + [{"id": "ВП ВС:x:2020-01-01", "o": "ВП ВС"}]}, open(self.dani, "w"), ensure_ascii=False)
        json.dump({"1дп:1/1дп/15-20": {"kv": ["п. 3"], "kvd": "відкриття"}, "1дп:3/1дп/15-20": {"kv": ["п. 4"]}},
                  open(self.dod, "w"), ensure_ascii=False)
        open(self.ids, "w").write("1дп:2/1дп/15-20\n")
        self.out = os.path.join(d, "out.json"); self.rez = os.path.join(d, "rez")

    def tearDown(self):
        self.t.cleanup()

    def zapusk(self, khesh=None, dod=None):
        argv = ["ua_perekhid.py", "--dani", self.dani, "--dodatky", dod or self.dod, "--khesh", khesh or sha(self.dod),
                "--out", self.out, "--rezerv", self.rez, "--osoby-id", self.ids, "--teksty", self.t.name]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(UD, "tekst", lambda r, c: TEKSTY.get(r["id"], "")), \
                mock.patch.object(UD, "rezultaty_osib", lambda t: [{"k": "a", "diia": "притягнення", "stj": "догана"}]), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            try:
                PH.main(); kod = 0
            except SystemExit as e:
                kod = e.code
        return kod, out.getvalue()

    def test_perekhid_i_povtor(self):
        kod, v = self.zapusk()
        self.assertEqual(kod, 0, v)
        x = json.load(open(self.out))
        self.assertEqual(x["1дп:1/1дп/15-20"]["kvs"]["etap"], {"п. 3": "після розгляду"})
        self.assertEqual(x["1дп:1/1дп/15-20"]["kvs"]["vidkryttia"], ["п. 3"])
        self.assertIn("osoby", x["1дп:2/1дп/15-20"])                     # лише за переліком
        self.assertNotIn("osoby", x["1дп:1/1дп/15-20"])
        self.assertEqual(x["1дп:3/1дп/15-20"], {"kv": ["п. 4"]})          # без тексту — без змін
        man = json.load(open(os.path.join(self.rez, f"perekhid_{sha(self.dod)[:16]}.json")))
        self.assertEqual((man["do"], man["pislia"], man["bez_tekstu"]), (sha(self.dod), sha(self.out), ["1дп:3/1дп/15-20"]))
        self.assertEqual(sha(os.path.join(self.rez, man["rezerv"])), sha(self.dod))     # резервна копія
        kod, v = self.zapusk()                                              # повтор — нічого не робить
        self.assertEqual(kod, 0); self.assertIn("уже виконано", v)
        self.assertEqual(sha(self.out), man["pislia"])

    def test_inshyi_khesh(self):
        kod, v = self.zapusk(khesh="0" * 64)
        self.assertEqual(kod, 2); self.assertFalse(os.path.exists(self.out))

    def test_out_zminenyi_pislia_perekhodu(self):
        self.zapusk()
        open(self.out, "a").write(" ")
        self.assertEqual(self.zapusk()[0], 2)


class Porivniannia12(unittest.TestCase):
    def kod(self, a, b, per, per_do=None, zhyvyi=None, stari=None):
        with tempfile.TemporaryDirectory() as d:
            J = lambda n, x: (json.dump(x, open(os.path.join(d, n), "w"), ensure_ascii=False), os.path.join(d, n))[1]
            args = [sys.executable, "-I", os.path.join(KORIN, "ua_porivniannia.py"), J("a", {"rishennia": a, "meta": {"onovleno": "1"}}),
                    J("b", {"rishennia": b, "meta": {"onovleno": "2"}}), "--out", os.path.join(d, "o.csv"),
                    "--perenapr", J("c", {"perenapravlennia": per}), "--out-perenapr", os.path.join(d, "p.csv")]
            if per_do is not None:
                args += ["--perenapr-do", J("e", {"perenapravlennia": per_do})]
            if zhyvyi is not None:
                args += ["--zhyvyi", J("z", {"rishennia": [{"id": i} for i in zhyvyi]})]
            if stari is not None:
                open(os.path.join(d, "s.txt"), "w").write("\n".join(stari)); args += ["--stari-adresy", os.path.join(d, "s.txt")]
            r = subprocess.run(args, capture_output=True, text=True)
            return r.returncode, r.stdout, open(os.path.join(d, "o.csv"), encoding="utf-8").read()

    def test_vtrata_adresy_v_tablytsi(self):
        A = [{"id": "B", "o": "ВРП"}]
        self.assertEqual(self.kod(A, A, {}, per_do={"X": {"do": "B", "dia": "perenapravyty"}})[0], 2)
        self.assertEqual(self.kod(A, A, {"X": {"do": "B", "dia": "obiednaty"}}, per_do={"X": {"do": "B", "dia": "perenapravyty"}})[0], 2)
        self.assertEqual(self.kod(A, A, {"X": {"do": "B", "dia": "perenapravyty"}}, per_do={"X": {"do": "B", "dia": "perenapravyty"}})[0], 0)

    def test_zhyvyi_znimok_i_stari_adresy(self):
        A = [{"id": "B", "o": "ВРП"}]
        self.assertEqual(self.kod(A, A, {"X": {"do": "B"}}, zhyvyi=["B", "X"], stari=["X"])[0], 0)
        self.assertEqual(self.kod(A, A, {}, zhyvyi=["B", "X"])[0], 2)
        self.assertEqual(self.kod(A, A, {"X": {"do": "B"}}, stari=["X", "Y"])[0], 2)

    def test_novi_polia_i_filtr(self):
        a = [{"id": "V", "o": "ВП ВС", "pt": "по суті", "pred_org": "ВРП"}]
        b = [{"id": "V", "o": "ВП ВС", "pt": "процесуальна", "pred_org": "ВРЮ", "predu": "u"}, {"id": "N", "o": "1дп", "kvnr": ["п. 3"]}]
        kod, out, csvt = self.kod(a, b, {})
        self.assertIn("V;змінено;pred_org;ВРП;ВРЮ", csvt); self.assertIn("V;змінено;predu;;u", csvt)
        self.assertIn("N;новий: поле;kvnr", csvt)
        self.assertIn("до 1, після 1", out)                                 # фактичний фільтр лічильника
        self.assertEqual(csvt.count("V;змінено;pred_org"), 1)              # поле — один раз


if __name__ == "__main__":
    unittest.main()
