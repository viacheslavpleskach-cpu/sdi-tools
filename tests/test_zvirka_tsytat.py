"""Офлайн-тести zvirka_tsytat.py (реєстр пропозицій СДІ, № 605): чи дослівно один документ цитує інший.

Автор: В'ячеслав Плескач. Тексти вигадані.
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import zvirka_tsytat as z  # noqa: E402

DZHERELO = '''Observations of the Government
1. The Government submit that the applicant’s request was of a general and abstract nature.
2. The applicant partially agreed with the appeal and asked for a reasoned response explaining the proper legal avenue.
3.Access was refused in order to safeguard the private life and security of the sanctioned individual under Article 8 of
the Convention.
4. The Law “On Access to Public Information” applies. The court found blatant lies and distortion of the provisions of the Code.
5. Approximately 66,000 users read the page; the exam-
ple shows a hyphenated word.
6. Скаржник зазначив, що суддя порушив розумні строки розгляду справи без поважних причин.
'''


def zapusk(dokument, dzherelo=DZHERELO, *dod):
    """(рядки результату за цитатою, звіт у консолі)."""
    with tempfile.TemporaryDirectory() as d:
        for n, t in (('dok.txt', dokument), ('dzh.txt', dzherelo)):
            with open(os.path.join(d, n), 'w', encoding='utf-8') as f:
                f.write(t)
        b = io.StringIO()
        with contextlib.redirect_stdout(b):
            z.main(['--dokument', os.path.join(d, 'dok.txt'), '--dzherelo', os.path.join(d, 'dzh.txt'), '--out', os.path.join(d, 'o'), '--zlyty-riadky', *dod])
        with open(os.path.join(d, 'o.tsv'), encoding='utf-8') as f:
            rr = list(z.csv.DictReader(f, delimiter='\t'))
        with open(os.path.join(d, 'o.md'), encoding='utf-8') as f:
            assert f.read() == b.getvalue()[:-1]
        return {r['tsytata']: r for r in rr}, b.getvalue()


class TestZvirka(unittest.TestCase):
    def test_doslivno(self):
        r, zv = zapusk('The request was “of a general and abstract nature” (§ 1). They wrote “safeguard the private life […] of the sanctioned individual” and\n'
                       '“the example shows a hyphenated word”. Also ‘the applicant’s request was of a general’ and «суддя порушив розумні строки розгляду справи».')
        self.assertEqual({x['stan'] for x in r.values()}, {'дослівно'})
        self.assertEqual(len(r), 5)
        self.assertEqual([r[k]['punkt'] for k in ('of a general and abstract nature', 'safeguard the private life […] of the sanctioned individual', 'the example shows a hyphenated word')], ['1', '3', '5'])
        self.assertIn('Цитат у лапках: 5. РОЗБІЖНІСТЬ: 0, увага: 0, перевірити: 0, не знайдено: 0, дослівно: 5.', zv)

    def test_punkt(self):
        r, zv = zapusk('In § 3 the Government state that the request was “of a general and abstract nature”. In § 1 they say it was “of a general and abstract nature”, but in §§ 2–3 they add more.')
        self.assertEqual(len(r), 1)                           # та сама цитата двічі: у tsv лишився другий рядок
        self.assertIn('у джерелі — пункт 1, поруч із цитатою названо 3', zv)
        self.assertIn('увага: 1', zv)
        self.assertIn('дослівно: 1', zv)                      # «§ 1» перед цитатою, «§§ 2–3» після неї — зауваження немає
        # у джерелі менше п'яти нумерованих абзаців — пункти не звіряються
        r, _ = zapusk('In § 3 they say “of a general and abstract nature”.', '1. The request was of a general and abstract nature.\n2. Nothing else.\n')
        self.assertEqual([x['stan'] for x in r.values()], ['дослівно'])

    def test_rozbizhnist(self):
        r, zv = zapusk('They promised “a reasoned answer explaining the proper legal avenue” and he “partly agreed with the appeal”. The aim was “to protect the private life and security '
                       'of the person … under Article 8”. «суддя порушив розумний строк розгляду справи без поважних причин»')
        self.assertEqual([x['stan'] for x in r.values()], ['РОЗБІЖНІСТЬ'] * 4)
        self.assertEqual(r['a reasoned answer explaining the proper legal avenue']['prymitka'], '«answer» → у джерелі «response»')
        self.assertEqual(r['a reasoned answer explaining the proper legal avenue']['punkt'], '2')
        self.assertIn('«protect» → у джерелі «safeguard»; «person» → у джерелі «sanctioned individual»', r['to protect the private life and security of the person … under Article 8']['prymitka'])
        self.assertIn('«розумний строк» → у джерелі «розумні строки»', zv)
        self.assertIn('partially', r['partly agreed with the appeal']['prymitka'])

    def test_slabshi(self):
        r, zv = zapusk('He mentioned “blatant lies and confusion” and “this text is nowhere in the source document at all”. The Law “On Access to Public Information” and the group '
                       '“Positions of the Higher Courts” and “case no. 9901/249/19 of 2019” are not quotes; “too short” neither.')
        self.assertEqual({k: x['stan'] for k, x in r.items()}, {'blatant lies and confusion': 'перевірити', 'this text is nowhere in the source document at all': 'не знайдено'})
        self.assertIn('найімовірніше, цитати з інших документів', zv)

    def test_min_sliv_i_porozhnie(self):
        r, _ = zapusk('“too short” and “blatant lies”', DZHERELO, '--min-sliv', '2')
        self.assertEqual({k: x['stan'] for k, x in r.items()}, {'too short': 'не знайдено', 'blatant lies': 'дослівно'})
        with self.assertRaises(SystemExit) as e:
            zapusk('No quotes here.')
        self.assertIn('не знайдено', str(e.exception))
        with self.assertRaises(SystemExit) as e:
            zapusk('“of a general and abstract nature”', '')
        self.assertIn('немає тексту', str(e.exception))

    def test_lapky(self):
        t = 'A «зовнішня цитата з „вкладеними лапками“ всередині тексту» and "straight quotes around four words" but don\'t stop "here'
        self.assertEqual([x for _, _, x in z.tsytaty(t, 4)], ['зовнішня цитата з „вкладеними лапками“ всередині тексту', 'straight quotes around four words'])
        self.assertTrue(z.nazva('Про Вищу раду правосуддя'))
        self.assertTrue(z.nazva('Unified State Register of Court Decisions'))
        self.assertFalse(z.nazva('The Government submit that the request was of a general nature'))


if __name__ == '__main__':
    unittest.main()
