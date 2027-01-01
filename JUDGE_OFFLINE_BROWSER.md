# Offline Notes browser workload

This judge-only action opens an owned, static in-memory Notes page in an actual local Chromium instance, enters a fixed reading plan, verifies both fields and captures a JPEG. The plan is an authored fixture, not a claimed live research result. No user-provided browser target, script, selector, URL or text is accepted. No API or browser session/cookie from the owner app is available.

The existing explicit consent and anonymous judge session are required. A single job per session and at most two jobs across the durable judge DB lifetime are admitted transactionally, including failures/interruption. The image is separately scoped to its existing session, served no-store, and its SHA-256 and readback steps are returned in the receipt. Browser execution is serialized with other judge work, and a timed subprocess is stopped at 15 seconds.

Default: unavailable. Operator may set PHANTOM_NOTES_CHROMIUM to an already installed trusted absolute executable path if the same Python environment already has Playwright. No dependency installation or live activation is implied. Runtime absence, timeout and missing readback fail closed; no screenshot is synthesized. Fixed offline fixture has a deny-all content security policy except embedded style, and browser context blocks requests. No external provider, credential, transaction, or website is involved.

Validation:
- PHANTOM_NOTES_CHROMIUM=/path/to/chromium python -m unittest test_judge_notes_browser -q
- PHANTOM_NOTES_CHROMIUM=/path/to/chromium CHROMIUM_PATH=/path/to/chromium python judge_notes_browser_check.py

The actual environment hosting Phantom must independently certify runtime availability before advertising browser work.
