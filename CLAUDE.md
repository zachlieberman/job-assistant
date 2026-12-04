# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository. The same rules live in [AGENTS.md](AGENTS.md). Apart from this introduction, the two files must match. When you change one, update the other in the same change. Neither file wins a conflict; reconcile both against the code.

## Commands

Postgres, the API, and the public frontend come from the Makefile, which uses `docker-compose.yml`. The database container is named `job-assistant-db`. Do not start a second Postgres with `docker run` under that name.

```bash
make up        # Postgres, waits until ready
make backend   # make up, then uvicorn on :8000
make frontend  # public app on :5173 (npm run dev)
make dev       # database, API, and public app together
make down
```

Install dependencies once:

```bash
# From backend/
pip install -r requirements.txt
pip install -r requirements-dev.txt   # pytest; or make install-dev

# From frontend/
npm install
npm run dev:tracker                   # job tracker app, runs on :5173 (stop the public app first, or pass --port)
```
The frontend builds as two separate single-page apps from one codebase — see Architecture below. `npm run build:public` and `npm run build:tracker` produce `dist/` and `dist-tracker/` respectively (the public build keeps the default `dist` name so the existing Vercel project needs no dashboard changes; plain `npm run build`/`npm run dev` are aliases for the public build, matching the previous defaults).

`build:public` also prerenders (client build, then `vite build --ssr`, then `scripts/prerender.mjs`) and **fetches portfolio content from the API at build time**, so it needs `VITE_API_URL` pointing at a reachable backend (e.g. `VITE_API_URL=http://localhost:8000 npm run build:public` with the backend running) and fails clearly if it is not. `npm run dev:public` is unaffected and renders client-side.

### Tests
```bash
make test            # backend pytest, then frontend vitest once
make test-frontend   # frontend only
```

### Database
Tables are created automatically on backend startup via `create_all`. There are no migrations.

**Any change to the database schema requires a full teardown and restart.** `make db-reset` runs `docker compose down -v` and starts a fresh database, which drops the `postgres_data` volume. Then restart the backend so `create_all` recreates the tables. Do not `docker rm` the container by hand: Compose keeps the volume, and a raw `docker run` collides with the Compose container name.

## Architecture

### Backend (`backend/`)
FastAPI app with async SQLAlchemy (asyncpg driver). All AI calls go through `app/services/llm.py` (`complete_json`), which `app/services/claude.py` uses for resume tailoring, cover letters, and interview prep. The provider is Anthropic, OpenAI, an OpenAI-compatible endpoint, or xAI. Defaults are `claude-haiku-5-5`, `gpt-4o-mini`, and `grok-4.3`. `AI_MODEL` overrides the default. Responses are JSON: fences are stripped and the object is parsed. The other routes talk to the database directly.

- `app/main.py` — lifespan runs `init_db()`, `seed_portfolio()`, `backfill_status_paths()`, `migrate_legacy_statuses()`, and `ensure_job_searches()`. CORS defaults to `http://localhost:5173`, reads `CORS_ORIGINS`, and allows this team's Vercel preview origins.
- `app/database.py` — async engine + `get_db` dependency
- `app/models.py` — `Profile`, `Resume`, `Application`, `JobSearch`, `PortfolioBio`, `PortfolioProject`, `PortfolioExperience`, `StatusEvent`, `ClickEvent`
- `app/schemas.py` — Pydantic models for portfolio content, profile, resumes, tailoring, cover letters, applications, and interview prep
- `app/routes/` — `auth` is public. `portfolio` reads are public; its writes use `require_auth`. `POST /events/click` is public. `GET /events/summary` requires the `X-Stats-Key` header (`STATS_API_KEY`) and a `date` query parameter. These routers require a login on every route: `profile`, `resumes`, `resume`, `cover_letter`, `applications`, `searches`, `interview`
- `app/services/llm.py` — `complete_json` for Anthropic, OpenAI-compatible chat, and xAI
- `app/services/claude.py` — `tailor_resume`, `generate_cover_letter`, `generate_interview_prep` (calls `llm.complete_json`)
- `app/services/resume_text.py` — PDF, DOCX, and Markdown text for `POST /resumes/extract`
- `prompts/` — `resume_tailor.txt`, `cover_letter.txt`, and `interview_prep.txt`, read once when `claude.py` is imported. Restart the backend after editing them.

