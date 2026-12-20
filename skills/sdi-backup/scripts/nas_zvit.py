#!/usr/bin/env python3
"""Звіт NAS у приватний sdi-backup: стан дзеркала й інших робіт NAS + копія налаштувань самого NAS.

Автор: В'ячеслав Плескач. Версія 1.3.0 (20.12.2026): у dzerkalo — повний перелік дзеркала "spysok" (усі репозиторії
з _stan.json, зокрема порожні й з помилкою; його читає sdi_backup.py github --nas-stan) і "porozhni" — репозиторії без
жодного коміту (лише інформація: HEAD без справжнього хешу, у head вони могли не потрапити чи мати значення «HEAD»);
1.2.0 (19.12.2026): стан контейнерів — постійний контейнер (перезапуск unless-stopped
чи always), що не працює, і відсутній обов'язковий контейнер (ключ "konteinery") — у problemy;
1.1.0 (15.12.2026): запуск і в контейнері ("na_khosti": false) — цикл dzerkalo_tsykl.sh;
1.0.0 (15.12.2026) — перша версія. Лише стандартна бібліотека Python; git не потрібен
(коміт робиться через Git Data API GitHub), тож скрипт працює просто на хості NAS (там git немає).

Навіщо.
1) Перевірка ззовні: щоденний nas/stan.json у sdi-backup читає datagov.py (завдання «Стан джерел даних СДІ»).
   Якщо NAS вимкнено, cron зупинився чи токен прострочено — файл перестає оновлюватися; якщо дзеркало
   з помилками або інша робота NAS мовчить довше за свій поріг — це видно в полі problemy.
2) Копія самого NAS: crontab, контейнери (образ, команда, теки, перезапуск — без змінних середовища),
   образи, Dockerfile і compose-файли, конфігурації скриптів, перелік файлів токенів (лише назва, права, дата —
   не вміст) → nas/konfihuratsiia/. Секрети маскуються; файли .token*, *.env, *.key, *.pem не копіюються ніколи.

Запуск на NAS: цикл dzerkalo_tsykl.sh у контейнері sdi-dzerkalo (--restart unless-stopped) щодня після дзеркала
(cron користувача TOS стирає при перезавантаженні — 14.12.2026). Вручну:
  /usr/bin/python3 /Volume1/npa/github_zapusk/nas_zvit.py --konfih /Volume1/npa/github_zapusk/nas_zvit.json
  … --sukhyi <тека>   зібрати звіт у локальну теку, нічого не надсилати (перевірка перед першим запуском)
  … --perevirka        лише доступ токена до репозиторію

Конфігурація (JSON):
  {"repo": "viacheslavpleskach-cpu/sdi-backup", "gilka": "main",
   "token": "/Volume1/npa/.token_nas_zvit",          fine-grained: лише sdi-backup, Contents — Read and write; права 600
   "teka_v_repo": "nas",
   "dzerkalo": {"teka": "/Volume1/backup/github", "dniv": 2},     _stan.json і _bundli/ nas_dzerkalo.py; поріг свіжості
   "zhurnaly": [{"nazva": "Архів НПА", "shliakh": "/Volume1/npa/out_v41/nas_zhurnal.txt", "dniv": 1}, …],
   "fajly": ["/Volume1/npa/github_zapusk/nas_dzerkalo.json", …],  конфігурації, що копіюються (до 200 КБ)
   "poshuk": {"teky": ["/Volume1/npa"], "glybyna": 3},             Dockerfile і compose-файли в цих теках
   "tokeny": ["/Volume1/npa/.*token*"],                            лише назва, права, власник, дата зміни
   "docker": "/usr/bin/docker",                                    необов'язково (інакше — пошук у PATH)
   "konteinery": ["sdi-runner", "sdi-nas-runner"],                 необов'язково: контейнери, що мають бути на NAS;
                                                                    постійні (unless-stopped / always) перевіряються й без нього
   "na_khosti": false,                                              у контейнері: crontab і /etc/os-release не збирати
   "host": "TNAS"}                                                  назва NAS у звіті (у контейнері hostname — інший)
Коди виходу: 0 — звіт надіслано (проблеми NAS — у самому звіті); 2 — помилка конфігурації, доступу чи API.
"""
import argparse
import base64
import datetime
import fnmatch
import glob
import json
import os
import pathlib
import platform
import re
import shutil
import socket
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request

