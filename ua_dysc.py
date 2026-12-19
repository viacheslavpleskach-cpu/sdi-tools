#!/usr/bin/env python3
"""Українська дисциплінарна практика щодо суддів для вкладки ресурсу «Judex» → ua/dani.json.

Автор: В'ячеслав Плескач. Версія 1.10 (20.12.2026; відповідь на зовнішній аудит Judex 20.12.2026, знахідки 1–4, 6, 8, 11):
реєстр виправлень ua_vypravlennia.csv (вилучити хибний запис чи змінити поле — з підставою і джерелом; Реєстр_рішень_ВРП.csv
не правиться: його перебудовують з Диска); звірка записів ДП і ВРП з відкритими даними ВРП (04ccf0ad, 16a4fb23) — запис
без посилання hcj.gov.ua, номера якого в наборах за охоплений ними період немає чи який має там іншу дату, не публікується
(карантин, назва у виводі); стягнення рішень ДП — з офіційного набору 305877d5 (data.gov.ua, «Притягнення до дисциплінарної
відповідальності»), текст рішення — запасне джерело; змішані рішення («про притягнення судді А та відмову у притягненні
судді Б») — вид «притягнення» і позначка zm; вид і результат перераховуються, коли назву уточнено з тексту рішення.
Версія 1.9 (12.12.2026): поле «a» — дата додавання запису на вкладку (переноситься з --poperedni; новим записам — дата запуску), для порядку «Спершу останні додані». Версія 1.8 (08.12.2026): посилань на Google Диск у ua/dani.json немає; окремі думки — лише на hcj.gov.ua: звірені посилання з ua_okremi_dumky.csv, для інших записів — файли «…_od…» набору 16a4fb23; ua_dodatky.py бере ідентифікатори Диска з реєстру.

Джерела (лише загальнодоступні відомості):
  • Реєстр_рішень_ВРП.csv (цей репозиторій) — рішення Дисциплінарних палат по суті і рішення ВРП за скаргами на них;
    стовпці hcj, hcj_file — сторінка й файл акта на hcj.gov.ua (мають перевагу над переліками);
  • переліки актів ВРП 2017–2024 (data.gov.ua, набір 04ccf0ad) — повні назви й посилання на hcj.gov.ua;
  • рішення ВРП з 23.11.2023 (data.gov.ua, набір 16a4fb23) — повніші назви (для ланцюжків), а рішення по суті, яких
    немає в реєстрі (нові або пропущені), додаються з набору: назва, вид, результат за назвою, файл на hcj.gov.ua;
  • кваліфікація (kv) — пункти ч. 1 ст. 106, за якими відкривалася справа, з ua/dodatky.json (ua_dodatky.py kvalifikatsii);
    якщо їх там немає — колонка qual_106 реєстру (лише пункти, які є в ч. 1 ст. 106);
  • реєстр постанов ВП ВС (--vpvs, CSV) і, за наявності, тексти постанов з ЄДРСР (--vpvs-teksty, тека .txt від
    edrsr.py texts) — для ланцюжка «рішення ВРП → постанова ВП ВС»; для постанов без тексту в цьому запуску ланцюжок
    береться з попереднього файлу (--poperedni), тож у планованому запуску досить текстів нових постанов.
Правила: лише рішення по суті щодо суддів (без прокурорів); окремі думки — при основному рішенні; суддя — лише
перша літера прізвища (ініціали лишаються), імен скаржників немає; повні ПІБ з наборів (votingTitle) не беруться.
Перед записом скрипт перевіряє, що в даних немає жодного прізвища з назв файлів реєстру і жодного «Прізвище І.Б.».

  python3 -I ua_dysc.py --vpvs <Реєстр_постанов_ВП_ВС.csv> [--vpvs-teksty <тека>] [--poperedni ua/dani.json]
                        [--utochnennia ua/utochnennia.csv] [--dodatky ua/dodatky.json] [--bez-naboru] --out ua/dani.json
--dodatky — стягнення, позиції ВП ВС і короткий зміст (ua_dodatky.py; резюме — заплановані завдання); рішення ВРП
про залишення без змін успадковує стягнення рішення ДП.
"""
import argparse, csv, datetime as dt, glob, json, os, re, sys, types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vrp_vidkryti_dani as vod

HERE = os.path.dirname(os.path.abspath(__file__))
U, L = "А-ЯІЇЄҐ", "а-яіїєґ'’ʼ\\-"
# «Прізвище І.Б.», «Прізвище-Прізвище І. Б.», «Прізвище (Дівоче) І.Б.», «І.Б. Прізвище», «Прізвище Ім'я По-батькові»
SUR = rf"[{U}][{L}]+(?:-[{U}][{L}]+)?"
INI = rf"[{U}]\.\s?[{U}]\.?"
PATR = rf"[{U}][{L}]+(?:ович|евич|івн|ївн|овн|ич)[{L}]*"
ANY = re.compile(rf"(?<![{U}{L}])(?:(?P<s1>{SUR})\s+(?P<n1>[{U}][{L}]+)\s+(?P<p1>{PATR})"
                 rf"|(?P<s2>{SUR})\s+\((?P<m2>{SUR})\)\s+(?P<i2>{INI})"
                 rf"|(?P<s3>{SUR})\s+(?P<i3>{INI})"
                 rf"|(?P<i4>[{U}]\.\s?[{U}]\.)\s?(?P<s4>[{U}][{L}]{{2,}})(?![{L}]))")
NAME = re.compile(rf"(?<![{U}{L}])({SUR})\s+({INI})")          # для перевірки
FULL = re.compile(rf"(?<![{U}{L}])({SUR})\s+([{U}][{L}]+)\s+({PATR})")
MIS = {"січня": 1, "лютого": 2, "березня": 3, "квітня": 4, "травня": 5, "червня": 6, "липня": 7, "серпня": 8,
       "вересня": 9, "жовтня": 10, "листопада": 11, "грудня": 12}
TEMY = {"T01": "Незгода з рішенням, суддівська помилка, розсуд", "T02": "Строки, затягування, навантаження",
        "T03": "Повний текст рішення, ЄДРСР", "T04": "Етика, поведінка", "T05": "Відвід, неупередженість",
        "T06": "Права учасників, повідомлення", "T07": "Строк притягнення (давність)",
        "T08": "Мотивованість скарги, стандарт доказування", "T09": "Пропорційність стягнення",
        "T10": "Грубе порушення, істотні наслідки (п. 4)", "T11": "Запобіжні заходи, слідчий суддя",
        "T12": "Діти, сімейні спори", "T13": "Апарат суду, помічник, втрата матеріалів",
        "T14": "Мобілізація, відстрочка, виїзд"}
