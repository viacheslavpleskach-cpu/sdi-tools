#!/usr/bin/env python3
"""povernennia_stroky.py — чи не повернуто позовну заяву до закінчення строку на усунення недоліків. Версія 1.0 (23.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 354 (перевірка скарги у справі № 580/13272/25). Для скарг на те, що суддя повернув
позов «через неусунення недоліків», хоча строк ще тривав: переглядає всі ухвали судді за період і знаходить подібні випадки.

  python3 -I povernennia_stroky.py --in suddia.tsv --dir texts [--out povernennia]

  --in   вибірка edrsr_vybirka.py meta (ухвали судді: --judge … --court-name … --form 5); потрібні doc_id, cause_num, adjudication_date
  --dir  тека текстів edrsr_vybirka.py texts (файли <doc_id>.txt)
Результат: <out>.xlsx (аркуші «Перевірити», «Усі повернення», «Підсумок»), <out>.tsv і підсумок у консолі.

Як рахує. З тексту самої ухвали про повернення беруться дата отримання ухвали про недоліки і строк у днях. Перебіг — з наступного
дня; якщо останній день — субота чи неділя, він переноситься на понеділок (ч. 1, 6 ст. 120 КАС, ч. 1 ст. 123, ч. 3 ст. 124 ЦПК, ч. 1, 4 ст. 116 ГПК).
Стан кожної ухвали:
  до закінчення строку   ухвалу датовано раніше за останній день
  в останній день строку ухвалу датовано останнім днем: строк триває до кінця дня, тож за датою вона передчасна
  після строку           ухвалу датовано пізніше
  не отримано            в ухвалі сказано, що позивач копії не отримав: строк за текстом не рахується
  не розпізнано          немає дати отримання чи строку (колонка «Причина»)
  за заявою позивача     відкликання, прохання повернути чи залишити без розгляду — строк тут не важить
  інша підстава          зловживання правами, підписано не тією особою, причини пропуску строку звернення неповажні тощо

Чого НЕ показує — це кандидати, а не встановлені порушення:
- чи подавав позивач документи й коли їх зареєстровано, о котрій годині постановлено ухвалу — лише за матеріалами справи;
- дату отримання взято зі слів судді в ухвалі; після 17:00 документ вважається врученим наступного робочого дня (ч. 6 ст. 251 КАС),
  тож строк міг закінчитися пізніше — рядок з годиною отримання має примітку;
- якщо суд сам назвав останній день («усунути недоліки в строк до …»), береться пізніша з двох дат, розбіжність — у примітці;
- святкові дні не переносяться (під воєнним станом вони робочі — ст. 6 Закону № 2136-IX), але позначаються приміткою;
- строк у робочих днях і кілька різних дат отримання — у примітці: такий рядок звірити з текстом.
Перевірено 23.12.2026: Черкаський ОАС (одна суддя, 2025–2026: розпізнано 285 з 311 ухвал, де копію отримано), Полтавський ОАС
(17 з 18) і Соснівський районний суд м. Черкаси, цивільні справи (8 з 22) — за місяць-два 2026 р.; у загальних судах
ухвали коротші, тож нерозпізнаних більше. Господарських справ не перевіряли.
Кількість нерозпізнаних завжди називати поруч із результатом: «серед N ухвал, у яких дати розпізнано».
"""
import argparse, collections, csv, datetime as dt, os, re, sys

VERSIIA = '1.0'
MISIATSI = {m: i for i, m in enumerate(('січня', 'лютого', 'березня', 'квітня', 'травня', 'червня', 'липня', 'серпня', 'вересня',
                                        'жовтня', 'листопада', 'грудня'), 1)}
CHYSLA = {'один': 1, 'одного': 1, 'два': 2, 'двох': 2, 'дво': 2, 'три': 3, 'трьох': 3, 'трьо': 3, 'чотири': 4, 'чотирьох': 4,
          "п'ять": 5, "п'яти": 5, 'шість': 6, 'шести': 6, 'сім': 7, 'семи': 7, 'вісім': 8, 'восьми': 8, "дев'ять": 9, "дев'яти": 9,
          'десять': 10, 'десяти': 10, "п'ятнадцять": 15, "п'ятнадцяти": 15}
