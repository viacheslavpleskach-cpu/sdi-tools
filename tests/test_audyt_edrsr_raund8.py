"""Регресійні тести: аудит ЄДРСР, рецензія раунду 3, черга В — доопрацювання Claude до № 33 і № 44.

Автор: В'ячеслав Плескач. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію; потрібні pandas, pypdf,
reportlab для PDF-тесту). Синтетичні дані без мережі й без персональних даних.

№ 33 (ukhvaly_stan_sprav.py 1.5.0; на патчі аудитора без доопрацювання не проходять):
  - код суду ЄДРСР з нулями попереду (0115) і код у протоколі без них (115) — той самий суд;
  - протокол без ручної звірки → стан «не встановлено» і файл <out>.peredacha_na_zvirku.tsv з усіма полями протоколу,
    причинами й порожньою колонкою zvireno_doc_id; після заповнення zvireno_doc_id копія, передана через --zvirka разом з повним --protokoly,
    дає «передана»;
  - файл кандидатів попереднього запуску видаляється, якщо нових кандидатів немає.
№ 44 (skily_audyt.py 1.9.0; на 1.8.3 не проходять): маніфест експортованих байтів (SHA-256 кожного файла пакета) і
перевірка кінцевого ZIP — зайвий, відсутній чи змінений файл зупиняє збірку.
"""
import contextlib
import csv
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)

try:
    import pandas as pd
except ImportError:            # pragma: no cover
    pd = None

SUDDIA = "Вигадько С. В."
PROT_KOL = ["date_any", "court_code", "case_number", "proc_number", "protocol_type", "distribution_start",
            "reporting_judge"]


@unittest.skipIf(pd is None, "немає pandas")
class Raund8_33PeredachaNaZvirku(unittest.TestCase):

    def setUp(self):
        import ukhvaly_stan_sprav
        self.U = ukhvaly_stan_sprav
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = self.tmp.name
        k = pd.DataFrame([dict(doc_id="11", court_code="0115", cause_num="115/7/25", adjudication_date="2025-01-01",
                               kind="OPEN", judgment_form="Ухвала", category_name="Цивільні", judge=SUDDIA)])
        allc = pd.DataFrame([dict(judge=SUDDIA, cause_num="115/7/25", adjudication_date="2025-01-01")])
        k.to_csv(os.path.join(self.t, "k.tsv"), sep="\t", index=False)
        allc.to_csv(os.path.join(self.t, "a.tsv"), sep="\t", index=False)
        self.out = os.path.join(self.t, "c.tsv")
        self.kand = self.out + ".peredacha_na_zvirku.tsv"

    def protokoly(self, rows, z_zvirkoiu=None):
        p = os.path.join(self.t, "pr.tsv")
        kol = PROT_KOL + (["zvireno_doc_id"] if z_zvirkoiu is not None else [])
        with open(p, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, delimiter="\t")
            w.writerow(kol)
            for r in rows:
                w.writerow(r + ([z_zvirkoiu] if z_zvirkoiu is not None else []))
        return p

    def cases(self, prot_path, *extra):
        argv = [os.path.join(self.t, "k.tsv"), os.path.join(self.t, "a.tsv"), SUDDIA, self.out, "2025-01-31",
                "--protokoly", prot_path, *extra]
        with contextlib.redirect_stdout(io.StringIO()):
            self.U.run_cases(argv)
        return pd.read_csv(self.out, sep="\t", dtype=str).iloc[0]

    RIADOK = ["2025-01-15", "115", "115/7/25", "2/115/12/25", "Протокол повторного автоматизованого розподілу",
              "2025-01-15", "Петренко О. І."]

    def test_kod_sudu_bez_nuliv_toi_samyi_sud(self):
        r = self.cases(self.protokoly([self.RIADOK], z_zvirkoiu="11"))
        self.assertEqual(r.stan, "передана")
        self.assertFalse(os.path.exists(self.kand))

    def test_bez_zvirky_kandydat_i_povtornyi_prohin(self):
        r = self.cases(self.protokoly([self.RIADOK]))
        self.assertEqual(r.stan, "не встановлено")
        self.assertTrue(os.path.exists(self.kand))
        kd = pd.read_csv(self.kand, sep="\t", dtype=str).fillna("")
        self.assertEqual(len(kd), 1)
        for c in PROT_KOL:                                   # усі поля протоколу
            self.assertIn(c, kd.columns)
        self.assertEqual(kd.columns[-1], "zvireno_doc_id")   # порожня, останньою — для ручної звірки
        self.assertEqual(kd.zvireno_doc_id.iloc[0], "")
        self.assertEqual(kd.lyshe_zvirka.iloc[0], "так")
        self.assertEqual(kd.doc_id_ostannikh_aktiv.iloc[0], "11")
        # звірку проведено → doc_id акта; копія через --zvirka
        kd.loc[0, "zvireno_doc_id"] = "11"
        p2 = os.path.join(self.t, "zvireno.tsv")
        kd.to_csv(p2, sep="\t", index=False)
        with self.assertRaises(SystemExit):
            self.cases(p2)
        r2 = self.cases(os.path.join(self.t, "pr.tsv"), "--zvirka", p2)
        self.assertEqual(r2.stan, "передана")
        self.assertFalse(os.path.exists(self.kand))          # старий файл кандидатів прибрано

    def test_apeliatsiia_ne_lyshe_zvirka(self):
        a = list(self.RIADOK)
        a[4] = "Протокол повторного автоматизованого розподілу апеляційної скарги"
        r = self.cases(self.protokoly([a]))
        self.assertEqual(r.stan, "не встановлено")
        kd = pd.read_csv(self.kand, sep="\t", dtype=str).fillna("")
        self.assertEqual(kd.lyshe_zvirka.iloc[0], "ні")
        self.assertIn("апеляція", kd.prychyny.iloc[0])


