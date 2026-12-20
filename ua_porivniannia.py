#!/usr/bin/env python3
"""Порівняння двох збірок ua/dani.json за id (аудит Judex, раунди 2–3, § 5 і В).

Автор: В'ячеслав Плескач. Версія 1.1 (20.12.2026, раунд 3): унікальність id в обох входах перевіряється до побудови
словників; ціль перенаправлення має бути в «після»; для злиття (dia obiednaty) — множини позицій, тем і результатів
джерела мають зберегтися в цілі; довгі поля (rez, poz, t) порівнюються за хешем. Будь-яке порушення — код 2.
Версія 1.0 (20.12.2026).

  python3 -I ua_porivniannia.py <до.json> <після.json> --out porivniannia.csv [--perenapr perenapravlennia.json]
                                [--kheshi kheshi.csv]

Вихід — CSV (id;zmina;pole;do;pislia) без назв і текстів (довгі поля — 12 знаків SHA-256) і підсумок у stdout.
--kheshi — хеші позицій (poz), результатів (rz, osoby, stj) і назви (t) кожного запису «після» за id.
Коди: 0 — порушень немає; 2 — зникнення без перенаправлення, відсутня ціль, повтор id, втрата при злитті.
"""
import argparse, collections, csv, hashlib, json, sys

POLIA = ("o", "d", "n", "v", "rs", "stj", "stjd", "rpd", "zm", "pt", "ptd", "vrp", "vp", "dp", "dpx", "vpx", "dod", "zg", "pred",
         "kv", "kvz", "kvn", "kvr", "kvd", "dv", "tm", "rz", "osoby", "lan", "a", "hcj", "hcjf", "edrsr")
KHESH = ("rez", "poz", "t")             # порівнюються за хешем, щоб у звіті не було тексту


def kh(v):
    return hashlib.sha256(json.dumps(v, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12] if v else ""


def zn(v):
    if isinstance(v, list):
        return "|".join(json.dumps(x, ensure_ascii=False, sort_keys=True) if isinstance(x, dict) else str(x) for x in v)
    return "" if v is None else str(v)


def zavantazhyty(p, problemy, nazva):
    recs = json.load(open(p, encoding="utf-8"))["rishennia"]
    dubli = [i for i, n in collections.Counter(r["id"] for r in recs).items() if n > 1]
    if dubli:
        problemy.append(f"повтор id у «{nazva}»: {dubli[:10]}")
    return {r["id"]: r for r in recs}


def mnozhyna(r, k):
    return {json.dumps(x, ensure_ascii=False, sort_keys=True) for x in r.get(k) or []}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("do")
    ap.add_argument("pislia")
    ap.add_argument("--out", required=True)
    ap.add_argument("--perenapr", default="", help="perenapravlennia.json збірки «після»")
    ap.add_argument("--kheshi", default="", help="CSV хешів позицій і результатів за id («після»)")
    a = ap.parse_args()
    problemy = []
    A = zavantazhyty(a.do, problemy, "до")
    B = zavantazhyty(a.pislia, problemy, "після")
    per = json.load(open(a.perenapr, encoding="utf-8")).get("perenapravlennia", {}) if a.perenapr else {}
    rows, st = [], collections.Counter()
    for i, v in sorted(per.items()):
        if v.get("do") not in B:
            problemy.append(f"ціль перенаправлення {i} → {v.get('do')} відсутня в «після»")
        if i in B:
            problemy.append(f"перенаправлений запис {i} усе ще активний")
    for i in sorted(set(A) | set(B)):
        if i not in B:
            if i in per:
                rows.append((i, "перенаправлено", "do", "", per[i]["do"])); st["перенаправлено"] += 1
                t = B.get(per[i]["do"])
                if t and per[i].get("dia") == "obiednaty":
                    for k in ("poz", "tm", "rz"):
                        vtr = mnozhyna(A[i], k) - mnozhyna(t, k)
                        if vtr:
                            problemy.append(f"злиття {i} → {t['id']}: втрачено {k} — {len(vtr)}")
                            rows.append((i, "втрата при злитті", k, str(len(vtr)), ""))
            else:
                rows.append((i, "зник", "", "", "")); st["зник"] += 1
                problemy.append(f"зник без перенаправлення: {i}")
            continue
        if i not in A:
            rows.append((i, "новий", "", "", "")); st["новий"] += 1
            continue
        for k in POLIA + KHESH:
            x, y = (kh(A[i].get(k)), kh(B[i].get(k))) if k in KHESH else (zn(A[i].get(k)), zn(B[i].get(k)))
            if x != y:
                rows.append((i, "змінено", k, x, y)); st[f"поле {k}"] += 1
    with open(a.out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id", "zmina", "pole", "do", "pislia"])
        w.writerows(rows)
    if a.kheshi:
        with open(a.kheshi, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["id", "poz", "rz", "osoby", "stj", "t"])
            for i in sorted(B):
                w.writerow([i] + [kh(B[i].get(k)) for k in ("poz", "rz", "osoby", "stj", "t")])
    kilk = lambda D: dict(sorted(collections.Counter(r["o"] for r in D.values()).items()))
    print(f"до: {len(A)} {kilk(A)}; після: {len(B)} {kilk(B)}")
    print("зміни:", dict(sorted(st.items())))
    if problemy:
        print("ПОМИЛКА:", "; ".join(problemy[:20]))
        sys.exit(2)


if __name__ == "__main__":
    main()
