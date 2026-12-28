#!/usr/bin/env python3
"""datagov.py 1.5.1 — стан джерел даних проєкту «СДІ»: data.gov.ua (CKAN API), паспорти сайту ДСА, репозиторії й індекси на GitHub.

Автор: В'ячеслав Плескач. 1.5.1 (28.12.2026): довгий перелік судів у полі problemy обрізається по межі назви суду, з
«… і ще N», а не посеред слова; у звіті problemy — цілими записами. 1.5.0 (23.12.2026; реєстр пропозицій, № 360): свіжість архіву spisok-sprav-arkhiv — за останнім
записаним днем data/log.csv, а не за останнім комітом (21.12.2026 коміт зі зміною скрипта приховав, що дані — за 18.12);
пропущені й імовірно неповні дні архіву за останній тиждень — поле problemy. 1.4.0 (20.12.2026; незалежний аудит ЄДРСР, раунд 1, № 24): у результаті stan — блок kontrol
(помилки, немає доступу, застаріло, невідома дата даних, відставання порталу, проблеми NAS; povnyi — чи контроль
повний); stan --suvoro — код 1 і за неповного контролю, а не лише за помилки джерел. 1.3.0 (15.12.2026): у stan — щоденний звіт NAS (nas/stan.json у sdi-backup, nas_zvit.py):
свіжість звіту (очікувано — не давніший за 2 дні) і проблеми, які повідомив NAS (дзеркало, журнали робіт NAS) — поле problemy.
1.2.0 (15.12.2026): у stan — свіжість резервної копії СДІ (приватний sdi-backup, дата знімка
з MANIFEST.json, очікувано — не давніше 8 днів; без доступу — «немає доступу»). 1.1.0 (14.12.2026): каталог сайту ДСА (opendata_data.php, усі набори ДСА — ≈875, на
порталі лише ≈62) — у stan нові набори сайту ДСА з номером сторінки oddata/<N> і кількість наборів; каталог відповідає
лише із заголовком Referer сторінки каталогу (без нього — «error code: lmlkhg», HTTP 200, 18 байт; з'ясовано 14.12.2026).
ЄДРСР перевіряється за поточний рік (набір року шукається на порталі, а не вшитий 2026), у січні до появи нового набору —
за минулий рік з попередженням; номер сторінки ДСА — із назви набору на порталі (`…_7636`); у «Нових наборах» і в `nabir`
— сторінка ДСА oddata/<N>.
1.0.2 (13.12.2026): набори ВРП — розподіл, порядки денні, притягнення, звільнення,
відсторонення, втручання — мають частоту оновлення й скрипт (vrp_vidkryti_dani.py 2.0).
1.0.1 (13.12.2026): у переліку джерел — нові користувачі наборів ВККСУ (suddi_poshuk.py 1.7,
nav_build.py --posady).

Скрипт нічого не завантажує, крім метаданих: показує, що й коли оновилося, знаходить нові набори
розпорядників і найновіший файл набору. Самих даних (рядків) API порталу не віддає: DataStore на
data.gov.ua вимкнено (перевірено 13.12.2026), тож дані й далі беруть профільні скрипти
(edrsr_vybirka.py, potochni_dani.py, protokoly_*.py, vrp_vidkryti_dani.py, edr_sudy.py).

Команди (запуск з іншої теки: cd /home/claude && python3 -I /home/claude/sdi-tools/datagov.py …):
  stan [--poperednii F] [--zberegty F] [--md F] [--json]
        перевірити всі відстежувані джерела; з --poperednii — що змінилося відтоді
        (типово стан береться й зберігається в ~/.cache/datagov/stan.json)
  nabir <id|назва|посилання>                паспорт набору: розпорядник, зміни, ресурси
  ostannii <id> [--imia REGEX] [--json]     найновіший ресурс набору (за last_modified, а не за порядком)
  poshuk "<текст>" [--org dsa|vrp|vkksu|vs|<назва>] [--vid РРРР-ММ-ДД] [--rows N]
  org <dsa|vrp|vkksu|vs|назва> [--vid РРРР-ММ-ДД]   набори розпорядника, змінені після дати

Як модуль: from datagov import package_show, ostannii_resurs, dsa_nomer, edrsr_nabir.
Лише стандартна бібліотека Python 3.9+ і git. Репозиторії GitHub читаються через git (мінімальний клон ≈0,3 с,
теги релізів через ls-remote), без GitHub API; приватні — у чаті після add_repo для читання.
"""
import argparse
import csv
import io
import json
import os
import re
import subprocess
import shutil
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    KYIV = ZoneInfo("Europe/Kyiv")
except Exception:  # pragma: no cover
    KYIV = timezone(timedelta(hours=2))

VERSIIA = "1.5.1"
UA = f"sdi-tools datagov.py/{VERSIIA} (+https://github.com/viacheslavpleskach-cpu/sdi-tools)"
API = "https://data.gov.ua/api/3/action/"
DSA_PASPORT = "https://dsa.court.gov.ua/open_data_json.php?json={}"
DSA_KATALOG = "https://dsa.court.gov.ua/opendata_data.php"  # POST (DataTables); потрібен Referer сторінки каталогу
TAIMAUT = 60
PAUZA = 0.3  # між запитами до одного сервера

ORG = {
    "dsa": "derzhavna-sudova-administratsiia-ukrayiny",
    "vrp": "vyshcha-rada-pravosuddia",
    "vkksu": "vyshcha-kvalifikatsiina-komisiia-suddiv-ukrayiny",
    "vs": "verkhovnyi-sud",
}
ORG_NAZVA = {"dsa": "ДСА", "vrp": "ВРП", "vkksu": "ВККСУ", "vs": "Верховний Суд", "dsa-sait": "сайт ДСА"}

