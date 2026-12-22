#!/usr/bin/env python3
"""stroky_porivniannia.py 1.4 — строки розгляду справ судді порівняно з іншими суддями того самого суду
за відкритими даними ЄДРСР і протоколами автоматизованого розподілу (В'ячеслав Плескач, 18.12.2026).

Для дисциплінарних справ про тривалий розгляд (п. 2 ч. 1 ст. 106 Закону «Про судоустрій і статус суддів»): чи
затягування у справі скаржника — особливість саме цієї справи, звичайна практика судді чи стан усього суду.
Результат — реєстр Excel, який читач перевіряє сам: кожна справа має посилання на ухвалу про відкриття і на
рішення в ЄДРСР, а аркуші «Порівняння», «За_роками» і підсумки судді рахуються формулами з реєстру.

Зміни 1.4 (22.12.2026; аудит ЄДРСР, № 77, 81, 82): ухвала про відкриття — за резолютивною частиною (раніше на контрольних
вибірках не розпізнавалося ≈4 % відкриттів, а частина повернень вважалася відкриттям); вибірка містить вилучені з доступу документи (вилучене рішення теж завершує
справу); дата надходження за протоколом — лише дата розподілу (distribution_start): раніше насамперед бралася дата створення
документа, а вона буває пізнішою на місяці; протокол без дати розподілу — «(дата розподілу невідома)», дата порожня;
ключ справи — спільний kliuch_spravy.py.
Зміни 1.3 (22.12.2026; аудит ЄДРСР, № 68–69): підсумкова ухвала — за головною дією речення (ukhvaly_stan_sprav.py 1.9.0), а не за
словами поруч: на двох контрольних зрізах раніше розпізнавалося 48 із 86 і 28 із 78 підсумкових ухвал, тож частина закінчених справ
лишалася «незавершеною»; дія щодо окремої заяви чи частини вимог — «стан не встановлено» з ID; заголовки «УХВАЛИЛА» тощо.
Зміни 1.2 (21.12.2026): прізвище судді з протоколів — спільна функція kliuch_spravy.py 1.2.0; раніше бралося останнє слово,
тож у судах з форматом «Прізвище Ім'я По батькові» чи «Прізвище І.Б.» (≈23 % протоколів 2026 р.) протокол судді не
зіставлявся з його рішенням і дата передачі справи судді губилася.
Зміни 1.1 (20.12.2026, незалежний аудит ЄДРСР № 27): підсумкова ухвала — у резолютивній частині (раніше — лише в
останніх двох третинах тексту); справа, у якій після відкриття є ухвала без тексту, — «стан не встановлено», а не
незавершена; поновлення провадження після закриття чи повернення — окремий стан (раніше справа вважалася завершеною);
pidsumok.json — nezaversheni_usi, nezaversheni_suddi.stan_ne_vstanovleno і .ponovleno, попередження.

Два кроки (обидва — з робочої теки, не з теки sdi-tools):

1) Дані (ЄДРСР — edrsr_vybirka.py; протоколи — protokoly_poshuk.py, у чаті після add_repo protokoly-indeks
   для читання; тексти — od.reyestr.court.gov.ua; ≈ 10 док/с):
    python3 -I /home/claude/sdi-tools/stroky_porivniannia.py dani --sud-kod 2609 --vyd 4 \
        --vid 2021-01-11 --do 2025-08-06 --vykhid aksonova
   → aksonova/docs.tsv (документи суду цього виду судочинства), vsi.tsv (усі документи суду — для навантаження),
     prot.tsv (протоколи), texts/ (тексти рішень і ухвал до --do).

2) Аналіз і реєстр:
    python3 -I /home/claude/sdi-tools/stroky_porivniannia.py analiz --vykhid aksonova --sud-kod 2609 --vyd 4 \
        --suddia "Аксьонова Н. М." --vid 2021-01-11 --do 2025-08-06 --kategoriia 286 --strok 10 \
        --sprava 760/739/21 --periody "2021-01-14:2021-09-22,2022-07-22:2025-08-06" \
        --suddi "Аксьонова, Букіна, Зуєвич, …" --odna-osoba "Кицюк=Жовноватюк" \
        --sud-nazva "Солом'янський районний суд міста Києва" --nazva "Аксьонова ЄДРСР вибірка"
   → <nazva>.xlsx, cases.tsv (усі справи з датами), nezaversheni.tsv, pidsumok.json; підсумок у консолі.

Що рахується:
  * справа — перше рішення по суті (форма «Рішення» або «Постанова»; додаткові рішення й заяви не рахуються),
    ухвалене в межах --vid … --do; суддя — доповідач у метаданих цього рішення;
  * відкриття — перша ухвала, у резолютивній частині якої відкрито провадження (прийнято до розгляду); якщо її
    тексту немає — дата з тексту рішення («ухвалою від … відкрито провадження»); окремо — відкриття суддею,
    який ухвалив рішення (для перерозподілених справ);
  * надходження до суду — перший протокол розподілу (з 28.04.2021), раніше — дата «надійшла …» з тексту ухвали чи
    рішення (рік має збігатися з роком у номері справи); надходження до судді — останній протокол на цього суддю
    до рішення; береться лише дата розподілу, а не дата внесення чи створення протоколу;
  * категорія: --kategoriia 286 — справи за ст. 286 КАС (посилання на ст. 286 або предмет «скасування постанови
    у справі про адміністративне правопорушення / про притягнення до адміністративної відповідальності»);
    vsi — усі справи; --tekst REGEX — власна ознака за текстом ухвали про відкриття і рішення;
  * у порівняння входять справи, що надійшли не раніше --nadkhodzhennia-vid (типово — --vid);
  * незавершені на --do — справи, де до цієї дати є ухвала про відкриття, але немає рішення по суті й підсумкової
    ухвали (закриття, без розгляду, повернення, передача за підсудністю, відмова у відкритті; шукається в резолютивній
    частині); якщо тексту якоїсь ухвали після відкриття немає — «стан не встановлено» (до незавершених не
    зараховується, ID — у колонці «Підстава»); поновлення після підсумкової ухвали — окремий стан; суддя — доповідач
    останнього документа до дати; якщо є кеш індексу «Стан розгляду справ» (stan_poshuk.py spysok --sud …) і
    задано --sud-nazva, кожна справа звіряється з ним (колонка «Підтверджено стан розгляду»);
  * навантаження — документи і рішення по суті кожного судді за видами судочинства в межах --vid … --do, на
    місяць активності (від першого до останнього документа судді в періоді).

Обмеження (переносяться в аркуш «Методика_джерела»): рахуються лише вирішені справи; ознака категорії, дата
відкриття і підсумкові ухвали визначаються за текстом автоматично — перед поданням показників вибірково звірити;
справи без тексту ухвали про відкриття й без дати в рішенні в середні строки не входять; незавершені — лише справи з
документами, що надійшли до ЄДРСР з року --roky-vid; вид судочинства — 4 (адміністративне) або 1 (цивільне);
для кримінального провадження (вироки, підготовче засідання) скрипт не призначений.
"""
import argparse, datetime as dt, glob, json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kliuch_spravy as ks  # noqa: E402  (1.2: порядок слів у ПІБ)
import zaholovky_akta as za  # noqa: E402  (аудит ЄДРСР, № 68: спільні заголовки частин акта)
import ukhvaly_stan_sprav as uss  # noqa: E402  (1.3, № 69: вид ухвали — та сама логіка, що й у русі справ)

TUT = os.path.dirname(os.path.abspath(__file__))
VERSIIA = '1.4'
MON = {'січня': 1, 'лютого': 2, 'березня': 3, 'квітня': 4, 'травня': 5, 'червня': 6, 'липня': 7, 'серпня': 8,
       'вересня': 9, 'жовтня': 10, 'листопада': 11, 'грудня': 12}
D1 = r'(\d{1,2})\s+(' + '|'.join(MON) + r')\s+(\d{4})'
D2 = r'(\d{1,2})[./](\d{1,2})[./](\d{4}|\d{2})(?!\d)'
DATE = '(' + D1 + '|' + D2 + ')'
EXC_CAT = {'41456', '41454', '41452', '41465', '41453'}   # додаткове рішення, описка, забезпечення, відвід, інші процесуальні
VYD = {'1': 'Цивільне', '2': 'Кримінальне', '3': 'Господарське', '4': 'Адміністративне', '5': 'Адмінправопорушення'}

