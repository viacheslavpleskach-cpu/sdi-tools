"""Тексти, які скрипти самі вставляють у висновок, рішення чи ухвалу, проти власного лінтера зводу (vrp_lint.py). Офлайн.

Навіщо (реєстр пропозицій, № 367; повний аудит 23.12.2026, № 16, 22, 23). Скрипт вставляв «будуть здійснюватися дисциплінарним
інспектором», «близько 561 справ», «м. Києва» — проти зводу, який перевіряв інший скрипт того самого репозиторію. Після кожної зміни
зводу й vrp_lint.py ці тексти перевіряються разом із рештою тестів.

Знахідка, якої тут не чекають, — або виправити текст у скрипті, або дописати правило в DOZVOLENO з причиною: усталена формула
палати чи інспектора, офіційна назва, кандидат «за звуком», який вирішує людина.

Автор: В'ячеслав Плескач. З 24.12.2026.
"""
import datetime
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

KORIN = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KORIN))
import vrp_lint as VL  # noqa: E402

try:
    import docx
except ImportError:
    docx = None

FORMULA_PALATY = 'усталена формула рішень Третьої Дисциплінарної палати'
FORMULA_INSPEKTORA = 'абзац за Посібником стилю, розд. 9: «вх. ВРП № … від …», «визначених рішенням ВРП»'
ZVUK = 'кандидат за звуком: вирішує людина'
BLANK = 'бланк: назви полів, заповнювачі «[…]», розрядка в шапці'
DOZVOLENO = {
    'rishennia_dp.py': {'M07': FORMULA_PALATY, 'M18': FORMULA_PALATY},          # «в порядку і в строки, встановлені статтею 51»
    'ukhvaly_3dp.py': {'D05': 'склад палати: двоє членів з ініціалами О.В.'},
    'navantazhennia_poshuk.py': {'V09': FORMULA_INSPEKTORA, 'D02': FORMULA_INSPEKTORA, 'M07': ZVUK, 'M16': ZVUK,
                                 'L203': '«за цей період» — один раз в абзаці, а в тесті абзаців сотні',
                                 'L131': 'офіційна назва суду: «міста Черкаси»', 'L150': '«9 місяців 2023 року» — назва періоду ДСА'},
    'akty_poshuk.py': {},
    'opysy_sprav.py': {},
    'statystyka_sud.py': {},
    'шаблони': {'L130': BLANK, 'T18': BLANK, 'V22': BLANK, 'T03': 'таблиця першої сторінки: «ПІБ - суд» — форма інспектора (Посібник, розд. 2)',
                'D02': 'прізвище великими літерами в підписі', 'T16': BLANK},
}


def znakhidky(riadky=None, fail=None):
    """{правило: [фрагменти]} — усе, що vrp_lint.py показує для цих рядків, крім цитат."""
    if fail is None:
        with tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write('\n'.join(riadky))
    try:
        _, hits, _, dch = VL.run(str(fail or f.name))
    finally:
        if fail is None:
            os.unlink(f.name)
    out = {k[0]: [x[1] for x in v] for k, v in hits.items()}
    for rid, _, tekst in dch:
        out.setdefault(rid, []).append(tekst)
    return out


def forma(n, odn, dvi, bag):
    """Незалежна від скриптів перевірка: 1 справа, 2 справи, 5 справ, 11 справ, 21 справа."""
    if n % 100 in (11, 12, 13, 14):
        return bag
    return odn if n % 10 == 1 else dvi if n % 10 in (2, 3, 4) else bag


