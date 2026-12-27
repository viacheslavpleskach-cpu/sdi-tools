#!/usr/bin/env python3
"""Резервна копія проєкту «СДІ»: знімок конфігурації, маніфест GitHub, git bundle, перевірка втрат.

Автор: В'ячеслав Плескач. Версія 1.7.0 (27.12.2026; реєстр пропозицій, № 535, 536): стара копія завдання, яку видалено після
перестворення, і разове завдання, час якого минув, — не в «Зникло», а в «Не втрати». Нова команда `reiestr` і розділ ZMINY.md —
завдання знімка проти «Реєстр_запланованих_завдань.md» за ID: наявність, назва, розклад, стан.
Версія 1.6.0 (27.12.2026; реєстр пропозицій, № 531): ZMINY.md і `porivniaty` показують, що саме змінилося
в запланованих завданнях — поля (розклад, модель, сповіщення…) і рядки промту з початком кожного, а не лише назви файлів.
Версія 1.5.0 (27.12.2026; реєстр пропозицій, № 521, 522): змінений, але не прочитаний файл пам'яті —
рядок «неповно», а у знімку лишаються і старий текст, і його стара дата, тож наступний `plan` знову його називає (раніше дата
ставала новою, і пропуск не було видно). `z-zhurnalu` бере з журналу також інструкцію проєкту (project_info) і перелік пам'яті (memory_list).
Версія 1.4.0 (27.12.2026; реєстр пропозицій, № 469, 519): `plan --proekt` — які документи проєкту змінилися
після знімка, за updated_at з project_info (дати зберігаються в proekt/proekt.json); незмінений документ, якого немає в сесії,
береться з попереднього знімка без рядка «неповно». Нова команда `z-zhurnalu` — тексти project_read, memory_read і list_triggers
дослівно з журналу сесії, без переписування.
Версія 1.3.0 (26.12.2026; реєстр пропозицій, № 468, 473): `zavdannia` — вимкнене чи прострочене завдання названо
архівним, параметри друкуються лише з --arkhivne; окремо — прив'язка до комп'ютера й до чату. ZMINY.md — скіли Anthropic, перестворені
(та сама назва) й перейменовані завдання не в «Зникло», а в «Не втрати».
Версія 1.2.0 (26.12.2026): `zibraty --pryznachennia "…"` — для чого зроблено позаплановий знімок
(напр. зовнішній аудит); рядок у README_ВІДНОВЛЕННЯ.md і MANIFEST.json, наступний знімок без параметра його прибирає.
1.1.1 (22.12.2026): документи проєкту з крапками в назві (у /mnt/project «14-19.12.2026.md» →
«14-19_12_2026.md») знаходяться в `zibraty` і `perevirka`; скіл Anthropic «google-workspace» і будь-який скіл, дослівно
однаковий з /mnt/skills, не вважається скілом користувача (стара копія зі знімка прибирається).
1.1.0 (20.12.2026): `github` складає перелік репозиторіїв і без list_repos — зі звіту NAS
(nas/stan.json — дзеркало бачить усі репозиторії власників) і, якщо інших джерел немає, з попереднього знімка.
1.0.2 (15.12.2026): SHA256SUMS і ZMINY — лише розділи знімка (без ruchne/ і nas/). Лише стандартна бібліотека Python, git і gh.

Що робить. Частину проєкту видно лише через інструменти Claude: інструкцію й документи проєкту,
пам'ять, заплановані завдання, перелік скілів і плагінів. Claude складає їх у «проміжну теку»
(staging, формат — `opys` нижче і SKILL.md скіла «sdi-backup»). Скрипт перетворює її на впорядкований
знімок у робочій копії приватного репозиторію sdi-backup, додає те, що є на диску сесії
(скіли користувача й плагіни з кешу synced, документи з /mnt/project), маніфест GitHub через `gh api`,
README_ВІДНОВЛЕННЯ.md, MANIFEST.json, SHA256SUMS.txt і ZMINY.md (що змінилося від попереднього знімка).

Команди (запуск: python3 -I sdi_backup.py <команда> …, з іншої теки):
  opys                      формат проміжної теки
  plan                      які файли пам'яті, промти завдань і документи проєкту треба вивантажити (решта — з попереднього знімка)
  z-zhurnalu --staging DIR  вивід project_read, memory_read, list_triggers, memory_list, project_info з журналу сесії → проміжна тека
  rozibraty DUMP… --kudy D  дамп «=== шлях ===» (кілька файлів пам'яті чи промтів одним Write) → окремі файли
  github  --out DIR         маніфест репозиторіїв через gh api (видимість, HEAD, workflow і їх стан, назви
                            секретів і змінних, Pages, rulesets, релізи з активами); копії .github/workflows;
                            перелік — list_repos (--repozytorii) ∪ --repos ∪ звіт NAS (--nas-stan), а якщо всі
                            порожні — попередній знімок (--poperednii); результат — <out>/repozytorii.json
  zibraty --znimok DIR      оновити знімок із проміжної теки, кешу скілів і маніфесту GitHub
  bundli  --out DIR         git bundle репозиторіїв не більших за --limit-mb (решта — рецепт відновлення)
  vydannia                  опублікувати bundle як реліз bundli-РРРР-ММ у sdi-backup і лишити останні N
  zip     --znimok DIR      архів знімка для Google Диска (без .git)
  perevirka --znimok DIR    живий стан (проміжна тека + маніфест GitHub) проти знімка: що зникло чи змінилося
  reiestr --znimok DIR      завдання знімка (або --zavdannia FILE) проти реєстру завдань (або --reiestr FILE): чого немає, назва, розклад, стан
  porivniaty A B            різниця двох знімків (теки чи zip), зокрема що змінилося в завданнях та їхніх промтах
  skil NAME --znimok DIR    ZIP скіла зі знімка, готовий до Customize → Skills → Upload a skill
  zavdannia ID --znimok DIR параметри create_trigger для відновлення завдання (вимкнене чи прострочене — лише з --arkhivne)

Коди виходу: 0 — гаразд; 1 — є втрати, помилки чи розбіжності (perevirka, zibraty, reiestr); 2 — помилка запуску.
"""
import argparse
import datetime
import difflib
import hashlib
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import zoneinfo

VERSIIA = "1.7.0"
KYIV = datetime.timezone(datetime.timedelta(hours=2))  # для дат у звітах достатньо (зима; влітку +3 — лише підпис)
SKRYPT_TEKA = pathlib.Path(__file__).resolve().parent
SHABLON = SKRYPT_TEKA.parent / "shablon_vidnovlennia.md"

# Розділи знімка. Усе, що поза цими теками й файлами, скрипт не чіпає (напр. ruchne/ — довідки, які веде людина).
ROZDILY = ("proekt", "pamiat", "skily", "zavdannia", "github", "konektory", "infrastruktura")
SLUZHBOVI = ("README_ВІДНОВЛЕННЯ.md", "MANIFEST.json", "SHA256SUMS.txt", "ZMINY.md")
# Поля завдання, що змінюються з кожним запуском — у знімок не потрапляють, щоб git показував лише справжні зміни.
ZAVDANNIA_ZAIVI = {"next_run_at", "last_run", "last_fired_at", "updated_at_run", "spend_tags", "api_token_hint",
                   "creator", "extra_marketplaces", "enabled_plugins", "browser_site_grants"}
# Межі розділу «Завдання: що змінилося» (№ 531): рядків промту на завдання, замін у рядку, знаків фрагмента.
RIADKIV_PROMTU, ZAMIN_U_RIADKU, ZNAKIV_FRAHMENTA = 12, 3, 160
# Скіли Anthropic у кеші synced — не копіюються (відновлюються самі); копіюються лише скіли користувача.
SKILY_ANTHROPIC = {"android-widget-builder", "artifact-emulator", "built-in-browser", "chrome-browser", "computer-use",
                   "deep-research", "docs", "docx", "google-workspace", "import-memory", "iphone-widget-builder", "morning", "pdf", "pptx",
                   "skill-creator", "video-making", "xlsx", "file-reading", "pdf-reading", "frontend-design",
                   "product-self-knowledge", "dataviz"}
# Плагіни, що відновлюються з власних репозиторіїв: зберігається лише версія і джерело, не файли.
PLAHINY_Z_REPO = {"sdi-tools": "viacheslavpleskach-cpu/sdi-tools", "edrsr-court-decisions": "viacheslavpleskach-cpu/edrsr-tool"}
DYSK_ID = re.compile(r"(?:drive\.google\.com/(?:drive/folders|file/d)/|docs\.google\.com/\w+/d/)([A-Za-z0-9_-]{25,44})|(?<![A-Za-z0-9_-])(1[A-Za-z0-9_-]{32})(?![A-Za-z0-9_-])")


def pomylka(tekst, kod=2):
    print("Помилка: " + tekst, file=sys.stderr)
    sys.exit(kod)


def sha256(shliakh):
    h = hashlib.sha256()
    with open(shliakh, "rb") as f:
        for shmatok in iter(lambda: f.read(1 << 20), b""):
            h.update(shmatok)
    return h.hexdigest()


def chytaty_json(shliakh, typove=None):
    p = pathlib.Path(shliakh)
    if not p.exists():
        return typove
    return json.loads(p.read_text(encoding="utf-8-sig"))


def pysaty_json(shliakh, dani):
    p = pathlib.Path(shliakh)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dani, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def pysaty(shliakh, tekst):
    p = pathlib.Path(shliakh)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(tekst if tekst.endswith("\n") else tekst + "\n", encoding="utf-8")


def bezpechnyi_shliakh(vidnosnyi):
    """Шлях з даних (пам'ять, документ) — лише всередині знімка."""
    chastyny = [c for c in pathlib.PurePosixPath(vidnosnyi.replace("\\", "/")).parts if c not in ("/", "")]
    if not chastyny or any(c in (".", "..") for c in chastyny):
        raise ValueError(f"недопустимий шлях: {vidnosnyi!r}")
    return pathlib.Path(*chastyny)


def sohodni():
    return datetime.datetime.now(KYIV).strftime("%Y-%m-%d")


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


# ---------------------------------------------------------------- опис проміжної теки

OPYS = """Проміжна тека (staging), яку складає Claude перед `zibraty` / `perevirka`. Усі файли — UTF-8.

proekt.json            {"nazva": "СДІ", "dokumenty": [{"path": "claude/…md", "updated_at": "…"}, …]}  — docs з Projects project_info
                       (без updated_at — created_at); самі назви рядками теж приймаються, але тоді plan не бачить, що змінилося.
                       Складає z-zhurnalu
instruktsiia.md        повний текст інструкції проєкту (поле instructions project_info) — дослівно
dokumenty/             тексти документів проєкту з тими самими назвами, що в "dokumenty" (claude/… → dokumenty/claude/…);
                       можна не створювати, якщо є --dokumenty /mnt/project (файли claude_<назва>.md; крапки в назві — «_»);
                       якщо теки немає — лише ті, що назвала plan (решта — з попереднього знімка)
dokumenty_onovleno.json {"claude/…md": "updated_at прочитаного тексту"} — пише z-zhurnalu, вручну не потрібен
korystuvach.md         налаштування користувача (userPreferences) — необов'язково; якщо немає, береться з попереднього знімка
pamiat_perelik.json    [{"path": "/projects/…/areas/x.md", "size": 1234, "updated": "2026-12-14"}, …]  — memory_list
pamiat/<path>          вміст файлів пам'яті (лише ті, що назвала команда plan; решта — з попереднього знімка)
zavdannia.json         [{…об'єкт list_triggers без derived_state.prompt…, "prompt_file": "zavdannia_prompty/<id>.txt"}, …]
                       усі сторінки list_triggers; промт — окремим файлом лише для завдань, які назвала plan
zavdannia_prompty/<id>.txt  промт завдання дослівно (derived_state.prompt)
skily_perelik.json     вивід ListSkills (необов'язково)
plahiny_perelik.json   вивід ListPlugins (необов'язково)
konektory.json         вивід ListConnectors (необов'язково)
repozytorii.json       вивід list_repos: {"repos": [{"full_name", "visibility", "pushed_at", …}]} — необов'язково:
                       без нього `github --nas-stan …` бере перелік дзеркала NAS (рядок у nedostupno.txt не потрібен)
nedostupno.txt         рядки «що не вдалося вивантажити — причина» (напр. «пам'ять — інструментів немає в сесії»)
"""


# ---------------------------------------------------------------- plan

def normalizuvaty_zavdannia(z):
    z = {k: v for k, v in z.items() if k not in ZAVDANNIA_ZAIVI}
    ds = dict(z.get("derived_state") or {})
    z["derived_state"] = ds
    for k in ("mcp_connections",):
        if isinstance(z.get(k), list):
            z[k] = sorted(({"name": c.get("name"), "connector_uuid": c.get("connector_uuid")} for c in z[k]),
                          key=lambda c: c["name"] or "")
    return z


def daty_dokumentiv(proekt):
    """{назва: updated_at (або created_at) чи None}. Елемент переліку — назва рядком або об'єкт docs з project_info."""
    rez = {}
    for d in (proekt or {}).get("dokumenty") or []:
        if isinstance(d, dict):
            rez[d["path"]] = d.get("updated_at") or d.get("created_at")
        else:
            rez[d] = None
    return rez