ORG = {"1дп": "Перша Дисциплінарна палата", "2дп": "Друга Дисциплінарна палата", "3дп": "Третя Дисциплінарна палата",
       "ВРП": "Вища рада правосуддя", "ВП ВС": "Велика Палата Верховного Суду"}
NUMRX = re.compile(r"(\d{1,5}/(?:[123]дп|0)/15-\d{2})")


HCJF = "https://hcj.gov.ua/sites/default/files/field/file/"
HCJ_OD = "https://hcj.gov.ua/sites/default/files/field/"

def iso(ddmmyyyy):
    s = (ddmmyyyy or "").strip()
    m = re.match(r"(\d{2})\.(\d{2})\.(\d{4})", s)
    return f"{m[3]}-{m[2]}-{m[1]}" if m else ""


def nnum(s):
    return re.sub(r"\s|№", "", str(s or "")).lower()


def anon(t):
    """Прізвище → перша літера з крапкою; ініціали лишаються («Мамедової Ю.Т.» → «М. Ю.Т.»); повне ім'я → ініціали."""
    def f(m):
        if m["s1"]:
            return f"{m['s1'][0]}. {m['n1'][0]}.{m['p1'][0]}."
        if m["s2"]:
            return f"{m['s2'][0]}. ({m['m2'][0]}.) {m['i2'].replace(' ', '')}"
        if m["s3"]:
            i = m["i3"].replace(" ", "")
            return f"{m['s3'][0]}. {i if i.endswith('.') else i + '.'}"
        return f"{m['i4'].replace(' ', '')} {m['s4'][0]}."
    return ANY.sub(f, t)


def sud_iz(title):
    """Назва суду з «судді … Прізвище І.Б.» (у родовому відмінку, як у назві рішення)."""
    m = re.search(rf"\bсудд(?:і|ів)\s+(.+?)\s+[{U}]\.\s(?:\([{U}]\.\)\s)?[{U}]\.", title)
    if not m:
        return ""
    s = re.sub(r"^(?:до\s+дисциплінарної\s+відповідальності\s+)", "", m[1]).strip(" ,")
    return s if len(s) < 160 and re.search(r"суд", s, re.I) else ""


# Короткий зміст підстав ч. 1 ст. 106 Закону «Про судоустрій і статус суддів» (чинна редакція; для фільтра і резюме)
KV = {"п. 1": "процесуальні порушення під час правосуддя",
      "п. 1 «а»": "відмова в доступі до правосуддя, істотне процесуальне порушення",
      "п. 1 «б»": "немотивованість судового рішення",
      "п. 1 «в»": "порушення гласності й відкритості процесу",
      "п. 1 «г»": "порушення рівності й змагальності сторін",
      "п. 1 «ґ»": "порушення права на захист, прав учасників процесу",
      "п. 1 «д»": "порушення правил відводу (самовідводу)",
      "п. 2": "затягування розгляду, несвоєчасне виготовлення рішення",
      "п. 3": "поведінка, що порочить звання судді",
      "п. 4": "грубе порушення закону з істотними наслідками",
      "п. 5": "розголошення таємниці",
      "п. 6": "неповідомлення про втручання в діяльність судді",
      "п. 7": "неповідомлення про конфлікт інтересів",
      "п. 8": "втручання у здійснення правосуддя іншими суддями",
      "п. 9": "неподання е-декларації",
      "п. 10": "неправдиві відомості в е-декларації",
      "п. 11": "використання статусу судді для вигоди",
      "п. 12": "недоброчесна поведінка, витрати понад доходи",
      "п. 13": "ненадання інформації на вимогу ВККС, ВРП",
      "п. 14": "непроходження навчання чи оцінювання",
      "п. 14-1": "непроходження початкової підготовки",
      "п. 15": "корупційне правопорушення",
      "п. 16": "неподання декларації родинних зв'язків",
      "п. 17": "недостовірні відомості в декларації родинних зв'язків",
      "п. 18": "неподання декларації доброчесності",
      "п. 19": "недостовірні твердження в декларації доброчесності"}


def sud_naz(g):
    """Назва суду з родового відмінка в називний («Печерського районного суду міста Києва» → «Печерський районний суд міста Києва»)."""
    w = g.split()
    if not w:
        return ""
    out, done = [], False
    for x in w:
        if not done:
            lo = x.lower()
            if lo in ("суду",):
                x = x[:-1]; done = True
            elif lo.endswith("ього"):
                x = x[:-4] + "ій"
            elif lo.endswith("ого"):
                x = x[:-3] + "ий"
        out.append(x)
    n = " ".join(out)
    return n[:1].upper() + n[1:]


def sud_rod(n):
    """Назва суду з називного в родовий («Печерський районний суд міста Києва» → «Печерського районного суду міста Києва»)."""
    out, done = [], False
    for x in n.split():
        if not done:
            lo = x.lower()
            if lo == "суд":
                x = x + "у"; done = True
            elif lo.endswith("ій"):
                x = x[:-2] + "ього"
            elif lo.endswith("ий"):
                x = x[:-2] + "ого"
        out.append(x)
    return " ".join(out)


def rezultat(r):
    """Один стандартний результат для фільтра (за органом)."""
    o, v, rz = r["o"], r.get("v", ""), " ".join(r.get("rz") or [])
    if o in ("1дп", "2дп", "3дп"):
        return {"притягнення": "притягнуто до відповідальності", "відмова у притягненні": "відмовлено у притягненні"}.get(v) \
            or ("притягнуто до відповідальності" if "притягнуто" in rz else "відмовлено у притягненні" if "відмовлено" in rz else "інше")
    if o == "ВРП":
        return {"залишено без змін": "рішення ДП залишено без змін", "скасовано": "рішення ДП скасовано",
                "скасовано частково": "рішення ДП скасовано частково", "змінено": "рішення ДП змінено"}.get(v, "інше")
    dv = r.get("dv", "")
    return {"без змін": "рішення ВРП залишено без змін", "скасовано": "рішення ВРП скасовано",
            "скасовано частково": "рішення ВРП скасовано частково", "ухвалу без змін": "ухвалу залишено без змін",
            "ухвалу скасовано": "ухвалу скасовано"}.get(dv, "інше")


def vyd(org, title):
    t = title.lower()
    if org == "ВРП":
        if "залишення без змін" in t: return "залишено без змін"
        if "частков" in t: return "скасовано частково"
        if "скасуванн" in t: return "скасовано"
        if "змін" in t: return "змінено"
        return "інше"
    # змішане рішення («Про притягнення судді А … та відмову у притягненні судді Б») — притягнення (з 1.10; раніше —
    # відмова, бо «відмову» перевірялася першою: 18 таких рішень мали стягнення в наборі 305877d5, але не на вкладці)
    if "притягнен" in bez_vidmovy(t): return "притягнення"
    if "відмов" in t: return "відмова у притягненні"
    return "інше"


