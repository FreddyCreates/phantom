/* Page-local voice lifecycle. No network, automatic recording or persistent consent. */
"use strict";
(function(root){
 function createVoiceSession({synth=()=>root.speechSynthesis,makeUtterance=text=>new root.SpeechSynthesisUtterance(text),onStatus=()=>{},isBusy=()=>false,language=()=>root.navigator?.language||"en-US",voicePreference=()=>""}={}){
  let enabled=false,clip=null,epoch=0,playEpoch=0,playing=false,activeUtterance=null,startTimer=null,eligible=new Set(),handled=new Set(),work=null;
  const status=(text,active=playing)=>onStatus({text,playing:active});
  function stopPlayback(report=false){playEpoch++;const had=playing;playing=false;clearTimeout(startTimer);startTimer=null;activeUtterance=null;try{synth()?.cancel()}catch{}if(report&&had)status("Playback stopped.",false);return had}
  function setSpokenReplies(value){enabled=value===true;if(!enabled){eligible.clear();work=null;stopPlayback(true)}return enabled}
  function beginClip(consent){if(consent!==true||clip)return null;stopPlayback(true);const controller=new AbortController();clip={id:++epoch,controller,signal:controller.signal};return clip}
  function currentClip(op){return op!==null&&clip===op&&!op.signal.aborted}
  function endClip(op){if(!currentClip(op))return false;clip=null;return true}
  function cancelClip(){const op=clip;clip=null;epoch++;if(op){op.controller.abort();return true}return false}
  function markSent(requestId,voiceApproved=false){if((enabled||voiceApproved===true)&&typeof requestId==="string"&&/^[a-f0-9]{32}$/.test(requestId))!handled.has(requestId)&&eligible.add(requestId)}
  function speakLocal(text){
   if(isBusy()||typeof text!=="string"||!text.trim())return false;
   stopPlayback();const engine=synth();let voices;
   try{voices=engine?.getVoices()?.filter(v=>v.localService===true)||[]}catch{voices=[]}
   if(!voices.length){status("No on-device voice available. Read the reply or use Listen later.",false);return false}
   const wanted=language(),base=String(wanted).split("-")[0].toLowerCase();const matching=voices.filter(v=>v.lang?.split("-")[0].toLowerCase()===base);const preferred=voicePreference();const voice=matching.find(v=>v.voiceURI===preferred)||matching.find(v=>v.lang?.toLowerCase()===String(wanted).toLowerCase())||matching[0];if(!voice){status("No matching on-device voice for the selected language.",false);return false}
   // Bound local playback; full answer remains visible in chat.
   const textForSpeech=text.slice(0,4000),id=++playEpoch;
   let utterance;try{utterance=makeUtterance(textForSpeech);utterance.voice=voice;utterance.lang=voice.lang;utterance.rate=.96}catch{status("On-device playback unavailable.",false);return false}
   let started=false;activeUtterance=utterance;playing=true;status("Starting on-device playback…");
   utterance.onstart=()=>{if(id!==playEpoch)return;started=true;clearTimeout(startTimer);startTimer=null;status("Speaking on this device…")};
   utterance.onend=()=>{if(id!==playEpoch)return;clearTimeout(startTimer);startTimer=null;activeUtterance=null;playing=false;status(text.length>4000?"Playback ended. Full reply is in chat.":"Reply read aloud.",false)};
   utterance.onerror=()=>{if(id!==playEpoch)return;clearTimeout(startTimer);startTimer=null;activeUtterance=null;playing=false;status("Playback unavailable. Read the reply or tap Listen.",false)};
   try{engine.resume?.();engine.speak(utterance);if(!started&&playing&&id===playEpoch)startTimer=setTimeout(()=>{if(id!==playEpoch||!playing)return;stopPlayback();status("Device did not start playback. Tap Listen to speak this reply.",false)},5000);return true}catch{if(id===playEpoch){playing=false;status("Playback unavailable. Read the reply.",false)}return false}
  }
  function acceptTurns(turns){
   if(!eligible.size||!Array.isArray(turns))return false;
   let text=null;
   for(const t of turns){
    if(!eligible.has(t?.request_id)||!["complete","unavailable","uncertain","interrupted"].includes(t?.state))continue;
    eligible.delete(t.request_id);handled.add(t.request_id);if(t.state==="complete"&&typeof t.answer==="string"&&t.answer.trim())text=t.answer;
   }
   // Never interrupt recording/dictation or queue stale speech later.
   return text!==null&&!isBusy()?speakLocal(text):false
  }
  // Only a newly acknowledged user-reviewed work request may announce its
  // terminal result; never narrate old restored work, another chat or a retry.
  function markWork({kind,scope,thread,voiceApproved=false}={}){
   if(!(enabled||voiceApproved===true)||!["build","research","web","browser"].includes(kind)||!/^[a-f0-9]{64}$/.test(scope||"")||typeof thread!=="string"||!thread)return false;
   work={kind,scope,thread};return true
  }
  function acceptWork(snapshot,{scope,thread,hidden=false}={}){
   if(!work)return false;
   if(work.scope!==scope||work.thread!==thread||hidden){work=null;return false}
   const run=snapshot?.[work.kind];if(!run||!["complete","unavailable","interrupted","uncertain"].includes(run.state))return false;
   if((run.thread_id||"main")!==work.thread){work=null;return false}
   const kind=work.kind;work=null;if(isBusy()||playing)return false;
   if(run.state!=="complete")return speakLocal("The requested work did not complete. You can inspect its status in Work.");
   const text=kind==="build"?"Your project is ready. Open Work to inspect the saved files."
    :kind==="research"?(run.result?.report?"Your research brief and source register are ready.":"The available research source register is ready. Check the evidence and any missing report in Work.")
    :kind==="web"?"The supported public source is saved. You can inspect it in Work.":"The completed local browser capture is saved in Work.";
   return speakLocal(text)
  }
  function interrupt(){eligible.clear();work=null;stopPlayback(true)}
  function reset(){cancelClip();eligible.clear();handled.clear();work=null;enabled=false;stopPlayback();}
  return Object.freeze({setSpokenReplies,beginClip,currentClip,endClip,cancelClip,markSent,acceptTurns,markWork,acceptWork,speakLocal,stopPlayback,interrupt,reset,spokenReplies:()=>enabled})
 }
 const api={createVoiceSession};
 if(typeof module!=="undefined"&&module.exports)module.exports=api;else root.PhantomConversationVoice=api;
})(typeof window!=="undefined"?window:globalThis);