def chas(ryadok):
    """Мітка часу ISO → datetime з поясом; None — якщо її немає чи не розібрано."""
    try:
        t = datetime.datetime.fromisoformat((ryadok or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)


def nezminni_dokumenty(znimok, daty):
    """Документи, текст яких у знімку чинний: дата тексту в знімку збігається з живою.
    Знімки до 1.4.0 дат не мають: чинний — змінений раніше від початку доби знімка (за Києвом) і не названий у ньому неповним."""
    pr = chytaty_json(znimok / "proekt" / "proekt.json", {})
    ye = {d for d in daty if (znimok / "proekt" / "dokumenty" / bezpechnyi_shliakh(d)).exists()}
    if "dokumenty_onovleno" in pr:
        return {d for d in ye if daty[d] and pr["dokumenty_onovleno"].get(d) == daty[d]}
    man = chytaty_json(znimok / "MANIFEST.json", {})
    try:
        pochatok = datetime.datetime.strptime(man.get("data") or "", "%Y-%m-%d").replace(tzinfo=KYIV)
    except ValueError:
        return set()
    nepovni = [n for n in man.get("nedostupno") or [] if n.startswith("документ ")]
    return {d for d in ye if chas(daty[d]) and chas(daty[d]) < pochatok and not any(n.startswith(f"документ {d}:") for n in nepovni)}


def svizhyi(fail, data):
    """Чи файл теки на зразок /mnt/project не старіший за останню зміну документа (тека — знімок на початок відповіді)."""
    t = chas(data)
    return t is None or fail.stat().st_mtime >= t.timestamp()


def dokumenty_do_chytannia(znimok, daty, teka):
    """Документи, які треба прочитати через project_read: змінені після знімка, а в теці документів їх немає або там старіший текст."""
    nezminni = nezminni_dokumenty(znimok, daty)
    rez = []
    for d in sorted(set(daty) - nezminni):
        f = fail_dokumenta(teka, d, daty) if teka else None
        if f is None or not svizhyi(f, daty[d]):
            rez.append(d)
    return rez, nezminni


def pamiat_ta_sama(stara, p):
    """Чи запис переліку пам'яті зі знімка — про ту саму версію файлу, що й у memory_list."""
    return bool(stara) and stara.get("updated") == p.get("updated") and stara.get("size") == p.get("size")


def cmd_plan(a):
    znimok = pathlib.Path(a.znimok)
    poperedni_pam = {p["path"]: p for p in chytaty_json(znimok / "pamiat" / "_perelik.json", [])}
    potribno_pam, potribno_zav = [], []
    if a.pamiat_perelik:
        for p in chytaty_json(a.pamiat_perelik, []):
            stara = poperedni_pam.get(p["path"])
            fail = znimok / "pamiat" / bezpechnyi_shliakh(p["path"])
            if not pamiat_ta_sama(stara, p) or not fail.exists():
                potribno_pam.append(p["path"])
    poperedni_zav = {z["id"]: z for z in chytaty_json(znimok / "zavdannia" / "zavdannia.json", [])}
    if a.zavdannia_perelik:
        for z in chytaty_json(a.zavdannia_perelik, []):
            stare = poperedni_zav.get(z["id"])
            if not stare or stare.get("updated_at") != z.get("updated_at") or not (stare.get("derived_state") or {}).get("prompt"):
                potribno_zav.append(z["id"])
    rez = {"pamiat": potribno_pam, "zavdannia": potribno_zav}
    if a.proekt:
        daty = daty_dokumentiv(chytaty_json(a.proekt))
        if not daty:
            pomylka(f"у {a.proekt} немає переліку документів")
        rez["dokumenty"], nezminni = dokumenty_do_chytannia(znimok, daty, a.dokumenty)
        bez_daty = sum(1 for d in daty.values() if not d)
        if bez_daty:
            print(f"увага: без updated_at — {bez_daty} документ(ів); чи змінилися вони, не видно", file=sys.stderr)
    if a.json:
        print(json.dumps(rez, ensure_ascii=False, indent=1))
    else:
        print(f"Пам'ять — вивантажити {len(potribno_pam)} файл(ів):")
        for p in potribno_pam:
            print("  " + p)
        print(f"Завдання — промти для {len(potribno_zav)}:")
        for z in potribno_zav:
            print("  " + z)
        if a.proekt:
            print(f"Документи — прочитати через project_read {len(rez['dokumenty'])} (усього {len(daty)}, не змінилися після знімка — {len(nezminni)}):")
            for d in rez["dokumenty"]:
                print("  " + d)
    return 0


# ---------------------------------------------------------------- rozibraty

ZAHOLOVOK = re.compile(r"^=== (.+?) ===$")


def cmd_rozibraty(a):
    """Файл-дамп із блоками «=== <шлях або id> ===» (як у виводі memory_read) → окремі файли.

    Так Claude записує вивід кількох викликів одним Write замість файлу на кожен запис. Рядок метаданих
    memory_read («[updated: …] [size: …] …») одразу після заголовка відкидається."""
    kudy = pathlib.Path(a.kudy)
    zapysano = 0
    for dump in a.dump:
        potochnyi, riadky = None, []

        def zberehty():
            nonlocal zapysano
            if potochnyi is None:
                return
            while riadky and not riadky[-1].strip():
                riadky.pop()
            rel = bezpechnyi_shliakh(potochnyi)
            if a.sufiks and not rel.name.endswith(a.sufiks):
                rel = rel.with_name(rel.name + a.sufiks)
            pysaty(kudy / rel, "\n".join(riadky) + "\n")
            zapysano += 1
        for riadok in pathlib.Path(dump).read_text(encoding="utf-8").splitlines():
            m = ZAHOLOVOK.match(riadok)
            if m:
                zberehty()
                potochnyi, riadky = m.group(1).strip(), []
                continue
            if potochnyi is not None and not riadky and riadok.startswith("[updated:"):
                continue
            if potochnyi is not None:
                riadky.append(riadok)
        zberehty()
    print(f"Записано файлів: {zapysano} → {kudy}")
    return 0


# ---------------------------------------------------------------- z-zhurnalu

# Дії, після яких прочитане раніше в тій самій сесії вже не чинне.
ZMINY_PAMIATI = {"memory_write", "memory_str_replace", "memory_append", "memory_delete"}
ZMINY_ZAVDAN = {"create_trigger", "update_trigger", "delete_trigger", "send_later"}
FILTRY_ZAVDAN = ("enabled", "recurring", "include_completed", "all_in_channel")
# Великий вивід середовище кладе у файл, а в журналі лишає лише початок і шлях.
ZBEREZHENO = re.compile(r"saved to:?\s+(/\S+?\.(?:txt|json))\.?(?=\s|$)")


def znaity_zhurnal(korin="~/.claude/projects"):
    """Журнал саме цієї сесії (за CLAUDE_CODE_SESSION_ID); чужих журналів не брати навіть тоді, коли вони поруч."""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID") or ""
    if not re.fullmatch(r"[\w-]+", sid):
        return None
    znaideno = sorted(pathlib.Path(os.path.expanduser(korin)).glob(f"*/{sid}.jsonl"))
    return znaideno[0] if len(znaideno) == 1 else None


def tekst_vyvodu(vmist):
    """Вміст tool_result: рядок або список блоків {"type": "text", "text": …}."""
    if isinstance(vmist, str):
        return vmist
    if isinstance(vmist, list):
        return "".join(b.get("text") or "" for b in vmist if isinstance(b, dict) and b.get("type") == "text")
    return ""


def povnyi_tekst(tekst, zhurnal):
    """Якщо середовище винесло вивід у файл — текст файла. Файл — лише з теки виводів цієї сесії; інакше ValueError."""
    if not tekst.lstrip().startswith(("<persisted-output>", "Error: result")):
        return tekst
    m = ZBEREZHENO.search(tekst)
    if not m:
        raise ValueError("вивід обрізано, а файла з повним текстом не названо")
    f = pathlib.Path(m.group(1)).resolve()
    if not f.is_relative_to(zhurnal.resolve().with_suffix("")) or not f.is_file():
        raise ValueError(f"повного тексту немає в теці виводів сесії: {m.group(1)}")
    tekst = f.read_text(encoding="utf-8")
    try:
        bloky = json.loads(tekst)
    except ValueError:
        return tekst
    return tekst_vyvodu(bloky) if isinstance(bloky, list) else tekst


def podii_zhurnalu(zhurnal):
    """(інструмент без префікса сервера, вхід, текст виводу чи ValueError) — успішні виклики в порядку журналу."""
    vyklyky = {}
    with open(zhurnal, encoding="utf-8") as f:
        for riadok in f:
            try:
                zapys = json.loads(riadok)
            except ValueError:
                continue  # останній рядок може бути ще недописаний
            vmist = (zapys.get("message") or {}).get("content") if isinstance(zapys, dict) else None
            for b in vmist if isinstance(vmist, list) else []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "tool_use":
                    vyklyky[b.get("id")] = ((b.get("name") or "").rsplit("__", 1)[-1], b.get("input") or {})
                elif b.get("type") == "tool_result" and not b.get("is_error") and b.get("tool_use_id") in vyklyky:
                    instrument, vkhid = vyklyky[b["tool_use_id"]]
                    try:
                        yield instrument, vkhid, povnyi_tekst(tekst_vyvodu(b.get("content")), zhurnal)
                    except (ValueError, OSError) as e:
                        yield instrument, vkhid, ValueError(str(e))


def json_vyvodu(tekst):
    """JSON-об'єкт на початку виводу (після нього середовище може дописати свої примітки)."""
    try:
        obiekt, _ = json.JSONDecoder().raw_decode(tekst.lstrip())
    except ValueError:
        obiekt = None
    if not isinstance(obiekt, dict):
        raise ValueError("вивід не є JSON-об'єктом")
    return obiekt


def bloky_pamiati(tekst, shliakhy):
    """Вивід memory_read → {шлях: текст або ValueError}. Межа блоку — заголовок «=== <запитаний шлях> ===» і під ним рядок
    «[updated: …]» чи «[error: …]»: такий самий заголовок усередині тексту файлу пам'яті блоку не ділить. Один шлях, заданий рядком, —
    без заголовка. Повноту тексту звіряє size (байти; кінцевий новий рядок файлу враховано або ні)."""
    if len(shliakhy) == 1 and tekst.startswith("[updated:"):
        tekst = f"=== {shliakhy[0]} ===\n{tekst}"
    riadky, mezhi = tekst.split("\n"), []
    for i, riadok in enumerate(riadky[:-1]):
        m = ZAHOLOVOK.match(riadok)
        if m and m.group(1) in shliakhy and riadky[i + 1].startswith(("[updated:", "[error:")):
            mezhi.append((i, m.group(1)))
    rez = {}
    for n, (i, shliakh) in enumerate(mezhi):
        kinets = mezhi[n + 1][0] if n + 1 < len(mezhi) else len(riadky)
        if riadky[i + 1].startswith("[error:"):
            rez[shliakh] = ValueError(riadky[i + 1].strip("[]"))
            continue
        syryi = "\n".join(riadky[i + 2:kinets])
        vmist = syryi.rstrip()
        rozmir = re.search(r"\[size: (\d+)", riadky[i + 1])
        brakuie = int(rozmir.group(1)) - len(vmist.encode("utf-8")) if rozmir else 0
        rez[shliakh] = vmist + "\n"
        if not 0 <= brakuie <= len(syryi) - len(vmist):
            rez[shliakh] = ValueError(f"текст не відповідає size (різниця {brakuie} байтів)")
    for s in shliakhy:
        rez.setdefault(s, ValueError("у виводі memory_read немає цього файлу"))
    return rez


def zavdannia_storinky(storinky):
    """Сторінки list_triggers {cursor запиту: відповідь} → (завдання, чи перелік повний): від першої сторінки за next_cursor."""
    zavdannia, cursor, buly = {}, None, set()
    while cursor in storinky and cursor not in buly:
        buly.add(cursor)
        s = storinky[cursor]
        for z_ in s.get("data") or []:
            zavdannia[z_["id"]] = z_
        if not s.get("has_more"):
            return list(zavdannia.values()), True
        cursor = s.get("next_cursor")
    return list(zavdannia.values()), False


RIADOK_PAMIATI = re.compile(r"^(/\S.*?)  \((\d+) bytes, updated (\S+)\)$")


def perelik_pamiati(storinky):
    """Сторінки memory_list {cursor запиту: вивід} → (записи, чи перелік повний). Наступна сторінка — cursor з останнім шляхом
    попередньої. Нерозпізнаний рядок останньої сторінки може означати, що далі є ще, — такий перелік повним не вважається."""
    zapysy, cursor, buly = {}, None, set()
    while cursor in storinky and cursor not in buly:
        buly.add(cursor)
        inshi, ostannii = 0, None
        for riadok in storinky[cursor].splitlines():
            m = RIADOK_PAMIATI.match(riadok.rstrip())
            if m:
                ostannii = m.group(1)
                zapysy[ostannii] = {"path": ostannii, "size": int(m.group(2)), "updated": m.group(3)}
            elif riadok.strip():
                inshi += 1
        if ostannii in storinky:
            cursor = ostannii
            continue
        return list(zapysy.values()), bool(zapysy) and not inshi
    return list(zapysy.values()), False


def zibraty_z_zhurnalu(zhurnal):
    """Останній чинний вивід кожного запису. Записане чи змінене після читання — у `zastarilo`: його треба прочитати ще раз."""
    d = {"dokumenty": {}, "pamiat": {}, "storinky": {}, "proekt": None, "instruktsiia": None, "perelik": {}, "pomylky": {}, "zastarilo": set()}

    def pryiniaty(vyd, kliuch, znachennia):
        if isinstance(znachennia, ValueError):
            if kliuch not in d[vyd]:
                d["pomylky"][kliuch] = str(znachennia)
            return
        d[vyd][kliuch] = znachennia
        d["pomylky"].pop(kliuch, None)
        d["zastarilo"].discard(kliuch)

    def zabuty(vyd, kliuch):
        if d[vyd].pop(kliuch, None) is not None:
            d["zastarilo"].add(kliuch)

    for instrument, vkhid, tekst in podii_zhurnalu(zhurnal):
        metod = vkhid.get("method") if instrument == "Projects" else None
        if metod == "project_read" and not vkhid.get("original"):
            shliakh = vkhid.get("path") or ""
            try:
                if isinstance(tekst, ValueError):
                    raise tekst
                o = json_vyvodu(tekst)
                if o.get("truncated"):
                    raise ValueError("текст документа обрізано")
                if not isinstance(o.get("content"), str):
                    fail = next((v for k, v in o.items() if k != "path" and isinstance(v, str) and v.startswith("/") and pathlib.Path(v).is_file()), None)
                    if fail is None:
                        raise ValueError("у виводі немає тексту документа")
                    o["content"] = pathlib.Path(fail).read_bytes().decode("utf-8")
                pryiniaty("dokumenty", o.get("path") or shliakh, (o["content"], o.get("updated_at") or o.get("created_at")))
            except (ValueError, OSError) as e:
                pryiniaty("dokumenty", shliakh, ValueError(str(e)))
        elif metod in ("project_write", "project_delete"):
            zabuty("dokumenty", vkhid.get("path"))
        elif metod == "project_info" and not isinstance(tekst, ValueError):
            try:
                o = json_vyvodu(tekst)
            except ValueError:
                continue
            if isinstance(o.get("instructions"), str) and o["instructions"].strip():
                d["instruktsiia"] = o["instructions"]
            if isinstance(o.get("docs"), list):
                d["proekt"] = {"nazva": o.get("name"), "dokumenty": [
                    {"path": x["path"], "updated_at": x.get("updated_at") or x.get("created_at")} for x in o["docs"]]}
        elif instrument == "memory_read":
            shliakhy = vkhid.get("path") or []
            shliakhy = [shliakhy] if isinstance(shliakhy, str) else shliakhy
            for s, vmist in ({s: tekst for s in shliakhy} if isinstance(tekst, ValueError) else bloky_pamiati(tekst, shliakhy)).items():
                pryiniaty("pamiat", s, vmist)
        elif instrument in ZMINY_PAMIATI:
            zabuty("pamiat", vkhid.get("path"))
            if d["perelik"]:
                d["perelik"] = {}
                d["zastarilo"].add("memory_list")
        elif instrument == "memory_list" and not vkhid.get("path_prefix") and not vkhid.get("include_preview"):
            if isinstance(tekst, ValueError):
                d["pomylky"]["memory_list"] = str(tekst)
                continue
            if not vkhid.get("cursor"):
                d["perelik"] = {}
            d["perelik"][vkhid.get("cursor") or None] = tekst
            d["pomylky"].pop("memory_list", None)
            d["zastarilo"].discard("memory_list")
        elif instrument == "list_triggers" and not any(vkhid.get(k) is not None for k in FILTRY_ZAVDAN):
            try:
                if isinstance(tekst, ValueError):
                    raise tekst
                if not vkhid.get("cursor"):
                    d["storinky"] = {}  # перелік читають заново — сторінки попереднього не змішувати
                d["storinky"][vkhid.get("cursor") or None] = json_vyvodu(tekst)
                d["pomylky"].pop("list_triggers", None)
                d["zastarilo"].discard("list_triggers")
            except ValueError as e:
                d["pomylky"]["list_triggers"] = str(e)
        elif instrument in ZMINY_ZAVDAN and d["storinky"]:
            d["storinky"] = {}
            d["zastarilo"].add("list_triggers")
    return d


def cmd_z_zhurnalu(a):
    """Тексти з журналу сесії → проміжна тека дослівно. Код 1 — чогось бракує (з --plan — лише з того, що назвала plan)."""
    zhurnal = pathlib.Path(a.zhurnal) if a.zhurnal else znaity_zhurnal()
    if zhurnal is None or not zhurnal.is_file():
        pomylka("журналу цієї сесії на диску немає" + (f" ({zhurnal})" if zhurnal else " (~/.claude/projects/*/<CLAUDE_CODE_SESSION_ID>.jsonl)")
                + " — записати тексти файлами або дампом для rozibraty")
    st = pathlib.Path(a.staging)
    d = zibraty_z_zhurnalu(zhurnal)
    if d["proekt"]:
        pysaty_json(st / "proekt.json", {**(chytaty_json(st / "proekt.json", {}) or {}), **d["proekt"]})
    if d["instruktsiia"]:
        pysaty(st / "instruktsiia.md", d["instruktsiia"])
    perelik, perelik_povnyi = perelik_pamiati(d["perelik"])
    if perelik_povnyi:
        pysaty_json(st / "pamiat_perelik.json", perelik)
    onovleno = chytaty_json(st / "dokumenty_onovleno.json", {})
    for nazva, (tekst, data) in d["dokumenty"].items():
        f = st / "dokumenty" / bezpechnyi_shliakh(nazva)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(tekst.encode("utf-8"))
        onovleno.pop(nazva, None)
        if data:
            onovleno[nazva] = data
    for nazva in d["zastarilo"]:  # текст, записаний попереднім запуском команди, після зміни вже не чинний
        if nazva in onovleno:
            del onovleno[nazva]
            (st / "dokumenty" / bezpechnyi_shliakh(nazva)).unlink(missing_ok=True)
        elif nazva.startswith("/"):
            (st / "pamiat" / bezpechnyi_shliakh(nazva)).unlink(missing_ok=True)
    if onovleno or (st / "dokumenty_onovleno.json").exists():
        pysaty_json(st / "dokumenty_onovleno.json", onovleno)
    for shliakh, tekst in d["pamiat"].items():
        pysaty(st / "pamiat" / bezpechnyi_shliakh(shliakh), tekst)
    zauvahy = [f"{k}: {v}" for k, v in sorted(d["pomylky"].items())]
    zauvahy += [f"{k}: змінено після читання в цій сесії — прочитати ще раз" for k in sorted(d["zastarilo"])]
    zavdannia, povnyi = zavdannia_storinky(d["storinky"])
    zbii_perelikiv = bool({"list_triggers", "memory_list"} & (d["zastarilo"] | set(d["pomylky"]))
                          or d["storinky"] and not povnyi or d["perelik"] and not perelik_povnyi)
    if d["perelik"] and not perelik_povnyi:
        zauvahy.append(f"memory_list: перелік неповний або незнайомого вигляду ({len(perelik)} файлів) — pamiat_perelik.json не записано")
    if povnyi:
        dlia_znimka = []
        for z_ in zavdannia:
            if not re.fullmatch(r"[\w-]+", z_["id"]):
                pomylka(f"недопустимий id завдання: {z_['id']!r}")
            ds = dict(z_.get("derived_state") or {})
            prompt = ds.pop("prompt", None)
            z_ = {**z_, "derived_state": ds}
            if prompt:
                z_["prompt_file"] = f"zavdannia_prompty/{z_['id']}.txt"
                pysaty(st / z_["prompt_file"], prompt)
            dlia_znimka.append(z_)
        # порядок ключів — як у list_triggers: інакше рядок «сповіщення» в zavdannia/prompty/*.md змінився б у всіх завданнях
        pysaty(st / "zavdannia.json", json.dumps(dlia_znimka, ensure_ascii=False, indent=1))
    elif d["storinky"]:
        zauvahy.append(f"list_triggers: прочитано не всі сторінки ({len(zavdannia)} завдань) — zavdannia.json не записано, дочитати за next_cursor")
    print(f"З журналу {zhurnal.name}: документів — {len(d['dokumenty'])}, файлів пам'яті — {len(d['pamiat'])}, "
          f"завдань — {len(zavdannia) if povnyi else 0}" + (f"; перелік документів — {len(d['proekt']['dokumenty'])}" if d["proekt"] else "")
          + (f"; перелік пам'яті — {len(perelik)}" if perelik_povnyi else "") + ("; інструкція" if d["instruktsiia"] else ""))
    for x in zauvahy:
        print("  увага: " + x)
    if not a.plan:
        return 1 if zauvahy else 0
    plan = chytaty_json(a.plan)
    if plan is None:
        pomylka(f"немає {a.plan} (вивід plan --json)")
    brakuie = [f"документ {x}" for x in plan.get("dokumenty", []) if not (st / "dokumenty" / bezpechnyi_shliakh(x)).exists()]
    brakuie += [f"пам'ять {x}" for x in plan.get("pamiat", []) if not (st / "pamiat" / bezpechnyi_shliakh(x)).exists()]
    brakuie += [f"промт {x}" for x in plan.get("zavdannia", []) if not (st / "zavdannia_prompty" / f"{x}.txt").exists()]
    print(f"За планом бракує: {len(brakuie)}")
    for x in brakuie:
        print("  " + x)
    return 1 if brakuie or zbii_perelikiv else 0


# ---------------------------------------------------------------- github

def gh(shliakh, *, paginate=False, syrove=False):
    cmd = ["gh", "api", shliakh]
    if paginate:
        cmd.append("--paginate")
    if syrove:
        cmd += ["-H", "Accept: application/vnd.github.raw"]
    r = run(cmd)
    if r.returncode != 0:
        povidomlennia = (r.stderr or r.stdout).strip().splitlines()
        raise RuntimeError(povidomlennia[-1] if povidomlennia else f"gh api {shliakh}: код {r.returncode}")
    if syrove:
        return r.stdout
    tekst = r.stdout.strip()
    if not tekst:
        return None
    if paginate and tekst.startswith("[") and "][" in tekst:
        tekst = "[" + tekst[1:-1].replace("][", ",") + "]"
    return json.loads(tekst)


def manifest_repo(povna_nazva, out):
    m = {"repo": povna_nazva, "pomylky": {}}

    def sproba(kliuch, fn):
        try:
            m[kliuch] = fn()
        except Exception as e:  # noqa: BLE001 — помилку записуємо в маніфест і йдемо далі
            tekst = str(e)
            if "not permitted through this proxy" in tekst:
                # шлях API закрито в середовищі сесії (секрети, змінні, Pages) — не збій репозиторію
                m.setdefault("nedostupno_v_sesii", []).append(kliuch)
            elif kliuch == "rulesets" and "Upgrade to GitHub Pro" in tekst:
                m[kliuch] = []  # приватний репозиторій на плані Free: rulesets недоступні, тобто їх немає
            elif kliuch == "zakhyst_gilky" and "Branch not found" in tekst:
                m[kliuch] = None  # порожній репозиторій без гілки
            else:
                m["pomylky"][kliuch] = tekst[:300]

    sproba("info", lambda: {k: v for k, v in gh(f"repos/{povna_nazva}").items() if k in (
        "full_name", "private", "visibility", "description", "homepage", "default_branch", "size", "archived",
        "has_pages", "has_issues", "has_wiki", "topics", "created_at", "pushed_at", "fork", "allow_forking")})
    if "info" not in m:
        return m
    gilka = m["info"]["default_branch"]
    sproba("gilky", lambda: {b["name"]: b["commit"]["sha"] for b in gh(f"repos/{povna_nazva}/branches?per_page=100", paginate=True)})
    sproba("tegy", lambda: {t["name"]: t["commit"]["sha"] for t in gh(f"repos/{povna_nazva}/tags?per_page=100", paginate=True)})
    sproba("workflows", lambda: sorted(({"name": w["name"], "path": w["path"], "state": w["state"]}
                                        for w in gh(f"repos/{povna_nazva}/actions/workflows?per_page=100")["workflows"]),
                                       key=lambda w: w["path"]))
    sproba("sekrety_nazvy", lambda: sorted(s["name"] for s in gh(f"repos/{povna_nazva}/actions/secrets?per_page=100")["secrets"]))
    sproba("zminni", lambda: {v["name"]: v["value"] for v in gh(f"repos/{povna_nazva}/actions/variables?per_page=100")["variables"]})
    if m["info"].get("has_pages"):
        sproba("pages", lambda: {k: v for k, v in gh(f"repos/{povna_nazva}/pages").items()
                                 if k in ("build_type", "source", "cname", "https_enforced", "html_url")})
    sproba("rulesets", lambda: [{k: r.get(k) for k in ("id", "name", "target", "enforcement")}
                                for r in (gh(f"repos/{povna_nazva}/rulesets") or [])])
    sproba("zakhyst_gilky", lambda: bool(gh(f"repos/{povna_nazva}/branches/{gilka}")["protected"]))
    sproba("bezpeka", lambda: (gh(f"repos/{povna_nazva}").get("security_and_analysis") or {}))

    def relizy():
        rez = []
        for r in gh(f"repos/{povna_nazva}/releases?per_page=100", paginate=True) or []:
            rez.append({"tag": r["tag_name"], "name": r.get("name"), "draft": r.get("draft"), "prerelease": r.get("prerelease"),
                        "published_at": r.get("published_at"),
                        "assets": sorted(({"name": x["name"], "size": x["size"], "digest": x.get("digest"),
                                           "updated_at": x.get("updated_at")} for x in r.get("assets", [])),
                                         key=lambda x: x["name"])})
        return sorted(rez, key=lambda r: r["tag"])
    sproba("relizy", relizy)

    # копії workflow-файлів (вони і в bundle, але тут — завжди свіжі й видно diff)
    teka = out / povna_nazva.replace("/", "__") / "workflows"
    for w in m.get("workflows", []):
        if not w["path"].startswith(".github/workflows/"):
            continue  # динамічні процеси GitHub (Pages, Dependabot) файлу не мають
        try:
            pysaty(teka / pathlib.Path(w["path"]).name, gh(f"repos/{povna_nazva}/contents/{w['path']}?ref={gilka}", syrove=True))
        except Exception as e:  # noqa: BLE001
            m["pomylky"]["workflow:" + w["path"]] = str(e)[:300]
    if not m["pomylky"]:
        del m["pomylky"]
    return m


def repozytorii_z_nas(shliakh):
    """Імена репозиторіїв зі звіту NAS (sdi-backup nas/stan.json): дзеркало щодня бере перелік через API власників,
    тож бачить і репозиторії, не підключені до сесії. Повертає (імена, час звіту) або ([], None)."""
    s = chytaty_json(shliakh, {}) or {}
    dz = s.get("dzerkalo") or {}
    imena = set(dz.get("spysok") or []) | set((dz.get("head") or {}).keys()) | set(dz.get("z_pomylkoiu") or [])
    return sorted(i for i in imena if "/" in i), s.get("chas")


def imena_z_pereliku(dani):
    spysok = dani.get("repos") if isinstance(dani, dict) else dani
    return [(r["full_name"], r.get("visibility")) for r in (spysok or []) if isinstance(r, dict) and r.get("full_name")]


def zibraty_perelik(a):
    """Перелік репозиторіїв для маніфесту: {ім'я: {"dzherela": […], "visibility": …}} (без урахування регістру).
    Порядок важить лише для написання імені: NAS і попередній знімок мають канонічне написання власника."""
    perelik, poperedzhennia = {}, []

    def dodaty(imia, dzherelo, vydymist=None):
        kliuch = imia.lower()
        zapys = perelik.setdefault(kliuch, {"imia": imia, "dzherela": [], "visibility": None})
        if dzherelo not in zapys["dzherela"]:
            zapys["dzherela"].append(dzherelo)
        zapys["visibility"] = zapys["visibility"] or vydymist

    if a.nas_stan:
        if pathlib.Path(a.nas_stan).exists():
            imena, chas = repozytorii_z_nas(a.nas_stan)
            for i in imena:
                dodaty(i, "NAS")
            if not imena:
                poperedzhennia.append(f"у {a.nas_stan} немає переліку дзеркала")
            elif chas:
                try:
                    vik = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(chas.replace("Z", "+00:00"))).days
                except ValueError:
                    vik = None
                if vik is not None and vik > 3:
                    poperedzhennia.append(f"звіт NAS давній ({chas[:10]}, {vik} дн.) — нові репозиторії могли не потрапити")
        else:
            poperedzhennia.append(f"немає {a.nas_stan} — звіту NAS у знімку ще немає")
    if a.repozytorii:
        if pathlib.Path(a.repozytorii).exists():
            for i, v in imena_z_pereliku(chytaty_json(a.repozytorii, {})):
                dodaty(i, "list_repos", v)
        else:
            print(f"Немає {a.repozytorii} (list_repos у сесії немає) — перелік з інших джерел")
    for i in [r.strip() for r in (a.repos or "").split(",") if r.strip()]:
        dodaty(i, "--repos")
    poperednii = []
    if a.poperednii:
        poperednii = imena_z_pereliku(chytaty_json(pathlib.Path(a.poperednii) / "github" / "repozytorii.json", {}))
    if perelik:
        vidomi = {z["imia"].lower() for z in perelik.values()}
        for i, v in poperednii:  # лише видимість; імена з попереднього знімка — не джерело, коли є живі
            if i.lower() in perelik:
                perelik[i.lower()]["visibility"] = perelik[i.lower()]["visibility"] or v
        znykli = sorted(i for i, _ in poperednii if i.lower() not in vidomi)
        if znykli and any("NAS" in z["dzherela"] for z in perelik.values()):
            poperedzhennia.append("є в попередньому знімку, але немає в живому переліку: " + ", ".join(znykli))
    else:
        for i, v in poperednii:
            dodaty(i, "попередній знімок", v)
        if poperednii:
            poperedzhennia.append("живого переліку немає (ні list_repos, ні звіту NAS) — узято перелік попереднього знімка")
    return perelik, poperedzhennia


