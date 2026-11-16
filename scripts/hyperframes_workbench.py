"""Native HyperFrames project adapter. No installation, TTS, avatar generation or implicit export."""
import argparse, hashlib, html, json, math, os, re, shutil, subprocess, sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

def read(p): return json.loads(Path(p).read_text())
def write(p,obj):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def native(p):
 p=Path(p)
 return (p/'index.html').is_file() and 'data-composition-id=' in (p/'index.html').read_text()
class Tags(HTMLParser):
 def __init__(self,text):
  super().__init__();self.tags=[];self.feed(text)
 def handle_starttag(self,tag,attrs):self.tags.append((tag,dict(attrs)))
def local(root,parent,value):
 value=value.split('#')[0].split('?')[0]
 if not value:return None
 if re.match(r'^(https?:|//|data:|file:)',value):raise ValueError('External resource not portable: '+value[:100])
 target=(parent/value).resolve()
 if not target.is_relative_to(root.resolve()):raise ValueError('Resource outside project: '+value)
 if not target.is_file():raise ValueError('Missing resource: '+str(target))
 return target

def dependencies(root):
 root=Path(root).resolve();pending=[root/'index.html'];seen=set()
 while pending:
  p=pending.pop()
  if p in seen:continue
  if not p.is_file():raise ValueError('Missing file: '+str(p))
  seen.add(p);refs=[]
  if p.suffix=='.html':
   text=p.read_text()
   for tag,a in Tags(text).tags:
    for key in ['src','data-composition-src','poster']:
     if a.get(key):refs.append(a[key])
    if tag=='link' and a.get('href'):refs.append(a['href'])
   refs+=re.findall(r'url\([\s\'"]*([^\)\'"\s]+)',text)
  elif p.suffix=='.css':refs+=re.findall(r'url\([\s\'"]*([^\)\'"\s]+)',p.read_text())
  for value in refs:
   q=local(root,p.parent,value)
   if q:pending.append(q)
 return sorted(seen)

def snapshot(root):
 root=Path(root).resolve()
 return {str(p.relative_to(root)):digest(p) for p in dependencies(root)}

def probe(p):return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(p)]))
def root_info(root):
 tags=Tags((Path(root)/'index.html').read_text()).tags
 a=next(a for _,a in tags if 'data-composition-id' in a)
 return {'width':int(a['data-width']),'height':int(a['data-height']),'fps':int(a['data-fps']),'duration':float(a['data-duration'])}

def inspect(root,media=False):
 root=Path(root).resolve();files=dependencies(root);info=root_info(root);total=info['duration'];errors=[];audio=[]
 for p in files:
  if p.suffix!='.html':continue
  tags=Tags(p.read_text()).tags
  parent=next((a for _,a in tags if 'data-composition-id' in a and 'data-width' in a),None)
  limit=float(parent['data-duration']) if parent else total
  for tag,a in tags:
   if 'data-start' in a and 'data-duration' in a:
    start=float(a['data-start']);duration=float(a['data-duration'])
    if not all(map(math.isfinite,[start,duration])) or start<0 or duration<=0 or start+duration>limit+.05:errors.append(p.name+': invalid clip range '+str(a.get('id')))
   if tag=='video' and 'muted' not in a:errors.append(p.name+': video must be muted')
   if tag=='audio':audio.append((p,a))
   if media and tag in ('video','audio') and a.get('src'):
    src=local(root,p.parent,a['src']);pr=probe(src);length=float(pr['format']['duration']);end=float(a.get('data-media-start',0))+float(a.get('data-duration',0))
    if end>length+.06:errors.append(p.name+': media range exceeds duration')
 if len(audio)!=1:errors.append('Expected exactly one narration element')
 if errors:raise ValueError('; '.join(errors))
 return {'status':'pass','engine':'hyperframes','scope':'dependency/timing/media metadata; not perceptual review',**info,'files':len(files),'narration_elements':len(audio)}

