# Phantom public-source update

This release contains general conversation, bounded public scholarly research, voice capture/transcript review, durable guest chats and image artifacts, reviewed static site generation, exact-source ZIPs, and a portable local Node preview kit. It does not contain a private browser connector, account credentials, unrestricted browser or financial action execution, or a deployment configuration.

The existing Python service owns durable workspace state and model reservations. The downloaded Node kit is a local static, read-only preview (30 minute lifetime, exact manifest/file digests, loopback only), not a second hosted app service. Run `node preview.mjs` inside the extracted preview kit. No npm install is needed.

Research uses two fixed bounded public scholarly indexes; relevance filtering is lexical, not a systematic literature review or study-quality certification. Available abstracts and exact eligible open-access/pinned primary material are distinguished; a metadata-only source register is not passed off as a completed research paper. No full copyrighted texts are exported.

Ordinary and voice chat can propose reviewed work through an optional, versioned structured response on the same model turn. An explicit approval starts a bounded task; static generation uses the existing separate build inference and allowance. Existing provider provenance and session ownership checks remain. Image uploads require separate save confirmation, are normalized and guest-scoped, and are not forwarded to the text model. Guest SQLite is not an encrypted owner vault.

Run locally with no provider enabled using the README instructions. Passing local fixture tests does not certify a live model provider, deployed service, actual user voice recording, or physical iPhone.
