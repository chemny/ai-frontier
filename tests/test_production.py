import importlib.util,json,subprocess,tempfile,unittest,copy,wave
from pathlib import Path
SKILL=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('workbench',SKILL/'scripts/workbench.py');wb=importlib.util.module_from_spec(spec);spec.loader.exec_module(wb)
class ProductionChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name);src=cls.root/'source.mp4';audio=cls.root/'voice.wav'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=15:duration=2','-c:v','libx264','-pix_fmt','yuv420p',str(src)],check=True)
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=440:duration=2:sample_rate=48000','-c:a','pcm_s16le',str(audio)],check=True)
        p={'schemaVersion':2,'title':'新视频测试','width':640,'height':360,'fps':30,'assets':{'s':{'path':str(src)}},'clips':[{'id':'s','name':'素材','kind':'source','asset':'s','duration':45,'inFrame':0},{'id':'g','name':'解释','kind':'graphic','asset':None,'duration':15,'inFrame':0}],'narration':{'path':str(audio),'voice':'test','volume':1},'captions':[{'id':'c','text':'这是新的内容','start':0,'end':30}],'graphics':[]}
        cls.plan=cls.root/'plan.json';cls.plan.write_text(json.dumps(p));cls.out=cls.root/'edit'
        import argparse
        wb.create(argparse.Namespace(plan=cls.plan,out=cls.out,runtime=None,allow_location=True));cls.base=json.loads((cls.out/'project.json').read_text())
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def setUp(self):self.p=copy.deepcopy(self.base)
    def run_check(self):
        (self.out/'project.json').write_text(json.dumps(self.p));return wb.check(self.out)
    def test_other_frame_rate_and_size(self):
        r=self.run_check();self.assertEqual((r['fps'],r['frames'],r['seconds'],r['size']),(30,60,2,[640,360]))
    def test_clip_actual_duration_bounds(self):
        self.p['clips'][0]['inFrame']=20
        with self.assertRaises(ValueError):self.run_check()
    def test_audio_duration_not_claimed_duration(self):
        self.p['clips'][0]['duration']=15
        with self.assertRaises(ValueError):self.run_check()
    def test_subtitle_overlap(self):
        self.p['captions'].append({'id':'c2','text':'重叠','start':20,'end':35})
        with self.assertRaises(ValueError):self.run_check()
    def test_missing_media(self):
        self.p['assets']['s']['path']='media/absent.mp4'
        with self.assertRaises(ValueError):self.run_check()
    def test_volume_above_preview_limit(self):
        self.p['narration']['volume']=1.5
        with self.assertRaises(ValueError):self.run_check()
    def test_caption_style_is_warning_until_strict(self):
        self.p['captions'][0]['text']='有标点，需复核。';r=self.run_check();self.assertTrue(r['warnings'])
        with self.assertRaises(ValueError):wb.check(self.out,strict=True)
    def test_avatar_must_be_native_size(self):
        self.p['clips'][0]['kind']='avatar'
        with self.assertRaises(ValueError):self.run_check()
    def test_original_audio_quote_is_not_silently_muted(self):
        self.p['clips'][0]['audio_mode']='original'
        with self.assertRaises(ValueError):self.run_check()
    def test_create_refuses_existing_directory(self):
        import argparse
        with self.assertRaises(ValueError):wb.create(argparse.Namespace(plan=self.plan,out=self.out,runtime=None))

class AudioChecks(unittest.TestCase):
    def test_known_impulse_does_not_get_noise_free_pass(self):
        import numpy as np
        spec=importlib.util.spec_from_file_location('audio_checks',SKILL/'scripts/check_audio.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'impulse.wav';data=np.zeros(48000,dtype='<i2');data[12000]=30000
            with wave.open(str(path),'wb') as f:f.setparams((1,2,48000,0,'NONE','not compressed'));f.writeframes(data.tobytes())
            result=m.inspect(path);self.assertEqual(result['hard_clipped_samples'],0);self.assertTrue(any(abs(e['peak_seconds']-.25)<.001 for e in result['transient_candidates']));self.assertEqual(result['status'],'signal_checked_listening_required')
if __name__=='__main__':unittest.main()
