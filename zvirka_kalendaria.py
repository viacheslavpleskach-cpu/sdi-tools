#!/usr/bin/env python3
"""zvirka_kalendaria.py — що нового у практиці ВС порівняно з таблицею позицій (календар КОАС). Версія 1.1 (25.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 397, 408. Таблиця «Календар норм і практики ВС» застаріває непомітно: чотири питання,
яких у ній бракувало, знайшлися лише після перегляду всіх постанов КАС ВС за 2026 рік. Скрипт переглядає постанови, оприлюднені
від заданої дати, і дає перелік для читання. Таблиці він не змінює.

  python3 -I zvirka_kalendaria.py --tablytsia kalendar.xlsx --vid 2026-12-25 [--do 2027-01-31] [--teka zvirka] [--out zvirka]
  python3 -I zvirka_kalendaria.py --tablytsia kalendar.xlsx --vid 2026-01-01 --in vybirka.tsv --dir texts        # готова вибірка
  python3 -I zvirka_kalendaria.py --tablytsia kalendar.xlsx --dokumenty kartky.docx shablony.docx --vid 2026-12-25   # і документи з посиланнями

  --tablytsia  таблиця у форматі .xlsx (експорт Sheets); номери справ беруться зі стовпців «Справа №» і з тексту всіх клітинок
  --vid, --do  дата ОПРИЛЮДНЕННЯ в ЄДРСР (не ухвалення): постанови, надіслані із запізненням, не губляться
  --dokumenty  документи Word, які посилаються на рішення (картки, шаблони): відступ від справи, названої лише в них, теж видно
  --in, --dir  готова вибірка edrsr_vybirka.py meta і тека текстів; без них скрипт завантажує все сам
Результат: <out>.md (звіт), <out>.tsv (усі знахідки) і той самий звіт у консолі.

Що у звіті:
  1. Постанови судових палат, об'єднаної палати КАС ВС і Великої Палати, рішення КАС ВС у зразкових справах, яких немає в таблиці
     (якщо справу названо деінде в таблиці — «Згадано»). Велика Палата: адміністративні справи; інші — лише якщо в постанові названо
     справу з таблиці. Справи ВС як суду першої інстанції (990/…, 990SCGC/…, 9901/…, 800/…) — лише якщо в них відступлено; решту полічено.
  2. Відступи: справи з таблиці, від висновків у яких відступила палата, об'єднана палата чи Велика Палата.
  3. Доводи про відступ: сторони просять відступити від постанови з таблиці; за справами, з кількістю. Це не зміна практики,
     але багато таких прохань — знак, що питання може дійти до палати.
  4. Справи, передані на розгляд палати, об'єднаної палати чи Великої Палати, у яких постанови ще немає: за згадками в переглянутих текстах.

Чого НЕ показує:
- нові позиції колегій суддів, якщо вони не стосуються справ із таблиці;
- передачі на розгляд палати, про які не згадано в переглянутих постановах (самі ухвали, форма 5, не завантажуються: їх тисячі на місяць);
- зміни норм — для них архів npa-redaktsii;
- чи правильні реквізити рішень у документах — для цього perevirka_posylan.py;
- документи без загального доступу й тексти, які не завантажилися: їх кількість — у звіті.
Склад суду визначено за шапкою тексту. Кожну постанову прочитати повністю, перш ніж змінювати таблицю.
Перевірено 25.12.2026 на 4 733 постановах КАС ВС за 2026 рік: 11 справ, розглянутих палатою чи об'єднаною палатою (у базі lpd на той день — 7);
справа, передана на об'єднану палату й ще не вирішена, — одна (№ 240/401/26).
"""
import argparse, csv, datetime as dt, json, os, re, subprocess, sys, zipfile
import xml.etree.ElementTree as ET

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)
import kliuch_spravy as ks  # noqa: E402

