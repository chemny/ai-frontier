from pathlib import Path
import sys,tempfile,unittest,json,time,os
from unittest.mock import patch
S=Path(__file__).resolve().parents[1];sys.path.insert(0,str(S/'assets/workbench'))
import export_jobs,storage,media_info,delivery
class StorageJobs(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)/'workbench';self.job=self.root/'exports/abcd';self.job.mkdir(parents=True)
 def tearDown(self):self.temp.cleanup()
 def record(self,**kw):
  j=dict(id='abcd',status='rendering',progress=20,created=time.time(),pid=os.getpid());j.update(kw);export_jobs.save(self.job,j);return j
 def test_durable_job(self):
  j=self.record();self.assertEqual(export_jobs.read_job(self.root,'abcd'),j);self.assertEqual(export_jobs.list_jobs(self.root)[0]['progress'],20)
 def test_stopped_worker(self):
  self.record(pid=99999999,created=0);self.assertEqual(export_jobs.read_job(self.root,'abcd')['status'],'interrupted');self.assertIsNone(export_jobs.read_job(self.root,'../abcd'))
 def test_live_worker_after_reopen(self):
  self.record(created=0);self.assertEqual(export_jobs.read_job(self.root,'abcd')['status'],'rendering')
 def test_missing_relocated_media(self):
  (self.root/'project.json').write_text(json.dumps({'assets':{'a':{'path':'media/missing.mp4'}},'narration':{'path':'audio.wav'}}));j=storage.inspect_project(self.root);self.assertEqual(len(j['missing']),2)
 def test_storage_unavailable(self):
  with patch.object(storage,'configured_root',return_value=Path('/no-such-mounted-drive')):
   with self.assertRaises(ValueError):storage.check_destination(self.root)
 def test_storage_override(self):
  with patch.object(storage,'configured_root',return_value=Path(self.temp.name)/'configured'):
   (Path(self.temp.name)/'configured').mkdir()
   with self.assertRaises(ValueError):storage.check_destination(self.root)
   storage.check_destination(self.root,explicit=True)
 def test_exact_frames(self):
  value={'streams':[{'avg_frame_rate':'24/1','nb_read_frames':'170','duration':'7.083333'}]}
  with patch.object(media_info.subprocess,'check_output',return_value=json.dumps(value).encode()):self.assertEqual(media_info.video_frames('video',24),170)
 def test_fractional_fps(self):
  value={'streams':[{'avg_frame_rate':'24000/1001','nb_read_frames':'100','duration_ts':100100,'time_base':'1/24000'}]}
  with patch.object(media_info.subprocess,'check_output',return_value=json.dumps(value).encode()):self.assertEqual(media_info.video_frames('video',24),100)
 def test_unchecked_export_not_delivered(self):
  import hashlib
  video=self.job/'opening-preview.mp4';video.write_bytes(b'test');(self.job/'export.json').write_text(json.dumps({'video_sha256':hashlib.sha256(b'test').hexdigest()}))
  with patch.object(delivery.subprocess,'run'):
   with self.assertRaisesRegex(ValueError,'尚未完成'):delivery.publish_export(self.root,self.job)
  self.assertFalse((self.root.parent/'成片').exists())
 def test_success_delivery_and_hash_guard(self):
  import hashlib
  h=hashlib.sha256(b'test').hexdigest();(self.job/'opening-preview.mp4').write_bytes(b'test');(self.job/'export.json').write_text(json.dumps({'video_sha256':h}));(self.job/'project.json').write_text(json.dumps({'title':'示例'}));(self.job/'technical-check.json').write_text(json.dumps({'status':'pass','video_sha256':h}))
  with patch.object(delivery.subprocess,'run'):j=delivery.publish_export(self.root,self.job)
  self.assertEqual(Path(j['latest']).read_bytes(),b'test');self.assertTrue(export_jobs.delivery_info(self.root)['available']);(self.job/'opening-preview.mp4').write_bytes(b'broken')
  with self.assertRaises(ValueError):delivery.publish_export(self.root,self.job)
 def test_relink_preserves_timeline(self):
  src=Path(self.temp.name)/'replacement.mp4';src.write_bytes(b'media');p={'revision':4,'fps':24,'assets':{'a':{'path':'missing.mp4'}},'clips':[{'asset':'a','inFrame':0,'duration':24}]};(self.root/'project.json').write_text(json.dumps(p))
  with patch.object(media_info,'video_frames',return_value=24):storage.relink_media(self.root,'a',src)
  new=json.loads((self.root/'project.json').read_text());self.assertEqual(new['clips'],p['clips']);self.assertEqual(new['revision'],5);self.assertTrue((self.root/new['assets']['a']['path']).exists());self.assertEqual(len(list((self.root/'revisions').glob('*.json'))),1)
 def test_worker_failure_preserves_latest(self):
  self.record();proc=type('Proc',(),{'returncode':1,'poll':lambda self:1})()
  with patch.object(export_jobs.subprocess,'Popen',return_value=proc):export_jobs.run(self.root,'abcd','http://localhost')
  self.assertEqual(export_jobs.read_job(self.root,'abcd')['status'],'failed');self.assertFalse((self.root.parent/'成片').exists())
if __name__=='__main__':unittest.main()
