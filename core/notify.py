"""
core/notify.py - WhatsApp messages the system sends on its own.

Owner: tech lead (Stewart), for the bot lead's (Naik) alerts and closing messages.

    alert_jmb(...)        JMB/MC alert: a new case, or a landmark that just became a hotspot
    message_resident(...) the resident's closing message when their case is resolved

Every message is saved in the notifications table first, then delivered:
  * Fake numbers (the fake WhatsApp page) and the demo JMB/MC phone: status "demo".
    The fake WhatsApp page shows them, so alerts can be demoed with no Twilio credit.
  * Real numbers, Twilio set up in .env: sent through Twilio by one background
    thread, at most one message every 3 seconds (Twilio's WhatsApp limit).
  * A resident we can't message right now (no message from them in the last 24 hours,
    or the server restarted): status "pending". The bot adds it to its next reply
    to that resident (see take_pending).
"""

import queue
import threading
import time

from core import config, db, privacy

_queue = queue.Queue()
_worker = None
_worker_lock = threading.Lock()
_client = None


# ---- Public functions -------------------------------------------------------

def jmb_numbers():
    numbers = [privacy.normalise(n) for n in config.JMB_ALERT_NUMBERS]
    if config.DEMO_JMB_NUMBER:
        numbers.append(privacy.normalise(config.DEMO_JMB_NUMBER))
    return list(dict.fromkeys(numbers))   # no repeats, same order


def is_jmb_number(number):
    return privacy.normalise(number) in jmb_numbers()


def alert_jmb(kind, body, case_id=None, landmark_id=None):
    """Send the same alert to every JMB/MC number."""
    for number in jmb_numbers():
        notification_id = _log(privacy.hash_number(number), "jmb", kind, body, case_id, landmark_id)
        _deliver(notification_id, number, body)


def message_resident(reporter_hash, kind, body, case_id=None):
    number = privacy.number_for(reporter_hash)
    if number is None:
        _log(reporter_hash, "resident", kind, body, case_id, None, status="pending")
        return "pending"
    notification_id = _log(reporter_hash, "resident", kind, body, case_id, None)
    _deliver(notification_id, number, body)
    return "queued"


def take_pending(reporter_hash):
    """Messages we couldn't send earlier. The bot puts them in front of its reply."""
    rows = db.query("SELECT id, body FROM notifications WHERE recipient_hash = ? AND status = 'pending' "
                    "ORDER BY id", (reporter_hash,))
    for row in rows:
        _set_status(row["id"], "delivered_on_reply")
    return [row["body"] for row in rows]


def inbox(number, after_id=0):
    """Messages sent to a fake number, for the fake WhatsApp page to show."""
    return db.query("SELECT id, created_at, kind, body FROM notifications "
                    "WHERE recipient_hash = ? AND id > ? AND status IN ('demo', 'sent') ORDER BY id",
                    (privacy.hash_number(number), int(after_id)))


def latest_id():
    row = db.query_one("SELECT MAX(id) AS id FROM notifications")
    return (row or {}).get("id") or 0


# ---- Delivery ---------------------------------------------------------------

def _log(recipient_hash, role, kind, body, case_id, landmark_id, status="queued"):
    return db.execute(
        "INSERT INTO notifications (created_at, recipient_hash, recipient_role, kind, case_id, landmark_id, body, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (config.now_iso(), recipient_hash, role, kind, case_id, landmark_id, body, status))


def _set_status(notification_id, status, error=None):
    db.execute("UPDATE notifications SET status = ?, error = ?, sent_at = ? WHERE id = ?",
               (status, error, config.now_iso(), notification_id))


def _deliver(notification_id, number, body):
    if privacy.is_demo_number(number):
        _set_status(notification_id, "demo")
        return
    if not config.twilio_ready():
        _set_status(notification_id, "failed", "Twilio is not set up in .env")
        return
    if config.NOTIFY_SYNC:
        _send_now(notification_id, number, body)
        return
    _start_worker()
    _queue.put((notification_id, number, body))


def _start_worker():
    global _worker
    with _worker_lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_work, name="whatsapp-sender", daemon=True)
            _worker.start()


def _work():
    last_sent = 0.0
    while True:
        notification_id, number, body = _queue.get()
        wait = config.MESSAGE_SPACING_SECONDS - (time.monotonic() - last_sent)
        if wait > 0:
            time.sleep(wait)
        _send_now(notification_id, number, body)
        last_sent = time.monotonic()


def _send_now(notification_id, number, body):
    try:
        _twilio().messages.create(from_=config.TWILIO_WHATSAPP_FROM, to=number, body=body[:1500])
        _set_status(notification_id, "sent")
    except Exception as e:  # keep going: one failed message must not stop the others
        _set_status(notification_id, "failed", str(e)[:300])
        print(f"WasteWise: could not send WhatsApp message {notification_id}: {e}", flush=True)


def _twilio():
    global _client
    if _client is None:
        from twilio.rest import Client
        _client = Client(config.TWILIO_ACCOUNT_SID, config.TWILIO_AUTH_TOKEN)
    return _client
