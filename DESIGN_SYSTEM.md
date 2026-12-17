# RESERVE design system — Smoked Copper

Approved palette: Espresso & Copper. Dark browns dominate, copper is a selective accent, ivory is the primary text. Reference: December 13, 2026 design discussion. The current UI is the source of truth for behavior; the mockups are visual references only.

## Exact palette
```css
:root {
  --background: #0A0605;
  --surface: #190B02;
  --surface-raised: #27180F;
  --surface-warm: #3D1C09;
  --border: #57260E;
  --bronze: #794124;
  --primary: #C45525;
  --primary-bright: #E36B19;
  --accent: #E77C34;
  --highlight: #FFCE9E;
  --text-primary: #FFFBF3;
  --text-secondary: #C4A693;
  --text-muted: #AB806B;
  --success: #639366;
  --success-text: #8FBE8D;
  --warning: #E77C34;
  --danger: #CB716B;
  --nav-surface: #483D36;
  --gradient-card: linear-gradient(135deg, #3D1C09 0%, #190B02 55%, #0A0605 100%);
  --gradient-primary: linear-gradient(180deg, #E77C34 0%, #C45525 100%);
  --ambient-glow: radial-gradient(ellipse at top left, #79412455 0%, transparent 70%);
}
```

## Rules
- Aim for 60% espresso/near-black, 25% warm dark brown, 10% copper and 5% ivory highlights (a visual guide, not a measurement).
- Restrained lighting, subtle smoked-glass cards, large tabular financial figures. Avoid bright orange over large areas. Keep ledger and annual matrix flat and dense; preserve touch targets and sticky annual headers.
- Use explicit status labels and preserve the six existing states and their established hues (cleared green, partial pink, pending yellow, moved orange, forecast cyan, unmarked neutral). Functional colors are exceptions to brand colors. No reinterpretation of reconciliation.
- Keep due dates and real amounts, existing tap-to-cycle/hold, income scheduling, annual matrix, calendar, debt, trends, settings and data contracts. Debt is included in gross bills, not subtracted twice.
- Light appearance remains Roastery. No new dashboard, account, savings or filtering features inferred from the mockup. No private financial data belongs in Git.
- Pre-redesign rollback tag `archive/backup/pre-smoked-copper` (v0.0.18). Restore code only, never overwrite production data.

## Copper Motion — v0.0.20
- Material depth: translucent espresso gradient layers, static copper hairlines, no image textures or backdrop-filter.
- Metallic accents: restrained satin copper highlights on active controls; retain the exact approved color tokens.
- Navigation: persistent six-tab rail, sliding top indicator (240 ms), inline SVG icons compatible with the existing CSP. Screen/month changes only: 180 ms fade/translation. Editor opening: 220 ms. Status morph: 160 ms. Button press: 110 ms.
- Motion is CSS-driven, finite and event-triggered; honor reduced-motion preference. No continuous decorative animation, new polling, external packages, or animation libraries. Keep authoritative dollar values immediate; no simulated counting.
- Existing light appearance and finance behavior remain. Pre-motion backup tag: `archive/backup/pre-copper-motion` (v0.0.19).

## Patina & Glass — v0.0.21
The approved reduced-glow mockup is the visual acceptance reference: near-black shadows, sculptural copper seams, localized etched patina at the lower-right, directional smoked-glass reflections, restrained metallic rims, and floating navigation.
- Static local `assets/patina-glass.svg`: abstract material artwork only, no financial data. No filters, scripts, embedded resources, animation, or runtime texture generation. The server allows this exact new SVG alongside existing assets.
- Translucent CSS fills, asymmetric reflections, metallic rims, satin controls. No backdrop blur. Annual matrix stays opaque and dense; keep status semantics and legibility.
- Preserve Copper Motion timings, reduced-motion support, exact palette tokens, existing logo, and financial logic. Light appearance remains unchanged. Floating navigation respects safe-area insets.
- Rollback: `archive/backup/pre-patina` (v0.0.20); restore code only, not financial data.

## Blackened Copper — v0.0.22
- Correct the chocolate/coffee imbalance: dark neutral smoked surfaces and selectively brighter, precious copper hardware. Preserve approved tokens and semantic colors. No repeated hard diagonal reflection on bill cards.
- New static 480 × 1040 indexed PNG material artwork (`assets/blackened-copper.png`, 313293 bytes): organic multiscale mottling, recessed architectural curves, localized copper texture. Baked pixels, no animation or live filters. Existing background remains available.
- Compact monthly bill rows: short visible status labels with existing full accessible names, 44px status and amount controls, narrow-screen fallback. No changes to status actions or financial calculations.
- Monthly editor: amount first, full read-only status, grouped date and conditional partial-payment field, collapsed note and secondary settings. Add bill/income: grouped amount and day. Preserve native numeric keypads, validation, save callbacks and notes. Copper-accented native checkboxes.
- Floating nav deliberately unchanged. No new dependencies or polling. Logo rebrand pending separate approval. Rollback: `archive/backup/pre-copper-refinement` (v0.0.21).

