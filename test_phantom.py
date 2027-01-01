import json,tempfile,unittest,threading
from pathlib import Path
from phantom import Desk,Problem,scholarly,GatewayModel

def evidence(q):
    return {"query":q,"sources":[{"id":"S1","title":"Durable research","authors":"Example","year":"2026","basis":"abstract","url":"https://doi.org/10.1234/example","abstract":"Fixture abstract","provider":"fixture"}],"coverage":[{"provider":"fixture","status":"retrieved","count":1}],"observed":1}
class TestDesk(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.p=Path(self.tmp.name)/"desk.db";self.calls=[];self.searches=[]
        def model(mode,messages,memory,source):
            self.calls.append((mode,messages,memory,source))
            return ("## Abstract\nA proposed method [S1].\n## Limitations\nNot an experiment." if mode=="research" else "A finished original document", "fixture-model")
        def search(q):self.searches.append(q);return evidence(q)
        self.d=Desk(self.p,model,search)
    def tearDown(self):self.tmp.cleanup()
    def test_personal_continuity(self):
        self.d.local("memory","Prefer concise research", "a"*32)
        self.d.local("tasks","Review paper","b"*32)
        self.d.accept("c"*32,"chat","First question")
        self.assertTrue(self.d.step())
        self.d.accept("d"*32,"work","Write the document",memory_ids=["a"*32],history_ids=["c"*32])
        fresh=Desk(self.p,self.d.model,self.d.search);fresh.restart();self.assertTrue(fresh.step())
        self.assertEqual(self.calls[-1][2],["Prefer concise research"])
        self.assertEqual(self.calls[-1][1][0]["content"],"First question")
        self.assertEqual(fresh.state()["files"][0]["name"],"work-product.md")
        fresh.complete_task("b"*32);self.assertEqual(fresh.state()["tasks"][0]["done"],1)
    def test_research_resume(self):
        self.d.accept("a"*32,"research","Write a paper", "durable agents")
        self.d.step();self.assertEqual(self.d.state()["jobs"][0]["state"],"ready")
        reopened=Desk(self.p,self.d.model,self.d.search);reopened.restart();reopened.step()
        self.assertEqual(self.searches,["durable agents"])
        self.assertEqual(len(self.calls),1)
        s=reopened.state();self.assertEqual(s["jobs"][0]["state"],"complete")
        self.assertNotIn("abstract",s["jobs"][0]["sources"]["sources"][0])
        self.assertIn("Source register",s["jobs"][0]["answer"])
        self.assertEqual(s["files"][0]["name"],"research-paper.md")
    def test_source_only_no_model(self):
        d=Desk(self.p,None,self.d.search)
        d.accept("a"*32,"sources","Find relevant sources","durable agents");d.step()
        self.assertEqual(d.state()["files"][0]["name"],"sources.md")
        with self.assertRaises(Problem):d.accept("b"*32,"chat","hello")
    def test_idempotent(self):
        for _ in range(2):self.d.accept("a"*32,"work","write")
        with self.assertRaises(Problem):self.d.accept("a"*32,"work","other")
        self.d.step();self.assertFalse(self.d.step());self.assertEqual(len(self.calls),1)
        self.assertEqual(len(self.d.state()["files"]),1)
    def test_model_interruption(self):
        self.d.accept("a"*32,"work","write")
        with self.d.db() as d:d.execute("UPDATE jobs SET state='generating'")
        self.d.restart();self.assertFalse(self.d.step());self.assertEqual(self.d.state()["jobs"][0]["state"],"interrupted")
    def test_cancel_fences_late_response(self):
        self.d.accept("a"*32,"work","write")
        entered=threading.Event();release=threading.Event()
        def model(*a):entered.set();release.wait(2);return "late answer","fixture-model"
        self.d.model=model;t=threading.Thread(target=self.d.step);t.start();self.assertTrue(entered.wait(2))
        self.d.cancel("a"*32);release.set();t.join()
        self.assertEqual(self.d.state()["jobs"][0]["state"],"cancelled");self.assertEqual(self.d.state()["files"],[])
    def test_unknown_cite_rejected(self):
        self.d.model=lambda *a:("Imaginary [S99]","fixture-model")
        self.d.accept("a"*32,"research","Write a paper","test");self.d.step();self.d.step()
        s=self.d.state();self.assertEqual(s["jobs"][0]["state"],"failed");self.assertEqual(s["files"],[])
        self.assertIsNotNone(s["jobs"][0]["sources"])
    def test_no_sources_no_fiction(self):
        self.d.search=lambda q:{"query":q,"sources":[],"coverage":[]}
        self.d.accept("a"*32,"research","Write a paper","test");self.d.step()
        self.assertEqual(self.d.state()["jobs"][0]["state"],"failed");self.assertFalse(self.calls)
    def test_memory_idempotent(self):
        self.d.local("memory","A","a"*32);self.d.local("memory","A","a"*32)
        with self.assertRaises(Problem):self.d.local("memory","B","a"*32)
        self.assertEqual(len(self.d.state()["memory"]),1)
    def test_search_fixed_origins(self):
        urls=[]
        def fetch(url):
            urls.append(url)
            if url.startswith("https://api.crossref.org/"):return {"message":{"items":[{"DOI":"10.1234/a","title":["A"],"author":[]}]}}
            return {"resultList":{"result":[{"id":"123","source":"MED","title":"B","abstractText":"<p>Evidence</p>","doi":"10.1234/a"}]}}
        result=scholarly("x & https://example.com",fetch)
        self.assertEqual(len(result["sources"]),1);self.assertEqual(result["sources"][0]["basis"],"abstract")
        self.assertEqual(len(urls),2);self.assertNotIn("https://example.com",urls[0])
        self.assertEqual(result["sources"][0]["abstract"],"Evidence")
    def test_gateway_fixed_origin(self):
        for u in ("https://example.com","http://sprite.internal/v1/gateway/github/conn","http://sprite.internal/v1/gateway/openrouter/../foo"):
            with self.assertRaises(Problem):GatewayModel(u)
        GatewayModel("http://sprite.internal/v1/gateway/openrouter/conn_abc")
    def test_context_default_and_frozen_selection(self):
        self.d.local("memory","unrelated sentinel", "a"*32)
        self.d.local("memory","selected note", "b"*32)
        self.d.accept("c"*32,"chat","First question");self.d.step()
        self.d.accept("d"*32,"work","Public work")
        self.d.local("memory","late sentinel", "e"*32)
        self.d.step()
        self.assertEqual(self.calls[-1][2],[])
        self.assertEqual(self.calls[-1][1],[{"role":"user","content":"Public work"}])
        self.d.accept("f"*32,"work","Use chosen context",memory_ids=["b"*32],history_ids=["c"*32])
        self.d.local("memory","new later note","1"*32)
        fresh=Desk(self.p,self.d.model,self.d.search);fresh.restart();fresh.step()
        self.assertEqual(self.calls[-1][2],["selected note"])
        self.assertEqual(self.calls[-1][1][0]["content"],"First question")
        self.assertEqual(len(self.calls[-1][1]),3)
        self.assertNotIn("context_snapshot",fresh.state()["jobs"][-1])
        with self.assertRaises(Problem):self.d.accept("f"*32,"work","Use chosen context",memory_ids=[])
    def test_old_pending_migration_preserves_completed(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"legacy.db"
            with sqlite3.connect(path) as c:
                c.execute("CREATE TABLE jobs(id TEXT PRIMARY KEY, mode TEXT NOT NULL, prompt TEXT NOT NULL, query TEXT, state TEXT NOT NULL, created INTEGER NOT NULL, sources TEXT, answer TEXT, model TEXT, error TEXT)")
                c.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?)",("a"*32,"chat","private question",None,"queued",1,None,None,None,None))
                c.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?)",("b"*32,"chat","old question",None,"complete",1,None,"old answer","old model",None))
            d=Desk(path,self.d.model,self.d.search);d.restart()
            self.assertFalse(d.step());self.assertEqual(d.state()["jobs"][0]["state"],"interrupted")
            self.assertEqual(d.state()["jobs"][1]["answer"],"old answer")
            self.assertFalse(self.calls)
    def test_public_query_required(self):
        with self.assertRaises(Problem):self.d.accept("a"*32,"sources","private prose")
        self.assertEqual(self.searches,[])
    def test_cost_receipt_and_unverified_cost(self):
        from unittest.mock import patch
        model=GatewayModel("http://sprite.internal/v1/gateway/openrouter/conn_fixture")
        raw={"model":"fixture/free","choices":[{"finish_reason":"stop","message":{"content":"answer"}}],"usage":{"cost":0,"total_tokens":5}}
        with patch("phantom.request_json",return_value=raw) as request:
            answer,actual,receipt=model("chat",[],[],None)
            self.assertEqual(receipt["reported_cost_usd"],"0")
            self.assertEqual(receipt["reported_model"],actual)
            self.assertEqual(request.call_args.args[0],"http://sprite.internal/v1/gateway/openrouter/conn_fixture/v1/chat/completions")
            self.assertEqual(request.call_args.args[1]["model"],"openrouter/free")
            self.assertFalse(request.call_args.args[1]["provider"]["allow_fallbacks"])
        for cost in (None,0.01,float("nan"),True):
            raw["usage"]["cost"]=cost
            with patch("phantom.request_json",return_value=raw),self.assertRaises(Problem):model("chat",[],[],None)


