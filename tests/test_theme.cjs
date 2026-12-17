const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const script = fs.readFileSync("global/skills/orquestar/dashboard/app.js","utf8");
const theme = script.slice(script.indexOf("const themeSelect="), script.indexOf('$("refresh").onclick'));
function run(saved, unavailable=false) {
  const selector = {value:""};
  const doc = {documentElement:{dataset:{}}};
  const storage = {
    getItem(){ if(unavailable)throw Error("denied"); return saved; },
    setItem(key,value){if(unavailable)throw Error("denied"); assert.equal(key,"orchestra-theme"); saved=value;}
  };
  vm.runInNewContext(theme,{document:doc,localStorage:storage,$:()=>selector});
  return {selector,doc,stored:()=>saved};
}
const a=run(null);
assert.equal(a.doc.documentElement.dataset.theme,"dark");
for(const mode of ["light","h","dark"]){
  a.selector.value=mode;
  a.selector.onchange();
  assert.equal(a.doc.documentElement.dataset.theme,mode);
  assert.equal(a.stored(),mode);
}
assert.equal(run("h").selector.value,"h");
assert.equal(run("invalid").selector.value,"dark");
const denied=run(null,true);
denied.selector.value="h";
denied.selector.onchange();
assert.equal(denied.doc.documentElement.dataset.theme,"h");
console.log("Theme selection, persistence, invalid values and unavailable storage: OK");
