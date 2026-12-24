"""Аудит ЄДРСР: тести, додані за мутаційною перевіркою (22.12.2026). Тексти, номери й особи — вигадані.

Автор: В'ячеслав Плескач.

У ukhvaly_stan_sprav.py, zaholovky_akta.py, kliuch_spravy.py і stroky_porivniannia.py по одній вносилися штучні вади (умова, порівняння,
одне слово переліку у виразі); тут — перевірки там, де вади не помічав жоден тест. Переліки слів повторено незалежно від коду: якщо
слово зникне з виразу, тест не пройде.
"""
import contextlib
import datetime as dt
import io
import os
import sys
import tempfile
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_audyt_edrsr_raund11 as r11  # noqa: E402
import kliuch_spravy as ks  # noqa: E402
import zaholovky_akta as Z  # noqa: E402

try:
    import pandas as pd
except ImportError:
    pd = None

SUDDIA = "Вигаданий О. О."


@unittest.skipIf(pd is None, "немає pandas")
class Slova(unittest.TestCase):
    """Кожне слово переліків — окремо."""

    def setUp(self):
        import ukhvaly_stan_sprav as U
        self.U = U

    def usi(self, slova, fn):
        for x in slova:
            with self.subTest(x):
                fn(x)

    def test_kind(self):
        for x, ochik in (
                ("Відмовити у відкритті провадження у справі", "REFUSE_OPEN"), ("Відмовити в відкритті провадження", "REFUSE_OPEN"),
                ("У відкритті провадження за позовом ОСОБА_1 відмовити", "REFUSE_OPEN"), ("В відкритті провадження за позовом відмовити", "REFUSE_OPEN"),
                ("Передати справу за підсудністю до суду", "TRANSFER"), ("Передати справу за територіальною юрисдикцією", "TRANSFER"),
                ("Направити справу за підсудністю до суду", "TRANSFER"), ("Направити справу за територіальною підсудністю", "TRANSFER"),
                ("Закрити провадження у справі", "CLOSE"), ("Закрити підготовче провадження. Призначити розгляд", "HEARING"),
                ("Позовну заяву ОСОБА_1 залишити без розгляду", "LEAVE"), ("Позов ОСОБА_1 залишити без розгляду", "LEAVE"),
                ("Адміністративну справу залишити без розгляду", "LEAVE"), ("Залишити без розгляду позов ОСОБА_1", "LEAVE"),
                ("Залишити без розгляду адміністративну справу", "LEAVE"),
                ("Заяву про забезпечення позову залишити без розгляду", "SECURE"),
                ("Позовну заяву повернути", "RETURN"), ("Позов ОСОБА_1 повернути", "RETURN"), ("Повернути позивачу позовну заяву", "RETURN"),
                ("Відкрити провадження у справі", "OPEN"), ("Відкрити спрощене позовне провадження", "OPEN"),
                ("Прийняти позовну заяву до розгляду", "OPEN"), ("Відкрити апеляційне провадження", "APPEAL"),
                ("Прийняти справу до свого провадження", "ACCEPT"), ("Прийняти адміністративну справу № 1 до провадження", "ACCEPT"),
                ("Прийняти до свого провадження справу", "ACCEPT"), ("Прийняти до провадження справу", "ACCEPT"),
                ("Прийняти до розгляду справу № 115/7/25", "ACCEPT"),
                ("Прийняти до розгляду справу на стадії виконання рішення", "OTHER"),
                ("Залишити без руху", "NO_MOTION"), ("Зупинити провадження у справі", "SUSPEND"), ("Поновити провадження у справі", "RESUME"),
                ("Об'єднати справи", "JOIN"), ("Задовольнити самовідвід судді", "RECUSAL"), ("Відмовити у відводі: відвід необґрунтований", "RECUSAL"),
                ("Витребувати від установи відомості", "EVIDENCE"), ("Зобов'язати відповідача надати докази", "EVIDENCE"),
                ("Зобов'язати відповідача подати відомості", "EVIDENCE"),
                ("Розгляд проводити за правилами загального позовного провадження", "PROC_FORM"), ("Розгляд у порядку спрощеного позовного порядку", "PROC_FORM"),
                ("Призначити судове засідання на 10 січня", "HEARING"), ("Призначити справу до розгляду, розгляд — 10 січня", "HEARING"),
                ("Закрити підготовче засідання", "HEARING"),
                ("Виправити описку", "POST"), ("Виправити арифметичну помилку", "POST"), ("Роз'яснити рішення", "POST"),
                ("Встановити судовий контроль", "ENFORCE"), ("Прийняти звіт", "ENFORCE"), ("Видати виконавчий лист", "ENFORCE"),
                ("Визнати виконавчий документ таким, що не підлягає виконанню", "ENFORCE"), ("Замінити сторону: заміна сторони", "ENFORCE"),
                ("Провести заміну стягувача", "ENFORCE"), ("Провести заміну боржника", "ENFORCE"),
                ("Вжити заходів забезпечення", "SECURE"), ("Ухвала оскаржується до апеляційного суду", "APPEAL"),
                ("Залучити ОСОБА_1 до участі", "PARTY"), ("Допустити ОСОБА_1 як третьої особи", "PARTY"), ("Визнати третьою особою ОСОБА_1", "PARTY"),
                ("Клопотання задовольнити", "MOTION"), ("Заяву задовольнити", "MOTION"), ("Оголосити перерву", "OTHER")):
            with self.subTest(x):
                self.assertEqual(self.U.kind(x), ochik)

    def test_kind_bez_kintsevykh(self):
        for x in ("Закрити провадження", "Позов залишити без розгляду", "Позов повернути", "Передати за підсудністю", "Направити за підсудністю",
                  "Відмовити у відкритті"):
            with self.subTest(x):
                self.assertNotIn(self.U.kind(x, bez_kintsevykh=True), self.U.KINTSEVI)

    def test_skorochennia_ne_kinets_rechennia(self):
        self.usi(("м", "вул", "просп", "пр", "пр-т", "бульв", "бул", "буд", "кв", "оф", "обл", "р", "рр", "ст", "ч", "чч", "п", "пп", "гр", "грн", "коп",
                  "тис", "млн", "ім", "с", "смт", "корп", "пров", "пл", "к", "кім", "каб", "див", "ін", "т", "д", "о", "у", "год", "хв", "ун", "юр", "літ",
                  "під", "зал", "тел", "прим", "р-н", "абз", "О"),
                 lambda w: self.assertEqual(self.U.rechennia(f"Позов до ОСОБА_1 ({w}. Вигадане) повернути."), [f"Позов до ОСОБА_1 ({w}. Вигадане) повернути."]))
        self.assertEqual(self.U.rechennia("О. Вигадана подала позов. Суд"), ["О. Вигадана подала позов", "Суд"])
        self.assertEqual(self.U.rechennia("1. Закрити провадження. 2. Копію надіслати."), ["1. Закрити провадження", "2. Копію надіслати."])

    def test_sluzhbovi_rechennia(self):
        """Після речення про набрання сили чи оскарження дій суду вже немає."""
        self.usi(("Ухвала набирає законної сили негайно", "Ухвала суду може бути оскаржена", "Ухвала оскарженню не підлягає", "Ухвала є остаточною",
                  "Ухвала остаточна", "Апеляційна скарга на ухвалу подається", "Апеляційна скарга може бути подана", "Апеляційна скарга подається",
                  "Повний текст складено", "Суддя О. О. Вигаданий"),
                 lambda x: (self.assertEqual(self.U.kintsevi_dii(f"Клопотання задовольнити. {x}. Провадження у справі закрити."), []),
                            self.assertFalse(self.U.pozov_po_suti(f"Оголосити перерву. {x}. Позов задовольнити.")),
                            self.assertFalse(self.U.zaiavu_vyrisheno(f"Оголосити перерву. {x}. Заяву задовольнити.")),
                            self.assertFalse(self.U.postanova_po_suti(f"Оголосити перерву. {x}. Провадження закрити."))))

    def test_chastkovo(self):
        self.usi(("Зустрічний позов повернути", "Позов у частині стягнення пені залишити без розгляду", "Позов в цій частині залишити без розгляду",
                  "Позов в іншій частині залишити без розгляду", "Провадження щодо вимог про стягнення закрити", "Решту вимог залишити без розгляду, провадження закрити",
                  "Матеріали позовної заяви передати до суду для спільного розгляду"),
                 lambda x: self.assertEqual(self.U.kintsevi_dii(x + "."), []))

    def test_dopomizhni_zaiavy(self):
        """Повернення чи залишення без розгляду допоміжної заяви справи не закінчує й сумніву не дає."""
        self.usi(("забезпечення позову", "відводи", "відвід судді", "участь у режимі відеоконференції", "призначення експертизи", "витребування письмових матеріалів",
                  "залучення співвідповідача", "продовження процесуального строку", "перегляд заочного рішення", "виправлення описки", "відстрочення сплати",
                  "розстрочення сплати", "видачу виконавчого листа", "повернення виконавчого документа", "оскарження виконавчого напису",
                  "стан виконавчого провадження", "розподіл судових витрат", "сплату судового збору", "збільшення позовних вимог", "зменшення позовних вимог",
                  "зміну предмета позову", "зміну підстави позову", "ухвалення додаткового рішення", "зупинення розгляду", "поновлення провадження",
                  "приєднання доказів", "ознайомлення з матеріалами", "виклик свідка", "призначення перекладача", "відкладення розгляду",
                  "роз'яснення рішення", "правонаступництво", "заміну сторони", "заміну відповідача", "заміну позивача", "заміну стягувача", "заміну боржника"),
                 lambda x: self.assertEqual(self.U.kintsevi_dii(f"Заяву ОСОБА_1 про {x} повернути."), []))
        self.usi(("Заяву", "Скаргу", "Клопотання", "Подання"),
                 lambda x: self.assertEqual([d[:2] for d in self.U.kintsevi_dii(f"{x} ОСОБА_1 про встановлення факту повернути.")], [("RETURN", False)]))
        self.usi(("заяву", "скаргу", "клопотання", "подання"),
                 lambda x: (self.assertEqual([d[:2] for d in self.U.kintsevi_dii(f"Повернути ОСОБА_1 {x}.")], [("RETURN", False)]),
                            self.assertEqual([d[:2] for d in self.U.kintsevi_dii(f"Залишити без розгляду {x} ОСОБА_1.")], [("LEAVE", False)])))

    def test_predmet_spravy(self):
        self.usi(("Позовну заяву ОСОБА_1", "Позовні вимоги", "Позов ОСОБА_1", "Адміністративний позов", "Провадження у справі", "Цивільну справу", "Адміністративну справу",
                  "Господарську справу", "Кримінальну справу", "Кримінальне провадження", "Справу № 1", "Матеріали позову", "Уточнений позов"),
                 lambda x: self.assertEqual([d[:2] for d in self.U.kintsevi_dii(f"{x} залишити без розгляду.")], [("LEAVE", True)]))
        self.usi(("Залишити позовну заяву без розгляду", "Залишити справу без розгляду", "Залишити провадження без розгляду", "Залишити позов без розгляду",
                  "Суд ухвалює залишити матеріали без розгляду"), lambda x: self.assertEqual([d[:2] for d in self.U.kintsevi_dii(x + ".")], [("LEAVE", True)]))
        for x, d in (("Передати справу за підсудністю до Прикладного суду", "TRANSFER"), ("Направити матеріали за підсудністю до Прикладного суду", "TRANSFER"),
                     ("Повернути позов ОСОБА_1", "RETURN"), ("Закрити провадження", "CLOSE")):
            with self.subTest(x):
                self.assertEqual([z[:2] for z in self.U.kintsevi_dii(x + ".")], [(d, True)])

    def test_diia(self):
        for x, ochik in (
                ("Відмовлено у відкритті провадження", "REFUSE_OPEN"), ("У відкритті провадження за позовом відмовити", "REFUSE_OPEN"),
                ("Відмовлено у видачі судового наказу про стягнення", "REFUSE_OPEN"),
                ("У задоволенні клопотання про закриття — відмовити, провадження не закрити", None), ("Клопотання закрити провадження залишити без задоволення", None),
                ("Клопотання закрити провадження відмовити", None),
                ("Припинити провадження у справі", "CLOSE"), ("Провадження у справі № 1 припинити", "CLOSE"), ("Припинити виконавче провадження", None),
                ("Закрити підготовче провадження", None), ("Закрити судове засідання у провадженні", None), ("Закрити розгляд заяви у провадженні", None),
                ("Матеріали скерувати за підсудністю до суду", "TRANSFER"), ("Справу надіслати за підсудністю до суду", "TRANSFER"),
                ("Позовну заяву направити до Прикладного суду", "TRANSFER"), ("Справу передати за юрисдикцією", "TRANSFER"),
                ("Справу передати на розгляд Прикладному суду", "TRANSFER"), ("Справу передати для розгляду Прикладному суду", "TRANSFER"),
                ("Направити за підсудністю", "TRANSFER"), ("Скерувати за підсудністю", "TRANSFER"), ("Надіслати за підсудністю", "TRANSFER"),
                ("Передати справу для визначення підсудності", "TRANSFER?"), ("Надіслати справу для визначення підсудності", "TRANSFER?"),
                ("Направити справу для визначення підсудності", "TRANSFER?"), ("Скерувати матеріали: питання про підсудність", "TRANSFER?"),
                ("Справу передати до Верховного Суду", "TRANSFER?"),
                ("Повернути позов", "RETURN")):
            with self.subTest(x):
                self.assertEqual(self.U.kintseva_diia(x), ochik)

    def test_ne_peredacha(self):
        self.usi(("Справу передати до архіву суду", "Справу разом з апеляційною скаргою направити до суду", "Матеріали витребувані справи надіслати до суду",
                  "Справу передати для експертизи до суду", "Справу передати до відділу суду", "Справу передати до канцелярії суду", "Справу передати до апарату суду",
                  "Справу передати секретарю суду", "Справу передати для повторного розподілу до суду", "Справу передати для автоматизованого розподілу до суду"),
                 lambda x: self.assertIsNone(self.U.kintseva_diia(x)))

    def test_ne_povernennia_zaiavy(self):
        self.usi(("судовий збір", "сплачені кошти", "кошти", "заставу", "майно", "речові докази", "з держави суму", "за належністю", "власнику авто", "володільцю"),
                 lambda x: self.assertIsNone(self.U.kintseva_diia(f"Повернути {x}")))
        self.assertIsNone(self.U.kintseva_diia("Судовий збір ОСОБА_1 повернути"))

    def test_apeliatsiina_skarha(self):
        for x, ochik in (("Апеляційну скаргу ОСОБА_1 повернути", "RETURN"), ("Апеляційну скаргу ОСОБА_1 залишити без розгляду", "LEAVE"),
                         ("Апеляційну скаргу визнати неподаною та повернути без розгляду", "RETURN"),
                         ("Відмовити у прийнятті апеляційної скарги", "RETURN")):
            with self.subTest(x):
                self.assertEqual([z[:2] for z in self.U.kintsevi_dii(x + ".")], [(ochik, True)])
        for x in ("Апеляційну скаргу ОСОБА_1 залишити без задоволення", "Апеляційну скаргу ОСОБА_1 задовольнити"):
            with self.subTest(x):
                self.assertEqual(self.U.vyd_akta("Ухвала", r11.akt(x + "."))[0], "DECISION")

    def test_ne_osnovne(self):
        """Кінцеві слова є, але предмет — не справа: лише сумнів."""
        self.usi(("Закрити виконавче провадження", "Виконавче провадження № 1 закрити", "Закрити провадження з розгляду заяви про відвід",
                  "Закрити провадження із розгляду клопотання про відвід", "Питання, чи закрити провадження, вирішити", "Не закрити провадження у справі",
                  "Відмовити у прийнятті заяви про збільшення вимог", "Відмовити у прийнятті заяви про зменшення вимог", "Відмовити у прийнятті заяви про зміну вимог",
                  "Відмовити у прийнятті заяви про відмову від позову", "Відмовити у прийнятті заяви про уточнення вимог", "Відмовити у прийнятті відмови від позову",
                  "Закрити провадження за заявою про перегляд рішення", "Закрити провадження з розгляду клопотання про експертизу",
                  "Закрити провадження із заяви про забезпечення", "Закрити провадження по поданню про відвід", "Закрити провадження за заявою у відводі",
                  "Закрити провадження за заявою, поданою за нововиявленими обставинами", "Закрити провадження за нововиявленими обставинами",
                  "Закрити провадження за заявою про розподіл судових витрат", "Провадження закрити щодо позивача ОСОБА_1", "Провадження закрити щодо відповідача",
                  "Провадження щодо ОСОБА_1 закрити і продовжити щодо ОСОБА_2", "Позов третьої особи повернути",
                  "Скасувати ухвалу, якою провадження закрити", "Скасувати рішення і провадження закрити", "Скасувати постанову, провадження закрити",
                  "Закрити неможливо провадження", "Повернути неможливо позов", "Передати неможливо справу до суду"),
                 lambda x: self.assertTrue(all(not d[1] for d in self.U.kintsevi_dii(x + ".")), x))

    def test_vypravlennia_i_tsytaty(self):
        self.usi(("Виправити описку", "Заяву про виправлення описки задовольнити", "Роз'яснити резолютивну частину", "Роз'яснити ухвалу", "Роз'яснити рішення",
                  "Роз'яснити постанову", "Роз'яснити судове рішення", "Скасувати ухвалу", "Скасувати рішення", "Скасувати постанову"),
                 lambda x: self.assertTrue(self.U._VYPRAVLENNIA.search(x)))
        for l, p in ("«»", "„“", "„”", "“”", '""'):
            with self.subTest(l + p):
                self.assertEqual(self.U.bez_tsytat(f"а {l}закрити{p} б"), ("а   б", False))
        self.usi(("викласти у новій редакції", "замість іншого", "читати як слід"),
                 lambda x: self.assertTrue(all(not d[1] for d in self.U.kintsevi_dii(f"Виправити: провадження закрити, {x}."))))

    def test_vydacha_nakazu(self):
        self.usi(("скасування судового наказу", "дублікат", "описку"), lambda x: self.assertFalse(self.U.pro_vydachu_nakazu(f"Заяву у видачі судового наказу про {x}")))
        self.assertFalse(self.U.pro_vydachu_nakazu("У видачі судового наказу: скасувати наказ"))
        self.assertFalse(self.U.pro_vydachu_nakazu("Про видачу судового наказу; наказ суду визнати таким, що не підлягає виконанню"))

    def test_postanova_po_suti(self):
        self.usi(("ОСОБА_1 визнати винним", "ОСОБА_1 визнати винною", "Осіб визнати винними", "ОСОБА_1 визнати винуватим", "Притягнути ОСОБА_1 до відповідальності",
                  "Провадження закрити", "На ОСОБА_1 накладено стягнення", "Наклавши на ОСОБА_1 штраф", "Накласти на ОСОБА_1 штраф", "Накласти стягнення",
                  "Звільнити ОСОБА_1 від відповідальності", "Позов задовольнити", "Позов задоволити", "У позові — позов відмовити", "Позов залишити без задоволення",
                  "У задоволенні адміністративного позову відмовити", "Апеляційну скаргу задовольнити", "Апеляційну скаргу задоволити",
                  "Апеляційне подання залишити без задоволення", "Апеляційну скаргу залишити без розгляду", "Апеляційну скаргу повернути",
                  "Апеляційну скаргу відхилити і відмовити", "Рішення суду скасувати", "Ухвалу суду змінити", "Постанову суду залишити без змін", "Вирок залишити без змін",
                  "Матеріали повернути до поліції", "Протокол направити до поліції", "Справу надіслати до поліції", "Матеріали передати", "Матеріали скерувати",
                  "Повернути матеріали", "Направити протокол", "Надіслати справу", "Передати матеріали", "Скерувати матеріали",
                  "Застосувати захід впливу", "Застосувати заходи виховного характеру: заходи виховного впливу", "Застосувати до ОСОБА_1 примусові заходи"),
                 lambda x: self.assertTrue(self.U.postanova_po_suti(x + "."), x))
        self.usi(("Виправити описку у постанові про закриття: провадження закрити", "Розстрочити штраф, на який накладено стягнення",
                  "Відстрочити штраф, накладений як стягнення: накласти штраф", "Накласти арешт на майно", "Заяву про виправлення описки у справі про накладення штрафу: накласти штраф",
                  "Оголосити перерву. Якщо особа не з'явиться, провадження закрити"), lambda x: self.assertFalse(self.U.postanova_po_suti(x + "."), x))

    def test_provadzhennia_za_zaiavoiu(self):
        self.usi(("6", "4-с", "1-в", "1-о", "2-п", "2-с", "2-в", "2-во", "2-др", "2-р", "2-і", "2-и", "2-ві", "2-з", "2-зз", "2-сз", "2-нк", "2-к", "2-від"),
                 lambda i: self.assertEqual(self.U.vyd_akta("Ухвала", r11.akt("Заяву ОСОБА_1 задовольнити."), f"{i}/115/1/25")[1], "VYRISHENO"))
        self.usi(("2", "2-о", "2-а", "2-н", "1-кп", "1-кс", "3"),
                 lambda i: self.assertEqual(self.U.vyd_akta("Ухвала", r11.akt("Заяву ОСОБА_1 задовольнити."), f"{i}/115/1/25")[1], ""))
        self.usi(("Залишити без руху заяву. Заяву задовольнити.", "Відкрити провадження. Заяву задовольнити.", "Прийняти справу до свого провадження. Заяву задовольнити."),
                 lambda x: self.assertEqual(self.U.vyd_akta("Ухвала", r11.akt(x), "6/115/1/25")[1], ""))

    def test_zaiavu_vyrisheno(self):
        self.usi(("Заяву задовольнити", "Подання задовольнити", "Скаргу задовольнити", "Клопотання відмовити", "Скаргу залишити без задоволення",
                  "Заяву залишити без розгляду", "Заяву повернути", "Заяву передати до суду", "У задоволенні скарги відмовити", "Задовольнити заяву: заяву задовольнити"),
                 lambda x: self.assertTrue(self.U.zaiavu_vyrisheno(x + ".")))
        self.usi(("участь у режимі відеоконференції", "експертизу", "витребування", "самовідвод", "відвід", "ознайомлення", "залучення особи", "відкладення",
                  "участь у судовому засіданні", "приєднання доказів", "допит свідка", "зупинення", "поновлення строку", "продовження строку", "повідомлення сторін",
                  "забезпечення позову", "допуск третьої особи", "тимчасового доступу до речей"),
                 lambda x: self.assertFalse(self.U.zaiavu_vyrisheno(f"Заяву про {x} задовольнити.")))
        self.assertFalse(self.U.zaiavu_vyrisheno("Оголосити перерву."))
        self.assertFalse(self.U.zaiavu_vyrisheno("Заяву призначити до розгляду."))
        self.assertFalse(self.U.zaiavu_vyrisheno("Суд вирішив задовольнити."))

    def test_pozov_po_suti(self):
        self.usi(("Позов задовольнити", "Позовну заяву задовольнити", "Позовні вимоги відмовити", "Адміністративний позов задовольнити", "У задоволенні позову відмовити",
                  "У задоволенні позовних вимог відмовити", "У задоволенні адміністративного позову відмовити"),
                 lambda x: self.assertTrue(self.U.pozov_po_suti(x + ".")))
        self.assertFalse(self.U.pozov_po_suti("Зустрічний позов прийняти. Позов у частині пені задовольнити."))
        self.usi(("Залишити без руху. Позов задовольнити.", "Відкрити провадження у справі. Позов задовольнити.", "Прийняти справу до свого провадження. Позов задовольнити."),
                 lambda x: self.assertEqual(self.U.vyd_akta("Ухвала", r11.akt(x))[1], ""))

    def test_forma_rishennia_zi_zmistom_ukhvaly(self):
        for x, vyd in (("Відкрити провадження у справі", "OPEN"), ("Прийняти справу до свого провадження", "ACCEPT"), ("Позовну заяву залишити без руху", "NO_MOTION"),
                       ("Зупинити провадження у справі", "SUSPEND"), ("Поновити провадження у справі", "RESUME"), ("Призначити судове засідання", "HEARING"),
                       ("Перейти до спрощеного позовного провадження", "PROC_FORM"), ("Витребувати відомості", "EVIDENCE"), ("Об'єднати справи", "JOIN"),
                       ("Прийняти самовідвід", "RECUSAL")):
            for forma in ("Рішення", "Додаткове рішення"):
                with self.subTest(x + forma):
                    self.assertEqual(self.U.vyd_akta(forma, r11.akt(x + "."))[:2], (vyd, "DECISION"))
        self.usi(("Позов задовольнити", "Позов задоволити", "Відмовити у позові", "Стягнути з ОСОБА_1 борг", "Визнати договір недійсним", "Розірвати шлюб",
                  "Зобов'язати установу вчинити дії", "Встановити факт", "Усиновити дитину", "Позбавити батьківських прав", "Скасувати рішення установи",
                  "Ухвалити додаткове рішення", "Накласти стягнення", "Притягнути до відповідальності", "Звільнити від сплати", "Провадження закрити", "Виправити помилку",
                  "Роз'яснити рішення", "Змінити договір", "Замінити сторону", "Поділити майно", "Виселити ОСОБА_1", "Оголосити особу померлою", "Повернути майно",
                  "Рішення залишити без змін", "Позов залишити без розгляду"),
                 lambda x: self.assertEqual(self.U.vyd_akta("Рішення", r11.akt(f"{x}, призначити судове засідання."))[:2], ("DECISION", "")))

    def test_inshi_umovy(self):
        k = self.U.kind
        self.usi(("Ухвала набирає законної сили, апеляційний суд", "Ухвала може бути оскаржена до апеляційного суду", "Ухвала оскаржується до апеляційного суду",
                  "Апеляційна скарга може бути подана", "Апеляційна скарга подається"),
                 lambda x: self.assertEqual(k(f"Відкрити провадження у справі. {x}."), "OPEN"))
        self.usi(("без задоволення", "без розгляду", "повернути"), lambda x: self.assertNotEqual(k(f"Скасувати заочне рішення; заяву {x}"), "RESUME"))
        self.usi(("зустрічну ", "уточнену ", "змінену ", "збільшену ", "зменшену "), lambda x: self.assertNotEqual(k(f"Прийняти до розгляду позов у частині ({x})"), "OPEN"))
        self.assertNotEqual(k("Прийняти до розгляду позовну заяву третьої особи"), "OPEN")
        self.assertEqual(k("Клопотання задовольнити. Позовну заяву ОСОБА_1 прийняти до розгляду"), "OPEN")
        self.assertEqual(k("Закрити провадження за скаргою. " + "а" * 80 + " підготовче"), "CLOSE")
        self.assertEqual(k("Позивачу позовну заяву повернути"), "RETURN")
        self.assertEqual([d[:2] for d in self.U.kintsevi_dii("Заяву про повернення судового збору залишити без розгляду.")], [])
        self.assertEqual([d[:2] for d in self.U.kintsevi_dii("Зустрічну позовну заяву повернути.")], [])
        for x in ("Закрити провадження з розгляду заяви", "Закрити провадження із розгляду клопотання", "Закрити провадження із розгляду заяви", "Закрити провадження з розгляду клопотання"):
            self.assertEqual([d[1] for d in self.U.kintsevi_dii(x + " про відвід.")], [False])
        self.usi(("зменшення", "уточнення"), lambda x: self.assertEqual([d for d in self.U.kintsevi_dii(f"Відмовити у прийнятті заяви про {x} вимог.") if d[1]], []))
        self.assertEqual(self.U.kintseva_diia("Припинити провадження за заявою"), "CLOSE")
        self.assertIsNone(self.U.kintseva_diia("Виконавче провадження припинити"))
        self.assertIsNone(self.U.kintseva_diia("У задоволенні клопотання про закриття провадження — провадження закрити"))
        self.assertEqual(self.U.kintseva_diia("Матеріали передати доПрикладного суду"), "TRANSFER")

    def test_sumnivni_vydy(self):
        """Повернення чи відмова після відкриття — може стосуватися іншої заяви, якщо раніше (чи того самого дня) справу не закрито."""
        def sumn(*akty):
            g = pd.DataFrame([dict(kind=x, d=pd.Timestamp(f"2025-01-{d:02d}")) for x, d in akty])
            return [(i, x) for i, x, _ in self.U.sumnivni_vydy(g, {"OPEN", "ACCEPT"}, self.U.KINTSEVI | {"DECISION"})]
        for x in ("RETURN", "REFUSE_OPEN"):
            with self.subTest(x):
                self.assertEqual(sumn(("OPEN", 10), (x, 15)), [(1, "MOTION")])
                self.assertEqual(sumn(("OPEN", 10), (x, 10)), [(1, "MOTION")])
                self.assertEqual(sumn((x, 5), ("OPEN", 10)), [])
                self.assertEqual(sumn((x, 5)), [])
                self.assertEqual(sumn(("OPEN", 10), ("CLOSE", 12), (x, 15)), [])
                self.assertEqual(sumn(("OPEN", 10), ("CLOSE", 15), (x, 15)), [])
                self.assertEqual(sumn(("OPEN", 10), ("CLOSE", 10), (x, 15)), [])
                self.assertEqual(sumn(("OPEN", 10), (x, 15), ("CLOSE", 20)), [(1, "MOTION")])
                self.assertEqual(sumn(("CLOSE", 5), ("OPEN", 10), (x, 15)), [(2, "MOTION")])
                self.assertEqual(sumn(("OPEN", 10), ("REFUSE_OPEN", 12), (x, 15)), [(1, "MOTION"), (2, "MOTION")])
        self.assertEqual(self.U.provadzhennia_pislia(pd.DataFrame(dict(kind=["DECISION"])), pd.DataFrame(dict(kind=["POST"]))), "не встановлено (таблиця видів до 1.7.0)")
        self.assertEqual(self.U.provadzhennia_pislia(pd.DataFrame(), pd.DataFrame()), "")

    def test_bez_rezoliutyvnoi(self):
        def v(x):
            return self.U.vyd_akta("Ухвала", "УХВАЛА Суддя розглянув матеріали справи. " + "обставини викладено. " * 30 + x)[1]
        self.usi(("задовольнити", "відмовити", "стягнути", "закрити", "повернути", "передати", "направити", "надіслати", "скерувати", "без розгляду"),
                 lambda x: self.assertEqual(v(f"Слід {x} усе."), "VYRISHENO"))
        self.usi(("надіслати суду", "надіслати до суду", "надіслати учасникам", "надіслати відзив", "надіслати докази"), lambda x: self.assertEqual(v(f"Прошу {x}."), ""))


