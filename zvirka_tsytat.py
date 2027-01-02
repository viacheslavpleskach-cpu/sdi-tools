#!/usr/bin/env python3
"""zvirka_tsytat.py — чи дослівно один документ цитує інший: фрагменти в лапках проти тексту джерела. Версія 1.0 (02.01.2027).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 605. Приклади: відповідь заявника цитує зауваження Уряду; висновок цитує скаргу чи
пояснення судді; проєкт рішення цитує висновок. Документів не змінює.

  python3 -I zvirka_tsytat.py --dokument vidpovid.pdf --dzherelo zauvazhennia.pdf [--min-sliv 4] [--out zvirka_tsytat]

  --dokument      документ із цитатами: DOCX, PDF з текстовим шаром, MD, TXT, HTML (можна кілька)
  --dzherelo      документ, який цитують (можна кілька); документ Claude спершу експортувати
  --min-sliv      найкоротша цитата, яку перевіряти (типово 4 слова)
  --zlyty-riadky  TXT, у якому абзац розбито на рядки по ширині сторінки (текст із PDF)

Цитата — текст у лапках «…», “…”, „…“, ‘…’, "…"; вкладені лапки — частина цитати. Пропуск («…», «...», «[…]») і вставка у квадратних
дужках ділять цитату на частини: частини мають стояти в джерелі в тому самому порядку, неподалік одна від одної.
Порівнюються літери й цифри слів: регістр, лапки, апострофи, тире, пробіли, розділові знаки й перенос слова не важать.

Що означає позначка:
  дослівно        цитата є в джерелі слово в слово;
  увага           цитата дослівна, але поруч із нею в документі названо пункт («§ 117», «пункт 5»), а в джерелі вона стоїть в іншому;
  РОЗБІЖНІСТЬ     у джерелі є майже такий самий текст (збігається не менше як 75 % слів цитати від п'яти слів), але слова різняться —
                  показано, які саме; якщо цитата з іншого документа, який джерело теж переказує, — зауваження немає;
  перевірити      у джерелі є схожий текст (збігається 60–75 % слів або цитата коротша за п'ять слів): можливо, цитата з іншого документа;
  не знайдено     схожого тексту в джерелі немає: цитата, найімовірніше, з іншого документа (це не помилка).
Назви в лапках (закон «Про …», “On …”, назва з великих літер) і «цитати», у яких менше --min-sliv слів без чисел, не перевіряються.
Пункт джерела — абзац, що починається з «12. » чи «12.Текст» (і наступні абзаци без номера); якщо таких абзаців менше п'яти, пункти не звіряються.

Чого НЕ перевіряє: переказ без лапок; чи правильно цитату приписано; цитати, коротші за --min-sliv; зміст цитат з інших документів.
Результат: <out>.md (звіт), <out>.tsv (рядок на кожну цитату) і той самий звіт у консолі.
"""
import argparse, bisect, csv, datetime as dt, difflib, os, re, sys, unicodedata

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)
from posylannia_espl import bloky, nomery_punktiv  # noqa: E402

VERSIIA = '1.0'
LAPKY = [re.compile(x, re.S) for x in (r'«((?:[^«»]|«[^«»]*»)*)»', r'“((?:[^“”]|“[^“”]*”)*)”', r'„([^„“”]*)[“”]', r'‘((?:[^‘’]|’(?=\w))*)’(?!\w)', r'(?<!\w)"([^"\n]{2,}?)"(?!\w)')]
PROPUSK = re.compile(r'\[[^\]\n]{0,80}\]|\(\s*(?:…|\.\.\.)\s*\)|…|\.\.\.')
SLOVO = re.compile(r"[^\W_]+(?:[’'ʼ][^\W_]+)*")
NOMER_ABZATSU = re.compile(r'\s*(\d{1,3})\.\s*(?=[^\d\s])')
STANY = ('РОЗБІЖНІСТЬ', 'увага', 'перевірити', 'не знайдено', 'дослівно')
VIKNO = 400                                                  # найбільша відстань (у словах) між частинами цитати з пропуском


def slova(t):
    """[(слово для порівняння, слово як у тексті, місце в тексті)]."""
    return [(unicodedata.normalize('NFKC', m[0]).casefold().replace('’', '').replace("'", '').replace('ʼ', ''), m[0], m.start()) for m in SLOVO.finditer(t or '')]


