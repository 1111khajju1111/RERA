# Deployment, Storage, Backup & Credential Guide — RERA AUDITOR AI

## 1. Environment Variables You Must Configure Manually

Never commit `.env` or `.env.local` files. Configure these variables in your hosting dashboards:

### Backend (Render)

| Variable | Required | How to Obtain / Set |
|---|---|---|
| `DATABASE_URL` | Yes | Aiven PostgreSQL Service URI (`postgresql+psycopg://avnadmin:PASSWORD@host:port/defaultdb?sslmode=require`). |
| `APP_SECRET_KEY` | Yes | Generate 64-char hex (`python -c "import secrets; print(secrets.token_hex(32))"`). |
| `JWT_SECRET_KEY` | Yes | Generate separate 64-char hex secret. |
| `INTERNAL_API_SECRET` | Yes | Generate separate 64-char hex secret. |
| `CORS_ORIGINS` | Yes | Comma-separated Vercel frontend origin(s), e.g. `https://rera-auditor-ai.vercel.app`. |
| `GROQ_API_KEY` | Recommended | Create at https://console.groq.com/keys. Without it, deterministic rules work and AI chat reports unavailable state cleanly. |
| `GROQ_MODEL` | Yes | Default: `llama-3.3-70b-versatile`. |
| `GROQ_TIMEOUT_SECONDS` | Optional | Default 20. |
| `ADMIN_EMAILS` | Recommended | Comma-separated e-mails that become administrators on registration (approve Rule Studio drafts, upload regulations). |
| `EMBEDDING_PROVIDER` | Yes | `huggingface`, `openai`, `jina`, `ollama`, or `local_hash` (deterministic offline fallback). |
| `EMBEDDING_API_KEY` | Optional | Required if `EMBEDDING_PROVIDER` is `huggingface`, `openai`, or `jina`. |
| `UPLOAD_DIR` / `REPORT_DIR` | Yes | On Render, mount a persistent disk at `/var/data` and set `/var/data/uploads` and `/var/data/generated_reports` (configured in `render.yaml`). |

### Frontend (Vercel)

| Variable | Required | Example |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | Yes | `https://rera-auditor-ai-backend.onrender.com` |
| `NEXT_PUBLIC_MAP_STYLE_URL` | Yes | `https://demotiles.maplibre.org/style.json` (or your MapTiler/OSM style URL) |
| `NEXT_PUBLIC_APP_NAME` | Yes | `RERA AUDITOR AI` |

---

## 2. Database Deployment & Backups (Aiven PostgreSQL)

1. Provision **Aiven for PostgreSQL** (PostgreSQL 16 or 17).
2. Enable `pgvector` if supported by your Aiven service plan:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
   When supported, RERA AUDITOR AI automatically creates `regulation_chunks.embedding_pgvector vector(384)` with an HNSW cosine index (`vector_cosine_ops`) and runs native pgvector `<=>` similarity queries. Otherwise it cleanly uses PostgreSQL `JSONB` vector fallback.
3. Run schema migrations:
   ```bash
   cd backend
   alembic upgrade head
   ```
4. **Backups**:
   - Aiven automatically manages daily snapshots & point-in-time recovery (PITR).
   - Manual logical backup:
     ```bash
     pg_dump "$DATABASE_URL" -Fc -f rera_auditor_backup.dump
     ```
   - Restore:
     ```bash
     pg_restore -d "$DATABASE_URL" --clean --if-exists rera_auditor_backup.dump
     ```

---

## 3. Backend Deployment (Render)

1. Use the repository-root `render.yaml` Blueprint or create a Render Python Web Service with Root Directory `backend`.
2. Attach a **Persistent Disk** (`/var/data`, 5 GB+) so uploaded DXF/PDF/IFC drawings and generated PDF/DOCX/XLSX reports survive deploys/restarts (or configure external S3-compatible storage).
3. **Health Check Path**: `/health` (verifies database connectivity, pgvector detection, and Groq configuration status).

---

## 4. Frontend Deployment (Vercel)

1. Import the GitHub repository into **Vercel** with Root Directory `frontend`.
2. `frontend/vercel.json` configures Next.js App Router build settings.
3. Set the `NEXT_PUBLIC_*` environment variables and deploy.

---

## 5. Uptime Monitoring (UptimeRobot)

1. Monitor 1 (Frontend): `https://<your-vercel-domain>` — HTTP 200.
2. Monitor 2 (Backend Health): `https://<your-render-domain>/health` — Keyword check `"database_connected":true`.

---

## Upgrading an existing deployment to the India-wide / evaluation release

1. Back up the database (Aiven: create a backup or fork first).
2. Deploy the backend and run `alembic upgrade head`. Migration `ca0e479308c4` adds location columns, rule
   provenance columns, `not_applicable_count`, `include_unverified_rules` and the three `evaluation_*` tables.
   It backfills `state_code` for existing Maharashtra and Karnataka projects and rules. It is reversible with
   `alembic downgrade -1`.
3. On first start, the seeder relabels system-seeded rules that were wrongly marked VERIFIED as NEEDS REVIEW.
   Rules edited by a human reviewer are not touched.
4. Optionally set `RATE_LIMIT_PER_MINUTE` / `RATE_LIMIT_AUTH_PER_MINUTE`. The limiter is per instance; with
   several Render instances, add limits at the proxy as well.
5. The synthetic benchmark files ship inside the backend image (`backend/app/evaluation/benchmarks/`);
   nothing else is needed for the **Add sample datasets** button.

## Upgrading to the final-enhancement release (migration `2b9c7d9a9783`)

1. Back up the database first (`pg_dump "$DATABASE_URL" -Fc -f before_2b9c7d9a9783.dump`).
2. Deploy and run `alembic upgrade head`. The migration adds `expert_reviews`, `detected_objects.original_prediction`,
   rule and regulation amendment/source-version columns, label verification on dataset versions and
   `evaluation_runs.is_held_out_test`. It only adds columns and a table; `alembic downgrade -1` removes them.
3. On start, the seeder bumps the eight context-dependent Maharashtra/Karnataka rules to version 1.1 (new
   `context_dependent` applicability, `rule_versions` row recorded). Rules a person has taken over are not touched.
   Existing projects will see NEEDS REVIEW instead of PASS/FAIL for those rules until a reviewer confirms the threshold.
4. Drawings parsed before this release keep their stored parameters. Earlier releases marked automatically extracted
   values of calibrated drawings as verified; re-upload or re-parse those drawings to clear that flag.

## File storage and backups

- Uploaded drawings and reports live under `UPLOAD_DIR` / `REPORT_DIR` (a Render persistent disk in `render.yaml`).
  Back them up with the disk snapshot feature or by syncing `/var/data` to object storage (`OBJECT_STORAGE_*` settings).
- Database: managed backups at the provider plus a logical dump before every migration, as above.
- `.env` files are never committed; `.gitignore` excludes them and the distribution ZIP is built with `git archive`.
