# SvaraTrace — verified benchmark evidence

**Track:** Beta Testers, Sarvam Year-End Hackathon.  
**Project:** a local multilingual AI quality-evaluation workbench with reproducible voice evaluation and optional product suites.  
**Evidence date:** 25 December 2026.

This file records verified, aggregate results from intentionally triggered local tests. Synthetic fixture outputs and mocked API tests are separate from live request results. Raw preview audio, private exports, account identifiers and provider request IDs are not included.

## Evidence at a glance

| Capability | Evidence status |
| --- | --- |
| Bulbul v4 Flash + Saaras v4 | 11 of 11 live curated native-language round trips completed |
| Bulbul v4 Pro beta + Saaras v4 | 11 of 11 live curated native-language round trips completed |
| Voice Agents | One existing synthetic simulated test imported read-only, committed app version 2; provider judge 1/1 completed and 1/1 passed |
| Sarvam 105B, Sarvam Translate, Prism, Dictate, Document AI | Adapters implemented and mock-tested; live validation pending |
| Full 84-case fixture corpus | A synthetic evaluator smoke-test corpus, not evidence of live model quality |

### Matched native-language round-trip sample

Languages: English, Hindi, Tamil, Bengali, Marathi, Odia, Gujarati, Telugu, Kannada, Malayalam and Punjabi. There is one native-language curated case per model and language, not 11 languages' worth of repeated benchmarks. Flash and Pro pairs use the same prompt/reference and controlled speaker and sample-rate settings (16 kHz WAV); the observed transcripts come from Saaras v4.

| Measured on the 11 matched cases per model | Flash | Pro beta |
| --- | ---: | ---: |
| Live completions | 11/11 | 11/11 |
| Mean per-case word error rate (unweighted) | 7.49% | 7.49% |
| Exact critical entities matched | 25/28 | 25/28 |
| Mean observed round-trip latency | 981 ms | 1,246 ms |

**Interpretation:** All 22 round trips completed; not all lexical checks passed. The observed transcripts were identical between each Flash/Pro pair in this sample. The WER shown is the arithmetic mean of case-level rates, **not** a pooled word-level error rate. Entity checks are exact lexical matching against the curated reference. Observed latency includes the round-trip pipeline, not isolated synthesis speed. These measurements are not statistically sufficient to compare model quality or latency distributions.

Two examples that illustrate why exact matching needs context:

- `en-01` (English): reference “The appointment is with Dr Rao at 4 PM.”; observed “The appointment is with Doctor Rao at four p.m.” for both models. Case WER 44.44%, 0/2 exact entities matched. Expanded title, spelled-out number and punctuation changed the surface form; this need not mean the spoken meaning was lost.
- `ml-01` (Malayalam): the reference numeral `8` appeared as `എട്ട്` (eight) in the observed transcript for both models. Case WER 12.5%, 2/3 exact entities matched. A spoken value may be correct despite a lexical mismatch; native review is needed for other orthographic variations.

These are reproducible round-trip lexical observations, not claims of a pronunciation, synthesis or recognition defect by itself. The observed transcripts match between the Flash and Pro cases; independently listen and assess the source audio before attributing a cause.

A separate earlier Tanglish Pro live example recorded 0.0% WER, 2/2 exact entities and approximately 1.14 seconds of round-trip latency. It is not included in the native-language table.

### Voice Agents

One existing operator-identified synthetic simulated test run at committed app version **2** was retrieved from the Voice Agents Tests API. The provider reported **1/1 execution completed, 1/1 passed**. The verdict belongs to the provider's AI judge; it is not a deterministic SvaraTrace score or evidence of general agent performance. This import did not create an agent, launch a simulation, make a real telephone call or invoke external tools, and the test contained synthetic data only. No private transcript or provider identifiers are published here.

### Reproduce without silently consuming credits

Follow the [README](../README.md) to run the local workbench. For a scorer-only check, use fixture mode and:

```sh
python -m unittest discover -s tests -v
python -m backend.benchmark
```

To reproduce the live workflow, configure your own authorized key and workspace password privately, explicitly enable live and Pro preview only if granted access, select one curated native-language case and run Flash and Pro separately, then review the matched evidence. Keep the live request cap appropriate to your own budget. The command below reads saved history and does not contact the provider:

```sh
python -m backend.benchmark --compare-live
```

The current smoke sample does not satisfy the full gate: that gate requires coverage of at least half the 78 eligible lexical cases (39 pairs by default) and all 21 lexical language categories. Do not represent this smoke exercise as a production or generalized model pass. Repeat live cases, expand code-mixed coverage, check audio with qualified native speakers, and review expression separately if time and credits allow. Never infer emotion or naturalness from WER.