Environment: `backend/.env` must set `DATABASE_URL`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`, and a key for the selected model provider. `AI_PROVIDER` is `anthropic`, `openai`, `openai-compat`, or `xai`. When it is unset, the first key found among `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, and `XAI_API_KEY` wins, so an existing Anthropic deploy keeps working. `AI_API_KEY` is a fallback key once `AI_PROVIDER` is set. `AI_BASE_URL` is required for `openai-compat`. Startup raises if that provider's key is missing. Anthropic is not required when another provider is configured. `DATABASE_URL` is read in `app/database.py` and normalized to the asyncpg scheme. `TOKEN_SIGNING_KEY` is optional; auth falls back to `ADMIN_PASSWORD`. `require_auth` protects the seven private routers and every portfolio write.

### Frontend (`frontend/src/`)
React 18 + TypeScript + Vite + Tailwind. React Router v6 for routing. Most API calls go through `api/client.ts` (Axios). The base URL is `VITE_API_URL`, otherwise `http://localhost:8000`. That module also exports the shared interfaces (`Application`, `ResumeTailorResponse`, `InterviewQuestion`, and others). Public click tracking is a separate `fetch` in `src/lib/trackClicks.ts` and uses the same base URL. No global state — each page manages its own with `useState`/`useEffect`.

The app is split into two independent builds that deploy to two separate URLs — a public portfolio (no login, no tracker code shipped) and a private, login-gated job tracker. They share `api/client.ts` and `pages/`, but have separate entry points, root components, shells, and Tailwind configs (`tailwind.public.config.js` and `tailwind.tracker.config.js`, chosen by mode in `vite.config.ts`) so neither bundle pulls in the other's code:

- `apps/public/index.html` + `src/main.public.tsx` + `src/App.public.tsx` — portfolio routes `/`, `/projects`, `/experience`, `/contact`, plus a catch-all `NotFound`. Uses `components/PublicNavbar.tsx` (the menu is `components/public/SiteMenu.tsx`). No auth, no tracker routes.
- `apps/tracker/index.html` + `src/main.tracker.tsx` + `src/App.tracker.tsx` — job tracker. `Login` is public. `Admin` (`/admin`) and every `/tracker/*` route are gated by `components/RequireAuth.tsx`. The shell is `components/TrackerShell.tsx` with `components/Sidebar.tsx`. There is no `TrackerNavbar`. Ships with `<meta name="robots" content="noindex, nofollow">`.
- `vite.config.ts` picks the root/output dir by `--mode` (`public` or `tracker`); vitest always runs against the shared `src/` root regardless of mode.
- Public prerendering: `src/entry-server.tsx` exports `render(url)` (React Router `StaticRouter` + react-helmet-async) and `scripts/prerender.mjs` writes `index.html`, `projects/`, `experience/`, `contact/` and `404.html` into `dist/`. Build-time data is seeded into the `useApiResource` cache (`src/lib/prerenderData.ts`; keys `bio`, `projects`, `experience` must match the pages) and embedded as JSON so `main.public.tsx` hydrates with identical data. Anything that renders differently on server and client (browser-only checks in initial state) breaks hydration; `src/test/hydration.test.tsx` guards this. Server-render tests use `// @vitest-environment node`.
- The resume is a static file, `frontend/apps/public/public/Zachary-Lieberman-Resume.pdf` (linked from the hero, closing block, Contact page and footer via `src/content/resume.ts`). It is a web copy with the phone number removed; replace the file to update it and keep personal contact details out of it.
- Skills, education and certifications on the Experience page live in `frontend/src/content/profile.ts`, not the admin panel and not the database. Edit that file and redeploy. A `make db-reset` is only for a database schema change. The same file feeds the home page's `alumniOf` and `knowsAbout` structured data.
- `sitemap.xml` is generated by `scripts/prerender.mjs` (content-hash based `lastmod`, see `scripts/sitemap.mjs`); do not add a static one to `apps/public/public/`. `vercel.json` sets a Content-Security-Policy for both apps, so a new external origin (script, API, font, image) must be added to it.
- `vercel.json` has no catch-all rewrite (unknown public URLs return the prerendered `404.html` with a 404). The tracker build copies its shell to `404.html` in `vite.config.ts` so its deep links still load.

