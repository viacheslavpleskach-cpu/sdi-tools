#!/usr/bin/env python3
"""Аналіз руху справ судді за всіма документами ЄДРСР (рішення + ухвали).

Автор: В'ячеслав Плескач. Версія 1.10.0 (22.12.2026; аудит ЄДРСР, № 70–73; патч аудитора r4.patch і доповнення): 1) № 70 —
закриття виконавчого провадження чи розгляду допоміжної заяви, дія щодо одного з відповідачів, скасування іншого акта, відмова
прийняти відмову від позову — лише сумнів; застереження «у разі …», «якщо …» і роз'яснення — не дія. 2) № 71 — цитати в ухвалах
про описку, роз'яснення, скасування не враховуються; незакриті лапки — сумнів. 3) № 72 — сумнівні акти перевіряються і в змішаних
комбінаціях; якщо від них залежить і стан «без відкриття», — «не встановлено». 4) № 73 — відкрито провадження одного виду, а
кінцеві акти — лише в іншому («2/…» і «2-о/…») — «не встановлено».
Версія 1.9.0 (22.12.2026; аудит ЄДРСР, № 67–68): 1) № 67 — вид акта за головною дією речення
резолютивної частини та її предметом (позов, провадження, справа), а не за словами поруч: «Цивільну справу за позовом … передати
на розгляд до …», «Позовну заяву … повернути» розпізнаються за будь-якої довжини переліку сторін; зустрічний позов, частина
вимог і допоміжні заяви — не кінцеві. Коли форма документа, зміст чи предмет дії суперечливі, uhv пише інший можливий вид
(vyd_inshyi) і причину (vyd_prymitka), а cases дає «не встановлено», якщо від цього залежить стан справи (сумнівні акти —
поодинці й усі разом; повернення чи відмова у відкритті після відкриття — теж сумнів). VYRISHENO (лише у vyd_inshyi) — заяву
вирішено в окремому провадженні за нею (6/…, 4-с/…, 2-п/…) або резолютивної частини не знайдено, хоча в тексті є кінцева дія. 2) № 68 — заголовки «УХВАЛИЛА»,
«ПОСТАНОВИЛИ», «НАКАЗУЮ» — zaholovky_akta.py. Таблиці видів до 1.9.0 — перезібрати (uhv). Розраховано на суд першої інстанції;
для апеляційного суду — лише повернення, відмова, закриття і вирішення апеляційної скарги.
Версія 1.8.0 (21.12.2026; аудит ЄДРСР, № 65–66): 1) № 65 (патч аудитора) — акти цього судді до END
звіряються за doc_id між таблицею видів і таблицею суду в обох напрямах; розбіжність чи нечитаний акт (NOTEXT) — «не
встановлено» з переліком (zvirka_aktiv, brakuie_doc_id, poza_sudom_doc_id, neprochytani_doc_id); без doc_id у таблиці суду —
попередження. Якщо актів бракує — <out>.povnyi_perelik.tsv: усі акти судді в цих справах (колонка brakuie), готовий вхід для
edrsr.py texts → uhv → cases. Справи судді, яких немає в таблиці видів, — попередження з кількістю. 2) № 66 (патч аудитора) —
«незавершена» після рішення → «не встановлено»; пізніші акти — pislia_rishennia_doc_id, їхнє провадження —
pislia_rishennia_provadzhennia (інше / те саме / не встановлено, з номером). 3) Кандидати на звірку: dzherelo_daty (поле, з
якого взято дату) і hrupa_zvirky — розподіл самому судді в день акта без дати розподілу (слідчий суддя); це лише
групування: рядок і стан «не встановлено» лишаються. Версія 1.7.2 (21.12.2026; патч аудитора, № 61–64): протокол після END не впливає на зріз на
раніші дати; протокол без дати розподілу або з датою, відмінною від distribution_start, не відкидається (протоколи
визначення слідчого судді ДСА публікує без distribution_start — для них правила 1.7.0 не діють, стан «не встановлено»);
номер провадження з кодом суду і без нього — сумісні; код суду — лише додатне число; інше провадження відкидається
лише після дня останнього акта. Версія 1.7.1 (21.12.2026): порядок слів у ПІБ — спільна функція kliuch_spravy.py 1.2.0
(додано «Анжеліка БАБИЧ»: ім'я і прізвище великими; «Ілліч» у будь-якій позиції). Версія 1.7.0 (21.12.2026; контроль R4 на реальних протоколах): 1) ПІБ «Ім'я По батькові Прізвище»
— так записано доповідача у ≈73 % протоколів ДСА 2026 р. (516 із 596 судів) — читалося з ім'ям замість прізвища, тож суддю
не впізнавали і перевірка повернення справи (№ 60) на справжніх даних не діяла: повернену справу могло бути названо
«передана»; 2) розподіл самому судді в день його останнього акта — не ознака передачі (слідчий суддя отримав і вирішив
клопотання того самого дня); 3) протокол іншого провадження відкидається, якщо номер прочитано в КОЖНОМУ акті судді у
справі, жоден не збігається і це провадження ніколи не розподіляли цьому судді (uhv пише колонку nomer_provadzhennia;
той самий індекс з іншим роком — лишається сумнів, бо номер міг змінитися з новим роком); 4) у файлі кандидатів — nomer_provadzhennia_aktiv і zbih_provadzhennia, у таблиці
справ — protokoly_vidkynuto (що і чому не враховано). Версія 1.6.1 (21.12.2026; аудит ЄДРСР, контроль R4, № 60, патч аудитора): виняток 1.6.0 для
послідовних самовідводів міг сховати звірене повернення справи цьому судді (повернення шукалося лише серед незвірених
рядків, порожній доповідач проходив). Тепер кожен протокол після акта перевіряється на повернення й суперечності:
підстава передачі — перший звірений розподіл; пізніший розподіл без звірки допускається лише в тому самому провадженні,
з відомим доповідачем з повними ініціалами, що не є цим суддею, і без інших зауважень; повернення, порожній доповідач
(зокрема протокол «неможливості розподілу»), інше провадження, різні доповідачі одного дня — «не встановлено»; новий
розподіл після повернення — ручна звірка. На реальному зрізі (Вовк С. В., 935 справ) змінилася одна справа: «передана» →
«не встановлено» через пізніший протокол неможливості розподілу без доповідача.
Версія 1.6.0 (21.12.2026; аудит ЄДРСР, рецензія R4, № 50–52, патч аудитора): ручні звірки — окремими
копіями --zvirka поверх повного --protokoly (усі хвилі того самого зрізу; кожна звірка накладається лише за однозначним
збігом усіх полів протоколу; змінений, відсутній чи неоднозначний рядок і різні zvireno_doc_id одного протоколу — зупинка);
файл кандидатів як --protokoly — зупинка (№ 50: повтор лише з кандидатами повертав уже передану справу до незавершених);
вхід, що збігається з виходом чи файлом кандидатів, — зупинка до першого запису (№ 51); код суду має бути додатним числом —
«0», «000» — «некоректний код суду», «не встановлено» (№ 52). Понад патч (перевірка на реальних протоколах Печерського
районного суду): перший після акта судді звірений протокол підтверджує передачу і тоді, коли за ним ідуть нові повторні
розподіли між іншими суддями (послідовні самовідводи) — якщо жоден пізніший протокол не повертає справу цьому судді чи
особі з неповними ініціалами, а раніших незвірених протоколів після акта немає. Версія 1.5.1 (21.12.2026): код суду — спільний kliuch_spravy.kod_sudu (поведінка та сама).
Версія 1.5.0 (21.12.2026; незалежний аудит ЄДРСР, рецензія раунду 3, № 33): «передана» —
лише за протоколом повторного розподілу, звіреним вручну з актом судді (колонка zvireno_doc_id = doc_id акта), того
самого суду (код без нулів попереду), з номером провадження й датою розподілу, без апеляції, касації чи відводу, з
одним провадженням серед кандидатів; повернення тому самому судді, неповні ініціали, кілька кандидатів, протокол без
дати чи того самого дня — «не встановлено» (pending лише для «незавершена»); злиті ініціали («Вовк СА») розбираються.
Протоколи справ, де стан не встановлено через протоколи, — у <out>.peredacha_na_zvirku.tsv: усі поля протоколу,
причини (prychyny; lyshe_zvirka = так, якщо бракує лише ручної звірки), doc_id останніх актів судді, порожня
колонка zvireno_doc_id — заповнити після звірки й передати копію через --zvirka разом з повним --protokoly.
Версія 1.4.0 (20.12.2026; незалежний аудит ЄДРСР № 30): обмін між кроками — TSV, а не pickle
(pd.read_pickle виконує код із файла, а обидва шляхи приходили з командного рядка без перевірки походження); вхідні
таблиці перевіряються за схемою — обов'язкові колонки, doc_id лише цифри, дата ухвалення — дата, вид ухвали — з відомого
переліку; файли .pkl / pickle не читаються (повторити крок uhv). Версія 1.3.0 (20.12.2026): ключ справи версії 2 — спільний kliuch_spravy.py (будь-яке тире — «-»; незалежний аудит ЄДРСР № 10). Версія 1.2.0 (20.12.2026; незалежний аудит ЄДРСР, № 1): документи інших суддів беруться
лише до END включно (раніше акт іншого судді, ухвалений ПІСЛЯ дати зрізу, змінював стан на дату зрізу); сам пізніший акт
іншого судді вже не означає «передано іншому» — це стан «не встановлено» з датою цього акта; «передано» — лише за
протоколом автоматизованого розподілу (--protokoly), з датою й суддею-доповідачем як підставою; той самий суддя в іншому
записі ПІБ («Вовк С. В.» / «Вовк Сергій Володимирович») не вважається іншим суддею. У результаті — колонки stan
(завершена / незавершена / передана / не встановлено / без відкриття), pidstava, inshyi_akt, zriz.
Версія 1.1 (14.11.2026): дата оцінки END — параметр (раніше була жорстко 15.12.2022, день ліквідації ОАСК).

1) edrsr_vybirka.py meta --court <код> --judge "<Суддя І. Б.>" (усі форми) → TSV; texts → TXT.
2) python3 -I ukhvaly_stan_sprav.py uhv   <tsv> <txtdir> <kinds.tsv>
   — вид кожної ухвали за резолютивною частиною (OPEN, CLOSE, LEAVE, RETURN, SUSPEND, EVIDENCE …).
3) python3 -I ukhvaly_stan_sprav.py cases <kinds.tsv> <усі_документи_суду.tsv> "<Суддя>" <cases.tsv> [END РРРР-ММ-ДД]
        [--protokoly <протоколи.tsv> [--zvirka <копія_звірки.tsv>] ...]
   — стан кожної справи на END: завершена / незавершена / передана іншому судді (лише за протоколом) /
   не встановлено (є пізніший акт іншого судді до END, протоколу немає); днів без документів.
   END — дата, станом на яку оцінюється стан (типово — сьогодні; для ОАСК — 2022-12-15). Документи після END не
   враховуються ні в справах судді, ні в документах інших суддів.
   <усі_документи_суду.tsv> — результат edrsr_vybirka.py meta по суду (колонки judge, cause_num, adjudication_date).
   Усі таблиці — TSV (UTF-8); з 1.4.0 pickle не читається й не пишеться.
   <протоколи.tsv> — результат protokoly_poshuk.py --case-file/--court … --out (колонки case_number, reporting_judge,
   date_any). Для передачі потрібні court_code, proc_number, distribution_start, protocol_type і zvireno_doc_id.
   Останнє поле додається лише після звірки суду, інстанції, ролі, провадження та підстави передачі з актом
   у першій таблиці. Значення — doc_id цього акта. Не заповнювати за одним лише номером справи.
Незавершена справа: суддя відкрив/прийняв провадження, а до END немає підсумкового акта
(рішення, закриття провадження, залишення позову без розгляду, повернення, відмова у відкритті,
передача за підсудністю) або після нього провадження продовжено, і до END немає акта іншого судді в цій справі.
Акт іншого судді сам собою передачі не доводить (заміна на час відпустки, інше провадження, слідчий суддя, інша роль) —
такі справи не зараховуються ні до незавершених, ні до переданих: стан «не встановлено», у висновок — лише з протоколом.
Перевірка: такі справи мають з'являтися в документах інших судів у наступних роках.
"""
import sys, os, re, html
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kliuch_spravy as ks  # noqa: E402  (аудит ЄДРСР № 10: ключ справи версії 2)
import zaholovky_akta as za  # noqa: E402  (аудит ЄДРСР, № 68: спільні заголовки частин акта)


