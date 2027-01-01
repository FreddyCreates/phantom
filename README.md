# Phantom

<p align="center">
  <img src="phantom-cover.jpg" alt="Phantom — conceptual brand illustration" width="100%">
</p>

**Your personal work agent, with a persistent workspace.**

Phantom connects conversation to a working space for research, software source and the files that come out of a task. Talk or type a request, review it, follow the work, and return to the result later.

[Open Phantom](https://phantom-judge--sprite-sentinel--default--itsnotai-labs.sprites.app/) · Built on Fly Sprites for Hack-mas 2026 · [Changelog](CHANGELOG.md) · [Initial live verification](LIVE-RELEASE-20270101.md)

## Latest live update · January 1, 2027

Phantom now has a simpler composer: **+ · message · Voice · send**. Use + to add an image to Work, research a topic, or build a project; optional tools stay folded away. In Work, search saved files and citations across your guest session, reopen the original artifact, and inspect actual task activity. A partial result stays marked partial; an interrupted task does not automatically replay.

[See the current release and what was verified](CHANGELOG.md#january-1-2027--workspace-and-composer-update).

## What you can do

- **Talk with Phantom.** With an approved model connector configured, Phantom answers ordinary questions. Your session can recover earlier conversations, and you explicitly choose whether to share them with the next turn.
- **Research a topic.** Give it a public scholarly topic; it queries Crossref and Europe PMC, creates a real cited source register, and saves a downloadable Markdown file.
- **Build a project.** Describe a small static HTML/CSS project rather than select a sample. Phantom asks the model for a structured original design and compiles it into validated source. Inspect the inert preview and source tree, then download a verified ZIP. This is a static website builder, not arbitrary code execution.
- **Work with voice.** Record locally, review the clip and transcription, send the editable request, and optionally hear replies using device speech. An approved transcription connector is optional; browser-native playback is separate.
- **Find and return to your work.** Search saved file names, retained text, source citations and image names in Work, then reopen the exact file or artifact. Task activity shows recorded status changes; results stay scoped to the same guest session. Desktop and mobile share the same task model.
- **Continue to Senda.** Reviewed service handoffs open real travel eSIM, wallet, swap, send and payment pages in Senda. Transactions and signatures remain entirely with the user.

The runtime can run on Fly Sprites or locally. Reviewed model connector calls can use the Sprite connector rather than placing credentials in the application source.

## Engineering

The public judge room and the private owner workspace are different trust boundaries. The public room is an isolated, bounded session environment. Generated code never executes on its host, and external financial actions are not performed by Phantom.

- [Build contract](DESCRIBED-STATIC-BUILD.md)
- [Research contract](DESCRIBED-SCHOLARLY-RESEARCH.md)
- [Voice interaction](JUDGE_CONVERSATION_VOICE.md)
- [Persona](PHANTOM_PERSONA.md)
- [Engineering history and run instructions](ENGINEERING.md)
- [Release evidence](RELEASE-EVIDENCE.md)

The public workspace's Browser lane is a bounded offline Chromium task with a real capture, not unrestricted Internet control. This public source does not contain a remote interactive browser or external automation connector. The physical phone microphone and speaker still require device testing.

The cover above is an illustration, not an image of physical Phantom hardware.

## Run locally

Python 3.11+ on Linux. See `ENGINEERING.md` for separate private and judge room configuration; no model provider is enabled by default, and you need a reviewed connector for live model generation.

```bash
python -m pip install -r requirements.txt
python -m unittest -q
python judge.py --state ./private-judge-state --port 8081
```

Do not publish owner capabilities, real user state, connector credentials, or unreviewed deployment configuration.

## Integrated workspace foundations

- Full 2–5 page static sites with local assets, source files, downloadable ZIP and session-bound Open Site navigation. External hosting remains a separate reviewed step.
- A 36-language interface selector, four right-to-left layouts, and a selected-language model hint; provider language fluency is not certified by interface coverage.
- Optional Talk mode with explicit audio and ordinary-chat consent, bounded conversation turns, microphone gating, edit window and local spoken response. Work and service requests remain drafts for separate review.
- Forward-only conversation/work ordering, read-only allowance reasons, and expired-session view clearing.

These integrations preserve existing guest and shared model caps; they do not grant owner authority, public deployment rights, external browsing or financial execution. See MULTIPAGE-SITES.md, PHANTOM_LANGUAGES.md, HANDSFREE-REVIEW.md and SESSION-CONTINUITY-REVIEW.md.


## Source update • January 1, 2027

- **Natural requests and actual work.** Opt-in structured plans in the same ordinary model turn can propose a public scholarly task or a static website. Review the exact topic or brief and choose Start; the existing workload produces the actual saved artifact. No hidden classification call or automatic external action.
- **Research relevance.** The two bounded scholarly indexes favor available abstracts, screen substantive concept overlap, deduplicate source identities and inspect up to two reviewed primary sources. Irrelevant leads are excluded; when only relevant metadata exists, a source register is retained instead of an unsupported paper.
- **Voice and conversation history.** Native WebAudio microphone frames, local pause detection with explicit transcript review, on-device speech retry and scoped conversation history. Remaining guest allowances are visible. Physical iPhone hardware and every device speech engine are not certified.
- **Saved work.** Scoped chats and selected artifacts reopen, including user-reviewed image uploads (PNG/JPEG, normalized server-side; no model vision or encrypted-vault claim), downloadable research source/PDF where supported and verified multipage site files.
- **Portable local website preview.** Download the Node preview ZIP, extract it, run `node preview.mjs` on a computer with Node 20+, and open `http://127.0.0.1:4173/`. Pages, CSS and local assets are verified at startup. This is a bounded local preview, not a hosted deployment; no extra app backend or infrastructure is required.

See [the earlier public source verification](PUBLIC-SOURCE-RELEASE.md) and [current live release changelog](CHANGELOG.md). The previous source verification is a historical snapshot, while the changelog identifies the features subsequently observed live. Model and transcription providers are disabled by default for a new local installation; `--enable-agent-plans` is opt-in with an existing reviewed model connector. Use a separate empty local guest database and review all generated output before external publication.
