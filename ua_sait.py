#!/usr/bin/env python3
"""Крок «Сайт» завдання «Українська дисциплінарна практика і ВП ВС» двома командами замість 8–10 окремих.

Автор: В'ячеслав Плескач. Версія 1.4 (20.12.2026, раунд 3): персональні дані — в усіх полях, у поясненнях перенаправлень
і в дайджесті, діагностика без фрагментів (id, поле, тип); дайджест — порівняння id, а не кількості.
Версія 1.3 (20.12.2026, гілка audyt-2-p1): імена в усіх полях нових і змінених записів;
зникнення запису — лише через ua/perenapravlennia.json; підміна акта під тим самим id і повтор id зупиняють С5.
Версія 1.2 (20.12.2026): вилучення записів, названих у реєстрі виправлень ua_vypravlennia.csv
(ua_dysc.py 1.10), — дозволені: не рахуються в межі «записів поменшало на понад 5» і не зупиняють С5 як «зникли записи ВП ВС»;
у звіті — окремо «вилучено за реєстром виправлень»; стягнення в рядках звіту — з ua/dani.json (набір 305877d5), а не лише
з ua/dodatky.json. Версія 1.1 (19.12.2026; 1.0 — 17.12.2026). Пропозиція «Можливості покращення» запуску 17.12.2026:
підкроки С3 а–г, ґ, порівняння С4 і перевірки С5 промту завдання виконує скрипт; агент лише пише резюме (в2)
і читає готовий підсумок. Логіка підкроків — у ua_dysc.py і ua_dodatky.py (цей скрипт їх запускає, не дублює).

  python3 -I ua_sait.py zbir --hub <частковий клон сайту> --vpvs-repo <клон postanovi_VP-VS-monitoring>
         [--zapysy /tmp/vpvs/zapysy.json] [--vpvs-teksty /tmp/vpvs/teksty] [--robota /tmp/ua_sait] [--rez-max 30]
      С3 а (якщо є --zapysy), б, в, в1; готує в2: тексти записів без резюме (від новіших, не більше --rez-max)
      у <robota>/rez/<n>.txt і завдання агентам <robota>/rez/agent<k>.json — [{"id", "fail"}] (агентів 0–2).
      Агент записує <robota>/ua_rez_<k>.json — [{"id", "rez"}].
  python3 -I ua_sait.py zavershennia --hub … --vpvs-repo … [--vpvs-teksty …] [--robota /tmp/ua_sait]
         [--commit [--push]] [--trailer "<рядок>"]…
      перевірка резюме агентів (в2) і запис прийнятих у ua/dodatky.json; С3 г; ґ (повтор ua_dysc.py, якщо dodatky
      змінився; резюме в2, на якому зупинилася перевірка знеособлення, прибирається, і ua_dysc.py запускається ще раз);
      С4 (немає змін — git checkout -- . у клоні сайту); С5 (лише три файли, без видалень, обсяги, наявні rez,
      персональні дані); з --commit — коміт «Сайт ДД.ММ.РРРР: …» від імені В'ячеслава Плескача; з --push — push
      (відхилено — pull --rebase і повтор; конфлікт — код 3, без reset і без force-push). З 1.1 перед кожною спробою
      push — перевірка авторів: усі ненадіслані коміти клону сайту (origin/main..HEAD) мають бути від
      «В'ячеслав Плескач <viacheslavpleskach-cpu@users.noreply.github.com>»; інакше push не робиться, вивід
      («PUSH НЕ ЗРОБЛЕНО») називає коміти, код 1 (як vpvs_daidzhest.py commit — запис 110 «Реєстру пропозицій»).

Порівняння — з останнім комітом клону сайту (git show HEAD:<файл>), тож повторний запуск не псує «попередній» стан.
Підсумок — у виводі (рядки «ПІДСУМОК», «КОМІТ», «ЗВІТ») і в <robota>/zvit.json.
Коди виходу: 0 — гаразд (закомічено або змін немає); 1 — помилка підкроку (нічого не комітити), push відхилено
тричі або серед ненадісланих комітів є коміти іншого автора (push не зроблено, коміти лишилися в клоні — force-push
і ручний push не робити); 2 — перевірка С5 не пройшла (коміту немає); 3 — конфлікт під час push (потрібні fetch,
reset у частковому клоні й повтор С3–С6).
"""
import argparse, ast, collections, csv, datetime as dt, glob, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