# 1.9.0 (№ 68): заголовки в жіночому роді й множині, «НАКАЗУЮ» тощо — спільний модуль; до 1.9.0 — лише «УХВАЛИВ / ПОСТАНОВИВ /
# ВИРІШИВ», тож в актах суддів-жінок і колегій читалися лише останні 1 200 знаків.
RES = za.REZ


def rezoliutyvna_poch(t):
    """Де починається зміст резолютивної частини; None — ні заголовка, ні «Керуючись …»."""
    p = za.pochatok_rez(t)
    return p[1] if p else None


def clean(t):
    if re.search(r'<(html|meta|body|!--)', t[:5000], re.I):
        t = re.sub(r'(?is)<(style|script|head)[^>]*>.*?</\1>', ' ', t)
        t = re.sub(r'(?s)<!--.*?-->', ' ', t)
        t = re.sub(r'<[^>]+>', ' ', t)
        t = html.unescape(t)
    t = t.replace('`', "'").replace('’', "'").replace('ʼ', "'")
    return re.sub(r'\s+', ' ', t)


def resol(t):
    i = rezoliutyvna_poch(t)
    return t[i:i + 1500] if i is not None else t[-1200:]


def kind(r, bez_kintsevykh=False):
    s = r.lower()
    head = s[:600]
    if bez_kintsevykh:
        head = re.sub(r'закрити|залишити\s+без\s+розгляду|повернути|передати|направити|відмовити', ' ', head)
    if re.search(r'відмовити\s+(у|в)\s+відкритті|(у|в)\s+відкритті\s+провадження[^.]{0,300}відмовити', head): return 'REFUSE_OPEN'
    if re.search(r'передати[^.]{0,160}(за\s+підсудністю|за\s+територіальною)|направити[^.]{0,120}за\s+(територіальною\s+)?підсудністю', head): return 'TRANSFER'
    if re.search(r'закрити\s+провадження', head) and 'підготовче' not in head[:80]: return 'CLOSE'
    if re.search(r'(позов\w*\s+заяв\w*|позов|адміністративн\w+\s+справ\w*)[^.]{0,150}залишити\s+без\s+розгляду|залишити\s+без\s+розгляду[^.]{0,60}(позов|адміністративн\w+\s+справ)', head) and not re.search(r'забезпеч', head[:250]):
        return 'LEAVE'
    if re.search(r'(позовну\s+заяву|позов)[^.]{0,80}повернути|повернути[^.]{0,80}позовн', head): return 'RETURN'
    if re.search(r'відкрити\s+(\w+\s+){0,3}провадження|відкрити\s+провадження|прийняти\s+позовну\s+заяву\s+до\s+розгляду', head) and not re.search(r'апеляц', head[:200]): return 'OPEN'
    if re.search(r'прийняти\s+(адміністративну\s+)?справу[^.]{0,60}до\s+(свого\s+)?провадження|прийняти\s+до\s+(свого\s+)?провадження', head): return 'ACCEPT'
    if 'без руху' in head: return 'NO_MOTION'
    if re.search(r'зупинити\s+провадження', head): return 'SUSPEND'
    if re.search(r'поновити\s+провадження', head): return 'RESUME'
    if re.search(r"об'єднати", head): return 'JOIN'
    if re.search(r'відвід|самовідвід', head): return 'RECUSAL'
    if re.search(r'витребувати|зобов\'язати[^.]{0,80}(надати|подати)', head): return 'EVIDENCE'
    if re.search(r'загального\s+позовного\s+провадження|спрощеного\s+позовного', head): return 'PROC_FORM'
    if re.search(r'призначити[^.]{0,80}(засідання|розгляд)|закрити\s+підготовче', head): return 'HEARING'
    if re.search(r'описк|арифметичн|роз\'ясн', head): return 'POST'
    if re.search(r'судов\w+\s+контрол|звіт|виконавч\w+\s+(лист|документ)|замін\w+\s+(сторон|стягувач|боржник)', head): return 'ENFORCE'
    if re.search(r'забезпеч', head): return 'SECURE'
    if re.search(r'апеляційн', head): return 'APPEAL'
    if re.search(r'залучити|третьої\s+особи|третьою\s+особою', head): return 'PARTY'
    if re.search(r'клопотанн|заяв', head): return 'MOTION'
    return 'OTHER'


# ---- № 67 (1.9.0): кінцева дія — за реченням резолютивної частини, а не за відстанню між словами у перших 600 знаках
KINTSEVI = {'CLOSE', 'LEAVE', 'TRANSFER', 'REFUSE_OPEN', 'RETURN'}
_SKOR = re.compile(r"(?:^|[\s(«\"])(?:м|вул|просп|пр|пр-т|бульв|бул|буд|кв|оф|обл|р|рр|ст|ч|чч|п|пп|гр|грн|коп|тис|млн|ім|с|смт|корп|пров|пл|к"
                   r"|кім|каб|див|ін|т|д|о|у|год|хв|ун|юр|літ|під|зал|тел|прим|р-н|абз|[А-ЯІЇЄҐ])$")
_SLUZHB = re.compile(r"^\W*(?:\d+\W+)?(?:ухвал\w*\s+(?:суду\s+)?(?:набирає|може|оскарж|є\s+оста|остаточн)|апеляційн\w+\s+скарг\w+\s+"
                     r"(?:на|може|пода)|повний\s+текст|суддя\b)", re.I)
_CHASTKOVO = re.compile(r"зустрічн|\b[ву]\s+(?:цій\s+|іншій\s+)?частин[іи]\b|щодо\s+вимог|решту\s+вимог|спільного\s+розгляду", re.I)
_DOPOMIZHNA = re.compile(r"забезпеч|відвод|відвід|відеоконференц|експерт|витребув|залучен|процесуальн\w+\s+строк|заочн|описк|відстроч|розстроч"
                         r"|виконавч\w+\s+(?:лист|документ|напис|провадж)|судов\w+\s+(?:витрат|збор)|збільшен|зменшен|змін\w+\s+(?:предмет|підстав)|додатков\w+\s+рішен|зупинен"
                         r"|поновлен\w+\s+провадж|доказ|ознайомл|свідк|переклад|відкладен|роз'яснен|правонаступ"
                         r"|замін\w+\s+(?:сторон|відпов|позив|стяг|борж)", re.I)
