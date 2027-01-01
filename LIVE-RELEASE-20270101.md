# PHANTOM · Live release evidence

**January 1, 2027 — Fly Hack-mas**

[Open the live judge workspace](https://phantom-judge--sprite-sentinel--default--itsnotai-labs.sprites.app/)

The deployed executable source is [commit `1245eb33`](https://github.com/FreddyCreates/phantom/commit/1245eb331edebf90d06f32f41e666b4eaf2c6231). The exact served `judge.js` SHA-256 is `29618cb177bf636c2a8b6672ffcce215add6b0c7515f96f3cf8010686692ffe9`. Anonymous desktop and mobile requests both returned HTTP 200 and this exact digest after deployment.

## Verification on the actual Fly Sprite

- 152 Python tests executed: 151 passed, one skipped.
- 32 JavaScript tests passed.
- Four Chromium user workflows passed at 390 and 1280 pixels: durable conversation navigation and isolation; research preview with Markdown/PDF exports; verified source download and a local Node preview; and recorded-voice capture/review using a synthetic microphone and ASR fixture.
- An anonymous 390px mobile browser submitted a new meeting-preparation question. A real Meta Muse Spark 1.3 reply came through a Fly Sprites Custom API connector, using 910 tokens and a conservatively metered $0.002443. The exact answer persisted after a full reload with one original model admission and no duplicate admission.

The public judge workspace retains the existing bounded usage ledger and prior guest state. The upgrade was rehearsed against an independently backed-up copy of that database before promotion.

## Scope

Phantom supports conversational work, recorded voice capture and transcription, cited scholarly research, reviewable static software generation, downloadable artifacts and persistent guest conversations. The actual browser fixtures exercise these flows; they do not certify an individual phone's physical microphone. The public judge workspace does not expose owner data, unrestricted external browser control, host-side arbitrary code execution, wallet signing, or financial execution. A generated Node preview remains a portable, local static preview rather than an automatic public deployment.
