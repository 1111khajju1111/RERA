# RERA Auditor AI — UI/UX redesign (December 2026)

## What changed

**Design system** (`app/globals.css`, `components/ui/primitives.tsx`)
- Apple-inspired palette: `#f5f5f7` canvas, white surfaces, system-blue accent (`#0071e3` light / `#0a84ff` dark), layered charcoal dark theme (no pure black).
- Reserved status colours with tinted chips: pass green, fail red, needs-review amber, not-detected grey, not-applicable slate. Every status chip carries an icon and a word, so colour is never the only signal.
- System font stack (SF Pro on Apple devices, Inter elsewhere via `@fontsource-variable/inter`, which replaces Montserrat).
- Pill buttons with loading states, 18 px card radius, soft shadows, frosted header and sidebar.
- New primitives: `Field`, `Textarea`, `SegmentedControl`, `IconButton`, `Tooltip`, `Callout`, `CardHeader`, `SectionTitle`, `ProportionBar`, `KeyValue`, `Spinner`, `buttonClasses`.
- Pages respond to the space actually available (Tailwind container queries), so layouts stay correct whether the sidebar or the guide rail is open or closed.

**Application shell** (`components/AppShell.tsx`)
- Grouped sidebar that collapses to icons with tooltips, plus a mobile drawer.
- Breadcrumb, a searchable project switcher and a Ctrl/⌘ K command palette that finds pages and projects.
- Theme switch, account menu and a button that shows or hides the audit guide.

**Audit guide rail** (`components/WorkflowRail.tsx`, `hooks/useWorkflow.ts`)
- A vertical "thermometer" on the right: the fill rises from the bulb through the step nodes as steps complete.
- Hover or click a node to see its full details: what to do, its live status (for example "0 of 13 findings reviewed") and a button that opens the page for that step.
- Built from live API data. On phones and tablets it opens as a drawer from the header button.

**One feature, one page**
- The project page (`/projects/[id]`) is now an overview only: key numbers, latest audit, details, drawings and links to each area. The tabbed workspace that duplicated every feature is gone.
- Each feature lives only on its own page:
  - Drawings: upload, layer mapping and visibility, calibration, known values, measurement review, recognised elements.
  - 2D Viewer and 3D Explorer.
  - Compliance: engine controls, run, findings, threshold confirmation.
  - Corrections, AI Assistant, GIS (including the Vastu advisory), Reports and Activity.
- `ChatAndCorrectionsTab` was split into the AI Assistant page and the Corrections page.
- Engine controls now appear only on the Compliance page. Settings links to them.

**Demo removed**
- The "Guided Sample Demo" and the "Load Compliant/Violation Sample" buttons are gone.
- The backend endpoint `/load-sample-demo` was left unchanged; it is simply no longer called.
- ML Evaluation's "Add sample datasets" was kept, because it installs evaluation datasets and is part of that feature.

## Functionality preserved
- API calls, request bodies and endpoints are unchanged.
- Auth/JWT, the Zustand store (it gains `guideOpen`; the defaults are now light theme and expanded sidebar), React Query keys, project selection, create and delete, uploads, CAD/3D rendering, the RAG search, the assistant, GIS, analytics, ML evaluation, reports, toasts and routes all work as before.
- Existing `data-testid`s were kept. New ones: `drawing-file-input`, `tab-search`, `tab-library`, `tab-coverage` and `tab-ingest`.

## Verification
- `next build`: success, no type errors, 23 routes.
- `vitest`: 7 of 7 tests passed. The stepper test was rewritten for the new guide rail.
- Playwright (desktop, against the production build):
  - review, rule-studio and workflow specs: passed.
  - `e2e.spec.ts`: everything passes up to the GIS address search, which needs the OpenStreetMap geocoder. That host is blocked in the test sandbox, which is the same pre-existing limitation as before.
- Every route was screenshot-checked in light and dark themes at 1440 px and 390 px, with no horizontal overflow.

## Known limitations
- Map tiles and geocoding need internet access to `tile.openstreetmap.org` and `nominatim.openstreetmap.org`.
- `/gis` (≈467 kB) and `/viewer-3d` (≈475 kB) are the heaviest first loads, because of MapLibre and Three.js. This is the same as before the redesign.

## Added after the redesign (December 2026)

These features were built on the backend after the redesign and are added here in the same design system
(primitives, tokens, container queries, chart colours from `useChartColors`):

- **Rule Studio**: confidence badge (High / Low pool) on every draft, a review-order control (least sure first by
  default), a "How sure is the converter?" panel in the draft editor, the option to detect rule numbers and tables,
  and a **4. Learn from reviews** card with learning rounds, learned words and an accuracy chart
  (`features/rule-studio/LearningLoopPanel.tsx`).
- **Rule Register** (`/rules`, in the sidebar under Compliance & AI): every rule beside its official text with the
  rule's numbers highlighted, a 12-item verification checklist, an evidence form, verify / withdraw, and history.
- `lib/api.ts` turns structured API errors (for example the list of missing verification items) into readable text.

No existing route, test id or API call was changed.
