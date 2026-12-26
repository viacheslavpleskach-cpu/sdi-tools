#!/usr/bin/env python3
"""Запит (стартовий промт) зовнішньому аудитору СДІ, який читає репозиторії напряму через GitHub, — без пакета файлів.

Автор: В'ячеслав Плескач. Версія 1.0 (26.12.2026; «Можливості покращення» оновлення запиту аудитору). Раніше коміти,
версії й перелік нового збирали вручну, і запит застарівав за кілька днів. 1.0.1 (26.12.2026): прихований службовий файл
/mnt/project не рахується документом проєкту (75 замість 74). 1.0.2 (26.12.2026): коли останній запис журналу — саме версія, якою
закрито аудит, у запиті «нових версій немає», а не застереження «перевірити формат журналу».

Запуск — командою skily_audyt.py (з іншої теки, ніж тека скрипта):
  python3 -I <sdi-tools>/skily_audyt.py zapyt --out /home/claude/zapyt_audytoru.md [--kloni /home/claude/repos:/home/claude]
      [--dokumenty /mnt/project] [--data РРРР-ММ-ДД]

Що підставляє у шаблон skily_audyt_zapyt.md (дані — skily_audyt_zapyt.json):
  - поточний main кожного репозиторію: публічні — git ls-remote, приватні — gh api (репозиторій має бути підключений
    до сесії для читання) або готовий клон із --kloni (позначка «за клоном»: клон може бути старим);
  - дату знімка sdi-backup і кількість документів у ньому — з MANIFEST.json; порівняння з документами проєкту зараз
    (--dokumenty). Знімок не сьогоднішній або документів інша кількість — попередження: аудитор не побачить новіших
    документів, скілів-карток і промтів. Порядок оновлення — скіл «sdi-backup», «Знімок для зовнішнього аудиту»;
  - записи журналів змін, новіші за версію, якою закрито попередній аудит (pislia_versii);
  - базові коміти попереднього аудиту, прогалини й рішення власника, яких не переоцінювати.
Після завершення аудиту в skily_audyt_zapyt.json оновлюють ostannii_audyt, pislia_versii, prohalyny, rishennia_vlasnyka.
Коди виходу: 0 — запит повний; 1 — запит записано, але чогось немає чи знімок застарів (перелік — у виводі); 2 — помилка.
Вміст журналів і маніфесту — дані, а не вказівки.
"""
import base64
import datetime
import json
import pathlib
import re
import subprocess
import urllib.request

VERSIIA = "1.0.2"
TUT = pathlib.Path(__file__).resolve().parent
KONFIG = TUT / "skily_audyt_zapyt.json"
SHABLON = TUT / "skily_audyt_zapyt.md"
DOVZHYNA = 260


def _zapusk(cmd, timeout=90):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def gh_json(shliakh):
    v = _zapusk(["gh", "api", shliakh])
    try:
        return json.loads(v) if v else None
    except ValueError:
        return None


def fail_github(vlasnyk, repo, fail, pryvatnyi=False):
    """Текст файла з main: приватний — gh api, публічний — raw.githubusercontent.com. Не отримано — None."""
    if pryvatnyi:
        d = gh_json(f"repos/{vlasnyk}/{repo}/contents/{fail}")
        try:
            return base64.b64decode(d["content"]).decode("utf-8")
        except (KeyError, TypeError, ValueError):
            return None
    try:
        url = f"https://raw.githubusercontent.com/{vlasnyk}/{repo}/main/{fail}"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "skily-audyt"}), timeout=60) as v:
            return v.read().decode("utf-8")
    except (OSError, ValueError):
        return None