# Відстежувані набори порталу: ключ, id, назва, частота оновлення (днів, після якої — «застаріло?»), хто використовує,
# [регулярний вираз назви файлу, за яким береться найновіший ресурс].
PORTAL = [
    # ЄДРСР за поточний рік (набір року шукається на порталі — edrsr_nabir) додається в stan окремо
    ("spisok", "42eaff6e-45da-4426-b4a1-f30989bfd36f", "Список справ, призначених до розгляду (портал)", 2, "potochni_dani.py, архів списку справ — резерв"),
    ("stan", "7e659fca-90c7-4002-bd96-00f9dbbbd251", "Стан розгляду справ (портал)", 2, "potochni_dani.py stan — резерв"),
    ("protokoly", "0eb7722b-2d0e-4d28-86b8-ba0a45cae12d", "Протоколи розподілу (портал)", None, "лише 16.11.2023–08.02.2026; не дозавантажується"),
    ("vrp-rishennia", "16a4fb23-e65d-4a4a-956d-32f5f2d14dd4", "Рішення ВРП і палат з голосуванням і текстами", 75, "vrp_vidkryti_dani.py, ua_dysc.py, смисловий пошук"),
    ("vrp-akty", "04ccf0ad-c7e5-4e13-99f5-1b08498d1255", "Акти ВРП (переліки, одноосібні)", None, "vrp_vidkryti_dani.py odnoosibni, zvirka"),
    ("vrp-rozpodil", "83d567d1-4111-468a-b6cb-d3ac4d0f0ec2", "Автоматизований розподіл справ між членами ВРП та інспекторами", 40, "vrp_vidkryti_dani.py rozpodil"),
    ("vrp-poriadky", "9234110d-de5e-40fa-86a2-33879d803671", "Проєкти порядків денних ВРП і палат", 40, "vrp_vidkryti_dani.py poriadok"),
    ("vrp-prytiahnennia", "305877d5-f250-4849-a1b7-96d2344fea4e", "Притягнення суддів до дисциплінарної відповідальності", 45, "vrp_vidkryti_dani.py stiahnennia"),
    ("vrp-zvilnennia", "9328aad3-cfd8-4934-9b90-c50d2dedbf81", "Звільнення суддів за істотний дисциплінарний проступок", 45, "vrp_vidkryti_dani.py stiahnennia"),
    ("vrp-vidstoronennia", "0bf18f2b-10d6-4f9c-b01e-9378f5e181e5", "Відсторонення суддів від здійснення правосуддя", 45, "vrp_vidkryti_dani.py stiahnennia"),
    ("vrp-vtruchannia", "a1eaafbc-241d-4099-a752-e99b95ec492c", "Повідомлення суддів про втручання в діяльність", 45, "vrp_vidkryti_dani.py stiahnennia"),
    ("vkksu-suddi", "9338e3fb-41a1-486d-a9b1-c49a0a4f7e4a", "Список суддів (ВККСУ)", 35, "suddi_poshuk.py — основне джерело (PDF vkksu.gov.ua — запасне)"),
    ("vkksu-posady", "f37f5de5-8892-4525-808f-ff3a9475efe2", "Кількість посад суддів, у тому числі вакантних (ВККСУ)", 35, "nav_build.py --posady → Навантаження_посади.csv"),
    ("edr", "a1799820-195b-4982-8141-6e84f58103e7", "ЄДР юридичних осіб (Мін'юст)", 10, "edr_sudy.py", r"^UO\.zip|/UO\.zip"),
]

# Паспорти сайту ДСА (основне джерело судових наборів): ключ, N, назва, частота (днів), як рахувати дату даних.
DSA = [
    # ЄДРСР за поточний рік (номер сторінки — dsa_nomer назви набору на порталі) додається в stan окремо
    ("dsa-spisok", 513, "Список справ, призначених до розгляду (сайт ДСА)", 2, "head:"),
    ("dsa-stan", 532, "Стан розгляду справ (сайт ДСА)", 2, "imia:dmy"),
    ("dsa-protokoly", 757, "Протоколи й звіти розподілу (сайт ДСА)", 14, "imia:ymd"),  # ДСА дозавантажує із запізненням
]

# Репозиторії проєкту на GitHub (перевіряються через git, без GitHub API): ключ, назва, власник/репозиторій,
# частота (днів), що читати: "meta" — meta.json індексу; "teg:<префікс>" — дата в назві найновішого тегу релізу;
# "json:<шлях>:<поле>" — найпізніша і найраніша дата поля в JSON-файлі; "nas:<шлях>" — звіт NAS (поле chas і список
# problemy, див. nas_zvit.py); "csv:<шлях>:<колонка>" — найпізніша дата колонки (з 23.12.2026, № 360: коміт зі зміною скрипта
# приховував застарілі дані) і дні без змін за тиждень з data/nepovni_dni.csv; "komit" — лише останній коміт.
# Приватні — у чаті після add_repo для читання; без доступу рядок позначається «немає доступу», а не помилкою.
GITHUB = [
    ("gh-edrsr-indeks", "Індекс ЄДРСР edrsr-indeks", "viacheslavpleskach-cpu/edrsr-indeks", 2, "meta"),
    ("gh-protokoly-indeks", "Покажчик протоколів protokoly-indeks", "viacheslavpleskach-cpu/protokoly-indeks", 4, "meta"),
    ("gh-espl-hudoc", "Індекс HUDOC espl-hudoc", "viacheslavpleskach-cpu/espl-hudoc", 8, "teg:indeks-"),
    ("gh-npa", "Архів НПА npa-redaktsii", "viacheslavpleskach-cpu/npa-redaktsii", 8, "json:dani/perevirka.json:checked_at"),
    ("gh-lpd", "База позицій ВС (lpd)", "viacheslavpleskach-cpu/case-law-supreme-court_lpd.court.gov.ua", 8, "komit"),
    ("gh-sdi-poshuk", "Індекс смислового пошуку sdi-poshuk", "viacheslavpleskach-cpu/sdi-poshuk", None, "teg:indeks-"),
    ("gh-spisok-arkhiv", "Архів «Списку справ» spisok-sprav-arkhiv", "viacheslavpleskach-cpu/spisok-sprav-arkhiv", 2, "csv:data/log.csv:snapshot_date"),
    ("gh-vpvs", "Дайджест і реєстр ВП ВС postanovi_VP-VS-monitoring", "viacheslavpleskach-cpu/postanovi_VP-VS-monitoring", 3, "komit"),
    # дата знімка з MANIFEST.json (не останній коміт: власник може правити ruchne/ між знімками); завдання — щонеділі
    ("gh-sdi-backup", "Резервна копія СДІ sdi-backup", "viacheslavpleskach-cpu/sdi-backup", 8, "json:MANIFEST.json:data"),
    # щоденний звіт NAS (nas_zvit.py після дзеркала): зупинка NAS чи cron — звіт старіє; збої дзеркала й робіт — problemy
    ("nas-zvit", "NAS: дзеркало репозиторіїв і роботи NAS", "viacheslavpleskach-cpu/sdi-backup", 2, "nas:nas/stan.json"),
]


