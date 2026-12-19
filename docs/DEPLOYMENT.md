# Deployment (production)

The live site runs as **one Docker service on Render** (free plan) with the database on **Neon** (free PostgreSQL).
FastAPI serves both the API (`/api/...`) and the built React app, so the site has one address and needs no CORS
setup and no `VITE_API_URL`.

```
Browser ──► Render web service (Dockerfile) ──► Neon PostgreSQL
            FastAPI: /api/*  +  frontend/dist (React)
```

## How it works

- `Dockerfile` builds `frontend/dist` with Node 22, then runs `python -m app.db.init_db` (safe to repeat) and
  `uvicorn` on Render's `$PORT`.
- `backend/app/web/frontend.py` serves the build: files from `dist/`, `index.html` for every other page address,
  JSON 404 for unknown `/api/...` addresses. Without a build (local development) nothing changes.
- `DATABASE_URL` may be given as `postgresql://...` or `postgres://...` (as Neon shows it); `config.py` adds the
  `+psycopg` driver.
- Every push to `main` redeploys automatically.

## Environment variables (Render → service → Environment)

| Key | Value |
|---|---|
| `DATABASE_URL` | Neon connection string (`postgresql://...neon.tech/neondb?sslmode=require...`). Secret: never commit it. |
| `APP_ENV` | `production` (hides `/docs`) |
| `ALLOWED_EMAIL_DOMAINS` | Optional. Email domains students can register with; default `kbtu.kz`, empty = any. Existing accounts can always sign in. |
| `APPLICATIONS_CLOSE_AT` | Optional. When registration, room type and questionnaire close; default `2026-12-19T23:59:00+05:00`. Set another date to move it, or an empty value to keep applications open. Sign-in and everything after matching keep working. |
| `VITE_GA_ID` | Optional. Google Analytics 4 Measurement ID `G-XXXXXXXXXX`, used at build time for DAU / MAU. |

## First-time data

Run from `backend/` on your computer with `DATABASE_URL` set to the Neon string (it overrides `backend/.env`):

```bash
python -m app.db.init_db
python -m app.db.create_manager --email manager@kbtu.kz --name "Housing Manager"
python -m app.db.rooms_seed
```

Do not run `demo_students` on production: analytics and the user count must come from real students.

## Free plan limits (checked December 2026)

- Render free web service: sleeps after 15 minutes without visits; the next visit wakes it in about a minute.
  750 free instance hours per month (enough for one service).
- Neon free: 1 GB storage, 100 CU-hours per month, the database sleeps after 5 minutes and wakes on the next query.
  Unlike Render's free PostgreSQL, it is not deleted after 30 days.

## Check

- `https://<service>.onrender.com/api/health` → `{"status":"ok"}`
- `https://<service>.onrender.com/api/health/db` → `{"status":"ok","database":"connected"}`
