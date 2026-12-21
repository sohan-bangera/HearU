# HearU — Session Handoff

> Prepared 2026-12-18 from repository inspection and prior conversation. This file is a handoff, not a deployment approval. Facts below are labeled **Verified**, **Conversation context**, or **Needs verification** where that distinction matters. No secret values are included.

## 1. Project Overview

**Verified:** HearU is an anonymous voice-recording and listening web app. A visitor can record a short voice message in one of five categories—Confession, Rant, Story, Advice, Random—and listen to approved recordings, mark them heard, or skip them. It has home, record, listen, privacy, and guidelines pages. The design aims for a restrained dark voice-community experience.

The backend validates audio, stores it in Supabase Storage, applies AssemblyAI transcript/content-safety moderation, and persists audio and heard markers in SQL. Sessions are anonymous UUID tokens; there is no account/authentication flow evident in the inspected implementation.

**User’s current product goal (conversation context):** publish a working, resume-accessible demo for occasional visitors—not a high-traffic commercial service. Reliability matters, but free-tier sleep/pausing and possible provider usage charges matter too. The user has mentioned Vercel as the desired end goal, but has not yet confirmed a final hosting architecture or asked to begin deployment.

## 2. Technology Stack

**Verified from files:**

- Python 3.12 containers.
- Frontend: Reflex `0.9.5.post2`, Python UI/state code, generated React frontend, Tailwind v4/Sitemap plugins, custom CSS and browser JavaScript.
- API: FastAPI + Uvicorn, SQLModel/SQLAlchemy, PostgreSQL driver `psycopg2-binary`.
- Data: PostgreSQL (README describes Supabase PostgreSQL); Supabase Storage client for audio objects.
- Moderation: AssemblyAI SDK with transcription content-safety labels and optional operator-curated transcript blocked terms.
- Rate limiting: Redis (`redis` Python dependency), with process-local memory fallback for development.
- Audio inspection: FFmpeg/`ffprobe` (installed in the backend Docker image; expected on PATH for local backend runs).
- Local/self-host deployment: Docker Compose services `redis`, `api`, `web`, `proxy`; Caddy reverse proxy/TLS.
- CI: GitHub Actions backend unittest discovery and Reflex frontend export.

Key pinned dependencies are in [backend/requirements.txt](./backend/requirements.txt) and [frontend/requirements.txt](./frontend/requirements.txt). The repository’s compose setup is a self-hosted multi-container setup; it does not itself deploy the app to Vercel.

## 3. Project Architecture

```text
.
├── README.md                       setup, safeguards, Compose deployment, manual checks
├── compose.yaml                    Redis + FastAPI + Reflex + Caddy deployment
├── Caddyfile                       HTTPS host routing; Reflex event paths to port 8001
├── .env.example                    production Compose variable template (no actual secrets)
├── .env.local.example              local development variable template
├── .github/workflows/ci.yml        backend tests and Reflex export CI
├── backend/
│   ├── app/main.py                 FastAPI app, startup/lifespan, CORS, health route
│   ├── app/database.py             DATABASE_URL engine, SQLModel table creation/session
│   ├── app/models.py               Audio and HeardAudio database models/request model
│   ├── app/routes/audio.py         upload, random listening, heard-marker routes
│   ├── app/routes/stats.py         public voice stats route
│   ├── app/audio_validation.py     audio container/stream/size/duration checks via ffprobe
│   ├── app/moderation.py           AssemblyAI transcription/content-safety decision
│   ├── app/storage.py              Supabase object upload and signed URL helpers
│   ├── app/rate_limit.py           Redis-backed anonymous rate limits + dev memory fallback
│   ├── scripts/                    legacy storage migration and moderation audit utilities
│   └── tests/                      unittest coverage for validation, moderation, rate limiting
├── frontend/
│   ├── rxconfig.py                 Reflex app and public URL/port configuration
│   ├── hearu/hearu.py              app styling and route registration
│   ├── hearu/state.py              session, record/listen/stat state and event handlers
│   ├── hearu/api.py                server-side HTTP calls from Reflex to FastAPI
│   ├── hearu/pages/                home, record, listen, privacy/guidelines page components
│   └── assets/                     room JS/CSS, audio worklet, favicon, image assets
├── hearu-redesign-preview.html     standalone design preview; not a deployed app page
└── SESSION_HANDOFF.md              this handoff
```

