"""Аудит ЄДРСР, № 74–82 (22.12.2026): самоперевірка на повних зрізах трьох нових суддів. Тексти, номери й особи — вигадані.

Автор: В'ячеслав Плескач.

№ 74 — акти після закриття, залишення без розгляду, передачі, повернення; № 75 — форма «Постанова» з процесуальним змістом;
№ 76 — «передати для розгляду доПрикладного суду», відмова у видачі судового наказу, «прийняти до розгляду справу»;
№ 79 — спільний doc_dbid різних судів; № 80 — слова про апеляційне оскарження; № 81, 82 — дата розподілу й ухвала про відкриття в stroky_porivniannia.py;
№ 77 — вилучені з доступу документи; № 78 — подання й клопотання у провадженнях «1-в», «1-о», «2-з».
"""
import contextlib
import csv
import importlib
import io
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_audyt_edrsr_raund11 as r11  # noqa: E402
import test_audyt_edrsr_raund3b as R3b  # noqa: E402

try:
    import pandas as pd
except ImportError:
    pd = None
try:
    import duckdb
except ImportError:
    duckdb = None

SUDDIA = "Вигаданий О. О."
BORH = "про стягнення з ОСОБА_1 заборгованості за спожиту електричну енергію"


@unittest.skipIf(pd is None, "немає pandas")
class Vyd(unittest.TestCase):
    def setUp(self):
        import stroky_porivniannia as S
        import ukhvaly_stan_sprav as U
        self.U, self.S = U, S

    def v(self, x, forma="Ухвала", nomer=""):
        return self.U.vyd_akta(forma, r11.akt(x), nomer)[:2]

    def perevirka(self, pary, **kw):
        for x, ochik in pary:
            with self.subTest(x):
                self.assertEqual(self.v(x, **kw), ochik)

    def test_75_postanova_protsesualna(self):
        for x in ("Відкласти судовий розгляд кримінальної справи № 1/115/1/2025 по обвинуваченню ОСОБА_1 на 10 годину 16 січня 2025 року.",
                  "Провести судове засідання за допомогою відеоконференції. Зобов'язати уповноваженого представника Прикладного суду "
                  "забезпечити участь підсудної ОСОБА_1 .",
                  "Судовий розгляд відкласти на 16.01.2025. ОСОБА_1 доставити в судове засідання приводом.",
                  "Застосувати до ОСОБА_1 , ІНФОРМАЦІЯ_1 , примусовий привід у судове засідання на 16.01.2025.",
                  "Піддати приводу ОСОБА_1 до Прикладного районного суду на 16.01.2025.",
                  "Виправити описку, допущену у постанові від 07.01.2025 про визнання ОСОБА_1 винним.",
                  "Розстрочити ОСОБА_1 виконання постанови від 04.01.2025 про накладення стягнення у вигляді штрафу на 12 місяців.",
                  "Справи № 115/1/25 та № 115/2/25 про притягнення ОСОБА_1 до адміністративної відповідальності об'єднати в одне провадження.",
                  "1. Припинити процедуру розпорядження майном ТОВ «Вигадане». 2. Визнати ТОВ «Вигадане» банкрутом. 3. Відкрити "
                  "ліквідаційну процедуру. 4. Накласти арешт на майно банкрута."):
            with self.subTest(x):
                vyd, inshyi = self.v(x, "Постанова")
                self.assertNotEqual(vyd, "DECISION")
                self.assertEqual(inshyi, "DECISION")

    def test_75_postanova_po_suti(self):
        self.perevirka([(x, ("DECISION", "")) for x in (
            "ОСОБА_1 визнати винною у вчиненні правопорушення, передбаченого ст. 124 КУпАП.",
            "Накласти на ОСОБА_1 , " + "директора товариства з довгою назвою, " * 12 + "адміністративне стягнення у виді штрафу.",
            "ОСОБА_1 піддати адміністративному стягненню за ст. 124 КУпАП у вигляді штрафу.",
            "Провадження у справі про адміністративне правопорушення щодо ОСОБА_1 закрити.",
            "Звільнити ОСОБА_1 від адміністративної відповідальності, обмежившись усним зауваженням.",
            "Застосувати до неповнолітнього ОСОБА_1 захід впливу у виді попередження.",
            "Матеріали про адміністративне правопорушення щодо ОСОБА_1 повернути для дооформлення.",
            "Апеляційну скаргу ОСОБА_1 залишити без задоволення.",
            "Адміністративний позов ОСОБА_1 задовольнити частково.")], forma="Постанова")

    def test_76_peredacha_bez_probilu(self):
        self.perevirka([(f"Цивільну справу за позовом {r11.STORONY} передати для розгляду доПрикладного районного суду м. Києва.", ("TRANSFER", "")),
                        (f"Цивільну справу за позовом {r11.STORONY} передати для розгляду до Прикладного районного суду м. Києва.", ("TRANSFER", ""))])

    def test_76_vidmova_u_vydachi_nakazu(self):
        self.perevirka([(x, ("REFUSE_OPEN", "")) for x in (
            f"Відмовити у видачі судового наказу за заявою ТОВ «Вигадане» про видачу судового наказу {BORH}.",
            f"Відмовити ТОВ «Вигадане» у видачі судового наказу {BORH}.",
            f"У видачі судового наказу за заявою ТОВ «Вигадане» {BORH} - відмовити.")])
        self.perevirka(((f"Заяву ТОВ «Вигадане» про видачу судового наказу {BORH} повернути заявнику.", ("RETURN", "")),
                        (f"Заяву ТОВ «Вигадане» про видачу судового наказу {BORH} передати за підсудністю до Прикладного районного суду.", ("TRANSFER", ""))))
        for x in ("Відмовити у задоволенні заяви про скасування судового наказу.", "Відмовити у видачі дубліката судового наказу.",
                  "Відмовити у задоволенні заяви про виправлення описки в ухвалі про видачу судового наказу."):
            with self.subTest(x):
                self.assertNotIn(self.v(x)[0], self.U.KINTSEVI)

    def test_76_stroky(self):
        self.assertEqual(self.S.pidsumkova(r11.akt(f"Відмовити у видачі судового наказу {BORH}.")), "tak")

    def test_76_pryiniattia_spravy(self):
        self.perevirka((("1. Прийняти до розгляду справу № 115/7/25. 2. Проводити підготовче провадження спочатку.", ("ACCEPT", "")),
                        ("Прийняти до розгляду цивільну справу за позовом ОСОБА_1 . Призначити підготовче засідання.", ("ACCEPT", ""))))
        self.assertNotEqual(self.v("Прийняти до розгляду справу № 115/7/25. Продовжити розгляд на стадії встановлення судового контролю.")[0],
                            "ACCEPT")

    def test_78_vykonannia_vyroku(self):
        for nomer in ("1-в/115/1/2025", "1-в-1/25", "1-о/115/1/2025", "2-з/115/1/2025"):
            for x in ("Подання начальника установи про умовно-дострокове звільнення засудженого ОСОБА_1 - задовольнити.",
                      "У задоволенні клопотання засудженого ОСОБА_1 про заміну покарання - відмовити."):
                with self.subTest(nomer + x[:20]):
                    self.assertEqual(self.v(x, nomer=nomer)[1], "VYRISHENO")
        self.assertEqual(self.v("Клопотання прокурора про зміну порядку розгляду задовольнити.", nomer="1-кп/115/1/2025")[1], "")