# ---------------------------------------------------------------- мережа

def _zapyt(url, metod="GET", dani=None, zagolovky=None):
    z = {"User-Agent": UA}
    z.update(zagolovky or {})
    req = urllib.request.Request(url, data=dani, headers=z, method=metod)
    return urllib.request.urlopen(req, timeout=TAIMAUT)


def api(metod, **param):
    """Виклик CKAN action API порталу; повертає поле result або піднімає RuntimeError."""
    url = API + metod + ("?" + urllib.parse.urlencode(param) if param else "")
    try:
        with _zapyt(url) as r:
            d = json.load(r)
    except Exception as e:
        raise RuntimeError(f"data.gov.ua: {metod} — {e}") from None
    finally:
        time.sleep(PAUZA)
    if not d.get("success"):
        raise RuntimeError(f"data.gov.ua: {metod} — {d.get('error')}")
    return d["result"]


def package_show(ident):
    """Паспорт набору за id, назвою (name) або посиланням https://data.gov.ua/dataset/<…>."""
    m = re.search(r"/dataset/([^/?#]+)", ident)
    return api("package_show", id=m.group(1) if m else ident)


def ostannii_resurs(nabir, imia=None):
    """Найновіший ресурс за last_modified (за його відсутності — created).

    Порядок масиву resources не вважаємо гарантією (FAQ порталу лише пояснює, що останній — найновіший).
    """
    res = nabir.get("resources") or []
    if imia:
        rx = re.compile(imia, re.I)
        res = [r for r in res if rx.search(r.get("name") or "") or rx.search(r.get("url") or "")]
    if not res:
        return None
    return max(res, key=lambda r: (r.get("last_modified") or r.get("created") or "", r.get("position") or 0))


def dsa_nomer(nazva):
    """Номер сторінки набору на сайті ДСА (oddata/<N>) з назви (name) набору на порталі: «…-za-2026-rik_7636» → 7636.

    Такий суфікс мають набори ДСА, які віддзеркалено на портал з 2022 року (ЄДРСР 2022–2026, протоколи розподілу — 757);
    давніші (список справ, стан розгляду) його не мають → None.
    """
    m = re.search(r"_(\d+)$", nazva or "")
    return int(m.group(1)) if m else None


EDRSR_VIDOMI = {2022: 763, 2023: 826, 2024: 829, 2025: 879, 2026: 7636}  # запасні номери сторінок ДСА


def edrsr_nabir(rik):
    """Набір ЄДРСР за рік на порталі (розпорядник — ДСА) або None, якщо його ще немає (напр. на початку січня)."""
    r = api("package_search", fq=f"organization:{ORG['dsa']}", rows=1000, sort="metadata_modified desc")
    for n in r["results"]:
        if re.search(rf"za-{rik}-rik(_\d+)?$", n.get("name") or "") or re.search(
                rf"реєстр судових рішень за {rik} рік", n.get("title") or "", re.I):
            return n
    return None


def _utc(s):
    """Час порталу (без зони, UTC) чи HTTP-дата → datetime UTC."""
    if not s:
        return None
    try:
        if re.match(r"\d{4}-\d\d-\d\d", s):
            d = datetime.fromisoformat(s[:26])
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(s).astimezone(timezone.utc)
    except Exception:
        return None


def _kyiv(d, z_chasom=True):
    if not d:
        return "—"
    d = d.astimezone(KYIV)
    return d.strftime("%d.%m.%Y %H:%M" if z_chasom else "%d.%m.%Y")


def _rozmir(b):
    try:
        b = int(b)
    except (TypeError, ValueError):
        return ""
    for od in ("Б", "КБ", "МБ", "ГБ"):
        if b < 1024 or od == "ГБ":
            return f"{b:.0f} {od}" if od == "Б" else f"{b:.1f} {od}"
        b /= 1024


# ---------------------------------------------------------------- перевірки джерел

def perevir_portal(kliuch, ident, nazva, chastota, khto, filtr=None):
    z = {"kliuch": kliuch, "nazva": nazva, "dzherelo": "data.gov.ua", "khto": khto, "id": ident}
    try:
        n = package_show(ident)
    except RuntimeError as e:
        z["pomylka"] = str(e)
        return z
    r = ostannii_resurs(n, filtr) or ostannii_resurs(n)
    z["zmineno"] = n.get("metadata_modified")
    z["resursiv"] = len(n.get("resources") or [])
    if r:
        z["resurs"] = r.get("name") or os.path.basename(r.get("url") or "")
        z["resurs_zmineno"] = r.get("last_modified") or r.get("created")
        z["rozmir"] = r.get("size")
    z["dani_na"] = z.get("resurs_zmineno") or z["zmineno"]
    z["vidbytok"] = f"{z['zmineno']}|{z['resursiv']}|{z.get('resurs_zmineno')}"
    z["chastota"] = chastota
    return z


def _daty_z_imen(imena, format_):
    daty = []
    for s in imena:
        if format_ == "dmy":
            for d, m, y in re.findall(r"(\d\d)\.(\d\d)\.(\d{4})", s):
                daty.append(f"{y}-{m}-{d}")
        else:  # ymd: «РРРРММДДггххсс_РРРРММДДггххсс.zip» — день публікації за кінцем проміжку мінус секунда
            m = re.match(r"(\d{14})_(\d{14})", s)
            if m:
                kin = datetime.strptime(m.group(2), "%Y%m%d%H%M%S") - timedelta(seconds=1)
                daty.append(kin.strftime("%Y-%m-%d"))
    return sorted(set(daty))


