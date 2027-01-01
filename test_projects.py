import unittest,tempfile,json,io,zipfile,threading
from pathlib import Path
from phantom import Desk
from project_artifact import validate_project,manifest,archive,make_preview,InvalidProject

def project():
    return {"title":"Habit dashboard","summary":"A local habit workspace prototype.","files":{"index.html":'<!doctype html><html><head><link rel="stylesheet" href="style.css"></head><body><main id="dashboard"><h1>Daily focus</h1><div class="tile">Finish a paper</div><button id="done">Done</button></main><script src="app.js"></script></body></html>',"style.css":"body { background: #edeef5; color: #112233; } .tile { padding: 20px; background: #fff; }","app.js":"document.querySelector('#done').onclick = () => document.querySelector('.tile').textContent='Complete';"}}
class ProjectTest(unittest.TestCase):
    def test_schema_exact(self):
        for bad in ("{}","{\"title\":\"a\",\"title\":\"b\"}","[1]"):
            with self.assertRaises(InvalidProject):validate_project(bad)
        p=project();p["files"]["../other.js"]="x"
        with self.assertRaises(InvalidProject):validate_project(json.dumps(p))
        p=project();p["files"]["style.css"]="a { background:url('https://example.invalid'); }"
        with self.assertRaises(InvalidProject):validate_project(json.dumps(p))
        p=project();p["files"]["app.js"]="x"*10001
        with self.assertRaises(InvalidProject):validate_project(json.dumps(p))
    def test_manifest_archive_preview(self):
        p=validate_project(json.dumps(project()));m=manifest(p)
        assert archive(p)==archive(p)
        with zipfile.ZipFile(io.BytesIO(archive(p))) as z:
            self.assertEqual(set(z.namelist()),{"index.html","style.css","app.js","phantom-manifest.json","REVIEW.txt"})
            self.assertEqual(json.loads(z.read("phantom-manifest.json")),m)
            for name,src in p["files"].items():self.assertEqual(z.read(name),src.encode())
        p["files"]["index.html"]='<html><body><main class="tile" onclick="alert(1)">Safe <button formaction="/bad">Action</button><iframe src="/bad"></iframe><script>alert(1)</script><img src="/bad"><a href="/bad">Link</a><form>Form body</form><meta http-equiv="refresh" content="0;url=/bad"></main></body></html>'
        preview=make_preview(p)
        self.assertIn("Safe",preview);self.assertIn("<button disabled>",preview)
        for forbidden in ("onclick","formaction","<iframe","<script","<img","<a ","<form","http-equiv=\"refresh\"","/bad"):self.assertNotIn(forbidden,preview)
        self.assertIn("default-src 'none'",preview)
    def test_atomic_durable_and_context(self):
        with tempfile.TemporaryDirectory() as d:
            seen=[]
            def model(mode,messages,memory,source):
                seen.append((mode,memory));return json.dumps(project()),"fixture",{"route":"fixture","reported_cost_usd":"0"}
            path=Path(d)/"state.sqlite";desk=Desk(path,model)
            desk.local("memory","Private data","b"*32);desk.accept("a"*32,"build","Make a dashboard")
            self.assertTrue(desk.step());self.assertEqual(seen,[("build",[])])
            reopened=Desk(path,model);reopened.restart();self.assertFalse(reopened.step())
            self.assertEqual(reopened.state()["projects"][0]["project_sha256"],manifest(project())["project_sha256"])
            self.assertIn("not execute",reopened.state()["jobs"][0]["answer"])
            self.assertEqual(reopened.state()["jobs"][0]["model_receipt"]["route"],"fixture")
            reopened.accept("a"*32,"build","Make a dashboard");self.assertFalse(reopened.step())
            reopened.accept("c"*32,"build","Bad",memory_ids=["b"*32]);reopened.model=lambda *a:("{}", "fixture")
            reopened.step();self.assertEqual(len(reopened.state()["projects"]),1);self.assertEqual(reopened.state()["jobs"][-1]["state"],"failed")
    def test_cancel_during_build_never_publishes(self):
        with tempfile.TemporaryDirectory() as d:
            begun=threading.Event();release=threading.Event()
            def model(*args):
                begun.set();release.wait(4);return json.dumps(project()),"fixture"
            desk=Desk(Path(d)/"state.sqlite",model);desk.accept("a"*32,"build","Build")
            t=threading.Thread(target=desk.step);t.start();self.assertTrue(begun.wait(3));desk.cancel("a"*32);release.set();t.join(4)
            self.assertEqual(desk.state()["jobs"][0]["state"],"cancelled");self.assertFalse(desk.state()["projects"])
if __name__=="__main__":unittest.main()