@unittest.skipIf(pd is None, "немає pandas")
class Stan(unittest.TestCase):
    def setUp(self):
        import ukhvaly_stan_sprav as U
        self.U = U
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = t.name

    def doc(self, i, kind, den, status="1", forma=None, judge=SUDDIA):
        return dict(doc_id=str(i), court_code="0115", cause_num="115/7/25", judge=judge, kind=kind, adjudication_date=den, status=status,
                    judgment_form=forma or ("Рішення" if kind == "DECISION" else "Ухвала"), nomer_provadzhennia="2/115/4/25")

    def stan(self, akty, vylucheni=(), end="2025-01-31"):
        k, a, c = [os.path.join(self.t, n + ".tsv") for n in "kac"]
        akty = [self.doc(i + 1, *z) for i, z in enumerate(akty)]
        pd.DataFrame(akty).to_csv(k, sep="\t", index=False)
        pd.DataFrame(akty + list(vylucheni)).drop(columns=["kind", "nomer_provadzhennia"]).to_csv(a, sep="\t", index=False)
        self.err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(self.err):
            self.U.run_cases([k, a, SUDDIA, c, end])
        self.r = pd.read_csv(c, sep="\t", dtype=str, keep_default_na=False).iloc[0]
        return self.r.stan

    def test_74_akty_pislia_kintsevoho(self):
        for kin in ("CLOSE", "LEAVE", "TRANSFER"):
            with self.subTest(kin):
                self.assertEqual(self.stan([("OPEN", "2025-01-10"), (kin, "2025-01-15"), ("MOTION", "2025-01-20")]), "не встановлено")
                self.assertIn("після кінцевого акта (2) є інші акти судді: 3", self.r.pidstava)
                self.assertEqual((self.r.finished, self.r.pending), ("False", "False"))
        for akty in ([("NO_MOTION", "2025-01-10"), ("RETURN", "2025-01-15"), ("OTHER", "2025-01-20")],
                     [("REFUSE_OPEN", "2025-01-15"), ("MOTION", "2025-01-20")],
                     [("DECISION", "2025-01-15"), ("MOTION", "2025-01-20")]):
            with self.subTest(str(akty)):
                self.assertEqual(self.stan(akty), "не встановлено")

    def test_74_mezhi(self):
        self.assertEqual(self.stan([("REFUSE_OPEN", "2025-01-10"), ("OPEN", "2025-01-15"), ("MOTION", "2025-01-20")]), "незавершена")
        self.assertEqual(self.stan([("TRANSFER", "2025-01-10"), ("OPEN", "2025-01-15")]), "незавершена")
        self.assertEqual(self.stan([("OPEN", "2025-01-10"), ("RETURN", "2025-01-15"), ("MOTION", "2025-01-20")]), "незавершена")
        self.assertEqual(self.stan([("OPEN", "2025-01-10"), ("CLOSE", "2025-01-15"), ("POST", "2025-01-20")]), "завершена")

    def test_77_vylucheni(self):
        rish = self.doc(9, "DECISION", "2025-01-20", "0")
        self.assertEqual(self.stan([("OPEN", "2025-01-10"), ("PARTY", "2025-01-25")], [rish]), "не встановлено")
        self.assertIn("акти судді без загального доступу (status 0), вид яких не перевірено: 9 (Рішення, 2025-01-20)", self.r.pidstava)
        self.assertEqual((self.r.vylucheni_doc_id, self.r.brakuie_doc_id, self.r.zvirka_aktiv), ("9", "", "зіставлено"))
        self.assertEqual(self.stan([("MOTION", "2025-01-10")], [self.doc(9, "X", "2025-01-10", "0")]), "не встановлено")

    def test_77_mezhi(self):
        o = [("OPEN", "2025-01-10"), ("PARTY", "2025-01-25")]
        self.assertEqual(self.stan(o, [self.doc(9, "X", "2025-01-20", "0")]), "незавершена")            # після вилученої ухвали розгляд тривав
        self.assertEqual(self.stan(o, [self.doc(9, "DECISION", "2025-02-01", "0")]), "незавершена")    # після дати зрізу
        self.assertEqual(self.stan(o, [self.doc(9, "DECISION", "2025-01-20", "0", judge="Інший І. І.")]), "незавершена")
        self.assertEqual(self.stan([("OPEN", "2025-01-10"), ("DECISION", "2025-01-15")], [self.doc(9, "DECISION", "2025-01-20", "0")]), "завершена")
        self.assertEqual(self.r.vylucheni_doc_id, "")

    def test_77_poperedzhennia(self):
        self.stan([("OPEN", "2025-01-10")])
        self.assertIn("--include-removed", self.err.getvalue())
        self.stan([("OPEN", "2025-01-10")], [self.doc(9, "X", "2025-01-05", "0")])
        self.assertNotIn("--include-removed", self.err.getvalue())


