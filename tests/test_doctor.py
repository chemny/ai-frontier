import importlib.util,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('frontier_doctor',Path(__file__).resolve().parents[1]/'scripts/doctor.py')
d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
class DoctorTests(unittest.TestCase):
    def test_content_without_media_dependencies(self):
        with patch.object(d.shutil,'which',return_value=None):self.assertEqual(d.check({},'content')['status'],'ready')
    def test_voice_missing_config(self):
        r=d.check({},'voice');self.assertEqual(r['status'],'blocked');self.assertTrue(any(x['name']=='referenceAudio' and x['status']=='missing' for x in r['checks']))
    def test_offline_never_connects(self):
        with patch.object(d.urllib.request,'build_opener',side_effect=AssertionError('network forbidden')):
            r=d.check({},'avatar');self.assertEqual(r['status'],'blocked')
    def test_invalid_url(self):
        r=d.check({'comfyUrl':'file:///tmp/a'},'avatar',True);self.assertTrue(any(x['name']=='comfyUrl' and x['status']=='missing' for x in r['checks']))
    def test_missing_node_and_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'g.json';p.write_text(json.dumps({'1':{'class_type':'UNETLoader','inputs':{'unet_name':'missing'}},'2':{'class_type':'Unknown','inputs':{}}}))
            from unittest.mock import MagicMock
            opener=MagicMock()
            import io
            opener.open.side_effect=[io.StringIO('{}'),io.StringIO(json.dumps({'UNETLoader':{'input':{'required':{'unet_name':[['available']]}}}}))]
            with patch.object(d.urllib.request,'build_opener',return_value=opener):
                r=d.check({'avatarGraph':str(p),'referenceImage':str(p),'comfyUrl':'http://localhost:8188'},'avatar',True)
            self.assertEqual(r['status'],'blocked')
            self.assertTrue(any(x['name']=='node Unknown' and x['status']=='missing' for x in r['checks']))
            self.assertTrue(any(x['name']=='model 1/unet_name' and x['status']=='missing' for x in r['checks']))
    def test_service_failure_redacts_secrets(self):
        with patch.object(d.urllib.request,'build_opener',side_effect=RuntimeError('secret-value')):
            r=d.check({'comfyUrl':'http://localhost'},'avatar',True)
        self.assertNotIn('secret-value',json.dumps(r));self.assertEqual(r['status'],'blocked')
if __name__=='__main__':unittest.main()
