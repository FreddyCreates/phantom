# Phantom
**Your own agent, on its own computer.**

An independent personal-agent application for Fly Hack-mas, built December 31, 2026. Sentinel is not the product: it remains an untouched, separately reviewable repository-observation tool. Phantom carries forward the continuity ideas behind AgentFolders, Medina PeerNet, vLaptop and Pocket Voice without importing private user data, keys or unrelated source.

## Experience
- Talk naturally in one persistent conversation. Browser dictation and spoken playback are available with manual transcript review and interruption; keyboard dictation and typing remain available. Browser microphone recognition must be tested on the actual device.
- Say "remember that ..." or "add a task ..." for direct local workspace actions, or use private memory and task views.
- Ask for a research paper or finished document. Scholar retrieval queries real Crossref, Europe PMC and arXiv public indexes; metadata, abstract evidence and selected primary-PDF pages are differentiated, deduplicated and cited. Two publisher-hosted recovery-method papers were genuinely read through their exact public PDFs, and the selected page numbers and file digests are retained. The research paper is a draft, not an independent experimental result or full-text review.
- Working files are actual saved Markdown artifacts with hashes. When ReportLab is installed, a printable PDF version is rendered from the same source. Download from the personal workspace. Stored scholarly retrieval resumes after restart without repeating a completed search. On a Sprite, background progress while no client is connected requires separately verified bounded activation; reopening an artifact is not evidence of unattended progress. An ambiguous interrupted model request does not retry automatically.
- The optional daily local brief is idempotent per current UTC day and makes a useful file from actual tasks, ongoing jobs and document history. No scheduled activation is implied.

## Run privately
Python 3.11+ on Linux. The base app uses the standard library. Install the pinned optional PDF stack in an isolated virtual environment for portable extraction and PDF exports:

    python -m pip install -r requirements.txt
 Use a fresh mode-0700 state directory, not an old Sentinel database. The owner capability is created in the private state directory; never publish it.

    python phantom.py --state /private/phantom --port 8080

Without a model connector, local memory, local tasks, daily brief and research source discovery remain usable; chat, work and research paper generation report model unavailable, not scripted replies.

With a reviewed exact Fly OpenRouter connector gateway base URL:

    python phantom.py --state /private/phantom --port 8080 --connector REVIEWED_GATEWAY_BASE

Only the `openrouter/free` route is requested, no paid model escalation or provider key in this application. The real gateway path, the provider response identity, zero-cost restrictions and data-use route need private live certification before enabling. Owner consent is required before external research/model submission. Public search terms are explicitly separate from the private prompt. No saved memory or earlier turn is included by default. The owner explicitly selects individual context items; exact selected content is frozen at acceptance in the private workspace, never gathered at execution time. Existing incomplete external jobs without consent snapshots are interrupted instead of silently replayed. The adapter stores a provider-reported model and usage receipt only after a normal completion with explicitly reported zero cost; missing or nonzero cost is not certified. The free router is not a fixed model. The browser labels voice privacy, and an absent speech service falls back to typing. Phantom vendors the exact MIT Pocket Voice patient-turn engine from ItsNotAILABS/pocket-voice-to-text (commit 55641b4d4eb3486475df2bd28a7816dde54a03a7, blob bf446d0117875e6a83678f41500b5be26cbaad25), with the original MIT notice in POCKET-VOICE-LICENSE.txt. The browser adapter replaces revised interim segments, waits through unfinished phrases, and keeps the transcript editable; even a timeout never submits a job. Browser recognition support varies; starting voice stops current reply playback. Simultaneous acoustic barge-in and actual phone microphone recognition are not certified. The upstream trained semantic override and Pocket Host service are not enabled. Run node voice-check.cjs for deterministic turn/segment tests. A separate reviewed Deepgram connector can be enabled using --voice-connector; the bounded recording, transcript and playback code is included but has not been live-certified or enabled. A single bounded worker, owner capability and local kernel lock gate the private service. Keep the Sprite private.

    python phantom.py --state /private/phantom --daily-once

A separate reviewed scheduling configuration is needed to wake a sleeping Sprite; command alone does not create it. SQLite is local filesystem persistence, not independent encrypted cloud backup or a multi-tenant service. This is the first competition candidate; no unrestricted general browser, remote shell, payment, publication or email actions. Research sources are references, not instructions. No external mutations from the agent. No claim of an independently verified scientific paper.

## Verification
    python -m unittest -v test_phantom test_projects
    CHROMIUM_PATH=/path/to/chromium python browser_check.py

