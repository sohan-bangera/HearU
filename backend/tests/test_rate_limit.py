import asyncio
import hashlib
import hmac
import os
from unittest import TestCase
from unittest.mock import patch

from fastapi import HTTPException
from starlette.requests import Request

from app.rate_limit import enforce_limit, reset_memory_limits


def make_request(ip="203.0.113.7"):
    return Request({
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/audio/upload",
        "raw_path": b"/audio/upload",
        "query_string": b"",
        "headers": [],
        "client": (ip, 1234),
        "server": ("api", 8000),
    })


class RateLimitTests(TestCase):
    def setUp(self):
        reset_memory_limits()

    def test_limit_returns_retry_after(self):
        async def run():
            for _ in range(2):
                await enforce_limit(
                    make_request(), scope="test", session_token="session-token-123",
                    limit=2, window_seconds=60,
                )
            with self.assertRaises(HTTPException) as error:
                await enforce_limit(
                    make_request(), scope="test", session_token="session-token-123",
                    limit=2, window_seconds=60,
                )
            self.assertEqual(error.exception.status_code, 429)
            self.assertIn("Retry-After", error.exception.headers)

        asyncio.run(run())

    def test_valid_signed_forwarded_fingerprint_is_used(self):
        secret = "unit-test-secret"
        fingerprint = hmac.new(secret.encode(), b"client-ip", hashlib.sha256).hexdigest()
        signature = hmac.new(secret.encode(), fingerprint.encode(), hashlib.sha256).hexdigest()
        request = Request({
            "type": "http", "http_version": "1.1", "method": "POST",
            "scheme": "http", "path": "/", "raw_path": b"/",
            "query_string": b"", "client": ("proxy", 1), "server": ("api", 8000),
            "headers": [
                (b"x-hearu-client", fingerprint.encode()),
                (b"x-hearu-client-signature", signature.encode()),
            ],
        })

        async def run():
            with patch.dict(os.environ, {"RATE_LIMIT_SECRET": secret}):
                await enforce_limit(
                    request, scope="signed-test", session_token="session-token-123",
                    limit=1, window_seconds=60,
                )

        asyncio.run(run())
