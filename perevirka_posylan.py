#!/usr/bin/env python3
"""perevirka_posylan.py — чи правильні реквізити судових рішень у готовому документі: номер справи, дата, склад суду. Версія 1.8.0 (26.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 409, 467, 473, 483, 485–487, 490. Перевіряє кожне посилання на ЄДРСР (reyestr.court.gov.ua/Review/<номер>) за
метаданими реєстру й шапкою тексту і знаходить справи, які таблиця позицій велить не цитувати. Документа не змінює.

  python3 -I perevirka_posylan.py --dokument analiz.docx [інший.md таблиця.xlsx] [--tablytsia kalendar.xlsx] [--teka posylannia_dani] [--out posylannia] [--bez-aktiv]
  python3 -I perevirka_posylan.py --dokument analiz.docx --in vybirka.tsv --dir texts        # готова вибірка edrsr_vybirka.py doc і texts

  --dokument   DOCX (зокрема виноски й таблиці), XLSX, MD, TXT, HTML; документ чи таблицю Claude спершу експортувати
  --bez-aktiv  не завантажувати переліку всіх актів справ (з ним видно, чи немає того самого дня іншого акта; перший запуск — до кількох хвилин)
  --tablytsia  таблиця з аркушами «Не цитувати …» (стовпці «Справа №», «Дата», «Чим замінено»), напр. «Календар норм і практики ВС»
Результат: <out>.md (звіт), <out>.tsv (рядок на кожне посилання) і той самий звіт у консолі.

Звідки беруться реквізити документа. З тексту самого посилання («палата, 19.11.2026, № 160/36716/25»); у таблиці — зі стовпців
«Справа №», «Дата», «Склад суду» того самого рядка; якщо номера там немає — з абзацу чи рядка, де стоїть посилання (тоді
перевіряється лише, чи названо в ньому номер і дату цього рішення).

Склад суду — лише для рішень Верховного Суду, за шапкою тексту: Велика Палата, об'єднана палата, палата, колегія. «Колегія суддів
першої палати» (підрозділ касаційного суду) і «колегія суддів Першої судової палати» КЦС і ККС — це колегія. Якщо в шапці названо
колегію, але суддів більше п'яти, справу передано «на розгляд судової палати» і далі мотиви викладає «судова палата», — це палата
(так записано, напр., № 520/2941/24 від 27.02.2025); якщо цього в тексті немає — «колегія?», склад звірити вручну.

З 1.1.0 (№ 467): номери порівнюються без різниці між схожими літерами («990SCGC/20/24» — у реєстрі частина літер кирилична), впізнаються
номери «2а-19248/11/2670», «852/2а-1/19»; склад суду шукається й поруч із посиланням («палата, № …», «№ … (31.03.2021), палата»), а якщо
його названо біля цієї справи деінде в документі, повторні згадки не позначаються. Склад із сусідніх слів лише знімає позначку
«не названо»: розбіжність за ним не встановлюється, бо слово «палата» поруч може стосуватися іншої постанови.

З 1.2.0 (зовнішній аудит 26.12.2026, № 1): коли поруч названо кілька справ, дата звіряється лише та, що стоїть біля номера цієї справи
(«№ А від … та № Б від …», «від … у справі № А», перелік номерів і стільки ж дат у тому самому порядку); раніше «збіг» давала й дата
сусідньої справи. Не видно, котрої справи дата, — «увага». Номер у посиланні, а дата одразу після нього — звіряється й вона.

З 1.3.0 (зовнішній аудит, другий раунд, № 1): одна дата належить кільком справам лише в їх переліку («у справах № А, № Б від …»), а не через
межу речення; і за одного номера «збіг» дає лише дата біля нього («№ … від …», «від … у справі № …») або така, що зі слів поруч є
датою рішення. «№ А від 01.01.2026. Заяву подано 02.01.2026» — звіряється 01.01.2026. Роль дати не зрозуміла — «увага».
Так само «увага», коли посилання стоїть одразу після номера іншої справи, ніж та, на рішення в якій воно веде (переставлені адреси).

З 1.4.0 (третій раунд): коли поруч дати кількох актів тієї самої справи («рішення від … (тут), ухвала від … (тут)»), звіряється та, біля якої
стоїть саме це посилання; не видно, біля котрої (напр., посилання в окремій клітинці таблиці), — «увага». «Ухвалою … розглянуто заяву
від …» — дата заяви, а не ухвали.

З 1.5.0 не є датою акта справи: дата біля номера без «/» («постанова № 1046 від …»), дата постанови, «від якої відступлено», і «на <дата>».

З 1.6.0 (четвертий раунд): дату перед «у справі № …» теж зіставлено з найближчою назвою документа — заяви, скарги, податкового
повідомлення-рішення, рішення органу; раніша дата ухвали з того самого речення не губиться. Посилання без власної дати, коли дату
названо біля іншої згадки: інший вид акта — «увага», повторений номер справи — «збіг» із приміткою.

З 1.7.0 (п'ятий раунд): коли посиланням є сам номер справи, дата перед ним («ухвала від … у справі [№ …]») і в рядку таблиці звіряється так
само, як після нього.

З 1.8.0 (шостий раунд, системна перевірка) дату підтверджує лише пряма ознака судового акта, а не брак ознак іншого документа. Між назвою акта
(постанова, рішення, ухвала, вирок …) і датою можуть стояти тільки назва суду, номер справи й процесуальні слова (CH_AKT); інше слово означає, що
дата — не цього акта. Назви інших документів і органів тому не перелічуються. Одне правило (rol_daty) читає речення, дужки, переліки й заголовки
стовпців. Звіряється і вид акта: «рішення» в документі, а за реєстром — ухвала; посилання на ухвалу чи окрему думку, про яку документ не каже, —
«увага». Ближча до посилання дата нерозпізнаного акта не дає дальшій даті «збігу». «№ 1942/0/15-26» — не номер справи. У .tsv: zvireno — що саме
підтверджено («номер, дата, вид акта», «номер, дата», «лише номер»), dokaz — чиєю датою прийнято кожну дату поруч.

«Збіг» зі «zvireno: лише номер» не підтверджує, котрого саме рішення в справі посилання: у справі зазвичай близько десяти актів.

Що означає позначка:
  РОЗБІЖНІСТЬ     номер, дата чи склад суду в документі інші, ніж у реєстрі;
  НЕ ЦИТУВАТИ     рішення (справа й дата) є на аркуші «Не цитувати»; збіг лише за справою — «увага»: у справі може бути інше, чинне рішення;
  увага           номера чи дати рішення немає в абзаці, чия дата — не видно, вид акта інший, або рішення ухвалила палата чи Велика Палата, а документ цього не каже;
  не перевірено   рішення не знайдено, немає тексту або це давнє посилання (номер до 23,9 млн — не реєстраційний номер рішення).

Чого НЕ перевіряє: чи не вийшло того самого дня двох актів одного виду, який суд назвав документ, чи правильно передано зміст рішення, чи чинна позиція (аркуш «Не цитувати» неповний; відступи — zvirka_kalendaria.py
і база lpd), рішення, названі без посилання на ЄДРСР (крім тих, що є на аркушах «Не цитувати»).
"""
import argparse, csv, datetime as dt, functools, html, os, re, subprocess, sys, zipfile

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)
import kliuch_spravy as ks  # noqa: E402

VERSIIA = '1.8.0'
DAVNI = 23_900_000        # до цього номера адреса Review/<n> на сайті веде на інше рішення, ніж doc_id набору
PACHKA = 200
ADRESA = re.compile(r'https?://(?:www\.)?reyestr\.court\.gov\.ua/Review/(\d+)', re.I)
SPRAVA = re.compile(r'(?<![\w/.-])(?:\d{1,4}/)?\d{1,2}-?[аa](?:[а-яіїєґ]{1,3})?[-/]\d{1,6}(?:/\d{1,6}){1,3}(?![\d/])'      # 2а-19248/11/2670, 852/2а-1/19
                    r'|(?<![\w/.])(?:[ПпНнHhP]/)?\d{1,4}(?:[SЅ][CС]G[CС])?(?:\.\d{3}\.\d{4}\.\d{6}|/\d{1,6}/\d{2,4})(?:-[а-яіїєґa-z]{1,2}\b)?(?![\d/]|-\d{2}\b)', re.I)
MISIATSI = {m: i for i, m in enumerate('січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня'.split(), 1)}
DATA = re.compile(r'(?<!\d)(\d{1,2})\s+(' + '|'.join(MISIATSI) + r')\s+(\d{4})|(?<!\d)(\d{2})\.(\d{2})\.(\d{4})', re.I)
DVIINYKY = str.maketrans('ABCEHIKMOPTXaceiopxy', 'АВСЕНІКМОРТХасеіорху')
IMIA = re.compile(r"[А-ЯІЇЄҐ][а-яіїєґ'’`ʼ-]+\s+[А-ЯІЇЄҐ]\.\s*[А-ЯІЇЄҐ]\.|[А-ЯІЇЄҐ]\.\s*[А-ЯІЇЄҐ]\.\s*[А-ЯІЇЄҐ][а-яіїєґ'’`ʼ-]+")
KINETS_SKLADU = re.compile(r'розглян|перевірив|переглян|дослідив|ознайомив|провівши|учасники\s+справи|касаційн(?:у|і)\s+скарг|за\s+участ|секретар|представник|\bВСТАНОВ')
PALATA_V_TEKSTI = re.compile(r'судова\s+палата\s+(?:також\s+|окремо\s+)?(?:зазнача|вважа|уважа|дійшла|зауважу|не\s+вбача|вбача|відступа|виходить|наголошу)', re.I)
RANH = {'колегія': 0, 'колегія?': 0, 'палата': 1, "об'єднана палата": 2, 'Велика Палата': 3}
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'


def daty(tekst):
    return [f'{m[3]}-{MISIATSI[m[2].lower()]:02d}-{int(m[1]):02d}' if m[1] else f'{m[6]}-{m[5]}-{m[4]}' for m in DATA.finditer(tekst or '')]


def spravy(tekst):
    return list(dict.fromkeys(m[0] for m in SPRAVA.finditer(tekst or '')))