@unittest.skipIf(pd is None, "немає pandas")
class Chytannia(unittest.TestCase):
    def setUp(self):
        import ukhvaly_stan_sprav as U
        self.U = U
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = t.name

    def shliakh(self, n):
        return os.path.join(self.t, n)

    def tykho(self, fn, *a):
        self.err, self.out = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(self.out), contextlib.redirect_stderr(self.err):
            return fn(*a)

    def test_html(self):
        for teg in ("html", "meta", "body", "!--"):
            with self.subTest(teg):
                self.assertNotIn("<", self.U.clean(f"<{teg}>УХВАЛИВ</{teg}> позов &amp; скарга <b>закрити</b> -->"))
        for teg in ("style", "script", "head"):
            with self.subTest(teg):
                self.assertNotIn("зайве", self.U.clean(f"<html><{teg}>зайве</{teg}><p>УХВАЛИВ</p></html>"))
        self.assertEqual(self.U.clean("якщо a < b і c > d"), "якщо a < b і c > d")

    def test_uhv_naskrizno(self):
        """meta + тексти → таблиця видів: кожна форма, відсутній текст, короткий текст, номер провадження."""
        t = self.shliakh("t")
        os.makedirs(t)
        akty = {"1": ("Ухвала", "Провадження № 2/115/4/25 " + r11.akt("Відкрити провадження у справі.")), "2": ("Рішення", r11.akt("Позов задовольнити.")),
                "3": ("Ухвала", None), "4": ("Вирок", None), "5": ("Ухвала", "коротко"), "6": ("Судовий наказ", None), "7": ("Рішення", None),
                "8": ("Ухвала", "Провадження № 6/115/9/25 " + r11.akt("Заяву ОСОБА_1 про видачу документа задовольнити."))}
        for i, (_, x) in akty.items():
            if x:
                with open(os.path.join(t, i + ".txt"), "w", encoding="utf-8") as f:
                    f.write(x)
        pd.DataFrame([dict(doc_id=i, cause_num="115/7/25", adjudication_date="2025-01-10", judgment_form=f) for i, (f, _) in akty.items()]
                     ).to_csv(self.shliakh("m.tsv"), sep="\t", index=False)
        self.tykho(self.U.run_uhv, [self.shliakh("m.tsv"), t, self.shliakh("k.tsv")])
        k = pd.read_csv(self.shliakh("k.tsv"), sep="\t", dtype=str, keep_default_na=False).set_index("doc_id")
        self.assertEqual(k.kind.to_dict(), {"1": "OPEN", "2": "DECISION", "3": "NOTEXT", "4": "DECISION", "5": "NOTEXT", "6": "DECISION", "7": "DECISION",
                                              "8": "APPEAL"})     # слова про порядок оскарження; на стан справи цей вид не впливає
        self.assertEqual((k.nomer_provadzhennia["1"], k.nomer_provadzhennia["3"]), ("2/115/4/25", ""))
        self.assertIn("Відкрити провадження", k.res["1"])
        self.assertEqual(k.vyd_inshyi.to_dict(), {**dict.fromkeys("1234567", ""), "8": "VYRISHENO"})
        self.assertEqual({i for i, x in k.vyd_prymitka.items() if "тексту немає" in x}, {"4", "6", "7"})

    def test_skhema_tablyts(self):
        def pomylka(riadky, vyd="k.tsv", **kw):
            p = self.shliakh(vyd)
            pd.DataFrame(riadky).to_csv(p, sep="\t", index=False)
            with self.assertRaises(SystemExit) as e:
                self.U.chytaty_tablytsiu(p, ("doc_id", "cause_num", "adjudication_date"), "проба", **kw)
            return str(e.exception)
        dobryi = dict(doc_id="1", cause_num="1/1/25", adjudication_date="2025-01-10", kind="OPEN")
        self.assertIn("немає колонок doc_id", pomylka([{k: v for k, v in dobryi.items() if k != "doc_id"}]))
        self.assertIn("doc_id 'x1' — не число", pomylka([dict(dobryi, doc_id="x1")], z_doc_id=True))
        self.assertIn("дата ухвалення '10.01.2025' (1)", pomylka([dict(dobryi, adjudication_date="10.01.2025")]))
        self.assertIn("вид ухвали 'XXX' — невідомий", pomylka([dict(dobryi, kind="XXX")], z_kind=True))
        self.assertIn("pickle", pomylka([dobryi], "k.pkl"))
        self.assertIn("pickle", pomylka([dobryi], "k.pickle"))
        with open(self.shliakh("p.tsv"), "wb") as f:
            f.write(b"\x80\x04.")
        with self.assertRaises(SystemExit):
            self.U.chytaty_tablytsiu(self.shliakh("p.tsv"), (), "проба")
        for vyd in ("DECISION NOTEXT REFUSE_OPEN TRANSFER CLOSE LEAVE RETURN OPEN ACCEPT NO_MOTION SUSPEND RESUME JOIN RECUSAL EVIDENCE PROC_FORM HEARING POST "
                    "ENFORCE SECURE APPEAL PARTY MOTION OTHER").split():
            self.assertIn(vyd, self.U.KINDS_VIDOMI)
        for imia, ochik in (("a.pkl", "a.tsv"), ("a.pickle", "a.tsv"), ("a.tsv", "a.tsv")):
            self.assertEqual(self.tykho(self.U.zapysaty_tablytsiu, pd.DataFrame([dobryi]), self.shliakh(imia)), self.shliakh(ochik))
        with open(self.shliakh("a.tsv"), encoding="utf-8") as f:
            self.assertEqual(f.readline(), "doc_id\tcause_num\tadjudication_date\tkind\n")

    def test_protokoly_i_zvirka(self):
        prot = dict(date_any="2025-01-20 10:00", case_number="115/7/25", reporting_judge="Інший І. І.")

        def fail(n, *r):
            p = self.shliakh(n)
            pd.DataFrame(r).to_csv(p, sep="\t", index=False)
            return p
        p = fail("p.tsv", prot)
        self.assertIsNone(self.U.chytaty_protokoly(None))
        for kol in prot:
            with self.assertRaises(SystemExit) as e:
                self.U.chytaty_protokoly(fail("x.tsv", {k: v for k, v in prot.items() if k != kol}))
            self.assertIn("немає колонки " + kol, str(e.exception))
        for kol in ("doc_id_ostannikh_aktiv", "lyshe_zvirka", "prychyny"):
            with self.assertRaises(SystemExit) as e:
                self.U.chytaty_protokoly(fail("x.tsv", dict(prot, **{kol: ""})))
            self.assertIn("Кандидати неповні", str(e.exception))
        r = self.U.chytaty_protokoly(p, self.shliakh("z.tsv")) if fail("z.tsv", dict(prot, zvireno_doc_id="5")) else None
        self.assertEqual([(d, x["zvireno_doc_id"]) for d, x in r["115/7/25"]], [(pd.Timestamp("2025-01-20"), "5")])
        for z, ochik in ((prot, "бракує полів"), (dict(prot, zvireno_doc_id="5", reporting_judge="Третій"), "змінено, відсутній")):
            with self.assertRaises(SystemExit) as e:
                self.U.chytaty_protokoly(p, fail("z.tsv", z))
            self.assertIn(ochik, str(e.exception))
        with self.assertRaises(SystemExit) as e:
            self.U.chytaty_protokoly(fail("p2.tsv", dict(prot, zvireno_doc_id="6")), fail("z.tsv", dict(prot, zvireno_doc_id="5")))
        self.assertIn("Суперечливі", str(e.exception))
        d = pd.Timestamp("2025-01-20")
        self.assertEqual([len(self.U.prot_vid(self.U.chytaty_protokoly(p), "115/7/25", *z)) for z in
                          ((d, d), (d + pd.Timedelta(days=1), d + pd.Timedelta(days=2)), (d - pd.Timedelta(days=2), d - pd.Timedelta(days=1)))], [1, 0, 0])

    def test_na_zvirku(self):
        r = dict(sprava="1", suddia="а", ostannii_akt_suddi="", doc_id_ostannikh_aktiv="", prychyny="", lyshe_zvirka="так", hrupa_zvirky="", dzherelo_daty="",
                 zbih_provadzhennia="", nomer_provadzhennia_aktiv="", zvireno_doc_id="")
        c = self.shliakh("c.tsv")
        self.assertEqual(self.tykho(self.U.zapysaty_na_zvirku, [r, dict(r, lyshe_zvirka="ні")], c), c + ".peredacha_na_zvirku.tsv")
        self.assertIn("лише без звірки — 1)", self.out.getvalue())
        self.assertNotIn("перевіряти першими", self.out.getvalue())
        self.tykho(self.U.zapysaty_na_zvirku, [dict(r, hrupa_zvirky=self.U.HRUPA_DEN_AKTA), r, r], c)
        self.assertIn("з них 1 — ", self.out.getvalue())
        with open(c + ".peredacha_na_zvirku.tsv", encoding="utf-8") as f:
            self.assertEqual(f.readline().split("\t")[0], "sprava")
        self.assertIsNone(self.tykho(self.U.zapysaty_na_zvirku, [], c))
        self.assertFalse(os.path.exists(c + ".peredacha_na_zvirku.tsv"))

    def test_suddia(self):
        for a in ("Вигадько С. В.", "Вигадько С.В.", "С. В. Вигадько", "С.В. Вигадько", "Вигадько СВ", "Вигадько Сергій Володимирович", "Сергій Володимирович Вигадько", "ВИГАДЬКО С. В."):
            with self.subTest(a):
                self.assertEqual(self.U.kliuch_suddi(a), ("вигадько", "св"))
        self.assertEqual(self.U.kliuch_suddi(""), ("", ""))
        self.assertEqual(self.U.kliuch_suddi("Анжеліка БАБИЧ"), ("бабич", "а"))
        self.assertEqual(self.U.kliuch_suddi("Вигадько"), ("вигадько", ""))
        self.assertFalse(self.U.toi_samyi_suddia("", ""))

    def test_nomery_v_akti(self):
        for x in ("Провадження №", "провадження", "пров. №", "пр. №", "н/п", "п/с", "Провадження: №", "Провадження N", "Провадження № №"):
            with self.subTest(x):
                self.assertEqual(self.U.nomery_v_akti(f"Справа № 115/7/25 {x} 2/115/4/25 УХВАЛА", "115/7/25"), "2/115/4/25")
        self.assertEqual(self.U.nomery_v_akti("УХВАЛА 2/115/4/25"), "~2/115/4/25")
        self.assertEqual(self.U.nomery_v_akti("Справа № 2-368/11 УХВАЛА", "2-368/11"), "")

    def test_prychyny_protokolu(self):
        d = pd.Timestamp("2025-01-20")
        dobryi = dict(reporting_judge="Інший І. І.", protocol_type="Протокол повторного автоматизованого розподілу", zvireno_doc_id="1", court_code="115",
                      proc_number="2/115/4/25", distribution_start="2025-01-20 10:00", date_any="2025-01-20 10:00")

        def p(day=d, **zminy):
            return self.U.prychyny_protokolu(day, dict(dobryi, **zminy), pd.Timestamp("2025-01-10"), {"115"}, {"1"})
        self.assertEqual(p(), [])
        for zminy, ochik in ((dict(day=pd.NaT), "немає дати протоколу"), (dict(day=pd.Timestamp("2025-01-10")), "того самого дня"),
                             (dict(reporting_judge=""), "немає судді-доповідача"), (dict(protocol_type=""), "немає виду протоколу"),
                             (dict(zvireno_doc_id=""), "ручна звірка"), (dict(zvireno_doc_id="9"), "не акт цього судді"), (dict(court_code=""), "немає коду суду"),
                             (dict(court_code="0"), "некоректний код суду"), (dict(court_code="116"), "не збігається з судом"),
                             (dict(proc_number=" "), "немає номера провадження"), (dict(distribution_start=""), "дата розподілу порожня"),
                             (dict(protocol_type="Протокол автоматизованого розподілу"), "не повторний розподіл"),
                             (dict(protocol_type="Повторного визначення слідчого судді"), "не повторний розподіл"),
                             (dict(protocol_type="Повторний розподіл, апеляція"), "апеляція, касація чи відвід"),
                             (dict(protocol_type="Повторний розподіл, касація"), "апеляція, касація чи відвід"),
                             (dict(protocol_type="Повторний розподіл, відвід"), "апеляція, касація чи відвід")):
            with self.subTest(str(zminy)):
                r = p(**zminy)
                self.assertEqual(len(r), 1, r)
                self.assertIn(ochik, r[0])
        self.assertEqual([self.U.dzherelo_daty(x) for x in (dict(distribution_start="1", entry_date="1"), dict(entry_date="1", doc_create_date="1"),
                                                            dict(doc_create_date="1"), {})],
                         ["дата розподілу", "дата внесення (дата розподілу невідома)", "дата створення документа (дата розподілу невідома)", "немає дати"])


