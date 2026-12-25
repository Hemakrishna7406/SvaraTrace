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


## Global craft and appearance pass

The approved balanced workspace summary/detail layout (commit `722dcf9343e080e41f32edbe435b45b00ec32370`) is the structural baseline.

- **Before:** individually colored controls, very small secondary captions, warm neutral surfaces, and a light-only UI.
- **After:** one semantic light/dark palette (cool neutral surfaces, the existing teal identity, independent fixture/live/error/success roles), a compact composite type scale, consistent control heights/radii, visible focus and press feedback, tabular metrics, and right-aligned numeric history columns. The landing, footer, operator-password sign-in, workspace summaries, and shared details preserve their established structure and actual data.
- **Appearance:** light is the approved default. A global native-button toggle changes the appearance without triggering evaluation or changing authentication. Only the non-sensitive `svaratrace-theme` value is stored locally; the stylesheet and native controls adopt the chosen color scheme before paint when possible. Unsupported or blocked storage falls back safely. Reduced-motion preferences disable nonessential transitions and smooth scrolling.
- **Dependency audit:** the existing frontend is plain HTML/CSS/JavaScript and already has native navigation, controls, audio, and table semantics. No package or framework dependency is required for this pass. Installing a React/Tailwind component registry would add migration/build/license overhead without improving the evidence pipeline. No dependency or backend change was made.

Additional public design references, used as principles rather than copied component implementations:

- [BoardUI design tokens: color](https://www.boardui.com/components/color), [typography](https://www.boardui.com/components/typography), [segmented control](https://www.boardui.com/components/segmented-control), [auth card](https://www.boardui.com/components/auth-card), [data grid](https://www.boardui.com/components/data-grid), [data table](https://www.boardui.com/components/data-table), [stat cards](https://www.boardui.com/components/stat-cards), and [template catalog](https://www.boardui.com/components#templates): semantic roles, composite text hierarchy, and predictable controls.
- [Designeer curated section references](https://designeer.org/best/website-section-inspiration): restrained navigation, landing rhythm and footer hierarchy.

Static checks evaluate key foreground/background and control contrast pairs in both themes; controlled behavior checks cover appearance persistence, unavailable storage, routing, authentication, corpus navigation and evidence states. These are not a full visual or assistive-technology audit.

### Recognition specimen refinement

The overview's Recognize stage uses one static signal lane, with a restrained amplitude-envelope illustration and quiet output hierarchy. The signal is schematic, not audio or measured data; the transcript is explicitly unavailable until a real run. BoardUI semantic surface/type guidance and [Framer waveform references](https://www.framer.com/marketplace/components/waveform-audio/) inform the alignment and restraint; the SVG is original, noninteractive, and uses the existing light/dark stage tokens. No other stage, workspace layout, API or dependency is changed.
