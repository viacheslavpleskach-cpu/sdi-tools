"""Додаткові тести на синтетичній базі test_audyt5_perekhid."""
import unittest
from pathlib import Path
import test_audyt5_perekhid as base

class Guard(unittest.TestCase):
    def setUp(self):
        self.p=base.Perekhid()
        self.p.setUp()
        self.addCleanup(self.p.tearDown)
    def run_case(self):
        return self.p.zapusk()[0]
    def invalid(self,txt):
        Path(self.p.ids).write_text(txt,encoding="utf8")
        self.assertEqual((self.run_case(),self.run_case(),Path(self.p.out).exists()),(2,2,False))
    def test_empty(self): self.invalid("")
    def test_unknown(self): self.invalid("missing")
    def test_duplicate(self): self.invalid("1дп:2/1дп/15-20\n"*2)
    def test_no_text(self): self.invalid("1дп:3/1дп/15-20")
    def test_json_wrong_key(self):
        self.p.ids+=".json"
        self.invalid('{"wrong":{}}')
    def test_changed_scope(self):
        self.assertEqual(self.run_case(),0)
        Path(self.p.ids).write_text("1дп:1/1дп/15-20",encoding="utf8")
        self.assertEqual(self.run_case(),2)
    def test_changed_input(self):
        self.assertEqual(self.run_case(),0)
        with open(self.p.dani,"a") as f:f.write(" ")
        self.assertEqual(self.run_case(),2)
    def test_lost_backup(self):
        self.assertEqual(self.run_case(),0)
        next(Path(self.p.rez).glob("dodatky_do*")).unlink()
        self.assertEqual(self.run_case(),2)
    def test_unknown_out(self):
        Path(self.p.out).write_bytes(b"previous")
        self.assertEqual((self.run_case(),Path(self.p.out).read_bytes()),(2,b"previous"))