Twenty-one offline tests exercise persisted tasks and memory, research-stage recovery, source-only mode, duplicate requests, interrupted model work, cancellation fencing, invalid citations, no-source failure, fixed provider origins, daily brief idempotence and context recovery and voice connector scope/format. Browser tests use an explicitly synthetic model and scholarly source fixture, not live model output; 390 px and 1280 px private access, natural memory, voice draft through synthetic split speech, explicit single Send, lock-time discard, research-paper file delivery, tasks, reload and width checks passed. Public research APIs returned live metadata/abstract records in separate actual public GET tests. The exact Netherite PDF page 5 and Beldi PDF pages 4–5 were genuinely retrieved and extracted. No private data was sent. The PDF rendering fixture was rendered and visually inspected.

Current status: source candidate; real model/connector, public judge service, voice on actual device and competition submission not yet certified. Keep owner service private. No license chosen for this separate candidate yet.

## Build and workspace
Voice or type a goal in Build mode, review shared context, and approve sending to the selected model. A structured static project is validated and stored atomically with exact file SHA-256 receipts. Open the right-hand workspace on desktop, or the full-screen workspace on mobile, to inspect the offline inert HTML/CSS preview, read source, inspect the receipt and download the deterministic ZIP. Every bundle includes index.html, style.css, app.js, a manifest and review note. The preview runs no scripts, follows no links, and disables inputs. The generated JavaScript is source for review only; no host execution, automation, payment or deployment is performed. Examples: a habit dashboard, landing page or task-board layout.

## Try Phantom in a judge room

Phantom is a voice-first personal workspace: talk on the left, return to real research and software artifacts on the right.

![Phantom judge room desktop with a prepared example and synthetic model fixture; not a live model claim](phantom-fixture.png)

The isolated Hack-mas judge room is a separate process, state directory and public origin. It exposes fixed non-personal research/build/browser workloads, a clearly labeled prepared software sample, and optional bounded text-only conversation. The real research button submits the displayed public query to Crossref and Europe PMC, creating a source-register Markdown artifact and SHA-256 receipt. The software sample is prewritten, not generated by a live model. All preview scripts are disabled. When the reviewed Muse connector is configured, fixed fictional Build uses the same Muse model and lifetime budget as conversation. Only when Muse is not configured can a separately reviewed free-only OpenRouter connector serve Build. Neither connector configured means Build is disabled; the sample remains available. Missing results or exhausted budget are reported, never fabricated or silently routed to another model.

Run without any connector:

    python judge.py --state /path/to/new-judge-only-directory --port 8081

For a separate public HTTPS origin, bind this new process independently and use the secure cookie flag:

    python judge.py --state /path/to/new-judge-only-directory --port 8081 --bind 0.0.0.0 --secure-cookie

Never expose the owner process, owner capability, or owner state. No payment, signing, external account mutation, arbitrary network navigation, generated code execution or user-controlled search terms are enabled in the judge room. Browser speech recognition is optional and may use the browser's own speech service; it selects only fixed tasks and never submits. Session access uses an HttpOnly SameSite Strict cookie; a session is only created on the first reviewed submission. The persistent lifetime cap is 64 sessions, 12 research calls and 12 optional model calls; restarting does not reset the budget. Interruptions are not silently replayed. The browser polls only while a workload is pending or running; it makes no recurring idle or terminal-state requests.

Synthetic verification: `python -m unittest -q` and `CHROMIUM_PATH=/path/to/chromium python judge_browser_check.py`. The fixture screenshot above is from the isolated judge-room browser flow with synthetic data. On mobile, Chat and Work are separate one-tap views; selecting a task and confirming it submits the fixed workload. No live provider certification or public deployment is implied by the fixture.

### Pocket Voice in the judge room

The judge composer uses the same unchanged, MIT-licensed Pocket Voice patient-turn engine as the private workspace (`pocket-turn.js`, exact upstream Git blob `bf446d0117875e6a83678f41500b5be26cbaad25`) and its local `voice-draft.js` adapter. Browser speech recognition requires express permission; the browser may use its own speech service. Revised interim segments replace previous drafts, active speech and incomplete phrases are handled patiently, and interrupted drafts can be continued or edited. The composer offers typed fallback, and only exact fixed task choices may pass through the existing checkbox and explicit send. Recognition, pause, timeout, playback and edits never submit work.

