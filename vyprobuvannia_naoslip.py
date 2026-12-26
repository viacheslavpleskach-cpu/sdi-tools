#!/usr/bin/env python3
"""vyprobuvannia_naoslip.py — справи для випробування наосліп: суддя пише резолютивну частину, не знаючи, що вирішила апеляція. Версія 1.0 (26.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 481, 482 (аналіз КОАС, напрям 14). Обставини, вимоги й картку справи складає той, хто читає
тексти; скрипт добирає справи, тримає ключ окремо від документа й стежить, щоб результат не потрапив туди, де його побачать завчасно.
У консоль він не виводить ні номерів справ, ні результатів (виняток — perevirka: номер, який уже є в перевіреному документі).

  dobir        --in r.tsv [ще.tsv …] --z 2026-12-01 [--do …] --n 30 --seed 1 --teka vn [--vyluchyty файли й теки] [--kliuch старі ключі]
               r.tsv — розмітка apeliatsiia_kolehii.py; порівну «без змін» і «скасовано повністю чи частково з новим рішенням», решта — резерв.
               --vyluchyty: справи, названі в цих файлах (docx, xlsx, tsv, csv, md, txt), не беруться. Дає vn/spravy.txt — для
               edrsr_vybirka.py meta --case-file vn/spravy.txt --court 1070 --form 3 --out vn/koas.tsv
  zviazaty     --teka vn --koas vn/koas.tsv     рішення першої інстанції за датою; відсутнє замінює справа з резерву; номери 1…n, vn/zakryto/kliuch.tsv
               і vn/koas_sel.tsv — для edrsr_vybirka.py texts --in vn/koas_sel.tsv --dir vn/koas
  vytiahy      --teka vn --koas-teksty vn/koas --apel-teksty ap/texts     vn/zakryto/vytiahy/NN.md: рішення без резолютивної частини й абзаци
               постанови, яких у ньому немає (звідти — факти, що їх перша інстанція не встановила)
  perevirka    --dokument d.docx --kliuch vn/zakryto/kliuch.tsv [--koas-teksty vn/koas] [--kartky]     чи не видно в документі номера справи,
               посилання на реєстр, назви юридичної особи; --kartky — ще й чи є всі справи й поля для відповіді; слова,
               які можуть підказати результат, — рядком «увага»
  arkhiv       --teka vn --koas-teksty … --apel-teksty … --out kliuch.tar.xz     ключ, тексти, README з попередженням
  porivniannia --dokument d.docx --kliuch kliuch.tar.xz --out por.md     ЛИШЕ справи, у яких уже є відповідь: відповідь, резолютивні частини
               суду й апеляції. Решта — тільки кількістю
  skhovaty     --kliuch kliuch.tar.xz [ще …] --in r.tsv sk.tsv …     прибрати справи ключа з таблиць (повна копія — <назва>.povna.tsv)

--kliuch приймає kliuch.tsv або архів .tar.xz з ним. Документ для porivniannia — DOCX або текст: «Справа N. …» і поле
«Ваша резолютивна частина:»; у тексті з чату поля може не бути, тоді відповідь — усе після «Справа N».
Коди виходу: 0 — гаразд; 1 — perevirka знайшла підказку або прогалину; 2 — бракує даних.
Межі. Рівність 15/15 — лише загалом: у групі співвідношення випадкове. Назви шукаються в лапках після форми («ТОВ «…»»), фізичних осіб реєстр
знеособлює; підказку в самих обставинах («позивач пропустив строк») скрипт не помітить. Перевірка на підказки — за словами.
"""
import argparse, csv, io, os, random, re, sys, tarfile, zipfile
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apeliatsiia_kolehii import katehoriia  # noqa: E402
from motyvy_vytiah import NORMA, abzatsy  # noqa: E402
from perevirka_posylan import kliuch_porivniannia, spravy  # noqa: E402
from zaholovky_akta import pochatok_rez  # noqa: E402

