#!/usr/bin/env python3
"""oskarzhennia_sprav.py — апеляційне й касаційне оскарження за переліком справ: таблиця по справах, касаційні скарги, підрахунок.
Версія 1.0 (28.12.2026; реєстр пропозицій СДІ, № 563).

Автор: В'ячеслав Плескач. Досі такий підрахунок для рішень одного судді (113 справ) складали в чаті вручну з трьох джерел.
Скрипт бере:
  1) ЄДРСР (edrsr_vybirka.py meta --include-removed, texts) — ухвали й постанови апеляційного суду та Верховного Суду;
  2) протоколи розподілу (protokoly_poshuk.py) — номер апеляційного провадження, дата першого розподілу, хто подав скаргу;
  3) стан розгляду (potochni_dani.py stan; Верховний Суд — уся історія) — касаційні скарги, зокрема ті, щодо яких судових
     рішень ще немає.

  python3 -I oskarzhennia_sprav.py --case-file spravy.txt --out oskarzhennia [--zaholovok "рішень судді Прізвище І.Б."]
  python3 -I oskarzhennia_sprav.py --case "757/1/24, 757/2/24" --out oskarzhennia
  … --teka <тека>     робоча тека (типово <out>_dani); --lyshe-analiz — не збирати знову, узяти файли з цієї теки
  … --roky 2023-2026  роки НАДХОДЖЕННЯ до реєстру (типово — від найдавнішої справи до поточного)
  … --bez-protokoliv, --bez-stanu — без джерела 2 чи 3 (що не перевірено — у підсумку)

Результат: <out>.xlsx (аркуші «Оскарження», «Підрахунок» з формулами, «Касаційні скарги», «Межі перевірки») і <out>.json.
Протоколи — з приватного protokoly-indeks: у чаті спершу add_repo для читання.

Межі, які треба пам'ятати:
- рахуються апеляційні ПРОВАДЖЕННЯ: в одному провадженні може бути кілька скарг, скрипт їх не розділяє. Документи адміністративних
  і господарських апеляційних судів номера провадження здебільшого не мають: кілька переглядів у такій справі потрапляють в один
  рядок (останній) або розподіляються за датою протоколу; про це сказано в «Перевірити» — у цих справах кількість скарг і
  результат звірити вручну;
- результат визначено за резолютивною частиною правилами; чого правила не розпізнали — «не встановлено», колонка «Перевірити»;
- підстав скасування скрипт не називає — їх читають у тексті постанови;
- «скасовано частково» — рішення скасовано «в частині …»: якщо решту не оскаржували, вона не переглядалася;
- особа, яка подала скаргу: за роллю в протоколі або «ймовірно» — учасник, якого не було в протоколі першої інстанції;
- документ, якого суд ще не надіслав до реєстру, не видно; перегляд під іншим номером справи — окремий запит.
Код виходу: 0 — складено; 1 — немає справ або вибірки ЄДРСР; 3 — складено, але якесь джерело не отримано.
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import subprocess
import sys

VERSIIA = '1.0'
TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)
import kliuch_spravy as ks  # noqa: E402

csv.field_size_limit(10 ** 9)
MIS = 'січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня'.split()
NEV = 'не встановлено'
DODATKOVE = re.compile(r'\d+-зв?/')
KINTSEVI = ('повернуто', 'відмовлено у відкритті', 'провадження закрито')


# ---------- розбір текстів (без мережі) ----------
def _norm(t):
    return re.sub(r'\s+', ' ', t.replace('`', "'").replace('’', "'")).strip()


def _rozriadka(*slova):
    return '(?:' + '|'.join(r'\s?'.join(s) for s in slova) + ')'


KLIUCH = re.compile(r'(?im)(?:^|[\s,;])' + _rozriadka('постановив', 'постановила', 'постановили', 'ухвалив', 'ухвалила', 'ухвалили',
                                                      'вирішив', 'вирішила') + r'\s*:')


def rezoliutyvna(t):
    """Резолютивна частина: після останнього «постановив / ухвалив / вирішив:»; без нього — після «Керуючись …,»; інакше ''."""
    t = t.replace('\xa0', ' ')
    ms = list(KLIUCH.finditer(t))
    if ms:
        return _norm(t[ms[-1].end():])
    ms = list(re.finditer(r'(?im)^\s*' + _rozriadka('постановив', 'постановила', 'ухвалив', 'ухвалила') + r'\s*$', t))
    if ms:
        return _norm(t[ms[-1].end():])
    ms = list(re.finditer(r'Керуючись[^:]{0,400}?(?:України|ЦПК|КАС|ГПК|КПК)[^,]{0,60},', t))
    return _norm(t[ms[-1].end():]) if ms else ''


def _osnova(z):
    """Без кінцівки про набрання сили, строки й підписи."""
    return re.split(r'(?:Постанова|Ухвала|Рішення)(?: суду)?(?: апеляційної| касаційної)?(?: інстанції)?[^.]{0,40}(?:набирає|є остаточн|може бути|'
                    r'оскарженню|не підлягає|підлягає)|На постанову може|Повн(?:а|ий) (?:постанова|текст)|Суддя-доповідач', z)[0]


SK = r'(?:апеляційн|касаційн)(?:у|і)\s*скарг(?:у|и)'       # знахідний відмінок: «апеляційну скаргу … залишити», а не «розгляд скарги»


def skarha_rezultat(z):
    """Що суд зробив зі скаргою: задоволено / задоволено частково / без задоволення / повернуто / без руху / …; '' — не про скаргу
    (відвід, додаткове рішення, рух справи)."""
    z = _osnova(z)
    for naz, vyr in (
            ('відмовлено у відкритті', r'відмовити\s+[ву]\s+відкритті\s+(?:апеляційного|касаційного)'),
            ('провадження закрито', r'(?:апеляційне|касаційне)\s+провадження.{0,500}?\bзакрити|закрити\s+(?:апеляційне|касаційне)\s+провадження'),
            ('залишено без руху', SK + r'.{0,900}?залишити\s+без\s+руху'),
            ('задоволено частково', SK + r'.{0,900}?(?:задовольнити\s+частково|частково\s+задовольнити)'),
            ('без задоволення', SK + r'.{0,900}?(?:залишити\s+без\s+задоволення|\bвідхилити)|[ву]\s+задоволенні\s+(?:апеляційн|касаційн)\w*\s+скарг\w*.{0,900}?відмовити')):
        if re.search(vyr, z, re.I):
            return naz
    if re.search(SK + r'.{0,900}?\bзадовольнити', z, re.I):
        return 'задоволено'
    if re.search(SK + r'.{0,900}?\bповернути', z, re.I) and not re.search(r'\bвідкрити\b', z, re.I):
        return 'повернуто частково' if re.search(r'\b[ву]\s+частині', z) else 'повернуто'
    return ''


NASLIDKY = (('на новий розгляд', r'на\s+новий\s+розгляд|для\s+продовження\s+розгляду|(?:справ|матеріал)\w*.{0,200}?\b(?:направити|передати)|'
                                 r'\b(?:направити|передати)\s+(?:справу|матеріали)'),
            ('провадження у справі закрито', r'провадження\s+(?:у|в|по)\s+справі.{0,500}?\bзакрити|\bзакрити\s+провадження'),
            ('залишено без розгляду', r'без\s+розгляду'),
            ('відмовлено', r'відмов(?:ити|лено|а\b|у\b)'),
            ('задоволено частково', r'(?:позов|заяв|вимог|скарг)\w*.{0,600}?(?:задовольнити\s+частково|частково\s+задовольнити)|про\s+часткове\s+задоволення'),
            ('задоволено', r'(?:позов|заяв|вимог|скарг)\w*.{0,600}?\bзадовольнити(?!\s+частково)|про\s+задоволення'))


def rishennia_dolia(z):
    """(доля, наслідок) оскарженого акта за резолютивною частиною постанови."""
    z = _osnova(z)
    akt = r'\b(?:рішення|рішенням|ухвалу|постанову|вирок)\b'
    m = re.search(akt + r'(?P<s>(?:(?!без\s+змін).){0,1500}?)\b(?P<d>скасувати|змінити|скасовано)\b', z, re.I)
    b = re.search(akt + r'.{0,1500}?(?:залишити\s+|[-–—,]\s*)без\s+змін', z, re.I)
    if not m or (b and b.start() < m.start()):
        return ('без змін', '') if b else (NEV, NEV)
    chast = bool(re.search(r'\b[ву]\s+(?:\w+\s+)?частині', m['s'], re.I) or re.match(r'\s*частково', z[m.end():]))
    pislia = z[m.end():]
    if m['d'].lower() == 'змінити' and not re.search('скасувати', pislia, re.I):
        return 'змінено', ''
    dolia = 'скасовано частково' if chast else 'скасовано повністю'
    zb = [(x.end(), naz) for naz, vyr in NASLIDKY for x in [re.search(vyr, pislia, re.I)] if x]
    if zb:                                                   # перший за текстом: далі — судові витрати, решта вимог
        return dolia, min(zb)[1]
    if re.search(r'\bнов\w+\s+(?:судове\s+)?(?:рішення|постанову|ухвалу)', pislia, re.I):
        return dolia, 'ухвалено нове рішення'
    return dolia, 'скасовано без іншого рішення' if len(pislia.strip(' .')) < 60 else NEV


def obiekt(z):
    """Дата оскарженого акта з резолютивної частини постанови (перша після «рішення / ухвалу / постанову / вирок») або ''."""
    m = re.search(r'\b(?:рішення|ухвал[уи]|постанову|вирок)\b.{0,250}?(?:(\d\d)\.(\d\d)\.(\d{4})|(\d{1,2})\s+(' + '|'.join(MIS) + r')\s+(\d{4}))', z, re.I)
    if not m:
        return ''
    return f'{m[1]}.{m[2]}.{m[3]}' if m[1] else f'{int(m[4]):02d}.{MIS.index(m[5].lower()) + 1:02d}.{m[6]}'


def vidkryto(z):
    return bool(re.search(r'(?<!ово )\bвідкрити\s+(?:апеляційне|касаційне)\s+провадження', z, re.I))


def pryznacheno(z):
    """'ДД.ММ.РРРР' — дата, на яку призначено розгляд, або ''."""
    if not re.search(r'\bпризначити', z, re.I):
        return ''
    m = re.search(r'\bпризначити.{0,500}?(\d{1,2})\s+(' + '|'.join(MIS) + r')\s+(20\d\d)', z, re.I)
    return f'{int(m[1]):02d}.{MIS.index(m[2].lower()) + 1:02d}.{m[3]}' if m else ''


def nomer_provadzhennia(t):
    """Номер провадження з шапки документа: «22-ц/822/778/26», «61-12082ск26» → «61-12082»."""
    m = re.search(r'провадження\s*№\s*([\d\w.-]+/\d+/\d+/\d+|\d+-\d+\s*\w{0,4}\s*\d{0,2})', _norm(t)[:2500], re.I)
    return prov_kliuch(m[1]) if m else ''


def prov_kliuch(s):
    s = re.sub(r'\s+', '', s or '').lower()
    m = re.match(r'(\d+-\d+)(?:[а-яіїє]{1,4}\d\d)?$', s)
    return m[1] if m and '/' not in s else s


def instantsiia(court_name):
    n = (court_name or '').lower()
    if 'апеляційн' in n:
        return 'ап'
    return 'кас' if n.startswith(('касаційн', 'велика палата', 'верховний суд', 'об')) and ('касаційн' in n or 'верховн' in n or 'велика' in n) else '1'


# ---------- протоколи ----------
def uchasnyky(s):
    """[(ім'я, роль)] з поля «ПІБ (роль), ПІБ (роль)»."""
    return [(a.strip(' ,'), b.strip().lower()) for a, b in re.findall(r'([^()]+)\(([^()]*)\)', s or '')]


def skarzhnyk(proto_ap, proto_1):
    """Хто подав скаргу: за роллю «скаржник / апелянт», інакше — «ймовірно» новий учасник; '' — не видно."""
    u = uchasnyky(proto_ap)
    za = [a for a, r in u if re.match(r'(скаржник|апелянт|особа, яка подала)', r)]
    if za:
        return ', '.join(dict.fromkeys(za))
    if not proto_1:
        return ''
    f = lambda a: re.sub(r'\W+', '', a.lower())
    pr = lambda a: f(a.split()[0])
    pershi = uchasnyky(proto_1)
    buly, prizv = {f(a) for a, _ in pershi}, {pr(a) for a, _ in pershi if a.split()}
    liudyna = lambda a: len(a.split()) == 3 and bool(re.search(r'(?:вич|вна|ьна|ична)$', a.strip(), re.I))   # інше написання того самого ПІБ
    novi = [a for a, r in u if f(a) not in buly and not re.search('представник|третя|інша особа|орган', r)
            and not (liudyna(a) and pr(a) in prizv)]
    return 'ймовірно: ' + ', '.join(dict.fromkeys(novi)) if novi else ''


def iso(s):
    s = (s or '').strip()[:10]
    m = re.match(r'(\d\d)\.(\d\d)\.(\d{4})$', s)
    return f'{m[3]}-{m[2]}-{m[1]}' if m else s if re.match(r'\d{4}-\d\d-\d\d$', s) else ''


def ua(s):
    s = iso(s)
    return '.'.join(reversed(s.split('-'))) if s else ''


# ---------- аналіз ----------
def analiz(nomery, dok, tekst, proto=None, stan=None):
    """nomery — перелік справ; dok — рядки meta ЄДРСР; tekst(doc_id) → текст або ''; proto, stan — рядки чи None (не перевірено).
    → {'spravy': [...], 'kasatsii': [...]}"""
    k = ks.kliuch
    ra, rk, rp, rs = {}, {}, {}, {}
    for r in dok:
        i = instantsiia(r['court_name'])
        if i != '1':
            (ra if i == 'ап' else rk).setdefault(k(r['cause_num']), []).append(r)
    for p in proto or []:
        rp.setdefault(k(p['case_number']), []).append(p)
    for s in stan or []:
        if instantsiia(s['court_name']) == 'кас' and re.search(r'надійшла касаційна скарга', s.get('type') or '', re.I):
            rs.setdefault(k(s['case_number']), []).append(s)
    spravy, kasatsii = [], []
    for n in nomery:
        kl = k(n)
        pr = {}
        pn = lambda key: pr.setdefault(key, {'dok': [], 'nomer': '', 'reiestr': '', 'skarzhnyk': '', 'vyd': 'немає'})
        pershi = ' , '.join(p.get('uchasnyky') or '' for p in rp.get(kl, []) if instantsiia(p['court_name']) == '1' and p['court_name'])
        for p in sorted((p for p in rp.get(kl, []) if instantsiia(p['court_name']) == 'ап'), key=lambda p: p.get('date_any') or '9'):
            x = pn(prov_kliuch(p['proc_number']))
            x['nomer'] = x['nomer'] or p['proc_number']
            x['reiestr'] = x['reiestr'] or iso(p.get('date_any'))
            x['skarzhnyk'] = x['skarzhnyk'] or skarzhnyk(p.get('uchasnyky'), pershi)
        dk = [(r, tekst(r['doc_id'])) for r in sorted(ra.get(kl, []), key=lambda r: (r['adjudication_date'], int(r['doc_id'])))]
        dk = [(r, t, nomer_provadzhennia(t)) for r, t in dk]
        inshi = [r for r, t, np in dk if DODATKOVE.match(np)]       # самовідвід, додаткове рішення — не окрема скарга
        dk = [x for x in dk if not DODATKOVE.match(x[2])]
        if inshi and not dk and not pr:
            pn('')
        for r, t, np in sorted(dk, key=lambda x: not x[2]):         # спершу документи з номером провадження
            if not np and pr:                                       # без номера: єдине провадження — туди, інакше — останнє,
                np = next(iter(pr))                                 # розподілене до дати документа, з приміткою
                if len(pr) > 1:
                    np = max((q for q in pr if pr[q]['reiestr'] and pr[q]['reiestr'] <= r['adjudication_date'][:10]),
                             key=lambda q: pr[q]['reiestr'], default=np)
                    pr[np].setdefault('bez_nomera', []).append(r)
            x = pn(np)
            x['nomer'] = x['nomer'] or np
            x['dok'].append((r, rezoliutyvna(t)))
        for x in pr.values():
            x['dok'].sort(key=lambda rz: (rz[0]['adjudication_date'], int(rz[0]['doc_id'])))
        pr = _novyi_rik(pr)
        for key, x in sorted(pr.items(), key=lambda kv: kv[1]['reiestr'] or '9'):
            spravy.append(dict(sprava=n, **_apeliatsiia(x)))
        if not pr:
            spravy.append(dict(sprava=n, stan='не подано', nomer='', reiestr='', skarzhnyk='', vidkryto='', data='', skarha='', dolia='',
                               naslidok='', doc_id='', perevir=''))
        kasatsii += _kasatsii(n, rk.get(kl, []), rs.get(kl, []), tekst)
    return {'spravy': spravy, 'kasatsii': kasatsii}


def _novyi_rik(pr):
    """З нового року суд змінює номер провадження («22-ц/822/1056/24» → «22-ц/822/46/25»): це те саме провадження, якщо попереднє
    не завершено, а в наступному немає власної ухвали про відкриття. Об'єднане — з приміткою в «Перевірити»."""
    mm = lambda key: re.match(r'(.+/\d+)/\d+/(\d\d)$', key)
    zaversh = lambda x: any('постанова' in (r['judgment_form'] or '').lower()
                            or skarha_rezultat(z) in KINTSEVI for r, z in x['dok'])
    pr = dict(pr)
    for key in sorted((q for q in pr if mm(q)), key=lambda q: mm(q)[2]):
        m = mm(key)
        nast = [q for q in pr if mm(q) and mm(q)[1] == m[1] and int(mm(q)[2]) == int(m[2]) + 1]
        if len(nast) != 1 or zaversh(pr[key]) or any(vidkryto(z) for _, z in pr[nast[0]]['dok']):
            continue
        a, b = pr.pop(key), pr[nast[0]]
        b['dok'] = sorted(a['dok'] + b['dok'], key=lambda rz: (rz[0]['adjudication_date'], int(rz[0]['doc_id'])))
        b['nomer'] = f"{a['nomer'] or key}, з нового року — {b['nomer'] or nast[0]}"
        b['reiestr'] = min(filter(None, (a['reiestr'], b['reiestr'])), default='')
        b['skarzhnyk'] = a['skarzhnyk'] or b['skarzhnyk']
        b['novyi_rik'] = True
        if a.get('bez_nomera') or b.get('bez_nomera'):
            b['bez_nomera'] = a.get('bez_nomera', []) + b.get('bez_nomera', [])
    return pr


def _apeliatsiia(x):
    o = dict(stan=NEV, nomer=x['nomer'], reiestr=ua(x['reiestr']), skarzhnyk=x['skarzhnyk'], vidkryto='', data='', skarha='', dolia='',
             naslidok='', doc_id='', perevir='')
    ob_popered = ''
    pere, pryzn = ['номер провадження змінено з нового року — одне провадження, а не два'] if x.get('novyi_rik') else [], ''
    if x.get('bez_nomera'):
        pere.append(f"документів без номера провадження, віднесених сюди за датою розподілу, — {len(x['bez_nomera'])} (ЄДРСР "
                    + ', '.join(r['doc_id'] for r in x['bez_nomera'][:5]) + ('…' if len(x['bez_nomera']) > 5 else '') + ')')
    if not x['dok']:
        o['stan'] = 'судових рішень ще немає'
    for r, z in x['dok']:
        d, f = r['adjudication_date'][:10], (r['judgment_form'] or '').lower()
        if r.get('status') == '0' or not z:
            pere.append(f"{ua(d)} — тексту чи резолютивної частини немає (ЄДРСР {r['doc_id']})")
            continue
        if vidkryto(z) and not o['vidkryto']:
            o['vidkryto'] = ua(d)
            o['stan'] = 'відкрито, не розглянуто'
        if 'постанова' in f:
            sk = skarha_rezultat(z)
            if sk in KINTSEVI:
                o.update(stan=sk, data=ua(d), doc_id=r['doc_id'], skarha=sk)
                continue
            dl, ns = rishennia_dolia(z)
            if not sk and dl == NEV:                          # відвід, додаткова постанова, виправлення описки
                pere.append(f"постанова від {ua(d)} не про результат скарги (ЄДРСР {r['doc_id']})")
                continue
            if o['stan'] == 'розглянуто' and o['data'] != ua(d):
                pere.append(f"у провадженні є ще постанова від {o['data']} (ЄДРСР {o['doc_id']})")
            nove, ob = (sk or NEV, dl, ns), obiekt(z)
            if o['stan'] == 'розглянуто' and o['data'] == ua(d) and ob != ob_popered:
                pere.append(f"постанови від {ua(d)} щодо різних актів — від {ob_popered or '?'} і {ob or '?'} (ЄДРСР {o['doc_id']}, {r['doc_id']}): "
                            'скарг може бути кілька')
            if o['stan'] == 'розглянуто' and (o['skarha'], o['dolia'], o['naslidok']) != nove and o['data'] == ua(d):
                pere.append(f"дві постанови від {ua(d)} з різним результатом (ЄДРСР {o['doc_id']}, {r['doc_id']})")
            o.update(stan='розглянуто', data=ua(d), skarha=nove[0], dolia=dl, naslidok=ns, doc_id=r['doc_id'])
            ob_popered = ob
        else:
            sk = skarha_rezultat(z)
            if sk in KINTSEVI and o['stan'] != 'розглянуто':
                o.update(stan=sk, data=ua(d), skarha=sk, doc_id=r['doc_id'])
            elif sk == 'залишено без руху' and not o['vidkryto'] and o['stan'] != 'розглянуто':
                o.update(stan='залишено без руху', data=ua(d), doc_id=r['doc_id'])
            elif sk == 'повернуто частково':
                pere.append(f"{ua(d)} — скаргу частково повернуто (ЄДРСР {r['doc_id']})")
            pryzn = pryznacheno(z) or pryzn
    if o['stan'] == 'відкрито, не розглянуто' and pryzn:
        o['stan'] += f', призначено на {pryzn}'
    if NEV in (o['stan'], o['skarha'], o['dolia'], o['naslidok']):
        pere.append('результат не розпізнано — прочитати')
    o['perevir'] = '; '.join(pere)
    return o


def _kasatsii(n, dok, stan, tekst):
    pr = {}
    for s in stan:
        m = re.match(r'\s*(\d+-\d+)', s.get('case_proc') or '')
        key = m[1] if m else (s.get('case_proc') or '')
        x = pr.setdefault(key, {'reiestr': iso(s.get('registration_date')), 'dok': [], 'zapys': ''})
        x['zapys'] = (s.get('cause_result') or s.get('stage_name') or '').strip() + (f" ({s['stage_date'][:10]})" if s.get('stage_date') else '')
        x['zapys_data'] = iso(s.get('stage_date'))
    dk = [(r, tekst(r['doc_id'])) for r in sorted(dok, key=lambda r: (r['adjudication_date'], int(r['doc_id'])))]
    dk = [(r, t, nomer_provadzhennia(t)) for r, t in dk]
    bez = []
    for r, t, np in sorted(dk, key=lambda x: not x[2]):
        if not np:                                  # тексту немає: провадження, запис якого тієї самої дати, або єдине
            z = [q for q, x in pr.items() if x.get('zapys_data') == r['adjudication_date'][:10]]
            np = z[0] if len(z) == 1 else next(iter(pr)) if len(pr) == 1 else ''
            if not np and pr:
                bez.append(r['doc_id'])
                continue
        pr.setdefault(np, {'reiestr': '', 'dok': [], 'zapys': ''})['dok'].append((r, rezoliutyvna(t)))
    out = []
    for key, x in sorted(pr.items(), key=lambda kv: kv[1]['reiestr'] or '9'):
        o = dict(sprava=n, nomer=key, reiestr=ua(x['reiestr']), vidkryto='', stan='питання про відкриття не вирішено', data='', rezultat='',
                 zapys=x['zapys'], doc_id='', perevir='')
        pere = []
        for r, z in sorted(x['dok'], key=lambda rz: (rz[0]['adjudication_date'], int(rz[0]['doc_id']))):
            d, f = ua(r['adjudication_date']), (r['judgment_form'] or '').lower()
            if r.get('status') == '0' or not z:
                pere.append(f"{d} — тексту немає (ЄДРСР {r['doc_id']})")
                continue
            sk = skarha_rezultat(z)
            if vidkryto(z):
                o.update(vidkryto=d, stan='відкрито, не розглянуто', data=d, doc_id=r['doc_id'])
            elif 'постанова' in f and sk not in KINTSEVI:
                if sk or o['stan'] != 'розглянуто':
                    o.update(stan='розглянуто', data=d, rezultat=sk or NEV, doc_id=r['doc_id'])
                if not sk:
                    pere.append(f"постанова від {d}: результат не розпізнано — прочитати (ЄДРСР {r['doc_id']})")
            elif sk in KINTSEVI and o['stan'] != 'розглянуто':
                o.update(stan=sk, data=d, rezultat=sk, doc_id=r['doc_id'])
            elif sk == 'залишено без руху' and not o['vidkryto']:
                o.update(stan='залишено без руху', data=d, doc_id=r['doc_id'])
        if re.match(r'відкрито', x['zapys'], re.I) and not o['vidkryto'] and o['stan'] != 'розглянуто':
            o.update(stan='відкрито, не розглянуто', vidkryto=ua(x.get('zapys_data')), data=ua(x.get('zapys_data')))
            pere.append('про відкриття — лише запис стану розгляду, ухвалу звірити')
        if stan and not x['reiestr']:
            pere.append('провадження немає в стані розгляду')
        if bez:
            pere.append(f'документів без номера провадження — {len(bez)} (ЄДРСР ' + ', '.join(bez[:5]) + ('…' if len(bez) > 5 else '') + ')')
            bez = []
        o['perevir'] = '; '.join(pere)
        out.append(o)
    return out


# ---------- Excel ----------
def xlsx(rez, out, zah, mezhi):
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    t_ = Side(style='thin', color='808080')
    B, HF = Border(left=t_, right=t_, top=t_, bottom=t_), PatternFill('solid', fgColor='D9E1F2')

    def put(c, v, h=False, b=False, al='left'):
        c.value = "'" + v if isinstance(v, str) and v[:1] in '=+@' and not b else v
        c.font, c.border = Font(name='Arial', size=9, bold=h or b), B
        c.alignment = Alignment(wrap_text=True, vertical='center' if h else 'top', horizontal='center' if h else al)
        if h:
            c.fill = HF

    def arkush(w, tit, cols, rows, vyr=()):
        w['A1'] = tit
        w['A1'].font = Font(name='Arial', size=12, bold=True)
        for i, (n, wd) in enumerate(cols, 1):
            put(w.cell(3, i), n, h=True)
            w.column_dimensions[openpyxl.utils.get_column_letter(i)].width = wd
        for j, r in enumerate(rows, 4):
            for i, v in enumerate(r, 1):
                put(w.cell(j, i), v if v != '' else '—', al='center' if i in vyr else 'left')
        w.freeze_panes = 'C4'
        w.auto_filter.ref = f'A3:{openpyxl.utils.get_column_letter(len(cols))}{max(4, 3 + len(rows))}'
        w.page_setup.orientation, w.page_setup.paperSize, w.page_setup.fitToWidth, w.page_setup.fitToHeight = 'landscape', 9, 1, 0
        w.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(fitToPage=True)

    S, K = rez['spravy'], rez['kasatsii']
    link = lambda i: f'https://reyestr.court.gov.ua/Review/{i}' if i else ''
    wb = openpyxl.Workbook()
    w = wb.active
    w.title = 'Оскарження'
    kn = {}
    for x in K:
        kn[x['sprava']] = kn.get(x['sprava'], 0) + 1
    buly, rows = set(), []
    for i, r in enumerate(S, 1):
        rows.append([i, r['sprava'], 'подано' if r['stan'] != 'не подано' else 'не подано', r['skarzhnyk'], r['nomer'], r['reiestr'], r['vidkryto'],
                     r['stan'], r['data'], r['skarha'], r['dolia'], r['naslidok'], 0 if r['sprava'] in buly else kn.get(r['sprava'], 0),
                     link(r['doc_id']), r['perevir']])
        buly.add(r['sprava'])
    arkush(w, f'Апеляційне та касаційне оскарження {zah}'.strip(), [
        ('№ з/п', 6), ('№ судової справи', 16), ('Апеляційна скарга', 11), ('Особа, яка подала скаргу (за протоколом)', 30),
        ('№ апеляційного провадження', 18), ('Дата першого розподілу', 12), ('Провадження відкрито', 12), ('Стан', 24), ('Дата', 12),
        ('Результат скарги', 16), ('Оскаржене рішення', 16), ('Наслідок', 18), ('Касаційних скарг', 11), ('Рішення в ЄДРСР', 30),
        ('Перевірити', 40)], rows, (1, 2, 3, 6, 7, 9, 13))
    k = wb.create_sheet('Касаційні скарги')
    arkush(k, 'Касаційні скарги', [('№ з/п', 6), ('№ судової справи', 16), ('№ касаційного провадження', 15), ('Дата реєстрації', 12),
                                   ('Відкрито', 12), ('Стан', 30), ('Дата', 12), ('Результат', 22), ('Останній запис стану розгляду', 40),
                                   ('Рішення в ЄДРСР', 30), ('Перевірити', 40)],
           [[i, x['sprava'], x['nomer'], x['reiestr'], x['vidkryto'], x['stan'], x['data'], x['rezultat'], x['zapys'], link(x['doc_id']), x['perevir']]
            for i, x in enumerate(K, 1)], (1, 2, 3, 4, 5, 7))
    s = wb.create_sheet('Підрахунок', 1)
    e, ke = 3 + max(1, len(S)), 3 + max(1, len(K))
    a = lambda c, v: f"=COUNTIF(Оскарження!{c}4:{c}{e},\"{v}\")"
    q = lambda c, v: f"=COUNTIF('Касаційні скарги'!{c}4:{c}{ke},\"{v}\")"
    sp = lambda f, L=S: ', '.join(dict.fromkeys(x['sprava'] for x in L if f(x)))
    P = [('Судових справ у переліку', len(dict.fromkeys(x['sprava'] for x in S)), ''),
         ('Апеляційних проваджень (подано скарги)', a('C', 'подано'), sp(lambda x: x['stan'] != 'не подано')),
         ('Справ без апеляційної скарги', a('C', 'не подано'), sp(lambda x: x['stan'] == 'не подано')),
         ('Відкрито апеляційних проваджень', a('G', '??.??.????'), sp(lambda x: x['vidkryto'])),
         ('Розглянуто', a('H', 'розглянуто'), sp(lambda x: x['stan'] == 'розглянуто'))]
    P += [(f'Результат скарги: {v}', a('J', v), sp(lambda x, v=v: x['skarha'] == v)) for v in
          ('задоволено', 'задоволено частково', 'без задоволення') + KINTSEVI]
    P += [(f'Рішення: {v}', a('K', v), sp(lambda x, v=v: x['dolia'] == v)) for v in
          ('скасовано повністю', 'скасовано частково', 'змінено', 'без змін', NEV)]
    P += [(f'Наслідок скасування: {v}', a('L', v), sp(lambda x, v=v: x['naslidok'] == v)) for v in
          tuple(n for n, _ in NASLIDKY) + ('ухвалено нове рішення', 'скасовано без іншого рішення', NEV)]
    P += [('Відкрито, не розглянуто', a('H', 'відкрито, не розглянуто*'), sp(lambda x: x['stan'].startswith('відкрито'))),
          ('Залишено без руху', a('H', 'залишено без руху'), sp(lambda x: x['stan'] == 'залишено без руху')),
          ('Судових рішень апеляційного суду ще немає', a('H', 'судових рішень ще немає'), sp(lambda x: x['stan'].startswith('судових')))]
    if mezhi.get('kasatsiia_bez_stanu'):
        P.append(('УВАГА: стан розгляду не перевірено — касаційних скарг без судових рішень тут не видно', '', ''))
    P += [('Касаційних скарг', q('B', '*/*'), sp(lambda x: 1, K)),
          ('Відкрито касаційних проваджень', q('E', '??.??.????'), sp(lambda x: x['vidkryto'], K))]
    P += [(f'Касація: {v}', q('F', v), sp(lambda x, v=v: x['stan'] == v, K)) for v in
          ('розглянуто', 'відкрито, не розглянуто', 'повернуто', 'відмовлено у відкритті', 'провадження закрито', 'залишено без руху',
           'питання про відкриття не вирішено')]
    P += [(f'Результат касаційної скарги: {v}', q('H', v), sp(lambda x, v=v: x['stan'] == 'розглянуто' and x['rezultat'] == v, K)) for v in
          ('задоволено', 'задоволено частково', 'без задоволення')]
    arkush(s, 'Підрахунок (формули за аркушами «Оскарження» і «Касаційні скарги»)', [('Показник', 58), ('Кількість', 11), ('Судові справи', 110)], [], ())
    for j, (n, f, l) in enumerate(P, 4):
        put(s.cell(j, 1), n)
        put(s.cell(j, 2), f, b=True, al='center')
        put(s.cell(j, 3), l or '—')
    s.freeze_panes = 'A4'
    s.auto_filter.ref = None
    m = wb.create_sheet('Межі перевірки')
    for j, r in enumerate(mezhi['riadky'], 1):
        m.cell(j, 1).value = r
        m.cell(j, 1).font = Font(name='Arial', size=10)
        m.cell(j, 1).alignment = Alignment(wrap_text=True, vertical='top')
    m.column_dimensions['A'].width = 150
    wb.properties.creator = wb.properties.lastModifiedBy = "В'ячеслав Плескач"
    wb.save(out)


# ---------- збирання ----------
def _zapusk(nazva, argy, zhurnal):
    p = subprocess.run([sys.executable, '-I', os.path.join(TUT, argy[0])] + argy[1:], capture_output=True, text=True)
    vyv = (p.stdout + '\n' + p.stderr).strip()
    zhurnal.append(f'=== {nazva}: код {p.returncode}\n{vyv}')
    print(f'{nazva}: код {p.returncode}', file=sys.stderr)
    return p.returncode, vyv


def chytaty(p):
    with open(p, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--case')
    ap.add_argument('--case-file')
    ap.add_argument('--out', default='oskarzhennia')
    ap.add_argument('--teka')
    ap.add_argument('--roky')
    ap.add_argument('--zaholovok', default='')
    ap.add_argument('--lyshe-analiz', action='store_true')
    ap.add_argument('--bez-protokoliv', action='store_true')
    ap.add_argument('--bez-stanu', action='store_true')
    a = ap.parse_args()
    nomery, uvahy = ks.nomery_zapytu(a.case) if a.case else ([], [])
    for u in uvahy:
        print(f'УВАГА: {u}', file=sys.stderr)
    if a.case_file:
        z_faila, zahol = ks.nomery_z_tekstu(open(a.case_file, encoding='utf-8-sig').read())
        if zahol:
            sys.exit(f'У файлі {a.case_file} немає колонки з номерами справ (є: {", ".join(zahol)}).')
        nomery = nomery + z_faila
    unik = {}
    for n in nomery:
        unik.setdefault(ks.kliuch(n), n)
    nomery = list(unik.values())
    if not nomery:
        sys.exit('Немає номерів справ: --case або --case-file.')
    out = re.sub(r'\.(xlsx|json)$', '', a.out)
    teka = a.teka or out + '_dani'
    os.makedirs(teka, exist_ok=True)
    f = lambda n: os.path.join(teka, n)
    zh, nema = [], []
    if not a.lyshe_analiz:
        for n in ('meta.tsv', 'protokoly.tsv', 'stan.tsv'):       # стара вибірка не має видаватися за нову
            if os.path.exists(f(n)):
                os.remove(f(n))
        open(f('spravy.txt'), 'w', encoding='utf-8').write('\n'.join(nomery) + '\n')
        roky = a.roky
        if not roky:
            r = [int(m[1]) for n in nomery for m in [re.search(r'/(\d\d)(?:-\w+)?$', n)] if m]
            roky = f'{2000 + min(r)}-{dt.date.today().year}' if r else None
        argy = ['edrsr_vybirka.py', 'meta', '--case-file', f('spravy.txt'), '--include-removed', '--out', f('meta.tsv')]
        _zapusk('ЄДРСР, вибірка', argy + (['--years', roky] if roky else []), zh)
        if os.path.exists(f('meta.tsv')):
            vyshchi = [r for r in chytaty(f('meta.tsv')) if instantsiia(r['court_name']) != '1']
            if vyshchi:
                with open(f('vyshchi.tsv'), 'w', encoding='utf-8', newline='') as h:
                    w = csv.DictWriter(h, list(vyshchi[0]), delimiter='\t', lineterminator='\n')
                    w.writeheader()
                    w.writerows(vyshchi)
                _zapusk('ЄДРСР, тексти апеляційного суду й Верховного Суду', ['edrsr_vybirka.py', 'texts', '--in', f('vyshchi.tsv'), '--dir', f('texty')], zh)
        if not a.bez_protokoliv:
            _zapusk('протоколи розподілу', ['protokoly_poshuk.py', '--case-file', f('spravy.txt'), '--out', f('protokoly.tsv')], zh)
        if not a.bez_stanu:
            _zapusk('стан розгляду', ['potochni_dani.py', 'stan', '--case', ', '.join(nomery), '--out', f('stan.tsv')], zh)
        open(f('zhurnal.txt'), 'w', encoding='utf-8').write('\n\n'.join(zh))
    if not os.path.exists(f('meta.tsv')):
        print('\n\n'.join(zh)[-3000:], file=sys.stderr)
        sys.exit('Вибірки ЄДРСР немає (журнал — zhurnal.txt робочої теки): таблицю не складено.')

    def dzherelo(fail, nazva, propusk):
        if os.path.exists(f(fail)) and not propusk:
            return chytaty(f(fail))
        vyv = ' '.join(zh) if zh else (open(f('zhurnal.txt'), encoding='utf-8').read() if os.path.exists(f('zhurnal.txt')) else '')
        blok = next((b for b in vyv.split('=== ') if b.startswith(nazva)), '')
        if not propusk and re.match(re.escape(nazva) + r': код 0', blok) and re.search(r'(?:не знайдено|Знайдено 0)', blok):
            return []                                            # джерело відповіло, записів немає
        nema.append(nazva)
        return None
    proto = dzherelo('protokoly.tsv', 'протоколи розподілу', a.bez_protokoliv)
    stan = dzherelo('stan.tsv', 'стан розгляду', a.bez_stanu)
    dok = chytaty(f('meta.tsv'))

    def tekst(i):
        p = os.path.join(f('texty'), f'{i}.txt')
        return open(p, encoding='utf-8').read() if os.path.exists(p) else ''
    rez = analiz(nomery, dok, tekst, proto, stan)
    v = [r for r in dok if instantsiia(r['court_name']) != '1']
    bez = [r['doc_id'] for r in v if not tekst(r['doc_id'])]
    znaideno = {ks.kliuch(r['cause_num']) for r in dok}
    bezdok = [n for n in nomery if ks.kliuch(n) not in znaideno]
    ried = [f'Складено {dt.datetime.now():%d.%m.%Y %H:%M} скриптом oskarzhennia_sprav.py {VERSIIA}.',
            f'Справ у запиті — {len(nomery)}; документів ЄДРСР — {len(dok)}, з них апеляційного суду й Верховного Суду — {len(v)}, без тексту — {len(bez)}'
            + (f' ({", ".join(bez[:20])})' if bez else '') + '.',
            f'Протоколів розподілу — {len(proto) if proto is not None else "не перевірено"}; записів стану розгляду — '
            f'{len(stan) if stan is not None else "не перевірено"}.']
    if bezdok:
        ried.append(f'За номерами, яких немає в ЄДРСР, оскарження не видно ({len(bezdok)}): ' + ', '.join(bezdok))
    ried += [f'НЕ ПЕРЕВІРЕНО: {n}.' for n in nema]
    ried += ['Рахуються апеляційні провадження: в одному провадженні може бути кілька скарг.',
             'Результат визначено правилами за резолютивною частиною; рядки з приміткою в колонці «Перевірити» прочитати. Підстав скасування скрипт не називає.',
             'Документ, якого суд ще не надіслав до реєстру, і перегляд під іншим номером справи тут не видно.']
    for b in (zh or ([open(f('zhurnal.txt'), encoding='utf-8').read()] if os.path.exists(f('zhurnal.txt')) else [])):
        ried += [x.strip()[:600] for x in b.split('\n') if re.match(r'\s*(УВАГА|НЕ підтверджено|\d{4}: індекс)', x)]
    mezhi = {'riadky': list(dict.fromkeys(ried)), 'kasatsiia_bez_stanu': stan is None}
    json.dump(dict(rez, mezhi=mezhi), open(out + '.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    xlsx(rez, out + '.xlsx', a.zaholovok, mezhi)
    S, K = rez['spravy'], rez['kasatsii']
    c = lambda L, p, z: sum(x[p] == z for x in L)
    print(f"Справ — {len(nomery)}; апеляційних проваджень — {sum(x['stan'] != 'не подано' for x in S)}; розглянуто — {c(S, 'stan', 'розглянуто')}: "
          f"скасовано повністю — {c(S, 'dolia', 'скасовано повністю')}, частково — {c(S, 'dolia', 'скасовано частково')}, змінено — {c(S, 'dolia', 'змінено')}, "
          f"без змін — {c(S, 'dolia', 'без змін')}, не встановлено — {c(S, 'dolia', NEV)}")
    print(f"Касаційних скарг — {len(K)}: " + ', '.join(f'{z} — {c(K, "stan", z)}' for z in dict.fromkeys(x['stan'] for x in K)))
    per = [x for x in S + K if x['perevir']]
    print(f'Перевірити вручну — {len(per)} рядків' + (': ' + ', '.join(dict.fromkeys(x['sprava'] for x in per)) if per else ''))
    print(f'→ {out}.xlsx, {out}.json; робочі дані — {teka}')
    for n in nema:
        print(f'НЕ ПЕРЕВІРЕНО: {n}')
    sys.exit(3 if nema and not (a.bez_protokoliv or a.bez_stanu) else 0)


if __name__ == '__main__':
    main()
