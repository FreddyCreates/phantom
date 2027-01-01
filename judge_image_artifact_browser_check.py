"""Actual local UI, synthetic image saved to loopback and model fixture; no external upload/provider."""
import os,tempfile,threading,io,json
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_muse import validate_response
from test_judge_muse import raw
with tempfile.TemporaryDirectory() as tmp:
 seen=[]
 def model(messages):seen.append(messages);return validate_response(raw("Answer "+messages[-1]["content"]))
 demo=Demo(Path(tmp)/"composer.db",chat_model=model,voice_model=lambda *a,**k:(_ for _ in ()).throw(AssertionError("No voice request expected in this fixture")));srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base=f"http://127.0.0.1:{srv.server_port}"
 bio=io.BytesIO();Image.new("RGB",(64,48),(100,170,130)).save(bio,"PNG");pixels=bio.getvalue()
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h in ((390,844),(1280,900)):
   page=browser.new_page(viewport={"width":w,"height":h},is_mobile=w==390,has_touch=w==390)
   req=[];errs=[];page.on("request",lambda r:req.append((r.method,r.url,r.post_data_buffer)));page.on("pageerror",lambda e:errs.append(str(e)))
   page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(base+"/") or r.request.url.startswith("blob:") else r.abort())
   page.goto(base);expect(page.locator("#provider-status")).to_have_text("Phantom ready")
   assert page.locator(".composer-main > *").count()==4
   expect(page.locator("#composer-tools")).to_be_hidden();expect(page.locator("#voice")).to_be_hidden()
   page.locator("#composer-plus").click();expect(page.locator("#composer-tools")).to_be_visible()
   assert page.locator("[data-tool-target]").count()==6;expect(page.locator("#voice")).to_be_hidden();page.locator("#voice-options summary").click();expect(page.locator("#voice")).to_be_visible();assert not [x for x in req if x[0]=="POST"]
   page.locator('[data-tool-target="research"]').click();expect(page.locator("#composer-tools")).to_be_hidden();expect(page.locator("#task-preview")).to_be_visible();page.locator("#clear").click()
   page.locator("#composer-plus").click();page.locator("#local-image-input").set_input_files({"name":"fixture.png","mimeType":"image/png","buffer":pixels})
   expect(page.locator("#local-image-preview")).to_be_visible();assert page.locator("#local-image-thumb").evaluate("(e)=>e.complete&&e.naturalWidth===64")
   expect(page.locator("#local-image-preview")).to_contain_text("Local preview only");assert not [x for x in req if x[0]=="POST"]
   page.locator("#voice-draft").fill("Describe an ordinary sunrise.");page.locator("#run").click();expect(page.get_by_text("Answer Describe an ordinary sunrise.",exact=True)).to_be_visible(timeout=12000)
   body=next(json.loads(x[2]) for x in req if x[1]==base+"/api/chat");assert set(body)<=set(("request_id","text","consent","include_history","locale","thread_id","history_scope"));assert body["text"]=="Describe an ordinary sunrise.";assert "fixture.png" not in str(seen[-1])
   page.locator("#local-image-save").click();expect(page.locator("#saved-image-view")).to_be_visible();expect(page.locator("#saved-image-title")).to_have_text("fixture.png")
   expect(page.locator("#saved-image-pixels")).to_be_visible();page.wait_for_function('document.getElementById("saved-image-pixels").naturalWidth===64')
   url=page.locator("#saved-image-download").get_attribute("href");assert page.request.get(base+url).ok
   foreign=browser.new_context();assert foreign.request.post(base+"/api/session",headers={"Origin":base},data={}).ok;assert foreign.request.get(base+url).status==404;foreign.close()
   page.reload();expect(page.get_by_text("fixture.png",exact=True)).to_be_visible() if w!=390 else page.locator("#mobile-workspace").click()
   page.get_by_text("fixture.png",exact=True).click();expect(page.locator("#saved-image-view")).to_be_visible()
   page.screenshot(path=f"/tmp/phantom-saved-image-{w}.png")
   page.once("dialog",lambda d:d.accept());page.locator("#saved-image-delete").click();expect(page.get_by_text("fixture.png",exact=True)).to_have_count(0);assert page.request.get(base+url).status==404
   if w==390:page.locator("#mobile-chat").click()
   page.locator("#local-image-input").set_input_files({"name":"fixture.png","mimeType":"image/png","buffer":pixels})
   page.locator("#local-image-remove").click();expect(page.locator("#local-image-preview")).to_be_hidden()
   page.locator("#local-image-input").set_input_files({"name":"bad.png","mimeType":"image/png","buffer":b"not a PNG or JPEG image fixture"});expect(page.locator("#status")).to_contain_text("Choose a valid image")
   page.locator("#voice-draft").fill("Temporary draft");page.locator("#clear").click();
   if page.locator("#composer-tools").is_hidden():page.locator("#composer-plus").click()
   expect(page.locator("#composer-tools")).to_be_visible();page.screenshot(path=f"/tmp/phantom-composer-tools-{w}.png");page.keyboard.press("Escape");expect(page.locator("#composer-tools")).to_be_hidden();page.screenshot(path=f"/tmp/phantom-composer-main-{w}.png")
   assert page.evaluate("document.documentElement.scrollWidth<=innerWidth");assert not errs,errs
   page.close();print("PASS",w,"four-control composer, tool menu, no auto-run, local preview/text-only send, explicit save, reload/download, guest refusal, removal, keyboard dismissal",flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
