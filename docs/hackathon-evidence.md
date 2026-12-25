# SvaraTrace — verified evidence and hackathon handoff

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

## Short demo video shot list (suggested 65–85 seconds)

Record the working local interface; use your own speaking voice and an on-screen caption or silent screen recording. Do not include restricted beta audio or private beta documentation in a public demo. Close other tabs and hide secrets, configuration, account identifiers, request IDs and private exports.

| Time | Screen / action | Suggested narration or caption |
| --- | --- | --- |
| 00–10 s | Overview and project name | “SvaraTrace helps developers test Indian-language speech models and see reproducible failures rather than an opaque score.” |
| 10–20 s | Workspace language filter and curated case list | “84 synthetic cases across 11 shared language codes, including native-script and English code-mixes. Fixture mode is clearly labeled.” |
| 20–35 s | Select safe public synthetic fixture, run and inspect reference, transcript, critical entities | “Fixture mode exercises the scorer without provider calls. Live mode is explicit and authenticated.” |
| 35–50 s | Safe aggregate table from this README, or redacted saved comparison with both models | “22 live completions: 11 paired native-language cases. Mean case WER matched at 7.49%; each preserved 25 of 28 exact entities. We report a small sample, not a general performance ranking.” |
| 50–62 s | Show English and Malayalam formatting examples as plain text; no audio | “A numeric word or abbreviation may preserve meaning yet fail an exact lexical check. That's actionable feedback, not proof of a TTS error.” |
| 62–75 s | Redacted Voice Agents import summary, version 2 and 1/1 provider verdict | “One synthetic simulation result imported read-only. Additional adapters are implemented but live validation is still pending.” |
| 75–85 s | GitHub README and repository URL | “Use the setup instructions to reproduce the workbench. We are entering the Beta Testers track.” |

If the saved comparison or Voice Agents page has any restricted or identifying fields, use a neutral title card with the verified aggregate text instead of filming it. Keep the demo video link accessible to reviewers and check it from a signed-out browser before submission.

## Product feedback draft (review before sending)

**Suggested title:** Numeric and abbreviation normalization can appear as lexical failures in round-trip speech regression tests.

**Project:** SvaraTrace, Beta Testers track; public code: https://github.com/Hemakrishna7406/SvaraTrace

While testing Bulbul v4 Flash and v4 Pro against the same curated references with Saaras v4, we completed 11 matched language samples. All 22 round trips returned; the paired transcripts were identical. The unweighted mean WER was 7.49% and exact entity fidelity 25/28 for each model.

In `en-01`, the reference was “The appointment is with Dr Rao at 4 PM.” and both observed transcripts were “The appointment is with Doctor Rao at four p.m.” Our literal scorer reported 44.44% WER and 0/2 exact entity matches. In `ml-01`, the numeral `8` appeared as `എട്ട്` in both transcripts, producing a 12.5% case WER and 2/3 entity matches.

This is a **formatting and evaluation rough edge**, not confirmed speech mispronunciation. Number words, abbreviation expansion, punctuation and native-script choices may preserve meaning even when literal matching reports an error.

**Suggested improvement:** document expected normalization in each relevant transcription mode, including digits vs words, title abbreviations and language-specific numeral rendering. An optional canonicalized transcript or structured value representation alongside the original text would let testers preserve raw evidence while comparing numeric/identifier values consistently. Add regression examples where a superficially similar number really is different, so normalization cannot hide changed amounts, times and IDs. We would like guidance on the preferred mode/settings for strict lexical comparison versus meaning-preserving checks.

**Scope:** one case per language and model; no claim about general accuracy, naturalness, or which component caused the discrepancy. Native-speaker review and repeated cases are planned. We can provide more private, redacted details if the organizers request them through an authorized channel.

## Five distinct social post drafts — review and publish individually

Use only the updates you actually want to share; each is a different verified project milestone. No post or link has been submitted. Adjust to your own voice, retain the event tags, and add the actual published link on the hackathon wall. Keep any optional screenshots redacted and do not upload restricted preview audio.

**1. 11-language benchmark**

```text
Day 1: SvaraTrace completed 22 live round trips across 11 native-language cases and Flash/Pro. Both averaged 7.49% case WER and 25/28 exact entities. Smoke test, not a ranking.
https://github.com/Hemakrishna7406/SvaraTrace
@SarvamAI @SarvamForDevs #SarvamYearEndHackathon
```

**2. Matched models and limits**

```text
Flash vs Pro: Saaras transcripts were identical across 11 paired cases. Mean round-trip latency: 981 ms vs 1,246 ms. One run/language cannot rank synthesis speed or naturalness.
https://github.com/Hemakrishna7406/SvaraTrace
@SarvamAI @SarvamForDevs #SarvamYearEndHackathon
```

