"""Deterministic HTML generator shared by preview and HyperFrames export."""
import html,json,re
from pathlib import Path
TYPES={'parallel':'并列分支','comparison':'左右对照','process':'过程流程','allocation':'资源分配','case':'案例拆解','question':'核心问题'}
def validate(p):
 if p.get('width')!=1344 or p.get('height')!=768 or p.get('fps')!=24:raise ValueError('画幅必须为1344×768、24fps')
 if not 1<=len(p.get('scenes',[]))<=100:raise ValueError('场景数量不合法')
 if not re.fullmatch(r'[A-Za-z][\w-]*',p.get('composition_id','main')):raise ValueError('合成ID无效')
 ids=set()
 for s in p['scenes']:
  if not re.fullmatch(r'[a-zA-Z][\w-]*',s['id']) or s['id'] in ids:raise ValueError('场景编号无效或重复')
  ids.add(s['id']);n=len(s['nodes']);rel=s['relation']
  if rel not in TYPES or not 1<=n<=4:raise ValueError('版式或节点数量无效')
  if rel in ['parallel','process','case'] and n>3:raise ValueError('该版式最多三个节点，更多内容请拆场景')
  if rel in ['comparison','allocation'] and n!=2:raise ValueError('对照与分配版式需要两个节点')
  if rel in ['parallel','process','case'] and n<2:raise ValueError('该版式至少需要两个节点')
  if s.get('transition')!='cut':raise ValueError('仅允许镜头直接切换')
  if s.get('comparison_mode','contrast') not in ['contrast','exclusive']:raise ValueError('对照关系无效')
  connector=s.get('connector_text','或' if s.get('comparison_mode')=='exclusive' else '对照')
  if not isinstance(connector,str) or len(connector)>6:raise ValueError('连接词过长或类型错误')
  if rel=='comparison' and connector=='或' and s.get('comparison_mode')!='exclusive':raise ValueError('只有明确互斥选择才使用或')
  d=s['duration_frames']
  if type(d)!=int or d<48:raise ValueError('场景至少48帧')
  for key,limit in [('title',32),('hub',24),('source_label',64)]:
   if len(s.get(key,''))>limit:raise ValueError(f'{key}过长，请精简或拆场景')
  if not s.get('evidence_ids'):raise ValueError('缺少证据关联')
  if not re.fullmatch('#[0-9a-fA-F]{6}',s.get('accent','#963f43')):raise ValueError('强调色无效')
  if s.get('motion','none') not in ['rise','fade','none']:raise ValueError('动效无效')
  if not 760<=s.get('groupWidth',1060)<=1164 or not 0<=s.get('groupY',0)<=40:raise ValueError('整组布局超出安全范围')
  for n in s['nodes']:
   if not n['title'].strip() or len(n['title'])>18 or len(n.get('detail',''))>38:raise ValueError('节点文案过长或为空，请精简或拆分')
   if not isinstance(n.get('role_label',''),str) or len(n.get('role_label',''))>8:raise ValueError('节点标签过长或类型错误')
   a,b=n.get('at',0),n.get('until',d);e=n.get('emphasis')
   if any(type(x)!=int for x in [a,b]) or not 0<=a<b<=d or b-a<48:raise ValueError('节点帧时序无效，至少保留48帧阅读时间')
   if e is not None and (not isinstance(e,list) or len(e)!=2 or any(type(x)!=int for x in e) or not a<=e[0]<e[1]<=b or e[1]-e[0]<10):raise ValueError('强调区间无效')
 for c in p.get('captions',[]):
  if not 0<=c['start']<c['end']<=sum(s['duration_frames'] for s in p['scenes']):raise ValueError('字幕时序越界')
 return True

def visibility(selector, start, end, scene_end, motion='none'):
 """Explicit initial state; no zero-duration from or hide/show collision at time zero."""
 commands=[]
 hidden=start>0 or motion!='none'
 if start>0:commands.append(f"tl.set('{selector}',{{opacity:0}},0);")
 if motion=='none':
  if start>0:commands.append(f"tl.set('{selector}',{{opacity:1}},{start/24});")
 else:
  # Inline initial opacity survives composition mounting; to() avoids from() immediateRender.
  commands.append(f"tl.fromTo('{selector}',{{opacity:0,y:{10 if motion=='rise' else 0}}},{{opacity:1,y:0,duration:8/24,ease:'power2.out',immediateRender:false}},{start/24});")
 if end<scene_end:commands.append(f"tl.set('{selector}',{{opacity:0}},{end/24});")
 attrs=f' data-af-visible-from="{start}" data-af-visible-until="{end}"'
 if hidden:attrs+=' style="opacity:0"'
 return attrs,commands

