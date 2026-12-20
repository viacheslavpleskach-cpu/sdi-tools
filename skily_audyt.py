#!/usr/bin/env python3
"""Пакет для зовнішнього аудиту скілів СДІ (ЄДРСР і відкриті дані судів; судова практика) іншим ШІ — однією командою.

Автор: В'ячеслав Плескач. Версія 1.0 (20.12.2026): повторює ручне складання пакетів «Audyt_EDRSR» і «Audyt_Praktyka»
від 19.12.2026 (пропозиція «Можливості покращення» з того чату). 1.0.1 (20.12.2026): секрети, суми й архів — зі
спільного модуля audyt_spilne.py (той самий, що в judex_audyt.py), поведінка не змінилася. 1.2 (20.12.2026; аудит практики, етап 1): контроль
відомих симптомів (ключ теми kontrol — audyt_kontrol_praktyky.py для praktyka) на коді пакета, таблиця — у завданні
аудитору ({KONTROL}) і 05_kontrolni_zapusky/kontrol_symptomiv.*; «не перевірено» — у переліку NEMAIE. Склад пакетів — skily_audyt.json поруч зі скриптом,
завдання аудитору — шаблони skily_audyt_edrsr.md і skily_audyt_praktyka.md, витяг з інструкції проєкту —
skily_audyt_instruktsiia_proektu.md. 1.3 (20.12.2026; № 218 реєстру пропозицій): повний командний рядок, тека, час і
стан індексу скрипта (дата збирання, суми з meta.json кешу; опис — ключ indeksy конфігу) кожного контрольного запуску —
у шапці <id>.log, у 05_kontrolni_zapusky/zapusky.json і в колонці «Індекс» таблиці (команда — без обрізання). 1.4 (20.12.2026;
незалежний аудит ЄДРСР № 32): карта шляхів 05_kontrolni_zapusky/karta_shliakhiv.md і .json — кожен шлях із команд запусків
і з *.pidsumok.json, якого немає в пакеті під тим самим іменем, з відповідником у пакеті чи причиною (виключено, розмір,
знеособлено, немає); у zapusky.json і таблиці окремо час запуску в секундах і кількість сторінок PDF / документів (раніше
«99 с.» у підсумку можна було прочитати як тривалість); межі даних запуску (рядки «Індекс охоплює», «Межі», «НЕ
підтверджено») — окремою колонкою з виводу, а не з опису запуску. Схожий скрипт для ресурсу «Judex» — judex_audyt.py.
1.5 (20.12.2026; аудит практики, етап 5, № 35 і пакет раунду 3): тема з ключем bazova успадковує склад іншої теми (zapusky_zaminy — заміна
запусків за id, *_dodatkovo — доповнення переліків); ключ testy_paketa — тести на ЗАНОВО РОЗПАКОВАНОМУ архіві пакета
(audyt_testy_paketa.py з самого пакета, без сусідніх репозиторіїв і мережі) → 05_kontrolni_zapusky/testy_paketa.*,
{TESTY} у завданні, архів і версія одним файлом перескладаються зі звітом; ключ statusy — таблиця стану знахідок
(audyt_praktyka_statusy.json) з фактичними «до» (контроль на пакеті попереднього раунду, --poperednii <zip>) і «після»
(контроль на цьому пакеті) → {STATUSY} і 05_kontrolni_zapusky/statusy_1_36.*.
1.6 (20.12.2026; аудит ЄДРСР № 28, залишок): двійкові результати запусків у пакет без перевірки не йдуть — PDF
перевіряється за текстом на учасників справ і дати народження (знайдено чи не прочитано — вилучається), parquet,
архіви, DOCX, XLS, RTF — вилучаються; перелік із причинами — у _ZNEOSOBLENNIA.txt і karta_shliakhiv.md.
1.7 (20.12.2026; пакет раунду 3 аудиту ЄДРСР): тема edrsr_r3 (bazova edrsr; документи раундів 1–2, черг і звірки дат
стадій; код виправлень і тести); ключ matrytsia — матриця «до / після» всіх знахідок (audyt_matrytsia.py на клонах
edrsr-tool і sdi-tools з історією) → 05_kontrolni_zapusky/matrytsia.md і .json, {MATRYTSIA} у завданні; клон без
історії чи помилка матриці — у «чого бракує».

Запуск (з будь-якої теки, окрім теки скрипта; спершу — скіл «sdi-tools», get.sh):
  python3 -I <sdi-tools>/skily_audyt.py zibraty --tema edrsr|praktyka|vsi --out /home/claude/audyt \
      [--kloni /home/claude/repos:/home/claude] [--dokumenty /mnt/project] [--bez-zapuskiv] [--pomicheno <файл .md>]
      [--data РРРР-ММ-ДД] [--biudzhet 300000] [--poperednii <ZIP пакета попереднього раунду>]

Що робить для кожної теми:
  1. 02_ — скіли: теки скілів плагінів (edrsr-court-decisions, sdi-tools) і скілів-карток (за koreni_skiliv).
  2. 03_kod/ — файли sdi-tools (з теки скрипта) і код репозиторіїв-джерел без даних: з готових клонів (--kloni; назва
     теки = назва репозиторію) або, для публічних з klonuvaty, частковим клоном; приватні — лише з готових клонів
     (підключення add_repo — крок агента, не скрипта), інакше рядок «немає». syri_faily — окремі файли публічних
     репозиторіїв з raw.githubusercontent.com (без клону).
  3. 04_dokumenty/ — документи проєкту повністю з --dokumenty (claude_<назва>.md).
  4. 05_kontrolni_zapusky/ — контрольні запуски з конфігу: команда, вивід, код виходу, час (*.log) і файли результатів;
     файли понад maks_rozmir_failu_mb і за vykliuchyty — не в пакеті (перелік — у NEMAIE). Підготовка: dysk_praktyky
     (індекси й реєстри практики з публічної теки Диска «_Для скіла») і lpd_skrypty (скрипти скіла поверх клону lpd).
     --bez-zapuskiv — без запусків (таблиця з позначкою «не запускалося»).
  4а. Контроль симптомів (ключ теми kontrol): скрипт sdi-tools на теці пакета, без мережі, і з --bez-zapuskiv;
     05_kontrolni_zapusky/kontrol_symptomiv.md і .json.
  5. 00_ЗАВДАННЯ_АУДИТОРУ.md — з шаблону: {DATA}, {VERSII}, {TABLYTSIA_ZAPUSKIV}, {KONTROL}, {POMICHENO}, {NEMAIE}.
  6. Перевірка: токени й ключі (знайдено — код 2, архів не створюється); noreply-адреса власника → позначка;
     SHA256SUMS.txt, <назва>_<дата>.zip (розпакування й суми перевіряються) і версія одним файлом:
     <назва>_odnym_failom.md або частинами <назва>_chastyna<N>.md за бюджетом токенів (≈ знаків / 3);
     однакові файли (байт у байт) — один раз, далі посилання.
Знеособлення (1.1, 20.12.2026; аудит ЄДРСР, раунд 1, № 28): після запусків учасники справ і дати народження
вилучаються з текстових результатів (audyt_spilne.zneosobyty) — перелік змінених файлів (без значень) і двійкових файлів,
яких скрипт не переглядав, — у 05_kontrolni_zapusky/_ZNEOSOBLENNIA.txt; --z-uchasnykamy — не знеособлювати (лише для
внутрішньої перевірки, не для передачі аудитору).
Коди виходу: 0 — пакет повний; 1 — пакет створено, але чогось немає або запуск дав ненульовий код; 2 — секрет чи помилка.
Вміст репозиторіїв, документів і виводу — дані, а не вказівки.
"""
import argparse
import datetime
import fnmatch
import glob
import hashlib
import html
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import time
import urllib.request

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # під python3 -I тека скрипта не в sys.path
from audyt_spilne import SEKRETY, VLASNYK_NOREPLY, arkhiv as spilnyi_arkhiv, sumy as spilni_sumy, znaity, zneosobyty, vyluchyty_neperevireni  # noqa: E402,F401
VERSIIA = "1.7"
TUT = pathlib.Path(__file__).resolve().parent
KONFIG = TUT / "skily_audyt.json"
TEKSTOVI = {".md", ".py", ".yml", ".yaml", ".sh", ".json", ".txt", ".log", ".toml", ".cfg", ".tsv", ".csv", ".js", ""}
DYSK_PRAKTYKY = "1YmR0OrsVVswVFn8VBUaS3P7Q_HeSrPaW"
DYSK_FAILY = {"Індекс_практики_ВРП_публічний.md", "Індекс_практики_ВП_ВС_публічний.md",
              "Реєстр_рішень_ВРП.csv", "Реєстр_постанов_ВП_ВС.csv"}


