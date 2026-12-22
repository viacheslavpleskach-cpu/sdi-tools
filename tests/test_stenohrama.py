"""Офлайн-тести stenohrama.py (скіл «court-hearing-transcripts»): без мережі, ffmpeg і моделі Whisper.

Автор: В'ячеслав Плескач. З 22.12.2026 (реєстр пропозицій, № 299). ПІБ, номери й тексти вигадані.
"""
import contextlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import stenohrama as st  # noqa: E402

PROTOKOL = """<html><style>td{x}</style><table>
<tr><td>Справа № 000/1111/24</td></tr><tr><td>23.10.2026 року</td></tr>
<tr><td>Головуючий суддя Зразковий З. З. (суд)</td></tr>
<tr><td>1 10:00:05 23.10.2026 Секретар - Включено відеозапис 0123456789abcdef0123456789abcdef_01234567-89ab-cdef-0123-456789abcdef.mp4</td></tr>
<tr><td>2 10:00:20 23.10.2026 Головуючий суддя : Зразковий З. З. - Виступ</td></tr>
<tr><td>3 10:01:00 23.10.2026 Захисник : Прикладна О. І. - Виступ</td></tr>
</table></html>"""


def seg(s, e, t, lp=-0.2, **k):
    return dict(s=s, e=e, t=t, lp=lp, **k)


