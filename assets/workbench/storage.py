"""Portable storage settings and read-only project migration diagnostics."""
from pathlib import Path
import json,os

def configured_root():
    file=Path.home()/'.config/ai-frontier/storage.json'
    return Path(json.loads(file.read_text())['projectRoot']).expanduser().resolve() if file.exists() else None

def check_destination(out,explicit=False):
    root=configured_root()
    if root and (not root.is_dir() or not os.access(root,os.W_OK)):raise ValueError('项目根目录不可用，请连接磁盘或修改 storage.json')
    if root and not out.is_relative_to(root) and not explicit:raise ValueError('目标不在统一项目目录；用户指定其他位置时使用 --allow-location')

def inspect_project(root):
    root=Path(root).resolve();p=json.loads((root/'project.json').read_text());missing=[];external=[]
    for key,a in list(p['assets'].items())+[('narration',p['narration'])]:
        path=Path(a['path']);resolved=(root/path).resolve()
        if not resolved.is_relative_to(root):external.append({'id':key,'path':str(path)})
        if not resolved.is_file():missing.append({'id':key,'path':str(path),'action':'重新关联素材后再导出'})
    return {'status':'pass' if not missing and not external else 'needs_attention','missing':missing,'external_dependencies':external,'scope':'current project media only; historical reports are not runtime dependencies'}


def relink_media(root,asset,source):
    """Import an explicitly selected replacement, preserving timeline and save history."""
    import hashlib,shutil,uuid,subprocess
    from media_info import video_frames
    root=Path(root).resolve();source=Path(source).resolve();p=json.loads((root/'project.json').read_text())
    if asset=='narration':raise ValueError('旁白请在工作台替换，随后重新核对字幕及人物时序')
    if asset not in p['assets'] or not source.is_file():raise ValueError('素材编号或替换文件不存在')
    frames=video_frames(source,p['fps'])
    if any(c['inFrame']+c['duration']>frames for c in p['clips'] if c.get('asset')==asset):raise ValueError('替换素材长度不足')
    digest=hashlib.sha256(source.read_bytes()).hexdigest();target=root/'media'/(digest[:16]+source.suffix.lower());target.parent.mkdir(exist_ok=True)
    if not target.exists():
        try:os.link(source,target)
        except OSError:shutil.copy2(source,target)
    revision=p.get('revision',0);folder=root/'revisions';folder.mkdir(exist_ok=True);(folder/f'{revision:04}-relink-{uuid.uuid4().hex[:8]}.json').write_text(json.dumps(p,ensure_ascii=False,indent=2))
    p['assets'][asset].update(path=target.relative_to(root).as_posix(),sha256=digest,frames=frames,review='relinked_needs_review');p['revision']=revision+1
    tmp=root/'project.json.tmp';tmp.write_text(json.dumps(p,ensure_ascii=False,indent=2));os.replace(tmp,root/'project.json')
    return {'status':'relinked_needs_review','asset':asset,'path':target.relative_to(root).as_posix()}
