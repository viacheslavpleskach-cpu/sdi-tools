#!/usr/bin/env python3
"""Контроль відомих симптомів у коді скілів практики на пакеті зовнішнього аудиту.

Автор: В'ячеслав Плескач. Версія 1.1.0 (20.12.2026): перевірки етапу 2 плану виправлень — № 1, 3б, 4, 5, 6 (praktyka_poshuk),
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

VERSION = "1.1.0"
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