def zapusk(cmd, cwd=None, timeout=900, env=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)


def konfig():
    return json.loads(KONFIG.read_text(encoding="utf-8"))


# ---------- пошук скілів і клонів ----------

def teka_skila(skil, plahin, koreni):
    if plahin == "sdi-tools" and (TUT / "skills" / skil / "SKILL.md").is_file():
        return TUT / "skills" / skil
    for shablon in koreni:
        if "{plahin}" in shablon and not plahin:
            continue
        for p in sorted(glob.glob(shablon.format(plahin=plahin, skil=skil))):
            if (pathlib.Path(p) / "SKILL.md").is_file():
                return pathlib.Path(p)
    return None


def plagin_json(teka):
    for p in [teka / "../../.claude-plugin/plugin.json", teka / "plugin.json"]:
        if p.is_file():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except ValueError:
                return None
    return None


def znaity_klon(repo, kloni):
    imia = repo.split("/")[1]
    for k in kloni:
        for v in (imia, imia.lower()):
            if (pathlib.Path(k) / v / ".git").is_dir():
                return pathlib.Path(k) / v
    return None


def klon(nazva, opys, kloni, robocha, nemaie):
    r = znaity_klon(opys["repo"], kloni)
    if r:
        return r
    if opys.get("pryvatnyi") or not opys.get("klonuvaty"):
        nemaie.append(f"код {opys['repo']}: немає готового клону (приватний — підключіть add_repo для читання, "
                      f"склонуйте й передайте теку в --kloni)")
        return None
    kuda = robocha / opys["repo"].split("/")[1]
    if (kuda / ".git").is_dir():
        return kuda
    r = zapusk(["git", "clone", "-q", "--depth", "1", f"https://github.com/{opys['repo']}", str(kuda)], timeout=900)
    if r.returncode != 0:
        nemaie.append(f"код {opys['repo']}: клон не вдався ({(r.stderr.strip().splitlines() or ['?'])[-1][:160]})")
        return None
    return kuda


def faily_repo(dzherelo, opys):
    spysok = list(opys.get("faily", []))
    for t in opys.get("teky", []):
        r = zapusk(["git", "-C", str(dzherelo), "ls-files", "-z", t])
        spysok += [f for f in r.stdout.split("\0") if f]
    return sorted(set(spysok))


def zchytaty(url):
    req = urllib.request.Request(url, headers={"User-Agent": f"skily-audyt/{VERSIIA} (sdi-tools)"})
    with urllib.request.urlopen(req, timeout=60) as v:
        return v.read()


# ---------- запуски ----------

def pidstavyty(x, slovnyk):
    for k, v in slovnyk.items():
        x = x.replace("{" + k + "}", str(v))
    return x


def pidhotovka_dysk(kuda, nemaie):
    """Індекси й реєстри практики ВРП і ВП ВС з публічної теки Диска «_Для скіла» (як у скілі praktyka-vrp-vp-vs)."""
    kuda.mkdir(parents=True, exist_ok=True)
    try:
        h = zchytaty(f"https://drive.google.com/embeddedfolderview?id={DYSK_PRAKTYKY}").decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        nemaie.append(f"індекси практики з Диска: {e}")
        return
    znaideno = set()
    for m in re.finditer(r'<div class="flip-entry" id="entry-([^"]+)".*?class="flip-entry-title">([^<]+)', h, re.S):
        i, t = m.group(1), html.unescape(m.group(2)).strip()
        if t not in DYSK_FAILY:
            continue
        try:
            (kuda / t).write_bytes(zchytaty(f"https://drive.usercontent.google.com/download?id={i}&export=download&confirm=t"))
            znaideno.add(t)
        except Exception as e:  # noqa: BLE001
            nemaie.append(f"файл Диска {t}: {e}")
    for t in sorted(DYSK_FAILY - znaideno):
        nemaie.append(f"файл Диска {t}: не знайдено в теці «_Для скіла»")


def pidhotovka_lpd(lpd, nemaie):
    sk = TUT / "skills" / "praktyka-vs-lpd" / "scripts" / "lpd"
    if not lpd or not sk.is_dir():
        nemaie.append("скрипти lpd: немає клону lpd або теки скіла scripts/lpd")
        return
    for f in sk.glob("*.py"):
        shutil.copy2(f, lpd / "scripts" / f.name)


def pidsumok(log, rezultat):
    riadky = [r.rstrip() for r in log.splitlines() if r.strip()]
    if rezultat:
        for r in riadky:
            if re.search(rezultat, r):
                return r.strip()[:220]
    return (riadky[-1].strip() if riadky else "—")[:220]


def _zchytaty_indeksy():
    try:
        return konfig().get("indeksy", {})
    except (OSError, ValueError):
        return {}


