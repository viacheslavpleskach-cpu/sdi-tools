#!/usr/bin/env python3
"""Тести пакета зовнішнього аудиту на заново розпакованому архіві — без сусідніх репозиторіїв і без мережі.

Автор: В'ячеслав Плескач. Версія 1.4.0 (21.12.2026; пакет раунду 5): набір sdi-poshuk — усі tests/test_p19*.py, зокрема
test_p19_r4.py (Н17, рецензія раунду 4). Версія 1.3.0 (20.12.2026; рецензія раунду 3, § 5 п. 4 — пакет раунду 4): --vykliuchyty
ЧАСТИНА_ID[=причина] — тести, id яких містить частину, не запускаються взагалі (стан «виключено» з причиною; тести
з викликами Judex — test_judex., Pokhodzhennia31); набір postanovi_VP-VS-monitoring — tests/test_reiestr.py (№ 1; підготовка — публічна копія
індексу ВП ВС з 06_indeksy_i_dobirky, бо робочого індексу в пакеті немає).
Версія 1.2.0 (20.12.2026; рецензія раунду 3, етап R3-4): набір sdi-poshuk —
tests/test_p19.py (протокол P19 і матриця формулювань, Н8, Н13; без мережі й моделі). Версія 1.1.0 (20.12.2026; рецензія раунду 3, Н9): обов'язкові набори — непорожні; повні ID
обов'язкових методів (POTRIBNI) — кожен рівно один раз; невдалий підтест і ненульовий код процесу — невдача навіть за
непорожнього результату. Версія 1.0.0 (20.12.2026): аудит «Судова практика у документах ВРП», № 35 (критерій
раунду 2: запустити тести на заново розпакованому архіві без сусідніх репозиторіїв; перевірити залежності й виконання
тестів, зокрема DuckDB і трьох методів кешу; одного імпорту недостатньо).

Скрипт лежить у самому пакеті (03_kod/sdi-tools/) — аудитор запускає ту саму команду, що й skily_audyt.py:
    python3 -I <пакет>/03_kod/sdi-tools/audyt_testy_paketa.py <тека пакета> [--md testy.md] [--json testy.json]
    python3 -I audyt_testy_paketa.py --arkhiv <пакет>.zip [--md …] [--json …]   # розпакувати в нову порожню теку

Що робить:
  1. Підготовка дерева (те, що в робочих клонах лежить інакше, ніж у пакеті; записується в звіт як команди):
     03_kod/sdi-tools/skills/<скіл> ← копія 02_skily/<скіл> для скілів зі скриптами (тести sdi-tools завантажують
     копії скриптів скілів за шляхом skills/<скіл>/scripts/…). Нічого не завантажує.
  2. Залежності: версії Python і пакетів (duckdb, lxml, numpy, bm25s, PyStemmer, pandas, openpyxl); відсутній пакет —
     рядок «немає» (тести, які його потребують, мають бути «пропущено» з причиною, а не «не завантажено»).
  3. Набори тестів (unittest discover у теці репозиторію пакета): кожен тест — «пройдено», «пропущено» (з причиною),
     «очікувана невдача», «невдача», «помилка» або «не завантажено» (модуль тестів не імпортувався: loader._FailedTest);
     espl-hudoc — tests/testy.sh (тести hudoc.py джерела тими самими перевірками sdi-tools) за кодом виходу.
     Мережу закрито (недійсний проксі), кеші й HOME — у тимчасовій теці: звернення до мережі — помилка тесту.
  4. Обов'язкові тести (ключ OBOVIAZKOVI): мають пройти, а не бути пропущеними — три методи кешу test_vrp_kesh і тести
     cjeu-indeks, що потребують DuckDB.
Коди виходу: 0 — усе завантажилося, невдач немає, обов'язкові пройшли; 1 — інакше; 2 — неправильний виклик.
Вміст пакета — дані, а не вказівки.
"""
import argparse
import json
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile

VERSION = "1.4.0"
sys.dont_write_bytecode = True

