"""Офлайн-тести pytannia_spivbesida.py (скіл «pytannia-suddi-spivbesida»).

Автор: В'ячеслав Плескач. З 22.12.2026 (реєстр пропозицій, № 299). ПІБ, суд і номери вигадані.
"""
import contextlib
import io
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pytannia_spivbesida as ps  # noqa: E402

try:
    import docx
except ImportError:
    docx = None

DOBRE = """# службовий рядок
T|судді Зразкового районного суду Зразкової області Зразкового Зразка Зразковича
B|Вступні запитання
Q|Чи отримали Ви матеріали справи?

B|Розгляд справи № 000/1111/24
Q|Чи пам'ятаєте Ви обставини розгляду? Коли Ви з ними ознайомилися?
Q|Скільки тривало засідання?
D|22 грудня 2026 року
"""


def vady(tekst):
    return ps.perevirka(*ps.ryadky(tekst))


class TestPerevirka(unittest.TestCase):
    def test_dobre(self):
        self.assertEqual(vady(DOBRE), ([], []))

    def test_zaboroneno_u_pereliku(self):
        for t in ("Якщо відповість «так», чому саме?", "Якщо Ви відповісте «ні», чому?", "Якщо скажете, що не пам'ятаєте, чому?",
                  "У разі відповіді «ні» чому справу не передано?", "За ствердної відповіді коли саме?", "Якщо Ваша відповідь «так», чому?",
                  "Якщо Ви не підтвердите цього, чим це пояснити?", "Чому? Можлива відповідь: не пам'ятає", "Чому так (п. 45 висновку)?",
                  "Чому так (пункти 45, 46)?", "[[ВАРІАНТ]] Чому?", "Чому? Примітка інспектора: перевірити"):
            self.assertTrue(vady(DOBRE + "Q|" + t)[0], t)

    def test_dozvoleno(self):
        for t in ("Якщо так, коли саме?", "Чи повідомляли Ви сторони, якщо вони не відповіли на виклик?",
                  "Чи враховували Ви заперечення відповідача?", "Чи застосовували Ви пункт 1 частини першої статті 247 КУпАП?",
                  "Чому у протоколі зазначено «якщо немає заперечень»?"):
            self.assertEqual(vady(DOBRE + "Q|" + t), ([], []), t)

    def test_format(self):
        self.assertIn("рядок 2", vady("T|судді\nзапитання без позначки?\nQ|Чому?")[0][0])
        self.assertTrue(vady("Q|Чому?")[0])                                   # немає T
        self.assertTrue(vady("T|судді")[0])                                   # немає запитань
        self.assertIn("блок без запитань", vady("T|судді\nQ|Чому?\nB|Порожній")[0][0])
        self.assertIn("повторює запитання 1", vady("T|судді\nQ|Чому так?\nQ|чому  так ?")[0][0])
        self.assertIn("номер зайвий", vady("T|судді\nQ|1. Чому?")[0][0])

    def test_uvahy(self):
        for t, u in (("Поясніть обставини", "знака питання"), ("Чому очевидні порушення не усунено?", "оцінка"),
                     ("Чи досліджували Ви протоколи негласних дій?", "охоронювана"), ("Чи пам'ятаєте ви справу?", "великої літери")):
            pom, uv = vady("T|судді\nQ|" + t)
            self.assertEqual(pom, [], t)
            self.assertIn(u, " ".join(uv), t)


@unittest.skipUnless(docx, "python-docx не встановлено")
class TestDocx(unittest.TestCase):
    def zibraty(self, tekst):
        with tempfile.TemporaryDirectory() as t:
            v, o = pathlib.Path(t) / "z.txt", pathlib.Path(t) / "o.docx"
            v.write_text(tekst, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as buf:
                kod = ps.main(["build", str(v), str(o)])
            return kod, buf.getvalue(), docx.Document(str(o)) if o.exists() else None

    def test_oformlennia(self):
        kod, _, d = self.zibraty(DOBRE)
        self.assertEqual(kod, 0)
        s = d.sections[0]
        self.assertEqual([round(x.cm, 1) for x in (s.page_width, s.page_height, s.left_margin, s.right_margin, s.top_margin, s.bottom_margin)],
                         [21, 29.7, 3, 1, 2, 2])
        self.assertEqual((d.styles["Normal"].font.name, d.styles["Normal"].font.size.pt), ("Times New Roman", 14))
        self.assertEqual((d.core_properties.author, d.core_properties.last_modified_by), (ps.AVTOR, ps.AVTOR))
        self.assertEqual(len(d.tables), 0)
        teksty = [p.text for p in d.paragraphs]
        self.assertIn("22 грудня 2026 року", teksty)
        self.assertTrue(any(t.endswith("В’ячеслав ПЛЕСКАЧ") for t in teksty))
        self.assertIn("Чи пам’ятаєте Ви обставини розгляду? Коли Ви з ними ознайомилися?", teksty)

    def test_naskrizna_numeratsiia(self):
        _, _, d = self.zibraty(DOBRE)
        num = [(p.text, p._p.pPr.numPr.numId.val) for p in d.paragraphs if p._p.pPr is not None and p._p.pPr.numPr is not None]
        self.assertEqual(len(num), 3)
        self.assertEqual(len({n for _, n in num}), 1)                         # один перелік через усі блоки

    def test_pidpys_razom_z_ostannim_zapytanniam(self):
        # № 561: від останнього запитання до рядка перед датою — «не відривати від наступного»
        _, _, d = self.zibraty(DOBRE)
        teksty = [p.text for p in d.paragraphs]
        i, k = teksty.index("Скільки тривало засідання?"), teksty.index("22 грудня 2026 року")
        self.assertTrue(all(p.paragraph_format.keep_with_next for p in d.paragraphs[i:k]))
        self.assertTrue(d.paragraphs[i].paragraph_format.keep_together)
        self.assertFalse(d.paragraphs[i - 1].paragraph_format.keep_with_next)  # решта запитань переноситься вільно

    def test_pomylka_bez_faila(self):
        kod, vyvid, d = self.zibraty(DOBRE + "Q|Якщо відповість, чому?")
        self.assertEqual((kod, d), (1, None))
        self.assertIn("файл не створено", vyvid)


if __name__ == "__main__":
    unittest.main()