@unittest.skipIf(pd is None, "немає pandas")
class Stan(unittest.TestCase):
    """Межі дат, колонки результату й роль протоколів у run_cases."""

    def setUp(self):
        import ukhvaly_stan_sprav as U
        self.U = U
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = t.name

    def f(self, n, riadky, **kw):
        p = os.path.join(self.t, n)
        pd.DataFrame(riadky).to_csv(p, sep="\t", index=False, **kw)
        return p

    def akt(self, i, kind, d, **kw):
        return dict(dict(doc_id=str(i), court_code="0115", cause_num="115/7/25", judge=SUDDIA, kind=kind, adjudication_date=f"2025-01-{d:02d}", status="1",
                         judgment_form="Рішення" if kind == "DECISION" else "Ухвала", nomer_provadzhennia="2/115/4/25", vyd_inshyi="", vyd_prymitka=""), **kw)

    def pr(self, d, **kw):
        den = f"2025-01-{d:02d} 10:00:00"
        return dict(dict(date_any=den, court_code="115", case_number="115/7/25", proc_number="2/115/4/25", protocol_type="Протокол повторного автоматизованого розподілу",
                         distribution_start=den, entry_date=den, doc_create_date=den, reporting_judge="Інший І. І.", zvireno_doc_id="1"), **kw)

    def stan(self, vydy, sud=None, prot=None, end="2025-01-20", bez=(), sud_bez=(), vykhid="c.tsv"):
        k = self.f("k.tsv", [{x: y for x, y in z.items() if x not in bez} for z in vydy])
        a = self.f("a.tsv", [{x: y for x, y in z.items() if x not in ("kind", "nomer_provadzhennia", "vyd_inshyi", "vyd_prymitka", *sud_bez)} for z in (sud or vydy)])
        c = os.path.join(self.t, vykhid)
        argv = [k, a, SUDDIA, c, *([end] if end else [])] + (["--protokoly", self.f("p.tsv", prot)] if prot is not None else [])
        self.out, self.err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(self.out), contextlib.redirect_stderr(self.err):
            self.U.run_cases(argv)
        self.r = pd.read_csv(os.path.splitext(c)[0] + ".tsv", sep="\t", dtype=str, keep_default_na=False).iloc[0]
        return self.r.stan

    def test_mezhi_dat(self):
        """Акт дня END враховується, наступного дня — ні; те саме для актів інших суддів і вилучених."""
        v = [self.akt(1, "OPEN", 10), self.akt(2, "DECISION", 20)]
        self.assertEqual(self.stan(v), "завершена")
        self.assertEqual(self.stan(v, end="2025-01-19"), "незавершена")
        self.assertEqual(self.stan(v, end=None), "завершена")
        self.stan(v, end="2025-01-21")
        self.assertEqual((self.r.age, self.r.idle, self.r.dur, self.r.maxgap, self.r.nuhv, self.r.nrish, self.r.ndocs), ("11", "1", "10", "10.0", "1", "1", "2"))
        self.assertIn("стан не встановлено 0", self.out.getvalue())
        self.assertNotIn("недостатньо доказів", self.out.getvalue())
        inshyi = self.akt(3, "OTHER", 20, judge="Інший І. І.")
        self.assertEqual(self.stan(v[:1], v[:1] + [inshyi]), "не встановлено")
        self.assertIn("(протоколи не задано: --protokoly)", self.r.pidstava)
        self.assertIn("стан не встановлено 1", self.out.getvalue())
        self.assertIn("недостатньо доказів", self.out.getvalue())
        self.assertEqual(self.stan(v[:1], v[:1] + [inshyi], prot=[self.pr(5)]), "не встановлено")
        self.assertNotIn("--protokoly", self.r.pidstava)
        self.assertEqual(self.stan(v[:1], v[:1] + [inshyi], end="2025-01-19"), "незавершена")
        self.assertEqual(self.r.maxgap, "0")
        vyl = self.akt(4, "DECISION", 20, status="0")
        self.assertEqual(self.stan(v[:1], v[:1] + [vyl]), "не встановлено")
        self.assertEqual(self.stan(v[:1], v[:1] + [vyl], end="2025-01-19"), "незавершена")
        self.assertEqual(self.stan(v[:1], v), "не встановлено")
        self.assertIn("бракує актів судді", self.r.pidstava)
        self.assertEqual(self.r.zvirka_aktiv, "розбіжність")

    def test_vydy_z_pravylamy(self):
        for x in ("OPEN", "ACCEPT"):
            self.assertEqual(self.stan([self.akt(1, x, 10)]), "незавершена")
        for x in ("POST", "ENFORCE", "APPEAL"):
            self.assertEqual(self.stan([self.akt(1, "OPEN", 10), self.akt(2, "CLOSE", 12), self.akt(3, x, 15)]), "завершена")
        self.assertEqual(self.stan([self.akt(1, "OPEN", 10), self.akt(2, "CLOSE", 12), self.akt(3, "MOTION", 12)]), "завершена")
        self.stan([self.akt(1, "OPEN", 10), self.akt(2, "CLOSE", 12), self.akt(3, "NOTEXT", 15)])
        self.assertEqual(self.r.pidstava, "вид акта не встановлено: 3")
        self.assertEqual(self.stan([self.akt(1, "OPEN", 10), self.akt(2, "CLOSE", 15, vyd_inshyi="VYRISHENO")]), "завершена")
        self.assertEqual(self.stan([self.akt(1, "OPEN", 10), self.akt(2, "MOTION", 15, vyd_inshyi="VYRISHENO", vyd_prymitka="проба")]), "не встановлено")
        for x in ("RETURN", "REFUSE_OPEN"):
            with self.subTest(x):
                self.assertNotIn("після кінцевого акта", self.stan([self.akt(1, "OPEN", 10), self.akt(2, x, 10), self.akt(3, "MOTION", 15)]) + self.r.pidstava)

    def test_tablytsi_starykh_versii(self):
        v = [self.akt(1, "OPEN", 10)]
        self.stan(v, bez=("vyd_inshyi", "vyd_prymitka"))
        self.assertIn("таблиця видів зібрана до 1.9.0", self.err.getvalue())
        self.stan(v)
        self.assertNotIn("до 1.9.0", self.err.getvalue())
        self.assertNotIn("немає doc_id", self.err.getvalue())
        self.assertNotIn("немає в таблиці видів", self.err.getvalue())
        self.stan(v, sud_bez=("doc_id",))
        self.assertIn("немає doc_id у таблиці суду", self.err.getvalue())
        self.assertEqual(self.r.zvirka_aktiv, "немає doc_id у таблиці суду")
        self.stan(v, v + [dict(self.akt(5, "OPEN", 10), doc_id="")])
        self.assertIn("порожній doc_id у таблиці суду", self.r.pidstava)
        self.assertEqual((self.r.brakuie_doc_id, self.r.zvirka_aktiv), ("", "розбіжність"))
        self.stan([dict(v[0], category_name="к1")])
        self.assertEqual(self.r["cat"], "к1")
        for n in ("d.pkl", "d.pickle"):
            self.stan(v, vykhid=n)
        self.assertTrue(os.path.exists(os.path.join(self.t, "d.tsv")))

    def test_parametry(self):
        v, p = self.f("k.tsv", [self.akt(1, "OPEN", 10)]), self.f("p.tsv", [self.pr(15)])
        c = os.path.join(self.t, "c.tsv")
        for argv, ochik in (([v, v, SUDDIA], "Перевірте параметри"), ([v, v, SUDDIA, c, "2025-01-20", "x"], "Перевірте параметри"), ([v, v, SUDDIA, c, "--protokoly"], "потребує шляху"),
                            ([v, v, SUDDIA, c, "--zvirka", p], "--zvirka потребує"), ([v, v, SUDDIA, c, "--protokoly", p, "--zvirka"], "--zvirka потребує"),
                            ([v, v, SUDDIA, v], "Вхід збігається"), ([v, p, SUDDIA, p, "--protokoly", p], "Вхід збігається|немає колонок"), ([v, v, SUDDIA, p, "--protokoly", p], "Вхід збігається")):
            with self.subTest(str(argv[3:])), self.assertRaises(SystemExit) as e, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.U.run_cases(argv)
            self.assertRegex(str(e.exception), ochik)

    def test_protokoly(self):
        v = [self.akt(1, "OPEN", 10)]
        self.assertEqual(self.stan(v, prot=[self.pr(15)]), "передана")
        self.assertEqual(self.r.pidstava, "протокол 2025-01-15 (Протокол повторного автоматизованого розподілу; доповідач Інший І. І.)")
        self.assertEqual(self.stan(v, prot=[self.pr(20)]), "передана")
        self.assertEqual(self.stan(v, prot=[self.pr(21)]), "незавершена")
        self.assertEqual(self.stan(v, prot=[self.pr(9)]), "незавершена")
        self.assertEqual(self.stan(v, prot=[self.pr(15), self.pr(17, zvireno_doc_id="", reporting_judge="Третій Т. Т.")]), "передана")
        self.assertEqual(self.stan(v, prot=[self.pr(17), self.pr(15, reporting_judge="Третій Т. Т.")]), "передана")
        self.assertIn("протокол 2025-01-15", self.r.pidstava)
        for insha in (self.pr(15, reporting_judge="Третій Т. Т."), self.pr(17, zvireno_doc_id="", reporting_judge=SUDDIA), self.pr(17, zvireno_doc_id="", reporting_judge="Третій"),
                      self.pr(15, zvireno_doc_id="", reporting_judge="Третій Т. Т."), self.pr(12, zvireno_doc_id="", reporting_judge="Третій Т. Т."),
                      self.pr(17, zvireno_doc_id="", proc_number="2/115/5/25", reporting_judge="Третій Т. Т.", distribution_start="")):
            with self.subTest(str(insha)):
                self.assertEqual(self.stan(v, prot=[self.pr(15), insha]), "не встановлено")
        # відкидання: інше провадження — лише якщо цьому судді його не розподіляли (і не пізніше END)
        chuzhyi = self.pr(15, zvireno_doc_id="", proc_number="2-з/115/9/25")
        self.assertEqual(self.stan(v, prot=[chuzhyi]), "незавершена")
        self.assertEqual(self.r.protokoly_vidkynuto, "інше провадження (2-з/115/9/25)")
        svii = self.pr(5, reporting_judge=SUDDIA, proc_number="2-з/115/9/25")
        self.assertEqual(self.stan(v, prot=[chuzhyi, svii]), "не встановлено")
        self.assertEqual(self.stan(v, prot=[chuzhyi, self.pr(21, reporting_judge=SUDDIA, proc_number="2-з/115/9/25")]), "незавершена")
        self.assertEqual(self.stan(v, prot=[self.pr(10, zvireno_doc_id="", reporting_judge=SUDDIA)]), "незавершена")
        self.assertEqual(self.r.protokoly_vidkynuto, "розподіл самому судді в день акта (2/115/4/25)")
        self.stan(v, prot=[self.pr(10, zvireno_doc_id="", reporting_judge=SUDDIA, proc_number="")])
        self.assertEqual(self.r.protokoly_vidkynuto, "розподіл самому судді в день акта (без номера)")
        for z in (dict(distribution_start=""), dict(court_code="116"), dict(reporting_judge="Інший")):
            with self.subTest(str(z)):
                self.assertEqual(self.stan(v, prot=[dict(chuzhyi, **z)]), "не встановлено")
        self.assertEqual(self.stan([dict(v[0], nomer_provadzhennia="")], prot=[chuzhyi]), "не встановлено")
        with open(os.path.join(self.t, "c.tsv.peredacha_na_zvirku.tsv"), encoding="utf-8") as f:
            r = pd.read_csv(f, sep="\t", dtype=str, keep_default_na=False).iloc[0]
        self.assertEqual((r.nomer_provadzhennia_aktiv, r.zbih_provadzhennia, r.zvireno_doc_id), ("не прочитано", "не встановлено", ""))

    def test_inshe_provadzhennia(self):
        """№ 73: кінцевий акт лише в іншому виді провадження; того самого дня, невідомий номер, старі таблиці."""
        def st(*akty):
            return self.stan([self.akt(i + 1, x, d, nomer_provadzhennia=n) for i, (x, d, n) in enumerate(akty)])
        self.assertEqual(st(("OPEN", 10, "2/115/4/25"), ("DECISION", 12, "2-о/115/5/25")), "не встановлено")
        self.assertEqual(st(("OPEN", 10, "2/115/4/25"), ("DECISION", 10, "2-о/115/5/25")), "не встановлено")
        self.assertEqual(st(("OPEN", 10, "2/115/4/25"), ("DECISION", 12, "")), "завершена")
        self.assertEqual(st(("OPEN", 10, ""), ("DECISION", 12, "2-о/115/5/25")), "завершена")
        self.assertEqual(st(("OPEN", 10, "2/115/4/25"), ("DECISION", 12, "~2-о/115/5/25")), "завершена")
        self.assertEqual(st(("MOTION", 10, "2/115/4/25"), ("DECISION", 12, "2-о/115/5/25")), "завершена")
        self.assertEqual(st(("OPEN", 10, "2/115/4/25"), ("DECISION", 12, "2-о/115/5/25"), ("CLOSE", 15, "2/115/4/26")), "завершена")