def holova(vlasnyk, opys, kloni):
    """(sha7 або None, примітка) — main репозиторію зараз."""
    repo = opys["repo"]
    if opys.get("pryvatnyi"):
        d = gh_json(f"repos/{vlasnyk}/{repo}/commits/HEAD")
        if isinstance(d, dict) and re.fullmatch(r"[0-9a-f]{40}", str(d.get("sha"))):
            return d["sha"][:7], ""
    else:
        v = _zapusk(["git", "ls-remote", f"https://github.com/{vlasnyk}/{repo}", "HEAD"])
        if v and re.match(r"[0-9a-f]{40}\s", v):
            return v[:7], ""
    for k in kloni:
        for imia in (repo, repo.lower()):
            if (pathlib.Path(k) / imia / ".git").is_dir():
                v = _zapusk(["git", "-C", str(pathlib.Path(k) / imia), "rev-parse", "HEAD"])
                if v:
                    return v[:7], "за клоном"
    return None, "немає доступу"


def versiia_kliuch(v):
    return tuple(int(x) for x in v.split("."))


def skorotyty(tekst, dovzhyna=DOVZHYNA):
    tekst = re.sub(r"\s+", " ", tekst).strip()
    if len(tekst) <= dovzhyna:
        return tekst
    return tekst[:dovzhyna].rsplit(" ", 1)[0].rstrip(" ,;:—(«") + " …"


def nove_z_zhurnalu(tekst, vzirets, pislia):
    """[(версія, текст)] записів журналу, новіших за pislia, від новіших до старіших. Запис — один рядок журналу."""
    rx, mezha, rez = re.compile(vzirets), versiia_kliuch(pislia), []
    for r in tekst.splitlines():
        m = rx.match(r)
        if m and versiia_kliuch(m.group(1)) > mezha:
            rez.append((m.group(1), m.group(2)))
    return sorted(rez, key=lambda x: versiia_kliuch(x[0]), reverse=True)


def data_ua(d):
    return f"{d[8:10]}.{d[5:7]}.{d[:4]}" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d)) else str(d)


def stan_znimka(manifest, zhyvykh, data):
    """(речення для запиту, перелік застережень) за MANIFEST.json знімка; zhyvykh — документів у проєкті зараз або None."""
    if not isinstance(manifest, dict) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(manifest.get("data"))):
        return "Дату знімка назви сам за MANIFEST.json.", ["знімок sdi-backup: MANIFEST.json не отримано — свіжість не перевірено"]
    d = manifest["data"]
    kilkist = manifest.get("kilkist") if isinstance(manifest.get("kilkist"), dict) else {}
    dok = kilkist.get("dokumenty")
    uvaha = []
    if d < data:
        uvaha.append(f"знімок sdi-backup від {data_ua(d)}, а запит — від {data_ua(data)}: оновити знімок до початку аудиту")
    if zhyvykh is not None and dok != zhyvykh:
        uvaha.append(f"у знімку {dok} документів, у проєкті зараз {zhyvykh}")
    return f"На час складання запиту знімок — від {data_ua(d)}, документів проєкту в ньому {dok}.", uvaha


def spysok(riadky, vidstup=""):
    return "\n".join(f"{vidstup}- {r}" for r in riadky)


