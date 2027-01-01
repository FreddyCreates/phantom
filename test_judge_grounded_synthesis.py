"""Actual meter and SQLite artifact flow; synthetic evidence and model result only."""
import hashlib,json,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from judge import Demo,Rejected
from judge_muse import validate_response,ChatRejected,RESERVE
from test_judge_muse import raw
from judge_grounded_synthesis import create_packet,validated_packet,validate_plan,messages_for,request_id
from judge_research_report import build_report
from judge_described_research import source_register
TOPIC='Solana consensus transaction throughput'
def evidence(q=TOPIC):
 return {'query':q,'observed':1767140000,'coverage':[{'provider':'Crossref','status':'retrieved','count':1},{'provider':'Europe PMC','status':'retrieved','count':2}],'sources':[
 {'id':'S1','provider':'Crossref','title':'Solana consensus transaction throughput','authors':'Fixture A','year':'2025','url':'https://doi.org/10.1234/synthetic1','basis':'bibliographic metadata'},
 {'id':'S2','provider':'Europe PMC','title':'Solana consensus protocol and transaction throughput','authors':'Fixture B','year':'2024','url':'https://europepmc.org/article/MED/11111','basis':'abstract','abstract':'The Solana consensus protocol was evaluated using a benchmark of transaction throughput. A simulated network compared workloads and failure handling. This is synthetic test evidence, not a publication.'},
 {'id':'S3','provider':'Europe PMC','title':'Solana ledger protocol and transaction latency','authors':'Fixture C','year':'2023','url':'https://europepmc.org/article/MED/11112','basis':'abstract','abstract':'We compare transaction latency in a Solana protocol model under simulated traffic. Our numerical evaluation considered different network workloads and failure conditions. This is synthetic test evidence, not a publication.'}]}
