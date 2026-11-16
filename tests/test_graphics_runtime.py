import unittest,tempfile,sys,json,importlib.util,copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import check_graphics_runtime as q
spec=importlib.util.spec_from_file_location('new_render',ROOT/'assets/graphics-workbench/render.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
from test_graphics_workbench import plan
class Generation(unittest.TestCase):
 def test_explicit_visibility_and_no_first_hide(self):
  p=plan('process');p['scenes'][0]['nodes'][1]['at']=48;p['scenes'][0]['nodes'][2]['at']=120
  h=m.build(p)
  self.assertNotIn("tl.from(",h);self.assertNotIn("tl.set('#one-n0',{opacity:0},0)",h)
  self.assertIn("tl.set('#one-n1',{opacity:1},2.0)",h)
  self.assertIn("tl.set('#one-edge0',{opacity:1},2.0)",h)
  self.assertIn("tl.set('#one-edge1',{opacity:1},5.0)",h)
 def test_connector_waits_for_both_endpoints(self):
  p=plan('process');p['scenes'][0]['nodes'][0].pop('emphasis');p['scenes'][0]['nodes'][0]['at']=96;p['scenes'][0]['nodes'][1]['at']=48
  h=m.build(p);self.assertIn("tl.set('#one-edge0',{opacity:1},4.0)",h)
 def test_hidden_at_until_and_connector_end(self):
  p=plan('process');p['scenes'][0]['nodes'][0].pop('emphasis');p['scenes'][0]['nodes'][0]['until']=100
  h=m.build(p);self.assertIn("tl.set('#one-n0',{opacity:0},4.166666666666667)",h);self.assertIn("tl.set('#one-edge0',{opacity:0},4.166666666666667)",h)
 def test_nonoverlapping_edge_rejected(self):
  p=plan('process');p['scenes'][0]['nodes'][0].pop('emphasis');p['scenes'][0]['nodes'][0]['until']=48;p['scenes'][0]['nodes'][1]['at']=70
  with self.assertRaises(ValueError):m.build(p)
 def test_semantics_default_and_explicit(self):
  p=plan('case');h=m.build(p);self.assertNotIn('现象',h);self.assertNotIn('问题</span>',h)
  p['scenes'][0]['nodes'][0]['role_label']='做法';self.assertIn('做法</span>',m.build(p))
  p=plan('comparison');self.assertIn('>对照</div>',m.build(p));self.assertNotIn('>或</div>',m.build(p))
  p['scenes'][0]['connector_text']='或'
  with self.assertRaises(ValueError):m.build(p)
  p['scenes'][0]['comparison_mode']='exclusive';self.assertIn('>或</div>',m.build(p))
 def test_omit_and_escape_labels(self):
  p=plan('comparison');p['scenes'][0]['connector_text']='';p['scenes'][0]['nodes'][0]['role_label']='<x>'
  h=m.build(p);self.assertIn('&lt;x&gt;',h);self.assertNotIn('>对照</div>',h)
 def test_delayed_fade_no_immediate_from(self):
  p=plan();p['scenes'][0]['motion']='fade';h=m.build(p);self.assertIn('immediateRender:false',h);self.assertNotIn('duration:0}',h)
class Acceptance(unittest.TestCase):
 def make_project(self,r):
  (r/'index.html').write_text('<div data-composition-id="main" data-fps="24" data-width="1344" data-height="768" data-duration="20"><div id="child" data-track-index="0" data-start="10" data-duration="10" data-composition-src="child.html"></div></div>')
  (r/'child.html').write_text('<div id="node" data-af-visible-from="48" data-af-visible-until="200"></div>')
 def test_nested_points_and_boundaries(self):
  with tempfile.TemporaryDirectory() as tmp:
   r=Path(tmp);self.make_project(r);p=q.make_plan(r);fs={x['frame'] for x in p['points']}
   self.assertTrue({0,479,239,240,287,288,289,296,439,440}.issubset(fs));self.assertEqual(p['visibility'][0]['start'],288)
 def test_studio_timing_change_cannot_use_stale_metadata(self):
  with tempfile.TemporaryDirectory() as tmp:
   r=Path(tmp);self.make_project(r)
   with (r/'child.html').open('a') as f:f.write("<script>tl.set('#node',{opacity:1},2.25);</script>")
   with self.assertRaisesRegex(ValueError,'metadata differs'):q.make_plan(r)
 def test_source_mutation_invalidates_capture(self):
  with tempfile.TemporaryDirectory() as tmp:
   r=Path(tmp);self.make_project(r);p=q.make_plan(r);(r/'child.html').write_text('changed')
   with self.assertRaisesRegex(ValueError,'changed'):q.check_binding(r,p)
 def test_out_of_range_rejected(self):
  with tempfile.TemporaryDirectory() as tmp:
   r=Path(tmp);self.make_project(r);(r/'child.html').write_text('<i data-af-visible-from="48" data-af-visible-until="999"></i>')
   with self.assertRaises(ValueError):q.make_plan(r)
 def test_audio_exact_and_unmuted_rejected(self):
  with tempfile.TemporaryDirectory() as tmp:
   r=Path(tmp);(r/'a.wav').write_bytes(b'approved');(r/'v.mp4').write_bytes(b'video')
   (r/'index.html').write_text('<audio src="a.wav"></audio><video src="v.mp4" muted></video>')
   h=q.digest(r/'a.wav');self.assertEqual(q.audio_identity(r,r/'a.wav',h)['status'],'approved_audio_exact_match')
   (r/'index.html').write_text('<audio src="a.wav"></audio><video src="v.mp4"></video>')
   with self.assertRaises(ValueError):q.audio_identity(r,r/'a.wav',h)
 def test_evidence_refuses_overwrite(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'report.json';q.write_new(p,{'old':True})
   with self.assertRaises(FileExistsError):q.write_new(p,{})
if __name__=='__main__':unittest.main()
