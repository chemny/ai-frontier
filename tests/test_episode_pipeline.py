import copy, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import pipeline_state as ps
import check_narration as cn
import accept_episode as ae

class Tasks(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.r=Path(self.tmp.name)
  for name in ['script','voice','graphics','movie']: (self.r/name).write_text(name)
  self.m={'project_id':'test','tasks':[
   {'id':'voice','inputs':{'script':'script'},'outputs':{'voice':'voice'},'checks':{'quality':'voice-check.json'}},
   {'id':'layout','inputs':{'graphic':'graphics'},'outputs':{'frame':'graphics'},'checks':{'layout':'layout-check.json'}},
   {'id':'export','depends_on':['voice','layout'],'outputs':{'movie':'movie'},'checks':{'technical':'export-check.json'}}]}
 def finish(self,id):
  row=next(x for x in ps.plan(self.m,self.r)['tasks'] if x['id']==id)
  ps.write(self.r/(id+'-check.json'),{'status':'pass','task_signature':row['signature'],'outputs':row['outputs']})
  ps.checkpoint(self.m,self.r,id)
 def all_done(self):
  for id in ['voice','layout','export']:self.finish(id)
 def test_repeated_plan_reuses(self):
  self.all_done();self.assertEqual([x['action'] for x in ps.plan(self.m,self.r)['tasks']],['reuse']*3)
 def test_local_graphic_change(self):
  self.all_done();(self.r/'graphics').write_text('changed')
  rows=ps.plan(self.m,self.r)['tasks'];self.assertEqual(rows[0]['action'],'reuse');self.assertNotEqual(rows[1]['action'],'reuse');self.assertEqual(rows[2]['action'],'blocked')
 def test_output_corruption(self):
  self.all_done();(self.r/'voice').write_text('bad');self.assertNotEqual(ps.plan(self.m,self.r)['tasks'][0]['action'],'reuse')
 def test_changed_check(self):
  self.all_done();(self.r/'voice-check.json').write_text('{}');self.assertNotEqual(ps.plan(self.m,self.r)['tasks'][0]['action'],'reuse')
 def test_missing_input(self):
  (self.r/'script').unlink();self.assertEqual(ps.plan(self.m,self.r)['tasks'][0]['action'],'blocked')
 def test_settings_invalidates(self):
  self.all_done();self.m['tasks'][0]['settings']={'seed':7};self.assertNotEqual(ps.plan(self.m,self.r)['tasks'][0]['action'],'reuse')
 def test_checkpoints_require_evidence(self):
  with self.assertRaises(ValueError):ps.checkpoint(self.m,self.r,'voice')
 def test_approval_version(self):
  t=self.m['tasks'][0];t['requires_approval']=True
  row=ps.plan(self.m,self.r)['tasks'][0];self.assertIn('approval_required',row['reasons'])
  t['approval']={'status':'approved','signature':row['signature'],'record':'explicit test approval'}
  self.assertNotIn('approval_required',ps.plan(self.m,self.r)['tasks'][0]['reasons'])
  (self.r/'script').write_text('new');self.assertIn('approval_required',ps.plan(self.m,self.r)['tasks'][0]['reasons'])
 def test_recovery_not_resubmit(self):
  (self.r/'job').mkdir();self.m['tasks'][0]['job_dir']='job';ps.write(self.r/'job/submission.json',{'prompt_id':'existing'})
  row=ps.plan(self.m,self.r)['tasks'][0];self.assertEqual(row['action'],'inspect_existing_job');self.assertEqual(row['prompt_id'],'existing')
 def test_ambiguous_submission(self):
  (self.r/'job').mkdir();self.m['tasks'][0]['job_dir']='job';ps.write(self.r/'job/submission-intent.json',{})
  self.assertIn('ambiguous_submission',ps.plan(self.m,self.r)['tasks'][0]['reasons'])
 def test_cycle_and_unknown(self):
  for dep in ['export','unknown']:
   m=copy.deepcopy(self.m);m['tasks'][0]['depends_on']=[dep]
   with self.assertRaises(ValueError):ps.plan(m,self.r)
 def test_project_isolation(self):
  self.all_done();m=copy.deepcopy(self.m);m['project_id']='other';self.assertNotEqual(ps.plan(m,self.r)['tasks'][0]['action'],'reuse')
 def test_move_root(self):
  self.all_done();other=self.r/'moved';other.mkdir()
  for p in self.r.iterdir():
   if p.is_file():(other/p.name).write_bytes(p.read_bytes())
  self.assertEqual([x['action'] for x in ps.plan(self.m,other)['tasks']],['reuse']*3)

class Narration(unittest.TestCase):
 def check(self,expected,actual,**kw):return cn.compare(expected,[{'text':actual,'start':0,'end':4}],**kw)
 def test_punctuation(self):self.assertEqual(self.check('大家好，这里是 AI。','大家好这里是AI')['status'],'pass')
 def test_omission(self):self.assertTrue(self.check('开始然后检查最后结束','开始最后结束')['issues'])
 def test_repetition(self):self.assertTrue(self.check('开始检查结束','开始检查检查结束')['issues'])
 def test_truncation(self):self.assertIn('possible_truncation',[i['type'] for i in self.check('开始检查结束','开始检查')['issues']])
 def test_order(self):self.assertTrue(self.check('先检查输入再检查输出','先检查输出再检查输入')['issues'])
 def test_number_and_negation(self):
  for a,b in [('需要100万元','需要10万元'),('不能自动操作','能自动操作')]:
   self.assertIn('critical_term',[i['type'] for i in self.check(a,b)['issues']])
 def test_mapping_cannot_hide_critical(self):
  r=self.check('投入100万元','投入10万元',mappings=[{'from':'10','to':'100','reason':'test','reviewer':'tester'}]);self.assertEqual(r['status'],'pending_human_review')
 def test_protected_name(self):self.assertTrue(self.check('皮查伊说','皮茶衣说',protected=['皮查伊'])['issues'])
 def test_gap(self):
  r=cn.compare('开始结束',[{'text':'开始','start':0,'end':1},{'text':'结束','start':6,'end':7}]);self.assertIn('unrecognized_interval',[i['type'] for i in r['issues']])
 def test_empty(self):self.assertNotEqual(cn.compare('',[])['status'],'pass')
 def test_binding_and_coverage(self):
  with tempfile.TemporaryDirectory() as folder:
   r=Path(folder);(r/'audio').write_text('fixture only');ps.write(r/'asr',{'segments':[{'text':'你好','start':0,'end':1}]})
   m={'paragraph_ids':['p'],'paragraphs':[{'id':'p','text':'你好','audio':'audio','asr':'asr'}]}
   self.assertNotEqual(cn.run(m,r)['status'],'pass')
   m['paragraphs'][0]['asr_binding']={'audio_sha256':ps.digest(r/'audio'),'asr_sha256':ps.digest(r/'asr')}
   self.assertEqual(cn.run(m,r)['status'],'pass');(r/'audio').write_text('changed');self.assertNotEqual(cn.run(m,r)['status'],'pass')
   m['paragraph_ids'].append('missing');self.assertFalse(cn.run(m,r)['coverage'])

class Acceptance(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.r=Path(self.tmp.name);(self.r/'script').write_text('script')
  self.m={'project_id':'test','subjects':{'script':'script'},'requirements':{},'evidence':{}}
 def evidence(self,key,kind):
  subjects={'script':ps.digest(self.r/'script')};self.m['requirements'][key]=['script']
  receipt={'project_id':'test','check':key,'subjects':subjects,'status':'pass','scope':'fixture','reviewer':'tester','record':'explicit fixture review'}
  if kind=='automatic':
   ps.write(self.r/'raw.json',{'status':'pass'});receipt.update(source_report='raw.json',source_report_sha256=ps.digest(self.r/'raw.json'))
  ps.write(self.r/key,receipt);self.m['evidence'][key]={'kind':kind,'subjects':subjects,'report':key,'report_sha256':ps.digest(self.r/key)}
 def test_missing_never_pass(self):self.assertNotEqual(ae.aggregate(self.m,self.r,'export')['status'],'pass')
 def test_stage_specific(self):
  for k,v in ae.STAGES['content'].items():self.evidence('content.'+k,v)
  self.assertEqual(ae.aggregate(self.m,self.r,'content')['status'],'pass');self.assertNotEqual(ae.aggregate(self.m,self.r,'voice')['status'],'pass')
 def test_version_change(self):
  self.evidence('content.structure','automatic');(self.r/'script').write_text('new');self.assertEqual(ae.aggregate(self.m,self.r,'content')['checks'][0]['status'],'needs_work')
 def test_failed_original_cannot_pass(self):
  self.evidence('content.structure','automatic');ps.write(self.r/'raw.json',{'status':'failed'})
  receipt=ps.read(self.r/'content.structure');receipt['source_report_sha256']=ps.digest(self.r/'raw.json');ps.write(self.r/'content.structure',receipt)
  self.m['evidence']['content.structure']['report_sha256']=ps.digest(self.r/'content.structure')
  self.assertEqual(ae.aggregate(self.m,self.r,'content')['checks'][0]['status'],'needs_work')
 def test_human_record_required(self):
  self.evidence('content.facts','human');p=self.r/'content.facts';x=ps.read(p);del x['reviewer'];ps.write(p,x);self.m['evidence']['content.facts']['report_sha256']=ps.digest(p)
  self.assertEqual(ae.aggregate(self.m,self.r,'content')['checks'][1]['status'],'pending_human_review')
 def test_cross_project(self):
  self.evidence('content.structure','automatic');self.m['project_id']='other';self.assertEqual(ae.aggregate(self.m,self.r,'content')['checks'][0]['status'],'needs_work')


class EdgeCases(unittest.TestCase):
 def test_json_selection_does_not_use_unrelated_fields(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);ps.write(r/'p',{'graphics':'a','voice':'b'})
   a,_=ps.fingerprints(r,{'x':{'path':'p','select':['voice']}})
   ps.write(r/'p',{'graphics':'changed','voice':'b'})
   b,_=ps.fingerprints(r,{'x':{'path':'p','select':['voice']}});self.assertEqual(a,b)
   _,missing=ps.fingerprints(r,{'x':{'path':'p','select':['missing']}});self.assertTrue(missing)
 def test_invalid_asr_time(self):
  with self.assertRaises(ValueError):cn.segments({'segments':[{'text':'test','start':2,'end':1}]})
 def test_high_similarity_does_not_hide_number(self):
  text='正常内容继续正常解释'*50
  r=cn.compare(text+'100万元',[{'text':text+'10万元','start':0,'end':120}]);self.assertGreater(r['similarity'],.99);self.assertEqual(r['status'],'pending_human_review')
 def test_user_acceptance_is_not_technical_check(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);(r/'audio').write_text('test');h={'audio':ps.digest(r/'audio')}
   ps.write(r/'receipt',{'project_id':'x','check':'voice.voice_acceptance','subjects':h,'status':'pass','source_report':'technical'})
   m={'project_id':'x','subjects':{'audio':'audio'},'requirements':{'voice.voice_acceptance':['audio']},'evidence':{'voice.voice_acceptance':{'kind':'automatic','subjects':h,'report':'receipt','report_sha256':ps.digest(r/'receipt')}}}
   out=ae.aggregate(m,r,'voice');self.assertEqual(out['checks'][-1]['status'],'needs_work')

if __name__=='__main__':unittest.main()
