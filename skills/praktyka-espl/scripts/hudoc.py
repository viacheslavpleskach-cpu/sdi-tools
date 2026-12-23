#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""hudoc.py — практика ЄСПЛ з HUDOC і HUDOC-EXEC для проєкту СДІ.

Автор: В'ячеслав Плескач. Стандартна бібліотека Python; openpyxl — для .xlsx, pypdf — для зведеного PDF (report).

Команди:
  meta        вибірка метаданих за фільтрами (з індексу, якщо він є, + свіжі документи з HUDOC)
  poshuk      те саме з фразою в повному тексті (завжди запит до HUDOC): poshuk "reasonable time" --derzhava UKR
  lichylnyky  лічильники за полем (refiners): lichylnyky --pole doctype --derzhava UKR
  texts       завантажити й розібрати тексти (кеш): texts 001-115871 або --z-file reiestr.tsv
  punkt       дослівні пункти: punkt 001-115871 103-104 [--pereklad] [--dumka]
  grep        регулярний вираз у текстах вибірки: grep "search warrant" --z-file r.tsv [--rozdil LAW]
  struktura   розділи й перевірка нумерації пунктів документа: struktura 001-115871
  predmet     пакетом: предмет справи, ключові слова шапки, висновки, підстави неприйнятності: predmet --z-file r.tsv
  report      реєстр Excel і зведений PDF із закладками: report --z-file r.tsv --xlsx r.xlsx --pdf r.pdf
  pereklad    українські переклади справи: pereklad 21722/11 (або назва: pereklad "Олександр Волков")
  vykonannia  стан виконання (HUDOC-EXEC): vykonannia 21722/11
  slovnyky    словники HUDOC (тезаурус, органи, типи)
  pozytsii    картки позицій: pozytsii незалежність --stattia 6-1 [--povno]
  indeks      індекс метаданих: --stan | --onovyty | --zibraty ТЕКА (збирання — GitHub Actions)

