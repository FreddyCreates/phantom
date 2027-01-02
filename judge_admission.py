"""Guest admission, exact-origin and bounded request controls. No IP collection."""
from collections import deque
from threading import Lock
import math,re,time
from urllib.parse import urlsplit
from judge_fair_policy import committed_chat_cost_sql

NEW_GUESTS_PER_WINDOW=8
GUEST_WINDOW_SECONDS=60
READS_PER_WINDOW=120
WRITES_PER_WINDOW=40
REQUEST_WINDOW_SECONDS=60
# Hard per-session model envelope preserves the existing 5 chat + 1 build + 2 voice
# worst-case holds (6*20,000 + 2*2,000 micro-USD). No new global budget.
GUEST_MODEL_MAX_ADMISSIONS=8
GUEST_MODEL_HOLD_CAP=124_000
MAX_IN_FLIGHT_MODELS=8
class AdmissionRejected(ValueError):
    def __init__(self,message,status=400,retry_after=None):
        super().__init__(message);self.status=status;self.retry_after=retry_after

def admit_guest(d,now,lifetime_limit,burst=NEW_GUESTS_PER_WINDOW,window=GUEST_WINDOW_SECONDS):
    """Must be called inside SAME SQLite BEGIN IMMEDIATE as session insert."""
    if d.execute("SELECT count(*) FROM sessions").fetchone()[0]>=lifetime_limit:
        raise AdmissionRejected("Demo session capacity reached.",429)
    # Future timestamps remain counted after clock rollback. Existing guest rows
    # are immutable and never deleted to make a quota or paid budget available.
    recent=d.execute("SELECT created FROM sessions WHERE created>? ORDER BY created",(now-window,)).fetchall()
    if len(recent)>=burst:
        retry=max(1,min(window,math.ceil(recent[0][0]+window-now)))
        raise AdmissionRejected("New guest sessions are temporarily limited. Existing guest sessions still work.",429,retry)

def own_model_usage(d,sid,*,committed=False):
    # Backward-compatible read of historic legacy allowance; fair policy uses
    # committed costs and retains the entire hold on unverified settlement.
    cost=committed_chat_cost_sql() if committed else "reserve"
    a=d.execute("SELECT count(*),coalesce(sum("+cost+"),0),coalesce(sum(CASE WHEN state IN ('pending','running') THEN 1 ELSE 0 END),0) FROM judge_chat_turns WHERE session=?",(sid,)).fetchone()
    b=d.execute("SELECT count(*),coalesce(sum(reserve),0),coalesce(sum(CASE WHEN state IN ('pending','running') THEN 1 ELSE 0 END),0) FROM judge_voice_admissions WHERE session=?",(sid,)).fetchone()
    c=d.execute("SELECT count(*),coalesce(sum(reserve),0),coalesce(sum(CASE WHEN state='running' THEN 1 ELSE 0 END),0) FROM judge_realtime_admissions WHERE session=?",(sid,)).fetchone() if d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='judge_realtime_admissions'").fetchone() else (0,0,0)
    return a[0]+b[0]+c[0],a[1]+b[1]+c[1],a[2]+b[2]+c[2]

def global_model_inflight(d):
    tables=["judge_chat_turns","judge_voice_admissions"]
    if d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='judge_realtime_admissions'").fetchone():tables.append("judge_realtime_admissions")
    return sum(d.execute("SELECT count(*) FROM "+table+" WHERE state IN ('pending','running')").fetchone()[0] for table in tables)

class GuestRequestWindow:
    """Bounded process-local backpressure keyed only by a previously verified SID.
    Existing durable session/cost budgets are still authoritative after restart.
    """
    def __init__(self,*,reads=READS_PER_WINDOW,writes=WRITES_PER_WINDOW,window=REQUEST_WINDOW_SECONDS,clock=time.monotonic):
        self.reads=reads;self.writes=writes;self.window=window;self.clock=clock;self.lock=Lock();self.entries={}
    def check(self,sid,method):
        now=self.clock();kind="read" if method in ("GET","HEAD") else "write"
        limit=self.reads if kind=="read" else self.writes
        with self.lock:
            # Drop expired buckets, not sessions or financial receipts.
            for key,q in list(self.entries.items()):
                while q and q[0]<=now-self.window:q.popleft()
                if not q:self.entries.pop(key,None)
            key=(sid,kind)
            q=self.entries.setdefault(key,deque())
            if len(q)>=limit:
                retry=max(1,math.ceil(q[0]+self.window-now))
                raise AdmissionRejected("Guest request rate limited. Refresh manually later.",429,retry)
            q.append(now)

def origin_authority(public_origin):
    """Exact reviewed HTTPS public authority; never derive trust from forwarded headers."""
    if not isinstance(public_origin,str) or len(public_origin)>253:
        raise ValueError("Explicit reviewed HTTPS public origin required")
    u=urlsplit(public_origin)
    if u.scheme!="https" or not u.hostname or u.netloc!=u.hostname or u.path not in ("",) or u.query or u.fragment or u.username or u.password:
        raise ValueError("Public origin must be an exact lowercase HTTPS hostname with no path, credentials or port")
    host=u.hostname
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?",host) or "." not in host or ".." in host or u.netloc!=host:
        raise ValueError("Invalid public origin hostname")
    if any(not label or label.startswith("-") or label.endswith("-") or len(label)>63 for label in host.split(".")):
        raise ValueError("Invalid public origin hostname")
    return public_origin,host

def cookie_sid(headers):
    """One named cookie only. Duplicate/malformed values are never new-session authority."""
    values=[]
    for line in headers.get_all("Cookie") or []:
        for item in line.split(";"):
            name,sep,value=item.strip().partition("=")
            if name.strip()=="phantom_demo":
                values.append(value if sep and name=="phantom_demo" else "")
    if not values:return None
    if len(values)!=1 or not re.fullmatch(r"[a-f0-9]{64}",values[0]):
        raise AdmissionRejected("Invalid guest session cookie.",401)
    return values[0]
