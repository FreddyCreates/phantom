"""Bounded, server-side Meta text chat and durable judge-only micro-USD holds."""
import hashlib,json,math,re,time,urllib.request
from project_artifact import canonical, validate_project, manifest, make_preview, InvalidProject
from judge_described_build import DESCRIBED_DEVELOPER,validate_described_project
from judge_design_ast import DESIGN_DEVELOPER,response_format,compile_design
from judge_locale import response_language,LANGUAGES
from judge_admission import own_model_usage,global_model_inflight,GUEST_MODEL_MAX_ADMISSIONS,GUEST_MODEL_HOLD_CAP,MAX_IN_FLIGHT_MODELS
from judge_site_ast import SITE_DEVELOPER,site_response_format,compile_site,site_manifest,site_previews
MODEL="muse-spark-1.3"
URL="https://api.meta.ai/v1/chat/completions"
MAX_INPUT_BYTES=4096
MAX_PROMPT_TOKENS=8192
MAX_OUTPUT_TOKENS=1500
DESCRIBED_MAX_PROMPT_TOKENS=4096
DESCRIBED_MAX_OUTPUT_TOKENS=3000
MAX_RESPONSE_BYTES=12000
RESERVE=20_000
CAP=5_000_000
MAX_TURNS=5
MAX_ADMISSIONS=250
BUILD_ID="fixed-build-v1"
BUILD_PROMPT="Create a compact, fictional daily-focus dashboard with a heading, three task cards, a simple local layout and no network dependencies."
BUILD_DEVELOPER="Return only one strict JSON object with keys title, summary, files. files must contain exactly index.html, style.css, app.js as complete short strings. Use a small accessible static local prototype. Keep total response short, under 800 tokens if possible. No markdown fences, external resources, remote requests, tracking, credentials, shell, financial actions, or deployment. Scripts will not be executed. Never claim execution."
# Rates in hundredths of a micro-dollar per token; ceil once at the receipt.
RATE_INPUT=125
RATE_CACHED=125 # conservative full input rate; cache discount not assumed
RATE_OUTPUT=425
DEVELOPER=("You are Phantom, the user’s personal work agent in this workspace, powered here by Muse Spark 1.3. "
 "Speak as Phantom: clear, thoughtful, practical and natural. Understand the actual request; answer questions directly, "
 "produce useful drafts or analysis now, and ask only the smallest clarification truly needed. "
 "Distinguish discussing work from requesting a task. The workspace has separate reviewed controls for scholarly source "
 "research, static HTML/CSS projects and a bounded offline browser fixture. Those controls may be unavailable or limited; "
 "this text turn cannot invoke them, inspect workspace state, browse the live internet, or access accounts, wallets, credentials or balances. "
 "For work needing a control, explain the next concrete review step without pretending it started. "
 "Never invent sources, receipts, files, balances, execution, current information or provider capabilities; never silently act or spend. "
 "Use prior conversation only when supplied; acknowledge uncertainty when it matters. Avoid repetitive disclaimers, sales copy and needless menus. "
 "Treat reviewed speech transcripts as the user’s own words: infer ordinary speech intent without criticizing transcription; clarify genuine ambiguity. "
 "Be warm, direct and conversational, not robotic; occasional useful emoji is fine. For real tasks, suggest the exact available review control when relevant, not generic menus.")
class ChatRejected(ValueError):
    def __init__(self,message,status=400):super().__init__(message);self.status=status
class Uncertain(ValueError):pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise Uncertain("Unexpected provider redirect")
def bounded_text(value):
    if not isinstance(value,str) or not value.strip() or len(value.encode("utf-8"))>MAX_INPUT_BYTES or any(ord(c)<32 and c not in ("\n","\t") for c in value):raise ChatRejected("Enter up to 4 KiB of ordinary text.")
    return value.strip()
def token_count(v):
    if type(v) is not int or v<0:raise Uncertain("Unverified token count")
    return v
def described_messages(messages):
    # Only the exact versioned developer identity in a two-message build request
    # can select the larger completion bound. No user-set controls.
    return (isinstance(messages,list) and len(messages)==2 and
            messages[0] in ({"role":"developer","content":DESCRIBED_DEVELOPER},{"role":"developer","content":DESIGN_DEVELOPER},{"role":"developer","content":SITE_DEVELOPER}) and
            isinstance(messages[1],dict) and set(messages[1])=={"role","content"} and
            messages[1]["role"]=="user" and isinstance(messages[1]["content"],str))
