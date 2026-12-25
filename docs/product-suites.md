# Optional additional product suites

All actions default to disabled, require configured workspace authentication, and execute only on an explicit operator click. Keep keys/configuration local in ignored `.env`. Restart the single-worker server after changing configuration. No real provider calls are made by the automated suite.

## Dictate

```dotenv
SVARATRACE_DICTATE_ENABLED=true
SVARATRACE_MAX_DICTATE_RUNS=10
```

Also configure the existing `SARVAM_API_KEY` and workspace password/hash. A saved **live** run with actual audio still in the bounded current server cache is required. Select that run and click **Compare Dictate raw & finished**. Exactly one Dictate REST request is attempted, using the same WAV audio as the speech run and only language/mode metadata (no reference text or critical entities). The raw and finished transcripts receive separate deterministic WER and exact-entity checks against the stored curated reference. Finishing failure is labeled degraded/raw fallback, never successful cleanup. Lexical scores are not naturalness or pronunciation scores. History does not retain audio; if expired, the action is unavailable and does not reserve a provider attempt.

## Document AI synthetic invoice

```dotenv
SVARATRACE_DOCUMENT_ENABLED=true
SVARATRACE_MAX_DOCUMENT_RUNS=3
SVARATRACE_MAX_DOCUMENT_POLLS=20
```

Use the regular server-side Sarvam key. Under **Additional product suites**, explicitly submit the fixed synthetic invoice, then press **Check job status** to poll the known local handle. Submission may spend credits; status is manual and bounded. The server does not accept arbitrary files or external provider job IDs. It compares extracted fields to the expected synthetic reference. No live document results are fabricated. Local handles are process-local and disappear on restart.

## Voice Agents synthetic test import

Configure a separate Voice Agents API key plus the exact identifiers of an already completed **synthetic** test run you own. Do not configure actual caller/customer data. Example settings (values deliberately empty):

```dotenv
SVARATRACE_VOICE_AGENT_IMPORT_ENABLED=false
SVARATRACE_VOICE_AGENT_SYNTHETIC_ONLY=false
SARVAM_VOICE_AGENTS_API_KEY=
SVARATRACE_VOICE_AGENT_ORG_ID=
SVARATRACE_VOICE_AGENT_WORKSPACE_ID=
SVARATRACE_VOICE_AGENT_SUITE_ID=
SVARATRACE_VOICE_AGENT_RUN_ID=
SVARATRACE_VOICE_AGENT_CASE_ID=
SVARATRACE_VOICE_AGENT_APP_ID=
SVARATRACE_VOICE_AGENT_APP_VERSION=
SVARATRACE_MAX_VOICE_AGENT_IMPORTS=10
```

After verifying the run is synthetic, set the two flags to true and fill the IDs locally. Click **Import test evidence** in the workspace. The adapter performs read-only requests for that exact configured test; browser-provided IDs are ignored. It does not create agents/suites, start simulations, place calls or execute external actions. Imported provider verdicts are simulation evidence, not proof of real-world call performance. Never share the API key, private test contents or provider identifiers.

## Local test commands

```sh
python -m unittest discover -s tests -v
```

The tests exercise provider request contracts using mocked transport, route-level authentication and per-action budgets, synthetic fixture comparison and evidence isolation. Actual provider access and results remain unverified until a deliberate local live action succeeds. No automatic paid requests or fabricated results are produced.