def kliuch_porivniannia(s):
    """Ключ справи без різниці між схожими літерами кирилиці й латиниці."""
    return ks.kliuch(s).upper().translate(DVIINYKY)


DO_NOMERA = re.compile(r'^\s*(?:р\.|року)?[\s,()|–-]*(?:(?:у|в|по|за)\s+)?(?:\w+\s+)?(?:справ\w*)?\s*(?:№|N)?\s*$', re.I)   # «від <дата> у справі № <номер>»
PISLIA_NOMERA = re.compile(r'^[\s,(|–-]*(?:від|за)?\s*$', re.I)                                                              # «№ <номер> від <дата>»
PERELIK = re.compile(r'^[\s,;|()]*(?:та|і|й|або)?\s*(?:[ув]\s+)?(?:справ\w*)?\s*(?:№|N)?\s*$', re.I)                          # між номерами одного переліку
KINETS_RECHENNIA = re.compile(r'[;|]|(?<=[^\W\d_]{3})[.!?]\s+(?=[«"(]?[А-ЯІЇЄҐ№])|(?<=\d)[.]\s+(?=[«"(]?[А-ЯІЇЄҐ№])|(?<=[)»])[.]\s+')
# ---------- чия дата (1.8.0) ----------
# Засада: дату підтверджує лише пряма ознака судового акта. Межі закриті: назв судових актів і судів — скінченний перелік, назв інших
# документів і органів — ні, тому їх не перелічуємо. Слово, якого скрипт не знає, дає «увагу», а не «збіг»: неповний перелік
# коштує зайвого сигналу, а не хибного підтвердження.
APO = "'’ʼ`"
DATA_BH = r'(?:\d{1,2}\s+(?:' + '|'.join(MISIATSI) + r')\s+\d{4}|\d{2}\.\d{2}\.\d{4})(?:\s*(?:року|р\.))?'
AKT = re.compile(rf'(?<![\w{APO}-])(?P<akt>постанов(?:а|и|і|у|ою|ам|ами|ах)?|рішен(?:ня|ню|ні|ням|нями|нях|ь)|ухвал(?:а|и|і|у|ою|ам|ами|ах)?|вирок(?:у|ом|и|ів|ам|ами|ах)?|окрем\w+\s+думк\w*'
                 r'|судов\w+\s+(?:наказ|акт)\w*)(?![\w-])', re.I)
VYD = (('постанов', {'2'}), ('рішен', {'3', '7'}), ('ухвал', {'5', '6'}), ('вирок', {'1'}), ('окрем', {'10'}), ('наказ', {'4'}))      # коди judgment_code
NAZVY_VYDIV = {'1': 'вирок', '2': 'постанова', '3': 'рішення', '4': 'судовий наказ', '5': 'ухвала', '6': 'окрема ухвала', '7': 'додаткове рішення', '10': 'окрема думка'}
_VEL = rf'(?-i:[А-ЯІЇЄҐ][\w{APO}-]*(?:ого|ому|им|ий|ої|ій|ою|а))'                                         # «Печерського», «Шостому», «Одеської»
_TYP = (r'(?:районн|міськрайонн|міськ|окружн|обласн|міжобласн|апеляційн|касаційн|місцев|господарськ|адміністративн|цивільн|кримінальн|верховн|вищ|антикорупційн|спеціалізован|гарнізонн'
        r'|військов)(?:ого|ому|им|ий|ої|ій|ою|а|их)')
_SUDU = rf'(?:(?:{_VEL}\s+){{0,3}}(?:{_TYP}\s+){{1,5}})?суд(?:у|ом|і|и|ів|ові|ами)?\b'
_MISCE = rf'(?:(?:міста|м\.)\s+(?-i:[А-ЯІЇЄҐ])[\w{APO}-]+(?:\s+(?-i:[А-ЯІЇЄҐ])[\w{APO}-]+)?|{_VEL}\s+(?:області|району)|України)'
_PALATA = rf'(?:(?:велик|судов|об.?єднан|(?-i:[А-ЯІЇЄҐ]\w+)\s+судов)\w*\s+)+палат\w*(?:\s+з\s+розгляду\s+справ\s+(?:щодо|про)(?:\s+[\w{APO}]+,?){{1,14}}?(?=\s+(?-i:Касаційн|Верховн|КАС|ВС)|\s*$))?'
_KOLEHIIA = r'(?:судов\w+\s+)?колегі\w+\s+судд\w+|судов\w+\s+колегі\w+'
_ABR = r'(?-i:ВСУ?|ВП|ОП|КАСУ?|КЦС|КГС|ККС|ВАСУ|ВГСУ|ВССУ|ВАКС|АП|КМОАС|СОАС|ОАСК|СААС|[А-ЯІЇЄҐ]\w{0,6}?(?:ААС|ОАС|АГС|ОГС)|ААС|ОАС|АГС)\b'
_SKLAD = r'(?:велика\s+|об.?єднана\s+)?палата|колегія'                                                        # лише там, де склад — окрема частина: «палата, 19.11.2026, № …»
_INST = r'(?:перш|апеляційн|касаційн|попередн|друг)\w*(?:\s+(?:та|і|й|чи|або)\s+(?:апеляційн|касаційн)\w*)?\s+інстанці\w*'
SUD = rf'(?:{_SUDU}|{_VEL}\s+окружн\w+\s+адміністративн\w+|окружн\w+\s+адміністративн\w+|{_PALATA}|{_KOLEHIIA}|(?:{_VEL}\s+(?=\w*(?:ААС|ОАС|АГС)))?{_ABR}|{_INST})'                                                  # пряма назва суду чи його складу
_NOM = rf'(?:{SPRAVA.pattern})'
_VSPRAVI = (rf'(?:(?:[ув]|по|за)\s+)?(?:(?:цій|ці[йє]ї|тій\s+самій|тій\s+же|зазначеній|вказаній|названій|зразков\w+|типов\w+|адміністративн\w+|цивільн\w+|господарськ\w+|кримінальн\w+)\s+)?'
            rf'справ\w*\s*(?:(?:№|N)?\s*{_NOM}(?:\s*,?\s*(?:та|і|й)?\s*(?:№|N)?\s*{_NOM})*|(?:№|N)\s*[\w./-]*\d[\w./-]*)')
_PROTSES = (r'(?:відкрит|закрит|відмов|зупинен|поновлен|повернен|залишен|призначен|продовжен|роз.яснен|виправлен|прийнят|переда[чн]|витребуван|об.єднан|роз.єднан|замін|відвід|самовідвід|стягнен|розподіл'
            r'|провадженн|справ[иу]\b|розгляд|рух\b|руху\b|змін|строк|описк|доказів|експертиз|витрат|збор|касаційн|апеляційн|адміністративн|нов[иоу]|підсудн|підготовч|засідан|загальн|спрощен|частков|повн|судов'
            r'|допуск|скарг\w*\s+без|позов\w*\s+без|забезпечен\w*\s+позов|до\b|без\b|за\b|в\b|у\b|на\b|з\b|та\b|і\b)\w*')
_LAPKY_KOMY = r'\s*(?:,|:(?=\s*(?:від\b|$))|[«»"“”]|(?:а\s+також|та|і|й|зокрема|у\s+тому\s+числі|а\s+саме|наприклад|відповідно)\b:?)'
_SPR = r'\s+(?:[ув]|по)\s+(?:\w+\s+)?справ\w*\s*(?:№|N)'
CH_SUD = tuple(re.compile(r'\s*(?:' + v + ')', re.I) for v in (SUD, _MISCE, r'(?:у|в)\s+складі\b', rf'\(\s*{SUD}\s*\)', rf'колегі\w+(?=\s+{_SUDU})'))      # лише назва суду і складу
CH_SPRAVA = tuple(re.compile(r'\s*(?:' + v + ')', re.I) for v in (_VSPRAVI, rf'\(\s*(?:справа\s*)?(?:№|N)?\s*{_NOM}\s*\)', rf'(?:за\s+)?(?:№|N)\s*{_NOM}'))
CH_AKT = CH_SUD + CH_SPRAVA + tuple(re.compile(v, re.I) for v in (                                      # що може стояти між назвою судового акта і його датою
    rf'\s*(?:(?:слідч|інш|цьо|то)\w+\s+(?:ж\s+|само\w+\s+)?)?судд(?:і|я|ею)\b(?:\s+(?:{IMIA.pattern}))?', rf'\s*про(?:\s+{_PROTSES})+', rf'\s*про(?:\s+[^\W\d]+){{1,14}}?(?={_SPR})',      # «ухвала про … у справі № А від …»: дата — ухвали
    r'\s*за\s+(?:[^\W\d]+\s+)?позов\w*(?:\s+[^\W\d]+){0,8}?\s+до(?:\s+[^\W\d]+){1,10}', rf'\s*за\s+(?:[^\W\d]+\s+)?позов\w*(?:\s+[^\W\d]+){{0,8}}?\s+до(?:\s+[^\W\d]+){{1,10}}?(?={_SPR})',
    r'\s*,\s*(?:як\w+\s+)?залишен\w+\s+(?:без\s+змін|[ув]\s+силі)\s*,', r'\s*,?\s*(?:ухвален|постановлен|винесен|проголошен|прийнят)\w*', r'\s*\(\s*далі[^()]{0,60}\)', r'\s*\(\s*(?:тут|там\s+само|посилання)\s*\)',
    rf'\s*(?:від\s+)?{DATA_BH}(?=\s*(?:,|та\b|і\b|й\b|(?:[ув]|по|за)\s+(?:\w+\s+)?справ|\())', r'\s*\([^()]{0,200}\)(?=\s*(?:,|та\b|і\b|й\b)\s*(?:від\b|$))', _LAPKY_KOMY))
CH_SKLAD = CH_SUD + (re.compile(rf'\s*{_SKLAD}\b', re.I), re.compile(r'\s*[,()]'))
VSTUP_SUD = re.compile(r'(?:[\s,(–—-]|(?:висновк|висновок|позиці|правов|практик|див|зокрема|також|як|про|у|в|за|та|і|й|аналогічн|подібн|так|само)\w*\.?)*', re.I)      # «висновок Верховного Суду від …»


