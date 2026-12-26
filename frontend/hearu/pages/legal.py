import os

import reflex as rx

from hearu.room import el, shell
from hearu.state import State


_SUPPORT_EMAIL = os.getenv("SUPPORT_EMAIL", "").strip()


def _content(title: str, sections: list[tuple[str, str]]) -> rx.Component:
    return el.section(
        el.small("HEARU  ·  COMMUNITY"),
        el.h1(title),
        *[
            el.div(el.h2(heading), el.p(copy), class_name="legal-section")
            for heading, copy in sections
        ],
        el.p(
            "Questions or an audio removal request? ",
            rx.link(_SUPPORT_EMAIL, href=f"mailto:{_SUPPORT_EMAIL}")
            if _SUPPORT_EMAIL
            else "The site operator’s contact email will be published before public launch.",
        ),
        rx.link("Back to HearU", href="/"),
        class_name="legal-content",
    )


def privacy_page():
    return shell(
        "legal",
        _content(
            "Privacy, in plain words.",
            [
                ("No accounts", "HearU does not ask for a name, email, or profile to record or listen. A random ID saved in this browser’s local storage is used to avoid repeating voices and to apply anonymous usage limits."),
                ("Your voice", "AssemblyAI processes submitted audio for transcription and safety checks. HearU also checks the transcript for harmful language locally on the server. Only approved recordings are saved to Supabase. HearU does not store transcripts in its database."),
                ("Listening", "Approved audio is served with a temporary signed link. Anyone who receives that link can play it until it expires. A voice may still identify its speaker, so do not share names, contact details, locations, or other identifying information."),
                ("Service providers", "HearU uses Supabase for its database and audio storage, and AssemblyAI for moderation. Those providers process data under the settings and terms configured for the project."),
                ("Retention and removal", "Approved recordings remain available until the project operator removes them. We store the browser ID and recording IDs when playback starts. Clearing site data or changing browsers resets your listening history on this device. For removal requests, use the contact address shown here when configured."),
                ("Abuse prevention", "Rate-limit identifiers are keyed with a keyed hash and expire with their configured rate-limit windows. HearU does not intentionally store raw network addresses in its rate-limit store."),
                ("Policy status", "This page describes the current beta implementation and is not legal advice. Review it for your jurisdiction and update it before inviting the public."),
            ],
        ),
        State.init_session,
    )


def guidelines_page():
    return shell(
        "legal",
        _content(
            "Keep this room human.",
            [
                ("Respect people", "Do not use HearU to threaten, harass, demean, or target people or groups. Slurs and hateful or discriminatory attacks are not welcome."),
                ("Protect privacy", "Do not share someone else’s private information, identifying details, or recordings without their permission. Your own voice can identify you too."),
                ("No harmful content", "Do not submit threats, instructions for violence, exploitation, or content that puts someone at risk. Submissions are checked automatically and may be rejected."),
                ("Use the categories honestly", "Choose the category that best fits your recording. Keep recordings under 60 seconds and share only what you are comfortable making available to listeners."),
                ("What happens", "HearU may reject or remove content that violates these guidelines. Automated checks can make mistakes; contact the site operator using the privacy page’s contact address if one is shown."),
            ],
        ),
        State.init_session,
    )
