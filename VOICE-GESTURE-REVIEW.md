# Primary voice-chat pass

Exact base: animated avatar source a74e998cb70805c444c492c246568eb7c5f1897337ab56e36c75482b2dec89b5.

The previous manual Voice clip button and separate Talk button represented two
different flows. Voice chat is now the prominent live-conversation entry,
requiring explicit audio + ordinary-text consent. Clip remains a separate
reviewed manual recording. Dictate is the browser's independent recognition
path. With consent, voice chat records canonical 16 kHz mono PCM WAV, detects
the end of an utterance or accepts Done speaking, displays an editable
transcript, waits the existing three-second edit window, submits only ordinary
chat, presents the model response and uses the selected local device voice.
Work and external/financial actions remain review-only. The original two-clip,
90-second and account/ledger limits remain unchanged.

A browser-microphone callback watchdog stops a session if no PCM frames arrive;
the UI shows actual input activity and distinguishes permission/device failure.
WebKit-prefixed AudioContext support, constrained mono request and bounded
resume recovery are covered by local fixtures. A playback-start watchdog
detects blocked speech and directs the user to tap Listen. Voice selection
uses real matching local device voices only (automatic is the fallback);
voice URI is page/browser preference, not provider credential or account data.
Preview is explicit; no network TTS. Device speech may be absent in an embedded
browser; type, Clip, browser Dictate or opening the site directly in Safari are
explicit alternatives. No physical iPhone or installed WebKit engine was
available; the mobile Chromium fixture uses a webkitAudioContext-only
synthetic hardware shim, so this is not proof of physical Safari support.

Clear chat view locally hides the existing displayed messages and work
timeline. Restore reverses it. It does not delete, reset the guest allowance,
create an account, erase history, or change saved artifacts. The same operation
can be invoked by an exact reviewed voice command and Apply; no automatic
action. History inclusion remains explicit.

No server, provider, financial capability, billing or live deployment change.
All verification uses local HTTP, SQLite and synthetic audio/provider inputs.
