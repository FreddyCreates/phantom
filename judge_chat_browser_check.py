"""Actual 390/1280px Chromium UI and isolated synthetic Muse receipt."""
import json,tempfile,threading,os,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_muse import validate_response
from test_judge_muse import raw
def open_voice_options(page):
 if page.locator("#composer-tools").is_hidden():page.locator("#composer-plus").click()
 if page.locator("#voice-options").get_attribute("open") is None:page.locator("#voice-options summary").click()
with tempfile.TemporaryDirectory() as tmp:
 calls=[]
 def model(messages):
  calls.append(messages);time.sleep(.35);answer="For tomorrow, carry forward the unfinished priority, block a focused hour, and leave time to review the result." if messages[-1]["content"]=="What about tomorrow?" else "I can help organize your work. Start by listing the three outcomes you want today."
  return validate_response(raw(answer))
 demo=Demo(Path(tmp)/"judge.sqlite",chat_model=model,search=lambda q:None,model=lambda *args:None)
 srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h in ((390,844),(1280,900)):
   page=browser.new_page(viewport={"width":w,"height":h})
   requests=[];errors=[];page.on("request",lambda r:requests.append((r.url,r.post_data)));page.on("pageerror",lambda e:errors.append(str(e)))
   page.add_init_script("""window.confirm=()=>true;window.SpeechRecognition=class{start(){window.fixtureSpeech=this}stop(){this.onend?.()}abort(){this.onend?.()}emit(text){this.onresult?.({results:[Object.assign([{transcript:text}],{isFinal:true})]})}}""")
   page.goto("http://127.0.0.1:"+str(srv.server_port));expect(page.locator("#provider-status")).to_have_text("Phantom ready")
   open_voice_options(page);page.locator("#voice").click();page.evaluate("""window.fixtureSpeech.onspeechstart();window.fixtureSpeech.emit("How should I organize my work today?");window.fixtureSpeech.onspeechend()""")
   open_voice_options(page);page.locator("#voice").click();expect(page.locator("#voice-draft")).to_have_value("How should I organize my work today?")
   expect(page.locator("#consent").locator("..")).to_be_hidden();expect(page.locator("#run")).to_be_enabled()
   assert not [u for u,_ in requests if u.endswith("/api/chat") or u.endswith("/api/session")]
   page.locator("#run").click()
   expect(page.get_by_text("I can help organize your work. Start by listing the three outcomes you want today.",exact=True)).to_be_visible(timeout=12000)
   expect(page.locator(".model-receipt")).to_have_text("Meta Model API · muse-spark-1.3 · 718 tokens");expect(page.locator(".model-receipt")).not_to_be_visible();page.locator(".response-details summary").click();expect(page.locator(".model-receipt")).to_be_visible();page.locator(".response-details summary").click()
   assert len(calls[-1])==2
   # Follow-up history only after explicit opt-in of same anonymous session.
   page.locator("#voice-draft").fill("What about tomorrow?")
   expect(page.locator("#include-history")).to_be_visible();expect(page.locator("#include-history")).not_to_be_checked();page.locator("#include-history").check();page.locator("#run").click()
   expect(page.get_by_text("What about tomorrow?",exact=True)).to_be_visible(timeout=12000)
   expect(page.locator(".model-receipt")).to_have_count(2,timeout=12000)
   assert len(calls[-1])==4 and calls[-1][1]["content"]=="How should I organize my work today?"
   sent=[json.loads(b) for u,b in requests if u.endswith("/api/chat")];assert len(sent)==2 and sent[1]["include_history"] is True and len(sent[1]["history_scope"])==64
   page.locator("#voice-draft").fill("Another follow-up");expect(page.locator("#include-history")).to_be_visible();expect(page.locator("#include-history")).to_be_checked()
   page.locator("#voice-draft").fill("A revised follow-up");expect(page.locator("#include-history")).to_be_checked()
   page.locator("#clear").click()
   n=len([u for u,b in requests if u.endswith("/api/state")]);page.wait_for_timeout(2200);assert len([u for u,b in requests if u.endswith("/api/state")])==n
   expect(page.get_by_text("For tomorrow, carry forward the unfinished priority, block a focused hour, and leave time to review the result.",exact=True)).to_be_visible();page.locator("#provider-status").evaluate("(e)=>e.textContent='Fixture demo'");page.screenshot(path=f"/tmp/phantom-muse-chat-fixture-{w}.png")
   page.reload();expect(page.get_by_text("What about tomorrow?",exact=True)).to_be_visible(timeout=12000)
   expect(page.locator(".model-receipt")).to_have_count(2);page.locator("#voice-draft").fill("After reload");expect(page.locator("#include-history")).to_be_visible();expect(page.locator("#include-history")).not_to_be_checked();assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
   assert not errors,errors;assert all(u.startswith("http://127.0.0.1:") for u,b in requests)
   page.close();print("PASS",w,"real UI consent, text-only Muse fixture, provenance receipt, owned history, reload, idle stop, no external requests")
  browser.close()
 assert len(calls)==4
 srv.shutdown();srv.server_close()
