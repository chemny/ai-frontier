"""Optional real-GSAP scheduling regression; browser composition tests remain separate.
Set AF_TEST_GSAP_PATH to an already installed local UMD GSAP file. Never downloads.
"""
import unittest,os,shutil,tempfile,json,subprocess,importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('schedule_renderer',ROOT/'assets/graphics-workbench/render.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
@unittest.skipUnless(os.environ.get('AF_TEST_GSAP_PATH') and shutil.which('node'),'Local Node/GSAP scheduling test not configured')
class Scheduling(unittest.TestCase):
 def test_real_timeline_forward_reverse_and_until(self):
  js=r'''
const fs=require('fs'),vm=require('vm'),gsap=require(process.argv[2]).gsap;
const html=fs.readFileSync(process.argv[3],'utf8'),objects={};
for(const match of html.matchAll(/id="(one-(?:n|edge)\d+)"([^>]*)/g))objects[match[1]]={opacity:match[2].includes('opacity:0')?0:1,y:0};
let timeline;
const fakeGsap={timeline:()=>{timeline=gsap.timeline({paused:true});const adapter={};for(const method of ['set','fromTo','to'])adapter[method]=(selector,...rest)=>{timeline[method](objects[selector.slice(1)],...rest);return adapter};return adapter}};
vm.runInNewContext(html.match(/<script>([\s\S]*)<\/script>/)[1],{gsap:fakeGsap,window:{}});
const rows=[];
for(const frame of [0,47,48,56,119,120,128,199,200,239,47,128,0]){timeline.seek(frame/24,false);rows.push({frame,opacity:Object.fromEntries(Object.entries(objects).map(([k,v])=>[k,v.opacity]))})}
process.stdout.write(JSON.stringify(rows));gsap.ticker.sleep();
'''
  for motion in ['none','fade','rise']:
   with self.subTest(motion=motion),tempfile.TemporaryDirectory() as tmp:
    p={'width':1344,'height':768,'fps':24,'scenes':[{'id':'one','relation':'process','title':'任务','source_label':'来源','evidence_ids':['E1'],'transition':'cut','duration_frames':240,'motion':motion,'nodes':[{'title':'步骤','at':a,'until':u} for a,u in [(0,240),(48,200),(120,240)]]}]}
    root=Path(tmp);(root/'index.html').write_text(m.build(p));(root/'test.cjs').write_text(js)
    rows=json.loads(subprocess.check_output(['node',str(root/'test.cjs'),os.environ['AF_TEST_GSAP_PATH'],str(root/'index.html')],text=True));by={r['frame']:r['opacity'] for r in rows}
    self.assertEqual(by[47]['one-n0'],1);self.assertEqual(by[47]['one-n1'],0);self.assertEqual(by[47]['one-edge0'],0)
    self.assertEqual(by[56]['one-n1'],1);self.assertEqual(by[56]['one-edge0'],1);self.assertEqual(by[119]['one-n2'],0)
    self.assertTrue(all(by[128][k]==1 for k in ['one-n0','one-n1','one-n2','one-edge0','one-edge1']))
    self.assertEqual(by[200]['one-n1'],0);self.assertEqual(by[200]['one-edge0'],0);self.assertEqual(by[200]['one-edge1'],0)
    self.assertEqual(rows[1]['opacity'],rows[-3]['opacity']);self.assertEqual(rows[0]['opacity'],rows[-1]['opacity'])
if __name__=='__main__':unittest.main()
