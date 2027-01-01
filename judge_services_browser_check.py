"""Exercise external service review only; outbound links are never followed."""
import os,tempfile,threading
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from test_phantom import evidence
EXPECTED={
 'esim':['https://senda.esimlink.io/p/europe-33-areas-4gb-30days-604367','https://senda.esimlink.io/plans'],
 'wallet':['https://senda-main-v2.vercel.app/wallets'],
 'swap':['https://senda-main-v2.vercel.app/wallet'],
 'send':['https://senda-main-v2.vercel.app/payments','https://senda-main-v2.vercel.app/pay']
}
with tempfile.TemporaryDirectory() as tmp:
 srv=server(Demo(Path(tmp)/"judge.sqlite",search=evidence),0)
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h in ((390,844),(1280,900)):
   page=browser.new_page(viewport={"width":w,"height":h})
   requests=[];errors=[];page.on("request",lambda r:requests.append(r));page.on("pageerror",lambda e:errors.append(str(e)))
   base="http://127.0.0.1:"+str(srv.server_port)
   page.route("**/*",lambda route:route.continue_() if route.request.url.startswith(base+"/") else route.abort())
   page.goto(base)
   expect(page.locator("#provider-status")).to_have_text("Public research")
   page.locator("#composer-plus").click();page.locator("#tools-more summary").click();page.locator('[data-tool-target="services"]').click();expect(page.locator("#service-panel")).to_be_visible()
   assert page.locator("[data-handoff]:visible").count()==0
   for service,urls in EXPECTED.items():
    page.locator('[data-service="'+service+'"]').click()
    item=page.locator('[data-handoff="'+service+'"]')
    expect(item).to_be_visible();assert page.locator("[data-handoff]:visible").count()==1
    assert item.locator("a").evaluate_all("(as)=>as.map(a=>a.href)")==urls
    assert item.locator("a").evaluate_all("(as)=>as.every(a=>a.target==='_blank'&&a.rel==='noopener noreferrer')") is True
    assert all(not urlparse(u).query and not urlparse(u).fragment for u in urls)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
   page.locator('[data-service="esim"]').click()
   expect(page.locator('[data-handoff="esim"]')).to_contain_text("$6.21")
   page.screenshot(path=f"/tmp/phantom-services-{w}.png")
   page.locator("#workspace-home").click();page.locator("#sample").click();expect(page.locator("#service-panel")).to_be_hidden();expect(page.locator("#work")).to_be_visible()
   if w==390:page.locator("#mobile-chat").click()
   page.locator("#voice-draft").fill("open swap")
   page.locator("#review-draft").click();expect(page.locator("#review-draft")).to_have_text("Apply")
   expect(page.locator("#service-panel")).to_be_hidden();expect(page.locator("#run")).to_be_disabled()
   page.locator("#review-draft").click();expect(page.locator('[data-handoff="swap"]')).to_be_visible()
   assert not errors,errors
   assert not [r.url for r in requests if not r.url.startswith(base+"/") or r.method!="GET"]
   assert len(page.context.pages)==1
   page.close();print("PASS",w,"services review, exact links, no mutation/network, voice draft Apply, artifact restoration")
  browser.close()
 srv.shutdown();srv.server_close()
