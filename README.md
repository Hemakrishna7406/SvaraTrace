# SvaraTrace

**Regression testing for Indian voice models.**

SvaraTrace is being built for the Sarvam Year-End Hackathon. It is designed to turn difficult speech cases into reproducible, actionable evidence for model developers, instead of simply displaying generated audio.

## Project scope

- Evaluate Tamil, Tanglish, Hindi, Hinglish and English text-to-speech cases.
- Compare source text with speech recognition output; flag critical entities, pronunciation candidates and transcription discrepancies.
- Distinguish controlled fixtures from measured live results. Speech recognition is an imperfect proxy for intelligibility; inspect the audio before treating a discrepancy as a TTS defect.
- Capture latency and model identity, and provide reproducible case-level evidence.
- Start with the documented public Bulbul model and Saaras. Add unreleased models only when access and the exact integration contract are confirmed.

## Development status

The first working vertical slice is in development. No benchmark results are claimed yet.

## Secrets

Keep your Sarvam API key in a local `.env` file. Never commit or paste it in an issue, pull request, README, frontend bundle or chat. The repository excludes `.env`, generated audio, local data and caches.

## References

- [Sarvam API documentation](https://docs.sarvam.ai/)
- [Hackathon](https://www.sarvam.ai/year-end-hackathon)
