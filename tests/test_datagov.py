"""Офлайн-тести datagov.py (без мережі): номер сторінки ДСА, набір ЄДРСР року, січневий випадок, каталог ДСА.

Автор: В'ячеслав Плескач. З 14.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію)
або python3 -m unittest tests.test_datagov. Мережу замінено підробками: api, _zapyt і перевірки джерел.
"""
import subprocess
import argparse
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import datagov  # noqa: E402

ROK = datetime.now(timezone.utc).astimezone(datagov.KYIV).year


def nabir_edrsr(rik, nomer):
    return {"id": f"id-{rik}", "name": f"ediniy-derzhavniy-reestr-sudovih-rishen-za-{rik}-rik_{nomer}",
            "title": f"Єдиний державний реєстр судових рішень за {rik} рік.", "metadata_modified": "2026-12-13T04:05:18"}


def pidrobka_dsa(kliuch, n, nazva, chastota, sposib):
    return {"kliuch": kliuch, "nazva": nazva, "dzherelo": f"сайт ДСА, oddata/{n}", "id": n, "vidbytok": "x"}


def pidrobka_portal(kliuch, ident, nazva, chastota, khto, filtr=None):
    return {"kliuch": kliuch, "nazva": nazva, "dzherelo": "data.gov.ua", "id": ident, "vidbytok": "x"}


class Vidpovid(io.BytesIO):
    """Відповідь urlopen для підробки _zapyt (контекстний менеджер)."""

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


KATALOG = {"sEcho": 1, "iTotalRecords": 3, "iTotalDisplayRecords": 3, "aaData": [
    ["Новий набір ДСА", "Державна судова адміністрація України", "{s}", "{s}", "http://court.gov.ua/dsa/inshe/oddata/9001/"],
    ["Давній набір ДСА", "Державна судова адміністрація України", "18.10.2016 15:46", "08.12.2026 14:03",
     "http://court.gov.ua/dsa/inshe/oddata/5/"],
    ["Звіт суду", "Господарський суд Миколаївської області", "{s}", "{s}",
     "http://court.gov.ua/sud5016/inshe/reestr_vidkr_dannyh1/71/"],
]}


def katalog_json():
    s = (datetime.now(datagov.KYIV) - timedelta(days=1)).strftime("%d.%m.%Y %H:%M")
    return json.dumps(KATALOG, ensure_ascii=False).replace("{s}", s).encode("utf-8")


class DsaNomer(unittest.TestCase):
    def test_nomer_z_nazvy(self):
        self.assertEqual(datagov.dsa_nomer("ediniy-derzhavniy-reestr-sudovih-rishen-za-2026-rik_7636"), 7636)
        self.assertEqual(datagov.dsa_nomer("protokoli-avtomatizovanogo-rozpodilu-z-13-01-2022-roku_757"), 757)

    def test_bez_nomera(self):
        self.assertIsNone(datagov.dsa_nomer("42eaff6e-45da-4426-b4a1-f30989bfd36f"))
        self.assertIsNone(datagov.dsa_nomer(""))
        self.assertIsNone(datagov.dsa_nomer(None))


class EdrsrNabir(unittest.TestCase):
    def test_za_nazvoiu_i_zaholovkom(self):
        rez = {"results": [{"name": "spysok", "title": "Список справ"}, nabir_edrsr(2026, 7636),
                           {"name": "bez-nomera", "title": "Єдиний державний реєстр судових рішень за 2027 рік."}]}
        with mock.patch.object(datagov, "api", return_value=rez):
            self.assertEqual(datagov.edrsr_nabir(2026)["id"], "id-2026")
            self.assertEqual(datagov.edrsr_nabir(2027)["name"], "bez-nomera")
            self.assertIsNone(datagov.edrsr_nabir(2028))


