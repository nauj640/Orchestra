'use strict';
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = fs.readFileSync('global/skills/orquestar/mission.html','utf8');
class Element {
  constructor(tag) { this.tag=tag; this.children=[]; this.value=''; }
  append(...items) { this.children.push(...items); }
  prepend(item) { this.children.unshift(item); }
  add(item) { this.append(item); }
  replaceChildren(...items) { this.children=items; }
  setAttribute(k,v) { this[k]=v; }
  showModal() { this.open=true; }
  close() { this.open=false; }
}
const nodes = Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map(m=>[m[1],new Element(m[1])]));
const ctx = vm.createContext({
  document:{getElementById:id=>nodes[id],createElement:tag=>new Element(tag),body:{}},
  Option:Element,localStorage:{},setInterval(){},setTimeout(){},clearTimeout(){},
  fetch:()=>new Promise(()=>{})
});
const run = s=>vm.runInContext(s,ctx);
run(html.split('<script>')[1].split('</script>')[0]);
const walk = el=>[el,...el.children.flatMap(walk)];
const button = (el,name)=>walk(el).find(b=>b.textContent===name);
const project = name=>({id:name,name,rules:[],events:[],tasks:['DONE','RUNNING'].map((status,i)=>({
  status,id:'T'+i,agent:'implementador',title:'Registro',attempts:1,references:[],waiting:[],worker:null
}))});
ctx.payload={projects:[project('MMO'),project('Sharon')],agents:['implementador','code-reviewer']};
run('data=payload; render()');
assert.equal(nodes.cards.children.length,4);
function select(index) {
  const box=walk(nodes.cards.children[index]).find(n=>n.type==='checkbox');
  box.checked=true;
  box.onchange();
}
select(0); select(2);
assert(!button(nodes.bulk,'Crear tarea con la selección'));
button(nodes.bulk,'Limpiar').onclick();
button(nodes.projects,'MMO · 2').onclick();
select(0); select(1);
assert(button(nodes.bulk,'Crear revisión').disabled);
assert(!button(nodes.cards.children[1],'Revisión independiente'));
assert(!button(nodes.cards.children[1],'Pausar'));
button(nodes.bulk,'Crear tarea con la selección').onclick();
assert.equal(walk(nodes.fields).find(n=>n.name==='references').value,'T0, T1');
assert(walk(nodes.fields).find(n=>n.type==='checkbox').checked);
nodes.modal.close();
ctx.payload.projects[0].tasks[1].status='DONE';
run('render()');
assert(!button(nodes.bulk,'Crear revisión').disabled);
button(nodes.bulk,'Crear revisión').onclick();
assert(walk(nodes.fields).find(n=>n.name==='writes').readOnly);
console.log('Mission Control: selection, QA, references and external reservations OK');
const managed = ctx.payload.projects[0].tasks[1];
managed.status='RUNNING';
managed.worker={phase:'active',can_pause:true};
run('render()');
assert(button(nodes.cards.children[1],'Pausar'));
assert(button(nodes.actions,'Pausar todas las colas'));
assert(!button(nodes.actions,'Pausar proyecto'));
assert(button(nodes.projectOptions,'Pausar proyecto'));
assert(button(nodes.probe,'Prueba 60 s · sin tokens'));
assert(!button(nodes.projectTools,'Prueba 60 s · sin tokens'));
assert(walk(nodes.activity).some(n=>n.textContent==='1 en ejecución'));
ctx.payload.projects[0].flow={active:true,remaining:0};
run('render()');
assert(!button(nodes.projectTools,'Cancelar próximos inicios'));
ctx.payload.projects[0].flow.remaining=1;
run('render()');
assert(button(nodes.projectTools,'Cancelar próximos inicios'));
ctx.payload.projects[0].flow={};
managed.worker.phase='paused';
run('render()');
assert(button(nodes.cards.children[1],'Reanudar'));
assert(button(nodes.cards.children[1],'Detener'));
assert(!button(nodes.cards.children[1],'Revisión independiente'));
managed.worker={phase:'active',can_pause:false};
run('render()');
assert(!button(nodes.cards.children[1],'Pausar'));
assert(button(nodes.cards.children[1],'Detener'));