AVTOR = "В'ячеслав Плескач <viacheslavpleskach-cpu@users.noreply.github.com>"
FAILY = ("ua/dani.json", "ua/dodatky.json", "vpvs/dajdzhest.json", "ua/perenapravlennia.json")
BEZ_TEKSTU_NIDE = {"ВРП:936/0/15-26"}       # тексту немає ні на Диску, ні в наборі — у звіті не називати
DP = ("1дп", "2дп", "3дп")

U, L = "А-ЯІЇЄҐ", "а-яіїєґ'’ʼ\\-"
PII = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|\+?380[0-9]{9}|(РНОКПП|ІПН|паспорт)[^0-9]{0,20}[0-9]{6,10}")
LL = "а-яіїєґ'’ʼ"           # без дефіса: подвійне прізвище — дві частини через дефіс (з 1.3; у 1.2 «Вербицький-Коваль І.П.» не ловилося)
R_INI = re.compile(rf"(?<![{U}{LL}])([{U}][{LL}]+(?:-[{U}][{LL}]+)?)\s+[{U}]\.\s?[{U}]\.")
R_INI_PISLIA = re.compile(rf"(?<![{U}{LL}.])[{U}]\.\s?[{U}]\.\s?([{U}][{LL}]{{2,}}(?:-[{U}][{LL}]+)?)(?![{LL}{U}])")   # «І.П. Прізвище»
R_ZNEOS = re.compile(rf"(?<![{U}{LL}])[{U}]\. (?:\([{U}]\.\) )?[{U}]\.\s?[{U}]\.|[{U}]\.\s?[{U}]\. [{U}]\.(?![{LL}])")   # уже знеособлене
R_INI_MALI = re.compile(r"(?<![\w’'-])([а-яіїєґ'’-]{3,})\s+([а-яіїєґ])\.\s?([а-яіїєґ])\.(?!\w)")
R_PIB = re.compile(rf"(?<![{U}{L}])[{U}][{L}]+\s+[{U}][{L}]+\s+[{U}][{L}]+(?:ович|евич|йович|івн|ївн|овн|евн|ічн|инічн)[{L}]*")
R_PIB_IMIA = re.compile(rf"(?<![{U}{L}])[{U}][{LL}]+\s+[{U}][{LL}]+(?:ович|евич|йович|івна|ївна|овна|евна|ічна|инічна)\s+[{U}][{LL}]{{2,}}")   # «Ім'я По батькові Прізвище»
R_OSOBA = re.compile(r"(?i)особа_")
R_TEL = re.compile(r"(?<!\d)(?:\+?38)?\(?0\d{2}\)?[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)")
R_106 = re.compile(r"ст(?:\.|атт\w*)\s*106")


def sh(cmd, cwd=None, check=False):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"Помилка: {' '.join(cmd[:4])}… — {(r.stderr or r.stdout).strip()[-1500:]}")
    return r


def chuzhi_avtory(repo, avtor=AVTOR):
    """Ще не надіслані коміти (origin/main..HEAD), автор яких не avtor: рядки «хеш\tавтор\tтема» (з 1.1, 19.12.2026).
    Як chuzhi_avtory у vpvs_daidzhest.py (postanovi_VP-VS-monitoring): страхує від ручного коміту в тому самому клоні,
    коли git config не задано (глобальні налаштування git середовище перезаписує). Історію прочитати не вдалося —
    теж «чужий» рядок: push без перевірки не робиться."""
    baza = "origin/main" if sh(["git", "rev-parse", "-q", "--verify", "origin/main"], cwd=repo).returncode == 0 else "HEAD~1"
    fmt = "--format=%h\t%an <%ae>\t%s"
    r = sh(["git", "log", fmt, f"{baza}..HEAD"], cwd=repo)
    if r.returncode:  # неглибокий клон без попереднього коміту — перевірити лише HEAD
        r = sh(["git", "log", "-1", fmt], cwd=repo)
    if r.returncode:
        return [f"?\t(не вдалося прочитати історію клону: {(r.stderr or r.stdout).strip()[-200:]})\t"]
    return [l for l in r.stdout.splitlines() if l.split("\t")[1:2] != [avtor]]


