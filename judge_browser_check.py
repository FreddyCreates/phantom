"""Synthetic Chromium judge-room flow; no external service calls."""
import tempfile,threading,os
from pathlib import Path
from playwright.sync_api import sync_playwright
from judge import Demo,server
from test_phantom import evidence
with tempfile.TemporaryDirectory() as tmp:
 demo=Demo(Path(tmp)/"judge.sqlite",search=evidence)
 srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox"])
  for w,h in ((390,844),(1280,900)):
   page=browser.new_page(viewport={"width":w,"height":h})
   errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
   page.goto("http://127.0.0.1:"+str(srv.server_port))
   page.frame_locator("#frame").get_by_text("Focus on what matters.").wait_for()
   assert "Prepared sample" in page.locator("#label").inner_text()
   assert page.locator("#frame").get_attribute("sandbox")==""
   assert page.frame_locator("#frame").locator("script").count()==0
   page.screenshot(path=f"/tmp/phantom-judge-fixture-{w}.png",full_page=True)
   with page.expect_download() as dl:page.locator("#download").click()
   assert dl.value.suggested_filename=="prepared-project.zip"
   page.locator("#start").click();page.locator("#consent").check();page.locator("#run").click()
   page.get_by_text("Completed. Open the workspace to inspect the actual result.").wait_for(timeout=10000)
   page.locator("#live").click();assert "Live source retrieval" in page.locator("#label").inner_text()
   assert "SHA-256" in page.locator("#receipt").inner_text()
   with page.expect_download() as dl:page.locator("#download").click()
   assert dl.value.suggested_filename=="phantom-sources.md"
   assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
   assert not errors,errors
   page.close();print("PASS",w,"session, prepared source, inert preview, real HTTP fixture lookup, download, no overflow")
  browser.close()
 srv.shutdown()
