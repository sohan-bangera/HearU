import asyncio
import logging
import assemblyai as aai
import os
import re
import unicodedata
from dotenv import load_dotenv

load_dotenv()

aai.settings.api_key = os.getenv("ASSEMBLYAI_KEY")

logger = logging.getLogger(__name__)
_BLOCKED_TERMS = tuple(
    term.strip()
    for term in os.getenv("BLOCKED_TERMS", "").split(",")
    if term.strip()
)


def _normalize_text(value: str) -> str:
    folded = unicodedata.normalize("NFKD", value).casefold()
    ascii_text = "".join(char for char in folded if not unicodedata.combining(char))
    return re.sub(r"[^\w]+", " ", ascii_text).strip()


class ModerationUnavailable(Exception):
    """The provider did not return a usable safety decision."""


def is_safe(transcript: aai.Transcript) -> bool:
    if transcript.status != aai.TranscriptStatus.completed:
        raise ModerationUnavailable("Transcription incomplete")

    safety = transcript.content_safety
    if safety is None or safety.status != "success" or safety.results is None:
        raise ModerationUnavailable("Missing safety results")

    # A successful empty list means no labels were detected.
    flagged = any(
        label.confidence > 0.7
        for result in safety.results
        for label in result.labels
    )
    if flagged:
        return False

    normalized_transcript = f" {_normalize_text(transcript.text or '')} "
    blocked_terms = (_normalize_text(term) for term in _BLOCKED_TERMS)
    return not any(
        f" {term} " in normalized_transcript
        for term in blocked_terms
        if term
    )


async def check_audio(audio_url: str) -> bool:
    try:
        transcript = await asyncio.to_thread(_transcribe_audio, audio_url)
        return is_safe(transcript)
    except ModerationUnavailable as exc:
        logger.warning("Moderation unavailable: %s", exc)
        raise
    except Exception as exc:
        # Provider exceptions can include private recording URLs.
        logger.error("Moderation failed: %s", type(exc).__name__)
        raise ModerationUnavailable from exc


def _transcribe_audio(audio_url: str):
    config = aai.TranscriptionConfig(content_safety=True)
    return aai.Transcriber().transcribe(audio_url, config)
