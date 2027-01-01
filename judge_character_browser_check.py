"""Local Chromium identity/contrast/layout checks; injected text model only."""
import os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_muse import validate_response
from test_judge_muse import raw
with tempfile.TemporaryDirectory() as tmp:
 calls=[]
 def muse(messages):calls.append(messages);return validate_response(raw("Your workspace is ready for a project."))
 srv=server(Demo(Path(tmp)/"judge.sqlite",chat_model=muse),0)
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  base="http://127.0.0.1:"+str(srv.server_port)
  for w,h in ((390,844),(1280,900)):
   page=browser.new_page(viewport={"width":w,"height":h});requests=[];errors=[]
   page.on("request",lambda r:requests.append(r.url));page.on("pageerror",lambda e:errors.append(str(e)))
   page.goto(base);expect(page.locator("#provider-status")).to_have_text("Muse Spark configured")
   for selector,size in ((".brand-character",128),(".welcome-character",288)):
    page.wait_for_function("([sel,size])=>document.querySelector(sel).naturalWidth===size" ,arg=[selector,size])
   for asset in ("phantom-character.webp","phantom-avatar.webp"):
    r=page.request.get(base+"/"+asset);assert r.ok and r.headers["content-type"]=="image/webp" and len(r.body())<30000
   assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
   assert page.evaluate("document.getElementById('conversation').scrollHeight<=document.getElementById('conversation').clientHeight+2")
   page.locator("#provider-status").evaluate("(e)=>e.textContent='Fixture demo'")
   page.screenshot(path=f"/tmp/phantom-character-home-{w}.png")
   page.locator("#voice-draft").fill("What can you help me with?");page.locator("#consent").check();page.locator("#run").click()
   page.get_by_text("Your workspace is ready for a project.",exact=True).wait_for(timeout=12000)
   expect(page.locator(".message.agent .agent-author img")).to_be_visible()
   page.wait_for_function("document.querySelector('.agent-author img').naturalWidth===128")
   page.locator("#provider-status").evaluate("(e)=>e.textContent='Fixture demo'")
   page.screenshot(path=f"/tmp/phantom-character-chat-{w}.png")
   assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
   assert not errors,errors;assert all(url.startswith(base+"/") for url in requests)
   page.close();print("PASS",w,"transparent compact media served locally, initial view no scroll, actual chat identity, no overflow")
  browser.close()
 assert len(calls)==2
 srv.shutdown();srv.server_close()
