"""Direct SQLite admission integration: realtime reservations use the same fair cost pool."""
import unittest,tempfile
from pathlib import Path
from judge import Demo
from judge_admission import own_model_usage,global_model_inflight
from judge_fair_policy import DEFAULT_FAIR_SHARES
from judge_muse import RESERVE
class IntegratedCustomerTests(unittest.TestCase):
 def test_fair_and_realtime_share_exact_conservative_hold_and_active_fence(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/"db";d=Demo(path,fair_shares=DEFAULT_FAIR_SHARES,realtime_adapter=object());sid=d.session();other=d.session()
   with d.db() as db:
    before=d.chat.quota(db,sid);self.assertEqual(d.chat.count(db),(0,0))
   ident,_=d.realtime.admit(sid,"main",False,None)
   with d.db() as db:
    self.assertEqual(own_model_usage(db,sid,committed=True),(1,d.realtime.reserve,1))
    self.assertEqual(global_model_inflight(db),1)
    self.assertEqual(d.chat.count(db),(1,d.realtime.reserve))
    q=d.chat.quota(db,sid);self.assertEqual(q["model_hold_remaining_micro_usd"],before["model_hold_remaining_micro_usd"]-d.realtime.reserve)
    self.assertEqual(q["model_admissions_remaining"],before["model_admissions_remaining"]-1)
    self.assertEqual(d.chat.admission_error(db,sid,RESERVE)[1],409)
    self.assertEqual(own_model_usage(db,other,committed=True),(0,0,0))
   d.realtime.finish(sid,ident,False)
   d=Demo(path,fair_shares=DEFAULT_FAIR_SHARES,realtime_adapter=object())
   with d.db() as db:
    self.assertEqual(own_model_usage(db,sid,committed=True),(1,d.realtime.reserve,0))
    self.assertEqual(d.chat.count(db),(1,d.realtime.reserve));self.assertEqual(global_model_inflight(db),0)
    self.assertIsNone(d.chat.admission_error(db,sid,RESERVE))
if __name__=="__main__":unittest.main()
