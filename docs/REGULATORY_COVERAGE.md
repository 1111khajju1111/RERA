# Regulatory coverage across India

## What is implemented

- **Location registry** (`backend/app/jurisdictions/india.py`): all **28 States and 8 Union Territories**
  (ISO 3166-2:IN codes, including the 2023 codes CG, OD, TS, UK; the old codes CT, OR, TG, UT are accepted as
  aliases), with a reference list of major cities and local authorities for the selector.
- **Hierarchical rule selection**: central (`India-RERA-2016`) → State (`IN-XX` plus any existing State rule set,
  for example `Maharashtra-UDCPR`) → local authority (`IN-XX-LA-<name>`). New State or municipal rules are added as
  database rows (`compliance_rules`, `regulations`) with these keys. **The engine code does not change.**
- **Six regulation levels** are stored on rules and documents: 1 central law and standards, 2 State RERA,
  3 State development regulations, 4 local bye-laws, 5 special zones and notifications, 6 project-specific conditions.
- **Ten-layer regulatory hierarchy** (`REGULATORY_HIERARCHY` in `india.py`) used by the coverage matrix: central
  government; State RERA; State town planning and development; local municipal bye-laws; development authority;
  special planning zones and notified areas; fire and safety; environment; accessibility; applicable NBC provisions.
- **Coverage matrix** (Regulations page and `GET /api/jurisdictions`): for each State/UT, the official RERA source,
  and the status of every layer, computed from the rules and documents in the database plus the official source
  register (`backend/app/jurisdictions/sources.py`).
- **Coverage status is computed live** from the database (`backend/app/jurisdictions/coverage.py`), never from the dropdown:

| Status | Meaning |
|---|---|
| VERIFIED | every active State rule is VERIFIED against an official source |
| PARTIALLY VERIFIED | some rules or documents are verified |
| NEEDS HUMAN REVIEW | rules exist but none has been verified (stored as `NEEDS REVIEW` for compatibility) |
| NOT VERIFIED | an official source is listed but nothing has been encoded from it yet (matrix layers only) |
| NOT AVAILABLE | no rules or documents for this place yet; drawings can still be analysed, nothing is marked pass or fail against local rules |

Every jurisdiction without verified rules shows exactly: *"Rules not yet verified for this jurisdiction. Manual
regulatory review is required."*

- Each project can turn **"Include unverified rules"** off. Then only VERIFIED rules are applied. Every finding
  records the rule's verification status, version, regulation level, source and clause.

## RERA is kept separate from physical building rules

The previous starter rule `RERA-SEC4-AREA-01` checked "total built-up area ≥ 1 sqm" and attributed it to RERA
Section 4(2)(h). Section 4(2)(h) is a **disclosure** duty (number, type and carpet area of apartments), not a
measurement. It is now a central, document-evidence rule (`rule_type = evidence`). It returns NOT DETECTED until
a reviewer confirms the disclosure, and it never comes from the drawing. FSI, coverage, setbacks, height, parking,
staircase and corridor checks stay attached to State or local building regulations.

## Status of the sources in this repository (as of this enhancement)

| Source | Status | Why |
|---|---|---|
| RERA Act 2016 excerpts (Sections 4(2)(d), 4(2)(h), 14(1), 14(2)), India Code handle 123456789/2158 | PARTIALLY VERIFIED | Short excerpts of a real central Act with its official India Code link. The wording should be compared with the official text before it is cited. |
| Maharashtra UDCPR 2020 starter rules (12 rules: FSI, coverage, 4 setbacks, height, staircase, corridor, room area, room width, parking) | NEEDS REVIEW | Thresholds were transcribed from a secondary summary. Clause and page numbers have **not** been checked against the gazetted UDCPR. They were previously seeded as "VERIFIED"; that label was not justified and has been corrected, including for existing databases on start-up. |
| Andhra Pradesh Building Rules 2017, G.O.Ms.No.119 MA&UD dt. 28-03-2017 (10 RASE rules: habitable room size Table-5 ×2, staircase width Table-8 ×3, corridor width Table-9 ×3, stair tread/riser Rule 2(172), rain-water harvesting Rule 57(7)(g)) | NEEDS REVIEW | Values transcribed from a secondary online copy of the G.O. (legitquest.com). Later amendments (e.g. G.O.Ms.No.401/2017, 180/2020, 273/2025) were **not** checked. Setbacks (Rule 57 / Table-17) were deliberately left out because the source copy was garbled. Defined in `backend/app/compliance/ap_rules.py` with a 36-case test set. |
| Karnataka starter rule `KMC-FSI-01` (base FAR 1.75) | NEEDS REVIEW | Source given only as "Town & Country Planning / BBMP Zonal Regulations, Table 10". Applicability after the Bengaluru governance restructuring has not been confirmed. |

