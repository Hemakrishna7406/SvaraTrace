# SvaraTrace engineering guide

SvaraTrace is an evidence-first speech regression workbench for Indian languages. The hackathon MVP should be small, reproducible, accessible, and useful to Sarvam model engineers.

## Design and experience

- Design for a precision audio instrument, not a generic AI landing page. Reference a clear hierarchy, purposeful spacing and typography, and a restrained color palette.
- No decorative gradients, glowing blobs, generic repeated cards, arbitrary filler, fake charts, placeholder metrics, or misleading animations.
- The workspace should make the main flow apparent: choose a test, run it, listen, compare the transcript, inspect exact failures, and reproduce an issue.
- Use semantic controls, clear focus states, keyboard navigation, responsive layouts, readable states for loading/error/empty, and purposeful subtle motion only.
- Review the actual rendered interface on desktop and mobile; capture screenshots for UI review when available. Do not claim review without evidence.

## Engineering and verification

- Keep the FastAPI API contract explicit and cohesive. Use typed validation, clear error states, bounded operations, small modules, descriptive names, and no speculative abstractions.
- Use independent, branch-scoped work where practical. Do not merge into `main` without appropriate review and explicit maintainer authorization.
- Implement a testable vertical slice before adding breadth. Run unit tests, mocked provider-contract tests, and end-to-end smoke checks after changes. Record exact commands and results; identify what could not be verified.
- WER/entity metrics are deterministic. Label synthetic fixture results and real provider results separately. Never fabricate audio, measured latency, cost, score, release decisions, or benchmark claims.
- The TTS→ASR loop measures round-trip lexical behavior, not pronunciation or naturalness in isolation. Verify genuine errors by listening and make evidence reproducible.
- Use official Sarvam docs for request schemas, speaker/model IDs, limits, and prices. Pro is explicitly opt-in and verified by run, not assumed available for every key. Never publish restricted preview outputs/docs without authorization. Use the same shared speaker for Flash/Pro comparisons; tagged cases require Pro and are not affect measurements.
- Never commit secrets, tokens, .env files, user audio, API responses with sensitive data, or hidden credentials. Keep requests server-side, sanitize errors, bound resource usage and cost, and do not make paid or live requests without configuration and authorization.
- Live mode requires workspace authentication (including local development); deploy authentication over HTTPS, with secure cookie mode enabled. Use fixture mode by default. This MVP has process-local sessions, throttling and audio cache: run a single worker and do not call it a scalable production identity system.

## Reference practices

Selected ideas from [Everything Claude Code](https://github.com/affaan-m/ECC): `api-design`, `python-patterns`, `tdd-workflow`, `python-testing`, `e2e-testing`, `eval-harness`, `cost-aware-llm-pipeline`, `security-review`, and `verification-loop`.

Design references: [Anthropic frontend-design skill](https://github.com/anthropics/skills/tree/main/skills/frontend-design) and [Sarvam official agent skills](https://docs.sarvam.ai/api/developer-tools/agent-skills).

These are referenced practices, not a claim that the external skills or hooks have been installed. Inspect third-party code/licenses and approve individual integrations before installation; do not bulk-install hooks or grant broad credentials.
