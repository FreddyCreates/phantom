"""Transactional same-conversation work admission, cancellation and full holds."""
import tempfile,threading,time,unittest,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from judge import Demo,Rejected
from judge_threads import create_thread
from judge_muse import validate_response,CAP,MAX_ADMISSIONS
from test_judge_muse import raw
from test_judge_described_build import AST,BRIEF
from test_judge_admission import LocalHttp
from project_artifact import canonical
from phantom import scholarly
from judge_realtime import work_record
class ParallelWork(unittest.TestCase):
 def test_cancel_running_build_retains_cost_voice_and_no_artifact(self):
  with tempfile.TemporaryDirectory() as temp:
   start=threading.Event();release=threading.Event();calls=[]
   def model(messages):calls.append(messages);start.set();release.wait(5);return validate_response(raw(canonical(AST)))
   d=Demo(Path(temp)/'db',chat_model=model,realtime_adapter=object(),fair_shares=4);a=d.session();b=d.session();h=LocalHttp(d)
   try:
    with d.db() as c:tid=create_thread(c,a)
    ident,_=d.realtime.admit(a,tid,False,None);cookie='phantom_demo='+a;other='phantom_demo='+b
    review={'kind':'build','thread_id':tid,'brief':BRIEF,'consent':True}
    self.assertEqual(h.request('/api/voice-work',review,cookie=other)[0],404)
    self.assertEqual(h.request('/api/voice-work',review,cookie=cookie)[0],202);self.assertTrue(start.wait(3))
    self.assertEqual(h.request('/api/voice-work/stop',{'kind':'build','thread_id':'main','consent':True},cookie=cookie)[0],404)
    status=h.request('/api/voice-work/stop',{'kind':'build','thread_id':tid,'consent':True},cookie=cookie);self.assertEqual(status[0],200);self.assertTrue(status[3]['cancel_requested']);self.assertEqual(status[3]['state'],'running')
    with d.db() as c:
     n,cost=d.chat.count(c);self.assertEqual(n,2);self.assertEqual(cost,40000);self.assertIsNotNone(d.realtime.availability(c,a));self.assertEqual(c.execute('SELECT state FROM judge_realtime_admissions').fetchone()[0],'running')
    self.assertEqual(h.request('/api/voice-work',review,cookie=cookie)[0],202);self.assertEqual(len(calls),1)
    release.set()
    for _ in range(100):
     if d.state(a)['runs']['build']['state']=='interrupted':break
     time.sleep(.02)
    state=d.state(a);self.assertEqual(state['runs']['build']['state'],'interrupted');self.assertTrue(state['realtime_work']['status']['cancel_requested']);self.assertEqual(h.request('/api/build.zip',cookie=cookie)[0],404)
    with d.db() as c:self.assertEqual(d.chat.count(c),(2,22521));self.assertEqual(c.execute('SELECT state FROM judge_realtime_admissions').fetchone()[0],'running')
    d.realtime.finish(a,ident,True);reopened=Demo(Path(temp)/'db',chat_model=model,realtime_adapter=object(),fair_shares=4);self.assertEqual(reopened.state(a)['runs']['build']['state'],'interrupted');self.assertEqual(len(calls),1)
   finally:release.set();h.close()
 def test_research_and_build_race_only_one_lane_and_research_reopen(self):
  with tempfile.TemporaryDirectory() as temp:
   release=threading.Event();entered=threading.Event();calls=[]
   def search(topic):
    calls.append(topic);entered.set();release.wait(4)
    def fetch(url):
     if 'crossref' in url:return {'message':{'items':[{'DOI':'10.1234/2','title':[topic+' study'],'author':[{'family':'Example'}],'published':{'date-parts':[[2026]]}}]}}
     return {'resultList':{'result':[{'id':'100','source':'MED','title':topic+' companion','authorString':'Example','pubYear':'2026','abstractText':'Public fixture text.'}]}}
    return scholarly(topic,fetch=fetch)
   model_calls=[]
   def model(messages):model_calls.append(messages);return validate_response(raw(canonical(AST)))
   d=Demo(Path(temp)/'db',search=search,chat_model=model,realtime_adapter=object(),fair_shares=4);a=d.session();h=LocalHttp(d);cookie='phantom_demo='+a
   try:
    with d.db() as c:tid=create_thread(c,a)
    ident,_=d.realtime.admit(a,tid,False,None);topic='Urban tree canopy cooling';research={'kind':'research','brief':topic,'thread_id':tid,'consent':True};build={'kind':'build','brief':BRIEF,'thread_id':tid,'consent':True}
    self.assertEqual(h.request('/api/voice-work',research,cookie=cookie)[0],202);self.assertTrue(entered.wait(3))
    with ThreadPoolExecutor(max_workers=4) as pool:
     statuses=list(pool.map(lambda body:h.request('/api/voice-work',body,cookie=cookie)[0],[research,build, research,build]))
    self.assertEqual(statuses,[202,409,202,409]);self.assertEqual(model_calls,[])
    release.set()
    for _ in range(100):
     run=d.state(a)['runs']['research']
     if run['state']=='complete':break
     time.sleep(.02)
    self.assertEqual(run['state'],'complete');self.assertEqual(calls,[topic]);self.assertIn(topic,run['result']['content']);self.assertEqual(d.state(a)['realtime_work']['status']['thread_id'],tid)
    self.assertEqual(h.request('/api/research.md',cookie=cookie)[0],200)
    with d.db() as c:self.assertEqual(d.chat.count(c),(1,20000));self.assertEqual(c.execute('SELECT count(*) FROM judge_realtime_work').fetchone()[0],1)
    d.realtime.finish(a,ident,True);reopened=Demo(Path(temp)/'db',search=search,chat_model=model,realtime_adapter=object(),fair_shares=4);self.assertEqual(reopened.state(a)['runs']['research']['state'],'complete');self.assertEqual(calls,[topic])
   finally:release.set();h.close()
 def test_stopped_checkpoint_cannot_revive_after_restart(self):
  from judge_realtime import cancel_work
  with tempfile.TemporaryDirectory() as temp:
   path=Path(temp)/'db';d=Demo(path,realtime_adapter=object(),fair_shares=4);a=d.session();d.realtime.admit(a,'main',False,None)
   with patch('judge.threading.Thread'):
    d.submit(a,'research','Urban tree cooling',voice_work=True)
   content='# Saved public source register\n\nSynthetic fixture evidence';data={'title':'Research source register','content':content,'count':1,'observed':42,'coverage':[],'sha256':hashlib.sha256(content.encode()).hexdigest()};checkpoint={'_checkpoint':'source-register/v1','register':data}
   with d.db() as c:
    c.execute("UPDATE runs SET state='running',result=? WHERE session=? AND kind='research'",(canonical(checkpoint),a));cancel_work(c,a,'main','research')
   recovered=Demo(path,search=lambda *_:self.fail('No replay'),realtime_adapter=object(),fair_shares=4);run=recovered.state(a)['runs']['research'];self.assertEqual(run['state'],'interrupted');self.assertNotIn('content',run['result']);self.assertTrue(recovered.state(a)['realtime_work']['status']['cancel_requested'])
 def test_cap_refused_without_extra_reservation(self):
  with tempfile.TemporaryDirectory() as temp:
   calls=[];d=Demo(Path(temp)/'db',chat_model=lambda _:calls.append(1),realtime_adapter=object(),fair_shares=4);a=d.session();ident,_=d.realtime.admit(a,'main',False,None)
   with patch('judge_muse.CAP',39999):
    with self.assertRaises(ValueError):d.submit(a,'build',BRIEF,thread_id='main',voice_work=True)
   with d.db() as c:self.assertEqual(d.chat.count(c),(1,20000));self.assertIsNone(work_record(c,a));self.assertEqual(c.execute('SELECT count(*) FROM runs').fetchone()[0],0)
   self.assertFalse(calls);d.realtime.finish(a,ident,True)
if __name__=='__main__':unittest.main()