Ввічливість: власний User-Agent, не більше 2 запитів на секунду, повтор на 429/5xx, кеш ~/.cache/hudoc.
HUDOC віддає не більше 10 000 записів на запит — більші вибірки скрипт сам ділить за датами (записи без дати —
окремо, доба понад 10 000 — ще й за типом і мовою) і звіряє множину ID з лічильником HUDOC.
0.7.0 (20.12.2026) — етап 3 аудиту практики: держава порушення (№ 15), переклад того самого акта (№ 16), вид
перекладу (№ 17), дублі й позначки номерів пунктів, окремі думки (№ 18), повнота (№ 20), тезаурус, --limit, порожній
кеш, стан виконання (№ 21), злитий і зіпсований номер (№ 36). Деталі — README.
0.8.0 (20.12.2026) — «Можливості покращення» етапу 3: таблиця позначок нумерації перекладів Мін'юсту в індексі
(pozn_perekladiv, pereklady_poznachky.tsv; pereklad і punkt --pereklad показують її до цитування — № 216 реєстру
пропозицій); лічильник dubli за причинами, подвійні записи HUDOC, добір зворотним порядком (№ 217).
0.8.1 (20.12.2026) — povne таблиці в meta.json індексу враховує подвійні записи HUDOC (у випуску 0.8.0 EXEC мав
nepoiasneno 0, але povne = false); порожній текст перекладу в таблиці позначок — помилка, а не «без номерів».
0.9.0 (20.12.2026) — етап 5 аудиту практики, № 32: файл випуску без SHA-256 у meta.json не береться (база — відмова
всього комплекту, словники — з HUDOC); meta.json збирання має fajly.<файл>.sha256 для кожного файла випуску; розпакована
база звіряється з SHA-256, записаним під час завантаження, щоразу, коли змінилися її розмір чи час зміни (lokalni.json);
новий комплект (база + словники) заміняє попередній лише після перевірки всіх частин, інакше — попередній цілий.
0.10.0 (20.12.2026) — раунд 3 аудиту практики, етап R3-2 (Н3, Н6; патчі аудитора з доповненням): «Резюме» чи «Legal
summary» будь-де в назві (і перед «[Ukrainian Translation]») — резюме, не повний переклад (Н3). Покоління індексу (Н6):
комплект випуску пишеться в окрему теку indeks/novyi-*, після перевірки всіх частин стає indeks/gen-*, і лише тоді
перемикається покажчик indeks/active (один os.replace); словники — у теці покоління; читач закріплює своє покоління на
весь запуск і тримає його спільним замком (fcntl, indeks/gen-*/.zamok); після оновлення лишаються активне й одне
попереднє покоління, старші видаляються, якщо їх не тримає читач (повідомлення про звільнене місце); файли розкладки до
0.10.0 (indeks/hudoc.sqlite, meta.json, lokalni.json, ~/.cache/hudoc/slovnyky.json) — не читаються (стан не
підтверджено: індекс завантажується знову, ≈62 МБ) і видаляються після першого перемикання. indeks --stan показує
покоління.
0.10.7 (24.12.2026) — повний аудит 23.12.2026, № 2, 11, 26: pereklad приймає й назву справи («Олександр Волков», "Oleksandr
Volkov") — раніше «Нічого не знайдено» і код 0, хоча переклад є; кілька справ із такою назвою — перелік заяв; --zaiava «заява № …»;
неіснуюча стаття (--porushennia 99), непарні лапки у фразі, невідома --tema — помилка з поясненням, а не 0; 0 за українською фразою в
англійських текстах — підказка (README).
0.10.6 (22.12.2026) — самоперевірка після аудиту: meta.json випуску не того типу — попередній комплект, а не помилка; після
невдалої активації нового випуску кожен запуск попереджає про старий індекс (раніше 6 год — мовчки); файли кешу порожні,
обрізані чи пошкоджені одночасним записом — як відсутні; фраза пошуку з OR береться в дужки (без них HUDOC губив збіги); «знайдено N» з --limit — «≥N», якщо відповідних більше (README).
0.10.5 (22.12.2026) — lokalni.json (патч аудитора) і meta.json, що містять не словник, — як відсутні (README).
0.10.4 (22.12.2026) — порожній чи обрізаний покажчик indeks/active (втрата живлення) — як відсутній: раніше без мережі
кожна команда падала з ValueError (README).
"""
import contextlib, contextvars, tempfile, zlib
import argparse, collections, csv, datetime as dt, gzip, hashlib, html.parser, json, os, re, shutil, sqlite3, sys, time
import urllib.error, urllib.parse, urllib.request

VERSIA = "0.10.7"
UA = f"sdi-tools-hudoc/{VERSIA} (+https://github.com/viacheslavpleskach-cpu/espl-hudoc)"
ECHR = "https://hudoc.echr.coe.int"
EXEC = "https://hudoc.exec.coe.int"
RELIZ = "https://github.com/viacheslavpleskach-cpu/espl-hudoc/releases/latest/download"
POZYTSII_URL = "https://raw.githubusercontent.com/viacheslavpleskach-cpu/espl-hudoc/main/pozytsii/pozytsii.csv"
KESH = os.path.expanduser(os.environ.get("HUDOC_CACHE", "~/.cache/hudoc"))
INTERVAL = 0.5
MEZHA = 10000            # HUDOC: start + length не більше 10 000
STARYI_INDEKS = 10       # днів — попередження про застарілий індекс
_ostannii = [0.0]
LICHYLNYK = {"zapyty": 0}

POLIA_ECHR = ["itemid", "docname", "doctype", "doctypebranch", "appno", "extractedappno", "conclusion", "article",
              "violation", "nonviolation", "importance", "originatingbody", "typedescription", "kpdate",
              "judgementdate", "decisiondate", "introductiondate", "documentcollectionid2", "languageisocode",
              "respondent", "ecli", "kpthesaurus", "separateopinion", "createddate", "scl", "sclappnos",
              "representedby", "applicability", "rulesofcourt", "issue"]
POLIA_EXEC = ["execidentifier", "exectitle", "execdocumenttype", "execappno", "execstate", "execlanguage",
              "execshortdesc", "execsupervision", "execclassindicator", "execthemedomain", "execisclosed", "exectype",
              "execpublisheddate", "execpublisheddateastext", "execjudgmentdateastext", "execfinaljudgmentdateastext",
              "execfinalresolutiondateastext", "execcontentstoreid", "execmastergroupid", "execshortstatusexecution",
              "execgroup", "execviolations", "execcmmeetingnumber"]
DATA_POLE = {ECHR: "kpdate", EXEC: "execpublisheddate"}
ID_POLE = {ECHR: "itemid", EXEC: "execidentifier"}

TYPY = {  # людська назва -> doctype за мовою
    "rishennia": {"eng": "HEJUD", "fre": "HFJUD", "ukr": "HJUDUKR"},
    "ukhvaly": {"eng": "HEDEC", "fre": "HFDEC", "ukr": "HDECUKR"},
    "komunikovani": {"eng": "HECOM", "fre": "HFCOM"},
    "rezume": {"eng": "CLIN", "fre": "CLINF"},
    "rezoliutsii": {"eng": "HERES54", "fre": "HFRES54"},
    "konsultatyvni": {"eng": "ADVPRO16OPENG", "fre": "ADVPRO16OPFRE", "ukr": "ADVPRO16OPUKR"},
}
SKLAD = {"vp": ["GRANDCHAMBER", "DECGRANDCHAMBER"], "palata": ["CHAMBER", "ADMISSIBILITY"],
         "komitet": ["COMMITTEE", "ADMISSIBILITYCOM"]}
VAZHL = {"key": "1", "1": "2", "2": "3", "3": "4"}   # людське значення -> код HUDOC
VAZHL_NAZVA = {"1": "Key", "2": "1", "3": "2", "4": "3"}


def log(*x):
    print(*x, file=sys.stderr)


# ---------- мережа ----------
def zapyt(url, tekst=False, bajty=False, sproby=4):
    for i in range(sproby):
        pauza = INTERVAL - (time.time() - _ostannii[0])
        if pauza > 0:
            time.sleep(pauza)
        _ostannii[0] = time.time()
        LICHYLNYK["zapyty"] += 1
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                dani = r.read()
            if bajty:
                return dani
            return dani.decode("utf-8", "replace") if tekst else json.loads(dani.decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < sproby - 1:
                time.sleep(2 ** (i + 1)); continue
            raise SystemExit(f"HUDOC: HTTP {e.code} для {url}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if i < sproby - 1:
                time.sleep(2 ** (i + 1)); continue
            raise SystemExit(f"Недоступно: {e} ({url})")


def q(s):
    return urllib.parse.quote(s, safe=":()\"=<>*-/,.")


def lichba(zq, baza=ECHR):
    d = zapyt(f"{baza}/app/query/results?query={q(zq)}&select={ID_POLE[baza]}&sort=&start=0&length=1")
    return d.get("resultcount", 0)


def _storinky(zq, polia, sort, limit, baza, filtr=None, stan=None):
    """Сторінки одного запиту (до MEZHA записів). З filtr — повертає лише прийняті записи, а limit рахує саме їх
    (раніше limit обрізав видачу HUDOC до точного фільтра, і відкинутий перший кандидат давав нуль — № 21)."""
    vse, start, vsogo = [], 0, None
    while True:
        dov = 500 if (limit is None or filtr is not None) else min(500, limit - len(vse))
        dov = min(dov, MEZHA - start)
        if dov <= 0:
            break
        d = zapyt(f"{baza}/app/query/results?query={q(zq)}&select={polia}&sort={q(sort)}&start={start}&length={dov}")
        porcia = [x["columns"] for x in d.get("results", [])]
        vsogo = d.get("resultcount", 0)
        start += len(porcia)
        vse += porcia if filtr is None else [r for r in porcia if filtr(r)]
        if filtr is not None and limit is not None and len(vse) >= limit:
            if stan is not None:
                stan["skorocheno"] = len(vse) > limit      # на переглянутих сторінках прийнятих записів більше за limit
            vse = vse[:limit]
            break
        if not porcia or start >= vsogo:
            break
    if stan is not None:
        stan.update(perehlianuto=start, vsogo=vsogo)
    return vse


def _iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%S.0Z")


ROZDIL_POLIA = {ECHR: ["doctype", "languageisocode"], EXEC: ["execdocumenttype", "execlanguage"]}


def _znachennia_polia(zq, pole, baza):
    d = zapyt(f"{baza}/app/query/refiners?query={q(zq)}&refiners={pole}(filter=1000)")
    return [x["refinementname"] for x in d if x.get("refinementname")]


def _rozdilyty(zq, n, baza, opys, polia, **dod):
    """Частина понад MEZHA за одну добу ділиться за іншим полем (тип документа, мова); що не вдалося поділити —
    «переповнення» (HUDOC віддасть лише MEZHA), а не мовчазна межа."""
    if n <= MEZHA:
        return [dict(zq=zq, n=n, opys=opys, **dod)]
    if not polia:
        log(f"УВАГА: {opys} — {n} записів, поділити далі не вдалося; HUDOC віддасть лише {MEZHA}")
        return [dict(zq=zq, n=n, opys=opys, perepovnennia=True, **dod)]
    pole, rez = polia[0], []
    znach = _znachennia_polia(zq, pole, baza)
    for v in znach:
        zz = f'{zq} AND {pole}:"{v}"'
        k = lichba(zz, baza)
        if k:
            rez += _rozdilyty(zz, k, baza, f"{opys}, {pole}={v}", polia[1:], **dod)
    zal = f'{zq} AND NOT (' + " OR ".join(f'{pole}:"{v}"' for v in znach) + ")" if znach else None
    nz = lichba(zal, baza) if zal else n
    if nz:
        rez += _rozdilyty(zal or zq, nz, baza, f"{opys}, {pole} — без значення чи інше", polia[1:] if zal else [], **dod)
    return rez


def chastyny_za_datamy(zq, baza):
    """Ділить запит на частини до MEZHA записів: за датами (півінтервали), окремо записи з датою до 1000 р. і записи
    без дати (раніше вони не входили в жоден інтервал — № 20); доба понад MEZHA — ще й за іншим полем.
    Повертає [{zq, n, opys, vikno, [vid], [bez_daty], [perepovnennia]}]; vikno — часове вікно до поділу за іншим полем,
    vid — його нижня межа. HUDOC порівнює дату з межею «<» з точністю до доби і включно: документ, датований добою межі
    (будь-яка година), потрапляє в обидва сусідні вікна (перевірено 20.12.2026: EXEC — 31 947 таких записів на 13 межах,
    переважно 02–17.11.2016, де вікна добові; ECHR — напр. 33 на межі 10.07.2013); у зборі це повтор mezha_vikon,
    а не втрата."""
    pole = DATA_POLE[baza]
    polia = ROZDIL_POLIA.get(baza, [])
    rez = []
    stari = f'{zq} AND {pole}<"1000-01-01T00:00:00.0Z"'
    n0 = lichba(stari, baza)
    if n0:
        rez += _rozdilyty(stari, n0, baza, "дата до 1000 р.", polia, vikno="дата до 1000 р.")
    bez = f'{zq} AND NOT ({pole}<"1000-01-01T00:00:00.0Z") AND NOT ({pole}>="1000-01-01T00:00:00.0Z")'
    nb = lichba(bez, baza)
    if nb:
        rez += _rozdilyty(bez, nb, baza, "без дати", polia, bez_daty=True, vikno="без дати")
    cherha = [(dt.datetime(1000, 1, 1), dt.datetime(2100, 1, 1))]
    while cherha:
        a, b = cherha.pop(0)
        zz = f'{zq} AND {pole}>="{_iso(a)}" AND {pole}<"{_iso(b)}"'
        n = lichba(zz, baza)
        if n == 0:
            continue
        if n <= MEZHA - 500 or (b - a).total_seconds() <= 86400:
            rez += _rozdilyty(zz, n, baza, f"{a:%d.%m.%Y}–{b:%d.%m.%Y}", polia, vikno=f"{a:%d.%m.%Y}–{b:%d.%m.%Y}",
                              vid=_iso(a))
        else:
            s = a + (b - a) / 2
            s = s.replace(hour=0, minute=0, second=0, microsecond=0) if (b - a).days > 2 else s
            cherha[:0] = [(a, s), (s, b)]
    return rez


def _zvorotne(sort, baza):
    if "Descending" in sort:
        return sort.replace("Descending", "Ascending")
    if "Ascending" in sort:
        return sort.replace("Ascending", "Descending")
    return f"{DATA_POLE[baza]} Ascending"


def zbir_chastyn(zq, polia, sort, baza, limit=None, filtr=None, obrobka=None, limit_chastyn=None):
    """Усі записи за запитом частинами з обліком множин ID (№ 20): лічильники рядків можуть збігтися, коли одночасно
    є дубль і пропуск, тому повнота — за кількістю унікальних ID проти лічильника HUDOC і за кожною частиною.
    obrobka(rows) — записи частини передаються далі, а не накопичуються (збирання індексу).
    З 0.8.0 (№ 217 реєстру пропозицій): частина з нестачею ID перечитується зворотним порядком сортування — запис,
    пропущений через зсув сторінок, добирається (dobrano_zvorotnym); ID, що повторюється за обох порядків і за яким
    HUDOC сам рахує кілька записів, — подвійний запис у HUDOC (podviini_zapysy_hudoc, приклади), а не втрата. Повтори ID
    розкладено за причинами (dubli_prychyny): mezha_vikon — документ датовано добою межі двох часових вікон (HUDOC
    виконує «<» з точністю до доби й включно); perekryttia_za_polem — та сама доба, частини, поділені за багатозначним полем (мова, тип
    документа); povtory_storinok — той самий ID двічі у видачі однієї частини; mizh_chastynamy_inshe — інші вікна з
    іншою датою (запис змінив дату під час збирання тощо).
    Повертає (записи, звіт)."""
    vsogo = lichba(zq, baza)
    if vsogo <= MEZHA:
        chastyny = [dict(zq=zq, n=vsogo, opys="увесь запит", vikno="увесь запит")]
    else:
        log(f"HUDOC: {vsogo} записів — понад {MEZHA}, ділю на частини…")
        chastyny = chastyny_za_datamy(zq, baza)
    if limit_chastyn:
        chastyny = chastyny[-limit_chastyn:]
    idp = ID_POLE[baza]
    vse, bachyv, riadkiv, dubli, bez_daty, nepovni, zupyneno = [], {}, 0, 0, 0, [], False
    prych = {"mezha_vikon": 0, "perekryttia_za_polem": 0, "povtory_storinok": 0, "mizh_chastynamy_inshe": 0}
    dpole = DATA_POLE.get(baza)
    podviini, podviini_pr, dobrano = 0, [], 0
    for i, ch in enumerate(chastyny, 1):
        vikno = ch.get("vikno", ch["opys"])
        rr = _storinky(ch["zq"], polia, sort, None, baza)
        riadkiv += len(rr)
        unik = {r.get(idp) for r in rr}
        if len(unik) < ch["n"]:   # нестача: зсув сторінок чи подвійний запис HUDOC — перевірити зворотним порядком
            rr2 = _storinky(ch["zq"], polia, _zvorotne(sort, baza), None, baza)
            dod = {}
            for r in rr2:
                if r.get(idp) not in unik:
                    dod.setdefault(r.get(idp), r)
            if dod:
                dobrano += len(dod)
                rr = rr + list(dod.values())
                unik |= set(dod)
            if len(unik) < ch["n"]:
                # кандидат — ID, що повторився за обох порядків; підтвердження — лічильник HUDOC за самим ID
                # (повтор у видачі разом із пропуском іншого запису — не пояснення, а нестача: № 20)
                k1 = collections.Counter(r.get(idp) for r in rr)
                k2 = collections.Counter(r.get(idp) for r in rr2)
                pd, dvoini = 0, []
                for k in sorted(k for k, v in k1.items() if v > 1 and k2.get(k, 0) > 1)[:20]:
                    zaids = lichba(f'{ch["zq"]} AND {idp}:"{k}"', baza)
                    if zaids > 1:
                        pd += zaids - 1
                        dvoini.append(k)
                pd = min(pd, ch["n"] - len(unik))
                podviini += pd
                podviini_pr += [k for k in dvoini if k not in podviini_pr][:max(0, 10 - len(podviini_pr))]
                if len(unik) + pd < ch["n"]:
                    nepovni.append({"chastyna": ch["opys"], "hudoc": ch["n"], "unikalnykh": len(unik),
                                    "podviinykh": pd})
        if ch.get("bez_daty"):
            bez_daty += len(unik)
        novi, tut = [], set()
        for r in rr:
            k = r.get(idp)
            if k in tut:
                prych["povtory_storinok"] += 1
                dubli += 1
                continue
            tut.add(k)
            if k in bachyv:
                if bachyv[k] == vikno:
                    prych["perekryttia_za_polem"] += 1
                elif ch.get("vid") and (r.get(dpole) or "")[:10] == ch["vid"][:10]:
                    prych["mezha_vikon"] += 1
                else:
                    prych["mizh_chastynamy_inshe"] += 1
                dubli += 1
                continue
            bachyv[k] = vikno
            if filtr is None or filtr(r):
                novi.append(r)
        if obrobka:
            obrobka(novi)
        else:
            vse += novi
        if len(chastyny) > 1 and (i % 10 == 0 or i == len(chastyny)):
            log(f"  частина {i}/{len(chastyny)}, унікальних записів {len(bachyv)}")
        if limit is not None and not obrobka and len(vse) >= limit:
            zupyneno = i < len(chastyny) or len(vse) > limit
            vse = vse[:limit]
            break
    perepovn = [c["opys"] for c in chastyny if c.get("perepovnennia")]
    zvit = {"hudoc": vsogo, "chastyn": len(chastyny), "riadkiv": riadkiv, "unikalnykh": len(bachyv), "dubli": dubli,
            "dubli_prychyny": prych, "podviini_zapysy_hudoc": podviini, "podviini_pryklady": podviini_pr,
            "dobrano_zvorotnym": dobrano, "bez_daty": bez_daty, "perepovnennia": perepovn,
            "nepovni_chastyny": nepovni[:20], "nepoiasneno": max(0, vsogo - len(bachyv) - podviini),
            "zupyneno": zupyneno}
    zvit["povne"] = (not zupyneno and not limit_chastyn and len(bachyv) + podviini >= vsogo and not perepovn
                     and not nepovni)
    return vse, zvit


def opys_nepovnoty(z):
    pr = z.get("dubli_prychyny") or {}
    return (f"отримано {z['unikalnykh']} унікальних ID з {z['hudoc']} за лічильником HUDOC; рядків {z['riadkiv']}, "
            f"дублів {z['dubli']}"
            + (f" (межа часових вікон {pr.get('mezha_vikon', 0)}, перекриття частин за полем "
               f"{pr.get('perekryttia_za_polem', 0)}, повтори сторінок {pr.get('povtory_storinok', 0)}, інші "
               f"{pr.get('mizh_chastynamy_inshe', 0)})" if pr else "")
            + (f", подвійних записів HUDOC {z['podviini_zapysy_hudoc']}" if z.get("podviini_zapysy_hudoc") else "")
            + f", без дати {z['bez_daty']}, непояснено {z['nepoiasneno']}"
            + (f"; частин із нестачею {len(z['nepovni_chastyny'])}" if z["nepovni_chastyny"] else "")
            + (f"; переповнення: {', '.join(z['perepovnennia'])}" if z["perepovnennia"] else ""))


def rezultaty(zq, polia, sort="kpdate Descending", limit=None, baza=ECHR, filtr=None, zvit=None):
    """Записи за запитом; понад 10 000 — частинами (дати, записи без дати, інше поле) без дублів.
    filtr — точна перевірка на нашому боці: limit рахує прийняті записи. Неповне охоплення — попередження за будь-якої
    різниці (раніше — лише без limit і лише за кількістю рядків). Повертає (записи, лічильник HUDOC)."""
    if isinstance(polia, list):
        polia = ",".join(polia)
    z = None
    if limit is not None:   # спершу — один упорядкований запит (до MEZHA записів), доки не набереться limit
        stan = {}
        rows = _storinky(zq, polia, sort, limit, baza, filtr=filtr, stan=stan)
        vsogo, perehl = stan.get("vsogo") or 0, stan.get("perehlianuto", 0)
        if len(rows) >= limit or perehl >= vsogo:
            # обрізана до limit сторінка — теж зупинений перегляд: до 0.10.6 видача «знайдено N» дорівнювала самому --limit
            z = {"hudoc": vsogo, "perehlianuto": perehl, "zupyneno": perehl < vsogo or bool(stan.get("skorocheno")),
                 "povne": perehl >= vsogo}
    if z is None:
        rows, z = zbir_chastyn(zq, polia, sort, baza, limit=limit, filtr=filtr)
        if not z["zupyneno"] and not z["povne"]:
            log(f"УВАГА: неповне охоплення — {opys_nepovnoty(z)}.")
    if zvit is not None:
        zvit.update(z)
    return rows, z["hudoc"]


# ---------- індекс ----------
# Цілісність файлів релізу (аудит практики № 32, 0.9.0): кожен файл комплекту — лише з SHA-256 з meta.json релізу;
# розпакований hudoc.sqlite перевіряється за SHA-256, записаним під час завантаження, щоразу, коли змінилися його розмір
# чи час зміни; новий комплект (база + словники) заміняє попередній лише після перевірки всіх частин.
class KomplektNeAktyvovano(Exception):
    """Новий комплект індексу не перевірено повністю — не активується."""


_cli_db = contextvars.ContextVar("hudoc_cli_db", default=None)
_pokolinnia = contextvars.ContextVar("hudoc_generation", default=None)


def korin_indeksu():
    return os.path.join(KESH, "indeks")


POKOLINNIA_RX = re.compile(r"gen-[A-Za-z0-9_-]+")
ZAMOK = ".zamok"          # файл-замок покоління: читач тримає спільний замок, прибирання бере виключний
STARI_FAILY = ("hudoc.sqlite", "meta.json", "lokalni.json")   # розкладка до 0.10.0 — прямо в indeks/
_zamky = {}               # шлях покоління → відкритий файл замка (тримається до кінця процесу)


def _zamok(teka, vykliuchnyi=False, cekaty=True):
    """Замок покоління teka (fcntl.flock на teka/.zamok). Спільний — читач цього покоління (тримається до кінця процесу),
    виключний без очікування — прибирання. Повертає відкритий файл або None (зайнято чи замків немає — Windows)."""
    try:
        import fcntl
    except ImportError:       # без fcntl (Windows) прибирання не видаляє чужих поколінь — див. prybraty_pokolinnia
        return None
    try:
        f = open(os.path.join(teka, ZAMOK), "a+b")
    except OSError:
        return None
    try:
        fcntl.flock(f, (fcntl.LOCK_EX if vykliuchnyi else fcntl.LOCK_SH) | (0 if cekaty else fcntl.LOCK_NB))
    except OSError:
        f.close()
        return None
    return f


def _trymaty(teka):
    """Читач закріплює покоління teka спільним замком; False — покоління вже видалено (прибирання встигло раніше)."""
    if teka in _zamky or teka == korin_indeksu():
        return True
    f = _zamok(teka)
    if f is None:
        return os.path.isfile(os.path.join(teka, "meta.json"))
    if not os.path.isfile(os.path.join(teka, "meta.json")):
        f.close()
        return False
    _zamky[teka] = f
    return True


def indeks_teka():
    """Тека покоління індексу, закріплена за читачем до явного оновлення (0.10.0, Н6 раунду 3 аудиту практики).
    Комплект випуску лежить у indeks/gen-*; покажчик indeks/active називає активне. Читач тримає спільний замок свого
    покоління — прибирання його не видалить, поки процес працює. Без покажчика — розкладка до 0.10.0 (корінь indeks/)."""
    root = korin_indeksu()
    pinned = _pokolinnia.get()
    if pinned and pinned[0] == root:
        return pinned[1]
    for _ in range(5):
        try:
            with open(os.path.join(root, "active"), encoding="ascii") as f:
                name = f.read().strip()
            # зіпсований покажчик (порожній після втрати живлення) — як відсутній; назву з нього не використовують
            current = os.path.join(root, name) if POKOLINNIA_RX.fullmatch(name) else root
        except (FileNotFoundError, UnicodeDecodeError):
            current = root
        if not os.path.isdir(current) or _trymaty(current):
            break
    _pokolinnia.set((root, current))
    return current


def rozmir_teky(teka):
    n = 0
    for d, _, ff in os.walk(teka):
        for x in ff:
            try:
                n += os.path.getsize(os.path.join(d, x))
            except OSError:
                pass
    return n


def pokolinnia(root=None):
    """Покоління в indeks/: [(назва, шлях, час активації або None для незавершеного, розмір у байтах)], новіші — першими."""
    root = root or korin_indeksu()
    rez = []
    try:
        imena = os.listdir(root)
    except FileNotFoundError:
        return rez
    for x in imena:
        p = os.path.join(root, x)
        if not (os.path.isdir(p) and (POKOLINNIA_RX.fullmatch(x) or x.startswith("novyi-"))):
            continue
        m = os.path.join(p, "meta.json")
        try:
            rez.append((x, p, os.path.getmtime(m) if x.startswith("gen-") and os.path.isfile(m) else None, rozmir_teky(p)))
        except FileNotFoundError:     # теку щойно прибрав чи перейменував інший процес
            continue
    return sorted(rez, key=lambda r: (r[2] is not None, r[2] or 0), reverse=True)


def prybraty_pokolinnia(root=None, zalyshyty_poperednikh=1, tykho=False):
    """Лишає активне покоління й zalyshyty_poperednikh попередніх завершених; решту видаляє, якщо їх не тримає читач
    (спільний замок). Незавершені теки (novyi-*, gen-* без meta.json) — лише без замка і старші за добу. Файли розкладки
    до 0.10.0 у корені indeks/ (і KESH/slovnyky.json) видаляються, коли активне покоління вже є. Без fcntl очищення пропускаємо.
    Повертає (видалено тек, звільнено байтів, лишено зайнятих)."""
    root = root or korin_indeksu()
    try:
        with open(os.path.join(root, "active"), encoding="ascii") as f:
            aktyvne = f.read().strip()
    except FileNotFoundError:
        return 0, 0, []
    if not POKOLINNIA_RX.fullmatch(aktyvne) or not os.path.isfile(os.path.join(root, aktyvne, "meta.json")):
        return 0, 0, []
    if not _fcntl_ie():
        return 0, 0, []
    snapshot = pokolinnia(root)
    zaversheni = [g for g in snapshot if g[2] is not None and g[0] != aktyvne]
    lyshyty = {aktyvne} | {g[0] for g in zaversheni[:max(zalyshyty_poperednikh, 0)]}
    vydaleno, zvilneno, zaniati = 0, 0, []
    for nazva, p, chas, rozmir in snapshot:
        if nazva in lyshyty:
            continue
        try:
            if chas is None and time.time() - os.path.getmtime(p) < 86400:
                continue      # незавершене покоління може ще писати інший процес
        except FileNotFoundError:
            continue
        z = _zamok(p, vykliuchnyi=True, cekaty=False)
        if z is None and _fcntl_ie():
            zaniati.append(nazva)
            continue
        try:
            # Поки тримаємо замок, перевіряємо, чи не було перемикання.
            with open(os.path.join(root, "active"), encoding="ascii") as f:
                if f.read().strip() != aktyvne:
                    return vydaleno, zvilneno, zaniati
            shutil.rmtree(p)
            vydaleno += 1
            zvilneno += rozmir
        except OSError:
            zaniati.append(nazva)
        finally:
            if z:
                z.close()
            _zamky.pop(p, None)
    # розкладка до 0.10.0: 0.10.0 її не читає (стан не підтверджено — повторне завантаження), тож після першого
    # перемикання файли кореня не потрібні; відкриті старим процесом файли в Linux і macOS читаються й після видалення
    stari = [os.path.join(root, x) for x in STARI_FAILY if os.path.isfile(os.path.join(root, x))]
    if stari:
        sl = os.path.join(KESH, "slovnyky.json")
        for f in stari + ([sl] if os.path.isfile(sl) else []):
            try:
                r = os.path.getsize(f)
                os.remove(f)
                zvilneno += r
            except OSError:
                zaniati.append(os.path.basename(f))
        vydaleno += 1
    if not tykho and (vydaleno or zaniati):
        log(f"Індекс HUDOC: прибрано старих поколінь {vydaleno}, звільнено {zvilneno / 1e6:.0f} МБ"
            + (f"; лишено зайняті читачами: {', '.join(zaniati)}" if zaniati else "") + ".")
    return vydaleno, zvilneno, zaniati


def _fcntl_ie():
    try:
        import fcntl  # noqa: F401
        return True
    except ImportError:
        return False


def perevir_meta(m):
    """→ m, якщо meta.json випуску має очікувану будову; інакше ValueError. До 0.10.6 рядок, число чи список замість словника
    (або всередині «fajly») давали AttributeError замість роботи з попереднім цілим комплектом."""
    if not isinstance(m, dict) or not m:
        raise ValueError("meta.json випуску — порожній або не словник")
    f = m.get("fajly", {})
    if not isinstance(f, dict) or not all(isinstance(x, dict) for x in f.values()):
        raise ValueError("у meta.json випуску «fajly» — не словник словників")
    if not isinstance(m.get("zibrano", ""), str) or not isinstance(m.get("rozmir_gz", 0), (int, float)):
        raise ValueError("у meta.json випуску дата збирання чи розмір — не того типу")
    return m


def indeks_meta():
    try:
        with open(os.path.join(indeks_teka(), "meta.json"), encoding="utf-8") as f:
            return perevir_meta(json.load(f))
    except (FileNotFoundError, ValueError):
        return None


def sha_failu(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def vidbytok(p):
    st = os.stat(p)
    return [st.st_size, st.st_mtime_ns]


def lok_stan():
    try:
        with open(os.path.join(indeks_teka(), "lokalni.json"), encoding="utf-8") as f:
            state = json.load(f)
        return state if isinstance(state, dict) else {}
    except (FileNotFoundError, ValueError):
        return {}


def zapysaty_stan(st):
    with tempfile.NamedTemporaryFile(dir=indeks_teka(), mode="w", encoding="utf-8", delete=False) as tmp:
        json.dump(st, tmp, indent=1)
    os.replace(tmp.name, os.path.join(indeks_teka(), "lokalni.json"))


def lok_tsilyi(nazva, sha256_gz=None):
    """Локальний файл індексу nazva (hudoc.sqlite, slovnyky.json) цілий: SHA-256 = записаному під час завантаження
    (перераховується, коли змінилися розмір чи час зміни) і, якщо задано sha256_gz, належить цьому випуску.
    Кеш без підтвердженого стану потребує повторного завантаження."""
    p = os.path.join(indeks_teka(), nazva)
    if not os.path.isfile(p):
        return False
    st = lok_stan()
    z = st.get(nazva)
    if not isinstance(z, dict) or not z.get("sha256"):
        return False
    if sha256_gz and z.get("sha256_gz") != sha256_gz:
        return False
    if z.get("vidbytok") == vidbytok(p):
        return True
    if sha_failu(p) != z["sha256"]:
        log(f"Локальний файл індексу {nazva} змінено після завантаження (SHA-256 інший) — не використовую.")
        return False
    z["vidbytok"] = vidbytok(p)
    zapysaty_stan(st)
    return True


def indeks_db():
    f = os.path.join(indeks_teka(), "hudoc.sqlite")
    meta = indeks_meta() or {}
    h = sha_vypusku(meta, "hudoc.sqlite.gz")
    sl = sha_vypusku(meta, "slovnyky.json")
    if not h or not lok_tsilyi("hudoc.sqlite", h):
        return None
    if sl and not lok_tsilyi("slovnyky.json", sl):
        return None
    return f


def atomarno(shliakh, pysaty):
    """Файл кешу: pysaty(тимчасовий шлях), потім заміна. Назва тимчасового файла — своя в кожного процесу; обрив запису
    не лишає частини файла під справжньою назвою."""
    tmp = f"{shliakh}.{os.getpid()}.tmp"
    try:
        pysaty(tmp)
        os.replace(tmp, shliakh)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def zavantazhyty(url, shliakh):
    req = urllib.request.Request(url, headers={"User-Agent": UA})

    def pysaty(tmp):
        with urllib.request.urlopen(req, timeout=600) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
    atomarno(shliakh, pysaty)


def sha_vypusku(viddal, nazva):
    """Очікуваний SHA-256 файла випуску: sha256_gz (база) або fajly.<назва>.sha256 (з 0.9.0)."""
    if nazva == "hudoc.sqlite.gz" and viddal.get("sha256_gz"):
        return viddal["sha256_gz"]
    return ((viddal.get("fajly") or {}).get(nazva) or {}).get("sha256")


def aktyvuvaty_indeks(viddal):
    """Завантажує й перевіряє всі частини випуску viddal у тимчасові файли; лише після перевірки всіх — заміняє базу,
    словники й meta.json. Частина без SHA-256 у meta.json: база — відмова всього комплекту; словники — не беруться
    з випуску (будуються з HUDOC на вимогу), про що сказано в журналі."""
    root = korin_indeksu()
    os.makedirs(root, exist_ok=True)
    h_gz = sha_vypusku(viddal, "hudoc.sqlite.gz")
    if not h_gz:
        raise KomplektNeAktyvovano("у meta.json випуску немає SHA-256 бази (sha256_gz)")
    teka = tempfile.mkdtemp(prefix="novyi-", dir=root)   # незавершений комплект — не gen-*: прибирання його не чіпає
    zamok = _zamok(teka, vykliuchnyi=True)
    gz, novyi = os.path.join(teka, "hudoc.sqlite.gz"), os.path.join(teka, "hudoc.sqlite.novyi")
    sl_novyi = os.path.join(teka, "slovnyky.json.novyi")
    try:
        try:
            zavantazhyty(f"{RELIZ}/hudoc.sqlite.gz", gz)
        except (OSError, urllib.error.URLError) as e:
            raise KomplektNeAktyvovano(f"база не завантажилася ({e})")
        if sha_failu(gz) != h_gz:
            raise KomplektNeAktyvovano("база пошкоджена під час завантаження (SHA-256 не збігається)")
        with gzip.open(gz, "rb") as fi, open(novyi + ".tmp", "wb") as fo:
            shutil.copyfileobj(fi, fo, 1 << 20)
        db = sqlite3.connect(novyi + ".tmp")
        try:
            db.execute("SELECT itemid FROM echr LIMIT 1").fetchone()
        finally:
            db.close()
        os.replace(novyi + ".tmp", novyi)
        h_sl = sha_vypusku(viddal, "slovnyky.json")
        if h_sl:
            try:
                zavantazhyty(f"{RELIZ}/slovnyky.json", sl_novyi)
            except (OSError, urllib.error.URLError) as e:
                raise KomplektNeAktyvovano(f"словники не завантажилися ({e})")
            if sha_failu(sl_novyi) != h_sl:
                raise KomplektNeAktyvovano("словники пошкоджені під час завантаження (SHA-256 не збігається)")
            with open(sl_novyi, encoding="utf-8") as f:
                if not isinstance(json.load(f), dict):
                    raise ValueError("некоректний формат словників")
        else:
            log("У meta.json випуску немає SHA-256 словників — словники з випуску не беру (буду брати з HUDOC).")
        # Одне перемикання після запису всього комплекту. Старі читачі
        # продовжують використовувати каталог свого покоління.
        st = {}
        for name, src, digest in [("hudoc.sqlite", novyi, h_gz), ("slovnyky.json", sl_novyi, h_sl)]:
            if not digest:
                continue
            dst = os.path.join(teka, name)
            os.replace(src, dst)
            st[name] = {"sha256_gz": digest, "sha256": sha_failu(dst), "vidbytok": vidbytok(dst)}
        os.remove(gz)
        for name, data in [("lokalni.json", st), ("meta.json", viddal)]:
            with open(os.path.join(teka, name), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        gen = os.path.join(root, "gen-" + os.path.basename(teka)[len("novyi-"):])
        os.rename(teka, gen)      # замок іде за текою (той самий inode)
        teka = gen
        with tempfile.NamedTemporaryFile(dir=root, mode="w", delete=False, encoding="ascii") as tmp:
            tmp.write(os.path.basename(teka))
        try:
            os.replace(tmp.name, os.path.join(root, "active"))
        finally:
            if os.path.exists(tmp.name):
                os.unlink(tmp.name)
        _pokolinnia.set((root, teka))
        if zamok:                 # тепер це покоління читача: виключний замок → спільний
            import fcntl
            fcntl.flock(zamok, fcntl.LOCK_SH)
            _zamky[teka] = zamok
            zamok = None
    except (Exception, SystemExit) as exc:
        # Не вилучати каталог, на який вже міг перемкнутися покажчик.
        try:
            with open(os.path.join(root, "active"), encoding="ascii") as f:
                active = f.read().strip()
        except FileNotFoundError:
            active = None
        if active != os.path.basename(teka):
            shutil.rmtree(teka, ignore_errors=True)
        if zamok:
            zamok.close()
        if isinstance(exc, (OSError, EOFError, ValueError, sqlite3.Error)):
            raise KomplektNeAktyvovano(str(exc)) from exc
        raise


def onovyty_indeks(prymusovo=False, tykho=False):
    """Завантажує індекс із релізу espl-hudoc, якщо локального немає, він змінений або вийшов новіший. Повертає шлях
    або None. Новий комплект, який не пройшов перевірки, не активується — лишається попередній цілий (з попередженням)."""
    scoped = _cli_db.get()
    if scoped is not None and not prymusovo:
        return scoped[0]
    _pokolinnia.set(None)
    os.makedirs(korin_indeksu(), exist_ok=True)
    lok = indeks_meta()
    perevirka = os.path.join(korin_indeksu(), ".perevireno")
    if not prymusovo and lok and indeks_db() and os.path.exists(perevirka) and time.time() - os.path.getmtime(perevirka) < 6 * 3600:
        return indeks_db()
    try:
        req = urllib.request.Request(f"{RELIZ}/meta.json", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            viddal = perevir_meta(json.loads(r.read().decode("utf-8")))
    except Exception as e:
        if not tykho:
            log(f"Реліз індексу недоступний ({e}); працюю {'з локальним індексом' if indeks_db() else 'з HUDOC напряму'}.")
        return indeks_db()
    h = sha_vypusku(viddal, "hudoc.sqlite.gz")
    if not prymusovo and lok == viddal and h and indeks_db():
        open(perevirka, "w").close()
        return indeks_db()
    log(f"Завантажую індекс HUDOC від {viddal.get('zibrano','?')} ({viddal.get('rozmir_gz',0)/1e6:.0f} МБ; одноразово, ≈5–30 с; "
        f"щоб це не сталося посеред роботи — на початку: indeks --onovyty)…")
    try:
        aktyvuvaty_indeks(viddal)
        open(perevirka, "w").close()
        prybraty_pokolinnia()
    except KomplektNeAktyvovano as e:
        with contextlib.suppress(OSError):      # інакше наступні 6 год старий індекс читався б без попередження
            os.remove(perevirka)
        db = indeks_db()
        if db:
            log(f"УВАГА: новий випуск індексу від {viddal.get('zibrano', '?')} не активовано ({e}); працюю з попереднім "
                f"від {(indeks_meta() or {}).get('zibrano', '?')}.")
            return db
        if tykho:
            log(f"УВАГА: індекс не завантажено ({e}) — працюю з HUDOC напряму.")
            return None
        raise SystemExit(f"Індекс не завантажено: {e}. Назвіть користувачу дію (завантаження релізу espl-hudoc) і "
                         "причину; повторіть пізніше або працюйте з HUDOC напряму (--dzherelo api).")
    return indeks_db()


def vik_indeksu(m):
    import datetime as dt
    try:
        z = dt.datetime.fromisoformat(m["zibrano"].replace("Z", "+00:00"))
        return (dt.datetime.now(dt.timezone.utc) - z).days
    except Exception:
        return None


# ---------- словники ----------
def slovnyky(onovyty=False):
    base = indeks_teka()
    digest = sha_vypusku(indeks_meta() or {}, "slovnyky.json")
    if digest and not onovyty and lok_tsilyi("slovnyky.json", digest):
        with open(os.path.join(base, "slovnyky.json"), encoding="utf-8") as f:
            return json.load(f)
    # Окремий кеш API не перезаписує дані випуску.
    os.makedirs(base, exist_ok=True)
    name = os.path.join(base, "slovnyky-api.json")
    if not onovyty and os.path.isfile(name) and time.time() - os.path.getmtime(name) < 30 * 86400:
        try:
            with open(name, encoding="utf-8") as f:
                rez = json.load(f)
            if isinstance(rez, dict) and rez:
                return rez
        except ValueError:      # порожній чи обрізаний після втрати живлення — зібрати знову
            pass
    rez = zibraty_slovnyky()
    with tempfile.NamedTemporaryFile(dir=base, mode="w", encoding="utf-8", delete=False) as f:
        json.dump(rez, f, ensure_ascii=False)
    os.replace(f.name, name)
    return rez


def zibraty_slovnyky():
    rez = {}
    for nazva, baza, site in (("echr", ECHR, "_global,_globaleng,echr,echrmain,echreng"),
                              ("exec", EXEC, "_global,_globaleng,exec,execmain,execeng")):
        url = (f"{baza}/app/odata/resources?endpoint=Taxonomy&select=Title,TermParent,TermName,TermValue,ItemOrder"
               f"&filter=Site%5B{site}%5D&order=siteDesc")
        d = {}
        for x in zapyt(url):
            d.setdefault(x["Title"], {})[x["TermValue"]] = {"nazva": x["TermName"], "batko": x["TermParent"]}
        rez[nazva] = d
    return rez


def tezaurus_kody(slovo, sl):
    kw = sl["echr"].get("ECHR Keywords", {})
    if re.fullmatch(r"\d+", slovo):
        return [slovo]
    s = slovo.lower()
    return [k for k, v in kw.items() if s in v["nazva"].lower()]


def rozshyfruvaty_tezaurus(kody, sl):
    kw = sl["echr"].get("ECHR Keywords", {})
    return "; ".join(kw.get(k, {}).get("nazva", k) for k in (kody or "").split(";") if k)


# ---------- перевірка введення (з 19.12.2026; ті самі правила — у codices.py і cjeu.py) ----------
def data_iso(s, nazva="--vid"):
    """Дата РРРР-ММ-ДД, ДД.ММ.РРРР чи РРРР → РРРР-ММ-ДД; неіснуюча дата чи інший формат — помилка (раніше фільтр
    мовчки зникав: дати порівнювалися як рядки, і «01.01.2025» пропускала все)."""
    if not s:
        return s
    t = s.strip()
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", t) or None
    if m:
        r, mi, d = m.groups()
    elif re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", t):
        d, mi, r = t.split(".")
    elif re.fullmatch(r"\d{4}", t):
        r, mi, d = t, "12" if nazva == "--do" else "1", "31" if nazva == "--do" else "1"
    else:
        raise SystemExit(f"{nazva}: «{s}» — дата має бути РРРР-ММ-ДД, ДД.ММ.РРРР або РРРР")
    try:
        return dt.date(int(r), int(mi), int(d)).isoformat()
    except ValueError:
        raise SystemExit(f"{nazva}: «{s}» — такої дати немає")


def mezhi_dat(vid, do):
    vid, do = data_iso(vid, "--vid"), data_iso(do, "--do")
    if vid and do and vid > do:
        raise SystemExit(f"--vid {vid} пізніше за --do {do}")
    return vid, do


def vybir(znach, dozvoleni, nazva, synonimy=None):
    """Значення зі списку (без урахування регістру) або синонім → канонічне; інакше помилка з переліком."""
    z = (znach or "").strip().lower()
    for d in dozvoleni:
        if z == d.lower():
            return d
    for k, v in (synonimy or {}).items():
        if z in v:
            return k
    raise SystemExit(f"{nazva}: «{znach}» — можливі: {', '.join(dozvoleni)}")


def teka_dlia(shliakh):
    """Створює теку для файла виводу (раніше — FileNotFoundError з traceback)."""
    d = os.path.dirname(os.path.abspath(shliakh or "."))
    if shliakh and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)


def norm_zaiava(s):
    """№ заяви: «21722-11», « no. 21722/11 », «№21722/11», «заява № 21722/11», «21722/2011» → «21722/11»."""
    t = (s or "").strip().strip("«»\"'")
    t = re.sub(r"^(?:заяв[аиу]?|application|app\.?)\s*", "", t, flags=re.I)
    t = re.sub(r"^(?:no\.?|nos\.?|№+|N°)\s*", "", t, flags=re.I).strip()
    m = re.fullmatch(r"(\d{1,6})\s*[/\-‑–]\s*(\d{2}|\d{4})", t)
    if not m:
        return t
    rik = m.group(2)
    return f"{m.group(1)}/{rik[-2:] if len(rik) == 4 else rik}"


def norm_stattia(s):
    """Стаття: «6§1», «6 § 1», «6.1», «Art. 6-1», «ст. 6» → «6-1» / «6»; «p1-1» → «P1-1»."""
    t = re.sub(r"^(?:art(?:icle)?\.?|ст(?:аття)?\.?)\s*", "", (s or "").strip(), flags=re.I)
    t = re.sub(r"\s*(?:§|\.|п\.)\s*", "-", t)
    t = re.sub(r"\s+", "", t)
    return re.sub(r"^p", "P", t)


SKLAD_SYNONIMY = {"vp": ["grand", "grandchamber", "gc", "велика", "велика палата", "вп"],
                  "palata": ["chamber", "палата"], "komitet": ["committee", "комітет"]}


# ---------- фільтри ----------
def sp(x):
    return [t.strip() for t in (x or "").split(",") if t.strip()]


def tokeny(v):
    return set(t.strip() for t in (v or "").split(";") if t.strip())


def stattia_ye(x):
    """0.10.7: чи може бути така стаття Конвенції чи Протоколу («6-1», «P1-1», «14+8», старі номери до 66); «99», «P99» — ні."""
    for c in x.split("+"):
        m = re.fullmatch(r"(?:(\d{1,2})|P(\d{1,2})|F\d+)(?:-[\w-]+)?", c)
        if not m or (m[1] and not 1 <= int(m[1]) <= 66) or (m[2] and not 1 <= int(m[2]) <= 16):
            return False
    return True


def zbih_statti(tok, x):
    return any(t == x or t.startswith(x + "-") or t.startswith(x + "+") for t in tok)


def filtry(a, sl):
    """Розбір фільтрів: множини для точної перевірки + частини запиту HUDOC."""
    f = {}
    mova = (a.mova or "eng").lower()
    if a.typ and a.typ != "vsi":
        dt_, ukr = set(), False
        for t in sp(a.typ):
            if t == "pereklady":
                ukr = True; continue
            if t not in TYPY:
                raise SystemExit(f"Невідомий --typ {t}; можливі: {', '.join(TYPY)}, pereklady, vsi")
            if mova not in TYPY[t]:
                # раніше тип мовчки зникав, і --typ rezume --mova ukr давав рішення англійською
                raise SystemExit(f"--typ {t}: версії мовою {mova} в HUDOC немає; є: {', '.join(TYPY[t])}"
                                 + (" (українські переклади рішень і ухвал — --typ pereklady)" if mova == "ukr" else ""))
            dt_.add(TYPY[t][mova])
        f["doctype"], f["ukr"] = dt_, ukr
    f["derzhava"] = set(x.upper() for x in sp(a.derzhava))
    for x in f["derzhava"]:
        if not re.fullmatch(r"[A-Z]{3}", x):
            raise SystemExit(f"--derzhava: «{x}» — код держави HUDOC з трьох латинських літер (UKR, POL, RUS…)")
    if mova not in ("eng", "fre", "ukr"):
        raise SystemExit(f"--mova: «{a.mova}» — можливі: eng, fre, ukr")
    f["sklad"] = set(k for s in sp(a.sklad) for k in SKLAD[vybir(s, list(SKLAD), "--sklad", SKLAD_SYNONIMY)])
    try:
        f["vazhl"] = set(VAZHL[v.lower()] for v in sp(a.vazhlyvist))
    except KeyError:
        raise SystemExit("--vazhlyvist: key, 1, 2, 3")
    f["stattia"], f["por"], f["nepor"] = ([norm_stattia(x) for x in sp(v)] for v in (a.stattia, a.porushennia, a.neporushennia))
    for nazva, vals in (("--stattia", f["stattia"]), ("--porushennia", f["por"]), ("--neporushennia", f["nepor"])):
        for x in vals:
            if not stattia_ye(x):
                raise SystemExit(f"{nazva}: «{x}» — такої статті Конвенції чи Протоколів немає (приклади: 6-1, 8, 14+8, P1-1)")
    for t in (getattr(a, "tekst", None) or []):
        if t.count('"') % 2:
            raise SystemExit(f"Фраза «{t}»: непарна кількість лапок — HUDOC нічого не знайде. Лапки навколо однієї фрази не потрібні.")
    f["zaiava"] = [norm_zaiava(x) for x in sp(a.zaiava)]
    f["ecli"] = (a.ecli or "").strip().upper() or None
    f["vid"], f["do"] = mezhi_dat(a.vid, a.do)
    f["dumka"] = a.okrema_dumka
    kody = []
    for s in sp(a.tezaurus):
        kody += tezaurus_kody(s, sl)
    if a.tezaurus and not kody:
        raise SystemExit(f"Тезаурус: не знайдено «{a.tezaurus}». Список: slovnyky --tezaurus <слово>")
    f["tez"] = set(kody)
    return f


TEZ_PAKET = 60   # кодів тезауруса в одному запиті HUDOC


def zapyt_hudoc(f, a):
    """Перший запит (без поділу тезауруса на пакети) — для опису й лічильників."""
    return zapyty_hudoc(f, a)[0]


def zapyty_hudoc(f, a):
    """Запити HUDOC за фільтрами; понад TEZ_PAKET кодів тезауруса — кількома запитами по TEZ_PAKET кодів (раніше коди
    після 60-го відкидалися мовчки — № 21). Видачі зводить vybirka() без дублів."""
    ch = ["contentsitename:ECHR"]
    d = [f"doctype:{x}" for x in sorted(f.get("doctype", ()))] + (["languageisocode:UKR"] if f.get("ukr") else [])
    if d:
        ch.append("(" + " OR ".join(d) + ")")
    if f["derzhava"]:
        ch.append("(" + " OR ".join(f"respondent:{x}" for x in sorted(f["derzhava"])) + ")")
    if f["sklad"]:
        # без лапок HUDOC шукає неточно (DECGRANDCHAMBER OR GRANDCHAMBER для України — 0 замість 3)
        ch.append("(" + " OR ".join(f'documentcollectionid2:"{k}"' for k in sorted(f["sklad"])) + ")")
    if f["vazhl"]:
        ch.append("(" + " OR ".join(f"importance:{k}" for k in sorted(f["vazhl"])) + ")")
    if f["stattia"]:
        ch.append("(" + " OR ".join(f"article:{x}" for x in f["stattia"]) + ")")
    if f["por"]:
        ch.append("(" + " OR ".join(f'violation:"{x}"' for x in f["por"]) + ")")
    if f["nepor"]:
        ch.append("(" + " OR ".join(f'nonviolation:"{x}"' for x in f["nepor"]) + ")")
    if f["zaiava"]:
        ch.append("(" + " OR ".join(f'appno:"{x}"' for x in f["zaiava"]) + ")")
    if f["ecli"]:
        ch.append(f'ecli:"{f["ecli"]}"')
    if f["vid"]:
        ch.append(f'kpdate>="{f["vid"]}T00:00:00.0Z"')
    if f["do"]:
        ch.append(f'kpdate<="{f["do"]}T23:59:59.0Z"')
    if f["dumka"]:
        ch.append("separateopinion:TRUE")
    kinets = []
    for t in (getattr(a, "tekst", None) or []):
        t = t.strip()
        # вираз з OR / AND — завжди в дужках: без них HUDOC застосовував OR не до фрази, а до всього запиту (0.10.6)
        kinets.append(f"({t})" if (t.startswith("(") or " OR " in t or " AND " in t) else f'"{t}"')
    if getattr(a, "zapyt", None):
        kinets.append(f"({a.zapyt})")
    if not f["tez"]:
        return [" AND ".join(ch + kinets)]
    kody = sorted(f["tez"])
    return [" AND ".join(ch + ["(" + " OR ".join(f"kpthesaurus:{k}" for k in kody[i:i + TEZ_PAKET]) + ")"] + kinets)
            for i in range(0, len(kody), TEZ_PAKET)]


def vidpovidaie(r, f):
    """Точна перевірка запису (сервер HUDOC шукає за полями неточно)."""
    if "doctype" in f and (f["doctype"] or f["ukr"]):
        if not (r.get("doctype") in f["doctype"] or (f["ukr"] and r.get("languageisocode") == "UKR")):
            return False
    if f["derzhava"] and not (f["derzhava"] & tokeny(r.get("respondent"))):
        return False
    if f["sklad"] and not (f["sklad"] & tokeny(r.get("documentcollectionid2"))):
        return False
    if f["vazhl"] and (r.get("importance") or "") not in f["vazhl"]:
        return False
    if f["stattia"] and not any(zbih_statti(tokeny(r.get("article")), x) for x in f["stattia"]):
        return False
    if f["por"] and not any(zbih_statti(tokeny(r.get("violation")), x) for x in f["por"]):
        return False
    if f["nepor"] and not any(zbih_statti(tokeny(r.get("nonviolation")), x) for x in f["nepor"]):
        return False
    if f["zaiava"] and not (set(f["zaiava"]) & tokeny(r.get("appno"))):
        return False
    if f["ecli"] and (r.get("ecli") or "") != f["ecli"]:
        return False
    d = (r.get("kpdate") or "")[:10]
    if f["vid"] and d < f["vid"]:
        return False
    if f["do"] and d > f["do"]:
        return False
    if f["dumka"] and (r.get("separateopinion") or "").upper() != "TRUE":
        return False
    if f["tez"] and not (f["tez"] & tokeny(r.get("kpthesaurus"))):
        return False
    return True


def z_indeksu(f, db):
    """Кандидати з SQLite за грубими умовами; точна перевірка — vidpovidaie()."""
    umovy, par = [], []
    dt_ = sorted(f.get("doctype", ()))
    if dt_ or f.get("ukr"):
        u = []
        if dt_:
            u.append("doctype IN (%s)" % ",".join("?" * len(dt_))); par += dt_
        if f.get("ukr"):
            u.append("languageisocode='UKR'")
        umovy.append("(" + " OR ".join(u) + ")")
    if f["vid"]:
        umovy.append("substr(kpdate,1,10)>=?"); par.append(f["vid"])
    if f["do"]:
        umovy.append("substr(kpdate,1,10)<=?"); par.append(f["do"])
    if f["derzhava"]:
        umovy.append("(" + " OR ".join("respondent LIKE ?" for _ in f["derzhava"]) + ")")
        par += [f"%{x}%" for x in sorted(f["derzhava"])]
    if f["zaiava"]:
        umovy.append("(" + " OR ".join("appno LIKE ?" for _ in f["zaiava"]) + ")")
        par += [f"%{x}%" for x in f["zaiava"]]
    if f["ecli"]:
        umovy.append("ecli=?"); par.append(f["ecli"])
    sql = "SELECT * FROM echr" + (" WHERE " + " AND ".join(umovy) if umovy else "") + " ORDER BY kpdate DESC"
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(sql, par)]
    con.close()
    return rows


def vybirka(a, sl, dzherelo="auto"):
    """Повертає (записи, опис джерела). a._filtry — розібрані фільтри (для зведення порушень у cmd_meta)."""
    f = filtry(a, sl)
    a._filtry = f
    povnotekst = bool(getattr(a, "tekst", None) or getattr(a, "zapyt", None))
    zqs = zapyty_hudoc(f, a)
    pakety = f" (тезаурус — {len(zqs)} запити по {TEZ_PAKET} кодів, зведено без дублів)" if len(zqs) > 1 else ""
    db = None
    if dzherelo != "api" and not povnotekst:
        db = onovyty_indeks(tykho=(dzherelo == "auto"))
        if dzherelo == "indeks" and not db:
            raise SystemExit("Індексу немає і його не вдалося завантажити.")
    if db:
        m = indeks_meta() or {}
        rows = [r for r in z_indeksu(f, db) if vidpovidaie(r, f)]
        opys = f"індекс від {m.get('zibrano','?')[:10]} ({m.get('echr', '?')} док.)"
        vik = vik_indeksu(m)
        if vik is not None and vik > STARYI_INDEKS:
            log(f"УВАГА: індекс старший за {STARYI_INDEKS} днів ({vik} дн.) — перевірте збірку «Збірка індексу HUDOC».")
        nep = nepovnota_indeksu(m, "echr")
        if nep:
            log(f"УВАГА: {nep}")
            opys += f"; {nep}"
        mx = m.get("max_createddate")
        if mx:  # документи, додані після збирання індексу
            try:
                novi, bachyv_n = [], set()
                for zq in zqs:
                    for r in rezultaty(zq + f' AND createddate>"{mx}"', POLIA_ECHR)[0]:
                        if r.get("itemid") not in bachyv_n:
                            bachyv_n.add(r.get("itemid")); novi.append(r)
            except SystemExit as e:   # HUDOC недоступний — працюємо з індексом
                log(f"УВАГА: HUDOC недоступний ({e}) — показано лише записи індексу; документи, додані в HUDOC "
                    f"після {mx[:10]}, не перевірено.")
                opys += f"; HUDOC недоступний — документи, додані після {mx[:10]}, не перевірено"
            else:
                bachyv = {r["itemid"] for r in rows}
                dod = [r for r in novi if vidpovidaie(r, f) and r.get("itemid") not in bachyv]
                rows = dod + rows
                opys += f" + {len(dod)} доданих у HUDOC після збирання"
        rows.sort(key=lambda r: r.get("kpdate") or "", reverse=True)
        a._vsogo = len(rows)
        if getattr(a, "limit", None):
            rows = rows[:a.limit]
        return rows, opys + pakety
    lim = getattr(a, "limit", None)
    rows, bachyv, vsogo, zupyneno = [], set(), 0, False
    for zq in zqs:
        zv = {}
        rr, vs = rezultaty(zq, POLIA_ECHR, limit=lim, filtr=lambda r: vidpovidaie(r, f), zvit=zv)
        vsogo += vs
        zupyneno = zupyneno or bool(zv.get("zupyneno"))
        for r in rr:
            if r.get("itemid") not in bachyv:
                bachyv.add(r.get("itemid")); rows.append(r)
    rows.sort(key=lambda r: r.get("kpdate") or "", reverse=True)
    if lim:
        zupyneno = zupyneno or len(rows) > lim
        rows = rows[:lim]
    # з --limit перегляд міг зупинитися: точна кількість після фільтра тоді невідома
    a._vsogo = (f"≥{len(rows)} (перегляд зупинено на --limit; HUDOC за запитом — {vsogo})" if zupyneno else len(rows))
    return rows, (f"HUDOC напряму: запит «{zqs[0]}»{pakety}; HUDOC {vsogo}, після точного фільтра {len(rows)}"
                  + ("; перегляд зупинено на --limit" if zupyneno else ""))


def nepovnota_indeksu(m, tabl):
    """Текст про неповне охоплення таблиці індексу або "" (з 0.7.0 — поле povne у meta.json; для старих випусків —
    порівняння v_indeksi з лічильником HUDOC; непояснений залишок — неповнота за будь-якого відсотка, № 20)."""
    z = (m.get("povnota") or {}).get(tabl) or {}
    if not z:
        return ""
    if z.get("povne") is False or (z.get("povne") is None and z.get("v_indeksi", 0) < z.get("hudoc", 0)):
        return (f"індекс {tabl} неповний: {z.get('v_indeksi', z.get('unikalnykh'))} з {z.get('hudoc')} за лічильником HUDOC "
                f"(непояснено {z.get('nepoiasneno', max(0, z.get('hudoc', 0) - z.get('v_indeksi', 0)))})")
    return ""


# ---------- держава порушення в справах із кількома відповідачами (№ 15) ----------
KRAINY = {  # назви держав у висновках HUDOC (англ. і франц.) → код; доповнюється словником Country Codes
    "russia": "RUS", "russie": "RUS", "ukraine": "UKR", "republic of moldova": "MDA", "république de moldova": "MDA",
    "moldova": "MDA", "georgia": "GEO", "géorgie": "GEO", "azerbaijan": "AZE", "azerbaïdjan": "AZE", "armenia": "ARM",
    "arménie": "ARM", "greece": "GRC", "grèce": "GRC", "serbia": "SRB", "serbie": "SRB", "slovenia": "SVN",
    "slovénie": "SVN", "italy": "ITA", "italie": "ITA", "belgium": "BEL", "belgique": "BEL", "monaco": "MCO",
    "romania": "ROU", "roumanie": "ROU", "turkey": "TUR", "turquie": "TUR", "türkiye": "TUR", "hungary": "HUN",
    "hongrie": "HUN", "cyprus": "CYP", "chypre": "CYP", "slovakia": "SVK", "slovaquie": "SVK", "poland": "POL",
    "pologne": "POL", "croatia": "HRV", "croatie": "HRV", "bosnia and herzegovina": "BIH", "bosnie-herzégovine": "BIH",
    "montenegro": "MNE", "monténégro": "MNE", "north macedonia": "MKD", "former yugoslav republic of macedonia": "MKD",
    "ex-république yougoslave de macédoine": "MKD", "bulgaria": "BGR", "bulgarie": "BGR", "germany": "DEU",
    "allemagne": "DEU", "france": "FRA", "united kingdom": "GBR", "royaume-uni": "GBR", "spain": "ESP", "espagne": "ESP",
    "portugal": "PRT", "netherlands": "NLD", "pays-bas": "NLD", "austria": "AUT", "autriche": "AUT", "switzerland": "CHE",
    "suisse": "CHE", "latvia": "LVA", "lettonie": "LVA", "lithuania": "LTU", "lituanie": "LTU", "estonia": "EST",
    "estonie": "EST", "czech republic": "CZE", "république tchèque": "CZE", "malta": "MLT", "malte": "MLT",
    "albania": "ALB", "albanie": "ALB", "luxembourg": "LUX", "liechtenstein": "LIE", "san marino": "SMR",
    "saint-marin": "SMR", "andorra": "AND", "andorre": "AND", "iceland": "ISL", "islande": "ISL", "ireland": "IRL",
    "irlande": "IRL", "norway": "NOR", "norvège": "NOR", "sweden": "SWE", "suède": "SWE", "finland": "FIN",
    "finlande": "FIN", "denmark": "DNK", "danemark": "DNK",
}


def _kod_krainy(nazva, sl=None):
    t = re.sub(r"^(the|la|le|l')\s+", "", (nazva or "").strip().lower())
    t = re.sub(r"^the\s+", "", t)
    if t in KRAINY:
        return KRAINY[t]
    for k, v in ((sl or {}).get("echr", {}).get("Country Codes", {}) or {}).items():
        if re.sub(r"^the\s+", "", v.get("nazva", "").lower()) == t:
            return k
    return None


def _verkhnii_riven(s, rozd=";"):
    """Ділить рядок за rozd поза дужками."""
    rez, gl, buf = [], 0, ""
    for c in s or "":
        if c == "(":
            gl += 1
        elif c == ")":
            gl = max(0, gl - 1)
        if c == rozd and gl == 0:
            rez.append(buf); buf = ""
        else:
            buf += c
    rez.append(buf)
    return [x.strip() for x in rez if x.strip()]


def _duzhky_verkhnioho_rivnia(seg):
    rez, gl, poch = [], 0, None
    for i, c in enumerate(seg):
        if c == "(":
            if gl == 0:
                poch = i + 1
            gl += 1
        elif c == ")" and gl:
            gl -= 1
            if gl == 0 and poch is not None:
                rez.append(seg[poch:i])
    return rez


def _statti_segmenta(seg):
    tok = set()
    t = seg
    for m in re.finditer(r"(?i)article (\d+)(?: (?:para\.|§) ?(\d+))? (?:of|du) Protocol(?:e)? (?:No\.|n°) ?(\d+)", t):
        tok.add(f"P{m.group(3)}-{m.group(1)}" + (f"-{m.group(2)}" if m.group(2) else ""))
    t = re.sub(r"(?i)article \d+(?: (?:para\.|§) ?\d+)? (?:of|du) Protocol(?:e)? (?:No\.|n°) ?\d+", " ", t)
    for m in re.finditer(r"(?i)\barticle (\d+[0-9a-z+\-]*)", t):
        for x in m.group(1).split("+"):
            if x:
                tok.add(x.strip("-"))
    return tok


def derzhavy_porushennia(r, statti=None, sl=None):
    """Держави, яким у висновках HUDOC приписано порушення статей statti (усіх, якщо None): (множина кодів,
    чи є сегменти без визначеної держави). Одна держава-відповідач — порушення її; кілька — лише за назвою держави
    в кінці сегмента «Violation of Article … (Russia)». Резолютивну частину не звіряє."""
    resp = tokeny(r.get("respondent"))
    rez, nevyzn = set(), False
    for seg in _verkhnii_riven(r.get("conclusion") or ""):
        if not re.match(r"(?i)violation (of|de)\b", seg):
            continue
        tok = _statti_segmenta(seg)
        if statti and not any(zbih_statti(tok, x) for x in statti):
            continue
        d = {k for k in (_kod_krainy(x, sl) for x in _duzhky_verkhnioho_rivnia(seg)) if k} & resp
        if d:
            rez |= d
        elif len(resp) == 1:
            rez |= resp
        else:
            nevyzn = True
    return rez, nevyzn


def atrybutsiia_porushennia(r, derzhavy, statti, sl=None):
    """«tak» — порушення статті приписано одній із derzhavy; «insha» — лише іншій державі-відповідачу;
    «nevyznacheno» — у висновках держави не названо чи сегмента немає (у справі з кількома відповідачами)."""
    rez, nevyzn = derzhavy_porushennia(r, statti, sl)
    if rez & set(derzhavy):
        return "tak"
    if rez and not nevyzn:
        return "insha"
    if not rez and not nevyzn and len(tokeny(r.get("respondent"))) == 1:
        return "tak"   # висновків немає, але метадані violation збіглися і відповідач один
    return "nevyznacheno"


def zvedennia_porushen(rows, f, sl=None):
    """Для фільтрів --derzhava і --porushennia: які записи вибірки — порушення саме цієї держави (за метаданими)."""
    z = {"tak": [], "insha": [], "nevyznacheno": []}
    if not (f.get("derzhava") and f.get("por")):
        return z
    for r in rows:
        z[atrybutsiia_porushennia(r, f["derzhava"], f["por"], sl)].append(r.get("itemid"))
    return z


def derzhava_porushennia_tekst(r, sl=None):
    """Колонка реєстру: «UKR: 6, 6-1; RUS: P1-1» або «?: 6» (держава не визначена)."""
    resp = tokeny(r.get("respondent"))
    za = {}
    for seg in _verkhnii_riven(r.get("conclusion") or ""):
        if not re.match(r"(?i)violation (of|de)\b", seg):
            continue
        d = {k for k in (_kod_krainy(x, sl) for x in _duzhky_verkhnioho_rivnia(seg)) if k} & resp
        d = d or (resp if len(resp) == 1 else {"?"})
        for k in d:
            za.setdefault(k, set()).update(_statti_segmenta(seg))
    return "; ".join(f"{k}: {', '.join(sorted(v))}" for k, v in sorted(za.items()))


def sklad_lyudskyi(r):
    c = tokeny(r.get("documentcollectionid2"))
    if c & {"GRANDCHAMBER", "DECGRANDCHAMBER"}: return "Велика палата"
    if c & {"COMMITTEE", "ADMISSIBILITYCOM"}: return "Комітет"
    if c & {"CHAMBER", "ADMISSIBILITY"}: return "Палата"
    return ""


def riadok(r, sl):
    ob = sl["echr"].get("OriginatingBody", {})
    return {
        "itemid": r.get("itemid", ""),
        "data": (r.get("kpdate") or "")[:10],
        "nazva": r.get("docname", ""),
        "typ": r.get("doctype", ""),
        "sklad": sklad_lyudskyi(r),
        "orhan": ob.get(r.get("originatingbody") or "", {}).get("nazva", ""),
        "vazhlyvist": VAZHL_NAZVA.get(r.get("importance") or "", ""),
        "zaiavy": r.get("appno", ""),
        "derzhava": r.get("respondent", ""),
        "statti": r.get("article", ""),
        "porushennia": r.get("violation", ""),
        "neporushennia": r.get("nonviolation", ""),
        "vysnovky": r.get("conclusion", ""),
        "derzhava_porushennia": derzhava_porushennia_tekst(r, sl),
        "tezaurus": rozshyfruvaty_tezaurus(r.get("kpthesaurus"), sl),
        "okrema_dumka": "так" if (r.get("separateopinion") or "").upper() == "TRUE" else "",
        "ecli": r.get("ecli", ""),
        "dodano": (r.get("createddate") or "")[:10],
        "url": f"https://hudoc.echr.coe.int/eng?i={r.get('itemid','')}",
    }


SHYRYNY = {"itemid": 13, "data": 11, "nazva": 55, "vysnovky": 70, "tezaurus": 50, "fragment": 100, "rozdil": 40, "url": 40}


def zapysaty(riadky, shliakh, arkush="HUDOC"):
    if not riadky:
        print("Нічого не знайдено."); return
    teka_dlia(shliakh)
    kolonky = list(riadky[0].keys())
    if shliakh and shliakh.endswith(".xlsx"):
        try:
            import openpyxl
            from openpyxl.styles import Font, Alignment
        except ImportError:
            shliakh = shliakh[:-5] + ".tsv"
            log("openpyxl немає — зберігаю TSV:", shliakh)
        else:
            wb = openpyxl.Workbook(); ws = wb.active; ws.title = arkush[:31]
            ws.append(kolonky)
            for c in ws[1]: c.font = Font(bold=True)
            for r in riadky: ws.append([r[k] for k in kolonky])
            for i, k in enumerate(kolonky):
                ws.column_dimensions[openpyxl.utils.get_column_letter(i + 1)].width = SHYRYNY.get(k, 14)
            if "url" in kolonky:
                ci = kolonky.index("url") + 1
                for row in ws.iter_rows(min_row=2, min_col=ci, max_col=ci):
                    for c in row:
                        if c.value: c.hyperlink = c.value; c.style = "Hyperlink"
            for row in ws.iter_rows(min_row=2):
                for c in row: c.alignment = Alignment(wrap_text=True, vertical="top")
            ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
            wb.properties.creator = "В'ячеслав Плескач"
            wb.save(shliakh); log(f"Збережено {len(riadky)} рядків: {shliakh}"); return
    out = open(shliakh, "w", encoding="utf-8", newline="") if shliakh else sys.stdout
    w = csv.DictWriter(out, kolonky, delimiter="\t", extrasaction="ignore")
    w.writeheader(); w.writerows(riadky)
    if shliakh:
        out.close(); log(f"Збережено {len(riadky)} рядків: {shliakh}")


def cmd_meta(a):
    sl = slovnyky()
    rows, opys = vybirka(a, sl, a.dzherelo)
    vsogo = getattr(a, "_vsogo", len(rows))
    pokaz = f"знайдено {vsogo}, показано {len(rows)} (--limit {a.limit})" if (
        getattr(a, "limit", None) and vsogo != len(rows)) else f"знайдено {len(rows)}"
    log(f"Джерело: {opys}; {pokaz}; запитів до HUDOC {LICHYLNYK['zapyty']}")
    if not rows and any(re.search(r"[а-яіїєґ]", t, re.I) for t in (getattr(a, "tekst", None) or [])) and not getattr(a, "_filtry", {}).get("ukr"):
        log("УВАГА: фраза українська, а шукано в рішеннях мовою " + (a.mova or "eng") + " — 0 нічого не доводить: фраза англійською або "
            "--typ pereklady (українські переклади).")
    f = getattr(a, "_filtry", {})
    if f.get("derzhava") and f.get("por"):
        z = zvedennia_porushen(rows, f, sl)
        d, st = "/".join(sorted(f["derzhava"])), "/".join(f["por"])
        lyshe = f"лише серед показаних {len(rows)}: " if vsogo != len(rows) else ""      # 0.10.6: з --limit — не вся вибірка
        log(f"Порушення ст. {st} — держава {d} (за висновками в метаданих HUDOC, резолютивні частини НЕ звірено): {lyshe}"
            f"{len(z['tak'])}" + (f"; у справах із кількома відповідачами порушення приписано іншій державі — "
                                  f"{len(z['insha'])} ({', '.join(z['insha'])}): у вибірці за участю {d} лишаються, "
                                  f"у лічбу порушень {d} не входять" if z["insha"] else "")
            + (f"; держава порушення не визначена — {len(z['nevyznacheno'])} ({', '.join(z['nevyznacheno'])}): "
               f"звірити резолютивну частину" if z["nevyznacheno"] else "") + ".")
    riadky = [riadok(r, sl) for r in rows]
    if a.kolonky:
        kk = [k.strip() for k in a.kolonky.split(",") if k.strip()]
        if riadky:
            zaivi = [k for k in kk if k not in riadky[0]]
            if zaivi:
                raise SystemExit(f"--kolonky: немає колонок {', '.join(zaivi)}; є: {', '.join(riadky[0])}")
        riadky = [{k: r[k] for k in kk} for r in riadky]
    zapysaty(riadky, a.vyvid)


def cmd_lichylnyky(a):
    sl = slovnyky()
    zqs = zapyty_hudoc(filtry(a, sl), a)
    if len(zqs) > 1:
        raise SystemExit(f"Тезаурус дав понад {TEZ_PAKET} кодів: лічильники кількох запитів не зводяться без дублів — "
                         "звузьте --tezaurus або порахуйте вибірку meta (--vyvid) за потрібною колонкою.")
    zq = zqs[0]
    d = zapyt(f"{ECHR}/app/query/refiners?query={q(zq)}&refiners={a.pole}(filter=1000)")
    for x in d:
        print(f"{x['refinementname']}\t{x['refinementcount']}")


# ---------- тексти ----------
ZAGOLOVKY = re.compile(
    r"^(?:[IVXL]+\.\s*)?(INTRODUCTION|PROCEDURE|THE FACTS|THE CIRCUMSTANCES OF THE CASE|RELEVANT .*|THE LAW|"
    r"FOR THESE REASONS.*|APPLICATION OF ARTICLE 41.*|.*OPINION OF JUDGES? .*|.*OPINION OF JUDGE.*|APPENDIX.*|ANNEX.*|"
    r"ALLEGED VIOLATION.*|SUBJECT[- ]MATTER OF THE CASE|THE COURT.S ASSESSMENT|OTHER ALLEGED VIOLATIONS.*|"
    r"REMAINING COMPLAINTS.*|OTHER COMPLAINTS.*|JOINDER OF THE APPLICATIONS|PRELIMINARY (ISSUE|REMARKS|OBJECTION).*|"
    r"COMPLAINTS?|AS TO THE LAW|THE FACTS AND PROCEEDINGS|"
    r"ВСТУП|ПРОЦЕДУРА|ФАКТИ|ОБСТАВИНИ СПРАВИ|ВІДПОВІДН.*|ПРАВО|(?:ЗА|НА|З) ЦИХ ПІДСТАВ.*|ЗАСТОСУВАННЯ СТАТТІ 41.*|"
    r".*ДУМКА СУДД.*|ДОДАТОК.*|СТВЕРДЖУВАН.*ПОРУШЕННЯ.*|ПРЕДМЕТ СПРАВИ|ОЦІНКА СУДУ|ОБ.ЄДНАННЯ ЗАЯВ|ІНШІ СТВЕРДЖУВАН.*|"
    r"СКАРГИ|ІНШІ СКАРГИ.*)$", re.I)
DUMKA = re.compile(r"(?i)OPINION OF JUDGE|ДУМКА СУДД|DECLARATION OF JUDGE|ЗАЯВА СУДД")
DODATOK = re.compile(r"(?i)^(APPENDIX|ANNEX|ДОДАТОК)")
RYMSKI = r"(?:i|ii|iii|iv|v|vi|vii|viii|ix|x|xi|xii)"
POCHATOK = re.compile(r"(?i)(delivers the following (judgment|decision|advisory opinion)|decides as follows|"
                      r"gives the following (judgment|decision)|delivers the following opinion|"
                      r"постановляє (таке|наступне) рішення|ухвалює (таке|наступне)|вирішує (таке|наступне)|"
                      r"ухвалив (таке|наступне)|постановляє таку ухвалу|постановив таке рішення|виносить таке рішення)")
# пункт, що вводить цитату чи перелік, закінчується службовим словом — це не підзаголовок
VSTUP = re.compile(r"(?i)\b(as|are|is|was|were|be|that|follows|provides?|reads?|states?|stated|include[sd]?|including|"
                   r"namely|of|the|to|and|or|by|in|on|for|with|under|which|where|whether|from|такі|таке|такий|що|як|"
                   r"передбачає|передбачено|зазначено|визначає|наступне|наступним|таким|чином|так|має|є)\s*$")


class _Rozbir(html.parser.HTMLParser):
    BLOKY = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "div"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.abz, self.buf, self.v_tr, self.komirky, self.komirka = [], [], False, [], None
        self.styl = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"): self.styl += 1
        if tag == "tr": self.v_tr, self.komirky = True, []
        elif tag in ("td", "th") and self.v_tr: self.komirka = []
        elif tag == "br": self._dodaty(" ")

    def handle_endtag(self, tag):
        if tag in ("style", "script"): self.styl -= 1
        if tag in ("td", "th") and self.v_tr and self.komirka is not None:
            self.komirky.append(re.sub(r"\s+", " ", "".join(self.komirka)).strip()); self.komirka = None
        elif tag == "tr" and self.v_tr:
            self.v_tr = False
            k = [c for c in self.komirky if c]
            if k: self.abz.append(("tablytsia", " | ".join(k)))
        elif tag in self.BLOKY and not self.v_tr:
            self._skynuty()

    def _skynuty(self):
        t = re.sub(r"\s+", " ", "".join(self.buf)).strip(); self.buf = []
        if t: self.abz.append(("abz", t))

    def close(self):
        super().close(); self._skynuty()

    def _dodaty(self, d):
        if self.styl: return
        if self.v_tr and self.komirka is not None: self.komirka.append(d)
        elif not self.v_tr: self.buf.append(d)

    def handle_data(self, d): self._dodaty(d)


def rozibraty(html_tekst):
    """Абзаци -> пункти: {"n", "rozdil", "chastyna" (osnovna|dumka|dodatok), "tekst"} і за потреби
    "pozn" (позначки розбору: виправлений, відокремлений, продубльований номер, пропуск перед пунктом),
    "n_dzherelo" (номер, як він стоїть у джерелі), "dumka_n" і "dumka" (порядковий номер і заголовок окремої думки).
    Номер пункту Суду приймається, лише якщо продовжує нумерацію (інакше це нумерація цитованого закону);
    в окремих думках нумерація починається заново. З 0.7.0 (№ 18, 36): повтор номера — два окремі записи-кандидати
    з позначкою, а не злиття; виправлення номера — з позначкою; номер, злитий з кінцем попереднього пункту
    («…).151. Фраза…»), відокремлюється з позначкою."""
    p = _Rozbir(); p.feed(html_tekst); p.close()
    punkty, shliakh, potochnyi = [], [(0, "Шапка")], None
    chastyna, ostannii, osn_bulo = "osnovna", 0, False
    dumka_n, dumka_nazva = 0, ""
    # основний текст починається після формули «Delivers the following judgment…»; до неї — шапка і зміст
    pochatok = next((i for i, (v, t) in enumerate(p.abz) if v == "abz" and POCHATOK.search(t)), -1)

    def nazva():
        return " > ".join(t for _, t in shliakh)

    def zagolovok(riven, t):
        nonlocal shliakh
        shliakh = [x for x in shliakh if x[0] < riven] + [(riven, t)]

    def zapys(n, tekst_, pozn=None, n_dzh=None):
        z = {"n": n, "rozdil": nazva(), "chastyna": chastyna, "tekst": tekst_}
        if chastyna == "dumka":
            z["dumka_n"], z["dumka"] = dumka_n, dumka_nazva
        if pozn:
            z["pozn"] = list(pozn)
        if n_dzh:
            z["n_dzherelo"] = n_dzh
        return z

    def nastupnyi_nomer(i_abz):
        """Номер найближчого наступного пункту, що продовжує нумерацію (або None)."""
        for v2, t2 in p.abz[i_abz + 1:i_abz + 12]:
            m2 = re.match(r"^(\d{1,4})\.\s", t2)
            if v2 == "abz" and m2 and ostannii < int(m2.group(1)) <= ostannii + 4:
                return int(m2.group(1))
        return None

    for i_abz, (vyd, t) in enumerate(p.abz):
        if i_abz <= pochatok:
            punkty.append({"n": None, "rozdil": "Шапка", "chastyna": "osnovna", "tekst": t}); continue
        m = re.match(r"^(\d{1,4})\.\s+(.+)", t, re.S)
        n_dzh = None
        if vyd == "abz" and ostannii and chastyna != "dumka":
            # номер пункту, зіпсований у джерелі: «216199.» (злитий з іншою нумерацією), «421.», «3O.», «l.»
            m_z = re.match(r"^(\d[\dOol]{0,6}|[Ool]\d{1,6})\.\s+(.+)", t, re.S)   # без «I.», «II.» — це римські цифри
            ochik = str(ostannii + 1)
            if m_z and not (m and ostannii < int(m.group(1)) <= ostannii + 3):
                tok = m_z.group(1)
                vypr = tok.translate(str.maketrans("Ool", "001"))
                if (vypr == ochik and tok != vypr) or (
                        tok.isdigit() and tok != ochik and len(tok) <= len(ochik) + 3 and len(m_z.group(2)) > 80
                        and (tok.startswith(ochik) or tok.endswith(ochik))):
                    t = ochik + ". " + m_z.group(2)
                    n_dzh = tok
                    m = re.match(r"^(\d{1,4})\.\s+(.+)", t, re.S)
        bez_kintsia = len(t) < 200 and not re.search(r"[.;:,”\"»)…—–-]$", t)
        # рядок переліку («(a) that …; and», «(i) to …») — частина пункту, а не заголовок
        perelik = bool((len(t) > 70 and re.match(rf"^(\([a-z]\)|\({RYMSKI}\))\s+[a-zа-яіїєґ]", t))
                       or re.search(r"(?:[;,]\s*|\s)\[?(and|or|та|і|й|або|чи)\]?$", t))
        if vyd == "abz" and not m and len(t) < 200 and ZAGOLOVKY.match(t):
            if DUMKA.search(t) and osn_bulo:      # зміст на початку документа не перемикає на думки
                chastyna, ostannii = "dumka", 0
                dumka_n, dumka_nazva = dumka_n + 1, t
            elif DODATOK.match(t) and osn_bulo:
                chastyna = "dodatok"
            zagolovok(0, t); potochnyi = None; continue
        if (vyd == "abz" and m and bez_kintsia and len(t) < 100 and not VSTUP.search(t)
                and not (ostannii and int(m.group(1)) == ostannii + 1 and nastupnyi_nomer(i_abz) != ostannii + 1)):
            zagolovok(2, t); potochnyi = None; continue   # «1. The first applicant» — підзаголовок, не пункт
            # (короткий «65. On the merits, the Supreme Court noted» з наступним номером 66 — це пункт)
        if (vyd == "abz" and not m and bez_kintsia and re.match(r"^[A-ZА-ЯІЇЄҐ]", t)
                and t.upper() == t and re.search(r"[A-ZА-ЯІЇЄҐ]{4}", t)):
            zagolovok(0, t); potochnyi = None; continue
        if vyd == "abz" and not m and bez_kintsia and not perelik and re.match(rf"^([A-H]\.|\([a-z]\)|\({RYMSKI}\)|\d\.)\s", t):
            riven = (1 if re.match(r"^[A-H]\.", t) else 2 if re.match(r"^\d\.", t) else
                     4 if re.match(rf"^\({RYMSKI}\)", t) else 3)
            zagolovok(riven, t); potochnyi = None; continue
        if vyd == "abz" and m:
            n = int(m.group(1))
            if ostannii < n <= ostannii + 3:  # продовження нумерації Суду (допускаємо пропуск до 2)
                pozn = [f"номер у джерелі «{n_dzh}.» прочитано як {n}"] if n_dzh else []
                if n > ostannii + 1:
                    k, vidokr = ostannii + 1, False
                    if (n == ostannii + 2 and potochnyi is not None and potochnyi["n"] == ostannii
                            and potochnyi["chastyna"] == chastyna):
                        # «…посиланнями).151. Фраза…» — номер злився з кінцем попереднього пункту
                        zb = list(re.finditer(rf"(?<=[.)»”\]\"])\s*{k}\.\s+(?=\S)", potochnyi["tekst"]))
                        if len(zb) == 1:
                            dali = potochnyi["tekst"][zb[0].end():]
                            potochnyi["tekst"] = potochnyi["tekst"][:zb[0].start()].rstrip()
                            potochnyi.setdefault("pozn", []).append(
                                f"кінець відокремлено: у джерелі номер «{k}.» стоїть усередині цього пункту")
                            novyi = zapys(k, dali, [f"номер відокремлено: у джерелі «{k}.» злитий з кінцем § {ostannii} "
                                                    "без розриву абзацу — межі звірити з оригіналом"])
                            novyi["rozdil"] = potochnyi["rozdil"]
                            punkty.append(novyi)
                            vidokr = True
                    if not vidokr:
                        pozn.append("перед цим пунктом у джерелі немає № " + ", ".join(map(str, range(ostannii + 1, n))))
                ostannii = n
                osn_bulo = osn_bulo or chastyna == "osnovna"
                potochnyi = zapys(n, m.group(2), pozn, n_dzh)
                punkty.append(potochnyi); continue
            if n == ostannii and potochnyi is not None and potochnyi["n"] == n and potochnyi["chastyna"] == chastyna:
                # повтор номера: два кандидати, а не злиття (цитата з тим самим номером чи помилка джерела)
                dp = (f"дубль номера: у джерелі кілька абзаців № {n} — кожен лише кандидат, межі й автора "
                      "звірити з оригіналом")
                if dp not in potochnyi.get("pozn", []):
                    potochnyi.setdefault("pozn", []).append(dp)
                potochnyi = zapys(n, m.group(2), [dp])
                punkty.append(potochnyi); continue
        if potochnyi is not None and potochnyi["rozdil"] == nazva():
            potochnyi["tekst"] += "\n" + t          # продовження пункту (цитата закону, перелік, таблиця)
        else:
            punkty.append(zapys(None, t))
    return punkty


def punkty_dlia_tsytaty(p, nn, chastyna="osnovna", dumka_n=None):
    """Тексти пунктів nn для цитати (збирач карток, порівняння мов): {n: текст} і перелік проблем. Пункт із дублем
    номера не береться; виправлений чи відокремлений номер береться з проблемою «перевірити межі» (№ 18)."""
    z, problemy = {}, []
    zap = [y for y in p if y["n"] in nn and y["chastyna"] == chastyna
           and (dumka_n is None or y.get("dumka_n") == dumka_n)]
    for n in nn:
        yy = [y for y in zap if y["n"] == n]
        if not yy:
            problemy.append(f"§ {n}: у тексті немає")
            continue
        if len(yy) > 1:
            problemy.append(f"§ {n}: дубль номера в джерелі — межі пункту не визначено, пункт не взято")
            continue
        if yy[0].get("pozn"):
            problemy.append(f"§ {n}: {'; '.join(yy[0]['pozn'])} — перевірити межі")
        z[n] = yy[0]["tekst"]
    return z, problemy


def anomalii(p, chastyna="osnovna"):
    """Позначки розбору: дублі, виправлені, відокремлені номери, пропуски (за частиною тексту)."""
    zap = [y for y in p if y["n"] and y["chastyna"] == chastyna]
    lich = {}
    for y in zap:
        lich[(y.get("dumka_n", 0), y["n"])] = lich.get((y.get("dumka_n", 0), y["n"]), 0) + 1
    return {"dubli": sorted({n for (d, n), k in lich.items() if k > 1}),
            "vypravleni": {y["n"]: y["n_dzherelo"] for y in zap if y.get("n_dzherelo")},
            "vidokremleni": [y["n"] for y in zap if any(x.startswith("номер відокремлено") for x in y.get("pozn", []))],
            "propusk_pered": [y["n"] for y in zap if any(x.startswith("перед цим пунктом") for x in y.get("pozn", []))]}


ROZBIR_VERSIA = 7  # змінюється, коли змінюється rozibraty(): кеш перерозбирається


def tekst(itemid, baza="ECHR"):
    d = os.path.join(KESH, "teksty"); os.makedirs(d, exist_ok=True)
    fj = os.path.join(d, f"{itemid}.json"); fh = os.path.join(d, f"{itemid}.html.gz")
    # порожній, обрізаний чи не того типу файл кешу (обрив запису, втрата живлення) — як відсутній (0.10.6)
    try:
        with open(fj, encoding="utf-8") as f:
            dani = json.load(f)
        if isinstance(dani, dict) and dani.get("v") == ROZBIR_VERSIA and isinstance(dani.get("punkty"), list) and dani["punkty"]:
            return dani["punkty"]
    except (FileNotFoundError, ValueError):
        pass
    h = ""
    try:
        with gzip.open(fh, "rt", encoding="utf-8") as f:
            h = f.read()
    except FileNotFoundError:
        pass
    except (OSError, EOFError, ValueError, zlib.error):
        log(f"Файл кешу {itemid}.html.gz пошкоджено — беру текст із HUDOC знову.")
    if not h.strip():   # порожній кеш (розбір чи HTML) перевіряється заново, а не повертається мовчки (№ 21)
        h = zapyt(f"{ECHR}/app/conversion/docx/html/body?library={baza}&id={itemid}", tekst=True) or ""
        if h.strip():
            def pysaty_h(tmp):
                with gzip.open(tmp, "wt", encoding="utf-8") as fo:
                    fo.write(h)
            atomarno(fh, pysaty_h)
    punkty = rozibraty(h) if h.strip() else []
    if not punkty:
        log(f"УВАГА: HUDOC не віддає текст {itemid} (порожня відповідь конвертера чи порожній розбір) — перевірити "
            f"вручну: https://hudoc.echr.coe.int/eng?i={itemid}")
        return punkty   # порожній розбір не кешується: наступний виклик перевірить HUDOC знову

    def pysaty_j(tmp):
        with open(tmp, "w", encoding="utf-8") as fo:
            json.dump({"v": ROZBIR_VERSIA, "punkty": punkty}, fo, ensure_ascii=False)
    atomarno(fj, pysaty_j)
    return punkty


def itemids_z(a):
    ids = list(getattr(a, "itemid", None) or [])
    if getattr(a, "z_file", None):
        with open(a.z_file, encoding="utf-8") as f:
            ids += [r["itemid"] for r in csv.DictReader(f, delimiter="\t") if r.get("itemid")]
    return list(dict.fromkeys(ids))


def cmd_texts(a):
    ids = itemids_z(a)
    for i, x in enumerate(ids, 1):
        p = tekst(x)
        if i % 25 == 0 or i == len(ids):
            log(f"{i}/{len(ids)} {x}: {sum(1 for y in p if y['n'])} пунктів")
    log(f"Тексти в кеші: {os.path.join(KESH, 'teksty')}; запитів {LICHYLNYK['zapyty']}")


def diapazon(s):
    rez = set()
    for ch in s.split(","):
        if "-" in ch:
            x, y = ch.split("-"); rez |= set(range(int(x), int(y) + 1))
        else:
            rez.add(int(ch))
    return rez


def struktura_dok(p):
    osn = [y["n"] for y in p if y["n"] and y["chastyna"] == "osnovna"]
    propusky = [n for n in range(1, (max(osn) if osn else 0) + 1) if n not in set(osn)]
    rozdily = []
    for y in p:
        r = y["rozdil"].split(" > ")[0]
        if not rozdily or rozdily[-1][0] != r:
            rozdily.append([r, y["n"]])
    return osn, propusky, rozdily


def cmd_struktura(a):
    for x in a.itemid:
        p = tekst(x)
        osn, prop, rozdily = struktura_dok(p)
        dumky = sorted({y["rozdil"].split(" > ")[0] for y in p if y["chastyna"] == "dumka"})
        an = anomalii(p)
        print(f"# {x}: пунктів основного тексту {len(set(osn))} різних номерів (записів {len(osn)}; "
              f"1–{max(osn) if osn else 0}); пропущені номери: {prop or 'немає'}; окремих думок: {len(dumky)}")
        print(f"  дублі номерів (кандидати, межі звірити): {an['dubli'] or 'немає'}; виправлені номери: "
              f"{', '.join(f'§ {n} (у джерелі «{d}»)' for n, d in an['vypravleni'].items()) or 'немає'}; "
              f"відокремлені від попереднього пункту: {an['vidokremleni'] or 'немає'}")
        for r, n in rozdily:
            print(f"  {r[:90]}  (з § {n})" if n else f"  {r[:90]}")


# ---------- позначки нумерації перекладів Мін'юсту (з 0.8.0, № 216 реєстру пропозицій) ----------
POZN_POLIA = ["itemid", "createddate", "rozbir", "punktiv", "maks_n", "dubli", "vypravleni", "vidokremleni", "propusky",
              "bez_nomeriv", "pomylka", "pereviryno", "pozn"]
POZN_TSV = "pereklady_poznachky.tsv"
# Версія правил позначок (поле pozn). 2 — з 0.10.1: порожній текст — помилка (з 0.8.1). Рядки попереднього випуску без
# pozn = 2 з bez_nomeriv = 1 і без жодного пункту могли бути порожнім текстом (001-221420), тож перечитуються один раз.
POZN_VERSIA = "2"


def staryi_bez_nomeriv(st):
    """Рядок попереднього випуску за правилами до 0.8.1 без жодного пункту — можливо, порожній текст, а не «без номерів»."""
    return st.get("pozn") != POZN_VERSIA and str(st.get("bez_nomeriv")) == "1" and str(st.get("punktiv") or "0") == "0"


def poznachky_dokumenta(p):
    """Позначки нумерації основного тексту: дублі, виправлені номери («6«6199»»), відокремлені від попереднього пункту,
    пропущені номери; bez_nomeriv — текст без номерів пунктів (punkt такого пункту не знайде)."""
    osn, prop, _ = struktura_dok(p)
    an = anomalii(p)
    return {"punktiv": len(set(osn)), "maks_n": max(osn) if osn else 0,
            "dubli": ",".join(map(str, an["dubli"])),
            "vypravleni": ",".join(f"{n}«{d}»" for n, d in sorted(an["vypravleni"].items())),
            "vidokremleni": ",".join(map(str, an["vidokremleni"])),
            "propusky": ",".join(map(str, prop)), "bez_nomeriv": int(not osn)}


def opys_poznachok(r):
    """Людський опис рядка таблиці позначок (None — документа в таблиці немає; False — таблиці чи індексу немає)."""
    if r is False:
        return "не перевірено: у локальному індексі немає таблиці позначок (індекс до hudoc.py 0.8.0 — indeks --onovyty)"
    if r is None:
        return "не перевірено: документа немає в таблиці позначок індексу (новий переклад?) — перевірити struktura"
    if r.get("pomylka"):
        return f"не перевірено ({r['pomylka']})"
    if int(r.get("bez_nomeriv") or 0):
        return "текст без номерів пунктів — punkt пункту не знайде, шукати фразою (grep) і звіряти з оригіналом"
    ch = []
    if r.get("dubli"):
        ch.append("дублі номерів §§ " + r["dubli"].replace(",", ", ") + " (межі пунктів не визначено)")
    if r.get("vidokremleni"):
        ch.append("номер відокремлено від попереднього пункту: §§ " + r["vidokremleni"].replace(",", ", "))
    if r.get("vypravleni"):
        ch.append("виправлені номери: " + ", ".join(
            re.sub(r"^(\d+)«(.*)»$", r"§ \1 (у джерелі «\2»)", x) for x in r["vypravleni"].split(",")))
    if r.get("propusky"):
        pp = r["propusky"].split(",")
        ch.append("пропущені номери: §§ " + ", ".join(pp[:15]) + (f" … (усього {len(pp)})" if len(pp) > 15 else ""))
    return "; ".join(ch) if ch else f"без позначок ({r.get('punktiv')} пунктів)"


def poznachky_perekladu(itemid, db=None):
    """Рядок таблиці позначок локального індексу; None — документа в таблиці немає; False — немає індексу чи таблиці
    (індекс зібрано до hudoc.py 0.8.0)."""
    db = db or indeks_db()
    if not db:
        return False
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True); con.row_factory = sqlite3.Row
        r = con.execute("SELECT * FROM pozn_perekladiv WHERE itemid=?", (itemid,)).fetchone()
        con.close()
    except sqlite3.Error:
        return False
    return dict(r) if r else None


def _data_tablytsi_poznachok(db=None):
    db = db or indeks_db()
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        r = con.execute("SELECT MAX(pereviryno) FROM pozn_perekladiv").fetchone()[0]
        con.close()
        return r
    except (sqlite3.Error, TypeError):
        return None


def zibraty_poznachky(db, teka, poperedni=None, biudzhet_s=None):
    """Після збирання індексу: розбір усіх повних перекладів Мін'юсту / Офісу Уповноваженого (за назвою, як pereklad)
    і таблиця позначок нумерації — у hudoc.sqlite (pozn_perekladiv) і в TSV релізу. Рядки попереднього випуску
    (poperedni — TSV) з тією самою версією розбору й датою документа беруться без запиту; документи з помилкою
    перечитуються, а з 0.10.1 — один раз і рядки «без номерів» без жодного пункту, записані до правила 0.8.1
    (staryi_bez_nomeriv: порожній текст тоді записувався як «без номерів» — 001-221420, № 216 реєстру пропозицій). biudzhet_s — межа часу: що не встигли — «не перевірено (межа часу)». Повертає звіт."""
    t0 = time.time(); z0 = LICHYLNYK["zapyty"]
    con = sqlite3.connect(db); con.row_factory = sqlite3.Row
    pereklady = [dict(r) for r in con.execute("SELECT itemid, docname, createddate FROM echr WHERE languageisocode='UKR'")
                 if klasyfikuvaty_pereklad(dict(r))["status"] == MINIUST]
    stari = {}
    if poperedni and os.path.exists(poperedni):
        with open(poperedni, encoding="utf-8") as f:
            stari = {r["itemid"]: r for r in csv.DictReader(f, delimiter="\t")}
    sohodni = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    rows, novi, z_pop, pomylky, mezha, pidriad, povtorno = [], 0, 0, 0, 0, 0, 0
    for i, r in enumerate(sorted(pereklady, key=lambda x: x["itemid"]), 1):
        st = stari.get(r["itemid"])
        if st and st.get("rozbir") == str(ROZBIR_VERSIA) and st.get("createddate") == (r.get("createddate") or "") \
                and not st.get("pomylka") and not staryi_bez_nomeriv(st):
            rows.append(dict({k: st.get(k, "") for k in POZN_POLIA}, pozn=POZN_VERSIA)); z_pop += 1
            continue
        if st and not st.get("pomylka") and staryi_bez_nomeriv(st):
            povtorno += 1
        rr = {"itemid": r["itemid"], "createddate": r.get("createddate") or "", "rozbir": str(ROZBIR_VERSIA),
              "pereviryno": sohodni, "pozn": POZN_VERSIA}
        if biudzhet_s is not None and time.time() - t0 > biudzhet_s:
            rr.update(pomylka="межа часу збирання — перевірити наступного тижня"); mezha += 1
        elif pidriad >= 20:
            rr.update(pomylka="HUDOC не відповідав на 20 запитів поспіль — перевірити наступного тижня"); mezha += 1
        else:
            try:
                p = tekst(r["itemid"])
                if p:
                    rr.update(poznachky_dokumenta(p))
                    novi += 1
                else:   # порожній текст — помилка, а не «без номерів» (з 0.8.1: 001-221420 у випуску 20.12.2026)
                    rr.update(pomylka="HUDOC віддав порожній текст (порожня відповідь конвертера чи розбір)")
                    pomylky += 1
                pidriad = 0
            except SystemExit as e:
                rr.update(pomylka=str(e)[:200]); pomylky += 1; pidriad += 1
        rows.append({k: rr.get(k, "") for k in POZN_POLIA})
        if i % 100 == 0:
            log(f"  позначки перекладів: {i}/{len(pereklady)} (нових {novi}, з попереднього випуску {z_pop})")
    con.execute("DROP TABLE IF EXISTS pozn_perekladiv")
    con.execute("CREATE TABLE pozn_perekladiv (%s, PRIMARY KEY(itemid))" % ", ".join(f"{p} TEXT" for p in POZN_POLIA))
    con.executemany(f"INSERT INTO pozn_perekladiv VALUES ({','.join('?' * len(POZN_POLIA))})",
                    [[str(x.get(p, "")) for p in POZN_POLIA] for x in rows])
    con.commit(); con.close()
    with open(os.path.join(teka, POZN_TSV), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=POZN_POLIA, delimiter="\t", lineterminator="\n")
        w.writeheader(); w.writerows(rows)
    z_pozn = sum(1 for x in rows if not x.get("pomylka") and opys_poznachok(x).split(" (")[0] != "без позначок")
    zvit = {"perekladiv": len(pereklady), "pereviryno": novi, "z_poperednoho": z_pop, "povtorno_bez_nomeriv": povtorno,
            "pomylok": pomylky,
            "mezha_chasu": mezha, "z_poznachkamy": z_pozn, "rozbir": ROZBIR_VERSIA,
            "zapytiv": LICHYLNYK["zapyty"] - z0, "sekund": round(time.time() - t0)}
    log(f"Позначки перекладів Мін'юсту: {json.dumps(zvit, ensure_ascii=False)}")
    return zvit


# ---------- предмет справи і підстави неприйнятності ----------
PREDMET_ROZDIL = re.compile(r"(?i)SUBJECT[- ]MATTER|INTRODUCTION|ВСТУП|ПРЕДМЕТ СПРАВИ")
PREDMET_FRAZA = re.compile(r"(?i)^(the (present )?(case|application|applications) (concerns?|relates?)|the applicants? (complained|alleged)|"
                           r"справа стосується|заява стосується|заяви стосуються|заявник(и)? скаржил)")
PIDSUMOK = re.compile(r"(?i)[^.]*?(\b(must|should|is to|are to) be (rejected|declared inadmissible)|inadmissible and must be rejected|"
                      r"(strike|struck)[^.]{0,40}out of (its|the) list|має бути відхилен|мають бути відхилен|"
                      r"слід відхилити|визнати неприйнятн|вилучити (заяву|заяви)? ?з реєстру)[^.]*\.")
PIDSTAVY = [
    (r"manifestly ill-founded|явно необґрунтован", "явно необґрунтована (ст. 35 § 3 (a))"),
    (r"ratione materiae", "несумісна ratione materiae (ст. 35 § 3 (a))"),
    (r"ratione personae", "несумісна ratione personae (ст. 35 § 3 (a))"),
    (r"ratione temporis", "несумісна ratione temporis (ст. 35 § 3 (a))"),
    (r"ratione loci", "несумісна ratione loci (ст. 35 § 3 (a))"),
    (r"non-exhaustion|exhaust|невичерпан", "невичерпання засобів захисту (ст. 35 § 1)"),
    (r"six-month|four-month|time-limit|out of time|lodged too late|шестимісячн|чотиримісячн|строк", "пропуск строку (ст. 35 § 1)"),
    (r"abuse of the right|зловживання", "зловживання правом на заяву (ст. 35 § 3 (a))"),
    (r"significant disadvantage|істотної шкоди|значної шкоди", "відсутність істотної шкоди (ст. 35 § 3 (b))"),
    (r"substantially the same|по суті ідентичн", "по суті та сама заява (ст. 35 § 2 (b))"),
    (r"victim|жертв", "статус жертви (ст. 34)"),
    (r"strike[^.]{0,40}out|struck out|Article 37|вилуч", "вилучення з реєстру (ст. 37)"),
]


def kliuchovi(p):
    """Рядок ключових слів зі шапки (у рішеннях з 2015 р.: «Art 10 • Freedom to receive information • …»)."""
    for y in p:
        if y["rozdil"] == "Шапка" and " • " in y["tekst"]:
            return re.sub(r"\s+", " ", y["tekst"])[:600]
    return ""


def predmet_tekst(p):
    """Предмет справи: розділ «Subject matter / Introduction», розділ «Complaints» (старі ухвали),
    речення «The case concerns… / The applicant complained…», перший пункт розділу «право»."""
    tilo = [y for y in p if y["chastyna"] == "osnovna" and y["rozdil"] != "Шапка"
            and not re.match(r"(?i)(for these reasons|за цих підстав|на цих підставах)", y["rozdil"])]
    for rx in (PREDMET_ROZDIL, re.compile(r"(?i)^(COMPLAINTS?|СКАРГИ?)\b")):
        for y in tilo:
            if rx.search(y["rozdil"].split(" > ")[0]) and len(y["tekst"]) > 40:
                return y["n"], y["tekst"]
    for y in tilo:
        if PREDMET_FRAZA.search(y["tekst"]):
            return y["n"], y["tekst"]
    for y in tilo:
        if re.search(r"(?i)\bLAW\b|ПРАВО|ALLEGED VIOLATION|СТВЕРДЖУВАН", y["rozdil"]) and len(y["tekst"]) > 40:
            return y["n"], y["tekst"]
    return (tilo[0]["n"], tilo[0]["tekst"]) if tilo else (None, "")


def pidstavy(p):
    """Підстави неприйнятності / вилучення з реєстру з підсумкових речень ухвали."""
    rechennia = []
    for y in p:
        if y["chastyna"] != "osnovna":
            continue
        for m in PIDSUMOK.finditer(y["tekst"].replace("\n", " ")):
            if re.search(r"(?i)objection|preliminary|заперечення", m.group(0)):
                continue  # «заперечення Уряду відхилено» — не підстава неприйнятності
            rechennia.append((y["n"], m.group(0).strip()))
    mitky = []
    for _, t in rechennia:
        for rx, nazva in PIDSTAVY:
            if re.search(rx, t, re.I) and nazva not in mitky:
                mitky.append(nazva)
    if rechennia and not mitky:
        mitky = ["підставу словами не названо — див. речення"]
    tekst_ = " | ".join(f"§ {n}: {t[:300]}" if n else t[:300] for n, t in rechennia[:6])
    return "; ".join(mitky), tekst_


def cmd_predmet(a):
    sl = slovnyky()
    ids = itemids_z(a)
    if not ids:
        raise SystemExit("Немає документів: itemid або --z-file реєстр.tsv")
    rez = []
    for i, x in enumerate(ids, 1):
        m = metadani_dok(x) or {"itemid": x}
        p = tekst(x)
        n, t = predmet_tekst(p)
        uhvala = (m.get("doctype") or "").startswith(("HEDEC", "HFDEC", "HDEC")) or "inadmissible" in (m.get("conclusion") or "").lower()
        pd, pdt = pidstavy(p) if uhvala else ("", "")
        rez.append({"itemid": x, "data": (m.get("kpdate") or "")[:10], "nazva": m.get("docname", ""),
                    "typ": m.get("doctype", ""), "sklad": sklad_lyudskyi(m), "kliuchovi": kliuchovi(p),
                    "predmet_punkt": n or "", "predmet": t.replace("\n", " ")[: a.dovzhyna],
                    "vysnovky": m.get("conclusion", ""), "pidstavy": pd, "pidstavy_tekst": pdt,
                    "url": f"https://hudoc.echr.coe.int/eng?i={x}"})
        if i % 10 == 0:
            log(f"  {i}/{len(ids)}")
    log(f"Документів {len(rez)}; запитів до HUDOC {LICHYLNYK['zapyty']}")
    zapysaty(rez, a.vyvid, "Предмет")


# ---------- переклади ----------
REZUME_RX = re.compile(r"(?i)\b(?:legal\s+)?summary\b|résumé|резюме|короткий\s+виклад|стислий\s+виклад")
VYTIAH_RX = re.compile(r"(?i)\bextracts?\b|\bвитяг")
MINIUST = "переклад Мін'юсту / Офісу Уповноваженого"


def klasyfikuvaty_pereklad(r):
    """Вид документа за назвою HUDOC — окремо видавець, вид, повнота і підтвердження (№ 17, з 0.7.0).
    «повний переклад» — лише за явною формою назви «[Ukrainian Translation]» (без слів «summary», «Резюме», «extracts»;
    далі — нічого або «by …»); резюме — англійською чи українською; решта (немає дужок, інша мова в дужках,
    нестандартний заголовок) — «невизначено». Видавець сам вид не визначає. Це підказка за назвою, а не перевірка:
    титул, обсяг і потрібний пункт звіряють перед цитуванням."""
    nm = r.get("docname", "") or ""
    duzhky = list(re.finditer(r"\[\s*([^\[\]]*?)\s*\]", nm))
    perekl = next((x for x in reversed(duzhky) if re.search(r"(?i)translation|переклад", x.group(1))), None)
    khvist = re.sub(r"\s+", " ", nm[perekl.end():]).strip(" -") if perekl else ""
    rezume = bool(REZUME_RX.search(nm))
    ukr = bool(perekl and re.fullmatch(r"(?i)ukrainian\s*translation", perekl.group(1)))
    vydavets = re.sub(r"(?i)^(?:legal\s+)?summary\s+|^(?:резюме|короткий\s+виклад)\s+", "", khvist)
    vydavets = re.sub(r"(?i)^by\s+(?:the\s+)?", "", vydavets).strip()
    vydavets = re.sub(r"(?<=[A-Za-z])\d+$", "", vydavets).strip()
    if rezume:
        vyd = "резюме"
    elif ukr and not VYTIAH_RX.search(nm) and (not khvist or re.match(r"(?i)by\s", khvist)):
        vyd = "повний переклад"
    else:
        vyd = "невизначено"
    derzh = bool(re.search(r"Ministry of Justice of Ukraine|Agent before the European Court", vydavets))
    status = (MINIUST if vyd == "повний переклад" and derzh else "інший переклад" if vyd == "повний переклад"
              else "резюме" if vyd == "резюме" else "невизначено — за назвою вид документа не встановлено")
    return {"itemid": r["itemid"], "data": (r.get("kpdate") or "")[:10], "typ": r.get("doctype", "") or "",
            "ecli": r.get("ecli", "") or "", "vyd": vyd, "perekladach": vydavets or "не зазначено", "status": status,
            "povnota": "лише за назвою HUDOC: обсяг і потрібний пункт не перевірено" if vyd == "повний переклад" else "—",
            "nazva": nm, "url": f"https://hudoc.echr.coe.int/ukr?i={r['itemid']}"}


PARY_TYPIV = {"HEJUD": "HJUDUKR", "HFJUD": "HJUDUKR", "HEDEC": "HDECUKR", "HFDEC": "HDECUKR",
              "ADVPRO16OPENG": "ADVPRO16OPUKR", "ADVPRO16OPFRE": "ADVPRO16OPUKR"}
PORIADOK_STATUSIV = {MINIUST: 0, "інший переклад": 1, "резюме": 2}


def vybraty_pereklad(m, pp):
    """Переклад того самого акта для оригіналу m (№ 16): за ECLI, а без нього — за датою і стадією (рішення / ухвала);
    з кількох перекладів одного статусу чи за браку ознак вибору немає. → (переклад | None, пояснення, кандидати акта)."""
    pp = [x for x in pp if x["itemid"] != m.get("itemid")]
    ecli = (m.get("ecli") or "").upper()
    data = (m.get("kpdate") or "")[:10]
    typ = PARY_TYPIV.get(m.get("doctype") or "")
    if ecli:
        akt = [x for x in pp if (x.get("ecli") or "").upper() == ecli
               or (not x.get("ecli") and data and typ and x["data"] == data and x.get("typ") == typ)]
        akt = [x for x in akt if (not data or x["data"] == data) and (not typ or not x.get("typ") or x["typ"] == typ)]
    elif data and typ:
        akt = [x for x in pp if x["data"] == data and x.get("typ") == typ]
    else:
        return None, ("недостатньо ознак акта (немає ECLI, дати чи виду документа) — автоматичний вибір перекладу "
                      "зупинено"), []
    povni = [x for x in akt if x["vyd"] == "повний переклад"]
    if not povni:
        nev = [x["itemid"] for x in akt if x["vyd"] == "невизначено"]
        return None, ("повного перекладу цього акта (той самий ECLI або дата й вид) немає"
                      + (f"; є документи невизначеного виду {', '.join(nev)} — перевірити вручну" if nev else "")), akt
    for st in (MINIUST, "інший переклад"):
        k = [x for x in povni if x["status"] == st]
        if len(k) == 1:
            return k[0], "", akt
        if len(k) > 1:
            return None, (f"кілька документів зі статусом «{st}» того самого акта ({', '.join(x['itemid'] for x in k)}) — "
                          "автоматичну пару не створено; оберіть переклад вручну (pereklad, struktura)"), akt
    return None, "повного перекладу не обрано", akt


def nazva_ukr(itemid):
    """Українська назва справи з тексту перекладу. Основа — заголовок «СПРАВА «…»» у шапці; його звичайне написання
    береться з тексту («У справі «…»»), бо на початку перекладу можуть цитуватися інші справи (ключові слова, анотація)."""
    p = tekst(itemid)
    sh = [y["tekst"] for y in p if y["rozdil"] == "Шапка"]
    zaholovok = ""
    for i, x in enumerate(sh):
        if x.upper().startswith("СПРАВА «"):
            z, j = x, i + 1
            while "ПРОТИ" not in z.upper() and j < len(sh):
                z += " " + sh[j]; j += 1
            zaholovok = re.sub(r"\s*\(CASE OF.*$", "", z[len("СПРАВА "):]).strip().strip("«» ")
            break
    vsi = " ".join(y["tekst"] for y in p)
    if zaholovok:
        for m in re.finditer(r"«([^«»]{3,200}?)»", vsi):
            if m.group(1).upper() == zaholovok.upper() and m.group(1) != m.group(1).upper():
                return m.group(1)
        sl = zaholovok.lower().split()
        mali = {"та", "і", "й", "проти", "інші", "інших", "на", "у", "в"}
        return " ".join(w if w in mali else w[:1].upper() + w[1:] for w in sl)
    m = re.search(r"[Уу] справі «(.+? проти [^»\s]+(?: [^»\s]+)?)»", " ".join(sh))
    return m.group(1) if m else ""


def ukr_pereklady(appno=None, ecli=None):
    """Українські документи справи (за ECLI чи № заяви). Відповідь HUDOC звіряється локально: той самий ECLI / заява,
    мова UKR (№ 16). Якщо в індексі немає жодного повного перекладу (лише резюме чи нічого) — HUDOC перевіряється
    напряму: переклад міг з'явитися після збирання індексу."""
    db = onovyty_indeks(tykho=True)
    rows = []
    if db:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True); con.row_factory = sqlite3.Row
        if ecli:
            rows = [dict(r) for r in con.execute("SELECT * FROM echr WHERE languageisocode='UKR' AND ecli=?", (ecli,))]
        else:
            rows = [dict(r) for r in con.execute("SELECT * FROM echr WHERE languageisocode='UKR' AND appno LIKE ?", (f"%{appno}%",))]
        con.close()
    if not any(klasyfikuvaty_pereklad(r)["vyd"] == "повний переклад" for r in rows):
        umova = f'ecli:"{ecli}"' if ecli else f'appno:"{appno}"'
        try:
            api, _ = rezultaty(f"contentsitename:ECHR AND languageisocode:UKR AND {umova}",
                               "itemid,docname,doctype,appno,ecli,kpdate,createddate,languageisocode")
        except SystemExit as e:
            log(f"УВАГА: HUDOC недоступний ({e}) — переклади, додані після збирання індексу, не перевірено.")
            api = []
        bachyv = {r["itemid"] for r in rows}
        rows += [r for r in api if r.get("itemid") not in bachyv]
    rows = [r for r in rows if (r.get("languageisocode") or "UKR").upper() == "UKR"]
    if ecli:
        rows = [r for r in rows if (r.get("ecli") or "").upper() == ecli.upper()]
    elif appno:
        rows = [r for r in rows if appno in tokeny(r.get("appno"))]
    return sorted((klasyfikuvaty_pereklad(r) for r in rows),
                  key=lambda x: (PORIADOK_STATUSIV.get(x["status"], 3), x["data"], x["itemid"]))


