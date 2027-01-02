# Expanded Muse chat, source review 2027-01-02

Exact base: FreddyCreates/phantom commit
039627fd2aed6fa8d854a92c49c75449d03e588b, tree
aeaf7b6b7493fa33ea396a66b6910898dbec6a39. All 175 original source
manifest entries and the reconstructed 176-file Git tree were verified.

## User-facing change

Normal fair-policy competition chat can now request **5,000 completion
tokens**, including visible output and reasoning, from Muse Spark 1.3
Standard. It accepts 24,000 exact current UTF-8 bytes and packs up to
24,576 current+retained content bytes (prior context limit 6,144).
No silent current message shortening. Recent history remains opt-in and
thread/session bound; older content may be explicitly excerpted or omitted
from the transmitted context, with original prompts/answers retained.
Receipt details describe actual content bytes, prompt validation ceiling,
completion cap and token usage. The bounded response content cap is
64,000 UTF-8 bytes, rather than the earlier 12,000. The request framing
cap accommodates escaped Unicode and still validates decoded text before
reserve. UI uses actual server limits.

Meta's official documentation, checked 2027-01-02:
- https://dev.meta.ai/docs/muse-spark — model context 1,048,576 tokens.
- https://dev.meta.ai/docs/pricing-rate-limits — Standard Spark input
  $1.25 per million, output $4.25, cached input $0.15; no long-context
  surcharge for Spark. The local meter continues conservative full input.
- https://dev.meta.ai/docs/api-reference/chat-completions/schemas
  — max_completion_tokens includes reasoning and visible generation.
- https://dev.meta.ai/docs/prompt-caching — official token-count endpoint
  applies to rendered Responses input; no live counting call or change
  to the existing Chat Completions transport in this patch.

## Same budget, exact versioned holds

The accepted reported token envelope is 32,768 prompt + 5,000 completion.
The full pre-dispatch local reservation is:

    ceil((32768*125 + 5000*425)/100) = 62,210 micro-USD

Four fair shares remain pinned to $5 total and 250 global admissions:
$1.25 committed cost and at most 62 aggregate admissions per guest. Fresh
guest can reserve 20 full-sized expanded chat holds at once by cost, but
only one model workload may be active; verified actual settled costs
release unused holds. These headroom counts are not new lifetime turn
limits. Existing 20,000 holds for historical normal chat, fixed/model
build and grounded synthesis stay exact. Recorded ASR and realtime
session holds stay in the same shared aggregate. Existing historical
20K row is never repriced or replayed; exact developer contract version
separates older 8,192/2,200, earlier 8,192/1,500 and described build
4,096/3,000 from current expanded 32,768/5,000. Explicit legacy mode
keeps the previous contract; actual CLI fair policy uses expanded.

The retained source and injected adapter are validated again before
dispatch; shape, byte envelope and persisted reserve must agree. The
existing local admission budget cannot be increased or reset by this
patch. **This is not an upstream invoice guarantee:** without the exact
provider tokenizer, byte packing plus 6,144 framing headroom is a
conservative local policy, not a mathematical token count. The actual
provider usage is independently checked, invalid usage pauses additional
admissions and retains the hold. Operator's upstream cap remains
required. No provider request, account, funds, deployment or publication
was made in this source review.

## Verification evidence

A real local HTTP request through the actual judge server and mocked
Muse transport accepted 24,000 UTF-8 bytes (escaped JSON exceeds the
old request limit) and returned the complete >12KB structured-answer
fixture with 32,768 input/5,000 output reported tokens, 62,210 micro-USD
metered, exact stored prompt and answer. Oversized new request failed
before reserve; duplicate did not dispatch another call. Follow-up
preserved the previous answer conclusion with explicit excerpt markers.
Two independently launched Python processes, exact old public source
followed by this candidate on the same disposable database, preserved
historic completed and ASR receipts byte-for-byte, original unresolved
20K hold and four-share policy. Committed (count, micro-USD) before and
after recovery was (3,24521), new expanded pending (4,86731), after
fixture settlement (4,27042). No real account or data.

No live model quality, exact physical browser, ASR, streaming or public
deployment claim. Separate native browser test could not launch because
the existing system Chromium wrapper lacks its executable; no browser
was downloaded. 5000 is the supported completion cap rather than a
promise that every answer reaches that many visible tokens.
