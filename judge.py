"""Isolated bounded public Phantom demonstration; no owner service, state or authority."""
import argparse, base64, contextlib, fcntl, hashlib, hmac, json, os, re, secrets, sqlite3, threading, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from phantom import GatewayModel, scholarly, request_json, references
import judge_notes_browser as notes_browser
from judge_muse import ChatLedger, MuseAdapter, ChatRejected, BUILD_ID, BUILD_PROMPT,described_messages
from judge_described_build import description,DESCRIBED_DEVELOPER
from judge_described_research import topic_text,source_register,InvalidTopic
from project_artifact import InvalidProject
from judge_muse_voice import MuseVoiceAdapter,MAX_AUDIO_BYTES
from judge_voice_ledger import VoiceLedger
from project_artifact import validate_project, manifest, archive, canonical, make_preview

def history_scope(sid):
    # Non-authorizing marker binding a reviewed choice to the current cookie.
    return hashlib.sha256(("phantom-history-scope/v1:"+sid).encode()).hexdigest()

QUERY="durable workflow replay intent logging"
PROMPT="Build a fictional daily focus dashboard with accessible static layout, no external dependencies."
MAX_SESSIONS=64
MAX_RESEARCH=12
MAX_BUILD=12
MAX_BROWSER=2
PREPARED={"title":"Daily focus","summary":"Prepared sample: a fictional workspace for prioritizing three tasks.","files":{
"index.html":'<!doctype html><html><head><link rel="stylesheet" href="style.css"></head><body><main><header><small>DAILY WORKSPACE</small><h1>Focus on what matters.</h1><p>One small step at a time.</p></header><section class="card"><strong>01 / Research</strong><p>Compare workflow recovery methods.</p></section><section class="card"><strong>02 / Write</strong><p>Draft the experiment protocol.</p></section><section class="card"><strong>03 / Review</strong><p>Inspect evidence and export the report.</p></section></main><script src="app.js"></script></body></html>',
"style.css":"body{background:#111b25;color:#edf7ef;padding:20px}main{max-width:760px;margin:auto}h1{font-size:clamp(24px,5vw,46px);margin:12px 0}small{color:#a8f2c3;letter-spacing:3px}.card{border:1px solid #364b52;background:#1b2b36;border-radius:14px;padding:16px;margin:12px 0}.card strong{color:#a8f2c3}.card p{margin:5px 0}",
"app.js":"// Prepared static source example. No runtime behavior is required.\n"}}
class Rejected(ValueError):
    def __init__(self,message,status=400):super().__init__(message);self.status=status

