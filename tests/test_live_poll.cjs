const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const src=fs.readFileSync("global/skills/orquestar/dashboard/app.js","utf8");
let timer,seen=[],errors=0,calls=0;
const ctx={cfg:{live:true},busy:false,tab:"board",data:null,AbortController,
 setTimeout:f=>{timer=f;return 1},clearTimeout:()=>{},
 fetch:(url,opts)=>{if(++calls===1)return new Promise((ok,fail)=>opts.signal.addEventListener("abort",()=>fail(Error("timeout"))));return Promise.resolve({ok:true,json:async()=>({url})})},
 render:o=>seen.push(o.url),alertMsg:()=>{},status:s=>{if(s==="error")errors++}};
vm.createContext(ctx);
vm.runInContext(src.slice(src.indexOf("let queuedRefresh"),src.indexOf('document.querySelectorAll(".nav[data-tab]')),ctx);
(async()=>{let p=ctx.poll();await ctx.poll(true);timer();await p;await new Promise(r=>setImmediate(r));
assert.equal(errors,1);assert.deepEqual(seen,["/api/state?refresh=1"]);await ctx.poll();assert.equal(seen.length,2);
console.log("Timeout, queued manual refresh and recovery OK")})().catch(e=>{console.error(e);process.exitCode=1});
