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
    import fcntl
    import contextlib
    os.makedirs(a.rezerv, exist_ok=True)
    with contextlib.ExitStack() as stack:
        paths = {os.path.realpath(a.out) + ".lock", os.path.join(os.path.realpath(a.rezerv), ".perekhid.lock")}
        for path in sorted(paths):
            lock = stack.enter_context(open(path, "a+b"))
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                print("ПЕРЕХІД ЗУПИНЕНО: інший процес використовує резерв або вихід")
                sys.exit(2)
        migrate(a)


def migrate(a):
    import ua_dodatky as ud

    kh = sha(a.dodatky)
    if kh != a.khesh.lower():
        print(f"ПЕРЕХІД НЕ ВИКОНАНО: SHA-256 входу {kh[:16]}… ≠ очікуваного {a.khesh[:16]}… — база змінилася"); sys.exit(2)
    def stop(msg):
        print("ПЕРЕХІД ЗУПИНЕНО: " + msg)
        sys.exit(2)

    def unique(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                stop("повтор ключа JSON")
            obj[key] = value
        return obj

    def load(path):
        with open(path, encoding="utf-8-sig") as file:
            return json.load(file, object_pairs_hook=unique)

    if a.osoby_id.endswith(".json"):
        doc = load(a.osoby_id)
        if not isinstance(doc, dict) or not isinstance(doc.get("osoby"), dict):
            stop("очікується об’єкт osoby")
        ids = sorted(doc["osoby"])
    else:
        with open(a.osoby_id, encoding="utf-8-sig") as file:
            ids = [line.strip() for line in file if line.strip() and not line.lstrip().startswith("#")]
    if not ids or len(ids) != len(set(ids)) or any(not i.strip() or "," in i for i in ids):
        stop("порожній, повторний або некоректний перелік ID")
    raw_rows = load(a.dani)["rishennia"]
    if len({r.get("id") for r in raw_rows}) != len(raw_rows) or any(not r.get("id") for r in raw_rows):
        stop("повторний або порожній ID акта")
    recs = [r for r in raw_rows if r.get("o") in ("1дп", "2дп", "3дп", "ВРП")]
    allowed = {r["id"] for r in recs}
    if len(allowed) != len(recs) or set(ids) - allowed:
        stop("повторний або невідомий ID у вхідних даних")
    baza = load(a.dodatky)
    scope = {"dani": sha(a.dani), "osoby_id": sorted(ids), "schema": 3,
             "extractor": sha(ud.__file__), "migration": sha(__file__)}
    def corpus(values=None):
        dig = hashlib.sha256()
        for r in sorted(recs, key=lambda q: q["id"]):
            digest = (values[r["id"]] if values is not None else
                      hashlib.sha256((ud.tekst(r, a.teksty) or "").encode("utf-8")).hexdigest())
            row = [r["id"], digest]
            dig.update(json.dumps(row, ensure_ascii=False).encode("utf-8") + b"\n")
        return dig.hexdigest()
    if any(os.path.realpath(a.out) == os.path.realpath(q) for q in (a.dani, a.dodatky, a.osoby_id)):
        stop("вихід збігається з входом")
    os.makedirs(a.rezerv, exist_ok=True)
    man_p = os.path.join(a.rezerv, f"perekhid_{kh[:16]}.json")
    if os.path.exists(man_p):
        man = load(man_p)
        if man.get("scope") != scope or man.get("do") != kh or man.get("status") != "ok":
            stop("змінилися входи або попередній маніфест не підтверджує успіх")
        backup = os.path.join(a.rezerv, f"dodatky_do_perekhodu_{kh[:16]}.json")
        if not os.path.isfile(backup) or sha(backup) != kh:
            stop("резервна копія відсутня або змінена")
        if not os.path.isfile(a.out):
            stop("маніфест є, а вихід відсутній")
        if os.path.exists(a.out) and sha(a.out) == man["pislia"]:
            if man.get("corpus") != corpus():
                stop("змінилися тексти рішень або їх доступність")
            print(f"Перехід уже виконано ({man['data']}): {man_p}; --out має той самий хеш — нічого не змінюю"); return
        if os.path.exists(a.out):
            print(f"ПЕРЕХІД НЕ ВИКОНАНО: маніфест {man_p} є, але --out має інший хеш — перевірте вручну"); sys.exit(2)
    rez = os.path.join(a.rezerv, f"dodatky_do_perekhodu_{kh[:16]}.json")
    if os.path.lexists(a.out):
        stop("наявний вихід без підтвердженого маніфесту")
    if os.path.realpath(a.out) in (os.path.realpath(rez), os.path.realpath(man_p)):
        stop("вихід збігається з резервом або маніфестом")
    if not os.path.lexists(rez):
        shutil.copyfile(a.dodatky, rez)
    if sha(rez) != kh:
        print("ПЕРЕХІД НЕ ВИКОНАНО: резервна копія не збіглася з входом"); sys.exit(2)


    with tempfile.TemporaryDirectory() as td:
        rob = os.path.join(td, "dodatky.json")
        shutil.copyfile(a.dodatky, rob)
        used = {}
        def track(r, cache):
            text = ud.tekst(r, cache)
            key = r["id"]
            digest = hashlib.sha256((text or "").encode("utf-8")).hexdigest()
            if used.setdefault(key, digest) != digest:
                stop("один акт прочитано у різних редакціях")
            return text
        # Не зараховувати старий результат, якщо новий витяг порожній.
        staging = load(rob)
        for key in ids:
            if key in staging:
                staging[key].pop("osoby", None)
        ud.save(rob, staging)
        ud.cmd_kvalifikatsii(types.SimpleNamespace(dani=a.dani, dodatky=rob, teksty=a.teksty, read_text=track, usi=True))
        ud.cmd_osoby(types.SimpleNamespace(dani=a.dani, dodatky=rob, teksty=a.teksty, read_text=track, id=",".join(ids)))
        nove = json.load(open(rob, encoding="utf-8"))
        if any(not (nove.get(i) or {}).get("osoby") for i in ids):
            stop("немає результатів щодо осіб для частини переліку")
        if any((nove.get(i) or {}).get("osoby") != (baza.get(i) or {}).get("osoby")
               for i in (set(nove) | set(baza)) - set(ids)):
            stop("результати щодо осіб змінено поза переліком")
        if set(used) != allowed:
            stop("неповний перелік прочитаних актів")
        before = corpus(used)
        if before != corpus():
            stop("змінився набір текстів під час обробки")
        if sha(a.dani) != scope["dani"] or sha(a.dodatky) != kh:
            stop("входи змінилися під час обробки")
        result_hash = sha(rob)
        bez_tekstu = sorted(r["id"] for r in recs if "kvs" not in (nove.get(r["id"]) or {}))
        kv_zmineno = sorted(i for i in nove if (baza.get(i) or {}).get("kv") != (nove.get(i) or {}).get("kv"))
        poza_osoby = sorted(i for i, x in nove.items() if x.get("osoby") and i not in ids and not (baza.get(i) or {}).get("osoby"))
        man = {"data": dt.date.today().isoformat(), "do": kh, "pislia": result_hash, "rezerv": os.path.basename(rez),
               "kvs": sum("kvs" in x for x in nove.values()), "osoby": sum("osoby" in x for x in nove.values()),
               "osoby_zaplanovano": len(ids), "osoby_poza_pereliku": poza_osoby,
               "zapysiv_dp_vrp": len(recs), "bez_tekstu": bez_tekstu, "kv_zmineno": kv_zmineno,
               "etap": {e: sum(1 for x in nove.values() for v in ((x.get("kvs") or {}).get("etap") or {}).values() if v == e)
                        for e in ud.ETAPY}}
        man.update(scope=scope, status="ok", corpus=before)
        def save_new(path, data):
            with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(path))) as td2:
                temp = os.path.join(td2, "data")
                with open(temp, "wb") as file:
                    file.write(data)
                os.link(temp, path)
        with open(rob, "rb") as file:
            save_new(a.out, file.read())
        # Неповна пара файлів при аварії не вважається успішним переходом.
        with tempfile.NamedTemporaryFile(dir=a.rezerv, delete=False) as file:
            pending = file.name
            file.write(json.dumps(man, ensure_ascii=False, indent=1).encode())
        try:
            os.replace(pending, man_p)
        finally:
            if os.path.exists(pending):
                os.unlink(pending)
    print(f"ПЕРЕХІД: {kh[:16]} → {man['pislia'][:16]}; kvs {man['kvs']}, osoby {man['osoby']} (за переліком {len(ids)}); "
          f"без тексту {len(bez_tekstu)} {bez_tekstu[:10]}; kv змінено {len(kv_zmineno)}; етапи {man['etap']}; маніфест {man_p}")


if __name__ == "__main__":
    main()
