"""Local browser with explicit synthetic model and search fixtures."""
import tempfile, threading, time, socket, os, json, zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from phantom import Desk,serve
from test_phantom import evidence
from test_projects import project
with tempfile.TemporaryDirectory() as d:
    with socket.socket() as sock:sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
    calls=[]
    def model(mode,messages,memory,source):
        calls.append((mode,memory))
        if mode=="build":return json.dumps(project()), "fixture-model"
        return ("## Abstract\nAn original research draft [S1].\n## Limitations\nNo experiment was performed." if mode=="research" else "A useful completed document.", "fixture-model")
    desk=Desk(Path(d)/"phantom.sqlite",model,evidence)
    threading.Thread(target=serve,args=(desk,"fixture-owner",port),daemon=True).start()
    time.sleep(.2)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH", "/usr/bin/chromium"),args=["--no-sandbox"])
        for width,height in [(390,844),(1280,900)]:
            page=browser.new_page(viewport={"width":width,"height":height})
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            page.add_init_script("""window.SpeechRecognition=class {
              start(){window.voiceFixture=this}
              stop(){this.onend?.()}
              abort(){this.onend?.()}
              emit(parts){this.onresult?.({results:parts.map(([text,final])=>Object.assign([{transcript:text}],{isFinal:final}))})}
            }; window.confirm=()=>true;""")
            page.goto(f"http://127.0.0.1:{port}/")
            page.locator("#key").fill("wrong");page.locator("#unlock").click();page.get_by_text("Unlock your Phantom workspace",exact=True).wait_for()
            page.locator("#key").fill("fixture-owner");page.locator("#unlock").click();page.locator("#desk").wait_for()
            page.locator("#prompt").fill("Remember that I care about durable agents");page.locator("#send").click()
            page.get_by_text("I saved this in your memory.").last.wait_for(timeout=8000)
            before=len(desk.state()["jobs"])
            page.locator("#voice").click()
            page.evaluate("""window.voiceFixture.onspeechstart();window.voiceFixture.emit([["Compare",false]]);window.voiceFixture.emit([["Compare replay and",true]]);window.voiceFixture.onspeechend()""")
            page.wait_for_timeout(1600)
            assert page.locator("#voice").inner_text()=="■ Finish voice"
            assert len(desk.state()["jobs"])==before
            page.evaluate("""window.voiceFixture.onspeechstart();window.voiceFixture.emit([["Compare replay and",true],["intent",false]]);window.voiceFixture.emit([["Compare replay and",true],["intent logging.",true]]);window.voiceFixture.onspeechend()""")
            page.locator("#voice").click()
            assert page.locator("#prompt").input_value()=="Compare replay and intent logging."
            assert len(desk.state()["jobs"])==before
            page.locator("#consent").check();page.locator("#send").click()
            page.get_by_text("A useful completed document.",exact=True).last.wait_for(timeout=8000)
            assert len(desk.state()["jobs"])==before+1
            page.locator("#voice").click();page.evaluate("""window.voiceFixture.emit([["Private unsent",false]])""")
            lock_button="#mobile-lock" if width==390 else "#lock"
            page.locator(lock_button).click()
            page.locator("#key").fill("fixture-owner");page.locator("#unlock").click()
            page.locator("#desk").wait_for()
            assert page.locator("#prompt").input_value()==""
            assert len(desk.state()["jobs"])==before+1
            page.locator('[data-mode="research"]').click()
            page.locator("#query").fill("durable agent memory")
            page.locator("#prompt").fill("Write a research paper about persistent agent memory.")
            page.locator("#context-picker summary").first.click();page.locator("#context-options details summary").first.click();page.locator("#context-options input").first.check();page.locator("#consent").check();page.locator("#send").click()
            page.get_by_text("Open finished file →").last.wait_for(timeout=10000)
            page.get_by_text("Open finished file →").last.click()
            page.get_by_text("research-paper.md",exact=True).last.wait_for()
            assert "Source register" in page.locator("#file-content").inner_text()
            with page.expect_download() as dl:page.locator("#download").click()
            assert dl.value.suggested_filename=="research-paper.md"
            page.locator('[data-view="tasks"]').click();page.locator("#task-input").fill("Review evidence");page.locator("#add-task").click()
            page.get_by_text("○ Review evidence").last.wait_for()
            page.locator('[data-view="home"]').click()
            page.locator('[data-mode="build"]').click();page.locator("#prompt").fill("Build a habit dashboard")
            page.locator("#consent").check();page.locator("#send").click()
            page.get_by_text("Open project →").last.wait_for(timeout=12000)
            page.get_by_text("Open project →").last.click();page.locator("#project-preview").wait_for()
            frame=page.frame_locator("#project-frame")
            frame.get_by_text("Daily focus").wait_for()
            assert page.locator("#project-frame").get_attribute("sandbox")==""
            assert frame.locator("#done").is_disabled()
            assert frame.locator("script").count()==0
            css=frame.locator("body").evaluate("(e)=>getComputedStyle(e).backgroundColor")
            assert css == "rgb(237, 238, 245)",css
            page.screenshot(path=f"/tmp/phantom-workspace-preview-{width}.png",full_page=True)
            page.locator("#project-source").click();assert "Daily focus" in page.locator("#project-code").inner_text()
            page.get_by_role("button",name="app.js",exact=True).click();assert "onclick" in page.locator("#project-code").inner_text()
            page.locator("#project-receipt").click();assert "not deployed" in page.locator("#project-receipt-panel").inner_text()
            with page.expect_download() as dl:page.locator("#project-zip").click()
            with zipfile.ZipFile(dl.value.path()) as z:assert "phantom-manifest.json" in z.namelist()
            if width==390:page.locator("#workspace-close").click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(path=f"/tmp/phantom-fixture-{width}.png",full_page=True)
            page.reload();page.locator("#key").fill("fixture-owner");page.locator("#unlock").click()
            page.get_by_text("Open finished file →").last.wait_for()
            assert not errors, errors
            page.close()
            print(f"PASS {width}px: private access, voice draft, explicit single send, lock discard, natural memory, research, download, task, reload, no overflow; project preview, source, receipt and verified zip")
        browser.close()
    assert all("I care about durable agents" in memory for mode,memory in calls if mode=="research")