def perevir_dsa(kliuch, n, nazva, chastota, sposib):
    z = {"kliuch": kliuch, "nazva": nazva, "dzherelo": f"сайт ДСА, oddata/{n}", "id": n, "chastota": chastota}
    try:
        with _zapyt(DSA_PASPORT.format(n)) as r:
            p = json.load(r)
    except Exception as e:
        z["pomylka"] = f"паспорт json={n}: {e}"
        return z
    finally:
        time.sleep(PAUZA)
    fajly = [(list(x.keys())[0], list(x.values())[0]) for x in (p.get("Файли") or []) if isinstance(x, dict) and x]
    z["resursiv"] = len(fajly)
    vyd, _, arg = sposib.partition(":")
    if vyd == "head":
        kand = [f for f in fajly if f[0].startswith(arg)] or fajly
        imia, url = kand[-1]
        z["resurs"] = imia
        try:
            with _zapyt(url, metod="HEAD") as r:
                z["resurs_zmineno"] = r.headers.get("Last-Modified")
                z["rozmir"] = r.headers.get("Content-Length")
        except Exception as e:
            z["pomylka"] = f"HEAD {imia}: {e}"
        finally:
            time.sleep(PAUZA)
        d = _utc(z.get("resurs_zmineno"))
        z["dani_na"] = d.isoformat() if d else None
    else:
        daty = _daty_z_imen([f[0] for f in fajly], arg)
        if daty:
            z["ostannii_den"] = daty[-1]
            z["dniv"] = len(daty)
            z["dani_na"] = daty[-1] + "T00:00:00+00:00"
            z["resurs"] = f"{len(daty)} днів, останній — {datetime.fromisoformat(daty[-1]).strftime('%d.%m.%Y')}"
    z["vidbytok"] = f"{z['resursiv']}|{z.get('resurs_zmineno') or z.get('ostannii_den')}"
    return z


class NemaDostupu(RuntimeError):
    """Приватний репозиторій без доступу (у чаті — add_repo для читання)."""


def _git(argy, cwd, timeout=180):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")
    return subprocess.run(["git"] + argy, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)


def _git_repo(repo, tymchasova):
    """Мінімальний клон (лише останній коміт, без дерев і файлів, ≈0,3 с); файли догружаються за потреби.

    Запуск з окремої порожньої теки: так git не сплутає адресу з локальною текою на кшталт «https:».
    """
    teka = os.path.join(tymchasova, repo.replace("/", "__"))
    if os.path.isdir(teka):
        return teka
    try:
        r = _git(["clone", "-q", "--depth", "1", "--filter=tree:0", "--bare", f"https://github.com/{repo}", teka], tymchasova)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise RuntimeError(f"git: {e}") from None
    if r.returncode != 0:
        pov = (r.stderr or "").strip().splitlines()
        pov = pov[-1] if pov else f"код {r.returncode}"
        if re.search(r"not found|could not read|authentication|403|401|not enabled|repository .* not", pov, re.I):
            raise NemaDostupu(f"немає доступу до {repo} (у чаті — add_repo для читання): {pov[:120]}")
        raise RuntimeError(f"git clone {repo}: {pov[:160]}")
    return teka


def _git_fail(teka, shliakh):
    r = _git(["show", f"HEAD:{shliakh}"], teka)
    if r.returncode != 0:
        raise RuntimeError(f"немає файла {shliakh}: {(r.stderr or '').strip()[:120]}")
    return r.stdout


def _git_komit(teka):
    r = _git(["log", "-1", "--format=%cI%x09%s"], teka)
    chas, _, tema = r.stdout.strip().partition("\t")
    return _utc(chas), tema


def _data_tegu(teg):
    m = re.search(r"(\d{4})-?(\d\d)-?(\d\d)(?:-(\d\d)(\d\d))?", teg)
    if not m:
        return None
    y, mo, d, h, mi = m.groups()
    return datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), tzinfo=timezone.utc if h else KYIV)


def _zibrano(meta):
    """(час останньої збірки, час найранішої частини, останній день даних РРРР-ММ-ДД) з meta.json індексу.

    edrsr-indeks: chastyny.<частина>.zibrano_utc і novi_dni; protokoly-indeks: onovleno («РРРР-ММ-ДД гг:хх UTC»)
    і den_ostannii (РРРРММДД).
    """
    chasy, den = [], None
    for ch in (meta.get("chastyny") or {}).values():
        if isinstance(ch, dict) and isinstance(ch.get("zibrano_utc"), (int, float)):
            chasy.append(datetime.fromtimestamp(ch["zibrano_utc"], timezone.utc))
        dni = [d for d in (ch.get("novi_dni") or []) if isinstance(d, str)] if isinstance(ch, dict) else []
        if dni:
            den = max([den] + dni) if den else max(dni)
    on = meta.get("onovleno")
    if isinstance(on, str):
        m = re.match(r"(\d{4}-\d\d-\d\d)[ T](\d\d:\d\d)", on)
        if m:
            chasy.append(datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}:00+00:00"))
    do = meta.get("den_ostannii")
    if do and re.match(r"\d{8}$", str(do)):
        do = str(do)
        den = f"{do[:4]}-{do[4:6]}-{do[6:]}"
    return (max(chasy) if chasy else None, min(chasy) if chasy else None, den)


# переліки судів у причинах nepovni_dni.csv (update.py архіву): «у 85 з 386 активних судів … (А; Б; В…)»,
# «випали 7 судів: А, Б, В…»
PERELIK_SUDIV = re.compile(r"(?:у (\d+) з \d+ [^(…]*\(|випали (\d+) судів: )([^…]+)…")


def _skorotyty_sudy(t, mezha=200):
    """Текст, довший за mezha: у переліку судів — лише цілі назви, що вміщаються, і «… і ще N» (N — скільки судів не
    названо, від загальної кількості в тексті). Без переліку або коли не вміщається й одна назва — обрізання по mezha."""
    if len(t) <= mezha:
        return t
    m = PERELIK_SUDIV.search(t)
    if m:
        rozd = "; " if m.group(1) else ", "
        usoho, nazvy = int(m.group(1) or m.group(2)), m.group(3).split(rozd)
        for n in range(len(nazvy), 0, -1):
            novyi = t[:m.start(3)] + rozd.join(nazvy[:n]) + (f"… і ще {usoho - n}" if usoho > n else "") + t[m.end():]
            if len(novyi) <= mezha:
                return novyi
    return t[:mezha]


def _tsili_zapysy(zapysy, mezha=300):
    """Записи через «; », доки вміщаються в mezha (перший — завжди); решта — «… і ще N»."""
    n = len(zapysy)
    while n > 1 and len("; ".join(zapysy[:n])) > mezha:
        n -= 1
    return "; ".join(zapysy[:n]) + (f"… і ще {len(zapysy) - n}" if n < len(zapysy) else "")


