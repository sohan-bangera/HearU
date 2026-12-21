import reflex as rx
from hearu.room import action, choices, el, shell, status, studio
from hearu.state import State


def record_page():
    home = action("Go home", rx.redirect("/"))
    retry = action("Try again", State.reset_record, True)
    return shell("record", rx.match(
        State.record_step,
        ("category", choices(True)),
        ("review", studio(True)),
        ("submitting", status("Making sure it is safe to share")),
        ("done", status("Your voice is in the room.", el.div(
            home, action("Record another", State.reset_record),
            action("Listen to a voice", rx.redirect("/listen"), True)))),
        ("flagged", status("We could not share this recording because it may not be safe for others.",
                           el.div(retry, home))),
        status("We couldn’t confirm your upload.", el.div(retry, home)),
    ), State.reset_record)
