"""Аудит ЄДРСР, рецензія R4 (21.12.2026) — доопрацювання Claude понад комплект аудитора.

Автор: В'ячеслав Плескач.

№ 45 (залишок, protokoly_poshuk.py 2.5.0): наскрізний запуск main з --storona і --uchasnyk на синтетичному покажчику —
попередження потрапляє в <out>.pidsumok.json через MEZHI, а номери сумнівних протоколів — у блок sumnivni
(doc_dbid, doc_id, case_number, позначка). Тест аудитора Warnings.test_protocol_summary (tests/test_r4_delivery.py)
перевіряє лише dodaty_zbig і MEZHI окремо, без main і без номерів. На 2.4.1 тести не проходять (блоку sumnivni немає).

№ 50–52 (ukhvaly_stan_sprav.py 1.6.0), перевірка на реальних протоколах Печерського районного суду: після звіреної передачі
справу далі перерозподіляли через самовідводи інших суддів — пізніші протоколи не звірити з актом цього судді, і стан
лишався «не встановлено». Тепер перший після акта звірений протокол підтверджує передачу, якщо пізніші справу не
повертають цьому судді (чи особі з неповними ініціалами), а раніших незвірених протоколів немає. На патчі аудитора
(без доопрацювання) test_piznishi_rozpodily_inshym не проходить; решта — контроль, що доопрацювання не послабило умов.
"""
import json
import os
import unittest

import test_audyt_edrsr_raund2 as R2
import test_audyt_edrsr_raund8 as R8


@unittest.skipIf(R2.duckdb is None, "немає duckdb")
class Sumnivni45(R2.Audyt08Uchasnyk):
    # тести батьківського класу не повторюються
    test_povnyi_pib_ne_za_prizvyshchem = test_storona_v_odnomu_uchasnyku = test_porozhnii_zapyt = None

    def pidsumok(self):
        with open(os.path.join(self.tmp.name, "rez.tsv.pidsumok.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def test_storona_poperedzhennia_i_nomery(self):
        self.zapusk("--storona", "Коваль Іван")
        j = self.pidsumok()
        self.assertTrue(any("--storona" in u and "storona_zbig" in u for u in j["poperedzhennia"]), j["poperedzhennia"])
        s = j["sumnivni"]["storona_zbig"]
        self.assertEqual((s["kilkist"], s["obrizano"]), (1, False))
        self.assertEqual(s["protokoly"], [{"doc_dbid": "1", "doc_id": "1", "case_number": "757/1/26",
                                           "zbig": "слова в різних учасниках — перевірити"}])
        self.assertNotIn("uchasnyk_zbig", j["sumnivni"])

    def test_uchasnyk_nomery(self):
        self.zapusk("--court", "2606", "--judge", "Коваль Іван Петрович", "--uchasnyk")
        j = self.pidsumok()
        self.assertEqual([p["case_number"] for p in j["sumnivni"]["uchasnyk_zbig"]["protokoly"]], ["757/4/26"])

    def test_bez_sumnivnykh(self):
        self.zapusk("--court", "2606")
        self.assertEqual(self.pidsumok()["sumnivni"], {})


@unittest.skipIf(R8.pd is None, "немає pandas")
class PeredachaPislyaZvirky50(R8.Raund8_33PeredachaNaZvirku):
    test_kod_sudu_bez_nuliv_toi_samyi_sud = test_bez_zvirky_kandydat_i_povtornyi_prohin = None
    test_apeliatsiia_ne_lyshe_zvirka = None

    def riadok(self, den, suddia, zvireno):
        r = list(self.RIADOK)
        r[0] = r[5] = den
        r[6] = suddia
        return r + [zvireno]

    def zapusk(self, *riadky):
        p = os.path.join(self.t, "pr.tsv")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("\t".join(R8.PROT_KOL + ["zvireno_doc_id"]) + "\n")
            for r in riadky:
                fh.write("\t".join(r) + "\n")
        return self.cases(p).stan

    def test_piznishi_rozpodily_inshym(self):
        self.assertEqual(self.zapusk(self.riadok("2025-01-10", "Петренко О. І.", "11"),
                                     self.riadok("2025-01-20", "Сидоренко А. Б.", "")), "передана")

    def test_povernennia_tomu_samomu_suddi(self):
        self.assertEqual(self.zapusk(self.riadok("2025-01-10", "Петренко О. І.", "11"),
                                     self.riadok("2025-01-20", R8.SUDDIA, "")), "не встановлено")

    def test_piznishyi_z_nepovnymy_initsialamy(self):
        self.assertEqual(self.zapusk(self.riadok("2025-01-10", "Петренко О. І.", "11"),
                                     self.riadok("2025-01-20", "Вигадько", "")), "не встановлено")

    def test_ranishyi_nezvirenyi(self):
        self.assertEqual(self.zapusk(self.riadok("2025-01-05", "Сидоренко А. Б.", ""),
                                     self.riadok("2025-01-10", "Петренко О. І.", "11")), "не встановлено")

    def test_lyshe_nezvireni(self):
        self.assertEqual(self.zapusk(self.riadok("2025-01-10", "Петренко О. І.", ""),
                                     self.riadok("2025-01-20", "Сидоренко А. Б.", "")), "не встановлено")


if __name__ == "__main__":
    unittest.main()
