"""Validate audio from bytes and ffprobe metadata rather than client claims."""

import json
import math
import os
import subprocess
import tempfile
from dataclasses import dataclass


MAX_AUDIO_BYTES = int(os.getenv("MAX_AUDIO_SIZE_MB", "5")) * 1024 * 1024
MIN_AUDIO_SECONDS = float(os.getenv("MIN_AUDIO_SECONDS", "1"))
MAX_AUDIO_SECONDS = float(os.getenv("MAX_AUDIO_SECONDS", "60"))
FFPROBE_PATH = os.getenv("FFPROBE_PATH", "ffprobe")


class InvalidAudio(ValueError):
    pass


class AudioInspectorUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class ValidatedAudio:
    extension: str
    content_type: str
    duration: float


def _container(data: bytes) -> tuple[str, str]:
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm", "audio/webm"
    if len(data) >= 12 and data[4:8] == b"ftyp":
        return "mp4", "audio/mp4"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav", "audio/wav"
    raise InvalidAudio("Unsupported or malformed audio container")


def _streaming_duration(path: str) -> float:
    """MediaRecorder WebM can omit duration. Measure decoded audio instead."""
    # Bound probe output even for tiny packets. 60s of 2.5ms Opus uses 24k frames.
    limit = 30000
    result = subprocess.run(
        [
            FFPROBE_PATH, "-v", "error", "-select_streams", "a:0",
            "-read_intervals", f"%+#{limit}", "-show_entries",
            "stream=sample_rate:frame=nb_samples,pts_time", "-of", "json", path,
        ],
        capture_output=True, text=True, timeout=10, check=False,
    )
    if result.returncode or result.stderr:
        raise InvalidAudio("The uploaded audio file is corrupted or unreadable")
    try:
        probe = json.loads(result.stdout)
        rate = int(probe["streams"][0]["sample_rate"])
        frames = probe["frames"]
        if rate <= 0 or not frames or len(frames) >= limit:
            raise ValueError
        samples = 0
        start, end = math.inf, -math.inf
        for frame in frames:
            count = int(frame["nb_samples"])
            timestamp = float(frame["pts_time"])
            if count <= 0 or not math.isfinite(timestamp):
                raise ValueError
            samples += count
            start = min(start, timestamp)
            end = max(end, timestamp + count / rate)
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise InvalidAudio("Could not determine audio duration") from exc
    # Timestamp gaps must not bypass the maximum or pad a sub-second clip.
    if samples / rate < MIN_AUDIO_SECONDS:
        raise InvalidAudio("Recordings must be at least one second long")
    return max(samples / rate, end - start)


def inspect_audio(data: bytes) -> ValidatedAudio:
    if not data:
        raise InvalidAudio("The audio recording is empty")
    if len(data) > MAX_AUDIO_BYTES:
        raise InvalidAudio("Audio exceeds the upload size limit")

    extension, content_type = _container(data)
    try:
        with tempfile.NamedTemporaryFile(suffix=f".{extension}") as upload:
            upload.write(data)
            upload.flush()
            result = subprocess.run(
                [
                    FFPROBE_PATH, "-v", "error", "-show_entries",
                    "format=format_name,duration:stream=codec_type", "-of", "json", upload.name,
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if result.returncode:
                raise InvalidAudio("The uploaded audio file is corrupted or unreadable")
            try:
                metadata = json.loads(result.stdout)
                raw_duration = metadata["format"].get("duration")
                if (extension == "webm" and raw_duration in (None, "N/A")
                        and [s.get("codec_type") for s in metadata.get("streams", [])] == ["audio"]):
                    raw_duration = _streaming_duration(upload.name)
                duration = float(raw_duration)
            except InvalidAudio:
                raise
            except (KeyError, TypeError, ValueError) as exc:
                raise InvalidAudio("Could not determine audio duration") from exc
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        raise AudioInspectorUnavailable("ffprobe is unavailable") from exc

    stream_types = {stream.get("codec_type") for stream in metadata.get("streams", [])}
    if stream_types != {"audio"}:
        raise InvalidAudio("The uploaded file contains no audio stream")
    if not math.isfinite(duration):
        raise InvalidAudio("Could not determine a valid audio duration")
    format_name = metadata.get("format", {}).get("format_name", "")
    if extension == "webm" and "webm" not in format_name:
        raise InvalidAudio("The uploaded file is not a valid WebM audio container")
    if extension == "mp4" and not ({"mp4", "mov"} & set(format_name.split(","))):
        raise InvalidAudio("The uploaded file is not a valid MP4 audio container")
    if extension == "wav" and "wav" not in format_name.split(","):
        raise InvalidAudio("The uploaded file is not a valid WAV audio container")
    if duration < MIN_AUDIO_SECONDS:
        raise InvalidAudio("Recordings must be at least one second long")
    if duration > MAX_AUDIO_SECONDS + 1:
        raise InvalidAudio("Recordings may not exceed 60 seconds")
    return ValidatedAudio(extension, content_type, duration)
