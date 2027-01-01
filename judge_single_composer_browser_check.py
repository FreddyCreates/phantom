"""Actual desktop/mobile Chromium composer fixture. No provider calls."""
import os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from test_judge_research_report import Report
with tempfile.TemporaryDirectory() as tmp:
 calls=[]
 def search(q):calls.append(q);return Report().evidence(q)
 d=Demo(Path(tmp)/"judge.sqlite",search=search);srv=server(d,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox"])
  for w,h,topic in ((390,844,"Urban shade materials"),(1280,900,"Ocean warming resilience")):
   page=browser.new_page(viewport={"width":w,"height":h});requests=[];errors=[]
   page.on("request",lambda r:requests.append((r.method,r.url)))
   page.on("pageerror",lambda e:errors.append(str(e)))
   page.goto("http://127.0.0.1:"+str(srv.server_port));expect(page.locator("#composer-plus")).to_be_visible()
   before=page.locator("#conversation").bounding_box()
   page.locator("#composer-plus").click();expect(page.locator("#composer-tools")).to_be_visible()
   expect(page.locator(".primary-tools button")).to_have_count(3)
   expect(page.locator("#voice")).to_be_hidden()
   assert page.locator("#conversation").bounding_box()["height"]==before["height"]
   assert not [r for r in requests if r[0]=="POST"]
   page.screenshot(path=f"/tmp/phantom-single-composer-{w}.png")
   page.locator("#voice-options summary").click();expect(page.locator("#voice")).to_be_visible()
   page.keyboard.press("Escape");expect(page.locator("#composer-tools")).to_be_hidden()
   page.locator("#composer-plus").click();page.locator('[data-tool-target="research"]').click()
   page.locator("#voice-draft").fill("Research "+topic)
   expect(page.locator("#run")).to_be_enabled();page.locator("#run").click()
   page.get_by_text("Open research ↗",exact=True).wait_for(timeout=15000)
   own=page.request.get("http://127.0.0.1:"+str(srv.server_port)+"/api/state").json()["runs"]["research"]
   assert own["state"]=="complete" and own["result"]["count"]==3,own
   expected_reopen="Open saved sources" if own["outcome"]=="partial" else "Open saved work"
   if w==390:page.locator("#mobile-chat").click()
   page.locator("#voice-draft").fill("Keep this draft")
   page.locator("#composer-plus").click();expect(page.locator('[data-tool-target="research"] small')).to_have_text(expected_reopen)
   page.locator('[data-tool-target="research"]').click();expect(page.locator("#document")).to_be_visible()
   if w==390:page.locator("#mobile-chat").click()
   expect(page.locator("#voice-draft")).to_have_value("Keep this draft")
   assert len([r for r in requests if r[0]=="POST" and r[1].endswith("/api/research")])==1
   assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
   assert not errors,errors
   page.close()
   print("PASS",w,"compact overlay, explicit authored request, actual artifact reopen, draft preserved")
  browser.close()
 assert len(calls)==2
 srv.shutdown();srv.server_close()
