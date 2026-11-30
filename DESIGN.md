# Franchise Rater — Design System

## Discovery context

- **Artifact type:** a data tool with a marketing front door — search in, a franchise
  ledger out. The working screen (results) is the product; the landing state exists to
  get a title into the search field.
- **Audience:** people deciding whether a franchise is worth a weekend. They know films,
  not analytics. They arrive skeptical and want a fast, legible answer.
- **Primary action:** search a film or series, then read the tally.
- **Adjectives:** archival, warm, exact, wry.
- **Aesthetic essence:** projection-booth ledger.

## Direction: The Projection Ledger

The interface is a repertory cinema's booking ledger: warm ink-dark paper, cream
programme text, projection-bulb amber for live figures, and one oxblood stamp for
warnings. Data is set like a box-office tally, not a SaaS dashboard.

**Signature move:** filmstrip perforation. A sprocket band frames the "Now showing"
picks and the poster; section headers are ruled like programme entries. One motif,
used twice per screen at most.

**Rejected directions:** neon aurora (generic AI dark mode), cream editorial magazine
(mistakes the tool for a blog), letterboxd-clone dark blue (borrowed brand).

## Typography

Three families, all Google Fonts, loaded in `index.html`.

| Role | Family | Use |
| --- | --- | --- |
| Display | **Gloock** 400 | page titles, franchise names, panel headings |
| Body | **Archivo** 400/500/600 | prose, labels, controls |
| Data | **IBM Plex Mono** 400/500 | figures, years, runtimes, table numbers, small labels |

Scale ratio ≈ 1.25 from a 16px base: 0.72 / 0.82 / 1 / 1.25 / 1.6 / 2.4 / clamp display.
Headings use `text-wrap: balance`; prose uses `text-wrap: pretty`. All changing and
tabular figures use `font-variant-numeric: tabular-nums`.

## Colour (OKLCH)

One dominant warm neutral, one material accent, one sharp stamp.

| Token | Value | Role |
| --- | --- | --- |
| `--ground` | `oklch(0.165 0.012 95)` | page ground (warm near-black, never pure black) |
| `--surface` | `oklch(0.205 0.013 95)` | panels, inputs |
| `--surface-raised` | `oklch(0.245 0.014 95)` | hover, overlays |
| `--ink` | `oklch(0.94 0.018 90)` | primary text |
| `--muted` | `oklch(0.72 0.018 90)` | secondary text |
| `--faint` | `oklch(0.55 0.02 88)` | tertiary text |
| `--line` | `oklch(1 0 0 / 0.10)` | structural hairlines |
| `--line-strong` | `oklch(1 0 0 / 0.18)` | control edges |
| `--amber` | `oklch(0.79 0.135 76)` | primary action, live figures |
| `--vermilion` | `oklch(0.60 0.17 32)` | warning, weakest entry |
| `--sage` | `oklch(0.74 0.09 150)` | improving / best entry |
| `--steel` | `oklch(0.72 0.07 245)` | comparison series only |

Distribution ≈ 60 neutral / 30 cream+amber / 10 vermilion. No purple, cyan, pink, or
gradient text. State is never carried by colour alone: every coloured value has a word
or glyph beside it.

## Spacing, radius, elevation

- Spacing unit 4px; steps 4 / 8 / 12 / 16 / 24 / 32 / 48 / 64. Tight inside a group,
  generous between groups.
- Radii: exactly two. `--radius-sm: 3px` (controls, posters, chips, table marks) and
  `--radius-lg: 10px` (panels, overlays).
- Elevation: structural elements use a 1px hairline border on a lighter surface. Only
  true overlays (search results, chart tooltip) add one soft shadow. No glow shadows,
  no border-plus-diffuse-shadow on the same card.
- Textures: one fixed, low-opacity film grain over the ground. No aurora, spotlights,
  or decorative radial glows.

## Layout

- Max content width 1160px, gutter `clamp(18px, 4vw, 40px)`.
- Landing: asymmetric two-column split — headline, one sentence, and search on the
  left; the "Now showing" filmstrip on the right. Left-aligned, never centred.
- Results: poster + title + score, then a single ruled ledger strip, then charts,
  compare, running order. Sections differ in structure rather than repeating cards.
- Mobile: single column; the filmstrip becomes a horizontal scroller; ledger cells
  wrap 2-up then 1-up.

## Motion

- Tokens: 120ms feedback, 200ms state, 320ms entrance; `ease-out` for state changes.
- Transitions only on `background-color`, `color`, `border-color`, `box-shadow`,
  `opacity`, `transform`, `scale`. Never `transition: all`.
- Press feedback on every button and row link: `scale(0.96)` at 90–120ms, interruptible.
- Entrance is limited to a one-shot page/section fade-up; no stagger on search options,
  table sorts, or hovers. No infinite ambient motion except the grain.
- Reduced motion removes movement but keeps colour and text feedback.

## Components

- **Search:** a labelled combobox; 56px field, 3px radius, hairline edge, 2px amber
  focus ring; results panel is the only elevated surface. Options are 64px rows.
- **Buttons:** ranked by importance, not colour-coded by meaning. Primary amber fill on
  dark ink; secondary is an outlined ghost. Rectangular, 40px minimum height. No gloss
  sweep, no pill.
- **Ledger strip:** one bordered strip with hairline dividers. Mono labels, mono figures.
  Trend is the only coloured cell and carries an arrow glyph.
- **Score:** oversized numeral plus a ten-segment meter. `role="img"` with the rating in
  the accessible name; count-up animates the numeral only.
- **Table:** "running order"; mono index column, left-aligned titles, right-aligned
  tabular numerals, hairline row rules. Best/weakest are outlined stamps, not glowing pills.
- **Charts:** amber primary series, steel comparison series, sage/vermilion reference
  zones at ≤8% opacity, hairline grid. Data-driven area fill on the trend only.

## Copy rules

No narration ("Search anything..."), no helper text that restates a label, no emoji as
icons, no exclamation marks. Labels name the thing; notes carry a fact the user would
otherwise lose.

## Accessibility

WCAG 2.2 AA: visible amber focus rings, 40px minimum hit areas (44px on touch), real
labels and `aria-live` status, no colour-only meaning, `prefers-reduced-motion` honoured,
tables keep `aria-sort`, score has an accessible name.

## Slop audit

Cleared from the previous build: Inter body text, Fraunces/Fraunces-italic gradient
headline, gold→pink→violet gradient text, aurora blobs, pointer spotlight, glassmorphism,
five identical stat cards with coloured top stripes, emoji icons, tracked-caps eyebrows,
pulsing status dot, rotating eyebrow, gloss-sweep buttons, infinite bobbing, three
icon-heading-text cards, glow shadows, and pill-shaped controls.

Remaining intentional choices: film grain (material, matches the concept), one amber
accent (projection light), segmented score meter (ledger tally), filmstrip perforations
(signature), and a single soft shadow on overlays only.

Known deviations: the display face is a serif chosen for the concept; headings are
sentence case. Chart colours are literal hex mirrors of the tokens in `theme.js`
because SVG attributes cannot resolve every custom property, and they are regenerated
from the same OKLCH values.