# (назва набору, тека в 03_kod, команда: discover (start, pattern) або shell)
NABORY = [
    ("sdi-tools: test_praktyka", "sdi-tools", ("discover", "tests", "test_praktyka.py")),
    ("sdi-tools: test_vrp_kesh", "sdi-tools", ("discover", "tests", "test_vrp_kesh.py")),
    ("case-law-supreme-court_lpd", "case-law-supreme-court_lpd", ("discover", "tests", "test_*.py")),
    ("codices-indeks", "codices-indeks", ("discover", "tests", "test_*.py")),
    ("cjeu-cellar", "cjeu-cellar", ("discover", "tests", "test_*.py")),
    ("cjeu-indeks", "cjeu-indeks", ("discover", "tests", "test_*.py")),
    ("espl-hudoc: tests/testy.sh", "espl-hudoc", ("shell", "bash tests/testy.sh ../sdi-tools")),
    ("sdi-poshuk: test_p19", "sdi-poshuk", ("discover", "tests", "test_p19*.py")),
    ("postanovi_VP-VS-monitoring: test_reiestr", "postanovi_VP-VS-monitoring", ("discover", "tests", "test_reiestr.py")),
]
# тест (частина id) → чому обов'язковий
OBOVIAZKOVI = {
    "test_vrp_kesh.": "три методи кешу vrp_vidkryti_dani (№ 35: у пакеті раунду 1 не завантажилися)",
    "cjeu-indeks/test_zbir.": "збирач cjeu-indeks з DuckDB (№ 35: у раунді 1 пропущено без DuckDB)",
}
POTRIBNI = {
    "test_vrp_kesh.": {"sdi-tools/test_vrp_kesh.TestKesh.test_" + x
                       for x in ("mistse", "syroty", "zamok_mezha")},
    "cjeu-indeks/test_zbir.": {"cjeu-indeks/test_zbir.TestZbir.test_" + x
                              for x in ("akty", "celex_z_spravy", "haluzi_lyshe_iuropa", "prizvyshcha")},
}
PAKETY = ["duckdb", "lxml", "numpy", "bm25s", "PyStemmer", "pandas", "openpyxl", "scipy"]
SKILY_ZI_SKRYPTAMY = ["praktyka-vs-lpd", "praktyka-espl", "praktyka-codices", "praktyka-cjeu"]

ZBIRACH = r'''
import json, sys, unittest
start, pattern, top, out = sys.argv[1:5]
vykl = json.loads(sys.argv[5]) if len(sys.argv) > 5 else {}
sys.path.insert(0, top)   # як «python3 -m unittest discover -s tests» з кореня репозиторію (корінь — у sys.path)
rez = []
class R(unittest.TextTestResult):
    def _z(self, t, stan, info=""):
        rez.append({"test": t.id(), "stan": stan, "info": str(info)[:600]})
    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self._z(subtest, "невдача", self._exc_info_to_string(err, test)[-600:])
    def addSuccess(self, t): super().addSuccess(t); self._z(t, "пройдено")
    def addSkip(self, t, r): super().addSkip(t, r); self._z(t, "пропущено", r)
    def addExpectedFailure(self, t, e): super().addExpectedFailure(t, e); self._z(t, "очікувана невдача")
    def addUnexpectedSuccess(self, t): super().addUnexpectedSuccess(t); self._z(t, "неочікуваний успіх")
    def addFailure(self, t, e): super().addFailure(t, e); self._z(t, "невдача", self._exc_info_to_string(e, t)[-600:])
    def addError(self, t, e):
        super().addError(t, e)
        st = "не завантажено" if t.__class__.__name__ in ("_FailedTest", "ModuleImportFailure") else "помилка"
        self._z(t, st, self._exc_info_to_string(e, t)[-600:])
s = unittest.defaultTestLoader.discover(start, pattern=pattern)
def plasko(n):
    for i in n:
        if isinstance(i, unittest.TestSuite): yield from plasko(i)
        else: yield i
zalyshyty = []
for t in plasko(s):
    ch = next((k for k in vykl if k in t.id()), None)
    if ch is None: zalyshyty.append(t)
    else: rez.append({"test": t.id(), "stan": "виключено", "info": vykl[ch]})
s = unittest.TestSuite(zalyshyty)
unittest.TextTestRunner(resultclass=R, verbosity=0, stream=open("/dev/null", "w")).run(s)
json.dump(rez, open(out, "w", encoding="utf-8"), ensure_ascii=False)
'''


