"""Create, check, serve and export a reusable local AI Frontier workbench."""
from pathlib import Path
import argparse,json,subprocess,shutil,hashlib,importlib.util,urllib.request,time,math
SKILL=Path(__file__).resolve().parents[1];TEMPLATE=SKILL/'assets/workbench'
import sys
sys.path.insert(0,str(TEMPLATE))
from media_info import video_frames
from export_jobs import ACTIVE
from check_status import exit_code
def probe(path):return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)],text=True))
def save(p,j):p.write_text(json.dumps(j,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def validator(root):
    spec=importlib.util.spec_from_file_location('frontier_server',TEMPLATE/'server.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.ROOT=Path(root).resolve();return m
def check(root,strict=False):
    p=json.loads((root/'project.json').read_text());validator(root).validate(p);warnings=[]
    frames=sum(c['duration'] for c in p['clips'])
    for key,a in p['assets'].items():
        media=probe(root/a['path']);v=next(x for x in media['streams'] if x['codec_type']=='video');duration=float(v.get('duration') or media['format']['duration'])
        for c in p['clips']:
            if c['asset']==key:
                if (c['inFrame']+c['duration'])/p['fps']>duration+.025:raise ValueError('镜头超出实测视频长度 '+c['id'])
                if c['kind']=='avatar' and (v['width'],v['height'])!=(p['width'],p['height']):raise ValueError('数字人原生尺寸与目标不符 '+c['id'])
    media=probe(root/p['narration']['path']);assert any(x['codec_type']=='audio' for x in media['streams'])
    measured=float(media['format']['duration'])
    if abs(frames/p['fps']-measured)>max(1/p['fps'],.04):raise ValueError('实测旁白长度与时间线不一致')
    for c in p['captions']:
        if any(x in c['text'] for x in '，。；：、《》\n') or sum('\u4e00'<=x<='\u9fff' for x in c['text'])>22:warnings.append(c['id']+'：检查字幕标点/短句/换行')
    if strict and warnings:raise ValueError('; '.join(warnings))
    return {'status':'pass','frames':frames,'seconds':frames/p['fps'],'size':[p['width'],p['height']],'fps':p['fps'],'captions':len(p['captions']),'warnings':warnings,'scope':'media/timing checks only; content, audio quality and avatar performance need review'}
def create(a):
    p=json.loads(a.plan.read_text());out=a.out.resolve()
    from storage import check_destination
    check_destination(out,explicit=getattr(a,'allow_location',False))
    if out.exists():raise ValueError('目标目录已存在，请使用新目录')
    out.mkdir(parents=True)
    try:
        for name in ['media','audio','revisions','exports','qa']:(out/name).mkdir()
        for f in TEMPLATE.iterdir():
            if f.is_file() and (f.suffix in ['.html','.css','.js','.py','.mjs'] or f.name=='renderer-files.json'):shutil.copy2(f,out/f.name)
        imported=[]
        for key,asset in p['assets'].items():
            src=(a.plan.parent/asset['path']).resolve();digest=hashlib.sha256(src.read_bytes()).hexdigest();dest=out/'media'/(digest[:16]+src.suffix.lower());shutil.copy2(src,dest)
            j=probe(dest);v=next(s for s in j['streams'] if s['codec_type']=='video');asset.update(path=dest.relative_to(out).as_posix(),sha256=digest,frames=video_frames(dest,p['fps']),audio='muted');imported.append({'id':key,'source':str(src),'sha256':digest})
        src=(a.plan.parent/p['narration']['path']).resolve();dest=out/'audio'/('narration'+src.suffix.lower());shutil.copy2(src,dest);p['narration']['path']=dest.relative_to(out).as_posix();p['narration']['duration']=float(probe(dest)['format']['duration'])
        p['revision']=0;p.setdefault('brand','AI 最前沿');p.setdefault('review',{'stage':'created_needs_review'});p.setdefault('layers',{k:True for k in ['video','audio','captions','graphics','labels']})
        p.setdefault('captionStyle',{'size':36,'y':701,'color':'#ffffff','graphicColor':'#244039','maxWidth':1120,'shadow':True});p.setdefault('labelStyle',{'source':'原始资料 · 中文解读','avatar':'AI 数字人演绎','x':35,'y':32,'size':20})
        save(out/'project.json',p);save(out/'qa/import.json',{'source_plan_sha256':hashlib.sha256(a.plan.read_bytes()).hexdigest(),'media':imported,'narration_sha256':hashlib.sha256(dest.read_bytes()).hexdigest()})
        if a.runtime:shutil.copy2(a.runtime,out/'runtime.json')
        result=check(out);save(out/'qa/create-check.json',result);print(json.dumps(result,ensure_ascii=False))
    except Exception:
        # Preserve diagnostic inputs in a new directory; never remove user files.
        (out/'qa/create-failed.txt').write_text('Create did not complete. Inspect the original error; use a new output directory after correcting the plan.\n');raise
def observe_export(url, job_id, timeout, interval=2):
    """Observe one existing job with GET only; never submit, retry or cancel it."""
    if timeout<=0: raise ValueError('Observation timeout must be positive')
    deadline=time.monotonic()+timeout
    while True:
        remaining=deadline-time.monotonic()
        if remaining<=0: raise TimeoutError('Observation timed out; job retained, no resubmission')
        with urllib.request.urlopen(url+'/api/jobs/'+job_id,timeout=min(10,remaining)) as response:
            j=json.load(response)
        if j.get('id')!=job_id:raise ValueError('Returned job ID does not match')
        state=j.get('status')
        if state=='complete':return j
        if state in ('failed','interrupted'):
            raise RuntimeError('Export '+state+': '+str(j.get('error','inspect job log')))
        if state not in ACTIVE:raise ValueError('Unknown export status: '+str(state))
        remaining=deadline-time.monotonic()
        if remaining<=0:raise TimeoutError('Observation timed out; job retained, no resubmission')
        time.sleep(min(interval,remaining))

def render(a):
    check(a.project);local=json.loads((a.project/'project.json').read_text());remote=json.load(urllib.request.urlopen(a.url+'/api/project'))
    if local!=remote:raise ValueError('该服务不是当前工程，请检查端口')
    req=urllib.request.Request(a.url+'/api/export',data=b'{}',headers={'Content-Type':'application/json','Origin':a.url});job=json.load(urllib.request.urlopen(req));save(a.project/'qa/latest-export-job.json',job);print('EXPORT',job['id'],flush=True)
    j=observe_export(a.url,job['id'],a.timeout)
    target=a.project/j['file'];subprocess.run(['ffmpeg','-v','error','-nostdin','-i',str(target),'-f','null','-'],check=True);print(target)
def main():
    # New projects default to native HyperFrames; existing Canvas projects stay compatible.
    argv=sys.argv[1:]
    engine=None
    if '--engine' in argv:
        i=argv.index('--engine');engine=argv[i+1];del argv[i:i+2]
        if engine not in ('hyperframes','legacy'):raise ValueError('Unknown workbench engine')
    from hyperframes_workbench import native, main as native_main
    command_name=argv[0] if argv else ''
    existing=Path(argv[1]) if len(argv)>1 and not argv[1].startswith('-') else None
    use_native=(command_name=='create' and engine!='legacy') or (existing is not None and native(existing)) or engine=='hyperframes'
    if use_native:return native_main(argv)
    sys.argv=[sys.argv[0],*argv]
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    c=sub.add_parser('create');c.add_argument('--plan',type=Path,required=True);c.add_argument('--out',type=Path,required=True);c.add_argument('--runtime',type=Path);c.add_argument('--allow-location',action='store_true',help='Explicit user-selected project location')
    r=sub.add_parser('relink');r.add_argument('project',type=Path);r.add_argument('--asset',required=True);r.add_argument('--file',type=Path,required=True)
    i=sub.add_parser('inspect');i.add_argument('project',type=Path)
    c=sub.add_parser('check');c.add_argument('project',type=Path);c.add_argument('--strict',action='store_true')
    c=sub.add_parser('serve');c.add_argument('project',type=Path);c.add_argument('--port',type=int,default=8766)
    c=sub.add_parser('render');c.add_argument('project',type=Path);c.add_argument('--url',required=True);c.add_argument('--timeout',type=int,default=1800)
    c=sub.add_parser('captions');c.add_argument('project',type=Path)
    c=sub.add_parser('watch');c.add_argument('--url',required=True);c.add_argument('--job',required=True);c.add_argument('--timeout',type=float,default=1800)
    a=p.parse_args()
    if a.command=='create':create(a)
    elif a.command=='check':print(json.dumps(check(a.project.resolve(),a.strict),ensure_ascii=False))
    elif a.command=='relink':
        from storage import relink_media
        print(json.dumps(relink_media(a.project,a.asset,a.file),ensure_ascii=False))
    elif a.command=='inspect':
        from storage import inspect_project
        result=inspect_project(a.project);print(json.dumps(result,ensure_ascii=False,indent=2));return exit_code(result['status'])
    elif a.command=='serve':check(a.project.resolve());subprocess.run(['python3',str(a.project.resolve()/'server.py'),'--port',str(a.port)],check=True)
    elif a.command=='watch':print(json.dumps(observe_export(a.url.rstrip('/'),a.job,a.timeout),ensure_ascii=False));return 0
    elif a.command=='render':a.project=a.project.resolve();a.url=a.url.rstrip('/');render(a)
    else:
        project=json.loads((a.project/'project.json').read_text())
        def stamp(n):
            ms=round(n/project['fps']*1000);h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000);return f'{h:02}:{m:02}:{s:02},{ms:03}'
        print('\n\n'.join(f'{i}\n{stamp(c["start"])} --> {stamp(c["end"])}\n{c["text"]}' for i,c in enumerate(project['captions'],1)))
if __name__=='__main__':
    try: raise SystemExit(main())
    except (TimeoutError,urllib.error.URLError) as exc:
        print(json.dumps({'status':'needs_review','error':str(exc),'action':'Inspect existing job; no automatic resubmission'},ensure_ascii=False))
        raise SystemExit(3)
    except (ValueError,RuntimeError,OSError,KeyError,subprocess.CalledProcessError) as exc:
        print(json.dumps({'status':'needs_work','error':str(exc)},ensure_ascii=False))
        raise SystemExit(2)
