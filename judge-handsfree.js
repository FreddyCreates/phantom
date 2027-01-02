/* Explicit, bounded, half-duplex conversation. No provider or task URLs here.
 * Capture uses the existing canonical PCM/WAV engine. No background recording,
 * automatic task routes, history persistence, retry, or remote speech fallback. */
"use strict";
(function(root){
 const LIMITS=Object.freeze({sessionMs:90000,idleMs:20000,utteranceMs:19000,silenceMs:1450,minSpeechMs:250,reviewMs:3000,maxClips:2,rms:.018});
 const bytes=text=>new TextEncoder().encode(text).length;
 function createHandsfree({pcm,mediaDevices=root.navigator?.mediaDevices,AudioContext=root.AudioContext||root.webkitAudioContext,
   transcribe,sendChat,newId,refresh,canListen,canChat,holdDraft,showDraft,clearDraft,draftMatches,speak,stopSpeech,
   onState=()=>{},onLevel=()=>{},clock=()=>performance.now(),setTimer=setTimeout,clearTimer=clearTimeout,activation=()=>root.navigator?.userActivation?.isActive!==false}={}){
  let epoch=0,op=null,phase="idle",record=null,remaining=0,pending=null,wholeTimer=null,phaseTimer=null,started=0,frameTimer=null,spoken=false,history=false,replyText=null,reviewText=null;
  const active=()=>op!==null;
  function emit(next,detail=""){phase=next;onState({phase,detail,remaining,active:active()});}
  function clearPhase(){if(phaseTimer!==null)clearTimer(phaseTimer);phaseTimer=null}
  function clearFrame(){if(frameTimer!==null)clearTimer(frameTimer);frameTimer=null;onLevel(0)}
  function clearWhole(){if(wholeTimer!==null)clearTimer(wholeTimer);wholeTimer=null}
  const valid=(id)=>active()&&id===epoch&&!op.signal.aborted&&clock()-started<LIMITS.sessionMs;
  function mute(r=record){if(!r)return;try{for(const track of r.stream?.getAudioTracks?.()||[])track.enabled=false}catch{}}
  function teardown(r){if(!r)return;mute(r);r.capture?.clear();r.capture=null;for(const x of r.preRoll||[])x.fill(0);r.preRoll=[];pcm.disconnectMicGraph(r);
   try{for(const track of r.stream?.getTracks?.()||[])track.stop()}catch{}
   try{if(r.context?.state!=="closed")void Promise.resolve(r.context?.close()).catch(()=>{})}catch{}
  }
  function stop(reason="Conversation stopped."){
   const previous=phase,old=record;record=null;epoch++;const was=op;op=null;if(was)was.abort();clearPhase();clearWhole();clearFrame();pending=null;remaining=0;history=false;spoken=false;replyText=null;reviewText=null;teardown(old);
   emit("idle",reason);if(previous==="speaking"||previous==="interrupting")stopSpeech?.();return !!was;
  }
  function schedule(fn,ms){clearPhase();phaseTimer=setTimer(fn,ms)}
  async function boundedResume(context,promise){let token;try{return await Promise.race([Promise.resolve(promise).then(()=>context.state==="running",()=>false),new Promise(resolve=>{token=setTimer(()=>resolve(false),5000)})])}finally{if(token!==undefined)clearTimer(token)}}
  async function beginListen(id){
   if(!valid(id))return;if(remaining<=0||!canListen()||!canChat()){stop("Conversation allowance reached or unavailable. Continue typing.");return}
   const r=record;if(!r)return;
   if(r.context.state!=="running"){
    emit("resuming","Resuming microphone after playback…");
    let resumed=false;try{resumed=await boundedResume(r.context,r.context.resume())}catch{}
    if(!valid(id))return;
    if(!resumed){stop("Microphone paused by the device. Tap Voice to start again.");return}
   }
   r.capture?.clear();r.capture=null;r.voiced=0;r.quiet=0;r.speech=false;r.received=false;r.noise=0;r.preRoll=[];r.preRollCount=0;clearFrame();
   try{const tracks=r.stream.getAudioTracks();if(tracks.length!==1||tracks[0].readyState==="ended")throw Error();tracks[0].enabled=true}catch{stop("Microphone unavailable. Start again when ready.");return}
   emit("listening","Listening for microphone audio…");
   frameTimer=setTimer(()=>{if(valid(id)&&phase==="listening"&&!r.received)stop("Microphone opened but no audio frames arrived. Try Clip, Safari, or typing.")},4500);
   schedule(()=>{if(valid(id)&&phase==="listening")stop("No clear speech before the listening limit. Start again when ready.")},LIMITS.idleMs);
  }
  function frame(id,samples){
   if(!valid(id)||phase!=="listening"||!record)return;
   const r=record,rate=r.context.sampleRate;
   if(!(samples instanceof Float32Array)||!samples.length||samples.length>rate||!Number.isFinite(rate)||rate<8000||rate>192000){stop("Unsupported microphone frame. No clip sent.");return}
   let sum=0;for(const x of samples){if(!Number.isFinite(x)){stop("Invalid microphone frame. No clip sent.");return}sum+=Math.min(1,x*x)}
   const level=Math.sqrt(sum/samples.length);if(!r.received){r.received=true;if(frameTimer!==null)clearTimer(frameTimer);frameTimer=null;emit("listening","Listening. Speak naturally; the microphone pauses during the reply.")}onLevel(Math.min(1,level*8));
   const threshold=Math.min(.04,Math.max(.007,r.noise*3.25));const loud=level>=threshold,ms=samples.length*1000/rate;
   if(!r.capture){if(!loud){
    r.noise=r.noise*.9+level*.1;
    const copy=samples.slice();r.preRoll.push(copy);r.preRollCount+=copy.length;
    while(r.preRollCount>rate*.2&&r.preRoll.length){const old=r.preRoll.shift();r.preRollCount-=old.length;old.fill(0)}
    return
   }r.capture=pcm.createPcm16Capture(rate,Math.floor(LIMITS.utteranceMs*16));for(const prior of r.preRoll){r.capture.write(prior);prior.fill(0)}r.preRoll=[];r.preRollCount=0;r.speech=true;emit("listening","Speech detected. Waiting through a short pause.");schedule(()=>{if(valid(id)&&phase==="listening")stop("Recording limit reached. Shorten the request or use text; no partial clip sent.")},LIMITS.utteranceMs)}
   if(loud){r.voiced+=ms;r.quiet=0}else r.quiet+=ms;
   if(r.capture.write(samples)){stop("Recording limit reached. Shorten the request or use text; no partial clip sent.");return}
   if(r.quiet>=LIMITS.silenceMs){if(r.voiced<LIMITS.minSpeechMs){stop("No clear speech detected. No clip sent.");return}void finish(id);}
  }
  async function finish(id){
   if(!valid(id)||phase!=="listening"||!record?.capture)return;clearPhase();clearFrame();const r=record;mute(r);const samples=r.capture.finish();r.capture=null;
   if(!samples?.length){stop("Empty recording. No clip sent.");return}
   let blob;try{blob=pcm.encodePcm16Wav(samples)}catch{stop("Invalid local recording. No clip sent.");return}finally{samples.fill(0)}
   emit("transcribing","Transcribing this consented clip. Microphone paused.");
   const fence=()=>valid(id)&&phase==="transcribing",signal=op.signal;
   try{
    const check=await pcm.validateRecordedWav(blob);if(!fence())return;if(!check.ok||remaining<=0||!canListen())throw Error("Recording unavailable.");
    remaining--;emit("transcribing","Transcribing this consented clip. Microphone paused.");
    const response=await transcribe(blob,{signal,current:fence});blob=null;if(!fence())return;
    const text=response?.state==="complete"&&typeof response.transcript==="string"?response.transcript.trim():"";
    if(!text||bytes(text)>4096||/[\x00-\x08\x0b-\x1f]/.test(text)){stop("No reliable transcript. Nothing sent to chat.");return}
    showDraft(text);if(!fence())return;
    const reason=holdDraft(text);if(reason){stop(reason);return}
    reviewText=text;emit("review","Transcript ready. Sends in 3 seconds unless you stop or edit.");
    schedule(()=>{if(valid(id)&&phase==="review")void admit(id,text)},LIMITS.reviewMs);
   }catch(e){if(fence())stop("Transcription unavailable or interrupted. No automatic retry and nothing sent to chat.")}
  }
  async function admit(id,text){
   if(!valid(id)||phase!=="review"||reviewText!==text)return;clearPhase();reviewText=null;
   if(!draftMatches(text)||!canChat()||holdDraft(text)){stop("Transcript or allowance changed. Review it before sending.");return}
   const requestId=newId();if(!/^[a-f0-9]{32}$/.test(requestId)){stop("Chat identity unavailable. Review and send manually.");return}
   pending=requestId;emit("sending","Sending consented text chat only. Microphone paused.");
   const fence=()=>valid(id)&&phase==="sending"&&pending===requestId,signal=op.signal;
   try{
    const ack=await sendChat({requestId,text,history,signal,current:fence});if(!fence())return;
    if(ack?.ok!==true||ack.request_id!==requestId){stop("Chat admission uncertain. Inspect the conversation; no retry.");return}
    clearDraft(text);if(!fence())return;emit("waiting","Thinking… Microphone paused.");void refresh();
   }catch(e){if(fence()){stop("Chat admission uncertain. Inspect your conversation; no automatic retry.");void refresh()}}
  }
  function observe(turns){
   if(active()&&!valid(epoch)){stop("Conversation reached its time limit.");return}
   if(!active()||phase!=="waiting"||!pending||!Array.isArray(turns))return;
   const t=turns.find(t=>t?.request_id===pending);if(!t||!['complete','unavailable','uncertain','interrupted'].includes(t.state))return;
   pending=null;if(t.state!=="complete"||typeof t.answer!=="string"||!t.answer.trim()){stop("This reply did not complete. Continue typing or start again.");return}
   replyText=t.answer;playReply();
  }
  function playReply(){
   if(!active()||!valid(epoch)||!replyText)return false;
   spoken=false;emit("speaking","Starting local speech playback. Microphone paused.");
   if(speak(replyText)!==true&&phase==="speaking")retryPlayback();
   return true
  }
  function retryPlayback(){emit("audio-retry","Reply ready. Tap Listen to unlock device audio, or continue reading.");}
  function playbackStatus({text,playing}){
   if(!active()||phase!=="speaking")return;if(!valid(epoch)){stop("Conversation reached its time limit.");return}
   if(playing===true){if(/^Speaking on this device/.test(text))spoken=true;return}
   if(!spoken||!/^Reply read aloud\.|^Playback ended\./.test(text)){retryPlayback();return}
   replyText=null;void beginListen(epoch);
  }
  function retrySpeech(){if(phase!=="audio-retry"||!activation())return false;return playReply()}
  function skipSpeech(){if(phase!=="audio-retry")return false;replyText=null;void beginListen(epoch);return true}
  function interrupt(){
   if(!active()||phase!=="speaking"||!valid(epoch))return false;
   emit("interrupting","Playback interrupted.");replyText=null;stopSpeech?.();void beginListen(epoch);return true;
  }
  async function start({audioConsent,chatConsent,historyConsent=false,clipBudget}={}){
   if(active()||audioConsent!==true||chatConsent!==true||!activation()||!canListen()||!canChat()||!Number.isInteger(clipBudget)||clipBudget<1||typeof mediaDevices?.getUserMedia!=="function"||typeof AudioContext!=="function")return false;
   remaining=Math.min(LIMITS.maxClips,clipBudget);history=historyConsent===true;started=clock();const id=++epoch;op=new AbortController();
   const r={context:null,stream:null,source:null,processor:null,sink:null,capture:null};record=r;emit("requesting","Waiting for microphone permission…");
   wholeTimer=setTimer(()=>{if(active()&&id===epoch)stop("Conversation reached its 90-second limit. Start again if needed.")},LIMITS.sessionMs);
   try{
    r.context=new AudioContext();const resume=Promise.resolve(r.context.resume());resume.catch(()=>{});
    const stream=await mediaDevices.getUserMedia({audio:{channelCount:{ideal:1},echoCancellation:{ideal:true},noiseSuppression:{ideal:true}},video:false});r.stream=stream;mute(r);
    if(!valid(id)){teardown(r);return false}
    let resumed=r.context.state==="running"||await boundedResume(r.context,resume);if(!resumed&&valid(id)){try{resumed=await boundedResume(r.context,r.context.resume())}catch{}}
    if(!valid(id)||!resumed||r.context.state!=="running"){if(valid(id))stop("Safari or the browser paused audio capture. Tap Voice again or use Clip.");else teardown(r);return false}
    const tracks=stream.getAudioTracks();if(tracks.length!==1)throw Error("Microphone unavailable");
    tracks[0].addEventListener?.("ended",()=>{if(valid(id))stop("Microphone ended. Start again when ready.")},{once:true});
    if(!await pcm.connectMicGraph(r,samples=>{try{frame(id,samples)}catch{if(valid(id))stop("Microphone interrupted. No partial clip sent.")}},()=>valid(id)))return false;
    await beginListen(id);return active();
   }catch(e){if(valid(id))stop(e?.name==="NotAllowedError"||e?.name==="SecurityError"?"Microphone permission denied. Use Safari settings, open in Safari, or type.":e?.name==="NotFoundError"||e?.name==="NotReadableError"?"No usable microphone. Check device access or type.":"Microphone capture unavailable. Try Clip, Safari, or type.");else teardown(r);return false}
  }
  function sendNow(){if(!active()||phase!=="review"||!reviewText)return false;void admit(epoch,reviewText);return true}
  function finishNow(){if(!active()||phase!=="listening"||!record?.capture||record.voiced<LIMITS.minSpeechMs)return false;void finish(epoch);return true}
  return Object.freeze({start,stop,active,phase:()=>phase,observe,playbackStatus,interrupt,retrySpeech,skipSpeech,sendNow,finishNow});
 }
 const api={createHandsfree,LIMITS};if(typeof module!=="undefined"&&module.exports)module.exports=api;else root.PhantomHandsfree=api;
})(typeof window!=="undefined"?window:globalThis);