class OstanniiResurs(unittest.TestCase):
    def test_za_datoiu_a_ne_za_poriadkom(self):
        n = {"resources": [{"name": "a.csv", "last_modified": "2026-12-13T04:00:00"},
                           {"name": "b.csv", "last_modified": "2026-11-01T04:00:00"},
                           {"name": "c.zip", "last_modified": "2026-12-14T04:00:00"}]}
        self.assertEqual(datagov.ostannii_resurs(n)["name"], "c.zip")
        self.assertEqual(datagov.ostannii_resurs(n, r"\.csv$")["name"], "a.csv")
        self.assertIsNone(datagov.ostannii_resurs(n, r"\.pdf$"))


class Stan(unittest.TestCase):
    """stan без мережі: перевірки джерел і розпорядників підроблено."""

    def zapusk(self, edrsr_nabir, katalog=None, poperednii=None):
        teka = tempfile.mkdtemp(prefix="datagov-test-")
        a = argparse.Namespace(poperednii=poperednii or os.path.join(teka, "nemae.json"),
                               zberegty=os.path.join(teka, "stan.json"), md=os.path.join(teka, "stan.md"),
                               json=False, dniv=7)
        katalog = katalog or {"kliuch": "org-dsa-sait", "org": "dsa-sait", "kilkist": 0, "nabory": {}}
        with mock.patch.object(datagov, "DSA", []), mock.patch.object(datagov, "PORTAL", []), \
                mock.patch.object(datagov, "GITHUB", []), mock.patch.object(datagov, "ORG", {}), \
                mock.patch.object(datagov, "edrsr_nabir", edrsr_nabir), \
                mock.patch.object(datagov, "perevir_dsa", pidrobka_dsa), \
                mock.patch.object(datagov, "perevir_portal", pidrobka_portal), \
                mock.patch.object(datagov, "perevir_dsa_katalog", return_value=katalog), \
                mock.patch("sys.stdout", new=io.StringIO()):
            kod = datagov.stan(a)
        with open(a.zberegty, encoding="utf-8") as f:
            r = json.load(f)
        with open(a.md, encoding="utf-8") as f:
            md = f.read()
        return kod, r, md, a.zberegty

    def test_potochnyi_rik(self):
        kod, r, md, _ = self.zapusk(lambda rik: nabir_edrsr(rik, 7636) if rik == ROK else None)
        ryadky = {z["kliuch"]: z for z in r["dzherela"]}
        self.assertEqual(ryadky["dsa-edrsr-rik"]["id"], 7636)
        self.assertIn(f"ЄДРСР за {ROK} рік", ryadky["dsa-edrsr-rik"]["nazva"])
        self.assertEqual(ryadky["edrsr-rik"]["id"], f"id-{ROK}")
        self.assertNotIn("poperedzhennia", ryadky["dsa-edrsr-rik"])
        self.assertEqual(kod, 0)

    def test_sichen_naboru_novoho_roku_shche_nemae(self):
        kod, r, md, _ = self.zapusk(lambda rik: nabir_edrsr(rik, 7636) if rik == ROK - 1 else None)
        ryadky = {z["kliuch"]: z for z in r["dzherela"]}
        self.assertIn(f"ЄДРСР за {ROK - 1} рік", ryadky["dsa-edrsr-rik"]["nazva"])
        self.assertIn(f"за {ROK} рік на порталі ще немає", ryadky["dsa-edrsr-rik"]["poperedzhennia"])
        self.assertIn(f"за {ROK} рік на порталі ще немає", md)
        self.assertEqual(kod, 0, "попередження не має давати код помилки")

    def test_portal_ne_vidpovidaie(self):
        def zbii(rik):
            raise RuntimeError("data.gov.ua: package_search — тайм-аут")
        kod, r, md, _ = self.zapusk(zbii)
        ryadky = {z["kliuch"]: z for z in r["dzherela"]}
        rik = max(datagov.EDRSR_VIDOMI)
        self.assertEqual(ryadky["dsa-edrsr-rik"]["id"], datagov.EDRSR_VIDOMI[rik])
        self.assertIn("набір ЄДРСР року не визначено", ryadky["dsa-edrsr-rik"]["poperedzhennia"])
        self.assertNotIn("edrsr-rik", ryadky)

    def test_naboru_nemae_ni_za_yakyi_rik(self):
        kod, r, md, _ = self.zapusk(lambda rik: None)
        ryadky = {z["kliuch"]: z for z in r["dzherela"]}
        rik = ROK - 1
        if rik in datagov.EDRSR_VIDOMI:  # номер ДСА — із запасного словника
            self.assertEqual(ryadky["dsa-edrsr-rik"]["id"], datagov.EDRSR_VIDOMI[rik])
        else:  # рядок-попередження без даних
            self.assertIn("poperedzhennia", ryadky["dsa-edrsr-rik"])
        self.assertIn("ще немає", md)

    def test_katalog_ne_vidpovidaie(self):
        kod, r, md, _ = self.zapusk(lambda rik: nabir_edrsr(rik, 7636),
                                    katalog={"kliuch": "org-dsa-sait", "pomylka": "каталог ДСА: тайм-аут"})
        self.assertIn("Не перевірено (org-dsa-sait): каталог ДСА: тайм-аут", md)

    def test_novi_nabory_lyshe_dsa(self):
        with mock.patch.object(datagov, "_zapyt", return_value=Vidpovid(katalog_json())), \
                mock.patch.object(datagov.time, "sleep"):
            katalog = datagov.perevir_dsa_katalog()
        self.assertEqual(set(katalog["nabory"]), {"dsa:9001", "dsa:5", "sud:sud5016/inshe/reestr_vidkr_dannyh1/71"})
        # перший запуск: нові — набори ДСА, оприлюднені за --dniv; набір суду не потрапляє
        kod, r, md, shliakh = self.zapusk(lambda rik: nabir_edrsr(rik, 7636), katalog=katalog)
        nove = [x[1] for x in r["nove"]]
        self.assertEqual(nove, ["Новий набір ДСА (сайт ДСА oddata/9001)"])
        # наступний запуск без набору 5 у попередньому стані — він новий; набір суду — ні
        with open(shliakh, encoding="utf-8") as f:
            poperednii = json.load(f)
        for o in poperednii["org"]:
            if o["kliuch"] == "org-dsa-sait":
                del o["nabory"]["dsa:5"]
                del o["nabory"]["sud:sud5016/inshe/reestr_vidkr_dannyh1/71"]
        shliakh_p = shliakh + ".pop"
        with open(shliakh_p, "w", encoding="utf-8") as f:
            json.dump(poperednii, f, ensure_ascii=False)
        kod, r, md, _ = self.zapusk(lambda rik: nabir_edrsr(rik, 7636), katalog=katalog, poperednii=shliakh_p)
        self.assertEqual([x[1] for x in r["nove"]], ["Давній набір ДСА (сайт ДСА oddata/5)"])

    def test_katalog_bez_referer_vidpovidaie_pomylkoiu(self):
        with mock.patch.object(datagov, "_zapyt", return_value=Vidpovid(b"error code: lmlkhg")), \
                mock.patch.object(datagov.time, "sleep"):
            katalog = datagov.perevir_dsa_katalog()
        self.assertIn("pomylka", katalog)

    def test_katalog_zapyt_mae_referer(self):
        with mock.patch.object(datagov, "_zapyt", return_value=Vidpovid(katalog_json())) as z, \
                mock.patch.object(datagov.time, "sleep"):
            datagov.perevir_dsa_katalog()
        zaholovky = z.call_args[0][3]
        self.assertEqual(zaholovky["Referer"], "https://dsa.court.gov.ua/dsa/inshe/oddata/")
        self.assertEqual(z.call_args[0][1], "POST")


