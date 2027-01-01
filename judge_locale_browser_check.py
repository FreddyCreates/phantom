"""Local browser locale selection, persistence, speech locale and real fixture chat."""
import os,tempfile,threading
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
 def muse(messages):
  calls.append(messages);return validate_response(raw("Respuesta de prueba" if "Spanish" in messages[0]["content"] else "إجابة تجريبية"))
 srv=server(Demo(Path(tmp)/"judge.sqlite",chat_model=muse),0);threading.Thread(target=srv.serve_forever,daemon=True).start()
 base="http://127.0.0.1:"+str(srv.server_port)
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h,initial,second in ((390,844,"es-ES","ar-SA"),(1280,900,"ar-SA","es-ES")):
   page=browser.new_page(viewport={"width":w,"height":h});errors=[];requests=[]
   page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda r:requests.append(r.url))
   page.add_init_script("""window.confirm=()=>true;window.SpeechRecognition=class{start(){window.fixtureLang=this.lang;window.fixtureSpeech=this}stop(){this.onend?.()}abort(){this.onend?.()}}""")
   page.goto(base);expect(page.locator("#provider-status")).to_have_text("Phantom ready")
   assert page.locator("#locale-picker option").count()==36
   def pick(locale):
    page.locator("#locale-picker").select_option(locale)
    expect(page.locator("html")).to_have_attribute("lang",locale)
    expect(page.locator("html")).to_have_attribute("dir","rtl" if locale in ("ar-SA","he-IL","fa-IR","ur-PK") else "ltr")
   for option in page.locator("#locale-picker option").evaluate_all("es=>es.map(e=>e.value)"):
    pick(option);assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),option
   pick(initial)
   expect(page.locator("#review-draft")).to_have_text("Revisar" if initial=="es-ES" else "مراجعة")
   page.locator("#provider-status").evaluate("(e)=>e.textContent='Fixture demo'");page.screenshot(path=f"/tmp/phantom-locale-home-{initial}-{w}.png")
   open_voice_options(page);page.locator("#voice").click();assert page.evaluate("window.fixtureLang")==initial
   open_voice_options(page);page.locator("#voice").click()
   page.locator("#voice-draft").fill("Hola Phantom" if initial=="es-ES" else "مرحبا فانتوم")
   page.locator("#run").click()
   answer="Respuesta de prueba" if initial=="es-ES" else "إجابة تجريبية"
   page.get_by_text(answer,exact=True).wait_for(timeout=12000)
   page.locator("#provider-status").evaluate("(e)=>e.textContent='Fixture demo'")
   page.screenshot(path=f"/tmp/phantom-locale-{initial}-{w}.png")
   pick(second);expect(page.get_by_text(answer,exact=True)).to_be_visible()
   page.locator("#voice-draft").fill("Tell me more");page.locator("#include-history").check();page.locator("#run").click()
   other="Respuesta de prueba" if second=="es-ES" else "إجابة تجريبية";page.get_by_text(other,exact=True).wait_for(timeout=12000)
   page.reload();expect(page.locator("#locale-picker")).to_have_value(second);expect(page.get_by_text(answer,exact=True)).to_be_visible()
   expect(page.get_by_text(other,exact=True)).to_be_visible()
   if w==390:page.locator("#mobile-workspace").click()
   assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
   expect(page.locator("#workspace-home span")).to_have_text("Trabajo" if second=="es-ES" else "العمل")
   if w==390:page.locator("#mobile-chat").click()
   pick("en-US");expect(page.locator(".chat-title h2")).to_have_text("Today")
   assert not errors,errors;assert all(u.startswith(base+"/") for u in requests)
   page.close();print("PASS",w,"36 catalog selector, persistence, RTL, locale speech hint, reviewed multilingual chat/history, no external request")
  browser.close()
 assert len(calls)==4
 assert "Spanish" in calls[0][0]["content"] and "Arabic" in calls[1][0]["content"]
 assert "Hola Phantom" in [m["content"] for m in calls[1]]
 assert "Arabic" in calls[2][0]["content"] and "Spanish" in calls[3][0]["content"]
 assert "مرحبا فانتوم" in [m["content"] for m in calls[3]]
 srv.shutdown();srv.server_close()
