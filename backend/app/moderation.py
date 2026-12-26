import asyncio
from io import BytesIO
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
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


_sentiment = SentimentIntensityAnalyzer()
_target = r"(?:you|everyone|everybody|they|he|she|all of you|(?:anyone|whoever|everyone)(?: who)? (?:hears?|listens? to) this(?: (?:audio|recording|voice|message))?)"
_harm = r"(?:dies?|suffers?|rots?|gets? hurt|(?:be|feel|become|stay|are|is) (?:depressed|miserable|worthless|unhappy))"
_harmful = re.compile(
    rf"\b(?:(?:i |we )?(?:hope|wish|want)(?: that)? {_target} (?:will |would |to |should |all )*{_harm}"
    rf"|{_target} (?:should|must|deserve(?:s)? to) (?:all )?{_harm}"
    r"|(?:i )?hope something (?:bad|awful|terrible) happens to you"
    r"|(?:nobody|no one) (?:loves|needs|wants|cares about) you"
    r"|you (?:don t|do not) deserve (?:to be happy|happiness|love|to live)"
    r"|you (?:are|re) (?:worthless|useless|a waste of space)"
    r"|(?:i|we) (?:will|ll|am going to|are going to) (?:kill|hurt) you"
    r"|(?:go |you should |you must )?(?:kill|hurt) yourself"
    r"|go die)\b"
)
_profanity = re.compile(r"\b(?:fuq|fuck(?:ing|ed|er)?|shit|ass ?hole|as hole)\b")


def _harmful_language(text: str) -> bool:
    for sentence in re.split(r"[.!?;\n]+", text):
        words = _normalize_text(sentence)
        if _profanity.search(words):
            return True
        # Evaluate each match separately: a protective statement must not
        # exempt a later harmful instruction in the same transcript.
        for match in _harmful.finditer(words):
            before = words[:match.start()].strip()
            if re.search(
                r"\b(?:(?:don t|do not|never)(?: want you to)?|should not|shouldn t"
                r"|not to|not true that|someone told me|they said)$", before
            ):
                continue
            return True
        # Sentiment alone cannot distinguish distress from abuse. Score only
        # the targeted insult, not surrounding positive or negative speech.
        for insult in re.finditer(r"\byou (?:are|re) (?:such a |a |so |really )*(?:loser|disgrace|failure|burden|pathetic|disgusting|trash)\b", words):
            if _sentiment.polarity_scores(insult.group())["compound"] <= -0.3:
                return True
    return False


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

    text = transcript.text or ""
    normalized = _normalize_text(text)
    if not normalized:
        raise ModerationUnavailable("Missing transcript text")
    if _harmful_language(text):
        return False
    normalized_transcript = f" {normalized} "
    blocked_terms = (_normalize_text(term) for term in _BLOCKED_TERMS)
    return not any(
        f" {term} " in normalized_transcript
        for term in blocked_terms
        if term
    )


async def check_audio(audio_url: str | bytes) -> bool:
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


def _transcribe_audio(audio_url: str | bytes):
    config = aai.TranscriptionConfig(content_safety=True)
    # Existing-recording audits pass a signed URL; new uploads stay in memory.
    source = BytesIO(audio_url) if isinstance(audio_url, bytes) else audio_url
    return aai.Transcriber().transcribe(source, config)
