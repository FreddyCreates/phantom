"""Synthetic Chromium judge-room flow; no external service calls."""
import tempfile,threading,os, json,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server,PREPARED
from test_phantom import evidence
from project_artifact import canonical
def open_voice_options(page):
 if page.locator("#composer-tools").is_hidden():page.locator("#composer-plus").click()
 if page.locator("#voice-options").get_attribute("open") is None:page.locator("#voice-options summary").click()
with tempfile.TemporaryDirectory() as tmp:
 calls=[]
 def model(mode,messages,memory,source):
  calls.append((mode,messages));time.sleep(2.1);return canonical(PREPARED),"fixture-model",{"reported_cost_usd":"0","route":"openrouter/free"}
 demo=Demo(Path(tmp)/"judge.sqlite",search=evidence,model=model)
 srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox"])
  for w,h in ((390,844),(1280,900)):
   page=browser.new_page(viewport={"width":w,"height":h})
   errors=[];requests=[];admissions=[];page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda req:requests.append(req.url) if req.url.endswith("/api/state") else admissions.append(req.post_data) if req.url.endswith("/api/run") or req.url.endswith("/api/session") else None)
   page.add_init_script("""window.confirm=()=>true;
    window.voiceFixtureCounts={cancel:0,played:0};
    Object.defineProperty(window,"speechSynthesis",{value:{cancel(){window.voiceFixtureCounts.cancel++},getVoices(){return [{localService:true,lang:"en-US"}]},speak(){window.voiceFixtureCounts.played++}}});
    window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};
    window.SpeechRecognition=class{start(){window.fixtureSpeech=this} stop(){this.onend?.()} abort(){this.onend?.()} emit(parts){this.onresult?.({results:parts.map(([text,final])=>Object.assign([{transcript:text}],{isFinal:final}))})}}""")
   page.goto("http://127.0.0.1:"+str(srv.server_port))
   page.get_by_text("Build a project",exact=True).wait_for()
   page.locator(".session-pill span").evaluate("(e)=>e.textContent='Fixture demo'");page.screenshot(path=f"/tmp/phantom-judge-ux-start-{w}.png")
   assert page.locator("#run").is_disabled()
   page.wait_for_timeout(300);n=len(requests);page.wait_for_timeout(2200);assert len(requests)==n,"idle no-session polling"
   if w==390:page.locator("#mobile-workspace").click()
   expect(page.locator("#empty")).to_be_visible();expect(page.locator("#work-count")).to_have_text("0 items")
   expect(page.locator("#work")).to_be_hidden();assert page.locator("#frame").get_attribute("srcdoc") is None
   page.screenshot(path=f"/tmp/phantom-workspace-home-empty-{w}.png")
   page.locator("#live-browser").click();expect(page.locator("#browser-workspace")).to_be_visible();expect(page.locator("#browser-prepare")).to_be_enabled()
   assert admissions==[];page.screenshot(path=f"/tmp/phantom-browser-ready-{w}.png")
   page.locator("#browser-prepare").click();expect(page.locator("#description")).to_contain_text("reading plan");assert admissions==[] and page.locator("#run").is_disabled()
   if w==390:page.locator("#mobile-workspace").click()
   page.locator("#workspace-home").click();page.locator("#sample").click()
   page.frame_locator("#frame").get_by_text("Focus on what matters.").wait_for()
   assert "Prepared example" in page.locator("#label").inner_text()
   assert page.locator("#frame").get_attribute("sandbox")==""
   assert page.frame_locator("#frame").locator("script").count()==0
   with page.expect_download() as dl:page.locator("#download").click()
   assert dl.value.suggested_filename=="prepared-project.zip"
   if w==390:page.locator("#mobile-chat").click()
   open_voice_options(page);page.locator("#voice").click()
   page.evaluate("""window.fixtureSpeech.onspeechstart();window.fixtureSpeech.emit([["Find sources",false]]);window.fixtureSpeech.emit([["Find sources on",true]]);window.fixtureSpeech.onspeechend()""")
   page.wait_for_timeout(1600);expect(page.locator("#voice")).to_have_text("■ Finish voice")
   assert admissions==[] and page.locator("#run").is_disabled()
   page.evaluate("""window.fixtureSpeech.onspeechstart();window.fixtureSpeech.emit([["Find sources on",true],["durable workflow replay and intent",false]]);window.fixtureSpeech.emit([["Find sources on",true],["durable workflow replay and intent logging",true]]);window.fixtureSpeech.onspeechend()""")
   expect(page.locator("#voice")).to_have_text("◉ Voice",timeout=5000)
   expect(page.locator("#voice-draft")).to_have_value("Find sources on durable workflow replay and intent logging")
   expect(page.locator("#run")).to_be_disabled();assert admissions==[]
   page.locator("#voice-draft").fill("find sources on durable workflow replay and intent logging");page.locator("#review-draft").click()
   expect(page.locator("#description")).to_contain_text("Find sources")
   assert admissions==[]
   if w==390:page.screenshot(path="/tmp/phantom-judge-voice-draft-390.png")
   else:page.screenshot(path="/tmp/phantom-judge-voice-draft-1280.png")
   page.locator("#consent").check();page.locator("#run").click()
   page.get_by_text("Open research ↗",exact=True).wait_for(timeout=12000)
   page.get_by_role("button",name="Read this response aloud",exact=True).first.click();assert page.evaluate("window.voiceFixtureCounts.played")==1
   cancels=page.evaluate("window.voiceFixtureCounts.cancel");open_voice_options(page);page.locator("#voice").click()
   assert page.evaluate("window.voiceFixtureCounts.cancel")==cancels+1
   page.evaluate("""window.fixtureSpeech.emit([["private unsent",false]])""")
   page.locator("#clear").click();expect(page.locator("#voice-draft")).to_have_value("")
   assert len(admissions)==2 # only the session and reviewed research request
   page.get_by_text("Open research ↗",exact=True).click()
   assert "Live retrieval" in page.locator("#label").inner_text()
   page.locator("#receipts").click();assert "sha256" in page.locator("#receipt").inner_text()
   with page.expect_download() as dl:page.locator("#download").click()
   assert dl.value.suggested_filename=="phantom-sources.md"
   if w==390:page.locator("#mobile-chat").click()
   page.locator("#header-workspace").click() if w==390 else None;page.locator("#workspace-home").click();page.locator("#sample").click();page.locator("#fixed-example").click();assert page.locator("#run").is_disabled()
   page.locator("#consent").check();page.locator("#run").click()
   page.get_by_text("Open project ↗",exact=True).wait_for(timeout=12000)
   n=len(requests);page.wait_for_timeout(2200);assert len(requests)==n,"terminal polling"
   page.get_by_text("Open project ↗",exact=True).click()
   assert "Model-built" in page.locator("#label").inner_text()
   page.frame_locator("#frame").get_by_text("Focus on what matters.").wait_for()
   page.screenshot(path=f"/tmp/phantom-judge-ux-work-{w}.png")
   assert page.locator("#file-list button").count()==3
   page.locator("#file-list button[data-file='style.css']").click();expect(page.locator("#receipt")).to_contain_text("style.css")
   assert "index.html" not in page.locator("#receipt").inner_text()
   page.screenshot(path=f"/tmp/phantom-workspace-files-{w}.png")
   page.locator("#source").click();assert "index.html" in page.locator("#receipt").inner_text()
   page.locator("#receipts").click();assert "fixture-model" in page.locator("#receipt").inner_text()
   assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
   assert not errors,errors
   if w==390:page.locator("#mobile-chat").click()
   open_voice_options(page);page.locator("#voice").click();page.evaluate("""window.fixtureSpeech.onspeechstart();window.fixtureSpeech.emit([["use the",false]]);window.fixtureSpeech.onspeechend();window.fixtureSpeech.onend()""")
   expect(page.locator("#voice-draft")).to_have_value("use the")
   expect(page.locator("#run")).to_be_disabled()
   open_voice_options(page);page.locator("#voice").click();page.evaluate("""window.fixtureSpeech.onspeechstart();window.fixtureSpeech.emit([["browser",true]]);window.fixtureSpeech.onspeechend()""")
   expect(page.locator("#voice")).to_have_text("◉ Voice",timeout=5000)
   expect(page.locator("#voice-draft")).to_have_value("use the browser");expect(page.locator("#description")).to_contain_text("reading plan")
   assert page.locator("#run").is_disabled()
   page.locator("#consent").check();page.locator("#run").click()
   page.get_by_text("Open browser ↗",exact=True).wait_for(timeout=20000)
   page.get_by_text("Open browser ↗",exact=True).click()
   assert "Actual local browser capture" in page.locator("#label").inner_text()
   page.wait_for_function("document.getElementById('browser-image').naturalWidth===900")
   page.locator("#receipts").click();assert "Captured actual browser JPEG" in page.locator("#receipt").inner_text()
   with page.expect_download() as dl:page.locator("#download").click()
   assert dl.value.suggested_filename=="phantom-notes.jpg"
   assert not errors,errors
   assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
   page.locator("#workspace-home").click();expect(page.locator("#work-count")).to_have_text("3 items")
   expect(page.locator("#work-list .work-row")).to_have_count(3)
   assert page.locator("#work-list .complete").count()==3
   page.locator("#provider-status").evaluate("(e)=>e.textContent='Fixture demo'");page.screenshot(path=f"/tmp/phantom-workspace-home-complete-{w}.png")
   page.get_by_role("button",name="Notes browser capture Actual Chromium capture · JPEG Ready").click()
   expect(page.locator("#browser-image")).to_be_visible()
   page.screenshot(path=f"/tmp/phantom-workspace-browser-{w}.png")
   page.reload();page.get_by_text("Open browser ↗",exact=True).wait_for(timeout=12000)
   if w==390:page.locator("#mobile-workspace").click()
   page.locator("#workspace-home").click();expect(page.locator("#work-count")).to_have_text("3 items")
   page.close();print("PASS",w,"patient voice + editable draft + no auto action + consent, session, inert preview, research/model/browser fixture artifacts, actual JPEG and receipts, downloads, reopen, no overflow")
  browser.close()
 assert len(calls)==2
 srv.shutdown()
