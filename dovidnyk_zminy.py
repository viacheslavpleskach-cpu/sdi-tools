#!/usr/bin/env python3
"""dovidnyk_zminy.py — зміни Довідника редагування ВРП і Робочого зводу за текстом, а не за номерами рядків,
і перевірка, що між версіями не зникло жодного правила, якого не оголошено.

Автор: В'ячеслав Плескач. 20.12.2026 (плагін 1.54.0).

Навіщо. Чернетку v5.10 збирав скрипт, який знаходив рядки за номерами v5.9. Вставка вище за текстом зсунула
номери, і замість трьох скасованих замін («поза розумним сумнівом», «дискримінаційне поводження», «з моменту»)
вилучилися три чинні рядки («Місце знаходження», «екстраординарно», «покращувати»). Перевірка тексту рядка
стояла до вставок і зсуву не побачила; помилку знайшов зовнішній аудитор (приймання 20.12.2026).

  python3 dovidnyk_zminy.py zastosuvaty <зміни.json> <вхідний.md> <вихідний.md>
  python3 dovidnyk_zminy.py porivniaty <стара.md> <нова.md> [--zminy зміни.json] [--vyluchennia «текст» …] [--json звіт.json]

zastosuvaty — операції виконуються по черзі на поточному тексті; кожен «tekst» має траплятися у файлі РІВНО
ОДИН раз (інакше — помилка, файл не записується). Формат (JSON-список):
  {"dia": "zaminyty",       "tekst": "старий фрагмент", "novyi": "новий фрагмент", "pidstava": "Р-05"}
  {"dia": "vstavyty_pislia","tekst": "рядок-якір",       "novyi": "нові рядки (через \\n)"}
  {"dia": "vstavyty_pered", "tekst": "рядок-якір",       "novyi": "…"}
  {"dia": "vyluchyty",      "tekst": "цілий рядок або його унікальна частина"}   — вилучає ввесь рядок
  {"dia": "dopysaty",       "tekst": "унікальна частина рядка", "novyi": " текст у кінець рядка"}
Необов'язкове поле "fail" (підрядок назви файла: «звід», «Довідник») — операція лише для файлів з такою назвою.

porivniaty — рядки старої версії, яких немає в новій (вилучені), нові рядки і змінені блоки (difflib).
Код 1 — якщо є вилучений рядок, не оголошений ні операцією vyluchyty / zaminyty з файла змін (її «tekst»
міститься в рядку), ні --vyluchennia; так ловиться зсув, як у кандидаті 1 v5.10. Змінений рядок
(тобто заміна в тому самому місці) вилученням не вважається, але показується у звіті.
"""
import argparse, difflib, json, sys


def _odyn(tekst, fragment, opys):
    k = tekst.count(fragment)
    if k != 1:
        raise ValueError(f'{opys}: фрагмент трапляється {k} раз(и), а має рівно 1 — {fragment[:80]!r}')
    return tekst.index(fragment)


def zastosuvaty(tekst, operatsii, nazva=''):
    """Застосувати операції до тексту; повертає (новий текст, журнал рядків)."""
    zhurnal = []
    for n, op in enumerate(operatsii, 1):
        if op.get('fail') and op['fail'] not in nazva:
            continue
        dia, fr, novyi = op['dia'], op['tekst'], op.get('novyi', '')
        opys = f"операція {n} ({dia}{', ' + op['pidstava'] if op.get('pidstava') else ''})"
        i = _odyn(tekst, fr, opys)
        poch = tekst.rfind('\n', 0, i) + 1
        kin = tekst.find('\n', i + len(fr))
        kin = len(tekst) if kin < 0 else kin
        if dia == 'zaminyty':
            tekst = tekst[:i] + novyi + tekst[i + len(fr):]
        elif dia == 'vstavyty_pislia':
            tekst = tekst[:kin] + '\n' + novyi + tekst[kin:]
        elif dia == 'vstavyty_pered':
            tekst = tekst[:poch] + novyi + '\n' + tekst[poch:]
        elif dia == 'vyluchyty':
            tekst = tekst[:poch] + tekst[min(kin + 1, len(tekst)):]
        elif dia == 'dopysaty':
            tekst = tekst[:kin] + novyi + tekst[kin:]
        else:
            raise ValueError(f'{opys}: невідома дія {dia!r}')
        zhurnal.append(f'{opys}: {fr[:60]!r}')
    return tekst, zhurnal


