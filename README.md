# SvaraTrace

**A multilingual evidence workbench for Indian voice-model regression testing.**

SvaraTrace turns curated text-to-speech cases into inspectable, reproducible evidence for model developers. It was built for the Sarvam Year-End Hackathon and provides a local web workspace, model adapters, deterministic lexical scoring, authenticated live testing, and private evidence history.

## What is implemented

- **84 curated synthetic test cases:** 78 lexical cases and six Pro-only expression cases.
- **11 public shared Flash/Saaras language codes:** English, Hindi, Tamil, Bengali, Marathi, Odia, Gujarati, Telugu, Kannada, Malayalam and Punjabi. The lexical corpus covers 21 categories: English and both monolingual/native-script and native-script + English code-mixed cases for all ten Indic languages.
- Explicit **fixture mode** for safe, offline exercises with handcrafted transcripts. It makes no provider requests and does not generate audio, measured latency or real model evidence.
- Opt-in live **Bulbul v4 Flash or Bulbul v4 Pro → Saaras v4** round-trip testing, with a common speaker and 16 kHz WAV request settings for comparable lexical cases.
- Word error rate (WER), deterministic critical-entity checks, transcript differences, playable transient live audio, and case-level evidence/report export.
- Side-by-side inspection of completed Flash/Pro runs and a local, bounded SQLite evidence history. History stores curated text, transcripts, timestamps and evaluation metadata — not raw audio, provider request IDs or warning bodies.
- An offline fixture benchmark and configurable live-history lexical comparison gate.
- Optional saved-live-evidence advisory actions: Sarvam 105B lexical triage, Sarvam Translate native and supported code-mixed English review, Sarvam Prism typed semantic review, and Dictate same-audio raw/finished lexical review. All are explicit opt-in, separate provider calls and never change original deterministic metrics.
- Optional synthetic Document AI field extraction and read-only import of an existing configured synthetic Voice Agents test run. These are separate product suites, not fabricated speech results.

## Verified live evidence — 25 December 2026

A local, opt-in smoke exercise completed **22 of 22 live round-trip evaluations**: one curated native-language case per model across all 11 shared languages (11 matched lexical pairs). Both models used the same case reference and controlled speech settings; Saaras v4 performed the transcription.

| Measured on this sample | Bulbul v4 Flash → Saaras v4 | Bulbul v4 Pro → Saaras v4 |
| --- | ---: | ---: |
| Completed live cases | 11/11 | 11/11 |
| Mean per-case WER (unweighted) | 7.49% | 7.49% |
| Exact critical entities matched | 25/28 | 25/28 |
| Mean observed round-trip latency | 981 ms | 1,246 ms |

The paired transcripts were identical for these 11 cases. English number-word and abbreviation formatting and a Malayalam numeric lexical mismatch contributed to exact-match errors; these are **round-trip lexical observations**, not established TTS pronunciation failures. An earlier separate Tanglish live case also completed with Pro (0.0% WER, 2/2 entities, about 1.14 s). It is excluded from the table.

**Voice Agents:** a separate real read-only import completed for one pre-existing synthetic simulated test at committed app version 2; the provider judge reported 1/1 completed and 1/1 passed. SvaraTrace did not launch a simulation, real telephone call or external tool action during import; the imported test contained synthetic data only. This is a provider AI judge verdict, not an independent SvaraTrace accuracy score.

The remaining optional product adapters are implemented and mock-tested, **not yet live-verified**. See [verified benchmark evidence and limitations](docs/hackathon-evidence.md).

**Evidence limits:** Cases use synthetic prompts; native-speaker and expression listening review remain pending. The 11-language sample is evidence that these particular requests completed, not proof of all 84 cases, all speakers, code-mixes or general Pro eligibility. One observation per language and model is too small for general accuracy or speed claims, and does not satisfy the broader live regression gate. Emotion/naturalness is not measured by WER. TTS→ASR discrepancies can originate in either model or script/number formatting; listen before attributing a failure to TTS. No production-release claim is made.

## Quickstart

Requirements: Python 3.11+ and a browser. No Sarvam key is needed for fixture mode.

Clone the repository:

```sh
git clone https://github.com/Hemakrishna7406/SvaraTrace.git
cd SvaraTrace
```

### Windows (PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

### macOS / Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Use the fixture workspace to select a case, run scoring and review evidence. Fixture results are clearly labeled as synthetic; use live mode only when ready to spend API credits.

## Optional live testing (local setup)

Copy `.env.example` to a private local `.env` file, which is ignored by Git.

```powershell
Copy-Item .env.example .env
```

On macOS/Linux:

```sh
cp .env.example .env
```

Set the following values locally in `.env` (placeholders are not usable credentials):

```dotenv
SARVAM_API_KEY=
SVARATRACE_PASSWORD=
SVARATRACE_PASSWORD_HASH=
SVARATRACE_LIVE_ENABLED=false
SVARATRACE_PRO_ENABLED=false
SVARATRACE_COOKIE_SECURE=false
SVARATRACE_MAX_LIVE_RUNS=20
```

