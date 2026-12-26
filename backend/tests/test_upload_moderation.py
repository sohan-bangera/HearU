import os
from io import BytesIO
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, patch

from fastapi import HTTPException, UploadFile
from app.moderation import ModerationUnavailable


class UploadTests(IsolatedAsyncioTestCase):
    def setUp(self):
        with patch.dict(os.environ, DATABASE_URL="sqlite://",
                        SUPABASE_URL="https://test.supabase.co", SUPABASE_KEY="test"):
            from app.routes import audio
        self.route = audio.upload_audio_route
        self.db = Mock()
        for name in ("enforce_limit", "inspect_audio", "check_audio", "upload_audio", "delete_audio"):
            replacement = patch.object(audio, name)
            setattr(self, name, replacement.start())
            self.addCleanup(replacement.stop)
        self.inspect_audio.return_value = SimpleNamespace(
            extension="webm", content_type="audio/webm", duration=4
        )
        self.upload_audio.return_value = "test.webm"

    async def submit(self):
        return await self.route(Mock(), UploadFile(BytesIO(b"recording")),
                                "Story", "a" * 36, self.db)

    async def test_rejected_or_unavailable_never_saved(self):
        self.check_audio.return_value = False
        self.assertEqual((await self.submit())["status"], "flagged")
        self.check_audio.assert_awaited_once_with(b"recording")
        self.check_audio.side_effect = ModerationUnavailable()
        with self.assertRaises(HTTPException) as error:
            await self.submit()
        self.assertEqual(error.exception.status_code, 503)
        self.upload_audio.assert_not_called()
        self.db.add.assert_not_called()
        self.db.commit.assert_not_called()

    async def test_approved_saved_once(self):
        self.check_audio.return_value = True
        self.assertEqual((await self.submit())["status"], "approved")
        self.upload_audio.assert_called_once()
        self.assertTrue(self.db.add.call_args.args[0].is_approved)
        self.db.commit.assert_called_once()

    async def test_database_failure_cleans_up_storage(self):
        self.check_audio.return_value = True
        self.db.commit.side_effect = RuntimeError()
        with self.assertRaises(HTTPException):
            await self.submit()
        self.db.rollback.assert_called_once()
        self.delete_audio.assert_called_once_with("test.webm")
