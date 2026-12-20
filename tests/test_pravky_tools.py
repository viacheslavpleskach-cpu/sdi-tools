"""Офлайн-тести pravky_tools.py і pravky_veliki.py (без DOCX і без мережі).

Автор: В'ячеслав Плескач. З 16.12.2026. Запуск: python3 -I -m unittest discover -s tests (з кореня репозиторію).
Перевіряється: правка не захоплює фрагмент через уже внесену правку (tracked-фрагмент — бар'єр; до 3.1 текст між
ins/del стирався), розмітка між runs (якір коментаря, закладка) — бар'єр, proofErr — ні (з 3.2), перевірка втрачених
якорів у check, звичайна заміна через кілька runs, сторінки скану p-NN / p-NNN, узгодження друкованих номерів сторінок.
"""
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pravky_tools as P  # noqa: E402
import pravky_veliki as V  # noqa: E402


def para(*runs):
    return '<w:body><w:p>' + ''.join(f'<w:r><w:t xml:space="preserve">{t}</w:t></w:r>' for t in runs) + '</w:p></w:body>'


def tekst(xml, accept=True):
    x = re.sub(r'<w:del\s.*?</w:del>', '', xml, flags=re.S) if accept else \
        re.sub(r'<w:ins\s.*?</w:ins>', '', xml, flags=re.S).replace('w:delText', 'w:t')
    return ''.join(re.findall(r'<w:t(?:\s[^>]*)?>([^<]*)</w:t>', x))


class TestReplace(unittest.TestCase):
    def test_cherez_kilka_runs(self):
        d = P.Doc(para('Стандарт, з якого ', 'виходила Палата, має дві складові.'))
        self.assertEqual(d.replace('якого виходила Палата', 'якого виходила Дисциплінарна палата', expect=1, para=0), 1)
        self.assertEqual(tekst(d.xml), 'Стандарт, з якого виходила Дисциплінарна палата, має дві складові.')
        self.assertEqual(tekst(d.xml, accept=False), 'Стандарт, з якого виходила Палата, має дві складові.')

    def test_bariier_tracked(self):
        orig = 'Стандарт, з якого виходила Палата, має дві складові. Палата виходила з того.'
        d = P.Doc(para(orig))
        d.replace('складові. Палата', 'складові частини. Дисциплінарна палата', expect=1, para=0)
        # фрагмент, що перетинає внесену правку, не знаходиться — і нічого не стирається
        with self.assertRaises(AssertionError):
            d.replace('має дві складові. Палата виходила', 'X', expect=1, para=0)
        self.assertEqual(tekst(d.xml, accept=False), orig)
        # фрагмент поза правкою — як і раніше
        d.replace('виходила Палата,', 'виходила Дисциплінарна палата,', expect=1, para=0)
        self.assertEqual(tekst(d.xml, accept=False), orig)
        self.assertIn('Дисциплінарна палата, має дві складові частини. Дисциплінарна палата виходила', tekst(d.xml))


