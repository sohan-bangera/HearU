#!/bin/bash
set -eu
: "${REDIS_URL:?Configure external Redis}" "${RATE_LIMIT_SECRET:?Missing rate limit secret}"
cd /api
uvicorn app.main:app --host 127.0.0.1 --port 8000 &
cd /web
REFLEX_ENV_MODE=prod REFLEX_BACKEND_ONLY=true __REFLEX_SKIP_COMPILE=true \
  /opt/web/bin/python -m uvicorn hearu.hearu:app --factory --host 127.0.0.1 --port 8001 &
for port in 8000 8001; do
  until (echo > /dev/tcp/127.0.0.1/$port) 2>/dev/null; do
    if (( SECONDS >= 25 )); then echo "Service on $port failed to start" >&2; exit 1; fi
    sleep 0.1
  done
done
caddy run --config /deploy/Caddyfile --adapter caddyfile &
trap 'kill $(jobs -pr) 2>/dev/null || true' EXIT
wait -n
exit 1
