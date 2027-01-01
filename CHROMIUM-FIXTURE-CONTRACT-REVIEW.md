# Chromium fixture contract correction (test-only)
Base 8990fcf77851ab7a5f3f50dd261b69d616dc850b, tree cd53029826571e9499d7516ee75c60f6626b2ce3. Exact 149 manifest hashes checked before editing.

The isolated Fly Chromium compact-composer check succeeded at opening/closing its compact overlay, then timed out after the research POST waiting for "Open research". The introduced test had injected the old generic private-desk fixture, which returns one provider named "fixture". The described research route correctly requires two reviewed provider coverage rows (Crossref, Europe PMC), so that unsupported request must end unavailable, not fabricate a research result. Replace only the test fixture provider with the already tested synthetic evidence report fixture. Assert completion, exact three-source result, and the UI state matching the actual saved complete versus partial artifact. Runtime unchanged. Added actual loopback HTTP regression proves the invalid fixture is rejected with no downloadable artifact, while two compliant reviewed fixture topics finish with exact source digest and durable state transition records. No real model, source or connector call.

## Subsequent isolated Fly verification (January 1, 2027)

After correcting the two test fixtures, all four actual Chromium workflows passed at 390 and 1280 pixels in the isolated Fly review environment:
- Compact composer: floating tool menu without compressing conversation, explicit synthetic research request, artifact reopen with the draft preserved.
- Durable work activity: actual queued/running/completed status, source download, reload and no replay.
- Saved workspace search: saved citation and exact project file reopen, reload, zero extra admissions.
- Conversation voice: cancellation without a stale draft, local Blob review, edited explicit send, playback stop and no replay.

The fixture contract HTTP regression passed 1/1 on that same isolated environment. A copied old database passed integrity checking: all 12 old tables and 55 existing rows remained exactly unchanged, one additive work-events table was installed, and no active work was present. Tests used only synthetic inputs and loopback, including synthetic microphone/ASR/model fixtures. No physical microphone, new actual provider call or changed publicly hosted runtime is claimed. The original live database and service were untouched. This commit changes tests, documentation and source integrity manifests only; executable product bytes are unchanged from 8990fcf7.
