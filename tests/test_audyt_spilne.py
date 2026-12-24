"""Офлайн-тести audyt_spilne.py: секрети й адреси в пакеті, заміна noreply-адреси, суми, архів і виявлення підміни.

Автор: В'ячеслав Плескач. З 20.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
"""
import os
import pathlib
import sys
import tempfile
import unittest
import zipfile

KORIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, KORIN)
import audyt_spilne as A  # noqa: E402
import judex_audyt as J  # noqa: E402
import skily_audyt as S  # noqa: E402

# зразки секретів і сторонньої адреси збираються під час запуску — у тексті файла їх немає (аудит ЄДРСР № 46: файл
# входить у пакет аудиту, а перевірка секретів пакета зупиняє збирання на будь-якому збігу)
ADRESA_ZRAZOK = "someone" + "@" + "example.org"


def paket(d):
    P = pathlib.Path(d) / "pak"
    (P / "a").mkdir(parents=True)
    (P / "a" / "kod.py").write_text('git config user.email "' + A.VLASNYK_NOREPLY + '"\n', encoding="utf-8")
    (P / "a" / "info.md").write_text("пишіть на " + ADRESA_ZRAZOK + "\n", encoding="utf-8")
    (P / "dani.gz").write_bytes(b"ghp_" + b"a" * 36)
    return P


class TestZnaity(unittest.TestCase):
    def test_bez_zaminy(self):
        with tempfile.TemporaryDirectory() as d:
            P = paket(d)
            sekrety, adresy = A.znaity(P)
            self.assertEqual(sekrety, [])  # .gz пропускається
            self.assertEqual(adresy, {"a/info.md: " + ADRESA_ZRAZOK})
            self.assertIn(A.VLASNYK_NOREPLY, (P / "a" / "kod.py").read_text(encoding="utf-8"))

    def test_zamina_i_rozshyrennia(self):
        with tempfile.TemporaryDirectory() as d:
            P = paket(d)
            (P / "a" / "tok.txt").write_text("ghp_" + "b" * 36, encoding="utf-8")
            sekrety, _ = A.znaity(P, zaminyty_noreply=True, rozshyrennia={".py", ".txt"}, propustyty=())
            self.assertEqual(len(sekrety), 1)
            self.assertTrue(sekrety[0].startswith("a/tok.txt: ghp_"))
            t = (P / "a" / "kod.py").read_text(encoding="utf-8")
            self.assertNotIn(A.VLASNYK_NOREPLY, t)
            self.assertIn(A.POZNACHKA_ADRESY, t)


class TestArkhiv(unittest.TestCase):
    def test_sumy_i_arkhiv(self):
        with tempfile.TemporaryDirectory() as d:
            P = paket(d)
            riadky = A.sumy(P)
            self.assertEqual(len(riadky), 3)
            self.assertTrue((P / "SHA256SUMS.txt").is_file())
            z = pathlib.Path(d) / "pak.zip"
            self.assertIsNone(A.arkhiv(P, z, "Pak", riadky))
            with zipfile.ZipFile(z) as zz:
                self.assertIn("Pak/a/kod.py", zz.namelist())
            # підміна суми — помилка
            zle = [riadky[0].replace(riadky[0][:4], "0000", 1)] + riadky[1:]
            self.assertIn("контрольна сума", A.arkhiv(P, pathlib.Path(d) / "pak2.zip", "Pak", zle))


class TestSpilneVSkryptakh(unittest.TestCase):
    def test_ti_sami_obiekty(self):
        # обидва скрипти беруть правила зі спільного модуля, а не з власних копій
        self.assertIs(J.SEKRETY, A.SEKRETY)
        self.assertIs(S.SEKRETY, A.SEKRETY)
        self.assertIs(J.ADRESA, A.ADRESA)
        self.assertEqual(J.VLASNYK_NOREPLY, S.VLASNYK_NOREPLY)


if __name__ == "__main__":
    unittest.main()


class TestZneosobyty(unittest.TestCase):
    """Аудит ЄДРСР, раунд 1, № 28: учасники справ і дати народження не потрапляють у пакет."""

    def test_tsv_log_json(self):
        with tempfile.TemporaryDirectory() as d:
            T = pathlib.Path(d)
            (T / "K7_protokoly.tsv").write_text("case_number\tuchasnyky\tjudge\n757/1/24\tІваненко Петро Іванович, 01.02.1980 р.н.\tВигадько С.В.\n"
                                                "757/2/24\t\tВигадько С.В.\n", encoding="utf-8")
            (T / "K8_stan.log").write_text("Справа 757/1/24\nУчасники (останній запис): Петренко О.О., дата народження 03.04.1975\n"
                                           "Стадія: Призначено до судового розгляду\n", encoding="utf-8")
            (T / "K7.pidsumok.json").write_text('{"riadky": [{"participants": "Сидоренко"}], "n": 1}', encoding="utf-8")
            (T / "reiestr.xlsx").write_bytes(b"PK\x03\x04")
            zminy, dviikovi = A.zneosobyty(T)
            vse = "".join(f.read_text(encoding="utf-8") for f in T.iterdir() if f.suffix != ".xlsx")
            for imia in ("Іваненко", "Петренко", "Сидоренко", "1980", "1975"):
                self.assertNotIn(imia, vse, imia)
            self.assertIn("Вигадько С.В.", vse)                      # судді лишаються
            self.assertIn("Стадія: Призначено", vse)
            self.assertEqual({f for f, _ in zminy}, {"K7_protokoly.tsv", "K8_stan.log", "K7.pidsumok.json"})
            self.assertEqual(dviikovi, ["reiestr.xlsx"])
            # TSV лишився читабельним: та сама кількість колонок
            riadky = (T / "K7_protokoly.tsv").read_text(encoding="utf-8").splitlines()
            self.assertEqual({len(r.split("\t")) for r in riadky}, {3})

    def test_bez_personalnykh_danykh_bez_zmin(self):
        with tempfile.TemporaryDirectory() as d:
            T = pathlib.Path(d)
            (T / "K1.tsv").write_text("doc_id\tjudge\n1\tВигадько С.В.\n", encoding="utf-8")
            zminy, _ = A.zneosobyty(T)
            self.assertEqual(zminy, [])
            self.assertEqual((T / "K1.tsv").read_text(encoding="utf-8"), "doc_id\tjudge\n1\tВигадько С.В.\n")
