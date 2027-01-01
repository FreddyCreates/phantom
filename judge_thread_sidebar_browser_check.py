"""Actual HTTP/SQLite/Chromium; synthetic text and research fixtures only."""
import os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_muse import validate_response
from test_judge_muse import raw
from test_judge_research_report import Report
with tempfile.TemporaryDirectory() as tmp:
 seen=[]
 def model(messages):seen.append(messages);return validate_response(raw("Answer: "+messages[-1]["content"]))
 demo=Demo(Path(tmp)/"sidebar.db",search=lambda q:Report().evidence(q),chat_model=model);srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base=f"http://127.0.0.1:{srv.server_port}"
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h in ((390,844),(1280,900)):
   ctx=browser.new_context(viewport={"width":w,"height":h},is_mobile=w==390,has_touch=w==390,accept_downloads=True)
   page=ctx.new_page();errs=[];req=[];page.on("pageerror",lambda e:errs.append(str(e)));page.on("request",lambda r:req.append((r.method,r.url)))
   ctx.route("**/*",lambda route:route.continue_() if route.request.url.startswith(base+"/") else route.abort())
   page.goto(base);expect(page.locator("#provider-status")).to_have_text("Phantom ready")
   def send(text,history=False):
    page.locator("#voice-draft").fill(text)
    if history:page.locator("#include-history").check()
    page.locator("#run").click();expect(page.get_by_text("Answer: "+text,exact=True)).to_be_visible(timeout=12000)
   def open_drawer():
    page.locator("#open-chats").click();expect(page.locator("#conversation-drawer")).to_be_visible();assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
   send("Main conversation budget fixture "+str(w))
   open_drawer();expect(page.locator(".conversation-row")).to_have_count(1);page.locator("#new-conversation").click();expect(page.locator("#welcome")).to_be_visible(timeout=10000)
   expect(page.get_by_text("Answer: Main conversation budget fixture "+str(w),exact=True)).to_have_count(0)
   send("New chat blue orchard")
   expect(page.locator("#voice-draft")).to_have_value("")
   send("What was my phrase?",True)
   assert any(m["content"]=="New chat blue orchard" for m in seen[-1]);assert not any("Main conversation budget fixture" in m["content"] for m in seen[-1])
   open_drawer();expect(page.locator(".conversation-row")).to_have_count(2);tid=page.locator(".conversation-row").filter(has_text="New chat blue orchard").get_attribute("data-thread")
   page.screenshot(path=f"/tmp/phantom-chat-sidebar-{w}.png")
   page.locator('.conversation-row[data-thread="main"]').click();expect(page.get_by_text("Answer: Main conversation budget fixture "+str(w),exact=True)).to_be_visible();expect(page.get_by_text("Answer: New chat blue orchard",exact=True)).to_have_count(0)
   open_drawer();page.locator(f'.conversation-row[data-thread="{tid}"]').click();expect(page.get_by_text("Answer: New chat blue orchard",exact=True)).to_be_visible()
   page.reload();expect(page.get_by_text("Answer: What was my phrase?",exact=True)).to_be_visible(timeout=10000)
   page.locator("#voice-draft").fill("Research urban canopy");page.locator("#run").click();page.get_by_text("Open research ↗",exact=True).wait_for(timeout=12000)
   open_drawer();page.locator('.conversation-row[data-thread="main"]').click();expect(page.get_by_text("Open research ↗",exact=True)).to_have_count(0)
   if w==390:page.locator("#mobile-workspace").click()
   expect(page.locator("#live-research")).to_be_enabled();page.locator("#live-research").click();expect(page.locator("#research-downloads")).to_be_visible()
   state=page.request.get(base+"/api/state").json();assert state["chat_remaining"]==2 and state["runs"]["research"]["thread_id"]==tid
   stranger=browser.new_context();r=stranger.request.post(base+"/api/session",data={},headers={"Origin":base});assert r.ok
   r=stranger.request.post(base+"/api/chat",data={"request_id":"f"*32,"text":"Unauthorized cross-guest","include_history":False,"consent":True,"thread_id":tid},headers={"Origin":base});assert r.status==404
   stranger.close();assert not errs,errs;assert all(u.startswith(base+"/") for _,u in req);ctx.close()
   print("PASS",w,"durable thread navigation, exact scoped history, same guest quota, work persistence, reload, cross-guest denial; synthetic local fixture",flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
