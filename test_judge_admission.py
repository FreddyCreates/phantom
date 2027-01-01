"""Local multi-client admission and exact-origin regression. No provider requests."""
import concurrent.futures,http.client,json,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
from judge import Demo,server,Rejected,MAX_SESSIONS
from judge_admission import AdmissionRejected,GuestRequestWindow,NEW_GUESTS_PER_WINDOW,origin_authority
from judge_muse import ChatRejected,RESERVE,CAP,MAX_ADMISSIONS,validate_response,BUILD_ID
from judge_muse_voice import validate_response as voice_response,VOICE_RESERVE_MICRO_USD,clip_frames
from test_judge_muse import raw
from test_judge_muse_voice import wav,payload
from project_artifact import canonical
from judge import PREPARED
from test_phantom import evidence

def voice(audio,*,reserved_micro_usd):
    frames=clip_frames(audio);return voice_response(payload(transcript="Synthetic audio",audioDurationMs=(frames*1000+15999)//16000),frames)
def model(messages):
    return validate_response(raw(canonical(PREPARED) if messages[0]["content"].startswith("Return only one strict JSON") else "Synthetic approved answer"))

class LocalHttp:
    def __init__(self,demo,**kw):
        self.srv=server(demo,0,**kw);self.port=self.srv.server_port
        self.base="http://127.0.0.1:"+str(self.port)
        self.thread=threading.Thread(target=self.srv.serve_forever,daemon=True);self.thread.start()
    def close(self):self.srv.shutdown();self.srv.server_close();self.thread.join(timeout=2)
    def request(self,path,body=None,cookie=None,origin=None,host=None,headers=None,raw=None):
        h=dict(headers or {})
        if cookie is not None:h["Cookie"]=cookie
        if host is not None:h["Host"]=host
        post=body is not None or raw is not None
        if post:
            h.setdefault("Content-Type","application/json")
            h.setdefault("Origin",origin if origin is not None else self.base)
        data=raw if raw is not None else json.dumps(body).encode() if post else None
        c=http.client.HTTPConnection("127.0.0.1",self.port,timeout=5)
        try:
            c.request("POST" if post else "GET",path,body=data,headers=h)
            r=c.getresponse();b=r.read();return r.status,r.getheader("Set-Cookie"),r.getheader("Retry-After"),json.loads(b) if b and r.getheader("Content-Type")=="application/json" else b
        finally:c.close()
    def guest(self):
        r=self.request("/api/session",{});assert r[0]==200,r[0];return r[1].split(";",1)[0]

class GuestTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"judge.sqlite";self.now=[1000]
        self.d=Demo(self.path,search=evidence,chat_model=model,voice_model=voice,guest_clock=lambda:self.now[0])
    def tearDown(self):self.tmp.cleanup()
    def test_durable_rolling_guest_churn_race_and_existing_guest_reuse(self):
        h=LocalHttp(self.d)
        try:
            barrier=threading.Barrier(NEW_GUESTS_PER_WINDOW+3)
            def allocate(_):barrier.wait();return h.request("/api/session",{})
            with concurrent.futures.ThreadPoolExecutor(max_workers=NEW_GUESTS_PER_WINDOW+3) as pool:results=list(pool.map(allocate,range(NEW_GUESTS_PER_WINDOW+3)))
            ok=[r for r in results if r[0]==200];denied=[r for r in results if r[0]==429]
            self.assertEqual(len(ok),NEW_GUESTS_PER_WINDOW);self.assertEqual(len(denied),3)
            self.assertTrue(all(r[2]=="60" for r in denied))
            cookie=ok[0][1].split(";")[0]
            self.assertEqual(h.request("/api/session",{},cookie)[1].split(";")[0],cookie)
            self.assertEqual(h.request("/api/state",cookie=cookie)[0],200)
            with self.d.db() as d:self.assertEqual(d.execute("SELECT count(*) FROM sessions").fetchone()[0],NEW_GUESTS_PER_WINDOW)
        finally:h.close()
        reopened=Demo(self.path,search=evidence,chat_model=model,guest_clock=lambda:self.now[0])
        with self.assertRaises(AdmissionRejected):reopened.session()
        self.now[0]-=1
        with self.assertRaises(AdmissionRejected):reopened.session()
        self.now[0]=1061;reopened.session()
        with reopened.db() as d:self.assertEqual(d.execute("SELECT count(*) FROM sessions").fetchone()[0],NEW_GUESTS_PER_WINDOW+1)
    def test_exact_origin_cookie_and_no_owner_route(self):
        h=LocalHttp(self.d)
        try:
            self.assertEqual(h.request("/api/session",{},host="untrusted.invalid")[0],403)
            self.assertEqual(h.request("/api/session",{},origin="https://untrusted.invalid")[0],403)
            self.assertEqual(h.request("/api/session",{},headers={"Sec-Fetch-Site":"cross-site"})[0],403)
            self.assertEqual(h.request("/api/session",raw=b'{"x":1,"x":2}')[0],400)
            a=h.guest();b=h.guest()
            self.assertEqual(h.request("/api/session",{},cookie=a+"; phantom_demo=bad")[0],401)
            self.assertEqual(h.request("/api/state",cookie=a+"; "+b)[0],401)
            self.assertEqual(h.request("/api/state",cookie=a,headers={"Origin":"https://untrusted.invalid"})[0],403)
            self.assertEqual(h.request("/api/state",cookie=a,headers={"Sec-Fetch-Site":"same-site"})[0],403)
            self.assertEqual(h.request("/api/state",cookie=a)[3]["identity"],{"kind":"guest","account_authenticated":False,"owner_authority":False})
            self.assertEqual(h.request("/api/account",{})[0],404)
            self.assertEqual(h.request("/api/browser.jpg",cookie=b)[0],404)
            self.assertEqual(h.request("/api/build.zip",cookie=b)[0],404)
            self.assertEqual(h.request("/api/session",{},headers={"X-Forwarded-For":"192.0.2.7","X-Forwarded-Host":"untrusted.invalid"})[0],200)
            with self.d.db() as d:
                self.assertEqual([r["name"] for r in d.execute("PRAGMA table_info(sessions)")],["id","created"])
                self.assertEqual(d.execute("SELECT count(*) FROM sessions").fetchone()[0],3)
        finally:h.close()
    def test_reviewed_https_ingress_contract_no_forwarded_header_trust(self):
        for bad in ("http://fixture.invalid","https://fixture.invalid/path","https://fixture.invalid:9443","https://user@fixture.invalid","https://Fixture.invalid"):
            with self.assertRaises(ValueError):origin_authority(bad)
        with self.assertRaises(ValueError):server(self.d,0,bind="0.0.0.0",secure=False)
        with self.assertRaises(ValueError):server(self.d,0,bind="0.0.0.0",secure=True)
        # Internal loopback test substitutes the reviewed public Host/Origin; does not bind publicly.
        h=LocalHttp(self.d,secure=True,public_origin="https://fixture.invalid")
        try:
            self.assertEqual(h.request("/api/session",{},origin="https://fixture.invalid",headers={"X-Forwarded-Host":"fixture.invalid"})[0],403)
            self.assertEqual(h.request("/api/session",{},host="fixture.invalid",origin="http://fixture.invalid")[0],403)
            r=h.request("/api/session",{},host="fixture.invalid",origin="https://fixture.invalid")
            self.assertEqual(r[0],200);self.assertIn("Secure",r[1]);self.assertIn("HttpOnly",r[1]);self.assertIn("SameSite=Strict",r[1])
        finally:h.close()
    def test_session_scoped_read_write_backpressure_no_ip_key(self):
        t=[500];window=GuestRequestWindow(reads=2,writes=2,window=60,clock=lambda:t[0])
        h=LocalHttp(self.d,request_window=window)
        try:
            a=h.guest();b=h.guest()
            for _ in range(2):self.assertEqual(h.request("/api/state",cookie=a)[0],200)
            denied=h.request("/api/state",cookie=a,headers={"X-Forwarded-For":"192.0.2.3"})
            self.assertEqual((denied[0],denied[2]),(429,"60"))
            self.assertEqual(h.request("/api/state",cookie=b)[0],200)
            for _ in range(2):self.assertEqual(h.request("/api/session",{},cookie=a)[0],200)
            self.assertEqual(h.request("/api/session",{},cookie=a)[0],429)
            t[0]+=61;self.assertEqual(h.request("/api/state",cookie=a)[0],200)
            self.assertTrue(all(len(k[0])==64 and k[1] in ("read","write") for k in window.entries))
        finally:h.close()
    def test_multi_client_cross_lane_atomic_admission(self):
        a=self.d.session();b=self.d.session();start=threading.Barrier(3);out=[]
        def one(kind):
            start.wait()
            try:
                if kind=="chat":self.d.chat.admit(a,"a"*32,"Synthetic chat",False)
                elif kind=="build":self.d.submit(a,"build")
                else:self.d.voice.transcribe(a,"b"*32,wav())
                return kind,True
            except (ChatRejected,Rejected) as e:return kind,e.status
        # Hold worker lock until all admissions attempted. Voice waits only if it won.
        self.d.lock.acquire()
        pool=concurrent.futures.ThreadPoolExecutor(max_workers=3)
        try:
            jobs=[pool.submit(one,k) for k in ("chat","build","voice")]
            for _ in range(100):
                with self.d.db() as d:
                    if self.d.chat.count(d)[0]==1 and sum(f.done() for f in jobs)>=2:break
                time.sleep(.02)
            with self.d.db() as d:self.assertEqual(self.d.chat.count(d)[0],1)
            self.assertTrue(self.d.chat.admit(b,"c"*32,"Other guest",False))
        finally:self.d.lock.release()
        results=[x.result(timeout=5) for x in jobs];pool.shutdown()
        self.assertEqual(sum(v is True for _,v in results),1);self.assertEqual(sum(v==409 for _,v in results),2)
        # Complete a queued chat if it won; build/voice have their own worker.
        if ("chat",True) in results:self.d.chat.run(a,"a"*32)
        self.d.chat.run(b,"c"*32)
        for _ in range(100):
            with self.d.db() as d:
                if not self.d.chat.quota(d,a)["model_in_flight"]:break
            time.sleep(.02)
        with self.d.db() as d:
            n,spent=self.d.chat.count(d);self.assertEqual(n,2);self.assertLessEqual(spent,CAP)
        self.assertEqual(len(self.d.state(b)["chat_turns"]),1)
        self.assertNotIn("Other guest",json.dumps(self.d.state(a)))
    def test_full_original_lane_allowances_and_global_queue(self):
        a=self.d.session();b=self.d.session()
        self.assertEqual((CAP,RESERVE,MAX_ADMISSIONS),(5_000_000,20_000,250))
        with patch("judge_muse.MAX_IN_FLIGHT_MODELS",1):
            self.d.chat.admit(a,"e"*32,"Queued",False)
            with self.assertRaises(ChatRejected) as e:self.d.chat.admit(b,"f"*32,"Blocked queue",False)
            self.assertEqual(e.exception.status,429)
            self.assertFalse(self.d.state(b)["chat_available"])
            self.d.chat.run(a,"e"*32)
        for i in range(4):
            rid=str(i)*32;self.d.chat.admit(a,rid,"Chat "+str(i),False);self.d.chat.run(a,rid)
        self.assertEqual(self.d.state(a)["chat_remaining"],0)
        self.assertFalse(self.d.state(a)["chat_available"])
        self.assertTrue(self.d.state(a)["build_available"])
        self.d.submit(a,"build")
        for _ in range(100):
            if self.d.state(a)["runs"]["build"]["state"] in ("complete","unavailable"):break
            time.sleep(.02)
        self.assertEqual(self.d.state(a)["runs"]["build"]["state"],"complete")
        for i in range(2):self.d.voice.transcribe(a,("b" if i==0 else "c")*32,wav())
        state=self.d.state(a)
        self.assertEqual(state["guest_model_quota"],{"model_admissions_remaining":0,"model_hold_remaining_micro_usd":0,"model_in_flight":False})
        with self.d.db() as d:
            n,spent=self.d.chat.count(d);self.assertEqual(n,8);self.assertLessEqual(spent,124000)
        self.assertTrue(self.d.state(b)["chat_available"])
        # No new model quota or receipt on restart.
        reopened=Demo(self.path,chat_model=model,voice_model=voice,guest_clock=lambda:self.now[0])
        self.assertEqual(reopened.state(a)["guest_model_quota"],state["guest_model_quota"])

if __name__=="__main__":unittest.main()