def dodaty_nazvy(rez):
    for x in rez:
        x["nazva_ukr"] = nazva_ukr(x["itemid"]) if x["vyd"] != "резюме" else ""
    return rez


def metadani_dok(itemid):
    db = onovyty_indeks(tykho=True)
    if db:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True); con.row_factory = sqlite3.Row
        r = con.execute("SELECT * FROM echr WHERE itemid=?", (itemid,)).fetchone(); con.close()
        if r:
            return dict(r)
    r, _ = rezultaty(f'contentsitename:ECHR AND itemid:"{itemid}"', POLIA_ECHR, limit=5)
    r = [x for x in r if x.get("itemid") == itemid]   # HUDOC шукає неточно: лише той самий itemid (№ 16)
    return r[0] if r else None


TRANSLIT = {"а": "a", "б": "b", "в": "[vw]", "г": "[hg]", "ґ": "g", "д": "d", "е": "e", "є": "(?:ye|ie|e)", "ж": "zh", "з": "z", "и": "[yi]",
            "і": "[iy]", "ї": "(?:yi|i|ji)", "й": "(?:y|i|j)?", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s",
            "т": "t", "у": "u", "ф": "f", "х": "(?:kh|h)", "ц": "(?:ts|c)", "ч": "ch", "ш": "sh", "щ": "(?:shch|sch)", "ь": "'?", "ю": "(?:yu|iu|ju)",
            "я": "(?:ya|ia|ja)", "'": "'?", "ы": "y", "э": "e", "ё": "(?:yo|io|e)"}
