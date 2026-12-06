#!/usr/bin/env python3
"""Українська дисциплінарна практика щодо суддів для вкладки «Case-law: all in one» → ua/dani.json.

Автор: В'ячеслав Плескач. Версія 1.1 (06.12.2026).

Джерела (лише загальнодоступні відомості):
  • Реєстр_рішень_ВРП.csv (цей репозиторій) — рішення Дисциплінарних палат по суті і рішення ВРП за скаргами на них;
    стовпці hcj, hcj_file — сторінка й файл акта на hcj.gov.ua (мають перевагу над переліками);
  • переліки актів ВРП 2017–2024 (data.gov.ua, набір 04ccf0ad) — повні назви й посилання на hcj.gov.ua;
  • рішення ВРП з 23.11.2023 (data.gov.ua, набір 16a4fb23) — повніші назви (для ланцюжків);
  • реєстр постанов ВП ВС (--vpvs, CSV) і, за наявності, тексти постанов з ЄДРСР (--vpvs-teksty, тека .txt від
    edrsr.py texts) — для ланцюжка «рішення ВРП → постанова ВП ВС».
Правила: лише рішення по суті щодо суддів (без прокурорів); окремі думки — при основному рішенні; суддя — лише
перша літера прізвища (ініціали лишаються), імен скаржників немає; повні ПІБ з наборів (votingTitle) не беруться.
Перед записом скрипт перевіряє, що в даних немає жодного прізвища з назв файлів реєстру і жодного «Прізвище І.Б.».

  python3 -I ua_dysc.py --vpvs <Реєстр_постанов_ВП_ВС.csv> [--vpvs-teksty <тека>] [--utochnennia ua/utochnennia.csv] --out ua/dani.json
"""
import argparse, csv, datetime as dt, glob, json, os, re, sys, types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vrp_vidkryti_dani as vod

HERE = os.path.dirname(os.path.abspath(__file__))
U, L = "А-ЯІЇЄҐ", "а-яіїєґ'’ʼ\\-"
# «Прізвище І.Б.», «Прізвище-Прізвище І. Б.», «Прізвище (Дівоче) І.Б.», «І.Б. Прізвище», «Прізвище Ім'я По-батькові»
SUR = rf"[{U}][{L}]+(?:-[{U}][{L}]+)?"
INI = rf"[{U}]\.\s?[{U}]\.?"
PATR = rf"[{U}][{L}]+(?:ович|евич|івн|ївн|овн|ич)[{L}]*"
ANY = re.compile(rf"(?<![{U}{L}])(?:(?P<s1>{SUR})\s+(?P<n1>[{U}][{L}]+)\s+(?P<p1>{PATR})"
                 rf"|(?P<s2>{SUR})\s+\((?P<m2>{SUR})\)\s+(?P<i2>{INI})"
                 rf"|(?P<s3>{SUR})\s+(?P<i3>{INI})"
                 rf"|(?P<i4>[{U}]\.\s?[{U}]\.)\s?(?P<s4>[{U}][{L}]{{2,}})(?![{L}]))")
NAME = re.compile(rf"(?<![{U}{L}])({SUR})\s+({INI})")          # для перевірки
FULL = re.compile(rf"(?<![{U}{L}])({SUR})\s+([{U}][{L}]+)\s+({PATR})")
MIS = {"січня": 1, "лютого": 2, "березня": 3, "квітня": 4, "травня": 5, "червня": 6, "липня": 7, "серпня": 8,
       "вересня": 9, "жовтня": 10, "листопада": 11, "грудня": 12}
TEMY = {"T01": "Незгода з рішенням, суддівська помилка, розсуд", "T02": "Строки, затягування, навантаження",
        "T03": "Повний текст рішення, ЄДРСР", "T04": "Етика, поведінка", "T05": "Відвід, неупередженість",
        "T06": "Права учасників, повідомлення", "T07": "Строк притягнення (давність)",
        "T08": "Мотивованість скарги, стандарт доказування", "T09": "Пропорційність стягнення",
        "T10": "Грубе порушення, істотні наслідки (п. 4)", "T11": "Запобіжні заходи, слідчий суддя",
        "T12": "Діти, сімейні спори", "T13": "Апарат суду, помічник, втрата матеріалів",
        "T14": "Мобілізація, відстрочка, виїзд"}
