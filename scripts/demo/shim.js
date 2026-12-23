// Simulated backend for the public demo. Nothing runs and nothing leaves the browser.
// scripts/build_demo.py inlines this file into docs/index.html next to fixture.json.
(()=>{
'use strict';
const state=__FIXTURE__;
try{localStorage.length}catch(e){Object.defineProperty(window,'localStorage',{value:{}})}

// Dates move with the visitor's clock, so "completed today" stays true.
const delta=Date.now()-Date.parse(state.recorded);
const shift=value=>{
  if(typeof value==='string'&&/^\d{4}-\d\d-\d\dT/.test(value))return new Date(Date.parse(value)+delta).toISOString();
  if(value&&typeof value==='object')for(const key of Object.keys(value))value[key]=shift(value[key]);
  return value;
};
shift(state.board);shift(state.web);

const board=state.board,web=state.web,desktop=state.desktop;
const now=()=>new Date().toISOString();
const id=()=>Array.from(crypto.getRandomValues(new Uint8Array(5)),b=>b.toString(16).padStart(2,'0')).join('');
const copy=value=>JSON.parse(JSON.stringify(value));
const need=(ok,message)=>{if(!ok)throw Error(message)};
const blocked=()=>{throw Error('En la demostración esta acción no está disponible. Funciona al instalar Orchestra.')};
let revision=0;

const project=key=>{const p=board.projects.find(x=>x.id===key);need(p,'Proyecto no disponible');return p};
const task=(p,key)=>{const t=p.tasks.find(x=>x.id===key);need(t,'Tarea no disponible');return t};

function derive(p){
  const done=new Set(p.tasks.filter(t=>t.status==='DONE').map(t=>t.id));
  for(const t of p.tasks){
    t.waiting=t.depends.filter(d=>!done.has(d));
    t.ready=t.status==='PENDING'&&!t.waiting.length&&(!t.gate||t.gate.approved);
    t.wave=t.status==='DRAFT'?null:t.wave||1+Math.max(0,...t.depends.map(d=>p.tasks.find(x=>x.id===d)?.wave||0));
  }
  p.rev='demo-'+(++revision);
}
function log(p,action,ids){p.events.push({at:now(),action,ids,actor:'demo'})}

function blank(card){
  return {...card,id:'MC-'+id(),status:'DRAFT',attempts:0,route29:null,gate:null,revision:null,affected:[],specName:null,
    closedAt:null,captured:null,specialist:null,profile29:null,contract28:false,model:'sonnet',choice:'auto',issues:[],
    correction:null,delegated:false,extra_reads:[],verification:'',lab_checks:false,proposal:false,worker:null,
    queued:false,priority:false,generated:false,wave:null,ready:false,stale:false,waiting:[],receipt:null};
}

// The demo keeps file contents as the desktop API returns them.
const decode=b64=>new TextDecoder().decode(Uint8Array.from(atob(b64),c=>c.charCodeAt(0)));
const encode=text=>btoa(Array.from(new TextEncoder().encode(text),b=>String.fromCharCode(b)).join(''));
function write(p,path,text){
  const parts=path.split('/'),name=parts.pop();
  let folder='';
  for(const part of parts){
    const rows=desktop['tree '+p.id+' '+folder].rows;
    if(!rows.some(r=>r.name===part))rows.push({name:part,dir:true,size:null});
    folder=folder?folder+'/'+part:part;
    desktop['tree '+p.id+' '+folder]??={rows:[]};
  }
  const rows=desktop['tree '+p.id+' '+folder].rows,size=new TextEncoder().encode(text).length;
  const row=rows.find(r=>r.name===name);
  if(row)row.size=size;else rows.push({name,dir:false,size});
  desktop['file '+p.id+' '+path]={content:encode(text),ext:name.split('.').pop(),text:true};
}

function finish(p,t){
  if(!t.worker||!p.tasks.includes(t))return;
  if(t.worker.phase!=='active')return setTimeout(()=>finish(p,t),1000);
  const files=t.writes.map(path=>{
    const old=desktop['file '+p.id+' '+path];
    const note=(path.endsWith('.py')?'# ':'')+'Cambio simulado para «'+t.title+'».';
    const before=old?decode(old.content):'';
    write(p,path,before+note+'\n');
    const kept=before.split('\n').slice(0,-1).map(line=>' '+line);
    return {path,action:old?'Modificado':'Creado',
      diff:[old?'--- antes/'+path:'--- /dev/null','+++ después/'+path,'@@ simulado @@',...kept,'+'+note]};
  });
  const changes=files.map(f=>({path:f.path,action:f.action}));
  t.status='DONE';t.worker=null;t.closedAt=now();
  t.receipt={task_id:t.id,engine:'claude',requested_model:t.model,usage:{},cost_usd:null,
    summary:'Resultado simulado: la demostración no llama a ningún modelo.',
    checks:t.checks.map(name=>({name,exit_code:0,evidence:'Ejemplo simulado'})),written:t.writes,changes};
  if(files.length){
    t.captured={source:'ejecutor',state:'aplicado',files:changes};
    const key='evidence '+t.id;
    web[key]??={attempts:[]};
    web[key].attempts.push({attempt:t.attempts,captured:true,source:'ejecutor',state:'aplicado',files});
  }
  log(p,'DONE',[t.id]);derive(p);
  for(const next of p.tasks)if(next.queued&&next.ready)start(p,next);
}
function start(p,t){
  need(t.ready,'La tarea todavía espera a otra o a tu aprobación.');
  t.status='RUNNING';t.attempts+=1;t.queued=false;t.receipt=null;t.captured=null;t.closedAt=null;
  t.worker={phase:'active',can_pause:true,reserved_at:Date.now()/1000};
  log(p,'started',[t.id]);derive(p);
  setTimeout(()=>finish(p,t),6000);
}

function mission(cmd){
  const op=cmd.op,ids=cmd.ids||[];
  if(op==='register'){
    const name=cmd.name||cmd.root.split(/[\\/]/).filter(Boolean).pop()||'Proyecto';
    const p={...copy(board.projects[0]),id:id()+id(),name,root:cmd.root,tasks:[],events:[],rules:[],cancelled:[],
      autonomy:'Manual',branch:'main',paused:false,flow:{active:null,message:null,remaining:0},readonly:!!cmd.readonly};
    board.projects.push(p);
    desktop['tree '+p.id+' ']={rows:[]};
    write(p,'README.md','# '+name+'\n\nCarpeta de ejemplo de la demostración.\n');
    desktop['doctor '+p.id]=copy(desktop['doctor '+board.projects[0].id]);
    desktop['agents-list '+p.id]=copy(desktop['agents-list '+board.projects[0].id]);
    derive(p);
    return {project:p.id};
  }
  const everywhere={'pause-all':['paused',true],'resume-all':['paused',false],'freeze-all':['frozen',true],'thaw-all':['frozen',false]}[op];
  if(everywhere){board[everywhere[0]]=everywhere[1];return {}}
  if(op==='stop-all'){board.projects.forEach(p=>{p.paused=true;p.tasks.forEach(t=>{if(t.worker)stop(p,t)});derive(p)});return {}}
  if(op.startsWith('probe-'))blocked();
  const p=project(cmd.project),rows=ids.map(i=>task(p,i));
  if(op==='new'){const t=blank(cmd.card);p.tasks.push(t);log(p,op,[t.id])}
  else if(op==='edit')Object.assign(rows[0],cmd.card);
  else if(op==='approve')rows.forEach(t=>{need(t.status==='DRAFT','La tarea no es un borrador');t.status='PENDING'});
  else if(op==='discard')p.tasks=p.tasks.filter(t=>!ids.includes(t.id));
  else if(op==='retry')rows.forEach(t=>{t.status='PENDING';t.receipt=null;t.closedAt=null});
  else if(op==='launch')rows.forEach(t=>{t.queued=true;derive(p);if(t.ready&&!p.paused&&!board.paused&&!board.frozen)start(p,t)});
  else if(op==='withdraw')rows.forEach(t=>t.queued=false);
  else if(op==='priority')rows.forEach(t=>t.priority=!t.priority);
  else if(op==='suspend')rows.forEach(t=>t.worker.phase='paused');
  else if(op==='continue')rows.forEach(t=>t.worker.phase='active');
  else if(op==='stop')rows.forEach(t=>stop(p,t));
  else if(op==='pause')p.paused=true;
  else if(op==='resume')p.paused=false;
  else if(op==='emergency'){p.paused=true;p.tasks.forEach(t=>{if(t.worker)stop(p,t)})}
  else if(op==='autonomy')p.autonomy=cmd.mode;
  else if(op==='model')rows.forEach(t=>{t.choice=cmd.model;t.model=cmd.model==='auto'?'sonnet':cmd.model});
  else if(op==='gate')rows.forEach(t=>t.gate={...cmd.gate,approved:false,rounds:[]});
  else if(op==='accept-gate')rows.forEach(t=>t.gate.approved=true);
  else if(op==='revision'){
    const source=rows[0],t=blank({title:source.title+' · revisión',agent:source.agent,acceptance:cmd.reason,references:[source.id],
      depends:[source.id],reads:[...source.reads],writes:[...source.writes],checks:[...source.checks]});
    t.revision={parent:source.id,owner:cmd.owner,reason:cmd.reason};p.tasks.push(t);
  }
  else if(op==='unlink')board.projects.splice(board.projects.indexOf(p),1);
  else blocked();
  if(!['new','unlink'].includes(op))log(p,op,ids);
  derive(p);
  return {};
}
function stop(p,t){
  t.worker=null;t.status='FAILED';t.closedAt=now();
  t.receipt={summary:'Ejecución detenida por ti. No se guardó ningún cambio.',checks:[],usage:{}};
}

// Invented branches: the demo has no git behind it. The lanes come from branches.layout().
function demoBranches(p){
  const now=Math.floor(Date.now()/1000);
  const graph={"commits":[{"sha":"unsaved:mejora-buscador","parents":["aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"],"date":0,"author":"","subject":"Cambios sin guardar · 1","head":false,"unsaved":true,"refs":[{"name":"mejora-buscador","kind":"branch","branch":"mejora-buscador","synced":false}],"lane":0,"top":[],"bottom":[[0,0,0]],"below":[[0,0]],"color":0},{"sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","parents":["bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"],"date":900,"author":"Demo","subject":"Primer filtro por fecha","head":false,"unsaved":false,"refs":[{"name":"mejora-buscador","kind":"branch","branch":"mejora-buscador","synced":false}],"lane":0,"top":[[0,0,0]],"bottom":[[0,0,0]],"below":[[0,0]],"color":0},{"sha":"cccccccccccccccccccccccccccccccccccccccc","parents":["eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"],"date":3600,"author":"Demo","subject":"Corrige el acceso con espacios","head":false,"unsaved":false,"refs":[{"name":"origin/arreglo-acceso","kind":"remote","branch":"arreglo-acceso","synced":false}],"lane":1,"top":[[0,0,0]],"bottom":[[0,0,0],[1,1,1]],"below":[[0,0],[1,1]],"color":1},{"sha":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","parents":["dddddddddddddddddddddddddddddddddddddddd"],"date":7200,"author":"Demo","subject":"Prepara el buscador","head":false,"unsaved":false,"refs":[],"lane":0,"top":[[0,0,0],[1,1,1]],"bottom":[[1,1,1],[0,0,0]],"below":[[0,0],[1,1]],"color":0},{"sha":"dddddddddddddddddddddddddddddddddddddddd","parents":["eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"],"date":86400,"author":"Demo","subject":"Versión publicada","head":true,"unsaved":false,"refs":[{"name":"main","kind":"branch","branch":"main","synced":true},{"name":"v1.0","kind":"tag","branch":null,"synced":false}],"lane":0,"top":[[0,0,0],[1,1,1]],"bottom":[[1,1,1],[0,0,0]],"below":[[0,0],[1,1]],"color":0},{"sha":"eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee","parents":[],"date":172800,"author":"Demo","subject":"Primera versión","head":false,"unsaved":false,"refs":[],"lane":0,"top":[[0,0,0],[1,0,1]],"bottom":[],"below":[],"color":0}],"width":2,"limited":false};
  for(const c of graph.commits)c.date=now-c.date;
  const row=(name,age,subject,more)=>({name,sha:'0000000',date:now-age,author:'Demo',subject,current:false,base:false,
    local:true,remote:true,unpushed:0,unpulled:0,ahead:0,behind:0,files:[],file_count:0,folder:null,unsaved:[],unsaved_count:0,cards:null,card_count:0,...more});
  return {base:'main',current:p.branch,graph,hidden:0,has_remote:true,fetched:now,branches:[
    row('main',86400,'Versión publicada',{base:true,current:p.branch==='main'}),
    row('mejora-buscador',900,'Primer filtro por fecha',{remote:false,ahead:2,files:[{status:'M',path:'src/buscar.js'}],file_count:1,
      folder:'/home/demo/proyectos/buscador',unsaved:['src/buscar.test.js'],unsaved_count:1,cards:[{id:'T001',title:'Filtrar por fecha',status:'DONE'}],card_count:1}),
    row('arreglo-acceso',3600,'Corrige el acceso con espacios',{local:false,ahead:1,behind:1,files:[{status:'M',path:'src/acceso.js'}],file_count:1})]};
}
function webAction(cmd){
  const p=project(cmd.project),op=cmd.op;
  if(op==='branches'&&cmd.commit)return {files:[{status:'M',path:'src/buscar.js'}],file_count:1};
  if(op==='branches'||op==='branches-fetch')return demoBranches(p);
  if(op==='evidence'){
    const t=task(p,cmd.task);
    return web['evidence '+t.id]||{attempts:t.attempts?[{attempt:t.attempts,captured:false}]:[]};
  }
  if(op==='changes'){
    const last=web['evidence '+cmd.task]?.attempts.at(-1);
    return {changes:(last?.files||[]).map(f=>({name:f.path,lines:f.diff,cut:false}))};
  }
  if(op==='run'){start(p,task(p,cmd.task));return {started:true}}
  if(op==='wave'){cmd.ids.forEach(i=>start(p,task(p,i)));return {started:true}}
  if(op==='cancel-wave'){p.flow.remaining=0;derive(p);return {}}
  if(op==='files'){
    const query=String(cmd.query||'').toLowerCase();
    return {files:Object.keys(desktop).filter(k=>k.startsWith('file '+p.id+' ')).map(k=>k.slice(p.id.length+6))
      .filter(name=>name.toLowerCase().includes(query))};
  }
  if(op==='route-list')return web['route-list '+p.id]||web['route-list '+board.projects[0].id];
  if(op==='metrics'&&web['metrics '+p.id])return web['metrics '+p.id];
  if(op==='report28'&&web['report28 '+p.id])return web['report28 '+p.id];
  blocked();
}

// Invented folders for the built-in picker: a browser page cannot open your system dialog.
const FOLDERS={'/home/demo':['proyectos','documentos'],'/home/demo/proyectos':['Blog','Inventario','Portal','Tienda'],'/home/demo/documentos':[]};
function folders(value){
  const path=(value||'').replace(/^~/,'/home/demo').replace(/\/+$/,'')||'/home/demo';
  const names=FOLDERS[path]||[];
  need(path in FOLDERS||path.startsWith('/home/demo/'),'En la demostración solo hay carpetas de ejemplo dentro de ~');
  const repo=path.startsWith('/home/demo/proyectos/')?path.split('/').slice(0,5).join('/'):null;
  return {path,parent:path==='/home/demo'?path:path.slice(0,path.lastIndexOf('/')),root:repo,
    rows:names.map(name=>({name,path:path+'/'+name,git:path.endsWith('proyectos')}))};
}
function desktopAction(cmd){
  const op=cmd.op;
  if(op==='pick-folder')return {available:false};
  if(op==='folders')return folders(cmd.path);
  if(op==='metrics')return desktop.metrics;
  const p=project(cmd.project),path=cmd.path||'';
  const found=op==='tree'?desktop['tree '+p.id+' '+path]:op==='file'?desktop['file '+p.id+' '+path]:
    ['doctor','agents-list'].includes(op)?desktop[op+' '+p.id]:null;
  if(!found)blocked();
  return found;
}

function answer(path,body){
  if(path==='/api/mission')return body?mission(body):board;
  if(path==='/api/web')return webAction(body);
  if(path==='/api/desktop')return desktopAction(body);
  if(path==='/api/level0'){
    if(body)Object.assign(state.level0,body,{revision:'demo-'+(++revision),active:true});
    return state.level0;
  }
  blocked();
}
window.fetch=async(url,options={})=>{
  let status=200,result;
  try{result=answer(String(url),options.body?JSON.parse(options.body):null)}
  catch(e){status=409;result={error:e.message}}
  const text=JSON.stringify(result);
  return {ok:status===200,status,text:async()=>text,json:async()=>JSON.parse(text)};
};

// The page writes /mission#project; on a static site only the fragment may change.
const replace=history.replaceState.bind(history);
history.replaceState=(data,title,url)=>{
  const hash=String(url).split('#')[1];
  try{replace(data,title,location.pathname+location.search+(hash?'#'+hash:''))}catch(e){}
};
if(!location.hash)history.replaceState(null,'','#'+board.projects[0].id);
board.projects.forEach(derive);
addEventListener('DOMContentLoaded',()=>{
  document.getElementById('demoReset')?.addEventListener('click',()=>{location.hash='';location.reload()});
});
})();