class TestRozmitka(unittest.TestCase):
    """3.2: правка не поглинає якір коментаря чи закладку між runs (раніше вони мовчки зникали)."""
    def test_yakir_komentaria_bariier(self):
        x = ('<w:body><w:p><w:r><w:t xml:space="preserve">до 14 грудня</w:t></w:r><w:commentRangeStart w:id="12"/>'
             '<w:r><w:t xml:space="preserve"> 2026 року включно</w:t></w:r><w:commentRangeEnd w:id="12"/></w:p></w:body>')
        d = P.Doc(x)
        with self.assertRaises(AssertionError):
            d.replace('грудня 2026 року включно', 'грудня 2026 року (включно)', expect=1, para=0)
        self.assertIn('<w:commentRangeStart w:id="12"/>', d.xml)
        d.replace('року включно', 'року (включно)', expect=1, para=0)   # у межах одного run — можна
        self.assertIn('<w:commentRangeStart w:id="12"/>', d.xml)
        self.assertIn('2026 року (включно)', tekst(d.xml))

    def test_zakladka_bariier(self):
        x = ('<w:body><w:p><w:r><w:t xml:space="preserve">у пункті </w:t></w:r><w:bookmarkStart w:id="3" w:name="_Ref1"/>'
             '<w:r><w:t xml:space="preserve">255 цього висновку</w:t></w:r><w:bookmarkEnd w:id="3"/></w:p></w:body>')
        d = P.Doc(x)
        with self.assertRaises(AssertionError):
            d.replace('у пункті 255', 'в пункті 255', expect=1, para=0)
        self.assertEqual(len(P.YAKIR.findall(d.xml)), 2)

    def test_proofErr_ne_bariier(self):
        x = ('<w:body><w:p><w:r><w:t xml:space="preserve">суддя </w:t></w:r><w:proofErr w:type="spellStart"/>'
             '<w:r><w:t xml:space="preserve">Ляхц Г.О.</w:t></w:r><w:proofErr w:type="spellEnd"/></w:p></w:body>')
        d = P.Doc(x)
        d.replace('суддя Ляхц', 'суддя Ляху', expect=1, para=0)
        self.assertEqual(tekst(d.xml), 'суддя Ляху Г.О.')

    def test_vtracheni_yakori(self):
        orig = '<w:commentRangeStart w:id="12"/><w:commentRangeEnd w:id="12"/><w:bookmarkStart w:id="3" w:name="a"/>'
        self.assertEqual(P.vtracheni_yakori(orig, orig + '<w:commentRangeStart w:id="0"/>'), [])
        self.assertEqual(P.vtracheni_yakori(orig, '<w:commentRangeEnd w:id="12"/><w:bookmarkStart w:id="3" w:name="a"/>'),
                         ['commentRangeStart 12'])


class TestStorinky(unittest.TestCase):
    def test_page_png(self):
        with tempfile.TemporaryDirectory() as t:
            cwd = os.getcwd(); os.chdir(t)
            try:
                os.makedirs('pg')
                open('pg/p-007.png', 'w').close()
                self.assertEqual(P.page_png(7), 'pg/p-007.png')
                open('pg/p-08.png', 'w').close()
                self.assertEqual(P.page_png('8'), 'pg/p-08.png')
                with self.assertRaises(SystemExit):
                    P.page_png(9)
            finally:
                os.chdir(cwd)

    def test_uzghodyty(self):
        # скан 90 — дубль друк. 90, далі пропуски 91–95, 97–100; хибні OCR «431», «1», «5»
        nums = [86, 88, 89, 90, 431, 96, 101, 106, 107, 5, 109]
        ok = V._uzghodyty(nums)
        self.assertEqual(ok, [86, 88, 89, 90, None, 96, 101, 106, 107, 108, 109])

    def test_ranges(self):
        self.assertEqual(V._ranges([87, 91, 92, 93, 97]), '87, 91–93, 97')


if __name__ == '__main__':
    unittest.main()