PLAN=json.dumps({'groups':[{'focus':'protocol','source_ids':['S2','S3']}]})
class Synthesis(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'judge.sqlite';self.calls=[];self.search_calls=[];self.response=PLAN;self.gate=threading.Event();self.gate.set();self.demo=Demo(self.path,search=lambda q:(self.search_calls.append(q),evidence(q))[1],chat_model=self.model);self.a=self.demo.session();self.b=self.demo.session();self.demo.submit(self.a,'research',TOPIC);self.wait(lambda:self.demo.state(self.a)['runs']['research']['state']=='complete')
 def tearDown(self):self.gate.set();self.tmp.cleanup()
 def model(self,messages):self.calls.append(messages);self.gate.wait(5);return validate_response(raw(self.response))
 def wait(self,f):
  for _ in range(300):
   try:
    if f():return
   except (KeyError,IndexError):pass
   time.sleep(.01)
  self.fail('timeout')
 def option(self):return self.demo.state(self.a)['runs']['research']['result']['synthesis_option']
 def packet(self):
  with self.demo.db() as d:return self.demo.chat.retained_synthesis(d,self.a)[1]
 def start(self):o=self.option();return self.demo.chat.admit_synthesis(self.a,o['packet_sha256'],o['source_register_sha256'])
 def test_packet_exact_quotes_not_full_abstract_and_strict_grouping(self):
  p=self.packet();self.assertEqual([r['id'] for r in p['records']],['S2','S3']);self.assertTrue(all(r['excerpt'] in e['abstract'] and r['excerpt']!=e['abstract'] and len(r['excerpt'].split())<=20 for r,e in zip(p['records'],evidence()['sources'][1:])));self.assertEqual(validate_plan(PLAN,p)['groups'][0]['source_ids'],['S2','S3']);self.assertEqual(validated_packet(p,p['source_register_sha256']),p)
  for bad in ('{"groups":[{"focus":"protocol","source_ids":["S99","S3"]}]}','{"groups":[{"focus":"protocol","source_ids":["S2","S2"]}]}','{"groups":[{"focus":"protocol","source_ids":["S2"]}]}','{"groups":[{"focus":"protocol","source_ids":["S2","S3"],"claim":"fake scientific result"}]}','{"groups":[{"focus":"limitations","source_ids":["S2","S3"]}]}','{"groups":[],"groups":[]}'):
   with self.subTest(bad=bad),self.assertRaises(ValueError):validate_plan(bad,p)
  r=self.demo.state(self.a)['runs']['research']['result'];self.assertNotIn('synthesis_packet',r);self.assertNotIn('synthetic test evidence, not a publication',r['report']['markdown']);self.assertIn(p['records'][0]['excerpt'],r['report']['markdown']);self.assertNotIn('- while:',r['report']['markdown']);self.assertNotIn('- time:',r['report']['markdown']);self.assertEqual(self.calls,[])
 def test_one_atomic_existing_meter_turn_and_durable_synthesis(self):
  p=self.packet();self.gate.clear();
  with ThreadPoolExecutor(2) as pool:attempts=list(pool.map(lambda _:self.start(),range(2)))
  self.assertEqual(sorted(x[1] for x in attempts),[False,True]);ident=attempts[0][0];self.assertEqual(ident,request_id(p));self.assertEqual(self.demo.state(self.a)['chat_remaining'],4)
  with self.demo.db() as d: self.assertEqual(self.demo.chat.count(d),(1,RESERVE));self.assertEqual(d.execute('SELECT count(*) FROM judge_chat_turns').fetchone()[0],1)
  self.assertFalse(self.option()['available']);self.assertEqual(self.option()['state'],'pending');worker=threading.Thread(target=self.demo.chat.run,args=(self.a,ident));worker.start();self.wait(lambda:len(self.calls)==1);self.assertEqual(self.calls[0],messages_for(p));self.gate.set();worker.join(timeout=5);self.assertFalse(worker.is_alive());self.wait(lambda:self.option()['state']=='complete')
  result=self.demo.state(self.a)['runs']['research']['result'];s=result['synthesis'];self.assertEqual(s['source_register_sha256'],result['sha256']);self.assertEqual(s['packet_sha256'],p['sha256']);self.assertIn(p['records'][0]['excerpt'],s['markdown']);self.assertIn('[S2]',s['markdown']);self.assertNotIn('This is synthetic test evidence, not a publication.',s['markdown']);self.assertEqual(result['report']['format'],'phantom-evidence-report/v1');self.assertNotIn('pdf_base64',s);self.assertEqual(self.demo.state(self.a)['chat_turns'][0]['workload'],'research-synthesis');self.assertEqual(len(self.calls),1)
  pdf=self.demo.research_report(self.a,'pdf',True);md=self.demo.research_report(self.a,'md',True);self.assertEqual(hashlib.sha256(pdf).hexdigest(),s['pdf_sha256']);self.assertEqual(hashlib.sha256(md).hexdigest(),s['sha256']);self.assertEqual(self.start(),(ident,False));self.demo.chat.run(self.a,ident);self.assertEqual(len(self.calls),1);self.assertEqual(self.search_calls,[TOPIC]);
  reopened=Demo(self.path,search=lambda q:self.fail('No replay'),chat_model=lambda m:self.fail('No replay'));self.assertEqual(reopened.research_report(self.a,'pdf',True),pdf);self.assertEqual(reopened.research_report(self.a,'md',True),md)
  with self.assertRaises(Rejected):reopened.research_report(self.b,'pdf',True)
  with self.assertRaises(ChatRejected):reopened.chat.admit_synthesis(self.b,p['sha256'],p['source_register_sha256'])
  # Ordinary chat can count prior synthesis toward quota without including raw evidence or synthetic result in history.
  self.assertTrue(reopened.chat.admit(self.a,'a'*32,'Ordinary follow-up',True));
  with reopened.db() as d:
   row=d.execute('SELECT messages FROM judge_chat_turns WHERE session=? AND request_id=?',(self.a,'a'*32)).fetchone();self.assertEqual(len(json.loads(row[0])),2)
 def test_budget_stale_packet_and_bad_citation_fail_closed(self):
  p=self.packet();with_bad='{"groups":[{"focus":"protocol","source_ids":["S2","S99"]}]}'
  with self.assertRaises(ChatRejected):self.demo.chat.admit_synthesis(self.a,'b'*64,p['source_register_sha256'])
  with patch('judge_muse.CAP',RESERVE-1),self.assertRaises(ChatRejected):self.start()
  self.assertEqual(self.calls,[]);self.response=with_bad;ident,admitted=self.start();self.assertTrue(admitted);self.demo.chat.run(self.a,ident);self.assertEqual(self.option()['state'],'unavailable');self.assertEqual(len(self.calls),1)
  row=self.demo.state(self.a)['runs']['research']['result'];self.assertIn('report',row);self.assertNotIn('synthesis',row);self.assertEqual(self.start(),(ident,False));self.assertEqual(self.demo.state(self.a)['chat_remaining'],4)
  with self.demo.db() as d:self.assertEqual(d.execute('SELECT blocked FROM judge_chat_gate').fetchone()[0],0);self.assertEqual(self.demo.chat.count(d),(1,2521))
if __name__=='__main__':unittest.main()
