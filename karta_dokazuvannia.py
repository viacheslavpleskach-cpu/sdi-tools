#!/usr/bin/env python3
"""karta_dokazuvannia.py — що встановити й витребувати в ухвалі про відкриття провадження (адмінсуд). Версія 1.0 (26.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 470 (аналіз КОАС, напрям 17). Привід: лише в 31 % випадкових ухвал КОАС про відкриття
(188 із 600 за 2025–2026 роки) названо конкретні документи, а неповно з'ясовані обставини дають близько 24 % скасувань.

  python3 -I karta_dokazuvannia.py perelik
        24 картки: номер, тип спору, скелети рішень зведеного довідника
  python3 -I karta_dokazuvannia.py punkt --kartka 4[,2] [--bez 4.3,2.5] [--bez-peredchasnosti] [--docx zahotovka.docx]
        текст для ухвали: обставини (мотиви), перелік документів (п. 6 шаблону 1), запитання сторонам; кілька карток об'єднуються без
        повторів; --bez вилучає обставини («картка.номер») разом з їхніми документами
  python3 -I karta_dokazuvannia.py zvirka --dokument karta.docx
        чи збігаються картки й обставини з документом «КОАС: карта доказування» (експорт у DOCX); код 1 — є розбіжності

Дані — Карта_доказування.csv (обставини дослівно з документа, документи й запитання — у формі, придатній для ухвали). Після зміни
документа виконати zvirka й виправити CSV.

Кого про що просити. Документи витребовують у суб'єкта владних повноважень (ч. 2, 4 ст. 77, ст. 80 КАС); іншій стороні лише пропонують
подати (ч. 4 ст. 77): у громадянина у спорі з органом не можна витребувати доказів, крім тих, що підтверджують порушення його права
(ч. 5 ст. 77). У картках 10 і 22 орган — позивач.

Межі. Заготовка, а не готова ухвала: у квадратних дужках — дані справи, зайве прибрати. Які докази потрібні, вирішує суддя (ст. 16 Кодексу
суддівської етики). Матеріалів справи скрипт не приймає. Норми — за КАС у редакції від 23.10.2026.
Коди виходу: 0 — зроблено, 1 — розбіжності (zvirka), 2 — помилка вхідних даних.
"""
import argparse, collections, csv, os, re, sys

VERSIIA = '1.0'
TUT = os.path.dirname(os.path.abspath(__file__))
DANI = os.path.join(TUT, 'Карта_доказування.csv')
POSYLANNIA = 'https://claude.ai/artifact/Ldz7GPXLM15cd4D2dGdJND'
STOVPTSI = ['kartka', 'nazva', 'skelety', 'orhan', 'vyd', 'n', 'tekst', 'vid_orhanu', 'vid_inshoi', 'pereviriaie_sud']
VYDY = ('обставина', 'питання органу', 'питання іншій стороні', 'передчасна вимога')
VIDMINKY = {'відповідач': ('[відповідач]', '[позивач]'), 'позивач': ('[позивач]', '[відповідач]')}


class Pomylka(Exception):
    """Хибні вхідні дані."""


def kartky(shliakh=DANI):
    """→ {номер: {'nazva', 'skelety', 'orhan', 'обставина': [рядки], …}}."""
    if not os.path.isfile(shliakh):
        raise Pomylka(f'немає файла {shliakh}')
    rez = {}
    with open(shliakh, encoding='utf-8-sig', newline='') as f:
        r = csv.DictReader(f, delimiter=';')
        if r.fieldnames != STOVPTSI:
            raise Pomylka(f'{os.path.basename(shliakh)}: стовпці не ті, що очікуються')
        for x in r:
            k = rez.setdefault(int(x['kartka']), {'nazva': x['nazva'], 'skelety': x['skelety'], 'orhan': x['orhan'], **{v: [] for v in VYDY}})
            if x['vyd'] not in VYDY or x['orhan'] not in VIDMINKY:
                raise Pomylka(f"картка {x['kartka']}: невідоме значення «{x['vyd']}» / «{x['orhan']}»")
            k[x['vyd']].append(x)
    return rez


def mala(s):
    """Перша літера — мала, крім абревіатур і власних назв із двома великими літерами."""
    return s if len(s) > 1 and s[1].isupper() else s[:1].lower() + s[1:]


def perelik_tekst(elementy):
    return elementy[0] if len(elementy) == 1 else '; '.join(f'{i}) {x}' for i, x in enumerate(elementy, 1))


def dodaty(perelik, x):
    """Додати без повтору (регістр не враховується)."""
    if x and x.lower() not in {y.lower() for y in perelik}:
        perelik.append(x)


