/** Local-only recorder. Nothing in this module sends, transcribes, persists,
 * starts automatically, or requests provider credentials. Call start from an
 * explicit microphone button. Stop/cap prepares a WAV for separate review. */
export const WAV_RATE = 16000;
export const MAX_WAV_BYTES = 640000;
export const MAX_SECONDS = 20;
const HEADER = 44;
const MAX_SAMPLES = Math.min(MAX_SECONDS * WAV_RATE, Math.floor((MAX_WAV_BYTES - HEADER) / 2));
const ascii = (view, pos, value) => { for(let i=0;i<value.length;i++) view.setUint8(pos+i,value.charCodeAt(i)); };
export function encodePcm16Wav(samples) {
 if (!(samples instanceof Int16Array) || !samples.length || samples.length>MAX_SAMPLES) throw new Error("Invalid bounded PCM samples");
 const size=HEADER+samples.length*2, bytes=new ArrayBuffer(size), data=new DataView(bytes);
 ascii(data,0,"RIFF");data.setUint32(4,size-8,true);ascii(data,8,"WAVE");
 ascii(data,12,"fmt ");data.setUint32(16,16,true);data.setUint16(20,1,true);data.setUint16(22,1,true);
 data.setUint32(24,WAV_RATE,true);data.setUint32(28,WAV_RATE*2,true);data.setUint16(32,2,true);data.setUint16(34,16,true);
 ascii(data,36,"data");data.setUint32(40,samples.length*2,true);
 for(let i=0;i<samples.length;i++)data.setInt16(HEADER+i*2,samples[i],true);
 return new Blob([bytes],{type:"audio/wav"});
}
export async function validateRecordedWav(blob) {
 const fail=reason=>({ok:false,reason});
 if (!blob||typeof blob.arrayBuffer!=="function"||!Number.isSafeInteger(blob.size)||blob.size<=HEADER||blob.size>MAX_WAV_BYTES||blob.size%2!==0)return fail("size");
 let data;try{const bytes=await blob.arrayBuffer();if(bytes.byteLength!==blob.size)return fail("size");data=new DataView(bytes)}catch{return fail("read")}
 const name=(p)=>String.fromCharCode(...Array.from({length:4},(_,i)=>data.getUint8(p+i)));
 const samples=(blob.size-HEADER)/2;
 if(name(0)!=="RIFF"||data.getUint32(4,true)!==blob.size-8||name(8)!=="WAVE"||name(12)!=="fmt "||data.getUint32(16,true)!==16||data.getUint16(20,true)!==1||data.getUint16(22,true)!==1||data.getUint32(24,true)!==WAV_RATE||data.getUint32(28,true)!==WAV_RATE*2||data.getUint16(32,true)!==2||data.getUint16(34,true)!==16||name(36)!=="data"||data.getUint32(40,true)!==samples*2||samples>MAX_SAMPLES)return fail("format");
 return {ok:true,durationSeconds:samples/WAV_RATE,samples,bytes:blob.size};
}
/** Bounded streaming linear resampler: no whole raw recording retained. */
export function createPcm16Capture(inputRate, sampleLimit=MAX_SAMPLES) {
 if(!Number.isFinite(inputRate)||inputRate<8000||inputRate>192000||!Number.isInteger(sampleLimit)||sampleLimit<1||sampleLimit>MAX_SAMPLES)throw Error("Invalid PCM rate or limit");
 const output=new Int16Array(sampleLimit);let count=0,index=0,previous=0,closed=false;
 const pcm=x=>{const y=Math.max(-1,Math.min(1,Number.isFinite(x)?x:0));return Math.round(y<0?y*32768:y*32767)};
 return {write(samples){
  if(closed)return false;
  if(!samples||typeof samples.length!=="number")return false;
  for(let i=0;i<samples.length&&count<sampleLimit;i++,index++){
   const raw=Number(samples[i]),value=Number.isFinite(raw)?Math.max(-1,Math.min(1,raw)):0;
   // Compare integer products, no drift or boundary duplication.
   while(count<sampleLimit&&count*inputRate<=index*WAV_RATE){
    const position=count*inputRate/WAV_RATE,fraction=index===0?1:position-(index-1);
    output[count++]=pcm(index===0?value:previous+(value-previous)*fraction);
   }
   previous=value;
  }
  return count===sampleLimit;
 },finish(){
  if(closed)return null;const result=output.slice(0,count);output.fill(0);count=0;index=0;previous=0;closed=true;return result;
 },clear(){output.fill(0);count=0;index=0;previous=0;closed=true;},get sampleCount(){return count;}};
}
const messages={
 unavailable:"Recorded voice is not available in this browser. Use typing or the existing voice option.",
 permission:"Microphone permission was denied. Allow microphone access in Safari or your browser settings, or type instead.",
 device:"No usable microphone was found. Check your device or use typing.",
 interrupted:"Recording was interrupted. Start again when ready.",
 busy:"Stop or cancel this recording before starting another.",
 gesture:"Tap Record to grant microphone access and start a recording.",
};
export class RecordedVoiceError extends Error{
 constructor(code){super(messages[code]||messages.unavailable);this.name="RecordedVoiceError";this.code=code;}
}
function captureError(e){return new RecordedVoiceError(e?.name==="NotAllowedError"||e?.name==="SecurityError"?"permission":e?.name==="NotFoundError"||e?.name==="NotReadableError"?"device":"unavailable");}
function stopTracks(stream){try{for(const track of stream?.getTracks?.()||[])try{track.stop()}catch{}}catch{}}
// Prefer the modern Safari/Chromium audio rendering thread. Legacy
// ScriptProcessor remains a bounded fallback where AudioWorklet is unavailable.
export async function connectMicGraph(record,onFrame,isCurrent=()=>true,NodeClass=globalThis.AudioWorkletNode){
 const context=record.context;
 if(context.audioWorklet?.addModule&&typeof NodeClass==="function"){
  try{
   await context.audioWorklet.addModule("/judge-mic-worklet.js");
   if(!isCurrent())return false;
   record.processor=new NodeClass(context,"phantom-mic-capture",{numberOfInputs:1,numberOfOutputs:1,outputChannelCount:[1],channelCount:1,channelCountMode:"explicit"});
   record.processor.port.onmessage=e=>{if(isCurrent())onFrame(e.data)};
   record.captureMode="audio-worklet";
  }catch{try{record.processor?.disconnect()}catch{}record.processor=null}
 }
 if(!isCurrent())return false;
 if(!record.processor){record.processor=context.createScriptProcessor(4096,1,1);record.processor.onaudioprocess=e=>{if(isCurrent())onFrame(e.inputBuffer.getChannelData(0))};record.captureMode="script-processor"}
 record.source=context.createMediaStreamSource(record.stream);record.sink=context.createGain();record.sink.gain.value=0;
 record.source.connect(record.processor);record.processor.connect(record.sink);record.sink.connect(context.destination);return true
}
export function disconnectMicGraph(record){
 if(!record)return;
 if(record.processor){record.processor.onaudioprocess=null;if(record.processor.port){record.processor.port.onmessage=null;try{record.processor.port.close()}catch{}}}
 for(const node of [record.source,record.processor,record.sink])try{node?.disconnect()}catch{}
}
function silenceContext(context){try{if(context&&context.state!=="closed"){const closed=context.close();return Promise.resolve(closed).catch(()=>{})}}catch{}return Promise.resolve();}
/** status observer: {state:'idle'|'requesting'|'recording'|'ready'|'error',...}
 * start() must be invoked directly by a user gesture; no event is synthesized.
 * stop() returns a local {blob,durationSeconds} or null. cancel() clears it.
 * At cap, onStatus({state:'ready',durationSeconds,reason:'limit'}) signals review;
 * stop() can retrieve the prepared blob. No automatic upload.
 */