def lantsiuh(t, chastyny, pochatok=0):
    """Місця в тексті t, яких можна дійти від початку, складаючи дозволені частини одну за одною. Без зворотного перебору: час лінійний."""
    cherha, buly = [pochatok], {pochatok}
    while cherha:
        i = cherha.pop()
        for v in chastyny:
            m = v.match(t, i)
            if m and m.end() > i and m.end() not in buly:
                buly.add(m.end())
                cherha.append(m.end())
    return buly


def tsilkom(t, chastyny, pochatok=0):
    return any(not t[i:].strip() for i in lantsiuh(t, chastyny, pochatok))


def lyshe_sud(t):
    """Чи весь текст — назва суду або складу, можливо з номером справи: «ВП ВС», «висновок Верховного Суду у справі № …»."""
    for m in list(re.finditer(r'\b(?:висновк|висновок|позиці|практик)\w*', t, re.I))[-1:]:
        t = t[m.start():]                                    # «… врахувати висновки Верховного Суду від …»
    i = VSTUP_SUD.match(t).end()
    return any(CH_SUD[0].match(t, j) and tsilkom(t, CH_SUD + CH_SPRAVA, j) for j in {i, *(m.start() for m in re.finditer(r'\b\w', t[:i + 1]))})


def kinets_sud(t):
    """Чи закінчується текст назвою суду: «… , ВС», «… Шостий апеляційний адміністративний суд»."""
    t = t[-160:]
    return any(CH_SUD[0].match(t, m.start()) and tsilkom(t, CH_SUD, m.start()) for m in re.finditer(r'(?<!\w)[^\W\d]', t)) or bool(re.search(r'(?:^|[.,(–—-])\s*(?-i:Колегія|Палата)\s*$', t))


OZNAKA_SUDU = re.compile(r'(?<!право)(?:\bсуд(?!д)|\bпалат|\bколегі|\b(?:апеляц|касац)\w*(?!\w*\s+(?:скарг|поданн))|\bінстанц|\bокружн|\bгосподарськ|\bадміністративн)|(?-i:\b[А-ЯІЇЄҐ]\w*С\w{0,3}\b)', re.I)
NE_SUD = re.compile(r'дисциплінарн\w+\s+палат|\bрад[аиіу]\b|\bрадою\b|комісі|конституційн\w+\s+суд|європейськ\w+\s+суд|третейськ|арбітраж|суд\w*\s+ЄС|судов\w+\s+(?:адміністрац|експерт|охорон)'      # поширені винятки: пропуск дає лише «увагу»
                    r'|(?-i:\b(?:ВККСУ?|Г?У?\s?ДПС|ДФС|ДМСУ?|ДСА|СБУ|ДСНС|НСЗУ|ДВС|ДБР\w*|КСУ|ЄСПЛ|МКАС|НСНУ|ССО)\b)', re.I)
PRYIMENNYK = re.compile(r'^\s*(?:[,;:(«"–—]|(?:про|у|в|по|за|щодо|до|на|з|із|зі|від|та|і|й|або|чи|що|як\w*|при|між|проти|без|не|є|а|але|для)\b)', re.I)
NEVIDOMYI_PRYKMETNYK = re.compile(r'\b(?!(?:судов|оскаржуван|додатков|окрем|заочн|касаційн|апеляційн|остаточн|нов|зазначен|вказан|наведен|згадан|назван|подібн|аналогічн|спірн|перш|попередн|чинн|зразков|типов|мотивован|скорочен|повн'
                                  r'|процесуальн|численн|різн|наступн|частин|змін)\w*\s*$)[^\W\d]{2,}(?:(?<![ае])н|ськ|цьк|зьк)(?:е|им|ого|ому|ою|ої|ій|і|их|ими)\s*$', re.I)      # «протокольне рішення», «дисциплінарне рішення»
PROIEKT = re.compile(r'про[єе]кт\w*\s+(?:[^\W\d]+\s+)?$', re.I)
SUD_DIIA = r'(?:ухвали|постанови|виріши|скасува|залиши|відмови|задовольни|зміни|закри|поверну|визна|зупини|відкри|переда)\w+'
SUD_PERED = re.compile(rf'(?P<diia>\b{SUD_DIIA}(?:\s+(?:без\s+змін|[ув]\s+силі|частково|рішення|постанову|ухвалу)){{0,3}})\s*$', re.I)
DIIA_POCHATOK = re.compile(rf'\s*(?:року|р\.)?\s*{SUD_DIIA}', re.I)
ZAPYS_REZULTAT = re.compile(rf'(?:^|[\s,;:(|])(?:№|N)?\s*{_NOM}[\s,(]*(?:(?:від\s+)?{DATA_BH})?\)?\s*[:,–—-]\s*(?:(?:залишено\s+)?без\s+змін|скасовано|змінено)(?:\s+(?:чи|або|та|і)\s+(?:скасовано|змінено))?(?:\s+частково)?\s*$', re.I)      # «№ А, 01.01.2026: скасовано, 02.02.2026» — дата акта, яким скасовано
SHAPKA_DATY = re.compile(r'(?:дата|коли)?(?:\s*\(?(?:та|і|номер|№|ухвалення|постановлення|прийняття|судового|рішення|постанови|ухвали|вироку|ухвалено|акта|акту|документа)\)?)*', re.I)      # заголовок стовпця з датою акта
ANAFORA = re.compile(r'\b(?:ц(?:ьому|ього|им|ією|ій|ієї|е|я|ю)|т(?:ому|ій|ого|ієї)\s+(?:ж|самому?)|зазначен\w+|вказан\w+|згадан\w+|наведен\w+|назван\w+)\s+(?:\w+\s+)?$', re.I)      # «у цьому рішенні»


KLASY_DAT = {'суд': 'судового акта', 'порожньо': 'біля номера чи окремо', 'інше': 'іншого документа чи події', 'невідомо': 'не видно, чого'}


def okremo(tekst, a, b):
    """Дата стоїть сама — в клітинці, дужках або між комами."""
    return bool(re.search(r'(?:^|[|(,;\[«\n–—-])\s*(?:від\s+)?$', tekst[:a]) and re.match(r'\s*(?:року|р\.?)?\s*(?:$|[|),;.\]»\n–—-])', tekst[b:]))


def holova(pered):
    """Що стоїть перед «від <дата>» (або перед датою в дужках чи після коми): (клас, назва акта). Класи: «суд» — ланцюжок від назви судового
    акта до дати складається лише з назви суду, номера справи й процесуальних слів; «порожньо» — назви документа немає; «інше» — видно, що
    документ не судовий: назви судового акта немає зовсім, її дату вже названо або орган не має жодної ознаки суду; решта — «невідомо»."""
    if not pered.strip(' \xa0\t\n,(–—-:«"') or re.fullmatch(rf'\s*(?:{_SKLAD})\s*,?\s*', pered, re.I):
        return 'порожньо', ''
    akty = list(AKT.finditer(pered))
    m = akty[-1] if akty else None
    if m:
        dali, livoruch = pered[m.end():], pered[:m.start()]
        if re.match(r'ухвал|вирок', m['akt'], re.I):         # «ухвала № 15 від …»; «постанова № 1046 від …», «рішення № 1942/0/15-26 від …» — не судові
            dali = re.sub(r'^\s*(?:№|N)\s*\d{1,5}(?![\w/-])', '', dali)
        if PROIEKT.search(livoruch):
            return 'інше', ''
        if tsilkom(dali, CH_AKT):
            return ('невідомо' if NEVIDOMYI_PRYKMETNYK.search(livoruch) else 'суд'), m['akt'].lower()
        d = list(DATA.finditer(dali))
        if d:                                                # «ухвалою від … розглянуто <документ> від …»: свою дату акт уже має
            klas = holova(re.sub(r'^\s*(?:року|р\.)', '', dali[d[-1].end():]))
            return klas if klas[0] != 'порожньо' else ('невідомо', m['akt'].lower())
        if NE_SUD.search(dali) or not PRYIMENNYK.match(dali) and not OZNAKA_SUDU.search(dali):
            return 'інше', ''
        return 'невідомо', m['akt'].lower()
    if not NE_SUD.search(pered) and (lyshe_sud(pered) or ZAPYS_REZULTAT.search(pered)):
        return 'суд', ''                                     # «ВП ВС від …», «висновок Верховного Суду від …»
    if NE_SUD.search(pered) or not OZNAKA_SUDU.search(pered):
        return 'інше', ''
    return 'невідомо', ''


def holova_nomera(pered, spr):
    """Те саме для «<…> у справі № А від <дата>»: чия це дата, видно з назви документа перед «у справі»; саме «№ А від …» — дата рішення."""
    if not pered.strip(' \xa0\t\n,(–—-:«"'):
        return 'порожньо', ''
    akty = list(AKT.finditer(pered))
    if akty and tsilkom(pered[akty[-1].end():] + (' у справі № 1/1/11' if spr else ''), CH_AKT):
        return 'суд', akty[-1]['akt'].lower()
    if not spr or re.search(rf'(?:{_NOM}|{DATA_BH}|[,:(–—-]|\b(?:та|і|й|або|чи|також|див|зокрема|напр\w*|само|порівн\w*)\.?)\s*$', pered, re.I) or not NE_SUD.search(pered) and kinets_sud(pered):
        return 'порожньо', ''
    return ('невідомо' if akty or OZNAKA_SUDU.search(pered) else 'інше'), ''