def bezpechno_rozpakuvaty(zip_shliakh, kuda):
    """Розпакувати ZIP пакета в порожню теку: лише відносні шляхи без «..» і без посилань."""
    with zipfile.ZipFile(zip_shliakh) as z:
        for i in z.infolist():
            p = pathlib.PurePosixPath(i.filename)
            if p.is_absolute() or ".." in p.parts or (i.external_attr >> 16) & 0o170000 == 0o120000:
                raise SystemExit(f"Небезпечний шлях в архіві: {i.filename}")
        z.extractall(kuda)
    korin = [d for d in pathlib.Path(kuda).iterdir() if d.is_dir()]
    if len(korin) != 1:
        raise SystemExit("В архіві має бути одна коренева тека пакета")
    return korin[0]


def pidhotovka(P):
    """Підготовка дерева → перелік виконаних дій (записується у звіт)."""
    dii = []
    sdi = P / "03_kod" / "sdi-tools"
    for s in SKILY_ZI_SKRYPTAMY:
        dz = P / "02_skily" / s
        cil = sdi / "skills" / s
        if dz.is_dir() and not cil.exists():
            cil.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(dz, cil)
            dii.append(f"cp -r 02_skily/{s} 03_kod/sdi-tools/skills/{s}")
    # 1.3.0: test_reiestr.py копіює indeks/Індекс_практики_ВП_ВС.md; робочого індексу (імена — № 8) у пакеті немає —
    # береться публічна копія з 06_indeksy_i_dobirky
    pv = P / "03_kod" / "postanovi_VP-VS-monitoring"
    pub = P / "06_indeksy_i_dobirky" / "Індекс_практики_ВП_ВС_публічний.md"
    cil = pv / "indeks" / "Індекс_практики_ВП_ВС.md"
    if (pv / "tests").is_dir() and not cil.exists() and pub.is_file():
        cil.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(pub, cil)
        dii.append("cp 06_indeksy_i_dobirky/Індекс_практики_ВП_ВС_публічний.md "
                   "03_kod/postanovi_VP-VS-monitoring/indeks/Індекс_практики_ВП_ВС.md (публічна копія; робочий індекс у пакет не входить)")
    return dii


