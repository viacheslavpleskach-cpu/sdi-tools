#!/usr/bin/env python3
"""Посилання на пункти документа після правок: чи не зсунулася нумерація.

Автор: В'ячеслав Плескач. Версія 1.0 (28.12.2026; реєстр пропозицій СДІ, № 558).

Навіщо. Висновок чи рішення має наскрізну автонумерацію пунктів. Посилання «пункт 659 цього рішення» або набрано текстом,
або вставлено полем Word, яке показує старий номер, доки його не оновлено. Новий чи вилучений пункт зсуває номери, і
посилання мовчки веде не туди. Скрипт порівнює документ до і після правок і
каже, яким тепер має бути номер. Документа він не змінює.

Запуск (з іншої теки):
  python3 -I posylannia_zsuv.py <файл з правками в режимі рецензування>.docx     # до = «відхилити все», після = «прийняти все»
  python3 -I posylannia_zsuv.py <до>.docx <після>.docx                           # два файли; правки в кожному вважаються прийнятими
  … --json <файл>                                                                # те саме машинно

Що у звіті:
  ЗМІНИТИ  — номер лишився старим, а пункт тепер має інший;
  ЗВІРИТИ  — пункт вилучено чи не зіставлено, номер змінено не на той, склад діапазону змінився, посилання в лапках
             (може бути цитатою іншого акта), пункту з таким номером немає, номер з підпунктом (5.2);
  ОНОВИТИ ПОЛЯ — номер стоїть у полі Word (перехресне посилання REF): вручну не правити, Word порахує сам (Ctrl+A, F9);
             поле, стерте чи набране поверх так, що після F9 посилання зіпсується, — у «ЗВІРИТИ»;
  нові     — посилання, яких до правок не було: куди веде кожне (без оцінки).

Які посилання розпізнаються: «пункт(и) / п. / пп. N, N–M, N та M» + «цього (цієї) висновку / рішення / ухвали / подання» або
«вище / нижче», у тексті, таблицях і виносках. Без цих слів («пункт 5 Правил», «(п. 5)») це може бути норма — не перевіряється.
Нумерація — рівень 0 автонумерації Word (`vrp_lint.numeracia`); номери, набрані вручну, не враховуються.
Два файли зіставляються за текстом абзаців; у режимі одного файла зіставлення точне — за самими абзацами.

Коди: 0 — виправляти нічого; 1 — є «ЗМІНИТИ», «ОНОВИТИ ПОЛЯ» чи «ЗВІРИТИ»; 2 — перевірку не виконано (файл, формат, немає правок).
"""
import argparse
import collections
import copy
import difflib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vrp_lint as VL  # noqa: E402

VERSION = '1.0'
W = VL.W
KIND = {'do': (W + 'ins', W + 'moveTo'), 'pislia': (W + 'del', W + 'moveFrom')}   # чого немає в цьому стані документа
N1 = r'\d{1,4}(?!\d|\.\d)'
ODYN = rf'{N1}(?:\s*[–—-]\s*{N1})?'
KINETS = r'\s+(?:(?:цього|цієї|цих)\s+(?:ж\s+)?(?:висновку|рішення|ухвали|подання)|вище|нижче)\b'
SLOVO = r'\b(?:пункт(?:ах|ами|ам|ів|ом|и|і|у|а)?|пп?\.)\s*'
REF = re.compile(rf'{SLOVO}({ODYN}(?:\s*(?:,\s*(?:а також\s+)?|та|і|й|або|чи)\s*{ODYN})*){KINETS}', re.I)
REF_PID = re.compile(rf'{SLOVO}\d{{1,4}}\.\d[\d.,\s–-]*{KINETS}', re.I)

PP, PK = '\ue000', '\ue001'                    # межі видимого тексту поля REF усередині абзацу
# chastyny — [(ключ абзацу файла, чи є текст)]; polia — [(початок, кінець у tekst, закладка)]
Abz = collections.namedtuple('Abz', 'tekst nomer chastyny de polia', defaults=((),))


class Pomylka(Exception):
    pass