def push_khab(hub, zvit):
    """Push клону сайту без force: перед кожною спробою — chuzhi_avtory; відхилено — pull --rebase і повтор."""
    for sproba in range(3):
        chuzhi = chuzhi_avtory(hub)
        if chuzhi:
            zvit["push_chuzhi_avtory"] = chuzhi
            print("PUSH НЕ ЗРОБЛЕНО — серед ненадісланих комітів клону сайту (origin/main..HEAD) є коміти з іншим автором "
                  f"(потрібен {AVTOR}):\n" + "\n".join("  - " + l.replace("\t", " — ").rstrip(" —") for l in chuzhi)
                  + "\nКоміти лишилися в локальному клоні; force-push і ручний push не робити — повідомити користувачу.")
            return 1
        r = sh(["git", "-c", "push.negotiate=true", "push", "origin", "main"], cwd=hub)
        if r.returncode == 0:
            print("PUSH: гаразд"); return 0
        rb = sh(["git", "pull", "--rebase", "origin", "main"], cwd=hub)
        if rb.returncode:
            sh(["git", "rebase", "--abort"], cwd=hub)
            print("PUSH: КОНФЛІКТ під час pull --rebase — потрібні git fetch --depth=20 origin main, git reset --hard origin/main "
                  f"у частковому клоні й повтор С3–С6. {(rb.stderr or rb.stdout).strip()[-500:]}")
            return 3
    print(f"PUSH: відхилено тричі — {(r.stderr or r.stdout).strip()[-500:]}")
    return 1


def py(args, cwd):
    """Підкрок через окремий процес (python3 -I), як у промті завдання; повертає (код, вивід)."""
    r = sh([sys.executable, "-I"] + args, cwd=cwd)
    return r.returncode, (r.stdout + r.stderr).strip()


def jl(p, default=None):
    return json.load(open(p, encoding="utf-8")) if p and os.path.exists(p) else default


def head_json(hub, f, default):
    r = sh(["git", "show", f"HEAD:{f}"], cwd=hub)
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else default


def cmd_args(a):
    H = os.path.join(a.hub, "ua")
    dysc = [os.path.join(HERE, "ua_dysc.py"), "--vpvs", os.path.join(a.vpvs_repo, "indeks", "Реєстр_постанов_ВП_ВС.csv"),
            "--poperedni", os.path.join(a.robota, "poperedni_dani.json"), "--dodatky", os.path.join(H, "dodatky.json"),
            "--out", os.path.join(H, "dani.json"), "--zvit", os.path.join(a.robota, "zvit_ua")]   # внутрішні звіти — не на сайт
    if a.vpvs_teksty and os.path.isdir(a.vpvs_teksty):
        dysc += ["--vpvs-teksty", a.vpvs_teksty]
    return H, dysc


def ostannii(vyvid, n=3):
    rr = [x for x in vyvid.splitlines() if x.strip() and not x.startswith("WARNING")]
    return " | ".join(rr[-n:])


