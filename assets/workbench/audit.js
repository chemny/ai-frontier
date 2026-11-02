/* Shared layout and change inspection; no media mutation or generation. */
(function(root){
const stable=x=>JSON.stringify(sort(x));
function sort(x){if(Array.isArray(x))return x.map(sort);if(x&&typeof x==='object')return Object.fromEntries(Object.keys(x).sort().map(k=>[k,sort(x[k])]));return x}
function content(p){const q=JSON.parse(JSON.stringify(p));for(const k of ['revision','review','title','sources'])delete q[k];return q}
const equal=(a,b)=>stable(a)===stable(b);
function impact(a,b){if(!a)return ['尚无导出基线'];const out=[];
 if(!equal(a.transcript,b.transcript))out.push('口播文字已变：核对配音、对应人物口型、字幕及后续时间轴');
 if(!equal(a.narration,b.narration))out.push('旁白已变：复核声音、人物音频引导、字幕与后续时间轴');
 if(!equal(a.clips,b.clips)||!equal(a.assets,b.assets))out.push('镜头或素材已变：复核切点、素材范围、字幕与总时长');
 if(!equal(a.captions,b.captions)||!equal(a.captionStyle,b.captionStyle))out.push('字幕已变：复核断句、时间与遮挡，通常无需重配音或重生成人物');
 if(!equal(a.graphics,b.graphics)||!equal(a.labelStyle,b.labelStyle))out.push('图卡或标注已变：检查排版，通常仅需重新导出');
 if(['width','height','fps','layers'].some(k=>!equal(a[k],b[k])))out.push('画幅、帧率或图层已变：重新核对全片预览与导出');
 const ids=(before,after)=>[...new Set([...(before||[]),...(after||[])].map(x=>x.id))].filter(id=>!equal((before||[]).find(x=>x.id===id),(after||[]).find(x=>x.id===id)));
 const changedGraphics=ids(a.graphics,b.graphics);if(changedGraphics.length)out.push('涉及图卡：'+changedGraphics.join('、'));
 const changedCues=ids(a.captions,b.captions);if(changedCues.length){const cues=[...(a.captions||[]),...(b.captions||[])].filter(x=>changedCues.includes(x.id));out.push('涉及字幕：'+changedCues.join('、')+'；约 '+(Math.min(...cues.map(x=>x.start))/b.fps).toFixed(2)+'—'+(Math.max(...cues.map(x=>x.end))/b.fps).toFixed(2)+' 秒');}
 const changedClips=ids(a.clips,b.clips);if(changedClips.length)out.push('涉及镜头：'+changedClips.join('、')+'；时长或顺序变化时，从首个变更镜头起复核后续时间轴');
 if(!equal(a.narration,b.narration))out.push('配音影响范围：未提供局部替换映射，保守按全片复核，不自动重新生成');
 return out;
}
function metrics(ctx,g){ctx.font=`${g.size>=35||g.role==='card'?550:400} ${g.size}px "PingFang SC", "Heiti SC", sans-serif`;return ctx.measureText(g.text)}
function rect(ctx,g){const m=metrics(ctx,g);return g.role==='card'?{x:g.x,y:g.y,w:g.w,h:g.h}:{x:g.x,y:g.y-m.actualBoundingBoxAscent,w:m.width,h:m.actualBoundingBoxAscent+m.actualBoundingBoxDescent}}
const contained=(a,b)=>a.x>=b.x&&a.y>=b.y&&a.x+a.w<=b.x+b.w&&a.y+a.h<=b.y+b.h;
const overlaps=(a,b)=>a.x<b.x+b.w&&b.x<a.x+a.w&&a.y<b.y+b.h&&b.y<a.y+a.h;
function layout(p,ctx){const warnings=[];const add=(g,type)=>warnings.push({id:g.id,clip:g.clip,type});let start=0;
 for(const clip of p.clips){const gs=p.graphics.filter(g=>g.clip===clip.id);for(const g of gs){const m=metrics(ctx,g),r=rect(ctx,g);
 if(r.x<0||r.y<0||r.x+r.w>1344||r.y+r.h>768)add(g,'画布越界');
 if(g.role==='card'){
 if(m.width>g.w-79||g.h<g.size+24)add(g,'文字超出卡片可用区域');
 if(g.h>Math.max(110,g.size*3.2)||(g.w<900&&g.w>(m.width+79)*2.5))add(g,'卡片留白偏多，建议检查');
 }
 const from=start+(g.at||0),to=start+(g.until??clip.duration);
 for(const c of p.captions.filter(c=>c.start<to&&c.end>from)){
 const cs=p.captionStyle;ctx.font=`550 ${cs.size}px "PingFang SC", "Heiti SC", sans-serif`;const cm=ctx.measureText(c.text);const w=Math.min(cm.width,cs.maxWidth);
 if(overlaps(r,{x:672-w/2,y:cs.y-cs.size,w,h:cs.size+8})){add(g,'与字幕安全区重叠');break}
 }
 }
 for(let i=0;i<gs.length;i++)for(let j=i+1;j<gs.length;j++){const a=gs[i],b=gs[j];if((a.at||0)<(b.until??clip.duration)&&(b.at||0)<(a.until??clip.duration)&&overlaps(rect(ctx,a),rect(ctx,b))&&!((a.role==='card'&&b.role!=='card'&&contained(rect(ctx,b),rect(ctx,a)))||(b.role==='card'&&a.role!=='card'&&contained(rect(ctx,a),rect(ctx,b)))))add(a,'与图卡 '+b.id+' 重叠');}
 start+=clip.duration;
 }return warnings;
}
function fit(ctx,g){const m=metrics(ctx,g);return {w:Math.ceil(m.width+79),h:Math.max(80,Math.ceil(g.size+48))}}
root.FrontierAudit={stable,content,equal,impact,layout,fit};
})(typeof window==='undefined'?globalThis:window);