SLUZHBOVI = {"справа", "справі", "справу", "проти", "україни", "україна", "case", "of", "v", "vs", "ukraine", "c", "affaire", "та", "інші", "інших", "and", "others"}


def vyrazy_nazvy(nazva):
    """Слова назви справи → регулярні вирази для docname HUDOC (латиницею; кирилиця — з варіантами транслітерації)."""
    slova = [w for w in re.findall(r"[\w'’ʼ`-]+", (nazva or "").lower()) if w not in SLUZHBOVI and not w.isdigit()]
    out = []
    for w in slova:
        w = re.sub("[’ʼ`]", "'", w)
        out.append(re.compile(r"(?<!\w)" + "".join(TRANSLIT.get(c, re.escape(c)) for c in w) + r"(?!\w)", re.I))
    return out


def zaiavy_za_nazvoiu(nazva):
    """0.10.7: назва справи → ({заява: назва} серед українських перекладів, {заява: назва} серед решти документів індексу)."""
    vyrazy = vyrazy_nazvy(nazva)
    if not vyrazy:
        raise SystemExit(f"pereklad «{nazva}»: потрібен № заяви (21722/11), ID документа (001-…) або назва справи.")
    db = onovyty_indeks(tykho=True)
    if not db:
        raise SystemExit(f"pereklad «{nazva}»: пошук за назвою потребує індексу, а його немає — вкажіть № заяви (напр. 21722/11).")
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.create_function("nazva_zbih", 1, lambda s: int(all(v.search((s or "").replace("’", "'")) for v in vyrazy)))
    ukr, inshi = {}, {}
    for d, app, mova in con.execute("SELECT docname, appno, languageisocode FROM echr WHERE nazva_zbih(docname) ORDER BY kpdate"):
        for z in sorted(tokeny(app))[:1]:                       # перша заява справи: інші лише дублювали б рядки
            (ukr if mova == "UKR" else inshi).setdefault(z, re.sub(r"\s+-\s+\[.*$", "", d or ""))
    con.close()
    return ukr, {k: v for k, v in inshi.items() if k not in ukr}


