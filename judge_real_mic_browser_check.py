"""Real Chromium fake-device audio → AudioWorklet → local HTTP/SQLite/ASR fixture.
No physical microphone or remote provider; playback API test double.
"""
import os,tempfile,threading,math,struct,wave
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_muse_voice import clip_frames,validate_response as voice_result
from test_judge_muse_voice import payload
from judge_muse import validate_response
from test_judge_muse import raw
INIT="""
window.fixture={speech:[],worklets:0,utterance:null,frames:0};
const Original=AudioWorkletNode;
window.AudioWorkletNode=class extends Original {constructor(...args){super(...args);fixture.worklets++;this.port.addEventListener('message',()=>fixture.frames++)}};
Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[{localService:true,lang:'en-US',name:'Synthetic device speaker',voiceURI:'local-test'}],speak:u=>{fixture.speech.push(u.text);fixture.utterance=u;if(fixture.speech.length>1)setTimeout(()=>{u.onstart();setTimeout(()=>u.onend(),300)},30)},cancel(){},resume(){}}});
window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};
"""
with tempfile.TemporaryDirectory() as tmp:
 t=Path(tmp);a=t/'synthetic.wav';rate=48000
 with wave.open(str(a),'wb') as f:
  f.setnchannels(1);f.setsampwidth(2);f.setframerate(rate);f.writeframes(b''.join(struct.pack('<h',int(13000*math.sin(2*math.pi*700*i/rate)) if .35<i/rate<1.6 else 0) for i in range(rate*6)))
 voices=[];chats=[]
 def voice(audio,*,reserved_micro_usd):
  n=clip_frames(audio);voices.append(n);return voice_result(payload(transcript='Hello Phantom, how are you?',audioDurationMs=(n*1000+15999)//16000),n)
 def chat(messages):chats.append(messages);return validate_response(raw('I am ready to work with you.'))
 demo=Demo(t/'db',chat_model=chat,voice_model=voice);srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{srv.server_port}'
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/tmp/chromium'),args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',f'--use-file-for-fake-audio-capture={a}%noloop','--autoplay-policy=no-user-gesture-required'])
  for w,h in ((390,844),(1280,900)):
   page=browser.new_page(viewport={'width':w,'height':h},is_mobile=w==390,has_touch=w==390,permissions=['microphone']);page.add_init_script(INIT);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort())
   page.goto(base);expect(page.locator('#voice-allowance')).to_contain_text('2 voice clips');expect(page.locator('#handsfree-toggle')).to_be_enabled()
   page.locator('#handsfree-toggle').click();page.locator('#handsfree-audio-consent').check();page.locator('#handsfree-chat-consent').check();page.locator('#handsfree-start').click()
   expect(page.locator('#voice-draft')).to_have_value('Hello Phantom, how are you?',timeout=17000)
   assert page.evaluate('fixture.worklets===1&&fixture.frames>0')
   expect(page.locator('#handsfree-bar')).to_have_attribute('data-phase','audio-retry',timeout=17000);assert page.evaluate('fixture.speech.length')==1
   page.locator('#handsfree-retry-audio').click();expect(page.locator('#handsfree-status')).to_contain_text('Listening',timeout=5000)
   assert page.evaluate('fixture.speech.length')==2
   page.locator('#handsfree-stop').click();page.reload();expect(page.get_by_text('I am ready to work with you.',exact=True)).to_be_visible(timeout=10000);assert page.evaluate('fixture.speech.length===0&&fixture.worklets===0')
   assert not errors,errors
   print('PASS',w,'actual Chromium microphone device/fake WAV, worklet frames, visible transcript, reviewed auto-chat, device speech retry, reload',flush=True)
   page.close()
  browser.close()
 srv.shutdown();srv.server_close();assert len(voices)==2 and len(chats)==2
