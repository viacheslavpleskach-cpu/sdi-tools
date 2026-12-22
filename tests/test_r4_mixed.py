import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import test_audyt_edrsr_raund11 as r11
import ukhvaly_stan_sprav as u
import stroky_porivniannia as st
import zaholovky_akta as za


class Mixed(unittest.TestCase):
    setUp = r11.Stan.setUp
    cases = r11.Stan.cases

    def test_subset(self):
        day = '2025-02-10'
        r = self.cases([('OPEN', '', '2025-01-10'), ('RETURN', '', day),
                        ('RETURN', '', day), ('HEARING', 'DECISION', day)])
        self.assertEqual(r.stan, 'не встановлено')

    def test_no_open(self):
        self.assertEqual(self.cases([('MOTION', 'LEAVE', '2025-01-10')]).stan, 'не встановлено')

    def test_no_open_stable(self):
        self.assertEqual(self.cases([('MOTION', 'POST', '2025-01-10')]).stan, 'без відкриття')

    def test_quote(self):
        t = r11.akt('Виправити описку у тексті «УХВАЛИВ: Провадження у справі закрити.»')
        self.assertEqual(za.pochatok_rez(t)[0], t.index('УХВАЛИВ'))
        self.assertEqual(u.vyd_akta('Ухвала', t)[0], 'POST')
        self.assertFalse(st.is_fin(t))

    def test_real_close(self):
        t = r11.akt('Виправити описку в назві «А». Провадження у справі закрити.')
        self.assertTrue(st.is_fin(t))

    def test_objects(self):
        for s in ('Закрити виконавче провадження № 123.',
                  'Закрити провадження з розгляду заяви про відвід судді.',
                  'Відмовити у прийнятті заяви про збільшення розміру позовних вимог.',
                  'Вирішити питання про те, чи закрити провадження у справі.',
                  'Провадження у справі не закрити, а зупинити.'):
            with self.subTest(s=s):
                t = r11.akt(s)
                self.assertNotIn(u.vyd_akta('Ухвала', t)[0], u.KINTSEVI)
                self.assertEqual(st.pidsumkova(t), 'sumnivno')