def zapys(**kw):
    return dict(dict(court_code="115", doc_dbid="1", doc_id="1", case_number="115/1/25", reporting_judge="Перший А. А.", doc_create_date="2025-01-04 10:00:00"), **kw)


@unittest.skipIf(duckdb is None, "немає duckdb")
class Protokol79(unittest.TestCase):
    """№ 79: суди зі спільною базою (doc_dbid) мають однакові номери документів — це різні протоколи."""

    def setUp(self):
        import protokoly_indeks as PI
        self.PI = importlib.reload(PI)
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = t.name

    def den(self, d, *zapysy):
        F, con = self.PI.P.F, duckdb.connect()
        con.execute("CREATE TABLE x (" + ", ".join(f"{c} VARCHAR" for c in F) + ")")
        for z in zapysy:
            r = dict(dict.fromkeys(F, ""), day_file=d, dzherelo="dsa", **z)
            con.execute("INSERT INTO x VALUES (" + ", ".join("?" * len(F)) + ")", [r[c] for c in F])
        os.makedirs(os.path.join(self.t, "dni" + d[:4]), exist_ok=True)
        con.execute(f"COPY x TO '{self.t}/dni{d[:4]}/den_{d}.parquet' (FORMAT parquet)")

    def rik(self, r, ranishi=None):
        out = os.path.join(self.t, "out")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.PI.cmd_rik(types.SimpleNamespace(rik=r, dni=f"{self.t}/dni{r}", out=out, ranishi=ranishi, memory="1GB"))
            self.PI.cmd_perevir(types.SimpleNamespace(rik=r, dir=out, sha=True))
        rows = duckdb.sql(f"SELECT court_code, reporting_judge FROM read_parquet('{out}/sud_{r}_*.parquet') ORDER BY 1, 2").fetchall()
        with open(f"{out}/chastyna_{r}.json", encoding="utf-8") as f:
            return rows, json.load(f)

    def test_dva_sudy_v_odnomu_rotsi(self):
        self.den("20250105", zapys(), zapys(court_code="116", case_number="116/9/25", reporting_judge="Другий Б. Б."))
        self.den("20250107", zapys(reporting_judge="Перший В. В."))
        rows, ch = self.rik(2025)
        self.assertEqual(rows, [("115", "Перший В. В."), ("116", "Другий Б. Б.")])
        self.assertEqual((ch["protokoliv"], ch["konflikty_versii"]["z_riznym_vmistom"]), (2, 1))
        self.assertIn("суд", ch["kliuch_protokolu"])
        self.assertIn("court_code", [c[0] for c in duckdb.sql(f"SELECT * FROM read_parquet('{self.t}/out/kliuchi_2025.parquet')").description])

    def dva_roky(self, bez_sudu):
        self.den("20250105", zapys())
        self.rik(2025)
        k = f"{self.t}/out/kliuchi_2025.parquet"
        if bez_sudu:
            duckdb.sql(f"COPY (SELECT * EXCLUDE (court_code) FROM read_parquet('{k}')) TO '{self.t}/stari_kliuchi_2025.parquet' (FORMAT parquet)")
            k = f"{self.t}/stari_kliuchi_2025.parquet"
        self.den("20260110", zapys(), zapys(court_code="116", case_number="116/9/26", reporting_judge="Другий Б. Б.", doc_create_date="2026-01-09 10:00:00"))
        return self.rik(2026, k)

    def test_ranishyi_rik(self):
        """Справжній повтор відкидається, протокол іншого суду — ні; з ключами без суду — за датою створення."""
        for bez_sudu in (False, True):
            with self.subTest(bez_sudu):
                rows, ch = self.dva_roky(bez_sudu)
                self.assertEqual(rows, [("116", "Другий Б. Б.")])
                self.assertEqual(ch["mizhrichni"]["inshyi_dokument_toho_samoho_nomera"], 1)
                self.assertEqual(ch["vidkynuto_bulo_v_ranishykh_rokakh"], 1)


