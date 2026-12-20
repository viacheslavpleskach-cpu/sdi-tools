#!/usr/bin/env python3
"""Контроль відомих симптомів у коді скілів практики на пакеті зовнішнього аудиту.

Автор: В'ячеслав Плескач. Версія 1.0.0 (20.12.2026). Основа — скрипт verify.py аудитора (аудит «Судова практика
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
  6  (лише лічба) фільтр «п. 1» підрядком проти точного коду — сирий CSV і після виключень.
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

VERSION = "1.0.0"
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


PEREVIRKY = [
    (3, "praktyka_poshuk", "номери пунктів «2.1.» і «3.Текст»", p03),
    (10, "lpd", "друге рішення позиції за --sprava", p10),
    (11, "lpd", "суфікс номера справи", p11),
    (17, "hudoc", "резюме кирилицею як повний переклад", p17),
    (18, "hudoc", "дубль номера пункту", p18),
    (26, "punkty", "пропуск номера, CELLAR (старий EUR-Lex)", p26),
    (27, "punkty_iuropa", "пропуск номера, IUROPA", p27),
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
    return rez, lichba_06(korin)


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
