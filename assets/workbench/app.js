'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const copy=x=>JSON.parse(JSON.stringify(x));
let project,frame=0,playing=false,dirty=false,tab='captions',selectedCaption=0,selectedClip=0,selectedGraphic=0,history=[],solo=null,starting=false,transportSerial=0;
const canvas=$('#preview'),ctx=canvas.getContext('2d'),audio=$('#narration'),videos=new Map();
const renderMode=new URLSearchParams(location.search).get('render');
if(renderMode)document.body.classList.add('render');
const fps=()=>project.fps;
const total=()=>project.clips.reduce((n,c)=>n+c.duration,0);
function located(n){let start=0;for(let i=0;i<project.clips.length;i++){const c=project.clips[i];if(n<start+c.duration)return{clip:c,start,index:i,local:n-start};start+=c.duration}return{clip:project.clips.at(-1),start:start-project.clips.at(-1).duration,index:project.clips.length-1,local:project.clips.at(-1).duration-1}}
const enabled=k=>project.layers[k]&&(!solo||solo===k);
const stamp=n=>{const sec=n/fps();return`${String(Math.floor(sec/60)).padStart(2,'0')}:${(sec%60).toFixed(3).padStart(6,'0')}`};
function dirtyState(){dirty=true;$('#saveStatus').textContent='有未保存修改';updateAudit()}
function checkpoint(){history.push(copy(project));if(history.length>80)history.shift();$('#undo').disabled=false}
function change(fn,rerender=true){checkpoint();fn();dirtyState();audio.muted=!enabled('audio');if(rerender){drawTimeline();drawLists();drawEditor()}renderAt(frame).catch(showError)}
function showError(e){$('#mediaError').hidden=false;$('#mediaError').textContent=e.message||String(e)}
function clearError(){$('#mediaError').hidden=true}
function font(size,weight=500){ctx.font=`${weight} ${size}px "PingFang SC", "Heiti SC", sans-serif`}
function roundRect(x,y,w,h,r,fill,stroke){ctx.beginPath();ctx.roundRect(x,y,w,h,r);if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=1.5;ctx.stroke()}}
function getVideo(assetId){
 if(videos.has(assetId))return videos.get(assetId);
 const asset=project.assets[assetId];if(!asset)throw Error('视频素材缺失');
 const v=document.createElement('video');v.muted=true;v.playsInline=true;v.preload='auto';v.src=asset.path;v.style.display='none';document.body.append(v);videos.set(assetId,v);return v;
}
async function waitEvent(el,event,condition){if(condition())return;await new Promise((resolve,reject)=>{let timer=setTimeout(()=>{cleanup();reject(Error('视频载入超时 请检查素材'))},15000);const done=()=>{cleanup();resolve()},error=()=>{cleanup();reject(Error('视频素材无法解码'))};function cleanup(){clearTimeout(timer);el.removeEventListener(event,done);el.removeEventListener('error',error)}el.addEventListener(event,done,{once:true});el.addEventListener('error',error,{once:true})})}
async function seekVideo(v,time){await waitEvent(v,'loadeddata',()=>v.readyState>=2);time=Math.min(Math.max(0,time),Math.max(0,v.duration-.025));if(Math.abs(v.currentTime-time)>.002){let done=waitEvent(v,'seeked',()=>false);v.currentTime=time;await done}}
function drawVideoCover(v,clip){const scale=Math.max(1344/v.videoWidth,768/v.videoHeight),sw=1344/scale,sh=768/scale;ctx.drawImage(v,(v.videoWidth-sw)/2,(v.videoHeight-sh)/2,sw,sh,0,0,1344,768)}
function paint(n,v){
 const {clip,local}=located(n);ctx.setTransform(project.width/1344,0,0,project.height/768,0,0);ctx.clearRect(0,0,1344,768);ctx.fillStyle=clip.kind==='graphic'?'#f1eee5':'#101819';ctx.fillRect(0,0,1344,768);
 if(clip.kind!=='graphic'&&enabled('video')&&v?.readyState>=2)drawVideoCover(v,clip);
 if(clip.kind==='graphic'&&enabled('graphics')){
  ctx.fillStyle='#963f43';ctx.fillRect(0,0,1344,7);font(23);ctx.fillStyle='#244039';ctx.fillText(project.brand||'AI 最前沿',78,70);ctx.strokeStyle='#d3d5cc';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(78,99);ctx.lineTo(1264,99);ctx.stroke();
 }
 if(enabled('graphics'))for(const g of project.graphics.filter(g=>g.clip===clip.id&&local>=g.at&&(g.until==null||local<g.until))){
  const alpha=Math.min(1,(local-g.at+1)/7);ctx.save();ctx.globalAlpha=alpha;
  if(g.role==='card'){
   roundRect(g.x,g.y,g.w,g.h,19,'#fcfbf7','#d8d8cf');font(g.size,550);ctx.fillStyle=g.color;
   if(g.h<=110){
    ctx.textBaseline='alphabetic';const m=ctx.measureText(g.text),center=g.y+g.h/2;
    const ascent=m.actualBoundingBoxAscent??g.size*.8,descent=m.actualBoundingBoxDescent??g.size*.2;
    const markerHeight=Math.max(8,Math.min(g.size*.8,g.h-24));
    ctx.fillRect(g.x+26,center-markerHeight/2,5,markerHeight);
    ctx.fillText(g.text,g.x+53,center+(ascent-descent)/2);
   }else{ctx.fillRect(g.x+26,g.y+30,5,g.h-60);ctx.fillText(g.text,g.x+53,g.y+67)}
  }else{font(g.size,g.size>=35?550:400);ctx.fillStyle=g.color;ctx.fillText(g.text,g.x,g.y)}ctx.restore();
 }
 if(enabled('labels')&&clip.kind!=='graphic'){
  const l=project.labelStyle,text=clip.kind==='avatar'?l.avatar:l.source;font(l.size,450);const w=ctx.measureText(text).width;roundRect(l.x-10,l.y-23,w+24,37,7,'#142b28b8');ctx.fillStyle='#fff';ctx.fillText(text,l.x,l.y+3);
 }
 if(enabled('captions')){
  const c=project.captions.find(c=>n>=c.start&&n<c.end);
  if(c){const s=project.captionStyle;let size=s.size;font(size,550);while(ctx.measureText(c.text).width>s.maxWidth&&size>22)font(--size,550);ctx.save();ctx.textAlign='center';ctx.textBaseline='alphabetic';ctx.fillStyle=clip.kind==='graphic'?s.graphicColor:s.color;if(clip.kind!=='graphic'&&s.shadow){ctx.shadowColor='#000b';ctx.shadowBlur=5;ctx.shadowOffsetY=2;ctx.lineWidth=1.4;ctx.strokeStyle='#0009';ctx.strokeText(c.text,672,s.y)}ctx.fillText(c.text,672,s.y);ctx.restore();}
 }
}
let seekSerial=0;
async function renderAt(n,exact=true){
 const serial=++seekSerial;n=Math.max(0,Math.min(total()-1,Math.round(n)));frame=n;
 const {clip,local}=located(n);let v;
 if(clip.kind!=='graphic'&&enabled('video')){v=getVideo(clip.asset);if(exact){v.pause();await seekVideo(v,(clip.inFrame+local)/fps())}}
 if(serial!==seekSerial&&!renderMode)return;
 paint(n,v);updateTransport();return true;
}
function updateTransport(){const l=located(frame);$('#time').textContent=`${stamp(frame)} / ${stamp(total())}`;$('#scrubber').value=frame;$('#seekTime').value=(frame/fps()).toFixed(3);$('#sceneName').textContent=l.clip.name;$$('.cue.playing').forEach(x=>x.classList.remove('playing'));const c=project.captions.find(c=>frame>=c.start&&frame<c.end);if(c)$(`[data-cue="${c.id}"]`)?.classList.add('playing')}
function pause(){const wasPlaying=playing;transportSerial++;starting=false;playing=false;audio.pause();if(wasPlaying){frame=Math.min(total()-1,Math.floor(audio.currentTime*fps()));updateTransport()}videos.forEach(v=>v.pause());$('#play').textContent='播放'}