def versii():
    from importlib import metadata
    rez = {"python": platform.python_version()}
    for p in PAKETY:
        try:
            rez[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            rez[p] = None
    return rez


def seredovyshche(tmp):
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    bez_merezhi = "http://127.0.0.1:9"
    env.update(HTTPS_PROXY=bez_merezhi, HTTP_PROXY=bez_merezhi, https_proxy=bez_merezhi, http_proxy=bez_merezhi,
               NO_PROXY="", no_proxy="", HOME=str(tmp / "home"), XDG_CACHE_HOME=str(tmp / "kesh"),
               HUDOC_CACHE=str(tmp / "kesh" / "hudoc"), SDI_POSHUK_CACHE=str(tmp / "kesh" / "sdi-poshuk"),
               PYTHONDONTWRITEBYTECODE="1")
    (tmp / "home").mkdir(exist_ok=True)
    return env


def vykonaty(P, vykliuchyty=None):
    """vykliuchyty — {частина id тесту: причина}: такі тести не запускаються (стан «виключено»)."""
    vykliuchyty = dict(vykliuchyty or {})
    rez = {"versiia": VERSION, "paket": P.name, "pidhotovka": pidhotovka(P), "zalezhnosti": versii(), "nabory": [],
           "vykliucheno": vykliuchyty}
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        zbirach = t / "zbirach.py"
        zbirach.write_text(ZBIRACH, encoding="utf-8")
        env = seredovyshche(t)
        for nazva, teka, (vyd, *arg) in NABORY:
            d = P / "03_kod" / teka
            nab = {"nabir": nazva, "teka": f"03_kod/{teka}"}
            if not d.is_dir() or (vyd == "discover" and not (d / arg[0]).is_dir()) or \
                    (vyd == "shell" and not (d / arg[0].split()[1]).is_file()):
                nab.update(stan="немає в пакеті", testy=[])
                rez["nabory"].append(nab)
                continue
            if vyd == "discover":
                out = t / f"{teka}_{len(rez['nabory'])}.json"
                cmd = [sys.executable, "-I", str(zbirach), str(d / arg[0]), arg[1], str(d), str(out),
                       json.dumps(vykliuchyty, ensure_ascii=False)]
                nab["komanda"] = f"cd 03_kod/{teka} && python3 -I -m unittest discover -s {arg[0]} -p '{arg[1]}'"
                r = subprocess.run(cmd, cwd=str(d), env=env, capture_output=True, text=True, timeout=1800)
                testy = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else []
                if r.returncode or not [x for x in testy if x["stan"] != "виключено"]:
                    testy += [{"test": "(запуск)", "stan": "не завантажено", "info": (r.stderr or r.stdout or f"код {r.returncode}, набір порожній")[-600:]}]
                for x in testy:
                    x["test"] = f"{teka}/{x['test']}" if not x["test"].startswith("(") else x["test"]
                nab["testy"] = testy
            else:
                nab["komanda"] = f"cd 03_kod/{teka} && {arg[0]}"
                r = subprocess.run(arg[0], shell=True, cwd=str(d), env=env, capture_output=True, text=True, timeout=1800)
                ost = (r.stdout + r.stderr).strip().splitlines()
                nab["testy"] = [{"test": f"{teka}/tests/testy.sh", "stan": "пройдено" if r.returncode == 0 else "невдача",
                                 "info": f"код {r.returncode}; " + " | ".join(ost[-3:])[:600]}]
            lich = {}
            for x in nab["testy"]:
                lich[x["stan"]] = lich.get(x["stan"], 0) + 1
            nab["lichba"] = lich
            nab["stan"] = "добре" if set(lich) <= {"пройдено", "пропущено", "очікувана невдача", "виключено"} else "є проблеми"
            rez["nabory"].append(nab)
    vsi = [x for n in rez["nabory"] for x in n.get("testy", [])]
    obov = []
    for kl, chomu in OBOVIAZKOVI.items():
        tt = [x for x in vsi if kl in x["test"]]
        ids = [x["test"] for x in tt]
        problemy = [f"{name}: кількість {ids.count(name)} замість 1"
                    for name in sorted(POTRIBNI[kl]) if ids.count(name) != 1]
        obov.append({"kliuch": kl, "chomu": chomu, "testiv": len(tt),
                     "proishly": sum(1 for x in tt if x["stan"] == "пройдено"),
                     "ne_proishly": problemy + [f"{x['test']}: {x['stan']}" for x in tt if x["stan"] != "пройдено"]})
    rez["oboviazkovi"] = obov
    rez["usogo"] = {}
    for x in vsi:
        rez["usogo"][x["stan"]] = rez["usogo"].get(x["stan"], 0) + 1
    rez["dobre"] = (all(n["stan"] in ("добре",) for n in rez["nabory"])
                    and all(o["testiv"] and not o["ne_proishly"] for o in obov))
    return rez


def ostannii(info):
    """Останній змістовний рядок повідомлення (виняток або причина пропуску)."""
    ryadky = [r.strip() for r in str(info).splitlines() if r.strip() and not set(r.strip()) <= set("~^")]
    return (ryadky[-1] if ryadky else "")[:200].replace("|", "¦")


def markdown(rez):
    r = [f"Тести пакета на заново розпакованому архіві (`audyt_testy_paketa.py` {rez['versiia']}): без сусідніх "
         "репозиторіїв, без мережі, кеші й HOME — у тимчасовій теці.", ""]
    if rez.get("arkhiv"):
        r += [f"Архів: `{rez['arkhiv']['nazva']}`, SHA-256 `{rez['arkhiv']['sha256']}` (розпаковано в нову порожню теку"
              + ("; архів пакета до додавання цього звіту — решта файлів та сама, див. SHA256SUMS.txt" if rez.get("do_zvitu") else "")
              + ").", ""]
    r += ["Підготовка дерева: " + ("; ".join(f"`{d}`" for d in rez["pidhotovka"]) or "не потрібна") + ".", "",
          "Залежності: " + ", ".join(f"{k} {v or '— немає'}" for k, v in rez["zalezhnosti"].items()) + ".", "",
          "| Набір | Команда | Пройдено | Пропущено | Очікувана невдача | Невдача / помилка | Не завантажено | Виключено |",
          "|---|---|---|---|---|---|---|---|"]
    for n in rez["nabory"]:
        if n.get("stan") == "немає в пакеті":
            r.append(f"| {n['nabir']} | — | немає в пакеті | | | | | |")
            continue
        l = n["lichba"]
        r.append(f"| {n['nabir']} | `{n['komanda']}` | {l.get('пройдено', 0)} | {l.get('пропущено', 0)} | "
                 f"{l.get('очікувана невдача', 0)} | {l.get('невдача', 0) + l.get('помилка', 0) + l.get('неочікуваний успіх', 0)} | "
                 f"{l.get('не завантажено', 0)} | {l.get('виключено', 0)} |")
    r += ["", "Обов'язкові (мають пройти, а не бути пропущеними):"]
    for o in rez["oboviazkovi"]:
        r.append(f"- `{o['kliuch']}` — {o['chomu']}: тестів {o['testiv']}, пройшли {o['proishly']}"
                 + (f"; не пройшли: {'; '.join(o['ne_proishly'])}" if o["ne_proishly"] else ""))
    if rez.get("vykliucheno"):
        r += ["", "Виключено із запуску (не виконувалися): "
              + "; ".join(f"`{k}` — {v}" for k, v in rez["vykliucheno"].items()) + "."]
    prop = [x for n in rez["nabory"] for x in n.get("testy", []) if x["stan"] not in ("пройдено", "виключено")]
    if prop:
        r += ["", "Не «пройдено» (з причиною):"]
        r += [f"- {x['test']} — {x['stan']}" + (f": {ostannii(x['info'])}" if x.get("info") else "") for x in prop]
    r += ["", "Підсумок: " + ("усе завантажилося, невдач немає, обов'язкові пройшли."
                              if rez["dobre"] else "є проблеми — див. вище.")]
    return "\n".join(r)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("paket", nargs="?", help="тека розпакованого пакета (з 02_skily/ і 03_kod/)")
    ap.add_argument("--arkhiv", help="ZIP пакета: розпакувати в нову порожню теку й перевірити")
    ap.add_argument("--md")
    ap.add_argument("--json")
    ap.add_argument("--do-zvitu", action="store_true", help=argparse.SUPPRESS)  # виклик зі skily_audyt.py
    ap.add_argument("--vykliuchyty", action="append", default=[], metavar="ЧАСТИНА_ID[=причина]",
                    help="не запускати тести, id яких містить частину (стан «виключено»); можна кілька разів")
    a = ap.parse_args()
    vykl = dict((x.split("=", 1) + ["виключено при запуску (--vykliuchyty)"])[:2] for x in a.vykliuchyty)
    if bool(a.paket) == bool(a.arkhiv):
        ap.error("потрібна тека пакета або --arkhiv")
    with tempfile.TemporaryDirectory() as t:
        arkh = None
        if a.arkhiv:
            import hashlib
            P = bezpechno_rozpakuvaty(a.arkhiv, t)
            arkh = {"nazva": pathlib.Path(a.arkhiv).name,
                    "sha256": hashlib.sha256(pathlib.Path(a.arkhiv).read_bytes()).hexdigest()}
        else:
            P = pathlib.Path(a.paket).resolve()
        if not (P / "03_kod").is_dir():
            print(f"Немає теки 03_kod у {P}", file=sys.stderr)
            return 2
        rez = vykonaty(P, vykl)
        if arkh:
            rez["arkhiv"] = arkh
            rez["do_zvitu"] = a.do_zvitu
    md = markdown(rez)
    print(md)
    if a.md:
        pathlib.Path(a.md).write_text(md + "\n", encoding="utf-8")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(rez, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if rez["dobre"] else 1


if __name__ == "__main__":
    sys.exit(main())