Pages:

Public:
- `pages/Home`, `pages/Projects`, `pages/Experience`, `pages/Contact`, `pages/NotFound`

Tracker:
- `pages/Login` — unauthenticated
- `pages/Admin` — `/admin`, edit portfolio bio, projects, and experience
- `pages/Dashboard` — `/tracker`, stats cards and filterable application table
- `pages/NewApplication` — `/tracker/new`, save company, role, job description, location, and salary, then open the detail page
- `pages/ApplicationDetail` — `/tracker/applications/:id`, status, job description, one tailored resume, cover letter, notes, and delete. Tailor and cover letter run here from `AiActionsPanel`
- `pages/InterviewPrep` — `/tracker/interview/:id`, question-type checkboxes, `QuestionCard` list
- `pages/Journey` — `/tracker/journey`, application status path
- `pages/Profile` — `/tracker/profile`, saved resumes (paste or PDF/DOCX/Markdown upload) and profile links

Components agents usually touch: `PublicNavbar`, `SiteMenu`, `TrackerShell`, `Sidebar`, `RequireAuth`, `ApplicationTable`, `StatusBadge`, `DocSection`, `QuestionCard`. Saved resumes use `ResumeForm` on the profile page. `ResumeEditor` is not imported.

## Deployment
- Each frontend build deploys as its own Vercel project (same repo, different build command and output dir); backend + Postgres deploy to Railway. See [DEPLOYMENT.md](DEPLOYMENT.md).
- Because the public build bakes content into static HTML, admin content edits reach crawlers only after a redeploy of the public Vercel project (visitors see edits immediately via the runtime refresh).
- Backend reads `CORS_ORIGINS` (comma-separated) and normalizes `DATABASE_URL` to the asyncpg scheme — see `app/main.py` and `app/database.py`. It must list both the portfolio and tracker Vercel URLs.
- Frontend reads the API base URL from `VITE_API_URL` in `src/api/client.ts` and `src/lib/trackClicks.ts` — set it the same way on both Vercel projects. The local fallback is `http://localhost:8000`.

## Git Workflow
- All development work must be done on a feature branch — never push directly to `main`
- Open a PR for every change and merge via GitHub
- Branch, commit, and pull request names come from one canonical name, chosen before the branch is created.

  Canonical name: `<type>: <imperative summary>`

  - Pull request title: the canonical name, exactly.
  - Squash-merge commit: the same canonical name. GitHub adds the PR number.
  - Branch: `<type>/<slug>`. The slug is two to five kebab-case words taken from the summary. Every slug word must appear in the summary. Drop filler words such as "add" and "and". No tool name, hash, or ticket suffix.
  - The first commit uses the canonical name as its subject. Later commits keep the same `<type>:` and describe only their slice. Those slice subjects do not have to match the pull request title.
  - If the pull request grows into a different change, retitle it to a new canonical name of the same type. Rename the branch only when the type changes or the old slug no longer describes the work.

  Types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `perf`, `ci`.

  Example: branch `feat/resume-closing-contact`, commit and pull request `feat: add resume link and closing contact block`.

## Key Constraints
- Default models are the cheap ones: `claude-haiku-5-5`, `gpt-4o-mini`, or `grok-4.3`. Set `AI_MODEL` to override. Do not point the default at a flagship.
- Max tokens: 4000 for resume tailoring, 2000 for cover letters, 1500 for interview prep
- Model responses must be JSON. Prompts require it, and `llm.py` parses them with error handling.
- Application statuses: `applied`, `recruiter_screen`, `interview`, `final_interview`, `offer`, `accepted`, `declined`, `rejected`. `accepted` means Zach took the offer and `declined` means he turned it down. `offer` is not terminal. Old `phone_screen`/`technical` rows are renamed on startup by `migrate_legacy_statuses`.
