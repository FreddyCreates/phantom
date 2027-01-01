"""Actual judge UI on loopback; synthetic microphone/model/TTS only."""
import os,tempfile,threading,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_muse_voice import validate_response as validate_voice,clip_frames
from test_judge_muse_voice import payload
from judge_muse import validate_response
from test_judge_muse import raw
def open_voice_options(page):
 if page.locator("#composer-tools").is_hidden():page.locator("#composer-plus").click()
 if page.locator("#voice-options").get_attribute("open") is None:page.locator("#voice-options summary").click()
with tempfile.TemporaryDirectory() as tmp:
 calls=[];chats=[];release=threading.Event()
 def voice(audio,*,reserved_micro_usd):
  n=clip_frames(audio);calls.append(n)
  if len(calls)%2==1:
   if not release.wait(10):raise RuntimeError("fixture timeout")
  return validate_voice(payload(transcript="Help me organize tomorrow.",audioDurationMs=(n*1000+15999)//16000),n)
 def chat(messages):
  chats.append(messages);return validate_response(raw("Start with a clear priority."))
 demo=Demo(Path(tmp)/"judge.sqlite",voice_model=voice,chat_model=chat)
 srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h in ((390,844),(1280,900)):
   release.clear();page=browser.new_page(viewport={"width":w,"height":h},has_touch=w==390);errors=[];requests=[]
   page.on("request",lambda r:requests.append(r.url));page.on("pageerror",lambda e:errors.append(str(e)))
   page.add_init_script("""window.fixture={contexts:[],spoken:[],cancelled:0};
   const node=()=>({connect(){},disconnect(){}});
   class TestAudioContext{constructor(){this.state='suspended';this.sampleRate=44100;this.destination={};window.fixture.contexts.push(this)}resume(){this.state='running';return Promise.resolve()}close(){this.state='closed';return Promise.resolve()}createMediaStreamSource(){return node()}createScriptProcessor(){return this.processor=node()}createGain(){return {...node(),gain:{value:1}}}}
   Object.defineProperty(window,'AudioContext',{value:TestAudioContext});
   Object.defineProperty(navigator,'mediaDevices',{value:{getUserMedia:async()=>({getTracks:()=>[{stop(){}}]})}});
   window.emitAudio=()=>window.fixture.contexts.at(-1).processor.onaudioprocess({inputBuffer:{getChannelData:()=>new Float32Array(4410).fill(.125)}});
   Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[{localService:true,lang:'en-US'}],speak:u=>window.fixture.spoken.push(u.text),cancel:()=>window.fixture.cancelled++}});
   window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};
   """)
   page.goto("http://127.0.0.1:"+str(srv.server_port));expect(page.locator("#record")).to_be_enabled()
   assert not page.locator("#spoken-replies").is_checked()
   def record():
    open_voice_options(page);page.locator("#record").click();expect(page.locator("#voice-status")).to_contain_text("Recording locally")
    page.evaluate("window.emitAudio()");open_voice_options(page);page.locator("#record").click();expect(page.locator("#clip-preview")).to_be_visible()
    assert page.locator("#clip-preview").get_attribute("src").startswith("blob:")
    expect(page.locator("#transcribe")).to_be_disabled()
    page.locator("#record-consent").check();page.locator("#transcribe").click()
   record();expect(page.locator("#record-cancel")).to_have_text("Cancel waiting")
   for _ in range(100):
    if len(calls)%2==1:break
    page.wait_for_timeout(20)
   assert len(calls)%2==1
   page.locator("#record-cancel").click();expect(page.locator("#voice-status")).to_contain_text("Stopped waiting");assert page.locator("#clip-preview").get_attribute("src") is None
   release.set();page.wait_for_timeout(500);expect(page.locator("#voice-draft")).to_have_value("")
   assert not [u for u in requests if u.endswith("/api/chat") or u.endswith("/api/run")]
   open_voice_options(page);page.locator("#spoken-replies").check();record()
   expect(page.locator("#voice-draft")).to_have_value("Help me organize tomorrow.",timeout=12000);expect(page.locator("#run")).to_be_enabled();assert not [u for u in requests if u.endswith("/api/chat")]
   page.locator("#voice-draft").fill("Help me organize tomorrow, please.");page.locator("#run").click()
   expect(page.get_by_text("Start with a clear priority.",exact=True)).to_be_visible(timeout=12000)
   assert page.evaluate("window.fixture.spoken")==["Start with a clear priority."]
   expect(page.locator("#stop-spoken-reply")).to_be_visible();page.locator("#stop-spoken-reply").click();expect(page.locator("#spoken-status")).to_contain_text("Playback stopped")
   assert len([u for u in requests if u.endswith("/api/chat")])==1
   page.reload();expect(page.get_by_text("Start with a clear priority.",exact=True)).to_be_visible(timeout=12000);expect(page.locator("#spoken-replies")).not_to_be_checked()
   assert page.evaluate("window.fixture.spoken")==[];assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
   assert all(u.startswith("http://127.0.0.1:"+str(srv.server_port)+"/") or u.startswith("blob:http://127.0.0.1:"+str(srv.server_port)+"/") for u in requests)
   assert not errors,errors
   page.close();print("PASS",w,"cancel delayed ASR without stale draft, local Blob clip review, explicit consent + edited send, optional local reply playback, stop, no reload replay")
  browser.close()
 assert len(calls)==4 and len(chats)==2
 srv.shutdown();srv.server_close()
