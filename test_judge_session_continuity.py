"""Durable quota views and exact forward-only admission sequence; no network."""
import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from judge import Demo,MAX_BROWSER,MAX_RESEARCH
from test_judge_admission import model
from project_artifact import canonical
class ContinuityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"judge.sqlite"
        self.d=Demo(self.path,chat_model=model)
        self.a=self.d.session();self.b=self.d.session()
    def test_global_and_session_lane_status_uses_same_rows(self):
        with patch("judge.notes_browser.available",return_value=True):
            self.assertTrue(self.d.state(self.a)["lanes"]["browser"]["available"])
            with self.d.db() as d:
                for sid in (self.a,self.b):d.execute("INSERT INTO runs VALUES(?,?,?,?)",(sid,"browser","interrupted",None))
            own=self.d.state(self.a)["lanes"]["browser"];self.assertFalse(own["available"]);self.assertEqual(own["session_remaining"],0);self.assertEqual(own["global_remaining"],0);self.assertIn("not replayed",own["reason"])
            other=self.d.state("")["lanes"]["browser"];self.assertFalse(other["available"]);self.assertIn("global allowance",other["reason"])
    def test_exact_forward_admission_order_scope_restart_and_no_backfill(self):
        a=self.a;b=self.b
        # Represent a prior deployed row before evidence was instrumented.
        with self.d.db() as d:
            d.execute("DROP TRIGGER judge_timeline_run")
            d.execute("INSERT INTO runs VALUES(?,?,?,?)",(a,"browser","complete",canonical({"content":"old","jpeg":"fixture"})))
        self.d=Demo(self.path,chat_model=model)
        self.assertEqual(self.d.state(a)["timeline"],[])
        self.d.chat.admit(a,"1"*32,"first chat",False);self.d.chat.run(a,"1"*32)
        with patch("judge.threading.Thread"):
            self.d.submit(a,"research","Public science topic")
        self.d.chat.admit(a,"2"*32,"second chat",False);self.d.chat.run(a,"2"*32)
        with self.d.db() as d:d.execute("INSERT INTO runs VALUES(?,?,?,?)",(b,"research","interrupted",None))
        expected=[{"kind":"chat","item":"1"*32},{"kind":"work","item":"research"},{"kind":"chat","item":"2"*32}]
        self.assertEqual(self.d.state(a)["timeline"],expected)
        self.assertEqual(self.d.state(b)["timeline"],[{"kind":"work","item":"research"}])
        again=Demo(self.path,chat_model=model);self.assertEqual(again.state(a)["timeline"],expected)
        self.assertIn("browser",again.state(a)["runs"])
    def test_new_guest_capacity_does_not_disable_existing(self):
        with patch("judge.MAX_SESSIONS",2):
            self.assertFalse(self.d.state("")["lanes"]["research"]["available"])
            self.assertIn("session capacity",self.d.state("")["lanes"]["research"]["reason"])
            self.assertTrue(self.d.state(self.a)["lanes"]["research"]["available"])
    def test_rollback_no_timeline_and_no_new_admission(self):
        with self.assertRaises(ValueError):
            with self.d.db() as d:
                d.execute("INSERT INTO runs VALUES(?,?,?,?)",(self.a,"research","pending",None))
                raise ValueError("rollback")
        self.assertEqual(self.d.state(self.a)["timeline"],[])
        self.assertTrue(self.d.state(self.a)["lanes"]["research"]["available"])
        self.assertEqual(self.d.state(self.a)["guest_model_quota"]["model_admissions_remaining"],8)
if __name__=="__main__":unittest.main()
