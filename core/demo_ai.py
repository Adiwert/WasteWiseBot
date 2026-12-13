"""
core/demo_ai.py - the simulated photo check used by the dummy prototype.

Owner: tech lead (Stewart).

When there is no GEMINI_API_KEY (or AI_TAGGING=demo), photos are "checked" here instead
of by Gemini, so the whole flow works offline and every screen shows a realistic result.
It answers in exactly the same format as ai_evaluation/tagger.py, so nothing else in
the app knows the difference. Every answer says "Simulated" so nobody mistakes it for
a real AI result.

The team's four site-visit photos (seed/photos) have fixed answers, so the demo is
the same every time. Any other photo gets a made-up but repeatable answer.
"""

import hashlib
import io
import random
import threading
import time

from PIL import Image

from core import config

SAMPLES = {
    "dumping_slope.jpg": {
        "caption": "Rubbish heaped on a grass slope",
        "label": "illegal_dumping", "size": "large", "standing_water": False, "confidence": 0.93,
        "reason": "A heap of mixed plastic rubbish dumped on the slope.",
    },
    "dumping_field.jpg": {
        "caption": "Rubbish spread across the field",
        "label": "illegal_dumping", "size": "medium", "standing_water": True, "confidence": 0.86,
        "reason": "Rubbish scattered on open ground, with rainwater sitting in containers.",
    },
    "bags_roadside.jpg": {
        "caption": "Bags and boards left by the road",
        "label": "bulky_waste", "size": "large", "standing_water": False, "confidence": 0.84,
        "reason": "Large bags and wooden boards left on the grass verge.",
    },
    "bin_area_litter.jpg": {
        "caption": "Litter around the bin area",
        "label": "littering", "size": "small", "standing_water": False, "confidence": 0.78,
        "reason": "Small items scattered on the ground around the bins.",
    },
}

# Made-up answers for any other photo: (label, size, reason)
OTHER_PHOTOS = [
    ("illegal_dumping", "medium", "Several bags of household rubbish left on the ground."),
    ("illegal_dumping", "large", "A large pile of mixed rubbish dumped in one spot."),
    ("littering", "small", "Wrappers and bottles scattered on the ground."),
    ("overflowing_bin", "medium", "Rubbish spilling over the top of a full bin."),
    ("bulky_waste", "large", "An old mattress and furniture left outside."),
    ("drain_blockage", "medium", "Rubbish caught in a drain, water not flowing."),
]

_known = {}           # sha256 of a sent sample photo -> sample name
_lock = threading.Lock()


def sample_photo(name):
    """A sample photo as a resident's phone would send it: a slightly different crop each
    time (like taking the photo again), so only the place-and-type duplicate rule applies."""
    if name not in SAMPLES:
        raise ValueError("Unknown sample photo")
    image = Image.open(config.SEED_PHOTO_DIR / name).convert("RGB")
    w, h = image.size
    left, top = random.randint(0, w // 14), random.randint(0, h // 14)
    right, bottom = w - random.randint(0, w // 14), h - random.randint(0, h // 14)
    image = image.crop((left, top, right, bottom))
    image.thumbnail((1280, 1280))
    out = io.BytesIO()
    image.save(out, format="JPEG", quality=84)
    data = out.getvalue()
    with _lock:
        _known[hashlib.sha256(data).hexdigest()] = name
    return data


def simulated_tag(photo_bytes):
    """Same answer format as ai_evaluation.tagger.tag_image_bytes()."""
    time.sleep(config.DEMO_AI_DELAY_SECONDS)
    digest = hashlib.sha256(photo_bytes).hexdigest()
    with _lock:
        name = _known.get(digest)
    if name:
        sample = SAMPLES[name]
        return {"label": sample["label"], "confidence": sample["confidence"],
                "reason": "Simulated: " + sample["reason"], "size": sample["size"],
                "standing_water": sample["standing_water"], "needs_review": False, "model": "simulated"}
    pick = int(digest[:8], 16)
    label, size, reason = OTHER_PHOTOS[pick % len(OTHER_PHOTOS)]
    confidence = round(0.7 + (pick % 23) / 100, 2)
    return {"label": label, "confidence": confidence, "reason": "Simulated: " + reason, "size": size,
            "standing_water": label == "drain_blockage", "needs_review": False, "model": "simulated"}
