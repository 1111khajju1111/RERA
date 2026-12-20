# Database structure

PostgreSQL, managed by Alembic (`backend/migrations/versions`). Migrations in order:

| Revision | Adds |
|---|---|
| (baseline) | users, projects, drawings, rules, runs, findings, regulations, RAG chunks, chat, corrections, reports, GIS |
| `ca0e479308c4` | jurisdiction fields on projects/rules/regulations; evaluation datasets, versions and runs |
| `5b294a79bfbe` | `compliance_rules.rase_spec`, `compliance_findings.decision_trace`, `rule_drafts` |
| `2b9c7d9a9783` | `expert_reviews`; `detected_objects.original_prediction`; `amendment_date` and `source_document_version` on rules, `amendment_date` on regulations; label verification on dataset versions; `evaluation_runs.is_held_out_test` |

All migrations were applied to an empty database and also upgraded → downgraded → upgraded on a database holding
data (see TEST_RESULTS.md).

## Tables by area (38 tables)

| Area | Tables | Notes |
|---|---|---|
| Accounts | `users`, `profiles`, `password_reset_tokens` | `users.is_admin` set from `ADMIN_EMAILS` at registration |
| Projects | `projects`, `project_settings`, `sites`, `buildings`, `floors`, `rooms` | `projects.state_code`, `city`, `local_authority`, `occupancy_type` drive rule selection |
| Drawings | `uploaded_files`, `drawings`, `drawing_layers`, `geometries`, `detected_objects`, `building_components`, `extracted_parameters` | `extracted_parameters.metadata_json.provenance` holds basis, method, layers, source entities, assumptions, needs-verification; automatic values are never `is_verified` |
| Expert review | `expert_reviews` | target (parameter / object / threshold), predicted value snapshot, expert value, action, reviewer, note, re-run id, changed findings |
| Rules | `compliance_rules`, `rule_versions`, `rule_drafts` | rule: clause, page, source URL, effective / amendment / superseded dates, source-document version, verification status, reviewer metadata, applicability (incl. `context_dependent`), `rase_spec` |
| Regulations and RAG | `regulations`, `regulation_chunks` | document metadata incl. authority, local authority, effective and amendment dates, verification status, reviewer |
| Compliance runs | `compliance_runs`, `compliance_findings`, `finding_evidence`, `review_actions` | run input snapshot; finding: measurement, threshold, explanation, rule version and status, decision trace, review status |
| Evaluation | `evaluation_datasets`, `evaluation_dataset_versions`, `evaluation_runs` | version: records, checksum, splits, quality report (duplicates, leakage), ground-truth source, labelling method, label verification; run: system and version, prediction source, split, `is_held_out_test`, full result |
| AI and corrections | `chat_sessions`, `chat_messages`, `correction_proposals`, `correction_revisions` | |
| Site and reports | `map_analyses`, `disaster_events`, `vastu_analyses`, `generated_reports`, `activity_logs` | |

## Rules for data integrity

- A prediction is never overwritten by a person's value: parameters keep the automatic row and add a separate
  `manual_engineer_input` row; objects keep `original_prediction`; every review is stored in `expert_reviews`.
- Dataset versions are immutable. A split or a new upload creates a new version with its own checksum.
- Rule changes create `rule_versions` rows. Seeded rules are not overwritten once a person has taken them over.