1. Enter your own Sarvam key locally; set a strong workspace password of 12–256 characters, or use a PBKDF2 password hash generated with `python -m backend.auth` (on Windows use `.\.venv\Scripts\python.exe -m backend.auth`). If both are supplied, the hash takes precedence.
2. Set `SVARATRACE_LIVE_ENABLED=true` to permit live requests. Authentication is required for live mode, even on localhost.
3. Set `SVARATRACE_PRO_ENABLED=true` **only if Sarvam grants your key/organization preview access**. This setting opts in to Pro requests but does not grant or verify provider-side language/model permissions. No automatic model fallback occurs.
4. Reload with your local configuration:

   Windows:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.main:app --env-file .env --host 127.0.0.1 --port 8000
   ```

   macOS/Linux:

   ```sh
   python -m uvicorn backend.main:app --env-file .env --host 127.0.0.1 --port 8000
   ```

The default process-local limit is 20 live run attempts (maximum 100 when explicitly configured). Each run attempts up to two paid provider requests, including possible charges on failed attempts; there are no automatic retries. Review your provider dashboard for actual credit usage. Run a single worker; session, throttle and live budget state are process-local and reset on restart.

For any hosted live use, configure a strong password or password hash, HTTPS, `SVARATRACE_COOKIE_SECURE=true` and the exact `SVARATRACE_PUBLIC_ORIGIN` when behind a reverse proxy. The included auth is a limited single-workspace access gate, not a multi-tenant identity system.

## Optional transcript advisories

Once you have a **saved live run** and configured workspace authentication, you can opt into additional Sarvam products in your local `.env`:

```dotenv
SVARATRACE_ANALYSIS_ENABLED=false
SVARATRACE_MAX_ANALYSIS_RUNS=10
SVARATRACE_TRANSLATION_ENABLED=false
SVARATRACE_MAX_TRANSLATION_RUNS=10
SVARATRACE_PRISM_ENABLED=false
SVARATRACE_MAX_PRISM_RUNS=10
```

Enable only the desired flags, restart the server, sign in, select/inspect a saved live run and click the desired action in **Transcript, audio & checks**. Each 105B or Prism click attempts one provider request; translation attempts up to two. The separate per-process budgets count attempts, including failed provider calls; there are no retries or automatic requests. English translation is not needed. Supported code-mixed input uses Mayura (`mayura:v1`) for formal English, up to 1,000 characters per text; native input uses `sarvam-translate:v1`. Code-mixed result quality remains live-unverified. Unsupported/unclassified input is skipped without a provider request. Each action has its own selected, running and result states. Advisory results remain in the current browser workspace session, not saved history.

These models work from the stored reference/transcript and deterministic lexical evidence only, not audio. Their suggestions, translations and typed decisions are advisory, not accuracy measurements, emotion scores or release judgments. See [Transcript advisories](docs/advisories.md) for the provider contract and validation steps.

## Optional product suites

Dictate requires actual current-run audio still in the transient server cache and a saved live transcript; history-only evidence cannot be used. Enable `SVARATRACE_DICTATE_ENABLED=true` and use its explicit button in the inspected live run. Raw and finished text are scored separately against the same reference, without leaking the reference to Dictate. Missing usage counts are explicitly unavailable, never inferred as zero; structurally invalid responses still fail.

For the synthetic invoice Document AI suite, enable `SVARATRACE_DOCUMENT_ENABLED=true`; submit the curated synthetic PDF from **Additional product suites** and check its job status manually. No arbitrary uploads or external job IDs are accepted. For Voice Agents, configure a separate server-side key and exact IDs of an existing **synthetic** test run with `SVARATRACE_VOICE_AGENT_IMPORT_ENABLED=true` and `SVARATRACE_VOICE_AGENT_SYNTHETIC_ONLY=true`. The workspace imports that run read-only, never creates an agent or starts a call. See [Product suite configuration](docs/product-suites.md) for the precise local settings, limits and safeguards.

## Validate and reproduce

From the repository root, with the virtual environment active:

```sh
python -m unittest discover -s tests -v
python -m backend.benchmark
python -m backend.benchmark --compare-live
```

Windows, without activating the environment:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m backend.benchmark
.\.venv\Scripts\python.exe -m backend.benchmark --compare-live
```

The default benchmark runs all **84 synthetic fixtures** without contacting Sarvam. It is a scorer smoke test, not model validation. `--compare-live` reads only saved local live evidence without making API calls. It compares latest compatible Flash and Pro lexical pairs; its conservative default gate needs at least 50% of the 78 eligible lexical cases and all 21 categories. With insufficient live evidence it returns insufficient evidence, never a synthetic pass.

Read [Evidence and lexical gate documentation](docs/evidence.md) for thresholds, storage behavior and command options. The automated tests use fixtures, mocks and isolated temporary databases; actual provider results require intentional authorized live requests. For bounded operator-run validation of the optional live products, start the local authenticated server and use `python scripts/verify_local_products.py --help` (Windows: `py scripts/verify_local_products.py --help`). The script checks configuration, prompts before spending credits, avoids automatic retries, and writes redacted reports locally.

For a separate public demo with no Sarvam keys or paid calls, see [fixture-only deployment](docs/deployment.md).

## Privacy and credentials

- Never commit or share your `.env`, API key, session secrets or private exports. Do not place keys in the frontend, issues, screenshots or chat.
- The default local history path is `runs/history.sqlite3`; it is ignored by Git and bounded to 200 records. Without authentication, only synthetic fixture history is visible. Live audio is held transiently, not in the history.
- Do not publish restricted preview audio, private evidence or preview documentation without permission from Sarvam and the relevant data owner.

## References

- [Sarvam text-to-speech languages](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/how-to/set-the-language)
- [Saaras REST speech-to-text](https://docs.sarvam.ai/api-reference/speech-to-text/transcribe)
- [Sarvam API documentation](https://docs.sarvam.ai/)
- [Sarvam Year-End Hackathon](https://www.sarvam.ai/year-end-hackathon)
