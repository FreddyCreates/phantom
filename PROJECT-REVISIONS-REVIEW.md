# Phantom project versioning and deployment handoff — private source review

Base: exact private natural-source + voice combined archive SHA-256
2fa94cc3d53a50d1bdc9961d58d03dc9d9a76337b154084294e2f1b9f07bc7d1
(public base b40ec4688a8fc664df04e73930162767a8f62205). No change to live site.

## Real workflow
An approved static site build stays in its originating conversation and Workspace.
The existing Preview / Source / Receipt viewer now has **Edit project**. Change
the original model design's existing title, description, theme, layout, page
headings/body, section text, and card text. Describe the change and choose Save
new version. This runs the same strict compiler to produce new inspectable files
and inert preview, not another model call, and preserves the initial model
receipt. The conversation's existing project work message identifies the latest
saved revision. Version history retains each prior deterministic source ZIP and
SHA-256; the active Download button uses the exact version URL. There are at most
eight local revisions under the existing guest allowance. Legacy fixed/raw
projects without an editable retained design remain downloadable, not silently
converted. Guest session continuity stays in the existing isolated SQLite store.

A versioned ZIP includes generated static files, existing manifest/REVIEW and
PHANTOM-REVISION.json. The handoff identifies the exact source hash, version,
parent digest, files to publish, private metadata to exclude, entry, and no
build command. No provider or host is selected; no deployment is authorized or
performed. It is a source review package, not a public hosting claim.
Do not publish the review metadata; only the named static files.

## Boundaries
No provider/model call for a revision, no generated script execution, arbitrary
file import, backend, shell, deploy, credentials, new account, or network
capability. Explicit authenticated-to-guest-cookie origin checks and the
original conversation scope are required. SQLite immediate transaction fences
stale concurrent edits, operation ID replay binds exact base/design/note, and
the original result never changes. Every read recompiles exact retained design,
checks the revision chain and recomputes the deterministic ZIP digest. The
original source can still be retrieved independently. Structured resume checkpoint records exact retained page headings and corresponding file hashes (not guessed from the user brief), originating thread, revision decision, compiler verification receipt, source/ZIP hashes and next manual review action. A restart fixture confirms this context survives without replay, even when the brief never contained the actual page fact. This is deterministic source recovery, not a model capability claim. Public text only; do not
enter secrets.

## Verification
Native HTTP fixture uses actual app server, SQLite, injected deterministic model.
Both one-page and multipage builds exercise create, edited preview/source, exact
ZIP digest/download, original archive preservation, cross-session and wrong
thread denial, stale/duplicate and concurrent conflict, no-op/unsupported
content denial, restart and integrity refusal. The staged phone/desktop
Playwright check exercises the same real UI entry point. Actual local Chromium
launch failed: the wrapper /usr/bin/chromium exists but executable
/usr/lib/chromium/chromium is missing. No responsive visual/browser certification
is claimed. No real provider calls or public deployment. Physical microphone and
Medina Internet connector remain separate gates.