// Level 0 form: a real field edit and save, plus mode-only global emergency switch.
(async () => {
  const model={id:'ollama',adapter:'ollama',name:'Ollama',model:'qwen',developer:'Alibaba',
    provider_url:'https://ollama.com',model_url:'https://ollama.com/library/qwen2.5-coder',
    api_url:'http://127.0.0.1:11434',privacy_url:'',pricing_url:'',license_url:'',notes:'',
    key_env:'',enabled:true,free_confirmed:false};
  ctx.catalog={revision:'r1',mode:'normal',active:true,models:[model]};
  const requests=[];
  ctx.fetch=async (url, opts)=>{
    requests.push({url,opts});
    if(opts.method==='POST'){
      const data=JSON.parse(opts.body);
      ctx.catalog={...ctx.catalog,...data,revision:'r2',active:true};
    }
    return {ok:true,json:async()=>ctx.catalog};
  };
  await nodes['level0-open'].onclick();
  assert(nodes.level0.open);
  const fields=walk(nodes['level0-list']);
  const source=fields.find(x=>x.tag==='input'&&x.value===model.model_url);
  assert(source);
  source.value='https://example.test/model';source.oninput();
  assert.equal(requests.length,1); // only catalogue read, no model call
  await nodes['level0-save'].onclick();
  assert.equal(JSON.parse(requests[1].opts.body).models[0].model_url,'https://example.test/model');
  await nodes['level0-off'].onclick();
  const off=JSON.parse(requests[2].opts.body);
  assert.equal(off.mode,'off');
  assert(!('models' in off));
  assert.equal(requests.length,3);
  assert(requests.every(x=>x.url==='/api/level0'));
  console.log('Level 0: editable source, save and global mode switch OK');
})().catch(err=>{console.error(err);process.exitCode=1;});
run("project=''; selection.clear(); render()");
nodes.create.onclick();
button(nodes.fields,'MMO').onclick();
assert.equal(walk(nodes.fields).find(n=>n.name==='references').type,'hidden');
assert.equal(walk(nodes.fields).find(n=>n.name==='depends').type,'hidden');
const pick=walk(nodes.fields).find(n=>n.placeholder==='Buscar tarea por título…');
pick.value='registro';
pick.onfocus();
button(nodes.fields,'Registro').onclick();
assert.equal(walk(nodes.fields).find(n=>n.name==='references').value,'T0');
button(nodes.fields,'Registro ×').onclick();
assert.equal(walk(nodes.fields).find(n=>n.name==='references').value,'');
nodes.modal.close();
nodes.chat.onclick();
button(nodes.fields,'Sharon').onclick();
assert(walk(nodes.fields).find(n=>n.name==='command'));
assert(walk(nodes.fields).find(n=>n.type==='file'));
assert(walk(nodes.fields).find(n=>n.name==='reads'));
nodes.modal.close();
console.log('Web: global project choice, title lookup, removal and command composer OK');

