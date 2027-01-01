"""Офлайн-тести skil/pered_push.py: два «чати» (клони) одного репозиторію змінюють його паралельно.

Автор: В'ячеслав Плескач. 19.12.2026. Без мережі: «GitHub» — локальний голий репозиторій.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

SKIL = pathlib.Path(__file__).resolve().parent.parent / "skil"
JA = ("В'ячеслав Плескач", "viacheslavpleskach-cpu@users.noreply.github.com")


def run(cwd, *args, check=True):
    r = subprocess.run(list(args), cwd=cwd, capture_output=True, text=True)
    if check and r.returncode:
        raise AssertionError(f"{args}: {r.stdout}{r.stderr}")
    return r


def g(cwd, *args, check=True):
    return run(cwd, "git", *args, check=check).stdout


class PeredPush(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.remote = self.tmp / "remote.git"
        g(self.tmp, "init", "-q", "--bare", "-b", "main", str(self.remote))
        init = self.tmp / "init"
        init.mkdir()
        g(init, "init", "-q", "-b", "main")
        self.avtor(init)
        (init / "skil").mkdir()
        for f in ("versiia.py", "pered_push.py"):
            shutil.copy(SKIL / f, init / "skil" / f)
        (init / ".claude-plugin").mkdir()
        (init / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "sdi-tools", "version": "1.0.0"}) + "\n", encoding="utf-8")
        (init / "skills" / "a").mkdir(parents=True)
        (init / "skills" / "a" / "SKILL.md").write_text("# A\n\nВерсія плагіна sdi-tools: 1.0.0 (01.12.2026).\n\nТекст.\n", encoding="utf-8")
        (init / "CHANGELOG.md").write_text("# Журнал\n\n## 19.12.2026\n\n- Плагін 1.0.0. Початок.\n", encoding="utf-8")
        (init / "x.py").write_text("a = 1\nb = 2\nc = 3\n", encoding="utf-8")
        (init / "y.py").write_text("y = 1\n", encoding="utf-8")
        g(init, "add", "-A")
        g(init, "commit", "-q", "-m", "початок")
        g(init, "remote", "add", "origin", str(self.remote))
        g(init, "push", "-q", "origin", "main")
        self.a = self.klon("a")
        self.b = self.klon("b")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def avtor(self, d, imia=JA[0], posh=JA[1]):
        g(d, "config", "user.name", imia)
        g(d, "config", "user.email", posh)

    def klon(self, n):
        d = self.tmp / n
        g(self.tmp, "clone", "-q", str(self.remote), str(d))
        self.avtor(d)
        run(d, sys.executable, "-I", "skil/pered_push.py", "pochatok")
        return d

    def zmina(self, d, faily, zhurnal, krok="patch", msg="зміна"):
        for f, t in faily.items():
            (d / f).write_text(t, encoding="utf-8")
        run(d, sys.executable, "-I", "skil/versiia.py", krok)
        v = json.loads((d / ".claude-plugin" / "plugin.json").read_text())["version"]
        p = d / "CHANGELOG.md"
        p.write_text(p.read_text(encoding="utf-8").replace("## 19.12.2026\n\n", f"## 19.12.2026\n\n- Плагін {v}. {zhurnal}\n", 1), encoding="utf-8")
        g(d, "add", "-A")
        g(d, "commit", "-q", "-m", msg)
        return v

    def pp(self, d):
        return run(d, sys.executable, "-I", "skil/pered_push.py", check=False)

    def test_bez_chuzhykh_zmin(self):
        self.zmina(self.a, {"x.py": "a = 10\nb = 2\nc = 3\n"}, "свій запис")
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Можна push", r.stdout)

    def test_chas_i_spilni_faily(self):
        # 1.5: після коду 0 — час перевірки, коміт main і файли, змінені і своїми комітами, і іншими (злито чисто)
        self.zmina(self.b, {"x.py": "a = 1\nb = 2\nc = 30\n"}, "чужий")
        g(self.b, "push", "-q", "origin", "main")
        self.zmina(self.a, {"x.py": "a = 10\nb = 2\nc = 3\n"}, "свій")
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        main = g(self.a, "rev-parse", "--short=7", "origin/main").strip()
        self.assertRegex(r.stdout, r"перевірено \d\d\.\d\d\.\d{4} \d\d:\d\d .* на origin/main " + main)
        self.assertIn("іншими після початку роботи (злито, зміни main збережено): x.py", r.stdout)

    def test_paralelna_versiia(self):
        # чат B відправив 1.0.1 раніше; чат A теж підняв до 1.0.1 від тієї самої бази
        self.zmina(self.b, {"y.py": "y = 2\n"}, "чужий запис")
        g(self.b, "push", "-q", "origin", "main")
        self.zmina(self.a, {"x.py": "a = 10\nb = 2\nc = 3\n"}, "свій запис")
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(json.loads((self.a / ".claude-plugin" / "plugin.json").read_text())["version"], "1.0.2")
        zh = (self.a / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("- Плагін 1.0.2. свій запис", zh)
        self.assertIn("- Плагін 1.0.1. чужий запис", zh)
        self.assertLess(zh.index("1.0.2. свій"), zh.index("1.0.1. чужий"))
        self.assertIn("1.0.2", (self.a / "skills/a/SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual((self.a / "y.py").read_text(), "y = 2\n")
        self.assertEqual(g(self.a, "status", "--porcelain"), "")
        self.assertEqual(g(self.a, "rev-list", "--count", "origin/main..HEAD").strip(), "1")

    def test_krok_pislia_dvokh_perenesen(self):
        # 1.9 (№ 427): main зрушив двічі — крок своєї версії (patch чи minor) лишається тим самим
        def chuzhyi(n, krok):
            g(self.b, "pull", "-q", "--rebase", "origin", "main")
            self.zmina(self.b, {"y.py": f"y = {n}\n"}, f"чужий {n}", krok=krok)
            g(self.b, "push", "-q", "origin", "main")
        for svii, ochikuvani in (("patch", ("1.1.1", "1.2.1", "1.2.2")), ("minor", ("2.1.0", "2.2.0", "2.3.0"))):
            with self.subTest(krok=svii):
                d = self.klon("c_" + svii)
                self.zmina(d, {"x.py": f"a = '{svii}'\nb = 2\nc = 3\n"}, f"свій {svii}", krok=svii)
                for n, (krok, nova) in enumerate(zip((("minor", "minor", "patch") if svii == "patch" else ("major", "minor", "minor")), ochikuvani)):
                    chuzhyi(f"'{svii}{n}'", krok)
                    r = self.pp(d)
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    v = json.loads((d / ".claude-plugin" / "plugin.json").read_text())["version"]
                    self.assertEqual(v, nova, r.stdout)
                    self.assertIn(f"- Плагін {nova}. свій {svii}", (d / "CHANGELOG.md").read_text(encoding="utf-8"))

    def test_nomer_u_povidomlenni_komitu(self):
        # 1.6: версію піднято заново від main — новий номер і в повідомленні коміту
        self.zmina(self.b, {"y.py": "y = 2\n"}, "чужий запис")
        g(self.b, "push", "-q", "origin", "main")
        self.zmina(self.a, {"x.py": "a = 10\nb = 2\nc = 3\n"}, "свій запис", msg="Плагін 1.0.1: свій запис (не 1.0.10)")
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(g(self.a, "log", "-1", "--format=%s").strip(), "Плагін 1.0.2: свій запис (не 1.0.10)")
        self.assertIn("у повідомленні коміту", r.stdout)

    def test_spravzhnii_konflikt(self):
        self.zmina(self.b, {"x.py": "a = 2\nb = 2\nc = 3\n"}, "чужий")
        g(self.b, "push", "-q", "origin", "main")
        self.zmina(self.a, {"x.py": "a = 3\nb = 2\nc = 3\n"}, "свій")
        do = g(self.a, "rev-parse", "HEAD")
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("x.py", r.stdout)
        self.assertEqual(g(self.a, "rev-parse", "HEAD"), do)  # rebase скасовано

    def test_kopiia_poverkh_main(self):
        stara = (self.a / "x.py").read_text()
        self.zmina(self.b, {"x.py": "a = 1\nb = 2\nc = 30\n"}, "чужий", msg="чужий коміт")
        g(self.b, "push", "-q", "origin", "main")
        # чат A забрав свіжий main і скопіював поверх свою версію файла, зроблену зі старого
        g(self.a, "pull", "-q", "--rebase", "origin", "main")
        self.zmina(self.a, {"x.py": stara.replace("a = 1", "a = 10")}, "свій")
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("x.py", r.stdout)
        self.assertIn("чужий коміт", r.stdout.split("Коміти main")[-1])

    SKRYPT = '"""Скрипт.\nВерсія 1.0.0 (19.12.2026).\n"""\nVERSION = \'1.0.0\'\n\n\ndef f():\n    return 1\n'

    def test_versiia_skryptu_dvoma_chatamy(self):
        # 1.2: обидва чати піднімають версію того самого скрипта; A свідомо розв'язав конфлікт (своя версія новіша)
        for d in (self.a, self.b):
            g(d, "pull", "-q", "origin", "main")
        self.zmina(self.a, {"z.py": self.SKRYPT}, "скрипт", msg="скрипт")
        g(self.a, "push", "-q", "origin", "main")
        run(self.a, sys.executable, "-I", "skil/pered_push.py", "pochatok")
        g(self.b, "pull", "-q", "origin", "main")
        run(self.b, sys.executable, "-I", "skil/pered_push.py", "pochatok")
        b_t = self.SKRYPT.replace("Версія 1.0.0", "Версія 1.1.0 (19.12.2026): б.\nВерсія 1.0.0").replace("'1.0.0'", "'1.1.0'") \
            + "\n\ndef g():\n    return 2\n"
        self.zmina(self.b, {"z.py": b_t}, "чужий скрипт 1.1.0", msg="чужий скрипт")
        g(self.b, "push", "-q", "origin", "main")
        # A забрав main і поклав поверх свою версію: рядки main на місці, свій опис — окремим рядком, VERSION — свій
        g(self.a, "pull", "-q", "--rebase", "origin", "main")
        a_t = b_t.replace("Версія 1.1.0 (19.12.2026): б.", "Версія 1.2.0 (20.12.2026): а.\nВерсія 1.1.0 (19.12.2026): б.") \
            .replace("'1.1.0'", "'1.2.0'").replace("    return 1\n", "    return 1\n\n\ndef h():\n    return 3\n")
        self.zmina(self.a, {"z.py": a_t}, "свій скрипт 1.2.0")
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # а копія без змін main (немає def g і рядка «б.») — і далі код 2, попри версії
        g(self.a, "reset", "-q", "--hard", "origin/main")
        stara = self.SKRYPT.replace("Версія 1.0.0", "Версія 1.2.0 (20.12.2026): а.\nВерсія 1.0.0").replace("'1.0.0'", "'1.2.0'")
        self.zmina(self.a, {"z.py": stara}, "копія")
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("z.py", r.stdout)

    def test_versiia_VERSIA(self):
        # 1.4: константа VERSIA (hudoc.py) — як VERSION / VERSIIA / __version__: номер не порівнюється з main
        import importlib.util
        spec = importlib.util.spec_from_file_location("pered_push_t", SKIL / "pered_push.py")
        pp = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pp)
        norm = pp.vyd_versii_skryptu("hudoc.py")
        for konst in ("VERSIA", "VERSIIA", "VERSION", "__version__"):
            self.assertEqual(norm(f'{konst} = "0.8.1"\n'), norm(f'{konst} = "0.9.0"\n'), konst)
        self.assertNotEqual(norm('X = "0.8.1"\n'), norm('X = "0.9.0"\n'))

    def test_konstanta_i_zaholovok(self):
        # 1.7 (реєстр пропозицій, № 262): заголовок 1.0.1, а константа лишилася 1.0.0 — код 1; після виправлення — код 0
        self.zmina(self.a, {"s.py": self.SKRYPT}, "скрипт")
        self.assertEqual(self.pp(self.a).returncode, 0)
        g(self.a, "push", "-q", "origin", "HEAD:main")
        novyi = self.SKRYPT.replace("Версія 1.0.0 (19.12.2026).", "Версія 1.0.1 (20.12.2026). Версія 1.0.0 (19.12.2026).")
        self.zmina(self.a, {"s.py": novyi}, "друга")
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("s.py: у заголовку — версія 1.0.1, а VERSION = 1.0.0", r.stdout)
        (self.a / "s.py").write_text(novyi.replace("VERSION = '1.0.0'", "VERSION = '1.0.1'"), encoding="utf-8")
        g(self.a, "commit", "-q", "-a", "--amend", "--no-edit")
        self.assertEqual(self.pp(self.a).returncode, 0)

    def test_versiia_skryptu_pomylka(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("pp_262", self.a / "skil" / "pered_push.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        f = m.versiia_skryptu_pomylka
        s = lambda zah, konst: f'"""{zah}"""\nVERSIIA = "{konst}"\n'
        stare = s("Версія 1.9 (01.12.2026)", "1.9")
        for zah, konst, ye in (("Версія 1.10 (02.12.2026). Версія 1.9 (01.12.2026)", "1.9", True),      # 1.10 > 1.9
                               ("Версія 1.10 (02.12.2026). Версія 1.9 (01.12.2026)", "1.10", False),
                               ("Версія 1.10 (02.12.2026). Версія 1.9 (01.12.2026)", "1.10.0", True),   # інший запис у заголовку
                               ("Версія 1.9 (01.12.2026)", "1.10", True),                               # заголовок не доповнено
                               ("1.10 (02.12.2026): зміна. Версія 1.9 (01.12.2026)", "1.10", False),    # запис без слова «Версія»
                               ("потрібна Версія 3.11 Python. Версія 1.9 (01.12.2026)", "1.9", False)):  # чужа версія без дати
            with self.subTest(zah=zah, konst=konst):
                self.assertEqual(bool(f(stare, s(zah, konst))), ye)
        self.assertEqual(f(None, "x = 1\n"), "")                                # немає константи
        self.assertEqual(f(s("Опис", "1.0"), s("Опис", "1.1")), "")             # заголовок номерів не веде

    def test_druhyi_push_toho_zh_chatu(self):
        # 1.1: другий коміт того самого чату змінює ті самі рядки, що й його попередній push, — не «чужі зміни»
        self.zmina(self.a, {"x.py": "a = 10\nb = 2\nc = 3\n"}, "перший")
        self.assertEqual(self.pp(self.a).returncode, 0)
        g(self.a, "push", "-q", "origin", "main")
        self.zmina(self.a, {"x.py": "a = 11\nb = 2\nc = 3\n"}, "другий")
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("власний попередній push", r.stdout)

    def test_druhyi_push_i_chuzha_kopiia(self):
        # після власного push інший чат змінив файл; копіювання старої версії поверх і далі ловиться
        self.zmina(self.a, {"y.py": "y = 5\n"}, "перший")
        self.assertEqual(self.pp(self.a).returncode, 0)
        g(self.a, "push", "-q", "origin", "main")
        g(self.b, "pull", "-q", "--rebase", "origin", "main")
        stara = (self.a / "x.py").read_text()
        self.zmina(self.b, {"x.py": "a = 1\nb = 2\nc = 30\n"}, "чужий", msg="чужий коміт")
        g(self.b, "push", "-q", "origin", "main")
        g(self.a, "pull", "-q", "--rebase", "origin", "main")
        self.zmina(self.a, {"x.py": stara.replace("a = 1", "a = 10")}, "другий")
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("x.py", r.stdout)

    def test_nevidpravlenyi_ok_ne_zminiuie_bazy(self):
        # перевірка з кодом 0 без push — початок роботи не зсувається
        self.zmina(self.a, {"x.py": "a = 10\nb = 2\nc = 3\n"}, "свій")
        self.assertEqual(self.pp(self.a).returncode, 0)
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("власний попередній push", r.stdout)

    def test_testy_bez_zahalnykh_nalashtuvan_git(self):
        # 1.8: тест, що комітить без власного автора, має впасти вже тут, хоч у загальних налаштуваннях автор є
        shablon = ("import subprocess, tempfile, unittest\n\n\nclass T(unittest.TestCase):\n    def test_komit(self):\n"
                   "        with tempfile.TemporaryDirectory() as t:\n            subprocess.run(['git', 'init', '-q', t], check=True)\n{0}"
                   "            r = subprocess.run(['git', '-C', t, 'commit', '-q', '--allow-empty', '-m', 'x'])\n"
                   "            self.assertEqual(r.returncode, 0)\n")
        z_avtorom = "".join(f"            subprocess.run(['git', '-C', t, 'config', '{k}', 'x'], check=True)\n" for k in ("user.name", "user.email"))
        cfg = self.tmp / "zahalni"
        cfg.write_text("[user]\n\tname = X\n\temail = x@x\n", encoding="utf-8")
        env = {**os.environ, "GIT_CONFIG_GLOBAL": str(cfg)}
        (self.a / "tests").mkdir()
        for dodatok, kod in (("", 1), (z_avtorom, 0)):
            self.zmina(self.a, {"tests/test_t.py": shablon.format(dodatok)}, "тест")
            r = subprocess.run([sys.executable, "-I", "skil/pered_push.py", "--testy"], cwd=self.a, capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, kod, r.stdout + r.stderr)

    def test_testy_nazyvaie_vidsutni_pakety(self):
        """1.11 (№ 578): бракує пакета з tests/vymohy.txt — названо пакет і команду, і після невдачі, і після успіху."""
        (self.a / "tests").mkdir()
        vymohy = "# коментар, не пакет\npip   # є завжди, де працює цей тест\nnemaie-takoho-paketa>=1   # пояснення\n"
        test = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue({0})\n"
        for umova, vym, kod, ie in ((False, vymohy, 1, True), (True, vymohy, 0, True), (False, "# порожньо\n", 1, False)):
            with self.subTest(umova=umova, kod=kod, ie=ie):
                self.zmina(self.a, {"tests/test_t.py": test.format(umova), "tests/vymohy.txt": vym}, "тест")
                r = subprocess.run([sys.executable, "-I", "skil/pered_push.py", "--testy"], cwd=self.a, capture_output=True, text=True)
                self.assertEqual(r.returncode, kod, r.stdout + r.stderr)
                self.assertEqual("nemaie-takoho-paketa" in r.stdout, ie, r.stdout)
                self.assertEqual("pip install -r tests/vymohy.txt" in r.stdout, ie, r.stdout)
                self.assertNotIn("коментар", r.stdout)
                self.assertNotIn("пакетів: pip", r.stdout)
                self.assertNotIn("vymohy.txt: pip", r.stdout)

    def test_chuzhyi_avtor(self):
        self.avtor(self.a, "Claude", "noreply@anthropic.com")
        self.zmina(self.a, {"x.py": "a = 10\nb = 2\nc = 3\n"}, "свій")
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("іншим автором", r.stdout)

    def test_versiiu_zabuly(self):
        (self.a / "x.py").write_text("a = 10\nb = 2\nc = 3\n", encoding="utf-8")
        g(self.a, "commit", "-qam", "без версії")
        r = self.pp(self.a)
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_nezakomicheno(self):
        (self.a / "x.py").write_text("z\n", encoding="utf-8")
        self.assertEqual(self.pp(self.a).returncode, 1)


    def proces(self, d, run_tekst, shell=None):
        (d / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
        krok = "      - name: Крок\n" + (f"        shell: {shell}\n" if shell else "") + "        run: |\n" \
            + "".join(f"          {l}\n" for l in run_tekst.splitlines())
        (d / ".github" / "workflows" / "p.yml").write_text(
            "name: П\non: push\njobs:\n  r:\n    runs-on: ubuntu-latest\n    steps:\n" + krok, encoding="utf-8")

    def test_probna_zbirka_publichnoho_plahina(self):
        """1.10 (№ 475): зміна файла, з якого складено публічний плагін, — пробна збірка; лише номер версії чи інші файли — ні."""
        s = self.tmp / "susidy"
        z = s / "edrsr-tool" / "vitryna" / "zbyrach"
        z.mkdir(parents=True)
        (s / "espl-hudoc").mkdir()
        (z / "zibraty.py").write_text("import sys\nt = open(sys.argv[sys.argv.index('--sdi') + 1] + '/skills/praktyka-espl/SKILL.md', encoding='utf-8').read()\n"
                                      "if 'реєстр пропозицій' in t:\n    print('ЗУПИНЕНО: недозволена згадка')\n    sys.exit(3)\n", encoding="utf-8")
        env = dict(os.environ, PERED_PUSH_SUSIDY=str(s))

        def pp():
            r = subprocess.run([sys.executable, "-I", "skil/pered_push.py"], cwd=self.a, capture_output=True, text=True, env=env)
            return r.returncode, r.stdout + r.stderr
        self.zmina(self.a, {"x.py": "a = 5\nb = 2\nc = 3\n"}, "Інший файл.")
        kod, t = pp()
        self.assertEqual(kod, 0, t)
        self.assertNotIn("публічного плагіна", t)
        (self.a / "skills" / "praktyka-espl").mkdir(parents=True)
        f = "skills/praktyka-espl/SKILL.md"
        self.zmina(self.a, {f: "# ЄСПЛ\n\nВерсія плагіна sdi-tools: 1.0.1 (01.12.2026).\n\nНовий розділ (реєстр пропозицій, № 1).\n"}, "Скіл ЄСПЛ.")
        kod, t = pp()
        self.assertEqual(kod, 1, t)
        self.assertIn("не збереться (код 3)", t)
        self.assertIn("недозволена згадка", t)
        p = self.a / f
        p.write_text(p.read_text(encoding="utf-8").replace(" (реєстр пропозицій, № 1)", ""), encoding="utf-8")
        g(self.a, "commit", "-qam", "виправлено")
        kod, t = pp()
        self.assertEqual(kod, 0, t)
        self.assertIn("пробна збірка публічного плагіна sudova-praktyka — OK", t)
        g(self.a, "push", "-q", "origin", "HEAD:main")
        self.zmina(self.a, {"y.py": "y = 2\n"}, "Лише версія в SKILL.md.")                  # versiia.py змінює рядок версії в усіх скілах
        kod, t = pp()
        self.assertEqual(kod, 0, t)
        self.assertNotIn("публічного плагіна", t)
        env["PERED_PUSH_SUSIDY"] = str(self.tmp / "nemaie")
        self.zmina(self.a, {f: p.read_text(encoding="utf-8") + "Ще речення.\n"}, "Без сусідів.")
        kod, t = pp()
        self.assertEqual(kod, 0, t)
        self.assertIn("НЕ виконано", t)

    def test_procesy_bash_n(self):
        # 1.3 (запис 190): незакритий if у кроці процесу — код 1 до push; ${{ … }} не заважає перевірці
        self.proces(self.a, 'if [ "${{ github.event_name }}" = push ]; then\n  echo ok\n')
        self.zmina(self.a, {"x.py": "a = 10\nb = 2\nc = 3\n"}, "свій запис")
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("p.yml", r.stdout)
        self.proces(self.a, 'if [ "${{ github.event_name }}" = push ]; then\n  echo ok\nfi\n')
        g(self.a, "commit", "-q", "-a", "--amend", "--no-edit")
        r = self.pp(self.a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("помилок синтаксису немає", r.stdout)

    def test_procesy_python(self):
        self.proces(self.a, "import json\nprint(json.dumps({'a': '${{ inputs.x }}'})\n", shell="python")
        g(self.a, "add", "-A")
        g(self.a, "commit", "-q", "-m", "процес")
        r = run(self.a, sys.executable, "-I", "skil/pered_push.py", "procesy", check=False)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("рядок", r.stdout)

if __name__ == "__main__":
    unittest.main()
