"use strict";
const cfg=JSON.parse(document.getElementById("panel-data").textContent);
const $=id=>document.getElementById(id);
if(!cfg.live&&$("studio-link"))$("studio-link").hidden=true;
let data=null,tab="board",selected=null,busy=false,lastSignature=null;
let doctorData=cfg.doctor||null,doctorError="",doctorBusy=false,wikiSearch="",wikiStandalone=false,wikiLang="es",autoConfig=null,autoBusy=false,autoReadBusy=false,autoEpoch=0,autoMessage="";
const states=["DONE","RUNNING","PENDING","BLOCKED","FAILED","SKIPPED"];
const labels={DONE:"Completadas",RUNNING:"En ejecución",PENDING:"Pendientes",BLOCKED:"Bloqueadas",FAILED:"Fallidas",SKIPPED:"Omitidas"};
const colors={DONE:"var(--green)",RUNNING:"var(--blue)",PENDING:"var(--gray)",BLOCKED:"var(--orange)",FAILED:"var(--red)",SKIPPED:"var(--purple)"};
const views={board:["Oleadas de ejecución","Capas de dependencias previstas · disponibilidad calculada por el planificador."],agents:["Agentes","Roles registrados y tareas reservadas; no confirma procesos vivos ni modelo efectivo."],tests:["Validación","Comprobaciones declaradas en los recibos de tareas; sin ejecutar tests desde el panel."],metrics:["Métricas","Datos observados en el estado local. No se estiman tokens ni costes."],memory:["Memoria del proyecto","Inventario de archivos conocidos, sin abrir ni mostrar su contenido."],git:["Estado Git","Cambios del árbol de trabajo; solo consultas locales."],doctor:["Doctor","Diagnóstico local y vigencia de agentes y skills."],wiki:["Wiki de comandos","Consulta los comandos de Orchestra y de Claude Code nativo."]};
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
function cardTask(t){const b=el("button","task "+t.state);b.type="button";b.dataset.taskId=t.id;b.setAttribute("aria-label",t.id+" "+t.title+" "+t.state);const top=add(el("div","split"),el("span","task-id",t.id),pill(t.state));add(b,top,el("div","task-title",t.title),add(el("div","task-meta"),el("span","",(t.specialist?t.agent+" → "+t.specialist:t.agent)+(t.model?" · "+t.model:"")),el("span","",t.attempts+"/"+data.max_attempts+" intentos")),add(el("div","task-meta"),el("span","",t.duration===null?"Sin duración":fmtTime(t.duration)),el("span","",t.ready?"Disponible ahora":"")));
if(t.reason)b.append(el("div","reason",t.reason));b.onclick=()=>openInspector(t.id);return b}
function indexTasks(tasks){return new Map(tasks.map(t=>[t.id,t]))}
function renderBoard(container){
const notice=$("live-note");
if(typeof cfg!=="undefined"&&notice&&cfg.live){
 const active=data.tasks.filter(t=>t.state==="RUNNING");
 const starts=(data.agent_signals||[]).filter(x=>x.started);
 const notes=[];
 if(active.length&&($("state-filter").value||$("search").value))notes.push("Filtros activos · reservas: "+active.map(t=>t.id).slice(0,12).join(", "));
 if(starts.length)notes.push("Inicio sin fin registrado: "+starts.slice(0,6).map(x=>x.role).join(", "));
 if(starts.some(x=>!active.some(t=>(t.specialist||t.agent)===x.role)))notes.push("Hay actividad sin reserva del mismo rol. Comprueba proyecto y dispatch.");
 notice.textContent=notes.join(" · ");notice.hidden=!notes.length;
}
const previous=container.firstElementChild;const reuse=previous?.className==="board";const board=reuse?previous:el("div","board");const scroll=board.scrollLeft||0;const top=board.scrollTop||0;const lanes=[];const q=$("search").value.trim().toLocaleLowerCase();const filter=$("state-filter").value;const byId=indexTasks(data.tasks);
data.waves.forEach((ids,index)=>{const tasks=ids.map(id=>byId.get(id)).filter(Boolean);const filtered=tasks.filter(t=>(!filter||t.state===filter)&&(!q||[t.id,t.title,t.agent,t.specialist,t.model].join(" ").toLocaleLowerCase().includes(q)));const col=el("div","lane");add(col,add(el("div","lane-title"),el("h3","","Oleada "+(index+1)),el("small","",filtered.length+"/"+tasks.length)));if(!filtered.length)col.append(el("div","empty","Sin coincidencias"));filtered.forEach(t=>col.append(cardTask(t)));lanes.push(col)});if(reuse){board.replaceChildren(...lanes);board.scrollLeft=scroll;board.scrollTop=top}else{board.append(...lanes);container.append(board)}}
function card(title,value,description){return add(el("div","card"),el("div","muted",title),el("div","large",value),el("p","body-text",description||""))}
function table(container,headers,rows){const t=el("table"),thead=el("thead"),tr=el("tr");headers.forEach(h=>tr.append(el("th","",h)));thead.append(tr);t.append(thead);const body=el("tbody");rows.forEach(row=>{const r=el("tr");row.forEach(item=>{const td=el("td");td.append(item instanceof Node?item:document.createTextNode(String(item??"—")));r.append(td)});body.append(r)});t.append(body);container.append(add(el("div","tablewrap"),t))}
function renderAgents(c){const grid=el("div","grid");Object.entries(data.models).forEach(([name,model])=>{const ts=data.tasks.filter(t=>t.agent===name&&!t.specialist),running=ts.filter(t=>t.state==="RUNNING").length;const b=el("div","card");add(b,add(el("div","split"),el("h3","",name),pill(running?"RUNNING":"PENDING",running?running+" reservada(s)":"Sin reservas")),el("div","large",model||"No detectado"),el("p","body-text",ts.length+" asignada(s) · "+ts.filter(t=>t.state==="DONE").length+" completada(s)"),el("p","body-text",ts.filter(t=>t.ready).map(t=>t.id).join(", ")||"Sin próximas tareas disponibles"));grid.append(b)});c.append(grid);
c.append(el("h3","","Especialistas del proyecto"));
if(data.registry_error)c.append(el("p","reason",data.registry_error));
const specialists=data.specialists||[];
if(!specialists.length)c.append(el("p","muted","Sin especialistas registrados. Los roles oficiales siguen disponibles."));
else table(c,["Especialista","Rol base","Modelo declarado","Registro","Tareas"],specialists.map(e=>[e.name,e.role,e.model,e.valid?pill("DONE","Vigente"):pill("FAILED",e.issue),data.tasks.filter(t=>t.specialist===e.name).map(t=>t.id).join(", ")||"—"]));
}
function renderTests(c){const rows=data.tasks.flatMap(t=>t.checks.map(k=>[t.id,k.name,k.exit_code===null?pill("PENDING","SIN RESULTADO"):pill(k.exit_code===0?"DONE":"FAILED",k.exit_code===0?"PASS":"FAIL"),k.exit_code??"—",k.evidence||"—"]));table(c,["Tarea","Comprobación","Resultado","Código","Evidencia"],rows)}
function action(label,fn,disabled=false){const b=el("button","button",label);b.type="button";b.disabled=disabled;b.onclick=fn;return b}
function renderAuto(c){
 const m=data?.metrics||{},enabled=autoConfig?.enabled??m.auto_transcript_enabled??false;
 const box=el("div","card auto-control");
 const left=add(el("div","auto-text"),el("h3","","Captura automática de Claude"),el("p","body-text",enabled?"Activada en este proyecto. Datos parciales; no equivalen a cuota ni factura.":"Desactivada. Guarda únicamente observaciones numéricas de los registros locales del plugin."));
 const button=action(autoBusy?"Guardando…":enabled?"Desactivar":"Activar",()=>changeAuto(!enabled),!cfg.live||!cfg.token||autoConfig?.available!==true||autoBusy);
 button.setAttribute("aria-pressed",String(enabled));
 add(box,add(el("div","split"),left,add(el("div","auto-actions"),pill(enabled?"DONE":"PENDING",enabled?"ACTIVADA":"DESACTIVADA"),button)));
 box.append(el("p","body-text",!cfg.live?"Instantánea: abre el servidor local para cambiar la configuración.":autoMessage||autoConfig?.reason||"Requiere el plugin actualizado cargado. Sin llamadas adicionales a modelos. El registro puede incluir mensajes anteriores de la misma sesión."));
 c.append(box)
}
async function loadAuto(){
 if(!cfg.live||!cfg.token||autoBusy||autoReadBusy)return;
 autoReadBusy=true;const epoch=autoEpoch;
 try{const res=await fetch("/api/analytics-config",{cache:"no-store"});if(!res.ok)throw Error();const next=await res.json();if(epoch===autoEpoch){autoConfig=next;autoMessage=""}}
 catch(_){if(epoch===autoEpoch){autoConfig=null;autoMessage="Configuración no disponible."}}
 finally{autoReadBusy=false;if(tab==="metrics")renderView()}
}
async function changeAuto(enabled){
 if(autoBusy||!cfg.live||!cfg.token||autoConfig?.available!==true)return;
 if(enabled&&!window.confirm("Activar captura local de tokens en este proyecto? Lee el tramo final del registro de Claude; puede incluir mensajes anteriores de la misma sesión. No guarda prompts ni llama a modelos."))return;
 autoBusy=true;autoEpoch++;autoMessage="";renderView();
 try{const res=await fetch("/api/analytics-config",{method:"POST",headers:{"Content-Type":"application/json","X-Orchestra-Token":cfg.token},body:JSON.stringify({enabled})});
 if(!res.ok)throw Error();autoConfig=await res.json();autoMessage=enabled?"Captura activada. Espera al siguiente turno compatible.":"Captura desactivada. Los registros anteriores se conservan."}
 catch(_){autoMessage="No se pudo confirmar el cambio. Vuelve a abrir Métricas para verificar el estado."}
 finally{autoBusy=false;if(tab==="metrics")renderView();poll()}
}
async function loadDoctor(){
 if(!cfg.live||doctorBusy)return;
 doctorBusy=true;doctorError="";if(tab==="doctor")renderView();
 try{const res=await fetch("/api/doctor",{cache:"no-store"});if(!res.ok)throw Error();doctorData=await res.json()}
 catch(_){doctorError="No se pudo ejecutar Doctor. Se conserva el último resultado, si existe."}
 finally{doctorBusy=false;if(tab==="doctor")renderView()}
}
function renderDoctor(c){
 const head=add(el("div","tool-head"),el("p","muted","Integridad específica de Orchestra, sin llamadas a modelos. Para analizar los prompts, usa Doctor nativo de Claude Code."),action(doctorBusy?"Analizando…":"Comprobar integridad",loadDoctor,!cfg.live||doctorBusy));c.append(head);
 const native="/doctor prompt-audit";
 const copy=action("Copiar comando",async()=>{try{await navigator.clipboard.writeText(native);copy.textContent="Copiado"}catch(_){copy.textContent="Selecciona el comando"}});
 c.append(add(el("div","card"),add(el("div","split"),el("h3","","Auditoría nativa de Claude Code"),pill("DONE","NATIVO")),el("p","body-text","Detecta instrucciones obsoletas, referencias rotas y contradicciones. Ejecuta el comando en la sesión de Claude (v2.1.283 o posterior, claude-api habilitada). Consume tokens; no aplica cambios automáticamente."),el("code","command-code",native),el("p","body-text","Para auditar el plugin, añade la ruta real de su directorio global. Para el entorno general usa /doctor."),copy));
 if(doctorError)c.append(el("p","reason",doctorError));
 if(!doctorData){c.append(el("div","empty",doctorBusy?"Comprobando instalación y referencias…":"Sin informe. Abre el servidor local para ejecutar Doctor."));return}
 const d=doctorData,a=d.audit||{},counts=a.counts||{};
 c.append(add(el("div","grid"),card("Vigentes",counts.OK??"—","Referencia o registro local"),card("Revisar",counts.REVIEW??"—","Personalizados o avisos"),card("Obsoletos",counts.STALE??"—","Versión anterior o asignación desactualizada"),card("Incidencias",counts.ERROR??"—","No verificable o incorrecto")));
 c.append(el("h3","","Entorno local"));
 const env= [["Python",d.python?.supported?d.python.version:"No compatible"],["Claude CLI",d.claude_cli?"Detectado":"No detectado"],["Git",d.git?"Detectado":"No detectado"],["RTK",d.rtk?"Detectado":"No detectado"],["Plugin",d.plugin_manifest?"Manifiesto presente":"Sin manifiesto (posible standalone)"]];
 table(c,["Componente","Estado"],env);
 c.append(el("h3","","Prompts y registros"));
 c.append(el("p","muted","Referencia: "+(a.reference||"—")+" · Versiones remotas no comprobadas. "+(a.note||"")));
 const labels={OK:"Vigente",REVIEW:"Revisar",STALE:"Obsoleto",ERROR:"Incidencia"};
 const state={OK:"DONE",REVIEW:"PENDING",STALE:"BLOCKED",ERROR:"FAILED"};
 table(c,["Nombre","Tipo","Ámbito","Estado","Diagnóstico","Tamaño"],(a.rows||[]).map(r=>[r.name,r.kind,r.scope,pill(state[r.status]||"PENDING",labels[r.status]||r.status),[r.message,...(r.details||[])].join(" · "),size(r.bytes)]));

}
function renderWiki(c){
 const en=wikiLang==="en",t=(es,eng)=>en?eng:es;
 $("view-title").textContent=t("Wiki de comandos","Command wiki");$("view-desc").textContent=t("Consulta los comandos de Orchestra y de Claude Code nativo.","Browse Orchestra and native Claude Code commands.");
 const top=el("div","tool-head");const input=el("input");input.type="search";input.placeholder=t("Buscar un comando…","Search commands…");input.value=wikiSearch;input.setAttribute("aria-label",t("Buscar comando","Search command"));
 const lang=el("select");lang.setAttribute("aria-label",t("Idioma de la wiki","Wiki language"));
 for(const [value,name] of [["es","Español"],["en","English"]]){const opt=el("option","",name);opt.value=value;lang.append(opt)}
 lang.value=wikiLang;lang.onchange=()=>{wikiLang=lang.value;renderView()};
 const mode=action(wikiStandalone?"Standalone":"Plugin Claude",()=>{wikiStandalone=!wikiStandalone;renderView()});add(top,input,add(el("div","wiki-tools"),lang,mode));c.append(top);
 const list=el("div","wiki-list");c.append(list);
 function draw(){
 clear(list);const q=wikiSearch.trim().toLowerCase();const found=(cfg.commands||[]).filter(r=>[r.category,r.skill,r.args,r.title,r.description,r.en?.category,r.en?.title,r.en?.description,r.en_args,r.standalone_skill,(r.native?"/":"/orchestra:")+r.skill].join(" ").toLowerCase().includes(q));
 let cat=null;for(const r of found){const localized=en&&r.en?r.en:r;if(localized.category!==cat){cat=localized.category;list.append(el("h3","",cat))}
 const args=en?r.en_args??r.args:r.args,cmd=(r.native?"/":wikiStandalone?"/":"/orchestra:")+(wikiStandalone&&!r.native?r.standalone_skill||r.skill:r.skill)+(args?" "+args:"");
 const code=el("code","command-code",cmd);
 const copy=action(t("Copiar","Copy"),async()=>{try{await navigator.clipboard.writeText(cmd);copy.textContent=t("Copiado","Copied")}catch(_){copy.textContent=t("Selecciona el texto","Select the text")}});add(list,add(el("div","card wiki-card"),add(el("div","split"),el("strong","",localized.title),copy),code,el("p","body-text",localized.description)))}
 if(!found.length)list.append(el("p","empty",t("Sin coincidencias.","No matches.")))}
 input.oninput=()=>{wikiSearch=input.value;draw()};draw();
 c.append(el("p","muted",t("Los comandos se copian para ejecutarlos en Claude Code; no se ejecutan desde el panel. Sustituye los marcadores entre < > por tus valores.","Copy the commands to run in Claude Code; the panel does not execute them. Replace placeholders in < > with your values.")))
}
function rtkCard(r){const ok=r?.status==="ok";return card("Ahorro RTK (estimado)",ok?"~"+r.saved.toLocaleString("es")+" tokens":"—",ok?Math.round(r.saved*100/(r.before||1))+" % de la salida de "+r.commands+" comandos; no es consumo medido":({empty:"Sin comandos registrados en esta carpeta",absent:"RTK no detectado",unreadable:"RTK no devuelve cifras"})[r?.status]||"Sin datos")}
function renderMetrics(c){const grid=el("div","grid"),cache=data.memory.cache,m=data.metrics||{},o=m.observed||{},checks=data.tasks.flatMap(t=>t.checks||[]);
c.append(el("h3","","Ejecución registrada"));
c.append(add(el("div","grid"),card("Comprobaciones aprobadas",checks.filter(k=>k.exit_code===0).length,"Según recibos actuales"),card("Comprobaciones fallidas",checks.filter(k=>k.exit_code!=null&&k.exit_code!==0).length,"Según recibos actuales"),card("Intentos",data.tasks.reduce((n,t)=>n+t.attempts,0),"Reservas realizadas")));
c.append(el("h3","","Uso automático de Claude · experimental"));
renderAuto(c);
c.append(add(el("div","grid"),card("Tokens observados",o.tokens??"—","Entrada "+(o.input_tokens??"—")+" · salida "+(o.output_tokens??"—")),card("Caché observada",o.cache_read_tokens==null||o.cache_write_tokens==null?"—":o.cache_read_tokens+o.cache_write_tokens,"Lectura "+(o.cache_read_tokens??"—")+" · escritura "+(o.cache_write_tokens??"—")),card("Mensajes medidos",o.responses??0,"Identificadores deduplicados")));
if(Object.keys(o.models||{}).length)table(c,["Modelo observado","Mensajes","Entrada","Salida","Caché lectura","Caché escritura"],Object.entries(o.models).map(([k,v])=>[k,v.responses,v.input_tokens,v.output_tokens,v.cache_read_tokens,v.cache_write_tokens]));
c.append(el("h3","","Importaciones y métricas locales"));
add(grid,
card("Tokens importados (entrada + salida)",m.tokens??"—",m.usage_samples?(m.manual_samples??m.usage_samples)+" manual(es) · "+(m.cli_sessions??0)+" CLI; excluye caché":"Sin mediciones reales registradas"),
card("Caché importada de modelo",m.cache_read_tokens==null||m.cache_write_tokens==null?"—":m.cache_read_tokens+m.cache_write_tokens,m.usage_samples?"Lectura "+(m.cache_read_tokens??"—")+" · escritura "+(m.cache_write_tokens??"—"):"Sin mediciones reales registradas"),
card("Llamadas finalizadas al destilador",m.provider_calls??"—",m.provider_errors==null?"Sin datos":m.provider_errors+" errores registrados"),
card("Aciertos de caché",m.cache_hits??"—","Resultados reutilizados por el script"),
card("Contextos preparados",m.contexts??"—",m.context_bytes==null?"Sin datos":size(m.context_bytes)+" de paquetes; no son tokens ni invocaciones"),
card("Reintentos registrados",data.tasks.reduce((n,t)=>n+Math.max(0,t.attempts-1),0),"Intentos adicionales"),
card("Entradas de caché",cache?cache.entries:"—",cache?size(cache.bytes)+" en disco; incluye entradas expiradas":"No disponible"),
card("Coste estimado CLI",m.cli_cost_usd==null?"—":"$"+m.cli_cost_usd.toFixed(4),m.cli_sessions?m.cli_sessions+" sesión(es) importada(s); no es factura":"Sin resultado CLI importado"),rtkCard(m.rtk));c.append(grid);
if(Object.keys(m.providers||{}).length)table(c,["Proveedor","Llamadas","Errores","Aciertos"],Object.entries(m.providers).map(([k,v])=>[k,v.calls,v.errors,v.hits]));
if(Object.keys(m.routes||{}).length)table(c,["Modelo recomendado","Paquetes","Volumen"],Object.entries(m.routes).map(([k,v])=>[k,v.count,size(v.bytes)]))}
function renderMemory(c){table(c,["Archivo","Tamaño","Actualización"],data.memory.files.map(f=>[f.path,f.missing?"No encontrado":size(f.bytes),f.missing?"—":localTime(f.updated)]))}
function renderGit(c){if(!data.git.available){c.append(el("div","empty","Git no disponible, desactivado o sin HEAD."));return}const g=data.git;c.append(add(el("div","grid"),card("Rama",g.branch,"HEAD "+g.head),card("Archivos modificados",g.total,"Se muestran hasta 150 entradas")));if(g.files.length)table(c,["Estado","Ruta","Origen"],g.files.map(f=>[f.status,f.path,f.from||"—"]));else c.append(el("div","empty","Árbol de trabajo limpio."))}
function renderActivity(){const box=clear($("activity"));box.className="activity";box.append(el("h2","","Actividad reciente"));const list=el("div","event-list");if(!data.events.length)list.append(el("p","empty","Sin eventos registrados"));data.events.slice(0,15).forEach(e=>{const kind=e.event.toUpperCase();const state=kind==="START"?"RUNNING":kind==="RECOVER"?"FAILED":kind==="RETRY"?"PENDING":kind==="SKIP"?"SKIPPED":kind;const text=add(el("div","event-text"),el("strong","",e.id+" · "+e.event),el("p","",e.reason));add(list,add(el("div","event"),pill(state,e.event),text,el("div","time",localTime(e.at))))});box.append(list)}
function renderView(){if($("live-note"))$("live-note").hidden=true;const c=$("view");if(tab!=="board"||c.firstElementChild?.className!=="board")clear(c);$("view-title").textContent=views[tab][0];$("view-desc").textContent=views[tab][1];$("filters").hidden=tab!=="board";if(tab==="doctor"){renderDoctor(c);return}if(tab==="wiki"){renderWiki(c);return}if(!data){if(tab==="metrics")renderAuto(c);c.append(el("div","empty","Esperando un estado válido."));return}({board:renderBoard,agents:renderAgents,tests:renderTests,metrics:renderMetrics,memory:renderMemory,git:renderGit}[tab])(c)}
function inspectorSection(h,content){const s=el("section","detail-section");s.append(el("h3","",h));if(content instanceof Node)s.append(content);else s.append(el("p","",content||"—"));return s}
function openInspector(id){selected=id;drawInspector();if(!$("inspector").open)$("inspector").showModal()}
function drawInspector(){const t=data?.tasks.find(x=>x.id===selected);if(!t){$("inspector").close();selected=null;return}const b=clear($("inspect-body"));add(b,add(el("div","split"),el("span","task-id",t.id),pill(t.state)),el("h2","inspect-title",t.title));const grid=el("div","details-grid");[["Rol base",t.agent],["Agente seleccionado",t.specialist||t.agent],["Modelo declarado",t.model||"—"],["Modelo recomendado",t.recommended_model||"—"],["Intentos",t.attempts+"/"+data.max_attempts],["Duración observada",fmtTime(t.duration)]].forEach(([k,v])=>grid.append(add(el("div","detail"),el("small","",k),el("strong","",v))));b.append(grid);
if(t.specialist_issue)b.append(inspectorSection("Registro del especialista",t.specialist_issue));
if(t.skills?.length)b.append(inspectorSection("Skills asignadas",t.skills.join(", ")));
if(t.skill_issue)b.append(inspectorSection("Registro de skills",t.skill_issue));
add(b,inspectorSection("Criterio de aceptación",t.acceptance),inspectorSection("Dependencias",t.depends.join(", ")||"Ninguna"),inspectorSection("Disponibilidad",t.reason||(t.ready?"Disponible para reservar ahora":"Consultar estado")));
for(const [label,paths] of [["Lectura",t.reads],["Escritura",t.writes]]){const box=el("div");paths.forEach(p=>box.append(el("div","path",p)));if(!paths.length)box.append(el("p","muted","Ninguno"));b.append(inspectorSection(label,box))}
const checks=el("div");t.checks.forEach(k=>{const row=add(el("div","split"),el("span","",k.name),pill(k.exit_code===null?"PENDING":k.exit_code===0?"DONE":"FAILED",k.exit_code===null?"Sin resultado":"Exit "+k.exit_code));checks.append(row);if(k.evidence)checks.append(el("p","body-text",k.evidence))});add(b,inspectorSection("Comprobaciones",checks),inspectorSection("Recibo",t.receipt))}
function snapshotSignature({updated,...state}){return JSON.stringify(state)}
function render(newData){const signature=snapshotSignature(newData);const changed=signature!==lastSignature;data=newData;$("project").textContent=data.project;$("source").textContent=data.source;$("last-sync").textContent="Lectura "+localTime(data.updated)+" · Estado modificado "+localTime(data.state_updated)+(data.metadata_updated?" · Metadatos "+localTime(data.metadata_updated):"");if(changed){renderHeader();if(tab!=="doctor"&&tab!=="wiki")renderView();renderActivity();if(selected)drawInspector();lastSignature=signature}}
let queuedRefresh=false;
async function poll(force=false){
 if(!cfg.live)return;
 if(busy){if(force===true)queuedRefresh=true;return}
 busy=true;
 const controller=new AbortController();
 const timeout=setTimeout(()=>controller.abort(),12000);
 try{const res=await fetch(force===true?"/api/state?refresh=1":"/api/state",{cache:"no-store",signal:controller.signal});const obj=await res.json();if(!res.ok)throw Error(obj.error||"Error al leer estado");render(obj);if(tab==="metrics"&&(force===true||(!autoBusy&&autoConfig&&autoConfig.enabled!==obj.metrics?.auto_transcript_enabled)))loadAuto();alertMsg("");status("live","Monitor activo")}catch(e){status("error",data?"Datos desactualizados":"Sin estado");alertMsg((data?"Se mantiene la última lectura válida. ":"")+(e.message||"Conexión no disponible"));}finally{clearTimeout(timeout);busy=false;if(queuedRefresh){queuedRefresh=false;poll(true)}}}
document.querySelectorAll(".nav[data-tab]").forEach(b=>b.onclick=()=>{tab=b.dataset.tab;document.querySelectorAll(".nav").forEach(x=>{x.classList.toggle("active",x===b);if(x===b)x.setAttribute("aria-current","page");else x.removeAttribute("aria-current")});renderView();if(tab==="doctor"&&!doctorData)loadDoctor();if(tab==="metrics")loadAuto()});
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
if(cfg.live){renderView();poll();setInterval(()=>{if(!document.hidden)poll()},2000);document.addEventListener("visibilitychange",()=>{if(!document.hidden)poll(true)});window.addEventListener("online",()=>poll(true))}else{status("","Instantánea");$("refresh").disabled=true;if(cfg.snapshot)render(cfg.snapshot);else renderView();alertMsg("Instantánea fija. Inicia el servidor con --serve para actualización automática.")}
