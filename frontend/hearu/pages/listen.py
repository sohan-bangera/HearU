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
        ("empty", status("You have heard every voice in this corner.",
                         el.p("Come back when the room has changed."), links)),
        status("We couldn’t reach the room.", links),
    ), State.reset_listen)
