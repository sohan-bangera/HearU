import reflex as rx
from hearu.state import CATEGORIES, State

el = rx.el


def action(label, event, primary=False, **props):
    return el.button(label, on_click=event, class_name="primary" if primary else "", **props)


def shell(mode, content, mount):
    return el.main(
        el.div(
            *[el.i(style={"left": f"{(n * 37) % 101}%", "top": f"{(n*n*7 + 13*n) % 103}%",
                          "animation_delay": f"-{n * .31}s", "animation_duration": f"{3+n%5}s"})
              for n in range(90)],
            el.b(id="meteor"), class_name="sky", custom_attrs={"aria-hidden": "true"},
        ),
        el.header(rx.link("Hear", el.span("U"), href="/"), el.span("anonymous by design" if mode == "home" else mode)),
        content,
        class_name="room " + mode,
        on_mount=[
            rx.call_script("""(() => {
                if (!window.hearuInstalled) {
                    import('/room.js?v=6').catch(() => {
                        const notice = document.getElementById('notice');
                        if (notice) notice.textContent = 'Audio controls failed to load. Reload this page.';
                    });
                }
            })()"""),
            State.init_session, mount,
        ],
    )


def choices(record):
    selected = State.selected_category if record else State.listen_category
    choose = State.choose_record if record else State.select_listen_category
    proceed = State.select_record_category if record else State.select_category_and_fetch
    descriptions = ["Something you have been carrying", "Let it out without editing",
                    "Give a moment a voice", "Offer what you have learned", "See where the room takes you"]
    return el.section(
        el.div(el.small("01 / 02"), el.h1("What wants to come out?" if record else "What do you want to hear?")),
        el.div(
            *[el.button(
                el.span(cat, el.em(description)),
                rx.cond(selected == cat, "✓ Selected", f"{index:02}"),
                custom_attrs={"aria-pressed": selected == cat},
                on_click=choose(cat), class_name="tile",
            ) for index, (cat, description) in enumerate(zip(CATEGORIES, descriptions), 1)],
            el.div(el.span("Private until shared" if record else "One voice at a time"),
                   action("Continue →", proceed(selected), True, disabled=selected == "")),
            class_name="choices",
        ), class_name="split",
    )


def status(title, *children):
    return el.section(el.h1(title), *children, class_name="center", custom_attrs={"aria-live": "polite"})


def studio(record):
    return el.section(
        el.small("02 / 02  ·  ", State.selected_category if record else State.current_audio_category),
        el.h1("Your voice, your pace." if record else "A voice for you."),
        el.p("Allow microphone access to record up to 60 seconds." if record else "A moment from someone you will never meet."),
        *(
            [
                el.label(
                    el.input(type="checkbox", id="share-consent"),
                    " I agree to the ",
                    rx.link("community guidelines", href="/guidelines", target="_blank"),
                    class_name="consent",
                )
            ]
            if record
            else []
        ),
        el.button("Tap to speak" if record else "Play", id="orb",
                  custom_attrs={"aria-describedby": "notice clock"}),
        el.output("00:00", id="clock", custom_attrs={"aria-live": "off", "aria-label": "Elapsed time and duration"}),
        el.div(*[el.i() for _ in range(36)], id="wave", custom_attrs={"aria-hidden": "true"}),
        el.p(id="notice", role="status"),
        el.progress(id="playback-progress", value=0, max=1,
                    custom_attrs={"aria-label": "Playback progress"}),
        el.audio(hidden=True, id="player",
                 custom_attrs={"aria-label": "Recording preview" if record else "Anonymous voice playback"},
                 **({} if record else {"src": State.current_audio_url})),
        el.div(action("Record again", rx.call_script("window.hearuAgain()")),
               action("Share voice", State.handle_submit_click, True, id="share"), id="review")
        if record else el.div(
            el.button(id="heard", hidden=True, on_click=State.playback_started),
            action(rx.cond(State.played_id == State.current_audio_id, "Next voice", "Skip"), State.skip, True, id="next-voice"),
        ),
        action("Change category", State.reset_record if record else State.reset_listen),
        class_name="center studio",
    )