SVIATA = {(1, 1), (8, 3), (1, 5), (8, 5), (28, 6), (15, 7), (24, 8), (1, 10), (25, 12)}
DATA = r'(?:\d{1,2}·\d{2}·\d{4}|\d{1,2}\s+(?:' + '|'.join(MISIATSI) + r')\s+\d{4})'
CH = '|'.join(sorted(map(re.escape, CHYSLA), key=len, reverse=True))
STROK = re.compile(rf"\b(?P<n>\d{{1,2}}|{CH})[\s-]*(?:\((?:\d{{1,2}}|{CH})\)\s*)?(?:-?ти\s*)?(?P<rob>робоч\w+\s+|календарн\w+\s+)?-?(?:днів|дні|день|денн\w+)", re.I)
DATA_RE = re.compile(rf"(?<!\d){DATA}(?:\s*(?:року|р·))?", re.I)
DO_DATY = re.compile(rf"(?:строк|термін|усун\w+)[^.;]{{0,60}}?\s(?:до|по)\s+(?P<d>{DATA})", re.I)      # «мав усунути недоліки у строк до 16.09.2026»
PODANO = re.compile(r"(?:подан|подав|подал|надійшл|надісла|направ|звернув|звернул)\w*[^.;]{0,140}?(?:про|на)\s+усунення\s+недолік", re.I)
NE_OTRYMANO = re.compile(r"не\s+(?:отрим|вруч)\w+|поверну\w+[^.]{0,60}(?:закінченн\w+\s+(?:встановленого\s+)?терміну|адресат\w*\s+відсутн)", re.I)
ZAIAVA = re.compile(r"(?:заяв|клопотанн)\w*[^.;]{0,140}?про\s+(?:відкликання|повернення|залишення\s+(?:без\s+розгляду|(?:його\s+|її\s+)?(?:позов|адміністративн)\w*[^.;]{0,40}без\s+розгляду))"
                    r"|(?:просить|просив|просила)\s+повернути\s+(?:йому\s+|їй\s+)?позовн", re.I)
NEDOLIKY = re.compile(r"(?:недолік\w*[^.;]{0,160}?не\s+(?:було\s+)?усун(?!енн)|не\s+(?:було\s+)?усун(?!енн)\w*[^.;]{0,80}?недолік|вимог\w*\s+ухвали[^.;]{0,120}?не\s+(?:було\s+)?викон|не\s+(?:було\s+)?викон\w*[^.;]{0,60}?вимог)", re.I)
# переказ норми, а не факту: «позивач не усунув недоліки позовної заяви, яку залишено без руху, у встановлений судом строк»
NORMA = re.compile(r"якщо\s*:?\s*(?:\d\)\s*)?(?:позивач|заявник|особа)[^.]{0,20}не\s+усунув", re.I)


def chysty(t):
    """Один пробіл, один апостроф; крапки в датах і скороченнях — «·», щоб крапка в тексті означала лише кінець речення."""
    t = re.sub(r'[`’ʼ‘´]', "'", t.replace('\xa0', ' '))
    t = re.sub(r'(\d{1,2})\.(\d{2})\.(\d{4})', r'\1·\2·\3', re.sub(r'\s+', ' ', t))
    return re.sub(r'\b(ч|ст|п|пп|р|рр|м|вх|ін|т|с|абз|обл|вул|буд)\.', r'\1·', t).strip()


def data(s):
    m = re.fullmatch(r'(\d{1,2})[.·](\d{2})[.·](\d{4})', s)
    try:
        if m:
            return dt.date(int(m[3]), int(m[2]), int(m[1]))
        d, mis, r = s.split()
        return dt.date(int(r), MISIATSI[mis.lower()], int(d))
    except (ValueError, KeyError):
        return None


def rozdily(t):
    """(мотивувальна частина, резолютивна): резолютивна — після останнього заголовка «УХВАЛИВ:» / «постановив:»."""
    m = list(re.finditer(r'(?:У\s*Х\s*В\s*А\s*Л\s*И\s*(?:В|Л\s*А|Л\s*О)|П\s*О\s*С\s*Т\s*А\s*Н\s*О\s*В\s*И\s*(?:В|Л\s*А|Л\s*О))\b\s*:?|(?:ухвалив|постановив|ухвалила|постановила)\s*:', t))
    return (t[:m[-1].start()], t[m[-1].end():]) if m else (t, '')


