"""protokoly_poshuk.py 2.7.1: опис покажчика (meta.json) не того типу і обрізаний файл запасного покажчика.

Автор: В'ячеслав Плескач. 22.12.2026. Без мережі. На 2.7.0 обидва тести падають: AttributeError чи KeyError замість причини;
обрізаний gzip без запису версії приймався за кеш (збій — лише під час пошуку).
"""
import contextlib
import gzip
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_audyt_edrsr_raund3 as T3  # noqa: E402

_Baza = next(k for k in vars(T3).values() if isinstance(k, type) and hasattr(k, "falshyvyi_gh"))


class OpysPokazhchyka(_Baza):
    def test_meta_ne_toho_typu(self):
        dob, r26 = self.meta, self.meta["roky"]["2026"]
        zli = ['"x"', "5", "[1]", "null", "", *(json.dumps({**dob, **k}) for k in (
            {"roky": ["2026"]}, {"roky": {}}, {"roky": {"2026": "x"}}, {"roky": {"2026": {}}}, {"roky": {"x": r26}}, {"roky": {"2026": {**r26, "tag": 5}}}, {"den_ostannii": 20261218},
            {"den_ostannii": ""}, {"den_pershyi": None}, *({"roky": {"2026": {**r26, k: "x"}}} for k in ("mizhrichni", "konflikty_versii", "kliuch_versiia"))))]
        for v in zli:
            with self.subTest(v[:110]):
                shutil.rmtree(self.kesh, ignore_errors=True)
                os.makedirs(self.d)
                rows, _, kod, _ = self.zapusk_r(self.falshyvyi_gh(self.aktyv(self.novyi), meta_json=v), self.falshyvyi_run(self.novyi))
                self.assertEqual((list(rows), "непридатний" in str(kod)), ([], True), kod)
        rows, _, kod, _ = self.zapusk_r(self.falshyvyi_gh(self.aktyv(self.novyi)), self.falshyvyi_run(self.novyi))
        self.assertEqual((kod, len(rows)), (None, 2))                                             # справний опис — працює

    def test_zapasnyi_obrizanyi(self):
        R, b = self.R, gzip.compress("".join(f"{i}\t{i * 7919}\n" for i in range(20000)).encode())
        zavantazheno = []

        def run(cmd, **kw):
            zavantazheno.append(cmd[-1])
            Path(cmd[cmd.index("-o") + 1]).write_bytes(b)
            return subprocess.CompletedProcess(cmd, 0)
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stderr(io.StringIO()), mock.patch.object(R.subprocess, "run", run):
            for vmist, raz in ((b, 0), (b[:len(b) // 2], 1), (b[:-6], 1), (b"", 1), (b"<html>", 1)):
                with self.subTest(len(vmist)):
                    f = Path(t, f"{len(vmist)}.gz")
                    f.write_bytes(vmist)
                    zavantazheno.clear()
                    for _ in range(2):                                                          # вдруге — з кешу
                        self.assertEqual(R.fetch("ID", str(f)), str(f))
                    self.assertEqual((f.read_bytes(), len(zavantazheno)), (b, raz))


for _n in dir(OpysPokazhchyka):          # лише власні тести, без успадкованих
    if _n.startswith("test") and _n not in vars(OpysPokazhchyka):
        setattr(OpysPokazhchyka, _n, None)
del _Baza, _n

if __name__ == "__main__":
    unittest.main()