OPEN_RES = re.compile(r'(?:прийняти\s+(?:позовну\s+заяву\s+)?до\s+розгляду|відкрити\s+(?:спрощене\s+|загальне\s+)?(?:позовне\s+)?провадження)', re.I)
A286 = re.compile(r'(?:ст\.?|стат[те]\w*|ч\.\s*\d+\s*ст\.?)\s*(?:[\d\s,–\-ч.та і]*?)\b286\b|\b286\s*(?:КАС|Кодексу\s+адміністративного)', re.I)
SUBJ286 = re.compile(r'постанов\w*\s+(?:\S+\s+){0,6}?(?:про\s+(?:притягнення|накладення\s+адміністративного\s+стягнення|адміністративне\s+правопорушення)|у\s+справі\s+про\s+адміністративне\s+правопорушення)'
                     r'|притягнення\s+до\s+адміністративної\s+відповідальності|закрит\w*\s+(?:\S+\s+){0,3}справ\w*\s+про\s+адміністративне\s+правопорушення', re.I)
FINRE = re.compile(r'(?:закрити\s+провадження|провадження\s+(?:у\s+(?:\S+\s+)?справі\s+)?(?:№\s*\S+\s+)?закрити|залишити\s+(?:позовну\s+заяву|позов|адміністративний\s+позов)\s+без\s+розгляду'
                   r'|повернути\s+(?:позовну\s+заяву|позивач|позов|адміністративний)|відмовити\s+у\s+відкритті'
                   r'|передати\s+(?:справу|адміністративну\s+справу|цивільну\s+справу|матеріали|позовну)[^.]{0,160}?(?:підсудн|юрисдикц|окружного|районного|міськрайонного|міського))', re.I)


RENEW = re.compile(r'поновити\s+(?:провадження|розгляд)|провадження\s+(?:у\s+справі\s+)?поновити|відновити\s+провадження'
                   r'|скасувати\s+ухвал\w*[^.]{0,200}?(?:закритт|поверненн|залишенн\w*\s+без\s+розгляду)', re.I)
MIN_TEKST = 300   # коротший текст — непридатний для висновку про зміст ухвали (як у edrsr.py)