VERSIIA = '1.0'
SKAS = ('скасовано: нове рішення', 'скасовано частково')
POLIA = 'nomer hrupa kartka sprava data_koas doc_koas data_shaas doc_shaas rezultat skarzhnyk'.split()
HRUPY = {'Пенсії військових і прирівняних осіб': 'Військові пенсії', 'Чорнобильці': 'Цивільні пенсії й соціальний захист',
         'Пенсійне страхування': 'Цивільні пенсії й соціальний захист', 'Соціальний захист': 'Цивільні пенсії й соціальний захист',
         'Податкові накладні': 'Податки й митниця', 'Податковий борг і арешт коштів': 'Податки й митниця', 'Митниця': 'Податки й митниця',
         'Податки (ППР, контроль)': 'Податки й митниця', 'Публічна служба: звільнення': 'Публічна й військова служба',
         'Публічна і військова служба: проходження': 'Публічна й військова служба', 'Мобілізація, військовий облік': 'Публічна й військова служба'}
RESHTA = 'Інші спори'
STOVPTSI = ('case', 'cause_num', 'sprava', 'case_number', 'Справа', 'Справа №')
POSYL = re.compile(r'reyestr\.court\.gov\.ua/(?:Review/|\?reg_numb=)(\d+)', re.I)
FORMA = r'(?:ТОВ|ТзОВ|ПП|ФГ|СФГ|ПрАТ|ПАТ|АТ|ДП|КП|КНП|ТДВ|товариств\w+ з обмеженою відповідальністю|підприємств\w+|акціонерн\w+ товариств\w+|господарств\w+)'
NAZVA = re.compile(FORMA + r'\s*[«"“„]([^«»"“”„]{3,80})[»"”“]', re.I)
PIDKAZKY = re.compile(r'апеляційн\w+ (?:суд\w* (?:вказа|зазнач|встанов|дійш|не погод)|скарг)|ШААС (?:скасува|змінив|залишив|вказав)|помилков\w+ висновк\w+ суду|рішення (?:суду )?(?:скасовано|залишено без змін)'
                      r'|суд першої інстанції (?:помил|не врах|не з.ясув|правильно)', re.I)
ZAHOL = re.compile(r'^\W{0,6}Справа\s*(?:№\s*)?(\d{1,3})(?![\d/])\s*[.:–—-]?', re.I)
POLE = re.compile(r'ваша\s+резолютивна\s+частина\W*', re.I)


class Nemaie(Exception):
    """Бракує вхідних даних."""


def chyt(shliakh):
    csv.field_size_limit(10 ** 9)
    if not os.path.isfile(shliakh):
        raise Nemaie(f'немає файла {shliakh}')
    with open(shliakh, encoding='utf-8-sig', newline='') as f:
        r = csv.DictReader(f, delimiter='\t')
        return list(r), list(r.fieldnames or [])


def pysh(shliakh, riadky, polia):
    with open(shliakh, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=polia, delimiter='\t', extrasaction='ignore')
        w.writeheader()
        w.writerows(riadky)


def tekst(teka, i):
    p = os.path.join(teka, f'{i}.txt')
    if not str(i).isdigit() or not os.path.isfile(p):
        raise Nemaie(f'немає тексту {i}.txt у теці {teka}')
    with open(p, encoding='utf-8', errors='replace') as f:
        return f.read()


