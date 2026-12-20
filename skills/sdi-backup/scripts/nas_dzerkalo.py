#!/usr/bin/env python3
"""Дзеркало всіх репозиторіїв СДІ на NAS: повна історія git і вибрані релізи, які не зібрати знову.

Автор: В'ячеслав Плескач. Версія 1.2.0 (20.12.2026): head порожнього дзеркала (без коміту) — порожній рядок
(git rev-parse --verify -q), а не «HEAD»; 1.1.0 (15.12.2026). Лише стандартна бібліотека Python і git.

Навіщо. Частину даних заново не зібрати: щоденні знімки ДСА (spisok-sprav-arkhiv, stan-rozghliadu-arkhiv),
архів редакцій НПА (npa-redaktsii, понад 2 ГБ), файли IUROPA (реліз dzherela-iuropa в cjeu-indeks).
Щомісячні bundle у релізі sdi-backup беруть лише репозиторії до 200 МБ, а GitHub — одне місце.
Дзеркало на NAS — незалежна копія всіх репозиторіїв з усією історією; нові репозиторії підхоплюються самі.

Запуск на NAS (cron користувача SSSlawik, раз на добу):
  /usr/bin/python3 /Volume1/npa/github_zapusk/nas_dzerkalo.py --konfih /Volume1/npa/github_zapusk/nas_dzerkalo.json
  … --perevirka     лише доступ і перелік репозиторіїв, нічого не завантажує

Конфігурація (JSON):
  {"teka": "/Volume1/backup/github",                         де лежать дзеркала (<власник>/<репозиторій>.git)
   "tokeny": {"viacheslavpleskach-cpu": "/Volume1/npa/.token_dzerkalo_user",
              "prescient-dream": "/Volume1/npa/.token_dzerkalo_org"},  fine-grained токени лише на читання
                                                                        (Contents: Read, Metadata: Read; права 600)
   "relizy": {"viacheslavpleskach-cpu/cjeu-indeks": ["dzherela-iuropa"]},  релізи, активи яких копіювати
   "propustyty": [],                                         репозиторії, які не дзеркалити
   "bundli": {"lyshyty": 3}}                                 щомісячні git bundle --all усіх дзеркал у <teka>/_bundli/РРРР-ММ/
                                                             (перший запуск місяця; лишаються N останніх місяців). Дзеркало
                                                             повторює й руйнівні зміни (force-push, видалення гілок) —
                                                             bundle місячної давнини від цього захищає
Журнал — <teka>/_zhurnal.txt; стан — <teka>/_stan.json (дата, HEAD кожного репозиторію, розмір, помилки).
Коди виходу: 0 — гаразд; 1 — частина репозиторіїв з помилкою; 2 — помилка конфігурації чи доступу.
Без git на NAS — команда завершується з поясненням (git є в контейнері npa-nas; тоді запускати там із тими самими шляхами).
"""
import argparse
import base64
import datetime
import json
import os
import pathlib
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

VERSIIA = "1.2.0"
API = "https://api.github.com"


def chas():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Zhurnal:
    def __init__(self, teka):
        self.f = open(pathlib.Path(teka) / "_zhurnal.txt", "a", encoding="utf-8")

    def __call__(self, tekst):
        riadok = f"{chas()} {tekst}"
        print(riadok)
        self.f.write(riadok + "\n")
        self.f.flush()


def token(shliakh):
    p = pathlib.Path(shliakh)
    if not p.exists():
        raise SystemExit(f"Помилка: немає файлу токена {p}")
    if p.stat().st_mode & 0o077:
        raise SystemExit(f"Помилка: файл токена {p} доступний іншим користувачам — chmod 600")
    return p.read_text(encoding="utf-8").strip()


