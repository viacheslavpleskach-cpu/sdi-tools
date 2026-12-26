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
1.8 (20.12.2026; аудит практики, етап R3-5 — пакет раунду 4): bazova успадковується вкладено (praktyka_r4 → praktyka_r3 →
praktyka); statusy_nazva — ім'я таблиці стану; vykliuchyty_testy / kontrol_bez — тести й перевірки контролю, які не
запускаються взагалі (виклики Judex; рецензія раунду 3, § 5 п. 4), і в «до», і в «після»; testy_audytora + --dodatok-audytora
ZIP — тести аудитора (SHA-256 архіву звіряється з конфігом) на пакеті попереднього раунду і на цьому → {TESTY_AUDYTORA},
05_kontrolni_zapusky/testy_audytora.*; {TESTY_DO_PISLIA} — тести на розпакованому архіві: звіт попереднього пакета з тим
самим фільтром проти цього; zvirka_kopii — копії скриптів у 02_skily/*/scripts проти джерел у 03_kod (SHA-256, версії)
→ {ZVIRKA_KOPII}, 05_kontrolni_zapusky/zvirka_kopii.*; протокол передачі поза архівом: <архів>.sha256 і
<назва>_<дата>_protokol_peredachi.md (SHA-256 кінцевого ZIP, кількість файлів, входи й підсумки перевірок).
1.9.0 (21.12.2026; незалежний аудит ЄДРСР, рецензія раунду 3, № 44): маніфест експортованих байтів (manifest_bajtiv —
шлях, розмір і SHA-256 кожного файла пакета після знеособлення) поза архівом — <архів>.manifest.json; кінцевий ZIP
звіряється з ним точно (pereviryty_zip: зайвий, відсутній, повторний чи змінений файл, небезпечне ім'я — пакет не
створено, код 2); у протоколі передачі — SHA-256 маніфесту. Звіт знеособлення без обіцянки повного знеособлення
(«потрібна ручна перевірка»; патч аудитора).
1.14.0 (26.12.2026): команда zapyt — запит аудитору, який читає репозиторії напряму через GitHub (audyt_zapyt.py).
1.13.1 (22.12.2026; № 301): зупинка тестів пакета через різні копії скриптів — у переліку «чого бракує».
1.13.0 (22.12.2026; аудит практики, «Можливості покращення» пакета раунду 5): коміт кожного репозиторію — у протоколі
передачі й у переліку версій завдання з позначкою, якщо його немає в origin/main або файли змінено без коміту (пакет
раунду 5 називав 4697f3b, а після перенесення поверх main цей коміт дістав інший номер).
1.12.0 (21.12.2026; аудит практики, пакет раунду 5): тема praktyka_r5 (bazova praktyka_r4; вузьке завдання — перенесення
патчів R4 Plus, виправлення виводу ◊, рішення власника; тести аудитора з Praktyka_R4_plus.zip); рішення останньої
рецензії в таблиці стану — rishennia_r4 (раніше лише rishennia_r3); statusy_u_zavdanni — у завданні лише названі №, повна
таблиця — у 05_kontrolni_zapusky/<statusy_nazva>.md; --dodatkovi-rezultaty ТЕКА — результати, отримані поза скриптом
(напр. P19 на NAS), у 05_kontrolni_zapusky/dodatkovi/ (знеособлюються разом з рештою); без аргументу для теми з ключем
dodatkovi_rezultaty — рядок у «чого бракує».
1.11.0 (21.12.2026; аудит ЄДРСР, рецензія R4, № 56, патч аудитора): у знеособленій копії пакета опис кешу текстів
_manifest.json (суми ДО знеособлення) перейменовується на _manifest_dzherela.json з поясненням у _ZNEOSOBLENNIA.txt —
передані байти звіряються лише за зовнішнім .zip.manifest.json; робочий кеш не змінюється.
1.10.0 (21.12.2026; незалежний аудит ЄДРСР, рецензія раунду 3, черга Г — пакет R4, № 46): тема edrsr_r4 (bazova
edrsr_r3; edrsr_vybirka.py, test_skily_audyt.py, test_audyt_spilne.py — зразки секретів у них збираються під час запуску,
тож перевірка секретів пакета їх пропускає; edrsr-indeks — з клону разом із perevirka.yml, .github/*.py і CHANGELOG.md);
матриця отримує й клон edrsr-indeks (--indeks в audyt_matrytsia.py 1.3.0: тести-скрипти процесів, № 49).
1.8.3 (21.12.2026; «Можливості покращення» R4): у протоколі передачі — SHA-256 і коміт кожного файла
03_kod/sdi-tools/dani/ пакета (dani_v_paketi); у шаблоні praktyka_r4 — zapusky.json позначено «лише з контрольними запусками».
1.8.2 (21.12.2026; рецензія раунду 4 аудиту практики, Н22): testy_audytora.md записується в пакет (на нього посилається
завдання); у протоколі передачі — команда для файла хешу з доданим під час передачі суфіксом .txt; у пакет praktyka_r4 —
dani/vpvs_docx_etalon.csv (лише агрегати: слова, номери, SHA-256 — без тексту актів).
1.8.1 (20.12.2026; реєстр пропозицій № 249): testy_audytora.ochikuvani_vidminnosti — {тест: причина} відомих за задумом
невдач тестів аудитора: у таблиці — «відмінність за задумом» з причиною, у «чого бракує» й коді виходу не враховуються;
нова невдача, падіння процесу без розібраних тестів і «очікувана» відмінність, що зникла (тест пройшов), — видно.

Запуск (з будь-якої теки, окрім теки скрипта; спершу — скіл «sdi-tools», get.sh):
  python3 -I <sdi-tools>/skily_audyt.py zibraty --tema edrsr|praktyka|vsi --out /home/claude/audyt \
      [--kloni /home/claude/repos:/home/claude] [--dokumenty /mnt/project] [--bez-zapuskiv] [--pomicheno <файл .md>]
      [--data РРРР-ММ-ДД] [--biudzhet 300000] [--poperednii <ZIP пакета попереднього раунду>]
      [--dodatok-audytora <ZIP додатка аудитора з тестами>]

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
import zipfile
import sys
import time
import urllib.request

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # під python3 -I тека скрипта не в sys.path
from audyt_spilne import SEKRETY, VLASNYK_NOREPLY, arkhiv as spilnyi_arkhiv, sumy as spilni_sumy, znaity, zneosobyty, vyluchyty_neperevireni  # noqa: E402,F401
VERSIIA = "1.14.0"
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

def bez_arg(slovnyk, kliuch):
    """{N: причина} → ["--bez", "N=причина", …] (для --vykliuchyty — kliuch="--vykliuchyty")."""
    rez = []
    for k, v in (slovnyk or {}).items():
        rez += [kliuch, f"{k}={v}"]
    return rez


def kontrol_symptomiv(skrypt, P, K, nenul, bez=None):
    """Запускає скрипт контролю на теці пакета; повертає таблицю Markdown. «Не перевірено» — у nenul (перелік «чого бракує»);
    симптоми — лише в таблиці: це стан коду, а не нестача в пакеті."""
    if not skrypt.is_file():
        nenul.append(f"контроль симптомів: немає {skrypt.name}")
        return f"- контроль не виконано: немає `{skrypt.name}`"
    r = zapusk([sys.executable, "-I", str(skrypt), str(P), "--md", str(K / "kontrol_symptomiv.md"),
                "--json", str(K / "kontrol_symptomiv.json")] + bez_arg(bez, "--bez"), cwd=str(K), timeout=300)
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
    b = json.loads(json.dumps(tema_konfig(cfg, t["bazova"])))   # 1.8: вкладене успадкування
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


def kontrol_poperednii(skrypt, arkhiv_zip, bez=None):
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
        zapusk([sys.executable, "-I", str(skrypt), str(korin), "--json", str(jf)] + bez_arg(bez, "--bez"),
               cwd=t, timeout=600)
        if not jf.is_file():
            return {}
        return {str(x["n"]): (x["stan"], x["vyvid"]) for x in json.loads(jf.read_text(encoding="utf-8"))["perevirky"]}


def rishennia_retsenzii(x):
    """1.12.0: рішення останньої рецензії за пунктом — « (рецензія R4: …)»; новіший раунд має перевагу."""
    for k in sorted((k for k in x if re.fullmatch(r"rishennia_r\d+", k)), key=lambda k: -int(k[11:])):
        if x[k]:
            return f" (рецензія R{k[11:]}: {x[k]})"
    return ""


def statusy_tablytsia(shliakh, pislia, do, do_dzherelo, tilky=None):
    """Таблиця стану знахідок (Markdown) і JSON з фактичними «до» і «після» контролю. tilky — лише ці № (1.12.0)."""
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
        if tilky is not None and str(x["n"]) not in {str(n) for n in tilky}:
            continue
        d = stan(do, x.get("kontrol")) if do else None
        pis = stan(pislia, x.get("kontrol"))
        d = d or x.get("do") or ("контроль на пакеті попереднього раунду не запускався" if x.get("kontrol") else "—")
        pis = pis or x.get("pislia") or "—"
        y = dict(x, do_faktychno=d, pislia_faktychno=pis)
        rez.append(y)
        kom = [str(c).replace("|", "¦").replace("\n", " ") for c in
               (x["n"], x["status"] + rishennia_retsenzii(x),
                f"{x.get('etap', '')}: {x.get('versii', '')}", x.get("fail", ""), x.get("vkhid", ""),
                x.get("ochikuvano", ""), d, pis, x.get("testy", ""), x.get("zalyshok", ""))]
        ryadky.append("| " + " | ".join(kom) + " |")
    shapka = (f"Джерело «до» для перевірок контролю: {do_dzherelo}." if do else
              "Контроль на пакеті попереднього раунду не запускався (--poperednii не задано): «до» — з журналів етапів.")
    return shapka + "\n\n" + "\n".join(ryadky), rez


def testy_paketa(skrypt, arkhiv_zip, K, nenul, vykliuchyty=None):
    """Тести на заново розпакованому архіві (audyt_testy_paketa.py; № 35) → Markdown; проблеми — у nenul."""
    if not skrypt.is_file():
        nenul.append(f"тести пакета: немає {skrypt.name}")
        return f"- тести не запускалися: немає `{skrypt.name}`"
    r = zapusk([sys.executable, "-I", str(skrypt), "--arkhiv", str(arkhiv_zip), "--do-zvitu",
                "--md", str(K / "testy_paketa.md"), "--json", str(K / "testy_paketa.json")]
               + bez_arg(vykliuchyty, "--vykliuchyty"), cwd=str(K), timeout=3600)
    jf = K / "testy_paketa.json"
    if r.returncode == 2 or not jf.is_file():
        nenul.append(f"тести пакета: код {r.returncode} — {(r.stderr or r.stdout).strip()[-200:]}")
        return f"- тести не виконано (код {r.returncode})"
    d = json.loads(jf.read_text(encoding="utf-8"))
    if d.get("zupyneno"):
        nenul.append(f"тести пакета не запускалися: {d['zupyneno']}")
    for n in d["nabory"]:
        if n.get("stan") not in ("добре",):
            nenul.append(f"тести пакета, {n['nabir']}: {n.get('stan')} {n.get('lichba', '')}")
    for o in d["oboviazkovi"]:
        if not o["testiv"] or o["ne_proishly"]:
            nenul.append(f"тести пакета, обов'язкові {o['kliuch']}: тестів {o['testiv']}, не пройшли {len(o['ne_proishly'])}")
    print(f"  тести на розпакованому архіві: код {r.returncode}; {d['usogo']}")
    return (K / "testy_paketa.md").read_text(encoding="utf-8").strip()


def matrytsia_paketa(skrypt, edrsr, sdi, K, nenul, indeks=None):
    """Матриця «до / після» (audyt_matrytsia.py; 1.7) → Markdown; проблеми — у nenul. Клони — повні, з історією.
    1.10.0: indeks — клон edrsr-indeks (тести-скрипти процесів); без історії — не передається, з попередженням."""
    for nazva, d in (("edrsr-tool", edrsr), ("sdi-tools", sdi)):
        if not d or not (pathlib.Path(d) / ".git").exists():
            nenul.append(f"матриця «до / після»: немає клону {nazva} з git")
            return f"- матрицю не сформовано: немає клону {nazva}"
        if zapusk(["git", "-C", str(d), "rev-parse", "--is-shallow-repository"]).stdout.strip() == "true":
            nenul.append(f"матриця «до / після»: клон {nazva} без повної історії — коміти «до» недоступні")
            return f"- матрицю не сформовано: клон {nazva} без історії"
    dod = []
    if indeks and (pathlib.Path(indeks) / ".git").exists():
        if zapusk(["git", "-C", str(indeks), "rev-parse", "--is-shallow-repository"]).stdout.strip() == "true":
            nenul.append("матриця «до / після»: клон edrsr-indeks без повної історії — тести процесів без «до»")
        else:
            dod = ["--indeks", str(indeks)]
    r = zapusk([sys.executable, "-I", str(skrypt), "--edrsr", str(edrsr), "--sdi", str(sdi), *dod, "--out", str(K / "matrytsia")],
               cwd=str(K), timeout=3600)
    md = K / "matrytsia.md"
    if r.returncode or not md.is_file():
        nenul.append(f"матриця «до / після»: код {r.returncode} — {(r.stderr or r.stdout).strip()[-200:]}")
        if not md.is_file():
            return f"- матрицю не сформовано (код {r.returncode})"
    print(f"  матриця «до / після»: код {r.returncode} — {(r.stdout or '').strip().splitlines()[-1:]}")
    return md.read_text(encoding="utf-8").strip()


VERSIIA_RE = re.compile(r"""^(?:VERSION|VERSIA|VERSIIA|__version__)\s*=\s*["']([^"']+)["']""", re.M)


def _versiia(f):
    try:
        m = VERSIIA_RE.search(f.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return ""
    return m.group(1) if m else ""


def zvirka_kopii(P):
    """1.8: копії скриптів у 02_skily/*/scripts/ проти джерел у 03_kod/ (крім копій sdi-tools/skills/) — за іменем файла
    і найдовшим спільним кінцем шляху; SHA-256 і рядок версії. → [{kopiia, dzherelo, stan, versii}]."""
    P = pathlib.Path(P)
    dzherela = [f for f in (P / "03_kod").rglob("*.py")
                if f.is_file() and "skills" not in f.relative_to(P / "03_kod").parts[1:2]] if (P / "03_kod").is_dir() else []
    rez = []
    for k in sorted((P / "02_skily").glob("*/scripts/**/*.py")):
        rel = k.relative_to(P / "02_skily").parts[2:]          # шлях усередині scripts/
        kand = [f for f in dzherela if f.name == k.name]
        if not kand:
            rez.append({"kopiia": k.relative_to(P).as_posix(), "dzherelo": "", "stan": "джерела в пакеті немає",
                        "versii": _versiia(k)})
            continue

        def spilne(f):
            a, b = list(reversed(rel)), list(reversed(f.relative_to(P / "03_kod").parts))
            n = 0
            while n < min(len(a), len(b)) and a[n] == b[n]:
                n += 1
            return n
        d = max(kand, key=spilne)
        hk, hd = (hashlib.sha256(x.read_bytes()).hexdigest() for x in (k, d))
        vk, vd = _versiia(k), _versiia(d)
        rez.append({"kopiia": k.relative_to(P).as_posix(), "dzherelo": d.relative_to(P).as_posix(),
                    "stan": "збігається" if hk == hd else "різниться",
                    "versii": vk if vk == vd else f"{vk or '—'} / {vd or '—'}", "sha256": hk[:16]})
    return rez


def zvirka_kopii_md(rez):
    if not rez:
        return "- копій скриптів у `02_skily/*/scripts/` немає"
    r = ["| Копія (02_skily) | Джерело (03_kod) | Стан | Версія (копія / джерело) |", "|---|---|---|---|"]
    r += [f"| `{x['kopiia']}` | {('`' + x['dzherelo'] + '`') if x['dzherelo'] else '—'} | {x['stan']} | {x['versii'] or '—'} |"
          for x in rez]
    n = sum(1 for x in rez if x["stan"] == "збігається")
    return f"Копії скриптів скілів проти джерел у пакеті: збігаються {n} з {len(rez)} (побайтово, SHA-256).\n\n" + "\n".join(r)


UT_ZAHOLOVOK = re.compile(r"^(\w+) \(([\w.]+)\)(?: \[[^\]]*\])?\s*\.\.\.", re.M)
UT_STAN = re.compile(r"(?:^|\s)(ok|FAIL|ERROR|skipped\b.*|expected failure|unexpected success)\s*$")
UT_NAZVY = {"ok": "OK", "FAIL": "FAIL", "ERROR": "ERROR", "expected failure": "очікувана невдача",
            "unexpected success": "неочікуваний успіх"}


def rozibraty_unittest(vyvid):
    """Вивід unittest -v → {Клас.тест: OK / FAIL / ERROR / пропущено / …} (1.8; тести аудитора)."""
    rez = {}
    zah = list(UT_ZAHOLOVOK.finditer(vyvid))
    for i, m in enumerate(zah):
        kinets = zah[i + 1].start() if i + 1 < len(zah) else len(vyvid)
        seg = vyvid[m.end():kinets]
        for stop in ("\n\n=====", "\n=====", "\n-----", "\nRan "):
            if stop in seg:
                seg = seg[:seg.index(stop)]
        stan = "невідомо"
        for ryadok in seg.splitlines():
            s2 = UT_STAN.search(ryadok.strip())
            if s2:
                st = s2.group(1)
                stan = "пропущено" if st.startswith("skipped") else UT_NAZVY.get(st, st)
        nazva, dzh = m.group(1), m.group(2)
        povna = dzh if dzh.endswith("." + nazva) else f"{dzh}.{nazva}"
        if povna.startswith("__main__."):
            povna = povna[len("__main__."):]
        rez[povna] = stan
    return rez


def otsinka_audytora(testy, kod, ochikuvani):
    """1.8.1: результат файла тестів аудитора на цьому пакеті → {nespodivani, za_zadumom, znykly}.
    ochikuvani — {тест: причина}: відома за задумом невдача (не нестача пакета)."""
    ochikuvani = ochikuvani or {}
    if not testy:
        return {"nespodivani": [f"процес: код {kod}, тестів не розібрано"] if kod else [], "za_zadumom": [], "znykly": []}
    ne_ok = [n for n, st in testy.items() if st not in ("OK", "пропущено")]
    return {"nespodivani": [n for n in ne_ok if n not in ochikuvani],
            "za_zadumom": [n for n in ne_ok if n in ochikuvani],
            "znykly": [n for n in ochikuvani if testy.get(n) == "OK"]}


def testy_audytora(opys, dodatok, do_zip, P, K, nenul):
    """1.8: тести з додатка аудитора (ZIP; SHA-256 звіряється з конфігом) на пакеті попереднього раунду («до») і на цьому
    («після»); кожен файл: python3 -B -E -s <файл> <корінь пакета>, мережу закрито, HOME і кеші тимчасові, корінь — копія.
    → Markdown; 05_kontrolni_zapusky/testy_audytora.json і журнали testy_audytora/<файл>_<до|після>.txt."""
    import tempfile
    import zipfile
    if not dodatok:
        nenul.append("тести аудитора: --dodatok-audytora не задано")
        return "- тести аудитора не запускалися: --dodatok-audytora не задано"
    h = hashlib.sha256(pathlib.Path(dodatok).read_bytes()).hexdigest()
    if h != opys["sha256"]:
        nenul.append(f"тести аудитора: SHA-256 додатка {h[:16]}… не збігається з конфігом")
        return f"- тести аудитора не запускалися: інший архів (SHA-256 {h[:16]}…)"
    zh = K / "testy_audytora"
    zh.mkdir(exist_ok=True)
    rez = {"dodatok": pathlib.Path(dodatok).name, "sha256": h, "faily": {}}
    rozibrano = {}
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        dod = t / "dodatok"
        with zipfile.ZipFile(dodatok) as z:
            for i in z.infolist():
                pp = pathlib.PurePosixPath(i.filename)
                if pp.is_absolute() or ".." in pp.parts:
                    raise SystemExit(f"Небезпечний шлях в архіві {dodatok}: {i.filename}")
            z.extractall(dod)
        korinni = {}
        if do_zip:
            with zipfile.ZipFile(do_zip) as z:
                for i in z.infolist():
                    pp = pathlib.PurePosixPath(i.filename)
                    if pp.is_absolute() or ".." in pp.parts:
                        raise SystemExit(f"Небезпечний шлях в архіві {do_zip}: {i.filename}")
                z.extractall(t / "do")
            korinni["до"] = next(d for d in (t / "do").iterdir() if d.is_dir())
        else:
            nenul.append("тести аудитора: --poperednii не задано — колонки «до» немає")
        korinni["після"] = t / "pislia" / P.name
        shutil.copytree(P, korinni["після"], ignore=shutil.ignore_patterns("*_chastyna*.md", "*_odnym_failom.md"))
        env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
        bez = "http://127.0.0.1:9"
        env.update(HTTPS_PROXY=bez, HTTP_PROXY=bez, https_proxy=bez, http_proxy=bez, NO_PROXY="", no_proxy="",
                   HOME=str(t / "home"), XDG_CACHE_HOME=str(t / "kesh"), PYTHONDONTWRITEBYTECODE="1")
        (t / "home").mkdir()
        for f in opys["faily"]:
            rez["faily"][f] = {}
            for etap, korin in korinni.items():
                r = zapusk([sys.executable, "-B", "-E", "-s", str(dod / f), str(korin)], cwd=str(dod), timeout=1800, env=env)
                vyvid = ((r.stdout or "") + (r.stderr or "")).replace(str(t), "<тимч>")
                (zh / f"{pathlib.Path(f).stem}_{'do' if etap == 'до' else 'pislia'}.txt").write_text(vyvid, encoding="utf-8")
                testy = rozibraty_unittest(vyvid)
                if etap == "після":
                    rozibrano[f] = bool(testy) or r.returncode == 0
                if not testy:     # не unittest (test_matrix.py): за кодом виходу й останнім рядком
                    ost = [x for x in vyvid.strip().splitlines() if x.strip()][-1:] or [""]
                    testy = {f: "OK" if r.returncode == 0 else f"код {r.returncode}: {ost[0][:120]}"}
                rez["faily"][f][etap] = {"kod": r.returncode, "testy": testy}
    ryadky = ["| Файл | Тест | До (попередній пакет) | Після (цей пакет) |", "|---|---|---|---|"]
    pidsumok = []
    for f, etapy in rez["faily"].items():
        imena = list(dict.fromkeys(list(etapy.get("до", {}).get("testy", {})) + list(etapy.get("після", {}).get("testy", {}))))
        och = opys.get("ochikuvani_vidminnosti", {})
        for n in imena:
            pis_st = etapy.get('після', {}).get('testy', {}).get(n, '—')
            if n in och and pis_st not in ("OK", "—"):
                pis_st = f"{pis_st} — відмінність за задумом: {och[n]}"
            ryadky.append(f"| `{f}` | {n} | {etapy.get('до', {}).get('testy', {}).get(n, '—')} | {pis_st} |")
        for etap in ("до", "після"):
            if etap in etapy:
                tt = list(etapy[etap]["testy"].values())
                pidsumok.append(f"`{f}`, {etap}: OK {tt.count('OK')} з {len(tt)} (код {etapy[etap]['kod']})")
        pis = etapy.get("після", {})
        if pis:
            o = otsinka_audytora(pis.get("testy", {}) if rozibrano.get(f) else {}, pis.get("kod"), opys.get("ochikuvani_vidminnosti"))
            pis["otsinka"] = o
            if o["nespodivani"]:
                nenul.append(f"тести аудитора `{f}` на цьому пакеті: не пройшли {', '.join(o['nespodivani'])} — див. testy_audytora.md")
            if o["znykly"]:
                nenul.append(f"тести аудитора `{f}`: очікувана відмінність не підтвердилася (тест пройшов) — {', '.join(o['znykly'])}")
            if o["za_zadumom"]:
                pidsumok.append(f"`{f}`, після: відмінність за задумом — {', '.join(o['za_zadumom'])}")
    (K / "testy_audytora.json").write_text(json.dumps(rez, ensure_ascii=False, indent=1), encoding="utf-8")
    print("  тести аудитора: " + "; ".join(pidsumok))
    return (f"Додаток аудитора `{rez['dodatok']}` (SHA-256 `{h}`), файли: {', '.join('`' + f + '`' for f in opys['faily'])}. "
            "Кожен файл — окремим процесом на копії пакета, без мережі; журнали — `05_kontrolni_zapusky/testy_audytora/`.\n\n"
            + "; ".join(pidsumok) + ".\n\n" + "\n".join(ryadky))


def testy_do_pislia(do_zip, K, vykliuchyty):
    """1.8: тести на розпакованому архіві — звіт попереднього пакета (05_kontrolni_zapusky/testy_paketa.json) з тим
    самим фільтром vykliuchyty проти звіту цього пакета, за наборами."""
    import zipfile
    pis = K / "testy_paketa.json"
    if not pis.is_file():
        return "- порівняння не виконано: звіту тестів цього пакета немає"
    pis = json.loads(pis.read_text(encoding="utf-8"))
    do = None
    if do_zip:
        with zipfile.ZipFile(do_zip) as z:
            imia = next((n for n in z.namelist() if n.endswith("05_kontrolni_zapusky/testy_paketa.json")), None)
            if imia:
                do = json.loads(z.read(imia).decode("utf-8"))
    vykl = list((vykliuchyty or {}).keys())

    def lich(rez):
        out = {}
        for n in rez["nabory"]:
            l = {}
            for x in n.get("testy", []):
                st = "виключено" if any(k in x["test"] for k in vykl) else x["stan"]
                l[st] = l.get(st, 0) + 1
            out[n["nabir"]] = l if n.get("testy") else {n.get("stan", "—"): 0}
        return out
    ld, lp = (lich(do) if do else {}), lich(pis)

    def f(l):
        if not l:
            return "—"
        return ", ".join(f"{k} {v}" if v else k for k, v in sorted(l.items()))
    r = [f"Фільтр в обох колонках: {', '.join('`' + k + '`' for k in vykl) or 'немає'} (у «до» — вилучено з лічби звіту "
         "попереднього пакета; у «після» — не запускалися).", "",
         "| Набір | До (звіт попереднього пакета) | Після (цей пакет) |", "|---|---|---|"]
    for n in list(dict.fromkeys(list(ld) + list(lp))):
        r.append(f"| {n} | {f(ld.get(n))} | {f(lp.get(n))} |")

    def razom(l):
        s = {}
        for x in l.values():
            for k, v in x.items():
                s[k] = s.get(k, 0) + v
        return s
    r += ["", f"Разом: до — {f(razom(ld))}; після — {f(razom(lp))}."]
    return "\n".join(r)


def stan_komitu(d):
    """1.13.0: останній коміт клону d → «<коміт> <дата>»; далі — «НЕ в main», якщо origin/main його не містить, і «є зміни
    без коміту» (відстежувані файли). Номер коміту поза main після rebase зникне, і аудитор його не знайде."""
    def git(*a):
        return subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True, timeout=60)
    try:
        k = git("log", "-1", "--format=%h %cs")
        if k.returncode or pathlib.Path(git("rev-parse", "--show-toplevel").stdout.strip()).resolve() != pathlib.Path(d).resolve():
            return "не в git"
        zauv = []
        m = git("merge-base", "--is-ancestor", "HEAD", "origin/main").returncode
        if m:
            zauv.append("НЕ в main" if m == 1 else "origin/main невідомий")
        if git("status", "--porcelain", "--untracked-files=no").stdout.strip():
            zauv.append("є зміни без коміту")
        return "; ".join([k.stdout.strip(), *zauv])
    except (OSError, subprocess.SubprocessError):
        return "не в git"


def dani_v_paketi(P):
    """1.8.3: файли 03_kod/sdi-tools/dani/ у пакеті → {шлях: «SHA-256 · коміт»} для протоколу передачі. Аудитор звіряє
    еталон саме з цим хешем; коміт — останній, що змінював файл у клоні sdi-tools (рецензія R4: SHA еталона в рецензії
    не збігся з жодною ревізією репозиторію)."""
    d = pathlib.Path(P) / "03_kod" / "sdi-tools" / "dani"
    rez = {}
    for f in sorted(d.rglob("*")) if d.is_dir() else []:
        if not f.is_file():
            continue
        rel = f.relative_to(pathlib.Path(P) / "03_kod" / "sdi-tools").as_posix()
        try:
            k = subprocess.run(["git", "-C", str(TUT), "log", "-1", "--format=%h", "--", rel], capture_output=True,
                               text=True, timeout=30).stdout.strip() or "не в git"
        except (OSError, subprocess.SubprocessError):
            k = "не в git"
        rez[f"`{rel}`"] = f"`{hashlib.sha256(f.read_bytes()).hexdigest()}` · {k}"
    return rez


def protokol_peredachi(arkhiv, dani, zaholovok):
    """1.8: протокол передачі поза архівом (рецензія раунду 3, № 35: «хеш кінцевого ZIP — зовнішнім протоколом»):
    <архів>.sha256 у форматі sha256sum і <назва архіву без .zip>_protokol_peredachi.md. → шлях протоколу."""
    arkhiv = pathlib.Path(arkhiv)
    h = hashlib.sha256(arkhiv.read_bytes()).hexdigest()
    pathlib.Path(str(arkhiv) + ".sha256").write_text(f"{h}  {arkhiv.name}\n", encoding="utf-8")
    r = [f"# Протокол передачі: {zaholovok}", "",
         f"Сформовано {datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} скриптом "
         f"`skily_audyt.py` {VERSIIA}. Протокол — поза архівом: архів не може містити власного хешу.", "",
         "| Поле | Значення |", "|---|---|",
         f"| Архів | `{arkhiv.name}` |", f"| SHA-256 | `{h}` |", f"| Розмір, байт | {arkhiv.stat().st_size} |"]
    for k, v in dani.items():
        if isinstance(v, dict):
            for k2, v2 in v.items():
                r.append(f"| {k}: {k2} | {v2} |")
        else:
            r.append(f"| {k} | {v} |")
    r += ["", f"Перевірка: `sha256sum -c {arkhiv.name}.sha256` у теці з архівом.",
          f"Якщо під час передачі додано .txt, виконайте `sha256sum -c {arkhiv.name}.sha256.txt`."]
    f = arkhiv.with_name(arkhiv.stem + "_protokol_peredachi.md")
    f.write_text("\n".join(r) + "\n", encoding="utf-8")
    return f


def oznachyty_manifest_dzherela(K):
    """Відокремити описи кешу текстів від маніфесту експортованих байтів у копії для аудиту."""
    root = pathlib.Path(K)
    moved = []
    for src in sorted(root.rglob('_manifest.json')):
        data = json.loads(src.read_text(encoding='utf-8'))
        if not isinstance(data, dict) or not isinstance(data.get('teksty'), dict):
            continue
        dst = src.with_name('_manifest_dzherela.json')
        if dst.exists() or dst.is_symlink():
            raise FileExistsError(dst)
        src.rename(dst)
        moved.append(dst.relative_to(root).as_posix())
    if not moved:
        return []
    return ["", "Суми в наведених описах кешу стосуються текстів до знеособлення.",
            "Звіряйте передані файли за зовнішнім .zip.manifest.json. Копію не використовуйте як робочий кеш.",
            *["- " + name for name in moved]]


def manifest_bajtiv(P):
    """1.9.0 (аудит ЄДРСР R3 № 44): маніфест експортованих байтів — кожен файл пакета після знеособлення й вилучення
    {відносний шлях: {bajtiv, sha256}}; це саме те, що отримає аудитор."""
    P = pathlib.Path(P)
    return {f.relative_to(P).as_posix(): {"bajtiv": f.stat().st_size, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
            for f in sorted(x for x in P.rglob("*") if x.is_file())}


def pereviryty_zip(arkhiv_zip, manifest, korin=""):
    """1.9.0 (№ 44): кінцевий ZIP — точно маніфест: жодного зайвого, відсутнього, повторного чи небезпечного імені,
    кожен файл — ті самі байти (розмір і SHA-256). → перелік розбіжностей (порожній — збігається)."""
    p, bachyly = [], set()
    pref = f"{korin}/" if korin else ""
    with zipfile.ZipFile(arkhiv_zip) as z:
        for i in z.infolist():
            if i.is_dir():
                continue
            n = i.filename
            if n.startswith("/") or ".." in n.split("/") or (pref and not n.startswith(pref)):
                p.append(f"небезпечне чи стороннє ім'я в архіві: {n}")
                continue
            rel = n[len(pref):]
            if rel in bachyly:
                p.append(f"повторне ім'я в архіві: {rel}")
                continue
            bachyly.add(rel)
            if rel not in manifest:
                p.append(f"зайвий файл в архіві (немає в маніфесті): {rel}")
                continue
            dani = z.read(i)
            m = manifest[rel]
            if len(dani) != m["bajtiv"] or hashlib.sha256(dani).hexdigest() != m["sha256"]:
                p.append(f"SHA-256 чи розмір не збігаються з маніфестом: {rel}")
    p += [f"в архіві немає файла з маніфесту: {rel}" for rel in sorted(set(manifest) - bachyly)]
    return p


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
    komity = {"sdi-tools": stan_komitu(TUT)}
    if komity["sdi-tools"] != "не в git":
        versii.append(f"sdi-tools {komity['sdi-tools']}")
    for nazva, opys in t["repo"].items():
        dz = klon(nazva, opys, kloni, robocha, nemaie)
        kloni_temy[nazva] = dz
        if not dz:
            continue
        kom = komity[opys["repo"].split("/")[1]] = stan_komitu(dz)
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
    # 1.12.0: результати, отримані поза скриптом (P19 на NAS тощо), — до знеособлення
    dod_rez = getattr(a, "dodatkovi_rezultaty", None)
    if dod_rez:
        shutil.copytree(dod_rez, K / "dodatkovi", ignore=shutil.ignore_patterns("__pycache__"))
        if a.bez_zapuskiv and not a.z_uchasnykamy:
            zneosobyty(K)   # без запусків загального знеособлення нижче немає
    elif t.get("dodatkovi_rezultaty"):
        nemaie.append(f"додаткові результати ({t['dodatkovi_rezultaty']}): --dodatkovi-rezultaty не задано")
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
                    "Автоматично замінено розпізнані значення. Потрібна ручна перевірка всього пакета до передавання.", ""]
            zvit += [f"- {f}: замін {n}" for f, n in zminy] or ["- текстових замін не було"]
            if perev_pdf:
                zvit += ["", "PDF без збігів за шаблонами. Потрібна ручна перевірка:"]
                zvit += [f"- {f}" for f in perev_pdf]
            if vyluch_28:
                zvit += ["", "Вилучено з пакета (не знеособлюються або містять дані учасників):"]
                zvit += [f"- {f}: {p}" for f, p in vyluch_28]
            if dviikovi:
                zvit += ["", "Двійкові файли, які скрипт не переглядав (перевірити вручну, якщо містять дані учасників):"]
                zvit += [f"- {f}" for f in dviikovi]
            zvit += oznachyty_manifest_dzherela(K)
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
        kontrol_md = kontrol_symptomiv(TUT / t["kontrol"], P, K, nenul, t.get("kontrol_bez"))
    # 4б. стан знахідок з фактичними «до» і «після» (1.4)
    statusy_md = ""
    if t.get("statusy"):
        pislia = {}
        if (K / "kontrol_symptomiv.json").is_file():
            pislia = {str(x["n"]): (x["stan"], x["vyvid"]) for x in
                      json.loads((K / "kontrol_symptomiv.json").read_text(encoding="utf-8"))["perevirky"]}
        do, do_dz = {}, ""
        if a.poperednii and t.get("kontrol"):
            do = kontrol_poperednii(TUT / t["kontrol"], a.poperednii, t.get("kontrol_bez"))
            hsh = hashlib.sha256(pathlib.Path(a.poperednii).read_bytes()).hexdigest()
            do_dz = (f"`{t['kontrol']}` поточної версії на пакеті `{pathlib.Path(a.poperednii).name}` "
                     f"(SHA-256 {hsh[:16]}…)")
            (K / "kontrol_do.json").write_text(json.dumps({"arkhiv": pathlib.Path(a.poperednii).name, "sha256": hsh,
                                                          "perevirky": {k: list(v) for k, v in do.items()}},
                                                         ensure_ascii=False, indent=1), encoding="utf-8")
            if not do:
                nenul.append("контроль на пакеті попереднього раунду не дав результату")
        statusy_md, rez = statusy_tablytsia(TUT / t["statusy"], pislia, do, do_dz)
        sn = t.get("statusy_nazva", "statusy_1_36")
        (K / f"{sn}.md").write_text(statusy_md + "\n", encoding="utf-8")
        (K / f"{sn}.json").write_text(json.dumps(rez, ensure_ascii=False, indent=1), encoding="utf-8")
        if t.get("statusy_u_zavdanni"):
            statusy_md, chast = statusy_tablytsia(TUT / t["statusy"], pislia, do, do_dz, t["statusy_u_zavdanni"])
            statusy_md += (f"\n\nТут — {len(chast)} з {len(rez)} пунктів; усі — `05_kontrolni_zapusky/{sn}.md` і `.json`.")
    # 4в. матриця «до / після» (1.7)
    matr_md = ""
    if t.get("matrytsia"):
        matr_md = matrytsia_paketa(TUT / "audyt_matrytsia.py", kloni_temy.get("edrsr-tool"), TUT, K, nenul,
                                   kloni_temy.get("edrsr-indeks"))
    # 4г. звірка копій скриптів і тести аудитора до / після (1.8)
    zvirka_md = ""
    if t.get("zvirka_kopii"):
        zk = zvirka_kopii(P)
        zvirka_md = zvirka_kopii_md(zk)
        (K / "zvirka_kopii.md").write_text(zvirka_md + "\n", encoding="utf-8")
        (K / "zvirka_kopii.json").write_text(json.dumps(zk, ensure_ascii=False, indent=1), encoding="utf-8")
        for x in zk:
            if x["stan"] != "збігається":
                nenul.append(f"копія {x['kopiia']}: {x['stan']}" + (f" ({x['dzherelo']})" if x["dzherelo"] else ""))
        print(f"  звірка копій: {sum(1 for x in zk if x['stan'] == 'збігається')} з {len(zk)} збігаються")
    ta_md = ""
    if t.get("testy_audytora"):
        ta_md = testy_audytora(t["testy_audytora"], getattr(a, "dodatok_audytora", None), a.poperednii, P, K, nenul)
        (K / "testy_audytora.md").write_text(ta_md, encoding="utf-8")
    # 5. завдання
    shablon = (TUT / t["shablon"]).read_text(encoding="utf-8")
    pomicheno = pathlib.Path(a.pomicheno).read_text(encoding="utf-8").strip() if a.pomicheno else "- нічого"
    vse_nemaie = nemaie + nenul
    nemaie_md = "\n".join(f"- {x[:1].upper()}{x[1:]}." for x in vse_nemaie) if vse_nemaie else "- Нічого з того, що збирає скрипт, не бракує."
    zavd = (shablon.replace("{DATA}", dd).replace("{VERSII}", "; ".join(versii) or "—")
            .replace("{TABLYTSIA_ZAPUSKIV}", tablytsia(rezultaty)).replace("{POMICHENO}", pomicheno)
            .replace("{NEMAIE}", nemaie_md).replace("{KONTROL}", kontrol_md or "- контроль симптомів для цієї теми не передбачено")
            .replace("{STATUSY}", statusy_md or "- таблицю стану для цієї теми не передбачено")
            .replace("{MATRYTSIA}", matr_md or "- матрицю для цієї теми не передбачено")
            .replace("{ZVIRKA_KOPII}", zvirka_md or "- звірку копій для цієї теми не передбачено")
            .replace("{TESTY_AUDYTORA}", ta_md or "- тести аудитора для цієї теми не передбачено"))
    if not t.get("testy_paketa"):
        zavd = zavd.replace("{TESTY}", "- тести пакета для цієї теми не передбачено")
        zavd = zavd.replace("{TESTY_DO_PISLIA}", "- тести пакета для цієї теми не передбачено")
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
        testy_md = testy_paketa(sk if sk.is_file() else TUT / t["testy_paketa"], arkhiv, K, nenul,
                                t.get("vykliuchyty_testy"))
        dp_md = testy_do_pislia(a.poperednii, K, t.get("vykliuchyty_testy"))
        nove = nenul[nenul_do:]
        vse_nemaie = nemaie + nenul
        nemaie_md = "\n".join(f"- {x[:1].upper()}{x[1:]}." for x in vse_nemaie) if vse_nemaie else \
            "- Нічого з того, що збирає скрипт, не бракує."
        zavd = (P / "00_ЗАВДАННЯ_АУДИТОРУ.md").read_text(encoding="utf-8")
        zavd = zavd.replace("{TESTY}", testy_md).replace("{TESTY_DO_PISLIA}", dp_md)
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

    # 6б. маніфест експортованих байтів і перевірка кінцевого ZIP (1.9.0; аудит ЄДРСР R3 № 44): маніфест — поза
    # архівом (<архів>.manifest.json, як .sha256); ZIP має містити точно ці файли з тими самими байтами
    manifest = manifest_bajtiv(P)
    rozb = pereviryty_zip(arkhiv, manifest, t["nazva"])
    if rozb:
        print("ПОМИЛКА: кінцевий архів не відповідає маніфесту експортованих байтів — пакет не передавати:\n  "
              + "\n  ".join(rozb[:20]), file=sys.stderr)
        return 2, None
    mf = pathlib.Path(str(arkhiv) + ".manifest.json")
    mf.write_text(json.dumps({"arkhiv": arkhiv.name, "korin": t["nazva"], "skily_audyt": VERSIIA, "failiv": len(manifest),
                              "bajtiv": sum(v["bajtiv"] for v in manifest.values()), "faily": manifest},
                             ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copy2(P / "00_ЗАВДАННЯ_АУДИТОРУ.md", out / f"00_Завдання_аудитору_{tema}.md")
    vsogo = sum(1 for x in P.rglob("*") if x.is_file())
    # 7. протокол передачі поза архівом (1.8): SHA-256 кінцевого ZIP, входи, підсумки
    dani = {"маніфест експортованих байтів": f"{mf.name}: {len(manifest)} файлів, кінцевий ZIP звірено — збігається "
            f"(SHA-256 маніфесту {hashlib.sha256(mf.read_bytes()).hexdigest()})",
            "файлів у пакеті": vsogo, "SHA256SUMS.txt (SHA-256)": hashlib.sha256((P / "SHA256SUMS.txt").read_bytes()).hexdigest()
            if (P / "SHA256SUMS.txt").is_file() else "немає"}
    vkhody = {}
    if a.poperednii:
        vkhody[f"попередній пакет {pathlib.Path(a.poperednii).name}"] = hashlib.sha256(pathlib.Path(a.poperednii).read_bytes()).hexdigest()
    if getattr(a, "dodatok_audytora", None):
        vkhody[f"додаток аудитора {pathlib.Path(a.dodatok_audytora).name}"] = hashlib.sha256(pathlib.Path(a.dodatok_audytora).read_bytes()).hexdigest()
    if vkhody:
        dani["входи (SHA-256)"] = vkhody
    pidsumky = {}
    for imia, klych in (("kontrol_symptomiv.json", "контроль симптомів"), ("testy_paketa.json", "тести на розпакованому архіві")):
        jf = K / imia
        if jf.is_file():
            d = json.loads(jf.read_text(encoding="utf-8"))
            if "perevirky" in d:
                st = {}
                for x in d["perevirky"]:
                    st[x["stan"]] = st.get(x["stan"], 0) + 1
                pidsumky[klych] = ", ".join(f"{k} {v}" for k, v in st.items())
            else:
                pidsumky[klych] = ", ".join(f"{k} {v}" for k, v in d.get("usogo", {}).items()) + f"; dobre = {d.get('dobre')}"
    ta = K / "testy_audytora.json"
    if ta.is_file():
        for f, etapy in json.loads(ta.read_text(encoding="utf-8")).get("faily", {}).items():
            chastyny = []
            for etap in ("до", "після"):
                if etap in etapy:
                    tt = list(etapy[etap]["testy"].values())
                    chastyny.append(f"{etap} OK {tt.count('OK')} з {len(tt)}")
            zz = etapy.get("після", {}).get("otsinka", {}).get("za_zadumom")
            if zz:
                chastyny.append("за задумом: " + ", ".join(zz))
            pidsumky[f"тести аудитора {f}"] = "; ".join(chastyny)
    if pidsumky:
        dani["підсумки"] = pidsumky
    et = dani_v_paketi(P)
    if et:
        dani["дані sdi-tools у пакеті (SHA-256 · коміт)"] = et
    if vse_nemaie:
        dani["чого бракує / ненульові запуски"] = len(vse_nemaie)
    dani["коміти коду в пакеті"] = komity
    poza = [f"{k} {v}" for k, v in komity.items() if ";" in v]
    if poza:
        print("УВАГА: код пакета не з main — номер коміту може змінитися: " + " | ".join(poza))
    prot = protokol_peredachi(arkhiv, dani, t["zaholovok"])
    print(f"  протокол передачі: {prot.name}; SHA-256 архіву — {arkhiv.name}.sha256")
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
    z.add_argument("--tema", required=True, help="тема зі skily_audyt.json (edrsr, edrsr_r3, edrsr_r4, praktyka, praktyka_r3, praktyka_r4, praktyka_r5) або vsi")
    z.add_argument("--out", required=True, help="тека результату (пакети, zip, версії одним файлом)")
    z.add_argument("--kloni", help="теки з готовими клонами через «:» (назва теки = назва репозиторію)")
    z.add_argument("--dokumenty", default="/mnt/project", help="тека документів проєкту (claude_*.md), типово /mnt/project")
    z.add_argument("--bez-zapuskiv", action="store_true", help="не виконувати контрольні запуски")
    z.add_argument("--pomicheno", help="файл .md із зауваженнями агента для розділу «Помічено під час збирання»")
    z.add_argument("--data", help="дата пакета РРРР-ММ-ДД (типово — сьогодні)")
    z.add_argument("--biudzhet", type=int, help="бюджет токенів однієї частини версії одним файлом")
    z.add_argument("--poperednii", help="ZIP пакета попереднього раунду: контроль симптомів на ньому — колонка «до» (1.4)")
    z.add_argument("--dodatok-audytora", help="ZIP додатка аудитора з тестами (ключ теми testy_audytora; SHA-256 — з конфігу) (1.8)")
    z.add_argument("--dodatkovi-rezultaty", help="тека з результатами, отриманими поза скриптом (P19 на NAS тощо), — у "
                                                "05_kontrolni_zapusky/dodatkovi/ (1.12.0)")
    z.add_argument("--z-uchasnykamy", action="store_true",
                   help="не знеособлювати результати запусків (лише для внутрішньої перевірки)")
    q = sp.add_parser("zapyt", help="запит аудитору, який читає репозиторії напряму (без пакета): audyt_zapyt.py (1.14.0)")
    q.add_argument("--out", required=True, help="файл запиту .md")
    q.add_argument("--kloni", help="теки з готовими клонами через «:» — для приватних репозиторіїв без gh api")
    q.add_argument("--dokumenty", default="/mnt/project", help="документи проєкту зараз — для порівняння зі знімком sdi-backup")
    q.add_argument("--data", help="дата запиту РРРР-ММ-ДД (типово — сьогодні)")
    a = ap.parse_args()
    if a.komanda == "zapyt":
        import audyt_zapyt  # лише тут: у пакетах аудиту цього файла немає, а тести skily_audyt.py там запускаються
        sys.exit(audyt_zapyt.komanda(a))
    sys.exit(zibraty(a))


if __name__ == "__main__":
    main()