VERSIIA = '1.1'
KAS, VP = '9921', '9951'
NE_AKTY = {'1', '4', '5', '6', '7', '10'}      # вироки, накази, ухвали, окремі ухвали, додаткові рішення, окремі думки; решта кодів, зокрема нові, береться
# справи, які ВС розглядає як суд першої інстанції (ВРП, ВККС, Президент, Верховна Рада): адмінсудам не підсудні
PERSHA = re.compile(r'^(?:П/)?(?:990\d?|800)(?:[SЅ][CС]G[CС])?/', re.I)
ZAPAS_DNIV = 120          # постанову оприлюднюють пізніше, ніж ухвалюють: на стільки днів раніше беремо дату ухвалення
SPRAVA = re.compile(r'(?<![\d/])(?:[НнHh]/)?\d{1,4}(?:\.\d{3}\.\d{4}\.\d{6}|/\d{1,6}/\d{2})(?:-[а-яіїєґa-z]{1,2})?(?![\d/])')
PALATA = re.compile(r"у\s+складі:?\s+(?:суддів\s+|колегії\s+суддів\s+)?.{0,12}?[СсCc]удов\w+\s+палат|у\s+складі\s+палати", re.I)
OP = re.compile(r"у\s+складі:?\s+(?:колегії\s+)?(?:суддів\s+)?об.єднаної\s+палати", re.I)
VIDSTUP = re.compile(r"\bвідступ(?:ити|ає|ила|ив|аючи)\b|\bвідступ\w*\s+від\s+(?:\w+\s+){0,3}виснов", re.I)
# речення суду, а не переказ доводів, історії справи чи чужої постанови
SUD = re.compile(r"[ув]важа\w+\s+за\s+(?:необхідне|потрібне|доцільне)[^.]{0,40}?відступ|(?:судова\s+палата|об.єднана\s+палата|велика\s+палата|верховний\s+суд|колегія\s+суддів)[^.;]{0,260}?відступа(?:є|ючи)"
                 r"|виника\w+\s+необхідність\s+відступ|шляхом\s+(?:офіційного\s+)?відступу|необхідн\w+\s+відступити", re.I)
# прохання відступити: слово «відступ» стоїть ПЕРЕД номером справи, а не «палата у справі № … відступила»
PROKHANNIA = re.compile(r"(?:про(?:сить|хає|сив|сила|сять|ханн\w+)|необхідн\w+|потреб\w+|доцільн\w+|підстав\w*\s+для|пункт\w*\s+2\s+частини\s+четвертої\s+статті\s+328)[^.;]{0,160}?відступ(?:ити|у|лення|ленн\w+)\b(?P<dali>.{0,420})", re.I)
NI = re.compile(r"(?:не\s+вбачає|відсутн\w+|немає|без)\s+(?:\w+\s+){0,3}(?:підстав|необхідн)[^.]{0,60}відступ|не\s+відступа|для\s+відступу\s+немає|скаржни|касатор|позивач\w*\s+(?:вважа|зазнач|наголош|прос)|відповідач\w*\s+(?:вважа|зазнач|наголош|прос)|просить|переда\w+\s+(?:на\s+розгляд|цю\s+справу|справу)", re.I)


# «ухвалою від … справу № … передано на розгляд судової / об'єднаної палати / Великої Палати»
PEREDANO = re.compile(r"(?:справ\w+|№)[^.;]{0,200}?(?:передано|передала|передав|передати|переданої|переданого)\s+(?:на|для)\s+(?:розгляд\w*|вирішення)\s+(?:до\s+)?(?:\w+\s+){0,3}?(?P<kudy>об.єднан\w+\s+палат\w+|судов\w+\s+палат\w+|велик\w+\s+палат\w+|палат\w+)", re.I)
MISIATSI = {m: i for i, m in enumerate('січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня'.split(), 1)}
DATA = re.compile(r'(\d{1,2})\s+(' + '|'.join(MISIATSI) + r')\s+(\d{4})|(\d{2})\.(\d{2})\.(\d{4})', re.I)


def daty(tekst):
    return [f'{m[3]}-{MISIATSI[m[2].lower()]:02d}-{int(m[1]):02d}' if m[1] else f'{m[6]}-{m[5]}-{m[4]}' for m in DATA.finditer(tekst)]


def riadky(tekst):
    return [r for r in (re.sub(r'\s+', ' ', x.replace('\xa0', ' ')).strip() for x in tekst.splitlines()) if r]


