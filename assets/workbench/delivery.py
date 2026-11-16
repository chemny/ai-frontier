"""Expose a verified export in a stable, portable project delivery folder."""
from pathlib import Path
import json, hashlib, os, shutil, subprocess, datetime, re

def publish_export(root, job_dir):
    root, job_dir = Path(root), Path(job_dir)
    report = json.loads((job_dir/'export.json').read_text())
    video = job_dir/'opening-preview.mp4'
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    if digest != report['video_sha256']:
        raise ValueError('导出视频哈希不符')
    subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','json',str(video)],check=True,capture_output=True)
    check_file=job_dir/'technical-check.json'
    if not check_file.exists():raise ValueError('导出技术检查尚未完成')
    check=json.loads(check_file.read_text())
    if check.get('status')!='pass' or check.get('video_sha256')!=digest:raise ValueError('导出技术检查不通过或版本不符')
    config = root/'delivery-config.json'
    options = json.loads(config.read_text()) if config.exists() else {}
    title = json.loads((job_dir/'project.json').read_text()).get('title','AI最前沿')
    name = re.sub(r'[\x00-\x1f/\\:*?"<>|]', '-', options.get('name', title)).strip() or 'AI最前沿'
    folder = root.parent/'成片'; folder.mkdir(exist_ok=True)
    date = datetime.datetime.fromtimestamp((job_dir/'export.json').stat().st_mtime).strftime('%Y%m%d-%H%M%S')
    version = folder/f'{name}-{date}-{job_dir.name}.mp4'
    def materialize(source, target):
        temp = target.with_name(target.name+'.tmp')
        try:
            os.link(source,temp)
        except OSError:
            shutil.copy2(source,temp)
        os.replace(temp,target)
    if not version.exists(): materialize(video,version)
    elif hashlib.sha256(version.read_bytes()).hexdigest()!=digest: raise ValueError('成片版本名称冲突')
    latest = folder/f'{name}-最新.mp4'
    materialize(version,latest)
    result = {'latest':str(latest),'version':str(version),'export_id':job_dir.name,'sha256':digest,'technical_check':'pass'}
    temp=folder/'导出索引.json.tmp';temp.write_text(json.dumps(result,ensure_ascii=False,indent=2));os.replace(temp,folder/'导出索引.json')
    return result