def build(p,bridge=False,prefix=None):
 validate(p);esc=html.escape;parts=['<div class="modern">'];anims=[];offset=0
 if prefix:
  if p['scenes'][:prefix['count']]!=prefix['scenes'] or [c for c in p.get('captions',[]) if c['start']<prefix['frames']]!=prefix['captions']:raise ValueError('已确认的三个样例已锁定，不能修改')
  offset=prefix['frames'];parts=[prefix['html'],'<div class="modern">'];anims.append(prefix['animations'])
 for s in p['scenes'][prefix['count'] if prefix else 0:]:
  sid=s['id'];dur=s['duration_frames'];rel=s['relation'];color=s.get('accent','#963f43');nodes=[]
  for i,n in enumerate(s['nodes']):
   nid=f'{sid}-n{i}';label=n.get('role_label','' if rel=='case' else f'0{i+1}')
   nodes.append(f'<article id="{nid}" class="node"><span class="number">{esc(label)}</span><h2>{esc(n["title"])}</h2><p>{esc(n.get("detail",""))}</p></article>')
   motion=s.get('motion','none')
   attrs,commands=visibility('#'+nid,offset+n.get('at',0),offset+n.get('until',dur),offset+dur,motion)
   nodes[-1]=nodes[-1].replace(f'id="{nid}"',f'id="{nid}"'+attrs)
   anims.extend(commands)
   if n.get('emphasis') is not None:
    a,b=n['emphasis'];anims.append(f"tl.to('#{nid}',{{borderColor:'{color}',backgroundColor:'#eee4d9',duration:5/24}},{(offset+a)/24});tl.to('#{nid}',{{borderColor:'#d8d8cf',backgroundColor:'#fcfbf7',duration:5/24}},{(offset+b-5)/24});")
  if rel=='parallel':body=f'<div class="hub">{esc(s.get("hub","共同主题"))}</div><div class="stem"></div><div class="branches">'+''.join('<div class="branch-row"><i></i>'+n+'</div>' for n in nodes)+'</div>'
  elif rel=='allocation':body=f'<div class="pool">{esc(s.get("hub","同一笔资源"))}</div><div class="alloc-line"></div><div class="choices">'+''.join(nodes)+'</div>'
  elif rel=='question':body='<div class="question-mark">?</div><div class="choices">'+''.join(nodes)+'</div>'
  else:body=('<div class="arrow">→</div>' if rel=='process' else '<div class="or">'+esc(s.get('connector_text','或' if s.get('comparison_mode')=='exclusive' else '对照'))+'</div>' if rel=='comparison' else '<div class="divider"></div>').join(nodes)
  if rel in ['parallel','comparison','process']:
   template=(Path(__file__).parent/'templates'/f'{rel}.html').read_text()
   expected={'parallel':3,'comparison':2,'process':3}[rel]
   if len(s['nodes'])!=expected:raise ValueError(f'该已确认模板需要{expected}个节点')
   values={'title':s['title'],'source_label':s['source_label'],'hub_label':s.get('hub_label',''),'hub':s.get('hub','共同主题'),'scene_id':sid,'start':str(offset/24),'duration':str(dur/24),'connector_text':s.get('connector_text','或' if s.get('comparison_mode')=='exclusive' else '对照')}
   for i,n in enumerate(s['nodes']):values.update({f'node{i}_title':n['title'],f'node{i}_detail':n.get('detail',''),f'node{i}_label':n.get('role_label',f'0{i+1}')})
   for key,value in values.items():template=template.replace('{{'+key+'}}',esc(value))
   for i,n in enumerate(s['nodes']):
    attrs,_=visibility(f'#{sid}-n{i}',offset+n.get('at',0),offset+n.get('until',dur),offset+dur,s.get('motion','none'))
    template=template.replace(f'id="{sid}-n{i}"',f'id="{sid}-n{i}"'+attrs)
   if rel in ['parallel','process','comparison']:
    count=len(s['nodes']) if rel=='parallel' else len(s['nodes'])-1
    for i in range(count):
     target=i if rel=='parallel' else i+1
     involved=[s['nodes'][target]] if rel=='parallel' else s['nodes'][i:i+2]
     start=offset+max(n.get('at',0) for n in involved);end=offset+min(n.get('until',dur) for n in involved)
     if start>=end:raise ValueError('连接的节点没有共同可见区间')
     attrs,commands=visibility(f'#{sid}-edge{i}',start,end,offset+dur,'fade' if s.get('motion','none')!='none' else 'none')
     template=template.replace(f'id="{sid}-edge{i}"',f'id="{sid}-edge{i}"'+attrs)
     anims.extend(commands)
   if 'groupWidth' in s or 'groupY' in s:
    template=template.replace('class="map"',f'class="map" style="width:{s.get("groupWidth",1060 if rel=="parallel" else 1164)}px;align-self:center;transform:translateY({s.get("groupY",0)}px)"')
   parts.append('</div>'+template+'<div class="modern">')
  else:
   parts.append(f'<section id="{sid}" class="clip scene {rel}" data-start="{offset/24}" data-duration="{dur/24}" data-track-index="0" style="--accent:{color}"><div class="top"></div><div class="brand">AI 最前沿</div><div class="source">{esc(s["source_label"])}</div><div class="rule"></div><main><h1>{esc(s["title"])}</h1><div class="map" style="width:{s.get("groupWidth",1060)}px;transform:translateY({s.get("groupY",0)}px)">{body}</div></main></section>')
  offset+=dur
 for i,c in enumerate(p.get('captions',[])):
  if prefix and c['start']<prefix['frames']:continue
  parts.append(f'<div id="caption-{i}" class="clip caption" data-start="{c["start"]/24}" data-duration="{(c["end"]-c["start"])/24}" data-track-index="3">{esc(c["text"])}</div>')
 parts.append('</div>')
 if p.get('audio'):parts.append(f'<audio id="narration" class="clip" src="assets/narration.wav" data-start="0" data-duration="{offset/24}" data-track-index="4"></audio>')
 script='''if(new URLSearchParams(location.search).has('editor')){const clips=[...document.querySelectorAll('[data-start]')];const au=document.querySelector('audio');window.addEventListener('message',e=>{if(e.source!==parent||e.data.type!=='seek')return;let t=e.data.frame/24;document.querySelector('#root').style.opacity='1';tl.seek(t,false);clips.forEach(el=>{let a=+el.dataset.start,b=a+(+el.dataset.duration);if(el.tagName!=='AUDIO')el.style.visibility=t>=a&&t<b?'visible':'hidden'});if(au){if(Math.abs(au.currentTime-t)>.15)au.currentTime=t;if(e.data.play)au.play().catch(()=>{});else au.pause()}})}'''
 styles='<link rel="stylesheet" href="assets/approved.css"><link rel="stylesheet" href="assets/extension.css">'
 scope='.modern ' if prefix else ''
 layercss=('<style>'+scope+'.scene{display:none}</style>' if p.get('layers',{}).get('graphics') is False else '')+('<style>'+scope+'.caption{display:none}</style>' if p.get('layers',{}).get('captions') is False else '')
 document = '<!doctype html><html lang="zh"><head><meta charset="utf-8">'+styles+'<script src="assets/gsap.min.js"></script>'+layercss+'</head><body><div id="root" data-composition-id="main" data-fps="24" data-start="0" data-width="1344" data-height="768" data-duration="'+str(offset/24)+'">'+''.join(parts)+'</div><script>window.__timelines=window.__timelines||{};var tl=gsap.timeline({paused:true});'+''.join(anims)+'window.__timelines.main=tl;'+(script if bridge else '')+'</script></body></html>'
 cid=p.get('composition_id','main')
 return document.replace('data-composition-id="main"','data-composition-id="'+cid+'"').replace('window.__timelines.main=tl;', 'window.__timelines["'+cid+'"]=tl;')
