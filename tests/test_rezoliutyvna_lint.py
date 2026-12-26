"""Офлайн-тести rezoliutyvna_lint.py (реєстр пропозицій, № 478): узгодженість резолютивної частини рішення окружного адмінсуду.
Усі тексти вигадані, імен і справжніх номерів справ немає.

Автор: В'ячеслав Плескач. З 26.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import rezoliutyvna_lint as R  # noqa: E402

KIN = " Рішення набирає законної сили після закінчення строку подання апеляційної скарги."
ORHAN = "Зобов'язати Головне управління Пенсійного фонду України "


def kody(motyvy, rez, kin=KIN):
    return [k for _, k, _ in R.perevirka(f"Суддя Вигадько В.В. ВСТАНОВИВ: {motyvy} ВИРІШИВ: {rez}{kin}")]


def zapusk(*a):
    with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()) as e:
        kod = R.main(list(a))
    return kod, o.getvalue() + e.getvalue()


class Mezha(unittest.TestCase):
    MOT = "Позов подано 18.12.2024. Строк – з 18.06.2024, період по 17.06.2024, з 01.07.2021, 18 червня 2024 року, 19.06.2024, 17.06.2024."

    def rez(self, mezha, poch):
        return f"Позов задовольнити частково. Позовні вимоги за період з 01.07.2021 {mezha} залишити без розгляду. {ORHAN}нарахувати та виплатити [позивач] з {poch} доплату до пенсії."

    def test_vstyk(self):
        self.assertEqual(kody(self.MOT, self.rez("по 17.06.2024 включно", "18.06.2024")), [])
        self.assertEqual(kody(self.MOT, self.rez("по 17.06.2024", "18 червня 2024 року")), [])

    def test_do_bez_vkliuchno(self):
        """«до 18.06.2024» читають і як «не включно»: обидва варіанти прийнятні."""
        self.assertEqual(kody(self.MOT, self.rez("до 18.06.2024", "18.06.2024")), [])
        self.assertEqual(kody(self.MOT, self.rez("до 17.06.2024", "18.06.2024")), [])

    def test_propushcheno(self):
        self.assertEqual(kody(self.MOT, self.rez("по 17.06.2024", "19.06.2024")), ["mezha"])

    def test_podvoieno(self):
        self.assertEqual(kody(self.MOT, self.rez("по 18.06.2024", "18.06.2024")), ["mezha"])


class Obsiah(unittest.TestCase):
    def test_bez_slova_chastkovo(self):
        self.assertEqual(kody("", "Позов задовольнити. Визнати протиправною відмову. У задоволенні решти позовних вимог відмовити."), ["obsiah"])

    def test_chastkovo(self):
        self.assertEqual(kody("", "Позов задовольнити частково. Визнати протиправною відмову. У задоволенні решти позовних вимог відмовити."), [])

    def test_povna_vidmova(self):
        self.assertEqual(kody("", "У задоволенні позову відмовити."), [])


class Daty(unittest.TestCase):
    def test_neisnuiucha(self):
        self.assertEqual(kody("з 31.06.2025", ORHAN + "нарахувати та виплатити [позивач] з 31.06.2025 пенсію."), ["data"])

    def test_nemaie_v_motyvakh(self):
        z = R.perevirka("ВСТАНОВИВ: звільнено 23.10.2025. ВИРІШИВ: Позов задовольнити. Поновити [позивач] на посаді з 24.10.2025." + KIN)
        self.assertEqual([k for _, k, _ in z], ["data_mot"])
        self.assertIn("найближча в мотивах – 23.10.2025", z[0][2])

    def test_slovamy_i_tsyframy_ta_sama(self):
        self.assertEqual(kody("з 1 лютого 2025 року", ORHAN + "перерахувати пенсію з 01.02.2025."), [])

    def test_data_zakonu_ne_rakhuietsia(self):
        self.assertEqual(kody("з 01.02.2025", ORHAN + "перерахувати пенсію з 01.02.2025 відповідно до Закону України від 28.02.1991 № 1."), [])

    def test_kinets_rishennia_ne_chytaietsia(self):
        self.assertEqual(kody("", "У задоволенні позову відмовити.", KIN + " Повне рішення складено 05.05.2025."), [])


class Sumy(unittest.TestCase):
    def test_suma(self):
        self.assertEqual(kody("заробіток 145 881,27 грн", "Стягнути на користь [позивач] середній заробіток у сумі 145881,27 грн."), [])
        self.assertEqual(kody("заробіток 145 881,27 грн", "Стягнути на користь [позивач] середній заробіток у сумі 145 818,27 грн."), ["suma_mot"])

    def test_suma_bez_hryven_u_motyvakh(self):
        self.assertEqual(kody("100 x 14,5 = 1450,00", "Стягнути середній заробіток 1 450 (одна тисяча чотириста п'ятдесят) грн."), [])

    def test_sudovyi_zbir_ne_rakhuietsia(self):
        self.assertEqual(kody("", "Позов задовольнити. Стягнути судовий збір у сумі 1211,20 грн."), [])


class Obovyazky(unittest.TestCase):
    def test_dovidka(self):
        m = "01.01.2025 01.02.2025"
        self.assertEqual(kody(m, ORHAN + "перерахувати пенсію з 01.01.2025 на підставі довідки станом на 01.01.2025."), ["dovidka"])
        self.assertEqual(kody(m, ORHAN + "перерахувати пенсію з 01.02.2025 на підставі довідки станом на 01.01.2025."), [])

    def test_dvi_daty(self):
        m = "01.02.2025 01.05.2025 01.06.2025 31.07.2025"
        self.assertEqual(kody(m, ORHAN + "перерахувати пенсію з 01.02.2025 та виплатити доплату з 01.05.2025."), ["dvi_daty"])
        self.assertEqual(kody(m, ORHAN + "зарахувати стаж з 01.02.2025 по 01.05.2025 і з 01.06.2025 по 31.07.2025."), [])

    def test_vyplachuvaty(self):
        self.assertEqual(kody("01.02.2025", ORHAN + "нараховувати та виплачувати доплату з 01.02.2025."), ["vyplach"])

    def test_mzp_lyshe_dlia_st39(self):
        self.assertEqual(kody("", ORHAN + "нарахувати підвищення за статтею 39 Закону у розмірі двох мінімальних заробітних плат."), ["mzp"])
        self.assertEqual(kody("", ORHAN + "нарахувати допомогу в розмірі двох мінімальних заробітних плат."), [])

    def test_abstrakt(self):
        self.assertEqual(kody("", ORHAN + "виплатити пенсію з урахуванням усіх передбачених законом доплат."), ["abstrakt"])

    def test_shablon(self):
        self.assertEqual(kody("", ORHAN + "виплатити [ПІБ] пенсію з [дата]."), ["duzhky"])


class Komanda(unittest.TestCase):
    def test_kody_vykhodu(self):
        with tempfile.TemporaryDirectory() as t:
            def f(n, s):
                p = os.path.join(t, n)
                with open(p, "w", encoding="utf-8") as h:
                    h.write(s)
                return p
            dobre = f("a.txt", "ВСТАНОВИВ: … ВИРІШИВ: У задоволенні позову відмовити.")
            pohano = f("b.txt", "ВСТАНОВИВ: … ВИРІШИВ: Позов задовольнити. У решті вимог відмовити.")
            bez = f("v.txt", "Лише опис обставин.")
            self.assertEqual(zapusk("proiekt", "--fail", dobre)[0], 0)
            self.assertEqual(zapusk("proiekt", "--fail", pohano, dobre)[0], 1)
            self.assertEqual(zapusk("proiekt", "--fail", pohano, bez)[0], 2)
            self.assertEqual(zapusk("proiekt", "--fail", os.path.join(t, "nemaie.txt"))[0], 2)
            tsv = f("v.tsv", "doc_id\tcause_num\tadjudication_date\n1\t000/1/26\t2026-01-01\n2\t000/2/26\t2026-01-01\n")
            os.rename(pohano, os.path.join(t, "1.txt"))
            kod, o = zapusk("vybirka", "--in", tsv, "--dir", t, "--out", os.path.join(t, "o"))
            self.assertEqual(kod, 0)
            self.assertIn("Рішень: 1; з позначками: 1, зокрема ✗: 1; немає тексту: 1", o)
            with open(os.path.join(t, "o.tsv"), encoding="utf-8") as h:
                self.assertEqual(h.read().splitlines()[1].split("\t")[:5], ["1", "000/1/26", "2026-01-01", "✗", "obsiah"])
            f("x.tsv", "doc_id\n../a\n")
            self.assertEqual(zapusk("vybirka", "--in", os.path.join(t, "x.tsv"), "--dir", t)[0], 2)


if __name__ == "__main__":
    unittest.main()