@unittest.skipIf(duckdb is None, "немає duckdb")
class Poshuk79(R3b.ProtokolyBaza):
    def test_mezhi_i_case_file(self):
        """Рік, зібраний до 1.7, — у межах перевірки; з 1.7 — ні. --case-file: таблиця, перелік, помилки."""
        m = self.pokazhchyk(["115/1/26", "115/2/26", "115/3/26"], kliuch_v1=False, kliuch_versiia=2)
        out, p = os.path.join(self.tmp.name, "rez.tsv"), os.path.join(self.tmp.name, "s.tsv")

        def zapyt(vmist, *argv):
            with open(p, "w", encoding="utf-8") as f:
                f.write(vmist)
            with mock.patch.dict(os.environ, {"PROTOKOLY_META": m}):
                _, e, kod = R3b.zapusk(self.R.main, ["protokoly_poshuk.py", "--case-file", p, *argv, "--cache", self.kesh, "--dzherelo", "indeks", "--out", out])
            if kod not in (None, 0):
                return str(kod)
            with open(out, encoding="utf-8") as f, open(out + ".pidsumok.json", encoding="utf-8") as j:
                self.mezhi = j.read()
                return sorted(r["case_number"] for r in csv.DictReader(f, delimiter="\t"))
        self.assertEqual(zapyt("cause_num\tx\n115/1/26\tа\n115/1/26\tб\n115/3/26\tв\n"), ["115/1/26", "115/3/26"])
        self.assertIn("зібрано до protokoly_indeks.py 1.7", self.mezhi)
        self.assertEqual(zapyt("115/2/26\n\n", "--case", "115/1/26"), ["115/1/26", "115/2/26"])
        self.assertIn("немає колонки", zapyt("a\tb\n1\t2\n"))
        self.assertIn("не знайдено", zapyt("case\n"))
        self.assertIn("кому чи %", zapyt("115/%/26\n"))
        with open(m, encoding="utf-8") as f:
            d = json.load(f)
        d["roky"]["2026"]["kliuch_protokolu"] = "суд + doc_dbid + doc_id"
        with open(m, "w", encoding="utf-8") as f:
            json.dump(d, f)
        self.R = importlib.reload(self.R)                    # межі перевірки накопичуються за один запуск
        zapyt("115/2/26\n")
        self.assertNotIn("зібрано до protokoly_indeks.py 1.7", self.mezhi)