def tekst(el, polia=None):
    """Видимий текст абзацу; якщо передано список polia — з позначками меж полів REF, а в polia — закладки за порядком."""
    out, stek = [], []                           # stek — відкриті поля: [інструкція, чи почався результат, чи це REF]

    def pochatok(pole):
        m = re.match(r'\s*REF\s+(\S+)', pole[0])
        pole[1:] = [True, bool(m) and polia is not None]
        if pole[2]:
            polia.append(m.group(1))
            out.append(PP)

    def kinets(pole):
        if not pole[1]:
            pochatok(pole)                       # поле без результату
        if pole[2]:
            out.append(PK)

    def ity(e):
        for ch in e:
            t = ch.tag
            if t in (W + 'p', W + 'pPr'):        # напис у фігурі — окремий абзац
                continue
            if t in (W + 't', W + 'delText'):
                out.append(ch.text or '')
            elif t in (W + 'tab', W + 'br', W + 'cr'):
                out.append(' ')
            elif t in (W + 'instrText', W + 'delInstrText'):
                if stek and not stek[-1][1]:
                    stek[-1][0] += ch.text or ''
            elif t == W + 'fldChar':
                vyd = ch.get(W + 'fldCharType')
                if vyd == 'begin':
                    stek.append(['', False, False])
                elif stek and vyd == 'separate':
                    pochatok(stek[-1])
                elif stek and vyd == 'end':
                    kinets(stek.pop())
            elif t == W + 'fldSimple':
                pole = [ch.get(W + 'instr') or '', False, False]
                pochatok(pole)
                ity(ch)
                kinets(pole)
            else:
                ity(ch)
    ity(el)
    return ''.join(out)


def bez_poznachok(t, zakladky):
    """Текст без позначок і межі полів у ньому: (текст, [(початок, кінець, закладка)])."""
    out, polia, vidkryti, n = '', [], [], iter(zakladky)
    for x in t:
        if x == PP:
            vidkryti.append((len(out), next(n)))
        elif x == PK:
            if vidkryti:
                a, z = vidkryti.pop()
                polia.append((a, len(out), z))
        else:
            out += x
    return out, sorted(polia)


def stan(root, vyd):
    """Копія дерева у стані «до» (правки відхилено) або «після» (прийнято) і частини кожного абзацу: {id(p): [(ключ, є текст)]}."""
    nema = KIND[vyd]
    for k, p in enumerate(root.iter(W + 'p')):
        p.set('kliuch', str(k))
    root = copy.deepcopy(root)
    for tbl in root.iter(W + 'tbl'):             # вставлені чи вилучені рядки таблиць
        for tr in tbl.findall(W + 'tr'):
            pr = tr.find(W + 'trPr')
            if pr is not None and any(pr.find(t) is not None for t in nema):
                tbl.remove(tr)
    znyk = set()                                 # абзаци, знака кінця яких у цьому стані немає
    for p in root.iter(W + 'p'):
        ppr = p.find(W + 'pPr')
        if ppr is None:
            continue
        rpr = ppr.find(W + 'rPr')
        if rpr is not None and any(rpr.find(t) is not None for t in nema):
            znyk.add(id(p))
        if vyd == 'do':
            zm = ppr.find(W + 'pPrChange')
            np_ = ppr.find(W + 'numPr')
            if zm is not None:                   # нумерацію абзацу змінено правкою: до — стара
                stare = zm.find(W + 'pPr')
                if np_ is not None:
                    ppr.remove(np_)
                st0 = ppr.find(W + 'pStyle')
                if st0 is not None:
                    ppr.remove(st0)
                for t in ('numPr', 'pStyle'):
                    x = stare.find(W + t) if stare is not None else None
                    if x is not None:
                        ppr.insert(0, x)
            elif np_ is not None and np_.find(W + 'ins') is not None:
                ppr.remove(np_)

    def bez(el):
        for ch in list(el):
            if ch.tag in nema:
                el.remove(ch)
            elif ch.tag != W + 'pPr':
                bez(ch)
    bez(root)
    chastyny = {id(p): [(p.get('kliuch'), bool(tekst(p).strip()))] for p in root.iter(W + 'p')}

    def zlyty(el):
        dity = list(el)
        for i, p in enumerate(dity):
            if p.tag == W + 'p' and id(p) in znyk:
                nast = dity[i + 1] if i + 1 < len(dity) else None
                if nast is not None and nast.tag == W + 'p':
                    misce = 1 if nast.find(W + 'pPr') is not None else 0
                    for x in reversed([x for x in p if x.tag != W + 'pPr']):
                        nast.insert(misce, x)
                    chastyny[id(nast)] = chastyny[id(p)] + chastyny[id(nast)]
                    el.remove(p)
                elif not tekst(p).strip():
                    el.remove(p)
            else:
                zlyty(p)
    zlyty(root)
    return root, chastyny