class Raund8_KodSudu(unittest.TestCase):
    """kliuch_spravy.kod_sudu (1.1.0): одна нормалізація коду суду для protokoly_poshuk.py і ukhvaly_stan_sprav.py."""

    def test_kod_sudu(self):
        import kliuch_spravy as ks
        import ukhvaly_stan_sprav as u
        for vkhid, ochik in [("0115", "115"), ("115", "115"), (" 0115 ", "115"), ("2606", "2606"), ("0", "0"),
                             ("000", "0"), ("", ""), (None, "")]:
            self.assertEqual(ks.kod_sudu(vkhid), ochik, vkhid)
            self.assertEqual(u.kod_sudu(vkhid), ochik, vkhid)

    def test_protokoly_poshuk_bez_vlasnykh_formul(self):
        tekst = open(os.path.join(KORIN, "protokoly_poshuk.py"), encoding="utf-8").read()
        self.assertNotIn("lstrip('0')", tekst)          # лише ks.kod_sudu (у SQL — ltrim)


class Raund8_44Manifest(unittest.TestCase):

    def setUp(self):
        import skily_audyt
        self.S = skily_audyt
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.K = os.path.join(self.tmp.name, "paket")
        os.makedirs(os.path.join(self.K, "dani"))
        with open(os.path.join(self.K, "a.txt"), "w", encoding="utf-8") as f:
            f.write("перший")
        with open(os.path.join(self.K, "dani", "b.tsv"), "w", encoding="utf-8") as f:
            f.write("x\ty\n")

    def zip_z(self, imia, dodaty=None, propustyty=None, zminyty=None):
        z = os.path.join(self.tmp.name, imia)
        with zipfile.ZipFile(z, "w") as zf:
            for kor, _, fs in os.walk(self.K):
                for f in fs:
                    pov = os.path.join(kor, f)
                    rel = os.path.relpath(pov, self.K).replace(os.sep, "/")
                    if rel == propustyty:
                        continue
                    dani = open(pov, "rb").read()
                    if rel == zminyty:
                        dani += b"!"
                    zf.writestr(rel, dani)
            if dodaty:
                zf.writestr(dodaty, b"zaivyi")
        return z

    def test_manifest_sha256(self):
        m = self.S.manifest_bajtiv(self.K)
        self.assertEqual(set(m), {"a.txt", "dani/b.tsv"})
        self.assertEqual(m["a.txt"]["sha256"], hashlib.sha256("перший".encode()).hexdigest())
        self.assertEqual(m["a.txt"]["bajtiv"], len("перший".encode()))

    def test_zip_zbihaietsia(self):
        m = self.S.manifest_bajtiv(self.K)
        self.assertEqual(self.S.pereviryty_zip(self.zip_z("ok.zip"), m), [])

    def test_zip_rozbizhnosti(self):
        m = self.S.manifest_bajtiv(self.K)
        for kw, slovo in [(dict(dodaty="c.txt"), "зайвий"), (dict(propustyty="a.txt"), "немає"),
                          (dict(zminyty="dani/b.tsv"), "SHA-256")]:
            p = self.S.pereviryty_zip(self.zip_z("x.zip", **kw), m)
            self.assertTrue(p, kw)
            self.assertTrue(any(slovo in x for x in p), (kw, p))


if __name__ == "__main__":
    unittest.main()
