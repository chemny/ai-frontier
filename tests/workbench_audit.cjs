const assert=require('assert');require('../assets/workbench/audit.js');const A=global.FrontierAudit;
const base={width:1344,height:768,fps:24,revision:1,clips:[{id:'c',duration:100}],graphics:[],captions:[],captionStyle:{size:40,y:715,maxWidth:1200},narration:{path:'a.wav'},assets:{}};
let count=0;function check(fn){fn();count++}
check(()=>assert(A.equal(A.content(base),A.content({...base,revision:9,review:{ok:true}}))));
check(()=>assert(!A.equal(A.content(base),A.content({...base,narration:{path:'b.wav'}}))));
check(()=>assert(A.impact(base,{...base,narration:{path:'b.wav'}}).some(x=>x.includes('全片'))));
check(()=>assert(A.impact(base,{...base,graphics:[{id:'g',text:'new'}]}).some(x=>x.includes('涉及图卡：g'))));
check(()=>assert(A.impact(base,{...base,captions:[{id:'s',start:24,end:48,text:'hi'}]}).some(x=>x.includes('1.00—2.00'))));
const ctx={measureText:t=>({width:t.length*30,actualBoundingBoxAscent:30,actualBoundingBoxDescent:5})};
const g={id:'g',clip:'c',x:10,y:100,w:300,h:100,role:'card',size:30,text:'你好',at:0};
check(()=>assert(A.layout({...base,graphics:[{...g,x:1300}]},ctx).some(x=>x.type==='画布越界')));
check(()=>assert(A.layout({...base,graphics:[{...g,w:80}]},ctx).some(x=>x.type.includes('超出'))));
check(()=>assert(A.layout({...base,graphics:[g,{...g,id:'g2'}]},ctx).some(x=>x.type.includes('重叠'))));
check(()=>assert(!A.layout({...base,graphics:[{...g,until:20},{...g,id:'g2',at:20}]},ctx).some(x=>x.type.includes('重叠'))));
check(()=>assert(A.layout({...base,graphics:[{...g,y:680,x:600}],captions:[{id:'s',text:'你好',start:0,end:30}]},ctx).some(x=>x.type.includes('字幕'))));
check(()=>assert.deepEqual(A.fit(ctx,g),{w:139,h:80}));
console.log(count+' audit checks passed');
