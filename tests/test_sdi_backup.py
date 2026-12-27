"""Офлайн-тести sdi_backup.py (скіл «sdi-backup»): без мережі, gh і git-віддалених репозиторіїв.

Автор: В'ячеслав Плескач. 15.12.2026.
"""
import contextlib
import io
import json
import os
import pathlib
import shutil
import sys
import tempfile
import unittest
import unittest.mock
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "skills" / "sdi-backup" / "scripts"))
import sdi_backup as sb  # noqa: E402
import nas_zvit as nz  # noqa: E402
import nas_dzerkalo as nd  # noqa: E402


def zapysaty(p, tekst):
    p = pathlib.Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(tekst, encoding="utf-8")


def tykho(fn, *args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        kod = sb.main(list(args)) if fn is None else fn(*args)
    return kod, buf.getvalue()


class Seredovyshche(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = pathlib.Path(self.tmp.name)
        self.znimok, self.st, self.docs = t / "znimok", t / "stage", t / "mnt_project"
        self.skily, self.plahiny = t / "skills" / "acc", t / "plugins" / "acc"
        zapysaty(self.st / "proekt.json", json.dumps({"nazva": "СДІ", "instruktsiia": "1. Правило.",
                                                       "dokumenty": ["claude/Каталог.md", "claude/План.md"]}, ensure_ascii=False))
        zapysaty(self.docs / "claude_Каталог.md", "# Каталог\nтека 1AbCdEfGhIjKlMnOpQrStUvWxYz012345 на Диску\n")
        zapysaty(self.docs / "claude_План.md", "# План\n")
        zapysaty(self.st / "pamiat_perelik.json", json.dumps([{"path": "/profile.md", "size": 10, "updated": "2026-12-11"},
                                                              {"path": "/projects/u1/areas/a.md", "size": 5, "updated": "2026-12-14"}]))
        zapysaty(self.st / "pamiat" / "profile.md", "- [stated] Name: Slava\n")
        zapysaty(self.st / "pamiat" / "projects" / "u1" / "areas" / "a.md", "- a\n")
        zapysaty(self.st / "zavdannia.json", json.dumps([
            {"id": "trig_1", "name": "Сторож", "cron_expression": "13 21 * * *", "enabled": True, "updated_at": "2026-12-14",
             "next_run_at": "x", "last_run": {"status": "ok"}, "derived_state": {"model": "m", "folders": []},
             "mcp_connections": [{"name": "Google_Drive", "connector_uuid": "u", "url": ""}], "prompt_file": "zavdannia_prompty/trig_1.txt"},
            {"id": "trig_2", "name": "Нагадування", "run_once_at": "2027-01-01", "enabled": True, "updated_at": "2026-12-10",
             "derived_state": {}, "prompt_file": "zavdannia_prompty/trig_2.txt"}], ensure_ascii=False))
        zapysaty(self.st / "zavdannia_prompty" / "trig_1.txt", "Перевір усе.\n")
        zapysaty(self.st / "zavdannia_prompty" / "trig_2.txt", "Нагадай.\n")
        zapysaty(self.skily / "vysnovok" / "SKILL.md", "---\nname: vysnovok\n---\nтекст\n")
        zapysaty(self.skily / "docx" / "SKILL.md", "anthropic\n")
        zapysaty(self.plahiny / "manifest.json", json.dumps({"plugins": [
            {"name": "sdi-tools", "version": "0051", "marketplaceKind": "account_marketplace"},
            {"name": "discovery", "version": "0001", "marketplaceKind": "account_marketplace"}]}))
        zapysaty(self.plahiny / "discovery" / "skills" / "discovery" / "SKILL.md", "disc\n")
        zapysaty(self.plahiny / "sdi-tools" / ".claude-plugin" / "plugin.json", json.dumps({"version": "1.27.0"}))

    def tearDown(self):
        self.tmp.cleanup()

    def zibraty(self):
        return tykho(None, "zibraty", "--znimok", str(self.znimok), "--staging", str(self.st), "--dokumenty", str(self.docs),
                     "--skily", str(self.skily.parent), "--plahiny", str(self.plahiny.parent))


class TestZnimok(Seredovyshche):
    def test_zibraty_pershyi(self):
        kod, vyvid = self.zibraty()
        self.assertEqual(kod, 0)
        z = self.znimok
        self.assertEqual((z / "proekt" / "instruktsiia.md").read_text(encoding="utf-8").strip(), "1. Правило.")
        self.assertTrue((z / "proekt" / "dokumenty" / "claude" / "Каталог.md").exists())
        self.assertTrue((z / "pamiat" / "projects" / "u1" / "areas" / "a.md").exists())
        self.assertTrue((z / "skily" / "korystuvacha" / "vysnovok" / "SKILL.md").exists())
        self.assertFalse((z / "skily" / "korystuvacha" / "docx").exists(), "скіли Anthropic не копіюються")
        self.assertTrue((z / "skily" / "plahiny" / "discovery").exists())
        self.assertFalse((z / "skily" / "plahiny" / "sdi-tools").exists(), "плагін з репозиторію — лише версія")
        zav = json.loads((z / "zavdannia" / "zavdannia.json").read_text(encoding="utf-8"))
        self.assertEqual(zav[0]["derived_state"]["prompt"], "Перевір усе.")
        self.assertNotIn("next_run_at", zav[0])
        self.assertNotIn("last_run", zav[0])
        self.assertIn("1AbCdEfGhIjKlMnOpQrStUvWxYz012345", (z / "infrastruktura" / "dysk_zghadky.md").read_text(encoding="utf-8"))
        self.assertIn("Перший знімок", (z / "ZMINY.md").read_text(encoding="utf-8"))
        # SHA256SUMS узгоджені
        for riadok in (z / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
            h, _, f = riadok.partition("  ")
            self.assertEqual(sb.sha256(z / f), h, f)

    def test_pryznachennia(self):
        """1.2.0 (№ 464): рядок призначення — у README і MANIFEST; наступний знімок без параметра його прибирає."""
        baza = ["zibraty", "--znimok", str(self.znimok), "--staging", str(self.st), "--dokumenty", str(self.docs),
                "--skily", str(self.skily.parent), "--plahiny", str(self.plahiny.parent)]
        readme, man = self.znimok / "README_ВІДНОВЛЕННЯ.md", self.znimok / "MANIFEST.json"
        tykho(None, *baza, "--pryznachennia", "зовнішній аудит\n2026-12-26")
        self.assertIn("**Призначення знімка:** зовнішній аудит 2026-12-26\n", readme.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(man.read_text(encoding="utf-8"))["pryznachennia"], "зовнішній аудит 2026-12-26")
        for dodatkovo in ([], ["--pryznachennia", "  "]):
            tykho(None, *baza, *dodatkovo)
            self.assertNotIn("Призначення знімка", readme.read_text(encoding="utf-8"))
            self.assertNotIn("pryznachennia", json.loads(man.read_text(encoding="utf-8")))

    def test_krapky_v_nazvi(self):
        """№ 291: у /mnt/project «14-19.12.2026.md» зветься «14-19_12_2026.md»."""
        d = json.loads((self.st / "proekt.json").read_text(encoding="utf-8"))
        d["dokumenty"].append("claude/Архів_14-19.12.2026.md")
        zapysaty(self.st / "proekt.json", json.dumps(d, ensure_ascii=False))
        zapysaty(self.docs / "claude_Архів_14-19_12_2026.md", "архів\n")
        self.zibraty()
        kopiia = self.znimok / "proekt" / "dokumenty" / "claude" / "Архів_14-19.12.2026.md"
        self.assertEqual(kopiia.read_text(encoding="utf-8"), "архів\n")
        zapysaty(self.docs / "claude_Архів_14-19_12_2026.md", "архів змінено\n")
        _, vyvid = tykho(None, "perevirka", "--znimok", str(self.znimok), "--staging", str(self.st), "--dokumenty", str(self.docs),
                         "--skily", str(self.skily.parent))
        self.assertIn("документ змінено: claude/Архів_14-19.12.2026.md", vyvid)

    def test_krapky_neodnoznachno(self):
        zapysaty(self.docs / "claude_a_1.md", "x")
        self.assertIsNone(sb.fail_dokumenta(self.docs, "claude/a.1.md", ["claude/a.1.md", "claude/a_1.md"]))
        self.assertIsNotNone(sb.fail_dokumenta(self.docs, "claude/a_1.md", ["claude/a.1.md", "claude/a_1.md"]))

    def test_google_workspace_ne_svii(self):
        """Стара копія скіла Anthropic зі знімка прибирається й не вважається втратою."""
        zapysaty(self.skily / "google-workspace" / "SKILL.md", "anthropic\n")
        stara = self.znimok / "skily" / "korystuvacha" / "google-workspace"
        zapysaty(stara / "SKILL.md", "anthropic\n")
        self.zibraty()
        self.assertFalse(stara.exists())
        self.assertTrue((self.znimok / "skily" / "korystuvacha" / "vysnovok").exists())

    def test_vbudovanyi_lyshe_za_vmistom(self):
        vb = pathlib.Path(self.tmp.name) / "mnt_skills"
        zapysaty(vb / "examples" / "paint" / "SKILL.md", "anthropic\n")
        zapysaty(self.skily / "paint" / "SKILL.md", "власний\n")
        self.assertFalse(sb.ye_anthropic(self.skily / "paint", vb))
        zapysaty(self.skily / "paint" / "SKILL.md", "anthropic\n")
        self.assertTrue(sb.ye_anthropic(self.skily / "paint", vb))

    def test_plan_i_inkrement(self):
        self.zibraty()
        # друга сесія: змінився лише один файл пам'яті й одне завдання; вивантажено лише їх
        perelik = json.loads((self.st / "pamiat_perelik.json").read_text())
        perelik[1]["updated"] = "2026-12-15"
        zapysaty(self.st / "pamiat_perelik.json", json.dumps(perelik))
        zav = json.loads((self.st / "zavdannia.json").read_text())
        zav[0]["updated_at"] = "2026-12-15"
        zapysaty(self.st / "zavdannia.json", json.dumps(zav, ensure_ascii=False))
        kod, vyvid = tykho(None, "plan", "--znimok", str(self.znimok), "--pamiat-perelik", str(self.st / "pamiat_perelik.json"),
                           "--zavdannia-perelik", str(self.st / "zavdannia.json"), "--json")
        plan = json.loads(vyvid)
        self.assertEqual(plan, {"pamiat": ["/projects/u1/areas/a.md"], "zavdannia": ["trig_1"]})
        # прибрати невивантажене: скрипт має взяти його з попереднього знімка
        (self.st / "pamiat" / "profile.md").unlink()
        (self.st / "zavdannia_prompty" / "trig_2.txt").unlink()
        zapysaty(self.st / "pamiat" / "projects" / "u1" / "areas" / "a.md", "- a змінено\n")
        kod, _ = self.zibraty()
        self.assertTrue((self.znimok / "pamiat" / "profile.md").exists())
        zav = {z["id"]: z for z in json.loads((self.znimok / "zavdannia" / "zavdannia.json").read_text(encoding="utf-8"))}
        self.assertEqual(zav["trig_2"]["derived_state"]["prompt"], "Нагадай.")
        zminy = (self.znimok / "ZMINY.md").read_text(encoding="utf-8")
        self.assertIn("pamiat/projects/u1/areas/a.md", zminy)
        self.assertIn("Зникло: 0", zminy)

    def test_neprochytana_pamiat_lyshaietsia_v_plani(self):
        """1.5.0 (№ 521): змінений файл пам'яті не прочитано — рядок «неповно», стара дата, і plan знову його називає."""
        self.zibraty()
        perelik = json.loads((self.st / "pamiat_perelik.json").read_text())
        perelik[0]["updated"] = "2026-12-27"
        zapysaty(self.st / "pamiat_perelik.json", json.dumps(perelik))
        for p in ("profile.md", "projects/u1/areas/a.md"):
            (self.st / "pamiat" / p).unlink()
        _, vyvid = self.zibraty()
        self.assertEqual([r.strip() for r in vyvid.splitlines() if "пам'ять" in r],
                         ["неповно: пам'ять /profile.md: змінена, а нового тексту немає — лишено копію з попереднього знімка"])
        self.assertEqual(json.loads((self.znimok / "pamiat" / "_perelik.json").read_text())[0]["updated"], "2026-12-11")
        _, vyvid = tykho(None, "plan", "--znimok", str(self.znimok), "--pamiat-perelik", str(self.st / "pamiat_perelik.json"), "--json")
        self.assertEqual(json.loads(vyvid)["pamiat"], ["/profile.md"])

    def test_perevirka_vtraty(self):
        self.zibraty()
        # живий стан: зникло завдання з розкладом, документ і скіл
        zav = json.loads((self.st / "zavdannia.json").read_text())
        zapysaty(self.st / "zavdannia.json", json.dumps(zav[1:], ensure_ascii=False))
        zapysaty(self.st / "proekt.json", json.dumps({"nazva": "СДІ", "instruktsiia": "1. Правило.", "dokumenty": ["claude/Каталог.md"]}))
        import shutil
        shutil.rmtree(self.skily / "vysnovok")
        kod, vyvid = tykho(None, "perevirka", "--znimok", str(self.znimok), "--staging", str(self.st), "--dokumenty", str(self.docs),
                           "--skily", str(self.skily.parent))
        self.assertEqual(kod, 1)
        self.assertIn("завдання зникло: «Сторож»", vyvid)
        self.assertIn("документ проєкту зник: claude/План.md", vyvid)
        self.assertIn("скіл користувача зник з claude.ai: vysnovok", vyvid)
        self.assertIn("Цілісність знімка: гаразд", vyvid)

    def test_perevirka_github(self):
        self.zibraty()
        stary = {"repo": "o/r", "info": {"visibility": "private"}, "workflows": [{"name": "Збірка", "path": ".github/workflows/z.yml", "state": "active"}],
                 "sekrety_nazvy": ["TOKEN"], "relizy": [{"tag": "dzherela-iuropa", "assets": []}], "gilky": {"main": "a"}}
        zapysaty(self.znimok / "github" / "o__r" / "manifest.json", json.dumps(stary))
        novyi = dict(stary, workflows=[{"name": "Збірка", "path": ".github/workflows/z.yml", "state": "disabled_inactivity"}],
                     sekrety_nazvy=[], relizy=[])
        gh = pathlib.Path(self.tmp.name) / "gh"
        zapysaty(gh / "o__r" / "manifest.json", json.dumps(novyi))
        kod, vyvid = tykho(None, "perevirka", "--znimok", str(self.znimok), "--github", str(gh))
        self.assertEqual(kod, 1)
        self.assertIn("процес «Збірка» вимкнено", vyvid)
        self.assertIn("зник секрет TOKEN", vyvid)
        self.assertIn("немає релізу dzherela-iuropa", vyvid)

    def test_zip_porivniaty_skil_zavdannia(self):
        self.zibraty()
        out = pathlib.Path(self.tmp.name) / "z.zip"
        tykho(None, "zip", "--znimok", str(self.znimok), "--out", str(out))
        with zipfile.ZipFile(out) as z:
            self.assertIn("sdi-backup/proekt/instruktsiia.md", z.namelist())
        kod, vyvid = tykho(None, "porivniaty", str(out), str(self.znimok))
        self.assertIn("Змінено: 0", vyvid)
        sk = pathlib.Path(self.tmp.name) / "vysnovok.zip"
        tykho(None, "skil", "vysnovok", "--znimok", str(out), "--out", str(sk))
        with zipfile.ZipFile(sk) as z:
            self.assertEqual(z.namelist(), ["vysnovok/SKILL.md"])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            sb.main(["zavdannia", "Сторож", "--znimok", str(self.znimok)])
        param = json.loads(buf.getvalue().split("\n\n")[0])
        self.assertEqual(param["cron_expression"], "13 21 * * *")
        self.assertEqual(param["prompt"], "Перевір усе.")

    def zavdannia(self, *zav):
        zapysaty(self.st / "zavdannia.json", json.dumps([{"enabled": True, "updated_at": "2026-12-20", "derived_state": {"prompt": "П"}, **x} for x in zav], ensure_ascii=False))
        self.zibraty()

    def vidnovyty(self, nazva, *dod):
        o, e = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
            kod = sb.main(["zavdannia", nazva, "--znimok", str(self.znimok), *dod])
        return kod, o.getvalue(), e.getvalue()

    def test_zavdannia_arkhivne(self):
        """Зовнішній аудит 26.12.2026, № 8: вимкнене чи прострочене завдання друкувалося як чинне."""
        self.zavdannia({"id": "trig_a", "name": "Вимкнене", "enabled": False, "run_once_at": "2099-01-01T08:00:00Z"},
                       {"id": "trig_b", "name": "Прострочене", "run_once_at": "2020-01-01T08:00:00Z"},
                       {"id": "trig_c", "name": "Чинне", "run_once_at": "2099-01-01T08:00:00Z"})
        for n, slovo in (("Вимкнене", "вимкнено"), ("Прострочене", "минув")):
            kod, o, e = self.vidnovyty(n)
            self.assertEqual((kod, o), (1, ""), n)
            self.assertIn("АРХІВНЕ", e)
            self.assertIn(slovo, e)
            kod, o, e = self.vidnovyty(n, "--arkhivne")
            self.assertEqual(json.loads(o)["name"], n)
            self.assertIn("АРХІВНЕ", e)
        kod, o, e = self.vidnovyty("Чинне")
        self.assertEqual((kod, json.loads(o)["name"]), (0, "Чинне"))
        self.assertNotIn("АРХІВНЕ", e)

    def test_zavdannia_kompiuter_i_chat(self):
        self.zavdannia({"id": "trig_a", "name": "З комп'ютером", "cron_expression": "1 1 * * *", "bound_device": {"id": "u", "display_name": "WIN-1"},
                        "persist_session": True, "persistent_session_id": "session_1"},
                       {"id": "trig_b", "name": "З текою", "cron_expression": "1 1 * * *", "derived_state": {"prompt": "П", "folders": ["C:\\Т"]}},
                       {"id": "trig_c", "name": "Просте", "cron_expression": "1 1 * * *"})
        _, o, e = self.vidnovyty("З комп'ютером")
        self.assertNotIn("requires_local_device", json.loads(o))
        self.assertIn("WIN-1", e)
        self.assertIn("session_1", e)
        self.assertTrue(json.loads(self.vidnovyty("З текою")[1])["requires_local_device"])
        self.assertNotIn("комп'ютер", self.vidnovyty("Просте")[2])

    def test_znyklo_bez_khybnykh(self):
        """№ 468: скіл Anthropic, перестворене й перейменоване завдання — не втрати; справді видалене — втрата."""
        x = {"cron_expression": "1 1 * * *"}
        self.zavdannia({"id": "trig_000001", "name": "Копія", **x}, {"id": "trig_000002", "name": "Стара назва", **x}, {"id": "trig_000003", "name": "Видалене", **x})
        for f in ("SKILL.md", "references/a.md"):
            zapysaty(self.znimok / "skily" / "korystuvacha" / "google-workspace" / f, "anthropic\n")
        self.zavdannia({"id": "trig_000009", "name": "Копія", **x}, {"id": "trig_000002", "name": "Нова назва", **x})
        t = (self.znimok / "ZMINY.md").read_text(encoding="utf-8")
        self.assertIn("## Зникло: 1\n- **zavdannia** (1): `zavdannia/prompty/Видалене__000003.md`", t)
        self.assertIn("## Не втрати: 4", t)
        self.assertEqual(json.loads((self.znimok / "MANIFEST.json").read_text(encoding="utf-8"))["zminy"]["vydaleno"], 1)

    def test_znyklo_stara_kopiia_i_razovi(self):
        """№ 535: стара копія, яка була в знімку разом із новою, і разове завдання, час якого минув, — не втрати."""
        x = {"cron_expression": "1 1 * * *"}
        self.zavdannia({"id": "trig_000001", "name": "Копія", "enabled": False, "created_at": "2026-12-20T06:54:00Z", **x},
                       {"id": "trig_000002", "name": "Копія", "created_at": "2026-12-26T11:57:19.640107Z", **x},
                       {"id": "trig_000003", "name": "Спрацювало", "run_once_at": "2020-01-01T08:00:00Z"},
                       {"id": "trig_000004", "name": "Майбутнє", "run_once_at": "2099-01-01T08:00:00Z"},
                       {"id": "trig_000005", "name": "Пара", "created_at": "2026-12-20T06:54:00Z", **x},
                       {"id": "trig_000006", "name": "Пара", "created_at": "2026-12-26T06:54:00Z", **x},
                       {"id": "trig_000007", "name": "Без дат", **x}, {"id": "trig_000008", "name": "Без дат", **x})
        # зникли: стара «Копія», обидва разові, НОВІША «Пара» і одна «Без дат»
        self.zavdannia({"id": "trig_000002", "name": "Копія", "created_at": "2026-12-26T11:57:19.640107Z", **x},
                       {"id": "trig_000005", "name": "Пара", "created_at": "2026-12-20T06:54:00Z", **x}, {"id": "trig_000008", "name": "Без дат", **x})
        t = (self.znimok / "ZMINY.md").read_text(encoding="utf-8")
        self.assertIn("## Зникло: 3\n- **zavdannia** (3): `zavdannia/prompty/Без_дат__000007.md`, `zavdannia/prompty/Майбутнє__000004.md`, `zavdannia/prompty/Пара__000006.md`", t)
        self.assertIn("## Не втрати: 2\n", t)
        self.assertIn("`zavdannia/prompty/Копія__000001.md` — завдання перестворено", t)
        self.assertIn("`zavdannia/prompty/Спрацювало__000003.md` — разове завдання, час якого минув (01.01.2020)", t)

    def test_perevirka_stara_kopiia(self):
        """№ 535: те саме в `perevirka` проти давнішого знімка."""
        x = {"cron_expression": "1 1 * * *", "enabled": True, "updated_at": "1"}
        nova = {"id": "trig_000002", "name": "Копія", "created_at": "2026-12-26T11:57:19Z", **x}
        self.zavdannia({"id": "trig_000001", "name": "Копія", "created_at": "2026-12-20T06:54:00Z", **x}, nova, {"id": "trig_000003", "name": "Видалене", **x})
        zapysaty(self.st / "zavdannia.json", json.dumps([nova], ensure_ascii=False))
        kod, o = tykho(None, "perevirka", "--znimok", str(self.znimok), "--staging", str(self.st))
        self.assertEqual(kod, 1)
        vtraty = o.split("## Втрати")[1].split("## Зміни")[0]
        self.assertIn("«Видалене»", vtraty)
        self.assertNotIn("«Копія»", vtraty)
        self.assertIn("«Копія» (trig_000001) — перестворено: trig_000002", o)

    def test_zminy_zavdan(self):
        """№ 531: ZMINY.md показує, що саме змінилося в завданні й промті, а не лише назву файла."""
        x = {"cron_expression": "1 1 * * *", "enabled": True}
        dovhyi = "Перевір " + "слово " * 300
        staryi = f"Вступ.\n{dovhyi}межа 48 год, далі\nКрок 2.\nКінець."
        novyi = f"Вступ.\n{dovhyi}межа 72 год, далі\n\nНовий пункт про звірку.\nКінець."
        self.zavdannia({"id": "trig_000001", "name": "Сторож", "updated_at": "1", "derived_state": {"prompt": staryi}, **x},
                       {"id": "trig_000002", "name": "Розклад", "derived_state": {"prompt": "П"}, **x},
                       {"id": "trig_000003", "name": "Копія", "updated_at": "1", "derived_state": {"prompt": "Той самий"}, **x},
                       {"id": "trig_000004", "name": "Незмінне", "derived_state": {"prompt": "П"}, **x},
                       {"id": "trig_000005", "name": "Лише час", "updated_at": "1", "derived_state": {"prompt": "П"}, **x})
        stara = pathlib.Path(self.tmp.name) / "stara"
        shutil.copytree(self.znimok, stara)
        self.zavdannia({"id": "trig_000001", "name": "Сторож", "updated_at": "2", "derived_state": {"prompt": novyi}, **x},
                       {"id": "trig_000002", "name": "Розклад", "derived_state": {"prompt": "П"}, "cron_expression": "2 2 * * *", "enabled": False},
                       {"id": "trig_000009", "name": "Копія", "updated_at": "2", "derived_state": {"prompt": "Той самий"}, **x},
                       {"id": "trig_000004", "name": "Незмінне", "derived_state": {"prompt": "П"}, **x},
                       {"id": "trig_000005", "name": "Лише час", "updated_at": "2", "derived_state": {"prompt": "П"}, **x})
        t = (self.znimok / "ZMINY.md").read_text(encoding="utf-8")
        self.assertIn("## Завдання: що змінилося — 4\n", t)
        self.assertIn("- **Сторож** (`trig_000001`): промт — додано: 1, вилучено: 1, змінено: 1\n"
                      "  - вилучено, рядок 3: «Крок 2.»\n  - змінено, рядок 2: після «слово слово межа»: «48» → «72»\n"
                      "  - додано, рядок 4: «Новий пункт про звірку.»\n", t)
        self.assertIn("- **Розклад** (`trig_000002`): розклад: 1 1 * * * → 2 2 * * *; увімкнено: так → ні\n", t)
        self.assertIn("- **Копія** (`trig_000009`, перестворено): поля й промт ті самі\n", t)
        self.assertIn("- **Лише час** (`trig_000005`): лише час оновлення\n", t)
        self.assertNotIn("**Незмінне**", t)
        self.assertIn("- **Сторож** (`trig_000001`): промт — додано: 1", tykho(None, "porivniaty", str(stara), str(self.znimok))[1])

    def test_zminy_rozdil_reiestru(self):
        """№ 536: розділ є у ZMINY.md, коли у знімку є реєстр завдань, зокрема в першому знімку."""
        d = json.loads((self.st / "proekt.json").read_text(encoding="utf-8"))
        zapysaty(self.st / "proekt.json", json.dumps({**d, "dokumenty": d["dokumenty"] + [sb.REIESTR]}, ensure_ascii=False))
        zapysaty(self.docs / sb.REIESTR.replace("/", "_"), "## Завдання\n| Сторож (trig_1) | щодня 21:14 | опис |\n")
        self.zibraty()
        t = (self.znimok / "ZMINY.md").read_text(encoding="utf-8")
        self.assertIn("## Завдання проти реєстру: розбіжностей — 2\n", t)
        self.assertIn("(`trig_2`): у реєстрі немає", t)

    def test_zminy_promtu_mezhi(self):
        def z(prompt):
            return [{"id": "trig_1", "name": "А", "derived_state": {"prompt": prompt}}]
        t = sb.zminy_zavdan(z("Початок"), z("Початок\n" + "\n".join(f"рядок {n} " + "я" * 500 for n in range(40))))
        self.assertIn("додано: 40", t[1])
        self.assertEqual((len(t), t[-1]), (2 + sb.RIADKIV_PROMTU + 1, f"  - … ще рядків: {40 - sb.RIADKIV_PROMTU}"))
        self.assertLess(max(map(len, t)), 260)
        self.assertEqual(sb.zminy_zavdan(z("а\nб"), z("а\n\nб"))[1], "- **А** (`trig_1`): промт — лише порожні рядки")
        self.assertIn("лише пробіли", sb.zminy_zavdan(z("один два три"), z("один  два три"))[2])
        self.assertIn("ще замін: 2", sb.zaminy_riadka("а 1 б 2 в 3 г 4 ґ 5 д", "а 9 б 8 в 7 г 6 ґ 0 д"))
        self.assertEqual(sb.zminy_zavdan(z("а"), z("а")), [])

    def test_rozibraty(self):
        dump = pathlib.Path(self.tmp.name) / "dump.txt"
        zapysaty(dump, "=== /projects/u1/a.md ===\n[updated: 2026] [size: 1]\n---\nname: a\n---\n- рядок\n\n=== trig_9 ===\nПромт\nдругий рядок\n")
        kud = pathlib.Path(self.tmp.name) / "out"
        tykho(None, "rozibraty", str(dump), "--kudy", str(kud))
        self.assertEqual((kud / "projects" / "u1" / "a.md").read_text(encoding="utf-8"), "---\nname: a\n---\n- рядок\n")
        self.assertEqual((kud / "trig_9").read_text(encoding="utf-8"), "Промт\nдругий рядок\n")

    def test_bezpechnyi_shliakh(self):
        with self.assertRaises(ValueError):
            sb.bezpechnyi_shliakh("/projects/../../etc/passwd")
        self.assertEqual(sb.bezpechnyi_shliakh("/profile.md").as_posix(), "profile.md")


REIESTR = """# Реєстр
## Ресурс
| Завдання | Розклад | Що робить |
|---|---|---|
| Сторож: перевірка завдань (**trig_a1 — чинна копія**; копію trig_a0 видалено) | щодня 21:13 (з 11.12.2026) | опис |
| Збір через Chrome (trig_a2) | щодня 1–5 числа 07:45 (до того — 1-го) | опис |
| Перевірка IUROPA (trig_a3) | 3 січня, квітня, липня, жовтня 10:37 | опис |
| Дайджест (trig_a4) | вт, чт, сб 06:47 | опис |
| Обробка (trig_a5) | 6-го 13:37 | опис |
| GitHub Actions «Збірка» | щонеділі 02:17 UTC | опис |
## Одноразові нагадування
| Нагадування | Дата | Про що |
|---|---|---|
| Статистика (trig_b1) | 25.02.2027 10:13 | опис |
| Перенесене (trig_b2) | 21.12.2026 09:13 | перенесено на **29.12.2026 20:47** |
| Минуле (trig_b3) | 20.12.2026 09:00 | **Спрацювало** 20.12.2026 |
| Заміна (trig_b4) | 31.12.2026 10:17 | замінило trig_b5, його вимкнено |
"""


class TestReiestr(unittest.TestCase):
    """№ 536: завдання проти «Реєстр_запланованих_завдань.md» за ID."""
    ZARAZ = sb.datetime.datetime(2026, 12, 27, 11, 0, tzinfo=sb.datetime.timezone.utc)

    def setUp(self):
        def c(i, nazva, vyraz, **k):
            return {"id": i, "name": nazva, "cron_expression": "CRON_TZ=Europe/Kyiv " + vyraz, "enabled": True, "chat_project_id": "p", **k}

        def r(i, nazva, chas, **k):
            return {"id": i, "name": nazva, "run_once_at": chas, "enabled": True, "chat_project_id": "p", **k}
        self.zav = {z["id"]: z for z in (
            c("trig_a1", "Сторож Judex: щоденна перевірка завдань", "13 21 * * *"), c("trig_a2", "Щомісячний збір через Chrome", "45 7 1-5 * *"),
            c("trig_a3", "Суд ЄС: перевірка IUROPA", "37 10 3 1,4,7,10 *"), c("trig_a4", "Дайджест", "47 6 * * 2,4,6"), c("trig_a5", "Обробка", "37 13 6 * *"),
            r("trig_b1", "Перевірити статистику", "2027-02-25T08:13:00Z"), r("trig_b2", "Перенесене", "2026-12-29T18:47:00Z"),
            r("trig_b4", "Заміна", "2026-12-31T08:17:00Z"), r("trig_b5", "Старе", "2026-12-31T08:17:00Z", enabled=False),
            {"id": "trig_x", "name": "Heartbeat", "cron_expression": "24 5 * * *", "enabled": True})}

    def rizn(self, tekst=REIESTR, zaraz=None):
        rez, self.svoi, self.storonni = sb.zvirka_reiestru(list(self.zav.values()), tekst, zaraz or self.ZARAZ)
        return {i: s for _, i, s in rez}

    def test_zbih(self):
        self.assertEqual(self.rizn(), {})
        self.assertEqual((self.svoi, self.storonni), (9, 1))

    def test_rozklad(self):
        for i, vyraz in (("trig_a1", "14 21 * * *"), ("trig_a2", "45 7 1-6 * *"), ("trig_a3", "37 10 3 1,4,7 *"), ("trig_a4", "47 6 * * 2,4"), ("trig_a5", "37 13 6 1 *")):
            staryi = self.zav[i]["cron_expression"]
            self.zav[i]["cron_expression"] = "CRON_TZ=Europe/Kiev " + vyraz
            self.assertEqual(list(self.rizn()), [i], vyraz)
            self.zav[i]["cron_expression"] = staryi
        for vyraz in ("13 21 * * *", "CRON_TZ=Europe/Kyiv */5 * * * *", "CRON_TZ=Europe/Kyiv 13 9,21 * * *"):
            self.zav["trig_a1"]["cron_expression"] = vyraz
            self.assertIn("не розпізнано", self.rizn()["trig_a1"], vyraz)

    def test_dni(self):
        self.assertEqual(sb.rozklad_cron("CRON_TZ=Europe/Kyiv 5 4 * * 7"), sb.rozklad_reiestru("нд 04:05"))
        self.assertEqual(sb.rozklad_cron("CRON_TZ=Europe/Kyiv 5 4 * * 1-5"), sb.rozklad_reiestru("пн, вт, ср, чт, пт 04:05"))
        self.assertIsNone(sb.rozklad_reiestru("вручну"))

    def test_razove(self):
        self.zav["trig_b1"]["run_once_at"] = "2027-07-25T07:13:00Z"
        self.assertIn("25.07.2027 10:13", self.rizn()["trig_b1"])  # літній час
        del self.zav["trig_b1"], self.zav["trig_b4"]
        r = self.rizn(zaraz=self.ZARAZ + sb.datetime.timedelta(days=5))
        self.assertIn("час ще не настав", r["trig_b1"])
        self.assertIn("позначки «Спрацювало» немає", r["trig_b4"])
        self.assertNotIn("trig_b3", r)

    def test_naiavnist_nazva_stan(self):
        self.zav["trig_n"] = {**self.zav["trig_a4"], "id": "trig_n", "name": "Нове"}
        self.zav["trig_b5"]["enabled"] = True
        self.zav["trig_a4"]["name"] = "Зовсім інше завдання"
        self.zav["trig_a5"].update(enabled=False, ended_reason="auto_disabled_session_gone")
        del self.zav["trig_a3"]
        r = self.rizn()
        self.assertEqual(set(r), {"trig_n", "trig_b5", "trig_a4", "trig_a5", "trig_a3"})
        for i, slovo in (("trig_n", "у реєстрі немає"), ("trig_b5", "власного рядка немає"), ("trig_a4", "назва"), ("trig_a5", "auto_disabled"), ("trig_a3", "чинного завдання немає")):
            self.assertIn(slovo, r[i])

    def test_komanda(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t)
            self.assertRaises(SystemExit, tykho, None, "reiestr", "--znimok", str(t))
            zapysaty(t / "zavdannia" / "zavdannia.json", json.dumps([z for i, z in self.zav.items() if i not in ("trig_b1", "trig_b2", "trig_b4")]))
            zapysaty(t / "proekt" / "dokumenty" / sb.REIESTR, REIESTR.split("## Одноразові")[0] + "trig_b5 вимкнено")
            kod, o = tykho(None, "reiestr", "--znimok", str(t))
            self.assertEqual(kod, 0, o)
            self.assertIn("розбіжностей — 0\nЗавдань проєкту — 6, сторонніх — 1.", o)
            zapysaty(t / "z.json", "[]")
            kod, o = tykho(None, "reiestr", "--znimok", str(t), "--zavdannia", str(t / "z.json"))
            self.assertEqual((kod, o.count("чинного завдання немає")), (1, 5))


class TestDokumentyZaDatoiu(Seredovyshche):
    """1.4.0 (№ 469): документи проєкту вибираються за updated_at, як файли пам'яті."""

    def daty(self, **zminy):
        d = {"claude/Каталог.md": "2026-12-20T10:00:00.5Z", "claude/План.md": "2026-12-21T10:00:00Z", **zminy}
        zapysaty(self.st / "proekt.json", json.dumps({"nazva": "СДІ", "instruktsiia": "1.", "dokumenty": [
            {"path": k, "updated_at": v} for k, v in d.items()]}, ensure_ascii=False))

    def plan(self, *dodatkovo):
        _, vyvid = tykho(None, "plan", "--znimok", str(self.znimok), "--proekt", str(self.st / "proekt.json"), "--json", *dodatkovo)
        return json.loads(vyvid)["dokumenty"]

    def bez_teky(self):
        return tykho(None, "zibraty", "--znimok", str(self.znimok), "--staging", str(self.st),
                     "--dokumenty", str(self.docs / "nema"), "--skily", str(self.skily.parent), "--plahiny", str(self.plahiny.parent))

    def proekt(self):
        return json.loads((self.znimok / "proekt" / "proekt.json").read_text(encoding="utf-8"))

    def nepovni(self):
        return [n for n in json.loads((self.znimok / "MANIFEST.json").read_text(encoding="utf-8"))["nedostupno"] if n.startswith("документ")]

    def test_lyshe_zmineni(self):
        self.daty()
        self.assertEqual(self.plan(), ["claude/Каталог.md", "claude/План.md"])
        self.zibraty()
        self.assertEqual(self.proekt()["dokumenty"], ["claude/Каталог.md", "claude/План.md"])
        self.assertEqual(self.plan(), [])
        self.daty(**{"claude/План.md": "2026-12-27T01:00:00Z", "claude/Новий.md": "2026-12-27T02:00:00Z"})
        self.assertEqual(self.plan(), ["claude/Новий.md", "claude/План.md"])
        # сесія без /mnt/project: прочитано лише названі; незмінений — з попереднього знімка без рядка «неповно»
        zapysaty(self.st / "dokumenty" / "claude" / "План.md", "# План 2\n")
        zapysaty(self.st / "dokumenty" / "claude" / "Новий.md", "# Новий\n")
        self.bez_teky()
        self.assertEqual(self.nepovni(), [])
        dok = self.znimok / "proekt" / "dokumenty" / "claude"
        self.assertEqual((dok / "План.md").read_text(encoding="utf-8"), "# План 2\n")
        self.assertTrue((dok / "Каталог.md").read_text(encoding="utf-8").startswith("# Каталог"))
        self.assertEqual(self.plan(), [])

    def test_neprochytanyi_lyshaietsia_v_plani(self):
        """Зміненого документа не прочитано: у знімку стара копія зі старою датою — наступний план знову його називає."""
        self.daty()
        self.zibraty()
        self.daty(**{"claude/План.md": "2026-12-27T01:00:00Z"})
        self.bez_teky()
        self.assertEqual(len(self.nepovni()), 1)
        self.assertEqual(self.proekt()["dokumenty_onovleno"]["claude/План.md"], "2026-12-21T10:00:00Z")
        self.assertEqual(self.plan(), ["claude/План.md"])

    def test_teka_dokumentiv(self):
        """Свіжого в /mnt/project документа читати не треба; старішого за останню зміну — треба."""
        self.daty()
        self.assertEqual(self.plan("--dokumenty", str(self.docs)), [])
        davno = 1700000000
        os.utime(self.docs / "claude_План.md", (davno, davno))
        self.assertEqual(self.plan("--dokumenty", str(self.docs)), ["claude/План.md"])
        self.zibraty()
        self.assertEqual(len(self.nepovni()), 1)
        self.assertNotIn("claude/План.md", self.proekt()["dokumenty_onovleno"])
        self.assertEqual(self.plan(), ["claude/План.md"])

    def test_znimok_bez_dat(self):
        """Знімок 1.3.0: дат немає — чинними є документи, змінені до доби знімка (за Києвом) і не названі неповними."""
        self.zibraty()
        self.assertNotIn("dokumenty_onovleno", self.proekt())
        man = json.loads((self.znimok / "MANIFEST.json").read_text(encoding="utf-8"))
        man["data"] = "2026-12-27"
        zapysaty(self.znimok / "MANIFEST.json", json.dumps(man))
        self.daty(**{"claude/Каталог.md": "2026-12-26T21:59:59Z", "claude/План.md": "2026-12-26T22:00:00Z"})
        self.assertEqual(self.plan(), ["claude/План.md"])
        man["nedostupno"] = ["документ claude/Каталог.md: тексту немає в проміжній теці — лишено копію з попереднього знімка"]
        zapysaty(self.znimok / "MANIFEST.json", json.dumps(man))
        self.assertEqual(self.plan(), ["claude/Каталог.md", "claude/План.md"])

    def test_perevirka_bere_prochytane(self):
        self.daty()
        zapysaty(self.st / "dokumenty" / "claude" / "План.md", "# План, новіший за теку\n")
        self.zibraty()
        kod, vyvid = tykho(None, "perevirka", "--znimok", str(self.znimok), "--staging", str(self.st), "--dokumenty", str(self.docs),
                           "--skily", str(self.skily.parent))
        self.assertEqual(kod, 0)
        self.assertNotIn("документ змінено", vyvid)


class TestZhurnal(unittest.TestCase):
    """1.4.0 (№ 519): z-zhurnalu. Вигляд виводу інструментів — як у сесії 27.12.2026, вміст вигаданий."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = pathlib.Path(self.tmp.name)
        self.st, self.zh = self.t / "stage", self.t / "projects" / "-home-claude" / "sesiia-1.jsonl"
        self.zapysy = []

    def tearDown(self):
        self.tmp.cleanup()

    def vyklyk(self, nazva, vkhid, vyvid, pomylka=False, blokom=True):
        n = f"toolu_{len(self.zapysy)}"
        self.zapysy.append({"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "text", "text": "…"}, {"type": "tool_use", "id": n, "name": nazva, "input": vkhid}]}})
        self.zapysy.append({"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": n, "is_error": pomylka, "content": [{"type": "text", "text": vyvid}] if blokom else vyvid}]}})

    def dokument(self, shliakh, tekst, data="2026-12-27T01:00:00Z", **kw):
        self.vyklyk("Projects", {"method": "project_read", "path": shliakh}, json.dumps(
            {"method": "project_read", "path": shliakh, "content": tekst, "created_at": "2026-12-01T00:00:00Z", "updated_at": data}, ensure_ascii=False), **kw)

    @staticmethod
    def blok(shliakh, tekst, rozmir=None):
        return (f"=== {shliakh} ===\n[updated: 2026-12-15T09:11:47+00:00] [size: {rozmir or len(tekst.encode())} of 49152 bytes — 1 free] "
                f"[version: 18c6b7550057] (pass as if_version on your next write)\n{tekst}")

    def run_(self, *dodatkovo):
        self.zh.parent.mkdir(parents=True, exist_ok=True)
        zapysaty(self.zh, '{"type":"summary"}\n"рядок"\n' + "".join(json.dumps(z, ensure_ascii=False) + "\n" for z in self.zapysy) + '{"type":"user","mess')
        return tykho(None, "z-zhurnalu", "--zhurnal", str(self.zh), "--staging", str(self.st), *dodatkovo)

    def test_dokumenty_doslivno(self):
        tekst = "# План\n\n=== /profile.md ===\n«лапки» \\| \"x\"\t\n\n\n"
        self.dokument("claude/План.md", "стара версія", "2026-12-26T01:00:00Z")
        self.dokument("claude/План.md", tekst)
        self.dokument("claude/Рядком.md", "без нового рядка в кінці", blokom=False)
        self.vyklyk("Projects", {"method": "project_info"}, json.dumps({"method": "project_info", "name": "СДІ", "instructions": "1.", "docs": [
            {"path": "claude/План.md", "created_at": "2026-12-01T00:00:00Z", "updated_at": "2026-12-27T01:00:00Z"},
            {"path": "claude/Рядком.md", "created_at": "2026-12-02T00:00:00Z"}]}) + "\n\n<system-reminder>примітка</system-reminder>")
        kod, vyvid = self.run_()
        self.assertEqual(kod, 0, vyvid)
        self.assertEqual((self.st / "dokumenty" / "claude" / "План.md").read_bytes(), tekst.encode())
        self.assertEqual((self.st / "dokumenty" / "claude" / "Рядком.md").read_bytes(), "без нового рядка в кінці".encode())
        self.assertEqual(json.loads((self.st / "dokumenty_onovleno.json").read_text())["claude/План.md"], "2026-12-27T01:00:00Z")
        self.assertEqual(sb.daty_dokumentiv(json.loads((self.st / "proekt.json").read_text())),
                         {"claude/План.md": "2026-12-27T01:00:00Z", "claude/Рядком.md": "2026-12-02T00:00:00Z"})
        self.assertNotIn("лапки", vyvid, "вмісту в консолі не показує")

    def test_zminene_pislia_chytannia(self):
        self.dokument("claude/План.md", "a")
        self.assertEqual(self.run_()[0], 0)
        self.vyklyk("Projects", {"method": "project_write", "path": "claude/План.md", "edits": "…"}, "{}")
        self.vyklyk("mcp__memory__memory_read", {"path": "/a.md"}, self.blok("/a.md", "- a\n"))
        self.vyklyk("mcp__memory__memory_append", {"path": "/a.md", "content": "b"}, "ok")
        kod, vyvid = self.run_()
        self.assertEqual(kod, 1)
        self.assertIn("claude/План.md: змінено після читання", vyvid)
        self.assertFalse((self.st / "dokumenty" / "claude" / "План.md").exists())
        self.assertFalse((self.st / "pamiat" / "a.md").exists())
        self.dokument("claude/План.md", "b")
        self.vyklyk("mcp__memory__memory_read", {"path": ["/a.md"]}, self.blok("/a.md", "- a\nb\n"))
        self.assertEqual(self.run_()[0], 0)
        self.assertEqual((self.st / "dokumenty" / "claude" / "План.md").read_text(), "b")

    def test_nevdali_vyklyky(self):
        self.dokument("claude/План.md", "Error", pomylka=True)
        self.vyklyk("Projects", {"method": "project_read", "path": "claude/Б.md"}, "не JSON")
        self.vyklyk("Bash", {"command": "cat"}, json.dumps({"path": "claude/В.md", "content": "чуже"}))
        kod, vyvid = self.run_()
        self.assertEqual(kod, 1)
        self.assertIn("claude/Б.md: вивід не є JSON-об'єктом", vyvid)
        self.assertFalse((self.st / "dokumenty").exists())

    def test_pamiat(self):
        a, b = "---\nname: a\n---\n=== /b.md ===\n- рядок\n", "---\nname: b\n---\n- б\n"
        self.vyklyk("mcp__memory__memory_read", {"path": ["/projects/u/a.md", "/b.md", "/nema.md"]},
                    self.blok("/projects/u/a.md", a, len(a.encode()) - 1) + "\n=== /nema.md ===\n[error: not found in memory — x]\n\n" + self.blok("/b.md", b))
        odyn = self.blok("/c.md", "- c\n").split("\n", 1)[1].rstrip("\n")  # один шлях рядком — без заголовка; size — з новим рядком або без
        self.vyklyk("mcp__memory__memory_read", {"path": "/c.md"}, odyn.replace("[size: 4 ", "[size: 3 "))
        kod, vyvid = self.run_()
        self.assertEqual(kod, 1)
        self.assertIn("/nema.md: error: not found in memory", vyvid)
        self.assertEqual((self.st / "pamiat" / "c.md").read_text(encoding="utf-8"), "- c\n")
        self.assertEqual((self.st / "pamiat" / "projects" / "u" / "a.md").read_text(encoding="utf-8"), a)
        self.assertEqual((self.st / "pamiat" / "b.md").read_text(encoding="utf-8"), b)

    def test_pamiat_obrizana(self):
        self.vyklyk("mcp__memory__memory_read", {"path": "/a.md"}, self.blok("/a.md", "- початок\n", 21))
        kod, vyvid = self.run_()
        self.assertEqual(kod, 1)
        self.assertIn("текст не відповідає size", vyvid)
        self.assertFalse((self.st / "pamiat").exists())

    def zavdannia(self, i, prompt="Промт\nдругий рядок"):
        return {"id": f"trig_{i}", "name": f"З{i}", "updated_at": "2026-12-27", "derived_state": {"model": "m", "prompt": prompt},
                "notifications": {"channel": {"push": True, "email": False}}}

    def storinka(self, zavdannia, dali=None, **vkhid):
        self.vyklyk("mcp__claude-code-remote__list_triggers", {"limit": 2, **vkhid},
                    json.dumps({"data": zavdannia, "has_more": bool(dali), "next_cursor": dali or ""}, ensure_ascii=False))

    def test_list_triggers_storinky(self):
        self.storinka([self.zavdannia(9)], enabled=False)  # з фільтром — не повний перелік
        self.storinka([self.zavdannia(1), self.zavdannia(2)], "c1")
        kod, vyvid = self.run_()
        self.assertEqual(kod, 1)
        self.assertIn("прочитано не всі сторінки", vyvid)
        self.assertFalse((self.st / "zavdannia.json").exists())
        self.storinka([self.zavdannia(3, "")], cursor="c1")
        self.assertEqual(self.run_()[0], 0)
        zav = json.loads((self.st / "zavdannia.json").read_text(encoding="utf-8"))
        self.assertEqual([z["id"] for z in zav], ["trig_1", "trig_2", "trig_3"])
        self.assertNotIn("prompt", zav[0]["derived_state"])
        self.assertEqual(list(zav[0]["notifications"]["channel"]), ["push", "email"], "порядок ключів збережено")
        self.assertEqual((self.st / zav[0]["prompt_file"]).read_text(encoding="utf-8"), "Промт\nдругий рядок\n")
        self.assertNotIn("prompt_file", zav[2])
        self.vyklyk("mcp__claude-code-remote__update_trigger", {"trigger_id": "trig_1"}, "{}")
        kod, vyvid = self.run_()
        self.assertEqual(kod, 1)
        self.assertIn("list_triggers: змінено після читання", vyvid)

    def test_instruktsiia_i_perelik_pamiati(self):
        """1.5.0 (№ 522): вивід memory_list — як у сесії 27.12.2026."""
        r = "{}  ({} bytes, updated 2026-12-1{}T09:11:47.184815+00:00)"
        self.vyklyk("Projects", {"method": "project_info"}, json.dumps({"name": "СДІ", "instructions": "1. «Правило».\n| a |\n", "docs": []}, ensure_ascii=False))
        self.vyklyk("mcp__memory__memory_list", {"path_prefix": "/areas"}, r.format("/areas/x.md", 1, 1))
        self.vyklyk("mcp__memory__memory_list", {}, r.format("/a.md", 10, 1) + "\n" + r.format("/b.md", 20, 2) + "\n(more results: cursor)")
        kod, vyvid = self.run_()
        self.assertEqual(kod, 1)
        self.assertIn("memory_list: перелік неповний", vyvid)
        self.assertFalse((self.st / "pamiat_perelik.json").exists())
        self.assertEqual((self.st / "instruktsiia.md").read_text(encoding="utf-8"), "1. «Правило».\n| a |\n")
        self.vyklyk("mcp__memory__memory_list", {"cursor": "/b.md"}, r.format("/c.md", 30, 3))
        kod, vyvid = self.run_()
        self.assertEqual(kod, 0, vyvid)
        self.assertEqual(json.loads((self.st / "pamiat_perelik.json").read_text()), [
            {"path": f"/{n}.md", "size": s, "updated": f"2026-12-1{i}T09:11:47.184815+00:00"} for n, s, i in (("a", 10, 1), ("b", 20, 2), ("c", 30, 3))])
        self.vyklyk("mcp__memory__memory_append", {"path": "/a.md"}, "ok")
        kod, vyvid = self.run_()
        self.assertEqual(kod, 1)
        self.assertIn("memory_list: змінено після читання", vyvid)

    def test_vynesenyi_u_fail(self):
        teka = self.zh.with_suffix("") / "tool-results"
        povnyi = json.dumps({"method": "project_read", "path": "claude/В.md", "content": "великий", "updated_at": "2026-12-27T01:00:00Z"}, ensure_ascii=False)
        zapysaty(teka / "a.txt", povnyi)
        zapysaty(teka / "b.txt", json.dumps([{"type": "text", "text": povnyi.replace("В.md", "Г.md")}], ensure_ascii=False))
        zapysaty(self.t / "chuzhyi.txt", povnyi.replace("В.md", "Ґ.md"))
        vk = {"method": "project_read"}
        self.vyklyk("Projects", {**vk, "path": "claude/В.md"}, f"<persisted-output>\nOutput too large (57.0KB). Full output saved to: {teka / 'a.txt'}\n\nPreview (first 2KB):\n{{\"meth")
        self.vyklyk("Projects", {**vk, "path": "claude/Г.md"}, f"Error: result (60,000 characters) exceeds maximum allowed tokens. Output has been saved to {teka / 'b.txt'}.\nFormat: JSON")
        self.vyklyk("Projects", {**vk, "path": "claude/Ґ.md"}, f"<persisted-output>\nFull output saved to: {self.t / 'chuzhyi.txt'}\n")
        kod, vyvid = self.run_()
        self.assertEqual(kod, 1)
        self.assertIn("claude/Ґ.md: повного тексту немає в теці виводів сесії", vyvid)
        self.assertEqual(sorted(p.name for p in (self.st / "dokumenty" / "claude").iterdir()), ["В.md", "Г.md"])

    def test_plan_nazyvaie_brak(self):
        plan = self.t / "plan.json"
        zapysaty(plan, json.dumps({"pamiat": ["/a.md"], "zavdannia": [], "dokumenty": ["claude/План.md"]}, ensure_ascii=False))
        self.dokument("claude/План.md", "a")
        self.vyklyk("Projects", {"method": "project_read", "path": "claude/Поза_планом.md"}, "збій")
        kod, vyvid = self.run_("--plan", str(plan))
        self.assertEqual(kod, 1)
        self.assertIn("За планом бракує: 1\n  пам'ять /a.md", vyvid)
        self.vyklyk("mcp__memory__memory_read", {"path": "/a.md"}, self.blok("/a.md", "- a\n"))
        self.assertEqual(self.run_("--plan", str(plan))[0], 0)

    def test_nebezpechnyi_shliakh(self):
        self.dokument("claude/../../x.md", "a")
        with self.assertRaises(ValueError):
            self.run_()

    def test_lyshe_svii_zhurnal(self):
        zapysaty(self.zh, "")
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": "sesiia-1"}):
            self.assertEqual(sb.znaity_zhurnal(self.t / "projects"), self.zh)
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": "insha"}):
            self.assertIsNone(sb.znaity_zhurnal(self.t / "projects"))
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
            sb.main(["z-zhurnalu", "--staging", str(self.st), "--zhurnal", str(self.t / "nema.jsonl")])
        self.assertEqual(e.exception.code, 2)


class TestPerelikRepozytoriiv(unittest.TestCase):
    """github: перелік без list_repos — зі звіту NAS; попередній знімок — лише якщо живих джерел немає (20.12.2026)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = pathlib.Path(self.tmp.name)
        zapysaty(self.t / "sdi-backup" / "nas" / "stan.json", json.dumps({"chas": "2099-01-01T00:00:00+00:00", "dzerkalo": {
            "head": {"o/A-Repo": "abc", "o/b": "def"}, "z_pomylkoiu": ["o/c"]}}))
        zapysaty(self.t / "sdi-backup" / "github" / "repozytorii.json", json.dumps({"repos": [
            {"full_name": "o/a-repo", "visibility": "private"}, {"full_name": "o/staryi", "visibility": "public"}]}))

    def tearDown(self):
        self.tmp.cleanup()

    def arg(self, **kw):
        import argparse
        d = {"repozytorii": None, "repos": None, "nas_stan": None, "poperednii": None}
        d.update(kw)
        return argparse.Namespace(**d)

    def test_bez_list_repos_z_nas(self):
        perelik, uvaha = sb.zibraty_perelik(self.arg(repozytorii=str(self.t / "nema.json"),
                                                     nas_stan=str(self.t / "sdi-backup" / "nas" / "stan.json"),
                                                     poperednii=str(self.t / "sdi-backup")))
        self.assertEqual(sorted(z["imia"] for z in perelik.values()), ["o/A-Repo", "o/b", "o/c"])
        self.assertEqual(perelik["o/a-repo"]["visibility"], "private")  # видимість — з попереднього знімка
        self.assertTrue(any("o/staryi" in u for u in uvaha))  # зниклий з живого переліку — попередження, не джерело

    def test_list_repos_i_nas_bez_dubliv(self):
        zapysaty(self.t / "lr.json", json.dumps({"repos": [{"full_name": "o/a-repo", "visibility": "private"},
                                                           {"full_name": "o/novyi", "visibility": "private"}]}))
        perelik, _ = sb.zibraty_perelik(self.arg(repozytorii=str(self.t / "lr.json"),
                                                 nas_stan=str(self.t / "sdi-backup" / "nas" / "stan.json")))
        self.assertEqual(len(perelik), 4)
        self.assertEqual(perelik["o/a-repo"]["imia"], "o/A-Repo")  # написання власника — з NAS
        self.assertEqual(perelik["o/a-repo"]["dzherela"], ["NAS", "list_repos"])

    def test_lyshe_poperednii(self):
        perelik, uvaha = sb.zibraty_perelik(self.arg(nas_stan=str(self.t / "nema" / "stan.json"),
                                                     poperednii=str(self.t / "sdi-backup")))
        self.assertEqual(sorted(perelik), ["o/a-repo", "o/staryi"])
        self.assertTrue(any("попереднього знімка" in u for u in uvaha))


class TestPozaZnimkom(Seredovyshche):
    def test_ruchne_i_nas_ne_v_sumakh(self):
        self.zibraty()
        zapysaty(self.znimok / "ruchne" / "nas.md", "довідка власника\n")
        zapysaty(self.znimok / "nas" / "stan.json", "{}\n")
        self.zibraty()
        sumy = (self.znimok / "SHA256SUMS.txt").read_text(encoding="utf-8")
        self.assertNotIn("ruchne/", sumy)
        self.assertNotIn("nas/", sumy)
        self.assertNotIn("nas/stan.json", (self.znimok / "ZMINY.md").read_text(encoding="utf-8"))
        zapysaty(self.znimok / "nas" / "stan.json", '{"chas": "2026-12-16"}\n')  # NAS оновив звіт між знімками
        _, vyvid = tykho(None, "perevirka", "--znimok", str(self.znimok))
        self.assertIn("Цілісність знімка: гаразд", vyvid)
        self.assertTrue((self.znimok / "ruchne" / "nas.md").exists())


class TestNasZvit(unittest.TestCase):
    def test_maskuvannia(self):
        t = nz.maskuvaty("TOKEN=ghp_abcdefghijklmnopqrstuvwx1234 x\n"
                         '{"password": "s3cr3t!", "token": "/Volume1/npa/.token_x"}\n'
                         "Authorization: Bearer abc.def\nhttps://user:pa55@host/x\napi_key: QWERTY12345")
        for taiemne in ("abcdefghijklmnop", "s3cr3t", "abc.def", "pa55", "QWERTY"):
            self.assertNotIn(taiemne, t)
        self.assertIn('"/Volume1/npa/.token_x"', t)  # шлях до файлу токена — не секрет
        self.assertTrue(nz.zaboroneno(".token_dzerkalo_user") and nz.zaboroneno("app.env") and not nz.zaboroneno("Dockerfile"))

    def test_zibraty_sukhyi(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t)
            dz = t / "github"
            zapysaty(dz / "_stan.json", json.dumps({"versiia": "1.1.0", "pomylok": 1, "repozytorii": {
                "o/a": {"head": "abc1230000000000000000000000000000000000", "rozmir_mb": 1.5, "fsck": "ok"},
                "o/b": {"pomylka": "HTTP 403"}}}))
            (dz / "_bundli" / "2026-12").mkdir(parents=True)
            zapysaty(t / "npa" / "zhurnal.txt", "рядок 1\ntoken=ghp_abcdefghijklmnopqrstuvwx1234\n")
            zapysaty(t / "npa" / "obraz" / "Dockerfile", "FROM python:3.12-alpine\n")
            zapysaty(t / "npa" / ".token_x", "секрет")
            zapysaty(t / "npa" / "kfg.json", '{"teka": "/x"}')
            k = {"dzerkalo": {"teka": str(dz), "dniv": 2},
                 "zhurnaly": [{"nazva": "НПА", "shliakh": str(t / "npa" / "zhurnal.txt"), "dniv": 1},
                              {"nazva": "Немає", "shliakh": str(t / "nema.txt"), "dniv": 1}],
                 "fajly": [str(t / "npa" / "kfg.json"), str(t / "npa" / ".token_x")],
                 "poshuk": {"teky": [str(t / "npa")], "glybyna": 3}, "tokeny": [str(t / "npa" / ".token*")],
                 "docker": str(t / "nema_dockera")}
            stan, fajly = nz.zibraty(k)
            self.assertEqual(stan["dzerkalo"]["repozytorii"], 2)
            self.assertEqual(stan["dzerkalo"]["z_pomylkoiu"], ["o/b"])
            self.assertEqual(stan["dzerkalo"]["bundli"], ["2026-12"])
            self.assertEqual(stan["dzerkalo"]["spysok"], ["o/a", "o/b"])
            self.assertTrue(any("помилок 1" in p for p in stan["problemy"]))
            self.assertTrue(any("Немає" in p for p in stan["problemy"]))
            self.assertNotIn("abcdefghijklmnop", json.dumps(stan, ensure_ascii=False))
            imena = " ".join(fajly)
            self.assertIn("Dockerfile", imena)
            self.assertIn("kfg.json", imena)
            self.assertNotIn(".token_x", imena)  # файл токена не копіюється навіть із переліку
            self.assertNotIn("секрет", "".join(fajly.values()))
            self.assertIn(".token_x", fajly["tokeny.json"])  # лише назва, права, дата
            self.assertTrue(stan["chas"].endswith("+00:00"))
            stan2, fajly2 = nz.zibraty(dict(k, na_khosti=False, host="TNAS"))
            self.assertEqual((stan2["host"], stan2["zapusk"]), ("TNAS", "konteiner"))
            self.assertNotIn("crontab.txt", fajly2)
            self.assertFalse(any("crontab" in p for p in stan2["problemy"]))

    def test_porozhnii_repozytorii_u_pereliku(self):
        """Новий порожній репозиторій (без коміту) — у spysok і porozhni звіту і в переліку знімка (nas_zvit 1.3.0)."""
        sha = "0123456789abcdef0123456789abcdef01234567"
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t)
            dz = t / "github"
            zapysaty(dz / "_stan.json", json.dumps({"versiia": "1.1.0", "pomylok": 0, "repozytorii": {
                "o/povnyi": {"head": sha, "rozmir_mb": 1.0, "fsck": "ok"},
                "o/novyi": {"head": "", "rozmir_mb": 0.0, "fsck": "ok"},        # git rev-parse без виводу
                "o/novyi2": {"head": "HEAD", "rozmir_mb": 0.0, "fsck": "ok"}}}))  # git rev-parse повертає «HEAD»
            (dz / "_bundli" / "2026-12").mkdir(parents=True)
            stan, _ = nz.zibraty({"dzerkalo": {"teka": str(dz), "dniv": 2}, "docker": str(t / "nema_dockera")})
            d = stan["dzerkalo"]
            self.assertEqual(d["spysok"], ["o/novyi", "o/novyi2", "o/povnyi"])
            self.assertEqual(d["porozhni"], ["o/novyi", "o/novyi2"])
            self.assertNotIn("o/novyi", d["head"])  # head, як і раніше, — лише непорожні значення
            self.assertFalse(any("порожн" in p for p in stan["problemy"]))  # лише інформація, не проблема
            zapysaty(t / "nas" / "stan.json", json.dumps(stan, ensure_ascii=False))
            imena, _ = sb.repozytorii_z_nas(str(t / "nas" / "stan.json"))
            self.assertEqual(imena, ["o/novyi", "o/novyi2", "o/povnyi"])

    def test_konteinery_stan(self):
        dok = {"konteinery": [
            {"imia": "sdi-runner", "stan": "running", "perezapusk": "unless-stopped"},
            {"imia": "sdi-nas-runner", "stan": "exited", "perezapusk": "unless-stopped"},
            {"imia": "github-zapusk", "stan": "restarting", "perezapusk": "always"},
            {"imia": "staryi", "stan": "exited", "perezapusk": "no"},          # зупинено свідомо — не проблема
        ]}
        problemy = []
        stan = nz.konteinery_stan({"konteinery": ["sdi-runner", "sdi-dzerkalo"]}, dok, problemy)
        self.assertEqual(stan["sdi-nas-runner"], "exited")
        tekst = " | ".join(problemy)
        self.assertIn("sdi-nas-runner: стан exited", tekst)
        self.assertIn("github-zapusk: стан restarting", tekst)
        self.assertIn("sdi-dzerkalo: немає на NAS", tekst)
        self.assertNotIn("staryi", tekst)
        self.assertNotIn("sdi-runner:", tekst)
        self.assertEqual(nz.konteinery_stan({"konteinery": ["x"]}, {"nedostupno": "docker не знайдено"}, []), {})

    def test_nadislaty_povtor_i_vydalennia(self):
        vyklyky, stan_ref = [], {"n": 0}

        def falshyvyi(metod, shliakh, tok, dani=None):
            vyklyky.append((metod, shliakh, dani))
            if metod == "GET" and "/git/ref/" in shliakh:
                return 200, {"object": {"sha": "b%d" % stan_ref["n"]}}
            if metod == "GET" and "/git/commits/" in shliakh:
                return 200, {"tree": {"sha": "t0"}}
            if metod == "GET" and "/git/trees/" in shliakh:
                return 200, {"tree": [{"path": "nas/stan.json", "type": "blob"}, {"path": "nas/konfihuratsiia/staryi.txt", "type": "blob"},
                                      {"path": "MANIFEST.json", "type": "blob"}]}
            if metod == "POST" and shliakh.endswith("/git/trees"):
                return 201, {"sha": "t1"}
            if metod == "POST" and shliakh.endswith("/git/commits"):
                return 201, {"sha": "c%d" % stan_ref["n"]}
            if metod == "PATCH":
                stan_ref["n"] += 1
                return (422, {"message": "not fast forward"}) if stan_ref["n"] == 1 else (200, {})
            raise AssertionError(shliakh)
        stary, nz.zapyt = nz.zapyt, falshyvyi
        stary_son, nz.time.sleep = nz.time.sleep, lambda s: None
        try:
            sha, n, vyd = nz.nadislaty({"repo": "o/sdi-backup"}, "t", {"chas": "2026-12-16T03:20:00+00:00", "problemy": [],
                                                                      "dzerkalo": {"repozytorii": 24, "pomylok": 0}},
                                       {"crontab.txt": "17 3 * * * x\n"})
        finally:
            nz.zapyt, nz.time.sleep = stary, stary_son
        self.assertEqual((sha, n, vyd), ("c1", 2, 1))
        derevo = [d for m, s, d in vyklyky if m == "POST" and s.endswith("/git/trees")][-1]
        shliakhy = {e["path"]: e for e in derevo["tree"]}
        self.assertIsNone(shliakhy["nas/konfihuratsiia/staryi.txt"]["sha"])  # зниклий файл прибрано
        self.assertNotIn("MANIFEST.json", shliakhy)  # поза nas/ нічого не чіпає
        self.assertTrue(all(d["force"] is False for m, s, d in vyklyky if m == "PATCH"))


class TestDzerkaloPorozhnii(unittest.TestCase):
    """nas_dzerkalo.py 1.2.0: порожній репозиторій без коміту — head "", а не «HEAD»; bundle не робиться."""

    def test_porozhnii_bez_head(self):
        import os
        import stat as st
        import subprocess
        from unittest import mock
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t)
            dzherelo = t / "src"
            subprocess.run(["git", "init", "-q", "--bare", str(dzherelo / "o" / "porozhnii.git")], check=True)
            tok = t / ".token"
            tok.write_text("x", encoding="utf-8")
            tok.chmod(st.S_IRUSR | st.S_IWUSR)
            kfg = t / "kfg.json"
            kfg.write_text(json.dumps({"teka": str(t / "dz"), "tokeny": {"o": str(tok)}, "bundli": {"lyshyty": 3}}),
                           encoding="utf-8")
            # https://github.com/… → локальна тека (без мережі); додаємо до наявних GIT_CONFIG_* середовища
            n = int(os.environ.get("GIT_CONFIG_COUNT", "0"))
            seredovyshche = {"GIT_CONFIG_COUNT": str(n + 1), f"GIT_CONFIG_KEY_{n}": f"url.{dzherelo.as_uri()}/.insteadOf",
                             f"GIT_CONFIG_VALUE_{n}": "https://github.com/"}
            with mock.patch.dict(os.environ, seredovyshche), mock.patch.object(nd, "repozytorii", return_value=["o/porozhnii"]), \
                    mock.patch.object(sys, "argv", ["nas_dzerkalo.py", "--konfih", str(kfg)]), \
                    contextlib.redirect_stdout(io.StringIO()):
                kod = nd.main()
            stan = json.loads((t / "dz" / "_stan.json").read_text(encoding="utf-8"))
            self.assertEqual(kod, 0)
            self.assertEqual(stan["repozytorii"]["o/porozhnii"]["head"], "")
            self.assertEqual(stan["pomylok"], 0)  # bundle порожнього пропущено, а не помилка
            self.assertIn("порожній (без коміту)", (t / "dz" / "_zhurnal.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