def cmd_github(a):
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    perelik, poperedzhennia = zibraty_perelik(a)
    if not perelik:
        pomylka("не задано репозиторіїв (--repozytorii staging/repozytorii.json, --nas-stan sdi-backup/nas/stan.json, "
                "--poperednii <знімок> або --repos owner/repo,…)")
    dzherela = {}
    for z in perelik.values():
        for d in z["dzherela"]:
            dzherela[d] = dzherela.get(d, 0) + 1
    print(f"Перелік: {len(perelik)} репозиторіїв (" + ", ".join(f"{d} — {n}" for d, n in sorted(dzherela.items())) + ")")
    for p in poperedzhennia:
        print("  увага: " + p)
    zvit = {"zibrano": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "repozytorii": {},
            "perelik": {"dzherela": dzherela, "poperedzhennia": poperedzhennia}}
    bez_dostupu, spysok = [], []
    for z in sorted(perelik.values(), key=lambda z: z["imia"].lower()):
        r = z["imia"]
        m = manifest_repo(r, out)
        if "info" not in m:
            bez_dostupu.append(r)
        pysaty_json(out / r.replace("/", "__") / "manifest.json", m)
        zvit["repozytorii"][r] = {"dostup": "info" in m, "pomylky": sorted((m.get("pomylky") or {}).keys()),
                                  "nedostupno_v_sesii": m.get("nedostupno_v_sesii", []), "dzherela": z["dzherela"]}
        info = m.get("info") or {}
        spysok.append({"full_name": r, "visibility": info.get("visibility") or z["visibility"], "dzherela": z["dzherela"]})
        print(f"{r}: {'гаразд' if 'info' in m and not m.get('pomylky') else ('частково: ' + ', '.join(m['pomylky']) if 'info' in m else 'немає доступу')}")
    pysaty_json(out / "_zvit.json", zvit)
    pysaty_json(out / "repozytorii.json", {"repos": spysok})
    if bez_dostupu:
        print("Без доступу (не підключено до сесії з правом запису — gh api відповідає 403):", ", ".join(bez_dostupu))
    return 1 if bez_dostupu else 0


