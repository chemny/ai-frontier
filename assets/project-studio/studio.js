const $ = id => document.getElementById(id);
let draftId = new URLSearchParams(location.search).get('id');
let storageKey;
const sections = [
  {fields:[]},
  {fields:[['portrait','人物照片','file','image/*'],['scene','背景','select',['使用照片原背景','选择其他背景']],['background','背景照片','file','image/*']]},
  {fields:[['voice','声音样本','file','audio/*'],['reading','试听文字','textarea']]},
  {fields:[['angle','解读角度','textarea'],['script','口播稿','textarea']]},
  {fields:[]},
  {fields:[['editorNote','剪辑备注','textarea']]},
  {fields:[]}
];
let state;

const selectedFiles = new Map();

function el(tag, text, classes) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (classes) node.className = classes;
  return node;
}

function link(text, url) {
  const node = el('a', text, 'action quiet');
  node.href = url;
  if (url.startsWith('http')) {
    node.target = '_blank';
    node.rel = 'noopener';
  }
  return node;
}

function store() {
  try {
    localStorage.setItem(storageKey, JSON.stringify(state));
    return true;
  } catch {
    $('flow-message').textContent = '草稿未保存，请检查浏览器存储空间。';
    return false;
  }
}

function inputRow([key, label, type, options]) {
  const wrapper = el('div', '', 'flow-field');
  const caption = el('label', label);
  caption.htmlFor = 'input-' + key;
  const input = el(type === 'select' || type === 'textarea' ? type : 'input');
  input.id = caption.htmlFor;
  if (type === 'select') {
    input.append(...options.map(text => el('option', text)));
  } else if (type === 'textarea') {
    input.rows = key === 'script' ? 10 : 3;
  } else {
    input.type = type;
    if (type === 'file') input.accept = options;
    if (type === 'number') { input.min = '0'; input.step = '0.01'; }
  }
  wrapper.append(caption, input);
  if (type === 'file') {
    const preview = el('div', '', 'flow-file');
    const show = () => {
      preview.replaceChildren();
      const saved = selectedFiles.get(key);
      if (!saved) {
        if (state.values[key]) preview.append(el('p', '曾选择：' + state.values[key] + '。重新打开后可重新选取文件。', 'meta'));
        return;
      }
      preview.append(el('p', saved.name, 'meta'));
      const tag = options.startsWith('image') ? 'img' : options.startsWith('audio') ? 'audio' : 'video';
      const media = el(tag);
      media.src = saved.url;
      if (tag === 'img') media.alt = label + '预览';
      else { media.controls = true; media.preload = 'metadata'; }
      preview.append(media);
    };
    input.onchange = () => {
      const file = input.files[0];
      if (!file) return;
      const old = selectedFiles.get(key);
      if (old) URL.revokeObjectURL(old.url);
      selectedFiles.set(key, {name:file.name, url:URL.createObjectURL(file)});
      state.values[key] = file.name;
      show();
    };
    wrapper.append(preview);
    show();
  } else {
    if (state.values[key] !== undefined) input.value = state.values[key];
    else if (type === 'select') state.values[key] = input.value;
    input.oninput = () => { state.values[key] = input.value; updateFields(); };
  }
  wrapper.dataset.field = key;
  return wrapper;
}

function updateFields() {
  const states = {
    background: state.values.scene === '选择其他背景',
    source: state.values.sourceType === '视频网址',
    sourceFile: state.values.sourceType === '本地视频',
  };
  for (const [key, visible] of Object.entries(states)) {
    const field = document.querySelector('[data-field="' + key + '"]');
    if (field) field.hidden = !visible;
  }
}

function go(step) {
  state.step = step;
  const saved = store();
  renderProject();
  if (!saved) $('flow-message').textContent = '草稿未保存，请检查浏览器存储空间。';
}

$('flow-form').onsubmit = event => event.preventDefault();
$('back').onclick = () => go(state.step - 1);
$('save-flow').onclick = () => {
  if (store()) $('flow-message').textContent = '草稿已保存。';
};
$('library-link').onclick = event => {
  if (state && !store()) event.preventDefault();
};

async function get(url) {
  const response = await fetch(url);
  if (!response.ok) throw Error('工作台资料暂不可用，请刷新重试。');
  return response.json();
}

