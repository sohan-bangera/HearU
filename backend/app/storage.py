"""Supabase Storage helpers. The bucket must be configured as private in Supabase."""

import os
from urllib.parse import unquote, urljoin, urlparse

from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
BUCKET = os.getenv("SUPABASE_BUCKET", "audio-private")
LEGACY_BUCKET = os.getenv("SUPABASE_LEGACY_BUCKET", "audio")
SIGNED_URL_SECONDS = int(os.getenv("SIGNED_URL_SECONDS", "300"))

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("SUPABASE_URL and SUPABASE_KEY are required")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


def upload_audio(file_bytes: bytes, filename: str, content_type: str) -> str:
    """Upload to private storage and return a storage key, never a public URL."""
    supabase.storage.from_(BUCKET).upload(
        path=filename,
        file=file_bytes,
        file_options={"content-type": content_type, "upsert": "false"},
    )
    return filename


def copy_audio_to_private(file_bytes: bytes, filename: str, content_type: str) -> str:
    """Copy an existing public object into the configured private bucket."""
    supabase.storage.from_(BUCKET).upload(
        path=filename,
        file=file_bytes,
        file_options={"content-type": content_type, "upsert": "true"},
    )
    return filename


def legacy_public_key(audio_ref: str) -> str | None:
    parsed = urlparse(audio_ref)
    marker = f"/storage/v1/object/public/{LEGACY_BUCKET}/"
    if marker not in parsed.path:
        return None
    return unquote(parsed.path.split(marker, 1)[1])


def signed_audio_url(audio_ref: str, expires_in: int = SIGNED_URL_SECONDS) -> str:
    """Sign a private object key; pass legacy absolute URLs through during migration."""
    if audio_ref.startswith(("https://", "http://")):
        return audio_ref
    response = supabase.storage.from_(BUCKET).create_signed_url(audio_ref, expires_in)
    signed = response.get("signedURL") or response.get("signedUrl")
    if not signed:
        raise RuntimeError("Supabase did not return a signed audio URL")
    if signed.startswith(("https://", "http://")):
        return signed
    return urljoin(SUPABASE_URL.rstrip("/") + "/", signed.lstrip("/"))


def delete_audio(audio_ref: str) -> None:
    """Delete an object key. Legacy public URLs are intentionally not mutated."""
    if audio_ref.startswith(("https://", "http://")):
        key = legacy_public_key(audio_ref)
        if key:
            supabase.storage.from_(LEGACY_BUCKET).remove([key])
        return
    supabase.storage.from_(BUCKET).remove([audio_ref])
