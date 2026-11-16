import unittest,tempfile,sys,json,copy,importlib.util
from pathlib import Path
from unittest.mock import patch
S=Path(__file__).resolve().parents[1];sys.path.insert(0,str(S/'scripts'))
import hyperframes_workbench as h
import import_episode
spec=importlib.util.spec_from_file_location('gr',S/'assets/graphics-workbench/render.py');gr=importlib.util.module_from_spec(spec);spec.loader.exec_module(gr)
class NativeTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.r=Path(self.temp.name);self.w=self.r/'workbench';self.w.mkdir();(self.w/'audio.wav').write_bytes(b'voice')
  self.html='<div data-composition-id="main" data-width="1344" data-height="768" data-fps="24" data-duration="2"><audio src="audio.wav" data-start="0" data-duration="2"></audio></div>'
  (self.w/'index.html').write_text(self.html)
 def tearDown(self):self.temp.cleanup()
 def test_native_detection(self):self.assertTrue(h.native(self.w))
 def test_clone_same_source(self):
  h.clone(self.w,self.r/'clone');self.assertEqual(h.snapshot(self.w),h.snapshot(self.r/'clone'))
  (self.r/'clone/index.html').write_text('changed');self.assertEqual((self.w/'index.html').read_text(),self.html)
 def test_no_overwrite(self):
  with self.assertRaises(ValueError):h.clone(self.w,self.w)
 def test_missing_dependency(self):
  (self.w/'audio.wav').unlink()
  with self.assertRaises(ValueError):h.inspect(self.w)
 def test_escape_rejected(self):
  (self.w/'index.html').write_text(self.html.replace('audio.wav','../secret.wav'))
  with self.assertRaises(ValueError):h.inspect(self.w)
 def test_remote_rejected(self):
  (self.w/'index.html').write_text(self.html.replace('audio.wav','https://invalid/audio.wav'))
  with self.assertRaises(ValueError):h.inspect(self.w)
 def test_unmuted_video_rejected(self):
  (self.w/'index.html').write_text(self.html+'<video src="audio.wav"></video>')
  with self.assertRaises(ValueError):h.inspect(self.w)
 def test_task_manifest_native_no_legacy_json(self):
  p=import_episode.build(self.w,'test');self.assertEqual(p['engine'],'hyperframes');self.assertNotIn('project.json',json.dumps(p));self.assertEqual(len(p['tasks']),4)
 def test_source_change_blocks_delivery(self):
  v=self.r/'video.mp4';v.write_bytes(b'video');b=self.r/'binding.json';h.write(b,{'source_hashes':h.snapshot(self.w),'video_sha256':h.digest(v)})
  (self.w/'index.html').write_text(self.html+'<!--change-->')
  with self.assertRaises(ValueError):h.deliver(self.w,v,b)
  self.assertFalse((self.r/'成片').exists())
 def test_wrong_video_blocks_delivery(self):
  v=self.r/'video.mp4';v.write_bytes(b'video');b=self.r/'binding.json';h.write(b,{'source_hashes':h.snapshot(self.w),'video_sha256':'wrong'})
  with self.assertRaises(ValueError):h.deliver(self.w,v,b)
 def test_delivery_under_mock_media_probe(self):
  v=self.r/'video.mp4';v.write_bytes(b'video');b=self.r/'binding.json';h.write(b,{'source_hashes':h.snapshot(self.w),'video_sha256':h.digest(v)})
  pr={'streams':[{'codec_type':'video','width':1344,'height':768,'r_frame_rate':'24/1','nb_frames':'48'},{'codec_type':'audio'}]}
  with patch.object(h,'probe',return_value=pr),patch.object(h.subprocess,'run') as run:
   result=h.deliver(self.w,v,b,'测试');self.assertEqual(Path(result['latest']).read_bytes(),b'video');self.assertEqual(result['user_acceptance'],'pending');run.assert_called_once()
 def test_default_dispatch(self):
  import workbench
  with patch.object(sys,'argv',['workbench.py','create','--plan','p','--out','q']),patch.object(h,'main') as main:
   workbench.main();main.assert_called_once_with(['create','--plan','p','--out','q'])
 def test_legacy_existing_not_native(self):
  (self.w/'index.html').write_text('<canvas></canvas>');self.assertFalse(h.native(self.w))
 def test_mixed_plan(self):
  for n in ['font.woff2','gsap.js','clip.mp4','voice.wav']:(self.r/n).write_bytes(b'fixture')
  p={'width':1344,'height':768,'fps':24,'font':'font.woff2','gsap':'gsap.js','narration':'voice.wav','clips':[{'id':'a','kind':'avatar','path':'clip.mp4','duration_frames':48}],'captions':[{'text':'测试','start':0,'end':48}]};h.write(self.r/'plan.json',p)
  with patch.object(h,'probe',return_value={'format':{'duration':'2'},'streams':[]}):h.create(self.r/'plan.json',self.r/'mixed')
  text=(self.r/'mixed/index.html').read_text();self.assertIn('muted playsinline',text);self.assertIn('caption-0-a',text);self.assertIn('data-track-index="4"',text)
 def test_missing_inputs_no_output(self):
  # no files are created if required inputs are missing
  h.write(self.r/'p.json',{'width':1344,'height':768,'fps':24,'font':'missing','gsap':'missing','narration':'missing','clips':[]})
  with self.assertRaises(ValueError):h.create(self.r/'p.json',self.r/'out')
  self.assertFalse((self.r/'out').exists())
 def test_caption_overlap_rejected(self):
  for n in ['font','gsap','voice','clip']:(self.r/n).write_bytes(b'fixture')
  p={'width':1344,'height':768,'fps':24,'font':'font','gsap':'gsap','narration':'voice','clips':[{'id':'a','kind':'source','path':'clip','duration_frames':120}],'captions':[{'text':'a','start':0,'end':60},{'text':'b','start':50,'end':100}]};h.write(self.r/'p.json',p)
  with self.assertRaises(ValueError):h.create(self.r/'p.json',self.r/'out')
  self.assertFalse((self.r/'out').exists())
 def test_native_doctor_does_not_fall_back_to_legacy(self):
  import doctor
  with patch.object(doctor.shutil,'which',return_value=None),patch.object(doctor.subprocess,'run',side_effect=FileNotFoundError):
   result=doctor.check({},'workbench')
  names=[x['name'] for x in result['checks']];self.assertIn('HyperFrames CLI',names);self.assertNotIn('Playwright + browser launch',names);self.assertEqual(result['status'],'blocked')
