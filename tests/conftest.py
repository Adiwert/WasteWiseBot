"""
Shared test setup: every test gets its own empty database and photo folder,
a fake Gemini (no API key or internet needed) and messages sent instantly.

Run all tests from the project folder:   python -m pytest
"""

import io
import itertools

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from core import cases, config, privacy

_colours = itertools.count(1)


def make_photo(colour=None, fmt="JPEG"):
    """A small photo with a unique colour, so every photo has a different hash."""
    n = next(_colours) if colour is None else colour
    image = Image.new("RGB", (64, 48), ((n * 53) % 256, (n * 97) % 256, (n * 31) % 256))
    out = io.BytesIO()
    image.save(out, format=fmt)
    return out.getvalue()


class FakeGemini:
    """Stands in for ai_evaluation/tagger.py. Set .next to choose the next answer."""

    def __init__(self):
        self.next = None
        self.calls = 0

    def __call__(self, photo_bytes):
        self.calls += 1
        tag = self.next or {"label": "illegal_dumping", "confidence": 0.9, "reason": "Pile of bags",
                            "size": "medium", "standing_water": False, "needs_review": False}
        return {"model": "fake-gemini", **tag}


@pytest.fixture()
def gemini():
    return FakeGemini()


@pytest.fixture()
def client(tmp_path, monkeypatch, gemini):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "PHOTO_DIR", tmp_path / "photos")
    monkeypatch.setattr(config, "NOTIFY_SYNC", True)
    monkeypatch.setattr(config, "AUTO_DEMO_DATA", False)      # tests start with an empty database
    monkeypatch.setattr(config, "DEMO_AI_DELAY_SECONDS", 0)
    monkeypatch.setattr(config, "JMB_ALERT_NUMBERS", [])
    monkeypatch.setattr(config, "TWILIO_ACCOUNT_SID", "")
    monkeypatch.setattr(config, "TWILIO_AUTH_TOKEN", "")
    monkeypatch.setattr(cases, "tagger_override", gemini)
    privacy.forget_all()

    from bot_whatsapp import main as bot
    from bot_whatsapp import whatsapp
    bot.sessions.clear()
    whatsapp.seen.clear()

    import app
    with TestClient(app.app) as test_client:
        yield test_client


RESIDENT = "whatsapp:+60100000001"
RESIDENT_2 = "whatsapp:+60100000002"
JMB = "whatsapp:+60100000099"


def say(client, text="", photo=None, sender=RESIDENT):
    files = {"photo": ("photo.jpg", photo, "image/jpeg")} if photo is not None else None
    response = client.post("/chat", data={"user_id": sender, "message": text}, files=files)
    assert response.status_code == 200, response.text
    return response.json()["reply"]


def report(client, landmark="3", photo=None, sender=RESIDENT, language="2"):
    """Send a full report through the bot. Returns the bot's last reply."""
    from core import cases as c
    if c.get_language(privacy.hash_number(sender)) is None:
        say(client, "hi", sender=sender)
        say(client, language, sender=sender)
    say(client, photo=photo if photo is not None else make_photo(), sender=sender)
    say(client, landmark, sender=sender)
    return say(client, "yes", sender=sender)


def inbox(client, number):
    return client.get("/dev/fake-inbox", params={"number": number}).json()["messages"]


def wait_until_processed(case_id, seconds=10):
    """Gemini and the rules run in the background for assisted reports: wait for them."""
    import time

    for _ in range(int(seconds * 20)):
        case = cases.get_case(case_id)
        if case and case["processed_at"]:
            return case
        time.sleep(0.05)
    return cases.get_case(case_id)
