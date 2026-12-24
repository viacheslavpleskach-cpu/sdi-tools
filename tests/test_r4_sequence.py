"""Контроль порядку протоколів після ручної звірки. Дані синтетичні."""
import unittest
import test_audyt_edrsr_raund9 as R


class Sequence(unittest.TestCase):
    def setUp(self):
        self.x = R.PeredachaPislyaZvirky50()
        self.x.setUp()
        self.addCleanup(self.x.doCleanups)
        self.first = self.row(10, 'Петренко О. І.', '11')
        self.later = self.row(20, 'Демченко А. Б.', '')

    def row(self, day, name, checked):
        return self.x.riadok(f'2025-01-{day:02d}', name, checked)

    def uncertain(self, *rows):
        self.assertEqual(self.x.zapusk(*rows), 'не встановлено')

    def test_checked_return_plus_unchecked(self):
        self.uncertain(self.first, self.row(15, R.R8.SUDDIA, '11'), self.later)

    def test_unknown_recipient(self):
        self.uncertain(self.first, self.row(20, '', ''))

    def test_partial_checked(self):
        self.uncertain(self.first, self.row(15, 'Вигадько', '11'), self.later)

    def test_tie(self):
        other = self.row(10, 'Коваль А. А.', '11')
        self.uncertain(self.first, other, self.later)

    def test_tie_reversed(self):
        other = self.row(10, 'Коваль А. А.', '11')
        self.uncertain(other, self.first, self.later)

    def test_wrong_checked_id(self):
        self.uncertain(self.first, self.row(20, 'Коваль А. А.', '999'))

    def test_different_proceeding(self):
        self.later[3] = '2/115/88/25'
        self.uncertain(self.first, self.later)

    def test_unverified_court(self):
        self.later[1] = '000'
        self.uncertain(self.first, self.later)

    def test_continue(self):
        self.assertEqual(self.x.zapusk(self.later, self.first), 'передана')

    def test_confirmed_last_return(self):
        self.uncertain(self.first, self.row(15, R.R8.SUDDIA, '11'))

    def test_earlier_unchecked(self):
        self.uncertain(self.row(8, 'Демченко А. Б.', ''), self.first)

    def test_checked_return_then_transfer(self):
        self.uncertain(self.first, self.row(15, R.R8.SUDDIA, '11'),
                       self.row(20, 'Демченко А. Б.', '11'))

    def test_two_checked_valid(self):
        self.assertEqual(self.x.zapusk(self.first, self.row(20, 'Демченко А. Б.', '11')), 'передана')

    def test_after_end(self):
        self.assertEqual(self.x.zapusk(self.first,
                                       self.x.riadok('2025-02-10', R.R8.SUDDIA, '')), 'передана')
