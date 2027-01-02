"""Actual Chromium fixture navigation + actual guest UI; no external requests."""
import os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_public_web import make_receipt,render_received_html
from test_judge_public_web import HTML
EXE=os.environ.get("CHROMIUM_PATH","/tmp/chromium")
capture=render_received_html("senda",HTML,EXE) # offline fulfilled fixture, NOT live content
def source_fixture(s):
 assert s=="senda"
 result=make_receipt(s,{"status":200,"content_type":"text/html","raw":HTML},123)
 cap=dict(capture);result["jpeg"]=cap.pop("jpeg");result["receipt"].update(cap,rendered=True,mode="fixture-only")
 return result
with tempfile.TemporaryDirectory() as tmp:
 d=Demo(Path(tmp)/"judge.sqlite",web_fetch=source_fixture)
 srv=server(d,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
 root="http://127.0.0.1:"+str(srv.server_port)
 try:
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=EXE)
   for width,height in [(390,844),(1280,900)]:
    ctx=b.new_context(viewport={"width":width,"height":height},is_mobile=width==390,has_touch=width==390)
    ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith(root+"/") else r.abort())
    page=ctx.new_page();errors=[];posts=[];page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda r:posts.append(r.url) if r.method=="POST" else None)
    page.goto(root);page.locator("#voice-draft").fill("Open https://senda.pocketnova.app/");expect(page.locator("#description")).to_have_text("https://senda.pocketnova.app/")
    expect(page.locator("#run")).to_be_enabled();assert not posts
    page.locator("#run").click();expect(page.locator("#live-web")).to_be_enabled(timeout=12000)
    if width==390:page.locator("#mobile-workspace").click()
    page.locator("#live-web").click();expect(page.locator("#public-source-view")).to_be_visible();expect(page.locator("#public-source-excerpts")).to_contain_text("Public heading");expect(page.locator("#browser-image")).to_be_hidden();page.locator("#public-source-capture-toggle").click();expect(page.locator("#browser-image")).to_be_visible();assert page.locator("#browser-image").get_attribute("src")=="/api/web.jpg"
    page.locator("#source").click();expect(page.locator("#receipt")).to_contain_text("Public heading")
    page.locator("#receipts").click();expect(page.locator("#receipt")).to_contain_text(capture["render_sha256"]);expect(page.locator("#receipt")).to_contain_text("fixture-only")
    page.reload();expect(page.locator("#live-web")).to_be_enabled(timeout=10000);assert len([u for u in posts if u.endswith("/api/web")])==1;assert not errors,errors
    ctx.close();print("PASS",width,"review consent, actual local fixture Chromium capture, source receipt and same-session recovery; no external requests")
   b.close()
 finally:srv.shutdown();srv.server_close()
