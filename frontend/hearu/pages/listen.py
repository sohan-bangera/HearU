import reflex as rx
from hearu.room import action, choices, el, shell, status, studio
from hearu.state import State


def listen_page():
    links = el.div(action("Pick another category", State.reset_listen, True),
                   action("Go home", rx.redirect("/")))
    return shell("listen", rx.match(
        State.listen_step,
        ("category", choices(False)),
        ("listening", studio(False)),
        ("loading", status("Finding a voice…")),
        ("empty", status("No more voices in this round.",
                         el.p("Pick a category again to revisit skipped voices."), links)),
        status("We couldn’t reach the room.", links),
    ), State.reset_listen)
