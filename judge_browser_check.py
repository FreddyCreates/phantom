"""Synthetic Chromium judge-room flow; no external service calls."""
import tempfile,threading,os, json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from judge import Demo,server,PREPARED
from test_phantom import evidence
from project_artifact import canonical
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
   errors=[];requests=[];page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda req:requests.append(req.url) if req.url.endswith("/api/state") else None)
   page.add_init_script("""window.SpeechRecognition=class{start(){window.fixtureSpeech=this} stop(){this.onend?.()} emit(text){this.onresult?.({results:[[{transcript:text}]]});this.onend?.()}}""")
   page.goto("http://127.0.0.1:"+str(srv.server_port))
   page.get_by_text("Build a project",exact=True).wait_for()
   page.locator(".session-pill span").evaluate("(e)=>e.textContent='Fixture demo'");page.screenshot(path=f"/tmp/phantom-judge-ux-start-{w}.png")
   assert page.locator("#run").is_disabled()
   page.wait_for_timeout(300);n=len(requests);page.wait_for_timeout(2200);assert len(requests)==n,"idle no-session polling"
   if w==390:page.locator("#mobile-workspace").click()
   page.frame_locator("#frame").get_by_text("Focus on what matters.").wait_for()
   assert "Prepared example" in page.locator("#label").inner_text()
   assert page.locator("#frame").get_attribute("sandbox")==""
   assert page.frame_locator("#frame").locator("script").count()==0
   with page.expect_download() as dl:page.locator("#download").click()
   assert dl.value.suggested_filename=="prepared-project.zip"
   if w==390:page.locator("#mobile-chat").click()
   page.locator("#voice").click();page.evaluate("window.fixtureSpeech.emit('research')")
   assert page.locator("#run").is_disabled() # voice cannot send
   page.locator("#consent").check();page.locator("#run").click()
   page.get_by_text("Open research ↗",exact=True).wait_for(timeout=12000)
   page.get_by_text("Open research ↗",exact=True).click()
   assert "Live retrieval" in page.locator("#label").inner_text()
   page.locator("#receipts").click();assert "sha256" in page.locator("#receipt").inner_text()
   with page.expect_download() as dl:page.locator("#download").click()
   assert dl.value.suggested_filename=="phantom-sources.md"
   if w==390:page.locator("#mobile-chat").click()
   page.locator("#build").click();assert page.locator("#run").is_disabled()
   page.locator("#consent").check();page.locator("#run").click()
   page.get_by_text("Open project ↗",exact=True).wait_for(timeout=12000)
   n=len(requests);page.wait_for_timeout(2200);assert len(requests)==n,"terminal polling"
   page.get_by_text("Open project ↗",exact=True).click()
   assert "Model-built" in page.locator("#label").inner_text()
   page.frame_locator("#frame").get_by_text("Focus on what matters.").wait_for()
   page.screenshot(path=f"/tmp/phantom-judge-ux-work-{w}.png")
   page.locator("#source").click();assert "index.html" in page.locator("#receipt").inner_text()
   page.locator("#receipts").click();assert "fixture-model" in page.locator("#receipt").inner_text()
   assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
   assert not errors,errors
   page.reload();page.get_by_text("Open project ↗",exact=True).wait_for(timeout=12000)
   page.close();print("PASS",w,"voice selection + consent, session, inert preview, research and model fixture artifacts, receipts, downloads, reopen, no overflow")
  browser.close()
 assert len(calls)==2
 srv.shutdown()