@functools.lru_cache(maxsize=4096)
def rol_daty(tekst, a, b):
    """Єдине правило для всіх функцій (1.8.0): чия дата tekst[a:b]. Повертає (клас, назва судового акта); підтверджують лише «суд» і «порожньо»
    (номер справи чи клітинка без іншого документа). Класи — див. holova()."""
    pered = KINETS_RECHENNIA.split(tekst[max(0, a - 1500):a])[-1]
    vid = re.search(r'\bвід\s*$', pered, re.I)
    p = pered[:vid.start()] if vid else pered
    n = next(reversed(list(SPRAVA.finditer(p))), None)
    if n and tsilkom(re.sub(r'[\s,(–—-]+$', '', p[n.end():]), CH_SKLAD) and (vid or okremo(tekst, a, b) or not p[n.end():].strip(' (')):
        spr = re.search(r'(?:(?:(?<!\w)(?:[ув]|по|за)\s+)?(?:[^\W\d]+\s+)?справ\w*\s*)?(?:№|N)?\s*$', p[:n.start()], re.I)
        return holova_nomera(p[:n.start()][:spr.start()], 'справ' in spr[0].lower())
    if vid:
        return holova(p)
    pislia = tekst[b:b + 400]
    pochatok = re.match(r'\s*(?:року|р\.)?\s*,?', pislia).end()
    if any(DIIA_POCHATOK.match(pislia, i) for i in lantsiuh(pislia, CH_SUD, pochatok) if i > pochatok):      # «01.01.2026 Верховний Суд скасував …»
        return 'суд', ''
    s = SUD_PERED.search(p[-160:])
    if s:                                                    # «ВС залишив без змін 01.01.2026»; між судом і дією — до трьох слів
        do = p[-160:][:s.start()]
        if not NE_SUD.search(do[-60:]) and any(kinets_sud(re.sub(rf'(?:\s*[^\W\d]+){{{i}}}\s*$', '', do)) for i in range(4)):
            return 'суд', ''
    elif DIIA_POCHATOK.match(pislia) and not NE_SUD.search(p[-60:]) and kinets_sud(p):      # «ВС 01.01.2026 скасував»
        return 'суд', ''
    if re.search(r'(?:ухвален|постановлен|винесен|проголошен)\w*\s*$', p, re.I):             # «рішення ухвалено 01.01.2026»
        return holova(re.sub(r'\w+\s*$', '', p))
    p = re.sub(r'[\s,(–—-]+$', '', p)
    d = SPRAVA.search(pislia)
    if okremo(tekst, a, b) or d and DO_NOMERA.match(pislia[:d.start()]):
        return holova(p)
    return ('невідомо' if re.search(r'(?:залишен|скасован|змінен|переглянут|задоволен|відмовлен)\w*(?:\s+[^\W\d]+){0,3}\s*$', p, re.I) else 'інше'), ''


def data_akta(tekst, a, b):
    """Чи видно зі слів поруч, що дата tekst[a:b] — дата судового рішення, а не подання заяви, засідання тощо."""
    return rol_daty(tekst, a, b)[0] in ('суд', 'порожньо')


def daty_spravy(tekst, k):
    """(дати справи з ключем k, чи видно, що це її дати); дата — (РРРР-ММ-ДД, 2 — стоїть біля номера цієї справи, 1 — видно, що
    це дата судового рішення, 0 — роль дати не зрозуміла). Дата належить номеру, біля якого стоїть; перелік номерів і стільки ж дат
    за ним — за порядком; кілька номерів переліку й інша кількість дат — ([усі дати], False)."""
    t = [('s', m.start(), m.end(), kliuch_porivniannia(m[0])) for m in SPRAVA.finditer(tekst)]
    zainiato = [(a, b) for _, a, b, _ in t]
    t += [('d', m.start(), m.end(), daty(m[0])[0]) for m in DATA.finditer(tekst) if not any(a < m.end() and m.start() < b for a, b in zainiato)]
    t.sort(key=lambda x: x[1])
    persha_sprava = bool(t) and t[0][0] == 's'
    spilna, neiasni, i = [], [], 0
    chyia, slabko, bilia = {}, {}, set()                     # індекс дати → індекс справи; slabko — дата перед номером через інші слова; bilia — дати біля номера

    def pislia_nomera(s, d):
        mizh = tekst[t[s][2]:t[d][1]]
        return bool(PISLIA_NOMERA.match(mizh)) or '|' in mizh and not KINETS_RECHENNIA.search(mizh.replace('|', ' ')) and okremo(tekst, *t[d][1:3])

    def ranishi(dd, spr, m, kudy, treba):
        """1.6.0: раніші дати судових актів у тому самому реченні перед номером — теж цієї справи: «рішення від … і постанова від …
        у справі № А»; «ухвалою від … розглянуто заяву від … у справі № А». Дата просто після попереднього номера — його."""
        for d in list(dd) if treba else ():
            if not (spr and pislia_nomera(spr[-1], d)) and not KINETS_RECHENNIA.search(tekst[t[d][2]:t[m][1]]) \
                    and not re.search(r'справ\w*\s*(?:№|N)\s*\S', tekst[t[d][2]:t[m][1]]) and data_akta(tekst, *t[d][1:3]):
                kudy[d] = m
                dd.remove(d)

    while i < len(t):                                        # ділянки «справи підряд, потім дати підряд»
        j = i
        while j < len(t) and t[j][0] == 's':
            j += 1
        m = j
        while m < len(t) and t[m][0] == 'd':
            m += 1
        spr, dd = list(range(i, j)), list(range(j, m))
        if dd and m < len(t):                                # остання дата ділянки може стосуватися наступного номера
            d = dd[-1]
            mizh = tekst[t[d][2]:t[m][1]]                    # сила зв'язку: 2 — «у справі №», «№ … від»; 1 — кома чи пропуск; 0 — інші слова
            do = (2 if 'справ' in mizh.lower() else 1) if DO_NOMERA.match(mizh) else 0
            mizh = tekst[t[spr[-1]][2]:t[d][1]] if len(dd) == 1 and spr else 'х'
            pislia = (2 if re.match(r'^\s*\(?\s*від\s*$', mizh, re.I) else 1) if PISLIA_NOMERA.match(mizh) else 0
            if do > pislia or do and do == pislia and not persha_sprava:
                chyia[d] = m
                bilia.add(d)                                 # чи справді це дата рішення — вирішує rol()
                dd.pop()
                ranishi(dd, spr, m, chyia, not spr or not data_akta(tekst, *t[d][1:3]))
            elif not spr:
                slabko[d] = m
                dd.pop()
                ranishi(dd, spr, m, slabko, True)
        n = len(spr) - 1                                     # перелік — лише номери, між якими немає інших слів (1.3.0): «У справі № А рішення
        while n > 0 and PERELIK.match(tekst[t[spr[n - 1]][2]:t[spr[n]][1]]):      # не ухвалено. Постанова у справі № Б від …» — не перелік
            n -= 1
        spr = spr[max(n, 0):]
        riznykh = len({t[s][3] for s in spr})
        poruch = bool(spr and dd) and pislia_nomera(spr[-1], dd[0])
        if len(spr) > 1 and riznykh > 1 and len(dd) > 1 and poruch:
            if len(spr) == len(dd):
                chyia.update(zip(dd, spr))
                bilia.update(dd)
            elif any(t[s][3] == k for s in spr):
                neiasni += [t[d][3] for d in dd]
        elif spr:
            chyia.update((d, spr[-1]) for d in dd)
            if poruch:
                bilia.add(dd[0])
            if len(dd) == 1 and poruch and len(spr) > 1 and any(t[s][3] == k for s in spr[:-1]) and t[spr[-1]][3] != k:
                spilna.append((t[dd[0]][3], 2))              # «у справах № А, № Б від …»: одна дата на всіх
        i = m if m > i else i + 1

    def rol(d):
        klas = klasy[d]                                      # «Довідка на 01.01.2026 … | 01.01.2026 |»: сама клітинка нічого не доводить, коли поруч та сама дата іншого документа
        if klas == 'порожньо' and d not in bilia and any(t[q][3] == t[d][3] and v in ('інше', 'невідомо') for q, v in klasy.items()):
            klas = 'інше'
        return (t[d][3], (2 if d in bilia else 1) if klas in ('суд', 'порожньо') else 0)
    klasy = {q: rol_daty(tekst, *t[q][1:3])[0] for q in range(len(t)) if t[q][0] == 'd'}
    svoi = [rol(d) for d, s in sorted(chyia.items()) if t[s][3] == k] + spilna
    svoi = svoi or [rol(d) for d, s in slabko.items() if t[s][3] == k and not neiasni]
    return (svoi, True) if svoi else ([(d, 0) for d in neiasni], False)


def data_poruch(x):
    """Дата одразу після посилання («[№ А](…) від …») або ''."""
    k, n = x['kontekst'], x['napys']
    i = k.find(n, max(0, x.get('poz', 0))) if n else -1
    i = k.find(n) if i < 0 and n else i
    if i < 0:
        return ''
    m = DATA.search(k, i + len(n))
    mizh = k[i + len(n):m.start()] if m else ''
    if m and re.match(r'\s*(?:,|та\b|і\b|й\b)', mizh) and re.match(r'\s*(?:року|р\.)?\s*(?:[ув]|по)\s+(?:\w+\s+)?справ\w*', k[m.end():], re.I):
        return ''                                            # «від … у справі [№ А], від … у справі [№ Б]»: дата — уже наступної справи
    return daty(m[0])[0] if m and (re.match(r'^[\s,()]*від\s+$|^\s*\(\s*$', mizh, re.I) or re.match(r'^\s*,\s*$', mizh) and re.match(r'\s*(?:року|р\.?)?\s*(?:$|[|),;:.])', k[m.end():])) else ''


def data_pered_nomerom(x, k):
    """1.7.0: дата судового акта перед номером, який сам є посиланням («ухвала від … у справі [№ А]»), або ''. Правила ті самі, що й для посилання «тут» після номера: дата заяви чи рішення органу не рахується."""
    if AKT.search(x['napys']):       # «рішення від … скасовано [постановою у справі № А]»: дата — іншого акта
        return ''
    pered = KINETS_RECHENNIA.split(x.get('pered', ''))[-1]
    if spravy(x.get('poperednie', '')) and not daty(x['poperednie']):      # «[№ А] від …, [№ Б]»: перша дата — справи А
        pered = re.sub(rf'^[\s(]*(?:від\s+)?(?:{DATA.pattern})', ' ', pered, count=1, flags=re.I)
    d = [m for m in DATA.finditer(pered)][-1:]
    n = SPRAVA.search(x['napys'])
    if d and n and DO_NOMERA.match(pered[d[0].end():] + x['napys'][:n.start()]):
        roli, vydno = daty_spravy(pered + x['napys'], k)
        akty = [v for v in ({q for q, r in roli if r == 2}, {q for q, r in roli if r == 1}) if v][:1]
        if vydno and akty and len(akty[0]) == 1:
            return akty[0].pop()
    return ''


