# Phantom changelog

[Open Phantom](https://phantom-judge--sprite-sentinel--default--itsnotai-labs.sprites.app/) · [Public source](https://github.com/FreddyCreates/phantom) · [Project guide](README.md)

## January 1, 2027 — Workspace and composer update

**Live public interface:** the official workspace was checked read-only after the update. The current public source snapshot is [`b40ec468`](https://github.com/FreddyCreates/phantom/commit/b40ec4688a8fc664df04e73930162767a8f62205). The update does not change the public workspace's authority or the user's existing conversation history.

### What's new

- **One agent, one composer.** The compact + menu prioritizes images, research and projects. Other tools and manual voice settings are folded away. The existing Voice button and consent controls remain.
- **Find past work.** Search retained files, cited source-register entries, saved report text and image filenames across conversations in the same guest workspace. Reopen the actual saved file or source, without running the task again.
- **Follow actual work.** Work records observed queued, running, completed, interrupted and unavailable states. Partial evidence stays usable when a full report is unavailable. Saved activity is not a simulated percentage, and an interrupted task does not automatically replay.
- **Real deliverables remain in the workspace.** Text conversations, scholarly source registers, retained research reports and downloadable static website source use existing reviewed runtime paths. The user can inspect source, preview, provenance and receipts.

### Evidence and boundaries

| Capability | Evidence |
|---|---|
| Compact composer, saved search, Work activity | Visible on the official live web interface |
| Mobile/desktop composer, work status, search and voice workflows | Actual isolated Chromium tests at 390 and 1280 pixels using synthetic fixtures |
| Existing live model conversation | Earlier live model-response and reopening test in the [initial verification](LIVE-RELEASE-20270101.md) |
| Exported project and scholarly research artifacts | Existing real artifact and receipt workflows; see [release evidence](RELEASE-EVIDENCE.md) and [review verification](CHROMIUM-FIXTURE-CONTRACT-REVIEW.md) |
| Existing stored work | Migration exercised against a copy before promotion; existing records preserved |

Search is local to retained workspace data; no live web search, image OCR, full account/cloud vault indexing or model call is triggered by a query. Retrieved citation metadata is not independent verification of a paper's claims; reports retain only available evidence and mark missing coverage. Synthetic microphone and playback tests do not certify every device or an individual iPhone's physical microphone. The hosted remote Medina Browser connection is not verified or part of the public workspace. No automatic external code deployment, wallet signing or financial execution is available.

[Detailed review evidence](CHROMIUM-FIXTURE-CONTRACT-REVIEW.md) · [Composer](SINGLE-COMPOSER-REVIEW.md) · [Work activity](WORK-ACTIVITY-REVIEW.md) · [Saved-work search](SAVED-WORK-SEARCH-REVIEW.md)

## January 1, 2027 — Initial competition release

The initial public workspace supported conversation, recorded voice review and transcription, scholarly source retrieval, reviewable static software source, downloadable artifacts and persistent guest-session conversations. [Read the original live release evidence](LIVE-RELEASE-20270101.md). This historical receipt is retained unchanged; it is not the evidence for every later update.