class LocalPersonalTests(unittest.TestCase):
    def test_local_commands_and_daily_idempotence(self):
        with tempfile.TemporaryDirectory() as tmp:
            desk=Desk(Path(tmp)/"local.db")
            desk.accept("a"*32,"remember","My preferred language is English")
            desk.accept("b"*32,"task","Read the paper")
            desk.step();desk.step()
            self.assertEqual(desk.state()["memory"][0]["value"],"My preferred language is English")
            first=desk.daily_brief();self.assertEqual(first,desk.daily_brief())
            with desk.db() as conn:
                rows=conn.execute("SELECT * FROM files").fetchall()
                self.assertEqual(len(rows),1)
                self.assertIn("Read the paper",rows[0]["content"])
            with self.assertRaises(Problem):desk.daily_brief("2026-01-01")

class VoiceContractTests(unittest.TestCase):
    def test_voice_scope_and_format(self):
        from phantom import GatewayVoice
        with self.assertRaises(Problem):GatewayVoice("https://api.deepgram.com")
        voice=GatewayVoice("http://sprite.internal/v1/gateway/deepgram/conn_fixture")
        for mime,raw in [("application/json",b'{"url":"https://example.com"}'),("audio/wav",b""),("audio/wav",b"x"*500001)]:
            with self.assertRaises(Problem):voice.transcribe(raw,mime)
        with self.assertRaises(Problem):voice.speak("z"*1801)

if __name__=="__main__":unittest.main()