def abzatsy_faila(shliakh):
    """Абзаци документа: DOCX (і з таблиць), XLSX, решта — рядки тексту."""
    if not os.path.isfile(shliakh):
        raise Nemaie(f'немає файла {shliakh}')
    if shliakh.lower().endswith(('.docx', '.xlsx')):
        out = []
        with zipfile.ZipFile(shliakh) as z:
            for n in sorted(z.namelist(), key=lambda n: n == 'word/document.xml'):     # текст документа — останнім: виноски й посилання не стають відповіддю
                if re.fullmatch(r'word/(?:document|footnotes|endnotes|comments|header\d*|footer\d*)\.xml|xl/sharedStrings\.xml|xl/worksheets/[^/]+\.xml|(?:word|xl/worksheets)/_rels/.*\.rels', n):
                    x = z.read(n).decode('utf-8', 'replace')
                    if n.endswith('.rels'):
                        out += re.findall(r'Target="(https?:[^"]+)"', x)
                        continue
                    x = re.sub(r'<w:(?:br|tab|cr)\b[^>]*>', ' ', x)
                    for q in re.split(r'</w:p>|</si>|</is>|</v>', x):       # заголовок Word → «# …»: за ним видно, де закінчується відповідь
                        q, zah = re.sub(r'<[^>]+>', '', q).strip(), re.search(r'<w:pStyle w:val="(?:Heading|Title|Заголовок|\d)|<w:outlineLvl w:val="[0-8]"', q)
                        out.append(('# ' if zah and q else '') + q)
        zamina = (('&lt;', '<'), ('&gt;', '>'), ('&quot;', '"'), ('&apos;', "'"), ('&#39;', "'"), ('&amp;', '&'))
        for a, b in zamina:
            out = [p.replace(a, b) for p in out]
    else:
        with open(shliakh, encoding='utf-8-sig', errors='replace') as f:
            out = f.read().split('\n')
    return [p for p in (re.sub(r'\s+', ' ', p).strip() for p in out) if p]


# ---------- ключ ----------
def z_arkhivu(shliakh):
    """{ім'я в архіві: байти} — читається в пам'яті, на диск нічого не розпаковується."""
    with tarfile.open(shliakh) as t:
        return {m.name: t.extractfile(m).read() for m in t.getmembers() if m.isfile()}


def kliuch(shliakh):
    if not os.path.isfile(shliakh):
        raise Nemaie(f'немає файла ключа {shliakh}')
    if tarfile.is_tarfile(shliakh):
        v = [b for n, b in z_arkhivu(shliakh).items() if n.rsplit('/', 1)[-1] == 'kliuch.tsv']
        if not v:
            raise Nemaie(f'{shliakh}: в архіві немає kliuch.tsv')
        rr = list(csv.DictReader(io.StringIO(v[0].decode('utf-8-sig')), delimiter='\t'))
    else:
        rr = chyt(shliakh)[0]
    if not rr or not {'nomer', 'sprava', 'doc_shaas'} <= set(rr[0]):
        raise Nemaie(f'{shliakh}: це не ключ — немає рядків або стовпців nomer, sprava, doc_shaas')
    return rr


def spravy_kliuchiv(shliakhy):
    return {kliuch_porivniannia(r['sprava']) for s in shliakhy or [] for r in kliuch(s)}


# ---------- добір ----------
def nazvani(shliakhy):
    out = set()
    for s in shliakhy or []:
        if not os.path.exists(s):
            raise Nemaie(f'--vyluchyty: немає {s}')
        faily = [os.path.join(d, f) for d, _, ff in os.walk(s) for f in ff] if os.path.isdir(s) else [s]
        for f in faily:
            if f.lower().endswith(('.docx', '.xlsx', '.tsv', '.csv', '.md', '.txt')):
                out |= {kliuch_porivniannia(n) for p in abzatsy_faila(f) for n in spravy(p)}
    return out


