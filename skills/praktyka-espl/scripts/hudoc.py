#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""hudoc.py — практика ЄСПЛ з HUDOC і HUDOC-EXEC для проєкту СДІ.

Автор: В'ячеслав Плескач. Стандартна бібліотека Python; openpyxl — для .xlsx, pypdf — для зведеного PDF (report).

Команди:
  meta        вибірка метаданих за фільтрами (з індексу, якщо він є, + свіжі документи з HUDOC)
  poshuk      те саме з фразою в повному тексті (завжди запит до HUDOC): poshuk "reasonable time" --derzhava UKR
  lichylnyky  лічильники за полем (refiners): lichylnyky --pole doctype --derzhava UKR
  texts       завантажити й розібрати тексти (кеш): texts 001-115871 або --z-file reiestr.tsv
  punkt       дослівні пункти: punkt 001-115871 103-104 [--pereklad] [--dumka]
  grep        регулярний вираз у текстах вибірки: grep "search warrant" --z-file r.tsv [--rozdil LAW]
  struktura   розділи й перевірка нумерації пунктів документа: struktura 001-115871
  predmet     пакетом: предмет справи, ключові слова шапки, висновки, підстави неприйнятності: predmet --z-file r.tsv
  report      реєстр Excel і зведений PDF із закладками: report --z-file r.tsv --xlsx r.xlsx --pdf r.pdf
  pereklad    українські переклади справи: pereklad 21722/11
  vykonannia  стан виконання (HUDOC-EXEC): vykonannia 21722/11
  slovnyky    словники HUDOC (тезаурус, органи, типи)
  pozytsii    картки позицій: pozytsii незалежність --stattia 6-1 [--povno]
  indeks      індекс метаданих: --stan | --onovyty | --zibraty ТЕКА (збирання — GitHub Actions)