def tse_povernennia(rez):
    r = rez[:1500]
    if re.search(r'\bвідмовити\b[^.]{0,120}повернен|\bзалишити\b[^;]{0,900}?без\s+руху|\bпродовжити\b[^.;]{0,200}строк', r, re.I):
        return False                                        # ухвала про залишення без руху лише попереджає про повернення
    return bool(re.search(r"(?:позовн\w+\s+заяв|\bпозов\b)[^;]{0,900}?(?:\bповернути\b|вважати\s+неподан)|\bповернути\b[^.;]{0,160}?позов", r, re.I))


def ostannii_den(otrymano, dni, robochi=False):
    d = otrymano
    if robochi:
        while dni:
            d += dt.timedelta(1)
            dni -= d.weekday() < 5
        return d
    d += dt.timedelta(dni)
    while d.weekday() > 4:
        d += dt.timedelta(1)
    return d


def daty_otrymannia(v):
    """[(позиція, дата)] отримання ухвали: поруч у тому самому реченні «отримав / вручено / доставлено», а перед датою не «від» (дата
    самої ухвали), не «станом на» і не «до» (кінець строку)."""
    out = []
    for m in DATA_RE.finditer(v):
        pered = re.split(r'[.;]', v[max(0, m.start() - 170):m.start()])[-1]
        pislia = re.split(r'[.;,]', v[m.end():m.end() + 60])[0]
        if re.search(rf'(?:\bвід\s+(?:{DATA}(?:\s*(?:року|р·))?\s*(?:,|та|і)\s*)*|(?:станом\s+на|\bдо|\bпо)\s+)$', pered, re.I):
            continue
        blyzhche = list(re.finditer(r'(не\s+)?(?:отрим|вруч|доставл|одерж)\w*', pered, re.I))
        if blyzhche and not blyzhche[-1][1] or re.search(r'^[^,]{0,45}?(?<!не\s)(?:отрим|вруч|доставл|одерж)\w*', pislia, re.I):
            d = data(re.sub(r'\s*(?:року|р·)$', '', m[0], flags=re.I))
            if d:
                out.append((m.start(), d))
    return out


def rozbir(tekst, data_ukhvaly):
    """dict(stan, otrymano, strok, ostannii, dniv, prymitka, prychyna, frahment) або None, якщо це не ухвала про повернення.
    Дати шукає перед висновком «недоліки не усунуто»; якщо їх там немає — у ширшому вікні (між переказом фактів і висновком
    буває довга практика), насамкінець — у всій мотивувальній частині, де строк «надано» чи «встановлено»."""
    t = chysty(tekst)
    mot, rez = rozdily(t)
    if not rez or not tse_povernennia(rez):
        return None
    o = dict(stan='не розпізнано', otrymano=None, strok=None, ostannii=None, dniv=None, prymitka='', prychyna='', frahment='')
    fakty = [m for m in NEDOLIKY.finditer(mot) if not NORMA.search(mot[max(0, m.start() - 60):m.end() + 40])]
    if ZAIAVA.search(mot) and not fakty:
        return dict(o, stan='за заявою позивача')
    if not fakty:
        return dict(o, stan='інша підстава', prychyna='немає слів про неусунення недоліків')
    kin = fakty[0].end()
    pershyi = None
    for shyryna in (1600, 5000, kin):
        r = _vikno(mot[max(0, kin - shyryna):kin], data_ukhvaly, dict(o), suvoro=shyryna == kin)
        if r['stan'] != 'не розпізнано':
            return r
        pershyi = pershyi or r
    return pershyi


