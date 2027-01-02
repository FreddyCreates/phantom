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
Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[{localService:true,lang:'en-US'},{localService:false,lang:'en-US'}],speak:u=>{if(!u.voice?.localService)throw Error('remote speech not allowed');fixture.spoken.push(u.text);fixture.utterance=u},cancel:()=>fixture.cancelled++}});
window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};
"""
with tempfile.TemporaryDirectory() as tmp:
 calls=[];chats=[];responses=[];asr_release=threading.Event();chat_release=threading.Event();asr_release.set();chat_release.set()
 def voice(audio,*,reserved_micro_usd):
  n=clip_frames(audio);calls.append(n);assert reserved_micro_usd==2000
  if not asr_release.wait(10):raise RuntimeError('fixture timeout')
  transcript=responses.pop(0);return validate_voice(payload(transcript=transcript,audioDurationMs=(n*1000+15999)//16000),n)
 def chat(messages):
  chats.append(messages)
  if not chat_release.wait(10):raise RuntimeError('fixture timeout')
  return validate_response(raw('A clear answer '+str(len(chats))+'.'))
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/tmp/chromium'))
  for width,height in ((390,844),(1280,900)):
   # Independent viewport databases ensure each exercises original guest limits;
   # do not exhaust 8-new-guests/60s across two synthetic suites.
   demo=Demo(Path(tmp)/f'judge-{width}.sqlite',voice_model=voice,chat_model=chat)
   srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base='http://127.0.0.1:'+str(srv.server_port)
   for scenario in ('loop','edit','cancel-asr','cancel-chat','work-draft','workspace-voice','stop-review'):
    page=browser.new_page(viewport={'width':width,'height':height},is_mobile=width==390,has_touch=width==390);page.add_init_script(INIT);errors=[];requests=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:requests.append((r.method,r.url)))
    page.route('**/*',lambda r:r.continue_() if r.request.url==base or r.request.url.startswith(base+'/') else r.abort())
    page.goto(base);expect(page.locator('#realtime-toggle')).to_be_disabled();expect(page.locator('#realtime-toggle')).to_have_attribute('aria-label','Live voice unavailable');assert page.evaluate('fixture.tracks.length')==0
    def tap(sel):
      target=page.locator(sel);target.tap() if width==390 else target.click()
    def begin(history=False):
      
      if scenario=='workspace-voice':
        if width==390:tap('#header-workspace')
        else:tap('#workspace-home')
        tap('#workspace-voice');expect(page.locator('#app')).to_have_attribute('data-view','chat');expect(page.locator('#handsfree-dialog')).not_to_be_visible();assert page.evaluate('fixture.tracks.length')==0
      # Explicit legacy internal compatibility regression only. Not a primary UI action.
      page.locator('#handsfree-toggle').evaluate("el=>el.click()")
      expect(page.locator('#handsfree-dialog')).to_be_visible();expect(page.locator('#handsfree-start')).to_be_disabled();assert page.evaluate('fixture.tracks.length')==0
      page.locator('#handsfree-audio-consent').check();expect(page.locator('#handsfree-start')).to_be_disabled();page.locator('#handsfree-chat-consent').check()
      if history:page.locator('#handsfree-history-consent').check()
      tap('#handsfree-start');expect(page.locator('#handsfree-status')).to_contain_text('Listening');assert page.evaluate('fixture.tracks.at(-1).enabled')
    def utterance(text):
      responses.append(text);page.evaluate('emitAudio(0.125,4);emitAudio(0,9)');assert page.locator('#handsfree-bar').get_attribute('data-phase')=='listening';page.evaluate('emitAudio(0.125,3);emitAudio(0,15)')
    def posts(path):return len([u for m,u in requests if m=='POST' and u==base+path])
    def track_off():assert page.evaluate('!fixture.tracks.at(-1).enabled')
    def wait_for(predicate):
      end=time.monotonic()+8
      while time.monotonic()<end:
        if predicate():return
        page.wait_for_timeout(25)
      raise AssertionError('timeout: '+page.locator('#handsfree-status').inner_text())
    before_voice,before_chat=len(calls),len(chats)
    begin(scenario=='loop')
    # Simulated leading silence never leaves the device.
    page.evaluate('emitAudio(0,20)');assert posts('/api/voice')==0
    if scenario=='loop':
      utterance('What is a moon?');expect(page.locator('#voice-draft')).to_have_value('What is a moon?');track_off();expect(page.locator('#handsfree-edit')).to_be_visible();assert posts('/api/chat')==0
      expect(page.locator('#handsfree-bar')).to_have_attribute('data-phase','speaking',timeout=12000);track_off();assert posts('/api/chat')==1;first=page.evaluate('fixture.utterance.text')
      # Buffered callback during speech is ignored, not a second voice upload.
      page.evaluate('emitAudio(.125,8);emitAudio(0,18)');assert posts('/api/voice')==1
      page.evaluate('fixture.utterance.onstart();fixture.utterance.onend()');expect(page.locator('#handsfree-status')).to_contain_text('Listening');assert page.evaluate('fixture.tracks.at(-1).enabled');assert page.evaluate('fixture.tracks.length')==1
      utterance('Tell me more about that.');expect(page.locator('#handsfree-bar')).to_have_attribute('data-phase','speaking',timeout=12000);track_off();assert posts('/api/chat')==2
      assert any(x['content']==first for x in chats[-1] if x['role']=='assistant') and any(x['content']=='What is a moon?' for x in chats[-1] if x['role']=='user')
      tap('#handsfree-interrupt');expect(page.locator('#handsfree-status')).to_contain_text('allowance');assert page.evaluate("fixture.tracks.at(-1).readyState==='ended'")
      page.reload();expect(page.get_by_text(first,exact=True)).to_be_visible();assert page.evaluate('fixture.spoken.length')==0 and page.evaluate('fixture.tracks.length')==0
    elif scenario=='edit':
      utterance('Help me organize tomorrow.');expect(page.locator('#voice-draft')).to_have_value('Help me organize tomorrow.');tap('#handsfree-edit');page.locator('#voice-draft').fill('Help me organize Friday.');expect(page.locator('#handsfree-status')).to_contain_text('Review or edit');page.wait_for_timeout(3300);assert posts('/api/chat')==0;expect(page.locator('#run')).to_be_enabled();assert page.evaluate("fixture.tracks.at(-1).readyState==='ended'")
      tap('#run');expect(page.get_by_text('A clear answer '+str(before_chat+1)+'.',exact=True)).to_be_visible(timeout=10000);assert posts('/api/chat')==1 and chats[-1][-1]['content']=='Help me organize Friday.'
    elif scenario=='cancel-asr':
      asr_release.clear();utterance('Help me understand a comet.');wait_for(lambda:len(calls)==before_voice+1);track_off();tap('#handsfree-stop');asr_release.set();page.wait_for_timeout(700);expect(page.locator('#voice-draft')).to_have_value('');assert posts('/api/chat')==0 and page.evaluate('fixture.spoken.length')==0 and page.evaluate("fixture.tracks.at(-1).readyState==='ended'")
    elif scenario=='cancel-chat':
      chat_release.clear();utterance('What is a star?');wait_for(lambda:len(chats)==before_chat+1);track_off();tap('#handsfree-stop');chat_release.set();expect(page.get_by_text('A clear answer '+str(before_chat+1)+'.',exact=True)).to_be_visible(timeout=12000);assert posts('/api/chat')==1 and page.evaluate('fixture.spoken.length')==0 and page.evaluate("fixture.tracks.at(-1).readyState==='ended'")
    elif scenario=='workspace-voice':
      utterance('Please explain an eclipse.');expect(page.locator('#voice-draft')).to_have_value('Please explain an eclipse.');assert posts('/api/chat')==0;tap('#handsfree-send-now');expect(page.locator('#handsfree-bar')).to_have_attribute('data-phase','speaking',timeout=12000);assert posts('/api/chat')==1;tap('#handsfree-stop');assert page.evaluate("fixture.tracks.at(-1).readyState==='ended'")
    elif scenario=='stop-review':
      utterance('Please explain a cloud.');expect(page.locator('#voice-draft')).to_have_value('Please explain a cloud.');tap('#handsfree-stop');page.wait_for_timeout(3300);assert posts('/api/chat')==0;assert page.evaluate("fixture.tracks.at(-1).readyState==='ended'")
    else:
      utterance('Publish the report and send payment.');expect(page.locator('#voice-draft')).to_have_value('Publish the report and send payment.');expect(page.locator('#handsfree-status')).to_contain_text('saved as a draft');page.wait_for_timeout(3300);assert posts('/api/chat')==0 and page.evaluate("fixture.tracks.at(-1).readyState==='ended'");expect(page.locator('#run')).to_be_disabled()
    assert posts('/api/build')==posts('/api/research')==posts('/api/run')==0
    assert not errors,errors;assert all(u.startswith(base+'/') for _,u in requests),requests;assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.close();print('PASS',width,scenario,'legacy internal compatibility/API/SQLite; primary live voice remains unavailable; synthetic audio and responses; no external requests',flush=True)
   srv.shutdown();srv.server_close()
  browser.close()
