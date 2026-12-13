"""End to end: reports through the bot and the assisted form, then the JMB/MC's actions
on Dashboard B, checking duplicates, hotspots, the returned rule, risk and messages."""

from conftest import JMB, RESIDENT, RESIDENT_2, inbox, make_photo, report, say, wait_until_processed

from core import cases, db, privacy


def tag(label, size="medium", confidence=0.9, water=False):
    return {"label": label, "confidence": confidence, "reason": "test", "size": size,
            "standing_water": water, "needs_review": confidence < 0.6}


def test_second_report_of_the_same_rubbish_is_merged(client, gemini):
    report(client, landmark="3", sender=RESIDENT)
    report(client, landmark="3", sender=RESIDENT_2)

    first, second = cases.get_case(1), cases.get_case(2)
    assert second["duplicate_of"] == 1 and first["duplicates"][0]["ref"] == "WW-0002"
    assert [c["ref"] for c in cases.list_cases()] == ["WW-0001"]          # hidden from the case list
    assert len(first["photos"]) == 2                                      # both photos in the history
    assert sum("new case" in m["body"] for m in inbox(client, JMB)) == 1  # one alert, not two


def test_same_photo_resent_is_merged(client):
    photo = make_photo()
    report(client, landmark="3", photo=photo)
    report(client, landmark="5", photo=photo, sender=RESIDENT_2)
    assert cases.get_case(2)["duplicate_reason"].startswith("Same photo")


def test_third_case_in_a_week_makes_a_hotspot_and_one_alert(client, gemini):
    for label in ("illegal_dumping", "bulky_waste", "drain_blockage", "littering"):
        gemini.next = tag(label)
        report(client, landmark="3")
    assert cases.current_hotspots() == {3: 4}
    hotspot_alerts = [m for m in inbox(client, JMB) if "HOTSPOT" in m["body"]]
    assert len(hotspot_alerts) == 1 and "Playground" in hotspot_alerts[0]["body"]
    map_pin = next(l for l in client.get("/dashboard/api/map-data").json() if l["number"] == 3)
    assert map_pin["hotspot"] and map_pin["hotspot_cases"] == 4 and map_pin["open_cases"] == 4


def test_resolving_closes_duplicates_and_messages_every_reporter(client):
    report(client, landmark="3", sender=RESIDENT)
    say(client, "hi", sender=RESIDENT_2)
    say(client, "1", sender=RESIDENT_2)                       # this resident chose Bahasa Malaysia
    report(client, landmark="3", sender=RESIDENT_2)

    response = client.post("/dashboard-b/cases/WW-0001/close", data={"waste_type": "illegal_dumping"},
                           files={"after_photo": ("after.jpg", make_photo(), "image/jpeg")},
                           follow_redirects=False)
    assert response.status_code == 303

    first, second = cases.get_case(1), cases.get_case(2)
    assert first["status"] == "Resolved" and second["status"] == "Resolved"
    assert any(p["kind"] == "after" for p in first["photos"])
    english = [m["body"] for m in inbox(client, RESIDENT) if m["kind"] == "closing"]
    malay = [m["body"] for m in inbox(client, RESIDENT_2) if m["kind"] == "closing"]
    assert english and "has cleared it" in english[0] and "WW-0001" in english[0]
    assert malay and "telah membersihkannya" in malay[0] and "WW-0002" in malay[0]


def test_closing_message_waits_for_the_next_message_if_we_cannot_send(client):
    report(client, landmark="2")
    privacy.forget_all()                                       # e.g. the server restarted
    client.post("/dashboard-b/cases/WW-0001/close", files={"after_photo": ("a.jpg", make_photo(), "image/jpeg")})
    assert db.query_one("SELECT status FROM notifications WHERE kind = 'closing'")["status"] == "pending"
    reply = say(client, "hi")
    assert reply.startswith("Update on your report WW-0001") and "Welcome" in reply


def test_rubbish_back_within_14_days_is_returned(client):
    report(client, landmark="4")
    client.post("/dashboard-b/cases/WW-0001/close", files={"after_photo": ("a.jpg", make_photo(), "image/jpeg")})
    report(client, landmark="4", sender=RESIDENT_2)
    case = cases.get_case(2)
    assert case["status"] == "Returned" and case["returned"] and case["previous_case_ref"] == "WW-0001"
    assert any("Came back" in r for r in case["risk_reasons"])
    assert any("RETURNED" in m["body"] for m in inbox(client, JMB))