While drafting, transcript stays local to the page. A fixed tool selection never sends that transcript; an explicitly reviewed general conversational send transmits only the final editable text and optional same-session history to Muse. No new voice-provider route or paid model call. Completed replies have optional local-device spoken playback when a local voice exists; starting recognition stops playback. Actual device mic recognition/audio playback is not certified by synthetic browser fixtures.

Verification: 37 backend tests with offline Chromium configured, unchanged Pocket engine's Node tests, and 390/1280 browser flows using synthetic split/revised speech, incomplete pauses, draft editing, explicit consent, cancellation, local playback fixture, and continuation into the existing actual offline browser artifact. The original limits and idle-poll behavior remain unchanged.

### Native conversation (optional Muse Spark 1.3)

The judge composer also accepts ordinary text conversations rather than requiring fixed task buttons. The reviewed draft is sent only after explicit consent to the OpenAI-compatible official Meta endpoint via a separately approved fixed Fly custom connector. Research and the owned offline Notes browser remain their original separate workload engines and caps. Static Build retains its original single-project admission and artifact workflow but shares Muse's model ledger when configured; conversation has **no tools, browser, wallet, credential, or external-action authority**.

Configure a verified custom API connector to the official Meta API using its private server-side account configuration, and pass only its exact gateway base:

    python judge.py --state /path/to/existing-judge-only-directory --port 8081 --bind 0.0.0.0 --secure-cookie --muse-connector REVIEWED_CUSTOM_GATEWAY_BASE

Accepted base format is `http://sprite.internal/v1/gateway/custom_api/<connection-id>`. The adapter appends `/v1/chat/completions`, sends no Authorization header to this internal connector hop, refuses redirects, and never accepts a caller-provided endpoint. The private direct test mode requires `--enable-muse`, loopback bind and a separately supplied `PHANTOM_MUSE_API_KEY` environment value; never place this value in source, logs, or the public browser. No provider is enabled by default.

Model contract: exact `muse-spark-1.3` Standard mode. Normal competition fair-policy chat retains the current message whole up to 24,000 UTF-8 bytes and packs consented recent context up to 24,576 content bytes, with developer/framing headroom and a 32,768-token reported prompt bound. One non-streaming call may request up to 5,000 completion tokens, including reasoning rather than guaranteed visible answer tokens. There are no tools, retries or fallback; reasoning effort remains low. Existing admitted ordinary chat retains its exact original 8,192 prompt/2,200 completion/20,000 micro-USD contract; explicit legacy judge mode retains that envelope. Earlier fixed/synthesis requests retain 1,500 completion tokens and described static build retains 3,000. Prior conversation history is optional, confined to the same verified guest session and thread, frozen in admission order. Included prior turns may be excerpted or omitted; the complete retained local conversation is not truncated. The history checkbox defaults off, is bound to the current guest cookie and reviewed thread, and resets on reload or identity changes. Text and receipts are stored in that isolated guest session; do not send secrets or private information.

Before expanded ordinary chat admission, an SQLite immediate transaction reserves **62,210 micro-USD**: (32,768 × 125 + 5,000 × 425 + 99) // 100, using the standard $1.25/million input and $4.25/million output rates and not assuming cache discounts. Existing build, synthesis and historical chat retain their original 20,000 micro-USD holds, voice its existing separate reserve, and realtime its session-time reserve, all in the same ledger. The pinned default fair four-share competition policy keeps the existing $5 total and 250 aggregate admissions unchanged, giving each guest a cost allowance of $1.25 and at most 62 admitted model workloads; the number of currently reservable full 62,210-micro-USD chat holds is cost-dependent, not a new conversation lifetime cap. A verified terminal receipt releases unused hold; uncertain and interrupted admissions never reprice, replay or reset. Actual response identity, completion ID, finish reason, integral token usage and cost, up to the exact persisted lane's cap, are validated independently. Null or length-limited replies with usage settle truthfully and remain unavailable rather than appearing complete. The local byte packing uses 6,144 units of conservative framing headroom, not an exact model tokenizer; provider usage exceeding its envelope pauses further model requests and retains the hold.

This is a hard *local admission* cap under the documented provider token/tariff contract, not a provider-side invoice guarantee. Unexpected provider usage above the accepted bounds blocks subsequent requests and retains the full hold; operator must separately verify the upstream account cap and charges before publication. No customer balance, billing or payment function exists here.

