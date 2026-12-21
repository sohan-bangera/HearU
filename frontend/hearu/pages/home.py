import reflex as rx
from hearu.room import action, el, shell
from hearu.state import State


def home():
    return shell("home", el.section(
        el.small("A voice can change the room"),
        el.h1("Say the thing", el.br(), "you cannot text."),
        el.p("Leave a voice for someone you will never meet. No profile. No performance. Just a moment, heard."),
        el.div(action("Speak freely", rx.redirect("/record"), True), action("Listen in", rx.redirect("/listen"))),
        el.footer(
            el.div(el.b(State.count), " voices have found their way here"),
            el.nav(rx.link("Privacy", href="/privacy"), " · ", rx.link("Community guidelines", href="/guidelines")),
        ),
    ), State.load_stats)