def perevir_github(kliuch, nazva, repo, chastota, shcho, tymchasova):
    z = {"kliuch": kliuch, "nazva": nazva, "dzherelo": "GitHub", "id": repo, "chastota": chastota}
    try:
        teka = _git_repo(repo, tymchasova)
        komit, tema = _git_komit(teka)
        z["komit"] = komit.isoformat() if komit else None
        opys = []
        if shcho == "meta":
            ostannia, persha, den = _zibrano(json.loads(_git_fail(teka, "meta.json")))
            z["dani_na"] = ostannia.isoformat() if ostannia else None
            if persha and ostannia and persha != ostannia:
                opys.append(f"частини зібрано {_kyiv(persha, False)}–{_kyiv(ostannia, False)}")
            if den:
                z["ostannii_den"] = den
                opys.append(f"дані до {datetime.fromisoformat(den).strftime('%d.%m.%Y')}")
        elif shcho.startswith("teg:"):
            r = _git(["ls-remote", "--tags", f"https://github.com/{repo}"], tymchasova)
            tegy = [l.split("refs/tags/")[-1] for l in r.stdout.splitlines() if "refs/tags/" in l and not l.endswith("^{}")]
            tegy = [(d, t) for t in tegy if t.startswith(shcho[4:]) for d in [_data_tegu(t)] if d]
            if tegy:
                d, t = max(tegy)
                z["dani_na"] = d.isoformat()
                opys.append(f"реліз {t}")
            else:
                opys.append("релізів індексу немає")
        elif shcho.startswith("json:"):
            _, shliakh, pole = shcho.split(":", 2)
            daty = []

            def obkhid(x):
                if isinstance(x, dict):
                    for k, v in x.items():
                        if k == pole and isinstance(v, str):
                            daty.append(v)
                        else:
                            obkhid(v)
                elif isinstance(x, list):
                    for v in x:
                        obkhid(v)
            obkhid(json.loads(_git_fail(teka, shliakh)))
            daty = sorted(d for d in (_utc(x) for x in daty) if d)
            if daty:
                z["dani_na"] = daty[-1].isoformat()
                opys.append(f"{len(daty)} записів перевірено {_kyiv(daty[0], False)}–{_kyiv(daty[-1], False)}")
        elif shcho.startswith("csv:"):
            _, shliakh, kolonka = shcho.split(":", 2)
            daty = sorted(r[kolonka] for r in csv.DictReader(io.StringIO(_git_fail(teka, shliakh))) if r.get(kolonka))
            if not daty:
                raise RuntimeError(f"у {shliakh} немає дат у колонці {kolonka}")
            z["dani_na"] = _utc(daty[-1]).isoformat()
            z["ostannii_den"] = daty[-1]
            opys.append(f"дані до {datetime.fromisoformat(daty[-1]).strftime('%d.%m.%Y')}")
            try:
                nepovni = list(csv.DictReader(io.StringIO(_git_fail(teka, "data/nepovni_dni.csv"))))
            except RuntimeError:                     # клон, старіший за 23.12.2026, — файла ще немає
                nepovni = []
            mezha = (datetime.now(KYIV) - timedelta(days=7)).strftime("%Y-%m-%d")
            problemy = [_skorotyty_sudy(f"{r['den']}: {r['prychyna']}") for r in nepovni
                        if r["den"] >= mezha and r["vyd"] in ("propushcheno", "imovirno_nepovnyi")]
            if problemy:
                z["problemy"] = problemy[:10]
        elif shcho.startswith("nas:"):
            try:
                s = json.loads(_git_fail(teka, shcho[4:]))
            except RuntimeError:
                raise RuntimeError(f"NAS ще не надсилав звіту (немає {shcho[4:]}) — налаштування за ruchne/nas.md") from None
            z["dani_na"] = s.get("chas")
            d = s.get("dzerkalo") or {}
            if d.get("repozytorii") is not None:
                opys.append(f"дзеркало: {d['repozytorii']} репозиторіїв, {d.get('rozmir_mb', '?')} МБ, "
                            f"останній запуск {_kyiv(_utc(d.get('kinets')))}, bundle {', '.join(d.get('bundli', [])[-1:]) or '—'}")
            opys.append(f"звіт NAS {_kyiv(_utc(s.get('chas')))}")
            if s.get("problemy"):
                z["problemy"] = [str(x)[:200] for x in s["problemy"]][:10]
            if not z.get("dani_na"):
                raise RuntimeError(f"у {shcho[4:]} немає поля chas")
        if not z.get("dani_na"):
            z["dani_na"] = z["komit"]
        opys.append(f"коміт {_kyiv(komit)}: {tema[:60]}")
        z["resurs"] = "; ".join(opys)
    except NemaDostupu as e:
        z["nemae_dostupu"] = str(e)
        z["pomylka"] = str(e)
        return z
    except Exception as e:
        z["pomylka"] = str(e)
        return z
    z["vidbytok"] = f"{z.get('dani_na')}|{z.get('ostannii_den')}|{z.get('komit')}"
    return z


def perevir_org(kod):
    nazva = ORG.get(kod, kod)
    try:
        r = api("package_search", fq=f"organization:{nazva}", rows=1000, sort="metadata_modified desc")
    except RuntimeError as e:
        return {"kliuch": f"org-{kod}", "pomylka": str(e)}
    nabory = {p["id"]: {"nazva": " ".join((p.get("title") or "").split()), "zmineno": p.get("metadata_modified"),
                        "name": p.get("name")} for p in r["results"]}
    return {"kliuch": f"org-{kod}", "org": kod, "kilkist": r["count"], "nabory": nabory}


