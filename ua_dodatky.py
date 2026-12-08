#!/usr/bin/env python3
"""Доповнення до записів української вкладки ресурсу «Judex» → ua/dodatky.json.

Автор: В'ячеслав Плескач. Версія 1.7 (08.12.2026): стягнення не визначається за словами «переведена шляхом відрядження» і за назвою суду після «застосувати до судді». Версія 1.6 (08.12.2026): якщо копії рішення на Диску немає (рішення додано з відкритих даних, а не з реєстру), текст береться з архіву текстів набору ВРП на data.gov.ua (16a4fb23, через vrp_vidkryti_dani.py; ~570 МБ, завантажується лише тоді, коли такий текст потрібен). Версія 1.5 (08.12.2026): ідентифікатор файла на Диску береться з Реєстр_рішень_ВРП.csv за id запису (у ua/dani.json посилань на Диск більше немає).

ua/dodatky.json — {id запису: {"stj": [...], "poz": [...], "rez": "..."}}; ua_dysc.py (--dodatky) додає ці поля до записів.
  stj — дисциплінарні стягнення з резолютивної частини рішень ДП і ВРП (скриптом, без моделі);
  poz — ключові позиції ВП ВС з індексу практики (жирні тези розділів 1–7 і таблиця розділу 10, з пунктами постанов);
  t   — повна назва рішення з його тексту, знеособлена (прізвище судді — першою літерою), замість обрізаної в реєстрі;
  dpn — для рішення ВРП: номер рішення ДП, яке переглядалося (перший у вступній частині тексту), — для ланцюжка;
  rez — короткий зміст рішення (пишуть заплановані завдання за Інструкцією резюме; цей скрипт поле лише зберігає);
  kv  — кваліфікація за ч. 1 ст. 106 Закону № 1402-VIII, за якою відкривалася дисциплінарна справа (з тексту рішення);
        kvd — звідки: «відкриття» (речення про відкриття справи) або «висновки» (якщо в тексті підстав відкриття не названо —
        пункти, які оцінював орган, без пунктів зі скарги й без переказу ст. 109); тексту немає — ua_dysc.py бере реєстр.

  python3 -I ua_dodatky.py stjahnennia --dani ua/dani.json --dodatky ua/dodatky.json [--teksty <тека кешу>] [--usi]
      тексти — файли рішень на Диску (поле dr запису; тека доступна за посиланням), перетворення — LibreOffice (soffice);
      без --usi опрацьовує лише записи ДП і ВРП без поля stj у dodatky (рішення ДП про відмову в притягненні — пропускає).
  python3 -I ua_dodatky.py kvalifikatsii --dani ua/dani.json --dodatky ua/dodatky.json [--teksty <тека кешу>] [--usi]
      кваліфікація (поле kv) для записів ДП і ВРП без kv (з --usi — для всіх); тексти — як для stjahnennia.
  python3 -I ua_dodatky.py nazvy --dani ua/dani.json --dodatky ua/dodatky.json   (назви з уже завантажених текстів)
  python3 -I ua_dodatky.py pozytsii --dani ua/dani.json --dodatky ua/dodatky.json --indeks <Індекс_практики_ВП_ВС.md>
  python3 -I ua_dodatky.py dajdzhest --zapysy /tmp/vpvs/zapysy.json --hub <клон сайту>
      записи дайджесту ВП ВС (завдання «Українська дисциплінарна практика і ВП ВС», PROMT.md) → <hub>/vpvs/dajdzhest.json
      (розділ «Нові постанови ВП ВС» на вкладці «Практика Верховного Суду») і, для справ 990SCGC, резюме в <hub>/ua/dodatky.json;
      запис: {doc_id, case, provadzhennia, date, oprylyudneno, grupa, vyd, sut, rezultat, rez, vidstup}
  python3 -I ua_dodatky.py tekst --dani ua/dani.json --id <id> [--teksty <тека>]   (текст рішення для резюме)
"""
import argparse, csv, glob, json, os, re, shutil, subprocess, sys, tempfile, types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

