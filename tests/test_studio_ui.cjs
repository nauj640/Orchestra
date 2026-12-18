"use strict";
const assert=require("node:assert/strict"), fs=require("node:fs"), vm=require("node:vm");
const base="global/skills/orquestar/studio/";
const raw=JSON.parse(fs.readFileSync(base+"demo.json"));
raw.templates=JSON.parse(fs.readFileSync(base+"templates.json"));
raw.ecc_catalog=JSON.parse(fs.readFileSync(base+"ecc-index.json")).entries;
class Node {
 constructor(tag){this.tagName=tag;this.children=[];this.dataset={};this.attributes={};this.className="";this.textContent="";this.hidden=false;this.value="";this.style={};this.clientWidth=900;this.clientHeight=600;this.scrollLeft=0;this.scrollTop=0;this.offsetLeft=0;this.offsetTop=0;this.events={};this.classList={toggle:(cl,on)=>{let a=this.className.split(/\s+/).filter(Boolean);if(on&&!a.includes(cl))a.push(cl);if(!on)a=a.filter(x=>x!==cl);this.className=a.join(" ")}}}
 append(...nodes){for(const x of nodes){this.children.push(x);if(this.tagName==="select"&&x.selected)this.value=x.value}}
 replaceChildren(...nodes){this.children=[];this.append(...nodes)}
 setAttribute(k,v){this.attributes[k]=String(v)}
 addEventListener(k,v){this.events[k]=v}
 removeEventListener(){}
 scrollTo(x,y){this.scrollLeft=x;this.scrollTop=y}
 click(){if(this.onclick)this.onclick()}
}
const ids={};for(const m of fs.readFileSync(base+"index.html","utf8").matchAll(/id="([^"]+)"/g))ids[m[1]]=new Node("div");
ids["studio-data"].textContent=JSON.stringify({mode:"demo",snapshot:raw});
const tabs=["agents","skills","templates"].map(lib=>{const b=new Node("button");b.dataset.lib=lib;return b});
function walk(node){return [node,...node.children.flatMap(walk)]}
const doc={getElementById:id=>ids[id],createElement:t=>new Node(t),createElementNS:(_,t)=>new Node(t),documentElement:new Node("html"),querySelectorAll:s=>s==="[data-lib]"?tabs:walk(ids.nodes).filter(n=>n.className.split(/\s+/).includes(s.slice(1).split(".")[0])&&(!s.includes(".out")||n.className.includes("out")))}
const c={document:doc,window:{addEventListener(){}},localStorage:{getItem(){return "dark"},setItem(){}},confirm:()=>true,console,setTimeout:f=>f(),URL:{createObjectURL:()=> "blob:demo",revokeObjectURL(){}},Blob:class{}};
vm.createContext(c);vm.runInContext(fs.readFileSync(base+"app.js","utf8"),c);
assert.equal(ids.nodes.children.length,5);
assert.equal(ids.cables.children.filter(x=>x.tagName==="path").length,6);
assert.equal(ids["selected-id"].textContent,"T002");
const options=walk(ids.details).find(n=>n.attributes["aria-label"]==="Agente seleccionado");
assert(options.children.some(o=>o.value==="coder-python"));
options.value="coder-python";options.onchange();assert.equal(ids["draft-badge"].textContent,"BORRADOR");
assert(walk(ids.nodes).some(n=>n.textContent==="coder-python"));
ids.theme.value="h";ids.theme.onchange();assert.equal(doc.documentElement.dataset.theme,"h");
tabs[1].onclick();assert(walk(ids.catalog).some(n=>n.textContent==="ECC · referencia"));
tabs[2].onclick();const recipe=ids.catalog.children.find(n=>walk(n).some(x=>x.textContent==="Bug Fix"));assert(recipe);recipe.onclick();assert.equal(ids.mode.textContent,"PLANTILLA");
const before=ids.nodes.children.length;ids["add-node"].onclick();assert.equal(ids.nodes.children.length,before+1);
ids.arrange.onclick();ids.fit.onclick();ids.export.onclick();assert.match(ids.banner.textContent,/Receta exportada/);
ids.restart.onclick();assert.equal(ids.nodes.children.length,5);
console.log("Studio DOM simulation: graph, inspector, agent assignment, H theme, ECC catalogue, recipe selection/add/export/reset OK");
