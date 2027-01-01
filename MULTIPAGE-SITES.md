# Phantom multipage static site source — independent review

This is a new, explicit full website lane alongside the proven single-page model design. A reviewed public brief may select **Full website · 2–5 pages** within Build, or use the literal request “Build a full static website for a fictional bicycle repair studio with a home, services and about page.” Users still see and consent to the actual brief. Switching format clears consent. No automatic invocation, publish or credential handling.

## Actual product output

The fixed reviewed Muse Spark 1.3 connector receives the new strict versioned multipage JSON design schema. It can choose coherent theme/layout and specific page copy, sections and cards; no raw HTML, script, URL, commands, or arbitrary assets from a model. The deterministic compiler validates 2–5 distinct short page slugs and generates actual separate HTML pages with a responsive shared style.css and a locally generated fixed-shape brand.svg. The exported site includes actual relative internal navigation and a shared visual language, accessible headings and mobile-responsive layouts. Model text is escaped; no forms, external requests, script, backend, or payment execution.

Phantom's right workspace exposes the real project file tree, page selector, per-page inert preview, source, receipt and exact downloadable ZIP. Preview navigation is controlled by the workspace page selector rather than by links inside the isolated frame. The ZIP itself has real links and local assets. The compiler is deterministic; an archive is regenerated only after recompiling the stored design and matching every source file and exact generation provenance. File hashes and project digest are in phantom-manifest.json. The explicit handoff metadata records a static output directory, index.html entry, no required build command/runtime, review_required, approval_required, and **not deployed**. It is not an actual deployment or automatically selected provider.

## Scope and persistence

- API: POST /api/build with exact body {"description":"reviewed public brief","consent":true,"mode":"multipage"}. Without mode, the single-page path remains unchanged. Invalid mode/extra fields fail.
- Existing 1 build per session, 12 global build admissions, shared 250 model admissions, $5 lifetime cap and 20,000 micro-USD hold remain unchanged. Multipage uses the existing described-build 3,000 output token ceiling. No automatic fallback or replay.
- The exact submitted brief and mode persist in GET /api/state build_request. Completed artifacts, receipts, and downloadable ZIP survive reopen in the same authenticated anonymous session. Cross-session download is refused.
- Explicit CLI/owner workspace persistence, full arbitrary code/application generation, interactive backend logic, remote editing, external media sourcing, custom domains and actual public deployment remain separate review work. The new model schema and visual outcome have not been certified with a live provider.

## Handoff to owner-selected deployment

The manifest and ZIP are portable static source. An owner can review the file tree, exact hashes, all page links and final content, then select a target such as an existing named Kiln repository or Vercel static project. Verify the destination's account and scope; show the exact files, target and any costs; require explicit approval of the actual publication. No connector credential is requested or stored; no remote repo, deployment or DNS changes are included. This source-only candidate never calls external sites.

## Verification

python -m unittest -v test_judge_site_ast.py: deterministic compiler, real internal links, exact archive manifest, strict schema adapter payload with existing bounds, tampered source rejection, SQLite state/receipt persistence and session access, invalid results produce no fake project.

CHROMIUM_PATH=/path/to/chromium python judge_multipage_browser_check.py: actual local 390×844 and 1280×900 Chromium UI, reviewed literal full website brief and format toggle resets consent, actual three-page compiled project from injected fixture, page preview and source, exact ZIP and receipt, reload, then **actual downloaded static site served only on an isolated loopback fixture**; external egress blocked, internal Home/Services/About navigation and local SVG/CSS load verified. These screenshots and fixtures demonstrate the new compiler and UI, not live Muse generation or live publication.

## Session-bound Open Site

The combined owner-facing workspace has a real **Open Site** control. It opens the generated site in a new tab on the existing application host at /api/site/index.html. The exact anonymous session cookie is required on every page and asset request, the completed site is recompiled and its manifest checked before serving, and only generated HTML, fixed CSS and fixed SVG filenames are recognized. No public share token, arbitrary filesystem access, external navigation, remote deployment, scripts or network authority. A stricter Content-Security-Policy disallows scripts, connections and external resources. This is an actual same-session hosted static output, not a public site publication.

Desktop/mobile tests opened the control, navigated the actual same-session Home, Services and About pages, loaded CSS/SVG, reloaded and rejected anonymous/other-session access. Raw traversal, encoded separators, non-generated filenames, query injection and unknown paths returned unavailable. Full site source ZIP remains available. Public deployment or a custom domain is not enabled by this control.
