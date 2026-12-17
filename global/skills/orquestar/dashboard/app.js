"use strict";
const cfg=JSON.parse(document.getElementById("panel-data").textContent);
const $=id=>document.getElementById(id);
let data=null,tab="board",selected=null,busy=false,lastSignature=null;
const states=["DONE","RUNNING","PENDING","BLOCKED","FAILED","SKIPPED"];
const labels={DONE:"Completadas",RUNNING:"En ejecución",PENDING:"Pendientes",BLOCKED:"Bloqueadas",FAILED:"Fallidas",SKIPPED:"Omitidas"};
const colors={DONE:"var(--green)",RUNNING:"var(--blue)",PENDING:"var(--gray)",BLOCKED:"var(--orange)",FAILED:"var(--red)",SKIPPED:"var(--purple)"};
const views={board:["Oleadas de ejecución","Capas de dependencias previstas · disponibilidad calculada por el planificador."],agents:["Agentes","Roles registrados y tareas reservadas; no confirma procesos vivos ni modelo efectivo."],tests:["Validación","Comprobaciones declaradas en los recibos de tareas; sin ejecutar tests desde el panel."],metrics:["Métricas","Datos observados en el estado local. No se estiman tokens ni costes."],memory:["Memoria del proyecto","Inventario de archivos conocidos, sin abrir ni mostrar su contenido."],git:["Estado Git","Cambios del árbol de trabajo; solo consultas locales."]};
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined&&text!==null)e.textContent=String(text);return e}
function add(parent,...children){children.forEach(c=>parent.append(c));return parent}
function clear(node){node.replaceChildren();return node}
function pill(s,text){return el("span","pill "+(states.includes(s)?s:"PENDING"),text||s)}
function fmtTime(sec){if(sec===null||sec===undefined)return "—";const n=Math.max(0,Math.floor(sec));return [Math.floor(n/3600),Math.floor(n/60)%60,n%60].map(a=>String(a).padStart(2,"0")).join(":")}
function localTime(v){if(!v)return "—";const t=new Date(v);return Number.isNaN(t.valueOf())?"—":t.toLocaleTimeString("es-ES",{hour:"2-digit",minute:"2-digit",second:"2-digit"})}
function size(n){if(n==null)return "—";return n<1024?n+" B":(n/1024).toFixed(1)+" KB"}
function count(s){return data.counts[s]||0}
function status(s,t){const node=$("connection");node.className="connection "+s;node.replaceChildren(el("i"),document.createTextNode(t))}
function alertMsg(msg){$("alert").hidden=!msg;$("alert").textContent=msg||""}
function stat(label,value,sub,color){const e=el("div","stat");const v=el("div","value",value);if(color)v.style.color=color;return add(e,el("div","label",label),v,el("div","sub",sub||""))}
function renderHeader(){const box=clear($("headstats"));const grid=el("div","stats");
add(grid,stat("Completadas",count("DONE")+"/"+data.total,"Tareas verificadas",colors.DONE),stat("En ejecución",count("RUNNING"),"Reservadas",colors.RUNNING),stat("Fallidas",count("FAILED"),"Revisar recibos",colors.FAILED),stat("Bloqueadas",count("BLOCKED"),"Dependencias",colors.BLOCKED),stat("Concurrencia",count("RUNNING")+"/"+data.max_parallel,"Reservas / límite"),stat("Tiempo observado",fmtTime(data.elapsed),"Desde primer evento"));box.append(grid);
const progress=clear($("progress"));const card=el("div","progress-card");const head=add(el("div","split"),el("strong","","Progreso global"),el("strong","",Math.round(count("DONE")/data.total*100)+"%"));
const track=el("div","progress-track");track.setAttribute("role","progressbar");track.setAttribute("aria-label","Tareas completadas");track.setAttribute("aria-valuenow",Math.round(count("DONE")/data.total*100));
const legend=el("div","legend");states.forEach(s=>{const seg=el("div","segment");seg.style.width=count(s)/data.total*100+"%";seg.style.background=colors[s];track.append(seg);if(count(s)){const item=el("span");const dot=el("i","swatch");dot.style.background=colors[s];add(item,dot,document.createTextNode(labels[s]+" "+count(s)));legend.append(item)}});
add(card,head,track,legend);progress.append(card)}
function cardTask(t){const b=el("button","task "+t.state);b.type="button";b.dataset.taskId=t.id;b.setAttribute("aria-label",t.id+" "+t.title+" "+t.state);const top=add(el("div","split"),el("span","task-id",t.id),pill(t.state));add(b,top,el("div","task-title",t.title),add(el("div","task-meta"),el("span","",t.agent+(t.model?" · "+t.model:"")),el("span","",t.attempts+"/"+data.max_attempts+" intentos")),add(el("div","task-meta"),el("span","",t.duration===null?"Sin duración":fmtTime(t.duration)),el("span","",t.ready?"Disponible ahora":"")));
if(t.reason)b.append(el("div","reason",t.reason));b.onclick=()=>openInspector(t.id);return b}
function indexTasks(tasks){return new Map(tasks.map(t=>[t.id,t]))}
function renderBoard(container){const board=el("div","board");const q=$("search").value.trim().toLocaleLowerCase();const filter=$("state-filter").value;const byId=indexTasks(data.tasks);
data.waves.forEach((ids,index)=>{const tasks=ids.map(id=>byId.get(id)).filter(Boolean);const filtered=tasks.filter(t=>(!filter||t.state===filter)&&(!q||[t.id,t.title,t.agent,t.model].join(" ").toLocaleLowerCase().includes(q)));const col=el("div","lane");add(col,add(el("div","lane-title"),el("h3","","Oleada "+(index+1)),el("small","",filtered.length+"/"+tasks.length)));if(!filtered.length)col.append(el("div","empty","Sin coincidencias"));filtered.forEach(t=>col.append(cardTask(t)));board.append(col)});container.append(board)}
function card(title,value,description){return add(el("div","card"),el("div","muted",title),el("div","large",value),el("p","body-text",description||""))}
function table(container,headers,rows){const t=el("table"),thead=el("thead"),tr=el("tr");headers.forEach(h=>tr.append(el("th","",h)));thead.append(tr);t.append(thead);const body=el("tbody");rows.forEach(row=>{const r=el("tr");row.forEach(item=>{const td=el("td");td.append(item instanceof Node?item:document.createTextNode(String(item??"—")));r.append(td)});body.append(r)});t.append(body);container.append(add(el("div","tablewrap"),t))}
function renderAgents(c){const grid=el("div","grid");Object.entries(data.models).forEach(([name,model])=>{const ts=data.tasks.filter(t=>t.agent===name),running=ts.filter(t=>t.state==="RUNNING").length;const b=el("div","card");add(b,add(el("div","split"),el("h3","",name),pill(running?"RUNNING":"PENDING",running?running+" reservada(s)":"Sin reservas")),el("div","large",model||"No detectado"),el("p","body-text",ts.length+" asignada(s) · "+ts.filter(t=>t.state==="DONE").length+" completada(s)"),el("p","body-text",ts.filter(t=>t.ready).map(t=>t.id).join(", ")||"Sin próximas tareas disponibles"));grid.append(b)});c.append(grid)}
function renderTests(c){const rows=data.tasks.flatMap(t=>t.checks.map(k=>[t.id,k.name,k.exit_code===null?pill("PENDING","SIN RESULTADO"):pill(k.exit_code===0?"DONE":"FAILED",k.exit_code===0?"PASS":"FAIL"),k.exit_code??"—",k.evidence||"—"]));table(c,["Tarea","Comprobación","Resultado","Código","Evidencia"],rows)}
function renderMetrics(c){const grid=el("div","grid"),cache=data.memory.cache,m=data.metrics||{};add(grid,
card("Tokens entrada + salida",m.tokens??"—",m.usage_samples?(m.manual_samples??m.usage_samples)+" manual(es) · "+(m.cli_sessions??0)+" CLI; excluye caché":"Sin mediciones reales registradas"),
card("Tokens caché de modelo",m.cache_read_tokens==null||m.cache_write_tokens==null?"—":m.cache_read_tokens+m.cache_write_tokens,m.usage_samples?"Lectura "+(m.cache_read_tokens??"—")+" · escritura "+(m.cache_write_tokens??"—"):"Sin mediciones reales registradas"),
card("Llamadas finalizadas al destilador",m.provider_calls??"—",m.provider_errors==null?"Sin datos":m.provider_errors+" errores registrados"),
card("Aciertos de caché",m.cache_hits??"—","Resultados reutilizados por el script"),
card("Contextos preparados",m.contexts??"—",m.context_bytes==null?"Sin datos":size(m.context_bytes)+" de paquetes; no son tokens ni invocaciones"),
card("Reintentos registrados",data.tasks.reduce((n,t)=>n+Math.max(0,t.attempts-1),0),"Intentos adicionales"),
card("Entradas de caché",cache?cache.entries:"—",cache?size(cache.bytes)+" en disco; incluye entradas expiradas":"No disponible"),
card("Coste estimado CLI",m.cli_cost_usd==null?"—":"$"+m.cli_cost_usd.toFixed(4),m.cli_sessions?m.cli_sessions+" sesión(es) importada(s); no es factura":"Sin resultado CLI importado"),card("Ahorro RTK","—","No integrado"));c.append(grid);
if(Object.keys(m.providers||{}).length)table(c,["Proveedor","Llamadas","Errores","Aciertos"],Object.entries(m.providers).map(([k,v])=>[k,v.calls,v.errors,v.hits]));
if(Object.keys(m.routes||{}).length)table(c,["Modelo recomendado","Paquetes","Volumen"],Object.entries(m.routes).map(([k,v])=>[k,v.count,size(v.bytes)]))}
function renderMemory(c){table(c,["Archivo","Tamaño","Actualización"],data.memory.files.map(f=>[f.path,f.missing?"No encontrado":size(f.bytes),f.missing?"—":localTime(f.updated)]))}
function renderGit(c){if(!data.git.available){c.append(el("div","empty","Git no disponible, desactivado o sin HEAD."));return}const g=data.git;c.append(add(el("div","grid"),card("Rama",g.branch,"HEAD "+g.head),card("Archivos modificados",g.total,"Se muestran hasta 150 entradas")));if(g.files.length)table(c,["Estado","Ruta","Origen"],g.files.map(f=>[f.status,f.path,f.from||"—"]));else c.append(el("div","empty","Árbol de trabajo limpio."))}
function renderActivity(){const box=clear($("activity"));box.className="activity";box.append(el("h2","","Actividad reciente"));const list=el("div","event-list");if(!data.events.length)list.append(el("p","empty","Sin eventos registrados"));data.events.slice(0,15).forEach(e=>{const kind=e.event.toUpperCase();const state=kind==="START"?"RUNNING":kind==="RECOVER"?"FAILED":kind==="RETRY"?"PENDING":kind==="SKIP"?"SKIPPED":kind;const text=add(el("div","event-text"),el("strong","",e.id+" · "+e.event),el("p","",e.reason));add(list,add(el("div","event"),pill(state,e.event),text,el("div","time",localTime(e.at))))});box.append(list)}
function renderView(){const c=clear($("view"));$("view-title").textContent=views[tab][0];$("view-desc").textContent=views[tab][1];$("filters").hidden=tab!=="board";if(!data){c.append(el("div","empty","Esperando un estado válido."));return}({board:renderBoard,agents:renderAgents,tests:renderTests,metrics:renderMetrics,memory:renderMemory,git:renderGit}[tab])(c)}
function inspectorSection(h,content){const s=el("section","detail-section");s.append(el("h3","",h));if(content instanceof Node)s.append(content);else s.append(el("p","",content||"—"));return s}
function openInspector(id){selected=id;drawInspector();if(!$("inspector").open)$("inspector").showModal()}
function drawInspector(){const t=data?.tasks.find(x=>x.id===selected);if(!t){$("inspector").close();selected=null;return}const b=clear($("inspect-body"));add(b,add(el("div","split"),el("span","task-id",t.id),pill(t.state)),el("h2","inspect-title",t.title));const grid=el("div","details-grid");[["Agente",t.agent],["Modelo declarado",t.model||"—"],["Modelo recomendado",t.recommended_model||"—"],["Intentos",t.attempts+"/"+data.max_attempts],["Duración observada",fmtTime(t.duration)]].forEach(([k,v])=>grid.append(add(el("div","detail"),el("small","",k),el("strong","",v))));b.append(grid);
add(b,inspectorSection("Criterio de aceptación",t.acceptance),inspectorSection("Dependencias",t.depends.join(", ")||"Ninguna"),inspectorSection("Disponibilidad",t.reason||(t.ready?"Disponible para reservar ahora":"Consultar estado")));
for(const [label,paths] of [["Lectura",t.reads],["Escritura",t.writes]]){const box=el("div");paths.forEach(p=>box.append(el("div","path",p)));if(!paths.length)box.append(el("p","muted","Ninguno"));b.append(inspectorSection(label,box))}
const checks=el("div");t.checks.forEach(k=>{const row=add(el("div","split"),el("span","",k.name),pill(k.exit_code===null?"PENDING":k.exit_code===0?"DONE":"FAILED",k.exit_code===null?"Sin resultado":"Exit "+k.exit_code));checks.append(row);if(k.evidence)checks.append(el("p","body-text",k.evidence))});add(b,inspectorSection("Comprobaciones",checks),inspectorSection("Recibo",t.receipt))}
function snapshotSignature({updated,...state}){return JSON.stringify(state)}
function render(newData){const signature=snapshotSignature(newData);const changed=signature!==lastSignature;data=newData;lastSignature=signature;$("project").textContent=data.project;$("source").textContent=data.source;$("last-sync").textContent="Lectura "+localTime(data.updated)+" · Estado modificado "+localTime(data.state_updated)+(data.metadata_updated?" · Metadatos "+localTime(data.metadata_updated):"");if(changed){renderHeader();renderView();renderActivity();if(selected)drawInspector()}}
async function poll(force=false){if(!cfg.live||busy)return;busy=true;try{const res=await fetch(force===true?"/api/state?refresh=1":"/api/state",{cache:"no-store"});const obj=await res.json();if(!res.ok)throw Error(obj.error||"Error al leer estado");render(obj);alertMsg("");status("live","Monitor activo")}catch(e){status("error",data?"Datos desactualizados":"Sin estado");alertMsg((data?"Se mantiene la última lectura válida. ":"")+(e.message||"Conexión no disponible"));}finally{busy=false}}
document.querySelectorAll(".nav").forEach(b=>b.onclick=()=>{tab=b.dataset.tab;document.querySelectorAll(".nav").forEach(x=>{x.classList.toggle("active",x===b);if(x===b)x.setAttribute("aria-current","page");else x.removeAttribute("aria-current")});renderView()});
$("search").addEventListener("input",renderView);$("state-filter").addEventListener("change",renderView);$("close").onclick=()=>{$("inspector").close();selected=null};$("inspector").addEventListener("close",()=>{selected=null});
const themeSelect=$("theme");
const themeValues=["light","dark","h"];
function applyTheme(value, persist=false){
  const theme=themeValues.includes(value)?value:"dark";
  document.documentElement.dataset.theme=theme;
  themeSelect.value=theme;
  if(persist){try{localStorage.setItem("orchestra-theme",theme)}catch(_){}}
}
let savedTheme;
try{savedTheme=localStorage.getItem("orchestra-theme")}catch(_){}
applyTheme(savedTheme);
themeSelect.onchange=()=>applyTheme(themeSelect.value,true);
$("refresh").onclick=()=>poll(true);
if(cfg.live){renderView();poll();setInterval(poll,3000)}else{status("","Instantánea");$("refresh").disabled=true;if(cfg.snapshot)render(cfg.snapshot);else renderView();alertMsg("Instantánea fija. Inicia el servidor con --serve para actualización automática.")}