def skladty(karty, nomery, bez=(), peredchasnist=True):
    """→ {'obstavyny', 'dokumenty', 'povidomyty', 'zaproponuvaty', 'zapytaty', 'peredchasni', 'sud', 'orhan'}."""
    nemaie = [n for n in nomery if n not in karty]
    if nemaie or not nomery:
        raise Pomylka(f"немає картки {', '.join(map(str, nemaie)) or '(не вказано)'}; перелік — команда perelik")
    storony = {karty[n]['orhan'] for n in nomery}
    if len(storony) > 1:
        raise Pomylka('картки, де орган — позивач (10, 22), не можна об’єднати з рештою: документи просять у різних сторін')
    ye = {f"{n}.{x['n']}" for n in nomery for x in karty[n]['обставина']}
    zaivi = sorted(set(bez) - ye)
    if zaivi:
        raise Pomylka(f"--bez: немає обставини {', '.join(zaivi)}")
    r = {k: [] for k in ('obstavyny', 'dokumenty', 'povidomyty', 'zaproponuvaty', 'zapytaty', 'peredchasni', 'sud')}
    r['orhan'] = storony.pop()
    for n in nomery:
        for x in karty[n]['обставина']:
            if f"{n}.{x['n']}" in bez:
                continue
            dodaty(r['obstavyny'], mala(x['tekst']))
            dodaty(r['dokumenty'], x['vid_orhanu'])
            dodaty(r['zaproponuvaty'], x['vid_inshoi'])
            dodaty(r['sud'], x['pereviriaie_sud'])
        for vyd, kudy in (('питання органу', 'povidomyty'), ('питання іншій стороні', 'zapytaty'), ('передчасна вимога', 'peredchasni')):
            if vyd == 'передчасна вимога' and not peredchasnist:
                continue
            for x in karty[n][vyd]:
                dodaty(r[kudy], x['tekst'])
    if not r['obstavyny']:
        raise Pomylka('--bez вилучив усі обставини')
    return r


def abzatsy(r):
    """→ [(заголовок, текст)] — готові абзаци для ухвали; останній — підказки судді, не для ухвали."""
    orhan, insha = VIDMINKY[r['orhan']]
    out = []
    motyvy = f"Щоб вирішити спір, суд має встановити {'таку обставину' if len(r['obstavyny']) == 1 else 'такі обставини'}: {perelik_tekst(r['obstavyny'])}."
    if r['dokumenty']:
        motyvy += (f" Документи, які їх підтверджують, є у {orhan}, тому суд витребує їх (частина четверта статті 9, частина четверта "
                   "статті 77, стаття 80 КАС України).")
    out.append(('У мотиви', motyvy))
    strok = 'у строк для відзиву' if r['orhan'] == 'відповідач' else 'протягом [строк] з дня вручення ухвали'
    if r['dokumenty']:
        out.append(('Пункт 6 шаблону 1', f"Витребувати від {orhan} належно засвідчені копії таких документів: {perelik_tekst(r['dokumenty'])}. "
                    f"Подати їх {strok}. Про неможливість подати доказ повідомити суд із зазначенням причин протягом п’яти днів з дня вручення "
                    "ухвали. Наслідки неподання визначають частини восьма і дев’ята статті 80 КАС України."))
    if r['povidomyty']:
        out.append(('Окремий пункт: запитання органу', f"Зобов’язати {orhan} {strok} письмово повідомити: {perelik_tekst(r['povidomyty'])}."))
    prop = []
    if r['zaproponuvaty']:
        prop.append(f"подати, якщо їх ще не додано до справи: {perelik_tekst(r['zaproponuvaty'])}")
    if r['zapytaty']:
        prop.append(f"письмово повідомити: {perelik_tekst(r['zapytaty'])}")
    if r['peredchasni']:
        vym = [f'про {x}' for x in r['peredchasni']]
        prop.append('пояснити й підтвердити доказами, якою дією або бездіяльністю вже порушено право щодо '
                    + ('вимоги ' if len(vym) == 1 else 'таких вимог: ') + perelik_tekst(vym))
    if prop:
        out.append(('Окремий пункт: інша сторона', f"Запропонувати {insha} протягом [строк] з дня вручення ухвали " + '; '.join(prop) + '.'))
    pidkazky = ['прибрати обставини й документи, яких справа не стосується, і ті, що вже додано до позову']
    if r['peredchasni']:
        pidkazky.append('речення про вже порушене право лишити, тільки якщо в позові є така вимога')
    if r['sud']:
        pidkazky.append('перевірити самому: ' + '; '.join(r['sud']))
    pidkazky.append('перевірити в реєстрі судових рішень, чи не вирішено той самий спір раніше')
    out.append(('Не для ухвали', '; '.join(pidkazky)[:1].upper() + '; '.join(pidkazky)[1:] + '.'))
    return out


def u_docx(shliakh, zaholovok, chastyny):
    import docx
    from docx.shared import Pt
    d = docx.Document()
    d.styles['Normal'].font.name, d.styles['Normal'].font.size = 'Times New Roman', Pt(12)
    d.core_properties.author = d.core_properties.last_modified_by = 'В\'ячеслав Плескач'
    d.core_properties.title = 'Заготовка для ухвали про відкриття провадження'
    d.core_properties.comments = ''
    d.add_paragraph().add_run(zaholovok).bold = True
    for z, t in chastyny:
        d.add_paragraph().add_run(z).bold = True
        d.add_paragraph(t)
    d.save(shliakh)


