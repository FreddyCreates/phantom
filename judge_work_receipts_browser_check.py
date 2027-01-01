"""Actual local Chromium workspace activity/recovery; synthetic public evidence only."""
import os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from test_judge_research_report import Report
with tempfile.TemporaryDirectory() as tmp:
 gate=threading.Event();calls=[]
 def search(q):calls.append(q);assert gate.wait(15);return Report().evidence(q)
 demo=Demo(Path(tmp)/"judge.sqlite",search=search)
 srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox"])
  for w,h,topic in ((390,844,"Coral reef thermal resilience"),(1280,900,"Urban tree canopy cooling")):
   gate.clear()
   page=browser.new_page(viewport={"width":w,"height":h})
   errors=[];requests=[]
   page.on("pageerror",lambda e:errors.append(str(e)))
   page.on("request",lambda req:requests.append((req.url,req.method)))
   page.goto("http://127.0.0.1:"+str(srv.server_port))
   page.locator("#voice-draft").fill("Research "+topic);expect(page.locator("#run")).to_be_enabled()
   page.locator("#run").click()
   if w==390:page.locator("#mobile-workspace").click()
   page.locator("#workspace-home").click()
   card=page.locator(".work-item").first;expect(card).to_contain_text("In progress",timeout=10000)
   activity=card.locator(".work-activity");activity.locator("summary").click()
   expect(activity.locator("li").first).to_contain_text("Queued")
   expect(activity.locator("li").nth(1)).to_contain_text("In progress")
   gate.set();expect(page.locator("#document")).to_be_visible(timeout=15000)
   own=page.request.get("http://127.0.0.1:"+str(srv.server_port)+"/api/state").json()["runs"]["research"]
   assert own["state"]=="complete" and own["result"]["count"]==3,own
   page.locator("#workspace-home").click();expect(page.locator(".work-item .work-phase").first).to_have_text("Partial" if own["outcome"]=="partial" else "Ready")
   # Refresh does not close an open receipt while a worker transitions.
   expect(page.locator(".work-activity")).to_have_attribute("open","")
   expect(page.locator(".work-activity li").last).to_contain_text("Ready")
   page.screenshot(path=f"/tmp/phantom-work-receipts-{w}.png")
   page.locator(".work-item .work-row").first.click();expect(page.locator("#document")).to_be_visible()
   with page.expect_download() as dl:page.locator("#download").click()
   assert Path(dl.value.path()).stat().st_size>0
   page.reload()
   if w==390:page.locator("#mobile-workspace").click()
   page.locator("#workspace-home").click()
   expect(page.locator(".work-item")).to_have_count(1)
   page.locator(".work-activity summary").click()
   expect(page.locator(".work-activity li")).to_have_count(3)
   expect(page.locator(".work-activity li").last).to_contain_text("Ready")
   assert len([r for r in requests if r[0].endswith("/api/research") and r[1]=="POST"])==1
   assert not errors,errors
   print("PASS",w,"actual typed request, durable activity, no replay, artifact download and reopen")
   page.close()
  browser.close()
 assert len(calls)==2
 srv.shutdown();srv.server_close()
