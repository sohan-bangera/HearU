import json
from subprocess import CompletedProcess
from unittest import TestCase
from unittest.mock import patch

from app.audio_validation import InvalidAudio, inspect_audio


class AudioValidationTests(TestCase):
    WEBM_HEADER = b"\x1a\x45\xdf\xa3sample"

    @patch("app.audio_validation.subprocess.run")
    def test_valid_webm_duration_is_read_from_probe(self, run):
        run.return_value = CompletedProcess(
            args=[], returncode=0, stdout=json.dumps({
                "format": {"format_name": "matroska,webm", "duration": "12.4"},
                "streams": [{"codec_type": "audio"}],
            }), stderr="",
        )
        result = inspect_audio(self.WEBM_HEADER)
        self.assertEqual(result.extension, "webm")
        self.assertAlmostEqual(result.duration, 12.4)

    def test_unrecognized_container_is_rejected(self):
        with self.assertRaises(InvalidAudio):
            inspect_audio(b"not an audio file")

    @patch("app.audio_validation.subprocess.run")
    def test_video_containers_are_rejected(self, run):
        run.return_value = CompletedProcess(
            args=[], returncode=0, stdout=json.dumps({
                "format": {"format_name": "matroska,webm", "duration": "3"},
                "streams": [{"codec_type": "audio"}, {"codec_type": "video"}],
            }), stderr="",
        )
        with self.assertRaises(InvalidAudio):
            inspect_audio(self.WEBM_HEADER)

    @patch("app.audio_validation.subprocess.run")
    def test_too_long_audio_is_rejected(self, run):
        run.return_value = CompletedProcess(
            args=[], returncode=0, stdout=json.dumps({
                "format": {"format_name": "matroska,webm", "duration": "62"},
                "streams": [{"codec_type": "audio"}],
            }), stderr="",
        )
        with self.assertRaises(InvalidAudio):
            inspect_audio(self.WEBM_HEADER)

