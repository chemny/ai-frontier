import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import hyperframes_workbench as h
class LifecycleTests(unittest.TestCase):
 def test_background_serve(self):
  with patch.object(h,'command') as cmd:
   self.assertEqual(h.main(['serve','/tmp/project','--port','8800']),0)
   self.assertIn('--background',cmd.call_args.args);self.assertNotIn('--foreground',cmd.call_args.args)
 def test_wrong_fps_blocks_before_launch(self):
  with patch.object(h,'root_info',return_value={'fps':30}),patch.object(h.subprocess,'Popen') as pop:
   with self.assertRaises(ValueError):h.render_export('/tmp/p','/tmp/out.mp4','hf')
   pop.assert_not_called()
 def test_receipt_failure_and_success(self):
  for code in [0,1,-15]:
   with self.subTest(code=code),tempfile.TemporaryDirectory() as d:
    v=Path(d)/'out.mp4';proc=MagicMock(pid=42);proc.wait.return_value=code
    def launch(args,**kw):
     self.assertEqual(args[args.index('--fps')+1],'24')
     if code==0:v.write_bytes(b'video')
     return proc
    with patch.object(h,'root_info',return_value={'fps':24}),patch.object(h,'inspect'),patch.object(h,'snapshot',return_value={'index.html':'hash'}),patch.object(h.subprocess,'Popen',side_effect=launch):
     if code:
      with self.assertRaises(RuntimeError):h.render_export(d,v,'hf')
     else:h.render_export(d,v,'hf')
     receipt=json.loads(v.with_suffix('.binding.json').read_text());self.assertEqual(receipt['returncode'],code)
     self.assertEqual(receipt['status'],'failed' if code else 'rendered_pending_check')
     self.assertTrue(v.with_suffix('.render.log').exists())
     with self.assertRaises(ValueError):h.render_export(d,v,'hf')
 def test_source_change_never_registers(self):
  with tempfile.TemporaryDirectory() as d:
   v=Path(d)/'out.mp4';proc=MagicMock(pid=42);proc.wait.return_value=0
   with patch.object(h,'root_info',return_value={'fps':24}),patch.object(h,'inspect'),patch.object(h,'snapshot',side_effect=[{'x':'old'},{'x':'new'}]),patch.object(h.subprocess,'Popen',return_value=proc):
    with self.assertRaisesRegex(ValueError,'Project changed'):h.render_export(d,v,'hf')
   self.assertEqual(json.loads(v.with_suffix('.binding.json').read_text())['status'],'failed')
if __name__=='__main__':unittest.main()
