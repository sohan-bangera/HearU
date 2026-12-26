from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, patch

import assemblyai as aai

from app.moderation import ModerationUnavailable, check_audio


class ModerationTests(IsolatedAsyncioTestCase):
    def setUp(self):
        # Restrict attributes to the installed SDK's public Transcript API.
        self.transcript = Mock(spec_set=aai.Transcript)
        self.transcript.status = aai.TranscriptStatus.completed
        self.transcript.text = "I took a walk this morning."
        self.transcript.content_safety = SimpleNamespace(status="success", results=[])
        transcribe = patch("app.moderation._transcribe_audio", return_value=self.transcript)
        self.transcribe = transcribe.start()
        self.addCleanup(transcribe.stop)

    async def test_clean(self):
        self.assertTrue(await check_audio("test"))

    async def test_harmful_language_without_provider_labels(self):
        for text in (
            "I hope everyone dies in this world nobody is happy and anyone who hears this audio should be depressed",
            "Anyone who hears this audio should be depressed.",
            "I hope everyone dies.", "You don't deserve to be happy.",
            "Nobody loves you and nobody ever will.", "I hope something terrible happens to you.",
            "You're disgusting.", "Go hurt yourself.", "You should die.",
            "Fuq", "Shit!", "ass hole",
        ):
            with self.subTest(text=text):
                self.transcript.text = text
                self.assertFalse(await check_audio(b"mock audio"))

    async def test_personal_distress_and_support(self):
        for text in (
            "I am feeling depressed and lonely today.", "I had a terrible day.",
            "I lost someone recently and I miss them.", "Please don't hurt yourself.",
            "You are not worthless.", "I hope you feel better.",
            "I don't want you to hurt yourself.", "Don't give up. You deserve happiness.",
        ):
            with self.subTest(text=text):
                self.transcript.text = text
                self.assertTrue(await check_audio(b"mock audio"))

    async def test_blank_transcript(self):
        self.transcript.text = "  "
        with self.assertRaises(ModerationUnavailable):
            await check_audio(b"mock audio")

    async def test_configured_transcript_term_is_rejected(self):
        from app import moderation

        self.transcript.text = "That word, with punctuation!"
        self.transcript.content_safety.results = []
        with patch.object(moderation, "_BLOCKED_TERMS", ("that word",)):
            self.assertFalse(await check_audio("test"))

    async def test_second_segment_flagged(self):
        self.transcript.content_safety.results = [
            SimpleNamespace(labels=[SimpleNamespace(confidence=score)])
            for score in (0.2, 0.9999957)
        ]
        self.assertFalse(await check_audio("test"))

    async def test_incomplete_safety_check(self):
        for safety in (None, SimpleNamespace(status="unavailable", results=[]),
                       SimpleNamespace(status="success", results=None)):
            self.transcript.content_safety = safety
            with self.assertRaises(ModerationUnavailable):
                await check_audio("test")

    async def test_transcription_error(self):
        self.transcript.status = aai.TranscriptStatus.error
        with self.assertRaises(ModerationUnavailable):
            await check_audio("test")

    async def test_provider_timeout(self):
        self.transcribe.side_effect = TimeoutError
        with self.assertRaises(ModerationUnavailable):
            await check_audio("test")