def _vikno(vikno, data_ukhvaly, o, suvoro):
    o['frahment'] = vikno[-420:].replace('·', '.')
    nadano = []
    for m in STROK.finditer(vikno):
        pered, pislia = vikno[max(0, m.start() - 220):m.start()], vikno[m.end():m.end() + 160]
        if re.search(r'не\s+може\s+перевищувати|не\s+(?:пізніше|перевищу\w+)[^.]{0,20}$', pered[-45:], re.I):
            continue                                        # переказ норми («не може перевищувати десяти днів»)
        if not re.search(r'недолік|без\s+руху|продовж|копії\s+ухвали', pered + m[0] + pislia, re.I):
            continue
        if re.search(r'^[^.;]{0,90}?(?:з\s+(?:дня|дати|моменту|часу)|від\s+дня|(?:для|на)\s+усунення|після)', pislia, re.I) or re.search(r'(?:надан|нада[вл]|встановлен|встанови|продовж)\w*[^.;]{0,90}$', pered, re.I):
            if not suvoro or re.search(r'(?:надан|нада[вл]|встановлен|встанови|продовж)\w*[^.;]{0,90}$', pered, re.I):
                nadano.append(m)
    prym, rob, kin_stroku = [], False, 0
    if nadano:                                              # останній за текстом: після «продовжено» діє новий строк
        s = nadano[-1]
        n = s['n'].lower()
        o['strok'] = int(n) if n.isdigit() else CHYSLA[n]
        rob = bool(s['rob'] and s['rob'].lower().startswith('робоч'))
        kin_stroku = s.end()
        if rob:
            prym.append('строк у робочих днях')
        o['frahment'] = vikno[max(0, s.start() - 160):s.start() + 460].replace('·', '.')
    elif not suvoro and (s := re.search(rf"(?:визначен|встановлен|надан)\w*\s+(?:судом\s+)?(?P<n>\d{{1,2}}|{CH})-?\s?(?:ти\s*)?денн\w+\s+строк", vikno, re.I)):
        n = s['n'].lower()                                  # «у визначений судом десятиденний строк» — перебіг шукати в усьому вікні
        o['strok'] = int(n) if n.isdigit() else CHYSLA[n]
    if PODANO.search(vikno):
        prym.append('в ухвалі згадано звернення позивача про усунення недоліків — перевірити, коли його подано')
    pislia = vikno[kin_stroku:]
    daty = daty_otrymannia(pislia)
    nazvano = [data(m['d']) for m in DO_DATY.finditer(pislia)]
    nazvano = [d for d in nazvano if d and (not daty or d >= daty[0][1])]
    ne = NE_OTRYMANO.search(pislia)
    if ne and (not daty or ne.start() < daty[0][0]):
        return dict(o, stan='не отримано', prymitka='; '.join(prym))
    if daty:
        rizni = sorted({d for _, d in daty})
        if len(rizni) > 1:
            prym.append('кілька дат отримання: ' + ', '.join(f'{x:%d.%m.%Y}' for x in rizni))
        o['otrymano'] = rizni[-1]                           # пізніша — строк закінчується пізніше
        if o['otrymano'] > data_ukhvaly:
            return dict(o, prychyna=f'дата отримання {o["otrymano"]:%d.%m.%Y} пізніша за ухвалу', prymitka='; '.join(prym))
    if re.search(r'\b(?:1[7-9]|2[0-3]):\d\d|пізніше\s+17', pislia):
        prym.append('в ухвалі є година після 17:00 — строк міг початися пізніше')
    ost = ostannii_den(o['otrymano'], o['strok'], rob) if o['strok'] and daty else None
    if nazvano:
        if ost and ost != nazvano[-1]:
            prym.append(f'за розрахунком — {ost:%d.%m.%Y}, а в ухвалі названо {nazvano[-1]:%d.%m.%Y}')
            ost = max(ost, nazvano[-1])
        elif not ost:
            ost = nazvano[-1]
            prym.append('останній день названо в ухвалі')
    if not ost:
        return dict(o, prychyna=' і '.join(x for x, y in (('немає строку', not o['strok']), ('немає дати отримання', not daty)) if y),
                    prymitka='; '.join(prym))
    if (ost.day, ost.month) in SVIATA:
        prym.append('останній день — святковий: чи робочий він, залежить від воєнного стану')
    r = (data_ukhvaly - ost).days
    return dict(o, stan='до закінчення строку' if r < 0 else 'в останній день строку' if r == 0 else 'після строку',
                ostannii=ost, dniv=r, prymitka='; '.join(prym))


KOLONKY = ['Справа', 'ЄДРСР', 'Дата ухвали', 'Стан', 'Отримано', 'Строк, днів', 'Останній день', 'Різниця, днів', 'Примітка', 'Причина', 'Суддя', 'Посилання', 'Фрагмент']


def riadok(q, d, r):
    f = lambda x: x.strftime('%d.%m.%Y') if x else ''
    return [q.get('cause_num', ''), q['doc_id'], f(d), r['stan'], f(r['otrymano']), r['strok'] or '', f(r['ostannii']),
            '' if r['dniv'] is None else r['dniv'], r['prymitka'], r['prychyna'], q.get('judge', ''), q.get('web_url', ''), r['frahment']]


