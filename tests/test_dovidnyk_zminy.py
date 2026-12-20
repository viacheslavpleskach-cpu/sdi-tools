"""Тести dovidnyk_zminy.py: зміни Довідника за текстом і пошук неоголошених вилучень (20.12.2026).

Автор: В'ячеслав Плескач. Сценарій зсуву — як у кандидаті 1 Довідника v5.10: вилучення за номерами рядків
після вставки вище за текстом зачепило сусідні правила.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dovidnyk_zminy as DZ  # noqa: E402

TEKST = '\n'.join(['# Звід', '', '## 2.2', '| Місце знаходження | Місцезнаходження |', '| екстраординарно | надзвичайно |',
                   '| поза розумним сумнівом | очевидно |', '| дискримінаційне поводження | дискримінація |', '| покращувати | поліпшувати |',
                   '', '## 2.4. Не змінювати', '- «шляхом».'])


class TestZastosuvaty(unittest.TestCase):
    def test_operatsii(self):
        ops = [{'dia': 'vyluchyty', 'tekst': '| поза розумним сумнівом |'},
               {'dia': 'vyluchyty', 'tekst': '| дискримінаційне поводження |'},
               {'dia': 'vstavyty_pislia', 'tekst': '- «шляхом».', 'novyi': '- «поза розумним сумнівом» — не замінювати.'},
               {'dia': 'vstavyty_pered', 'tekst': '## 2.2', 'novyi': '> чернетка'},
               {'dia': 'zaminyty', 'tekst': '| надзвичайно |', 'novyi': '| надзвичайно (лише за рівнозначності) |'},
               {'dia': 'dopysaty', 'tekst': '| покращувати |', 'novyi': ' Р-00'}]
        novyi, zh = DZ.zastosuvaty(TEKST, ops)
        self.assertEqual(len(zh), 6)
        self.assertIn('| Місце знаходження |', novyi)          # сусідні правила на місці
        self.assertIn('| покращувати | поліпшувати | Р-00', novyi)
        self.assertNotIn('| поза розумним сумнівом |', novyi)
        self.assertIn('> чернетка\n## 2.2', novyi)
        r = DZ.porivniaty(TEKST, novyi, [o['tekst'] for o in ops if o['dia'] in ('vyluchyty', 'zaminyty')])
        self.assertEqual(r['neogolosheni'], [])

    def test_nejednoznachnyi_fragment(self):
        with self.assertRaises(ValueError):
            DZ.zastosuvaty(TEKST, [{'dia': 'vyluchyty', 'tekst': '| п'}])     # двічі: «покращувати», «поза»
        with self.assertRaises(ValueError):
            DZ.zastosuvaty(TEKST, [{'dia': 'vyluchyty', 'tekst': 'немає такого'}])

    def test_fail(self):
        novyi, zh = DZ.zastosuvaty(TEKST, [{'dia': 'dopysaty', 'tekst': '- «шляхом».', 'novyi': ' Д', 'fail': 'Довідник'}], 'Робочий_звід.md')
        self.assertEqual((novyi, zh), (TEKST, []))


class TestPorivniaty(unittest.TestCase):
    def test_zsuv_riadkiv(self):
        # вилучали «поза…» і «дискримінаційне…», а через зсув вилучилися два рядки вище
        a = TEKST.split('\n')
        zsunuto = '\n'.join(['> чернетка', ''] + a[:3] + a[5:])
        r = DZ.porivniaty(TEKST, zsunuto, ['| поза розумним сумнівом |', '| дискримінаційне поводження |'])
        self.assertEqual([x for _, x in r['neogolosheni']], ['| Місце знаходження | Місцезнаходження |', '| екстраординарно | надзвичайно |'])

    def test_zmina_ne_vyluchennia(self):
        novyi = TEKST.replace('| екстраординарно | надзвичайно |', '| екстраординарно | надзвичайно (лише за рівнозначності) |')
        r = DZ.porivniaty(TEKST, novyi)
        self.assertEqual((r['vylucheno'], len(r['zmineno'])), ([], 1))


if __name__ == '__main__':
    unittest.main()
