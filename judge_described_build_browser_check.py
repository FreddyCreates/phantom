"""Actual browser/loopback described builds; injected model, no provider."""
import os,tempfile,threading,copy,zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_muse import validate_response
from test_judge_muse import raw
from test_judge_described_build import AST
from project_artifact import canonical
from test_phantom import evidence
def open_voice_options(page):
 if page.locator("#composer-tools").is_hidden():page.locator("#composer-plus").click()
 if page.locator("#voice-options").get_attribute("open") is None:page.locator("#voice-options summary").click()
BRIEFS={390:"Build a static website for a fictional bicycle repair shop with opening hours.",1280:"Build a static website for a fictional bakery with bread and cake."}
TITLES={390:"Bicycle repair",1280:"Bakery menu"}
with tempfile.TemporaryDirectory() as tmp:
 calls=[];free=[]
 def muse(messages):
  calls.append(messages)
  width=next(w for w,brief in BRIEFS.items() if brief==messages[-1]["content"])
  project=copy.deepcopy(AST);project["title"]=TITLES[width];project["hero_heading"]=TITLES[width];project["summary"]="Public fictional prototype"
  return validate_response(raw(canonical(project)))
 def forbidden(*args):free.append(args);raise AssertionError("Unexpected fallback")
 demo=Demo(Path(tmp)/"judge.sqlite",search=evidence,chat_model=muse,model=forbidden)
 srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h in ((390,844),(1280,900)):
   page=browser.new_page(viewport={"width":w,"height":h})
   requests=[];errors=[];page.on("request",lambda r:requests.append((r.url,r.method,r.post_data)));page.on("pageerror",lambda e:errors.append(str(e)))
   page.add_init_script("""window.confirm=()=>true;window.SpeechRecognition=class{start(){window.fixtureSpeech=this}stop(){this.onend?.()}abort(){this.onend?.()}emit(text){this.onresult?.({results:[Object.assign([{transcript:text}],{isFinal:true})]})}}""")
   page.goto("http://127.0.0.1:"+str(srv.server_port))
   expect(page.locator("#provider-status")).to_have_text("Phantom ready")
   page.locator("#voice-draft").fill("Can you tell me how to build a static website?")
   expect(page.locator("#consent-text")).to_have_text("Send text to Phantom")
   page.locator("#clear").click()
   if w==390:
    open_voice_options(page);page.locator("#voice").click();page.evaluate("""text=>{window.fixtureSpeech.onspeechstart();window.fixtureSpeech.emit(text);window.fixtureSpeech.onspeechend()}""",BRIEFS[w])
    open_voice_options(page);page.locator("#voice").click();expect(page.locator("#voice-draft")).to_have_value(BRIEFS[w]);page.locator("#review-draft").click()
   else:page.locator("#voice-draft").fill(BRIEFS[w])
   expect(page.locator("#consent-text")).to_have_text("Send project description to Phantom")
   expect(page.locator("#voice-draft")).to_have_value(BRIEFS[w]);expect(page.locator("#run")).to_be_enabled()
   assert not [r for r in requests if r[1]!="GET"]
   # Explicit user choice may replace the description, resetting consent.
   page.locator("#voice-draft").fill(BRIEFS[w]+" ");expect(page.locator("#run")).to_be_enabled()
   page.locator("#run").click()
   page.get_by_text("Open project ↗",exact=True).wait_for(timeout=15000)
   page.get_by_text("Open project ↗",exact=True).click()
   expect(page.frame_locator("#frame").locator("h1")).to_have_text(TITLES[w])
   page.locator("#file-list button[data-file='index.html']").click();expect(page.locator("#receipt")).to_contain_text(TITLES[w])
   with page.expect_download() as dl:page.locator("#download").click()
   with zipfile.ZipFile(dl.value.path()) as z:assert TITLES[w] in z.read("index.html").decode()
   page.locator("#provider-status").evaluate("(e)=>e.textContent='Fixture demo'");page.screenshot(path=f"/tmp/phantom-described-build-{w}.png")
   page.reload();page.get_by_text(BRIEFS[w],exact=True).wait_for(timeout=15000)
   page.get_by_text("Open project ↗",exact=True).click();expect(page.frame_locator("#frame").locator("h1")).to_have_text(TITLES[w])
   if w==390:page.locator("#mobile-chat").click()
   page.locator("#composer-plus").click();page.locator('[data-tool-target="build"]').click();expect(page.locator("#work")).to_be_visible();expect(page.locator("#run")).to_be_disabled()
   assert len([r for r in requests if r[0].endswith("/api/build")])==1
   assert not [r for r in requests if r[0].endswith("/api/run") or r[0].endswith("/api/chat")]
   assert not errors,errors;assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
   page.close();print("PASS",w,"actual distinct typed/voice described brief, consent, persistence, source/ZIP, no duplicate or fallback")
  browser.close()
 assert len(calls)==2 and not free
 with demo.db() as d:assert tuple(demo.chat.count(d))==(2,2521*2)
 srv.shutdown();srv.server_close()
