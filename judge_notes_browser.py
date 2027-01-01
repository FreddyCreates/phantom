"""Fixed, offline Notes fixture only. No externally addressable browser surface."""
import base64, hashlib, json, os, signal, subprocess, sys
from pathlib import Path

TITLE = "Workflow recovery — reading plan"
NOTES = "1. Review durable execution and replay.\n2. Compare intent logging and checkpoint recovery.\n3. Record evidence and limitations."
HTML = """<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><style>
body{font:18px system-ui;background:#101a24;color:#dcebe2;padding:28px} main{max-width:760px;margin:auto} small{color:#a8f2c3;letter-spacing:3px} input,textarea{box-sizing:border-box;width:100%;background:#1b2b36;border:1px solid #62827b;color:#edf7ef;border-radius:10px;padding:14px;font:inherit} textarea{height:200px} label{display:block;margin:18px 0 8px} h1{margin:12px 0} footer{color:#a8f2c3;margin-top:20px}</style></head><body><main><small>PHANTOM / OFFLINE NOTES</small><h1>Reading workspace</h1><p>Owned local fixture · no external service</p><label for="title">Title</label><input id="title" autocomplete="off"><label for="notes">Plan</label><textarea id="notes"></textarea><footer>Local draft · no external write</footer></main></body></html>"""

def available():
    path=os.environ.get("PHANTOM_NOTES_CHROMIUM")
    if not path or not Path(path).is_absolute() or not os.access(path,os.X_OK):return False
    import importlib.util
    return importlib.util.find_spec("playwright") is not None

def run():
    if not available():raise RuntimeError("Offline browser runtime unavailable")
    # Only trusted operator-configured executable, fixed local fixture, no user-provided arguments.
    env={"PATH":os.defpath,"PHANTOM_NOTES_CHROMIUM":os.environ["PHANTOM_NOTES_CHROMIUM"],"LANG":"C.UTF-8"}
    proc=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),"--fixture"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env,start_new_session=True)
    try:
        data,_=proc.communicate(timeout=15)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid,signal.SIGKILL);proc.communicate();raise RuntimeError("Offline browser timed out")
    if proc.returncode or len(data)>400000:raise RuntimeError("Offline browser did not complete")
    out=json.loads(data);image=base64.b64decode(out["jpeg"],validate=True)
    if not image.startswith(b"\xff\xd8") or len(image)>250000:raise RuntimeError("Invalid screenshot")
    if out["title"]!=TITLE or out["notes"]!=NOTES:raise RuntimeError("Notes did not read back")
    return {"title":"Offline Notes browser", "content":TITLE+"\n"+NOTES,"jpeg":out["jpeg"],"sha256":hashlib.sha256(image).hexdigest(),"steps":["Opened owned local Notes fixture","Entered fixed title and plan","Read back both fields","Captured actual browser JPEG"],"observed":"local-offline-browser","width":900,"height":600}

def fixture():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ["PHANTOM_NOTES_CHROMIUM"],headless=True,args=["--disable-background-networking"])
        try:
            context=browser.new_context(viewport={"width":900,"height":600},service_workers="block")
            context.route("**/*",lambda route:route.abort())
            page=context.new_page();page.set_default_timeout(3000);page.set_content(HTML)
            page.locator("#title").click();page.keyboard.insert_text(TITLE)
            page.locator("#notes").click();page.keyboard.insert_text(NOTES)
            page.locator("h1").click()
            image=page.screenshot(type="jpeg",quality=75)
            return {"title":page.locator("#title").input_value(),"notes":page.locator("#notes").input_value(),"jpeg":base64.b64encode(image).decode()}
        finally:browser.close()
if __name__=="__main__" and sys.argv==[sys.argv[0],"--fixture"]:
    print(json.dumps(fixture()))
