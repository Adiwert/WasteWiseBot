"""
core/privacy.py - phone numbers in, anonymous hashes out.

Owner: tech lead (Stewart).

The project rule is "hash phone numbers, never identify people". So:
  * The database only ever stores reporter_hash, a salted SHA-256 of the number.
  * To send a resident their closing message we need the real number for a while.
    It is kept in memory only (never written to disk) and forgotten after 24 hours,
    which is also how long WhatsApp lets a business message someone after their
    last message. If the server restarts, the closing message is delivered the next
    time the resident messages the bot instead.
"""

import hashlib
import hmac
import threading
from datetime import timedelta

from core import config

WINDOW = timedelta(hours=24)

_numbers = {}          # reporter_hash -> (number, last_seen)
_lock = threading.Lock()


def normalise(number):
    """'+60 12-345 6789' or 'whatsapp:+60123456789' -> 'whatsapp:+60123456789'."""
    number = str(number or "").strip()
    if number.startswith("whatsapp:"):
        number = number[len("whatsapp:"):]
    digits = "".join(ch for ch in number if ch.isdigit())
    if not digits:
        return number
    return "whatsapp:+" + digits


def hash_number(number):
    """Salted hash of a phone number. The same number always gives the same hash."""
    key = config.PHONE_HASH_SALT.encode("utf-8")
    return hmac.new(key, normalise(number).encode("utf-8"), hashlib.sha256).hexdigest()


def remember(number):
    """Called on every incoming message. Returns the reporter hash."""
    number = normalise(number)
    reporter_hash = hash_number(number)
    with _lock:
        _numbers[reporter_hash] = (number, config.now())
        _forget_old()
    return reporter_hash


def number_for(reporter_hash):
    """The number behind a hash, if the resident messaged in the last 24 hours."""
    with _lock:
        _forget_old()
        entry = _numbers.get(reporter_hash)
    return entry[0] if entry else None


def is_demo_number(number):
    return normalise(number).startswith(config.DEMO_NUMBER_PREFIX)


def _forget_old():
    cutoff = config.now() - WINDOW
    for key in [k for k, (_, seen) in _numbers.items() if seen < cutoff]:
        del _numbers[key]


def forget_all():
    """Used by the tests."""
    with _lock:
        _numbers.clear()
