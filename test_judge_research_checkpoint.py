"""Exact committed source-register restore only; no provider call."""
import tempfile,unittest,hashlib
from pathlib import Path
from judge import Demo,canonical

class ResearchCheckpointTests(unittest.TestCase):
 def test_restart_recovers_committed_register_but_not_corrupt_or_incomplete(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'db';d=Demo(path);a,b,c=[d.session() for _ in range(3)]
   content='# Saved public source register\n\nSynthetic fixture evidence'
   data={'title':'Research source register','content':content,'count':1,'observed':42,'coverage':[],'sha256':hashlib.sha256(content.encode()).hexdigest()}
   checkpoint={'_checkpoint':'source-register/v1','register':data}
   with d.db() as conn:
    conn.execute("INSERT INTO runs VALUES(?, 'research','running',?)",(a,canonical(checkpoint)))
    conn.execute("INSERT INTO runs VALUES(?, 'research','running',?)",(b,canonical({**checkpoint,'register':{**data,'content':'modified'}})))
    conn.execute("INSERT INTO runs VALUES(?,'research','pending',NULL)",(c,))
   self.assertIsNone(d.state(a)['runs']['research']['result'])
   recovered=Demo(path,search=lambda *_:self.fail("No provider replay"))
   own=recovered.state(a)['runs']['research'];self.assertEqual(own['state'],'complete');self.assertEqual(own['result']['content'],content);self.assertNotIn('report',own['result']);self.assertIn('interrupted',own['result']['report_unavailable'])
   for sid in (b,c):self.assertEqual(recovered.state(sid)['runs']['research']['state'],'interrupted')
   self.assertFalse(recovered.state(a)['lanes']['research']['available'])