class StaticTests(unittest.TestCase):
 def plan(self):return {'width':1344,'height':768,'fps':24,'scenes':[{'id':'one','relation':'comparison','title':'标题','source_label':'来源','evidence_ids':['E1'],'transition':'cut','duration_frames':120,'nodes':[{'title':'左'},{'title':'右'}]}]}
 def test_default_static_no_highlight(self):
  text=gr.build(self.plan());self.assertNotIn('tl.from(',text);self.assertNotIn('tl.to(',text)
 def test_composition_id(self):
  p=self.plan();p['composition_id']='graphic_one';text=gr.build(p);self.assertIn('data-composition-id="graphic_one"',text);self.assertIn('window.__timelines["graphic_one"]',text)
 def test_media_caption_specificity(self):
  css=(S/'assets/hyperframes/style.css').read_text();self.assertIn('#root>.caption{',css);self.assertIn('#root>.caption.on-graphic{',css)
 def test_optional_highlight(self):
  p=self.plan();p['scenes'][0]['nodes'][1]['emphasis']=[20,70];text=gr.build(p);self.assertEqual(text.count('tl.to('),2);self.assertNotIn('tl.from(',text)
 def test_explicit_motion(self):
  p=self.plan();p['scenes'][0]['motion']='rise';self.assertIn('tl.fromTo(',gr.build(p));self.assertIn('immediateRender:false',gr.build(p))
 def test_invalid_highlight(self):
  p=self.plan();p['scenes'][0]['nodes'][0]['emphasis']=[20,10]
  with self.assertRaises(ValueError):gr.build(p)
if __name__=='__main__':unittest.main()