class Poriadok84(unittest.TestCase):
    def test_filtr_do_vidsivu(self):
        """№ 84: фільтр запиту — до відсіву застарілих версій (інакше відсів іде по всіх рядках усіх файлів)."""
        import inspect
        import protokoly_poshuk as P
        kod = inspect.getsource(P.poshuk_indeks)
        self.assertLess(kod.index("' WHERE ' + ' AND '.join(w)"), kod.index("ANTI JOIN"))
        self.assertEqual(kod.count("' WHERE ' + ' AND '.join(w)"), 1)


class Prohalyna34(unittest.TestCase):
    def test_prohalyna_arkhivu(self):
        """№ 2, 3, 34: спільний період існує лише там, де є знімок з обома записами; прогалина архіву хибного перетину не дає."""
        import spisok_poshuk as sp
        dni = [d for d in range(1, 13) if d not in (5, 6)]                     # 5 і 6 числа знімків немає

        def versiia(ye):
            """Як у зрізах: vid — перший день, де запис є, do — перший наявний знімок, де його вже немає."""
            vid = min(ye)
            dali = [d for d in dni if d > max(ye)]
            return dict(vid=f"2026-12-{vid:02d}", do=f"2026-12-{dali[0]:02d}" if dali else None)
        for a in range(len(dni)):
            for b in range(a, len(dni)):
                for c in range(len(dni)):
                    for e in range(c, len(dni)):
                        x, y = dni[a:b + 1], dni[c:e + 1]
                        razom = sorted(set(x) & set(y))
                        per = sp.spilnyi_period(versiia(x), versiia(y))
                        self.assertEqual(bool(per), bool(razom), (x, y))
                        if per:
                            self.assertEqual(int(per[0][-2:]), razom[0])


@unittest.skipIf(pd is None, "немає pandas")
class Vydy80(unittest.TestCase):
    def test_80(self):
        import ukhvaly_stan_sprav as U
        for x, ochik in (
                ("Відкрити провадження у справі. Ухвала може бути оскаржена до апеляційного суду.", "OPEN"),
                ("Прийняти позовну заяву до розгляду. Апеляційна скарга на ухвалу подається до суду.", "OPEN"),
                ("Відкрити провадження. Ухвала не підлягає апеляційному оскарженню.", "OPEN"),
                ("Відкрити апеляційне провадження за апеляційною скаргою ОСОБА_1. Ухвала оскарженню не підлягає.", "APPEAL"),
                ("Відкрити провадження за апеляційною скаргою ОСОБА_1.", "APPEAL"),
                ("Заяву задовольнити. Заочне рішення Прикладного суду скасувати. Ухвала може бути оскаржена до апеляційного суду.", "RESUME"),
                ("Скасувати заочне рішення Прикладного суду. Ухвала може бути оскаржена до апеляційного суду.", "RESUME"),
                ("Заяву про скасування заочного рішення залишити без задоволення. Апеляційний суд.", "APPEAL"),
                ("У заяві відмовити, заочне рішення не скасувати. Апеляційний суд.", "APPEAL")):
            with self.subTest(x):
                self.assertEqual(U.kind(x), ochik)


