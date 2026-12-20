#!/usr/bin/env python3
"""Контроль відомих симптомів у коді скілів практики на пакеті зовнішнього аудиту.

Автор: В'ячеслав Плескач. Версія 1.2.0 (20.12.2026): перевірки етапу 3 — ЄСПЛ, hudoc.py (№ 15, 16, 17б, 18б, 18в, 20,
21а–21г, 36а, 36б; критерії закриття раунду 2), спільні з tests/test_praktyka.py (клас AudytEtap3).
Версія 1.1.0 (20.12.2026): перевірки етапу 2 плану виправлень — № 1, 3б, 4, 5, 6 (praktyka_poshuk),
12, 13, 14 (lpd) і лічба дублів ID реєстру ВП ВС у пакеті (пропозиція «Можливості покращення» з чату етапу 2).
Версія 1.0.0 (20.12.2026). Основа — скрипт verify.py аудитора (аудит «Судова практика
у документах ВРП», раунд 2, 20.12.2026, розд. 4): ті самі штучні приклади, але кожна перевірка окремо, а відсутній
модуль дає «не перевірено», а не падіння всього скрипта.

Запуск на розпакованому пакеті (тека з 03_kod/; `skily_audyt.py` запускає його сам для теми praktyka):
    python3 -I audyt_kontrol_praktyky.py <тека пакета> [--md kontrol.md] [--json kontrol.json]

Що перевіряється (номери — знахідки аудиту, раунд 1):
  3  praktyka_poshuk.paragraphs: «2.1. Текст» і «3.Текст» без номера пункту;
  10 lpd poshuk.search_positions: за --sprava 200/02 друкується інше рішення позиції (100/01);
  11 lpd poshuk.case_match: явний суфікс «-к» збігається з «-ц» (очікувано False, True, True, True);
  17 hudoc.klasyfikuvaty_pereklad: «Резюме» кирилицею дає статус повного перекладу;
  18 hudoc.rozibraty: два пункти з номером 2 зливаються в один;
  26 cjeu-cellar cellar/punkty.rozbyty: пункти 3 і 4 приклеюються до п. 1 після пропуску п. 2;
  27 cjeu-indeks iuropa/punkty_iuropa.rozbyty: пункти 5 і 6 поглинає п. 3;
  6  (лише лічба) фільтр «п. 1» підрядком проти точного коду — сирий CSV і після виключень;
з 1.1.0 (штучні дані, без мережі):
  1  praktyka_poshuk: два рядки реєстру ВП ВС з одним ID ЄДРСР і різними номерами — один акт без формули цитування;
  3б praktyka_poshuk.paragraphs: дата «12.03.2024» і перелік «1.», «2.» усередині п. 10 не стають пунктами;
  4  praktyka_poshuk.main: 102 акти, --max 8 — підсумок «ПЕРЕГЛЯД НЕПОВНИЙ», а не «переглянуто до 102»;
  5  praktyka_poshuk.text_of: HTML-сторінка замість DOCX — текст недоступний і в кеш не пишеться;
  6б praktyka_poshuk.main: --qual «п. 1» не бере рядок лише з «п. 19»;
  12 lpd poshuk.search_positions: склад рішення з джерелом, рівень позиції — окремо;
  13 lpd vidstup_zviazky.link_indented: недатована згадка — акт «ймовірно» з кандидатами;
  14 lpd poshuk.main: --dajdzhesty --sprava — повідомлення про несумісність;
  1д (лише лічба) дублі ID ЄДРСР у реєстрі ВП ВС пакета.
з 1.2.0 (hudoc.py, штучні дані; HUDOC підмінено — без мережі):
  15  справа RUS;UKR з порушенням ст. 6, приписаним Росії, — у вибірці за участю України, але не в лічбі порушень
      Україною; багатодержавна справа з порушенням Україною — у лічбі; без назви держави — «не визначено»;
  16  без ECLI переклад обирається за датою і видом акта (Волков 2013 / 2018); два переклади Мін'юсту одного акта —
      пари немає; чужий ECLI чи itemid у відповіді HUDOC відкидається; переклад, доданий після резюме, знаходиться;
  17б резюме українською й англійською, назва без дужок, переклад іншою мовою — не «повний переклад»;
  18б окремі думки двох суддів з § 1 — кожна зі своїм перекладом; 18в — збирач карток не бере пункт із дублем;
  20  10 001 запис за добу і запис без дати — усі унікальні ID; дубль разом із пропуском — «неповне» (множини ID);
  21а тезаурус із 61 кодом; 21б --limit після точного фільтра; 21в порожній розбір у кеші; 21г стан виконання —
      новіші документи HUDOC-EXEC і дата стану без них;
  36а злитий § 151 («…).151. Фраза…») — окремий пункт з позначкою; 36б «216199.» — § 216 з позначкою.
Відсутність старого симптому не доводить правильності нового результату: вивід кожної перевірки — у звіт.

Коди виходу: 0 — симптомів немає й усе перевірено; 1 — є симптом або щось не перевірено; 2 — немає теки 03_kod.
"""
import argparse
import contextlib
import csv
import importlib.util
import io
import json
import pathlib
import re
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

VERSION = "1.2.0"
sys.dont_write_bytecode = True   # код пакета імпортується: __pycache__ не має з'явитися в теці пакета й архіві

MODULI = {
    "praktyka_poshuk": "sdi-tools/praktyka_poshuk.py",
    "lpd": "case-law-supreme-court_lpd/scripts/poshuk.py",
    "hudoc": "espl-hudoc/hudoc.py",
    "punkty": "cjeu-cellar/cellar/punkty.py",
    "punkty_iuropa": "cjeu-indeks/iuropa/punkty_iuropa.py",
}


def zavantazhyty(imia, shliakh):
    """Модуль із файла пакета під унікальним іменем (однакові назви в різних репозиторіях не конфліктують)."""
    if not shliakh.is_file():
        return None, f"немає файла {shliakh.name} у пакеті"
    sys.path.insert(0, str(shliakh.parent))
    try:
        spec = importlib.util.spec_from_file_location(f"_kontrol_{imia}", shliakh)
        m = importlib.util.module_from_spec(spec)
        with contextlib.redirect_stdout(io.StringIO()):
            spec.loader.exec_module(m)
        return m, ""
    except Exception as e:  # noqa: BLE001 — зіпсований чи несумісний модуль = «не перевірено»
        return None, f"{shliakh.name} не завантажився: {type(e).__name__}: {e}"
    finally:
        sys.path.remove(str(shliakh.parent))