NUM = {"один": 1, "одного": 1, "два": 2, "двох": 2, "три": 3, "трьох": 3, "чотири": 4, "чотирьох": 4,
       "п'ять": 5, "п’ять": 5, "п'яти": 5, "п’яти": 5, "шість": 6, "шести": 6}
VYRISH = re.compile(r"(?i)\b(?:в\s*и\s*р\s*і\s*ш\s*и\s*л\s*а|ухвалила)\s*:?")
STJ = re.compile(r"(?i)(?:стягнення|відповідальності)\s+(?:у|в)\s+(?:виді|вигляді)\s+(.{0,200})"
                 r"|застосувати до (?:неї|нього|судді)\s+(?!дисциплінарн\w+ стягнення)(.{0,200})")


def klas(s):
    s = s.lower()
    if "звільнен" in s: return "подання про звільнення"
    if "переведен" in s: return "подання про переведення до суду нижчого рівня"
    if "відсторонен" in s or "тимчасов" in s:
        m = re.search(r"на\s+([\w'’]+)\s+місяц", s) or re.search(r"на\s+(\d)\s*\(?\w*\)?\s*місяц", s)
        n = (int(m[1]) if m[1].isdigit() else NUM.get(m[1])) if m else None
        return f"тимчасове відсторонення ({n} міс.)" if n else "тимчасове відсторонення"
    if re.search(r"сувор\w*\s+доган", s): return "сувора догана"
    if "доган" in s: return "догана"
    if "попередженн" in s: return "попередження"
    return ""


def rezolutyvna(t):
    t = re.sub(r"\s+", " ", t)
    ms = list(VYRISH.finditer(t))
    return t[ms[-1].end():] if ms else ""


def stjahnennia(t):
    out = []
    rz = re.sub(r"\([^()]{0,300}відрядж[^()]{0,300}\)", "", rezolutyvna(t))     # «(переведена шляхом відрядження …)» — не стягнення
    for m in STJ.finditer(rz):
        txt = m[1] or m[2]
        if m[2]:
            v = re.search(r"стягнення\s+(?:у|в)\s+(?:виді|вигляді)\s+", m[2])
            if v:        # «застосувати до судді <суд, ПІБ> … стягнення у виді …» — класифікувати те, що після «у виді»
                txt = rz[m.start(2) + v.end():][:200]
        k = klas(txt)
        if k and k not in out:
            out.append(k)
    return out


def nazva(t):
    """Назва рішення («Про …») з шапки тексту, знеособлена; порожньо, якщо в шапці назви немає."""
    import ua_dysc
    lines = t[:4000].replace("\xa0", " ").splitlines()
    for i, l in enumerate(lines):
        if re.match(r"\s*Про\s", l):
            out = [l.strip()]
            for x in lines[i + 1:]:
                if not x.strip() or re.match(r"\s*(?:Перша|Друга|Третя|Вища|Велика)\s", x):
                    break
                out.append(x.strip())
            n = re.sub(r"\s+", " ", " ".join(out)).strip().rstrip(".")
            return ua_dysc.anon(n) if len(n) > 25 else ""
        if re.match(r"\s*(?:Вища рада правосуддя|(?:Перша|Друга|Третя) Дисциплінарна палата)[, ]", l):
            break           # почалася вступна частина — назви в шапці немає
    return ""


def dp_nomer(r, t):
    """Для рішення ВРП — номер рішення Дисциплінарної палати, яке переглядалося (перший у вступній частині)."""
    if r["o"] != "ВРП":
        return ""
    m = re.search(r"№\s*(\d{1,5}/[123]дп/15-\d{2})", t[:5000].replace("\xa0", " "))
    return m[1] if m else ""


