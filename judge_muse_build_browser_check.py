"""Actual local HTTP and 390/1280px Chromium Muse Build fixture, no provider calls."""
import json,tempfile,threading,os,zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server,PREPARED
from judge_muse import validate_response,BUILD_PROMPT
from test_judge_muse import raw
from project_artifact import canonical
with tempfile.TemporaryDirectory() as tmp:
 calls=[];free=[]
 def model(messages):
  calls.append(messages);return validate_response(raw(canonical(PREPARED) if messages[-1]["content"]==BUILD_PROMPT else "A helpful text reply."))
 def other(*args):free.append(args);raise AssertionError("Free fallback must not be used")
 demo=Demo(Path(tmp)/"judge.sqlite",chat_model=model,model=other)
 srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h in ((390,844),(1280,900)):
   page=browser.new_page(viewport={"width":w,"height":h})
   errors=[];requests=[];page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda r:requests.append((r.url,r.post_data)))
   page.goto("http://127.0.0.1:"+str(srv.server_port))
   expect(page.locator("#provider-status")).to_have_text("Muse Spark configured");expect(page.locator("#build-subtitle")).to_have_text("Describe a static app")
   page.locator("#header-workspace").click() if w==390 else None;page.locator("#workspace-home").click();page.locator("#sample").click();page.locator("#fixed-example").click();expect(page.locator("#run")).to_be_disabled()
   assert not [u for u,b in requests if u.endswith("/api/run")]
   page.locator("#consent").check();page.locator("#run").click()
   page.get_by_text("Open project ↗",exact=True).wait_for(timeout=12000);page.get_by_text("Open project ↗",exact=True).click()
   expect(page.locator("#label")).to_have_text("Model-built · Muse Spark 1.3")
   page.frame_locator("#frame").get_by_text("Focus on what matters.").wait_for()
   assert page.locator("#frame").get_attribute("sandbox")=="";assert page.frame_locator("#frame").locator("script").count()==0
   page.locator("#receipts").click();assert "2521" in page.locator("#receipt").inner_text();assert "muse-spark-1.3" in page.locator("#receipt").inner_text()
   page.locator("#preview").click()
   with page.expect_download() as dl:page.locator("#download").click()
   with zipfile.ZipFile(dl.value.path()) as z:assert z.read("index.html").decode()==PREPARED["files"]["index.html"]
   page.locator("#provider-status").evaluate("(e)=>e.textContent='Fixture demo'");page.screenshot(path=f"/tmp/phantom-muse-build-fixture-{w}.png")
   if w==390:page.locator("#mobile-chat").click()
   page.locator("#voice-draft").fill("What should I do next?");page.locator("#consent").check();page.locator("#run").click()
   expect(page.get_by_text("A helpful text reply.",exact=True)).to_be_visible(timeout=12000)
   page.reload();page.get_by_text("Open project ↗",exact=True).wait_for(timeout=12000)
   expect(page.get_by_text("A helpful text reply.",exact=True)).to_be_visible()
   assert page.evaluate("document.documentElement.scrollWidth <= innerWidth");assert not errors,errors
   assert all(u.startswith("http://127.0.0.1:") for u,b in requests)
   page.close();print("PASS",w,"Muse fixed Build, verified receipt, inert preview/ZIP, chat still available, reload, no fallback")
  browser.close()
 assert len(calls)==4 and free==[]
 with demo.db() as d:assert tuple(demo.chat.count(d))==(4,2521*4)
 srv.shutdown();srv.server_close()