The browser UI is served by Reflex. Reflex state/event handling runs on the Reflex backend (port 8001 in the repository’s defaults); it calls the FastAPI service (port 8000) over `API_URL`. FastAPI stores metadata in PostgreSQL and audio in Supabase Storage. AssemblyAI gets a signed URL to evaluate uploaded audio. Redis is used for limits in production.

**Implementation detail worth revisiting:** current recording state returns audio as a base64 string through a Reflex script callback, then sends it to FastAPI as multipart from server-side Python. The audio validator allows up to 5 MB, while the previously inspected Reflex WebSocket handshake advertised a 1 MB max payload. This could prevent larger recordings reaching the API; it has not been proven by a successful/failing upload test in this handoff.

## 4. Current Implementation Status

### Completed in repository (verified by source inspection)

- Main, record, listen, privacy, and guidelines routes exist.
- Anonymous session token, category selection, record submission flow, random audio retrieval, skip, and heard-marker state exist.
- Browser capture/audio helpers and CSS are present; code accommodates WebM/MP4 capture and provides a playback/capture worklet fallback.
- FastAPI routes, SQLModel entities, database startup, health check, CORS config, audio validation, AssemblyAI moderation, Supabase storage/signed URLs, and rate limiting are implemented.
- Dockerfiles, Compose, Caddyfile, environment templates, README deployment steps, and CI workflow exist.
- Tests exist for audio validation, moderation, and rate limiting.

### Partially complete / not deployment-ready without verification

- Supabase PostgreSQL schema is described by the code/README and a user screenshot previously showed `audio` and `heardaudio` tables in the Supabase public schema. Exact schema compatibility with current SQLModel models, row contents, and migration status are unverified.
- README requires a **private** `audio-private` Storage bucket and treats `audio` as a legacy public source bucket. Bucket existence/settings and playback with signed URLs have not been confirmed.
- Moderation is designed to fail closed when AssemblyAI returns no usable decision. Real credentials/provider behavior and bad/good audio outcomes have not been tested during this handoff.
- User’s `backend/.env` was inspected without printing values: its `DATABASE_URL` uses SQLite, while root `.env.example` and `.env.local.example` use PostgreSQL URI placeholders. Supabase and AssemblyAI connection correctness is unverified. SQLite is inconsistent with the deployment/readme expectation and existing Supabase is not automatically populated from the local SQLite DB.
- The local frontend was previously brought up after moving Reflex URL/port config into `rxconfig.py`; the browser displayed a generic connection error at one point even though WebSocket/state events were seen in diagnostics. This browser state is historical; servers were subsequently stopped on the user’s request.
- Vercel adaptation has not been implemented. Existing Caddy/Compose topology is not a Vercel configuration.

### Pending

- Decide and prove a hosting layout suitable for Reflex’s persistent state/WebSockets, FastAPI uploads/moderation, Redis, Postgres, and Storage. Do not assume static frontend export alone is equivalent to the working Reflex app.
- Align the actual local/dev environment with the chosen database/provider; confirm schema and storage bucket without using production data carelessly.
- Test the end-to-end record → moderation (approved and rejected) → listen/signed URL flow over HTTPS in Brave/Safari/Chrome and mobile Safari.
- Resolve/measure the Reflex WebSocket recording payload concern and verify recording limits.
- Configure real host environment secrets, CORS origins, callback/public URLs, health checks, and operational behavior; then deploy only after the user settles the provider plan.
- Review privacy text, support email, provider disclosures, retention/deletion process, and moderation policy before inviting public users.

## 5. Conversation Context

- The user previously said they want a live site mainly to include on a resume; they do not expect high traffic and want the demo to work for people who visit it.
- The user repeatedly prefers one step at a time and asked the assistant to guide them as a trainer, with detailed steps when explaining manual setup.
- They stated Vercel as the desired end goal and asked whether Vercel UI + Supabase Postgres/Storage + AssemblyAI could work. They asked what to do with the Python backend and whether Redis could be implemented. The code now has Redis support, but the final hosting plan is still undecided.
- The user showed Supabase Dashboard screenshots: project HearU, branch `main` marked `PRODUCTION`, public schema visualizer showed tables named `audio` and `heardaudio`. They later selected the Supabase “Direct connection” URI screen. Do not assume credentials/connection were installed correctly from those screenshots.
- The assistant recommended a separate development database/project to avoid local tests modifying the production project. This remains good practice, but the user has not committed to provisioning a second project.
- The user earlier wanted distinct frontend/backend feature branches and was confused that changes had not appeared on GitHub. Do not imply changes are committed/pushed. This handoff request explicitly forbids switching branches or committing.
- User previously asked to stop backend/frontend servers; both were stopped. Do not assume a server is currently running.
- Current latest user objective is documentation handoff only. No application code, environment configuration, Git history, or branches should be changed as part of this task.

