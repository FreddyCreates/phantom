# Phantom language preferences — review candidate

This source-only change bundles 36 selectable locales (English plus 35 others), 45 core UI messages per locale, and four right-to-left layouts (Arabic, Hebrew, Persian and Urdu). Locale selection is saved only in browser local storage; it does not authenticate or expand authority. Core shell, chat, voice controls, project/research task choices, consent labels, workspace navigation and source/preview/receipt controls are localized. The full interface, detailed legal/safety/service explanations, low-level errors, source documents, original task content and local command phrase parser are not yet fully localized. Machine-assisted language copy has not undergone native-speaker review for every language.

An explicitly selected locale is an allowlisted preference on reviewed chat requests. The server maps it to a fixed response-language instruction; it cannot contain arbitrary developer instructions. The exact same Muse Spark 1.3 model, token limits, reservation, admission, usage/provenance receipts, opt-in session history and no-fallback behavior remain. Legacy requests without a locale retain the original developer message. A locale change resets the send review but does not erase earlier messages, change accounts or authorize tasks.

Browser dictation requests the selected locale, but actual recognition depends on installed/browser/provider speech support and permissions. Local speech synthesis uses an installed matching local voice only; no remote or mismatched fallback. Dedicated Meta audio transcription remains unchanged; this release does not certify language support or accuracy for 36 spoken languages. Actual model output language/quality and physical phone recognition across the catalog require separate validation. The 36 locale selection labels are interface support and a model preference, not a claim of independently certified model fluency.

Tests:
- `node --test judge-locales.test.cjs judge-conversation-voice.test.cjs`: catalog completeness, persistence, RTL and local voice selection.
- `python -m unittest -q test_judge_locale.py`: exact allowlisted instruction, token/hold scope, SQLite idempotence, history and session separation.
- `CHROMIUM_PATH=/path/to/chromium python judge_locale_browser_check.py`: 390 and 1280 pixel real local browser, all 36 selector values, four RTL directions, Spanish/Arabic reviewed chat fixtures, speech recognition locale hint, same-session history, persisted locale/reload and no external requests.

No provider calls, model charges, live deployment or infrastructure changes were performed for this candidate.

The chat developer instruction also strengthens Phantom's voice-aware conversational persona: natural warmth, direct answers to ordinary questions, sparse useful emoji, clarification only for real ambiguity, concrete reviewed controls when relevant, and no invented execution or outputs. The contract is tested with ordinary and multilingual questions; actual model behavior is not verified by the injected fixture.
