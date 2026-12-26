import random
import uuid
import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from sqlmodel import Session, select

from app.audio_validation import (
    MAX_AUDIO_BYTES, AudioInspectorUnavailable, InvalidAudio, inspect_audio,
)
from app.database import get_session
from app.models import Audio, HeardAudio, MarkHeardRequest, unheard_audio
from app.moderation import ModerationUnavailable, check_audio
from app.rate_limit import enforce_limit
from app.storage import available_audio, delete_audio, signed_audio_url, upload_audio

router = APIRouter()
logger = logging.getLogger(__name__)
CATEGORIES = {"Confession", "Rant", "Story", "Advice", "Random"}


async def read_limited_upload(upload: UploadFile) -> bytes:
    parts: list[bytes] = []
    size = 0
    while chunk := await upload.read(64 * 1024):
        size += len(chunk)
        if size > MAX_AUDIO_BYTES:
            raise HTTPException(status_code=413, detail="Audio exceeds the 5 MB upload limit.")
        parts.append(chunk)
    return b"".join(parts)


async def best_effort_delete(audio_ref: str) -> None:
    try:
        delete_audio(audio_ref)
    except Exception:
        # Do not leak storage URLs or provider error data to API responses.
        import logging
        logging.getLogger(__name__).exception("Could not remove an audio object")


@router.post("/upload")
async def upload_audio_route(
    request: Request,
    audio: UploadFile = File(...),
    category: str = Form(..., min_length=1, max_length=32),
    session_token: str = Form(..., min_length=20, max_length=128),
    db: Session = Depends(get_session),
):
    await enforce_limit(
        request, scope="upload-10m", session_token=session_token, limit=5, window_seconds=600
    )
    await enforce_limit(
        request, scope="upload-day", session_token=session_token, limit=20, window_seconds=86400
    )
    if category not in CATEGORIES:
        raise HTTPException(status_code=422, detail="Choose a valid category.")
    try:
        audio_bytes = await read_limited_upload(audio)
        validated = inspect_audio(audio_bytes)
    except InvalidAudio as exc:
        detail = str(exc)
        logger.warning("Audio upload rejected during validation: %s", detail)
        code = 413 if "size limit" in detail or "exceed" in detail else 400
        raise HTTPException(status_code=code, detail=detail) from exc
    except AudioInspectorUnavailable as exc:
        logger.error("Audio validation unavailable: %s", exc)
        raise HTTPException(
            status_code=503, detail="Audio validation is temporarily unavailable."
        ) from exc
    finally:
        await audio.close()

    try:
        approved = await check_audio(audio_bytes)
    except ModerationUnavailable as exc:
        raise HTTPException(
            status_code=503, detail="Unable to check this recording. Please try again later."
        ) from exc
    if not approved:
        return {"status": "flagged", "message": "This recording could not be shared."}

    filename = f"{uuid.uuid4()}.{validated.extension}"
    audio_ref = ""
    try:
        audio_ref = upload_audio(audio_bytes, filename, validated.content_type)
        db.add(Audio(
            category=category, audio_url=audio_ref, duration=validated.duration,
            is_approved=True,
        ))
        db.commit()
    except Exception as exc:
        logger.error("Saving approved recording failed: %s", type(exc).__name__)
        db.rollback()
        if audio_ref:
            await best_effort_delete(audio_ref)
        raise HTTPException(
            status_code=503, detail="Upload could not be completed. Please try again later."
        ) from exc
    return {"status": "approved", "message": "Your voice has been heard!"}


@router.get("/random")
async def get_random_audio(
    request: Request,
    category: str = Query(min_length=1, max_length=32),
    session_token: str = Query(min_length=20, max_length=128),
    db: Session = Depends(get_session),
    exclude: list[str] = Query(default=[]),
):
    await enforce_limit(
        request, scope="random", session_token=session_token, limit=60, window_seconds=60
    )
    if category not in CATEGORIES:
        raise HTTPException(status_code=422, detail="Choose a valid category.")
    query = unheard_audio(session_token).where(Audio.category == category)
    if exclude:
        query = query.where(Audio.id.notin_(exclude))
    audios = available_audio(db, list(db.exec(query).all()))
    if not audios:
        raise HTTPException(status_code=404, detail="No more audio available")

    chosen = random.choice(audios)
    return {
        "audio_id": chosen.id,
        "audio_url": signed_audio_url(chosen.audio_url),
        "category": chosen.category,
        "duration": chosen.duration,
    }


@router.post("/mark-heard")
async def mark_heard(
    request: Request,
    payload: MarkHeardRequest,
    db: Session = Depends(get_session),
):
    await enforce_limit(
        request, scope="mark-heard", session_token=payload.session_token,
        limit=60, window_seconds=60,
    )
    if not db.get(Audio, payload.audio_id):
        raise HTTPException(status_code=404, detail="Voice not found.")
    existing = db.exec(select(HeardAudio.id).where(
        HeardAudio.session_token == payload.session_token,
        HeardAudio.audio_id == payload.audio_id,
    )).first()
    if existing is not None:
        return {"success": True}
    db.add(HeardAudio(session_token=payload.session_token, audio_id=payload.audio_id))
    db.commit()
    return {"success": True}