def pereklad_za_nazvoiu(nazva):
    ukr, inshi = zaiavy_za_nazvoiu(nazva)
    znaideno = ukr or inshi
    if not znaideno:
        raise SystemExit(f"Справи з назвою «{nazva}» в індексі HUDOC не знайдено — це не означає, що перекладу немає: вкажіть № заяви (напр. 21722/11).")
    if len(znaideno) > 1:
        raise SystemExit(f"За назвою «{nazva}» — {len(znaideno)} справ" + (" з українським перекладом" if ukr else ", українських перекладів в індексі немає")
                         + "; повторіть із № заяви:\n" + "\n".join(f"  {z}\t{n}" for z, n in list(znaideno.items())[:25])
                         + ("\n  …" if len(znaideno) > 25 else ""))
    z, n = next(iter(znaideno.items()))
    log(f"За назвою «{nazva}»: {n}, заява № {z}" + (f". Інші справи з такою назвою, без українського перекладу в індексі: {len(inshi)}" if ukr and inshi else ""))
    return ukr_pereklady(appno=z)


def cmd_pereklad(a):
    x = a.sprava
    if re.match(r"^00\d-", x):
        m = metadani_dok(x)
        if not m: raise SystemExit("Документ не знайдено")
        rez = pereklady_aktu(m)
        u, prychyna, akt = vybraty_pereklad(m, rez)
        log(f"Переклад акта {x}: " + (f"{u['itemid']} ({u['status']})" if u else prychyna))
    elif re.fullmatch(r"\d{1,6}/\d{2}", norm_zaiava(x)):
        rez = ukr_pereklady(appno=norm_zaiava(x))
    else:
        rez = pereklad_za_nazvoiu(x)
    if not rez:
        log("УВАГА: українського перекладу в HUDOC за цим запитом немає; переклади є й поза HUDOC (сайт Мін'юсту, «Голос України»).")
    if not a.bez_nazv:
        rez = dodaty_nazvy(rez)
    for x in rez:   # позначки нумерації — для перекладів Мін'юсту (таблиця індексу, № 216)
        x["poznachky"] = opys_poznachok(poznachky_perekladu(x["itemid"])) if x.get("status") == MINIUST else "—"
    zapysaty(rez, a.vyvid, "Переклади")