# ---------------------------------------------------------------- zibraty

def kopiuvaty_teku(dzherelo, kudy, propuskaty=(".in_use", ".staging", "__pycache__")):
    if kudy.exists():
        shutil.rmtree(kudy)
    shutil.copytree(dzherelo, kudy, symlinks=False, ignore=shutil.ignore_patterns(*propuskaty))


def synced_teka(bazova):
    """~/.claude/skills/synced/<id_акаунта>/ — одна тека з ідентифікатором."""
    b = pathlib.Path(os.path.expanduser(bazova))
    if not b.exists():
        return None
    pidteky = [p for p in b.iterdir() if p.is_dir()]
    return pidteky[0] if len(pidteky) == 1 else (b if (b / "manifest.json").exists() or any(b.glob("*/SKILL.md")) else None)


def ye_anthropic(teka, vbudovani="/mnt/skills"):
    """Скіл Anthropic: названий у SKILY_ANTHROPIC або SKILL.md дослівно той самий, що у вбудованого з такою самою назвою.
    Лише збігу назви з вбудованим не досить: власник може мати свій скіл з такою назвою, і він має потрапити в копію."""
    if teka.name in SKILY_ANTHROPIC:
        return True
    svii = teka / "SKILL.md"
    return svii.exists() and any(p.read_bytes() == svii.read_bytes()
                                 for p in pathlib.Path(vbudovani).glob(f"*/{teka.name}/SKILL.md"))


def skily_korystuvacha(s):
    return sorted(p.name for p in s.iterdir()
                  if p.is_dir() and not p.name.startswith(".") and (p / "SKILL.md").exists() and not ye_anthropic(p))


def fail_dokumenta(teka, nazva, usi=()):
    """Файл документа проєкту в теці на зразок /mnt/project: «/» → «_»; середовище замінює на «_» і крапки в назві (крім
    розширення). Якщо та сама замінена назва відповідає ще одному документу з `usi`, файл не береться: чий він — невідомо."""
    def z_krapkamy(n):
        osnova, krapka, rozsh = n.replace("/", "_").rpartition(".")
        return osnova.replace(".", "_") + krapka + rozsh
    tochna = pathlib.Path(teka) / nazva.replace("/", "_")
    if tochna.exists():
        return tochna
    zaminena = pathlib.Path(teka) / z_krapkamy(nazva)
    if zaminena.exists() and not any(d != nazva and z_krapkamy(d) == zaminena.name for d in usi):
        return zaminena
    return None


def fail_index(korin):
    rez = {}
    for p in sorted(korin.rglob("*")):
        if p.is_file() and ".git" not in p.relative_to(korin).parts:
            rez[p.relative_to(korin).as_posix()] = sha256(p)
    return rez


def fail_index_znimka(korin):
    """Лише файли знімка (розділи й службові): ruchne/ веде власник, nas/ — щоденний звіт NAS (nas_zvit.py);
    їхні зміни між знімками не є пошкодженням і не мають потрапляти в ZMINY чи SHA256SUMS."""
    return {f: h for f, h in fail_index(korin).items() if f.split("/", 1)[0] in ROZDILY or f in SLUZHBOVI}


def instruktsiia(staging, proekt):
    """Текст інструкції: staging/instruktsiia.md (зручніше писати без екранування) або поле instruktsiia."""
    f = staging / "instruktsiia.md"
    return f.read_text(encoding="utf-8") if f.exists() else (proekt or {}).get("instruktsiia", "")


def zibraty_proekt(znimok, staging, dokumenty_teka, nedostupno):
    proekt = chytaty_json(staging / "proekt.json")
    teka = znimok / "proekt"
    if proekt is None:
        nedostupno.append("proekt.json немає — інструкцію й перелік документів узято з попереднього знімка")
        return
    pysaty(teka / "instruktsiia.md", instruktsiia(staging, proekt).rstrip() + "\n")
    korystuvach = staging / "korystuvach.md"
    if korystuvach.exists():
        shutil.copyfile(korystuvach, teka / "korystuvach.md")
    daty = daty_dokumentiv(proekt)
    perelik = sorted(daty)
    dok_teka = teka / "dokumenty"
    nezminni = nezminni_dokumenty(znimok, daty)
    stari_daty = chytaty_json(teka / "proekt.json", {}).get("dokumenty_onovleno", {})
    prochytano = chytaty_json(staging / "dokumenty_onovleno.json", {})
    novi, onovleno = {}, {}  # onovleno — дата саме того тексту, що ляже у знімок; невідома — не записується, і plan назве документ знову
    for nazva in perelik:
        rel = bezpechnyi_shliakh(nazva)
        stara, zhyva = dok_teka / rel, daty[nazva]
        dzh = staging / "dokumenty" / rel
        if dzh.exists():
            data = prochytano.get(nazva) or zhyva
            if chas(data) and chas(zhyva) and chas(data) < chas(zhyva):
                nedostupno.append(f"документ {nazva}: змінено після читання — у знімку старіший текст")
        else:
            dzh, data = (fail_dokumenta(dokumenty_teka, nazva, perelik) if dokumenty_teka else None), zhyva
            if dzh is None or not svizhyi(dzh, zhyva):
                if nazva in nezminni:
                    dzh = stara
                elif dzh is not None:
                    nedostupno.append(f"документ {nazva}: змінено після того, як складено {dokumenty_teka}, — у знімку старіший текст")
                    data = None
        if dzh is None:
            if stara.exists():
                novi[rel] = stara.read_bytes()
                data = stari_daty.get(nazva)
                nedostupno.append(f"документ {nazva}: тексту немає в проміжній теці — лишено копію з попереднього знімка")
            else:
                nedostupno.append(f"документ {nazva}: тексту немає ні в проміжній теці, ні в попередньому знімку")
                continue
        else:
            novi[rel] = dzh.read_bytes()
        if data:
            onovleno[nazva] = data
    if dok_teka.exists():
        shutil.rmtree(dok_teka)
    for rel, vmist in novi.items():
        (dok_teka / rel).parent.mkdir(parents=True, exist_ok=True)
        (dok_teka / rel).write_bytes(vmist)
    pysaty_json(teka / "proekt.json", {"nazva": proekt.get("nazva"), "dokumenty": perelik,
                                       **({"dokumenty_onovleno": onovleno} if any(daty.values()) else {})})


def zibraty_pamiat(znimok, staging, nedostupno):
    perelik = chytaty_json(staging / "pamiat_perelik.json")
    teka = znimok / "pamiat"
    if perelik is None:
        nedostupno.append("pamiat_perelik.json немає — пам'ять узято з попереднього знімка без змін")
        return
    stari = {p["path"]: p for p in chytaty_json(teka / "_perelik.json", [])}
    zbereg, zapysy = {}, []
    for p in perelik:
        rel = bezpechnyi_shliakh(p["path"])
        novyi = staging / "pamiat" / rel
        staryi = teka / rel
        if novyi.exists():
            zbereg[rel] = novyi.read_bytes()
        elif staryi.exists():
            zbereg[rel] = staryi.read_bytes()
            if not pamiat_ta_sama(stari.get(p["path"]), p):
                nedostupno.append(f"пам'ять {p['path']}: змінена, а нового тексту немає — лишено копію з попереднього знімка")
                p = stari.get(p["path"]) or {"path": p["path"]}  # дата саме того тексту, що у знімку
        else:
            nedostupno.append(f"пам'ять {p['path']}: вмісту немає ні в проміжній теці, ні в попередньому знімку")
        zapysy.append(p)
    if teka.exists():
        shutil.rmtree(teka)
    for rel, vmist in zbereg.items():
        (teka / rel).parent.mkdir(parents=True, exist_ok=True)
        (teka / rel).write_bytes(vmist)
    pysaty_json(teka / "_perelik.json", sorted(zapysy, key=lambda p: p["path"]))