Ввічливість: власний User-Agent, не більше 2 запитів на секунду, повтор на 429/5xx, кеш ~/.cache/hudoc.
HUDOC віддає не більше 10 000 записів на запит — більші вибірки скрипт сам ділить за датами.
"""
import argparse, csv, datetime as dt, gzip, hashlib, html.parser, json, os, re, shutil, sqlite3, sys, time
import urllib.error, urllib.parse, urllib.request

VERSIA = "0.6.0"
UA = f"sdi-tools-hudoc/{VERSIA} (+https://github.com/viacheslavpleskach-cpu/espl-hudoc)"
ECHR = "https://hudoc.echr.coe.int"
EXEC = "https://hudoc.exec.coe.int"
RELIZ = "https://github.com/viacheslavpleskach-cpu/espl-hudoc/releases/latest/download"
POZYTSII_URL = "https://raw.githubusercontent.com/viacheslavpleskach-cpu/espl-hudoc/main/pozytsii/pozytsii.csv"
KESH = os.path.expanduser(os.environ.get("HUDOC_CACHE", "~/.cache/hudoc"))
INTERVAL = 0.5
MEZHA = 10000            # HUDOC: start + length не більше 10 000
STARYI_INDEKS = 10       # днів — попередження про застарілий індекс
_ostannii = [0.0]
LICHYLNYK = {"zapyty": 0}

POLIA_ECHR = ["itemid", "docname", "doctype", "doctypebranch", "appno", "extractedappno", "conclusion", "article",
              "violation", "nonviolation", "importance", "originatingbody", "typedescription", "kpdate",
              "judgementdate", "decisiondate", "introductiondate", "documentcollectionid2", "languageisocode",
              "respondent", "ecli", "kpthesaurus", "separateopinion", "createddate", "scl", "sclappnos",
              "representedby", "applicability", "rulesofcourt", "issue"]
POLIA_EXEC = ["execidentifier", "exectitle", "execdocumenttype", "execappno", "execstate", "execlanguage",
              "execshortdesc", "execsupervision", "execclassindicator", "execthemedomain", "execisclosed", "exectype",
              "execpublisheddate", "execpublisheddateastext", "execjudgmentdateastext", "execfinaljudgmentdateastext",
              "execfinalresolutiondateastext", "execcontentstoreid", "execmastergroupid", "execshortstatusexecution",
              "execgroup", "execviolations", "execcmmeetingnumber"]
DATA_POLE = {ECHR: "kpdate", EXEC: "execpublisheddate"}
ID_POLE = {ECHR: "itemid", EXEC: "execidentifier"}

TYPY = {  # людська назва -> doctype за мовою
    "rishennia": {"eng": "HEJUD", "fre": "HFJUD", "ukr": "HJUDUKR"},
    "ukhvaly": {"eng": "HEDEC", "fre": "HFDEC", "ukr": "HDECUKR"},
    "komunikovani": {"eng": "HECOM", "fre": "HFCOM"},
    "rezume": {"eng": "CLIN", "fre": "CLINF"},
    "rezoliutsii": {"eng": "HERES54", "fre": "HFRES54"},
    "konsultatyvni": {"eng": "ADVPRO16OPENG", "fre": "ADVPRO16OPFRE", "ukr": "ADVPRO16OPUKR"},
}
SKLAD = {"vp": ["GRANDCHAMBER", "DECGRANDCHAMBER"], "palata": ["CHAMBER", "ADMISSIBILITY"],
         "komitet": ["COMMITTEE", "ADMISSIBILITYCOM"]}
VAZHL = {"key": "1", "1": "2", "2": "3", "3": "4"}   # людське значення -> код HUDOC
VAZHL_NAZVA = {"1": "Key", "2": "1", "3": "2", "4": "3"}


def log(*x):
    print(*x, file=sys.stderr)


# ---------- мережа ----------
def zapyt(url, tekst=False, bajty=False, sproby=4):
    for i in range(sproby):
        pauza = INTERVAL - (time.time() - _ostannii[0])
        if pauza > 0:
            time.sleep(pauza)
        _ostannii[0] = time.time()
        LICHYLNYK["zapyty"] += 1
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                dani = r.read()
            if bajty:
                return dani
            return dani.decode("utf-8", "replace") if tekst else json.loads(dani.decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < sproby - 1:
                time.sleep(2 ** (i + 1)); continue
            raise SystemExit(f"HUDOC: HTTP {e.code} для {url}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if i < sproby - 1:
                time.sleep(2 ** (i + 1)); continue
            raise SystemExit(f"Недоступно: {e} ({url})")


def q(s):
    return urllib.parse.quote(s, safe=":()\"=<>*-/,.")


def lichba(zq, baza=ECHR):
    d = zapyt(f"{baza}/app/query/results?query={q(zq)}&select={ID_POLE[baza]}&sort=&start=0&length=1")
    return d.get("resultcount", 0)


def _storinky(zq, polia, sort, limit, baza):
    vse, start = [], 0
    while True:
        dov = 500 if limit is None else min(500, limit - len(vse))
        dov = min(dov, MEZHA - start)
        if dov <= 0:
            break
        d = zapyt(f"{baza}/app/query/results?query={q(zq)}&select={polia}&sort={q(sort)}&start={start}&length={dov}")
        porcia = [x["columns"] for x in d.get("results", [])]
        vse += porcia
        start += len(porcia)
        if not porcia or start >= d.get("resultcount", 0):
            break
    return vse


def _iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%S.0Z")


def chastyny_za_datamy(zq, baza):
    """Ділить запит за датами на частини до MEZHA записів. Повертає [(запит, кількість)]."""
    import datetime as dt
    pole = DATA_POLE[baza]
    rez = []
    stari = f'{zq} AND {pole}<"1000-01-01T00:00:00.0Z"'
    n0 = lichba(stari, baza)
    if n0:
        rez.append((stari, n0))
    cherha = [(dt.datetime(1000, 1, 1), dt.datetime(2100, 1, 1))]
    while cherha:
        a, b = cherha.pop(0)
        zz = f'{zq} AND {pole}>="{_iso(a)}" AND {pole}<"{_iso(b)}"'
        n = lichba(zz, baza)
        if n == 0:
            continue
        if n <= MEZHA - 500 or (b - a).total_seconds() <= 86400:
            if n > MEZHA:
                log(f"УВАГА: за одну добу {a:%d.%m.%Y} — {n} записів, HUDOC віддасть лише {MEZHA}")
            rez.append((zz, n))
        else:
            s = a + (b - a) / 2
            s = s.replace(hour=0, minute=0, second=0, microsecond=0) if (b - a).days > 2 else s
            cherha[:0] = [(a, s), (s, b)]
    return rez


def rezultaty(zq, polia, sort="kpdate Descending", limit=None, baza=ECHR):
    """Усі записи за запитом; понад 10 000 — частинами за датами, без дублів."""
    if isinstance(polia, list):
        polia = ",".join(polia)
    vsogo = lichba(zq, baza)
    if vsogo <= MEZHA or (limit is not None and limit <= MEZHA):
        return _storinky(zq, polia, sort, limit, baza), vsogo
    log(f"HUDOC: {vsogo} записів — понад {MEZHA}, ділю за датами…")
    vse, bachyv = [], set()
    for zz, n in chastyny_za_datamy(zq, baza):
        for r in _storinky(zz, polia, sort, None, baza):
            k = r.get(ID_POLE[baza])
            if k not in bachyv:
                bachyv.add(k); vse.append(r)
        if limit and len(vse) >= limit:
            break
    if not limit and len(vse) != vsogo:
        log(f"УВАГА: отримано {len(vse)} з {vsogo} (різниця — документи без дати або змінені під час збирання)")
    return vse, vsogo


# ---------- індекс ----------
def indeks_teka():
    return os.path.join(KESH, "indeks")


def indeks_meta():
    f = os.path.join(indeks_teka(), "meta.json")
    return json.load(open(f, encoding="utf-8")) if os.path.exists(f) else None


def indeks_db():
    f = os.path.join(indeks_teka(), "hudoc.sqlite")
    return f if os.path.exists(f) else None


def zavantazhyty(url, shliakh):
    tmp = shliakh + ".tmp"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=600) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    os.replace(tmp, shliakh)


def onovyty_indeks(prymusovo=False, tykho=False):
    """Завантажує індекс із релізу espl-hudoc, якщо локального немає або вийшов новіший. Повертає шлях або None."""
    os.makedirs(indeks_teka(), exist_ok=True)
    lok = indeks_meta()
    perevirka = os.path.join(indeks_teka(), ".perevireno")
    if not prymusovo and lok and indeks_db() and os.path.exists(perevirka) and time.time() - os.path.getmtime(perevirka) < 6 * 3600:
        return indeks_db()
    try:
        req = urllib.request.Request(f"{RELIZ}/meta.json", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            viddal = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        if not tykho:
            log(f"Реліз індексу недоступний ({e}); працюю {'з локальним індексом' if indeks_db() else 'з HUDOC напряму'}.")
        return indeks_db()
    open(perevirka, "w").close()
    if not prymusovo and lok and indeks_db() and lok.get("sha256_gz") == viddal.get("sha256_gz"):
        return indeks_db()
    log(f"Завантажую індекс HUDOC від {viddal.get('zibrano','?')} ({viddal.get('rozmir_gz',0)/1e6:.0f} МБ; одноразово, ≈5–30 с; "
        f"щоб це не сталося посеред роботи — на початку: indeks --onovyty)…")
    gz = os.path.join(indeks_teka(), "hudoc.sqlite.gz")
    zavantazhyty(f"{RELIZ}/hudoc.sqlite.gz", gz)
    h = hashlib.sha256(open(gz, "rb").read()).hexdigest()
    if viddal.get("sha256_gz") and h != viddal["sha256_gz"]:
        os.remove(gz)
        raise SystemExit("Індекс пошкоджено під час завантаження (SHA-256 не збігається) — повторіть пізніше.")
    with gzip.open(gz, "rb") as fi, open(os.path.join(indeks_teka(), "hudoc.sqlite.tmp"), "wb") as fo:
        shutil.copyfileobj(fi, fo, 1 << 20)
    os.replace(os.path.join(indeks_teka(), "hudoc.sqlite.tmp"), os.path.join(indeks_teka(), "hudoc.sqlite"))
    os.remove(gz)
    for nazva in ("slovnyky.json",):
        try:
            zavantazhyty(f"{RELIZ}/{nazva}", os.path.join(KESH, nazva))
        except Exception:
            pass
    json.dump(viddal, open(os.path.join(indeks_teka(), "meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return indeks_db()


def vik_indeksu(m):
    import datetime as dt
    try:
        z = dt.datetime.fromisoformat(m["zibrano"].replace("Z", "+00:00"))
        return (dt.datetime.now(dt.timezone.utc) - z).days
    except Exception:
        return None


# ---------- словники ----------
def slovnyky(onovyty=False):
    f = os.path.join(KESH, "slovnyky.json")
    if os.path.exists(f) and not onovyty and time.time() - os.path.getmtime(f) < 30 * 86400:
        return json.load(open(f, encoding="utf-8"))
    os.makedirs(KESH, exist_ok=True)
    rez = zibraty_slovnyky()
    json.dump(rez, open(f, "w", encoding="utf-8"), ensure_ascii=False)
    return rez


def zibraty_slovnyky():
    rez = {}
    for nazva, baza, site in (("echr", ECHR, "_global,_globaleng,echr,echrmain,echreng"),
                              ("exec", EXEC, "_global,_globaleng,exec,execmain,execeng")):
        url = (f"{baza}/app/odata/resources?endpoint=Taxonomy&select=Title,TermParent,TermName,TermValue,ItemOrder"
               f"&filter=Site%5B{site}%5D&order=siteDesc")
        d = {}
        for x in zapyt(url):
            d.setdefault(x["Title"], {})[x["TermValue"]] = {"nazva": x["TermName"], "batko": x["TermParent"]}
        rez[nazva] = d
    return rez


def tezaurus_kody(slovo, sl):
    kw = sl["echr"].get("ECHR Keywords", {})
    if re.fullmatch(r"\d+", slovo):
        return [slovo]
    s = slovo.lower()
    return [k for k, v in kw.items() if s in v["nazva"].lower()]


def rozshyfruvaty_tezaurus(kody, sl):
    kw = sl["echr"].get("ECHR Keywords", {})
    return "; ".join(kw.get(k, {}).get("nazva", k) for k in (kody or "").split(";") if k)


# ---------- перевірка введення (з 19.12.2026; ті самі правила — у codices.py і cjeu.py) ----------
def data_iso(s, nazva="--vid"):
    """Дата РРРР-ММ-ДД, ДД.ММ.РРРР чи РРРР → РРРР-ММ-ДД; неіснуюча дата чи інший формат — помилка (раніше фільтр
    мовчки зникав: дати порівнювалися як рядки, і «01.01.2025» пропускала все)."""
    if not s:
        return s
    t = s.strip()
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", t) or None
    if m:
        r, mi, d = m.groups()
    elif re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", t):
        d, mi, r = t.split(".")
    elif re.fullmatch(r"\d{4}", t):
        r, mi, d = t, "12" if nazva == "--do" else "1", "31" if nazva == "--do" else "1"
    else:
        raise SystemExit(f"{nazva}: «{s}» — дата має бути РРРР-ММ-ДД, ДД.ММ.РРРР або РРРР")
    try:
        return dt.date(int(r), int(mi), int(d)).isoformat()
    except ValueError:
        raise SystemExit(f"{nazva}: «{s}» — такої дати немає")


def mezhi_dat(vid, do):
    vid, do = data_iso(vid, "--vid"), data_iso(do, "--do")
    if vid and do and vid > do:
        raise SystemExit(f"--vid {vid} пізніше за --do {do}")
    return vid, do


def vybir(znach, dozvoleni, nazva, synonimy=None):
    """Значення зі списку (без урахування регістру) або синонім → канонічне; інакше помилка з переліком."""
    z = (znach or "").strip().lower()
    for d in dozvoleni:
        if z == d.lower():
            return d
    for k, v in (synonimy or {}).items():
        if z in v:
            return k
    raise SystemExit(f"{nazva}: «{znach}» — можливі: {', '.join(dozvoleni)}")


def teka_dlia(shliakh):
    """Створює теку для файла виводу (раніше — FileNotFoundError з traceback)."""
    d = os.path.dirname(os.path.abspath(shliakh or "."))
    if shliakh and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)


def norm_zaiava(s):
    """№ заяви: «21722-11», « no. 21722/11 », «№21722/11», «21722/2011» → «21722/11»."""
    t = (s or "").strip()
    t = re.sub(r"^(?:no\.?|nos\.?|№|N°)\s*", "", t, flags=re.I).strip()
    m = re.fullmatch(r"(\d{1,6})\s*[/\-‑–]\s*(\d{2}|\d{4})", t)
    if not m:
        return t
    rik = m.group(2)
    return f"{m.group(1)}/{rik[-2:] if len(rik) == 4 else rik}"


def norm_stattia(s):
    """Стаття: «6§1», «6 § 1», «6.1», «Art. 6-1», «ст. 6» → «6-1» / «6»; «p1-1» → «P1-1»."""
    t = re.sub(r"^(?:art(?:icle)?\.?|ст(?:аття)?\.?)\s*", "", (s or "").strip(), flags=re.I)
    t = re.sub(r"\s*(?:§|\.|п\.)\s*", "-", t)
    t = re.sub(r"\s+", "", t)
    return re.sub(r"^p", "P", t)


SKLAD_SYNONIMY = {"vp": ["grand", "grandchamber", "gc", "велика", "велика палата", "вп"],
                  "palata": ["chamber", "палата"], "komitet": ["committee", "комітет"]}


# ---------- фільтри ----------
def sp(x):
    return [t.strip() for t in (x or "").split(",") if t.strip()]


def tokeny(v):
    return set(t.strip() for t in (v or "").split(";") if t.strip())


def zbih_statti(tok, x):
    return any(t == x or t.startswith(x + "-") or t.startswith(x + "+") for t in tok)


def filtry(a, sl):
    """Розбір фільтрів: множини для точної перевірки + частини запиту HUDOC."""
    f = {}
    mova = (a.mova or "eng").lower()
    if a.typ and a.typ != "vsi":
        dt_, ukr = set(), False
        for t in sp(a.typ):
            if t == "pereklady":
                ukr = True; continue
            if t not in TYPY:
                raise SystemExit(f"Невідомий --typ {t}; можливі: {', '.join(TYPY)}, pereklady, vsi")
            if mova not in TYPY[t]:
                # раніше тип мовчки зникав, і --typ rezume --mova ukr давав рішення англійською
                raise SystemExit(f"--typ {t}: версії мовою {mova} в HUDOC немає; є: {', '.join(TYPY[t])}"
                                 + (" (українські переклади рішень і ухвал — --typ pereklady)" if mova == "ukr" else ""))
            dt_.add(TYPY[t][mova])
        f["doctype"], f["ukr"] = dt_, ukr
    f["derzhava"] = set(x.upper() for x in sp(a.derzhava))
    for x in f["derzhava"]:
        if not re.fullmatch(r"[A-Z]{3}", x):
            raise SystemExit(f"--derzhava: «{x}» — код держави HUDOC з трьох латинських літер (UKR, POL, RUS…)")
    if mova not in ("eng", "fre", "ukr"):
        raise SystemExit(f"--mova: «{a.mova}» — можливі: eng, fre, ukr")
    f["sklad"] = set(k for s in sp(a.sklad) for k in SKLAD[vybir(s, list(SKLAD), "--sklad", SKLAD_SYNONIMY)])
    try:
        f["vazhl"] = set(VAZHL[v.lower()] for v in sp(a.vazhlyvist))
    except KeyError:
        raise SystemExit("--vazhlyvist: key, 1, 2, 3")
    f["stattia"], f["por"], f["nepor"] = ([norm_stattia(x) for x in sp(v)] for v in (a.stattia, a.porushennia, a.neporushennia))
    f["zaiava"] = [norm_zaiava(x) for x in sp(a.zaiava)]
    f["ecli"] = (a.ecli or "").strip().upper() or None
    f["vid"], f["do"] = mezhi_dat(a.vid, a.do)
    f["dumka"] = a.okrema_dumka
    kody = []
    for s in sp(a.tezaurus):
        kody += tezaurus_kody(s, sl)
    if a.tezaurus and not kody:
        raise SystemExit(f"Тезаурус: не знайдено «{a.tezaurus}». Список: slovnyky --tezaurus <слово>")
    f["tez"] = set(kody)
    return f


def zapyt_hudoc(f, a):
    ch = ["contentsitename:ECHR"]
    d = [f"doctype:{x}" for x in sorted(f.get("doctype", ()))] + (["languageisocode:UKR"] if f.get("ukr") else [])
    if d:
        ch.append("(" + " OR ".join(d) + ")")
    if f["derzhava"]:
        ch.append("(" + " OR ".join(f"respondent:{x}" for x in sorted(f["derzhava"])) + ")")
    if f["sklad"]:
        # без лапок HUDOC шукає неточно (DECGRANDCHAMBER OR GRANDCHAMBER для України — 0 замість 3)
        ch.append("(" + " OR ".join(f'documentcollectionid2:"{k}"' for k in sorted(f["sklad"])) + ")")
    if f["vazhl"]:
        ch.append("(" + " OR ".join(f"importance:{k}" for k in sorted(f["vazhl"])) + ")")
    if f["stattia"]:
        ch.append("(" + " OR ".join(f"article:{x}" for x in f["stattia"]) + ")")
    if f["por"]:
        ch.append("(" + " OR ".join(f'violation:"{x}"' for x in f["por"]) + ")")
    if f["nepor"]:
        ch.append("(" + " OR ".join(f'nonviolation:"{x}"' for x in f["nepor"]) + ")")
    if f["zaiava"]:
        ch.append("(" + " OR ".join(f'appno:"{x}"' for x in f["zaiava"]) + ")")
    if f["ecli"]:
        ch.append(f'ecli:"{f["ecli"]}"')
    if f["vid"]:
        ch.append(f'kpdate>="{f["vid"]}T00:00:00.0Z"')
    if f["do"]:
        ch.append(f'kpdate<="{f["do"]}T23:59:59.0Z"')
    if f["dumka"]:
        ch.append("separateopinion:TRUE")
    if f["tez"]:
        ch.append("(" + " OR ".join(f"kpthesaurus:{k}" for k in sorted(f["tez"])[:60]) + ")")
    for t in (getattr(a, "tekst", None) or []):
        t = t.strip()
        ch.append(t if (t.startswith("(") or " OR " in t or " AND " in t) else f'"{t}"')
    if getattr(a, "zapyt", None):
        ch.append(f"({a.zapyt})")
    return " AND ".join(ch)


def vidpovidaie(r, f):
    """Точна перевірка запису (сервер HUDOC шукає за полями неточно)."""
    if "doctype" in f and (f["doctype"] or f["ukr"]):
        if not (r.get("doctype") in f["doctype"] or (f["ukr"] and r.get("languageisocode") == "UKR")):
            return False
    if f["derzhava"] and not (f["derzhava"] & tokeny(r.get("respondent"))):
        return False
    if f["sklad"] and not (f["sklad"] & tokeny(r.get("documentcollectionid2"))):
        return False
    if f["vazhl"] and (r.get("importance") or "") not in f["vazhl"]:
        return False
    if f["stattia"] and not any(zbih_statti(tokeny(r.get("article")), x) for x in f["stattia"]):
        return False
    if f["por"] and not any(zbih_statti(tokeny(r.get("violation")), x) for x in f["por"]):
        return False
    if f["nepor"] and not any(zbih_statti(tokeny(r.get("nonviolation")), x) for x in f["nepor"]):
        return False
    if f["zaiava"] and not (set(f["zaiava"]) & tokeny(r.get("appno"))):
        return False
    if f["ecli"] and (r.get("ecli") or "") != f["ecli"]:
        return False
    d = (r.get("kpdate") or "")[:10]
    if f["vid"] and d < f["vid"]:
        return False
    if f["do"] and d > f["do"]:
        return False
    if f["dumka"] and (r.get("separateopinion") or "").upper() != "TRUE":
        return False
    if f["tez"] and not (f["tez"] & tokeny(r.get("kpthesaurus"))):
        return False
    return True


def z_indeksu(f, db):
    """Кандидати з SQLite за грубими умовами; точна перевірка — vidpovidaie()."""
    umovy, par = [], []
    dt_ = sorted(f.get("doctype", ()))
    if dt_ or f.get("ukr"):
        u = []
        if dt_:
            u.append("doctype IN (%s)" % ",".join("?" * len(dt_))); par += dt_
        if f.get("ukr"):
            u.append("languageisocode='UKR'")
        umovy.append("(" + " OR ".join(u) + ")")
    if f["vid"]:
        umovy.append("substr(kpdate,1,10)>=?"); par.append(f["vid"])
    if f["do"]:
        umovy.append("substr(kpdate,1,10)<=?"); par.append(f["do"])
    if f["derzhava"]:
        umovy.append("(" + " OR ".join("respondent LIKE ?" for _ in f["derzhava"]) + ")")
        par += [f"%{x}%" for x in sorted(f["derzhava"])]
    if f["zaiava"]:
        umovy.append("(" + " OR ".join("appno LIKE ?" for _ in f["zaiava"]) + ")")
        par += [f"%{x}%" for x in f["zaiava"]]
    if f["ecli"]:
        umovy.append("ecli=?"); par.append(f["ecli"])
    sql = "SELECT * FROM echr" + (" WHERE " + " AND ".join(umovy) if umovy else "") + " ORDER BY kpdate DESC"
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(sql, par)]
    con.close()
    return rows


def vybirka(a, sl, dzherelo="auto"):
    """Повертає (записи, опис джерела)."""
    f = filtry(a, sl)
    povnotekst = bool(getattr(a, "tekst", None) or getattr(a, "zapyt", None))
    db = None
    if dzherelo != "api" and not povnotekst:
        db = onovyty_indeks(tykho=(dzherelo == "auto"))
        if dzherelo == "indeks" and not db:
            raise SystemExit("Індексу немає і його не вдалося завантажити.")
    if db:
        m = indeks_meta() or {}
        rows = [r for r in z_indeksu(f, db) if vidpovidaie(r, f)]
        opys = f"індекс від {m.get('zibrano','?')[:10]} ({m.get('echr', '?')} док.)"
        vik = vik_indeksu(m)
        if vik is not None and vik > STARYI_INDEKS:
            log(f"УВАГА: індекс старший за {STARYI_INDEKS} днів ({vik} дн.) — перевірте збірку «Збірка індексу HUDOC».")
        mx = m.get("max_createddate")
        if mx:  # документи, додані після збирання індексу
            zq = zapyt_hudoc(f, a) + f' AND createddate>"{mx}"'
            try:
                novi, _ = rezultaty(zq, POLIA_ECHR)
            except SystemExit as e:   # HUDOC недоступний — працюємо з індексом
                log(f"УВАГА: HUDOC недоступний ({e}) — показано лише записи індексу; документи, додані в HUDOC "
                    f"після {mx[:10]}, не перевірено.")
                opys += f"; HUDOC недоступний — документи, додані після {mx[:10]}, не перевірено"
            else:
                bachyv = {r["itemid"] for r in rows}
                dod = [r for r in novi if vidpovidaie(r, f) and r.get("itemid") not in bachyv]
                rows = dod + rows
                opys += f" + {len(dod)} доданих у HUDOC після збирання"
        rows.sort(key=lambda r: r.get("kpdate") or "", reverse=True)
        a._vsogo = len(rows)
        if getattr(a, "limit", None):
            rows = rows[:a.limit]
        return rows, opys
    zq = zapyt_hudoc(f, a)
    rows, vsogo = rezultaty(zq, POLIA_ECHR, limit=getattr(a, "limit", None))
    tochni = [r for r in rows if vidpovidaie(r, f)]
    # з --limit точна кількість після фільтра невідома: HUDOC рахує за своїм (неточним) запитом
    a._vsogo = len(tochni) if len(rows) >= vsogo else f"≤{vsogo} (за запитом HUDOC; точний фільтр — лише для отриманих)"
    return tochni, f"HUDOC напряму: запит «{zq}»; HUDOC {vsogo}, отримано {len(rows)}, після точного фільтра {len(tochni)}"


def sklad_lyudskyi(r):
    c = tokeny(r.get("documentcollectionid2"))
    if c & {"GRANDCHAMBER", "DECGRANDCHAMBER"}: return "Велика палата"
    if c & {"COMMITTEE", "ADMISSIBILITYCOM"}: return "Комітет"
    if c & {"CHAMBER", "ADMISSIBILITY"}: return "Палата"
    return ""


def riadok(r, sl):
    ob = sl["echr"].get("OriginatingBody", {})
    return {
        "itemid": r.get("itemid", ""),
        "data": (r.get("kpdate") or "")[:10],
        "nazva": r.get("docname", ""),
        "typ": r.get("doctype", ""),
        "sklad": sklad_lyudskyi(r),
        "orhan": ob.get(r.get("originatingbody") or "", {}).get("nazva", ""),
        "vazhlyvist": VAZHL_NAZVA.get(r.get("importance") or "", ""),
        "zaiavy": r.get("appno", ""),
        "derzhava": r.get("respondent", ""),
        "statti": r.get("article", ""),
        "porushennia": r.get("violation", ""),
        "neporushennia": r.get("nonviolation", ""),
        "vysnovky": r.get("conclusion", ""),
        "tezaurus": rozshyfruvaty_tezaurus(r.get("kpthesaurus"), sl),
        "okrema_dumka": "так" if (r.get("separateopinion") or "").upper() == "TRUE" else "",
        "ecli": r.get("ecli", ""),
        "dodano": (r.get("createddate") or "")[:10],
        "url": f"https://hudoc.echr.coe.int/eng?i={r.get('itemid','')}",
    }


SHYRYNY = {"itemid": 13, "data": 11, "nazva": 55, "vysnovky": 70, "tezaurus": 50, "fragment": 100, "rozdil": 40, "url": 40}


def zapysaty(riadky, shliakh, arkush="HUDOC"):
    if not riadky:
        print("Нічого не знайдено."); return
    teka_dlia(shliakh)
    kolonky = list(riadky[0].keys())
    if shliakh and shliakh.endswith(".xlsx"):
        try:
            import openpyxl
            from openpyxl.styles import Font, Alignment
        except ImportError:
            shliakh = shliakh[:-5] + ".tsv"
            log("openpyxl немає — зберігаю TSV:", shliakh)
        else:
            wb = openpyxl.Workbook(); ws = wb.active; ws.title = arkush[:31]
            ws.append(kolonky)
            for c in ws[1]: c.font = Font(bold=True)
            for r in riadky: ws.append([r[k] for k in kolonky])
            for i, k in enumerate(kolonky):
                ws.column_dimensions[openpyxl.utils.get_column_letter(i + 1)].width = SHYRYNY.get(k, 14)
            if "url" in kolonky:
                ci = kolonky.index("url") + 1
                for row in ws.iter_rows(min_row=2, min_col=ci, max_col=ci):
                    for c in row:
                        if c.value: c.hyperlink = c.value; c.style = "Hyperlink"
            for row in ws.iter_rows(min_row=2):
                for c in row: c.alignment = Alignment(wrap_text=True, vertical="top")
            ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
            wb.properties.creator = "В'ячеслав Плескач"
            wb.save(shliakh); log(f"Збережено {len(riadky)} рядків: {shliakh}"); return
    out = open(shliakh, "w", encoding="utf-8", newline="") if shliakh else sys.stdout
    w = csv.DictWriter(out, kolonky, delimiter="\t", extrasaction="ignore")
    w.writeheader(); w.writerows(riadky)
    if shliakh:
        out.close(); log(f"Збережено {len(riadky)} рядків: {shliakh}")


def cmd_meta(a):
    sl = slovnyky()
    rows, opys = vybirka(a, sl, a.dzherelo)
    vsogo = getattr(a, "_vsogo", len(rows))
    pokaz = f"знайдено {vsogo}, показано {len(rows)} (--limit {a.limit})" if (
        getattr(a, "limit", None) and vsogo != len(rows)) else f"знайдено {len(rows)}"
    log(f"Джерело: {opys}; {pokaz}; запитів до HUDOC {LICHYLNYK['zapyty']}")
    riadky = [riadok(r, sl) for r in rows]
    if a.kolonky:
        kk = [k.strip() for k in a.kolonky.split(",") if k.strip()]
        if riadky:
            zaivi = [k for k in kk if k not in riadky[0]]
            if zaivi:
                raise SystemExit(f"--kolonky: немає колонок {', '.join(zaivi)}; є: {', '.join(riadky[0])}")
        riadky = [{k: r[k] for k in kk} for r in riadky]
    zapysaty(riadky, a.vyvid)


def cmd_lichylnyky(a):
    sl = slovnyky()
    zq = zapyt_hudoc(filtry(a, sl), a)
    d = zapyt(f"{ECHR}/app/query/refiners?query={q(zq)}&refiners={a.pole}(filter=1000)")
    for x in d:
        print(f"{x['refinementname']}\t{x['refinementcount']}")


# ---------- тексти ----------
ZAGOLOVKY = re.compile(
    r"^(?:[IVXL]+\.\s*)?(INTRODUCTION|PROCEDURE|THE FACTS|THE CIRCUMSTANCES OF THE CASE|RELEVANT .*|THE LAW|"
    r"FOR THESE REASONS.*|APPLICATION OF ARTICLE 41.*|.*OPINION OF JUDGES? .*|.*OPINION OF JUDGE.*|APPENDIX.*|ANNEX.*|"
    r"ALLEGED VIOLATION.*|SUBJECT[- ]MATTER OF THE CASE|THE COURT.S ASSESSMENT|OTHER ALLEGED VIOLATIONS.*|"
    r"REMAINING COMPLAINTS.*|OTHER COMPLAINTS.*|JOINDER OF THE APPLICATIONS|PRELIMINARY (ISSUE|REMARKS|OBJECTION).*|"
    r"COMPLAINTS?|AS TO THE LAW|THE FACTS AND PROCEEDINGS|"
    r"ВСТУП|ПРОЦЕДУРА|ФАКТИ|ОБСТАВИНИ СПРАВИ|ВІДПОВІДН.*|ПРАВО|(?:ЗА|НА|З) ЦИХ ПІДСТАВ.*|ЗАСТОСУВАННЯ СТАТТІ 41.*|"
    r".*ДУМКА СУДД.*|ДОДАТОК.*|СТВЕРДЖУВАН.*ПОРУШЕННЯ.*|ПРЕДМЕТ СПРАВИ|ОЦІНКА СУДУ|ОБ.ЄДНАННЯ ЗАЯВ|ІНШІ СТВЕРДЖУВАН.*|"
    r"СКАРГИ|ІНШІ СКАРГИ.*)$", re.I)
DUMKA = re.compile(r"(?i)OPINION OF JUDGE|ДУМКА СУДД|DECLARATION OF JUDGE|ЗАЯВА СУДД")
DODATOK = re.compile(r"(?i)^(APPENDIX|ANNEX|ДОДАТОК)")
RYMSKI = r"(?:i|ii|iii|iv|v|vi|vii|viii|ix|x|xi|xii)"
POCHATOK = re.compile(r"(?i)(delivers the following (judgment|decision|advisory opinion)|decides as follows|"
                      r"gives the following (judgment|decision)|delivers the following opinion|"
                      r"постановляє (таке|наступне) рішення|ухвалює (таке|наступне)|вирішує (таке|наступне)|"
                      r"ухвалив (таке|наступне)|постановляє таку ухвалу|постановив таке рішення|виносить таке рішення)")
# пункт, що вводить цитату чи перелік, закінчується службовим словом — це не підзаголовок
VSTUP = re.compile(r"(?i)\b(as|are|is|was|were|be|that|follows|provides?|reads?|states?|stated|include[sd]?|including|"
                   r"namely|of|the|to|and|or|by|in|on|for|with|under|which|where|whether|from|такі|таке|такий|що|як|"
                   r"передбачає|передбачено|зазначено|визначає|наступне|наступним|таким|чином|так|має|є)\s*$")


class _Rozbir(html.parser.HTMLParser):
    BLOKY = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "div"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.abz, self.buf, self.v_tr, self.komirky, self.komirka = [], [], False, [], None
        self.styl = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"): self.styl += 1
        if tag == "tr": self.v_tr, self.komirky = True, []
        elif tag in ("td", "th") and self.v_tr: self.komirka = []
        elif tag == "br": self._dodaty(" ")

    def handle_endtag(self, tag):
        if tag in ("style", "script"): self.styl -= 1
        if tag in ("td", "th") and self.v_tr and self.komirka is not None:
            self.komirky.append(re.sub(r"\s+", " ", "".join(self.komirka)).strip()); self.komirka = None
        elif tag == "tr" and self.v_tr:
            self.v_tr = False
            k = [c for c in self.komirky if c]
            if k: self.abz.append(("tablytsia", " | ".join(k)))
        elif tag in self.BLOKY and not self.v_tr:
            self._skynuty()

    def _skynuty(self):
        t = re.sub(r"\s+", " ", "".join(self.buf)).strip(); self.buf = []
        if t: self.abz.append(("abz", t))

    def close(self):
        super().close(); self._skynuty()

    def _dodaty(self, d):
        if self.styl: return
        if self.v_tr and self.komirka is not None: self.komirka.append(d)
        elif not self.v_tr: self.buf.append(d)

    def handle_data(self, d): self._dodaty(d)


def rozibraty(html_tekst):
    """Абзаци -> пункти: {"n", "rozdil", "chastyna" (osnovna|dumka|dodatok), "tekst"}.
    Номер пункту Суду приймається, лише якщо продовжує нумерацію (інакше це нумерація цитованого закону);
    в окремих думках нумерація починається заново."""
    p = _Rozbir(); p.feed(html_tekst); p.close()
    punkty, shliakh, potochnyi = [], [(0, "Шапка")], None
    chastyna, ostannii, osn_bulo = "osnovna", 0, False
    # основний текст починається після формули «Delivers the following judgment…»; до неї — шапка і зміст
    pochatok = next((i for i, (v, t) in enumerate(p.abz) if v == "abz" and POCHATOK.search(t)), -1)

    def nazva():
        return " > ".join(t for _, t in shliakh)

    def zagolovok(riven, t):
        nonlocal shliakh
        shliakh = [x for x in shliakh if x[0] < riven] + [(riven, t)]

    def nastupnyi_nomer(i_abz):
        """Номер найближчого наступного пункту, що продовжує нумерацію (або None)."""
        for v2, t2 in p.abz[i_abz + 1:i_abz + 12]:
            m2 = re.match(r"^(\d{1,4})\.\s", t2)
            if v2 == "abz" and m2 and ostannii < int(m2.group(1)) <= ostannii + 4:
                return int(m2.group(1))
        return None

    for i_abz, (vyd, t) in enumerate(p.abz):
        if i_abz <= pochatok:
            punkty.append({"n": None, "rozdil": "Шапка", "chastyna": "osnovna", "tekst": t}); continue
        m = re.match(r"^(\d{1,4})\.\s+(.+)", t, re.S)
        if vyd == "abz" and ostannii and chastyna != "dumka":
            # номер пункту, зіпсований у джерелі: «216199.» (злитий з іншою нумерацією), «421.», «3O.», «l.»
            m_z = re.match(r"^(\d[\dOol]{0,6}|[Ool]\d{1,6})\.\s+(.+)", t, re.S)   # без «I.», «II.» — це римські цифри
            ochik = str(ostannii + 1)
            if m_z and not (m and ostannii < int(m.group(1)) <= ostannii + 3):
                tok = m_z.group(1)
                vypr = tok.translate(str.maketrans("Ool", "001"))
                if (vypr == ochik and tok != vypr) or (
                        tok.isdigit() and tok != ochik and len(tok) <= len(ochik) + 3 and len(m_z.group(2)) > 80
                        and (tok.startswith(ochik) or tok.endswith(ochik))):
                    t = ochik + ". " + m_z.group(2)
                    m = re.match(r"^(\d{1,4})\.\s+(.+)", t, re.S)
        bez_kintsia = len(t) < 200 and not re.search(r"[.;:,”\"»)…—–-]$", t)
        # рядок переліку («(a) that …; and», «(i) to …») — частина пункту, а не заголовок
        perelik = bool((len(t) > 70 and re.match(rf"^(\([a-z]\)|\({RYMSKI}\))\s+[a-zа-яіїєґ]", t))
                       or re.search(r"(?:[;,]\s*|\s)\[?(and|or|та|і|й|або|чи)\]?$", t))
        if vyd == "abz" and not m and len(t) < 200 and ZAGOLOVKY.match(t):
            if DUMKA.search(t) and osn_bulo:      # зміст на початку документа не перемикає на думки
                chastyna, ostannii = "dumka", 0
            elif DODATOK.match(t) and osn_bulo:
                chastyna = "dodatok"
            zagolovok(0, t); potochnyi = None; continue
        if (vyd == "abz" and m and bez_kintsia and len(t) < 100 and not VSTUP.search(t)
                and not (ostannii and int(m.group(1)) == ostannii + 1 and nastupnyi_nomer(i_abz) != ostannii + 1)):
            zagolovok(2, t); potochnyi = None; continue   # «1. The first applicant» — підзаголовок, не пункт
            # (короткий «65. On the merits, the Supreme Court noted» з наступним номером 66 — це пункт)
        if (vyd == "abz" and not m and bez_kintsia and re.match(r"^[A-ZА-ЯІЇЄҐ]", t)
                and t.upper() == t and re.search(r"[A-ZА-ЯІЇЄҐ]{4}", t)):
            zagolovok(0, t); potochnyi = None; continue
        if vyd == "abz" and not m and bez_kintsia and not perelik and re.match(rf"^([A-H]\.|\([a-z]\)|\({RYMSKI}\)|\d\.)\s", t):
            riven = (1 if re.match(r"^[A-H]\.", t) else 2 if re.match(r"^\d\.", t) else
                     4 if re.match(rf"^\({RYMSKI}\)", t) else 3)
            zagolovok(riven, t); potochnyi = None; continue
        if vyd == "abz" and m:
            n = int(m.group(1))
            if ostannii < n <= ostannii + 3:  # продовження нумерації Суду (допускаємо пропуск до 2)
                ostannii = n
                osn_bulo = osn_bulo or chastyna == "osnovna"
                potochnyi = {"n": n, "rozdil": nazva(), "chastyna": chastyna, "tekst": m.group(2)}
                punkty.append(potochnyi); continue
        if potochnyi is not None and potochnyi["rozdil"] == nazva():
            potochnyi["tekst"] += "\n" + t          # продовження пункту (цитата закону, перелік, таблиця)
        else:
            punkty.append({"n": None, "rozdil": nazva(), "chastyna": chastyna, "tekst": t})
    return punkty


ROZBIR_VERSIA = 6  # змінюється, коли змінюється rozibraty(): кеш перерозбирається


def tekst(itemid, baza="ECHR"):
    d = os.path.join(KESH, "teksty"); os.makedirs(d, exist_ok=True)
    fj = os.path.join(d, f"{itemid}.json"); fh = os.path.join(d, f"{itemid}.html.gz")
    if os.path.exists(fj):
        dani = json.load(open(fj, encoding="utf-8"))
        if isinstance(dani, dict) and dani.get("v") == ROZBIR_VERSIA:
            return dani["punkty"]
    if os.path.exists(fh):
        h = gzip.open(fh, "rt", encoding="utf-8").read()
    else:
        h = zapyt(f"{ECHR}/app/conversion/docx/html/body?library={baza}&id={itemid}", tekst=True)
        with gzip.open(fh, "wt", encoding="utf-8") as fo:
            fo.write(h)
    punkty = rozibraty(h)
    if not punkty:
        log(f"УВАГА: HUDOC не віддає текст {itemid} (порожня відповідь конвертера) — перевірити вручну: "
            f"https://hudoc.echr.coe.int/eng?i={itemid}")
    json.dump({"v": ROZBIR_VERSIA, "punkty": punkty}, open(fj, "w", encoding="utf-8"), ensure_ascii=False)
    return punkty


def itemids_z(a):
    ids = list(getattr(a, "itemid", None) or [])
    if getattr(a, "z_file", None):
        with open(a.z_file, encoding="utf-8") as f:
            ids += [r["itemid"] for r in csv.DictReader(f, delimiter="\t") if r.get("itemid")]
    return list(dict.fromkeys(ids))


def cmd_texts(a):
    ids = itemids_z(a)
    for i, x in enumerate(ids, 1):
        p = tekst(x)
        if i % 25 == 0 or i == len(ids):
            log(f"{i}/{len(ids)} {x}: {sum(1 for y in p if y['n'])} пунктів")
    log(f"Тексти в кеші: {os.path.join(KESH, 'teksty')}; запитів {LICHYLNYK['zapyty']}")


def diapazon(s):
    rez = set()
    for ch in s.split(","):
        if "-" in ch:
            x, y = ch.split("-"); rez |= set(range(int(x), int(y) + 1))
        else:
            rez.add(int(ch))
    return rez


def struktura_dok(p):
    osn = [y["n"] for y in p if y["n"] and y["chastyna"] == "osnovna"]
    propusky = [n for n in range(1, (max(osn) if osn else 0) + 1) if n not in set(osn)]
    rozdily = []
    for y in p:
        r = y["rozdil"].split(" > ")[0]
        if not rozdily or rozdily[-1][0] != r:
            rozdily.append([r, y["n"]])
    return osn, propusky, rozdily


def cmd_struktura(a):
    for x in a.itemid:
        p = tekst(x)
        osn, prop, rozdily = struktura_dok(p)
        dumky = sorted({y["rozdil"].split(" > ")[0] for y in p if y["chastyna"] == "dumka"})
        print(f"# {x}: пунктів основного тексту {len(osn)} (1–{max(osn) if osn else 0}); "
              f"пропущені номери: {prop or 'немає'}; окремих думок: {len(dumky)}")
        for r, n in rozdily:
            print(f"  {r[:90]}  (з § {n})" if n else f"  {r[:90]}")


# ---------- предмет справи і підстави неприйнятності ----------
PREDMET_ROZDIL = re.compile(r"(?i)SUBJECT[- ]MATTER|INTRODUCTION|ВСТУП|ПРЕДМЕТ СПРАВИ")
PREDMET_FRAZA = re.compile(r"(?i)^(the (present )?(case|application|applications) (concerns?|relates?)|the applicants? (complained|alleged)|"
                           r"справа стосується|заява стосується|заяви стосуються|заявник(и)? скаржил)")
PIDSUMOK = re.compile(r"(?i)[^.]*?(\b(must|should|is to|are to) be (rejected|declared inadmissible)|inadmissible and must be rejected|"
                      r"(strike|struck)[^.]{0,40}out of (its|the) list|має бути відхилен|мають бути відхилен|"
                      r"слід відхилити|визнати неприйнятн|вилучити (заяву|заяви)? ?з реєстру)[^.]*\.")
PIDSTAVY = [
    (r"manifestly ill-founded|явно необґрунтован", "явно необґрунтована (ст. 35 § 3 (a))"),
    (r"ratione materiae", "несумісна ratione materiae (ст. 35 § 3 (a))"),
    (r"ratione personae", "несумісна ratione personae (ст. 35 § 3 (a))"),
    (r"ratione temporis", "несумісна ratione temporis (ст. 35 § 3 (a))"),
    (r"ratione loci", "несумісна ratione loci (ст. 35 § 3 (a))"),
    (r"non-exhaustion|exhaust|невичерпан", "невичерпання засобів захисту (ст. 35 § 1)"),
    (r"six-month|four-month|time-limit|out of time|lodged too late|шестимісячн|чотиримісячн|строк", "пропуск строку (ст. 35 § 1)"),
    (r"abuse of the right|зловживання", "зловживання правом на заяву (ст. 35 § 3 (a))"),
    (r"significant disadvantage|істотної шкоди|значної шкоди", "відсутність істотної шкоди (ст. 35 § 3 (b))"),
    (r"substantially the same|по суті ідентичн", "по суті та сама заява (ст. 35 § 2 (b))"),
    (r"victim|жертв", "статус жертви (ст. 34)"),
    (r"strike[^.]{0,40}out|struck out|Article 37|вилуч", "вилучення з реєстру (ст. 37)"),
]


def kliuchovi(p):
    """Рядок ключових слів зі шапки (у рішеннях з 2015 р.: «Art 10 • Freedom to receive information • …»)."""
    for y in p:
        if y["rozdil"] == "Шапка" and " • " in y["tekst"]:
            return re.sub(r"\s+", " ", y["tekst"])[:600]
    return ""


def predmet_tekst(p):
    """Предмет справи: розділ «Subject matter / Introduction», розділ «Complaints» (старі ухвали),
    речення «The case concerns… / The applicant complained…», перший пункт розділу «право»."""
    tilo = [y for y in p if y["chastyna"] == "osnovna" and y["rozdil"] != "Шапка"
            and not re.match(r"(?i)(for these reasons|за цих підстав|на цих підставах)", y["rozdil"])]
    for rx in (PREDMET_ROZDIL, re.compile(r"(?i)^(COMPLAINTS?|СКАРГИ?)\b")):
        for y in tilo:
            if rx.search(y["rozdil"].split(" > ")[0]) and len(y["tekst"]) > 40:
                return y["n"], y["tekst"]
    for y in tilo:
        if PREDMET_FRAZA.search(y["tekst"]):
            return y["n"], y["tekst"]
    for y in tilo:
        if re.search(r"(?i)\bLAW\b|ПРАВО|ALLEGED VIOLATION|СТВЕРДЖУВАН", y["rozdil"]) and len(y["tekst"]) > 40:
            return y["n"], y["tekst"]
    return (tilo[0]["n"], tilo[0]["tekst"]) if tilo else (None, "")


def pidstavy(p):
    """Підстави неприйнятності / вилучення з реєстру з підсумкових речень ухвали."""
    rechennia = []
    for y in p:
        if y["chastyna"] != "osnovna":
            continue
        for m in PIDSUMOK.finditer(y["tekst"].replace("\n", " ")):
            if re.search(r"(?i)objection|preliminary|заперечення", m.group(0)):
                continue  # «заперечення Уряду відхилено» — не підстава неприйнятності
            rechennia.append((y["n"], m.group(0).strip()))
    mitky = []
    for _, t in rechennia:
        for rx, nazva in PIDSTAVY:
            if re.search(rx, t, re.I) and nazva not in mitky:
                mitky.append(nazva)
    if rechennia and not mitky:
        mitky = ["підставу словами не названо — див. речення"]
    tekst_ = " | ".join(f"§ {n}: {t[:300]}" if n else t[:300] for n, t in rechennia[:6])
    return "; ".join(mitky), tekst_


def cmd_predmet(a):
    sl = slovnyky()
    ids = itemids_z(a)
    if not ids:
        raise SystemExit("Немає документів: itemid або --z-file реєстр.tsv")
    rez = []
    for i, x in enumerate(ids, 1):
        m = metadani_dok(x) or {"itemid": x}
        p = tekst(x)
        n, t = predmet_tekst(p)
        uhvala = (m.get("doctype") or "").startswith(("HEDEC", "HFDEC", "HDEC")) or "inadmissible" in (m.get("conclusion") or "").lower()
        pd, pdt = pidstavy(p) if uhvala else ("", "")
        rez.append({"itemid": x, "data": (m.get("kpdate") or "")[:10], "nazva": m.get("docname", ""),
                    "typ": m.get("doctype", ""), "sklad": sklad_lyudskyi(m), "kliuchovi": kliuchovi(p),
                    "predmet_punkt": n or "", "predmet": t.replace("\n", " ")[: a.dovzhyna],
                    "vysnovky": m.get("conclusion", ""), "pidstavy": pd, "pidstavy_tekst": pdt,
                    "url": f"https://hudoc.echr.coe.int/eng?i={x}"})
        if i % 10 == 0:
            log(f"  {i}/{len(ids)}")
    log(f"Документів {len(rez)}; запитів до HUDOC {LICHYLNYK['zapyty']}")
    zapysaty(rez, a.vyvid, "Предмет")


# ---------- переклади ----------
def klasyfikuvaty_pereklad(r):
    nm = r.get("docname", "")
    m = re.search(r"\[(.*?)\]\s*(.*)$", nm)
    khvist = (m.group(2) if m else "").strip(" -")
    rezume = bool(re.search(r"summary", (m.group(1) if m else "") + " " + khvist, re.I))
    perekladach = re.sub(r"^(legal\s+)?summary\s+", "", khvist, flags=re.I)
    perekladach = re.sub(r"^by\s+(the\s+)?", "", perekladach, flags=re.I).strip()
    derzh = bool(re.search(r"Ministry of Justice of Ukraine|Agent before the European Court", khvist))
    status = ("переклад Мін'юсту / Офісу Уповноваженого" if (derzh and not rezume)
              else "резюме" if rezume else "інший переклад")
    return {"itemid": r["itemid"], "data": (r.get("kpdate") or "")[:10], "vyd": "резюме" if rezume else "повний переклад",
            "perekladach": perekladach or "не зазначено", "status": status,
            "nazva": nm, "url": f"https://hudoc.echr.coe.int/ukr?i={r['itemid']}"}


def nazva_ukr(itemid):
    """Українська назва справи з тексту перекладу. Основа — заголовок «СПРАВА «…»» у шапці; його звичайне написання
    береться з тексту («У справі «…»»), бо на початку перекладу можуть цитуватися інші справи (ключові слова, анотація)."""
    p = tekst(itemid)
    sh = [y["tekst"] for y in p if y["rozdil"] == "Шапка"]
    zaholovok = ""
    for i, x in enumerate(sh):
        if x.upper().startswith("СПРАВА «"):
            z, j = x, i + 1
            while "ПРОТИ" not in z.upper() and j < len(sh):
                z += " " + sh[j]; j += 1
            zaholovok = re.sub(r"\s*\(CASE OF.*$", "", z[len("СПРАВА "):]).strip().strip("«» ")
            break
    vsi = " ".join(y["tekst"] for y in p)
    if zaholovok:
        for m in re.finditer(r"«([^«»]{3,200}?)»", vsi):
            if m.group(1).upper() == zaholovok.upper() and m.group(1) != m.group(1).upper():
                return m.group(1)
        sl = zaholovok.lower().split()
        mali = {"та", "і", "й", "проти", "інші", "інших", "на", "у", "в"}
        return " ".join(w if w in mali else w[:1].upper() + w[1:] for w in sl)
    m = re.search(r"[Уу] справі «(.+? проти [^»\s]+(?: [^»\s]+)?)»", " ".join(sh))
    return m.group(1) if m else ""


def ukr_pereklady(appno=None, ecli=None):
    db = onovyty_indeks(tykho=True)
    if db:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True); con.row_factory = sqlite3.Row
        if ecli:
            rows = [dict(r) for r in con.execute("SELECT * FROM echr WHERE languageisocode='UKR' AND ecli=?", (ecli,))]
        else:
            rows = [dict(r) for r in con.execute("SELECT * FROM echr WHERE languageisocode='UKR' AND appno LIKE ?", (f"%{appno}%",))]
        con.close()
    else:
        rows = []
    if not rows:  # індексу немає або переклад доданий після збирання
        umova = f'ecli:"{ecli}"' if ecli else f'appno:"{appno}"'
        rows, _ = rezultaty(f"contentsitename:ECHR AND languageisocode:UKR AND {umova}",
                            "itemid,docname,doctype,appno,ecli,kpdate,createddate")
    if appno and not ecli:
        rows = [r for r in rows if appno in tokeny(r.get("appno"))]
    poriadok = {"переклад Мін'юсту / Офісу Уповноваженого": 0, "інший переклад": 1, "резюме": 2}
    return sorted((klasyfikuvaty_pereklad(r) for r in rows), key=lambda x: poriadok[x["status"]])


def dodaty_nazvy(rez):
    for x in rez:
        x["nazva_ukr"] = nazva_ukr(x["itemid"]) if x["vyd"] != "резюме" else ""
    return rez


def metadani_dok(itemid):
    db = onovyty_indeks(tykho=True)
    if db:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True); con.row_factory = sqlite3.Row
        r = con.execute("SELECT * FROM echr WHERE itemid=?", (itemid,)).fetchone(); con.close()
        if r:
            return dict(r)
    r, _ = rezultaty(f'contentsitename:ECHR AND itemid:"{itemid}"', POLIA_ECHR, limit=1)
    return r[0] if r else None


def cmd_pereklad(a):
    x = a.sprava
    if re.match(r"^00\d-", x):
        m = metadani_dok(x)
        if not m: raise SystemExit("Документ не знайдено")
        rez = ukr_pereklady(ecli=m["ecli"]) if m.get("ecli") else ukr_pereklady(appno=(m.get("appno") or "").split(";")[0])
    else:
        rez = ukr_pereklady(appno=norm_zaiava(x))
    if not a.bez_nazv:
        rez = dodaty_nazvy(rez)
    zapysaty(rez, a.vyvid, "Переклади")


def cmd_punkt(a):
    nomery = diapazon(a.punkty)
    chastyna = "dumka" if a.dumka else "osnovna"
    p = tekst(a.itemid)
    ukr = {}
    if a.pereklad:
        m = metadani_dok(a.itemid)
        if m:
            pp = ukr_pereklady(ecli=m["ecli"]) if m.get("ecli") else ukr_pereklady(appno=(m.get("appno") or "").split(";")[0])
            pp = [x for x in pp if x["status"] != "резюме" and x["itemid"] != a.itemid]
            if pp:
                u = pp[0]
                ukr = {y["n"]: y for y in tekst(u["itemid"]) if y["n"] and y["chastyna"] == chastyna}
                nu = nazva_ukr(u["itemid"])
                print(f"# Переклад: {u['itemid']} — {u['status']} ({u['perekladach']})" + (f"; назва: «{nu}»" if nu else ""))
            else:
                print("# Повного українського перекладу в HUDOC немає — у документі власний переклад (без позначок); "
                      "англійський оригінал цитованого пункту — у звіт.")
    znaideno = False
    nayavni = {y["n"] for y in p if y["n"] and y["chastyna"] == chastyna}
    vidsutni = sorted(n for n in nomery if n not in nayavni and 0 < n < max(nayavni or {0}))
    # номер пункту пропущено в джерелі (зазвичай його текст злито з попереднім пунктом) — показати § N−1
    pokazaty = set(nomery) | {n - 1 for n in vidsutni if n - 1 in nayavni}
    for y in p:
        if y["n"] in pokazaty and y["chastyna"] == chastyna:
            znaideno = True
            if y["n"] not in nomery:
                print(f"\n# § {y['n'] + 1} у тексті немає окремим пунктом (номер пропущено в джерелі) — "
                      f"найімовірніше, його текст у кінці § {y['n']}; перевірте за оригіналом.")
            print(f"\n§ {y['n']}  [{y['rozdil']}]\n{y['tekst']}")
            if y["n"] in ukr:
                print(f"--- укр. § {y['n']}:\n{ukr[y['n']]['tekst']}")
            elif ukr and y["n"] - 1 in ukr:
                print(f"--- укр. § {y['n']}: окремого пункту в перекладі немає (номер пропущено) — найімовірніше, "
                      f"його текст у кінці § {y['n'] - 1} перекладу:\n{ukr[y['n'] - 1]['tekst']}")
    for n in vidsutni:
        if n - 1 not in nayavni:
            print(f"\n# § {n} у тексті немає (номер пропущено в джерелі; див. struktura).")
    if not znaideno:
        print(f"Пунктів {a.punkty} у {'окремих думках' if a.dumka else 'основному тексті'} не знайдено (див. struktura).")
    print(f"\nДжерело: https://hudoc.echr.coe.int/eng?i={a.itemid}")


def cmd_grep(a):
    ids = itemids_z(a)
    rx = re.compile(a.vyraz, re.I)
    rr = re.compile(a.rozdil, re.I) if a.rozdil else None
    zn, dok = [], 0
    for i, x in enumerate(ids, 1):
        p = tekst(x); bulo = False
        for y in p:
            if rr and not rr.search(y["rozdil"]):
                continue
            if not a.dumky and y["chastyna"] == "dumka":
                continue
            m = rx.search(y["tekst"])
            if m:
                s = max(0, m.start() - a.kontekst); e = min(len(y["tekst"]), m.end() + a.kontekst)
                zn.append({"itemid": x, "punkt": y["n"] or "", "chastyna": y["chastyna"], "rozdil": y["rozdil"],
                           "fragment": ("…" if s else "") + y["tekst"][s:e].replace("\n", " ") + ("…" if e < len(y["tekst"]) else "")})
                bulo = True
        dok += bulo
        if i % 25 == 0:
            log(f"  {i}/{len(ids)}")
    log(f"Збігів {len(zn)} у {dok} з {len(ids)} документів; запитів {LICHYLNYK['zapyty']}")
    zapysaty(zn, a.vyvid, "Збіги")


# ---------- звіт ----------
def cmd_report(a):
    sl = slovnyky()
    ids = itemids_z(a)
    if not ids:
        raise SystemExit("Немає документів: --z-file реєстр.tsv або itemid")
    rows = []
    for x in ids:
        m = metadani_dok(x)
        rows.append(riadok(m, sl) if m else {"itemid": x, "url": f"https://hudoc.echr.coe.int/eng?i={x}"})
    kl = list(rows[0].keys())
    rows = [{k: r.get(k, "") for k in kl} for r in rows]
    if a.xlsx:
        zapysaty(rows, a.xlsx, "Реєстр ЄСПЛ")
    if a.pdf:
        if len(ids) > 100 and not a.force:
            raise SystemExit(f"PDF на {len(ids)} документів буде дуже великим; додайте --force або звузьте вибірку.")
        try:
            from pypdf import PdfWriter, PdfReader
        except ImportError:
            raise SystemExit("Для PDF потрібен pypdf: python3 -m pip install -q --break-system-packages pypdf (окремою командою)")
        tp = os.path.join(KESH, "pdf"); os.makedirs(tp, exist_ok=True)
        w, bez = PdfWriter(), []
        for r in rows:
            f = os.path.join(tp, f"{r['itemid']}.pdf")
            if not os.path.exists(f) or os.path.getsize(f) < 200:
                dani = zapyt(f"{ECHR}/app/conversion/docx/pdf?library=ECHR&id={r['itemid']}&filename={r['itemid']}.pdf", bajty=True)
                if not dani or not dani.startswith(b"%PDF"):
                    bez.append(r["itemid"]); continue
                open(f, "wb").write(dani)
            try:
                rd = PdfReader(f)
            except Exception:
                bez.append(r["itemid"]); continue
            pochatok = len(w.pages)
            for pg in rd.pages:
                w.add_page(pg)
            w.add_outline_item(f"{r.get('data','')} {r.get('nazva','')}"[:150], pochatok)
        w.add_metadata({"/Author": "В'ячеслав Плескач", "/Title": "Практика ЄСПЛ (HUDOC)"})
        teka_dlia(a.pdf)
        with open(a.pdf, "wb") as fo:
            w.write(fo)
        log(f"PDF: {len(rows) - len(bez)} документів, {len(w.pages)} сторінок → {a.pdf}"
            + (f"; HUDOC не віддав PDF: {', '.join(bez)}" if bez else ""))


# ---------- виконання ----------
def cmd_vykonannia(a):
    a.zaiava = norm_zaiava(a.zaiava)
    sl = slovnyky()
    ex = sl["exec"]
    db = onovyty_indeks(tykho=True)
    if db:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True); con.row_factory = sqlite3.Row
        rows = [dict(r) for r in con.execute(
            "SELECT * FROM exec WHERE execappno LIKE ? AND execlanguage='ENG' ORDER BY execpublisheddate DESC", (f"%{a.zaiava}%",))]
        con.close()
        dzh = f"індекс від {(indeks_meta() or {}).get('zibrano','?')[:10]}"
    else:
        rows, _ = rezultaty(f'contentsitename:EXEC AND execappno:"{a.zaiava}" AND execlanguage:ENG',
                            POLIA_EXEC, sort="execpublisheddate Descending", baza=EXEC)
        dzh = "HUDOC-EXEC напряму"
    rows = [r for r in rows if a.zaiava in tokeny(r.get("execappno"))]
    kartky = [r for r in rows if r.get("execdocumenttype") == "CEC"]
    def nz(sl_, k): return ex.get(sl_, {}).get(k or "", {}).get("nazva", k or "")
    for r in kartky:
        print(f"Картка справи: {r.get('exectitle')} ({r.get('execappno')})\n"
              f"  нагляд: {nz('Supervision', r.get('execsupervision'))}; тип: {nz('Type', r.get('exectype'))}; "
              f"класифікація: {nz('Class Indicator', r.get('execclassindicator'))}; закрито: {r.get('execisclosed')}\n"
              f"  теми: {'; '.join(nz('ThemeDomain', t.strip()) for t in (r.get('execthemedomain') or '').split(';') if t.strip())}\n"
              f"  рішення: {r.get('execjudgmentdateastext')}; остаточне: {r.get('execfinaljudgmentdateastext')}; "
              f"фінальна резолюція: {r.get('execfinalresolutiondateastext') or '—'}")
    inshi = [r for r in rows if r.get("execdocumenttype") != "CEC"][:a.ostanni]
    if inshi:
        print("Останні документи:")
        for r in inshi:
            print(f"  {r.get('execpublisheddateastext')}  {nz('Document Type', r.get('execdocumenttype'))}: {r.get('exectitle')}")
    if not rows:
        print("У HUDOC-EXEC нічого не знайдено.")
    log(f"Джерело: {dzh}")


def cmd_slovnyky(a):
    sl = slovnyky(onovyty=a.onovyty)
    if a.tezaurus:
        kw = sl["echr"]["ECHR Keywords"]
        for k, v in sorted(kw.items(), key=lambda x: x[1]["nazva"]):
            if a.tezaurus == "*" or a.tezaurus.lower() in v["nazva"].lower():
                print(f"{k}\t{v['nazva']}")
    else:
        for baza, d in sl.items():
            print(baza, {k: len(v) for k, v in d.items()})


# ---------- картки позицій ----------
def pozytsii_dani(onovyty=False):
    """Картки: локальний файл репозиторію (якщо скрипт запущено з клону espl-hudoc) або кеш копії з GitHub (оновлення раз на добу)."""
    lok = os.environ.get("HUDOC_POZYTSII") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "pozytsii", "pozytsii.csv")
    if os.path.exists(lok):
        f = lok
    else:
        f = os.path.join(KESH, "pozytsii.csv")
        if onovyty or not os.path.exists(f) or time.time() - os.path.getmtime(f) > 86400:
            try:
                os.makedirs(KESH, exist_ok=True)
                zavantazhyty(POZYTSII_URL, f)
            except Exception as e:
                if not os.path.exists(f):
                    raise SystemExit(f"Картки позицій недоступні: {e}")
                log(f"Картки не оновлено ({e}); працюю з кешем від {time.strftime('%d.%m.%Y', time.localtime(os.path.getmtime(f)))}")
    with open(f, encoding="utf-8") as fi:
        return list(csv.DictReader(fi))


def cmd_pozytsii(a):
    kartky = pozytsii_dani(a.onovyty)
    slova = [x.lower() for x in a.slova]
    rez = []
    for k in kartky:
        if a.id and k["id"] not in sp(a.id):
            continue
        if a.tema and a.tema.lower() not in (k["tema"] + " " + k["pidtema"]).lower():
            continue
        if a.stattia and not any(t == a.stattia or t.startswith(a.stattia + "-") for t in sp(k["stattia"].replace(";", ","))):
            continue
        tekst_ = " ".join(k[p] for p in ("tema", "pidtema", "teza", "sprava_ukr", "sprava_en", "tsytata_en", "tsytata_ukr")).lower()
        if all(s_ in tekst_ for s_ in slova):
            rez.append(k)
    if a.vyvid:
        zapysaty(rez, a.vyvid, "Позиції"); return
    for k in rez:
        nazva = f"«{k['sprava_ukr']}»" if k["sprava_ukr"] else k["sprava_en"]
        print(f"[{k['id']}] {k['tema']} — {k['pidtema']} (ст. {k['stattia']})\n  {nazva}, заява № {k['zaiava']}, {k['data']}, "
              f"пп. {k['punkty']}{' — ' + k['status_kartky'] if k.get('status_kartky') else ''}\n  {k['teza']}")
        if a.povno:
            print(f"  --- англ.:\n{k['tsytata_en']}")
            if k["tsytata_ukr"]:
                print(f"  --- укр. ({k['pereklad_status']}):\n{k['tsytata_ukr']}")
        print()
    log(f"Карток: {len(rez)} з {len(kartky)}")


# ---------- збирання індексу (GitHub Actions) ----------
def zibraty_indeks(teka, limit=None):
    import datetime as dt
    os.makedirs(teka, exist_ok=True)
    db = os.path.join(teka, "hudoc.sqlite")
    if os.path.exists(db):
        os.remove(db)
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE echr (%s, PRIMARY KEY(itemid))" % ", ".join(f"{p} TEXT" for p in POLIA_ECHR))
    con.execute("CREATE TABLE exec (%s, PRIMARY KEY(execidentifier))" % ", ".join(f"{p} TEXT" for p in POLIA_EXEC))
    pochatok = dt.datetime.now(dt.timezone.utc)
    zvit = {}
    for baza, tabl, polia, zq in ((ECHR, "echr", POLIA_ECHR, "contentsitename:ECHR"),
                                  (EXEC, "exec", POLIA_EXEC, "contentsitename:EXEC")):
        vsogo = lichba(zq, baza)
        chastyny = chastyny_za_datamy(zq, baza) if vsogo > MEZHA else [(zq, vsogo)]
        if limit:
            chastyny = chastyny[-limit:]
        n = 0
        for i, (zz, k) in enumerate(chastyny, 1):
            rows = _storinky(zz, ",".join(polia), ID_POLE[baza] + " Ascending", None, baza)
            con.executemany(f"INSERT OR REPLACE INTO {tabl} VALUES ({','.join('?' * len(polia))})",
                            [[r.get(p) for p in polia] for r in rows])
            n += len(rows)
            if i % 10 == 0 or i == len(chastyny):
                log(f"{tabl}: частина {i}/{len(chastyny)}, записів {n}")
        con.commit()
        unik = con.execute(f"SELECT COUNT(*) FROM {tabl}").fetchone()[0]
        zvit[tabl] = {"hudoc": vsogo, "v_indeksi": unik, "chastyn": len(chastyny)}
    for s in ("CREATE INDEX i_doctype ON echr(doctype)", "CREATE INDEX i_kpdate ON echr(kpdate)",
              "CREATE INDEX i_ecli ON echr(ecli)", "CREATE INDEX i_lang ON echr(languageisocode)",
              "CREATE INDEX i_execappno ON exec(execappno)"):
        con.execute(s)
    mx = con.execute("SELECT MAX(createddate) FROM echr").fetchone()[0]
    con.commit(); con.execute("VACUUM"); con.close()
    sl = zibraty_slovnyky()
    json.dump(sl, open(os.path.join(teka, "slovnyky.json"), "w", encoding="utf-8"), ensure_ascii=False)
    gz = db + ".gz"
    with open(db, "rb") as fi, gzip.open(gz, "wb", compresslevel=9) as fo:
        shutil.copyfileobj(fi, fo, 1 << 20)
    meta = {"zibrano": pochatok.strftime("%Y-%m-%dT%H:%M:%SZ"), "versiia_skrypta": VERSIA,
            "echr": zvit["echr"]["v_indeksi"], "exec": zvit["exec"]["v_indeksi"], "povnota": zvit,
            "max_createddate": mx, "rozmir_gz": os.path.getsize(gz),
            "sha256_gz": hashlib.sha256(open(gz, "rb").read()).hexdigest(), "zapytiv": LICHYLNYK["zapyty"],
            "avtor": "В'ячеслав Плескач"}
    json.dump(meta, open(os.path.join(teka, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.remove(db)
    log(json.dumps(meta, ensure_ascii=False, indent=1))
    for t, z in zvit.items():
        if z["v_indeksi"] < z["hudoc"] * 0.999:
            raise SystemExit(f"Неповний індекс {t}: {z['v_indeksi']} з {z['hudoc']}")


def cmd_indeks(a):
    if a.zibraty:
        zibraty_indeks(a.zibraty, a.limit_chastyn)
    elif a.onovyty:
        f = onovyty_indeks(prymusovo=True)
        print(f"Індекс: {f}" if f else "Індекс недоступний.")
    else:
        m = indeks_meta()
        if not m:
            print("Локального індексу немає (завантажиться сам під час першої вибірки або: indeks --onovyty).")
        else:
            print(json.dumps(m, ensure_ascii=False, indent=1))
            v = vik_indeksu(m)
            if v is not None:
                print(f"Вік індексу: {v} дн." + (" — застарілий!" if v > STARYI_INDEKS else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--versiia", action="version", version=VERSIA)
    sp_ = ap.add_subparsers(dest="cmd", required=True)

    def filtr_arg(p, fraza=False):
        if fraza:
            p.add_argument("tekst", nargs="+", help="фраза(и) в повному тексті; кілька — через AND")
        else:
            p.add_argument("--tekst", action="append", help="фраза в повному тексті (можна кілька)")
        p.add_argument("--derzhava", help="UKR, RUS… (через кому)")
        p.add_argument("--typ", default="rishennia,ukhvaly", help="rishennia,ukhvaly,komunikovani,rezume,rezoliutsii,konsultatyvni,pereklady,vsi")
        p.add_argument("--mova", default="eng", help="eng|fre|ukr — мовна версія для --typ")
        p.add_argument("--sklad", help="vp,palata,komitet")
        p.add_argument("--vazhlyvist", help="key,1,2,3")
        p.add_argument("--stattia"); p.add_argument("--porushennia"); p.add_argument("--neporushennia")
        p.add_argument("--zaiava"); p.add_argument("--ecli")
        p.add_argument("--vid", help="РРРР-ММ-ДД"); p.add_argument("--do", help="РРРР-ММ-ДД")
        p.add_argument("--okrema-dumka", action="store_true")
        p.add_argument("--tezaurus", help="код або слово з тезауруса ECHR Keywords")
        p.add_argument("--zapyt", help="сирий фрагмент запиту HUDOC (повнотекстовий)")
        p.add_argument("--limit", type=int)
        p.add_argument("--kolonky", help="перелік колонок через кому")
        p.add_argument("--vyvid", help="файл .tsv або .xlsx")
        p.add_argument("--dzherelo", default="auto", choices=["auto", "indeks", "api"],
                       help="auto: індекс (якщо немає повнотекстових умов) + свіжі документи з HUDOC")

    p = sp_.add_parser("meta"); filtr_arg(p); p.set_defaults(f=cmd_meta)
    p = sp_.add_parser("poshuk"); filtr_arg(p, fraza=True); p.set_defaults(f=cmd_meta)
    p = sp_.add_parser("lichylnyky"); filtr_arg(p); p.add_argument("--pole", default="doctype"); p.set_defaults(f=cmd_lichylnyky)
    p = sp_.add_parser("texts"); p.add_argument("itemid", nargs="*"); p.add_argument("--z-file"); p.set_defaults(f=cmd_texts)
    p = sp_.add_parser("punkt"); p.add_argument("itemid"); p.add_argument("punkty")
    p.add_argument("--pereklad", action="store_true"); p.add_argument("--dumka", action="store_true", help="пункти окремих думок")
    p.set_defaults(f=cmd_punkt)
    p = sp_.add_parser("grep"); p.add_argument("vyraz"); p.add_argument("itemid", nargs="*"); p.add_argument("--z-file")
    p.add_argument("--rozdil", help="регулярний вираз для назви розділу (напр. 'LAW|ПРАВО')")
    p.add_argument("--dumky", action="store_true", help="шукати й в окремих думках")
    p.add_argument("--kontekst", type=int, default=200); p.add_argument("--vyvid"); p.set_defaults(f=cmd_grep)
    p = sp_.add_parser("struktura"); p.add_argument("itemid", nargs="+"); p.set_defaults(f=cmd_struktura)
    p = sp_.add_parser("predmet"); p.add_argument("itemid", nargs="*"); p.add_argument("--z-file")
    p.add_argument("--dovzhyna", type=int, default=700, help="скільки знаків предмета виводити")
    p.add_argument("--vyvid"); p.set_defaults(f=cmd_predmet)
    p = sp_.add_parser("report"); p.add_argument("itemid", nargs="*"); p.add_argument("--z-file")
    p.add_argument("--xlsx"); p.add_argument("--pdf"); p.add_argument("--force", action="store_true"); p.set_defaults(f=cmd_report)
    p = sp_.add_parser("pereklad"); p.add_argument("sprava", help="номер заяви або itemid"); p.add_argument("--vyvid")
    p.add_argument("--bez-nazv", action="store_true", help="не завантажувати тексти перекладів по українську назву"); p.set_defaults(f=cmd_pereklad)
    p = sp_.add_parser("vykonannia"); p.add_argument("zaiava"); p.add_argument("--ostanni", type=int, default=8); p.set_defaults(f=cmd_vykonannia)
    p = sp_.add_parser("slovnyky"); p.add_argument("--onovyty", action="store_true"); p.add_argument("--tezaurus", help="пошук слова в тезаурусі; * — увесь"); p.set_defaults(f=cmd_slovnyky)
    p = sp_.add_parser("pozytsii"); p.add_argument("slova", nargs="*", help="слова (усі мають бути в картці)")
    p.add_argument("--tema"); p.add_argument("--stattia"); p.add_argument("--id"); p.add_argument("--povno", action="store_true")
    p.add_argument("--onovyty", action="store_true"); p.add_argument("--vyvid"); p.set_defaults(f=cmd_pozytsii)
    p = sp_.add_parser("indeks"); g = p.add_mutually_exclusive_group()
    g.add_argument("--stan", action="store_true"); g.add_argument("--onovyty", action="store_true")
    g.add_argument("--zibraty", metavar="ТЕКА", help="зібрати індекс (для GitHub Actions)")
    p.add_argument("--limit-chastyn", type=int, help="лише для перевірки: зібрати N останніх частин")
    p.set_defaults(f=cmd_indeks)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
