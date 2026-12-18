const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const src=fs.readFileSync("global/skills/orquestar/dashboard/app.js","utf8");
class DOMNode {
 constructor(tag){this.tag=tag;this.textContent="";this.children=[];this.dataset={};this.style={};}
 append(...nodes){this.children.push(...nodes);}
 setAttribute(){}
}
const renderedText=n=>n.textContent+" "+n.children.map(renderedText).join(" ");
const document={createElement:tag=>new DOMNode(tag),createTextNode:v=>Object.assign(new DOMNode("#text"),{textContent:String(v)})};
const context={document,Node:DOMNode,openInspector(){},data:{max_attempts:2,models:{implementador:"sonnet"},tasks:[],waves:[["T001"]],specialists:[]}};
vm.createContext(context);
const section=src.slice(src.indexOf("function el("),src.indexOf("function renderTests("));
vm.runInContext('const states=["DONE","RUNNING","PENDING","BLOCKED","FAILED","SKIPPED"];const $=id=>({value:id==="search"?"coder-python":""});'+section+"this.cardTask=cardTask;this.renderAgents=renderAgents;this.renderBoard=renderBoard;",context);
const task={id:"T001",title:"Implementación",state:"PENDING",agent:"implementador",specialist:"coder-python",model:"sonnet",attempts:0,ready:false,duration:null,reason:"Especialista: definición modificada"};
context.data.tasks=[task];
context.data.specialists=[{name:"coder-python",role:"implementador",model:"sonnet",valid:false,issue:"Definición modificada"}];
assert.match(renderedText(context.cardTask(task)),/implementador → coder-python/);
assert.match(renderedText(context.cardTask(task)),/definición modificada/);
let root=new DOMNode("div");context.renderAgents(root);
assert.match(renderedText(root),/coder-python/);
assert.match(renderedText(root),/Definición modificada/);
assert.match(renderedText(root),/T001/);
root=new DOMNode("div");context.renderBoard(root);
assert.match(renderedText(root),/coder-python/);
delete context.data.specialists;
root=new DOMNode("div");context.renderAgents(root);
assert.match(renderedText(root),/Sin especialistas registrados/);
console.log("Specialist cards, search, agent registry, stale state and legacy rendering OK");
