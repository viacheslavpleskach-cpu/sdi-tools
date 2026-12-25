#!/usr/bin/env python3
"""motyvy_vytiah.py — витяг мотивів із теки постанов: чому суд вищої інстанції скасував чи змінив рішення. Версія 1.0 (25.12.2026).

Автор: В'ячеслав Плескач. Реєстр пропозицій, № 394 (аналіз КОАС, напрям 5). Для вибірок на десятки й сотні постанов, коли
спершу треба зрозуміти, про що кожна: скрипт залишає з мотивувальної частини кілька абзаців, які стосуються саме цієї справи.

  python3 -I motyvy_vytiah.py --in vybirka.tsv --dir texts [--out motyvy] [--znakiv 2000] [--abzats 600] [--spilnykh 3] [--vyraz "регулярний вираз"]

  --in        вибірка edrsr_vybirka.py meta / doc / nove (потрібен doc_id; cause_num, adjudication_date, web_url — якщо є)
  --dir       тека текстів edrsr_vybirka.py texts (<doc_id>.txt; _publikatsii.tsv — якщо є)
  --znakiv    скільки знаків витягу на постанову; --abzats — на один абзац (довший обрізається з «…»)
  --spilnykh  абзац, що трапляється в стількох різних справах вибірки, — шаблонний і відкидається (0 — не відкидати);
              абзац, де прямо названо помилку, відкидається лише тоді, коли він є щонайменше в 20 % справ
  --vyraz     залишити лише абзаци мотивів, де є вираз (тоді шаблонність не перевіряється)
Результат: <out>.tsv (рядок на абзац), <out>.md (для читання) і підсумок у консолі.

Як відбирає. Мотивувальна частина — від «ВСТАНОВИВ» до резолютивної (zaholovky_akta.py). Відкидаються абзаци, що переказують
норму, скаргу чи відзив, загальні формули перегляду і шаблонні для вибірки. Спершу беруться абзаци, де суд прямо називає помилку
попередньої інстанції (позначка «помилка»), потім — інші з кінця мотивів угору, останніми — підсумкові фрази без змісту помилки
(«загальна»). Порядок у витягу — як у тексті.
Стан постанови: «мотиви»; «лише загальні фрази» — після відбору нічого не лишилося; «немає збігів» — для --vyraz;
«без мотивів» — опубліковано лише вступну й резолютивну частини; «межі не встановлено» — заголовка частин не знайдено, узято весь
текст; «тексту немає» — файла немає в теці.

Межі. Це витяг для первинного читання, а не встановлений мотив: відбір автоматичний, частину мотивів він пропускає, а абзац може
переказувати позицію сторони. Перед посиланням відкрити повний текст. Кількість постанов зі станом, іншим ніж «мотиви», називати
у звіті. Перевірено 25.12.2026 на 115 постановах КАС ВС, мотиви яких прочитано вручну: у 74 витяг містить щонайменше половину
ключових слів ручного опису (для останніх 2 000 знаків мотивів — у 26), у 31 — менше третини. На вибірках до ≈20 справ шаблонні абзаци розпізнаються гірше — скрипт про це попереджає.
"""
import argparse, collections, csv, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zaholovky_akta import pochatok_rez, pochatok_vstan  # noqa: E402

VERSIIA = '1.0'
MIN_ABZATS, VIKNO, MALA_VYBIRKA = 70, 45, 20
CHASTKA_POMYLKY = 0.2   # абзац із названою помилкою — шаблонний, лише коли він у п'ятій частині справ: той самий мотив справді повторюється
STANY = ('мотиви', 'межі не встановлено', 'лише загальні фрази', 'немає збігів', 'без мотивів', 'тексту немає')

NOMER = r'(?:\d+(?:\.\d+)*\.?\s*)?'
# переказ норми: абзац починається з неї
NORMA = re.compile(NOMER + r'(?:(?:Так|Водночас|Разом\s+з\s+тим|При\s+цьому),?\s+)?(?:(?:Відповідно|Згідно)\s|За\s+(?:змістом|приписами|правилами|визначенням)\s'
                   r'|Частин\w+\s|Статт\w+\s|Пункт\w*\s|Підпункт\w*\s|Положення\w*\s|Приписами\s|Керуючись\s)', re.I)
