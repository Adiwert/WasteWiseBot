"""The dummy prototype: simulated photo check, the live demo screen's endpoints and the
two pretend phones (resident and JMB/MC)."""

from conftest import JMB, RESIDENT, inbox

from core import cases, config, db, demo_ai, privacy


def demo_say(client, text="", sample="", sender=RESIDENT):
    response = client.post("/demo/api/chat", data={"user_id": sender, "message": text, "sample": sample})
    assert response.status_code == 200, response.text
    return response.json()


def demo_report(client, place="3", sample="dumping_slope.jpg", sender=RESIDENT):
    if cases.get_language(privacy.hash_number(sender)) is None:
        demo_say(client, "hi", sender=sender)
        demo_say(client, "2", sender=sender)
    demo_say(client, sample=sample, sender=sender)
    demo_say(client, place, sender=sender)
    return demo_say(client, "yes", sender=sender)


def test_simulated_photo_check_needs_no_api_key(client, monkeypatch):
    monkeypatch.setattr(cases, "tagger_override", None)
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    monkeypatch.setattr(config, "AI_TAGGING", "auto")
    assert config.ai_mode() == "demo"
    answer = demo_report(client, sample="bags_roadside.jpg")
    assert answer["case"] == "WW-0001" and "WW-0001" in answer["reply"]
    case = cases.get_case(1)
    assert case["ai_tag"] == "bulky_waste" and case["ai_model"] == "simulated" and case["risk_score"] is not None


def test_simulated_check_answers_like_the_real_tagger():
    tag = demo_ai.simulated_tag(b"any photo bytes")
    assert set(tag) >= {"label", "confidence", "reason", "size", "standing_water", "needs_review", "model"}
    assert tag["label"] in cases.LABELS and tag["reason"].startswith("Simulated")
    assert demo_ai.simulated_tag(b"any photo bytes")["label"] == tag["label"]    # same photo, same answer


def test_each_sample_photo_is_a_fresh_shot():
    assert demo_ai.sample_photo("dumping_field.jpg") != demo_ai.sample_photo("dumping_field.jpg")


def test_journey_follows_the_case_to_the_end(client):
    demo_report(client)
    journey = client.get("/demo/api/journey/WW-0001").json()
    keys = [s["key"] for s in journey["steps"]]
    assert keys == ["received", "photo", "duplicate", "risk", "hotspot", "alert", "action", "cleared"]
    states = {s["key"]: s["state"] for s in journey["steps"]}
    assert states["alert"] == "done" and states["action"] == "waiting" and not journey["complete"]

    assert client.post("/demo/api/jmb/WW-0001/assign").json()["status"] == "Assigned"
    cleared = client.post("/demo/api/jmb/WW-0001/clear").json()
    assert cleared["status"] == "Resolved" and "1 resident sent the closing message" in cleared["message"]
    journey = client.get("/demo/api/journey/WW-0001").json()
    assert journey["complete"] and journey["after_photo"]
    assert {s["key"]: s["state"] for s in journey["steps"]}["cleared"] == "done"


def test_jmb_phone_sees_the_alert_and_the_resident_gets_the_closing_message(client):
    demo_report(client)
    alerts = client.get("/demo/api/inbox", params={"number": JMB}).json()["messages"]
    assert alerts[0]["kind"] == "new_case" and alerts[0]["case"] == "WW-0001" and alerts[0]["case_status"] == "New"
    client.post("/demo/api/jmb/WW-0001/clear")
    closing = [m for m in inbox(client, RESIDENT) if m["kind"] == "closing"]
    assert closing and "has cleared it" in closing[0]["body"]
    updates = [m for m in inbox(client, JMB) if m["kind"] == "update"]
    assert updates and updates[0]["body"].startswith("Done: WW-0001 marked as cleared")


def test_jmb_buttons_refuse_a_cleared_case(client):
    demo_report(client)
    client.post("/demo/api/jmb/WW-0001/clear")
    assert client.post("/demo/api/jmb/WW-0001/assign").status_code == 409
    assert client.post("/demo/api/jmb/WW-0099/assign").status_code == 404
    assert client.post("/demo/api/jmb/WW-0001/delete").status_code == 404


def test_a_merged_report_stops_at_the_duplicate_check(client):
    demo_report(client)
    demo_report(client, sender="whatsapp:+60100000002")
    journey = client.get("/demo/api/journey/WW-0002").json()
    assert journey["duplicate_of"] == "WW-0001" and journey["steps"][-1]["state"] == "stop"


def test_demo_chat_only_takes_pretend_numbers(client):
    assert client.post("/demo/api/chat", data={"user_id": "whatsapp:+60123456789", "message": "hi"}).status_code == 400
    assert client.post("/demo/api/chat", data={"user_id": RESIDENT, "sample": "nope.jpg"}).status_code == 400


def test_start_over_brings_back_the_demo_data(client):
    demo_report(client)
    assert client.post("/demo/api/reset").json()["ok"]
    assert db.query_one("SELECT COUNT(*) AS n FROM cases")["n"] == 10
    assert "Choose your language" in demo_say(client, "hi")["reply"]          # chats start fresh too


def test_brand_new_database_starts_with_demo_data(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    import app
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "fresh.db")
    monkeypatch.setattr(config, "PHOTO_DIR", tmp_path / "photos")
    monkeypatch.setattr(config, "AUTO_DEMO_DATA", True)
    with TestClient(app.app) as fresh:
        assert len(fresh.get("/api/cases").json()) == 9          # 10 reports, one merged
        assert fresh.get("/").url.path == "/demo"


def test_public_demo_website(client, monkeypatch):
    from conftest import make_photo

    monkeypatch.setattr(config, "PUBLIC_DEMO", True)
    web = {"Host": "wastewisebot.onrender.com", "X-Forwarded-For": "1.2.3.4"}
    for page in ("/demo", "/dashboard-b/cases", "/dashboard/map", "/api/cases", "/booth"):
        assert client.get(page, headers=web).status_code == 200, page
    assert client.get("/dev/fake-whatsapp", headers=web).status_code == 404       # test pages stay private
    assert client.get("/demo/api/setup").json()["public"]
    assert client.get("/demo/api/phone-link").json()["url"].endswith("/demo/resident")

    # strangers can't upload photos: sample photos only
    photo = {"photo": ("x.jpg", make_photo(), "image/jpeg")}
    assert client.post("/demo/api/chat", data={"user_id": RESIDENT}, files=photo).status_code == 403
    assert client.post("/dashboard/api/assisted-report", data={"landmark_id": 1, "description": "Bags"},
                       files={"photo": ("x.jpg", make_photo(), "image/jpeg")}).status_code == 400

    # closing a case uses the stand-in after-photo
    demo_report(client)
    page = client.get("/dashboard-b/cases/WW-0001").text
    assert "stand-in after-photo" in page and 'name="after_photo"' not in page
    client.post("/dashboard-b/cases/WW-0001/close", data={"waste_type": "illegal_dumping"})
    case = cases.get_case(1)
    assert case["status"] == "Resolved" and any(p["kind"] == "after" for p in case["photos"])