_HOLOVNYI = re.compile(r"^\W*(?:\d+\W+)?(?:уточнен\w+\s+)?(?:позовн\w+(?:\s+заяв\w*)?|(?:адміністративн\w+\s+)?позов\w*|провадженн\w*"
                       r"|(?:цивільн|адміністративн|господарськ|кримінальн)\w+\s+(?:справ|провадж)\w*|справ[уи]\b|матеріал\w*"
                       r"|[ув]\s+зв'язку\s+з\s+непідсудніст\w+\s+справ)", re.I)
# суд апеляційної інстанції: повернення чи залишення без розгляду самої апеляційної скарги закінчує його провадження
_APEL_SKARHA = re.compile(r"^\W*(?:\d+\W+)?апеляційн\w+\s+скарг\w+\s.*(?:повернути|залишити\s+без\s+розгляду|без\s+розгляду)\b"
                          r"|^\W*(?:\d+\W+)?відмовити\s+[ув]\s+прийнятті\s+апеляційн", re.I | re.S)
_APEL_PO_SUTI = re.compile(r"^\W*(?:\d+\W+)?апеляційн\w+\s+скарг\w+\b.*(?:без\s+задоволення|\bзадовольнити)\b", re.I | re.S)
_INSHYI = re.compile(r"^\W*(?:\d+\W+)?(?:заяв\w*|скарг\w*|клопотанн\w*|поданн\w*)", re.I)
_DIIA_HOLOVNA = re.compile(r"(?:закрити|залишити|повернути|передати|направити|відмовити)\W+(?:\w+\W+){0,6}?(?:позовн\w+\s+заяв|позов|провадженн"
                           r"|справ|матеріал)|\bповернути\b.{0,250}?\bпозовн\w+\s+заяв", re.I)


# «Повернути (кому) скаргу …», «залишити без розгляду заяву …» — дієслово попереду
_INSHYI_DIIA = re.compile(r"^\W*(?:\d+\W+)?(?:повернути|залишити\s+без\s+розгляду)\b(?!.{0,250}?позовн\w+\s+заяв).{0,200}?\b"
                          r"(?:заяв|скарг|клопотан|подан)", re.I)


# № 70: слова кінцевої дії є, але основного розгляду вони не закінчують (або це не встановлено) — лише інший можливий вид
_NE_OSNOVNE = re.compile(
    r"\b(?:закрити\s+виконавче\s+провадження|виконавче\s+провадження.{0,120}?\bзакрити"
    r"|закрити\s+провадження\s+(?:з|із)\s+розгляду\s+(?:заяви|клопотання)\s+про\s+відвід"
    r"|(?:не|чи)\s+закрити\s+провадження|провадження.{0,100}?\bне\s+закрити)\b"                                       # патч аудитора
    r"|\b[ув]\s+прийнятті\s+(?:відмови\s+від|заяв\w*\s+про\s+(?:збільшен|зменшен|змін|відмов|уточнен))"
    r"|провадження\s+(?:за|з|із|по)\s+(?:розгляду\s+)?(?:(?:заяв|клопотан|поданн)\w*\s.{0,120}?(?:перегляд|забезпеч|експертиз|відвід|відвод"
    r"|нововиявлен|судов\w+\s+витрат)|нововиявлен)"
    r"|провадження\b.{0,200}?\bщодо\s+(?:відповідач|позивач)|\bпродовжити\b"
    r"|позов\w*(?:\s+заяв\w*)?\s+треть\w+\s+ос[оі]б"
    r"|\bскасувати\s+(?:ухвал|рішен|постанов)\w*"
    r"|(?:закрити|повернути|передати)\s+неможливо", re.I | re.S)
# застереження на майбутнє («у разі неусунення недоліків … повернути») — не дія цього акта
_UMOVA = re.compile(r"\W*\b(?:а\s+)?(?:[ув]\s+(?:іншому\s+)?разі|якщо)\b.*$", re.I | re.S)
_VYPRAVLENNIA = re.compile(r"\b(?:виправити|виправлення)\s+опис|роз.яснити\s+(?:резолютивн|ухвал|рішен|постанов|судов)"
                           r"|\bскасувати\s+(?:ухвал|рішен|постанов)", re.I)
_LAPKY = re.compile(r'«[^«»]*»|„[^„“”]*[“”]|“[^“”]*”|"[^"]*"')


def bez_tsytat(rez):
    """№ 71: (текст без цитат, чи лишилися незакриті лапки). В ухвалі про виправлення описки, роз'яснення чи скасування іншого акта
    цитується чужий текст, і дія в ньому — не дія цього акта. Вкладені лапки знімаються зсередини назовні."""
    for _ in range(5):
        nove = _LAPKY.sub(' ', rez)
        if nove == rez:
            break
        rez = nove
    return rez, bool(re.search(r'[«„“"]', rez))


def rechennia(t):
    """Речення резолютивної частини; крапка після скорочення («м.», «вул.», «О.») чи номера пункту речення не закінчує."""
    out, p = [], 0
    for m in re.finditer(r'[.;]\s+(?=[А-ЯІЇЄҐ0-9«"])', t):
        lva = t[p:m.start()]
        if t[m.start()] == '.' and (_SKOR.search(lva[-12:]) or re.fullmatch(r'\W*\d{1,2}', lva)):
            continue
        out.append(lva.strip())
        p = m.end()
    out.append(t[p:].strip())
    return [x for x in out if x]


def kintseva_diia(s):
    """Кінцева дія одного речення або None."""
    x = s.lower()
    if re.search(r'(?:відмовити|відмовлено)\s+[ув]\s+(?:відкритті|прийнятті)|[ув]\s+відкритті\s+провадження.*відмовити', x):
        return 'REFUSE_OPEN'
    if re.search(r'^\W*(?:\d+\W+)?[ув]\s+задоволенні|залишити\s+без\s+задоволення|\bвідмовити\b', x) and not _HOLOVNYI.search(s):
        return None                                    # «клопотання про закриття провадження — відмовити»
    if re.search(r'\bприпинити\s+провадження|провадження\b.{0,300}\bприпинити\b', x) and 'виконавч' not in x:
        return 'CLOSE'
    if re.search(r'закрити\b', x) and 'провадж' in x and not re.search(r'підготовч|закрити\s+(?:судов\w+\s+)?(?:засідан|розгляд)', x):
        return 'CLOSE'
    if re.search(r'залишити\s+(?:.{0,400}\s)?без\s+розгляду', x):
        return 'LEAVE'
    if re.search(r'(?:передати|направити|надіслати|скерувати)\b.*(?:визначення|питання\s+про)\s+(?:\S+\s+)?підсудн', x):
        return 'TRANSFER?'                             # до суду вищої інстанції для визначення підсудності — ще не передача
    m = re.search(r'\b(?:справ[уи]|матеріали|позовн\w+\s+заяв\w)\b.*?(?:передати|направити|надіслати|скерувати)\b(.{0,160}?\bсуд[уі]?\b|.{0,160})', x) \
        or re.search(r'\b(?:передати|направити|надіслати|скерувати)\b(.*?підсудн\w+)', x)
    if m and re.search(r'підсудн|юрисдикц|(?:\bдо|на\s+розгляд)\s+.*\bсуд', m[1]) and not re.search(
            r"архів|апеляційн\w+\s+скарг|витребув|апеляційн\w+\s+суду.{0,40}$|експертиз|відділ|канцеляр|апарат|секретар|(?:повторн|автоматизован)\w+\s+розподіл", m[0]):
        # до Верховного Суду для визначення підсудності — ще не передача іншому суду
        return 'TRANSFER?' if 'верховного' in m[1] else 'TRANSFER'
    if re.search(r'повернути\b', x) and not re.search(r'повернути\s+(?:.{0,120}\s)?(?:судов\w+\s+зб[оі]р|сплачен|кошт|застав|майно|речов|держав|за\s+належн|власник|володільц)'
                                                         r'|судов\w+\s+зб[оі]р.*повернути', x):
        return 'RETURN'
    return None


def kintsevi_dii(rez, sumnivna_tsytata=False):
    """[(вид, чи це предмет справи, речення)]. Предмет — позов, провадження, справа; інакше (заява, скарга, клопотання) — лише
    можливо кінцева. Зустрічний позов, частина вимог і допоміжні заяви (забезпечення, відвід, витрати …) не враховуються.
    sumnivna_tsytata — межі цитати не встановлено: кінцеві дії лише можливі (№ 71)."""
    out = []
    for s in rechennia(rez):
        if re.match(r"\W*(?:\d+\W+)?роз.яснити\b", s, re.I):       # роз'яснення — не дія щодо справи
            continue
        s = _UMOVA.sub('', s)
        if _CHASTKOVO.search(s) and not _APEL_SKARHA.search(s):
            continue
        if _NE_OSNOVNE.search(s) or sumnivna_tsytata or (re.search(r'\bвиправити\b', s, re.I) and re.search(r'викла|замість|читати', s, re.I)):
            d = kintseva_diia(s)
            if d:
                out.append((d.rstrip('?'), False, s))
            continue
        if _APEL_SKARHA.search(s):
            out.append(('LEAVE' if 'без розгляду' in s.lower() and 'повернути' not in s.lower() else 'RETURN', True, s))
            continue
        if _SLUZHB.search(s):
            break
        d = kintseva_diia(s)
        if not d:
            continue
        inshyi = _INSHYI.search(s) or _INSHYI_DIIA.search(s)
        if _HOLOVNYI.search(s) or (not inshyi and (d == 'CLOSE' or _DIIA_HOLOVNA.search(s))):
            out.append((d.rstrip('?'), not d.endswith('?'), s))
        elif inshyi and not _DOPOMIZHNA.search(s):
            out.append((d.rstrip('?'), False, s))
    return out


