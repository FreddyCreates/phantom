"use strict";
const $=id=>document.getElementById(id);
const task={
 research:{prompt:"Find sources on durable workflow replay and intent logging.",scope:"The fixed search terms “durable workflow replay intent logging” go to Crossref and Europe PMC. No personal context is sent."},
 browser:{prompt:"Create a reading plan in the local Notes browser.",scope:"Open the owned offline fixture, enter the fixed plan, read it back and capture the actual screen. No website or personal data is accessed."},
 build:{prompt:"Build a daily focus dashboard.",scope:"A fixed fictional prototype request goes to the reviewed zero-cost model. The generated code is never executed."}
};
let selectedKind=null,session=false,state=null,selectedArtifact=null,interval=null,activeSpeech=null,modelEnabled=false,browserEnabled=false,sending=false,sample=null;
const call=async(path,body)=>{const r=await fetch(path,body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});const data=await r.json();if(!r.ok){const e=Error(data.error||"Request unavailable");e.status=r.status;throw e}return data};
function setView(view){$("app").dataset.view=view;$("mobile-chat").classList.toggle("active",view==="chat");$("mobile-workspace").classList.toggle("active",view==="work");if(view==="work")$("work-dot").hidden=true}
$("mobile-chat").onclick=$("workspace-close").onclick=()=>setView("chat");$("mobile-workspace").onclick=$("header-workspace").onclick=()=>setView("work");
$("header-details").onclick=()=>{$("about").hidden=!$("about").hidden;$("about").open=!$("about").hidden};
function setModel(value){modelEnabled=!!value;$("build-subtitle").textContent=modelEnabled?"Create a static app":"Explore an example";$("provider-status").textContent=modelEnabled?"Free model configured":"Public research";}
function setBrowser(value){browserEnabled=!!value;$("browser-subtitle").textContent=browserEnabled?"Offline Notes":"Runtime unavailable";updateSend()}
function statusText(t){$("status").textContent=t}
function showKind(k,keepDraft=false){if(!keepDraft){$("voice-draft").value="";$("review-draft").hidden=true}selectedKind=k;for(const name of ["research","build","browser"])$(name).classList.toggle("selected",name===k);$("clear").hidden=!k&&!$("voice-draft").value;$("task-preview").hidden=!k;$("consent").checked=false;const disabled=k==="build"&&!modelEnabled||k==="browser"&&!browserEnabled;$("review").hidden=!k||disabled;$("description").textContent=k?disabled?(k==="browser"?"The offline browser runtime is unavailable.":"Explore the prepared software example."):task[k].prompt:"Choose what you want to do.";$("scope").textContent=k?task[k].scope:"";statusText(disabled?(k==="browser"?"Offline browser currently unavailable.":"Live model currently unavailable."):"");updateSend()}
function updateSend(){const run=state?.runs[selectedKind];$("run").disabled=!!activeSpeech||sending||!selectedKind||!$("consent").checked||!!run||(selectedKind==="build"&&!modelEnabled)||(selectedKind==="browser"&&!browserEnabled)}
$("research").onclick=()=>showKind("research");$("browser").onclick=()=>showKind("browser");
$("build").onclick=()=>{showKind("build");if(!modelEnabled)openArtifact("sample",true)};
$("clear").onclick=()=>{if(activeSpeech)activeSpeech.abort();showKind(null);$("voice-status").textContent="Say “research”, “browser” or “build”"};$("consent").onchange=updateSend;
function line(kind,text,action){const el=document.createElement("div");el.className="message "+kind;if(kind==="agent"){const author=document.createElement("strong");author.textContent="Phantom";el.append(author)}const bubble=document.createElement("div");bubble.className="bubble";bubble.textContent=text;el.append(bubble);if(action){const b=document.createElement("button");b.className="work-link";b.textContent="Open "+(action==="research"?"research":action==="browser"?"browser":"project")+" ↗";b.onclick=()=>openArtifact(action,true);el.append(b);const listen=document.createElement("button");listen.className="listen";listen.textContent="Listen";listen.setAttribute("aria-label","Read this response aloud");listen.onclick=()=>speakLocal(text);el.append(listen)}return el}
function renderConversation(){const runs=state?.runs||{};const names=Object.keys(runs);$("welcome").hidden=names.length>0;$("messages").replaceChildren();for(const name of names){const r=runs[name];$("messages").append(line("user",task[name].prompt));let msg=r.state==="complete"?(name==="research"?r.result.count+(r.result.count===1?" source found.":" sources found.")+" Your source register is ready.":name==="browser"?"Your local Notes browser capture is ready.":"Your static project is ready to inspect.") : r.state==="unavailable"?(r.result?.message||"This workload is unavailable."):r.state==="interrupted"?"This workload was interrupted and did not replay.":r.state==="running"?"Working on it…":"Queued for the demo worker…";$("messages").append(line("agent",msg,r.state==="complete"?name:null));$("live-"+name).disabled=r.state!=="complete"}if(names.length)$("conversation").scrollTop=$("conversation").scrollHeight;updateSend()}
async function refresh(){clearTimeout(interval);interval=null;try{const next=await call("/api/state");session=true;setModel(next.model_enabled);setBrowser(next.browser_enabled);const previous=state?.runs||{};state=next;if(JSON.stringify(previous)!==JSON.stringify(next.runs)||!Object.keys(next.runs).length)renderConversation();else updateSend();for(const name of Object.keys(next.runs)){if(next.runs[name].state==="complete"&&previous[name]?.state!=="complete"){$("work-dot").hidden=false;openArtifact(name,false);if(selectedKind===name)statusText("Work is ready.")}}poll()}catch(e){if(e.status!==401)statusText(e.message);if(e.status===401){session=false;clearTimeout(interval);interval=null}}}
function poll(){if(!interval&&session&&Object.values(state?.runs||{}).some(r=>r.state==="pending"||r.state==="running"))interval=setTimeout(refresh,1800)}
$("run").onclick=async()=>{const k=selectedKind;if(activeSpeech||!k||!$("consent").checked||sending)return;sending=true;updateSend();try{if(!session){await call("/api/session",{});session=true}await call("/api/run",{kind:k,consent:true});await refresh();if(state?.runs[k]?.state!=="complete")statusText("Request received.");}catch(e){statusText(e.message)}finally{sending=false;updateSend()}};
function tab(view){for(const n of ["preview","source","receipts"])$(n).classList.toggle("active",n===view);const work=selectedArtifact?.work;if(!work)return;const project=!!work.preview,isBrowser=selectedArtifact.kind==="browser";$("browser-image").hidden=view!=="preview"||!isBrowser;$("preview-shell").hidden=view!=="preview"||!project;$("frame").hidden=!project;$("document").hidden=view!=="preview"||project||isBrowser;$("receipt").hidden=view==="preview";
 if(view==="source")$("receipt").textContent=project?Object.entries(work.project.files).map(([name,text])=>name+"\n"+"─".repeat(name.length)+"\n"+text).join("\n\n"):work.content;
 if(view==="receipts")$("receipt").textContent=project?JSON.stringify({manifest:work.manifest,...(work.model?{model:work.model,receipt:work.receipt}:{origin:"Prepared example"})},null,2):isBrowser?JSON.stringify({sha256:work.sha256,steps:work.steps,observed:work.observed,width:work.width,height:work.height},null,2):JSON.stringify({sha256:work.sha256,source_count:work.count,observed_at:new Date(work.observed*1000).toISOString(),coverage:work.coverage},null,2);
}
function showArtifact(work,kind,label,download){selectedArtifact={work,kind};for(const id of ["sample","live-research","live-build","live-browser"])$(id).classList.toggle("active",id===(kind==="sample"?"sample":"live-"+kind));$("work").hidden=false;$("empty").hidden=true;$("title").textContent=work.title||work.manifest?.title;$("label").textContent=label;$("download").href=download;$("download").setAttribute("download","");$("filetype").textContent=kind==="browser"?"JPEG · actual capture":work.preview?"3 files · ZIP":"Markdown";$("frame").srcdoc=work.preview||"";$("document").textContent=work.content||"";if(kind==="browser")$("browser-image").src="/api/browser.jpg";else $("browser-image").removeAttribute("src");$("artifact-footer").textContent=kind==="browser"?"Owned offline fixture · no external writes":work.preview?"Static preview · Scripts disabled":"Source register · Review primary sources";tab("preview")}
async function openArtifact(k,showMobile){try{if(k==="sample"){if(!sample)sample=await call("/api/sample");setModel(sample.model_enabled);setBrowser(sample.browser_enabled);showArtifact(sample,k,"Prepared example · Not model-generated","/api/sample.zip")}else{const r=state?.runs[k];if(r?.state!=="complete")return;showArtifact(r.result,k,k==="research"?"Live retrieval · "+r.result.count+" public sources":k==="browser"?"Actual local browser capture · Offline fixture":"Model-built · $0 reported cost",k==="research"?"/api/research.md":k==="browser"?"/api/browser.jpg":"/api/build.zip")}if(showMobile)setView("work")}catch(e){statusText(e.message)}}
$("sample").onclick=()=>openArtifact("sample",true);$("live-research").onclick=()=>openArtifact("research",true);$("live-build").onclick=()=>openArtifact("build",true);$("live-browser").onclick=()=>openArtifact("browser",true);
$("preview").onclick=()=>tab("preview");$("source").onclick=()=>tab("source");$("receipts").onclick=()=>tab("receipts");
// An editable local draft, never sent to the judge API. Only exact reviewed task
// selections cross the existing consent gate; raw speech is never a prompt.
const TASK_WORDS=new Map([
 ["research","research"],["research a topic","research"],["find sources","research"],["find sources on durable workflow replay and intent logging","research"],
 ["browser","browser"],["use the browser","browser"],["open the browser","browser"],["create a reading plan","browser"],["create a reading plan in the local notes browser","browser"],
 ["build","build"],["build a project","build"],["build a daily focus dashboard","build"],["create a dashboard","build"]]);
