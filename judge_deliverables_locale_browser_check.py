"""Actual workspace views with a local fixture; optionally review an authorized existing ZIP."""
import hashlib,json,os,tempfile,threading,zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server,PREPARED
from project_artifact import canonical,make_preview,manifest,validate_project
p=validate_project(canonical(PREPARED));m=manifest(p)
archive_path=os.environ.get("PHANTOM_PROJECT_ARCHIVE")
capture_prefix="phantom-combined-authorized-deliverable" if archive_path else "phantom-combined-fixture-deliverable"
if archive_path:
 with zipfile.ZipFile(archive_path) as z:
  m=json.loads(z.read("phantom-manifest.json"));p=validate_project(canonical({"title":m["title"],"summary":m["summary"],"files":{name:z.read(name).decode() for name in ("index.html","style.css","app.js")}}))
  assert manifest(p)["project_sha256"]==m["project_sha256"]
with tempfile.TemporaryDirectory() as tmp:
 demo=Demo(Path(tmp)/"judge.sqlite")
 srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();origin="http://127.0.0.1:"+str(srv.server_port)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h,language in ((390,844,"en-US"),(1280,900,"en-US"),(390,844,"es-ES"),(1280,900,"es-ES"),(390,844,"ar-SA"),(1280,900,"ar-SA")):
   context=browser.new_context(viewport={"width":w,"height":h},permissions=["clipboard-read","clipboard-write"],reduced_motion="reduce")
   page=context.new_page();errors=[];requests=[];page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda r:requests.append(r.url))
   page.goto(origin);page.locator("#locale-picker").select_option(language);expect(page.locator("html")).to_have_attribute("lang",language);assert page.request.post(origin+"/api/session",headers={"Origin":origin},data={}).ok
   sid=next(c["value"] for c in context.cookies() if c["name"]=="phantom_demo")
   result={"project":p,"manifest":m,"preview":make_preview(p),"title":p["title"]}
   with demo.db() as db:db.execute("INSERT INTO runs VALUES(?,?,?,?)",(sid,"build","complete",canonical(result)))
   page.reload();expect(page.locator("#locale-picker")).to_have_value(language);page.get_by_text("Open project ↗",exact=True).wait_for(timeout=12000);page.get_by_text("Open project ↗",exact=True).click()
   expect(page.locator("#title")).to_have_text(p["title"]);
   expect(page.locator("#preview")).to_have_text({"en-US":"Preview","es-ES":"Vista previa","ar-SA":"معاينة"}[language])
   expect(page.locator("#preview-fit")).to_have_text({"en-US":"Fit","es-ES":"Ajustar","ar-SA":"ملاءمة"}[language])
   expect(page.locator("html")).to_have_attribute("dir","rtl" if language=="ar-SA" else "ltr")
   expect(page.locator("#frame")).to_be_visible();expect(page.locator("#preview-loading")).to_be_hidden()
   assert page.locator("#frame").get_attribute("sandbox")=="";assert page.frame_locator("#frame").locator("script").count()==0
   heading=page.frame_locator("#frame").locator("h1").first
   expect(heading).to_be_visible();assert heading.inner_text().strip()
   assert page.locator("#frame").bounding_box()["height"]>170
   page.screenshot(path=f"/tmp/{capture_prefix}-preview-{language}-{w}.png")
   page.locator("#preview-mobile").click();assert page.locator("#frame").bounding_box()["width"]<=391
   expect(page.locator("#preview-mobile")).to_have_attribute("aria-pressed","true")
   page.locator("#preview-fit").click();expect(page.locator("#preview-fit")).to_have_attribute("aria-pressed","true")
   page.locator("#preview-reload").click();expect(heading).to_be_visible();expect(page.locator("#preview-loading")).to_be_hidden()
   assert page.locator("#file-list button").count()==3
   page.locator("#file-list button[data-file='style.css']").click();expect(page.locator("#receipt")).to_contain_text("style.css")
   page.locator("#copy-artifact-source").click();expect(page.locator("#artifact-feedback")).to_have_text({"en-US":"Copied.","es-ES":"Copiado.","ar-SA":"تم النسخ."}[language])
   assert page.evaluate("navigator.clipboard.readText()")==p["files"]["style.css"]
   page.screenshot(path=f"/tmp/{capture_prefix}-source-{language}-{w}.png")
   page.locator("#receipts").click();expect(page.locator("#receipt-summary")).to_contain_text(m["project_sha256"])
   expect(page.locator("#receipt")).to_contain_text(m["project_sha256"])
   page.screenshot(path=f"/tmp/{capture_prefix}-receipt-{language}-{w}.png")
   with page.expect_download() as dl:page.locator("#download").click()
   with zipfile.ZipFile(dl.value.path()) as z:
    for name in p["files"]:assert z.read(name)==p["files"][name].encode()
   page.locator("#workspace-home").click();expect(page.locator("#work-list")).to_contain_text(p["title"])
   assert page.evaluate("document.documentElement.scrollWidth<=innerWidth");assert not errors,errors
   assert all(u.startswith(origin+"/") for u in requests),requests
   context.close();print("PASS",language,w,"actual inert preview, fit/phone/reload, exact file copy/download, structured receipt, work shelf, no overflow or network")
  browser.close()
 srv.shutdown();srv.server_close()