def chytaty(path, vyd):
    try:
        with zipfile.ZipFile(path) as z:
            doc = ET.fromstring(z.read('word/document.xml'))
            vyn = ET.fromstring(z.read('word/footnotes.xml')) if 'word/footnotes.xml' in z.namelist() else None
    except (OSError, zipfile.BadZipFile, KeyError, ET.ParseError) as ex:
        raise Pomylka(f'не вдалося прочитати DOCX «{path}»: {type(ex).__name__}: {ex}')
    out, zakladky = [], {}
    for de, root in (('текст', doc), ('виноска', vyn)):
        if root is None:
            continue
        r, chastyny = stan(root, vyd)
        nomery = VL.numeracia(path, r) if de == 'текст' else {}
        chekaiut = []                            # закладки, що стоять між абзацами, належать наступному
        abzatsy = {}

        def obkhid(el, p):
            for ch in el:
                q = ch if ch.tag == W + 'p' else p
                if ch.tag == W + 'p':
                    for z in chekaiut:
                        abzatsy.setdefault(z, ch)
                    chekaiut.clear()
                elif ch.tag == W + 'bookmarkStart':
                    if p is None:
                        chekaiut.append(ch.get(W + 'name'))
                    else:
                        abzatsy.setdefault(ch.get(W + 'name'), p)   # LibreOffice повторює закладку на кілька абзаців
                obkhid(ch, q)
        obkhid(r, None)
        if de == 'текст':
            zakladky = {z: nomery.get(id(p)) for z, p in abzatsy.items()}
        for p in r.iter(W + 'p'):
            nazvy = []
            t = tekst(p, nazvy).replace('\u00a0', ' ').replace('\u2011', '-')
            t, polia = bez_poznachok(re.sub(r'\s+', ' ', t).strip(), nazvy)
            out.append(Abz(t, nomery.get(id(p)), [(de[0] + k, e) for k, e in chastyny[id(p)]], de, tuple(polia)))
    return out, zakladky


def ye_pravky(path):
    with zipfile.ZipFile(path) as z:
        x = z.read('word/document.xml')
    return any(re.search(rb'<w:%s[ />]' % t, x) for t in (b'ins', b'del', b'moveTo', b'moveFrom', b'pPrChange'))


def para_odyn(do, pislia):
    """Відповідність абзаців одного файла: {індекс до: індекс після або None}."""
    de = {}
    for j, a in enumerate(pislia):
        for k, ye in a.chastyny:
            de[k] = (j, ye or len(a.chastyny) == 1)
    res = {}
    for i, a in enumerate(do):
        kliuchi = [k for k, ye in a.chastyny if ye] or [k for k, _ in a.chastyny]
        j, ye = de.get(kliuchi[0], (None, False))
        res[i] = j if ye and (pislia[j].tekst or not a.tekst) else None
    return res


def skhozhist(a, b):
    x, y = (collections.Counter(re.findall(r'\w+', s.lower())) for s in (a, b))
    n, m, spilni = sum(x.values()), sum(y.values()), sum((x & y).values())
    if not spilni:
        return 0.0
    # дописаний чи скорочений абзац лишається собою: частка меншого тексту, якщо він не короткий
    return max(2 * spilni / (n + m), 0.9 * spilni / min(n, m) if min(n, m) >= 12 else 0.0)


