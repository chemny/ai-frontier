import unittest,json,importlib.util
from pathlib import Path
R=Path(__file__).resolve().parents[1];spec=importlib.util.spec_from_file_location('vg',R/'scripts/validate_graphics.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Graphics(unittest.TestCase):
 def setUp(self):self.p=json.loads((R/'assets/graphics-plan.example.json').read_text())
 def test_valid(self):self.assertEqual(m.validate(self.p),[])
 def test_false_sequence(self):self.p['scenes'][0]['edges']=[{'from':'n1','to':'n2','kind':'sequence'}];self.assertTrue(m.validate(self.p))
 def test_bad_evidence(self):self.p['scenes'][0]['nodes'][0]['evidence_ids']=['missing'];self.assertTrue(m.validate(self.p))
 def test_timing(self):self.p['scenes'][0]['nodes'][0]['until']=999;self.assertTrue(m.validate(self.p))
 def test_fade(self):self.p['scenes'][0]['transition']='fade';self.assertTrue(m.validate(self.p))
 def test_short(self):self.p['scenes'][0]['nodes'][0]['until']=10;self.assertTrue(m.validate(self.p))