VERSIIA = "1.3.0"
KHESH = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")  # справжній HEAD (SHA-1 чи SHA-256); порожнє дзеркало дає "" чи «HEAD»
API = "https://api.github.com"
AVTOR = {"name": "В'ячеслав Плескач", "email": "viacheslavpleskach-cpu@users.noreply.github.com"}
MAKS_FAIL = 200 * 1024
NIKOLY = ("*.env", ".env*", "*.key", "*.pem", ".token*", "*token*", "*.p12", "id_rsa*", "id_ed25519*")
DOCKERFILE = ("Dockerfile", "Dockerfile.*", "docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml",
              "docker-compose.*.yml", "docker-compose.*.yaml")
# Маскування: токени GitHub, Authorization, пари ключ=значення з «секретними» назвами, паролі в URL.
MASKY = [
    (re.compile(r"\b(gh[pousr]_|github_pat_)[A-Za-z0-9_]{16,}"), r"\1***"),
    (re.compile(r"(?i)(authorization:\s*(?:bearer|token|basic)\s+)\S+"), r"\1***"),
    (re.compile(r"(?i)((?:token|password|passwd|pass|secret|api[_-]?key|apikey|private[_-]?key)[\"']?\s*[:=]\s*[\"']?)"
                r"(?!/)[^\s\"',}]{4,}"), r"\1***"),
    (re.compile(r"(https?://[^/\s:@]+:)[^@\s/]+@"), r"\1***@"),
]


def maskuvaty(tekst):
    for vzir, zamina in MASKY:
        tekst = vzir.sub(zamina, tekst)
    return tekst


def utc(ts=None):
    d = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc) if ts is not None else datetime.datetime.now(datetime.timezone.utc)
    return d.replace(microsecond=0).isoformat()


def token(shliakh):
    p = pathlib.Path(shliakh)
    if not p.exists():
        raise SystemExit(f"Помилка: немає файлу токена {p}")
    if p.stat().st_mode & 0o077:
        raise SystemExit(f"Помилка: файл токена {p} доступний іншим користувачам — chmod 600")
    return p.read_text(encoding="utf-8").strip()


def zaboroneno(imia):
    return any(fnmatch.fnmatch(imia.lower(), v) for v in NIKOLY)


# ------------------------------------------------------------------ збір

