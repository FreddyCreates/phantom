"use strict";
const $=id=>document.getElementById(id);
let realtimeVoice=null,realtimeEnabled=false,realtimeAvailable=false,realtimeProposal=null,realtimeThread=null;
const I18N=window.PhantomLocales;
let locale=I18N.DEFAULT,localeExplicit=false,localeStorage=null;
try{localeStorage=window.localStorage;locale=I18N.read(localeStorage);localeExplicit=I18N.valid(localeStorage.getItem("phantom.locale.v1"))}catch{}
const t=k=>I18N.t(locale,k), tr=(k,english)=>locale===I18N.DEFAULT?english:t(k);
// New workspace controls: localized in English, Spanish and Arabic; the
// existing locale dictionary continues covering navigation across all languages.
const deskLabels={
 "es-ES":{fit:"Ajustar",phone:"Teléfono",reload:"Recargar vista",download:"Descargar ZIP",copyFile:"Copiar archivo",copySource:"Copiar código",copied:"Copiado.",clipboard:"Portapapeles no disponible. Usa Descargar.",loading:"Abriendo vista previa…",loadUnavailable:"No se confirmó la vista previa. Revisa el código o recarga.",example:"Ejemplo preparado",capture:"Captura del navegador",project:"Proyecto entregado",research:"Investigación entregada",allFiles:"Todos los archivos",plan:"Plan capturado",register:"Registro de fuentes",actualCapture:"Captura real sin conexión",previewFooter:"Vista previa estática · Scripts desactivados",browserFooter:"Entorno propio sin conexión · Sin escrituras externas",researchFooter:"Registro de fuentes · Revisa fuentes primarias",format:"Formato",files:"Archivos",digest:"Huella del código",deployment:"Despliegue",model:"Modelo",review:"Revisión del código",jpegDigest:"SHA-256 del JPEG",source:"Origen",steps:"Pasos",sources:"Fuentes",markdownDigest:"SHA-256 de Markdown",observed:"Observado",coverage:"Registros de cobertura"},
 "ar-SA":{fit:"ملاءمة",phone:"هاتف",reload:"إعادة تحميل المعاينة",download:"تنزيل ZIP",copyFile:"نسخ الملف",copySource:"نسخ المصدر",copied:"تم النسخ.",clipboard:"الحافظة غير متاحة. استخدم التنزيل.",loading:"جارٍ فتح المعاينة…",loadUnavailable:"لم يتم تأكيد المعاينة. افحص المصدر أو أعد التحميل.",example:"مثال مُعدّ",capture:"لقطة المتصفح",project:"مخرجات المشروع",research:"مخرجات البحث",allFiles:"جميع ملفات المصدر",plan:"الخطة الملتقطة",register:"سجل المصادر",actualCapture:"لقطة فعلية دون اتصال",previewFooter:"معاينة ثابتة · البرامج النصية معطلة",browserFooter:"بيئة محلية دون اتصال · لا كتابة خارجية",researchFooter:"سجل المصادر · راجع المصادر الأولية",format:"التنسيق",files:"الملفات",digest:"بصمة المصدر",deployment:"النشر",model:"النموذج",review:"مراجعة المصدر",jpegDigest:"بصمة SHA-256 للصورة",source:"المصدر",steps:"الخطوات",sources:"المصادر",markdownDigest:"بصمة SHA-256 للمستند",observed:"وقت الرصد",coverage:"سجلات التغطية"}
};
const dt=(key,english)=>deskLabels[locale]?.[key]??english;
// Customer-facing copy is intentionally separate from technical receipts.
const customerEnglish={title:"Meet Phantom",tagline:"Your space to think, create and get things done.",purpose:"Ask a question, research a topic or create a website. Your conversations and saved work are available in this session.",research:"Research with sources",build:"Create and download projects",work:"Find your saved work",session:"You’re using a guest session. Some services have usage limits.",start:"Start a conversation",privacyTitle:"Privacy & service information",privacy:"Avoid sensitive information. Reviewed text sent to Phantom is processed by Meta and saved in your current guest session. Microphone features use device support or send reviewed audio only with consent; device speech may use your speech provider. Recorded transcription sends audio to Meta only after consent, and that transcription service does not retain audio or transcript.",boundaries:"Web reading is limited to supported public sources. Projects are downloadable static websites, not automatically published. Payments and wallet actions are completed by you in Senda; Phantom cannot access your wallet or sign for you.",about:"About Phantom",ready:"Phantom ready",chatUnavailable:"Conversation unavailable",researchReady:"Research ready",buildReady:"Projects ready",publicSource:"Saved public source",extracted:"What the page provided",limited:"This site provided little readable text. Interactive content may require opening the original website.",readable:"Phantom saved the available public page text. This is not an interactive website.",original:"Open original website ↗",ask:"Ask Phantom about this source",capture:"Show saved capture",hideCapture:"Hide saved capture",loadingCapture:"Opening saved capture…",captureUnavailable:"Could not display the saved capture. The source text remains available.",captureNote:"Saved page image · Interactive content may be missing.",sourceFooter:"Saved public page · Open the original site for interactive content.",sourceLabel:"Public source",linkUnavailable:"The original link is not available for this saved result."};
const customerSpanish={title:"Conoce a Phantom",tagline:"Tu espacio para pensar, crear y avanzar.",purpose:"Haz una pregunta, investiga un tema o crea un sitio web. Tus conversaciones y trabajos guardados están disponibles durante esta sesión.",research:"Investiga con fuentes",build:"Crea y descarga proyectos",work:"Encuentra tus trabajos guardados",session:"Estás usando una sesión de invitado. Algunos servicios tienen límites de uso.",start:"Iniciar una conversación",privacyTitle:"Privacidad e información del servicio",privacy:"Evita compartir información sensible. Meta procesa el texto que revisas y envías a Phantom, y se guarda en tu sesión de invitado. Las funciones de micrófono dependen del dispositivo o envían audio revisado con tu consentimiento; la voz del dispositivo puede usar su proveedor. La transcripción de grabaciones solo envía audio a Meta con tu consentimiento, y ese servicio no conserva el audio ni la transcripción.",boundaries:"La lectura web se limita a fuentes públicas compatibles. Los proyectos son sitios web estáticos descargables, no se publican automáticamente. Tú realizas los pagos y las acciones de billetera en Senda; Phantom no puede acceder a tu billetera ni firmar en tu nombre.",about:"Sobre Phantom",ready:"Phantom listo",chatUnavailable:"Conversación no disponible",researchReady:"Investigación lista",buildReady:"Proyectos listos",publicSource:"Fuente pública guardada",extracted:"Contenido disponible de la página",limited:"Este sitio proporcionó poco texto legible. Abre el sitio original para ver el contenido interactivo.",readable:"Phantom guardó el texto público disponible de la página. No es un sitio web interactivo.",original:"Abrir sitio original ↗",ask:"Preguntar a Phantom sobre esta fuente",capture:"Mostrar captura guardada",hideCapture:"Ocultar captura guardada",loadingCapture:"Abriendo captura guardada…",captureUnavailable:"No se pudo mostrar la captura. El texto de la fuente sigue disponible.",captureNote:"Imagen guardada · Puede faltar contenido interactivo.",sourceFooter:"Página pública guardada · Abre el sitio original para ver contenido interactivo.",sourceLabel:"Fuente pública",linkUnavailable:"El enlace original no está disponible para este resultado guardado."};
const customerText=k=>(String(locale).toLowerCase().startsWith("es")?customerSpanish:customerEnglish)[k];
function localizeCustomerInfo(){
 const keys={title:"about-title",tagline:"about-tagline",purpose:"about-purpose",research:"about-research",build:"about-build",work:"about-work",session:"about-session",start:"about-start",privacyTitle:"about-privacy-title",privacy:"about-privacy",boundaries:"about-boundaries"};
 for(const [key,id] of Object.entries(keys))$(id).textContent=customerText(key);
 $("header-details").setAttribute("aria-label",customerText("about"));$("header-details").title=customerText("about");
}
const localizedNodes=[
 [".brand small","personal"],[".chat-title h2","today"],[".welcome h1","heading"],[".welcome p","intro"],
 ["#research strong","research"],["#research small","sources"],["#browser strong","browser"],["#build strong","build"],["#services strong","services"],["#services small","travel"],
 ["#workspace-panel .workspace-title h2","workspace"],["#workspace-home span","work"],["#live-research span","research"],["#live-build span","project"],["#live-browser span","browser"],["#service-tab span","services"],
 ["#preview","preview"],["#source","source"],["#receipts","receipt"],["#file-tree .eyebrow","files"],["#empty .home-heading h3","yourWork"],["#work-empty p","empty"],["#locale-label","language"],["#transcribe","transcribe"],[".footnote","reviewBefore"],["#stop-spoken-reply","stopPlayback"]
];
const originalNodes=new Map(localizedNodes.map(([selector])=>[selector,document.querySelector(selector)?.innerHTML]));
function applyLocale(){
 document.documentElement.lang=locale;document.documentElement.dir=I18N.locales[locale].dir;localizeCustomerInfo();
 for(const [selector,k] of localizedNodes){const el=document.querySelector(selector);if(!el)continue;if(locale===I18N.DEFAULT&&selector===".welcome h1")el.innerHTML=originalNodes.get(selector);else el.textContent=locale===I18N.DEFAULT&&selector==="#live-browser span"?"Notes":locale===I18N.DEFAULT&&selector==="#live-research span"?"Research":t(k)}
 $("locale-picker").setAttribute("aria-label",t("language"));
 $("voice-draft").placeholder=locale===I18N.DEFAULT?"Message Phantom…":t("ask");$("run").setAttribute("aria-label",locale===I18N.DEFAULT?"Send selected task":t("send"));
 for(const [id,k] of [["mobile-chat","chat"],["mobile-workspace","work"]]){const el=$(id),node=[...el.childNodes].find(n=>n.nodeType===3);if(node)node.textContent=t(k);el.setAttribute("aria-label",locale===I18N.DEFAULT?(id==="mobile-chat"?"Conversation":"Workspace"):t(k))}
 for(const [id,k] of [["spoken-replies","spoken"],["include-history","historyConsent"],["record-consent","clipConsent"]])for(const n of $(id).parentElement.childNodes)if(n.nodeType===3)n.textContent=" "+t(k);
 $("locale-picker").title=t("voiceDevice");
 $("preview-fit").textContent=dt("fit","Fit");$("preview-mobile").textContent=dt("phone","Phone");
 $("preview-fit").setAttribute("aria-label",dt("fit","Fit preview"));$("preview-mobile").setAttribute("aria-label",dt("phone","Phone width preview"));
 $("preview-reload").setAttribute("aria-label",dt("reload","Reload static preview"));$("preview-reload").title=dt("reload","Reload static preview");

 $("voice-status").textContent=t("talk");$("review-draft").textContent=tr("review","Review");
}
for(const [id,item] of Object.entries(I18N.locales)){const o=document.createElement("option");o.value=id;o.textContent=item.label;$("locale-picker").append(o)}
$("locale-picker").value=locale;applyLocale();

