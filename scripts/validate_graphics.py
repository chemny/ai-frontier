"""Validate graphics plan structure and timing, not semantic truth."""
import json,sys

def validate(p):
 errors=[]
 def need(ok,msg):
  if not ok: errors.append(msg)
 need(p.get('schema_version')==1,'schema_version must be 1')
 fps=p.get('fps',0);need(type(fps)==int and fps>0,'fps must be positive integer')
 known=set(p.get('evidence_ids',[]));seen=set()
 for s in p.get('scenes',[]):
  sid=s.get('id');need(bool(sid) and sid not in seen,'duplicate/missing scene id');seen.add(sid)
  for k in ['purpose','visual_role','spoken_role','title','source_label','paragraph_ids']:need(bool(s.get(k)),f'{sid}: missing {k}')
  need(s.get('transition')=='cut',f'{sid}: transition must be cut')
  rel=s.get('relation');need(rel in ['parallel','comparison','process','allocation','case','question'],f'{sid}: unknown relation')
  d=s.get('duration_frames',0);need(type(d)==int and d>0,f'{sid}: invalid duration')
  refs=s.get('evidence_ids',[]);need(bool(refs) and set(refs)<=known,f'{sid}: unknown evidence')
  nodes=s.get('nodes',[]);ids=[n.get('id') for n in nodes];need(bool(nodes) and all(ids) and len(ids)==len(set(ids)),f'{sid}: invalid node ids')
  for n in nodes:
   need(bool(n.get('title')),f'{sid}: missing node title');need(bool(n.get('evidence_ids')) and set(n.get('evidence_ids',[]))<=set(refs),f'{sid}: node evidence missing')
   a,b=n.get('at'),n.get('until');valid=type(a)==int and type(b)==int and 0<=a<b<=d;need(valid,f'{sid}: node timing invalid')
   if valid:need(b-a>=2*fps,f'{sid}: stable reading window below 2 seconds')
   em=n.get('emphasis');need(em is None or (isinstance(em,list) and len(em)==2 and all(type(x)==int for x in em) and valid and a<=em[0]<em[1]<=b),f'{sid}: emphasis out of range')
  for e in s.get('edges',[]):
   need(e.get('from') in ids and e.get('to') in ids,f'{sid}: edge endpoint missing')
   need(e.get('kind') in ['association','sequence'],f'{sid}: unknown edge kind')
   need(rel!='parallel' or e.get('kind')=='association',f'{sid}: parallel cannot imply sequence')
 need(bool(p.get('scenes')),'scenes required')
 return errors
if __name__=='__main__':
 try: errors=validate(json.load(open(sys.argv[1])))
 except (ValueError,KeyError,TypeError) as e: errors=[str(e)]
 print(json.dumps({'ok':not errors,'errors':errors},ensure_ascii=False,indent=2));sys.exit(bool(errors))