def para_dva(do, pislia, porih=0.5):
    """Відповідність абзаців двох файлів за текстом: однакові — difflib, змінені — найкраще зіставлення зі збереженням порядку."""
    res = {i: None for i in range(len(do))}
    for de in ('текст', 'виноска'):
        I = [i for i, a in enumerate(do) if a.de == de and a.tekst]
        J = [j for j, a in enumerate(pislia) if a.de == de and a.tekst]
        sm = difflib.SequenceMatcher(None, [do[i].tekst for i in I], [pislia[j].tekst for j in J], autojunk=False)
        for op, a1, a2, b1, b2 in sm.get_opcodes():
            if op == 'equal':
                res.update(zip(I[a1:a2], J[b1:b2]))
            elif op == 'replace':
                n, m = a2 - a1, b2 - b1
                s = [[skhozhist(do[I[a1 + x]].tekst, pislia[J[b1 + y]].tekst) for y in range(m)] for x in range(n)]
                best = [[0.0] * (m + 1) for _ in range(n + 1)]
                for x in range(n - 1, -1, -1):
                    for y in range(m - 1, -1, -1):
                        best[x][y] = max(best[x + 1][y], best[x][y + 1],
                                         s[x][y] + best[x + 1][y + 1] if s[x][y] >= porih else 0.0)
                x = y = 0
                while x < n and y < m:
                    if s[x][y] >= porih and best[x][y] == s[x][y] + best[x + 1][y + 1]:
                        res[I[a1 + x]] = J[b1 + y]
                        x, y = x + 1, y + 1
                    elif best[x][y] == best[x + 1][y]:
                        x += 1
                    else:
                        y += 1
    return res


def posylannia(t):
    """[(початок, фраза, ((від, до|None), …), у лапках, [позиція кожного номера])]"""
    out = []
    for m in REF.finditer(t):
        nomery = tuple((int(a), int(b) if b else None)
                       for a, b in re.findall(r'(\d{1,4})(?:\s*[–—-]\s*(\d{1,4}))?', m.group(1)))
        pered = t[:m.start()]
        out.append((m.start(), m.group(0), nomery, pered.count('«') > pered.count('»'),
                    [m.start(1) + x.start() for x in re.finditer(r'\d{1,4}', m.group(1))]))
    return out


def zapys(nomery):
    return ', '.join(str(a) if b is None else f'{a}–{b}' for a, b in nomery)


