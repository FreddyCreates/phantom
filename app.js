"use strict";
const $=s=>document.getElementById(s);let token="",state=null,mode="chat",timer=null,view="home",selectedFile=null,selectedProject=null,workspaceEpoch=0,activeSpeech=null,busy=false,pendingSend=null,recorder=null,recordTimer=null,playing=null,voiceEpoch=0;
const uid=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,"0")).join("");
function el(tag,t,cls){const n=document.createElement(tag);if(t!==undefined)n.textContent=t;if(cls)n.className=cls;return n}
function button(t,fn,cls){const n=el("button",t,cls);n.onclick=fn;return n}
async function api(path,body){const init={headers:{Authorization:"Bearer "+token}};if(body){init.method="POST";init.headers["Content-Type"]="application/json";init.body=JSON.stringify(body)}const r=await fetch(path,init);const data=await r.json();if(!r.ok)throw Error(data.error||"Request failed");return data}
const selectedMemory=new Set(),selectedHistory=new Set();
function show(v){view=v;document.querySelectorAll(".view").forEach(x=>x.hidden=x.id!==v);document.querySelectorAll(".navlink").forEach(x=>x.classList.toggle("active",x.dataset.view===v));$("heading").textContent=({home:"Today",files:"My work",memory:"Memory",tasks:"Tasks"})[v]}
function setMode(m){mode=m;document.querySelectorAll(".mode").forEach(x=>x.classList.toggle("selected",x.dataset.mode===mode));$("query-wrap").hidden=!["research","sources"].includes(mode);$("context-picker").hidden=mode==="sources";$("prompt").placeholder=mode==="research"?"Describe the paper you want Phantom to research and write…":mode==="work"?"Describe the finished document you need…":mode==="build"?"Describe the static website or dashboard to build…":"What do you want to do?";$("send").disabled=false}
function mini(parent,t,small,fn){const n=el(fn?"button":"div",t,"mini");if(small)n.append(el("small",small));if(fn)n.onclick=fn;parent.append(n)}
function markdown(value){const n=el("div",undefined,"answer");for(const line of value.split(/\n/)){if(!line.trim()){n.append(el("div",undefined,"space"));continue}const h=line.match(/^#{1,4}\s+(.+)$/);if(h){n.append(el("h3",h[1]));continue}if(/^[-*]\s/.test(line)){n.append(el("div","• "+line.slice(2),"bullet"));continue}n.append(el("div",line.replace(/\*\*([^*]+)\*\*/g,"$1"),"para"))}return n}
function stopAudio(){voiceEpoch++;if("speechSynthesis" in window)window.speechSynthesis.cancel();if(playing){playing.pause();playing=null}}
async function speak(t,id){stopAudio();if(state?.voice&&id&&window.confirm("Read the first portion using the configured voice provider? This sends reply text to that service.")){const epoch=voiceEpoch;try{const r=await fetch("/api/speak",{method:"POST",headers:{Authorization:"Bearer "+token,"Content-Type":"application/json"},body:JSON.stringify({id,consent:true})});if(!r.ok)throw Error("Voice service unavailable");const blob=await r.blob();if(epoch!==voiceEpoch||!token)return;const url=URL.createObjectURL(blob);playing=new Audio(url);playing.onended=()=>URL.revokeObjectURL(url);await playing.play();return}catch(e){$("send-error").textContent=e.message;return}}if(!("speechSynthesis" in window))return;const u=new SpeechSynthesisUtterance(t.slice(0,8000));u.rate=1;window.speechSynthesis.speak(u)}
async function recordVoice(){if(recorder){recorder.stop();return}if(!navigator.mediaDevices||!window.MediaRecorder){$("send-error").textContent="Microphone recording unavailable; use keyboard dictation.";return}if(!window.confirm("Send a short microphone recording to the configured voice provider for transcription? Review before sending."))return;stopAudio();const epoch=voiceEpoch;try{const stream=await navigator.mediaDevices.getUserMedia({audio:true});if(epoch!==voiceEpoch||!token){stream.getTracks().forEach(t=>t.stop());return}const mime=["audio/webm","audio/mp4","audio/ogg"].find(s=>MediaRecorder.isTypeSupported(s));const rec=new MediaRecorder(stream,mime?{mimeType:mime}:undefined);recorder=rec;let chunks=[];rec.ondataavailable=e=>{chunks.push(e.data)};rec.onstop=async()=>{clearTimeout(recordTimer);stream.getTracks().forEach(t=>t.stop());recorder=null;$("voice").textContent="◉ Voice";if(epoch!==voiceEpoch||!token)return;const b=new Blob(chunks,{type:(rec.mimeType||mime).split(";")[0]});if(b.size>500000){$("send-error").textContent="Recording too large. Record a shorter message.";return}try{const r=await fetch("/api/transcribe",{method:"POST",headers:{Authorization:"Bearer "+token,"Content-Type":b.type,"X-Voice-Consent":"yes"},body:b});const result=await r.json();if(!r.ok)throw Error(result.error);if(epoch!==voiceEpoch||!token)return;$("prompt").value+=($("prompt").value?" ":"")+result.transcript;$("prompt").focus()}catch(e){$("send-error").textContent=e.message}};rec.start();recordTimer=setTimeout(()=>{if(rec.state==="recording")rec.stop()},20000);$("voice").textContent="■ Stop recording"}catch(e){$("send-error").textContent="Microphone unavailable. Use keyboard dictation."}}

function contextOptions(){
 const n=$("context-options");n.replaceChildren();
 function row(kind,r,title,body,set){const d=el("details"),summ=el("summary",title),l=el("label"),box=el("input");box.type="checkbox";box.checked=set.has(r.id);box.setAttribute("aria-label","Include "+title);box.dataset.contextKind=kind;box.dataset.contextId=r.id;box.onchange=()=>{if(box.checked)set.add(r.id);else set.delete(r.id)};l.append(box,document.createTextNode(" Include this "+kind));d.append(summ,l,el("p",body));n.append(d)}
 for(const r of state.memory.slice(0,20))row("memory",r,r.value.slice(0,80),r.value,selectedMemory)
 for(const r of state.jobs.filter(j=>j.state==="complete"&&j.answer&&["chat","research","work","build"].includes(j.mode)).slice(-8).reverse())row("conversation",r,r.prompt.slice(0,80),r.prompt+"\n\n"+r.answer,selectedHistory)
 if(!n.children.length)n.append(el("p","No saved context yet."));
}
function render(){
 const c=$("conversation"),jobs=state.jobs;c.replaceChildren();$("welcome").hidden=jobs.length>0;
 for(const j of jobs){const m=el("article",undefined,"message");m.append(el("div",j.prompt,"user"));const by=el("div",undefined,"byline");by.append(el("strong","Phantom"),el("span",j.model||j.mode));m.append(by);
 if(j.answer){m.append(markdown(j.answer));if(j.model_receipt)m.append(el("small","Route "+j.model_receipt.route+" • provider-reported cost $"+j.model_receipt.reported_cost_usd));by.append(button("Listen",()=>speak(j.answer,j.id)),button("Stop audio",stopAudio))}
 else if(j.state==="complete")m.append(el("p","Source collection saved to My work."));
 else {const msg=({queued:"I’ll start working on that.",retrieving:"Looking for relevant scholarly sources…",ready:"Sources found. Preparing the draft…",generating:"Working on your request…",cancelled:"Stopped.",interrupted:"Interrupted. Send again if you want to retry.",failed:j.error})[j.state];m.append(el("div",msg||j.error||j.state,"status"))}
 if(["queued","retrieving","ready","generating"].includes(j.state))by.append(button("Stop",async()=>{await api("/api/stop",{id:j.id});await refresh()}))
 if(j.sources){for(const s of j.sources.sources){const a=el("a",s.id+" · "+s.title+" ("+s.basis+")","source");if(/^https:\/\/(doi\.org|europepmc\.org|arxiv\.org|www\.microsoft\.com|files\.usenix\.org)\//.test(s.url)){a.href=s.url;a.target="_blank";a.rel="noopener noreferrer"}m.append(a)}m.append(el("small",j.sources.coverage.map(x=>x.provider+": "+x.status).join(" · ")))}
 const f=state.files.find(f=>f.id===j.id),p=state.projects.find(p=>p.id===j.id);if(f)m.append(button("Open finished file →",()=>openFile(f.id)));if(p)m.append(button("Open project →",()=>openProject(p.id)));c.append(m)}
 $("model-status").textContent=state.model?"Model connector configured • Free route":"Source discovery available • Model not connected";
 $("progress").replaceChildren();const active=jobs.filter(j=>["queued","retrieving","ready","generating"].includes(j.state));if(active.length)for(const j of active)mini($("progress"),j.prompt.slice(0,90),j.state);else mini($("progress"),"No active requests","Ready when you are.");
 $("file-list").replaceChildren();$("quick-files").replaceChildren();for(const f of state.files){const b=button(f.name,()=>openFile(f.id),"record");b.append(el("small",new Date(f.created*1000).toLocaleString()));$("file-list").append(b)}if(!state.files.length)$("file-list").append(el("p","Your completed documents will appear here."));for(const f of state.files.slice(0,6))mini($("quick-files"),f.name,"View saved document",()=>openWorkspaceFile(f.id));if(!state.files.length)mini($("quick-files"),"No documents yet.");
 $("memory-list").replaceChildren();$("quick-memory").replaceChildren();for(const r of state.memory)$("memory-list").append(el("div",r.value,"record"));for(const r of state.memory.slice(0,3))mini($("quick-memory"),r.value);if(!state.memory.length)mini($("quick-memory"),"Nothing saved yet.");
 $("task-list").replaceChildren();for(const t of state.tasks){const n=el("div",undefined,"record");n.append(el("span",(t.done?"✓ ":"○ ")+t.value));if(!t.done)n.append(button("Complete",async()=>{await api("/api/done",{id:t.id});await refresh()}));$("task-list").append(n)}
 $("project-list").replaceChildren();for(const p of state.projects)mini($("project-list"),p.title,"Static source • "+p.files.length+" files",()=>openProject(p.id))
 contextOptions();setMode(mode);
}
async function refresh(){if(!token||busy)return;busy=true;try{state=await api("/api/state");render();clearTimeout(timer);if(state.jobs.some(j=>["queued","retrieving","ready","generating"].includes(j.state))&&!document.hidden)timer=setTimeout(refresh,1800)}catch(e){$("send-error").textContent=e.message}finally{busy=false}}
async function unlock(){token=$("key").value.trim();try{state=await api("/api/state");$("key").value="";$("gate").hidden=true;$("desk").hidden=false;render();await refresh()}catch(e){token="";$("gate-error").textContent=e.message}}
function lock(){clearTimeout(timer);workspaceEpoch++;clearWorkspace();closeWorkspace();token="";state=null;selectedFile=null;pendingSend=null;selectedMemory.clear();selectedHistory.clear();$("context-options").replaceChildren();$("context-picker").open=false;$("desk").hidden=true;$("gate").hidden=false;$("conversation").replaceChildren();$("file-content").textContent="";$("file-preview").hidden=true;stopAudio();if(activeSpeech){activeSpeech.abort();activeSpeech=null;}$( "voice-status").textContent="";$("voice").textContent="◉ Voice";if(recorder&&recorder.state==="recording")recorder.stop();$("prompt").value="";$("query").value="";$("consent").checked=false;show("home")}
function openWorkspace(){ $("workspace").classList.add("workspace-open"); $("workspace-artifacts").click() }
function closeWorkspace(){$("workspace").classList.remove("workspace-open")}
function clearWorkspace(){selectedProject=null;$("project-frame").srcdoc="";$("project-preview").hidden=true;$("project-code").textContent="";$("project-receipt-panel").textContent="";$("workspace-doc-content").textContent="";$("workspace-doc").hidden=true;$("project-list").replaceChildren();$("quick-files").replaceChildren();}
$("workspace-mobile").onclick=openWorkspace;$("workspace-close").onclick=closeWorkspace;
$("workspace-artifacts").onclick=()=>{$("artifact-panel").hidden=false;$("status-panel").hidden=true;$("workspace-artifacts").classList.add("primary");$("workspace-status").classList.remove("primary")};
$("workspace-status").onclick=()=>{$("artifact-panel").hidden=true;$("status-panel").hidden=false;$("workspace-artifacts").classList.remove("primary");$("workspace-status").classList.add("primary")};
function projectTab(tab){for(const t of ["screen","source","receipt"]){$("project-"+t+"-panel").hidden=t!==tab;$("project-"+t).classList.toggle("primary",t===tab)}}
for(const t of ["screen","source","receipt"])$("project-"+t).onclick=()=>projectTab(t);
async function openProject(id){
 const epoch=++workspaceEpoch,t=token;try{const result=await api("/api/project/"+id);if(epoch!==workspaceEpoch||t!==token||!token)return;
 selectedProject=result;openWorkspace();$("workspace-doc").hidden=true;$("project-preview").hidden=false;$("project-title").textContent=result.manifest.title;$("project-summary").textContent=result.manifest.summary;
 $("project-frame").srcdoc=result.preview;
 $("project-file-tabs").replaceChildren();
 for(const path of ["index.html","style.css","app.js"]){$("project-file-tabs").append(button(path,()=>{$("project-code").textContent=result.project.files[path]}))}
 $("project-code").textContent=result.project.files["index.html"];$("project-receipt-panel").textContent=JSON.stringify(result.manifest,null,2);projectTab("screen");
 }catch(e){if(epoch===workspaceEpoch)$("send-error").textContent=e.message}
}
async function openWorkspaceFile(id){const epoch=++workspaceEpoch,t=token;try{const file=await api("/api/file/"+id);if(epoch!==workspaceEpoch||t!==token||!token)return;openWorkspace();$("project-preview").hidden=true;$("project-frame").srcdoc="";selectedProject=null;$("workspace-doc").hidden=false;$("workspace-doc-name").textContent=file.name;$("workspace-doc-content").textContent=file.content}catch(e){if(epoch===workspaceEpoch)$("send-error").textContent=e.message}}
$("project-zip").onclick=async()=>{if(!selectedProject)return;const epoch=workspaceEpoch,t=token;try{const r=await fetch("/api/project/"+selectedProject.id+"/zip",{headers:{Authorization:"Bearer "+t}});if(!r.ok)throw Error("Project download unavailable");const blob=await r.blob();if(epoch!==workspaceEpoch||t!==token||!token)return;const url=URL.createObjectURL(blob),a=el("a");a.href=url;a.download="phantom-project.zip";a.click();setTimeout(()=>URL.revokeObjectURL(url),500)}catch(e){$("send-error").textContent=e.message}};
async function openFile(id){try{selectedFile=await api("/api/file/"+id);show("files");$("filename").textContent=selectedFile.name;$("file-content").textContent=selectedFile.content;$("file-preview").hidden=false;$("download-pdf").hidden=!state.pdf}catch(e){$("send-error").textContent=e.message}}
$("download").onclick=()=>{if(!selectedFile)return;const url=URL.createObjectURL(new Blob([selectedFile.content],{type:"text/markdown"}));const a=el("a");a.href=url;a.download=selectedFile.name;a.click();setTimeout(()=>URL.revokeObjectURL(url),500)}
$("download-pdf").onclick=async()=>{if(!selectedFile)return;try{const r=await fetch("/api/file/"+selectedFile.id+"/pdf",{headers:{Authorization:"Bearer "+token}});if(!r.ok)throw Error("PDF rendering unavailable");const u=URL.createObjectURL(await r.blob());const a=el("a");a.href=u;a.download=selectedFile.name.replace(/\.md$/,".pdf");a.click();setTimeout(()=>URL.revokeObjectURL(u),500)}catch(e){$("send-error").textContent=e.message}};
$("unlock").onclick=unlock;$("key").onkeydown=e=>{if(e.key==="Enter")unlock()};$("lock").onclick=lock;$("mobile-lock").onclick=lock;
document.querySelectorAll(".navlink").forEach(x=>x.onclick=()=>show(x.dataset.view));document.querySelectorAll(".mode").forEach(x=>x.onclick=()=>setMode(x.dataset.mode));document.querySelectorAll("[data-example]").forEach(x=>x.onclick=()=>{setMode(x.dataset.example);$("prompt").focus()});
$("send").onclick=async()=>{if(activeSpeech||recorder){if(activeSpeech)activeSpeech.stop();else recorder.stop();$("send-error").textContent="Review the voice draft, then tap Send.";return}const p=$("prompt").value.trim();if(!p)return;$("send-error").textContent="";try{$("send").disabled=true;let actualMode=mode,actualPrompt=p;if(mode==="chat"){const m=p.match(/^(remember(?: that)?|add (?:a )?task|remind me to)[: ]+(.+)$/i);if(m){actualMode=/^remember/i.test(m[1])?"remember":"task";actualPrompt=m[2]}}const query=$("query").value.trim()||undefined;const withContext=["chat","research","work","build"].includes(actualMode);const memory_ids=withContext?[...selectedMemory].sort():[],history_ids=withContext?[...selectedHistory].sort():[];const fingerprint=JSON.stringify([actualMode,actualPrompt,query,memory_ids,history_ids]);if(!pendingSend||pendingSend.fingerprint!==fingerprint)pendingSend={id:uid(),fingerprint};await api("/api/ask",{id:pendingSend.id,mode:actualMode,prompt:actualPrompt,query,memory_ids,history_ids,consent:$("consent").checked});pendingSend=null;selectedMemory.clear();selectedHistory.clear();$("context-picker").open=false;$("consent").checked=false;$("prompt").value="";await refresh();setTimeout(()=>$("composer").scrollIntoView({block:"end",behavior:"smooth"}),100)}catch(e){$("send-error").textContent=e.message}finally{setMode(mode)}};
for(const [id,input,path] of [["save-memory","memory-input","/api/memory"],["add-task","task-input","/api/task"]])$(id).onclick=async()=>{try{await api(path,{id:uid(),value:$(input).value});$(input).value="";await refresh()}catch(e){alert(e.message)}};
$("voice").onclick=()=>{
 if(state?.voice){recordVoice();return}
 const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
 if(!Speech||!window.PocketVoiceTurn||!window.PhantomVoiceDraft){$("send-error").textContent="Speech recognition isn't available in this browser. Use your phone keyboard microphone or type.";return}
 if(activeSpeech){activeSpeech.stop();return}
 if(!window.confirm("Use this browser’s speech recognition service? Audio may be processed by your browser provider. You review the transcript before sending."))return;
 stopAudio();const rec=new Speech(),draft=window.PhantomVoiceDraft.createVoiceDraft(window.PocketVoiceTurn), started=Date.now();
 rec.lang=navigator.language||"en-US";rec.interimResults=true;rec.continuous=true;
 let timer=null,stopping=false,closed=false,cancelled=false;
 const clear=()=>{if(timer!==null)clearInterval(timer);timer=null};
 const release=()=>{clear();if(activeSpeech===control){activeSpeech=null;$("voice").textContent="◉ Voice"}};
 function finish(){
   if(closed)return;closed=true;release();if(cancelled||!token){draft.cancel();return}
   const result=draft.finish();if(result?.text){$("prompt").value+=($("prompt").value?" ":"")+result.text;$("prompt").focus();$("voice-status").textContent=result.incomplete||result.hasInterim?"Draft captured. Continue speaking or edit before sending.":"Voice draft ready. Edit or tap Send."}
   else $("voice-status").textContent="No words captured. Try voice again or type.";
 }
 const control={
  stop(){if(stopping||closed)return;stopping=true;clear();$("voice-status").textContent="Finishing voice draft…";try{rec.stop()}catch{finish()}},
  abort(){cancelled=true;draft.cancel();clear();try{rec.abort()}catch{};finish()}
 };
 activeSpeech=control;
 rec.onspeechstart=()=>{if(!closed)draft.speech(true)};
 rec.onspeechend=()=>{if(!closed)draft.speech(false)};
 rec.onresult=e=>{if(closed||cancelled)return;draft.results(e.results);$("voice-status").textContent=draft.transcript()||"Listening…"};
 rec.onend=finish;
 rec.onerror=()=>{if(cancelled)return;finish();$("send-error").textContent="Voice capture ended. Review any saved draft or use keyboard dictation."};
 try{
   rec.start();$("voice").textContent="■ Finish voice";$("voice-status").textContent="Listening through pauses…";
   timer=setInterval(()=>{if(closed)return;const d=draft.decision();if(d.end||Date.now()-started>=60000)control.stop()},150)
 }catch(e){control.abort();$("send-error").textContent="Could not start microphone."}
};
document.addEventListener("visibilitychange",()=>{clearTimeout(timer);if(!document.hidden&&token)refresh()});
