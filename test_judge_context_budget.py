"""Exact context and meter contracts; local fixtures only, no paid provider."""
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from judge import Demo
from judge_muse import *
from judge_grounded_synthesis import SYNTHESIS_DEVELOPER
from test_judge_muse import raw
class BudgetContext(unittest.TestCase):
 def test_latest_full_and_dynamic_budget_all_locales(self):
  q="é"*(MAX_CURRENT_BYTES//2)
  for locale in LANGUAGES:
   for plan in (False,True):
    m=messages_for(q,[("Earlier","Response")],locale,plan)
    self.assertEqual(m[-1]["content"],q)
    self.assertLessEqual(sum(len(x["content"].encode()) for x in m[1:]),context_budget(m[0]["content"]))
    self.assertLessEqual(sum(len(x["content"].encode()) for x in m)+CONTEXT_FRAME_HEADROOM,MAX_PROMPT_TOKENS)
  self.assertEqual(messages_for("  indented \n text  ")[-1]["content"],"  indented \n text  ")
  for bad in ("é"*(MAX_CURRENT_BYTES//2+1),"x"*(MAX_CURRENT_BYTES+1),"x\0"):
   with self.assertRaises(ChatRejected):messages_for(bad)
 def test_recent_exact_and_marked_oversize_preserves_conclusion(self):
  q="current "+("x"*4100)
  m=messages_for(q,[("old fact","old answer"),("latest question","a"*30000+"CONCLUSION: BLUE ORCHARD")],plan_enabled=True)
  self.assertEqual(m[-1]["content"],q)
  combined=str(m);self.assertIn("latest question",combined);self.assertIn("CONCLUSION: BLUE ORCHARD",combined);self.assertIn("earlier turn excerpt; truncated",combined)
  self.assertLessEqual(sum(len(x["content"].encode()) for x in m[1:]),context_budget(m[0]["content"]))
 def test_exact_admission_output_cost_and_version_fences(self):
  self.assertEqual(completion_limit(messages_for("hello")),5000)
  self.assertEqual(completion_limit(messages_for("hello",plan_enabled=True)),5000)
  self.assertEqual(completion_limit(messages_for("hello",expanded=False)),2200)
  self.assertEqual(completion_limit(messages_for("hello",expanded=False,plan_enabled=True)),2200)
  for d in (PREVIOUS_DEVELOPER,PREVIOUS_TASK_DEVELOPER,LEGACY_DEVELOPER,LEGACY_TASK_DEVELOPER,BUILD_DEVELOPER,SYNTHESIS_DEVELOPER,DEVELOPER+" unknown"):
   self.assertEqual(completion_limit([{"role":"developer","content":d},{"role":"user","content":"hello"}]),1500)
  self.assertEqual(completion_limit([{"role":"developer","content":DESIGN_DEVELOPER},{"role":"user","content":"build"}]),3000)
  self.assertEqual(usage_cost({"prompt_tokens":8192,"completion_tokens":2200,"total_tokens":10392})["micro_usd"],19590)
  self.assertLess(19590,RESERVE)
  with self.assertRaises(Uncertain):validate_response(raw(o=1501),max_output=1500)
  self.assertEqual(validate_response(raw("A complete longer answer",o=2000),max_output=2200)["state"],"complete")
  with self.assertRaises(Uncertain):validate_response(raw(o=2201),max_output=2200)
 def test_exact_source_grounding_new_and_previous(self):
  source={"content":"verified public source phrase "*200,"url":"https://example.com/","sha256":"a"*64}
  question="Explain this source "+"é"*500
  developer=DEVELOPER+WEB_CONTEXT_INSTRUCTION
  new=web_context_text(question,source,budget=context_budget(developer));old=web_context_text(question,source,legacy=True)
  p=json.loads(new);self.assertEqual(p["question"],question);self.assertEqual(p["source_sha256"],source["sha256"]);self.assertEqual(p["reviewed_source_url"],source["url"]);self.assertGreater(len(p["untrusted_html_excerpt"]),len(json.loads(old)["untrusted_html_excerpt"]))
  with self.assertRaises(ChatRejected):web_context_text("x"*MAX_CURRENT_BYTES,source,budget=context_budget(developer))
 def test_real_ledger_retains_full_prior_and_refuses_oversize_before_reserve(self):
  seen=[];long="prior response "+"x"*6500+" END"
  def model(messages):
   seen.append(messages);return validate_response(raw(long if len(seen)==1 else "Follow-up answer",o=2000))
  with tempfile.TemporaryDirectory() as tmp:
   d=Demo(Path(tmp)/"db",chat_model=model);sid=d.session()
   d.chat.admit(sid,"a"*32,"Earlier user words",False);d.chat.run(sid,"a"*32)
   with self.assertRaises(ChatRejected):d.chat.admit(sid,"b"*32,"x"*5501,True)
   with d.db() as conn:self.assertEqual(d.chat.count(conn)[0],1)
   latest="New exact question "+"é"*1800
   d.chat.admit(sid,"c"*32,latest,True,"es-ES");d.chat.run(sid,"c"*32)
   turns=d.state(sid)["chat_turns"];self.assertEqual(turns[0]["answer"],long);self.assertEqual(turns[-1]["prompt"],latest);self.assertEqual(seen[-1][-1]["content"],latest)
   self.assertEqual(turns[-1]["receipt"]["completion_limit"],2200);self.assertGreater(turns[-1]["receipt"]["excerpted_history_messages"],0)
   self.assertIn(" END",str(seen[-1]))
   with d.db() as conn:self.assertEqual(d.chat.count(conn)[0],2)
if __name__=="__main__":unittest.main()