def zberehty_stan(a, stan):
    with open(os.path.join(a.robota, "stan.json"), "w", encoding="utf-8") as f:
        json.dump(stan, f, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- zbir
def cmd_zbir(a):
    os.makedirs(a.robota, exist_ok=True)
    H, dysc = cmd_args(a)
    # «попередній» стан — з останнього коміту клону (а не з робочих файлів, які могли змінитися в перерваному запуску)
    with open(os.path.join(a.robota, "poperedni_dani.json"), "w", encoding="utf-8") as f:
        json.dump(head_json(a.hub, "ua/dani.json", {}), f, ensure_ascii=False)
    stan = {"kroky": [], "propushcheno": []}

    def krok(nazva, args):
        kod, v = py(args, a.robota)
        stan["kroky"].append({"krok": nazva, "kod": kod, "vyvid": ostannii(v)})
        print(f"[{nazva}] {ostannii(v)}")
        if kod:
            zberehty_stan(a, stan)
            raise SystemExit(f"ПОМИЛКА підкроку «{nazva}» (код {kod}): {ostannii(v, 6)}")
        return v

    if a.zapysy and os.path.exists(a.zapysy):
        krok("а дайджест", [os.path.join(HERE, "ua_dodatky.py"), "dajdzhest", "--zapysy", a.zapysy, "--hub", a.hub])
    krok("б ua_dysc", dysc)
    stan["dodatky_pislia_dysc"] = open(os.path.join(H, "dodatky.json"), encoding="utf-8").read()
    dod_args = ["--dani", os.path.join(H, "dani.json"), "--dodatky", os.path.join(H, "dodatky.json")]
    if not shutil.which("soffice"):
        stan["propushcheno"].append("в, в1, в2: немає LibreOffice (soffice)")
        print("! немає LibreOffice (soffice): підкроки в, в1, в2 пропущено (встановіть libreoffice-writer і запустіть zbir ще раз)")
        zberehty_stan(a, stan)
        return
    krok("в стягнення", [os.path.join(HERE, "ua_dodatky.py"), "stjahnennia"] + dod_args)
    krok("в1 кваліфікація", [os.path.join(HERE, "ua_dodatky.py"), "kvalifikatsii"] + dod_args)

    # в2: записи ДП і ВРП без rez — від новіших; тексти — тим самим шляхом, що й ua_dodatky.py tekst
    import ua_dodatky as ud
    dani = jl(os.path.join(H, "dani.json"), {}).get("rishennia", [])
    dod = jl(os.path.join(H, "dodatky.json"), {})
    kand = sorted((r for r in dani if r.get("o") in DP + ("ВРП",) and not (dod.get(r["id"]) or {}).get("rez")),
                  key=lambda r: (r.get("d", ""), r["id"]), reverse=True)
    rd = os.path.join(a.robota, "rez")
    shutil.rmtree(rd, ignore_errors=True)
    os.makedirs(rd)
    for p in glob.glob(os.path.join(a.robota, "ua_rez_*.json")):
        os.remove(p)
    zav, bez = [], []
    for r in kand:
        if len(zav) >= a.rez_max:
            break
        t = ud.tekst(r, os.path.expanduser("~/.cache/ua_teksty"))
        if not t:
            bez.append(r["id"]); continue
        fp = os.path.join(rd, f"{len(zav) + 1:02d}.txt")
        open(fp, "w", encoding="utf-8").write(t)
        zav.append({"id": r["id"], "fail": fp, "symvoliv": len(t)})
    hrupy = [zav] if len(zav) <= 5 else [[], []]
    if len(zav) > 5:
        for z in sorted(zav, key=lambda z: -z["symvoliv"]):           # дві групи, вирівняні за обсягом
            min(hrupy, key=lambda g: sum(x["symvoliv"] for x in g)).append(z)
    hrupy = [g for g in hrupy if g]
    for k, g in enumerate(hrupy, 1):
        with open(os.path.join(rd, f"agent{k}.json"), "w", encoding="utf-8") as f:
            json.dump([{"id": z["id"], "fail": z["fail"]} for z in g], f, ensure_ascii=False, indent=1)
    stan.update({"rez_zavdannia": [z["id"] for z in zav], "rez_bez_tekstu": bez, "agenty": len(hrupy)})
    zberehty_stan(a, stan)
    nazvaty = [i for i in bez if i not in BEZ_TEKSTU_NIDE]
    print(f"РЕЗЮМЕ (в2): до написання {len(zav)}, агентів {len(hrupy)}"
          + "".join(f"; агент {k} — {os.path.join(rd, f'agent{k}.json')} → {os.path.join(a.robota, f'ua_rez_{k}.json')}"
                    for k in range(1, len(hrupy) + 1))
          + f"; без тексту {len(bez)}" + (f" {nazvaty}" if nazvaty else ""))
    print("Далі: " + ("агенти пишуть резюме, потім " if hrupy else "") + "ua_sait.py zavershennia")


# ---------------------------------------------------------------- перевірка імен у всіх полях
def sudw_z_sudiv():
    sp = os.path.join(HERE, "Суди_ЄДР.csv")
    if not os.path.exists(sp):
        return frozenset()
    t = " ".join(r["назва"] for r in csv.DictReader(open(sp, encoding="utf-8-sig"), delimiter=";"))
    return frozenset(re.findall(rf"[{LL}{U}]+", t.lower()))


def pd_typy(t, sudw=frozenset()):
    """Типи збігів персональних даних у тексті (без самих фрагментів)."""
    typy = []
    if PII.search(t):
        typy.append("e-mail, телефон, РНОКПП чи паспорт")
    for m in R_INI.finditer(t):
        if not re.match(rf"\s?[{U}]\.", t[m.end():m.end() + 3]) and m[1].lower() not in sudw:
            typy.append("Прізвище І.Б."); break
    if any(m[1].lower() not in sudw for m in R_INI_PISLIA.finditer(R_ZNEOS.sub("▪", t))):
        typy.append("І.Б. Прізвище")
    instyt = {"велика", "палата", "верховного", "верховний", "вищої", "вища", "ради", "рада", "дисциплінарна"}
    for nazva, rx in (("Прізвище Ім'я По батькові", R_PIB), ("Ім'я По батькові Прізвище", R_PIB_IMIA)):
        if any(not any(w.lower() in sudw or w.lower() in instyt for w in m[0].split()) for m in rx.finditer(t)):
            typy.append(nazva)
    return typy


def pd_diahnostyka(obiekty, sudw=frozenset()):
    """[(файл, id, запис)] → ["файл id поле: тип", …] — без фрагментів тексту."""
    out = []
    for f, i, x in obiekty:
        for k, v in (x.items() if isinstance(x, dict) else [("", x)]):
            for t in pd_typy(json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v, sudw):
                out.append(f"{f} {i} {k}: {t}")
    return out


def perevirka_imen(t, sudw=frozenset()):
    """Імена в довільному тексті (JSON записів): «Прізвище І.Б.» (крім «місто Х. А.М.» і слів з назв судів),
    «І.Б. Прізвище» (поза вже знеособленими формами) і повне ПІБ."""
    out = []
    for m in R_INI.finditer(t):
        if re.match(rf"\s?[{U}]\.", t[m.end():m.end() + 3]) or m[1].lower() in sudw:
            continue
        out.append(m[0])
    out += [m[0] for m in R_INI_PISLIA.finditer(R_ZNEOS.sub("▪", t)) if m[1].lower() not in sudw]
    instyt = {"велика", "палата", "верховного", "верховний", "вищої", "вища", "ради", "рада", "дисциплінарна"}
    out += [m[0] for rx in (R_PIB, R_PIB_IMIA) for m in rx.finditer(t)
            if not any(w.lower() in sudw or w.lower() in instyt for w in m[0].split())]
    return out


# ---------------------------------------------------------------- перевірка резюме
def perevirka_rez(rez, sudw=frozenset()):
    """Причини, з яких резюме не можна записати (порожній список — гаразд)."""
    p = []
    if not isinstance(rez, str) or len(rez.strip()) < 50:
        return ["порожнє або закоротке"]
    for m in R_INI.finditer(rez):
        dali = rez[m.end():m.end() + 3]
        if re.match(rf"\s?[{U}]\.", dali) or m[1].lower() in sudw:      # «Харкова Х. А.М.» — місто перед знеособленим суддею
            continue
        p.append(f"«Прізвище І.Б.»: {m[0]}")
    for m in R_INI_PISLIA.finditer(R_ZNEOS.sub("▪", rez)):
        if m[1].lower() not in sudw:
            p.append(f"«І.Б. Прізвище»: {m[0]}")
    for m in R_INI_MALI.finditer(rez):
        if (m[2] + m[3]) != "во":
            p.append(f"прізвище з ініціалами малими літерами: {m[0]}")
    p += [f"ПІБ: {m[0]}" for m in R_PIB.finditer(rez)]
    if R_OSOBA.search(rez):
        p.append("«ОСОБА_»")
    if PII.search(rez) or R_TEL.search(rez):
        p.append("e-mail, телефон, РНОКПП чи паспорт")
    for m in re.finditer(r"\)\s*\(", rez):
        if R_106.search(rez[max(0, m.start() - 200):m.start()]):
            p.append("дві дужки поспіль після пункту ст. 106"); break
    return p


def slova_sudiv():
    import csv
    sp = os.path.join(HERE, "Суди_ЄДР.csv")
    if not os.path.exists(sp):
        return frozenset()
    s = " ".join(r["назва"] for r in csv.DictReader(open(sp, encoding="utf-8-sig"), delimiter=";"))
    return frozenset(re.findall(rf"[{L}{U}]+", s.lower()))


# ---------------------------------------------------------------- zavershennia
def cmd_zavershennia(a):
    H, dysc = cmd_args(a)
    stan = jl(os.path.join(a.robota, "stan.json"))
    if stan is None:
        sys.exit("Немає <robota>/stan.json — спершу ua_sait.py zbir")
    zvit = {"rez_zapysano": [], "rez_vidkhyleno": {}, "rez_bez_tekstu": stan.get("rez_bez_tekstu", []),
            "propushcheno": stan.get("propushcheno", [])}
    dod_p = os.path.join(H, "dodatky.json")
    import ua_dodatky as ud

    # в2: резюме агентів
    dozv = set(stan.get("rez_zavdannia", []))
    sudw = slova_sudiv()
    dod = jl(dod_p, {})
    for p in sorted(glob.glob(os.path.join(a.robota, "ua_rez_*.json"))):
        try:
            spysok = jl(p, [])
        except ValueError as e:
            zvit["rez_vidkhyleno"][os.path.basename(p)] = f"невалідний JSON: {e}"; continue
        for x in spysok if isinstance(spysok, list) else []:
            i, rez = (x or {}).get("id"), (x or {}).get("rez")
            if i not in dozv:
                zvit["rez_vidkhyleno"][str(i)] = "id не з переліку завдань"; continue
            if (dod.get(i) or {}).get("rez"):
                continue
            prych = perevirka_rez(rez, sudw)
            if prych:
                zvit["rez_vidkhyleno"][i] = "; ".join(prych[:3]); continue
            dod.setdefault(i, {})["rez"] = rez.strip()
            zvit["rez_zapysano"].append(i)
    ud.save(dod_p, dod)
    for i in dozv - set(zvit["rez_zapysano"]) - set(zvit["rez_vidkhyleno"]):
        if not (dod.get(i) or {}).get("rez"):
            zvit["rez_vidkhyleno"][i] = "агент не повернув резюме"

    # г: позиції ВП ВС
    kod, v = py([os.path.join(HERE, "ua_dodatky.py"), "pozytsii", "--dani", os.path.join(H, "dani.json"), "--dodatky", dod_p,
                 "--indeks", os.path.join(a.vpvs_repo, "indeks", "Індекс_практики_ВП_ВС.md")], a.robota)
    print(f"[г позиції] {ostannii(v)}")
    if kod:
        sys.exit(f"ПОМИЛКА підкроку «г позиції»: {ostannii(v, 6)}")

    # ґ: dodatky змінився після б — ще раз ua_dysc.py; на знеособленні через резюме в2 — прибрати його й повторити
    if open(dod_p, encoding="utf-8").read() != stan.get("dodatky_pislia_dysc"):
        for _ in range(5):
            kod, v = py(dysc, a.robota)
            print(f"[ґ ua_dysc] {ostannii(v)}")
            if not kod:
                break
            m = re.search(r"Знеособлення не пройшло перевірку: «Прізвище І\.Б\.» — (\[.*?\]); прізвища з назв файлів — (\[.*?\])\s*$", v, re.S)
            if not m:
                sys.exit(f"ПОМИЛКА підкроку «ґ ua_dysc»: {ostannii(v, 6)}")
            try:
                hits = ast.literal_eval(m[1]) + ast.literal_eval(m[2])
            except (ValueError, SyntaxError):
                sys.exit(f"ПОМИЛКА підкроку «ґ ua_dysc»: {ostannii(v, 6)}")
            dod = jl(dod_p, {})
            vynni = [i for i in zvit["rez_zapysano"] if any(h and h in dod[i].get("rez", "") for h in hits)]
            if not vynni:
                sys.exit(f"ПОМИЛКА: знеособлення не пройшло перевірку не через резюме в2 — {ostannii(v, 6)}")
            for i in vynni:
                del dod[i]["rez"]
                zvit["rez_zapysano"].remove(i)
                zvit["rez_vidkhyleno"][i] = "зупинило перевірку знеособлення ua_dysc.py"
            ud.save(dod_p, {k: x for k, x in dod.items() if x})
        else:
            sys.exit("ПОМИЛКА: перевірка знеособлення не пройшла після 5 спроб")

    kod = porivniannia_i_perevirka(a, zvit)
    with open(os.path.join(a.robota, "zvit.json"), "w", encoding="utf-8") as f:
        json.dump(zvit, f, ensure_ascii=False, indent=1)
    sys.exit(kod)


def porivniannia_i_perevirka(a, zvit):
    hub = a.hub
    st = {f: head_json(hub, f, {}) for f in FAILY}
    nv = {f: jl(os.path.join(hub, f), {}) for f in FAILY}
    sr = {r["id"]: r for r in st["ua/dani.json"].get("rishennia", [])}
    nr = {r["id"]: r for r in nv["ua/dani.json"].get("rishennia", [])}
    sd = {x["i"]: x for x in st["vpvs/dajdzhest.json"].get("p", [])}
    nd = {x["i"]: x for x in nv["vpvs/dajdzhest.json"].get("p", [])}
    sdod, ndod = st["ua/dodatky.json"], nv["ua/dodatky.json"]

    # С4
    if st["ua/dani.json"].get("rishennia") == nv["ua/dani.json"].get("rishennia") and sdod == ndod and sd == nd:
        sh(["git", "checkout", "--"] + list(FAILY), cwd=hub)
        zvit["zminy"] = False
        print("ПІДСУМОК: змін на сайті немає (змінилася б лише дата оновлення) — git checkout, коміту немає.")
        dopovid(zvit, a)
        return 0
    dod_ids = [i for i in nr if i not in sr]
    zmin_ids = [i for i in nr if i in sr and nr[i] != sr[i]]
    vyl_ids = [i for i in sr if i not in nr]
    # з 1.3: запис може зникнути лише через таблицю перенаправлень ua/perenapravlennia.json (її пише ua_dysc.py 1.11 з реєстру
    # виправлень); будь-яке інше зникнення — навіть одного запису — зупиняє С5
    per = (jl(os.path.join(hub, "ua", "perenapravlennia.json"), {}) or {}).get("perenapravlennia", {})
    dozv = {i for i, v in per.items() if v.get("do") in nr}
    vyl_dozv = [i for i in vyl_ids if i in dozv]
    novi_vp = [i for i in nd if i not in sd]
    rez_novi = [i for i, x in ndod.items() if x.get("rez") and not (sdod.get(i) or {}).get("rez")]
    zvit.update({"zminy": True, "dodano": dod_ids, "zmineno": len(zmin_ids), "vylucheno": vyl_ids, "vylucheno_za_vypravlenniam": vyl_dozv,
                 "novi_postanovy_vpvs": len(novi_vp), "rez_usoho_novykh": len(rez_novi),
                 "nabir": nv["ua/dani.json"].get("meta", {}).get("nabir", "")})

    # С5
    problemy = []
    sh(["git", "add"] + list(FAILY), cwd=hub, check=True)
    por = [x for x in sh(["git", "status", "--porcelain"], cwd=hub).stdout.splitlines() if x.strip()]
    zayvi = [x[3:] for x in por if x[3:] not in FAILY]
    if zayvi:
        problemy.append(f"змінено інші файли: {zayvi[:10]}")
    vydal = sh(["git", "diff", "--cached", "--diff-filter=D", "--name-only"], cwd=hub).stdout.split()
    if vydal:
        problemy.append(f"видалено файли: {vydal}")
    nedozv = [i for i in vyl_ids if i not in dozv]
    if nedozv:
        problemy.append(f"ua/dani.json: зникли записи без перенаправлення {nedozv[:10]} (усього {len(nedozv)})")
    pidmina = [i for i in nr if i in sr and any(nr[i].get(k) != sr[i].get(k) for k in ("o", "n", "d"))]
    if pidmina:
        problemy.append(f"ua/dani.json: під тим самим id інший акт (орган, номер чи дата) {pidmina[:10]}")
    dubli = [i for i, k in collections.Counter(x["id"] for x in nv["ua/dani.json"].get("rishennia", [])).items() if k > 1]
    if dubli:
        problemy.append(f"ua/dani.json: повтор id {dubli[:10]}")
    mertvi = [i for i, v in per.items() if v.get("do") not in nr]
    if mertvi:
        problemy.append(f"ua/perenapravlennia.json: ціль перенаправлення відсутня {mertvi[:10]}")
    znyk_vp = sorted(set(sd) - set(nd))          # з 1.4 (раунд 3): порівняння id, а не лише кількості
    if znyk_vp:
        problemy.append(f"vpvs/dajdzhest.json: зникли записи {znyk_vp[:10]} (усього {len(znyk_vp)})")
    rez_zm = [i for i, x in sdod.items() if x.get("rez") and (ndod.get(i) or {}).get("rez") != x["rez"]]
    if rez_zm:
        problemy.append(f"ua/dodatky.json: зникло чи змінилося наявне rez {rez_zm[:10]}")
    # з 1.4 (раунд 3): персональні дані — в усіх полях нових і змінених записів, у поясненнях перенаправлень і в дайджесті;
    # діагностика — id, поле й тип збігу, без самого фрагмента
    obiekty = ([("ua/dani.json", i, nr[i]) for i in dod_ids + zmin_ids]
               + [("ua/dodatky.json", i, ndod[i]) for i in ndod if ndod[i] != sdod.get(i)]
               + [("vpvs/dajdzhest.json", i, nd[i]) for i in nd if nd[i] != sd.get(i)]
               + [("ua/perenapravlennia.json", i, v) for i, v in per.items()])
    pd = pd_diahnostyka(obiekty, sudw_z_sudiv())
    if pd:
        problemy.append(f"персональні дані ({len(pd)}): " + "; ".join(pd[:10]))
    osoba = [i for i in nd if nd[i] != sd.get(i) and ("ОСОБА_" in nd[i].get("n", "") or "ОСОБА_" in nd[i].get("x", ""))]
    if osoba:
        problemy.append(f"«ОСОБА_» у полях n чи x vpvs/dajdzhest.json: {osoba[:10]}")
    if problemy:
        sh(["git", "reset", "-q"], cwd=hub)
        zvit["problemy"] = problemy
        print("ПЕРЕВІРКА С5 НЕ ПРОЙШЛА — коміту немає: " + "; ".join(problemy))
        dopovid(zvit, a)
        return 2

    org = lambda o: sum(1 for i in dod_ids if nr[i].get("o") in o)
    msg = (f"Сайт {dt.date.today():%d.%m.%Y}: нових постанов ВП ВС {len(novi_vp)}; українська вкладка — додано {len(dod_ids)} "
           f"(ДП {org(DP)}, ВРП {org(('ВРП',))}, ВП ВС {org(('ВП ВС',))}), резюме +{len(rez_novi)}")
    zvit["komit"] = msg
    print(f"КОМІТ: {msg}")
    dopovid(zvit, a)
    if not a.commit:
        print("(без --commit: зміни додано в індекс, коміт не зроблено)")
        return 0
    sh(["git", "-c", "user.name=В'ячеслав Плескач", "-c", "user.email=viacheslavpleskach-cpu@users.noreply.github.com",
        "commit", "-q", "-m", msg + ("\n\n" + "\n".join(a.trailer) if a.trailer else "")], cwd=hub, check=True)
    if not a.push:
        return 0
    return push_khab(hub, zvit)


def dopovid(zvit, a):
    """Рядки для звіту (С7): додані рішення ДП і ВРП, резюме, межа набору."""
    hub = a.hub
    nr = {r["id"]: r for r in jl(os.path.join(hub, "ua/dani.json"), {}).get("rishennia", [])}
    dod = jl(os.path.join(hub, "ua/dodatky.json"), {})
    riadky = []
    for i in zvit.get("dodano", []):
        r = nr.get(i, {})
        if r.get("o") in DP + ("ВРП",):
            stj = ", ".join(r.get("stj") or (dod.get(i) or {}).get("stj") or []) or "—"
            riadky.append(f"{r.get('o')} № {r.get('n')} від {r.get('d')} — {r.get('v', '')}; стягнення: {stj}")
    zvit["dodani_dp_vrp"] = riadky
    bez = zvit.get("rez_bez_tekstu", [])
    nazv = [i for i in bez if i not in BEZ_TEKSTU_NIDE]
    print(f"ЗВІТ: резюме в2 записано {len(zvit['rez_zapysano'])}; не записано {len(zvit['rez_vidkhyleno'])}"
          + (f" {zvit['rez_vidkhyleno']}" if zvit["rez_vidkhyleno"] else "")
          + f"; без тексту {len(bez)}" + (f" {nazv}" if nazv else "")
          + (f"; пропущено: {zvit['propushcheno']}" if zvit.get("propushcheno") else ""))
    if zvit.get("zminy"):
        print(f"ЗВІТ: додано {len(zvit['dodano'])}, змінено {zvit['zmineno']}, вилучено {len(zvit['vylucheno'])}"
              + (f" {zvit['vylucheno'][:10]}" if zvit["vylucheno"] else "")
              + (f" (з них за реєстром виправлень {len(zvit.get('vylucheno_za_vypravlenniam', []))})" if zvit.get("vylucheno_za_vypravlenniam") else "")
              + f"; нових постанов ВП ВС у дайджесті {zvit['novi_postanovy_vpvs']}; відкриті дані ВРП — до {zvit['nabir']}")
        for x in riadky:
            print("  · " + x)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    for n in ("zbir", "zavershennia"):
        p = sp.add_parser(n)
        p.add_argument("--hub", required=True)
        p.add_argument("--vpvs-repo", required=True)
        p.add_argument("--vpvs-teksty", default="/tmp/vpvs/teksty")
        p.add_argument("--robota", default="/tmp/ua_sait")
    sp.choices["zbir"].add_argument("--zapysy", default="")
    sp.choices["zbir"].add_argument("--rez-max", type=int, default=30)
    z = sp.choices["zavershennia"]
    z.add_argument("--commit", action="store_true")
    z.add_argument("--push", action="store_true")
    z.add_argument("--trailer", action="append", default=[])
    a = ap.parse_args()
    a.hub, a.robota = os.path.abspath(a.hub), os.path.abspath(a.robota)
    {"zbir": cmd_zbir, "zavershennia": cmd_zavershennia}[a.cmd](a)


if __name__ == "__main__":
    main()