## 6. Technical Decisions

### Verified decisions encoded in code/docs

- The application’s intended relational database is PostgreSQL, with Supabase as the documented provider. `.env.example` and `.env.local.example` show PostgreSQL connection URI formats; the README says to fill Supabase database credentials. A legacy `backend/.env.example` still defaults to SQLite, and the inspected real `backend/.env` is SQLite; this inconsistency must be resolved deliberately.
- Audio should be private in the new `audio-private` bucket; backend supplies short-lived signed URLs for moderation and listening. A legacy public `audio` bucket is supported while migrating.
- Moderation should fail closed: unavailable/incomplete AssemblyAI decisions are not approval. Safety labels remain enabled; optional `BLOCKED_TERMS` lets the operator curate transcript matches.
- Production rate limiting requires Redis and a `RATE_LIMIT_SECRET`; in-memory fallback is explicitly development-only/single-process.
- Current upload limits: max 5 MB; duration minimum 1 second and nominal maximum 60 seconds (validator allows a one-second tolerance in source); five uploads per 10 minutes and 20/day; separate listen/heard/stats limits are documented in README.
- Current Compose/Caddy design expects a domain and TLS, keeps database/Redis/FastAPI private, and routes Reflex WebSocket/event endpoints to port 8001.

### Hosting recommendation status

Conversation suggested keeping a persistent Python/Reflex+FastAPI backend on a service that supports WebSockets, and using Vercel only for a separately deployed frontend if the UI can genuinely be separated from Reflex state/events. This is **a recommendation, not an implemented or user-approved final architecture**. The current frontend is a Reflex application, not an independent static SPA. Vercel’s current function/websocket/service capabilities and plan constraints should be checked against the actual app before choosing it. Do not promise that Vercel static hosting plus a Python API will work without an architectural change.

For this low-traffic resume use case, a free/small persistent-capable app host may be sufficient, but free services commonly sleep and Supabase free projects can pause; those delays affect “working demo” expectations. Confirm current pricing/limits from providers at decision time. Do not assume a 24/7 service on a free plan.

### Data migration caution

Creating SQLModel tables in Supabase is not equivalent to copying existing SQLite rows. Existing dashboard tables may have different types/names/casing or data. Inspect schema and take a backup before migrations or any cleanup. Storage migration/audit scripts have `--apply` modes that modify/delete data; their default modes should be reviewed first and they have not been run as part of this handoff.

## 7. UI/UX Requirements

- Keep the visual identity dark, quiet, and focused on voice rather than social profiles; current app background is `#11110F` with Inter-family typography and `room.css` custom styling.
- Preserve anonymous/no-account entry, clear category selection, obvious record/review/submit flow, and understandable success/flagged/error outcomes.
- Recording requires consent; browser must request microphone permission. Public microphone use requires HTTPS (localhost is an exception). Handle unsupported codec/permission/network errors clearly.
- Listen flow should distinguish category selection, loading, empty category, listening, and error; include skip and next/heard behavior.
- Privacy and community guidelines routes are part of the app. Review text for actual providers, retention, user removal contact, and jurisdiction; set `SUPPORT_EMAIL` before public launch.
- Browser compatibility is a real requirement: user previously reported recording worked in the VS Code preview but not Brave or Safari. Validate actual capture and upload separately on Brave/Safari after deployment, not only the local embedded browser.
- CSS includes reduced-motion handling and JS/CSS assets are room-specific; preserve accessible labels and keyboard/screen-reader semantics when changing UI.

## 8. Changes Made

### Changes made in earlier project work (conversation context; current versions verified selectively)

- Moderation, storage, audio validation, rate limiting, backend API, privacy/guideline UI, tests, Docker, Compose, Caddy, and README deployment/safeguard documentation were added or updated over earlier turns. Source files and README currently contain these features. Exact historical diff is not recoverable from this handoff because Git status could not run.
- During prior local startup debugging, `frontend/hearu/hearu.py` was adjusted to stop passing `api_url`/port parameters to `rx.App()`, and `frontend/rxconfig.py` was adjusted to carry Reflex URL/port settings. Current inspected source confirms URL/port config is in `rxconfig.py` and `hearu.py` uses `rx.App(stylesheets=..., style=...)`.
- Earlier local backend/frontend servers were launched for diagnostics and then stopped at the user’s request. No server was intentionally left running.

