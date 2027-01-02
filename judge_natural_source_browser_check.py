"""Native local browser fixture. All source/model data injected; no external calls."""
import json,os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from judge_public_web import make_receipt
from judge_muse import validate_response
from test_judge_muse import raw
from test_judge_natural_source import HTML,QUESTION,URL
EXE=os.environ.get('CHROMIUM_PATH','/tmp/chromium')
with tempfile.TemporaryDirectory() as tmp:
 seen=[]
 def model(messages):
  seen.append(messages)
  return validate_response(raw('The saved source discusses markets and payments.'))
 def source(s):
  assert s=='senda'
  return make_receipt(s,{'status':200,'content_type':'text/html','raw':HTML},123)
 d=Demo(Path(tmp)/'judge.sqlite',web_fetch=source,chat_model=model)
 srv=server(d,0);threading.Thread(target=srv.serve_forever,daemon=True).start();root='http://127.0.0.1:'+str(srv.server_port)
 try:
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=EXE)
   for width,height in [(390,844),(1280,900)]:
    ctx=b.new_context(viewport={'width':width,'height':height},is_mobile=width==390,has_touch=width==390)
    ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(root+'/') else r.abort())
    page=ctx.new_page();posts=[];errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:posts.append((r.url,r.post_data_json)) if r.method=='POST' else None)
    page.goto(root);page.locator('#voice-draft').fill(QUESTION);expect(page.locator('#description')).to_have_text(URL)
    expect(page.locator('#run')).to_be_enabled();assert not posts
    page.locator('#run').click();ask=page.get_by_role('button',name='Ask about this source');expect(ask).to_be_visible(timeout=12000)
    assert len([x for x in posts if x[0].endswith('/api/web')])==1 and not [x for x in posts if x[0].endswith('/api/chat')]
    page.reload();expect(ask).to_be_visible(timeout=10000);ask.click();expect(page.locator('#voice-draft')).to_have_value(QUESTION)
    expect(page.locator('#voice-status')).to_contain_text('Saved source attached');expect(page.locator('#run')).to_be_enabled()
    page.locator('#run').click();expect(page.get_by_text('The saved source discusses markets and payments.',exact=True)).to_be_visible(timeout=10000)
    payload=[x[1] for x in posts if x[0].endswith('/api/chat')];assert len(payload)==1 and payload[0]['text']==QUESTION and len(payload[0]['source_sha256'])==64
    assert json.loads(seen[-1][-1]['content'])['question']==QUESTION
    expect(page.get_by_text('Source used: '+URL,exact=False)).to_be_visible();assert not errors,errors
    ctx.close();print('PASS',width,'explicit natural URL→saved source→reviewed conversation')
   b.close()
 finally:srv.shutdown();srv.server_close()
