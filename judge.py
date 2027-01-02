"""Isolated bounded public Phantom demonstration; no owner service, state or authority."""
import argparse, base64, contextlib, fcntl, hashlib, hmac, json, os, re, secrets, sqlite3, threading, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from phantom import GatewayModel, scholarly, request_json, references
import judge_notes_browser as notes_browser
import judge_public_web as public_web
from judge_muse import ChatLedger, MuseAdapter, ChatRejected, BUILD_ID, BUILD_PROMPT,described_messages,RESERVE,CAP,MAX_ADMISSIONS,MAX_CHAT_BODY_BYTES
from judge_fair_policy import FairJudgePolicy,verify_existing_policy,DEFAULT_FAIR_SHARES,MIN_FAIR_SHARES,MAX_FAIR_SHARES
from judge_described_build import description,DESCRIBED_DEVELOPER
from judge_site_ast import SITE_DEVELOPER,site_archive,site_manifest,node_preview_archive
from judge_described_research import topic_text,source_register,InvalidTopic
from judge_research_report import build_report,with_pdf,artifact_bytes
from judge_primary_evidence import public_scholarly
from judge_grounded_synthesis import create_packet,validated_packet,request_id as synthesis_id
from project_artifact import InvalidProject
from judge_muse_voice import MuseVoiceAdapter,MAX_AUDIO_BYTES,VOICE_RESERVE_MICRO_USD
from judge_voice_ledger import VoiceLedger
from project_artifact import validate_project, manifest, archive, canonical, make_preview
from judge_admission import AdmissionRejected,GuestRequestWindow,admit_guest,cookie_sid,origin_authority,NEW_GUESTS_PER_WINDOW,GUEST_WINDOW_SECONDS

import judge_image_artifacts as images
import judge_project_revisions as revisions
import judge_realtime as realtime
from judge_threads import ThreadRejected,require_thread,create_thread,map_work,work_thread,list_threads,history_scope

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
class ResearchInsufficient(ValueError):pass
class Rejected(ValueError):
    def __init__(self,message,status=400):super().__init__(message);self.status=status

def recover_research_register(value):
    """Only recover the exact committed source register, not an unfinished report."""
    try:
        candidate=json.loads(value)
        if candidate.get("_checkpoint")!="source-register/v1":return None
        data=candidate["register"];content=data["content"]
        if not isinstance(content,str) or not 1<=len(content.encode())<=100000 or hashlib.sha256(content.encode()).hexdigest()!=data["sha256"] or type(data["count"]) is not int or not 1<=data["count"]<=100: return None
        if set(data)-{"title","topic","content","sha256","coverage","count","observed"}:return None
        if not isinstance(data["coverage"],list) or type(data["observed"]) is not int:return None
        return {**data,"report_unavailable":"Report interrupted after source register was committed. Saved sources remain available; no replay."}
    except (ValueError,TypeError,KeyError,AttributeError):return None

