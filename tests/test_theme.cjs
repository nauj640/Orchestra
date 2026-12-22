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
function ratio(a,b){
  function lum(hex){
    const c=hex.slice(1).match(/../g).map(h=>parseInt(h,16)/255)
      .map(x=>x<=0.04045?x/12.92:((x+0.055)/1.055)**2.4);
    return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2];
  }
  const x=lum(a),y=lum(b);
  return (Math.max(x,y)+0.05)/(Math.min(x,y)+0.05);
}
for(const path of ["global/skills/orquestar/mission.html","global/skills/orquestar/dashboard/style.css","global/skills/orquestar/studio/style.css","docs/index.html","docs/monitor/index.html","docs/studio/index.html","docs/projects/index.html"]){
  const css=fs.readFileSync(path,"utf8");
  for(const mode of ["h","light"]){
    const selector=(path.endsWith("mission.html")||path==="docs/index.html")?(mode==="h"?"body.H":"body.light"):
      path.includes("projects")&&mode==="h"?":root":":root[data-theme="+mode+"]";
    const block=css.split(selector+"{")[1].split("}")[0];
    assert.ok(block.includes("color-scheme:"+(mode==="h"?"dark":"light")),path);
    const v=Object.fromEntries([...block.matchAll(/--(\w+):(#[a-f0-9]{6})/g)].map(m=>[m[1],m[2]]));
    assert.equal(v.accent,mode==="h"?"#c4a5ff":"#6834bf");
    for(const bg of [v.bg,v.panel||v.surface,v.raised].filter(Boolean)){
      for(const color of [v.ink||v.text,v.sub||v.muted,v.accent,v.red,v.blue,v.green,v.amber||v.orange].filter(Boolean))
        assert.ok(ratio(bg,color)>=4.5,[path,bg,color,ratio(bg,color)].join(" "));
    }
    if(v.dark)assert.ok(ratio(v.dark,v.accent)>=4.5);
    if(v.primary)assert.ok(ratio(v.primary,"#ffffff")>=4.5);
  }
}