class TestResevnaKopiia(unittest.TestCase):
    def test_sdi_backup_u_pereliku(self):
        z = [g for g in datagov.GITHUB if g[0] == "gh-sdi-backup"]
        self.assertEqual(len(z), 1)
        self.assertEqual(z[0][2], "viacheslavpleskach-cpu/sdi-backup")
        self.assertEqual(z[0][3], 8)  # щотижневе завдання + запас
        self.assertEqual(z[0][4], "json:MANIFEST.json:data")


class TestZvitNas(unittest.TestCase):
    def test_nas_u_pereliku(self):
        z = [g for g in datagov.GITHUB if g[0] == "nas-zvit"]
        self.assertEqual(len(z), 1)
        self.assertEqual(z[0][2], "viacheslavpleskach-cpu/sdi-backup")
        self.assertEqual(z[0][3], 2)
        self.assertEqual(z[0][4], "nas:nas/stan.json")

    def test_problemy_u_zviti(self):
        r = {"perevireno": "2026-12-21T09:42:00+00:00", "versiia": datagov.VERSIIA, "poperednii": None, "nove": [], "onovleno": [],
             "org": [], "dzherela": [{"kliuch": "nas-zvit", "nazva": "NAS", "dzherelo": "GitHub", "id": "x", "dani_na": "2026-12-21T03:20:00+00:00",
                                      "resurs": "звіт NAS", "zmina": "оновлено", "problemy": ["дзеркало: помилок 1 (o/b)"]}]}
        self.assertIn("NAS повідомляє: дзеркало: помилок 1", datagov.zvit_md(r, 7))


