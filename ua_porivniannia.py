#!/usr/bin/env python3
"""Порівняння двох збірок ua/dani.json за id (аудит Judex, раунди 2–3, § 5 і В).

Автор: В'ячеслав Плескач. Версія 1.2 (20.12.2026, раунд 5): поля pred_org, predu, predd, kvnv, kvnr, kvnn, pr, s, t (хеш);
метадані (meta без onovleno) — рядки з id «meta»; окрема різниця таблиць перенаправлень (--perenapr-do → --out-perenapr);
контроль історичних адрес проти живого знімка (--zhyvyi: кожен id знімка — активний у «після» або в таблиці перенаправлень
з ціллю в «після»; --stari-adresy: незалежний перелік старих адрес, кожна — у таблиці з ціллю в «після»); хеші входів і
фактичний фільтр лічильника вкладки (o ≠ «ВП ВС» або pt = «по суті») для «до» і «після».
Версія 1.1 (20.12.2026, раунд 3): унікальність id в обох входах перевіряється до побудови
словників; ціль перенаправлення має бути в «після»; для злиття (dia obiednaty) — множини позицій, тем і результатів
джерела мають зберегтися в цілі; довгі поля (rez, poz, t) порівнюються за хешем. Будь-яке порушення — код 2.
Версія 1.0 (20.12.2026).

  python3 -I ua_porivniannia.py <до.json> <після.json> --out porivniannia.csv [--perenapr perenapravlennia.json]
                                [--kheshi kheshi.csv]

Вихід — CSV (id;zmina;pole;do;pislia) без назв і текстів (довгі поля — 12 знаків SHA-256) і підсумок у stdout.
--kheshi — хеші позицій (poz), результатів (rz, osoby, stj) і назви (t) кожного запису «після» за id.
Коди: 0 — порушень немає; 2 — зникнення без перенаправлення, відсутня ціль, повтор id, втрата при злитті.
"""
import argparse, collections, csv, hashlib, json, os, sys

POLIA = ("o", "d", "n", "v", "rs", "stj", "stjd", "rpd", "zm", "pt", "ptd", "vrp", "vp", "dp", "dpn", "dpx", "vpx", "dod", "zg", "pred",
         "pred_org", "predu", "predd", "kv", "kvz", "kvn", "kvnv", "kvnr", "kvnn", "kvr", "kvd", "dv", "tm", "rz", "osoby", "lan", "a",
         "hcj", "hcjf", "edrsr", "pr", "s", "od", "povt")
KHESH = ("rez", "poz", "t")             # порівнюються за хешем, щоб у звіті не було тексту


