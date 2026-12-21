"""Recheck approved recordings; read-only by default, optionally unpublish flagged audio."""

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlmodel import Session, select

from app.database import engine
from app.models import Audio
from app.moderation import ModerationUnavailable, check_audio
from app.storage import delete_audio, signed_audio_url


async def audit(apply: bool) -> None:
    checked = unsafe = unavailable = 0
    with Session(engine) as db:
        rows = db.exec(select(Audio).where(Audio.is_approved == True)).all()
        print(f"Checking {len(rows)} approved recordings; apply={apply}.")
        for row in rows:
            try:
                safe = await check_audio(signed_audio_url(row.audio_url))
            except ModerationUnavailable:
                unavailable += 1
                print(f"Audio {row.id}: moderation unavailable; left unchanged.")
                continue
            checked += 1
            if safe:
                continue
            unsafe += 1
            print(f"Audio {row.id}: flagged by moderation.")
            if apply:
                row.is_approved = False
                row.is_flagged = True
                db.add(row)
                db.commit()
                try:
                    delete_audio(row.audio_url)
                except Exception:
                    print(f"Audio {row.id}: storage removal failed; it remains unapproved.")
        print(f"Checked {checked}; unsafe {unsafe}; unavailable {unavailable}.")
        if not apply:
            print("Dry run complete. Re-run with --apply to unpublish flagged recordings.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="unpublish and delete flagged files")
    args = parser.parse_args()
    asyncio.run(audit(args.apply))


if __name__ == "__main__":
    main()
