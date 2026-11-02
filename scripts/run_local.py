"""Adapters for existing local TTS and native ComfyUI. Never installs services/models."""
from pathlib import Path
import argparse,json,subprocess,hashlib,urllib.request,urllib.parse,uuid,time,os
def write(p,j):p.write_text(json.dumps(j,ensure_ascii=False,indent=2)+'\n')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def voice(a):
    cfg=json.loads(a.config.read_text());text=a.text_file.read_text().strip()
    if a.out.exists() or a.out.with_suffix('.json').exists():raise ValueError('Output exists; choose a new version')
    a.out.parent.mkdir(parents=True,exist_ok=True)
    mode=cfg.get('mode','continuation' if cfg.get('referenceText') else 'clone')
    cmd=[cfg['python'],cfg['generator'],'--mode',mode,'--text',text,'--ref-audio',cfg['referenceAudio'],'--steps',str(cfg.get('steps',10)),'--seed',str(cfg.get('seed',42)),'--output',str(a.out)]
    if mode=='continuation':cmd+=['--ref-text',cfg['referenceText']]
    record={'status':'running','mode':mode,'text_sha256':sha(a.text_file),'reference_sha256':sha(cfg['referenceAudio']),'processing':'raw generation; audio quality not certified'};report=a.out.with_name(a.out.stem+'-job.json');write(report,record)
    with a.out.with_suffix('.log').open('w') as log:result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
    record.update(status='generated_needs_audio_review' if result.returncode==0 else 'failed',exit_code=result.returncode)
    if result.returncode==0:record['sha256']=sha(a.out)
    write(report,record)
    if result.returncode:raise RuntimeError('TTS failed; inspect output log')
    print(json.dumps(record,ensure_ascii=False))
def avatar(a):
    cfg=json.loads(a.config.read_text());url=cfg['comfyUrl'].rstrip('/');opener=urllib.request.build_opener(urllib.request.ProxyHandler({}));headers={}
    if cfg.get('tokenEnvironment'):headers['Authorization']='Bearer '+os.environ[cfg['tokenEnvironment']]
    def request(route,payload=None,raw=False,ctype='application/json',timeout=30):
        b=json.dumps(payload).encode() if payload is not None and not isinstance(payload,bytes) else payload
        req=urllib.request.Request(url+route,data=b,headers={**headers,**({'Content-Type':ctype} if b is not None else {})})
        with opener.open(req,timeout=timeout) as response:return response.read() if raw else json.load(response)
    def upload(p):
        boundary='Frontier'+uuid.uuid4().hex;name=uuid.uuid4().hex+p.suffix
        data=(f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n').encode()+p.read_bytes()+f'\r\n--{boundary}--\r\n'.encode()
        j=request('/upload/image',data,ctype='multipart/form-data; boundary='+boundary,timeout=180);return '/'.join(x for x in [j.get('subfolder',''),j['name']] if x)
    a.out.mkdir(parents=True,exist_ok=True)
    if not (a.out/'submission.json').exists():
        if (a.out/'submission-intent.json').exists():raise ValueError('Submission may have been sent; inspect server queue/history before recovery')
        brief=json.loads(a.brief.read_text());plan=brief['shot_plan'];assert plan['intent']=='continuous' and plan['strategy']=='single_generation' and len(plan['segments'])==1,'This adapter submits one continuous shot only'
        segment=plan['segments'][0];assert segment['timeline_in']==0 and segment['timeline_out']==plan['frames']
        g=json.loads(a.graph.read_text());images=[n for n in g.values() if n['class_type']=='LoadImage'];audio=[n for n in g.values() if n['class_type']=='LoadAudio'];assert len(images)==len(audio)==1
        request('/system_stats');write(a.out/'queue-before.json',request('/queue'))
        image=a.image;size=brief.get('native_size')
        if size:
            probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(image)],text=True))['streams'][0]
            if [probe['width'],probe['height']]!=size:
                image=a.out/'prepared-reference.png';subprocess.run(['ffmpeg','-v','error','-nostdin','-i',str(a.image),'-vf',f'scale={size[0]}:{size[1]}:force_original_aspect_ratio=increase,crop={size[0]}:{size[1]}','-frames:v','1',str(image)],check=True)
        images[0]['inputs']['image']=upload(image);audio[0]['inputs']['audio']=upload(a.audio)
        write(a.out/'brief.json',brief);write(a.out/'graph.json',g);write(a.out/'inputs.json',{'original_image_sha256':sha(a.image),'image_sha256':sha(image),'image_preparation':'equal-scale center crop when needed; no redraw','audio_sha256':sha(a.audio),'source_graph_sha256':sha(a.graph),'configuration_scope':'user-provided model graph; no model changes'})
        payload={'prompt':g,'client_id':str(uuid.uuid4())};write(a.out/'request.json',payload);write(a.out/'submission-intent.json',{'client_id':payload['client_id'],'time':time.time()})
        response=request('/prompt',payload,timeout=60);write(a.out/'submission.json',response)
        if not response.get('prompt_id'):raise RuntimeError('Submission rejected; inspect response')
    pid=json.loads((a.out/'submission.json').read_text())['prompt_id'];print('SUBMITTED',pid,flush=True)
    if not a.wait:return
    deadline=time.monotonic()+a.timeout;last=0
    while time.monotonic()<deadline:
        j=request('/history/'+pid)
        if pid in j:
            record=j[pid];write(a.out/'history.json',record)
            if record.get('status',{}).get('status_str')=='error':raise RuntimeError('Generation failed; inspect history')
            if record.get('status',{}).get('completed'):break
        if time.monotonic()-last>55:print('WAITING',pid,flush=True);last=time.monotonic()
        time.sleep(10)
    else:raise TimeoutError('Observation timed out; remote task was not cancelled')
    outputs=[]
    def walk(x):
        if isinstance(x,dict):
            if str(x.get('filename','')).endswith(('.mp4','.webm','.mkv')):outputs.append({k:x[k] for k in ['filename','subfolder','type'] if k in x})
            else:
                for v in x.values():walk(v)
        elif isinstance(x,list):
            for v in x:walk(v)
    walk(record.get('outputs',{}));unique=[dict(x) for x in {tuple(sorted(x.items())) for x in outputs}];assert len(unique)==1
    target=a.out/'raw-generated.mp4';target.write_bytes(request('/view?'+urllib.parse.urlencode(unique[0]),raw=True,timeout=180));write(a.out/'result.json',{'status':'generated_needs_source_review','prompt_id':pid,'sha256':sha(target),'remote':unique[0]});print('COLLECTED',target,flush=True)
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    v=sub.add_parser('voice');v.add_argument('--config',type=Path,required=True);v.add_argument('--text-file',type=Path,required=True);v.add_argument('--out',type=Path,required=True)
    g=sub.add_parser('avatar');g.add_argument('--config',type=Path,required=True);g.add_argument('--graph',type=Path,required=True);g.add_argument('--brief',type=Path,required=True);g.add_argument('--image',type=Path,required=True);g.add_argument('--audio',type=Path,required=True);g.add_argument('--out',type=Path,required=True);g.add_argument('--wait',action='store_true');g.add_argument('--timeout',type=int,default=2400)
    a=p.parse_args();globals()[a.command](a)
if __name__=='__main__':main()