## Precision & Polish — v0.0.23
- Native modal editors track the visual viewport while open, including keyboard resizing and viewport scrolling. Structured forms keep the heading and Save/Cancel visible with an independently scrollable field area. Native decimal/numeric keyboards remain; no custom keypad. Actual iOS behavior requires device acceptance.
- Dark-mode checkbox controls use copper switches while retaining native checkbox semantics, labels, form submission, keyboard focus and reduced-motion/forced-colors behavior. Debt editor groups related numeric fields, without changing stored values or calculations.
- Historical tables use isolated scrolling, opaque frozen columns and explicit stacking; annual matrix is untouched. More concentrated metallic edges and specular highlights, no additional animation loops or dependencies.
- Preserve existing nav, logo, background artwork, status actions and financial logic. Rollback: `archive/backup/pre-editor-refinement` (v0.0.22).

## Debt workspace — v0.0.24
- User-approved v0.0.23 colors, material background, copper switches, logo and floating navigation are frozen. New debt layout uses existing tokens and surfaces, no recoloring.
- Recorded balance/payment summary, zero-balance count, account cards with recorded balance, payment, APR, calculated limit remaining and balance-to-limit bar when meaningful; unknown values remain unknown. No credit-account classification or projected payoff dates inferred. History is expandable, newest-first, with open state preserved across refresh. The plan engine is deferred to v0.0.25.
- Editor placement accounts for safe-area insets, including status bar and landscape edges. Existing line-item/account settings focus their heading instead of auto-opening a keyboard; monthly editing and add forms retain quick entry. Collapsible note and numeric inputs remain native. Actual iOS acceptance pending.
- No backend, schema, calculation, payment action or save callback changes. Rollback: `archive/backup/pre-debt-workspace` (v0.0.23).

## Debt resolution — v0.0.25
- Add saved, immutable original scenarios with account order, fixed total budget, first payment month and recorded starting balances/APRs/payments. $400/$500 presets mean first-target payment plus the other selected accounts’ recorded payments; not total household debt budget. No personal values or account names in code.
- Model monthly APR/12 interest rounded to cents, recorded payments first, surplus to ordered targets, same-month rollover and a fixed budget. No new purchases, fees, rate changes or lender payoff guarantees. Live estimates start next month or original start, whichever is later. Missing accounts/inputs block live estimates without discarding the original. Compare latest recorded balances against the original baseline separately from actual month-end snapshots.
- Saved plans live in a separate additive SQLite table with shared revision guarding; existing schema-2 ledger JSON and Link contract unchanged. Full SQLite snapshots include plans; separate JSON export is read-only (not importable). Six plans, twenty accounts per plan, 360-month forecast cap. No automatic ledger adjustments or payments.
- Existing colors, nav, account cards, editors and artwork frozen. Rollback: `archive/backup/pre-debt-plans` (v0.0.24); old code ignores the added table, restore code only rather than overwriting household data.

## Historical insights — v0.0.26
- Read-only Trends: income, included gross bills, after bill pay, included debt payments, individual line items, year comparison, monthly chart and breakdown. Independent year selection; no ledger navigation side effects. Original raw tables and annual averages retained under disclosure.
- Exclude forecasts from charts; preserve explicit zeros and missing values. After bill pay requires recorded income and bills. Partial coverage is marked and shown per month. Comparisons use only months with values in both years, with incomplete coverage identified. Individual items match exact name and kind; duplicates aggregate, renamed items remain separate. Recorded amounts may be unpaid; no bank-balance inference.
- Inline SVG charts, no dependencies or new polling. Frozen palette, material treatment, logo, nav, editors and debt workspace. No database or API changes. Rollback: `archive/backup/pre-historical-insights` (v0.0.25).

## Annual ledger finishing touch — v0.0.27
- Dark annual matrix only: opaque near-black alternating rows, restrained copper grid and frozen-column edges, ivory editable amounts, small muted semantic status dots with explicit text labels. Status and amount remain separate controls, with original tap and hold actions, dimensions and scroll behavior. The annual legend uses the same muted hues. Print and light mode unchanged.
- No global palette changes. Ledger, editors, calendar, debt, Trends, logo and floating navigation remain unchanged. Rollback: `archive/backup/pre-annual-polish` (v0.0.26).

## The Ledger — v0.0.28 brand identity
User approved concept A (The Ledger): an R monogram containing three ledger lines and a copper bookmark. Rebuilt as vector geometry with restrained satin-copper/ivory gradients on a blackened tile, with matching 180, 192 and 512px PNGs for the installed app, header, and SVG favicon. Existing wordmark, tagline, colors and all workspace layouts remain unchanged. The calendar PDF uses the same monogram geometry in a flat, ink-efficient copper and espresso treatment, in the header of every page (adaptive and overflow), with RESERVE author metadata. Original calendar grid, content, pagination rules, financial logic and existing URL paths are retained. Rollback: `archive/backup/pre-branding` (v0.0.27). Notifications are a separate feature, not implemented by this release.

## Web Push — v0.0.29 candidate
Existing copper toggles and UI unchanged. Opt-in per installed device: autodrafts at 7 AM (configurable 5–11 AM), monthly debt review on day 1 (configurable 1–28) at 9 AM Central. Four-hour catch-up window; group automatic included bills due today, excluding cleared and zero-dollar items; unknown amounts are eligible. No payment execution. Details off by default; explicit Lock Screen detail toggle. Settings reuse existing editor. Minimal push-only service worker, no cache. Separate SQLite tables, per-device deduplication, no ledger revision writes. iOS APNs endpoints only for this first release. Administrator provision and live acceptance required; see docs/WEB_PUSH.md.