def zibraty_skily(znimok, staging, skily_baza, plahiny_baza, nedostupno):
    teka = znimok / "skily"
    s = synced_teka(skily_baza) if skily_baza else None
    if s is None:
        nedostupno.append("кеш скілів (~/.claude/skills/synced) не знайдено — скіли користувача з попереднього знімка")
    else:
        kor = teka / "korystuvacha"
        nazvy = skily_korystuvacha(s)
        if kor.exists():
            for stara in sorted(kor.iterdir()):
                if stara.is_dir() and ye_anthropic(stara):
                    shutil.rmtree(stara)
                elif stara.is_dir() and stara.name not in nazvy:
                    nedostupno.append(f"скіл {stara.name}: є в попередньому знімку, але немає в кеші сесії — копію лишено (перевірити, чи скіл видалено свідомо)")
        for n in nazvy:
            kopiuvaty_teku(s / n, kor / n)
    p = synced_teka(plahiny_baza) if plahiny_baza else None
    if p is None:
        nedostupno.append("кеш плагінів (~/.claude/plugins/synced) не знайдено — плагіни з попереднього знімка")
    else:
        manifest = chytaty_json(p / "manifest.json", {})
        plahiny = []
        for pl in manifest.get("plugins", []):
            zapys = {k: pl.get(k) for k in ("pluginId", "name", "description", "version", "updatedAt", "marketplaceName", "marketplaceKind")}
            if pl.get("name") in PLAHINY_Z_REPO:
                zapys["dzherelo"] = "github:" + PLAHINY_Z_REPO[pl["name"]]
                pj = chytaty_json(p / pl["name"] / ".claude-plugin" / "plugin.json", {})
                zapys["versiia_plugin_json"] = pj.get("version")
            elif pl.get("marketplaceKind") == "other_catalog":
                zapys["dzherelo"] = "каталог Anthropic — встановити з каталогу плагінів"
            else:
                zapys["dzherelo"] = "лише claude.ai — файли в skily/plahiny/" + pl["name"]
                if (p / pl["name"]).exists():
                    kopiuvaty_teku(p / pl["name"], teka / "plahiny" / pl["name"])
            plahiny.append(zapys)
        pysaty_json(teka / "plahiny.json", sorted(plahiny, key=lambda z: z["name"] or ""))
    for nazva in ("skily_perelik.json", "plahiny_perelik.json"):
        if (staging / nazva).exists():
            shutil.copyfile(staging / nazva, teka / nazva)


def zibraty_zavdannia(znimok, staging, nedostupno):
    dani = chytaty_json(staging / "zavdannia.json")
    teka = znimok / "zavdannia"
    if dani is None:
        nedostupno.append("zavdannia.json немає — заплановані завдання з попереднього знімка")
        return
    poperedni = {z["id"]: z for z in chytaty_json(teka / "zavdannia.json", [])}
    rez = []
    for z in dani:
        pf = z.pop("prompt_file", None)
        z = normalizuvaty_zavdannia(z)
        prompt = None
        if pf and (staging / pf).exists():
            prompt = (staging / pf).read_text(encoding="utf-8")
        elif z["derived_state"].get("prompt"):
            prompt = z["derived_state"]["prompt"]
        else:
            stare = poperedni.get(z["id"])
            if stare and stare.get("updated_at") == z.get("updated_at") and stare["derived_state"].get("prompt"):
                prompt = stare["derived_state"]["prompt"]
            elif stare and stare["derived_state"].get("prompt"):
                prompt = stare["derived_state"]["prompt"]
                nedostupno.append(f"завдання «{z.get('name')}» ({z['id']}) змінене, а нового промту немає — лишено промт попереднього знімка")
            else:
                nedostupno.append(f"завдання «{z.get('name')}» ({z['id']}): промту немає")
        z["derived_state"]["prompt"] = (prompt or "").rstrip("\n")
        rez.append(z)
    rez.sort(key=lambda z: z["id"])
    pysaty_json(teka / "zavdannia.json", rez)
    # людська версія: одне .md на завдання
    md = teka / "prompty"
    if md.exists():
        shutil.rmtree(md)
    for z in rez:
        ds = z["derived_state"]
        rozklad = z.get("cron_expression") or (("один раз " + z["run_once_at"]) if z.get("run_once_at") else "без розкладу")
        holova = [f"# {z.get('name')}", "",
                  f"- id: `{z['id']}`", f"- розклад: `{rozklad}`", f"- увімкнено: {z.get('enabled')}",
                  f"- модель: {ds.get('model') or 'типова'}", f"- автоматичне схвалення: {ds.get('permission_mode') or 'ні'}",
                  f"- конектори: {', '.join(c['name'] for c in z.get('mcp_connections') or []) or '—'}",
                  f"- сповіщення: {json.dumps((z.get('notifications') or {}).get('channel'), ensure_ascii=False)}",
                  f"- прив'язка до комп'ютера: {(z.get('bound_device') or {}).get('display_name') or '—'}; теки: {', '.join(ds.get('folders') or []) or '—'}",
                  f"- постійна сесія: {z.get('persist_session')} ({z.get('persistent_session_id') or '—'})",
                  f"- створено: {z.get('created_at')}; змінено: {z.get('updated_at')}", "", "## Промт", "", ds.get("prompt") or "(промту немає)"]
        pysaty(md / nazva_promtu(z), "\n".join(holova))


def zibraty_infrastrukturu(znimok, staging, nedostupno):
    teka = znimok / "infrastruktura"
    for nazva in ("konektory.json",):
        if (staging / nazva).exists():
            (znimok / "konektory").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(staging / nazva, znimok / "konektory" / nazva)
    # перелік, складений `github` (list_repos ∪ звіт NAS), вже лежить у github/; проміжний — лише без маніфесту
    if (staging / "repozytorii.json").exists() and not (znimok / "github" / "repozytorii.json").exists():
        (znimok / "github").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(staging / "repozytorii.json", znimok / "github" / "repozytorii.json")
    # згадки тек і файлів Google Диска в усіх текстах знімка — щоб знати, які ресурси Диска потрібні
    zghadky = {}
    for p in sorted(znimok.rglob("*")):
        if not p.is_file() or p.suffix not in (".md", ".json", ".txt", ".yml") or ".git" in p.parts or p.parts[-2:-1] == ("infrastruktura",):
            continue
        try:
            tekst = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for m in DYSK_ID.finditer(tekst):
            ident = m.group(1) or m.group(2)
            # ідентифікатор Диска: є цифра, велика й мала латинська літера (відсікає назви репозиторіїв і хеші)
            if not (re.search(r"\d", ident) and re.search(r"[A-Z]", ident) and re.search(r"[a-z]", ident)):
                continue
            kontekst = tekst[max(0, m.start() - 80):m.end() + 10].replace("\n", " ")
            zghadky.setdefault(ident, {"fails": set(), "kontekst": kontekst})["fails"].add(p.relative_to(znimok).as_posix())
    riadky = ["# Google Диск: теки й файли, на які посилаються інструкція, документи, пам'ять, скіли й завдання", "",
              f"Зібрано автоматично {sohodni()} (sdi_backup.py {VERSIIA}). Вміст Диска в знімок не входить — лише перелік,",
              "щоб після втрати знати, що відновлювати. Посилання: https://drive.google.com/drive/folders/<id> або /file/d/<id>.", "",
              "| id | де згадано | контекст |", "|---|---|---|"]
    for ident, d in sorted(zghadky.items()):
        riadky.append(f"| `{ident}` | {', '.join(sorted(d['fails']))[:300]} | {d['kontekst'][:160].replace('|', '/')} |")
    pysaty(teka / "dysk_zghadky.md", "\n".join(riadky))
    if (staging / "nedostupno.txt").exists():
        nedostupno.extend(l.strip() for l in (staging / "nedostupno.txt").read_text(encoding="utf-8").splitlines() if l.strip())


def nazva_promtu(z):
    return re.sub(r"[^\w-]+", "_", z.get("name") or z["id"]).strip("_")[:60] + f"__{z['id'][-6:]}.md"


