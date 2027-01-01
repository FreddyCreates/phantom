"""Unit guard that public speech integration has no new action/API route."""
import unittest
from pathlib import Path
class VoiceRouteContract(unittest.TestCase):
 def test_adapter_verbatim(self):
  root=Path(__file__).parent
  import hashlib
  # Git blob hash of unchanged Pocket engine; exact upstream MIT source.
  data=(root/"pocket-turn.js").read_bytes()
  self.assertEqual(hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest(),"bf446d0117875e6a83678f41500b5be26cbaad25")
  self.assertIn("MIT License",(root/"POCKET-VOICE-LICENSE.txt").read_text())
 def test_no_voice_route(self):
  root=Path(__file__).parent
  server=(root/"judge.py").read_text()
  self.assertNotIn("/api/transcribe",server);self.assertNotIn("/api/speak",server)
  self.assertIn('set(body)-{"thread_id"}!={"kind","consent"}',server)
if __name__=="__main__":unittest.main()
