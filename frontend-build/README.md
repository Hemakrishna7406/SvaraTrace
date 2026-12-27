# SvaraTrace frontend build

This is an incremental React rendering layer, not a rewrite of the app's evaluation controller. The generated HTML uses actual [BoardUI](https://github.com/BoardUI/boardui) Button, ButtonLink, Counter and Divider components, its theme and type scale, and [Lucide](https://lucide.dev/) icons (listed in the [Designeer design asset directory](https://designeer.org/)). All are local and no third-party hosted scripts, paid assets, fonts, or secrets are needed.

Vendor source pinned to BoardUI commit 8190cb4318307e7c3ed193e2a6bc6c18fcc73517, MIT; source and license included. The directional-icon helper is adapted to Lucide rather than requiring a second icon library. Lucide 0.468.0 ISC/MIT notice included. React 19 renders actual vendor components into static markup at build time, preserving the original element IDs, native interactions, auth flow, API contract and fixture/live distinction. Tailwind 4 compiles the vendor utility classes without global preflight. SvaraTrace's semantic CSS maps the theme to existing light/dark preference. No BoardUI Pro assets are used.

## Build and test

From this directory, Node.js 20+:

```sh
npm ci
npm run build
npm test
```

The deterministic generated files `../frontend/index.html` and `../frontend/boardui.css` are committed so FastAPI can serve them with its normal Python-only startup. Never edit generated index.html directly; edit index.template.html then rebuild. Product-specific design overrides are in ../frontend/product-design.css. No npm server runs in production.