def rezoliutyvna(t):
    """Резолютивна частина — після останнього «УХВАЛИВ / ПОСТАНОВИВ / ВИРІШИВ»; якщо його немає — останні дві третини
    (як до 1.1). 1.1 (аудит № 27): підсумкову ухвалу шукають у резолютивній частині, а не лише в останніх двох третинах
    (у короткій ухвалі з довгим роз'ясненням порядку оскарження вона стоїть у першій третині)."""
    p = za.pochatok_rez(t, zapasnyi=False)       # № 68: спільний zaholovky_akta.py
    return t[p[1]:] if p else t[len(t) // 3:]


KINTSEVI = {'CLOSE', 'LEAVE', 'RETURN', 'REFUSE_OPEN', 'TRANSFER'}


def pidsumkova(t):
    """1.3 (аудит ЄДРСР, № 69): 'tak' | 'sumnivno' | 'ni' — за головною дією речення (ukhvaly_stan_sprav.py 1.9.0). Раніше —
    лише за словами поруч («передати справу»), тож «Цивільну справу за позовом … передати на розгляд до …» і «Позовну заяву
    … залишити без розгляду» підсумковими не вважалися, а справа лишалася незавершеною. 'sumnivno' — дія щодо частини вимог,
    зустрічного позову чи окремої заяви."""
    if not t:
        return 'ni'
    t = uss.clean(t)
    if za.pochatok_rez(t) is None:                # без резолютивної частини — слова у двох останніх третинах лише як сумнів
        return 'sumnivno' if FINRE.search(rezoliutyvna(t)) else 'ni'
    vyd, inshyi, _ = uss.vyd_akta('Ухвала', t)
    return 'tak' if vyd in KINTSEVI else 'sumnivno' if inshyi in KINTSEVI else 'ni'


def is_fin(t):
    return pidsumkova(t) == 'tak'


def is_renew(t):
    return bool(t) and bool(RENEW.search(rezoliutyvna(t)))


def stan_nezavershenoi(docs, do, txt):
    """Стан справи з відкритим провадженням на дату do за документами ЄДРСР одного суду (1.1, аудит ЄДРСР № 27).

    docs — документи справи: dict із doc_id, adj (date), judgment_code, category_code; txt(doc_id) → текст або None.
    → None — справу на do вирішено по суті, підсумкову ухвалу ухвалено без подальшого поновлення, або ухвали про
    відкриття не знайдено; інакше dict(stan, pidstava, op, bez_tekstu):
      «незавершена» — є ухвала про відкриття, немає рішення по суті й підсумкової ухвали, усі ухвали після відкриття
        мають текст;
      «стан не встановлено» — історія неповна: тексту ухвали після відкриття (або після підсумкової ухвали) немає чи він
        закороткий, тож підсумкову ухвалу (поновлення) не можна виключити;
      «поновлено після підсумкової ухвали» — після закриття, повернення, залишення без розгляду є ухвала про поновлення
        провадження, скасування підсумкової ухвали чи повторне відкриття (до 1.1 такі справи вважалися завершеними).
    Рішення апеляційного суду про скасування підсумкової ухвали у вибірку суду не входять — звіряти окремо (meta --case)."""
    g = sorted([x for x in docs if x['adj'] <= do], key=lambda x: (x['adj'], str(x['doc_id'])))
    if any(x['judgment_code'] in ('2', '3') and x.get('category_code') not in EXC_CAT for x in g):
        return None
    ukh = [x for x in g if x['judgment_code'] == '5']
    tt = {x['doc_id']: txt(x['doc_id']) for x in ukh}
    prydatnyi = lambda x: bool(tt[x['doc_id']]) and len(tt[x['doc_id']].strip()) >= MIN_TEKST
    opens = [x for x in ukh if is_open(tt[x['doc_id']])]
    if not opens:
        return None
    op = opens[0]
    poriadok = lambda x: (x['adj'], str(x['doc_id']))
    fins = [x for x in ukh if is_fin(tt[x['doc_id']])]
    ostannia = max(fins, key=poriadok) if fins else None
    vid = ostannia if ostannia is not None else op
    pislia = [x for x in ukh if poriadok(x) > poriadok(vid)]
    bez = [x['doc_id'] for x in pislia if not prydatnyi(x)]
    if ostannia is not None:
        renew = [x for x in pislia if is_renew(tt[x['doc_id']]) or is_open(tt[x['doc_id']])]
        if renew:
            return dict(stan='поновлено після підсумкової ухвали', op=op, bez_tekstu=bez,
                        pidstava=f"підсумкова ухвала {ostannia['doc_id']} від {ostannia['adj']}, поновлення — {renew[0]['doc_id']} від {renew[0]['adj']}")
        if not bez:
            return None
        return dict(stan='стан не встановлено', op=op, bez_tekstu=bez,
                    pidstava=f"після підсумкової ухвали {ostannia['doc_id']} від {ostannia['adj']} без тексту: " + ', '.join(bez))
    if bez:
        return dict(stan='стан не встановлено', op=op, bez_tekstu=bez, pidstava='ухвали після відкриття без тексту: ' + ', '.join(bez))
    sumn = [x['doc_id'] for x in pislia if pidsumkova(tt[x['doc_id']]) == 'sumnivno']
    if sumn:                                      # 1.3 (№ 69)
        return dict(stan='стан не встановлено', op=op, bez_tekstu=[], pidstava='кінцева дія щодо частини вимог чи окремої заяви — '
                    'звірити: ' + ', '.join(sumn))
    return dict(stan='незавершена', op=op, bez_tekstu=[], pidstava='')


def need(mod, pip=None):
    try:
        return __import__(mod)
    except ImportError:
        sys.exit(f'Немає пакета «{pip or mod}». Встановіть залежності окремою командою: bash get.sh')


def run(cmd, cwd):
    print('→', ' '.join(cmd), flush=True)
    return subprocess.run(cmd, cwd=cwd).returncode


def d_(s):
    return dt.date.fromisoformat(s[:10]) if s else None


# ---------------------------------------------------------------- крок 1: дані
def dani(a):
    os.makedirs(a.vykhid, exist_ok=True)
    out = os.path.abspath(a.vykhid)
    vid, do = d_(a.vid), d_(a.do)
    y0 = a.roky_vid or vid.year
    y1 = dt.date.today().year
    ed = os.path.join(TUT, 'edrsr_vybirka.py')
    if run(['python3', '-I', ed, 'meta', '--years', f'{y0}-{y1}', '--court', a.sud_kod, '--kind', a.vyd, '--include-removed',
            '--out', 'docs.tsv'], out):         # 1.4 (№ 77): вилучене рішення (status 0) теж завершує справу
        sys.exit('Вибірку ЄДРСР не отримано (див. повідомлення edrsr_vybirka.py).')
    if not a.bez_navantazhennia:
        run(['python3', '-I', ed, 'meta', '--years', f'{y0}-{y1}', '--court', a.sud_kod, '--out', 'vsi.tsv'], out)
    if run(['python3', '-I', os.path.join(TUT, 'protokoly_poshuk.py'), '--court', a.sud_kod, '--from', f'{y0}-01-01',
            '--to', str(max(do, dt.date(do.year, 12, 31))), '--out', 'prot.tsv'], out):
        print('УВАГА: протоколи не отримано — дати надходження буде взято лише з текстів (у чаті потрібен add_repo '
              'viacheslavpleskach-cpu/protokoly-indeks для читання).')
    pd = need('pandas')
    d = pd.read_csv(os.path.join(out, 'docs.tsv'), sep='\t', dtype=str)
    t = d[(d.adjudication_date <= str(do) + 'T99') & d.judgment_code.isin(['2', '3', '5'])]
    have = {f[:-4] for f in os.listdir(os.path.join(out, 'texts'))} if os.path.isdir(os.path.join(out, 'texts')) else set()
    t = t[~t.doc_id.isin(have) & (t.status.fillna('1') != '0' if 'status' in t else True)]
    t.to_csv(os.path.join(out, '_texts_in.tsv'), sep='\t', index=False)
    print(f'Текстів до завантаження: {len(t)} (≈ {len(t) // 600 + 1} хв)')
    if len(t):
        run(['python3', '-I', ed, 'texts', '--in', '_texts_in.tsv', '--dir', 'texts', '--threads', '8'], out)
    print('Готово. Далі — команда analiz з тими самими --vykhid, --sud-kod, --vyd, --vid, --do.')


# ---------------------------------------------------------------- розбір текстів
def norm(t):
    t = t.replace('\xa0', ' ').replace('`', "'").replace('’', "'")
    return re.sub(r'[ \t]+', ' ', t)


def pdate(s):
    s = s.strip()
    try:
        m = re.fullmatch(D1, s)
        if m:
            return dt.date(int(m[3]), MON[m[2]], int(m[1]))
        m = re.fullmatch(D2, s)
        if m:
            y = int(m[3]); y = y + 2000 if y < 100 else y
            return dt.date(y, int(m[2]), int(m[1]))
    except ValueError:
        return None


class Teksty:
    def __init__(self, tdir):
        self.tdir, self.c = tdir, {}

    def __call__(self, doc):
        if doc not in self.c:
            f = os.path.join(self.tdir, f'{doc}.txt')
            self.c[doc] = norm(open(f, encoding='utf-8', errors='ignore').read()) if os.path.exists(f) else None
        return self.c[doc]


def is_open(t):
    """Чи відкрито ухвалою провадження. 1.4 (№ 82): за резолютивною частиною (вид OPEN — ukhvaly_stan_sprav.py). Раніше слова шукали в
    останніх двох третинах тексту (коротка ухвала з довгим роз'ясненням прав — «не відкрито») або в перших 600 знаках (повернення чи
    залишення без руху, де відкриття лише згадано, — «відкрито»). Без резолютивної частини — як раніше."""
    if not t:
        return False
    if za.pochatok_rez(t) is not None:
        return uss.vyd_akta('Ухвала', uss.clean(t))[0] == 'OPEN'
    low = t.lower(); tail = low[len(low) // 3:]
    if re.search(r'відмовити\s+у\s+відкритті', tail) and not OPEN_RES.search(tail):
        return False
    return bool(OPEN_RES.search(tail)) or bool(re.search(
        r'про\s+(?:прийняття\s+до\s+розгляду\s+та\s+)?відкриття\s+(?:спрощеного\s+|загального\s+)?(?:позовного\s+)?провадження', low[:600]))


def opening_from_text(t):
    if not t:
        return None
    for m in re.finditer(r'[Уу]хвал\w*[^.]{0,200}?від\s*' + DATE + r'[^.]{0,250}?(?:відкрит\w*|прийнят\w*\s+до\s+розгляду)', t[:12000]):
        d = pdate(m.group(1))
        if d and 'відмов' not in m.group(0):
            return d
    m = re.search(DATE + r'\s*(?:року|р\.)?[^.]{0,60}?(?:ухвал\w*)[^.]{0,200}?відкрит\w*\s+[^.]{0,40}провадження', t[:12000])
    return pdate(m.group(1)) if m else None


def receipt_from_text(t):
    if not t:
        return None
    head = t[:6000]
    for pat in [DATE + r'\s*(?:року|р\.)?\s*(?:до\s+[^.]{0,120}?)?(?:надійш|звернув|звернул|подав|подала|подано|зареєстр)',
                r'(?:надійш\w*|звернув\w*|звернул\w*|подан\w*|подав\w*)\s+(?:до\s+[^.]{0,120}?)?' + DATE]:
        m = re.search(pat, head)
        if m:
            d = pdate(m.group(1))
            if d:
                return d
    return None


def kluch(s):
    return ks.kliuch(str(s))                     # 1.4 (аудит № 10): спільний ключ справи — будь-яке тире й суфікс


def prizv(judge, merge):
    p = ks.prizvyshche(judge if isinstance(judge, str) else '')
    return merge.get(p, p)


# ---------------------------------------------------------------- крок 2: аналіз
def analiz(a):
    pd = need('pandas')
    out = os.path.abspath(a.vykhid)
    txt = Teksty(os.path.join(out, 'texts'))
    vid, do = d_(a.vid), d_(a.do)
    nv = d_(a.nadkhodzhennia_vid) if a.nadkhodzhennia_vid else vid
    merge = {}
    for pair in filter(None, (a.odna_osoba or '').split(',')):
        x = [s.strip() for s in pair.split('=')]
        for s in x[1:]:
            merge[s] = x[0]
    if a.kategoriia == '286':
        kat = lambda blob, subj: bool(A286.search(blob)) or bool(SUBJ286.search(subj))
        kat_nazva = 'ст. 286 КАС'
    elif a.tekst:
        rx = re.compile(a.tekst, re.I); kat = lambda blob, subj: bool(rx.search(blob)); kat_nazva = f'текст «{a.tekst}»'
    else:
        kat = lambda blob, subj: True; kat_nazva = 'усі справи'
    d = pd.read_csv(os.path.join(out, 'docs.tsv'), sep='\t', dtype=str)
    d['key'] = d.cause_num.map(kluch)
    d['adj'] = pd.to_datetime(d.adjudication_date.str[:10]).dt.date
    pf = os.path.join(out, 'prot.tsv')
    if os.path.exists(pf):
        p = pd.read_csv(pf, sep='\t', dtype=str)
        # 1.4 (№ 81): дата розподілу — лише distribution_start; дата внесення чи створення протоколу — тільки для порядку протоколів
        den = lambda s: pd.to_datetime(s.str[:10], errors='coerce').dt.date
        p['pdate'] = den(p.distribution_start)
        p['poriadok'] = den(p.distribution_start.fillna(p.entry_date).fillna(p.doc_create_date))
        p['sur'] = p.reporting_judge.map(lambda s: prizv(s, merge))
        p['key'] = p.case_number.map(kluch)
        pg = dict(tuple(p.groupby('key')))
    else:
        p = None; pg = {}
    # ---- справи з рішенням по суті
    rows = []
    for key, g in d.groupby('key'):
        g = g.sort_values(['adj', 'doc_id'])
        mer = g[g.judgment_code.isin(['3', '2']) & ~g.category_code.isin(EXC_CAT)]
        mer = mer[(mer.adj >= vid) & (mer.adj <= do)] if len(mer) else mer
        first_mer = g[g.judgment_code.isin(['3', '2']) & ~g.category_code.isin(EXC_CAT)]
        if mer.empty or first_mer.iloc[0].doc_id != mer.iloc[0].doc_id:
            continue   # перше рішення по суті — поза періодом
        dec = mer.iloc[0]; dtx = txt(dec.doc_id); surn = prizv(dec.judge, merge)
        opens = [r for _, r in g[g.judgment_code == '5'].iterrows() if r.adj <= dec.adj and is_open(txt(r.doc_id))]
        op = opens[0] if opens else None
        opj = next((o for o in opens if prizv(o.judge, merge) == surn), None)
        op_date = op.adj if op is not None else None; op_src = 'ухвала ЄДРСР' if op is not None else None
        if op_date is None:
            op_date = opening_from_text(dtx); op_src = 'текст рішення' if op_date else None
        hi = op_date or dec.adj
        rec = None; rec_src = None
        yy = re.search(r'/(\d\d)$', key)
        for t in ([txt(op.doc_id)] if op is not None else []) + [dtx] + [txt(x) for x in g.doc_id]:
            r_ = receipt_from_text(t)
            if r_ and yy and (not a.prefiks or key.startswith(a.prefiks)) and r_.year != 2000 + int(yy[1]):
                r_ = None
            if r_ and r_ <= hi:
                rec, rec_src = r_, 'текст ухвали/рішення'; break
        pp = pg.get(key)
        pp = pp.sort_values(['poriadok', 'doc_id'], kind='stable', na_position='first') if pp is not None else None
        first_prot = pp.pdate.iloc[0] if pp is not None and len(pp) else None
        if pd.isna(first_prot):                      # дата розподілу за першим протоколом невідома
            first_prot = None
        foreign = not key.startswith(a.prefiks) if a.prefiks else False
        lo = first_prot - dt.timedelta(days=45) if first_prot else None
        if rec is not None and (rec > hi or (lo and rec < lo) or (foreign and first_prot)):
            rec = None
        if rec is None and first_prot and first_prot <= hi:
            rec, rec_src = first_prot, 'протокол розподілу'
        to_j = to_j_t = None
        if pp is not None:
            pj = pp[(pp.sur == surn) & pp.poriadok.map(lambda x: pd.isna(x) or x <= dec.adj)]
            if len(pj):
                to_j, to_j_t = pj.pdate.iloc[-1], pj.protocol_type.iloc[-1]
                if pd.isna(to_j):
                    to_j, to_j_t = None, f"{to_j_t if isinstance(to_j_t, str) else 'протокол'} (дата розподілу невідома)"
        blob = ' '.join(x for x in [txt(op.doc_id) if op is not None else None, dtx] if x)
        subj = ' '.join(x[:2500] for x in [txt(op.doc_id) if op is not None else None, dtx] if x)
        new = (rec >= nv) if rec is not None else None
        rows.append(dict(
            cause_num=dec.cause_num, proc=';'.join(sorted(set(pp.proc_number.dropna()))) if pp is not None else None,
            judge=dec.judge.strip(), sur=surn, category=dec.category_name, kat=kat(blob, subj), new=new,
            receipt=rec, receipt_src=rec_src, to_judge=to_j, to_judge_type=to_j_t,
            opened=op_date, opened_src=op_src, opened_url=op.web_url if op is not None else None,
            open_judge=op.judge if op is not None else None,
            opened_by_judge=opj.adj if opj is not None else None,
            decided=dec.adj, decision_url=dec.web_url, decision_publ=d_(dec.date_publ) if isinstance(dec.date_publ, str) else None))
    r = pd.DataFrame(rows)
    # справи без дати надходження: за номером (номери в межах року — за порядком реєстрації)
    num = r.cause_num.map(kluch).str.extract(r'^(\d+/)(\d+)/(\d\d)$')
    r['_pref'], r['_n'], r['_y'] = num[0], pd.to_numeric(num[1]), pd.to_numeric(num[2])
    kn = r[r.receipt.notna() & (r._y == nv.year % 100)]
    mezha = {p: g[g.receipt < nv]._n.max() for p, g in kn.groupby('_pref')}
    def novyi(x):
        if x.new is not None and not pd.isna(x.new):
            return x.new
        if pd.isna(x._y):
            return None
        if 2000 + x._y > nv.year:
            return True
        if 2000 + x._y < nv.year:
            return None if (a.prefiks and x._pref != a.prefiks) else False
        if (nv.month, nv.day) == (1, 1):            # 1.4: номер цього року — справа надійшла не раніше 1 січня
            return True
        m = mezha.get(x._pref)
        return None if m is None or pd.isna(m) else bool(x._n > m)
    r['new'] = r.apply(novyi, axis=1)
    r = r.drop(columns=['_pref', '_n', '_y'])
    def dd(x, y):
        return [(z - w).days if (w is not None and not pd.isna(w)) else None for w, z in zip(r[x], r[y])]
    r['d_open'] = dd('opened', 'decided'); r['d_rec'] = dd('receipt', 'decided'); r['d_judge'] = dd('to_judge', 'decided')
    r.to_csv(os.path.join(out, 'cases.tsv'), sep='\t', index=False)
    # ---- незавершені на --do (1.1, аудит № 27: неповна історія — «стан не встановлено», поновлення — окремо)
    pend = []
    for key, g in d[d.adj <= do].groupby('key'):
        st_ = stan_nezavershenoi(g.to_dict('records'), do, txt)
        if st_ is None:
            continue
        op = st_['op']; last = g.sort_values(['adj', 'doc_id']).iloc[-1]
        subj = (txt(op['doc_id']) or '')[:2500]
        later = d[(d.key == key) & (d.adj > do) & d.judgment_code.isin(['2', '3']) & ~d.category_code.isin(EXC_CAT)]
        pend.append(dict(cause_num=last.cause_num, key=key, judge=last.judge, sur=prizv(last.judge, merge),
                         kat=kat(txt(op['doc_id']) or '', subj), opened=op['adj'], opened_url=op['web_url'], last_doc=last.adj,
                         last_url=last.web_url, age=(do - op['adj']).days,
                         decided_later=later.adj.min() if len(later) else None,
                         stan_edrsr=st_['stan'], pidstava=st_['pidstava']))
    pz = pd.DataFrame(pend, columns=['cause_num', 'key', 'judge', 'sur', 'kat', 'opened', 'opened_url', 'last_doc', 'last_url', 'age',
                                     'decided_later', 'stan_edrsr', 'pidstava'])
    pz['stan'] = None
    stan_note = 'не звірялося (немає кешу індексу «Стан розгляду справ» або --sud-nazva)'
    if a.sud_nazva and len(pz):
        fs = sorted(glob.glob(os.path.expanduser(a.stan_kesh)))
        if fs:
            duckdb = need('duckdb')
            dirs = sorted({os.path.dirname(f) for f in fs})
            fs = [f for f in fs if os.path.dirname(f) == dirs[-1]]
            con = duckdb.connect()
            s = con.execute(f"select case_number, stage_name, stage_date, registration_date from read_parquet({fs}) "
                            f"where court_name = ?", [a.sud_nazva]).df()
            s['key'] = s.case_number.map(kluch).str.lower()
            s['sd'] = pd.to_datetime(s.stage_date, format='%d.%m.%Y', errors='coerce')
            FIN = ('Розглянуто', 'Повернуто', 'Направлено за підсудністю', 'Відмовлено у відкритті провадження',
                   'Залишено без розгляду')
            done = set(s[s.stage_name.str.startswith(FIN, na=False) & (s.sd <= pd.Timestamp(do))].key)
            seen = set(s.key)
            pz['stan'] = pz.key.str.lower().map(lambda k: 'не знайдено' if k not in seen else ('завершено за індексом' if k in done else 'так'))
            stan_note = f'звірено з індексом «Стан розгляду справ» ({os.path.basename(dirs[-1])})'
    pz.to_csv(os.path.join(out, 'nezaversheni.tsv'), sep='\t', index=False)
    # ---- навантаження
    nav = None
    vf = os.path.join(out, 'vsi.tsv')
    if os.path.exists(vf):
        v = pd.read_csv(vf, sep='\t', dtype=str)
        v = v[(v.adjudication_date.str[:10] >= str(vid)) & (v.adjudication_date.str[:10] <= str(do))]
        v['sur'] = v.judge.map(lambda j: prizv(j, merge))
        v['vyd'] = v.justice_kind.map(VYD).fillna(v.justice_kind)
        v['suti'] = v.judgment_code.isin(['1', '2', '3'])
        nav = v
    zvit = vyvid(a, r, pz, nav, kat_nazva, stan_note, out)
    nevid = int((r.kat & r.new.isna()).sum())
    zvit['nadkhodzhennia_nevidome'] = nevid
    if nevid:
        zvit.setdefault('poperedzhennia', []).append(
            f'Для {nevid} справ не встановлено, чи надійшли вони з дати --nadkhodzhennia-vid: у порівняння не ввійшли («невідомо» в аркуші '
            '«Усі_справи»).')
    bez_daty = int(r.to_judge_type.fillna('').str.endswith('(дата розподілу невідома)').sum())
    zvit['bez_daty_rozpodilu'] = bez_daty
    if bez_daty:
        zvit.setdefault('poperedzhennia', []).append(
            f'У {bez_daty} справах протокол судді не має дати розподілу: дату надходження до судді не вказано, до середнього строку '
            'за нею справи не входять (дата внесення чи створення протоколу — не дата розподілу).')
    with open(os.path.join(out, 'pidsumok.json'), 'w', encoding='utf-8') as f_:
        json.dump(zvit, f_, ensure_ascii=False, indent=1, default=str)
    print(json.dumps(zvit, ensure_ascii=False, indent=1, default=str))


# ---------------------------------------------------------------- Excel
def vyvid(a, r, pz, nav, kat_nazva, stan_note, out):
    pd = need('pandas'); need('openpyxl')
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter as L
    vid, do = d_(a.vid), d_(a.do)
    nv = d_(a.nadkhodzhennia_vid) if a.nadkhodzhennia_vid else vid
    F = Font(name='Arial', size=10); B = Font(name='Arial', size=10, bold=True); H = Font(name='Arial', size=12, bold=True)
    LINK = Font(name='Arial', size=10, color='0563C1', underline='single')
    fill = PatternFill('solid', fgColor='DDEBF7'); hl = PatternFill('solid', fgColor='FFF2CC')
    th = Side(style='thin', color='BFBFBF'); BR = Border(left=th, right=th, top=th, bottom=th)
    sudd = prizv(a.suddia, {})
    sk = kluch(a.sprava) if a.sprava else None
    named = [s.strip() for s in (a.suddi or '').split(',') if s.strip()]
    wb = Workbook()

    def hdr(ws, row, cols, widths):
        for i, (c, w) in enumerate(zip(cols, widths), 1):
            x = ws.cell(row, i, c); x.font = B; x.fill = fill; x.border = BR
            x.alignment = Alignment(wrap_text=True, vertical='center'); ws.column_dimensions[L(i)].width = w
        ws.row_dimensions[row].height = 60

    def put(ws, n, j, v, font=F):
        if v is not None and not isinstance(v, (str, int, float, dt.date)) and pd.isna(v):
            v = None
        c = ws.cell(n, j, v); c.font = font; c.border = BR
        if isinstance(v, dt.date):
            c.number_format = 'DD.MM.YYYY'
        return c

    def link(ws, n, j, url):
        c = put(ws, n, j, None)
        if isinstance(url, str) and url.startswith('http'):
            c.value = url; c.hyperlink = url; c.font = LINK

    so = lambda b: 'так' if b else 'ні'
    # Усі_справи
    r = r.sort_values(['sur', 'decided']).reset_index(drop=True)
    ws = wb.active; ws.title = 'Усі_справи'
    hdr(ws, 1, ['№', 'Номер справи', 'Номер провадження (протоколи)', 'Суддя (доповідач, ЄДРСР)', 'Суддя (для зведення)',
                'Категорія (ЄДРСР)', f'Ознака: {kat_nazva}', f'Надійшла {nv:%d.%m.%Y} і пізніше', 'Дата надходження до суду',
                'Джерело дати надходження', 'Дата надходження до провадження судді (протокол)', 'Вид протоколу',
                'Дата відкриття провадження (перша ухвала)', 'Суддя, який відкрив провадження', 'Ухвала про відкриття (ЄДРСР)',
                'Дата відкриття суддею, який ухвалив рішення', 'Дата рішення по суті', 'Рішення (ЄДРСР)', 'Дата оприлюднення рішення',
                'Днів: відкриття → рішення', 'Днів: надходження до суду → рішення', 'Днів: надходження до судді → рішення',
                'Днів: відкриття цим суддею → рішення', 'Рік рішення', 'Рішення в межах періоду'],
        [6, 16, 22, 22, 18, 36, 10, 11, 12, 20, 13, 28, 12, 20, 40, 12, 12, 40, 12, 11, 11, 11, 11, 8, 10])
    for i, x in r.iterrows():
        n = i + 2
        vals = [i + 1, x.cause_num, x.proc, x.judge, x.sur, x.category, so(x.kat), {True: 'так', False: 'ні'}.get(x.new, 'невідомо'),
                x.receipt, x.receipt_src, x.to_judge, x.to_judge_type, x.opened,
                x.open_judge if isinstance(x.open_judge, str) else ('з тексту рішення' if x.opened_src == 'текст рішення' else None),
                None, x.opened_by_judge, x.decided, None, x.decision_publ]
        for j, v in enumerate(vals, 1):
            put(ws, n, j, v)
        link(ws, n, 15, x.opened_url); link(ws, n, 18, x.decision_url)
        for j, f in zip(range(20, 26), [f'=IF(M{n}="","",Q{n}-M{n})', f'=IF(I{n}="","",Q{n}-I{n})', f'=IF(K{n}="","",Q{n}-K{n})',
                                        f'=IF(P{n}="","",Q{n}-P{n})', f'=YEAR(Q{n})',
                                        f'=IF(AND(Q{n}>=DATE({vid.year},{vid.month},{vid.day}),Q{n}<=DATE({do.year},{do.month},{do.day})),"так","ні")']):
            c = put(ws, n, j, f); c.number_format = '0'
        if sk and kluch(x.cause_num) == sk:
            for j in range(1, 26):
                ws.cell(n, j).fill = hl
    NA = len(r) + 1
    ws.freeze_panes = 'C2'; ws.auto_filter.ref = f'A1:Y{NA}'
    rng = lambda col: f'Усі_справи!${col}$2:${col}${NA}'
    base = r[r.kat & (r.new == True)]
    judges = sorted(set(base.sur), key=lambda s: (s not in named, named.index(s) if s in named else 0, s))
    # Порівняння
    wc = wb.create_sheet('Порівняння', 0)
    wc['A1'] = f'Строки розгляду справ ({kat_nazva}), {a.sud_nazva or "суд " + a.sud_kod}'; wc['A1'].font = H
    wc['A2'] = (f'Справи, що надійшли {nv:%d.%m.%Y} і пізніше, перше рішення по суті ухвалено {vid:%d.%m.%Y}–{do:%d.%m.%Y}.'
                + (f' Строк розгляду — {a.strok} днів з дня відкриття провадження.' if a.strok else '')); wc['A2'].font = F
    st = a.strok or 10
    hdr(wc, 4, ['Суддя', 'Справ (рішень по суті)', 'Середній строк: відкриття → рішення, днів', 'Медіана, днів (обчислено)',
                f'Розглянуто ≤ {st} днів від відкриття', '> 365 днів від відкриття', 'Частка > 365 днів', 'Найдовший строк, днів',
                'Середній строк: надходження до суду → рішення, днів', 'Середній строк: надходження до судді → рішення, днів',
                'Місце за середнім строком (1 — найшвидше)', 'Перша справа вибірки', 'Остання справа вибірки'],
        [24, 12, 14, 12, 13, 13, 10, 12, 15, 15, 12, 12, 12])
    first = 5
    for k, jn in enumerate(judges):
        n = first + k
        cr = f'{rng("E")},"{jn}",{rng("G")},"так",{rng("H")},"так",{rng("Y")},"так"'
        g = base[base.sur == jn]
        put(wc, n, 1, jn + ('' if (not named or jn in named) else ' *'))
        put(wc, n, 2, f'=COUNTIFS({cr})')
        put(wc, n, 3, f'=IFERROR(AVERAGEIFS({rng("T")},{cr}),"")')
        med = g.d_open.dropna().median(); put(wc, n, 4, None if pd.isna(med) else float(med))
        put(wc, n, 5, f'=COUNTIFS({cr},{rng("T")},"<={st}")'); put(wc, n, 6, f'=COUNTIFS({cr},{rng("T")},">365")')
        put(wc, n, 7, f'=IF(B{n}=0,"",F{n}/B{n})'); put(wc, n, 8, f'=_xlfn.MAXIFS({rng("T")},{cr})')
        put(wc, n, 9, f'=IFERROR(AVERAGEIFS({rng("U")},{cr}),"")'); put(wc, n, 10, f'=IFERROR(AVERAGEIFS({rng("V")},{cr}),"")')
        put(wc, n, 11, f'=IF(C{n}="","",RANK(C{n},$C${first}:$C${first + len(judges) - 1},1))')
        put(wc, n, 12, g.decided.min()); put(wc, n, 13, g.decided.max())
    last = first + len(judges) - 1; t = last + 1
    cr = f'{rng("G")},"так",{rng("H")},"так",{rng("Y")},"так"'
    put(wc, t, 1, 'Усього по суду', B); put(wc, t, 2, f'=SUM(B{first}:B{last})', B)
    put(wc, t, 3, f'=AVERAGEIFS({rng("T")},{cr})', B); put(wc, t, 4, float(base.d_open.dropna().median()) if len(base) else None, B)
    put(wc, t, 5, f'=COUNTIFS({cr},{rng("T")},"<={st}")', B); put(wc, t, 6, f'=COUNTIFS({cr},{rng("T")},">365")', B)
    put(wc, t, 7, f'=IF(B{t}=0,"",F{t}/B{t})', B); put(wc, t, 8, f'=_xlfn.MAXIFS({rng("T")},{cr})', B)
    put(wc, t, 9, f'=AVERAGEIFS({rng("U")},{cr})', B); put(wc, t, 10, f'=AVERAGEIFS({rng("V")},{cr})', B)
    for n in range(first, t + 1):
        for j in range(1, 14):
            c = wc.cell(n, j)
            c.number_format = '0.0%' if j == 7 else ('DD.MM.YYYY' if j in (12, 13) else ('0' if j in (2, 5, 6, 8, 11) else '0.0'))
            if str(wc.cell(n, 1).value).startswith(sudd):
                c.fill = hl; c.font = B
    notes = []
    if named:
        notes.append('* суддя не названий у переліку, включено для повноти показника суду.')
    if sk:
        x = r[r.cause_num.map(kluch) == sk]
        if len(x) and not pd.isna(x.d_open.iloc[0]):
            rank = int((base.d_open > x.d_open.iloc[0]).sum()) + 1
            notes.append(f'Справа № {a.sprava}: відкриття {x.opened.iloc[0]:%d.%m.%Y} → рішення {x.decided.iloc[0]:%d.%m.%Y} — '
                         f'{int(x.d_open.iloc[0])} днів; місце за тривалістю серед {base.d_open.notna().sum()} справ вибірки — {rank} '
                         f'(1 — найдовша); рядок виділено в аркуші «Усі_справи».')
    notes += ['Медіану обчислено під час складання таблиці (Excel не рахує медіану за умовою); решта — формулами з аркуша «Усі_справи».',
              'Колонки «Перша/остання справа вибірки» показують, за який проміжок у судді є справи: суддя, який почав розглядати '
              'справи пізніше, не може мати довгих строків у межах періоду — порівнювати з обережністю.',
              f'Справи, не вирішені на {do:%d.%m.%Y}, у показники не входять — їх наведено в аркуші «Незавершені».']
    for k, s in enumerate(notes):
        wc.cell(t + 2 + k, 1, s).font = F
    wc.freeze_panes = 'B5'
    # За_роками
    wy = wb.create_sheet('За_роками', 1)
    roky = list(range(vid.year, do.year + 1))
    wy['A1'] = f'Середній строк від відкриття до рішення ({kat_nazva}), днів — за роком ухвалення рішення'; wy['A1'].font = H
    hdr(wy, 3, ['Суддя'] + [f'{y}: справ' for y in roky] + [f'{y}: середній строк' for y in roky], [24] + [9] * len(roky) + [11] * len(roky))
    for k, jn in enumerate(judges):
        n = 4 + k; put(wy, n, 1, jn)
        for q, y in enumerate(roky):
            c1 = f'{rng("E")},$A{n},{rng("G")},"так",{rng("H")},"так",{rng("X")},{y},{rng("Y")},"так"'
            put(wy, n, 2 + q, f'=COUNTIFS({c1})')
            put(wy, n, 2 + len(roky) + q, f'=IFERROR(AVERAGEIFS({rng("T")},{c1}),"")').number_format = '0'
        if jn == sudd:
            for j in range(1, 2 + 2 * len(roky)):
                wy.cell(n, j).fill = hl
    # Суддя
    wa = wb.create_sheet(sudd[:28], 0)
    s_ = r[r.sur == sudd].copy(); s_['grp'] = s_.new.map(lambda v: 0 if v is True else 1)
    s_ = s_.sort_values(['grp', 'decided'])
    wa['A1'] = f'Справи, у яких суддя {a.suddia} ухвалила (ухвалив) рішення по суті з {vid:%d.%m.%Y} по {do:%d.%m.%Y}'; wa['A1'].font = H
    wa['A2'] = (f'Розділ 1 — справи, що надійшли {nv:%d.%m.%Y} і пізніше; розділ 2 — давніші (довідково). Ознака «{kat_nazva}» — у колонці E; '
                f'справ без ознаки в розділі 1: {int((~s_[s_.grp == 0].kat).sum())}.'); wa['A2'].font = F
    hdr(wa, 4, ['№', 'Номер справи', 'Номер провадження', 'Категорія (ЄДРСР)', kat_nazva, 'Дата надходження до суду', 'Джерело дати',
                'Дата надходження до провадження судді', 'Вид протоколу', 'Дата відкриття провадження', 'Ухвала про відкриття (ЄДРСР)',
                'Дата рішення по суті', 'Рішення (ЄДРСР)', 'Днів: відкриття → рішення', 'Днів: надходження до суду → рішення',
                'Днів: надходження до судді → рішення'], [5, 15, 20, 32, 8, 12, 20, 12, 26, 12, 40, 12, 40, 11, 11, 11])
    n = 5; sec = None; rows_ = {}
    for _, x in s_.iterrows():
        if x.grp != sec:
            sec = x.grp
            wa.cell(n, 1, f'Розділ 1. Справи, що надійшли {nv:%d.%m.%Y} і пізніше' if sec == 0 else f'Розділ 2. Справи, що надійшли раніше (довідково)').font = B
            n += 1; num = 0; rows_[sec] = [n, n]
        num += 1
        for j, v in enumerate([num, x.cause_num, x.proc, x.category, so(x.kat), x.receipt, x.receipt_src, x.to_judge, x.to_judge_type,
                               x.opened, None, x.decided, None], 1):
            put(wa, n, j, v)
        link(wa, n, 11, x.opened_url); link(wa, n, 13, x.decision_url)
        for j, f in zip((14, 15, 16), (f'=IF(J{n}="","",L{n}-J{n})', f'=IF(F{n}="","",L{n}-F{n})', f'=IF(H{n}="","",L{n}-H{n})')):
            put(wa, n, j, f).number_format = '0'
        if sk and kluch(x.cause_num) == sk:
            for j in range(1, 17):
                wa.cell(n, j).fill = hl
        rows_[sec][1] = n; n += 1
    if 0 in rows_:
        s0, s1 = rows_[0]; n += 1
        wa.cell(n, 2, 'Показники (розділ 1)').font = B; n += 1
        for k, f in [('Справ у розділі 1', f'=COUNTA(B{s0}:B{s1})'), ('Середній строк: відкриття → рішення, днів', f'=AVERAGE(N{s0}:N{s1})'),
                     ('Медіана: відкриття → рішення, днів', f'=MEDIAN(N{s0}:N{s1})'), (f'Розглянуто ≤ {st} днів від відкриття', f'=COUNTIF(N{s0}:N{s1},"<={st}")'),
                     ('Розглянуто > 365 днів від відкриття', f'=COUNTIF(N{s0}:N{s1},">365")'), ('Найкоротший строк, днів', f'=MIN(N{s0}:N{s1})'),
                     ('Найдовший строк, днів', f'=MAX(N{s0}:N{s1})'), ('Середній строк: надходження до суду → рішення, днів', f'=AVERAGE(O{s0}:O{s1})'),
                     ('Середній строк: надходження до судді → рішення, днів', f'=AVERAGE(P{s0}:P{s1})')]:
            wa.cell(n, 2, k).font = F; c = wa.cell(n, 6, f); c.font = B; c.number_format = '0.0'; n += 1
    wa.freeze_panes = 'C5'
    zvit = {'versiia': VERSIIA, 'kategoriia': kat_nazva, 'period': [str(vid), str(do)], 'nadkhodzhennia_vid': str(nv),
            'sprav_z_rishenniam': len(r), 'u_porivnianni': int(len(base)), 'suddiv': len(judges)}
    # Під час справи
    if a.periody:
        wp = wb.create_sheet('Під_час_справи', 1)
        wp['A1'] = f'Рішення по суті судді {a.suddia} у періоди перебування справи № {a.sprava or "—"} у її (його) провадженні'; wp['A1'].font = H
        hdr(wp, 3, ['Період', 'Справ, вирішених по суті', f'з них — {kat_nazva}', f'з них надійшли {nv:%d.%m.%Y} і пізніше',
                    'з них надійшли до суду після початку періоду', 'Середній строк від відкриття до рішення, днів'], [34, 12, 12, 14, 14, 14])
        zvit['periody'] = []
        for k, per in enumerate(a.periody.split(',')):
            lo, hi = [d_(z.strip()) for z in per.split(':')]
            w = r[(r.sur == sudd) & (r.decided >= lo) & (r.decided <= hi)]
            vals = [f'{lo:%d.%m.%Y} – {hi:%d.%m.%Y}', len(w), int(w.kat.sum()), int((w.new == True).sum()),
                    int(sum(1 for z in w.receipt if z is not None and not pd.isna(z) and z > lo)),
                    round(w.d_open.mean(), 1) if w.d_open.notna().any() else None]
            for j, v in enumerate(vals, 1):
                put(wp, 4 + k, j, v)
            zvit['periody'].append(vals)
        wp.cell(7, 1, 'Значення обчислено під час вибірки; перелік справ — аркуш судді і «Усі_справи».').font = F
    # Незавершені
    wn = wb.create_sheet('Незавершені', 3)
    wn['A1'] = f'Справи з відкритим провадженням, не вирішені на {do:%d.%m.%Y} (за ЄДРСР)'; wn['A1'].font = H
    wn['A2'] = ('Немає рішення по суті й підсумкової ухвали (закриття, без розгляду, повернення, передача за підсудністю, відмова у відкритті) '
                f'до дати; суддя — доповідач останнього документа справи до дати. Стан розгляду справ: {stan_note}. '
                '«Стан за ЄДРСР»: «незавершена» — усі ухвали після відкриття мають текст; «стан не встановлено» — текст частини ухвал '
                'відсутній, тож підсумкову ухвалу не виключено (до зведення незавершених не входить); «поновлено після підсумкової ухвали» — '
                'провадження поновлено після закриття чи повернення. Скасування підсумкової ухвали апеляційним судом у вибірці суду не видно.'); wn['A2'].font = F
    pz = pz.sort_values(['sur', 'opened']).reset_index(drop=True) if len(pz) else pz
    NP = len(pz) + 5
    hdr(wn, 4, ['№', 'Номер справи', 'Суддя (останній документ)', 'Суддя (для зведення)', kat_nazva, 'Дата відкриття', 'Ухвала про відкриття (ЄДРСР)',
                'Останній документ до дати', 'Останній документ (ЄДРСР)', f'Днів від відкриття до {do:%d.%m.%Y}', 'Рішення по суті ухвалено пізніше',
                'Підтверджено стан розгляду', 'Стан за ЄДРСР', 'Підстава (ID ухвал)'], [5, 16, 22, 18, 8, 12, 40, 12, 40, 12, 12, 16, 18, 50])
    for i, x in pz.iterrows():
        n = i + 5
        for j, v in enumerate([i + 1, x.cause_num, x.judge, x.sur, so(x.kat), x.opened, None, x.last_doc, None, None, x.decided_later, x.stan, x.stan_edrsr, x.pidstava], 1):
            put(wn, n, j, v)
        link(wn, n, 7, x.opened_url); link(wn, n, 9, x.last_url)
        put(wn, n, 10, f'=DATE({do.year},{do.month},{do.day})-F{n}').number_format = '0'
    # зведення незавершених
    ws2 = wb.create_sheet('Незавершені_зведення', 4)
    ws2['A1'] = f'Незавершені справи на {do:%d.%m.%Y} за суддями ({kat_nazva})'; ws2['A1'].font = H
    hdr(ws2, 3, ['Суддя', 'Незавершених справ', 'Середній вік від відкриття, днів', 'Понад 365 днів', 'Найстаріша, днів',
                 'з них підтверджено стан розгляду', 'Стан не встановлено (неповна історія)', 'з них поновлено після підсумкової ухвали'],
        [24, 12, 14, 12, 12, 14, 14, 14])
    pr = lambda col: f'Незавершені!${col}$5:${col}${max(NP, 5)}'
    jp = sorted(set(pz.sur) if len(pz) else [], key=lambda s: (s not in named, named.index(s) if s in named else 0, s))
    for k, jn in enumerate(jp):
        n = 4 + k; c0 = f'{pr("D")},"{jn}",{pr("E")},"так"'; c_ = f'{c0},{pr("M")},"<>стан не встановлено"'
        put(ws2, n, 1, jn); put(ws2, n, 2, f'=COUNTIFS({c_})'); put(ws2, n, 3, f'=IFERROR(AVERAGEIFS({pr("J")},{c_}),"")').number_format = '0.0'
        put(ws2, n, 4, f'=COUNTIFS({c_},{pr("J")},">365")'); put(ws2, n, 5, f'=IFERROR(_xlfn.MAXIFS({pr("J")},{c_}),"")')
        put(ws2, n, 6, f'=COUNTIFS({c_},{pr("L")},"так")')
        put(ws2, n, 7, f'=COUNTIFS({c0},{pr("M")},"стан не встановлено")')
        put(ws2, n, 8, f'=COUNTIFS({c0},{pr("M")},"поновлено після підсумкової ухвали")')
        if jn == sudd:
            for j in range(1, 9):
                ws2.cell(n, j).fill = hl
    pa = pz[(pz.sur == sudd) & pz.kat] if len(pz) else pz
    ps = pa[pa.stan_edrsr != 'стан не встановлено'] if len(pa) else pa
    zvit['nezaversheni_suddi'] = {'sprav': len(ps), 'serednii_vik': round(ps.age.mean(), 1) if len(ps) else None,
                                  'ponad_rik': int((ps.age > 365).sum()) if len(ps) else 0,
                                  'ponovleno': int((ps.stan_edrsr == 'поновлено після підсумкової ухвали').sum()) if len(ps) else 0,
                                  'stan_ne_vstanovleno': int((pa.stan_edrsr == 'стан не встановлено').sum()) if len(pa) else 0}
    zvit['nezaversheni_usi'] = {k: int((pz.stan_edrsr == k).sum()) if len(pz) else 0
                                for k in ('незавершена', 'поновлено після підсумкової ухвали', 'стан не встановлено')}
    if zvit['nezaversheni_usi']['стан не встановлено']:
        zvit.setdefault('poperedzhennia', []).append(
            f"Стан не встановлено для {zvit['nezaversheni_usi']['стан не встановлено']} справ: тексту частини ухвал після відкриття "
            'немає — до незавершених не зараховано; перелік і ID — аркуш «Незавершені», колонки «Стан за ЄДРСР» і «Підстава».')
    # Навантаження
    if nav is not None:
        wl = wb.create_sheet('Навантаження', 5)
        wl['A1'] = f'Документи суддів в ЄДРСР за видами судочинства, ухвалені {vid:%d.%m.%Y}–{do:%d.%m.%Y}'; wl['A1'].font = H
        wl['A2'] = ('«Рішення по суті» — вироки, постанови, рішення (у цивільних і адміністративних — рішення; у справах про адмінправопорушення — постанови; '
                    'у кримінальному — вироки; ухвали слідчого судді — серед «усього документів»). «На місяць» — за місяцями від першого до останнього документа '
                    'судді в періоді. Обчислено під час вибірки.'); wl['A2'].font = F
        vy = [k for k in ['Цивільне', 'Кримінальне', 'Адміністративне', 'Адмінправопорушення', 'Господарське'] if k in set(nav.vyd)]
        cols = ['Суддя'] + [f'{k}: документів' for k in vy] + ['Усього документів'] + [f'{k}: рішень по суті' for k in vy] + \
               ['Усього рішень по суті', 'Перший документ', 'Останній документ', 'Місяців', 'Документів на місяць', 'Рішень по суті на місяць']
        hdr(wl, 4, cols, [24] + [11] * (len(cols) - 1))
        jl = [j for j in (named or judges)]
        jl += [s for s in sorted(set(judges) - set(jl))]
        zvit['navantazhennia'] = {}
        for k, jn in enumerate(jl):
            g = nav[nav.sur == jn]; n = 5 + k
            if g.empty:
                continue
            row = [jn] + [int((g.vyd == v).sum()) for v in vy] + [len(g)] + [int(((g.vyd == v) & g.suti).sum()) for v in vy] + [int(g.suti.sum())]
            f0, f1 = d_(g.adjudication_date.min()), d_(g.adjudication_date.max())
            mis = max(1, round(((f1 - f0).days + 1) / 30.44, 1))
            row += [f0, f1, mis, round(len(g) / mis, 1), round(g.suti.sum() / mis, 1)]
            for j, v in enumerate(row, 1):
                put(wl, n, j, v)
            if jn == sudd:
                for j in range(1, len(row) + 1):
                    wl.cell(n, j).fill = hl
            zvit['navantazhennia'][jn] = {'dokumentiv': len(g), 'po_suti': int(g.suti.sum()), 'na_misiats': round(len(g) / mis, 1)}
    # Методика
    wm = wb.create_sheet('Методика_джерела')
    dz = []
    for f in ('docs.tsv', 'vsi.tsv'):
        p_ = os.path.join(out, f + '.dzherela.txt')
        if os.path.exists(p_):
            dz += [f'{f}: ' + s.strip() for s in open(p_, encoding='utf-8') if s.strip()]
    lines = ['Джерела даних', *dz,
             'Протоколи автоматизованого розподілу — покажчик protokoly-indeks (з 28.04.2021).' if os.path.exists(os.path.join(out, 'prot.tsv')) else 'Протоколи розподілу не використано.',
             f'Тексти — od.reyestr.court.gov.ua. Вибірка {dt.date.today():%d.%m.%Y}, stroky_porivniannia.py {VERSIIA}. Автор — В\'ячеслав Плескач.', '',
             'Відбір і обчислення', *[s.strip() for s in __doc__.split('Що рахується:')[1].split('Обмеження')[0].split('\n  * ') if s.strip()], '',
             'Обмеження', __doc__.split('Обмеження (переносяться в аркуш «Методика_джерела»):')[1].strip().replace('\n', ' ')]
    dd_ = pd.read_csv(os.path.join(out, 'docs.tsv'), sep='\t', dtype=str)
    dd_ = dd_[(dd_.adjudication_date.str[:10] <= str(do)) & dd_.judgment_code.isin(['2', '3', '5'])]
    bez = [x for x in dd_.doc_id if not os.path.exists(os.path.join(out, 'texts', f'{x}.txt'))]
    lines.append(f'Документів (рішення, постанови, ухвали до {do:%d.%m.%Y}) без тексту: {len(bez)} з {len(dd_)}'
                 + (f' — {", ".join(bez[:30])}' + (' …' if len(bez) > 30 else '') if bez else '') + '.')
    zvit['bez_tekstu'] = bez
    ry = str(a.roky_vid or vid.year)
    zamina = [('--vid … --do', f'{vid:%d.%m.%Y}–{do:%d.%m.%Y}'), ('--nadkhodzhennia-vid (типово — --vid)', f'{nv:%d.%m.%Y}'),
              ('--roky-vid', ry), ('--do', f'{do:%d.%m.%Y}'), ('--sud-nazva', 'назву суду')]
    for i, s_ in enumerate(lines):
        for x, y in zamina:
            s_ = s_.replace(x, y)
        lines[i] = s_
    for k, s in enumerate(lines, 1):
        c = wm.cell(k, 1, re.sub(r'\s+', ' ', s)); c.font = B if s in ('Джерела даних', 'Відбір і обчислення', 'Обмеження') else F
        c.alignment = Alignment(wrap_text=True)
    wm.column_dimensions['A'].width = 150
    wb.properties.creator = "В'ячеслав Плескач"; wb.properties.lastModifiedBy = "В'ячеслав Плескач"
    fn = os.path.join(out, (a.nazva or 'stroky') + '.xlsx'); wb.save(fn)
    zvit['fail'] = fn
    sb = base[base.sur == sudd]
    zvit['suddia'] = {'sprav': len(sb), 'serednii': round(sb.d_open.mean(), 1) if len(sb) else None,
                      'mediana': sb.d_open.median() if len(sb) else None, 'ponad_rik': int((sb.d_open > 365).sum()),
                      'v_stroky': int((sb.d_open <= st).sum())}
    zvit['sud'] = {'serednii': round(base.d_open.mean(), 1), 'mediana': base.d_open.median(), 'v_stroky': int((base.d_open <= st).sum())}
    return zvit


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sp = ap.add_subparsers(dest='cmd', required=True)
    for nm in ('dani', 'analiz'):
        s = sp.add_parser(nm)
        s.add_argument('--vykhid', required=True, help='тека результатів')
        s.add_argument('--sud-kod', required=True, help='код суду ЄДРСР (edrsr_vybirka.py courts --name …)')
        s.add_argument('--vyd', default='4', choices=['1', '4'], help='вид судочинства: 4 — адміністративне, 1 — цивільне')
        s.add_argument('--vid', required=True, help='початок періоду рішень, РРРР-ММ-ДД')
        s.add_argument('--do', required=True, help='кінець періоду рішень і дата для незавершених, РРРР-ММ-ДД')
        s.add_argument('--roky-vid', type=int, help='з якого року надходження до ЄДРСР брати документи (типово — рік --vid)')
    s = sp.choices['dani']
    s.add_argument('--bez-navantazhennia', action='store_true', help='не завантажувати документи інших видів судочинства')
    s = sp.choices['analiz']
    s.add_argument('--suddia', required=True, help='як у колонці judge ЄДРСР, напр. «Аксьонова Н. М.»')
    s.add_argument('--kategoriia', default='vsi', choices=['286', 'vsi'])
    s.add_argument('--tekst', help='власна ознака категорії — регулярний вираз за текстом ухвали про відкриття і рішення')
    s.add_argument('--strok', type=int, default=0, help='строк розгляду з дня відкриття, днів (ст. 286 КАС — 10)')
    s.add_argument('--nadkhodzhennia-vid', help='у порівняння — справи, що надійшли з цієї дати (типово --vid)')
    s.add_argument('--sprava', help='справа скаржника — виділяється, рахується її місце за тривалістю')
    s.add_argument('--periody', help='періоди перебування справи в судді: «РРРР-ММ-ДД:РРРР-ММ-ДД,…»')
    s.add_argument('--suddi', help='судді, названі в ухвалі чи дорученні (через кому, прізвища) — інші позначаються «*»')
    s.add_argument('--odna-osoba', help='зміна прізвища: «Нове=Старе[,…]», напр. «Кицюк=Жовноватюк»')
    s.add_argument('--prefiks', default='', help='префікс номерів справ суду, напр. «760/» (справи з іншим — передані з інших судів)')
    s.add_argument('--sud-nazva', help='повна назва суду — для звірки незавершених з індексом «Стан розгляду справ»')
    s.add_argument('--stan-kesh', default='~/.cache/stan_indeks/*/stan_istoriia_*.parquet', help='шаблон файлів кешу stan_poshuk.py')
    s.add_argument('--nazva', help='назва файла Excel без розширення')
    a = ap.parse_args()
    (dani if a.cmd == 'dani' else analiz)(a)


if __name__ == '__main__':
    main()