def pozytsii(md):
    """{номер справи чи провадження (малими): [теза (пункти), …]}."""
    out, sec = {}, 0
    for line in md.splitlines():
        h = re.match(r"^## (\d+)\.", line)
        if h:
            sec = int(h[1]); continue
        m = re.match(r"^\d+\.\s+\*\*(.+?)\*\*\s*(.*)", line)
        if m and 1 <= sec <= 9:
            teza, rest = m[1].strip().rstrip("."), m[2]
            c = re.search(r"№\s*(990SCGC/\d+/\d+|11-\d+сап\d+)(?:\s*\((11-\d+сап\d+)\))?[^:;]*?(пп?\.\s*[\d,\s–-]+(?:і\s*\d+)?)?", rest)
            if c:
                p = (c[3] or "").strip().rstrip(",")
                if len(teza.split()) < 4 and not p:      # заголовок групи («Міжнародні стандарти»), а не теза
                    continue
                for k in {c[1], c[2]} - {None}:
                    out.setdefault(k.lower(), []).append(teza + (f" ({p})" if p else ""))
        t = re.match(r"^\|\s*\d\d\.\d\d\.\d{4}\s*\|\s*(990SCGC/\d+/\d+)\s*\((11-\d+сап\d+)\)\s*\|[^|]*\|[^|]*\|[^|]*\|\s*([^|]+?)\s*\|", line)
        if t and sec == 10:
            for k in (t[1], t[2]):
                out.setdefault(k.lower(), []).append(t[3])
    return out


def load(p, default):
    return json.load(open(p, encoding="utf-8")) if p and os.path.exists(p) else default


def save(p, d):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(dict(sorted(d.items())), f, ensure_ascii=False, indent=0, separators=(",", ":"))
        f.write("\n")


_DR = None


def drive_id(r):
    """Ідентифікатор файла рішення на Диску — з Реєстр_рішень_ВРП.csv (id запису = «орган:номер», як в ua_dysc.py)."""
    global _DR
    if _DR is None:
        _DR = {}
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Реєстр_рішень_ВРП.csv")
        for x in csv.DictReader(open(p, encoding="utf-8-sig")) if os.path.exists(p) else []:
            f = (x.get("folder") or "").lower()
            if "прокурор" in f or "окремі думки" in f or not x.get("id"):
                continue
            org = x["org"] if x.get("org") in ("1дп", "2дп", "3дп", "ВРП") else ""
            if not org:
                m = re.search(r"/([123]дп|0)/", x.get("number") or "")
                org = ("ВРП" if m[1] == "0" else m[1]) if m else ""
            if org:
                _DR.setdefault(f"{org}:{x['number']}", x["id"])
    m = re.search(r"/d/([^/]+)/", r.get("dr") or "")
    return m[1] if m else _DR.get(r.get("id"), "")


_NB = None


def nabir_fail(r):
    """Назва файла рішення в архіві текстів набору ВРП 16a4fb23 (data.gov.ua) за номером і датою запису."""
    global _NB
    if _NB is None:
        import vrp_vidkryti_dani as vod
        _NB = {}
        for x in vod.load_json(types.SimpleNamespace(onovyty=False)):
            for f in x.get("texts") or []:
                if "_od" not in f:
                    _NB.setdefault(re.sub(r"\s", "", x["decisionNum"]).lower(), []).append(f)
    d = r.get("d") or ""
    kand = list(dict.fromkeys(_NB.get(re.sub(r"\s", "", r.get("n") or "").lower(), [])))
    for f in kand:
        m = re.match(r"\d+_(\d{2})\.(\d{2})\.(\d{4})", f)
        if m and f"{m[3]}-{m[2]}-{m[1]}" == d:
            return f
    return kand[0] if len(kand) == 1 and not d else ""