ORG = {"1дп": "Перша Дисциплінарна палата", "2дп": "Друга Дисциплінарна палата", "3дп": "Третя Дисциплінарна палата",
       "ВРП": "Вища рада правосуддя", "ВП ВС": "Велика Палата Верховного Суду"}
NUMRX = re.compile(r"(\d{1,5}/(?:[123]дп|0)/15-\d{2})")


def iso(ddmmyyyy):
    s = (ddmmyyyy or "").strip()
    m = re.match(r"(\d{2})\.(\d{2})\.(\d{4})", s)
    return f"{m[3]}-{m[2]}-{m[1]}" if m else ""


def nnum(s):
    return re.sub(r"\s|№", "", str(s or "")).lower()


def anon(t):
    """Прізвище → перша літера з крапкою; ініціали лишаються («Мамедової Ю.Т.» → «М. Ю.Т.»); повне ім'я → ініціали."""
    def f(m):
        if m["s1"]:
            return f"{m['s1'][0]}. {m['n1'][0]}.{m['p1'][0]}."
        if m["s2"]:
            return f"{m['s2'][0]}. ({m['m2'][0]}.) {m['i2'].replace(' ', '')}"
        if m["s3"]:
            i = m["i3"].replace(" ", "")
            return f"{m['s3'][0]}. {i if i.endswith('.') else i + '.'}"
        return f"{m['i4'].replace(' ', '')} {m['s4'][0]}."
    return ANY.sub(f, t)


def sud_iz(title):
    """Назва суду з «судді … Прізвище І.Б.» (у родовому відмінку, як у назві рішення)."""
    m = re.search(rf"\bсудд(?:і|ів)\s+(.+?)\s+[{U}]\.\s(?:\([{U}]\.\)\s)?[{U}]\.", title)
    if not m:
        return ""
    s = re.sub(r"^(?:до\s+дисциплінарної\s+відповідальності\s+)", "", m[1]).strip(" ,")
    return s if len(s) < 160 and re.search(r"суд", s, re.I) else ""


def vyd(org, title):
    t = title.lower()
    if org == "ВРП":
        if "залишення без змін" in t: return "залишено без змін"
        if "частков" in t: return "скасовано частково"
        if "скасуванн" in t: return "скасовано"
        if "змін" in t: return "змінено"
        return "інше"
    if "відмову" in t or "відмову у притягненні" in t: return "відмова у притягненні"
    if "притягнення" in t: return "притягнення"
    return "інше"


