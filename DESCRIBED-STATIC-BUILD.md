# Reviewed described static project lane

Local source-only candidate; no actual provider call, production passage, deployment or external action tested.

- UI presents editable public project description (up to 1,600 UTF-8 bytes), explains that it goes to the existing reviewed Muse connector, and requires actual human consent. POST /api/build with exactly {"description": "...", "consent": true}, same-origin authenticated anonymous session. Response 202. No prior chats or owner data included.
- Shares existing one build per session, 12 global build admissions, 250 shared model admission ceiling, $5 lifetime budget and $0.02 reservation, shared worker lock, exact verified provider receipts, and no retry after uncertain outcome. A described build consumes the existing fixed build slot, not an additional service quota. Identical prompt retries return same build; changed mode/description returns 409. No fallback to another connector.
- GET /api/state includes build_request {description,mode} for the selected session only. Existing build result /api/build.zip remains. Existing fixed demo /api/run remains unchanged for its own lane.
- Static contract accepts bounded HTML/CSS with local stylesheet only, inert controls and exact app.js comment, rejects executable code, forms, external references, unsupported service requests and obvious credential markers. Input/output checks are deliberately conservative; they are not a proof of semantic safety or a general secret detector. No private content should be entered. Existing sandboxed inert preview remains intact. Source is review-required and not deployed.
- Local injected model verifies actual SQLite persistence, explicit HTTP consent, mode conflict, same-ledger settlement, session isolation, restart, no fallback, unsupported output rejection, and existing regression tests. A real provider response adhering to this additional strict contract remains unverified.

Tests: python -m unittest -q test_judge_described_build.py test_judge_muse_build.py test_judge_muse.py test_judge_voice_ledger.py test_projects.py

## Structured design compiler v2

New described requests ask the same verified Muse Spark 1.3 model for a structured design specification instead of raw code. Meta documents strict JSON-schema response formatting at https://dev.meta.ai/docs/structured-output and https://dev.meta.ai/docs/cookbook/structured-output . The internal schema is fixed and strict: theme/layout enums, title/summary/hero, bounded section and card text. The local compiler independently validates exact fields, lengths, list bounds and source-content restrictions, escapes model text, emits accessible static HTML/CSS and inert app.js, then reruns the original independent static source validator. It cannot execute, navigate, fetch, sign or deploy. Themes and layout differ based on model choice; content derives from the model's design, not a prepared page. The artifact and ZIP manifest contain the actual design spec, its SHA-256 and compiler identifier, separate from provider receipt and compiled source digest.

The historical raw-source developer identity remains recognized and stored receipts remain readable; existing completed or unavailable jobs are not automatically retried. New requests only use the versioned design prompt; no fallback to raw-code generation. Legacy fixed and chat paths are unchanged. Same 4,096 prompt / 3,000 completion observed-token envelope, maximum 17,870 microUSD under the existing 20,000-microUSD hold; shared budget and session admission unchanged.

Offline tests use injected schema outputs rather than claiming actual model behavior. Actual new provider compatibility and useful output still require an explicitly approved live certification.