def bez_vidmovy(t):
    """Назва без зворотів «відмову у (в) притягненні» — що лишилося «притягнення», те й є притягненням."""
    return re.sub(r"відмов\w*\s+(?:у|в)\s+притягненн\w*", " ", t.lower())


def zmishane(org, title):
    """Рішення ДП і про притягнення одних суддів, і про відмову щодо інших."""
    t = (title or "").lower()
    return org in ("1дп", "2дп", "3дп") and "відмов" in t and "притягнен" in bez_vidmovy(t)


VYPR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ua_vypravlennia.csv")
VYPR_SPYSKY = ("stj", "kv", "rz", "tm")          # поля-списки: значення через «|»
VYPR_ZABORONENI = ("id", "o", "n")


def vypravlennia(p=VYPR):
    """Реєстр виправлень → ({id: підстава} для вилучення, [(id, поле, значення)] для зміни).
    Стовпці: id;dia;pole;znachennia;pidstava;dzherelo;data; dia — vyluchyty або zminyty. Підстава й джерело обов'язкові."""
    vyl, zm = {}, []
    if not p or not os.path.exists(p):
        return vyl, zm
    with open(p, encoding="utf-8-sig") as f:
        riadky = list(csv.DictReader(f, delimiter=";"))
    for k, x in enumerate(riadky, 2):
        i, dia = (x.get("id") or "").strip(), (x.get("dia") or "").strip()
        if not i:
            continue
        if not (x.get("pidstava") or "").strip() or not (x.get("dzherelo") or "").strip():
            sys.exit(f"{os.path.basename(p)}, рядок {k}: немає підстави чи джерела для {i}")
        if dia == "vyluchyty":
            vyl[i] = x["pidstava"].strip()
        elif dia == "zminyty" and (x.get("pole") or "").strip() and x["pole"].strip() not in VYPR_ZABORONENI:
            pole = x["pole"].strip()
            z = (x.get("znachennia") or "").strip()
            zm.append((i, pole, [s.strip() for s in z.split("|") if s.strip()] if pole in VYPR_SPYSKY else z))
        else:
            sys.exit(f"{os.path.basename(p)}, рядок {k}: невідома дія «{dia}» чи заборонене поле для {i}")
    return vyl, zm


def zvirka_z_naboramy(rec, ofits, mezhi):
    """Записи ДП і ВРП без посилання на hcj.gov.ua, які не підтверджуються відкритими даними ВРП → {id: причина}.
    ofits — {номер (nnum): {дати ISO}} з переліків 04ccf0ad і набору 16a4fb23; mezhi — [(з, по)] періоди, які вони охоплюють.
    Запис із датою поза цими періодами не перевіряється (набір ще не оновився); запис із посиланням hcj — теж (прогалини наборів)."""
    out = {}
    for i, r in rec.items():
        if r["o"] not in ("1дп", "2дп", "3дп", "ВРП") or r.get("hcj") or r.get("hcjf"):
            continue
        d = r.get("d") or ""
        if d and not any(a <= d <= b for a, b in mezhi):
            continue
        dd = ofits.get(nnum(r["n"]))
        if not dd:
            out[i] = "номера немає у відкритих даних ВРП"
        elif d not in dd:
            out[i] = "у відкритих даних ВРП цей номер має іншу дату (" + ", ".join(sorted(x for x in dd if x)) + ")"
    return out


def stiahnennia_naboru(onovyty=False):
    """Набір 305877d5 → ({номер рішення ДП (nnum): [(дата ISO, вид)]}, дата оновлення ресурсу); недоступний — (None, "").
    Вид — у словнику вкладки (ua_dodatky.klas): «попередження», «догана», «сувора догана», «подання про звільнення»…"""
    import ua_dodatky as ud
    try:
        path, r = vod.resource("prytiahnennia", "JSON", onovyty)
        d = json.load(open(path, encoding="utf-8-sig"))
    except (Exception, SystemExit) as e:
        print(f"! набір стягнень 305877d5 недоступний ({type(e).__name__}) — стягнення лише з текстів рішень")
        return None, ""
    out = {}
    for x in d:
        n = nnum(vod.pole(x, "Номер рішення"))
        k = ud.klas(vod.pole(x, "Вид дисциплінарного стягнення"))
        if n and k:
            out.setdefault(n, []).append((iso(vod.pole(x, "Дата прийняття рішення")), k))
    return out, (r.get("last_modified") or "")[:10]


def merit(org, title):
    """Рішення по суті щодо судді (а не процесуальне чи щодо прокурора) — за назвою з набору 16a4fb23."""
    t = title.lower()
    if "прокурор" in t:
        return False
    if org == "ВРП":
        return bool(re.match(r"про (залишення без змін|скасування|зміну|часткове скасування)[^.]{0,40}рішення[^.]{0,80}"
                             r"дисциплінарної палати", t))
    return bool(re.match(r"про (притягнення|відмову (у|в) притягнен)", t))


REZ = {"притягнення": "притягнуто до відповідальності", "відмова у притягненні": "відмовлено у притягненні",
       "залишено без змін": "рішення ДП залишено без змін", "скасовано": "рішення ДП скасовано",
       "скасовано частково": "рішення ДП скасовано частково", "змінено": "рішення ДП змінено"}


def kval(q):
    """Пункти ч. 1 ст. 106 з реєстру; пункти, яких у статті немає (пункт іншого акта, помилка розбору), відкидаються."""
    out = []
    for p in [x.strip() for x in (q or "").split(";") if x.strip()]:
        if p in KV:
            out.append(p + " ч. 1 ст. 106")
        else:
            KV_POZA.add(p)
    return out


KV_POZA = set()