const names = ['导入采访','主播形象','主播声音','编辑口播','旁白与画面','剪辑预览','成片验收'];
const url = id => '/studio?id='+encodeURIComponent(id);
const savedKey = id => 'frontier-project:'+id;
let projectData;
let poll;
let lastStatus;
const endpoint = () => '/api/import/'+draftId;
async function refreshImport(){
  clearTimeout(poll);
  try{
    const info=await get(endpoint());
    if(JSON.stringify(info)!==JSON.stringify(lastStatus)){
      lastStatus=info;
      if(state.step===0) displayImport(info);
      $('steps').firstChild.firstChild.textContent=info.stage==='已完成'?'✓':'1';
    }
    if(info.busy) poll=setTimeout(refreshImport,2000);
  }catch(error){
    $('flow-message').textContent=error.message;
  }
}
async function beginImport(file){
  $('flow-message').textContent=file?'正在保存本地视频…':'正在启动导入…';
  const response=await fetch(endpoint()+(file?'/upload':''),{method:'POST',body:file||null});
  $('flow-message').textContent=response.ok?'':'导入请求失败，请检查素材后重试';
  await refreshImport();
}
function displayImport(info){
  const box=$('prototype-output');
  box.replaceChildren(el('h3',info.title||projectData.title));
  if(projectData.source) box.append(link('查看原网址 ↗',projectData.source));
  const seconds=Math.round(info.duration||0);
  box.append(el('p',[info.channel,seconds?Math.floor(seconds/60)+' 分 '+seconds%60+' 秒':'',info.stage,info.error].filter(Boolean).join(' · ')));
  if(info.video){
    const video=el('video');
    video.controls=true;
    video.preload='metadata';
    video.src=endpoint()+'/source.mp4';
    video.style.width='100%';
    if(info.cover) video.poster=endpoint()+'/source.jpg';
    box.append(video);
  }else if(info.cover){
    const cover=el('img');
    cover.src=endpoint()+'/source.jpg';
    cover.alt='原片封面';
    box.append(cover);
  }
  if(!info.video && projectData.source && /^[-a-zA-Z0-9_]{11}$/.test(info.id||'') && /youtu/.test(new URL(projectData.source).hostname)){
    const play=el('button','在线播放原访谈');
    play.onclick=()=>{
      const frame=el('iframe');
      frame.title=info.title;
      frame.src='https://www.youtube-nocookie.com/embed/'+info.id;
      frame.style='width:100%;aspect-ratio:16/9;border:0';
      frame.allowFullscreen=true;
      box.querySelector('img')?.remove();
      play.replaceWith(frame);
    };
    box.append(play);
  }
  if(!info.busy && info.stage!=='已完成'){
    if(!info.video){
      box.append(el('p',projectData.source?'补入同一访谈的本地原片':'选择本地视频'));
      const input=el('input');
      input.type='file';
      input.accept='video/*';
      input.onchange=()=>input.files[0] && beginImport(input.files[0]);
      box.append(input);
    }
    if(projectData.source || info.uploaded || info.video){
      const retry=el('button','继续导入');
      retry.onclick=()=>beginImport();
      box.append(retry);
    }
  }
  if(info.lines){
    const details=el('details');
    const pre=el('pre');
    details.append(el('summary','带时码逐字稿 · '+info.method+' · '+info.lines+' 行'),pre);
    details.ontoggle=async()=>{
      if(!details.open || pre.textContent) return;
      const result=await fetch(endpoint()+'/transcript.txt');
      pre.textContent=result.ok?await result.text():'逐字稿读取失败';
    };
    box.append(details);
  }else box.append(el('p','逐字稿 · 待制作'));
}
function renderProject(){
  const index=state.step;
  $('progress').textContent='制作步骤';
  $('steps').replaceChildren(...names.map((name,n)=>{
    const button=el('button');
    button.append(el('span',n===0 && lastStatus?.stage==='已完成'?'✓':String(n+1)),el('span',name));
    if(n===index) button.setAttribute('aria-current','step');
    button.onclick=()=>go(n);
    return button;
  }));
  $('step-title').textContent=names[index];
  $('description').textContent=['原片与逐字稿','人物照片与场景','声音样本与试听文字','本期口播草稿','整期旁白、人物出镜、采访剪辑和解释图','HyperFrames 时间轴','最终视频与验收报告'][index];
  const fields=sections[index].fields.filter(([key])=>['portrait','scene','background','voice','reading','angle','script','editorNote'].includes(key));
  $('flow-form').replaceChildren(...fields.map(inputRow));
  updateFields();
  $('flow-message').textContent='';
  const pending=index===4?['整期旁白','人物出镜','采访剪辑','解释图']:['本期结果'];
  $('prototype-output').replaceChildren(...pending.map(label=>el('p',label+' · 待制作')));
  if(index===0){
    $('prototype-output').replaceChildren();
    if(lastStatus) displayImport(lastStatus);
    refreshImport();
  }
  $('back').disabled=index===0;
  $('continue').textContent=index===6?'返回项目列表':'下一步 →';
  $('continue').onclick=()=>index===6?location.assign('/studio'):go(index+1);
}