class Kliuch(unittest.TestCase):
    def test_kliuchi(self):
        self.assertEqual(ks.kliuchi("757/1/24–к"), (["757/1/24"], []))
        self.assertEqual(ks.kliuchi("757/1/24–к", v1=True)[0], ["757/1/24", "757/1/24–к", "757/1/24–k"])
        self.assertEqual(ks.kliuchi(["1/1/24", "", "1/%/24", "1/_/24", "2/1/24"])[0], ["1/1/24", "2/1/24"])
        self.assertEqual(ks.kliuch_v1(None), "")
        r, u = ks.kliuchi("аосх/1/24")
        self.assertEqual((len(r), u), (16, []))
        r, u = ks.kliuchi("аосхере/1/24")
        self.assertEqual(sorted(r), sorted(["аосхере/1/24", "aocxepe/1/24"]))
        self.assertIn("має 7 літер", u[0])
        self.assertIn("лише 2 написання з 128 можливих", u[0])
        self.assertEqual(ks.dviinyky("aосхере/1", 4), (["aосхере/1", "aocxepe/1", "аосхере/1"], True))
        self.assertEqual(ks.dviinyky("1/1/24"), (["1/1/24"], False))
        self.assertEqual(ks.dviinyky("ас", 4), (["ас", "aс", "аc", "ac"], False))

    def test_prizvyshche(self):
        for x, ochik in (("Марія Іванівна Коваль", "Коваль"), ("Марія Сергіївна Коваль", "Коваль"), ("Марія Іллінічна Коваль", "Коваль"),
                         ("Марія Петровна Коваль", "Коваль"), ("Марія Андреевна Коваль", "Коваль"), ("Петро Ілліч Коваль", "Коваль"), ("Петро Іванович Коваль", "Коваль"),
                         ("Різван Ахмед огли Ахмедов", "Ахмедов"), ("Лейла Ахмед кизи Ахмедова", "Ахмедова"), ("Ахмедов Різван огли", "Ахмедов"),
                         ("Анжеліка БАБИЧ", "Бабич"), ("Коваль СВ", "Коваль"), ("БАБИЧ АНЖЕЛІКА", "Бабич"), ("Анжеліка ЦАП", "Цап"), ("НОВАК-КОВАЛЬ І. І.", "Новак-Коваль"),
                         ("І. І. Коваль", "Коваль"), ("Коваль", "Коваль"), ("І. І.", ""), ("", ""), ("Маккоунен О. О.", "Маккоунен")):
            with self.subTest(x):
                self.assertEqual(ks.prizvyshche(x), ochik)


