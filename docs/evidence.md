# Local evidence and regression checks

Run these commands from the repository root after installing requirements. On Windows use `py` (replace it with `python` on macOS/Linux).

```powershell
py -m unittest discover -s tests -v
py -m backend.benchmark
```

The default benchmark sweeps all 36 curated cases using handcrafted transcripts — synthetic evidence only. It makes **zero provider requests**, measures no audio or latency, and cannot pass a model-release gate.

Any successful run in the web workspace saves curated evidence locally by default at `runs/history.sqlite3` (ignored by Git). Evidence includes model, case, timestamp, transcript and score, not audio, request IDs or provider warnings. History retains up to 200 runs and the API returns the newest 100. When authentication is disabled the API only returns fixture rows. Audio in a current live response is transient. If storage fails the evaluation still returns its result and a warning instead of losing successful provider evidence.

Review previously saved real live runs with the lexical comparison command:

```powershell
py -m backend.benchmark --compare-live
py -m backend.benchmark --compare-live --min-pairs 15 --min-coverage 0.5 --max-wer-delta 0.02 --max-case-delta 0.15 --max-entity-regressions 0
```

It reads local SQLite only, with no provider calls or new spending. If you configured a custom evidence path, pass `--history-path PATH` (or set `SVARATRACE_HISTORY_PATH`). The CLI is intended for a trusted local operator; protect the history file and never publish restricted live transcripts or audio without authorization.

The default gate requires at least 12 matched lexical cases, 50% of the eligible lexical dataset, and coverage across all language buckets. It pairs the most recent Flash and Pro runs for each eligible case with the shared speaker and same curated reference. It recomputes WER and critical entity matches from stored transcripts. It fails if mean WER regresses by over 2 percentage points, any case by over 15 points, or any baseline-correct critical entity becomes incorrect. Thresholds are configurable.

Exit status: 0 passes sampled lexical thresholds, 1 fails, 2 is insufficient evidence. Fixture rows and Pro-only marked-up expression cases cannot contribute to the gate. A lexical pass is **not** a general release certification, performance guarantee, naturalness score, or proof of emotion quality. Listen to actual permitted outputs before attributing a regression to TTS rather than ASR or transcript formatting. 
