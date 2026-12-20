"""Аудит Judex, раунд 5 (20.12.2026), § 3.3 висновку раунду 4: відкриття й пізніше відхилення того самого пункту.

Автор: В'ячеслав Плескач. Синтетичні знеособлені речення; ua_dodatky.py (витяг) → ua_dysc.py (поля сайту).
"""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ua_dodatky as UD  # noqa: E402
import ua_dysc as U      # noqa: E402

Z = " частини першої статті 106 Закону України «Про судоустрій і статус суддів»."
VIDKR = "Палата відкрила дисциплінарну справу за ознаками дисциплінарного проступку, передбаченого пунктом 3" + Z
VIDKH = "Дослідивши матеріали, Палата не встановила ознак дисциплінарного проступку, передбаченого пунктом 3" + Z
VIDMOVA = "Палата відмовила у відкритті дисциплінарної справи за ознаками проступку, передбаченого пунктом 4" + Z
NEVYZN = "Палата не встановила ознак дисциплінарного проступку, передбаченого пунктом 4" + Z


class DviStadii(unittest.TestCase):
    def test_vidkryttia_i_vidkhylennia_obydva_poriadky(self):
        for t in (VIDKR + " " + VIDKH, VIDKH + " " + VIDKR):
            with self.subTest(t=t[:30]):
                st = UD.kvalifikatsiia_stadii_povna(t)
                self.assertEqual(st["vidkryttia"], ["п. 3"])
                self.assertEqual(st["vidkhyleno"], ["п. 3"])
                self.assertEqual(st["zgadano"], [])           # речення про відкриття не дублюється як згадка
                self.assertEqual(st["etap"], {"п. 3": "після розгляду"})

    def test_lyshe_vidkryttia_i_lyshe_vidkhylennia_bez_zmin(self):
        self.assertEqual(UD.kvalifikatsiia_stadii(VIDKR), {"vidkryttia": ["п. 3"], "zgadano": [], "vidkhyleno": []})
        self.assertEqual(UD.kvalifikatsiia_stadii(VIDKH), {"vidkryttia": [], "zgadano": [], "vidkhyleno": ["п. 3"]})

    def test_vidmova_u_vidkrytti_okremo_vid_vidsutnosti_oznak(self):
        st = UD.kvalifikatsiia_stadii_povna(VIDKR + " " + VIDMOVA + " " + VIDKH)
        self.assertEqual(st["etap"], {"п. 3": "після розгляду", "п. 4": "відмова у відкритті"})

    def test_nevyznachena_stadiia(self):
        st = UD.kvalifikatsiia_stadii_povna(NEVYZN)      # справу за текстом не відкривали, розгляду не названо
        self.assertEqual(st["etap"], {"п. 4": "невизначено"})

    def test_vidkryttia_z_vidmovoiu_v_odnomu_rechenni(self):
        t = ("Палата відкрила дисциплінарну справу за ознаками проступку, передбаченого пунктом 1" + Z[:-1]
             + ", та відмовила у відкритті дисциплінарної справи щодо пункту 4" + Z)
        st = UD.kvalifikatsiia_stadii_povna(t)
        self.assertEqual(st["vidkryttia"], ["п. 1"])
        self.assertNotIn("п. 1", st["vidkhyleno"])        # пункт відкриття з того самого речення — не заперечення

    def test_kilka_suddiv(self):
        t = ("Палата відкрила дисциплінарну справу стосовно судді 1 і судді 2 за ознаками проступку, передбаченого пунктом 3" + Z
             + " Щодо судді 1 Палата, дослідивши матеріали, не встановила ознак проступку, передбаченого пунктом 3" + Z
             + " Палата встановила, що суддя 2 вчинив дисциплінарний проступок, передбачений пунктом 3" + Z)
        st = UD.kvalifikatsiia_stadii_povna(t)
        self.assertEqual(st["vidkryttia"], ["п. 3"])
        self.assertEqual(st["vidkhyleno"], ["п. 3"])
        self.assertEqual(st["etap"]["п. 3"], "після розгляду")

    def test_pozytsiia_suddi_ne_vysnovok_orhanu(self):
        t = VIDKR + (" Суддя у поясненнях вважає, що в її діях відсутній склад дисциплінарного проступку, передбаченого пунктом 3" + Z)
        st = UD.kvalifikatsiia_stadii_povna(t)
        self.assertEqual((st["vidkryttia"], st["vidkhyleno"]), (["п. 3"], []))
        t = VIDKR + (" Скаржник стверджує, що суддя не вчинив проступку, передбаченого пунктом 4" + Z)
        st = UD.kvalifikatsiia_stadii_povna(t)
        self.assertEqual(st["vidkhyleno"], [])            # чужа позиція — не висновок органу (KV_CHUZH чи KV_POZYTSIIA)

    def test_okhopliuietsia_inshym_punktom(self):
        t = ("Палата відкрила дисциплінарну справу за ознаками проступків, передбачених підпунктом «а» пункту 1 та пунктом 4" + Z
             + " Водночас Палата не вбачає підстав для кваліфікації дій судді за підпунктом «а» пункту 1 частини першої статті 106 "
             "Закону України «Про судоустрій і статус суддів», оскільки допущені порушення охоплюються пунктом 4 частини першої "
             "статті 106 Закону України «Про судоустрій і статус суддів».")
        st = UD.kvalifikatsiia_stadii_povna(t)
        self.assertEqual(st["vidkhyleno"], ["п. 1 «а»"])


class PoliaSaitu(unittest.TestCase):
    def test_kvnr_kvnv_kvnn(self):
        r = {}
        U.kvaliv(r, {"kvs": UD.kvalifikatsiia_stadii_povna(VIDKR + " " + VIDMOVA + " " + VIDKH)})
        self.assertEqual(r["kv"], ["п. 3 ч. 1 ст. 106"])
        self.assertEqual(r["kvnr"], ["п. 3 ч. 1 ст. 106"])
        self.assertEqual(r["kvnv"], ["п. 4 ч. 1 ст. 106"])
        self.assertNotIn("kvnn", r); self.assertNotIn("kvn", r)
        r = {}
        U.kvaliv(r, {"kvs": UD.kvalifikatsiia_stadii_povna(NEVYZN)})
        self.assertEqual(r["kvnn"], ["п. 4 ч. 1 ст. 106"])


class OsobyImena(unittest.TestCase):
    """Синтетичні ПІБ: подвійне ім'я через дефіс і по батькові «-славн…» (раунд 5, покриття діагностики осіб)."""

    def test_formy_imeni(self):
        for pib in ("Тестенко Анна-Марія Петрівна", "Тестенко Ольга Ярославна", "Тестенко Ольгу Ярославну"):
            with self.subTest(pib=pib):
                t = ("ВИРІШИЛА: відмовити у притягненні до дисциплінарної відповідальності судді Тестового районного суду "
                     f"{pib}. Рішення може бути оскаржено.")
                self.assertEqual(len(UD.rezultaty_osib(t)), 1)


if __name__ == "__main__":
    unittest.main()
