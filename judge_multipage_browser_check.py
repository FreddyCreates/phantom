"""Actual local judge UI and exported multipage site navigation, no provider/network."""
import io,json,os,tempfile,threading,zipfile
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_muse import validate_response
from judge_site_ast import SITE_DEVELOPER
from test_judge_site_ast import SITE,BRIEF
from test_judge_muse import raw
from project_artifact import canonical

def source_server(blob):
 with zipfile.ZipFile(io.BytesIO(blob)) as z:
  paths={name:z.read(name) for name in ("index.html","services.html","about.html","style.css","brand.svg")}
 class Source(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def do_GET(self):
   name="index.html" if self.path=="/" else self.path[1:]
   if name not in paths:self.send_error(404);return
   body=paths[name];self.send_response(200)
   self.send_header("Content-Type","text/html; charset=utf-8" if name.endswith(".html") else "text/css" if name.endswith(".css") else "image/svg+xml")
   self.send_header("Content-Security-Policy","default-src 'none'; style-src 'self'; img-src 'self'; form-action 'none'; base-uri 'none'; script-src 'none'")
   self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
 s=ThreadingHTTPServer(("127.0.0.1",0),Source);threading.Thread(target=s.serve_forever,daemon=True).start();return s

with tempfile.TemporaryDirectory() as t:
 seen=[]
 def muse(messages):seen.append(messages);assert messages[0]["content"]==SITE_DEVELOPER;return validate_response(raw(canonical(SITE)),described=True)
 demo=Demo(Path(t)/"judge.sqlite",chat_model=muse);srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base="http://127.0.0.1:"+str(srv.server_port)
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h in ((390,844),(1280,900)):
   page=browser.new_page(viewport={"width":w,"height":h});errors=[];requests=[]
   page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda r:requests.append((r.url,r.method,r.post_data)))
   page.goto(base);expect(page.locator("#provider-status")).to_have_text("Muse Spark configured")
   page.locator("#voice-draft").fill(BRIEF);page.locator("#review-draft").click()
   expect(page.locator("#site-mode")).to_have_value("multipage");expect(page.locator("#run")).to_be_disabled()
   page.locator("#consent").check();page.locator("#site-mode").select_option("single");expect(page.locator("#run")).to_be_disabled()
   page.locator("#site-mode").select_option("multipage");expect(page.locator("#run")).to_be_disabled()
   assert not [x for x in requests if x[1]!="GET"]
   page.locator("#consent").check();page.locator("#run").click()
   page.get_by_text("Open project ↗",exact=True).wait_for(timeout=15000);page.get_by_text("Open project ↗",exact=True).click()
   expect(page.locator("#site-page")).to_be_visible();assert page.locator("#site-page option").count()==3
   page.frame_locator("#frame").get_by_role("heading",name="Ride with confidence").wait_for()
   assert page.locator("#frame").get_attribute("sandbox")=="";assert page.frame_locator("#frame").locator("a,script,img").count()==0
   page.locator("#site-page").select_option("services.html");page.frame_locator("#frame").get_by_role("heading",name="Care for every ride").wait_for()
   page.locator("#site-page").select_option("about.html");page.frame_locator("#frame").get_by_role("heading",name="A little coastal studio").wait_for()
   page.locator("#provider-status").evaluate("(e)=>e.textContent='Fixture demo'")
   page.screenshot(path=f"/tmp/phantom-multipage-preview-{w}.png")
   page.locator("#file-list [data-file='about.html']").click();expect(page.locator("#receipt")).to_contain_text('href="services.html"')
   page.locator("#receipts").click();expect(page.locator("#receipt")).to_contain_text('phantom-multipage-static/v3')
   with page.expect_download() as dl:page.locator("#download").click()
   blob=Path(dl.value.path()).read_bytes()
   with zipfile.ZipFile(io.BytesIO(blob)) as z:
    assert set(z.namelist())=={"index.html","about.html","services.html","style.css","brand.svg","phantom-manifest.json","REVIEW.txt"}
    manifest=json.loads(z.read("phantom-manifest.json"));assert manifest["deployment"]=="not deployed"
   page.reload();page.get_by_text(BRIEF,exact=True).wait_for(timeout=12000);page.get_by_text("Open project ↗",exact=True).click()
   page.locator("#site-page").select_option("services.html");page.frame_locator("#frame").get_by_role("heading",name="Care for every ride").wait_for()
   assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
   assert len([r for r in requests if r[0].endswith("/api/build")])==1;assert all(r[0].startswith(base+"/") for r in requests)
   assert not errors,errors
   # Open the actual generated site on the existing workspace host. It uses the
   # same session cookie; no public share URL or external deployment.
   with page.context.expect_page() as opened:page.locator("#open-built-site").click()
   hosted=opened.value;expect(hosted).to_have_url(base+"/api/site/index.html")
   hosted.get_by_role("heading",name="Ride with confidence").wait_for()
   hosted.wait_for_function("Array.from(document.images).every(i=>i.naturalWidth>0)")
   hosted.get_by_role("navigation",name="Primary").get_by_role("link",name="Services",exact=True).click()
   expect(hosted).to_have_url(base+"/api/site/services.html");hosted.get_by_role("heading",name="Care for every ride").wait_for()
   hosted.get_by_role("navigation",name="Primary").get_by_role("link",name="About",exact=True).click()
   expect(hosted).to_have_url(base+"/api/site/about.html");hosted.get_by_role("heading",name="A little coastal studio").wait_for()
   hosted.reload();hosted.get_by_role("heading",name="A little coastal studio").wait_for()
   hosted.screenshot(path=f"/tmp/phantom-hosted-site-{w}.png")
   assert hosted.evaluate("document.documentElement.scrollWidth<=innerWidth")
   assert hosted.locator("script").count()==0;hosted.close()
   stranger=browser.new_page(viewport={"width":w,"height":h});r=stranger.goto(base+"/api/site/index.html");assert r.status==401;stranger.close()
   page.close()
   # The actual downloaded site, not the judge's inert preview: navigate through
   # its real relative links and render shared stylesheet + local SVG.
   static=source_server(blob);srcbase="http://127.0.0.1:"+str(static.server_port)
   site=browser.new_page(viewport={"width":w,"height":h});outbound=[];site.on("request",lambda req:outbound.append(req.url))
   site.route("**/*",lambda route:route.continue_() if route.request.url.startswith(srcbase+"/") else route.abort())
   site.goto(srcbase);site.get_by_role("heading",name="Ride with confidence").wait_for()
   site.wait_for_function("Array.from(document.images).every(i=>i.naturalWidth>0)")
   assert site.evaluate("document.documentElement.scrollWidth<=innerWidth")
   site.get_by_role("navigation",name="Primary").get_by_role("link",name="Services",exact=True).click()
   expect(site).to_have_url(srcbase+"/services.html");site.get_by_role("heading",name="Care for every ride").wait_for()
   site.get_by_role("navigation",name="Primary").get_by_role("link",name="About",exact=True).click()
   expect(site).to_have_url(srcbase+"/about.html");site.get_by_role("heading",name="A little coastal studio").wait_for()
   site.screenshot(path=f"/tmp/phantom-multipage-actual-site-{w}.png")
   site.reload();site.get_by_role("heading",name="A little coastal studio").wait_for()
   site.get_by_role("navigation",name="Primary").get_by_role("link",name="Home",exact=True).click();expect(site).to_have_url(srcbase+"/index.html")
   assert site.locator("script").count()==0;assert all(url.startswith(srcbase+"/") for url in outbound)
   site.close();static.shutdown();static.server_close()
   print("PASS",w,"reviewed full-site brief, page preview, actual source/receipt/ZIP, real exported site navigation, responsive local assets, reload")
  browser.close()
 assert len(seen)==2
 srv.shutdown();srv.server_close()
