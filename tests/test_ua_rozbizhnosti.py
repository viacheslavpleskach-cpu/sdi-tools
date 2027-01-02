"""Офлайн-тести перевірки розбіжності виду стягнення в тексті рішення ДП (реєстр СДІ, № 597): вид, який палата обрала
в мотивах, і вид у резолютивній частині; строк позбавлення доплат за ч. 1 ст. 109 Закону «Про судоустрій і статус суддів».
Тексти вигадані (за зразком формул рішень палат), без імен.

Автор: В'ячеслав Плескач. З 02.01.2027. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import argparse, contextlib, io, json, os, sys, tempfile, unittest
from unittest import mock

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import ua_dodatky as UD  # noqa: E402
import ua_sait as S  # noqa: E402

VSTUP = ("Третя Дисциплінарна палата Вищої ради правосуддя розглянула дисциплінарну справу. " * 3
         + "Частиною першою статті 109 Закону передбачено шість видів дисциплінарних стягнень: 1) попередження; "
         "2) догана – з позбавленням права на отримання доплат протягом одного місяця; 3) сувора догана – з позбавленням "
         "права на отримання доплат протягом трьох місяців. ")
REZ = ("Керуючись статтею 50 Закону України «Про Вищу раду правосуддя», Третя Дисциплінарна палата Вищої ради правосуддя "
       "вирішила: притягнути суддю районного суду до дисциплінарної відповідальності та застосувати до неї дисциплінарне "
       "стягнення у виді {vyd}. Рішення може бути оскаржене.")
DOHANA_1 = "догани – з позбавленням права на отримання доплат до посадового окладу судді протягом одного місяця"
SUVORA_1 = "суворої догани – з позбавленням права на отримання доплат до посадового окладу судді протягом одного місяця"
SUVORA_3 = "суворої догани – з позбавленням права на отримання доплат до посадового окладу судді протягом трьох місяців"


def rishennia(motyvy, vyd):
    return VSTUP + motyvy + " " + REZ.format(vyd=vyd)


VYSNOVOK_DOHANA = ("Беручи до уваги наведене, Третя Дисциплінарна палата Вищої ради правосуддя висновує, що дисциплінарним "
                   "стягненням, яке є пропорційним до вчинених суддею дисциплінарних проступків, є стягнення у виді "
                   + DOHANA_1 + ".")


class TestMotyvy(unittest.TestCase):
    def test_rozbizhnist_vydu_i_doplat(self):
        """Як у 3дп:2477/3дп/15-26: у мотивах — догана, у резолютивній частині — сувора догана на 1 місяць."""
        t = rishennia("Застосування стягнення у виді попередження або догани не було б співмірним з характером порушень. "
                      + VYSNOVOK_DOHANA, SUVORA_1)
        self.assertEqual(UD.stjahnennia(t), ["сувора догана"])
        self.assertEqual(UD.stjahnennia_motyvy(t), "догана")
        r = UD.rozbizhnosti_stjahnennia(t)
        self.assertEqual(len(r), 2)
        self.assertIn("у мотивах — «догана», у резолютивній частині — «сувора догана»", r[0])
        self.assertIn("на 1 міс. (за ч. 1 ст. 109 — 3 міс.)", r[1])

    def test_zbih(self):
        t = rishennia(VYSNOVOK_DOHANA, DOHANA_1)
        self.assertEqual(UD.stjahnennia_motyvy(t), "догана")
        self.assertEqual(UD.rozbizhnosti_stjahnennia(t), [])

    def test_suvora_dohana_3_misiatsi_bez_zauvazhen(self):
        t = rishennia("Палата вважає, що необхідно застосувати до судді дисциплінарне стягнення у виді " + SUVORA_3 + ".",
                      SUVORA_3)
        self.assertEqual(UD.rozbizhnosti_stjahnennia(t), [])

    def test_vidkhylena_propozytsiia_inspektora(self):
        """Як у 3дп:1016/3дп/15-26: пропозицію інспектора про сувору догану відхилено, обрано попередження."""
        t = rishennia("Палата дійшла висновку, що пропорційним учиненому проступку є застосування до судді дисциплінарного "
                      "стягнення у виді попередження. Палата дійшла висновку про відхилення пропозиції дисциплінарного "
                      "інспектора про застосування до судді дисциплінарного стягнення у виді " + SUVORA_3 + ".",
                      "попередження")
        self.assertEqual(UD.stjahnennia_motyvy(t), "попередження")
        self.assertEqual(UD.rozbizhnosti_stjahnennia(t), [])

    def test_davnishe_stiahnennia_i_dumka_uchasnyka(self):
        """Давніше стягнення («притягнула … застосувала»), думка учасника, погашене стягнення — не висновок палати."""
        t = rishennia("Рішенням палати від 1 березня 2025 року № 100/3дп/15-25 суддю притягнула до відповідальності та "
                      "застосувала до нього дисциплінарне стягнення у виді " + DOHANA_1 + ". Інспектор пропонує застосувати "
                      "стягнення у виді догани, що, на його думку, є пропорційним. Суддя вважається такою, що не має "
                      "дисциплінарного стягнення, бо з дня застосування стягнення у виді догани минув рік.", "попередження")
        self.assertEqual(UD.stjahnennia_motyvy(t), "")
        self.assertEqual(UD.rozbizhnosti_stjahnennia(t), [])

    def test_shtraf_z_inshoi_spravy(self):
        """«Стягнення у виді штрафу … звільнено» (з розглянутої суддею справи) — не дисциплінарне стягнення."""
        t = rishennia("Палата враховує, що основне стягнення у виді штрафу призначено, а від сплати збору особу звільнено. "
                      "Палата вважає, що необхідно застосувати до судді стягнення у виді попередження.", "попередження")
        self.assertEqual(UD.stjahnennia_motyvy(t), "попередження")
        self.assertEqual(UD.rozbizhnosti_stjahnennia(t), [])

    def test_nadto_suvore(self):
        t = rishennia("Палата вважає, що стягнення у виді подання про звільнення судді з посади буде надто суворим.",
                      SUVORA_3)
        self.assertEqual(UD.stjahnennia_motyvy(t), "")


class TestKomanda(unittest.TestCase):
    def test_lyshe_dp_i_fail(self):
        """stjahnennia --rozbizhnosti: розбіжності лише для рішень ДП (ВРП переказує рішення палати); дані — ті самі, що без ключа."""
        t_dp = rishennia(VYSNOVOK_DOHANA, SUVORA_1)
        recs = [{"id": "3дп:1/3дп/15-26", "o": "3дп", "v": "притягнення"},
                {"id": "ВРП:2/0/15-26", "o": "ВРП", "v": "змінено"}]
        with tempfile.TemporaryDirectory() as d:
            dani, dod, rozb = (os.path.join(d, x) for x in ("dani.json", "dodatky.json", "rozb.json"))
            json.dump({"rishennia": recs}, open(dani, "w", encoding="utf-8"))
            json.dump({}, open(dod, "w", encoding="utf-8"))
            a = argparse.Namespace(dani=dani, dodatky=dod, teksty=d, usi=False, rozbizhnosti=rozb, propusky="")
            out = io.StringIO()
            with mock.patch.object(UD, "tekst", return_value=t_dp), contextlib.redirect_stdout(out):
                UD.cmd_stjahnennia(a)
            r = json.load(open(rozb, encoding="utf-8"))
            self.assertEqual(list(r), ["3дп:1/3дп/15-26"])
            self.assertIn("розбіжність щодо стягнення в тексті рішення: 1", out.getvalue())
            self.assertEqual(json.load(open(dod, encoding="utf-8"))["3дп:1/3дп/15-26"]["stj"], ["сувора догана"])


class TestZvit(unittest.TestCase):
    def test_riadok(self):
        r = S.rozbizhnosti_riadok({"3дп:2477/3дп/15-26": ["у мотивах — «догана», у резолютивній частині — «сувора догана»"]})
        self.assertTrue(r.startswith("ЗВІТ: розбіжність щодо стягнення в тексті рішення (1;"))
        self.assertIn("2477/3дп/15-26 — у мотивах", r)
        self.assertNotIn("3дп:", r)


if __name__ == "__main__":
    unittest.main()