def porivniaty(do, pislia, vidp, zakladky=None):
    zakladky = zakladky or {}
    n_do, n_pi = {}, {}
    for spysok, d in ((do, n_do), (pislia, n_pi)):
        for i, a in enumerate(spysok):
            if a.nomer is not None:
                d.setdefault(a.nomer, i)         # другий список, що теж починається з 1, основного не перекриває
    zvorot = collections.defaultdict(list)
    for i, j in vidp.items():
        if j is not None:
            zvorot[j].append(i)
    nove = {}                                    # старий номер → новий
    for n, i in n_do.items():
        j = vidp[i]
        nove[n] = pislia[j].nomer if j is not None else None
    res = {'zminyty': [], 'polia': [], 'zviryty': [], 'novi': [], 'pravylni': 0, 'onovleni': 0,
           'novi_punkty': [n for n, j in sorted(n_pi.items()) if j not in zvorot],
           'vylucheni_punkty': [n for n, i in sorted(n_do.items()) if vidp[i] is None],
           'punktiv_do': len(n_do), 'punktiv_pislia': len(n_pi)}

    def kudy(n):
        return pislia[n_pi[n]].tekst[:90] if n in n_pi else None

    def dodaty(kudy_, a, fraza, **kw):
        res[kudy_].append({'punkt': a.nomer, 'de': a.de, 'fraza': fraza, 'abzats': a.tekst[:70], **kw})

    for j, a in enumerate(pislia):
        stari = [r for i in zvorot.get(j, []) for r in posylannia(do[i].tekst)]
        for m in REF_PID.finditer(a.tekst):
            dodaty('zviryty', a, m.group(0), prychyna='номер з підпунктом — не перевіряється')
        teper = posylannia(a.tekst)
        for p0, p1, z in a.polia:                # поле, яке після F9 дасть не те, що видно зараз
            vydno = a.tekst[p0:p1].strip()
            if not re.fullmatch(r'\d{1,4}\.?', vydno):
                if not vydno or re.search(r'\d', vydno):
                    dodaty('zviryty', a, a.tekst[max(0, p0 - 25):p1 + 15],
                           prychyna=f'поле Word показує «{vydno}» замість одного номера: після оновлення (F9) посилання зіпсується')
            elif z not in zakladky:
                dodaty('zviryty', a, a.tekst[max(0, p0 - 25):p1 + 15], prychyna=f'закладки {z}, на яку посилається поле Word, немає')

        def ochik(r):
            return tuple((nove.get(x), nove.get(y) if y else None) for x, y in r[2])
        # пари «було — стало»: однакова кількість — за порядком; інакше — спершу вже правильні й незмінені, решта нові
        vilni = list(range(len(stari)))
        if len(teper) == len(stari):
            pary, vilni = vilni, []
        else:
            pary = []
            for r in teper:
                k = next((k for k in vilni if ochik(stari[k]) == r[2]), None)
                if k is None:
                    k = next((k for k in vilni if stari[k][2] == r[2]), None)
                pary.append(k)
                if k is not None:
                    vilni.remove(k)
        for r, k in zip(teper, pary):
            _, fraza, nomery, lapky, poz = r
            # номер → на який пункт укаже поле Word після оновлення (якщо номер стоїть у полі сам)
            v_poli = [next((zakladky.get(z) for p0, p1, z in a.polia if p0 <= x < p1 and
                            re.fullmatch(r'\d{1,4}\.?', a.tekst[p0:p1].strip())), None) for x in poz]
            usi = [n for x in nomery for n in x if n is not None]
            nemaie = [n for n in usi if n not in n_pi]
            if k is None:
                dodaty('zviryty' if nemaie else 'novi', a, fraza,
                       **({'prychyna': f'нове посилання; пункту {nemaie[0]} немає'} if nemaie else
                          {'kudy': {n: kudy(n) for n in usi}}))
                continue
            bulo, maie = stari[k][2], ochik(stari[k])
            bulo_usi = [n for x in bulo for n in x if n is not None]
            chuzhi = [n for n in bulo_usi if n not in n_do]
            vtrach = [n for n in bulo_usi if n in n_do and nove[n] is None]
            if chuzhi:
                dodaty('zviryty', a, fraza, prychyna=f'і до правок пункту {chuzhi[0]} в документі не було')
            elif vtrach:
                dodaty('zviryty', a, fraza, prychyna=f'пункт {vtrach[0]} (стара нумерація) вилучено, не зіставлено або він утратив номер',
                       buv={n: do[n_do[n]].tekst[:90] for n in vtrach})
            elif any(x is not None for x in v_poli) and any(
                    x is not None and x != y for x, y in zip(v_poli, [n for x in maie for n in x if n is not None])):
                dodaty('zviryty', a, fraza, maie=zapys(maie), prychyna='поле Word веде до іншого пункту, ніж показувало до правок: '
                       + ', '.join(str(x) for x in v_poli if x is not None))
            elif nomery != maie and v_poli and all(x is not None for x in v_poli):
                dodaty('polia', a, fraza, maie=zapys(maie))
            elif nomery != maie:
                if nomery == bulo and not lapky:
                    dodaty('zminyty', a, fraza, maie=zapys(maie), kudy={n: kudy(n) for x in maie for n in x if n is not None})
                else:
                    dodaty('zviryty', a, fraza, maie=zapys(maie),
                           prychyna='посилання в лапках: якщо це не цитата іншого акта, номер змінити' if nomery == bulo else
                           f'було «{zapys(bulo)}», тепер ті самі пункти мають інші номери')
            else:
                res['pravylni'] += 1
                res['onovleni'] += nomery != bulo
                for (x, y), (x0, y0) in zip(nomery, bulo):
                    if y and y - x != y0 - x0:
                        dodaty('zviryty', a, fraza, prychyna=f'діапазон охоплював {y0 - x0 + 1} пункт(ів), тепер — {y - x + 1}; нові в ньому: '
                               + (', '.join(str(n) for n in res['novi_punkty'] if x < n < y) or 'немає'))
        for k in vilni:                          # посилання було, а в новій редакції абзацу його немає — лише для відома
            res.setdefault('znykli', []).append({'punkt': a.nomer, 'fraza': stari[k][1]})
    return res