def pereklady_aktu(m):
    """Кандидати перекладу для оригіналу: за ECLI, а якщо повного перекладу так не знайдено — і за № заяви
    (переклад без ECLI); вибір того самого акта — vybraty_pereklad()."""
    pp = ukr_pereklady(ecli=m["ecli"]) if m.get("ecli") else []
    if not any(x["vyd"] == "повний переклад" for x in pp) and m.get("appno"):
        bachyv = {x["itemid"] for x in pp}
        pp += [x for x in ukr_pereklady(appno=(m.get("appno") or "").split(";")[0]) if x["itemid"] not in bachyv]
    return pp


def _pozn(y, prefiks="#   увага: "):
    return f"\n{prefiks}{'; '.join(y['pozn'])}" if y.get("pozn") else ""


def cmd_punkt(a):
    nomery = diapazon(a.punkty)
    chastyna = "dumka" if a.dumka else "osnovna"
    p = tekst(a.itemid)
    ukr_p = None
    if a.pereklad:
        m = metadani_dok(a.itemid)
        if not m:
            print(f"# Метаданих {a.itemid} не знайдено — переклад не підбирається.")
        else:
            u, prychyna, akt = vybraty_pereklad(m, pereklady_aktu(m))
            if u:
                ukr_p = tekst(u["itemid"])
                nu = nazva_ukr(u["itemid"])
                print(f"# Переклад: {u['itemid']} — {u['status']} ({u['perekladach']})" + (f"; назва: «{nu}»" if nu else "")
                      + "\n# Вид і статус — за назвою HUDOC: перед цитуванням звірити титул, повноту і пункт з оригіналом.")
                if u.get("status") == MINIUST:
                    dtp = _data_tablytsi_poznachok()
                    print(f"# Позначки нумерації перекладу (таблиця індексу{', перевірено ' + dtp if dtp else ''}): "
                          f"{opys_poznachok(poznachky_perekladu(u['itemid']))}")
            elif not any(x["vyd"] == "повний переклад" for x in akt) and "недостатньо" not in prychyna:
                print(f"# Повного українського перекладу цього акта в HUDOC немає ({prychyna}) — у документі власний "
                      "переклад (без позначок); англійський оригінал цитованого пункту — у звіт.")
            else:
                print(f"# Перекладу автоматично не обрано: {prychyna}")
            for x in akt:
                if not u or x["itemid"] != u["itemid"]:
                    print(f"#   інший документ акта: {x['itemid']} {x['data']} {x['vyd']} — {x['status']} ({x['perekladach']})")
    osn = [y for y in p if y["n"] and y["chastyna"] == chastyna]
    ukr = [y for y in (ukr_p or []) if y["n"] and y["chastyna"] == chastyna]
    k_o, k_u = {}, {}
    for y in osn:
        k_o.setdefault((y.get("dumka_n", 0), y["n"]), []).append(y)
    for y in ukr:
        k_u.setdefault((y.get("dumka_n", 0), y["n"]), []).append(y)
    dumky_o = {y.get("dumka_n", 0) for y in osn}
    dumky_u = {y.get("dumka_n", 0) for y in ukr}
    para_dumok = chastyna != "dumka" or dumky_o == dumky_u
    if ukr_p is not None and not para_dumok:
        print(f"# Окремих думок в оригіналі {len(dumky_o)}, у перекладі {len(dumky_u)} — пункти думок не зіставлено.")
    znaideno = False
    nayavni = {y["n"] for y in osn}
    vidsutni = sorted(n for n in nomery if n not in nayavni and 0 < n < max(nayavni or {0}))
    # номер пункту пропущено в джерелі (зазвичай його текст злито з попереднім пунктом) — показати § N−1
    pokazaty = set(nomery) | {n - 1 for n in vidsutni if n - 1 in nayavni}
    for y in osn:
        if y["n"] not in pokazaty:
            continue
        znaideno = True
        kl = (y.get("dumka_n", 0), y["n"])
        if y["n"] not in nomery:
            print(f"\n# § {y['n'] + 1} у тексті немає окремим пунктом (номер пропущено в джерелі) — "
                  f"найімовірніше, його текст у кінці § {y['n']}; перевірте за оригіналом.")
        shapka = f"[{y['dumka']}] " if y.get("dumka") else ""
        print(f"\n§ {y['n']}  {shapka}[{y['rozdil']}]{_pozn(y)}\n{y['tekst']}")
        if ukr_p is None or not para_dumok:
            continue
        uu = k_u.get(kl, [])
        if len(k_o[kl]) > 1 or len(uu) > 1:
            print(f"--- укр. § {y['n']}: автоматичну пару не створено — дубль номера "
                  f"{'в оригіналі' if len(k_o[kl]) > 1 else 'в перекладі'}; кандидати перекладу:")
            for x in uu:
                print(f"    [кандидат]{_pozn(x, '    увага: ')}\n{x['tekst']}")
            continue
        if uu:
            print(f"--- укр. § {y['n']}:{_pozn(uu[0])}\n{uu[0]['tekst']}")
        elif (kl[0], y["n"] - 1) in k_u:
            print(f"--- укр. § {y['n']}: окремого пункту в перекладі немає (номер пропущено) — найімовірніше, "
                  f"його текст у кінці § {y['n'] - 1} перекладу:\n{k_u[(kl[0], y['n'] - 1)][0]['tekst']}")
        # сусідні пункти обома мовами: межі можуть зсунутися, якщо номер є лише з одного боку
        rozb = [n for n in (y["n"] - 1, y["n"] + 1) if n > 0 and ((kl[0], n) in k_o) != ((kl[0], n) in k_u)]
        if rozb:
            print(f"# увага: сусідні §§ {', '.join(map(str, rozb))} є лише {'в оригіналі' if (kl[0], rozb[0]) in k_o else 'в перекладі'} "
                  "— межі пункту звірити обома мовами.")
    for n in vidsutni:
        if n - 1 not in nayavni:
            print(f"\n# § {n} у тексті немає (номер пропущено в джерелі; див. struktura).")
    if not znaideno:
        print(f"Пунктів {a.punkty} у {'окремих думках' if a.dumka else 'основному тексті'} не знайдено (див. struktura).")
    print(f"\nДжерело: https://hudoc.echr.coe.int/eng?i={a.itemid}")