### Incidental workspace item to review

- `.vscode/tasks.json` is ignored by Git and contains a last task named `Run HearU frontend` with `command: "cd frontend && ./.venv/bin/reflex"` plus `args: ["run"]`. Conversation history indicates this task was appended during a failed task-creation attempt. It may be malformed/redundant and should be reviewed or removed later if the user wants cleanup. **Do not change it as part of the current handoff-only request.**

### This handoff task

- Only `SESSION_HANDOFF.md` is being created now. No application files are to be changed, no commit made, and no branch switched.
- No other file creation/deletion has been done in the present handoff task.

## 9. Known Issues

1. **Database configuration mismatch:** actual local `backend/.env` has SQLite `DATABASE_URL`; README/root environment templates expect Postgres. The Supabase project/database connection has not been verified. Secret values were not recorded.
2. **Supabase schema/storage uncertainty:** dashboard screenshot proves tables were visible, not that current models match them or that the private bucket exists/configured correctly.
3. **Vercel architecture unresolved:** current Compose/Caddy setup is not Vercel-ready by itself; Reflex uses server-side state and WebSockets. Need decide backend host and whether frontend can be split or should remain with Reflex.
4. **Recording transport limit risk:** up to 5 MB audio passes through Reflex state callback/base64, while prior WebSocket diagnostics showed a 1 MB max payload. May fail for larger clips; needs targeted end-to-end validation or upload-path redesign.
5. **Browser recorder compatibility:** Brave/Safari recording previously failed for user while VS Code preview worked. Source has codec fallback, but current public-browser behavior is not verified.
6. **Historical Reflex connection notice:** app once displayed “Connection Error” despite WebSocket/state events appearing in diagnostics. Servers later stopped; investigate only if it recurs.
7. **Local `ffprobe`:** prior shell lookup found no `ffprobe` on the local PATH. The backend container installs FFmpeg. Local audio validation will need FFmpeg/ffprobe installed.
8. **Git status unavailable:** `/usr/bin/git` fails because macOS reports invalid/missing active developer path for Command Line Tools. Exact uncommitted/clean status and normal recent log cannot currently be reported.
9. **Potential obsolete assets:** repository includes images and backup ZIPs; some image assets appeared unreferenced in an earlier search. No cleanup should happen without a fresh reference audit and user authorization.
10. **No live service verification:** credentials, assembly moderation, storage signing, Redis, database reads/writes, and end-to-end deployment have not been verified in this handoff.

## 10. Git Status

- **Current branch (verified by reading `.git/HEAD`):** `feat/hearu-frontend`.
- **Local branch refs observed:** `main`, plus refs under a `feat/` directory. The previous Git reflog records a checkout of `feat/hearu-backend`, a commit titled `Update audio moderation flow`, and then a checkout back to `main` and `feat/hearu-frontend`. This is local reflog evidence only; it does not prove what is currently pushed to GitHub.
- **Recent commit hash observed in reflog:** `648275e54fd71edeb4fc6c9fc2a3caaba5cf0063` (`Update audio moderation flow`). This was on the backend feature branch before moving away from it.
- **Working-tree status:** **unverified**. `git status --short --branch` failed before returning status because `/usr/bin/git` invokes an unavailable/broken Apple Command Line Tools path (`xcrun: invalid active developer path`). Do not claim the branch is clean or infer uncommitted changes from the index.
- **Commit/push during this handoff:** none. The user explicitly asked not to commit or switch branches.
- **Relevant historical user expectation:** separate frontend/backend feature branches were desired, and the user previously could not see commits on GitHub. Verify remotes/pushes once Git is repaired; do not claim remote branches exist based solely on local refs.

Suggested environment repair for a later session: install/reselect valid Xcode Command Line Tools (or a known-good Git binary), then run `git status --short --branch`, `git branch -vv`, `git log --oneline --decorate -10`, and inspect remotes before any commit/push.

## 11. Pending Tasks (Priority Order)

