"""Actual local Chromium 390/1280: scope reset, quota, timeline and empty capture source."""
import os,tempfile,threading,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server,PREPARED
from test_judge_admission import model
from test_phantom import evidence
from project_artifact import canonical,manifest,make_preview
import judge_notes_browser
os.environ["PHANTOM_NOTES_CHROMIUM"]=os.environ.get("CHROMIUM_PATH","/tmp/chromium")
# Genuine local capture from fixed trusted offline fixture; no web browsing.
capture=judge_notes_browser.run()
capture.pop("content") # historical capture whose source text was not retained
with tempfile.TemporaryDirectory() as tmp:
 demo=Demo(Path(tmp)/"judge.sqlite",chat_model=model,search=lambda q:{"query":q,"sources":[],"coverage":[],"observed":1})
 srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
 root="http://127.0.0.1:"+str(srv.server_port)
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ["PHANTOM_NOTES_CHROMIUM"])
   for width,height in ((390,844),(1280,900)):
    sid=demo.session()
    demo.chat.admit(sid,"a"*32,"First fixture chat",False);demo.chat.run(sid,"a"*32)
    demo.submit(sid,"research","Synthetic research topic")
    for _ in range(100):
     if demo.state(sid)["runs"]["research"]["state"]!="pending" and demo.state(sid)["runs"]["research"]["state"]!="running":break
     time.sleep(.02)
    demo.chat.admit(sid,"b"*32,"Second fixture chat",False);demo.chat.run(sid,"b"*32)
    with demo.db() as d:
     d.execute("INSERT INTO runs VALUES(?,?,?,?)",(sid,"browser","complete",canonical(capture)))
     d.execute("INSERT INTO runs VALUES(?,?,?,?)",(sid,"build","complete",canonical({"project":PREPARED,"manifest":manifest(PREPARED),"preview":make_preview(PREPARED)})))
    context=browser.new_context(viewport={"width":width,"height":height},is_mobile=width==390,has_touch=width==390)
    context.add_cookies([{"name":"phantom_demo","value":sid,"url":root,"httpOnly":True,"sameSite":"Strict"}])
    context.route("**/*",lambda route:route.continue_() if route.request.url.startswith(root+"/") else route.abort())
    page=context.new_page();errors=[];posts=[];page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda r:posts.append(r.url) if r.method=="POST" else None)
    page.goto(root);expect(page.get_by_text("Second fixture chat",exact=True)).to_be_visible(timeout=10000)
    assert page.locator(".message.user .bubble").all_text_contents()[:3]==["First fixture chat","Research Synthetic research topic","Second fixture chat"]
    if width==390:page.locator("#mobile-chat").click()
    page.locator("#composer-plus").click();page.locator('[data-tool-target="research"]').click();expect(page.locator("#run")).to_be_disabled();expect(page.locator("#status")).to_contain_text("one attempt was consumed")
    if width==390:page.locator("#mobile-workspace").click()
    page.locator("#live-browser").click();page.locator("#source").click();expect(page.locator("#receipt")).to_contain_text("no retained source text");expect(page.locator("#copy-artifact-source")).to_be_hidden()
    page.locator("#receipts").click();expect(page.locator("#receipt")).to_contain_text(capture["sha256"])
    page.locator("#live-build").click();page.locator("#source").click();expect(page.locator("#receipt")).to_contain_text("Focus on what matters.")
    context.clear_cookies();page.evaluate("refresh()");expect(page.locator("#work")).to_be_hidden();expect(page.locator("#messages")).to_have_text("");expect(page.locator("#receipt")).to_have_text("");expect(page.locator("#document")).to_have_text("");assert page.locator("#frame").get_attribute("srcdoc") is None;assert page.locator("#download").get_attribute("href") is None;assert page.locator("#browser-image").get_attribute("src") is None;expect(page.locator("#live-build")).to_have_attribute("title","Start a new reviewed request");expect(page.locator("#conversation-drawer")).to_be_hidden();expect(page.locator("#conversation-list")).to_be_empty();assert not posts,posts;assert not errors,errors
    context.close();print("PASS",width,"exact chronological records, quota reason, missing capture source, 401 clears prior private UI, no browser POST or external request")
   browser.close()
 finally:srv.shutdown();srv.server_close()