// Run after the catalogue's asynchronous mock has finished.
new Promise(resolve=>setImmediate(resolve)).then(async()=>{
  ctx.confirm=()=>true;
  ctx.FormData=class {
    *[Symbol.iterator]() {
      for(const field of walk(nodes.fields)) if(field.name)yield [field.name,field.value];
    }
  };
  const submit=()=>nodes.form.onsubmit({preventDefault(){},target:nodes.form});
  const field=name=>walk(nodes.fields).find(n=>n.name===name);
  const items=cls=>walk(nodes.fields).filter(n=>n.className===cls);
  const mock=data=>({ok:true,json:async()=>data});
  run('compose(payload.projects[0])');
  const search=walk(nodes.fields).find(n=>n.placeholder?.startsWith('Buscar archivo'));
  const opts=items('matches')[0];
  const input=field('message');
  ctx.fetch=async()=>mock({files:['SPEC.md','README.md']});
  search.focus=()=>search.onfocus();
  await search.onfocus();
  button(opts,'SPEC.md').onclick();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(opts.children.length,0);
  assert.equal(field('reads').value,'SPEC.md');
  let done;
  ctx.fetch=()=>new Promise(resolve=>{done=resolve;});
  const pending=search.onfocus();
  const box=items('picker')[0];
  box.onkeydown({key:'Escape',preventDefault(){},stopPropagation(){}});
  ctx.document.activeElement=search;
  box.onkeydown({key:'Escape',preventDefault(){},stopPropagation(){}});
  done(mock({files:['LATE.md']}));
  await pending;
  assert.equal(opts.children.length,0);
  const sent=[];
  ctx.fetch=async(url,settings)=>{
    sent.push(JSON.parse(settings.body));
    return mock({answer:'Plan 1',warning:'Aviso'});
  };
  input.value='/borrador Inventario';
  await submit();
  assert.equal(input.value,'');
  assert.equal(items('question')[0].textContent,'Inventario');
  assert.equal(field('reads').value,'SPEC.md');
  assert.deepEqual(sent[0].files,['SPEC.md']);
  const again=walk(nodes.fields).find(n=>n.type==='checkbox');
  again.checked=true;
  input.value='Segundo turno';
  ctx.fetch=async()=>{throw Error('Sin conexión');};
  await submit();
  assert.equal(nodes.error.textContent,'Sin conexión');
  assert.equal(input.value,'Segundo turno');
  assert.equal(again.checked,true);
  assert.equal(items('turn').length,1);
  ctx.fetch=(_,settings)=>new Promise(resolve=>{
    sent.push(JSON.parse(settings.body));done=resolve;
  });
  const slow=submit();
  input.value='Texto nuevo';
  done(mock({answer:'Plan 2'}));
  await slow;
  assert.equal(input.value,'Texto nuevo');
  assert.equal(items('turn').length,2);
  assert(sent[1].message.includes('Plan 1'));
  assert(!sent[1].message.includes('Aviso'));
  assert.equal(again.checked,false);
  ctx.confirm=()=>false;
  await submit();
  assert.equal(input.value,'Texto nuevo');
  assert.equal(sent.length,2);
  console.log('Composer: close picker, stale search, two turns, prompt recovery and pending edits OK');
}).catch(err=>{console.error(err);process.exitCode=1;});

