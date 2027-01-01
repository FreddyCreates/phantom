import tempfile,unittest
from pathlib import Path
from judge import Demo,history_scope
from judge_threads import create_thread,ThreadRejected
from judge_muse import validate_response,ChatRejected,MAX_TURNS
from test_judge_muse import raw
from test_judge_research_report import Report
class Threads(unittest.TestCase):
 def test_scope_history_reopen_and_global_budget(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/"judge.db";seen=[]
   def model(messages):seen.append(messages);return validate_response(raw("Answer "+messages[-1]["content"]))
   demo=Demo(p,search=lambda q:Report().evidence(q),chat_model=model);a,b=demo.session(),demo.session()
   with demo.db() as d:
    d.execute("BEGIN IMMEDIATE");t=create_thread(d,a);u=create_thread(d,a)
   self.assertNotEqual(history_scope(a,t),history_scope(a,u));self.assertNotEqual(history_scope(a,t),history_scope(b,t))
   self.assertRaises(ThreadRejected,demo.chat.admit,b,"a"*32,"Other guest",False,None,t)
   for ident,thread,prompt,hist in (("a"*32,"main","Main private fixture",False),("b"*32,t,"Thread one",True),("c"*32,t,"Follow up",True),("d"*32,u,"Thread two",True)):
    self.assertTrue(demo.chat.admit(a,ident,prompt,hist,None,thread));demo.chat.run(a,ident)
   self.assertFalse(any(x["content"]=="Main private fixture" for x in seen[1]));self.assertTrue(any(x["content"]=="Thread one" for x in seen[2]));self.assertEqual(len(seen[3]),2)
   self.assertRaises(ChatRejected,demo.chat.admit,a,"a"*32,"Main private fixture",False,None,t)
   demo.submit(a,"research","Urban canopy",thread_id=t)
   import time
   deadline=time.monotonic()+8
   while demo.state(a)["runs"]["research"]["state"] not in ("complete","unavailable") and time.monotonic()<deadline:time.sleep(.04)
   state=demo.state(a);self.assertEqual(state["runs"]["research"]["thread_id"],t);self.assertEqual(state["chat_remaining"],MAX_TURNS-4)
   self.assertEqual({x["id"] for x in state["chat_threads"]},{"main",t,u});self.assertEqual([x["id"] for x in demo.state(b)["chat_threads"]],["main"])
   # Thread creation never changes global credit counters.
   with demo.db() as d:
    before=demo.chat.quota(d,a);d.execute("BEGIN IMMEDIATE")
    for _ in range(5):create_thread(d,a)
    self.assertRaises(ThreadRejected,create_thread,d,a)
    self.assertEqual(before,demo.chat.quota(d,a))
   other=Demo(p,chat_model=model)
   self.assertEqual(other.state(a)["chat_remaining"],MAX_TURNS-4);self.assertEqual(other.state(a)["runs"]["research"]["thread_id"],t)
if __name__=="__main__":unittest.main()
