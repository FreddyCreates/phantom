# Phantom character activity

A source-only visual enhancement based on the exact final combined release,
SHA-256 9df3e658a8832dd850c86e79b245c115a5a13fe0d16794fb91b2651fcc92b4d9.
No backend, model adapter, provider, query, quota, or admission changes.

The existing character gently breathes on real microphone/speech states, and
its orbit follows actual in-flight ASR, reviewed submits and observed work/chat
states. The latest assistant avatar moves while work is active or its reply is
spoken. A completed/failed transition is brief and only driven by a terminal
server observation within the current session, not replayed on reopen. Reduced
motion provides static visual indicators and accessible activity labels.

Run `CHROMIUM_PATH=/tmp/chromium python3 judge_avatar_motion_browser_check.py`
with local Chromium and Playwright. Optional PHANTOM_CAPTURE_MOTION=1 uses
Playwright's separately installed video support. Recording and model responses
are synthetic injected fixtures; the actual UI, animation and HTTP/SQLite
journey are real. The tests make no provider calls or external requests. A
recorded fixture is not a physical microphone certification or live-provider
proof.
