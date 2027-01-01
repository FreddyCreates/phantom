"""Actual local Chromium search/reopen workflow, synthetic previously admitted work."""
import os,time,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from judge import Demo,PREPARED
from project_artifact import canonical
from test_judge_research_report import Report
from test_judge_admission import LocalHttp
with tempfile.TemporaryDirectory() as tmp:
 calls=[]
 def model(*_):calls.append("build");return canonical(PREPARED),"fixture-model",{"route":"openrouter/free","reported_cost_usd":"0"}
 def search(q):calls.append(q);return Report().evidence(q)
 d=Demo(Path(tmp)/"judge.sqlite",search=search,model=model);h=LocalHttp(d)
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox"])
   for w,height in ((390,844),(1280,900)):
    a=h.guest();tid=h.request("/api/threads",{},a)[3]["thread_id"];uid=h.request("/api/threads",{},a)[3]["thread_id"]
    assert h.request("/api/research",{"topic":"Coastal research","consent":True,"thread_id":tid},a)[0]==202
    assert h.request("/api/run",{"kind":"build","consent":True,"thread_id":uid},a)[0]==202
    deadline=time.monotonic()+12
    while time.monotonic()<deadline:
     state=h.request("/api/state",cookie=a)[3]
     if all(state["runs"].get(k,{}).get("state")=="complete" for k in ("research","build")):break
     time.sleep(.04)
    else:raise AssertionError("fixture work unavailable")
    page=browser.new_page(viewport={"width":w,"height":height});page.context.add_cookies([{"name":"phantom_demo","value":a.split("=")[1],"url":h.base,"httpOnly":True,"sameSite":"Strict"}]);requests=[];errors=[]
    page.on("request",lambda req:requests.append((req.method,req.url)));page.on("pageerror",lambda error:errors.append(str(error)))
    page.goto(h.base)
    if w==390:page.locator("#mobile-workspace").click()
    page.locator("#workspace-home").click();page.locator("#work-search").fill("10.1234/source1")
    match=page.locator(".work-search-result").filter(has_text="Saved citation S1")
    expect(match).to_have_count(1);expect(match).to_contain_text(state["runs"]["research"]["result"]["sha256"][:12])
    match.click();expect(page.locator("#receipt")).to_contain_text("10.1234/source1")
    expect(page.locator("#source")).to_have_attribute("aria-pressed","true")
    page.locator("#workspace-home").click();page.locator("#work-search").fill("index.html")
    match=page.locator(".work-search-result").filter(has_text="Saved project file");expect(match).to_have_count(1)
    page.screenshot(path=f"/tmp/phantom-saved-work-search-{w}.png")
    match.click();expect(page.locator("#artifact-path")).to_have_text("index.html");expect(page.locator("#receipt")).to_contain_text("DAILY WORKSPACE")
    page.reload()
    if w==390:page.locator("#mobile-workspace").click()
    page.locator("#workspace-home").click();expect(page.locator("#work-search")).to_have_value("");page.locator("#work-search").fill("index.html")
    match=page.locator(".work-search-result").filter(has_text="Saved project file");expect(match).to_have_count(1)
    assert not [r for r in requests if r[0]=="POST"],requests
    assert not errors,errors;assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.close();print("PASS",w,"saved citation, exact file, reload, zero new admissions")
   browser.close()
  assert len(calls)==4
 finally:h.close()
