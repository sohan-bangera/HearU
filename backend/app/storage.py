"""Supabase Storage helpers. The bucket must be configured as private in Supabase."""

import os
from urllib.parse import unquote, urljoin, urlparse

from dotenv import load_dotenv
from sqlalchemy import column, table, tuple_
from sqlmodel import Session, select
from supabase import create_client

from app.models import Audio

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


def available_audio(db: Session, candidates: list[Audio]) -> list[Audio]:
    """Match approved candidates against Supabase metadata without fetching audio."""
    def storage_key(ref: str) -> tuple[str, str]:
        legacy = legacy_public_key(ref)
        return (LEGACY_BUCKET, legacy) if legacy else (BUCKET, ref)

    objects = table("objects", column("bucket_id"), column("name"), schema="storage")
    keys = {storage_key(audio.audio_url) for audio in candidates}
    if not keys:
        return []
    pair = tuple_(objects.c.bucket_id, objects.c.name)
    existing = set(db.exec(
        select(objects.c.bucket_id, objects.c.name).where(pair.in_(keys))
    ).all())
    return [audio for audio in candidates if storage_key(audio.audio_url) in existing]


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