def kh(v):
    return hashlib.sha256(json.dumps(v, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12] if v else ""


def zn(v):
    if isinstance(v, list):
        return "|".join(json.dumps(x, ensure_ascii=False, sort_keys=True) if isinstance(x, dict) else str(x) for x in v)
    return "" if v is None else str(v)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def lichylnyk(D):
    """Фактичний фільтр основного лічильника вкладки (tabs.js, countIf): o ≠ «ВП ВС» або pt = «по суті»."""
    return sum(1 for r in D.values() if r.get("o") != "ВП ВС" or r.get("pt") == "по суті")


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
    ap.add_argument("--perenapr-do", default="", help="perenapravlennia.json збірки «до» (для різниці таблиць)")
    ap.add_argument("--out-perenapr", default="", help="CSV різниці таблиць перенаправлень (стара адреса;zmina;do;pislia)")
    ap.add_argument("--zhyvyi", default="", help="живий знімок ua/dani.json: кожен його id має лишитися досяжним")
    ap.add_argument("--stari-adresy", default="", help="файл: незалежний перелік старих адрес (по одній у рядку)")
    a = ap.parse_args()
    problemy = []
    A = zavantazhyty(a.do, problemy, "до")
    B = zavantazhyty(a.pislia, problemy, "після")
    per = json.load(open(a.perenapr, encoding="utf-8")).get("perenapravlennia", {}) if a.perenapr else {}
    rows, st = [], collections.Counter()
    # метадані (без технічної дати)
    mA = {k: v for k, v in (json.load(open(a.do, encoding="utf-8")).get("meta") or {}).items() if k != "onovleno"}
    mB = {k: v for k, v in (json.load(open(a.pislia, encoding="utf-8")).get("meta") or {}).items() if k != "onovleno"}
    for k in sorted(set(mA) | set(mB)):
        if mA.get(k) != mB.get(k):
            rows.append(("meta", "змінено", k, kh(mA.get(k)), kh(mB.get(k)))); st["meta"] += 1
    # таблиці перенаправлень — окремо
    if a.perenapr_do or a.out_perenapr:
        pA = json.load(open(a.perenapr_do, encoding="utf-8")).get("perenapravlennia", {}) if a.perenapr_do and os.path.exists(a.perenapr_do) else {}
        rp = []
        for i in sorted(set(pA) | set(per)):
            x, y = pA.get(i), per.get(i)
            if x and not y:
                rp.append((i, "вилучено", json.dumps(x, ensure_ascii=False, sort_keys=True), ""))
                problemy.append(f"таблиця перенаправлень: втрачено історичну адресу {i}")
            elif y and not x:
                rp.append((i, "нове", "", json.dumps(y, ensure_ascii=False, sort_keys=True)))
            elif x != y:
                for k in sorted(set(x) | set(y)):
                    if x.get(k) != y.get(k):
                        rp.append((i, f"змінено {k}", str(x.get(k, "")), str(y.get(k, ""))))
                if (x.get("do"), x.get("dia")) != (y.get("do"), y.get("dia")):
                    problemy.append(f"таблиця перенаправлень: змінено ціль чи дію {i}")
        st["перенаправлення: різниця"] = len(rp)
        if a.out_perenapr:
            with open(a.out_perenapr, "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f, delimiter=";"); w.writerow(["id", "zmina", "do", "pislia"]); w.writerows(rp)
    # історичні адреси проти живого знімка й незалежного переліку
    if a.zhyvyi:
        Z = {r["id"] for r in json.load(open(a.zhyvyi, encoding="utf-8"))["rishennia"]}
        nedos = sorted(i for i in Z if i not in B and not (i in per and per[i].get("do") in B))
        if nedos:
            problemy.append(f"живий знімок: недосяжні адреси {nedos[:10]} (усього {len(nedos)})")
        st["живий знімок: адрес"] = len(Z); st["живий знімок: через перенаправлення"] = sum(1 for i in Z if i not in B and i in per)
    if a.stari_adresy:
        sa = [l.strip() for l in open(a.stari_adresy, encoding="utf-8") if l.strip() and not l.startswith("#")]
        nema = [i for i in sa if not (i in per and per[i].get("do") in B and i not in B)]
        if nema:
            problemy.append(f"старі адреси без чинного перенаправлення: {nema}")
        st["старі адреси з переліку"] = len(sa)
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
        if i not in A:             # новий акт — усі службові поля (довгі — хешем), щоб було видно, з чим він з'явився
            rows.append((i, "новий", "", "", "")); st["новий"] += 1
            for k in sorted(set(B[i]) - {"id"}):
                rows.append((i, "новий: поле", k, "", kh(B[i][k]) if k in KHESH else zn(B[i][k])))
            continue
        for k in POLIA + KHESH + tuple(sorted((set(A[i]) | set(B[i])) - set(POLIA) - set(KHESH) - {"id"})):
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
    print(f"входи: до {sha(a.do)[:16]}, після {sha(a.pislia)[:16]}" + (f", перенаправлення {sha(a.perenapr)[:16]}" if a.perenapr else "")
          + (f", перенаправлення «до» {sha(a.perenapr_do)[:16]}" if a.perenapr_do and os.path.exists(a.perenapr_do) else ""))
    print(f"до: {len(A)} {kilk(A)}; після: {len(B)} {kilk(B)}")
    print(f"фактичний фільтр лічильника (o ≠ «ВП ВС» або pt = «по суті»): до {lichylnyk(A)}, після {lichylnyk(B)}")
    print("зміни:", dict(sorted(st.items())))
    if problemy:
        print("ПОМИЛКА:", "; ".join(problemy[:20]))
        sys.exit(2)


if __name__ == "__main__":
    main()