**3. Formatting observation**

```text
Exact-match edge case: Dr Rao → Doctor Rao, 4 PM → four p.m., Malayalam 8 → എട്ട്. Both models returned the same transcripts. Normalize formatting separately from pronunciation.
https://github.com/Hemakrishna7406/SvaraTrace
@SarvamAI @SarvamForDevs #SarvamYearEndHackathon
```

**4. Synthetic Voice Agents evidence**

```text
SvaraTrace imported an existing synthetic Voice Agents test at version 2: provider judge 1/1 complete, 1/1 passed. Read-only, no new simulation or phone call. Not an independent score.
https://github.com/Hemakrishna7406/SvaraTrace
@SarvamAI @SarvamForDevs #SarvamYearEndHackathon
```

**5. Open-source reproducibility**

```text
Open-source SvaraTrace has 84 synthetic cases across 11 language codes, including code-mixes. Fixture mode makes no API calls. README: local setup, scorer tests and opt-in live use.
https://github.com/Hemakrishna7406/SvaraTrace
@SarvamAI @SarvamForDevs #SarvamYearEndHackathon
```

## Leaderboard and final submission checklist

Rules checked on the current [official event page](https://www.sarvam.ai/year-end-hackathon), [FAQ](https://www.sarvam.ai/year-end-hackathon/faq) and [hackathon wall](https://www.sarvam.ai/year-end-hackathon/wall), 25 Dec 2026. The active site supersedes earlier cached point descriptions. The leaderboard is only 10% of the final score; judging accounts for the other 90%.

### Current points (verified in the rendered event page)

| Category | Published rule |
| --- | --- |
| Progress | 10 Started, 30 Building, or 50 Shipped; latest stage only |
| Genuine Sarvam product use | 10 each for the first three products, 5 per additional product |
| Build streak | 5 per day with a commit; all five days earn an additional 15 |
| Indian languages | 2 per working language, up to ten (English does not count here) |
| Working public live link | 10 once |
| Working demo video | 10 once |
| README with setup steps | 5 |
| Project review | Up to 50 (five 0–10 criteria: completeness, depth of Sarvam use, usefulness, originality and polish) |
| Approved social posts | 4 per post, up to five per day; resets midnight IST |
| Product feedback | 10 once |

There is no overall point maximum. The present evidence covers all ten Indic languages in the native-language smoke sample and three products with verified live evidence (Bulbul, Saaras, Voice Agents). The published code also includes further genuine adapters, but do not claim all have been live tested. These are reviewable milestones, not an awarded leaderboard balance; approval and the project-review score belong to the organizers.

- [x] Public repository exists; README includes working local setup and evidence distinctions.
- [x] Live speech smoke sample includes all 11 shared native-language codes; record actual evidence, not just planned language coverage.
- [x] Read-only synthetic Voice Agents test imported successfully; disclosure of provider-judge semantics included.
- [ ] Finish a short working demo and verify public/reviewer access to the link. A local-only workbench is not a public live link; check the organizer's final requirements for a demo video and/or working live link.
- [ ] Recheck the active point breakdown above before each update. Only claim products and languages supported by the actual code/evidence; distinguish mock-tested adapters from verified live results. Organizer review determines points.
- [ ] Send an honest progress update using **the Luma registered email**, public repo and actual product usage, with demo link once available. The update form on the [event page](https://www.sarvam.ai/year-end-hackathon) tracks leaderboard progress only; it is not the final submission.
- [ ] Make meaningful commits on each remaining build day; do not manufacture a commit history or backdate activity.
- [ ] Publish authentic progress posts if desired, tag `@SarvamAI` and `@SarvamForDevs`, include `#SarvamYearEndHackathon`, and add each actual post link using the wall form. The current FAQ says up to five posts/day at four points each, resetting at midnight IST; avoid repetitive or misleading posts merely for points.
- [ ] Submit one useful, reviewed [product feedback form](https://tally.so/r/EqK2bo) with registered email and the draft above. The active event page lists +10 once, subject to review.
- [ ] Check approved leaderboard entries and wall posts. The FAQ estimates roughly three hours for review, with reviews paused midnight–8 AM IST; do not assume approval before it appears.
- [ ] Watch official Discord for the **separate final submission form**. Choose Beta Testers, enter correct team members (up to four including yourself, each registered individually before registration closed), problem statement, public repository, reproducible README, and working demo. Submit before **00:00 IST on December 30** (midnight after December 29); aim for early evening Dec 29.

Nothing in this checklist submits forms, publishes social posts, uploads a demo, or claims that any points have been granted. Review the latest organizer instructions before sending each item.