def tekst_naboru(r, cache):
    """Текст рішення з архіву текстів набору ВРП на data.gov.ua (кеш: <cache>/nabir_<файл>.txt)."""
    f = nabir_fail(r)
    if not f:
        return ""
    tp = os.path.join(cache, "nabir_" + f + ".txt")
    if os.path.exists(tp):
        return open(tp, encoding="utf-8", errors="ignore").read()
    import vrp_vidkryti_dani as vod
    fp = vod.file_path(vod.texts_dir(types.SimpleNamespace(onovyty=False)), f)
    t = vod.to_text(fp) if fp else ""
    if len(t.strip()) < 500:
        return ""
    os.makedirs(cache, exist_ok=True)
    open(tp, "w", encoding="utf-8").write(t)
    return t


def tekst(r, cache):
    """Текст рішення: копія на Диску (кеш: <cache>/<drive id>.txt), інакше — архів текстів набору ВРП на data.gov.ua."""
    t = tekst_dysk(r, cache)
    return t if t else tekst_naboru(r, cache)


def tekst_dysk(r, cache):
    fid = drive_id(r)
    if not fid:
        return ""
    tp = os.path.join(cache, fid + ".txt")
    if os.path.exists(tp):
        return open(tp, encoding="utf-8", errors="ignore").read()
    if not shutil.which("soffice"):
        sys.exit("Немає LibreOffice (soffice) — перетворити файли рішень на текст неможливо.")
    with tempfile.TemporaryDirectory() as td:
        raw = os.path.join(td, "f")
        r1 = subprocess.run(["curl", "-sS", "-L", "-m", "120", "--retry", "2", "-o", raw,
                             f"https://drive.google.com/uc?export=download&id={fid}"], capture_output=True)
        if r1.returncode or not os.path.exists(raw) or os.path.getsize(raw) < 1000:
            return ""
        head = open(raw, "rb").read(8)
        ext = "rtf" if head.startswith(b"{\\rtf") else "doc" if head.startswith(b"\xd0\xcf\x11\xe0") else "docx"
        src = os.path.join(td, f"{fid}.{ext}")
        os.rename(raw, src)
        subprocess.run(["soffice", f"-env:UserInstallation=file://{td}/prof", "--headless", "--convert-to",
                        "txt:Text (encoded):UTF8", "--outdir", td, src], capture_output=True, timeout=300)
        out = os.path.join(td, f"{fid}.txt")
        if not os.path.exists(out):
            return ""
        os.makedirs(cache, exist_ok=True)
        shutil.copy(out, tp)
        return open(tp, encoding="utf-8", errors="ignore").read()


def cmd_stjahnennia(a):
    recs = load(a.dani, {}).get("rishennia", [])
    dod = load(a.dodatky, {})
    nove, bez, bez_tekstu = 0, [], []
    for r in recs:
        if r["o"] == "ВП ВС" or (not a.usi and "stj" in dod.get(r["id"], {})):
            continue
        if r["o"] != "ВРП" and r.get("v") == "відмова у притягненні" and not a.usi:
            continue        # стягнення немає; мішані рішення щодо кількох суддів — лише з --usi
        t = tekst(r, a.teksty)
        if not t:
            bez_tekstu.append(r["id"]); continue
        s = stjahnennia(t)
        dod.setdefault(r["id"], {})["stj"] = s
        nz = nazva(t)
        if nz:
            dod[r["id"]]["t"] = nz
        dn = dp_nomer(r, t)
        if dn:
            dod[r["id"]]["dpn"] = dn
        nove += 1
        if not s and r.get("v") == "притягнення":
            bez.append(r["id"])
    save(a.dodatky, dod)
    print(f"стягнення: опрацьовано {nove}; рішень про притягнення без стягнення в резолютивній частині: {len(bez)} {bez[:10]}; "
          f"без тексту (немає файлу на Диску): {len(bez_tekstu)} {bez_tekstu[:10]}")


