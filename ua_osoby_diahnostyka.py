#!/usr/bin/env python3
"""Діагностика покриття результатів за особами (osoby) на всьому корпусі ДП і ВРП — лише для звіту, не для публікації.

Автор: В'ячеслав Плескач. Версія 1.0 (20.12.2026, аудит Judex, раунд 5, § 4 висновку раунду 4). Для кожного запису ДП і
ВРП ua/dani.json — стан і причина, без імен (лише лічильники й позначки «суддя N»):
  ok                       — особи визначено, неоднозначностей немає;
  потрібна звірка          — є особа з позначкою perevirka (можливий збіг осіб) або «суддя (не знайдено в рішенні ДП)»;
  немає тексту             — тексту рішення немає ні на Диску, ні в наборі 16a4fb23;
  немає учасників          — текст є, але в резолютивній частині осіб не знайдено;
  ВРП: немає зв'язку з ДП  — для перегляду потрібен текст рішення палати, а зв'язку dp немає;
  ВРП: немає тексту ДП     — зв'язок є, тексту рішення палати немає.
Додатково — збіг кількості осіб і видів стягнень з набором 305877d5 (як у діагностиці раунду 3), якщо задано --stj-nabir (CSV звірки ua_zvirka.py stiahnennia).

  python3 -I ua_osoby_diahnostyka.py --dani <ua/dani.json> --out diahnostyka.csv [--teksty ~/.cache/ua_teksty]
"""
import argparse, collections, csv, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def stan_zapysu(r, recs, ud, teksty):
    t = ud.tekst(r, teksty)
    if not t:
        return "немає тексту", []
    if r["o"] == "ВРП":
        dp = recs.get(r.get("dp") or "")
        if not dp:
            return "ВРП: немає зв'язку з ДП", []
        td = ud.tekst(dp, teksty)
        if not td:
            return "ВРП: немає тексту ДП", []
        os_ = ud.poznachky_perehliadu(t, td, *([True] if dp.get("vo") else []))
    else:
        os_ = ud.osoby_publ(ud.rezultaty_osib(t, *([True] if r.get("vo") else [])))
    if not os_:
        return "немає учасників", []
    if any(o.get("perevirka") or "не знайдено" in o.get("o", "") for o in os_):
        return "потрібна звірка", os_
    return "ok", os_


def read_reference(path):
    refs = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        src = csv.DictReader(f, delimiter=";")
        if not {"id", "data", "riadkiv_naboru", "stj_nabir"} <= set(src.fieldnames or []):
            raise ValueError("потрібен CSV ua_zvirka.py stiahnennia")
        for x in src:
            key = x["id"]
            if not key or key in refs or not (x["riadkiv_naboru"] or "").isdecimal():
                raise ValueError("некоректний ID, повтор або кількість рядків")
            refs[key] = x
    return refs


def compare_reference(r, status, persons, refs):
    if r["o"] == "ВРП":
        return ["не застосовується", "", ""]
    ref = refs.get(r["id"])
    if not ref:
        return ["немає ID у звірці", "", ""]
    if not ref["data"] or ref["data"] != r.get("d"):
        return ["перевірити дату", "", ""]
    if status != "ok":
        return ["не перевірено", "", ""]
    items = [x for x in persons if x.get("stj")]
    expected = int(ref["riadkiv_naboru"])
    actual = {x["stj"] for x in items}
    kinds = set(filter(None, ref["stj_nabir"].split("|")))
    same = len(items) == expected and actual == kinds and bool(expected) == bool(kinds)
    if any((x.get("diia") == "притягнення") != bool(x.get("stj")) for x in persons):
        same = False
    return ["збіг" if same else "розбіжність", len(items), expected]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dani", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--teksty", default=os.path.expanduser("~/.cache/ua_teksty"))
    ap.add_argument("--stj-nabir", help="CSV ua_zvirka.py stiahnennia, роздільник ;")
    a = ap.parse_args()
    refs = read_reference(a.stj_nabir) if a.stj_nabir else None
    import ua_dodatky as ud
    with open(a.dani, encoding="utf-8") as f:
        raw = json.load(f)["rishennia"]
    recs = {r["id"]: r for r in raw}
    if len(recs) != len(raw):
        sys.exit("повтор ID у вхідних даних")
    rows, st = [], collections.Counter()
    for i, r in sorted(recs.items()):
        if r["o"] == "ВП ВС":
            continue
        s, os_ = stan_zapysu(r, recs, ud, a.teksty)
        st[(r["o"] if r["o"] == "ВРП" else "ДП", s)] += 1
        dii = collections.Counter(o.get("diia", "") for o in os_)
        rows.append([i, r["o"], s, len(os_), "|".join(f"{k}:{v}" for k, v in sorted(dii.items())),
                     "|".join(sorted({o.get("stj", "") for o in os_ if o.get("stj")})), r.get("v", "")])
        if refs is not None:
            rows[-1].extend(compare_reference(r, s, os_, refs))
    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id", "o", "stan", "osib", "dii", "stiahnennia", "vyd_zapysu"] + (["zvirka_stj", "osib_zi_stj", "riadkiv_naboru"] if refs is not None else []))
        w.writerows(rows)
    print("стан за органом:", {f"{o} — {s}": n for (o, s), n in sorted(st.items())})


if __name__ == "__main__":
    main()
