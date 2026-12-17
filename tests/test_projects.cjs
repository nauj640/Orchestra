const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const html=fs.readFileSync("docs/projects/index.html","utf8");
const logic=html.match(/<script>([\s\S]*?)\/\/ UI/)[1];
const context={};
vm.createContext(context);
vm.runInContext(logic+"\nthis.validate=validate;this.parseState=parseState;this.summarize=summarize;this.matching=matching;this.levels=levels;this.roleSummary=roleSummary;",context);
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

assert.equal(context.levels(source.tasks).T003,3);
assert.equal(context.roleSummary(source.tasks).find(r=>r.role==="Tester").total,1);
const observed=clone();observed.observations={checks:[{task_id:"T001",name:"Example",result:"PASS",evidence:"observed"}],activity:[{task_id:"T001",state:"DONE",note:"observed",at:null}],metrics:{input_tokens:null,output_tokens:0,evidence:"observed"}};
assert.equal(context.validate(observed),observed);
observed.observations.checks[0].evidence="";
assert.throws(()=>context.validate(observed));
assert.ok(html.includes('id="sections"'));
for(const label of ["Orquestación","Agentes","Validación","Métricas","Memoria","Git","Actividad"]) assert.ok(html.includes(label));
console.log("Projects 1.1: waves, roles and optional observations OK");