# ---------- кваліфікація: пункти ч. 1 ст. 106, за якими відкривалася справа ----------
KV_POR = ["п. 1 «а»", "п. 1 «б»", "п. 1 «в»", "п. 1 «г»", "п. 1 «ґ»", "п. 1 «д»", "п. 1"] + [f"п. {i}" for i in range(2, 15)] \
         + ["п. 14-1"] + [f"п. {i}" for i in range(15, 20)]
KV_ZAK = (r"статт\w*\s+106\s+(?:(?:чинного\s+)?Закону\s+України\s+«Про судоустрій|Закону\s+№\s*1402|"
          r"Закону\s+України\s+від\s+2\s+червня\s+2016|Закону\s+«Про судоустрій|(?:цього|вказаного|зазначеного|названого|того\s+ж)\s+Закону)")
KV_VIDKR = re.compile(r"відкри\w*\s+(?:\S+\s+){0,3}?дисциплінарн\w+\s+справ|дисциплінарн\w+\s+справ\w*\s+(?:\S+\s+){0,8}?відкрит", re.I)
KV_CHUZH = re.compile(r"скаржни|на\s+(?:думку|переконання)\s+(?:скарж|автор|заявник|ОСОБ|адвокат|представник)|стверджу|"
                      r"у\s+скарзі|у\s+дисциплінарній\s+скарзі|просить|просив|просила|апелянт|стягнен", re.I)
KV_REC = re.compile(r"(?<=[.;])\s+(?=[А-ЯІЄЇҐ0-9])")


def _bez_duzhok(s):
    p = None
    while p != s:
        p = s; s = re.sub(r"\([^()]*\)", "", s)
    return s


def _punkty(cl, s):
    pp = r"підпункт\w*\s+((?:«[а-яґ]»(?:\s*,\s*|\s+(?:та|і|й)\s+)?)+)\s*пункту\s+1\b"
    for m in re.finditer(pp, cl, re.I):
        for c in re.findall(r"«([а-яґ])»", m[1]):
            s.add(f"п. 1 «{c}»")
    cl = re.sub(pp, "", cl, flags=re.I)
    for m in re.finditer(r"(?<![Пп]ід)[Пп]ункт\w*\s+(\d+(?:-1)?(?:\s*(?:,|та|і|й|[–—-])\s*\d+(?:-1)?)*)", cl):
        for a, b in re.findall(r"(\d+(?:-1)?)\s*(?:[–—-]\s*(\d+))?", m[1]):
            s.update(f"п. {i}" for i in range(int(a), int(b) + 1)) if b and "-" not in a else s.add("п. " + a)


def _kv_z(seg, s):
    for q in re.finditer(r"((?:під)?пункт\w*\s[^.]*?)частин\w*\s+першої\s+" + KV_ZAK, seg, re.I):
        _punkty(q[1], s)


def kvalifikatsiia(t):
    """(пункти, джерело): спершу — з речень про відкриття справи; якщо там пунктів немає — з висновків органу."""
    t = _bez_duzhok(re.sub(r"\s+", " ", t).replace('"', "«").replace("“", "«").replace("”", "»").replace("„", "«"))
    s = set()
    for m in KV_VIDKR.finditer(t):
        if re.search(r"відмов\w*\s+(?:у|в)\s*$", t[max(0, m.start() - 25):m.start()]):
            continue
        rest = t[m.end():m.end() + 1500]
        end = re.search(r"(?<=[.;])\s+(?=[А-ЯІЄЇҐ0-9])|відмов|залиш\w+ без розгляду|поверн\w+ скарг", rest)
        seg = rest[:end.start()] if end else rest
        if not re.search(KV_ZAK, seg):        # пункти перед «відкрито» в тому самому реченні
            pre = KV_REC.split(t[max(0, m.start() - 700):m.start()])[-1]
            if not re.search(r"скаржни|на\s+думку|вважа|стверджу", pre, re.I):
                seg = pre + " " + seg
        _kv_z(seg, s)
    dz = "відкриття"
    if not s:
        dz = "висновки"
        for se in KV_REC.split(t):
            if re.search(KV_ZAK, se, re.I) and not KV_CHUZH.search(se):
                _kv_z(se, s)
    if any(x.startswith("п. 1 «") for x in s):
        s.discard("п. 1")
    out = [x for x in KV_POR if x in s]
    return (out, dz) if out else ([], "")


