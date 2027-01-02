# Phantom competition guest admission: source review

This is a **private source-only** candidate based on exact source ZIP SHA-256
`d606339a054ff571d2eec8318a0990c78a73fa1235d53902e4ac8a0e2f55f378`.
No production setting, model provider, live account, public release, or funds
were changed. All tests use disposable databases, injected synthetic responses
and loopback HTTP, not real model credits. The competition guest allowance is
not the model's capability or a proposed restriction on ordinary future accounts.

## Actual source change

- Leave the existing shared cap $5 (= 5,000,000 integer micro-USD) and 250
  admissions; reserve 20,000 micro-USD before a chat/model build/synthesis, and
  2,000 before a recorded ASR clip. No second budget or replay.
- The initial reviewed 16-share fixture divided both existing caps by 16
  (historical fixture; see competition successor below); one guest can admit up to 15 model workloads and
  commit at most $0.312500. A share is an accounting allowance, not a reservation
  for each guest: 64 guest IDs can exist but all compete within the same total.
  There is no new hard maximum of five chats or two/eight recordings. A recorded
  voice turn plus a subsequent chat still uses two actual model workloads. Build
  and synthesis share the same pool. Existing verified settled text cost
  releases unconsumed reserve; unknown or interrupted work and recorded voice
  retain its full hold. Fair mode is a competition policy, not product billing.
- Remaining counters are the number of *currently* reservable full-cost slots,
  constrained by remaining guest and aggregate count/budget; queue availability
  separately checks concurrency/provider pause. They are not predictions of
  how many final responses a model can generate.
- Each SQLite admission still has the existing exact transaction and
  request/session ID. Pinned fair policy identity is durable in the same DB.
  Existing legacy state upgrades without deleting any rows or resetting usage.
  Restart with mismatched shares or legacy mode against a pinned DB fails
  before work recovery. Changing that policy requires reviewed migration;
  `--judge-legacy-limits` is compatibility for an unpinned legacy database,
  never a way to reset the same live state. Direct library constructors keep
  legacy default for old integrations; actual judge CLI passes fair policy.
- CLI enables the existing same-call, metered structured task proposal path
  by default. `--disable-agent-plans` explicitly selects compatibility for a
  provider that doesn't support the structured response; old
  `--enable-agent-plans` still accepted. This enables natural reviewed proposals
  only for actual existing research, single/multipage build and workspace view.
  Ordinary user chat is still useful beyond these kinds; model response alone
  cannot dispatch work, make purchases or approve external actions. Existing
  pasted source context does not gain instruction/approval authority.
- Source database migration is an accounting rule change only. No new auth,
  generic browsing, connector credential, unrestricted execution, or UI
  behavior is added. Sibling realtime implementation must add all realtime
  reservations to this exact aggregate count/cost, per-guest count/cost and
  inflight comparisons in the same SQLite transaction before any release.
  Do not introduce a separate realtime allowance or claim this patch certifies it.

## Controls inventory, as read in the exact baseline