def kval(q):
    out = []
    for p in [x.strip() for x in (q or "").split(";") if x.strip()]:
        out.append(p.replace("п. ", "п. ") + " ч. 1 ст. 106")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reiestr", default=os.path.join(HERE, "Реєстр_рішень_ВРП.csv"))
    ap.add_argument("--vpvs", required=True, help="Реєстр_постанов_ВП_ВС.csv")
    ap.add_argument("--vpvs-teksty", default="", help="тека з текстами постанов (edrsr.py texts), для ланцюжків")
    ap.add_argument("--utochnennia", default="", help="CSV: id;pole;znachennia — ручні уточнення")
    ap.add_argument("--out", required=True)
    ap.add_argument("--onovyty", action="store_true", help="наново завантажити набори data.gov.ua")
    a = ap.parse_args()
    na = types.SimpleNamespace(onovyty=a.onovyty)

    reg = list(csv.DictReader(open(a.reiestr, encoding="utf-8-sig")))
    # повні назви й посилання: переліки 2017–2024 і набір рішень з 23.11.2023
    xl = {}
    for x in vod.xlsx_lists(na, single=False):
        d = x.get("date")
        d = d.strftime("%Y-%m-%d") if hasattr(d, "strftime") else str(d or "")[:10]
        xl[(nnum(x.get("number")), d)] = x
    js = {}
    for x in vod.load_json(na):
        k = (nnum(x["decisionNum"]), x["day"])
        if len(x.get("title") or "") > len((js.get(k) or {}).get("title") or ""):
            js[k] = x

    surnames = set()      # прізвища з назв файлів — для перевірки знеособлення
    for x in reg:
        m = re.match(r"\d+_\d{2}\.\d{2}\.\d{4}_(?:od_)?(.+?)(?:\.\w+)?$", x.get("title") or "")
        if m:
            for w in re.findall(rf"[{U}][{L}]{{3,}}", m[1]):
                if w not in ("Про", "Рішення", "Окрема", "Думка", "Залишення", "Скасування", "Зміна"):
                    surnames.add(w)

    rec, dumky, skip = {}, [], {"прокурори": 0, "без органу": 0}
    for x in reg:
        f = (x.get("folder") or "").lower()
        if "прокурор" in f:
            skip["прокурори"] += 1
            continue
        if "окремі думки" in f:
            dumky.append(x)
            continue
        org = x["org"] if x["org"] in ("1дп", "2дп", "3дп", "ВРП") else ""
        if not org:        # орган не зазначено — за номером рішення
            m = re.search(r"/([123]дп|0)/", x.get("number") or "")
            org = ("ВРП" if m[1] == "0" else m[1]) if m else ""
        if not org:
            skip["без органу"] += 1
            continue
        d = iso(x["date"])
        n = nnum(x["number"])
        xx, jj = xl.get((n, d)) or {}, js.get((n, d)) or {}
        titles = [x.get("about") or "", str(xx.get("title") or ""), jj.get("title") or ""]
        full = max(titles, key=len).strip()
        cut = full and not re.search(r"(відповідальності|провадження|провадження\.|\))\s*\.?$", full)
        title = anon(re.sub(r"\s+", " ", full)) + ("…" if cut else "")
        if not full:
            title = f"Рішення: {ORG[org]}, № {x['number']}"
        r = {
            "id": f"{org}:{x['number']}", "o": org, "d": d, "n": x["number"], "t": title,
            "s": sud_iz(anon(full)) if org != "ВРП" else "",
            "v": vyd(org, full), "rz": list(dict.fromkeys(re.sub(r"^ВРП:\s*", "", p.strip()) for p in (x.get("result") or "").split(";") if p.strip())),
            "kv": kval(x.get("qual_106")), "tm": (x.get("topics") or "").split(),
            # посилання на hcj.gov.ua: стовпці реєстру (hcj, hcj_file), інакше — переліки 2017–2024
            "hcj": x.get("hcj") or str(xx.get("url") or ""),
            "hcjf": x.get("hcj_file") or str(xx.get("link") or ""),
            "dr": f"https://drive.google.com/file/d/{x['id']}/view" if x.get("id") else "",
            "od": [], "_full": full,
        }
        if org == "ВРП":
            m = NUMRX.search(" ".join(titles))
            r["_dp"] = m[1] if m and "дп" in m[1] else ""
            r["s"] = sud_iz(anon(full))
        if r["id"] not in rec:     # дублікат номера в реєстрі — лишаємо перший запис
            rec[r["id"]] = r
    # окремі думки — до основного рішення (за номером)
    by_num = {}
    for r in rec.values():
        by_num.setdefault(nnum(r["n"]), []).append(r)
    od_lost = 0
    for x in dumky:
        cand = by_num.get(nnum(x["number"])) or []
        m = re.match(r"\d+_(\d{2}\.\d{2}\.\d{4})_", x.get("title") or "")
        if m and len(cand) > 1:
            cand = [c for c in cand if c["d"] == iso(m[1])] or cand
        if cand and x.get("id"):
            cand[0]["od"].append(f"https://drive.google.com/file/d/{x['id']}/view")
        else:
            od_lost += 1

    # ланцюжки ДП → ВРП
    dp_by_num = {nnum(r["n"]): r for r in rec.values() if r["o"] != "ВРП"}
    chains_dp = 0
    for r in rec.values():
        if r["o"] == "ВРП" and r.get("_dp"):
            dp = dp_by_num.get(nnum(r["_dp"]))
            r["dp"] = dp["id"] if dp else ""
            r["dpn"] = r["_dp"]
            if dp:
                dp.setdefault("vrp", []).append(r["id"])
                chains_dp += 1

    # постанови ВП ВС
    vp = list(csv.DictReader(open(a.vpvs, encoding="utf-8-sig")))
    teksty = {}
    if a.vpvs_teksty:
        for p in glob.glob(os.path.join(a.vpvs_teksty, "*.txt")):
            m = re.search(r"(\d{6,})", os.path.basename(p))
            if m:
                teksty[m[1]] = open(p, encoding="utf-8", errors="ignore").read()
    vrp_by_num = {nnum(r["n"]): r for r in rec.values() if r["o"] == "ВРП"}
    dp_any = {nnum(r["n"]): r for r in rec.values() if r["o"] != "ВРП"}
    chains_vp = 0
    for x in vp:
        d = iso(x["date"])
        r = {"id": f"ВП ВС:{x['case']}:{d}", "o": "ВП ВС", "d": d, "n": x["case"], "pr": x.get("provadzhennia") or "",
             "t": anon(re.sub(r"\s+", " ", (x.get("subject") or "").strip())),
             "v": "постанова", "rz": [p.strip() for p in (x.get("result") or "").split(";") if p.strip()],
             "dv": x.get("dolia_vrp") or "", "tm": (x.get("topics") or "").split(), "kv": [],
             "edrsr": f"https://reyestr.court.gov.ua/Review/{x['edrsr']}" if x.get("edrsr") else "", "od": []}
        r["t"] = r["t"][:1].upper() + r["t"][1:]
        txt = teksty.get(x.get("edrsr") or "", "")
        if txt:
            head = re.sub(r"\s+", " ", txt[:20000])
            nums = [m[1] for m in re.finditer(r"№\s*(\d{1,5}/0/15-\d{2})", head)]
            for n in nums:
                v = vrp_by_num.get(nnum(n))
                if v:
                    r["vrp"] = v["id"]; v["vp"] = r["id"]; chains_vp += 1
                    break
            else:
                dps = [m[1] for m in re.finditer(r"№\s*(\d{1,5}/[123]дп/15-\d{2})", head)]
                for n in dps:
                    v = dp_any.get(nnum(n))
                    if v:
                        r["dpx"] = v["id"]; v.setdefault("vpx", []).append(r["id"]); break
        rec[r["id"]] = r

    # ручні уточнення
    if a.utochnennia and os.path.exists(a.utochnennia):
        for u in csv.DictReader(open(a.utochnennia, encoding="utf-8-sig"), delimiter=";"):
            if u["id"] in rec:
                rec[u["id"]][u["pole"]] = u["znachennia"]

    out = []
    for r in sorted(rec.values(), key=lambda r: (r["d"], r["id"]), reverse=True):
        for k in [k for k in r if k.startswith("_")]:
            del r[k]
        for k in [k for k, v in r.items() if v in ("", [], None)]:
            del r[k]
        out.append(r)

    # перевірка знеособлення: жодного «Прізвище І.Б.» і жодного прізвища з назв файлів
    blob = json.dumps(out, ensure_ascii=False)
    sp = os.path.join(HERE, "Суди_ЄДР.csv")
    sudy = " ".join(r["назва"] for r in csv.DictReader(open(sp, encoding="utf-8-sig"), delimiter=";")) if os.path.exists(sp) else ""
    sudw = set(re.findall(rf"[{L}{U}]+", sudy.lower()))       # слова з назв судів і населених пунктів
    # уже знеособлені «Л. О.А.», «Г. (К.) І.В.», «Т.О. П.» прибираємо, решту «Слово І.Б.» вважаємо прізвищем
    rest = re.sub(rf"(?<![{U}{L}])[{U}]\. (?:\([{U}]\.\) )?[{U}]\.[{U}]\.|[{U}]\.[{U}]\. [{U}]\.(?![{L}])", "▪", blob)
    hits = [m[0] for m in NAME.finditer(rest) if m[1].lower() not in sudw] + [m[0] for m in FULL.finditer(rest)]
    sur_hits = sorted(s for s in surnames if s.lower() not in sudw and re.search(rf"(?<![{U}{L}]){re.escape(s)}(?![{L}])", blob))
    if hits or sur_hits:
        sys.exit(f"Знеособлення не пройшло перевірку: «Прізвище І.Б.» — {hits[:5]}; прізвища з назв файлів — {sur_hits[:10]}")

    meta = {"onovleno": dt.date.today().isoformat(), "temy": TEMY, "orhany": ORG,
            "kilkist": {o: sum(1 for r in out if r["o"] == o) for o in ORG},
            "dzherela": "Реєстр рішень ВРП; переліки актів ВРП 2017–2024 і рішення ВРП з 23.11.2023 (data.gov.ua); реєстр постанов ВП ВС; ЄДРСР"}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "rishennia": out}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"записів: {len(out)} {meta['kilkist']}; пропущено: {skip}; окремих думок без основного рішення: {od_lost}; "
          f"ланцюжки ДП→ВРП: {chains_dp}; ВРП→ВП ВС: {chains_vp}; з посиланням hcj.gov.ua: {sum(1 for r in out if r.get('hcj'))}")


if __name__ == "__main__":
    main()
