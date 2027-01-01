"""Judge-only reviewed Meta ASR transport. Caller must reserve the shared cap before dispatch."""
import hashlib,json,re,secrets,struct,urllib.request,urllib.error,socket
MODEL="muse-voice-transcribe-1.0"
RATE=16000
MAX_SECONDS=20
MAX_AUDIO_BYTES=44+MAX_SECONDS*RATE*2
MAX_RESPONSE_BYTES=32768
MAX_TEXT_BYTES=4096
VOICE_RESERVE_MICRO_USD=2000
VOICE_MAX_SESSION_ADMISSIONS=2
class VoiceRejected(ValueError):pass
class VoiceUncertain(ValueError):
    # Only controlled categories (no external headers, body, audio or credentials).
    def __init__(self,message,category="voice-validation"):
        super().__init__(message);self.category=category if re.fullmatch(r"[a-z0-9-]{1,64}",category) else "voice-validation"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise VoiceUncertain("Unexpected transcription redirect","provider-redirect")
def clip_frames(audio):
    """Exact browser-generated canonical 44-byte WAV. No metadata or auxiliary chunks."""
    if not isinstance(audio,bytes) or not 46<=len(audio)<=MAX_AUDIO_BYTES:raise VoiceRejected("Use a 16 kHz mono PCM WAV recording up to 20 seconds")
    try:
        riff,n,wave,fmt,fmt_n,encoding,channels,rate,byte_rate,align,bits,data,n_data=struct.unpack_from("<4sI4s4sIHHIIHH4sI",audio)
    except struct.error:raise VoiceRejected("Invalid WAV recording") from None
    if (riff,wave,fmt,fmt_n,encoding,channels,rate,byte_rate,align,bits,data)!=(b"RIFF",b"WAVE",b"fmt ",16,1,1,RATE,RATE*2,2,16,b"data") or n!=len(audio)-8 or n_data!=len(audio)-44 or n_data%2 or not 2<=n_data<=MAX_SECONDS*RATE*2:
        raise VoiceRejected("Use canonical mono 16-bit PCM WAV at 16 kHz")
    return n_data//2
def multipart(audio):
    boundary="phantom-"+secrets.token_hex(24)
    while boundary.encode() in audio:boundary="phantom-"+secrets.token_hex(24)
    settings=json.dumps({"model":MODEL,"audioEncoding":"WAV","mode":"PUSH_TO_TALK"},separators=(",",":")).encode()
    def head(v):return ("--"+boundary+"\r\n"+v+"\r\n\r\n").encode()
    body=head('Content-Disposition: form-data; name="request"\r\nContent-Type: application/json')+settings+b"\r\n"+head('Content-Disposition: form-data; name="audio"; filename="recording.wav"\r\nContent-Type: audio/wav')+audio+b"\r\n"+("--"+boundary+"--\r\n").encode()
    return boundary,body
def validate_response(raw,frames):
    """Meta's documented buffered PUSH_TO_TALK response has no reported model or cost."""
    if not isinstance(raw,dict) or set(raw)!={"sessionId","transcript","audioDurationMs","turns"}:raise VoiceUncertain("Unverified transcription response","response-field-shape")
    sid=raw["sessionId"];t=raw["transcript"];ms=raw["audioDurationMs"]
    # The provider correlation value is opaque, not a URL, token or selector.
    # Accept bounded printable opaque Unicode (including provider punctuation), then
    # hash it for the receipt rather than persisting or returning raw provider ID.
    if not isinstance(sid,str) or not sid.strip() or not sid.isprintable() or len(sid.encode("utf-8"))>512:raise VoiceUncertain("Invalid transcription correlation","response-correlation")
    correlation_hash=hashlib.sha256(sid.encode("utf-8")).hexdigest()
    # Local sample count is exact; provider duration can be rounded to an integer ms.
    local_ms=(frames*1000+RATE-1)//RATE
    if type(ms) is not int or not 0<ms<=MAX_SECONDS*1000 or abs(ms-local_ms)>80:raise VoiceUncertain("Unverified transcription duration","response-duration")
    if raw["turns"]!=[]:raise VoiceUncertain("Unverified transcription mode","response-turns")
    if not isinstance(t,str) or len(t.encode("utf-8"))>MAX_TEXT_BYTES or any(ord(c)<32 and c not in "\n\t" for c in t):raise VoiceUncertain("Invalid transcript","response-transcript")
    transcript=t.strip()
    # $0.18/hour = 50 micro USD/sec. Estimate is not a reported charge.
    estimate=(frames*50+RATE-1)//RATE
    receipt={"provider":"Meta Model API","configured_model":MODEL,"model_reported":False,"transport":"fly-custom-api","provider_session_sha256":correlation_hash,"audio_samples":frames,"sample_rate_hz":RATE,"duration_ms_ceil":local_ms,"provider_duration_ms":ms,"estimated_micro_usd":estimate,"reserved_micro_usd":VOICE_RESERVE_MICRO_USD,"provider_cost_reported":False}
    return {"state":"complete" if transcript else "unavailable","transcript":transcript if transcript else None,"receipt":receipt,"error":None if transcript else "No speech was transcribed. This clip was not replayed."}
class MuseVoiceAdapter:
    def __init__(self,gateway):
        if not isinstance(gateway,str) or not re.fullmatch(r"http://sprite\.internal/v1/gateway/custom_api/[A-Za-z0-9_-]{3,120}",gateway):raise VoiceRejected("Reviewed Meta custom connector unavailable")
        self._url=gateway+"/v1/asr/transcribe"
    def __call__(self,audio,*,reserved_micro_usd):
        # This parameter is set only by the authenticated server's transaction,
        # never from a user request. It is not itself proof of durable reservation.
        if type(reserved_micro_usd) is not int or reserved_micro_usd!=VOICE_RESERVE_MICRO_USD:raise VoiceRejected("Shared judge budget reservation required")
        frames=clip_frames(audio);boundary,body=multipart(audio)
        req=urllib.request.Request(self._url,data=body,headers={"Content-Type":"multipart/form-data; boundary="+boundary,"Accept":"application/json"},method="POST")
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=35) as res:
                status=res.status
                if status!=200:raise VoiceUncertain("Transcription response unavailable",f"provider-http-{status}" if type(status) is int and 100<=status<=599 else "provider-http-invalid")
                if res.headers.get_content_type()!="application/json":raise VoiceUncertain("Transcription response unavailable","response-media-type")
                raw=res.read(MAX_RESPONSE_BYTES+1)
            if len(raw)>MAX_RESPONSE_BYTES:raise VoiceUncertain("Transcription response too large","response-size")
            try:parsed=json.loads(raw)
            except (ValueError,UnicodeError):raise VoiceUncertain("Transcription unavailable","response-json") from None
            return validate_response(parsed,frames)
        except VoiceUncertain:raise
        except urllib.error.HTTPError as error:
            code=error.code
            raise VoiceUncertain("Transcription unavailable; not replayed",f"provider-http-{code}" if type(code) is int and 100<=code<=599 else "provider-http-invalid") from None
        except (TimeoutError,socket.timeout):raise VoiceUncertain("Transcription unavailable; not replayed","provider-timeout") from None
        except urllib.error.URLError:raise VoiceUncertain("Transcription unavailable; not replayed","provider-network") from None
        except Exception:raise VoiceUncertain("Transcription unavailable; not replayed","provider-transport") from None