| Source behavior | Why it exists / approval status | Candidate |
| --- | --- | --- |
| Shared $5 and 250 admission ceiling, pre-reserve model calls; exact response model and usage, integral tariff-to-cost, no provider fallback on ambiguous result | User authorized bounded $5 judge test; underlying protection needed. The 250 ceiling and hold sizes are source policy, not individually user-approved | Preserve unchanged; verified receipts only release unused text hold |
| 5 chat lifetime turns; 2 recordings by default or opt-in 8; 8 joint admissions and $0.124 worst-case hold (legacy extra voice adds 6 and $0.012) | Arbitrary early judge allocation; not model limitation or individually approved; user explicitly objects | Replace in actual CLI by fair shared count/cost; legacy compatibility explicit |
| 64 guest IDs total; at most 8 new IDs / 60 seconds; per verified SID at most 120 reads and 40 writes / 60 s, process-local monotonic rate window | Source-only finite fairness/backpressure to protect shared event; not individualized user mandate | Preserve. Durable guest and model ledgers still hold after restart; rate buckets can expire or restart; no IP tracking |
| One paid pending/running per guest; max 8 global paid pending/running; worker lock, CLI state directory lock, SQLite immediate reservation, no deleting rows to reclaim budget | Double execution and concurrent reservation safety | Preserve |
| Per-guest server session random 256-bit SID, server-side ownership; exact reviewed HTTPS Host/Origin, no forwarded header trust, same-origin checks, HTTP-only SameSite Strict secure cookie on HTTPS; invalid, duplicate or unknown cookie rejected | Required guest isolation and ingress integrity; not actual named account/authenticated owner | Preserve; guest identity is not a verified human |
| Judge-only private local state directory and no symlink, separate from owner databases. State served no-store with restrictive CSP, no-referrer, nosniff, bounded request/connection handling, restricted browser permissions | Privacy and browser isolation | Preserve; not a claim of end-to-end encryption, user auth or multi-tenant enterprise identity |
| Request ID bound to text, thread, selected history, locale/source and exact content; review/consent for each action, thread/session ownership, exact retained source/register/packet digests, project revision CAS with old versions available | Stale/cross-session/duplicate and consent protection | Preserve |
| One retained run/artifact slot each research, public web, build, offline browser; globally 12 combined research+web, 12 build, 2 browser; up to 8 revisions of original build; main plus 7 extra threads | Mixed original database shape and guest resource policy, not an inherent agent capability limit. Not individually user-approved | Unchanged: replacing needs actual versioned work IDs, migration and workspace tests; no silent overwrite/duplicate |
| 8,192 maximum prompt tokens, 2,200 modern chat output tokens (1,500 legacy), bounded current UTF-8 text 5,500 bytes; exact current message not silently truncated, selected recent context budget; described build bounds 4,096 prompt/3,000 output; 20,000 micro-USD reserve | Current provider tariff and worst-case hold together; not model max context claim. Increasing requires verified cost and transport | Preserve |
| Recorded voice canonical 16kHz mono 16-bit PCM WAV up to 20 seconds, transcript size/duration validation, consent and metadata-only ledger, no raw audio persisted by ledger; provider cost/model report absent so full reserve held | Current recorded ASR transport safety and cost, not a conversational voice turn limit | Preserve; physical mic and live streaming not proven here |
| Image import finite size (5 MiB each, 3 per guest, 64 items/64 MiB total), supported validated content, explicit removal; no arbitrary upload execution | Artifact storage policy / safety; concrete size limits not individually approved | Preserve |
| Default no configured chat/provider, recorded voice and public page reader need explicit operator config; exact connector, no redirects; direct provider key mode loopback only; actual browser lane offline fixture only; reviewed static compiler, no arbitrary JS execution | Actual capabilities and security boundaries; no general external automation, payment or uncontrolled tool access | Preserve, except default structured *proposal*, previously feature flag, now ordinary bounded chat capability |
| Failed or interrupted work has durable uncertainty/receipt and no automatic redispatch; partial/unavailable content not fabricated; duplicate request matches original or refuse; no provider error body/keys emitted to user | Prevent duplicate billing, actions and invented output | Preserve |

Existing code paths: judge.py, judge_admission.py, judge_muse.py,
judge_voice_ledger.py, judge_muse_voice.py, judge_threads.py,
judge_project_revisions.py, judge_image_artifacts.py. Security inventory applies
to this exact source baseline/candidate and not unverified production state, the
sibling realtime path, or universal account policy. Individual numeric limits
were not separately affirmed by the user unless stated in the row. A future
authenticated paid/member account needs its own actual tier/receipt policy
rather than inheriting judge guest lifetime counters.

## Verification

Run:
```sh
python -m unittest -v test_judge_fair_policy.py test_judge_admission.py test_judge_voice_ledger.py test_judge_muse_voice.py test_judge_muse.py test_judge_task_plan.py test_judge_context_budget.py test_judge_grounded_synthesis.py test_judge_muse_build.py
```
56 tests passed, including six new checks. Real local HTTP accepted seven chat
turns; natural scholarly proposal appeared inert, a purchase proposal was not
exposed as an action; no work was dispatched. Nine chat and three recordings
consumed 12 shared admissions, then three more chats exhausted that guest's
share. A second guest remained eligible under shared total. 2,521 integer
micro-USD was observed per validated fixture text completion, 2,000 per
recording held. Concurrent reservation across two users admitted only one when
global headroom was deliberately limited to one hold. Interrupted work stayed
uncertain with full hold, could not replay, and exact policy survived restart;
legacy migration retained all five historic turns and authorized a sixth.
No provider, public host or real audio/physical microphone was called. No
actual cost was incurred.

### Competition-only integrated successor
The reviewed CLI default is now four shares (up to $1.25 and 62 shared admissions per new guest, bounded by the unchanged global $5 / 250 admissions). Explicit 16-share compatibility remains, including the prior test evidence above. Existing pinned databases are not rewritten or reset; changing a pin requires separate migration review.
