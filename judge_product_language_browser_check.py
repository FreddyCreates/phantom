"""Local real UI/HTTP/SQLite; injected model, no live provider calls."""
import os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_muse import validate_response,DEVELOPER
from test_judge_muse import raw
with tempfile.TemporaryDirectory() as tmp:
 seen=[]
 def model(messages):seen.append(messages);return validate_response(raw("I'm Phantom, your personal work agent. Tell me what you'd like to get done."))
 srv=server(Demo(Path(tmp)/"product.db",chat_model=model),0);threading.Thread(target=srv.serve_forever,daemon=True).start();base=f"http://127.0.0.1:{srv.server_port}"
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h in ((390,844),(1280,900)):
   page=browser.new_page(viewport={"width":w,"height":h},is_mobile=w==390,has_touch=w==390)
   errors=[];requests=[];page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda r:requests.append((r.method,r.url)))
   page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(base+"/") else r.abort())
   page.goto(base);expect(page.locator("#provider-status")).to_have_text("Phantom ready")
   if w==390:page.locator("#mobile-workspace").click()
   expect(page.locator("#live-build")).to_be_enabled();page.locator("#live-build").click();expect(page.locator("#app")).to_have_attribute("data-view","chat");expect(page.locator("#build-format")).to_be_visible()
   page.locator("#clear").click()
   if w==390:page.locator("#mobile-workspace").click()
   page.locator("#live-research").click();expect(page.locator("#app")).to_have_attribute("data-view","chat");expect(page.locator("#description")).to_have_text("Public scholarly source discovery")
   page.locator("#clear").click()
   if w==390:page.locator("#mobile-workspace").click()
   page.locator("#live-browser").click();expect(page.locator("#browser-workspace")).to_be_visible();expect(page.get_by_text("Notes runs in an isolated browser without internet access.",exact=False)).to_be_visible()
   if w==390:page.locator("#mobile-chat").click()
   page.locator("#voice-draft").fill("Open https://not-in-catalog.example/");expect(page.locator("#run")).to_be_disabled();expect(page.locator("#voice-status")).to_contain_text("Unsupported website");assert not any(m=="POST" for m,_ in requests);page.locator("#clear").click();page.locator("#voice-draft").fill("Hello what is this platform ?");expect(page.locator("#consent-text")).to_have_text("Send text to Phantom");expect(page.locator("#scope")).to_contain_text("Meta Muse Spark 1.3");page.locator("#run").click()
   expect(page.get_by_text("I'm Phantom, your personal work agent. Tell me what you'd like to get done.",exact=True)).to_be_visible(timeout=12000)
   expect(page.locator(".model-receipt")).not_to_be_visible();expect(page.locator(".response-details summary")).to_have_text("Response details");page.locator(".response-details summary").click();expect(page.locator(".model-receipt")).to_have_text("Meta Model API · muse-spark-1.3 · 718 tokens");page.locator(".response-details summary").click()
   assert seen[-1][0]["content"]==DEVELOPER and seen[-1][-1]["content"]=="Hello what is this platform ?"
   assert not errors,errors;assert page.evaluate("document.documentElement.scrollWidth<=innerWidth");assert all(u.startswith(base+"/") for _,u in requests);assert not any(m=="POST" and any(u.endswith(x) for x in ("/api/build","/api/research","/api/run")) for m,u in requests)
   page.screenshot(path=f"/tmp/phantom-product-language-{w}.png");page.close();print("PASS",w,"direct project/research controls, actual local notes disclosure, branded chat, provider receipt expand, no hidden provider transfers",flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