def perevir_dsa_katalog():
    """Усі набори каталогу сайту ДСА: {«dsa:N»: {nazva, zmineno, stvoreno, name}} (дати — Київ → ISO з поясом)."""
    dani = urllib.parse.urlencode({"sEcho": 1, "iColumns": 5, "iDisplayStart": 0, "iDisplayLength": 3000, "iSortCol_0": 3,
                                   "sSortDir_0": "desc", "q_ver": "arbitr", "date": "~", "sSearch": "", "court": ""}).encode()
    try:
        with _zapyt(DSA_KATALOG, "POST", dani, {"X-Requested-With": "XMLHttpRequest",
                                                 "Referer": "https://dsa.court.gov.ua/dsa/inshe/oddata/",
                                                 "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}) as r:
            sire = r.read()
        d = json.loads(sire)
    except Exception as e:
        return {"kliuch": "org-dsa-sait", "pomylka": f"каталог ДСА: {str(e)[:120]}"}
    finally:
        time.sleep(PAUZA)

    def iso(t):
        try:
            return datetime.strptime(t.strip(), "%d.%m.%Y %H:%M").replace(tzinfo=KYIV).isoformat()
        except Exception:
            return None
    nabory = {}
    for row in d.get("aaData") or []:
        if len(row) < 5:
            continue
        nazva = " ".join(re.sub(r"<[^>]+>", "", row[0]).split())
        m = re.search(r"oddata/(\d+)", row[4])
        if m:  # набори ДСА: сторінка oddata/<N>
            kliuch, imia = f"dsa:{m.group(1)}", f"oddata_{m.group(1)}"
        else:  # набори судів (≈400): court.gov.ua/sudNNNN/…/<n>/ — з назвою суду
            kliuch, imia = "sud:" + re.sub(r"^https?://[^/]+/", "", row[4]).strip("/"), ""
            nazva += f" — {' '.join(re.sub(r'<[^>]+>', '', row[1]).split())}"
        nabory[kliuch] = {"nazva": nazva, "zmineno": iso(row[3]), "stvoreno": iso(row[2]), "name": imia}
    return {"kliuch": "org-dsa-sait", "org": "dsa-sait", "kilkist": d.get("iTotalRecords") or len(nabory), "nabory": nabory}


# ---------------------------------------------------------------- команда stan

def _zastarilo(z, teper):
    d = _utc(z.get("dani_na"))
    if not d or not z.get("chastota"):
        return None
    vik = (teper - d).total_seconds() / 86400
    return round(vik, 1) if vik > z["chastota"] else None


def stan(args):
    teper = datetime.now(timezone.utc)
    shliakh_pop = args.poperednii or os.path.expanduser("~/.cache/datagov/stan.json")
    pop = {}
    if os.path.exists(shliakh_pop):
        try:
            with open(shliakh_pop, encoding="utf-8") as f:
                pop = json.load(f)
        except Exception as e:
            print(f"Попередній стан не прочитано ({shliakh_pop}): {e}", file=sys.stderr)
    pop_dzh = {z["kliuch"]: z for z in pop.get("dzherela", [])}
    pop_org = {o["kliuch"]: o for o in pop.get("org", [])}

    # ЄДРСР за поточний рік (у січні, поки набору нового року немає, — за минулий, з попередженням)
    rik = teper.astimezone(KYIV).year
    edrsr_dsa, edrsr_portal, uvaha_edrsr = [], [], None
    try:
        n = edrsr_nabir(rik)
        if n is None:
            uvaha_edrsr = f"набору ЄДРСР за {rik} рік на порталі ще немає — перевірено {rik - 1} рік"
            rik -= 1
            n = edrsr_nabir(rik)
        if n is not None:
            edrsr_portal = [("edrsr-rik", n["id"], f"ЄДРСР за {rik} рік (портал)", 2, "edrsr_vybirka.py — резерв", r"\.zip")]
        nomer = (dsa_nomer(n.get("name")) if n else None) or EDRSR_VIDOMI.get(rik)
        if nomer:
            edrsr_dsa = [("dsa-edrsr-rik", nomer, f"ЄДРСР за {rik} рік (сайт ДСА)", 2, "head:edrsr_data_")]
    except RuntimeError as e:
        uvaha_edrsr = f"набір ЄДРСР року не визначено ({e}); перевірено вшитий {max(EDRSR_VIDOMI)} рік"
        rik = max(EDRSR_VIDOMI)
        edrsr_dsa = [("dsa-edrsr-rik", EDRSR_VIDOMI[rik], f"ЄДРСР за {rik} рік (сайт ДСА)", 2, "head:edrsr_data_")]

    tymchasova = tempfile.mkdtemp(prefix="datagov-")
    try:
        dzherela = ([perevir_dsa(*x) for x in edrsr_dsa + DSA] + [perevir_portal(*x) for x in edrsr_portal + PORTAL]
                    + [perevir_github(*x, tymchasova) for x in GITHUB])
    finally:
        shutil.rmtree(tymchasova, ignore_errors=True)
    orgy = [perevir_org(k) for k in ORG] + [perevir_dsa_katalog()]

    # Відставання порталу від ДСА для спільних наборів
    za_kl = {z["kliuch"]: z for z in dzherela}
    for z in dzherela:
        if uvaha_edrsr and z["kliuch"] in ("edrsr-rik", "dsa-edrsr-rik"):
            z["poperedzhennia"] = uvaha_edrsr
    if uvaha_edrsr and not edrsr_dsa:
        dzherela.insert(0, {"kliuch": "dsa-edrsr-rik", "nazva": "ЄДРСР за рік (сайт ДСА)", "dzherelo": "сайт ДСА",
                            "poperedzhennia": uvaha_edrsr, "vidbytok": ""})
    for portal, dsa in (("edrsr-rik", "dsa-edrsr-rik"), ("spisok", "dsa-spisok")):
        a, b = _utc(za_kl.get(portal, {}).get("dani_na")), _utc(za_kl.get(dsa, {}).get("dani_na"))
        if a and b:
            za_kl[portal]["vidstavannia_god"] = round((b - a).total_seconds() / 3600, 1)

    for z in dzherela:
        p = pop_dzh.get(z["kliuch"])
        if "nemae_dostupu" in z:
            z["zmina"] = "немає доступу"
        elif "pomylka" in z:
            z["zmina"] = "недоступно"
        elif not p or "vidbytok" not in p:
            z["zmina"] = "перша перевірка"
        else:
            z["zmina"] = "оновлено" if p["vidbytok"] != z["vidbytok"] else "без змін"
        z["zastarilo_dniv"] = _zastarilo(z, teper)

    nove, onovleno = [], []
    for o in orgy:
        if "pomylka" in o:
            continue
        p = pop_org.get(o["kliuch"], {}).get("nabory")
        for i, n in o["nabory"].items():
            nomer = dsa_nomer(n.get("name")) if o["org"] in ("dsa", "dsa-sait") else None
            rec = (ORG_NAZVA.get(o["org"], o["org"]), n["nazva"] + (f" (сайт ДСА oddata/{nomer})" if nomer else ""),
                   n["zmineno"], i)
            if o["org"] == "dsa-sait":  # з каталогу ДСА — лише нові набори самої ДСА (oddata/<N>); набори судів — ні
                if not i.startswith("dsa:"):
                    continue
                d = _utc(n.get("stvoreno"))
                if (i not in p) if p is not None else bool(d and teper - d <= timedelta(days=args.dniv)):
                    nove.append(rec)
                continue
            if p is None:
                d = _utc(n["zmineno"])
                if d and teper - d <= timedelta(days=args.dniv):
                    onovleno.append(rec)
            elif i not in p:
                nove.append(rec)
            elif p[i]["zmineno"] != n["zmineno"]:
                onovleno.append(rec)

    # 1.4.0 (аудит ЄДРСР, раунд 1, № 24): охоплення перевірки окремо від помилок — доступність, свіжість, дата даних
    kontrol = {"dzherel": len(dzherela),
               "pomylka": [z["kliuch"] for z in dzherela if "pomylka" in z and "nemae_dostupu" not in z],
               "nemae_dostupu": [z["kliuch"] for z in dzherela if "nemae_dostupu" in z],
               "zastarilo": [z["kliuch"] for z in dzherela if z.get("zastarilo_dniv")],
               "data_nevidoma": [z["kliuch"] for z in dzherela if "pomylka" not in z and not z.get("dani_na")],
               "vidstavannia_portalu": [z["kliuch"] for z in dzherela if (z.get("vidstavannia_god") or 0) > 12],
               "problemy": [z["kliuch"] for z in dzherela if z.get("problemy")]}
    kontrol["povnyi"] = not any(v for k, v in kontrol.items() if k != "dzherel")
    rezultat = {"perevireno": teper.isoformat(), "versiia": VERSIIA, "dzherela": dzherela, "org": orgy,
                "nove": nove, "onovleno": onovleno, "poperednii": pop.get("perevireno"), "kontrol": kontrol}
    md = zvit_md(rezultat, args.dniv)

    shliakh_zb = args.zberegty or os.path.expanduser("~/.cache/datagov/stan.json")
    os.makedirs(os.path.dirname(os.path.abspath(shliakh_zb)), exist_ok=True)
    with open(shliakh_zb, "w", encoding="utf-8") as f:
        json.dump(rezultat, f, ensure_ascii=False, indent=1)
    if args.md:
        with open(args.md, "w", encoding="utf-8") as f:
            f.write(md)
    print(json.dumps(rezultat, ensure_ascii=False, indent=1) if args.json else md)
    if getattr(args, "suvoro", False) and not kontrol["povnyi"]:      # 1.4.0: неповний контроль — ненульовий код (для автоматики)
        print("НЕПОВНИЙ КОНТРОЛЬ: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in kontrol.items()
                                              if isinstance(v, list) and v), file=sys.stderr)
        return 1
    return 1 if any("pomylka" in z and "nemae_dostupu" not in z for z in dzherela) else 0


def zvit_md(r, dniv):
    teper = _utc(r["perevireno"])
    rr = [f"# Стан джерел даних СДІ — {_kyiv(teper)} (Київ)", "",
          f"`datagov.py` {r['versiia']}. Час — київський. "
          + (f"Порівняно з перевіркою {_kyiv(_utc(r['poperednii']))}." if r.get("poperednii")
             else "Попередньої перевірки немає: зміни — з наступного запуску; оновлені набори розпорядників — за останні "
                  f"{dniv} днів."), "",
          "| Джерело | Дані на | Що саме | Зміна | Увага |", "|---|---|---|---|---|"]
    for z in r["dzherela"]:
        uvaha = []
        if z.get("pomylka"):
            uvaha.append(z["pomylka"][:140])
        if z.get("zastarilo_dniv"):
            uvaha.append(f"дані {z['zastarilo_dniv']} дн. тому (очікувано — не давніші за {z['chastota']} дн.)")
        if z.get("poperedzhennia"):
            uvaha.append(z["poperedzhennia"])
        if z.get("problemy"):
            uvaha.append(("NAS повідомляє: " if z["kliuch"] == "nas-zvit" else "дні без змін чи неповні: ") + _tsili_zapysy(z["problemy"]))
        if z.get("vidstavannia_god") is not None and z["vidstavannia_god"] > 12:
            uvaha.append(f"портал відстає від ДСА на {z['vidstavannia_god']} год")
        shcho = z.get("resurs") or ""
        if z.get("rozmir"):
            shcho += f" ({_rozmir(z['rozmir'])})"
        d = _utc(z.get("dani_na"))
        dani = _kyiv(d, not (d and d.astimezone(KYIV).strftime("%H:%M") == "00:00"))  # лише дата, якщо часу немає
        if z.get("ostannii_den") and z["dzherelo"].startswith("сайт ДСА"):
            dani = datetime.fromisoformat(z["ostannii_den"]).strftime("%d.%m.%Y")
        rr.append(f"| {z['nazva']} | {dani} | {shcho.replace('|', '/')} | {z.get('zmina', '')} | {'; '.join(uvaha)} |")
    rr.append("")
    if r["nove"]:
        rr += ["## Нові набори розпорядників", ""] + [f"- {o} — {n} ({_kyiv(_utc(d), False)}; id `{i}`)" for o, n, d, i in r["nove"]] + [""]
    if r["onovleno"]:
        rr += ["## Оновлені набори розпорядників (ДСА, ВРП, ВККСУ, ВС)", ""]
        edrsr = [x for x in r["onovleno"] if re.search(r"реєстр судових рішень за \d{4}", x[1], re.I)]
        if edrsr:  # річні набори ЄДРСР ДСА оновлює щодня — одним рядком
            roky = sorted(re.search(r"за (\d{4})", x[1]).group(1) for x in edrsr)
            ostannia = max(_utc(x[2]) for x in edrsr if _utc(x[2]))
            rr.append(f"- ДСА — ЄДРСР, річні набори ({len(roky)}: {roky[0]}–{roky[-1]}), останнє {_kyiv(ostannia, False)}")
        rr += [f"- {o} — {n} ({_kyiv(_utc(d), False)})" for o, n, d, i in
               sorted((x for x in r["onovleno"] if x not in edrsr), key=lambda x: x[2] or "", reverse=True)]
        rr.append("")
    kilk = ", ".join(f"{ORG_NAZVA.get(o['org'], o['org'])} — {o['kilkist']}" for o in r["org"] if "kilkist" in o)
    for o in r["org"]:
        if "pomylka" in o:
            rr += [f"Не перевірено ({o['kliuch']}): {o['pomylka'][:160]}", ""]
    if kilk:
        rr += [f"Наборів: {kilk} (розпорядники — на порталі data.gov.ua; сайт ДСА — каталог court.gov.ua/opendata).", ""]
    rr += ["Примітки: дата для сайту ДСА — `Last-Modified` файлу або останній день у назвах файлів паспорта; "
           "для порталу — `last_modified` найновішого ресурсу (UTC → Київ). Портал віддзеркалює ДСА; "
           "основне джерело судових наборів — сайт ДСА (Довідник відкритих даних судів, розд. 7)."]
    return "\n".join(rr) + "\n"


# ---------------------------------------------------------------- інші команди

def nabir(args):
    n = package_show(args.ident)
    o = (n.get("organization") or {}).get("title", "")
    print(f"{' '.join((n.get('title') or '').split())}\n  розпорядник: {o}\n  id: {n['id']}  назва: {n['name']}")
    if dsa_nomer(n.get("name")) and "судова адміністрація" in o.lower():
        print(f"  сайт ДСА: https://dsa.court.gov.ua/dsa/inshe/oddata/{dsa_nomer(n['name'])}/ "
              f"(паспорт — open_data_json.php?json={dsa_nomer(n['name'])})")
    print(f"  створено: {_kyiv(_utc(n.get('metadata_created')))}  змінено: {_kyiv(_utc(n.get('metadata_modified')))}")
    print(f"  https://data.gov.ua/dataset/{n['name']}\n  ресурсів: {len(n.get('resources') or [])}; найновіші:")
    for r in sorted(n.get("resources") or [], key=lambda r: r.get("last_modified") or r.get("created") or "", reverse=True)[:args.n]:
        print(f"   {_kyiv(_utc(r.get('last_modified') or r.get('created')))}  {_rozmir(r.get('size')):>9}  "
              f"{(r.get('format') or '').lower():5} {r.get('name') or ''}\n      {r.get('url')}")


def ostannii(args):
    n = package_show(args.ident)
    r = ostannii_resurs(n, args.imia)
    if not r:
        print("Ресурсів не знайдено", file=sys.stderr)
        return 2
    d = {"nabir": n["id"], "resurs": r["id"], "nazva": r.get("name"), "url": r.get("url"),
         "zmineno_utc": r.get("last_modified") or r.get("created"), "rozmir": r.get("size")}
    print(json.dumps(d, ensure_ascii=False, indent=1) if args.json else d["url"])
    return 0


def poshuk(args):
    """Пошук наборів. Портал (Solr) шукає за точними формами слів, без основ: «дисциплінарн» не знайде нічого.

    Тому з --org набори розпорядника беруться повністю й фільтруються тут за частиною слова (назва + опис).
    """
    fq = []
    if args.org:
        fq.append(f"organization:{ORG.get(args.org, args.org)}")
    if args.vid:
        fq.append(f"metadata_modified:[{args.vid}T00:00:00Z TO NOW]")
    p = {"rows": 1000 if args.org else args.rows, "sort": "metadata_modified desc"}
    if fq:
        p["fq"] = " AND ".join(fq)
    lokalno = bool(args.org) and args.tekst not in ("*", "*:*")
    if not lokalno:
        p["q"] = args.tekst
    r = api("package_search", **p)
    res = r["results"]
    if lokalno:
        slova = [w.lower() for w in args.tekst.split()]
        res = [n for n in res if all(w in ((n.get("title") or "") + " " + (n.get("notes") or "")).lower() for w in slova)]
        print(f"Знайдено: {len(res)} серед {r['count']} наборів розпорядника (за частиною слова)")
    else:
        print(f"Знайдено: {r['count']} (показано {len(res[:args.rows])})"
              + ("" if r["count"] or args.org else "; портал шукає за точними формами слів — спробуйте іншу форму або --org"))
    for n in res[:args.rows]:
        print(f" {_kyiv(_utc(n.get('metadata_modified')), False)}  {(n.get('organization') or {}).get('title', '')[:40]:40}  "
              f"{' '.join((n.get('title') or '').split())[:90]}\n   id {n['id']}")


def org(args):
    a = argparse.Namespace(tekst="*:*", org=args.org, vid=args.vid, rows=args.rows)
    poshuk(a)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="kom", required=True)
    s = sp.add_parser("stan")
    s.add_argument("--poperednii")
    s.add_argument("--zberegty")
    s.add_argument("--md")
    s.add_argument("--json", action="store_true")
    s.add_argument("--dniv", type=int, default=7, help="без попереднього стану: оновлені за стільки днів")
    s.add_argument("--suvoro", action="store_true",
                   help="код 1 і за неповного контролю: застаріло, немає доступу, невідома дата даних, відставання "
                        "порталу понад 12 год, проблеми NAS (без прапорця — лише за помилки джерел, як раніше)")
    s = sp.add_parser("nabir")
    s.add_argument("ident")
    s.add_argument("-n", type=int, default=5)
    s = sp.add_parser("ostannii")
    s.add_argument("ident")
    s.add_argument("--imia")
    s.add_argument("--json", action="store_true")
    s = sp.add_parser("poshuk")
    s.add_argument("tekst")
    s.add_argument("--org")
    s.add_argument("--vid")
    s.add_argument("--rows", type=int, default=20)
    s = sp.add_parser("org")
    s.add_argument("org")
    s.add_argument("--vid")
    s.add_argument("--rows", type=int, default=50)
    a = ap.parse_args()
    try:
        return {"stan": stan, "nabir": nabir, "ostannii": ostannii, "poshuk": poshuk, "org": org}[a.kom](a) or 0
    except RuntimeError as e:
        print(f"Помилка: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