def test_jmb_actions_assign_escalate_relabel(client):
    report(client, landmark="1")
    client.post("/dashboard-b/cases/WW-0001/assign", data={"team": "Cleaning contractor"})
    assert cases.get_case(1)["status"] == "Assigned"
    client.post("/dashboard-b/cases/WW-0001/escalate", data={"note": "Council drain"})
    case = cases.get_case(1)
    assert case["status"] == "Escalated" and case["escalation_note"] == "Council drain"

    before = case["risk_score"]
    client.post("/dashboard-b/cases/WW-0001/label", data={"label": "drain_blockage"})
    case = cases.get_case(1)
    assert case["final_tag"] == "drain_blockage" and case["tag_name"] == "Drain blockage"
    assert case["risk_score"] > before


def test_resolved_case_cannot_be_changed(client):
    report(client)
    client.post("/dashboard-b/cases/WW-0001/close", files={"after_photo": ("a.jpg", make_photo(), "image/jpeg")})
    response = client.post("/dashboard-b/cases/WW-0001/assign", data={"team": "x"}, follow_redirects=False)
    assert response.status_code == 303 and "already+resolved" in response.headers["location"]


def test_close_needs_a_real_photo(client):
    report(client)
    response = client.post("/dashboard-b/cases/WW-0001/close",
                           files={"after_photo": ("a.txt", b"not a photo", "text/plain")}, follow_redirects=False)
    assert "msg=" in response.headers["location"] and cases.get_case(1)["status"] != "Resolved"


def test_assisted_report_with_photo_is_tagged(client, gemini):
    response = client.post("/dashboard/api/assisted-report", data={"landmark_id": 5, "description": "Bags by the hall"},
                           files={"photo": ("p.jpg", make_photo(), "image/jpeg")})
    assert response.status_code == 200 and response.json()["report_id"] == "WW-0001"
    case = wait_until_processed(1)
    assert case["source"] == "assisted" and case["ai_tag"] == "illegal_dumping" and case["reporter_hash"] is None


def test_assisted_report_without_photo_needs_a_label(client):
    response = client.post("/dashboard/api/assisted-report", data={"landmark_id": 2, "description": "Old sofa"})
    assert response.status_code == 200 and not response.json()["has_photo"]
    case = cases.get_case(1)
    assert case["needs_check"] and case["risk_score"] is None
    page = client.get("/dashboard-b/cases/WW-0001").text
    assert "no_photo.svg" in page and "Old sofa" in page
    client.post("/dashboard-b/cases/WW-0001/label", data={"label": "bulky_waste"})
    assert cases.get_case(1)["risk_score"] == 25


def test_assisted_report_checks_its_input(client):
    assert client.post("/dashboard/api/assisted-report", data={"landmark_id": 99, "description": "x"}).status_code == 400
    assert client.post("/dashboard/api/assisted-report", data={"landmark_id": 1, "description": " "}).status_code == 400


def test_stats_endpoint(client):
    report(client, landmark="3")
    report(client, landmark="3", sender=RESIDENT_2)
    stats = client.get("/api/stats").json()
    assert stats["reports_total"] == 2 and stats["duplicates_merged"] == 1 and stats["data_completeness"] == 1.0


def test_slow_gemini_tag_arrives_after_the_reply(client, gemini, monkeypatch):
    import time

    from bot_whatsapp import main as bot

    def slow(photo_bytes):
        time.sleep(0.5)
        return {"label": "bulky_waste", "confidence": 0.9, "reason": "Sofa", "size": "large",
                "standing_water": False, "needs_review": False, "model": "slow"}

    monkeypatch.setattr(cases, "tagger_override", slow)
    monkeypatch.setattr(bot, "WAIT_FOR_TAG_SECONDS", 0)
    assert "WW-0001" in report(client)
    assert cases.get_case(1)["ai_tag"] is None                    # the resident didn't wait for Gemini
    case = wait_until_processed(1)
    assert case["ai_tag"] == "bulky_waste" and case["risk_score"] is not None
    assert any("new case WW-0001" in m["body"] for m in inbox(client, JMB))


def test_ai_off_still_saves_reports(client, monkeypatch):
    monkeypatch.setattr(cases, "tagger_override", None)
    monkeypatch.setattr(cases.config, "GEMINI_API_KEY", "")
    assert "WW-0001" in report(client)
    case = cases.get_case(1)
    assert case["ai_tag"] is None and case["processed_at"] and case["needs_check"]
    assert any("please set the label" in m["body"] for m in inbox(client, JMB))


def test_not_rubbish_case_closes_without_photo_or_cleared_message(client, gemini):
    gemini.next = {"label": "not_rubbish", "confidence": 0.4, "reason": "Unclear", "size": "none",
                   "standing_water": False, "needs_review": True}
    report(client)
    response = client.post("/dashboard-b/cases/WW-0001/close", data={"waste_type": "not_rubbish"}, follow_redirects=False)
    assert response.status_code == 303 and "msg=" not in response.headers["location"]
    assert cases.get_case(1)["status"] == "Resolved"
    assert not [m for m in inbox(client, RESIDENT) if m["kind"] == "closing"]