def cmd_kvalifikatsii(a):
    recs = load(a.dani, {}).get("rishennia", [])
    dod = load(a.dodatky, {})
    st, bez_tekstu, porozh = {"відкриття": 0, "висновки": 0}, [], []
    for r in recs:
        if r["o"] == "ВП ВС" or (not a.usi and "kv" in dod.get(r["id"], {})):
            continue
        t = tekst(r, a.teksty)
        if not t:
            bez_tekstu.append(r["id"]); continue
        kv, dz = kvalifikatsiia(t)
        d = dod.setdefault(r["id"], {})
        d["kv"] = kv
        if dz:
            d["kvd"] = dz; st[dz] += 1
        else:
            d.pop("kvd", None); porozh.append(r["id"])
    save(a.dodatky, dod)
    print(f"кваліфікація: з речень про відкриття справи {st['відкриття']}, з висновків органу {st['висновки']}; "
          f"пунктів у тексті не знайдено (лишається реєстр): {len(porozh)}; без тексту (немає файлу на Диску): {len(bez_tekstu)} {bez_tekstu[:10]}")


def cmd_nazvy(a):
    recs = load(a.dani, {}).get("rishennia", [])
    dod = load(a.dodatky, {})
    n = 0
    for r in recs:
        fid = drive_id(r)
        p = os.path.join(a.teksty, fid + ".txt") if fid else ""
        if r["o"] == "ВП ВС" or not p or not os.path.exists(p):
            continue
        t = open(p, encoding="utf-8", errors="ignore").read()
        nz = nazva(t)
        if nz:
            dod.setdefault(r["id"], {})["t"] = nz; n += 1
        dn = dp_nomer(r, t)
        if dn:
            dod.setdefault(r["id"], {})["dpn"] = dn
    save(a.dodatky, dod)
    print(f"назви з текстів: {n}")


def cmd_pozytsii(a):
    recs = load(a.dani, {}).get("rishennia", [])
    dod = load(a.dodatky, {})
    P = pozytsii(open(a.indeks, encoding="utf-8").read())
    n = 0
    for r in recs:
        if r["o"] != "ВП ВС":
            continue
        ps = []
        for k in (r.get("n", "").lower(), (r.get("pr") or "").lower()):
            for p in P.get(k, []):
                if p not in ps:
                    ps.append(p)
        if ps:
            dod.setdefault(r["id"], {})["poz"] = ps; n += 1
        elif "poz" in dod.get(r["id"], {}):
            del dod[r["id"]]["poz"]
    save(a.dodatky, {k: v for k, v in dod.items() if v})
    print(f"позиції ВП ВС: {n} постанов із позиціями з індексу")


YUR = {"scgc": "статус суддів (дисциплінарні справи)", "adm": "адміністративна", "civ": "цивільна", "gosp": "господарська",
       "krym": "кримінальна", "inshe": "інша"}


def iso_d(s):
    m = re.match(r"(\d{2})\.(\d{2})\.(\d{4})", s or "")
    return f"{m[3]}-{m[2]}-{m[1]}" if m else (s or "")[:10]


