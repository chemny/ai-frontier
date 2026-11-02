import importlib.util,json,tempfile,unittest,hashlib
from pathlib import Path
spec=importlib.util.spec_from_file_location('export_server',Path(__file__).resolve().parents[1]/'assets/workbench/server.py');s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
class ExportBaselineTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.old=s.ROOT;s.ROOT=Path(self.t.name)
  for n in ['app.js','audit.js','style.css','index.html','render.mjs']:(s.ROOT/n).write_text('fixture')
 def tearDown(self):s.ROOT=self.old;self.t.cleanup()
 def fixture(self,record=True):
  p=s.ROOT/'exports/abc';p.mkdir(parents=True);(p/'project.json').write_text('{"revision":3}');(p/'opening-preview.mp4').write_bytes(b'fixture only; no video generated')
  report={'project_sha256':hashlib.sha256((p/'project.json').read_bytes()).hexdigest()}
  if record:report['renderer_hashes']=s.renderer_hashes()
  (p/'export.json').write_text(json.dumps(report));return p
 def test_no_export(self):self.assertFalse(s.latest_export()['available'])
 def test_exact_renderer(self):self.fixture();self.assertTrue(s.latest_export()['rendererMatches'])
 def test_old_export_unknown(self):self.fixture(False);self.assertFalse(s.latest_export()['rendererMatches'])
 def test_changed_renderer(self):self.fixture();(s.ROOT/'app.js').write_text('new');self.assertFalse(s.latest_export()['rendererMatches'])
 def test_failed_incomplete_export_excluded(self):p=self.fixture();(p/'opening-preview.mp4').unlink();self.assertFalse(s.latest_export()['available'])
 def test_tampered_snapshot_excluded(self):p=self.fixture();(p/'project.json').write_text('{}');self.assertFalse(s.latest_export()['available'])
if __name__=='__main__':unittest.main()
