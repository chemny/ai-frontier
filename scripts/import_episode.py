"""Create a separate task manifest from an existing workbench, without copying media."""
import argparse,sys
from pathlib import Path
from pipeline_state import read, write
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"assets/workbench"))
from renderer_contract import task_inputs


def build(workbench, project_id):
    w=Path(workbench).resolve()
    from hyperframes_workbench import native, dependencies
    if native(w):
        files=dependencies(w)
        # Native HTML/CSS/GSAP, not stale initial JSON, define the current edit.
        inputs={str(p.relative_to(w)):str(p) for p in files}
        voice={k:v for k,v in inputs.items() if Path(v).suffix.lower() in ('.wav','.mp3','.m4a')}
        media={k:v for k,v in inputs.items() if Path(v).suffix.lower() in ('.mp4','.mov','.webm')}
        editing={k:v for k,v in inputs.items() if k not in voice and k not in media}
        index=w.parent/'成片/导出索引.json'
        output={'latest':read(index)['latest']} if index.exists() else {'latest':'MISSING-latest.mp4'}
        def row(id,kind,ins,outs,deps):
            return {'id':id,'kind':kind,'inputs':ins,'outputs':outs,'depends_on':deps,'checks':{'review':'checks/'+id+'.json'}}
        return {'schema_version':1,'project_id':project_id,'engine':'hyperframes','source_workbench':str(w),
                'tasks':[row('voice','voice',voice,voice,[]),row('media','media',media,media,[]),
                         row('workbench','workbench',editing,editing,['voice','media']),
                         row('export','export',inputs,output,['workbench'])],
                'migration_note':'Read-only native file dependencies; no approval inferred. HTML contains both captions and graphics, conservatively versioned together.'}
    project=w/'project.json';p=read(project)
    def field(key):return {'path':str(project),'select':[key]}
    tasks=[]
    def task(id,kind,inputs,outputs,deps=()):
        tasks.append({'id':id,'kind':kind,'inputs':inputs,'outputs':outputs,'depends_on':list(deps),
                      'checks':{'review':'checks/'+id+'.json'}})
    task('script','script',{'text':field('transcript')},{'script':field('transcript')})
    task('voice','voice',{'text':field('transcript')},{'audio':str(w/p['narration']['path'])},['script'])
    # Existing projects have a single mastered narration. Use conservative whole-voice dependencies;
    # new projects should define individual paragraph/range tasks before generation.
    for id,a in p['assets'].items():
        used=[c for c in p['clips'] if c.get('asset')==id];kind=used[0]['kind'] if used else 'unused'
        task('asset-'+id,kind,{'media':str(w/a['path'])},{'media':str(w/a['path'])},['voice'] if kind=='avatar' else [])
    task('captions','captions',{'captions':field('captions'),'style':field('captionStyle')},{'captions':field('captions')},['voice'])
    task('graphics','graphics',{'graphics':field('graphics'),'labels':field('labelStyle')},{'graphics':field('graphics')})
    task('timeline','timeline',{'clips':field('clips'),'fps':field('fps')},{'timeline':field('clips')},['voice']+['asset-'+i for i in p['assets']])
    renderer=task_inputs(w)
    task('workbench','workbench',{'project':str(project),**renderer},{'project':str(project)},['timeline','captions','graphics'])
    index=w.parent/'成片/导出索引.json'
    output={'latest':read(index)['latest']} if index.exists() else {'latest':'MISSING-latest.mp4'}
    task('export','export',{'project':str(project),**task_inputs(w,export=True)},output,['workbench'])
    return {'schema_version':1,'project_id':project_id,'source_workbench':str(w),'tasks':tasks,
            'migration_note':'No legacy approval inferred; bind actual reports before checkpoint. Whole mastered voice is conservatively versioned together.'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('workbench',type=Path);p.add_argument('--project-id',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    if a.out.exists():raise ValueError('choose a new manifest or explicitly merge updates')
    write(a.out,build(a.workbench,a.project_id))
if __name__=='__main__':main()