def cmd_dajdzhest(a):
    zap = load(a.zapysy, [])
    if not isinstance(zap, list):
        sys.exit("zapysy.json: очікується список записів")
    dp = os.path.join(a.hub, "vpvs", "dajdzhest.json")
    dj = load(dp, {"meta": {}, "p": []})
    by = {x["i"]: x for x in dj.get("p", [])}
    dod_p = os.path.join(a.hub, "ua", "dodatky.json")
    dod = load(dod_p, {})
    novi, ua_rez, propusk = 0, 0, []
    for z in zap:
        if not z.get("doc_id") or not z.get("rez") or z.get("vyd") == "окрема думка":
            propusk.append(z.get("doc_id", "?")); continue
        case = re.sub(r"(?i)990s[cс]g[cс]", "990SCGC", z.get("case", "")).strip()
        d = iso_d(z.get("date", ""))
        rec = {"i": "dg" + str(z["doc_id"]), "dg": 1, "r": 6, "s": "Велика Палата", "y": YUR.get(z.get("grupa"), z.get("grupa", "")),
               "t": "", "h": [], "rb": [], "c": "містить відступ" if z.get("vidstup") else "чинна", "d": d, "ms": case,
               "n": z.get("sut", "").strip(), "x": z["rez"].strip(), "rz": z.get("rezultat", "").strip(),
               "op": iso_d(z.get("oprylyudneno", "")), "vr": z.get("vyd", ""),
               "ds": [[case, d, z.get("provadzhennia", ""), "постанова", str(z["doc_id"])]]}
        if rec["i"] not in by:
            novi += 1
        by[rec["i"]] = rec
        if z.get("grupa") == "scgc" and z.get("vyd") == "повна постанова":
            uid = f"ВП ВС:{case}:{d}"
            if not dod.get(uid, {}).get("rez"):
                dod.setdefault(uid, {})["rez"] = z["rez"].strip(); ua_rez += 1
    dj["p"] = sorted(by.values(), key=lambda x: (x["d"], x["i"]), reverse=True)
    dj["meta"] = {"onovleno": __import__("datetime").date.today().isoformat(), "kilkist": len(dj["p"]),
                  "dzherelo": "дайджест нових постанов Великої Палати ВС за ЄДРСР; короткий зміст — автоматизований"}
    os.makedirs(os.path.dirname(dp), exist_ok=True)
    with open(dp, "w", encoding="utf-8") as f:
        json.dump(dj, f, ensure_ascii=False, separators=(",", ":"))
    if ua_rez:
        save(dod_p, dod)
    print(f"дайджест ВП ВС: нових записів {novi}, усього {len(dj['p'])}; резюме для української вкладки: {ua_rez}; "
          f"пропущено (без резюме чи окрема думка): {len(propusk)}")


def cmd_tekst(a):
    r = next((x for x in load(a.dani, {}).get("rishennia", []) if x["id"] == a.id), None)
    if not r:
        sys.exit(f"Запису {a.id} немає")
    t = tekst(r, a.teksty)
    print(t if t else "! тексту немає (немає файлу на Диску)")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    pd = sp.add_parser("dajdzhest")
    pd.add_argument("--zapysy", required=True)
    pd.add_argument("--hub", required=True)
    for n in ("stjahnennia", "kvalifikatsii", "nazvy", "pozytsii", "tekst"):
        p = sp.add_parser(n)
        p.add_argument("--dani", required=True)
        p.add_argument("--teksty", default=os.path.expanduser("~/.cache/ua_teksty"))
        if n != "tekst":
            p.add_argument("--dodatky", required=True)
    sp.choices["stjahnennia"].add_argument("--usi", action="store_true")
    sp.choices["kvalifikatsii"].add_argument("--usi", action="store_true")
    sp.choices["pozytsii"].add_argument("--indeks", required=True)
    sp.choices["tekst"].add_argument("--id", required=True)
    a = ap.parse_args()
    {"stjahnennia": cmd_stjahnennia, "kvalifikatsii": cmd_kvalifikatsii, "nazvy": cmd_nazvy, "pozytsii": cmd_pozytsii, "tekst": cmd_tekst,
     "dajdzhest": cmd_dajdzhest}[a.cmd](a)


if __name__ == "__main__":
    main()