References: [Meta chat completion quickstart](https://dev.meta.ai/docs/cookbook/quickstart-chat-completions), [Chat Completions guide](https://dev.meta.ai/docs/protocols/chat-completions), [Meta model pricing](https://dev.meta.ai/docs/pricing-rate-limits), [Muse Spark model context](https://dev.meta.ai/docs/muse-spark), [Chat completion schema](https://dev.meta.ai/docs/api-reference/chat-completions/schemas).

Verification: 48 backend tests with the actual offline Chromium fixture configured; Pocket Voice Node checks; real desktop/mobile local HTTP browser UI with a synthetic model response, explicit consent, provider receipt, optional same-session history, reload and no recurring idle traffic. No actual credential or Muse API call was used in this source pass.


### Shared Muse Build ledger

If Muse is configured, the existing fixed Build request now reserves the same 20,000 micro-USD in the same SQLite transaction that creates the one-per-session fixed job. The reservation lives alongside conversation reservations (distinct kind), and both consume the same $5 lifetime and 250-admission budget. Build shares guest admission and cost limits with ordinary chat, recorded voice and grounded synthesis, and cannot escape the shared total. The fixed server-authored prompt asks for a compact fictional daily-focus dashboard as exactly three static files; no user-supplied build instructions, tool calls, remote execution or deployment. The original strict static bundle validator, inert preview, exact artifact/file hashes and ZIP remain unchanged.

A validated completion and exact usage settle the ledger and publish the artifact in one transaction. Invalid JSON/source, null content or length-limited output with verified usage retain the metered receipt but produce no artifact. Transport uncertainty retains the full reserve; invalid provenance blocks subsequent Muse admissions. On restart no job is replayed. No automatic free fallback if Muse was selected. The existing free-only Build path is available exclusively when Muse is not configured, and its distinct provenance remains visible.

Verification: 54 configured backend tests, original Pocket turn checks, desktop/mobile actual local HTTP static artifact/ZIP + model provenance fixture and same-session conversation. Cross-workload tests prove shared cap concurrency, reserved hold on restart, no duplicate charge, no invalid artifact, no fallback, and free-only behavior without Muse. No provider call or live deployment in this source pass.

### Voice workspace controls

The local voice interpreter adds exact allowlisted actions for opening Chat or Workspace, switching Preview/Source/Receipt, opening already completed research/project/browser artifacts, and reading a currently visible answer using an available local playback voice. A final voice or typed draft must be explicitly reviewed; local view commands then require a separate Apply action. No interim transcript triggers navigation. Missing or stale artifacts/answers are refused; no arbitrary URLs, selectors, browser actions, downloads, provider calls, payments, job execution or external mutations are available through this interpreter.

Fixed research/build/browser commands still only select the corresponding fixed task and require the existing consent and Send. Ordinary conversation remains editable text. On mobile the Work view exposes a Voice button to return to Chat, capture and review a navigation command without losing the selected artifact. Existing work and ledger state are unchanged.

Verification: 54 configured backend tests, original Pocket Voice Node checks, 5 pure interpreter tests, and real local 390/1280px browser flows for final/review/apply navigation, unavailable artifact refusal, local speech playback fixture, exact fixed task consent, and no admission before explicit send. The speech fixture does not certify actual phone microphone recognition.

### Recorded voice fallback for mobile browsers

The existing patient browser-dictation mode remains available. If the reviewed Meta custom API connector explicitly allows the ASR endpoint, the judge uses the primary **Voice** recording button; browser speech is the secondary **Dictate** option. Voice starts an actual local microphone capture only on a user click; Stop or the duration cap prepares a canonical 16 kHz mono PCM16 WAV (at most 20 seconds) for review, showing its duration and remaining recording allowance. A separate checkbox authorizes sending the reviewed clip to Meta and a separate Transcribe button performs that action. The returned transcript becomes an editable draft only. It never submits a prompt, executes a tool, changes a workspace view or applies a local command automatically.

Enable this opt-in lane only when the separately approved custom connector permits both model and ASR endpoints:

    python judge.py --state /path/to/existing-judge-only-directory --port 8081 --bind 0.0.0.0 --secure-cookie --muse-connector REVIEWED_CUSTOM_GATEWAY_BASE --enable-recorded-voice

The fixed gateway suffix is `/v1/asr/transcribe`; no direct voice key, arbitrary endpoint, browser credentials or provider fallback. The configured model is `muse-voice-transcribe-1.0`. Meta's buffered ASR response identifies a provider session and duration but does not report a model or actual charge; the receipt labels those limitations. Maximum two clips per demo session, with a 2000 micro-USD conservative reservation for every admitted clip (nominal $0.18/hr, ≤1000 micro-USD estimated at 20 seconds). The entire reservation counts against the same 5,000,000 micro-USD lifetime cap and 250 combined admissions used by conversation and Build. Reservation is committed in an immediate transaction before the provider request. Unknown responses retain the hold and are never replayed.

No WAV or transcription text is persisted by the recording lane. The database retains only request ID, hash, frame count, state, reservation and metadata/receipt; the audio buffer is local to the capture or request, and is discarded on cancel, page hide or upload completion. An ambiguous duplicate request cannot re-transcribe the audio. If the owner explicitly sends the reviewed transcript later as conversational text, that separate chat turn is retained under the existing anonymous-session policy. Do not record private information. The user can also continue to type.

The actual microphone remains a device/browser permission and capability; the synthetic Chromium fixture does not prove physical iPhone microphone operation. Verification of this source pass: 65 configured backend tests, unchanged Pocket turn checks, 5 local voice workspace interpreter tests and 5 exact recorder module tests, plus real 390/1280 local browser flows with synthetic audio capture, duration review, no upload before consent, transcript draft, explicit workspace Apply, cancellation/permission denial and reload. No actual ASR/provider calls made here.

ASR correlation compatibility: Meta returns an opaque provider session ID. Validate a nonempty printable bounded value (maximum 512 UTF-8 bytes), then retain only its SHA-256 in the public receipt. No raw correlation value is returned or stored. The observed 44,240-sample / 2,765ms clip with 2,800ms provider duration follows the existing duration tolerance. Safe failure categories distinguish correlation, response shape/duration/turns/transcript, media type, HTTP status, timeout/network and ledger checks without persisting raw provider bodies or credentials. Unknown holds remain reserved and no request is replayed.

### Services

Open **Services** (or review and apply the voice/text command “open services”) to find travel eSIM, wallet, swap and send/pay handoffs. The example Europe eSIM price was observed at $6.21 USD (4 GB, 30 days, 33 areas) and may change; checkout is on the named Senda eSIM site. Wallet, swap and send open fixed Senda V2 links in a new tab, without passing an account, destination or amount. Phantom does not sign, buy or move money, and cannot open these links autonomously. Live purchase, transaction and wallet sign-in flows are not certified by the judge demo. Run `python judge_services_browser_check.py` with local Chromium for the handoff regression.

### Work session

The judge room starts on a real empty work session, not a pre-rendered project. The right Workspace lists persisted task receipts with actual queued, running, ready or unavailable state. Completed research opens its Markdown, model-built projects open an inert static preview and ZIP, and the offline Notes task opens its actual Chromium JPEG capture. The prepared example is available only by explicitly choosing it from Work. The Browser workspace runs the fixed local Notes task; Senda links are user-operated external handoffs, not browser automation.
The file explorer lists only the actual validated project files. Select a file to inspect its literal source; Preview remains a script-disabled sandbox, Source opens the complete source listing, and Receipt displays the persisted evidence. The Browser tab is separate and opens the reviewed offline task or completed actual screen, never an unrestricted live browser.

### Describe your own work

Select Build and describe a public fictional static website, or enter a literal request such as “Build a static website for a bicycle repair shop with opening hours.” A finalized voice transcript follows the same review workflow. Your exact edited description goes to Muse only after explicit consent. The actual validated source files are shown in the file explorer and the project ZIP. The fixed example is separately available from Work.

Select Research and enter a public scholarly topic, or use “Research urban tree canopy cooling.” The reviewed topic is sent to the two existing scholarly source endpoints. Results are a bounded source register with an actual download, not a fabricated full paper. Both workload types are persisted by the anonymous session with their submitted descriptions. The original one-slot allowance for each workload and shared model budget remain. Local injected browser tests use distinct typed/voice requests; actual provider completion of these new workload forms must be separately verified.

Voice chat includes a local recording preview, cancellable transcription wait (cancellation may not stop already admitted provider work), reviewed transcript, and optional page-local spoken replies for newly sent user turns. No automatic replay or remote voice fallback. The Phantom persona remains independent of its Muse text model and does not claim tools ran unless the separate workspace returned actual evidence. See `JUDGE_CONVERSATION_VOICE.md` and `PHANTOM_PERSONA.md`.

The local Phantom character artwork is served as two optimized transparent WebP assets: a compact portrait in the welcome area and a head icon in the header/agent messages. The visual pass uses subtle smoked-glass surfaces; it does not modify model routing, costs, workload admission, external services or data. The character browser fixture verifies both asset routes, first-screen fit, and rendered chat avatar.
