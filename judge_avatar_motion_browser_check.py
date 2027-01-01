"""Actual local avatar state animations, synthetic microphone/ASR/chat only."""
import os,tempfile,threading,time,re
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_muse_voice import validate_response as validate_voice,clip_frames
from test_judge_muse_voice import payload
from judge_muse import validate_response
from test_judge_muse import raw
INIT="""
window.fixture={contexts:[],tracks:[],spoken:[],utterance:null,cancelled:0};
const node=()=>({connect(){},disconnect(){}});
class TestAudioContext{constructor(){this.state='suspended';this.sampleRate=44100;this.destination={};window.fixture.contexts.push(this)} resume(){this.state='running';return Promise.resolve()} close(){this.state='closed';return Promise.resolve()} createMediaStreamSource(){return node()} createScriptProcessor(){return this.processor=node()} createGain(){return {...node(),gain:{value:1}}}}
Object.defineProperty(window,'AudioContext',{value:TestAudioContext});
Object.defineProperty(navigator,'mediaDevices',{value:{getUserMedia:async()=>{const track={enabled:true,readyState:'live',stop(){this.readyState='ended';this.enabled=false},addEventListener(){}};fixture.tracks.push(track);return {getTracks:()=>[track],getAudioTracks:()=>[track]}}}});
window.emitAudio=(amp,count)=>{for(let i=0;i<count;i++){const fn=fixture.contexts.at(-1).processor?.onaudioprocess;if(fn)fn({inputBuffer:{getChannelData:()=>new Float32Array(4410).fill(amp)}})}};
Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[{localService:true,lang:'en-US'},{localService:false,lang:'en-US'}],speak:u=>{if(!u.voice?.localService)throw Error('remote speech not allowed');fixture.spoken.push(u.text);fixture.utterance=u},cancel:()=>fixture.cancelled++}});
window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};
"""

with tempfile.TemporaryDirectory() as tmp:
 asr_pause=threading.Event();model_pause=threading.Event()
 def voice(audio,*,reserved_micro_usd):
  n=clip_frames(audio)
  if not asr_pause.wait(15):raise RuntimeError("fixture timeout")
  return validate_voice(payload(transcript="What is a moon?",audioDurationMs=(n*1000+15999)//16000),n)
 def chat(messages):
  if not model_pause.wait(15):raise RuntimeError("fixture timeout")
  return validate_response(raw("Partial answer",finish="length")) if messages[-1]["content"]=="Fixture model interruption" else validate_response(raw("A moon orbits a planet."))
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for width,height in ((390,844),(1280,900)):
   asr_pause.clear();model_pause.clear()
   demo=Demo(Path(tmp)/f"motion-{width}.sqlite",voice_model=voice,chat_model=chat)
   srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base="http://127.0.0.1:"+str(srv.server_port)
   capture=os.environ.get("PHANTOM_CAPTURE_MOTION")=="1";video_options={"record_video_dir":"/tmp/phantom-motion-videos","record_video_size":{"width":width,"height":height}} if capture else {};ctx=browser.new_context(viewport={"width":width,"height":height},is_mobile=width==390,has_touch=width==390,**video_options);page=ctx.new_page();page.add_init_script(INIT)
   errors=[];requests=[];page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda r:requests.append(r.url))
   page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(base+"/") else r.abort())
   page.goto(base);expect(page.locator("#handsfree-toggle")).to_be_enabled();page.evaluate("""()=>{const badge=document.createElement('span');badge.textContent='Local test · synthetic audio/model';badge.style.cssText='position:fixed;bottom:4px;left:4px;z-index:9999;font:10px system-ui;color:#def4e8;background:#171c19;border-radius:4px;padding:3px;pointer-events:none';document.body.append(badge)}""");p=page.locator("#phantom-presence")
   def phase(value):
    expect(p).to_have_attribute("data-activity",value,timeout=15000)
    assert p.get_attribute("aria-label")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.screenshot(path=f"/tmp/phantom-motion-{width}-{value}.png")
   phase("idle")
   page.locator("#handsfree-toggle").click();page.locator("#handsfree-audio-consent").check();page.locator("#handsfree-chat-consent").check();page.locator("#handsfree-start").click();phase("listening")
   assert page.locator(".presence-orbit").evaluate("(e)=>getComputedStyle(e).animationName")=="presence-pulse"
   page.emulate_media(reduced_motion="reduce");assert page.locator(".presence-orbit").evaluate("(e)=>getComputedStyle(e).animationName")=="none";page.emulate_media(reduced_motion="no-preference")
   page.evaluate("emitAudio(.125,7);emitAudio(0,18)");phase("transcribing");asr_pause.set();phase("review");phase("thinking");model_pause.set();phase("speaking")
   assert page.evaluate("fixture.utterance.text")=="A moon orbits a planet."
   page.evaluate("fixture.utterance.onend()");phase("listening")
   page.locator("#handsfree-stop").click();expect(page.locator("#handsfree-bar")).to_have_attribute("data-phase","idle")
   expect(p).to_have_attribute("data-activity","idle",timeout=10000)
   page.reload();phase("idle")
   page.locator("#voice-draft").fill("Please describe a moon.");page.locator("#consent").check();page.locator("#run").click();phase("complete");expect(p).to_have_attribute("data-activity","idle",timeout=6000)
   page.locator("#voice-draft").fill("Fixture model interruption");page.locator("#consent").check();page.locator("#run").click();phase("error");expect(p).to_have_attribute("data-activity","idle",timeout=6000)
   assert not errors,errors
   assert all(u.startswith(base+"/") for u in requests),requests
   video=page.video;page.close();ctx.close();video.save_as(f"/tmp/phantom-motion-{width}-fixture.webm") if capture else None;srv.shutdown();srv.server_close()
   print("PASS",width,"actual idle/listening/transcription/review/model/speech/stop/reload; synthetic voice/model, reduced-motion, no egress",flush=True)
  browser.close()