class Demo:
    def __init__(self,path,search=None,model=None,chat_model=None,voice_model=None,guest_clock=time.time,web_fetch=None,voice_session_cap=2,agent_plans=None,fair_shares=None,realtime_adapter=None,realtime_seconds=realtime.DEFAULT_SECONDS):
        self.path=path;self.search=search or public_scholarly
        self.model=model;self.lock=threading.Lock();self.guest_clock=guest_clock;self.web_fetch=web_fetch
        with self.db() as d:
            verify_existing_policy(d,None if fair_shares is None else FairJudgePolicy(fair_shares,CAP,MAX_ADMISSIONS))
            d.executescript("""CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, created INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS runs(session TEXT NOT NULL, kind TEXT NOT NULL, state TEXT NOT NULL, result TEXT, PRIMARY KEY(session,kind), FOREIGN KEY(session) REFERENCES sessions(id));
            CREATE TABLE IF NOT EXISTS research_requests(session TEXT PRIMARY KEY, topic TEXT NOT NULL, mode TEXT NOT NULL CHECK(mode IN ('fixed','described')), FOREIGN KEY(session) REFERENCES sessions(id));
            CREATE TABLE IF NOT EXISTS web_requests(session TEXT PRIMARY KEY, source_id TEXT NOT NULL, FOREIGN KEY(session) REFERENCES sessions(id));""")
            if "question" not in {r["name"] for r in d.execute("PRAGMA table_info(web_requests)")}:d.execute("ALTER TABLE web_requests ADD COLUMN question TEXT")
            # Record only transitions observed after installation; old rows are not
            # backfilled with invented timestamps. Trigger writes share the run's
            # transaction, so a rolled-back admission cannot leave a receipt.
            d.executescript("""CREATE TABLE IF NOT EXISTS judge_work_events(
              seq INTEGER PRIMARY KEY AUTOINCREMENT, session TEXT NOT NULL,
              kind TEXT NOT NULL, state TEXT NOT NULL, observed INTEGER NOT NULL,
              FOREIGN KEY(session,kind) REFERENCES runs(session,kind));
              CREATE INDEX IF NOT EXISTS judge_work_events_scope ON judge_work_events(session,kind,seq);
              CREATE TRIGGER IF NOT EXISTS judge_work_events_insert AFTER INSERT ON runs BEGIN
                INSERT INTO judge_work_events(session,kind,state,observed)
                VALUES(NEW.session,NEW.kind,NEW.state,CAST(strftime('%s','now') AS INTEGER)); END;
              CREATE TRIGGER IF NOT EXISTS judge_work_events_transition AFTER UPDATE OF state ON runs
              WHEN OLD.state<>NEW.state BEGIN
                INSERT INTO judge_work_events(session,kind,state,observed)
                VALUES(NEW.session,NEW.kind,NEW.state,CAST(strftime('%s','now') AS INTEGER)); END;""")
            for row in d.execute("SELECT session,result FROM runs WHERE kind='research' AND state='running' AND result IS NOT NULL").fetchall():
                if d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='judge_realtime_work'").fetchone() and realtime.work_cancelled(d,row["session"],"research"):
                    d.execute("UPDATE runs SET state='interrupted',result=? WHERE session=? AND kind='research' AND state='running'",(canonical({"message":"Work stopped; no new artifact published."}),row["session"]));continue
                register=recover_research_register(row["result"])
                if register:d.execute("UPDATE runs SET state='complete',result=? WHERE session=? AND kind='research' AND state='running'",(canonical(register),row["session"]))
            d.execute("UPDATE runs SET state='interrupted' WHERE state IN ('pending','running')")
        if type(voice_session_cap) is not int or voice_session_cap not in (2,8):raise ValueError("Reviewed recording cap must be 2 or 8")
        self.chat=ChatLedger(self.db,chat_model,self.lock,extra_voice=voice_session_cap-2,plan_enabled=(fair_shares is not None if agent_plans is None else agent_plans),fair_shares=fair_shares)
        self.voice=VoiceLedger(self.db,voice_model,self.chat,self.lock,session_cap=voice_session_cap)
        self.realtime=realtime.Ledger(self,realtime_adapter,realtime_seconds)
        with self.db() as d:images.install(d);revisions.install(d)
        # Append exact admission order for new work only. Do not invent or
        # backfill order across historical tables that lacked a common clock.
        with self.db() as d:
            d.executescript("""CREATE TABLE IF NOT EXISTS judge_timeline(
              seq INTEGER PRIMARY KEY AUTOINCREMENT, session TEXT NOT NULL, kind TEXT NOT NULL,
              item TEXT NOT NULL, UNIQUE(session,kind,item), FOREIGN KEY(session) REFERENCES sessions(id));
              CREATE TRIGGER IF NOT EXISTS judge_timeline_run AFTER INSERT ON runs BEGIN
                INSERT INTO judge_timeline(session,kind,item) VALUES(NEW.session,'work',NEW.kind); END;
              CREATE TRIGGER IF NOT EXISTS judge_timeline_chat AFTER INSERT ON judge_chat_turns WHEN NEW.kind='chat' BEGIN
                INSERT INTO judge_timeline(session,kind,item) VALUES(NEW.session,'chat',NEW.request_id); END;""")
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
            now=int(self.guest_clock())
            admit_guest(d,now,MAX_SESSIONS,NEW_GUESTS_PER_WINDOW,GUEST_WINDOW_SECONDS)
            sid=secrets.token_hex(32); d.execute("INSERT INTO sessions VALUES(?,?)",(sid,now))
        return sid
    def exists(self,sid):
        if not re.fullmatch(r"[a-f0-9]{64}",sid or ""):return False
        with self.db() as d:return bool(d.execute("SELECT 1 FROM sessions WHERE id=?",(sid,)).fetchone())
    def lane_availability(self,d,sid,chat,voice):
        # Observation only. Actual admission still checks the same limits in
        # its existing immediate transaction, so racing readers cannot reserve.
        out={}
        for kind,limit in (("research",MAX_RESEARCH),("web",MAX_RESEARCH),("build",MAX_BUILD),("browser",MAX_BROWSER)):
            own=d.execute("SELECT state FROM runs WHERE session=? AND kind=?",(sid,kind)).fetchone()
            global_remaining=max(0,limit-(d.execute("SELECT count(*) FROM runs WHERE kind IN ('research','web')").fetchone()[0] if kind in ("research","web") else d.execute("SELECT count(*) FROM runs WHERE kind=?",(kind,)).fetchone()[0]))
            reason=None
            if own:
                reason={"complete":"This session already has completed work. Open it in Workspace.","pending":"This session already has queued work.","running":"This session already has work in progress.","interrupted":"This session's workload was interrupted. It is not replayed.","unavailable":"This session's workload did not complete. Its one attempt was consumed."}.get(own[0],"This session's workload slot is already used.")
            elif not global_remaining:reason="This demo workload's global allowance has been used."
            elif kind=="web" and not self.web_fetch:reason="Public page reader not enabled."
            elif kind=="browser" and not notes_browser.available():reason="Offline browser runtime unavailable."
            elif kind=="build":
                if not (self.chat.model or self.model):reason="Model unavailable."
                elif self.chat.model:
                    denied=self.chat.admission_error(d,sid,RESERVE,require_session=bool(sid))
                    if denied:reason=denied[0]
                    elif not self.chat.build_available(d,sid):reason="This session's build allowance has been used."
            out[kind]={"available":reason is None,"reason":reason,"session_remaining":0 if own else 1,"global_remaining":global_remaining}
        for kind,enabled,remaining,reserve in (("chat",chat["chat_enabled"],chat["chat_remaining"],self.chat.chat_reserve),("voice",voice["recorded_voice_enabled"],voice["recorded_voice_remaining"],VOICE_RESERVE_MICRO_USD)):
            reason=None
            if not enabled:reason="Model unavailable." if kind=="chat" else "Recorded voice unavailable."
            elif remaining<=0 and not self.chat.fair_policy:reason="This session's allowance has been used."
            else:
                denied=self.chat.admission_error(d,sid,reserve,require_session=bool(sid))
                if denied:reason=denied[0]
            out[kind]={"available":reason is None,"reason":reason,"session_remaining":remaining}
        if not sid:
            try:admit_guest(d,int(self.guest_clock()),MAX_SESSIONS,NEW_GUESTS_PER_WINDOW,GUEST_WINDOW_SECONDS)
            except AdmissionRejected as error:
                for lane in out.values():
                    if lane["available"]:lane.update(available=False,reason=str(error))
        return out
    def state(self,sid):
        with self.db() as d:
            d.execute("BEGIN")
            rows=d.execute("SELECT kind,state,result FROM runs WHERE session=? AND kind IN ('research','web','build','browser') ORDER BY rowid",(sid,)).fetchall()
            threads_by_work={r["kind"]:work_thread(d,sid,r["kind"]) for r in rows}
            work_events={r["kind"]:[] for r in rows}
            for event in d.execute("SELECT kind,state,observed FROM judge_work_events WHERE session=? AND kind IN ('research','web','build','browser') ORDER BY seq",(sid,)):
                if event["kind"] in work_events:
                    work_events[event["kind"]].append({"state":event["state"],"observed":event["observed"]})

            chat=self.chat.state(d,sid)
            voice=self.voice.state(d,sid)
            realtime_state=self.realtime.availability(d,sid)
            live=realtime.running_session(d,sid);linked=realtime.work_record(d,sid)
            work_scope={"thread_id":live["thread_id"] if live else None,"build":False,"research":False,"status":realtime.work_status(d,sid)}
            if live and not linked and not d.execute("SELECT 1 FROM runs WHERE session=? AND state IN ('pending','running')",(sid,)).fetchone():
                work_scope["build"]=bool(self.chat.model and not d.execute("SELECT 1 FROM runs WHERE session=? AND kind='build'",(sid,)).fetchone() and d.execute("SELECT count(*) FROM runs WHERE kind='build'").fetchone()[0]<MAX_BUILD and not self.chat.admission_error(d,sid,RESERVE,parallel_voice_id=live["id"]))
                work_scope["research"]=bool(not d.execute("SELECT 1 FROM runs WHERE session=? AND kind='research'",(sid,)).fetchone() and d.execute("SELECT count(*) FROM runs WHERE kind IN ('research','web')").fetchone()[0]<MAX_RESEARCH)
            realtime_state["realtime_work"]=work_scope
            lanes=self.lane_availability(d,sid,chat,voice)
            build_available=lanes["build"]["available"]
            timeline=[{"kind":r["kind"],"item":r["item"]} for r in d.execute("SELECT kind,item FROM judge_timeline WHERE session=? AND (kind='chat' OR item IN ('research','web','build','browser')) ORDER BY seq",(sid,))]
            web_row=d.execute("SELECT source_id,question FROM web_requests WHERE session=?",(sid,)).fetchone()
            research_row=d.execute("SELECT topic,mode FROM research_requests WHERE session=?",(sid,)).fetchone()
            build_row=d.execute("SELECT prompt,messages FROM judge_chat_turns WHERE session=? AND request_id=? AND kind='build'",(sid,BUILD_ID)).fetchone()
            threads=list_threads(d,sid,chat["chat_turns"],{k:{"thread_id":v} for k,v in threads_by_work.items()})
            saved_images=images.list_images(d,sid)
            build_revision=None
            for row in rows:
                if row["kind"]=="build" and row["state"]=="complete":build_revision=revisions.current(d,sid,json.loads(row["result"]))
        runs={r["kind"]:{"state":r["state"],"thread_id":threads_by_work[r["kind"]],"events":work_events[r["kind"]],"result":json.loads(r["result"]) if r["result"] else None} for r in rows}
        if build_revision is not None:runs["build"]["result"]=build_revision
        if runs.get("research",{}).get("state")!="complete" and "research" in runs and isinstance(runs["research"]["result"],dict) and "_checkpoint" in runs["research"]["result"]:runs["research"]["result"]=None
        if runs.get("browser",{}).get("state")=="complete":runs["browser"]["result"].pop("jpeg",None)
        if runs.get("research",{}).get("state")=="complete":
            research=runs["research"]["result"];report=research.get("report");packet=research.pop("synthesis_packet",None)
            if isinstance(report,dict):report.pop("pdf_base64",None)
            synthesis=research.get("synthesis")
            if isinstance(synthesis,dict):synthesis.pop("pdf_base64",None)
            try:
                packet=validated_packet(packet,research.get('sha256'));ident=synthesis_id(packet);previous=next((t for t in chat["chat_turns"] if t["request_id"]==ident),None)
                research['synthesis_option']={'available':len(packet['records'])>=2 and bool(chat['chat_available']) and not previous and not synthesis,'state':previous['state'] if previous else 'ready' if len(packet['records'])>=2 else 'unavailable','packet_sha256':packet['sha256'],'source_register_sha256':packet['source_register_sha256'],'excerpt_count':len(packet['records']),'error':previous.get('error') if previous else None}
            except (ValueError,TypeError,KeyError):research['synthesis_option']={'available':False,'state':'unavailable','error':'This saved brief did not retain an exact abstract evidence packet.'}
        if runs.get("web",{}).get("state")=="complete":runs["web"]["result"].pop("jpeg",None)
        for kind,run in runs.items():
            result=run["result"] if isinstance(run["result"],dict) else {}
            run["outcome"]="partial" if kind=="research" and run["state"]=="complete" and (result.get("report_unavailable") or isinstance(result.get("report"),dict) and result["report"].get("pdf_status")!="ready") else run["state"]

        return {"images":saved_images,"model_enabled":bool(self.chat.model or self.model),"build_provider":"muse-spark-1.3" if self.chat.model else "openrouter/free" if self.model else None,"build_available":build_available,"lanes":lanes,"web_sources":public_web.catalog(),"web_request":dict(web_row) if web_row else None,"timeline":timeline,"identity":{"kind":"guest","account_authenticated":False,"owner_authority":False},"browser_enabled":notes_browser.available(),"query":QUERY,"research_request":(dict(research_row) if research_row else {"topic":QUERY,"mode":"fixed"} if "research" in runs else None),"build_request":({"description":build_row["prompt"],"mode":"multipage" if json.loads(build_row["messages"])[0]["content"]==SITE_DEVELOPER else "described" if described_messages(json.loads(build_row["messages"])) else "fixed"} if build_row else None),"runs":runs,"chat_threads":threads,"history_scope":history_scope(sid),**chat,**voice,**realtime_state}
    def browser_image(self,sid):
        with self.db() as d:r=d.execute("SELECT result FROM runs WHERE session=? AND kind='browser' AND state='complete'",(sid,)).fetchone()
        if not r:raise Rejected("Completed browser artifact unavailable.",404)
        return base64.b64decode(json.loads(r["result"])["jpeg"],validate=True)
    def research_report(self,sid,kind,synthesized=False):
        with self.db() as d:row=d.execute("SELECT result FROM runs WHERE session=? AND kind='research' AND state='complete'",(sid,)).fetchone()
        if not row:raise Rejected("Saved research report unavailable for this session.",404)
        data=json.loads(row["result"]);report=data.get("synthesis" if synthesized else "report")
        if not isinstance(report,dict):raise Rejected("No report was retained with this source register.",404)
        if kind=="pdf" and report.get("pdf_status")!="ready":raise Rejected("PDF unavailable; the saved Markdown is still available.",404)
        try:
            if report.get("source_register_sha256")!=hashlib.sha256(data["content"].encode()).hexdigest() or report.get("source_register_sha256")!=data.get("sha256"):raise ValueError("Source register mismatch")
            if synthesized:
                packet=validated_packet(data.get('synthesis_packet'),data['sha256'])
                if report.get('packet_sha256')!=packet['sha256']:raise ValueError("Evidence packet mismatch")
            return artifact_bytes(report,kind)
        except (ValueError,TypeError,KeyError):raise Rejected("Saved research artifact integrity mismatch.",409) from None
    def submit(self,sid,kind,brief=None,multipage=False,thread_id="main",question=None,voice_work=False):
        if type(multipage) is not bool or multipage and (kind!="build" or brief is None):raise Rejected("Multipage build requires a reviewed description.")
        described=brief is not None
        if type(voice_work) is not bool or voice_work and (not described or kind not in ("build","research")):raise Rejected("Reviewed voice work supports a static project or scholarly research only.")
        if described:
            if kind=="web":
                try:public_web.source(brief);question=public_web.reviewed_question(question,brief)
                except public_web.WebUnavailable as e:raise Rejected(str(e)) from None
                if not self.web_fetch:raise Rejected("Public page reader not enabled.",503)
            elif kind=="research":
                try:brief=topic_text(brief)
                except InvalidTopic as e:raise Rejected(str(e)) from e
            elif kind=="build":
                if not self.chat.model:raise Rejected("Described static projects require the reviewed Muse connector.",503)
                try:brief=description(brief)
                except InvalidProject as e:raise Rejected(str(e)) from e
            else:raise Rejected("Unsupported described task.")
        if kind=="web" and not described:raise Rejected("Review an exact public source first.")
        if kind not in ("research","web","build","browser"):raise Rejected("Unknown demo.")
        if kind=="browser" and not notes_browser.available():raise Rejected("Offline browser runtime unavailable.",503)
        if kind=="build" and not (self.chat.model or self.model):raise Rejected("Live model disabled. Inspect the explicitly prepared sample instead.",503)
        with self.db() as d:
            d.execute("BEGIN IMMEDIATE")
            require_thread(d,sid,thread_id)
            live=realtime.running_session(d,sid);linked=realtime.work_record(d,sid);fingerprint=realtime.work_fingerprint(kind,brief,multipage) if voice_work else None
            if voice_work and linked:
                if linked["thread_id"]==thread_id and linked["kind"]==kind and linked["fingerprint"]==fingerprint:return
                raise Rejected("One reviewed work item per live voice session.",409)
            if voice_work and (not live or live["thread_id"]!=thread_id):raise Rejected("Live voice must be running in this exact conversation.",409)
            if voice_work and d.execute("SELECT 1 FROM runs WHERE session=? AND state IN ('pending','running')",(sid,)).fetchone():raise Rejected("Existing work is already running.",409)
            if live and not voice_work and not d.execute("SELECT 1 FROM runs WHERE session=? AND kind=?",(sid,kind)).fetchone():raise Rejected("Review and submit the work from the live voice workspace.",409)
            if d.execute("SELECT 1 FROM runs WHERE session=? AND kind=?",(sid,kind)).fetchone():
                if voice_work:raise Rejected("That workload already exists. Open saved work.",409)
                if work_thread(d,sid,kind)!=thread_id:raise Rejected("This guest already has that workload in another conversation. Open it in Workspace.",409)
                if kind=="web":
                    prior=d.execute("SELECT source_id,question FROM web_requests WHERE session=?",(sid,)).fetchone()
                    if not prior or prior["source_id"]!=brief or question is not None and prior["question"]!=question:raise Rejected("This session already has a different public source or question.",409)
                if kind=="research":
                    prior=d.execute("SELECT topic,mode FROM research_requests WHERE session=?",(sid,)).fetchone()
                    prior_mode=prior["mode"] if prior else "fixed"
                    if prior_mode!=("described" if described else "fixed") or described and prior["topic"]!=brief:raise Rejected("This session already has a different research topic.",409)
                if kind=="build":
                    prior=d.execute("SELECT prompt,messages FROM judge_chat_turns WHERE session=? AND request_id=? AND kind='build'",(sid,BUILD_ID)).fetchone()
                    prior_described=bool(prior and described_messages(json.loads(prior["messages"])))
                    prior_multipage=bool(prior and json.loads(prior["messages"])[0]["content"]==SITE_DEVELOPER)
                    if prior_multipage!=multipage or prior_described!=described or described and (not prior or prior["prompt"]!=brief):raise Rejected("This session already has a different build.",409)
                return
            count=d.execute("SELECT count(*) FROM runs WHERE kind IN ('research','web')").fetchone()[0] if kind in ("research","web") else d.execute("SELECT count(*) FROM runs WHERE kind=?",(kind,)).fetchone()[0]
            if count>=({"research":MAX_RESEARCH,"web":MAX_RESEARCH,"build":MAX_BUILD,"browser":MAX_BROWSER}[kind]):raise Rejected("Global demo request budget reached.",429)
            if kind=="build" and self.chat.model:self.chat.reserve_build(d,sid,brief if described else BUILD_PROMPT,described,multipage,parallel_voice_id=live["id"] if voice_work else None)
            d.execute("INSERT INTO runs VALUES(?,?,?,NULL)",(sid,kind,"pending"));map_work(d,sid,kind,thread_id)
            if voice_work:d.execute("INSERT INTO judge_realtime_work(session,admission_id,thread_id,kind,fingerprint) VALUES(?,?,?,?,?)",(sid,live["id"],thread_id,kind,fingerprint))
            if kind=="web":d.execute("INSERT INTO web_requests(session,source_id,question) VALUES(?,?,?)",(sid,brief,question))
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
                    if isinstance(evidence.get("relevance"),dict) and not evidence.get("sources"):raise ResearchInsufficient("No sufficiently relevant scholarly sources were found in the bounded indexes. No paper or findings were fabricated; refine the topic in a future research session.")
                    if request and request["mode"]=="described":
                        result=source_register(query,evidence)
                    else:
                        if not evidence["sources"]:raise ValueError("No sources")
                        # Only public source metadata and references, not full copyrighted abstracts.
                        content="# Research source register\n\nQuery: "+QUERY+"\n\n"+references(evidence)+"\n\nBibliographic discovery, not a full-text review or experimental result."
                        result={"title":"Live source register","content":content,"sha256":hashlib.sha256(content.encode()).hexdigest(),"coverage":evidence["coverage"],"count":len(evidence["sources"]),"observed":evidence["observed"]}
                    # Commit exact source register before PDF/report enrichment.
                    # Restart can recover these bytes without external retrieval/replay.
                    checkpoint=canonical({"_checkpoint":"source-register/v1","register":result})
                    if not recover_research_register(checkpoint):raise ValueError("Invalid research checkpoint")
                    with self.db() as d:
                        if realtime.work_cancelled(d,sid,"research"):raise ValueError("Research publication stopped")
                        if d.execute("UPDATE runs SET result=? WHERE session=? AND kind='research' AND state='running'",(checkpoint,sid)).rowcount!=1:raise ValueError("Research admission lost")
                    # Enrich only the exact already-retrieved evidence. A failure does not erase the source register.
                    try:
                        if isinstance(evidence.get("relevance"),dict) and not any((r.get("basis")=="abstract" and bool(r.get("abstract","").strip())) or str(r.get("primary",{}).get("status","")).startswith("read:") for r in evidence["sources"]):
                            result["report_unavailable"]="Relevant bibliographic leads only. No usable abstracts or primary text were retrieved. A literature report would be unsupported; source register preserved."
                        else:
                            packet=create_packet(query,evidence,result["sha256"])
                            result["report"]=with_pdf(build_report(query,evidence,result["sha256"],packet=packet));result["synthesis_packet"]=packet
                    except (ValueError,TypeError,KeyError,OverflowError):result["report_unavailable"]="Evidence report unavailable; original source register preserved."
                elif kind=="web":
                    with self.db() as d:request=d.execute("SELECT source_id,question FROM web_requests WHERE session=?",(sid,)).fetchone()
                    if not request or not self.web_fetch:raise ValueError("Public reader unavailable")
                    result=self.web_fetch(request[0])
                    if result.get("receipt",{}).get("source_id")!=request[0] or result["receipt"].get("source_url")!=public_web.source(request[0])["url"] or hashlib.sha256(result["content"].encode()).hexdigest()!=result.get("sha256"):raise ValueError("Public source receipt mismatch")
                elif kind=="browser":result=notes_browser.run()
                else:
                    answer,name,receipt=self.model("build",[{"role":"user","content":PROMPT}],[],None)
                    if receipt.get("reported_cost_usd")!="0" or receipt.get("route")!="openrouter/free":raise ValueError("Unverified zero-cost model")
                    p=validate_project(answer);result={"project":p,"manifest":manifest(p),"preview":make_preview(p),"model":name,"receipt":receipt}
                state="complete"
            except ResearchInsufficient as error:state="unavailable";result={"message":str(error)}
            except public_web.WebUnavailable as error:state="unavailable";result={"message":str(error)+" This source attempt was consumed."}
            except Exception:
                state="unavailable";result={"message":"Live service did not complete. No result fabricated; budget was consumed."}
                if kind=="research":
                    with self.db() as d:row=d.execute("SELECT result FROM runs WHERE session=? AND kind='research' AND state='running'",(sid,)).fetchone()
                    register=recover_research_register(row["result"]) if row and row["result"] else None
                    if register:state="complete";result=register
            with self.db() as d:
                d.execute("BEGIN IMMEDIATE")
                if realtime.work_cancelled(d,sid,kind):state="interrupted";result={"message":"Work stopped; no new artifact published."}
                d.execute("UPDATE runs SET state=?,result=? WHERE session=? AND kind=? AND state='running'",(state,canonical(result),sid,kind))

