from fastapi import APIRouter, Depends, Request
from sqlmodel import Session, select
from app.database import get_session
from app.models import Audio
from app.rate_limit import enforce_limit

router = APIRouter()

@router.get("/stats")
async def get_stats(request: Request, db: Session = Depends(get_session)):
    await enforce_limit(
        request, scope="stats", session_token="", limit=30, window_seconds=60
    )
    audios = db.exec(
        select(Audio).where(Audio.is_approved == True)
    ).all()
    return {"total_voices": len(audios)}