def rezoliutyvna(t):
    """Резолютивна частина до 6 000 знаків і чи знайдено її заголовок."""
    i = rezoliutyvna_poch(t)
    return (t[i:i + 6000], True) if i is not None else (t[-1200:], False)


# Дія по суті у документі форми «Рішення» / «Постанова»
_PO_SUTI = re.compile(r"\b(?:задовольнити|задоволити|відмовити|стягнути|визнати|розірвати|зобов.язати|[ву]становити|усиновити|позбавити|скасувати|ухвалити"
                      r"|накласти|притягнути|звільнити|закрити|виправити|роз.яснити|змінити|замінити|поділити|виселити|оголосити|повернути)\b"
                      r"|залишити\s+без\s+(?:змін|розгляду)", re.I)


# Провадження, предмет яких — сама заява, подання чи скарга (виконання, скарга на виконавця, перегляд заочного рішення …)
_IND_ZAIAVA = re.compile(r"6|4с|2(?:п|с|в|во|др|р|і|и|ві|зз|сз|нк|к|від)")
_PROTSEDURNA = re.compile(r"відеоконференц|експерт|витребув|відвод|відвід|ознайомл|залучен|відкладен|участь\s+у\s+судов|доказ|свідк|зупинен"
                          r"|поновлен|продовжен|повідомлен\w+\s+сторін|забезпеч|третьої\s+особ|доступу\s+до", re.I)


_DIIA_BUD = re.compile(r"(?:задовольнити|відмовити|стягнути|закрити|припинити\s+провадж|повернути|передати|направити|надіслати|скерувати"
                       r"|без\s+розгляду)\b(?!\s+(?:суду|до\s+суду|учасник|відзив|докази))", re.I)
_POZOV_PO_SUTI = re.compile(r"^\W*(?:\d+\W+)?(?:(?:адміністративн\w+\s+)?позов(?:н\w+\s+(?:заяв|вимог)\w*)?\b.*\b(?:задовольнити|відмовити)\b"
                            r"|[ув]\s+задоволенні\s+(?:адміністративн\w+\s+)?позов(?:у|них\s+вимог)\b.*\bвідмовити\b)", re.I | re.S)


def pozov_po_suti(rez):
    """Ухвала за формою, а позов у ній вирішено по суті (форма в реєстрі буває помилковою в обидва боки)."""
    for s in rechennia(rez):
        if _SLUZHB.search(s):
            break
        if _POZOV_PO_SUTI.search(s) and not _CHASTKOVO.search(s):
            return True
    return False


def zaiavu_vyrisheno(rez):
    """Чи закінчено розгляд заяви, подання або скарги: задоволено, відмовлено, повернуто, залишено без розгляду, передано."""
    for s in rechennia(rez):
        if _SLUZHB.search(s):
            break
        if re.search(r"^\W*(?:\d+\W+)?(?:[ув]\s+задоволенні\s+|задовольнити\s+)?(?:заяв|подан|скарг|клопот)\w*", s, re.I) \
                and re.search(r"\bзадовольнити\b|\bвідмовити\b|без\s+(?:задоволення|розгляду)|\bповернути\b|\bпередати\b", s, re.I) and not _PROTSEDURNA.search(s):
            return True
    return False


def vyd_akta(forma, t, nomer=''):
    """№ 67: (вид, інший можливий вид, примітка). Інший вид непорожній, коли форма документа, зміст чи предмет дії суперечливі:
    cases перевіряє, чи залежить від цього стан справи."""
    forma = (forma or '').strip().lower()
    rez, zah = rezoliutyvna(t)
    tsytata = False
    if _VYPRAVLENNIA.search(rez):                 # № 71: цитований текст іншого акта не є новою дією
        rez, tsytata = bez_tsytat(rez)
        korotka = rez[:1500]
    else:
        korotka = resol(t)
    baza = kind(korotka)
    if baza in KINTSEVI:                          # слова кінцевої дії — лише в застереженні «у разі …», «якщо …»
        bez_umovy = '. '.join(filter(None, (_UMOVA.sub('', x) for x in rechennia(korotka))))
        if kind(bez_umovy) not in KINTSEVI:
            korotka, baza = bez_umovy, kind(bez_umovy)
    dii = kintsevi_dii(rez, tsytata)
    holovni = [d for d, h, _ in dii if h]
    if forma in ('вирок', 'судовий наказ'):
        return 'DECISION', '', ''
    if forma.startswith(('рішення', 'додаткове рішення', 'постанова')):
        if baza in ('OPEN', 'ACCEPT', 'NO_MOTION', 'SUSPEND', 'RESUME', 'HEARING', 'PROC_FORM', 'EVIDENCE', 'JOIN', 'RECUSAL') \
                and not _PO_SUTI.search(re.sub(r'\s+', ' ', rechennia(rez)[0] if rez.strip() else '')):
            return baza, 'DECISION', f'форма «{forma}», а зміст — {baza}'
        return 'DECISION', '', ''
    if holovni:
        return holovni[-1], '', ''
    if baza in KINTSEVI:
        # слова кінцевої дії є, але стосуються частини вимог, зустрічного позову чи допоміжної заяви
        return kind(korotka, bez_kintsevykh=True), baza, f'{baza} — за окремими словами, за реченням не підтверджено'
    if dii:
        return baza, dii[-1][0], f'{dii[-1][0]} щодо заяви, скарги чи клопотання — чи це предмет справи, не встановлено'
    if any(_APEL_PO_SUTI.search(x) for x in rechennia(rez)):          # ухвала апеляційного суду за наслідками перегляду
        return 'DECISION', '', ''
    if baza not in ('OPEN', 'ACCEPT', 'NO_MOTION') and pozov_po_suti(rez):
        return baza, 'DECISION', 'форма «ухвала», а позов вирішено по суті'
    vlasni = [x for x in (nomer or '').split() if not x.startswith('~')] or [x.lstrip('~') for x in (nomer or '').split()]
    ind = {a[0] for a in rozbir_provadzhennia(' '.join(vlasni))}      # «~» — лише згаданий у шапці номер
    if ind and all(_IND_ZAIAVA.fullmatch(i) for i in ind) and baza not in ('OPEN', 'ACCEPT', 'NO_MOTION') and zaiavu_vyrisheno(rez):
        return baza, 'VYRISHENO', 'заяву (подання, скаргу) вирішено в окремому провадженні за нею'
    if not zah and _DIIA_BUD.search(t):        # лист-виклик, збережений як ухвала, резолютивної частини не має — це не сумнів
        return baza, 'VYRISHENO', 'резолютивної частини не знайдено'
    return baza, '', ''


KINDS_VIDOMI = {'DECISION', 'NOTEXT', 'REFUSE_OPEN', 'TRANSFER', 'CLOSE', 'LEAVE', 'RETURN', 'OPEN', 'ACCEPT', 'NO_MOTION',
                'SUSPEND', 'RESUME', 'JOIN', 'RECUSAL', 'EVIDENCE', 'PROC_FORM', 'HEARING', 'POST', 'ENFORCE', 'SECURE',
                'APPEAL', 'PARTY', 'MOTION', 'OTHER'}   # 1.4.0: усі види, які пише крок uhv


def chytaty_tablytsiu(path, kolonky, imia, z_doc_id=False, z_kind=False):
    """1.4.0 (аудит ЄДРСР № 30): вхідна таблиця — лише TSV з перевіркою схеми. pickle (pd.read_pickle виконує код із
    файла) не читається; бракує колонки, doc_id не цифри, дата не дата, невідомий вид ухвали — зупинка з причиною."""
    with open(path, 'rb') as f:
        poch = f.read(2)
    if path.lower().endswith(('.pkl', '.pickle')) or poch[:1] == b'\x80':
        sys.exit(f'{imia}: {path} — файл pickle; з 1.4.0 таблиці лише TSV (pickle може виконати код). '
                 'Повторіть крок uhv (kinds.tsv) і візьміть результат meta (TSV) для документів суду.')
    df = pd.read_csv(path, sep='\t', dtype=str)
    brak = [c for c in kolonky if c not in df.columns]
    if brak:
        sys.exit(f'{imia}: у {path} немає колонок {", ".join(brak)}')
    pomylky = []
    if z_doc_id:
        bad = df[~df.doc_id.fillna('').str.fullmatch(r'\d{1,12}')]
        pomylky += [f'doc_id {v!r} — не число' for v in bad.doc_id.head(5)]
    d = pd.to_datetime(df.adjudication_date.fillna('').str[:10], format='%Y-%m-%d', errors='coerce')
    bad = df[d.isna()]
    pomylky += [f'дата ухвалення {v!r} ({r})' for v, r in zip(bad.adjudication_date.head(5), bad.get('doc_id', bad.cause_num).head(5))]
    if z_kind:
        bad = df[~df.kind.isin(KINDS_VIDOMI)]
        pomylky += [f'вид ухвали {v!r} — невідомий' for v in bad.kind.head(5)]
    if pomylky:
        sys.exit(f'{imia}: {path} не відповідає схемі ({len(pomylky)}+): ' + '; '.join(pomylky))
    return df


