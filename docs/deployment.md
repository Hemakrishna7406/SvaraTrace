# Public demo deployment (fixture only)

This deployment is deliberately separate from the password-protected live workspace. It contains **no provider credentials, personal data, live audio, model judgments, or historical live evidence**. Reviewers can run curated synthetic fixtures and inspect deterministic lexical evaluation without Sarvam charges. Do not describe the fixture outputs as voice-model performance. Use independently captured, approved real evidence for the separate live demo.

## Deploy only after owner approval

1. Review the code and exact commit to deploy. Do not copy a local `.env`, SQLite database, audio cache, provider request IDs, or Voice Agents configuration.
2. In the repository owner's Render account, use **New > Blueprint**, select this repository and the intended branch, and review the proposed service. `render.yaml` defines one Python Free web service, no paid compute, no managed database, no persistent disk, and automatic deploys disabled. Verify plan and current usage/spend limits before approving. Do not provision any other service.
3. No credentials are required or requested. The start command explicitly unsets both Sarvam keys and workspace password/hash, forces all provider features off and live/optional spending caps to zero, sets the HTTPS origin from Render's own external URL, and uses a dedicated ephemeral fixture history database. Never change the start command to enable a live provider on this public service.
4. When Render reports a successful deployment, copy its actual HTTPS URL. Wait for a successful health check and perform the checks below before sharing a public link.

Official docs: [Blueprint specification](https://render.com/docs/blueprint-spec), [FastAPI deployment](https://render.com/docs/deploy-fastapi), [Render free plan limitations](https://render.com/docs/free), [default environment variables](https://render.com/docs/environment-variables).

## Verify before sharing

Replace DEMO_URL with the actual HTTPS URL, without a trailing slash.

```bash
curl -fsS "$DEMO_URL/api/health"
curl -fsS "$DEMO_URL/api/auth/session"
curl -fsS "$DEMO_URL/api/cases"
curl -fsS "$DEMO_URL/api/suites"
curl -fsS "$DEMO_URL/api/history"
```

- Every provider availability flag in health must be `false`. Auth session must be `{"authenticated":true,"required":false}`. Both additional suites must be unavailable, and history may contain only fixtures.
- Open the Overview and Workspace on desktop and mobile. Run one fixture; its label must say synthetic fixture/no API, audio and provider latency must be unavailable, and live Flash/Pro controls must remain disabled. Verify the workspace product suite controls cannot submit or import.
- Confirm direct POST requests to `/api/runs` with a valid curated case and `"mode":"live"`, `/api/suites/document/submit`, and `/api/suites/voice-agents/import` are denied (503) rather than run. Never add an API key to test these denials. Do not submit real data.
- Inspect the public repository and resulting page for credentials or private artifacts; if found, remove the public deployment and rotate the exposed credential.

Free services may sleep after 15 minutes of inactivity and take roughly a minute to wake; their filesystem (including fixture history) is ephemeral. This is a hackathon demo, not production hosting. Monitor the account's free usage and keep any paid options disabled.

## Separate live testing

Run the local password-protected workspace with your own private configuration according to the main README. Do not repurpose the public fixture service for live testing.