class TestPoperedniRevizii(unittest.TestCase):
    """3.3 (20.12.2026, звід v5.10, Р-31/32): документ уже має ревізії (попередня частина, інший автор чи той самий
    «Літературний редактор») — нові ідентифікатори без повторів; check відхиляє лише поточний прохід."""

    POPER = ('<w:body><w:p><w:r><w:t xml:space="preserve">Повістки не </w:t></w:r>'
             '<w:del w:id="9001" w:author="Літературний редактор" w:date="2026-11-01T00:00:00Z"><w:r><w:delText>були вручені</w:delText></w:r></w:del>'
             '<w:ins w:id="9002" w:author="Літературний редактор" w:date="2026-11-01T00:00:00Z"><w:r><w:t>було вручено</w:t></w:r></w:ins>'
             '<w:r><w:t xml:space="preserve"> і повернулися до суду в цей же день.</w:t></w:r></w:p></w:body>')

    def zip_doc(self, d, name, xml):
        import zipfile
        f = os.path.join(d, name)
        with zipfile.ZipFile(f, 'w') as z:
            z.writestr('word/document.xml', xml)
        return f

    def test_novi_id_pislia_naiavnykh(self):
        d = P.Doc(self.POPER)
        d.replace('в цей же день', 'того ж дня', expect=1)
        ids = re.findall(r'<w:(?:ins|del)\s[^>]*?w:id="(\d+)"', d.xml)
        self.assertEqual(len(ids), len(set(ids)))           # до 3.3: 9001 і 9002 повторювалися
        self.assertTrue(all(int(i) > 9002 for i in ids if i not in ('9001', '9002')))

    def test_check_lyshe_potochnyi_prokhid(self):
        d = P.Doc(self.POPER)
        d.replace('в цей же день', 'того ж дня', expect=1)
        ids = P.potochni_ids(self.POPER, d.xml)
        self.assertEqual(len(ids), 2)
        vidkh = P.vidkhylyty(d.xml, ids)
        self.assertEqual(P.tekst_z_reviziiamy(vidkh), P.tekst_z_reviziiamy(self.POPER))   # попередні ревізії на місці
        pryin = P.pryiniaty(d.xml, ids)
        self.assertIn('{+було вручено|Літературний редактор+}', P.tekst_z_reviziiamy(pryin))
        self.assertIn('того ж дня', P.tekst_z_reviziiamy(pryin))

    def test_cmd_check_na_faili(self):
        d = P.Doc(self.POPER)
        d.replace('в цей же день', 'того ж дня', expect=1)
        with tempfile.TemporaryDirectory() as tmp:
            stara = os.getcwd()
            try:
                os.chdir(tmp)
                self.zip_doc(tmp, 'orig.docx', self.POPER)
                out = self.zip_doc(tmp, 'out.docx', d.xml)
                import contextlib, io
                with contextlib.redirect_stdout(io.StringIO()) as buf:
                    kod = P.cmd_check(out)
                self.assertEqual(kod, 0, buf.getvalue())
                self.assertIn('попередніх ревізій в оригіналі: 2', buf.getvalue())
                # зламаний результат: попередню ревізію прибрано — check має помітити
                zlam = d.xml.replace('<w:ins w:id="9002"', '<w:ins w:id="9002" w:author="X"', 1).replace(
                    '<w:del w:id="9001" w:author="Літературний редактор" w:date="2026-11-01T00:00:00Z"><w:r><w:delText>були вручені</w:delText></w:r></w:del>', '')
                out2 = self.zip_doc(tmp, 'out2.docx', zlam)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(P.cmd_check(out2), 1)
            finally:
                os.chdir(stara)


class TestKomentariPisliaNaiavnykh(unittest.TestCase):
    """3.3: нові коментарі нумеруються після коментарів оригіналу (раніше з 0 — дублікат номера)."""

    @unittest.skipUnless(os.path.exists(P.COMMENT_SCRIPT), 'немає comment.py навички docx')
    def test_nomer_pislia_naiavnoho(self):
        import shutil
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            stara = os.getcwd()
            try:
                os.chdir(tmp)
                from docx import Document
                dok = Document()
                dok.add_paragraph('Текст абзацу.')
                dok.save('t.docx')
                os.makedirs('unpacked')
                subprocess.run(['unzip', '-q', 't.docx', '-d', 'unpacked/'], check=True)
                subprocess.run([sys.executable, P.COMMENT_SCRIPT, 'unpacked/', 'Попередній', '--author', 'A'],
                               check=True, capture_output=True)
                sys.modules.pop('edits', None)
                with open('edits.py', 'w', encoding='utf-8') as f:
                    f.write("COMMENTS = [(0, 'Новий')]\n")
                import contextlib, io
                with contextlib.redirect_stdout(io.StringIO()):
                    P.cmd_comments()
                with open('unpacked/word/comments.xml', encoding='utf-8') as f:
                    ids = re.findall(r'<w:comment\s[^>]*?w:id="(\d+)"', f.read())
                self.assertEqual(sorted(ids), ['0', '1'])
                shutil.rmtree('unpacked')
            except ImportError:
                self.skipTest('немає python-docx')
            finally:
                sys.modules.pop('edits', None)
                if os.getcwd() in sys.path:
                    sys.path.remove(os.getcwd())
                os.chdir(stara)


