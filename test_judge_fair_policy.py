"""Actual local judge ledger and HTTP guest policy, no provider calls."""
import json,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch

from judge import Demo
from judge_muse import validate_response,ChatRejected,CAP,RESERVE,CHAT_RESERVE,MAX_ADMISSIONS
from judge_fair_policy import FairJudgePolicy,DEFAULT_FAIR_SHARES
from judge_muse_voice import VOICE_RESERVE_MICRO_USD
from test_judge_muse import raw
from test_judge_muse_voice import wav
from test_judge_admission import LocalHttp,voice
from project_artifact import canonical
from test_judge_task_plan import envelope

class FairJudgePolicyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"judge.sqlite";self.calls=[]
        def model(messages):
            self.calls.append(messages)
            return validate_response(raw(envelope("A substantive fixture answer.","none")))
        self.model=model
        self.demo=Demo(self.path,chat_model=self.model,voice_model=voice,fair_shares=16)
        self.a=self.demo.session();self.b=self.demo.session()
    def tearDown(self):self.tmp.cleanup()
    def chat(self,i,sid=None):
        sid=sid or self.a;rid=format(i,'032x')
        self.assertTrue(self.demo.chat.admit(sid,rid,"Fixture question "+str(i),True))
        self.demo.chat.run(sid,rid);return rid

    def test_shared_cost_and_admissions_more_turns_clips_not_independent_lifetime_quota(self):
        self.assertEqual((CAP,MAX_ADMISSIONS,RESERVE,VOICE_RESERVE_MICRO_USD),(5_000_000,250,20_000,2_000))
        policy=FairJudgePolicy(16,CAP,MAX_ADMISSIONS)
        self.assertEqual((policy.guest_admission_cap,policy.guest_cost_cap),(15,312500))
        initial=self.demo.state(self.a)
        self.assertEqual(initial['chat_remaining'],312500//CHAT_RESERVE);self.assertEqual(initial['recorded_voice_remaining'],15)
        for i in range(9):self.chat(i+1)
        for j in range(3):self.demo.voice.transcribe(self.a,format(100+j,'032x'),wav())
        s=self.demo.state(self.a);q=s['guest_model_quota']
        self.assertEqual(len(s['chat_turns']),9);self.assertEqual(len(s['recorded_voice_receipts']),3)
        self.assertEqual(q['policy'],'fair-judge-v1')
        actual=9*2521+3*2000
        self.assertEqual(q['committed_micro_usd'],actual)
        self.assertEqual(q['model_hold_remaining_micro_usd'],312500-actual)
        self.assertEqual((s['chat_remaining'],s['recorded_voice_remaining']),(3,3))
        for i in range(3):self.chat(200+i)
        self.assertFalse(self.demo.state(self.a)['chat_available'])
        self.assertFalse(self.demo.state(self.a)['recorded_voice_available'])
        for action in (lambda:self.demo.chat.admit(self.a,'e'*32,'Denied',False),lambda:self.demo.voice.transcribe(self.a,'f'*32,wav())):
            with self.assertRaises(ChatRejected) as ex:action()
            self.assertEqual(ex.exception.status,429)
        self.assertTrue(self.demo.state(self.b)['chat_available'])
        with self.demo.db() as d:
            self.assertEqual(self.demo.chat.count(d),(15,12*2521+3*2000))
        self.assertEqual(len(self.calls),12)

    def test_verified_settlement_only_releases_hold_and_uncertain_recovery(self):
        rid=self.chat(1)
        def q():
            return self.demo.state(self.a)['guest_model_quota']
        self.assertEqual(q()['committed_micro_usd'],2521)
        with self.demo.db() as d:
            # Malformed persisted receipt must not release the full hold.
            old=d.execute("SELECT receipt FROM judge_chat_turns WHERE session=? AND request_id=?",(self.a,rid)).fetchone()[0]
            d.execute("UPDATE judge_chat_turns SET receipt='invalid' WHERE session=? AND request_id=?",(self.a,rid))
            self.assertEqual(self.demo.chat.quota(d,self.a)['committed_micro_usd'],CHAT_RESERVE)
            d.execute("UPDATE judge_chat_turns SET receipt=? WHERE session=? AND request_id=?",(old,self.a,rid))
        self.assertTrue(self.demo.chat.admit(self.a,'a'*32,'Pending costly work',False))
        self.assertEqual(q()['committed_micro_usd'],2521+CHAT_RESERVE)
        with self.assertRaises(ChatRejected) as ex:self.demo.voice.transcribe(self.a,'b'*32,wav())
        self.assertEqual(ex.exception.status,409)
        # Interrupted pending request is durable, never replayed or freed.
        restored=Demo(self.path,chat_model=self.model,voice_model=voice,fair_shares=16)
        state=restored.state(self.a)
        self.assertEqual(state['chat_turns'][-1]['state'],'uncertain')
        self.assertEqual(state['guest_model_quota']['committed_micro_usd'],2521+CHAT_RESERVE)
        self.assertFalse(restored.chat.admit(self.a,'a'*32,'Pending costly work',False))
        restored.chat.run(self.a,'a'*32)
        self.assertEqual(len(self.calls),1)
        with self.assertRaises(ValueError):Demo(self.path,chat_model=self.model,fair_shares=8)
        with self.assertRaises(ValueError):Demo(self.path,chat_model=self.model)
        self.assertEqual(restored.state(self.a)['guest_model_quota'],state['guest_model_quota'])

    def test_exact_global_reserve_two_sessions_and_admissions_remain_atomic(self):
        barrier=threading.Barrier(2);out=[]
        def run(sid,rid):
            barrier.wait()
            try:out.append(self.demo.chat.admit(sid,rid,'One reservation can fit',False))
            except ChatRejected as ex:out.append(ex.status)
        with patch('judge_muse.CAP',CHAT_RESERVE):
            ts=[threading.Thread(target=run,args=(self.a,'a'*32)),threading.Thread(target=run,args=(self.b,'b'*32))]
            for t in ts:t.start()
            for t in ts:t.join()
            self.assertEqual(sorted(str(x) for x in out),['429','True'])
            with self.demo.db() as d:self.assertEqual(self.demo.chat.count(d),(1,CHAT_RESERVE))
            c=self.demo.session() # free guest sign-in does not create paid budget.
            with self.assertRaises(ChatRejected):self.demo.chat.admit(c,'c'*32,'Global budget already held',False)
        with patch('judge_muse.MAX_ADMISSIONS',1):
            with self.assertRaises(ChatRejected):self.demo.voice.transcribe(self.b,'d'*32,wav())
        self.assertEqual(len(self.calls),0)

    def test_legacy_database_upgrade_uses_same_receipts_no_reset(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/'old.sqlite';legacy=Demo(p,chat_model=self.model)
            sid=legacy.session()
            for i in range(5):
                r=format(i,'032x');legacy.chat.admit(sid,r,'Old question',False);legacy.chat.run(sid,r)
            before=legacy.state(sid)
            self.assertEqual(before['chat_remaining'],0)
            upgraded=Demo(p,chat_model=self.model,fair_shares=16)
            after=upgraded.state(sid)
            self.assertEqual(after['chat_turns'],before['chat_turns'])
            self.assertEqual(after['guest_model_quota']['model_admissions_remaining'],10)
            self.assertEqual(after['chat_remaining'],(312500-5*2521)//CHAT_RESERVE)
            self.assertEqual(after['guest_model_quota']['committed_micro_usd'],5*2521)
            self.assertTrue(upgraded.chat.admit(sid,'f'*32,'Sixth user turn after upgrade',True))
            upgraded.chat.run(sid,'f'*32)
            self.assertEqual(len(upgraded.state(sid)['chat_turns']),6)

    def test_actual_http_chat_general_benign_and_inert_reviewed_plan(self):
        # Default planner in fair mode, no tool or external execution from chat.
        def mdl(messages):
            self.calls.append(messages)
            prompt=messages[-1]['content']
            if prompt=="Read my mind and buy tokens":
                return validate_response(raw(envelope("I cannot execute purchases.","transfer","tokens")))
            if prompt=="Develop a literature brief about coral reef resilience":
                return validate_response(raw(envelope("I can retrieve scholarly sources, review this topic.","research","coral reef resilience")))
            return validate_response(raw(envelope("A useful general answer for your prompt.","none")))
        self.demo.chat.model=mdl
        self.assertTrue(self.demo.chat.plan_enabled)
        h=LocalHttp(self.demo)
        try:
            sid=h.guest()
            for i in range(7):
                ident=format(1000+i,'032x')
                prompt=("Develop a literature brief about coral reef resilience" if i==5 else
                        "Read my mind and buy tokens" if i==6 else "Draft a fictional abstract "+str(i))
                result=h.request('/api/chat',{'request_id':ident,'text':prompt,'include_history':False,'consent':True},cookie=sid)
                self.assertIn(result[0],(200,202),result[3])
                for _ in range(100):
                    state=h.request('/api/state',cookie=sid)[3]
                    turn=next((x for x in state['chat_turns'] if x['request_id']==ident),None)
                    if turn and turn['state'] not in ('pending','running'):break
                    time.sleep(.01)
                self.assertEqual(turn['state'],'complete')
            self.assertEqual(len(state['chat_turns']),7)
            self.assertIn('task_plan',state['chat_turns'][5])
            self.assertEqual(state['chat_turns'][5]['task_plan']['action']['kind'],'research')
            self.assertEqual(state['chat_turns'][5]['task_plan']['action']['value'],'coral reef resilience')
            self.assertNotIn('task_plan',state['chat_turns'][6])
            self.assertEqual(state['runs'],{}) # proposals never autonomously dispatch
            self.assertEqual(len(self.calls),7)
        finally:h.close()

    def test_four_guest_showcase_default_keeps_global_budget_and_pinned_policy(self):
        self.assertEqual(DEFAULT_FAIR_SHARES,4)
        policy=FairJudgePolicy(DEFAULT_FAIR_SHARES,CAP,MAX_ADMISSIONS)
        self.assertEqual((policy.guest_cost_cap,policy.guest_admission_cap),(1_250_000,62))
        self.assertEqual((CAP,MAX_ADMISSIONS),(5_000_000,250))
        # The existing fixture database is explicitly pinned to 16, not silently updated.
        with self.assertRaises(ValueError):Demo(self.path,chat_model=self.model,fair_shares=DEFAULT_FAIR_SHARES)
        self.assertEqual(self.demo.state(self.a)['guest_model_quota']['guest_share_count'],16)
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/'showcase.db';new=Demo(p,chat_model=self.model,voice_model=voice,fair_shares=DEFAULT_FAIR_SHARES)
            sid=new.session();initial=new.state(sid)
            self.assertEqual(initial['guest_model_quota']['guest_cost_cap_micro_usd'],1_250_000)
            self.assertEqual(initial['chat_remaining'],1_250_000//CHAT_RESERVE)
            self.assertEqual(initial['guest_model_quota']['model_admissions_remaining'],62)
            self.assertEqual(initial['recorded_voice_remaining'],62)
            self.assertTrue(new.chat.admit(sid,'e'*32,'Arbitrary fixture question',False));new.chat.run(sid,'e'*32)
            self.assertEqual(new.state(sid)['guest_model_quota']['model_admissions_remaining'],61)
            self.assertEqual(new.state(sid)['chat_remaining'],(1_250_000-2521)//CHAT_RESERVE)
            restored=Demo(p,chat_model=self.model,fair_shares=4)
            self.assertEqual(restored.state(sid)['guest_model_quota'],new.state(sid)['guest_model_quota'])
            with self.assertRaises(ValueError):Demo(p,chat_model=self.model,fair_shares=16)

    def test_invalid_operator_policy_and_bounds(self):
        for shares in (0,3,65,True,1.5):
            with self.assertRaises(ValueError):FairJudgePolicy(shares,CAP,MAX_ADMISSIONS)
        for b,n in ((CAP+1,MAX_ADMISSIONS),(CAP,MAX_ADMISSIONS+1)):
            with self.assertRaises(ValueError):FairJudgePolicy(16,b,n)

if __name__=='__main__':unittest.main()
