"""Copy existing public-bucket audio into private storage; dry-run unless --apply."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx
from sqlmodel import Session, select

from app.database import engine
from app.models import Audio
from app.storage import (
    BUCKET, LEGACY_BUCKET, copy_audio_to_private, legacy_public_key, supabase,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="copy objects and update rows")
    parser.add_argument(
        "--remove-public-source",
        action="store_true",
        help="delete source objects after successful copy (requires --apply)",
    )
    args = parser.parse_args()
    if args.remove_public_source and not args.apply:
        parser.error("--remove-public-source requires --apply")
    if BUCKET == LEGACY_BUCKET:
        parser.error("SUPABASE_BUCKET and SUPABASE_LEGACY_BUCKET must differ")

    with Session(engine) as db:
        rows = db.exec(select(Audio)).all()
        candidates = [(row, legacy_public_key(row.audio_url)) for row in rows]
        candidates = [(row, key) for row, key in candidates if key]
        print(f"Found {len(candidates)} legacy public objects; destination bucket: {BUCKET}.")
        if not args.apply:
            print("Dry run only. Create the destination bucket as private before applying.")
            return

        with httpx.Client(timeout=45) as client:
            for row, key in candidates:
                response = client.get(row.audio_url)
                response.raise_for_status()
                content_type = response.headers.get("content-type", "audio/webm").split(";")[0]
                copy_audio_to_private(response.content, key, content_type)
                row.audio_url = key
                db.add(row)
                db.commit()
                if args.remove_public_source:
                    supabase.storage.from_(LEGACY_BUCKET).remove([key])
                print(f"Copied audio {row.id} to the private bucket.")


if __name__ == "__main__":
    main()
