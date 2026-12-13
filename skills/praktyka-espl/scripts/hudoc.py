#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""hudoc.py — практика ЄСПЛ з HUDOC і HUDOC-EXEC для проєкту СДІ.

Автор: В'ячеслав Плескач. Лише стандартна бібліотека Python (openpyxl — за наявності, для .xlsx).

Команди:
  meta        вибірка метаданих за фільтрами (і, за потреби, фразою в тексті)
  poshuk      те саме, але фраза обов'язкова: poshuk "reasonable time" --derzhava UKR
  lichylnyky  лічильники за полем (refiners): lichylnyky --pole doctype --derzhava UKR
  texts       завантажити й розібрати тексти (кеш): texts 001-115871 або --z-file reestr.tsv
  punkt       дослівні пункти: punkt 001-115871 103-104 [--pereklad]
  grep        регулярний вираз у текстах вибірки: grep "search warrant" --z-file r.tsv [--rozdil LAW]
  pereklad    українські переклади справи: pereklad 21722/11
  vykonannia  стан виконання (HUDOC-EXEC): vykonannia 21722/11
  slovnyky    завантажити словники HUDOC (тезаурус, органи, типи) у кеш

Ввічливість: власний User-Agent, не більше 2 запитів на секунду, повтор на 429/5xx, кеш ~/.cache/hudoc.
"""
import argparse, csv, html, html.parser, io, json, os, re, sys, time
import urllib.error, urllib.parse, urllib.request

VERSIA = "0.2.0"
UA = f"sdi-tools-hudoc/{VERSIA} (+https://github.com/viacheslavpleskach-cpu/espl-hudoc)"
ECHR = "https://hudoc.echr.coe.int"
EXEC = "https://hudoc.exec.coe.int"
KESH = os.path.expanduser(os.environ.get("HUDOC_CACHE", "~/.cache/hudoc"))
INTERVAL = 0.5
_ostannii = [0.0]
LICHYLNYK = {"zapyty": 0}

POLIA = ("itemid,docname,doctype,doctypebranch,appno,extractedappno,conclusion,article,violation,"
         "nonviolation,importance,originatingbody,typedescription,kpdate,judgementdate,decisiondate,"
         "documentcollectionid2,languageisocode,respondent,ecli,kpthesaurus,separateopinion,createddate,scl")

TYPY = {  # людська назва -> doctype (англійські версії, якщо не вказано --mova)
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


# ---------- мережа ----------
def zapyt(url, tekst=False, sproby=4):
    for i in range(sproby):
        pauza = INTERVAL - (time.time() - _ostannii[0])
        if pauza > 0:
            time.sleep(pauza)
        _ostannii[0] = time.time()
        LICHYLNYK["zapyty"] += 1
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=90) as r:
                dani = r.read()
            return dani.decode("utf-8", "replace") if tekst else json.loads(dani.decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < sproby - 1:
                time.sleep(2 ** (i + 1)); continue
            raise SystemExit(f"HUDOC: HTTP {e.code} для {url}")
        except (urllib.error.URLError, TimeoutError) as e:
            if i < sproby - 1:
                time.sleep(2 ** (i + 1)); continue
            raise SystemExit(f"HUDOC недоступний: {e} ({url})")


def q(s):
    return urllib.parse.quote(s, safe=":()\"=<>*-/,.")


def rezultaty(zapyt_hudoc, polia=POLIA, sort="kpdate Descending", limit=None, baza=ECHR):
    """Усі записи за запитом (порціями по 500)."""
    vse, start, vsogo = [], 0, None
    while True:
        dov = 500 if limit is None else min(500, limit - len(vse))
        if dov <= 0:
            break
        url = (f"{baza}/app/query/results?query={q(zapyt_hudoc)}&select={polia}"
               f"&sort={q(sort)}&start={start}&length={dov}")
        d = zapyt(url)
        vsogo = d.get("resultcount", 0)
        porcia = [x["columns"] for x in d.get("results", [])]
        vse += porcia
        start += len(porcia)
        if not porcia or start >= vsogo:
            break
    return vse, vsogo


# ---------- словники ----------
def slovnyky(onovyty=False):
    f = os.path.join(KESH, "slovnyky.json")
    if os.path.exists(f) and not onovyty and time.time() - os.path.getmtime(f) < 30 * 86400:
        return json.load(open(f, encoding="utf-8"))
    os.makedirs(KESH, exist_ok=True)
    rez = {}
    for nazva, baza, site in (("echr", ECHR, "_global,_globaleng,echr,echrmain,echreng"),
                              ("exec", EXEC, "_global,_globaleng,exec,execmain,execeng")):
        url = (f"{baza}/app/odata/resources?endpoint=Taxonomy&select=Title,TermParent,TermName,TermValue,ItemOrder"
               f"&filter=Site%5B{site}%5D&order=siteDesc")
        dani = zapyt(url)
        d = {}
        for x in dani:
            d.setdefault(x["Title"], {})[x["TermValue"]] = {"nazva": x["TermName"], "batko": x["TermParent"]}
        rez[nazva] = d
    json.dump(rez, open(f, "w", encoding="utf-8"), ensure_ascii=False)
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


# ---------- побудова запиту ----------
def chastyny_zapytu(a, sl):
    ch = ["contentsitename:ECHR"]
    mova = (a.mova or "eng").lower()
    if a.typ and a.typ != "vsi":
        d = []
        for t in a.typ.split(","):
            t = t.strip()
            if t == "pereklady":
                d.append("languageisocode:UKR"); continue
            if t not in TYPY:
                raise SystemExit(f"Невідомий --typ {t}; можливі: {', '.join(TYPY)}, pereklady, vsi")
            if mova in TYPY[t]:
                d.append(f"doctype:{TYPY[t][mova]}")
        if d:
            ch.append("(" + " OR ".join(d) + ")")
    if a.derzhava:
        ch.append("(" + " OR ".join(f"respondent:{x.strip().upper()}" for x in a.derzhava.split(",")) + ")")
    if a.sklad:
        kod = [k for s in a.sklad.lower().split(",") for k in SKLAD.get(s.strip(), [])]
        ch.append("(" + " OR ".join(f"documentcollectionid2:{k}" for k in kod) + ")")
    if a.vazhlyvist:
        ch.append("(" + " OR ".join(f"importance:{VAZHL[v.strip().lower()]}" for v in a.vazhlyvist.split(",")) + ")")
    if a.stattia:
        ch.append("(" + " OR ".join(f"article:{x.strip()}" for x in a.stattia.split(",")) + ")")
    if a.porushennia:
        ch.append("(" + " OR ".join(f'violation:"{x.strip()}"' for x in a.porushennia.split(",")) + ")")
    if a.neporushennia:
        ch.append("(" + " OR ".join(f'nonviolation:"{x.strip()}"' for x in a.neporushennia.split(",")) + ")")
    if a.zaiava:
        ch.append(f'appno:"{a.zaiava}"')
    if a.ecli:
        ch.append(f'ecli:"{a.ecli}"')
    if a.vid:
        ch.append(f'kpdate>="{a.vid}T00:00:00.0Z"')
    if a.do:
        ch.append(f'kpdate<="{a.do}T23:59:59.0Z"')
    if a.okrema_dumka:
        ch.append("separateopinion:TRUE")
    if a.tezaurus:
        kody = []
        for s in a.tezaurus.split(","):
            kody += tezaurus_kody(s.strip(), sl)
        if not kody:
            raise SystemExit(f"Тезаурус: не знайдено «{a.tezaurus}». Список: slovnyky --tezaurus")
        ch.append("(" + " OR ".join(f"kpthesaurus:{k}" for k in kody[:60]) + ")")
    for t in (a.tekst or []):
        t = t.strip()
        ch.append(t if (t.startswith("(") or " OR " in t or " AND " in t) else f'"{t}"')
    if a.zapyt:
        ch.append(f"({a.zapyt})")
    return ch


def tochnyi_filtr(r, a):
    """Сервер HUDOC шукає за полями неточно — перевіряємо на своєму боці."""
    if a.derzhava:
        if not set(x.strip().upper() for x in a.derzhava.split(",")) & set((r.get("respondent") or "").split(";")):
            return False
    if a.porushennia:
        v = set((r.get("violation") or "").split(";"))
        if not any(x.strip() in v or any(y.startswith(x.strip() + "-") for y in v) for x in a.porushennia.split(",")):
            return False
    if a.zaiava and a.zaiava not in (r.get("appno") or "").split(";"):
        return False
    return True


def sklad_lyudskyi(r):
    c = set((r.get("documentcollectionid2") or "").split(";"))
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


def zapysaty(riadky, shliakh, arkush="HUDOC"):
    if not riadky:
        print("Нічого не знайдено."); return
    kolonky = list(riadky[0].keys())
    if shliakh and shliakh.endswith(".xlsx"):
        try:
            import openpyxl
            from openpyxl.styles import Font, Alignment
        except ImportError:
            shliakh = shliakh[:-5] + ".tsv"
            print("openpyxl немає — зберігаю TSV:", shliakh, file=sys.stderr)
        else:
            wb = openpyxl.Workbook(); ws = wb.active; ws.title = arkush[:31]
            ws.append(kolonky)
            for c in ws[1]: c.font = Font(bold=True)
            for r in riadky: ws.append([r[k] for k in kolonky])
            for k, w in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", [13, 11, 55] + [14] * 23):
                ws.column_dimensions[k].width = w
            ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
            wb.properties.creator = "В'ячеслав Плескач"
            wb.save(shliakh); print(f"Збережено {len(riadky)} рядків: {shliakh}", file=sys.stderr); return
    out = open(shliakh, "w", encoding="utf-8", newline="") if shliakh else sys.stdout
    w = csv.DictWriter(out, kolonky, delimiter="\t", extrasaction="ignore")
    w.writeheader(); w.writerows(riadky)
    if shliakh:
        out.close(); print(f"Збережено {len(riadky)} рядків: {shliakh}", file=sys.stderr)


def cmd_meta(a):
    sl = slovnyky()
    ch = chastyny_zapytu(a, sl)
    zq = " AND ".join(ch)
    rows, vsogo = rezultaty(zq, limit=a.limit)
    tochni = [r for r in rows if tochnyi_filtr(r, a)]
    print(f"Запит: {zq}\nHUDOC: {vsogo}; отримано {len(rows)}; після точного фільтра {len(tochni)}; "
          f"запитів {LICHYLNYK['zapyty']}", file=sys.stderr)
    riadky = [riadok(r, sl) for r in tochni]
    if a.kolonky:
        kk = a.kolonky.split(",")
        riadky = [{k: r[k] for k in kk} for r in riadky]
    zapysaty(riadky, a.vyvid)


def cmd_lichylnyky(a):
    sl = slovnyky()
    zq = " AND ".join(chastyny_zapytu(a, sl))
    d = zapyt(f"{ECHR}/app/query/refiners?query={q(zq)}&refiners={a.pole}(filter=1000)")
    for x in d:
        print(f"{x['refinementname']}\t{x['refinementcount']}")


# ---------- тексти ----------
ZAGOLOVKY = re.compile(
    r"^(?:[IVXL]+\.\s*)?(INTRODUCTION|PROCEDURE|THE FACTS|THE CIRCUMSTANCES OF THE CASE|RELEVANT .*|THE LAW|"
    r"FOR THESE REASONS.*|APPLICATION OF ARTICLE 41.*|.*OPINION OF JUDGE.*|APPENDIX.*|ALLEGED VIOLATION.*|"
    r"SUBJECT[- ]MATTER OF THE CASE|THE COURT.S ASSESSMENT|OTHER ALLEGED VIOLATIONS.*|REMAINING COMPLAINTS.*|"
    r"JOINDER OF THE APPLICATIONS|ВСТУП|ПРОЦЕДУРА|ФАКТИ|ОБСТАВИНИ СПРАВИ|ВІДПОВІДН.*|ПРАВО|ЗА ЦИХ ПІДСТАВ.*|"
    r"ЗАСТОСУВАННЯ СТАТТІ 41.*|.*ДУМКА СУДД.*|ДОДАТОК.*|СТВЕРДЖУВАН.*ПОРУШЕННЯ.*|ПРЕДМЕТ СПРАВИ|ОЦІНКА СУДУ|"
    r"ОБ.ЄДНАННЯ ЗАЯВ|ІНШІ СТВЕРДЖУВАН.*)$", re.I)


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
            t = re.sub(r"\s+", " ", "".join(self.buf)).strip(); self.buf = []
            if t: self.abz.append(("abz", t))

    def _dodaty(self, d):
        if self.styl: return
        if self.v_tr and self.komirka is not None: self.komirka.append(d)
        elif not self.v_tr: self.buf.append(d)

    def handle_data(self, d): self._dodaty(d)


def rozibraty(html_tekst):
    p = _Rozbir(); p.feed(html_tekst); p.close()
    punkty, shliakh, potochnyi = [], [(0, "Шапка")], None

    def nazva():
        return " > ".join(t for _, t in shliakh)

    def zagolovok(riven, t):
        nonlocal shliakh
        shliakh = [x for x in shliakh if x[0] < riven] + [(riven, t)]

    for vyd, t in p.abz:
        m = re.match(r"^(\d{1,4})\.\s+(.+)", t)
        korotkyi = (len(t) < 160 and not re.search(r"[.;:,”\"»)…]$", t)
                    and re.match(r"^[(A-ZА-ЯІЇЄҐ]", t) is not None)
        if vyd == "abz" and not m and korotkyi and (ZAGOLOVKY.match(t) or (t.upper() == t and re.search(r"[A-ZА-ЯІЇЄ]{4}", t))):
            zagolovok(0, t); potochnyi = None; continue
        if vyd == "abz" and not m and korotkyi and re.match(r"^([A-H]\.|\([a-z]\)|\((?:i|ii|iii|iv|v|vi|vii|viii|ix|x)\)|\d\.)\s", t):
            riven = 1 if re.match(r"^[A-H]\.", t) else (2 if re.match(r"^\d\.", t) else
                                                         (4 if re.match(r"^\((?:i|ii|iii|iv|v|vi|vii|viii|ix|x)\)", t) else 3))
            zagolovok(riven, t); potochnyi = None; continue
        if vyd == "abz" and m:
            potochnyi = {"n": int(m.group(1)), "rozdil": nazva(), "tekst": m.group(2)}
            punkty.append(potochnyi)
        elif potochnyi is not None and potochnyi["rozdil"] == nazva():
            potochnyi["tekst"] += "\n" + t          # продовження пункту (цитата, перелік, таблиця)
        else:
            punkty.append({"n": None, "rozdil": nazva(), "tekst": t})
    return punkty


def tekst(itemid, baza="ECHR"):
    d = os.path.join(KESH, "teksty"); os.makedirs(d, exist_ok=True)
    fj = os.path.join(d, f"{itemid}.json")
    if os.path.exists(fj):
        return json.load(open(fj, encoding="utf-8"))
    h = zapyt(f"{ECHR}/app/conversion/docx/html/body?library={baza}&id={itemid}", tekst=True)
    punkty = rozibraty(h)
    if not punkty:
        print(f"УВАГА: HUDOC не віддає текст {itemid} (порожня відповідь конвертера) — перевірити вручну: "
              f"https://hudoc.echr.coe.int/eng?i={itemid}", file=sys.stderr)
    json.dump(punkty, open(fj, "w", encoding="utf-8"), ensure_ascii=False)
    return punkty


def itemids_z(a):
    ids = list(a.itemid or [])
    if getattr(a, "z_file", None):
        with open(a.z_file, encoding="utf-8") as f:
            ids += [r["itemid"] for r in csv.DictReader(f, delimiter="\t") if r.get("itemid")]
    return list(dict.fromkeys(ids))


def cmd_texts(a):
    ids = itemids_z(a)
    for i, x in enumerate(ids, 1):
        p = tekst(x)
        print(f"{i}/{len(ids)} {x}: {sum(1 for y in p if y['n'])} пунктів", file=sys.stderr)
    print(f"Тексти в кеші: {os.path.join(KESH, 'teksty')}; запитів {LICHYLNYK['zapyty']}", file=sys.stderr)


def diapazon(s):
    rez = set()
    for ch in s.split(","):
        if "-" in ch:
            x, y = ch.split("-"); rez |= set(range(int(x), int(y) + 1))
        else:
            rez.add(int(ch))
    return rez


def ukr_pereklady(appno=None, ecli=None):
    umova = f'ecli:"{ecli}"' if ecli else f'appno:"{appno}"'
    rows, _ = rezultaty(f"contentsitename:ECHR AND languageisocode:UKR AND {umova}",
                        polia="itemid,docname,doctype,appno,ecli,kpdate,createddate")
    rez = []
    for r in rows:
        if appno and appno not in (r.get("appno") or "").split(";"):
            continue
        nm = r.get("docname", "")
        m = re.search(r"\[(.*?)\]\s*(.*)$", nm)
        khvist = (m.group(2) if m else "").strip(" -")
        rezume = bool(re.search(r"summary", khvist, re.I))
        perekladach = re.sub(r"^(legal\s+)?summary\s+", "", khvist, flags=re.I)
        perekladach = re.sub(r"^by\s+(the\s+)?", "", perekladach, flags=re.I).strip()
        derzh = bool(re.search(r"Ministry of Justice of Ukraine|Agent before the European Court", khvist))
        rez.append({"itemid": r["itemid"], "data": (r.get("kpdate") or "")[:10], "vyd": "резюме" if rezume else "повний переклад",
                    "perekladach": perekladach or "не зазначено",
                    "status": "переклад Мін'юсту / Офісу Уповноваженого" if (derzh and not rezume) else
                              ("резюме" if rezume else "неофіційний переклад"),
                    "nazva": nm, "url": f"https://hudoc.echr.coe.int/ukr?i={r['itemid']}"})
    poriadok = {"переклад Мін'юсту / Офісу Уповноваженого": 0, "неофіційний переклад": 1, "резюме": 2}
    return sorted(rez, key=lambda x: poriadok[x["status"]])


def cmd_pereklad(a):
    x = a.sprava
    if re.match(r"^00\d-", x):
        r, _ = rezultaty(f'contentsitename:ECHR AND itemid:"{x}"', polia="itemid,appno,ecli", limit=1)
        if not r: raise SystemExit("Документ не знайдено")
        rez = ukr_pereklady(ecli=r[0].get("ecli")) if r[0].get("ecli") else ukr_pereklady(appno=r[0]["appno"].split(";")[0])
    else:
        rez = ukr_pereklady(appno=x)
    zapysaty(rez, a.vyvid, "Переклади")


def cmd_punkt(a):
    nomery = diapazon(a.punkty)
    p = tekst(a.itemid)
    ukr = {}
    if a.pereklad:
        meta, _ = rezultaty(f'contentsitename:ECHR AND itemid:"{a.itemid}"', polia="itemid,appno,ecli,docname", limit=1)
        if meta:
            m = meta[0]
            pp = ukr_pereklady(ecli=m["ecli"]) if m.get("ecli") else ukr_pereklady(appno=(m.get("appno") or "").split(";")[0])
            pp = [x for x in pp if x["status"] != "резюме"]
            if pp:
                ukr_id = pp[0]
                ukr = {y["n"]: y for y in tekst(ukr_id["itemid"]) if y["n"]}
                print(f"# Переклад: {ukr_id['itemid']} — {ukr_id['status']} ({ukr_id['perekladach']})")
            else:
                print("# Повного українського перекладу в HUDOC немає — потрібен власний переклад з позначкою «неофіційний переклад».")
    for y in p:
        if y["n"] in nomery:
            print(f"\n§ {y['n']}  [{y['rozdil']}]\n{y['tekst']}")
            if y["n"] in ukr:
                print(f"--- укр. § {y['n']}:\n{ukr[y['n']]['tekst']}")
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
            m = rx.search(y["tekst"])
            if m:
                s = max(0, m.start() - a.kontekst); e = min(len(y["tekst"]), m.end() + a.kontekst)
                zn.append({"itemid": x, "punkt": y["n"] or "", "rozdil": y["rozdil"],
                           "fragment": ("…" if s else "") + y["tekst"][s:e].replace("\n", " ") + ("…" if e < len(y["tekst"]) else "")})
                bulo = True
        dok += bulo
        if i % 25 == 0:
            print(f"  {i}/{len(ids)}", file=sys.stderr)
    print(f"Збігів {len(zn)} у {dok} з {len(ids)} документів; запитів {LICHYLNYK['zapyty']}", file=sys.stderr)
    zapysaty(zn, a.vyvid, "Збіги")


def cmd_vykonannia(a):
    sl = slovnyky()
    ex = sl["exec"]
    polia = ("exectitle,execdocumenttype,execappno,execstate,execlanguage,execshortdesc,execsupervision,"
             "execclassindicator,execthemedomain,execisclosed,exectype,execpublisheddateastext,execjudgmentdateastext,"
             "execfinaljudgmentdateastext,execfinalresolutiondateastext,execidentifier,execcontentstoreid,execmastergroupid,"
             "execshortstatusexecution")
    rows, _ = rezultaty(f'contentsitename:EXEC AND execappno:"{a.zaiava}" AND execlanguage:ENG',
                        polia=polia, sort="execpublisheddate Descending", baza=EXEC)
    rows = [r for r in rows if a.zaiava in (r.get("execappno") or "").split(";")]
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    def filtry(p, fraza=False):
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
        p.add_argument("--zapyt", help="сирий фрагмент запиту HUDOC")
        p.add_argument("--limit", type=int)
        p.add_argument("--kolonky", help="перелік колонок через кому")
        p.add_argument("--vyvid", help="файл .tsv або .xlsx")

    p = sp.add_parser("meta"); filtry(p); p.set_defaults(f=cmd_meta)
    p = sp.add_parser("poshuk"); filtry(p, fraza=True); p.set_defaults(f=cmd_meta)
    p = sp.add_parser("lichylnyky"); filtry(p); p.add_argument("--pole", default="doctype"); p.set_defaults(f=cmd_lichylnyky)
    p = sp.add_parser("texts"); p.add_argument("itemid", nargs="*"); p.add_argument("--z-file"); p.set_defaults(f=cmd_texts)
    p = sp.add_parser("punkt"); p.add_argument("itemid"); p.add_argument("punkty"); p.add_argument("--pereklad", action="store_true"); p.set_defaults(f=cmd_punkt)
    p = sp.add_parser("grep"); p.add_argument("vyraz"); p.add_argument("itemid", nargs="*"); p.add_argument("--z-file")
    p.add_argument("--rozdil", help="регулярний вираз для назви розділу (напр. 'LAW|ПРАВО')")
    p.add_argument("--kontekst", type=int, default=200); p.add_argument("--vyvid"); p.set_defaults(f=cmd_grep)
    p = sp.add_parser("pereklad"); p.add_argument("sprava", help="номер заяви або itemid"); p.add_argument("--vyvid"); p.set_defaults(f=cmd_pereklad)
    p = sp.add_parser("vykonannia"); p.add_argument("zaiava"); p.add_argument("--ostanni", type=int, default=8); p.set_defaults(f=cmd_vykonannia)
    p = sp.add_parser("slovnyky"); p.add_argument("--onovyty", action="store_true"); p.add_argument("--tezaurus", help="пошук слова в тезаурусі; * — увесь"); p.set_defaults(f=cmd_slovnyky)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
