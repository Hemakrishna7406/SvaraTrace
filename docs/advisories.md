# Optional transcript advisories

The original Bulbul/Saaras score is deterministic. Additional models only help a human inspect a completed **saved live** run. Neither fixtures nor arbitrary client prompts can invoke these actions; the server loads a curated reference/transcript from private SQLite history, recomputes WER/entity checks and minimizes the provider payload. The original score, saved history and release gate are not changed by an advisory.

## Local setup

Use the private ignored `.env` copied from `.env.example`, set your own Sarvam API key and strong workspace password/hash, enable only the desired product flags, and restart the server:

- `SVARATRACE_ANALYSIS_ENABLED=true`: Sarvam 105B lexical triage.
- `SVARATRACE_TRANSLATION_ENABLED=true`: Sarvam Translate reference/transcript into formal English (native or supported code-mixed cases).
- `SVARATRACE_PRISM_ENABLED=true`: Sarvam Prism typed semantic review.

Each defaults to disabled. All require configured authentication and the server-side key. They can inspect existing authorized history even if new Bulbul/Saaras runs are disabled. Sign in and select a completed live run via History → Inspect or run a live case. Scroll to **Transcript, audio & checks → Model-assisted transcript triage** and explicitly click an enabled action. No request is automatic.

| Action | Provider | Maximum per click | Result |
|---|---|---:|---|
| Analyze | `sarvam-105b`, V2 chat completions | 1 call, 600 output tokens, reasoning disabled | Lexical differences with exact source excerpts, tentative causes and manual follow-up |
| Translate | `sarvam-translate:v1` (native), `mayura:v1` (supported mixed), translation REST | 2 calls | Independent reference/transcript translations into formal English |
| Review meaning | `sarvam-prism`, Decisions API | 1 call, two typed choice questions | Meaning agreement and critical meaning, with provider confidence |

The default independent limits are 10 attempts each: `SVARATRACE_MAX_ANALYSIS_RUNS`, `SVARATRACE_MAX_TRANSLATION_RUNS` and `SVARATRACE_MAX_PRISM_RUNS` (0–50). Failed attempts can still consume credits. Translation of English is unnecessary. Supported code-mixed cases explicitly use Mayura with formal English output and a 1,000-character input limit per text; translation quality on these cases is not yet live-validated. Unsupported or unclassified evidence remains a no-call skip. No retries, fallback providers or background calls. Limits are process-local and reset on restart; run one worker.

The server validates provider responses and strips raw errors/provider identifiers. 105B output is constrained to a small structured JSON schema, then locally checked including exact excerpts. Translations and Prism responses are separately validated. Each action has separate selected, running, completed, skipped or failure states, with separate labeled results scoped to the inspected run. The visible result is current-session only; never represent suggestions or provider confidence as measured accuracy. A text model cannot hear the synthesized audio or establish emotion, naturalness, or whether TTS vs ASR caused a mismatch.

## API and offline tests

The UI posts `/api/runs/{run_id}/advisory/{action}`, where action is `analysis`, `translation`, or `prism`. No prompt is accepted. The endpoint requires the same authenticated session and a valid persisted live run identifier. Health advertises separate availability flags as configuration, not proof of provider access.

```sh
python -m unittest discover -s tests -v
```

Tests use MockTransport and temporary local databases; no real credits are spent. To validate actual provider access, deliberately click one enabled action on a saved live run and review its output against the original text. Do not publish restricted preview audio/transcripts or private evidence without authorization.

Provider references: [Sarvam V2 chat completions](https://docs.sarvam.ai/api/token-factory/chat-completions), [Sarvam API documentation](https://docs.sarvam.ai/) (translation and Decisions API).
