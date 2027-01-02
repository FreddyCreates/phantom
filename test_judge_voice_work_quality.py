"""Actual ledger + model contract fixtures, no paid inference or external fetch."""
import tempfile,unittest
from pathlib import Path
from judge import Demo
from judge_muse import *
from judge_threads import create_thread
from test_judge_muse import raw
from test_judge_task_plan import envelope
class VoiceWorkQuality(unittest.TestCase):
 def test_varied_same_thread_words_and_plan_contract(self):
  prompts=[
   ("Summarize this: The lab observed 12 trees, and six cooled the sidewalk.",False,None,"The supplied observation describes 12 trees; six cooled the sidewalk.",None),
   ("What proportion did that represent?",True,None,"Six of twelve is one-half.",None),
   ("¿Puedes explicar ese resultado en español?",True,"es-ES","Seis de doce equivale a la mitad.",None),
   ("Find scholarly evidence about urban tree canopy cooling.",True,None,"I can collect public scholarly sources for this topic.",("research","Urban tree canopy cooling","none")),
   ("Change the saved project's heading to River Studio.",True,None,"Open the saved project and use Edit project to save a new version.",("view","build","none"))
  ]
  seen=[]
  def adapter(messages):
   i=len(seen);seen.append(messages)
   self.assertEqual(messages[-1]["content"],prompts[i][0])
   answer,action=prompts[i][3:5];a=action or ("none","","none")
   return validate_response(raw(envelope(answer,*a)))
  with tempfile.TemporaryDirectory() as tmp:
   demo=Demo(Path(tmp)/"db",chat_model=adapter,agent_plans=True);sid=demo.session()
   with demo.db() as conn:thread=create_thread(conn,sid)
   for i,(prompt,history,locale,answer,action) in enumerate(prompts):
    ident=("%032x"%(i+1));self.assertTrue(demo.chat.admit(sid,ident,prompt,history,locale,thread_id=thread));demo.chat.run(sid,ident)
    turn=demo.state(sid)["chat_turns"][-1]
    self.assertEqual((turn["prompt"],turn["answer"],turn["thread_id"]),(prompt,answer,thread))
    self.assertEqual(bool(turn.get("task_plan")),bool(action))
    self.assertEqual(demo.state(sid)["runs"],{}) # no proposal executes itself
   self.assertIn(prompts[0][0],[m["content"] for m in seen[1]])
   self.assertIn(response_language("es-ES"),seen[2][0]["content"])
   self.assertEqual(len(seen),5)
 def test_old_pending_task_and_current_prompt_recognized(self):
  self.assertTrue(task_messages([{"role":"developer","content":LEGACY_TASK_DEVELOPER}]))
  self.assertTrue(task_messages(messages_for("Question",locale="es-ES",plan_enabled=True)))
  self.assertIn("provided-text summary",TASK_DEVELOPER)
  self.assertIn("substantive answer now",TASK_DEVELOPER)
  self.assertIn("Edit project",TASK_DEVELOPER)
if __name__=="__main__":unittest.main()
