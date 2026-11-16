"""Read-only, stage-specific environment checks. Never installs or submits jobs."""
import argparse, json, os, re, shutil, subprocess, sys, urllib.request
from pathlib import Path

def probe_media_command(name, timeout=5):
    """Probe the selected binary, not just its filename; never process media."""
    executable=shutil.which(name)
    row={'name':name,'status':'missing','action':'Install or expose '+name+' on PATH after authorization','reason':'not_found'}
    if not executable:return row
    row['path']=executable
    row['action']='Check or repair the configured '+name+' executable after authorization'
    try:
        result=subprocess.run([executable,'-version'],capture_output=True,text=True,errors='replace',timeout=timeout)
    except subprocess.TimeoutExpired:
        row['reason']='timeout';return row
    except OSError:
        row['reason']='not_executable';return row
    if result.returncode:
        row.update(reason='nonzero_exit',exit_code=result.returncode);return row
    match=re.search(r'^'+re.escape(name)+r' version\s+(\S+)',result.stdout+'\n'+result.stderr,re.MULTILINE)
    if not match:
        row['reason']='unrecognized_version_output';return row
    row.update(status='ok',action='',reason='version_probe_passed',version=match.group(1))
    return row

def check(config, stage, online=False):
    rows=[]
    def add(name, ok, fix):
        rows.append({'name':name,'status':'ok' if ok else 'missing','action':'' if ok else fix})
    def file(key):
        value=config.get(key,'')
        add(key, bool(value) and Path(value).is_file(), 'Configure '+key+' with an existing local file')
    def command(name):
        if name in ('ffmpeg','ffprobe'):rows.append(probe_media_command(name))
        else:add(name, shutil.which(name) is not None, 'Install or expose '+name+' on PATH after authorization')
    def run(cmd):
        try:return subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20).returncode==0
        except (OSError,subprocess.TimeoutExpired):return False
    stages={'content','acquisition','asr','voice','avatar','workbench','audio'} if stage=='all' else {stage}
    add('Python >=3.9',sys.version_info >= (3,9),'Use Python 3.9 or later')
    if stages-{'content'}:
        command('ffmpeg');command('ffprobe')
    if 'acquisition' in stages:
        command('node')
        downloader=Path(config.get('downloaderDir',str(Path(__file__).resolve().parents[2]/'cmm-content-downloader')))
        for name in ['SKILL.md','scripts/cmm-content-downloader.mjs']:
            add('downloader/'+name,(downloader/name).is_file(),'Configure downloaderDir or install cmm-content-downloader after authorization')
        rows.append({'name':'downloader backend/login','status':'needs_review','action':'Run the downloader doctor; verify the target platform and login separately'})
    if 'asr' in stages:command('whisper-cli');file('asrModel')
    if 'voice' in stages:
        file('generator');file('referenceAudio')
        py=config.get('python','python3')
        add('TTS Python',run([py,'-c','import sys; assert sys.version_info >= (3,9)']),'Configure python to the existing TTS environment')
        files=config.get('ttsModelFiles',[])
        add('TTS model files',bool(files) and all(Path(p).exists() for p in files),'List actual TTS weights/directories in ttsModelFiles')
        if config.get('mode')=='continuation':add('referenceText',bool(config.get('referenceText','').strip()),'Provide the exact reference transcript')
        rows.append({'name':'TTS inference and voice identity','status':'needs_review','action':'After authorization generate a short sample and listen; file presence does not prove model compatibility'})
    if 'audio' in stages:
        add('NumPy',run([config.get('python',sys.executable),'-c','import numpy']),'Use a Python environment with NumPy for check_audio.py')
    if 'workbench' in stages:
        command('node')
        if config.get('workbenchEngine','hyperframes')=='hyperframes':
            cli=config.get('hyperframesCli','hyperframes')
            add('HyperFrames CLI',run([cli,'--version']),'Configure hyperframesCli to an installed CLI; no automatic install')
            file('font');file('gsap')
            rows.append({'name':'HyperFrames browser/runtime','status':'needs_review','action':'Run native hyperframes check on the isolated project; CLI availability alone does not prove browser readiness'})
        else:
            module=config.get('playwrightModule','playwright')
            browser=config.get('browserExecutable','')
            js="const {chromium}=require(process.argv[1]); (async()=>{const b=await chromium.launch({headless:true,...(process.argv[2]?{executablePath:process.argv[2]}:{})});await b.close()})().catch(()=>process.exit(1))"
            add('Playwright + browser launch',run(['node','-e',js,module,browser]),'Configure playwrightModule and browserExecutable; install only after authorization')
    if 'avatar' in stages:
        file('referenceImage');file('avatarGraph')
        url=config.get('comfyUrl','').rstrip('/')
        add('comfyUrl',url.startswith(('http://','https://')),'Configure the ComfyUI native API URL')
        token=config.get('tokenEnvironment');headers={}
        if token:
            add('ComfyUI token',bool(os.environ.get(token)),'Set the configured token environment variable')
            if os.environ.get(token):headers['Authorization']='Bearer '+os.environ[token]
        if not online:
            rows.append({'name':'ComfyUI nodes/models/service','status':'needs_review','action':'Repeat with --online for read-only API verification'})
        elif url.startswith(('http://','https://')):
            try:
                opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                def get(route):
                    with opener.open(urllib.request.Request(url+route,headers=headers),timeout=10) as response:return json.load(response)
                get('/system_stats');info=get('/object_info')
                graph=json.loads(Path(config['avatarGraph']).read_text())
                for ident,node in graph.items():
                    kind=node['class_type'];add('node '+kind,kind in info,'Install the required node after authorization or select a supported graph')
                    schema=info.get(kind,{}).get('input',{})
                    fields={**schema.get('required',{}),**schema.get('optional',{})}
                    for key in ('unet_name','lora_name','clip_name','vae_name'):
                        if key in node.get('inputs',{}):
                            spec=fields.get(key,[]);choices=spec[0] if spec and isinstance(spec[0],list) else []
                            add('model '+str(ident)+'/'+key,node['inputs'][key] in choices,'Make the selected model available on the ComfyUI host')
                add('ComfyUI API',True,'')
            except Exception as e:
                add('ComfyUI API/graph',False,'Check URL, authentication, service and graph ('+type(e).__name__+'); no task submitted')
    return {'stage':stage,'checks':rows,'status':'blocked' if any(x['status']=='missing' for x in rows) else ('needs_review' if any(x['status']=='needs_review' for x in rows) else 'ready')}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',type=Path)
    p.add_argument('--stage',choices=['content','acquisition','asr','voice','avatar','workbench','audio','all'],default='content')
    p.add_argument('--online',action='store_true',help='Read ComfyUI API only; no uploads or generation')
    a=p.parse_args()
    try:result=check(json.loads(a.config.read_text()) if a.config else {},a.stage,a.online)
    except (OSError,ValueError) as e:
        result={'status':'blocked','error':'Cannot read runtime JSON: '+type(e).__name__}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return {'ready':0,'blocked':2,'needs_review':3}[result['status']]
if __name__=='__main__':sys.exit(main())