# ---------------------------------------------------------------- звірка з документом
def rivno(s):
    return re.sub(r'\s+', ' ', re.sub(r"[’'`ʼ]", '’', s or '')).strip().lower()


def z_dokumenta(shliakh):
    """→ {номер: (назва, [обставини])}: заголовки «N. Назва (П2)» і перший стовпець таблиць «Що встановити»."""
    import docx
    try:
        d = docx.Document(shliakh)
    except Exception as e:
        raise Pomylka(f'{shliakh}: не читається як DOCX ({type(e).__name__})')
    abz = {p._p: p for p in d.paragraphs}
    tab = {t._tbl: t for t in d.tables}
    rez, k = {}, None
    for el in d.element.body:
        if el in abz:
            p = abz[el]
            if p.style.name.startswith('Heading'):
                m = re.match(r'\s*(\d+)\.\s+(.+?)\s*(?:\([ПТСШ]\d+(?:,\s*[ПТСШ]\d+)*\))?\s*$', p.text)
                k = int(m[1]) if m else None
                if m:
                    rez[k] = (m[2], [])
        elif el in tab and k is not None and tab[el].rows[0].cells[0].text.strip() == 'Що встановити':
            rez[k][1].extend(r.cells[0].text.strip() for r in tab[el].rows[1:])
    return rez


def rozbizhnosti(karty, dok):
    out = []
    for n in sorted(set(karty) | set(dok)):
        if n not in dok:
            out.append(f'картка {n}: у документі немає')
        elif n not in karty:
            out.append(f'картка {n} «{dok[n][0]}»: немає в CSV')
        else:
            if rivno(karty[n]['nazva']) != rivno(dok[n][0]):
                out.append(f"картка {n}: назва в CSV «{karty[n]['nazva']}», у документі «{dok[n][0]}»")
            a = collections.Counter(rivno(x['tekst']) for x in karty[n]['обставина'])
            b = collections.Counter(map(rivno, dok[n][1]))
            out += [f'картка {n}: у документі немає обставини «{x}»' for x in (a - b)] + [f'картка {n}: у CSV немає обставини «{x}»' for x in (b - a)]
    return out


# ---------------------------------------------------------------- команди
def k_perelik(a):
    for n, k in sorted(kartky(a.dani).items()):
        print(f"{n:>2}  {k['nazva']}" + (f" ({k['skelety']})" if k['skelety'] else '') + ('  [орган — позивач]' if k['orhan'] == 'позивач' else '')
              + f"  обставин: {len(k['обставина'])}")
    return 0


def k_punkt(a):
    karty = kartky(a.dani)
    r = skladty(karty, a.kartka, a.bez, not a.bez_peredchasnosti)
    zah = 'Заготовка за картою доказування: ' + '; '.join(f"{n}. {karty[n]['nazva']}" for n in a.kartka)
    ch = abzatsy(r)
    print(zah)
    for z, t in ch:
        print(f'\n[{z}]\n{t}')
    print(f'\nПриклади помилок і пояснення — {POSYLANNIA}')
    if a.docx:
        u_docx(a.docx, zah, ch)
        print('збережено:', a.docx)
    return 0


def k_zvirka(a):
    dok = z_dokumenta(a.dokument)
    if not dok:
        raise Pomylka(f'{a.dokument}: карток не знайдено — це не експорт карти доказування')
    karty = kartky(a.dani)
    out = rozbizhnosti(karty, dok)
    for x in out:
        print('РОЗБІЖНІСТЬ:', x)
    print(f"карток у документі: {len(dok)}, у CSV: {len(karty)}; обставин: {sum(len(v[1]) for v in dok.values())} і "
          f"{sum(len(k['обставина']) for k in karty.values())}; розбіжностей: {len(out)}")
    return 1 if out else 0


def nomery(s):
    try:
        return list(dict.fromkeys(int(x) for x in s.split(',')))
    except ValueError:
        raise argparse.ArgumentTypeError(f'«{s}»: потрібні номери карток через кому')


def main(argv=None):
    p = argparse.ArgumentParser(description='Обставини, документи й запитання для ухвали про відкриття провадження')
    p.add_argument('--version', action='version', version=VERSIIA)
    p.add_argument('--dani', default=DANI, help=argparse.SUPPRESS)
    s = p.add_subparsers(dest='komanda', required=True)
    s.add_parser('perelik', help='перелік карток').set_defaults(f=k_perelik)
    x = s.add_parser('punkt', help='текст для ухвали')
    x.add_argument('--kartka', type=nomery, required=True)
    x.add_argument('--bez', type=lambda v: [y.strip() for y in v.split(',') if y.strip()], default=[])
    x.add_argument('--bez-peredchasnosti', action='store_true')
    x.add_argument('--docx')
    x.set_defaults(f=k_punkt)
    x = s.add_parser('zvirka', help='звірити CSV з документом')
    x.add_argument('--dokument', required=True)
    x.set_defaults(f=k_zvirka)
    a = p.parse_args(argv)
    try:
        return a.f(a)
    except Pomylka as e:
        print('ЗУПИНКА:', e, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
