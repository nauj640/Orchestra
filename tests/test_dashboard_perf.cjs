const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const src=fs.readFileSync("global/skills/orquestar/dashboard/app.js","utf8");
const index=src.slice(src.indexOf("function indexTasks"),src.indexOf("function renderBoard"));
const signature=src.slice(src.indexOf("function snapshotSignature"),src.indexOf("function render(newData)"));
const context={};
vm.createContext(context);
vm.runInContext(index+signature+"this.indexTasks=indexTasks;this.snapshotSignature=snapshotSignature;",context);
const tasks=Array.from({length:1500},(_,i)=>({id:"T"+i, title:"task"+i}));
const map=context.indexTasks(tasks);
assert.equal(map.size,1500);assert.equal(map.get("T1499").title,"task1499");
const a={updated:"one",state_updated:"x",tasks:[{id:"A",state:"PENDING"}]};
const b={...a,updated:"two"};
assert.equal(context.snapshotSignature(a),context.snapshotSignature(b));
assert.notEqual(context.snapshotSignature(a),context.snapshotSignature({...b,tasks:[{id:"A",state:"DONE"}]}));
assert.notEqual(context.snapshotSignature(a),context.snapshotSignature({...b,metadata_updated:"x"}));
console.log("Indexed board and refresh signature OK");
const boardSource=src.slice(src.indexOf("function indexTasks"),src.indexOf("function card(title"));
const boardContext={
  data:{tasks:[{id:"A",title:"A"}],waves:[["A"],[],[],[]]},
  tab:"board",
  $:()=>({value:""}),
  el:(tag,className)=>({className,children:[],scrollLeft:0,scrollTop:0,append(...x){this.children.push(...x)},replaceChildren(...x){this.children=x;this.scrollLeft=0;this.scrollTop=0}}),
  add:(node,...children)=>{node.append(...children);return node},
  cardTask:t=>t,
};
vm.createContext(boardContext);
vm.runInContext(boardSource+"this.renderBoard=renderBoard",boardContext);
const container={children:[],get firstElementChild(){return this.children[0]},append(node){this.children.push(node)}};
boardContext.renderBoard(container);
const original=container.firstElementChild;
original.scrollLeft=640;original.scrollTop=40;
boardContext.data.tasks[0].title="updated";
boardContext.renderBoard(container);
assert.equal(container.firstElementChild,original);
assert.equal(original.scrollLeft,640);
assert.equal(original.scrollTop,40);
console.log("Board scroll preserved across refresh");
