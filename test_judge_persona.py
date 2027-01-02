import unittest,tempfile
from pathlib import Path
from judge import Demo
from judge_muse import DEVELOPER,BUILD_DEVELOPER,MAX_INPUT_BYTES,MAX_PROMPT_TOKENS,MAX_OUTPUT_TOKENS,CHAT_RESERVE,PRIOR_CONTEXT_DEVELOPER,messages_for,usage_cost,validate_response
from judge_described_build import DESCRIBED_DEVELOPER
from test_judge_muse import raw
class Persona(unittest.TestCase):
 def test_identity_and_honest_work_boundary(self):
  for text in ("You are Phantom","personal work agent","Muse Spark 1.3","reviewed controls","text turn cannot invoke them","Never invent sources","never silently act or spend","ask only the smallest clarification","supplied"):
   self.assertIn(text,DEVELOPER)
  self.assertLessEqual(len(DEVELOPER.encode()),1400)
  self.assertIn("Speak as Phantom, not as a model brand",DEVELOPER)
  self.assertIn("skip internal labels or capability lists",DEVELOPER)
  for ordinary in ("Hello what is this platform ?", "Explain compound interest", "Write a polite note to my colleague", "What did we discuss before?", "Can you find public research on soil moisture?"):
   msgs=messages_for(ordinary);self.assertEqual(msgs[-1],{"role":"user","content":ordinary});self.assertEqual(msgs[0]["content"],DEVELOPER)
  self.assertNotEqual(DEVELOPER,BUILD_DEVELOPER);self.assertNotEqual(DEVELOPER,DESCRIBED_DEVELOPER)
 def test_existing_prompt_history_budget_and_receipt_bound(self):
  m=messages_for("Who are you?",[("x"*(MAX_INPUT_BYTES-100),"a"),("latest","answer")])
  self.assertEqual(m[0],{"role":"developer","content":DEVELOPER})
  self.assertLessEqual(sum(len(x["content"].encode()) for x in m[1:]),MAX_INPUT_BYTES)
  self.assertLessEqual(usage_cost({"prompt_tokens":MAX_PROMPT_TOKENS,"completion_tokens":MAX_OUTPUT_TOKENS,"total_tokens":MAX_PROMPT_TOKENS+MAX_OUTPUT_TOKENS})["micro_usd"],CHAT_RESERVE)
 def test_actual_ledger_injected_prompt(self):
  with tempfile.TemporaryDirectory() as tmp:
   seen=[]
   def adapter(messages):
    seen.append(messages);return validate_response(raw("Fixture identity answer"))
   demo=Demo(Path(tmp)/"persona.sqlite",chat_model=adapter);a=demo.session();b=demo.session()
   demo.chat.admit(a,"a"*32,"Who are you?",False);demo.chat.run(a,"a"*32)
   demo.chat.admit(b,"b"*32,"What can you do?",True);demo.chat.run(b,"b"*32)
   self.assertEqual(seen[0][0]["content"],PRIOR_CONTEXT_DEVELOPER);self.assertEqual(len(seen[1]),2)
   self.assertEqual(demo.state(a)["chat_turns"][0]["answer"],"Fixture identity answer")
if __name__=="__main__":unittest.main()
