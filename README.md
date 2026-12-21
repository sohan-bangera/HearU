# HearU

HearU is an anonymous voice recording and listening app built with Reflex, FastAPI, Supabase, AssemblyAI, and Redis.

## Run locally

1. Copy `.env.local.example` to `.env` and fill the Supabase database, storage, and AssemblyAI credentials. Keep `.env` private.
2. Create a **private** Supabase Storage bucket named `audio-private`. The existing public `audio` bucket is treated as the legacy source bucket.
3. Install FFmpeg (the `ffprobe` executable must be on `PATH`).
4. In separate terminals:

```sh
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

```sh
cd frontend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
reflex run
```

Development uses an in-process rate limiter if `REDIS_URL` is unset. That fallback is only suitable for a single development process.

For direct local virtual-environment runs, use `API_URL=http://localhost:8000`. No Redis account is required for local development.

## Production deployment with Docker Compose

This repository includes a self-hosted Compose setup with Caddy TLS, Reflex, FastAPI, and Redis. Supabase PostgreSQL and Storage and AssemblyAI remain external services.

1. Point your domain's DNS A/AAAA records to the Docker host.
2. Create a private Supabase bucket named `audio-private`; keep the old `audio` bucket until migration is complete.
3. Copy `.env.example` to `.env`. Set the real database URL, Supabase **server-only service role key**, AssemblyAI key, domain, origins, and unique random secrets. Example secrets:

```sh
openssl rand -hex 32
```

Use separate values for `RATE_LIMIT_SECRET`, `REFLEX_SECRET_KEY`, and `REDIS_PASSWORD`. The Compose file injects a password into Redis and configures the API to require Redis in production. Never put server secrets in frontend code or commit `.env`.

4. Migrate current approved audio before changing the old bucket's visibility:

```sh
cd backend
python scripts/migrate_audio_storage.py
python scripts/migrate_audio_storage.py --apply
```

The first command reports how many legacy public URLs were found without modifying anything. The second copies those objects to the private bucket and replaces database URLs with private object keys. Verify playback after migration. Only then, if you want to remove the old public copies, rerun with `--apply --remove-public-source`; this permanently removes those source objects.

5. Audit existing approved recordings. The default is read-only, but it does call AssemblyAI and can incur transcription usage:

```sh
python scripts/audit_moderation.py
python scripts/audit_moderation.py --apply
```

The second command unpublishes and deletes recordings the current moderation policy flags. Review the dry-run report first. Provider failures are reported as unavailable and left unchanged.

6. Start the app from the repository root:

```sh
docker compose up --build -d
docker compose logs -f api web proxy
```

Caddy obtains and renews HTTPS certificates. Microphone access in Brave/Safari requires HTTPS (or localhost during development). Keep PostgreSQL, Redis, and FastAPI ports private; only expose ports 80/443. Back up Supabase and Redis persistent state according to your retention needs.

### Production environment

The key settings are documented in `.env.example`:

- `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_KEY`, `ASSEMBLYAI_KEY`
- `SUPABASE_BUCKET=audio-private`, `SUPABASE_LEGACY_BUCKET=audio`
- `REDIS_PASSWORD`, `RATE_LIMIT_SECRET`
- `APP_DOMAIN`, `ALLOWED_ORIGINS`, `REFLEX_API_URL`, `REFLEX_DEPLOY_URL`
- `REFLEX_SECRET_KEY` (keep stable across restarts)
- `BLOCKED_TERMS` (optional comma-separated, operator-curated transcript terms)
- `SUPPORT_EMAIL` (displayed on the privacy page)

The Reflex container calls FastAPI over the private Compose network using `API_URL=http://api:8000`. Caddy forwards Reflex WebSocket/backend paths to port 8001. The backend trusts forwarded client identity only when it carries an HMAC made by the Reflex server using the shared `RATE_LIMIT_SECRET`; only HMAC fingerprints, not raw client addresses, are used as Redis keys.

## Safeguards implemented

- Audio must have a valid WebM or MP4 container, an audio-only stream, a probed duration of 1–61 seconds, and a size no greater than 5 MB. Install FFmpeg/ffprobe in every backend deployment.
- Upload limits: 5 per 10 minutes and 20 per day per anonymous session and client fingerprint.
- Listening, heard-marker, and stats limits: 60, 60, and 30 requests per minute respectively.
- New audio is stored in a private bucket. AssemblyAI receives a short-lived signed URL; listeners receive a short-lived signed URL only for approved voices.
- Failed moderation is not approved. Rejected audio is removed from storage.
- Transcript block terms are optional and must be chosen and maintained by the operator; content-safety labels remain enabled regardless.
- Database SQL echo is disabled in production. CORS origins and external service credentials are environment-configured.

## Privacy and guidelines

The app serves `/privacy` and `/guidelines`. The privacy page describes the current beta behavior and is not legal advice. Review it for your service providers, retention decisions, and jurisdiction before inviting the public. Set `SUPPORT_EMAIL` before launch so users have a real contact for removal requests.

## Automated tests

Backend tests use Python's standard `unittest` runner:

```sh
cd backend
python -m unittest discover -s tests
```

They cover moderation outcomes and failures, container/duration validation, and rate-limit behavior. For manual browser checks, test microphone permissions and record/playback on current Safari, Brave, Chrome, and mobile Safari over HTTPS; also try clean and flagged recordings, rate limiting, and an empty listen category.