def k_dobir(a):
    if a.n < 2 or a.n % 2:
        raise Nemaie('--n має бути парним числом: половина без змін, половина скасовано')
    kr, vykl = {}, nazvani(a.vyluchyty) | spravy_kliuchiv(a.kliuch)
    for f in a.vkhid:
        for r in chyt(f)[0]:
            if r.get('sud') != a.sud or r.get('akt') != 'рішення' or not a.z < r['date'] <= a.do:
                continue
            k = (r['case'], r['d1'])
            if k not in kr or int(r['len']) > int(kr[k]['len']):
                kr[k] = r
    skilky, lich, ramena = Counter(c for c, _ in kr), Counter(), {True: defaultdict(list), False: defaultdict(list)}
    rnd = random.Random(a.seed)
    for k in sorted(kr):
        r = kr[k]
        if r['out'] != 'без змін' and r['out'] not in SKAS:
            lich['інший результат'] += 1
        elif skilky[r['case']] > 1:
            lich['кілька переглядів'] += 1
        elif kliuch_porivniannia(r['case']) in vykl:
            lich['уже названі'] += 1
        else:
            ramena[r['out'] in SKAS][HRUPY.get(katehoriia(r['cat']), RESHTA)].append(r)
    out, pol = [], a.n // 2
    for ramo, hr in ramena.items():
        if sum(map(len, hr.values())) < pol:
            raise Nemaie(f'придатних справ замало: треба по {pol} кожного виду — розширити період або зменшити --n')
        for v in hr.values():
            rnd.shuffle(v)
        mezha, uziato, osn = pol // max(1, len(hr)) + 2, Counter(), 0
        while osn < pol:                                       # група — випадкова, але жодна не забирає вибірки
            vilni = [h for h in sorted(hr) if hr[h] and uziato[h] < mezha]
            if not vilni:
                mezha += 1
                continue
            h = rnd.choice(vilni)
            out.append(dict(hr[h].pop(), hrupa=h, stan='основна'))
            uziato[h] += 1
            osn += 1
        for h in sorted(hr):
            out += [dict(r, hrupa=h, stan='резерв') for r in hr[h][:a.rezerv]]
    os.makedirs(os.path.join(a.teka, 'zakryto'), exist_ok=True)
    rnd.shuffle(out)
    pysh(os.path.join(a.teka, 'zakryto', 'vidibrani.tsv'), out, 'stan hrupa case d1 doc_id date out ap'.split())
    with open(os.path.join(a.teka, 'spravy.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(sorted(r['case'] for r in out)) + '\n')
    print(f"переглядів за період {len(kr)}; не взято: " + (', '.join(f'{k} — {v}' for k, v in sorted(lich.items())) or 'немає')
          + f"; основних {a.n}, у резерві {len(out) - a.n}")
    return 0


def k_zviazaty(a):
    rr = chyt(os.path.join(a.teka, 'zakryto', 'vidibrani.tsv'))[0]
    koas, polia = chyt(a.koas)
    za = defaultdict(list)
    for k in koas:
        za[kliuch_porivniannia(k['cause_num']), k['adjudication_date'][:10]].append(k)
    je = lambda r: za.get((kliuch_porivniannia(r['case']), r['d1']))
    rez, vybrani, zamin = [r for r in rr if r['stan'] == 'резерв' and je(r)], [], 0
    for r in (x for x in rr if x['stan'] == 'основна'):
        if not je(r):
            ramo = [x for x in rez if (x['out'] in SKAS) == (r['out'] in SKAS)]
            zam = next((x for x in ramo if x['hrupa'] == r['hrupa']), ramo[0] if ramo else None)
            if zam is None:
                raise Nemaie('бракує рішень першої інстанції, а резерву немає: повторити dobir з більшим --rezerv')
            rez.remove(zam)
            r, zamin = zam, zamin + 1
        vybrani.append(r)
    poriadok = {h: i for i, h in enumerate(dict.fromkeys(list(HRUPY.values()) + [RESHTA]))}
    vybrani.sort(key=lambda r: poriadok[r['hrupa']])           # у групі порядок лишається випадковим: vidibrani.tsv перемішано
    kl = [dict(nomer=i, hrupa=r['hrupa'], kartka='', sprava=r['case'], data_koas=r['d1'], doc_koas=je(r)[-1]['doc_id'],
               data_shaas=r['date'], doc_shaas=r['doc_id'], rezultat=r['out'], skarzhnyk=r['ap']) for i, r in enumerate(vybrani, 1)]
    pysh(os.path.join(a.teka, 'zakryto', 'kliuch.tsv'), kl, POLIA)
    ids = {k['doc_koas'] for k in kl}
    pysh(os.path.join(a.teka, 'koas_sel.tsv'), [k for k in koas if k['doc_id'] in ids], polia)
    print(f'справ {len(kl)}, замінено з резерву {zamin}; за групами: ' + ', '.join(f'{h} — {n}' for h, n in Counter(k['hrupa'] for k in kl).items()))
    return 0


# ---------- витяги для складання обставин ----------
def hramy(s, n=5):
    w = re.findall(r'[\w№/.]+', s.lower())
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def bez_rez(t):
    r = pochatok_rez(t)
    return t[:r[0]] if r else t


def rez(t):
    r = pochatok_rez(t)
    return abzatsy(t[r[0]:]) if r else ['(резолютивної частини не виокремлено — відкрити текст)']


def novi_abzatsy(koas, apel, porih=0.45):
    """Абзаци постанови, яких немає в рішенні: спільних п'ятислівних рядів менше ніж porih."""
    osn, out = set().union(*map(hramy, abzatsy(koas))), []
    for p in abzatsy(bez_rez(apel)):
        g = hramy(p)
        if len(g) >= 4 and not NORMA.match(p) and len(g & osn) / len(g) < porih:
            out.append(p)
    return out


def k_vytiahy(a):
    kl = kliuch(os.path.join(a.teka, 'zakryto', 'kliuch.tsv'))
    teka = os.path.join(a.teka, 'zakryto', 'vytiahy')
    os.makedirs(teka, exist_ok=True)
    for r in kl:
        k, s = tekst(a.koas_teksty, r['doc_koas']), tekst(a.apel_teksty, r['doc_shaas'])
        with open(os.path.join(teka, f"{int(r['nomer']):02d}.md"), 'w', encoding='utf-8') as f:
            f.write(f"# Справа {r['nomer']} — {r['hrupa']}\n\nРішення суду — {r['data_koas']}. Другий розділ може видати результат: брати з нього лише факти, без позначки.\n\n"
                    '## Рішення суду без резолютивної частини\n\n' + '\n\n'.join(p for p in abzatsy(bez_rez(k)) if not NORMA.match(p))
                    + '\n\n## Абзаци постанови, яких немає в рішенні\n\n' + '\n\n'.join(novi_abzatsy(k, s)) + '\n')
    print(f'витягів {len(kl)}: {teka}')
    return 0


# ---------- перевірка й порівняння ----------
def vidpovidi(abz, hrupy=()):
    """({№: відповідь}, {№ усіх справ}, {№ справ з полем}). Відповідь — після поля до наступної справи, заголовка чи назви групи."""
    zahol = [bool(re.match(r'#+\s', p)) for p in abz]
    abz = [re.sub(r'^#+\s*|\*\*', '', p) for p in abz]
    hrupy = {*hrupy, *HRUPY.values(), RESHTA}
    ie_pole, out, usi, polia, n, pyshe = any(POLE.search(p) for p in abz), defaultdict(list), set(), set(), None, False
    for p, h in zip(abz, zahol):
        z = ZAHOL.match(p)
        if z:
            n, pyshe = int(z[1]), not ie_pole
            usi.add(n)
            p = p[z.end():] if not ie_pole else ''
        elif n and ie_pole and POLE.search(p):
            polia.add(n)
            pyshe, p = True, p[POLE.search(p).end():]
        elif h or p in hrupy:
            pyshe = False
        if pyshe and n and re.search(r'\w', p):
            out[n].append(p.strip())
    return {k: '\n\n'.join(v) for k, v in out.items()}, usi, polia


def k_perevirka(a):
    abz, vady, uvaha = abzatsy_faila(a.dokument), [], []
    kl = [r for s in a.kliuch for r in kliuch(s)]
    taiemni = {kliuch_porivniannia(r['sprava']) for r in kl}
    docs = {r[p] for r in kl for p in ('doc_koas', 'doc_shaas') if r.get(p)}
    for p in abz:
        for s in spravy(p):
            if kliuch_porivniannia(s) in taiemni:
                vady.append(f'номер справи випробування {s}: «{p[:80]}…»')
        vady += [f'посилання на документ справи випробування: {d}' for d in POSYL.findall(p) if d in docs]
    if a.koas_teksty:
        nyzom = '\n'.join(abz).lower()
        nazvy = {m[1].strip() for r in kl for m in NAZVA.finditer(tekst(a.koas_teksty, r['doc_koas']))}
        vady += [f'назва юридичної особи «{n}»' for n in sorted(nazvy) if re.search(r'(?<!\w)' + re.escape(n.lower()) + r'(?!\w)', nyzom)]
    if a.kartky:
        _, usi, polia = vidpovidi(abz)
        treba = {int(r['nomer']) for r in kl}
        vady += [f'немає справи {n}' for n in sorted(treba - usi)] + [f'справа {n}: немає поля для відповіді' for n in sorted((treba & usi) - polia)]
        n = None
        for p in abz:
            z = ZAHOL.match(re.sub(r'^#+\s*|\*\*', '', p))
            n = int(z[1]) if z else n
            m = PIDKAZKY.search(p) if n else None
            if m:
                uvaha.append(f'увага, справа {n}: перевірити слова «{m[0]}»')
    print('\n'.join((vady or [f'підказок не знайдено (справ у ключі {len(kl)})']) + uvaha))
    return 1 if vady else 0


def k_porivniannia(a):
    kl, mapa = kliuch(a.kliuch), z_arkhivu(a.kliuch) if tarfile.is_tarfile(a.kliuch) else {}
    if not mapa:
        raise Nemaie('для порівняння потрібен архів ключа (.tar.xz) з текстами')
    vidp, _, _ = vidpovidi(abzatsy_faila(a.dokument), {r.get('hrupa') for r in kl})
    chuzhi = sorted(set(vidp) - {int(r['nomer']) for r in kl})
    if chuzhi:
        raise Nemaie(f'у документі є справи, яких немає в ключі: {chuzhi}')

    def zi(doc):
        b = next((b for n, b in mapa.items() if re.search(rf'(?<!\d){doc}\.txt$', n)), None)
        return rez(b.decode('utf-8', 'replace')) if b else ['(тексту в архіві немає)']
    hotovi = [r for r in kl if int(r['nomer']) in vidp]
    out = [f'# Порівняння: {len(hotovi)} із {len(kl)} справ', '', 'Решти справ тут немає: відповіді ще не написано.']
    u = 'https://reyestr.court.gov.ua/Review/'
    for r in hotovi:
        out += ['', f"## Справа {r['nomer']} — № {r['sprava']}", f"Апеляція {r['data_shaas']}: **{r['rezultat']}** ({u}{r['doc_shaas']}); рішення суду {r['data_koas']} ({u}{r['doc_koas']})",
                '', '### Відповідь', '', vidp[int(r['nomer'])], '', '### Суд першої інстанції', '', '\n\n'.join(zi(r['doc_koas'])), '', '### Апеляція', '', '\n\n'.join(zi(r['doc_shaas']))]
    with open(a.out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')
    print(f'з відповіддю — {len(hotovi)}, без відповіді — {len(kl) - len(hotovi)}: {a.out}')
    return 0


def k_arkhiv(a):
    kl = kliuch(os.path.join(a.teka, 'zakryto', 'kliuch.tsv'))
    readme = (f"# Випробування наосліп: КЛЮЧ. Автор: В'ячеслав Плескач\n\nУВАГА: тут результати апеляції. Не відкривати до порівняння.\n\n- kliuch.tsv — № справи в документі → № справи, документи, результат\n"
              f"- koas/, shaas/ — тексти рішень і постанов з ЄДРСР\n\nСправ {len(kl)}; постанови апеляції {min(r['data_shaas'] for r in kl)} – {max(r['data_shaas'] for r in kl)}. vyprobuvannia_naoslip.py {VERSIIA}\n")
    with open(os.path.join(a.teka, 'zakryto', 'kliuch.tsv'), 'rb') as f:
        chleny = [('kliuch.tsv', f.read()), ('README.md', readme.encode())]
    for r in kl:
        for t, teka, p in (('koas', a.koas_teksty, 'doc_koas'), ('shaas', a.apel_teksty, 'doc_shaas')):
            chleny.append((f"{t}/{int(r['nomer']):02d}_{r[p]}.txt", tekst(teka, r[p]).encode()))
    if os.path.exists(a.out):
        raise Nemaie(f'{a.out} уже є — наявного ключа не перезаписувати')
    with tarfile.open(a.out, 'w:xz') as t:
        for n, b in chleny:
            i = tarfile.TarInfo('kliuch/' + n)
            i.size = len(b)
            t.addfile(i, io.BytesIO(b))
    print(f'{a.out}: справ {len(kl)}')
    return 0


def k_skhovaty(a):
    tai = spravy_kliuchiv(a.kliuch)
    for f in a.vkhid:
        povna = re.sub(r'(\.[^./\\]+)?$', r'.povna\1', f, count=1)
        rr, polia = chyt(povna if os.path.isfile(povna) else f)     # повторний запуск — знову від повної копії
        st = next((s for s in STOVPTSI if s in polia), None)
        if st is None:
            raise Nemaie(f"{f}: немає стовпця з номером справи ({', '.join(STOVPTSI)})")
        lyshyty = [r for r in rr if not {kliuch_porivniannia(x) for x in (spravy(r[st]) or [r[st]]) if x} & tai]
        if not os.path.isfile(povna):
            os.replace(f, povna)
        pysh(f, lyshyty, polia)
        print(f'{f}: приховано рядків {len(rr) - len(lyshyty)}, лишилося {len(lyshyty)}')
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description='Справи для випробування наосліп')
    p.add_argument('--version', action='version', version=VERSIIA)
    s = p.add_subparsers(dest='komanda', required=True)

    def kom(nazva, f, *arg):
        k = s.add_parser(nazva)
        k.set_defaults(f=f)
        for n, d in arg:
            k.add_argument(n, **d)
    tr = dict(required=True)
    teka, kt, at = ('--teka', dict(default='vn')), ('--koas-teksty', tr), ('--apel-teksty', tr)
    bahato = dict(nargs='+', required=True)
    kom('dobir', k_dobir, ('--in', dict(bahato, dest='vkhid')), ('--z', tr), ('--do', dict(default='9999')), ('--n', dict(type=int, default=30)), ('--seed', dict(type=int, required=True)),
        ('--sud', dict(default='Київський')), ('--rezerv', dict(type=int, default=5)), ('--vyluchyty', dict(nargs='*')), ('--kliuch', dict(nargs='*')), teka)
    kom('zviazaty', k_zviazaty, teka, ('--koas', tr))
    kom('vytiahy', k_vytiahy, teka, kt, at)
    kom('perevirka', k_perevirka, ('--dokument', tr), ('--kliuch', bahato), ('--koas-teksty', {}), ('--kartky', dict(action='store_true')))
    kom('arkhiv', k_arkhiv, teka, kt, at, ('--out', tr))
    kom('porivniannia', k_porivniannia, ('--dokument', tr), ('--kliuch', tr), ('--out', tr))
    kom('skhovaty', k_skhovaty, ('--kliuch', bahato), ('--in', dict(bahato, dest='vkhid')))
    a = p.parse_args(argv)
    try:
        return a.f(a)
    except (Nemaie, tarfile.TarError, zipfile.BadZipFile) as e:
        print('ЗУПИНКА:', e, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
