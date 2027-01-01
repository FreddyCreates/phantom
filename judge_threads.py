"""Guest-owned durable conversation grouping; never creates new authority or quota."""
import hashlib,re,secrets,time
MAX_EXTRA_THREADS=7
MAIN="main"
class ThreadRejected(ValueError):
    def __init__(self,message,status=400):super().__init__(message);self.status=status

def install(d):
    d.executescript("""CREATE TABLE IF NOT EXISTS judge_threads(
        session TEXT NOT NULL, id TEXT NOT NULL, created INTEGER NOT NULL,
        PRIMARY KEY(session,id),FOREIGN KEY(session) REFERENCES sessions(id));
      CREATE TABLE IF NOT EXISTS judge_thread_turns(
        session TEXT NOT NULL, request_id TEXT NOT NULL, thread_id TEXT NOT NULL,
        PRIMARY KEY(session,request_id),
        FOREIGN KEY(session,thread_id) REFERENCES judge_threads(session,id),
        FOREIGN KEY(session,request_id) REFERENCES judge_chat_turns(session,request_id));
      CREATE TABLE IF NOT EXISTS judge_thread_runs(
        session TEXT NOT NULL, kind TEXT NOT NULL, thread_id TEXT NOT NULL,
        PRIMARY KEY(session,kind),
        FOREIGN KEY(session,thread_id) REFERENCES judge_threads(session,id),
        FOREIGN KEY(session,kind) REFERENCES runs(session,kind));""")
def history_scope(sid,thread_id=MAIN):
    # Old clients and persisted review markers remain compatible in the main conversation.
    basis="phantom-history-scope/v1:"+sid if thread_id==MAIN else "phantom-thread-history/v1:"+sid+":"+thread_id
    return hashlib.sha256(basis.encode()).hexdigest()
def require_thread(d,sid,thread_id):
    if not isinstance(thread_id,str) or (thread_id!=MAIN and not re.fullmatch(r"[a-f0-9]{32}",thread_id)):raise ThreadRejected("Invalid conversation.",400)
    if not d.execute("SELECT 1 FROM sessions WHERE id=?",(sid,)).fetchone():raise ThreadRejected("Guest session required.",401)
    if thread_id!=MAIN and not d.execute("SELECT 1 FROM judge_threads WHERE session=? AND id=?",(sid,thread_id)).fetchone():raise ThreadRejected("Conversation unavailable.",404)
    return thread_id
def create_thread(d,sid):
    require_thread(d,sid,MAIN)
    if d.execute("SELECT count(*) FROM judge_threads WHERE session=?",(sid,)).fetchone()[0]>=MAX_EXTRA_THREADS:raise ThreadRejected("Conversation limit reached. Reopen a saved chat.",429)
    tid=secrets.token_hex(16)
    d.execute("INSERT INTO judge_threads(session,id,created) VALUES(?,?,?)",(sid,tid,int(time.time())))
    return tid
def turn_thread(d,sid,request_id):
    row=d.execute("SELECT thread_id FROM judge_thread_turns WHERE session=? AND request_id=?",(sid,request_id)).fetchone()
    return row[0] if row else MAIN
def work_thread(d,sid,kind):
    row=d.execute("SELECT thread_id FROM judge_thread_runs WHERE session=? AND kind=?",(sid,kind)).fetchone()
    return row[0] if row else MAIN
def map_turn(d,sid,request_id,thread_id):
    if thread_id!=MAIN:d.execute("INSERT INTO judge_thread_turns VALUES(?,?,?)",(sid,request_id,thread_id))
def map_work(d,sid,kind,thread_id):
    if thread_id!=MAIN:d.execute("INSERT INTO judge_thread_runs VALUES(?,?,?)",(sid,kind,thread_id))
def list_threads(d,sid,turns,runs):
    # Titles are derived from the owning guest's first retained ordinary message,
    # never trusted HTML or externally looked-up identity. Legacy main is virtual.
    rows=[(MAIN,0)]+[(r[0],r[1]) for r in d.execute("SELECT id,created FROM judge_threads WHERE session=? ORDER BY rowid DESC",(sid,))]
    output=[]
    for tid,created in rows:
        own=[t for t in turns if t.get("thread_id",MAIN)==tid]
        work=[k for k,v in runs.items() if v.get("thread_id",MAIN)==tid]
        first=next((t["prompt"] for t in own if not t.get("workload")),None)
        title=" ".join(first.split())[:56] if first else ({"research":"Research","build":"Project","browser":"Notes","web":"Public page"}.get(work[0],"Conversation") if work else "Conversation" if tid==MAIN else "New chat")
        output.append({"id":tid,"title":title,"created":created,"messages":len(own),"work":len(work),"history_scope":history_scope(sid,tid)})
    return output
