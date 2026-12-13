"""The WhatsApp bot conversation, through the fake WhatsApp page's /chat endpoint."""

from conftest import JMB, RESIDENT, inbox, make_photo, report, say

from core import cases, db


def test_first_message_asks_for_a_language(client):
    reply = say(client, "hello")
    assert "Choose your language" in reply and "4. தமிழ்" in reply


def test_off_topic_messages_get_the_rubbish_only_reply(client):
    say(client, "hi")
    say(client, "2")
    assert "I can only take rubbish reports" in say(client, "what's the weather?")


def test_full_report_is_saved_tagged_scored_and_alerted(client, gemini):
    reply = report(client, landmark="3")
    assert "Report submitted successfully" in reply and "WW-0001" in reply and "Playground" in reply

    case = cases.get_case("WW-0001")
    assert case["source"] == "fake" and case["landmark_name"] == "Playground"
    assert case["ai_tag"] == "illegal_dumping" and gemini.calls == 1
    assert case["risk_score"] is not None and case["risk_reasons"]
    assert case["photo"] and (case["status"] == "New")

    alerts = inbox(client, JMB)
    assert alerts and "new case WW-0001" in alerts[0]["body"] and "Playground" in alerts[0]["body"]


def test_landmark_list_comes_from_the_database(client):
    say(client, "hi")
    say(client, "2")
    reply = say(client, photo=make_photo())
    assert "1. Block A" in reply and "6. Waste Collection Area" in reply


def test_invalid_landmark_number(client):
    say(client, "hi")
    say(client, "2")
    say(client, photo=make_photo())
    assert "1 to 6" in say(client, "99")


def test_confident_not_rubbish_photo_is_turned_away(client, gemini):
    gemini.next = {"label": "not_rubbish", "confidence": 0.95, "reason": "A corridor", "size": "none",
                   "standing_water": False, "needs_review": False}
    say(client, "hi")
    say(client, "2")
    say(client, photo=make_photo())
    # Gemini answered while the resident was picking a place, so the bot says so straight away
    assert "doesn't seem to show a rubbish problem" in say(client, "3")
    assert "I can only take rubbish reports" in say(client, "yes")
    assert db.query_one("SELECT COUNT(*) AS n FROM cases")["n"] == 0


def test_unsure_not_rubbish_photo_is_kept_for_the_jmb(client, gemini):
    gemini.next = {"label": "not_rubbish", "confidence": 0.4, "reason": "Hard to tell", "size": "none",
                   "standing_water": False, "needs_review": True}
    assert "Report submitted" in report(client)
    case = cases.get_case(1)
    assert case["needs_check"] and case["risk_score"] == 0
    assert inbox(client, JMB) == []          # nothing to alert about until the JMB/MC checks it


def test_photo_before_language_is_kept(client):
    assert "Choose your language" in say(client, photo=make_photo())
    assert "Photo received" in say(client, "2")
    assert "Please confirm" in say(client, "1")
    assert "Report submitted" in say(client, "yes")


def test_tamil_conversation(client):
    say(client, "வணக்கம்")
    assert "வரவேற்கிறோம்" in say(client, "4")
    say(client, photo=make_photo())
    say(client, "2")
    assert "வெற்றிகரமாக" in say(client, "ஆம்")
    assert cases.get_case(1)["language"] == "ta"


def test_language_is_remembered_and_can_change(client):
    say(client, "hi")
    say(client, "1")
    assert "Saya hanya" in say(client, "apa khabar")
    assert "Choose your language" in say(client, "0")
    assert "欢迎" in say(client, "3")


def test_cancel_and_no(client):
    say(client, "hi")
    say(client, "2")
    say(client, photo=make_photo())
    assert "cancelled" in say(client, "cancel")
    say(client, photo=make_photo())
    say(client, "1")
    assert "cancelled" in say(client, "no")
    assert db.query_one("SELECT COUNT(*) AS n FROM cases")["n"] == 0


def test_wrong_photo_type_is_refused(client):
    say(client, "hi")
    say(client, "2")
    gif = make_photo(fmt="GIF")
    assert "JPG or PNG" in say(client, photo=gif)


def test_photo_too_large_is_refused(client):
    say(client, "hi")
    say(client, "2")
    big = b"\xff\xd8\xff" + b"0" * (5 * 1024 * 1024 + 10)
    assert "too large" in say(client, photo=big)


def test_jmb_phone_can_ask_for_status(client):
    report(client)
    reply = say(client, "status", sender=JMB)
    assert "Open cases: 1" in reply


def test_phone_numbers_are_never_stored(client):
    report(client)
    db_file = cases.config.DB_PATH
    raw = b"".join(p.read_bytes() for p in db_file.parent.glob(db_file.name + "*"))   # the .db and its -wal file
    assert raw and b"60100000001" not in raw
    assert all(len(r["reporter_hash"]) == 64 for r in db.query("SELECT reporter_hash FROM reporters"))
    assert RESIDENT not in str(db.query("SELECT * FROM notifications"))