class Demo:
    def __init__(self,path,search=None,model=None,chat_model=None,voice_model=None):
        self.path=path;self.search=search or (lambda q:scholarly(q,fetch=lambda url:request_json(url,timeout=12)))
        self.model=model;self.lock=threading.Lock()
        with self.db() as d:
            d.executescript("""CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, created INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS runs(session TEXT NOT NULL, kind TEXT NOT NULL, state TEXT NOT NULL, result TEXT, PRIMARY KEY(session,kind), FOREIGN KEY(session) REFERENCES sessions(id));
            CREATE TABLE IF NOT EXISTS research_requests(session TEXT PRIMARY KEY, topic TEXT NOT NULL, mode TEXT NOT NULL CHECK(mode IN ('fixed','described')), FOREIGN KEY(session) REFERENCES sessions(id));""")
            d.execute("UPDATE runs SET state='interrupted' WHERE state IN ('pending','running')")
        self.chat=ChatLedger(self.db,chat_model,self.lock)
        self.voice=VoiceLedger(self.db,voice_model,self.chat,self.lock)
    @contextlib.contextmanager
    def db(self):
        c=sqlite3.connect(self.path,timeout=5); c.row_factory=sqlite3.Row
        try:
            c.execute("PRAGMA foreign_keys=ON");c.execute("PRAGMA synchronous=FULL")
            with c:yield c
        finally:c.close()
    def session(self):
        with self.db() as d:
            d.execute("BEGIN IMMEDIATE")
            if d.execute("SELECT count(*) FROM sessions").fetchone()[0]>=MAX_SESSIONS:raise Rejected("Demo session capacity reached.",429)
            sid=secrets.token_hex(32); d.execute("INSERT INTO sessions VALUES(?,?)",(sid,int(time.time())))
        return sid
    def exists(self,sid):
        if not re.fullmatch(r"[a-f0-9]{64}",sid or ""):return False
        with self.db() as d:return bool(d.execute("SELECT 1 FROM sessions WHERE id=?",(sid,)).fetchone())
    def state(self,sid):
        with self.db() as d:
            rows=d.execute("SELECT kind,state,result FROM runs WHERE session=? ORDER BY rowid",(sid,)).fetchall()
            chat=self.chat.state(d,sid)
            voice=self.voice.state(d,sid)
            research_row=d.execute("SELECT topic,mode FROM research_requests WHERE session=?",(sid,)).fetchone()
            build_row=d.execute("SELECT prompt,messages FROM judge_chat_turns WHERE session=? AND request_id=? AND kind='build'",(sid,BUILD_ID)).fetchone()
        runs={r["kind"]:{"state":r["state"],"result":json.loads(r["result"]) if r["result"] else None} for r in rows}
        if runs.get("browser",{}).get("state")=="complete":runs["browser"]["result"].pop("jpeg",None)
        return {"model_enabled":bool(self.chat.model or self.model),"build_provider":"muse-spark-1.3" if self.chat.model else "openrouter/free" if self.model else None,"build_available":chat["chat_available"] if self.chat.model else bool(self.model),"browser_enabled":notes_browser.available(),"query":QUERY,"research_request":(dict(research_row) if research_row else {"topic":QUERY,"mode":"fixed"} if "research" in runs else None),"build_request":({"description":build_row["prompt"],"mode":"described" if described_messages(json.loads(build_row["messages"])) else "fixed"} if build_row else None),"runs":runs,"history_scope":history_scope(sid),**chat,**voice}
    def browser_image(self,sid):
        with self.db() as d:r=d.execute("SELECT result FROM runs WHERE session=? AND kind='browser' AND state='complete'",(sid,)).fetchone()
        if not r:raise Rejected("Completed browser artifact unavailable.",404)
        return base64.b64decode(json.loads(r["result"])["jpeg"],validate=True)
    def submit(self,sid,kind,brief=None):
        described=brief is not None
        if described:
            if kind=="research":
                try:brief=topic_text(brief)
                except InvalidTopic as e:raise Rejected(str(e)) from e
            elif kind=="build":
                if not self.chat.model:raise Rejected("Described static projects require the reviewed Muse connector.",503)
                try:brief=description(brief)
                except InvalidProject as e:raise Rejected(str(e)) from e
            else:raise Rejected("Unsupported described task.")
        if kind not in ("research","build","browser"):raise Rejected("Unknown demo.")
        if kind=="browser" and not notes_browser.available():raise Rejected("Offline browser runtime unavailable.",503)
        if kind=="build" and not (self.chat.model or self.model):raise Rejected("Live model disabled. Inspect the explicitly prepared sample instead.",503)
        with self.db() as d:
            d.execute("BEGIN IMMEDIATE")
            if d.execute("SELECT 1 FROM runs WHERE session=? AND kind=?",(sid,kind)).fetchone():
                if kind=="research":
                    prior=d.execute("SELECT topic,mode FROM research_requests WHERE session=?",(sid,)).fetchone()
                    prior_mode=prior["mode"] if prior else "fixed"
                    if prior_mode!=("described" if described else "fixed") or described and prior["topic"]!=brief:raise Rejected("This session already has a different research topic.",409)
                if kind=="build":
                    prior=d.execute("SELECT prompt,messages FROM judge_chat_turns WHERE session=? AND request_id=? AND kind='build'",(sid,BUILD_ID)).fetchone()
                    prior_described=bool(prior and described_messages(json.loads(prior["messages"])))
                    if prior_described!=described or described and (not prior or prior["prompt"]!=brief):raise Rejected("This session already has a different build.",409)
                return
            if d.execute("SELECT count(*) FROM runs WHERE kind=?",(kind,)).fetchone()[0]>=({"research":MAX_RESEARCH,"build":MAX_BUILD,"browser":MAX_BROWSER}[kind]):raise Rejected("Global demo request budget reached.",429)
            if kind=="build" and self.chat.model:self.chat.reserve_build(d,sid,brief if described else BUILD_PROMPT,described)
            d.execute("INSERT INTO runs VALUES(?,?,?,NULL)",(sid,kind,"pending"))
            if kind=="research":d.execute("INSERT INTO research_requests VALUES(?,?,?)",(sid,brief if described else QUERY,"described" if described else "fixed"))
        threading.Thread(target=self.run,args=(sid,kind),daemon=True).start()
    def run(self,sid,kind):
        if kind=="build":
            with self.db() as d:paid=d.execute("SELECT 1 FROM judge_chat_turns WHERE session=? AND request_id=? AND kind='build'",(sid,BUILD_ID)).fetchone()
            if paid:self.chat.run(sid,BUILD_ID);return
            if self.chat.model:
                with self.db() as d:d.execute("UPDATE runs SET state='unavailable',result=? WHERE session=? AND kind='build' AND state='pending'",(canonical({"message":"Build reservation unavailable. No model fallback."}),sid))
                return
        # One shared worker per process, no repeat after interruption; every admission consumes lifetime budget.
        with self.lock:
            with self.db() as d:
                changed=d.execute("UPDATE runs SET state='running' WHERE session=? AND kind=? AND state='pending'",(sid,kind)).rowcount
                if changed!=1:return
            try:
                if kind=="research":
                    with self.db() as d:request=d.execute("SELECT topic,mode FROM research_requests WHERE session=?",(sid,)).fetchone()
                    query=request["topic"] if request else QUERY
                    evidence=self.search(query)
                    if request and request["mode"]=="described":
                        result=source_register(query,evidence)
                    else:
                        if not evidence["sources"]:raise ValueError("No sources")
                        # Only public source metadata and references, not full copyrighted abstracts.
                        content="# Research source register\n\nQuery: "+QUERY+"\n\n"+references(evidence)+"\n\nBibliographic discovery, not a full-text review or experimental result."
                        result={"title":"Live source register","content":content,"sha256":hashlib.sha256(content.encode()).hexdigest(),"coverage":evidence["coverage"],"count":len(evidence["sources"]),"observed":evidence["observed"]}
                elif kind=="browser":result=notes_browser.run()
                else:
                    answer,name,receipt=self.model("build",[{"role":"user","content":PROMPT}],[],None)
                    if receipt.get("reported_cost_usd")!="0" or receipt.get("route")!="openrouter/free":raise ValueError("Unverified zero-cost model")
                    p=validate_project(answer);result={"project":p,"manifest":manifest(p),"preview":make_preview(p),"model":name,"receipt":receipt}
                state="complete"
            except Exception:state="unavailable";result={"message":"Live service did not complete. No result fabricated; budget was consumed."}
            with self.db() as d:d.execute("UPDATE runs SET state=?,result=? WHERE session=? AND kind=? AND state='running'",(state,canonical(result),sid,kind))