def server(demo,port,bind="127.0.0.1",secure=False,public_origin=None,request_window=None,reviewed_realtime_origin=None):
    # The proxy contract must be verified before public activation. No forwarding
    # header or peer IP is used for trust or tracking.
    if bind not in ("127.0.0.1","0.0.0.0"):raise ValueError("Unsupported judge bind")
    if bind!="127.0.0.1" and (not secure or not public_origin):raise ValueError("Public judge requires a secure cookie and reviewed HTTPS public origin")
    public=origin_authority(public_origin) if public_origin is not None else None
    if public and not secure:raise ValueError("Public HTTPS origin requires a secure guest cookie")
    if reviewed_realtime_origin is not None and (not public or reviewed_realtime_origin!=public_origin or not secure or not demo.realtime.adapter):raise ValueError("Realtime public origin must match the explicitly reviewed secure server and configured relay.")
    if public and demo.realtime.adapter and reviewed_realtime_origin!=public_origin:raise ValueError("Realtime public transport requires explicit separate review.")
    limiter=request_window or GuestRequestWindow()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def setup(self):super().setup();self.connection.settimeout(8)
        def send(self,status,value,typ="application/json",extra=None):
            data=value if isinstance(value,bytes) else canonical(value).encode()
            self.send_response(status);self.send_header("Content-Type",typ);self.send_header("Content-Length",str(len(data)))
            for k,v in {"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer","Content-Security-Policy":"default-src 'none'; img-src 'self' blob:; media-src blob:; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'"+(" wss://"+public[1] if reviewed_realtime_origin else "")+"; frame-src 'self' blob:; form-action 'none'; base-uri 'none'; frame-ancestors 'none'","Permissions-Policy":"camera=(), geolocation=(), payment=(), microphone=(self)"}.items():self.send_header(k,v)
            for k,v in (extra or {}).items():self.send_header(k,v)
            self.end_headers()
            try:self.wfile.write(data)
            except (BrokenPipeError,ConnectionResetError):pass
        def expected_origin(self):
            return public if public else ("http://127.0.0.1:"+str(self.server.server_port),"127.0.0.1:"+str(self.server.server_port))
        def host(self):
            origin,authority=self.expected_origin()
            if self.headers.get_all("Host")!=[authority]:raise Rejected("Host not admitted.",403)
            return origin
        def origin(self,required=True):
            expected=self.host()
            values=self.headers.get_all("Origin")
            if (required and values!=[expected]) or (not required and values not in (None,[expected])):
                raise Rejected("Origin mismatch",403)
            fetch=self.headers.get_all("Sec-Fetch-Site")
            if fetch not in (None,["same-origin"],["none"]):raise Rejected("Cross-origin API request refused.",403)
        def sid(self,optional=False):
            sid=cookie_sid(self.headers)
            if not sid or not demo.exists(sid):
                if optional:return None
                raise Rejected("Begin a fresh demo session.",401)
            limiter.check(sid,self.command)
            return sid
        def body_size(self,maximum):
            values=self.headers.get_all("Content-Length") or []
            if self.headers.get("Transfer-Encoding") is not None or len(values)!=1 or not values[0].isdigit():
                raise Rejected("Invalid request body framing.")
            size=int(values[0])
            if not 0<size<=maximum:raise Rejected("Invalid request body.")
            return size
        def read_json(self,size):
            data=self.rfile.read(size)
            if len(data)!=size:raise Rejected("Incomplete request body.")
            def exact_object(pairs):
                out=dict(pairs)
                if len(out)!=len(pairs):raise Rejected("Duplicate request field.")
                return out
            return json.loads(data,object_pairs_hook=exact_object,parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Invalid number")))
        def reply_error(self,e):
            extra={"Retry-After":str(e.retry_after)} if getattr(e,"retry_after",None) is not None else None
            self.send(e.status,{"error":str(e)},extra=extra)
        def do_GET(self):
            if self.path=="/api/realtime":
                self.protocol_version="HTTP/1.1";self.close_connection=True
            try:
                self.host()
                if self.path.startswith("/api/"):self.origin(required=False)
                if self.path=="/api/realtime":
                    self.origin();sid=self.sid()
                    if not demo.realtime.adapter:raise Rejected("Live voice is not configured.",503)
                    if self.headers.get("Transfer-Encoding") is not None or self.headers.get_all("Content-Length") not in (None,["0"]):raise Rejected("WebSocket upgrade must not contain a request body.",400)
                    return realtime.serve(self,demo.realtime,sid,require_ticket=bool(public))
                static={"/":("judge.html","text/html; charset=utf-8"),"/judge.js":("judge.js","application/javascript"),"/judge-realtime.js":("judge-realtime.js","application/javascript"),"/judge-composer-menu.js":("judge-composer-menu.js","application/javascript"),"/judge-work-search.js":("judge-work-search.js","application/javascript"),"/judge.css":("judge.css","text/css"),"/pocket-turn.js":("pocket-turn.js","application/javascript"),"/voice-draft.js":("voice-draft.js","application/javascript"),"/judge-voice-workspace.js":("judge-voice-workspace.js","application/javascript"),"/judge-recorded-voice.js":("judge-recorded-voice.js","application/javascript"),"/judge-conversation-voice.js":("judge-conversation-voice.js","application/javascript"),"/judge-mic-worklet.js":("judge-mic-worklet.js","application/javascript"),"/judge-handsfree.js":("judge-handsfree.js","application/javascript"),"/judge-locales.js":("judge-locales.js","application/javascript"),"/phantom-character.webp":("phantom-character.webp","image/webp"),"/phantom-avatar.webp":("phantom-avatar.webp","image/webp")}
                if self.path in static:
                    name,typ=static[self.path];return self.send(200,Path(__file__).with_name(name).read_bytes(),typ)
                if self.path=="/api/sample":
                    p=validate_project(canonical(PREPARED))
                    with demo.db() as d:
                        d.execute("BEGIN")
                        availability=demo.chat.state(d,"");voice=demo.voice.state(d,"");rt=demo.realtime.availability(d)
                        lanes=demo.lane_availability(d,"",availability,voice)
                        build_available=lanes["build"]["available"]
                    return self.send(200,{"identity":{"kind":"guest","account_authenticated":False,"owner_authority":False},**rt,"recorded_voice_enabled":voice["recorded_voice_enabled"],"recorded_voice_available":voice["recorded_voice_available"],"recorded_voice_remaining":voice["recorded_voice_remaining"],"chat_available":availability["chat_available"],"chat_remaining":availability["chat_remaining"],"chat_input_max_bytes":availability["chat_input_max_bytes"],"chat_completion_limit":availability["chat_completion_limit"],"chat_prompt_limit":availability["chat_prompt_limit"],"project":p,"manifest":manifest(p),"preview":make_preview(p),"label":"Prepared sample; not model-generated.","model_enabled":bool(demo.chat.model or demo.model),"build_provider":"muse-spark-1.3" if demo.chat.model else "openrouter/free" if demo.model else None,"build_available":build_available,"lanes":lanes,"web_sources":public_web.catalog(),"browser_enabled":notes_browser.available(),"chat_enabled":bool(demo.chat.model)})
                if self.path=="/api/sample.zip":return self.send(200,archive(PREPARED),"application/zip",{"Content-Disposition":"attachment; filename=prepared-project.zip"})
                if self.path=="/api/state":return self.send(200,demo.state(self.sid()))
                if self.path.startswith("/api/images/"):
                    match=re.fullmatch(r"/api/images/([a-f0-9]{32})(/download)?",self.path)
                    if not match:raise Rejected("Image unavailable.",404)
                    meta,data=images.read_image(demo.db,self.sid(),match.group(1))
                    return self.send(200,data,meta["mime"],{"Content-Disposition":("attachment" if match.group(2) else "inline")+'; filename="'+meta["name"]+'"'})
                if self.path=="/api/browser.jpg":return self.send(200,demo.browser_image(self.sid()),"image/jpeg",{"Content-Disposition":"inline; filename=phantom-notes.jpg"})
                if self.path=="/api/node-preview.zip":
                    r=demo.state(self.sid())["runs"].get("build",{})
                    if r.get("state")!="complete":raise Rejected("Completed site unavailable for this session.",404)
                    artifact=r["result"];m=artifact.get("manifest",{})
                    if m.get("format")!="phantom-multipage-static/v3":raise Rejected("Local Node preview kit requires a completed multipage site.",404)
                    try:
                        if site_manifest(artifact["project"],m["generation"])!=m:raise ValueError("Manifest mismatch")
                        payload=node_preview_archive(artifact["project"],m["generation"])
                    except (InvalidProject,ValueError,TypeError,KeyError,OSError):raise Rejected("Site evidence mismatch.",409)
                    return self.send(200,payload,"application/zip",{"Content-Disposition":"attachment; filename=phantom-node-preview.zip"})
                if self.path.startswith("/api/site/"):
                    # No decode, arbitrary path, query, file read, share token or external URL.
                    match=re.fullmatch(r"/api/site/([a-z][a-z0-9-]{0,31}\.html|style\.css|brand\.svg)",self.path)
                    if not match:raise Rejected("Site page unavailable.",404)
                    r=demo.state(self.sid())["runs"].get("build",{})
                    if r.get("state")!="complete":raise Rejected("Site unavailable for this session.",404)
                    artifact=r["result"]
                    if artifact.get("manifest",{}).get("format")!="phantom-multipage-static/v3":raise Rejected("Site unavailable for this session.",404)
                    project=artifact["project"];generation=artifact["manifest"]["generation"]
                    try:verified=site_manifest(project,generation)
                    except (InvalidProject,ValueError,TypeError,KeyError):raise Rejected("Site evidence mismatch.",409)
                    if verified!=artifact["manifest"]:raise Rejected("Site evidence mismatch.",409)
                    name=match.group(1)
                    if name not in project["files"]:raise Rejected("Site page unavailable.",404)
                    mime="text/html; charset=utf-8" if name.endswith(".html") else "text/css; charset=utf-8" if name=="style.css" else "image/svg+xml"
                    policy="default-src 'none'; script-src 'none'; connect-src 'none'; style-src 'self'; img-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
                    return self.send(200,project["files"][name].encode(),mime,{"Content-Security-Policy":policy})
                if self.path in ("/api/research-synthesis.md","/api/research-synthesis.pdf"):
                    kind="pdf" if self.path.endswith(".pdf") else "md";payload=demo.research_report(self.sid(),kind,True)
                    return self.send(200,payload,"application/pdf" if kind=="pdf" else "text/markdown; charset=utf-8",{"Content-Disposition":"attachment; filename=phantom-grounded-synthesis."+kind})
                if self.path in ("/api/research-report.md","/api/research-report.pdf"):
                    kind="pdf" if self.path.endswith(".pdf") else "md";payload=demo.research_report(self.sid(),kind)
                    return self.send(200,payload,"application/pdf" if kind=="pdf" else "text/markdown; charset=utf-8",{"Content-Disposition":"attachment; filename=phantom-research-report."+kind})
                if self.path in ("/api/web.md","/api/web.jpg"):
                    sid=self.sid()
                    with demo.db() as d:row=d.execute("SELECT result FROM runs WHERE session=? AND kind='web' AND state='complete'",(sid,)).fetchone()
                    if not row:raise Rejected("Completed public source unavailable.",404)
                    data=json.loads(row["result"])
                    if self.path.endswith(".md"):return self.send(200,data["content"].encode(),"text/markdown; charset=utf-8",{"Content-Disposition":"attachment; filename=phantom-public-source.md"})
                    if not data.get("jpeg") or not data.get("receipt",{}).get("rendered"):raise Rejected("Restricted capture unavailable.",404)
                    image=base64.b64decode(data["jpeg"],validate=True)
                    if hashlib.sha256(image).hexdigest()!=data["receipt"].get("render_sha256"):raise Rejected("Capture evidence mismatch.",409)
                    return self.send(200,image,"image/jpeg")
                if self.path.startswith("/api/build/revisions/"):
                    match=re.fullmatch(r"/api/build/revisions/([0-8])\.zip",self.path)
                    if not match:raise Rejected("Revision unavailable.",404)
                    data,meta=revisions.revision_package(demo.db,self.sid(),int(match.group(1)))
                    return self.send(200,data,"application/zip",{"Content-Disposition":"attachment; filename=phantom-project-v"+str(meta["version"])+".zip","X-Phantom-SHA256":meta["zip_sha256"]})
                if self.path in ("/api/research.md","/api/build.zip"):
                    kind="research" if self.path.endswith(".md") else "build";sid=self.sid();r=demo.state(sid)["runs"].get(kind,{})
                    if r.get("state")!="complete":raise Rejected("Completed artifact unavailable.",404)
                    data=r["result"]
                    if kind=="research":return self.send(200,data["content"].encode(),"text/markdown; charset=utf-8",{"Content-Disposition":"attachment; filename=phantom-sources.md"})
                    if data.get("project_revision"):
                        payload,meta=revisions.revision_package(demo.db,sid,data["project_revision"]["version"])
                        return self.send(200,payload,"application/zip",{"Content-Disposition":"attachment; filename=phantom-project-v"+str(meta["version"])+".zip","X-Phantom-SHA256":meta["zip_sha256"]})
                    payload=site_archive(data["project"],data["manifest"]["generation"]) if data.get("manifest",{}).get("format")=="phantom-multipage-static/v3" else archive(validate_project(canonical(data["project"])),generation=data.get("manifest",{}).get("generation"))
                    return self.send(200,payload,"application/zip",{"Content-Disposition":"attachment; filename=phantom-project.zip"})
                raise Rejected("Not found.",404)
            except (Rejected,ChatRejected,AdmissionRejected,ThreadRejected,images.ImageRefused,revisions.RevisionRejected) as e:return self.reply_error(e)
            except sqlite3.Error:return self.send(503,{"error":"Guest service temporarily unavailable. Refresh manually."})
        def do_POST(self):
            try:
                self.origin()
                if self.path=="/api/realtime-ticket":
                    if not reviewed_realtime_origin:raise Rejected("Public live voice is not configured.",503)
                    sid=self.sid();return self.send(200,demo.realtime.issue_ticket(sid,self.read_json(self.body_size(512))))
                if self.path in ("/api/voice-work","/api/voice-work/stop"):
                    sid=self.sid();body=self.read_json(self.body_size(10000))
                    if self.path.endswith("/stop"):
                        if not isinstance(body,dict) or set(body)!={"kind","thread_id","consent"} or body["consent"] is not True:raise Rejected("Review the exact work stop request.")
                        with demo.db() as d:
                            d.execute("BEGIN IMMEDIATE");result=realtime.cancel_work(d,sid,body["thread_id"],body["kind"])
                        return self.send(200,result)
                    if not isinstance(body,dict) or set(body)-{"mode"}!={"kind","thread_id","brief","consent"} or body["consent"] is not True or body["kind"] not in ("build","research") or ("mode" in body and (body["kind"]!="build" or body["mode"]!="multipage")):raise Rejected("Review a static project or scholarly topic in this conversation.")
                    demo.submit(sid,body["kind"],body["brief"],multipage=body.get("mode")=="multipage",thread_id=body["thread_id"],voice_work=True)
                    return self.send(202,{"ok":True})
                if self.path=="/api/images":
                    size=self.body_size(images.MAX_BYTES);sid=self.sid()
                    if self.headers.get_all("X-Phantom-Image-Consent")!=["yes"]:raise Rejected("Confirm saving the selected image.")
                    names=self.headers.get_all("X-Phantom-Image-Name") or [];threads=self.headers.get_all("X-Phantom-Thread") or [];types=self.headers.get_all("Content-Type") or []
                    if len(names)!=1 or len(threads)!=1 or len(types)!=1:raise Rejected("Invalid image metadata.")
                    with demo.db() as d:require_thread(d,sid,threads[0])
                    if not images.DECODE_SLOT.acquire(blocking=False):raise Rejected("Image service busy. Review the file and try again.",429)
                    try:
                        raw=self.rfile.read(size)
                        if len(raw)!=size:raise Rejected("Incomplete image.")
                        name=images.safe_name(names[0],types[0]);data,w,h=images.normalize(raw,types[0]);result=images.save_image(demo.db,sid,threads[0],name,types[0],data,w,h)
                        return self.send(201,result)
                    finally:images.DECODE_SLOT.release()
                if self.path=="/api/voice":
                    size=self.body_size(MAX_AUDIO_BYTES)
                    sid=self.sid()
                    if not demo.voice.adapter:raise Rejected("Recorded voice unavailable.",503)
                    if self.headers.get_all("X-Phantom-Voice-Consent")!=["yes"] or self.headers.get_all("Content-Type")!=["audio/wav"] or not 46<=size<=MAX_AUDIO_BYTES:raise Rejected("Review a bounded WAV recording and consent first.")
                    request_ids=self.headers.get_all("X-Phantom-Voice-Request") or []
                    if len(request_ids)!=1:raise Rejected("Invalid recording request identity.")
                    request_id=request_ids[0]
                    audio=self.rfile.read(size)
                    if len(audio)!=size:raise Rejected("Incomplete recording.")
                    return self.send(200,demo.voice.transcribe(sid,request_id,audio))
                size=self.body_size(22000 if self.path=="/api/build/revise" else MAX_CHAT_BODY_BYTES if self.path=="/api/chat" else 10000 if self.path=="/api/build" else 4096 if self.path=="/api/web" else 3000 if self.path in ("/api/research","/api/research-synthesis") else 128)
                if self.headers.get_all("Content-Type")!=["application/json"]:raise Rejected("Invalid request body.")
                body=self.read_json(size)
                if self.path=="/api/session":
                    if body!={}:raise Rejected("Only an empty session request is accepted.")
                    sid=self.sid(optional=True)
                    if sid is None:sid=demo.session()
                    return self.send(200,{"ok":True,"identity":{"kind":"guest","account_authenticated":False,"owner_authority":False}},"application/json",{"Set-Cookie":"phantom_demo="+sid+"; Path=/; HttpOnly; SameSite=Strict"+("; Secure" if secure else "")})
                if self.path=="/api/images/remove":
                    if not isinstance(body,dict) or set(body)!={"id","consent"} or body["consent"] is not True or not isinstance(body["id"],str) or not re.fullmatch(r"[a-f0-9]{32}",body["id"]):raise Rejected("Confirm removing the saved image.")
                    return self.send(200,images.remove_image(demo.db,self.sid(),body["id"]))
                if self.path=="/api/threads":
                    if body!={}:raise Rejected("Only an empty conversation request is accepted.")
                    sid=self.sid()
                    with demo.db() as d:
                        d.execute("BEGIN IMMEDIATE");tid=create_thread(d,sid)
                    return self.send(201,{"ok":True,"thread_id":tid})
                if self.path=="/api/chat":
                    if not isinstance(body,dict) or set(body)-{"locale","thread_id","source_sha256"} not in ({"request_id","text","include_history","consent"},{"request_id","text","include_history","consent","history_scope"}) or body["consent"] is not True:raise Rejected("Review the text and consent first.")
                    sid=self.sid();thread_id=body.get("thread_id","main")
                    with demo.db() as d:require_thread(d,sid,thread_id)
                    if body["include_history"] is True:
                        marker=body.get("history_scope")
                        if not isinstance(marker,str) or not hmac.compare_digest(marker,history_scope(sid,thread_id)):raise Rejected("Review the history choice for this session again.",403)
                    if demo.chat.admit(sid,body["request_id"],body["text"],body["include_history"],body.get("locale"),thread_id,source_sha256=body.get("source_sha256")):threading.Thread(target=demo.chat.run,args=(sid,body["request_id"]),daemon=True).start()
                    return self.send(202,{"ok":True,"request_id":body["request_id"]})
                if self.path=="/api/web":
                    if not isinstance(body,dict) or set(body)-{"thread_id","question"}!={"source_id","consent"} or body["consent"] is not True:raise Rejected("Review and consent to the exact public source.")
                    demo.submit(self.sid(),"web",body["source_id"],thread_id=body.get("thread_id","main"),question=body.get("question"));return self.send(202,{"ok":True})
                if self.path=="/api/research-synthesis":
                    if not isinstance(body,dict) or set(body)!={"packet_sha256","source_register_sha256","consent"} or body['consent'] is not True:raise Rejected("Review the exact evidence and consent to one model turn first.")
                    sid=self.sid();ident,admitted=demo.chat.admit_synthesis(sid,body['packet_sha256'],body['source_register_sha256'])
                    if admitted:threading.Thread(target=demo.chat.run,args=(sid,ident),daemon=True).start()
                    return self.send(202,{"ok":True,"request_id":ident})
                if self.path=="/api/research":
                    if not isinstance(body,dict) or set(body)-{"thread_id"}!={"topic","consent"} or body["consent"] is not True or not isinstance(body["topic"],str):raise Rejected("Review the public scholarly topic and consent first.")
                    demo.submit(self.sid(),"research",body["topic"],thread_id=body.get("thread_id","main"));return self.send(202,{"ok":True})
                if self.path=="/api/build/revise":
                    return self.send(200,revisions.revise(demo.db,self.sid(),body))
                if self.path=="/api/build":
                    if not isinstance(body,dict) or set(body)-{"thread_id"} not in ({"description","consent"},{"description","consent","mode"}) or body["consent"] is not True or not isinstance(body["description"],str) or ("mode" in body and body["mode"]!="multipage"):raise Rejected("Review the static project description and consent first.")
                    demo.submit(self.sid(),"build",body["description"],multipage=body.get("mode")=="multipage",thread_id=body.get("thread_id","main"));return self.send(202,{"ok":True})
                if self.path=="/api/run":
                    if not isinstance(body,dict) or set(body)-{"thread_id"}!={"kind","consent"} or body["consent"] is not True:raise Rejected("Review the fixed public workload and consent first.")
                    demo.submit(self.sid(),body["kind"],thread_id=body.get("thread_id","main"));return self.send(202,{"ok":True})
                raise Rejected("Not found.",404)
            except (Rejected,ChatRejected,AdmissionRejected,ThreadRejected,images.ImageRefused,revisions.RevisionRejected) as e:return self.reply_error(e)
            except sqlite3.Error:return self.send(503,{"error":"Guest service temporarily unavailable. Review state before another request."})
            except (ValueError,TypeError,UnicodeError):return self.send(400,{"error":"Invalid request."})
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
    p=argparse.ArgumentParser();p.add_argument("--state",required=True);p.add_argument("--port",type=int,default=8081);p.add_argument("--bind",default="127.0.0.1",choices=("127.0.0.1","0.0.0.0"));p.add_argument("--secure-cookie",action="store_true");p.add_argument("--public-origin",help="Explicit reviewed public HTTPS origin; required for nonloopback bind");p.add_argument("--connector");g=p.add_mutually_exclusive_group();g.add_argument("--muse-connector",help="Reviewed exact Fly custom API connector base");g.add_argument("--enable-muse",action="store_true",help="Private loopback-only direct credential test");p.add_argument("--enable-recorded-voice",action="store_true",help="Explicitly enable reviewed ASR route on the same custom connector");plans=p.add_mutually_exclusive_group();plans.add_argument("--enable-agent-plans",dest="enable_agent_plans",action="store_true",help="Reviewed single-call structured proposals; no automatic execution (default)");plans.add_argument("--disable-agent-plans",dest="enable_agent_plans",action="store_false",help="Explicit compatibility mode for a provider without structured proposals");p.set_defaults(enable_agent_plans=True);fair=p.add_mutually_exclusive_group();fair.add_argument("--judge-fair-shares",type=int,choices=range(MIN_FAIR_SHARES,MAX_FAIR_SHARES+1),default=DEFAULT_FAIR_SHARES,help="Number of fair guest cost/admission shares of unchanged total judge budget (default 4)");fair.add_argument("--judge-legacy-limits",action="store_true",help="Explicit legacy compatibility mode, not a model limit");p.add_argument("--voice-session-cap",type=int,choices=(2,8),default=2,help="Legacy compatibility mode only; fair policy uses shared judge quota");p.add_argument("--enable-public-web",action="store_true");p.add_argument("--enable-realtime-voice",action="store_true",help="Private reviewed loopback realtime voice only");p.add_argument("--reviewed-realtime-public-origin",help="Exact HTTPS public origin; enable only after separate hosting and provider verification");p.add_argument("--realtime-session-seconds",type=int,default=realtime.DEFAULT_SECONDS,help="Operator review duration policy, funded from existing $5 ledger");args=p.parse_args()
    if args.bind!="127.0.0.1" and (not args.secure_cookie or not args.public_origin):raise SystemExit("Public judge requires secure cookie and an explicitly reviewed HTTPS origin.")
    if args.public_origin:
        try:origin_authority(args.public_origin)
        except ValueError as e:raise SystemExit(str(e)) from None
        if not args.secure_cookie:raise SystemExit("Public HTTPS origin requires secure cookie.")
    if args.enable_recorded_voice and not args.muse_connector:raise SystemExit("Recorded voice requires the reviewed custom connector.")
    if args.enable_muse and args.bind!="127.0.0.1":raise SystemExit("Direct Muse credential mode is private loopback only.")
    if args.reviewed_realtime_public_origin and (not args.enable_realtime_voice or not args.secure_cookie or args.reviewed_realtime_public_origin!=args.public_origin):raise SystemExit("Reviewed realtime public origin must exactly match secure public origin and explicit relay enablement.")
    if args.enable_realtime_voice and (args.bind!="127.0.0.1" or args.public_origin) and (not args.reviewed_realtime_public_origin or args.reviewed_realtime_public_origin!=args.public_origin):raise SystemExit("Realtime provider requires separate public transport/auth review.")
    os.umask(0o077);root=Path(args.state);root.mkdir(mode=0o700,parents=True,exist_ok=True)
    if root.is_symlink() or root.stat().st_mode&0o077 or (root/"owner.cap").exists() or (root/"phantom.sqlite").exists():raise SystemExit("Use a new private judge-only directory.")
    path=root/"judge-demo.sqlite"
    if path.is_symlink():raise SystemExit("Judge state cannot be a link.")
    with (root/"judge.lock").open("a") as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        chat_model=MuseAdapter(gateway=args.muse_connector) if args.muse_connector else MuseAdapter(os.environ.get("PHANTOM_MUSE_API_KEY")) if args.enable_muse else None
        voice_model=MuseVoiceAdapter(args.muse_connector) if args.enable_recorded_voice else None
        rt_adapter=realtime.RealtimeAdapter(os.environ.get("PHANTOM_MUSE_REALTIME_KEY")) if args.enable_realtime_voice else None
        demo=Demo(path,model=GatewayModel(args.connector) if args.connector else None,chat_model=chat_model,voice_model=voice_model,web_fetch=public_web.fetch_page if args.enable_public_web else None,voice_session_cap=args.voice_session_cap,agent_plans=args.enable_agent_plans,fair_shares=None if args.judge_legacy_limits else args.judge_fair_shares,realtime_adapter=rt_adapter,realtime_seconds=args.realtime_session_seconds)
        server(demo,args.port,args.bind,args.secure_cookie,args.public_origin,reviewed_realtime_origin=args.reviewed_realtime_public_origin).serve_forever()
if __name__=="__main__":main()