def zapysaty_tablytsiu(df, path):
    """TSV через тимчасовий файл; ім'я .pkl / .pickle замінюється на .tsv (1.4.0)."""
    if path.lower().endswith(('.pkl', '.pickle')):
        path = os.path.splitext(path)[0] + '.tsv'
        print(f'Таблицю записано як TSV: {path} (з 1.4.0 pickle не пишеться)')
    tmp = f'{path}.{os.getpid()}.tmp'
    df.to_csv(tmp, sep='\t', index=False)
    os.replace(tmp, path)
    return path


def run_uhv(argv):
    tsv, d, out = argv[0:3]
    df = chytaty_tablytsiu(tsv, ('doc_id', 'cause_num', 'adjudication_date', 'judgment_form'), 'uhv', z_doc_id=True)
    kinds, snips, nomery, inshi_v, prym = [], [], [], [], []
    for _, r in df.iterrows():
        p = os.path.join(d, r.doc_id + '.txt')
        shapka = open(p, encoding='utf-8', errors='ignore').read()[:SHAPKA_ZNAKIV] if os.path.exists(p) else ''
        nomery.append(nomery_v_akti(shapka, r.cause_num))
        ct = clean(open(p, encoding='utf-8', errors='ignore').read()) if os.path.exists(p) else ''
        k, inshyi, pr = ('DECISION' if r.judgment_form in ('Рішення', 'Вирок', 'Судовий наказ') else 'NOTEXT'), '', ''
        sn = ''
        if len(ct) >= 300:
            k, inshyi, pr = vyd_akta(r.judgment_form, ct, nomery[-1])
            sn = resol(ct)[:300]
        elif k == 'DECISION':
            pr = 'тексту немає, вид — за формою документа'
        inshi_v.append(inshyi)
        prym.append(pr)
        kinds.append(k); snips.append(sn)
    df['kind'] = kinds; df['res'] = snips; df['nomer_provadzhennia'] = nomery
    df['vyd_inshyi'] = inshi_v
    df['vyd_prymitka'] = prym
    zapysaty_tablytsiu(df, out)
    print(df.kind.value_counts())


LAT_KYR = str.maketrans('aceiopxykhtmb', 'асеіорхукнтмв')      # латинські двійники в індексах «1-kc»
APOS = str.maketrans({'’': "'", 'ʼ': "'", '`': "'", '‘': "'"})


def kliuch_suddi(s):
    """«Вовк С. В.», «Вовк Сергій Володимирович», «Сергій Володимирович Вовк», «С.В. Вовк» → ('вовк', 'св'): прізвище й ініціали для порівняння."""
    syri = ks.slova_pib((s or '').translate(APOS))
    toks = [t.lower() for t in syri]
    slova = [t for t in toks if len(t) > 1]
    pr = ks.misce_prizvyshcha(syri)                  # 1.7.1: порядок слів — спільна функція kliuch_spravy.py
    if pr is None:
        return ('', '')
    if pr and len(toks[0]) > 1:                      # «Сергій Володимирович Вовк», «Анжеліка БАБИЧ»
        return ('-'.join(toks[pr:]), ''.join(t[0] for t in toks[:min(pr, 2)]))
    if len(toks) > 1 and len(toks[0]) == 1:          # «С.В. Вовк»
        return (slova[-1], ''.join(t[0] for t in toks if t != slova[-1]))
    if len(toks) == 2 and len(toks[1]) == 2 and s.strip().rstrip('.').split()[-1].isupper():
        return slova[0], toks[1]
    return (slova[0], ''.join(t[0] for t in toks[1:]))


def toi_samyi_suddia(a, b):
    """Той самий суддя: однакове прізвище, ініціали не суперечать (порожні — не суперечать)."""
    (pa, ia), (pb, ib) = kliuch_suddi(a), kliuch_suddi(b)
    return bool(pa) and pa == pb and (ia.startswith(ib) or ib.startswith(ia))


# Номер провадження: «2-307/26», «1-кс-54731/26», «2/530/1317/26», «1-кс/306/10/26», «22-ц/4806/290/26»
NOMER_PROV = re.compile(r'(?<![\w/\-])(\d{1,2}-?(?:[а-яіїєґ]{1,4})?(?:-[а-яіїєґ]{1,3})?)\s?(?:/\s?(\d{3,4})\s?/|-)\s?(\d{1,6})\s?/\s?'
                        r'(\d{4}|\d{2})(?:-[а-яіїєґ]{1,3})?(?![\w/])', re.I)
SHAPKA_ZNAKIV = 1500
POZNACHKA_PROV = re.compile(r'(?:провадження|пров\.|пр\.|н/п|п/с)\s*(?:№|N|:)?\s*(?:№|N)?\s*$', re.I)


def nomery_v_akti(tekst, cause_num=''):
    """Номери проваджень у шапці акта: «2-307/26» — з позначкою «провадження №», «пр. №» перед ним; «~2-307/26» — без
    позначки (може бути номером іншої справи — придатний лише для збігу). Номер самої справи не береться."""
    t = re.sub('[‐-―−]', '-', (tekst or '')[:SHAPKA_ZNAKIV])
    svoi, out = rozbir_provadzhennia(cause_num), {}
    for m in NOMER_PROV.finditer(t):
        if rozbir_provadzhennia(m[0]) <= svoi:
            continue
        n = re.sub(r'\s+', '', m[0])
        out[n] = out.get(n) or bool(POZNACHKA_PROV.search(t[max(0, m.start() - 30):m.start()]))
    return ' '.join(sorted((n if z else '~' + n) for n, z in out.items()))


def rozbir_provadzhennia(s):
    """Номери проваджень у тексті → {(індекс, код суду або '', номер, рік двома цифрами)}. Номер справи «757/2031/26-ц»
    не підходить (починається з трьох цифр)."""
    t = re.sub(r'[‐-―−]', '-', (s or '').lower()).translate(LAT_KYR)
    return {(m[1].replace('-', ''), (m[2] or '').lstrip('0'), m[3].lstrip('0'), m[4][-2:]) for m in NOMER_PROV.finditer(t)}


def sumisni_provadzhennia(a, b):
    """Захист від відкидання, коли в одному написанні немає коду суду."""
    return a[0] == b[0] and a[2:] == b[2:] and (a[1] == b[1] or not a[1] or not b[1])


def zbih_provadzhennia(proc_number, nomery_aktiv):
    """Провадження протоколу проти номерів у ВСІХ актах судді в справі (список рядків, '' — номер не прочитано):
    'збіг', 'інше' (кожен акт має номер, жоден не той) або 'не встановлено'."""
    pr = rozbir_provadzhennia(proc_number)
    if len(pr) != 1 or not nomery_aktiv:
        return 'не встановлено'
    pr = next(iter(pr))
    akty = [rozbir_provadzhennia(x.replace('~', ' ')) for x in nomery_aktiv]
    if any(sumisni_provadzhennia(a, pr) for x in akty for a in x):
        return 'збіг'
    if not all(akty) or any('~' in x for x in nomery_aktiv) or any(a[0] == pr[0] and a[3] != pr[3] for x in akty for a in x):
        return 'не встановлено'           # номер не прочитано або той самий індекс іншого року (перенумерація)
    return 'інше'


def kliuch_spravy(s):                # 1.3.0 (аудит № 10): ключ версії 2 — kliuch_spravy.py (тире нормалізуються)
    return ks.kliuch(s)


BEZ_ZVIRKY = 'zvireno_doc_id не заповнено (ручна звірка не проведена)'


def kod_sudu(v):
    """Код суду для порівняння — спільний kliuch_spravy.kod_sudu (ЄДРСР «0115» = протокол «115»)."""
    return ks.kod_sudu(v)


def prychyny_protokolu(day, record, lastdoc, courts, doc_ids):
    """1.5.0 (аудит ЄДРСР R3 № 33): чому протокол у вікні (останній акт судді … END) не підтверджує передачу.
    Порожній список — протокол придатний. Умови — з патча аудитора R3, без змін (крім коду суду без нулів попереду)."""
    p = []
    name = str(record.get('reporting_judge', '') or '').strip()
    kind_p = str(record.get('protocol_type', '') or '').strip()
    if pd.isna(day):
        p.append('немає дати протоколу')
    elif day == lastdoc:
        p.append('протокол того самого дня, що й останній акт судді: послідовність не встановлено')
    if not name:
        p.append('немає судді-доповідача')
    if not kind_p:
        p.append('немає виду протоколу')
    zv = str(record.get('zvireno_doc_id', '') or '').strip()
    if not zv:
        p.append(BEZ_ZVIRKY)
    elif zv not in doc_ids:
        p.append(f'zvireno_doc_id {zv} — не акт цього судді в справі')
    kod = kod_sudu(record.get('court_code'))
    if not kod:
        p.append('немає коду суду')
    elif not re.fullmatch('[1-9][0-9]*', kod):
        p.append('некоректний код суду')
    elif courts != {kod}:
        p.append('код суду протоколу не збігається з судом актів судді')
    if not str(record.get('proc_number', '') or '').strip():
        p.append('немає номера провадження')
    if str(record.get('distribution_start', '') or '')[:10] != str(record.get('date_any', '') or '')[:10]:
        p.append('дата розподілу порожня або не є датою протоколу')
    if kind_p and ('повторн' not in kind_p.lower() or 'розподіл' not in kind_p.lower()):
        p.append('не повторний розподіл')
    if re.search('апеляц|касац|відвід', kind_p, re.I):
        p.append('апеляція, касація чи відвід')
    return p


HRUPA_DEN_AKTA = 'той самий суддя, внесено в день акта, дата розподілу невідома'


