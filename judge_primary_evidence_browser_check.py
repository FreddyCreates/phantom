"""Actual public judge entrypoint/browser, synthetic bounded primary transports only."""
import hashlib,os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_primary_evidence import public_scholarly
from test_judge_primary_evidence import TOPIC,index,xml_fixture,fake_pdf,XMLURL,PDFURL,PRIVATE
with tempfile.TemporaryDirectory() as td:
 calls=[];xml=xml_fixture();pdf=fake_pdf()
 def fetch(url,kind):
  calls.append((url,kind))
  if url==XMLURL:return xml
  if url==PDFURL:return pdf
  raise AssertionError('Unexpected primary endpoint')
 demo=Demo(Path(td)/'judge.sqlite',search=lambda q:public_scholarly(q,index_fetch=index,primary_fetch=fetch));srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base='http://127.0.0.1:'+str(srv.server_port)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/tmp/chromium'))
  for width,height in ((390,844),(1280,900)):
   ctx=browser.new_context(viewport={'width':width,'height':height},has_touch=width==390,accept_downloads=True);p=ctx.new_page();errors=[];reqs=[]
   p.on('pageerror',lambda e:errors.append(str(e)));p.on('request',lambda r:reqs.append((r.method,r.url)));ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort());p.goto(base)
   before=len(calls);p.locator('#voice-draft').fill('Research '+TOPIC);expect(p.locator('#run')).to_be_enabled();assert len(calls)==before and not any(m=='POST' for m,u in reqs)
   p.locator('#run').click();p.get_by_text('Open research ↗',exact=True).wait_for(timeout=15000);p.get_by_text('Open research ↗',exact=True).click()
   for s in ('Primary-paper reading','2 sources inspected (of 2 attempted)','CC BY 4.0','18 ms','25 requests per second','not attempted: primary-reading cap','Raw source SHA-256'):
    expect(p.locator('#document')).to_contain_text(s)
   assert len(calls)==before+2 and PRIVATE not in p.locator('#document').inner_text()
   got={}
   for sel,k in (('#download-report','md'),('#download-report-pdf','pdf'),('#download','src')):
    with p.expect_download() as d:p.locator(sel).click()
    got[k]=Path(d.value.path()).read_bytes()
   assert got['pdf'].startswith(b'%PDF-') and b'18 ms' in got['md'] and b'18 ms' not in got['src'];assert PRIVATE.encode() not in got['md']
   p.locator('#receipts').click();expect(p.locator('#receipt')).to_contain_text(hashlib.sha256(got['pdf']).hexdigest());expect(p.locator('#receipt')).to_contain_text('"primary_count": 2')
   p.reload();p.get_by_text('Open research ↗',exact=True).first.wait_for(timeout=15000);p.get_by_text('Open research ↗',exact=True).first.click();expect(p.locator('#document')).to_contain_text('Primary-paper reading')
   with p.expect_download() as d:p.locator('#download-report-pdf').click()
   assert Path(d.value.path()).read_bytes()==got['pdf'];assert len(calls)==before+2;assert len([u for m,u in reqs if m=='POST' and u.endswith('/api/research')])==1;assert not [u for _,u in reqs if not u.startswith(base+'/')];assert not errors,errors;assert p.evaluate('document.documentElement.scrollWidth<=innerWidth');ctx.close()
   print('PASS',width,'two real fixture extracts, coverage, provenance, separate source register and report, exact durable PDF/Markdown; no external request',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
