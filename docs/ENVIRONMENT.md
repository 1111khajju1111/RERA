# Environment variables

## Backend (`backend/.env`, see `.env.example`)

| Variable | Default | Notes |
|---|---|---|
| `APP_ENV` | `development` | `production` blocks start-up when the secrets below are weak |
| `APP_SECRET_KEY`, `JWT_SECRET_KEY`, `INTERNAL_API_SECRET` | dev placeholders | ≥ 32 random characters each in production |
| `DATABASE_URL` | local PostgreSQL | `postgres://` and `postgresql://` are normalised to psycopg 3 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 60 | JWT lifetime |
| `CORS_ORIGINS` | localhost:3000 | comma-separated, no trailing slash |
| `UPLOAD_DIR`, `REPORT_DIR`, `MAX_UPLOAD_SIZE_MB` | `./uploads`, `./generated_reports`, 50 | the size limit also applies to evaluation datasets |
| `RATE_LIMIT_ENABLED` | `true` | per-IP, in-process limiter |
| `RATE_LIMIT_PER_MINUTE` | 120 | all API routes except `/health` |
| `RATE_LIMIT_AUTH_PER_MINUTE` | 10 | login, register, password reset |
| `GROQ_API_KEY`, `GROQ_MODEL` | empty, `llama-3.3-70b-versatile` | without a key the assistant reports an unavailable state; rules still work |
| `GROQ_TIMEOUT_SECONDS` | 20 | per-request timeout for Groq calls (one retry); on time-out the assistant reports that the AI is unavailable |
| `ADMIN_EMAILS` | empty | comma-separated; an account registered with one of these e-mails is an administrator (approves Rule Studio drafts, uploads regulations) |
| `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_MODEL` | `groq`, empty, empty | the AI converter in Rule Studio and the LLM baselines; `openai_compatible` points at any OpenAI-style endpoint. Without them the rule-based converter still works |
| `EMBEDDING_PROVIDER`, `EMBEDDING_API_KEY`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSION`, `EMBEDDING_API_URL` | `local_hash`, …, 384 | `local_hash` is a deterministic offline fallback |
| `GEOCODING_PROVIDER`, `MAP_PROVIDER_API_KEY`, `GEOCODING_USER_AGENT` | `nominatim` | GIS needs outbound internet |
| `OBJECT_STORAGE_*` | empty | optional S3-compatible storage |

The test suite sets `RATE_LIMIT_ENABLED=false` and `ADMIN_EMAILS=admin_reviewer@example.com` in `tests/conftest.py`; the limiter has its own tests.

## Frontend (`frontend/.env.local`)

| Variable | Example |
|---|---|
| `NEXT_PUBLIC_API_URL` | `http://127.0.0.1:8000` |
| `NEXT_PUBLIC_MAP_STYLE_URL` | MapLibre style URL |
| `NEXT_PUBLIC_APP_NAME` | `RERA AUDITOR AI` |

No secret belongs in a `NEXT_PUBLIC_` variable: everything with that prefix is shipped to the browser.

For E2E tests only: `PW_CHROME_PATH` points Playwright at a system Chrome.
