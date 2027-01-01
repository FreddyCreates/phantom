import assert from 'node:assert/strict';
import test from 'node:test';
import {createRecordedVoice,createPcm16Capture,encodePcm16Wav,validateRecordedWav,MAX_WAV_BYTES,WAV_RATE} from './judge-recorded-voice.js';
test('PCM capture/wav exact mono resampling, signed/clipped samples and size header',async()=>{
 for(const rate of [44100,48000,16000,8000]){
  const source=Float32Array.from({length:rate},(_,i)=>i===0?-1:Math.sin(2*Math.PI*440*i/rate));
  const cap=createPcm16Capture(rate);let offset=0;
  while(offset<source.length){cap.write(source.subarray(offset,offset+777));offset+=777}
  const samples=cap.finish();assert(Math.abs(samples.length-WAV_RATE)<=1);assert.equal(samples[0],-32768);
  const blob=encodePcm16Wav(samples),v=await validateRecordedWav(blob);assert(v.ok);assert.equal(v.durationSeconds,samples.length/16000);assert.equal(v.bytes,44+samples.length*2);
  const bytes=new DataView(await blob.arrayBuffer());assert.equal(bytes.getUint32(24,true),16000);assert.equal(bytes.getUint16(22,true),1);assert.equal(bytes.getInt16(44,true),-32768);
 }
 const cap=createPcm16Capture(16000,4);assert(cap.write([2,-2,NaN,.5]));assert.deepEqual([...cap.finish()],[32767,-32768,0,16384]);
});
test('max record stays under 640000 total bytes; rejects malformed headers/truncation',async()=>{
 const max=(MAX_WAV_BYTES-44)/2,blob=encodePcm16Wav(new Int16Array(max));assert.equal(blob.size,MAX_WAV_BYTES);assert((await validateRecordedWav(blob)).durationSeconds<20);
 assert.throws(()=>encodePcm16Wav(new Int16Array(max+1)));
 for(const i of [0,4,8,12,16,20,22,24,28,32,34,36,40]){const bytes=new Uint8Array(await blob.arrayBuffer());bytes[i]^=1;assert.equal((await validateRecordedWav(new Blob([bytes]))).ok,false,i)}
 assert.equal((await validateRecordedWav(blob.slice(0,blob.size-2))).ok,false);
 assert.equal((await validateRecordedWav(new Blob([new Uint8Array(MAX_WAV_BYTES+2)]))).ok,false);
});
function mock(){const contexts=[],streams=[];const node=()=>({connect(){},disconnect(){this.disconnected=true}});
 const stream=()=>{const track={stopped:false,stop(){this.stopped=true}};const s={track,getTracks:()=>[track]};streams.push(s);return s};
 class AudioContext{constructor(){this.state='suspended';this.sampleRate=48000;this.destination={};contexts.push(this)}resume(){this.state='running';return Promise.resolve()}close(){this.state='closed';return Promise.resolve()}createMediaStreamSource(){return node()}createScriptProcessor(){return this.processor=node()}createGain(){return {...node(),gain:{value:1}}}}
 return {contexts,streams,AudioContext,stream};
}
test('no permission request before start, cap prepares local wav, stop/clear/close tracks',async()=>{
 const m=mock(),events=[];let requests=0;
 const rec=createRecordedVoice({AudioContext:m.AudioContext,mediaDevices:{getUserMedia:async o=>{requests++;assert.equal(o.video,false);return m.stream()}},onStatus:s=>events.push(s),eventTarget:null,maxSeconds:.1});
 assert.equal(requests,0);await rec.start();assert.equal(requests,1);assert.equal(rec.status(),'recording');
 m.contexts[0].processor.onaudioprocess({inputBuffer:{getChannelData:()=>new Float32Array(10000).fill(.25)}});
 assert.equal(rec.status(),'ready');assert.equal(m.streams[0].track.stopped,true);assert.equal(m.contexts[0].state,'closed');assert.equal(m.contexts[0].processor.onaudioprocess,null);
 const result=await rec.stop();assert.equal(result.durationSeconds,.1);assert((await validateRecordedWav(result.blob)).ok);assert.equal(events.at(-1).reason,'limit');
 await rec.cancel();assert.equal(await rec.stop(),null);assert.equal(rec.status(),'idle');await rec.dispose();
});
test('permission denied and late grant after cancel do not reopen old recording or expose errors',async()=>{
 const m=mock();let grant;
 const rec=createRecordedVoice({AudioContext:m.AudioContext,mediaDevices:{getUserMedia:()=>new Promise(r=>{grant=r})},eventTarget:null});
 const pending=rec.start();assert.equal(rec.status(),'requesting');await rec.cancel();grant(m.stream());await pending;
 assert.equal(rec.status(),'idle');assert.equal(m.streams[0].track.stopped,true);assert.equal(m.contexts[0].state,'closed');assert.equal(await rec.stop(),null);
 const denied=createRecordedVoice({AudioContext:m.AudioContext,mediaDevices:{getUserMedia:async()=>{throw new DOMException('private fixture detail','NotAllowedError')}},eventTarget:null});
 await assert.rejects(denied.start(),e=>e.code==='permission'&&!e.message.includes('private fixture detail'));assert.equal(denied.status(),'error');assert.equal(m.contexts[1].state,'closed');
 const missing=createRecordedVoice({AudioContext:null,mediaDevices:null,eventTarget:null});await assert.rejects(missing.start(),e=>e.code==='unavailable');
});
test('pagehide cancels captured buffers; manual stop releases objects, dispose removes listener',async()=>{
 const m=mock(),t=new EventTarget(),rec=createRecordedVoice({AudioContext:m.AudioContext,mediaDevices:{getUserMedia:async()=>m.stream()},eventTarget:t});
 await rec.start();m.contexts.at(-1).processor.onaudioprocess({inputBuffer:{getChannelData:()=>new Float32Array(4800)}});
 const r=await rec.stop();assert.equal(r.durationSeconds,.1);assert((await validateRecordedWav(r.blob)).ok);
 await rec.start();m.contexts.at(-1).processor.onaudioprocess({inputBuffer:{getChannelData:()=>new Float32Array(4800)}});t.dispatchEvent(new Event('pagehide'));
 assert.equal(rec.status(),'idle');assert.equal(await rec.stop(),null);assert.equal(m.streams.at(-1).track.stopped,true);await rec.dispose();
});
