"""No rendering: state sequences, command exits, and renderer dependency changes."""
import contextlib,copy,io,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
S=Path(__file__).resolve().parents[1];sys.path.insert(0,str(S/'scripts'))
import workbench as w, pipeline_state as ps, import_episode as ie
from renderer_contract import input_paths,hashes
from check_status import exit_code

class Waiting(unittest.TestCase):
 def sequence(self,states):
  calls=[]
  def get(url,**kw):
   calls.append(url);state=next(states)
   return io.StringIO(json.dumps({'id':'abc','status':state,'file':'existing.mp4'}))
  return calls,get
 def test_all_active_states(self):
  calls,get=self.sequence(iter(['rendering','checking','delivering','complete']))
  with patch.object(w.urllib.request,'urlopen',side_effect=get),patch.object(w.time,'sleep'):
   self.assertEqual(w.observe_export('http://fixture','abc',20)['status'],'complete')
  self.assertEqual(len(calls),4);self.assertTrue(all('/api/jobs/abc' in x for x in calls))
 def test_terminal_failures(self):
  for state in ['failed','interrupted']:
   _,get=self.sequence(iter([state]))
   with patch.object(w.urllib.request,'urlopen',side_effect=get):
    with self.assertRaises(RuntimeError):w.observe_export('http://fixture','abc',20)
 def test_unknown_status_not_pass(self):
  _,get=self.sequence(iter(['unexpected']))
  with patch.object(w.urllib.request,'urlopen',side_effect=get):
   with self.assertRaises(ValueError):w.observe_export('http://fixture','abc',20)
 def test_wrong_id(self):
  with patch.object(w.urllib.request,'urlopen',return_value=io.StringIO('{"id":"other","status":"complete"}')):
   with self.assertRaises(ValueError):w.observe_export('http://fixture','abc',20)
 def test_timeout_only_observes(self):
  calls,get=self.sequence(iter(['checking']))
  with patch.object(w.urllib.request,'urlopen',side_effect=get),patch.object(w.time,'monotonic',side_effect=[0,0,2]):
   with self.assertRaises(TimeoutError):w.observe_export('http://fixture','abc',1)
  self.assertEqual(len(calls),1)
 def test_render_submits_only_once(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);(r/'qa').mkdir();(r/'project.json').write_text('{}')
   a=type('Args',(),{'project':r,'url':'http://fixture','timeout':20})()
   calls=[]
   def request(url,*args,**kw):
    calls.append(url)
    return io.StringIO('{}' if isinstance(url,str) else '{"id":"abc"}')
   with patch.object(w,'check'),patch.object(w.urllib.request,'urlopen',side_effect=request),patch.object(w,'observe_export',return_value={'file':'existing.mp4'}) as observe,patch.object(w.subprocess,'run'):
    w.render(a)
   self.assertEqual(len(calls),2);self.assertEqual(calls[1].get_method(),'POST');observe.assert_called_once_with(a.url,'abc',20)

 def test_render_timeout_never_resubmits(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);(r/'qa').mkdir();(r/'project.json').write_text('{}')
   a=type('Args',(),{'project':r,'url':'http://fixture','timeout':1})()
   calls=[]
   def request(url,*args,**kw):
    calls.append(url);return io.StringIO('{}' if isinstance(url,str) else '{"id":"abc"}')
   with patch.object(w,'check'),patch.object(w.urllib.request,'urlopen',side_effect=request),patch.object(w,'observe_export',side_effect=TimeoutError('pending')),patch.object(w.subprocess,'run') as decode:
    with self.assertRaises(TimeoutError):w.render(a)
    decode.assert_not_called()
   self.assertEqual(sum(not isinstance(x,str) for x in calls),1)
   self.assertEqual(json.loads((r/'qa/latest-export-job.json').read_text())['id'],'abc')

