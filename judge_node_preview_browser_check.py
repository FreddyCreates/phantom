"""Actual workspace download -> local Node preview -> real browser links.
Synthetic model, genuine HTTP/ZIP, Node and Chromium; no external calls.
"""
import os,tempfile,threading,zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_muse import validate_response,SITE_DEVELOPER
from test_judge_muse import raw
from test_judge_task_plan import envelope
from test_judge_site_ast import SITE,BRIEF
from test_judge_node_preview import start,fetch
from project_artifact import canonical
with tempfile.TemporaryDirectory() as tmp:
 calls=[]
 def model(messages):
  calls.append(messages)
  if messages[0]['content']==SITE_DEVELOPER:return validate_response(raw(canonical(SITE)),described=True)
  return validate_response(raw(envelope('I can make a three-page website. Review the project.','build',BRIEF,'multipage')))
 demo=Demo(Path(tmp)/'db',chat_model=model,agent_plans=True);srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{srv.server_port}'
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/tmp/chromium'))
  for w,h in ((390,844),(1280,900)):
   page=browser.new_page(viewport={'width':w,'height':h},is_mobile=w==390,has_touch=w==390,accept_downloads=True);errors=[];requests=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:requests.append((r.method,r.url)))
   page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort())
   page.goto(base);expect(page.locator('#provider-status')).to_have_text('Phantom ready')
   expect(page.locator('#node-preview-kit')).to_be_hidden()
   page.locator('#voice-draft').fill('Could you make a site for my fictional bicycle shop with separate services and about pages?');page.locator('#run').click()
   expect(page.get_by_role('button',name='Start project',exact=True)).to_be_visible(timeout=12000)
   assert not [m for m,u in requests if m=='POST' and u==base+'/api/build'];page.get_by_role('button',name='Start project',exact=True).click()
   expect(page.get_by_text('Your static project is ready to inspect.',exact=True)).to_be_visible(timeout=12000)
   if w==390:page.locator('#mobile-workspace').click()
   expect(page.locator('#node-preview-kit')).to_be_visible()
   before=len(calls);directory=Path(tmp)/f'kit-{w}';directory.mkdir()
   with page.expect_download() as event:page.locator('#node-preview-kit').click()
   assert event.value.suggested_filename=='phantom-node-preview.zip'
   archive=directory/'kit.zip';event.value.save_as(archive)
   assert len(calls)==before
   with zipfile.ZipFile(archive) as z:z.extractall(directory)
   # Other guest cannot download the original owner's kit from Phantom.
   foreign=browser.new_context();assert foreign.request.post(base+'/api/session',headers={'Origin':base},data={}).ok;assert foreign.request.get(base+'/api/node-preview.zip').status==404;foreign.close()
   proc,local=start(directory)
   try:
    viewer=browser.new_page(viewport={'width':w,'height':h},is_mobile=w==390,has_touch=w==390)
    outgoing=[];viewer.on('request',lambda r:outgoing.append(r.url));viewer.route('**/*',lambda r:r.continue_() if r.request.url.startswith(local+'/') else r.abort())
    viewer.goto(local+'/');expect(viewer.get_by_role('heading',name='Ride with confidence')).to_be_visible()
    viewer.get_by_role('link',name='Services',exact=True).first.click();expect(viewer.get_by_role('heading',name='Care for every ride')).to_be_visible();assert viewer.url.endswith('/services.html')
    viewer.get_by_role('link',name='About',exact=True).first.click();expect(viewer.get_by_role('heading',name='A little coastal studio')).to_be_visible()
    assert viewer.evaluate('document.documentElement.scrollWidth<=innerWidth');assert all(x.startswith(local+'/') for x in outgoing)
    viewer.screenshot(path=f'/tmp/phantom-node-local-{w}.png');viewer.close()
   finally:proc.terminate();proc.wait(5);proc.stdout.close();proc.stderr.close()
   page.reload()
   if w==390:page.locator('#mobile-workspace').click()
   expect(page.locator('#node-preview-kit')).to_be_visible(timeout=12000);assert page.request.get(base+'/api/node-preview.zip').ok
   assert len(calls)==before and not errors,errors
   print('PASS',w,'real workspace → exact Node kit download → actual local server linked pages, scope denial, reload without new model',flush=True)
   page.close()
  browser.close()
 srv.shutdown();srv.server_close()
 assert len(calls)==4