async function tick(token){if(!playing||token!==transportSerial)return;frame=Math.min(total()-1,Math.floor(audio.currentTime*fps()));const {clip,local}=located(frame);let v;
 try{if(clip.kind!=='graphic'&&enabled('video')){v=getVideo(clip.asset);videos.forEach(other=>{if(other!==v)other.pause()});const time=(clip.inFrame+local)/fps();if(v.readyState>=2){if(Math.abs(v.currentTime-time)>.075&&!v.seeking)v.currentTime=time;if(v.paused)v.play().catch(e=>{if(e.name!=='AbortError')showError(e)})}}else videos.forEach(other=>other.pause());paint(frame,v);updateTransport()}catch(e){pause();showError(e)}
 if(audio.ended||frame>=total()-1){pause();return}requestAnimationFrame(()=>tick(token));
}
async function play(){clearError();if(playing||starting){pause();return}const token=++transportSerial;starting=true;if(frame>=total()-1)frame=0;if(Math.abs(audio.currentTime-frame/fps())>1/fps())audio.currentTime=frame/fps();audio.muted=!enabled('audio');audio.volume=Math.min(1,project.narration.volume);try{await renderAt(frame);if(token!==transportSerial)return;await audio.play();if(token!==transportSerial){audio.pause();return}starting=false;playing=true;$('#play').textContent='暂停';requestAnimationFrame(()=>tick(token))}catch(e){if(token!==transportSerial)return;starting=false;throw e}}
async function go(n){pause();clearError();await renderAt(n);audio.currentTime=frame/fps()}
async function drawWaveform(){const data=await(await fetch(project.narration.path)).arrayBuffer();const ac=new OfflineAudioContext(1,1,48000);const buffer=await ac.decodeAudioData(data);const samples=buffer.getChannelData(0);$('#audioTrack').innerHTML='<canvas id="waveform" width="1200" height="24" aria-label="旁白波形"></canvas>';const c=$('#waveform').getContext('2d');c.fillStyle='#b9d9c0';for(let x=0;x<1200;x++){const lo=Math.floor(x*samples.length/1200),hi=Math.floor((x+1)*samples.length/1200);let peak=0;for(let i=lo;i<hi;i++)peak=Math.max(peak,Math.abs(samples[i]));const h=Math.max(1,peak*22);c.fillRect(x,(24-h)/2,1,h)}}
function download(name,text,type='text/plain'){const url=URL.createObjectURL(new Blob([text],{type}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function srt(){const time=n=>{let ms=Math.round(n/fps()*1000),h=Math.floor(ms/3600000);ms%=3600000;const m=Math.floor(ms/60000);ms%=60000;const s=Math.floor(ms/1000);return`${String(h).padStart(2,'0')}:${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')},${String(ms%1000).padStart(3,'0')}`};return project.captions.map((c,i)=>`${i+1}\n${time(c.start)} --> ${time(c.end)}\n${c.text}`).join('\n\n')+'\n'}
function drawLayers(){const names={video:'视频画面',audio:'旁白',captions:'字幕',graphics:'解释图卡',labels:'来源与演绎标注'};$('#layers').innerHTML=Object.entries(names).map(([k,name])=>`<div class="layer"><input type="checkbox" data-layer="${k}" ${project.layers[k]?'checked':''} aria-label="${name}"><label>${name}</label><button data-solo="${k}">${solo===k?'恢复':'独看'}</button></div>`).join('');$$('[data-layer]').forEach(x=>x.onchange=()=>change(()=>{project.layers[x.dataset.layer]=x.checked},false));$$('[data-solo]').forEach(x=>x.onclick=()=>{solo=solo===x.dataset.solo?null:x.dataset.solo;audio.muted=!enabled('audio');drawLayers();renderAt(frame).catch(showError)})}
function drawLists(){
 $('#clipList').innerHTML=project.clips.map((c,i)=>`<div class="clip-row ${i===selectedClip?'selected':''}" draggable="true" data-clip="${i}" data-kind="${c.kind}">${esc(c.name)}<small>${(c.duration/fps()).toFixed(2)} 秒</small></div>`).join('');
 $$('[data-clip]').forEach(el=>{el.onclick=()=>{selectedClip=+el.dataset.clip;tab='clip';drawLists();drawEditor();go(project.clips.slice(0,selectedClip).reduce((n,c)=>n+c.duration,0)).catch(showError)};el.ondragstart=e=>e.dataTransfer.setData('text/plain',el.dataset.clip);el.ondragover=e=>e.preventDefault();el.ondrop=e=>{e.preventDefault();const from=Number(e.dataTransfer.getData('text/plain')),to=+el.dataset.clip;if(Number.isInteger(from)&&from>=0&&from<project.clips.length)change(()=>{const [c]=project.clips.splice(from,1);project.clips.splice(to,0,c);selectedClip=to})}})
}
function drawTimeline(){const duration=total();$('#scrubber').max=duration-1;$('#videoTrack').innerHTML=project.clips.map((c,i)=>`<button data-tclip="${i}" data-kind="${c.kind}" style="flex:${c.duration}" title="${esc(c.name)}">${esc(c.name)}</button>`).join('');let a=0;$$('[data-tclip]').forEach(el=>{const at=a;a+=project.clips[+el.dataset.tclip].duration;el.onclick=()=>{selectedClip=+el.dataset.tclip;tab='clip';drawLists();drawEditor();go(at).catch(showError)}});$('#captionTrack').innerHTML=project.captions.map((c,i)=>`<button data-tcue="${i}" style="left:${100*c.start/duration}%;width:${100*(c.end-c.start)/duration}%" title="${esc(c.text)}"></button>`).join('');$$('[data-tcue]').forEach(el=>el.onclick=()=>selectCue(+el.dataset.tcue));let graphStart=0;$('#graphicTrack').innerHTML=project.clips.map(c=>{const at=graphStart;graphStart+=c.duration;return c.kind==='graphic'?`<button data-kind="graphic" style="left:${100*at/duration}%;width:${100*c.duration/duration}%" title="${esc(c.name)}">${esc(c.name)}</button>`:''}).join('')}
function field(label,id,value,type='text',extra=''){extra=extra.replaceAll('step="0.042"','step="'+(1/fps())+'"').replaceAll('min="0.042"','min="'+(1/fps())+'"');return`<label class="field"><span>${label}</span><input id="${id}" type="${type}" value="${esc(value)}" ${extra}></label>`}
function bind(id,fn,event='change'){const el=$('#'+id);if(el)el.addEventListener(event,()=>{try{fn(el)}catch(e){showError(e)}})}
function mark(fn){checkpoint();fn();dirtyState();drawTimeline();$$('[data-cue]').forEach(el=>{const c=project.captions.find(c=>c.id===el.dataset.cue);if(c)el.innerHTML=`<small>${stamp(c.start)} → ${stamp(c.end)}</small>${esc(c.text)}`});renderAt(frame).catch(showError)}
function selectCue(i){selectedCaption=i;tab='captions';drawEditor();go(project.captions[i].start).catch(showError)}
function drawEditor(){
 $$('#tabs button').forEach(b=>b.classList.toggle('active',b.dataset.tab===tab));const ed=$('#editor');
 if(tab==='captions'){
  selectedCaption=Math.min(selectedCaption,project.captions.length-1);const c=project.captions[selectedCaption];
  ed.innerHTML=(c?`<label class="field"><span>字幕 ${selectedCaption+1} / ${project.captions.length}</span><textarea id="cueText">${esc(c.text)}</textarea></label><div class="two">${field('开始 / 秒','cueStart',(c.start/fps()).toFixed(3),'number','step="0.042" min="0"')}${field('结束 / 秒','cueEnd',(c.end/fps()).toFixed(3),'number','step="0.042" min="0"')}</div><div class="actions"><button id="split">拆分</button><button id="merge">合并下一条</button><button id="deleteCue">删除</button></div>`:'')+`<button id="addCue">＋ 添加字幕</button><div class="actions"><button id="downloadSrt">导出 SRT</button><button id="downloadCaptions">导出字幕数据</button></div><details><summary>字幕样式</summary><div class="two">${field('字号','captionSize',project.captionStyle.size,'number')}${field('垂直位置','captionY',project.captionStyle.y,'number')}${field('视频字幕颜色','captionColor',project.captionStyle.color,'color')}${field('图卡字幕颜色','graphicColor',project.captionStyle.graphicColor,'color')}</div></details><p class="help">按语义拆短句 优先单行<br>姓名、数字与单位保持完整</p><div class="cue-list">${project.captions.map((x,i)=>`<div class="cue ${i===selectedCaption?'selected':''}" data-cue="${x.id}" data-cuei="${i}"><small>${stamp(x.start)} → ${stamp(x.end)}</small>${esc(x.text)}</div>`).join('')}</div>`;
  $('#downloadSrt').onclick=()=>download('字幕.srt',srt());$('#downloadCaptions').onclick=()=>download('captions.json',JSON.stringify(project.captions,null,2),'application/json');
  if(c){bind('cueText',el=>mark(()=>c.text=el.value),'input');bind('cueStart',el=>mark(()=>c.start=Math.round(+el.value*fps())));bind('cueEnd',el=>mark(()=>c.end=Math.round(+el.value*fps())));
  $('#split').onclick=()=>{const pos=$('#cueText').selectionStart;if(pos<=0||pos>=c.text.length)return showError(Error('请先把光标放到要拆分的位置'));const at=frame>c.start&&frame<c.end?frame:Math.round(c.start+(c.end-c.start)*pos/c.text.length);change(()=>{const next={id:'C'+Date.now(),text:c.text.slice(pos).trim(),start:at,end:c.end};c.text=c.text.slice(0,pos).trim();c.end=at;project.captions.splice(selectedCaption+1,0,next)})};
  $('#merge').onclick=()=>{const next=project.captions[selectedCaption+1];if(next)change(()=>{c.text+=' '+next.text;c.end=next.end;project.captions.splice(selectedCaption+1,1)})};$('#deleteCue').onclick=()=>change(()=>project.captions.splice(selectedCaption,1));}
  $('#addCue').onclick=()=>change(()=>{const next=project.captions.find(c=>c.start>frame),previous=project.captions.filter(c=>c.end<=frame).at(-1);if(project.captions.some(c=>frame>=c.start&&frame<c.end))throw Error('请先定位到没有字幕的区间');const end=Math.min(frame+2*fps(),next?.start??total());project.captions.push({id:'C'+Date.now(),text:'新字幕',start:frame,end});project.captions.sort((a,b)=>a.start-b.start);selectedCaption=project.captions.findIndex(c=>c.start===frame)});
  for(const [id,key] of [['captionSize','size'],['captionY','y'],['captionColor','color'],['graphicColor','graphicColor']])bind(id,el=>mark(()=>project.captionStyle[key]=el.type==='color'?el.value:+el.value));
  $$('[data-cuei]').forEach(x=>x.onclick=()=>selectCue(+x.dataset.cuei));
 }else if(tab==='clip'){
  const c=project.clips[selectedClip];ed.innerHTML=field('镜头名称','clipName',c.name)+`<div class="two">${field('素材入点 / 秒','clipIn',(c.inFrame/fps()).toFixed(3),'number','min="0" step="0.042"')}${field('使用时长 / 秒','clipDuration',(c.duration/fps()).toFixed(3),'number','min="0.042" step="0.042"')}</div>`+(c.kind==='graphic'?'<p class="help">文字和卡片在「图卡」中独立编辑</p>':`<label class="field"><span>视频素材</span><select id="clipAsset">${Object.entries(project.assets).map(([k,v])=>`<option value="${esc(k)}" ${k===c.asset?'selected':''}>${esc(v.path.split('/').at(-1))}</option>`).join('')}</select></label><p class="help">视频素材原声关闭<br>讲解统一使用独立旁白</p>`)+`<div class="actions"><button id="clipUp">前移</button><button id="clipDown">后移</button></div><p class="help">镜头总时长 ${(total()/fps()).toFixed(3)} 秒<br>旁白时长 ${project.narration.duration.toFixed(3)} 秒</p>`;
  bind('clipName',el=>change(()=>c.name=el.value));bind('clipIn',el=>change(()=>c.inFrame=Math.round(+el.value*fps())));bind('clipDuration',el=>change(()=>c.duration=Math.max(1,Math.round(+el.value*fps()))));bind('clipAsset',el=>change(()=>{c.asset=el.value;c.inFrame=0}));
  function move(d){const n=selectedClip+d;if(n<0||n>=project.clips.length)return;change(()=>{[project.clips[n],project.clips[selectedClip]]=[project.clips[selectedClip],project.clips[n]];selectedClip=n})}$('#clipUp').onclick=()=>move(-1);$('#clipDown').onclick=()=>move(1);
 }else if(tab==='graphics'){
  const gs=project.graphics;selectedGraphic=Math.min(selectedGraphic,gs.length-1);const g=gs[selectedGraphic];
  ed.innerHTML=`<label class="field"><span>图卡文字对象</span><select id="graphicSelect">${gs.map((x,i)=>`<option value="${i}" ${i===selectedGraphic?'selected':''}>${esc(x.text)}</option>`).join('')}</select></label>`+(g?`<label class="field"><span>文字</span><textarea id="graphicText">${esc(g.text)}</textarea></label><div class="two">${field('横向位置','gx',g.x,'number')}${field('纵向位置','gy',g.y,'number')}${field('字号','gsize',g.size,'number')}${field('颜色','gcolor',g.color,'color')}${field('镜头内出现 / 秒','gat',(g.at/fps()).toFixed(3),'number','step="0.042"')}${field('镜头内结束 / 秒','guntil',g.until==null?'':(g.until/fps()).toFixed(3),'number','step="0.042"')}</div><p class="help">位置按 1344 × 768 画布计算<br>结束留空表示持续到镜头结束</p>`:'');
  if(g?.role==='card'){ed.insertAdjacentHTML('beforeend','<button id="fitCard">按文字收紧卡片</button><p class="help">保留卡片中心，可撤销；应用后检查与相邻元素的间距。</p>');$('#fitCard').onclick=()=>{const fit=FrontierAudit.fit(ctx,g);if(fit.w>1264)return showError(Error('文字过长，请先缩短内容或减小字号'));change(()=>{const cx=g.x+g.w/2,cy=g.y+g.h/2;g.w=fit.w;g.h=fit.h;g.x=Math.max(40,Math.min(1304-g.w,cx-g.w/2));g.y=Math.max(40,Math.min(728-g.h,cy-g.h/2))});checkLayout()}}
  bind('graphicSelect',el=>{selectedGraphic=+el.value;const g=gs[selectedGraphic];let s=0;for(const c of project.clips){if(c.id===g.clip)break;s+=c.duration}go(s+g.at).catch(showError);drawEditor()});if(g){bind('graphicText',el=>mark(()=>{g.text=el.value;const option=$('#graphicSelect')?.options[selectedGraphic];if(option)option.textContent=g.text}),'input');for(const key of ['x','y','size','color'])bind('g'+key,el=>mark(()=>g[key]=key==='color'?el.value:+el.value));bind('gat',el=>mark(()=>g.at=Math.round(+el.value*fps())));bind('guntil',el=>mark(()=>g.until=el.value===''?null:Math.round(+el.value*fps())))}
 }else if(tab==='audio'){
  ed.innerHTML=`<p>旁白 · ${esc(project.narration.voice)}</p><p class="help">${esc(project.narration.path.split('/').at(-1))}<br>${project.narration.duration.toFixed(3)} 秒</p>${field('播放音量','audioVolume',project.narration.volume,'number','step="0.05" min="0" max="1"')}<button id="audioOnly">只听旁白</button><label class="upload">替换旁白 WAV<input id="audioUpload" type="file" accept="audio/wav" hidden></label><p class="help">更换旁白后需要重新核对字幕与人物口型</p>`;bind('audioVolume',el=>{mark(()=>project.narration.volume=Math.max(0,Math.min(1,+el.value)));audio.volume=project.narration.volume});$('#audioOnly').onclick=()=>{solo=solo==='audio'?null:'audio';drawLayers();play().catch(showError)};$('#audioUpload').onchange=e=>upload(e.target.files[0],'audio').catch(showError);
 }else{
  const l=project.labelStyle;ed.innerHTML=field('原采访来源','sourceLabel',l.source)+field('数字人演绎说明','avatarLabel',l.avatar)+`<div class="two">${field('横向位置','labelX',l.x,'number')}${field('纵向位置','labelY',l.y,'number')}${field('字号','labelSize',l.size,'number')}</div>`;for(const [id,key] of [['sourceLabel','source'],['avatarLabel','avatar'],['labelX','x'],['labelY','y'],['labelSize','size']])bind(id,el=>mark(()=>l[key]=el.type==='number'?+el.value:el.value));
 }
}
let exportBaseline=null,loadedBaseline=null;
function updateAudit(){
 if(renderMode||!project)return;
 const match=exportBaseline?.available&&FrontierAudit.equal(FrontierAudit.content(project),FrontierAudit.content(exportBaseline.project));
 const clean=match&&exportBaseline.rendererMatches;
 $('#versionSummary').textContent=clean?'与上次导出一致':'有待核对内容';
 $('#versionStatus').textContent=!exportBaseline?'导出版本读取中':!exportBaseline.available?'尚无已完成的导出':clean?`当前内容与导出版本 ${exportBaseline.revision} 一致`:`当前版本 ${project.revision}${dirty?'（含未保存修改）':''}，上次导出版本 ${exportBaseline.revision}。${!match?'预览有未导出的修改。':''}${!exportBaseline.rendererMatches?'排版程序已更新或旧版未记录，导出画面需重新核对。':''}`;
 const changes=FrontierAudit.impact(exportBaseline?.project||loadedBaseline,project);
 $('#impactList').innerHTML=changes.map(x=>`<li>${esc(x)}</li>`).join('')||'<li>没有检测到内容差异</li>';
}
async function refreshExportBaseline(){if(renderMode)return;try{const r=await fetch('/api/export-baseline');if(!r.ok)throw Error();exportBaseline=await r.json();updateAudit()}catch(e){$('#versionStatus').textContent='无法读取导出版本，请检查工作台服务';}}
function checkLayout(){const issues=FrontierAudit.layout(project,ctx);$('#layoutIssues').innerHTML=issues.length?issues.map(x=>`<li>${esc(x.clip)} · ${esc(x.id)}：${esc(x.type)}</li>`).join(''):'<li>未发现越界、遮挡或明显留白问题；仍需目视审片</li>';return issues;}

async function save(){const r=await fetch('/api/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(project)});const j=await r.json();if(!r.ok)throw Error(j.error);project.revision=j.revision;dirty=false;$('#saveStatus').textContent='已保存';updateAudit();return j}
async function upload(file,kind){if(!file)return;pause();const r=await fetch('/api/upload?kind='+kind,{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file});const a=await r.json();if(!r.ok)throw Error(a.error);change(()=>{if(kind==='audio'){project.narration.path=a.path;project.narration.duration=a.duration;project.narration.review='needs_alignment';audio.src=a.path;drawWaveform().catch(showError)}else{project.assets[a.id]=a;project.clips[selectedClip].asset=a.id;project.clips[selectedClip].kind='source';project.clips[selectedClip].inFrame=0}})}
let jobTimer=null;
async function showDelivery(){
 const r=await fetch('/api/delivery');const d=await r.json();const el=$('#deliveryStatus');
 el.textContent='';if(!d.available){el.textContent='尚无成片';return}
 const a=document.createElement('a');a.href='/api/delivery/video';a.target='_blank';a.textContent='打开最新成片';el.append(a,document.createElement('br'));
 const detail=document.createElement('small');detail.textContent=`${d.name} · ${d.date} · ${d.checkLabel}`;el.append(detail);
}
function watchJob(job){
 if(jobTimer)clearInterval(jobTimer);
 const update=async()=>{try{const r=await fetch('/api/jobs/'+job.id);const j=await r.json();if(!r.ok)throw Error(j.error);
 const active=['rendering','checking','delivering'].includes(j.status);$('#export').disabled=active;
 const names={rendering:'导出中',checking:'检查中',delivering:'整理成片',complete:'导出完成',failed:'导出失败',interrupted:'导出已中断'};
 $('#exportStatus').textContent=(names[j.status]||j.status)+(j.status==='rendering'?` ${j.progress}%`:'')+(j.error?' · '+j.error:'');
 if(!active){if(jobTimer)clearInterval(jobTimer);jobTimer=null;await refreshExportBaseline();await showDelivery()}
 }catch(e){$('#exportStatus').textContent='连接中断，恢复后继续查询'}};
 update();jobTimer=setInterval(update,2000);
}
async function exportPreview(){pause();clearError();if(solo)throw Error('请先退出图层独看 再导出当前工程');if(dirty)await save();const r=await fetch('/api/export',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}),job=await r.json();if(!r.ok)throw Error(job.error);watchJob(job)}
async function restoreExport(){await showDelivery();const r=await fetch('/api/jobs');const jobs=await r.json();if(jobs.length)watchJob(jobs[0])}
async function load(){
 const path=renderMode||'/api/project';if(renderMode&&!/^exports\/[a-f0-9]+\/project\.json$/.test(renderMode))throw Error('无效的导出工程');project=await(await fetch(path)).json();$('#seekTime').step=1/fps();canvas.width=project.width;canvas.height=project.height;canvas.style.aspectRatio=project.width+'/'+project.height;if(renderMode){document.querySelector('.stage').style.width=project.width+'px';document.querySelector('.stage').style.height=project.height+'px';canvas.style.width=project.width+'px';canvas.style.height=project.height+'px'}document.querySelector('.project-title small').textContent=`视频工作台 · ${project.width} × ${project.height} / ${project.fps} fps`;window.project=project;document.title=project.title+' · 视频工作台';$('#title').textContent=project.title;$('#qualityNote').textContent='视频审片';audio.src=project.narration.path;audio.volume=project.narration.volume;for(const c of project.clips)if(c.asset)getVideo(c.asset);
 drawLayers();drawTimeline();drawLists();drawEditor();if(!renderMode)await drawWaveform();$('#saveStatus').textContent='已保存';$('#undo').disabled=true;await document.fonts.ready;await renderAt(0);window.workbench={getProject:()=>copy(project),renderAt,go,save,pause,play,getFrame:()=>frame,validate:()=>({videoMuted:[...videos.values()].every(v=>v.muted),layers:copy(project.layers),duration:total()}),replaceProject:async p=>{pause();project=copy(p);window.project=project;audio.src=project.narration.path;drawLayers();drawTimeline();drawLists();drawEditor();await renderAt(frame)},canvas};loadedBaseline=copy(project);if(!renderMode){$('#checkLayout').onclick=checkLayout;await refreshExportBaseline();await restoreExport()}window.workbench.audit=()=>({layout:FrontierAudit.layout(project,ctx),impact:FrontierAudit.impact(exportBaseline?.project||loadedBaseline,project)});window.workbenchReady=true;
}
$('#play').onclick=()=>play().catch(showError);$('#back').onclick=()=>go(frame-1).catch(showError);$('#next').onclick=()=>go(frame+1).catch(showError);$('#seek').onclick=()=>go(+$('#seekTime').value*fps()).catch(showError);$('#scrubber').oninput=e=>go(+e.target.value).catch(showError);$('#save').onclick=()=>save().catch(showError);$('#export').onclick=()=>exportPreview().catch(showError);$('#videoUpload').onchange=e=>upload(e.target.files[0],'video').catch(showError);$$('#tabs button').forEach(b=>b.onclick=()=>{tab=b.dataset.tab;drawEditor()});$('#undo').onclick=()=>{if(!history.length)return;pause();const revision=project.revision;project=history.pop();project.revision=revision;window.project=project;dirtyState();drawLayers();drawLists();drawTimeline();drawEditor();renderAt(frame).catch(showError);$('#undo').disabled=!history.length};
window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=''}});window.addEventListener('keydown',e=>{const editing=['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName);if((e.ctrlKey||e.metaKey)&&e.key==='s'){e.preventDefault();save().catch(showError)}else if((e.ctrlKey||e.metaKey)&&e.key==='z'&&!editing){e.preventDefault();$('#undo').click()}else if(!editing&&e.code==='Space'){e.preventDefault();play().catch(showError)}else if(!editing&&['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();go(frame+(e.key==='ArrowRight'?1:-1)).catch(showError)}});
load().catch(showError);