class TestRegresiiaPoperedni(unittest.TestCase):
    """Регресія на справжньому DOCX (звіт v5.10, розд. 6.4): попередні ревізії того самого автора (id 9001, 9002),
    коментар id 0, нерозривні пробіли. Новий прохід build → [comments] → pack → check: ідентифікатори ревізій
    і коментарів без повторів, попередні ревізії й коментар на місці, нерозривні пробіли не загублено, check = 0."""

    DANI = os.path.join(os.path.dirname(__file__), 'dani', 'pravky_poperedni')

    def prohid(self, z_komentarem):
        import contextlib
        import io
        import shutil
        import zipfile
        with tempfile.TemporaryDirectory() as tmp:
            stara = os.getcwd()
            try:
                os.chdir(tmp)
                shutil.copy(os.path.join(self.DANI, 'orig.docx'), 'orig.docx')
                with open(os.path.join(self.DANI, 'edits_zrazok.py'), encoding='utf-8') as f:
                    tekst = f.read()
                if z_komentarem:
                    tekst += "\nCOMMENTS = [(2, 'Коментар поточного проходу.')]\n"
                with open('edits.py', 'w', encoding='utf-8') as f:
                    f.write(tekst)
                sys.modules.pop('edits', None)
                with contextlib.redirect_stdout(io.StringIO()) as buf:
                    self.assertFalse(P.cmd_build())
                    if z_komentarem:
                        P.cmd_comments()
                    P.cmd_pack('out.docx')
                    kod = P.cmd_check('out.docx')
                self.assertEqual(kod, 0, buf.getvalue())
                self.assertIn('попередніх ревізій в оригіналі: 2', buf.getvalue())
                self.assertIn('розбіжностей: немає', buf.getvalue())
                z = zipfile.ZipFile('out.docx')
                x = z.read('word/document.xml').decode()
                ids = re.findall(r'<w:(?:ins|del)\s[^>]*?w:id="(\d+)"', x)
                self.assertEqual(len(ids), len(set(ids)))
                self.assertTrue({'9001', '9002'} <= set(ids))
                ids_p = P.potochni_ids(zipfile.ZipFile('orig.docx').read('word/document.xml').decode(), x)
                self.assertEqual(P.pryiniaty(x, ids_p).count('\u00a0'), 6)   # «Петров°І.І.» у заміненій фразі не втрачено
                self.assertEqual(P.vidkhylyty(x, ids_p).count('\u00a0'), 6)  # поза рецензуванням нічого не додано
                kom = re.findall(r'<w:comment\s[^>]*?w:id="(\d+)"', z.read('word/comments.xml').decode())
                self.assertEqual(sorted(kom), ['0', '1'] if z_komentarem else ['0'])
            finally:
                sys.modules.pop('edits', None)
                if os.getcwd() in sys.path:
                    sys.path.remove(os.getcwd())
                os.chdir(stara)

    def test_bez_komentaria(self):
        self.prohid(False)

    @unittest.skipUnless(os.path.exists(P.COMMENT_SCRIPT), 'немає comment.py навички docx')
    def test_z_komentarem(self):
        self.prohid(True)