def dzherelo_daty(record):
    """З якого поля взято date_any протоколу (порядок — protokoly_poshuk.date_any_sql)."""
    for pole, nazva in (('distribution_start', 'дата розподілу'), ('entry_date', 'дата внесення (дата розподілу невідома)'),
                        ('doc_create_date', 'дата створення документа (дата розподілу невідома)')):
        if str(record.get(pole) or '').strip():
            return nazva
    return 'немає дати'


def prot_vid(prot, sprava, vid, do):
    """Усі протоколи справи від дня vid до do, і без дати, — також ті, що відкинуто як інше провадження."""
    return [x for d, x in (prot or {}).get(kliuch_spravy(sprava), []) if pd.isna(d) or vid <= d <= do]


def provadzhennia_pislia(g, later):
    """№ 66: провадження актів після рішення проти провадження рішення. Лише розмежування — результату розгляду не доводить."""
    if later.empty:
        return ''
    if 'nomer_provadzhennia' not in g:
        return 'не встановлено (таблиця видів до 1.7.0)'
    nomery = lambda t: [rozbir_provadzhennia(x.replace('~', ' ')) for x in t.nomer_provadzhennia.fillna('')]
    rish, pislia = nomery(g[g.kind.eq('DECISION')]), nomery(later)
    vsi = [a for x in rish for a in x]
    if any(sumisni_provadzhennia(a, b) for x in pislia for a in x for b in vsi):
        return 'те саме'
    if not all(rish) or not all(pislia):
        return 'не встановлено'
    return 'інше: ' + ' '.join(dict.fromkeys(z.lstrip('~') for x in later.nomer_provadzhennia for z in x.split()))


def zapysaty_povnyi_perelik(allc, inshi, end, nepovni, k, out_cases):
    """№ 65: <out>.povnyi_perelik.tsv — усі акти судді до END у справах, де в таблиці видів їх бракує (колонка brakuie);
    вхід для «edrsr.py texts --in …» → uhv → cases. Старий файл видаляється."""
    path = out_cases + '.povnyi_perelik.tsv'
    if not nepovni:
        if os.path.exists(path):
            os.remove(path)
        return None
    df = allc[~inshi & (allc.d <= end) & allc.cause_num.isin(set(k.cause_num))].drop(columns=['d']).copy()
    df['brakuie'] = (~df.doc_id.isin(set(k.doc_id))).map({True: 'так', False: ''})
    tmp = f'{path}.{os.getpid()}.tmp'
    df.to_csv(tmp, sep='\t', index=False)
    os.replace(tmp, path)
    print(f'УВАГА: у {len(nepovni)} справах таблиця видів не має всіх актів судді (бракує {int((df.brakuie == "так").sum())}) → '
          f'{path}: повний перелік для edrsr.py texts → uhv → cases.')
    return path


def zapysaty_na_zvirku(rows, out_cases):
    """1.5.0: <out>.peredacha_na_zvirku.tsv — протоколи справ зі станом «не встановлено» через протоколи: усі поля
    протоколу, причини, doc_id останніх актів судді, порожня колонка zvireno_doc_id (заповнити після ручної звірки
    суду, інстанції, ролі, провадження й підстави — і передати копію через --zvirka разом з повним --protokoly). Старий файл з
    попереднього запуску видаляється, щоб не прочитати застарілі кандидати."""
    path = out_cases + '.peredacha_na_zvirku.tsv'
    if not rows:
        if os.path.exists(path):
            os.remove(path)
        return None
    df = pd.DataFrame(rows)
    pershi = ['sprava', 'suddia', 'ostannii_akt_suddi', 'doc_id_ostannikh_aktiv', 'prychyny', 'lyshe_zvirka',
              'hrupa_zvirky', 'dzherelo_daty',
              'zbih_provadzhennia', 'nomer_provadzhennia_aktiv']
    df = df[pershi + [c for c in df.columns if c not in pershi + ['zvireno_doc_id']] + ['zvireno_doc_id']]
    tmp = f'{path}.{os.getpid()}.tmp'
    df.to_csv(tmp, sep='\t', index=False)
    os.replace(tmp, path)
    n_spr = df.sprava.nunique()
    n_z = int((df.lyshe_zvirka == 'так').sum())
    n_h = int((df.hrupa_zvirky != '').sum())
    if n_h:
        print(f'  з них {n_h} — {HRUPA_DEN_AKTA} (колонка hrupa_zvirky): перевіряти першими; стан не змінено, повноту '
              'покажчика протоколів до END звірити окремо.')
    print(f'Кандидати на ручну звірку передачі: {len(df)} протоколів у {n_spr} справах (з них лише без звірки — {n_z}) '
          f'→ {path}. Заповнити zvireno_doc_id (doc_id акта судді) лише після звірки суду, інстанції, ролі й '
          'провадження; збережіть копію і повторіть cases з повним --protokoly та копією --zvirka.')
    return path


def chytaty_protokoly(path, zvirka=None):
    """TSV protokoly_poshuk.py → {ключ справи: [(дата, поля протоколу)]}."""
    if not path:
        return None
    pr = pd.read_csv(path, sep='\t', dtype=str, keep_default_na=False)
    for c in ('case_number', 'reporting_judge', 'date_any'):
        if c not in pr.columns:
            sys.exit(f'У {path} немає колонки {c} (потрібен результат protokoly_poshuk.py --out).')
    markers = {'doc_id_ostannikh_aktiv', 'lyshe_zvirka', 'prychyny'}
    if markers.intersection(pr.columns):
        sys.exit('Кандидати неповні. Потрібні --protokoly повний.tsv --zvirka звірено.tsv')
    for source in ([zvirka] if isinstance(zvirka, (str, os.PathLike)) else zvirka or []):
        z = pd.read_csv(source, sep='\t', dtype=str, keep_default_na=False)
        fields = [c for c in pr.columns if c != 'zvireno_doc_id']
        if not set(fields + ['zvireno_doc_id']) <= set(z.columns):
            sys.exit('У звірці бракує полів протоколу або zvireno_doc_id')
        if 'zvireno_doc_id' not in pr:
            pr['zvireno_doc_id'] = ''
        lookup = {}
        for i, row in pr.iterrows():
            lookup.setdefault(tuple(row[c] for c in fields), []).append(i)
        for _, row in z.iterrows():
            value = row.zvireno_doc_id.strip()
            if not value:
                continue
            ids = lookup.get(tuple(row[c] for c in fields), [])
            if len(ids) != 1:
                sys.exit('Звірений протокол змінено, відсутній або не унікальний')
            i = ids[0]
            if pr.at[i, 'zvireno_doc_id'].strip() not in ('', value):
                sys.exit('Суперечливі zvireno_doc_id для одного протоколу')
            pr.at[i, 'zvireno_doc_id'] = value
    out = {}
    for _, r in pr.iterrows():
        d = pd.to_datetime(r.date_any[:10], errors='coerce')
        out.setdefault(kliuch_spravy(r.case_number), []).append((d, r.to_dict()))
    return out


def bazovyi_stan(g, start, final, postk):
    """Стан лише за видами актів судді — без протоколів і актів інших суддів."""
    fin = g[g.kind.isin(final)]
    if len(fin) and not len(g[(g.d > fin.d.max()) & ~g.kind.isin(postk | final)]):
        return 'завершена'
    return 'незавершена' if g.kind.isin(start).any() else 'без відкриття'


def sumnivni_vydy(g, start, final):
    """№ 67: [(рядок, інший вид, пояснення)] — акти, вид яких не встановлено однозначно."""
    res = [(i, z.vyd_inshyi, z.vyd_prymitka) for i, z in g[g.vyd_inshyi.fillna('') != ''].iterrows()] if 'vyd_inshyi' in g else []
    vidkr = g.loc[g.kind.isin(start), 'd']
    if len(vidkr):
        for i, z in g[g.kind.isin(['RETURN', 'REFUSE_OPEN']) & (g.d >= vidkr.min())].iterrows():
            if not g[g.kind.isin(final) & ~g.kind.isin(['RETURN', 'REFUSE_OPEN']) & (g.d >= vidkr.min()) & (g.d <= z.d)].empty:
                continue                          # після закриття чи передачі повертатися може й основна заява
            res.append((i, 'MOTION', f'{z.kind} після відкриття провадження — може стосуватися іншої заяви (третьої особи, зустрічної)'))
    return res


def zalezhni_vydy(g, start, final, postk):
    """№ 67, 72: сумнівні акти, від виду яких залежить базовий стан, — [(doc_id, пояснення)], зокрема коли стан змінює лише
    змішана комбінація (частина актів — іншого виду, частина — ні). Повноту вибору перевіряє tests/perebir_vydiv.py."""
    sumn, baza = sumnivni_vydy(g, start, final), bazovyi_stan(g, start, final, postk)

    def zminiuie(nabir):
        g2 = g.copy()
        for i, inshyi, _ in nabir:
            g2.loc[i, 'kind'] = inshyi
        return bazovyi_stan(g2, start, final, postk) != baza

    if not sumn:
        return []
    # За фіксованих дат заміна активного акта на нейтральний, а нейтрального
    # на кінцевий не може зруйнувати завершеність. Для протилежного стану
    # досить однієї крайньої комбінації. На рядок беремо щонайбільше одну заміну.
    def rank(k):
        return 2 if k in final else 1 if k in postk else 0

    direction = -1 if baza == 'завершена' else 1
    best = {}
    opening = {}
    for x in sumn:
        i, k, _ = x
        old = g.at[i, 'kind']
        if direction * (rank(k) - rank(best[i][1] if i in best else old)) > 0:
            best[i] = x
        if (old in start) != (k in start):
            opening[i] = x
    res = list(best.values())
    if not res or not zminiuie(res):
        # Коли завершеність незмінна, лишається наявність відкриття.
        res = [x for x in opening.values() if (x[1] in start) == (baza == 'без відкриття')]
        if baza == 'завершена' or not res or not zminiuie(res):
            return []
    if len(res) > 1:
        res = [(i, k, 'у комбінації актів — ' + str(note)) for i, k, note in res]
    return [(g.loc[i, 'doc_id'], prym) for i, _, prym in res]


