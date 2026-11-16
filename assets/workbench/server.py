"""Loopback-only video workbench; atomic revisioned saves, media ranges, frozen exports."""
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
import hashlib
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import export_jobs
from media_info import video_frames
import json, mimetypes, re, threading, subprocess, uuid, time, os, argparse

ROOT=Path(__file__).resolve().parent
LOCK=threading.Lock(); JOBS={}
def read_project(): return json.loads((ROOT/'project.json').read_text())
def total(p): return sum(c['duration'] for c in p['clips'])
def valid_path(path):
    p=(ROOT/path).resolve()
    if not p.is_relative_to(ROOT) or not p.is_file(): raise ValueError('素材文件不存在')
    return p
def validate(p):
    if any(type(p.get(k)) is not int or p[k]<2 or p[k]>8192 or p[k]%2 for k in ['width','height']) or type(p.get('fps')) is not int or not 1<=p['fps']<=120: raise ValueError('画布尺寸须为正偶数，帧率须为1—120的整数')
    if not p.get('clips'): raise ValueError('工程至少需要一个镜头')
    ids=set()
    for c in p['clips']:
        if c.get('audio_mode')=='original' or c.get('usage')=='synchronous_quote': raise ValueError('当前工作台使用独立旁白；带原声同步引用需要显式配置混音，不能静音后冒充原声引语')
        if c['id'] in ids: raise ValueError('镜头编号重复')
        ids.add(c['id'])
        if c['kind'] not in ['avatar','source','graphic']: raise ValueError('镜头类型无效')
        if not isinstance(c['duration'],int) or c['duration']<1 or not isinstance(c['inFrame'],int) or c['inFrame']<0: raise ValueError('镜头时间无效')
        if c['kind']!='graphic':
            a=p['assets'][c['asset']];valid_path(a['path'])
            if c['inFrame']+c['duration']>a['frames']: raise ValueError('镜头超出素材长度')
    duration=total(p);last=0;ids2=set()
    for c in p['captions']:
        if c['id'] in ids2: raise ValueError('字幕编号重复')
        ids2.add(c['id'])
        if not isinstance(c['text'],str) or not c['text'].strip(): raise ValueError('字幕不能为空')
        if not all(isinstance(c[k],int) for k in ['start','end']) or c['start']<last or c['end']<=c['start'] or c['end']>duration: raise ValueError('字幕时间重叠或越界')
        last=c['end']
    for g in p['graphics']:
        if g['clip'] not in ids: raise ValueError('图卡没有对应镜头')
        if not isinstance(g['text'],str) or not 0<g['size']<=120: raise ValueError('图卡文字无效')
    valid_path(p['narration']['path'])
    if not 0<=p['narration']['volume']<=1: raise ValueError('旁白音量须为0—1；提升响度请先处理并检查音频')
    return p
def atomic(path,data):
    temp=path.with_name(path.name+'.tmp');temp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n');os.replace(temp,path)
def renderer_hashes():
    return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in ['app.js','audit.js','style.css','index.html','render.mjs'] if (ROOT/name).exists()}
def latest_export():
    candidates=[]
    for report in (ROOT/'exports').glob('*/export.json'):
        try:
            meta=json.loads(report.read_text());folder=report.parent
            if not (folder/'opening-preview.mp4').is_file():continue
            project=json.loads((folder/'project.json').read_text())
            if meta.get('project_sha256')!=hashlib.sha256((folder/'project.json').read_bytes()).hexdigest():continue
            candidates.append((report.stat().st_mtime,folder,meta,project))
        except (OSError,ValueError):continue
    if not candidates:return {'available':False}
    _,folder,meta,project=max(candidates,key=lambda x:x[0])
    return {'available':True,'project':project,'revision':project.get('revision'),'file':(folder/'opening-preview.mp4').relative_to(ROOT).as_posix(),'rendererMatches':meta.get('renderer_hashes')==renderer_hashes(),'rendererRecorded':bool(meta.get('renderer_hashes'))}

