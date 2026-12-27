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


Preview redesign: the free BoardUI Starter dashboard AppShell and DashboardSidebar/NavItem are adapted directly into the application's static React build (`vendor/boardui/components/application/dashboard/workbench-shell.tsx`); the BoardUI Breadcrumb source is also vendored and adapted to native hash navigation and local Lucide icons. The floating navigation rail, selected row, compact dashboard heading and separate runner/evidence/comparison/history/suites pages preserve the controller and server contract, and do not include unrelated example data, account menus or Pro features. The selected workspace page is an accessible presentation state, not a backend state.

Run optional browser regression from repository root with Playwright installed:

```sh
python frontend-build/browser_smoke.py
```

Set `SVARATRACE_TEST_CHROMIUM` to an existing Chromium executable and `SVARATRACE_SCREENSHOTS` to a writable output folder to capture real fixture screenshots and one explicitly mocked advisory-state screenshot. All provider flags remain disabled on the real test server.


Frontend upgrade safety: generated HTML contains SHA-256-versioned local stylesheet and JS URLs; the FastAPI static mount disallows caching HTML and requires revalidation of static assets. New navigation uses native hidden states, and the layout only hides inactive views when the matching script has enabled enhancement. Older cached scripts fall back to a reachable scrolling workspace instead of an empty view. If updating from releases before this fix, refresh the page once (Ctrl+F5) after restarting the server; the HTML meta svaratrace-build value identifies the generated asset revision.

Optional stale-asset browser regression: set SVARATRACE_TEST_LEGACY_APP_JS and/or SVARATRACE_TEST_LEGACY_PRODUCT_CSS to local copies from a previous release. The fixture server remains provider-disabled; the test checks direct navigation from a newly authenticated workspace with only one asset deliberately replaced.
