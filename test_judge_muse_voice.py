import email,io,json,struct,unittest,wave
from unittest.mock import patch,Mock
from judge_muse_voice import *
G="http://sprite.internal/v1/gateway/custom_api/reviewed_fixture"
def wav(frames=16000,channels=1,rate=16000,width=2):
    b=io.BytesIO()
    with wave.open(b,"wb") as w:w.setnchannels(channels);w.setsampwidth(width);w.setframerate(rate);w.writeframes(bytes(frames*channels*width))
    return b.getvalue()
def response(raw=None,status=200,ctype="application/json"):
    r=Mock();r.status=status;r.headers=email.message.Message();r.headers["Content-Type"]=ctype;r.read.return_value=json.dumps(raw).encode() if raw is not None else b"null";r.__enter__=Mock(return_value=r);r.__exit__=Mock(return_value=False);return r
def payload(**kw):return {"sessionId":"fixture-asr","transcript":"Research this topic.","audioDurationMs":1000,"turns":[],**kw}
class TestVoice(unittest.TestCase):
    def test_exact_wav(self):
        self.assertEqual(clip_frames(wav()),16000)
        self.assertEqual(clip_frames(wav(MAX_SECONDS*RATE)),320000)
        for a in [b"",wav()[:-1],wav()+b"x",wav(channels=2),wav(rate=24000),wav(width=1),wav(MAX_SECONDS*RATE+1),wav()[:20]+b"bad!"+wav()[24:]]:
            with self.subTest(length=len(a)):
                with self.assertRaises(VoiceRejected):clip_frames(a)
    def test_exact_request_and_receipt(self):
        opener=Mock();opener.open.return_value=response(payload())
        with patch("judge_muse_voice.urllib.request.build_opener",return_value=opener):
            out=MuseVoiceAdapter(G)(wav(),reserved_micro_usd=VOICE_RESERVE_MICRO_USD)
        req=opener.open.call_args.args[0];self.assertEqual(req.full_url,G+"/v1/asr/transcribe");self.assertEqual(req.get_method(),"POST")
        self.assertFalse(req.has_header("Authorization"));self.assertEqual(req.headers["Accept"],"application/json")
        msg=email.message_from_bytes(("Content-Type: "+req.headers["Content-type"]+"\r\n\r\n").encode()+req.data)
        parts=msg.get_payload();self.assertEqual(len(parts),2)
        self.assertEqual(json.loads(parts[0].get_payload(decode=True)),{"model":MODEL,"audioEncoding":"WAV","mode":"PUSH_TO_TALK"})
        self.assertEqual(parts[1].get_payload(decode=True),wav())
        self.assertEqual(out["receipt"]["audio_samples"],16000);self.assertEqual(out["receipt"]["estimated_micro_usd"],50);self.assertFalse(out["receipt"]["provider_cost_reported"]);self.assertEqual(out["transcript"],"Research this topic.")
        self.assertEqual(opener.open.call_count,1)
    def test_unavailable_and_malformed_response(self):
        for raw in [None,{},payload(transcript=None),payload(audioDurationMs=True),payload(audioDurationMs=9999),payload(turns=[{}]),payload(transcript="x"*4097),payload(sessionId="")]:
            with self.subTest(raw=type(raw).__name__):
                opener=Mock();opener.open.return_value=response(raw)
                with patch("judge_muse_voice.urllib.request.build_opener",return_value=opener),self.assertRaises(VoiceUncertain):MuseVoiceAdapter(G)(wav(),reserved_micro_usd=2000)
                self.assertEqual(opener.open.call_count,1)
        out=validate_response(payload(transcript=" "),16000);self.assertEqual(out["state"],"unavailable");self.assertIsNone(out["transcript"])
    def test_observed_opaque_correlation_and_duration(self):
        # Live schema shape: 51-character opaque ID, 44240 canonical samples
        # (2765ms) and provider duration rounded to 2800ms.
        opaque=("asr/session+opaque=/:"+"A"*60)[:51]
        out=validate_response(payload(sessionId=opaque,transcript="Open the workspace and show the preview",audioDurationMs=2800),44240)
        self.assertEqual(out["state"],"complete");self.assertEqual(out["receipt"]["duration_ms_ceil"],2765)
        self.assertEqual(out["receipt"]["provider_duration_ms"],2800)
        self.assertEqual(out["receipt"]["provider_session_sha256"],hashlib.sha256(opaque.encode()).hexdigest())
        self.assertNotIn(opaque,json.dumps(out["receipt"]));self.assertNotIn("provider_session_id",out["receipt"])
        for invalid in ("", "a"*513,"hello\nworld","hello\tworld","   ", "x"+chr(127)):
            with self.assertRaisesRegex(VoiceUncertain,"Invalid transcription correlation") as e:validate_response(payload(sessionId=invalid),16000)
            self.assertEqual(e.exception.category,"response-correlation")
    def test_safe_categories(self):
        for data,category in [(payload(audioDurationMs=9999),"response-duration"),(payload(turns=[{}]),"response-turns"),(payload(transcript=None),"response-transcript"),({},"response-field-shape")]:
            with self.assertRaises(VoiceUncertain) as e:validate_response(data,16000)
            self.assertEqual(e.exception.category,category)
        opener=Mock();opener.open.return_value=response(payload(),status=429)
        with patch("judge_muse_voice.urllib.request.build_opener",return_value=opener),self.assertRaises(VoiceUncertain) as e:MuseVoiceAdapter(G)(wav(),reserved_micro_usd=2000)
        self.assertEqual(e.exception.category,"provider-http-429")
        opener.open.return_value=response(payload(),ctype="text/plain")
        with patch("judge_muse_voice.urllib.request.build_opener",return_value=opener),self.assertRaises(VoiceUncertain) as e:MuseVoiceAdapter(G)(wav(),reserved_micro_usd=2000)
        self.assertEqual(e.exception.category,"response-media-type")
    def test_fail_closed_before_dispatch(self):
        with patch("judge_muse_voice.urllib.request.build_opener") as open:
            for g in ["https://other.invalid","http://sprite.internal/v1/gateway/custom_api/abc?x=y","http://sprite.internal/v1/gateway/custom_api/a/b"]:
                with self.assertRaises(VoiceRejected):MuseVoiceAdapter(g)
            for reserve in [0,True,1999,2001,None]:
                with self.assertRaises(VoiceRejected):MuseVoiceAdapter(G)(wav(),reserved_micro_usd=reserve)
            with self.assertRaises(VoiceRejected):MuseVoiceAdapter(G)(b"x",reserved_micro_usd=2000)
            open.assert_not_called()
    def test_error_and_response_limit_no_retry(self):
        for res in [response(payload(),status=429),response(payload(),ctype="text/plain"),response(payload(transcript="x"*40000))]:
            opener=Mock();opener.open.return_value=res
            with patch("judge_muse_voice.urllib.request.build_opener",return_value=opener),self.assertRaises(VoiceUncertain):MuseVoiceAdapter(G)(wav(),reserved_micro_usd=2000)
            self.assertEqual(opener.open.call_count,1)
        opener=Mock();opener.open.side_effect=TimeoutError("private details")
        with patch("judge_muse_voice.urllib.request.build_opener",return_value=opener),self.assertRaisesRegex(VoiceUncertain,"not replayed"):MuseVoiceAdapter(G)(wav(),reserved_micro_usd=2000)
        self.assertEqual(opener.open.call_count,1)
        with self.assertRaises(VoiceUncertain):NoRedirect().redirect_request(None,None,None,None,None,None)
if __name__=="__main__":unittest.main()