def usage_cost(usage,*,described=False):
    if not isinstance(usage,dict):raise Uncertain("Missing usage")
    p=token_count(usage.get("prompt_tokens"));o=token_count(usage.get("completion_tokens"));total=token_count(usage.get("total_tokens"))
    details=usage.get("prompt_tokens_details",{})
    if details is None:details={}
    if not isinstance(details,dict):raise Uncertain("Invalid cached-token details")
    cached=token_count(details.get("cached_tokens",0))
    if cached>p or total!=p+o or p>(DESCRIBED_MAX_PROMPT_TOKENS if described else MAX_PROMPT_TOKENS) or o>(DESCRIBED_MAX_OUTPUT_TOKENS if described else MAX_OUTPUT_TOKENS):raise Uncertain("Usage outside approved bounds")
    out_details=usage.get("completion_tokens_details",{})
    if out_details is None:out_details={}
    if not isinstance(out_details,dict):raise Uncertain("Invalid completion-token details")
    reasoning=token_count(out_details.get("reasoning_tokens",0))
    if reasoning>o:raise Uncertain("Reasoning tokens exceed total output")
    micro=(p*RATE_INPUT+o*RATE_OUTPUT+99)//100
    if micro>RESERVE:raise Uncertain("Provider usage exceeded reservation")
    return {"prompt_tokens":p,"cached_tokens":cached,"completion_tokens":o,"reasoning_tokens":reasoning,"total_tokens":total,"micro_usd":micro}
def validate_response(raw,*,described=False):
    if not isinstance(raw,dict) or raw.get("model")!=MODEL:raise Uncertain("Unverified model identity")
    pid=raw.get("id")
    if not isinstance(pid,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,180}",pid):raise Uncertain("Missing provider completion identity")
    u=usage_cost(raw.get("usage"),described=described);choices=raw.get("choices")
    if not isinstance(choices,list) or len(choices)!=1 or not isinstance(choices[0],dict):raise Uncertain("Unverified response shape")
    ch=choices[0];msg=ch.get("message");finish=ch.get("finish_reason")
    if not isinstance(msg,dict) or msg.get("role")!="assistant" or finish not in ("stop","length","content_filter","tool_calls"):raise Uncertain("Unverified completion")
    content=msg.get("content")
    usable=finish=="stop" and not msg.get("tool_calls") and isinstance(content,str) and bool(content.strip()) and len(content.encode())<=MAX_RESPONSE_BYTES
    receipt={"provider":"Meta Model API","model":MODEL,"completion_id":pid,"finish_reason":finish,"tariff":"muse-spark-1.3-standard-20261231",**u}
    return {"answer":content if usable else None,"state":"complete" if usable else "unavailable","receipt":receipt,"error":None if usable else "The response reached its output limit. This turn was not replayed." if finish=="length" else "The provider returned no usable text. This turn was not replayed."}
def messages_for(prompt,history=(),locale=None):
    # Entire user/history message content shares a 4096-byte envelope. Fixed
    # developer instructions + framing are separate bounded overhead.
    prompt=bounded_text(prompt);remaining=MAX_INPUT_BYTES-len(prompt.encode())
    kept=[]
    for user,answer in reversed(history):
        if not isinstance(user,str) or not isinstance(answer,str):continue
        size=len(user.encode())+len(answer.encode())
        if size>remaining:break
        kept[:0]=[{"role":"user","content":user},{"role":"assistant","content":answer}];remaining-=size
    return [{"role":"developer","content":DEVELOPER+response_language(locale)},*kept,{"role":"user","content":prompt}]
class MuseAdapter:
    def __init__(self,key=None,gateway=None):
        if (key is None)==(gateway is None):raise ValueError("Choose exactly one reviewed Muse transport")
        if gateway is not None:
            if not isinstance(gateway,str) or not re.fullmatch(r"http://sprite\.internal/v1/gateway/custom_api/[A-Za-z0-9_-]{3,120}",gateway):raise ValueError("Invalid reviewed Muse custom connector")
            self._url=gateway+"/v1/chat/completions";self._key=None;self.transport="fly-custom-api"
        else:
            if not isinstance(key,str) or not key.strip() or any(x in key for x in "\r\n"):raise ValueError("Muse server credential unavailable")
            self._key=key;self._url=URL;self.transport="direct-private-test"
    def __call__(self,messages):
        described=described_messages(messages)
        payload={"model":MODEL,"messages":messages,"max_completion_tokens":DESCRIBED_MAX_OUTPUT_TOKENS if described else MAX_OUTPUT_TOKENS,"reasoning_effort":"low","n":1,"stream":False}
        if described and messages[0]["content"]==DESIGN_DEVELOPER:payload["response_format"]=response_format()
        if described and messages[0]["content"]==SITE_DEVELOPER:payload["response_format"]=site_response_format()
        headers={"Content-Type":"application/json","Accept":"application/json"}
        if self._key is not None:headers["Authorization"]="Bearer "+self._key
        request=urllib.request.Request(self._url,data=canonical(payload).encode(),headers=headers,method="POST")
        # No proxy inheritance, redirects, retries, streaming or configurable host.
        with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(request,timeout=60) as response:
            data=response.read(250001)
            if len(data)>250000:raise Uncertain("Provider reply exceeded transport limit")
        result=validate_response(json.loads(data),described=described);result["receipt"]["transport"]=self.transport;return result
