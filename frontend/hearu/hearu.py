import reflex as rx
from hearu.pages.home import home
from hearu.pages.record import record_page
from hearu.pages.listen import listen_page
from hearu.pages.legal import privacy_page, guidelines_page
import os

app = rx.App(
    stylesheets=["/room.css"],
    style={
        "font_family": "Inter, sans-serif",
        "background_color": "#11110F",
    }
)

app.add_page(home, route="/")
app.add_page(record_page, route="/record")
app.add_page(listen_page, route="/listen")
app.add_page(privacy_page, route="/privacy", title="HearU · Privacy")
app.add_page(guidelines_page, route="/guidelines", title="HearU · Guidelines")