function saveDraft(){
  if(state) $('saved').textContent=store()?'已保存到本机浏览器':'保存失败';
}
$('flow-form').addEventListener('input',saveDraft);
$('flow-form').addEventListener('change',saveDraft);
new MutationObserver(saveDraft).observe($('prototype-output'),{childList:true});
let localMode=false;
let lookup=0;
let timer;
function suggest(title,message){
  $('hint').textContent=message;
  $('suggestion').value=title.slice(0,100);
  $('name-field').hidden=false;
  $('submit-project').disabled=false;
}
function inspectSource(){
  clearTimeout(timer);
  const revision=++lookup;
  $('error').textContent='';
  $('hint').textContent='';
  $('name-field').hidden=true;
  $('submit-project').disabled=true;
  if(localMode){
    const file=$('local-video').files[0];
    if(file) suggest(file.name.replace(/\.[^.]+$/,'') || '本地视频','已按文件名命名');
    return;
  }
  const source=$('address').value.trim();
  if(!source) return;
  let parsed;
  try{parsed=new URL(source)}catch{}
  if(!parsed || !['http:','https:'].includes(parsed.protocol)){
    $('hint').textContent='请粘贴完整的视频网址';
    return;
  }
  $('hint').textContent='正在读取视频标题…';
  timer=setTimeout(async()=>{
    let title='';
    try{
      const response=await fetch('/api/title',{method:'POST',body:JSON.stringify({source}),signal:AbortSignal.timeout(8000)});
      if(response.ok) title=(await response.json()).title;
    }catch{}
    if(revision!==lookup) return;
    if(title) suggest(title,'已读取视频标题');
    else suggest(parsed.hostname+' 访谈','暂时无法读取标题，已用网站名暂定，可直接创建或修改名称。');
  },350);
}
$('address').oninput=inspectSource;
$('local-video').onchange=inspectSource;
$('switch-source').onclick=()=>{
  localMode=!localMode;
  $('web-field').hidden=localMode;
  $('address').disabled=localMode;
  $('local-field').hidden=!localMode;
  $('switch-source').textContent=localMode?'改用视频网址':'或选择本地视频';
  inspectSource();
};
$('create').onsubmit=async event=>{
  event.preventDefault();
  if($('submit-project').disabled) return;
  const data={importSource:true,title:$('suggestion').value.trim(),source:localMode?'':$('address').value.trim()};
  if(!data.title) return $('error').textContent='请输入项目名称';
  const file=localMode && $('local-video').files[0];
  $('submit-project').disabled=true;
  try{
    const result=await fetch('/api/projects',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
    const project=await result.json();
    if(!result.ok) throw Error(project.error);
    if(file){
      $('error').textContent='正在保存本地视频…';
      await fetch('/api/import/'+project.id+'/upload',{method:'POST',body:file});
    }
    location.assign(url(project.id));
  }catch(error){$('error').textContent=error.message;$('submit-project').disabled=false}
};
async function start(){
  const list=await get('/api/projects');
  if(!draftId){
    if(!list.drafts.length) $('rows').append(el('p','暂无项目'));
    for(const project of list.drafts){
      const progress=JSON.parse(localStorage.getItem(savedKey(project.id))||'null');
      const row=link('',url(project.id));
      row.className='row';
      const cover=el('span',project.title[0],'tile');
      const info=el('div');
      const status=(await get('/api/import/'+project.id)).stage;
      info.append(el('strong',project.title),el('small',status));
      row.append(cover,info,el('span',progress?'继续制作 →':'打开项目 →'));
      $('rows').append(row);
    }
    return;
  }
  const draft=list.drafts.find(item=>item.id===draftId);
  if(!draft) throw Error('项目不存在，请返回项目列表');
  projectData=draft;
  storageKey=savedKey(draftId);

  state=JSON.parse(localStorage.getItem(storageKey)||'null')||{step:0,checked:[],values:{
    source:draft.source,reading:'大家好，这里是 AI 最前沿。'
  }};
  $('library').hidden=true;
  $('editor').hidden=false;
  $('library-link').hidden=false;
  $('project-title').textContent=draft.title;
  $('project-mode').textContent='当前项目';
  renderProject();
}
window.addEventListener('pageshow',event=>{if(event.persisted) location.reload()});
start().catch(error=>$('project-mode').textContent=error.message);