def daty_klityn(riadok):
    """Дати клітинок, у яких лише дата. 1.8.0: єдину дату не зараховано, якщо в цьому ж рядку її названо датою іншого документа чи події; коли дат
    кілька, лишаються всі — відкинута дата не має робити іншу «єдиною»."""
    d = {daty(c)[0] for c in riadok.split('|') if DATA.fullmatch(c.strip())}
    return d if len(d) > 1 else d - {daty(m[0])[0] for m in DATA.finditer(riadok) if daty(m[0])[0] in d and rol_daty(riadok, *m.span())[0] in ('інше', 'невідомо')}


def data_riadka(x, k):
    """1.7.0: єдина клітинка рядка таблиці, у якій лише дата, коли інших справ у рядку немає, або ''."""
    riadok = x.get('riadok_tekst') or x['kontekst']
    if '|' in riadok and {kliuch_porivniannia(s) for s in spravy(riadok)} == {k}:
        akty = daty_klityn(riadok)
        return akty.pop() if len(akty) == 1 else ''
    return ''


def susidnia_sprava(x, k):
    """Номер іншої справи, одразу після якого (і її дати) стоїть посилання: «№ А від … (тут), № Б від … (тут)» з переставленими адресами; або ''."""
    i = x.get('poz', -1)
    if i <= 0:
        return ''
    m = [m for m in SPRAVA.finditer(x['kontekst'][:i])][-1:]
    if not m or kliuch_porivniannia(m[0][0]) == k:
        return ''
    mizh = DATA.sub('', x['kontekst'][m[0].end():i], count=1)
    return m[0][0] if re.match(r'^[\s,()–-]*(?:від\s*)?(?:р\.|року)?[\s,()–-]*$', mizh) else ''


def neiasna_data(x):
    """1.8.0: дата, що стоїть до посилання ближче за дату судового акта, а чия вона — не видно («постановою ХАС від … (тут)»); або ''. Тоді дальша
    дата нічого не підтверджує: посилання може стосуватися саме цього, нерозпізнаного акта."""
    if daty(x['napys']) or 'pered' not in x:
        return ''
    if re.match(r'^\s*\)?\s*від\s+$', x['pislia'][:m.start()], re.I) if (m := DATA.search(x['pislia'])) else False:
        return ''                                            # «[ухвала] від …»: дата одразу після посилання важить більше
    s = KINETS_RECHENNIA.split(x['pered'])[-1]
    nomery = [n.span() for n in SPRAVA.finditer(s)]
    m = next((m for m in reversed(list(DATA.finditer(s))) if not any(a < m.end() and m.start() < b for a, b in nomery)), None)
    if not m:
        return ''
    klas = rol_daty(s, *m.span())[0]
    vprytul = klas == 'інше' and not re.search(r'\bвід\s*$', s[:m.start()], re.I) and re.match(r'^\s*(?:року|р\.)?[\s,(–—-]*$', s[m.end():])
    return daty(m[0])[0] if klas == 'невідомо' or vprytul else ''


def data_bilia_posylannia(x):
    """Дата акта, біля якої стоїть саме це посилання, або '' (не видно): у тексті посилання; одразу після нього («… від <дата>»);
    найближча перед ним у тому самому реченні; після нього, якщо посилання — на початку речення; єдина клітинка рядка, у якій лише дата.
    Межа — сусідні посилання абзацу."""
    def akty(s):
        nomery = [n.span() for n in SPRAVA.finditer(s)]
        return [daty(m[0])[0] for m in DATA.finditer(s) if not any(a < m.end() and m.start() < b for a, b in nomery)
                and data_akta(s, m.start(), m.end())]

    vlasna = set(daty(x['napys']))
    if vlasna:
        return vlasna.pop() if len(vlasna) == 1 else ''
    if 'pered' in x:
        pered, pislia = KINETS_RECHENNIA.split(x['pered'])[-1], x['pislia']
        m = DATA.search(pislia)
        if m and re.match(r'^\s*\)?\s*від\s+$', pislia[:m.start()], re.I):
            return daty(m[0])[0]
        a = akty(pered)
        if a:
            return a[-1]
        a = akty(KINETS_RECHENNIA.split(pislia)[0]) if not pered.strip(' (,)—–-') else []
        if a:
            return a[0]
        if m and re.match(r'^[\s,()–-]*$', pislia[:m.start()]) and okremo(pislia, *m.span()):                 # «ухвала у справі № А (тут), 01.01.2026»
            return daty(m[0])[0]
    klityny = daty_klityn(x.get('riadok_tekst') or x['kontekst'])
    return klityny.pop() if len(klityny) == 1 else ''


def bez_vlasnoi_daty(x, dzh, k, data):
    """1.6.0: посилання, біля якого названо акт чи номер справи, але не дату, — дату data названо біля іншої згадки. Повертає (рівень,
    пояснення): 2 — поруч названо інший вид акта, ніж той, якого стосується дата («Рішення … від … (тут). Ухвала у справі № А (тут)»);
    1 — номер повторено, а дати біля нього немає; 0 — не стосується (дата видна, «у цьому рішенні», позиції посилання немає)."""
    if 'pered' not in x or data_bilia_posylannia(x):
        return 0, ''
    pered = KINETS_RECHENNIA.split(x['pered'])[-1]
    tut = list(AKT.finditer(pered))[-1:]
    if data in daty(pered) or tut and ANAFORA.search(pered[:tut[0].start()]):
        return 0, ''
    vyd = lambda m: m['akt'].lower()[:5]                    # постанов, рішен, ухвал, вирок …
    bilia = [KINETS_RECHENNIA.split(dzh[:m.start()])[-1] for m in DATA.finditer(dzh) if daty(m[0])[0] == data and data_akta(dzh, *m.span())]
    vydy = {vyd(o[-1]) for o in (list(AKT.finditer(b)) for b in bilia) if o}
    if tut and vydy and vyd(tut[0]) not in vydy:
        return 2, f"біля цього посилання — «{tut[0]['akt'].lower()}» без дати, а дату {ua(data)} названо біля іншого акта; звірити, котрого рішення посилання"
    if k in map(kliuch_porivniannia, spravy(pered)):
        return 1, 'біля цього посилання дату не названо (є біля іншої згадки справи)'
    return 0, ''


def ua(data):
    return '.'.join(reversed(data.split('-'))) if data else ''


# ---------- посилання документа: [{doc_id, napys, kontekst, de}] ----------

def otochennia(t, posyl):
    """Текст перед посиланням і після нього до сусідніх посилань того самого абзацу; posyl — [(посилання, початок, кінець)]."""
    for i, (x, a, b) in enumerate(posyl):
        x['pered'] = ADRESA.sub(' ', t[posyl[i - 1][2] if i else 0:a])
        x['poperednie'] = posyl[i - 1][0]['napys'] if i else ''
        x['pislia'] = ADRESA.sub(' ', t[b:posyl[i + 1][1] if i + 1 < len(posyl) else len(t)])


def stovpets_akta(z):
    """Чи означає заголовок стовпця дату судового акта: «Дата», «Дата рішення», «Постанова ВС», «Рішення КОАС, дата» — за тим самим правилом, що й у тексті."""
    return bool(SHAPKA_DATY.fullmatch(z)) or holova(re.sub(r'\b(?:дата|номер)\b|№', '', z, flags=re.I).strip(' ,'))[0] == 'суд'


def pidpys_klityny(tekst, zaholovok):
    """1.8.0: дата сама в клітинці, а стовпець названо інакше, ніж дата судового акта («Дата звернення», «Подано»), — із назвою стовпця: «Дата звернення:
    01.01.2026», щоб її не сприйняли як дату рішення."""
    z = re.sub(r'\s+', ' ', zaholovok or '').strip()
    return f'{z}: {tekst}' if z and DATA.fullmatch(tekst.strip()) and not stovpets_akta(z) else tekst


def shapka_tablytsi(kl):
    """Перший рядок таблиці як заголовки: лише коли в ньому немає ні дат, ні номерів справ."""
    return kl if len(kl) > 1 and not any(DATA.search(c) or SPRAVA.search(c) or ADRESA.search(c) for c in kl) else []


def z_docx(shliakh):
    import xml.etree.ElementTree as ET
    out, teksty, zaholovky = [], [], {}
    with zipfile.ZipFile(shliakh) as z:
        for chast in ('document', 'footnotes', 'endnotes'):
            if f'word/{chast}.xml' not in z.namelist():
                continue
            rel = f'word/_rels/{chast}.xml.rels'
            adresy = {e.get('Id'): e.get('Target') for e in ET.fromstring(z.read(rel))} if rel in z.namelist() else {}
            kor = ET.fromstring(z.read(f'word/{chast}.xml'))
            riadok = {p: tr for tr in kor.iter(W + 'tr') for p in tr.iter(W + 'p')}      # вкладений рядок перезаписує зовнішній
            tekst_p = lambda e: ''.join(t.text or '' for t in e.iter(W + 't'))
            for tbl in kor.iter(W + 'tbl'):
                ryadky = tbl.findall(W + 'tr')
                sh = shapka_tablytsi([tekst_p(c) for c in ryadky[0].findall(W + 'tc')]) if ryadky else []
                for tr in ryadky[1:] if sh else ():
                    kl = tr.findall(W + 'tc')
                    if len(kl) == len(sh):                   # об'єднані клітинки: номер стовпця не певний — без заголовка
                        zaholovky.update((p, h) for c, h in zip(kl, sh) for p in c.iter(W + 'p'))
            for p in kor.iter(W + 'p'):
                shmatky, pole = [], None                                                   # [текст, адреса]

                def obkhid(e, adr):
                    nonlocal pole
                    for d in e:
                        if d.tag == W + 'p':                                               # напис чи рамка: окремий абзац
                            continue
                        if d.tag == W + 'hyperlink':
                            obkhid(d, adresy.get(d.get(R + 'id'), ''))
                        elif d.tag == W + 'instrText':
                            pole = (pole or '') + (d.text or '')
                        elif d.tag == W + 'fldChar' and d.get(W + 'fldCharType') == 'end':
                            pole = None
                        elif d.tag == W + 't':
                            a = adr or (pole if pole and ADRESA.search(pole) else '')
                            if shmatky and shmatky[-1][1] == a:
                                shmatky[-1][0] += d.text or ''
                            else:
                                shmatky.append([d.text or '', a])
                        elif d.tag in (W + 'tab', W + 'br'):
                            if shmatky:
                                shmatky[-1][0] += ' '
                        elif d.tag != W + 'del':
                            obkhid(d, adr)
                obkhid(p, '')
                t = ''.join(s for s, _ in shmatky)
                teksty.append(t)
                poz, tut = 0, []
                for s, a in shmatky:
                    for m in ADRESA.finditer(a or s):
                        out.append(dict(doc_id=m[1], napys=ADRESA.sub('', s).strip() if a else '', kontekst=t, poz=poz, riadok=riadok.get(p), de='виноска' if chast != 'document' else 'текст'))
                        tut.append((out[-1], poz + (0 if a else m.start()), poz + (len(s) if a else m.end())))
                    poz += len(s)
                otochennia(t, tut)
            for x in out:                                                                 # у таблиці реквізити часто в сусідній клітинці
                tr = x.pop('riadok', None)
                if tr is not None:
                    x['riadok_tekst'] = ' | '.join(pidpys_klityny(''.join(t.text or '' for t in p.iter(W + 't')), zaholovky.get(p)) for p in tr.iter(W + 'p'))
                    if not spravy(x['kontekst']):
                        x.update(kontekst=x['riadok_tekst'], poz=-1)
    return out, '\n'.join(teksty)


