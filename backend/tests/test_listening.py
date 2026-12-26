import unittest

from sqlmodel import SQLModel, Session, create_engine

from app.models import Audio, HeardAudio, unheard_audio


class ListeningTests(unittest.TestCase):
    def test_unheard_count_and_selection(self):
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)
        with Session(engine) as db:
            def add_voice(key, approved=True):
                db.add(Audio(id=key, category="Story", duration=5,
                             audio_url=key, is_approved=approved))
                db.commit()

            def remaining(listener="first"):
                return {a.id for a in db.exec(unheard_audio(listener))}

            add_voice("one")
            add_voice("two")
            add_voice("pending", False)
            self.assertEqual(remaining(), {"one", "two"})
            for key in ["one", "one", "two"]:
                db.add(HeardAudio(session_token="first", audio_id=key))
                db.commit()
                self.assertEqual(remaining(), {"two"} if key == "one" else set())
            self.assertEqual(remaining("other"), {"one", "two"})
            add_voice("new")
            self.assertEqual(remaining(), {"new"})
