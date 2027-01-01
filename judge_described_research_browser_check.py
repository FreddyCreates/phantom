"""Real local HTTP + scholarly parser with injected public-source fixtures."""
import os,tempfile,threading,urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,server
from phantom import scholarly
from test_judge_described_research import TOPICS
def open_voice_options(page):
 if page.locator("#composer-tools").is_hidden():page.locator("#composer-plus").click()
 if page.locator("#voice-options").get_attribute("open") is None:page.locator("#voice-options summary").click()
with tempfile.TemporaryDirectory() as tmp:
 calls=[]
 def fetch(url):
  u=urllib.parse.urlsplit(url);q=urllib.parse.parse_qs(u.query)
  if u.netloc=="api.crossref.org":
   topic=q["query.bibliographic"][0];calls.append((u.netloc,topic))
   return {"message":{"items":[{"DOI":"10.1234/"+str(TOPICS.index(topic)+1),"title":[topic+" primary fixture"],"author":[{"family":"Example"}],"published":{"date-parts":[[2026]]}}]}}
  if u.netloc=="www.ebi.ac.uk":
   topic=q["query"][0];calls.append((u.netloc,topic))
   return {"resultList":{"result":[{"id":str(100+TOPICS.index(topic)),"source":"MED","title":topic+" companion fixture","authorString":"Example","pubYear":"2026"}]}}
  raise AssertionError("Unexpected endpoint")
 demo=Demo(Path(tmp)/"judge.sqlite",search=lambda q:scholarly(q,fetch=fetch))
 srv=server(demo,0);threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/tmp/chromium"))
  for w,h,topic in ((390,844,TOPICS[0]),(1280,900,TOPICS[1])):
   page=browser.new_page(viewport={"width":w,"height":h})
   requests=[];errors=[];page.on("request",lambda r:requests.append((r.url,r.method,r.post_data)));page.on("pageerror",lambda e:errors.append(str(e)))
   page.add_init_script("""window.confirm=()=>true;window.SpeechRecognition=class{start(){window.fixtureSpeech=this}stop(){this.onend?.()}abort(){this.onend?.()}emit(text){this.onresult?.({results:[Object.assign([{transcript:text}],{isFinal:true})]})}}""")
   page.goto("http://127.0.0.1:"+str(srv.server_port));expect(page.locator("#provider-status")).to_have_text("Research ready")
   page.locator("#voice-draft").fill("Can you research this for me?")
   expect(page.locator("#voice-draft")).to_have_value("Can you research this for me?");expect(page.locator("#review")).to_be_hidden()
   page.locator("#clear").click()
   if w==390:
    open_voice_options(page);page.locator("#voice").click();page.evaluate("""text=>{window.fixtureSpeech.onspeechstart();window.fixtureSpeech.emit(text);window.fixtureSpeech.onspeechend()}""","Research "+topic);open_voice_options(page);page.locator("#voice").click();page.locator("#review-draft").click()
   else:page.locator("#voice-draft").fill("Research "+topic)
   expect(page.locator("#consent-text")).to_have_text("Search this public topic")
   expect(page.locator("#voice-draft")).to_have_value("Research "+topic);expect(page.locator("#run")).to_be_enabled()
   assert not [r for r in requests if r[1]!="GET"]
   page.locator("#run").click()
   page.get_by_text("Open research ↗",exact=True).wait_for(timeout=12000);page.get_by_text("Open research ↗",exact=True).click()
   expect(page.locator("#document")).to_contain_text(topic+" primary fixture")
   expect(page.locator("#label")).to_contain_text("2 public sources")
   page.locator("#receipts").click();expect(page.locator("#receipt")).to_contain_text("sha256")
   with page.expect_download() as dl:page.locator("#download").click()
   assert topic in Path(dl.value.path()).read_text()
   page.locator("#provider-status").evaluate("(e)=>e.textContent='Fixture demo'");page.screenshot(path=f"/tmp/phantom-described-research-{w}.png")
   page.reload();page.get_by_text("Research "+topic,exact=True).wait_for(timeout=12000)
   page.get_by_text("Open research ↗",exact=True).click();expect(page.locator("#document")).to_contain_text(topic+" primary fixture")
   assert len([r for r in requests if r[0].endswith("/api/research")])==1
   assert not [r for r in requests if r[0].endswith("/api/run") or r[0].endswith("/api/chat")]
   assert not errors,errors;assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
   page.close();print("PASS",w,"distinct typed/voice topic, real parser, explicit consent, Markdown receipt/export, reload")
  browser.close()
 assert calls==[(provider,topic) for topic in TOPICS for provider in ("api.crossref.org","www.ebi.ac.uk")]
 srv.shutdown();srv.server_close()