const task={
 web:{prompt:"Read a reviewed public website.",scope:"One exact public HTTPS page, no login, scripts, external subrequests, or actions. Actual restricted Chromium navigation when available."},
 research:{prompt:"Find sources on durable workflow replay and intent logging.",scope:"The fixed topic goes to Crossref and Europe PMC. Up to two exact open-access article or reviewed publisher PDF reads may follow. No personal context is sent."},
 browser:{prompt:"Create a reading plan in the local Notes browser.",scope:"Open the owned offline fixture, enter the fixed plan, read it back and capture the actual screen. No website or personal data is accessed."},
 build:{prompt:"Build a daily focus dashboard.",scope:"Create an example project from a public brief. Generated source is not executed."}
};
let buildMode="single",sitePage="index.html",selectedFile=null,browserOpen=false,serviceOpen=false,homeOpen=true,selectedKind=null,session=false,state=null,selectedArtifact=null,interval=null,activeSpeech=null,modelEnabled=false,buildAvailable=false,buildProvider=null,browserEnabled=false,chatEnabled=false,chatAvailable=false,chatRemaining=5,chatRequest=null,historyChoice=false,historyMarker=null,draftFinalized=true,localIntent=null,recordedModule=null,recorder=null,recordedClip=null,clipPreviewUrl=null,recordGeneration=0,recordingState="idle",transcribing=false,voiceEnabled=false,voiceAvailable=false,voiceRemaining=0,sending=false,sample=null;
let handsfree=null,hfScope=null,hfHistory=false,hfThread=null,voiceHandoff=null,clearingSession=false;
let activeThread="main",threadLoadedScope=null,threadCreating=false,chatReviewRequired=false,clearedChats=new Set(),clearedWork=new Set(),deviceVoiceChoice="";try{deviceVoiceChoice=localStorage.getItem("phantom-device-voice")||""}catch{}
let presenceSpeaking=false,presenceTerminal=null,presenceTimer=null;const hfActive=()=>!!handsfree?.active();
const conversationVoice=window.PhantomConversationVoice.createVoiceSession({language:()=>locale,voicePreference:()=>deviceVoiceChoice,isBusy:()=>!!activeSpeech||recordingState==="requesting"||recordingState==="recording"||!!recordedClip||transcribing,onStatus:({text,playing})=>{$("spoken-status").textContent=text;$("stop-spoken-reply").hidden=!playing;presenceSpeaking=playing;handsfree?.playbackStatus({text,playing});updatePresence()}});
$("spoken-replies").onchange=()=>{if(!$("spoken-replies").checked)voiceHandoff=null;if(hfActive())handsfree.stop("Conversation stopped; use manual spoken replies.");const value=conversationVoice.setSpokenReplies($("spoken-replies").checked);$("spoken-status").textContent=value?"Only new replies you explicitly send. On-device voice.":"Spoken replies off."};
$("stop-spoken-reply").onclick=()=>{voiceHandoff=null;if(hfActive())handsfree.stop("Conversation stopped.");else conversationVoice.interrupt()};
const call=async(path,body)=>{const r=await fetch(path,body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});const data=await r.json();if(!r.ok){const e=Error(data.error||"Request unavailable");e.status=r.status;throw e}return data};
function setView(view){if(view==="work"&&hfActive())handsfree.stop("Conversation stopped when opening Work.");$("app").dataset.view=view;$("mobile-chat").classList.toggle("active",view==="chat");$("mobile-workspace").classList.toggle("active",view==="work");if(view==="work")$("work-dot").hidden=true}
$("mobile-chat").onclick=$("workspace-close").onclick=()=>setView("chat");$("mobile-workspace").onclick=$("header-workspace").onclick=()=>setView("work");
function setAbout(open){$("about").hidden=!open;$("header-details").setAttribute("aria-expanded",String(open));if(!open)$("about").querySelector("details").open=false}
$("header-details").onclick=()=>{setAbout($("about").hidden)};
$("about-start").onclick=()=>{setAbout(false);setView("chat");$("voice-draft").focus()};
let laneAvailability={},refreshEpoch=0;
function laneKey(kind){return kind==="described"?"build":kind==="research-topic"?"research":kind}
function parallelVoiceLane(kind){const work=state?.realtime_work;return !!(realtimeActive()&&work?.thread_id===activeThread&&["build","research"].includes(kind)&&work[kind])}
function laneReason(kind){if(parallelVoiceLane(laneKey(kind)))return "";const lane=laneAvailability[laneKey(kind)];return lane&&lane.available===false?(lane.reason||"Allowance unavailable.").replace("demo workload","workload").replace("Demo session","Session").replace("Offline browser runtime","Local Notes"): ""}
function applyLanes(value){const previousReason=laneReason(selectedKind);laneAvailability=value&&typeof value==="object"?value:{};for(const kind of ["research","build","browser","web"]){const reason=laneReason(kind),el=$(kind);el.title=reason||"";el.setAttribute("aria-description",reason||"");if(reason)el.querySelector("small").textContent=reason;else if(kind==="research")el.querySelector("small").textContent=t("sources");else if(kind==="web")el.querySelector("small").textContent="Public sources"}if(selectedKind&&laneReason(selectedKind)){statusText(laneReason(selectedKind));$("review").hidden=true;$("consent").checked=false}else if(previousReason&&selectedKind)showKind(selectedKind,true);updateSend()}
function setModel(value,provider,available){modelEnabled=!!value;buildProvider=provider;buildAvailable=available!==false&&modelEnabled;$("build-subtitle").textContent=buildAvailable&&provider==="muse-spark-1.3"?tr("describe","Describe a static app"):modelEnabled?"Example available":tr("unavailable","Project building unavailable");$("provider-status").textContent=modelEnabled?provider==="muse-spark-1.3"?customerText("ready"):customerText("buildReady"):customerText("researchReady");}
let chatInputMaxBytes=5500,chatCompletionLimit=2200;
function chatScopeText(){return "Meta Muse Spark 1.3 · public text only. Up to "+chatInputMaxBytes.toLocaleString("en-US")+" UTF-8 input bytes and "+chatCompletionLimit.toLocaleString("en-US")+" completion tokens (including reasoning). No external actions. Selected recent context may be excerpted or omitted; the full conversation stays saved."}
function setChat(enabled,available,remaining=0,limits=null){if(limits&&Number.isInteger(limits.chat_input_max_bytes)&&[5500,24000].includes(limits.chat_input_max_bytes)&&Number.isInteger(limits.chat_completion_limit)&&[2200,5000].includes(limits.chat_completion_limit)){chatInputMaxBytes=limits.chat_input_max_bytes;chatCompletionLimit=limits.chat_completion_limit;if(selectedKind==="chat")$("scope").textContent=chatScopeText();}chatEnabled=!!enabled;chatAvailable=!!available;chatRemaining=remaining;if(chatEnabled)$("provider-status").textContent=chatAvailable?customerText("ready"):customerText("chatUnavailable");updateSend()}
function setRecorded(enabled,available,remaining){voiceEnabled=!!enabled;voiceAvailable=!!available;voiceRemaining=remaining||0;updateRecordingUi()}
function setBrowser(value){browserEnabled=!!value;if(browserOpen)renderBrowserWorkspace();$("browser-subtitle").textContent=browserEnabled?(locale===I18N.DEFAULT?"Notes · local workspace":t("offline")):tr("unavailable","Local Notes unavailable");updateSend()}
function statusText(t){$("status").textContent=t}
let webSources=[];
function setWebSources(values){
 const prior=$("web-source").value;
 webSources=Array.isArray(values)?values.filter(x=>typeof x.id==="string"&&typeof x.url==="string"):[];$("web-source").replaceChildren();
 for(const source of webSources){const o=document.createElement("option");o.value=source.id;o.textContent=source.name+" · "+source.url;$("web-source").append(o)}
 if(webSources.some(x=>x.id===prior))$("web-source").value=prior;
}
function selectedWeb(){return webSources.find(x=>x.id===$("web-source").value)}
let sourceContext=null;
function suppliedPublicUrl(text){const matches=String(text).match(/https?:\/\/[^\s<>"']+/gi)||[];return matches.length===1?matches[0].replace(/[.,!?;:)\]}]+$/,""):null}
function webIntent(text){const url=suppliedPublicUrl(text);return webSources.find(x=>x.url===url)||null}
function unsupportedWebIntent(text){return /https?:\/\//i.test(String(text))&&!webIntent(text)}
function activeSourceContext(){const r=state?.runs?.web,s=sourceContext;return s&&s.scope===state?.history_scope&&s.thread===activeThread&&r?.state==="complete"&&threadId(r)===activeThread&&r.result?.sha256===s.sha&&r.result?.receipt?.source_url===s.url?s:null}
function sourceDraftReady(text){const s=activeSourceContext();return !!s&&(!/https?:\/\//i.test(text)||webIntent(text)?.url===s.url)}
function askSavedSource(){
 const r=state?.runs?.web,receipt=r?.result?.receipt,src=webSources.find(x=>x.id===state?.web_request?.source_id);
 if(r?.state!=="complete"||threadId(r)!==activeThread||!src||receipt?.source_url!==src.url||!(/^[0-9a-f]{64}$/.test(r.result?.sha256||""))||r.result.sha256!==receipt.sha256)return;
 if(hfActive())handsfree.stop("Review the saved public source before sending.");
 if(sending||activeSpeech||recordingState==="recording"||recordedClip)return;
 showKind(null);sourceContext={scope:state.history_scope,thread:activeThread,sha:r.result.sha256,url:src.url};
 $("voice-draft").value=state.web_request.question||"What can you tell me about this saved public source?";
 draftFinalized=true;chatReviewRequired=false;showKind("chat",true);setView("chat");$("voice-status").textContent="Saved source attached. Send your question to Phantom."; $("voice-draft").focus();updateSend()
}
function voiceApprovedDraft(){return !!voiceHandoff&&voiceHandoff.scope===state?.history_scope&&voiceHandoff.thread===activeThread&&voiceHandoff.text===$("voice-draft").value}
function markWorkDelivery(kind,voiceApproved=false){if(!state?.runs?.[kind])conversationVoice.markWork({kind,scope:state?.history_scope,thread:activeThread,voiceApproved})}
function directSubmit(k){return ["chat","research-topic","described","web"].includes(k)}

const workStorageKey="phantom-selected-work-v1";
let workPreferenceLoadedScope=null;
function rememberWork(kind,id=null){if(!state?.history_scope)return;try{localStorage.setItem(workStorageKey,JSON.stringify({scope:state.history_scope,kind,id}))}catch{}}
function restoreWork(next){
 if(workPreferenceLoadedScope===next.history_scope)return false;
 workPreferenceLoadedScope=next.history_scope;
 let pref=null;try{pref=JSON.parse(localStorage.getItem(workStorageKey)||"null")}catch{}
 if(pref?.scope===next.history_scope){
  if(pref.kind==="home"){showWorkHome();return true}
  if(pref.kind==="image"&&next.images?.some(i=>i.id===pref.id)){openSavedImage(pref.id,false);return true}
  if(["research","build","browser","web"].includes(pref.kind)&&next.runs?.[pref.kind]?.state==="complete"){openArtifact(pref.kind,false);return true}
 }
 const available=Object.keys(next.runs||{}).filter(k=>next.runs[k].state==="complete"&&threadId(next.runs[k])===activeThread);
 const latest=[...(next.timeline||[])].reverse().find(e=>e.kind==="work"&&available.includes(e.item))?.item||available.at(-1);
 if(latest){openArtifact(latest,false);return true}
 return false
}
const threadStorageKey="phantom-active-conversation-v1";
const threadId=t=>t?.thread_id||"main";
const activeHistoryScope=(snapshot=state)=>snapshot?.chat_threads?.find(x=>x.id===activeThread)?.history_scope||(activeThread==="main"?snapshot?.history_scope:null);
function activeThreadTurns(snapshot=state){return (snapshot?.chat_turns||[]).filter(t=>threadId(t)===activeThread)}
function saveActiveThread(){if(!state?.history_scope)return;try{localStorage.setItem(threadStorageKey,JSON.stringify({scope:state.history_scope,id:activeThread}))}catch{}}
function restoreActiveThread(next){
 if(threadLoadedScope===next.history_scope)return;
 threadLoadedScope=next.history_scope;activeThread="main";
 try{const saved=JSON.parse(localStorage.getItem(threadStorageKey)||"null");if(saved?.scope===next.history_scope&&next.chat_threads?.some(t=>t.id===saved.id))activeThread=saved.id}catch{}
}
function setDrawer(open){$("app").dataset.chats=open?"open":"closed";$("conversation-drawer").hidden=!open;$("drawer-scrim").hidden=!open;$("open-chats").setAttribute("aria-expanded",String(open));if(open)renderThreads()}
function renderThreads(){
 const rows=state?.chat_threads||[{id:"main",title:"Conversation",messages:0,work:0}];
 const list=$("conversation-list");list.replaceChildren();const selected=rows.find(x=>x.id===activeThread);$("active-chat-title").textContent=selected?.messages||selected?.work?(selected.title||t("today")):t("today");$("active-chat-title").title=selected?.title||"";
 for(const t of rows){const b=document.createElement("button");b.className="conversation-row";b.setAttribute("aria-current",t.id===activeThread?"true":"false");b.dataset.thread=t.id;const title=document.createElement("strong"),detail=document.createElement("small");title.textContent=t.title||"Chat";detail.textContent=t.messages+(t.messages===1?" message":" messages")+(t.work?" · "+t.work+" work item"+(t.work===1?"":"s"):"");b.append(title,detail);b.onclick=()=>switchThread(t.id);list.append(b)}
 $("new-conversation").disabled=threadCreating||rows.length>=8||sending||transcribing||recordingState==="requesting";$("conversations-status").textContent=rows.length>=8?"Conversation limit reached. Reopen a saved chat.":"";
}
function switchThread(id){
 if(id!==activeThread)stopRealtime("Voice stopped when switching chats.");
 if(id===activeThread){setDrawer(false);return}
 if(!state?.chat_threads?.some(t=>t.id===id)||imageSaving||sending||transcribing||recordingState==="requesting"||recordingState==="recording"||recordedClip){$("conversations-status").textContent="Finish or discard the current voice or task draft first.";return}
 if(hfActive())handsfree.stop("Voice chat stopped when switching chats.");
 if(activeSpeech)activeSpeech.abort();conversationVoice.interrupt();activeThread=id;clearLocalImage();resetProjectRevisionPanel();if(selectedArtifact?.kind==="build")renderProjectRevisionPanel(selectedArtifact.work);historyChoice=false;historyMarker=null;chatRequest=null;clearedChats.clear();clearedWork.clear();showKind(null);saveActiveThread();renderConversation();renderThreads();setDrawer(false);setView("chat");clearRealtimeDisplay();
}
$("open-chats").onclick=()=>setDrawer($("conversation-drawer").hidden);$("close-chats").onclick=$("drawer-scrim").onclick=()=>setDrawer(false);
$("new-conversation").onclick=async()=>{if(threadCreating||imageSaving||sending||transcribing||recordingState==="recording"||recordedClip)return;if(hfActive())handsfree.stop("Voice chat stopped before starting a new chat.");threadCreating=true;renderThreads();try{if(!session){await call("/api/session",{});session=true;await refresh()}const created=await call("/api/threads",{});await refresh();switchThread(created.thread_id)}catch(e){$("conversations-status").textContent=e.message}finally{threadCreating=false;$("new-conversation").disabled=(state?.chat_threads||[]).length>=8}};


let localImageUrl=null,localImageEpoch=0,localImageFile=null,imageSaving=false,savedImageId=null,imageRemoving=false;
function clearLocalImage(){localImageEpoch++;localImageFile=null;if(localImageUrl){URL.revokeObjectURL(localImageUrl);localImageUrl=null}$("local-image-thumb").removeAttribute("src");$("local-image-name").textContent="";$("local-image-preview").hidden=true;$("local-image-input").value=""}
function imageDimensions(bytes,type){
 if(type==="image/png"){
  if(bytes.length<24||![137,80,78,71,13,10,26,10].every((n,i)=>bytes[i]===n)||String.fromCharCode(...bytes.slice(12,16))!=="IHDR")return null;
  const v=new DataView(bytes.buffer);return [v.getUint32(16),v.getUint32(20)]
 }
 if(type==="image/jpeg"&&bytes[0]===255&&bytes[1]===216){
  let p=2;while(p+9<=bytes.length){if(bytes[p++]!==255)return null;while(bytes[p]===255)p++;const m=bytes[p++];if(m===217||m===218)return null;if([1,208,209,210,211,212,213,214,215].includes(m))continue;const n=bytes[p]*256+bytes[p+1];if(!Number.isSafeInteger(n)||n<2||p+n>bytes.length)return null;if([192,193,194,195,197,198,199,201,202,203,205,206,207].includes(m))return [bytes[p+5]*256+bytes[p+6],bytes[p+3]*256+bytes[p+4]];p+=n}
 }return null
}
$("attach-image").onclick=()=>{setComposerTools(false);$("local-image-input").click()};
$("local-image-remove").onclick=clearLocalImage;
$("local-image-input").onchange=async()=>{const file=$("local-image-input").files?.[0];clearLocalImage();const epoch=localImageEpoch;if(!file)return;try{
 if(!["image/png","image/jpeg"].includes(file.type)||file.size<24||file.size>5*1024*1024)throw Error("Choose a PNG or JPEG up to 5 MB.");
 const bytes=new Uint8Array(await file.arrayBuffer());if(epoch!==localImageEpoch)return;const dim=imageDimensions(bytes,file.type);if(!dim||dim.some(n=>!Number.isInteger(n)||n<1||n>4096)||dim[0]*dim[1]>8000000)throw Error("Choose a valid image under 8 megapixels.");
 localImageFile=file;localImageUrl=URL.createObjectURL(file);$("local-image-thumb").src=localImageUrl;$("local-image-name").textContent=file.name.slice(0,80);$("local-image-preview").hidden=false;$("voice-status").textContent="Image stays on this device. Text only is sent.";
 }catch(e){if(epoch===localImageEpoch){clearLocalImage();statusText(e.message||"Image preview unavailable.")}}};
$("local-image-save").onclick=async()=>{
 if(imageSaving||!localImageFile||recordingState==="recording"||transcribing||sending)return;
 const file=localImageFile,epoch=localImageEpoch,tid=activeThread;imageSaving=true;$("local-image-save").disabled=true;$("local-image-remove").disabled=true;
 try{
  if(!session){await call("/api/session",{});session=true;await refresh()}
  if(epoch!==localImageEpoch||tid!==activeThread)throw Error("Image selection changed. Review it again.");
  const r=await fetch("/api/images",{method:"POST",headers:{"Content-Type":file.type,"X-Phantom-Image-Consent":"yes","X-Phantom-Image-Name":encodeURIComponent(file.name.slice(0,80)),"X-Phantom-Thread":tid},body:file});
  const result=await r.json();if(!r.ok)throw Error(result.error||"Image save unavailable.");
  if(epoch!==localImageEpoch)return;
  clearLocalImage();await refresh();if(state?.images?.some(i=>i.id===result.id)){openSavedImage(result.id);statusText("Image saved to Work.")}
 }catch(e){statusText(e.message||"Image save unavailable. Reopen Work before trying again.")}
 finally{imageSaving=false;$("local-image-save").disabled=false;$("local-image-remove").disabled=false}
};
function hideSavedImage(){savedImageId=null;$("saved-image-view").hidden=true;$("saved-image-pixels").removeAttribute("src");$("saved-image-download").removeAttribute("href");$("saved-image-title").textContent="";$("saved-image-meta").textContent="";$("saved-image-status").textContent=""}
function openSavedImage(id,showMobile=true){
 const item=state?.images?.find(i=>i.id===id);if(!item)return;
 showWorkHome();homeOpen=false;savedImageId=id;$("empty").hidden=true;$("saved-image-view").hidden=false;
 $("saved-image-title").textContent=item.name;$("saved-image-meta").textContent=item.width+" × "+item.height+" px · "+Math.ceil(item.size/1024)+" KB · SHA-256 "+item.sha256;
 $("saved-image-pixels").src="/api/images/"+id;$("saved-image-download").href="/api/images/"+id+"/download";rememberWork("image",id);if(showMobile)setView("work")
}
$("saved-image-back").onclick=showWorkHome;
$("saved-image-pixels").onerror=()=>{if(savedImageId)$("saved-image-status").textContent="Image preview unavailable."};
$("saved-image-delete").onclick=async()=>{
 const id=savedImageId;if(!id||imageRemoving||!window.confirm("Remove this saved image from Work? This cannot be undone."))return;
 imageRemoving=true;$("saved-image-delete").disabled=true;
 try{await call("/api/images/remove",{id,consent:true});await refresh();if(savedImageId===id)showWorkHome()}catch(e){$("saved-image-status").textContent=e.message}finally{imageRemoving=false;$("saved-image-delete").disabled=false}
};
$("local-image-thumb").onerror=()=>{clearLocalImage();statusText("This image could not be opened locally.")};

function setComposerTools(open){
 $("composer-tools").hidden=!open;$("composer-plus").setAttribute("aria-expanded",String(open));
 if(open){syncToolMenu();if(activeSpeech||recordingState==="requesting"||recordingState==="recording")$("voice-options").open=true}else{$("tools-more").open=false;$("voice-options").open=false}
}
function menuAction(key){return window.PhantomComposerMenu.action(key,state?.runs?.[key],laneReason(key))}
function syncToolMenu(){
 for(const b of $("composer-tools").querySelectorAll("[data-tool-target]")){
  const key=b.dataset.toolTarget,m=menuAction(key);b.title=m.reason||"";b.setAttribute("aria-description",m.reason||"");b.dataset.action=m.action;
  b.querySelector("small").textContent=m.label;
 }
}
$("composer-plus").onclick=()=>setComposerTools($("composer-tools").hidden);$("tools-close").onclick=()=>{setComposerTools(false);$("composer-plus").focus()};
for(const button of $("composer-tools").querySelectorAll("[data-tool-target]"))button.onclick=()=>{
 const key=button.dataset.toolTarget,m=menuAction(key);setComposerTools(false);
 if(m.action==="open"){void openArtifact(key,true);return}
 if(m.action==="status"){statusText(m.reason);$("voice-draft").focus();return}
 $(key).click();
};
document.addEventListener("pointerdown",e=>{if(!$("composer-tools").hidden&&!$("composer-tools").contains(e.target)&&!$("composer-plus").contains(e.target))setComposerTools(false)});
document.addEventListener("keydown",e=>{if(e.key==="Escape"&&!$("composer-tools").hidden){setComposerTools(false);$("composer-plus").focus()}});
function showKind(k,keepDraft=false){
 localIntent=null;$("review-draft").textContent=t("review");
 if(!keepDraft){sourceContext=null;voiceHandoff=null;chatReviewRequired=false;$("voice-draft").value="";$("review-draft").hidden=true}
 const previousKind=selectedKind;if(k!=="chat"&&k!==null)sourceContext=null;selectedKind=k;for(const name of ["research","build","browser","web"])$(name).classList.toggle("selected",name===k||(name==="build"&&k==="described")||(name==="research"&&k==="research-topic"));
 const described=k==="described",topic=k==="research-topic";$("web-format").hidden=k!=="web";if(!described)buildMode="single";else if(previousKind!=="described")buildMode=multipageIntent($("voice-draft").value)?"multipage":"single";$("build-format").hidden=!described;$("site-mode").value=buildMode;$("voice-draft").placeholder=topic?tr("research","Enter a public scholarly research topic…"):described?tr("describe","Describe the website or app you want…"):(locale===I18N.DEFAULT?"Message Phantom…":t("ask"));
 $("clear").hidden=!k&&!$("voice-draft").value;$("task-preview").hidden=!k||k==="chat";$("consent").checked=false;
 const chat=k==="chat",disabled=!!laneReason(k)||k==="web"&&!selectedWeb()||described&&(!(buildAvailable||parallelVoiceLane("build"))||buildProvider!=="muse-spark-1.3")||k==="build"&&(!modelEnabled||!buildAvailable)||k==="browser"&&!browserEnabled||chat&&(!chatEnabled||!chatAvailable||!chatRemaining);
  $("review").dataset.directChat=String(directSubmit(k));$("review").hidden=!k||disabled;$("consent").parentElement.hidden=directSubmit(k);$("run").setAttribute("aria-label",chat?"Send message to Phantom":"Send selected task");$("history-option").hidden=!chat||disabled||clearedChats.size>0||!activeThreadTurns().some(t=>t.state==="complete");$("include-history").checked=!!(historyChoice&&historyMarker&&historyMarker===activeHistoryScope());
 $("description").textContent=k==="web"?(selectedWeb()?.url||"Choose a public source"):topic?"Public scholarly source discovery":described?disabled?"Custom build unavailable.":(buildMode==="multipage"?"Full website · 2–5 linked static pages":"Static website · public brief only"):k&&!chat?disabled?(k==="browser"?"The local Notes workspace is unavailable." :modelEnabled?"Build allowance unavailable.":"Explore the prepared software example."):task[k].prompt:"";
 $("scope").textContent=topic?"Send a public topic up to 400 UTF-8 bytes to Crossref and Europe PMC. Up to two reviewed primary article/PDF reads; report states inspected sections and access/license. No whole-paper copy or private details.":described?"Meta Muse Spark 1.3 · public brief, up to 1,600 UTF-8 bytes. "+(buildMode==="multipage"?"Generate 2–5 linked static pages and local assets. ":"Generate a single static page. ")+"No accounts, external services, private information or deployment.":chat?chatScopeText():k==="build"?(buildProvider==="muse-spark-1.3"?"Meta Muse Spark 1.3 · public example; generated source is not executed.":"Reviewed free model · public example; generated source is not executed."):k?task[k].scope:"";
 $("provider-disclosure").open=directSubmit(k);$("consent-text").textContent=k==="web"?"Open the exact public page (read only)":topic?t("researchConsent"):described?t("buildConsent"):chat?t("consent"):t("fixedConsent");
 statusText(laneReason(k)||(disabled?(chat?chatEnabled?"Conversation allowance unavailable.":"Conversation model unavailable.":k==="browser"?"Local Notes currently unavailable." :modelEnabled?"Build allowance unavailable.":"Live model currently unavailable."):""));
 updateSend()
}
function lengthOk(){return new TextEncoder().encode($("voice-draft").value).length<=chatInputMaxBytes}

const PRESENCE_LABELS={idle:"Phantom ready",listening:"Phantom listening",connecting:"Opening microphone",transcribing:"Transcribing the approved recording",review:"Waiting for your review",submitting:"Submitting reviewed request",thinking:"Model responding",research:"Research in progress",build:"Building a project",browser:"Browser capture in progress",speaking:"Phantom speaking",complete:"Work completed",error:"Request did not complete"};
function updatePresence(){
 const root=$("phantom-presence");if(!root)return;
 const phase=hfActive()?handsfree.phase():null,runs=state?.runs||{},busy=k=>["running","pending"].includes(runs[k]?.state),chatBusy=(state?.chat_turns||[]).some(t=>["running","pending"].includes(t.state));
 const activity=presenceSpeaking?"speaking":phase==="listening"||activeSpeech||recordingState==="recording"?"listening":phase==="requesting"||recordingState==="requesting"?"connecting":phase==="transcribing"||transcribing?"transcribing":phase==="review"||recordedClip?"review":busy("build")?"build":busy("research")?"research":busy("browser")||busy("web")?"browser":chatBusy||phase==="waiting"?"thinking":sending||phase==="sending"?"submitting":presenceTerminal||"idle";
 if(root.dataset.activity===activity)return;
 root.dataset.activity=activity;document.body.dataset.phantomActivity=activity;root.setAttribute("aria-label",PRESENCE_LABELS[activity]);root.title=PRESENCE_LABELS[activity];
}
function observePresence(previous,priorChat,next){
 const terminal=["complete","unavailable","interrupted","uncertain"];
 const changed=Object.entries(next.runs||{}).filter(([k,v])=>(previous[k]&&previous[k].state!==v.state||!previous[k]&&sending)&&terminal.includes(v.state)).map(([,v])=>v.state);
 for(const turn of next.chat_turns||[]){const prior=priorChat.find(t=>t.request_id===turn.request_id);if((prior&&prior.state!==turn.state||!prior&&sending)&&terminal.includes(turn.state))changed.push(turn.state)}
 if(!changed.length)return;
 presenceTerminal=changed.every(v=>v==="complete")?"complete":"error";clearTimeout(presenceTimer);presenceTimer=setTimeout(()=>{presenceTerminal=null;updatePresence()},2400);updatePresence();
}

function directChatReady(){const text=$("voice-draft").value.trim();return selectedKind==="chat"&&!chatReviewRequired&&draftFinalized&&!!text&&(sourceDraftReady(text)||(!window.PhantomVoiceWorkspace?.interpret(text,voiceContext())&&!TASK_WORDS.has(text.toLowerCase().replace(/[.!?]+$/,"").replace(/\s+/g," "))&&!describedResearchIntent(text)&&!describedBuildIntent(text)&&!webIntent(text)&&!unsupportedWebIntent(text)))}

function updateSend(){
 if(realtimeActive()&&!(selectedKind==="described"&&parallelVoiceLane("build")||selectedKind==="research-topic"&&parallelVoiceLane("research"))){$("run").disabled=true;return}
 if(selectedKind==="chat"&&$("voice-draft").value.trim()&&!lengthOk())statusText("This message exceeds "+chatInputMaxBytes.toLocaleString("en-US")+" UTF-8 bytes. Shorten it before sending; all draft text is retained.");
 const described=selectedKind==="described",topic=selectedKind==="research-topic",run=state?.runs[described?"build":topic?"research":selectedKind],chat=selectedKind==="chat",pending=(state?.chat_turns||[]).some(t=>t.state==="pending"||t.state==="running");
 $("run").disabled=hfActive()||!!localIntent||!!activeSpeech||recordingState==="requesting"||recordingState==="recording"||!!recordedClip||transcribing||sending||!selectedKind||selectedKind==="web"&&!selectedWeb()||!!laneReason(selectedKind)||(!directSubmit(selectedKind)&&!$("consent").checked)||(chat&&!directChatReady())||!!run||((topic||described||selectedKind==="web")&&!draftFinalized)||(topic&&(!researchTopic($("voice-draft").value)||new TextEncoder().encode(researchTopic($("voice-draft").value)).length>400))||(described&&(!(buildAvailable||parallelVoiceLane("build"))||buildProvider!=="muse-spark-1.3"||!$("voice-draft").value.trim()||new TextEncoder().encode($("voice-draft").value.trim()).length>1600))||(selectedKind==="build"&&(!modelEnabled||!buildAvailable))||(selectedKind==="browser"&&!browserEnabled)||(selectedKind==="web"&&$("voice-draft").value.trim()&&new TextEncoder().encode($("voice-draft").value.trim()).length>2800)||(chat&&(!chatEnabled||!chatAvailable||!chatRemaining||pending||!$("voice-draft").value.trim()||!lengthOk()));syncHandsfreeUi();if(!$("composer-tools").hidden)syncToolMenu();updatePresence()
}
$("web").onclick=()=>{if(hfActive())handsfree.stop("Conversation paused for public webpage review.");if(activeSpeech||recordingState==="recording"||recordingState==="requesting"||recordedClip||transcribing)return;showKind("web")};
$("web-source").onchange=()=>{if(selectedKind==="web"){showKind("web");$("voice-status").textContent="Read the exact public source first. Then ask Phantom about the saved source."}};
$("research").onclick=()=>{if(hfActive())handsfree.stop("Conversation paused for research review.");if(activeSpeech||recordingState==="recording"||recordingState==="requesting"||recordedClip||transcribing)return;showKind("research-topic",true);$("voice-draft").focus()};$("browser").onclick=()=>{if(hfActive())handsfree.stop("Conversation paused for task review.");showKind("browser")};
$("build").onclick=()=>{if(hfActive())handsfree.stop("Conversation paused for project review.");if(activeSpeech||recordingState==="recording"||recordingState==="requesting"||recordedClip||transcribing)return;showKind("described",true);$("voice-draft").focus()};
$("site-mode").onchange=()=>{if(selectedKind!=="described")return;buildMode=$("site-mode").value==="multipage"?"multipage":"single";showKind("described",true)};
$("fixed-example").onclick=()=>{if(hfActive())handsfree.stop("Conversation paused for example review.");setView("chat");showKind("build")};
$("clear").onclick=()=>{if(hfActive())handsfree.stop("Conversation stopped; draft cleared.");if(activeSpeech)activeSpeech.abort();discardRecording();showKind(null);$("voice-status").textContent=t("talk")};$("consent").onchange=updateSend;
$("include-history").onchange=()=>{historyChoice=!!$("include-history").checked&&!!activeHistoryScope()&&session;historyMarker=historyChoice?activeHistoryScope():null;$("include-history").checked=historyChoice};
function line(kind,text,action,receipt=null){const el=document.createElement("div");el.className="message "+kind;if(kind==="agent"){const author=document.createElement("strong"),avatar=document.createElement("img");avatar.src="/phantom-avatar.webp";avatar.alt="";avatar.width=23;avatar.height=23;avatar.decoding="async";author.className="agent-author";author.append(avatar,document.createTextNode("Phantom"));el.append(author)}const bubble=document.createElement("div");bubble.className="bubble";bubble.textContent=text;if(kind==="agent"&&(action||receipt))bubble.dataset.readable="yes";el.append(bubble);if(action){const b=document.createElement("button");b.className="work-link";b.textContent="Open "+(action==="research"?"research":action==="browser"?"browser":action==="web"?"web":"project")+" ↗";b.onclick=()=>openArtifact(action,true);el.append(b);const listen=document.createElement("button");listen.className="listen";listen.textContent=t("listen");listen.setAttribute("aria-label","Read this response aloud");listen.onclick=()=>speakLocal(text);el.append(listen)}if(receipt){const details=document.createElement("details"),summary=document.createElement("summary"),mark=document.createElement("small");details.className="response-details";summary.textContent="Response details";mark.className="model-receipt";mark.textContent=receipt.realtime?receipt.model+" · live voice · session-time cost reserved":(receipt.provider?receipt.provider+" · ":"")+receipt.model+(receipt.finish_reason==="length"?" · Truncated":"")+" · "+Math.max(0,receipt.total_tokens)+" tokens";if(Number.isInteger(receipt.context_bytes)&&Number.isInteger(receipt.completion_limit)){mark.textContent+=" · "+receipt.context_bytes+" context bytes · "+receipt.completion_limit+" completion-token cap (includes reasoning)";if(receipt.excerpted_history_messages)mark.textContent+=" · earlier context excerpted";}details.append(summary,mark);el.append(details);const listen=document.createElement("button");listen.className="listen";listen.textContent=t("listen");listen.setAttribute("aria-label","Read this response aloud");listen.onclick=()=>speakLocal(text);if(kind==="agent")el.append(listen)}return el}
let planBusy=false;
function taskPlanCard(turn){
 const plan=turn.task_plan,a=plan?.action;
 if(!a||typeof a.value!=="string"||!['research','build','view'].includes(a.kind)||!/^([a-f0-9]{64})$/.test(plan.sha256||""))return null;
 if(a.kind==="research"&&a.mode!=="none"||a.kind==="build"&&!["single","multipage"].includes(a.mode)||a.kind==="view"&&(a.mode!=="none"||!["workspace","research","build","browser","web"].includes(a.value)))return null;
 const card=document.createElement("section"),heading=document.createElement("strong"),body=document.createElement("p"),disclosure=document.createElement("small"),button=document.createElement("button"),notice=document.createElement("small");
 card.className="task-plan-card";heading.textContent=a.kind==="research"?"Research proposed":a.kind==="build"?"Project proposed":"Open saved work";
 body.textContent=a.value;disclosure.textContent=a.kind==="research"?"Public topic sent to Crossref and Europe PMC; no private details":a.kind==="build"?"Static "+(a.mode==="multipage"?"multi-page site":"page")+" · sends this public brief to Meta model for separate execution, using the existing build allowance":"Open this workspace view only";
 button.type="button";button.className="work-link";button.textContent=a.kind==="view"?"Open":"Start "+(a.kind==="research"?"research":"project");
 const run=state?.runs?.[a.kind],scope=state?.history_scope,tid=threadId(turn);
 const reason=a.kind==="view"?(a.value!=="workspace"&&state?.runs?.[a.value]?.state!=="complete"?"Saved artifact not ready.":""):run?.state==="complete"?"Existing work already available.":laneReason(a.kind);
 if(run?.state==="complete"&&a.kind!=="view"){button.textContent="Open existing work";button.onclick=()=>openArtifact(a.kind,true)}
 else button.onclick=async()=>{
   if(planBusy||sending||scope!==state?.history_scope||tid!==activeThread)return;
   if(hfActive())handsfree.stop("Voice stopped for the explicitly selected work.");
   const current=activeThreadTurns().find(t=>t.request_id===turn.request_id);
   if(current?.state!=="complete"||current.task_plan?.sha256!==plan.sha256||JSON.stringify(current.task_plan.action)!==JSON.stringify(a)){notice.textContent="Proposal changed. Reopen your conversation.";return}
   if(a.kind==="view"){if(a.value==="workspace"){showWorkHome();setView("work")}else if(state?.runs?.[a.value]?.state==="complete")await openArtifact(a.value,true);else notice.textContent="Saved artifact not ready.";return}
   if(laneReason(a.kind)||state?.runs?.[a.kind]){notice.textContent="Work allowance changed. Reopen Work.";return}
   planBusy=true;button.disabled=true;sending=true;updateSend();
   try{
    const thread=tid==="main"?{}:{thread_id:tid};
    if(a.kind==="research")await call("/api/research",{topic:a.value,consent:true,...thread});
    else await call("/api/build",{description:a.value,consent:true,...thread,...(a.mode==="multipage"?{mode:"multipage"}:{})});
    markWorkDelivery(a.kind);await refresh();statusText("Work requested. Follow progress in Work.")
   }catch(e){notice.textContent=e.message||"Request unavailable. Review Work before retrying.";await refresh();statusText(e.message||"Request unavailable. Review Work before retrying.")}
   finally{planBusy=false;sending=false;updateSend();renderConversation()}
 };
 button.disabled=!!reason&&run?.state!=="complete"||planBusy;
 if(reason)notice.textContent=reason;notice.className="plan-status";card.append(heading,body,disclosure,button,notice);return card;
}
function renderConversation(){const runs=state?.runs||{},chats=activeThreadTurns().filter(x=>!clearedChats.has(x.request_id)),names=Object.keys(runs).filter(k=>threadId(runs[k])===activeThread&&!clearedWork.has(k));
 $("welcome").hidden=names.length+chats.length>0;$("messages").replaceChildren();
 for(const k of ["research","build","web"]){$("live-"+k).disabled=!!runs[k]&&runs[k].state!=="complete";$("live-"+k).title=runs[k]?.state==="complete"?"Open completed work":runs[k]?"Work in progress or unavailable":"Start a new reviewed request"}$("restore-chat-view").hidden=!clearedChats.size&&!clearedWork.size;
 const renderWork=name=>{const r=runs[name];$("messages").append(line("user",name==="build"&&["described","multipage"].includes(state?.build_request?.mode)?state.build_request.description:name==="research"&&state?.research_request?.mode==="described"?"Research "+state.research_request.topic:name==="web"?(state.web_request?.question||"Open public source: "+(webSources.find(x=>x.id===state.web_request?.source_id)?.url||"approved source")):task[name].prompt));let msg=r.state==="complete"?(name==="research"?r.result.count+(r.result.count===1?" source found.":" sources found.")+(r.result.report?" Your evidence brief and source register are ready.":r.result.report_unavailable?" Your source register is ready; the full report could not be completed.":" Your source register is ready."):name==="browser"?"Your local Notes browser capture is ready.":name==="web"?"Saved public HTML source is ready. This is a limited reading, not the full interactive page. Ask about it to continue.":(r.result.project_revision?.version?"Project version "+r.result.project_revision.version+" saved: "+r.result.project_revision.note:"Your static project is ready to inspect.")):r.state==="unavailable"?(r.result?.message||"This workload is unavailable."):r.state==="interrupted"?"This workload was interrupted and did not replay.":r.state==="running"?"Working on it…":"Work queued…";const workMessage=line("agent",msg,r.state==="complete"?name:null);if(name==="web"&&r.state==="complete"){const b=document.createElement("button");b.className="work-link";b.textContent="Ask about this source";b.onclick=askSavedSource;workMessage.append(b)}$("messages").append(workMessage);if(name!=="browser")$("live-"+name).disabled=r.state!=="complete"}
 const renderChat=t=>{$("messages").append(line("user",t.prompt));const msg=t.state==="complete"?t.answer:t.state==="pending"?"Queued…":t.state==="running"?"Thinking…":t.error||"This turn did not complete.";const answer=line("agent",msg,t.workload==="research-synthesis"&&t.state==="complete"?"research":null,t.receipt);answer.dataset.chatId=t.request_id;if(t.receipt?.web_source_url&&t.receipt?.web_source_sha256===t.web_source_sha256){const cited=document.createElement("small");cited.className="footnote";cited.textContent="Source used: "+t.receipt.web_source_url+" · "+t.web_source_sha256.slice(0,12);answer.append(cited)}if(t.state==="complete"&&t.task_plan){const card=taskPlanCard(t);if(card)answer.append(card)}$("messages").append(answer)}
 const byId=new Map(chats.map(x=>[x.request_id,x])),timeline=Array.isArray(state?.timeline)?state.timeline:[],orderedWork=new Set(),orderedChat=new Set(),ordered=[];
 for(const event of timeline){if(event.kind==="work"&&names.includes(event.item)&&!orderedWork.has(event.item)){orderedWork.add(event.item);ordered.push(event)}else if(event.kind==="chat"&&byId.has(event.item)&&!orderedChat.has(event.item)){orderedChat.add(event.item);ordered.push(event)}}
 const legacyWork=names.filter(x=>!orderedWork.has(x)),legacyChat=chats.filter(x=>!orderedChat.has(x.request_id));
 if(legacyWork.length&&legacyChat.length){const note=document.createElement("p");note.className="footnote";note.textContent="Earlier records · exact order between chat and work was not recorded.";$("messages").append(note)}
 legacyWork.forEach(renderWork);legacyChat.forEach(renderChat);
 for(const event of ordered){if(event.kind==="work")renderWork(event.item);else renderChat(byId.get(event.item))}
 if(names.length||chats.length)$("conversation").scrollTop=$("conversation").scrollHeight;updateSend()
}
function hideAuxiliaryWork(){hideSavedImage();resetProjectRevisionPanel()}
function clearSessionView(){
 stopRealtime("Session ended.");
 hideAuxiliaryWork();resetPublicSource();clearLocalImage();
 clearingSession=true;activeThread="main";threadLoadedScope=null;workPreferenceLoadedScope=null;try{localStorage.removeItem(threadStorageKey);localStorage.removeItem(workStorageKey)}catch{}clearedChats.clear();clearedWork.clear();presenceTerminal=null;presenceSpeaking=false;clearTimeout(presenceTimer);if(hfActive())handsfree.stop("Session ended. Conversation stopped.");
 session=false;state=null;clearRealtimeDisplay();historyChoice=false;historyMarker=null;chatRequest=null;localIntent=null;setDrawer(false);setComposerTools(false);$("conversation-list").replaceChildren();$("active-chat-title").textContent=t("today");$("active-chat-title").removeAttribute("title");$("conversations-status").textContent="";
 if(activeSpeech)activeSpeech.abort();discardRecording();conversationVoice.reset();$("spoken-replies").checked=false;$("include-history").checked=false;
 clearTimeout(interval);interval=null;previewSequence++;clearPreviewTimer();selectedArtifact=null;selectedFile=null;sourceText="";sitePage="index.html";$("open-built-site").hidden=true;$("open-built-site").removeAttribute("href");$("node-preview-kit").hidden=true;$("node-preview-kit").removeAttribute("href");$("site-page-picker").hidden=true;
 $("frame").removeAttribute("srcdoc");$("frame").removeAttribute("src");$("browser-image").removeAttribute("src");$("download").removeAttribute("href");resetResearchDownloads();$("file-list").replaceChildren();
 $("document").replaceChildren();$("receipt").textContent="";$("receipt-summary").replaceChildren();$("title").textContent="";$("label").textContent="";$("browser-capture-meta").textContent="";$("artifact-feedback").textContent="";
 $("work-search").value="";$("work-dot").hidden=true;showKind(null);showWorkHome();renderConversation();clearingSession=false;
}
async function reloadPublicAvailability(epoch){
 try{const fresh=await call("/api/sample");if(epoch!==refreshEpoch)return;sample=fresh;setModel(fresh.model_enabled,fresh.build_provider,fresh.build_available);setBrowser(fresh.browser_enabled);setChat(fresh.chat_enabled,fresh.chat_available,fresh.chat_remaining,fresh);setRecorded(fresh.recorded_voice_enabled,fresh.recorded_voice_available,fresh.recorded_voice_remaining);setRealtime(fresh);setWebSources(fresh.web_sources);applyLanes(fresh.lanes)}catch{}
}
async function refresh(){
 const epoch=++refreshEpoch;clearTimeout(interval);interval=null;
 try{
  const next=await call("/api/state");if(epoch!==refreshEpoch)return;
  if(state?.history_scope&&state.history_scope!==next.history_scope)clearSessionView();
  session=true;setModel(next.model_enabled,next.build_provider,next.build_available);setBrowser(next.browser_enabled);
  const firstScope=workPreferenceLoadedScope!==next.history_scope,previous=state?.runs||{},priorChat=state?.chat_turns||[],priorTimeline=state?.timeline||[];
  restoreActiveThread(next);if(historyMarker&&historyMarker!==activeHistoryScope(next)){historyChoice=false;historyMarker=null;$("include-history").checked=false}
  state=next;renderThreads();setChat(next.chat_enabled,next.chat_available,next.chat_remaining,next);setRecorded(next.recorded_voice_enabled,next.recorded_voice_available,next.recorded_voice_remaining);setRealtime(next);setWebSources(next.web_sources);applyLanes(next.lanes);observePresence(previous,priorChat,next);
  if(JSON.stringify(previous)!==JSON.stringify(next.runs)||JSON.stringify(priorChat)!==JSON.stringify(next.chat_turns)||JSON.stringify(priorTimeline)!==JSON.stringify(next.timeline||[])||!Object.keys(next.runs).length)renderConversation();else updateSend();
  if(hfActive()){if(hfScope&&hfScope!==next.history_scope)handsfree.stop("Guest session changed. Start again.");else handsfree.observe(activeThreadTurns(next))}else{conversationVoice.acceptTurns(activeThreadTurns(next));conversationVoice.acceptWork(next.runs,{scope:next.history_scope,thread:activeThread,hidden:document.hidden})}renderWorkHome();if(browserOpen)renderBrowserWorkspace();
  if(firstScope)restoreWork(next);
  const newlyComplete=Object.keys(next.runs).filter(name=>next.runs[name].state==="complete"&&previous[name]?.state!=="complete");
  if(newlyComplete.length)$("work-dot").hidden=false;
  if(!firstScope&&!$("work-search").value.trim()){
   const own=newlyComplete.filter(name=>threadId(next.runs[name])===activeThread);
   // A new research deliverable takes the right workspace from an older artifact.
   // Explicit service controls are not displaced.
   if(own.includes("research")&&!serviceOpen)openArtifact("research",false);
   else if(own.includes("build")&&!serviceOpen&&!browserOpen)openArtifact("build",false);
   else if(own.length&&!serviceOpen&&(homeOpen||(browserOpen&&own.includes("browser"))))openArtifact(own.at(-1),false)
  }
  for(const name of newlyComplete)if(selectedKind===name||(selectedKind==="described"&&name==="build")||name==="research")statusText(workOutcome(next.runs[name])==="partial"?"Available files saved; some outputs could not be completed.":"Work is ready.");
  if(!firstScope&&selectedArtifact?.kind==="research"&&next.runs?.research?.state==="complete"&&JSON.stringify(previous.research?.result?.synthesis_option)!==JSON.stringify(next.runs.research.result.synthesis_option))openArtifact("research",false);
  poll()
 }catch(e){if(epoch!==refreshEpoch)return;if(e.status!==401){statusText(e.message);return}
  if(session||state){clearSessionView();applyLanes(Object.fromEntries(["research","build","browser","web","chat","voice"].map(k=>[k,{available:false,reason:"Session ended. Refreshing public availability."}])));statusText("Session ended. Previous work cleared from this screen.");await reloadPublicAvailability(epoch)}
  else{session=false;historyChoice=false;historyMarker=null;$("include-history").checked=false}
 }
}
function poll(){if(!interval&&session&&[...Object.values(state?.runs||{}),...(state?.chat_turns||[])].some(r=>r.state==="pending"||r.state==="running"))interval=setTimeout(refresh,1800)}
$("run").onclick=async()=>{const k=selectedKind;if(activeSpeech||!k||(!directSubmit(k)&&!$("consent").checked)||(k==="chat"&&!directChatReady())||sending||$("run").disabled)return;sending=true;updateSend();try{
 if(!session){await call("/api/session",{});session=true}
 if(realtimeActive()){
   const kind=k==="described"?"build":k==="research-topic"?"research":null;if(!kind||!parallelVoiceLane(kind))throw Error("Review one available work request in this live conversation.");
   const brief=kind==="build"?$("voice-draft").value.trim():researchTopic($("voice-draft").value);await call("/api/voice-work",{kind,brief,consent:true,thread_id:activeThread,...(kind==="build"&&buildMode==="multipage"?{mode:"multipage"}:{})});markWorkDelivery(kind,voiceApprovedDraft());showKind(null);await refresh();statusText("Work requested. You can keep talking.");
 }else if(k==="chat"){const text=$("voice-draft").value,source=activeSourceContext(),history=!!($("include-history").checked&&historyChoice&&historyMarker===activeHistoryScope());
   if(!chatRequest||chatRequest.text!==text||chatRequest.history!==history||chatRequest.locale!==(localeExplicit?locale:null)||chatRequest.thread!==activeThread||chatRequest.source!==(source?.sha||null))chatRequest={id:Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,"0")).join(""),text,history,locale:localeExplicit?locale:null,thread:activeThread,source:source?.sha||null};
   conversationVoice.markSent(chatRequest.id,voiceApprovedDraft());await call("/api/chat",{request_id:chatRequest.id,text,include_history:history,consent:true,...(chatRequest.locale?{locale:chatRequest.locale}:{}),...(history?{history_scope:historyMarker}:{}),...(chatRequest.source?{source_sha256:chatRequest.source}:{}),...(activeThread!=="main"?{thread_id:activeThread}:{})});
   chatRequest=null;showKind(null);$("voice-status").textContent=t("talk");await refresh();
 }else if(k==="web"){const picked=selectedWeb();if(!picked)throw Error("Choose a reviewed source.");const original=$("voice-draft").value.trim(),question=webIntent(original)?.id===picked.id?original:null;await call("/api/web",{source_id:picked.id,consent:true,...(question?{question}:{}),...(activeThread!=="main"?{thread_id:activeThread}:{})});markWorkDelivery("web",voiceApprovedDraft());showKind(null);await refresh();statusText("Public page requested.");
 }else if(k==="research-topic"){const topic=researchTopic($("voice-draft").value);await call("/api/research",{topic,consent:true,...(activeThread!=="main"?{thread_id:activeThread}:{})});markWorkDelivery("research",voiceApprovedDraft());showKind(null);await refresh();statusText("Research requested.");}
 else if(k==="described"){const description=$("voice-draft").value.trim();await call("/api/build",{description,consent:true,...(activeThread!=="main"?{thread_id:activeThread}:{}),...(buildMode==="multipage"?{mode:"multipage"}:{})});markWorkDelivery("build",voiceApprovedDraft());showKind(null);await refresh();statusText("Project requested.");}
 else{await call("/api/run",{kind:k,consent:true,...(activeThread!=="main"?{thread_id:activeThread}:{})});await refresh();if(state?.runs[k]?.state!=="complete")statusText("Request received.")}
 }catch(e){if(e.status===401){await refresh();statusText("Session ended. Previous work cleared from this screen.");return}statusText(e.message);if(k==="described"||k==="research-topic"||k==="web"){$("consent").checked=false;await refresh()}if(k==="chat"){$("consent").checked=false;if(e.status===403){historyChoice=false;historyMarker=null;$("include-history").checked=false}await refresh()}}finally{sending=false;updateSend()}};
let artifactView="preview",previewSequence=0,previewTimer=null,sourceText="";
function clearPreviewTimer(){if(previewTimer!==null)clearTimeout(previewTimer);previewTimer=null;}
function setPreviewSize(size){
 if(!["fit","phone"].includes(size))return;
 $("preview-stage").dataset.size=size;
 $("preview-fit").setAttribute("aria-pressed",String(size==="fit"));
 $("preview-mobile").setAttribute("aria-pressed",String(size==="phone"));
}
function openStaticPreview(){
 const work=selectedArtifact?.work,preview=work?.preview_pages&&Object.hasOwn(work.preview_pages,sitePage)?work.preview_pages[sitePage]:work?.preview,seq=++previewSequence;
 clearPreviewTimer();$("frame").onload=null;$("preview-loading").hidden=true;
 if(!preview){$("frame").removeAttribute("srcdoc");return}
 $("preview-loading").textContent=dt("loading","Opening static preview…");$("preview-loading").hidden=false;
 $("frame").onload=()=>{if(seq!==previewSequence)return;clearPreviewTimer();$("preview-loading").hidden=true};
 $("frame").srcdoc=preview;
 previewTimer=setTimeout(()=>{if(seq!==previewSequence)return;$("preview-loading").hidden=true;$("artifact-feedback").textContent=dt("loadUnavailable","Static preview load not confirmed. Inspect Source or reload.")},4000);
}
$("preview-fit").onclick=()=>setPreviewSize("fit");$("preview-mobile").onclick=()=>setPreviewSize("phone");$("preview-reload").onclick=()=>{if(artifactView==="preview"&&selectedArtifact?.work?.preview)openStaticPreview()};
function renderDocument(value){
 const root=$("document");root.replaceChildren();let list=null;
 for(const raw of String(value||"").split("\n")){
  if(!raw.trim()){list=null;continue}
  const h=/^(#{1,3})\s+(.*)$/.exec(raw),bullet=/^[-*]\s+(.*)$/.exec(raw);
  if(bullet){if(!list){list=document.createElement("ul");root.append(list)}const li=document.createElement("li");li.textContent=bullet[1];list.append(li);continue}
  list=null;const el=document.createElement(h?"h"+h[1].length:"p");el.textContent=h?h[2]:raw;root.append(el)
 }
}
function receiptFacts(work,kind){
 const root=$("receipt-summary");root.replaceChildren();
 const add=(label,value,hash=false)=>{if(value===undefined||value===null||value==="")return;const row=document.createElement("div"),key=document.createElement("small"),val=document.createElement("strong");key.textContent=label;val.textContent=String(value);if(hash)val.className="receipt-hash";row.append(key,val);root.append(row)};
 if(work.preview){
  add(dt("format","Format"),work.manifest?.format);add(locale===I18N.DEFAULT?"Files":t("files"),work.manifest?.files?.length);
  add(dt("digest","Source digest"),work.manifest?.project_sha256,true);add(dt("deployment","Deployment"),work.manifest?.deployment);
  add(dt("model","Model"),work.receipt?.model||work.model);if(work.project_revision){add("Version",work.project_revision.version);add("Origin",work.project_revision.origin);add("Package SHA-256",work.project_revision.zip_sha256,true)}add(dt("review","Source review"),work.manifest?.status);
 }else if(kind==="web"){
  add("Source URL",work.receipt?.source_url);add("HTTP status",work.receipt?.status);add("HTML SHA-256",work.receipt?.response_sha256,true);add("Capture SHA-256",work.receipt?.render_sha256,true);add("Capture mode",work.receipt?.render_mode||"Text only");
 }else if(kind==="browser"){
  if(work.width&&work.height)add("Capture",work.width+" × "+work.height+" px");
  add(dt("jpegDigest","JPEG SHA-256"),work.sha256,true);add(dt("source","Source"),work.observed);add(dt("steps","Steps"),work.steps?.length);
 }else{
  add(dt("sources","Sources"),work.count);add(dt("markdownDigest","Markdown SHA-256"),work.sha256,true);
  if(Number.isFinite(work.observed))add(dt("observed","Observed"),new Date(work.observed*1000).toISOString());
  add(dt("coverage","Coverage records"),work.coverage?.length);
  if(work.report){add("Report source register SHA-256",work.report.source_register_sha256,true);add("Report Markdown SHA-256",work.report.sha256,true);add("Abstract-backed records",work.report.abstract_count);add("Index metadata-only records",work.report.metadata_count);if(Number.isInteger(work.report.primary_count))add("Primary sources read (selected sections/pages)",work.report.primary_count+" inspected / "+work.report.primary_attempts+" attempted");add("PDF status",work.report.pdf_status);add("PDF SHA-256",work.report.pdf_sha256,true)}if(work.synthesis){add("Synthesis evidence packet",work.synthesis.packet_sha256,true);add("Synthesis Markdown SHA-256",work.synthesis.sha256,true);add("Synthesis PDF SHA-256",work.synthesis.pdf_sha256,true);add("Model-organized groups",work.synthesis.grouping?.groups?.length)}
 }
}
// Web artifacts show actual saved text first; the static capture is optional.
let publicCaptureOpen=false;
function resetPublicSource(){
 publicCaptureOpen=false;$("public-source-view").hidden=true;$("public-source-open").hidden=true;$("public-source-open").removeAttribute("href");$("public-source-excerpts").replaceChildren();$("public-source-capture-status").textContent="";$("public-source-capture-toggle").hidden=true;
}
function sourceLink(receipt){const match=webSources.find(x=>x.id===receipt?.source_id&&x.url===receipt?.source_url);return match&&/^https:\/\//.test(match.url)?match.url:null}
function publicSourceView(work){
 const r=work.receipt||{},root=$("public-source-excerpts"),link=sourceLink(r),headings=Array.isArray(r.headings)?r.headings.filter(x=>typeof x==="string"&&x.trim()):[],excerpts=Array.isArray(r.excerpts)?r.excerpts.filter(x=>typeof x==="string"&&x.trim()):[];
 $("public-source-view").hidden=false;$("public-source-title").textContent=work.title||customerText("publicSource");$("public-source-badge").textContent=customerText("publicSource");
 $("public-source-description").textContent=customerText(excerpts.length?"readable":"limited");
 $("public-source-open").textContent=customerText("original");$("public-source-open").hidden=!link;if(link)$("public-source-open").href=link;else $("public-source-open").removeAttribute("href");
 const current=state?.runs?.web; $("public-source-ask").textContent=customerText("ask");$("public-source-ask").hidden=!(link&&current?.state==="complete"&&threadId(current)===activeThread&&current.result?.sha256===work.sha256&&r.sha256===work.sha256);
 root.replaceChildren();
 if(headings.length||excerpts.length){const title=document.createElement("h4");title.textContent=customerText("extracted");root.append(title);for(const value of [...new Set([...headings,...excerpts])]){const node=document.createElement("p");node.textContent=value;root.append(node)}}
 const toggle=$("public-source-capture-toggle");toggle.hidden=r.rendered!==true;toggle.textContent=customerText(publicCaptureOpen?"hideCapture":"capture");toggle.setAttribute("aria-expanded",String(publicCaptureOpen));
 $("browser-capture").hidden=$("browser-image").hidden=!publicCaptureOpen||r.rendered!==true;$("browser-capture-meta").textContent=customerText("captureNote");
}
$("public-source-ask").onclick=()=>askSavedSource();
$("public-source-capture-toggle").onclick=()=>{
 const selected=selectedArtifact;if(selected?.kind!=="web"||selected.work.receipt?.rendered!==true||artifactView!=="preview")return;
 publicCaptureOpen=!publicCaptureOpen;publicSourceView(selected.work);const img=$("browser-image");
 if(publicCaptureOpen){$("public-source-capture-status").textContent=customerText("loadingCapture");img.onload=()=>{if(selectedArtifact===selected&&publicCaptureOpen)$("public-source-capture-status").textContent=""};img.onerror=()=>{if(selectedArtifact===selected&&publicCaptureOpen){$("public-source-capture-status").textContent=customerText("captureUnavailable");img.hidden=true}};img.alt=customerText("captureNote");img.src="/api/web.jpg"}else{$("public-source-capture-status").textContent="";img.removeAttribute("src")}
};
function tab(view){
 if(!["preview","source","receipts"].includes(view))return;
 artifactView=view;for(const n of ["preview","source","receipts"]){$(n).classList.toggle("active",n===view);$(n).setAttribute("aria-pressed",String(n===view))}
 const work=selectedArtifact?.work;if(!work)return;
 const project=!!work.preview,isWeb=selectedArtifact.kind==="web",isBrowser=selectedArtifact.kind==="browser";
 $("public-source-view").hidden=view!=="preview"||!isWeb;
 $("browser-capture").hidden=$("browser-image").hidden=view!=="preview"||!isBrowser;
 $("preview-shell").hidden=view!=="preview"||!project;$("frame").hidden=!project;
 $("document").hidden=view!=="preview"||project||isBrowser||isWeb;$("receipt").hidden=view==="preview";$("receipt-summary").hidden=view!=="receipts";
 $("artifact-toolbar").hidden=view==="receipts"||(!project&&view!=="source");$("preview-controls").hidden=view!=="preview"||!project;
 $("copy-artifact-source").hidden=view!=="source";$("artifact-feedback").textContent="";
 $("site-page-picker").hidden=view!=="preview"||!work.preview_pages;
 if(view==="preview"&&isWeb)publicSourceView(work);
 if(view==="preview"){$("artifact-path").textContent=project?(work.preview_pages?sitePage:work.manifest?.entry||"index.html"):"";if(work.preview_pages){$("site-page").value=sitePage;openStaticPreview()}}
 if(view==="source"){
  const files=work.project?.files||{};
  const valid=project&&selectedFile&&Object.hasOwn(files,selectedFile);
  sourceText=project?(valid?files[selectedFile]:Object.entries(files).map(([name,text])=>name+"\n"+"─".repeat(name.length)+"\n"+text).join("\n\n")):work.content||"";
  $("receipt").textContent=valid?selectedFile+"\n"+"─".repeat(selectedFile.length)+"\n"+sourceText:sourceText|| (isBrowser?"This capture has no retained source text. Open Receipt for its observed steps and image digest.":"No retained source text.");
  $("copy-artifact-source").hidden=!sourceText;
  $("artifact-path").textContent=project?(valid?selectedFile:dt("allFiles","All source files")):(isWeb?"Saved HTML source":isBrowser?dt("plan","Captured plan"):dt("register","Research source register"));
  $("copy-artifact-source").textContent=valid?dt("copyFile","Copy file"):dt("copySource","Copy source");
 }
 for(const el of $("file-list").querySelectorAll("button")){const active=view==="source"&&el.dataset.file===selectedFile;el.classList.toggle("active",active);el.setAttribute("aria-pressed",String(active))}
 if(view==="receipts"){
  receiptFacts(work,selectedArtifact.kind);
  $("receipt").textContent=project?JSON.stringify({manifest:work.manifest,...(work.project_revision?{revision:work.project_revision,handoff:work.deployment_handoff,resume:work.project_resume,original_model_receipt:work.original_model_receipt||work.receipt}:work.model?{model:work.model,receipt:work.receipt}:{origin:"Prepared example"})},null,2):isWeb?JSON.stringify(work.receipt,null,2):isBrowser?JSON.stringify({sha256:work.sha256,steps:work.steps,observed:work.observed,width:work.width,height:work.height},null,2):JSON.stringify({sha256:work.sha256,source_count:work.count,observed_at:new Date(work.observed*1000).toISOString(),coverage:work.coverage,...(work.report?{report:{format:work.report.format,source_register_sha256:work.report.source_register_sha256,markdown_sha256:work.report.sha256,abstract_count:work.report.abstract_count,metadata_count:work.report.metadata_count,primary_count:work.report.primary_count,primary_attempts:work.report.primary_attempts,pdf_status:work.report.pdf_status,pdf_sha256:work.report.pdf_sha256,pdf_bytes:work.report.pdf_bytes}}:{}),...(work.synthesis?{synthesis:{packet_sha256:work.synthesis.packet_sha256,markdown_sha256:work.synthesis.sha256,pdf_sha256:work.synthesis.pdf_sha256,pdf_status:work.synthesis.pdf_status,model_receipt:work.synthesis.model_receipt,grouping:work.synthesis.grouping}}:{})},null,2);
 }
 $("receipt").scrollTop=0;$("document").scrollTop=0;
}
$("copy-artifact-source").onclick=async()=>{
 const work=selectedArtifact,content=sourceText;if(!work||artifactView!=="source"||!content)return;
 try{await navigator.clipboard.writeText(content);if(selectedArtifact===work&&artifactView==="source")$("artifact-feedback").textContent=dt("copied","Copied.")}
 catch{if(selectedArtifact===work&&artifactView==="source")$("artifact-feedback").textContent=dt("clipboard","Clipboard unavailable. Use Download.")}
};
function renderFiles(work){
 selectedFile=null;$("file-list").replaceChildren();
 const files=work.preview&&work.project?.files?Object.keys(work.project.files):[];
 $("file-tree").hidden=!files.length;$("file-workspace").classList.toggle("with-files",!!files.length);
 // Prefer the actual entry point, then style and script, without changing source bytes.
 files.sort((a,b)=>a==="index.html"?-1:b==="index.html"?1:a==="style.css"?-1:b==="style.css"?1:a.localeCompare(b));
 for(const name of files){
  const b=document.createElement("button"),icon=document.createElement("span"),file=document.createElement("span"),size=document.createElement("span");
  b.dataset.file=name;icon.className="file-symbol";icon.textContent=name.endsWith(".html")?"◇":name.endsWith(".css")?"#":"{}";icon.setAttribute("aria-hidden","true");
  file.className="file-name";file.textContent=name;size.className="file-size";const bytes=new TextEncoder().encode(work.project.files[name]).length;size.textContent=bytes<1024?bytes+" B":(bytes/1024).toFixed(1)+" KB";size.setAttribute("aria-hidden","true");
  b.setAttribute("aria-label",name);b.setAttribute("aria-pressed","false");b.append(icon,file,size);b.onclick=()=>{selectedFile=name;if(work.preview_pages&&Object.hasOwn(work.preview_pages,name)){sitePage=name;$("site-page").value=name}tab("source")};$("file-list").append(b)
 }
}
function renderSitePages(work,kind){
 sitePage="index.html";$("site-page").replaceChildren();$("site-page-picker").hidden=!work.preview_pages;$("open-built-site").hidden=!work.preview_pages;if(work.preview_pages&&kind==="build")$("open-built-site").setAttribute("href","/api/site/index.html");else $("open-built-site").removeAttribute("href");const kit=$("node-preview-kit");kit.hidden=kind!=="build"||!work.preview_pages;if(!kit.hidden)kit.href="/api/node-preview.zip";else kit.removeAttribute("href");
 for(const page of work.manifest?.pages||[]){if(!work.preview_pages||!Object.hasOwn(work.preview_pages,page.path))continue;const opt=document.createElement("option");opt.value=page.path;opt.textContent=page.label;$("site-page").append(opt)}
 $("site-page").value=sitePage;
}
$("site-page").onchange=()=>{const work=selectedArtifact?.work,path=$("site-page").value;if(work?.preview_pages&&Object.hasOwn(work.preview_pages,path)){sitePage=path;tab("preview")}};
let synthesisBusy=false,researchView="brief";
function resetSynthesis(){researchView="brief";$("research-synthesis").hidden=true;$("synthesis-consent-row").hidden=true;$("synthesis-consent").checked=false;$("synthesis-submit").hidden=true;$("synthesis-submit").disabled=true;$("synthesis-exports").hidden=true;$("synthesis-status").textContent="";for(const id of ["download-synthesis","download-synthesis-pdf"])$(id).removeAttribute("href");$("download-synthesis-pdf").hidden=true;}
function syncSynthesis(work){resetSynthesis();if(!work?.report)return;const option=work.synthesis_option||{},s=work.synthesis;$("research-synthesis").hidden=false;if(s?.format==="phantom-evidence-report/v1"&&s.source_register_sha256===work.sha256&&s.packet_sha256===option.packet_sha256){$("synthesis-status").textContent="Cited evidence synthesis saved. Model-organized exact excerpts, not verified full-paper findings.";$("synthesis-exports").hidden=false;$("download-synthesis").href="/api/research-synthesis.md";if(s.pdf_status==="ready"){$("download-synthesis-pdf").hidden=false;$("download-synthesis-pdf").href="/api/research-synthesis.pdf"}researchView="synthesis";return}
 if(option.state==="pending"||option.state==="running"){$("synthesis-status").textContent="Organizing cited evidence… Your original brief remains ready.";return}if(option.state==="complete"||option.state==="uncertain"||option.state==="unavailable"||option.error){$("synthesis-status").textContent=option.error||"No retained evidence synthesis available. Original brief preserved; no automatic retry.";return}
 if(option.available){$("synthesis-status").textContent=option.excerpt_count+" exact abstract excerpts are available. Optional one-turn synthesis; no full-paper claim.";$("synthesis-consent-row").hidden=false;$("synthesis-submit").hidden=false}else $("synthesis-status").textContent="Synthesis requires a retained two-source evidence packet and an available existing model turn. Original brief remains ready."}
$("synthesis-consent").onchange=()=>{$("synthesis-submit").disabled=!$("synthesis-consent").checked||synthesisBusy};
$("synthesis-submit").onclick=async()=>{const selected=selectedArtifact,option=selected?.work?.synthesis_option,scope=state?.history_scope;if(synthesisBusy||selected?.kind!=="research"||!option?.available||!$("synthesis-consent").checked||!scope||hfActive()||activeSpeech||recordingState==="recording"||transcribing)return;synthesisBusy=true;$("synthesis-submit").disabled=true;$("synthesis-consent").checked=false;try{await call("/api/research-synthesis",{packet_sha256:option.packet_sha256,source_register_sha256:option.source_register_sha256,consent:true});if(state?.history_scope===scope&&selectedArtifact===selected)$("synthesis-status").textContent="One model turn requested. Existing brief remains available.";await refresh()}catch(e){if(state?.history_scope===scope&&selectedArtifact===selected)$("synthesis-status").textContent=e.message||"Request unavailable; no automatic retry.";await refresh()}finally{synthesisBusy=false}};
$("show-synthesis").onclick=()=>{if(selectedArtifact?.kind==="research"&&selectedArtifact.work.synthesis){researchView="synthesis";renderDocument(selectedArtifact.work.synthesis.markdown);tab("preview")}};
$("show-evidence-brief").onclick=()=>{if(selectedArtifact?.kind==="research"&&selectedArtifact.work.report){researchView="brief";renderDocument(selectedArtifact.work.report.markdown);tab("preview")}};
function resetResearchDownloads(){resetSynthesis();for(const id of ["download-report","download-report-pdf"])$(id).removeAttribute("href");$("research-downloads").hidden=true;$("research-pdf-status").textContent="";$("download-report-pdf").hidden=true;}
// Existing Workspace view, one retained project; no extra model calls.
let revisionDraft=null,revisionPending=null,revisionEpoch=0,revisionBusy=false;
function resetProjectRevisionPanel(){
 revisionEpoch++;revisionDraft=null;revisionPending=null;revisionBusy=false;
 $("project-revision-panel").hidden=true;$("project-editor").hidden=true;$("project-edit-fields").replaceChildren();
 $("project-revision-note").value="";$("project-revision-status").textContent="";$("project-resume-note").textContent="";$("project-version-list").replaceChildren();
 $("project-versions").open=false;$("project-save-version").disabled=false;
}
function renderProjectRevisionPanel(work){
 const meta=work?.project_revision,design=work?.manifest?.generation?.design_spec;
 if(!meta||!design||!Array.isArray(work.revision_history))return;
 $("project-revision-panel").hidden=false;$("project-version-title").textContent="Version "+meta.version+" · "+(meta.version?"Edited":"Original");
 const canEdit=meta.version<8&&threadId(state?.runs?.build)===activeThread;
 $("project-edit-toggle").disabled=!canEdit;$("project-revision-status").textContent=canEdit?"Source saved in this project.":meta.version>=8?"Revision limit reached. Download source.":"Open the original project conversation to edit.";
 $("project-resume-note").textContent=work.project_resume?("Resume: "+work.project_resume.next_action):"";
 $("project-version-list").replaceChildren();
 for(const item of [...work.revision_history].reverse()){
  const row=document.createElement("div"),left=document.createElement("div"),title=document.createElement("strong"),hash=document.createElement("small"),link=document.createElement("a");
  title.textContent="v"+item.version+" · "+item.note;hash.textContent="ZIP SHA-256: "+item.zip_sha256;left.append(title,hash);
  link.textContent="Download ZIP ↓";link.href=item.download;link.download="";row.append(left,link);$("project-version-list").append(row);
 }
}
function editField(container,obj,key,label,options){
 const wrap=document.createElement("label");wrap.textContent=label;let field;
 if(options){field=document.createElement("select");for(const value of options){const opt=document.createElement("option");opt.value=value;opt.textContent=value;field.append(opt)}}else{field=document.createElement(key==="body"||key==="hero_body"||key==="summary"?"textarea":"input");field.required=true;field.maxLength=400;if(field.tagName==="TEXTAREA")field.rows=2}
 field.value=obj[key];field.dataset.designField=key;field.oninput=()=>{obj[key]=field.value};wrap.append(field);container.append(wrap);
}
function editSections(container,sections){
 for(const [i,section] of sections.entries()){
  const group=document.createElement("details"),label=document.createElement("summary");label.textContent="Section "+(i+1)+" · "+section.heading;group.append(label);editField(group,section,"heading","Heading");editField(group,section,"body","Body");
  for(const [j,card] of section.cards.entries()){editField(group,card,"heading","Card "+(j+1)+" heading");editField(group,card,"body","Card "+(j+1)+" body")}container.append(group);
 }
}
function openProjectEditor(intent=null){
 const work=selectedArtifact?.work,meta=work?.project_revision;if(selectedArtifact?.kind!=="build"||!meta||meta.version>=8||!work.manifest?.generation?.design_spec||threadId(state?.runs?.build)!==activeThread||revisionBusy)return false;
 if(intent&&(intent.scope!==state?.history_scope||intent.thread!==activeThread||intent.version!==meta.version||intent.sha!==meta.source_sha256))return false;
 const proposal=intent?window.PhantomVoiceWorkspace?.draftProjectChange(work.manifest.generation.design_spec,intent):null;
 if(intent&&!proposal)return false;
 revisionDraft=proposal?proposal.design:JSON.parse(JSON.stringify(work.manifest.generation.design_spec));revisionPending=null;
 const fields=$("project-edit-fields");fields.replaceChildren();editField(fields,revisionDraft,"title","Project title");editField(fields,revisionDraft,"summary","Description");editField(fields,revisionDraft,"theme","Theme",["midnight","garden","warm","ocean"]);editField(fields,revisionDraft,"layout","Layout",["editorial","grid","stack"]);
 if(revisionDraft.pages){for(const page of revisionDraft.pages){const group=document.createElement("details"),label=document.createElement("summary");label.textContent=page.label+" page";group.append(label);editField(group,page,"label","Navigation label");editField(group,page,"heading","Page heading");editField(group,page,"body","Page text");editSections(group,page.sections);fields.append(group)}}else{editField(fields,revisionDraft,"hero_heading","Headline");editField(fields,revisionDraft,"hero_body","Introduction");editSections(fields,revisionDraft.sections)}
 $("project-editor").hidden=false;$("project-revision-note").value=proposal?"Update "+proposal.field:"";
 if(proposal){$("project-revision-status").textContent="Review "+proposal.field+": "+proposal.before+" → "+proposal.after+". Save new version to write the files.";
  const matches=[...fields.querySelectorAll("[data-design-field]")].filter(el=>el.dataset.designField===proposal.key&&el.value===proposal.after),field=matches[0];
  if(field){for(let n=field.parentElement;n&&n!==fields;n=n.parentElement)if(n.tagName==="DETAILS")n.open=true;field.focus()}else $("project-revision-note").focus();
 }else $("project-revision-note").focus();
 return true;
}
$("project-edit-toggle").onclick=()=>{
 if(revisionBusy)return;
 if(!$("project-editor").hidden){$("project-editor").hidden=true;revisionDraft=null;$("project-edit-fields").replaceChildren();return}
 openProjectEditor();
};
$("project-edit-cancel").onclick=()=>{if(revisionBusy)return;revisionDraft=null;revisionPending=null;$("project-editor").hidden=true;$("project-edit-fields").replaceChildren();$("project-revision-note").value=""};
$("project-editor").onsubmit=async event=>{
 event.preventDefault();const work=selectedArtifact?.work,meta=work?.project_revision,scope=state?.history_scope,thread=activeThread,epoch=revisionEpoch;
 if(revisionBusy||!revisionDraft||!meta||selectedArtifact.kind!=="build"||threadId(state?.runs?.build)!==thread||!scope)return;
 const payload={thread_id:thread,base_version:meta.version,base_sha256:meta.source_sha256,design:JSON.parse(JSON.stringify(revisionDraft)),note:$("project-revision-note").value.trim(),consent:true};const key=JSON.stringify(payload);
 if(!revisionPending||revisionPending.key!==key)revisionPending={key,id:Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,"0")).join("")};
 revisionBusy=true;$("project-save-version").disabled=true;$("project-revision-status").textContent="Compiling and saving new source…";
 try{
  const result=await call("/api/build/revise",{...payload,request_id:revisionPending.id});
  if(epoch!==revisionEpoch||scope!==state?.history_scope||thread!==activeThread)return;
  await refresh();if(epoch!==revisionEpoch||scope!==state?.history_scope||thread!==activeThread)return;
  await openArtifact("build",false);$("project-revision-status").textContent="Version "+result.revision.version+" saved. Preview, source and verified ZIP are ready.";
 }catch(e){if(epoch===revisionEpoch)$("project-revision-status").textContent=e.message||"Version not confirmed. Reopen the project before retrying."}
 finally{if(epoch===revisionEpoch){revisionBusy=false;$("project-save-version").disabled=false}}
};
function showArtifact(work,kind,label,download){
 hideAuxiliaryWork();resetPublicSource();$("browser-image").onload=null;$("browser-image").onerror=null;
 renderFiles(work);renderSitePages(work,kind);$("fixed-example").hidden=kind!=="sample"||!modelEnabled||!buildAvailable||!!state?.runs?.build;
 serviceOpen=false;browserOpen=false;homeOpen=false;$("browser-workspace").hidden=true;$("workspace-home").classList.remove("active");$("service-panel").hidden=true;$("service-tab").classList.remove("active");
 selectedArtifact={work,kind};if(kind==="build")renderProjectRevisionPanel(work);if(kind!=="sample")rememberWork(kind);
 for(const id of ["sample","live-research","live-build","live-browser","live-web"])$(id).classList.toggle("active",id===(kind==="sample"?"sample":"live-"+kind));
 $("work").hidden=false;$("empty").hidden=true;$("title").textContent=(kind==="research"&&work.report?.title)||work.title||work.manifest?.title;$("label").textContent=label;
 $("artifact-type").textContent=kind==="sample"?dt("example","Prepared example"):kind==="browser"?dt("capture","Browser capture"):kind==="web"?customerText("publicSource"):work.preview?dt("project","Project deliverable"):dt("research","Research deliverable");
 $("download").href=kind==="build"&&work.project_revision?.download?work.project_revision.download:download;$("download").setAttribute("download","");$("download-label").textContent=kind==="browser"?"JPEG":work.preview?dt("download","Download ZIP"):"Markdown";
 $("filetype").textContent=kind==="browser"?"JPEG · actual capture":work.preview?Object.keys(work.project.files).length+" files · ZIP":"Markdown";
  resetResearchDownloads();const report=kind==="research"&&work.report?.format==="phantom-evidence-report/v1"&&work.report.source_register_sha256===work.sha256?work.report:null;if(report){$("research-downloads").hidden=false;$("download-report").href="/api/research-report.md";$("download-label").textContent="Sources MD";$("filetype").textContent="Report · Markdown + "+(report.pdf_status==="ready"?"PDF":"sources");if(report.pdf_status==="ready"){$("download-report-pdf").hidden=false;$("download-report-pdf").href="/api/research-report.pdf"}else $("research-pdf-status").textContent="PDF unavailable; Markdown ready."}if(report)syncSynthesis(work);renderDocument(researchView==="synthesis"&&kind==="research"?work.synthesis.markdown:report?.markdown||work.content);if(kind==="web"){$("browser-image").removeAttribute("src");$("browser-capture-meta").textContent=customerText("captureNote")}else if(kind==="browser"){$("browser-image").src="/api/browser.jpg";$("browser-image").alt="Actual offline Notes browser capture";$("browser-capture-meta").textContent=work.width&&work.height?work.width+" × "+work.height+" px · "+dt("actualCapture","actual offline capture"):dt("actualCapture","Actual offline capture")}else{$("browser-image").removeAttribute("src");$("browser-capture-meta").textContent=""}
 $("artifact-footer").textContent=kind==="research"&&work.report_unavailable?work.report_unavailable:kind==="browser"?dt("browserFooter","Owned offline fixture · no external writes"):kind==="web"?customerText("sourceFooter"):work.preview?dt("previewFooter","Static preview · Scripts disabled"):dt("researchFooter","Source register · Review primary sources");
 setPreviewSize("fit");tab("preview");if(!work.preview_pages)openStaticPreview();
}
async function openArtifact(k,showMobile){try{if(k==="sample"){if(!sample){sample=await call("/api/sample");setModel(sample.model_enabled,sample.build_provider,sample.build_available);setBrowser(sample.browser_enabled);setChat(sample.chat_enabled,sample.chat_available,sample.chat_remaining,sample);setRecorded(sample.recorded_voice_enabled,sample.recorded_voice_available,sample.recorded_voice_remaining);setRealtime(sample);if(!session){setWebSources(sample.web_sources);applyLanes(sample.lanes)}}showArtifact(sample,k,"Prepared example · Not model-generated","/api/sample.zip")}else{const r=state?.runs[k];if(r?.state!=="complete")return;showArtifact(r.result,k,k==="research"?"Research complete · "+r.result.count+" public sources":k==="browser"?"Local Notes · Captured screen":k==="web"?customerText("sourceLabel")+" · "+r.result.receipt?.source_url:r.result.manifest?.generation?"Project · Source files ready":r.result.receipt?.provider==="Meta Model API"?"Model-built · Project files ready":"Model-built · Project files ready",k==="research"?"/api/research.md":k==="browser"?"/api/browser.jpg":k==="web"?"/api/web.md":"/api/build.zip")}if(showMobile)setView("work")}catch(e){statusText(e.message)}}
$("live-web").onclick=()=>{if(state?.runs?.web?.state==="complete")openArtifact("web",true);else if(!state?.runs?.web){setView("chat");$("web").click()}};$("sample").onclick=()=>openArtifact("sample",true);$("live-research").onclick=()=>{if(state?.runs?.research?.state==="complete")openArtifact("research",true);else if(!state?.runs?.research){setView("chat");$("research").click()}};$("live-build").onclick=()=>{if(state?.runs?.build?.state==="complete")openArtifact("build",true);else if(!state?.runs?.build){setView("chat");$("build").click()}};$("live-browser").onclick=()=>{
 if(state?.runs?.browser?.state==="complete")openArtifact("browser",true);else showBrowserWorkspace();
};
const workNames={web:"Public webpage",research:"Research paper sources",build:"Daily focus dashboard",browser:"Notes browser capture"};
const phases={pending:"Queued",running:"In progress",complete:"Ready",partial:"Partial",unavailable:"Unavailable",interrupted:"Interrupted"};
function workOutcome(run){return run?.outcome||run?.state}
function workEventTime(ts){return Number.isSafeInteger(ts)&&ts>=0?new Date(ts*1000).toLocaleString(locale,{dateStyle:"medium",timeStyle:"short"}):"Time unavailable"}
function workActivity(run,kind,wasOpen){
 const details=document.createElement("details"),summary=document.createElement("summary"),list=document.createElement("ol");
 details.className="work-activity";details.dataset.kind=kind;details.open=wasOpen;summary.textContent="Activity & status";details.append(summary);
 for(const event of run.events||[]){const li=document.createElement("li"),label=document.createElement("span"),time=document.createElement("time");label.textContent=phases[event.state]||event.state;time.textContent=workEventTime(event.observed);if(Number.isSafeInteger(event.observed)&&event.observed>=0)time.dateTime=new Date(event.observed*1000).toISOString();li.append(label,time);list.append(li)}
 if(!list.children.length){const li=document.createElement("li");li.textContent="This work predates activity history. Current status is saved.";list.append(li)}
 details.append(list);
 const outcome=workOutcome(run);
 if(outcome==="interrupted"||outcome==="unavailable"||outcome==="partial"){const p=document.createElement("p");p.textContent=outcome==="interrupted"?"Interrupted before completion. No automatic retry; existing allowance remains consumed.":outcome==="partial"?(run.result?.report_unavailable||"Source register and available files are preserved; some outputs could not be completed."):(run.result?.message||"This work could not finish. No automatic retry; existing allowance remains consumed.");details.append(p)}
 return details
}
function renderWorkSearch(){
 const query=$("work-search").value.trim(),active=!!query,results=$("work-search-results"),status=$("work-search-status"),scope=state?.history_scope;
 results.replaceChildren();results.hidden=!active;status.hidden=!active;$("work-list").hidden=active;
 if(!active){status.textContent="";$("work-empty").hidden=Object.keys(state?.runs||{}).length+(state?.images?.length||0)>0;return}
 $("work-empty").hidden=true;
 const outcome=window.PhantomWorkSearch.search(state,query,scope);
 status.textContent=outcome.total?Math.min(outcome.total,outcome.matches.length)+" of "+outcome.total+" saved matches · saved text and names only": "No saved matches. Search file text, source register text or image names; no live web search.";
 for(const match of outcome.matches){
  const b=document.createElement("button"),title=document.createElement("strong"),detail=document.createElement("small"),snippet=document.createElement("span"),receipt=document.createElement("small");
  b.type="button";b.className="work-search-result";title.textContent=match.title;detail.textContent=match.provenance+" · "+match.thread;snippet.textContent=match.excerpt?match.excerpt+(match.excerptTruncated?" …":""):"";receipt.textContent="Saved SHA-256 "+match.sha256.slice(0,12)+"…";b.append(title,detail);if(match.excerpt)b.append(snippet);b.append(receipt);
  b.onclick=async()=>{
   if(!scope||scope!==state?.history_scope)return;
   // Revalidate against the current scoped retained data in case a saved image
   // was removed or a scope changed while the result was visible.
   const fresh=window.PhantomWorkSearch.search(state,query,scope).matches.some(x=>x.kind===match.kind&&x.image===match.image&&x.file===match.file&&x.reference===match.reference&&x.view===match.view&&x.sha256===match.sha256);
   if(!fresh){renderWorkSearch();return}
   if(match.kind==="image"){openSavedImage(match.image,true);return}
   await openArtifact(match.kind,true);
   if(scope!==state?.history_scope||selectedArtifact?.kind!==match.kind)return;
   if(match.file){const files=selectedArtifact.work.project?.files;if(files&&Object.hasOwn(files,match.file)){selectedFile=match.file;tab("source")}}
   else if(match.view==="source"){tab("source");if(match.reference)$("artifact-feedback").textContent="Saved citation "+match.reference+" in this source register."}
   else if(match.view==="report"&&selectedArtifact.work.report){researchView="brief";renderDocument(selectedArtifact.work.report.markdown);tab("preview")}
   else if(match.view==="synthesis"&&selectedArtifact.work.synthesis){researchView="synthesis";renderDocument(selectedArtifact.work.synthesis.markdown);tab("preview")}
  };
  results.append(b)
 }
}
$("work-search").addEventListener("input",renderWorkSearch);
function renderWorkHome(){
 for(const k of ["research","build","web"]){const run=state?.runs?.[k];$("live-"+k).disabled=!!run&&run.state!=="complete";}
 const runs=Object.entries(state?.runs||{}).filter(([k])=>Object.hasOwn(workNames,k));const images=state?.images||[],count=runs.length+images.length;
 $("work-count").textContent=locale===I18N.DEFAULT?count+" "+(count===1?"item":"items"):new Intl.NumberFormat(locale).format(count);
 $("work-empty").hidden=count>0;
 const openActivity=new Set(Array.from($("work-list").querySelectorAll("details[open][data-kind]"),x=>x.dataset.kind));
 $("work-list").replaceChildren();
 for(const item of images){const card=document.createElement("button"),info=document.createElement("div"),title=document.createElement("strong"),detail=document.createElement("small"),badge=document.createElement("span");card.className="work-row";title.textContent=item.name;detail.textContent="Saved image · "+item.width+" × "+item.height+" px";badge.textContent="Ready";badge.className="work-phase complete";info.append(title,detail);card.append(info,badge);card.onclick=()=>openSavedImage(item.id);$("work-list").append(card)}
 for(const [kind,run] of runs){
  const card=document.createElement("button");card.className="work-row";card.disabled=run.state!=="complete";
  const info=document.createElement("div"),title=document.createElement("strong"),detail=document.createElement("small"),badge=document.createElement("span");
  title.textContent=kind==="build"&&run.state==="complete"?(run.result.project?.title||run.result.title||"Static project"):kind==="build"&&["described","multipage"].includes(state?.build_request?.mode)?"Your project":kind==="research"&&state?.research_request?.mode==="described"?state.research_request.topic:workNames[kind];detail.textContent=run.state==="complete"?(kind==="research"?(run.result.count+" sources · "+(run.result.report?run.result.report.pdf_status==="ready"?"Report MD/PDF":"Report MD":"Markdown")):kind==="browser"?"Actual Chromium capture · JPEG":kind==="web"?"Public source · Markdown":"Project files · ZIP"):(phases[run.state]||"Unavailable");
  badge.textContent=phases[workOutcome(run)]||"Unavailable";badge.className="work-phase "+workOutcome(run);
  const group=document.createElement("article");group.className="work-item";
  info.append(title,detail);card.append(info,badge);card.onclick=()=>openArtifact(kind,true);group.append(card,workActivity(run,kind,openActivity.has(kind)));$("work-list").append(group);
 }
 renderWorkSearch();
}
function showWorkHome(){
 hideAuxiliaryWork();rememberWork("home");
 homeOpen=true;serviceOpen=false;browserOpen=false;$("browser-workspace").hidden=true;selectedArtifact=null;$("work").hidden=true;$("service-panel").hidden=true;$("empty").hidden=false;
 for(const id of ["sample","live-research","live-build","live-browser","live-web","service-tab"])$(id).classList.remove("active");
 $("workspace-home").classList.add("active");renderWorkHome();
}
$("workspace-home").onclick=()=>{showWorkHome();setView("work")};
function renderBrowserWorkspace(){
 const run=state?.runs?.browser;
 $("browser-state").textContent=run?phases[run.state]||"Unavailable":laneReason("browser")|| (browserEnabled?"Ready":"Unavailable");
 $("browser-prepare").disabled=!!run||!browserEnabled||!!laneReason("browser");
}
function showBrowserWorkspace(){
 hideAuxiliaryWork();
 if(state?.runs?.browser?.state==="complete"){openArtifact("browser",true);return}
 browserOpen=true;homeOpen=false;serviceOpen=false;selectedArtifact=null;
 $("work").hidden=true;$("service-panel").hidden=true;$("empty").hidden=true;$("browser-workspace").hidden=false;
 for(const id of ["sample","live-research","live-build","live-browser","live-web","service-tab","workspace-home"])$(id).classList.toggle("active",id==="live-browser");
 renderBrowserWorkspace();setView("work");
}
$("browser-prepare").onclick=()=>{setView("chat");showKind("browser")};
function openServices(kind="all"){
 hideAuxiliaryWork();
 if(!["all","esim","wallet","swap","send"].includes(kind))return;
 serviceOpen=true;browserOpen=false;$("browser-workspace").hidden=true;homeOpen=false;$("workspace-home").classList.remove("active");$("work").hidden=true;$("empty").hidden=true;$("service-panel").hidden=false;
 for(const id of ["sample","live-research","live-build","live-browser","live-web"])$(id).classList.remove("active");
 $("service-tab").classList.add("active");
 for(const el of document.querySelectorAll("[data-service]")){el.classList.toggle("active",el.dataset.service===kind);el.setAttribute("aria-pressed",String(el.dataset.service===kind))}
 for(const el of document.querySelectorAll("[data-handoff]"))el.hidden=el.dataset.handoff!==kind;
 setView("work");
}
$("services").onclick=$("service-tab").onclick=()=>openServices();
for(const el of document.querySelectorAll("[data-service]"))el.onclick=()=>openServices(el.dataset.service);
$("preview").onclick=()=>tab("preview");$("source").onclick=()=>{selectedFile=null;tab("source")};$("receipts").onclick=()=>tab("receipts");
// Editable voice draft; only explicit reviewed send can submit text or fixed tasks.
const TASK_WORDS=new Map([
 ["research","research"],["research a topic","research"],["find sources","research"],["find sources on durable workflow replay and intent logging","research"],
 ["browser","browser"],["use the browser","browser"],["open the browser","browser"],["create a reading plan","browser"],["create a reading plan in the local notes browser","browser"],
 ["build","build"],["build a project","build"],["build a daily focus dashboard","build"],["create a dashboard","build"]]);
const stopAudio=()=>conversationVoice.interrupt();
function speakLocal(text){if(hfActive())handsfree.stop("Conversation stopped for manual playback.");conversationVoice.interrupt();conversationVoice.speakLocal(text)}
function visibleAnswer(){
 const pane=$("chat-panel").getBoundingClientRect(),items=[...$("messages").querySelectorAll("[data-readable='yes']")].reverse();
 for(const item of items){const r=item.getBoundingClientRect();if(r.width&&r.height&&r.bottom>Math.max(0,pane.top)&&r.top<Math.min(innerHeight,pane.bottom)&&r.right>0&&r.left<innerWidth)return item.textContent}return null
}
function voiceContext(){
 const r=state?.runs?.build,work=r?.state==="complete"?r.result:null,m=work?.project_revision;
 const project=work?.project?.files&&work.manifest?.project_sha256?{scope:state.history_scope,thread:threadId(r),sameThread:threadId(r)===activeThread,version:m?.version??0,sha:m?.source_sha256??work.manifest.project_sha256,editable:!!(m&&work.manifest?.generation?.design_spec),files:Object.keys(work.project.files)}:null;
 return {finalized:draftFinalized,reviewed:true,selectedArtifact:serviceOpen||homeOpen||browserOpen?null:selectedArtifact?.kind||null,completedArtifacts:Object.keys(state?.runs||{}).filter(k=>state.runs[k].state==="complete"),visibleAnswerAvailable:!!visibleAnswer(),project}
}
function localLabel(intent){if(intent.type.startsWith("project-"))return intent.type==="project-file"?"Open saved "+intent.value:intent.type==="project-change"?"Review change to "+intent.value:intent.type==="project-edit"?"Open project editor":"Open project "+intent.value;return intent.type==="clear-view"?"Clear chat view (saved work stays)":intent.type==="service"?"Review "+({all:"services",esim:"travel eSIM",wallet:"wallet",swap:"swap",send:"send"}[intent.value]):intent.type==="view"?(intent.value==="work"?"Open workspace":"Open chat"):intent.type==="tab"?"Show "+intent.value:intent.type==="artifact"?"Open completed "+intent.value:"Read visible answer"}
async function applyLocal(intent){
 const fresh=window.PhantomVoiceWorkspace?.interpret($("voice-draft").value,voiceContext());
 if(!fresh||JSON.stringify(fresh)!==JSON.stringify(intent)){showKind(null,true);$("voice-status").textContent="Workspace changed. Review again.";return}
 const answer=visibleAnswer();showKind(null);
 if(fresh.type==="clear-view")clearVisibleChat();
 else if(fresh.type==="view")setView(fresh.value);
 else if(fresh.type==="tab"){setView("work");tab(fresh.value)}
 else if(fresh.type==="service")openServices(fresh.value);
 else if(fresh.type==="artifact")await openArtifact(fresh.value,true);
 else if(fresh.type.startsWith("project-")){
   await openArtifact("build",true);
   const now=voiceContext().project;
   if(!now||now.scope!==fresh.scope||now.thread!==fresh.thread||now.version!==fresh.version||now.sha!==fresh.sha||selectedArtifact?.kind!=="build"){statusText("Project changed. Review again.");return}
   if(fresh.type==="project-view")tab(fresh.value);
   else if(fresh.type==="project-file"){selectedFile=fresh.value;tab("source")}
   else if(!openProjectEditor(fresh.type==="project-change"?fresh:null)){statusText("Project edit could not be prepared. Review the saved version.");return}
 }else if(fresh.type==="read"&&answer)speakLocal(answer);
 if(fresh.type!=="clear-view")$("voice-status").textContent="Workspace command applied.";
}
function researchTopic(raw){return raw.trim().replace(/^research(?: topic)?[ :]+/i,"").trim()}
function describedResearchIntent(raw){return /^research(?: topic)?[ :]+[\p{L}\p{N}]/iu.test(raw.trim())&& !/\?$/.test(raw.trim())&& !/^research a topic[.!]?$/i.test(raw.trim())}
function multipageIntent(raw){return window.PhantomVoiceWorkspace?.buildRequest(raw)?.mode==="multipage"}
function describedBuildIntent(raw){return !!window.PhantomVoiceWorkspace?.buildRequest(raw)}
function stageProjectCommand(raw){
 const parsed=window.PhantomVoiceWorkspace?.projectIntent(raw,voiceContext());if(!parsed)return false;
 sourceContext=null;showKind(null,true);$("review-draft").hidden=false;$("clear").hidden=false;
 if(parsed.type==="unavailable"){
  $("review-draft").textContent="Review";$("voice-status").textContent=parsed.reason==="file-not-retained"?"That file is not in the saved project. Open the project files.":parsed.reason==="project-edit-unavailable"?"This project cannot be edited here. Open its saved files.":"Open the conversation that owns the completed project.";updateSend();return true;
 }
 localIntent=parsed;$("review-draft").textContent="Apply";$("voice-status").textContent=localLabel(parsed)+" · tap Apply";updateSend();return true;
}
function routeFinalTranscript(text,held=false){
 draftFinalized=true;chatReviewRequired=held;$("voice-draft").value=text;
 if(stageProjectCommand(text))return;
 if(sourceDraftReady(text)){showKind("chat",true);$("voice-status").textContent="Saved source attached. Review your question and send."}
 else if(unsupportedWebIntent(text)){showKind(null,true);$("voice-status").textContent="Unsupported website. Choose a supported public source."}
 else{const source=webIntent(text);if(source){$("web-source").value=source.id;showKind("web",true)}else showKind(describedResearchIntent(text)?"research-topic":describedBuildIntent(text)?"described":"chat",true);
  $("voice-status").textContent=held?"Transcript ready. Review the request before sending.":"Transcript ready. Edit or send."}
 $("review-draft").hidden=false;$("clear").hidden=false;
}
function reviewDraft(explicit=false){
 if(activeSpeech||hfActive())return;
 const raw=$("voice-draft").value,v=raw.trim().toLowerCase().replace(/[.!?]+$/,"").replace(/\s+/g," ");
 if(explicit&&draftFinalized)chatReviewRequired=false;
 if(explicit&&!draftFinalized){showKind(null,true);$("voice-status").textContent="Continue or edit the draft first.";return}
 if(sourceDraftReady(raw)){showKind("chat",true);$("voice-status").textContent="Saved source attached. Send your question.";return}const publicSource=webIntent(raw);if(publicSource){$("web-source").value=publicSource.id;showKind("web",true);$("voice-status").textContent="Read the exact public source first. Then ask Phantom about the saved source.";return}if(unsupportedWebIntent(raw)){showKind(null,true);$("voice-status").textContent="This website is not in the supported public-source list. Choose a supported site or ask a general question.";return}
 if(explicit&&localIntent){const intent=localIntent;localIntent=null;applyLocal(intent);return}
 const parsed=explicit?window.PhantomVoiceWorkspace?.interpret(raw,voiceContext()):null;
 if(parsed?.type==="unavailable"){showKind(null,true);$("voice-status").textContent="That answer or artifact isn't ready.";return}
 if(parsed&&parsed.type!=="select-task"){
  showKind(null,true);localIntent=parsed;$("review-draft").hidden=false;$("review-draft").textContent="Apply";$("voice-status").textContent=localLabel(parsed)+" · tap Apply";updateSend();return
 }
 if((selectedKind==="research-topic"||describedResearchIntent(raw))&&v){showKind("research-topic",true);$("voice-status").textContent="Review the research topic and send.";return}
 if((selectedKind==="described"||describedBuildIntent(raw))&&v){showKind("described",true);$("voice-status").textContent="Review the project description and send.";return}
 const k=parsed?.type==="select-task"?parsed.value:TASK_WORDS.get(v);
 if(k==="research"&&v!=="find sources on durable workflow replay and intent logging"){showKind("research-topic");$("voice-status").textContent="Enter your public research topic.";return}
 if(k==="build"){showKind("described");$("voice-status").textContent="Describe the project you want.";return}
 showKind(k||(v?"chat":null),true);$("review-draft").hidden=!$("voice-draft").value;
 $("clear").hidden=!$("voice-draft").value&&!k;
 $("voice-status").textContent=k?"Task selected. Review and send.":v?"Review draft or send as chat.":"Talk or choose a tool";
}
$("voice-draft").oninput=()=>{voiceHandoff=null;if(hfActive())handsfree.stop("Transcript edited. Review and send manually.");chatReviewRequired=false;draftFinalized=true;if(stageProjectCommand($("voice-draft").value))return;if(sourceDraftReady($("voice-draft").value)){showKind("chat",true);$("voice-status").textContent="Saved source attached. Send your question.";return}const publicSource=webIntent($("voice-draft").value);if(publicSource){$("web-source").value=publicSource.id;showKind("web",true);$("voice-status").textContent="Read the exact public source first. Then ask Phantom about the saved source.";return}if(unsupportedWebIntent($("voice-draft").value)){showKind(null,true);$("review-draft").hidden=false;$("voice-status").textContent="Unsupported website. Choose a supported public source.";return}if(multipageIntent($("voice-draft").value))buildMode="multipage";showKind(selectedKind==="research-topic"||describedResearchIntent($("voice-draft").value)?"research-topic":selectedKind==="described"||describedBuildIntent($("voice-draft").value)?"described":$("voice-draft").value.trim()?"chat":null,true);$("review-draft").hidden=!$("voice-draft").value;$("voice-status").textContent="Review your draft."};
$("voice-draft").onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();if(directSubmit(selectedKind)&&!$("run").disabled)$("run").click();else reviewDraft(true)}};
$("review-draft").onclick=()=>reviewDraft(true);
$("workspace-voice").onclick=()=>{setView("chat");$("realtime-toggle").click()};
$("voice").onclick=()=>{
 if(hfActive())return;const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
 if(activeSpeech){activeSpeech.stop();return}
 if(recordingState==="requesting"||recordingState==="recording"||recordedClip||transcribing){$("voice-status").textContent="Finish or discard your recording first.";return}
 if(!Speech||!window.PocketVoiceTurn||!window.PhantomVoiceDraft){$("voice-status").textContent=voiceEnabled?"Browser dictation unavailable. Use Voice recording.":"Voice unavailable. Type a task.";return}
 if(!window.confirm("Use browser speech recognition? Audio may be processed by the browser provider. Review before sending."))return;
 stopAudio();draftFinalized=false;const prior=selectedKind===null||selectedKind==="chat"?$("voice-draft").value.trim():"";showKind(null,true);$("voice-draft").value=prior;
 const combined=(text)=>[prior,text].filter(Boolean).join(" ");
 const rec=new Speech(),draft=window.PhantomVoiceDraft.createVoiceDraft(window.PocketVoiceTurn),started=Date.now();
 rec.lang=locale;rec.interimResults=true;rec.continuous=true;
 let timer=null,stopping=false,closed=false,cancelled=false;
 const clear=()=>{if(timer!==null)clearInterval(timer);timer=null};
 const release=()=>{clear();if(activeSpeech===control){activeSpeech=null;$("voice").classList.remove("recording");$("voice").textContent=voiceEnabled?t("dictate"):"◉ "+t("voice");$("voice-draft").readOnly=false;updateSend()}};
 function finish(){
  if(closed)return;closed=true;release();
  if(cancelled){draft.cancel();return}
  const result=draft.finish();
  if(result?.text){draftFinalized=!result.incomplete&&!result.hasInterim;$("voice-draft").value=combined(result.text);$("voice-draft").focus();$("review-draft").hidden=false;reviewDraft();
   if(result.incomplete||result.hasInterim){showKind(null,true);$("voice-status").textContent="Continue or edit your draft."}
  }else $("voice-status").textContent="No words captured. Try voice or type.";
 }
 const control={stop(){if(stopping||closed)return;stopping=true;clear();$("voice-status").textContent="Finishing draft…";try{rec.stop()}catch(_){finish()}},abort(){cancelled=true;draft.cancel();clear();try{rec.abort()}catch(_){}finish()}};
 activeSpeech=control;$("voice-draft").readOnly=true;updateSend();
 rec.onspeechstart=()=>{if(!closed)draft.speech(true)};
 rec.onspeechend=()=>{if(!closed)draft.speech(false)};
 rec.onresult=e=>{if(closed||cancelled)return;draft.results(e.results);$("voice-draft").value=combined(draft.transcript());$("clear").hidden=false};
 rec.onend=finish;rec.onerror=()=>{if(cancelled)return;finish();$("voice-status").textContent="Voice ended. Review your draft."};
 try{rec.start();$("voice").textContent=locale===I18N.DEFAULT?"■ Finish voice":"■ "+t("stop");$("voice").classList.add("recording");$("voice-status").textContent="Listening through pauses…";timer=setInterval(()=>{if(closed)return;const d=draft.decision();if(d.end||Date.now()-started>=60000)control.stop()},150)}catch(_){control.abort();$("voice-status").textContent="Could not start microphone."}
};
/* Recorded fallback: microphone starts on click; a prepared clip never
   uploads until separate review + explicit transcription confirmation. */
function updateRecordingUi(){
 $("record").hidden=!voiceEnabled;
 const active=recordingState==="requesting"||recordingState==="recording";
 $("record").textContent=active?"■ "+t("stop"):(locale===I18N.DEFAULT?"Record a clip":"Clip");if(!activeSpeech)$("voice").textContent=locale===I18N.DEFAULT?"Dictate text":t("dictate");
 $("record").setAttribute("aria-label",active?"Stop recording":"Start voice recording");
 $("record").disabled=hfActive()||transcribing||!recordedModule||(!active&&(!voiceAvailable||!voiceRemaining||!!recordedClip||recordingState==="ready"));$("record").title=active?"Stop recording":voiceRemaining+" recordings left";$("voice-draft").readOnly=active||!!recordedClip||transcribing||!!activeSpeech||(hfActive()&&handsfree.phase()!=="review");
 $("record-review").hidden=!recordedClip&&!transcribing;
 $("record-consent").disabled=transcribing;
 $("record-cancel").disabled=false;$("record-cancel").textContent=transcribing?"Cancel waiting":t("discard");$("record-cancel").setAttribute("aria-label",transcribing?"Cancel local transcription wait":"Discard recording");
 $("transcribe").disabled=transcribing||!recordedClip||!$("record-consent").checked;
 $("record-duration").textContent=transcribing?"Transcribing reviewed clip…":recordedClip?Math.max(.1,recordedClip.durationSeconds).toFixed(1)+"s recorded locally · "+voiceRemaining+" left":"";
 updateSend();
}
function clearClipPreview(){const a=$("clip-preview");a.pause();a.removeAttribute("src");a.load();a.hidden=true;if(clipPreviewUrl){URL.revokeObjectURL(clipPreviewUrl);clipPreviewUrl=null}}
function discardRecording(){clearClipPreview();conversationVoice.cancelClip();transcribing=false;recordGeneration++;recordedClip=null;$("record-consent").checked=false;recordingState="idle";if(recorder)void recorder.cancel();updateRecordingUi()}
async function captureReady(){
 const generation=recordGeneration;const result=await recorder?.stop();if(!result||transcribing||generation!==recordGeneration)return;
 const v=await recordedModule.validateRecordedWav(result.blob);
 if(generation!==recordGeneration)return;
 if(!v.ok){discardRecording();$("voice-status").textContent="Invalid local recording. Try again.";return}
 recordedClip={blob:result.blob,durationSeconds:v.durationSeconds};clearClipPreview();clipPreviewUrl=URL.createObjectURL(result.blob);$("clip-preview").src=clipPreviewUrl;$("clip-preview").hidden=false;recordingState="ready";$("record-consent").checked=false;$("voice-status").textContent="Review the clip before transcription.";updateRecordingUi();
}
$("record-consent").onchange=updateRecordingUi;
$("record-cancel").onclick=()=>{const waiting=transcribing;discardRecording();$("voice-status").textContent=waiting?"Stopped waiting. Meta may have received the clip; no automatic retry.":"Recording discarded."};
$("record").onclick=()=>{
 if(hfActive()||!recorder||transcribing)return;
 if(recordingState==="requesting"||recordingState==="recording"){void captureReady();return}
 if(recordedClip||!voiceAvailable||!voiceRemaining)return;
 if(activeSpeech)activeSpeech.abort();stopAudio();recordGeneration++;showKind(null,!!activeSourceContext());$("voice-draft").value="";draftFinalized=false;
 // start() runs synchronously from this actual click before any await.
 void recorder.start().catch(()=>{});
};
$("transcribe").onclick=async()=>{
 if(hfActive()||!recordedClip||!$("record-consent").checked||transcribing||!voiceAvailable)return;
 const op=conversationVoice.beginClip(true);if(!op)return;$("clip-preview").pause();const clip=recordedClip;transcribing=true;updateRecordingUi();
 try{
  if(!session){await call("/api/session",{});if(!conversationVoice.currentClip(op))return;session=true}
  const id=Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,"0")).join("");
  const r=await fetch("/api/voice",{method:"POST",headers:{"Content-Type":"audio/wav","X-Phantom-Voice-Consent":"yes","X-Phantom-Voice-Request":id},body:clip.blob,signal:op.signal});
  const result=await r.json();if(!conversationVoice.currentClip(op))return;if(!r.ok)throw Error(result.error||"Transcription unavailable.");
  if(result.state==="complete"&&typeof result.transcript==="string"){
   routeFinalTranscript(result.transcript);
  }else $("voice-status").textContent=result.error||"No speech transcribed.";
 }catch(e){if(conversationVoice.currentClip(op))$("voice-status").textContent=e.message||"Transcription unavailable. Not replayed."}
 finally{if(conversationVoice.endClip(op)){transcribing=false;discardRecording();await refresh()}}
};
import("/judge-recorded-voice.js").then(module=>{
 recordedModule=module;recorder=module.createRecordedVoice({onStatus:s=>{
  recordingState=s.state;
  if(s.state==="ready"&&s.reason==="limit")void captureReady();
  if(s.state==="recording")$("voice-status").textContent="Recording locally…";
  else if(s.state==="requesting")$("voice-status").textContent="Waiting for microphone…";
  else if(s.state==="error")$("voice-status").textContent=s.message||"Recording unavailable.";
  updateRecordingUi();
 }});installHandsfree(module);updateRecordingUi();
}).catch(()=>{$("record").disabled=true});
$("locale-picker").onchange=()=>{
 const id=$("locale-picker").value;if(!I18N.valid(id)||hfActive()||activeSpeech||recordingState==="recording"||recordingState==="requesting"||transcribing||sending){$("locale-picker").value=locale;return}
 locale=id;localeExplicit=true;I18N.save(localeStorage,id);refreshDeviceVoices();conversationVoice.interrupt();applyLocale();
 const kind=selectedKind;showKind(kind,true);$("review-draft").hidden=!$("voice-draft").value;
 setModel(modelEnabled,buildProvider,buildAvailable);setBrowser(browserEnabled);setChat(chatEnabled,chatAvailable,chatRemaining);updateRecordingUi();
 if(state)renderConversation();renderWorkHome();if(browserOpen)renderBrowserWorkspace();
 if(selectedArtifact&&!$("work").hidden){const {work,kind}=selectedArtifact;
 $("artifact-type").textContent=kind==="sample"?dt("example","Prepared example"):kind==="browser"?dt("capture","Browser capture"):kind==="web"?customerText("publicSource"):work.preview?dt("project","Project deliverable"):dt("research","Research deliverable");
 $("download-label").textContent=kind==="browser"?"JPEG":work.preview?dt("download","Download ZIP"):"Markdown";
 $("artifact-footer").textContent=kind==="research"&&work.report_unavailable?work.report_unavailable:kind==="browser"?dt("browserFooter","Owned offline fixture · no external writes"):kind==="web"?customerText("sourceFooter"):work.preview?dt("previewFooter","Static preview · Scripts disabled"):dt("researchFooter","Source register · Review primary sources");
 tab(artifactView)}
};
window.addEventListener("pagehide",()=>{stopRealtime("Page closed.");clearLocalImage();if(hfActive())handsfree.stop("Page closed.");historyChoice=false;historyMarker=null;if(activeSpeech)activeSpeech.abort();discardRecording();conversationVoice.reset();$("spoken-replies").checked=false});

