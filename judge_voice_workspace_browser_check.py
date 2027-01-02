"""Local voice-navigation fixture: review + apply, no provider or dispatch until explicit task Send."""
import tempfile,threading,os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from test_phantom import evidence
def open_voice_options(page):
 if page.locator("#composer-tools").is_hidden():page.locator("#composer-plus").click()
 if page.locator("#voice-options").get_attribute("open") is None:page.locator("#voice-options summary").click()
with tempfile.TemporaryDirectory() as tmp:
 demo=Demo(Path(tmp)/"judge.sqlite",search=evidence)
 srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h in ((390,844),(1280,900)):
   page=browser.new_page(viewport={"width":w,"height":h})
   requests=[];errors=[];page.on("request",lambda r:requests.append(r.url));page.on("pageerror",lambda e:errors.append(str(e)))
   page.add_init_script("""window.confirm=()=>true;window.played=0;Object.defineProperty(window,"speechSynthesis",{value:{cancel(){},getVoices(){return [{localService:true,lang:"en-US"}]},speak(){window.played++}}});window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};window.SpeechRecognition=class{start(){window.fixtureSpeech=this}stop(){this.onend?.()}abort(){this.onend?.()}emit(text,final=true){this.onresult?.({results:[Object.assign([{transcript:text}],{isFinal:final})]})}}""")
   page.goto("http://127.0.0.1:"+str(srv.server_port))
   expect(page.locator("#sample")).to_be_visible() if w==1280 else expect(page.locator("#composer-plus")).to_be_visible()
   def dictate(text,from_work=False):
    
    if from_work:page.locator("#workspace-voice").click()
    open_voice_options(page);page.locator("#voice").click()
    page.evaluate("""text=>{window.fixtureSpeech.onspeechstart();window.fixtureSpeech.emit(text);window.fixtureSpeech.onspeechend()}""",text)
    open_voice_options(page);page.locator("#voice").click();expect(page.locator("#voice-draft")).to_have_value(text)
   def review_apply():
    page.locator("#review-draft").click();expect(page.locator("#review-draft")).to_have_text("Apply");expect(page.locator("#run")).to_be_disabled();page.locator("#review-draft").click()
   dictate("open workspace")
   expect(page.locator("#app")).to_have_attribute("data-view","chat")
   page.locator("#review-draft").click();expect(page.locator("#review-draft")).to_have_text("Apply")
   expect(page.locator("#app")).to_have_attribute("data-view","chat")
   assert not [u for u in requests if u.endswith("/api/run") or u.endswith("/api/session") or u.endswith("/api/chat")]
   page.locator("#review-draft").click();expect(page.locator("#app")).to_have_attribute("data-view","work")
   page.locator("#sample").click()
   dictate("show source",True);review_apply();expect(page.locator("#source")).to_have_class("active");expect(page.locator("#receipt")).to_contain_text("index.html")
   dictate("show preview",True);review_apply();page.frame_locator("#frame").get_by_text("Focus on what matters.").wait_for()
   dictate("show completed project",True);page.locator("#review-draft").click();expect(page.locator("#voice-status")).to_have_text("That answer or artifact isn't ready.");expect(page.locator("#run")).to_be_disabled()
   page.locator("#clear").click()
   dictate("find sources on durable workflow replay and intent logging");page.locator("#review-draft").click();expect(page.locator("#description")).to_contain_text("Find sources");expect(page.locator("#run")).to_be_disabled()
   assert not [u for u in requests if u.endswith("/api/run") or u.endswith("/api/session") or u.endswith("/api/chat")]
   page.locator("#consent").check();page.locator("#run").click();page.get_by_text("Open research ↗",exact=True).wait_for(timeout=12000)
   dictate("show completed research");review_apply();expect(page.locator("#app")).to_have_attribute("data-view","work");expect(page.locator("#label")).to_contain_text("Live retrieval")
   dictate("read the answer aloud",True);review_apply();assert page.evaluate("window.played")==1
   assert len([u for u in requests if u.endswith("/api/run")])==1
   page.locator("#provider-status").evaluate("(e)=>e.textContent='Fixture demo'");page.screenshot(path=f"/tmp/phantom-voice-workspace-{w}.png")
   assert not errors,errors;assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
   page.close();print("PASS",w,"voice final/review/apply controls workspace/source/preview/artifact, unavailable inert, explicit task consent, local read")
  browser.close()
 srv.shutdown();srv.server_close()