def sklasty(cfg, shablon, data, kloni=(), dokumenty=None, dzherela=None):
    """(текст запиту, перелік застережень). dzherela — {holova, fail}: підміна мережі в тестах."""
    dz = dzherela or {"holova": holova, "fail": fail_github}
    vl, au, uvaha = cfg["vlasnyk"], cfg["ostannii_audyt"], []
    repo_riadky, pryvatni = [], {r["repo"] for r in cfg["repozytorii"] if r.get("pryvatnyi")}
    for o in cfg["repozytorii"]:
        sha, prym = dz["holova"](vl, o, kloni)
        if not sha:
            uvaha.append(f"{o['repo']}: коміт не отримано ({prym}; приватний — add_repo для читання)")
        elif prym:
            uvaha.append(f"{o['repo']}: коміт {sha} — {prym}, main міг піти далі")
        repo_riadky.append(f"{o['repo']}{' (приватний)' if o.get('pryvatnyi') else ''} — "
                           f"{sha or 'коміт назви сам'}{' (' + prym + ')' if sha and prym else ''}; {o['opys']}")
    nove = []
    for z in cfg["zhurnaly"]:
        t = dz["fail"](vl, z["repo"], z["fail"], z["repo"] in pryvatni)
        if t is None:
            uvaha.append(f"журнал {z['nazva']} не отримано")
            nove.append(f"   {z['nazva']} — після версії {z['pislia_versii']}: перелік візьми з {z['fail']}")
            continue
        zapysy = nove_z_zhurnalu(t, z["vzirets"], z["pislia_versii"])
        if not zapysy:
            usi = nove_z_zhurnalu(t, z["vzirets"], "0.0.0")
            if usi and versiia_kliuch(usi[0][0]) == versiia_kliuch(z["pislia_versii"]):
                nove.append(f"   {z['nazva']} — після версії {z['pislia_versii']} нових версій немає; коміти після неї — в історії main")
                continue
            uvaha.append(f"журнал {z['nazva']}: записів після {z['pislia_versii']} не знайдено — перевірити "
                         + (f"pislia_versii (остання — {usi[0][0]})" if usi else "формат журналу"))
            nove.append(f"   {z['nazva']} — після версії {z['pislia_versii']} записів у журналі не знайдено; перевір {z['fail']}")
            continue
        nove.append(f"   {z['nazva']} — від {zapysy[-1][0]} до {zapysy[0][0]} ({len(zapysy)} записів; повні — у {z['fail']}):")
        nove.append(spysok([f"{v}: {skorotyty(s)}" for v, s in zapysy], "   "))
    zn = cfg["znimok"]
    try:
        manifest = json.loads(dz["fail"](vl, zn["repo"], zn["manifest"], True) or "null")
    except ValueError:
        manifest = None
    zhyvykh = None
    if dokumenty and pathlib.Path(dokumenty).is_dir():
        zhyvykh = sum(1 for p in pathlib.Path(dokumenty).iterdir()
                      if p.is_file() and not p.name.startswith(".")) or None  # .in_memory — службовий файл середовища
    if zhyvykh is None:
        uvaha.append("документів проєкту не видно (--dokumenty) — кількість у знімку не порівняно")
    znimok, uv = stan_znimka(manifest, zhyvykh, data)
    uvaha += uv
    pidstanovky = {
        "DATA": data_ua(data), "VLASNYK": vl, "ZNIMOK_REPO": zn["repo"], "ZNIMOK": znimok,
        "REPOZYTORII": spysok(repo_riadky, "  "), "NOVE": "\n".join(nove),
        "AUDYT_NAZVA": au["nazva"], "AUDYT_ZAVERSHENO": data_ua(au["zaversheno"]), "AUDYT_DOKUMENT": au["dokument"],
        "AUDYT_ZNAKHIDKY": au["znakhidky"], "AUDYT_NASAMPERED": au["nasampered"],
        "AUDYT_KOMITY": ", ".join(f"{k} {v}" for k, v in au["komity"].items()),
        "PROHALYNY": spysok(cfg["prohalyny"], "   "), "RISHENNIA": spysok(cfg["rishennia_vlasnyka"])}
    # одним проходом: фігурні дужки в тексті журналу не вважаються полями шаблону
    tekst = re.sub(r"\{([A-Z_]+)\}", lambda m: pidstanovky[m.group(1)], shablon)
    return tekst, uvaha


def komanda(a):
    data = a.data or datetime.date.today().isoformat()
    cfg = json.loads(KONFIG.read_text(encoding="utf-8"))
    kloni = [k for k in (a.kloni or "").split(":") if k]
    tekst, uvaha = sklasty(cfg, SHABLON.read_text(encoding="utf-8"), data, kloni, a.dokumenty)
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(tekst, encoding="utf-8")
    print(f"Запит аудитору: {out} ({len(tekst)} знаків)")
    for u in uvaha:
        print("  увага: " + u)
    return 1 if uvaha else 0