1. **Establish reliable Git inspection:** repair command-line tools, verify actual status, local branches, upstreams/remotes, and what reached GitHub. Do not push unless asked.
2. **Settle deployment architecture for the resume demo:** decide whether Vercel is mandatory for the UI, and choose a host for the live Reflex state server and FastAPI backend that supports persistent WebSockets and audio uploads. Include database, Redis, Storage, sleep/pausing, and cost tradeoffs. The current Compose+Caddy stack is self-host-only as written.
3. **Reconcile database environments:** determine the intended Supabase Postgres URI and pooler/direct-connection choice appropriate to selected host, configure local/dev separately from production, verify connectivity safely, and compare actual Supabase schema with SQLModel. Never expose credentials in chat/logs.
4. **Confirm Supabase Storage:** verify private `audio-private` bucket and access model; retain legacy `audio` until migration/playback has been confirmed. Do not run destructive `--apply`/source-removal flags without a reviewed plan/backup.
5. **Prove moderation/storage flow:** test short safe and policy-violating clips via the real API; confirm fail-closed outcomes, no public rejected audio, signed playback URLs, and behavior during provider errors. AssemblyAI usage may incur charges.
6. **Fix/validate recording pipeline:** exercise Safari and Brave over HTTPS, sizes at both ends of accepted duration, and retry/error paths. Resolve the possible WebSocket payload cap issue before calling the demo working.
7. **Prepare host config/deploy:** set server-only secrets in the host dashboard, production URLs/CORS, health checks, Redis policy, ffmpeg availability, and stable Reflex secret; deploy only after the hosting decision and user request.
8. **Public-demo readiness:** review privacy/guidelines, disclose AssemblyAI/Supabase processing, choose retention/removal behavior, set support email, and test fresh-user experience on desktop/mobile.
9. **Optional repo cleanup:** review `.vscode/tasks.json` stray task and unused assets/backup ZIPs; do not delete based on assumptions.

## 12. Exact Continuation Point

The most recent conversation discussion was about the user’s end goal: a small, working resume demo, not high traffic. Previous responses were discussing Vercel + Supabase + AssemblyAI and where to host Python/Reflex/FastAPI, but there is no final hosting decision and no deployment has happened.

**Next useful action:** explain a concise, accurate deployment recommendation for this exact codebase, distinguishing the current self-hosted Compose architecture from a possible Vercel split, then guide the user one step at a time. Before changing code/config or deploying, repair Git inspection and establish the selected host layout. A sensible first technical check after the user agrees is the development/production database target and safe Supabase connection/schema verification; do not silently point local work at production or claim the connection works.

## 13. Development Guidelines

- Treat this as a real anonymous-content service: keep uploads private until moderation passes; fail closed if moderation is unavailable; do not log recording URLs, transcripts, raw IPs, or secrets.
- Keep all secrets server-side. Never copy `.env` values into source, documentation, browser code, command output, or Git. Handoff contains no secrets.
- Preserve the privacy model: signed URLs, private storage, HMAC client fingerprints, and Redis production rate limits.
- Do not use Supabase service-role credentials in browser/frontend code. The README calls for server-only credentials.
- Database schema creation and SQLite-to-Postgres data transfer are distinct operations. Back up and compare schema before migration. Avoid manual production writes during debugging.
- Treat `audit_moderation.py --apply`, `migrate_audio_storage.py --apply`, and especially `--remove-public-source` as data-changing operations; preview/review before running.
- Keep the user’s stated cadence: one step at a time, trainer-like explanations when asked. They expect explicit distinction between what is implemented locally, committed, pushed, and deployed.
- Do not create/switch branches, commit, push, deploy, or modify production resources unless the user asks. For this handoff request, only create the handoff document.
- Do not claim that a browser UI is healthy merely because a local page is open; verify frontend, Reflex WebSocket, FastAPI, Postgres, Supabase Storage, and moderation separately.
- Do not delete assets/backup files without checking references and confirming intent.
- Current repository is macOS; use the project’s Python environments and avoid printing env files. `.vscode/` is ignored by Git.

## 14. Verification Status

- **Repository inspection performed:** file tree, README, Compose/Caddy, CI workflow, environment templates (not secret values), requirements, Dockerfiles, core frontend/backend source, `.git/HEAD`, and reflog.
- **Tests in this handoff:** none run, per task scope; no claim of passing tests is made.
- **Historical test status:** tests are present and CI is configured, but a successful current test run was not established in this handoff. Earlier editor diagnostics reportedly showed no Python problems after changes, which is not a substitute for tests.
- **Historical local health:** backend `/health` once returned `{"status":"ok"}` when the local backend was running against its then-configured SQLite database. This does not prove Supabase/Postgres connectivity or current service health.
- **Historical browser check:** Reflex page previously opened; a generic connection notice was observed while WebSocket/state events were also seen. Not a clean end-to-end verification.
- **Current servers:** stopped on user request in prior conversation; no current server status check was made for this document.
- **Current Git working tree:** unverified because Git status could not run due broken Command Line Tools path.
- **Current deployment:** none verified; no public deployment URL was established.