const stopAudio=()=>{if("speechSynthesis" in window)window.speechSynthesis.cancel()};
function speakLocal(text){
 if(activeSpeech)return;stopAudio();
 const synth=window.speechSynthesis;
 if(!synth||!window.SpeechSynthesisUtterance){$("voice-status").textContent="Playback unavailable.";return}
 const voices=synth.getVoices().filter(v=>v.localService===true);
 if(!voices.length){$("voice-status").textContent="No local playback voice available.";return}
 const voice=voices.find(v=>v.lang.startsWith("en"))||voices[0];const u=new SpeechSynthesisUtterance(text);u.voice=voice;u.lang=voice.lang;u.rate=.96;
 try{synth.speak(u)}catch(_){$("voice-status").textContent="Playback unavailable."}
}
function reviewDraft(){
 if(activeSpeech)return;
 const v=$("voice-draft").value.trim().toLowerCase().replace(/[.!?]+$/,"").replace(/\s+/g," ");
 const k=TASK_WORDS.get(v);showKind(k||null,true);$("review-draft").hidden=!$("voice-draft").value;
 $("clear").hidden=!$("voice-draft").value&&!k;
 $("voice-status").textContent=k?"Task selected. Review and send.":"Choose research, browser, or build.";
}
$("voice-draft").oninput=()=>{showKind(null,true);$("review-draft").hidden=!$("voice-draft").value;$("voice-status").textContent="Review your draft."};
$("voice-draft").onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();reviewDraft()}};
$("review-draft").onclick=reviewDraft;
$("voice").onclick=()=>{
 const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
 if(activeSpeech){activeSpeech.stop();return}
 if(!Speech||!window.PocketVoiceTurn||!window.PhantomVoiceDraft){$("voice-status").textContent="Voice unavailable. Type a task.";return}
 if(!window.confirm("Use browser speech recognition? Audio may be processed by the browser provider. Review before sending."))return;
 stopAudio();const prior=selectedKind===null?$("voice-draft").value.trim():"";showKind(null,true);$("voice-draft").value=prior;
 const combined=(text)=>[prior,text].filter(Boolean).join(" ").slice(0,160);
 const rec=new Speech(),draft=window.PhantomVoiceDraft.createVoiceDraft(window.PocketVoiceTurn),started=Date.now();
 rec.lang=navigator.language||"en-US";rec.interimResults=true;rec.continuous=true;
 let timer=null,stopping=false,closed=false,cancelled=false;
 const clear=()=>{if(timer!==null)clearInterval(timer);timer=null};
 const release=()=>{clear();if(activeSpeech===control){activeSpeech=null;$("voice").classList.remove("recording");$("voice").textContent="◉ Voice";$("voice-draft").readOnly=false;updateSend()}};
 function finish(){
  if(closed)return;closed=true;release();
  if(cancelled){draft.cancel();return}
  const result=draft.finish();
  if(result?.text){$("voice-draft").value=combined(result.text);$("voice-draft").focus();$("review-draft").hidden=false;reviewDraft();
   if(result.incomplete||result.hasInterim){showKind(null,true);$("voice-status").textContent="Continue or edit your draft."}
  }else $("voice-status").textContent="No words captured. Try voice or type.";
 }
 const control={stop(){if(stopping||closed)return;stopping=true;clear();$("voice-status").textContent="Finishing draft…";try{rec.stop()}catch(_){finish()}},abort(){cancelled=true;draft.cancel();clear();try{rec.abort()}catch(_){}finish()}};
 activeSpeech=control;$("voice-draft").readOnly=true;updateSend();
 rec.onspeechstart=()=>{if(!closed)draft.speech(true)};
 rec.onspeechend=()=>{if(!closed)draft.speech(false)};
 rec.onresult=e=>{if(closed||cancelled)return;draft.results(e.results);$("voice-draft").value=combined(draft.transcript());$("clear").hidden=false};
 rec.onend=finish;rec.onerror=()=>{if(cancelled)return;finish();$("voice-status").textContent="Voice ended. Review your draft."};
 try{rec.start();$("voice").textContent="■ Finish voice";$("voice").classList.add("recording");$("voice-status").textContent="Listening through pauses…";timer=setInterval(()=>{if(closed)return;const d=draft.decision();if(d.end||Date.now()-started>=60000)control.stop()},150)}catch(_){control.abort();$("voice-status").textContent="Could not start microphone."}
};
window.addEventListener("pagehide",()=>{if(activeSpeech)activeSpeech.abort();stopAudio()});
(async()=>{showKind(null);await openArtifact("sample",false);await refresh()})();