class TestCheckPryimannia(unittest.TestCase):
    """3.3, друга збірка: check не пропускає непогоджених змін (приймання аудитора 20.12.2026, verify.py)."""

    DANI = TestRegresiiaPoperedni.DANI

    def zminenyi(self, tmp, chastyna, old, new):
        import zipfile
        with zipfile.ZipFile(os.path.join(self.DANI, 'orig.docx')) as z:
            dani = {n: z.read(n) for n in z.namelist()}
        self.assertIn(old.encode(), dani[chastyna])
        dani[chastyna] = dani[chastyna].replace(old.encode(), new.encode(), 1)
        f = os.path.join(tmp, 'out.docx')
        with zipfile.ZipFile(f, 'w') as z:
            for n, v in dani.items(): z.writestr(n, v)
        return f

    def kod(self, chastyna='word/document.xml', old='', new='', *opcii):
        import contextlib, io, shutil
        with tempfile.TemporaryDirectory() as tmp:
            stara = os.getcwd()
            try:
                os.chdir(tmp)
                shutil.copy(os.path.join(self.DANI, 'orig.docx'), 'orig.docx')
                out = self.zminenyi(tmp, chastyna, old, new) if old else shutil.copy('orig.docx', 'out.docx')
                with contextlib.redirect_stdout(io.StringIO()):
                    return P.cmd_check(out, *opcii)
            finally:
                os.chdir(stara)

    def test_bez_zmin(self):
        self.assertEqual(self.kod(), 0)

    def test_zlyttia_sliv(self):
        self.assertEqual(self.kod('word/document.xml', 'не були', 'небули'), 1)

    def test_tabuliatsiia(self):
        self.assertEqual(self.kod('word/document.xml', 'Справа', '</w:t><w:tab/><w:t>Справа'), 1)

    def test_tekst_poperednoho_komentaria(self):
        self.assertEqual(self.kod('word/comments.xml', 'Попередній', 'Змінений'), 1)

    def test_data_poperednoi_reviziyi(self):
        self.assertEqual(self.kod('word/document.xml', '2026-12-01T10:00:00Z', '2025-12-01T10:00:00Z'), 1)

    def test_nbsp_poza_zhurnalom(self):
        # звичайний пробіл → нерозривний без журналу: помилка; з --linebreak (після linebreak_nbsp.py) — допустимо
        self.assertEqual(self.kod('word/document.xml', 'відкритому судовому', 'відкритому\u00a0судовому'), 1)
        self.assertEqual(self.kod('word/document.xml', 'відкритому судовому', 'відкритому\u00a0судовому', '--linebreak'), 0)
        self.assertEqual(self.kod('word/document.xml', 'відкритому судовому', 'відкритому\u00a0судовому', '--linebreak', '--tochna'), 1)


