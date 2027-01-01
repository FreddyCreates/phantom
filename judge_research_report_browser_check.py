"""Actual browser -> judge HTTP -> durable report bytes. Injected scholarly fixture only."""
import hashlib,os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from test_judge_research_report import Report,TOPIC
TOPICS={390:TOPIC,1280:"Sleep quality and daylight exposure"}
def fixture(q):
 e=Report().evidence(q)
 if q==TOPICS[1280]:
  e["sources"][0]["title"]="Daylight exposure and circadian rhythm review"
  e["sources"][1]["title"]="Sleep quality in a controlled daylight comparison"
  e["sources"][1]["abstract"]="A controlled trial recorded 24 participants and a synthetic 8% mention. Never reproduce this synthetic sentence verbatim."
  e["sources"][2]["title"]="Daylight duration and sleep observational setting"
  e["sources"][2]["abstract"]="An observational study reported 18 days. This is a synthetic fixture."
 return e
with tempfile.TemporaryDirectory() as tmp:
 calls=[];demo=Demo(Path(tmp)/'judge.sqlite',search=lambda q:(calls.append(q),fixture(q))[1]);srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base='http://127.0.0.1:'+str(srv.server_port)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/tmp/chromium'))
  for w,h in ((390,844),(1280,900)):
   ctx=browser.new_context(viewport={'width':w,'height':h},has_touch=w==390,accept_downloads=True);page=ctx.new_page();errors=[];requests=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:requests.append((r.method,r.url)))
   ctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith(base+'/') else route.abort());page.goto(base)
   topic=TOPICS[w];page.locator('#voice-draft').fill('Research '+topic);expect(page.locator('#run')).to_be_enabled();assert not [x for x in requests if x[0]=='POST'];page.locator('#run').click();page.locator('.work-link').get_by_text('Open research',exact=False).wait_for(timeout=12000);page.locator('.work-link').get_by_text('Open research',exact=False).click();expect(page.locator('#document')).to_contain_text('Research question branches');expect(page.locator('#document')).to_contain_text('42 sites' if w==390 else '24 participants');expect(page.locator('#document')).to_contain_text('12%' if w==390 else '8%');expect(page.locator('#document')).to_contain_text(topic);expect(page.locator('#document')).not_to_contain_text('Never reproduce this synthetic sentence verbatim.');expect(page.locator('#research-downloads')).to_be_visible()
   downloads={}
   for element,key in [('#download-report','md'),('#download-report-pdf','pdf'),('#download','sources')]:
    with page.expect_download() as event:page.locator(element).click()
    raw=Path(event.value.path()).read_bytes();downloads[key]=raw
   assert downloads['pdf'].startswith(b'%PDF-') and b'Research brief:' in downloads['md'] and b'Research source register' in downloads['sources'];assert b'Never reproduce' not in downloads['md'];assert downloads['md']!=downloads['sources']
   page.screenshot(path=f'/tmp/phantom-final-report-{w}.png');page.locator('#source').click();expect(page.locator('#receipt')).to_contain_text('Research source register');page.locator('#receipts').click();expect(page.locator('#receipt')).to_contain_text(hashlib.sha256(downloads['pdf']).hexdigest());expect(page.locator('#receipt')).to_contain_text(hashlib.sha256(downloads['md']).hexdigest());page.reload();page.locator('.work-link').get_by_text('Open research',exact=False).wait_for(timeout=12000);page.locator('.work-link').get_by_text('Open research',exact=False).click()
   with page.expect_download() as event:page.locator('#download-report-pdf').click()
   assert Path(event.value.path()).read_bytes()==downloads['pdf'];assert [m for m,u in requests if m=='POST' and u.endswith('/api/research')]==['POST'];assert not [u for m,u in requests if not u.startswith(base+'/')];assert not errors,errors;assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');ctx.close();print('PASS',w,'actual report preview, exact Markdown and PDF exports, separate source register, receipt, durable reload, one admission; no external requests',flush=True)
  browser.close()
 assert calls==[TOPICS[390],TOPICS[1280]];srv.shutdown();srv.server_close()