def skorotyty(x, n=300):
    s = x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, default=str)
    s = re.sub(r"\s+", " ", s)
    return s if len(s) <= n else s[:n] + " …"


def p03(m):
    p = m.paragraphs("1. First\n2. Second\n2.1. Sub\n3.No space")
    return any(not x[0] for x in p), p


def p10(m):
    with tempfile.TemporaryDirectory() as t:
        (pathlib.Path(t) / "data").mkdir()
        row = dict(id=1, riven=2, riven_nazva="ВП", sud="ВП", nazva="test", tekst="test", poznachka="", link="",
                   rubryky=[], rishennia=[dict(sprava="100/01", edrsr="A"), dict(sprava="200/02", edrsr="B")])
        (pathlib.Path(t) / "data" / "pozytsii.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
        a = SimpleNamespace(bez_kolehii=False, haluz="", typ="", pidtyp="", riven=None, sud="", rubryka="",
                            sprava="200/02", poznachka=False, limit=2)
        out = io.StringIO()
        with patch.object(m, "ROOT", t), patch.object(m, "load_klas", return_value={}), contextlib.redirect_stdout(out):
            m.search_positions(a, [])
    v = out.getvalue()
    return "200/02" not in v, v


def p11(m):
    r = [m.case_match("111/22" + s, "111/22-ц") for s in ("-к", "-c", "", "-ц")]
    p14 = m.case_match("990SCGC/11/24", "990SСGС/11/24")
    return r != [False, True, True, True] or not p14, {"матриця (-к, -c, без, -ц)": r, "P14": p14}


def p17(m):
    tr = m.klasyfikuvaty_pereklad(dict(itemid="test",
                                       docname="CASE [Ukrainian translation] Резюме by Ministry of Justice of Ukraine"))
    return tr.get("vyd") == "повний переклад", tr


def p18(m):
    p = m.rozibraty("<p>1. First.</p><p>2. Quoted rule.</p><p>2. Court text.</p><p>3. Next.</p>")
    return any("Quoted rule." in x["tekst"] and "Court text." in x["tekst"] for x in p), p


def p26(m):
    r = m.rozbyty(b'<html><body><a name="MO"></a><p>1 First.</p><p>3 Third.</p><p>4 Fourth.</p></body></html>')
    return any("Fourth." in x["tekst"] and x["n"] == 1 for x in r["punkty"]), r


def p27(m):
    r = m.rozbyty(["1 One.", "2 Two.", "3 Three.", "5 Five.", "6 Six."])
    return any("Six." in x["tekst"] and x["n"] == 3 for x in r["punkty"]), r


def _reiestr(t, rows):
    p = pathlib.Path(t) / "r.csv"
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    return str(p)


def _zapusk_praktyka(m, rows, teksty, argv):
    """main() пакетного praktyka_poshuk на штучному реєстрі; text_of підмінено. → (вивід, id прочитаних текстів)."""
    prochytani = []

    def text_of(r):
        prochytani.append(r.get("id"))
        return teksty.get(r.get("id"), "")
    with tempfile.TemporaryDirectory() as t:
        reg = _reiestr(t, rows)
        out = io.StringIO()
        with patch.object(m, "text_of", text_of), patch.object(m, "CACHE", t), \
                patch.object(sys, "argv", ["praktyka_poshuk.py", *argv, "--reg", reg]), contextlib.redirect_stdout(out):
            m.main()
    return out.getvalue(), prochytani


def _vrp(n, qual="п. 2"):
    return [dict(org="3дп", number=f"{k}/3дп/15-25", date=f"{1 + k % 28:02d}.0{1 + k % 9}.2025", about="x", result="r",
                 qual_106=qual, folder="3дп", id=f"F{k:03d}", title="a.docx") for k in range(n)]


def p01(m):
    r1 = dict(date="04.07.2024", case="11-201сап23", provadzhennia="11-201сап23", edrsr="120247503", title="a.docx", _vpvs=1)
    r2 = dict(date="04.07.2024", case="990SCGC/3/23", provadzhennia="11-201сап23", edrsr="120247503", title="b.docx", _vpvs=1)
    if not hasattr(m, "zghrupuvaty_vpvs"):
        return True, {"групування за ID ЄДРСР": "немає", "cite": [m.cite(r1), m.cite(r2)]}
    g = m.zghrupuvaty_vpvs([r1, r2])
    c = [m.cite(x) for x in g]
    return len(g) != 1 or "ВП ВС, постанова від" in c[0], c


def p03b(m):
    p = m.paragraphs("10. Текст\n\n12.03.2024 року\n\n1. перелік\n\n2. перелік\n\n11. Далі")
    return [n for n, _ in p] != ["10", "", "", "", "11"], p


def p04(m):
    rows = _vrp(102)
    v, _ = _zapusk_praktyka(m, rows, {r["id"]: "1. навантаження" for r in rows}, ["навантаж", "--max", "8"])
    return "переглянуто до" in v or "ПЕРЕГЛЯД НЕПОВНИЙ" not in v, v.strip().splitlines()[-2:]


def p05(m):
    import subprocess as sp
    with tempfile.TemporaryDirectory() as t:
        def run(cmd, **kw):
            if cmd[0] == "curl":
                pathlib.Path(cmd[cmd.index("-o") + 1]).write_bytes(b"<!DOCTYPE html><html>virus scan</html>")
                return sp.CompletedProcess(cmd, 0, "200", "")
            return sp.CompletedProcess(cmd, 0, b"", b"")
        with patch.object(m, "CACHE", t), patch.object(m.subprocess, "run", run):
            s = m.text_of(dict(id="F1", title="a.docx"))
        kesh = (pathlib.Path(t) / "F1.txt").exists()
    return bool(s) or kesh, {"текст": s[:60], "кеш створено": kesh, "причина": getattr(m, "NEDOSTUPNI", {}).get("F1", "—")}


def p06b(m):
    rows = _vrp(1, qual="п. 19")
    _, prochytani = _zapusk_praktyka(m, rows, {"F000": "1. текст"}, ["текст", "--qual", "п. 1"])
    return bool(prochytani), {"прочитано рядків із «п. 19» за --qual «п. 1»": len(prochytani)}


def _lpd_baza(t, rishennia):
    (pathlib.Path(t) / "data").mkdir()
    row = dict(id=13725, riven=2, riven_nazva="Велика Палата", sud="КАС", nazva="test", tekst="test", poznachka="", link="",
               rubryky=[], rishennia=rishennia)
    (pathlib.Path(t) / "data" / "pozytsii.jsonl").write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")


def p12(m):
    with tempfile.TemporaryDirectory() as t:
        _lpd_baza(t, [dict(sprava="380/14631/25", data="2026-11-25", sud="КАС", sklad="колегія", sklad_dzherelo="шапка рішення")])
        a = SimpleNamespace(bez_kolehii=False, haluz="", typ="", pidtyp="", riven=None, sud="", rubryka="",
                            sprava="380/14631/25", poznachka=False, limit=2)
        out = io.StringIO()
        with patch.object(m, "ROOT", t), patch.object(m, "load_klas", return_value={}), contextlib.redirect_stdout(out):
            m.search_positions(a, [])
    v = out.getvalue()
    return "склад: колегія (джерело: шапка рішення)" not in v or "Велика Палата | КАС" in v, v


def p13(m):
    V = sys.modules.get(m.korotko.__module__) if hasattr(m, "korotko") else None
    if V is None or not hasattr(V, "link_indented"):
        raise RuntimeError("немає vidstup_zviazky поруч із poshuk.py")
    rows = [dict(id=2, poznachka="З відступом", riven=2, riven_nazva="ВП", sud="КАС", nazva="y",
                 tekst="Велика Палата відступила від висновку, викладеного у постанові у справі № 100/1/20.",
                 rishennia=[dict(id=21, sprava="300/3/22", data="2022-05-05", sklad="ВП")]),
            dict(id=1, poznachka="", riven=4, riven_nazva="Палата", sud="КАС", nazva="x", tekst="",
                 rishennia=[dict(id=11, sprava="100/1/20", data="2020-01-01", sklad="палата")]),
            dict(id=3, poznachka="", riven=4, riven_nazva="Палата", sud="КАС", nazva="z", tekst="",
                 rishennia=[dict(id=31, sprava="100/1/20", data="2021-03-03", sklad="колегія")])]
    V.link_indented(rows, cache_dir=None, online=False, log=lambda *x: None)
    x = (rows[0].get("vidstupleno_vid") or [{}])[0]
    return x.get("akt") != "ймовірно" or len(x.get("kandydaty") or []) != 2, \
        {k: x.get(k) for k in ("data", "nadiinist", "akt", "kandydaty")}


def p14(m):
    with tempfile.TemporaryDirectory() as t:
        (pathlib.Path(t) / "dajdzhesty").mkdir()
        (pathlib.Path(t) / "dajdzhesty" / "katalog.json").write_text("[]", encoding="utf-8")
        (pathlib.Path(t) / "dajdzhesty" / "zmist_usi.tsv").write_text("id\tsud\ttyp\trik\tdajdzhest\tstorinka\tpunkt\n",
                                                                       encoding="utf-8")
        out = io.StringIO()
        try:
            with patch.object(m, "ROOT", t), patch.object(sys, "argv", ["poshuk.py", "строк*", "--dajdzhesty", "--sprava", "200/02"]), \
                    contextlib.redirect_stdout(out):
                m.main()
            return True, "без помилки: " + out.getvalue().strip()[:200]
        except SystemExit as e:
            return "несумісн" not in str(e.code), str(e.code)


# ---------- етап 3: ЄСПЛ (hudoc.py), з 1.2.0 ----------
POCH = "<p>Delivers the following judgment, which was adopted on that date:</p>"
DOVHYI = " The Court reiterates the general principles of its case-law, which are well established and apply here."


def _ns(**kw):
    d = dict(typ="rishennia", mova="eng", derzhava=None, sklad=None, vazhlyvist=None, stattia=None, porushennia=None,
             neporushennia=None, zaiava=None, ecli=None, vid=None, do=None, okrema_dumka=False, tezaurus=None,
             tekst=None, zapyt=None, limit=None, kolonky=None, vyvid=None, dzherelo="api")
    d.update(kw)
    return SimpleNamespace(**d)


def _html(*abz):
    return POCH + "".join(f"<p>{t}</p>" for t in abz)


def _rozbir(m, *abz):
    return [y for y in m.rozibraty(_html(*abz)) if y["n"]]


class _FalshyvyiHudoc:
    """Підміна zapyt(): HUDOC на штучних записах. Запити — у формі, яку будує hudoc.py (AND, OR, NOT (…), поле:"x",
    поле>="дата", поле<"дата"); start + length не більше 10 000, як у HUDOC. respondent шукається неточно (як HUDOC)."""

    def __init__(self, zapysy, zmina=None):
        self.zapysy = sorted(zapysy, key=lambda r: r.get("itemid") or r.get("execidentifier"))
        self.zmina = zmina or (lambda zq, rows: rows)
        self.zapyty = []

    @staticmethod
    def _atom(r, a):
        a = a.strip()
        if a.startswith("NOT "):
            return not _FalshyvyiHudoc._abo(r, a[4:].strip()[1:-1])
        if a.startswith("("):
            return _FalshyvyiHudoc._abo(r, a[1:-1])
        mm = re.fullmatch(r'(\w+)(>=|<=|<|>)"([^"]*)"', a)
        if mm:
            v = (r.get(mm.group(1)) or "")[:19]
            if not v:
                return False
            x = mm.group(3)[:19]
            return {">=": v >= x, "<=": v <= x, "<": v < x, ">": v > x}[mm.group(2)]
        mm = re.fullmatch(r'(\w+):"?([^"]*)"?', a)
        if mm:
            pole, z = mm.groups()
            if pole == "contentsitename" or pole == "respondent":
                return True
            return z in [t.strip() for t in (r.get(pole) or "").split(";")]
        raise ValueError(f"незрозумілий фрагмент запиту: {a}")

    @staticmethod
    def _abo(r, s):
        return any(_FalshyvyiHudoc._i(r, ch) for ch in s.split(" OR "))

    @staticmethod
    def _i(r, s):
        chast, gl, buf = [], 0, ""
        for t in re.split(r"( AND )", s):
            if t == " AND " and gl == 0:
                chast.append(buf); buf = ""; continue
            buf += t; gl += t.count("(") - t.count(")")
        chast.append(buf)
        return all(_FalshyvyiHudoc._atom(r, c) for c in chast if c.strip())

    def __call__(self, url, tekst=False, bajty=False, sproby=4):
        import urllib.parse as up
        u = up.urlparse(url)
        qs = up.parse_qs(u.query)
        zq = qs.get("query", [""])[0]
        self.zapyty.append(zq)
        rows = [r for r in self.zapysy if self._i(r, zq)]
        if "refiners" in u.path:
            pole = qs["refiners"][0].split("(")[0]
            c = {}
            for r in rows:
                for t in (r.get(pole) or "").split(";"):
                    if t.strip():
                        c[t.strip()] = c.get(t.strip(), 0) + 1
            return [{"refinementname": k, "refinementcount": v} for k, v in c.items()]
        start, length = int(qs.get("start", ["0"])[0]), int(qs.get("length", ["500"])[0])
        n = len(rows)
        rows = self.zmina(zq, rows)
        porcia = rows[start:min(start + length, 10000)] if start < 10000 else []
        return {"resultcount": n, "results": [{"columns": dict(r)} for r in porcia]}


def _dani_20():
    z = [dict(itemid=f"001-{k:06d}", kpdate="2020-05-05T00:00:00", doctype="HEJUD" if k < 6000 else "HEDEC")
         for k in range(10001)]
    z += [dict(itemid=f"001-9{k:05d}", kpdate=f"20{10 + k % 9}-0{1 + k % 9}-1{k % 9}T00:00:00", doctype="HEJUD")
          for k in range(50)]
    z.append(dict(itemid="001-BEZDATY", kpdate=None, doctype="HEJUD"))
    return z


def p20(m):
    """№ 20: 10 001 запис за одну дату, запис без дати — усі унікальні ID; дубль разом із пропуском не ховається."""
    f = _FalshyvyiHudoc(_dani_20())
    with patch.object(m, "zapyt", f), patch.object(m, "INTERVAL", 0), contextlib.redirect_stderr(io.StringIO()):
        rows, vsogo = m.rezultaty("contentsitename:ECHR", "itemid,kpdate,doctype")
    ids = {r["itemid"] for r in rows}
    rez = {"HUDOC": vsogo, "унікальних": len(ids), "без дати отримано": "001-BEZDATY" in ids}
    if len(ids) != vsogo or "001-BEZDATY" not in ids:
        return True, rez

    def zmina(zq, rr):   # під час збирання: 001-900001 з'явився ще й в іншій частині, 001-900002 зник
        ids = {r["itemid"] for r in rr}
        rr = [r for r in rr if r["itemid"] != "001-900002"]
        if "001-900003" in ids:
            rr = rr + [dict(itemid="001-900001", kpdate="2011-02-11T00:00:00", doctype="HEJUD")]
        return rr
    if not hasattr(m, "zbir_chastyn"):
        rez["зіставлення множин"] = "немає zbir_chastyn"
        return True, rez
    f2 = _FalshyvyiHudoc(_dani_20(), zmina)
    with patch.object(m, "zapyt", f2), patch.object(m, "INTERVAL", 0), contextlib.redirect_stderr(io.StringIO()):
        rows2, zvit = m.zbir_chastyn("contentsitename:ECHR", "itemid,kpdate,doctype", "itemid Ascending", m.ECHR)
    rez["дубль+пропуск"] = {k: zvit.get(k) for k in ("hudoc", "riadkiv", "unikalnykh", "dubli", "nepoiasneno", "povne")}
    return zvit.get("povne") is not False or zvit.get("dubli") != 1 or zvit.get("nepoiasneno") != 1, rez


def _sl61():
    return {"echr": {"ECHR Keywords": {str(k): {"nazva": f"term {k}", "batko": ""} for k in range(100, 161)}}}


def p21a(m):
    """№ 21: тезаурус із 61 кодом — єдиний збіг за 61-м кодом; дубль між пакетами — один рядок."""
    z = [dict(itemid="001-000001", kpdate="2020-01-01T00:00:00", doctype="HEJUD", respondent="UKR", kpthesaurus="160"),
         dict(itemid="001-000002", kpdate="2020-01-02T00:00:00", doctype="HEJUD", respondent="UKR", kpthesaurus="100;160"),
         dict(itemid="001-000003", kpdate="2020-01-03T00:00:00", doctype="HEJUD", respondent="UKR", kpthesaurus="999")]
    f = _FalshyvyiHudoc(z)
    with patch.object(m, "zapyt", f), patch.object(m, "INTERVAL", 0), contextlib.redirect_stderr(io.StringIO()):
        rows, _ = m.vybirka(_ns(tezaurus="term", derzhava="UKR"), _sl61(), "api")
    ids = [r["itemid"] for r in rows]
    return ids != ["001-000002", "001-000001"], {"знайдено": ids, "запитів": len(f.zapyty)}


def p21b(m):
    """№ 21: --limit 1, перший кандидат HUDOC відкидається точним фільтром — показати наступний."""
    z = [dict(itemid="001-000001", kpdate="2020-01-02T00:00:00", doctype="HEJUD", respondent="RUS"),
         dict(itemid="001-000002", kpdate="2020-01-01T00:00:00", doctype="HEJUD", respondent="UKR")]
    f = _FalshyvyiHudoc(z)
    with patch.object(m, "zapyt", f), patch.object(m, "INTERVAL", 0), contextlib.redirect_stderr(io.StringIO()):
        rows, opys = m.vybirka(_ns(derzhava="UKR", limit=1), {"echr": {}}, "api")
    return [r["itemid"] for r in rows] != ["001-000002"], {"знайдено": [r["itemid"] for r in rows], "джерело": opys}


def p21c(m):
    """№ 21: порожній розбір у кеші перевіряється заново, а не повертається мовчки."""
    import gzip
    with tempfile.TemporaryDirectory() as t:
        d = pathlib.Path(t) / "teksty"; d.mkdir()
        (d / "001-000001.json").write_text(json.dumps({"v": m.ROZBIR_VERSIA, "punkty": []}), encoding="utf-8")
        with gzip.open(d / "001-000001.html.gz", "wt", encoding="utf-8") as fo:
            fo.write("")
        err = io.StringIO()
        with patch.object(m, "KESH", t), patch.object(m, "zapyt", lambda *a, **k: _html("1." + DOVHYI)), \
                contextlib.redirect_stderr(err):
            p = m.tekst("001-000001")
        perche = bool([y for y in p if y["n"]])
        err2 = io.StringIO()
        with patch.object(m, "KESH", t), patch.object(m, "zapyt", lambda *a, **k: ""), contextlib.redirect_stderr(err2):
            (d / "001-000002.json").write_text(json.dumps({"v": m.ROZBIR_VERSIA, "punkty": []}), encoding="utf-8")
            m.tekst("001-000002")
            m.tekst("001-000002")
    poperedzhen = err2.getvalue().count("УВАГА")
    return not perche or poperedzhen < 2, {"порожній кеш перечитано": perche, "попереджень за два читання порожнього": poperedzhen}


def p21d(m):
    """№ 21: стан виконання — новіший документ HUDOC-EXEC, якого немає в індексі, і дата стану у виводі."""
    import sqlite3
    with tempfile.TemporaryDirectory() as t:
        teka = pathlib.Path(t) / "indeks"; teka.mkdir()
        db = teka / "hudoc.sqlite"
        con = sqlite3.connect(db)
        con.execute("CREATE TABLE exec (%s)" % ", ".join(f"{p} TEXT" for p in m.POLIA_EXEC))
        con.execute("CREATE TABLE echr (%s)" % ", ".join(f"{p} TEXT" for p in m.POLIA_ECHR))
        stara = dict(execidentifier="004-1", exectitle="X v. Ukraine", execdocumenttype="CEC", execappno="21722/11",
                     execlanguage="ENG", execsupervision="ENH", execisclosed="False",
                     execpublisheddate="2020-01-01T00:00:00", execpublisheddateastext="01/01/2020")
        con.execute(f"INSERT INTO exec ({','.join(stara)}) VALUES ({','.join('?' * len(stara))})", list(stara.values()))
        con.commit(); con.close()
        (teka / "meta.json").write_text(json.dumps({"zibrano": "2026-11-01T00:00:00Z", "echr": 1, "exec": 1}), encoding="utf-8")
        nova = dict(stara, execidentifier="004-2", execdocumenttype="CMDEC", exectitle="NOVYI DOKUMENT KM",
                    execpublisheddate="2026-12-10T00:00:00", execpublisheddateastext="10/12/2026")
        f = _FalshyvyiHudoc([stara, nova])
        out, err = io.StringIO(), io.StringIO()
        with patch.object(m, "KESH", t), patch.object(m, "zapyt", f), patch.object(m, "INTERVAL", 0), \
                patch.object(m, "onovyty_indeks", lambda *a, **k: str(db)), \
                patch.object(m, "slovnyky", lambda *a, **k: {"exec": {}, "echr": {}}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            m.cmd_vykonannia(SimpleNamespace(zaiava="21722/11", ostanni=8))
        v = out.getvalue() + err.getvalue()
        # HUDOC-EXEC недоступний: стан з індексу з датою і попередженням
        def nedostupno(*a, **k):
            raise SystemExit("HUDOC: HTTP 503")
        out2 = io.StringIO()
        with patch.object(m, "KESH", t), patch.object(m, "zapyt", nedostupno), \
                patch.object(m, "onovyty_indeks", lambda *a, **k: str(db)), \
                patch.object(m, "slovnyky", lambda *a, **k: {"exec": {}, "echr": {}}), \
                contextlib.redirect_stdout(out2), contextlib.redirect_stderr(out2):
            try:
                m.cmd_vykonannia(SimpleNamespace(zaiava="21722/11", ostanni=8))
            except SystemExit as e:
                print(f"SystemExit: {e}", file=out2)
        v2 = out2.getvalue()
    novyi = "NOVYI DOKUMENT KM" in v
    zastarilyi = "2026-11-01" in v2 and "не перевірено" in v2
    return not (novyi and zastarilyi), {"новий документ показано": novyi, "без HUDOC-EXEC — дата індексу і застереження": zastarilyi}


def p15(m):
    """№ 15: справа RUS;UKR, порушення ст. 6 приписано Росії — у вибірці за участю України лишається, у лічбу порушень
    Україною не входить; багатодержавна справа з порушенням Україною — входить."""
    rus = dict(itemid="001-253918", respondent="RUS;UKR", violation="6;6-1", doctype="HEJUD", kpdate="2026-12-08T00:00:00",
               conclusion="Violation of Article 6 - Right to a fair trial (Article 6 - Civil proceedings;Article 6-1 - "
                          "Tribunal established by law) (Russia)")
    ukr2 = dict(itemid="001-X", respondent="RUS;UKR", violation="6;6-1", doctype="HEJUD", kpdate="2020-01-01T00:00:00",
                conclusion="Violation of Article 6 - Right to a fair trial (Article 6-1 - Reasonable time) (Ukraine);"
                           "Violation of Article 3 - Prohibition of torture (Article 3 - Inhuman treatment) (Russia)")
    ukr1 = dict(itemid="001-Y", respondent="UKR", violation="6;6-1", doctype="HEJUD", kpdate="2020-01-01T00:00:00",
                conclusion="Violation of Article 6 - Right to a fair trial (Article 6-1 - Reasonable time)")
    nevyzn = dict(itemid="001-Z", respondent="RUS;UKR", violation="6;6-1", doctype="HEJUD", kpdate="2020-01-01T00:00:00",
                  conclusion="Violation of Article 6 - Right to a fair trial (Article 6-1 - Reasonable time)")
    f = m.filtry(_ns(derzhava="UKR", porushennia="6-1"), {})
    u_vybirtsi = [r["itemid"] for r in (rus, ukr2, ukr1, nevyzn) if m.vidpovidaie(r, f)]
    if not hasattr(m, "zvedennia_porushen"):
        return True, {"у вибірці": u_vybirtsi, "атрибуція порушення": "немає"}
    z = m.zvedennia_porushen([rus, ukr2, ukr1, nevyzn], f)
    ochik = {"tak": ["001-X", "001-Y"], "insha": ["001-253918"], "nevyznacheno": ["001-Z"]}
    return u_vybirtsi != ["001-253918", "001-X", "001-Y", "001-Z"] or {k: sorted(v) for k, v in z.items()} != ochik, \
        {"у вибірці": u_vybirtsi, "зведення": z}


def _pereklad(m, itemid, data, docname, typ="HJUDUKR", ecli=""):
    return m.klasyfikuvaty_pereklad(dict(itemid=itemid, kpdate=data + "T00:00:00", docname=docname, doctype=typ, ecli=ecli))


def _punkt(m, oryh, pereklady, teksty, punkty="1", dumka=False):
    out = io.StringIO()
    with patch.object(m, "metadani_dok", lambda i: oryh), patch.object(m, "ukr_pereklady", lambda **k: pereklady), \
            patch.object(m, "tekst", lambda i: m.rozibraty(teksty[i])), patch.object(m, "nazva_ukr", lambda i: ""), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        m.cmd_punkt(SimpleNamespace(itemid=oryh["itemid"], punkty=punkty, pereklad=True, dumka=dumka))
    return out.getvalue()


def p16(m):
    """№ 16: без ECLI переклад обирається за датою і стадією; кілька перекладів того самого статусу — вибору немає;
    точна перевірка ECLI та itemid у відповідях HUDOC; переклад, доданий після резюме в індексі, знаходиться."""
    import sqlite3
    MJ = "by the Ministry of Justice of Ukraine"
    oryh = dict(itemid="001-115871", kpdate="2013-01-09T00:00:00", doctype="HEJUD", ecli="", appno="21722/11")
    pp = [_pereklad(m, "001-191260", "2018-02-06", f"CASE OF OLEKSANDR VOLKOV v. UKRAINE - [Ukrainian Translation] {MJ}"),
          _pereklad(m, "001-126884", "2013-01-09", "CASE OF OLEKSANDR VOLKOV v. UKRAINE - [Ukrainian Translation] by the COE Human Rights Trust Fund"),
          _pereklad(m, "001-208818", "2013-01-09", f"CASE OF OLEKSANDR VOLKOV v. UKRAINE - [Ukrainian Translation] {MJ}")]
    t = {i: _html("1." + DOVHYI) for i in ("001-115871", "001-191260", "001-126884", "001-208818", "001-208819")}
    v1 = _punkt(m, oryh, pp, t)
    rez = {"вибір без ECLI": re.findall(r"# Переклад: (\S+)", v1)}
    pp2 = pp + [_pereklad(m, "001-208819", "2013-01-09", f"CASE OF OLEKSANDR VOLKOV v. UKRAINE - [Ukrainian Translation] {MJ}")]
    v2 = _punkt(m, oryh, pp2, t)
    rez["два переклади Мін'юсту однієї дати"] = "пару не створено" if "--- укр." not in v2 else "пару створено"
    chuzhyi = dict(itemid="001-999999", ecli="ECLI:CE:ECHR:2013:0109JUD000000011", languageisocode="UKR", appno="1/11",
                   docname="CASE OF Z v. UKRAINE - [Ukrainian Translation] " + MJ, doctype="HJUDUKR", kpdate="2013-01-09T00:00:00")
    with patch.object(m, "onovyty_indeks", lambda *a, **k: None), patch.object(m, "rezultaty", lambda *a, **k: ([chuzhyi], 1)), \
            contextlib.redirect_stderr(io.StringIO()):
        rez["чужий ECLI у відповіді"] = [x["itemid"] for x in m.ukr_pereklady(ecli="ECLI:CE:ECHR:2013:0109JUD002172211")]
        rez["чужий itemid у відповіді"] = (m.metadani_dok("001-115871") or {}).get("itemid")
    with tempfile.TemporaryDirectory() as tt:
        db = pathlib.Path(tt) / "h.sqlite"
        con = sqlite3.connect(db)
        con.execute("CREATE TABLE echr (%s)" % ", ".join(f"{p} TEXT" for p in m.POLIA_ECHR))
        con.execute("INSERT INTO echr (itemid, docname, doctype, appno, ecli, kpdate, languageisocode) VALUES (?,?,?,?,?,?,?)",
                    ("001-300001", "CASE OF Q v. UKRAINE - [Ukrainian Translation] summary by the Supreme Court of Ukraine",
                     "HJUDUKR", "5/20", "ECLI:Q", "2024-01-01T00:00:00", "UKR"))
        con.commit(); con.close()
        novyi = dict(itemid="001-300002", docname="CASE OF Q v. UKRAINE - [Ukrainian Translation] " + MJ, doctype="HJUDUKR",
                     appno="5/20", ecli="ECLI:Q", kpdate="2024-01-01T00:00:00", languageisocode="UKR")
        with patch.object(m, "onovyty_indeks", lambda *a, **k: str(db)), \
                patch.object(m, "rezultaty", lambda *a, **k: ([novyi], 1)), contextlib.redirect_stderr(io.StringIO()):
            rez["переклад після резюме"] = [x["itemid"] for x in m.ukr_pereklady(ecli="ECLI:Q")]
    symptom = (rez["вибір без ECLI"] != ["001-208818"] or rez["два переклади Мін'юсту однієї дати"] != "пару не створено"
               or rez["чужий ECLI у відповіді"] or rez["чужий itemid у відповіді"]
               or "001-300002" not in rez["переклад після резюме"])
    return symptom, rez


def p17b(m):
    """№ 17 (раунд 2): резюме українською й англійською, невідомий заголовок — не повний переклад; справжній — повний."""
    vypadky = {
        "резюме укр.": "CASE [Ukrainian translation] Резюме by Ministry of Justice of Ukraine",
        "резюме англ.": "CASE OF X v. UKRAINE - [Ukrainian Translation] summary by the Supreme Court of Ukraine",
        "без дужок": "CASE OF FÁBIÁN v. HUNGARY",
        "інша мова": "ÜNSAL v. TURKEY - [Turkish Translation] by the Turkish Ministry of Justice",
        "повний": "CASE OF OLEKSANDR VOLKOV v. UKRAINE - [Ukrainian Translation] by the Ministry of Justice of Ukraine",
    }
    r = {k: m.klasyfikuvaty_pereklad(dict(itemid="x", docname=v, kpdate="2020-01-01")) for k, v in vypadky.items()}
    vyd = {k: v.get("vyd") for k, v in r.items()}
    st = {k: v.get("status") for k, v in r.items()}
    symptom = (any(vyd[k] == "повний переклад" for k in ("резюме укр.", "резюме англ.", "без дужок", "інша мова"))
               or vyd["повний"] != "повний переклад" or not st["повний"].startswith("переклад Мін'юсту")
               or any(st[k].startswith("переклад Мін'юсту") for k in ("резюме укр.", "без дужок", "інша мова")))
    return symptom, vyd


def p18b(m):
    """№ 18: окремі думки різних суддів з § 1 — кожна зі своїм перекладом, без перезапису."""
    en = _html("1." + DOVHYI, "2." + DOVHYI, "PARTLY DISSENTING OPINION OF JUDGE ALPHA", "1. Alpha view, which is set out here.",
               "CONCURRING OPINION OF JUDGE BETA", "1. Beta view, which is set out here.")
    uk = _html("1." + DOVHYI, "2." + DOVHYI, "ЧАСТКОВО ОКРЕМА ДУМКА СУДДІ АЛЬФИ", "1. Думка Альфи, викладена тут.",
               "ЗБІЖНА ДУМКА СУДДІ БЕТИ", "1. Думка Бети, викладена тут.")
    oryh = dict(itemid="001-1", kpdate="2020-01-01T00:00:00", doctype="HEJUD", ecli="E", appno="1/20")
    pp = [_pereklad(m, "001-2", "2020-01-01", "CASE - [Ukrainian Translation] by the Ministry of Justice of Ukraine", ecli="E")]
    v = _punkt(m, oryh, pp, {"001-1": en, "001-2": uk}, punkty="1", dumka=True)
    a, b = v.find("Alpha view"), v.find("Beta view")
    ua_a, ua_b = v.find("Думка Альфи"), v.find("Думка Бети")
    dobre = -1 not in (a, b, ua_a, ua_b) and a < ua_a < b < ua_b
    return not dobre, skorotyty(v, 400)


def p18c(m):
    """№ 18: збирач карток (punkty_dlia_tsytaty) не бере пункт із дублем номера."""
    if not hasattr(m, "punkty_dlia_tsytaty"):
        return True, "немає punkty_dlia_tsytaty (збирач карток бере словник за номером)"
    p = m.rozibraty("<p>1. First.</p><p>2. Quoted rule.</p><p>2. Court text.</p><p>3. Next.</p>")
    z, problemy = m.punkty_dlia_tsytaty(p, [2])
    return 2 in z or not problemy, {"текст": z, "проблеми": problemy}


def p36a(m):
    """№ 36: номер § 151, злитий з кінцем § 150 («…).151. Фраза…»), — окремий пункт з позначкою, а не пропуск."""
    abz = [f"{k}." + DOVHYI for k in range(1, 150)]
    abz += ["150. The Court refers to its case-law (see the references above).151. The phrase “established by law” covers "
            "the composition of the bench in each case.", "152." + DOVHYI]
    n = {y["n"]: y for y in _rozbir(m, *abz)}
    p151 = n.get(151, {})
    symptom = 151 not in n or "phrase" in n[150]["tekst"] or not p151.get("pozn")
    return symptom, {"§ 151": skorotyty(p151, 200), "кінець § 150": n[150]["tekst"][-60:]}


def p36b(m):
    """№ 36: зіпсований маркер «216199.» — § 216 з позначкою виправлення, а не мовчазна заміна."""
    abz = [f"{k}." + DOVHYI for k in range(1, 216)] + ["216199." + DOVHYI, "217." + DOVHYI]
    n = {y["n"]: y for y in _rozbir(m, *abz)}
    p216 = n.get(216, {})
    pozn = " ".join(p216.get("pozn") or [])
    return 216 not in n or "216199" not in pozn, {"§ 216": skorotyty(p216, 200)}


PEREVIRKY = [
    (3, "praktyka_poshuk", "номери пунктів «2.1.» і «3.Текст»", p03),
    (10, "lpd", "друге рішення позиції за --sprava", p10),
    (11, "lpd", "суфікс номера справи", p11),
    (17, "hudoc", "резюме кирилицею як повний переклад", p17),
    (18, "hudoc", "дубль номера пункту", p18),
    (26, "punkty", "пропуск номера, CELLAR (старий EUR-Lex)", p26),
    (27, "punkty_iuropa", "пропуск номера, IUROPA", p27),
    (1, "praktyka_poshuk", "дубль ID ЄДРСР у реєстрі ВП ВС", p01),
    ("3б", "praktyka_poshuk", "дата й перелік не стають пунктами", p03b),
    (4, "praktyka_poshuk", "лічильники і неповний перегляд", p04),
    (5, "praktyka_poshuk", "HTML замість файла", p05),
    ("6б", "praktyka_poshuk", "--qual «п. 1» проти «п. 19»", p06b),
    (12, "lpd", "склад рішення і рівень позиції", p12),
    (13, "lpd", "недатований відступ — акт «ймовірно»", p13),
    (14, "lpd", "--dajdzhesty з --sprava", p14),
    (15, "hudoc", "держава порушення у багатодержавній справі", p15),
    (16, "hudoc", "вибір перекладу того самого акта; точні ECLI та itemid", p16),
    ("17б", "hudoc", "резюме укр./англ., невідомий заголовок, повний переклад", p17b),
    ("18б", "hudoc", "окремі думки різних суддів з § 1", p18b),
    ("18в", "hudoc", "збирач карток і дубль номера", p18c),
    (20, "hudoc", "10 001 запис за добу, запис без дати, дубль + пропуск", p20),
    ("21а", "hudoc", "тезаурус понад 60 кодів", p21a),
    ("21б", "hudoc", "--limit після точного фільтра", p21b),
    ("21в", "hudoc", "порожній розбір у кеші", p21c),
    ("21г", "hudoc", "стан виконання: новіші документи й дата стану", p21d),
    ("36а", "hudoc", "злитий § 151", p36a),
    ("36б", "hudoc", "зіпсований маркер § 216", p36b),
]


def lichba_06(korin):
    """№ 6: скільки рядків реєстру ВРП фільтр «п. 1» підрядком бере зайво — сирий CSV і після виключень скрипта."""
    kandydaty = sorted((korin / "06_indeksy_i_dobirky").glob("Реєстр_рішень*.csv")) + \
        sorted((korin / "03_kod" / "sdi-tools").glob("Реєстр_рішень*.csv"))
    if not kandydaty:
        return None
    with kandydaty[0].open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    rez = []
    for etap in ("сирий CSV", "після виключень"):
        if etap != "сирий CSV":
            rows = [x for x in rows if not re.search("окремі|прокурор", x.get("folder", ""), re.I)]
        staryi = {i for i, x in enumerate(rows) if "п. 1" in (x.get("qual_106") or "")}
        novyi = {i for i, x in enumerate(rows) if any(k.strip() == "п. 1" or k.strip().startswith("п. 1 ")
                                                      for k in (x.get("qual_106") or "").split(";"))}
        rez.append({"etap": etap, "riadkiv": len(rows), "pidriadok": len(staryi), "tochnyi_kod": len(novyi),
                    "zaivi": len(staryi - novyi)})
    return {"fail": kandydaty[0].name, "etapy": rez}


def lichba_01(korin):
    """№ 1: дублі ID ЄДРСР у реєстрі ВП ВС пакета (рядків, різних ID, ID у кількох рядках)."""
    kandydaty = sorted((korin / "06_indeksy_i_dobirky").glob("Реєстр_постанов_ВП_ВС*.csv"))
    if not kandydaty:
        return None
    with kandydaty[0].open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    ids = [x.get("edrsr") or "" for x in rows if x.get("edrsr")]
    dubli = sorted({i for i in ids if ids.count(i) > 1})
    return {"fail": kandydaty[0].name, "riadkiv": len(rows), "id": len(set(ids)), "dubli": dubli}


def vykonaty(korin):
    kod = korin / "03_kod"
    moduli, prychyny = {}, {}
    for imia, rel in MODULI.items():
        moduli[imia], prychyny[imia] = zavantazhyty(imia, kod / rel)
    rez = []
    for n, mod, opys, f in PEREVIRKY:
        if moduli[mod] is None:
            rez.append({"n": n, "opys": opys, "stan": "не перевірено", "vyvid": prychyny[mod]})
            continue
        try:
            symptom, vyvid = f(moduli[mod])
            rez.append({"n": n, "opys": opys, "stan": "симптом" if symptom else "симптому немає",
                        "vyvid": skorotyty(vyvid)})
        except Exception as e:  # noqa: BLE001 — змінений інтерфейс функції: перевірку адаптувати, дані не змінювати
            rez.append({"n": n, "opys": opys, "stan": "не перевірено",
                        "vyvid": f"помилка виклику: {type(e).__name__}: {e} (інтерфейс змінено? адаптувати виклик)"})
    l06 = lichba_06(korin)
    if l06 is not None:
        l06["n1"] = lichba_01(korin)
    return rez, l06


def markdown(rez, l06):
    r = [f"Контроль симптомів (`audyt_kontrol_praktyky.py` {VERSION}): штучні приклади аудитора на коді цього пакета. "
         "«Симптому немає» не доводить правильності нового результату — дивіться вивід.", "",
         "| № | Перевірка | Стан | Вивід |", "|---|---|---|---|"]
    for x in rez:
        r.append(f"| {x['n']} | {x['opys']} | {x['stan']} | {x['vyvid'].replace('|', '¦')} |")
    if l06:
        r += ["", f"№ 6, фільтр «п. 1» (`{l06['fail']}`): "
              + "; ".join(f"{e['etap']} — рядків {e['riadkiv']}, підрядком {e['pidriadok']}, точним кодом "
                          f"{e['tochnyi_kod']}, зайвих {e['zaivi']}" for e in l06["etapy"]) + "."]
    else:
        r += ["", "№ 6: реєстру рішень ВРП у пакеті немає — лічбу не виконано."]
    n1 = (l06 or {}).get("n1")
    if n1:
        r += ["", f"№ 1, реєстр ВП ВС (`{n1['fail']}`): рядків {n1['riadkiv']}, різних ID ЄДРСР {n1['id']}, "
              + (f"ID у кількох рядках: {', '.join(n1['dubli'])}." if n1["dubli"] else "дублів ID немає.")]
    elif l06 is not None:
        r += ["", "№ 1: реєстру постанов ВП ВС у пакеті немає — лічбу дублів не виконано."]
    return "\n".join(r)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("paket", help="тека розпакованого пакета аудиту (з 03_kod/)")
    ap.add_argument("--md", help="записати таблицю Markdown у файл")
    ap.add_argument("--json", help="записати результат JSON у файл")
    a = ap.parse_args()
    korin = pathlib.Path(a.paket).resolve()
    if not (korin / "03_kod").is_dir():
        print(f"Немає теки 03_kod у {korin}", file=sys.stderr)
        return 2
    rez, l06 = vykonaty(korin)
    md = markdown(rez, l06)
    print(md)
    if a.md:
        pathlib.Path(a.md).write_text(md + "\n", encoding="utf-8")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps({"versiia": VERSION, "perevirky": rez, "n6": l06},
                                                   ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if all(x["stan"] == "симптому немає" for x in rez) else 1


if __name__ == "__main__":
    sys.exit(main())