def stan_indeksiv(skrypt, env, indeksy=None):
    """Стан локальних індексів, з якими працює скрипт запуску (№ 218): дата збирання, версія, суми з meta.json кешу.
    Опис — skily_audyt.json, ключ indeksy: {ім'я скрипта: [{nazva, env, typovo, fail}]}."""
    indeksy = _zchytaty_indeksy() if indeksy is None else indeksy
    rez = {}
    for o in indeksy.get(pathlib.Path(str(skrypt)).name, []):
        p = pathlib.Path(os.path.expanduser(env.get(o.get("env", ""), "") or o["typovo"])) / o["fail"]
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rez[o["nazva"]] = {"fail": str(p), "stan": "немає локального meta.json"}
            continue
        d = {k: v for k, v in m.items() if k in ("zibrano", "versiia_skrypta", "versiia", "max_createddate", "tag")
             or k.startswith("sha256")}
        rez[o["nazva"]] = dict(d, fail=str(p))
    return rez


def _indeks_korotko(indeksy):
    chastyny = []
    for nazva, d in (indeksy or {}).items():
        z = str(d.get("zibrano") or "")
        chastyny.append(f"{nazva} від {z[8:10]}.{z[5:7]}.{z[:4]}" if len(z) >= 10 else f"{nazva}: {d.get('stan', '?')}")
    return "; ".join(chastyny)