function clearVisibleChat(){
 stopRealtime("Voice stopped; view cleared.");clearRealtimeDisplay();
 if(hfActive())handsfree.stop("Voice chat stopped; view cleared.");
 if(activeSpeech)activeSpeech.abort();discardRecording();conversationVoice.interrupt();
 for(const t of activeThreadTurns())clearedChats.add(t.request_id);
 for(const k of Object.keys(state?.runs||{}))if(threadId(state.runs[k])===activeThread)clearedWork.add(k);
 historyChoice=false;historyMarker=null;$("include-history").checked=false;
 showKind(null);renderConversation();setView("chat");statusText("Chat view cleared. Saved work and previous messages are unchanged; Restore brings them back.");
}
$("clear-chat-view").onclick=()=>clearVisibleChat();
$("restore-chat-view").onclick=()=>{clearedChats.clear();clearedWork.clear();renderConversation();statusText("Previous messages restored.")};
function refreshDeviceVoices(){
 const picker=$("device-voice-picker");if(!picker)return;
 const base=String(locale).split("-")[0].toLowerCase();let voices=[];
 try{voices=(speechSynthesis.getVoices()||[]).filter(v=>v.localService===true&&v.lang?.split("-")[0].toLowerCase()===base)}catch{}
 picker.replaceChildren(new Option("Automatic",""));
 for(const v of voices){if(typeof v.voiceURI!=="string")continue;picker.append(new Option(v.name+" · "+v.lang,v.voiceURI));}
 picker.value=voices.some(v=>v.voiceURI===deviceVoiceChoice)?deviceVoiceChoice:"";
 $("device-voice-status").textContent=voices.length?"On-device speech only.": "No matching local voice available yet. Replies still appear as text.";
 $("device-voice-preview").disabled=!voices.length;
}
$("device-voice-picker").onchange=()=>{deviceVoiceChoice=$("device-voice-picker").value;try{localStorage.setItem("phantom-device-voice",deviceVoiceChoice)}catch{}};
$("device-voice-preview").onclick=()=>{conversationVoice.interrupt();conversationVoice.speakLocal("Phantom. Your personal intelligence.")};
try{speechSynthesis.addEventListener("voiceschanged",refreshDeviceVoices)}catch{}

