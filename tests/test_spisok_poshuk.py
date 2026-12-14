"""Офлайн-тести spisok_poshuk.py на штучному архіві (без мережі й без клону spisok-sprav-arkhiv).

Автор: В'ячеслав Плескач. З 14.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
Перевіряється: пропуск контрольних знімків, зведення «поява — зміни — зникнення», повторна поява, фільтри
--case (ключ без пробілів і суфікса), --storona (усі слова), --from/--to, --peretyny і --vikno.
"""
import contextlib
import csv
import io
import lzma
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import spisok_poshuk  # noqa: E402

KOL = ["snapshot_date", "change"] + spisok_poshuk.POLIA
SUD = "Дарницький районний суд міста Києва"


def ryadok(den, zmina, data, sprava, uchasnyky="", sud=SUD):
    return [den, zmina, data, "Головуючий суддя: Монін І.В.", sprava, sud, "", uchasnyky, "Крадіжка"]


def zapysaty(teka, imia, rows):
    shliakh = os.path.join(teka, "data", imia[:4], imia[5:7], imia)
    os.makedirs(os.path.dirname(shliakh), exist_ok=True)
    with lzma.open(shliakh, "wt", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(KOL)
        w.writerows(rows)


class SpisokPoshuk(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        zapysaty(t, "2026-10-31_baseline.tsv.xz", [
            ryadok("2026-10-31", "вихідний_знімок", "21.10.2026 10:30", "753/304/25", "Обвинувачений: Іваненко Петро"),
            ryadok("2026-10-31", "вихідний_знімок", "09.11.2026 09:00", "753/304/25", "Обвинувачений: Іваненко Петро"),
            ryadok("2026-10-31", "вихідний_знімок", "10.11.2026 09:00", "753/999/26", "Позивач: Петренко Іван"),
        ])
        zapysaty(t, "2026-11-01_checkpoint.tsv.xz", [   # похідний знімок — має бути пропущений
            ryadok("2026-11-01", "знімок", "21.10.2026 10:30", "753/304/25", "Обвинувачений: Іваненко Петро"),
        ])
        zapysaty(t, "2026-11-16.tsv.xz", [
            ryadok("2026-11-16", "зникле", "21.10.2026 10:30", "753/304/25", "Обвинувачений: Іваненко Петро"),
            ryadok("2026-11-16", "змінене", "09.11.2026 09:00", "753/304/25", "Обвинувачений: Іваненко Петро, захисник: Х"),
            ryadok("2026-11-16", "змінене_було", "09.11.2026 09:00", "753/304/25", "Обвинувачений: Іваненко Петро"),
            ryadok("2026-11-16", "нове", "10.12.2026 09:00", "753/304/25-к", "Обвинувачений: Іваненко Петро"),
        ])
        zapysaty(t, "2026-12-01.tsv.xz", [
            ryadok("2026-12-01", "нове", "21.10.2026 10:30", "753/304/25", "Обвинувачений: Іваненко Петро"),
        ])

    def tearDown(self):
        self.tmp.cleanup()

    def zapusk(self, *args):
        out = os.path.join(self.tmp.name, "rez.tsv")
        with mock.patch.object(sys, "argv", ["spisok_poshuk.py", "--repo", self.tmp.name, "--out", out, *args]), \
                contextlib.redirect_stdout(io.StringIO()):
            spisok_poshuk.main()
        with open(out, encoding="utf-8") as fh:
            return list(csv.DictReader(fh, delimiter="\t"))

    def test_fajly_bez_kontrolnykh(self):
        imena = [os.path.basename(f) for f in spisok_poshuk.fajly(self.tmp.name)]
        self.assertEqual(imena, ["2026-10-31_baseline.tsv.xz", "2026-11-16.tsv.xz", "2026-12-01.tsv.xz"])

    def test_zvedennia_spravy(self):
        rows = self.zapusk("--case", "753/304/ 25-К")
        self.assertEqual([r["date"] for r in rows], ["21.10.2026 10:30", "09.11.2026 09:00", "10.12.2026 09:00"])
        z = {r["date"]: r for r in rows}
        self.assertEqual(z["21.10.2026 10:30"]["poiava"], "2026-12-01")      # зникло 16.11, з'явилося знову 01.12
        self.assertEqual(z["21.10.2026 10:30"]["povernen"], "1")
        self.assertEqual(z["21.10.2026 10:30"]["znyklo"], "")
        self.assertEqual(z["09.11.2026 09:00"]["zmin"], "1")
        self.assertIn("захисник", z["09.11.2026 09:00"]["case_involved"])
        self.assertEqual(z["10.12.2026 09:00"]["case"], "753/304/25-к")      # суфікс не заважає ключу

    def test_storona_vsi_slova(self):
        self.assertEqual({r["case"] for r in self.zapusk("--storona", "іваненко петро")}, {"753/304/25", "753/304/25-к"})
        self.assertEqual(self.zapusk("--storona", "Іваненко Іван"), [])

    def test_peretyny(self):
        zapysaty(self.tmp.name, "2026-12-02.tsv.xz", [
            ryadok("2026-12-02", "нове", "09.11.2026 09:00", "753/555/26", "Позивач: Коваль Ольга"),
            ryadok("2026-12-02", "нове", "09.11.2026 09:20", "753/556/26", "Позивач: Коваль Ольга"),
            ryadok("2026-12-02", "нове", "09.11.2026 09:00", "753/557/26", "Позивач: Сидоренко Ганна",
                   sud="Інший районний суд"),
        ])
        z = {r["case"]: r for r in self.zapusk("--case", "753/304/25", "--peretyny")}
        self.assertEqual(z["753/304/25"]["peretyny"].split("; ")[0], "753/555/26 (09:00)")   # той самий час
        self.assertNotIn("753/556/26", z["753/304/25"]["peretyny"])                         # 20 хв — поза типовим вікном
        self.assertNotIn("753/557/26", z["753/304/25"]["peretyny"])                         # інший суд
        rows = self.zapusk("--case", "753/304/25", "--from", "09.11.2026", "--to", "09.11.2026", "--peretyny", "--vikno", "30")
        self.assertEqual(rows[0]["peretyny"], "753/555/26 (09:00); 753/556/26 (09:20)")
        self.assertEqual(rows[0]["peretyny_bez_spilnykh"], "2")

    def test_peretyny_spilni_uchasnyky(self):
        zapysaty(self.tmp.name, "2026-12-02.tsv.xz", [
            ryadok("2026-12-02", "нове", "09.11.2026 09:00", "753/555/26",
                   "Обвинувачений: Іваненко Петро, прокурор: Дарницька окружна прокуратура"),
            ryadok("2026-12-02", "нове", "09.11.2026 09:00", "753/558/26",
                   "Позивач: Коваль Ольга, прокурор: Дарницька окружна прокуратура"),
        ])
        z = {r["date"]: r for r in self.zapusk("--case", "753/304/25", "--peretyny")}["09.11.2026 09:00"]
        self.assertEqual(z["peretyny"],
                         "753/555/26 (09:00; спільні учасники: Іваненко Петро); 753/558/26 (09:00)")  # прокуратура не рахується
        self.assertEqual(z["peretyny_bez_spilnykh"], "1")

    def test_dati(self):
        rows = self.zapusk("--court", "дарницький", "--from", "01.11.2026", "--to", "2026-11-30")
        self.assertEqual(sorted(r["date"] for r in rows), ["09.11.2026 09:00", "10.11.2026 09:00"])


if __name__ == "__main__":
    unittest.main()