# позиція сторони чи історія справи, а не оцінка суду (шукається на початку абзацу)
STORONA = re.compile(r'апелянт|скаржник|(?:в|у)\s+(?:своїй\s+)?(?:апеляційній|касаційній)\s+скарзі|відзив|на\s+обґрунтування\s+(?:\w+\s+)?(?:позов|вимог|скарг)'
                     r'|не\s+погод\w+\s+(?:з|із|зі)\s|на\s+думку\s+(?:позивач|відповідач|заявник|товариств|контролюючого|орган|митн)|(?:позивач|відповідач|заявник|товариство)\s+(?:також\s+)?'
                     r'(?:доводить|вважає|зазнача|наголошу|посила|покликає|стверджу)|(?:подав|подала|подало|звернув|звернул)\w*\s+[^.]{0,60}скарг|відкрив\s+(?:касаційне|апеляційне)\s+провадження', re.I)
# переказ рішення попередньої інстанції: «Відмовляючи в позові, суд першої інстанції … виходив з того, що»
PEREKAZ = re.compile(r'^.{0,400}?\bвиходи(?:в|ла|ли)\s+(?:з|із|зі)\b|^\W*(?:\d+(?:\.\d+)*\.?\s*)?(?:Рішенням|Постановою|Ухвалою)\s[^.]{0,120}\bсуду\b', re.I)
# загальні формули перегляду
FORMULA = re.compile(r'судов\w+\s+(?:збір|збор|витрат)|набира\w+\s+законної\s+сили|у\s+касаційному\s+порядку|суддя-доповідач|заслухавши|справу\s+розглянуто'
                     r'|меж\w+\s+доводів|(?:апеляційн|касаційн)\w+\s+скарг\w+\s+(?:підляга|слід|належить|необхідно)|^\W*(?:\w+\W+){0,6}керуючись\b'
                     r'|підстав\w+\s+для\s+скасування\s+судов\w+\s+рішен\w+[^.]{0,80}\bє\b', re.I)
# суд називає помилку попередньої інстанції
SUD_NYZHCHE = r'(?:суд\w*\s+(?:перш\w+|апеляційн\w+|попередн\w+|нижч\w+)|суд\w*\s+[^.;]{0,25}інстанці\w+)'
VADA = (r'(?:помилков\w+|хибн\w+|передчасн\w+|безпідставн\w+|необґрунтован\w+|неправильн\w+|не\s+(?:врахув|дослід|досліджен|встанов|з.ясу|надав|надал|надан|перевір|звернув|звернул'
        r'|застосув|зазнач|оцін|навів|навел|наведен)\w*|поза\s+(?:межами\s+дослідження|увагою)|залиш\w+\s+поза|вийш\w+\s+за\s+межі|обмежи\w+)')
POMYLKA = re.compile(SUD_NYZHCHE + r'[^.;]{0,220}?' + VADA + '|' + VADA + r'[^.;]{0,120}?' + SUD_NYZHCHE + r'|не\s+підписан\w*\s+[^.;]{0,40}суд', re.I)
# підсумкова фраза без змісту помилки: «суди не з'ясували всіх обставин, що мають значення»
ZAHALNA = re.compile(r'(?:неповн\w+|без\s+повного|не\s+(?:в\s+повній\s+мірі\s+)?з.ясува\w+\s+(?:у?с[іи]х?|належн\w+\s+чином))\s+[^.;]{0,60}обставин|обставин\w*,?\s+(?:що|які|яким)\s+мають\s+(?:\w+\s+)?значення'
                     r'|(?:не\s+має\s+права|не\s+наділен\w+\s+правом|позбавлен\w+\s+(?:можливості|права))|на\s+новий\s+(?:судовий\s+)?розгляд'
                     r'|порушен\w+\s+норм\w*\s+процесуальн|неправильн\w+\s+застосуван\w+\s+норм', re.I)