class Handler(BaseHTTPRequestHandler):
    def log_message(self,fmt,*args): pass
    def response(self,status,obj):
        b=json.dumps(obj,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b)
    def do_GET(self):
        from urllib.parse import urlsplit,unquote
        path=unquote(urlsplit(self.path).path)
        if path=='/api/project': return self.response(200,read_project())
        if path=='/api/export-baseline': return self.response(200,latest_export())
        if path=='/api/jobs':return self.response(200,export_jobs.list_jobs(ROOT))
        if path=='/api/delivery':return self.response(200,export_jobs.delivery_info(ROOT))
        if path=='/api/delivery/video':
            info=export_jobs.delivery_info(ROOT)
            if not info['available']:return self.response(404,{'error':'尚无成片'})
            self.send_response(302);self.send_header('Location','/exports/'+info['export_id']+'/opening-preview.mp4');self.end_headers();return
        if path.startswith('/api/jobs/'):
            job=export_jobs.read_job(ROOT,path.rsplit('/',1)[-1]);return self.response(200,job) if job else self.response(404,{'error':'导出任务不存在'})
        try: f=valid_path(path.lstrip('/') or 'index.html')
        except ValueError: return self.response(404,{'error':'文件不存在'})
        size=f.stat().st_size;start=0;end=size-1;partial=False
        r=self.headers.get('Range')
        if r:
            m=re.fullmatch(r'bytes=(\d*)-(\d*)',r)
            if not m:return self.response(416,{'error':'无效的媒体范围'})
            if m[1]:start=int(m[1]);end=min(end,int(m[2])) if m[2] else end
            elif m[2]:start=max(0,size-int(m[2]))
            if start>end or start>=size:return self.response(416,{'error':'媒体范围越界'})
            partial=True
        self.send_response(206 if partial else 200);self.send_header('Content-Type',mimetypes.guess_type(f)[0] or 'application/octet-stream');self.send_header('Accept-Ranges','bytes');self.send_header('Content-Length',str(end-start+1));self.send_header('Cache-Control','no-cache')
        if partial:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
        self.end_headers()
        try:
            with f.open('rb') as stream:
                stream.seek(start);left=end-start+1
                while left:
                    b=stream.read(min(left,1024*1024));self.wfile.write(b);left-=len(b)
        except (BrokenPipeError,ConnectionResetError): pass
    def do_POST(self):
        from urllib.parse import urlsplit,parse_qs
        origin=self.headers.get('Origin')
        if origin and origin!=f'http://{self.headers.get("Host")}': return self.response(403,{'error':'仅允许本机工作台保存'})
        path=urlsplit(self.path).path
        try:
            count=int(self.headers.get('Content-Length',0))
            if path=='/api/upload':
                if count<=0 or count>1024**3: raise ValueError('素材大小无效或超过1GB')
                kind=parse_qs(urlsplit(self.path).query).get('kind',['video'])[0]
                if kind not in ['video','audio']:raise ValueError('素材类型无效')
                ext='.mp4' if kind=='video' else '.wav';name='import-'+uuid.uuid4().hex[:12]+ext
                dest=ROOT/('media' if kind=='video' else 'audio')/name
                with dest.open('xb') as out:
                    left=count
                    while left:
                        b=self.rfile.read(min(left,1024*1024))
                        if not b:raise ValueError('素材上传不完整')
                        out.write(b);left-=len(b)
                info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(dest)],text=True))
                if not any(s['codec_type']==kind for s in info['streams']):raise ValueError('素材类型与文件内容不符')
                seconds=float(info['format']['duration'])
                return self.response(200,{'id':name.rsplit('.',1)[0],'path':dest.relative_to(ROOT).as_posix(),'frames':video_frames(dest,read_project()['fps']),'duration':seconds,'audio':'muted' if kind=='video' else 'narration'})
            if count>4*1024*1024:raise ValueError('工程文件过大')
            data=json.loads(self.rfile.read(count))
            if path=='/api/save':
                validate(data)
                with LOCK:
                    old=read_project()
                    if data['revision']!=old['revision']:return self.response(409,{'error':'工程已在其他窗口更新 请重新打开后再编辑'})
                    atomic(ROOT/'revisions'/f'{old["revision"]:04}-{uuid.uuid4().hex[:8]}.json',old)
                    data['revision']+=1;atomic(ROOT/'project.json',data)
                return self.response(200,{'revision':data['revision']})
            if path=='/api/export':
                with LOCK:
                    return self.start_export()
            return self.response(404,{'error':'操作不存在'})
        except (ValueError,KeyError,TypeError,subprocess.CalledProcessError) as e:return self.response(400,{'error':str(e)})
    def start_export(self):
                p=validate(read_project())
                if abs(total(p)/p['fps']-p['narration']['duration'])>.1:raise ValueError('镜头总时长与旁白不一致 请先调整时间线')
                active=next((j for j in export_jobs.list_jobs(ROOT) if j['status'] in export_jobs.ACTIVE),None)
                if active:return self.response(409,{'error':'已有导出任务，请等待完成','job':active})
                job_id=uuid.uuid4().hex[:12];job_dir=ROOT/'exports'/job_id;job_dir.mkdir();atomic(job_dir/'project.json',p)
                export_jobs.save(job_dir,{'id':job_id,'status':'rendering','progress':0,'created':time.time()})
                command=[os.sys.executable,str(ROOT/'export_jobs.py'),'--root',str(ROOT),'--job',job_id,'--url',f'http://127.0.0.1:{self.server.server_port}']
                subprocess.Popen(command,start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                return self.response(202,export_jobs.read_job(ROOT,job_id))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8766);a=parser.parse_args()
    validate(read_project());server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler)
    print(f'Workbench http://127.0.0.1:{a.port}',flush=True);server.serve_forever()