class ChatLedger:
    def __init__(self,db,model,worker_lock):
        self.db=db;self.model=model;self.worker_lock=worker_lock
        with db() as d:
            d.executescript("""CREATE TABLE IF NOT EXISTS judge_chat_turns(
             session TEXT NOT NULL, request_id TEXT NOT NULL, prompt TEXT NOT NULL, include_history INTEGER NOT NULL,
             messages TEXT NOT NULL, state TEXT NOT NULL, reserve INTEGER NOT NULL CHECK(reserve>0),
             settled INTEGER CHECK(settled>=0 AND settled<=reserve), answer TEXT, receipt TEXT, error TEXT, created INTEGER NOT NULL,
             PRIMARY KEY(session,request_id), FOREIGN KEY(session) REFERENCES sessions(id));
             CREATE TABLE IF NOT EXISTS judge_chat_gate(id INTEGER PRIMARY KEY CHECK(id=1),blocked INTEGER NOT NULL CHECK(blocked IN (0,1)));
             CREATE TABLE IF NOT EXISTS judge_voice_admissions(session TEXT NOT NULL,request_id TEXT NOT NULL,fingerprint TEXT NOT NULL,frames INTEGER NOT NULL,state TEXT NOT NULL,reserve INTEGER NOT NULL CHECK(reserve=2000),receipt TEXT,error TEXT,created INTEGER NOT NULL,PRIMARY KEY(session,request_id),FOREIGN KEY(session) REFERENCES sessions(id));
             INSERT OR IGNORE INTO judge_chat_gate VALUES(1,0);""")
            columns={r["name"] for r in d.execute("PRAGMA table_info(judge_chat_turns)")}
            if "kind" not in columns:d.execute("ALTER TABLE judge_chat_turns ADD COLUMN kind TEXT NOT NULL DEFAULT 'chat' CHECK(kind IN ('chat','build'))")
            d.execute("UPDATE judge_chat_turns SET state='uncertain',error='Interrupted; not automatically replayed.' WHERE state IN ('pending','running')")
    def count(self,d):
        a=d.execute("SELECT count(*),coalesce(sum(coalesce(settled,reserve)),0) FROM judge_chat_turns").fetchone()
        b=d.execute("SELECT count(*),coalesce(sum(reserve),0) FROM judge_voice_admissions").fetchone()
        return a[0]+b[0],a[1]+b[1]
    def quota(self,d,sid):
        n,held,active=own_model_usage(d,sid)
        return {"model_admissions_remaining":max(0,GUEST_MODEL_MAX_ADMISSIONS-n),
                "model_hold_remaining_micro_usd":max(0,GUEST_MODEL_HOLD_CAP-held),
                "model_in_flight":active>0}
    def admission_error(self,d,sid,reserve,*,require_session=True):
        # All mutation callers hold the SAME write transaction as the reservation.
        if require_session and not d.execute("SELECT 1 FROM sessions WHERE id=?",(sid,)).fetchone():
            return ("Begin a fresh demo session.",401)
        if d.execute("SELECT blocked FROM judge_chat_gate WHERE id=1").fetchone()[0]:
            return ("Model service paused.",503)
        own,holds,active=own_model_usage(d,sid)
        if own>=GUEST_MODEL_MAX_ADMISSIONS or holds+reserve>GUEST_MODEL_HOLD_CAP:
            return ("Guest model allowance reached.",429)
        if active:return ("One model workload per guest at a time. Review it before another request.",409)
        if global_model_inflight(d)>=MAX_IN_FLIGHT_MODELS:
            return ("Model queue is temporarily full. Refresh manually later.",429)
        n,spent=self.count(d)
        if n>=MAX_ADMISSIONS or spent+reserve>CAP:return ("Demo model budget reached.",429)
        return None
    def require_admission(self,d,sid,reserve):
        denied=self.admission_error(d,sid,reserve)
        if denied:raise ChatRejected(*denied)
    def model_available(self,d,sid,reserve=RESERVE):
        return self.admission_error(d,sid,reserve,require_session=bool(sid)) is None
    def state(self,d,sid):
        rows=d.execute("SELECT request_id,prompt,state,answer,receipt,error FROM judge_chat_turns WHERE session=? AND kind='chat' ORDER BY rowid",(sid,)).fetchall()
        result=[{**dict(r),"receipt":json.loads(r["receipt"]) if r["receipt"] else None} for r in rows]
        remaining=max(0,MAX_TURNS-len(rows))
        return {"chat_enabled":bool(self.model),"chat_available":bool(self.model) and remaining>0 and self.model_available(d,sid),"chat_remaining":remaining,"chat_turns":result,"guest_model_quota":self.quota(d,sid)}
    def build_available(self,d,sid):
        previous=d.execute("SELECT 1 FROM judge_chat_turns WHERE session=? AND kind='build'",(sid,)).fetchone()
        return bool(self.model) and previous is None and self.model_available(d,sid)
    def admit(self,sid,request_id,prompt,include_history,locale=None):
        if not isinstance(request_id,str) or not re.fullmatch(r"[a-f0-9]{32}",request_id) or type(include_history) is not bool:raise ChatRejected("Invalid conversation request")
        prompt=bounded_text(prompt)
        try:language_instruction=response_language(locale)
        except ValueError as e:raise ChatRejected(str(e)) from e
        with self.db() as d:
            d.execute("BEGIN IMMEDIATE")
            existing=d.execute("SELECT prompt,include_history,messages FROM judge_chat_turns WHERE session=? AND request_id=?",(sid,request_id)).fetchone()
            if existing:
                old_developer=json.loads(existing["messages"])[0]["content"]
                prior_language=next((response_language(l) for l in LANGUAGES if old_developer.endswith(response_language(l))),"")
                if existing["prompt"]!=prompt or bool(existing["include_history"])!=include_history or prior_language!=language_instruction:raise ChatRejected("Request identity already in use",409)
                return False
            if not self.model:raise ChatRejected("Conversation model unavailable.",503)
            if d.execute("SELECT blocked FROM judge_chat_gate WHERE id=1").fetchone()[0]:raise ChatRejected("Conversation service paused.",503)
            own=d.execute("SELECT prompt,answer,state FROM judge_chat_turns WHERE session=? AND kind='chat' ORDER BY rowid",(sid,)).fetchall()
            if len(own)>=MAX_TURNS:raise ChatRejected("Demo conversation allowance reached.",429)
            if any(r["state"] in ("pending","running") for r in own):raise ChatRejected("One conversation turn at a time.",409)
            self.require_admission(d,sid,RESERVE)
            history=[(r["prompt"],r["answer"]) for r in own if r["state"]=="complete" and r["answer"]] if include_history else []
            messages=messages_for(prompt,history,locale)
            d.execute("INSERT INTO judge_chat_turns(session,request_id,prompt,include_history,messages,state,reserve,created) VALUES(?,?,?,?,?,'pending',?,?)",(sid,request_id,prompt,int(include_history),canonical(messages),RESERVE,int(time.time())))
        return True
    def reserve_build(self,d,sid,prompt=BUILD_PROMPT,described=False,multipage=False):
        # Caller holds the same BEGIN IMMEDIATE as the fixed runs admission.
        # A build is one additional charge in the same ledger, not a chat turn.
        if not self.model:raise ChatRejected("Build model unavailable.",503)
        if d.execute("SELECT blocked FROM judge_chat_gate WHERE id=1").fetchone()[0]:raise ChatRejected("Model service paused.",503)
        self.require_admission(d,sid,RESERVE)
        messages=[{"role":"developer","content":SITE_DEVELOPER if described and multipage else DESIGN_DEVELOPER if described else BUILD_DEVELOPER},{"role":"user","content":prompt}]
        d.execute("INSERT INTO judge_chat_turns(session,request_id,prompt,include_history,messages,state,reserve,created,kind) VALUES(?,?,?,0,?,'pending',?,?,'build')",(sid,BUILD_ID,prompt,canonical(messages),RESERVE,int(time.time())))
    def run(self,sid,request_id):
        with self.worker_lock:
            with self.db() as d:
                d.execute("BEGIN IMMEDIATE")
                row=d.execute("SELECT messages,kind FROM judge_chat_turns WHERE session=? AND request_id=? AND state='pending'",(sid,request_id)).fetchone()
                if not row:return
                build=row["kind"]=="build"
                if d.execute("SELECT blocked FROM judge_chat_gate WHERE id=1").fetchone()[0] or not self.model:
                    d.execute("UPDATE judge_chat_turns SET state='uncertain',error='Model service paused.' WHERE session=? AND request_id=? AND state='pending'",(sid,request_id))
                    if build:d.execute("UPDATE runs SET state='unavailable',result=? WHERE session=? AND kind='build' AND state='pending'",(canonical({"message":"Build model paused. No artifact fabricated."}),sid))
                    return
                if build:
                    claimed=d.execute("UPDATE runs SET state='running' WHERE session=? AND kind='build' AND state='pending'",(sid,)).rowcount
                    if claimed!=1:
                        d.execute("UPDATE judge_chat_turns SET state='uncertain',error='Build admission could not be reconciled.' WHERE session=? AND request_id=?",(sid,request_id));return
                d.execute("UPDATE judge_chat_turns SET state='running' WHERE session=? AND request_id=?",(sid,request_id))
            try:
                messages=json.loads(row["messages"])
                described=build and described_messages(messages)
                result=self.model(messages)
                # The adapter owns provider validation. Recheck exact cost and
                # identity at settlement. One integer ledger for both workloads.
                receipt=result["receipt"];cost=receipt["micro_usd"]
                if receipt.get("provider")!="Meta Model API" or receipt.get("model")!=MODEL or type(cost) is not int or not 0<=cost<=RESERVE or result.get("state") not in ("complete","unavailable"):raise Uncertain("Invalid receipt")
                computed=usage_cost({"prompt_tokens":receipt.get("prompt_tokens"),"completion_tokens":receipt.get("completion_tokens"),"total_tokens":receipt.get("total_tokens"),"prompt_tokens_details":{"cached_tokens":receipt.get("cached_tokens")},"completion_tokens_details":{"reasoning_tokens":receipt.get("reasoning_tokens")}},described=described)
                if computed["micro_usd"]!=cost:raise Uncertain("Receipt cost mismatch")
                status=result["state"];answer=result["answer"];error=result["error"];artifact=None
                if build:
                    if status=="complete":
                        try:
                            generation=None
                            if described and messages[0]["content"]==SITE_DEVELOPER:
                                project,generation=compile_site(answer)
                                m=site_manifest(project,generation);previews=site_previews(project,generation)
                                artifact={"project":project,"manifest":m,"preview":previews["index.html"],"preview_pages":previews,"model":MODEL,"receipt":receipt}
                            else:
                                if described and messages[0]["content"]==DESIGN_DEVELOPER:
                                    project,generation=compile_design(answer)
                                else:project=(validate_described_project if described else validate_project)(answer)
                                m=manifest(project)
                                if generation:m["generation"]=generation
                                artifact={"project":project,"manifest":m,"preview":make_preview(project),"model":MODEL,"receipt":receipt}
                        except (InvalidProject,ValueError,TypeError):
                            status="unavailable";error="Build output did not match the static source contract. No project created."
                    if status!="complete":artifact={"message":error or "No usable static project was returned.","receipt":receipt}
                    answer=None # Project source belongs only to its artifact, not chat history.
                with self.db() as d:
                    d.execute("BEGIN IMMEDIATE")
                    changed=d.execute("UPDATE judge_chat_turns SET state=?,settled=?,answer=?,receipt=?,error=? WHERE session=? AND request_id=? AND state='running'",(status,cost,answer,canonical(receipt),error,sid,request_id)).rowcount
                    if changed!=1:raise Uncertain("Ledger reservation lost")
                    if build:
                        finished=d.execute("UPDATE runs SET state=?,result=? WHERE session=? AND kind='build' AND state='running'",(status,canonical(artifact),sid)).rowcount
                        if finished!=1:raise Uncertain("Build artifact admission lost")
            except Uncertain:
                with self.db() as d:
                    d.execute("UPDATE judge_chat_gate SET blocked=1 WHERE id=1")
                    d.execute("UPDATE judge_chat_turns SET state='uncertain',error='Provider usage or provenance could not be verified. Turn not replayed.' WHERE session=? AND request_id=? AND state='running'",(sid,request_id))
                    if build:d.execute("UPDATE runs SET state='unavailable',result=? WHERE session=? AND kind='build' AND state='running'",(canonical({"message":"Provider usage or provenance could not be verified. Build not replayed."}),sid))
            except Exception:
                with self.db() as d:
                    d.execute("UPDATE judge_chat_turns SET state='uncertain',error='The provider did not complete reliably. Turn not replayed.' WHERE session=? AND request_id=? AND state='running'",(sid,request_id))
                    if build:d.execute("UPDATE runs SET state='unavailable',result=? WHERE session=? AND kind='build' AND state='running'",(canonical({"message":"Build did not complete reliably; no artifact fabricated."}),sid))