def abzatsy(tekst):
    return [p for p in (re.sub(r'\s+', ' ', r).strip() for r in tekst.split('\n')) if re.search(r'\w', p)]


def kliuchi(p):
    """Відбитки абзацу для порівняння між справами: без цифр, розділових знаків і регістру."""
    q = re.sub(r'[^а-яіїєґ]', '', p.lower())
    return [q[i:i + VIKNO] for i in (0, 50, 100) if len(q) >= i + VIKNO] or ([q] if q else [])


def motyvuvalna(tekst):
    """(текст мотивувальної частини, чи встановлено обидві межі)."""
    v, r = pochatok_vstan(tekst), pochatok_rez(tekst)
    vid = v[1] if v else 0
    do = r[0] if r and r[0] > vid else len(tekst)
    return tekst[vid:do], bool(v and r and r[0] > vid)


def shablonni(motyvy):
    """{відбиток: у скількох РІЗНИХ справах трапляється} (дві публікації однієї постанови — одна справа)."""
    spravy = collections.defaultdict(set)
    for sprava, ps in motyvy:
        for k in {k for p in ps for k in kliuchi(p)}:
            spravy[k].add(sprava)
    return {k: len(s) for k, s in spravy.items()}


def vidbir(ps, chastota, porohy, znakiv, abzats, vyraz=None):
    """[(номер абзацу, позначка, текст)] у порядку тексту."""
    if vyraz is not None:
        kand = [(i, 'збіг', p) for i, p in enumerate(ps) if vyraz.search(p)]
    else:
        kand = []
        for i, p in enumerate(ps):
            if len(p) < MIN_ABZATS or NORMA.match(p) or FORMULA.search(p):
                continue
            if STORONA.search(p[:220]) or PEREKAZ.search(p):
                continue
            pozn = 'загальна' if ZAHALNA.search(p) else 'помилка' if POMYLKA.search(p) else ''
            porih = porohy[pozn == 'помилка']
            # помилка: повторюватися має весь початок абзацу, а не лише вступ «Суд першої інстанції не врахував, що …»
            if porih and (min if pozn == 'помилка' else max)((chastota.get(k, 0) for k in kliuchi(p)), default=0) >= porih:
                continue
            kand.append((i, pozn, p))
        kand.sort(key=lambda x: (('помилка', '', 'загальна').index(x[1]), -x[0]))
    out, razom = [], 0
    for i, poznachka, p in kand:
        p = p if len(p) <= abzats else p[:abzats].rstrip() + '…'
        if out and razom + len(p) > znakiv:
            break
        out.append((i, poznachka, p))
        razom += len(p)
    return sorted(out)


def publikatsii(teka):
    f = os.path.join(teka, '_publikatsii.tsv')
    if not os.path.exists(f):
        return {}
    with open(f, encoding='utf-8-sig', newline='') as h:
        return {r['doc_id']: r.get('publikatsiia') or '' for r in csv.DictReader(h, delimiter='\t') if r.get('doc_id')}


def vytiah(riadky, teka, znakiv=2000, abzats=600, spilnykh=3, vyraz=None):
    """[(рядок вибірки, стан, [(№, позначка, текст)])] у порядку вибірки."""
    pub, dani = publikatsii(teka), []
    for r in riadky:
        d = r['doc_id']
        f = os.path.join(teka, d + '.txt')
        if not os.path.exists(f):
            dani.append((r, 'тексту немає', []))
        elif pub.get(d, '').startswith('скорочена'):
            dani.append((r, 'без мотивів', []))
        else:
            with open(f, encoding='utf-8', errors='replace') as h:
                t, mezhi = motyvuvalna(h.read())
            dani.append((r, 'мотиви' if mezhi else 'межі не встановлено', abzatsy(t)))
    chastota = {} if vyraz is not None else shablonni([(r.get('cause_num') or r['doc_id'], ps) for r, _, ps in dani])
    porohy = (spilnykh, spilnykh and max(spilnykh, round(len({r.get('cause_num') or r['doc_id'] for r, _, _ in dani}) * CHASTKA_POMYLKY)))
    out = []
    for r, stan, ps in dani:
        if stan in ('тексту немає', 'без мотивів'):
            out.append((r, stan, []))
            continue
        v = vidbir(ps, chastota, porohy, znakiv, abzats, vyraz)
        out.append((r, stan if v else ('немає збігів' if vyraz is not None else 'лише загальні фрази'), v))
    return out