// The new mode uses the already-admitted same-origin voice/chat routes only.
function hfBaseReady(){return !!(handsfree&&!laneReason("voice")&&!laneReason("chat")&&voiceEnabled&&voiceAvailable&&voiceRemaining>0&&chatEnabled&&chatAvailable&&chatRemaining>0&&!activeSpeech&&!recordedClip&&!transcribing&&!sending&&recordingState!=="requesting"&&recordingState!=="recording"&&!(state?.chat_turns||[]).some(t=>t.state==="pending"||t.state==="running"))}
function voiceDraftReady(){return !$("voice-draft").value.trim()&&!selectedKind||selectedKind==="chat"&&!!activeSourceContext()}
function syncHandsfreeUi(){const active=hfActive(),toggle=$("handsfree-toggle");const unavailable=!!(laneReason("voice")||laneReason("chat"))||!voiceEnabled||!chatEnabled||!voiceRemaining||!chatRemaining;$("voice-unavailable").hidden=true;$("voice-unavailable").textContent=unavailable?("Voice chat unavailable: "+(laneReason("voice")||laneReason("chat")||(!voiceEnabled?"recorded transcription is not configured.":!chatEnabled?"conversation model is not configured.":"guest allowance reached."))):"";toggle.disabled=!active&&(!hfBaseReady()||!voiceDraftReady());toggle.setAttribute("aria-pressed",String(active));toggle.textContent=locale===I18N.DEFAULT?(active?"■ Voice on":"◉ Voice"):(active?"■ "+t("voice"):"◉ "+t("voice")+" · "+t("chat"));$("voice-allowance").textContent=voiceEnabled?(voiceRemaining+" voice clips · "+chatRemaining+" chat turns left"):"Voice unavailable";toggle.title=active?"Stop conversation":hfBaseReady()?"Start hands-free conversation":"Voice or chat allowance unavailable";$("voice").disabled=active;$("spoken-replies").disabled=active;$("review-draft").disabled=active;$("locale-picker").disabled=active;$("record").disabled=active||transcribing||!recordedModule||(!["requesting","recording"].includes(recordingState)&&(!voiceAvailable||!voiceRemaining||!!recordedClip||recordingState==="ready"));if(active)$("voice-draft").readOnly=handsfree.phase()!=="review";paintPrimaryVoice();}
function resetHfConsent(){$("handsfree-audio-consent").checked=false;$("handsfree-chat-consent").checked=false;$("handsfree-history-consent").checked=false;$("handsfree-history-consent").disabled=clearedChats.size>0;$("handsfree-start").disabled=true}
function hfHold(text){
 if(new TextEncoder().encode(text).length>240)return "Long transcript saved as a draft. Review and send manually.";
 if(window.PocketVoiceTurn?.isLinguisticallyIncomplete(text))return "Incomplete thought. Continue or edit the transcript before sending.";
 const v=text.trim().toLowerCase().replace(/[.!?]+$/,"");
 // Here interpretation only classifies a completed ASR utterance for a hold; it never applies a command.
 const local=window.PhantomVoiceWorkspace?.interpret(text,{...voiceContext(),finalized:true,reviewed:true});
 if(sourceContext||local||webIntent(text)||unsupportedWebIntent(text)||TASK_WORDS.has(v)||describedResearchIntent(text)||describedBuildIntent(text)||/\b(?:publish|deploy|buy|sell|pay|payment|send|transfer|swap|wallet|sign|approve|delete|remove|book|order|email|post|research|build|browse|launch|run|install|execute|purchase|cancel|trade)\b/i.test(text))return "Request saved as a draft. Review before any work, service or external action.";
 return null;
}
const hfId=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,"0")).join("");
async function hfJson(path,opts){const r=await fetch(path,opts);const data=await r.json();if(!r.ok)throw Error(data.error||"Request unavailable");return data}
async function hfReadState({signal,current},allowNew=false){
 if(!session){if(!allowNew||hfScope)throw Error("Session unavailable");const created=await hfJson("/api/session",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}",signal});if(!current())throw Error("Cancelled");if(created?.identity?.kind!=="guest"||created.identity.account_authenticated!==false||created.identity.owner_authority!==false)throw Error("Guest scope not verified");session=true}
 const fresh=await hfJson("/api/state",{signal});if(!current())throw Error("Cancelled");
 if(fresh?.identity?.kind!=="guest"||fresh.identity.account_authenticated!==false||fresh.identity.owner_authority!==false||typeof fresh.history_scope!=="string"||!/^[a-f0-9]{64}$/.test(fresh.history_scope)||hfScope&&hfScope!==fresh.history_scope)throw Error("Guest scope changed");hfScope=fresh.history_scope;return fresh;
}
function installHandsfree(pcm){
 handsfree=window.PhantomHandsfree.createHandsfree({pcm,newId:hfId,refresh,
 canListen:()=>voiceEnabled&&voiceAvailable&&voiceRemaining>0,canChat:()=>chatEnabled&&chatAvailable&&chatRemaining>0,
 holdDraft:hfHold,draftMatches:text=>$("voice-draft").value===text,
 showDraft:text=>{draftFinalized=true;const held=!!hfHold(text);routeFinalTranscript(text,held);if(held&&hfScope&&hfThread===activeThread)voiceHandoff={scope:hfScope,thread:activeThread,text};if(held&&hfHistory&&hfScope===state?.history_scope&&hfThread===activeThread&&!clearedChats.size&&selectedKind==="chat"){historyChoice=true;historyMarker=activeHistoryScope();$("include-history").checked=true}},
 clearDraft:text=>{if($("voice-draft").value===text)showKind(null)},
 transcribe:async(blob,op)=>{const fresh=await hfReadState(op,true);if(!op.current()||!fresh.recorded_voice_available||fresh.recorded_voice_remaining<1)throw Error("Recording allowance unavailable");return hfJson("/api/voice",{method:"POST",headers:{"Content-Type":"audio/wav","X-Phantom-Voice-Consent":"yes","X-Phantom-Voice-Request":hfId()},body:blob,signal:op.signal})},
 sendChat:async({requestId,text,history,signal,current})=>{const fresh=await hfReadState({signal,current});if(!current()||!fresh.chat_available||fresh.chat_remaining<1||hfHold(text)||$("voice-draft").value!==text)throw Error("Transcript review required");return hfJson("/api/chat",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({request_id:requestId,text,include_history:history,consent:true,...(localeExplicit?{locale}:{}),...(history?{history_scope:activeHistoryScope(fresh)}:{}),...(activeThread!=="main"?{thread_id:activeThread}:{})}),signal})},
 speak:text=>conversationVoice.speakLocal(text),stopSpeech:()=>conversationVoice.interrupt(),
 onLevel:level=>{$("handsfree-level").style.setProperty("--mic-level",String(level))},
 onState:({phase,detail,remaining,active})=>{$("handsfree-bar").hidden=!active&&!detail;$("handsfree-bar").dataset.phase=phase;$("handsfree-finish").hidden=phase!=="listening";$("handsfree-status").textContent=detail+(active&&remaining>=0?` · ${remaining} clips left`:"");$("handsfree-stop").hidden=!active;$("handsfree-edit").hidden=phase!=="review";$("handsfree-send-now").hidden=phase!=="review";$("handsfree-interrupt").hidden=phase!=="speaking";$("handsfree-retry-audio").hidden=phase!=="audio-retry";$("handsfree-skip-audio").hidden=phase!=="audio-retry";if(!active){hfScope=null;hfHistory=false;hfThread=null;resetHfConsent();if(!clearingSession&&!document.hidden)void refresh()}updateRecordingUi();}
 });
 syncHandsfreeUi();
}
$("handsfree-toggle").onclick=()=>{if(hfActive()){handsfree.stop("Conversation stopped. Already submitted provider work may finish as text.");return}setComposerTools(false);if(!hfBaseReady()||!voiceDraftReady())return;resetHfConsent();refreshDeviceVoices();$("handsfree-dialog").showModal()};
$("handsfree-dialog").addEventListener("close",resetHfConsent);
for(const id of ["handsfree-audio-consent","handsfree-chat-consent"])$(id).onchange=()=>{$("handsfree-start").disabled=!($("handsfree-audio-consent").checked&&$("handsfree-chat-consent").checked)};
$("handsfree-start").onclick=()=>{if(!hfBaseReady())return;const audioConsent=$("handsfree-audio-consent").checked,chatConsent=$("handsfree-chat-consent").checked,historyConsent=$("handsfree-history-consent").checked;if(!audioConsent||!chatConsent)return;voiceHandoff=null;hfScope=session?state?.history_scope||null:null;hfHistory=historyConsent;hfThread=activeThread;conversationVoice.interrupt();try{speechSynthesis.resume?.()}catch{}$("handsfree-bar").hidden=true;$("handsfree-status").textContent="";$("handsfree-dialog").close();void handsfree.start({audioConsent,chatConsent,historyConsent,clipBudget:Math.min(voiceRemaining,chatRemaining)}).then(ok=>{if(!ok&&!hfActive()&&$("handsfree-bar").hidden){$("handsfree-bar").hidden=false;$("handsfree-status").textContent="This browser could not open the microphone. Open Phantom directly in Safari or your browser, or type instead."}})};
$("handsfree-send-now").onclick=()=>handsfree?.sendNow();
$("handsfree-finish").onclick=()=>{if(!handsfree?.finishNow())$("handsfree-status").textContent="Speak a little first, or stop to leave voice chat."};
$("handsfree-stop").onclick=()=>{handsfree?.stop("Conversation stopped. Already submitted provider work cannot be recalled.")};
$("handsfree-edit").onclick=()=>{handsfree?.stop("Review or edit the transcript, then explicitly send.");$("voice-draft").focus()};
$("handsfree-interrupt").onclick=()=>handsfree?.interrupt();$("handsfree-retry-audio").onclick=()=>handsfree?.retrySpeech();$("handsfree-skip-audio").onclick=()=>handsfree?.skipSpeech();
document.addEventListener("visibilitychange",()=>{if(document.hidden){stopRealtime("Voice stopped while page was hidden.");voiceHandoff=null;if(hfActive())handsfree.stop("Conversation stopped while the page was hidden.");conversationVoice.interrupt()}});


