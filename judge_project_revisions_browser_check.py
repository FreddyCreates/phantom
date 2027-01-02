"""Real local product entry point on phone and desktop; no external requests."""
import hashlib,io,os,tempfile,threading,zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_muse import validate_response
from test_judge_muse import raw
from test_judge_site_ast import SITE,BRIEF
from project_artifact import canonical
with tempfile.TemporaryDirectory() as t:
 calls=[]
 def model(messages):calls.append(messages);return validate_response(raw(canonical(SITE)),described=True)
 d=Demo(Path(t)/"fixture.sqlite",chat_model=model);srv=server(d,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base="http://127.0.0.1:"+str(srv.server_port)
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox"])
   for w,h in ((390,844),(1280,900)):
    page=browser.new_page(viewport={"width":w,"height":h});errors=[];external=[]
    page.on("pageerror",lambda e:errors.append(str(e)));page.route("**/*",lambda r:r.continue_() if r.request.url.startswith((base,"blob:","data:","about:")) else (external.append(r.request.url),r.abort()))
    page.goto(base);expect(page.locator("#provider-status")).to_have_text("Phantom ready")
    page.locator("#voice-draft").fill(BRIEF);page.locator("#run").click()
    page.get_by_text("Open project ↗",exact=True).wait_for(timeout=12000);page.get_by_text("Open project ↗",exact=True).click()
    expect(page.locator("#project-version-title")).to_have_text("Version 0 · Original")
    expect(page.frame_locator("#frame").get_by_role("heading",name="Ride with confidence")).to_be_visible()
    page.locator("#project-edit-toggle").click();page.locator("#project-revision-note").fill("Update homepage title and appearance")
    page.locator("#project-edit-fields [data-design-field=title]").fill("Harbor Bicycle Works")
    page.locator("#project-edit-fields [data-design-field=theme]").select_option("garden")
    page.locator("#project-edit-fields details").first.locator("summary").first.click()
    page.locator("#project-edit-fields [data-design-field=heading]").first.fill("Ready for another ride")
    page.locator("#project-save-version").click()
    expect(page.locator("#project-version-title")).to_have_text("Version 1 · Edited",timeout=12000)
    expect(page.frame_locator("#frame").get_by_role("heading",name="Ready for another ride")).to_be_visible()
    page.locator("#source").click();expect(page.locator("#file-list button[data-file='index.html']")).to_be_visible()
    page.locator("#file-list button[data-file='index.html']").click();expect(page.locator("#receipt")).to_contain_text("Ready for another ride")
    page.locator("#project-versions summary").click();expect(page.locator("#project-version-list a")).to_have_count(2)
    href=page.locator("#download").get_attribute("href");assert href=="/api/build/revisions/1.zip",href
    response=page.request.get(base+href);assert response.ok
    blob=response.body();assert hashlib.sha256(blob).hexdigest()==response.headers["x-phantom-sha256"]
    with zipfile.ZipFile(io.BytesIO(blob)) as z:assert b"Ready for another ride" in z.read("index.html")
    page.reload();expect(page.locator("#project-version-title")).to_have_text("Version 1 · Edited",timeout=12000)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    assert not errors,errors;assert not external,external
    print(f"PASS {w}x{h}: build -> edit -> compiled preview/source -> verified ZIP -> reload")
    page.close()
   browser.close()
  assert len(calls)==2,calls
 finally:srv.shutdown();srv.server_close()