def chas(s):
    """Час ISO → datetime з поясом (без поясу — UTC); None, якщо його немає або не розібрано."""
    try:
        t = datetime.datetime.fromisoformat((s or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)


def zamina(z, stari_zav, novi_zav):
    """Чинна копія завдання z, якого вже немає: та сама назва, а завдання нове або (обидві копії були в знімку, № 535) створене пізніше."""
    stari_id = {x["id"] for x in stari_zav}
    for n in novi_zav:
        if n.get("name") != z.get("name") or n["id"] == z["id"]:
            continue
        if n["id"] not in stari_id:
            return n
        t_z, t_n = chas(z.get("created_at")), chas(n.get("created_at"))
        if t_z and t_n and t_n > t_z:
            return n
    return None


def ne_vtraty(vydaleno, anthropic, stari_zav, novi_zav, zaraz=None):
    """Файли, що зникли зі знімка, але не є втратою (№ 468, 535): {файл: пояснення}. anthropic — теки скілів Anthropic у попередньому знімку."""
    rez = {}
    novi_id, zaraz = {z["id"] for z in novi_zav}, zaraz or datetime.datetime.now(datetime.timezone.utc)
    prompty = {"zavdannia/prompty/" + nazva_promtu(z): z for z in stari_zav}
    for f in vydaleno:
        ch = f.split("/")
        if ch[:2] == ["skily", "korystuvacha"] and len(ch) > 2 and ch[2] in anthropic:
            rez[f] = "скіл Anthropic"
        elif f in prompty:
            z = prompty[f]
            if z["id"] in novi_id:
                rez[f] = "завдання перейменовано"
            elif zamina(z, stari_zav, novi_zav):
                rez[f] = "завдання перестворено з тією самою назвою"
            elif not z.get("cron_expression") and (t := chas(z.get("run_once_at"))) and t <= zaraz:
                # list_triggers ховає разові завдання, що спрацювали; зникле до свого часу лишається втратою
                rez[f] = f"разове завдання, час якого минув ({kyiv(t):%d.%m.%Y})"
    return rez


def zminy(stari, novi):
    dodano = sorted(set(novi) - set(stari))
    vydaleno = sorted(set(stari) - set(novi))
    zmineno = sorted(k for k in set(stari) & set(novi) if stari[k] != novi[k])
    return dodano, vydaleno, zmineno


def frahment(tekst, mezha=ZNAKIV_FRAHMENTA):
    tekst = " ".join(tekst.split())
    return f"«{tekst[:mezha].rstrip()}{'…' if len(tekst) > mezha else ''}»" if tekst else "(порожньо)"


def zaminy_riadka(bulo, stalo):
    """Що замінено в межах рядка промту — за словами, з трьома словами перед заміною: рядки промтів мають тисячі знаків, і їхні початки однакові."""
    a, b = re.findall(r"\s*\S+|\s+$", bulo), re.findall(r"\s*\S+|\s+$", stalo)
    ops = [o for o in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if o[0] != "equal"]
    rez = []
    for _, i1, i2, j1, j2 in ops[:ZAMIN_U_RIADKU]:
        pered = " ".join("".join(a[max(0, i1 - 3):i1]).split())
        x, y = "".join(a[i1:i2]), "".join(b[j1:j2])
        zamina = "лише пробіли" if x.split() == y.split() else f"{frahment(x, 80)} → {frahment(y, 80)}"
        rez.append((f"після «{pered}»: " if pered else "") + zamina)
    return "; ".join(rez) + (f"; … ще замін: {len(ops) - ZAMIN_U_RIADKU}" if len(ops) > ZAMIN_U_RIADKU else "")


def riznytsia_promtu(bulo, stalo):
    """→ [(«додано» / «вилучено» / «змінено», номер рядка, опис)]. Схожі рядки однієї ділянки — «змінено», решта — вилучено й додано."""
    A, B = bulo.split("\n"), stalo.split("\n")
    rez = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        pary, vid = {}, j1
        for i in range(i1, i2):
            for j in range(vid, j2):
                if difflib.SequenceMatcher(None, A[i].split(), B[j].split(), autojunk=False).ratio() >= 0.5:
                    pary[j], vid = i, j + 1
                    break
        rez += [("вилучено", i + 1, frahment(A[i])) for i in range(i1, i2) if i not in pary.values()]
        rez += [("змінено", j + 1, zaminy_riadka(A[pary[j]], B[j])) if j in pary else ("додано", j + 1, frahment(B[j])) for j in range(j1, j2)]
    return rez


def polia_zavdannia(z):
    ds = z.get("derived_state") or {}
    return {"назва": z.get("name"), "розклад": z.get("cron_expression") or z.get("run_once_at"), "увімкнено": "так" if z.get("enabled") else "ні",
            "модель": ds.get("model"), "автоматичне схвалення": ds.get("permission_mode"),
            "сповіщення": json.dumps((z.get("notifications") or {}).get("channel"), ensure_ascii=False, sort_keys=True),
            "конектори": ", ".join(sorted(c.get("name") or "?" for c in z.get("mcp_connections") or [])),
            "комп'ютер": (z.get("bound_device") or {}).get("display_name"), "теки": ", ".join(ds.get("folders") or []),
            "сесія": z.get("persistent_session_id")}


def zminy_zavdan(stari, novi):
    """Рядки розділу «Завдання: що змінилося» (№ 531). Перестворене завдання порівнюється з попереднім із тією самою назвою."""
    za_id, novi_id = {z["id"]: z for z in stari}, {z["id"] for z in novi}
    znykli = {}
    for z in stari:
        if z["id"] not in novi_id:
            znykli.setdefault(z.get("name"), []).append(z)
    riadky, kilkist = [], 0
    for z in novi:
        s = za_id.get(z["id"])
        perestvoreno = s is None and len(znykli.get(z.get("name"), [])) == 1
        if perestvoreno:
            s = znykli[z.get("name")][0]
        if s is None:
            continue
        ps, pn = polia_zavdannia(s), polia_zavdannia(z)
        opys = [f"{k}: {ps[k] or '—'} → {pn[k] or '—'}" for k in pn if (ps[k] or None) != (pn[k] or None)]
        bulo, stalo = ((x.get("derived_state") or {}).get("prompt") or "" for x in (s, z))
        rizn = riznytsia_promtu(bulo, stalo) if bulo != stalo else []
        zmist = [x for x in rizn if x[2] != "(порожньо)"]
        if rizn and not zmist:
            opys.append("промт — лише порожні рядки")
        rizn = zmist
        if rizn:
            opys.append("промт — " + ", ".join(f"{v}: {n}" for v in ("додано", "вилучено", "змінено") if (n := sum(1 for r in rizn if r[0] == v))))
        elif not opys and s.get("updated_at") != z.get("updated_at"):
            opys.append("поля й промт ті самі" if perestvoreno else "лише час оновлення")
        if not opys:
            continue
        kilkist += 1
        riadky.append(f"- **{z.get('name')}** (`{z['id']}`{', перестворено' if perestvoreno else ''}): " + "; ".join(opys))
        riadky += [f"  - {v}, рядок {n}: {o}" for v, n, o in rizn[:RIADKIV_PROMTU]]
        if len(rizn) > RIADKIV_PROMTU:
            riadky.append(f"  - … ще рядків: {len(rizn) - RIADKIV_PROMTU}")
    return ([f"## Завдання: що змінилося — {kilkist}"] + riadky) if riadky else []


# ---------------------------------------------------------------- завдання проти реєстру (№ 536)

REIESTR = "claude/Реєстр_запланованих_завдань.md"
TRIG = re.compile(r"trig_[A-Za-z0-9]+")
DNI = ("нд", "пн", "вт", "ср", "чт", "пт", "сб")
MISIATSI = ("січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня", "жовтня", "листопада", "грудня")


def kyiv(t):
    try:
        return t.astimezone(zoneinfo.ZoneInfo("Europe/Kyiv"))
    except zoneinfo.ZoneInfoNotFoundError:
        return t.astimezone(KYIV)


def pole_cron(s, vid, do):
    """Поле cron → множина чисел або None («будь-яке»); ValueError — вираз не з тих, якими задано розклади проєкту."""
    if s == "*":
        return None
    rez = set()
    for ch in s.split(","):
        a, _, b = ch.partition("-")
        rez |= set(range(int(a), int(b or a) + 1))
    if not rez or min(rez) < vid or max(rez) > do:
        raise ValueError(s)
    return rez


def rozklad_cron(vyraz):
    """Вираз cron → (час, дні тижня, числа, місяці) за Києвом; None — не зведено до одного запуску на день за Києвом."""
    m = re.fullmatch(r"CRON_TZ=(\S+)\s+(.+)", vyraz.strip())
    if not m or m.group(1) not in ("Europe/Kyiv", "Europe/Kiev"):
        return None
    try:
        khv, hod, chysla, misiatsi, dni = m.group(2).split()
        dni = pole_cron(dni, 0, 7)
        return (f"{int(hod):02d}:{int(khv):02d}", dni and {d % 7 for d in dni}, pole_cron(chysla, 1, 31), pole_cron(misiatsi, 1, 12))
    except ValueError:
        return None


def rozklad_reiestru(s):
    """Клітинка «Розклад» («вт, чт 06:47», «щодня 1–5 числа 07:45», «3 січня, квітня 10:37», «6-го 13:37») → те саме, що rozklad_cron."""
    m = re.search(r"\b(\d{1,2}):(\d{2})\b", s)
    if not m:
        return None
    pochatok = s[:m.start()].lower()
    slova = re.findall(r"[^\W\d_]+", pochatok)
    dni = {DNI.index(x) for x in slova if x in DNI} or None
    misiatsi = {MISIATSI.index(x) + 1 for x in slova if x in MISIATSI} or None
    chysla = set()
    for a, b in re.findall(r"(\d{1,2})(?:\s*[–-]\s*(\d{1,2}))?", pochatok):
        chysla |= set(range(int(a), int(b or a) + 1))
    if not (dni or chysla or "щодня" in slova):
        return None
    return (f"{int(m.group(1)):02d}:{m.group(2)}", dni, chysla or None, misiatsi)


def nazva_skhozha(a, b):
    """Чи та сама назва з поправкою на скорочення й відмінки: спільні початки слів — не менш як 60 % коротшої назви."""
    x, y = ({w[:4] for w in re.findall(r"\w+", s.lower()) if len(w) > 2} for s in (a, b))
    return not x or not y or len(x & y) >= 0.6 * min(len(x), len(y))


def riadky_reiestru(tekst):
    """Рядки таблиць реєстру з ID у першій клітинці: {id: {rozdil, nazva, rozklad, tekst}}. Чинна копія — перший ID; Actions і NAS ID не мають."""
    rez, rozdil = {}, ""
    for r in tekst.split("\n"):
        if r.startswith("## "):
            rozdil = r[3:].strip()
        if not r.startswith("|"):
            continue
        kl = [k.strip() for k in r.strip().strip("|").split("|")]
        m = TRIG.search(kl[0])
        if m and len(kl) > 1:
            rez.setdefault(m.group(), {"rozdil": rozdil, "nazva": re.sub(r"[\s(*]+$", "", kl[0][:m.start()]), "rozklad": kl[1], "tekst": r})
    return rez


def zvirka_reiestru(zavdannia, tekst, zaraz=None):
    """→ (розбіжності [(назва, id, що різниться)], проєктних, сторонніх). Лише наявність, назва, розклад, стан; зміст промтів — ні."""
    zaraz = zaraz or datetime.datetime.now(datetime.timezone.utc)
    proekty = [z["chat_project_id"] for z in zavdannia if z.get("chat_project_id")]
    nash = max(set(proekty), key=lambda x: (proekty.count(x), x)) if proekty else None
    svoi = {z["id"]: z for z in zavdannia if nash is None or z.get("chat_project_id") == nash}
    riadky, zghadani, rez = riadky_reiestru(tekst), set(TRIG.findall(tekst)), []
    for i, z in svoi.items():
        def dodaty(shcho):
            rez.append((z.get("name") or "?", i, shcho))
        r, uvimk, razove = riadky.get(i), z.get("enabled"), chas(z.get("run_once_at"))
        if r is None:
            if i not in zghadani:
                dodaty("у реєстрі немає")
            elif uvimk:
                dodaty("увімкнене, а в реєстрі лише згадане — власного рядка немає")
            continue
        if not nazva_skhozha(z.get("name") or "", r["nazva"]):
            dodaty(f"назва: у реєстрі «{r['nazva']}»")
        if not uvimk and z.get("ended_reason") != "run_once_fired" and not re.search(r"вимкнен|не спрацювало|auto_disabled", r["tekst"], re.I):
            dodaty(f"вимкнене{' (' + z['ended_reason'] + ')' if z.get('ended_reason') else ''}, а в реєстрі цього не позначено")
        if razove and not z.get("cron_expression"):
            t = kyiv(razove)
            if f"{t:%d.%m.%Y %H:%M}" not in r["tekst"]:
                dodaty(f"час: {t:%d.%m.%Y %H:%M}, у реєстрі — «{r['rozklad'][:60]}»")
        elif z.get("cron_expression"):
            a, b = rozklad_cron(z["cron_expression"]), rozklad_reiestru(r["rozklad"])
            if a is None or b is None:
                dodaty(f"розклад не розпізнано, звірити вручну: `{z['cron_expression']}` і «{r['rozklad'][:60]}»")
            elif a != b:
                dodaty(f"розклад: `{z['cron_expression']}`, у реєстрі — «{r['rozklad'][:60]}»")
    for i, r in riadky.items():
        if i in svoi:
            continue
        if not r["rozdil"].startswith("Одноразові"):
            rez.append((r["nazva"], i, "є в реєстрі, а чинного завдання немає"))
        elif not re.search(r"спрацю|перевірено|скасован|видален", r["tekst"], re.I):
            m = re.match(r"(\d{2})\.(\d{2})\.(\d{4})", r["rozklad"])
            mynulo = m and (int(m[3]), int(m[2]), int(m[1])) <= kyiv(zaraz).timetuple()[:3]
            rez.append((r["nazva"], i, "разове: час минув, а позначки «Спрацювало» немає" if mynulo else "разове: серед чинних немає, а час ще не настав"))
    return rez, len(svoi), len(zavdannia) - len(svoi)


def rozdil_reiestru(zavdannia, tekst, zaraz=None):
    rizn, svoi, storonni = zvirka_reiestru(zavdannia, tekst, zaraz)
    return ([f"## Завдання проти реєстру: розбіжностей — {len(rizn)}", f"Завдань проєкту — {svoi}, сторонніх — {storonni}. Звірено наявність, назву, розклад і стан; зміст промтів — ні."]
            + [f"- **{n}** (`{i}`): {shcho}" for n, i, shcho in rizn]), rizn


def cmd_reiestr(a):
    znimok, tmp = zavantazhyty_znimok(a.znimok) if a.znimok else (None, None)
    try:
        f_z = pathlib.Path(a.zavdannia) if a.zavdannia else znimok and znimok / "zavdannia" / "zavdannia.json"
        f_r = pathlib.Path(a.reiestr) if a.reiestr else znimok and znimok / "proekt" / "dokumenty" / REIESTR
        for f, shcho in ((f_z, "переліку завдань"), (f_r, "реєстру завдань")):
            if not f or not f.is_file():
                pomylka(f"немає {shcho}: {f or 'потрібен --znimok або файл'}")
        riadky, rizn = rozdil_reiestru(chytaty_json(f_z, []), f_r.read_text(encoding="utf-8"))
        print("\n".join(riadky))
        return 1 if rizn else 0
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def zhrupuvaty(shliakhy):
    rez = {}
    for s in shliakhy:
        rez.setdefault(s.split("/", 1)[0], []).append(s)
    return rez


def readme(znimok, manifest):
    try:
        tilo = SHABLON.read_text(encoding="utf-8")
    except FileNotFoundError:
        tilo = "(шаблон shablon_vidnovlennia.md не знайдено поруч зі скриптом — див. SKILL.md скіла «sdi-backup»)\n"
    k = manifest["kilkist"]
    holova = [f"# Резервна копія проєкту «СДІ» — знімок {manifest['data']}", "",
              "Автор: В'ячеслав Плескач. Зібрано скриптом `sdi_backup.py` " + VERSIIA + " (скіл «sdi-backup» плагіна sdi-tools).", "",
              "| Що | Скільки |", "|---|---|",
              f"| документи проєкту | {k['dokumenty']} |", f"| файли пам'яті | {k['pamiat']} |",
              f"| скіли користувача (лише claude.ai) | {k['skily']} |", f"| плагіни | {k['plahiny']} |",
              f"| заплановані завдання | {k['zavdannia']} |", f"| репозиторії в маніфесті GitHub | {k['repozytorii']} |", ""]
    if manifest.get("pryznachennia"):
        holova += [f"**Призначення знімка:** {manifest['pryznachennia']}", ""]
    if manifest.get("nedostupno"):
        holova += ["**Неповно в цьому знімку:**", ""] + [f"- {n}" for n in manifest["nedostupno"]] + [""]
    return "\n".join(holova) + "\n" + tilo


def cmd_zibraty(a):
    znimok = pathlib.Path(a.znimok)
    staging = pathlib.Path(a.staging)
    if not staging.is_dir():
        pomylka(f"немає проміжної теки {staging}")
    znimok.mkdir(parents=True, exist_ok=True)
    stari = fail_index_znimka(znimok)
    kor = znimok / "skily" / "korystuvacha"
    anthropic = {p.name for p in kor.iterdir() if p.is_dir() and ye_anthropic(p)} if kor.exists() else set()
    stari_zav = chytaty_json(znimok / "zavdannia" / "zavdannia.json", [])
    nedostupno = []
    zibraty_proekt(znimok, staging, a.dokumenty, nedostupno)
    zibraty_pamiat(znimok, staging, nedostupno)
    zibraty_skily(znimok, staging, a.skily, a.plahiny, nedostupno)
    zibraty_zavdannia(znimok, staging, nedostupno)
    if a.github:
        gh_teka = znimok / "github"
        stara = pathlib.Path(tempfile.mkdtemp(prefix="gh_staryi_"))
        if gh_teka.exists():
            shutil.copytree(gh_teka, stara / "g")
            shutil.rmtree(gh_teka)
        shutil.copytree(a.github, gh_teka)
        zv = chytaty_json(gh_teka / "_zvit.json", {})
        for r, d in (zv.get("repozytorii") or {}).items():
            if not d.get("dostup"):
                nazva = r.replace("/", "__")
                if (stara / "g" / nazva / "manifest.json").exists():
                    shutil.rmtree(gh_teka / nazva, ignore_errors=True)
                    shutil.copytree(stara / "g" / nazva, gh_teka / nazva)
                    nedostupno.append(f"GitHub {r}: немає доступу до API — лишено маніфест попереднього знімка")
                else:
                    nedostupno.append(f"GitHub {r}: немає доступу до API — маніфесту немає (підключити з правом запису)")
        shutil.rmtree(stara, ignore_errors=True)
    else:
        nedostupno.append("маніфест GitHub не оновлено (без --github) — лишено попередній")
    zibraty_infrastrukturu(znimok, staging, nedostupno)

    def lich(shliakh, glob="*"):
        p = znimok / shliakh
        return sum(1 for x in p.rglob(glob) if x.is_file()) if p.exists() else 0
    manifest = {
        "data": sohodni(), "skrypt": VERSIIA,
        "kilkist": {
            "dokumenty": lich("proekt/dokumenty"),
            "pamiat": lich("pamiat", "*.md"),
            "skily": sum(1 for x in (znimok / "skily" / "korystuvacha").iterdir() if x.is_dir()) if (znimok / "skily" / "korystuvacha").exists() else 0,
            "plahiny": len(chytaty_json(znimok / "skily" / "plahiny.json", [])),
            "zavdannia": len(chytaty_json(znimok / "zavdannia" / "zavdannia.json", [])),
            "repozytorii": sum(1 for x in (znimok / "github").iterdir() if x.is_dir()) if (znimok / "github").exists() else 0,
        },
        "nedostupno": nedostupno,
    }
    if " ".join((a.pryznachennia or "").split()):
        manifest["pryznachennia"] = " ".join(a.pryznachennia.split())
    # README, MANIFEST, SHA256SUMS — наприкінці; ZMINY — різниця з попереднім станом без службових файлів
    pysaty(znimok / "README_ВІДНОВЛЕННЯ.md", readme(znimok, manifest))
    novi = fail_index_znimka(znimok)
    for s in SLUZHBOVI:
        stari.pop(s, None)
        novi.pop(s, None)
    dodano, vydaleno, zmineno = zminy(stari, novi)
    novi_zav = chytaty_json(znimok / "zavdannia" / "zavdannia.json", [])
    ne_vtr = ne_vtraty(vydaleno, anthropic, stari_zav, novi_zav)
    vydaleno = [f for f in vydaleno if f not in ne_vtr]
    manifest["zminy"] = {"dodano": len(dodano), "vydaleno": len(vydaleno), "ne_vtraty": len(ne_vtr), "zmineno": len(zmineno)}
    riadky = [f"# Зміни знімка {manifest['data']} порівняно з попереднім", ""]
    if not stari:
        riadky.append("Перший знімок.")
    else:
        for nazva, spysok in (("Додано", dodano), ("Зникло", vydaleno), ("Змінено", zmineno)):
            riadky.append(f"## {nazva}: {len(spysok)}")
            for rozdil, fails in sorted(zhrupuvaty(spysok).items()):
                riadky.append(f"- **{rozdil}** ({len(fails)}): " + ", ".join(f"`{f}`" for f in fails[:25]) + (" …" if len(fails) > 25 else ""))
            riadky.append("")
        if ne_vtr:
            riadky += [f"## Не втрати: {len(ne_vtr)}"] + [f"- `{f}` — {p}" for f, p in ne_vtr.items()] + [""]
        z_zav = zminy_zavdan(stari_zav, novi_zav)
        riadky += z_zav + [""] if z_zav else []
    f_reiestru = znimok / "proekt" / "dokumenty" / REIESTR
    if f_reiestru.is_file():
        riadky += rozdil_reiestru(novi_zav, f_reiestru.read_text(encoding="utf-8"))[0] + [""]
    if nedostupno:
        riadky += ["## Неповно", ""] + [f"- {n}" for n in nedostupno]
    pysaty(znimok / "ZMINY.md", "\n".join(riadky))
    pysaty_json(znimok / "MANIFEST.json", manifest)
    sumy = fail_index_znimka(znimok)
    sumy.pop("SHA256SUMS.txt", None)
    pysaty(znimok / "SHA256SUMS.txt", "".join(f"{h}  {f}\n" for f, h in sorted(sumy.items())))
    print(json.dumps({"kilkist": manifest["kilkist"], "zminy": manifest["zminy"], "nedostupno": len(nedostupno)}, ensure_ascii=False))
    for n in nedostupno:
        print("  неповно: " + n)
    return 1 if nedostupno and a.suvoro else 0


# ---------------------------------------------------------------- bundli і vydannia

def cmd_bundli(a):
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rozmiry = {}
    if a.github:
        for m in pathlib.Path(a.github).glob("*/manifest.json"):
            d = chytaty_json(m, {})
            if d.get("info"):
                rozmiry[d["repo"]] = d["info"].get("size", 0) / 1024  # МБ (GitHub дає КБ, оцінка стисненої історії)
    repos = sorted(set(r.strip() for r in a.repos.split(",") if r.strip())) if a.repos else sorted(rozmiry)
    rez = {"data": sohodni(), "limit_mb": a.limit_mb, "repozytorii": {}}
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="bundli_"))
    try:
        for r in repos:
            mb = rozmiry.get(r)
            nazva = r.replace("/", "__")
            if mb is not None and mb > a.limit_mb:
                rez["repozytorii"][r] = {"stan": "zavelykyi", "rozmir_mb_github": round(mb, 1),
                                         "vidnovlennia": "дзеркало на NAS (nas_dzerkalo.py) або сам GitHub; bundle не робиться"}
                print(f"{r}: {mb:.0f} МБ > {a.limit_mb} — пропущено (дзеркало NAS)")
                continue
            dz = tmp / (nazva + ".git")
            kl = run(["git", "clone", "--mirror", "--quiet", f"https://github.com/{r}", str(dz)])
            if kl.returncode != 0:
                rez["repozytorii"][r] = {"stan": "pomylka", "pomylka": (kl.stderr.strip().splitlines() or ["?"])[-1][:300]}
                print(f"{r}: помилка клонування")
                continue
            fail = out / f"{nazva}.bundle"
            if not run(["git", "-C", str(dz), "for-each-ref"]).stdout.strip():
                rez["repozytorii"][r] = {"stan": "porozhnii", "vidnovlennia": "порожній репозиторій — лише створити з тією самою назвою й видимістю"}
                print(f"{r}: порожній — bundle не потрібен")
                shutil.rmtree(dz, ignore_errors=True)
                continue
            b = run(["git", "-C", str(dz), "bundle", "create", str(fail), "--all"])
            v = run(["git", "bundle", "verify", str(fail)], cwd=str(dz)) if b.returncode == 0 else b
            if b.returncode != 0 or v.returncode != 0:
                rez["repozytorii"][r] = {"stan": "pomylka", "pomylka": ((b.stderr or v.stderr).strip().splitlines() or ["?"])[-1][:300]}
                continue
            golovy = run(["git", "-C", str(dz), "for-each-ref", "--format=%(refname) %(objectname)"]).stdout.split("\n")
            rez["repozytorii"][r] = {"stan": "ok", "fail": fail.name, "rozmir": fail.stat().st_size, "sha256": sha256(fail),
                                     "golovy": {l.split(" ")[0]: l.split(" ")[1] for l in golovy if l.strip()}}
            shutil.rmtree(dz, ignore_errors=True)
            print(f"{r}: {fail.stat().st_size / 1048576:.1f} МБ")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    pysaty_json(out / "bundli.json", rez)
    pomylky = [r for r, d in rez["repozytorii"].items() if d["stan"] == "pomylka"]
    if pomylky:
        print("Помилки:", ", ".join(pomylky))
    return 1 if pomylky else 0


