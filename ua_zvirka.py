#!/usr/bin/env python3
"""Звірка української вкладки Judex з відкритими даними ВРП (аудит Judex, другий раунд, § 1 і 5, п. 1).

Автор: В'ячеслав Плескач. Версія 1.0 (20.12.2026).

  python3 -I ua_zvirka.py stiahnennia --dani ua/dani.json --out zvirka_DP.csv
      записи ДП вкладки × набір 305877d5 «Притягнення до дисциплінарної відповідальності» за номером рішення
      (без урахування регістру: у наборі «1470/1ДП/15-20») і датою → статус:
        1. збіг видів · 2. вид різниться · 3. стягнення лише на вкладці · 4. стягнення лише в наборі · 5. немає в обох
  python3 -I ua_zvirka.py propusky --propusky missing.csv --out propusky_etapy.csv
      номери рішень, яких немає на вкладці → на якому етапі втрачено: реєстр рішень ВРП (Реєстр_рішень_ВРП.csv),
      набір 16a4fb23 (його межі й дні голосувань), переліки 04ccf0ad; без імен.

Вихід — лише id, дати, номери й види стягнень (без назв і імен). Кеш наборів — ~/.cache/vrp_od (vrp_vidkryti_dani.py).
"""
import argparse, collections, csv, json, os, sys, types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ua_dysc as U                 # noqa: E402
import vrp_vidkryti_dani as vod     # noqa: E402


def n_bez_reg(n):
    return U.nnum(n).lower()


def cmd_stiahnennia(a):
    rec = [r for r in json.load(open(a.dani, encoding="utf-8"))["rishennia"] if r["o"] in ("1дп", "2дп", "3дп")]
    nab, data_nab = U.stiahnennia_naboru(False)
    if nab is None:
        sys.exit("набір 305877d5 недоступний")
    nab_l = collections.defaultdict(list)
    for n, zz in nab.items():
        nab_l[n.lower()] += zz
    st, rows = collections.Counter(), []
    for r in sorted(rec, key=lambda r: r["id"]):
        zz = [k for d, k in nab_l.get(n_bez_reg(r["n"]), []) if not r.get("d") or not d or d == r["d"]]
        j, o = list(dict.fromkeys(r.get("stj") or [])), list(dict.fromkeys(zz))
        s = ("1. збіг видів" if j and o and set(j) == set(o) else "2. вид різниться" if j and o
             else "3. стягнення лише на вкладці" if j else "4. стягнення лише в наборі" if o else "5. немає в обох")
        st[s] += 1
        rows.append([r["id"], r.get("d", ""), s, "|".join(j), "|".join(o), len(zz), r.get("stjd", "")])
    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id", "data", "status", "stj_vkladka", "stj_nabir", "riadkiv_naboru", "stjd"])
        w.writerows(rows)
    print(f"записів ДП: {len(rec)}; набір 305877d5 оновлено {data_nab}; " + "; ".join(f"{k}: {v}" for k, v in sorted(st.items())))


def cmd_propusky(a):
    na = types.SimpleNamespace(onovyty=False)
    reg = {U.nnum(x["number"]).lower() for x in csv.DictReader(open(os.path.join(HERE, "Реєстр_рішень_ВРП.csv"), encoding="utf-8-sig"))}
    nabir = vod.load_json(na)
    js = {U.nnum(x["decisionNum"]).lower(): x.get("day") for x in nabir}
    dni = {x["day"] for x in nabir if x.get("day")}
    do = max(dni)
    xl = set()
    for x in vod.xlsx_lists(na, single=False):
        xl.add(U.nnum(x.get("number")).lower())
    rows = []
    for x in csv.DictReader(open(a.propusky, encoding="utf-8-sig"), delimiter=";"):
        n, d = x[list(x)[0]].strip(), x[list(x)[1]].strip()
        k = U.nnum(n).lower()
        if k in reg:
            etap = "є в реєстрі рішень ВРП — втрачено в конвеєрі (перевірити фільтри ua_dysc.py)"
        elif k in js:
            etap = "є в наборі 16a4fb23, немає в реєстрі — мав додатися кроком «з набору» (перевірити merit())"
        elif k in xl:
            etap = "є в переліках 04ccf0ad, немає в реєстрі — перевірити реєстр"
        elif d and d > do:
            etap = f"дата після останнього дня набору 16a4fb23 ({do}) — ще не надійшло у відкриті дані"
        elif d and d not in dni:
            etap = f"дня {d} у наборі 16a4fb23 немає (прогалина джерела; останній день {do})"
        else:
            etap = f"номера немає в наборі 16a4fb23, хоча день {d} у ньому є (прогалина джерела)"
        rows.append([n, d, etap])
    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["nomer", "data", "etap"])
        w.writerows(rows)
    print(collections.Counter(r[2].split(" (")[0].split(" — ")[0] for r in rows))


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("stiahnennia"); p.add_argument("--dani", required=True); p.add_argument("--out", required=True)
    p = sp.add_parser("propusky"); p.add_argument("--propusky", required=True); p.add_argument("--out", required=True)
    a = ap.parse_args()
    {"stiahnennia": cmd_stiahnennia, "propusky": cmd_propusky}[a.cmd](a)


if __name__ == "__main__":
    main()
