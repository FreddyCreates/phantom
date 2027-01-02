"""Durable metadata-only voice admissions sharing the judge model cap."""
import hashlib,json,re,time
from project_artifact import canonical
from judge_muse_voice import clip_frames,VoiceRejected,VoiceUncertain,VOICE_RESERVE_MICRO_USD,VOICE_MAX_SESSION_ADMISSIONS,MODEL
from judge_muse import ChatRejected
class VoiceLedger:
    def __init__(self,db,adapter,chat_ledger,worker_lock,session_cap=VOICE_MAX_SESSION_ADMISSIONS):
        if type(session_cap) is not int or session_cap not in (2,8):raise ValueError("Reviewed recording cap must be 2 or 8")
        self.session_cap=session_cap;self.db=db;self.adapter=adapter;self.chat=chat_ledger;self.worker_lock=worker_lock
        # Schema is initialized by ChatLedger so every cost reader sees both tables.
        with db() as d:
            columns={r["name"] for r in d.execute("PRAGMA table_info(judge_voice_admissions)")}
            if "diagnostic" not in columns:d.execute("ALTER TABLE judge_voice_admissions ADD COLUMN diagnostic TEXT")
            d.execute("UPDATE judge_voice_admissions SET state='uncertain',error='Interrupted; audio not retained or replayed.',diagnostic='interrupted' WHERE state IN ('pending','running')")
    def state(self,d,sid):
        from judge_muse import CAP,MAX_ADMISSIONS
        rows=d.execute("SELECT request_id,state,receipt,error,diagnostic FROM judge_voice_admissions WHERE session=? ORDER BY rowid",(sid,)).fetchall()
        remaining=self.chat.shared_remaining(d,sid,VOICE_RESERVE_MICRO_USD) if self.chat.fair_policy else max(0,self.session_cap-len(rows))
        return {"recorded_voice_enabled":bool(self.adapter),"recorded_voice_available":bool(self.adapter) and remaining>0 and self.chat.model_available(d,sid,VOICE_RESERVE_MICRO_USD),"recorded_voice_remaining":remaining,"recorded_voice_receipts":[{**dict(r),"receipt":json.loads(r["receipt"]) if r["receipt"] else None} for r in rows]}
    def transcribe(self,sid,request_id,audio):
        from judge_muse import CAP,MAX_ADMISSIONS
        if not isinstance(request_id,str) or not re.fullmatch(r"[a-f0-9]{32}",request_id):raise ChatRejected("Invalid recording request.")
        try:frames=clip_frames(audio)
        except VoiceRejected as e:raise ChatRejected(str(e)) from None
        fingerprint=hashlib.sha256(audio).hexdigest()
        with self.db() as d:
            d.execute("BEGIN IMMEDIATE")
            prior=d.execute("SELECT fingerprint,state FROM judge_voice_admissions WHERE session=? AND request_id=?",(sid,request_id)).fetchone()
            if prior:
                if prior["fingerprint"]!=fingerprint:raise ChatRejected("Recording identity already used.",409)
                raise ChatRejected("Recording already admitted. Audio and transcript are not retained for replay.",409)
            if not self.adapter:raise ChatRejected("Recorded voice unavailable. Use dictation or type.",503)
            if d.execute("SELECT blocked FROM judge_chat_gate WHERE id=1").fetchone()[0]:raise ChatRejected("Model service paused.",503)
            own=d.execute("SELECT state FROM judge_voice_admissions WHERE session=?",(sid,)).fetchall()
            if not self.chat.fair_policy and len(own)>=self.session_cap:raise ChatRejected("Recording allowance reached.",429)
            if any(r["state"] in ("pending","running") for r in own):raise ChatRejected("One recording at a time.",409)
            self.chat.require_admission(d,sid,VOICE_RESERVE_MICRO_USD)
            d.execute("INSERT INTO judge_voice_admissions(session,request_id,fingerprint,frames,state,reserve,created) VALUES(?,?,?,?,'pending',?,?)",(sid,request_id,fingerprint,frames,VOICE_RESERVE_MICRO_USD,int(time.time())))
        # Audio exists only in this request's memory; no URL, temp file, blob store, or queue persistence.
        with self.worker_lock:
            with self.db() as d:
                d.execute("BEGIN IMMEDIATE")
                blocked=bool(d.execute("SELECT blocked FROM judge_chat_gate WHERE id=1").fetchone()[0])
                if blocked:d.execute("UPDATE judge_voice_admissions SET state='uncertain',error='Model service paused.' WHERE session=? AND request_id=? AND state='pending'",(sid,request_id))
                claimed=0 if blocked else d.execute("UPDATE judge_voice_admissions SET state='running' WHERE session=? AND request_id=? AND state='pending'",(sid,request_id)).rowcount
                if blocked:raise ChatRejected("Model service paused. Recording not replayed.",503)
            if claimed!=1:raise ChatRejected("Recording already admitted.",409)
            try:
                result=self.adapter(audio,reserved_micro_usd=VOICE_RESERVE_MICRO_USD)
                receipt=result["receipt"];transcript=result["transcript"]
                if (result["state"] not in ("complete","unavailable") or receipt.get("provider")!="Meta Model API" or receipt.get("configured_model")!=MODEL or receipt.get("transport")!="fly-custom-api" or receipt.get("provider_cost_reported") is not False or receipt.get("model_reported") is not False or receipt.get("audio_samples")!=frames or receipt.get("sample_rate_hz")!=16000 or receipt.get("reserved_micro_usd")!=VOICE_RESERVE_MICRO_USD):raise VoiceUncertain("Invalid voice receipt","ledger-receipt")
                estimate=receipt.get("estimated_micro_usd")
                if type(estimate) is not int or estimate!=(frames*50+15999)//16000 or estimate>VOICE_RESERVE_MICRO_USD:raise VoiceUncertain("Invalid estimated usage","ledger-usage")
                if result["state"]=="complete" and (not isinstance(transcript,str) or not transcript.strip() or len(transcript.encode())>4096):raise VoiceUncertain("Invalid transcript","ledger-transcript")
                if result["state"]=="unavailable" and transcript is not None:raise VoiceUncertain("Unexpected transcript","ledger-transcript")
                # Provider response has no reported actual cost; retain full
                # reserve in shared cap for *every* result. Persist metadata only.
                with self.db() as d:
                    changed=d.execute("UPDATE judge_voice_admissions SET state=?,receipt=?,error=? WHERE session=? AND request_id=? AND state='running'",(result["state"],canonical(receipt),result["error"],sid,request_id)).rowcount
                    if changed!=1:raise VoiceUncertain("Voice admission lost","ledger-state")
                return {"state":result["state"],"transcript":transcript,"receipt":receipt,"error":result["error"]}
            except Exception as error:
                category=error.category if isinstance(error,VoiceUncertain) else "ledger-transport"
                with self.db() as d:d.execute("UPDATE judge_voice_admissions SET state='uncertain',error='Transcription not completed reliably; no replay.',diagnostic=? WHERE session=? AND request_id=? AND state='running'",(category,sid,request_id))
                raise ChatRejected("Transcription did not complete reliably. Recording not replayed.",503) from None