def vp_z_lanc(t0, dzh):
    """Назва постанови ВП ВС з предмета реєстру і назви рішення ДП (ВРП) за ланцюжком:
    «Відмову у притягненні» + «Про відмову у притягненні … судді Х суду Ф. А.Б. …» → «Відмова у притягненні судді Х суду Ф. А.Б. до дисциплінарної відповідальності»."""
    pr = re.sub(r"\s+", " ", t0 or "").strip().lower()
    t = dzh.get("t", "")
    if not t or t.endswith("…"):
        return ""
    m = re.search(r"\b(судд(?:і|ю|ів)\s.+?)(?=\s+до\s+дисциплінарної\s+відповідальності|\s+з\s+посади|,?\s+у\s+зв[’']язку|,?\s+на\s+підставі|$)", t)
    if not m:
        return ""
    sud = re.sub(r"^суддю", "судді", m[1])
    sud = re.split(r",?\s+(?:та|і)\s+(?:припинення|закриття)\b|,\s*(?:відмову|відмова|закриття|притягнення|припинення)\b", sud)[0].rstrip(" ,")
    sud = re.sub(r"(судд(?:і|ів)\s+)(?!до\s|з\s|у\s|в\s)([а-яіїєґ])", lambda q: q[1] + q[2].upper(), sud)
    if re.search(r",\s*відряджен\w+\s", sud) and not sud.endswith(")"):
        sud += ","                       # відокремлений зворот «, відрядженої до … суду,» закривається комою
    if not pr or pr.startswith("притягнення"):
        if re.search(r"\bпро\s+відмову\s+у\s+притягненні", t, re.I) and not pr:
            return f"Відмова у притягненні {sud} до дисциплінарної відповідальності"
        return f"Притягнення {sud} до дисциплінарної відповідальності"
    if pr.startswith(("відмову у притягненні", "відмова у притягненні")):
        return f"Відмова у притягненні {sud} до дисциплінарної відповідальності"
    if pr.startswith(("звільнення", "переведення", "тимчасове відсторонення")):
        return f"{t0.strip()[:1].upper()}{t0.strip()[1:]} {sud}"
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reiestr", default=os.path.join(HERE, "Реєстр_рішень_ВРП.csv"))
    ap.add_argument("--vpvs", required=True, help="Реєстр_постанов_ВП_ВС.csv")
    ap.add_argument("--vpvs-teksty", default="", help="тека з текстами постанов (edrsr.py texts), для ланцюжків")
    ap.add_argument("--utochnennia", default="", help="CSV: id;pole;znachennia — ручні уточнення")
    ap.add_argument("--poperedni", default="", help="попередній ua/dani.json: ланцюжки ВРП → ВП ВС для постанов без тексту")
    ap.add_argument("--dodatky", default="", help="ua/dodatky.json: stj, poz, rez за id запису")
    ap.add_argument("--bez-naboru", action="store_true", help="не додавати рішень, яких немає в реєстрі, з набору 16a4fb23")
    ap.add_argument("--out", required=True)
    ap.add_argument("--onovyty", action="store_true", help="наново завантажити набори data.gov.ua")
    ap.add_argument("--vypravlennia", default=VYPR, help="реєстр виправлень (типово ua_vypravlennia.csv поруч зі скриптом)")
    ap.add_argument("--bez-stiahnen-naboru", action="store_true", help="не брати стягнення з набору 305877d5")
    a = ap.parse_args()
    na = types.SimpleNamespace(onovyty=a.onovyty)

    reg = list(csv.DictReader(open(a.reiestr, encoding="utf-8-sig")))
    vyl, zminy = vypravlennia(a.vypravlennia)
    vyl_zastosovano = []
    # повні назви й посилання: переліки 2017–2024 і набір рішень з 23.11.2023
    xl = {}
    for x in vod.xlsx_lists(na, single=False):
        d = x.get("date")
        d = d.strftime("%Y-%m-%d") if hasattr(d, "strftime") else str(d or "")[:10]
        xl[(nnum(x.get("number")), d)] = x
    js = {}
    nabir = vod.load_json(na)
    nabir_do = max((x["day"] for x in nabir), default="")      # останній день голосувань у наборі 16a4fb23
    for x in nabir:
        k = (nnum(x["decisionNum"]), x["day"])
        if len(x.get("title") or "") > len((js.get(k) or {}).get("title") or ""):
            js[k] = x
    js_num = {}                                                 # той самий набір за номером — файли texts (день буває порожнім)
    for x in nabir:
        js_num.setdefault(nnum(x["decisionNum"]), []).append(x)

    def hcj_faily(n, d, od):
        """Файли акта на hcj.gov.ua з набору 16a4fb23: дата — з назви файла («2764_23.09.2024.docx»)."""
        out = []
        for x in js_num.get(n, []):
            for f in x.get("texts") or []:
                if ("_od" in f) != od or f in out:
                    continue
                m = re.match(r"\d+_(\d{2}\.\d{2}\.\d{4})", f)
                if (m and iso(m[1]) == d) or (not d and not m and len(js_num[n]) == 1):
                    out.append(f)
        return out

    surnames = set()      # прізвища з назв файлів — для перевірки знеособлення
    for x in reg:
        m = re.match(r"\d+_\d{2}\.\d{2}\.\d{4}_(?:od_)?(.+?)(?:\.\w+)?$", x.get("title") or "")
        if m:
            for w in re.findall(rf"[{U}][{L}]{{3,}}", m[1]):
                if w not in ("Про", "Рішення", "Окрема", "Думка", "Залишення", "Скасування", "Зміна"):
                    surnames.add(w)

    rec, dumky, skip = {}, [], {"прокурори": 0, "без органу": 0}
    for x in reg:
        f = (x.get("folder") or "").lower()
        if "прокурор" in f:
            skip["прокурори"] += 1
            continue
        if "окремі думки" in f:
            dumky.append(x)
            continue
        org = x["org"] if x["org"] in ("1дп", "2дп", "3дп", "ВРП") else ""
        if not org:        # орган не зазначено — за номером рішення
            m = re.search(r"/([123]дп|0)/", x.get("number") or "")
            org = ("ВРП" if m[1] == "0" else m[1]) if m else ""
        if not org:
            skip["без органу"] += 1
            continue
        d = iso(x["date"])
        n = nnum(x["number"])
        xx, jj = xl.get((n, d)) or {}, js.get((n, d)) or {}
        titles = [x.get("about") or "", str(xx.get("title") or ""), jj.get("title") or ""]
        full = max(titles, key=len).strip()
        cut = full and not re.search(rf"(відповідальності|провадження|справи|рішення|нього|неї|них|суду|\)|[{U}]\.\s?[{U}]\.)\s*\.?$", full)
        title = anon(re.sub(r"\s+", " ", full)) + ("…" if cut else "")
        title = re.sub(r",?\s*скаржни\w*\b.*$", "", title)          # імен скаржників у назві не буває
        if title.startswith("Про засідання"):           # назва з порядку денного — замінюємо описом рішення
            sj = re.search(rf"суддя ([{U}]\. [{U}]\.[{U}]\.)", title)
            kh = f"судді {sj[1]} " if sj else "судді "
            title = (f"Про притягнення {kh}до дисциплінарної відповідальності" if "притягнуто" in (x.get("result") or "")
                     else f"Рішення щодо {kh.strip()}")
        if not full:
            title = f"Рішення: {ORG[org]}, № {x['number']}"
        r = {
            "id": f"{org}:{x['number']}", "o": org, "d": d, "n": x["number"], "t": title,
            "s": sud_naz(sud_iz(anon(full))) if org != "ВРП" else "",
            "v": vyd(org, full), "rz": list(dict.fromkeys(re.sub(r"^ВРП:\s*", "", p.strip()) for p in (x.get("result") or "").split(";") if p.strip())),
            "kv": kval(x.get("qual_106")), "tm": (x.get("topics") or "").split(),
            # посилання на hcj.gov.ua: стовпці реєстру (hcj, hcj_file), інакше — переліки 2017–2024
            "hcj": x.get("hcj") or str(xx.get("url") or ""),
            "hcjf": x.get("hcj_file") or str(xx.get("link") or ""),
            "od": [], "_full": full,
        }
        if org == "ВРП":
            m = NUMRX.search(" ".join(titles))
            r["_dp"] = m[1] if m and "дп" in m[1] else ""
            r["s"] = sud_naz(sud_iz(anon(full)))
        r["zm"] = 1 if zmishane(org, full) else ""
        if r["id"] in vyl:         # реєстр виправлень: хибний запис (палата чи номер не ті) — не публікується
            vyl_zastosovano.append(r["id"])
            continue
        if r["id"] not in rec:     # дублікат номера в реєстрі — лишаємо перший запис
            rec[r["id"]] = r
    # рішення по суті з набору 16a4fb23, яких немає в реєстрі (нові після останнього поповнення або пропущені)
    z_naboru = 0
    if not a.bez_naboru:
        v_reiestri = {nnum(r["n"]) for r in rec.values()} | {nnum(x["number"]) for x in reg}
        for x in nabir:
            t0 = re.sub(r"\s+", " ", x.get("title") or "").strip()
            org = (x.get("org") or "").lower() if x.get("org") != "ВРП" else "ВРП"
            n = nnum(x["decisionNum"])
            if org not in ORG or org == "ВП ВС" or n in v_reiestri or not merit(org, t0):
                continue
            if f"/{'0' if org == 'ВРП' else org}/" not in x["decisionNum"]:     # номер суперечить органу — помилка набору
                skip["номер не відповідає органу"] = skip.get("номер не відповідає органу", 0) + 1
                continue
            v_reiestri.add(n)
            fl = [f for f in (x.get("texts") or []) if "_od" not in f]
            r = {"id": f"{org}:{x['decisionNum']}", "o": org, "d": x["day"], "n": x["decisionNum"],
                 "t": anon(t0), "s": sud_naz(sud_iz(anon(t0))), "v": vyd(org, t0), "rz": [REZ.get(vyd(org, t0), "")] if REZ.get(vyd(org, t0)) else [],
                 "kv": [], "tm": [], "hcj": "", "hcjf": HCJF + fl[0] if fl else "",
                 "od": [], "_full": t0, "zm": 1 if zmishane(org, t0) else ""}
            if org == "ВРП":
                m = NUMRX.search(t0)
                r["_dp"] = m[1] if m and "дп" in m[1] else ""
            if r["id"] in vyl:
                vyl_zastosovano.append(r["id"])
                continue
            rec[r["id"]] = r
            z_naboru += 1

    # звірка з відкритими даними ВРП: запис без посилання hcj.gov.ua, якого набори не підтверджують, — у карантин
    ofits, xl_d, js_d = {}, [], []
    for (n, d) in xl:
        ofits.setdefault(n, set()).add(d)
        if d:
            xl_d.append(d)
    for x in nabir:
        ofits.setdefault(nnum(x["decisionNum"]), set()).add(x["day"])
        if x["day"]:
            js_d.append(x["day"])
    mezhi = [(min(m), max(m)) for m in (xl_d, js_d) if m]
    karantyn = zvirka_z_naboramy(rec, ofits, mezhi)
    for i in karantyn:
        del rec[i]

    # окремі думки — до основного рішення (за номером)
    by_num = {}
    for r in rec.values():
        by_num.setdefault(nnum(r["n"]), []).append(r)
    od_lost = 0
    for x in dumky:
        cand = by_num.get(nnum(x["number"])) or []
        m = re.match(r"\d+_(\d{2}\.\d{2}\.\d{4})_", x.get("title") or "")
        if m and len(cand) > 1:
            cand = [c for c in cand if c["d"] == iso(m[1])] or cand
        if cand and x.get("id"):
            cand[0]["od"].append(f"https://drive.google.com/file/d/{x['id']}/view")
        else:
            od_lost += 1
    # окремі думки на сайті — лише файли набору на hcj.gov.ua (попередній крок лише перевіряє, що думку прив’язано)
    # ua_okremi_dumky.csv — посилання, звірені зі сторінками рішень на hcj.gov.ua (порожнє od — думки на сторінці немає);
    # для інших записів — файли «…_od…» з набору 16a4fb23 (окремі думки лежать у …/files/field/, а не …/field/file/)
    zvireni = {}
    p_od = os.path.join(HERE, "ua_okremi_dumky.csv")
    if os.path.exists(p_od):
        for x in csv.DictReader(open(p_od, encoding="utf-8-sig"), delimiter=";"):
            zvireni[x["id"]] = (x.get("od") or "").split()
    od_hcj = 0
    for r in rec.values():
        if r["id"] in zvireni:
            r["od"] = zvireni[r["id"]]
        else:
            r["od"] = [HCJ_OD + x for x in hcj_faily(nnum(r["n"]), r["d"], od=True)]
        od_hcj += bool(r["od"])

    # ланцюжки ДП → ВРП
    dp_by_num = {nnum(r["n"]): r for r in rec.values() if r["o"] != "ВРП"}
    chains_dp = 0
    for r in rec.values():
        if r["o"] == "ВРП" and r.get("_dp"):
            dp = dp_by_num.get(nnum(r["_dp"]))
            r["dp"] = dp["id"] if dp else ""
            r["dpn"] = r["_dp"]
            if dp:
                dp.setdefault("vrp", []).append(r["id"])
                chains_dp += 1

    # постанови ВП ВС
    vp = list(csv.DictReader(open(a.vpvs, encoding="utf-8-sig")))
    teksty = {}
    if a.vpvs_teksty:
        for p in glob.glob(os.path.join(a.vpvs_teksty, "*.txt")):
            m = re.search(r"(\d{6,})", os.path.basename(p))
            if m:
                teksty[m[1]] = open(p, encoding="utf-8", errors="ignore").read()
    prev = {}
    if a.poperedni and os.path.exists(a.poperedni):
        prev = {r["id"]: r for r in json.load(open(a.poperedni, encoding="utf-8")).get("rishennia", [])}
    z_poperednogo = 0
    vrp_by_num = {nnum(r["n"]): r for r in rec.values() if r["o"] == "ВРП"}
    dp_any = {nnum(r["n"]): r for r in rec.values() if r["o"] != "ВРП"}
    chains_vp = 0
    for x in vp:
        d = iso(x["date"])
        r = {"id": f"ВП ВС:{x['case']}:{d}", "o": "ВП ВС", "d": d, "n": x["case"], "pr": x.get("provadzhennia") or "",
             "t": anon(re.sub(r"\s+", " ", (x.get("subject") or "").strip())),
             "v": "постанова", "rz": [p.strip() for p in (x.get("result") or "").split(";") if p.strip()],
             "dv": x.get("dolia_vrp") or "", "tm": (x.get("topics") or "").split(), "kv": [],
             "edrsr": f"https://reyestr.court.gov.ua/Review/{x['edrsr']}" if x.get("edrsr") else "", "od": []}
        r["t"] = r["t"][:1].upper() + r["t"][1:]
        if r["id"] in vyl:         # реєстр виправлень: дубль постанови (номер провадження як окрема справа тощо)
            vyl_zastosovano.append(r["id"])
            continue
        txt = teksty.get(x.get("edrsr") or "", "")
        if txt:
            head = re.sub(r"\s+", " ", txt[:20000])
            nums = [m[1] for m in re.finditer(r"№\s*(\d{1,5}/0/15-\d{2})", head)]
            for n in nums:
                v = vrp_by_num.get(nnum(n))
                if v:
                    r["vrp"] = v["id"]; v["vp"] = r["id"]; chains_vp += 1
                    break
            else:
                dps = [m[1] for m in re.finditer(r"№\s*(\d{1,5}/[123]дп/15-\d{2})", head)]
                for n in dps:
                    v = dp_any.get(nnum(n))
                    if v:
                        r["dpx"] = v["id"]; v.setdefault("vpx", []).append(r["id"]); break
        elif prev.get(r["id"]):      # тексту в цьому запуску немає — ланцюжок із попереднього файлу
            old = prev[r["id"]]
            if old.get("vrp") in rec:
                r["vrp"] = old["vrp"]; rec[old["vrp"]]["vp"] = r["id"]; chains_vp += 1; z_poperednogo += 1
            elif old.get("dpx") in rec:
                r["dpx"] = old["dpx"]; rec[old["dpx"]].setdefault("vpx", []).append(r["id"]); z_poperednogo += 1
        rec[r["id"]] = r

    # ручні уточнення
    if a.utochnennia and os.path.exists(a.utochnennia):
        for u in csv.DictReader(open(a.utochnennia, encoding="utf-8-sig"), delimiter=";"):
            if u["id"] in rec:
                rec[u["id"]][u["pole"]] = u["znachennia"]

    # доповнення: стягнення, позиції ВП ВС, короткий зміст
    v_z_nazvy = 0
    if a.dodatky and os.path.exists(a.dodatky):
        for i, x in json.load(open(a.dodatky, encoding="utf-8")).items():
            if i in rec:
                for k in ("stj", "poz", "rez"):
                    if x.get(k):
                        rec[i][k] = x[k]
                if x.get("kv") and rec[i]["o"] != "ВП ВС":     # кваліфікація, за якою відкривалася справа (з тексту рішення)
                    rec[i]["kv"] = [p + " ч. 1 ст. 106" for p in x["kv"] if p in KV]
                if x.get("dpn") and rec[i]["o"] == "ВРП" and not rec[i].get("dp"):     # ДП з тексту рішення ВРП
                    dpr = next((q for q in rec.values() if q["o"] in ("1дп", "2дп", "3дп") and nnum(q["n"]) == nnum(x["dpn"])), None)
                    if dpr:
                        rec[i]["dp"] = dpr["id"]; rec[i]["dpn"] = x["dpn"]
                        dpr.setdefault("vrp", [])
                        if i not in dpr["vrp"]:
                            dpr["vrp"].append(i)
                if x.get("t") and rec[i]["o"] != "ВП ВС":       # повна назва з тексту рішення (знеособлена)
                    rec[i]["t"] = x["t"]
                    sd = sud_naz(sud_iz(x["t"]))
                    if sd:
                        rec[i]["s"] = sd
                    nv = vyd(rec[i]["o"], x["t"])          # вид — за уточненою назвою (ВРП:2494/0/15-24 лишався «інше»)
                    if nv != "інше" and nv != rec[i].get("v"):
                        rec[i]["v"] = nv
                        v_z_nazvy += 1
                    rec[i]["zm"] = 1 if zmishane(rec[i]["o"], x["t"]) else ""

    # стягнення рішень ДП — з офіційного набору 305877d5 (текст рішення — запасне джерело, якщо в наборі номера немає)
    stj_nab, stj_nab_data = (None, "") if a.bez_stiahnen_naboru else stiahnennia_naboru(a.onovyty)
    stj_z = {"zapovneno": 0, "zamineno": 0, "vyd": 0, "insha_data": 0}
    if stj_nab:
        for r in rec.values():
            if r["o"] not in ("1дп", "2дп", "3дп"):
                continue
            zz = stj_nab.get(nnum(r["n"]))
            if not zz:
                continue
            if r.get("d") and all(d and d != r["d"] for d, _ in zz):
                stj_z["insha_data"] += 1
                continue
            ofs = list(dict.fromkeys(k for _, k in zz))
            if set(ofs) != set(r.get("stj") or []):
                stj_z["zamineno" if r.get("stj") else "zapovneno"] += 1
                r["stj"] = ofs
            if r.get("v") != "притягнення":       # набір фіксує стягнення — рішення про притягнення (хоча б щодо одного судді)
                r["v"] = "притягнення"
                stj_z["vyd"] += 1
                if "відмов" in r.get("t", "").lower():
                    r["zm"] = 1
    for r in rec.values():          # ВРП залишила рішення ДП без змін — те саме стягнення
        if r["o"] == "ВРП" and not r.get("stj") and r.get("v") == "залишено без змін" and rec.get(r.get("dp") or "", {}).get("stj"):
            r["stj"] = rec[r["dp"]]["stj"]

    # ВРП без назви в тексті, назва обрізана — складаємо з рішення ДП за ланцюжком
    ROD = {"1дп": "Першої", "2дп": "Другої", "3дп": "Третьої"}
    DIIA = {"залишено без змін": "Про залишення без змін", "скасовано": "Про скасування",
            "скасовано частково": "Про часткове скасування", "zm": ""}
    MIS_R = {v: k for k, v in MIS.items()}
    tit_dp = 0
    for r in rec.values():
        dp = rec.get(r.get("dp") or "")
        if r["o"] != "ВРП" or not r["t"].endswith("…") or not dp or not dp.get("t", "").startswith("Про "):
            continue
        dia = {"змінено": "Про зміну"}.get(r.get("v"), DIIA.get(r.get("v"), ""))
        if not dia or dp["t"].endswith("…"):
            continue
        y, m_, dd = dp["d"].split("-")
        r["t"] = (f"{dia} рішення {ROD[dp['o']]} Дисциплінарної палати Вищої ради правосуддя від {int(dd)} {MIS_R[int(m_)]} {y} року "
                  f"№ {dp['n']} п{dp['t'][1:]}")
        tit_dp += 1

    # реєстр виправлень: зміна поля (після доповнень — остаточне значення)
    zmineno = []
    for i, pole, z in zminy:
        if i in rec:
            rec[i][pole] = z
            zmineno.append(f"{i}.{pole}")

    for r in rec.values():
        r["rs"] = rezultat(r)

    # назви постанов ВП ВС: суд і область з великої літери, «особа_1» → суддя з рішення ВРП чи ДП за ланцюжком
    sudy_rod = set()
    sp0 = os.path.join(HERE, "Суди_ЄДР.csv")
    if os.path.exists(sp0):
        for x in csv.DictReader(open(sp0, encoding="utf-8-sig"), delimiter=";"):
            nz = x["назва"].strip()
            if nz and not any(w.isupper() and len(w) > 3 for w in nz.split()):   # назви великими літерами — пропустити
                sudy_rod.add(sud_rod(nz))
    for r in rec.values():
        if r["o"] != "ВП ВС" and r.get("t"):
            g = sud_iz(r["t"])
            if g:
                sudy_rod.add(g[:1].upper() + g[1:])
    sudy_rod = sorted(sudy_rod, key=len, reverse=True)
    vp_tit = 0
    for r in rec.values():
        if r["o"] != "ВП ВС":
            continue
        t0 = r.get("t", "")
        dzh = rec.get(r.get("vrp") or "") or rec.get(r.get("dpx") or "")
        if dzh and dzh.get("dp") and rec.get(dzh["dp"]):
            dzh = rec[dzh["dp"]]           # у рішенні ДП суддя названий напевно
        t0 = t0.replace("`", "’").replace("'", "’")
        # у реєстрі предмет інколи малими літерами: «… м. львова радченка в. є. до …» → «… Р. В.Є. до …» (крім «в.о.»)
        t0 = re.sub(r"(?<![\w’-])([а-яіїєґ][а-яіїєґ’-]{2,})\s+([а-яіїєґ])\.\s?([а-яіїєґ])\.(?![\w])",
                    lambda m: m[0] if (m[2] + m[3]) == "во" else f"{m[1][0].upper()}. {m[2].upper()}.{m[3].upper()}.", t0)
        t0 = re.sub(r"(районного|міського|міськрайонного|окружного|апеляційного)(суду)", r"\1 \2", t0)
        t0 = re.sub(r"(суду)(?=[а-яіїєґ])", r"\1 ", t0)
        t0 = re.sub(r"(ської|цької|зької|ької)(області)", r"\1 \2", t0)
        t0 = re.sub(r"\bдо(дисциплінарної)", r"до \1", t0)
        t0 = re.sub(r"\bсудді(?!в\b|вськ)(?=[а-яіїєґ])", "судді ", t0)
        t0 = re.sub(r"(маріуполя|києва|одеси|харкова|львова|дніпра)(?=[а-яіїєґ])", r"\1 ", t0)
        for g in sudy_rod:                  # усі згадки судів, від найдовших назв
            g = g.replace("'", "’")
            if g.lower() in t0.lower() and g not in t0:
                t0 = re.sub(r"(?<![\w’-])" + re.escape(g), g.replace("\\", "\\\\"), t0, flags=re.I)
        # що лишилося малими: суд після «судді», область, місто
        t0 = re.sub(r"(судд(?:і|ів)\s+)(?!до\s|з\s|у\s|в\s)([а-яіїєґ])", lambda m: m[1] + m[2].upper(), t0)
        t0 = re.sub(r"\b([а-яіїєґ][а-яіїєґ’-]+(?:ської|цької|зької|ької))(\s+області)", lambda m: m[1][:1].upper() + m[1][1:] + m[2], t0)
        t0 = re.sub(r"(міста\s+)([а-яіїєґ])", lambda m: m[1] + m[2].upper(), t0)
        if dzh and len(re.findall(r"особа_\d+", t0, re.I)) == 1:
            m = re.search(rf"\bсудд(?:і|ю)\s+.+?\s([{U}]\.\s(?:\([{U}]\.\)\s)?[{U}]\.[{U}]\.)", dzh["t"])
            if m:
                t0 = re.sub(r"особа_\d+", m[1], t0, flags=re.I)
        t0 = re.sub(rf"\bсудді(?=[{U}])", "судді ", t0)
        t0 = re.sub(rf"(області|суду)(?=[{U}])", r"\1 ", t0)
        t0 = re.sub(r"(особа_\d+)(?=[а-яіїєґ])", r"\1 ", t0)
        t0 = re.sub(rf"([а-яіїєґ])([{U}]\.)", r"\1 \2", t0)
        t0 = re.sub(r"(\bм\.\s+)([а-яіїєґ])", lambda m: m[1] + m[2].upper(), t0)
        t0 = re.sub(r"\s*\bособа_\d+(?:,\s*особа_\d+)*", "", t0, flags=re.I)
        t0 = re.sub(r"\b(?:його|її|їх),\s+(?=судд)", "", t0)            # «Притягнення його, судді …» → «Притягнення судді …»
        t0 = re.sub(r"\s+,", ",", t0)
        t0 = re.sub(rf"([{U}]\.[{U}]\.),\s+(до\s+дисциплінарної)", r"\1 \2", t0)   # суддю не встановлено за ланцюжком — без позначки
        if dzh and not re.search(r"\bсуд(?:у|ів)\b", t0):     # у реєстрі лише предмет («Відмову у притягненні») — суддя й суд з ланцюжка
            t1 = vp_z_lanc(t0, dzh)
            if t1:
                t0 = t1
        if t0 and t0 != r.get("t"):
            r["t"] = t0; vp_tit += 1
        if not r.get("s") and dzh and dzh.get("s"):
            r["s"] = dzh["s"]

    # повна історія справи: усі пов'язані рішення (ДП → ВРП → ВП ВС → ВРП повторно → …)
    par = {}
    def kor(x):
        while par.setdefault(x, x) != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    for r in rec.values():
        for k in ("dp", "vp", "dpx", "vrp", "vpx"):
            v = r.get(k)
            for j in (v if isinstance(v, list) else [v] if v else []):
                if j in rec:
                    par[kor(r["id"])] = kor(j)
    for r in prev.values():          # зв'язки, встановлені раніше (з текстів, яких у цьому запуску немає)
        ids = [i for i in r.get("lan") or [] if i in rec]
        for i in ids[1:]:
            par[kor(i)] = kor(ids[0])
    grupy = {}
    for i in rec:
        grupy.setdefault(kor(i), []).append(i)
    povt = 0
    for ids in grupy.values():
        if len(ids) < 2:
            continue
        ids.sort(key=lambda i: (rec[i].get("d", ""), {"1дп": 0, "2дп": 0, "3дп": 0, "ВРП": 1, "ВП ВС": 2}[rec[i]["o"]]))
        skas = [rec[i]["d"] for i in ids if rec[i]["o"] == "ВП ВС" and str(rec[i].get("dv", "")).startswith(("скасовано", "ухвалу скасовано"))]
        p = any(rec[i]["o"] == "ВРП" and rec[i].get("d", "") > min(skas) for i in ids) if skas else False
        povt += p
        for i in ids:
            rec[i]["lan"] = ids
            if p:
                rec[i]["povt"] = 1

    # дата додавання на вкладку (поле «a», з 12.12.2026; для порядку «Спершу останні додані»): береться з попереднього
    # файлу; запис, якого в попередньому файлі не було, отримує сьогоднішню дату; записи, що були на вкладці до 12.12.2026, — без поля
    if prev:
        sohodni = dt.date.today().isoformat()
        for r in rec.values():
            p = prev.get(r["id"])
            if p is None:
                r["a"] = sohodni
            elif p.get("a"):
                r["a"] = p["a"]

    out = []
    for r in sorted(rec.values(), key=lambda r: (r["d"], r["id"]), reverse=True):
        for k in [k for k in r if k.startswith("_")]:
            del r[k]
        for k in [k for k, v in r.items() if v in ("", [], None)]:
            del r[k]
        out.append(r)

    # перевірка знеособлення: жодного «Прізвище І.Б.» і жодного прізвища з назв файлів
    blob = json.dumps(out, ensure_ascii=False)
    sp = os.path.join(HERE, "Суди_ЄДР.csv")
    sudy = " ".join(r["назва"] for r in csv.DictReader(open(sp, encoding="utf-8-sig"), delimiter=";")) if os.path.exists(sp) else ""
    sudw = set(re.findall(rf"[{L}{U}]+", sudy.lower()))       # слова з назв судів і населених пунктів
    # уже знеособлені «Л. О.А.», «Г. (К.) І.В.», «Т.О. П.» прибираємо, решту «Слово І.Б.» вважаємо прізвищем
    rest = re.sub(rf"(?<![{U}{L}])[{U}]\. (?:\([{U}]\.\) )?[{U}]\.[{U}]\.|[{U}]\.[{U}]\. [{U}]\.(?![{L}])", "▪", blob)
    hits = [m[0] for m in NAME.finditer(rest) if m[1].lower() not in sudw] + [m[0] for m in FULL.finditer(rest)]
    for r in out:      # прізвище з ініціалами малими літерами («радченка в. є.») у назвах
        for m in re.finditer(r"(?<![\w’-])([а-яіїєґ][а-яіїєґ’-]{2,})\s+([а-яіїєґ])\.\s?([а-яіїєґ])\.(?![\w])", r.get("t", "")):
            if (m[2] + m[3]) != "во":
                hits.append(m[0])
    sur_hits = sorted(s for s in surnames if s.lower() not in sudw and re.search(rf"(?<![{U}{L}]){re.escape(s)}(?![{L}])", blob))
    if hits or sur_hits:
        sys.exit(f"Знеособлення не пройшло перевірку: «Прізвище І.Б.» — {hits[:5]}; прізвища з назв файлів — {sur_hits[:10]}")

    meta = {"onovleno": dt.date.today().isoformat(), "temy": TEMY, "orhany": ORG, "kvalifikatsii": KV,
            "kilkist": {o: sum(1 for r in out if r["o"] == o) for o in ORG},
            "dzherela": "Реєстр рішень ВРП; переліки актів ВРП 2017–2024 і рішення ВРП з 23.11.2023 (data.gov.ua); "
                        "стягнення — набір «Притягнення до дисциплінарної відповідальності» (data.gov.ua); реєстр постанов ВП ВС; ЄДРСР",
            "nabir": nabir_do}
    if stj_nab_data:
        meta["nabir_stiahnen"] = stj_nab_data
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "rishennia": out}, f, ensure_ascii=False, separators=(",", ":"))
    nevzhyti = sorted(set(vyl) - set(vyl_zastosovano))
    print(f"реєстр виправлень: вилучено {len(set(vyl_zastosovano))} {sorted(set(vyl_zastosovano))}; змінено {zmineno}"
          + (f"; записів для вилучення вже немає: {nevzhyti}" if nevzhyti else "")
          + f"; змішаних рішень ДП: {sum(1 for r in out if r.get('zm'))}; вид за уточненою назвою: {v_z_nazvy}; "
          + (f"стягнення з набору 305877d5 (оновлено {stj_nab_data}): заповнено {stj_z['zapovneno']}, замінено {stj_z['zamineno']}, "
             f"вид «притягнення» за набором {stj_z['vyd']}, номер з іншою датою {stj_z['insha_data']}" if stj_nab else "стягнення з набору 305877d5 не взято"))
    print(f"карантин (немає у відкритих даних ВРП і посилання hcj.gov.ua): {len(karantyn)}"
          + "".join(f"; {i} — {p}" for i, p in sorted(karantyn.items())))
    print(f"записів: {len(out)} {meta['kilkist']}; пропущено: {skip}; окремих думок без основного рішення: {od_lost}; окремі думки з hcj.gov.ua: {od_hcj} рішень; "
          f"ланцюжки ДП→ВРП: {chains_dp}; ВРП→ВП ВС: {chains_vp}; ланцюжків ВП ВС з попереднього файлу: {z_poperednogo}; "
          f"з посиланням hcj.gov.ua: {sum(1 for r in out if r.get('hcj') or r.get('hcjf'))}; додано з набору 16a4fb23: {z_naboru}; "
          f"назв ВП ВС уточнено: {vp_tit}; справ із повторним розглядом після скасування ВП ВС: {povt}; назв ВРП, складених за рішенням ДП: {tit_dp}; обрізаних назв: {sum(1 for r in out if r.get('t', '').endswith('…'))}")
    if KV_POZA:
        print(f"! у реєстрі є пункти, яких немає в ч. 1 ст. 106 (відкинуто): {sorted(KV_POZA)}")


if __name__ == "__main__":
    main()