def porivniaty(stara, nova, ogolosheni=()):
    """Повертає dict: vylucheno (рядки), dodano (рядки), zmineno [(старі, нові)], neogolosheni (рядки)."""
    a, b = stara.split('\n'), nova.split('\n')
    res = {'vylucheno': [], 'dodano': [], 'zmineno': [], 'neogolosheni': []}
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == 'equal':
            continue
        if op == 'replace':
            # пари «старий → новий рядок» за найбільшою подібністю; старі рядки без пари — вилучені, нові без пари — додані
            st = [k for k in range(i1, i2) if a[k].strip()]
            nv = [k for k in range(j1, j2) if b[k].strip()]
            kand = sorted(((difflib.SequenceMatcher(None, a[x], b[y], autojunk=False).ratio(), x, y) for x in st for y in nv), reverse=True)
            vzhe_a, vzhe_b = set(), set()
            for _r, x, y in kand:
                if x in vzhe_a or y in vzhe_b or len(vzhe_a) == min(len(st), len(nv)):
                    continue
                vzhe_a.add(x); vzhe_b.add(y); res['zmineno'].append((x + 1, a[x], y + 1, b[y]))
            res['vylucheno'] += [(x + 1, a[x]) for x in st if x not in vzhe_a]
            res['dodano'] += [(y + 1, b[y]) for y in nv if y not in vzhe_b]
        elif op == 'delete':
            res['vylucheno'] += [(k + 1, a[k]) for k in range(i1, i2) if a[k].strip()]
        elif op == 'insert':
            res['dodano'] += [(k + 1, b[k]) for k in range(j1, j2) if b[k].strip()]
    # вилучений рядок, схожий на доданий деінде (перенесений і змінений), — теж зміна, а не вилучення
    for k, r in list(res['vylucheno']):
        kr = [(difflib.SequenceMatcher(None, r, y, autojunk=False).ratio(), m, y) for m, y in res['dodano']]
        if kr and max(kr)[0] >= 0.6:
            _r, m, y = max(kr)
            res['vylucheno'].remove((k, r)); res['dodano'].remove((m, y)); res['zmineno'].append((k, r, m, y))
    res['neogolosheni'] = [(n, r) for n, r in res['vylucheno'] if not any(o and o in r for o in ogolosheni)]
    return res


def _cmd_zastosuvaty(a):
    with open(a.zminy, encoding='utf-8') as f:
        ops = json.load(f)
    with open(a.vkhid, encoding='utf-8') as f:
        t = f.read()
    try:
        novyi, zh = zastosuvaty(t, ops, a.vkhid)
    except ValueError as e:
        print('ПОМИЛКА:', e, '— файл не записано'); return 1
    with open(a.vyvid, 'w', encoding='utf-8') as f:
        f.write(novyi)
    print(f'операцій застосовано: {len(zh)} → {a.vyvid}')
    for x in zh:
        print('  ', x)
    return 0


def _cmd_porivniaty(a):
    with open(a.stara, encoding='utf-8') as f:
        s = f.read()
    with open(a.nova, encoding='utf-8') as f:
        n = f.read()
    ogol = list(a.vyluchennia or [])
    if a.zminy:
        with open(a.zminy, encoding='utf-8') as f:
            ogol += [op['tekst'] for op in json.load(f) if op['dia'] in ('vyluchyty', 'zaminyty')
                     and (not op.get('fail') or op['fail'] in a.nova)]
    r = porivniaty(s, n, ogol)
    print(f'{a.stara} → {a.nova}')
    if a.detalno:
        for k, x, m, y in r['zmineno']:
            print(f'  ~ {k} → {m}: {x[:70]}  ⇒  {y[:70]}')
    print(f'вилучено рядків: {len(r["vylucheno"])}; додано: {len(r["dodano"])}; змінених рядків: {len(r["zmineno"])}')
    for k, x in r['vylucheno']:
        poz = '  НЕ ОГОЛОШЕНО' if (k, x) in r['neogolosheni'] else ''
        print(f'  − {k}: {x[:150]}{poz}')
    for k, x in r['dodano']:
        print(f'  + {k}: {x[:150]}')
    if a.json:
        with open(a.json, 'w', encoding='utf-8') as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
    if r['neogolosheni']:
        print(f'НЕОГОЛОШЕНИХ ВИЛУЧЕНЬ: {len(r["neogolosheni"])} — перевірити, чи не зсунуто рядки')
        return 1
    print('неоголошених вилучень немає')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    z = sp.add_parser('zastosuvaty'); z.add_argument('zminy'); z.add_argument('vkhid'); z.add_argument('vyvid')
    p = sp.add_parser('porivniaty'); p.add_argument('stara'); p.add_argument('nova')
    p.add_argument('--zminy'); p.add_argument('--vyluchennia', nargs='*'); p.add_argument('--json'); p.add_argument('--detalno', action='store_true')
    a = ap.parse_args()
    sys.exit(_cmd_zastosuvaty(a) if a.cmd == 'zastosuvaty' else _cmd_porivniaty(a))


if __name__ == '__main__':
    main()