class Zaholovky(unittest.TestCase):
    def test_formy(self):
        for x in ("УХВАЛИВ:", "УХВАЛИЛА:", "УХВАЛИЛИ:", "УХВАЛИЛО:", "ухвалив:", "ухвалила:", "ухвалили:", "ухвалило:", "П О С Т А Н О В И В:", "ВИРІШИВ:", "ЗАСУДИВ:",
                  "НАКАЗУЮ:", "НАКАЗУЄ:", "НАКАЗАВ:", "НАКАЗАЛА:", "ПОВІДОМЛЯЄ:", "ПОВІДОМЛЯЮ:"):
            with self.subTest(x):
                self.assertEqual(Z.pochatok_rez("Суд " + x + " Позов")[0], 4)
        self.assertIsNone(Z.pochatok_rez("Суд, УХВАЛИВШИ рішення, ухвалив рішення"))
        self.assertIsNone(Z.pochatok_vstan("Суд розглянув"))
        self.assertEqual(Z.pochatok_vstan("Суд УСТАНОВИЛА: позов"), (4, 14))

    def test_keruiuchys(self):
        for x in ("Керуючись статтями 1, 2 ЦПК, суд - Закрити", "Керуючись статтями 1, 2 Кодексу України, Закрити", "Керуючись статтями 1, 2 ЦПК : Закрити"):
            with self.subTest(x):
                p = Z.pochatok_rez(x)
                self.assertEqual((x[p[0]:], p[0]), ("Закрити", p[1]))
                self.assertIsNone(Z.pochatok_rez(x, zapasnyi=False))

    def test_tsytata(self):
        """Заголовок у відкритих лапках після власного — цитата; закривні лапки назви перед справжнім заголовком — ні."""
        for t, ochik in (("УХВАЛИВ: виправити «УХВАЛИВ: інше» на це", 0), ("УХВАЛИВ: виправити „УХВАЛИВ: інше“ на це", 0),
                         ('УХВАЛИВ: виправити "УХВАЛИВ: інше" на це', 0), ('УХВАЛИВ: текст ("УХВАЛИВ: інше") на це', 0),
                         ("УХВАЛИВ: у тексті «раніше суд УХВАЛИВ: інше» на це", 0), ("УХВАЛИВ: у тексті «раніше суд УХВАЛИВ: інше", 30),
                         ('УХВАЛИВ: раніше. АТ "Банк" УХВАЛИВ: інше', 27), ("УХВАЛИВ: раніше. Далі суд УХВАЛИВ: інше", 26)):
            with self.subTest(t):
                self.assertEqual(Z.pochatok_rez(t)[0], ochik)