def z_xlsx(shliakh):
    import openpyxl
    out, teksty = [], []
    for ws in openpyxl.load_workbook(shliakh, data_only=True).worksheets:
        if ws.title.lower().startswith('не цитувати'):
            continue
        shapka, pershyi = {}, None
        for n, r in enumerate(ws.iter_rows(), 1):
            v = [ua(c.value.strftime('%Y-%m-%d')) if isinstance(c.value, dt.date) else str(c.value) if c.value is not None else '' for c in r]
            nyzhnia = [x.strip().lower() for x in v]
            if pershyi is None and any(nyzhnia):
                pershyi = shapka_tablytsi([x for x in v]) if sum(map(bool, nyzhnia)) > 1 else None      # назва таблиці одним рядком — ще не заголовки
            if not shapka and ('справа №' in nyzhnia or '№ справи' in nyzhnia):
                shapka = {x: i for i, x in enumerate(nyzhnia) if x}
                continue
            teksty.append(' | '.join(v))
            riadok = ' | '.join(map(pidpys_klityny, v, pershyi)) if pershyi else ' | '.join(v)
            for i, c in enumerate(r):
                a = (c.hyperlink.target or '') if c.hyperlink else ''
                stov = next((k for k, j in shapka.items() if j == i), '')
                for m in {m[1]: m for m in ADRESA.finditer(a + ' ' + v[i])}.values():
                    napys = ', '.join(v[shapka[k]] for k in ('склад суду', 'дата', 'справа №', '№ справи') if k in shapka and v[shapka[k]]) if stov.startswith('посилання') else ''
                    out.append(dict(doc_id=m[1], napys=napys, kontekst=riadok, de=f'{ws.title}, рядок {n}'))
                    if len({q[1] for q in ADRESA.finditer(a + ' ' + v[i])}) == 1:       # у клітинці одне посилання: її текст — біля нього
                        otochennia(v[i], [(out[-1], len(v[i]), len(v[i]))])
    return out, '\n'.join(teksty)


def z_tekstu(shliakh):
    with open(shliakh, encoding='utf-8-sig', errors='replace') as f:
        t = f.read()
    if shliakh.lower().endswith(('.html', '.htm')):
        t = re.sub(r'<a\b[^>]*?href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', lambda m: f"[{re.sub('<[^>]+>', '', m[2])}]({m[1]})", t, flags=re.S | re.I)
        t = html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'</(?:p|li|tr|h\d|div)>|<br\s*/?>', '\n', t, flags=re.I)))
    out = []
    for n, r in enumerate(t.splitlines(), 1):
        chysto = re.sub(r'\[([^\[\]]*)\]\([^()\s]*\)', r'\1', r)
        tut = []
        for m in ADRESA.finditer(r):
            h = re.search(r'\[([^\[\]]*)\]\($', r[:m.start()])
            pered = re.sub(r'\[([^\[\]]*)\]\([^()\s]*\)', r'\1', r[:h.start()]).replace('\\', '') if h else ''
            out.append(dict(doc_id=m[1], napys=h[1].replace('\\', '').strip() if h else '', kontekst=chysto.replace('\\', ''), de=f'рядок {n}', **(dict(poz=len(pered)) if h else {})))
            if h:
                tut.append((out[-1], len(pered), len(pered) + len(h[1].replace('\\', ''))))
        otochennia(chysto.replace('\\', ''), tut)
    return out, re.sub(r'\]\([^()\s]*\)', ']', t)


def posylannia(shliakh):
    r = os.path.splitext(shliakh)[1].lower()
    if r not in ('.docx', '.xlsx', '.md', '.txt', '.html', '.htm'):
        sys.exit(f'{shliakh}: формат не підтримується (DOCX, XLSX, MD, TXT, HTML)')
    return (z_docx if r == '.docx' else z_xlsx if r == '.xlsx' else z_tekstu)(shliakh)


# ---------- реєстр ----------

def sklad(tekst, kod_sudu):
    """(склад, скільки суддів названо в шапці); для судів, крім Верховного, — ('', 0)."""
    if not str(kod_sudu).startswith('99'):
        return '', 0
    if str(kod_sudu) == '9951':
        return 'Велика Палата', 0
    use_ = re.sub(r'\s+', ' ', tekst.replace('\xa0', ' ')).translate(DVIINYKY)
    h = use_[:3000]
    h = KINETS_SKLADU.split(h, maxsplit=1)[0]                # далі названо суддів попередніх інстанцій
    suddiv = len({re.sub(r'\s', '', x) for x in IMIA.findall(h)})
    if re.search(r'об.?єднан\w+\s+палат', h, re.I):
        return "об'єднана палата", suddiv
    if re.search(r'(?<!перш..\s)(?<!перша\s)(?<!друг..\s)(?<!друга\s)(?<!трет...\s)(?<!третя\s)судов\w+\s+палат|у\s+складі\s+палати', h, re.I):
        return 'палата', suddiv
    if suddiv > 5:                                           # у шапці «колегія суддів», а справу передано палаті й вирішено нею
        return ('палата' if PALATA_V_TEKSTI.search(use_) and re.search(r'на\s+розгляд\s+судової\s+палати', use_, re.I) else 'колегія?'), suddiv
    return 'колегія' if suddiv or re.search(r'колегі|суд\w*\s+у\s+складі|палати', h, re.I) else '', suddiv


NAZVY = ((r'(?i:велик\w+\s+палат)|\bВП\b', 'Велика Палата'), (r'(?i:об.?єднан\w+\s+палат)|\bОП\b', "об'єднана палата"), (r'(?i:\bпалат)', 'палата'), (r'(?i:\bколегі)', 'колегія'))


def nazvanyi_sklad(napys):
    return next((s for v, s in NAZVY if re.search(v, napys)), '')


SKLAD_PEREDLINK = re.compile(r'велик\w+\s+палат\w*|об.?єднан\w+\s+палат\w*|\bпалат\w*|\bколегі\w*', re.I)
SKLAD_PISLIA = re.compile(r"^[\s,(–-]*(?:(?:від\s+)?\(?\d{2}\.\d{2}\.\d{4}\)?)?[\s,(–-]*(велик\w+\s+палат|об.?єднан\w+\s+палат|(?:судов\w+\s+)?палат|колегі)", re.I)


def sklad_poruch(x):
    """Склад суду, названий поруч із посиланням: одразу після нього або перед ним, якщо між ними немає іншої справи й кінця частини речення."""
    k, n = x['kontekst'], x['napys']
    i = x.get('poz', -1)
    if i < 0 or not n or n[:12] not in k[i:i + len(n) + 12]:
        i = k.find(n) if n else -1
    if i < 0:
        return ''
    m = SKLAD_PISLIA.match(k[i + len(n):].lstrip() if k[i:i + len(n)] == n else k[k.find(n, i) + len(n):])
    if m:
        return nazvanyi_sklad(m[1])
    pered = k[max(0, i - 220):i]
    inshi = [s.end() for s in SPRAVA.finditer(pered)]
    pered = re.split(r';|\|', pered[inshi[-1]:] if inshi else pered)[-1]
    m = SKLAD_PEREDLINK.findall(pered)
    return nazvanyi_sklad(m[-1]) if m else ''


def ne_tsytuvaty(shliakh):
    """{ключ справи: [(дата або '', чим замінено, аркуш і рядок)]}; дати відповідають справам за порядком через «;»."""
    import openpyxl
    out, arkushiv = {}, 0
    for ws in openpyxl.load_workbook(shliakh, data_only=True).worksheets:
        if not ws.title.lower().startswith('не цитувати'):
            continue
        s = {}
        for n, r in enumerate(ws.iter_rows(values_only=True), 1):
            v = [ua(x.strftime('%Y-%m-%d')) if isinstance(x, dt.date) else str(x or '') for x in r]
            if not s:
                m = {x.strip().lower(): i for i, x in enumerate(v)}
                s = m if 'справа №' in m else {}
                arkushiv += bool(s)
                continue
            nom, dd = spravy(v[s['справа №']]), daty(v[s['дата']]) if 'дата' in s else []
            for i, x in enumerate(nom):
                out.setdefault(kliuch_porivniannia(x), []).append((dd[i] if len(dd) == len(nom) else '', v[s['чим замінено']] if 'чим замінено' in s else '', f'{ws.title}, рядок {n}'))
    if not arkushiv:
        sys.exit(f'{shliakh}: аркушів «Не цитувати …» зі стовпцем «Справа №» немає — ця частина перевірки неможлива.')
    return out


def vyd(nazva):
    """Номер виду в переліку VYD за назвою акта або None."""
    return next((i for i, (osnova, _) in enumerate(VYD) if osnova in nazva.lower()), None)


