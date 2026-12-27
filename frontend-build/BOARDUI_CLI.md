CLI source provenance (BoardUI 0.5.13 registry)

Official registry installation completed against a separate React 19/Tailwind 4 staging project using the package integrity published by npm. All commands exited 0:

```sh
BOARDUI_TELEMETRY_DISABLED=1 npx boardui@0.5.13 init --yes
BOARDUI_TELEMETRY_DISABLED=1 npx boardui@0.5.13 add sidebar button breadcrumb --yes
BOARDUI_TELEMETRY_DISABLED=1 npx boardui@0.5.13 add divider --yes
BOARDUI_TELEMETRY_DISABLED=1 npx boardui@0.5.13 add stat-cards table tabs select status-dot --yes
BOARDUI_TELEMETRY_DISABLED=1 npx boardui@0.5.13 skill --path .agents/skills/boardui
```

The sidebar command resolved 41 registry items and wrote 89 source/asset files. We vendor only the used free components and their required source dependencies; the SvaraTrace dashboard does not need example accounts, settings screens, paid template assets, Pro components, Next.js routing, or unrelated chart dependencies. The existing React/Tailwind package contains the pinned official CLI, React Aria, RemixIcon and tailwind-merge dependencies. Existing Lucide icons remain for the product identity. Official theme/typography and the table style block are compiled; global reset rules are intentionally not imported over existing native controls. The official skill version 2026.12.24 lives at project-local .agents/skills/boardui.

This is not a purchase of BoardUI Pro and does not replace the Python FastAPI server.