class TestBuildZhurnalTochna(unittest.TestCase):
    """build: код 1 за невдач; дата правок — фактична (або PRAVKY_DATA); технічні правила не зачіпають
    попередніх ревізій і абзаців TOCHNI; кожна зміна без рецензування — у журналі, і check її приймає."""

    DANI = TestRegresiiaPoperedni.DANI

    def pidhotuvaty(self, tmp, edits):
        import zipfile
        with zipfile.ZipFile(os.path.join(self.DANI, 'orig.docx')) as z:
            dani = {n: z.read(n) for n in z.namelist()}
        x = dani['word/document.xml'].decode()
        # попередня вставка з подвійним пробілом і прямим апострофом; звичайний текст з тим самим; абзац 4 — під захистом
        x = x.replace('<w:ins w:id="9002"', '<w:ins w:id="9002"', 1)
        x = x.replace('>Скарга</w:t>', ">Скарга  п'ята</w:t>", 1)
        x = x.replace('у відкритому судовому засіданні', "у відкритому  судовому засіданні, м'який", 1)
        x = x.replace('Згідно із пунктом 2 Порядку', "Згідно із пунктом  2 Порядку з'явилася", 1)
        dani['word/document.xml'] = x.encode()
        with zipfile.ZipFile(os.path.join(tmp, 'orig.docx'), 'w') as z:
            for n, v in dani.items(): z.writestr(n, v)
        with open(os.path.join(tmp, 'edits.py'), 'w', encoding='utf-8') as f:
            f.write(edits)

    def prohid(self, edits, *opcii):
        import contextlib, io, json, zipfile
        with tempfile.TemporaryDirectory() as tmp:
            stara = os.getcwd()
            try:
                os.chdir(tmp)
                self.pidhotuvaty(tmp, edits)
                sys.modules.pop('edits', None)
                with contextlib.redirect_stdout(io.StringIO()) as buf:
                    bk = P.cmd_build()
                    P.cmd_pack('out.docx')
                    ck = P.cmd_check('out.docx', *opcii)
                with open(P.ZHURNAL, encoding='utf-8') as f:
                    zh = json.load(f)
                x = zipfile.ZipFile('out.docx').read('word/document.xml').decode()
                return bk, ck, zh, x, buf.getvalue()
            finally:
                sys.modules.pop('edits', None)
                if os.getcwd() in sys.path: sys.path.remove(os.getcwd())
                os.chdir(stara)

    def test_tekhnichni_pravyla_i_zhurnal(self):
        bk, ck, zh, x, log = self.prohid("RANGE = (0, 4)\nE = []\nCOMMENTS = []\nTOCHNI = [4]\n")
        self.assertEqual((bk, ck), (0, 0), log)
        self.assertIn("Скарга  п'ята", x)                         # попередня вставка не змінена
        self.assertIn('відкритому судовому засіданні, м’який', x)  # звичайний текст — змінено
        self.assertIn("пунктом  2 Порядку з'явилася", x)           # абзац TOCHNI не змінено
        vydy = sorted((z['abz'], z['typ']) for z in zh['zminy'])
        self.assertEqual(vydy, [(2, 'apostrof'), (2, 'podviinyi_probil')])
        self.assertEqual(zh['tochni'], [4])

    def test_tochna_kopiia_check(self):
        bk, ck, zh, x, log = self.prohid("RANGE = (0, 4)\nE = []\nCOMMENTS = []\n", '--tochna')
        self.assertEqual(ck, 1, log)   # журнальні зміни в режимі точної копії неприпустимі

    def test_data_pravok(self):
        stara = P.DATE
        try:
            P.DATE = '2030-01-02T03:04:05Z'
            bk, ck, zh, x, log = self.prohid("RANGE = (0, 4)\nE = [(4, 'Згідно із', 'Згідно з', 1)]\nCOMMENTS = []\n")
        finally:
            P.DATE = stara
        self.assertEqual((bk, ck), (0, 0), log)
        self.assertIn('w:date="2030-01-02T03:04:05Z"', x)
        self.assertIn('w:date="2026-12-01T10:00:00Z"', x)   # дата попередньої правки — без змін

    def test_build_nevdacha_kod(self):
        import shutil, subprocess
        with tempfile.TemporaryDirectory() as tmp:
            self.pidhotuvaty(tmp, "RANGE = (0, 4)\nE = [(2, 'НЕІСНУЮЧИЙ_ФРАГМЕНТ', 'x', 1)]\nCOMMENTS = []\n")
            r = subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), '..', 'pravky_tools.py'), 'build'],
                               cwd=tmp, capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertNotIn('Traceback', r.stderr)
            self.assertIn('НЕ ЗНАЙДЕНО', r.stdout)

    def test_tochni_bez_pravok_332(self):
        """3.3.2: абзац TOCHNI не змінюють і правки в режимі рецензування; check звіряє прийнятий текст."""
        bk, ck, zh, x, log = self.prohid("RANGE = (0, 4)\nE = []\nCOMMENTS = []\nTOCHNI = [4]\n"
                                         "GENERIC = [([2, 4], 'Порядку', 'порядку', False), ([2, 4], 'судом', 'судами', False)]\n")
        self.assertEqual((bk, ck), (0, 0), log)
        self.assertIn('абзац захищено (TOCHNI)', log)
        self.assertIn('Порядку з', x)
        self.assertEqual(zh['tochni_povni'], [4])
        bk, ck, zh, x, log = self.prohid("RANGE = (0, 4)\nE = [(4, 'Порядку', 'порядку', 1)]\nCOMMENTS = []\nTOCHNI = [4]\n")
        self.assertEqual(bk, 1, log)

    def test_generic_nbsp_332(self):
        """3.3.2: системна заміна переносить нерозривні пробіли з фрагмента, як точкова."""
        bk, ck, zh, x, log = self.prohid("RANGE = (0, 4)\nE = []\nCOMMENTS = []\n"
                                         "GENERIC = [([3], 'суддя Петров І.І. зазначив', 'суддя Петров І.І. повідомив', False)]\n")
        self.assertEqual((bk, ck), (0, 0), log)
        import html, re
        acc = re.sub(r'<w:del\s[^>]*>.*?</w:del>', '', x, flags=re.S)
        tekst = html.unescape(''.join(re.findall(r'<w:t(?:\s[^>]*)?>([^<]*)</w:t>', acc)))
        self.assertIn('Петров\u00a0І.І. повідомив', tekst)

    def test_zhurnal_poz_332(self):
        """3.3.2: кожна зміна build має позицію в тексті оригіналу; check звіряє позиції."""
        import contextlib, io, json, zipfile
        bk, ck, zh, x, log = self.prohid("RANGE = (0, 4)\nE = []\nCOMMENTS = []\nTOCHNI = [4]\n")
        self.assertEqual((bk, ck), (0, 0), log)
        self.assertTrue(all('poz' in z for z in zh['zminy']))
        zm = [z for z in zh['zminy'] if z['typ'] == 'apostrof'][0]
        self.assertEqual(P.rozbizhnosti_poz("ab'c", 'ab’c')[0], [('apostrof', 2, 3)])
        # зсунута позиція — розбіжність
        zapys = dict(zm, poz=zm['poz'] + 1)
        self.assertEqual(P.zistavyty_zhurnal([('apostrof', zm['poz'], zm['poz'] + 1)], [zapys]),
                         ([('apostrof', zm['poz'], zm['poz'] + 1)], [('apostrof', zm['poz'] + 1)]))
        # запис без poz (linebreak_nbsp.py) — за видом
        self.assertEqual(P.zistavyty_zhurnal([('nbsp', 5, 6)], [{'typ': 'nbsp'}]), ([], []))

    def test_minimalni_mezhi_34(self):
        """3.4 (№ 192): незмінні слова на краях фрагмента — поза ревізією."""
        def yadro(a, b):
            p, s = P.minimalni_mezhi(a, b)
            return a[p:len(a) - s], b[p:len(b) - s]
        self.assertEqual(yadro('О 11:15', 'Об 11:15'), ('О', 'Об'))
        self.assertEqual(yadro('Водночас, у', 'Водночас у'), ('Водночас,', 'Водночас'))
        self.assertEqual(yadro('мети і завдань', 'мети й завдань'), ('і', 'й'))
        self.assertEqual(yadro('a c', 'a b c'), ('c', 'b c'))   # чисте вставлення — з опорою на слово
        self.assertEqual(yadro('x', 'y'), ('x', 'y'))

    def test_minimalni_revizii_u_faili_34(self):
        import html, re
        bk, ck, zh, x, log = self.prohid("RANGE = (0, 4)\nE = [(3, 'суддя Петров І.І. зазначив', 'суддя Петров І.І. повідомив', 1)]\nCOMMENTS = []\n")
        self.assertEqual((bk, ck), (0, 0), log)
        potochni = [m for m in re.finditer(r'<w:(del|ins)\s[^>]*?w:id="(\d+)"[^>]*>(.*?)</w:\1>', x, re.S) if int(m.group(2)) > 9002]
        teksty = {(m.group(1), html.unescape(''.join(re.findall(r'<w:(?:t|delText)[^>]*>([^<]*)<', m.group(3))))) for m in potochni}
        self.assertEqual(teksty, {('del', 'зазначив'), ('ins', 'повідомив')})
        bk, ck, zh, x2, log = self.prohid("RANGE = (0, 4)\nE = [(3, 'суддя Петров І.І. зазначив', 'суддя Петров І.І. повідомив', 1)]\n"
                                          "COMMENTS = []\nMINIMALNI_REVIZII = False\n")
        self.assertIn('Петров', ''.join(re.findall(r'<w:delText[^>]*>([^<]*)<', x2)))

    def test_perenesty_nbsp(self):
        nb = '\u00a0'
        self.assertEqual(P.perenesty_nbsp('суддя Петров' + nb + 'І.І. зазначив', 'суддя Петров І.І. повідомив'),
                         ('суддя Петров' + nb + 'І.І. повідомив', 0))
        self.assertEqual(P.perenesty_nbsp('12' + nb + 'травня', '14 травня'), ('14' + nb + 'травня', 0))
        self.assertEqual(P.perenesty_nbsp('а' + nb + 'б', 'в г')[1], 1)
