import asyncio
import assemblyai as aai
from io import BytesIO
import os
from dotenv import load_dotenv

load_dotenv()

aai.settings.api_key = os.getenv("ASSEMBLYAI_KEY")

async def check_audio(audio_bytes: bytes) -> bool:
    try:
        transcript = await asyncio.to_thread(
            _transcribe_audio, audio_bytes
        )

        safety_labels = transcript.content_safety
        if safety_labels:
            for result in (safety_labels.results or []):
                for label in result.labels:
                    if label.confidence > 0.7:
                        return False
        
        return True
    
    except Exception as e:
        print(f"Moderation error: {e}")
        return False
    
def _transcribe_audio(audio_bytes: bytes):
    config = aai.TranscriptionConfig(content_safety=True)
    return aai.Transcriber().transcribe(BytesIO(audio_bytes), config)