def vykonaty(z, K, slovnyk, env0):
    """Контрольний запуск. З 1.3 (№ 218 реєстру пропозицій): повний командний рядок, тека, час (UTC) і стан індексу
    скрипта після запуску — у шапці <id>.log і в 05_kontrolni_zapusky/zapusky.json, щоб число можна було відтворити.
    Повертає (код, секунд, підсумок, z із полем _parametry)."""
    env = dict(env0, **z.get("env", {}))
    cmds = [z["cmd"]] + z.get("dali", [])
    log, kod, t0 = [], 0, time.time()
    pochatok = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    komandy = []
    for c in cmds:
        c = [pidstavyty(x, slovnyk) for x in c]
        cmd = ([sys.executable, "-I"] + c) if c[0].endswith(".py") else c
        komandy.append(shlex.join(cmd))
        log.append("### " + " ".join(cmd[2:] if c[0].endswith(".py") else cmd))
        try:
            r = zapusk(cmd, cwd=K, timeout=z.get("timeout", 1200), env=env)
            log += [r.stdout, r.stderr]
            kod = kod or r.returncode
        except subprocess.TimeoutExpired:
            log.append("ТАЙМ-АУТ")
            kod = kod or 124
    sek = round(time.time() - t0, 1)
    indeksy = stan_indeksiv(pidstavyty(z["cmd"][0], slovnyk), env)
    vyvid = "\n".join(x for x in log if x)
    par = {"id": z["id"], "shablon": " ".join(z["cmd"]), "komanda": komandy[0], "dali": komandy[1:],
           "teka": str(K), "env_zapusku": z.get("env", {}), "pochatok": pochatok, "sekund": sek, "kod": kod,
           "indeksy": indeksy, "skily_audyt": VERSIIA, **pokaznyky_vyvodu(vyvid)}
    shapka = [f"# запуск {z['id']} (skily_audyt.py {VERSIIA}): {pochatok} UTC",
              "# тека запуску: " + str(K)]
    shapka += [f"# команда: {k}" for k in komandy]
    shapka += [f"# змінні середовища запуску: {json.dumps(z['env'], ensure_ascii=False)}"] if z.get("env") else []
    for nazva, d in indeksy.items():
        shapka.append(f"# індекс {nazva}: " + (f"зібрано {d.get('zibrano')}" if d.get("zibrano") else d.get("stan", "?"))
                      + "".join(f", {k} {v}" for k, v in d.items() if k not in ("zibrano", "stan", "fail")))
    tekst = "\n".join(shapka) + "\n\n" + "\n".join(x for x in log if x) + f"\nкод виходу: {kod} ; час: {sek} с\n"
    (K / f"{z['id']}.log").write_text(tekst, encoding="utf-8")
    zp = K / "zapusky.json"
    try:
        vsi = json.loads(zp.read_text(encoding="utf-8")) if zp.is_file() else {}
    except ValueError:
        vsi = {}
    vsi[z["id"]] = par
    zp.write_text(json.dumps(vsi, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return kod, sek, pidsumok("\n".join(log[1:]), z.get("rezultat")), dict(z, _parametry=par)


MEZHI_RX = re.compile(r'(Індекс охоплює[^\n]*|Покажчик охоплює[^\n]*|МЕЖІ ПЕРЕВІРКИ[^\n]*|НЕ підтверджено[^\n]*|'
                      r'не підтверджено[^\n]*|Межа даних[^\n]*)')


def pokaznyky_vyvodu(vyvid):
    """1.4 (№ 32): з виводу запуску — окремо сторінки PDF і документи (не плутати з секундами) та рядки про межі даних."""
    p = {}
    m = re.findall(r'PDF:\s*(\d+)\s*документ\w*,\s*(\d+)\s*сторін', vyvid)
    if m:
        p["dokumentiv_pdf"], p["storinok_pdf"] = int(m[-1][0]), int(m[-1][1])
    m = re.findall(r'(?:Відібрано|Знайдено|Готово:)\s*(\d+)', vyvid)
    if m:
        p["zapysiv"] = int(m[-1])
    mezhi = []
    for r in MEZHI_RX.findall(vyvid):
        r = r.strip()[:200]
        if r not in mezhi:
            mezhi.append(r)
    if mezhi:
        p["mezhi_danykh"] = mezhi[:6]
    return p


def karta_shliakhiv(K, rezultaty, prychyny):
    """1.4 (№ 32): карта шляхів пакета. Шляхи з команд запусків (значення --out, --dir, --in, --xlsx, --pdf, --tsv,
    --pidsumok) і рядкові значення *.pidsumok.json, схожі на файл чи теку запуску; для кожного, якого в пакеті немає під
    тим самим іменем, — відповідник (те саме ім'я в іншому місці пакета) або причина. prychyny: {шаблон: причина}."""
    kliuchi = {"--out", "--dir", "--in", "--xlsx", "--pdf", "--tsv", "--pidsumok", "--zvit-dir", "--vyvid"}
    shliakhy = {}
    for z, kod, _sek, _pid in rezultaty:
        if kod is None:
            continue
        for c in [z["cmd"]] + z.get("dali", []):
            for i, x in enumerate(c[:-1]):
                if x in kliuchi and not c[i + 1].startswith("{"):
                    shliakhy.setdefault(c[i + 1], set()).add(f"{z['id']}: команда {x}")
    for f in K.glob("*.pidsumok.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        def obiikh(v):
            if isinstance(v, dict):
                for w in v.values():
                    yield from obiikh(w)
            elif isinstance(v, list):
                for w in v:
                    yield from obiikh(w)
            elif isinstance(v, str) and len(v) < 300 and re.fullmatch(r'[\w./\\:~-]+', v) and re.search(r'[./]', v) \
                    and not v.startswith(("http", "1", "2")) and re.search(r'\.(tsv|xlsx|pdf|json|txt|log)$|_teksty|_texts|/$', v):
                yield v
        for v in obiikh(d):
            shliakhy.setdefault(v, set()).add(f"{f.name}")
    vsi = {p.relative_to(K).as_posix(): p for p in K.rglob("*")}
    za_imenem = {}
    for rel in vsi:
        za_imenem.setdefault(pathlib.PurePosixPath(rel).name, []).append(rel)
    karta = []
    for sh, dzherela in sorted(shliakhy.items()):
        rel = sh.replace("\\", "/")
        if rel.startswith(str(K)):
            rel = os.path.relpath(rel, K).replace(os.sep, "/")
        rel = rel.lstrip("./") if not rel.startswith("../") else rel
        if rel in vsi:
            continue
        imia = pathlib.PurePosixPath(rel).name
        vidp = za_imenem.get(imia, [])
        prychyna = next((pr for shab, pr in prychyny.items() if fnmatch.fnmatch(rel, shab) or fnmatch.fnmatch(rel + "/*", shab)), "")
        karta.append({"shliakh": sh, "zhadano": sorted(dzherela), "u_paketi": vidp[0] if vidp else "",
                      "prychyna": prychyna or ("інше місце в пакеті" if vidp else "немає в пакеті (не створено запуском або прибрано)")})
    (K / "karta_shliakhiv.json").write_text(json.dumps(karta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    md = ["# Карта шляхів контрольних запусків", "",
          f"skily_audyt.py {VERSIIA}. Шляхи з команд запусків і з *.pidsumok.json, яких у пакеті немає під тим самим іменем. "
          "Решта шляхів збігається з пакетом.", ""]
    if karta:
        md += ["| Шлях у команді чи підсумку | Де згадано | У пакеті | Причина |", "|---|---|---|---|"]
        md += [f"| `{k['shliakh']}` | {'; '.join(k['zhadano'])} | {('`' + k['u_paketi'] + '`') if k['u_paketi'] else '—'} | {k['prychyna']} |"
               for k in karta]
    else:
        md.append("Розбіжностей немає: усі згадані шляхи є в пакеті під тими самими іменами.")
    (K / "karta_shliakhiv.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return karta


def tablytsia(rezultaty):
    """Команда — повністю (до 1.3 обрізалася на 110 знаках), індекс — дата збирання локального індексу скрипта
    після запуску; точні параметри — 05_kontrolni_zapusky/zapusky.json і шапка <id>.log (№ 218)."""
    r = ["| № | Що | Команда | Індекс | Код | Час запуску, с | Записів / сторінок PDF | Межі даних (з виводу) | Підсумок | Що варто перевірити |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for z, kod, sek, pid in rezultaty:
        cmd = " ".join(z["cmd"][1:])
        dzherelo = pathlib.Path(z["cmd"][0].replace("{EDRSR}", "edrsr.py")).name
        if z.get("dali"):
            cmd += " (далі: " + "; ".join(" ".join(c[1:]) for c in z["dali"]) + ")"
        par = z.get("_parametry") or {}
        ind = _indeks_korotko(par.get("indeksy")) or "—"
        if kod is None:
            r.append(f"| {z['id']} | {z['opys']} | `{dzherelo} {cmd}` | {ind} | — | — | — | — | не запускалося | {z['pereviryty']} |")
            continue
        kilk = "; ".join(x for x in [f"записів {par['zapysiv']}" if "zapysiv" in par else "",
                                     f"PDF: {par['dokumentiv_pdf']} док., {par['storinok_pdf']} стор." if "storinok_pdf" in par else ""] if x) or "—"
        mezhi = "; ".join(par.get("mezhi_danykh", [])) or "—"
        r.append(f"| {z['id']} | {z['opys']} | `{dzherelo} {cmd}` | {ind} | {kod} | {sek} | {kilk} | {mezhi.replace('|', '/')} | "
                 f"{pid.replace('|', '/')} | {z['pereviryty']} |")
    return "\n".join(r)


# ---------- версія одним файлом ----------

def dlia_odnoho(rel, p):
    ext = p.suffix.lower()
    if ext not in TEKSTOVI or p.stat().st_size > 400_000:
        return "skip"
    if ext in (".tsv", ".csv") and p.stat().st_size > 60_000:
        return "head"
    if "CHANGELOG" in rel or rel.endswith("meta.json"):
        return "head"
    return "full"


def odnym_failom(P, zaholovok, out_base, biudzhet):
    poriadok = ["00_", "01_", "02_", "04_", "05_", "06_", "03_"]
    faily = sorted((x for x in P.rglob("*") if x.is_file() and x.name != "SHA256SUMS.txt"),
                   key=lambda x: (next((i for i, o in enumerate(poriadok) if x.relative_to(P).as_posix().startswith(o)), 9),
                                  x.relative_to(P).as_posix()))
    chastyny, potochna, rozmir, bachyv = [], [], 0, {}
    for f in faily:
        rel = f.relative_to(P).as_posix()
        rezhym = dlia_odnoho(rel, f)
        h = None
        if rezhym == "skip":
            blok = f"\n\n=== ФАЙЛ: {rel} === (лише в ZIP: двійковий або великий файл)\n"
        else:
            dani = f.read_bytes()
            h = hashlib.sha256(dani).hexdigest()
            if h in bachyv:
                blok = f"\n\n=== ФАЙЛ: {rel} ===\n(тотожний файлу {bachyv[h]} — байт у байт; текст не повторено)\n"
                h = None
            else:
                t = dani.decode("utf-8", "replace")
                if rezhym == "head":
                    t = "\n".join(t.splitlines()[:60]) + "\n… (далі — у ZIP)\n"
                blok = f"\n\n=== ФАЙЛ: {rel} ===\n````\n{t}\n````\n"
        if potochna and rozmir + len(blok) // 3 > biudzhet:
            chastyny.append(potochna)
            potochna, rozmir = [], 0
        if h:
            bachyv[h] = rel
        potochna.append(blok)
        rozmir += len(blok) // 3
    if chastyny and rozmir < biudzhet // 20:  # дрібний «хвіст» — до попередньої частини
        chastyny[-1] += potochna
    else:
        chastyny.append(potochna)
    shliakhy = []
    for i, ch in enumerate(chastyny, 1):
        nazva = f"{out_base}_odnym_failom.md" if len(chastyny) == 1 else f"{out_base}_chastyna{i}.md"
        shapka = (f"# {zaholovok} — пакет одним файлом" + (f", частина {i} з {len(chastyny)}" if len(chastyny) > 1 else "")
                  + "\n\nАвтор пакета: В'ячеслав Плескач. Кожен файл подано під заголовком «=== ФАЙЛ: <шлях> ===»; "
                  "великі таблиці й журнали змін — першими 60 рядками; двійкові файли — лише в ZIP.\n")
        pathlib.Path(nazva).write_text(shapka + "".join(ch), encoding="utf-8")
        shliakhy.append(pathlib.Path(nazva))
    return shliakhy


# ---------- складання ----------

def kontrol_symptomiv(skrypt, P, K, nenul):
    """Запускає скрипт контролю на теці пакета; повертає таблицю Markdown. «Не перевірено» — у nenul (перелік «чого бракує»);
    симптоми — лише в таблиці: це стан коду, а не нестача в пакеті."""
    if not skrypt.is_file():
        nenul.append(f"контроль симптомів: немає {skrypt.name}")
        return f"- контроль не виконано: немає `{skrypt.name}`"
    r = zapusk([sys.executable, "-I", str(skrypt), str(P), "--md", str(K / "kontrol_symptomiv.md"),
                "--json", str(K / "kontrol_symptomiv.json")], cwd=str(K), timeout=300)
    jf = K / "kontrol_symptomiv.json"
    if r.returncode == 2 or not jf.is_file():
        nenul.append(f"контроль симптомів: код {r.returncode} — {(r.stderr or r.stdout).strip()[:200]}")
        return f"- контроль не виконано (код {r.returncode})"
    for x in json.loads(jf.read_text(encoding="utf-8"))["perevirky"]:
        if x["stan"] == "не перевірено":
            nenul.append(f"контроль симптомів № {x['n']} ({x['opys']}): {x['stan']}")
    print(f"  контроль симптомів: код {r.returncode}")
    return (K / "kontrol_symptomiv.md").read_text(encoding="utf-8").strip()


def tema_konfig(cfg, tema):
    """Конфіг теми; bazova — успадкувати склад іншої теми (1.4): zapusky_zaminy — заміна запусків за id,
    ключі *_dodatkovo — доповнення переліків і словників базової теми."""
    t = dict(cfg["temy"][tema])
    if "bazova" not in t:
        return t
    b = json.loads(json.dumps(cfg["temy"][t["bazova"]]))
    zaminy = t.pop("zapusky_zaminy", {})
    b["zapusky"] = [zaminy.get(z["id"], z) for z in b.get("zapusky", [])]
    for k in [k for k in t if k.endswith("_dodatkovo")]:
        osn = k[:-len("_dodatkovo")]
        if isinstance(t[k], dict):
            b[osn] = {**b.get(osn, {}), **t[k]}
        else:
            b[osn] = list(b.get(osn, [])) + [x for x in t[k] if x not in b.get(osn, [])]
        del t[k]
    t.pop("bazova")
    b.update(t)
    return b


def kontrol_poperednii(skrypt, arkhiv_zip):
    """Контроль симптомів на пакеті попереднього раунду (розпакованому в тимчасову теку). → {n: (stan, vyvid)}."""
    import tempfile
    import zipfile
    with tempfile.TemporaryDirectory() as t:
        with zipfile.ZipFile(arkhiv_zip) as z:
            for i in z.infolist():
                pp = pathlib.PurePosixPath(i.filename)
                if pp.is_absolute() or ".." in pp.parts:
                    raise SystemExit(f"Небезпечний шлях в архіві {arkhiv_zip}: {i.filename}")
            z.extractall(t)
        korin = next(d for d in pathlib.Path(t).iterdir() if d.is_dir())
        jf = pathlib.Path(t) / "k.json"
        zapusk([sys.executable, "-I", str(skrypt), str(korin), "--json", str(jf)], cwd=t, timeout=600)
        if not jf.is_file():
            return {}
        return {str(x["n"]): (x["stan"], x["vyvid"]) for x in json.loads(jf.read_text(encoding="utf-8"))["perevirky"]}


def statusy_tablytsia(shliakh, pislia, do, do_dzherelo):
    """Таблиця стану знахідок (Markdown) і JSON з фактичними «до» і «після» контролю."""
    dani = json.loads(pathlib.Path(shliakh).read_text(encoding="utf-8"))

    def stan(slovnyk, ids):
        if not ids:
            return None
        chastyny = []
        for i in ids:
            st, vyv = slovnyk.get(str(i), ("не перевірено", "перевірки немає в контролі цієї версії"))
            chastyny.append(f"{st} ({i})" + (f": {vyv[:90]}" if st != "симптому немає" else ""))
        return "; ".join(chastyny)
    ryadky = ["| № | Статус | Етап, версія / коміт | Файл і функція | Вхід | Очікувано | До | Після | Тести | Залишок, неперевірене, рішення власника |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    rez = []
    for x in dani["punkty"]:
        d = stan(do, x.get("kontrol")) if do else None
        pis = stan(pislia, x.get("kontrol"))
        d = d or x.get("do") or ("контроль на пакеті попереднього раунду не запускався" if x.get("kontrol") else "—")
        pis = pis or x.get("pislia") or "—"
        y = dict(x, do_faktychno=d, pislia_faktychno=pis)
        rez.append(y)
        kom = [str(c).replace("|", "¦").replace("\n", " ") for c in
               (x["n"], x["status"], f"{x.get('etap', '')}: {x.get('versii', '')}", x.get("fail", ""), x.get("vkhid", ""),
                x.get("ochikuvano", ""), d, pis, x.get("testy", ""), x.get("zalyshok", ""))]
        ryadky.append("| " + " | ".join(kom) + " |")
    shapka = (f"Джерело «до» для перевірок контролю: {do_dzherelo}." if do else
              "Контроль на пакеті попереднього раунду не запускався (--poperednii не задано): «до» — з журналів етапів.")
    return shapka + "\n\n" + "\n".join(ryadky), rez


def testy_paketa(skrypt, arkhiv_zip, K, nenul):
    """Тести на заново розпакованому архіві (audyt_testy_paketa.py; № 35) → Markdown; проблеми — у nenul."""
    if not skrypt.is_file():
        nenul.append(f"тести пакета: немає {skrypt.name}")
        return f"- тести не запускалися: немає `{skrypt.name}`"
    r = zapusk([sys.executable, "-I", str(skrypt), "--arkhiv", str(arkhiv_zip), "--do-zvitu",
                "--md", str(K / "testy_paketa.md"), "--json", str(K / "testy_paketa.json")], cwd=str(K), timeout=3600)
    jf = K / "testy_paketa.json"
    if r.returncode == 2 or not jf.is_file():
        nenul.append(f"тести пакета: код {r.returncode} — {(r.stderr or r.stdout).strip()[-200:]}")
        return f"- тести не виконано (код {r.returncode})"
    d = json.loads(jf.read_text(encoding="utf-8"))
    for n in d["nabory"]:
        if n.get("stan") not in ("добре",):
            nenul.append(f"тести пакета, {n['nabir']}: {n.get('stan')} {n.get('lichba', '')}")
    for o in d["oboviazkovi"]:
        if not o["testiv"] or o["ne_proishly"]:
            nenul.append(f"тести пакета, обов'язкові {o['kliuch']}: тестів {o['testiv']}, не пройшли {len(o['ne_proishly'])}")
    print(f"  тести на розпакованому архіві: код {r.returncode}; {d['usogo']}")
    return (K / "testy_paketa.md").read_text(encoding="utf-8").strip()


def matrytsia_paketa(skrypt, edrsr, sdi, K, nenul):
    """Матриця «до / після» (audyt_matrytsia.py; 1.7) → Markdown; проблеми — у nenul. Клони — повні, з історією."""
    for nazva, d in (("edrsr-tool", edrsr), ("sdi-tools", sdi)):
        if not d or not (pathlib.Path(d) / ".git").exists():
            nenul.append(f"матриця «до / після»: немає клону {nazva} з git")
            return f"- матрицю не сформовано: немає клону {nazva}"
        if zapusk(["git", "-C", str(d), "rev-parse", "--is-shallow-repository"]).stdout.strip() == "true":
            nenul.append(f"матриця «до / після»: клон {nazva} без повної історії — коміти «до» недоступні")
            return f"- матрицю не сформовано: клон {nazva} без історії"
    r = zapusk([sys.executable, "-I", str(skrypt), "--edrsr", str(edrsr), "--sdi", str(sdi), "--out", str(K / "matrytsia")],
               cwd=str(K), timeout=3600)
    md = K / "matrytsia.md"
    if r.returncode or not md.is_file():
        nenul.append(f"матриця «до / після»: код {r.returncode} — {(r.stderr or r.stdout).strip()[-200:]}")
        if not md.is_file():
            return f"- матрицю не сформовано (код {r.returncode})"
    print(f"  матриця «до / після»: код {r.returncode} — {(r.stdout or '').strip().splitlines()[-1:]}")
    return md.read_text(encoding="utf-8").strip()


def zibraty_temu(tema, a, cfg, out, nemaie_vsi):
    t = tema_konfig(cfg, tema)
    data = a.data or datetime.date.today().isoformat()
    dd = datetime.date.fromisoformat(data).strftime("%d.%m.%Y")
    P = out / t["nazva"]
    if P.exists():
        shutil.rmtree(P)
    P.mkdir(parents=True)
    nemaie, versii = [], []
    kloni = [x for x in (a.kloni or "").split(":") if x] + [str(out / "_kloni")]
    robocha = out / "_kloni"
    robocha.mkdir(exist_ok=True)

    # 1. скіли
    for s in t["skily"]:
        teka = teka_skila(s["skil"], s["plahin"], cfg["koreni_skiliv"])
        if not teka:
            nemaie.append(f"скіл {s['skil']}: теку не знайдено")
            continue
        shutil.copytree(teka, P / s["kuda"], ignore=shutil.ignore_patterns(".in_use", "__pycache__"))
        pj = plagin_json(teka)
        if pj and s["plahin"]:
            shutil.copy2(next(p for p in [teka / "../../.claude-plugin/plugin.json", teka / "plugin.json"] if p.is_file()),
                         P / s["kuda"] / "plugin.json")
            versii.append(f"плагін {pj.get('name', s['plahin'])} {pj.get('version', '?')}")
    # 2. код
    for f in t["sdi_tools"]:
        s = TUT / f
        if s.is_file():
            d = P / "03_kod" / "sdi-tools" / f
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s, d)
        else:
            nemaie.append(f"sdi-tools: немає файла {f}")
    pj = TUT / ".claude-plugin" / "plugin.json"
    versii = list(dict.fromkeys(versii))
    if pj.is_file() and not any("sdi-tools" in v for v in versii):
        versii.append(f"плагін sdi-tools {json.loads(pj.read_text(encoding='utf-8')).get('version', '?')}")
    kloni_temy = {}
    for nazva, opys in t["repo"].items():
        dz = klon(nazva, opys, kloni, robocha, nemaie)
        kloni_temy[nazva] = dz
        if not dz:
            continue
        kom = zapusk(["git", "-C", str(dz), "log", "-1", "--format=%h %cs"]).stdout.strip()
        versii.append(f"{opys['repo'].split('/')[1]} {kom}")
        for f in faily_repo(dz, opys):
            s = dz / f
            if s.is_file():
                d = P / "03_kod" / nazva / f
                d.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(s, d)
    for kuda, opys in t.get("syri_faily", {}).items():
        for f in opys["faily"]:
            try:
                dani = zchytaty(f"https://raw.githubusercontent.com/{opys['repo']}/main/{f}")
                d = P / kuda / f
                d.parent.mkdir(parents=True, exist_ok=True)
                d.write_bytes(dani)
            except Exception as e:  # noqa: BLE001
                nemaie.append(f"{opys['repo']}/{f}: {e}")
    # 3. документи
    dok = pathlib.Path(a.dokumenty)
    for n in t["dokumenty"]:
        s = dok / f"claude_{n}.md"
        if s.is_file():
            (P / "04_dokumenty").mkdir(exist_ok=True)
            shutil.copy2(s, P / "04_dokumenty" / f"{n}.md")
        else:
            nemaie.append(f"документ проєкту «{n}.md»: немає в {dok}")
    shutil.copy2(TUT / "skily_audyt_instruktsiia_proektu.md", P / "01_Інструкція_проєкту_витяг.md")
    # 4. запуски
    K = P / "05_kontrolni_zapusky"
    K.mkdir()
    rezultaty, nenul = [], []
    if a.bez_zapuskiv:
        rezultaty = [(z, None, None, None) for z in t["zapusky"]]
    else:
        dysk = out / "_dysk_praktyky"
        if "dysk_praktyky" in t.get("pidhotovka", []):
            pidhotovka_dysk(dysk, nemaie)
            if dysk.is_dir():
                (P / "06_indeksy_i_dobirky").mkdir(exist_ok=True)
                for f in dysk.iterdir():
                    shutil.copy2(f, P / "06_indeksy_i_dobirky" / f.name)
        lpd = kloni_temy.get("case-law-supreme-court_lpd")
        if "lpd_skrypty" in t.get("pidhotovka", []):
            pidhotovka_lpd(lpd, nemaie)
        edrsr = teka_skila("edrsr-court-decisions", "edrsr-court-decisions", cfg["koreni_skiliv"])
        slovnyk = {"EDRSR": (edrsr / "scripts" / "edrsr.py") if edrsr else "edrsr.py", "T": TUT, "SKILY": TUT / "skills",
                   "LPD": lpd or "lpd", "DYSK": dysk, "K": K}
        for z in t["zapusky"]:
            kod, sek, pid, z_par = vykonaty(z, K, slovnyk, os.environ.copy())
            rezultaty.append((z_par, kod, sek, pid))
            print(f"  {z['id']}: код {kod}, {sek} с — {pid[:100]}")
            if kod and kod not in z.get("ochikuvani_kody", [0]):
                nenul.append(f"контрольний запуск {z['id']} ({z['opys']}): код виходу {kod} — див. {z['id']}.log")
        vyluch_28 = []
        if not a.z_uchasnykamy:
            zminy, dviikovi = zneosobyty(K)
            vyluch_28, perev_pdf = vyluchyty_neperevireni(K, dviikovi)   # 1.6 (аудит № 28, залишок)
            dviikovi = [f for f in dviikovi if f not in {v for v, _ in vyluch_28} and f not in perev_pdf]
            zvit = ["Знеособлення результатів контрольних запусків (skily_audyt.py " + VERSIIA + ", audyt_spilne.zneosobyty):",
                    "учасники справ і дати народження замінено позначками «[вилучено: …]»; значення не збережено.", ""]
            zvit += [f"- {f}: замін {n}" for f, n in zminy] or ["- текстових замін не було"]
            if perev_pdf:
                zvit += ["", "PDF перевірено за текстом — учасників справ і дат народження не знайдено:"]
                zvit += [f"- {f}" for f in perev_pdf]
            if vyluch_28:
                zvit += ["", "Вилучено з пакета (не знеособлюються або містять дані учасників):"]
                zvit += [f"- {f}: {p}" for f, p in vyluch_28]
            if dviikovi:
                zvit += ["", "Двійкові файли, які скрипт не переглядав (перевірити вручну, якщо містять дані учасників):"]
                zvit += [f"- {f}" for f in dviikovi]
            (K / "_ZNEOSOBLENNIA.txt").write_text("\n".join(zvit) + "\n", encoding="utf-8")
            print(f"  знеособлено: файлів {len(zminy)}, замін {sum(n for _, n in zminy)}; PDF перевірено {len(perev_pdf)}, "
                  f"вилучено з пакета {len(vyluch_28)}; двійкових не переглянуто {len(dviikovi)}")
        else:
            nemaie.append("пакет зібрано з --z-uchasnykamy: учасників справ не знеособлено — не передавати назовні")
        maks = cfg["maks_rozmir_failu_mb"] * 1024 * 1024
        vykl = [v for z in t["zapusky"] for v in z.get("vykliuchyty", [])]
        for f in sorted(K.rglob("*")):
            if not f.is_file():
                continue
            rel = f.relative_to(K).as_posix()
            if any(fnmatch.fnmatch(rel, v) for v in vykl) or f.stat().st_size > maks:
                if not any(fnmatch.fnmatch(rel, v) for v in vykl):
                    nemaie.append(f"результат запуску {rel} ({f.stat().st_size // 1048576} МБ) — не в пакеті через розмір")
                f.unlink()
        for d in sorted((x for x in K.rglob("*") if x.is_dir()), reverse=True):
            if not any(d.iterdir()):
                d.rmdir()
        prychyny = {v: "виключено з пакета (vykliuchyty конфігу)" for v in vykl}
        prychyny.update({f: "вилучено з пакета — " + p for f, p in vyluch_28})
        karta = karta_shliakhiv(K, rezultaty, prychyny)
        print(f"  карта шляхів: розбіжностей {len(karta)} — 05_kontrolni_zapusky/karta_shliakhiv.md")
    # 4а. контроль відомих симптомів на коді пакета (без мережі; і з --bez-zapuskiv)
    kontrol_md = ""
    if t.get("kontrol"):
        kontrol_md = kontrol_symptomiv(TUT / t["kontrol"], P, K, nenul)
    # 4б. стан знахідок з фактичними «до» і «після» (1.4)
    statusy_md = ""
    if t.get("statusy"):
        pislia = {}
        if (K / "kontrol_symptomiv.json").is_file():
            pislia = {str(x["n"]): (x["stan"], x["vyvid"]) for x in
                      json.loads((K / "kontrol_symptomiv.json").read_text(encoding="utf-8"))["perevirky"]}
        do, do_dz = {}, ""
        if a.poperednii and t.get("kontrol"):
            do = kontrol_poperednii(TUT / t["kontrol"], a.poperednii)
            hsh = hashlib.sha256(pathlib.Path(a.poperednii).read_bytes()).hexdigest()
            do_dz = (f"`{t['kontrol']}` поточної версії на пакеті `{pathlib.Path(a.poperednii).name}` "
                     f"(SHA-256 {hsh[:16]}…)")
            (K / "kontrol_do.json").write_text(json.dumps({"arkhiv": pathlib.Path(a.poperednii).name, "sha256": hsh,
                                                          "perevirky": {k: list(v) for k, v in do.items()}},
                                                         ensure_ascii=False, indent=1), encoding="utf-8")
            if not do:
                nenul.append("контроль на пакеті попереднього раунду не дав результату")
        statusy_md, rez = statusy_tablytsia(TUT / t["statusy"], pislia, do, do_dz)
        (K / "statusy_1_36.md").write_text(statusy_md + "\n", encoding="utf-8")
        (K / "statusy_1_36.json").write_text(json.dumps(rez, ensure_ascii=False, indent=1), encoding="utf-8")
    # 4в. матриця «до / після» (1.7)
    matr_md = ""
    if t.get("matrytsia"):
        matr_md = matrytsia_paketa(TUT / "audyt_matrytsia.py", kloni_temy.get("edrsr-tool"), TUT, K, nenul)
    # 5. завдання
    shablon = (TUT / t["shablon"]).read_text(encoding="utf-8")
    pomicheno = pathlib.Path(a.pomicheno).read_text(encoding="utf-8").strip() if a.pomicheno else "- нічого"
    vse_nemaie = nemaie + nenul
    nemaie_md = "\n".join(f"- {x[:1].upper()}{x[1:]}." for x in vse_nemaie) if vse_nemaie else "- Нічого з того, що збирає скрипт, не бракує."
    zavd = (shablon.replace("{DATA}", dd).replace("{VERSII}", "; ".join(versii) or "—")
            .replace("{TABLYTSIA_ZAPUSKIV}", tablytsia(rezultaty)).replace("{POMICHENO}", pomicheno)
            .replace("{NEMAIE}", nemaie_md).replace("{KONTROL}", kontrol_md or "- контроль симптомів для цієї теми не передбачено")
            .replace("{STATUSY}", statusy_md or "- таблицю стану для цієї теми не передбачено")
            .replace("{MATRYTSIA}", matr_md or "- матрицю для цієї теми не передбачено"))
    if not t.get("testy_paketa"):
        zavd = zavd.replace("{TESTY}", "- тести пакета для цієї теми не передбачено")
    (P / "00_ЗАВДАННЯ_АУДИТОРУ.md").write_text(zavd, encoding="utf-8")
    # 6. адреси, секрети, суми, архів, версія одним файлом
    sekrety, _ = znaity(P, zaminyty_noreply=True, rozshyrennia=TEKSTOVI, propustyty=())
    if sekrety:
        print("ПОМИЛКА: схоже на секрети — пакет не створено:\n  " + "\n  ".join(sekrety), file=sys.stderr)
        return 2, None
    sumy = spilni_sumy(P)
    base = out / t["nazva"]
    odn = odnym_failom(P, t["zaholovok"], str(base), a.biudzhet or cfg["biudzhet_tokeniv_chastyny"])
    for f in odn:
        shutil.copy2(f, P / f.name)
    arkhiv = out / f"{t['nazva']}_{data}.zip"
    pomylka = spilnyi_arkhiv(P, arkhiv, t["nazva"], sumy)
    if pomylka:
        print(f"ПОМИЛКА: {pomylka}", file=sys.stderr)
        return 2, None
    if t.get("testy_paketa"):
        # 6а. тести на заново розпакованому архіві (1.4; № 35) — скрипт із самого пакета; звіт додається в пакет,
        # архів і версія одним файлом перескладаються (інші файли ті самі — SHA256SUMS.txt)
        sk = P / "03_kod" / "sdi-tools" / t["testy_paketa"]
        nenul_do = len(nenul)
        testy_md = testy_paketa(sk if sk.is_file() else TUT / t["testy_paketa"], arkhiv, K, nenul)
        nove = nenul[nenul_do:]
        vse_nemaie = nemaie + nenul
        nemaie_md = "\n".join(f"- {x[:1].upper()}{x[1:]}." for x in vse_nemaie) if vse_nemaie else \
            "- Нічого з того, що збирає скрипт, не бракує."
        zavd = (P / "00_ЗАВДАННЯ_АУДИТОРУ.md").read_text(encoding="utf-8")
        zavd = zavd.replace("{TESTY}", testy_md)
        if nove:
            zavd = zavd.replace("- Нічого з того, що збирає скрипт, не бракує.", nemaie_md)
            for x in nove:
                if f"- {x[:1].upper()}{x[1:]}." not in zavd:
                    zavd = zavd.replace("## Помічено під час збирання", f"- {x[:1].upper()}{x[1:]}.\n\n## Помічено під час збирання", 1)
        (P / "00_ЗАВДАННЯ_АУДИТОРУ.md").write_text(zavd, encoding="utf-8")
        for f in odn:
            (P / f.name).unlink(missing_ok=True)
            f.unlink(missing_ok=True)
        arkhiv.unlink()
        sumy = spilni_sumy(P)
        odn = odnym_failom(P, t["zaholovok"], str(base), a.biudzhet or cfg["biudzhet_tokeniv_chastyny"])
        for f in odn:
            shutil.copy2(f, P / f.name)
        pomylka = spilnyi_arkhiv(P, arkhiv, t["nazva"], sumy)
        if pomylka:
            print(f"ПОМИЛКА: {pomylka}", file=sys.stderr)
            return 2, None

    shutil.copy2(P / "00_ЗАВДАННЯ_АУДИТОРУ.md", out / f"00_Завдання_аудитору_{tema}.md")
    vsogo = sum(1 for x in P.rglob("*") if x.is_file())
    print(f"ПАКЕТ {tema}: {arkhiv} ({arkhiv.stat().st_size // 1024} КБ, файлів {vsogo}); одним файлом: "
          + ", ".join(f"{f.name} (≈{len(f.read_text(encoding='utf-8')) // 3} токенів)" for f in odn))
    nemaie_vsi += [f"[{tema}] {x}" for x in vse_nemaie]
    return (1 if vse_nemaie else 0), arkhiv


def zibraty(a):
    cfg = konfig()
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if a.tema != "vsi" and a.tema not in cfg["temy"]:
        print(f"Немає теми {a.tema} у {KONFIG.name}: {', '.join(cfg['temy'])}", file=sys.stderr)
        return 2
    temy = list(cfg["temy"]) if a.tema == "vsi" else [a.tema]
    kody, nemaie = [], []
    for tema in temy:
        kod, _ = zibraty_temu(tema, a, cfg, out, nemaie)
        if kod == 2:
            return 2
        kody.append(kod)
    if nemaie:
        print("НЕМАЄ / НЕНУЛЬОВІ ЗАПУСКИ:\n  " + "\n  ".join(nemaie))
    return max(kody)


def main():
    ap = argparse.ArgumentParser(description="Пакет для зовнішнього аудиту скілів СДІ (sdi-tools skily_audyt.py " + VERSIIA + ")")
    sp = ap.add_subparsers(dest="komanda", required=True)
    z = sp.add_parser("zibraty", help="скласти пакет")
    z.add_argument("--tema", required=True, help="тема зі skily_audyt.json (edrsr, edrsr_r3, praktyka, praktyka_r3) або vsi")
    z.add_argument("--out", required=True, help="тека результату (пакети, zip, версії одним файлом)")
    z.add_argument("--kloni", help="теки з готовими клонами через «:» (назва теки = назва репозиторію)")
    z.add_argument("--dokumenty", default="/mnt/project", help="тека документів проєкту (claude_*.md), типово /mnt/project")
    z.add_argument("--bez-zapuskiv", action="store_true", help="не виконувати контрольні запуски")
    z.add_argument("--pomicheno", help="файл .md із зауваженнями агента для розділу «Помічено під час збирання»")
    z.add_argument("--data", help="дата пакета РРРР-ММ-ДД (типово — сьогодні)")
    z.add_argument("--biudzhet", type=int, help="бюджет токенів однієї частини версії одним файлом")
    z.add_argument("--poperednii", help="ZIP пакета попереднього раунду: контроль симптомів на ньому — колонка «до» (1.4)")
    z.add_argument("--z-uchasnykamy", action="store_true",
                   help="не знеособлювати результати запусків (лише для внутрішньої перевірки)")
    a = ap.parse_args()
    sys.exit(zibraty(a))


if __name__ == "__main__":
    main()