def cmd_grep(a):
    ids = itemids_z(a)
    rx = re.compile(a.vyraz, re.I)
    rr = re.compile(a.rozdil, re.I) if a.rozdil else None
    zn, dok = [], 0
    for i, x in enumerate(ids, 1):
        p = tekst(x); bulo = False
        for y in p:
            if rr and not rr.search(y["rozdil"]):
                continue
            if not a.dumky and y["chastyna"] == "dumka":
                continue
            m = rx.search(y["tekst"])
            if m:
                s = max(0, m.start() - a.kontekst); e = min(len(y["tekst"]), m.end() + a.kontekst)
                zn.append({"itemid": x, "punkt": y["n"] or "", "chastyna": y["chastyna"], "rozdil": y["rozdil"],
                           "fragment": ("…" if s else "") + y["tekst"][s:e].replace("\n", " ") + ("…" if e < len(y["tekst"]) else ""),
                           "pozn": "; ".join(y.get("pozn") or [])})
                bulo = True
        dok += bulo
        if i % 25 == 0:
            log(f"  {i}/{len(ids)}")
    log(f"Збігів {len(zn)} у {dok} з {len(ids)} документів; запитів {LICHYLNYK['zapyty']}")
    zapysaty(zn, a.vyvid, "Збіги")


# ---------- звіт ----------
def cmd_report(a):
    sl = slovnyky()
    ids = itemids_z(a)
    if not ids:
        raise SystemExit("Немає документів: --z-file реєстр.tsv або itemid")
    rows = []
    for x in ids:
        m = metadani_dok(x)
        rows.append(riadok(m, sl) if m else {"itemid": x, "url": f"https://hudoc.echr.coe.int/eng?i={x}"})
    kl = list(rows[0].keys())
    rows = [{k: r.get(k, "") for k in kl} for r in rows]
    if a.xlsx:
        zapysaty(rows, a.xlsx, "Реєстр ЄСПЛ")
    if a.pdf:
        if len(ids) > 100 and not a.force:
            raise SystemExit(f"PDF на {len(ids)} документів буде дуже великим; додайте --force або звузьте вибірку.")
        try:
            from pypdf import PdfWriter, PdfReader
        except ImportError:
            raise SystemExit("Для PDF потрібен pypdf: python3 -m pip install -q --break-system-packages pypdf (окремою командою)")
        tp = os.path.join(KESH, "pdf"); os.makedirs(tp, exist_ok=True)
        w, bez = PdfWriter(), []
        for r in rows:
            f = os.path.join(tp, f"{r['itemid']}.pdf")
            if not os.path.exists(f) or os.path.getsize(f) < 200:
                dani = zapyt(f"{ECHR}/app/conversion/docx/pdf?library=ECHR&id={r['itemid']}&filename={r['itemid']}.pdf", bajty=True)
                if not dani or not dani.startswith(b"%PDF"):
                    bez.append(r["itemid"]); continue

                def pysaty_p(tmp, dani=dani):
                    with open(tmp, "wb") as fo:
                        fo.write(dani)
                atomarno(f, pysaty_p)
            try:
                rd = PdfReader(f)
            except Exception:
                bez.append(r["itemid"]); continue
            pochatok = len(w.pages)
            for pg in rd.pages:
                w.add_page(pg)
            w.add_outline_item(f"{r.get('data','')} {r.get('nazva','')}"[:150], pochatok)
        w.add_metadata({"/Author": "В'ячеслав Плескач", "/Title": "Практика ЄСПЛ (HUDOC)"})
        teka_dlia(a.pdf)
        with open(a.pdf, "wb") as fo:
            w.write(fo)
        log(f"PDF: {len(rows) - len(bez)} документів, {len(w.pages)} сторінок → {a.pdf}"
            + (f"; HUDOC не віддав PDF: {', '.join(bez)}" if bez else ""))