def server(demo,port,bind="127.0.0.1",secure=False):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def setup(self):super().setup();self.connection.settimeout(8)
        def send(self,status,value,typ="application/json",extra=None):
            data=value if isinstance(value,bytes) else canonical(value).encode()
            self.send_response(status);self.send_header("Content-Type",typ);self.send_header("Content-Length",str(len(data)))
            for k,v in {"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer","Content-Security-Policy":"default-src 'none'; img-src 'self'; media-src blob:; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-src 'self' blob:; form-action 'none'; base-uri 'none'; frame-ancestors 'none'","Permissions-Policy":"camera=(), geolocation=(), payment=(), microphone=(self)"}.items():self.send_header(k,v)
            for k,v in (extra or {}).items():self.send_header(k,v)
            self.end_headers()
            try:self.wfile.write(data)
            except (BrokenPipeError,ConnectionResetError):pass
        def sid(self):
            matches=re.findall(r"(?:^|;\s*)phantom_demo=([a-f0-9]{64})(?:;|$)",self.headers.get("Cookie",""))
            sid=matches[0] if len(matches)==1 else ""
            if not demo.exists(sid):raise Rejected("Begin a fresh demo session.",401)
            return sid
        def origin(self):
            if self.headers.get("Origin") not in ("http://"+self.headers.get("Host",""),"https://"+self.headers.get("Host","")):raise Rejected("Origin mismatch",403)
        def do_GET(self):
            try:
                static={"/":("judge.html","text/html; charset=utf-8"),"/judge.js":("judge.js","application/javascript"),"/judge.css":("judge.css","text/css"),"/pocket-turn.js":("pocket-turn.js","application/javascript"),"/voice-draft.js":("voice-draft.js","application/javascript"),"/judge-voice-workspace.js":("judge-voice-workspace.js","application/javascript"),"/judge-recorded-voice.js":("judge-recorded-voice.js","application/javascript"),"/judge-conversation-voice.js":("judge-conversation-voice.js","application/javascript"),"/phantom-character.webp":("phantom-character.webp","image/webp"),"/phantom-avatar.webp":("phantom-avatar.webp","image/webp")}
                if self.path in static:
                    name,typ=static[self.path];return self.send(200,Path(__file__).with_name(name).read_bytes(),typ)
                if self.path=="/api/sample":
                    p=validate_project(canonical(PREPARED))
                    with demo.db() as d:
                        availability=demo.chat.state(d,"");voice=demo.voice.state(d,"")
                    return self.send(200,{"recorded_voice_enabled":voice["recorded_voice_enabled"],"recorded_voice_available":voice["recorded_voice_available"],"recorded_voice_remaining":voice["recorded_voice_remaining"],"chat_available":availability["chat_available"],"project":p,"manifest":manifest(p),"preview":make_preview(p),"label":"Prepared sample; not model-generated.","model_enabled":bool(demo.chat.model or demo.model),"build_provider":"muse-spark-1.3" if demo.chat.model else "openrouter/free" if demo.model else None,"build_available":availability["chat_available"] if demo.chat.model else bool(demo.model),"browser_enabled":notes_browser.available(),"chat_enabled":bool(demo.chat.model)})
                if self.path=="/api/sample.zip":return self.send(200,archive(PREPARED),"application/zip",{"Content-Disposition":"attachment; filename=prepared-project.zip"})
                if self.path=="/api/state":return self.send(200,demo.state(self.sid()))
                if self.path=="/api/browser.jpg":return self.send(200,demo.browser_image(self.sid()),"image/jpeg",{"Content-Disposition":"inline; filename=phantom-notes.jpg"})
                if self.path in ("/api/research.md","/api/build.zip"):
                    kind="research" if self.path.endswith(".md") else "build";r=demo.state(self.sid())["runs"].get(kind,{})
                    if r.get("state")!="complete":raise Rejected("Completed artifact unavailable.",404)
                    data=r["result"]
                    if kind=="research":return self.send(200,data["content"].encode(),"text/markdown; charset=utf-8",{"Content-Disposition":"attachment; filename=phantom-sources.md"})
                    return self.send(200,archive(validate_project(canonical(data["project"])),generation=data.get("manifest",{}).get("generation")),"application/zip",{"Content-Disposition":"attachment; filename=phantom-project.zip"})
                raise Rejected("Not found.",404)
            except (Rejected,ChatRejected) as e:return self.send(e.status,{"error":str(e)})
        def do_POST(self):
            try:
                self.origin()
                size=int(self.headers.get("Content-Length","0"))
                if self.path=="/api/voice":
                    sid=self.sid()
                    if not demo.voice.adapter:raise Rejected("Recorded voice unavailable.",503)
                    if self.headers.get("X-Phantom-Voice-Consent")!="yes" or self.headers.get("Content-Type")!="audio/wav" or not 46<=size<=MAX_AUDIO_BYTES:raise Rejected("Review a bounded WAV recording and consent first.")
                    request_id=self.headers.get("X-Phantom-Voice-Request","")
                    audio=self.rfile.read(size)
                    if len(audio)!=size:raise Rejected("Incomplete recording.")
                    return self.send(200,demo.voice.transcribe(sid,request_id,audio))
                if not 0<size<=(26000 if self.path=="/api/chat" else 10000 if self.path=="/api/build" else 3000 if self.path=="/api/research" else 128) or self.headers.get("Content-Type")!="application/json":raise Rejected("Invalid request body.")
                body=json.loads(self.rfile.read(size))
                if self.path=="/api/session":
                    if body!={}:raise Rejected("Only an empty session request is accepted.")
                    try:sid=self.sid()
                    except Rejected:sid=demo.session()
                    return self.send(200,{"ok":True},"application/json",{"Set-Cookie":"phantom_demo="+sid+"; Path=/; HttpOnly; SameSite=Strict"+("; Secure" if secure else "")})
                if self.path=="/api/chat":
                    if not isinstance(body,dict) or set(body) not in ({"request_id","text","include_history","consent"},{"request_id","text","include_history","consent","history_scope"}) or body["consent"] is not True:raise Rejected("Review the text and consent first.")
                    sid=self.sid()
                    if body["include_history"] is True:
                        marker=body.get("history_scope")
                        if not isinstance(marker,str) or not hmac.compare_digest(marker,history_scope(sid)):raise Rejected("Review the history choice for this session again.",403)
                    if demo.chat.admit(sid,body["request_id"],body["text"],body["include_history"]):threading.Thread(target=demo.chat.run,args=(sid,body["request_id"]),daemon=True).start()
                    return self.send(202,{"ok":True,"request_id":body["request_id"]})
                if self.path=="/api/research":
                    if not isinstance(body,dict) or set(body)!={"topic","consent"} or body["consent"] is not True or not isinstance(body["topic"],str):raise Rejected("Review the public scholarly topic and consent first.")
                    demo.submit(self.sid(),"research",body["topic"]);return self.send(202,{"ok":True})
                if self.path=="/api/build":
                    if not isinstance(body,dict) or set(body)!={"description","consent"} or body["consent"] is not True or not isinstance(body["description"],str):raise Rejected("Review the static project description and consent first.")
                    demo.submit(self.sid(),"build",body["description"]);return self.send(202,{"ok":True})
                if self.path=="/api/run":
                    if not isinstance(body,dict) or set(body)!={"kind","consent"} or body["consent"] is not True:raise Rejected("Review the fixed public workload and consent first.")
                    demo.submit(self.sid(),body["kind"]);return self.send(202,{"ok":True})
                raise Rejected("Not found.",404)
            except (Rejected,ChatRejected) as e:return self.send(e.status,{"error":str(e)})
            except (ValueError,TypeError):return self.send(400,{"error":"Invalid request."})
    class LimitedServer(ThreadingHTTPServer):
        daemon_threads=True;request_queue_size=16
        slots=threading.BoundedSemaphore(16)
        def process_request(self,request,address):
            if not self.slots.acquire(blocking=False):self.shutdown_request(request);return
            try:super().process_request(request,address)
            except BaseException:self.slots.release();raise
        def process_request_thread(self,*args):
            try:super().process_request_thread(*args)
            finally:self.slots.release()
    return LimitedServer((bind,port),Handler)