def chytaty(shliakh):
    with open(shliakh, encoding='utf-8-sig', newline='') as h:
        rows = list(csv.DictReader(h, delimiter='\t'))
    if not rows or 'doc_id' not in rows[0]:
        sys.exit(f'У {shliakh} немає рядків або колонки doc_id: потрібна вибірка edrsr_vybirka.py (TSV).')
    bez, out = 0, {}
    for r in rows:
        if re.fullmatch(r'\d+', r.get('doc_id') or ''):
            out.setdefault(r['doc_id'], r)
        else:
            bez += 1
    if bez:
        print(f'⚠ Рядків з нечисловим doc_id пропущено: {bez}')
    if not out:
        sys.exit(f'У {shliakh} немає жодного числового doc_id.')
    return list(out.values())


def main(argv=None):
    ap = argparse.ArgumentParser(description='Витяг мотивів із теки постанов (для первинного читання)')
    ap.add_argument('--in', dest='vkhid', required=True)
    ap.add_argument('--dir', required=True)
    ap.add_argument('--out', default='motyvy')
    ap.add_argument('--znakiv', type=int, default=2000)
    ap.add_argument('--abzats', type=int, default=600)
    ap.add_argument('--spilnykh', type=int, default=3)
    ap.add_argument('--vyraz')
    a = ap.parse_args(argv)
    if a.znakiv < 1 or a.abzats < 1 or a.spilnykh < 0 or a.spilnykh == 1:
        ap.error('--znakiv і --abzats — від 1; --spilnykh — 0 або від 2')
    if not os.path.isdir(a.dir):
        sys.exit(f'Теки {a.dir} немає: спершу edrsr_vybirka.py texts.')
    try:
        vyraz = re.compile(a.vyraz, re.I) if a.vyraz else None
    except re.error as e:
        ap.error(f'--vyraz: {e}')
    riadky = chytaty(a.vkhid)
    rez = vytiah(riadky, a.dir, a.znakiv, a.abzats, a.spilnykh, vyraz)
    with open(a.out + '.tsv', 'w', encoding='utf-8', newline='') as h:
        w = csv.writer(h, delimiter='\t')
        w.writerow(['doc_id', 'cause_num', 'adjudication_date', 'stan', 'abzats', 'poznachka', 'tekst'])
        for r, stan, v in rez:
            for i, pozn, p in v or [('', '', '')]:
                w.writerow([r['doc_id'], r.get('cause_num') or '', r.get('adjudication_date') or '', stan, i, pozn, p])
    with open(a.out + '.md', 'w', encoding='utf-8') as h:
        for r, stan, v in rez:
            h.write(f"\n## {r.get('cause_num') or r['doc_id']} · {r.get('adjudication_date') or ''} · {r['doc_id']}\n\n"
                    + (r['web_url'] + '\n\n' if r.get('web_url') else '') + ('' if stan == 'мотиви' else f'[{stan}]\n\n'))
            for i, pozn, p in v:
                h.write(f"- [{i}{', ' + pozn if pozn else ''}] {p}\n")
    lich = collections.Counter(s for _, s, _ in rez)
    spravy = len({r.get('cause_num') or r['doc_id'] for r in riadky})
    print(f'Постанов: {len(rez)}, справ: {spravy}. ' + '; '.join(f'{s} — {lich[s]}' for s in STANY if lich[s]))
    if vyraz is None:
        print(f"З прямо названою помилкою попередньої інстанції: {sum(any(x[1] == 'помилка' for x in v) for _, _, v in rez)}")
        if a.spilnykh and spravy <= MALA_VYBIRKA:
            print(f'⚠ Справ лише {spravy}: шаблонні абзаци розпізнаються гірше')
    print(f'Файли: {a.out}.tsv, {a.out}.md. Витяг — для первинного читання: перед посиланням відкрити повний текст.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