def api(shliakh, tok):
    rez, url = [], API + shliakh
    while url:
        zapyt = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json",
                                                     "User-Agent": "sdi-nas-dzerkalo/" + VERSIIA})
        with urllib.request.urlopen(zapyt, timeout=60) as v:
            dani = json.loads(v.read().decode("utf-8"))
            posylannia = v.headers.get("Link") or ""
        if isinstance(dani, list):
            rez += dani
        else:
            return dani
        url = next((c.split(";")[0].strip(" <>") for c in posylannia.split(",") if 'rel="next"' in c), None)
    return rez


def repozytorii(vlasnyk, tok):
    """Усі репозиторії власника, які бачить токен (fine-grained токен бачить лише свої)."""
    try:
        vsi = api(f"/orgs/{vlasnyk}/repos?per_page=100&type=all", tok)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        vsi = [r for r in api("/user/repos?per_page=100&affiliation=owner", tok) if r["owner"]["login"] == vlasnyk]
    return sorted(r["full_name"] for r in vsi)


def git(tok, *args, cwd=None):
    zaholovok = "Authorization: Basic " + base64.b64encode(f"x-access-token:{tok}".encode()).decode()
    return subprocess.run(["git", "-c", f"http.https://github.com/.extraheader={zaholovok}", *args],
                          cwd=cwd, capture_output=True, text=True, timeout=6 * 3600)


def rozmir(teka):
    return sum(f.stat().st_size for f in pathlib.Path(teka).rglob("*") if f.is_file())


def relizy(povna, tegy, tok, teka, zh):
    for teg in tegy:
        try:
            rel = api(f"/repos/{povna}/releases/tags/{teg}", tok)
        except urllib.error.HTTPError as e:
            zh(f"  реліз {teg}: HTTP {e.code}")
            continue
        cil = teka / "_relizy" / povna.replace("/", "__") / teg
        cil.mkdir(parents=True, exist_ok=True)
        for a in rel.get("assets", []):
            fail = cil / a["name"]
            if fail.exists() and fail.stat().st_size == a["size"]:
                continue
            zapyt = urllib.request.Request(a["url"], headers={"Authorization": f"Bearer {tok}", "Accept": "application/octet-stream",
                                                                "User-Agent": "sdi-nas-dzerkalo/" + VERSIIA})
            with urllib.request.urlopen(zapyt, timeout=3600) as v, open(str(fail) + ".chastkovo", "wb") as f:
                shutil.copyfileobj(v, f, 1 << 20)
            os.replace(str(fail) + ".chastkovo", fail)
            zh(f"  реліз {teg}: {a['name']} ({a['size'] / 1048576:.1f} МБ)")


def bundli_misiatsia(teka, k, zh):
    """Щомісячні bundle всіх дзеркал: <teka>/_bundli/РРРР-ММ/<власник>__<репозиторій>.bundle + SHA256SUMS."""
    nal = k.get("bundli")
    if not nal:
        return 0
    korin = teka / "_bundli"
    misiats = datetime.date.today().strftime("%Y-%m")
    cil = korin / misiats
    if (cil / "SHA256SUMS").exists():
        return 0
    tmp = korin / (misiats + ".chastkovo")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    pomylky, sumy = 0, []
    for dz in sorted(teka.glob("*/*.git")):
        nazva = f"{dz.parent.name}__{dz.name[:-4]}.bundle"
        if not subprocess.run(["git", "for-each-ref"], cwd=str(dz), capture_output=True, text=True).stdout.strip():
            continue  # порожній репозиторій
        b = subprocess.run(["git", "bundle", "create", str(tmp / nazva), "--all"], cwd=str(dz), capture_output=True, text=True)
        v = subprocess.run(["git", "bundle", "verify", "-q", str(tmp / nazva)], cwd=str(dz), capture_output=True, text=True) if b.returncode == 0 else b
        if b.returncode != 0 or v.returncode != 0:
            pomylky += 1
            zh(f"bundle {nazva}: ПОМИЛКА {((b.stderr or v.stderr).strip().splitlines() or ['?'])[-1]}")
            continue
        h = subprocess.run(["sha256sum", nazva], cwd=str(tmp), capture_output=True, text=True).stdout.strip()
        sumy.append(h)
    (tmp / "SHA256SUMS").write_text("\n".join(sumy) + "\n", encoding="utf-8")
    os.replace(tmp, cil)
    zh(f"bundle {misiats}: {len(sumy)} файлів, {rozmir(cil) / 1048576:.0f} МБ, помилок {pomylky}")
    for staryi in sorted((p for p in korin.iterdir() if p.is_dir() and len(p.name) == 7), reverse=True)[int(nal.get("lyshyty", 3)):]:
        shutil.rmtree(staryi, ignore_errors=True)
        zh(f"bundle {staryi.name}: видалено (лишається {nal.get('lyshyty', 3)} місяці)")
    return pomylky


