# SvaraTrace frontend design notes

The interface is an evidence instrument, not a simulated analytics dashboard. The workspace uses a compact responsive grid: case queue, selected test, balanced observation and pair-comparison summaries, a shared naturally sized detail area, and a bounded history table. The landing workflow is an illustrative, user-controlled reveal; its signal trace is a schematic, not generated audio. The only playable audio controls are for real current-session artifacts.

## Read-only design references

- [Vercel Web Interface Guidelines (pinned reference)](https://github.com/vercel-labs/web-interface-guidelines/blob/434b7f91364665f2f733b310ec54809bf8f37937/command.md): focusable navigation, honest control affordances, predictable loading and error behavior, and reduced-motion support.
- [Anthropic frontend-design guidance](https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md), [frontend-design-deslop reference](https://github.com/samber/cc-skills/blob/main/skills/frontend-design-deslop/SKILL.md): a specific product identity, restrained composition, clear typography and progressive states instead of generic component decoration.
- [Razorpay Blade spatial system](https://github.com/razorpay/blade/blob/master/rfcs/2021-01-22-spatial-system-rfc.md), [Primer typography](https://primer.style/product/getting-started/foundations/typography/), and [Rauno interface guidelines](https://interfaces.rauno.me/): consistent spacing, legible data, and native interaction patterns.
- [21st audio component catalog](https://docs.21st.dev/community/components/s/audio), [Framer waveform examples](https://www.framer.com/marketplace/components/waveform-audio/), [conversation analytics visual reference](https://dribbble.com/shots/27687299-Sales-Call-Dashboard-CRM-Conversation-Analytics-UI): signal-to-text information hierarchy and compact, integrated audio presentation. No external design code, assets, or dependencies were copied or installed.

- [BoardUI component catalog](https://www.boardui.com/components) and [public skill overview](https://www.boardui.com/skill): semantic tokens, consistent control hierarchy, compact summary panels, and readable data. Applied in the existing vanilla CSS; no React/Tailwind migration or component installation.
- [Designeer](https://designeer.xyz/) (requested reference; [current accessible index](https://designeer.org/)): curated typography, layout and motion inspiration. Used selectively to keep summaries compact and move variable-length details into a shared flow without decorative filler.

## Language and evidence constraints

The case filter derives categories and counts from the backend; it does not assume a fixed list. Native browser fonts, installed Indic-script fallbacks, and language metadata support mixed-script prompts. Sarvam's provider code `od-IN` stays unchanged; presentation uses the standard HTML language tag `or-IN` for Odia. Keyboard navigation uses a single tab stop in the case queue, then Arrow/Home/End navigation.

Corpus inclusion is a test candidate, not proof of live Pro support. Fixture outputs are deterministic evaluator demonstrations, not voice-model measurements. A live comparison requires completed Flash and Pro runs on the same case, reference, and speaker. Saved history is transcript-only; stale audio URLs and provider request identifiers do not become playback controls.

The workflow reveal and footer navigation make no model API requests. Reduced-motion settings remove smooth scrolling. The landing workflow's three stages remain reachable via native links if scripting is disabled.
