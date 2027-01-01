"""Actual local UI + HTTP + SQLite, injected model/ASR and public-source fixtures."""
import os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_muse import validate_response,SITE_DEVELOPER
from judge_muse_voice import validate_response as voice_result,clip_frames
from test_judge_muse_voice import payload
from test_judge_muse import raw
from test_judge_task_plan import envelope
from test_judge_site_ast import SITE,BRIEF
from test_judge_relevance import index_fixture,XML
from judge_primary_evidence import public_scholarly
from project_artifact import canonical
INIT="""
window.fixture={contexts:[],tracks:[],spoken:[]};
const node=()=>({connect(){},disconnect(){}});
class TestAudioContext{constructor(){this.state='suspended';this.sampleRate=44100;this.destination={};fixture.contexts.push(this)}resume(){this.state='running';return Promise.resolve()}close(){this.state='closed';return Promise.resolve()}createMediaStreamSource(){return node()}createScriptProcessor(){return this.processor=node()}createGain(){return {...node(),gain:{value:1}}}}
Object.defineProperty(window,'AudioContext',{value:TestAudioContext});
Object.defineProperty(navigator,'mediaDevices',{value:{getUserMedia:async()=>{const track={enabled:true,readyState:'live',stop(){this.readyState='ended';this.enabled=false},addEventListener(){}};fixture.tracks.push(track);return {getTracks:()=>[track],getAudioTracks:()=>[track]}}}});
window.emitAudio=(amp,count)=>{for(let i=0;i<count;i++){fixture.contexts.at(-1).processor?.onaudioprocess?.({inputBuffer:{getChannelData:()=>new Float32Array(4410).fill(amp)}})}};
Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[{localService:true,lang:'en-US'}],speak:u=>{fixture.spoken.push(u.text);u.onstart?.()},cancel(){},resume(){}}});window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};
"""
TOPIC='urban tree cover and summertime heat exposure'
VOICED='Could you find scholarly literature on urban tree cover and summertime heat exposure?'
with tempfile.TemporaryDirectory() as tmp:
 calls=[];lookups=[];voices=[]
 def model(messages):
  calls.append(messages)
  if messages[0]['content']==SITE_DEVELOPER:return validate_response(raw(canonical(SITE)),described=True)
  text=messages[-1]['content']
  if text.startswith('Could you put together'):a=envelope('I can make those pages. Review the project below.','build',BRIEF,'multipage')
  elif text==VOICED:a=envelope('I can look for relevant studies. Review the topic below.','research','Recent scholarly studies about '+TOPIC+', with research brief and sources')
  else:a=envelope('The moon is a natural satellite.','none')
  return validate_response(raw(a))
 def search(topic):
  lookups.append(topic)
  return public_scholarly(topic,index_fetch=index_fixture,primary_fetch=lambda url,kind:XML)
 def voice(audio,*,reserved_micro_usd):
  n=clip_frames(audio);voices.append(n);return voice_result(payload(transcript=VOICED,audioDurationMs=(n*1000+15999)//16000),n)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/tmp/chromium'))
  for w,h in ((390,844),(1280,900)):
   demo=Demo(Path(tmp)/f'{w}.db',chat_model=model,voice_model=voice,search=search,agent_plans=True);srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{srv.server_port}'
   page=browser.new_page(viewport={'width':w,'height':h},is_mobile=w==390,has_touch=w==390);page.add_init_script(INIT);requests=[];errors=[];page.on('request',lambda r:requests.append((r.method,r.url)));page.on('pageerror',lambda e:errors.append(str(e)))
   page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort())
   page.goto(base);expect(page.locator('#provider-status')).to_have_text('Phantom ready')
   def posts(path):return sum(1 for m,u in requests if m=='POST' and u==base+path)
   def send(text):page.locator('#voice-draft').fill(text);expect(page.locator('#run')).to_be_enabled();page.locator('#run').click()
   def chat_view():
    if w==390:page.locator('#mobile-chat').click()
   send('Why is the moon visible?');expect(page.get_by_text('The moon is a natural satellite.',exact=True)).to_be_visible(timeout=12000);assert page.locator('.task-plan-card').count()==0
   send('Could you put together a site for my bicycle studio with some separate pages?');expect(page.locator('.task-plan-card')).to_be_visible(timeout=12000);expect(page.locator('.task-plan-card')).to_contain_text(BRIEF);assert posts('/api/build')==0 and posts('/api/chat')==2
   page.reload();expect(page.locator('.task-plan-card')).to_be_visible(timeout=12000);assert posts('/api/build')==0
   page.get_by_role('button',name='Start project',exact=True).click();expect(page.get_by_text('Your static project is ready to inspect.',exact=True)).to_be_visible(timeout=12000);assert posts('/api/build')==1
   assert page.request.get(base+'/api/build.zip').ok
   chat_view()
   page.locator('#handsfree-toggle').click();page.locator('#handsfree-audio-consent').check();page.locator('#handsfree-chat-consent').check();page.locator('#handsfree-start').click();expect(page.locator('#handsfree-status')).to_contain_text('Listening')
   page.evaluate('emitAudio(.15,5);emitAudio(0,18)');expect(page.locator('#voice-draft')).to_have_value(VOICED);expect(page.get_by_text('Research proposed',exact=True)).to_be_visible(timeout=12000);assert posts('/api/research')==0
   page.get_by_role('button',name='Start research',exact=True).click();expect(page.get_by_text('2 sources found.',exact=False)).to_be_visible(timeout=12000);assert posts('/api/research')==1 and lookups[-1]==TOPIC
   r=page.request.get(base+'/api/research.md');assert r.ok and 'Tree rings' not in r.text() and '4 excluded' in r.text()
   assert page.request.get(base+'/api/research-report.pdf').ok
   if w==390:page.locator('#mobile-workspace').click()
   expect(page.locator('#title')).to_contain_text('Research brief')
   page.reload()
   if w==390:page.locator('#mobile-workspace').click()
   expect(page.locator('#title')).to_contain_text('Research brief')
   page.locator('#live-build').click();expect(page.locator('#title')).to_contain_text('Harbor Bicycle Studio')
   page.reload()
   if w==390:page.locator('#mobile-workspace').click()
   expect(page.locator('#title')).to_contain_text('Harbor Bicycle Studio')
   chat_view()
   page.reload();expect(page.get_by_text('Research proposed',exact=True)).to_be_visible(timeout=12000);assert posts('/api/build')==posts('/api/research')==1
   assert not errors,errors
   print('PASS',w,'ordinary chat, model-planned natural typed build, explicit launch, scoped ZIP, natural spoken research, explicit launch, relevance-filtered OA source report, auto-focus, selected artifact reload',flush=True)
   page.close();srv.shutdown();srv.server_close()
  browser.close()
 assert len(calls)==8 and len(voices)==2 and lookups==[TOPIC,TOPIC],(len(calls),len(voices),lookups)
