import base64, hashlib, json, os
from unittest.mock import patch
from test_judge import TestJudge
from judge_notes_browser import available

class NotesBrowser(TestJudge):
 def test_fixed_browser_receipt_budget(self):
  if not available():self.skipTest("Operator has not configured offline Chromium")
  a,b,c=self.session(),self.session(),self.session()
  self.assertEqual(self.req("/api/run",{"kind":"browser","consent":False},a)[0],400)
  self.assertEqual(self.req("/api/run",{"kind":"browser","consent":True,"target":"other"},a)[0],400)
  self.assertEqual(self.req("/api/run",{"kind":"browser","consent":True},a)[0],202)
  self.assertEqual(self.req("/api/run",{"kind":"browser","consent":True},a)[0],202)
  # Browser takes longer than the default fast unit test.
  import time
  for _ in range(200):
   r=json.loads(self.req("/api/state",cookie=a)[2])["runs"].get("browser",{})
   if r.get("state") in ("complete","unavailable"):break
   time.sleep(.05)
  self.assertEqual(r["state"],"complete")
  self.assertNotIn("jpeg",r["result"])
  st,h,jpeg=self.req("/api/browser.jpg",cookie=a)
  self.assertEqual(st,200);self.assertEqual(h["Content-Type"],"image/jpeg")
  self.assertEqual(hashlib.sha256(jpeg).hexdigest(),r["result"]["sha256"])
  self.assertEqual(self.req("/api/browser.jpg",cookie=b)[0],404)
  self.assertEqual(self.req("/api/run",{"kind":"browser","consent":True},b)[0],202)
  self.assertEqual(self.req("/api/run",{"kind":"browser","consent":True},c)[0],429)
  for _ in range(200):
   r=json.loads(self.req("/api/state",cookie=b)[2])["runs"].get("browser",{})
   if r.get("state") in ("complete","unavailable"):break
   time.sleep(.05)
  self.assertEqual(r["state"],"complete")
 def test_unavailable_refusal(self):
  with patch("judge.notes_browser.available",return_value=False):
   a=self.session();self.assertEqual(self.req("/api/run",{"kind":"browser","consent":True},a)[0],503)
   self.assertEqual(json.loads(self.req("/api/state",cookie=a)[2])["runs"],{})
