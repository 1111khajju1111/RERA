# Design system

**Palette (only these):** `#000000` `#080808` `#111111` `#191919` `#303030` `#777777` `#BDBDBD` `#F2F2F2` `#FFFFFF`.
Tokens live in `frontend/app/globals.css`. The dark theme sits on pure black; the light theme inverts to white.
The accent is the ink colour itself: white in dark mode, black in light mode.

**Typeface:** Montserrat 400 / 500 / 600 / 700 / 800, self-hosted through `@fontsource/montserrat` (no Google
Fonts request at build or run time), with a Helvetica / Arial fallback.

**Status is never colour.** Each compliance status pairs an icon, a word and a border pattern
(`StatusBadge` in `components/ui/primitives.tsx`):

| Status | Pattern | Icon |
|---|---|---|
| Pass | solid outline | check |
| Fail | solid fill, inverted | outlined warning triangle |
| Needs review | dashed outline | magnifier |
| Not detected | dotted, muted | question mark |
| Not applicable | struck-through, muted | minus |

**Signature element:** the guided workflow strip (`components/WorkflowStepper.tsx`), drawn like the title block of
an architectural drawing sheet: eight numbered cells, the current step inverted, and the next action stated in
plain words.

**Charts:** monochrome Recharts. Series identity uses grey steps plus a legend. Reference lines are dashed. There is
one y-axis per chart, and tooltips on every chart. The confusion matrix is an intensity grid that prints every count.

**Motion:** Framer Motion, transform/opacity only, 150–450 ms, with an ease-out curve. Every animation is
disabled under `prefers-reduced-motion`.