class Osnova(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def zapys(self, nazva, ryadky):
        p = self.t / nazva
        p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in ryadky), encoding="utf-8")
        return str(p)

    def pusk(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            kod = st.main([str(a) for a in args])
        return kod, out.getvalue(), err.getvalue()

    def chytaty(self, p):
        return [json.loads(x) for x in pathlib.Path(p).read_text(encoding="utf-8").splitlines()]


class TestFetch(Osnova):
    def fetch(self, vmist, kod=0, nazva="zapys.mp4"):
        def pidstavnyi(cmd, **_):
            if kod == 0:
                pathlib.Path(cmd[cmd.index("-o") + 1]).write_bytes(vmist)
            return subprocess.CompletedProcess(cmd, kod, f'content-disposition: attachment; filename="{nazva}"', "збій")
        with mock.patch.object(st.subprocess, "run", pidstavnyi):
            return self.pusk("fetch", "https://drive.google.com/file/d/" + "a" * 25 + "/view", "--out", self.t / "media")

    def test_zapys(self):
        kod, vyvid, _ = self.fetch(b"\0" * 5000)
        self.assertEqual(kod, 0)
        self.assertEqual(os.listdir(self.t / "media"), ["zapys.mp4"])
        self.assertIn("5000", vyvid)

    def test_storinka_vkhodu(self):
        """До 22.12.2026 сторінка входу зберігалася під назвою запису, код — 0."""
        kod, _, err = self.fetch(b"<html><title>Google Drive - Sign in</title>")
        self.assertEqual(kod, 1)
        self.assertEqual(os.listdir(self.t / "media"), [])
        self.assertIn("не відкритий за посиланням", err)

    def test_zbii(self):
        self.assertEqual(self.fetch(b"", kod=6)[0], 1)

    def test_protokol_html_ne_vidkydaietsia(self):
        self.assertEqual(self.fetch(PROTOKOL.encode(), nazva="protokol.html")[0], 0)

    def test_id(self):
        i = "a1-B_" * 5
        for x in (i, f"https://drive.google.com/file/d/{i}/view?usp=sharing", f"https://drive.google.com/open?id={i}"):
            self.assertEqual(st.drive_id(x), i)


class TestProtokol(Osnova):
    def test_rozbir(self):
        p = self.t / "p.html"
        p.write_text(PROTOKOL, encoding="utf-8")
        r = st.parse_protokol(str(p))
        self.assertEqual((r["sprava"], r["data"], r["start"]), ("000/1111/24", "23.10.2026", "10:00:05"))
        self.assertEqual([(d["chas"], d["rol"], d["osoba"]) for d in r["dii"][1:]],
                         [("10:00:20", "Головуючий суддя", "Зразковий З. З."), ("10:01:00", "Захисник", "Прикладна О. І.")])


class TestFiltry(unittest.TestCase):
    def test_fantomy(self):
        for t in ("Дякую за перегляд!", "Субтитрувальник", "Дякую.", st.PROMPT):
            self.assertTrue(st.is_phantom(t), t)
        for t in ("Дякую, сідайте, будь ласка.", "Захисник, прошу, Ваше слово щодо клопотання.", "Так."):
            self.assertFalse(st.is_phantom(t), t)

    def test_zbiini(self):
        self.assertFalse(st.is_bad(seg(0, 1, "Суд оголошує перерву.")))
        for s in (seg(0, 1, "the court"), seg(0, 1, "так", lp=-1.2), seg(0, 1, "так", temp=0.6), seg(0, 1, "так", cr=3)):
            self.assertTrue(st.is_bad(s), s)

    def test_pidkazka_obrizaietsia(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(len(st.make_prompt("Слово " * 50).split()), st.PROMPT_MAX_WORDS)
        self.assertIn("обрізано", err.getvalue())

    def test_chas(self):
        self.assertEqual((st.hms(3661), st.mmss(61), st.mmss(3661), st.to_sec("10:00:05")), ("01:01:01", "01:01", "1:01:01", 36005))


class TestImportMerge(Osnova):
    def test_import_json_xxl(self):
        p = self.t / "zapys.large-v3.json"
        p.write_text(json.dumps({"segments": [
            {"start": 0, "end": 5, "text": " Добрий день.", "avg_logprob": -0.2},
            {"start": 5, "end": 8, "text": "thank you", "avg_logprob": -0.3},
            {"start": 20, "end": 25, "text": "Суд оголошує перерву.", "avg_logprob": -0.2}]}), encoding="utf-8")
        self.pusk("import", p, "--duration", 40)
        self.assertEqual([s["bad"] for s in self.chytaty(self.t / "zapys.local.jsonl")], [False, True, False])
        # збійний сегмент + пропуск 8–20 с — один відрізок; хвіст 25–40 с — другий
        self.assertEqual(json.loads((self.t / "zapys.spans.json").read_text()), [[4.5, 20.5], [24.5, 40]])

    def test_obrizanyi_sehment(self):
        self.pusk("import", self.zapys("z.jsonl", [seg(0, 25, "довгий текст без крапки"), seg(25, 50, "довгий текст.")]))
        self.assertEqual([s["bad"] for s in self.chytaty(self.t / "z.local.jsonl")], [True, False])

    def test_merge(self):
        lok = self.zapys("z.local.jsonl", [seg(0, 5, "Перше.", bad=False), seg(5, 8, "xxx", bad=True), seg(8.2, 12, "Третє.", bad=False)])
        fix = self.zapys("z.spans.fix.jsonl", [{"span": 0, "a": 4.5, "b": 8.5, "segs": [seg(5, 8, "Друге."), seg(8, 8.4, "Дякую.")]}])
        self.pusk("merge", lok, fix)
        m = self.chytaty(self.t / "z.merged.jsonl")
        self.assertEqual([s["t"] for s in m], ["Перше.", "Друге.", "Третє."])  # сусідні якісні не «з'їдено», фантом — ні
        self.assertEqual([s.get("src") for s in m], [None, "fix", None])


class TestDraft(Osnova):
    def test_protokol_i_mitky(self):
        p = self.t / "p.html"
        p.write_text(PROTOKOL, encoding="utf-8")
        j = self.zapys("z.jsonl", [seg(16, 20, "Розпочато."), seg(60, 65, "Маю клопотання.", lp=-0.9)])
        _, vyvid, _ = self.pusk("draft", j, "--protokol", p)
        self.assertEqual(vyvid.strip().splitlines()[2:], [
            "| 00:16 | 10:00:21 | Суддя Зразковий З. З. | Розпочато. |",
            "| 01:00 | 10:01:05 | Захисник Прикладна О. І. | Маю клопотання. [?] |"])

    def test_zlyttia_bez_vtrat(self):
        j = self.zapys("z.jsonl", [seg(0, 2, "Раз."), seg(3, 5, "Два."), seg(40, 42, "Три.")])
        _, vyvid, _ = self.pusk("draft", j, "--merge", 30)
        self.assertEqual([r.split(" | ")[-1] for r in vyvid.strip().splitlines()[2:]], ["Раз. Два. |", "Три. |"])

    def test_zhurnal_csv(self):
        c = self.t / "d.csv"
        c.write_text("chas,rol,osoba,dia\n10:00:00,Секретар,,Включено відеозапис\n10:00:10,Прокурор,Зразко В. В.,Виступ\n", encoding="utf-8")
        _, vyvid, _ = self.pusk("draft", self.zapys("z.jsonl", [seg(10, 12, "Підтримую.")]), "--dii", c)
        self.assertIn("| 00:10 | 10:00:10 | Прокурор Зразко В. В. | Підтримую. |", vyvid)


if __name__ == "__main__":
    unittest.main()
