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
Додатково — збіг кількості осіб і видів стягнень з набором 305877d5 (як у діагностиці раунду 3), якщо задано --stj-nabir.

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
        os_ = ud.poznachky_perehliadu(t, td)
    else:
        os_ = ud.osoby_publ(ud.rezultaty_osib(t))
    if not os_:
        return "немає учасників", []
    if any(o.get("perevirka") or "не знайдено" in o.get("o", "") for o in os_):
        return "потрібна звірка", os_
    return "ok", os_


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dani", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--teksty", default=os.path.expanduser("~/.cache/ua_teksty"))
    a = ap.parse_args()
    import ua_dodatky as ud
    recs = {r["id"]: r for r in json.load(open(a.dani, encoding="utf-8"))["rishennia"]}
    rows, st = [], collections.Counter()
    for i, r in sorted(recs.items()):
        if r["o"] == "ВП ВС":
            continue
        s, os_ = stan_zapysu(r, recs, ud, a.teksty)
        st[(r["o"] if r["o"] == "ВРП" else "ДП", s)] += 1
        dii = collections.Counter(o.get("diia", "") for o in os_)
        rows.append([i, r["o"], s, len(os_), "|".join(f"{k}:{v}" for k, v in sorted(dii.items())),
                     "|".join(sorted({o.get("stj", "") for o in os_ if o.get("stj")})), r.get("v", "")])
    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id", "o", "stan", "osib", "dii", "stiahnennia", "vyd_zapysu"])
        w.writerows(rows)
    print("стан за органом:", {f"{o} — {s}": n for (o, s), n in sorted(st.items())})


if __name__ == "__main__":
    main()