function realtimeActive(){return !!realtimeVoice?.active()}
function liveVoiceReady(){return !!(realtimeVoice&&realtimeEnabled&&realtimeAvailable)}
// Voice means full-duplex realtime only. Device dictation and text playback
// remain separate; never silently start the older clip/transcription pipeline.
function paintPrimaryVoice(){const b=$("realtime-toggle"),live=realtimeActive(),ready=liveVoiceReady(),notice=$("voice-unavailable");b.disabled=!live&&!ready;b.textContent=live?"◉ Stop":"◉ Voice";b.setAttribute("aria-label",live?"Stop live voice":ready?"Start live voice conversation":"Live voice unavailable");b.setAttribute("aria-pressed",String(live));b.title=live?"Stop live microphone":ready?"Start live voice":"Live voice unavailable";notice.hidden=live||ready;notice.textContent=realtimeEnabled?"Live voice unavailable right now.":"Live voice not connected.";$("voice-allowance").hidden=true;$("realtime-interrupt").hidden=!live}

function clearRealtimeDisplay(){realtimeProposal=null;realtimeThread=null;$("realtime-status").textContent="";$("realtime-user").textContent="";$("realtime-answer").textContent="";$("realtime-review").hidden=true;$("realtime-bar").hidden=true;paintParallelWork()}
function paintParallelWork(){const w=state?.realtime_work?.status,visible=!!w&&w.thread_id===activeThread;const label=$("realtime-work-status"),stop=$("stop-realtime-work");label.hidden=!visible;stop.hidden=!visible||!['pending','running'].includes(w?.state)||w?.cancel_requested;label.textContent=visible?(w.kind==='build'?'Project':'Research')+' · '+(w.cancel_requested&&['pending','running'].includes(w.state)?'stop requested':w.state):'';if(visible)$("realtime-bar").hidden=false;}
function syncRealtime(){paintPrimaryVoice();paintParallelWork();updateSend()}
function setRealtime(data){realtimeEnabled=!!data.realtime_enabled;realtimeAvailable=!!data.realtime_available;syncRealtime()}
function stopRealtime(message){realtimeVoice?.stop(message);syncRealtime()}
function realtimeEvent(e){$("realtime-bar").hidden=false;if(e.type==="ready"){$("realtime-status").textContent="Listening live";refresh()}if(e.type==="work"&&realtimeThread===activeThread)refresh();if(e.type==="user_partial"||e.type==="user_final"){$("realtime-user").textContent=e.text;if(e.type==="user_final")$("realtime-status").textContent="Thinking"}if(e.type==="response"){$("realtime-status").textContent="Speaking";$("realtime-answer").textContent=""}if(e.type==="assistant_partial"||e.type==="assistant_final")$("realtime-answer").textContent=e.text;if(e.type==="interrupt"){$("realtime-status").textContent="Listening live";$("realtime-answer").textContent=""}if(e.type==="saved"&&realtimeThread===activeThread){$("realtime-status").textContent="Conversation saved";refresh()}if(e.type==="proposal"){realtimeProposal=e.text;$("realtime-review").hidden=false}if(e.type==="closed"){$("realtime-status").textContent=e.message;refresh()}syncRealtime()}
import('/judge-realtime.js').then(m=>{realtimeVoice=m.createRealtimeVoice(realtimeEvent);syncRealtime()}).catch(()=>syncRealtime());
$("realtime-toggle").onclick=()=>{if(realtimeActive()){stopRealtime("Voice stopped.");return}if(!liveVoiceReady())return;if($("voice-draft").value.trim()){statusText("Send or clear your draft before starting voice.");return}if(!window.confirm("Start live voice? Your microphone audio is streamed to the voice model while this mode is on. Finished conversation text is saved in this chat. Stop at any time."))return;setComposerTools(false);conversationVoice.interrupt();if(activeSpeech)activeSpeech.abort();realtimeProposal=null;$("realtime-review").hidden=true;$("realtime-bar").hidden=false;$("realtime-user").textContent="";$("realtime-answer").textContent="";$("realtime-status").textContent="Connecting microphone…";realtimeVoice.start({scope:async()=>{if(!session){await call("/api/session",{});session=true;await refresh()}realtimeThread=activeThread;const h=!!(historyChoice&&historyMarker===activeHistoryScope());const scope={thread:activeThread,history:h,historyScope:h?historyMarker:null};if(location.protocol==="https:"){const ticket=await call("/api/realtime-ticket",{consent:true,thread_id:scope.thread,history:scope.history,history_scope:scope.historyScope});scope.ticket=ticket.ticket}return scope}});syncRealtime()};
$("realtime-interrupt").onclick=()=>realtimeVoice?.interrupt();
$("stop-realtime-work").onclick=async()=>{const w=state?.realtime_work?.status;if(!w||w.thread_id!==activeThread||!['pending','running'].includes(w.state))return;try{await call('/api/voice-work/stop',{kind:w.kind,thread_id:activeThread,consent:true});await refresh();statusText("Work stop requested. Voice stays on; a dispatched request may still incur its reserved cost.")}catch(e){statusText(e.message)}};
$("realtime-review").onclick=()=>{if(!realtimeProposal||realtimeThread!==activeThread)return;const request=realtimeProposal;realtimeProposal=null;$("realtime-review").hidden=true;routeFinalTranscript(request,false);$("voice-status").textContent="Review the request and send. Voice stays on.";$("voice-draft").focus()};
(async()=>{showKind(null);showWorkHome();try{sample=await call("/api/sample");setModel(sample.model_enabled,sample.build_provider,sample.build_available);setBrowser(sample.browser_enabled);setChat(sample.chat_enabled,sample.chat_available,sample.chat_remaining,sample);setRecorded(sample.recorded_voice_enabled,sample.recorded_voice_available,sample.recorded_voice_remaining);setRealtime(sample);setWebSources(sample.web_sources);applyLanes(sample.lanes)}catch(e){statusText(e.message)}await refresh()})();