class VlasniTeksty(unittest.TestCase):
    def chysto(self, skrypt, riadky=None, fail=None):
        zaive = {k: v[:3] for k, v in znakhidky(riadky, fail).items() if k not in DOZVOLENO[skrypt]}
        self.assertEqual(zaive, {}, f'{skrypt}: текст суперечить зводу — виправити або дописати правило в DOZVOLENO з причиною')

    def test_linter_lovyt(self):
        """Контроль самої перевірки: вади, через які з'явився цей тест, вона бачить."""
        self.assertTrue(znakhidky(['Перевірка та дослідження наведених обставин будуть здійснюватися дисциплінарним інспектором.']))
        self.assertTrue(znakhidky(["Середня частка скасованих рішень місцевих судів м. Києва становила 5 %."]))
        self.assertIn('T01', znakhidky(["До Солом'янського районного суду міста Києва надійшла скарга."]))

    def test_rishennia_dp(self):
        import rishennia_dp as R
        self.chysto('rishennia_dp.py', [R.APPEAL, *R.KERUIUCHYS.values(), *R.APPEALS.values(), R.PEREVIRKA])

    def test_ukhvaly_3dp(self):
        import ukhvaly_3dp as U
        sklad = U.DEFAULT_COMPOSITION
        self.chysto('ukhvaly_3dp.py', [*U.boilerplate('zalyshennia'), *U.boilerplate('vidmova'), U.composition_par(sklad, False), U.composition_par(sklad, True)])

    def test_akty(self):
        import akty_poshuk as A
        riadky = [A.sentence(dict(kind=k, verb=v, term=t, date=datetime.date(2016, 3, 1), num='12/2016',
                                  court='Зразкового районного суду міста Києва' + (' (з Вигаданого районного суду)' if v == 'переведення' else '')), he) + '.'
                  for k in A.TYPE for v in ('призначення', 'обрання', 'переведення') for t in ('', 'безстроково') for he in (True, False)]
        self.chysto('akty_poshuk.py', riadky)

    def test_opysy_fixlint(self):
        """Кожна заміна fixlint сама відповідає зводу, а повторний прохід нічого не змінює."""
        import opysy_sprav as O
        zrazky = ['Суддя присвоїв справі номер, у якій об 08:30 призначено засідання.', 'Засідання призначено о 11:30, в якому брали участь сторони.',
                  *[f'Суддя {na} судді Зразка З.З.' for _, na in O.ZAMINY]]
        pislia = [O.vypravyty(x) for x in zrazky]
        self.assertEqual(pislia, [O.vypravyty(x) for x in pislia])
        self.assertIn('присвоїв справі', pislia[0])
        self.chysto('opysy_sprav.py', pislia)

    def test_navantazhennia(self):
        """Абзаци для різних років, видів судів, областей, перейменованих судів і судів без суддів; узгодження — за всіма закінченнями чисел."""
        import navantazhennia_poshuk as N
        rows, posady = N.load(str(KORIN))
        vybir = {}
        for r in rows:
            vybir.setdefault((r['період_код'], r['вид_суду']), r)
            vybir.setdefault(r['регіон'], r)
            if r['суд_тоді'] != r['суд']:
                vybir.setdefault(('перейменований', r['період_код']), r)
            if not N.f(r['суддів_з_повноваженнями']):
                vybir.setdefault(('без суддів', r['період_код']), r)
            for pole, v in (('n', N.f(r['надійшло'])), ('s', r['_na_suddiu']), ('d', N.f(r['днів_на_суддю']))):
                if v is not None:
                    vybir.setdefault((pole, round(v) % 100), r)
        abzatsy = [N.paragraph(r, posady) for r in {id(r): r for r in vybir.values()}.values()]
        self.assertGreater(len(abzatsy), 200)
        self.chysto('navantazhennia_poshuk.py', abzatsy)
        for t in abzatsy:
            self.assertIsNone(re.search(r'(?<![\d\u00a0 ])\d[\u00a0 ]\d{3}(?![\u00a0 ]?\d)', t), f'чотирицифрове число — без пробілу (звід, 4.6): {t}')
            n, im = re.search(r'надійшло (\d[\d  \xa0]*) (справ\w* і матеріал\w*)', t).groups()
            self.assertEqual(im, forma(int(re.sub(r'\D', '', n)), 'справа і матеріал', 'справи і матеріали', 'справ і матеріалів'), t)
            for n, im in re.findall(r'близько (\d[\d  \xa0]*) (справ\w*|робоч\w+ д\w+)', t):
                k = int(re.sub(r'\D', '', n))
                odnyna = k % 10 == 1 and k % 100 != 11
                self.assertEqual(im, ('справи' if odnyna else 'справ') if im.startswith('справ') else ('робочого дня' if odnyna else 'робочих днів'), t)

    def test_statystyka(self):
        for sud in ('Барський', 'Печерський', 'Приморський Одеси', 'Шевченківський Києва', "Солом'янський"):
            with self.subTest(sud):
                r = subprocess.run([sys.executable, '-I', str(KORIN / 'statystyka_sud.py'), sud], capture_output=True, encoding='utf-8')
                abzatsy = [x for x in r.stdout.split('Чернетка абзацу')[1].split('\n')[1:] if x.strip()]
                self.assertTrue(abzatsy)
                self.chysto('statystyka_sud.py', abzatsy)

    @unittest.skipIf(docx is None, 'потрібен python-docx')
    def test_shablony(self):
        for f in sorted(KORIN.glob('Шаблон_*.docx')):
            with self.subTest(f.name):
                self.chysto('шаблони', fail=f)

    def test_dozvoleno_bez_zaivoho(self):
        """Правило, якого vrp_lint.py більше не має, у DOZVOLENO зайве: виняток міг би сховати іншу ваду під тим самим номером."""
        kod = (KORIN / 'vrp_lint.py').read_text(encoding='utf-8')
        leksyka = {f'L{i:03d}' for i in range(1, 400)}
        for skrypt, pravyla in DOZVOLENO.items():
            for p in pravyla:
                self.assertTrue(f"'{p}'" in kod or f'"{p}"' in kod or p in leksyka, f'{skrypt}: {p}')


if __name__ == '__main__':
    unittest.main()