**Verified regulatory sources: none of the physical building rules is verified yet.** This is stated in the UI
("Rules not yet verified"), in every finding, and in every report.

## Jurisdictions not yet covered

| Status | States / UTs |
|---|---|
| NEEDS REVIEW (rules present) | Andhra Pradesh, Maharashtra, Karnataka |
| NOT AVAILABLE (33) | Arunachal Pradesh, Assam, Bihar, Chhattisgarh, Goa, Gujarat, Haryana, Himachal Pradesh, Jharkhand, Kerala, Madhya Pradesh, Manipur, Meghalaya, Mizoram, Nagaland, Odisha, Punjab, Rajasthan, Sikkim, Tamil Nadu, Telangana, Tripura, Uttar Pradesh, Uttarakhand, West Bengal, Andaman and Nicobar Islands, Chandigarh, Dadra and Nagar Haveli and Daman and Diu, Delhi, Jammu and Kashmir, Ladakh, Lakshadweep, Puducherry |

In every State and UT the central RERA documentary rule applies, and drawing extraction, 2D/3D viewing, the
assistant (with "Information not available — manual verification required." when nothing relevant is indexed)
and reports all work.

## Adding a State's rules (no code change)

The easiest route is the **Rule Studio** (`/rule-studio`): paste clauses from the official document, convert them to
draft RASE rules, correct and test each one, and have an administrator approve it with its source and clause
reference. Approved rules enter as NEEDS REVIEW. The API route below does the same thing without the interface.


1. Obtain the official primary document: State gazette, urban development department, development authority,
   or municipal corporation.
2. Upload it as an admin through `POST /api/regulations/upload` with `state_code`, `regulation_level`,
   `regulation_category`, `source_organisation`, `source_url`, `effective_date` and `verification_status`.
3. Add rules through `POST /api/rules` with `jurisdiction = IN-XX` (or a local key `IN-XX-LA-<authority>`),
   `state_code`, `regulation_level`, `source_url`, `clause_ref`, `page_number`, applicability conditions and units.
   Keep the status `NEEDS REVIEW` until a qualified reviewer has checked the clause against the official text,
   then set `VERIFIED`.
4. Coverage updates automatically. Don't assume one State's rules apply to another, or that NBC provisions are
   legally adopted in a State unless the State's regulation says so.

### RASE rules (preferred)

A rule may carry a `rase_spec`; the engine then ignores the single-threshold fields. See
`backend/app/compliance/rase.py` for the semantics and `ap_rules.py` for examples.

```json
{
  "applicability": [{"id": "A1", "param": "dwelling_unit_area_sqm", "op": ">", "value": 50, "unit": "sqm"}],
  "selection":     [],
  "exceptions":    [],
  "requirements":  [{"id": "R1", "param": "min_habitable_room_area_sqm", "op": ">=", "value": 9.5, "unit": "sqm"},
                    {"id": "R2", "param": "min_habitable_room_width_m",  "op": ">=", "value": 2.4, "unit": "m"}],
  "requirement_logic": "all"
}
```

### Applicability conditions format (legacy rules)