def komanda(argy, timeout=60):
    try:
        r = subprocess.run(argy, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout, r.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, "", str(e)


def dzerkalo(k, problemy):
    nal = k.get("dzerkalo") or {}
    if not nal:
        return None
    teka = pathlib.Path(nal["teka"])
    f = teka / "_stan.json"
    rez = {"teka": str(teka)}
    if not f.exists():
        problemy.append(f"дзеркало: немає {f} — nas_dzerkalo.py ще не завершував запуску")
        return rez
    try:
        s = json.loads(f.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        problemy.append(f"дзеркало: _stan.json не прочитано — {e}")
        return rez
    repo = s.get("repozytorii") or {}
    rez.update({
        "kinets": utc(f.stat().st_mtime),  # за mtime: час у самому файлі залежить від поясу контейнера
        "versiia": s.get("versiia"),
        "pomylok": s.get("pomylok", 0),
        "repozytorii": len(repo),
        # повний перелік: head мають лише репозиторії з комітами, тож порожній новий репозиторій інакше не видно
        "spysok": sorted(repo),
        "porozhni": sorted(r for r, v in repo.items() if "pomylka" not in v and not KHESH.fullmatch(v.get("head") or "")),
        "rozmir_mb": round(sum(v.get("rozmir_mb", 0) for v in repo.values()), 1),
        "z_pomylkoiu": sorted(r for r, v in repo.items() if "pomylka" in v),
        "fsck_ne_ok": sorted(r for r, v in repo.items() if "fsck" in v and v["fsck"] != "ok"),
        "head": {r: v.get("head", "")[:12] for r, v in sorted(repo.items()) if v.get("head")},
    })
    bundli = teka / "_bundli"
    rez["bundli"] = sorted(p.name for p in bundli.iterdir() if p.is_dir() and len(p.name) == 7) if bundli.exists() else []
    vik = (time.time() - f.stat().st_mtime) / 86400
    if vik > nal.get("dniv", 2):
        problemy.append(f"дзеркало: останній запуск {vik:.1f} дн. тому (поріг {nal.get('dniv', 2)})")
    if rez["pomylok"]:
        problemy.append(f"дзеркало: помилок {rez['pomylok']}" + (f" ({', '.join(rez['z_pomylkoiu'][:5])})" if rez["z_pomylkoiu"] else ""))
    if rez["fsck_ne_ok"]:
        problemy.append(f"дзеркало: fsck не гаразд — {', '.join(rez['fsck_ne_ok'][:5])}")
    if not rez["bundli"]:
        problemy.append("дзеркало: щомісячних bundle немає")
    return rez


def zhurnaly(k, problemy):
    rez = []
    for z in k.get("zhurnaly", []):
        p = pathlib.Path(z["shliakh"])
        e = {"nazva": z["nazva"], "shliakh": str(p), "dniv": z.get("dniv")}
        if not p.exists():
            e["nemae"] = True
            problemy.append(f"{z['nazva']}: немає журналу {p}")
        else:
            e["zmineno"] = utc(p.stat().st_mtime)
            vik = (time.time() - p.stat().st_mtime) / 86400
            e["vik_dniv"] = round(vik, 2)
            if z.get("dniv") and vik > z["dniv"]:
                e["zastaryi"] = True
                problemy.append(f"{z['nazva']}: журнал не оновлювався {vik:.1f} дн. (поріг {z['dniv']})")
            try:
                with open(p, "rb") as f:
                    f.seek(max(0, p.stat().st_size - 4096))
                    khvist = f.read().decode("utf-8", "replace").splitlines()[-3:]
                e["ostanni"] = [maskuvaty(r)[:300] for r in khvist]
            except OSError as ex:
                e["ostanni"] = [f"не прочитано: {ex}"]
        rez.append(e)
    return rez


def docker_shliakh(k):
    for d in ([k["docker"]] if k.get("docker") else []) + [shutil.which("docker") or "", "/usr/bin/docker", "/usr/local/bin/docker",
                                                              "/Volume1/@apps/DockerEngine/dockerd/bin/docker"]:  # TerraMaster TOS
        if d and os.path.exists(d):
            return d
    return None


def docker(k, problemy):
    d = docker_shliakh(k)
    if not d:
        return {"nedostupno": "docker не знайдено"}, []
    kod, vyvid, pom = komanda([d, "ps", "-a", "--format", "{{.Names}}"])
    if kod != 0:
        problemy.append(f"docker ps: {pom.strip()[:120]}")
        return {"nedostupno": pom.strip()[:200]}, []
    imena = [i for i in vyvid.split() if i]
    konteinery, compose = [], set()
    if imena:
        kod, vyvid, pom = komanda([d, "inspect"] + imena)
        for c in (json.loads(vyvid) if kod == 0 else []):
            cfg, host = c.get("Config") or {}, c.get("HostConfig") or {}
            mitky = {m: v for m, v in (cfg.get("Labels") or {}).items() if m.startswith("com.docker.compose.")}
            for f in (mitky.get("com.docker.compose.project.config_files") or "").split(","):
                if f.strip():
                    compose.add(f.strip())
            konteinery.append({  # без Config.Env — там бувають секрети
                "imia": c.get("Name", "").lstrip("/"), "obraz": cfg.get("Image"), "stan": (c.get("State") or {}).get("Status"),
                "zapushcheno": (c.get("State") or {}).get("StartedAt"), "entrypoint": cfg.get("Entrypoint"), "cmd": cfg.get("Cmd"),
                "robocha_teka": cfg.get("WorkingDir"), "perezapusk": (host.get("RestartPolicy") or {}).get("Name"),
                "teky": [f"{m.get('Source')} -> {m.get('Destination')}{'' if m.get('RW', True) else ' (ro)'}" for m in c.get("Mounts") or []],
                "porty": host.get("PortBindings"), "merezha": host.get("NetworkMode"), "compose": mitky or None,
            })
    kod, vyvid, _ = komanda([d, "images", "--format", "{{.Repository}}:{{.Tag}}\t{{.ID}}\t{{.CreatedAt}}\t{{.Size}}"])
    obrazy = [r for r in vyvid.splitlines() if r.strip()] if kod == 0 else []
    _, versiia, _ = komanda([d, "--version"])
    return json.loads(maskuvaty(json.dumps({"versiia": versiia.strip(), "konteinery": konteinery, "obrazy": obrazy},
                                           ensure_ascii=False))), sorted(compose)


POSTIINI = ("unless-stopped", "always")


def konteinery_stan(k, dok, problemy):
    """Стан контейнерів: {імʼя: стан}; у problemy — постійні, що не працюють, і відсутні обовʼязкові.

    Постійним вважається контейнер із перезапуском unless-stopped чи always: такий зупиняють свідомо лише разом із
    docker update --restart no, тож «exited» у нього — збій (runner GitHub, годинник github-zapusk, дзеркало тощо)."""
    if "konteinery" not in dok:
        return {}
    stan = {c["imia"]: c.get("stan") for c in dok["konteinery"]}
    for c in dok["konteinery"]:
        if c.get("perezapusk") in POSTIINI and c.get("stan") != "running":
            problemy.append(f"контейнер {c['imia']}: стан {c.get('stan')} (перезапуск {c.get('perezapusk')})")
    for imia in k.get("konteinery") or []:
        if imia not in stan:
            problemy.append(f"контейнер {imia}: немає на NAS")
    return stan


def tokeny(k):
    rez = []
    for v in k.get("tokeny", []):
        for p in sorted(glob.glob(v)):
            s = os.stat(p)
            rez.append({"shliakh": p, "prava": oct(stat.S_IMODE(s.st_mode)), "vlasnyk_uid": s.st_uid, "zmineno": utc(s.st_mtime),
                        "bait": s.st_size})
    return rez


def fajly_konfihuratsii(k, compose, problemy):
    shliakhy = list(k.get("fajly", [])) + compose
    poshuk = k.get("poshuk") or {}
    for teka in poshuk.get("teky", []):  # os.walk з обрізанням глибини: в /Volume1/npa — архів НПА з тисячами файлів
        korin = os.path.abspath(teka)
        for kor, teky, imena in os.walk(korin):
            glyb = 0 if kor == korin else os.path.relpath(kor, korin).count(os.sep) + 1
            if glyb >= poshuk.get("glybyna", 3) - 1:
                teky[:] = []
            teky[:] = sorted(t for t in teky if not t.startswith("."))
            shliakhy += [os.path.join(kor, i) for i in sorted(imena) if any(fnmatch.fnmatch(i, v) for v in DOCKERFILE)]
    rez, bachyv = {}, set()
    for s in shliakhy:
        p = pathlib.Path(s)
        if str(p) in bachyv:
            continue
        bachyv.add(str(p))
        if zaboroneno(p.name):
            problemy.append(f"конфігурація: {p} не копіюється (схоже на файл секрету)")
            continue
        if not p.exists():
            problemy.append(f"конфігурація: немає {p}")
            continue
        if p.stat().st_size > MAKS_FAIL:
            problemy.append(f"конфігурація: {p} більший за 200 КБ — пропущено")
            continue
        try:
            rez["fajly" + str(p)] = maskuvaty(p.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, OSError) as e:
            problemy.append(f"конфігурація: {p} не прочитано — {e}")
    return rez


def systema(na_khosti=True):
    rez = {"host": socket.gethostname(), "python": platform.python_version(), "yadro": platform.release()}
    for f in ("/etc/os-release", "/etc/tos_version", "/etc/version") if na_khosti else ():
        if os.path.exists(f):
            try:
                rez[os.path.basename(f)] = pathlib.Path(f).read_text(encoding="utf-8", errors="replace").strip()[:2000]
            except OSError:
                pass
    kod, vyvid, _ = komanda(["df", "-h", "/Volume1"])
    if kod == 0:
        rez["df"] = vyvid.strip()
    return rez


def zibraty(k):
    problemy = []
    na_khosti = k.get("na_khosti", True)
    stan = {"versiia": VERSIIA, "chas": utc(), "host": k.get("host") or socket.gethostname(),
            "zapusk": "khost" if na_khosti else "konteiner"}
    stan["dzerkalo"] = dzerkalo(k, problemy)
    stan["zhurnaly"] = zhurnaly(k, problemy)
    fajly = {}
    if na_khosti:
        kod, vyvid, pom = komanda(["crontab", "-l"])
        if kod == 0:
            fajly["crontab.txt"] = maskuvaty(vyvid)
        elif "no crontab" not in (pom or ""):
            problemy.append(f"crontab -l: {(pom or 'код ' + str(kod)).strip()[:120]}")
    dok, compose = docker(k, problemy)
    stan["konteinery"] = konteinery_stan(k, dok, problemy)
    fajly["docker.json"] = json.dumps(dok, ensure_ascii=False, indent=1)
    fajly["tokeny.json"] = json.dumps(tokeny(k), ensure_ascii=False, indent=1)
    fajly["systema.json"] = json.dumps(systema(na_khosti), ensure_ascii=False, indent=1)
    fajly.update(fajly_konfihuratsii(k, compose, problemy))
    stan["konfihuratsiia"] = sorted(fajly)
    stan["problemy"] = problemy
    return stan, fajly


# ------------------------------------------------------------------ GitHub (Git Data API)

def zapyt(metod, shliakh, tok, dani=None):
    zap = urllib.request.Request(API + shliakh, method=metod, data=json.dumps(dani).encode("utf-8") if dani is not None else None,
                                 headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json",
                                          "Content-Type": "application/json", "User-Agent": "sdi-nas-zvit/" + VERSIIA,
                                          "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with urllib.request.urlopen(zap, timeout=120) as v:
            return v.status, json.loads(v.read().decode("utf-8") or "null")
    except urllib.error.HTTPError as e:
        return e.code, {"message": e.read().decode("utf-8", "replace")[:300]}


def nadislaty(k, tok, stan, fajly):
    repo, gilka, korin = k["repo"], k.get("gilka", "main"), k.get("teka_v_repo", "nas").strip("/")
    vmist = {f"{korin}/stan.json": json.dumps(stan, ensure_ascii=False, indent=1) + "\n"}
    vmist.update({f"{korin}/konfihuratsiia/{n.lstrip('/')}": t for n, t in fajly.items()})
    for sproba in range(3):
        kod, ref = zapyt("GET", f"/repos/{repo}/git/ref/heads/{gilka}", tok)
        if kod != 200:
            raise RuntimeError(f"гілка {gilka}: HTTP {kod} {ref.get('message', '')[:150]}")
        batko = ref["object"]["sha"]
        kod, komit = zapyt("GET", f"/repos/{repo}/git/commits/{batko}", tok)
        if kod != 200:
            raise RuntimeError(f"коміт {batko[:7]}: HTTP {kod}")
        kod, derevo = zapyt("GET", f"/repos/{repo}/git/trees/{komit['tree']['sha']}?recursive=1", tok)
        if kod != 200:
            raise RuntimeError(f"дерево: HTTP {kod}")
        isnuiut = {e["path"] for e in derevo.get("tree", []) if e["type"] == "blob" and e["path"].startswith(korin + "/")}
        zapysy = [{"path": p, "mode": "100644", "type": "blob", "content": t} for p, t in sorted(vmist.items())]
        zapysy += [{"path": p, "mode": "100644", "type": "blob", "sha": None} for p in sorted(isnuiut - set(vmist))]
        kod, nove = zapyt("POST", f"/repos/{repo}/git/trees", tok, {"base_tree": komit["tree"]["sha"], "tree": zapysy})
        if kod != 201:
            raise RuntimeError(f"нове дерево: HTTP {kod} {nove.get('message', '')[:150]}")
        d = stan.get("dzerkalo") or {}
        tema = (f"NAS: звіт {stan['chas'][:10]} — дзеркало {d.get('repozytorii', '?')} репозиторіїв, помилок {d.get('pomylok', '?')}; "
                f"проблем {len(stan['problemy'])}")
        kod, novyi = zapyt("POST", f"/repos/{repo}/git/commits", tok,
                           {"message": tema, "tree": nove["sha"], "parents": [batko], "author": dict(AVTOR, date=stan["chas"])})
        if kod != 201:
            raise RuntimeError(f"коміт: HTTP {kod} {novyi.get('message', '')[:150]}")
        kod, rez = zapyt("PATCH", f"/repos/{repo}/git/refs/heads/{gilka}", tok, {"sha": novyi["sha"], "force": False})
        if kod == 200:
            return novyi["sha"], len(vmist), len(isnuiut - set(vmist))
        if kod != 422:  # 422 — гілка тим часом зрушила (не fast-forward): повторити від нового стану
            raise RuntimeError(f"оновлення гілки: HTTP {kod} {rez.get('message', '')[:150]}")
        time.sleep(5 * (sproba + 1))
    raise RuntimeError("гілку тричі зрушили під час коміту — спробуйте пізніше")


def main():
    p = argparse.ArgumentParser(description="Звіт NAS у sdi-backup")
    p.add_argument("--konfih", required=True)
    p.add_argument("--sukhyi", metavar="ТЕКА", help="лише зібрати звіт у теку, нічого не надсилати")
    p.add_argument("--perevirka", action="store_true", help="лише перевірити доступ токена")
    a = p.parse_args()
    k = json.loads(pathlib.Path(a.konfih).read_text(encoding="utf-8"))
    if a.sukhyi:
        stan, fajly = zibraty(k)
        kud = pathlib.Path(a.sukhyi)
        for n, t in dict(fajly, **{"stan.json": json.dumps(stan, ensure_ascii=False, indent=1)}).items():
            f = kud / ("konfihuratsiia/" + n.lstrip("/") if n != "stan.json" else n)
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(t, encoding="utf-8")
        print(f"Зібрано в {kud}: файлів {len(fajly) + 1}; проблем {len(stan['problemy'])}")
        for pr in stan["problemy"]:
            print("  - " + pr)
        return 0
    tok = token(k["token"])
    if a.perevirka:
        kod, ref = zapyt("GET", f"/repos/{k['repo']}/git/ref/heads/{k.get('gilka', 'main')}", tok)
        print(f"{k['repo']}: {'доступ є, HEAD ' + ref['object']['sha'][:7] if kod == 200 else 'HTTP ' + str(kod) + ' ' + ref.get('message', '')[:150]}")
        return 0 if kod == 200 else 2
    stan, fajly = zibraty(k)
    try:
        sha, n, vyd = nadislaty(k, tok, stan, fajly)
    except Exception as e:  # noqa: BLE001
        print(f"{utc()} Помилка надсилання звіту: {e}", file=sys.stderr)
        return 2
    print(f"{utc()} Звіт надіслано: коміт {sha[:7]}, файлів {n}, прибрано {vyd}; проблем NAS {len(stan['problemy'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