def vydy_dat(dzh):
    """{дата: види актів, датою яких її названо}."""
    o = {}
    for m in DATA.finditer(dzh):
        n = rol_daty(dzh, *m.span())[1]
        o.setdefault(daty(m[0])[0], set()).update({str(vyd(n))} if n and vyd(n) is not None else ())
    return o


def vyd_napysu(x):
    """Вид акта, названий у самому написі посилання («ухвала») або просто перед ним («Рішення КАС ВС: [тут]»), якщо він один; або ''."""
    v = {str(vyd(m['akt'])) for m in AKT.finditer(x['napys'])}
    if not v and not spravy(x['napys']) and not daty(x['napys']):
        pered = KINETS_RECHENNIA.split(x.get('pered', ''))[-1]
        m = next(reversed(list(AKT.finditer(pered))), None)
        if m and tsilkom(re.sub(r'[\s,:(–—-]+$', '', pered[m.end():]), CH_AKT):
            v = {str(vyd(m['akt']))}
    return v.pop() if len(v) == 1 else ''


def nazvanyi_vyd(x, dzh, data):
    """1.8.0: як названо акт біля посилання: за написом, інакше за датою data («ухвала від …»); (назва, коди judgment_code) або ('', ∅) — не видно."""
    v = {vyd_napysu(x)} if AKT.search(x['napys']) or vyd_napysu(x) else vydy_dat(dzh).get(data, set())
    v = VYD[int(next(iter(v)))] if len(v) == 1 and v != {''} else ('', set())
    return NAZVY_VYDIV[min(v[1])] if v[1] else '', v[1]


def zvirka(x, r, tekst, zaborony, nazvani=(), akty=None):
    """Рядок результату: x — посилання документа, r — рядок реєстру або None; nazvani — doc_id, біля яких склад у документі названо;
    akty — усі рядки реєстру цієї справи (None — не завантажено)."""
    o = dict(x, sprava='', data='', sklad='', stan='', prymitka='')
    if int(x['doc_id']) < DAVNI:
        return dict(o, stan='не перевірено', prymitka='давнє посилання: число в адресі — не реєстраційний номер рішення; звірити на сайті')
    if not r:
        return dict(o, stan='не перевірено', prymitka='рішення з таким номером у відкритих даних не знайдено')
    o.update(sprava=r['cause_num'] or '', data=(r['adjudication_date'] or '')[:10])
    o['sklad'], suddiv = sklad(tekst, r['court_code']) if tekst else ('Велика Палата', 0) if str(r['court_code']) == '9951' else ('', 0)
    pomylky, uvahy, zauvahy, k, bez_daty = [], [], [], kliuch_porivniannia(o['sprava']), False
    vlasnyi = bool(spravy(x['napys']))                       # реквізити — в самому посиланні; інакше — в абзаці
    dzh = x['napys'] if vlasnyi else x['kontekst']
    nom, dd = spravy(dzh), daty(dzh)
    if k and not vlasnyi and k not in map(kliuch_porivniannia, nom) and k in map(kliuch_porivniannia, spravy(x.get('riadok_tekst', ''))):
        dzh = x['riadok_tekst']
        nom, dd = spravy(dzh), daty(dzh)  # номер — в іншій клітинці того самого рядка таблиці
    if not o['data']:
        uvahy.append('у реєстрі немає дати рішення: дату не звірено')
    if not k:
        uvahy.append('у реєстрі немає номера справи: звірено лише дату')
    elif not nom:
        uvahy.append('номера справи поруч із посиланням немає')
    elif k not in map(kliuch_porivniannia, nom):
        pomylky.append(f"номер справи: у реєстрі № {r['cause_num']}, у документі № {', № '.join(nom[:3])}")
    if k and dd and k in map(kliuch_porivniannia, nom):
        zi_vsim, vydno = daty_spravy(dzh, k)
        svii = vyd_napysu(x)
        if svii and not vlasnyi:                             # «[ухвала] в справі № А, постанова від …»: дата — постанови, а не ухвали, на яку посилання
            inshoho = {d for d, v in vydy_dat(dzh).items() if v and svii not in v}
            if o['data'] in inshoho:
                uvahy.append(f"дату {ua(o['data'])} названо біля акта іншого виду, ніж у написі посилання")
            if str(r.get('judgment_code') or '') in VYD[int(svii)][1]:      # вид за реєстром той самий: звірено номер і вид, а дати цього акта в документі немає
                zi_vsim = [(d, v) for d, v in zi_vsim if d not in inshoho or d == o['data']]
        bilia, akta, dd = [d for d, v in zi_vsim if v == 2], [d for d, v in zi_vsim if v], [d for d, _ in zi_vsim]
        poruch, neiasna = ('', '') if vlasnyi else (data_bilia_posylannia(x), neiasna_data(x))
        if poruch and not daty(x['napys']) and any((poruch, 2) in daty_spravy(dzh, i)[0] for i in {kliuch_porivniannia(n) for n in nom} - {k}) and poruch not in akta:
            poruch = ''                                      # дата іншої справи з того самого переліку «№ А від …, № Б від …»: про сусідню справу — susidnia_sprava()
        if o['data'] in dd and not vydno:
            uvahy.append(f"дату {ua(o['data'])} поруч названо, але не видно, якої справи вона стосується")
        elif o['data'] in akta and neiasna not in ('', o['data']):       # 1.8.0: ближча до посилання дата — невідомо чия
            riven, t = bez_vlasnoi_daty(x, dzh, k, o['data'])
            uvahy.append(t if riven == 2 else f"дату {ua(o['data'])} названо, але ближче до посилання — дата {ua(neiasna)} документа, якого не розпізнано; звірити, котрого акта посилання")
        elif o['data'] in akta and poruch not in ('', o['data']):        # 1.4.0; з 1.8.0 — і коли біля другої дати номера справи не повторено
            uvahy.append(f"дата: у реєстрі {ua(o['data'])}, а посилання стоїть біля акта від {ua(poruch)} — звірити, котрого рішення посилання")
        elif o['data'] in dd and len(set(akta)) > 1 and not vlasnyi and not poruch:                           # кілька актів тієї самої справи
            uvahy.append(f"поруч дати кількох актів цієї справи ({', '.join(map(ua, dict.fromkeys(akta)))}): не видно, котрого рішення посилання")
        elif o['data'] in akta and bilia and o['data'] not in bilia and not (poruch and len(set(akta)) > 1):    # «рішення у справі № А від … залишено без змін постановою від …»
            uvahy.append(f"дата: біля номера справи — {', '.join(map(ua, bilia[:3]))}, а дату з реєстру {ua(o['data'])} названо окремо; звірити, котрого рішення посилання")
        elif bilia and o['data'] not in akta:
            dd = bilia
        elif o['data'] in dd and o['data'] not in akta:
            uvahy.append(f"дату {ua(o['data'])} поруч названо, але не видно, що це дата рішення")
        elif o['data'] in dd and not vlasnyi:
            riven, t = bez_vlasnoi_daty(x, dzh, k, o['data'])
            if riven:
                (uvahy if riven == 2 else zauvahy).append(t)
    if k and not vlasnyi and k in map(kliuch_porivniannia, nom) and susidnia_sprava(x, k):
        uvahy.append(f"посилання стоїть одразу після № {susidnia_sprava(x, k)}, а веде на рішення в іншій справі")
    if vlasnyi and not dd and not daty(x['napys']):          # дата поруч, а не в самому посиланні — для перегляду
        poruch = {v: d for v, d in (('перед посиланням', data_pered_nomerom(x, k)), ('одразу після посилання', data_poruch(x))) if d}
        if not poruch and data_riadka(x, k):                 # у таблиці — лише коли біля самого посилання дати немає
            poruch = {'у рядку таблиці': data_riadka(x, k)}
        if poruch and set(poruch.values()) != {o['data']}:
            uvahy.append(f"дата: у реєстрі {ua(o['data'])}, у документі " + ' і '.join(f'{ua(d)} ({v})' for v, d in poruch.items()))
        if poruch:
            dd = [*poruch.values(), o['data']]
    if not o['data']:
        pass
    elif not dd:
        bez_daty = True
    elif o['data'] not in dd:
        (pomylky if vlasnyi else uvahy).append(f"дата: у реєстрі {ua(o['data'])}, у документі {', '.join(map(ua, dd[:3]))}")
    nazva, kody = nazvanyi_vyd(x, dzh, o['data'])
    kod = str(r.get('judgment_code') or '')
    if kod and kody and kod not in kody:                     # номер і дата збіглися, а акт названо інакше: рішення й ухвалу часто ухвалюють того самого дня
        uvahy.append(f"вид акта: у реєстрі — {NAZVY_VYDIV.get(kod, kod)}, у документі — «{nazva}»")
    elif kod in ('5', '6', '10') and not kody:
        nazvano = re.search('думк' if kod == '10' else 'ухвал', x['napys'] + x['kontekst'] + x.get('riadok_tekst', ''), re.I)
        toho_dnia = {str(a.get('judgment_code')) for a in akty or () if (a['adjudication_date'] or '')[:10] == o['data']} & {'1', '2', '3'}
        if toho_dnia or not nazvano and (bez_daty or kod == '10'):             # номер без уточнення означає рішення по суті; з датою — лише коли того самого дня є й воно
            uvahy.append(f"посилання веде на акт виду «{NAZVY_VYDIV[kod]}», а документ цього не каже" + (f"; того самого дня в цій справі є й {' і '.join(NAZVY_VYDIV[v] for v in sorted(toho_dnia))}" if toho_dnia else '') + '; звірити')
    naz = nazvanyi_sklad(x['napys']) if vlasnyi else ''
    if naz and o['sklad'] and RANH[naz] != RANH[o['sklad']]:
        t = f"склад суду: за шапкою — {o['sklad'].rstrip('?')}, у документі — {naz}"
        (uvahy if o['sklad'] == 'колегія?' and naz == 'палата' else pomylky).append(t + (f' (суддів у шапці — {suddiv}; звірити)' if o['sklad'] == 'колегія?' else ''))
    elif o['sklad'] == 'колегія?':
        uvahy.append(f'у шапці — колегія, але суддів {suddiv}: імовірно, палата; звірити')
    elif not naz and vlasnyi and RANH.get(o['sklad'], 0) > 0 and x['doc_id'] not in nazvani:
        uvahy.append(f"рішення ухвалила {o['sklad']}, у документі цього не названо")
    bez = str(r['court_code']).startswith('99') and not o['sklad']
    if bez:
        uvahy.append('склад суду не перевірено: ' + ('у шапці не розпізнано' if tekst else 'тексту немає'))
    zab = zaborony.get(k, [])
    tochni = [z for z in zab if z[0] in ('', o['data'])]
    if zab and not tochni:
        uvahy.append(f"інше рішення в цій справі — на аркуші «Не цитувати» ({zab[0][2]}, від {ua(zab[0][0])})")
    if tochni:
        pomylky.append(f"{tochni[0][2]}: не цитувати" + (f"; чинне — {tochni[0][1]}" if tochni[0][1] else ''))
    o['stan'] = 'НЕ ЦИТУВАТИ' if tochni else 'РОЗБІЖНІСТЬ' if pomylky else 'увага' if uvahy else 'збіг'
    if (bez or not tekst) and o['stan'] == 'увага':
        o['stan'] = 'не перевірено'
    o['zvireno'] = '' if o['stan'] != 'збіг' else 'лише номер' if bez_daty else 'номер, дата, вид акта' if kod in kody else 'номер, дата'
    o['dokaz'] = '; '.join(f"{ua(d)} — {KLASY_DAT[klas]}{f' («{n}»)' if n else ''}" for d, klas, n in dict.fromkeys((daty(m[0])[0], *rol_daty(dzh, *m.span())) for m in DATA.finditer(dzh)))[:500]
    o['prymitka'] = '; '.join(pomylky + uvahy + zauvahy + ['дату не названо'] * bez_daty)
    return o