# ---------- виконання ----------
def cmd_vykonannia(a):
    a.zaiava = norm_zaiava(a.zaiava)
    sl = slovnyky()
    ex = sl["exec"]
    # стан — з HUDOC-EXEC напряму (запит малий); індекс — лише запасний шлях із датою стану і застереженням (№ 21:
    # раніше індекс читався без добору змін, і застарілий стан подавався як поточний)
    try:
        rows, _ = rezultaty(f'contentsitename:EXEC AND execappno:"{a.zaiava}" AND execlanguage:ENG',
                            POLIA_EXEC, sort="execpublisheddate Descending", baza=EXEC)
        dzh = f"HUDOC-EXEC напряму, станом на {dt.date.today():%d.%m.%Y}"
    except SystemExit as e:
        db = onovyty_indeks(tykho=True)
        if not db:
            raise SystemExit(f"HUDOC-EXEC недоступний ({e}), локального індексу немає — стан виконання не встановлено.")
        ex = slovnyky()["exec"]
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True); con.row_factory = sqlite3.Row
        rows = [dict(r) for r in con.execute(
            "SELECT * FROM exec WHERE execappno LIKE ? AND execlanguage='ENG'", (f"%{a.zaiava}%",))]
        con.close()
        m = indeks_meta() or {}
        dzh = (f"індекс від {m.get('zibrano', '?')[:10]} — HUDOC-EXEC недоступний ({e}); документи й зміни стану "
               f"після цієї дати не перевірено")
        vik = vik_indeksu(m)
        if vik is not None and vik > STARYI_INDEKS:
            dzh += f"; індекс старший за {STARYI_INDEKS} днів ({vik} дн.)"
        nep = nepovnota_indeksu(m, "exec")
        if nep:
            dzh += f"; {nep}"
    rows = [r for r in rows if a.zaiava in tokeny(r.get("execappno"))]
    rows.sort(key=lambda r: r.get("execpublisheddate") or "", reverse=True)
    print(f"Стан виконання — {dzh}")
    kartky = [r for r in rows if r.get("execdocumenttype") == "CEC"]
    def nz(sl_, k): return ex.get(sl_, {}).get(k or "", {}).get("nazva", k or "")
    for r in kartky:
        print(f"Картка справи: {r.get('exectitle')} ({r.get('execappno')})\n"
              f"  нагляд: {nz('Supervision', r.get('execsupervision'))}; тип: {nz('Type', r.get('exectype'))}; "
              f"класифікація: {nz('Class Indicator', r.get('execclassindicator'))}; закрито: {r.get('execisclosed')}\n"
              f"  теми: {'; '.join(nz('ThemeDomain', t.strip()) for t in (r.get('execthemedomain') or '').split(';') if t.strip())}\n"
              f"  рішення: {r.get('execjudgmentdateastext')}; остаточне: {r.get('execfinaljudgmentdateastext')}; "
              f"фінальна резолюція: {r.get('execfinalresolutiondateastext') or '—'}")
    inshi = [r for r in rows if r.get("execdocumenttype") != "CEC"][:a.ostanni]
    if inshi:
        print("Останні документи:")
        for r in inshi:
            print(f"  {r.get('execpublisheddateastext')}  {nz('Document Type', r.get('execdocumenttype'))}: {r.get('exectitle')}")
    if not rows:
        print("У HUDOC-EXEC нічого не знайдено.")
    log(f"Джерело: {dzh}")


def cmd_slovnyky(a):
    sl = slovnyky(onovyty=a.onovyty)
    if a.tezaurus:
        kw = sl["echr"]["ECHR Keywords"]
        for k, v in sorted(kw.items(), key=lambda x: x[1]["nazva"]):
            if a.tezaurus == "*" or a.tezaurus.lower() in v["nazva"].lower():
                print(f"{k}\t{v['nazva']}")
    else:
        for baza, d in sl.items():
            print(baza, {k: len(v) for k, v in d.items()})


# ---------- картки позицій ----------
def pozytsii_dani(onovyty=False):
    """Картки: локальний файл репозиторію (якщо скрипт запущено з клону espl-hudoc) або кеш копії з GitHub (оновлення раз на добу)."""
    lok = os.environ.get("HUDOC_POZYTSII") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "pozytsii", "pozytsii.csv")
    if os.path.exists(lok):
        f = lok
    else:
        f = os.path.join(KESH, "pozytsii.csv")
        if onovyty or not os.path.exists(f) or not os.path.getsize(f) or time.time() - os.path.getmtime(f) > 86400:
            try:
                os.makedirs(KESH, exist_ok=True)
                zavantazhyty(POZYTSII_URL, f)
            except Exception as e:
                if not os.path.exists(f) or not os.path.getsize(f):
                    raise SystemExit(f"Картки позицій недоступні: {e}")
                log(f"Картки не оновлено ({e}); працюю з кешем від {time.strftime('%d.%m.%Y', time.localtime(os.path.getmtime(f)))}")
    with open(f, encoding="utf-8") as fi:
        return list(csv.DictReader(fi))


def cmd_pozytsii(a):
    kartky = pozytsii_dani(a.onovyty)
    slova = [x.lower() for x in a.slova]
    temy = sorted({k["tema"] for k in kartky})
    if a.tema and not any(a.tema.lower() in (k["tema"] + " " + k["pidtema"]).lower() for k in kartky):
        raise SystemExit(f"--tema «{a.tema}»: такої теми немає. Є: {'; '.join(temy)}")
    a.stattia = norm_stattia(a.stattia) if a.stattia else None
    rez = []
    for k in kartky:
        if a.id and k["id"] not in sp(a.id):
            continue
        if a.tema and a.tema.lower() not in (k["tema"] + " " + k["pidtema"]).lower():
            continue
        if a.stattia and not any(t == a.stattia or t.startswith(a.stattia + "-") for t in sp(k["stattia"].replace(";", ","))):
            continue
        tekst_ = " ".join(k[p] for p in ("tema", "pidtema", "teza", "sprava_ukr", "sprava_en", "tsytata_en", "tsytata_ukr")).lower()
        if all(s_ in tekst_ for s_ in slova):
            rez.append(k)
    if a.vyvid:
        zapysaty(rez, a.vyvid, "Позиції"); return
    for k in rez:
        nazva = f"«{k['sprava_ukr']}»" if k["sprava_ukr"] else k["sprava_en"]
        print(f"[{k['id']}] {k['tema']} — {k['pidtema']} (ст. {k['stattia']})\n  {nazva}, заява № {k['zaiava']}, {k['data']}, "
              f"пп. {k['punkty']}{' — ' + k['status_kartky'] if k.get('status_kartky') else ''}\n  {k['teza']}")
        if a.povno:
            print(f"  --- англ.:\n{k['tsytata_en']}")
            if k["tsytata_ukr"]:
                print(f"  --- укр. ({k['pereklad_status']}):\n{k['tsytata_ukr']}")
        print()
    log(f"Карток: {len(rez)} з {len(kartky)}")


# ---------- збирання індексу (GitHub Actions) ----------
def zibraty_indeks(teka, limit=None, poznachky=True, biudzhet_poznachok=80 * 60):
    import datetime as dt
    os.makedirs(teka, exist_ok=True)
    db = os.path.join(teka, "hudoc.sqlite")
    if os.path.exists(db):
        os.remove(db)
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE echr (%s, PRIMARY KEY(itemid))" % ", ".join(f"{p} TEXT" for p in POLIA_ECHR))
    con.execute("CREATE TABLE exec (%s, PRIMARY KEY(execidentifier))" % ", ".join(f"{p} TEXT" for p in POLIA_EXEC))
    pochatok = dt.datetime.now(dt.timezone.utc)
    zvit = {}
    for baza, tabl, polia, zq in ((ECHR, "echr", POLIA_ECHR, "contentsitename:ECHR"),
                                  (EXEC, "exec", POLIA_EXEC, "contentsitename:EXEC")):
        def zapysaty_chastynu(rows, tabl=tabl, polia=polia):
            con.executemany(f"INSERT OR REPLACE INTO {tabl} VALUES ({','.join('?' * len(polia))})",
                            [[r.get(p) for p in polia] for r in rows])
        _, z = zbir_chastyn(zq, ",".join(polia), ID_POLE[baza] + " Ascending", baza, obrobka=zapysaty_chastynu,
                            limit_chastyn=limit)
        con.commit()
        z["v_indeksi"] = con.execute(f"SELECT COUNT(*) FROM {tabl}").fetchone()[0]
        # подвійні записи самого HUDOC (той самий ID двічі в лічильнику) — не нестача індексу (з 0.8.1; № 217)
        z["povne"] = z["povne"] and z["v_indeksi"] + z.get("podviini_zapysy_hudoc", 0) >= z["hudoc"]
        zvit[tabl] = z
        log(f"{tabl}: {'повне охоплення' if z['povne'] else 'НЕПОВНЕ охоплення — ' + opys_nepovnoty(z)}")
    con.commit(); con.close()
    zvit_pozn = None
    if poznachky:   # таблиця позначок перекладів Мін'юсту (№ 216); попередня — з останнього випуску
        poperedni = os.path.join(teka, POZN_TSV + ".poperedni")
        try:
            zavantazhyty(f"{RELIZ}/{POZN_TSV}", poperedni)
        except Exception as e:  # noqa: BLE001 — першого випуску з таблицею ще немає
            log(f"Попередньої таблиці позначок немає ({e}) — перевіряю всі переклади.")
            poperedni = None
        zvit_pozn = zibraty_poznachky(db, teka, poperedni, biudzhet_s=biudzhet_poznachok)
        if poperedni and os.path.exists(poperedni):
            os.remove(poperedni)
    con = sqlite3.connect(db)
    for s in ("CREATE INDEX i_doctype ON echr(doctype)", "CREATE INDEX i_kpdate ON echr(kpdate)",
              "CREATE INDEX i_ecli ON echr(ecli)", "CREATE INDEX i_lang ON echr(languageisocode)",
              "CREATE INDEX i_execappno ON exec(execappno)"):
        con.execute(s)
    mx = con.execute("SELECT MAX(createddate) FROM echr").fetchone()[0]
    con.commit(); con.execute("VACUUM"); con.close()
    sl = zibraty_slovnyky()
    json.dump(sl, open(os.path.join(teka, "slovnyky.json"), "w", encoding="utf-8"), ensure_ascii=False)
    gz = db + ".gz"
    with open(db, "rb") as fi, gzip.open(gz, "wb", compresslevel=9) as fo:
        shutil.copyfileobj(fi, fo, 1 << 20)
    meta = {"zibrano": pochatok.strftime("%Y-%m-%dT%H:%M:%SZ"), "versiia_skrypta": VERSIA,
            "echr": zvit["echr"]["v_indeksi"], "exec": zvit["exec"]["v_indeksi"], "povnota": zvit,
            "povne_okhoplennia": all(z["povne"] for z in zvit.values()),
            "max_createddate": mx, "pozn_perekladiv": zvit_pozn, "rozmir_gz": os.path.getsize(gz),
            "sha256_gz": sha_failu(gz), "zapytiv": LICHYLNYK["zapyty"],
            "avtor": "В'ячеслав Плескач"}
    # SHA-256 кожного файла випуску (аудит № 32): клієнт не бере файл без суми
    meta["fajly"] = {os.path.basename(f): {"sha256": sha_failu(f), "bait": os.path.getsize(f)}
                     for f in (gz, os.path.join(teka, "slovnyky.json"), os.path.join(teka, POZN_TSV)) if os.path.exists(f)}
    json.dump(meta, open(os.path.join(teka, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.remove(db)
    log(json.dumps(meta, ensure_ascii=False, indent=1))
    for t, z in zvit.items():   # непояснений залишок до 0,1 % — випуск із позначкою povne=false, більший — помилка
        if z["v_indeksi"] + z.get("podviini_zapysy_hudoc", 0) < z["hudoc"] * 0.999:
            raise SystemExit(f"Неповний індекс {t}: {z['v_indeksi']} з {z['hudoc']}")


def cmd_indeks(a):
    if a.zibraty:
        zibraty_indeks(a.zibraty, a.limit_chastyn, poznachky=not a.bez_poznachok)
    elif a.onovyty:
        f = onovyty_indeks(prymusovo=True)
        print(f"Індекс: {f}" if f else "Індекс недоступний.")
    else:
        m = indeks_meta()
        if not m:
            print("Локального індексу немає (завантажиться сам під час першої вибірки або: indeks --onovyty).")
        else:
            print(json.dumps(m, ensure_ascii=False, indent=1))
            v = vik_indeksu(m)
            if v is not None:
                print(f"Вік індексу: {v} дн." + (" — застарілий!" if v > STARYI_INDEKS else ""))
        akt = os.path.basename(indeks_teka())
        gg = pokolinnia()
        if gg:
            print("Покоління індексу (тека " + korin_indeksu() + "; лишаються активне й одне попереднє, старші видаляються "
                  "після наступного оновлення, якщо їх не тримає читач):")
            for nazva, _, chas, rozmir in gg:
                stan = ("активне" if nazva == akt else "незавершене" if chas is None else
                        f"попереднє від {dt.datetime.fromtimestamp(chas):%d.%m.%Y %H:%M}")
                print(f"  {nazva}  {rozmir / 1e6:.0f} МБ  {stan}")
        stari = [x for x in STARI_FAILY if os.path.isfile(os.path.join(korin_indeksu(), x))]
        if stari and akt != os.path.basename(korin_indeksu()):
            print(f"Файли розкладки до 0.10.0 у корені: {', '.join(stari)} — видаляться під час наступного оновлення.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--versiia", action="version", version=VERSIA)
    sp_ = ap.add_subparsers(dest="cmd", required=True)

    def filtr_arg(p, fraza=False):
        if fraza:
            p.add_argument("tekst", nargs="+", help="фраза(и) в повному тексті; кілька — через AND")
        else:
            p.add_argument("--tekst", action="append", help="фраза в повному тексті (можна кілька)")
        p.add_argument("--derzhava", help="UKR, RUS… (через кому)")
        p.add_argument("--typ", default="rishennia,ukhvaly", help="rishennia,ukhvaly,komunikovani,rezume,rezoliutsii,konsultatyvni,pereklady,vsi")
        p.add_argument("--mova", default="eng", help="eng|fre|ukr — мовна версія для --typ")
        p.add_argument("--sklad", help="vp,palata,komitet")
        p.add_argument("--vazhlyvist", help="key,1,2,3")
        p.add_argument("--stattia"); p.add_argument("--porushennia"); p.add_argument("--neporushennia")
        p.add_argument("--zaiava"); p.add_argument("--ecli")
        p.add_argument("--vid", help="РРРР-ММ-ДД"); p.add_argument("--do", help="РРРР-ММ-ДД")
        p.add_argument("--okrema-dumka", action="store_true")
        p.add_argument("--tezaurus", help="код або слово з тезауруса ECHR Keywords")
        p.add_argument("--zapyt", help="сирий фрагмент запиту HUDOC (повнотекстовий)")
        p.add_argument("--limit", type=int)
        p.add_argument("--kolonky", help="перелік колонок через кому")
        p.add_argument("--vyvid", help="файл .tsv або .xlsx")
        p.add_argument("--dzherelo", default="auto", choices=["auto", "indeks", "api"],
                       help="auto: індекс (якщо немає повнотекстових умов) + свіжі документи з HUDOC")

    p = sp_.add_parser("meta"); filtr_arg(p); p.set_defaults(f=cmd_meta)
    p = sp_.add_parser("poshuk"); filtr_arg(p, fraza=True); p.set_defaults(f=cmd_meta)
    p = sp_.add_parser("lichylnyky"); filtr_arg(p); p.add_argument("--pole", default="doctype"); p.set_defaults(f=cmd_lichylnyky)
    p = sp_.add_parser("texts"); p.add_argument("itemid", nargs="*"); p.add_argument("--z-file"); p.set_defaults(f=cmd_texts)
    p = sp_.add_parser("punkt"); p.add_argument("itemid"); p.add_argument("punkty")
    p.add_argument("--pereklad", action="store_true"); p.add_argument("--dumka", action="store_true", help="пункти окремих думок")
    p.set_defaults(f=cmd_punkt)
    p = sp_.add_parser("grep"); p.add_argument("vyraz"); p.add_argument("itemid", nargs="*"); p.add_argument("--z-file")
    p.add_argument("--rozdil", help="регулярний вираз для назви розділу (напр. 'LAW|ПРАВО')")
    p.add_argument("--dumky", action="store_true", help="шукати й в окремих думках")
    p.add_argument("--kontekst", type=int, default=200); p.add_argument("--vyvid"); p.set_defaults(f=cmd_grep)
    p = sp_.add_parser("struktura"); p.add_argument("itemid", nargs="+"); p.set_defaults(f=cmd_struktura)
    p = sp_.add_parser("predmet"); p.add_argument("itemid", nargs="*"); p.add_argument("--z-file")
    p.add_argument("--dovzhyna", type=int, default=700, help="скільки знаків предмета виводити")
    p.add_argument("--vyvid"); p.set_defaults(f=cmd_predmet)
    p = sp_.add_parser("report"); p.add_argument("itemid", nargs="*"); p.add_argument("--z-file")
    p.add_argument("--xlsx"); p.add_argument("--pdf"); p.add_argument("--force", action="store_true"); p.set_defaults(f=cmd_report)
    p = sp_.add_parser("pereklad"); p.add_argument("sprava", help="номер заяви, itemid або назва справи"); p.add_argument("--vyvid")
    p.add_argument("--bez-nazv", action="store_true", help="не завантажувати тексти перекладів по українську назву"); p.set_defaults(f=cmd_pereklad)
    p = sp_.add_parser("vykonannia"); p.add_argument("zaiava"); p.add_argument("--ostanni", type=int, default=8); p.set_defaults(f=cmd_vykonannia)
    p = sp_.add_parser("slovnyky"); p.add_argument("--onovyty", action="store_true"); p.add_argument("--tezaurus", help="пошук слова в тезаурусі; * — увесь"); p.set_defaults(f=cmd_slovnyky)
    p = sp_.add_parser("pozytsii"); p.add_argument("slova", nargs="*", help="слова (усі мають бути в картці)")
    p.add_argument("--tema"); p.add_argument("--stattia"); p.add_argument("--id"); p.add_argument("--povno", action="store_true")
    p.add_argument("--onovyty", action="store_true"); p.add_argument("--vyvid"); p.set_defaults(f=cmd_pozytsii)
    p = sp_.add_parser("indeks"); g = p.add_mutually_exclusive_group()
    g.add_argument("--stan", action="store_true"); g.add_argument("--onovyty", action="store_true")
    g.add_argument("--zibraty", metavar="ТЕКА", help="зібрати індекс (для GitHub Actions)")
    p.add_argument("--limit-chastyn", type=int, help="лише для перевірки: зібрати N останніх частин")
    p.add_argument("--bez-poznachok", action="store_true", help="не розбирати переклади Мін'юсту (таблиця позначок)")
    p.set_defaults(f=cmd_indeks)
    a = ap.parse_args()
    # Зафіксувати покоління до першого читання словників, уникнути повторної
    # активації між частинами однієї команди. API-запити не потребують індексу.
    use_db = a.f in (cmd_predmet, cmd_report) or (
        a.f == cmd_meta and a.dzherelo != "api" and not (getattr(a, "tekst", None) or getattr(a, "zapyt", None)))
    token = _cli_db.set((onovyty_indeks(tykho=True),) if use_db else None)
    try:
        a.f(a)
    finally:
        _cli_db.reset(token)


if __name__ == "__main__":
    main()
