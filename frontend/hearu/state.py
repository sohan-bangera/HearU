import reflex as rx
import uuid
import httpx
from hearu import api

CATEGORIES = ["Confession", "Rant", "Story", "Advice", "Random"]

class State(rx.State):

    # --- Session ---
    session_token: str = rx.LocalStorage("", name="hearu.listener", sync=True)
    played_id: str = ""

    # --- Home Page ---
    unheard_voices: int = 0
    count: str = "…"
    _skipped: dict[str, list[str]] = {}

    # --- Record Page ---
    record_step: str = "category"
    selected_category: str = ""
    record_status: str = ""
    record_message: str = ""
    audio_data: str = ""

    # --- Listen Page ---
    listen_step: str = "category"
    listen_category: str = ""
    current_audio_url: str = ""
    current_audio_id: str = ""
    current_audio_category: str = ""

    def init_session(self):
        if not self.session_token:
            self.session_token = str(uuid.uuid4())

    async def load_stats(self):
        try:
            data = await api.get_stats(self.session_token, self.router.session.client_ip)
        except httpx.HTTPError:
            self.count = "—"
            return
        self.unheard_voices = data.get("unheard_voices", 0)
        self.count = f"{self.unheard_voices:02d}"

    def choose_record(self, category: str):
        self.selected_category = category

    def select_record_category(self, category: str):
        self.selected_category = category
        self.record_step = "review"

    def select_listen_category(self, category: str):
        self.listen_category = category

    async def select_category_and_fetch(self, category: str):
        """Select Category and fetch audio in one event"""
        self.listen_category = category
        await self.fetch_random_audio()

    def set_audio_data(self, data: str):
        self.audio_data = data

    async def handle_submit_click(self):
        """Gets audio data from JS then submits."""
        return rx.call_script(
            "window.hearuConsentChecked?.() ? (window.hearuTake?.() || '') : ''",
            callback=State.submit_audio
        )

    async def submit_audio(self, audio_data: str):
        import base64

        if self.record_step != "review" or not audio_data:
            print("No audio data received")
            return

        self.record_step = "submitting"
        yield

        audio_bytes = base64.b64decode(audio_data)

        try:
            result = await api.upload_audio(
                audio_bytes, self.selected_category, self.session_token,
                self.router.session.client_ip,
            )
            self.record_step = {"approved": "done", "flagged": "flagged"}.get(
                result.get("status"), "error"
            )
        except httpx.HTTPError:
            self.record_step = "error"

    async def fetch_random_audio(self):
        try:
            data = await api.get_random_audio(
                self.listen_category,
                self.session_token,
                self._skipped.get(self.listen_category),
                self.router.session.client_ip,
            )
        except httpx.HTTPError:
            self.listen_step = "error"
            return
        if data is None:
            self.listen_step = "empty"
        else:
            self.played_id = ""
            self.current_audio_url = data["audio_url"]
            self.current_audio_id = data["audio_id"]
            self.current_audio_category = data["category"]
            self.listen_step = "listening"

    async def playback_started(self):
        audio_id = self.current_audio_id
        if self.listen_step != "listening" or not audio_id or self.played_id == audio_id:
            return
        try:
            await api.mark_heard(audio_id, self.session_token, self.router.session.client_ip)
        except httpx.HTTPError:
            self.listen_step = "error"
            return
        self.played_id = audio_id

    async def skip(self):
        if self.listen_step != "listening":
            return
        if self.played_id != self.current_audio_id:
            self._skipped.setdefault(self.listen_category, []).append(self.current_audio_id)
        self.listen_step = "loading"
        yield
        await self.fetch_random_audio()

    def reset_record(self):
        self.record_step = "category"
        self.selected_category = ""
        self.record_status = ""
        self.record_message = ""
        self.audio_data = ""

    def reset_listen(self):
        self._skipped = {}
        self.listen_step = "category"
        self.listen_category = ""
        self.current_audio_url = ""
        self.current_audio_id = ""
