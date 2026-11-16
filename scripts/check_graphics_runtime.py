"""Plan/capture/check native composition frames; never render video or edit project sources.

A passed pixel comparison is not an editorial, motion-semantic or listening approval.
"""
import argparse,json,math,re,subprocess,sys
from pathlib import Path
from hyperframes_workbench import Tags,local,root_info,snapshot,digest,probe

def write_new(path,value):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 with path.open('x') as f:json.dump(value,f,ensure_ascii=False,indent=2)

def make_plan(root):
 root=Path(root).resolve();info=root_info(root);fps=info['fps'];frames=round(info['duration']*fps)
 points={0:{'start'},frames-1:{'end'}};states=[];warnings=[]
 def add(frame,reason):
  if 0<=frame<frames:points.setdefault(frame,set()).add(reason)
 def visit(path,offset=0,stack=()):
  if path in stack:raise ValueError('Cyclic composition reference')
  text=path.read_text();tags=Tags(text).tags
  metadata=False
  for tag,a in tags:
   ident=a.get('id','unnamed')
   if 'data-af-visible-from' in a:
    metadata=True;start=offset+int(a['data-af-visible-from']);end=offset+int(a['data-af-visible-until'])
    if not 0<=start<end<=frames:raise ValueError('Visibility interval outside master: '+ident)
    # Recognize only the explicit numeric GSAP calls emitted by our generator.
    # Studio may edit their times without updating the metadata. Never silently sample stale hints.
    for call in re.finditer(r"tl\.(set|fromTo|to)\((.*?)\);",text,re.S):
     body=call.group(2)
     if not re.match(r"['\"]#"+re.escape(ident)+r"['\"]\s*,",body):continue
     position=re.search(r",\s*([0-9.eE+-]+)\s*$",body)
     if re.search(r"opacity\s*:\s*1(?:\D|$)",body) and position:
      actual=offset+round(float(position.group(1))*fps)
      if actual!=start:raise ValueError('Visibility metadata differs from saved animation: '+ident+'; review timing and refresh metadata before sampling')
    states.append({'id':ident,'file':str(path.relative_to(root)),'start':start,'end':end})
    for frame in [start-1,start,start+1,start+8,end-1,end]:add(frame,'visibility:'+ident)
   if 'data-start' in a and 'data-duration' in a and a.get('data-track-index')=='0':
    start=offset+round(float(a['data-start'])*fps);end=start+round(float(a['data-duration'])*fps)
    for frame in [start-1,start,start+(end-start)//2,end-1,end]:add(frame,'clip:'+ident)
   if a.get('data-composition-src'):
    child=local(root,path.parent,a['data-composition-src']);visit(child,offset+round(float(a.get('data-start',0))*fps),stack+(path,))
  if re.search(r'\.from(?:To)?\(|\.set\(|\.to\(',text) and not metadata:
   warnings.append({'file':str(path.relative_to(root)),'message':'Animation without generated visibility metadata; add explicit reviewed key frames; arbitrary JS is not inferred'})
 visit(root/'index.html')
 return {'schema_version':1,'project':str(root),'source_hashes':snapshot(root),'fps':fps,'frames':frames,'width':info['width'],'height':info['height'],'points':[{'frame':f,'reasons':sorted(points[f])} for f in sorted(points)],'visibility':states,'warnings':warnings,'scope':'Sampling plan only; does not certify semantic timing or audible synchronization'}

def check_binding(root,plan):
 if snapshot(root)!=plan['source_hashes']:raise ValueError('Project changed since sampling plan; create a new plan')

def capture(root,plan,cli,out,selected=None):
 root=Path(root).resolve();out=Path(out).resolve();check_binding(root,plan)
 if out.exists():raise ValueError('Capture directory exists; never replace previous evidence')
 if out==root or root.is_relative_to(out):raise ValueError('Capture must not contain project sources')
 selected=sorted(set(selected)) if selected is not None else [x['frame'] for x in plan['points']]
 if not selected or any(type(f)!=int or not 0<=f<plan['frames'] for f in selected):raise ValueError('Invalid capture frames')
 out.mkdir(parents=True);rows=[]
 # Native CLI snapshots are still images only. Batch to avoid command-line size limits.
 for batch_start in range(0,len(selected),40):
  batch=selected[batch_start:batch_start+40];folder=out/f'batch-{batch_start//40:03d}'
  cmd=[str(cli),'snapshot',str(root),'--at',','.join(str(f/plan['fps']) for f in batch),'--no-end','--output',str(folder),'--json']
  with (out/f'batch-{batch_start//40:03d}.log').open('w') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
  images=sorted(folder.glob('frame-*-at-*.png'))
  if len(images)!=len(batch):raise ValueError('Snapshot output count mismatch')
  for frame,image in zip(batch,images):
   # CLI rounds filename times; ensure this really is the requested frame.
   t=float(image.stem.split('-at-')[1][:-1])
   if abs(t-frame/plan['fps'])>.0011:raise ValueError('Snapshot time mismatch')
   rows.append({'frame':frame,'path':str(image),'sha256':digest(image)})
 check_binding(root,plan)
 report={'status':'captured_requires_visual_review','source_hashes':plan['source_hashes'],'fps':plan['fps'],'frames':plan['frames'],'width':plan['width'],'height':plan['height'],'samples':rows,'scope':'Native master composition snapshots; not an export or perceptual pass'}
 write_new(out/'capture.json',report);return report

def compare(root,capture_file,video,binding_file,out):
 import numpy as np
 from PIL import Image
 root=Path(root).resolve();c=json.loads(Path(capture_file).read_text());binding=json.loads(Path(binding_file).read_text());video=Path(video);out=Path(out)
 check_binding(root,c)
 if binding.get('source_hashes')!=c['source_hashes'] or binding.get('video_sha256')!=digest(video):raise ValueError('Video does not match captured source version')
 if not c.get('samples'):raise ValueError('No captured frames')
 if out.exists():raise ValueError('Report directory exists')
 pr=probe(video);v=next(s for s in pr['streams'] if s['codec_type']=='video')
 rate=v['r_frame_rate'].split('/');fps=float(rate[0])/float(rate[1])
 if (v['width'],v['height'],int(v['nb_frames']))!=(c['width'],c['height'],c['frames']) or abs(fps-c['fps'])>1e-6:raise ValueError('Video dimensions/fps/frame count mismatch')
 out.mkdir(parents=True);results=[]
 for sample in c['samples']:
  path=Path(sample['path'])
  if digest(path)!=sample['sha256']:raise ValueError('Capture image changed')
  dest=out/f"frame-{sample['frame']}.png"
  subprocess.run(['ffmpeg','-v','error','-nostdin','-i',str(video),'-vf',f"select=eq(n\\,{sample['frame']})",'-fps_mode','vfr','-frames:v','1',str(dest)],check=True)
  a=np.asarray(Image.open(path).convert('RGB'),dtype=float);b=np.asarray(Image.open(dest).convert('RGB'),dtype=float)
  if a.shape!=b.shape:raise ValueError('Image dimensions mismatch')
  diff=abs(a-b)/255;mae=float(diff.mean())
  # Tile-level error helps catch a small missing word hidden by a mostly static background.
  tile=max(float(diff[y:y+64,x:x+64].mean()) for y in range(0,len(diff),64) for x in range(0,diff.shape[1],64))
  results.append({'frame':sample['frame'],'mae':mae,'max_tile_mae':tile,'pass':mae<.035 and tile<.15})
 check_binding(root,c)
 report={'status':'pixel_comparison_pass' if all(x['pass'] for x in results) else 'pixel_comparison_failed','samples':results,'video_sha256':digest(video),'scope':'Existing bound export only; semantic/readability/listening review remains separate'}
 write_new(out/'comparison.json',report);return report

def audio_identity(root,reference,expected_sha):
 root=Path(root).resolve();ref=Path(reference)
 if not re.fullmatch(r'[a-f0-9]{64}',expected_sha) or digest(ref)!=expected_sha:raise ValueError('Approved audio reference hash mismatch')
 from hyperframes_workbench import dependencies
 tracks=[]
 for p in dependencies(root):
  if p.suffix=='.html':
   for tag,a in Tags(p.read_text()).tags:
    if tag=='video' and 'muted' not in a:raise ValueError('Source or avatar video is not muted')
    if tag=='audio':tracks.append(local(root,p.parent,a['src']))
 if len(tracks)!=1:raise ValueError('Expected one narration')
 if digest(tracks[0])!=expected_sha:raise ValueError('Narration differs from approved audio')
 return {'status':'approved_audio_exact_match','sha256':expected_sha,'scope':'Byte identity of input only; export waveform/listening require separate checks'}

def main():
 p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='action',required=True)
 a=s.add_parser('plan');a.add_argument('project',type=Path);a.add_argument('--out',type=Path,required=True)
 a=s.add_parser('capture');a.add_argument('project',type=Path);a.add_argument('--plan',type=Path,required=True);a.add_argument('--cli',required=True);a.add_argument('--out',type=Path,required=True);a.add_argument('--frames',help='Optional comma-separated integer frame subset; does not imply full coverage')
 a=s.add_parser('compare');a.add_argument('project',type=Path);a.add_argument('--capture',type=Path,required=True);a.add_argument('--video',type=Path,required=True);a.add_argument('--binding',type=Path,required=True);a.add_argument('--out',type=Path,required=True)
 a=s.add_parser('audio');a.add_argument('project',type=Path);a.add_argument('--reference',type=Path,required=True);a.add_argument('--sha256',required=True);a.add_argument('--out',type=Path,required=True)
 a=p.parse_args()
 if a.action=='plan':r=make_plan(a.project);write_new(a.out,r);print(json.dumps({'points':len(r['points']),'visibility_states':len(r['visibility']),'warnings':r['warnings']},ensure_ascii=False))
 elif a.action=='capture':r=capture(a.project,json.loads(a.plan.read_text()),a.cli,a.out,[int(x) for x in a.frames.split(',')] if a.frames else None);print(json.dumps({'status':r['status'],'samples':len(r['samples'])}))
 elif a.action=='audio':r=audio_identity(a.project,a.reference,a.sha256);write_new(a.out,r);print(json.dumps(r))
 else:r=compare(a.project,a.capture,a.video,a.binding,a.out);print(json.dumps({'status':r['status'],'samples':len(r['samples'])}));return 0 if r['status']=='pixel_comparison_pass' else 1
 return 0
if __name__=='__main__':
 try:raise SystemExit(main())
 except (ValueError,OSError,subprocess.CalledProcessError) as e:print(str(e),file=sys.stderr);raise SystemExit(1)
