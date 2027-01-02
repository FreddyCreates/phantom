"""Existing native HTTP + source revision; Node runs the actual browser intent module."""
import hashlib,io,json,subprocess,tempfile,time,unittest,zipfile
from pathlib import Path
from judge import Demo
from judge_muse import validate_response
from test_judge_muse import raw
from test_judge_admission import LocalHttp
from test_judge_project_revisions import SINGLE
from project_artifact import canonical
def interpret(phrase,context=None,design=None):
    script="""const fs=require('fs'),u=require('./judge-voice-workspace.js');const x=JSON.parse(fs.readFileSync(0,'utf8'));const out=x.context?u.projectIntent(x.phrase,x.context):u.buildRequest(x.phrase);console.log(JSON.stringify({intent:out,draft:x.design?u.draftProjectChange(x.design,out):null}));"""
    proc=subprocess.run(["node","-e",script],cwd=Path(__file__).parent,input=json.dumps({"phrase":phrase,"context":context,"design":design}),text=True,capture_output=True,check=True)
    return json.loads(proc.stdout)
class NaturalProjectWorkflow(unittest.TestCase):
    def test_user_words_build_open_edit_save_reopen_actual_source(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/"judge.sqlite";calls=[]
            def model(m):
                calls.append(m);return validate_response(raw(canonical(SINGLE)),described=True)
            d=Demo(path,chat_model=model);http=LocalHttp(d)
            try:
                a=http.guest();b=http.guest();sid=a.split("=")[1];tid=http.request("/api/threads",{},a)[3]["thread_id"]
                phrase="Build me a website for a fictional bicycle repair shop"
                reviewed=interpret(phrase)["intent"];self.assertEqual(reviewed["mode"],"single")
                self.assertEqual(http.request("/api/build",{"description":reviewed["description"],"thread_id":tid,"consent":True},a)[0],202)
                for _ in range(200):
                    r=http.request("/api/state",cookie=a)[3]["runs"].get("build",{})
                    if r.get("state") in ("complete","unavailable","interrupted"):break
                    time.sleep(.02)
                self.assertEqual(r["state"],"complete",r);result=r["result"];meta=result["project_revision"]
                before=result["project"]["files"]["index.html"];self.assertIn("Ride confidently",before)
                scope=http.request("/api/state",cookie=a)[3]["history_scope"]
                context={"finalized":True,"reviewed":True,"project":{"scope":scope,"thread":tid,"sameThread":True,"version":meta["version"],"sha":meta["source_sha256"],"editable":True,"files":list(result["project"]["files"])}}
                self.assertEqual(interpret("Open index.html",context)["intent"]["value"],"index.html")
                edit=interpret("Change the homepage headline to Repair your bicycle with care",context,result["manifest"]["generation"]["design_spec"])
                self.assertEqual(edit["draft"]["before"],"Ride confidently")
                # No mutation just for recognizing or preparing a voice/text request.
                self.assertEqual(http.request("/api/state",cookie=a)[3]["runs"]["build"]["result"]["project_revision"]["version"],0)
                request={"request_id":"e"*32,"thread_id":tid,"base_version":edit["intent"]["version"],"base_sha256":edit["intent"]["sha"],"design":edit["draft"]["design"],"note":"Update heading","consent":True}
                self.assertEqual(http.request("/api/build/revise",{**request,"consent":False},a)[0],400)
                self.assertIn(http.request("/api/build/revise",request,b)[0],(404,409))
                code,_,_,saved=http.request("/api/build/revise",request,a);self.assertEqual(code,200,saved)
                self.assertTrue(http.request("/api/build/revise",request,a)[3]["replayed"])
                version=saved["revision"];fresh=http.request("/api/state",cookie=a)[3]["runs"]["build"]["result"]
                self.assertNotEqual(fresh["project"]["files"]["index.html"],before)
                self.assertIn("Repair your bicycle with care",fresh["project"]["files"]["index.html"]);self.assertIn("Repair your bicycle with care",fresh["preview"])
                self.assertEqual(http.request("/api/build/revise",{**request,"request_id":"f"*32},a)[0],409)
                rawzip=http.request(version["download"],cookie=a)[3];self.assertEqual(hashlib.sha256(rawzip).hexdigest(),version["zip_sha256"])
                with zipfile.ZipFile(io.BytesIO(rawzip)) as z:self.assertEqual(z.read("index.html").decode(),fresh["project"]["files"]["index.html"])
                self.assertEqual(len(calls),1)
            finally:http.close()
            restored=Demo(path,chat_model=lambda _:self.fail("Model replay not authorized"))
            recovered=restored.state(sid)["runs"]["build"]["result"];self.assertEqual(recovered,fresh)
            self.assertEqual(recovered["project_resume"]["thread_id"],tid)
            self.assertEqual(len(calls),1)
if __name__=="__main__":unittest.main()
