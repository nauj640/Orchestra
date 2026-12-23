// The demo's simulated backend answers the same requests as Mission Control.
const assert=require('assert'),fs=require('fs'),path=require('path'),vm=require('vm');
const page=fs.readFileSync(path.join(__dirname,'..','docs','index.html'),'utf8');
const shim=page.split('<script>')[1].split('</script>')[0];
const timers=[];
const ctx={window:{},localStorage:{},location:{hash:'',pathname:'/Orchestra/',search:''},history:{replaceState(){}},
  addEventListener(){},setTimeout:fn=>timers.push(fn),crypto:require('crypto').webcrypto,
  TextDecoder,TextEncoder,atob,btoa,document:{}};
vm.runInNewContext(shim,ctx);
const call=async(url,body)=>{
  const r=await ctx.window.fetch(url,body&&{method:'POST',body:JSON.stringify(body)});
  return {ok:r.ok,...await r.json()};
};
(async()=>{
  const board=await call('/api/mission');
  const [shop]=board.projects,find=(b,title)=>b.projects[0].tasks.find(t=>t.title===title);
  const ready=find(board,'Validar importes negativos'),waiting=find(board,'Pruebas de la importación CSV'),
    draft=find(board,'Resumen mensual por correo'),failed=find(board,'Exportar ventas a CSV');
  assert(ready.ready&&!waiting.ready&&draft.status==='DRAFT'&&failed.status==='FAILED');

  assert((await call('/api/mission',{project:shop.id,op:'approve',ids:[draft.id]})).ok);
  assert((await call('/api/mission',{project:shop.id,op:'retry',ids:[failed.id],reason:'x'})).ok);
  assert((await call('/api/web',{project:shop.id,op:'run',task:ready.id})).ok);
  assert.equal(find(await call('/api/mission'),ready.title).status,'RUNNING');
  timers.shift()();
  const after=await call('/api/mission');
  assert.equal(find(after,ready.title).status,'DONE');
  assert.equal(find(after,draft.title).status,'PENDING');
  assert(find(after,waiting.title).ready,'a finished dependency unblocks the next task');
  const evidence=await call('/api/web',{project:shop.id,op:'evidence',task:ready.id});
  assert(evidence.attempts.at(-1).files[0].diff.some(line=>line.startsWith('+# Cambio simulado')));
  const file=await call('/api/desktop',{op:'file',project:shop.id,path:'precios.py'});
  assert(Buffer.from(file.content,'base64').toString().includes('Cambio simulado'));

  const linked=await call('/api/mission',{op:'register',root:'/home/demo/proyectos/Blog',name:'',readonly:true,ids:[]});
  assert((await call('/api/desktop',{op:'tree',project:linked.project,path:''})).rows.length);
  assert.deepEqual((await call('/api/desktop',{op:'pick-folder'})).available,false);
  const chat=await call('/api/web',{project:shop.id,op:'chat'});
  assert(!chat.ok&&/demostración/.test(chat.error),'nothing pretends to call a model');
  console.log('Demo: simulated run, dependencies, evidence, files and folder linking OK');
})().catch(e=>{console.error(e);process.exit(1)});