def spravy(tekst):
    """Номери справ у тексті (дати й номери постанов КМУ не збігаються з шаблоном), без повторів, у порядку появи."""
    return list(dict.fromkeys(m[0] for m in SPRAVA.finditer(tekst)))


def z_tablytsi(shliakh):
    """(основні, згадані): ключі справ зі стовпців «Справа №» і з решти клітинок → де саме («аркуш, рядок N»)."""
    import openpyxl
    osnovni, zhadani = {}, {}
    wb = openpyxl.load_workbook(shliakh, read_only=True, data_only=True)
    for ws in wb.worksheets:
        stovpets = None
        for n, r in enumerate(ws.iter_rows(values_only=True), 1):
            if stovpets is None:
                stovpets = next((i for i, v in enumerate(r) if isinstance(v, str) and v.strip().lower() in ('справа №', '№ справи')), None)
                if stovpets is not None:
                    continue
            for i, v in enumerate(r):
                if isinstance(v, str):
                    for s in spravy(v):
                        kudy = osnovni if i == stovpets and not ws.title.lower().startswith('не цитувати') else zhadani
                        kudy.setdefault(ks.kliuch(s), f'{ws.title}, рядок {n}')
    return osnovni, zhadani


def z_dokumenta(shliakh):
    """Справи, названі в документі Word (зокрема в таблицях): ключ справи → «документ», розділ першої згадки."""
    W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    with zipfile.ZipFile(shliakh) as z:
        dokument = ET.fromstring(z.read('word/document.xml'))
        nazvy = {}
        if 'word/styles.xml' in z.namelist():
            for st in ET.fromstring(z.read('word/styles.xml')).iter(W + 'style'):
                im = st.find(W + 'name')
                nazvy[st.get(W + 'styleId')] = im.get(W + 'val', '') if im is not None else ''
    nazva, rozdily, spr = os.path.splitext(os.path.basename(shliakh))[0], {}, {}
    for p in dokument.iter(W + 'p'):
        t = re.sub(r'\s+', ' ', ''.join(x.text or '' for x in p.iter(W + 't'))).strip()
        styl = p.find(f'{W}pPr/{W}pStyle')
        riven = styl is not None and t and re.match(r'(?:heading|заголовок)\s*(\d)', nazvy.get(styl.get(W + 'val'), ''), re.I)
        if riven:                                     # вищий заголовок закриває нижчі: «Картка 2 / Доводи відповідача»
            rozdily = {**{k: v for k, v in rozdily.items() if k < int(riven[1])}, int(riven[1]): t[:80]}
        for s in spravy(t):
            spr.setdefault(ks.kliuch(s), f'«{nazva}»' + (f", розділ «{' / '.join(rozdily[k] for k in sorted(rozdily)[-2:])}»" if rozdily else ''))
    return spr


def sklad(tekst, kod_sudu, forma='2'):
    if str(kod_sudu) == VP:
        return 'Велика Палата'
    if str(forma) != '2':                             # 3 — рішення; 13 — рішення у зразковій справі (код без назви, вперше 11.02.2026)
        return 'зразкова справа' if re.search(r'зразков\w+\s+справ', tekst, re.I) else 'перша інстанція'
    shapka = re.sub(r'\s+', ' ', tekst)[:1500]
    if OP.search(shapka):
        return "об'єднана палата"
    return 'палата' if PALATA.search(shapka) else 'колегія'


def vidstupy(rr, svoia):
    """([(справи, речення)] — суд відступає; те саме — лише доводи). Беруться абзаци, де названо справи, крім власної справи."""
    sud, dovody = [], []
    for i, r in enumerate(rr):
        if not VIDSTUP.search(r):
            continue
        nomery = [s for s in spravy(r) if ks.kliuch(s) != ks.kliuch(svoia)]
        tse_sud = bool(SUD.search(r)) and not NI.search(r)
        if tse_sud:                                   # перелік постанов часто йде окремими абзацами «- від … у справі № …»
            for d in rr[i + 1:i + 16]:
                if not re.match(r'^(?:[-–—•]|\d+\))', d):
                    break
                nomery += [s for s in spravy(d) if ks.kliuch(s) != ks.kliuch(svoia)]
        else:
            m = PROKHANNIA.search(r)
            nomery = [s for s in spravy(m['dali']) if ks.kliuch(s) != ks.kliuch(svoia)] if m else []
        if nomery:
            (sud if tse_sud else dovody).append((list(dict.fromkeys(nomery)), r))
    return sud, dovody


