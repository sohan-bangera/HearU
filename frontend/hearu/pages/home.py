import reflex as rx
from hearu.room import action, el, shell
from hearu.state import State


def home():
    return shell("home", el.section(
        el.small("Anonymous voice notes"),
        el.h1("Speak freely.", el.br(), "Feel heard."),
        el.p("Share up to 60 seconds of what’s on your mind, or listen to a stranger’s voice note. No profile needed."),
        el.div(action("Speak freely", rx.redirect("/record"), True), action("Listen", rx.redirect("/listen"))),
        el.footer(
            el.div(el.b(State.count), rx.cond(
                State.count == "00", " voices left. Come back later for more.",
                rx.cond(State.count == "01", " voice waiting for you", " voices waiting for you"),
            )),
            el.nav(rx.link("Privacy", href="/privacy"), " · ", rx.link("Community guidelines", href="/guidelines")),
        ),
    ), State.load_stats)
