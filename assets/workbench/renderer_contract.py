"""Shared renderer inventory used by task invalidation and export baseline checks."""
from pathlib import Path
import json,hashlib

def input_paths(root):
    root=Path(root)
    registry=root/'renderer-files.json'
    if not registry.is_file(): registry=Path(__file__).with_name('renderer-files.json')
    data=json.loads(registry.read_text())
    names=data['files']
    if data.get('schema_version')!=1 or not names or len(names)!=len(set(names)):
        raise ValueError('Invalid renderer inventory')
    if any(not isinstance(n,str) or Path(n).name!=n or '/' in n or '\\' in n or n in ('.','..','renderer-files.json') for n in names):
        raise ValueError('Renderer inventory must contain simple filenames')
    return {'renderer-files.json':str(registry),**{n:str(root/n) for n in names}}

def hashes(root):
    # Missing required code must not silently disappear from comparison.
    return {name:hashlib.sha256(Path(p).read_bytes()).hexdigest() if Path(p).is_file() else None for name,p in input_paths(root).items()}

def task_inputs(root, export=False):
    paths=input_paths(root)
    data=json.loads(Path(paths['renderer-files.json']).read_text())
    extra=data.get('export_files',[]) if export else []
    optional=data.get('optional_files',[])
    names=extra+optional
    if len(names)!=len(set(names)) or any(not isinstance(n,str) or Path(n).name!=n or '/' in n or chr(92) in n or n in ('.','..') for n in names):
        raise ValueError('Invalid execution inventory')
    return {**paths,**{n:str(Path(root)/n) for n in extra},
            **{n:{'path':str(Path(root)/n),'optional':True} for n in optional}}
