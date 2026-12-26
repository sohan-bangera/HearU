from fastapi import APIRouter, Depends, Header, Request
from sqlmodel import Session, select
from app.database import get_session
from app.models import Audio, unheard_audio
from app.rate_limit import enforce_limit
from app.storage import available_audio

router = APIRouter()

@router.get("/stats")
async def get_stats(
    request: Request, db: Session = Depends(get_session),
    listener: str | None = Header(None, alias="X-HearU-Listener", min_length=20, max_length=128),
):
    await enforce_limit(
        request, scope="stats", session_token=listener or "", limit=30, window_seconds=60
    )
    query = unheard_audio(listener) if listener else select(Audio).where(Audio.is_approved == True)
    count = len(available_audio(db, list(db.exec(query).all())))
    return {"unheard_voices": count} if listener else {"total_voices": count}