setImmediate(()=>setImmediate(async()=>{
  const answers=[];
  const one={id:'T004',title:'Casillas',agent:'implementador',depends:[],references:[],acceptance:'Criterio',reads:[],writes:[],checks:['test']};
  const cards=[one,{...one,id:'T005',title:'Peso',depends:['T004']}];
  ctx.crypto={randomUUID:()=> 'batch'};
  ctx.fetch=async (url,params)=>{
    if(!params.method)return {ok:true,text:async()=>JSON.stringify(ctx.payload)};
    const body=JSON.parse(params.body);answers.push(body);
    if(url==='/api/web')return {ok:true,json:async()=>({cards,warnings:[]})};
    return {ok:true};
  };
  run("proposal(payload.projects[0])");
  nodes['proposal-text'].value='texto';
  await nodes['proposal-parse'].onclick();
  const inputs=walk(nodes['proposal-list']);
  const boxes=inputs.filter(n=>n.type==='checkbox');
  assert.equal(boxes.length,2);
  assert.equal(nodes['proposal-save'].textContent,'Crear 2 borradores');
  boxes[0].checked=false;boxes[0].onchange();
  assert(nodes['proposal-save'].disabled);
  boxes[0].checked=true;boxes[0].onchange();
  const name=inputs.find(n=>n.value==='Casillas');
  name.value='Contar casillas';name.oninput();
  assert(!nodes['proposal-save'].disabled);
  await nodes['proposal-save'].onclick();
  assert.deepEqual(answers.map(x=>x.op),['preview','draft-batch']);
  assert.equal(answers[1].cards[0].title,'Contar casillas');
  assert.equal(answers[1].project,'MMO');
  nodes.proposal.close();
  const project8=ctx.payload.projects[0];
  Object.assign(project8,{autonomy:'Semiautomático',flow:{},tasks:cards.map((t,i)=>({...t,
    status:'PENDING',ready:i===0,waiting:t.depends,model:'sonnet',choice:'auto',attempts:0}))});
  run("data=payload; project=payload.projects[0].id; render()");
  assert(button(nodes.moreTools,'Informe de actividad'));
  button(nodes.projectTools,'Ejecutar oleada').onclick();
  assert.equal(walk(nodes.fields).filter(x=>x.type==='checkbox').length,1);
  nodes.modal.close();
  project8.autonomy='Automático';
  run("render()");
  button(nodes.projectTools,'Ejecutar secuencia').onclick();
  assert.equal(walk(nodes.fields).filter(x=>x.type==='checkbox').length,2);
  nodes.modal.close();
  button(nodes.cards,'Auto · sonnet').onclick();
  assert.equal(walk(nodes.fields).find(x=>x.name==='model').value,'auto');
  nodes.modal.close();
  console.log('RC8: models and wave scopes OK');
  console.log('Proposal preview, dependency check, editing and atomic save OK');
  const card=project8.tasks[0];
  const diff={path:'a.py',action:'Modificado',diff:['-x = 1','+x = 2']};
  Object.assign(card,{status:'DONE',attempts:2,reads:['b.py'],writes:['a.py'],
    captured:{source:'ejecutor',state:'aplicado',files:[diff]}});
  run('render()');
  const texts=el=>walk(el).map(x=>x.textContent).join('\n');
  assert(texts(nodes.cards.children[0]).includes('1 archivo modificado · a.py'));
  const label=files=>(ctx.probe=files,run("changeLabel({source:'ejecutor',state:'aplicado',files:probe})"));
  assert.equal(label([{path:'n.md',action:'Creado'}]),'1 archivo creado · n.md');
  assert.equal(label([{path:'n.md',action:'Creado'},{path:'a.py',action:'Modificado'}]),'2 archivos con cambios · n.md, a.py');
  card.captured.source='observado';
  run('render()');
  assert(texts(nodes.cards.children[0]).includes('autoría sin verificar'));
  ctx.fetch=async()=>({ok:true,json:async()=>({attempts:[{attempt:1,captured:false},
    {attempt:2,captured:true,source:'ejecutor',state:'aplicado',files:[diff]}]})});
  await button(nodes.cards.children[0],'Ver cambios').onclick();
  assert(texts(nodes.fields).includes('+x = 2'));
  assert(texts(nodes.fields).includes('Sin captura para este intento'));
  nodes.modal.close();
  card.captured=null;
  run('render()');
  assert(texts(nodes.cards.children[0]).includes('Cambios no capturados en este intento'));
    // The row says why a task is where it is and offers its next step.
  Object.assign(card,{status:'FAILED',attempts:1,captured:null,receipt:{summary:'No encuentro las columnas'},waiting:[]});
  project8.limit=2; project8.flow={};
  run('render()');
  const row=()=>nodes.cards.children[0];
  assert(texts(row()).includes('Falló: No encuentro las columnas'));
  assert(!texts(row()).includes('Cambios no capturados'));
  assert.equal(button(row(),'Reintentar').className,'primary');
  card.attempts=2;
  run('render()');
  assert(!button(row(),'Reintentar'));
  assert.equal(button(row(),'Pedir cambios').className,'primary');
  card.attempts=1;
  project8.tasks[1].title='Validar importes';
  Object.assign(card,{status:'PENDING',ready:false,waiting:[project8.tasks[1].id],receipt:null});
  run('render()');
  assert(texts(row()).includes('Empieza cuando termine «Validar importes»'));
  Object.assign(card,{ready:true,waiting:[],writes:[]});
  run('render()');
  assert(texts(row()).includes('solo lectura: no modificará archivos'));
  assert(button(row(),'Ejecutar con Claude'));
  console.log('Per-attempt changes: counts, authorship, diff view and missing capture OK');
}));
