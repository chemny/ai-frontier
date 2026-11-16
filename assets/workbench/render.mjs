import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import crypto from 'node:crypto';
const require=createRequire(import.meta.url);
const root=path.dirname(fileURLToPath(import.meta.url));
let runtime={};try{runtime=JSON.parse(await readFile(path.join(root,'runtime.json'),'utf8'))}catch(e){if(e.code!=='ENOENT')throw e}
let chromium;try{({chromium}=require(process.env.AI_FRONTIER_PLAYWRIGHT_MODULE||runtime.playwrightModule||'playwright'))}catch(e){throw Error('需要已有 Playwright；请在 runtime.json 配置 playwrightModule，不会自动安装')}
const args=Object.fromEntries(process.argv.slice(2).reduce((a,v,i,all)=>i%2===0?[...a,[v.replace(/^--/,''),all[i+1]]]:a,[]));
const job=args.job;
const snapshot=JSON.parse(await readFile(path.join(job,'project.json'),'utf8'));
const frames=snapshot.clips.reduce((n,c)=>n+c.duration,0);
const inventory=JSON.parse(await readFile(path.join(root,'renderer-files.json'),'utf8'));
if(inventory.schema_version!==1||!Array.isArray(inventory.files)||!inventory.files.length||new Set(inventory.files).size!==inventory.files.length||inventory.files.some(n=>typeof n!=='string'||/[\\/]/.test(n)||['.','..','renderer-files.json'].includes(n)))throw Error('Invalid renderer inventory');
async function rendererHashes(){
 const hashes={};
 for(const name of ['renderer-files.json',...inventory.files])hashes[name]=crypto.createHash('sha256').update(await readFile(path.join(root,name))).digest('hex');
 return hashes;
}
const startedRendererHashes=await rendererHashes();
const browser=await chromium.launch({executablePath:process.env.AI_FRONTIER_BROWSER||runtime.browserExecutable||undefined,headless:true,args:['--autoplay-policy=no-user-gesture-required']});
let processVideo;
try{
 const page=await browser.newPage({viewport:{width:snapshot.width,height:snapshot.height},deviceScaleFactor:1});
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 const rel=path.relative(root,job).split(path.sep).join('/')+'/project.json';
 await page.goto(args.url+'/?render='+encodeURIComponent(rel));await page.waitForFunction(()=>window.workbenchReady,{timeout:30000});
 const target=path.join(job,'opening-preview.mp4');
 const wav=path.join(root,snapshot.narration.path);
 processVideo=spawn('ffmpeg',['-nostdin','-v','error','-f','image2pipe','-vcodec','png','-framerate',String(snapshot.fps),'-i','pipe:0','-i',wav,'-map','0:v:0','-map','1:a:0','-vf','format=yuv420p','-c:v','libx264','-crf','18','-preset','medium','-r',String(snapshot.fps),'-video_track_timescale','24000','-af',`volume=${snapshot.layers.audio?snapshot.narration.volume:0},apad`,'-c:a','aac','-b:a','192k','-t',String(frames/snapshot.fps),'-movflags','+faststart',target],{stdio:['pipe','inherit','inherit']});
 const finished=once(processVideo,'close');
 for(let n=0;n<frames;n++){
  const data=await page.evaluate(async n=>{await window.workbench.renderAt(n);return window.workbench.canvas.toDataURL('image/png').split(',')[1]},n);
  if(!processVideo.stdin.write(Buffer.from(data,'base64')))await once(processVideo.stdin,'drain');
  if(n%240===0)console.log('Rendered',n,'/',frames);
 }
 processVideo.stdin.end();const [code]=await finished;if(code)throw Error('FFmpeg export failed '+code);if(errors.length)throw Error(errors.join('\n'));
 const report={frames,fps:snapshot.fps,size:[snapshot.width,snapshot.height],file:target,project_sha256:crypto.createHash('sha256').update(await readFile(path.join(job,'project.json'))).digest('hex'),video_sha256:crypto.createHash('sha256').update(await readFile(target)).digest('hex'),renderer:'same_browser_canvas_as_workbench',status:'preview_pending_perceptual_acceptance',browserErrors:errors};
 report.renderer_hashes=await rendererHashes();
 if(JSON.stringify(startedRendererHashes)!==JSON.stringify(report.renderer_hashes))throw Error('Renderer changed during export; result not accepted');
 await writeFile(path.join(job,'export.json'),JSON.stringify(report,null,2));console.log('Export complete',target);
}finally{if(processVideo&&!processVideo.stdin.destroyed)processVideo.stdin.end();await browser.close()}
