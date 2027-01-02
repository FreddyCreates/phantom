"""Exact expanded competition chat; local HTTP and fake provider only."""
import json,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from judge import Demo
from judge_fair_policy import DEFAULT_FAIR_SHARES
from judge_muse import *
from test_judge_admission import LocalHttp,voice
from test_judge_muse import raw
from test_judge_task_plan import envelope

class Response:
    def __init__(self,body):self.body=json.dumps(body).encode()
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def read(self,n):return self.body[:n]

class ExpandedContextTests(unittest.TestCase):
    def test_actual_http_long_unicode_input_and_full_5000_completion_readback(self):
        with tempfile.TemporaryDirectory() as tmp:
            calls=[]
            answer="Detailed local fixture. "+("Analysis paragraph. "*900)+"FINAL: BLUE ORCHARD"
            self.assertGreater(len(answer.encode()),PRIOR_MAX_RESPONSE_BYTES)
            def respond(req,timeout):
                payload=json.loads(req.data);calls.append(payload)
                self.assertEqual(payload["model"],MODEL);self.assertEqual(payload["max_completion_tokens"],5000)
                self.assertEqual(payload["response_format"],task_response_format())
                self.assertNotIn("tools",payload)
                return Response(raw(envelope(answer if len(calls)==1 else "Retained context follow-up","none"),
                                    p=32768 if len(calls)==1 else 177,o=5000 if len(calls)==1 else 541))
            with patch("judge_muse.urllib.request.build_opener") as opener:
                opener.return_value.open.side_effect=respond
                d=Demo(Path(tmp)/"judge.db",chat_model=MuseAdapter(gateway="http://sprite.internal/v1/gateway/custom_api/fixture"),fair_shares=4)
                http=LocalHttp(d)
                try:
                    sample=http.request("/api/sample")[3]
                    self.assertEqual((sample["chat_input_max_bytes"],sample["chat_completion_limit"],sample["chat_prompt_limit"]),(24000,5000,32768))
                    cookie=http.guest();sid=cookie.split("=",1)[1]
                    current="é"*12000
                    payload=dict(request_id="a"*32,text=current,include_history=False,consent=True)
                    self.assertGreater(len(json.dumps(payload).encode()),26000)
                    self.assertEqual(http.request("/api/chat",payload,cookie)[0],202)
                    def settled(rid):
                        for _ in range(100):
                            state=http.request("/api/state",cookie=cookie)[3]
                            turn=next((x for x in state["chat_turns"] if x["request_id"]==rid),None)
                            if turn and turn["state"] not in ("pending","running"):return state,turn
                            time.sleep(.01)
                        self.fail("Fixture work did not settle")
                    state,turn=settled("a"*32)
                    self.assertEqual(turn["state"],"complete")
                    self.assertEqual(turn["prompt"],current);self.assertEqual(calls[0]["messages"][-1]["content"],current)
                    self.assertEqual(turn["answer"],answer)
                    r=turn["receipt"];self.assertEqual((r["prompt_tokens"],r["completion_tokens"],r["micro_usd"],r["reserved_micro_usd"],r["completion_limit"]),(32768,5000,62210,62210,5000))
                    self.assertEqual(state["guest_model_quota"]["guest_share_count"],4)
                    self.assertEqual(state["guest_model_quota"]["committed_micro_usd"],62210)
                    self.assertEqual(http.request("/api/chat",{**payload,"request_id":"b"*32,"text":"x"*24001},cookie)[0],400)
                    self.assertEqual(http.request("/api/chat",payload,cookie)[0],202) # exact duplicate, no new model call
                    latest="Follow-up: explain the conclusion in the previous answer."
                    body=dict(request_id="c"*32,text=latest,include_history=True,history_scope=state["history_scope"],consent=True)
                    self.assertEqual(http.request("/api/chat",body,cookie)[0],202)
                    state,turn=settled("c"*32);self.assertEqual(turn["state"],"complete");self.assertEqual(len(calls),2)
                    self.assertEqual(calls[1]["messages"][-1]["content"],latest)
                    self.assertIn("FINAL: BLUE ORCHARD",str(calls[1]["messages"]))
                    self.assertGreater(turn["receipt"]["excerpted_history_messages"],0)
                    self.assertEqual(state["guest_model_quota"]["committed_micro_usd"],62210+2521)
                    self.assertEqual(state["guest_model_quota"]["model_admissions_remaining"],60)
                    with d.db() as db:
                        self.assertEqual(d.chat.count(db),(2,62210+2521))
                        self.assertEqual(tuple(db.execute("SELECT version,shares,total_budget,total_admissions FROM judge_fair_policy").fetchone()),("fair-judge-v1",4,5_000_000,250))
                finally:http.close()
    def test_exact_tariff_and_retained_prior_wire_contract(self):
        self.assertEqual((CAP,MAX_ADMISSIONS,DEFAULT_FAIR_SHARES,RESERVE,CHAT_RESERVE),
                         (5_000_000,250,4,20_000,62_210))
        for p,o in ((32769,5000),(32768,5001)):
            with self.assertRaises(Uncertain):validate_response(raw(p=p,o=o))
        self.assertEqual(validate_response(raw(p=32768,o=5000))["receipt"]["micro_usd"],62210)
        old=messages_for("Historical text",expanded=False,plan_enabled=True)
        self.assertEqual((completion_limit(old),prompt_limit(old),reservation_for(old)),(2200,8192,20000))
        with self.assertRaises(Uncertain):validate_response(raw(p=8193,o=2200),max_output=2200,max_prompt=8192,reservation=20000)
        with self.assertRaises(Uncertain):validate_response(raw(p=8192,o=2201),max_output=2200,max_prompt=8192,reservation=20000)
        self.assertEqual(validate_response(raw(p=8192,o=2200),max_output=2200,max_prompt=8192,reservation=20000)["receipt"]["micro_usd"],19590)
        self.assertEqual(reservation_for([{"role":"developer","content":DESIGN_DEVELOPER},{"role":"user","content":"Build"}]),20000)
    def test_same_pinned_prior_rows_no_reprice_or_replay_on_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"judge.db";calls=[]
            def model(m):
                calls.append(m);return validate_response(raw(envelope("Retained fixture answer","none")))
            d=Demo(path,chat_model=model,voice_model=voice,fair_shares=4)
            sid=d.session()
            # Create exact old wire/hold in a synthetic fixture on the same
            # pinned schema; never modify any real account or production DB.
            d.chat.expanded=False;d.chat.chat_reserve=RESERVE;d.chat.current_bytes=PRIOR_MAX_CURRENT_BYTES
            self.assertTrue(d.chat.admit(sid,"a"*32,"Previous settled turn",False));d.chat.run(sid,"a"*32)
            self.assertTrue(d.chat.admit(sid,"b"*32,"Previous unknown turn",True))
            with d.db() as db:
                old=dict(db.execute("SELECT * FROM judge_chat_turns WHERE session=? AND request_id=?",(sid,"a"*32)).fetchone())
                pending=dict(db.execute("SELECT * FROM judge_chat_turns WHERE session=? AND request_id=?",(sid,"b"*32)).fetchone())
                self.assertEqual(d.chat.count(db),(2,2521+RESERVE))
            repaired=Demo(path,chat_model=model,voice_model=voice,fair_shares=4)
            with repaired.db() as db:
                same=dict(db.execute("SELECT * FROM judge_chat_turns WHERE session=? AND request_id=?",(sid,"a"*32)).fetchone());self.assertEqual(same,old)
                held=dict(db.execute("SELECT * FROM judge_chat_turns WHERE session=? AND request_id=?",(sid,"b"*32)).fetchone())
                self.assertEqual(held["state"],"uncertain");self.assertEqual(held["reserve"],20000)
                self.assertEqual(held["messages"],pending["messages"]);self.assertEqual(repaired.chat.count(db),(2,2521+20000))
                self.assertEqual(tuple(db.execute("SELECT version,shares,total_budget,total_admissions FROM judge_fair_policy").fetchone()),("fair-judge-v1",4,5000000,250))
            self.assertFalse(repaired.chat.admit(sid,"a"*32,"Previous settled turn",False))
            self.assertFalse(repaired.chat.admit(sid,"b"*32,"Previous unknown turn",True))
            repaired.chat.run(sid,"b"*32);self.assertEqual(len(calls),1)
            self.assertTrue(repaired.chat.admit(sid,"c"*32,"New expanded turn",True))
            with repaired.db() as db:
                self.assertEqual(repaired.chat.count(db),(3,2521+20000+62210))
                row=db.execute("SELECT reserve,messages FROM judge_chat_turns WHERE session=? AND request_id=?",(sid,"c"*32)).fetchone()
                self.assertEqual(row["reserve"],62210);self.assertEqual(completion_limit(json.loads(row["messages"])),5000)
            repaired.chat.run(sid,"c"*32);self.assertEqual(len(calls),2)
            self.assertIn("Previous settled turn",str(calls[-1]))
            with repaired.db() as db:self.assertEqual(repaired.chat.count(db),(3,2521*2+20000))
    def test_expanded_transport_refuses_over_envelope_before_dispatch(self):
        with patch("judge_muse.urllib.request.build_opener") as opener:
            m=messages_for("Fixture")
            m[-1]["content"]="x"*(MAX_PROMPT_TOKENS+1)
            with self.assertRaises(Uncertain):MuseAdapter(gateway="http://sprite.internal/v1/gateway/custom_api/fixture")(m)
            opener.assert_not_called()
        # A mismatched durable admission cannot dispatch under a historical hold.
        with tempfile.TemporaryDirectory() as tmp:
            calls=[]
            d=Demo(Path(tmp)/"judge.db",chat_model=lambda m:calls.append(m),fair_shares=4);sid=d.session()
            d.chat.admit(sid,"d"*32,"Current fixture",False)
            with d.db() as db:db.execute("UPDATE judge_chat_turns SET reserve=? WHERE session=? AND request_id=?",(RESERVE,sid,"d"*32))
            d.chat.run(sid,"d"*32)
            self.assertEqual(calls,[]);self.assertEqual(d.state(sid)["chat_turns"][0]["state"],"uncertain")
            self.assertFalse(d.state(sid)["chat_available"])
if __name__=="__main__":unittest.main()