def main():
    p = argparse.ArgumentParser(description="Дзеркало репозиторіїв СДІ на NAS")
    p.add_argument("--konfih", required=True)
    p.add_argument("--perevirka", action="store_true")
    a = p.parse_args()
    k = json.loads(pathlib.Path(a.konfih).read_text(encoding="utf-8"))
    teka = pathlib.Path(k["teka"])
    teka.mkdir(parents=True, exist_ok=True)
    zh = Zhurnal(teka)
    if shutil.which("git") is None:
        zh("Помилка: на цій системі немає git — запустіть у контейнері з git або встановіть git")
        return 2
    stan = {"versiia": VERSIIA, "pochatok": chas(), "repozytorii": {}}
    pomylky = 0
    for vlasnyk, shliakh in sorted(k["tokeny"].items()):
        tok = token(shliakh)
        try:
            spysok = [r for r in repozytorii(vlasnyk, tok) if r not in k.get("propustyty", [])]
        except Exception as e:  # noqa: BLE001
            zh(f"{vlasnyk}: не вдалося отримати перелік репозиторіїв — {e}")
            return 2
        zh(f"{vlasnyk}: {len(spysok)} репозиторіїв")
        if a.perevirka:
            for r in spysok:
                zh("  " + r)
            continue
        for r in spysok:
            dz = teka / vlasnyk / (r.split("/", 1)[1] + ".git")
            try:
                if dz.exists():
                    v = git(tok, "remote", "update", "--prune", cwd=str(dz))
                else:
                    dz.parent.mkdir(parents=True, exist_ok=True)
                    v = git(tok, "clone", "--mirror", "--quiet", f"https://github.com/{r}.git", str(dz))
                if v.returncode != 0:
                    raise RuntimeError((v.stderr.strip().splitlines() or ["?"])[-1])
                # --verify -q: у порожньому дзеркалі (без коміту) — порожній рядок, а не «HEAD», як дає звичайний rev-parse
                head = git(tok, "rev-parse", "--verify", "-q", "HEAD", cwd=str(dz)).stdout.strip()
                fsck = git(tok, "fsck", "--connectivity-only", "--no-progress", cwd=str(dz))
                stan["repozytorii"][r] = {"head": head, "rozmir_mb": round(rozmir(dz) / 1048576, 1),
                                          "fsck": "ok" if fsck.returncode == 0 else fsck.stderr.strip()[-200:]}
                if r in k.get("relizy", {}):
                    relizy(r, k["relizy"][r], tok, teka, zh)
                zh(f"{r}: ok {head[:7] or 'порожній (без коміту)'} ({stan['repozytorii'][r]['rozmir_mb']} МБ)")
            except Exception as e:  # noqa: BLE001
                pomylky += 1
                stan["repozytorii"][r] = {"pomylka": str(e)[:300]}
                zh(f"{r}: ПОМИЛКА {e}")
    if not a.perevirka:
        pomylky += bundli_misiatsia(teka, k, zh)
    stan["kinets"] = chas()
    stan["pomylok"] = pomylky
    if not a.perevirka:
        (teka / "_stan.json").write_text(json.dumps(stan, ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if pomylky else 0


if __name__ == "__main__":
    sys.exit(main())
