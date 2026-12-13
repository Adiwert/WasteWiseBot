"""Every page loads, the Twilio webhook checks signatures, and the dashboard stays off the internet."""

import subprocess
import sys
from pathlib import Path

import pytest
from conftest import make_photo, report
from twilio.request_validator import RequestValidator

from bot_whatsapp import whatsapp
from core import config, seed

ROOT = Path(__file__).resolve().parent.parent

PAGES = ["/", "/health", "/dev/fake-whatsapp", "/dashboard/map", "/dashboard/api/map-data", "/dashboard-b/cases",
         "/dashboard-b/cases?sort=newest&review=1", "/dashboard-b/cases?place=3&type=illegal_dumping",
         "/dashboard/assisted-report", "/dashboard-b/reports/monthly", "/booth", "/booth/info",
         "/api/cases", "/api/landmarks", "/api/hotspots", "/api/stats", "/whatsapp",
         "/demo", "/demo/resident", "/demo/api/samples", "/demo/api/setup", "/demo/api/phone-link",
         "/booth/qr.svg?target=phone", "/static/theme.css", "/static/demo/demo.js", "/favicon.ico"]


def test_every_page_loads_with_demo_data(client):
    seed.add_demo_cases()
    for page in PAGES:
        assert client.get(page).status_code == 200, page
    for ref in ("WW-0001", "WW-0005", "WW-0007", "WW-0008"):
        assert client.get(f"/dashboard-b/cases/{ref}").status_code == 200, ref
    assert client.get("/dashboard-b/cases/WW-9999").status_code == 404
    assert client.get("/dashboard-b/reports/monthly?month=nonsense").status_code == 400


def test_demo_data_shows_every_rule(client):
    seed.add_demo_cases()
    playground = next(l for l in client.get("/dashboard/api/map-data").json() if l["name"] == "Playground")
    assert playground["hotspot"]
    detail = client.get("/dashboard-b/cases/WW-0005").text
    assert "came back within 14 days" in detail and "Next to a drain (+15)" in detail
    assert 'class="journey"' in detail and "Escalated to MBPJ" in detail
    assert "so it was added to that case" in client.get("/dashboard-b/cases/WW-0007").text


def test_case_list_is_sorted_by_health_risk(client, gemini):
    gemini.next = {"label": "littering", "confidence": 0.9, "reason": "", "size": "small",
                   "standing_water": False, "needs_review": False}
    report(client, landmark="1")
    gemini.next = {"label": "drain_blockage", "confidence": 0.9, "reason": "", "size": "large",
                   "standing_water": True, "needs_review": False}
    report(client, landmark="2", sender="whatsapp:+60100000002")
    listed = client.get("/api/cases").json()
    assert [c["tag"] for c in listed] == ["drain_blockage", "littering"]


def test_booth_qr_code(client, monkeypatch):
    assert client.get("/booth/qr.svg").status_code == 404
    monkeypatch.setattr(config, "TWILIO_SANDBOX_JOIN_CODE", "join happy-tiger")
    assert client.get("/booth/info").json()["link"] == "https://wa.me/14155238886?text=join%20happy-tiger"
    svg = client.get("/booth/qr.svg")
    assert svg.status_code == 200 and b"<svg" in svg.content


# ---- Twilio webhook ----

SID, TOKEN = "AC" + "1" * 32, "secret-token"


def signed_post(client, params, url="http://testserver/whatsapp", token=TOKEN):
    signature = RequestValidator(token).compute_signature(url, params)
    return client.post("/whatsapp", data=params, headers={"X-Twilio-Signature": signature})


@pytest.fixture()
def twilio(monkeypatch):
    monkeypatch.setattr(config, "TWILIO_ACCOUNT_SID", SID)
    monkeypatch.setattr(config, "TWILIO_AUTH_TOKEN", TOKEN)
    monkeypatch.setattr(config, "REPLY_MODE", "twiml")


def message(body="", sid="SM1", **extra):
    return {"From": "whatsapp:+60123456789", "Body": body, "MessageSid": sid, "AccountSid": SID, **extra}


def test_webhook_without_twilio_keys_is_off(client):
    assert client.post("/whatsapp", data=message("hi")).status_code == 503


def test_webhook_answers_a_signed_message_with_twiml(client, twilio):
    response = signed_post(client, message("hi"))
    assert response.status_code == 200 and "<Message>" in response.text and "Choose your language" in response.text


def test_webhook_rejects_a_bad_signature(client, twilio):
    assert signed_post(client, message("hi"), token="wrong").status_code == 403


def test_webhook_rejects_another_account(client, twilio):
    assert signed_post(client, message("hi", AccountSid="AC" + "2" * 32)).status_code == 403


def test_webhook_full_report_with_photo(client, twilio, monkeypatch):
    monkeypatch.setattr(whatsapp, "download_photo", lambda url: make_photo())
    media = {"NumMedia": "1", "MediaUrl0": f"https://api.twilio.com/2010-04-01/Accounts/{SID}/Messages/MM1/Media/ME1",
             "MediaContentType0": "image/jpeg"}
    signed_post(client, message("hi", "SM1"))
    signed_post(client, message("2", "SM2"))
    assert "Photo received" in signed_post(client, message("", "SM3", **media)).text
    signed_post(client, message("3", "SM4"))
    reply = signed_post(client, message("yes", "SM5")).text
    assert "WW-0001" in reply
    assert client.get("/api/cases/WW-0001").json()["source"] == "whatsapp"


def test_webhook_answers_a_retried_message_once(client, twilio):
    first = signed_post(client, message("hi", "SM9")).text
    second = signed_post(client, message("2", "SM9")).text       # same MessageSid = Twilio retry
    assert first == second


def test_webhook_url_is_rebuilt_from_tunnel_headers(client, twilio):
    url = "https://abc.ngrok-free.app/whatsapp"
    params = message("hi")
    signature = RequestValidator(TOKEN).compute_signature(url, params)
    response = client.post("/whatsapp", data=params, headers={
        "X-Twilio-Signature": signature, "X-Forwarded-Proto": "https", "X-Forwarded-Host": "abc.ngrok-free.app",
        "X-Forwarded-For": "1.2.3.4"})
    assert response.status_code == 200


def test_photos_only_downloaded_from_twilio(twilio):
    with pytest.raises(ValueError):
        whatsapp.download_photo("https://evil.example.com/photo.jpg")


# ---- The dashboard is not reachable through the tunnel ----

def test_dashboard_is_hidden_from_the_tunnel(client):
    tunnel = {"Host": "abc.ngrok-free.app", "X-Forwarded-For": "1.2.3.4"}
    for page in ("/", "/dashboard-b/cases", "/dashboard/map", "/api/cases", "/chat", "/dev/fake-whatsapp"):
        assert client.get(page, headers=tunnel).status_code == 404, page
    assert client.get("/health", headers=tunnel).status_code == 200
    assert client.get("/whatsapp", headers=tunnel).status_code == 200


def test_dashboard_works_on_the_local_network(client):
    assert client.get("/dashboard-b/cases", headers={"Host": "192.168.1.20:8000"}).status_code == 200


# ---- Darv's own rule tests still pass ----

def test_ai_evaluation_rule_script_passes():
    result = subprocess.run([sys.executable, "test_rules.py"], cwd=ROOT / "ai_evaluation",
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