class Dzherelo:
    """Текст джерела як перелік слів із місцем (файл, абзац, пункт) кожного."""

    def __init__(self, faily, zlyty=False):
        self.norm, self.oryh, self.de, self.punkt = [], [], [], []
        nomerovanykh = 0
        for f in faily:
            punkt = None
            for b in bloky(f, zlyty):
                for t, _ in b['kl']:
                    m = NOMER_ABZATSU.match(t)
                    if m:
                        punkt, nomerovanykh = int(m[1]), nomerovanykh + 1
                    for n, o, _ in slova(t):
                        self.norm.append(n)
                        self.oryh.append(o)
                        self.de.append(f"{os.path.basename(f)}, {b['de']}")
                        self.punkt.append(punkt)
        self.ie_punkty = nomerovanykh >= 5
        self.zlyto = ''.join(self.norm)
        self.pochatky, k = [], 0                             # де в злитому рядку починається кожне слово
        for w in self.norm:
            self.pochatky.append(k)
            k += len(w)
        self.sm = difflib.SequenceMatcher(None, autojunk=False)
        self.sm.set_seq2(self.norm)

    def de_tochno(self, ss, vid=0, do=None):
        """Номери слів джерела, з яких починається дослівний збіг слів ss (порівняння без пробілів: перенос слова не заважає)."""
        x, out = ''.join(ss), []
        i = self.zlyto.find(x, self.pochatky[vid] if vid < len(self.pochatky) else len(self.zlyto))
        while i >= 0:
            k = bisect.bisect_right(self.pochatky, i) - 1
            if do is not None and k > do:
                break
            out.append(k)
            i = self.zlyto.find(x, i + 1)
        return out

    def kinets(self, k, ss):
        """Номер слова джерела одразу після збігу ss, що починається зі слова k."""
        return bisect.bisect_left(self.pochatky, self.pochatky[k] + len(''.join(ss)))

    def doslivno(self, chastyny):
        """Місця (номер першого слова) в джерелі, де частини цитати стоять дослівно й за порядком."""
        out = []
        for k in self.de_tochno(chastyny[0]):
            kin = self.kinets(k, chastyny[0])
            for ch in chastyny[1:]:
                dali = self.de_tochno(ch, kin, kin + VIKNO)
                if not dali:
                    break
                kin = self.kinets(dali[0], ch)
            else:
                out.append(k)
        return out

    def naiblyzhche(self, ss):
        """(частка слів цитати, що збіглися, номер першого слова місця в джерелі, [відмінності]) для найсхожішого місця."""
        if not self.norm or not ss:
            return 0.0, None, []
        self.sm.set_seq1(ss)
        a, b, n = self.sm.find_longest_match(0, len(ss), 0, len(self.norm))
        if n < 2:
            return 0.0, None, []
        zapas = max(3, len(ss) // 3)
        z, k = max(0, b - a - zapas), min(len(self.norm), b + len(ss) - a + zapas)
        op = [o for o in difflib.SequenceMatcher(None, ss, self.norm[z:k], autojunk=False).get_opcodes()]
        zbih = sum(i2 - i1 for t, i1, i2, _, _ in op if t == 'equal')
        rivni = [o for o in op if o[0] == 'equal']
        persh, ost = rivni[0], rivni[-1]
        vidm = []
        for t, i1, i2, j1, j2 in op:
            if t == 'equal' or (i1 == i2 and (j2 <= persh[3] or j1 >= ost[4])):   # зайві слова джерела до й після цитати — не відмінність
                continue
            dz = self.oryh[z + j1:z + j2]
            if i2 <= persh[1]:                               # початок цитати не збігся: із джерела — лише слова безпосередньо перед збігом
                dz = dz[-(i2 - i1 + 1):]
            elif i1 >= ost[2]:
                dz = dz[:i2 - i1 + 1]
            vidm.append((i1, i2, ' '.join(dz)))
        return zbih / len(ss), z + persh[3], vidm


def nazva(x):
    """Назва в лапках, а не цитата: «Про …», “On …” або більшість слів (довших за три літери) — з великої літери."""
    ss = [w for w in SLOVO.findall(x) if len(w) > 3 and not w[0].isdigit()]
    return bool(re.match(r'\s*(?:Про|On)\s', x)) or (len(ss) >= 2 and sum(w[0].isupper() for w in ss) / len(ss) >= 0.6)


def tsytaty(t, min_sliv):
    """Цитати тексту: [(початок, кінець, текст у лапках)] — лише зовнішні лапки, від min_sliv слів (без чисел), без назв."""
    zn = sorted(((m.start(), m.end(), m[1]) for r in LAPKY for m in r.finditer(t)), key=lambda x: (x[0], -x[1]))
    out, kin = [], -1
    for a, b, x in zn:
        if a >= kin:
            kin = b
            if sum(not w[0].isdigit() for w in SLOVO.findall(PROPUSK.sub(' ', x))) >= min_sliv and not nazva(x):
                out.append((a, b, x))
    return out


def _rechennia(t, a, b):
    """Слова того самого речення до цитати й після неї (там шукаємо «§ 117», «пункт 5»)."""
    pered = re.split(r'[.;!?]\s+(?=[A-ZА-ЯІЇЄҐ«“"(])', t[max(0, a - 200):a])[-1]
    pislia = re.split(r'(?<=[.;!?])\s+(?=[A-ZА-ЯІЇЄҐ«“"])|[«“„]', t[b:b + 200])[0]
    return pered, pislia


def zvirka(t, a, b, x, dzh):
    ch = [[n for n, _, _ in slova(c)] for c in PROPUSK.split(x)]
    ch = [c for c in ch if c]
    usi = [w for c in ch for w in c]
    o = dict(tsytata=re.sub(r'\s+', ' ', x).strip(), stan='', de_dzh='', punkt='', chastka='', prymitka='')
    mistsia = dzh.doslivno(ch) if ch else []
    if mistsia:
        pp = list(dict.fromkeys(dzh.punkt[k] for k in mistsia if dzh.punkt[k] is not None))
        o.update(stan='дослівно', de_dzh=dzh.de[mistsia[0]], punkt=', '.join(map(str, pp)), chastka='1.00')
        pered, pislia = _rechennia(t, a, b)
        nazvani = nomery_punktiv(pered) + nomery_punktiv(pislia)
        if dzh.ie_punkty and pp and nazvani and not set(pp) & set(nazvani):
            o.update(stan='увага', prymitka=f"у джерелі — пункт {', '.join(map(str, pp))}, поруч із цитатою названо {', '.join(map(str, nazvani[:6]))}")
        return o
    chastka, k, vidm = dzh.naiblyzhche(usi)
    o['chastka'] = f'{chastka:.2f}'
    if chastka < 0.6 or k is None:
        o['stan'] = 'не знайдено'
        return o
    tsyt = [w for c in PROPUSK.split(x) for _, w, _ in slova(c)]
    riznytsi = [f"«{' '.join(tsyt[i1:i2]) or '—'}» → у джерелі «{dz or '—'}»" for i1, i2, dz in vidm]
    o.update(stan='РОЗБІЖНІСТЬ' if chastka >= 0.75 and len(usi) >= 5 else 'перевірити', de_dzh=dzh.de[k], punkt=str(dzh.punkt[k]) if dzh.punkt[k] is not None else '', prymitka='; '.join(riznytsi[:8]) + (' …' if len(riznytsi) > 8 else ''))
    return o


def zvit(rr, dokumenty, dzherela):
    lich = {s: sum(r['stan'] == s for r in rr) for s in STANY}
    o = [f"# Звірка цитат: {', '.join(map(os.path.basename, dokumenty))} проти {', '.join(map(os.path.basename, dzherela))}", '',
         f"zvirka_tsytat.py {VERSIIA}, {dt.date.today():%d.%m.%Y}. Цитат у лапках: {len(rr)}. " + ', '.join(f'{k}: {v}' for k, v in lich.items()) + '.', '']
    for s in STANY[:4]:
        x = [r for r in rr if r['stan'] == s]
        if x:
            o += [f'## {s}: {len(x)}' + (' (найімовірніше, цитати з інших документів)' if s == 'не знайдено' else ''), '']
            for r in x:
                ts = r['tsytata'] if len(r['tsytata']) <= 220 or s in STANY[:3] else r['tsytata'][:200] + ' …'
                de = f" Джерело: {r['de_dzh']}" + (f", пункт {r['punkt']}" if r['punkt'] else '') + '.' if r['de_dzh'] else ''
                o.append(f"- {r['fail']}, {r['de']}: «{ts}»" + (f" — {r['prymitka']}." if r['prymitka'] else '.') + de)
            o.append('')
    return '\n'.join(o + ['## Межі перевірки', '', '- Переказ без лапок, правильність приписування цитати й цитати з інших документів не перевірено.']) + '\n'


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--dokument', required=True, nargs='+')
    a.add_argument('--dzherelo', required=True, nargs='+')
    a.add_argument('--min-sliv', type=int, default=4)
    a.add_argument('--zlyty-riadky', action='store_true')
    a.add_argument('--out', default='zvirka_tsytat')
    a.add_argument('--version', action='version', version=VERSIIA)
    x = a.parse_args(argv)
    dzh = Dzherelo(x.dzherelo, x.zlyty_riadky)
    if not dzh.norm:
        sys.exit('У джерелі немає тексту: порівнювати немає з чим.')
    rr = []
    for d in x.dokument:
        for b in bloky(d, x.zlyty_riadky):
            for t, _ in b['kl']:
                rr += [dict(zvirka(t, p, k, ts, dzh), fail=os.path.basename(d), de=b['de']) for p, k, ts in tsytaty(t, x.min_sliv)]
    if not rr:
        sys.exit(f'Цитат у лапках від {x.min_sliv} слів у документі не знайдено: перевіряти немає чого.')
    z = zvit(rr, x.dokument, x.dzherelo)
    with open(x.out + '.md', 'w', encoding='utf-8') as f:
        f.write(z)
    with open(x.out + '.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['stan', 'fail', 'de', 'tsytata', 'de_dzh', 'punkt', 'chastka', 'prymitka'], delimiter='\t', extrasaction='ignore')
        w.writeheader()
        w.writerows(rr)
    print(z)


if __name__ == '__main__':
    main()
