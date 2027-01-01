"""Actual judge UI→HTTP→existing durable meter→exact report; synthetic provider only."""
import hashlib,json,os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from test_judge_grounded_synthesis import evidence,TOPIC,PLAN
from judge_muse import validate_response
from test_judge_muse import raw
with tempfile.TemporaryDirectory() as td:
 searches=[];model_calls=[]
 def model(messages):model_calls.append(messages);return validate_response(raw(PLAN))
 demo=Demo(Path(td)/'judge.sqlite',search=lambda q:(searches.append(q),evidence(q))[1],chat_model=model);srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base='http://127.0.0.1:'+str(srv.server_port)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/tmp/chromium'))
  for w,h in ((390,844),(1280,900)):
   ctx=browser.new_context(viewport={'width':w,'height':h},has_touch=w==390,accept_downloads=True);page=ctx.new_page();errors=[];reqs=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:reqs.append((r.method,r.url)));ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort());page.goto(base)
   count=len(model_calls);page.locator('#voice-draft').fill('Research '+TOPIC);expect(page.locator('#run')).to_be_enabled();assert not [r for r in reqs if r[0]=='POST'];page.locator('#run').click();page.get_by_text('Open research ↗',exact=True).wait_for(timeout=12000);page.get_by_text('Open research ↗',exact=True).click();expect(page.locator('#document')).to_contain_text('Source-reported evidence');expect(page.locator('#document')).to_contain_text('The Solana consensus protocol was evaluated');expect(page.locator('#synthesis-submit')).to_be_visible();expect(page.locator('#synthesis-submit')).to_be_disabled();assert len(model_calls)==count
   page.locator('#synthesis-consent').check();expect(page.locator('#synthesis-submit')).to_be_enabled();page.locator('#synthesis-submit').click();expect(page.locator('#synthesis-exports')).to_be_visible(timeout=12000);expect(page.locator('#document')).to_contain_text('Grounded evidence synthesis');expect(page.locator('#document')).to_contain_text('Protocol, mechanism and implementation');assert len(model_calls)==count+1
   # Exact two cited excerpts and no uncited model-generated text; original brief remains selectable.
   expect(page.locator('#document')).to_contain_text('[S2]');expect(page.locator('#document')).to_contain_text('[S3]');page.locator('#show-evidence-brief').click();expect(page.locator('#document')).to_contain_text('Source-reported evidence');page.locator('#show-synthesis').click();expect(page.locator('#document')).to_contain_text('Grounded evidence synthesis');
   downloads={}
   for selector,key in [('#download-synthesis','md'),('#download-synthesis-pdf','pdf'),('#download-report','original')]:
    with page.expect_download() as event:page.locator(selector).click()
    downloads[key]=Path(event.value.path()).read_bytes()
   assert downloads['pdf'].startswith(b'%PDF-') and b'Grounded evidence synthesis' in downloads['md'] and downloads['md']!=downloads['original'];assert b'This is synthetic test evidence, not a publication.' not in downloads['md'];page.locator('#receipts').click();expect(page.locator('#receipt')).to_contain_text(hashlib.sha256(downloads['pdf']).hexdigest());page.reload();page.get_by_text('Open research ↗',exact=True).first.wait_for(timeout=12000);page.get_by_text('Open research ↗',exact=True).first.click();expect(page.locator('#synthesis-exports')).to_be_visible();assert len(model_calls)==count+1
   with page.expect_download() as event:page.locator('#download-synthesis-pdf').click()
   assert Path(event.value.path()).read_bytes()==downloads['pdf'];assert len([r for r in reqs if r[0]=='POST' and r[1].endswith('/api/research-synthesis')])==1;assert not [u for m,u in reqs if not u.startswith(base+'/')];assert not errors,errors;assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');ctx.close();print('PASS',w,'original brief, explicit one-turn synthesis, cited source grouping, separate exact PDF/MD, durable reload/no repeat; zero external calls',flush=True)
  browser.close()
 assert searches==[TOPIC,TOPIC] and len(model_calls)==2;srv.shutdown();srv.server_close()
