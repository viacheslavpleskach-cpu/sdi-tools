"""Офлайн-тести: акт без тексту в наборі ВРП 16a4fb23 (поле texts порожнє) не спричиняє завантаження архіву текстів (571 МБ)
ні в `vrp_vidkryti_dani.py tekst`, ні в `ua_dodatky.py` (його кличе `ua_sait.py zbir`). Реєстр СДІ, № 565, 566.

Автор: В'ячеслав Плескач. З 29.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import contextlib, io, os, sys, tempfile, unittest
from unittest import mock

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import ua_dodatky as UD  # noqa: E402
import vrp_vidkryti_dani as V  # noqa: E402


def z(num, day, texts):
    return {"decisionNum": num, "day": day, "title": "Про часткове скасування рішення", "texts": texts, "org": "ВРП",
            "votingFor": 10, "votingAgainst": 1}


NABIR = [z("111/0/15-26", "2026-05-19", []), z("222/0/15-26", "2026-05-20", ["222_20.05.2026.docx"])]
BEZ = {"id": "ВРП:111/0/15-26", "n": "111/0/15-26", "d": "2026-05-19", "o": "ВРП"}
Z_TEKSTOM = {"id": "ВРП:222/0/15-26", "n": "222/0/15-26", "d": "2026-05-20", "o": "ВРП"}
NEMAIE = {"id": "ВРП:333/0/15-26", "n": "333/0/15-26", "d": "2026-05-21", "o": "ВРП"}


class Osnova(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.td = td.name
        self.arkhiv = os.path.join(self.td, "arkhiv")
        os.makedirs(self.arkhiv)
        with open(os.path.join(self.arkhiv, "222_20.05.2026.docx"), "w", encoding="utf-8") as f:
            f.write("файл")
        self.texts_dir = mock.Mock(return_value=self.arkhiv)
        for p in (mock.patch.object(V, "load_json", lambda a: [dict(x) for x in NABIR]),
                  mock.patch.object(V, "texts_dir", self.texts_dir),
                  mock.patch.object(V, "resource", mock.Mock(side_effect=AssertionError("завантаження з мережі"))),
                  mock.patch.object(UD, "_NB", None), mock.patch.object(UD, "_DR", {})):
            p.start()
            self.addCleanup(p.stop)


class TestKomandaTekst(Osnova):
    def tekst(self, *args):
        """→ (код чи повідомлення виходу, вивід)."""
        out = io.StringIO()
        kudy = os.path.join(self.td, "vyvid")
        with mock.patch.object(sys, "argv", ["vrp_vidkryti_dani.py", "tekst", *args, "--dir", kudy]), contextlib.redirect_stdout(out):
            try:
                V.main()
                kod = None
            except SystemExit as e:
                kod = e.code
        return kod, out.getvalue()

    def test_bez_tekstu_arkhiv_ne_potriben(self):
        kod, vyvid = self.tekst("111/0/15-26")
        self.texts_dir.assert_not_called()
        self.assertIn("Тексту акта № 111/0/15-26 у наборі немає", kod)
        self.assertIn("від 19.05.2026", vyvid)                       # реквізити й голосування показано
        self.assertFalse(os.path.exists(os.path.join(self.td, "vyvid")))

    def test_bez_tekstu_z_kliuchem_arkhiv(self):
        kod, vyvid = self.tekst("111/0/15-26", "--arkhiv")
        self.texts_dir.assert_called_once()
        self.assertIn("файлів акта в архіві немає", vyvid)
        self.assertIsNone(kod)

    def test_z_tekstom(self):
        kod, vyvid = self.tekst("222/0/15-26")
        self.texts_dir.assert_called_once()
        self.assertIsNone(kod)
        self.assertTrue(os.path.exists(os.path.join(self.td, "vyvid", "222_20.05.2026.docx")))
        self.assertIn("від 20.05.2026", vyvid)

    def test_akta_nemaie(self):
        kod, _ = self.tekst("333/0/15-26")
        self.texts_dir.assert_not_called()
        self.assertIn("Акта № 333/0/15-26 у наборі немає", kod)


class TestUaDodatky(Osnova):
    def kesh(self):
        return os.path.join(self.td, "kesh")

    def test_bez_tekstu_arkhiv_ne_potriben(self):
        for r in (BEZ, NEMAIE):
            self.assertEqual(UD.tekst(r, self.kesh()), "", r["id"])
        self.texts_dir.assert_not_called()

    def test_z_tekstom_arkhiv_potriben(self):
        with mock.patch.object(V, "to_text", lambda fp: "вирішила: " + "текст " * 200):
            self.assertIn("вирішила", UD.tekst(Z_TEKSTOM, self.kesh()))
            self.texts_dir.assert_called_once()
            UD.tekst(Z_TEKSTOM, self.kesh())                         # удруге — з кешу
        self.texts_dir.assert_called_once()


if __name__ == "__main__":
    unittest.main()