def peredachi(rr, svoia):
    """{справа: (дата передачі або '', куди, абзац)} — чужі справи, про передачу яких на розгляд палати сказано в тексті."""
    out = {}
    for r in rr:
        for m in PEREDANO.finditer(r):
            pochatok = max(r.rfind('. ', 0, m.start()) + 1, 0)
            rechennia = r[pochatok:m.end()]
            nom = [s for s in spravy(rechennia) if ks.kliuch(s) != ks.kliuch(svoia)]
            if nom:
                d = [x for x in daty(rechennia) if x > '2017']
                out.setdefault(nom[-1], (d[-1] if d else '', re.sub(r'\s+', ' ', m['kudy']).lower(), r[:600]))
    return out


def vysnovok(rr):
    """Абзац, з якого видно, про що постанова: сформульований висновок, інакше останній «Отже / Таким чином» перед резолютивною частиною."""
    pol = rr[len(rr) // 2:]
    for zrazok in (r'(?:формулю\w+|сформулюва\w+|сформува\w+)[^.]{0,80}(?:правов\w+\s+)?виснов', r'[ув]важає\s+за\s+необхідне\s+(?:відступ|сформ)', r'^(?:\d+[\d.]*\s+)?(?:Отже|Таким чином|З огляду на)'):
        h = [i for i, r in enumerate(pol) if re.search(zrazok, r, re.I)]
        if h:
            i = h[-1]
            return (pol[i] + (' ' + pol[i + 1] if pol[i].endswith(':') and i + 1 < len(pol) else ''))[:700]
    return ''


def analiz(dokumenty, chytaty, osnovni, zhadani, u_dokumentakh=None):
    """dokumenty — рядки meta; chytaty(doc_id) → текст або None. Повертає (нові, відступи, доводи, лічильники, передані).

    Відступи й доводи — щодо справ таблиці й документів; «немає в таблиці» — лише щодо таблиці."""
    u_dok = u_dokumentakh or {}
    usi = {k: '; '.join(x[k] for x in (osnovni, u_dok) if k in x) for k in {**osnovni, **u_dok}}
    hrupy, bez = {}, []
    for d in dokumenty:
        t = chytaty(d['doc_id'])
        if not t:
            bez.append(d['doc_id'])
            continue
        k = (ks.kliuch(d['cause_num']), d['adjudication_date'][:10], str(d['court_code']), str(d.get('judgment_code') or 2))
        if k not in hrupy or len(t) > len(hrupy[k][1]):         # скорочена й повна публікації одного акта — лишається повна
            hrupy[k] = (d, t)
    novi, vidst, dovody, pered = [], [], [], {}
    lich = dict(dokumentiv=len(dokumenty), aktiv=len(hrupy), bez_tekstu=len(bez), palat=0, vp=0, zrazkovykh=0, persha=0, ukhval=0)
    for (k, data, sud, forma), (d, t) in sorted(hrupy.items(), key=lambda z: z[0][1], reverse=True):
        rr = riadky(t)
        for s, (kol, kudy, abz) in peredachi(rr, d['cause_num']).items():
            pered.setdefault(ks.kliuch(s), dict(sprava=s, koly=kol, kudy=kudy, tekst=abz, dzherelo=d['cause_num'], posylannia=d.get('web_url') or ''))
        if re.match(r'\W*(?:\w\s)?У\s?Х\s?В\s?А\s?Л\s?А\b', t[:300]):        # відмова у відкритті зразкового провадження має власний код форми (15)
            lich['ukhval'] += 1
            continue
        skl = sklad(t, sud, forma)
        s_sud, s_dov = vidstupy(rr, d['cause_num'])
        spilne = dict(data=data, sprava=d['cause_num'], doc_id=d['doc_id'], sklad=skl, katehoriia=d.get('category_name') or d.get('justice_kind_name', ''),
                      posylannia=d.get('web_url') or f"https://reyestr.court.gov.ua/Review/{d['doc_id']}")
        lich['palat'] += skl in ('палата', "об'єднана палата")
        lich['vp'] += skl == 'Велика Палата'
        lich['zrazkovykh'] += skl == 'зразкова справа' and not PERSHA.match(d['cause_num'])
        if skl not in ('колегія', 'перша інстанція'):
            for nomery, r in s_sud:
                for s in nomery:
                    if ks.kliuch(s) in usi:
                        vidst.append(dict(spilne, vid='відступ', vid_spravy=s, de=usi[ks.kliuch(s)], tekst=r[:600]))
            nash = str(d.get('justice_kind')) == '4' or any(ks.kliuch(s) in usi for s in spravy(t) if ks.kliuch(s) != k)
            if PERSHA.match(d['cause_num']) and (skl == 'зразкова справа' or not s_sud):
                lich['persha'] += k not in osnovni
            elif k not in osnovni and nash:
                novi.append(dict(spilne, vid='нова', vid_spravy='; '.join(dict.fromkeys(s for n, _ in s_sud for s in n)), de='; '.join(x[k] for x in (zhadani, u_dok) if k in x), tekst=vysnovok(rr)))
        else:
            for nomery, r in s_dov + s_sud:
                for s in nomery:
                    if ks.kliuch(s) in usi:
                        dovody.append(dict(spilne, vid='довід', vid_spravy=s, de=usi[ks.kliuch(s)], tekst=r[:300]))
    odyn = lambda rr: list({(r['sprava'], r['data'], ks.kliuch(r['vid_spravy'])): r for r in reversed(rr)}.values())[::-1]
    return novi, odyn(vidst), odyn(dovody), lich, pered


def zvit(novi, vidst, dovody, lich, vid, do, uvahy, tablytsia, osnovnykh, pered=(), dokumenty=()):
    o = [f"# Звірка таблиці позицій з новою практикою ВС: оприлюднено {vid} – {do}", '',
         f"zvirka_kalendaria.py {VERSIIA}, {dt.date.today():%d.%m.%Y}. Таблиця: {os.path.basename(tablytsia)}, справ у стовпцях «Справа №»: {osnovnykh}. "
         + (f"Документи: {'; '.join(dokumenty)}. " if dokumenty else '') +
         f"Постанов у вибірці: {lich['dokumentiv']}, актів без повторних публікацій: {lich['aktiv']}, з них палат: {lich['palat']}, Великої Палати: {lich['vp']}, рішень у зразкових справах: {lich['zrazkovykh']}. Без тексту: {lich['bez_tekstu']}.", '',
         f"## 1. Постанови палат і Великої Палати, рішення у зразкових справах, яких немає в таблиці: {len(novi)}", '']
    for r in novi:
        o += [f"- **№ {r['sprava']}** від {r['data']}, {r['sklad']}; {r['katehoriia']}. {r['posylannia']}" + (f" Згадано: {r['de']}." if r['de'] else ''),
              *([f"  Відступлено від: {r['vid_spravy']}."] if r['vid_spravy'] else []), *([f"  «{r['tekst']}»"] if r['tekst'] else [])]
    o += ['', f"## 2. Відступи від постанов із таблиці{' і документів' if dokumenty else ''}: {len(vidst)}", '']
    o += [f"- **№ {r['vid_spravy']}** ({r['de']}) — № {r['sprava']} від {r['data']}, {r['sklad']}. {r['posylannia']}\n  «{r['tekst']}»" for r in vidst]
    o += ['', f"## 3. Сторони просили відступити (практики це не змінює): {len(dovody)}", '']
    za_spravoiu = {}
    for r in dovody:
        za_spravoiu.setdefault((r['de'], r['vid_spravy']), []).append(r)
    for (de, s), rr in sorted(za_spravoiu.items(), key=lambda z: -len(z[1])):
        o.append(f"- № {s} ({de}): {len(rr)}; найновіша — № {rr[0]['sprava']} від {rr[0]['data']}, {rr[0]['posylannia']}")
    o += ['', f"## 4. На розгляді палати чи Великої Палати (за згадками в постановах, рішення ще немає): {len(pered)}", '']
    o += [f"- **№ {r['sprava']}** — {r['kudy']}" + (f", передано {r['koly']}" if r['koly'] else '') + (f" ({r['de']})" if r.get('de') else '') + f"; згадано у справі № {r['dzherelo']}, {r['posylannia']}\n  «{r['tekst']}»" for r in pered]
    o += ['', '## Межі перевірки', '', '- Нові позиції колегій суддів не показано; самі ухвали про передачу на розгляд палати не переглянуто, розділ 4 — лише за згадками.',
          *([f"- Не показано {lich['persha']} актів у справах, які ВС розглядає як суд першої інстанції (ВРП, ВККС, Президент, Верховна Рада) і в яких немає відступу."] if lich['persha'] else []), *[f'- {u}' for u in uvahy]]
    return '\n'.join(o) + '\n'


def zapusk(argy):
    r = subprocess.run([sys.executable, '-I', os.path.join(TUT, 'edrsr_vybirka.py'), *argy], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"edrsr_vybirka.py {argy[0]}: код {r.returncode}. Результату немає — це не означає, що нової практики немає.\n{(r.stderr or r.stdout)[-1500:]}")


def chytaty_tsv(shliakh):
    csv.field_size_limit(10 ** 8)
    with open(shliakh, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def zavantazhyty(vid, do, teka):
    """Постанови КАС ВС і Великої Палати, оприлюднені з vid по do: (рядки, тека текстів, застереження, остання повна дата)."""
    os.makedirs(teka, exist_ok=True)
    usi, uvahy, nepovnyi = [], [], None
    for kod, dod in ((KAS, ['--kind', '4']), (VP, [])):
        out = os.path.join(teka, f'meta_{kod}.tsv')
        zapusk(['meta', '--court', kod, *dod, '--years', f'{(vid - dt.timedelta(ZAPAS_DNIV)).year}-{do.year}',
                '--from', (vid - dt.timedelta(ZAPAS_DNIV)).isoformat(), '--to', do.isoformat(), '--out', out])
        usi += [r for r in chytaty_tsv(out) if str(r['judgment_code']) not in NE_AKTY and vid.isoformat() <= (r.get('date_publ') or r['receipt_date'])[:10] <= do.isoformat()]
        if os.path.exists(out + '.pidsumok.json'):
            with open(out + '.pidsumok.json', encoding='utf-8') as f:
                p = json.load(f)
            uvahy += [u for u in p.get('poperedzhennia') or [] if u not in uvahy]
            if p.get('vylucheno_status0'):
                uvahy.append(f"{'КАС ВС' if kod == KAS else 'Велика Палата'}: документів без загального доступу (разом з ухвалами) — {p['vylucheno_status0']}, їх не переглянуто")
            dni = [x for x in p.get('ostannii_den_nepovnyi') or [] if x]
            nepovnyi = min([nepovnyi] * bool(nepovnyi) + dni) if dni else nepovnyi
    vyb, texts = os.path.join(teka, 'vybirka.tsv'), os.path.join(teka, 'texts')
    if usi:
        with open(vyb, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(usi[0]), delimiter='\t', extrasaction='ignore')
            w.writeheader()
            w.writerows(usi)
        zapusk(['texts', '--in', vyb, '--dir', texts])
    return usi, texts, uvahy, nepovnyi


def nevyrisheni(pered, osnovni, zhadani, teka):
    """Передані справи, у яких КАС ВС чи Велика Палата ще не ухвалили постанови після дати передачі."""
    if not pered:
        return []
    out = os.path.join(teka, 'peredani.tsv')
    zapusk(['meta', '--case', ','.join(r['sprava'] for r in pered.values()), '--court', f'{KAS},{VP}', '--out', out])
    ostanni = {}
    for r in chytaty_tsv(out) if os.path.exists(out) else []:
        if str(r['judgment_code']) not in NE_AKTY:
            k = ks.kliuch(r['cause_num'])
            ostanni[k] = max(ostanni.get(k, ''), r['adjudication_date'][:10])
    rr = [dict(r, de=osnovni.get(k) or zhadani.get(k, '')) for k, r in pered.items() if not (ostanni.get(k) and ostanni[k] >= (r['koly'] or ''))]
    return sorted(rr, key=lambda r: r['koly'], reverse=True)


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--tablytsia', required=True)
    a.add_argument('--dokumenty', nargs='+', default=[])
    a.add_argument('--vid', required=True, type=dt.date.fromisoformat)
    a.add_argument('--do', type=dt.date.fromisoformat, default=dt.date.today())
    a.add_argument('--teka', default='zvirka_dani')
    a.add_argument('--out', default='zvirka')
    a.add_argument('--in', dest='vkhid')
    a.add_argument('--dir', dest='teksty')
    a.add_argument('--version', action='version', version=VERSIIA)
    x = a.parse_args(argv)
    if x.do < x.vid:
        a.error('--do раніше за --vid')
    if bool(x.vkhid) != bool(x.teksty):
        a.error('--in і --dir задаються разом')
    osnovni, zhadani = z_tablytsi(x.tablytsia)
    if not osnovni:
        sys.exit('У таблиці немає стовпця «Справа №» з номерами справ: звіряти немає з чим.')
    u_dok = {}
    for d in x.dokumenty:
        spr = z_dokumenta(d)
        if not spr:
            sys.exit(f'У документі «{os.path.basename(d)}» немає жодного номера справи: перевірити, чи це той файл.')
        for k, de in spr.items():
            u_dok[k] = '; '.join(filter(None, (u_dok.get(k), de)))
    if x.vkhid:
        dok, texts, uvahy, nepovnyi = chytaty_tsv(x.vkhid), x.teksty, ['вибірку надано файлом: її повноту скрипт не перевіряв, період --vid / --do до неї не застосовано'], None
    else:
        dok, texts, uvahy, nepovnyi = zavantazhyty(x.vid, x.do, x.teka)

    def chytaty(i):
        p = os.path.join(texts, f'{i}.txt')
        if not re.fullmatch(r'\d+', str(i)) or not os.path.exists(p):
            return None
        with open(p, encoding='utf-8', errors='replace') as f:
            return f.read()

    novi, vidst, dovody, lich, pered = analiz(dok, chytaty, osnovni, zhadani, u_dok)
    na_rozghliadi = []
    if x.vkhid:
        if pered:
            uvahy.append(f'справ, переданих на розгляд палати, у текстах: {len(pered)}; чи їх уже вирішено, у режимі --in не перевірено: ' + ', '.join(r['sprava'] for r in pered.values()))
    else:
        na_rozghliadi = nevyrisheni(pered, osnovni, {**u_dok, **zhadani}, x.teka)
        # межі включні: останній неповний день переглянути ще раз, а якщо повні всі — почати з наступного
        nast = min(x.do, dt.date.fromisoformat(nepovnyi)) if nepovnyi else x.do
        uvahy.append(f'наступний запуск — з --vid {nast.isoformat()}' + (' (за цей день дані ще неповні, можливі повтори)' if nepovnyi else ' (можливі повтори за цей день)'))
        if not dok:
            uvahy.insert(0, 'ЖОДНОЇ постанови за період: перевірити дати й доступність даних, а не вважати, що змін немає')
    z = zvit(novi, vidst, dovody, lich, x.vid, x.do, uvahy, x.tablytsia, len(osnovni), na_rozghliadi, [os.path.basename(d) for d in x.dokumenty])
    with open(x.out + '.md', 'w', encoding='utf-8') as f:
        f.write(z)
    polia = ['vid', 'data', 'sprava', 'sklad', 'katehoriia', 'vid_spravy', 'de', 'posylannia', 'tekst', 'doc_id']
    with open(x.out + '.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=polia, delimiter='\t', extrasaction='ignore')
        w.writeheader()
        w.writerows(novi + vidst + dovody + [dict(vid='на розгляді', data=r['koly'], sprava=r['sprava'], sklad=r['kudy'], de=r['de'], vid_spravy=r['dzherelo'], posylannia=r['posylannia'], tekst=r['tekst']) for r in na_rozghliadi])
    print(z)


if __name__ == '__main__':
    main()