def cmd_vydannia(a):
    teka = pathlib.Path(a.dir)
    fails = sorted(str(p) for p in teka.glob("*.bundle")) + [str(teka / "bundli.json")]
    tag = a.tag or ("bundli-" + sohodni()[:7])
    isnuie = run(["gh", "release", "view", tag, "-R", a.repo]).returncode == 0
    if isnuie:
        r = run(["gh", "release", "upload", tag, "-R", a.repo, "--clobber", *fails])
    else:
        r = run(["gh", "release", "create", tag, "-R", a.repo, "--title", f"Git bundle репозиторіїв СДІ, {sohodni()}",
                 "--notes", "Повні копії репозиторіїв з історією (git bundle --all). Відновлення — README_ВІДНОВЛЕННЯ.md, розд. 4.",
                 *fails])
    if r.returncode != 0:
        pomylka("реліз не створено: " + (r.stderr.strip().splitlines() or ["?"])[-1], 1)
    print(f"Реліз {tag}: {len(fails)} файлів")
    # лишити останні N релізів bundli-*
    spysok = gh(f"repos/{a.repo}/releases?per_page=100", paginate=True) or []
    bundli = sorted((x["tag_name"] for x in spysok if x["tag_name"].startswith("bundli-")), reverse=True)
    for staryi in bundli[a.lyshyty:]:
        rr = run(["gh", "release", "delete", staryi, "-R", a.repo, "--yes", "--cleanup-tag"])
        print(f"Видалено старий реліз {staryi}" if rr.returncode == 0 else f"Не видалено {staryi}: {rr.stderr.strip()[:200]}")
    return 0


# ---------------------------------------------------------------- zip

def cmd_zip(a):
    znimok = pathlib.Path(a.znimok)
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(znimok.rglob("*")):
            rel = p.relative_to(znimok)
            if p.is_file() and ".git" not in rel.parts:
                info = zipfile.ZipInfo("sdi-backup/" + rel.as_posix(), date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                z.writestr(info, p.read_bytes())
    print(f"{out}: {out.stat().st_size / 1048576:.2f} МБ, sha256 {sha256(out)}")
    return 0


# ---------------------------------------------------------------- perevirka і porivniaty

def zavantazhyty_znimok(dzherelo):
    """Тека знімка або zip (з префіксом sdi-backup/) → тимчасова тека."""
    p = pathlib.Path(dzherelo)
    if p.is_dir():
        return p, None
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="znimok_"))
    with zipfile.ZipFile(p) as z:
        for info in z.infolist():
            rel = bezpechnyi_shliakh(info.filename)
            if info.is_dir():
                continue
            cil = tmp / rel
            cil.parent.mkdir(parents=True, exist_ok=True)
            cil.write_bytes(z.read(info))
    korin = tmp / "sdi-backup" if (tmp / "sdi-backup").is_dir() else tmp
    return korin, tmp


