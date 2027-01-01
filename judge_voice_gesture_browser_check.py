"""Real local judge UI+HTTP+SQLite, synthetic microphone, ASR/chat/TTS fixtures only."""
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
Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[{name:'Device A',voiceURI:'device-a',localService:true,lang:'en-US'},{name:'Device B',voiceURI:'device-b',localService:true,lang:'en-US'},{name:'Network voice',voiceURI:'network',localService:false,lang:'en-US'}],speak:u=>{if(!u.voice?.localService)throw Error('remote speech not allowed');fixture.spoken.push(u.text);fixture.utterance=u;u.onstart?.()},cancel:()=>fixture.cancelled++}});
window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};
"""

with tempfile.TemporaryDirectory() as tmp:
 calls=[];chats=[]
 def voice(audio,*,reserved_micro_usd):
  n=clip_frames(audio);calls.append(n);return validate_voice(payload(transcript="What is a moon?",audioDurationMs=(n*1000+15999)//16000),n)
 def chat(messages):
  chats.append(messages);return validate_response(raw("A moon orbits a planet."))
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h in ((390,844),(1280,900)):
   demo=Demo(Path(tmp)/f"gesture-{w}.sqlite",voice_model=voice,chat_model=chat)
   srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base="http://127.0.0.1:"+str(srv.server_port)
   page=browser.new_page(viewport={"width":w,"height":h},is_mobile=w==390,has_touch=w==390);page.add_init_script(INIT.replace("Object.defineProperty(window,'AudioContext',{value:TestAudioContext});","Object.defineProperty(window,'AudioContext',{value:undefined});Object.defineProperty(window,'webkitAudioContext',{value:TestAudioContext});") if w==390 else INIT)
   errors=[];requests=[];page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda r:requests.append((r.method,r.url)))
   page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(base+"/") else r.abort())
   page.goto(base);expect(page.locator("#handsfree-toggle")).to_be_enabled();expect(page.locator("#handsfree-toggle")).to_contain_text("Voice chat")
   page.locator("#handsfree-toggle").click();assert page.locator("#device-voice-picker option").count()==3
   page.locator("#device-voice-picker").select_option("device-b");page.locator("#device-voice-preview").click();assert page.evaluate("fixture.utterance.voice.voiceURI")=="device-b";page.evaluate("fixture.utterance.onend()")
   page.locator("#handsfree-audio-consent").check();page.locator("#handsfree-chat-consent").check();page.locator("#handsfree-start").click()
   expect(page.locator("#handsfree-status")).to_contain_text("microphone audio");page.evaluate("emitAudio(.125,5)")
   expect(page.locator("#handsfree-status")).to_contain_text("Speech detected");assert float(page.locator("#handsfree-level").evaluate("(e)=>e.style.getPropertyValue('--mic-level')"))>0
   page.locator("#handsfree-finish").click();expect(page.locator("#voice-draft")).to_have_value("What is a moon?")
   expect(page.locator("#handsfree-bar")).to_have_attribute("data-phase","speaking",timeout=15000);assert page.evaluate("fixture.utterance.voice.voiceURI")=="device-b"
   assert page.evaluate("!fixture.tracks.at(-1).enabled")
   page.evaluate("fixture.utterance.onend()");expect(page.locator("#handsfree-bar")).to_have_attribute("data-phase","listening")
   page.locator("#handsfree-stop").click();expect(page.get_by_text("A moon orbits a planet.",exact=True)).to_be_visible()
   page.locator("#clear-chat-view").click();expect(page.locator("#welcome")).to_be_visible();expect(page.get_by_text("A moon orbits a planet.",exact=True)).to_have_count(0);expect(page.locator("#restore-chat-view")).to_be_visible()
   page.locator("#restore-chat-view").click();expect(page.get_by_text("A moon orbits a planet.",exact=True)).to_be_visible()
   page.locator("#voice-draft").fill("Clear conversation");page.locator("#review-draft").click();expect(page.locator("#review-draft")).to_have_text("Apply");page.locator("#review-draft").click()
   expect(page.locator("#welcome")).to_be_visible();page.locator("#restore-chat-view").click();expect(page.get_by_text("A moon orbits a planet.",exact=True)).to_be_visible()
   assert len([u for m,u in requests if m=="POST" and u==base+"/api/chat"])==1
   page.reload();page.locator("#handsfree-toggle").click();assert page.locator("#device-voice-picker").input_value()=="device-b";page.locator("#handsfree-dismiss").click()
   page.locator("#handsfree-toggle").click();page.locator("#handsfree-audio-consent").check();page.locator("#handsfree-chat-consent").check();page.locator("#handsfree-start").click()
   expect(page.locator("#handsfree-status")).to_contain_text("no audio frames",timeout=8000);assert page.evaluate("fixture.tracks.at(-1).readyState==='ended'")
   assert len([u for m,u in requests if m=="POST" and u==base+"/api/voice"])==1
   assert not errors,errors;assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
   page.screenshot(path=f"/tmp/phantom-voice-gesture-{w}.png");page.close();srv.shutdown();srv.server_close();print("PASS",w,"primary Voice chat, real selected local fixture choice, canonical explicit finish, auto chat, local playback, loop, no frame refusal, clear undo, reviewed local command, reload",flush=True)
  browser.close()