@unittest.skipIf(pd is None, "немає pandas")
class Stroky(unittest.TestCase):
    def setUp(self):
        import stroky_porivniannia as S
        self.S = S

    def test_kliuch_i_vylucheni(self):
        """Ключ справи — спільний; вибірка містить вилучені документи (№ 77)."""
        self.assertEqual({self.S.kluch(x) for x in ("760/1/21-а", "760/1/21–а", "760/1/21-к", "760/1/21-ц", " 760/1/21")}, {"760/1/21"})
        komandy = []
        with tempfile.TemporaryDirectory() as t:
            def run(cmd, cwd):
                komandy.append(cmd)
                if "docs.tsv" in cmd:
                    pd.DataFrame([dict(doc_id=i, adjudication_date="2025-01-10", judgment_code="3", status=s) for i, s in (("1", "1"), ("2", "0"))]
                                 ).to_csv(os.path.join(cwd, "docs.tsv"), sep="\t", index=False)
                return 0
            z, self.S.run = self.S.run, run
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.S.dani(types.SimpleNamespace(vykhid=t, vid="2025-01-01", do="2025-02-01", roky_vid=None, sud_kod="1", vyd="4", bez_navantazhennia=True))
            finally:
                self.S.run = z
            self.assertIn("--include-removed", komandy[0])
            self.assertEqual(pd.read_csv(os.path.join(t, "_texts_in.tsv"), sep="\t", dtype=str).doc_id.tolist(), ["1"])

    def test_slova(self):
        S = self.S
        for i, m in enumerate(("січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня", "жовтня", "листопада", "грудня"), 1):
            self.assertEqual(S.pdate(f"5 {m} 2025"), dt.date(2025, i, 5))
        for x in ("ст. 286 КАС", "ст 286", "статтею 286", "статті 286", "статей 72, 286", "ч. 3 ст. 286", "286 КАС", "286 Кодексу адміністративного судочинства"):
            with self.subTest(x):
                self.assertTrue(S.A286.search(x))
        self.assertFalse(S.A286.search("сума 286 грн"))
        for x in ("постанови про притягнення", "постанову у справі про накладення адміністративного стягнення", "постанови серії А № 1 про адміністративне правопорушення",
                  "постанови у справі про адміністративне правопорушення", "притягнення до адміністративної відповідальності", "закриття провадження у справі про адміністративне правопорушення",
                  "закрити справу про адміністративне правопорушення"):
            with self.subTest(x):
                self.assertTrue(S.SUBJ286.search(x))
        for x in ("закрити провадження", "провадження у справі закрити", "провадження № 1 закрити", "залишити позовну заяву без розгляду", "залишити позов без розгляду",
                  "залишити адміністративний позов без розгляду", "повернути позовну заяву", "повернути позивачу", "повернути позов", "повернути адміністративний позов",
                  "відмовити у відкритті", "передати справу за підсудністю", "передати адміністративну справу за юрисдикцією", "передати цивільну справу за підсудністю",
                  "передати матеріали за підсудністю", "передати позовну заяву за підсудністю"):
            with self.subTest(x):
                self.assertTrue(S.FINRE.search(x))
        for x in ("поновити провадження", "поновити розгляд", "провадження у справі поновити", "провадження поновити", "відновити провадження", "скасувати ухвалу про закриття",
                  "скасувати ухвалу про повернення", "скасувати ухвалу про залишення без розгляду"):
            with self.subTest(x):
                self.assertTrue(S.is_renew("УХВАЛИВ: " + x))
                self.assertFalse(S.is_renew("ВСТАНОВИВ: " + x + " УХВАЛИВ: заяву повернути"))
        self.assertFalse(S.is_renew(None))
        for k in ("41456", "41454", "41452", "41465", "41453"):
            self.assertIn(k, S.EXC_CAT)

    def test_bez_rezoliutyvnoi(self):
        """Без заголовка резолютивної частини: слова у двох останніх третинах — лише сумнів; у першій — нічого."""
        S, x = self.S, "обставини справи викладено " * 30
        self.assertEqual([S.pidsumkova(t) for t in (None, x, x + "слід закрити провадження", "слід закрити провадження " + x)], ["ni", "ni", "sumnivno", "ni"])
        self.assertEqual([S.pidsumkova("УХВАЛИВ: " + t) for t in ("Провадження у справі закрити.", "Зустрічний позов повернути.", "Оголосити перерву.")], ["tak", "sumnivno", "ni"])
        for t, ochik in (("про відкриття провадження " + x, True), ("про прийняття до розгляду та відкриття спрощеного позовного провадження " + x, True),
                         ("про відкриття загального позовного провадження " + x, True), (x + "відкрити провадження", True), (x + "відмовити у відкритті провадження", False),
                         ("про відкриття провадження " + x + "відмовити у відкритті", False), (x + x + "а" * 100 + "про відкриття провадження" + x * 4, False)):
            with self.subTest(t[:50] + t[-40:]):
                self.assertEqual(S.is_open(t), ochik)

    def test_daty_z_tekstu(self):
        S, d = self.S, dt.date(2025, 2, 10)
        for x in ("10.02.2025 надійшла заява", "10.02.2025 року звернувся позивач", "10.02.2025 р. звернулась позивачка", "10 лютого 2025 року подав позов", "10.02.2025 подала позов",
                  "10.02.2025 подано позов", "10.02.2025 зареєстровано позов", "10.02.2025 до Прикладного суду надійшов", "надійшла до суду 10.02.2025", "звернувся 10.02.2025",
                  "звернулась до суду 10.02.2025", "подано 10.02.2025", "подав 10.02.2025"):
            with self.subTest(x):
                self.assertEqual(S.receipt_from_text(x), d)
        for x in (None, "", "сума 10.02.2025 сплачена", "31.02.2025 надійшла заява"):
            self.assertIsNone(S.receipt_from_text(x))
        for x in ("Ухвалою суду від 10.02.2025 прийнято до розгляду позов", "ухвалою від 10 лютого 2025 року відкрито провадження", "10.02.2025 року ухвалою суду відкрито спрощене провадження",
                  "10.02.2025 р. постановлено ухвалу, якою відкрито провадження"):
            with self.subTest(x):
                self.assertEqual(S.opening_from_text(x), d)
        self.assertIsNone(S.opening_from_text(None))

    def test_stan_nezavershenoi(self):
        S, dali = self.S, " Роз'яснити права учасників." * 15
        T = dict(v="УХВАЛИВ: Відкрити провадження у справі." + dali, z="УХВАЛИВ: Провадження у справі закрити." + dali, p="УХВАЛИВ: Поновити провадження у справі." + dali,
                 h="УХВАЛИВ: Оголосити перерву." + dali, k="УХВАЛИВ: Зустрічний позов повернути." + dali, n=None, m="УХВАЛИВ: мало", r="РІШЕННЯ")

        def stan(akty, do=20):
            docs = [dict(doc_id=f"{x}{i}", adj=dt.date(2025, 1, d), judgment_code="3" if x == "r" else "5", category_code=k) for i, (x, d, k) in
                    enumerate([(z + ("1",))[:3] for z in akty])]
            r = S.stan_nezavershenoi(docs, dt.date(2025, 1, do), lambda i: T[i[0]])
            return r and r["stan"]
        for akty, ochik in (([("v", 5)], "незавершена"), ([("h", 5)], None), ([("v", 5), ("r", 20)], None), ([("v", 5), ("r", 21)], "незавершена"),
                            ([("v", 5), ("r", 10, "41456")], "незавершена"), ([("v", 5), ("z", 10)], None), ([("v", 5), ("z", 10), ("p", 12)], "поновлено після підсумкової ухвали"),
                            ([("v", 5), ("z", 10), ("v", 12)], "поновлено після підсумкової ухвали"), ([("v", 5), ("z", 10), ("n", 12)], "стан не встановлено"),
                            ([("v", 5), ("n", 12)], "стан не встановлено"), ([("n", 3), ("v", 5)], "незавершена"), ([("v", 5), ("m", 12)], "стан не встановлено"),
                            ([("v", 5), ("k", 12)], "стан не встановлено"), ([("v", 5), ("p", 7), ("z", 10)], None)):
            with self.subTest(str(akty)):
                self.assertEqual(stan(akty), ochik)

    def test_daty(self):
        for x, ochik in (("5 січня 2025", (2025, 1, 5)), ("05.02.2025", (2025, 2, 5)), ("05.02.25", (2025, 2, 5)), (" 31 грудня 2024 ", (2024, 12, 31))):
            with self.subTest(x):
                self.assertEqual(self.S.pdate(x), dt.date(*ochik))
        self.assertIsNone(self.S.pdate("31.02.2025"))
        self.assertIsNone(self.S.pdate("дата"))


if __name__ == "__main__":
    unittest.main()