def cmd_perevirka(a):
    znimok, tmp = zavantazhyty_znimok(a.znimok)
    staging = pathlib.Path(a.staging) if a.staging else None
    vtraty, zminy_, info = [], [], []
    try:
        # 1. цілісність самого знімка
        sumy = znimok / "SHA256SUMS.txt"
        if sumy.exists():
            zipsovano = []
            for l in sumy.read_text(encoding="utf-8").splitlines():
                h, _, f = l.partition("  ")
                p = znimok / f
                if not p.exists() or sha256(p) != h:
                    zipsovano.append(f)
            info.append(f"Цілісність знімка: {'гаразд' if not zipsovano else 'пошкоджено ' + str(len(zipsovano)) + ' файл(ів): ' + ', '.join(zipsovano[:10])}")
        if staging:
            # 2. документи проєкту
            proekt = chytaty_json(staging / "proekt.json")
            if proekt:
                buly = set(chytaty_json(znimok / "proekt" / "proekt.json", {}).get("dokumenty", []))
                zhyvi = set(daty_dokumentiv(proekt))
                vtraty += [f"документ проєкту зник: {d}" for d in sorted(buly - zhyvi)]
                info += [f"новий документ проєкту: {d}" for d in sorted(zhyvi - buly)]
                stara_instr = (znimok / "proekt" / "instruktsiia.md")
                if stara_instr.exists() and stara_instr.read_text(encoding="utf-8").strip() != instruktsiia(staging, proekt).strip():
                    zminy_.append("інструкція проєкту відрізняється від знімка")
                if a.dokumenty or (staging / "dokumenty").exists():
                    for d in sorted(zhyvi & buly):
                        zhyvyi = staging / "dokumenty" / bezpechnyi_shliakh(d)
                        if not zhyvyi.exists():
                            zhyvyi = fail_dokumenta(a.dokumenty, d, zhyvi) if a.dokumenty else None
                        staryi = znimok / "proekt" / "dokumenty" / bezpechnyi_shliakh(d)
                        if zhyvyi and staryi.exists():
                            rizn = len(zhyvyi.read_bytes()) - len(staryi.read_bytes())
                            if zhyvyi.read_bytes() != staryi.read_bytes():
                                zminy_.append(f"документ змінено: {d} ({rizn:+d} байт)" + ("  ← став набагато меншим" if rizn < -0.3 * len(staryi.read_bytes()) else ""))
            # 3. пам'ять
            perelik = chytaty_json(staging / "pamiat_perelik.json")
            if perelik is not None:
                buly = {p["path"] for p in chytaty_json(znimok / "pamiat" / "_perelik.json", [])}
                zhyvi = {p["path"] for p in perelik}
                vtraty += [f"файл пам'яті зник: {p}" for p in sorted(buly - zhyvi)]
                info += [f"новий файл пам'яті: {p}" for p in sorted(zhyvi - buly)]
            # 4. завдання
            zav = chytaty_json(staging / "zavdannia.json")
            if zav is not None:
                buly = {z["id"]: z for z in chytaty_json(znimok / "zavdannia" / "zavdannia.json", [])}
                zhyvi = {z["id"]: z for z in zav}
                for i in sorted(set(buly) - set(zhyvi)):
                    z = buly[i]
                    odnorazove = bool(z.get("run_once_at"))
                    nova = None if odnorazove else zamina(z, list(buly.values()), zav)
                    (info if odnorazove or nova else vtraty).append(
                        f"завдання зникло: «{z.get('name')}» ({i})" + (" — одноразове, могло спрацювати" if odnorazove else f" — перестворено: {nova['id']}" if nova else ""))
                for i in sorted(set(buly) & set(zhyvi)):
                    s, n = buly[i], zhyvi[i]
                    if s.get("enabled") and not n.get("enabled"):
                        vtraty.append(f"завдання вимкнено: «{n.get('name')}» ({i})")
                    if s.get("cron_expression") != n.get("cron_expression"):
                        zminy_.append(f"розклад змінено: «{n.get('name')}»: {s.get('cron_expression')} → {n.get('cron_expression')}")
                    if s.get("updated_at") != n.get("updated_at"):
                        zminy_.append(f"завдання змінено після знімка: «{n.get('name')}» ({n.get('updated_at')})")
                info += [f"нове завдання: «{zhyvi[i].get('name')}» ({i})" for i in sorted(set(zhyvi) - set(buly))]
            # 5. скіли
            if a.skily:
                s = synced_teka(a.skily)
                if s:
                    buly = {p.name for p in (znimok / "skily" / "korystuvacha").iterdir() if p.is_dir() and not ye_anthropic(p)} if (znimok / "skily" / "korystuvacha").exists() else set()
                    zhyvi = set(skily_korystuvacha(s))
                    vtraty += [f"скіл користувача зник з claude.ai: {n} (відновлення: python3 -I sdi_backup.py skil {n} …)" for n in sorted(buly - zhyvi)]
                    info += [f"новий скіл: {n}" for n in sorted(zhyvi - buly)]
                    for n in sorted(buly & zhyvi):
                        a_ = znimok / "skily" / "korystuvacha" / n / "SKILL.md"
                        b_ = s / n / "SKILL.md"
                        if a_.exists() and b_.exists() and a_.read_bytes() != b_.read_bytes():
                            zminy_.append(f"скіл змінено після знімка: {n}")
        # 6. GitHub
        if a.github:
            for m in sorted(pathlib.Path(a.github).glob("*/manifest.json")):
                n = chytaty_json(m, {})
                s = chytaty_json(znimok / "github" / m.parent.name / "manifest.json")
                r = n.get("repo")
                if s is None:
                    info.append(f"новий репозиторій: {r}")
                    continue
                if "info" not in n:
                    vtraty.append(f"репозиторій {r}: немає доступу або його видалено ({(n.get('pomylky') or {}).get('info', '?')})")
                    continue
                si, ni = s.get("info", {}), n["info"]
                if si.get("visibility") != ni.get("visibility"):
                    vtraty.append(f"репозиторій {r}: змінилася видимість {si.get('visibility')} → {ni.get('visibility')}")
                for w in s.get("workflows", []):
                    nw = next((x for x in n.get("workflows", []) if x["path"] == w["path"]), None)
                    if nw is None:
                        vtraty.append(f"{r}: зник процес Actions «{w['name']}» ({w['path']})")
                    elif w["state"] == "active" and nw["state"] != "active":
                        vtraty.append(f"{r}: процес «{w['name']}» вимкнено ({nw['state']})")
                for sek in sorted(set(s.get("sekrety_nazvy", [])) - set(n.get("sekrety_nazvy", s.get("sekrety_nazvy", [])))):
                    vtraty.append(f"{r}: зник секрет {sek}")
                for rel in s.get("relizy", []):
                    if not any(x["tag"] == rel["tag"] for x in n.get("relizy", [])):
                        (info if re.match(r"^(p-|a-|bundli-|v\d|skil|dni-|ix-)", rel["tag"]) else vtraty).append(
                            f"{r}: немає релізу {rel['tag']}")
                sg, ng = s.get("gilky", {}), n.get("gilky", {})
                for g, sha in sg.items():
                    if g not in ng:
                        vtraty.append(f"{r}: зникла гілка {g}")
            buly = {p.name for p in (znimok / "github").iterdir() if p.is_dir()} if (znimok / "github").exists() else set()
            zhyvi = {p.parent.name for p in pathlib.Path(a.github).glob("*/manifest.json")}
            vtraty += [f"репозиторій не перевірено (немає в поточному маніфесті): {b.replace('__', '/')}" for b in sorted(buly - zhyvi)]
        riadky = [f"# Перевірка: живий стан проти знімка {chytaty_json(znimok / 'MANIFEST.json', {}).get('data', '?')}", ""]
        riadky += [f"## Втрати: {len(vtraty)}"] + [f"- {x}" for x in vtraty] + [""]
        riadky += [f"## Зміни після знімка: {len(zminy_)}"] + [f"- {x}" for x in zminy_] + [""]
        riadky += ["## Інше"] + [f"- {x}" for x in info]
        tekst = "\n".join(riadky)
        if a.md:
            pysaty(a.md, tekst)
        print(tekst)
        return 1 if vtraty else 0
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def cmd_porivniaty(a):
    ka, ta = zavantazhyty_znimok(a.a)
    kb, tb = zavantazhyty_znimok(a.b)
    try:
        ia, ib = fail_index(ka), fail_index(kb)
        for s in SLUZHBOVI:
            ia.pop(s, None)
            ib.pop(s, None)
        dodano, vydaleno, zmineno = zminy(ia, ib)
        for nazva, spysok in (("Додано", dodano), ("Зникло", vydaleno), ("Змінено", zmineno)):
            print(f"{nazva}: {len(spysok)}")
            for f in spysok:
                print("  " + f)
        for l in zminy_zavdan(*(chytaty_json(k / "zavdannia" / "zavdannia.json", []) for k in (ka, kb))):
            print(l)
        return 0
    finally:
        for t in (ta, tb):
            if t:
                shutil.rmtree(t, ignore_errors=True)


# ---------------------------------------------------------------- відновлення: скіл і завдання

def cmd_skil(a):
    znimok, tmp = zavantazhyty_znimok(a.znimok)
    try:
        teka = znimok / "skily" / "korystuvacha" / a.nazva
        if not teka.is_dir():
            teka = znimok / "skily" / "plahiny" / a.nazva
        if not teka.is_dir():
            pomylka(f"скіла {a.nazva} у знімку немає")
        out = pathlib.Path(a.out or f"{a.nazva}.zip")
        if any(not all(32 <= ord(c) < 127 for c in p.relative_to(teka.parent).as_posix()) for p in teka.rglob("*")):
            pomylka("у шляхах скіла є символи не з ASCII — claude.ai такий ZIP не прийме; перейменуйте файли")
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(teka.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(teka.parent).as_posix())
        print(f"{out}: Customize → Skills → Upload a skill (для плагіна — Customize → Plugins).")
        return 0
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def arkhivne(z, zaraz=None):
    """Чому завдання зі знімка не можна просто створити знову; '' — чинне."""
    prychyny = []
    if z.get("enabled") is False:
        prychyny.append("вимкнено" + (f" ({z['ended_reason']})" if z.get("ended_reason") else ""))
    if z.get("run_once_at"):
        try:
            t = datetime.datetime.fromisoformat(z["run_once_at"].replace("Z", "+00:00"))
            t = t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)
            if t < (zaraz or datetime.datetime.now(datetime.timezone.utc)):
                prychyny.append(f"час разового запуску минув ({z['run_once_at']})")
        except ValueError:
            prychyny.append(f"час разового запуску не розібрано ({z['run_once_at']})")
    return "; ".join(prychyny)


def cmd_zavdannia(a):
    znimok, tmp = zavantazhyty_znimok(a.znimok)
    try:
        vsi = chytaty_json(znimok / "zavdannia" / "zavdannia.json", [])
        z = next((x for x in vsi if x["id"] == a.id or (x.get("name") or "").lower() == a.id.lower()), None)
        if z is None:
            pomylka(f"завдання {a.id} у знімку немає; є: " + "; ".join(f"{x['id']} «{x.get('name')}»" for x in vsi))
        ds = z["derived_state"]
        prychyna = arkhivne(z)
        if prychyna:
            print(f"⚠ АРХІВНЕ завдання «{z.get('name')}» ({z['id']}): {prychyna}. Перевірити, чи його не замінено іншим.", file=sys.stderr)
            if not a.arkhivne:
                print("Параметрів не надруковано; якщо відновити все ж треба — повторити з --arkhivne.", file=sys.stderr)
                return 1
        param = {"name": z.get("name"), "prompt": ds.get("prompt"), "initiation": "human_request"}
        if z.get("cron_expression"):
            param["cron_expression"] = z["cron_expression"]
        if z.get("run_once_at"):
            param["run_once_at"] = z["run_once_at"]
        if (z.get("notifications") or {}).get("channel"):
            param["notifications"] = z["notifications"]["channel"]
        if ds.get("folders"):
            param["requires_local_device"] = True
            param["folders"] = ds["folders"]
        print(json.dumps(param, ensure_ascii=False, indent=1))
        print("\nПримітки: модель —", ds.get("model") or "типова", "; конектори —",
              ", ".join(c["name"] for c in z.get("mcp_connections") or []) or "—",
              "; репозиторії, у які завдання пише, підключити через add_repo в чаті ДО створення (завдання успадковує їх).",
              file=sys.stderr)
        if (z.get("bound_device") or z.get("bound_device_uuid")) and not ds.get("folders"):
            print(f"⚠ Було прив'язане до комп'ютера {(z.get('bound_device') or {}).get('display_name') or '(назви немає)'} без тек: якщо запускам потрібен "
                  "комп'ютер (Chrome, файли) — додати requires_local_device до створення.", file=sys.stderr)
        if z.get("persist_session"):
            print(f"⚠ Приходило в чат {z.get('persistent_session_id') or '(чату вже немає)'}: create_trigger створить окремий чат; щоб приходило в той самий — "
                  "створити з нього нагадуванням (send_later).", file=sys.stderr)
        return 0
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- main

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--versiia", action="version", version=VERSIIA)
    sp = p.add_subparsers(dest="cmd", required=True)
    sp.add_parser("opys")
    x = sp.add_parser("plan")
    x.add_argument("--znimok", required=True)
    x.add_argument("--pamiat-perelik")
    x.add_argument("--zavdannia-perelik")
    x.add_argument("--proekt", help="staging/proekt.json з датами docs із project_info — які документи змінилися після знімка")
    x.add_argument("--dokumenty", help="тека з документами проєкту (/mnt/project): документ, свіжий у ній, читати не треба")
    x.add_argument("--json", action="store_true")
    x = sp.add_parser("z-zhurnalu")
    x.add_argument("--staging", required=True)
    x.add_argument("--zhurnal", help="файл журналу .jsonl (типово — журнал цієї сесії за CLAUDE_CODE_SESSION_ID)")
    x.add_argument("--plan", help="файл з виводом plan --json: назвати, чого з плану ще бракує")
    x = sp.add_parser("rozibraty")
    x.add_argument("dump", nargs="+", help="файли з блоками «=== <шлях або id> ===»")
    x.add_argument("--kudy", required=True, help="тека: staging/pamiat або staging/zavdannia_prompty")
    x.add_argument("--sufiks", default="", help="додати до назви (напр. .txt для промтів)")
    x = sp.add_parser("github")
    x.add_argument("--out", required=True)
    x.add_argument("--repozytorii", help="staging/repozytorii.json (вивід list_repos); якщо файлу немає — не помилка")
    x.add_argument("--repos", help="owner/repo,owner/repo")
    x.add_argument("--nas-stan", help="sdi-backup/nas/stan.json — перелік дзеркала NAS (усі репозиторії власників)")
    x.add_argument("--poperednii", help="тека попереднього знімка: перелік, якщо інших джерел немає, і видимість")
    x = sp.add_parser("zibraty")
    x.add_argument("--znimok", required=True)
    x.add_argument("--staging", required=True)
    x.add_argument("--dokumenty", help="тека з документами проєкту (напр. /mnt/project)")
    x.add_argument("--skily", default="~/.claude/skills/synced")
    x.add_argument("--plahiny", default="~/.claude/plugins/synced")
    x.add_argument("--github", help="тека з виводом команди github")
    x.add_argument("--pryznachennia", help="для чого позаплановий знімок (рядок у README і MANIFEST), напр. «зовнішній аудит»")
    x.add_argument("--suvoro", action="store_true", help="код 1, якщо щось неповно")
    x = sp.add_parser("bundli")
    x.add_argument("--out", required=True)
    x.add_argument("--github", help="тека маніфесту (розміри репозиторіїв)")
    x.add_argument("--repos")
    x.add_argument("--limit-mb", type=float, default=200)
    x = sp.add_parser("vydannia")
    x.add_argument("--dir", required=True)
    x.add_argument("--repo", default="viacheslavpleskach-cpu/sdi-backup")
    x.add_argument("--tag")
    x.add_argument("--lyshyty", type=int, default=3)
    x = sp.add_parser("zip")
    x.add_argument("--znimok", required=True)
    x.add_argument("--out", required=True)
    x = sp.add_parser("perevirka")
    x.add_argument("--znimok", required=True)
    x.add_argument("--staging")
    x.add_argument("--dokumenty")
    x.add_argument("--skily", default="~/.claude/skills/synced")
    x.add_argument("--github")
    x.add_argument("--md")
    x = sp.add_parser("reiestr")
    x.add_argument("--znimok", help="знімок (тека чи zip): перелік завдань і реєстр беруться з нього")
    x.add_argument("--zavdannia", help="інший перелік завдань, напр. staging/zavdannia.json")
    x.add_argument("--reiestr", help="інший файл реєстру, напр. staging/dokumenty/claude/Реєстр_запланованих_завдань.md")
    x = sp.add_parser("porivniaty")
    x.add_argument("a")
    x.add_argument("b")
    x = sp.add_parser("skil")
    x.add_argument("nazva")
    x.add_argument("--znimok", required=True)
    x.add_argument("--out")
    x = sp.add_parser("zavdannia")
    x.add_argument("id")
    x.add_argument("--znimok", required=True)
    x.add_argument("--arkhivne", action="store_true", help="надрукувати параметри вимкненого чи простроченого завдання")
    a = p.parse_args(argv)
    if a.cmd == "opys":
        print(OPYS)
        return 0
    return {"rozibraty": cmd_rozibraty, "plan": cmd_plan, "z-zhurnalu": cmd_z_zhurnalu, "github": cmd_github, "zibraty": cmd_zibraty, "bundli": cmd_bundli, "vydannia": cmd_vydannia,
            "zip": cmd_zip, "perevirka": cmd_perevirka, "reiestr": cmd_reiestr, "porivniaty": cmd_porivniaty, "skil": cmd_skil,
            "zavdannia": cmd_zavdannia}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
