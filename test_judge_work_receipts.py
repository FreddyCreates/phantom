"""Test real HTTP work receipts and restart; all workloads use local injected evidence."""
import hashlib,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from judge import Demo,canonical
from test_judge import TestJudge

class HTTPWorkReceipts(TestJudge):
 def test_actual_admission_completion_reopen_and_scope(self):
  a,b=self.session(),self.session()
  self.assertEqual(self.req('/api/run',{'kind':'research','consent':True},a)[0],202)
  r=self.wait(a,'research')
  self.assertEqual([e['state'] for e in r['events']],['pending','running','complete'])
  self.assertTrue(all(type(e['observed']) is int for e in r['events']))
  self.assertEqual(self.req('/api/research.md',cookie=a)[0],200)
  self.assertEqual(json.loads(self.req('/api/state',cookie=b)[2])['runs'],{})
  self.assertEqual(self.req('/api/run',{'kind':'research','consent':True},a)[0],202)
  reopened=Demo(self.path,search=lambda *_:self.fail('No replay'))
  self.assertEqual(reopened.state(a.split('=')[1])['runs']['research']['events'],r['events'])
  self.assertEqual(len(self.calls),1)

class RestartWorkReceipts(unittest.TestCase):
 def test_failure_interruption_partial_recovery_and_rollback(self):
  with tempfile.TemporaryDirectory() as folder:
   path=Path(folder)/'state.sqlite';d=Demo(path,search=lambda *_:self.fail('No replay'))
   a,b,c,did=[d.session() for _ in range(4)]
   with patch('judge.threading.Thread'):
    d.submit(a,'research','Synthetic public sources')
    d.submit(b,'research','Another public topic')
    d.submit(c,'research','Independent academic topic')
   content='# Committed source register\n\nSynthetic evidence'
   result={'title':'Sources','content':content,'count':1,'observed':42,'coverage':[],'sha256':hashlib.sha256(content.encode()).hexdigest()}
   with d.db() as conn:
    conn.execute("UPDATE runs SET state='running' WHERE session=?",(a,))
    conn.execute("UPDATE runs SET state='running',result=? WHERE session=?",(canonical({'_checkpoint':'source-register/v1','register':result}),b))
    conn.execute("UPDATE runs SET state='unavailable',result=? WHERE session=?",(canonical({'message':'No relevant evidence'}),c))
   with self.assertRaises(ValueError):
    with d.db() as conn:
     conn.execute("INSERT INTO runs VALUES(?, 'research','pending',NULL)",(did,))
     raise ValueError('rollback')
   reopened=Demo(path,search=lambda *_:self.fail('No replay'))
   a1=reopened.state(a)['runs']['research'];b1=reopened.state(b)['runs']['research'];c1=reopened.state(c)['runs']['research']
   self.assertEqual(a1['outcome'],'interrupted');self.assertEqual([e['state'] for e in a1['events']],['pending','running','interrupted'])
   self.assertEqual(b1['outcome'],'partial');self.assertEqual(b1['result']['content'],content)
   self.assertEqual([e['state'] for e in b1['events']],['pending','running','complete'])
   self.assertEqual(c1['outcome'],'unavailable');self.assertEqual([e['state'] for e in c1['events']],['pending','unavailable'])
   self.assertEqual(reopened.state(did)['runs'],{})
   self.assertFalse(reopened.state(a)['lanes']['research']['available'])
   with reopened.db() as conn:self.assertEqual(conn.execute('SELECT count(*) FROM judge_work_events WHERE session=?',(did,)).fetchone()[0],0)
 def test_existing_rows_have_no_invented_history(self):
  with tempfile.TemporaryDirectory() as folder:
   path=Path(folder)/'state.sqlite';d=Demo(path);sid=d.session()
   with d.db() as conn:
    conn.execute('DROP TRIGGER judge_work_events_insert')
    conn.execute("INSERT INTO runs VALUES(?, 'research','interrupted',NULL)",(sid,))
   r=Demo(path).state(sid)['runs']['research']
   self.assertEqual(r['events'],[]);self.assertEqual(r['outcome'],'interrupted')