@unittest.skipIf(pd is None, "немає pandas")
class Stroky81_82(unittest.TestCase):
    """№ 81: дата надходження за протоколом — лише дата розподілу; наскрізний аналіз на вигаданому суді."""
    VIDKR = "Ухвала УХВАЛИВ: Відкрити провадження у справі. " + "Роз'яснити учасникам їхні права та обов'язки. " * 10

    def test_82_vidkryttia(self):
        """Відкриття — за резолютивною частиною, а не за місцем слів у тексті."""
        import stroky_porivniannia as S
        dovho = "Роз'яснити учасникам права. " * 60
        for x, ochik in (("УХВАЛА УХВАЛИВ: Відкрити провадження у справі. " + dovho, True), ("УХВАЛА УХВАЛИЛА: Прийняти до розгляду позовну заяву ОСОБА_1 до ОСОБА_2. " + dovho, True),
                         ("УХВАЛА УХВАЛИВ: Позовну заяву ОСОБА_1 про стягнення боргу прийняти до розгляду. " + dovho, True),
                         ("УХВАЛА " + dovho + "про відкриття провадження. УХВАЛИВ: Позовну заяву повернути.", False),
                         ("УХВАЛА про відкриття провадження чи залишення без руху. " + dovho + "УХВАЛИВ: Позовну заяву залишити без руху.", False),
                         ("УХВАЛА " + dovho + "УХВАЛИВ: Прийняти до розгляду заяву про зменшення позовних вимог.", False),
                         ("УХВАЛА " + dovho + "УХВАЛИВ: Прийняти до розгляду зустрічну позовну заяву ОСОБА_1.", False),
                         ("УХВАЛА " + dovho + "УХВАЛИВ: Прийняти до розгляду позовну заяву в новій редакції.", False),
                         ("УХВАЛА про відкриття провадження. " + dovho, True), ("УХВАЛА " + dovho * 2 + "Суд вважає за потрібне відкрити провадження.", True),
                         ("УХВАЛА " + dovho * 2 + "Слід відмовити у відкритті.", False), ("", False), (None, False)):
            with self.subTest((x or "")[:60]):
                self.assertEqual(S.is_open(x), ochik)

    def test_analiz(self):
        import openpyxl
        import stroky_porivniannia as S
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(t + "/texts")
            docs, prot = [], []

            def doc(i, sprava, den, kod, tekst, suddia="Вигаданий О. О.", kat="1", status="1"):
                docs.append(dict(doc_id=i, cause_num=sprava, adjudication_date=den, judgment_code=kod, category_code=kat, category_name="к", judge=suddia,
                                 web_url="https://reyestr.court.gov.ua/Review/" + i, date_publ=den, justice_kind="4", status=status))
                if tekst:
                    with open(f"{t}/texts/{i}.txt", "w", encoding="utf-8") as f:
                        f.write(tekst)

            def pr(i, sprava, roz, vnes, stv, suddia="Вигаданий О. О."):
                prot.append(dict(doc_id=i, case_number=sprava, proc_number="2-а/115/1/25", reporting_judge=suddia, protocol_type="Протокол розподілу",
                                 distribution_start=roz, entry_date=vnes, doc_create_date=stv))
            rish = "Рішення УХВАЛИВ: Позов задовольнити. Керуючись ст. 286 КАС України."
            # 1 — розподіл 10.01, а протокол створено 05.02 (після відкриття)
            doc("1", "115/1/25", "2025-01-20", "5", self.VIDKR); doc("2", "115/1/25", "2025-02-20", "3", rish); doc("3", "115/1/25", "2025-03-20", "3", rish, kat="41456")
            pr("1", "115/1/25", "2025-01-10 09:00", "2025-01-10 09:00", "2025-02-05 09:00")
            # 2 — дати розподілу немає
            doc("4", "115/2/25", "2025-01-20", "5", self.VIDKR); doc("5", "115/2/25", "2025-01-25", "3", rish)
            pr("2", "115/2/25", None, "2025-01-15 09:00", "2025-01-15 09:00")
            # 3 — два розподіли: спершу іншому судді; 4 — інший суддя, понад рік; 5 — незавершена; 6 — вилучене рішення; 7 — ухвала без тексту
            doc("6", "115/3/25", "2025-01-20", "5", self.VIDKR, "Другий Б. Б."); doc("7", "115/3/25", "2025-03-01", "3", rish)
            pr("3", "115/3/25", "2025-01-12 09:00", None, "2025-01-12 09:00", "Другий Б. Б."); pr("4", "115/3/25", "2025-02-01 09:00", None, "2025-01-01 09:00")
            doc("8", "115/4/25", "2025-01-20", "5", self.VIDKR, "Другий Б. Б."); doc("9", "115/4/25", "2026-02-20", "3", rish, "Другий Б. Б.")
            doc("10", "115/5/25", "2025-04-20", "5", self.VIDKR)
            doc("11", "115/6/25", "2025-04-20", "5", self.VIDKR); doc("12", "115/6/25", "2025-05-20", "3", None, status="0")
            doc("13", "115/7/25", "2025-04-20", "5", self.VIDKR); doc("14", "115/7/25", "2025-05-20", "5", None)
            for n, x in (("docs", docs), ("vsi", docs), ("prot", prot)):
                pd.DataFrame(x).to_csv(f"{t}/{n}.tsv", sep="\t", index=False)
            argv = ["x", "analiz", "--vykhid", t, "--sud-kod", "115", "--vid", "2025-01-01", "--do", "2026-03-01", "--suddia", "Вигаданий О. О.", "--kategoriia", "286",
                    "--strok", "10", "--sprava", "115/1/25", "--periody", "2025-01-11:2025-02-28", "--suddi", "Вигаданий"]
            with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
                S.main()
            c = pd.read_csv(t + "/cases.tsv", sep="\t", dtype=str, keep_default_na=False).set_index("cause_num")
            self.assertEqual(c.to_judge.to_dict(), {"115/1/25": "2025-01-10", "115/2/25": "", "115/3/25": "2025-02-01", "115/4/25": "", "115/6/25": ""})
            self.assertEqual(c.receipt.to_dict(), {"115/1/25": "2025-01-10", "115/2/25": "", "115/3/25": "2025-01-12", "115/4/25": "", "115/6/25": ""})
            self.assertTrue(c.to_judge_type["115/2/25"].endswith("(дата розподілу невідома)"))
            self.assertEqual([str(int(float(c.d_open[x]))) for x in c.index], ["31", "5", "40", "396", "30"])
            self.assertEqual((c.d_judge["115/1/25"], c.d_judge["115/2/25"]), ("41.0", ""))
            self.assertEqual((c.opened_by_judge["115/1/25"], c.opened_by_judge["115/3/25"]), ("2025-01-20", ""))
            n = pd.read_csv(t + "/nezaversheni.tsv", sep="\t", dtype=str, keep_default_na=False).set_index("cause_num")
            self.assertEqual(n.stan_edrsr.to_dict(), {"115/5/25": "незавершена", "115/7/25": "стан не встановлено"})
            with open(t + "/pidsumok.json", encoding="utf-8") as f:
                z = json.load(f)
            self.assertEqual((z["bez_daty_rozpodilu"], z["sprav_z_rishenniam"], z["u_porivnianni"], z["suddiv"]), (1, 5, 4, 2))
            self.assertEqual(z["nadkhodzhennia_nevidome"], 0)
            self.assertIn("не має дати розподілу", " ".join(z["poperedzhennia"]))
            self.assertEqual((z["suddia"]["sprav"], z["suddia"]["v_stroky"], z["suddia"]["ponad_rik"], z["sud"]["v_stroky"]), (3, 1, 0, 1))
            self.assertEqual(z["periody"][0][1:4], [2, 2, 2])
            self.assertEqual(z["nezaversheni_usi"], {"незавершена": 1, "поновлено після підсумкової ухвали": 0, "стан не встановлено": 1})
            with mock.patch.object(sys, "argv", argv + ["--nadkhodzhennia-vid", "2025-01-11"]), contextlib.redirect_stdout(io.StringIO()):
                S.main()
            c = pd.read_csv(t + "/cases.tsv", sep="\t", dtype=str, keep_default_na=False).set_index("cause_num")
            self.assertEqual(c.new.to_dict(), {"115/1/25": "False", "115/2/25": "True", "115/3/25": "True", "115/4/25": "True", "115/6/25": "True"})
            wb = openpyxl.load_workbook(t + "/stroky.xlsx")
            self.assertEqual(wb.properties.creator, "В'ячеслав Плескач")
            for a in ("Вигаданий", "Порівняння", "За_роками", "Усі_справи", "Незавершені", "Під_час_справи", "Навантаження", "Методика_джерела"):
                self.assertIn(a, wb.sheetnames)

    def test_analiz_dzherela_dat(self):
        """Дати надходження й відкриття з тексту, межі періоду, інший префікс (передана справа), зміна прізвища, власна ознака."""
        import stroky_porivniannia as S
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(t + "/texts")
            docs, prot = [], []

            def doc(i, sprava, den, kod, tekst, suddia="Вигаданий О. О."):
                docs.append(dict(doc_id=str(i), cause_num=sprava, adjudication_date=den, judgment_code=kod, category_code="1", category_name="к", judge=suddia,
                                 web_url=f"https://reyestr.court.gov.ua/Review/{i}", date_publ=den, justice_kind="4", status="1"))
                with open(f"{t}/texts/{i}.txt", "w", encoding="utf-8") as f:
                    f.write(tekst)

            def pr(sprava, d, suddia="Вигаданий О. О."):
                prot.append(dict(doc_id=str(len(prot)), case_number=sprava, proc_number="2-а/115/1/25", reporting_judge=suddia, protocol_type="П", distribution_start=d,
                                 entry_date=d, doc_create_date=d))
            vidkr = lambda nad: nad + " УХВАЛИВ: Відкрити провадження у справі."
            rish = "УХВАЛИВ: Позов задовольнити. Особлива ознака."
            doc(1, "115/1/25", "2025-02-10", "5", vidkr("05.02.2025 надійшла заява.")); doc(2, "115/1/25", "2025-03-01", "3", rish)                       # перший день періоду
            doc(3, "115/2/25", "2025-02-10", "5", vidkr("05.02.2024 надійшла заява.")); doc(4, "115/2/25", "2025-05-31", "3", rish)                       # рік не той; останній день
            doc(5, "115/3/25", "2025-04-10", "3", "10.02.2025 надійшла заява. Ухвалою від 15.02.2025 відкрито провадження. УХВАЛИВ: Позов задовольнити.")  # відкриття — з рішення
            doc(6, "115/4/25", "2025-02-10", "5", vidkr("20.02.2025 надійшла заява.")); doc(7, "115/4/25", "2025-04-10", "3", rish)                       # пізніше за відкриття
            doc(8, "115/5/25", "2025-02-10", "5", vidkr("05.01.2025 надійшла заява.")); doc(9, "115/5/25", "2025-04-10", "3", rish); pr("115/5/25", "2025-02-25 09:00")
            doc(10, "200/6/24", "2025-02-10", "5", vidkr("05.03.2024 надійшла заява.")); doc(11, "200/6/24", "2025-04-10", "3", rish); pr("200/6/24", "2025-02-03 09:00")
            doc(12, "115/7/25", "2025-02-28", "3", rish)                                                                                                   # до періоду
            doc(13, "115/8/25", "2025-06-01", "3", rish)                                                                                                   # після періоду
            doc(14, "115/9/25", "2025-02-20", "3", rish); doc(15, "115/9/25", "2025-04-20", "3", rish)                                                     # перше рішення — до періоду
            doc(16, "115/10/25", "2025-04-12", "5", vidkr("")); doc(17, "115/10/25", "2025-04-10", "3", rish, "Колишній О. О.")                            # відкриття після рішення
            pr("115/10/25", "2025-04-10 09:00", "Колишній О. О."); pr("115/10/25", "2025-04-11 09:00")
            for n, x in (("docs", docs), ("prot", prot)):
                pd.DataFrame(x).to_csv(f"{t}/{n}.tsv", sep="\t", index=False)
            argv = ["x", "analiz", "--vykhid", t, "--sud-kod", "115", "--vid", "2025-03-01", "--do", "2025-05-31", "--suddia", "Вигаданий О. О.", "--tekst", "особлива\\s+ознака",
                    "--prefiks", "115/", "--odna-osoba", "Вигаданий=Колишній", "--nadkhodzhennia-vid", "2025-02-04"]
            with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
                S.main()
            c = pd.read_csv(t + "/cases.tsv", sep="\t", dtype=str, keep_default_na=False).set_index("cause_num")
            self.assertEqual(c.receipt.to_dict(), {"115/1/25": "2025-02-05", "115/2/25": "", "115/3/25": "2025-02-10", "115/4/25": "", "115/5/25": "", "200/6/24": "2025-02-03",
                                                   "115/10/25": "2025-04-10"})
            self.assertEqual((c.receipt_src["115/1/25"], c.receipt_src["200/6/24"]), ("текст ухвали/рішення", "протокол розподілу"))
            self.assertEqual((c.opened["115/3/25"], c.opened_src["115/3/25"], c.opened_src["115/1/25"], c.opened["115/10/25"]), ("2025-02-15", "текст рішення", "ухвала ЄДРСР", ""))
            self.assertEqual(c.kat.to_dict(), dict(dict.fromkeys(c.index, "True"), **{"115/3/25": "False"}))
            self.assertEqual((c.sur["115/10/25"], c.to_judge["115/10/25"], c.judge["115/10/25"]), ("Вигаданий", "2025-04-10", "Колишній О. О."))
            self.assertEqual((c.new["200/6/24"], c.new["115/1/25"], c.new["115/3/25"]), ("False", "True", "True"))
            with open(t + "/pidsumok.json", encoding="utf-8") as f:
                z = json.load(f)
            self.assertEqual((z["kategoriia"], z["nadkhodzhennia_nevidome"]), ("текст «особлива\\s+ознака»", 3))


if __name__ == "__main__":
    unittest.main()