def druk(res, out=print):
    out(f'Пунктів: {res["punktiv_do"]} → {res["punktiv_pislia"]}. Нові: {", ".join(map(str, res["novi_punkty"])) or "немає"} '
        f'(нова нумерація). Вилучені чи не зіставлені: {", ".join(map(str, res["vylucheni_punkty"])) or "немає"} (стара нумерація).')
    out(f'Посилання: правильних — {res["pravylni"]} (з них уже оновлено — {res["onovleni"]}), змінити — {len(res["zminyty"])}, '
        f'оновити поля Word — {len(res["polia"])}, '
        f'звірити — {len(res["zviryty"])}, нових — {len(res["novi"])}, вилучених разом із текстом — {len(res.get("znykli", []))}.')
    for k, nazva in (('zminyty', 'ЗМІНИТИ'), ('polia', 'ОНОВИТИ ПОЛЯ (у Word: Ctrl+A, F9; вручну не правити)'),
                     ('zviryty', 'ЗВІРИТИ'), ('novi', 'Нові посилання (куди ведуть)')):
        if not res[k]:
            continue
        out(f'\n{nazva}:')
        for z in res[k]:
            misce = f'п. {z["punkt"]}' if z['punkt'] else (z['de'] if z['de'] == 'виноска' else 'абзац без номера')
            out(f'- {misce} «{z["abzats"]}…»: «{z["fraza"]}»' + (f' → {z["maie"]}' if z.get('maie') else '') +
                (f' — {z["prychyna"]}' if z.get('prychyna') else ''))
            for n, t in (z.get('kudy') or {}).items():
                out(f'    п. {n}: {t}…')
            for n, t in (z.get('buv') or {}).items():
                out(f'    був п. {n}: {t}…')


def perevirka(faily):
    for f in faily:
        if not f.lower().endswith('.docx'):
            raise Pomylka(f'потрібен DOCX: «{f}»')
    if len(faily) == 1:
        (do, _), (pislia, zakladky) = chytaty(faily[0], 'do'), chytaty(faily[0], 'pislia')
        if not ye_pravky(faily[0]):
            raise Pomylka('у файлі немає правок у режимі рецензування — порівнювати нема з чим; дайте два файли: до і після')
        vidp = para_odyn(do, pislia)
    else:
        (do, _), (pislia, zakladky) = (chytaty(f, 'pislia') for f in faily)
        vidp = para_dva(do, pislia)
    if not any(a.nomer for a in do) or not any(a.nomer for a in pislia):
        raise Pomylka('у документі немає пунктів з автонумерацією Word — номери, набрані вручну, скрипт не перевіряє')
    return porivniaty(do, pislia, vidp, zakladky)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Чи не зсунулися посилання на пункти документа після правок')
    ap.add_argument('faily', nargs='+', help='один DOCX з правками або два: до і після')
    ap.add_argument('--json', help='записати результат у файл')
    ap.add_argument('--version', action='version', version=VERSION)
    a = ap.parse_args(argv)
    if len(a.faily) > 2:
        ap.error('один файл з правками або два: до і після')
    try:
        res = perevirka(a.faily)
    except Pomylka as ex:
        print(f'Перевірку не виконано: {ex}', file=sys.stderr)
        return 2
    druk(res)
    if a.json:
        with open(a.json, 'w', encoding='utf-8') as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
    return 1 if res['zminyty'] or res['polia'] or res['zviryty'] else 0


if __name__ == '__main__':
    sys.exit(main())
