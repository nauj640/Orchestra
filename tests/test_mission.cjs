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
assert(button(nodes.bulk,'Crear QA').disabled);
assert(!button(nodes.cards.children[1],'QA'));
assert(!button(nodes.cards.children[1],'Pausar'));
button(nodes.bulk,'Crear tarea con la selección').onclick();
assert.equal(walk(nodes.fields).find(n=>n.name==='references').value,'T0, T1');
assert(walk(nodes.fields).find(n=>n.type==='checkbox').checked);
nodes.modal.close();
ctx.payload.projects[0].tasks[1].status='DONE';
run('render()');
assert(!button(nodes.bulk,'Crear QA').disabled);
button(nodes.bulk,'Crear QA').onclick();
assert(walk(nodes.fields).find(n=>n.name==='writes').readOnly);
console.log('Mission Control: selection, QA, references and external reservations OK');
const managed = ctx.payload.projects[0].tasks[1];
managed.status='RUNNING';
managed.worker={phase:'active',can_pause:true};
run('render()');
assert(button(nodes.cards.children[1],'Pausar'));
managed.worker.phase='paused';
run('render()');
assert(button(nodes.cards.children[1],'Reanudar'));
assert(button(nodes.cards.children[1],'Detener'));
assert(!button(nodes.cards.children[1],'QA'));
managed.worker={phase:'active',can_pause:false};
run('render()');
assert(!button(nodes.cards.children[1],'Pausar'));
assert(button(nodes.cards.children[1],'Detener'));