class Commands(unittest.TestCase):
 def test_codes(self):
  for state in ['pass','ready','complete']:self.assertEqual(exit_code(state),0)
  for state in ['needs_work','blocked','unknown']:self.assertEqual(exit_code(state),2)
  for state in ['not_executed','pending_human_review','needs_review']:self.assertEqual(exit_code(state),3)
 def run_cli(self,script,*args):
  return subprocess.run([sys.executable,'-B',str(S/'scripts'/script),*map(str,args)],capture_output=True,text=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'},timeout=20)
 def test_acceptance_pending_and_stale(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);m=r/'a.json';out=r/'report.json'
   ps.write(m,{'project_id':'x','subjects':{},'requirements':{},'evidence':{}})
   p=self.run_cli('accept_episode.py',m,'--stage','content','--out',out);self.assertEqual(p.returncode,3,p.stderr)
   (r/'script').write_text('text')
   ps.write(m,{'project_id':'x','subjects':{'s':'script'},'requirements':{'content.structure':['s']},'evidence':{'content.structure':{'subjects':{'s':'old'}}}})
   p=self.run_cli('accept_episode.py',m,'--stage','content','--out',out);self.assertEqual(p.returncode,2,p.stderr)
 def test_narration_missing_pending(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);ps.write(r/'n.json',{'paragraph_ids':['p'],'paragraphs':[{'id':'p','audio':'missing','asr':'missing'}]})
   p=self.run_cli('check_narration.py','check',r/'n.json','--out',r/'out.json');self.assertEqual(p.returncode,3,p.stderr)
 def test_plan_not_ready_not_zero(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);ps.write(r/'m.json',{'project_id':'x','tasks':[{'id':'a','inputs':{'x':'missing'}}]})
   p=self.run_cli('pipeline_state.py','plan',r/'m.json');self.assertEqual(p.returncode,2,p.stderr)
 def test_inspect_missing_assets(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);ps.write(r/'project.json',{'assets':{},'narration':{'path':'missing'}})
   p=self.run_cli('workbench.py','inspect',r);self.assertEqual(p.returncode,2,p.stderr)

 def test_invalid_report_input_exit_two(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);(r/'a.json').write_text('{broken')
   p=self.run_cli('accept_episode.py',r/'a.json','--stage','content','--out',r/'out.json');self.assertEqual(p.returncode,2,p.stderr)
   self.assertEqual(json.loads(p.stdout)['status'],'needs_work')

class Tracking(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.r=Path(self.tmp.name)
  for name in ['app.js','audit.js','style.css','index.html','render.mjs']:(self.r/name).write_text('fixture')
 def test_shared_inventory_has_all_files(self):
  self.assertEqual(set(input_paths(self.r)),{'app.js','audit.js','style.css','index.html','render.mjs','renderer-files.json'})
 def test_each_file_changes_fingerprint(self):
  for name in ['app.js','audit.js','style.css','index.html','render.mjs']:
   before=hashes(self.r);(self.r/name).write_text('new '+name);self.assertNotEqual(before,hashes(self.r))
 def test_missing_is_not_silently_skipped(self):
  (self.r/'audit.js').unlink();self.assertIsNone(hashes(self.r)['audit.js'])
  _,missing=ps.fingerprints(self.r,input_paths(self.r));self.assertTrue(missing)
 def test_registry_change_tracked(self):
  p=self.r/'renderer-files.json';ps.write(p,{'schema_version':1,'files':['app.js']});before=hashes(self.r)
  ps.write(p,{'schema_version':1,'files':['app.js','audit.js']});self.assertNotEqual(before['renderer-files.json'],hashes(self.r)['renderer-files.json'])
 def test_registry_path_rejected(self):
  ps.write(self.r/'renderer-files.json',{'schema_version':1,'files':['../private']})
  with self.assertRaises(ValueError):input_paths(self.r)
 def test_import_tracks_missing_files(self):
  ps.write(self.r/'project.json',{'transcript':'t','assets':{},'clips':[],'narration':{'path':'a'},'captions':[],'graphics':[],'captionStyle':{},'labelStyle':{},'fps':24})
  m=ie.build(self.r,'x');task=next(t for t in m['tasks'] if t['id']=='export')
  self.assertIn('audit.js',task['inputs']);self.assertIn('render.mjs',task['inputs'])

class OptionalInputs(unittest.TestCase):
 def test_optional_config_add_change_remove(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);spec={'runtime':{'path':'runtime.json','optional':True}}
   before,missing=ps.fingerprints(r,spec,allow_optional=True);self.assertFalse(missing)
   ps.write(r/'runtime.json',{'browser':'a'});added,_=ps.fingerprints(r,spec,allow_optional=True);self.assertNotEqual(before,added)
   ps.write(r/'runtime.json',{'browser':'b'});changed,_=ps.fingerprints(r,spec,allow_optional=True);self.assertNotEqual(added,changed)
   (r/'runtime.json').unlink();removed,_=ps.fingerprints(r,spec,allow_optional=True);self.assertEqual(before,removed)
 def test_optional_does_not_excuse_missing_output(self):
  with tempfile.TemporaryDirectory() as d:
   _,missing=ps.fingerprints(d,{'out':{'path':'missing','optional':True}});self.assertTrue(missing)

if __name__=='__main__':unittest.main()