class TestArkhivSpysku(unittest.TestCase):
    """1.5.0 (№ 360): свіжість архіву списку справ — за data/log.csv, а не за останнім комітом."""

    def perevir(self, dni_tomu, nepovni=None):
        teper = datagov.datetime.now(datagov.KYIV)
        den = lambda n: (teper - datagov.timedelta(days=n)).strftime("%Y-%m-%d")
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(os.path.join(t, "data"))
            with open(os.path.join(t, "data", "log.csv"), "w", encoding="utf-8") as f:
                f.write("snapshot_date,rows_today\n" + "".join(f"{den(n)},5\n" for n in (dni_tomu + 1, dni_tomu)))
            if nepovni is not None:
                with open(os.path.join(t, "data", "nepovni_dni.csv"), "w", encoding="utf-8") as f:
                    f.write("den,vyd,prychyna\n" + "".join(f"{den(n)},{v},{p}\n" for n, v, p in nepovni))
            for k in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "зміна скрипта"]):
                subprocess.run(["git", *k], cwd=t, check=True)        # коміт — щойно, як 19.12.2026
            dzh = [g for g in datagov.GITHUB if g[0] == "gh-spisok-arkhiv"][0]
            with mock.patch.object(datagov, "_git_repo", return_value=t):
                z = datagov.perevir_github(*dzh, None)
        self.assertNotIn("pomylka", z)
        z["zastarilo_dniv"] = datagov._zastarilo(z, datagov.datetime.now(datagov.timezone.utc))
        return z

    def test_svizhyi_komit_ne_khovaie_davnikh_danykh(self):
        self.assertIsNotNone(self.perevir(3)["zastarilo_dniv"])
        self.assertIsNone(self.perevir(1)["zastarilo_dniv"])

    def test_dni_bez_zmin(self):
        z = self.perevir(0, [(2, "propushcheno", "ДСА 502"), (3, "bez_onovlennia", "збіг"), (4, "imovirno_nepovnyi", "75 судів"),
                             (20, "propushcheno", "давно")])
        self.assertEqual(len(z["problemy"]), 2)
        self.assertIn("75 судів", z["problemy"][0] + z["problemy"][1])
        self.assertNotIn("problemy", self.perevir(0))                 # файла ще немає — не помилка
        z.update(zmina="оновлено")
        r = {"perevireno": "2026-12-21T09:42:00+00:00", "versiia": datagov.VERSIIA, "poperednii": None, "nove": [],
             "onovleno": [], "org": [], "dzherela": [z]}
        md = datagov.zvit_md(r, 7)
        self.assertIn("ДСА 502", md)
        self.assertNotIn("NAS повідомляє", md)

    # справжній рядок nepovni_dni.csv за 26.12.2026: у 1.5.0 обривався на «Івано-Фран»
    LUTSK, TERNOPIL, FRANKIVSK = ("Луцький міськрайонний суд Волинської області",
                                  "Тернопільський міськрайонний суд Тернопільської області",
                                  "Івано-Франківський міський суд Івано-Франківської області")
    TYKHI = f"імовірно неповне вивантаження: у 85 з 386 активних судів змін майже немає ({LUTSK}; {TERNOPIL}; {FRANKIVSK}…)"

    def test_perelik_sudiv_po_mezhi_nazvy(self):
        [p] = self.perevir(0, [(2, "imovirno_nepovnyi", self.TYKHI)])["problemy"]
        self.assertLessEqual(len(p), 200)
        self.assertTrue(p.endswith(f"({self.LUTSK}; {self.TERNOPIL}… і ще 83)"), p)

    def test_tekst_pislia_pereliku_ne_hubytsia(self):
        p = datagov._skorotyty_sudy(f"2026-12-26: {self.TYKHI}; визначено 27.12.2026")
        self.assertLessEqual(len(p), 200)
        self.assertTrue(p.endswith(f"({self.LUTSK}… і ще 84); визначено 27.12.2026"), p)

    def test_vypaly_sudy(self):
        t = f"2026-12-26: із файла повністю випали 7 судів: {self.LUTSK}, {self.TERNOPIL}, {self.FRANKIVSK}… (сайт ДСА)"
        self.assertTrue(datagov._skorotyty_sudy(t).endswith(f": {self.LUTSK}, {self.TERNOPIL}… і ще 5 (сайт ДСА)"))

    def test_korotkyi_tekst_i_tekst_bez_pereliku(self):
        korotkyi = "2026-12-26: у 3 з 9 активних судів змін майже немає (А; Б; В…)"
        self.assertEqual(datagov._skorotyty_sudy(korotkyi), korotkyi)
        self.assertEqual(datagov._skorotyty_sudy("х" * 250), "х" * 200)
        self.assertEqual(datagov._skorotyty_sudy(f"у 3 з 9 активних судів ({'А' * 250}…)")[:24], "у 3 з 9 активних судів (")

    def test_zvit_ne_rozryvaie_zapysiv(self):
        z = self.perevir(0, [(2, "imovirno_nepovnyi", self.TYKHI), (3, "imovirno_nepovnyi", self.TYKHI),
                             (4, "propushcheno", "сайт ДСА відповідав 502")])
        z.update(zmina="оновлено")
        md = datagov.zvit_md({"perevireno": "2026-12-28T09:42:00+00:00", "versiia": datagov.VERSIIA, "poperednii": None,
                              "nove": [], "onovleno": [], "org": [], "dzherela": [z]}, 7)
        self.assertIn(z["problemy"][0] + "… і ще 2", md)
        self.assertEqual(datagov._tsili_zapysy(["а", "б"]), "а; б")


if __name__ == "__main__":
    unittest.main()



class TestKontrol140(unittest.TestCase):
    """1.4.0 (аудит ЄДРСР № 24): охоплення контролю — у полі kontrol, а з --suvoro — і в коді виходу. Підроблені
    джерела Stan не мають дати даних (dani_na) — це і є неповний контроль «дата невідома»."""

    def test_kontrol_i_suvoro(self):
        st = Stan()
        nabir = lambda rik: nabir_edrsr(rik, 7636) if rik == ROK else None
        kod, r, md, _ = st.zapusk(nabir)
        self.assertEqual(kod, 0)                                   # без --suvoro — як раніше
        self.assertFalse(r["kontrol"]["povnyi"])
        self.assertEqual(sorted(r["kontrol"]["data_nevidoma"]), ["dsa-edrsr-rik", "edrsr-rik"])
        orig = argparse.Namespace
        with mock.patch.object(argparse, "Namespace", lambda **k: orig(suvoro=True, **k)), \
                mock.patch("sys.stderr", new=io.StringIO()) as err:
            kod2, r2, md2, _ = st.zapusk(nabir)
        self.assertEqual(kod2, 1)
        self.assertIn("НЕПОВНИЙ КОНТРОЛЬ", err.getvalue())