def zapys_xlsx(shliakh, usi, pidsumok):
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = openpyxl.Workbook()
    wb.properties.creator = wb.properties.lastModifiedBy = "В'ячеслав Плескач"
    for nazva, rr in (('Перевірити', [r for r in usi if r[3] in ('до закінчення строку', 'в останній день строку')]), ('Усі повернення', usi)):
        ws = wb.active if nazva == 'Перевірити' else wb.create_sheet()
        ws.title = nazva
        ws.append(KOLONKY)
        for r in rr:
            ws.append(["'" + x if isinstance(x, str) and x.startswith(('=', '+', '@')) else x for x in r])
        for c in ws[1]:
            c.font, c.fill = Font(bold=True), PatternFill('solid', fgColor='E7E6E6')
        for k, w in zip('ABCDEFGHIJKLM', (15, 12, 12, 23, 12, 9, 13, 10, 34, 24, 22, 40, 90)):
            ws.column_dimensions[k].width = w
        for rr_ in ws.iter_rows(min_row=1):
            for c in rr_:
                c.alignment = Alignment(wrap_text=True, vertical='top')
        ws.freeze_panes, ws.auto_filter.ref = 'A2', ws.dimensions
    ws = wb.create_sheet('Підсумок')
    for a in pidsumok:
        ws.append([a])
    ws.column_dimensions['A'].width = 130
    wb.save(shliakh)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--in', dest='vkhid', required=True)
    ap.add_argument('--dir', required=True)
    ap.add_argument('--out', default='povernennia')
    a = ap.parse_args(argv)
    with open(a.vkhid, encoding='utf-8-sig', newline='') as f:
        rr = list(csv.DictReader(f, delimiter='\t'))
    if not rr or not {'doc_id', 'adjudication_date'} <= set(rr[0]):
        sys.exit('--in: потрібна вибірка edrsr_vybirka.py meta з колонками doc_id і adjudication_date')
    usi, bez, bez_daty, bachyly = [], 0, 0, set()
    for q in rr:
        if q['doc_id'] in bachyly or not q['doc_id'].isdigit():
            continue
        bachyly.add(q['doc_id'])
        p = os.path.join(a.dir, q['doc_id'] + '.txt')
        if not os.path.exists(p):
            bez += 1
            continue
        try:
            d = dt.date.fromisoformat((q['adjudication_date'] or '')[:10])
        except ValueError:
            bez_daty += 1
            continue
        with open(p, encoding='utf-8', errors='replace') as f:
            r = rozbir(f.read(), d)
        if r:
            usi.append(riadok(q, d, r))
    usi.sort(key=lambda r: (r[2][6:], r[2][3:5], r[2][:2], r[0]))
    c = collections.Counter(r[3] for r in usi)
    rozp = sum(c[k] for k in ('до закінчення строку', 'в останній день строку', 'після строку'))
    nedol = rozp + c['не отримано'] + c['не розпізнано']
    pid = [f'povernennia_stroky.py {VERSIIA}, {dt.date.today():%d.%m.%Y}; документів у вибірці: {len(bachyly)}, без тексту: {bez}'
           + (f', без дати: {bez_daty}' if bez_daty else ''),
           f'Ухвал про повернення: {len(usi)}; з них через неусунення недоліків — {nedol}, за заявою позивача — {c["за заявою позивача"]}, інша підстава — {c["інша підстава"]}',
           f'Через неусунення недоліків: дати розпізнано — {rozp} (до закінчення строку — {c["до закінчення строку"]}, в останній день — '
           f'{c["в останній день строку"]}, після строку — {c["після строку"]}); копії не отримано — {c["не отримано"]}; не розпізнано — {c["не розпізнано"]}',
           'Це кандидати за датами з тексту ухвал: чи подавав позивач документи, коли їх зареєстровано й о котрій годині постановлено ухвалу — лише за матеріалами справи.']
    if bez or bez_daty:
        pid.append('УВАГА: частину документів не перевірено (немає тексту чи дати) — результат неповний')
    with open(a.out + '.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(KOLONKY)
        w.writerows(usi)
    zapys_xlsx(a.out + '.xlsx', usi, pid)
    print('\n'.join(pid))
    for r in usi:
        if r[3] in ('до закінчення строку', 'в останній день строку'):
            print(f'  {r[2]}  № {r[0]}  ЄДРСР {r[1]}: отримано {r[4]}, строк {r[5]} дн., останній день {r[6]} — {r[3]}' + (f' [{r[8]}]' if r[8] else ''))
    print(f'Файли: {a.out}.xlsx, {a.out}.tsv')
    return 0


if __name__ == '__main__':
    sys.exit(main())