def clone(source,out):
 source=Path(source).resolve();out=Path(out).resolve()
 if out.exists():raise ValueError('Destination exists; never overwrite')
 files=dependencies(source);inspect(source);out.mkdir(parents=True)
 for p in files:
  dest=out/p.relative_to(source);dest.parent.mkdir(parents=True,exist_ok=True)
  # Reflink when available, regular independent copy otherwise; never mutable hardlinks.
  shutil.copy2(p,dest)
 for name in ['hyperframes.json','FONT-LICENSE.txt','DESIGN.md']:
  if (source/name).is_file():shutil.copy2(source/name,out/name)
 write(out/'engine.json',{'engine':'hyperframes','source_kind':'native-clone'})
 assert snapshot(source)==snapshot(out)
 return inspect(out)

def create(plan,out):
 """Full mixed timeline. Authored graphic HTML is mounted without rewriting its content/motion."""
 plan=Path(plan).resolve();p=read(plan);out=Path(out).resolve()
 if out.exists():raise ValueError('Destination exists; never overwrite')
 if p.get('engine','hyperframes')!='hyperframes':raise ValueError('Wrong engine')
 if (p['width'],p['height'],p['fps'])!=(1344,768,24):raise ValueError('Expected 1344x768 at 24 fps')
 fps=p['fps'];clips=p['clips'];ids=set();parts=[];cursor=0;resources={}
 def resource(name):
  path=(plan.parent/name).resolve()
  if not path.is_file():raise ValueError('Missing input: '+str(path))
  return path
 for key in ['font','gsap','narration']:resources[key]=resource(p[key])
 for c in clips:
  if not re.fullmatch(r'[A-Za-z][\w-]*',c['id']) or c['id'] in ids:raise ValueError('Invalid/duplicate clip ID')
  ids.add(c['id']);d=c['duration_frames']
  if type(d)!=int or d<=0:raise ValueError('Invalid duration')
  if c['kind'] not in ['avatar','source','graphic']:raise ValueError('Invalid clip kind')
  c['_source']=resource(c['path']);c['_start']=cursor;cursor+=d
  if c['kind']!='graphic' and (type(c.get('in_frame',0))!=int or c.get('in_frame',0)<0):raise ValueError('Invalid source in-frame')
 end=0
 for c in p.get('captions',[]):
  if any(type(c[k])!=int for k in ['start','end']) or not end<=c['start']<c['end']<=cursor:raise ValueError('Invalid/overlapping captions')
  end=c['end']
 # Graphic inputs are standalone native HTML with local dependencies; bundle each to its own namespace.
 for c in clips:
  if c['kind']=='graphic':
   text=c['_source'].read_text();a=next(a for _,a in Tags(text).tags if 'data-composition-id' in a and 'data-width' in a)
   if abs(float(a['data-duration'])-c['duration_frames']/fps)>.05:raise ValueError('Graphic duration does not match timeline')
   c['_composition_id']=a['data-composition-id']
   if c['_composition_id']=='main':raise ValueError('Graphic composition_id must differ from root main')
   if sum(x.get('_composition_id')==c['_composition_id'] for x in clips)>1:raise ValueError('Graphic composition IDs must be unique')
   # A directory containing index.html is the portable scene bundle contract.
   if c['_source'].name!='index.html':raise ValueError('Graphic path must reference a standalone bundle index.html')
   dependencies(c['_source'].parent)
 out.mkdir(parents=True);(out/'assets').mkdir()
 for key,name in [('font','SourceHanSansCN-VF.woff2'),('gsap','gsap.min.js'),('narration','narration'+resources['narration'].suffix)]:shutil.copy2(resources[key],out/'assets'/name)
 esc=lambda x:html.escape(str(x),quote=True)
 for c in clips:
  attrs=f'id="{c["id"]}" class="clip {"subscene" if c["kind"]=="graphic" else "footage"}" data-start="{c["_start"]/fps}" data-duration="{c["duration_frames"]/fps}" data-track-index="0"'
  if c['kind']=='graphic':
   bundle=out/'compositions'/c['id'];bundle.mkdir(parents=True)
   for src in dependencies(c['_source'].parent):
    dst=bundle/src.relative_to(c['_source'].parent);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
   parts.append(f'<div {attrs} data-composition-id="{esc(c["_composition_id"])}" data-composition-src="compositions/{c["id"]}/index.html"></div>')
  else:
   name=c['id']+c['_source'].suffix;shutil.copy2(c['_source'],out/'assets'/name)
   parts.append(f'<video {attrs} style="object-fit:{"contain" if c.get("fit")=="contain" else "cover"}" src="assets/{esc(name)}" data-media-start="{c.get("in_frame",0)/fps}" muted playsinline></video>')
   if c.get('label'):parts.append(f'<div class="clip label" data-start="{c["_start"]/fps}" data-duration="{c["duration_frames"]/fps}" data-track-index="2">{esc(c["label"])}</div>')
 for i,c in enumerate(p.get('captions',[])):
  # Split at cuts so dark graphic subtitles never leak onto footage and vice versa.
  for clip in clips:
   a=max(c['start'],clip['_start']);b=min(c['end'],clip['_start']+clip['duration_frames'])
   if a<b:parts.append(f'<div id="caption-{i}-{clip["id"]}" class="clip caption {"on-graphic" if clip["kind"]=="graphic" else "on-footage"}" data-start="{a/fps}" data-duration="{(b-a)/fps}" data-track-index="3">{esc(c["text"])}</div>')
 parts.append(f'<audio id="narration" class="clip" src="assets/narration{esc(resources["narration"].suffix)}" data-start="0" data-duration="{cursor/fps}" data-track-index="4"></audio>')
 css=(Path(__file__).resolve().parents[1]/'assets/hyperframes/style.css').read_text()
 (out/'assets/style.css').write_text(css)
 (out/'index.html').write_text(f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><link rel="stylesheet" href="assets/style.css"><script src="assets/gsap.min.js"></script></head><body><div id="root" data-composition-id="main" data-fps="24" data-width="1344" data-height="768" data-start="0" data-duration="{cursor/fps}">'+''.join(parts)+'</div><script>window.__timelines={main:gsap.timeline({paused:true})};</script></body></html>')
 write(out/'engine.json',{'engine':'hyperframes','source_kind':'mixed-plan','plan_sha256':digest(plan)})
 shutil.copy2(plan,out/'initial-plan.json')
 return inspect(out,media=True)

def command(cli,action,root,*args):
 executable=shutil.which(cli) if not Path(cli).is_file() else cli
 if not executable:raise ValueError('Missing HyperFrames CLI; configure --cli, no automatic installation')
 return subprocess.run([str(executable),action,str(Path(root).resolve()),*map(str,args)],check=True)

def deliver(root,video,binding,name='AI最前沿',output=None):
 """Explicit registration only; requires a pre-export source manifest, never invent a historical baseline."""
 root=Path(root).resolve();video=Path(video).resolve();binding=read(binding)
 if binding.get('source_hashes')!=snapshot(root):raise ValueError('Export source changed or missing pre-export binding')
 if binding.get('video_sha256')!=digest(video):raise ValueError('Video hash does not match export receipt')
 info=root_info(root);pr=probe(video);v=[s for s in pr['streams'] if s['codec_type']=='video'];a=[s for s in pr['streams'] if s['codec_type']=='audio']
 if len(v)!=1 or len(a)!=1:raise ValueError('Expected one video and one narration stream')
 v=v[0]
 if (v['width'],v['height'])!=(info['width'],info['height']) or abs(eval_rate(v['r_frame_rate'])-info['fps'])>1e-6 or int(v['nb_frames'])!=round(info['duration']*info['fps']):raise ValueError('Export media dimensions/fps/frames mismatch')
 subprocess.run(['ffmpeg','-v','error','-nostdin','-i',str(video),'-f','null','-'],check=True)
 if binding['source_hashes']!=snapshot(root) or binding['video_sha256']!=digest(video):raise ValueError('Project or video changed during checks')
 if not re.fullmatch(r'[\w\-\u4e00-\u9fff]+',name):raise ValueError('Unsafe delivery name')
 out=Path(output).resolve() if output else root.parent/'成片';out.mkdir(parents=True,exist_ok=True)
 version=out/(name+'-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+binding['video_sha256'][:8]+'.mp4');latest=out/(name+'-最新.mp4')
 if version.exists():raise ValueError('Version already exists')
 shutil.copy2(video,version)
 if digest(version)!=binding['video_sha256']:raise ValueError('Copied video changed')
 temp=out/('.'+name+'-latest.tmp')
 if temp.exists():raise ValueError('Pending delivery exists; inspect before retry')
 os.link(version,temp);os.replace(temp,latest)
 result={'latest':str(latest),'version':str(version),'sha256':digest(latest),'engine':'hyperframes','technical_check':'pass','user_acceptance':'pending','source_hashes':binding['source_hashes']}
 write(out/'导出索引.json',result);return result

def eval_rate(s):
 a,b=s.split('/');return float(a)/float(b)

def render_export(project,output,cli):
 """Export current source, preserving a durable failure receipt and CLI log."""
 info=root_info(project)
 if info['fps']!=24:raise ValueError('AI Frontier export requires 24 fps; do not silently retime the project')
 inspect(project,True);before=snapshot(project);output=Path(output).resolve()
 receipt=output.with_suffix('.binding.json');log=output.with_suffix('.render.log')
 if any(p.exists() for p in [output,receipt,log]):raise ValueError('Export artifacts exist; choose a new export')
 output.parent.mkdir(parents=True,exist_ok=True)
 args=[str(cli),'render',str(Path(project).resolve()),'--fps','24','--quality','standard','--workers','2','--strict','--output',str(output)]
 result={'source_hashes':before,'status':'rendering','fps':24,'command':args,'log':str(log),'started_at':datetime.now().isoformat()}
 write(receipt,result)
 try:
  with log.open('x') as stream:
   proc=subprocess.Popen(args,stdout=stream,stderr=subprocess.STDOUT)
   result['pid']=proc.pid;write(receipt,result)
   result['returncode']=proc.wait()
  if result['returncode']!=0:raise RuntimeError('HyperFrames exited '+str(result['returncode'])+'; see '+str(log))
  if snapshot(project)!=before:raise ValueError('Project changed during export; cannot register')
  result.update(video_sha256=digest(output),status='rendered_pending_check')
 except BaseException as exc:
  result.update(status='failed',error=str(exc),finished_at=datetime.now().isoformat());write(receipt,result)
  raise
 result['finished_at']=datetime.now().isoformat();write(receipt,result)
 return result

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
 c=sub.add_parser('create');g=c.add_mutually_exclusive_group(required=True);g.add_argument('--plan',type=Path);g.add_argument('--source',type=Path);c.add_argument('--out',type=Path,required=True);c.add_argument('--allow-location',action='store_true')
 for action in ['check','inspect','snapshot','serve','render']:
  c=sub.add_parser(action);c.add_argument('project',type=Path)
  if action in ['check','inspect']:c.add_argument('--media',action='store_true');c.add_argument('--strict',action='store_true')
  if action=='snapshot':c.add_argument('--out',type=Path,required=True)
  if action in ['serve','render']:c.add_argument('--cli',default='hyperframes')
  if action=='serve':c.add_argument('--port',type=int,default=8796)
  if action=='render':c.add_argument('--output',type=Path,required=True)
 c=sub.add_parser('deliver');c.add_argument('project',type=Path);c.add_argument('--video',type=Path,required=True);c.add_argument('--binding',type=Path,required=True);c.add_argument('--name',default='AI最前沿');c.add_argument('--out',type=Path)
 a=p.parse_args(argv)
 if a.action=='create':
  sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'assets/workbench'))
  from storage import check_destination
  check_destination(a.out.resolve(),explicit=a.allow_location)
  result=clone(a.source,a.out) if a.source else create(a.plan,a.out)
 elif a.action in ['check','inspect']:result=inspect(a.project,a.media or a.strict)
 elif a.action=='snapshot':result={'source_hashes':snapshot(a.project)};write(a.out,result)
 elif a.action=='serve':
  command(a.cli,'preview',a.project,'--port',a.port,'--background','--no-open');return 0
 elif a.action=='render':
  result=render_export(a.project,a.output,a.cli)
 elif a.action=='deliver':result=deliver(a.project,a.video,a.binding,a.name,a.out)
 print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
