const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const html=fs.readFileSync("docs/projects/index.html","utf8");
const logic=html.match(/<script>([\s\S]*?)\/\/ UI/)[1];
const context={};
vm.createContext(context);
vm.runInContext(logic+"\nthis.validate=validate;this.parseState=parseState;this.summarize=summarize;this.matching=matching;",context);
const source=JSON.parse(fs.readFileSync("projects/example-state.json","utf8"));
const clone=()=>JSON.parse(JSON.stringify(source));
assert.equal(context.validate(source),source);
assert.equal(context.summarize(source).percent,33);
assert.equal(context.summarize({...source,tasks:[]}).percent,0);
assert.equal(context.matching(source.tasks,"PENDING","tester").length,1);
for(const mutate of [
  s=>s.schema="wrong",
  s=>s.revision=-1,
  s=>s.tasks[1].id=s.tasks[0].id,
  s=>s.tasks[2].depends=["MISSING"],
  s=>s.tasks[0].evidence="",
  s=>s.tasks[2].state="DONE",
  s=>s.tasks[2].state="FAILED",
  s=>{s.tasks[0].state="PENDING";s.tasks[1].state="PENDING";s.tasks[0].depends=["T003"]},
  s=>s.tasks[0].state="toString"
]){
  const state=clone();mutate(state);assert.throws(()=>context.validate(state));
}
const escaped=clone();escaped.project="<img src=x onerror=alert(1)>";assert.equal(context.validate(escaped).project,escaped.project);
assert.ok(!html.includes("innerHTML"));
assert.ok(!/\b(fetch|XMLHttpRequest|WebSocket)\s*\(/.test(html));
assert.ok(html.includes('localStorage.setItem("orchestra-projects-theme",valid)'));
assert.ok(html.includes('<option value="h" selected>H</option>'));
console.log("Projects: validation, dependencies, progress, filters, privacy checks OK");