def kintsevyi_v_inshomu(g, start, final):
    """№ 73: пояснення, якщо жоден кінцевий акт після відкриття не належить до того виду провадження, яке відкрито (відкрито «2/…», а
    рішення — у «2-о/…»), інакше ''. Порівнюються індекси, а не номери: номер провадження змінюється щороку. Невідомий номер
    хоча б одного з цих актів — не розбіжність."""
    if 'nomer_provadzhennia' not in g:
        return ''

    def indeksy(v):
        return {a[0] for a in rozbir_provadzhennia(' '.join(x for x in str(v or '').split() if not x.startswith('~') and x != 'nan'))}

    vidkr = g[g.kind.isin(start)]
    if vidkr.empty:
        return ''
    kin = g[g.kind.isin(final) & (g.d >= vidkr.d.min())]
    svoi, inshi = set().union(*vidkr.nomer_provadzhennia.map(indeksy)), [indeksy(v) for v in kin.nomer_provadzhennia]
    if not svoi or not inshi or not all(inshi) or any(x & svoi for x in inshi):
        return ''
    return (f"відкрито провадження «{', '.join(sorted(svoi))}», а кінцеві акти — у «{', '.join(sorted(set().union(*inshi)))}»: "
            + ', '.join(kin.doc_id))


def run_cases(argv):
    FINAL = {'DECISION', 'CLOSE', 'LEAVE', 'TRANSFER', 'REFUSE_OPEN', 'RETURN', 'VYRISHENO'}   # VYRISHENO — лише як vyd_inshyi
    START = {'OPEN', 'ACCEPT'}
    POSTK = {'POST', 'ENFORCE', 'APPEAL', 'NOTEXT'}
    argv = list(argv)
    prot_path = None
    if '--protokoly' in argv:
        i = argv.index('--protokoly')
        if i + 1 >= len(argv):
            sys.exit('--protokoly потребує шляху до TSV протоколів')
        prot_path = argv[i + 1]
        del argv[i:i + 2]
    zvirka = []
    while '--zvirka' in argv:
        i = argv.index('--zvirka')
        if not prot_path or i + 1 >= len(argv):
            sys.exit('--zvirka потребує файла звірки і --protokoly з повним набором')
        zvirka.append(argv[i + 1])
        del argv[i:i + 2]
    if len(argv) not in (4, 5):
        sys.exit('Перевірте параметри cases')
    END = pd.Timestamp(argv[4]) if len(argv) > 4 else pd.Timestamp.today().normalize()
    print('Стан на', END.date(), '(документи й протоколи після цієї дати не враховано)')

    k = chytaty_tablytsiu(argv[0], ('doc_id', 'cause_num', 'adjudication_date', 'kind', 'judgment_form'), 'cases (види ухвал)',
                          z_doc_id=True, z_kind=True)
    allc = chytaty_tablytsiu(argv[1], ('judge', 'cause_num', 'adjudication_date'), 'cases (документи суду)')
    judge = argv[2]
    if 'vyd_inshyi' not in k.columns:             # 1.9.0: таблиця видів до 1.9.0 не має ознаки сумнівного виду
        print('УВАГА: таблиця видів зібрана до 1.9.0 (немає vyd_inshyi): частину кінцевих ухвал у ній не розпізнано. '
              'Повторіть крок uhv.', file=sys.stderr)
    if 'category_name' not in k.columns:
        k['category_name'] = None
    output = os.path.splitext(argv[3])[0] + '.tsv' if argv[3].lower().endswith(('.pkl', '.pickle')) else argv[3]
    for target in (output, output + '.peredacha_na_zvirku.tsv', output + '.povnyi_perelik.tsv'):
        for src in (argv[0], argv[1], prot_path, *zvirka):
            if src and (os.path.realpath(src) == os.path.realpath(target) or
                        (os.path.exists(target) and os.path.exists(src) and os.path.samefile(src, target))):
                sys.exit('Вхід збігається з виходом. Задайте нову назву результату cases')
    prot = chytaty_protokoly(prot_path, zvirka)
    k['d'] = pd.to_datetime(k.adjudication_date)
    k = k[k.d <= END]
    allc = allc.copy()
    allc['d'] = pd.to_datetime(allc.adjudication_date, errors='coerce')
    # 1.2.0 (аудит № 1): документи інших суддів — лише до END включно; той самий суддя в іншому записі ПІБ — не інший
    inshi = ~allc.judge.fillna('').map(lambda v: toi_samyi_suddia(v, judge))
    oth = allc[inshi & (allc.d <= END) & allc.cause_num.isin(k.cause_num.unique())]
    othlast = oth.groupby('cause_num').d.max()
    # 1.8.0: акти інших суддів від дня останнього акта судді включно (для групування кандидатів)
    ostannii = k.groupby('cause_num').d.max()
    othvid = oth[oth.d >= oth.cause_num.map(ostannii)].groupby('cause_num').d.max()
    # 1.7.0: інше провадження доводиться лише за номерами в УСІХ актах судді; акт судді поза таблицею видів — номер невідомий
    svoi_akty = (allc[~inshi & (allc.d <= END)].groupby('cause_num').doc_id.agg(lambda x: {str(v) for v in x}).to_dict()
                 if 'doc_id' in allc.columns else None)
    # № 65. Для старих таблиць без doc_id результат є лише попереднім.
    if svoi_akty is None:
        print('УВАГА: немає doc_id у таблиці суду. Повноту актів не перевірено. '
              'Для висновку повторіть із повним переліком актів та doc_id.', file=sys.stderr)
    # № 65: справа судді, повністю відсутня в таблиці видів, у результат не потрапляє — лише попередження
    svoi_vsi = allc[~inshi & (allc.d <= END)]
    poza = sorted(set(svoi_vsi.cause_num.fillna('')) - set(k.cause_num) - {''})
    if poza:
        print(f'УВАГА: {len(poza)} справ цього судді є в таблиці суду, але немає в таблиці видів — у результат не '
              f'включено (перші: {", ".join(poza[:5])}). Якщо вони мають бути в переліку, доповніть таблицю видів.', file=sys.stderr)
    rows, na_zvirku, nepovni = [], [], []
    for c, g in k.sort_values(['d', 'doc_id']).groupby('cause_num'):
        st = g[g.kind.isin(START)]
        start = st.d.min() if len(st) else pd.NaT
        fin = g[g.kind.isin(FINAL)]
        last_fin = fin.d.max() if len(fin) else pd.NaT
        # активні дії після останнього підсумкового акта
        if pd.notna(last_fin):
            after = g[(g.d > last_fin) & ~g.kind.isin(POSTK | FINAL)]
            finished = len(after) == 0
        else:
            finished = False
        first_fin = fin.d.min() if len(fin) else pd.NaT
        lastdoc = g.d.max()
        lastact = lastdoc
        ol = othlast.get(c, pd.NaT)
        inshyi_akt = ol if (not finished) and pd.notna(ol) and ol > lastdoc else pd.NaT
        # Позитивний висновок вимагає ручного підтвердження зв’язку з провадженням (аудит ЄДРСР R3 № 33).
        pidtv, uncertain, u_vikni, vidkynuto = None, False, [], []
        n_zvirky = len(na_zvirku)
        if prot is not None and not finished:
            candidates = []
            courts = {kod_sudu(x) for x in g['court_code'].fillna('')} if 'court_code' in g else set()
            doc_ids = set(g.doc_id)
            nomery = [] if 'nomer_provadzhennia' not in g or svoi_akty is None or svoi_akty.get(c, set()) - doc_ids \
                else list(g.nomer_provadzhennia.fillna(''))
            # провадження, яке хоч раз розподіляли цьому судді, не чуже, навіть якщо його актів у ньому немає
            svoi_prov = set()
            for d_prot, x in prot.get(kliuch_spravy(c), []):
                if pd.notna(d_prot) and d_prot > END:
                    continue
                if toi_samyi_suddia(str(x.get('reporting_judge') or ''), judge):
                    svoi_prov |= rozbir_provadzhennia(x.get('proc_number'))
            for day, record in prot.get(kliuch_spravy(c), []):
                if pd.notna(day) and (day < lastdoc or day > END):
                    continue
                dopovidach = str(record.get('reporting_judge') or '').strip()
                povni = len(kliuch_suddi(dopovidach)[1]) >= 2 and len(kliuch_suddi(judge)[1]) >= 2
                code = kod_sudu(record.get('court_code'))
                toi_sud = courts == {code} and bool(re.fullmatch('[1-9][0-9]*', code))
                zbih = zbih_provadzhennia(record.get('proc_number'), nomery)
                data_ok = pd.notna(day) and str(record.get('distribution_start') or '')[:10] == day.date().isoformat()
                if data_ok and povni and toi_sud and not str(record.get('zvireno_doc_id') or '').strip():
                    if day == lastdoc and toi_samyi_suddia(dopovidach, judge):
                        vidkynuto.append(f"розподіл самому судді в день акта ({record.get('proc_number') or 'без номера'})")
                        continue
                    if (day > lastdoc and zbih == 'інше' and not toi_samyi_suddia(dopovidach, judge)
                            and not any(sumisni_provadzhennia(pr, own)
                                        for pr in rozbir_provadzhennia(record.get('proc_number')) for own in svoi_prov)):
                        vidkynuto.append(f"інше провадження ({record.get('proc_number')})")
                        continue
                record = dict(record, nomer_provadzhennia_aktiv='; '.join(x or 'не прочитано' for x in nomery),
                              zbih_provadzhennia=zbih)
                prychyny = prychyny_protokolu(day, record, lastdoc, courts, doc_ids)
                u_vikni.append((day, record, prychyny))
                if prychyny:
                    uncertain = True
                    continue
                candidates.append((day, record['reporting_judge'].strip(), record.get('protocol_type', '').strip(),
                                   record['proc_number']))
            if candidates:
                # № 60. У всій послідовності допускаємо лише одну причину сумніву —
                # відсутню звірку пізнішого розподілу у тому самому провадженні між іншими суддями.
                first = min(candidates, key=lambda row: row[0])
                by_day = {}
                uncertain = len(kliuch_suddi(judge)[1]) < 2
                for day, record, reasons in u_vikni:
                    name = str(record.get('reporting_judge') or '').strip()
                    if (pd.isna(day) or (reasons and (reasons != [BEZ_ZVIRKY] or day <= first[0]))
                            or record.get('proc_number') != first[3]
                            or len(kliuch_suddi(name)[1]) < 2 or toi_samyi_suddia(name, judge)):
                        uncertain = True
                        break
                    identity = (kliuch_suddi(name), record.get('protocol_type', '').strip())
                    if by_day.setdefault(day, identity) != identity:
                        uncertain = True
                        break
                if not uncertain:
                    pidtv = first
        if uncertain and pidtv is None:     # 1.5.0: кандидати на ручну звірку — окремим файлом
            akty = ' '.join(g[g.d == lastdoc].doc_id)
            for day, record, prychyny in u_vikni:
                r = {kl: v for kl, v in record.items() if kl != 'zvireno_doc_id'}
                r.update(sprava=c, suddia=judge, ostannii_akt_suddi=lastdoc.date(), doc_id_ostannikh_aktiv=akty,
                         prychyny='; '.join(prychyny) or 'протокол придатний; справа: кілька кандидатів, різні '
                         'провадження, повернення чи неповні ініціали',
                         lyshe_zvirka='так' if prychyny == [BEZ_ZVIRKY] else 'ні', dzherelo_daty=dzherelo_daty(record),
                         hrupa_zvirky='', zvireno_doc_id=record.get('zvireno_doc_id', ''))
                na_zvirku.append(r)
        left = pidtv is not None
        if finished:
            stan, pidstava = 'завершена', f'підсумковий акт {last_fin.date()}'
        elif left:
            stan = 'передана'
            pidstava = f'протокол {pidtv[0].date()} ({pidtv[2] or "розподіл"}; доповідач {pidtv[1]})'
        elif uncertain:
            stan, pidstava = 'не встановлено', 'звірити суд, провадження, дату, роль і послідовність розподілу'
        elif pd.notna(inshyi_akt):
            stan = 'не встановлено'
            pidstava = (f'пізніший акт іншого судді {inshyi_akt.date()}; передачу не підтверджено протоколом'
                        + ('' if prot is not None else ' (протоколи не задано: --protokoly)'))
        elif pd.notna(start):
            stan, pidstava = 'незавершена', f'відкрито {start.date()}, підсумкового акта до {END.date()} немає'
        else:
            stan, pidstava = 'без відкриття', 'ухвали про відкриття чи прийняття у вибірці немає'
        # № 65. Контроль має пріоритет і над передачею, і над завершенням.
        actual = set(g.doc_id)
        expected = svoi_akty.get(c, set()) if svoi_akty is not None else set()
        missing = sorted(expected - actual - {'nan', ''})
        unmatched = sorted(actual - expected) if svoi_akty is not None else []
        unread = sorted(set(g.loc[g.kind.eq('NOTEXT'), 'doc_id']))
        issues = []
        if missing:
            issues.append('бракує актів судді у таблиці видів: ' + ', '.join(missing))
        if unmatched:
            issues.append('немає відповідності в таблиці суду: ' + ', '.join(unmatched))
        if expected.intersection({'nan', ''}):
            issues.append('порожній doc_id у таблиці суду')
        if unread:
            issues.append('вид акта не встановлено: ' + ', '.join(unread))
        # № 67. Вид акта суперечливий — перевіряємо, чи залежить від цього стан справи
        if stan in ('завершена', 'незавершена', 'без відкриття'):
            issues += [f'стан залежить від виду акта {i}: {prym}' for i, prym in zalezhni_vydy(g, START, FINAL, POSTK)]
        inshe = kintsevyi_v_inshomu(g, START, FINAL) if stan == 'завершена' else ''
        if inshe:
            issues.append(inshe)
        # № 66. Наступний акт не встановлює поновлення первісного розгляду.
        decisions = g.loc[g.kind.eq('DECISION'), 'd']
        later = g[g.d > decisions.max()] if not decisions.empty else g.iloc[:0]
        if not later.empty and stan == 'незавершена':
            issues.append('після рішення є інші акти. Звірити провадження і поновлення розгляду')
        if issues:
            stan, pidstava = 'не встановлено', '. '.join(issues)
            left = finished = False
        coverage = ('немає doc_id у таблиці суду' if svoi_akty is None else
                    'розбіжність' if missing or unmatched or expected.intersection({'nan', ''}) else 'зіставлено')
        if missing or expected.intersection({'nan', ''}):
            nepovni.append(c)
        # 1.8.0: групування для ручної звірки (рішення аудитора щодо № 62): стан і кандидат не змінюються
        dlia_hrupy = (na_zvirku[n_zvirky:] if coverage == 'зіставлено' and not unread and pd.isna(othvid.get(c, pd.NaT)) else [])
        if len(dlia_hrupy) == 1 and len(prot_vid(prot, c, lastdoc, END)) == 1:
            r = dlia_hrupy[0]
            if (toi_samyi_suddia(str(r.get('reporting_judge') or ''), judge) and len(kliuch_suddi(judge)[1]) >= 2
                    and len(kliuch_suddi(str(r.get('reporting_judge') or ''))[1]) >= 2
                    and not str(r.get('distribution_start') or '').strip()
                    and courts == {kod_sudu(r.get('court_code'))} and re.fullmatch('[1-9][0-9]*', kod_sudu(r.get('court_code')))
                    and all(str(r.get(x) or '')[:10] == lastdoc.date().isoformat() for x in ('entry_date', 'doc_create_date'))):
                r['hrupa_zvirky'] = HRUPA_DEN_AKTA
        ds = g.d.sort_values().drop_duplicates()
        gaps = ds.diff().dt.days
        maxgap = gaps.max() if len(ds) > 1 else 0
        rows.append(dict(case=c, zvirka_aktiv=coverage, brakuie_doc_id=' '.join(missing),
                         poza_sudom_doc_id=' '.join(unmatched), neprochytani_doc_id=' '.join(unread),
                         pislia_rishennia_doc_id=' '.join(later.doc_id),
                         pislia_rishennia_provadzhennia=provadzhennia_pislia(g, later), start=start, first_doc=g.d.min(), first_fin=first_fin, last_fin=last_fin,
                         finished=finished, left=left, inshyi_akt=inshyi_akt, stan=stan, pidstava=pidstava,
                         zriz=END, lastdoc=lastdoc, lastact=lastact, ndocs=len(g),
                         nuhv=(g.judgment_form == 'Ухвала').sum(), nrish=(g.kind == 'DECISION').sum(),
                         kinds=' '.join(g.kind), cat=g.category_name.dropna().iloc[0] if g.category_name.notna().any() else '',
                         maxgap=maxgap, has_start=pd.notna(start), protokoly_vidkynuto='; '.join(vidkynuto)))
    cs = pd.DataFrame(rows)
    cs['pending'] = cs.stan.eq('незавершена')
    cs['idle'] = (END - cs.lastact).dt.days
    cs['age'] = (END - cs.start).dt.days
    cs['dur'] = (cs.last_fin - cs.start).dt.days
    out_cases = zapysaty_tablytsiu(cs, argv[3])
    zapysaty_na_zvirku(na_zvirku, out_cases)
    zapysaty_povnyi_perelik(allc, inshi, END, nepovni, k, out_cases)
    nevst = int((cs.stan == 'не встановлено').sum())
    print('справ', len(cs), 'з відкриттям', cs.has_start.sum(), 'завершено', cs.finished.sum(),
          'передано іншим (за протоколом)', cs.left.sum(), 'незавершено', cs.pending.sum(), 'стан не встановлено', nevst)
    if nevst:
        print(f'УВАГА: у {nevst} справах станом на {END.date()} недостатньо доказів передачі або актуального стану — стан не '
              'встановлено (причина — pidstava); для висновку перевірити повноту актів, протоколи розподілу (protokoly_poshuk.py --case …, далі --protokoly), '
              'провадження, роль судді й інстанцію.')


if __name__ == '__main__':
    {'uhv': run_uhv, 'cases': run_cases}[sys.argv[1]](sys.argv[2:])
