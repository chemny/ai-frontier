"""Durable export observation; never resubmit interrupted jobs automatically."""
from pathlib import Path
import json,os,sys,time,re,subprocess,argparse,hashlib,datetime
ACTIVE={'rendering','checking','delivering'}
def save(folder,data):
    tmp=folder/'job.json.tmp';tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2));os.replace(tmp,folder/'job.json')
def _windows_alive(pid):
    # SYNCHRONIZE only: never request termination rights or send a signal.
    import ctypes
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
    kernel.WaitForSingleObject.restype=wintypes.DWORD
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    kernel.CloseHandle.restype=wintypes.BOOL
    handle=kernel.OpenProcess(0x00100000,False,pid)
    if not handle:
        return False if ctypes.get_last_error()==87 else None
    try:
        state=kernel.WaitForSingleObject(handle,0)
        return True if state==258 else False if state==0 else None
    finally:
        kernel.CloseHandle(handle)

def alive(pid):
    """True=running, False=exited, None=unknown. Never probe process groups."""
    if type(pid) is not int or not 0<pid<=0xFFFFFFFF:return None
    try:
        if sys.platform=='win32':return _windows_alive(pid)
        os.kill(pid,0)
        return True
    except ProcessLookupError:return False
    except (OSError,OverflowError):return None

def read_job(root,id):
    if not re.fullmatch('[a-f0-9]+',id):return None
    folder=Path(root)/'exports'/id;file=folder/'job.json'
    if not file.exists():return None
    j=json.loads(file.read_text())
    if j['status'] in ACTIVE and time.time()-j['created']>15:
        state=alive(j.get('pid'))
        if state is False:
            j.update(status='interrupted',error='任务已停止，保留已有结果，请检查后重新导出');save(folder,j)
        elif state is None:
            # Keep the active state so uncertain permissions do not enable a duplicate export.
            j=dict(j,process_check='unknown',process_message='进程状态待核对')
    return j

def list_jobs(root):
    jobs=[read_job(root,f.parent.name) for f in (Path(root)/'exports').glob('*/job.json')]
    return sorted((j for j in jobs if j),key=lambda j:j['created'],reverse=True)

def delivery_info(root):
    root=Path(root);file=root.parent/'成片/导出索引.json'
    if not file.exists():return {'available':False}
    j=json.loads(file.read_text());path=root.parent/'成片'/Path(j['latest']).name
    if not path.is_file():return {'available':False}
    return {'available':True,'path':str(path),'name':path.name,'date':datetime.datetime.fromtimestamp(path.stat().st_mtime).strftime('%Y-%m-%d %H:%M'),'checkLabel':'技术检查通过 · 待观感验收' if j.get('technical_check')=='pass' else '历史成片 · 检查记录待核对','export_id':j['export_id']}

def run(root,id,url):
    root=Path(root);folder=root/'exports'/id;j=read_job(root,id);j['pid']=os.getpid();save(folder,j)
    try:
        with (folder/'render.log').open('w') as log:
            proc=subprocess.Popen(['node',str(root/'render.mjs'),'--url',url,'--job',str(folder)],stdout=log,stderr=subprocess.STDOUT)
            while proc.poll() is None:
                matches=re.findall(r'Rendered (\d+) / (\d+)',(folder/'render.log').read_text())
                if matches:j['progress']=min(99,int(int(matches[-1][0])*100/int(matches[-1][1])));save(folder,j)
                time.sleep(1)
        if proc.returncode:raise ValueError('渲染失败，请检查导出日志')
        j.update(status='checking',progress=100);save(folder,j)
        p=json.loads((folder/'project.json').read_text());video=folder/'opening-preview.mp4'
        from media_info import video_frames
        if video_frames(video,p['fps'])!=sum(c['duration'] for c in p['clips']):raise ValueError('导出帧数不一致')
        result=subprocess.run(['ffmpeg','-v','error','-nostdin','-i',str(video),'-f','null','-'],capture_output=True,text=True)
        if result.returncode or result.stderr.strip():raise ValueError('导出解码检查失败')
        (folder/'technical-check.json').write_text(json.dumps({'status':'pass','checks':['frame_count','full_decode'],'video_sha256':hashlib.sha256(video.read_bytes()).hexdigest()}))
        j.update(status='delivering');save(folder,j)
        from delivery import publish_export
        j.update(delivery=publish_export(root,folder),status='complete',file=f'exports/{id}/opening-preview.mp4');save(folder,j)
    except Exception as e:j.update(status='failed',error=str(e));save(folder,j)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root');p.add_argument('--job');p.add_argument('--url');a=p.parse_args();run(a.root,a.job,a.url)