def zapusk(argy):
    r = subprocess.run([sys.executable, '-I', os.path.join(TUT, 'edrsr_vybirka.py'), *argy], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"edrsr_vybirka.py {argy[0]}: код {r.returncode}. Перевірку не виконано — це не означає, що реквізити правильні.\n{(r.stderr or r.stdout)[-1500:]}")


def tsv(shliakh):
    csv.field_size_limit(10 ** 8)
    with open(shliakh, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def zavantazhyty(nomery, teka):
    os.makedirs(teka, exist_ok=True)
    usi, texts = [], os.path.join(teka, 'texts')
    for i in range(0, len(nomery), PACHKA):
        out = os.path.join(teka, f'doc_{i // PACHKA}.tsv')
        if os.path.exists(out):
            os.remove(out)                                   # інакше порожній результат узяв би файл попереднього запуску
        zapusk(['doc', '--id', ','.join(nomery[i:i + PACHKA]), '--out', out])
        rr = tsv(out) if os.path.exists(out) else []
        usi += rr
        if rr:
            zapusk(['texts', '--in', out, '--dir', texts])
    return usi, texts


def akty_sprav(rr, teka):
    """1.8.0: усі акти справ, на рішення в яких є посилання, — щоб бачити, чи немає того самого дня іншого. {ключ справи: [рядки]} або None — не вдалося."""
    spr = sorted({r['cause_num'] for r in rr if r['cause_num']})
    if not spr:
        return {}
    roky = [int(n) + (2000 if len(n) == 2 else 0) for n in (re.search(r'/(\d{4}|\d{2})(?!.*/)', s) and re.search(r'/(\d{4}|\d{2})(?!.*/)', s)[1] for s in spr) if n]
    roky = [r for r in roky if 2006 <= r <= dt.date.today().year] or [2006]
    f, out = os.path.join(teka, 'spravy.txt'), os.path.join(teka, 'akty_sprav.tsv')
    os.makedirs(teka, exist_ok=True)
    with open(f, 'w', encoding='utf-8') as h:
        h.write('\n'.join(spr))
    if os.path.exists(out):
        os.remove(out)
    try:
        zapusk(['meta', '--years', f'{min(roky)}-{dt.date.today().year}', '--case-file', f, '--include-removed', '--out', out])
        return za_spravoiu(tsv(out))
    except (SystemExit, OSError) as e:
        print(f'Акти справ не завантажено: {str(e)[-300:]}', file=sys.stderr)
        return None


def za_spravoiu(rr):
    o = {}
    for r in rr:
        o.setdefault(kliuch_porivniannia(r['cause_num'] or ''), []).append(r)
    return o


def zvit(rr, bez_posylan, dokumenty, zaborony_e, akty_e=True):
    bez_daty = any(r.get('zvireno') == 'лише номер' for r in rr)
    lich = {s: sum(r['stan'] == s for r in rr) for s in ('НЕ ЦИТУВАТИ', 'РОЗБІЖНІСТЬ', 'увага', 'не перевірено', 'збіг')}
    o = [f"# Перевірка посилань на ЄДРСР: {', '.join(map(os.path.basename, dokumenty))}", '',
         f"perevirka_posylan.py {VERSIIA}, {dt.date.today():%d.%m.%Y}. Посилань: {len(rr)}, різних рішень: {len({r['doc_id'] for r in rr})}. " + ', '.join(f'{k}: {v}' for k, v in lich.items()) + '.' + (f" Зі «збігів» лише за номером, без дати: {sum(r.get('zvireno') == 'лише номер' for r in rr)} — котрого саме рішення в справі посилання, не підтверджено." if bez_daty else ''), '']
    for s in ('НЕ ЦИТУВАТИ', 'РОЗБІЖНІСТЬ', 'не перевірено', 'увага'):
        hr = {}
        for r in rr:
            if r['stan'] == s:
                hr.setdefault((r['fail'], r['doc_id'], r['prymitka']), []).append(r)
        if hr:
            o += [f'## {s}: {lich[s]}', '']
            o += [f"- № {x[0]['sprava'] or '?'} від {ua(x[0]['data']) or '?'}: {x[0]['prymitka']}. {f}, {'; '.join(dict.fromkeys(r['de'] for r in x))[:200]}. https://reyestr.court.gov.ua/Review/{i}\n  «{(x[0]['napys'] or x[0]['kontekst'])[:200]}»" for (f, i, _), x in hr.items()]
            o.append('')
    if bez_posylan:
        o += [f'## Справи з аркушів «Не цитувати», згадані без посилання: {len(bez_posylan)}', ''] + [f'- № {s} ({f}): {a}; чинне — {z or "не вказано"}' for f, s, a, z in bez_posylan] + ['']
    return '\n'.join(o + ['## Межі перевірки', '', '- Зміст позицій, їх чинність і рішення, названі без посилання на ЄДРСР, не перевірено.',
                          *([] if akty_e else ['- Акти справ не завантажено: чи є того самого дня в справі інший акт (ухвала й постанова), не перевірено.']),
                          *([] if zaborony_e else ['- Аркушів «Не цитувати» не задано (--tablytsia): справи, від яких відступлено, не шукалися.'])]) + '\n'


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--dokument', required=True, nargs='+')
    a.add_argument('--tablytsia')
    a.add_argument('--teka', default='posylannia_dani')
    a.add_argument('--out', default='posylannia')
    a.add_argument('--in', dest='vkhid')
    a.add_argument('--dir', dest='teksty')
    a.add_argument('--akty', help='готовий перелік актів цих справ (edrsr_vybirka.py meta --case-file … --include-removed); без нього скрипт завантажує його сам')
    a.add_argument('--bez-aktiv', action='store_true', help='не завантажувати актів справ: чи є того самого дня інший акт, не перевіряється')
    a.add_argument('--version', action='version', version=VERSIIA)
    x = a.parse_args(argv)
    if bool(x.vkhid) != bool(x.teksty):
        a.error('--in і --dir задаються разом')
    zab = ne_tsytuvaty(x.tablytsia) if x.tablytsia else {}
    usi, bez, nazvani = [], [], {}
    for d in x.dokument:
        pp, tekst = posylannia(d)
        f = os.path.basename(d)
        usi += [dict(p, fail=f) for p in pp]
        nazvani[f] = {p['doc_id'] for p in pp if RANH.get(nazvanyi_sklad(p['napys']) or sklad_poruch(p), 0) > 0}
        z_posylanniam = {kliuch_porivniannia(s) for p in pp for s in spravy(p['napys'] or p['kontekst'])}
        bez += [(f, s, zab[kliuch_porivniannia(s)][0][2], zab[kliuch_porivniannia(s)][0][1]) for s in spravy(tekst) if kliuch_porivniannia(s) in zab and kliuch_porivniannia(s) not in z_posylanniam]
    if not usi:
        sys.exit('Посилань на reyestr.court.gov.ua/Review/… у документі не знайдено: перевіряти немає чого (це не означає, що реквізити правильні).')
    nomery = sorted({p['doc_id'] for p in usi if int(p['doc_id']) >= DAVNI})
    dok, texts = (tsv(x.vkhid), x.teksty) if x.vkhid else zavantazhyty(nomery, x.teka) if nomery else ([], '')
    reiestr, teksty = {r['doc_id']: r for r in dok}, {}
    for i in nomery:
        p = os.path.join(texts, f'{i}.txt')
        if os.path.exists(p):
            with open(p, encoding='utf-8', errors='replace') as f:
                teksty[i] = f.read()
    akty = za_spravoiu(tsv(x.akty)) if x.akty else None if x.bez_aktiv or x.vkhid else akty_sprav(dok, x.teka)
    spr = lambda p: kliuch_porivniannia((reiestr.get(p['doc_id']) or {}).get('cause_num') or '')
    rr = [zvirka(p, reiestr.get(p['doc_id']), teksty.get(p['doc_id'], ''), zab, nazvani[p['fail']], None if akty is None else akty.get(spr(p), [])) for p in usi]
    z = zvit(rr, bez, x.dokument, bool(x.tablytsia), akty is not None)
    with open(x.out + '.md', 'w', encoding='utf-8') as f:
        f.write(z)
    with open(x.out + '.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['stan', 'fail', 'de', 'doc_id', 'sprava', 'data', 'sklad', 'prymitka', 'napys', 'kontekst', 'zvireno', 'dokaz'], delimiter='\t', extrasaction='ignore')
        w.writeheader()
        w.writerows({k: re.sub(r'\s+', ' ', v)[:1000] if isinstance(v, str) else v for k, v in r.items()} for r in rr)
    print(z)


if __name__ == '__main__':
    main()
