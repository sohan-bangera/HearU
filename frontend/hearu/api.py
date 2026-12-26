import httpx
import hashlib
import hmac
import os
from dotenv import load_dotenv

load_dotenv()

API_URL = os.getenv("API_URL", "http://localhost:8000")
RATE_LIMIT_SECRET = os.getenv("RATE_LIMIT_SECRET", "local-development-only").encode()


def _client_headers(client_ip: str = "") -> dict[str, str]:
    if not client_ip:
        return {}
    fingerprint = hmac.new(
        RATE_LIMIT_SECRET, client_ip.encode(), hashlib.sha256
    ).hexdigest()
    signature = hmac.new(
        RATE_LIMIT_SECRET, fingerprint.encode(), hashlib.sha256
    ).hexdigest()
    return {
        "X-HearU-Client": fingerprint,
        "X-HearU-Client-Signature": signature,
    }

async def get_stats(session_token: str, client_ip: str = "") -> dict:
    async with httpx.AsyncClient() as client:
        headers = {**_client_headers(client_ip), "X-HearU-Listener": session_token}
        response = await client.get(f"{API_URL}/stats", headers=headers)
        response.raise_for_status()
        return response.json()
    
async def get_random_audio(
    category: str,
    session_token: str,
    exclude: list[str] | None = None,
    client_ip: str = "",
) -> dict | None:
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{API_URL}/audio/random",
            params={
                "category": category,
                "session_token": session_token,
                "exclude": exclude or [],
            },
            headers=_client_headers(client_ip),
        )
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response.json()
    

async def mark_heard(audio_id: str, session_token: str, client_ip: str = "") -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{API_URL}/audio/mark-heard",
            json={"audio_id": audio_id, "session_token": session_token},
            headers=_client_headers(client_ip),
        )
        response.raise_for_status()
        return response.json()
    
async def upload_audio(
    audio_bytes: bytes, category: str, session_token: str, client_ip: str = ""
) -> dict:
    # Detect the actual container instead of relying on the browser's claimed MIME type.
    if audio_bytes[:4] == b"RIFF" and audio_bytes[8:12] == b"WAVE":
        extension, content_type = "wav", "audio/wav"
    elif audio_bytes[4:8] == b"ftyp":
        extension, content_type = "mp4", "audio/mp4"
    else:
        extension, content_type = "webm", "audio/webm"
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            f"{API_URL}/audio/upload",
            files={"audio": (f"recording.{extension}", audio_bytes, content_type)},
            data={"category":category, "session_token":session_token},
            headers=_client_headers(client_ip),
        )
        response.raise_for_status()
        return response.json()
