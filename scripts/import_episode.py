"""Create a separate task manifest from an existing workbench, without copying media."""
import argparse
from pathlib import Path
from pipeline_state import read, write


def build(workbench, project_id):
    w=Path(workbench).resolve();project=w/'project.json';p=read(project)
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
    renderer={f:str(w/f) for f in ['app.js','index.html','style.css'] if (w/f).is_file()}
    task('workbench','workbench',{'project':str(project),**renderer},{'project':str(project)},['timeline','captions','graphics'])
    index=w.parent/'成片/导出索引.json'
    output={'latest':read(index)['latest']} if index.exists() else {'latest':'MISSING-latest.mp4'}
    task('export','export',{'project':str(project),**renderer},output,['workbench'])
    return {'schema_version':1,'project_id':project_id,'source_workbench':str(w),'tasks':tasks,
            'migration_note':'No legacy approval inferred; bind actual reports before checkpoint. Whole mastered voice is conservatively versioned together.'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('workbench',type=Path);p.add_argument('--project-id',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    if a.out.exists():raise ValueError('choose a new manifest or explicitly merge updates')
    write(a.out,build(a.workbench,a.project_id))
if __name__=='__main__':main()
