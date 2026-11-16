import unittest,importlib.util,json,copy,tempfile,subprocess,sys,socket,time,urllib.request,urllib.error,wave
from pathlib import Path
BUNDLE=Path(__file__).parents[1]/'assets/graphics-workbench'
spec=importlib.util.spec_from_file_location('graphics_render',BUNDLE/'render.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def plan(rel='parallel'):
 count=3 if rel in ['parallel','process','case'] else 2
 return {'revision':1,'width':1344,'height':768,'fps':24,'audio':False,'scenes':[{'id':'one','relation':rel,'title':'解释任务','source_label':'来源','evidence_ids':['E1'],'transition':'cut','duration_frames':240,'nodes':[{'title':'任务'+str(i),'detail':'具体说明','at':i*3,'until':240,'emphasis':[24+i*60,60+i*60]} for i in range(count)]}]}
class TemplateTests(unittest.TestCase):
 def test_six_templates(self):
  for rel in m.TYPES:
   with self.subTest(rel=rel):self.assertIn('解释任务',m.build(plan(rel)))
 def test_timeline_accumulates_approved_templates(self):
  p=plan();b=copy.deepcopy(p['scenes'][0]);b['id']='two';p['scenes'].append(b);h=m.build(p);self.assertIn('data-duration="20.0"',h);self.assertIn('data-start="10.0"',h)
 def test_preview_only_media_control(self):
  self.assertNotIn('au.play()',m.build(plan()));self.assertIn('au.play()',m.build(plan(),True))
 def test_timing_rejected(self):
  p=plan();p['scenes'][0]['nodes'][0]['at']=999
  with self.assertRaises(ValueError):m.build(p)
 def test_cardinality_rejected(self):
  p=plan('comparison');p['scenes'][0]['nodes'].append(copy.deepcopy(p['scenes'][0]['nodes'][0]))
  with self.assertRaises(ValueError):m.build(p)
 def test_escaped_content(self):
  p=plan();p['scenes'][0]['title']='<script>x</script>';self.assertIn('&lt;script&gt;',m.build(p))
 def test_invalid_color_rejected(self):
  p=plan();p['scenes'][0]['accent']="';alert(1)//"
  with self.assertRaises(ValueError):m.build(p)
 def test_layers_exported(self):
  p=plan();p['layers']={'graphics':False,'captions':False};h=m.build(p);self.assertIn('.scene{display:none}',h);self.assertIn('.caption{display:none}',h)
 def test_transition_rejected(self):
  p=plan();p['scenes'][0]['transition']='fade'
  with self.assertRaises(ValueError):m.build(p)
 def test_long_copy_rejected(self):
  p=plan();p['scenes'][0]['nodes'][0]['detail']='长'*40
  with self.assertRaises(ValueError):m.build(p)
 def test_locked_scene_rejected(self):
  p=plan();prefix={'count':1,'frames':240,'scenes':copy.deepcopy(p['scenes']),'captions':[],'html':'<div>已确认</div>','animations':''};p['scenes'][0]['title']='修改'
  with self.assertRaises(ValueError):m.build(p,prefix=prefix)
 def test_locked_markup_preserved(self):
  p=plan();prefix={'count':1,'frames':240,'scenes':copy.deepcopy(p['scenes']),'captions':[],'html':'<div>已确认</div>','animations':''};self.assertIn(prefix['html'],m.build(p,prefix=prefix))
 def test_sample_plan_has_no_unresolved_placeholders(self):
  h=m.build(json.loads((BUNDLE/'project.example.json').read_text()));self.assertNotIn('{{',h)
class InitTests(unittest.TestCase):
 def test_create_and_refuse_overwrite(self):
  with tempfile.TemporaryDirectory() as folder:
   r=Path(folder);font=r/'font.woff2';font.write_bytes(b'test-font');gsap=r/'gsap.js';gsap.write_text('// fixture');out=r/'new'
   cmd=[sys.executable,str(BUNDLE.parents[1]/'scripts/graphics_workbench.py'),'--output',str(out),'--plan',str(BUNDLE/'project.example.json'),'--font',str(font),'--gsap',str(gsap)]
   first=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(first.returncode,0,first.stderr);self.assertIn('data-duration="60.0"',(out/'index.html').read_text());self.assertTrue((out/'templates/parallel.html').exists());self.assertTrue((out/'script-plan.json').exists());self.assertFalse((out/'editor.html').exists());self.assertFalse((out/'server.py').exists());self.assertIn('data-fps="24"',(out/'index.html').read_text())
   second=subprocess.run(cmd,capture_output=True,text=True);self.assertNotEqual(second.returncode,0);self.assertIn('目标目录已存在',second.stderr)
 def test_missing_dependency_does_not_create_directory(self):
  with tempfile.TemporaryDirectory() as folder:
   r=Path(folder);out=r/'new';cmd=[sys.executable,str(BUNDLE.parents[1]/'scripts/graphics_workbench.py'),'--output',str(out),'--plan',str(BUNDLE/'project.example.json'),'--font',str(r/'absent.woff2'),'--gsap',str(r/'absent.js')]
   result=subprocess.run(cmd,capture_output=True,text=True);self.assertNotEqual(result.returncode,0);self.assertFalse(out.exists());self.assertIn('缺少font文件',result.stderr)
if __name__=='__main__':unittest.main()