```json
{
  "building_categories": ["Residential"],
  "occupancy_types": ["Group housing"],
  "all": [{"param": "road_width_m", "op": "between", "value": 9, "value_max": 12, "unit": "m"}],
  "any": [{"param": "building_height_m", "op": "<=", "value": 15, "unit": "m"}],
  "required_parameters": ["plot_area_sqm"]
}
```

Not met → NOT APPLICABLE. Cannot be decided (missing input) → NEEDS REVIEW. Missing required parameter → NOT DETECTED.

## Official source register (checked 2026-12-12)

Only government websites are listed. A listed source means "the official documents are published here", not that
any rule from it has been encoded or verified.

| State | Official RERA portal | State building regulations source | Rules encoded |
|---|---|---|---|
| Andhra Pradesh | https://rera.ap.gov.in/ | AP Building Rules, 2017 (G.O.Ms.No.119) and amendments (G.O.Ms.No.401/2017, 223/2018, 180/2020 seen); no official consolidated copy found | 10, NEEDS HUMAN REVIEW |
| Telangana | https://rera.telangana.gov.in/ | Telangana Building Rules, 2012 (G.O.Ms.No.168); official GO list https://buildnow.telangana.gov.in/go-and-act | none |
| Maharashtra | https://maharera.maharashtra.gov.in/ | UDCPR 2020 (gazette not checked) | 12, NEEDS HUMAN REVIEW |
| Karnataka | https://rera.karnataka.gov.in/ | not yet identified | 1, NEEDS HUMAN REVIEW |

**Why Telangana has no rules.** It was the second priority State. Its 2012 Building Rules have been amended many
times; the official GO list shows amendment orders on 16-01-2026 and 21-03-2026, and the March 2026 order changed the
high-rise threshold (reported as 18 m → 21 m). No consolidated official text was found, so encoding rules from the 2012
text would produce rules known to be out of date. The source is registered (matrix: NOT VERIFIED) and the next step is
to transcribe current clauses through Rule Studio from the official GOs.

## Review of the seeded rules (brief, Part 2.5)

| Rule(s) | Problem found | Action |
|---|---|---|
| `UDCPR-FSI-01` (FSI ≤ 1.1), `KMC-FSI-01` (FAR ≤ 1.75) | One fixed FSI/FAR for every plot; the real value depends on road width, plot area, area type, zone and premium FSI/TDR. Empty applicability. | Marked **context-dependent**: returns NEEDS REVIEW (stating the would-be result) until a reviewer confirms for the project that the stored table row applies (`POST /api/reviews/project/{id}/thresholds`, note required). Version 1.1 |
| `UDCPR-COV-01` (coverage ≤ 50 %) | Fixed coverage regardless of zone and plot size; empty applicability | same treatment |
| `UDCPR-HEIGHT-01`, `UDCPR-PARK-01` | Height depends on road width and fire clearance; parking on unit count and size | same treatment |
| `UDCPR-SB-REAR-01`, `UDCPR-SB-SIDE-L-01`, `UDCPR-SB-SIDE-R-01` | Setbacks depend on building height and plot size; empty applicability | same treatment |
| `UDCPR-SB-FRONT-01` | Already limited to 9–12 m roads | kept |
| Room, staircase, corridor minimums (UDCPR, AP) | Standard minimums with explicit occupancy/size conditions | kept; NEEDS HUMAN REVIEW until checked against the gazette |
| `RERA-SEC4-AREA-01` | (fixed earlier) disclosure duty, not a measurement | document-evidence rule, separate from physical checks |

## Adding the remaining jurisdictions (repeatable process)

1. Add the State's official RERA portal and building-rules source to `jurisdictions/sources.py` (government URLs only,
   with the date checked).
2. Upload the official document (`POST /api/regulations/upload`, admin) with authority, local authority, effective
   and amendment dates, source-document version and verification status.
3. Convert clauses in Rule Studio; an administrator approves each one with source document, clause and page.
4. Mark thresholds that vary by plot as `context_dependent` in their applicability.
5. A qualified reviewer checks each rule against the gazette and sets VERIFIED with reviewer details.
6. Add cases to a `compliance_<state>_cases.json` set and run `research/experiments/run_experiments.py`.
