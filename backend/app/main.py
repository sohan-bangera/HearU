from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.database import create_db_and_tables
from app.routes import audio, stats
from app import models
from app.rate_limit import initialize_rate_limiter, close_rate_limiter
from app.database import engine
from sqlalchemy import text
import os

# lifespan handles the startup and shutdown events
# Everything before yield runs when server starts
# Everything after yield runs when server shuts down
@asynccontextmanager
async def lifespan(app: FastAPI):
    await initialize_rate_limiter()
    create_db_and_tables()
    yield
    await close_rate_limiter()

app = FastAPI(title="HearU API", lifespan=lifespan)

allowed_origins = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],                     # Allow GET, POST, PUT, DELETE etc 
    allow_headers=["*"],                     # Allow all request headers
)

app.include_router(audio.router, prefix="/audio", tags=["audio"])
app.include_router(stats.router, tags=["stats"])

@app.get("/")
def root():
    return {"message":"HearU API is running"}


@app.get("/health")
def health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok"}