export function createRecordedVoice({
 mediaDevices=globalThis.navigator?.mediaDevices,
 AudioContext=globalThis.AudioContext||globalThis.webkitAudioContext,
 onStatus=()=>{},maxSeconds=MAX_SECONDS,
 eventTarget=globalThis.window,
}={}){
 if(!Number.isFinite(maxSeconds)||maxSeconds<=0||maxSeconds>MAX_SECONDS)throw Error("Invalid recording limit");
 const limit=Math.max(1,Math.min(MAX_SAMPLES,Math.floor(maxSeconds*WAV_RATE)));
 let state="idle",sequence=0,active=null,ready=null,timer=null,disposed=false;
 const emit=(next,detail={})=>{state=next;try{onStatus({state:next,...detail})}catch{}};
 const clearTimer=()=>{if(timer!==null){clearTimeout(timer);timer=null}};
 function teardown(record){
  if(!record)return Promise.resolve();
  disconnectMicGraph(record);
  stopTracks(record.stream);return silenceContext(record.context);
 }
 function finish(reason="stopped"){
  const record=active;active=null;sequence++;clearTimer();
  if(!record){if(ready)return ready;emit("idle");return null}
  const samples=record.capture?.finish()??null;
  void teardown(record);
  if(!samples?.length){ready=null;emit("idle");return null;}
  const blob=encodePcm16Wav(samples),durationSeconds=samples.length/WAV_RATE;samples.fill(0);
  ready={blob,durationSeconds};emit("ready",{durationSeconds,reason});return ready;
 }
 async function cancel(){
  sequence++;clearTimer();const record=active;active=null;ready=null;record?.capture?.clear();emit("idle");await teardown(record);
 }
 const onPageHide=()=>{void cancel()};
 eventTarget?.addEventListener?.("pagehide",onPageHide);
 async function start(){
  if(disposed)throw new RecordedVoiceError("unavailable");
  if(state==="requesting"||state==="recording")throw new RecordedVoiceError("busy");
  if(globalThis.navigator?.userActivation&&globalThis.navigator.userActivation.isActive===false){const e=new RecordedVoiceError("gesture");emit("error",{code:e.code,message:e.message});throw e}
  ready=null;
  // No separate async gate before opening the audio context and requesting mic;
  // both happen during the caller's actual user click on supported Safari.
  if(typeof mediaDevices?.getUserMedia!=="function"||typeof AudioContext!=="function"){const e=new RecordedVoiceError("unavailable");emit("error",{code:e.code,message:e.message});throw e}
  const id=++sequence;const record={context:null,stream:null,source:null,processor:null,sink:null,capture:null};active=record;emit("requesting");
  try{
   record.context=new AudioContext();
   const resume=Promise.resolve(record.context.resume());
   // Immediately register a rejection handler even if permission takes a while.
   const resumed=resume.then(()=>true,()=>false);
   const stream=await mediaDevices.getUserMedia({audio:{channelCount:{ideal:1},echoCancellation:{ideal:true},noiseSuppression:{ideal:true}},video:false});
   if(id!==sequence||active!==record){stopTracks(stream);return}
   record.stream=stream;
   let running=record.context.state==="running"||await Promise.race([resumed,new Promise(resolve=>setTimeout(()=>resolve(false),5000))]);
   if(!running&&id===sequence&&active===record)try{running=await Promise.race([Promise.resolve(record.context.resume()).then(()=>record.context.state==="running",()=>false),new Promise(resolve=>setTimeout(()=>resolve(false),5000))])}catch{}
   if(!running||id!==sequence||active!==record){if(id!==sequence||active!==record){stopTracks(stream);return}throw new RecordedVoiceError("unavailable")}
   record.capture=createPcm16Capture(record.context.sampleRate,limit);
   const current=()=>id===sequence&&active===record;
   for(const track of stream.getAudioTracks?.()||stream.getTracks())track.addEventListener?.("ended",()=>{if(current()){void cancel();emit("error",{code:"interrupted",message:messages.interrupted})}},{once:true});
   if(!await connectMicGraph(record,samples=>{
    if(!current()||state!=="recording")return;
    try{const reached=record.capture.write(samples);if(reached)finish("limit")}
    catch{void cancel();emit("error",{code:"interrupted",message:messages.interrupted})}
   },current))return;
   emit("recording");
   timer=setTimeout(()=>{if(id===sequence&&active===record){if(!record.capture?.sampleCount){void cancel();emit("error",{code:"interrupted",message:"Microphone opened but no audio arrived. Open directly in Safari or try typing."})}else finish("limit")}},Math.ceil(maxSeconds*1000));
  }catch(error){
   if(id!==sequence||active!==record){void teardown(record);return}
   active=null;const failed=++sequence;clearTimer();record.capture?.clear();await teardown(record);
   if(failed!==sequence)return;const e=error instanceof RecordedVoiceError?error:captureError(error);emit("error",{code:e.code,message:e.message});throw e;
  }
 }
 async function stop(){
  if(state==="requesting"){await cancel();return null}
  if(state==="recording")return finish("stopped");
  return ready;
 }
 async function dispose(){disposed=true;eventTarget?.removeEventListener?.("pagehide",onPageHide);await cancel()}
 return {start,stop,cancel,dispose,status:()=>state};
}
