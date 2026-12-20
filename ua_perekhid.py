#!/usr/bin/env python3
"""Одноразовий перехід ua/dodatky.json від незміненої бази до стадій кваліфікації (kvs) і результатів за особами (osoby).

Автор: В'ячеслав Плескач. Версія 1.0 (20.12.2026, аудит Judex, раунд 5, § 3.1 висновку раунду 4). Штатний ланцюг
(ua_sait.py zbir) викликає ua_dodatky.py kvalifikatsii без --usi — старі записи з kv він не перераховує; osoby — лише для
нових записів. Тож стадії для вже опублікованих записів і osoby для погодженого переліку актів з'являються лише через цей
перехід — один раз, під контролем хешів:

  1. SHA-256 вхідного dodatky.json має дорівнювати --khesh (інакше база змінилася — код 2, нічого не записано);
  2. резервна копія входу — <rezerv>/dodatky_do_perekhodu_<16 знаків хешу>.json (хеш копії звіряється);
  3. кваліфікація за стадіями (kvalifikatsii --usi) для всіх записів ДП і ВРП з текстом; записи без тексту не змінюються;
  4. osoby — лише для id з --osoby-id (рядок «id» у файлі; масово не публікувати — висновок раунду 4, § 4);
  5. результат — у --out (атомарно), маніфест <rezerv>/perekhid_<16 знаків хешу>.json: хеші до й після, кількості,
     записи без тексту, зміни kv (підстави відкриття) у порівнянні з базою.
Повторний запуск з тим самим входом, коли маніфест уже є й --out має записаний у ньому хеш, нічого не робить (код 0).

  python3 -I ua_perekhid.py --dani <ua/dani.json> --dodatky <база dodatky.json> --khesh <sha256> --out <новий dodatky.json>
         --rezerv <тека> --osoby-id <файл зі списком id> [--teksty ~/.cache/ua_teksty]
Коди: 0 — гаразд (або вже виконано); 2 — хеш входу не збігся, резервна копія не підтвердилась чи --out уже інший.
"""
import argparse, datetime as dt, hashlib, json, os, shutil, sys, tempfile, types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dani", required=True)
    ap.add_argument("--dodatky", required=True)
    ap.add_argument("--khesh", required=True, help="очікуваний SHA-256 вхідного dodatky.json (повний, 64 знаки)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--rezerv", required=True)
    ap.add_argument("--osoby-id", required=True, help="файл: по одному id у рядку (або JSON-об'єкт з ключем osoby)")
    ap.add_argument("--teksty", default=os.path.expanduser("~/.cache/ua_teksty"))
    a = ap.parse_args()
    import ua_dodatky as ud

    kh = sha(a.dodatky)
    if kh != a.khesh.lower():
        print(f"ПЕРЕХІД НЕ ВИКОНАНО: SHA-256 входу {kh[:16]}… ≠ очікуваного {a.khesh[:16]}… — база змінилася"); sys.exit(2)
    os.makedirs(a.rezerv, exist_ok=True)
    man_p = os.path.join(a.rezerv, f"perekhid_{kh[:16]}.json")
    if os.path.exists(man_p):
        man = json.load(open(man_p, encoding="utf-8"))
        if os.path.exists(a.out) and sha(a.out) == man["pislia"]:
            print(f"Перехід уже виконано ({man['data']}): {man_p}; --out має той самий хеш — нічого не змінюю"); return
        if os.path.exists(a.out):
            print(f"ПЕРЕХІД НЕ ВИКОНАНО: маніфест {man_p} є, але --out має інший хеш — перевірте вручну"); sys.exit(2)
    rez = os.path.join(a.rezerv, f"dodatky_do_perekhodu_{kh[:16]}.json")
    shutil.copyfile(a.dodatky, rez)
    if sha(rez) != kh:
        print("ПЕРЕХІД НЕ ВИКОНАНО: резервна копія не збіглася з входом"); sys.exit(2)

    if a.osoby_id.endswith(".json"):
        ids = sorted(json.load(open(a.osoby_id, encoding="utf-8")).get("osoby", {}))
    else:
        ids = [l.strip() for l in open(a.osoby_id, encoding="utf-8") if l.strip() and not l.startswith("#")]
    baza = json.load(open(a.dodatky, encoding="utf-8"))
    with tempfile.TemporaryDirectory() as td:
        rob = os.path.join(td, "dodatky.json")
        shutil.copyfile(a.dodatky, rob)
        ud.cmd_kvalifikatsii(types.SimpleNamespace(dani=a.dani, dodatky=rob, teksty=a.teksty, usi=True))
        ud.cmd_osoby(types.SimpleNamespace(dani=a.dani, dodatky=rob, teksty=a.teksty, id=",".join(ids)))
        nove = json.load(open(rob, encoding="utf-8"))
        tmp = a.out + ".novyi"
        shutil.copyfile(rob, tmp)
        os.replace(tmp, a.out)
    recs = [r for r in json.load(open(a.dani, encoding="utf-8")).get("rishennia", []) if r.get("o") != "ВП ВС"]
    bez_tekstu = sorted(r["id"] for r in recs if "kvs" not in (nove.get(r["id"]) or {}))
    kv_zmineno = sorted(i for i in nove if (baza.get(i) or {}).get("kv") != (nove.get(i) or {}).get("kv"))
    poza_osoby = sorted(i for i, x in nove.items() if x.get("osoby") and i not in ids and not (baza.get(i) or {}).get("osoby"))
    man = {"data": dt.date.today().isoformat(), "do": kh, "pislia": sha(a.out), "rezerv": os.path.basename(rez),
           "kvs": sum("kvs" in x for x in nove.values()), "osoby": sum("osoby" in x for x in nove.values()),
           "osoby_zaplanovano": len(ids), "osoby_poza_pereliku": poza_osoby,
           "zapysiv_dp_vrp": len(recs), "bez_tekstu": bez_tekstu, "kv_zmineno": kv_zmineno,
           "etap": {e: sum(1 for x in nove.values() for v in ((x.get("kvs") or {}).get("etap") or {}).values() if v == e)
                    for e in ud.ETAPY}}
    with open(man_p, "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=1)
    if poza_osoby:
        print(f"ПЕРЕХІД НЕ ВИКОНАНО ПОВНІСТЮ: osoby з'явилися поза переліком {poza_osoby[:10]}"); sys.exit(2)
    print(f"ПЕРЕХІД: {kh[:16]} → {man['pislia'][:16]}; kvs {man['kvs']}, osoby {man['osoby']} (за переліком {len(ids)}); "
          f"без тексту {len(bez_tekstu)} {bez_tekstu[:10]}; kv змінено {len(kv_zmineno)}; етапи {man['etap']}; маніфест {man_p}")


if __name__ == "__main__":
    main()
