"""Actual 390/1280 local HTTP recorded voice fallback with synthetic microphone and ASR."""
import os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_muse_voice import validate_response,clip_frames
from test_judge_muse_voice import payload
def open_voice_options(page):
 if page.locator("#composer-tools").is_hidden():page.locator("#composer-plus").click()
 if page.locator("#voice-options").get_attribute("open") is None:page.locator("#voice-options summary").click()
with tempfile.TemporaryDirectory() as tmp:
 calls=[]
 def voice(audio,*,reserved_micro_usd):
  frames=clip_frames(audio);calls.append((frames,reserved_micro_usd));return validate_response(payload(transcript="open workspace",audioDurationMs=(frames*1000+15999)//16000),frames)
 demo=Demo(Path(tmp)/"judge.sqlite",voice_model=voice)
 srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h in ((390,844),(1280,900)):
   page=browser.new_page(viewport={"width":w,"height":h},has_touch=w==390)
   requests=[];errors=[];page.on("request",lambda r:requests.append(r.url));page.on("pageerror",lambda e:errors.append(str(e)))
   page.add_init_script("""window.fixture={requests:0,tracks:[],contexts:[],denied:false};
   const node=()=>({connect(){},disconnect(){this.disconnected=true}});
   class TestAudioContext{constructor(){this.state='suspended';this.sampleRate=44100;this.destination={};window.fixture.contexts.push(this)}resume(){this.state='running';return Promise.resolve()}close(){this.state='closed';return Promise.resolve()}createMediaStreamSource(){return node()}createScriptProcessor(){return this.processor=node()}createGain(){return {...node(),gain:{value:1}}}}
   Object.defineProperty(window,'AudioContext',{value:TestAudioContext});
   Object.defineProperty(navigator,'mediaDevices',{value:{getUserMedia:async()=>{window.fixture.requests++;if(window.fixture.denied)throw new DOMException('fixture-only','NotAllowedError');const track={stopped:false,stop(){this.stopped=true}};window.fixture.tracks.push(track);return {getTracks:()=>[track]}}}});
   window.emitAudio=()=>window.fixture.contexts.at(-1).processor.onaudioprocess({inputBuffer:{getChannelData:()=>new Float32Array(4410).fill(.125)}});
   """)
   page.goto("http://127.0.0.1:"+str(srv.server_port))
   expect(page.locator("#record")).to_be_enabled(timeout=10000);expect(page.locator("#record")).to_have_text("Record a clip");expect(page.locator("#voice")).to_have_text("Dictate text")
   assert page.evaluate("window.fixture.requests")==0
   open_voice_options(page);page.get_by_role("button",name="Start voice recording",exact=True).click();expect(page.locator("#record")).to_have_text("■ Stop")
   expect(page.locator("#voice-options")).to_have_attribute("open","");page.locator("#record").click();expect(page.locator("#voice-status")).to_contain_text("Recording locally")
   page.evaluate("window.emitAudio()")
   open_voice_options(page);page.locator("#record").click()
   expect(page.locator("#record-review")).to_be_visible();expect(page.locator("#record-duration")).to_contain_text("0.1s")
   expect(page.locator("#transcribe")).to_be_disabled()
   assert not [u for u in requests if u.endswith("/api/session") or u.endswith("/api/voice")]
   assert page.evaluate("window.fixture.tracks[0].stopped&&window.fixture.contexts[0].state==='closed'")
   page.locator("#provider-status").evaluate("(e)=>e.textContent='Fixture demo'");page.screenshot(path=f"/tmp/phantom-recorded-voice-review-{w}.png")
   page.locator("#record-consent").check();page.locator("#transcribe").click()
   expect(page.locator("#voice-draft")).to_have_value("open workspace",timeout=10000)
   expect(page.locator("#app")).to_have_attribute("data-view","chat")
   expect(page.locator("#run")).to_be_disabled();expect(page.locator("#record-review")).to_be_hidden()
   assert len([u for u in requests if u.endswith("/api/voice")])==1
   assert not [u for u in requests if u.endswith("/api/run") or u.endswith("/api/chat")]
   page.locator("#review-draft").click();expect(page.locator("#review-draft")).to_have_text("Apply")
   expect(page.locator("#app")).to_have_attribute("data-view","chat")
   page.locator("#review-draft").click();expect(page.locator("#app")).to_have_attribute("data-view","work")
   page.locator("#workspace-voice").click();expect(page.locator("#app")).to_have_attribute("data-view","chat")
   expect(page.locator("#voice-options")).to_have_attribute("open","");page.locator("#record").click();expect(page.locator("#voice-status")).to_contain_text("Recording locally")
   page.evaluate("window.emitAudio()");open_voice_options(page);page.locator("#record").click();expect(page.locator("#record-review")).to_be_visible()
   page.locator("#record-cancel").click();expect(page.locator("#record-review")).to_be_hidden()
   assert len([u for u in requests if u.endswith("/api/voice")])==1
   page.evaluate("window.fixture.denied=true");open_voice_options(page);page.locator("#record").click();expect(page.locator("#voice-status")).to_contain_text("Microphone permission was denied")
   assert len([u for u in requests if u.endswith("/api/voice")])==1
   page.reload();expect(page.locator("#voice-draft")).to_have_value("");expect(page.locator("#record-review")).to_be_hidden()
   assert not errors,errors;assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
   assert all(u.startswith("http://127.0.0.1:"+str(srv.server_port)+"/") or u.startswith("blob:http://127.0.0.1:"+str(srv.server_port)+"/") for u in requests)
   page.close();print("PASS",w,"local capture/stop/review, explicit consent, synthetic ASR draft, no auto-send/action, local Apply, discard/denial/reload")
  browser.close()
 assert calls==[(1600,2000),(1600,2000)],calls
 with demo.db() as d:assert tuple(demo.chat.count(d))==(2,4000)
 srv.shutdown();srv.server_close()