def main():
    p=argparse.ArgumentParser();p.add_argument("--state",required=True);p.add_argument("--port",type=int,default=8081);p.add_argument("--bind",default="127.0.0.1",choices=("127.0.0.1","0.0.0.0"));p.add_argument("--secure-cookie",action="store_true");p.add_argument("--connector");g=p.add_mutually_exclusive_group();g.add_argument("--muse-connector",help="Reviewed exact Fly custom API connector base");g.add_argument("--enable-muse",action="store_true",help="Private loopback-only direct credential test");p.add_argument("--enable-recorded-voice",action="store_true",help="Explicitly enable reviewed ASR route on the same custom connector");args=p.parse_args()
    if args.enable_recorded_voice and not args.muse_connector:raise SystemExit("Recorded voice requires the reviewed custom connector.")
    if args.enable_muse and args.bind!="127.0.0.1":raise SystemExit("Direct Muse credential mode is private loopback only.")
    os.umask(0o077);root=Path(args.state);root.mkdir(mode=0o700,parents=True,exist_ok=True)
    if root.is_symlink() or root.stat().st_mode&0o077 or (root/"owner.cap").exists() or (root/"phantom.sqlite").exists():raise SystemExit("Use a new private judge-only directory.")
    path=root/"judge-demo.sqlite"
    if path.is_symlink():raise SystemExit("Judge state cannot be a link.")
    with (root/"judge.lock").open("a") as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        chat_model=MuseAdapter(gateway=args.muse_connector) if args.muse_connector else MuseAdapter(os.environ.get("PHANTOM_MUSE_API_KEY")) if args.enable_muse else None
        voice_model=MuseVoiceAdapter(args.muse_connector) if args.enable_recorded_voice else None
        demo=Demo(path,model=GatewayModel(args.connector) if args.connector else None,chat_model=chat_model,voice_model=voice_model)
        server(demo,args.port,args.bind,args.secure_cookie).serve_forever()
if __name__=="__main__":main()
